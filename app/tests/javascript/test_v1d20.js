/* 1D20 · Quote Data with many quotations: the parts the three tabs share, the lists by route, by supplier and one after another,
   the rate card of the lorries, the fixed prices by service. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : JSON.stringify(i)).slice(0, 600)); } };
const store = {}, el = () => ({ className: '', dataset: {}, style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [], classList: { add() {}, remove() {}, toggle() {} } });
// a browser's history, enough of it: entries, Back, the state of the entry shown
const pops = [], H = { L: [null], i: 0, get state() { return this.L[this.i]; }, pushState(s) { this.L = [...this.L.slice(0, this.i + 1), s]; this.i++; }, replaceState(s) { this.L[this.i] = s; }, back() { if (!this.i) return; this.i--; pops.forEach(f => f({ state: this.state })); } };
const window = { addEventListener: (t, f) => { if (t === 'popstate') pops.push(f); }, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' }, history: H, location: { href: 'http://x/#lorry' }, scrollY: 0, scrollTo(x, y) { this.scrollY = y; }, innerWidth: 1280 };
const ctx = vm.createContext({ window, document: { createElement: el, body: { append() {}, appendChild() {} }, head: { append() {}, appendChild() {} }, getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { toggle() {} } } },
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } }, console, setTimeout, clearTimeout, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {}, CSS: { escape: s => s } });
for (const f of ['bm_lorry.js', 'quote_diff.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js', 'lorry_quotes.js', 'fixed_price_calc.js', 'fixed_prices.js']) { try { vm.runInContext(read(f), ctx, { filename: f }); } catch (e) { console.log('FAIL loads', f, e.message); F++; } Object.assign(ctx, { BMLorry: window.BMLorry, BMQuoteCalc: window.BMQuoteCalc }); if (ctx.BMFixedCalc) window.BMFixedCalc = ctx.BMFixedCalc; if (f === 'fixed_price_calc.js') { const m = {}; vm.runInNewContext(read(f), { self: m }); window.BMFixedCalc = m.BMFixedCalc; } }
const U = window.BMQuoteUI, J = JSON.stringify, pad = n => String(n).padStart(2, '0'), at = n => { const d = new Date(Date.now() + n * 864e5); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };

/* ── what the three tabs share ── */
const places = { Shanghai: ['China'], 'Boilermech, Subang': ['Malaysia', 'Selangor'], Penang: ['Malaysia', 'Penang'], 'Hat Yai': ['Thailand'], 'Port Klang': ['Malaysia', 'Selangor'], Osaka: ['Japan'] }, w = (a, b, s) => { const r = U.where(a, b, places, s); return [r.way, r.place, r.end].join(); };
check('which way a route goes and what it is for', w('Shanghai', 'Boilermech, Subang') === 'Import,China,o' && w('Boilermech, Subang', 'Hat Yai') === 'Export,Thailand,d' && w('Boilermech, Subang', 'Penang') === 'Domestic,Penang,d' && w('Penang', 'Port Klang') === 'Domestic,Penang,o' && w('Osaka', 'Shanghai') === 'Abroad,China,d', [w('Shanghai', 'Boilermech, Subang'), w('Boilermech, Subang', 'Hat Yai'), w('Boilermech, Subang', 'Penang'), w('Penang', 'Port Klang'), w('Osaka', 'Shanghai')]);
check('a place that is not known: what the quotation says', w('TOWN X', 'TOWN Y', 'Import').startsWith('Import') && w('TOWN X', 'TOWN Y') === ',,d', [w('TOWN X', 'TOWN Y', 'Import'), w('TOWN X', 'TOWN Y')]);
const rows = [['Export', 'Thailand'], ['Export', 'Japan'], ['Export', 'Thailand'], ['Domestic', 'Penang'], ['Domestic', 'Johor'], ['Domestic', 'Penang'], ['', '']].map(([way, place], i) => ({ way, place, i })), G = U.sections(rows, r => r);
check('a heading for a country or a state with several routes, the single ones together after them', J(G.rows.map(G.head)) === J(['Export to Thailand', 'Export to Thailand', 'Export to other countries', 'Domestic, Penang', 'Domestic, Penang', 'Domestic, other states', 'Other routes']) && G.many('Export to Thailand') === 2 && G.many('Domestic, other states') === 1, G.rows.map(G.head));
check('… under its own heading a place is not said twice', G.bare(rows[0], 'Hat Yai, Thailand') === 'Hat Yai' && G.bare(rows[1], 'Osaka, Japan') === 'Osaka, Japan');
const pg = U.pageOf([...Array(95).keys()], 9, 20); check('a page past the last one is the last one', pg.at === 4 && pg.from === 80 && pg.rows.length === 15, pg);
const pager = U.pager(132, 2, 20, 'data-x', 'route'); check('the pages: which ones, of how many, the one shown marked', /<b>41 to 60<\/b> of 132 routes/.test(pager) && /data-x="2" aria-current="page"/.test(pager) && U.pager(20, 0, 20, 'data-x', 'route') === '', pager);
check('words from a quotation are never HTML', !/<img/.test(U.views([['a', '<img>', 1]], 'a', 'data-v') + U.field('x', 'data-f', [['<img>', '<img>']], '') + U.route('<img>', 'B', 'd') + U.states([['a', '<img>', 1]], 'a', 'data-s')));
// the price chart is drawn as wide as its place
const ser = [{ name: 'Haulier A', col: '#111', cur: 100, pts: [{ d: 20000, until: 20200, v: 100, id: 'x', no: 'Q-1' }] }], ph = U.prices(ser, { today: 20100, rm: v => 'RM ' + v, day: n => 'day ' + n, open: 'data-o' }), svg = { viewBox: { baseVal: { width: 640 } }, outerHTML: '' };
U.plots({ querySelectorAll: () => [{ clientWidth: 470, dataset: { ph: ph.plot.match(/data-ph="(\d+)"/)[1] }, querySelector: () => svg }] });
check('the price chart is drawn again at the width of its place, so its words keep their size', /viewBox="0 0 640 250"/.test(ph.plot) && /^<svg viewBox="0 0 470 240" class="sm"/.test(svg.outerHTML), [ph.plot.slice(0, 90), svg.outerHTML.slice(0, 80)]);
// pages inside the page
let shown = [], hold = false, go = null; const N = U.pages('t', { show: s => shown.push(s.p + (s.k || '')), hold: g => { if (hold) go = g; return hold; } });
window.scrollY = 640; N.open({ p: 'route', k: 1 }); window.scrollY = 0; N.open({ p: 'rec', k: 7 });
check('a page opened is an entry of the browser', H.L.length === 3 && N.now().p === 'rec' && N.now().n === 2);
N.back(() => shown.push('none')); check('Back shows the page before', J(shown) === J(['route1']));
N.back(() => shown.push('none')); check('… and the list where it was scrolled to', J(shown) === J(['route1', 'list']) && window.scrollY === 640, [shown, window.scrollY]);
N.back(() => shown.push('none')); check('nothing before it: the list itself is shown', shown.at(-1) === 'none', shown);
N.open({ p: 'form' }); hold = true; H.back(); check('something typed: Back is held, the page stays', N.now().p === 'form' && shown.at(-1) === 'none' && !!go, [N.now(), shown]);
hold = false; go(); check('… "Leave" goes back after all', N.now().p === 'list' && shown.at(-1) === 'list', [N.now(), shown]);
const D = window.BMQuoteData;
check('the mobile number in a contact, not the office line', D.mobile('Ms Example, 012-345 6789') === '60123456789' && D.mobile('+60 12 3456789') === '60123456789' && D.mobile('03-1234 5678') === '', [D.mobile('Ms Example, 012-345 6789'), D.mobile('03-1234 5678')]);
const all = D.askAll([{ route: 'A → B', what: 'LCL', ref: 'Q-1', until: '2026-12-01', ended: true }, { route: 'A → C', until: '2027-01-15' }]);
check('one message for several routes', /these 2 routes/.test(all) && /1\. A → B, LCL \(your quotation Q-1 ended on 1 Dec 2026\)/.test(all) && /2\. A → C \(your quotation is valid until 15 Jan 2027\)/.test(all), all);

