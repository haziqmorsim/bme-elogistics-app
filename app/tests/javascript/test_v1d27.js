'use strict';
/* 1D27 · prices in another currency: without what 1 USD is in RM a quotation has no total and is never "the lowest"; a fee that names no
   currency is in RM; USD is not compared with RM; the SST of a job is the SST of Quote Data to the sen */
const fs = require('fs'), path = require('path'), vm = require('vm');
const web = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(web, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, x) => { if (ok) P++; else { F++; console.log('FAIL', n, x === undefined ? '' : JSON.stringify(x)); } };
const el = () => ({ style: {}, dataset: {}, appendChild() {}, setAttribute() {}, addEventListener() {}, querySelector: () => null });
global.window = global; global.document = { createElement: el, head: el(), addEventListener() {}, getElementById: () => null, querySelector: () => null, documentElement: el() };
for (const f of ['bm_lorry.js', 'fee_names.js', 'quote_aligner.js', 'quote_diff.js', 'quote_record_calc.js']) vm.runInThisContext(read(f), { filename: f });
const C = window.BMQuoteCalc, D = window.BMQuoteDiff, fee = (type, rate, uom, x) => ({ type, rate, uom, ...x });
let e = C.estimate({ lines: [fee('Ocean freight 40HC', 2150, 'CONT', { currency: 'USD' }), fee('B/L fee', 180, 'BL')] });
check('USD without its rate is said', e.noFx.join() === 'USD' && e.fees === 180, e);
e = C.estimate({ lines: [fee('Ocean freight 40HC', 2150, 'CONT', { currency: 'USD', fx: 4.4 }), fee('B/L fee', 180, 'BL')] });
check('with it: counted', !e.noFx.length && e.total === 9640, e);
check('only if incurred, an alternative: nothing is missing for the total', !C.noFx({ lines: [fee('Demurrage', 50, 'DAY', { currency: 'USD', cond: 'if' }), fee('Other box', 9, 'CONT', { currency: 'USD', alt: true })] }).length);
e = C.estimate({ quotedTotal: { total: 2400 }, lines: [fee('Ocean freight 40HC', 2000, 'CONT', { currency: 'USD', fx: 4.4 }), fee('B/L fee', 400, 'BL', { currency: 'USD', fx: 4.4 })] });
check('a paper all in USD: its printed total is USD too', e.check.ok && e.check.cur === 'USD' && e.check.theirs === 10560, e.check);
e = C.estimate({ quotedTotal: { total: 9999 }, lines: [fee('Ocean freight 40HC', 2000, 'CONT', { currency: 'USD', fx: 4.4 })] });
check('… a total that agrees with neither stays a difference', !e.check.ok && e.check.theirs === 9999, e.check);
let c = D.diff([fee('Ocean freight', 2000, 'CONT', { currency: 'USD' }), fee('B/L fee', 40, 'BL', { currency: 'USD' })], [fee('Ocean freight', 2100, 'CONT', { currency: 'USD' }), fee('B/L fee', 180, 'BL')]);
check('USD with USD is compared, USD with RM is not', c[0].dir === 'up' && c[0].newCur === 'USD' && c[1].dir === 'other' && c[1].diff === null && c[1].oldCur === 'USD' && !c[1].newCur, c);
check('… and says so', /USD 100\.00/.test(D.cell(c[0], 'MYR')) && /now in RM/.test(D.cell(c[1], 'MYR')), [D.cell(c[0], 'MYR'), D.cell(c[1], 'MYR')]);
check('RM with RM as before', JSON.stringify(Object.keys(D.diff([fee('THC', 1, 'CONT')], [fee('THC', 2, 'CONT')])[0]).filter(k => /Cur/.test(k))) === '[]');
const wb = read('quotation_workbench.js'), qr = read('quote_records.js'), lp = read('job_lorry_pick.js');
check('Map supplier quote: a fee that names no currency is in RM', /const cur=l\.currency\|\|'MYR';   \/\/ 1D27/.test(wb) && !/r\.currency\|\|'MYR'\)/.test(wb));
check('Quote Data never writes the currency of the paper on a fee', !/cur = x\.currency|esc\(x\.currency|l\.currency \|\| x\.currency/.test(qr));
check('the picker: no total without the rate, never Lowest', /if\(e\.noFx&&e\.noFx\.length\)\{e\.total=0;e\.sst=0\}/.test(lp) && /rate not typed in Quote Data/.test(lp));
// the SST of three fees of a third of a sen each: rounded once
const r6 = vm.runInThisContext('(' + /const r6=(x=>[^;]+);/.exec(lp)[1] + ')');
const three = [10.06, 10.06, 10.06], one = Math.round(three.reduce((t, x) => r6(t + x * 8 / 100), 0) * 100 + 1e-6) / 100;
check('the SST of a job is that of Quote Data', one === C.estimate({ sstPercent: 8, lines: three.map((x, i) => fee('Fee ' + i, x, 'SET', { sst: true })) }).sst && one === 2.41, one);
console.log(`test_v1d27: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
