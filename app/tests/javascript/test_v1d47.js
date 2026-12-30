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
const build = L => LB.build(L.map(r => ({ r })), { normSup: norm }), B = build(R), row = n => B.rows.find(r => r.name.replace(/^(Lorry|Trailer) /, '') === n), at = (n, s) => { const c = row(n) && Object.entries(row(n).cells).find(([k]) => k.startsWith(s)); return c ? c[1].rate : null; };
check('one line for one lorry, whatever each haulier writes', B.rows.map(r => r.name).join() === 'Lorry 1T 10ft,Lorry 5T 17ft,Lorry 10T 24ft,Trailer 20T 40ft,Low loader 30T 45ft', B.rows.map(r => r.name));
check('"20T, 40ft" beside "40 ft, below 22T"', at('20T 40ft', 'ORION') === 1800 && at('20T 40ft', 'QUICK') === 1600 && row('20T 40ft').low === 1600);
check('a low loader that is only told beside its price', at('Low loader 30T 45ft', 'ORION') === 3400 && at('Low loader 30T 45ft', 'QUICK') === 3300);
check('two papers of one haulier are one column', B.sups.length === 2 && B.sups.find(s => /Orion/.test(s.name)).papers.length === 2);
const on = (ks, off) => ({ lorries: new Map(ks.map(k => Array.isArray(k) ? k : [k, 1])), off: new Set(off || []) }), k = n => row(n).k, ctx = { trips: 2, max: 6, today: '2026-12-30', paper: id => id, lineAt: (r, l) => r.lines.indexOf(l) };
const J = LB.chosen(B, on([k('20T 40ft'), [k('Low loader 30T 45ft'), 2]]), ctx), sup = n => J.suppliers.find(s => s.name.startsWith(n)), cell = (s, key) => sup(s).cells.find(c => c.typeKey === key) || {};
check('a row in the job for each lorry ticked, and for what is always charged', J.types.map(x => x.name).join() === 'Trailer 20T 40ft,Low loader 30T 45ft,Tailgate' && J.types.every(x => x.section === 'Lorry transport') && J.types[2].extra === true, J.types);
check('trips times lorries, the price of the paper, and which paper', cell('Quick', 'LB:' + k('Low loader 30T 45ft')).qty === 4 && cell('Quick', 'LB:' + k('20T 40ft')).rate === 1600 && cell('Orion', 'LB:' + k('20T 40ft')).quote.ref === 'Q-16' && cell('Orion', 'LB:' + k('Low loader 30T 45ft')).quote.ref === 'Q-17' && cell('Orion', 'LB:' + k('20T 40ft')).quote.lineId === '0', J.suppliers);
check('the SST of the fees that carry it', Math.abs(sup('Quick').sst - (1600 * 2 + 3300 * 4) * .06) < 1e-6 && Math.abs(sup('Orion').sst - (1800 * 2 + 3400 * 4) * .06) < 1e-6);
check('a haulier without a price for the lorry ticked is no column', LB.chosen(B, on([k('1T 10ft')]), ctx).suppliers.map(s => s.name).join() === 'Quick 2 Go Logistic Sdn Bhd' && LB.chosen(B, on([k('20T 40ft')], ['ORIONLAVISH']), ctx).suppliers.length === 1);
check('nothing ticked, nothing in the job', LB.chosen(B, on([]), ctx).types.length === 0);
const tt = LB.total(B, on([k('1T 10ft'), k('20T 40ft')]), B.sups.find(s => /Orion/.test(s.name)).key, 1); check('what it comes to, and what is missing', tt.sum === 1800 && tt.sst === 108 && tt.missing.join() === 'Lorry 1T 10ft', tt);
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), H = { esc, money: v => Number(v).toFixed(2), trips: 1, max: 6, open: true }, html = LB.html(B, on([k('20T 40ft')]), H);
check('the page: a tick for each lorry and each haulier, the words of the paper under the price', (html.match(/data-lb-lorry=/g) || []).length === 5 && (html.match(/data-lb-sup=/g) || []).length === 2 && /RM 1600\.00<\/b><em>Lowest/.test(html) && /40 ft lorry, below 22T/.test(html) && /Only if needed/.test(html) && /RM 1908\.00/.test(html));
check('it asks for the lorry when none is ticked', /Tick the lorry this job needs/.test(LB.html(B, on([]), H)) && !/data-lb-lorry/.test(LB.html(B, on([]), { ...H, pick: false })));
check('one paper with two prices for one class keeps both apart', build([q('9', 'Old Haulier', '2026-12-01', [t('20T lorry', 1000), t('40ft trailer', 1500, { alt: true })])]).rows.length === 2);
check('the newer paper of one haulier counts', build([R[0], q('18', 'Orion Lavish Trading', '2026-12-28', [t('Lorry 40ft', 1750)])]).rows.find(r => /20T 40ft/.test(r.name)).cells.ORIONLAVISH.rate === 1750);

