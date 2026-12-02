// 1C23: supplier quotes read the same on every PC — synthetic data only.
// · a quotation picture comes back read in several ways; the reading that adds up to the printed (grand) total wins,
//   readings that agree win over a lone one, a subtotal alone proves nothing, without proof the closest one is kept
// · a line with no amount of its own that makes the fees exceed the total is unticked (only one exact way)
// · totals must match to the cent (0.2 % let RM 2,983 pass for RM 2,979)
// · "Destination Charges (MYR) - Labuan" is a section bar, not an address
// · the cargo volume is "0.37M3" next to the dimensions, not "3 M3" in the terms; LCL equipment = quantity charged
global.window = globalThis;
const R = __dirname + '/../../';
require(R + 'web/fee_names.js'); require(R + 'web/quote_aligner.js'); require(R + 'web/quote_doc_parser.js');
const D = window.BMQuoteDoc;
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', JSON.stringify(info === undefined ? '' : info).slice(0, 300)); } };

// helpers copied from the page itself, so the test checks the code that runs in the browser
const src = require('fs').readFileSync(R + 'web/quotation_workbench.js', 'utf8');
const grab = n => { const i = src.indexOf('function ' + n + '('); let d = 0, j = src.indexOf('{', i); for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}') { d--; if (!d) break; } } return src.slice(i, j + 1); };
const BMQuoteDoc = D;
eval(grab('qaMailScore') + ';' + grab('qaGrandOk') + ';' + grab('qaMergeReadings') + ';' + grab('qaBestReading') + ';globalThis.qaBestReading=qaBestReading;');

let y = 0;
const L = (...cells) => ({ y: (y += 12), cells: cells.map(([t, x0]) => ({ t, x0, x1: x0 + Math.max(8, t.length * 4) })) });
const head = () => L(['Item', 0], ['Price', 240], ['Unit', 300], ['Remark', 380], ['Sub-Amount', 560]);
const row = (n, p, u, a, r) => L([n, 0], [p, 236], [u, 300], ...(r ? [[r, 380]] : []), ...(a ? [[a, 572]] : []));
function quote(rows, total, extra = []) {
  y = 0;
  return [{ page: 1, sheet: 'q.png', ocr: true, width: 600, lines: [head(), L(['Destination Charges (MYR) - Labuan', 0]), ...rows, ...extra, L(['Total (MYR)', 380], [total, 560])] }];
}
const good = [row('Bill Of Lading', '50.00', 'SET', '50.00'), row('Solas Charges', '2.00', 'M3/MT', '2.00'), row('Low Sulphur Surcharge', '49.00', 'M3/MT', '49.00'),
  row('Fumigation Fees', '40.00', 'M3/MT', ''), row('Acknowledgement Of DO', '50.00', 'M3/MT', '50.00')];
const sum = r => Math.round(r.lines.filter(l => l.use && l.rate != null && !l.notInTotal).reduce((a, l) => a + l.rate * (l.qty || l.qtyFromCargo || 1), 0) * 100) / 100;

// section bar ending in a state name
let r = D.parse({ pages: quote(good, '151.00') });
check('"Destination Charges (MYR) - Labuan" is a section', r.lines.every(l => /Destination Charges/.test(l.section)), r.lines.map(l => l.section));
// a line without a sub-amount, not in the total, is unticked
const fum = r.lines.find(l => /Fumigation/.test(l.description));
check('fee without its own amount and outside the total is unticked', fum && !fum.use && r.check.some(c => c.ok), { fum, check: r.check });
check('reason shown', fum && fum.reasons.some(x => /printed total/.test(x)));
// two ways to explain the difference: nothing is changed
r = D.parse({ pages: quote([...good, row('Container Charges', '40.00', 'M3/MT', '')], '191.00') });
check('two possible lines → nothing unticked, warning stays', r.lines.filter(l => /Fumigation|Container/.test(l.description)).every(l => l.use) && !r.check.some(c => c.ok), r.check);
// to the cent
r = D.parse({ pages: quote(good.filter(l => !/Fumigation/.test(l.cells[0].t)).concat([row('Rate Restoration Charges', '4.00', 'M3/MT', '4.00')]), '151.00') });
check('RM 155 is not RM 151', !r.check.some(c => c.ok), r.check);

