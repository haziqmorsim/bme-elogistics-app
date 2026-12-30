// 1D47 · a job by road: a line for each lorry with every haulier's price for it, whatever each of them calls it; the project number fills in the route
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; for (const f of ['fee_names.js', 'fee_types.js', 'quote_aligner.js']) require(web(f)); const C = globalThis.BMQuoteCalc = require(web('quote_record_calc.js')); for (const f of ['local_quotes.js', 'lorry_board.js']) (0, eval)(read(f));
const LB = globalThis.BMLorryBoard, A = globalThis.BMQuoteAligner, T = globalThis.BMFeeTypes, norm = s => String(s).toUpperCase().replace(/\b(SDN|BHD|TRADING)\b/g, '').replace(/[^A-Z0-9]/g, '');
const t = (type, rate, o) => ({ type, rate, uom: 'TRIP', currency: 'MYR', sst: true, ...o }), q = (id, supplier, quoteDate, lines, o) => ({ id, recordNo: 'Q-' + id, supplier, quoteDate, origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', mode: 'Land', direction: 'Domestic', sstPercent: 6, project: 'PB0958', lines, ...o });
const R = [q('16', 'Orion Lavish Trading', '2026-12-18', [t('Transportation, 40 ft lorry, below 22T', 1800), t('24 ft, below 10T', 1500, { alt: true }), t('15 ft, below 5T', 1200, { alt: true }), t('Additional pick up point(s), 40ft lorry', 200, { cond: 'if' })]),
  q('17', 'Orion Lavish Trading', '2026-12-19', [t('Lorry', 3400), t('Escort, low loader', 500, { cond: 'if' })]),
  q('07', 'Quick 2 Go Logistic Sdn Bhd', '2026-12-17', [t('Low Loader 30T,45ft', 3300), t('Cargo 20T, 40ft', 1600, { alt: true }), t('Cargo 10T, 24ft', 1400, { alt: true }), t('Cargo 5T, 17ft', 1100, { alt: true }), t('Cargo 1T,10ft', 850, { alt: true }), t('Tailgate', 80, { sst: false })])];
const build = L => LB.build(L.map(r => ({ r })), { normSup: norm }), B = build(R), row = n => B.rows.find(r => r.name === n), at = (n, s) => { const c = row(n) && Object.entries(row(n).cells).find(([k]) => k.startsWith(s)); return c ? c[1].rate : null; };
check('one line for one lorry, whatever each haulier writes', B.rows.map(r => r.name).join() === '1T,5T,10T,20T,Low loader 45ft', B.rows.map(r => r.name));
check('"20T, 40ft" beside "40 ft, below 22T"', at('20T', 'ORION') === 1800 && at('20T', 'QUICK') === 1600 && row('20T').low === 1600);
check('a low loader that is only told beside its price', at('Low loader 45ft', 'ORION') === 3400 && at('Low loader 45ft', 'QUICK') === 3300);
check('two papers of one haulier are one column', B.sups.length === 2 && B.sups.find(s => /Orion/.test(s.name)).papers.length === 2);
const on = (ks, off) => ({ lorries: new Map(ks.map(k => Array.isArray(k) ? k : [k, 1])), off: new Set(off || []) }), k = n => row(n).k, ctx = { trips: 2, max: 6, today: '2026-12-30', paper: id => id, lineAt: (r, l) => r.lines.indexOf(l) };
const J = LB.chosen(B, on([k('20T'), [k('Low loader 45ft'), 2]]), ctx), sup = n => J.suppliers.find(s => s.name.startsWith(n)), cell = (s, key) => sup(s).cells.find(c => c.typeKey === key) || {};
check('a row in the job for each lorry ticked, and for what is always charged', J.types.map(x => x.name).join() === 'Lorry 20T,Low loader 45ft,Tailgate' && J.types.every(x => x.section === 'Lorry transport') && J.types[2].extra === true, J.types);
check('trips times lorries, the price of the paper, and which paper', cell('Quick', 'LB:' + k('Low loader 45ft')).qty === 4 && cell('Quick', 'LB:' + k('20T')).rate === 1600 && cell('Orion', 'LB:' + k('20T')).quote.ref === 'Q-16' && cell('Orion', 'LB:' + k('Low loader 45ft')).quote.ref === 'Q-17' && cell('Orion', 'LB:' + k('20T')).quote.lineId === '0', J.suppliers);
check('the SST of the fees that carry it', Math.abs(sup('Quick').sst - (1600 * 2 + 3300 * 4) * .06) < 1e-6 && Math.abs(sup('Orion').sst - (1800 * 2 + 3400 * 4) * .06) < 1e-6);
check('a haulier without a price for the lorry ticked is no column', LB.chosen(B, on([k('1T')]), ctx).suppliers.map(s => s.name).join() === 'Quick 2 Go Logistic Sdn Bhd' && LB.chosen(B, on([k('20T')], ['ORIONLAVISH']), ctx).suppliers.length === 1);
check('nothing ticked, nothing in the job', LB.chosen(B, on([]), ctx).types.length === 0);
const tt = LB.total(B, on([k('1T'), k('20T')]), B.sups.find(s => /Orion/.test(s.name)).key, 1); check('what it comes to, and what is missing', tt.sum === 1800 && tt.sst === 108 && tt.missing.join() === '1T', tt);
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), H = { esc, money: v => Number(v).toFixed(2), trips: 1, max: 6, open: true }, html = LB.html(B, on([k('20T')]), H);
check('the page: a tick for each lorry and each haulier, the words of the paper under the price', (html.match(/data-lb-lorry=/g) || []).length === 5 && (html.match(/data-lb-sup=/g) || []).length === 2 && /RM 1600\.00<\/b><em>Lowest/.test(html) && /40 ft lorry, below 22T/.test(html) && /Only if needed/.test(html) && /RM 1908\.00/.test(html));
check('it asks for the lorry when none is ticked', /Tick the lorry this job needs/.test(LB.html(B, on([]), H)) && !/data-lb-lorry/.test(LB.html(B, on([]), { ...H, pick: false })));
check('one paper with two prices for one class keeps both apart', build([q('9', 'Old Haulier', '2026-12-01', [t('20T lorry', 1000), t('40ft trailer', 1500, { alt: true })])]).rows.length === 2);
check('the newer paper of one haulier counts', build([R[0], q('18', 'Orion Lavish Trading', '2026-12-28', [t('Lorry 40ft', 1750)])]).rows.find(r => r.name === '20T').cells.ORIONLAVISH.rate === 1750);

// ── the class of a lorry
check('classes', ['20T, 40ft', '40 ft, below 22T', '20T lorry', '22T 40ft', '10T, 24ft', '24 ft lorry, below 10T', 'Lorry 24ft', '17ft lorry', '13 ft, below 3T', '1T,10ft'].map(x => C.lorryOf(x)).join() === '40ft,40ft,40ft,40ft,10T,10T,10T,5T,3T,1T' && C.loadName('LORRY 40ft') === 'Lorry 20T', ['20T, 40ft', '24ft lorry'].map(x => C.lorryOf(x)));
check('a 10T is no 20T, a low loader no lorry', C.sameLorry('Lorry 10T', '20T, 40ft') === false && C.sameLorry('Low loader', 'Lorry 20T') === false && C.sameLorry('Low loader', 'Low loader 30T, 45ft') === true && C.sameLorry('Transport', 'Lorry 20T') === null);
const rows = ['Lorry 1T', 'Lorry 5T', 'Lorry 10T', 'Lorry 20T', 'Low loader 45ft'].map((name, id) => ({ id, name, bids: {} })), best = n => rows.map(r => [A.score({ description: n, rate: 1 }, r, null, '').score, r.name]).sort((a, b) => b[0] - a[0])[0];
for (const [n, w] of [['Transportation, 40 ft lorry, below 22T', 'Lorry 20T'], ['Cargo lorry 20T, 40ft', 'Lorry 20T'], ['24 ft lorry, below 10T', 'Lorry 10T'], ['Lorry 17ft', 'Lorry 5T'], ['Low loader', 'Low loader 45ft']]) check('Map supplier quote: ' + n, best(n)[1] === w && best(n)[0] >= .85, best(n));
const al = T.align([['Cargo lorry 20T, 40ft', 'Cargo lorry 10T, 24ft'], ['Transportation, 24 ft lorry, below 10T', 'Transportation, 40 ft lorry, below 22T']].map(L => L.map(name => ({ name, unit: 'TRIP' })))); check('every fee: the same lorry on one row', al.rows.length === 2 && al.of[1].join() === '1,0', al);

// ── wired in
const wb = read('quotation_workbench.js'), page = read('quotation_workbench.html');
check('the files are there, in order', page.indexOf('local_quotes.js') > 0 && page.indexOf('local_quotes.js') < page.indexOf('lorry_board.js') && page.indexOf('lorry_board.js') < page.indexOf('src="job_lorry_pick.js'));
check('the project number fills in the route, what was typed stays, another number takes it back', /if\(cur&&cur!==fillHome\(id\)\)return;/.test(wb) && /function qsUnfill\(\)/.test(wb) && /if\(qsFill\(\)\)fillGo\(\)/.test(wb) && /qsUnfill\(\);QS\.dir=dir;/.test(wb));
check('no lorry ticked is asked once', /Tick the lorry this job needs first/.test(wb));
for (const f of ['lorry_board.js']) check('English only: ' + f, !/[\u4e00-\u9fff]/.test(read(f)));
console.log(`V1D47 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
