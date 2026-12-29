/* 1D23 · the form of a quotation: a fee with a price for LCL, a 20ft, a 40ft and a 40HC is one line with a box for each load, as the paper
   prints it; in the record each price stays a fee of its own. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..', '..'), W = path.join(ROOT, 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), J = JSON.stringify;
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : J(i)).slice(0, 900)); } };
const store = {}, el = () => ({ className: '', dataset: {}, style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [], classList: { add() {}, remove() {}, toggle() {} } });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' }, history: { state: null, pushState() {}, replaceState() {}, back() {} }, location: { href: 'http://x/#lorry' }, scrollY: 0, scrollTo() {}, innerWidth: 1280 };
const ctx = vm.createContext({ window, document: { createElement: el, body: el(), head: el(), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { toggle() {} } } },
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } }, console, setTimeout, clearTimeout, MutationObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {}, CSS: { escape: s => s } });
for (const f of ['bm_smart_search.js', 'bm_lorry.js', 'fee_names.js', 'quote_aligner.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js']) { vm.runInContext(read(f), ctx, { filename: f }); Object.assign(ctx, window); }
const C = window.BMQuoteCalc, T = window.BMQuoteRecords._test, S = T.S;
const l = (section, type, rate, uom, x) => ({ ...T.blankLine(section), type, rate: String(rate), uom: uom || 'CONT', ...x }), alt = { alt: true };
const form = (lines, x) => (S.form = { supplier: 'Alpha Example', origin: 'Port Example', destination: 'Town B', mode: 'LCL', cargo: {}, quotedTotal: {}, sstPercent: '6', excludes: [], lines, ...x });

/* ── which fees stand together ── */
const at = (lines, mode = 'FCL') => C.together({ mode, lines }).map(t => t.at.map((i, j) => i + ':' + t.on[j].join('/')).join(' '));
const paper = () => [l('Charges', 'Ocean freight (LCL)', 92, 'CBM'), l('Charges', 'Ocean freight (20GP)', 1780, 'CONT', alt), l('Charges', 'Ocean freight (40GP)', 3180, 'CONT', alt), l('Charges', 'Ocean freight (40HC)', 3290, 'CONT', alt), l('Charges', 'THC (LCL)', 38, 'CBM'), l('Charges', "THC 20'", 545, 'CONT', alt), l('Charges', "THC 40'/40'HC", 815, 'CONT', alt), l('Charges', 'B/L fee', 180, 'BL')];
check('the four prices of the freight, the three of the THC; the B/L fee stays alone', J(at(paper(), 'LCL')) === J(['0:LCL 1:20FT 2:40FT 3:40HC', '4:LCL 5:20FT 6:40FT/40HC']), at(paper(), 'LCL'));
check('a rate per CBM beside container prices is the LCL one, without the word', J(at([l('', 'Ocean freight', 92, 'CBM'), l('', 'Ocean freight 20GP', 1780), l('', 'Ocean freight 40HC', 3290)], '')) === J(['0:LCL 1:20FT 2:40HC']));
check('names that are only the size, each under its heading', J(at([l('Freight', '20GP', 1), l('Freight', '40HC', 2), l('Haulage', '20GP', 3), l('Haulage', "40'", 4)])) === J(['0:20FT 1:40HC', '2:20FT 3:40HC']), at([l('Freight', '20GP', 1), l('Freight', '40HC', 2), l('Haulage', '20GP', 3), l('Haulage', "40'", 4)]));
check('the same fee twice for one size: the second stays on its own', J(at([l('', 'Freight 20GP', 1), l('', 'Freight 20GP', 2), l('', 'Freight 40HC', 3)])) === J(['0:20FT 2:40HC']));
check('a side loader instead of the normal truck is not the price of another size', J(at([l('', 'Haulage 40HC', 790), l('', 'Haulage 40HC side loader', 1100, 'CONT', alt), l('', 'Haulage 20GP', 590, 'CONT', alt)])) === J(['0:40HC 2:20FT']) && J([...C.extras({ mode: 'FCL', lines: [l('', 'Haulage 40HC', 790), l('', 'Haulage 40HC side loader', 1100, 'CONT', alt), l('', 'Haulage 20GP', 590, 'CONT', alt)] })]) === '[1]');
check('two fees named in Chinese are two fees', J(at([l('', '\u6d77\u8fd0\u8d39 20GP', 1), l('', '\u6e2f\u6742\u8d39 40HC', 2), l('', '\u6d77\u8fd0\u8d39 40HC', 3), l('', '\u6e2f\u6742\u8d39 20GP', 4)])) === J(['0:20FT 2:40HC', '1:40HC 3:20FT']));
check('lorries of several sizes, a percentage, one size only: as they are', !at([l('', '10T lorry', 900, 'TRIP'), l('', '40ft trailer', 1450, 'TRIP')], 'Land').length && !at([l('', 'BAF 20GP', 12, '%'), l('', 'BAF 40HC', 12, '%')]).length && !at([l('', 'Freight 40HC', 1), l('', 'THC 40HC', 2), l('', 'B/L fee', 3, 'BL')]).length);
check('set for one load, or for every load, by hand', J(at([l('', 'Freight', 1, 'CONT', { load: '20FT' }), l('', 'Freight', 2, 'CONT', { load: '40HC' }), l('', 'Freight 40GP', 3, 'CONT', { load: 'ALL' })])) === J(['0:20FT 1:40HC']));
check('the name without the load it is for', J(["O/F 40'HQ", 'Ocean freight 1 x 20\'GP', 'Freight per 40HC container', 'Haulage (2 x 40HC)', 'LCL ocean freight', '20GP', 'THC - 40HC', '\u6d77\u8fd0\u8d39 40HC', 'B/L fee'].map(t => C.feeName({ type: t }))) === J(['O/F', 'Ocean freight', 'Freight', 'Haulage', 'ocean freight', '20GP', 'THC', '\u6d77\u8fd0\u8d39', 'B/L fee']), ["O/F 40'HQ", 'Ocean freight 1 x 20\'GP', 'Freight per 40HC container', 'Haulage (2 x 40HC)'].map(t => C.feeName({ type: t })));

