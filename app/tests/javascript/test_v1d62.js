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
// a price of a job looked at again in Quote Data
{ const K = require(path.join(__dirname, '../../web/quote_links.js')), rec = (id, lines, more) => ({ id, recordNo: 'Q-' + id, state: 'Valid', lines, ...more }), ln = (type, rate, more) => ({ type, rate, uom: 'TRIP', ...more });
  const job = (quote, rate) => ({ suppliers: [{ id: 's', name: 'Vega Forwarding Example' }], sections: [{ rows: [{ id: 'r', name: 'Low loader 45ft', bids: { s: { rate: String(rate ?? quote.rate), quote: { src: 'qr', id: 'a', ref: 'Q-a', per: 'TRIP', ...quote } } } }] }] });
  const one = (q, recs, rate) => K.check(job(q, rate), recs).map(x => [x.kind, x.now ?? x.by ?? '', x.was].join(' ')).join();
  const q = { vehicle: 'Low loader 45ft', rate: 3300 };
  check('the same price: nothing is said', one(q, [rec('a', [ln('Low loader 45ft', 3300), ln('Lorry 20T', 1800)])]) === '');
  check('the price was corrected there', one(q, [rec('a', [ln('Low loader 45ft', 3250), ln('Lorry 20T', 1800)])]) === 'price 3250 3300', one(q, [rec('a', [ln('Low loader 45ft', 3250), ln('Lorry 20T', 1800)])]));
  check('the fee was given another name there: still found', one(q, [rec('a', [ln('Lowloader 45 feet', 3250), ln('Lorry 20T', 1800)])]) === 'price 3250 3300');
  check('the fee was deleted there', one(q, [rec('a', [ln('Lorry 20T', 1800)])]) === 'line  3300');
  check('a newer quotation took its place', one(q, [rec('a', [ln('Lorry 20T', 1800)], { replacedLines: [ln('Low loader 45ft', 3300, { byNo: 'Q-b' })] })]) === 'line Q-b 3300');
  check('the quotation was deleted', one(q, [rec('b', [ln('Low loader 45ft', 3300)])]) === 'gone  3300');
  check('the quotation is out of use', one(q, [rec('a', [ln('Low loader 45ft', 3300)], { state: 'Withdrawn', replacedByNo: 'Q-c' })]) === 'old Q-c 3300');
  check('a quotation that has only ended says so elsewhere', one(q, [rec('a', [ln('Low loader 45ft', 3300)], { state: 'Expired' })]) === '');
  check('a hidden fee is still there', one(q, [rec('a', [ln('Lorry 20T', 1800)], { hiddenLines: [ln('Low loader 45ft', 3300)] })]) === '');
  check('one quotation for several places: any of them', one(q, [rec('a~0', [ln('Low loader 45ft', 2900)]), rec('a~1', [ln('Low loader 45ft', 3300)])]) === '');
  check('the price typed by hand is already the new one', one(q, [rec('a', [ln('Low loader 45ft', 3250)])], 3250) === '');
  check('no list read, nothing said', one(q, []) === '');
  check('a percentage, a minimum, another currency: left alone', one({ ...q, per: '%' }, [rec('a', [ln('Low loader 45ft', 1)])]) === '' && one({ ...q, min: true }, [rec('a', [ln('Low loader 45ft', 1)])]) === '' && one(q, [rec('a', [ln('Low loader 45ft', 700, { currency: 'USD' })])]) === '');
  const parts = { vehicle: 'THC 500.00 · Seal fee 30.00', rate: 530, per: 'LOT', parts: [{ d: 'THC', a: 500, r: 500, q: 1, u: 'CONT' }, { d: 'Seal fee', a: 30, r: 30, q: 1, u: 'CONT' }] };
  check('several fees in one price: each is looked at', one(parts, [rec('a', [ln('THC', 500), ln('Seal fee', 30)])]) === '' && K.check(job(parts), [rec('a', [ln('THC', 520)])])[0].parts.map(p => p.type + ' ' + p.now).join() === 'THC 520,Seal fee null');
  check('an old job by kind of fee, its fees not kept one by one: left alone', one({ vehicle: 'THC 40HC 2,400.00', lineId: '', rate: 2400, per: 'LOT' }, [rec('a', [ln('THC 40HC', 800)])]) === '');
  const kept = job(q), R = [rec('a', [ln('Low loader 45ft', 3250)])]; kept.sections[0].rows[0].bids.s.quote.kept = K.check(kept, R)[0].sig;
  check('"Keep" is remembered, until it changes again', K.check(kept, R).length === 0 && K.check(kept, [rec('a', [ln('Low loader 45ft', 3150)])]).length === 1);
  check('a lorry of another size is not it', one({ vehicle: 'Lorry 10T', rate: 900 }, [rec('a', [ln('Lorry 20T', 1800)])]) === 'line  900');
  const src = require('fs').readFileSync(path.join(__dirname, '../../web/quote_links.js'), 'utf8'); check('English only', !/[\u4e00-\u9fff]/.test(src)); }
console.log(`V1D62 tests: ${passed} passed, ${failed} failed`); process.exitCode = failed ? 1 : 0;
