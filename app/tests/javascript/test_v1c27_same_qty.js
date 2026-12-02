// 1C27: compare suppliers at the same quantity — synthetic data only.
// A quotes 12 × 40HC, B 10 × 40HC, C 7 × 40HC. The comparison sets every per-container line to one
// count (default: the middle quote, 10) from each supplier's own price per unit; per BL / set / CBM
// lines stay as quoted; unclear units are listed, never guessed; "Restore" brings back the quote.
global.window = globalThis;
const R = __dirname + '/../../';
const src = require('fs').readFileSync(R + 'web/quotation_workbench.js', 'utf8');
const grab = n => { const i = src.indexOf('function ' + n + '('); if (i < 0) throw new Error('missing ' + n); let d = 0, j = src.indexOf('{', i); for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}') { d--; if (!d) break; } } return src.slice(i, j + 1); };
const consts = ['SQ_LUMP', 'SQ_CARGO', 'SQ_UNIT', 'SQ_TRIP'].map(n => { const i = src.indexOf('const ' + n + '='); return src.slice(i, src.indexOf(';\n', i) + 1); }).join('\n');
eval(['equipNormalize', 'sqTag', 'sqSame', 'sqQuotedPlan', 'sqPlanTags', 'sqTargets', 'sqChanges', 'sqApply', 'sqRestore', 'rateAmount'].map(grab).join(';\n') + ';\n' + consts +
  ';globalThis.sq={sqTag,sqSame,sqTargets,sqChanges,sqApply,sqRestore};');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', JSON.stringify(info === undefined ? '' : info).slice(0, 300)); } };
const tag = sqTag, same = sqSame;

check('tag 40HC', tag('40HC') === '40HC'); check('tag per 40\'HC', tag("per 40'HC") === '40HC'); check('tag 40 HQ', tag('40 HQ') === '40HC');
check('tag 20GP', tag('20GP') === '20GP'); check('tag BL', tag('BL') === ''); check('tag CBM', tag('CBM') === '');
check('40FT ~ 40HC', same('40FT', '40HC')); check('40HC !~ 20GP', !same('40HC', '20GP')); check('20GP DG !~ 20GP', !same('20GP DG', '20GP'));

const bid = (rate, qty, uom) => ({ rate: String(rate), qty: String(qty), uom, fx: '1' });
const sup = (id, name, n) => ({ id, name, equipmentPlan: [{ qty: String(n), type: '40HC' }] });
function quote() {
  return { meta: {}, suppliers: [sup('a', 'A', 12), sup('b', 'B', 10), sup('c', 'C', 7)], sections: [{ id: 's', name: 'Charges', rows: [
    { id: 'f', name: 'Ocean freight', bids: { a: bid(900, 12, '40HC'), b: bid(950, 10, '40HC'), c: bid(1000, 7, "40'HC") } },
    { id: 't', name: 'THC', bids: { a: bid(650, 12, 'CONT'), b: bid(640, 10, 'UNIT'), c: bid(700, 7, 'per container') } },
    { id: 'h', name: 'Haulage', bids: { a: bid(450, 12, 'TRIP'), b: bid(480, 10, 'TRIP'), c: bid(500, 1, 'TRIP') } },
    { id: 'bl', name: 'Bill of lading', bids: { a: bid(150, 1, 'BL'), b: bid(120, 1, 'SET'), c: bid(100, 1, 'per BL') } },
    { id: 'v', name: 'Survey', bids: { a: bid(5, 40, 'CBM'), b: bid(6, 40, 'CBM'), c: bid(5, 40, 'M3') } },
    { id: 'x', name: 'Seal', bids: { a: bid(20, 12, 'PCS'), b: { rate: '', qty: '', uom: '', notApplicable: true }, c: bid(25, 7, 'PCS') } },
  ] }] };
}
const q = quote();
const t = sqTargets(q);
check('one type', t.length === 1 && t[0].tag === '40HC', t);
check('default = middle quote 10', t[0].qty === 10, t);
check('quoted per supplier kept', t[0].quoted.a === 12 && t[0].quoted.b === 10 && t[0].quoted.c === 7, t[0].quoted);
const { changes, check: chk } = sqApply(q, t);
const qty = (row, s) => q.sections[0].rows.find(r => r.id === row).bids[s].qty;
check('freight A 12→10', qty('f', 'a') === '10'); check('freight C 7→10', qty('f', 'c') === '10'); check('freight B stays 10', qty('f', 'b') === '10');
check('THC per container', qty('t', 'a') === '10' && qty('t', 'b') === '10' && qty('t', 'c') === '10');
check('trip = one per container (qty matched plan)', qty('h', 'a') === '10' && qty('h', 'b') === '10');
check('trip qty 1 for 7 containers: left alone, flagged', qty('h', 'c') === '1' && chk.some(c => c.rowId === 'h' && c.sid === 'c'), chk);
check('BL / set untouched', qty('bl', 'a') === '1' && qty('bl', 'b') === '1' && qty('bl', 'c') === '1');
check('CBM untouched', qty('v', 'a') === '40' && qty('v', 'c') === '40');
check('PCS = each supplier\'s count on 2 suppliers: per container', qty('x', 'a') === '10' && qty('x', 'c') === '10', chk);
check('quoted qty kept for audit', q.sections[0].rows[0].bids.a.quotedQty === '12' && q.sections[0].rows[0].bids.c.quotedQty === '7');
check('plan shows 10, quoted plan kept', q.suppliers[0].equipmentPlan[0].qty === '10' && q.suppliers[0].quotedEquipmentPlan[0].qty === '12');
check('meta remembers', q.meta.sameQty && q.meta.sameQty.plan[0].qty === '10');
// fair totals: (rate × 10) for freight/THC/haulage, BL as quoted
const total = s => q.sections[0].rows.reduce((a, r) => { const b = r.bids[s]; return b && !b.notApplicable && b.rate ? a + Number(b.rate) * Number(b.qty) : a; }, 0);
check('A total at 10', total('a') === 900 * 10 + 650 * 10 + 450 * 10 + 150 + 200 + 20 * 10, total('a'));
check('C total at 10', total('c') === 1000 * 10 + 700 * 10 + 500 * 1 + 100 + 200 + 25 * 10, total('c'));
// a new count uses what was quoted, not the previous comparison
const t2 = sqTargets(q); check('saved count reused', t2[0].qty === 10 && t2[0].quoted.a === 12, t2);
t2[0].qty = 8; sqApply(q, t2);
check('change to 8', qty('f', 'a') === '8' && q.sections[0].rows[0].bids.a.quotedQty === '12');
const n = sqRestore(q);
check('restore lines', n >= 6, n);
check('restored as quoted', qty('f', 'a') === '12' && qty('f', 'c') === '7' && qty('t', 'b') === '10' && !('quotedQty' in q.sections[0].rows[0].bids.a));
check('plan restored', q.suppliers[0].equipmentPlan[0].qty === '12' && !q.suppliers[0].quotedEquipmentPlan && !q.meta.sameQty);

