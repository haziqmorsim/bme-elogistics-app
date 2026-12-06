// 1C52: the shared Review helper (bm_review.js) — who reviewed a record, the green tag, the line under a title, the
// button only for an account with the Review right that has not reviewed it; one review is enough, another reviewer
// may add his own — and the dates a scanned supplier quotation gives a quote record (quote_records.js).
// Synthetic data only.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', String(info === undefined ? '' : info).slice(0, 300)); } };

function load(file, extra = {}) {
  const head = { appendChild() {} };
  const win = { BM_CURRENT_USER: null, ...extra };
  const ctx = { window: win, document: { head, getElementById: () => null, createElement: () => ({}), addEventListener() {} }, console };
  ctx.window.window = ctx.window;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../web', file), 'utf8'), ctx);
  return ctx.window;
}

// ── who reviewed ───────────────────────────────────────────────────────────────────────────
let w = load('bm_review.js');
const R = w.BMReview;
const rec = { reviews: [{ by: 'Example Reviewer', role: 'User', userId: 22, at: '2026-12-07T01:00:00+00:00' }],
  cooReview: { by: 'Example COO', at: '2026-12-06T01:00:00+00:00', note: 'ok' } };
check('older COO reviews and new reviews, oldest first', R.list(rec).map(r => r.by).join() === 'Example COO,Example Reviewer', JSON.stringify(R.list(rec)));
check('the text names who, as what and when', R.text(rec) === 'Reviewed by Example COO (COO) · 6 Dec 2026, Example Reviewer (User) · 7 Dec 2026', R.text(rec));
// 1C53: the tag names the COO first ("COO reviewed · 6 Dec +1"); when it is due and nobody reviewed it: "Waiting for review"
check('the green tag: the COO first + how many more', /COO reviewed · 6 Dec \+1/.test(R.badge(rec)), R.badge(rec));
check('no tag when nobody reviewed it', R.badge({}) === '' && /Waiting for review/.test(R.badge({}, { pending: true })));

// ── the Review right ───────────────────────────────────────────────────────────────────────────
check('administrator: always', R.can({ role: 'admin' }));
check('COO: unless taken away', R.can({ role: 'coo', permissions: {} }) && !R.can({ role: 'coo', permissions: { review: 'none' } }));
check('user / manager: only when given', !R.can({ role: 'user', permissions: {} }) && R.can({ role: 'manager', permissions: { review: 'edit' } }));
check('mine: by account id or name', R.mine(rec, { id: 22 }) && R.mine(rec, { displayName: 'Example COO' }) && !R.mine(rec, { id: 23, displayName: 'Someone' }));

// ── the button: for a reviewer who has not reviewed it; "Add my review" once someone else did ────────
w = load('bm_review.js', { BM_CURRENT_USER: { id: 31, role: 'user', displayName: 'Example Other', permissions: { review: 'edit' } } });
const block = w.BMReview.block(rec, { id: 'r1' });
check('another reviewer may add his own review', /data-bm-review="r1"/.test(block) && /✓ Add my review/.test(block) && /2 reviews/.test(block), block);
const fresh = w.BMReview.block({}, { id: 'r2', empty: 'Not reviewed yet.' });
check('nobody reviewed it yet: Mark as reviewed', /✓ Mark as reviewed/.test(fresh) && /Not reviewed yet\./.test(fresh), fresh);
check('the line under a title shows the reviewers and the button', /bmr-strip/.test(w.BMReview.strip(rec, { id: 'r1' })) && /Example COO \(COO\)/.test(w.BMReview.strip(rec, { id: 'r1' })));
check('a cancelled record has no button', !/data-bm-review/.test(w.BMReview.block({}, { id: 'x', allowed: false })));
w = load('bm_review.js', { BM_CURRENT_USER: { id: 32, role: 'user', displayName: 'Example Plain', permissions: {} } });
check('without the right: the reviews, no button', !/data-bm-review/.test(w.BMReview.block(rec, { id: 'r1' })) && /Example Reviewer/.test(w.BMReview.block(rec, { id: 'r1' })));
check('without the right and nobody reviewed: no line at all', w.BMReview.strip({}, { id: 'r3' }) === '');
w = load('bm_review.js', { BM_CURRENT_USER: { id: 22, role: 'user', displayName: 'Example Reviewer', permissions: { review: 'edit' } } });
check('a reviewer who already reviewed it gets no button', !/data-bm-review/.test(w.BMReview.block(rec, { id: 'r1' })));

// ── dates read from a scanned supplier quotation ───────────────────────────────────────────────────
const D = load('quote_records.js').BMQuoteRecordDates;
const iso = s => D.isoDate(s);
check('ISO dates', iso('Date: 2026-12-31') === '2026-12-31');
check('day first, as in Malaysia', iso('31/12/2026') === '2026-12-31' && iso('5.1.27') === '2027-01-05' && iso('07/03/2026') === '2026-03-07');
check('month names', iso('31 Dec 2026') === '2026-12-31' && iso('1st January, 2027') === '2027-01-01' && iso('Dec 31, 2026') === '2026-12-31');
check('impossible dates are not guessed', iso('31/02/2026') === '' && iso('no date here') === '');
check('validity: a date', D.validTo('Valid until 31/03/2027', '') === '2027-03-31');
check('validity: days / weeks from the quotation date', D.validTo('Validity: 30 days', '2026-12-01') === '2026-12-31' && D.validTo('valid 2 weeks', '2026-12-20') === '2027-01-03');
check('validity: months end at the month end', D.validTo('valid for 1 month', '2026-01-31') === '2026-02-28' && D.validTo('3 months', '2026-11-30') === '2027-02-28');
check('validity: days without a quotation date are not guessed', D.validTo('30 days', '') === '');

console.log(`test_v1c52_review: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