/* ── Quote records ── */
const T = window.BMQuoteRecords._test, fee = (type, rate, uom) => ({ type, rate, uom: uom || 'CONT' });
const rec = (id, sup, from, to, rate, x) => ({ id, recordNo: 'Q-' + id, supplier: sup, origin: from, destination: to, mode: 'FCL', state: 'Valid', validFrom: at(-10), validUntil: at(90), lines: [fee('Ocean freight 40HC', rate)], createdAt: '2026-01-' + pad(10 + (id % 18)), ...x });
T.S.places = places; T.S.loaded = true;
T.S.list = [rec(1, 'Alpha Example Sdn Bhd', 'Shanghai', 'Boilermech, Subang', 5000), rec(2, 'Beta Example', 'Shanghai', 'Boilermech, Subang', 4000), rec(3, 'BETA EXAMPLE SDN BHD', 'Shanghai', 'Boilermech, Subang', 4500), rec(4, 'Gamma Example', 'Shanghai', 'Boilermech, Subang', 3000, { state: 'Expired', validUntil: at(-20) }),
  rec(5, 'Alpha Example', 'Boilermech, Subang', 'Hat Yai', 900, { mode: 'LCL', lines: [fee('Freight', 90, 'CBM')], cargo: { cbm: 10 } }), rec(6, 'Alpha Example', 'Boilermech, Subang', 'Penang', 700, { mode: 'Land', lines: [fee('10T lorry', 700, 'TRIP')], validUntil: at(6) })];
