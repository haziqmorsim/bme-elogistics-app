/* 1C40 · The quotation's history check: the quote's own km (picked route, else the route survey), a lorry fee on a sea
   shipment takes its road leg, its lorry size, and the per-km comparison block. Functions taken from
   quotation_workbench.js; synthetic quotation. */
'use strict';
const fs = require('fs'), path = require('path');
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else { fail++; console.log('FAIL', name, detail === undefined ? '' : JSON.stringify(detail)); } };
global.window = global;
require(path.join(__dirname, '../../web/bm_lorry.js'));
const src = fs.readFileSync(path.join(__dirname, '../../web/quotation_workbench.js'), 'utf8');
const take = name => { const i = src.indexOf('function ' + name + '('); if (i < 0) throw new Error(name); let d = 0, j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) { if (src[k] === '{') d++; else if (src[k] === '}') { d--; if (!d) return src.slice(i, k + 1); } } };
const kmf = /const KMF=[^\n]+/.exec(src)[0];
global.esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
global.MONEY = v => Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
global.price = (b) => Number(b.rate) * Number(b.qty);
eval(kmf.replace('const KMF', 'global.KMF') + ';' + take('quoteMeasures').replace('function quoteMeasures', 'global.quoteMeasures=function') + ';'
  + take('historyPerKm').replace('function historyPerKm', 'global.historyPerKm=function'));

const fee = (name, extra = {}) => ({ sec: { name: 'Transport' }, row: { name, tonnage: '', lengthFt: '', ...extra } });
global.doc = { meta: { route: { km: 284, mode: 'road', engine: 3 } } };
let m = quoteMeasures(fee('Transportation 20T 40FT'), { rate: '1800', qty: '1', uom: 'TRIP' });
check('picked road route: its km, the lorry size, RM per km and per t·km', m.km === 284 && m.t === 20 && Math.abs(m.perKm - 1800 / 284) < 1e-9
  && Math.abs(m.perTkm - 1800 / (20 * 284)) < 1e-12 && m.label === 'road distance', m);
m = quoteMeasures(fee('Transportation 10 ton lorry'), { rate: '900', qty: '2', uom: 'TRIPS' });
check('trips billed: ÷ trips', m.trips === 2 && Math.abs(m.perKm - 1800 / (284 * 2)) < 1e-9 && m.t === 10, m);
global.doc = { meta: { route: { km: 1628.3, mode: 'road+sea', engine: 3, legs: [{ mode: 'road', km: 45.1, from: '', to: 'Westports (Port Klang)' }, { mode: 'sea', km: 1583.2 }] } } };
m = quoteMeasures(fee('Haulage to port 20T'), { rate: '900', qty: '1', uom: 'TRIP' });
check('a lorry fee on a sea shipment: the road leg to the port', m.km === 45.1 && /to the port/.test(m.label), m);
m = quoteMeasures({ sec: { name: 'Destination charges' }, row: { name: 'Delivery to site' } }, { rate: '900', qty: '1', uom: 'TRIP' });
check('… a delivery with no road after the sea: no km (not the sea distance)', m.km === null, m);
m = quoteMeasures({ sec: { name: 'Freight' }, row: { name: 'Ocean freight 40HC' } }, { rate: '5000', qty: '1', uom: 'CTR' });
check('another fee: the whole route', m.km === 1628.3 && m.t === null && /whole route/.test(m.label), m);
global.doc = { meta: {} };
m = quoteMeasures(fee('Transportation 20T'), { rate: '1800', qty: '1', uom: 'TRIP' }, { km: 284, mode: 'road', legs: [] });
check('typed Origin / Destination: the route survey km, said so', m.km === 284 && /route survey/.test(m.label), m);
m = quoteMeasures(fee('Transportation 20T'), { rate: '1800', qty: '1', uom: 'TRIP' }, null);
check('no route at all: no km, not guessed', m.km === null && m.perKm === null, m);

const html = historyPerKm({ km: 284, t: 20, trips: 1, label: 'road distance', perKm: 1800 / 284, perTkm: 1800 / (20 * 284) },
  [{ perKm: 5.99 }, { perKm: 6.09 }, { perKm: null }], [{ perKm: 5.0, perTkm: 0.25 }, { perKm: 7.0, perTkm: 0.35 }, { perKm: 6.0, perTkm: 0.3 }]);
check('the block: this quote, this route before (median), other routes (median), the guide price', /RM 6\.34 \/ km/.test(html) && /RM 6\.04 \/ km/.test(html)
  && /median of 2 line/.test(html) && /RM 6\.00 \/ km/.test(html) && /RM 1,704\.00/.test(html) && /a guide, not a price/.test(html), html);
check('… per tonne-km for a lorry', /RM 0\.317/.test(html) && /RM 0\.300/.test(html), html);
check('… “this quote +x%” against each median', /this quote \+4\.9%/.test(html) && /this quote \+5\.6%/.test(html), html);
console.log(`V1C40 QUOTE KM TESTS: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
