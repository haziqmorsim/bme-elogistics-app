'use strict';
// Reads one line (the admin password) from standard input and writes its argon2id hash, for ADMIN_PASSWORD_HASH in the .env.
const { hash, weak } = require('../src/passwords');
let text = '';
process.stdin.setEncoding('utf8').on('data', (d) => { text += d; }).on('end', async () => {
  const p = text.replace(/^\uFEFF/, '').replace(/\r?\n[\s\S]*$/, '');
  if (weak(p)) { console.error('Use at least 12 characters, and not a common password.'); process.exit(3); }
  process.stdout.write(await hash(p));
});
