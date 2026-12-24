'use strict';
// Accounts, who may open which app, sign-in, one-time codes, links to set a password. VM-REQUIREMENTS.md, sections 6 and 7.
const crypto = require('node:crypto');
const P = require('./passwords');

const CODE_SECONDS = 60, LINK_HOURS = 72, TRIES = 5, LOCK_MINUTES = 15;
const secret = () => crypto.randomBytes(32).toString('base64url');
const digest = (s) => crypto.createHash('sha256').update(String(s)).digest('hex');
const later = (seconds) => new Date(Date.now() + seconds * 1000);

class Refused extends Error { constructor(status, message) { super(message); this.status = status; } }

function createAccounts({ db, mail, log, config }) {
  const note = (event, d = {}, on = db) => on.all('INSERT INTO audit_log(event,account_id,app,by_whom,address,detail) VALUES(@event,@id,@app,@by,@address,@detail)',
    { event, id: d.id === undefined ? null : Number(d.id), app: d.app, by: d.by && String(d.by).slice(0, 200), address: d.address, detail: d.detail && String(d.detail).slice(0, 400) })
    .catch((e) => log.error({ err: e.code || e.name, event }, 'not written to the audit log'));

  // ── sign-in ──
  async function signIn({ app, username, password, address }) {
    const name = username.trim().normalize('NFKC');
    const known = await db.one('SELECT TOP 1 a.id,a.status,a.password_hash,a.username,(SELECT COUNT(*) FROM app_access x WHERE x.account_id=a.id AND x.app=@app) AS may '
      + 'FROM accounts a WHERE a.username=@name OR a.email=@name ORDER BY CASE WHEN a.username=@name THEN 0 ELSE 1 END', { name, app });
    const key = known ? known.username : name; // the same count whether the username or the e-mail address was typed
    const now = new Date();
    const tries = await db.one('SELECT locked_until FROM login_attempts WHERE username=@key', { key });
    if (tries && tries.locked_until > now) {
      await P.check(password, null); // as long as any other answer
      note('sign-in while locked', { id: known && known.id, app, address });
      return { result: 'LOCKED' };
    }
    const right = await P.check(password, known && known.status !== 'INVITED' ? known.password_hash : null);
    if (!right.ok || known.status !== 'ACTIVE') {
      const row = await db.one(`MERGE INTO login_attempts WITH (HOLDLOCK) AS t USING (VALUES(@key)) AS s(username) ON t.username=s.username
        WHEN MATCHED THEN UPDATE SET failed=CASE WHEN t.locked_until IS NOT NULL OR t.last_at<DATEADD(HOUR,-24,@now) THEN 1 ELSE t.failed+1 END, locked_until=NULL, last_at=@now
        WHEN NOT MATCHED THEN INSERT(username,failed,locked_until,last_at) VALUES(@key,1,NULL,@now) OUTPUT INSERTED.failed;`, { key: key.slice(0, 100), now });
      if (row.failed >= TRIES) {
        await db.all('UPDATE login_attempts SET locked_until=@until WHERE username=@key', { key: key.slice(0, 100), until: later(LOCK_MINUTES * 60) });
        note('locked', { id: known && known.id, app, address, detail: `${TRIES} wrong passwords in a row` });
      }
      note('sign-in refused', { id: known && known.id, app, address, detail: known ? (known.status === 'ACTIVE' ? 'wrong password' : 'account is ' + known.status) : 'no such account' });
      return { result: row.failed >= TRIES ? 'LOCKED' : 'WRONG_CREDENTIALS' };
    }
    await db.all('DELETE FROM login_attempts WHERE username=@key', { key });
    if (right.renew) await db.all('UPDATE accounts SET password_hash=@hash WHERE id=@id', { id: Number(known.id), hash: await P.hash(password) });
    if (!known.may) {
      note('sign-in without access', { id: known.id, app, address });
      return { result: 'NO_ACCESS' };
    }
    const code = secret();
    await db.all('DELETE FROM login_codes WHERE expires_at<@now; INSERT INTO login_codes(code_hash,account_id,app,expires_at) VALUES(@hash,@id,@app,@until); UPDATE accounts SET last_sign_in=@now WHERE id=@id',
      { now, hash: digest(code), id: Number(known.id), app, until: later(CODE_SECONDS) });
    note('sign-in', { id: known.id, app, address });
    return { result: 'OK', code };
  }

  async function exchange(app, code) {
    // taken away in the same step that reads it: a code works once, whoever is faster
    const row = await db.one('DELETE FROM login_codes OUTPUT DELETED.account_id,DELETED.app,DELETED.expires_at WHERE code_hash=@hash AND app=@app', { hash: digest(code), app });
    const who = row && row.expires_at > new Date() ? await db.one("SELECT a.id,a.name FROM accounts a JOIN app_access x ON x.account_id=a.id AND x.app=@app WHERE a.id=@id AND a.status='ACTIVE'", { id: Number(row.account_id), app }) : null;
    note(who ? 'exchange' : 'exchange refused', { id: row && row.account_id, app });
    return who ? { id: String(who.id), name: who.name } : null;
  }

  // ── links to set a password ──
  async function link(on, id, app) {
    const token = secret();
    await on.all('MERGE INTO password_links WITH (HOLDLOCK) AS t USING (VALUES(@id)) AS s(account_id) ON t.account_id=s.account_id '
      + "WHEN MATCHED THEN UPDATE SET token_hash=@hash,app=@app,expires_at=@until,mail='SENDING' WHEN NOT MATCHED THEN INSERT(account_id,token_hash,app,expires_at) VALUES(@id,@hash,@app,@until);",
    { id: Number(id), hash: digest(token), app, until: later(LINK_HOURS * 3600) });
    return token;
  }
  function send(kind, { id, name, email, app, title, by, token }) {
    const url = `${config.PUBLIC_ORIGIN}/${app}/activate#token=${token}`;
    mail.send(kind, { name, email, title, by, url, hours: LINK_HOURS }).then((ok) => {
      note(ok ? 'e-mail sent' : 'e-mail not sent', { id, app, detail: kind });
      return db.all('UPDATE password_links SET mail=@mail WHERE account_id=@id AND token_hash=@hash', { id: Number(id), hash: digest(token), mail: ok ? 'SENT' : 'FAILED' });
    }).catch((e) => log.error({ err: e.code || e.name }, 'e-mail state not saved'));
  }
  async function activate({ app, token, password, address }) {
    const row = await db.one('SELECT l.account_id,l.app,a.username,a.name,a.email,a.status FROM password_links l JOIN accounts a ON a.id=l.account_id WHERE l.token_hash=@hash AND l.app=@app AND l.expires_at>@now',
      { hash: digest(token), app, now: new Date() });
    if (!row || row.status === 'DISABLED') return { result: 'INVALID_LINK' };
    if (P.weak(password, [row.username, ...row.email.split(/[@.]/), ...row.name.split(/\s+/)])) return { result: 'WEAK_PASSWORD' };
    const hash = await P.hash(password);
    const done = await db.together(async (t) => {
      const used = await t.one('DELETE FROM password_links OUTPUT DELETED.account_id WHERE token_hash=@hash AND expires_at>@now', { hash: digest(token), now: new Date() });
      if (!used) return false;
      await t.all("UPDATE accounts SET password_hash=@password,status='ACTIVE',updated_at=@now WHERE id=@id AND status<>'DISABLED'; DELETE FROM login_attempts WHERE username=@username",
        { password: hash, id: Number(row.account_id), now: new Date(), username: row.username });
      return true;
    });
    if (!done) return { result: 'INVALID_LINK' };
    note(row.status === 'INVITED' ? 'activated' : 'password set', { id: row.account_id, app, address });
    return { result: 'OK' };
  }

  // ── what an app may do for its own users ──
  const appOf = (token) => (token ? db.one('SELECT name,title FROM apps WHERE token_hash=@hash', { hash: digest(token) }) : null);
  const people = (app) => db.all('SELECT a.id,a.username,a.name,a.email,a.status FROM accounts a JOIN app_access x ON x.account_id=a.id WHERE x.app=@app ORDER BY a.name,a.id', { app })
    .then((rows) => rows.map((r) => ({ ...r, id: String(r.id) })));

  async function add({ app, title, username, name, email, by }) {
    const made = await db.together(async (t) => {
      const rows = await t.all('SELECT id,username,email,name,status FROM accounts WITH (UPDLOCK,HOLDLOCK) WHERE username=@username OR email=@email', { username, email });
      const same = (a, b) => a.toLowerCase() === b.toLowerCase();
      const mine = rows.find((r) => same(r.email, email));
      if (rows.some((r) => r !== mine)) throw new Refused(409, 'The username belongs to a different account');
      if (mine) {
        const [got] = await t.all('INSERT INTO app_access(account_id,app) OUTPUT INSERTED.account_id SELECT @id,@app WHERE NOT EXISTS (SELECT 1 FROM app_access WHERE account_id=@id AND app=@app)', { id: Number(mine.id), app });
        return { id: String(mine.id), outcome: got ? 'ACCESS_ADDED' : 'ALREADY_HAS_ACCESS' };
      }
      const row = await t.one("INSERT INTO accounts(username,name,email,status) OUTPUT INSERTED.id VALUES(@username,@name,@email,'INVITED')", { username, name, email });
      await t.all('INSERT INTO app_access(account_id,app) VALUES(@id,@app)', { id: Number(row.id), app });
      return { id: String(row.id), outcome: 'INVITED', token: await link(t, row.id, app) };
    });
    const { token, ...answer } = made;
    if (answer.outcome !== 'ALREADY_HAS_ACCESS') note(token ? 'account created' : 'access given', { id: answer.id, app, by });
    if (token) send('invite', { id: answer.id, name, email, app, title, by, token });
    return answer;
  }
  async function invite({ app, title, id, by }) {
    const who = await db.one('SELECT a.id,a.name,a.email,a.status FROM accounts a JOIN app_access x ON x.account_id=a.id AND x.app=@app WHERE a.id=@id', { id: Number(id), app });
    if (!who) throw new Refused(404, 'No such user of this app');
    if (who.status !== 'INVITED') throw new Refused(409, 'This account is not waiting for an invitation');
    send('invite', { ...who, app, title, by, token: await link(db, who.id, app) });
    note('invited again', { id: who.id, app, by });
  }
  async function removeAccess({ app, id, by }) {
    const [gone] = await db.all('DELETE FROM app_access OUTPUT DELETED.account_id WHERE account_id=@id AND app=@app; DELETE FROM login_codes WHERE account_id=@id AND app=@app', { id: Number(id), app });
    if (!gone) throw new Refused(404, 'No such user of this app');
    note('access removed', { id, app, by });
  }

  async function giveAccess({ app, id, by }) {
    const [got] = await db.all('INSERT INTO app_access(account_id,app) OUTPUT INSERTED.account_id SELECT a.id,p.name FROM accounts a CROSS JOIN apps p WHERE a.id=@id AND p.name=@app AND NOT EXISTS (SELECT 1 FROM app_access x WHERE x.account_id=a.id AND x.app=p.name)', { id: Number(id), app });
    if (!got) throw new Refused(409, 'Nothing to change');
    note('access given', { id, app, by });
  }

  // ── the admin screen ──
  const admin = {
    accounts: async () => {
      const rows = await db.all(`SELECT a.id,a.username,a.name,a.email,a.status,a.last_sign_in,t.locked_until,l.mail,l.expires_at AS link_until,
          (SELECT STRING_AGG(CAST(x.app AS NVARCHAR(MAX)),N',') WITHIN GROUP (ORDER BY x.app) FROM app_access x WHERE x.account_id=a.id) AS apps
        FROM accounts a LEFT JOIN login_attempts t ON t.username=a.username AND t.locked_until>SYSUTCDATETIME() LEFT JOIN password_links l ON l.account_id=a.id ORDER BY a.name,a.id`);
      return rows.map((r) => ({ ...r, id: String(r.id), apps: r.apps ? r.apps.split(',') : [] }));
    },
    apps: () => db.all('SELECT p.name,p.title,p.created_at,(SELECT COUNT(*) FROM app_access x WHERE x.app=p.name) AS people FROM apps p ORDER BY p.name'),
    log: (id) => db.all(`SELECT TOP 300 g.id,g.at,g.event,g.app,g.by_whom,g.address,g.detail,a.username FROM audit_log g LEFT JOIN accounts a ON a.id=g.account_id ${id ? 'WHERE g.account_id=@id' : ''} ORDER BY g.id DESC`, id ? { id: Number(id) } : {}),
    async saveApp({ name, title, renew, by }) {
      const token = secret();
      const there = await db.one('SELECT name FROM apps WHERE name=@name', { name });
      if (there && !renew) throw new Refused(409, 'This app is registered already');
      if (!there && renew) throw new Refused(404, 'No such app');
      if (there) await db.all('UPDATE apps SET token_hash=@hash WHERE name=@name', { name, hash: digest(token) });
      else await db.all('INSERT INTO apps(name,title,token_hash) VALUES(@name,@title,@hash)', { name, title, hash: digest(token) });
      note(there ? 'app got a new token' : 'app registered', { app: name, by });
      return token;
    },
    async change({ id, name, email, username, by }) {
      try {
        const [row] = await db.all('UPDATE accounts SET name=@name,email=@email,username=@username,updated_at=SYSUTCDATETIME() OUTPUT INSERTED.id WHERE id=@id', { id: Number(id), name, email, username });
        if (!row) throw new Refused(404, 'No such account');
      } catch (e) {
        if (db.twice(e)) throw new Refused(409, 'The username or e-mail address belongs to another account');
        throw e;
      }
      note('account changed', { id, by });
    },
    async enable({ id, on, by }) {
      const [row] = await db.all(`UPDATE accounts SET status=CASE WHEN @on=0 THEN 'DISABLED' WHEN password_hash IS NULL THEN 'INVITED' ELSE 'ACTIVE' END,updated_at=SYSUTCDATETIME() OUTPUT INSERTED.status WHERE id=@id;
        IF @on=0 BEGIN DELETE FROM password_links WHERE account_id=@id; DELETE FROM login_codes WHERE account_id=@id END`, { id: Number(id), on: on ? 1 : 0 });
      if (!row) throw new Refused(404, 'No such account');
      note(on ? 'account switched on' : 'account disabled', { id, by });
    },
    async unlock({ id, by }) {
      await db.all('DELETE t FROM login_attempts t JOIN accounts a ON a.username=t.username WHERE a.id=@id', { id: Number(id) });
      note('unlocked', { id, by });
    },
    /** A link by e-mail to set a new password; the old password stops working now. */
    async reset({ id, by }) {
      const who = await db.one('SELECT TOP 1 a.id,a.name,a.email,a.status,p.name AS app,p.title FROM accounts a JOIN app_access x ON x.account_id=a.id JOIN apps p ON p.name=x.app WHERE a.id=@id ORDER BY p.name', { id: Number(id) });
      if (!who) throw new Refused(409, 'Give this account access to an app first: the link opens a page of that app');
      if (who.status === 'DISABLED') throw new Refused(409, 'This account is disabled');
      const token = await db.together(async (t) => {
        await t.all('UPDATE accounts SET password_hash=NULL,updated_at=SYSUTCDATETIME() WHERE id=@id; DELETE FROM login_codes WHERE account_id=@id', { id: Number(id) });
        return link(t, id, who.app);
      });
      send(who.status === 'INVITED' ? 'invite' : 'reset', { ...who, by, token });
      note('password reset', { id, app: who.app, by });
    },
  };

  /** Passwords copied from the old system are put inside argon2id before anybody signs in. */
  async function wrapCopied() {
    const rows = await db.all("SELECT id,password_hash FROM accounts WHERE password_hash LIKE 'pbkdf2$%'");
    for (const r of rows) await db.all('UPDATE accounts SET password_hash=@hash WHERE id=@id AND password_hash=@old', { id: Number(r.id), old: r.password_hash, hash: await P.wrapLegacy(r.password_hash) });
    if (rows.length) log.info({ accounts: rows.length }, 'passwords from the old system are protected with argon2id');
  }
  const knows = async (name) => Boolean(await db.one('SELECT name FROM apps WHERE name=@name', { name }));
  return { signIn, exchange, activate, appOf, knows, people, add, invite, giveAccess, removeAccess, admin, wrapCopied, mailReady: mail.ready, ok: async () => (await db.one('SELECT 1 AS one')).one === 1 };
}
module.exports = { createAccounts, Refused };