// ── the class of a lorry
check('classes', ['20T, 40ft', '40 ft, below 22T', '20T lorry', '22T 40ft', '10T, 24ft', '24 ft lorry, below 10T', 'Lorry 24ft', '17ft lorry', '13 ft, below 3T', '1T,10ft'].map(x => C.lorryOf(x)).join() === '40ft,40ft,40ft,40ft,10T,10T,10T,5T,3T,1T' && C.loadName('LORRY 40ft') === 'Trailer 20T 40ft', ['20T, 40ft', '24ft lorry'].map(x => C.lorryOf(x)));
check('a 10T is no 20T, a low loader no lorry', C.sameLorry('Lorry 10T', '20T, 40ft') === false && C.sameLorry('Low loader', 'Lorry 20T') === false && C.sameLorry('Low loader', 'Low loader 30T, 45ft') === true && C.sameLorry('Transport', 'Lorry 20T') === null);
const rows = ['Lorry 1T', 'Lorry 5T', 'Lorry 10T', 'Lorry 20T', 'Low loader 30T 45ft'].map((name, id) => ({ id, name, bids: {} })), best = n => rows.map(r => [A.score({ description: n, rate: 1 }, r, null, '').score, r.name]).sort((a, b) => b[0] - a[0])[0];
for (const [n, w] of [['Transportation, 40 ft lorry, below 22T', 'Lorry 20T'], ['Cargo lorry 20T, 40ft', 'Lorry 20T'], ['24 ft lorry, below 10T', 'Lorry 10T'], ['Lorry 17ft', 'Lorry 5T'], ['Low loader', 'Low loader 30T 45ft']]) check('Map supplier quote: ' + n, best(n)[1] === w && best(n)[0] >= .85, best(n));
const al = T.align([['Cargo lorry 20T, 40ft', 'Cargo lorry 10T, 24ft'], ['Transportation, 24 ft lorry, below 10T', 'Transportation, 40 ft lorry, below 22T']].map(L => L.map(name => ({ name, unit: 'TRIP' })))); check('every fee: the same lorry on one row', al.rows.length === 2 && al.of[1].join() === '1,0', al);

