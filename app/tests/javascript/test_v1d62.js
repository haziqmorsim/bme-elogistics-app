// 1D62 · the fees of several quotations stand on the right row: two hauls at two ends of the trip, a normal lorry beside a low loader, "Low sulphur surcharge" beside LSS and LSF
const path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
global.window = globalThis; global.document = { addEventListener() {} };
for (const f of ['bm_places_data.js', 'bm_smart_search.js', 'fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'quote_aligner.js', 'project_no.js', 'quote_find.js']) require(path.join(__dirname, '../../web', f));
const T = BMFeeTypes, A = BMQuoteAligner, Q = BMQuoteCalc, L = (...n) => n.map(name => ({ name, unit: 'SET', size: '' })), rows = (...S) => T.align(S.map(x => L(...x))).rows.map(r => r.names.join(' = '));
{ const r = rows(['Low sulphur surcharge', 'THC'], ['LSF', 'LSS', 'Terminal handling']); check('"Low sulphur surcharge" goes to the LSS, the LSF stays', r.includes('Low sulphur surcharge = LSS') && r.includes('LSF') && r.includes('THC = Terminal handling'), r); }
{ const r = rows(['LSF', 'LSS'], ['Low sulphur surcharge']); check('… in whatever order they stand', r.includes('LSS = Low sulphur surcharge'), r); }
{ const r = rows(['Low sulphur surcharge'], ['LSF'], ['LSS']); check('three suppliers, one name each: the LSS it is', r.includes('Low sulphur surcharge = LSS') && r.includes('LSF'), r); check('only an LSF beside it: that one', rows(['Low sulphur surcharge'], ['LSF']).length === 1); }
check('from “the shipper’s premises” is our end', T.rank("Transportation, shipper's premises to Orion Jetty (40ft double axle)", 'Delivery from Samarinda Port to Kappa Mill site') === 0 && T.rank("Transportation, shipper's premises to Port Klang", 'Haulage Subang to Port Klang') >= 80);
check('a haul here and a haul there are two', T.rank('Transportation, Rawang to Orion Jetty (40ft low loader)', 'Delivery from Samarinda Port to Kappa Mill site') === 0);
check('one haul in other words is one', T.rank('Haulage factory to Port Klang', 'Trucking Subang to PKG') >= 80 && T.rank('Haulage Subang to Port Klang', 'Trucking Boilermech to Northport') >= 80 && T.rank('Transportation charges ex Port Klang CFS to Boilermech', 'Transport warehouse to Subang') >= 80);
check('a normal truck is no low loader', T.rank('Low loader', 'Delivery charges - normal truck') === 0 && T.rank('Lorry 10T', 'Delivery charges - normal truck') >= 80);
check('an escort is an escort', T.rank('Escort', 'Additional: Escort') >= 80);
check('the freight, the route written behind it', rows(['Ocean freight (local), Port Klang Private Jetty to Orion Jetty'], ['Ocean freight']).length === 1);
check('no fee with a size behind it is a lorry', ["TAF 20'", "Manpower 40'", 'VGM 20ft'].every(t => Q.lorryOf(t) === '') && Q.lorryOf('Lorry 20ft') !== '' && Q.lorryOf('20T 40ft') === '40ft');
// Map supplier quote: each line on the row of its own fee
const pair = (lines, names) => A.assign(lines.map(n => ({ description: n, raw: n, rate: 100, uom: '', family: A.family(n) })), names.map((name, i) => ({ id: 'r' + i, name, secName: 'Fees' })), new Map(), 'Export').map(r => r.action === 'match' ? names[r.row] : r.action);
{ const g = pair(['Customs Clearing', 'Customs form', 'SMK Dagang Net', 'DNEX', 'Airport tax'], ['K2 declaration', 'Export clearance', 'EDI', 'SMK', 'Airport charges']); check('a supplier’s lines on their own rows', g.join() === 'Export clearance,K2 declaration,SMK,EDI,Airport charges', g); }
console.log(`V1D62 tests: ${passed} passed, ${failed} failed`); process.exitCode = failed ? 1 : 0;