// readings: the one that adds up wins; agreement wins; a subtotal is not proof; tie keeps the normal reading
const bad = good.map(l => ({ ...l, cells: l.cells.map(c => ({ ...c, t: c.t === '49.00' ? '19.00' : c.t })) }));
const pages = rows => quote(rows, '151.00')[0];
let pg = { ...pages(bad), alternates: [{ label: 'larger', lines: pages(good).lines }, { label: 'by column', lines: pages(good).lines }] };
r = qaBestReading([pg]);
check('reading that adds up wins over the normal one', r.readingLabel === 'larger' && sum(r) === 151 && r.readings === 3, [r.readingLabel, sum(r)]);
pg = { ...pages(good), alternates: [{ label: 'larger', lines: pages(good).lines }] };
r = qaBestReading([pg]);
check('tie keeps the normal reading', r.readingLabel === '' && sum(r) === 151, r.readingLabel);
pg = { ...pages(bad), alternates: [] };
r = qaBestReading([pg]);
check('a single reading is used as it is', r.readings === 1 && r.readingLabel === '');
// nothing adds up: the closest to the printed total
const worse = good.map(l => ({ ...l, cells: l.cells.map(c => ({ ...c, t: c.t === '50.00' ? '950.00' : c.t })) }));
pg = { ...pages(worse), alternates: [{ label: 'cleaned', lines: pages(bad).lines }] };
r = qaBestReading([pg]);
check('without proof the reading closest to the printed total is kept', r.readingLabel === 'cleaned', [r.readingLabel, sum(r)]);
// a subtotal alone is not proof when a larger grand total is printed
y = 0;
const sub = [{ page: 1, sheet: 'q', ocr: true, width: 600, lines: [head(), L(['Origin Charges (MYR)', 0]), row('Terminal Handling Charges', '100.00', 'SET', '100.00'),
  L(['Subtotal (MYR)', 380], ['100.00', 560]), L(['Destination Charges (MYR) - Miri', 0]), row('Bill Of Lading', '50.00', 'SET', '50.00'), L(['Total (MYR)', 380], ['150.00', 560])] }];
const onlyOrigin = { ...sub[0], lines: sub[0].lines.filter(l => !/Bill Of Lading/.test(l.cells[0].t)) };
pg = { ...onlyOrigin, alternates: [{ label: 'larger', lines: sub[0].lines }] };
r = qaBestReading([pg]);
check('matching only a subtotal is not proof — the full reading wins', r.readingLabel === 'larger' && sum(r) === 150, [r.readingLabel, sum(r)]);

// cargo volume and equipment (LCL)
const mail = ['NO\tITEM\tPER M3\tEST CHARGES BASED ON MIN 1M3', '1\tOcean freight (@ Min 1 M3) - BINTULU\tRM 270/M3/TON\tRM270.00', '2\tBL FEE\tRM80/BL\tRM80.00',
  'TOTAL CHARGES (before SST)\tRM350.00', 'CARGO DIMENSION (AS PER ADVICE): 1.34M X 0.54M X 0.51M', '0.37M3', 'GW: 402 KGS', 'TERM AND CONDITION: -',
  '*\tThe above rate is based on per M3/1000kgs (whichever is higher). Minimum charge of 1.0 M3/1000kgs per consignment.',
  '*\tSubject to Heavy lift / Oversize surcharges if cargo exceeding 2.5 tons/3 M3 per unit basis.'].join('\n');
r = D.parse(mail, { subject: 'ST7085 Seafreight charges from door BSB to door Bintulu (LCL)' });
check('volume 0.37 m³ from the line under the dimensions, not 3 M3 from the terms', r.facts.volumeCbm === 0.37, r.facts);
check('LCL equipment = the 1 M3 charged (minimum), not 0.4', r.facts.equipment && r.facts.equipment[0].qty === 1, r.facts.equipment);
check('fees add up', r.check.some(c => c.ok), r.check);

console.log(`V1C23 QUOTE STABILITY JS TESTS: ${pass} passed, ${fail} failed`);
if (fail) process.exitCode = 1;
