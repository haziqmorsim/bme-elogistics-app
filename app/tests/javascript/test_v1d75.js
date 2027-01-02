/* 1D75 · the last look through Quote Data, Jobs, Work Orders and AI Verification: the question before something that counts is a box of the system
   (bm_ask.js), one checked invoice on a sheet and the checks as a list for Excel (invoice_sheet.js), a likely reason is marked and never chosen,
   the fees without a match are asked for and the others stay folded away, several containers are several trips. Synthetic names only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const web = f => fs.readFileSync(path.join(__dirname, '..', '..', 'web', f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 500)); } };
const iv = web('invoice_verification.js'), wb = web('quotation_workbench.js'), wo = web('workorders.js'), qr = web('quote_records.js');
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); return i < 0 || j < 0 ? '' : s.slice(i, j); };

/* 1 · the question */
const A = require(path.join(__dirname, '..', '..', 'web', 'bm_ask.js'));
{ const h = A.html({ title: 'Approve J2701-01?', rows: [['Project', 'PB0981'], ['Supplier', 'Beta <b>Shipping</b>'], ['Empty', ''], ['None', null]], warn: 'Not in the total: 1 fee', text: 'The job is locked after this.\nTo change it, send it back.', button: 'Approve & lock' });
  check('what it is about stands in it, names and values', /<dt>Project<\/dt><dd>PB0981<\/dd>/.test(h) && (h.match(/<dt>/g) || []).length === 2, h);
  check('… as text, never as a page', h.includes('Beta &lt;b&gt;Shipping&lt;/b&gt;') && !/<b>Shipping/.test(h));
  check('… what to look at, what happens, and the button says it', /class="bsb-warn">Not in the total: 1 fee</.test(h) && (h.match(/class="bsb-w"/g) || []).length === 2 && /data-do="yes">Approve &amp; lock</.test(h) && />Cancel</.test(h));
  check('no field when nothing is to be written', !/<textarea/.test(h) && /<textarea[^>]*placeholder="For example: x"/.test(A.html({ title: 't', label: 'Why?', hint: 'For example: x' })));
  check('what cannot be undone has its own colour', /bsb-go bad"/.test(A.html({ title: 't', bad: true })) && !/ bad"/.test(h)); }
{ const s = web('bm_ask.js');
  check('it stands in the middle of the window, also from a page inside', /window\.parent/.test(s) && /showModal/.test(s));
  check('… and what cannot be undone is not under the Enter key', /o\.bad \? '\.bsb-btn\[data-do="no"\]'/.test(s));
  check('… Esc, the cross, beside the box: no', /addEventListener\('cancel'/.test(s) && /from === b\) away\(\)/.test(s)); }
