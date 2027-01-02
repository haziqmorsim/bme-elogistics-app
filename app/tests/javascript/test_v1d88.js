/* 1D88 · no page for deliveries any more: the menu, the strip of a work order and the words "signed", "unsigned", "to sign", "to issue" in the search (the list and Ctrl K read them the same way);
   AI Verification: the sums stand over the fees and add up, amber is what is to be done, nothing beside it says something else. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 600)); } };
const c = { self: {}, console }; c.globalThis = c; c.window = c; vm.runInNewContext(read('bm_smart_search.js'), c);
const S = c.BMSmartSearch || c.self.BMSmartSearch || (typeof module !== 'undefined' && require(path.join(W, 'bm_smart_search.js')));
const T = S.WO_WORDS, stages = Object.keys(T), rec = k => ({ origin: 'Subang', destination: 'Kulim', date: '2026-12-10', text: ['WO27-0001 beta', T[k]] });
const find = q => S.filter(stages, S.woSaid(q), rec, { own: 'workorder' }).rows.join(',');
for (const [q, want] of [['signed', 'Signed'], ['unsigned', 'To sign'], ['not signed', 'To sign'], ['work orders not signed yet', 'To sign'], ['signed work orders', 'Signed'], ['to sign', 'To sign'],
  ['to issue', 'Draft'], ['not issued', 'Draft'], ['issued', 'To sign,Signed'], ['draft', 'Draft'], ['cancelled', 'Cancelled'], ['beta signed', 'Signed'], ['signed last month', 'Signed'], ['to kulim', stages.join(',')]])
  check('"' + q + '" finds ' + want, find(q) === want, find(q));
const none = S.filter(['Draft', 'Signed'], S.woSaid('unsigned last month'), rec, { own: 'workorder' });
check('none is unsigned: nothing is shown, the word is not left out', !none.rows.length && !none.P.ignored.length, none);
check('what was understood is shown in words', S.saidOf('beta stagetosign') === 'beta not signed' && /<b>Words<\/b>signed</.test(S.chips(S.filter(stages, S.woSaid('signed last month'), rec, { own: 'workorder' }).P).replace(/\s+/g, ' ')), S.saidOf('beta stagetosign'));
const wo = read('workorders.js'), fd = read('bm_find.js');
check('the list and Ctrl K read it in one place', wo.includes('window.BMSmartSearch.woSaid(W.q)') && fd.includes('SS.parse(SS.woSaid(q)') && wo.includes('WO_WORDS') && fd.includes('WO_WORDS'));
check('the strip: job, work order, signed copy — and nothing after it', /'Signed copy'/.test(wo) && !/On the road|To deliver|data-wo-dl|'Delivered'/.test(wo));
check('the menu: Work Orders and Packing List', /wo:\['workorder','packing'\]/.test(read('left_nav.js')) && /views:\['workorder','packing'\]/.test(read('bm_phone_bar.js')));
check('English only', !/[\u4e00-\u9fff]/.test(wo + fd));

/* ── AI Verification ── */
const iv = read('invoice_verification.js'), cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); if (i < 0 || j < 0) throw new Error('not found: ' + a.slice(0, 60)); return s.slice(i, j); };
const box = { state: { dashboardFilter: 'all', showAllFees: false }, esc: v => String(v ?? ''), BMFeeBoard: require('../../web/fee_match_board.js') }; vm.createContext(box);
vm.runInContext(cut(iv, 'function dashboardData(rec){', 'const CODES=window.BM_VERIFICATION_CODES||{};') + ';globalThis.fn={dashboardData,dashboardHtml,fbHead,feePill};', box);
const fee = (id, netRM, quoteRowId, more = {}) => ({ id, description: id, netRM, quoteRowId, flags: [], status: 'Pending', quantity: 1, uom: 'LOT', ...more }), q = (id, total, more = {}) => ({ id, total, description: id, qty: 1, uom: 'LOT', ...more });
const inv = (lines, quotes, stage = 'USER_REVIEW') => ({ invoiceRef: 'INV-1', quotationNumber: 'J-1', supplier: 'S', workflowStage: stage, lines, quoteFeeOptions: quotes }), head = r => box.fn.fbHead(r, box.fn.dashboardData(r)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
check('job, invoice, difference, and what it is made of', head(inv([fee('Sea', 4900, 'Sea'), fee('THC', 1720, 'THC'), fee('Storage', 350, null)], [q('Sea', 4900), q('THC', 1600)])) === 'Job J-1 RM 6,500.00 for the same fees Invoice INV-1, before SST RM 6,970.00 3 fees Difference +RM 470.00 RM 120.00 dearer RM 350.00 not quoted', head(inv([fee('Sea', 4900, 'Sea'), fee('THC', 1720, 'THC'), fee('Storage', 350, null)], [q('Sea', 4900), q('THC', 1600)])));
check('… cheaper', /Difference \u2212RM 100\.00 RM 100\.00 cheaper$/.test(head(inv([fee('Sea', 4800, 'Sea')], [q('Sea', 4900)]))), head(inv([fee('Sea', 4800, 'Sea')], [q('Sea', 4900)])));
check('… the same', /Difference Same$/.test(head(inv([fee('Sea', 4900, 'Sea')], [q('Sea', 4900)]))));
check('… a price that covers several fees, one of them billed: the rest is no lower price', head(inv([fee('FOB', 700, 'FOB')], [q('FOB', 1000, { includes: ['THC', 'B/L fee'] })])) === 'Job J-1 RM 700.00 for the same fees Invoice INV-1, before SST RM 700.00 1 fee Difference Same', head(inv([fee('FOB', 700, 'FOB')], [q('FOB', 1000, { includes: ['THC', 'B/L fee'] })])));
check('… a job without prices', /^Job J-1 \u2014 no price for these fees .* Difference \+RM 40\.00 RM 40\.00 not quoted$/.test(head(inv([fee('X', 40, null)], []))), head(inv([fee('X', 40, null)], [])));
const appr = inv([fee('Sea', 4900, 'Sea', { status: 'VerifiedQuotation' }), fee('THC', 1600, 'THC')], [q('Sea', 4900), q('THC', 1600)], 'COO_REVIEW');
check('… for the manager how many are approved', / 2 fees, 1 approved /.test(head(appr)), head(appr));
const page = box.fn.dashboardHtml(inv([fee('THC', 1720, 'THC', { reason: 'The port raised it', flags: ['PRICE_VARIANCE'] }), fee('Seal', 50, 'Seal')], [q('THC', 1600), q('Seal', 50)]));
check('a fee with a reason is not counted as one to check any more', !/Fees to check|bm-dash-kpis/.test(iv) && !/fb-todo/.test(page) && /Explained/.test(page), page.slice(0, 900));
check('… amber only where something is to be done', /fb-c fb-todo" data-fb-line="THC"/.test(box.fn.dashboardHtml(inv([fee('THC', 1720, 'THC'), fee('Seal', 50, 'Seal')], [q('THC', 1600), q('Seal', 50)]))) && /class="fb-c" data-fb-line="Seal"/.test(box.fn.dashboardHtml(inv([fee('THC', 1720, 'THC'), fee('Seal', 50, 'Seal')], [q('THC', 1600), q('Seal', 50)]))));
check('the steps are numbered as they stand there (an old approval has no step of the COO)', /let nr=0;const node=/.test(iv) && /st==='done'\?'✓':nr\}/.test(iv));
check('who did what stands under "More about this invoice"', /function vxActivityHtml\(rec\)/.test(iv) && iv.indexOf('vxActivityHtml(rec):') > iv.indexOf('vx-more-fold"'));
const css = read('invoice_review.css');
check('the page loads its look, and it has no colours of its own', read('invoice_verification.html').includes('invoice_review.css') && !/#[0-9a-f]{3,8}\b(?![^{]*\{)|rgba?\(/i.test(css.replace(/#r\d|#overviewView/g, '')) && !/position:\s*sticky|overflow-x:\s*(?:auto|scroll)/.test(css), (css.replace(/#r\d|#overviewView/g, '').match(/#[0-9a-f]{3,8}\b|rgba?\([^)]*\)/gi) || []).slice(0, 5));
check('the label of a menu button goes when it is pressed', /addEventListener\('pointerdown',e=>\{quiet=/.test(read('bm_v139_future.js')));
console.log(`1D88: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
