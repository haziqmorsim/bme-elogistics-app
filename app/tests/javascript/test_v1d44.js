// 1D44 · the same quotation is said, one project number however it is typed, the numbers offered from a part of them
const fs = require('fs'), path = require('path');
let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
const P = require(web('project_no.js')), S = require(web('quote_same.js'));

// one number, however it is typed
for (const v of ['pb0958', 'PB 0958', 'PB-0958', ' Pb_0958 ', 'PB0958 - Copy', 'pb0958 – copy 2']) check('one project: ' + v, P.key(v) === 'PB0958' && P.shown(v) === 'PB0958', P.key(v));
check('two in one field, the second one short', ['PB0923 & PB0924', 'PB0923/24', 'pb0923, 0924', 'PB0924 and pb0923'].every(v => P.key(v) === 'PB0923&PB0924'), ['PB0923/24', 'PB0924 and pb0923'].map(P.key));
check('a purchase order with a year in it stays one', P.keys('PO/2026/0123').join() === 'PO/2026/0123' && !P.same('PO/2026/0123', 'PO/2026/0456'));
check('a part of a project is another one', !P.same('PB0958', 'PB0958-1') && !P.same('PB0958', 'PB09581') && !P.same('', ''));
check('a job of two projects finds the quotations of both', P.same('PB0923 & PB0924', 'pb 0924') && P.same('pb0923', 'PB0923/24'));

// a part of it is enough
const L = ['PB0958', 'PB0940', 'PB0953', 'MP0815', 'PB1095'].map((k, i) => ({ k, no: k, quotes: i, jobs: 1 })), of = t => P.suggest(t, L).map(x => x.v);
check('095 brings up PB0958 first', of('095')[0] === 'PB0958' && of('095').includes('PB0953') && of('095').indexOf('PB1095') === 2, of('095'));
check('nothing typed: the ones used last', of('').length === 5 && of('')[0] === 'PB0958');
check('the second number of a field', of('PB0940 & 095')[0] === 'PB0940 & PB0958', of('PB0940 & 095'));
check('a letter for a figure, two changed places', of('PBO958')[0] === 'PB0958' && of('PB0985')[0] === 'PB0958');
check('the next number of a series is a new one', P.told('PB0941', L).k === 'new' && P.told('PB0940', L).k === 'known' && P.told('pbo958', L).k === 'known' && P.told('PB09588', L).k === 'near', P.told('PB0941', L));
check('what is known of it', /1 quote, 1 job/.test(P.told('pb0940', L).html) && !/<script/.test(P.told('<script>', L).html), P.told('pb0940', L));

// the same quotation
const rec = (id, o) => ({ id, recordNo: 'Q-' + id, supplier: 'Kestrel Freight Sdn Bhd', origin: 'Port Klang', destination: 'Kuching', quoteDate: '2026-11-05', validUntil: '2026-11-30', createdAt: '2026-12-0' + id, lines: [{ rate: 350, uom: 'CBM' }, { rate: 420, uom: 'TRIP' }, { rate: 55.5, uom: 'SET' }], ...o });
const one = rec(1), two = rec(2, { supplier: 'KESTREL FREIGHT', destination: 'Kuching, Sarawak' }), other = rec(3, { supplier: 'Harbour Line' });
check('found, whoever saved it and however the route is written', S.among({ ...two, id: '' }, [other, one]).map(t => t.x.id + t.k).join() === '1same');
const T = S.twins([two, other, one]); check('the later one is the copy', T.size === 1 && T.get(2).x === one);
check('three of one: all of the first', [...S.twins([one, two, rec(4)]).values()].every(t => t.x === one));
check('two that are said to be two are two', !S.twins([one, { ...two, apart: [1] }]).size);
check('a withdrawn one is no copy', !S.among({ ...two, id: '' }, [{ ...one, state: 'Withdrawn' }]).length);

// a quotation with a price for several loads: from the lowest to the highest, never all of them together
global.window = global; for (const f of ['fee_names.js', 'quote_aligner.js']) (0, eval)(read(f));
const C = require(web('quote_record_calc.js')), J = read('job_lorry_pick.js'), at = J.indexOf('function priceOf(r)'), priceOf = new Function('QC', J.slice(at, J.indexOf('\nfunction projectRecs', at)) + ';return priceOf')(() => C);
const box = (t, r, load) => ({ type: t, rate: r, uom: 'CONT', currency: 'MYR', load }), many = priceOf({ mode: 'FCL', lines: [box('Ocean freight', 1000, '20FT'), box('Ocean freight', 1800, '40HC'), box('THC', 400, '20FT'), box('THC', 600, '40HC')] });
check('20ft or 40HC: 1,400 to 2,400, not 3,800', many.total === 1400 && many.hi === 2400, [many.total, many.hi]);
check('one load: its total', priceOf({ mode: 'FCL', lines: [box('Ocean freight', 1000, '20FT'), box('THC', 400, '20FT')] }).total === 1400);

// the page asks before it saves, before it reads, and in the list
const Q = read('quote_records.js');
check('the same file is not read again', /const sha0 = file\.bmAgain \? '' : await shaOf\(\), here = sha0 && S\.list\.find/.test(Q) && Q.indexOf('if (here) return { known: here.id') < Q.indexOf("ai = await post('/api/quote-records/read')"));
check('asked when it is saved, here and on the server', /askSame\(f, sameAs\(f\)/.test(Q) && Q.includes('askSame: true') && Q.includes('e.data.same'));
check('“Replace Q…” always replaces that one', /old = f\.replaceOf && !inSwap\.has\(f\.replaceOf\) && !c\.some/.test(Q));
check('both pages load the new files', ['quote_same.js', 'project_no.js'].every(f => read('request_view.js').includes("'" + f + "'") && read('quotation_workbench.html').includes(f)));
check('the fields offer the project numbers', /BMProject\.attach\(pin,\{quotes:true\}\)/.test(read('quotation_workbench.js')) && /PJ\(\)\.attach\(i/.test(Q) && /data-pj/.test(read('price_requests.js')));
check('English only', !['quote_same.js', 'project_no.js'].some(f => /[\u3400-\u9fff]/.test(read(f))));
console.log(`1D44 page: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