// mixed plan: 2 × 20GP + 12 × 40HC vs 2 × 20GP + 10 × 40HC; a generic "UNIT" line is ambiguous with two types
const m = { meta: {}, suppliers: [{ id: 'a', equipmentPlan: [{ qty: '2', type: '20GP' }, { qty: '12', type: '40HC' }] }, { id: 'b', equipmentPlan: [{ qty: '2', type: '20 GP' }, { qty: '10', type: '40 HQ' }] }],
  sections: [{ rows: [{ id: 'f20', bids: { a: bid(500, 2, '20GP'), b: bid(520, 2, '20GP') } }, { id: 'f40', bids: { a: bid(900, 12, '40HC'), b: bid(950, 10, '40HQ') } },
    { id: 'u', bids: { a: bid(60, 12, 'UNIT'), b: bid(60, 14, 'UNIT') } }, { id: 'u2', bids: { a: bid(30, 7, 'UNIT'), b: bid(30, 7, 'UNIT') } }] }] };
const mt = sqTargets(m);
check('two types', mt.length === 2 && mt.find(x => x.tag === '20GP') && mt.find(x => x.tag === '40HC'), mt);
mt.find(x => x.tag === '40HC').qty = 10;
const mr = sqApply(m, mt);
const mq = (row, s) => m.sections[0].rows.find(r => r.id === row).bids[s].qty;
check('20GP stays 2', mq('f20', 'a') === '2'); check('40HC A → 10', mq('f40', 'a') === '10');
check('UNIT = 12 matches the 40HC plan → 10', mq('u', 'a') === '10');
check('UNIT 7 with two types: flagged', mq('u2', 'a') === '7' && mr.check.some(c => c.rowId === 'u2'), mr.check);

// no plan typed: the container lines themselves give the types and counts
const np = { meta: {}, suppliers: [{ id: 'a', equipmentPlan: [] }, { id: 'b', equipmentPlan: [] }], sections: [{ rows: [
  { id: 'f', bids: { a: bid(900, 12, '40HC'), b: bid(950, 7, '40HC') } }, { id: 't', bids: { a: bid(600, 12, '40HC'), b: bid(640, 7, '40HC') } }] }] };
const npt = sqTargets(np);
check('types from lines', npt.length === 1 && npt[0].quoted.a === 12 && npt[0].quoted.b === 7, npt);
npt[0].qty = 10; sqApply(np, npt);
check('lines unified without a plan', np.sections[0].rows.every(r => r.bids.a.qty === '10' && r.bids.b.qty === '10'));
check('not applicable untouched', !sqChanges(quote(), sqTargets(quote())).changes.some(c => c.rowId === 'x' && c.sid === 'b'));

