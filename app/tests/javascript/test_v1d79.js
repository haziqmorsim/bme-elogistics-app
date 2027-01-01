/* 1D79 · all the invoices of a job together, and the invoice of whoever does a service beside the comparison (fumigation, insurance, a lorry). */
const fs = require('fs'), path = require('path'), vm = require('vm'), W = path.join(__dirname, '..', '..', 'web');
const web = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 500)); } };
const iv = web('invoice_verification.js'), qw = web('quotation_workbench.js'), cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i + 1); return i < 0 || j < 0 ? '' : s.slice(i, j); };
const money = n => Number(n).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
// ── the sums ─────────────────────────────────────────────────────────
const sb = { fmtMoney: money, esc: x => String(x ?? ''), WO_STATE: { list: [] }, VX_DUP_STAGE: {}, dashboardData: r => ({ invoiceTotal: r.net, quoteComparable: r.quoted, comparableScopes: 1 }) };
vm.createContext(sb); vm.runInContext(cut(iv, 'function woFor(', 'function woCardHtml(') + cut(iv, 'function otherInvoicesHtml(', 'function loadWorkOrders(') + cut(iv, 'function approveAsk(', 'async function vxWorkflowAction(') + ';this.T=vxTogether;this.ask=approveAsk;this.card=otherInvoicesHtml;this.wo=woFor', sb);
const rec = (net, others, jobNet = 8670, more = {}) => ({ invoiceRef: 'INV-3', supplier: 'Beta Example', quotationNumber: 'J2701-01', quoteId: 'q', supplierId: 'a', net, quoted: net, jobNet, otherInvoices: others.map((n, i) => ({ id: 'o' + i, invoiceRef: 'INV-' + (i + 1), net: n, stage: 'USER_REVIEW' })), ...more });
const T = r => sb.T(r, sb.dashboardData(r));
check('one invoice alone: nothing is said', T(rec(8670, [])) === null);
check('a part and the rest: both together are what was agreed', T(rec(4070, [4600])).name === 'Both invoices' && T(rec(4070, [4600])).against === 'the same as quoted for the job' && !T(rec(4070, [4600])).over, T(rec(4070, [4600])));
check('a third one that charges again: how much it is too much', T(rec(1800, [4600, 4070])).name === 'All 3 invoices' && T(rec(1800, [4600, 4070])).all === 10470 && T(rec(1800, [4600, 4070])).over && T(rec(1800, [4600, 4070])).against === 'RM 1,800.00 more than quoted for the job', T(rec(1800, [4600, 4070])));
check('… and what is still to come', T(rec(1000, [2000])).against === 'RM 5,670.00 of the job not invoiced yet' && !T(rec(1000, [2000])).over);
check('the agreed amount is not known: no comparison is made up', T(rec(1000, [2000], null)).against === '' && T(rec(1000, [2000], null)).over === false);
const ask = sb.ask(rec(1800, [4600, 4070]));
check('the question before the approval says it', ask.rows.some(r => r[0] === 'All 3 invoices' && r[1] === 'RM 10,470.00, RM 1,800.00 more than quoted for the job'), ask.rows);
check('… and stays as it was for one invoice', sb.ask(rec(8670, [])).rows.length === 4 && sb.ask(rec(8670, [])).rows[3][1] === 'the same as quoted', sb.ask(rec(8670, [])).rows);
check('the card of the other invoices says it without a work order, too', /With this one: <b>RM 10,470\.00<\/b>, RM 1,800\.00 more than quoted for the job\./.test(sb.card(rec(1800, [4600, 4070]), { invoiceTotal: 1800 })), sb.card(rec(1800, [4600, 4070]), { invoiceTotal: 1800 }));
sb.WO_STATE.list = [{ id: '1', status: 'Issued', source: { kind: 'quotation', id: 'q', supplierId: 'a' } }, { id: '2', status: 'Issued', source: { kind: 'quotation', id: 'q', supplierId: 'svc:BETAEXAMPLE' } }, { id: '3', status: 'Issued', source: { kind: 'quotation', id: 'q', supplierId: 'svc:OMEGA' } }];
check('a supplier with a service beside the comparison has both of his work orders here', sb.wo({ quoteId: 'q', supplierId: 'a', serviceId: 'svc:BETAEXAMPLE' }).map(o => o.id).join() === '1,2' && sb.wo({ quoteId: 'q', supplierId: 'svc:OMEGA', serviceId: '' }).map(o => o.id).join() === '3');
check('the list at the top says it to whoever prepares it and to the manager', (iv.match(/\$\{all\}/g) || []).length === 3 && /check\(!T\.over,`\$\{T\.name\} for this job:/.test(iv));
// ── on paper ─────────────────────────────────────────────────────────
const S = require(path.join(W, 'invoice_sheet.js')), r3 = rec(1800, [4600, 4070]), sheet = S.html({ ...r3, lines: [] }, { rows: [{ name: 'B/L fee', quoted: 'r', quote: 180, invoice: 180, diff: 0, reason: '', papers: [] }], left: [], orders: [], stage: 'Approved', together: T(r3) });
check('the printed check says it, too', /Other invoices for this job: INV-1 RM 4,600\.00, INV-2 RM 4,070\.00\. All 3 invoices: <b>RM 10,470\.00<\/b>, RM 1,800\.00 more than quoted for the job\./.test(sheet), sheet.slice(-900));
check('… and nothing when it is the only invoice', !/Other invoices for this job/.test(S.html({ ...rec(8670, []), lines: [] }, { rows: [], left: [], orders: [], together: null })));
// ── the page of the job ───────────────────────────────────────────────────
const jb = { esc: x => String(x ?? ''), MONEY: money }; vm.createContext(jb); vm.runInContext(cut(qw, 'function invoicedAgainst(', 'async function refreshReconciliationMarks(') + ';this.f=invoicedAgainst', jb);
const one = jb.f([{ supplierId: 'a', supplier: 'Beta Example', n: 1, invoiced: 9140, agreed: 8670, more: 470 }]);
check('the job says what was invoiced against what was approved', /RM 9,140\.00 invoiced, RM 8,670\.00 approved/.test(one) && /class="over"/.test(one) && /RM 470\.00 more than approved/.test(one) && !/Beta Example/.test(one), one);
const two = jb.f([{ supplier: 'Beta Example', n: 2, invoiced: 8670, agreed: 8670, more: 0 }, { supplier: 'Omega Fumigation Example', n: 1, invoiced: 800, agreed: 900, more: -100 }, { supplier: 'Nova', n: 1, invoiced: 5, agreed: null, more: null }]);
check('… for each supplier by name when there are several', /Beta Example: RM 8,670\.00 invoiced on 2 invoices/.test(two) && /The same as approved/.test(two) && /RM 100\.00 less than approved/.test(two) && !/Nova/.test(two), two);
check('… and nothing before there is anything to compare', jb.f([]) === '' && jb.f(undefined) === '');
check('every linked invoice says its amount', /RM \$\{MONEY\(r\.net\)\} before SST/.test(qw) && /\+invoicedAgainst\(result\.together\)/.test(qw));
// ── a part now, the rest later ─────────────────────────────────────────────
const pb = { esc: x => String(x ?? ''), dashboardData: r => ({ rows: r.lines.map(l => ({ id: l.id, needsExplanation: !l.reason, diagnostic: { key: l.kind } })) }) };
vm.createContext(pb); vm.runInContext(cut(iv, 'function partWords(', '/** 1D75: the kind of reason a difference looks like') + ';this.w=partWords;this.h=partHtml;this.f=partFees;this.say=sayIt', pb);
const PR = { quoteFeeOptions: [{ id: 'q1', qty: 2, uom: 'CONT' }, { id: 'q2', qty: 10, uom: 'TRIP' }], lines: [{ id: 'a', quoteRowId: 'q1', quantity: 1, kind: 'part' }, { id: 'b', quoteRowId: 'q2', quantity: 3, kind: 'part' }, { id: 'c', quoteRowId: 'q1', quantity: 2, kind: 'clear' }] };
check('a part at the quoted rate: the sentence stands ready', pb.w(PR, PR.lines[0]) === '1 of 2 CONT on this invoice, at the quoted rate. The rest comes on another invoice.' && pb.w(PR, PR.lines[1]).startsWith('3 of 10 TRIP'), pb.w(PR, PR.lines[0]));
const before = (b, now, quoted, over) => ({ ...PR.lines[0], billedBefore: { rows: [{ invoiceRef: 'INV-1' }, { invoiceRef: 'INV-1' }], before: b, now, quoted, over } });
check('… the rest of what was on another invoice', pb.w(PR, before(2450, 2450, 4900)) === '1 of 2 CONT on this invoice, the rest was on INV-1. Together they are what was quoted.');
check('… and another part, with more to come', pb.w(PR, before(1000, 2450, 4900)) === '1 of 2 CONT on this invoice, another part was on INV-1. The rest comes later.');
check('charged twice, the whole quantity, or not in the job: nothing is offered', pb.w(PR, before(4900, 2450, 4900, true)) === '' && pb.w(PR, PR.lines[2]) === '' && pb.w(PR, { id: 'x', quantity: 1 }) === '' && pb.h(PR, PR.lines[0], 'price') === '');
check('… nor when a reason is written already', pb.h(PR, { ...PR.lines[0], reason: 'Two lorries only' }, 'part') === '');
check('the other parts of this invoice can take theirs with it, once the sentence is used', /Write it for the other fee that is a part, too/.test(pb.h(PR, PR.lines[0], 'part')) && /class="bm-say-all" disabled/.test(pb.h(PR, PR.lines[0], 'part')) && !/bm-say-all/.test(pb.h({ ...PR, lines: [PR.lines[0]] }, PR.lines[0], 'part')));
{ const area = { value: '' }, all = { disabled: true, checked: false }, log = [], form = { querySelector: q => q === '.bm-explain-text' ? area : q === '.bm-say-all' ? all : { focus: () => log.push(q) } };
  pb.say({ dataset: { say: 'A part' }, closest: () => form }); check('one click writes it; Save is next', area.value === 'A part' && all.checked && !all.disabled && log.join() === '.bm-explain-save', [area, all, log]); }
check('each of them keeps its own sentence, and it is said for how many', /const w=partWords\(d\.record,d\.record\.lines\.find\(l=>l\.id===x\.id\)\);if\(!w\)continue;/.test(iv) && /Reason saved\$\{said>1\?` for \$\{said\} fees`:''\}\./.test(iv));
check('a fee that is charged again is asked for that, not for the lower amount', /diagnosis\.key==='again'\?`Why is \$\{feeName\} charged again\?`/.test(iv));
// ── who can send an invoice ─────────────────────────────────────────────────
check('the supplier of a service can be chosen for the invoice, with what he does', /quotation\/\$\{id\}\/suppliers`\)\)\.suppliers\)if\(x\.service&&!q\.suppliers\.some/.test(iv) && /s\.service\?' \u00b7 '\+esc\(s\.what\):''/.test(iv));
check('… asked only for a job that has one', /if\(\(q\.services\|\|\[\]\)\.some\(x=>String\(x\?\.supplier\|\|''\)\.trim\(\)\)\)try/.test(iv));
const rx = new RegExp(/\/(\^check=.*?\$)\/i\.exec\(h\)/.exec(iv)[1], 'i'), id = '11111111-1111-4111-8111-111111111111';
check('the link from elsewhere knows him, too', rx.exec(`check=${id}:svc:OMEGA:WO27-0002`).slice(2).join() === 'svc:OMEGA,WO27-0002' && rx.exec(`check=${id}:a1b2:TR-1`).slice(2).join() === 'a1b2,TR-1' && /\^\(\?:svc:\)\?\[A-Za-z0-9_-\]\{1,40\}\$/.test(web('bm_notify.js')));
console.log(`1D79: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
