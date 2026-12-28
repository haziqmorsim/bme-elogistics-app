/* 1D26 · Start a job: every quotation priced for as many containers or trips; the containers go into the job; QTY that differs is said. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web') + '/', read = f => fs.readFileSync(W + f, 'utf8'), J = JSON.stringify;
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : J(i)).slice(0, 700)); } };
global.window = global; global.document = { createElement: () => ({}), head: { appendChild() {} } }; global.localStorage = { getItem: () => null, setItem() {} };
for (const f of ['bm_lorry.js', 'fee_names.js', 'quote_aligner.js', 'quote_record_calc.js', 'job_lorry_pick.js']) require(W + f);
const LP = window.BMJobLorryPick, T = LP._test, S = T.S, C = window.BMQuoteCalc, day = d => { const x = new Date(); x.setDate(x.getDate() + d); return x.toISOString().slice(0, 10); };
const base = { origin: 'PORT A', destination: 'TOWN B', validUntil: day(60), state: 'Valid', reviews: [] }, fee = (type, rate, uom, qty) => ({ type, rate, uom, qty });
const recs = [{ ...base, id: 'a', recordNo: 'QR-A', supplier: 'Alpha Example', mode: 'FCL', lines: [fee('Ocean freight 40HC', 2000, 'CONT', 2), fee('Seal', 12, 'UNIT', 2), fee('B/L fee', 180, 'BL')] },
  { ...base, id: 'b', recordNo: 'QR-B', supplier: 'Beta Example', mode: 'FCL', lines: [fee('Ocean freight 40HC', 2100, 'CONT'), fee('B/L fee', 150, 'BL')] },
  { ...base, id: 'c', recordNo: 'QR-C', supplier: 'Gamma Example', mode: 'LCL', cargo: { cbm: 2 }, lines: [fee('Ocean freight', 90, 'CBM')] }, { ...base, id: 'd', recordNo: 'QR-D', supplier: 'Delta Example', mode: 'LCL', cargo: { cbm: 9 }, lines: [fee('Ocean freight', 60, 'CBM')] }];
global.fetch = async u => ({ ok: true, status: 200, json: async () => /lorry-quotes/.test(u) ? { quotes: [] } : { records: recs } });
const job = cx => LP.update({ origin: 'PORT A', destination: 'TOWN B', kind: '', cbm: '', weight: '', trips: '', conts: '', ...cx }), tot = () => Object.fromEntries(LP.wholeRows().filter(w => !w.off).map(w => [w.r.id, w.e.total]));
(async () => {
  await LP.load(true); job({}); S.load = '40HC';
  check('two papers, for 2 containers and for 1: both for one', J(tot()) === J({ b: 2250, a: 2192 }) || tot().a === 2192 && tot().b === 2250, tot());
  let h = (LP.wholeRows(), T.wholeHtml()); check('… said above the list, one more and one less', /How many/.test(h) && /<b>1 container<\/b>/.test(h) && /data-lqp-many="-1"[^>]*disabled/.test(h) && /Lowest/.test(h), h.slice(0, 900));
  S.whole = new Set(['a']); check('the one ticked is for 2: every one for 2, its seals too', tot().a === 4204 && tot().b === 4350, tot());
  S.n = 5; check('5 chosen: the seals follow the containers', tot().a === 10240 && tot().b === 10650, tot());
  S.wholeBy = 'fee'; S.whole = new Set(['a', 'b']); let ch = LP.chosen(); const q = ch.suppliers.map(s => s.cells.filter(c => c.rate != null).map(c => c.qty).join('/'));
  check('into the job with that QTY, and as its equipment', q.sort().join() === '5/1,5/5/1' && J(ch.equip) === J([{ type: '40HC', qty: '5' }]), [q, ch.equip]);
  job({ conts: '3', equip: [{ type: '40HC', qty: '3' }] }); check('the job says 3: it is 3, and nothing to choose', tot().b === 6450 && !/How many/.test((LP.wholeRows(), T.wholeHtml())) && LP.chosen().equip === null, tot());
  S.whole = new Set(); S.load = 'LCL'; job({}); h = (LP.wholeRows(), T.wholeHtml()); check('LCL without the CBM: each for its own cargo, none is called the lowest', J(Object.values(tot()).sort()) === J([180, 540].map(Number)) && !/lqp-low/.test(h) && /Type the CBM/.test(h), [tot(), h.slice(0, 300)]);
  job({ cbm: '4' }); check('… with it: the lowest is', /lqp-low/.test((LP.wholeRows(), T.wholeHtml())) && tot().d === 240, tot());
  LP.reset(); check('a new job starts at none chosen', S.n === 0 && S.many === null);

  LP.want({ load: '40HC', n: 2, ids: ['a', 'zz', 'b'] }); job({}); T.tickWanted(); check('1D27: from Quote Data with the load, how many and the quotations compared there', J([...S.whole]) === J(['a', 'b']) && S.load === '40HC' && tot().a === 4204 && tot().b === 4350 && S.want === null, [[...S.whole], S.load, tot()]);
  LP.reset(); T.tickWanted(); check('… once: a new job after it is empty', !S.whole.size && !S.load && S.n === 0);

  /* the open job */
  const wb = read('quotation_workbench.js'), grab = n => { const i = wb.indexOf('function ' + n + '('); let d = 0; for (let k = wb.indexOf('{', wb.indexOf(')', i)); k < wb.length; k++) { if (wb[k] === '{') d++; else if (wb[k] === '}' && !--d) return wb.slice(i, k + 1); } };
  const jc = (plans, r) => vm.runInNewContext(grab('qsNorm') + grab('qaFeeShips') + grab('qaJobConts') + ';qaJobConts', { window: { BMQuoteCalc: C }, doc: { suppliers: plans.map(([name, equipmentPlan]) => ({ name, equipmentPlan })) } })(r);
  check('Map supplier quote: the containers of the job, of the quotation\'s size', jc([['X', [{ type: '40HC', qty: '2' }, { type: '20GP', qty: '3' }]]], { ...recs[1], load: '40HC' }) === 2 && jc([['X', [{ type: '40HC', qty: '2' }, { type: '20GP', qty: '3' }]]], { ...recs[1], load: '20FT+40HC' }) === 5 && jc([['X', []], ['Beta Example', [{ type: '40GP', qty: '4' }]]], { supplier: 'Beta Example', load: '40FT', lines: [] }) === 4 && jc([['X', []]], recs[1]) === null);
  const ships = rows => vm.runInNewContext(grab('qsNorm') + grab('qaFeeShips') + grab('qaJobLoad') + ';({s:qaFeeShips(),l:qaJobLoad({supplier:"A",lines:[]},["20FT","40FT","40HC"])})', { window: { BMQuoteCalc: C }, doc: { suppliers: [{ name: 'A' }], sections: [{ rows: rows.map(([name, uom, qty]) => ({ name, bids: { a: { uom, qty } } })) }] } });
  let sh = ships([['Ocean freight 40HC', 'CONT', '2'], ['Customs clearance', 'SET', '1'], ['40ft trailer to site', 'TRIP', '3']]);
  check('no equipment in the job: its fees say 2 x 40HC, so the 40HC price of the paper is used', J(sh.s) === J([{ type: '40HC', qty: 2 }]) && sh.l === '40HC', sh);
  check('the trailer alone is a lorry, not a 40ft container', J(ships([['40ft trailer to site', 'TRIP', '3']]).s) === J([{ type: '40ft trailer to site', qty: 3 }]));
  check('Map supplier quote: how sure the match is stands under the fee row, no column that is cut off', !/<th>Match<\/th>/.test(wb) && /<\/select><div class="qa-kind">/.test(wb) && /colspan="6"><b>Pick a quote/.test(wb));
  const only = totals => vm.runInNewContext(grab('totOnly') + ';totOnly()', { doc: { suppliers: totals }, tot: v => v });
  check('one supplier with every fee, another with some: not "Lowest"', only([{ priced: 5, missing: 0 }, { priced: 4, missing: 1 }]) === true && only([{ priced: 5, missing: 0 }, { priced: 5, missing: 0 }]) === false && only([{ priced: 5, missing: 0 }, { priced: 0, missing: 5 }]) === false && /xl-only::before\{content:"Every fee priced/.test(read('quotation_fullscreen.css')));
  check('QTY that is not the same is said under the table, with the way out', /qtyNoteRender\(\);/.test(wb) && /sqfQtyDiffers\(r\)&&!sqfUnitsDiffer\(r\)/.test(grab('qtyNoteRender')) && /qxOpenSameQty\(\)/.test(grab('qtyNoteRender')));
  check('AI Verification: what is ticked on the left counts', /pagesReviewed:|e\.target\.id==='pagesReviewed'/.test(read('invoice_verification.js')));
  console.log(`test_v1d26: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
})();
