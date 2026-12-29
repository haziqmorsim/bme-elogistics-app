/* 1D42 · one place written in several ways is one trip inside a project; Compare in the place of Lorry Quotes; the quotations of a project ticked
   for a job. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..', '..'), W = path.join(ROOT, 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), J = JSON.stringify;
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : J(i)).slice(0, 900)); } };
const store = {}, el = () => ({ className: '', dataset: {}, style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [], classList: { add() {}, remove() {}, toggle() {} } });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' }, history: { state: null, pushState() {}, replaceState() {}, back() {} }, location: { href: 'http://x/#lorry' }, scrollY: 0, scrollTo() {}, innerWidth: 1280 };
const ctx = vm.createContext({ window, document: { createElement: el, body: el(), head: el(), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { toggle() {} } } },
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } }, console, setTimeout, clearTimeout, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {}, CSS: { escape: s => s } });
for (const f of ['bm_smart_search.js', 'bm_lorry.js', 'fee_names.js', 'quote_aligner.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'job_lorry_pick.js', 'quote_records.js']) { try { vm.runInContext(read(f), ctx, { filename: f }); } catch (e) { console.log('FAIL loads', f, e.message); F++; } Object.assign(ctx, { BMLorry: window.BMLorry, BMCur: window.BMCur, BMQuoteCalc: window.BMQuoteCalc, BMQuoteAligner: window.BMQuoteAligner || ctx.BMQuoteAligner }); if (ctx.BMSmartSearch) window.BMSmartSearch = ctx.BMSmartSearch; }
const C = window.BMQuoteCalc, T = window.BMQuoteRecords._test, S = T.S, text = h => String(h).replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').replace(/ ([,.])/g, '$1').trim(), pad = n => String(n).padStart(2, '0'), at = n => { const d = new Date(Date.now() + n * 864e5); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const fee = (type, rate, uom, x) => ({ type, rate, uom: uom || 'CONT', ...x }), rec = (id, supplier, to, lines, x) => ({ id, recordNo: 'Q-' + id, supplier, origin: 'Port Example', destination: to, mode: 'FCL', state: 'Valid', validFrom: at(-10), validUntil: at(90), createdAt: '2026-01-' + pad(10 + id), lines, ...x });
const q = (origin, destination, x) => ({ origin, destination, ...x }), same = (a, b) => C.sameTrip(a, b);
const door = q('Boilermech, Subang', 'PT EXAMPLE LESTARI, Kalimantan Timur', { pol: 'Port Klang', pod: 'Samarinda' }), jetty = q('Port Klang Private Jetty, Malaysia', 'Alpha Jetty / LESTARI Jetty to site'), site = q('Port Klang', 'PT Example Lestari site');
check('our yard, Port Klang and its jetty; the mill by its name, with or without its state', same(door, jetty) && same(door, site) && same(jetty, site));
check('the port on one paper, the site on the other', same(door, q('Port Klang', 'Samarinda')));
check('another place is another trip', !same(door, q('Port Klang', 'Surabaya, Indonesia')) && !same(q('Port Klang', 'Jakarta, Indonesia'), q('Port Klang', 'Surabaya, Indonesia')) && !same(q('Ningbo, China', 'Port Klang'), door));
check('the lorry to the port is not the trip', !same(door, q('Boilermech, Subang', 'Port Klang')));
check('plain words are no name: two sites in one country stay two', !same(q('Port Klang', 'Palm Oil Mill site, Indonesia'), q('Port Klang', 'Private jetty, Kalimantan, Indonesia')));
check('import: the other way round', same(q('Shanghai, China', 'Boilermech, Subang'), q('Port of Shanghai', 'Port Klang')) && !same(q('Shanghai, China', 'Boilermech, Subang'), q('Boilermech, Subang', 'Shanghai, China')));

const barge = r => [fee('Freight, all in', r, 'W/M', { sst: false })];
S.places = {}; S.loaded = true; S.filter = 'Valid'; S.view = 'projects';
S.list = [rec(1, 'Alpha Example', '', barge(1000), { ...jetty, mode: 'Conventional', project: 'PB0911', cargo: { cbm: 500, kg: 200000 } }), rec(2, 'Beta Example', '', barge(700), { ...site, mode: 'Conventional', project: 'PB0911', cargo: { cbm: 500 } }), rec(3, 'Gamma Example', '', barge(730), { ...door, mode: 'Conventional', project: 'PB0911', cargo: { cbm: 500, kg: 180000 } }),
  rec(4, 'Delta Example', 'Surabaya, Indonesia', barge(90), { project: 'PB0911', mode: 'Conventional', cargo: { cbm: 500 } }), rec(5, 'Alpha Example', 'TOWN Z', barge(90), { project: '', mode: 'Conventional' }), rec(6, 'Beta Example', 'TOWN Z', barge(80), { project: '', mode: 'Conventional' })];
let h = T.listPage(); const row = h.split(/(?=<div class="ql-tr[^"]*" data-go data-qproj)/).find(x => /PB0911/.test(x)); check('the list: two trips, not four', (row.match(/class="ql-rt|→/g) || []).length === 2 || (text(row).match(/→/g) || []).length === 2, text(row));
S.page = 'proj'; S.proj = 'PB0911'; const p1 = T.projectMap(S.list).get('PB0911'); h = T.projectPage(p1); check('the project: one heading for the three, each with its own words under it', (h.match(/class="ql-gh"/g) || []).length === 2 && /Boilermech, Subang → PT EXAMPLE LESTARI, Kalimantan Timur<\/button><\/h3><small>3 quotations/.test(h) && /Port Klang → PT Example Lestari site/.test(h) && /on <b>2<\/b> routes/.test(h), text(h).slice(0, 600));
check('the lowest of the three, by the CBM they share', T.lowestOf([S.list[0], S.list[1], S.list[2]]).x.id === 2);
const trip = T.tripOf(S.list[0]); check('each quotation knows its trip', trip === T.tripOf(S.list[2]) && trip.mixed && trip.rows.length === 3 && T.routeOf(trip.key) === trip && T.tripOf(S.list[4]) === T.routeOf(S.list[4]));

// Compare
const cmp = T.comparable(S.list); check('what can be compared: the trip of the project, and the route of those without a number', cmp.T.length === 1 && cmp.T[0].n === 3 && cmp.W.length === 1 && cmp.W[0].n === 2, [cmp.T.length, cmp.W.length]);
S.page = 'route'; S.route = trip.key; S.cmp = true; S.cxGroup = ''; h = T.comparePage(); check('three suppliers side by side, the lowest marked, the project to choose', /Compare PB0911/.test(h) && (h.match(/class="ql-tr[^"]*" data-go data-qopen/g) || []).length === 3 && /data-qcmp/.test(h) && /ql-tr low[^>]*data-qopen="2"/.test(h) && /without a project number/i.test(h), text(h).slice(0, 700));
S.route = ''; h = T.comparePage(); check('nothing chosen: said, no empty page', /Nothing to compare yet/.test(h)); S.page = 'list'; S.cmp = false; S.proj = '';

// the job
const LP = window.BMJobLorryPick, X = LP._test.S; X.data = { records: S.list, offers: [], sources: new Map(), at: Date.now() }; X.ctx = { origin: door.origin, destination: door.destination, project: 'PB0911' }; X.whole = new Set();
check('the three of the trip are offered together', LP.projectPick('PB0911').map(v => v.r.id).sort().join() === '1,2,3', LP.projectPick('PB0911').map(v => v.r.id));
const far = LP.wholeRows().filter(w => w.far).map(w => w.r.id); check('only the one for another place is "far"', far.join() === '4', far);
LP.take([1, 3], 'PB0911'); LP._test.tickWanted(); check('those ticked go into the job', [...X.whole].sort().join() === '1,3'); LP.take([2], 'PB0911'); LP._test.tickWanted(); check('… and take the place of the ones before', [...X.whole].join() === '2');
for (const f of ['request_view.js', 'lorry_view.js']) check(f + ': Compare, and no Lorry Quotes tab', />Compare<\/button>/.test(read(f)) && !/>Lorry Quotes<\/button>/.test(read(f)));
for (const f of ['quote_records.js', 'job_lorry_pick.js', 'quote_record_calc.js', 'request_view.js', 'lorry_view.js']) check(f + ': English only', !/[\u3400-\u9fff]/.test(read(f)));
console.log(`test_v1d42: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
