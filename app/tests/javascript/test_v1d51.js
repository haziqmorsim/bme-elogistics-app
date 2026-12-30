// 1D51 · two lorries (or two container sizes) are never one fee; a lorry is no container; each fee goes to its own row; the printed job
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; for (const f of ['fee_names.js', 'fee_types.js', 'quote_record_calc.js', 'quote_aligner.js']) require(web(f)); const Q = globalThis.BMQuoteCalc, A = globalThis.BMQuoteAligner;
const L = (type, rate, uom = 'SET', o = {}) => ({ type, rate, uom, currency: 'MYR', ...o }), rows = recs => { const K = Q.kindRows(recs.map(r => ({ rec: r, lines: r.lines }))); return { K, by: Object.fromEntries(K.rows.map(x => [x.label, recs.map(r => r.lines.filter(l => K.of.get(l) === x.id).reduce((t, l) => t + l.rate, 0))])) }; };
const FCL = l => ({ mode: 'FCL', lines: l });
{ const { K, by } = rows([FCL([L('Ocean freight 40HC', 2000, 'CONT'), L('Trailer 20T 40ft to port', 900, 'TRIP'), L('Low loader 30T 45ft', 3500, 'TRIP'), L('Low loader escort car', 400), L('Toll', 50)]), FCL([L('Ocean freight 40HC', 2100, 'CONT'), L('40 footer trailer', 950, 'TRIP'), L('Lowbed', 3300, 'TRIP')]), FCL([L('Ocean freight 40HC', 1900, 'CONT'), L('Lorry 40ft', 1000, 'TRIP')])]);
  check('the 40ft lorry and the low loader are two rows', String(by['Delivery & haulage, Trailer 20T 40ft']) === '900,950,1000' && String(by['Delivery & haulage, Low loader 45ft']) === '3900,3300,0', by);
  check('what names no lorry has its own row; the freight stays one', String(by['Delivery & haulage, other fees']) === '50,0,0' && String(by['Freight & surcharges']) === '2000,2100,1900', by);
  const at = [new Set(), new Set(), new Set()], id = l => K.rows.find(x => x.label.endsWith(l)).id; at[0].add(id('40ft')).add(id('45ft')); at[1].add(id('40ft')).add(id('45ft')); at[2].add(id('40ft'));
  check('a supplier without a price for the low loader waits for one', Q.lackingRows(K, 2, 3, (i, x) => at[i].has(x)).map(x => x.label).join() === 'Delivery & haulage, Low loader 45ft' && !Q.lackingRows(K, 0, 3, (i, x) => at[i].has(x)).length); }
{ const { by } = rows([FCL([L('Ocean freight 20GP', 1000, 'CONT'), L('Ocean freight 40HC', 2000, 'CONT'), L('BAF', 100)])]); check('a 20ft and a 40HC are two rows', by['Freight & surcharges, 20ft'][0] === 1000 && by['Freight & surcharges, 40HC'][0] === 2000 && by['Freight & surcharges, other fees'][0] === 100, by); }
{ const { by } = rows([FCL([L('Haulage 40HC', 700), L('THC 40GP', 600)]), FCL([L('Lorry 10T pickup', 300), L('THC 40HC', 650)]), FCL([L('40ft trailer', 800), L('THC', 640)])]);
  check('each supplier its own lorry: not added, not beside each other', String(by['Delivery & haulage, 40HC']) === '700,0,800' && String(by['Delivery & haulage, Lorry 10T 24ft']) === '0,300,0', by);
  check('40GP and 40HC of two papers stay one row', String(by['Port & handling']) === '600,650,640', by); }
