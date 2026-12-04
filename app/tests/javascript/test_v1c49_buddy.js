// 1C49: Ollie's own answers from the page (used when no AI key is set) and the record buttons the page names.
// Synthetic data only.
const R = __dirname + '/../../';
const src = require('fs').readFileSync(R + 'web/bm_buddy.js', 'utf8');
const grab = n => { const i = src.indexOf('function ' + n + '('); if (i < 0) throw new Error('missing ' + n); let d = 0, j = src.indexOf('{', i); for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}' && --d === 0) break; } return src.slice(i, j + 1); };
const line = n => { const i = src.indexOf('const ' + n + '='); if (i < 0) throw new Error('missing const ' + n); return src.slice(i, src.indexOf(';\n', i) + 1); };
eval([line('escapeHtml'), line('RM'), line('escapeMd'), grab('pageAnswer'), grab('refsFrom'), 'globalThis.pageAnswer=pageAnswer;globalThis.refsFrom=refsFrom;'].join('\n'));
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', String(info).slice(0, 400)); } };

const q = { view: 'quotation', facts: { openQuotation: { number: 'Q-7', project: 'PX0001', ref: 'quote:11111111-1111-4111-8111-111111111111', suppliers: [
  { supplier: 'Example Haulage', feesSubtotal: 1000, sst: 60, grandTotal: 1060, linesPriced: 4, linesMissing: 0 },
  { supplier: 'Sample Transport', feesSubtotal: 900, sst: 0, grandTotal: 900, linesPriced: 3, linesMissing: 1 },
  { supplier: 'Nobody Yet', grandTotal: null, linesPriced: 0 }] } } };
let a = pageAnswer('Which supplier is cheapest here?', q);
check('quotation: the lowest grand total with the gap to the next', a.includes('**Sample Transport — RM 900.00**') && a.includes('RM 160.00 below the next supplier'), a);
check('… a table of every priced supplier (unpriced left out)', (a.match(/\n\| (Example Haulage|Sample Transport) \|/g) || []).length === 2 && !a.includes('Nobody Yet'), a);
check('… and a warning when a supplier has missing lines', a.includes('not comparable yet'), a);
check('a question the page cannot answer is left to the engine', pageAnswer('What is THC?', q) === '');

const w = { view: 'workorder', facts: { openWorkOrder: { woNo: 'WO26-0001', status: 'Issued', supplier: 'Example Supplier', currency: 'MYR',
  totals: { items: 2, subtotal: 1500, sst: 120, total: 1620 }, fromQuotation: { number: 'Q-7' }, signedCopy: null,
  lines: [{ description: 'Synthetic crane hire', qty: 1, uom: 'TRIP', unitPrice: 1000, amount: 1000 }, { description: 'Synthetic lorry', qty: 2, uom: 'TRIP', unitPrice: 250, amount: 500 }] } } };
a = pageAnswer('Summarise this work order', w);
check('work order: number, status, supplier and totals', a.includes('**Work order WO26-0001** · Issued · Example Supplier') && a.includes('**total RM 1,620.00**'), a);
check('… where it came from and what is still to do', a.includes('Made from quotation Q-7') && a.includes('Upload the signed copy'), a);
check('… its lines', a.includes('Synthetic lorry — 2 TRIP × RM 250.00 = RM 500.00'), a);

const v = { view: 'verification', facts: { openReview: { invoiceRef: 'INV-0001', supplier: 'Example Forwarder', quotation: { number: 'Q-7' },
  comparison: { invoiceFeeNetRM: 1200, invoiceForMatchedScopesRM: 1100, quotedForMatchedScopesRM: 1000, differenceRM: 100, reasonsStillNeeded: 1, linesWithoutQuotationPrice: 1 },
  lines: [{ fee: 'Synthetic THC', invoiceNetRM: 600, quotedRM: 500, differenceRM: 100, result: 'variance', reason: '' }, { fee: 'Synthetic B/L', invoiceNetRM: 500, quotedRM: 500, differenceRM: 0, result: 'matched' },
          { fee: 'Synthetic storage', invoiceNetRM: 100, quotedRM: null, differenceRM: null, result: 'unmatched', reason: 'Extra day at the port' }] } } };
a = pageAnswer('Why is this invoice different from the quotation?', v);
check('invoice review: above or below the quotation for the matched fees', a.includes('**RM 100.00 above the quotation**') && a.includes('RM 1,100.00 against RM 1,000.00 quoted'), a);
check('… the lines that need attention, with their reasons (matched lines left out)', a.includes('| Synthetic THC |') && a.includes('Extra day at the port') && !a.includes('Synthetic B/L'), a);
check('… and what is still needed', a.includes('1 reason(s) still needed') && a.includes('1 line(s) have no quotation price'), a);

const tricky = { view: 'quotation', facts: { openQuotation: { number: 'Q|9', suppliers: [{ supplier: 'A | B **x**', grandTotal: 5, feesSubtotal: 5, sst: 0, linesPriced: 1 }] } } };
a = pageAnswer('cheapest?', tricky);
check('names cannot break the table or the emphasis', !a.includes('A | B') && !a.includes('**x**'), a);

const refs = refsFrom({ openQuotation: { number: 'Q-7', project: 'PX0001', ref: 'quote:11111111-1111-4111-8111-111111111111' },
  openReview: { invoiceRef: 'INV-1', supplier: 'Example', ref: 'review:22222222-2222-4222-8222-222222222222' }, bad: { ref: 'javascript:alert(1)' } });
check('record buttons named from the page', refs['quote:11111111-1111-4111-8111-111111111111'] === 'Quotation Q-7 · PX0001' && refs['review:22222222-2222-4222-8222-222222222222'] === 'Invoice INV-1 · Example'
  && Object.keys(refs).length === 2, JSON.stringify(refs));

console.log(`test_v1c49_buddy: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
