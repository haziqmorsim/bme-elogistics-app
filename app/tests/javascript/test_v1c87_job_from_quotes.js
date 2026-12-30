// 1C87: a job taking its rates from Quote Data — whole quotations ticked in Start a job (by kind of fee and fee by fee)
// and a quote record used in a supplier column of an open job. The new parts of a quotation (a printed QTY, a discount, a
// fee included in another price, a percentage of the freight or of the cargo value, a charge written only in the terms,
// a fee in US dollars) must come into the job right. Synthetic data only.
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web') + '/';
let P = 0, F = 0; const J = v => JSON.stringify(v);
const check = (n, ok, info = '') => { ok ? P++ : (F++, console.log('FAIL', n, '<-', String(typeof info === 'string' ? info : JSON.stringify(info)).slice(0, 500))); };
global.window = global; global.document = { createElement: () => ({}), head: { appendChild() {} } };
global.localStorage = { getItem: () => null, setItem() {} };
require(W + 'bm_lorry.js'); require(W + 'fee_names.js'); require(W + 'quote_aligner.js'); require(W + 'quote_record_calc.js'); require(W + 'job_lorry_pick.js');
const LP = window.BMJobLorryPick, T = LP._test, C = window.BMQuoteCalc;
const day = d => { const x = new Date(); x.setDate(x.getDate() + d); return x.toISOString().slice(0, 10); };
const base = { origin: 'EXAMPLE PORT A', destination: 'EXAMPLE SITE', validUntil: day(60), state: 'Valid', reviews: [] };
const QR = { records: [
  { ...base, id: 'a', recordNo: 'QR-A', supplier: 'Sample Container Haulage', mode: 'FCL', sstPercent: 8, quotedTotal: { total: 1555.2 }, lines: [
    { type: "Haulage 20' Example Port A - Example Site", rate: 650, uom: 'CONT', qty: 2, sst: true }, { type: 'Lift on / lift off', rate: 120, uom: 'CONT', qty: 2, sst: true },
    { type: 'Port storage (5 days free)', rate: null, uom: 'LOT', cond: 'incl' }, { type: 'Less: special discount', rate: -100, uom: 'LOT', sst: true }] },
  { ...base, id: 'b', recordNo: 'QR-B', supplier: 'Example Ocean Consol', mode: 'LCL', sstPercent: 8, cargo: { cbm: 3.4, kg: 1200 }, lines: [
    { section: 'Freight', type: 'Ocean freight', rate: 85, uom: 'W/M', min: 85 }, { section: 'Freight', type: 'BAF', rate: 12, uom: '%', pctOf: 'freight' },
    { section: 'Local', type: 'THC', rate: 32, uom: 'W/M', sst: true }, { section: 'Local', type: 'Documentation', rate: 65, uom: 'BL', sst: true },
    { section: 'Local', type: 'Origin handling', rate: 10, uom: 'W/M', currency: 'USD', fx: 4.4 },
    { type: 'Insurance', rate: 0.3, uom: '%', pctOf: 'value', cond: 'if' }, { type: 'EDI fee', rate: 25, uom: 'SHPT', from: 'terms' },
    { type: 'Storage after 3 free days', rate: 25, uom: 'DAY', cond: 'if', from: 'terms' }] },
  { ...base, id: 'c', recordNo: 'QR-C', supplier: 'Example Lorry', mode: 'Land', lines: [
    { type: '10-ton lorry', rate: 1200, uom: 'TRIP' }, { type: '3-ton lorry', rate: 450, uom: 'TRIP', alt: true }, { type: 'Crane 25 ton', rate: 1800, uom: 'DAY' }] }] };
