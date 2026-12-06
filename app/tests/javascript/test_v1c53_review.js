// 1C53: the review made hard to miss (bm_review.js) — the stamp next to a record's title and the solid list tag.
// Synthetic data only.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', String(info === undefined ? '' : info).slice(0, 300)); } };
function load(extra = {}) {
  const win = { BM_CURRENT_USER: null, ...extra };
  const ctx = { window: win, document: { head: { appendChild() {} }, getElementById: () => null, createElement: () => ({}), addEventListener() {} }, console };
  ctx.window.window = ctx.window;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../web/bm_review.js'), 'utf8'), ctx);
  return ctx.window.BMReview;
}
const R = load();
const coo = { reviews: [{ by: 'Example Reviewer', role: 'Manager', at: '2026-12-07T01:00:00+00:00' }, { by: 'Example COO', role: 'COO', at: '2026-12-08T01:00:00+00:00' }] };
const seal = R.seal(coo);
check('stamp: the COO is named first, with the date', /bmr-seal ok/.test(seal) && /COO reviewed/.test(seal) && /Example COO · 8 Dec 2026/.test(seal), seal);
check('stamp: the other reviewers below', /also reviewed by Example Reviewer/.test(seal), seal);
const other = R.seal({ reviews: [{ by: 'Example Reviewer', role: 'Manager', at: '2026-12-07T01:00:00+00:00' }] });
check('stamp: reviewed by someone else than the COO says so', /<b>Reviewed<\/b>/.test(other) && /Example Reviewer · Manager · 7 Dec 2026/.test(other), other);
check('stamp: nothing when it is not due and nobody reviewed it', R.seal({}) === '');
const wait = R.seal({}, { pending: true, waitText: 'With the manager' });
check('stamp: amber "waiting for review" when it is due', /bmr-seal wait/.test(wait) && /Waiting for review/.test(wait) && /With the manager/.test(wait), wait);
check('list tag: solid "COO reviewed · 8 Dec +1"', /COO reviewed · 8 Dec \+1/.test(R.badge(coo)), R.badge(coo));
check('list tag: another reviewer by name', /Reviewed · Example Reviewer · 7 Dec/.test(R.badge({ reviews: [{ by: 'Example Reviewer', role: 'Manager', at: '2026-12-07T01:00:00+00:00' }] })));
check('lead: the COO review, else the first', R.lead(coo).by === 'Example COO' && R.lead({ reviews: [{ by: 'A', at: '2026-01-01' }] }).by === 'A' && R.lead({}) === null);
const esc = R.seal({ reviews: [{ by: '<b>x</b>', role: 'COO', at: '2026-12-08' }] });
check('names are escaped', !/<b>x<\/b>/.test(esc) && /&lt;b&gt;x&lt;\/b&gt;/.test(esc), esc);
console.log(`test_v1c53_review: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
