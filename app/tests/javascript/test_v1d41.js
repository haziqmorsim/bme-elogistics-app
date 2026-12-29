/* 1D41 · Quote Data by project number, fees hidden for now, the document of a quotation, SST on a part of the price, more currencies, and the
   quotations of a project number in a job. Synthetic data only. */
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
const B = window.BMCur, near = (a, b) => Math.abs(a - b) < .006;

// the currencies: rupiah and dong are typed the way they are said
check('a dollar: what 1 of it is in RM', B.toFx('USD', '4.45') === 4.45 && B.words('USD', 4.45) === '1 USD = RM 4.45' && B.ask('USD') === '1 USD in RM');
check('rupiah: how many for RM 1', near(1 / B.toFx('IDR', '3,700'), 3700) && B.shown('IDR', B.toFx('IDR', '3700')) === '3700' && B.words('IDR', 1 / 3700) === 'RM 1 = 3,700 IDR' && B.ask('IDR') === 'IDR for RM 1');
check('typed the other way round it is understood', near(B.toFx('IDR', '0.00027') * 1e4, 2.7) && B.toFx('IDR', '') === null && B.toFx('USD', 'abc') === null);
check('the currency a price is written in', B.codeIn('Rp 40.000') === 'IDR' && B.codeIn('US$ 5') === 'USD' && B.codeIn('S$5') === 'SGD' && B.codeIn('RM 5') === 'MYR' && B.codeIn('carton') === '');
check('one that is not in the list stays chosen', /value="CHF" selected/.test(B.options('CHF')) && /IDR · Indonesian rupiah/.test(B.options()));

// SST on a part of the price
const lump = { sstPercent: 6, sstShare: 35 / 810, cargo: { cbm: 512.4 }, quotedTotal: { sst: 1076.04, total: 416120 }, lines: [fee('All in', 810, 'W/M', { sst: true })] }, e1 = C.estimate(lump);
check('6% on RM 35 of RM 810', near(e1.sst, 1076.04) && near(e1.total, 416120.04) && e1.sstPart === true && e1.sstPercent === 6 && e1.check.ok, e1);
check('without a part it is on all of it, as before', near(C.estimate({ ...lump, sstShare: null }).sst, 24902.64) && C.sstRate({ sstPercent: 6 }) === 6 && C.sstRate({ sstPercent: 6, sstShare: 3 }) === 6);

// fees hidden for now
S.places = {}; S.loaded = true; S.filter = 'Valid';
const A = rec(1, 'Alpha Example', 'TOWN B', [fee('Ocean freight 40HC', 2000), fee('B/L fee', 180, 'BL')], { project: 'PB0911', quotedTotal: { total: 2230 }, hiddenLines: [{ ...fee('Insurance', 50, 'SHPT'), at: 1 }], files: [{ sha: 'a'.repeat(64), name: 'alpha.pdf', at: at(-1) }] });
S.list = [A, rec(2, 'Beta Example', 'TOWN B', [fee('Ocean freight 40HC', 2100), fee('B/L fee', 100, 'BL')], { project: 'pb 0911' }), rec(3, 'Gamma Example', 'TOWN C', [fee('Ocean freight 40HC', 900)], { project: 'PB0911' }), rec(4, 'Delta Example', 'TOWN B', [fee('Ocean freight 40HC', 800)], { project: 'PB0912' }),
  rec(5, 'Alpha Example', 'TOWN D', [fee('Ocean freight 40HC', 700)], { project: '' }), rec(6, 'Omega Example', 'TOWN B', [fee('Ocean freight 40HC', 700)], { project: 'PB0911', state: 'Expired', validUntil: at(-20) })];
const e2 = C.estimate(A); check('a hidden fee is not counted; with it the sum is their total', near(e2.total, 2180) && e2.check.ok && near(e2.check.hidden, 50), e2);
check('without a hidden fee a wrong sum is still said', !C.estimate({ ...A, hiddenLines: null }).check.ok);
check('its place among all the fees', T.placeOf(A, A.lines[0]) === 0 && T.placeOf(A, A.lines[1]) === 2);
S.cur = A; S.hidOpen = true; let h = T.hiddenHtml(A); check('the hidden ones are listed, each to show again', /1 hidden fee/.test(text(h)) && /data-qshow="1"/.test(h) && /Insurance/.test(h)); S.hidOpen = false;
h = T.docHtml(A); check('View document opens the file in a new tab', /View document/.test(h) && h.includes('/api/quote-records/files/record/1/' + 'a'.repeat(64)) && /target="_blank"/.test(h), h);
check('one without a file: it can be added', /Add the document/.test(T.docHtml(S.list[1])) && /data-qdocadd/.test(T.docHtml(S.list[1]))); S.cur = null;

// the supplier's arithmetic is not taken over
const wrong = { ...A, hiddenLines: null, quotedTotal: { total: 9999 }, slips: [{ say: 'RM 2,000.00 x 1 container is RM 2,000.00. The quotation writes RM 9,819.00.', rate: 2000 }, { say: 'about a price that was changed', rate: 77 }] }, tw = T.total1(wrong);
check('a list shows what the prices come to, and the total of the paper beside it', tw.v === 2180 && tw.paper === 9999 && T.total1({ ...wrong, quotedTotal: { total: 2180 } }).paper === null, tw);
check('only mistakes about prices still in it are said', T.slipsOf(wrong).length === 1);
check('the job says it too', window.BMJobLorryPick.paperOf(wrong) === 9999 && window.BMJobLorryPick.paperOf(A) === 0, window.BMJobLorryPick.paperOf(wrong));