// a lone unclear line equal to the plan count is never guessed
const lone = quote(); lone.sections[0].rows.find(r => r.id === 'x').bids.c = bid(25, 1, 'PCS');
const lr = sqChanges(lone, sqTargets(lone));
check('lone PCS line flagged, not changed', !lr.changes.some(c => c.rowId === 'x') && lr.check.some(c => c.rowId === 'x' && c.sid === 'a'), lr);
// not only 40HC: 20FT boxes, 40HC boxes and 20-ton lorries in one quotation, each compared at its own count
check('tag 20FT', tag("20'") === '20FT' && tag('20 FT') === '20FT'); check('tag 20T', tag('20T') === '20T' && tag('20 TON LORRY') === '20T' && tag('20 tonne truck') === '20T');
check('tag 50T crane', tag('50T CRANE') === '50T CRANE'); check('tag low loader', tag('Low loader') === 'LOW LOADER'); check('tag lorry crane', tag('lorry crane') === 'LORRY CRANE');
check('20T lorry is not a 20FT box', !same('20T', '20FT') && !same('20FT', '20T')); check('20FT ~ 20GP', same('20FT', '20GP')); check('20T !~ 20T CRANE', !same('20T', '20T CRANE'));
check('TON alone is cargo', tag('TON') === '' && tag('MT') === '');
const mx = { meta: {}, suppliers: [
  { id: 'a', equipmentPlan: [{ qty: '4', type: '20FT' }, { qty: '12', type: '40HC' }, { qty: '3', type: '20T lorry' }] },
  { id: 'b', equipmentPlan: [{ qty: '6', type: '20GP' }, { qty: '10', type: '40HQ' }, { qty: '2', type: '20 TON LORRY' }] },
  { id: 'c', equipmentPlan: [{ qty: '5', type: "20'" }, { qty: '7', type: '40HC' }, { qty: '4', type: '20T' }] }],
  sections: [{ rows: [
    { id: 'o20', bids: { a: bid(500, 4, '20FT'), b: bid(520, 6, '20GP'), c: bid(510, 5, "20'") } },
    { id: 'o40', bids: { a: bid(900, 12, '40HC'), b: bid(950, 10, '40HC'), c: bid(1000, 7, '40HC') } },
    { id: 'l20', bids: { a: bid(800, 3, '20T'), b: bid(850, 2, '20T LORRY'), c: bid(780, 4, '20 TON') } },
    { id: 'tr', bids: { a: bid(300, 3, 'TRIP'), b: bid(320, 2, 'TRIP'), c: bid(310, 4, 'TRIP') } },
    { id: 'bl', bids: { a: bid(150, 1, 'BL'), b: bid(150, 1, 'BL'), c: bid(150, 1, 'BL') } }] }] };
const mxt = sqTargets(mx);
check('three types found', mxt.length === 3 && ['20GP', '40HC', '20T'].every(k => mxt.some(x => same(x.tag, k) || x.tag === k)), mxt.map(x => x.tag + ':' + JSON.stringify(x.quoted)));
const t20 = mxt.find(x => same(x.tag, '20GP')), t40 = mxt.find(x => x.tag === '40HC'), tl = mxt.find(x => x.tag === '20T');
check('20FT counts 4/6/5 → 5', t20.qty === 5 && t20.quoted.a === 4 && t20.quoted.b === 6 && t20.quoted.c === 5, t20);
check('lorries 3/2/4 → 3', tl.qty === 3 && tl.quoted.b === 2, tl);
sqApply(mx, mxt);
const xq = (row, s) => mx.sections[0].rows.find(r => r.id === row).bids[s].qty;
check('20FT lines → 5', ['a', 'b', 'c'].every(s => xq('o20', s) === '5'));
check('40HC lines → 10', ['a', 'b', 'c'].every(s => xq('o40', s) === '10'));
check('20T lorry lines → 3', ['a', 'b', 'c'].every(s => xq('l20', s) === '3'));
check('trips follow the lorry count → 3', ['a', 'b', 'c'].every(s => xq('tr', s) === '3'));
check('BL stays 1', ['a', 'b', 'c'].every(s => xq('bl', s) === '1'));
check('plans show the common counts', mx.suppliers[1].equipmentPlan.map(e => e.qty).join() === '5,10,3' && mx.suppliers[1].quotedEquipmentPlan.map(e => e.qty).join() === '6,10,2');
// page wiring
const html = require('fs').readFileSync(R + 'web/quotation_workbench.html', 'utf8');
check('panel on the page', html.includes('id="sameQtyPanel"'));
check('restore button', src.includes('Restore as quoted') && src.includes('data-sq-restore'));
const py = require('fs').readFileSync(R + 'backend/quotation_board.py', 'utf8');
check('server checks the quoted plan too', py.includes("supplier.get('quotedEquipmentPlan',[])"));

console.log(`test_v1c27_same_qty: ${pass} passed, ${fail} failed`);
if (fail) process.exit(1);
