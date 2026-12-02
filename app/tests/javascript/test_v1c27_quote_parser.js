// 1C27 quotation reader: formats seen in the new test sets — synthetic data only.
global.window = globalThis;
const R = __dirname + '/../../';
require(R + 'web/fee_names.js'); require(R + 'web/quote_aligner.js'); require(R + 'web/quote_doc_parser.js');
const D = window.BMQuoteDoc, A = window.BMQuoteAligner;
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', JSON.stringify(info === undefined ? '' : info).slice(0, 400)); } };
const C = (t, x0, w) => ({ t, x0, x1: x0 + (w || Math.max(8, t.length * 4)) });
let y = 0; const L = (...cells) => ({ y: (y += 14), cells });
const parse = (pages, o) => D.parse({ pages }, o || {});
const used = r => r.lines.filter(l => l.use && l.rate != null);

// a table whose header is printed again at the top of page 2 (it is not page furniture)
y = 0;
const head = () => L(C('No', 17, 10), C('Description', 47, 60), C('Unit Price (RM)', 420, 60), C('Amount (RM)', 532, 50));
const p1 = [head(), L(C('1', 17), C('Survey Fee', 47), C('825.00', 449, 25), C('825.00', 556, 25)), L(C('2', 17), C('Gate Charges', 47), C('605.00', 449, 25), C('605.00', 556, 25)), L(C('11', 17), C('Permit Application', 47), C('845.00', 449, 25), C('845.00', 556, 25))];
y = 0;
const p2 = [head(), L(C('12', 17), C('VGM Submission', 47), C('594.00', 449, 25), C('594.00', 556, 25)), L(C('Total', 454), C('2,869.00', 548, 30))];
let r = parse([{ page: 1, width: 600, lines: p1 }, { page: 2, width: 600, lines: p2 }]);
check('repeated header still reads the table', used(r).map(l => l.rate).join() === '825,605,845,594' && r.check[0].ok, used(r).map(l => [l.description, l.rate]));
check('survey and courier are fee families', A.family('Survey Fee') === 'SURVEY_INSPECTION' && A.family('Courier Fee') === 'COURIER');

// the "Description" heading itself unread; "Qy" for Qty; "Amount (ro)"
y = 0;
r = parse([{ page: 1, width: 504, lines: [L(C('INo', 14, 8), C('Qy', 276, 12), C('UNIT', 306, 18), C('Unit Price (MYR)', 350, 60), C('Amount (ro)', 440, 50)),
  L(C('2', 14), C('Terminal Handling Charges (Origin)', 39, 110), C('3', 278), C('20FT', 306), C('16.00', 385, 20), C('48.00', 474, 20)),
  L(C('3', 14), C('Seal Fee', 39), C('1', 278), C('SET', 306), C('29.00', 384, 20), C('29.00', 474, 20))] }]);
check('table read without the Description heading', used(r).map(l => [l.rate, l.qty, l.total].join('/')).join() === '16/3/48,29/1/29', used(r).map(l => [l.description, l.rate, l.qty, l.total]));

// amounts with the decimal point lost ("6400" for 64.00) and a misread price, settled by the printed total
y = 0;
r = parse([{ page: 1, width: 600, lines: [L(C('No', 16, 8), C('Description', 46, 40), C('Qty', 326, 12), C('UNIT', 363, 18), C('Unit Price (MYR)', 412, 60), C('Amount (MYR)', 526, 50)),
  L(C('1', 18), C('Terminal Handling Charges', 46), C('2', 331), C('40HC', 363), C('32.00', 456, 20), C('6400', 564, 18)),
  L(C('2', 17), C('Export Declaration (K2)', 46), C('1', 331), C('SET', 364), C('83.00', 457, 20), C('43.00', 564, 20)),
  L(C('3', 17), C('LCL Handling Charges', 46), C('2', 330), C('CBM', 363), C('23.00', 456, 20), C('5800', 564, 18)),
  L(C('Sub Total', 400), C('205.00', 560, 25))] }]);
const by = Object.fromEntries(used(r).map(l => [l.description.split(' ')[0], l]));
check('decimal point restored', by.Terminal.total === 64 && by.Terminal.rate === 32, by.Terminal);
check('misread price mended from its amount to reach the total', by.LCL.rate === 29 && by.LCL.rateAsPrinted === 23 && /check it/.test(by.LCL.warnings[0]), by.LCL);
check('a right price with a wrong amount stays', by.Export.rate === 83, by.Export);
check('the total now adds up', r.check[0].ok, r.check);

// "Fumigation (if required) | SET | Excluded" in a header table; "Subject to actual" lines; "Destination Charges." heading
y = 0;
r = parse([{ page: 1, width: 600, lines: [L(C('No', 17, 8), C('Description', 47, 40), C('Qty', 326, 12), C('Unit', 363, 18), C('Unit Price (RM)', 424, 60), C('Amount (RM)', 536, 50)),
  L(C('9', 17), C('Documentation Fee', 47), C('1', 331), C('SET', 365), C('34.00', 457, 20), C('34.00', 565, 20)),
  L(C('10', 18), C('Fumigation (if required)', 47), C('SET', 365), C('Excluded', 554, 30))] }]);