const L = x => T.S.list.find(r => r.id === x), line = x => T.comparisons(T.routeOf(L(x))).find(g => g.rows.includes(L(x)));
const fg = T.figures(line(2)); check('a route today: its suppliers counted once, the lowest of them, the ended one left out', fg.sups === 2 && fg.low.y.id === 2 && fg.low.total === 4000, [fg.sups, fg.low && fg.low.total]);
const stand = x => T.standing(T.linesOf(x)[0], x.id), s3 = stand(L(3)), s1 = stand(L(1)), s2 = stand(L(2));   // 1D22: in one comparison (a route has one for each load)
check('where a quotation stands: among the other suppliers, a second one of its own is not one of them', s2.at === 1 && s2.of === 2 && s3.at === 1 && s3.of === 2 && s1.at === 2 && s1.of === 2 && s1.more === 1000 && stand(L(4)) === null, [s1, s2, s3]);
T.S.filter = 'Valid'; T.S.view = 'routes'; T.S.sorts = {};
let html = T.listPage(); const plain = html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
check('the list by route: every route once, with how many of each way of looking at it', (html.match(/<th scope="row">/g) || []).length === 3 && /Routes\s*<b>3<\/b>/.test(html) && /Suppliers\s*<b>2<\/b>/.test(html) && /All quotations\s*<b>5<\/b>/.test(html) && /Export <b>1<\/b>/.test(html), plain.slice(0, 400));
check('… what narrows it is worked out for each country and state', /<option value="China">China \(1\)<\/option>/.test(html) && /<option value="Penang">Penang \(1\)<\/option>/.test(html), (html.match(/data-qplacef[\s\S]{0,400}/) || [])[0]);
T.S.way = 'Import'; check('one way only', (T.listPage().match(/<th scope="row">/g) || []).length === 1); T.S.way = '';
T.S.view = 'suppliers'; html = T.listPage(); check('by supplier: one row a supplier, however its name is written; how often the lowest; whom to ask', (html.match(/class="ql-tr[^"]*" data-go data-qsup/g) || []).length === 2 && /<b class="t-ok">1<\/b> <small>of 1<\/small>/.test(html) && /data-qaskall=/.test(html), html.slice(html.indexOf('ql-sups'), html.indexOf('ql-sups') + 900));
T.S.view = 'all'; html = T.listPage(); check('one after another: each quotation with its route', (html.match(/class="ql-tr rec/g) || []).length === 5 && !/Gamma/.test(html));
T.S.filter = 'Expired'; check('the ended ones', (T.listPage().match(/class="ql-tr rec/g) || []).length === 1); T.S.filter = 'Valid';
html = T.routePage(T.routeOf(L(1))); check('a route on its own page: the suppliers from the lowest, the ended ones on request, then the details', /class="ql-list ql-rank/.test(html) && (html.match(/class="ql-tr[^"]*" data-go data-qopen/g) || []).length === 3 && /Show 1 that ended/.test(html) && /The fees side by side/.test(html) && /aria-label="Open another route"/.test(html), html.length);
const sup = [...T.S.list].map(x => x.supplier)[0], SM = T.supplierRows(T.S.list).find(s => /Alpha/.test(s.name)); html = T.supplierPage(SM); check('a supplier on its own page: its routes, a price for each load and where it stands', /<b>5,000<\/b><small><span class="nb">\+25%/.test(html) && /the only one/.test(html) && (html.match(/<th scope="row">/g) || []).length === 3 && (html.match(/class="ql-link" data-qopen/g) || []).length === 3, [sup, (html.match(/<b>5,000<\/b>.{0,80}/) || [])[0]]);
const order1 = T.refCargo(T.S.list.slice(0, 3)), order2 = T.refCargo(T.S.list.slice(0, 3).reverse()); check('a comparison counts for the same cargo whatever order the list is in', J(order1) === J(order2), [order1, order2]);
// hundreds of quotations
const sups = Array.from({ length: 30 }, (_, i) => `Supplier ${String.fromCharCode(65 + i % 26)}${i} Example`), towns = Array.from({ length: 60 }, (_, i) => `Town ${i + 1}`);
T.S.list = Array.from({ length: 900 }, (_, i) => rec(1000 + i, sups[(i * 7) % 30], 'Boilermech, Subang', towns[i % 60], 1000 + (i * 37) % 900, { validUntil: at(-60 + (i * 11) % 300), state: (i * 11) % 300 < 60 ? 'Expired' : 'Valid' })); T.S.view = 'routes'; T.S.at = 0;
const t0 = Date.now(); html = T.listPage(); const ms = Date.now() - t0;
check('900 quotations on 60 routes: twenty routes a page, drawn in a moment', (html.match(/<th scope="row">/g) || []).length === 20 && /1 to 20<\/b> of 60 routes/.test(html) && ms < 3000, [ms + ' ms', (html.match(/\d+ to \d+<\/b> of \d+ routes/) || [])[0]]);

/* ── Lorry Quotes ── */
const Q = window.BMLorryQuotes._test, S = Q.S, rate = (vehicle, to, r, x) => ({ id: vehicle + to + r, vehicle, from: 'Boilermech, Subang', to, rate: r, per: 'Trip', availability: 'Available', ...x });
const lq = (id, supplier, lines, x) => ({ id, supplier, ref: 'R-' + id, quoteDate: at(-20), validFrom: at(-20), validUntil: at(60), createdAt: at(-20), lines, ...x });
S.today = at(0); S.loaded = true; S.places = places; S.show = 'valid'; S.view = 'routes';
S.quotes = [lq('a', 'Haulier A Example Sdn Bhd', [rate('10T lorry', 'Penang', 1000), rate('3T lorry', 'Penang', 500), rate('10T lorry', 'Hat Yai', 3000)]), lq('b', 'Haulier B Example', [rate('10 ton lorry', 'Penang', 900, { availability: 'Not available' }), rate('10 ton lorry', 'Hat Yai', 2500)]),
  lq('c', 'Haulier C Example', [rate('10T lorry', 'Penang', 1100), rate('10T lorry', '', 800, { from: '' })], { history: [{ ref: 'OLD', validFrom: at(-200), validUntil: at(-21), replacedAt: at(-20), lines: [rate('10T lorry', 'Penang', 880)] }] }),
  lq('d', 'Haulier D Example', [rate('10T lorry', 'Penang', 700)], { validUntil: at(-5) }), lq('e', 'Haulier E Example', [rate('10T lorry', 'Penang', 600)], { validFrom: at(5) }), lq('f', 'Haulier F Example', [rate('10T lorry', 'Penang', 99000), rate('20T lorry', 'Penang', 1500, { per: 'Day' })])];
const cell = (v, to) => [...Q.cells(S.quotes).values()].find(g => g.label === v && new RegExp(to).test(g.rlabel) && g.per === 'Trip');
check('the lowest rate of a lorry can be used today: not ended, not later, not gone, not a typing slip', cell('10T lorry', 'Penang').low.rate === 1000 && cell('10T lorry', 'Hat Yai').low.rate === 2500, [cell('10T lorry', 'Penang').low, cell('10T lorry', 'Hat Yai').low].map(o => o && o.rate));
html = Q.listPage(); const heads = [...html.matchAll(/data-lq-vk="[^"]*" title[^>]*>([^<]+)</g)].map(m => m[1]);
check('the rate card: the lorries side by side, the smallest first; per day apart from per trip', J(heads) === J(['3T lorry', '10T lorry']) && /Per trip <b>3<\/b>/.test(html) && /Per day <b>1<\/b>/.test(html), [heads, (html.match(/data-lq-per="[^"]*"[^>]*>[^<]*<b>\d+/g) || [])]);
check('… the routes that were given no place come last', html.lastIndexOf('Any route') > html.lastIndexOf('Penang</span>'), [html.lastIndexOf('Any route'), html.lastIndexOf('Penang</span>')]);
S.vk = cell('10T lorry', 'Penang').vk; html = Q.listPage(); check('one lorry chosen: the three lowest of each route', /<th scope="col" class="n">Lowest<\/th><th scope="col" class="n">Second<\/th><th scope="col" class="n">Third<\/th>/.test(html) && />1,000<\/b>/.test(html) && />1,100<\/b>/.test(html)); S.vk = '';
S.q = 'R-c'; html = Q.listPage(); check('a supplier searched: its own rates, and by how much each is above the lowest', />1,100<\/b><small>Haulier C Example, \+10%/.test(html) && !/>1,000<\/b>/.test(html), html.slice(html.indexOf('<tbody'), html.indexOf('<tbody') + 900)); S.q = '';
const oc = Q.everyRate(S.quotes).find(o => o.q.id === 'c' && o.rate === 1100), oa = Q.everyRate(S.quotes).find(o => o.q.id === 'a' && o.rate === 1000);
check('where a rate stands', J(Q.standing(oa)) === J({ of: 2, at: 1, min: 1100 }) && Q.standing(oc).at === 2, [Q.standing(oa), Q.standing(oc)]);
const r = Q.routeOf(oa.rk); S.page = 'route'; S.rk = r.key; S.vkOn = oa.vk; S.per = 'Trip'; html = Q.routePage(r);
check('one lorry of a route: the suppliers from the lowest; the rate a renewal replaced stays on the price history, and says how it moved', html.indexOf('Haulier A Example') < html.lastIndexOf('Haulier C Example') && /class="dot was" data-qph="Haulier C Example · OLD\|RM 880\.00/.test(html) && /▲ 25% since/.test(html), (html.match(/since[^<]*/g) || []).slice(0, 4));
S.vkOn = ''; html = Q.routePage(r); check('every lorry of a route: the suppliers going down, the lorries side by side, the lowest marked', /Compare rates/.test(html) && (html.match(/<td class="low" data-l="10T lorry">/g) || []).length === 1 && /data-lq-sortv/.test(html));
S.page = ''; const sf = Q.supplierFigures(Q.supplierMap(S.quotes).get('HAULIERAEXAMPLE')); check('a supplier: its routes, its lorries, how often it is the lowest among several', sf.routes === 2 && sf.lorries === 2 && sf.of === 2 && sf.low === 1, sf);
check('new rates are asked for when they end within 14 days or ended in the last 90', Q.askable(S.quotes[3]) && !Q.askable(S.quotes[0]) && !Q.askable({ ...S.quotes[3], id: 'z', supplier: 'Haulier Z Example', validUntil: at(-120) }));
// Plan a trip and Insights, in the same look
Object.assign(S.plan, { from: 'Boilermech, Subang', to: 'Penang', t: '18', vk: '' }); html = Q.planHtml(); const trips = [...html.matchAll(/<span class="ql-n t"><b>([\d,.]+)<\/b>/g)].map(m => m[1]);
check('Plan a trip: what each supplier would charge, the cheapest first; the ones that cannot do it on request', J(trips.slice(0, 2)) === J(['2,000.00', '2,200.00']) && /2 × 10T lorry/.test(html) && /RM 1,000\.00 each, RM 111\.11\/t/.test(html) && /can carry 18 t of cargo from Boilermech, Subang to Penang/.test(html) && /Show \d+ that cannot be used for this trip/.test(html) && !/its rate ended/.test(html), [trips, html.slice(html.indexOf('ql-cap'), html.indexOf('ql-cap') + 400)]);
S.planOff = true; check('… they are listed after the others, with why', /its rate ended/.test(Q.planHtml()) && /its rate starts/.test(Q.planHtml())); S.planOff = false;
S.plan.t = ''; check('nothing chosen yet: what to do is said', /Choose a lorry, or type the cargo weight/.test(Q.planHtml()));
html = Q.insightsHtml(); check('Insights: a supplier opens its page, a lorry its route; colours only while there are enough of them', /<h2>Insights<\/h2>/.test(html) && /data-lq-sup="HAULIERAEXAMPLE"/.test(html) && /data-lq-route="BOILERMECHSUBANG → PENANG" data-vk="[^"]+" data-per="Trip"/.test(html) && /<span class="lq-sname"><i style="background:#/.test(html), html.slice(html.indexOf('lq-sname') - 20, html.indexOf('lq-sname') + 200));
const msg = Q.askAllText({ name: 'Haulier X Example' }, [lq('x', 'Haulier X Example', [rate('10T lorry', 'Penang', 100)], { validUntil: at(-3) }), lq('y', 'Haulier X Example', [rate('10 ton lorry', 'Penang', 120), rate('3T lorry', 'Penang', 60)], { validUntil: at(3) })]);
check('one message for all of a supplier’s quotations, the same lorry and route asked once', (msg.match(/^- /gm) || []).length === 2 && /R-x ended/.test(msg) && /R-y valid until/.test(msg), msg);
S.quotes = Array.from({ length: 200 }, (_, i) => lq('q' + i, 'Haulier ' + (i % 80) + ' Example', Array.from({ length: 10 }, (_, k) => rate(['1T van', '3T lorry', '5T lorry', '10T lorry', '20T lorry'][k % 5], towns[(i + k * 7) % 60], 500 + (i * 13 + k * 97) % 4000)))); S.at = 0;
const t1 = Date.now(); html = Q.listPage(); const ms1 = Date.now() - t1; check('2,000 rates of 80 hauliers: twenty routes a page, drawn in a moment', (html.match(/<th scope="row">/g) || []).length === 20 && ms1 < 3000, [ms1 + ' ms', (html.match(/<th scope="row">/g) || []).length]);
html = Q.insightsHtml(); check('… Insights of 80 hauliers: the ten that are the lowest most often, no colour twice', (html.match(/class="lq-sname nd"/g) || []).length === 10 && /Show all 80/.test(html) && !/lq-sname"><i/.test(html), (html.match(/lq-sname[^>]*>/g) || []).length);
const names = [...Array(12)].map((_, i) => 'Haulier ' + String.fromCharCode(65 + i)), all12 = Q.supColors(names, true), own = Q.chartColors(all12, ['Haulier A', 'Haulier K', 'Haulier L']);
check('a chart with three of twelve suppliers: three colours, the first one keeps its own', own.get('HAULIER A') === all12.get('HAULIER A') && new Set(['HAULIER A', 'HAULIER K', 'HAULIER L'].map(n => own.get(n))).size === 3 && all12.get('HAULIER K') === all12.get('HAULIER L'), [...own].slice(0, 12));
S.quotes = [];

/* ── Fixed Prices ── */
const X = window.BMFixedPage._test, fp = (id, kind, name, supplier, rate, x) => ({ id, kind, name, supplier, rate, unit: 'SHIPMENT', validUntil: '', note: '', expired: false, updatedAt: '2026-12-01', ...x });
X.S.list = [fp('1', 'Insurance', 'Marine insurance', 'Alpha Example Sdn Bhd', 300), fp('2', 'Insurance', 'MARINE INSURANCE', 'Beta Example', 200), fp('3', 'Insurance', 'Marine insurance', 'Gamma Example', 100, { expired: true, validUntil: at(-3) }), fp('4', 'Forwarder fee', 'Document fee', 'Alpha Example', 50, { validUntil: at(10) })]; X.S.loaded = true;
const im = X.itemOf(X.S.list[0]); check('the same service of several suppliers is one row: the lowest of today first, the ended one last', X.itemMap(X.S.list).size === 2 && im.low.id === '2' && J(im.prices.map(x => x.id)) === J(['2', '1', '3']), im.prices.map(x => x.id));
check('… and where a price stands', J(X.standing(X.S.list[0])) === J({ of: 2, at: 2, min: 200 }) && X.standing(X.S.list[2]) === null && X.standing(X.S.list[3]).of === 1);
check('its states', X.state(X.S.list[3]) === 'soon' && X.state(X.S.list[0]) === 'valid' && X.state(X.S.list[2]) === 'ended' && X.shown().length === 3 && X.shown({ show: 'ended' }).length === 1);
check('a supplier written two ways is one', X.supMap(X.S.list).size === 3 && X.supMap(X.S.list).get('ALPHAEXAMPLE').prices.length === 2);
X.S.list = Array.from({ length: 90 }, (_, i) => fp('p' + i, 'Forwarder fee', 'Fee ' + pad(i), 'Alpha Example', i)); X.S.view = 'services'; X.S.q = 'nothing'; X.reveal('p60'); check('a price opened from another page is found on its page of the list, the search off', X.S.at === 2 && X.S.q === '' && X.S.open.size > 0 && X.S.flash === 'p60', [X.S.at, X.S.q]);

/* ── how the pages are written ── */
for (const f of ['quote_data_ui.js', 'quote_data_ui.css', 'fixed_prices.js', 'fixed_prices.css', 'lorry_quotes.js', 'quote_records.js']) check(f + ': English only', !/[㐀-鿿]/.test(read(f)));
const css = read('quote_data_ui.css') + read('fixed_prices.css'); check('nothing is read sideways, nothing sticks, no glass, no shadow in plain black', !/overflow-x\s*:\s*(auto|scroll)|position\s*:\s*(sticky|fixed)|backdrop-filter|rgba\(\s*0\s*,\s*0\s*,\s*0/.test(css));
console.log(`test_v1d20: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
