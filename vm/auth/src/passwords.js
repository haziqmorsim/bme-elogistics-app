'use strict';
// argon2id (OWASP: 19 MiB, 2 passes). A password that came over from the old system was kept there as PBKDF2-SHA256; that
// value is put inside argon2id at once ("legacy$salt$argon2id…"), and the password gets a plain argon2id at the next sign-in.
const crypto = require('node:crypto');
const { argon2id, argon2Verify } = require('hash-wasm');

const COST = { parallelism: 1, iterations: 2, memorySize: 19456, hashLength: 32, outputType: 'encoded' };
const hash = (secret) => argon2id({ password: secret.normalize('NFC'), salt: crypto.randomBytes(16), ...COST });
const verify = (secret, encoded) => argon2Verify({ password: secret.normalize('NFC'), hash: encoded }).catch(() => false);
const pbkdf2 = (password, salt) => new Promise((ok, no) => {
  crypto.pbkdf2(Buffer.from(password, 'utf8'), Buffer.from(salt, 'hex'), 350000, 32, 'sha256', (e, k) => (e ? no(e) : ok(k.toString('hex'))));
});

/** pbkdf2$<salt>$<hash>, as it was copied from the old system -> legacy$<salt>$<argon2id of that hash> */
async function wrapLegacy(stored) {
  const m = /^pbkdf2\$([0-9a-f]{16,128})\$([0-9a-f]{64})$/.exec(stored);
  return m ? `legacy$${m[1]}$${await hash(m[2])}` : null;
}

let nobody = null;
/** Is it the right password? Takes about as long when there is no such account. */
async function check(password, stored) {
  if (!stored) {
    nobody = nobody || await hash(crypto.randomBytes(16).toString('hex'));
    await verify(password, nobody);
    return { ok: false, renew: false };
  }
  const m = /^legacy\$([0-9a-f]+)\$(\$argon2id\$.+)$/.exec(stored);
  if (m) return { ok: await verify(await pbkdf2(password, m[1]), m[2]), renew: true };
  return { ok: stored.startsWith('$argon2id$') && await verify(password, stored), renew: false };
}

// what everybody tries first, and what is easy to guess for this company or this person
const COMMON = ['password', 'passw0rd', 'p@ssw0rd', 'p@ssword', 'qwerty', 'qwertz', 'asdfgh', 'zxcvbn', '1q2w3e', 'q1w2e3', 'letmein', 'welcome', 'iloveyou', 'administrator', 'admin123', 'changeme', 'abc123', 'abcd1234',
  'football', 'baseball', 'superman', 'princess', 'sunshine', 'dragon', 'monkey', 'trustno1', 'whatever', 'malaysia', 'selangor', 'boilermech', 'autopro', 'logistic', '123456', '654321', '111111', '000000', '112233', '987654'];
function weak(password, about = []) {
  if (typeof password !== 'string' || [...password].length < 12) return true;
  const p = password.normalize('NFKC').toLowerCase();
  if (new Set(p).size < 5) return true;
  let rest = p;
  for (const w of [...COMMON, ...about.map((x) => String(x || '').toLowerCase()).filter((x) => x.length >= 4)]) rest = rest.split(w).join('');
  return rest !== p && rest.replace(/[^\p{L}]/gu, '').length < 6; // little is left when the easy words, numbers and signs are taken away
}
module.exports = { hash, verify, check, wrapLegacy, weak };
