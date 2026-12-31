// 1D46 · fee mapping in the browser (the same answers as the server, one kind for all the names of a fee, the rows of a job), and Local Quotes as one line for each lorry
const fs = require('fs'), path = require('path');
let passed = 0, failed = 0; const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 600)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; (0, eval)(read('bm_places_data.js')); require(web('fee_names.js')); require(web('fee_types.js')); require(web('quote_aligner.js'));
const C = globalThis.BMQuoteCalc = require(web('quote_record_calc.js')); globalThis.BMProject = require(web('project_no.js')); globalThis.BMQuoteFind = require(web('quote_find.js')); (0, eval)(read('kind_history.js'));
const T = globalThis.BMFeeTypes, A = globalThis.BMQuoteAligner, K = globalThis.BMKindHistory, W = JSON.parse(fs.readFileSync(path.join(__dirname, '../fixtures/fee_words.json'), 'utf8'));

const wrong = []; for (const [k, L] of Object.entries(W)) for (const n of L) if (T.classify(n).types[0] !== k) wrong.push([n, k, T.classify(n).types]);
check('every name goes to its fee, as on the server', !wrong.length, wrong);
// all the names of one fee stand in one part of the job; the ones that really are two things are named here
const TWO = new Set(['WAITING', 'CONTAINER_MAINTENANCE', 'AIRPORT', 'PERMIT', 'ALL_IN']), split = [];
for (const [k, L] of Object.entries(W)) { const b = new Map(); for (const n of L) { const x = C.bucketOf({ type: n }, {}); b.set(x, [...(b.get(x) || []), n]); } if (b.size > 1 && !TWO.has(k)) split.push([k, [...b]]); }
check('one kind for all the names of a fee', !split.length, split);
const kind = (t, rec) => C.bucketOf({ type: t }, rec || {});
check('an over-size surcharge belongs to the freight, or to the lorry', kind('Overlength surcharge') === 'freight' && kind('OOG surcharge') === 'freight' && kind('Overlength surcharge', { mode: 'Land' }) === 'haul' && kind('Over dimension permit') === 'docs');
check('freight forwarding is no freight', kind('Freight forwarding fee') === 'docs' && kind('Freight charge') === 'freight' && kind('Container freight station') === 'port');
// a job with a row for each fee: a supplier's words find their own row
const rows = ['Ocean freight', 'THC', 'B/L fee', 'D/O fee', 'Seal fee', 'Customs clearance', 'Haulage', 'Port charges', 'Certificate of origin', 'Unstuffing', 'VGM', 'Fuel surcharge', 'Agency fee'].map((name, id) => ({ id, name, bids: {} }));
for (const [n, want] of [['Ocen frieght 40HC', 0], ['Terminal Handlng Charges', 1], ['OBL issuance', 2], ['DO release fee', 3], ['Sealing fee', 4], ['Customs clearing charges', 5], ['Sidelifter', 6], ['Wharf charges', 7], ['Form E', 8], ['Destuffing', 9], ['Container weighing fee', 10], ['Diesel surcharge', 11], ['Agent fee', 12]]) {
  const best = rows.map(r => ({ id: r.id, s: A.score({ description: n, rate: 100 }, r, null, '').score })).sort((a, b) => b.s - a.s)[0]; check(`${n} → ${rows[want].name}`, best.id === want && best.s >= .55, best); }

