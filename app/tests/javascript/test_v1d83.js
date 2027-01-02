// 1D83 · AI Verification: when the fees are in Journey the long form goes away, and the page shows what was done instead of a place far below it
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 500)); } };
const src = fs.readFileSync(path.join(__dirname, '../../web/invoice_verification.js'), 'utf8');
const at = src.indexOf("/journey`,{"), part = src.slice(at, at + 1400);
check('the fees are sent to Journey', at > 0);
const render = part.indexOf('render();'), look = part.search(/querySelector\('\.vx-post-panel'\)\?\.scrollIntoView\(/);
check('the page is drawn again, then the box "Added to Journey" comes into sight', render > 0 && look > render, { render, look });
check('only when this invoice is still open', /if\(state\.record\?\.id===rec\.id\)\{[^}]*render\(\);\s*E\('review'\)/.test(part));
check('the box that is shown has the word and the way to Journey', /receipt\?'Added to Journey'/.test(src) && /class="vx-action vx-action-done vx-post-panel">\$\{header\}\s*<div class="vx-post-result">/.test(src));
console.log(`test_v1d83: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
