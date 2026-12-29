/* 1D28 · the form of a lorry quotation: From and To once, on top; the lines under them are only lorries. A quotation with more
   routes has a block for each, and what is saved is as before: every line with its own from and to. Synthetic only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : JSON.stringify(i)).slice(0, 500)); } };
const store = {}, el = () => ({ className: '', style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() { el.clicked = this; }, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [] });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' } };
const ctx = vm.createContext({ window, document: { createElement: el, body: { append() {}, appendChild() {} }, head: { append() {}, appendChild() {} }, getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { toggle() {} } } },
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, console, setTimeout, clearTimeout, URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} }, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {} });
for (const f of ['bm_lorry.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js', 'lorry_quotes.js']) { try { vm.runInContext(read(f), ctx, { filename: f }); } catch (e) { console.log('FAIL loads', f, e.message); F++; } }
Object.assign(ctx, { BMLorry: window.BMLorry, BMCur: window.BMCur, BMQuoteCalc: window.BMQuoteCalc });
const T = window.BMLorryQuotes._test, ln = (vehicle, from, to, rate, x) => ({ id: vehicle + to, vehicle, from, to, rate: String(rate), per: 'Trip', units: '', availability: 'Available', availNote: '', note: '', ...x });
const shape = D => D.routes.map(r => T.routeWords(r) + ': ' + D.lines.filter(l => l.g === r.k).map(l => l.vehicle || '-').join(' ')).join(' | ');
let D = T.arrange({ lines: [ln('10T', 'TOWN A', 'TOWN B', 100), ln('10T', 'TOWN A', 'TOWN C', 200), ln('20T', 'TOWN A', 'TOWN B', 150), ln('5T', '', '', 50)] });
check('the lines stand under their routes', shape(D) === 'TOWN A → TOWN B: 10T 20T | TOWN A → TOWN C: 10T | any route: 5T', shape(D));
check('nothing of a line is changed by it', D.lines.map(l => [l.vehicle, l.from, l.to, l.rate].join()).join(' ') === '10T,TOWN A,TOWN B,100 20T,TOWN A,TOWN B,150 10T,TOWN A,TOWN C,200 5T,,,50', D.lines);
D.routes[0].to = 'TOWN Z'; T.arrange(D);
check('To changed on top: every lorry of that route, no other', D.lines.map(l => l.to).join() === 'TOWN Z,TOWN Z,TOWN C,', D.lines.map(l => l.to));
D = T.arrange({ lines: [ln('', '', '', ''), ln('', '', '', '')] }); D.routes[0].from = 'TOWN A'; T.arrange(D);
check('an empty line takes no route: it is not saved as a line without a lorry', D.routes.length === 1 && D.lines.every(l => !l.from && !l.to), D);
D.lines = []; T.arrange(D);
check('a route always has a line to type in', D.lines.length === 1);
const form = () => ({ d: T.arrange({ supplier: '', terms: { toll: 'Not stated' }, lines: [ln('', '', '', '')] }) }), read1 = lines => ({ got: { supplier: '', terms: { toll: 'Not stated' }, lines }, ai: false });
let E = form(); T.fillEd(E, 'a.xlsx', read1([ln('10T', 'TOWN A', 'TOWN B', 1), ln('10T', 'TOWN A', 'TOWN C', 2)]));
check('a file with two routes: a block for each, no empty one', shape(E.d) === 'TOWN A → TOWN B: 10T | TOWN A → TOWN C: 10T', shape(E.d));
T.fillEd(E, 'b.xlsx', read1([ln('20T', 'TOWN D', 'TOWN E', 3)]));
check('… a second file takes the place of the first', shape(E.d) === 'TOWN D → TOWN E: 20T -', shape(E.d));
E = form(); E.d.routes[0].from = 'TOWN A'; E.d.routes[0].to = 'TOWN B'; T.fillEd(E, 'c.xlsx', read1([ln('10T', '', '', 1)]));
check('the route typed on top is the route of a file that names none', shape(E.d) === 'TOWN A → TOWN B: 10T -' && E.d.lines[0].to === 'TOWN B', shape(E.d));
const js = read('lorry_quotes.js'), row = js.slice(js.indexOf('function routeHtml'), js.indexOf('function editorHtml'));
check('a line: lorry, rate, per, lorries, availability, its note, note, and nothing hidden', (row.match(/data-f="(\w+)"/g) || []).join() === 'data-f="vehicle",data-f="rate",data-f="per",data-f="units",data-f="availability",data-f="availNote",data-f="note"' && !row.includes('data-lq-more'), row.match(/data-f="(\w+)"/g));
check('the form sends no routes, only the lines', js.includes('const body={...d,routes:undefined,lines:'));
console.log(P + ' passed, ' + F + ' failed'); process.exit(F ? 1 : 0);
