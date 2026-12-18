// 1C87: Quote records — what a quotation comes to when it says things without a line of their own: a price for several
// ("2 x 40HC"), a percentage of other fees ("BAF 12% of the ocean freight"), fees included or free, a discount, and the
// kind of each fee (synthetic names only)
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..', '..');
const W = {}; W.window = W; const ctx = vm.createContext(W);
for (const f of ['fee_names.js', 'quote_aligner.js', 'quote_record_calc.js']) vm.runInContext(fs.readFileSync(path.join(ROOT, 'web', f), 'utf8'), ctx);
const C = W.BMQuoteCalc;
let P = 0, F = 0; const check = (n, ok, i = '') => { ok ? P++ : (F++, console.log('FAIL', n, '<-', String(i).slice(0, 400))); };
const J = JSON.stringify;

// the quotation's own quantities
const fcl = { id: 'r1', sstPercent: 0, cargo: {}, lines: [
  { type: 'Ocean freight', rate: 1450, uom: 'CONT', qty: 2, currency: 'USD', fx: 4.4 },
  { type: 'BAF', rate: 12, uom: '%', pctOf: 'freight' },
  { type: 'THC', rate: 650, uom: 'CONT', qty: 2 },
  { type: 'D/O fee', rate: 220, uom: 'BL' },
  { type: 'Documentation', rate: null, cond: 'incl' },
  { type: 'Insurance', rate: 0.35, uom: '%', pctOf: 'value', cond: 'if' }] };
const own = C.cargoOf(fcl);
check('cargoOf: as many containers as the quotation priced, and its own record', own.conts === 2 && own.trips === 1 && own.own === 'r1', J(own));
const e = C.estimate(fcl, own);
const amt = t => e.sections.flatMap(s => s.rows).find(r => r.line.type === t);
check('2 x 40HC: the ocean freight for two, in ringgit', amt('Ocean freight').amount === 12760, amt('Ocean freight').amount);
check('BAF 12% of the ocean freight (and only of the freight)', amt('BAF').amount === 1531.2 && amt('BAF').base === 12760, J(amt('BAF')));
check('a fee per B/L without a printed quantity is once', amt('D/O fee').amount === 220);
check('included and if-incurred fees are not counted', !amt('Documentation').counted && !amt('Insurance').counted);
check('the whole quotation', e.fees === 15811.2 && e.total === 15811.2, e.fees);
// another quotation compared for the same cargo: as many containers, not its printed quantities
const other = { id: 'r2', lines: [{ type: 'Ocean freight', rate: 3000, uom: 'CONT', qty: 3 }, { type: 'THC', rate: 600, uom: 'CONT' }] };
const e2 = C.estimate(other, own);
check('another quotation on this cargo: two containers each, its own "3" left aside', e2.fees === 7200, e2.fees);
check('the same quotation on its own cargo uses its "3"', C.estimate(other).fees === 9600, C.estimate(other).fees);
// a cargo typed for a job (no record): the job's trips
check('a job of 3 trips: per-trip fees x 3', C.estimate({ lines: [{ type: 'Lorry 10T', rate: 500, uom: 'TRIP', qty: 2 }] }, { trips: 3 }).fees === 1500);
check('on its own a fee without a printed quantity is once, even when another fee says 4', C.estimate({ lines: [{ type: 'Flatbed', rate: 100, uom: 'TRIP', qty: 4 }, { type: 'Lowbed', rate: 300, uom: 'TRIP' }] }).fees === 700);
// percentages of all the fees; of the cargo value (not counted)
const pAll = { lines: [{ type: 'Freight', rate: 1000, uom: 'LOT' }, { type: 'Haulage', rate: 500, uom: 'TRIP' }, { type: 'Fuel surcharge', rate: 10, uom: '%', pctOf: 'all' }] };
check('10% of all the fees', C.estimate(pAll).fees === 1650, C.estimate(pAll).fees);
check('pctOn: freight by default, all, value', C.pctOn({}) === 'freight' && C.pctOn({ pctOf: 'all' }) === 'all' && C.pctOn({ pctOf: 'value' }) === 'value');
const pVal = { lines: [{ type: 'Freight', rate: 1000, uom: 'LOT' }, { type: 'Insurance', rate: 0.5, uom: '%', pctOf: 'value' }] };
const ev = C.estimate(pVal);
check('a percentage of the cargo value is not counted (the value is not known) and is said as missing', ev.fees === 1000 && ev.missing === 1, J([ev.fees, ev.missing]));
// a discount
const disc = { sstPercent: 8, lines: [{ type: 'Low loader', rate: 2300, uom: 'TRIP', qty: 2, sst: true }, { type: 'Special discount', rate: -600, uom: 'LOT', min: 100, sst: true }] };
const ed = C.estimate(disc);
check('a discount takes off its amount (no minimum)', ed.fees === 4000 && ed.sst === 320, J([ed.fees, ed.sst]));
// what is included
const inc = { lines: [{ type: 'All-in rate', rate: 4850, uom: 'CONT', incl: ['THC at both ends', 'B/L fee', 'Haulage to site'] }, { type: 'Seal', cond: 'incl' }, { type: 'Fumigation', rate: 180, cond: 'if', incl: ['Certificate'] }] };
const ik = C.includedKinds(inc);
check('included kinds: from the includes of a price and from fees marked included (not from if-incurred fees)', ik.has('port') && ik.has('docs') && ik.has('haul') && ik.size === 3, J([...ik]));
// kinds
const k = l => C.bucketOf(l);
check('a kind set on the fee wins', k({ type: 'THC', kind: 'other' }) === 'other');
check('dotted names: T.H.C. is port, D.O. docs', k({ type: 'T.H.C.' }) === 'port' && k({ type: 'D.O. fee' }) === 'docs', [k({ type: 'T.H.C.' }), k({ type: 'D.O. fee' })].join());
check('a container size on a land quotation is the haulage, else the freight', C.bucketOf({ type: '40HC', uom: 'CONT' }, { mode: 'Land' }) === 'haul' && C.bucketOf({ type: '40HC', uom: 'CONT' }, { mode: 'FCL' }) === 'freight');
check('Malay: pengangkutan lori, upah kastam, caj pengendalian, tambang, insurans', k({ type: 'Caj pengangkutan lori 10 tan' }) === 'haul' && k({ type: 'Upah kastam' }) === 'docs'
  && k({ type: 'Caj pengendalian' }) === 'port' && k({ type: 'Tambang laut' }) === 'freight' && k({ type: 'Insurans kargo' }) === 'other');
check('a discount is an other fee', k({ type: 'Special discount' }) === 'other');
check('condition words', C.condWord('incl') === 'Included' && C.condWord('if') === 'If incurred');
// a charge written only in their terms that every shipment pays: counted here, their printed total may leave it out
const tr = { quotedTotal: { total: 1200 }, sstPercent: 0, lines: [{ type: 'Haulage', rate: 1200, uom: 'TRIP' }, { type: 'Handling fee', rate: 25, uom: 'SHPT', from: 'terms' }] };
const te = C.estimate(tr, C.cargoOf(tr));
check('a charge from the terms: counted, and their total without it still checks out', te.total === 1225 && te.check.ok && te.check.terms === 25, J(te.check));
const tr2 = { ...tr, lines: [tr.lines[0], { ...tr.lines[1], from: '' }] };
check('the same fee in the table: their total is RM 25 less — not the same', !C.estimate(tr2, C.cargoOf(tr2)).check.ok);
console.log(`${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