for (const f of ['quotation_workbench.html', 'invoice_verification.html', 'workorder_view.js', 'request_view.js']) check('the box is loaded by ' + f, web(f).includes('bm_ask.js'));
// the browser's own questions are left only as what is used when the box could not be loaded
for (const [f, s, n] of [['workorders.js', wo, 2], ['invoice_verification.js', iv, 2], ['quote_records.js', qr, 1]]) { const k = (s.match(/(?<![\w.$])(?:confirm|prompt)\(/g) || []).length; check('the plain question of the browser is gone in ' + f, k === n, k); }
{ const k = [...wb.matchAll(/(?<![\w.$])confirm\(([^)]{0,60})/g)].map(m => m[1]); check('… and in the jobs (all but the two old imports)', k.length === 3 && /Import \$\{oldSheets/.test(k.join()) && /job draft/.test(k.join()), k); }
check('the job: approve says the supplier and the total', /title:`Approve \$\{doc\.quotationNumber\|\|'this job'\}\?`,rows:\[\['Project',doc\.meta\.project\],\['Supplier'/.test(wb));
check('… and the answer counts for the job it was asked about', /\|\|!same\(\)\)return;/.test(wb) && /const asked=doc\.id,same=\(\)=>/.test(wb));
check('the work order: issue says to whom and how much', /title:`Issue \$\{w\.woNo\}\?`,rows:\[\['To',w\.header\.supplier\],\['Total'/.test(wo) && /\|\|W\.cur!==w\)return;/.test(wo));
check('… revise and cancel ask for a few words', /title:`Revise \$\{w\.woNo\}`/.test(wo) && /label:'What changes\?'/.test(wo) && /label:'Why is it cancelled\?'/.test(wo));
check('the invoice: no "click again" for the two big ones', !/Click again to approve'/.test(iv) && !/Click again · approve AI-clear/.test(iv) && /approveAsk\(rec\)/.test(iv));

/* 2 · the check of an invoice on a sheet, and the list for Excel */
const Sh = require(path.join(__dirname, '..', '..', 'web', 'invoice_sheet.js'));
{ const rec = { invoiceRef: 'INV-9001', supplier: 'Beta <Shipping> Example', quotationNumber: 'J2701-09', project: 'PB0981', invoiceDate: '2027-01-02', workflowStage: 'COO_APPROVED', sourceSummary: { netRM: 300, sstRM: 6, grossRM: 306 }, workflowHistory: [{ action: 'USER_COMPLETE', by: 'Sam Staff', at: '2027-01-02T01:00:00Z' }, { action: 'COO_FINALIZE', by: 'Max Manager', at: '2027-01-02T02:00:00Z' }] };
  const row = (name, quote, invoice, more = {}) => ({ name, quoteName: name, quoted: quote === null ? '' : name, quote, invoice, diff: quote === null ? null : invoice - quote, reason: '', papers: [], ...more });
  const h = Sh.html(rec, { rows: [row('THC', 100, 120, { reason: 'The supplier <raised> it' }), row('Seal', 50, 50), row('Storage', null, 130)], left: [{ name: 'EDI', total: 25 }], orders: [], stage: 'Approved', now: new Date('2027-01-02T03:00:00Z') });
  check('the sheet: every fee with both amounts', (h.match(/<tr><td>\d/g) || []).length === 3 && h.includes('120.00') && h.includes('130.00'));
  check('… the reason as text', h.includes('The supplier &lt;raised&gt; it') && !h.includes('<raised>') && !h.includes('<Shipping>'));
  check('… what is higher, what was never quoted, what was quoted and is not billed', /Higher than quoted: <b>RM 20\.00/.test(h) && /Not in the quotation: <b>RM 130\.00/.test(h) && /not on this invoice: EDI RM 25\.00/.test(h), h.slice(-1500));
  check('… the totals of the invoice', h.includes('>300.00<') && h.includes('>6.00<') && h.includes('>306.00<'));
  check('… who prepared and who approved it', h.includes('Sam Staff') && h.includes('Max Manager'));
  check('… no coloured bands on paper', !/background(?:-color)?:(?!none|transparent|#fff)/.test(h));
  const open = Sh.html({ ...rec, workflowStage: 'USER_REVIEW', workflowHistory: [] }, { rows: [row('Seal', 50, 50)], left: [], orders: [], stage: 'Being prepared, not approved yet' });
  check('… not approved: it says so and nobody has signed', open.includes('Being prepared, not approved yet') && !open.includes('Max Manager') && open.includes('Every fee is the same as quoted.')); }
{ const c = Sh.csv([{ quotationNumber: 'J2701-09', supplier: '=HYPERLINK("x")', invoiceRef: 'INV-1', metrics: {} }], { stage: () => 'Approved' });
  check('the list: a heading and a row for each check; a formula stays text', c.replace(/^\ufeff/, '').split(/\r?\n/).filter(Boolean).length === 2 && c.includes(`"'=HYPERLINK(""x"")"`), c); }
check('the button of the top bar', /verification:\['↓ Export invoices'/.test(web('bm_export_switch.js')) && /BMInvoiceList/.test(iv));

/* 3 · the reason */
{ const like = vm.runInNewContext('(' + cut(iv, 'function likelyReason(kind,r){', '/** the form of the fee') + ')');
  check('a likely reason for what is different', like('price', {}) === 'RATE_REVISED' && like('quantity', {}) === 'EXTRA_QUANTITY' && like('equipment', {}) === 'EQUIPMENT_CHANGED');
  check('… for a fee nobody quoted by its name', like('new', { description: 'Storage charges' }) === 'WAITING_DETENTION' && like('new', { description: 'Lift on' }) === 'ADDITIONAL_SERVICE');
  check('… and none when there is nothing to guess from', like('other', { description: 'Seal' }) === ''); }
{ const t = vm.runInNewContext('(' + cut(iv, 'function isTripFee(t){', '\n') + ')');
  check('a fee of the lorry asks for its trip, a paper or a tax does not', ['Container haulage 40HC', 'Waiting time', 'Lorry 10T', 'Unstuffing', 'Delivery to site'].every(t) && !['Delivery order fee', 'Ocean freight', 'Seal', 'Documentation'].some(t), ['Container haulage 40HC', 'Waiting time', 'Lorry 10T', 'Unstuffing', 'Delivery to site', 'Delivery order fee', 'Ocean freight', 'Seal', 'Documentation'].map(t)); }

/* 3b · the figures of the invoice add up, and the word on a fee says what it needs */
{ const box = { state: { dashboardFilter: 'all', showAllFees: false }, esc: v => String(v ?? ''), BMFeeBoard: require('../../web/fee_match_board.js') }; vm.createContext(box);
  vm.runInContext(cut(iv, 'function dashboardData(rec){', 'const CODES=window.BM_VERIFICATION_CODES||{};') + ';globalThis.fn={dashboardData,dashboardHtml,feePill};', box);
  const fee = (id, netRM, quoteRowId, more = {}) => ({ id, description: id, netRM, quoteRowId, flags: [], status: 'Pending', ...more });
  const rec = { invoiceRef: 'T', quotationNumber: 'J', supplier: 'S', workflowStage: 'USER_REVIEW', lines: [fee('Sea', 4900, 'q1'), fee('THC', 1720, 'q2'), fee('Storage', 350, null)], quoteFeeOptions: [{ id: 'q1', total: 4900, description: 'Sea' }, { id: 'q2', total: 1600, description: 'THC' }] };
  const d = box.fn.dashboardData(rec), h = box.fn.dashboardHtml(rec);
  check('quoted + difference + what has no quoted price = the invoice', d.quoteComparable === 6500 && d.variance === 120 && d.noPrice === 350 && Math.abs(d.quoteComparable + d.variance + d.noPrice - d.invoiceTotal) < .001, d);
  check('… and the page shows all of them over the fees: the job, the invoice, the difference and what it is made of (1D88)', /Job J<\/small><strong>RM 6,500\.00<\/strong><small>for the same fees/.test(h) && /Invoice T, before SST<\/small><strong>RM 6,970\.00<\/strong><small>3 fees</.test(h) && /Difference<\/small><strong class="up">\+RM 470\.00<\/strong><small>RM 120\.00 dearer<\/small><small>RM 350\.00 not quoted<\/small>/.test(h), h.slice(h.indexOf('fb-h'), h.indexOf('fb-h') + 700));
  const clean = { ...rec, lines: rec.lines.slice(0, 1) }; check('… "Same" when every fee is as quoted', /Difference<\/small><strong class="same">Same<\/strong><\/div>/.test(box.fn.dashboardHtml(clean)) && !/not quoted/.test(box.fn.dashboardHtml(clean)));
  // 1D81: one word on each fee, and it says what is left to do
  const w = (className, key, more = {}, b = [], stage = 'USER_REVIEW') => box.fn.feePill({ className, quoteId: 'q', diagnostic: { key }, ...more }, { approvalBlockers: b }, stage)[0], open = { needsExplanation: true };
  check('a trip without its paper, one whose paper nobody looked at, a fee without a reason: each has its own word', w('evidence', 'service', open, ['Transport approval requires an attached delivery order']) === 'Needs its D/O' && w('evidence', 'service', {}, ['Reviewer must inspect the uploaded transport evidence']) === 'Look at its D/O' && w('variance', 'price', open, ['Explain exceptions']) === 'Needs a reason' && w('unmatched', 'new', open) === 'Needs a reason', [w('evidence', 'service', open, ['Transport approval requires an attached delivery order']), w('variance', 'price', open, ['Explain exceptions'])]);
  check('… and when nothing is left: OK, or Explained; for the manager: To approve, then Approved', w('matched', 'clear') === 'OK' && w('variance', 'price') === 'Explained' && w('variance', 'price', { pending: true }) === 'Answer pending' && w('matched', 'clear', {}, [], 'COO_REVIEW') === 'To approve' && w('approved', 'price', { approved: true, varianceApproved: true }) === 'Approved'); }

/* 4 · several containers, a price per trip */
{ const c = require(path.join(__dirname, '..', '..', 'web', 'quote_record_calc.js')), C = c.qty ? c : globalThis.BMQuoteCalc;
  const q = (type, cargo) => C.qty({ type, unit: 'TRIP', rate: 855, qty: '' }, cargo);
  check('3 containers, the haulage per trip: three trips', q('Haulage 20GP Subang to Port Klang', { mode: 'FCL', conts: 3 }) === 3, q('Haulage 20GP Subang to Port Klang', { mode: 'FCL', conts: 3 }));
  check('… a lorry of its own stays one', q('Trucking by 3T lorry', { mode: 'FCL', conts: 3 }) === 1, q('Trucking by 3T lorry', { mode: 'FCL', conts: 3 })); }

/* 5 · the page that scans an invoice: what comes first stands first */
{ const h = web('invoice_verification.html'), at = s => h.indexOf(s);
  check('the job, its supplier, then the file (1D85); what the system does by itself is not on the page', at('id="quoteFind"') > 0 && at('id="quoteFind"') < at('id="vpSups"') && at('id="vpSups"') < at('id="pdf"') && /<div class="vx-twice">[^\n]*id="quote"[^\n]*id="supplier"[^\n]*id="pageMode"/.test(h) && /\.vx-twice\{[^}]*display:none/.test(web('bm_verification_v132.css') + h));
  check('every field is there once', ['pdf', 'scan', 'clearScan', 'quoteFind', 'quote', 'supplier', 'pageMode', 'pageRange', 'invoiceRef', 'feeCount', 'currencyVerified', 'pagesReviewed', 'supplierReason', 'create'].every(k => h.split(`id="${k}"`).length === 2)); }
for (const f of ['bm_ask.js', 'invoice_sheet.js']) check('English only: ' + f, !/[\u3400-\u9fff]/.test(web(f)));
console.log(`1D75: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
