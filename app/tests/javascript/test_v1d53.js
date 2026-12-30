/* 1D53 (asked): the picker of "Map supplier quote" finds "orion, 20t"; every lorry is known by its kind, stands on its own row and is drawn as what it is */
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'); let n = 0; const ok = (v, m) => { assert.ok(v, m); n++; }, eq = (a, b, m) => { assert.deepStrictEqual(a, b, m); n++; };
global.window = globalThis; global.document = { addEventListener() {} };
for (const f of ['bm_places_data.js', 'bm_smart_search.js', 'fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'quote_aligner.js', 'project_no.js', 'quote_find.js', 'local_quotes.js', 'lorry_board.js']) require(W + f);
const Q = BMQuoteCalc, LQ = BMLocalQuotes, L = (type, rate, x) => ({ type, rate, uom: 'TRIP', currency: 'MYR', ...x }); let k = 0;
const rec = (supplier, ...lines) => ({ id: 'r' + (++k), supplier, mode: 'Land', project: 'PB0958', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', state: 'Valid', lines });

// ── the kind of lorry in every way it is written ──
for (const [t, v] of [['Low boy 45ft', '45ft low loader'], ['L/loader 45ft', '45ft low loader'], ['Lo-loader 45ft', '45ft low loader'], ['Lowbeder 45ft', '45ft low loader'], ['Lower loader 45ft', '45ft low loader'], ['Low loader 45ft', '45ft low loader'], ['Lowbed 40ft', '40ft low loader'],
  ['Side loader 40ft', '40ft side loader'], ['Tipper 10T', '10T tipper'], ['Self loader 10T', '10T self loader'], ['Tilt tray 10T', '10T self loader'], ['Lorry 10T with crane', '10T crane'], ['HIAB 10T', '10T crane'], ['Tanker lorry 20T', '20T tanker'], ['Refrigerated lorry 5T', '5T reefer'],
  ['Step deck 40ft', '40ft step deck'], ['Extendable trailer 60ft', '60ft extendable'], ['Multi axle trailer 60ft', '60ft modular'], ['Lorry 10T 24ft', '10T'], ['Curtain sider 40ft', '40ft'], ['Van 1T', '1T'], ['Crane 50T', '']]) eq(Q.vehicleOf(L(t, 1), 'LORRY'), v, t);
for (const t of ['Low boy 45ft', 'L/loader 45ft', 'Side loader 40ft', 'Curtain sider 40ft', 'Step deck 40ft', 'Van 1T', 'Tilt tray 10T']) eq(Q.bucketOf(L(t, 1), { mode: 'Land' }), 'haul', t);
eq(Q.softOf('Lorry 10T, insurance not covered by us'), '', 'not covered is no covered lorry');

// ── its drawing ──
const look = t => /data-look="([^"]*)"/.exec(LQ.drawing(LQ.rows([rec('A', L(t, 100))], () => 'valid')[0]))[1];
for (const [t, v] of [['Lorry 10T 24ft', 'lorry'], ['20T 40ft', 'lorry'], ['Low boy 45ft', 'low loader'], ['Lowbed 40ft', 'low loader'], ['HIAB 10T', 'crane'], ['Side loader 40ft', 'side loader'], ['Tipper 10T', 'tipper'], ['Flatbed 40ft', 'platform'], ['Platform 30T 45ft', 'platform'], ['Open lorry 10T', 'open'], ['Curtain sider 40ft', 'curtain sider'], ['Box van 3T', 'box'], ['Van 1T', 'van'],
  ['Tanker lorry 20T', 'tanker'], ['Refrigerated lorry 5T', 'reefer'], ['Self loader 10T', 'self loader'], ['Step deck 40ft', 'step deck'], ['Extendable trailer 60ft', 'extendable'], ['Multi axle trailer 60ft', 'modular'], ['High fence lorry 5T', 'high fence']]) eq(look(t), v, t);
{ const W0 = LQ.rows([rec('A', L('High fence lorry 40ft', 1500)), rec('B', L('Curtain sider 40ft', 1600))], () => 'valid'); eq(W0[0].load, W0[1].load, 'one lorry for two hauliers'); eq(LQ.lookOf(W0[0], W0), '', 'they do not say the same: a plain lorry'); }
ok(!/NaN|undefined/.test(['Lorry', 'Van', 'Low loader', 'Tipper'].map(t => LQ.drawing(LQ.rows([rec('A', L(t, 5))], () => 'valid')[0])).join('')), 'a lorry with no size is drawn too');

// ── two lorries are two rows, never one sum ──
const rowsOf = (...R) => { const K = Q.kindRows(R.map(r => ({ rec: r, lines: r.lines }))); return K.rows.map(x => x.label.replace('Delivery & haulage', 'D') + ': ' + R.map(r => r.lines.filter(l => K.of.get(l) === x.id).map(l => l.rate).join('+') || '-').join(' | ')); };
eq(rowsOf(rec('A', L('Tipper 10T', 500), L('Lorry 10T 24ft', 800)), rec('B', L('10T lorry', 850))), ['D, Lorry 10T 24ft: 800 | 850', 'D, Tipper 10T: 500 | -'], 'a tipper beside a lorry');
eq(rowsOf(rec('A', L('Flatbed 40ft', 1500), L('Curtain sider 40ft', 1650)), rec('B', L('40ft trailer', 1550))), ['D, Trailer 20T 40ft: 1650 | 1550', 'D, Platform 40ft: 1500 | -'], 'two bodies of one paper');
eq(rowsOf(rec('A', L('Curtain sider 40ft', 1650)), rec('B', L('40ft trailer', 1550))), ['D: 1650 | 1550'], 'one body each: one row');
eq(rowsOf(rec('A', L('Lowbeder 45ft', 3000), L('20T 40ft', 1500)), rec('B', L('L/loader 45ft', 3100), L('40ft trailer', 1450)), rec('C', L('Low boy 45ft', 3200))), ['D, Trailer 20T 40ft: 1500 | 1450 | -', 'D, Low loader 45ft: 3000 | 3100 | 3200'], 'low loaders in three words');
eq(rowsOf(rec('A', L('Trailer', 1500), L('Low loader', 3500)), rec('B', L('40ft trailer', 1450), L('Low loader 45ft', 3400))), ['D, Trailer 20T 40ft: 1500 | 1450', 'D, Low loader 45ft: 3500 | 3400'], 'a trailer without a size');
eq(Q.loads(rec('A', L('Van', 300), L('Lorry 10T', 800))).length, 2, 'a van without a size is not added to the lorry'); eq(Q.loads(rec('A', L('Transport charges', 300), L('Lorry 10T', 800))).length, 1, 'transport charges are no second lorry');
{ const r = rec('A', L('Prime mover', 300), L('Trailer', 200)); eq(Q.loads(r), ['LORRY'], 'a prime mover and its trailer go together'); }
{ const f = { ...rec('A', L('Haulage 40HC', 700), L('Side loader 40HC', 900, { alt: true })), mode: 'FCL', lines: [L('Ocean freight 40HC', 2000, { uom: 'CONT' }), L('Haulage 40HC', 700), L('Side loader 40HC', 900, { alt: true })] }; eq(Q.loads(f), ['40HC'], 'a side loader of a container stays with the container'); }
eq(LQ.title(LQ.rows([rec('A', L('Lorry 10T 24ft', 1), L('10T lorry', 2))], () => 'valid')[0]).split('10T').length, 2, 'the size is written once');

// ── one haulier with two prices for a class, words without a size ──
const lq = (...R) => { const m = new Map(); for (const w of LQ.rows(R, () => 'valid')) { if (!m.has(w.load)) m.set(w.load, []); m.get(w.load).push(w); } return [...m.values()].map(L => LQ.title(L[0], L) + ': ' + L.map(w => w.x.supplier + ' ' + w.l.type).join(', ')).sort(); };
eq(lq(rec('A', L('Low loader 40ft', 1), L('Low loader 30T 40ft', 2), L('40ft trailer', 3))), ['Low loader 30T 40ft: A Low loader 30T 40ft', 'Low loader 40ft: A Low loader 40ft', 'Trailer 20T 40ft: A 40ft trailer'], 'two low loaders of one paper stay low loaders');
eq(lq(rec('A', L('Curtain sider', 1)), rec('B', L('Tipper 20ft', 2))).length, 2, 'a curtain sider without a size is not the tipper of another haulier');
eq(lq(rec('A', L('20T 40ft lorry', 1), L('40ft van', 2)), rec('B', L('Lorry 20T 40ft', 3))).filter(x => /A 20T 40ft lorry, B Lorry 20T 40ft/.test(x)).length, 1, 'the one written the same way');
eq(rowsOf(rec('A', L('Low loader', 3000), L('Low loader 45ft', 3500))).length, 2, 'a low loader with and one without a size on one paper: two prices'); eq(rowsOf(rec('A', L('Low loader 45ft', 3500), L('Low loader escort', 200))), ['D: 3500+200'], 'its permit goes with it');

// ── the words it is found by ──
ok(/20T 40ft/.test(Q.lorryWords(L('Lorry 40 ft, below 22T', 1))), '40 ft, below 22T is a 20T'); ok(/lowbed/.test(Q.lorryWords(L('Low boy 45ft', 1))), 'a low boy is a lowbed'); eq(Q.lorryWords(L('Additional drop, lorry below 10T', 1, { cond: 'if' })), '', 'an extra is not looked for');
{ const P = LQ.read('PB0958 side loader 40ft'); eq([P.kind, P.f, P.words], ['side loader', 40, ['pb0958']], 'typed'); const R = LQ.rows([rec('A', L('Side loader 40ft', 9), L('40ft trailer', 8))], () => 'valid'); eq(LQ.find(R, 'PB0958 side loader').rows.map(w => w.rate), [9], 'found'); eq(LQ.read('kulim lowbed').kind, 'low', 'lowbed'); }

// ── a new row of a job: with the other lorries ──
const S = [{ id: 'a', name: 'Lorry transport', rows: [{ name: 'Lorry 10T 24ft' }] }], sec = d => BMQuoteAligner.suggestSection({ description: d }, S, 'Domestic').name;
eq(sec('HIAB 10T'), 'Lorry transport', 'a lorry crane'); eq(sec('Low boy 45ft'), 'Lorry transport', 'a low boy'); ok(/Crane/.test(sec('Crane 50T hire')), 'a hired crane stays a crane');

// ── the picker ──
const wb = fs.readFileSync(W + 'quotation_workbench.js', 'utf8');
ok(/QA\.ended=open\('Expired'\)/.test(wb), 'ended quotations are found too'); ok(/These are without <b>/.test(wb), 'the nearest ones when none has all'); ok(/data-qa-other/.test(wb), 'one picked: the others step aside'); ok(/qaUseRecord\(r,false,qaLoadTyped\(r\)\|\|undefined\)/.test(wb), 'the lorry typed is the one taken');
for (const f of ['local_quotes.js', 'lorry_board.js', 'quote_record_calc.js']) ok(!/[\u4e00-\u9fff]/.test(fs.readFileSync(W + f, 'utf8')), f + ' in English');
console.log(`test_v1d53.js: ${n} checks passed`);
