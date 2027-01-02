/* 1D87 · the number on "Approve the … fees that agree" is the number that is approved; a fee that was moved by hand says who did it. Synthetic data only. */
const fs = require('fs'), path = require('path');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), js = read('invoice_verification.js');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 600)); } };
const src = /const vxAgrees=([^\n]*);/.exec(js); check('one place says what agrees', !!src);
const agrees = new Function('lineBlockers', 'return ' + src[1])(l => (l && l.stop) || []);
check('the answer of the server counts', agrees({ className: 'matched' }, { agrees: 'yes' }) === true && agrees({ className: 'matched' }, { agrees: 'hand' }) === false && agrees({ className: 'matched' }, { agrees: '' }) === false);
check('… with an open point it is not among them', agrees({ className: 'matched' }, { agrees: 'yes', stop: ['x'] }) === false);
check('… an answer without it is counted as before', agrees({ className: 'matched' }, {}) === true && agrees({ className: 'variance' }, {}) === false);
check('the button is counted with it', /clear=d\.rows\.filter\(r=>vxAgrees\(r,L2\.get\(r\.id\)\)\)\.length/.test(js));
check('the manager reads who put it there', /r\.agrees==='hand'&&q\?`<p>\$\{esc\(r\.matchedBy\|\|'A person'\)\} put it beside/.test(js) && /!approved&&!userCanExplain&&r\.agrees/.test(js));
check('the note under "Review & add to Journey" does not touch it', /\.vx-btn\+\.vx-post-note\{margin-top:10px\}/.test(read('bm_cobalt.css')));
check('the stamp of a job waits for the review once the manager approved it, as in the list', /R\.seal\(doc,\{pending:approved,/.test(read('quotation_workbench.js')));
console.log(`1D87: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
