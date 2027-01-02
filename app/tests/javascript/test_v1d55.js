/* 1D55 (asked): a platform trailer is a platform for every haulier; a new quotation replaces only the prices ticked of the older one; the stops on the way of a Local job have a
   row with every haulier's own price; a project page shows a route at a time. Synthetic only. */
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'); let n = 0; const ok = (v, m) => { assert.ok(v, m); n++; }, eq = (a, b, m) => { assert.deepStrictEqual(a, b, m); n++; };
global.window = globalThis; global.document = { addEventListener() {} };
for (const f of ['bm_places_data.js', 'bm_smart_search.js', 'fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'quote_aligner.js', 'project_no.js', 'quote_find.js', 'quote_same.js', 'local_quotes.js', 'job_stops.js', 'lorry_board.js', 'quote_swap.js']) require(W + f);
const Q = BMQuoteCalc, LQ = BMLocalQuotes, S = BMQuoteSwap, V = BMJobStops, L = (type, rate, x) => ({ type, rate, uom: 'TRIP', currency: 'MYR', ...x }), more = (type, rate, x) => L(type, rate, { cond: 'if', ...x }); let k = 0;
const rec = (supplier, lines, x) => ({ id: 'r' + (++k), recordNo: 'Q-' + k, rev: 1, supplier, mode: 'Land', project: 'PB0958', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', state: 'Valid', lines, ...x }), key = r => r.destination, rm = v => 'RM ' + Number(v).toFixed(2);

// ── a platform is a platform ──
for (const t of ['Platform trailer', 'Platform 30T,45ft', 'PLATFORM', '40ft platform trailer', 'Flat bed 40ft', 'Flatdeck trailer']) ok(/platform/.test(Q.vehicleOf(L(t, 1), 'LORRY')), t);
eq(Q.vehicleOf(L('Low loader 30T 45ft', 1), 'LORRY'), '45ft low loader', 'a low loader stays one');
{ const R = LQ.rows([rec('Orion Lavish Trading', [L('Platform trailer', 3000)]), rec('Quick 2 Go Logistic', [L('Platform 30T,45ft', 3000), L('Low loader 30T,45ft', 3300)]), rec('Nova Freight Services', [L('Platform', 2950)])]), P = R.filter(w => w.kind === 'platform');
  eq(new Set(P.map(w => w.load)).size, 1, 'three papers, one line'); eq(LQ.title(P[0], P), 'Platform 30T 45ft', 'its name'); ok(/data-look="platform"/.test(LQ.drawing(P[0], P)), 'its drawing'); }

// ── the older quotation, price beside price ──
const old = rec('Quick 2 Go Logistic Sdn Bhd', [L('1T lorry', 850), L('10T lorry', 1400), L('Low loader 30T 45ft', 3300), L('Platform 30T 45ft', 3000), more('Escort', 700), more('Additional pick up point', 150)], { quoteDate: '2026-11-02' });
const neu = (lines, x) => ({ supplier: 'Quick 2 Go Logistic', mode: 'Land', project: 'PB0958', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', quoteDate: '2026-12-20', lines, ...x });
{ const G = S.of(neu([L('Low loader 30T,45ft', 3150), more('Escort', 750)]), [old], key, 'PB0958'); eq(G.length, 1); eq(G[0].rows.length, 6, 'every old price is shown'); eq(S.on(G[0]).map(r => [r.type, r.old, r.now]), [['Low loader 30T 45ft', 3300, 3150], ['Escort', 700, 750]], 'ticked: what the new one has');
  const only = new Map([[old.id, new Set([2])]]); eq(S.picks(G, only), [{ id: old.id, rev: 1, at: [2] }]); eq(S.say(G[0], only, rm), 'Low loader 30T 45ft: RM 3300.00 becomes RM 3150.00. The other 5 prices stay in ' + old.recordNo + '.', 'one short sentence');
  eq(S.picks(G, new Map([[old.id, new Set()]])), [], 'nothing ticked, both stay'); ok(!S.empty(G[0])); ok(S.empty(G[0], new Map([[old.id, new Set([0, 1, 2, 3])]])), 'only the extras are left: it is out of use'); }
eq(S.of(neu([L('Low loader 30T,45ft', 3150)], { destination: 'Taiping, Perak' }), [old], key, 'PB0958').length, 0, 'another trip'); eq(S.of(neu([L('Low loader', 3150)]), [old], key, 'PB0977').length, 0, 'another project');
eq(S.of(neu([L('Tipper 10T', 900)]), [old], key, 'PB0958').length, 0, 'a lorry it has no price for: nothing to replace'); eq(S.of(neu([L('10T lorry', 1300)], { supplier: 'Nova Freight Services' }), [old], key, 'PB0958').length, 0, 'another haulier');
{ const G = S.of(neu([L('10T 24ft', 1300)], { quoteDate: '2026-10-01' }), [old], key, 'PB0958'); ok(G[0].newer && !S.on(G[0]).length, 'an older paper scanned later: nothing is ticked by itself'); eq(G[0].rows.find(r => r.at === 1).now, 1300, '10T 24ft is its 10T lorry'); }
eq(S.of(neu([L('10T lorry', 1300)]), [{ ...old, state: 'Withdrawn', withdrawn: true }], key, 'PB0958').length, 0, 'one out of use');
eq(S.of(neu([L('10T lorry', 1300)], { origin: 'Subang Jaya', destination: 'Example Mill, Kulim' }), [old], key, 'PB0958').length, 1, 'the same trip in other words');
eq(S.name('Orion Group', ['Orion Lavish Trading', 'Nova Freight Services']), 'Orion Lavish Trading', 'one company, two names'); eq(S.name('Orion Lavish Trading Sdn Bhd', ['Orion Lavish Trading']), '', 'the same name'); eq(S.name('Logistics', ['Logistics Alpha', 'Nova']), '', 'an everyday word'); eq(S.name('Orion Group', ['Orion Lavish Trading', 'Orion Bulk Carrier']), '', 'two could be it: not asked');

// ── the stops on the way ──
for (const [t, v] of [['Additional pick up point', ['pick']], ['Extra pickup', ['pick']], ['Additional point', ['pick', 'drop']], ['Extra stop', ['pick', 'drop']], ['Additional pick up / drop point', ['pick', 'drop']], ['Multi drop', ['drop']], ['Extra drop', ['drop']], ['Additional unloading point (<10T)', ['drop']], ['Pick up cancellation', []], ['Escort', []], ['Waiting time per hour', []], ['Lorry 10T', []], ['Loading by forklift per trip', []]]) eq(V.kinds(t), v, t);
eq(V.clean([{ kind: 'pick', place: ' Alpha  Works ' }, { kind: 'x', place: 'B' }, { place: '' }, null]), [{ kind: 'pick', place: 'Alpha Works' }, { kind: 'pick', place: 'B' }]); eq(V.count([{ kind: 'drop', place: 'A' }, { kind: 'drop', place: '' }]), { pick: 0, drop: 1 });
eq(V.choices([[['Alpha Works, Kapar', '0', 'Boilermech, Subang'], 'before'], [['ALPHA WORKS KAPAR', 'Example Mill, Kulim'], '']], ['Boilermech, Subang'], ''), [{ v: 'Alpha Works, Kapar', tag: 'before' }, { v: 'Example Mill, Kulim', tag: '' }], 'chosen from a list, each place once'); eq(V.choices([[['Alpha Works, Kapar', 'Example Mill, Kulim'], '']], [], 'kul').map(x => x.v), ['Example Mill, Kulim']);
eq(V.way('Boilermech, Subang', [{ kind: 'pick', place: 'Alpha Works, Kapar' }], 'Kulim'), 'Boilermech, Subang \u2192 Alpha Works, Kapar \u2192 Kulim');
{ const Lr = [rec('Quick 2 Go Logistic', [L('10T lorry', 1400), L('Platform 30T 45ft', 3000), more('Additional pick up point', 150)]), rec('Orion Lavish Trading', [L('Lorry 10T 24ft', 1500, { sst: true }), L('Platform trailer', 2900, { sst: true }), more('Additional pick up point (<10T)', 100, { sst: true }), more('Additional pick up point (40ft)', 200, { sst: true })], { sstPercent: 6 }), rec('Nova Freight Services', [L('10T 24ft', 1450), L('Platform 45ft', 3100)])];
  const B = BMLorryBoard.build(Lr.map(r => ({ r })), { normSup: s => s.toUpperCase() }), at = t => B.rows.find(r => r.name.includes(t)).k, on = (t, via) => ({ lorries: new Map([[at(t), 1]]), off: new Set(), via }), T = (o, s, trips) => BMLorryBoard.total(B, o, s.toUpperCase(), trips);
  eq(T(on('Platform', { pick: 1, drop: 0 }), 'Quick 2 Go Logistic', 2).all, 6300); eq(T(on('Platform', { pick: 1 }), 'Orion Lavish Trading', 1).all, 3286, 'the price for a big one, with its SST'); eq(T(on('10T', { pick: 2 }), 'Orion Lavish Trading', 1).sum, 1700, 'two stops, the price for a small one');
  const nova = T(on('Platform', { pick: 1 }), 'Nova Freight Services', 1); eq([nova.sum, nova.missing], [3100, ['pick-up point']], 'no price written: said, not made up'); eq(T(on('Platform'), 'Quick 2 Go Logistic', 1).all, 3000, 'no stop, nothing added');
  const C = BMLorryBoard.chosen(B, on('Platform', { pick: 1, drop: 0 }), { trips: 2, max: 6, today: '2026-12-30', paper: x => x, lineAt: (r, l) => r.lines.indexOf(l) }), v = C.types.find(t => t.stop); eq([v.name, v.stop, v.dqty], ['Additional pick-up point', 'pick', '2']);
  eq(C.suppliers.map(s => [s.name, (s.cells.find(c => c.typeKey === v.key) || {}).rate, s.openKeys]), C.suppliers.map(s => [s.name, { 'Quick 2 Go Logistic': 150, 'Orion Lavish Trading': 200 }[s.name], s.name === 'Nova Freight Services' ? [v.key] : []]), 'each its own price, the third stays open'); }

// ── wired in ──
const read = f => fs.readFileSync(W + f, 'utf8'), wb = read('quotation_workbench.js'), qr = read('quote_records.js'), html = read('quotation_workbench.html');
ok(/quote_swap\.js/.test(read('request_view.js')) && /job_stops\.js/.test(html) && /id="jobVia"/.test(html) && /id="pickSupplier"/.test(html)); ok(/supersede: picks/.test(qr) && /\/undelete`/.test(qr) && /\/putback`/.test(qr) && /quote-records\/deleted/.test(qr));
ok(/pickedSupplierId/.test(wb) && /Choose the supplier first, then send it to the manager/.test(wb)); ok(/if\(\(d\.meta\.via\|\|\[\]\)\.length\)viaSync\(d\)/.test(wb), 'a row for a stop without a quotation too');
// 1D56: the old quotation can be looked at from every place that asks to replace it; the lorry quotation replaced from its own page is ticked price by price too
ok((qr.match(/data-qpeek=/g) || []).length >= 3 && (qr.match(/peekBtn\(x/g) || []).length >= 4 && /id = 'qrPeek'/.test(qr)); ok(/const own = f\.replaceOf && S\.list\.filter/.test(qr) && /whole = g => g\.x\.id === f\.replaceOf && SW\(\)\.empty/.test(qr));
ok(/id="qxTwins"/.test(html) && /function lorryTwins\(d\)/.test(wb) && /if\(new Set\(S\)\.size!==S\.length\)continue/.test(wb), 'two rows of one lorry are made one only when no haulier has a price in both');
// 1D57: the SST of a quotation goes along with the QTY and the rate it is on
{ const K = require(require('path').join(__dirname, '../../web/sst_follow.js')), F = (d, go) => { const was = K.snap(d); go(); for (const x of K.follow(was, d, q => q.sst == null ? null : { pct: q.sst, mix: 0 }, new Set())) x.s.sstAmount = String(x.now); };      // 1D84: in a file of its own
  const job = (sst, bids) => ({ suppliers: [{ id: 'a', sstAmount: String(sst) }], sections: [{ rows: bids.map((b, i) => ({ id: 'r' + i, bids: { a: { fx: '1', ...b } } })) }] }), three = d => F(d, () => { for (const r of d.sections[0].rows) r.bids.a.qty = String(r.bids.a.qty * 3); }), q = sst => ({ src: 'qr', ...(sst == null ? {} : { sst }) });
  let d = job(186, [{ rate: '2900', qty: '1', quote: q(6) }, { rate: '200', qty: '1', quote: q(6) }]); three(d); eq(d.suppliers[0].sstAmount, '558');
  d = job(174, [{ rate: '2900', qty: '1', quote: q(6) }, { rate: '200', qty: '1', quote: q(0) }]); three(d); eq(d.suppliers[0].sstAmount, '522', 'only on the fee that carries it');
  d = job(186, [{ rate: '2900', qty: '1', quote: q() }, { rate: '200', qty: '1', quote: q() }]); three(d); eq(d.suppliers[0].sstAmount, '558', 'an older job: 6% of everything');
  d = job(100, [{ rate: '2900', qty: '1', quote: q() }]); three(d); eq(d.suppliers[0].sstAmount, '100', 'an amount that is no percentage of it: typed by hand, left alone');
  d = job('', [{ rate: '2900', qty: '1', quote: q(6) }]); three(d); eq(d.suppliers[0].sstAmount, ''); }
ok(/data-qdel="ask"/.test(qr) && /\/deletefee`/.test(qr) && /twice: canEdit\(\)/.test(qr));
{ const a = rec('Quick 2 Go Logistic', [L('Low loader 30T 45ft', 3300), L('10T lorry', 1400)], { quoteDate: '2026-11-02' }), b = rec('Quick 2 Go Logistic', [L('Low loader 30T,45ft', 3150)], { quoteDate: '2026-12-20' }), c = rec('Nova Freight Services', [L('Low loader 45ft', 3400)]);
  const H = { head: '<h2>x</h2>', esc: x => String(x == null ? '' : x), rm: v => 'RM ' + v, short: s => s, supKey: s => s.toUpperCase(), stKey: () => 'valid', stWords: () => 'Valid', docLink: () => '', pjName: x => x, day: x => x, twice: w => `<i data-two="${w.x.id}"></i>`, UI: { field: () => '', empty: () => '', count: (n, w) => n + ' ' + w, pager: () => '', pageOf: L => ({ rows: L, at: 0 }), states: () => '' }, tripKey: r => r.destination, newBtn: '', scanBtn: '', from: () => '' };
  let h = ''; try { h = LQ.page({ list: [a, b, c], loc: { q: '', size: '', st: 'valid' }, at: 0 }, H); } catch (e) { h = 'ERR ' + e.message; }
  eq((h.match(/data-two=/g) || []).length, 2, 'the two prices of one haulier are both shown, each with its buttons ' + h.slice(0, 80)); }
for (const f of ['quote_swap.js', 'job_stops.js', 'lorry_board.js', 'local_quotes.js', 'quote_records.js']) ok(!/[\u3400-\u9fff]/.test(read(f)), f + ' English only');
{ const G = S.of(neu([L('Low loader 30T,45ft', 3150), L('Tipper 10T', 900)]), [old], key, 'PB0958'); ok(/ 1 price is new\.$/.test(S.say(G[0], null, rm)), 'a price it never had is said as new'); }
console.log(`V1D55 TESTS: ${n} passed`);
