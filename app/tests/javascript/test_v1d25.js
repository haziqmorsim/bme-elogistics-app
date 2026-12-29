/* 1D25 · a quantity on every fee; an edit asks "overwrite?" and why; the lorries the jobs use; jobs start from Quote Data. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..', '..'), W = path.join(ROOT, 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), J = JSON.stringify;
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : J(i)).slice(0, 900)); } };
const el = () => ({ className: '', dataset: {}, style: {}, setAttribute() {}, append() {}, appendChild() {}, remove() {}, click() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [], classList: { add() {}, remove() {}, toggle() {} } });
const window = { addEventListener() {}, matchMedia: () => ({ matches: true }), BM_CURRENT_USER: { role: 'admin' }, history: { state: null, pushState() {}, replaceState() {}, back() {} }, location: { href: 'http://x/#lorry' }, scrollY: 0, scrollTo() {}, innerWidth: 1280 };
const ctx = vm.createContext({ window, document: { createElement: el, body: el(), head: el(), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, documentElement: { dataset: {}, classList: { contains: () => false } } },
  localStorage: { getItem: () => null, setItem() {} }, console, setTimeout, clearTimeout, MutationObserver: class { observe() {} }, ResizeObserver: class { observe() {} }, Date, Intl, navigator: {}, fetch: null, innerWidth: 1280, addEventListener() {}, history: window.history, location: window.location, CSS: { escape: s => s }, URL, requestAnimationFrame: f => f() });
for (const f of ['bm_smart_search.js', 'bm_lorry.js', 'fee_names.js', 'quote_aligner.js', 'quote_diff.js', 'bm_currency.js', 'quote_record_calc.js', 'quote_data_tools.js', 'quote_data_ui.js', 'quote_records.js', 'lorry_quotes.js']) { try { vm.runInContext(read(f), ctx, { filename: f }); } catch (e) { console.log(f, e.message); F++; } ctx.BMCur = window.BMCur; }
const C = window.BMQuoteCalc, T = window.BMQuoteRecords._test, text = h => String(h).replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').replace(/ ([,.:])/g, '$1').trim();
const grab = (src, n) => { const i = src.indexOf('function ' + n + '('); let d = 0; for (let k = src.indexOf('{', src.indexOf(')', i)); k < src.length; k++) { if (src[k] === '{') d++; else if (src[k] === '}' && !--d) return src.slice(i, k + 1); } };

/* ── a quantity on every fee ── */
const rec = { id: 1, cargo: { cbm: 3.5, kg: 1200 }, lines: [{ type: 'Ocean freight', rate: 45, uom: 'CBM', qty: 6 }, { type: 'CFS', rate: 38, uom: 'W/M' }, { type: 'B/L fee', rate: 180, uom: 'BL' }] };
check('the quotation itself: the quantity typed, else the cargo', J(C.estimate(rec).sections[0].rows.map(r => r.qty)) === '[6,3.5,1]', C.estimate(rec).sections[0].rows.map(r => r.qty));
check('another job: its own CBM', C.estimate(rec, { cbm: 10, mine: 1 }).sections[0].rows[0].qty === 10 && C.estimate(rec, { cbm: 10 }).sections[0].rows[0].qty === 10);
check('no CBM in step 4: the quantity typed is the cargo', C.cargoOf({ lines: [{ type: 'Ocean freight', rate: 45, uom: 'CBM', qty: 6 }] }).cbm === 6 && C.cargoOf({ cargo: { kg: 900 }, lines: [{ type: 'Ocean freight', rate: 45, uom: 'CBM', qty: 6 }] }).cbm === null && C.cargoOf({ lines: [{ type: 'Air freight', rate: 9, uom: 'TON', qty: 2 }] }).kg === 2000);
const form = { supplier: 'Alpha Example', cargo: { cbm: '3.5' }, lines: [{ type: 'Ocean freight', rate: '45', uom: 'CBM', qty: '6' }, { type: 'CFS', rate: '38', uom: 'W/M', qty: '' }, { type: 'BAF', rate: '12', uom: '%', qty: '3' }] };
check('saved: per CBM too, a percentage has none', J(T.recOfForm(form).lines.map(l => l.qty)) === '[6,null,null]', T.recOfForm(form).lines.map(l => l.qty));
T.S.form = { ...form, lines: form.lines.map(l => ({ ...T.blankLine(''), ...l })) }; const fees = T.feesHtml(T.S.form), boxes = fees.match(/<input data-lf="qty"[^>]*>/g) || [];
check('a box for each, the cargo as its hint', boxes.length === 2 && /value="6"/.test(boxes[0]) && /value=""/.test(boxes[1]) && /placeholder="3\.5"/.test(boxes[1]), boxes);

