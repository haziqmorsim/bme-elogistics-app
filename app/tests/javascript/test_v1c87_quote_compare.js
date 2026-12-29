/* 1C87 · Quote records: a route is split into like-for-like comparisons. 1D22: one for each load (LCL, a 20ft, a 40ft, a 40HC …), the
   lorries and the barges by their size too. Synthetic names only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), src = read('quote_records.js');
let P = 0, F = 0; const J = v => JSON.stringify(v), check = (n, ok, i = '') => { ok ? P++ : (F++, console.log('FAIL', n, '<-', String(typeof i === 'string' ? i : J(i)).slice(0, 500))); };
const el = () => ({ className: '', dataset: {}, style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [], classList: { add() {}, remove() {}, toggle() {} } });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' }, history: { state: null, pushState() {}, replaceState() {}, back() {} }, location: { href: 'http://x/' }, scrollTo() {}, innerWidth: 1280 };
const ctx = vm.createContext({ window, document: { createElement: el, body: el(), head: el(), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {} } },
  localStorage: { getItem: () => null, setItem() {} }, console, setTimeout, clearTimeout, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, innerWidth: 1280, addEventListener() {}, CSS: { escape: s => s } });
for (const f of ['bm_lorry.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js']) { vm.runInContext(read(f), ctx, { filename: f }); Object.assign(ctx, { BMLorry: window.BMLorry, BMCur: window.BMCur, BMQuoteCalc: window.BMQuoteCalc }); }
const T = window.BMQuoteRecords._test, C = window.BMQuoteCalc;

// the lorry or the barge a fee is for
const veh = (t, f) => C.vehicleOf({ type: t }, f || 'LORRY');
check('a lorry by its tonnes, a trailer by its length', veh('10T lorry') === '10T' && veh('Lorry 5 tons') === '5T' && veh('1.5 tonne van') === '1.5T' && veh('10T 24ft') === '10T' && veh('20T 40ft') === '40ft' && veh("40' trailer") === '40ft', veh('20T 40ft'));
check('a lorry with a crane and a low loader are other vehicles', veh('Lorry crane 10T') === '10T crane' && veh('35T low loader') === '35T low loader' && veh('Low bed trailer') === 'low loader', veh('Lorry crane 10T'));
check('barge feet', veh('Barge 300ft', 'BARGE') === '300ft' && veh("Landing craft (LCT) 250'", 'BARGE') === '250ft', veh("Landing craft (LCT) 250'", 'BARGE'));
check('a crane alone, a plain fee: for every size', !veh('Crane 25 ton') && !veh('Customs clearance') && !veh('Documentation fee') && !veh('Lorry transport') && !veh("THC 40'"), veh('Crane 25 ton'));
// what a quotation is by
const L = (...t) => t.map(x => typeof x === 'string' ? { type: x, uom: 'TRIP', rate: 100 } : { rate: 100, ...x }), kind = r => C.kindOf(r);
check('kinds: lorry, container, barge, LCL by CBM, air', kind({ lines: L('10T lorry') }) === 'Lorry' && kind({ lines: L('Trucking 40HC', 'THC') }) === 'Container' && kind({ lines: L('Barge 300ft', 'Stevedoring') }) === 'Barge'
  && kind({ lines: L({ type: 'Freight', uom: 'W/M' }, { type: 'Documentation', uom: 'BL' }) }) === 'LCL' && kind({ mode: 'Air', lines: L('Air freight') }) === 'Air');
check('the written mode wins (LCL, FCL, Land)', kind({ mode: 'LCL', lines: L('Trucking 10T') }) === 'LCL' && kind({ mode: 'FCL', lines: L('Freight') }) === 'Container' && kind({ mode: 'Land', lines: L('Transport') }) === 'Lorry');

// the comparisons of a route
let no = 0; const rec = (id, supplier, lines, x) => ({ id, recordNo: 'Q-' + (++no), supplier, origin: 'TOWN A', destination: 'TOWN B', state: 'Valid', validFrom: '2020-01-01', validUntil: '2099-01-01', createdAt: '2026-01-01', lines: L(...lines), ...x });
const groups = list => { T.S.list = list; return T.comparisons(T.routeOf(list[0])); }, ids = G => G.map(g => g.rows.map(r => r.id).sort().join(''));
const G = groups([rec('a', 'Example Haulage', ['10T lorry', '20T 40ft', 'Customs clearance']), rec('b', 'Example Cranes', ['Lorry crane 10T', '20T 40ft']), rec('c', 'Example Forwarding', [{ type: 'THC', uom: 'CONT' }, { type: 'Freight 40HC', uom: 'CONT' }, { type: 'Freight 20GP', uom: 'CONT' }]),
  rec('d', 'Sample Transport', ['5T lorry']), rec('e', 'Sample Shipping', ['Barge 300ft', 'Barge 230ft']), rec('f', 'Example Marine', ['Barge 300ft', 'Landing craft (LCT) 250ft', 'Stevedoring']),
  rec('g', 'Sample Lines', [{ type: 'Ocean freight', uom: 'W/M' }], { mode: 'LCL' }), rec('h', 'Example Lines', [{ type: 'Ocean freight', uom: 'CBM' }, { type: 'B/L fee', uom: 'BL' }], { mode: 'LCL' })]);
check('like for like: LCL, each container size, each lorry, each barge', J(G.map(g => [g.load, g.rows.map(r => r.id).sort().join('')])) === J([['LCL', 'gh'], ['20FT', 'c'], ['40HC', 'c'], ['LORRY 5T', 'd'], ['LORRY 10T', 'a'], ['LORRY 40ft', 'ab'], ['LORRY 10T crane', 'b'], ['BARGE 230ft', 'e'], ['BARGE 250ft', 'f'], ['BARGE 300ft', 'ef']]), G.map(g => [g.key, g.rows.map(r => r.id)]));
check('a 10-tonne lorry is not added to a 40ft trailer of the same paper', T.priced && G.filter(g => /LORRY (10T|40ft)$/.test(g.load)).every(g => T.figures(g).low.total === (g.rows.some(r => r.id === 'b') ? 100 : 200)), G.map(g => [g.load, T.figures(g).low && T.figures(g).low.total]));
check('1D22: a 20ft is not added to a 40HC: the same paper, a price for each', G.filter(g => /20FT|40HC/.test(g.load)).every(g => T.figures(g).low.total === 200), G.map(g => T.figures(g).low && T.figures(g).low.total));
const G2 = groups([rec('x', 'One Example', ['10T lorry']), rec('y', 'Two Example', ['Lorry transport', 'Toll'])]);
check('a lorry quotation with no size written goes with the only size there is', G2.length === 1 && G2[0].load === 'LORRY 10T' && G2[0].rows.length === 2 && T.linesOf(T.S.list[1]).length === 1, ids(G2));
{ T.S.cxGroup = ''; const X = T.routeContext(G2[0].route, false), h = T.rankHtml(X).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); check('… and says so', /Two Example [^>]{0,40}no size written/.test(h), h.slice(0, 500));
  const d = T.compareHtml(T.S.list[1]).replace(/<[^>]+>/g, ' '); check('… also on its own page: compared with the 10T', /1 other quotation, Lorry 10T/.test(d.replace(/\s+/g, ' ')), d.slice(0, 400)); }
{ const G4 = groups([rec('x', 'One Example', ['10T lorry']), rec('y', 'Two Example', ['Lorry transport']), rec('z', 'Three Example', ['40ft trailer'])]); check('with two sizes it stands on its own', J(G4.map(g => g.load)) === J(['LORRY', 'LORRY 10T', 'LORRY 40ft']), G4.map(g => g.load)); }
const G3 = groups([rec('x', 'One Example', ['10T lorry']), rec('y', 'Two Example', ['10T lorry'], { state: 'Expired', validUntil: '2020-02-01' }), rec('z', 'Three Example', [{ type: 'Freight 40HC', uom: 'CONT' }]), rec('w', 'Four Example', [{ type: 'Freight 40HC', uom: 'CONT' }])]);
check('the page of the route opens on the load most suppliers quote today', T.mainOf(G3[0].route).load === '40HC', G3.map(g => [g.load, T.figures(g).sups]));
// a quotation not valid yet, a price that was lower before
const soon = new Date(Date.now() + 40 * 864e5).toISOString().slice(0, 10), R = [rec('p', 'One Example', [{ type: 'Freight 40HC', uom: 'CONT', rate: 5000 }]), rec('q', 'Two Example', [{ type: 'Freight 40HC', uom: 'CONT', rate: 5600 }]), rec('r', 'Three Example', [{ type: 'Freight 40HC', uom: 'CONT', rate: 100 }], { validFrom: soon }), rec('s', 'Four Example', [{ type: 'Freight 40HC', uom: 'CONT', rate: 4100 }], { state: 'Expired', validUntil: '2020-02-01' })];
T.S.list = R; T.S.cxGroup = ''; T.S.cxHide = {}; const X = T.routeContext(T.routeOf(R[0]), false), rank = T.rankHtml(X), plain = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
check('a quotation not valid yet is shown but not ranked', /class="ql-tr low" data-go data-qopen="p"/.test(rank) && /data-qopen="r"/.test(rank) && X.D.low === 5000, plain(rank).slice(0, 400));
check('the ranking says the kind of fee that differs most and a lower price that has ended', /Biggest difference: Freight & surcharges, RM 5,000\.00 from One Example and RM 5,600\.00 from Two Example/.test(plain(rank).replace(/&amp;/g, '&')) && /Lower before: RM 4,100\.00 from Four Example, ended 1 Feb 2020, RM 900\.00 less than now/.test(plain(rank)), plain(rank).slice(-420));
T.S.cxHide[X.key] = ['one example']; const X2 = T.routeContext(T.routeOf(R[0]), false), rank2 = T.rankHtml(X2);
check('a supplier is left out with its tick, kept in this browser per comparison, one click puts it back', /aria-checked="false" aria-label="Compare One Example"/.test(rank2) && /left out/.test(rank2) && /data-qcxsupall/.test(rank2) && X2.D.cols.every(c => c.y.id !== 'p') && src.includes("keep('bm.qr.cxhide'"), plain(rank2).slice(0, 400)); T.S.cxHide = {};
// the details, one at a time
T.S.cxView = 'fees'; const fees = plain(T.moreHtml(X)).replace(/&amp;/g, '&');
check('the fees side by side: other fees by kind, the total, valid until', /Freight & surcharges/.test(fees) && /Total/.test(fees) && /Valid until/.test(fees), fees.slice(0, 500));
T.S.cxView = 'valid'; const valid = plain(T.moreHtml(X)); check('the validity: the supplier, then the dates in a few words', /One Example/.test(valid) && /until 1 Jan 2099/.test(valid) && /Not valid yet/.test(valid), valid.slice(0, 400));
T.S.cxView = 'history'; check('the price history is its own view', /Price history/.test(plain(T.moreHtml(X)))); T.S.cxView = 'fees';
check('nothing found: the whole list is one click away', src.includes('data-qa="showall"') && src.includes("if (a === 'showall')"));
console.log(`test_v1c87_quote_compare: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
