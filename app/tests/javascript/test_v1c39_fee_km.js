/* 1C39 · BMRouteTable.feeKm — the km one fee is divided by, the same in the fee details, its map card and Insights.
   Uses the real route survey (route_km_data.js); the records are synthetic. */
'use strict';
const path = require('path'), fs = require('fs');
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else { fail++; console.log('FAIL', name, detail === undefined ? '' : JSON.stringify(detail)); } };
global.window = global;
global.document = { readyState: 'complete', addEventListener() {} };
global.setTimeout = () => 0;
require(path.join(__dirname, '../../web/route_km_data.js'));
require(path.join(__dirname, '../../web/route_km_table.js'));
const T = window.BMRouteTable, R = window.BM_ROUTE_KM.routes;
const near = (a, b) => Math.abs(a - b) < 1e-6;

const ship = { origin: 'Boilermech, Subang', dest: 'Miri', netRM: 270 };
let f = T.feeKm({ ...ship, code: '05A' });
check('sea freight: the whole route (road to Westports + sea)', near(f.km, R['BM>PK'].km + R['PK>S_MIRI'].km) && f.scope === 'route' && f.trips === 1, f);
check('… the tile says the same km and RM per km', T.feeKmHtml({ ...ship, code: '05A' }).includes(f.km.toLocaleString('en-MY', { maximumFractionDigits: 1 }) + ' KM')
  && T.feeKmHtml({ ...ship, code: '05A' }).includes('RM ' + (270 / f.total).toFixed(2) + ' per km'), T.feeKmHtml({ ...ship, code: '05A' }));
f = T.feeKm({ ...ship, code: '02A', quantity: 2, uom: 'TRIPS', netRM: 1000 });
check('origin trucking on a sea shipment: the road to the port × trips (not the sea)', f.km === R['BM>PK'].km && near(f.total, 2 * R['BM>PK'].km) && /road leg/.test(f.label), f);
f = T.feeKm({ origin: 'Surabaya', dest: 'Boilermech, Subang', code: '07A' });
check('delivery after an import: the road from the port', f.km === R['BM>PK'].km && f.scope === 'line', f);
f = T.feeKm({ origin: 'Surabaya', dest: 'Boilermech, Subang', code: '02A' });
check('origin trucking abroad is not guessed', f.km === null && /no road before the sea/.test(f.reason), f);
f = T.feeKm({ origin: 'BACRE Gebeng', dest: 'Boilermech', code: '02B', quantity: 1, uom: 'TRIP' });
check('a road trip: the surveyed road', f.km === R['BACRE>BM'].km && f.total === f.km, f);
f = T.feeKm({ origin: 'X', dest: 'Y', code: '02A', anchors: { distanceKm: 282, distanceBasis: 'Road km from Invoice Intelligence' } });
check('the road km kept with the fee first', f.billed && f.total === 282 && f.label === 'Road km from Invoice Intelligence', f);
f = T.feeKm({ origin: 'X', dest: 'Y', code: '02A', quantity: 3, uom: 'TRIPS', anchors: { distanceKm: 45 } });
check('… it is one trip: × the trips billed', f.total === 135 && f.trips === 3, f);
f = T.feeKm({ origin: 'X', dest: 'Y', code: '02A', anchors: { chargeableDistanceKm: 300, distanceKm: 282 } });
check('chargeable km before km', f.total === 300, f);
f = T.feeKm({ origin: 'X', dest: 'Y', code: '02A', quantity: 320, uom: 'KM' });
check('a quantity in KM is the km billed', f.billed && f.total === 320, f);
f = T.feeKm({ origin: 'Port Klang', dest: 'Port Klang', code: '04E' });
check('same place: no km, with the reason', f.km === null && /same place/.test(f.reason), f);
check('the tile says why there is no km', /Not recorded · same place/.test(T.feeKmHtml({ origin: 'Port Klang', dest: 'Port Klang', code: '04E' })));

// Insights per km takes the km from the same place
const ins = fs.readFileSync(path.join(__dirname, '../../web/insights_map3d.js'), 'utf8');
check('Insights per km uses BMRouteTable.feeKm', /BMRouteTable\.feeKm\(r\)/.test(ins));
console.log(`V1C39 FEE KM TESTS: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