/* ── an edit: what changes, and why ── */
const Q = read('quote_records.js'), LQs = read('lorry_quotes.js');
check('saving an edit asks first, with the reason sent', /if \(f\.id && !asNew && \(f\._was === undefined \|\| sigOf\(f\) !== f\._was\) && editAsk\(f\)\) return;/.test(Q) && /\{ \.\.\.payloadOf\(f\), reason: f\.reason \|\| '' \}/.test(Q) && /if\(E\.id&&!E\.sure\)/.test(LQs) && /json:\{quote:body,reason:E\.reason\|\|''\}/.test(LQs));
check('… and not without three letters', /data-rep="go" \$\{ok \? '' : 'disabled'\}>Overwrite/.test(Q) && /data-lq-rep="go" \$\{ok\?'':'disabled'\}>Overwrite it/.test(LQs));
const E = vm.runInContext('(()=>{const D=window.BMQuoteDiff,dlabel=v=>v||"",lqRoute=l=>[l.from,l.to].filter(Boolean).join(" → ");' + grab(LQs, 'lqEdits') + ';return lqEdits})()', ctx);
const was = { supplier: 'Haulier One', ref: 'A1', validUntil: '2027-03-31', terms: { toll: 'Not stated', waitFree: null }, lines: [{ id: 'l1', vehicle: '10T lorry', from: 'Penang', to: 'Johor Bahru', rate: 1500, per: 'Trip', units: 5, availability: 'Available' }] };
const same = { ...was, terms: { toll: 'Not stated', waitFree: '' }, lines: [{ ...was.lines[0], rate: '1,500.00', units: '5', availNote: '', note: '' }, { id: '', vehicle: '', from: '', to: '', rate: '', per: 'Trip', units: '' }] };
check('nothing changed: no question', E(was, same).any === false, E(was, same));
const e2 = E(was, { ...same, ref: 'A2', lines: [{ ...same.lines[0], rate: '1650', units: '4' }, { id: '', vehicle: '20T', rate: '2500', per: 'Trip', from: 'Penang', to: 'Johor Bahru' }] });
check('the rate, the lorries, the reference, a new lorry', e2.ch.map(c => c.dir).sort().join() === 'new,up' && J(e2.F) === J([['Their reference', 'A1', 'A2'], ['10T lorry, Penang → Johor Bahru: lorries', '5', '4']]), e2);

/* ── the lorries the jobs use ── */
const LT = window.BMLorryQuotes._test, S = LT.S;
const uses = vm.runInContext('(S=>{const UI=window.BMQuoteUI,esc=v=>String(v==null?"":v),dlabel=v=>v;' + LQs.slice(LQs.indexOf('const useOf=('), LQs.indexOf('function routePage(r){')) + ';return {unitsHtml,leftOf}})', ctx)({ used: { q1: { l1: { used: 2, planned: 1, jobs: [{ job: 'j1', no: 'J2612-05', project: 'ZZ-25', n: 2, state: 'used', end: '' }] }, l3: { used: 7, planned: 0, jobs: [] } } } });
check('5 lorries, 2 used, 3 left, and the job', text(uses.unitsHtml({ id: 'q1' }, { id: 'l1', units: 5 }, true)) === '5 lorries, 2 used, 3 left, 1 in jobs not approved yet J2612-05 (2)', text(uses.unitsHtml({ id: 'q1' }, { id: 'l1', units: 5 }, true)));
check('none left, more than they have, no number said, no job', /none left/.test(uses.unitsHtml({ id: 'q1' }, { id: 'l1', units: 2 })) && /2 more than they have/.test(uses.unitsHtml({ id: 'q1' }, { id: 'l3', units: 5 })) && /^2 used by jobs/.test(uses.unitsHtml({ id: 'q1' }, { id: 'l1', units: null })) && uses.unitsHtml({ id: 'q1' }, { id: 'l9', units: null }) === '' && uses.leftOf({ id: 'q1' }, { id: 'l9', units: null }) === null && uses.leftOf({ id: 'q1' }, { id: 'l3', units: 5 }) === 0);
check('read with the quotations', /S\.used=d\.used\|\|\{\}/.test(LQs) && 'S' in LT && !!S);

/* ── jobs take their prices from Quote Data ── */
const wb = read('quotation_workbench.js'), left = /const qaLorryLeft=.*\n/.exec(wb)[0], entries = vm.runInNewContext(left + grab(wb, 'qaLorryEntries') + ';qaLorryEntries');
const list = entries([{ id: 'q1', supplier: 'Haulier One', state: 'valid', replacedAt: '2026-12-20', lines: [{ id: 'l1', vehicle: '10T lorry', rate: 1500, from: 'Penang', to: 'Johor Bahru', units: 5 }] }, { id: 'q2', supplier: 'Haulier Two', state: 'expired', lines: [{ id: 'x', vehicle: '10T', rate: 1 }] }], { q1: { l1: { used: 2 } } });
check('a quotation that was renewed is offered again, one that ended is not', list.length === 1 && list[0].supplier === 'Haulier One' && list[0].lines[0].use.used === 2, list);
const of = (qty, uom, trips) => vm.runInNewContext(grab(wb, 'qaLorriesOf') + ';qaLorriesOf', { doc: { meta: { trips } } })({ qty, uom });
check('how many lorries a QTY is', of('6', 'TRIP', '3') === 2 && of('3', 'TRIP', '3') === 1 && of('5', 'TRIP', '3') === 1 && of('2', 'TRIP', '') === 2 && of('', 'TRIP', '3') === 1);
check('one lorry to begin with, not every lorry the haulier has', /const lorries=1,qty=uom==='TRIP'&&trips\?trips:null/.test(wb));
check('Quote Data is the first tab', wb.indexOf('data-qa-src="record" aria-selected="true"') > 0 && wb.indexOf('data-qa-src="record" aria-selected') < wb.indexOf('data-qa-src="paste" aria-selected') && /\[data-qa-src="record"\]'\)\.click\(\);prepareDialog/.test(wb));
const lp = read('job_lorry_pick.js'), leftOf = vm.runInNewContext(/const leftOf=.*\n/.exec(lp)[0].replace('const leftOf=', 'x=') + ';x');
check('Start a job says how many are left', leftOf({ units: 5 }, { used: 2 }) === 3 && leftOf({ units: 5 }) === 5 && leftOf({ units: null }, { used: 2 }) === null && /leftTag\(o,c\.t\.n\)/.test(lp));
console.log(`test_v1d25: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