// the earlier prices hold the same fees as the row of the job, also when a person put a fee in another row
const line = (type, rate) => ({ type, rate, uom: 'CONT', currency: 'MYR' }), rec = (id, sup, of, vg) => ({ id, recordNo: 'Q-' + id, supplier: sup, mode: 'FCL', origin: 'Port Klang', destination: 'Jakarta, Indonesia', quoteDate: '2026-11-0' + id, state: 'Valid', cargo: {}, lines: [line('Ocean freight 40HC', of), line('VGM', vg), line('THC 40HC', 500)] });
const R = [rec(1, 'Alpha Line', 3000, 60), rec(2, 'Beta Line', 2800, 70)], part = (d, a) => ({ d, a, r: a, q: 1, u: 'CONT' }), bid = (id, P) => ({ rate: String(P.reduce((t, p) => t + p.a, 0)), qty: '1', uom: 'LOT', quote: { src: 'qr', id, per: 'LOT', parts: P } });
const job = vgmIn => ({ id: 'j', meta: { origin: 'Port Klang', destination: 'Jakarta' }, suppliers: [{ id: 'a', name: 'Alpha Line' }], sections: [{ rows: [{ id: 'f', name: 'Freight & surcharges', bids: { a: bid(1, [part('Ocean freight 40HC', 3000), ...(vgmIn === 'f' ? [part('VGM', 60)] : [])]) } }, { id: 'p', name: 'Port & handling', bids: { a: bid(1, [part('THC 40HC', 500), ...(vgmIn === 'p' ? [part('VGM', 60)] : [])]) } }] }] });
const last = (j, i) => (K.history(j, j.sections[0].rows[i], R, false).suppliers[0] || { points: [{}] }).points[0].rate;
check('VGM in the freight row', last(job('f'), 0) === 2870 && last(job('f'), 1) === 500, [last(job('f'), 0), last(job('f'), 1)]);
check('VGM in the port row', last(job('p'), 0) === 2800 && last(job('p'), 1) === 570, [last(job('p'), 0), last(job('p'), 1)]);

// ── the fees of several suppliers side by side
const row = (...L) => { const a = T.align(L.map(x => x.map(s => { const [name, unit, size] = s.split(' | '); return { name, unit: unit || 'CONT', size }; }))); return a.rows.map(r => r.names.join(' + ')).join('; '); };
for (const [n, got, want] of [
  ['one fee under three names is one row', row(['Ocean freight 40HC', 'B/L fee | SET'], ["O/F 40'HC", 'OBL issuance | SET'], ['Ocen frieght 40HC', 'Bill of landing fee | SET']), "Ocean freight 40HC + O/F 40'HC + Ocen frieght 40HC; B/L fee + OBL issuance + Bill of landing fee"],
  ['the telex release does not stand in the row of the B/L', row(['B/L fee | SET', 'Telex release | SET'], ['Express release | SET']), 'B/L fee; Telex release + Express release'],
  ['BAF and EBS are two surcharges', row(['BAF'], ['EBS']), 'BAF; EBS'], ['1D52: clearance beside a declaration, when nobody charges both', row(['Customs clearance | SET'], ['K2 declaration | SET']), 'Customs clearance + K2 declaration'], ['clearance is no declaration for a supplier with both', row(['Customs clearance | SET', 'K2 declaration | SET'], ['K2 declaration | SET']), 'Customs clearance; K2 declaration + K2 declaration'],
  ['per container or per set: one fee', row(['THC 40HC'], ['Terminal charges | SET']), 'THC 40HC + Terminal charges'], ['the far end is another charge', row(['THC'], ['DTHC']), 'THC; DTHC'],
  ['a price per container is none per CBM', row(['Ocean freight 40HC'], ['Ocean freight LCL | W/M']), 'Ocean freight 40HC; Ocean freight LCL'],
  ['two sizes, each with its own', row(['Ocean freight 20GP', 'Ocean freight 40HC'], ['O/F 40HC', 'O/F 20GP']), 'Ocean freight 20GP + O/F 20GP; Ocean freight 40HC + O/F 40HC'],
  ['the nearest one first', row(['Haulage to port | TRIP', 'Haulage to depot | TRIP'], ['Trucking to depot | TRIP', 'Trucking to port | TRIP']), 'Haulage to port + Trucking to port; Haulage to depot + Trucking to depot'],
  ['names no rule knows, by their words', row(['Amity fee | SET'], ['Amity charges | SET'], ['Harmony fee | SET']), 'Amity fee + Amity charges; Harmony fee'],
]) check(n, got === want, got);
check('the row has the clearest of the names', T.clearest(['DGC', 'Gate charges', 'Depot gate charge']) === 'Depot gate charge' && T.clearest(['OBL issuance', 'B/L fee']) === 'B/L fee' && T.clearest(['Terminal Handlng Charges', 'THC 40HC']) === 'THC 40HC' && T.clearest(['Xyz']) === 'Xyz');

