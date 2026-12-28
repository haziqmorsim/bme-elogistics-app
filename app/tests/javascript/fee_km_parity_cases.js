/* 1C40 · Prints BMRouteTable.feeKm / lorryT / cargoT for a set of synthetic records (JSON), for the Python copy
   (backend/fee_km.py) to be compared with — tests/python/test_v1c40_fee_km_parity.py runs it. Not a test itself. */
'use strict';
const path = require('path');
global.window = global;
global.document = { readyState: 'complete', addEventListener() {} };
global.setTimeout = () => 0;
require(path.join(__dirname, '../../web/route_km_data.js'));
require(path.join(__dirname, '../../web/route_km_table.js'));
const T = window.BMRouteTable, D = window.BM_ROUTE_KM;
const cases = [];
const ids = Object.keys(D.places);
const name = id => D.places[id].name;
// every surveyed pair both ways, as a sea / port fee, a lorry line (2 trips) and a delivery line
for (const key of Object.keys(D.routes)) {
  const [a, b] = key.split('>');
  for (const [o, d] of [[a, b], [b, a]]) {
    cases.push({ origin: name(o), dest: name(d), code: '05A', description: 'OCEAN FREIGHT', netRM: 1000 });
    cases.push({ origin: name(o), dest: name(d), code: '02B', description: 'TRANSPORT 20T/40FT', quantity: 2, uom: 'TRIPS', netRM: 3400 });
    cases.push({ origin: name(o), dest: name(d), code: '07D', description: 'DELIVERY', netRM: 900 });
  }
}
// ports across the sea for every place (road + sea)
for (const id of ids.slice(0, 40)) for (const s of ['Miri', 'Sibu', 'Surabaya', 'Shanghai'])
  cases.push({ origin: name(id), dest: s, code: '02A', description: 'HAULAGE 10 TON LORRY', quantity: 1, uom: 'TRIP', netRM: 800 });
// texts written the way invoices write them
cases.push({ origin: 'BOILERMERCH SDN BHD · SUBANG', dest: 'ISPOC INTERGRATED SUSTAINABLE PALM OIL COMPLEX · JOHOR', code: '02B', netRM: 2000,
  anchors: { vehicleRatedTonnage: '20T/40FT', transportMode: 'Road / lorry' } });
cases.push({ origin: 'Port Klang', dest: 'Port Klang', code: '04E', netRM: 50 });
// 1C41: a crane hire that loads a lowbed is not a lorry trip; "warehouse and transport" still is
cases.push({ origin: 'Boilermech, Subang', dest: 'Surabaya', code: '01B', description: 'CRANE HIRE 50T TO LIFT THE CARGO ONTO A LOWBED', netRM: 2500 });
cases.push({ origin: 'Boilermech, Subang', dest: 'Surabaya', code: '03E', description: 'STORAGE AND TRANSPORT CHARGE', netRM: 4800 });
cases.push({ origin: 'Boilermech, Subang', dest: 'Sibu', code: '02B', description: 'LOWBED WITH CRANE', netRM: 1500 });
cases.push({ origin: 'ADDRESS NOT PRINTED', dest: 'Miri', code: '05A', netRM: 50 });
cases.push({ origin: 'Unknown Place One', dest: 'Unknown Place Two', code: '05A', netRM: 50 });
cases.push({ origin: 'X', dest: 'Y', sourceFrom: 'PORT KLANG, MALAYSIA', sourceTo: 'MIRI, SARAWAK, MALAYSIA', code: '05A', netRM: 70 });
cases.push({ origin: 'X', dest: 'Y', code: '02A', quantity: 3, uom: 'TRIPS', anchors: { distanceKm: 45 }, netRM: 900 });
cases.push({ origin: 'X', dest: 'Y', code: '02A', anchors: { chargeableDistanceKm: 300, distanceKm: 282, distanceBasis: 'km on invoice' }, netRM: 900 });
cases.push({ origin: 'X', dest: 'Y', code: '02A', quantity: 320, uom: 'KM', netRM: 640 });
cases.push({ origin: 'Surabaya', dest: 'Boilermech, Subang', code: '02A', netRM: 900 });
cases.push({ origin: 'PUDONG, CHINA (AIR)', dest: 'KUALA LUMPUR INTERNATIONAL AIRPORT', code: '07D', description: 'TRANSPORTATION EX KLIA TO SUBANG', netRM: 300 });
for (const t of ['05T/15-17FT', 'LOW LOADER/40FT', 'FL40FT', '3T/14FT', '30T', '????', ''])
  cases.push({ origin: 'Boilermech', dest: 'BACRE', code: '02B', anchors: { vehicleRatedTonnage: t, vehicleType: 'Cargo', transportMode: 'Road / lorry' }, equipmentDisplay: 'LL / 20T / 40FT', netRM: 1700 });
for (const d of ['TRANSPORTATION CHARGES - 10 TON LORRY', 'LORRY CRANE 10T', '50T MOBILE CRANE TRANSPORT', '3-tonner lorry', 'OCEAN FREIGHT 20GP', '1 TON BOX VAN DELIVERY'])
  cases.push({ origin: 'Boilermech', dest: 'Klang', code: '02A', description: d, netRM: 500 });
cases.push({ shipmentAnchors: { shipmentWeightKg: 376 }, code: '05A', netRM: 1 });
cases.push({ quantity: 2.5, uom: 'MT', code: '05A', netRM: 1 });
cases.push({ quantity: 1200, uom: 'KGS', code: '05A', netRM: 1 });
cases.push({ weightKg: 170, code: '04A', netRM: 1 });
// 1D32: the trip a lorry fee names itself on a job by sea; an import's lorry drives after the sea; "trucking" is a lorry
for (const [o, d] of [['Port Klang', 'Surabaya, Indonesia'], ['Shanghai', 'Boilermech, Subang'], ['Boilermech, Subang', 'Kuching'], ['Boilermech, Subang', 'Port Klang']])
  for (const t of ['Haulage Subang to Port Klang', 'Trucking from Port Klang to Boilermech, Subang', 'Haulage 40HC Subang to Westport (one way)', '10 ton lorry Subang to Port Klang', 'Haulage Subang to Port Klang 40HC', 'Delivery to factory', 'Trucking', 'Cartage charges'])
    cases.push({ origin: o, dest: d, description: t, quantity: 2, uom: 'TRIP', netRM: 1800 });
const pick = f => f && { km: f.km ?? null, total: f.total ?? null, trips: f.trips ?? null, scope: f.scope ?? null, billed: !!f.billed, label: f.label ?? null, reason: f.reason ?? null };
const out = cases.map(r => ({ r, fee: pick(T.feeKm(r)), lorry: T.lorryT(r), cargo: T.cargoT(r) }));
process.stdout.write(JSON.stringify(out));
