#!/usr/bin/env python3
"""Connects this app with the shared login service of the same server, as an administrator:

    connect_login.py <.env of the login service> [--app elogistic] [--title "BoilerMech Logistics"]

  1. registers the app in auth_db (its token goes straight into this app's .env, it is not shown)
  2. gives every active person of this app an account in auth_db with the password they have now, and access to this app
  3. switches this app to the login service (LOGIN_MODE=shared)
Can be run again: accounts that exist are kept as they are, and a token that works is kept."""
import argparse
import hashlib
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sql_admin  # noqa: E402
import engine  # noqa: E402


def write_env(path, changes):
    text = Path(path).read_text(encoding='utf-8-sig')
    for k, v in changes.items():
        line = '%s=%s' % (k, v)
        text, n = re.subn(r'(?m)^%s=.*?(?=\r?$)' % re.escape(k), lambda m: line, text, count=1)
        if not n:
            text = text.rstrip() + '\r\n' + line + '\r\n'
    with open(path, 'w', encoding='utf-8', newline='') as f:      # the same file, so who may open it stays as it is
        f.write(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('auth_env')
    ap.add_argument('--app', default='')
    ap.add_argument('--title', default='BoilerMech Logistics')
    a = ap.parse_args()
    c = engine.settings()
    auth = engine.read_env(a.auth_env)
    app, own = a.app or c['_app'], HERE.parent / '.env'
    sha = lambda s: hashlib.sha256(s.encode()).hexdigest()          # noqa: E731
    mine = sql_admin.connect(c, c['DB_NAME'])
    theirs = sql_admin.connect(auth, auth.get('DB_NAME') or 'auth_db')
    m, t = mine.cursor(), theirs.cursor()
    try:
        token = str(c.get('AUTH_SERVICE_TOKEN') or '')
        t.execute('SELECT token_hash FROM apps WHERE name=?', (app,))
        row = t.fetchone()
        if not row or token.startswith('<') or row[0] != sha(token):
            token = secrets.token_urlsafe(32)
            t.execute('UPDATE apps SET token_hash=? WHERE name=?' if row else 'INSERT INTO apps(token_hash,name,title) VALUES(?,?,?)', (sha(token), app) if row else (sha(token), app, a.title))
        m.execute("SELECT id,username,email,display_name,password_salt,password_hash,auth_id FROM bm_users WHERE active=1 ORDER BY id")
        made = kept = 0
        without = []
        for uid, username, mail, name, salt, word, auth_id in m.fetchall():
            mail = str(mail or '').strip()
            if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', mail):
                without.append('%s (no e-mail address)' % username)
                continue
            t.execute('SELECT id FROM accounts WHERE email=?', (mail,))
            row = t.fetchone()
            if not row:
                old = 'pbkdf2$%s$%s' % (salt, word) if re.fullmatch(r'[0-9a-f]{16,128}', salt or '') and re.fullmatch(r'[0-9a-f]{64}', word or '') else None
                t.execute('SELECT 1 FROM accounts WHERE username=?', (username,))
                login = mail if t.fetchone() or len(username) > 100 else username
                t.execute("INSERT INTO accounts(username,name,email,status,password_hash) OUTPUT INSERTED.id VALUES(?,?,?,?,CAST(? AS NVARCHAR(600)))",
                          (login, (name or username)[:200], mail, 'ACTIVE' if old else 'INVITED', old))
                row = t.fetchone()
                made += 1
                if not old:
                    without.append('%s (no password yet: send the invitation from the admin screen)' % mail)
            else:
                kept += 1
            t.execute('INSERT INTO app_access(account_id,app) SELECT ?,? WHERE NOT EXISTS (SELECT 1 FROM app_access WHERE account_id=? AND app=?)', (row[0], app, row[0], app))
            if auth_id != str(row[0]):
                m.execute('UPDATE bm_users SET auth_id=? WHERE id=?', (str(row[0]), uid))
        theirs.commit()
        mine.commit()
    except BaseException:
        theirs.rollback()
        mine.rollback()
        raise
    finally:
        mine.close()
        theirs.close()
    write_env(own, {'AUTH_SERVICE_TOKEN': token, 'AUTH_SERVICE_URL': 'http://127.0.0.1:%s' % (auth.get('PORT') or 3090), 'LOGIN_MODE': 'shared'})
    print('Login service: %s is registered, %d accounts made, %d were there. People sign in with the password they have now.' % (app, made, kept))
    for x in without:
        print('  not ready to sign in:', x)
    return 0


if __name__ == '__main__':
    sys.exit(main())
