/* 1D76 · found while the film was made: the fee that opens by itself after a saved reason is the next one of the list and shows its question at once
   (it stood at its top, and it jumped by the lines of the invoice), and words hidden with a size of 0 stay hidden ("+ incl." stood on the amount). */
const fs = require('fs'), path = require('path'), vm = require('vm'), W = path.join(__dirname, '..', '..', 'web');
const web = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 500)); } };
const iv = web('invoice_verification.js'), cut = (a, b) => { const i = iv.indexOf(a), j = iv.indexOf(b, i); return i < 0 || j < 0 ? '' : iv.slice(i, j); };
{ const L = [{ id: 'thc', needsExplanation: true }, { id: 'storage', needsExplanation: true }, { id: 'haulage', needsExplanation: true }, { id: 'sea', needsExplanation: false }];
  const f = open => vm.runInNewContext('(' + cut('function toExplain(from,all=false){', '/** … opened with the question') + ')', { feeNavIds: () => L.map(x => ({ ...x, needsExplanation: x.needsExplanation && !open.includes(x.id) })), state: { record: { lines: L } }, lineBlockers: l => l.b || [] });
  const ids = (from, done = []) => f(done)(from).map(x => x.id).join();
  check('from the first fee to the second one of the list', ids('thc', ['thc']) === 'storage,haulage', ids('thc', ['thc']));
  check('… at the end it goes round to what was left out', ids('haulage', ['haulage']) === 'thc,storage', ids('haulage', ['haulage']));
  check('… nothing is open yet: the first one', ids('', []) === 'thc,storage,haulage', ids('', []));
  check('… all explained: none', ids('sea', ['thc', 'storage', 'haulage']) === '');
  L[3].b = ['Reviewer must inspect the uploaded transport evidence'];   // 1D81: its delivery order was found in the PDF, nobody has looked at it
  check('… a delivery order that nobody has looked at comes after the reasons', ids('thc', ['thc']) === 'storage,haulage,sea' && ids('haulage', ['thc', 'storage', 'haulage']) === 'sea', ids('thc', ['thc'])); }
check('after a saved reason the next fee opens with its question in sight', /if\(here\)sideNext\(lineId\);/.test(iv) && /const L=toExplain\(lineId\),next=L\.find\(x=>x\.id===lineId\)\|\|L\[0\];if\(next\)\{showToExplain\(next\.id\);return\}/.test(iv));
check('… the same way as with the button', /function showToExplain\(id\)\{\s*showSide\(id\);/.test(iv) && (iv.match(/showToExplain\(/g) || []).length === 3, (iv.match(/showToExplain\(/g) || []).length);
{ const run = (cls, key) => { const log = [], el = n => ({ focus: () => log.push(n) }), side = { querySelector: q => q === '.bm-proof-file' ? el('file') : q === '.bm-explain-text' ? el('text') : null };
    vm.runInNewContext(cut('function showToExplain(id){', 'function openNextExplanation(') + ';showToExplain("a")', { showSide: () => log.push('open'), feeNavIds: () => [{ id: 'a', className: cls, diagnostic: { key } }], setTimeout: f => f(), E: () => side, sideSettle: () => log.push('settle') }); return log.join(); };
  check('a difference: the cursor stands in the field of the reason', run('variance') === 'open,text,settle' && run('unmatched') === 'open,text,settle', run('variance'));
  check('only the paper of the trip is missing: it stands on its file', run('evidence', 'service') === 'open,file,settle' && run('evidence', 'split') === 'open,text,settle', [run('evidence', 'service'), run('evidence', 'split')]); }
{ const bad = []; let n = 0;
  for (const f of fs.readdirSync(W).filter(f => /\.(css|html)$/.test(f))) for (const m of web(f).matchAll(/\{[^{}]*font-size:0(?:px)?(?:!important)?[;}][^{}]*/g)) { n++; if (!/font-size-adjust:none/.test(m[0])) bad.push(f + ' ' + m[0].slice(0, 90)); }
  check('words hidden with a size of 0 stay hidden although the figures have one height (font-size-adjust)', n >= 5 && !bad.length, [n, bad]); }
check('approved: the note says it in words', /action==='finalize'\?'Approved and locked\.'/.test(web('quotation_workbench.js')));
console.log(`1D76: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
