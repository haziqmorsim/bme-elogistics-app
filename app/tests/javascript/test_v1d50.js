// 1D50 · Start a job on the whole screen, the prices before the jobs there are; a tick of the manager or the COO shows beside the fee in the worksheet
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok) => { if (ok) passed++; else { failed++; console.log('FAIL', n); } }, read = f => fs.readFileSync(path.join(__dirname, '../../web', f), 'utf8');
const wb = read('quotation_workbench.js'), css = read('quotation_workbench.css'), ja = read('job_analysis.js');
check('the title and the tabs take one line', /#qtDialog \.qt-head\{display:contents\}/.test(css) && !/NEW JOB<\/span><h2 id="qtTitle"/.test(wb));
check('the window has the whole height, and the page goes back when it closes', /height:100%;max-height:none/.test(css) && /function qtFull\(on\)/.test(wb) && /function qtClose\(\)\{qtFull\(false\)/.test(wb));
check('only the prices come up, no job of the project (1D63, asked)', !/qtBDupe|Earlier jobs/.test(wb) && /el\.id='qtBQuotes'/.test(wb));
check('Analysis says who ticked, and whether the fee was changed since', /const ticksOf=r=>\['manager','coo'\]/.test(ja) && /changed:changedSince\(t,r\)/.test(ja) && /return \{open,close,ticksOf,/.test(ja));
// the mark itself, on a small page of its own
const fn = /function qxFeeTickMarks\(\)\{[\s\S]*?\n[\s\S]*?\n[\s\S]*?\n[^\n]*\}\}/.exec(wb)[0];
const row = id => { const kids = [], editor = { append: e => kids.push(e) }, box = { querySelector: s => s === '.fee-ok' ? kids[0] || null : editor }; return { dataset: { feeRow: id }, kids, querySelector: () => box }; };
const make = () => ({ className: '', title: '', textContent: '', attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, classList: { set: new Set(), toggle(c, on) { on ? this.set.add(c) : this.set.delete(c); } }, remove() { this.gone = true; } });
const R = ['a', 'b', 'c', 'd'].map(row), T = { a: [{ who: 'Manager', by: 'Mira', at: '30 Dec', changed: false }], b: [{ who: 'COO', by: '', at: '', changed: true }], c: [], d: [{ who: 'Manager', by: '', at: '', changed: true }, { who: 'COO', by: '', at: '', changed: false }] };
new Function('doc', 'JA', 'flatRows', 'document', fn + ';qxFeeTickMarks()')({}, { ticksOf: r => T[r.id] }, () => ['a', 'b', 'c', 'd'].map(id => ({ r: { id } })), { querySelectorAll: () => R, createElement: make });
check('one of the two ticked it: a tick', R[0].kids[0].textContent === '\u2713' && /Manager: checked, Mira, 30 Dec/.test(R[0].kids[0].title)); check('changed after the tick: no tick', R[1].kids[0].textContent === '!' && R[1].kids[0].classList.set.has('chg'));
check('nobody: nothing', !R[2].kids.length); check('one of two still stands', R[3].kids[0].textContent === '\u2713');
console.log(`V1D50 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
