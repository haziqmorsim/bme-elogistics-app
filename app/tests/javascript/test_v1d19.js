/* 1D19 · Quote Data: a quotation that starts later is not valid now; a second file read into a form replaces the first; the
   message that asks for new rates; a haulier's table of trips read with its From and To; the Excel sheets. Synthetic only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : JSON.stringify(i)).slice(0, 500)); } };
const store = {}, el = () => ({ className: '', style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() { el.clicked = this; }, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [] });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' } };
const ctx = vm.createContext({ window, document: { createElement: el, body: { append() {}, appendChild() {} }, head: { append() {}, appendChild() {} }, getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { toggle() {} } } },
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, console, setTimeout, clearTimeout, URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} }, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {} });
for (const f of ['bm_lorry.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js', 'lorry_quotes.js']) { try { vm.runInContext(read(f), ctx, { filename: f }); } catch (e) { console.log('FAIL loads', f, e.message); F++; } }
Object.assign(ctx, { BMLorry: window.BMLorry, BMCur: window.BMCur, BMQuoteCalc: window.BMQuoteCalc });

const T = window.BMQuoteRecords._test, pad = n => String(n).padStart(2, '0'), at = n => { const d = new Date(Date.now() + n * 864e5); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const line = (type, rate, uom, x) => ({ type, rate, uom: uom || 'CONT', ...(x || {}) });
const rec = (id, x) => ({ id, recordNo: id, supplier: 'Alpha Example', origin: 'TOWN A', destination: 'TOWN B', mode: 'FCL', state: 'Valid', lines: [line('Ocean freight 40HC', 1000)], createdAt: '2026-01-01', ...x });

// a quotation that starts later
const now = rec('a', { validFrom: at(-10), validUntil: at(90) }), later = rec('b', { supplier: 'Beta Example', validFrom: at(20), validUntil: at(200), lines: [line('Ocean freight 40HC', 500)] });
check('one that starts later is not valid now', T.isFuture(later) && !T.isLive(later) && T.isLive(now) && T.stKey(later) === 'future' && /^Starts /.test(T.stWords(later)), T.stWords(later));
T.S.list = [now, later]; const lineOf = x => T.comparisons(T.routeOf(x))[0], fig = T.figures(lineOf(now));
check('… and is never the lowest', fig.low.total === 1000 && fig.low.y.id === 'a' && fig.sups === 1 && fig.next.id === 'b', fig);
check('one that begins today is valid', T.isLive(rec('c', { validFrom: at(0), validUntil: at(5) })));

// worth asking for new rates
const soon = rec('d', { validFrom: at(-20), validUntil: at(9) }), ended = rec('e', { supplier: 'Gamma Example', state: 'Expired', validUntil: at(-30) }), old = rec('f', { supplier: 'Delta Example', state: 'Expired', validUntil: at(-200) });
T.S.list = [soon, ended, old, now && rec('g', { supplier: 'Epsilon Example', validUntil: at(120) })];
check('asked for: ends within 30 days, or ended in the last 90', T.askable(soon) && T.askable(ended) && !T.askable(old) && !T.askable(T.S.list[3]));
T.S.list = [soon, rec('h', { validFrom: at(9), validUntil: at(300) })];
check('not when the supplier has a newer one for the route', !T.askable(soon));
T.S.list = [soon, rec('h', { validUntil: at(300), destination: 'TOWN C' })];
check('… another route does not count', T.askable(soon));
T.S.list = [soon, rec('h', { validUntil: at(300), supplier: 'ALPHA EXAMPLE SDN BHD' })];
check('… the same supplier written another way does', !T.askable(soon));

// one place written two ways (the same table is in tests/python/test_v1d19.py: the page and the server agree)
const pk = T.placeKey;
for (const [key, ...names] of [
  ['SHANGHAI', 'Shanghai', 'SHANGHAI', 'Shanghai, China', 'Shanghai, P.R. China', 'Port of Shanghai', 'Shanghai Port', 'Shanghai Sea Port', 'Shanghai (CNSHA)', ' shanghai ,  china '],
  ['PENANG', 'Penang', 'Penang, Malaysia', 'Port of Penang', 'PENANG PORT'],
  ['JOHORBAHRU', 'Johor Bahru', 'Johor Bahru, Johor', 'Johor Bahru, Johor, Malaysia'],
  ['PORTKLANG', 'Port Klang', 'PORT KLANG, MALAYSIA', 'Port Klang (West)'], ['KLANG', 'Klang'], ['JOHOR', 'Johor'], ['BUTTERWORTH', 'Butterworth, Penang'],
  ['SHANGHAIAIRPORT', 'Shanghai Airport'], ['CHINA', 'China'], ['PORT', 'Port'],
  ['BOILERMECHSUBANG', 'Boilermech, Subang', 'Subang', 'Subang Jaya, Selangor', 'Boilermech Sdn. Bhd., Subang', 'BOILER MECH SDN BHD', 'Boilermech Engineering, Lot 1, Jalan Subang 2, 40000 Subang Jaya'],
  ['PTBOILERMECHINDONESIA', 'PT Boilermech Indonesia'], ['BOILERMECHYARDKLANG', 'Boilermech Yard, Klang'], ['SUBANGAIRPORT', 'Subang Airport'], ['', '', ' , ']]) {
  const bad = names.filter(n => pk(n) !== key).map(n => [n, pk(n)]);
  check(`${key || 'nothing'}: ${names.length} way${names.length === 1 ? '' : 's'} of writing it`, !bad.length, bad);
}
const W1 = rec('w1', { origin: 'Shanghai', destination: 'Port Klang' }), W2 = rec('w2', { origin: 'SHANGHAI, CHINA', destination: 'Port Klang' }), W3 = rec('w3', { origin: 'Shanghai', destination: 'Port Klang', supplier: 'Zeta Example' }), W4 = rec('w4', { origin: 'SHANGHAI', destination: 'Penang' });
T.S.list = [W2, W1, W3, W4];
const G = T.byRoute([W2, W1, W3]);
check('their quotations are on one route, named as most of them write it', G.length === 1 && G[0].rows.length === 3 && G[0].origin === 'Shanghai' && T.byRoute([W4])[0].origin === 'Shanghai', G.map(g => [g.origin, g.rows.length]));
check('capitals only when every quotation writes capitals; then the fuller name', (T.S.list = [rec('a', { origin: 'SHANGHAI', destination: 'TOWN' }), rec('b', { origin: 'Shanghai, China', destination: 'TOWN' })], T.byRoute(T.S.list)[0].origin === 'Shanghai, China' && T.byRoute(T.S.list)[0].destination === 'TOWN'));
const P1 = rec('p1', { origin: 'Penang Port', destination: 'Penang' }), P2 = rec('p2', { origin: 'Penang', destination: 'Penang Port' });
T.S.list = [P1, P2];
check('from a port to its own town: both names stay as written, and there and back are two routes', T.byRoute([P1, P2]).length === 2 && T.byRoute([P1])[0].origin === 'Penang Port' && T.byRoute([P1])[0].destination === 'Penang' && T.routes().length === 2, T.byRoute([P1, P2]).map(g => [g.key, g.origin, g.destination]));

// a second file read into the same form
const got = (x, lines) => ({ supplier: '', lines: lines.map(l => ({ ...T.blankLine(''), ...l })), readBy: 'text', source: { sha: 's', name: 'f' }, fileName: 'f.pdf', cargo: {}, quotedTotal: {}, excludes: [], ...x });
const form = { supplier: '', quoteRef: '', quoteDate: '', validFrom: '', validUntil: '', origin: '', destination: '', payment: '', sstPercent: '', cargo: {}, quotedTotal: {}, lines: [T.blankLine('')] };
T.fill(form, got({ supplier: 'First Example', quoteRef: 'F-1', validUntil: '2027-01-31', origin: 'TOWN A', destination: 'TOWN B', cargo: { cbm: 6 }, quotedTotal: { total: 100 }, sstPercent: '6' }, [line('Freight', '100')]));
check('the first file fills the form', form.supplier === 'First Example' && form.cargo.cbm === 6 && form.sstPercent === '6' && form.lines.length === 1, form);
form.payment = '30 days'; form.quoteRef = 'TYPED';
T.fill(form, got({ supplier: 'Second Example', quoteRef: 'S-2', origin: 'TOWN C', destination: 'TOWN D', quotedTotal: { total: 200 } }, [line('Air freight', '200')]));
check('the second one takes the place of what the first gave', form.supplier === 'Second Example' && form.origin === 'TOWN C' && form.validUntil === '' && form.cargo.cbm === undefined && form.quotedTotal.total === 200 && form.sstPercent === '' && form.lines[0].type === 'Air freight', form);
check('… what was typed stays', form.payment === '30 days' && form.quoteRef === 'TYPED', [form.payment, form.quoteRef]);
T.fill(form, got({ supplier: 'Third Example' }, []));
check('… a file without a fee leaves none of the other file’s', form.lines.length === 1 && !form.lines[0].type && form.supplier === 'Third Example', form.lines);
const kept = { ...form, _read: null, supplier: '', origin: 'TOWN A', destination: 'TOWN B', lines: [T.blankLine('')] };
T.fill(kept, got({ origin: 'TOWN X', destination: 'TOWN Y' }, [line('Freight', '1')]));
check('a form opened on a route keeps it and says what the quotation says', kept.origin === 'TOWN A' && kept.readRoute && kept.readRoute.origin === 'TOWN X', kept.readRoute);
T.S.list = [W1, W3];
const named = { ...form, _read: null, supplier: '', origin: '', destination: '', lines: [T.blankLine('')] };
T.fill(named, got({ origin: 'SHANGHAI, CHINA', destination: 'Port Klang' }, [line('Freight', '1')]));
check('a scanned route that is kept here already takes its name, and the form says what the quotation says', named.origin === 'Shanghai' && named.readRoute && named.readRoute.origin === 'SHANGHAI, CHINA', [named.origin, named.readRoute]);
check('a fee’s second line in words', T.moreWords({ min: '150', cond: 'if', currency: 'USD', fx: '4.3', note: 'per trip' }) === 'min 150 · 1 USD = RM 4.3 · if incurred · per trip' && T.moreWords({ currency: 'MYR' }) === '');
check('what can be scanned', ['a.pdf', 'b.XLSX', 'c.msg', 'd.eml', 'e.jpeg'].every(name => T.okFile({ name })) && !T.okFile({ name: 'x.py' }) && T.okFile({ name: 'photo', type: 'image/png' }));

// the message
const D = window.BMQuoteData, msg = D.askText({ ref: 'Q-9', route: 'TOWN A → TOWN B', what: 'FCL', until: '2027-01-15', ended: false, lines: [{ name: 'Ocean freight 40HC', rate: 5010, per: 'container' }, { name: 'Documents (now 5 %)', rate: 0 }, { name: 'Freight', rate: 85, per: 'kg', cur: 'USD' }], cargo: '6 CBM' });
check('the message names the quotation, its fees and what they cost now', /Q-9 for TOWN A → TOWN B \(FCL\) is valid until 15 Jan 2027/.test(msg) && /- Ocean freight 40HC \(now RM 5,010\.00 per container\)/.test(msg) && /- Documents \(now 5 %\)\n/.test(msg) && /now USD 85\.00 per kg/.test(msg) && /Cargo: 6 CBM/.test(msg), msg);
check('… and says it has ended', /ended on 1 Dec 2026/.test(D.askText({ route: 'A → B', until: '2026-12-01', ended: true, lines: [] })));
check('a file name every system keeps', D.fileName('Quote records A/B: “C” 2026') === 'Quote records A B C 2026.xlsx', D.fileName('Quote records A/B: “C” 2026'));

// a haulier's table: each rate with its own trip
const cells = (y, ...c) => ({ y, cells: c.map(([t, x0, x1]) => ({ t, x0, x1 })) });
const table = window.BMLorryQuotes._test.tableRates([{ lines: [cells(1, ['Example Haulage', 50, 140]), cells(2, ['No', 50, 60], ['Pick up', 75, 107], ['Destination', 190, 239], ['Type of lorry', 320, 374], ['Rate per trip (RM)', 420, 495], ['Remarks', 510, 548]),
  cells(3, ['1', 50, 55], ['TOWN A', 75, 106], ['TOWN B', 190, 232], ['10 Ton lorry', 320, 368], ['530.00', 440, 467], ['toll excluded', 510, 560]),
  cells(4, ['2', 50, 55], ['TOWN C', 190, 239], ['20T 40ft', 320, 353], ['RM 2,450.00', 430, 475]), cells(5, ['TOTAL', 320, 350], ['2,980.00', 440, 475])] }]);
check('From, To, lorry, rate and remark of each row', table.length === 2 && table[0].from === 'TOWN A' && table[0].to === 'TOWN B' && table[0].vehicle === '10T lorry' && table[0].rate === '530' && table[0].note === 'toll excluded', table);
check('… a From left empty is the one above, a length stays with its lorry', table[1].from === 'TOWN A' && table[1].to === 'TOWN C' && /40ft/.test(table[1].vehicle) && table[1].rate === '2450', table[1]);
check('a table without a place is not taken', window.BMLorryQuotes._test.tableRates([{ lines: [cells(1, ['Description', 50, 100], ['Rate', 200, 230]), cells(2, ['10T lorry', 50, 100], ['500.00', 200, 230])] }]).length === 0);
const route = window.BMLorryQuotes._test.tableRates([{ lines: [cells(1, ['Route', 0, 9], ['Lorry', 10, 19], ['RM', 20, 29], ['Per', 30, 39]), cells(2, ['TOWN A - TOWN B', 0, 9], ['10T lorry', 10, 19], ['400', 20, 29], ['Day', 30, 39])] }]);
check('one column for the route', route.length === 1 && route[0].from === 'TOWN A' && route[0].to === 'TOWN B' && route[0].per === 'Day', route);

// the Excel sheets
T.S.list = [now, later]; const X = T.routeContext(T.routeOf(now), false), cmp = T.compareSheet(X, T.cxData({ rows: X.grp.rows }));
const tot = cmp.rows.find(r => (Array.isArray(r) ? r : r.c)[0] === 'Total incl. SST');
check('the comparison: a column a supplier, the total last, one that starts later never marked lowest', cmp.columns.length === 3 && tot.s === 'total' && tot.c.slice(1).every(c => !c.low), tot);
const [Q, Fe] = T.listSheets([now, later]);
check('every quotation and every fee, a value for each column', Q.rows.length === 2 && Q.rows.every(r => r.length === Q.columns.length) && Fe.rows.length === 2 && Fe.rows.every(r => r.length === Fe.columns.length) && Fe.rows[0].includes('Ocean freight 40HC'), [Q.columns.length, Q.rows[0].length, Fe.columns.length, Fe.rows[0].length]);
// Lorry Quotes with many hauliers
const LT = window.BMLorryQuotes._test, LS = LT.S;
check('Lorry Quotes: one place written two ways is one route; no place is any route; a port and its own town are two', LT.routeKey('Penang Port', 'Shanghai, China') === LT.routeKey('PENANG', 'Shanghai') && LT.routeKey('', '') === '* → *' && LT.routeKey('Penang', '') === 'PENANG → *' && LT.routeKey('Penang Port', 'Penang') === 'PENANG PORT → PENANG', LT.routeKey('Penang Port', 'Shanghai, China'));
LS.today = at(0); LS.show = 'valid'; LS.q = ''; LS.route = '';
LS.quotes = Array.from({ length: 24 }, (_, i) => ({ id: 'l' + i, supplier: 'Haulier ' + String.fromCharCode(65 + i % 12) + ' Example Sdn Bhd', ref: 'R' + i, validFrom: at(-30), validUntil: at(i < 3 ? -i - 1 : 10 + i * 5), lines: [{ id: 'x', vehicle: '10T lorry', from: i % 5 ? 'Shanghai' : 'Port of Shanghai', to: 'Port Klang', rate: 700 + i * 10, per: 'Trip', availability: 'Available' }] }));
let html = LT.listPage();   // 1D20: the list, by route
check('the list: one route by its usual name, with its suppliers of today and the lowest rate', (html.match(/<th scope="row">/g) || []).length === 1 && /class="h">Shanghai<|class="k">Shanghai</.test(html) && /12 suppliers/.test(html) && /<b>730<\/b>/.test(html), html.slice(html.indexOf('<tbody'), html.indexOf('<tbody') + 700));
const theRoute = [...LT.routeMap(LS.quotes).values()][0]; LS.page = 'route'; LS.rk = theRoute.key; LS.vkOn = '';
html = LT.routePage(theRoute);
check('its page: the validity of the eight that end next, and all when asked', (html.match(/class="lq-tlrow /g) || []).length === 8 && /The 8 that end next, of 21 quotations/.test(html) && /Show all 21/.test(html), (html.match(/class="lq-tlrow /g) || []).length);
LS.tlAll = true; check('… all of them when asked', (LT.routePage(theRoute).match(/class="lq-tlrow /g) || []).length === 21); LS.tlAll = false;
check('… every rate from the lowest, the ended ones left out until asked for', (html.match(/class="ql-tr[^"]*" data-go data-lq-open/g) || []).length === 21 && /Show 3 that ended/.test(html) && !/Sdn Bhd<\/button>/.test(html), (html.match(/class="ql-tr[^"]*" data-go data-lq-open/g) || []).length);
LS.page = '';
html = LT.insightsHtml();
check('Insights: a column a supplier, as many as fit, the others a page further', /<b>1 to 9<\/b> of 12 suppliers/.test(html) && (html.match(/<th scope="col" title=/g) || []).length === 9 && /data-lq-cols="-1" disabled/.test(html), (html.match(/to \d+<\/b> of \d+ suppliers/g) || []));
LS.quotes = []; LS.colAt = 0;
// more quotations than fit side by side
const dozen = Array.from({ length: 12 }, (_, i) => rec('d' + i, { recordNo: 'Q-' + i, supplier: 'Supplier ' + String.fromCharCode(65 + i) + ' Example', origin: 'Shanghai', destination: 'Port Klang', lines: [line('Ocean freight 40HC', String(5000 + (i * 7 % 12) * 10))] }));
T.S.list = dozen; T.S.ended = false; let rank = ''; const boardOf = list => { T.S.list = list; const X = T.routeContext(T.routeOf(list[0]), false); rank = T.rankHtml(X); return T.moreHtml(X); }; T.S.cxView = 'fees'; T.S.cxGroup = '';   // 1D22: the ranking, then the fees side by side T.S.cxHide = {}; T.S.cxPage = null;
const heads = h => (h.match(/class="qr-cx-c" style="background:([^"]+)"/g) || []);
let board = boardOf(dozen);
check('twelve quotations: eight side by side, the lowest first, the others a page further', /<b>1 to 8<\/b> of 12 quotations/.test(board) && heads(board).length === 8 && board.indexOf('Supplier A') < board.indexOf('Q-7') && /data-qcxpage="-1" disabled/.test(board), board.slice(0, 200));
check('… the ranking above names all twelve, the lowest first and marked', (rank.match(/class="ql-tr[^"]*" data-go data-qopen/g) || []).length === 12 && /class="ql-tr low" data-go data-qopen="d0"[\s\S]*?Supplier A Example/.test(rank) && (rank.match(/t-ok">lowest</g) || []).length === 1, rank.slice(0, 900));
check('each of the eight has its own colour', new Set(heads(board)).size === 8, heads(board));
T.S.cxPage.n = 1; board = boardOf(dozen);
check('the last page is full too; the lowest of all stays named in the ranking', /<b>5 to 12<\/b> of 12 quotations/.test(board) && heads(board).length === 8 && /class="ql-tr low" data-go data-qopen="d0"/.test(rank) && !/<em>lowest<\/em>/.test(board) && /data-qcxpage="1" disabled/.test(board));
check('three quotations need no pages', !/qr-cx-pager/.test(boardOf(dozen.slice(0, 3))));
let sent = null; ctx.fetch = async (u, o) => { sent = { u, b: JSON.parse(o.body) }; return { ok: true, blob: async () => ({}) }; };
(async () => {
  await D.excel('x', [Q]);
  check('columns that say nothing are left out of the file, the first three stay', sent.u === '/api/quote-data/export' && sent.b.sheets[0].columns.length < Q.columns.length && sent.b.sheets[0].rows.every(r => r.length === sent.b.sheets[0].columns.length) && sent.b.sheets[0].columns[0].t === 'QR no.', sent && sent.b.sheets[0].columns.map(c => c.t));
  ctx.fetch = async () => ({ ok: false, status: 422, json: async () => ({ error: 'Nothing to export' }) });
  let said = ''; try { await D.excel('x', [Q]); } catch (e) { said = e.message; } check('a refusal is said in its own words', said === 'Nothing to export', said);
  console.log(`test_v1d19: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
})();