check('one size only: one row, as before', rows([FCL([L('Haulage 40HC', 700), L('Toll', 20)])]).K.rows.map(x => x.label).join() === 'Delivery & haulage');
// the sums stay whole, whatever the sizes
{ const T = ['Lorry 3T 14ft', 'Lorry 10T', 'Trailer 20T 40ft', '40ft trailer', 'Low loader 45ft', 'Lowbed 40ft', 'Haulage 20GP', 'Haulage 40HC', 'Hiab 10T', 'Toll', 'Ocean freight 40HC', 'THC 20ft', 'B/L fee']; let lost = 0; for (let n = 1; n < 2 ** T.length; n += 37) { const l = T.filter((_, i) => n >> i & 1).map((t, i) => L(t, 10 * (i + 1))), { K } = rows([FCL(l)]); for (const x of l) if (!K.rows.some(r => r.id === K.of.get(x))) lost++; } check('no fee is lost', !lost, lost); }
// a lorry is not a container
for (const [t, w] of [['Low loader 30T 45ft', ''], ['Trailer 20T 40ft', ''], ["Lowbed 45'", ''], ['Trucking 40HC (20T)', '40HC'], ['Haulage 45ft', '45HC'], ['Low loader 40ft container', '40'], ['Ocean freight 45ft', '45HC']]) check(`container of "${t}"`, Q.boxesOf({ type: t }).join() === w, Q.boxesOf({ type: t }));
{ const r = FCL([L('Ocean freight 40HC', 2000, 'CONT'), L('Low loader 30T 45ft to port', 3500, 'TRIP')]), v = Q.forLoad(r, '40HC') || r; check('the low loader stays in a job for a 40HC', v.lines.length === 2 && Q.loads(r).join() === '40HC', [v.lines.length, Q.loads(r)]); }
for (const [n, w] of [['Delivery & haulage, Low loader 45ft', 'haul|low loader 45ft'], ['Freight & surcharges', 'freight|'], ['Customs and documents, other fees', 'docs|other fees'], ['THC', '']]) { const k = Q.kindOfRow(n); check(`row "${n}"`, (k ? k.kind + '|' + k.size : '') === w, k); }
// a supplier's paper into the rows of a job
const map = (R, X) => A.assign(X.map(d => ({ description: d, rate: 100, uom: '', family: A.family(d) })), R.map(n => ({ name: n, secName: 'Charges' })), null, 'Export').map(x => x.action === 'match' ? R[x.row] : 'new').join(' | ');
for (const [R, X, w] of [[['Ocean freight 40HC', 'THC 40HC', 'Lorry 40ft'], ['O/F 20GP', 'THC 20ft', 'Lorry 10T', 'Low loader 45ft'], 'new | new | new | new'], [['Lowbed 40ft', 'Low loader 40ft', 'Trailer 20T 40ft', 'Lorry 10T 24ft', 'Lorry 3T 14ft'], ['3 tonner', '24 footer', '40 footer', 'low loader', 'low bed trailer'], 'Lorry 3T 14ft | Lorry 10T 24ft | Trailer 20T 40ft | Low loader 40ft | Lowbed 40ft'],
  [['Ocean freight 40HC', 'THC 40HC'], ["O/F 40'", 'Terminal handling charge 40HC'], 'Ocean freight 40HC | THC 40HC'], [['B/L fee', 'Seal fee', 'BAF', 'LSS'], ['Bill of lading', 'Container seal', 'Bunker adjustment factor', 'LSF'], 'B/L fee | Seal fee | BAF | new']]) check(`${X.join(', ')}`, map(R, X) === w, map(R, X));
// a row of one size, and its earlier prices
{ require(web('quote_find.js')); const K = require(web('kind_history.js')); check('a row for one lorry is still a kind of fee', K.kindOf({ name: 'Delivery & haulage, Trailer 20T 40ft' }) === 'haul' && K.kindOf({ name: 'Delivery order' }) === ''); }
// the printed job
const wb = read('quotation_workbench.js'), css = read('quotation_workbench.css'), br = read('bm_brand.js'), pr = wb.slice(wb.indexOf('const PRINT_CSS='), wb.indexOf("$('#printQuotation').onclick"));
check('A4, page numbers, the page around it is not printed', /size:A4 landscape/.test(pr) && /counter\(page\)/.test(pr) && /body>\*:not\(#bmPrintComparison\)\{display:none!important\}/.test(pr) && !/A3 /.test(css + pr));
check('no tick, no colour band, only grey lines', !/\u2713|\u2714|fee-ok|feeChecks/.test(pr) && !/background:#(?!fff)/.test(pr));
check('"Not specified" is not printed; the totals stand under each supplier', !/Not specified/.test(pr) && /bm-print-total/.test(pr) && /sum\('Total',/.test(pr));
check('also from Ctrl P in the workspace, in dark colours too', /P\.addEventListener\('beforeprint'/.test(pr) && /color-scheme:light!important/.test(pr) && /setAttribute\('data-theme','light'\)/.test(br) && /w\.print\(\)/.test(br));
for (const f of ['packing_loadplan.js', 'packing_combine.js']) check(f + ': A4', /@page\{size:A4;/.test(read(f)));
check('English only', ![read('quote_board.js'), read('kind_history.js'), pr].some(t => /[\u4e00-\u9fff]/.test(t)));
console.log(`V1D51 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
