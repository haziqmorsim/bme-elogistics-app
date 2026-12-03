/* 1C41 · The same numbers everywhere: one km format at every size (the map card says 20,605.8 km like the fee's tile),
   a crane hire is not a lorry trip, Jakarta is a place on the cost map. Synthetic records; public place data only. */
'use strict';
const path = require('path'), fs = require('fs'), vm = require('vm');
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else { fail++; console.log('FAIL', name, detail === undefined ? '' : JSON.stringify(detail)); } };
const web = f => fs.readFileSync(path.join(__dirname, '..', '..', 'web', f), 'utf8');

// km format — bm_places.js (the map card)
const store = {};
const ctx = { console, setTimeout, clearTimeout, URLSearchParams,
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } },
  document: { currentScript: null, head: { append() {} }, addEventListener() {}, documentElement: { getAttribute: () => 'light' } }, addEventListener() {}, innerHeight: 800, innerWidth: 1200 };
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(web('bm_places_data.js'), ctx); vm.runInContext(web('bm_places.js'), ctx);
const P = ctx.BMPlaces;
check('a long sea route keeps its decimal (the same as the fee tile)', P.fmtKm(20605.8) === '20,605.8 km' && P.fmtKm(20650.94) === '20,650.9 km', P.fmtKm(20605.8));
check('… short and whole numbers as before', P.fmtKm(45.1) === '45.1 km' && P.fmtKm(330) === '330 km' && P.fmtKm(1628.3) === '1,628.3 km');
const qw = web('quotation_workbench.js'), rk = web('road_km.js');
check('the quotation list shows the same one decimal', qw.includes("Number(x.distanceKm).toLocaleString('en-MY',{maximumFractionDigits:1})") && !qw.includes("Number(x.distanceKm).toLocaleString('en-MY',{maximumFractionDigits:0})"));
check('the road-km check shows one decimal', rk.includes("km.toLocaleString('en-MY',{maximumFractionDigits:1})"));

// which fees are lorry trips — route_km_table.js
const g = { document: { readyState: 'complete', addEventListener() {} }, setTimeout: () => 0, console };
g.window = g; vm.createContext(g);
vm.runInContext(web('route_km_data.js'), g); vm.runInContext(web('route_km_table.js'), g);
const T = g.BMRouteTable;
const ship = { origin: 'Boilermech, Subang', dest: 'Surabaya', netRM: 2500 };
check('a crane hire that loads a lowbed is not a lorry trip', !T.isTrip({ ...ship, code: '01B', description: 'CRANE HIRE 50T TO LIFT THE CARGO ONTO A LOWBED' }));
const crane = T.feeKm({ ...ship, code: '01B', description: 'CRANE HIRE 50T TO LIFT THE CARGO ONTO A LOWBED' });
check('… so it shares the whole route like the other shipment fees', crane && crane.scope === 'route' && crane.km > 1000, crane);
check('a lowbed line is still a trip', T.isTrip({ ...ship, code: '04A', description: 'LOWBED TRAILER TO PORT' }));
check('codes 02 / 07 are trips whatever they say', T.isTrip({ ...ship, code: '02B', description: 'LOWBED WITH CRANE' }) && T.isTrip({ ...ship, code: '07D', description: 'CRANE AT SITE' }));
check('warehouse and transport is a trip', T.isTrip({ ...ship, code: '03E', description: 'STORAGE AND TRANSPORT CHARGE' }));

// the cost map geocoder — bm_geo.js
const h = { console }; h.window = h; vm.createContext(h);
vm.runInContext(web('bm_geo.js'), h);
const G = h.BMGeo;
const j = G.geocode('Jakarta'), j2 = G.geocode('JAKARTA, INDONESIA');
check('Jakarta is a place (not the middle of Indonesia)', j && j.precision === 'place' && j.country === 'Indonesia' && Math.abs(j.lat + 6.1) < 0.1 && Math.abs(j.lon - 106.88) < 0.1, j);
check('… written either way', j2 && j2.place === j.place, j2);
check('Surabaya is unchanged', G.geocode('Surabaya').place === 'Surabaya');
check('an address that is not printed stays unknown (never guessed)', G.geocode('SOON HOE (ADDRESS NOT PRINTED)') === null);

console.log(`V1C41 NUMBER TESTS: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
