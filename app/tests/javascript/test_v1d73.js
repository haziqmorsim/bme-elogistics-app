/* 1D73 · a proof is kept as what it is: the kind of document follows the name of the file, and the fee it is for. A delivery order that was attached as
   "Other supporting document" was no proof of the trip, and the manager could not approve the lorry. Synthetic names only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const src = fs.readFileSync(path.join(__dirname, '..', '..', 'web', 'invoice_verification.js'), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 500)); } };
const cut = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i); return i < 0 || j < 0 ? '' : src.slice(i, j); };
const T = vm.runInNewContext(cut('const SIDE_SUPPORT_TYPES=', 'function sideSupportList') + cut('const sideSupportFields=', '// 1D21: the amount of a fee') + ';({proofKind,supportLabel,sideSupportFields})');
for (const [f, k] of [['Delivery order DO-2701-118.pdf', 'DO'], ['DO_118.pdf', 'DO'], ['do118.jpg', 'DO'], ['surat hantaran 12.pdf', 'DO'], ['POD-118.pdf', 'POD'], ['proof of delivery.png', 'POD'], ['Gate pass 7.png', 'GATE_PASS'], ['trip record.pdf', 'TRIP_RECORD'],
  ['Revised quotation.pdf', 'REVISED_QUOTE'], ['what to do.pdf', ''], ['download.pdf', ''], ['IMG_2001.jpg', ''], ['', ''], [undefined, '']]) check(`"${f}"`, T.proofKind(f) === k, T.proofKind(f));
check('a lorry: a delivery order is meant', /<option value="DO" selected>/.test(T.sideSupportFields(true)) && !/selected/.test(T.sideSupportFields(false)));
check('the list says the kind in words', T.supportLabel('DO') === 'Delivery Order' && T.supportLabel('OTHER') === 'Other supporting document' && T.supportLabel('X') === 'X');
check('the fee it is for decides what is offered first', /sideSupportFields\(study\.transport\)/.test(src));
check('what somebody chose stays', /e\.target\.dataset\.own='1'/.test(src) && /!s\.dataset\.own/.test(src));
console.log(`1D73: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