// ── Local Quotes: a line for each lorry, the cheapest first, the others one click away
(0, eval)(read('local_quotes.js')); const LQ = globalThis.BMLocalQuotes;
const q = (id, sup, o) => ({ id, recordNo: 'Q-' + id, supplier: sup, origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', project: 'PB0958', quoteDate: '2026-12-01', state: 'Valid', mode: 'Land', sstPercent: 6, ...o }), t = (type, rate, o) => ({ type, uom: 'TRIP', rate, sst: true, ...o });
const list = [q('1', 'Orion Lavish Trading', { lines: [t('Transportation, 40 ft lorry, below 22T', 1450), t('Transportation, 24 ft lorry, below 10T', 1350, { alt: true }), t('Additional pick up point (40ft)', 200, { cond: 'if' })] }), q('2', 'Quick 2 Go Logistic', { lines: [t('Lorry 10T', 1200), t('Lorry 40ft', 1650, { alt: true }), t('Tailgate', 80)] }), q('3', 'Old Haulier', { state: 'Expired', lines: [t('Lorry 10T', 900)] })];
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), H = { esc, rm: v => 'RM ' + Number(v).toFixed(2), UI: { pageOf: (L, at, per) => ({ rows: L.slice(0, per), at: 0 }), pager: () => '', states: L => 'STATES ' + L.map(x => x[1] + ' ' + x[2]).join(', ') }, stKey: r => r.state === 'Expired' ? 'expired' : 'valid', stWords: r => r.state, supKey: s => s, short: s => s, docLink: () => '', pjName: s => s, loadName: k => C.loadName(k, true), tripKey: r => r.destination, canJob: true, scanBtn: '', newBtn: '' };
const page = loc => LQ.page({ list, loc, at: 0 }, H), n = (s, re) => (s.match(re) || []).length;
const all = page({ q: 'PB0958', size: '', st: 'valid' }); check('a line for each lorry', n(all, /class="ql-tr[ "]/g) === 2 && n(all, /1 more price</g) === 2 && n(all, /<svg/g) === 2, [n(all, /class="ql-tr[ "]/g), n(all, /1 more price</g)]);
check('the cheapest stands first', /RM 1200\.00<\/b> <em class="ql-lowest">Lowest/.test(all) && /RM 1450\.00<\/b> <em class="ql-lowest">Lowest/.test(all) && !/RM 1650/.test(all));
const id = /data-locmore="([^"]+LORRY 10T[^"]*)"/.exec(all)[1], more = page({ q: 'PB0958', size: '', st: 'valid', more: new Set([id]) }); check('the others on a click, with what they cost more', n(more, /class="ql-tr[ "]/g) === 3 && /\+RM 150\.00/.test(more) && /aria-expanded="true"/.test(more), n(more, /class="ql-tr[ "]/g));
const one = page({ q: 'PB0958 40ft', size: '', st: 'valid' }); check('one lorry asked for: every haulier at once', n(one, /class="ql-tr[ "]/g) === 2 && !/data-locmore/.test(one) && /RM 1650/.test(one) && !/RM 1200/.test(one), n(one, /class="ql-tr[ "]/g));
check('an extra is said once, a fee that is always charged beside its price', n(one, /Additional pick up point/g) === 1 && /Only if needed/.test(one) && /Also charged: Tailgate/.test(one));
check('the states count what was found', /STATES Valid 4, Ending in 30 days 0, Expired 1/.test(all) && !/STATES/.test(one), /STATES[^<]*/.exec(all));
check('the words of the paper: below 10T', /24 ft lorry, below 10T/.test(more) && /title="Open the quotation">Trailer 20T 40ft</.test(more) && !/>40ft</.test(more) && LQ.lorry({ l: { type: 'Lorry 10T' }, t: 10, f: 0, kind: '' }) === '10T');
console.log(`V1D46 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
