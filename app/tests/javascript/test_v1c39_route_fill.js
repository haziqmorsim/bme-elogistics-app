/* 1C39 · The distance in a fee's details: the map card says the same km and RM per km as “Road KM · RM per km”
   and Insights (route survey legs kept exactly, lorry × trips, billed km first). Synthetic records only. */
'use strict';
const path = require('path');
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else { fail++; console.log('FAIL', name, detail === undefined ? '' : JSON.stringify(detail)); } };

global.window = global;
global.document = { documentElement: { getAttribute: () => null }, addEventListener() {}, querySelectorAll: () => [] };
global.MutationObserver = class { observe() {} };
require(path.join(__dirname, '../../web/route_map_fill.js'));
const { perKm, surveyRoute } = window.BMRouteMapFill._test;

// the rules of BMRouteTable (route_km_table.js) for lorry lines
window.BMRouteTable = {
  isTrip: r => /^0[27]/.test(String(r.code || '')),
  trips: r => (Number(r.quantity) > 0 && /TRIP/i.test(r.uom || '') ? Number(r.quantity) : 1),
  place: id => ({ F: 'Example Factory Sdn Bhd, Shah Alam', PK: 'Port Klang Westports, Pulau Indah', S_X: 'Example Port Town', AP1: 'Airport One', AP2: 'Airport Two' })[id] || id,
};

// ── RM per km: from the km the fee is divided by (BMRouteTable.feeKm, or the same rules on the route engine) ───────
const { engineFeeKm } = window.BMRouteMapFill._test;
let p = perKm({ code: '05A' }, 500, { km: 1250, total: 1250, trips: 1, scope: 'route', label: 'x' }, 1250);
check('any other fee is divided by the whole route', Math.abs(p.rate - 0.4) < 1e-9 && /the whole route/.test(p.txt) && /1,250 km/.test(p.txt), p);
p = perKm({ code: '02A' }, 3000, { km: 50, total: 150, trips: 3, scope: 'line', label: 'x' }, 50);
check('a lorry line: km of one trip × the trips billed', Math.abs(p.rate - 20) < 1e-9 && /3 trips × 50 km/.test(p.txt), p);
p = perKm({ code: '02A' }, 900, { km: 45.1, total: 45.1, trips: 1, scope: 'line', label: 'BM → PK — the road leg of the shipment' }, 1628.3);
check('a lorry line of a sea shipment: its road leg, one trip', /45\.1 km \(one trip\)/.test(p.txt) && /road leg/.test(p.txt) && Math.abs(p.rate - 900 / 45.1) < 1e-9, p);
p = perKm({ code: '02A' }, 1200, { km: 60, total: 60, trips: 1, scope: 'line', billed: true, label: 'km billed on the invoice' }, 45.1);
check('the km billed on the fee line, and the route if it differs', p.rate === 20 && /km billed on the invoice/.test(p.txt) && /route above is 45\.1 km/.test(p.txt), p);
check('no RM per km without a NET or a km', perKm({}, NaN, { km: 1, total: 1 }) === null && perKm({}, 100, { km: null }) === null && perKm({}, 100, null) === null);
// the route engine's answer, same rules
const road = { km: 287.8, legs: undefined }, sea = { km: 1212.4, legs: [{ mode: 'road', km: 45.1, from: '', to: 'Westports (Port Klang)' }, { mode: 'sea', km: 1167.3 }] };
let f = engineFeeKm({ code: '05A' }, sea, { name: 'Factory' }, { name: 'Kuching' });
check('engine: any other fee — the whole route', f.total === 1212.4 && f.scope === 'route' && /shipping lanes/.test(f.label), f);
f = engineFeeKm({ code: '02A', quantity: 2, uom: 'TRIPS' }, sea, { name: 'Factory' }, { name: 'Kuching' });
check('engine: origin trucking — the road to the port × trips', f.km === 45.1 && f.total === 90.2 && /Factory → Westports/.test(f.label), f);
f = engineFeeKm({ code: '07A' }, sea, { name: 'Factory' }, { name: 'Kuching' });
check('engine: delivery with no road after the sea — not guessed', f.km === null && /no road after the sea/.test(f.reason), f);
f = engineFeeKm({ code: '02B' }, road, { name: 'A' }, { name: 'B' });
check('engine: a road trip', f.total === 287.8 && f.scope === 'line', f);

// ── the survey's legs drawn, its km kept exactly ─────────────────────────────────────────────────────────────────
const P = {
  route: async (a, b) => ({ km: a.lat === 3 ? 47.0 : 1600, lorryMin: 47, carMin: 36, line: [[a.lat, a.lon], [(a.lat + b.lat) / 2, (a.lon + b.lon) / 2], [b.lat, b.lon]],
                            mode: a.lat === 3 ? 'road' : 'sea', estimated: false }),
  resolve: async t => (/Westports|Port Klang/i.test(t) ? { lat: 2.95, lon: 101.31, area: 'Selangor' } : /Example Port Town/.test(t) ? { lat: 4.4, lon: 114 } : null),
  search: async () => [], fmtDur: m => m + ' min',
};
window.BMPlaces = P;
(async () => {
  const A = { name: 'Example Factory', lat: 3, lon: 101.58 }, B = { name: 'Example Port Town', lat: 4.4, lon: 114 };
  const rt = { km: 1628.1, from: 'F', to: 'S_X', legs: [{ from: 'F', to: 'PK', km: 45.1, mode: 'road' }, { from: 'PK', to: 'S_X', km: 1583, mode: 'sea' }] };
  let r = await surveyRoute(rt, A, B, P);
  check('total = the survey total (the tile’s number)', r.km === 1628.1, r.km);
  check('each leg keeps the survey km', r.legs.map(l => l.km).join() === '45.1,1583', r.legs);
  check('road + sea totals', r.mode === 'road+sea' && r.roadKm === 45.1 && r.seaKm === 1583, r);
  check('sailing hours at 14 knots', Math.abs(r.seaHours - Math.round(1583 / (14 * 1.852) * 10) / 10) < 0.11, r.seaHours);
  check('lorry time scaled to the survey km', r.lorryMin === Math.round(47 * 45.1 / 47.0), r.lorryMin);
  check('the ports named', r.portFrom === 'Port Klang Westports' && r.portTo === 'Example Port Town', [r.portFrom, r.portTo]);
  check('the legs are drawn from the engine’s lines', r.legs.every(l => l.line && l.line.length === 3) && r.line.length === 5, r.line);
  check('the card says where the km come from', /Route survey/.test(r.source) && /Google Maps/.test(r.source) && /shipping lanes/.test(r.source), r.source);
  r = await surveyRoute({ km: 45.1, from: 'F', to: 'PK', legs: [{ from: 'F', to: 'PK', km: 45.1, mode: 'road' }] }, A, { name: 'Westports', lat: 2.95, lon: 101.31 }, P);
  check('a road-only survey route', r.mode === 'road' && r.km === 45.1 && !r.legs && r.line.length === 3, r);
  r = await surveyRoute({ km: 3798, from: 'AP1', to: 'AP2', legs: [{ from: 'AP1', to: 'AP2', km: 3798, mode: 'air' }] },
    { name: 'Airport One', lat: 31.1, lon: 121.8 }, { name: 'Airport Two', lat: 2.7, lon: 101.7 }, P);
  check('an air leg is shown as air (not as a ship)', r.mode === 'air' && r.km === 3798 && r.flightMin === Math.round(3798 / 800 * 60), r);
  console.log(`V1C39 ROUTE FILL TESTS: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