// by project number
S.view = 'projects'; h = T.listPage(); const rows = h.split(/(?=<div class="ql-tr[^"]*" data-go data-qproj)/).slice(1).map(text);
check('a row a project number, however it is typed; the ones without a number last', rows.length === 3 && rows.some(r => /^PB0911 3 quotations/.test(r)) && rows.some(r => /^PB0912 1 quotation/.test(r)) && /^No project number/.test(rows[2]), rows);
check('… with its routes and its suppliers', /TOWN B/.test(rows.find(r => /^PB0911/.test(r))) && /TOWN C/.test(rows.find(r => /^PB0911/.test(r))) && /Alpha Example, Beta Example, Gamma Example|Gamma Example/.test(rows.find(r => /^PB0911/.test(r))), rows);
check('the switch says Projects, not Routes', /Projects\s*<b>3<\/b>/.test(h) && !/data-qview="routes"/.test(h));
S.page = 'proj'; S.proj = 'PB0911'; const p1 = T.projectMap(S.list).get('PB0911'); h = T.projectPage(p1);
check('a project: from where to where, and each quotation under it', p1.rows.length === 4 && (h.match(/class="ql-gh"/g) || []).length === 2 && /Port Example → TOWN B/.test(h) && /Port Example → TOWN C/.test(h) && (h.match(/class="ql-tr rec/g) || []).length === 3, text(h).slice(0, 700));
check('the ended one waits behind a button', /1 that ended/.test(text(h)) || /ended/.test(text(h)), text(h).slice(0, 300));
check('the lowest of the same route and cargo', T.lowestOf([S.list[0], S.list[1]]).x.id === 1 && /Alpha Example<\/b> <em class="ql-lowest">Lowest/.test(h));
check('nor two containers with one', T.lowestOf([S.list[0], { ...S.list[1], cargo: { conts: 2 }, lines: S.list[1].lines.map(l => ({ ...l, qty: l.uom === 'CONT' ? 2 : null })) }]) === null);
check('different routes are not compared', T.lowestOf([S.list[0], S.list[2]]) === null);
S.proj = '-'; h = T.projectPage(T.projectMap(S.list).get('-')); check('an older one gets its number typed there', /data-qpjset="5"/.test(h) && /data-qpjsave="5"/.test(h)); S.page = 'list'; S.proj = '';
S.filter = 'Gone'; check('routes with none valid are still a list of routes', !/ql-projs/.test(T.listPage())); S.filter = 'Valid';

// the job
const LP = window.BMJobLorryPick, X = LP._test.S; X.data = { records: S.list, offers: [], sources: new Map(), at: Date.now() }; X.ctx = { origin: '', destination: '', project: 'pb0911' };
check('the quotations of a project number, valid ones first', LP.projectRecs('pb 0911').map(v => v.r.id).join() === '3,2,1,6' && LP.projectRecs('PB09').length === 0 && LP.projectRecs('').length === 0, LP.projectRecs('pb 0911').map(v => v.r.id));
check('two numbers in one field find both', LP.sameProject({ project: 'PB0911 & PB0912' }, 'pb0912') && LP.sameProject({ project: 'PB0911' }, 'PB0911, PB0920') && !LP.sameProject({ project: 'PB0911' }, 'PB091'));
X.whole = new Set(); check('typed in a job they are listed before the route is known', LP.wholeRows().length === 4 && /This project/.test(LP._test.wholeHtml()), LP.wholeRows().length);
X.ctx = { origin: 'Port Example', destination: 'TOWN B', project: 'PB0911' }; const W1 = LP._test.wholeHtml(); check('… and marked beside the others of the route; one for another place is never the lowest', LP.wholeRows().find(w => w.r.id === 3).far === true && /View document/.test(W1) && !/Gamma Example<em class="lqp-low/.test(W1));
X.data.records = [rec(7, 'Rupiah Example', 'TOWN B', [fee('Handling', 350, 'KG', { currency: 'IDR' })], { mode: 'Land', cargo: { kg: 352503 }, project: 'PB0911' })]; X.ctx = { origin: 'Port Example', destination: 'TOWN B', weight: '352503' }; X.fx = { IDR: String(1 / 3700) }; X.whole = new Set([7]); X.wholeBy = 'fee';
const c7 = [...LP._test.wholeChosen().cells.values()][0]; check('a small rupiah rate loses nothing in the job', near(c7.rate * c7.qty, Math.round(352503 * 350 / 3700 * 100) / 100) && /RM 1 = 3,700 IDR/.test(c7.quote.quoted), c7);

for (const f of ['bm_currency.js', 'quote_records.js', 'job_lorry_pick.js', 'quote_record_calc.js', 'quote_data_ui.css', 'quote_records.css']) check(f + ': English only', !/[\u3400-\u9fff]/.test(read(f)));
console.log(`test_v1d41: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