check('a fee waiting for its first price has the boxes; a price that says no load stays on its own line, where it is seen', J(at([l('', 'Freight', '', 'CONT', { many: true })])) === J(['0:']) && !at([l('', 'Freight', 900, 'CONT', { many: true })]).length && J(at([l('', 'Freight 20GP', 900, 'CONT', { many: true })])) === J(['0:20FT']));

/* ── the lines of the form ── */
const box = h => [...h.matchAll(/<div class="qr-box[^"]*"[^>]*>.*?<span>(.*?)<\/span><input ([^>]*)>/g)].map(m => m[1].replace(/<[^>]+>/g, '') + '=' + ((/ value="([^"]*)"/.exec(' ' + m[2]) || ['', ''])[1] || '(' + (/placeholder="([^"]*)"/.exec(m[2]) || ['', ''])[1] + ')'));
let h = T.feesHtml(form(paper()));
check('one line for the freight, a box for each load', (h.match(/data-fg="/g) || []).length === 2 && J(box(h)) === J(['LCL per CBM=92', '20ft=1780', '40ft=3180', '40HC=3290', 'LCL per CBM=38', '20ft=545', '40ft, 40HC=815']), box(h));
check('the fee that is for every load has its rate and unit as before', /value="B\/L fee"/.test(h) && (h.match(/data-lf="uom"/g) || []).length === 1);
check('nothing is opened or dimmed because a price is for another load', !/qr-fee-b">/.test(h) && !/qr-fee[^"]* alt"/.test(h), h.match(/qr-fee-b"[^>]*>/g));
h = T.feesHtml(form([l('', 'Freight 20GP', 1), l('', 'Freight 40GP', 2), l('', 'Freight 40HC', 3), l('', "THC 20'", 4), l('', "THC 40'", 5)], { mode: 'FCL' }));
check("a THC 40' is the 40HC's too when it has none of its own: said in its empty box", J(box(h).slice(3)) === J(['20ft=4', '40ft=5', '40HC=(as 40ft)']), box(h));
h = T.feesHtml(form([l('', "Freight 20'", 500, 'CONT', { currency: 'USD' }), l('', "Freight 40'HC", 900, 'CONT', { currency: 'USD' })], { mode: 'FCL' }));
check('prices in another currency: what one of it is in RM is typed once', J(box(h)) === J(['1 USD in RM=(e.g. 4.45)', '20ft USD=500', '40HC USD=900']) && (h.match(/data-gfx/g) || []).length === 1, box(h));
check('… and while it is not typed the check says what is not counted', /Not counted yet: the prices in USD\. Type the exchange rate: 1 USD in RM/.test(T.checkHtml(S.form)) && (S.form.lines.forEach(x => { x.fx = '4.4'; }), !/Not counted yet/.test(T.checkHtml(S.form)) && /20ft RM 2,332\.00, 40HC RM 4,197\.60|20ft RM 2,200\.00, 40HC RM 3,960\.00/.test(T.checkHtml(S.form))), T.checkHtml(S.form));
h = T.feesHtml(form([l('', 'Freight (LCL)', 92, 'W/M', { min: '150' }), l('', 'Freight (20GP)', 1780, 'CONT', { alt: true, doubt: ['1730'] }), l('', 'Freight (40HC)', '', 'CONT', { alt: true, doubt: [], unreadable: true })]));
check('a price hard to read keeps its mark in its box; what More says stands under the line', /Check, or 1730/.test(h) && /Type the price/.test(h) && /qr-fee-sum">LCL: min 150</.test(h), h.match(/qr-fee-sum[^<]*<|Check[^<]*</g));
check('a price for each load is offered for sea freight only', /value="\*"/.test(T.feesHtml(form([l('', 'Freight', 1)], { mode: 'FCL' }))) && !/value="\*"/.test(T.feesHtml(form([l('', 'Transport', 1, 'TRIP')], { mode: 'Land' }))) && !/value="\*"/.test(T.feesHtml(form([l('', 'Air freight', 1, 'KG')], { mode: 'Air' }))));

/* ── what is typed in the boxes ── */
const names = L => L.map(x => [x.type, x.rate, x.uom, !!x.alt].join(' '));
let L = [l('A', 'Freight (LCL)', 92, 'CBM'), l('A', 'Freight (20GP)', 1780, 'CONT', { ...alt, boxes: { '45HC': '4100', '40HC': '3290' } }), l('A', 'B/L fee', 180, 'BL')];
check('a price typed in an empty box is a fee of its own, beside the others, for the load that was not shipped', J(names(T.spread(L))) === J(['Freight (LCL) 92 CBM false', 'Freight (20GP) 1780 CONT true', 'Freight (40HC) 3290 CONT true', 'Freight (45HC) 4100 CONT true', 'B/L fee 180 BL false']) && L.length === 3, names(T.spread(L)));
check('the same lines when nothing was typed', T.spread(paper()).length === 8);
L = [{ ...l('', 'Haulage', '', 'CONT'), many: true, boxes: { LCL: '28', '20FT': '640' } }];
check('a new fee: only the loads that have a price', J(names(T.spread(L))) === J(['Haulage (LCL) 28 CBM false', 'Haulage (20ft) 640 CONT false']), names(T.spread(L)));
check('an LCL price typed beside W/M ones is per W/M too', T.spread([l('', 'Ocean freight', 92, 'W/M'), { ...l('', 'THC', '', 'CONT'), many: true, boxes: { LCL: '38' } }]).map(x => x.uom).join() === 'W/M,W/M' && /LCL <small>per W\/M<\/small>/.test(T.feesHtml(form([l('', 'Ocean freight', 92, 'W/M'), { ...l('', 'THC', '', 'CONT'), many: true }], { sizes: ['LCL', '20FT'] }))));
let r = T.recOfForm(form([...paper().slice(0, 3), l('Charges', 'Ocean freight (40HC)', '', 'CONT', alt), l('Charges', 'Seal', '', 'SET')]));
check('a box that was emptied is no price for that load; a fee without any price is asked for', J(r.lines.map(x => x.type)) === J(['Ocean freight (LCL)', 'Ocean freight (20GP)', 'Ocean freight (40GP)', 'Seal']), r.lines.map(x => x.type));
r = T.recOfForm(form([{ ...l('', 'Freight (20GP)', 1), many: true, split: 's1', open: true, _t: 'x', _b: 'y' }, l('', 'Freight (40HC)', 2)]));
check('what is only for the form is not in the record', r.lines.every(x => !['open', 'many', 'split', 'boxes', '_t', '_b'].some(k => k in x)), r.lines[0]);
const ren = (type, base, now, x) => T.renamed({ ...l('', type, 1), _t: type, _b: base, ...x }, now);
check('renamed: every price keeps its load', J([ren('Ocean freight (20GP)', 'Ocean freight', 'Sea freight'), ren("20'GP", '', 'Freight'), ren('Haulage 40ft trailer', 'Haulage trailer', 'Delivery'), ren('LCL', '', 'Freight'), ren('Ocean freight (LCL)', 'Ocean freight', ''), ren('Freight', 'Freight', 'Rate $& each')]) === J(["Sea freight (20GP)", "Freight (20'GP)", 'Delivery (40ft)', 'Freight (LCL)', 'LCL', 'Rate $& each']), [ren('Ocean freight (20GP)', 'Ocean freight', 'Sea freight'), ren("20'GP", '', 'Freight'), ren('Haulage 40ft trailer', 'Haulage trailer', 'Delivery'), ren('LCL', '', 'Freight'), ren('Ocean freight (LCL)', 'Ocean freight', '')]);

/* ── the browser says "changed" for a field that is taken away while the page is drawn: the old page is not read then ── */
{ const src = read('quote_records.js'); check('the form is not read while the page is drawn', /S\.drawing = true; try \{ drawPage\(\); \} finally \{ S\.drawing = false; \}/.test(src) && /if \(!f \|\| !S\.form \|\| S\.drawing\) return;/.test(src));
  check('every text of the form is English', !/[\u4e00-\u9fff]/.test(src)); }
console.log(`test_v1d23: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