// ── a lowbed, a low loader and a 40ft in one project, all of them compared
const P3 = [q('31', 'Orion Lavish Trading', '2026-12-20', [t('Lorry 40 ft, below 22T', 1450), t('Lowbed 40ft', 2800), t('Low loader 40ft', 3300)]), q('32', 'Quick 2 Go Logistic', '2026-12-20', [t('Cargo lorry 20T, 40ft', 1500), t('Low bed 40ft', 2700), t('Low loader 40ft', 3200)]), q('33', 'Alpha Haulage', '2026-12-20', [t('40ft trailer', 1600), t('Low bed trailer', 2900)])];
const B3 = build(P3), v3 = n => { const r = B3.rows.find(x => x.name === n); return r ? Object.values(r.cells).map(c => c.rate).join() : ''; };
check('three lorries, three rows, every haulier on each', B3.rows.map(r => r.name).join() === 'Trailer 20T 40ft,Lowbed 40ft,Low loader 40ft' && v3('Trailer 20T 40ft') === '1450,1500,1600' && v3('Lowbed 40ft') === '2800,2700,2900' && v3('Low loader 40ft') === '3300,3200', B3.rows.map(r => [r.name, v3(r.name)]));
check('no price is hidden behind another of the same paper', B3.rows.every(r => Object.values(r.cells).every(c => !c.more.length)));
const J3 = LB.chosen(B3, on(B3.rows.map(r => r.k)), { ...ctx, trips: 1 }); check('all three in the job, side by side', J3.types.map(x => x.name).join() === 'Trailer 20T 40ft,Lowbed 40ft,Low loader 40ft' && J3.suppliers.length === 3, J3.types.map(x => x.name));
check('Compare never adds the lowbed to the low loader', C.loads(P3[0]).map(k => C.linesFor(P3[0], k).filter(x => !x.l.cond || x.l.cond === 'cost').length).join() === '1,1,1' && C.loadName('LORRY 40ft lowbed') === 'Lowbed 40ft', C.loads(P3[0]));
const one = build([q('41', 'Beta Haulage', '2026-12-20', [t('Lowbed 40ft', 2600)]), q('42', 'Gamma Haulage', '2026-12-20', [t('Low loader 40ft', 3100)])]); check('one haulier says lowbed, the other low loader, and nobody has both: one row', one.rows.length === 1 && Object.keys(one.rows[0].cells).length === 2);
const sc = (d, n) => A.score({ description: d, uom: 'TRIP' }, { name: n }).score; check('Map window: each to its own word', sc('Low bed 40ft trailer', 'Lowbed 40ft') > sc('Low bed 40ft trailer', 'Low loader 40ft') && sc('Low loader 40ft', 'Low loader 40ft') > sc('Low loader 40ft', 'Lowbed 40ft') && sc('Lowbed 40ft', 'Low loader 40ft') >= .9);

// ── more hauliers than a job can have
const NINE = [...Array(9)].map((_, i) => q('9' + i, 'Haulier ' + 'ABCDEFGHI'[i], '2026-12-20', [t('Lorry 10T, 24ft', 1900 - i * 100), ...(i === 8 ? [] : [t('Lorry 20T, 40ft', 2900 - i * 100)])])), B9 = build(NINE), o9 = on(B9.rows.map(r => r.k)), h9 = LB.html(B9, o9, { ...H, max: 6 });
check('nine hauliers: the six with a price for every lorry and the lowest total', LB.using(B9, o9, 6).map(s => s.name.slice(-1)).sort().join('') === 'CDEFGH' && LB.chosen(B9, o9, { ...ctx, max: 6 }).suppliers.length === 6, LB.using(B9, o9, 6).map(s => s.name));
check('… said on the page, and only those are ticked', /A job compares up to 6 suppliers/.test(h9) && (h9.match(/data-lb-sup="[^"]*" checked/g) || []).length === 6 && /class="lb lb-dense"/.test(h9) && !/compares up to/.test(LB.html(B9, on([]), H)));
check('the tonnes and the feet together; an uncommon length stays as it is', B9.rows.map(r => r.name).join() === 'Lorry 10T 24ft,Trailer 20T 40ft' && build([q('51', 'Beta Haulage', '2026-12-20', [t('Lorry 10T, 20ft', 900)])]).rows[0].name === 'Lorry 10T 20ft' && C.loadName('LORRY 3T') === 'Lorry 3T 14ft');
check('two prices of one paper for a 10T and a 10T 24ft never have one name', new Set(build([q('52', 'Beta Haulage', '2026-12-20', [t('Lorry 10T', 900), t('Lorry 10T, 24ft', 950)])]).rows.map(r => r.name)).size === 2);

// ── wired in
const wb = read('quotation_workbench.js'), page = read('quotation_workbench.html');
check('the files are there, in order', page.indexOf('local_quotes.js') > 0 && page.indexOf('local_quotes.js') < page.indexOf('lorry_board.js') && page.indexOf('lorry_board.js') < page.indexOf('src="job_lorry_pick.js'));
check('the project number fills in the route, what was typed stays, another number takes it back', /if\(cur&&cur!==fillHome\(id\)\)return;/.test(wb) && /function qsUnfill\(\)/.test(wb) && /if\(qsFill\(\)\)fillGo\(\)/.test(wb) && /qsUnfill\(\);QS\.dir=dir;/.test(wb));
check('no lorry ticked is asked once', /Tick the lorry this job needs first/.test(wb));
for (const f of ['lorry_board.js']) check('English only: ' + f, !/[\u4e00-\u9fff]/.test(read(f)));
console.log(`V1D47 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