const fum = r.lines.find(l => /Fumigation/.test(l.description));
check('status in the amount column is a line', fum && fum.use === false && fum.status === 'excluded' && fum.description === 'Fumigation (if required)', fum);
r = D.parse('Destination Charges.\n7) Cost Recovery Surcharge : RM 7.00/ M3 x 4 = RM 28.00\n8) Fumigation (if required) : Subject to actual\nAll rates are subject to change.\nTotal : RM 28.00', {});
const fum2 = r.lines.find(l => /Fumigation/.test(l.description));
check('"Subject to actual" fee line kept, not a sentence', fum2 && fum2.use === false && fum2.status === 'at-cost' && fum2.description === 'Fumigation (if required)', r.lines);
check('heading ending in a period', r.lines[0].section === 'Destination Charges', r.lines[0]);
check('decimal comma not split', r.lines.filter(l => l.rate != null).length === 1 && r.lines[0].rate === 7, r.lines.map(l => [l.description, l.rate]));
r = D.parse('Insurance not included unless stated.\nHandling Charges : Included', {});
check('"not included" never reads as included', !r.lines.some(l => l.status === 'included' && /Insurance/.test(l.description)), r.lines.map(l => [l.description, l.status, l.use]));

// FCL rate sheet: the cargo line says which container size is shipped
y = 0;
r = parse([{ page: 1, width: 600, lines: [L(C('Shipment', 17), C(': FCL 2 x 40HC', 81, 60)), L(C('Cargo / Equipment : 2 x 40HC', 17, 120)),
  L(C('Description', 17, 40), C('20GP', 316, 16), C('40GP', 401, 16), C('40HC', 486, 16), C('Remark', 578, 20)),
  L(C('Ocean Freight Port Klang - Ho Chi Minh', 17, 150), C('856.00', 312, 25), C('1,492.00', 389, 30), C('1,492.00', 474, 30), C('per cntr', 527, 30)),
  L(C('Terminal Handling Charges', 17, 100), C('487.00', 312, 25), C('684.00', 397, 25), C('684.00', 482, 25), C('per cntr', 527, 30))] }]);
const fcl = used(r);
check('only the shipped size is ticked, with the container count', fcl.length === 2 && fcl.every(l => l.uom === '40HC' && l.qtyFromCargo === 2), fcl.map(l => [l.description, l.uom, l.qtyFromCargo]));

// "Transportation to:" with the delivery address and the price on the lines below is a charge, not a section heading
y = 0;
r = parse([{ page: 1, width: 600, lines: [L(C('Item', 2), C('Price', 238), C('Remark', 382), C('Sub-Amount', 558)),
  L(C('Destination Charges (MYR)', 1, 100)), L(C('Bill Of Lading', 0, 60), C('50.00', 237, 22), C('50.00 SET', 294, 40), C('50.00', 581, 22)),
  L(C('Transportation to:', 0, 70)), L(C('Example Trading Sdn Bhd,', 2, 90)),
  L(C('Lot 9, Jalan Contoh 3,', 2, 90), C('1,500.00 per trip', 284, 60), C('1,500.00', 571, 30)), L(C('98000 Miri, Sarawak.', 2, 80)),
  L(C('Total', 382, 20), C('1,550.00', 563, 30))] }]);
check('"Transportation to:" + address + price is a charge', used(r).some(l => l.rate === 1500 && /^Transportation to/.test(l.description)) && r.check[0].ok, used(r).map(l => [l.description, l.rate]));
// readings combined line by line (the workbench)
const src = require('fs').readFileSync(R + 'web/quotation_workbench.js', 'utf8');
const grab = n => { const i = src.indexOf('function ' + n + '('); let d = 0, j = src.indexOf('{', i); for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}') { d--; if (!d) break; } } return src.slice(i, j + 1); };
const BMQuoteDoc = D;
eval(grab('qaMailScore') + ';' + grab('qaGrandOk') + ';' + grab('qaMergeReadings') + ';' + grab('qaBestReading') + ';globalThis.qaBestReading=qaBestReading;');
const page = (a, b) => { y = 0; return { page: 1, width: 600, lines: [L(C('Item', 0), C('Price', 240), C('Unit', 300), C('Remark', 380)), L(C('Bill Of Lading', 0, 60), C(a, 236, 22), C('SET', 300, 14)), L(C('Terminal Handling Charges', 0, 100), C(b, 236, 22), C('SET', 300, 14)), L(C('Total (MYR)', 380, 40), C('133.00', 560, 25))] }; };
const p = page('50.00', '23.00'); p.alternates = [{ label: 'larger', lines: page('60.00', '83.00').lines }];
r = qaBestReading([p]);
check('readings combined: each line from the reading that makes the total', r.lines.filter(l => l.use).map(l => l.rate).join() === '50,83' && r.readingLabel === 'combined readings', r.lines.map(l => [l.description, l.rate]));
const p3 = page('50.00', '23.00'); p3.alternates = [{ label: 'larger', lines: page('51.00', '24.00').lines }];
r = qaBestReading([p3]);
check('no combination reaches the total: nothing is changed', r.lines.filter(l => l.use).map(l => l.rate).join() === '50,23', r.lines.map(l => [l.description, l.rate]));

console.log(`test_v1c27_quote_parser: ${pass} passed, ${fail} failed`);
if (fail) process.exit(1);
