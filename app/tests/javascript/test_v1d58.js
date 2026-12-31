/* 1D58 (asked): a Local job shows every route of its project, also those inside a haulier's list; a route ticked beside the job's own one is a stop, a pick-up or a drop-off */
'use strict';
global.window = global; const fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'), read = f => fs.readFileSync(W + f, 'utf8');
for (const f of ['bm_places_data.js', 'bm_smart_search.js', 'fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'quote_aligner.js', 'project_no.js', 'quote_find.js', 'quote_same.js', 'local_quotes.js', 'job_stops.js', 'lorry_board.js']) require(W + f);
let n = 0; const ok = (v, m) => { n++; if (!v) { console.error('FAIL', n, m || ''); process.exit(1); } }, eq = (a, b, m) => ok(JSON.stringify(a) === JSON.stringify(b), `${m || ''} ${JSON.stringify(a)} <> ${JSON.stringify(b)}`);
const C = BMQuoteCalc, V = BMJobStops, q = (origin, destination, types, x) => ({ id: origin + types.length + types[0], mode: 'Land', project: 'PB0958', origin, destination, lines: types.map(type => ({ type, rate: 100, uom: 'TRIP' })), ...x });
// the three places a lorry loads at are three routes; the ways our own yard is written are one
const R = [q('Subang Jaya/Klang/Port Klang, Selangor', 'Kulim, Kedah', ['Lorry 10T, 24ft']), q('Boilermech, Subang', 'Kulim, Kedah', ['Low loader', 'Low loader from Alpha Works Meru']), q('Beta Works, Kapar, Klang, Selangor', 'Example Mill, Kulim', ['Platform trailer'])].flatMap(C.trips), G = C.tripGroups(R);
eq(G.map(g => g.length).sort(), [1, 1, 2]);
for (const v of ['Boilermech, Subang', 'Subang Jaya/Klang/Port Klang, Selangor', 'Port Klang', 'Selangor', 'Klang Valley', 'Shah Alam']) ok(C.yard(v), v);
for (const v of ['Beta Works, Kapar, Klang', 'Alpha Works, Meru, Selangor', 'Penang', '']) ok(!C.yard(v), v);
ok(C.sameTrip({ mode: 'Sea', origin: 'Port Klang', destination: 'Jakarta' }, { mode: 'Sea', origin: 'Example yard, Puchong, Selangor', destination: 'Jakarta' }), 'an export is as before');
ok(!C.sameEnd('Alpha Works, Meru', 'Alpha Works, Ipoh', null, null, '', '', true), 'one company in two towns'); const st = (a, b) => C.sameEnd(a, b, null, null, '', '', true);
ok(st('Alpha Works Meru', 'Alpha Works Sdn Bhd, Lot 8, Meru, Klang') && st('JB', 'Johor Bahru') && !st('Alpha Works, Kapar', 'Beta Works, Kapar') && !st('Alpha Works Meru', 'Beta Works, Kapar') && st('Kapar', 'Beta Works, Kapar'), 'two companies of one town'); ok(C.sameEnd('Kulim, Kedah', 'Example Mill, Kulim', null, null, '', ''));
// the routes beside the job
const ways = G.map(g => { const b = C.fullest(g); return { origin: b.origin, destination: b.destination }; }), same = (a, b, s) => C.sameEnd(a, b, null, null, '', '', s), job = { origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', at: 0 }, L = V.ways(ways, job, same);
eq(L.map(x => x.is), ['main', 'stop', 'stop']); eq(L.slice(1).map(x => x.kind), ['pick', 'pick']); ok(L.some(x => x.place === 'Alpha Works Meru'));
eq(V.ways([{ origin: 'Boilermech, Subang', destination: 'Ipoh, Perak' }, { origin: 'Johor Bahru', destination: 'Kuantan' }], job, same).map(x => [x.is, x.kind || '', x.place || '']), [['stop', 'drop', 'Ipoh, Perak'], ['other', '', '']]);
eq(V.ways(ways, { origin: '', destination: '' }, same).map(x => x.is), ['other', 'other', 'other'], 'nothing typed yet'); eq(V.ways([], job, same), []);
// the list as it is drawn
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), cfg = (via, x) => ({ esc, same, title: () => 'PB0958', routes: () => ways, job: () => job, get: () => via, set() {}, ...x });
let h = V.html(cfg([])); ok(/PB0958 has 3 routes/.test(h) && (h.match(/data-via-way/g) || []).length === 3 && /This job/.test(h) && !/data-via-kind/.test(h) && !/data-via="/.test(h), 'no box to type in until it is asked for');
h = V.html(cfg([{ kind: 'drop', place: 'Alpha Works Meru' }])); ok(/data-via-kind="drop" data-i="0" aria-pressed="true"/.test(h) && /Alpha Works Meru \(drop off\)/.test(h) && /Additional drop-off point/.test(h) && !/data-via="0"/.test(h));
h = V.html(cfg([{ kind: 'pick', place: 'Gamma <b>Yard' }])); ok(/data-via="0" value="Gamma &lt;b&gt;Yard"/.test(h) && /data-via-del="0"/.test(h), 'a place typed by hand');
h = V.html(cfg([{ kind: 'pick', place: 'Alpha Works Meru' }], { ro: () => true, page: true })); ok(!/<button|js-add/.test(h) && /Pick up<\/em>/.test(h) && !/Beta Works/.test(h), 'to read only');
h = V.html({ esc, routes: () => [], job: () => job, get: () => [], set() {} }); ok(/Another stop on the way/.test(h) && !/js-ways/.test(h));
// the stop stands in the lorry table with each haulier's price
const P = [{ id: 'a', recordNo: 'Q1', supplier: 'Quick 2 Go Logistic', mode: 'Land', origin: 'Boilermech, Subang', destination: 'Kulim', lines: [{ type: 'Lorry 10T 24ft', rate: 1400, uom: 'TRIP' }, { type: 'Additional pick up point', rate: 150, uom: 'TRIP', cond: 'if' }] }, { id: 'b', recordNo: 'Q2', supplier: 'Nova Freight Services', mode: 'Land', origin: 'Boilermech, Subang', destination: 'Kulim', lines: [{ type: '10T 24ft', rate: 1450, uom: 'TRIP' }] }];
const B = BMLorryBoard.build(P.map(r => ({ r })), { normSup: s => s.toUpperCase() }), on = v => ({ lorries: new Map([[B.rows[0].k, 1]]), off: new Set(), via: v }), H = { esc, money: v => Number(v).toFixed(2), trips: 1, max: 6 };
h = BMLorryBoard.html(B, on({ pick: 1, drop: 0 }), H); ok(/lb-stop/.test(h) && /Additional pick-up point<\/b>/.test(h) && /RM 150\.00/.test(h.split('lb-stop')[1]) && /no price/.test(h.split('lb-stop')[1])); ok(!/lb-stop/.test(BMLorryBoard.html(B, on({ pick: 0, drop: 0 }), H)));
const wb = read('quotation_workbench.js'); ok(/LP\.projectTrips\(v\)/.test(wb) && /stopQty/.test(wb) && /viaStart\(\)/.test(wb)); ok(/projectTrips,/.test(read('job_lorry_pick.js')));
ok(!/[\u3400-\u9fff]/.test(read('job_stops.js')));
console.log('V1D58 TESTS: ' + n + ' passed');
