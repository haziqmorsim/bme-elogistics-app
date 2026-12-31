// 1D63 (asked) · Start a job offers what is in Quote Data, never a job; the notice above the prices of a job says which quotation
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 600)); } };
const read = f => fs.readFileSync(path.join(__dirname, '../../web', f), 'utf8'), wb = read('quotation_workbench.js');
const P = require(path.join(__dirname, '../../web/project_no.js'));
const L = [{ k: 'PB0958', no: 'PB0958', quotes: 3, jobs: 1, route: 'A to B' }, { k: 'PB0940', no: 'PB0940', quotes: 0, jobs: 2, route: 'A to C' }], Q = L.filter(x => x.quotes);
check('a number counts its quotations only', P.counts(L[0], true) === '3 quotes' && P.counts(L[0]) === '3 quotes, 1 job');
check('what is said of a number typed: no job in it', !/job/.test(P.told('PB0958', Q, true).html) && P.told('PB0940', Q, true).k !== 'known' && !/\bjobs?\b/.test(P.told('PB0940', Q, true).html), P.told('PB0940', Q, true));
check('a number with no quotation says so', /No quotation in Quote Data/.test(P.told('ST7200', Q, true).html));
check('every field of Start a job asks for quotations only', (wb.match(/BMProject\.attach\(/g) || []).length === (wb.match(/BMProject\.attach\([^;]*quotes:true/g) || []).length);
const part = (a, b) => wb.slice(wb.indexOf(a), wb.indexOf(b, wb.indexOf(a)));
for (const [n, a, b] of [['places', 'function placesUsed(', 'const PLACE_MEM'], ['items', 'function itemChoices(', 'function partyChoices'], ['customers', 'function partyChoices(', 'function wirePlace'], ['stops', 'function wireStop(', 'function qsSuggest'], ['suppliers', 'function qsKnownSuppliers(', 'function qsKnownFees'], ['what is filled in', 'function qsFacts(', 'function qsFill('], ['the kind of job', 'function qsOtherWay(', 'function qsGoDir']])
  check(n + ': not from the jobs', part(a, b).length > 80 && !/\bitems\.(?:filter|map|flatMap|find)|of items\)|\.\.\.items\b|QT\.index/.test(part(a, b).replace(/BMJobLorryPick\.items/g, '')), part(a, b).slice(0, 300));
check('no job count on the cards', !/past job\$\{x\.count/.test(wb) && !/earlier jobs of the same project/.test(wb));
// a price of the job whose quotation changed: the supplier's newer quotation of the same project and route is looked at
global.window = globalThis; global.document = global.document || { addEventListener() {} };
for (const f of ['bm_places_data.js', 'bm_smart_search.js', 'fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'project_no.js']) require(path.join(__dirname, '../../web', f));
{ const K = require(path.join(__dirname, '../../web/quote_links.js')), ln = (type, rate) => ({ type, rate, uom: 'TRIP' }), rec = (id, supplier, lines, more) => ({ id, recordNo: 'Q-' + id, supplier, project: 'PB0958', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', state: 'Valid', lines, ...more });
  const doc = { meta: { project: 'PB0958' }, suppliers: [{ id: 's', name: 'Vega Forwarding Example' }], sections: [{ rows: [{ id: 'r', name: 'Low loader 45ft', bids: { s: { rate: '3300', quote: { src: 'qr', id: 'a', lineId: '4', ref: 'Q-a', per: 'TRIP', vehicle: 'Low loader 30T, 45ft', rate: 3300, route: 'Boilermech, Subang \u2192 Kulim, Kedah' } } } }] }] };
  const old = rec('a', 'Vega Forwarding Example', [ln('Lorry 20T', 1600)]), nu = (r, more) => rec('b', 'VEGA FORWARDING EXAMPLE', [ln('Low loader 30T, 45ft', r), ln('Escort', 700)], more), see = L => K.check(doc, L).map(x => [x.kind, x.now ?? '', x.toRef || '', x.ref].join(' ')).join();
  check('the fee moved to a newer quotation at the same price: nothing is said', see([old, nu(3300)]) === '', see([old, nu(3300)]));
  check('… also when the old one is deleted', see([nu(3300)]) === '', see([nu(3300)]));
  check('at another price: the newer quotation is named', see([old, nu(3400)]) === 'price 3400 Q-b Q-a', see([old, nu(3400)]));
  check('the mark opens the quotation that has it now', (K.where(doc.sections[0].rows[0].bids.s.quote, 'Vega Forwarding Example', 'PB0958', [old, nu(3300)]) || {}).id === 'b' && K.where(doc.sections[0].rows[0].bids.s.quote, 'Vega Forwarding Example', 'PB0958', [rec('a', 'Vega Forwarding Example', [ln('Low loader 30T, 45ft', 3300)]), nu(3300)]) === null);
  for (const [n, m] of [['another project', { project: 'PB0940' }], ['another place', { destination: 'Kuching, Sarawak' }], ['one that has ended', { state: 'Expired' }], ['another supplier', { supplier: 'Alpha Forwarding Example' }]]) check(n + ' is not it', see([old, nu(3300, m)]) === 'line   Q-a', see([old, nu(3300, m)]));
  const x = K.check(doc, [old])[0]; check('it says which fee, whose, which quotation and where to', x.name === 'Low loader 45ft' && x.supplier === 'Vega Forwarding Example' && x.ref === 'Q-a' && /Subang \u2192 Kulim/.test(x.route), x);
}
check('the notice starts with one line, then one row for each price', /not the same as in Quote Data now/.test(wb) && /data-qlink-show/.test(wb) && /data-qlink-open/.test(wb) && /data-qlink-all="use"/.test(wb));
check('English only', !/[\u4e00-\u9fff]/.test(read('quote_links.js')));
console.log(`V1D63 tests: ${passed} passed, ${failed} failed`); process.exitCode = failed ? 1 : 0;