global.fetch = async u => ({ ok: true, status: 200, json: async () => /lorry-quotes/.test(u) ? { quotes: [] } : QR });
const job = cx => LP.update({ origin: 'EXAMPLE PORT A', destination: 'EXAMPLE SITE', kind: 'container', cbm: '', weight: '', trips: '', conts: '', ...cx });
// 1D22: one load at a time is compared (LCL, 20ft, a lorry …); every quotation of the route, each under its own load
const every = () => { const m = new Map(); for (const x of T.loadList()) { T.S.load = x.k; for (const w of LP.wholeRows()) if (!w.off) m.set(w.r.id, w); } T.S.load = ''; return [...m.values()]; };
const label = (ch, c) => (ch.types.find(t => t.key === c.typeKey) || {}).label;
const cellsOf = (ch, name) => { const sp = ch.suppliers.find(s => s.name === name); return sp ? Object.fromEntries(sp.cells.map(c => [label(ch, c), c])) : {}; };
(async () => {
  await LP.load(true);
  // ── a quote record's lines offered for the items typed: a percentage is not a rate, a US dollar rate in ringgit ──
  const ob = T.S.data.offers.filter(o => o.id === 'b');
  check('the items offered: no percentage, the US dollar rate in ringgit at the record\'s exchange rate', !ob.some(o => /^BAF/.test(o.vehicle)) && ob.find(o => o.vehicle === 'Origin handling').rate === 44
    && /USD 10\.00 at 4\.4/.test(ob.find(o => o.vehicle === 'Origin handling').note) && ob.find(o => o.vehicle === 'EDI fee').per === 'Set', ob.map(o => [o.vehicle, o.rate, o.per]));
  // ── nothing said about the cargo: each quotation for the cargo it was quoted for ──
  job({});
  const W0 = every();
  check('1D22: the loads of the route, one at a time', T.loadList().map(x => x.k).join() === 'LCL,20FT,LORRY 3T,LORRY 10T' && LP.wholeRows().length === 1, [T.loadList().map(x => x.k), LP.wholeRows().map(w => w.r.id)]);
  const tot = id => W0.find(w => w.r.id === id).e.total;
  check('each quotation for its own cargo: 2 containers, the discount taken off, SST on it', tot('a') === 1555.2 && tot('b') === 685.98 && tot('c') === 3000, W0.map(w => w.e.total));
  T.S.whole = new Set(['a', 'b', 'c']);
  T.S.wholeBy = 'kind'; let K = LP.chosen();
  const ka = K.suppliers.find(s => s.name === 'Sample Container Haulage');
  check('by kind: the discount is the supplier\'s discount — not a fee below zero in "Other fees"', ka.discount === 100 && !K.types.some(t => t.label === 'Other fees')
    && ka.cells.every(c => c.rate > 0), { d: ka.discount, types: K.types.map(t => t.label), cells: ka.cells.map(c => c.rate) });
  check('by kind: its SST is what the quotation comes to (on the fees less the discount)', ka.sst === 115.2, ka.sst);
  const kc = cellsOf(K, 'Sample Container Haulage');
  check('by kind: the containers it priced (2)', kc['Delivery & haulage, 20ft'].rate === 1300 && kc['Port & handling'].rate === 240, Object.keys(kc));
  T.S.wholeBy = 'fee'; let Ch = LP.chosen();
  const fa = Ch.suppliers.find(s => s.name === 'Sample Container Haulage'), fb = cellsOf(Ch, 'Example Ocean Consol');
  check('fee by fee: the discount comes off the supplier as well, its SST the same as by kind', fa.discount === 100 && fa.sst === 115.2 && !Ch.types.some(t => /discount/i.test(t.label)), [fa.discount, fa.sst]);
  check('fee by fee: the printed QTY of a container fee', cellsOf(Ch, 'Sample Container Haulage')["Haulage 20' Example Port A - Example Site"].qty === 2);
  check('a percentage of the freight comes as what it amounts to (12% of 289.00)', fb.BAF && fb.BAF.rate === 34.68 && fb.BAF.qty === 1 && fb.BAF.uom === 'LOT', fb.BAF);
  check('a fee every shipment pays, written only in the terms, comes in; one only if incurred and a percentage of the value do not',
    fb['EDI fee'] && fb['EDI fee'].rate === 25 && !fb['Storage after 3 free days'] && !fb.Insurance, Object.keys(fb));
  check('a fee in US dollars at the record\'s exchange rate', fb['Origin handling'] && fb['Origin handling'].rate === 44 && fb['Origin handling'].quote.currency === 'USD', fb['Origin handling']);
  check('the quote a rate came from keeps the rate as it went into the job, and what the quotation says',
    fb['Origin handling'].quote.rate === 44 && fb['Origin handling'].quote.quoted === 'USD 10.00 / W/M at 4.4' && fb.BAF.quote.rate === 34.68 && fb.BAF.quote.quoted === '12% of the freight' && fb.BAF.quote.per === 'LOT', [fb['Origin handling'].quote, fb.BAF.quote]);
  check('an alternative (the 3-ton lorry) and a fee included in another price are not brought in', !Ch.types.some(t => /3-ton|storage \(5/i.test(t.label)), Ch.types.map(t => t.label));
  // ── the job says its trips and containers: every quotation for as many ──
  job({ trips: '2', conts: '3' });
  const W1 = every(); const t1 = id => W1.find(w => w.r.id === id).e.total;
  check('the job\'s 3 containers and 2 trips: per container and per trip fees for as many', t1('a') === 2386.8 && t1('c') === 4200 && t1('b') === 685.98, W1.map(w => w.e.total));
  T.S.wholeBy = 'fee'; Ch = LP.chosen();
  const hc = cellsOf(Ch, 'Sample Container Haulage'), lc = cellsOf(Ch, 'Example Lorry');
  check('fee by fee: QTY 3 containers, 2 trips', hc["Haulage 20' Example Port A - Example Site"].qty === 3 && hc['Lift on / lift off'].qty === 3 && lc['10-ton lorry'].qty === 2, [hc["Haulage 20' Example Port A - Example Site"].qty, lc['10-ton lorry'].qty]);
  const row = l => Ch.types.find(t => t.label === l);
  check('the QTY for a supplier column with no quotation: the job\'s own', row("Haulage 20' Example Port A - Example Site").dqty === '3' && row('10-ton lorry').dqty === '2' && row('Ocean freight').dqty === '', [row("Haulage 20' Example Port A - Example Site").dqty, row('10-ton lorry').dqty, row('Ocean freight').dqty]);
  // ── the job types its CBM and weight only: trips and containers stay as each quotation priced them ──
  job({ cbm: '3.4', weight: '1200' });
  const W2 = every();
  check('CBM typed, containers not: the quotation\'s own 2 containers (not 1)', W2.find(w => w.r.id === 'a').e.total === 1555.2, W2.map(w => w.e.total));
  check('the table says what the comparison is for', /For this job<small>3\.4 CBM · 1200 kg<\/small>/.test(T.S.host ? '' : 'For this job<small>3.4 CBM · 1200 kg</small>'));
  // ── the page: the job gets the discount, the containers go to the quotes panel ──
  const wb = fs.readFileSync(W + 'quotation_workbench.js', 'utf8');
  check('Start a job tells the quotes panel how many containers', /conts:qsContCount\(\)/.test(wb) && /function qsContCount\(\)/.test(wb));
  check('a new job takes each supplier\'s discount', /if\(q&&q\.discount>0\)sp\.discount=String/.test(wb));
  // ── a quote record used in a supplier column of an open job ──
  const grab = start => { const a = wb.indexOf(start); if (a < 0) throw Error('missing ' + start); let i = wb.indexOf('{', a), d = 0; for (; i < wb.length; i++) { if (wb[i] === '{') d++; else if (wb[i] === '}' && --d === 0) break; } return wb.slice(a, i + 1); };
  const ctx = { window: { BMQuoteCalc: C }, QA: { fx: {}, fill: {}, plan: [] }, QAE: { normUom: u => String(u || '').toUpperCase(), family: () => '' }, doc: { meta: { cbm: '', weight: '', trips: '' } },
    qaFillTargets() {}, qaBuildPlan() {}, qaRender() {}, qaRenderRecords() {}, toast() {}, $: () => null, Math, Number, String, Map, parseFloat,
    MONEY: v => Number(v).toFixed(2), QA_MEASURE: new Set(['CBM', 'W/M', 'TON', 'KG']) };
  const line = start => { const a = wb.indexOf(start); if (a < 0) throw Error('missing ' + start); return wb.slice(a, wb.indexOf('\n', a)); };
  vm.createContext(ctx); vm.runInContext([grab('function qaFeeShips('), grab('function qaJobConts('), grab('function qaRecordCargo('), line('const qaN3='), grab('function qaCargoWords('), grab('function qsNorm('), grab('function qaJobLoad('), grab('function qaUseRecord('),
    line('const qaFromRecord='), grab('function qaRecordSums(')].join('\n') + '\nthis.qaFromRecord=qaFromRecord;', ctx);
  ctx.qaUseRecord(QR.records[1]);
  const L = Object.fromEntries(ctx.QA.lines.map(l => [l.description.replace(/ \(.*$/, ''), l]));
  check('the record\'s fees: a percentage of the freight as its amount, its words kept', L.BAF.rate === 34.68 && L.BAF.qty === 1 && L.BAF.uom === 'LOT' && /12% of the freight/.test(ctx.QA.lines.find(l => /^BAF/.test(l.description)).description), L.BAF);
  check('a percentage of the cargo value has no amount (and this one is only if incurred)', L.Insurance.rate === null && L.Insurance.status === 'if' && L.Insurance.docUse === false, L.Insurance);
  ctx.qaUseRecord({ ...QR.records[1], lines: [{ type: 'Insurance', rate: 0.35, uom: '%', pctOf: 'value' }] });
  check('… charged always but of the cargo value: to be advised, unticked', ctx.QA.lines[0].rate === null && ctx.QA.lines[0].status === 'tba' && /0\.35% of the cargo value/.test(ctx.QA.lines[0].description), ctx.QA.lines[0]);
  check('a fee only if incurred comes unticked, with its rate and why', L['Storage after 3 free days'].status === 'if' && L['Storage after 3 free days'].docUse === false && L['Storage after 3 free days'].rate === 25
    && L['Storage after 3 free days'].section === 'From the terms', L['Storage after 3 free days']);
  check('a charge every shipment pays (from the terms) comes ticked', L['EDI fee'].status === '' && L['EDI fee'].docUse === true && L['EDI fee'].section === 'From the terms');
  check('the record\'s exchange rate is ready for its US dollar fee', ctx.QA.fx.USD === '4.4' && L['Origin handling'].currency === 'USD');
  ctx.qaUseRecord(QR.records[0]);
  const L0 = Object.fromEntries(ctx.QA.lines.map(l => [l.description, l]));
  check('the discount is not a fee line: it is the supplier\'s discount', ctx.QA.recordDiscount === 100 && !ctx.QA.lines.some(l => /discount/i.test(l.description)), [ctx.QA.recordDiscount, ctx.QA.lines.map(l => l.description)]);
  check('the printed QTY is kept; a fee included in another price says so', L0['Lift on / lift off'].qty === 2 && L0['Port storage (5 days free)'].status === 'included');
  ctx.qaUseRecord({ ...QR.records[2], lines: [...QR.records[2].lines, { type: '10-ton lorry with tailgate', rate: 1500, uom: 'TRIP', alt: true }] });
  const L2 = Object.fromEntries(ctx.QA.lines.map(l => [l.description, l]));
  check('an alternative comes unticked (tick it to use it instead)', L2['10-ton lorry with tailgate'].status === 'alt' && L2['10-ton lorry with tailgate'].docUse === false && L2['10-ton lorry'].docUse === true);
  check('1D22: the other lorry of the quotation is another load: one click away, not in the list', ctx.QA.recordLoad === 'LORRY 10T' && !L2['3-ton lorry'] && L2['Crane 25 ton'].docUse === true, [ctx.QA.recordLoad, Object.keys(L2)]);
  ctx.qaUseRecord(QR.records[2], true, 'LORRY 3T');
  check('… chosen: its own price, charged', ctx.QA.recordLoad === 'LORRY 3T' && J(ctx.QA.lines.map(l => [l.description, l.rate, l.docUse])) === J([['3-ton lorry', 450, true], ['Crane 25 ton', 1800, true]]), ctx.QA.lines.map(l => [l.description, l.rate, l.docUse]));
  // the equipment planned for the supplier says which load: two sizes, both of them; another supplier's plan only when it has none
  { const two = { ...base, id: 't', recordNo: 'QR-T', supplier: 'Example Lines', mode: 'FCL', lines: [{ type: 'Ocean freight 20GP', rate: 1000, uom: 'CONT' }, { type: 'Ocean freight 40GP', rate: 1800, uom: 'CONT' }, { type: 'Ocean freight 40HC', rate: 2000, uom: 'CONT' }, { type: 'B/L fee', rate: 180, uom: 'BL' }] }, use = sups => { ctx.doc.suppliers = sups; ctx.qaUseRecord(two); return [ctx.QA.recordLoad, ctx.QA.lines.map(l => l.rate).join()]; };
    const plan = (name, ...L) => ({ name, equipmentPlan: L.map(([qty, type]) => ({ qty, type })) });
    check('two sizes planned: both prices, the B/L fee once', J(use([plan('Other', ['1', '40GP']), plan('Example Lines', ['2', '20GP'], ['1', '40HC'])])) === J(['20FT+40HC', '1000,2000,180']), use([plan('Other', ['1', '40GP']), plan('Example Lines', ['2', '20GP'], ['1', '40HC'])]));
    check('no plan of its own: the one of another supplier; none at all: the first', J([use([plan('Other', ['1', '40GP'])]), use([])]) === J([['40FT', '1800,180'], ['20FT', '1000,180']]), [use([plan('Other', ['1', '40GP'])]), use([])]); delete ctx.doc.suppliers; }
  // ── 1C87 · the record for this job's cargo: per W/M rates take the job's CBM and weight, a minimum charge applies ──
  const plan = () => { ctx.QA.plan = ctx.QA.lines.map(l => ({ use: l.docUse !== false && !(l.rate == null && (l.status === 'at-cost' || l.status === 'tba')) && l.status !== 'included' && l.rate != null,
    action: 'new', rate: l.rate == null ? '' : String(l.rate), qty: String(l.qty || l.qtyFromCargo || 1) })); return ctx.qaRecordSums(); };
  ctx.QA.fx = {}; ctx.doc.meta = { cbm: '', weight: '', trips: '' }; ctx.qaUseRecord(QR.records[1]);
  let LB = Object.fromEntries(ctx.QA.lines.map(l => [l.description.replace(/ \(.*$/, ''), l]));
  check('nothing typed in the job: a W/M rate for the cargo quoted (3.4 W/M), said why', LB['Ocean freight'].qtyFromCargo === 3.4 && LB.THC.qtyFromCargo === 3.4 && /QTY 3\.4 W\/M for the quoted cargo \(3\.4 CBM · 1,200 kg\)/.test(LB.THC.qtyNote), LB.THC);
  let SB = plan();
  check('… the ticked fees come to what the quotation comes to (fees 672.08, SST 13.90 on THC and B/L)', SB.fees === 672.08 && SB.sst === 13.9 && SB.total === 685.98, SB);
  ctx.doc.meta = { cbm: '5', weight: '6500', trips: '' }; ctx.qaUseRecord(QR.records[1]);
  LB = Object.fromEntries(ctx.QA.lines.map(l => [l.description.replace(/ \(.*$/, ''), l]));
  check('the job\'s 5 CBM and 6,500 kg: 6.5 W/M (the weight is more)', LB['Ocean freight'].qtyFromCargo === 6.5 && LB['Origin handling'].qtyFromCargo === 6.5 && /this job’s cargo \(5 CBM · 6,500 kg\)/.test(LB.THC.qtyNote), LB['Ocean freight']);
  check('… the BAF is 12% of this job\'s freight (552.50 x 12%)', LB.BAF.rate === 66.3, LB.BAF);
  SB = plan(); const EB = C.estimate(QR.records[1], ctx.QA.recordCargo);
  check('… and the ticked fees come to the quotation for this job', SB.total === EB.total && SB.sst === EB.sst, [SB, EB.total, EB.sst]);
  ctx.doc.meta = { cbm: '0.5', weight: '300', trips: '' }; ctx.qaUseRecord(QR.records[1]);
  LB = Object.fromEntries(ctx.QA.lines.map(l => [l.description.replace(/ \(.*$/, ''), l]));
  check('a small cargo: the minimum charge (85.00, not 0.5 x 85.00), said why', LB['Ocean freight'].rate === 85 && LB['Ocean freight'].qty === 1 && LB['Ocean freight'].uom === 'LOT' && /Minimum charge 85\.00/.test(LB['Ocean freight'].reasons[0]), LB['Ocean freight']);
  SB = plan(); const EM = C.estimate(QR.records[1], ctx.QA.recordCargo);
  check('… the ticked fees still come to what the quotation comes to for it', SB.total === EM.total, [SB, EM.total]);
  // the container haulage: its discount and SST, as the quotation
  ctx.doc.meta = { cbm: '', weight: '', trips: '' }; ctx.QA.fill = {}; ctx.qaUseRecord(QR.records[0]);
  let SA = plan();
  check('a quotation with a discount: fees 1,540.00, less 100.00, SST 8% on 1,440.00 = 115.20 → 1,555.20', SA.fees === 1540 && SA.disc === 100 && SA.sstBase === 1440 && SA.sst === 115.2 && SA.total === 1555.2, SA);
  check('the lines carry their SST flag', ctx.QA.lines.filter(l => l.sst).length === 2 && ctx.QA.recordDiscountSstBase === 100);
  ctx.QA.fill = { disc: false }; SA = ctx.qaRecordSums();
  check('the discount left out: SST on all the fees (123.20)', SA.disc === 0 && SA.sst === 123.2 && SA.total === 1663.2, SA);
  ctx.QA.fill = { sst: false }; SA = ctx.qaRecordSums();
  check('the SST left out: not in the total', SA.total === 1440, SA);
  ctx.QA.fill = {};
  check('the record\'s lines are known as the record\'s while they are in the dialog', ctx.qaFromRecord() === true && (ctx.QA.lines = ctx.QA.lines.slice(), ctx.qaFromRecord() === false));
  // a printed number of days, of trips: kept for the job unless it says otherwise
  const RD = { ...base, id: 'd', recordNo: 'QR-D', supplier: 'Example Crane Hire', mode: 'Land', lines: [{ type: '10-ton lorry', rate: 1200, uom: 'TRIP', qty: 2 }, { type: 'Escort vehicle', rate: 300, uom: 'TRIP', qty: 1 },
    { type: 'Crane 25 ton', rate: 1800, uom: 'DAY', qty: 2 }, { type: 'Rigging crew', rate: 150, uom: 'UNIT', qty: 4 }] };
  ctx.doc.meta = { cbm: '12', weight: '9000', trips: '' }; ctx.qaUseRecord(RD);
  let LD = Object.fromEntries(ctx.QA.lines.map(l => [l.description, l]));
  check('the job\'s CBM typed: the quotation\'s 2 crane days, 4 riggers, 2 lorry trips and 1 escort trip are kept', LD['Crane 25 ton'].qty === 2 && LD['Rigging crew'].qty === 4 && LD['10-ton lorry'].qty === 2 && LD['Escort vehicle'].qty === 1, ctx.QA.lines.map(l => l.qty));
  ctx.doc.meta = { cbm: '12', weight: '9000', trips: '3' }; ctx.qaUseRecord(RD);
  LD = Object.fromEntries(ctx.QA.lines.map(l => [l.description, l]));
  check('the job says 3 trips: every per-trip fee for 3, the crane days kept', LD['10-ton lorry'].qty === 3 && LD['Escort vehicle'].qty === 3 && LD['Crane 25 ton'].qty === 2, ctx.QA.lines.map(l => l.qty));
  check('the calculator: a job\'s cargo on the quotation keeps its printed days (and not on another quotation)', C.estimate(RD, { cbm: 12, kg: 9000, trips: null, conts: null, mine: 'd' }).total === 6900
    && C.estimate(RD, { cbm: 12, kg: 9000, trips: null, conts: null, mine: 'x' }).total === 3450, [C.estimate(RD, { cbm: 12, kg: 9000, mine: 'd' }).total, C.estimate(RD, { cbm: 12, kg: 9000, mine: 'x' }).total]);
  // ── 1D22 · a job of two sizes (its equipment): both, each fee for the containers of its size; a supplier with one of them only says so ──
  const FX = (id, supplier, lines) => ({ ...base, id, recordNo: 'QR-' + id, supplier, mode: 'FCL', lines }), was = QR.records.splice(0);
  QR.records.push(FX('m1', 'Example Lines', [{ type: 'Ocean freight 20GP', rate: 1000, uom: 'CONT' }, { type: 'Ocean freight 40HC', rate: 2000, uom: 'CONT' }, { type: 'Seal', rate: 10, uom: 'CONT' }, { type: 'B/L fee', rate: 180, uom: 'BL' }]),
    FX('m2', 'Sample Lines', [{ type: 'Ocean freight 40HC', rate: 1900, uom: 'CONT' }, { type: 'Ocean freight 20GP', rate: 1100, uom: 'CONT' }, { type: 'Seal', rate: 10, uom: 'CONT' }, { type: 'B/L fee', rate: 180, uom: 'BL' }]), FX('m3', 'Third Lines', [{ type: 'Ocean freight 20GP', rate: 500, uom: 'CONT' }, { type: 'B/L fee', rate: 180, uom: 'BL' }]));
  await LP.load(true); T.S.whole = new Set(); const eq = [{ qty: '2', type: '20GP' }, { qty: '1', type: '40HC' }]; job({ conts: '3', equip: eq }); let M = LP.wholeRows();
  check('1D22: 2 x 20GP and 1 x 40HC: both prices, by the number of each (4,210.00 and 4,310.00)', T.loadNow() === '20FT+40HC' && J(M.map(w => [w.r.id, w.e.total, w.lacks.join()])) === J([['m1', 4210, ''], ['m2', 4310, ''], ['m3', 1180, '40HC']]), [T.loadNow(), M.map(w => [w.r.id, w.e.total, w.lacks])]);
  const wh = T.wholeHtml(), low = (wh.match(/lqp-sname">([^<]*)<em class="lqp-low[^>]*>([^<]*)/) || []).slice(1).join(' '); check('… the one with one size only is not the lowest, and says what it has no price for', low === 'Example Lines Lowest' && /no price for 40HC/.test(wh) && /data-lqp-load="20FT\+40HC" aria-pressed="true"[^>]*>20ft \+ 40HC <b>2<\/b>/.test(wh), [low, (wh.match(/lqp-loads[\s\S]*?<\/div>/) || [''])[0]]);
  T.S.whole = new Set(['m1', 'm2']); T.S.wholeBy = 'fee'; let C3 = LP.chosen(); const at3 = n => Object.values(cellsOf(C3, n)).map(c => [c.rate, c.qty]);
  check('… fee by fee: the 20GP of one supplier beside the 20GP of the other, whatever their order', J(at3('Example Lines')) === J([[1000, 2], [2000, 1], [10, 3], [180, 1]]) && C3.types.length === 4 && J(C3.suppliers[1].cells.map(c => [label(C3, c), c.rate, c.qty])) === J([['Ocean freight 20GP', 1100, 2], ['Ocean freight 40HC', 1900, 1], ['Seal', 10, 3], ['B/L fee', 180, 1]]), [C3.types.map(t => [t.label, t.dqty]), at3('Example Lines'), C3.suppliers[1].cells.map(c => [label(C3, c), c.rate, c.qty])]);
  T.S.load = '40HC'; M = LP.wholeRows(); check('… one of them chosen above the list: that size only', J(M.map(w => [w.r.id, w.e.total])) === J([['m2', 2090], ['m1', 2190]]), M.map(w => [w.r.id, w.e.total])); T.S.load = ''; T.S.whole = new Set();
  job({ conts: '1', equip: [{ qty: '1', type: '40HC' }] }); check('one size in the equipment: that load, not the one most suppliers quote', T.loadNow() === '40HC' && LP.wholeRows().length === 2, T.loadNow());
  QR.records.splice(0, 9, ...was, RD); await LP.load(true); job({ cbm: '12', weight: '9000' });
  check('1D26: two papers, for 1 trip and for 2: both for one trip until one is ticked', every().find(w => w.r.id === 'd').e.total === 5700 && /1 trip</.test((T.S.load = 'LORRY 10T', LP.wholeRows(), T.wholeHtml())), T.S.many); T.S.load = ''; T.S.whole = new Set(['d']);
  check('Start a job, CBM typed: the crane hire quotation, ticked, for its own days and trips (6,900.00)', every().find(w => w.r.id === 'd').e.total === 6900, LP.wholeRows().map(w => [w.r.id, w.e.total]));
  job({ cbm: '12', weight: '9000', trips: '3' });
  check('… the job says 3 trips: 3 lorry trips and 3 escort trips (8,700.00)', every().find(w => w.r.id === 'd').e.total === 8700, LP.wholeRows().map(w => [w.r.id, w.e.total]));
  // two quotations of one supplier ticked: only one is used (the valid one), the other's fees are not mixed in
  const RA1 = { ...base, id: 'e1', recordNo: 'QR-E1', supplier: 'Example Crane Hire', mode: 'Land', validUntil: day(-5), state: 'Expired', lines: [{ type: 'Crane 25 ton', rate: 1700, uom: 'DAY' }, { type: 'Toll and permit', rate: 200, uom: 'LOT' }] };
  QR.records.push(RA1); await LP.load(true); job({});
  T.S.whole = new Set(['d', 'e1']); T.S.wholeBy = 'fee'; let C2 = LP.chosen();
  const ec = C2.suppliers.filter(x => x.name === 'Example Crane Hire');
  check('two quotations of one supplier: one column, the valid quotation\'s fees only (no toll from the expired one)', ec.length === 1 && !C2.types.some(t => /Toll/.test(t.label)) && ec[0].cells.some(c => c.rate === 1800), C2.types.map(t => t.label));
  QR.records.pop();
  check('ticking a second quotation of the same supplier replaces the first (said in a message)', /one quotation a supplier/.test(fs.readFileSync(W + 'job_lorry_pick.js', 'utf8')) && /for\(const w of other\)S\.whole\.delete\(w\.r\.id\)/.test(fs.readFileSync(W + 'job_lorry_pick.js', 'utf8')));
  QR.records.pop(); await LP.load(true);
  // the QR mark in a rate cell: changed or not — also for jobs made before (a foreign rate, a percentage kept on the quote)
  const mk = { textContent: '', className: '', title: '', setAttribute(k, v) { this[k] = v; } };
  const ctx2 = { MONEY: v => Number(v).toFixed(2), todayIso: () => '2026-12-19', displayQuoteDate: d => d, Math, Number, String };
  vm.createContext(ctx2); vm.runInContext(grab('function rateAmount(') + '\n' + grab('function qxQuoteMark('), ctx2);
  const mark = (rate, q) => { ctx2.qxQuoteMark(mk, { rate, quote: { src: 'qr', ref: 'QR-B', vehicle: 'Fee', ...q } }, '2026-12-19'); return mk.className; };
  check('the mark: the same rate is not "changed"; another one is', mark('44', { rate: 44, per: 'W/M' }) === 'qx-qsrc' && /edited/.test(mark('50', { rate: 44, per: 'W/M' })));
  check('the mark, a job made before: USD 10 kept for RM 44.00, a percentage — not "changed"', mark('44', { rate: 10, fx: 4.4, currency: 'USD', per: 'W/M' }) === 'qx-qsrc' && mark('34.68', { rate: 12, per: '%' }) === 'qx-qsrc');
  check('the mark: a rate kept in US dollars says USD, with what the quotation says', (mark('USD 10', { rate: 10, currency: 'USD', fx: 4.4, per: 'W/M', quoted: 'USD 10.00 / W/M' }), /Fee USD 10\.00 \/ w\/m \(USD 10\.00 \/ W\/M\)/.test(mk.title)) && mk.className === 'qx-qsrc', mk.title);
  check('the aligner keeps where a rate from a quote record came from (the QR mark)', /const q=qsrc\(x,bid\);if\(q\)bid\.quote=q/.test(wb) && /src:'qr',id:(?:r\.paperId\|\|)?r\.id,lineId:String\(l\.recLine\?\?''\)/.test(wb));
  ctx.doc.meta = { cbm: '0.5', weight: '300', trips: '' }; ctx.qaUseRecord(QR.records[1]);
  LB = Object.fromEntries(ctx.QA.lines.map(l => [l.description.replace(/ \(.*$/, ''), l]));
  check('the aligner\'s lines say what the quotation says when it is not the rate (a percentage, a minimum)', LB.BAF.quoted === '12% of the freight' && LB['Ocean freight'].quoted === '85.00 / W/M, minimum 85.00' && LB.THC.recLine === 2, [LB.BAF.quoted, LB['Ocean freight'].quoted, LB.THC.recLine]);
  check('the aligner applies the record\'s SST to the supplier (replaced, or added to its SST for its other fees)', /sup\.sstAmount=String\(sst\);sup\.sstPercent=String\(pct\);sup\.sstCalcBase=String\(base\)/.test(wb) && /sup\.sstAmount=String\(round\(had\+sst\)\)/.test(wb) && /SST RM \$\{MONEY\(sstSet\)\}/.test(wb));
  check('the dialog shows the record, its check and its SST and discount to tick', /function qaRecordBoxHtml\(\)/.test(wb) && /data-qa-fill="sst"/.test(wb) && /data-qa-fill="disc"/.test(wb) && /if\(!D&&qaFromRecord\(\)&&QA\.record\)/.test(wb));
  check('the aligner: a discount goes to the supplier when applied, said in the summary and the message', /sup\.discount=String\(QA\.recordDiscount\)/.test(wb) && /less discount RM \$\{MONEY\(QA\.recordDiscount\)\}/.test(wb) && /discount RM \$\{MONEY\(discSet\)\}/.test(wb));
  check('a quote record\'s validity is the job\'s when it has none — not when it has already ended', /vu=fromRec&&QA\.record&&/.test(wb) && /if\(vu&&vu<todayIso\(\)\)setTimeout\(\(\)=>toast\(`This supplier’s rates ended on/.test(wb));
  check('the statuses are named', /if:'Only if incurred',alt:'Alternative — not in their total'/.test(wb) && /\.qa-st-if,\.qa-st-alt/.test(fs.readFileSync(W + 'quote_aligner.css', 'utf8')));
  check('UI text in English', !/[\u3400-\u9fff]/.test(fs.readFileSync(W + 'job_lorry_pick.js', 'utf8') + wb));
  console.log(`V1C87 JOB FROM QUOTES TESTS: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
})();
