// 1D48 · an export or import job: the project's quotations as one table, what is ticked is in the job; a project with several routes; a quotation used again for another project
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; for (const f of ['fee_names.js', 'fee_types.js', 'quote_aligner.js']) require(web(f)); globalThis.BMQuoteCalc = require(web('quote_record_calc.js')); const QB = require(web('quote_board.js')), T = globalThis.BMFeeTypes, A = globalThis.BMQuoteAligner;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), money = v => Number(v).toFixed(2);
const w = (id, supplier, total, o) => ({ r: { id, supplier, recordNo: 'Q-' + id }, v: {}, e: { total, sst: 0 }, off: false, lacks: [], gap: [], open: 0, ask: [], ...o });
const cell = (rate, qty, o) => ({ rate, qty, uom: 'CONT', quote: { vehicle: '', ...o } });
const C = { types: [{ key: 'a', label: 'Ocean freight', fkind: 'freight' }, { key: 'b', label: 'THC', fkind: 'port' }], cells: new Map([['1|a', cell(2900, 2, { vehicle: 'O/F' })], ['2|a', cell(3000, 2)], ['3|a', cell(9, 1)], ['1|b', cell(580, 2)]]), disc: new Map(), gap: new Map([['2', ['port']]]) };
const W = [w('1', 'Alpha Example', 6960), w('2', 'Beta <b>Example', 6000, { gap: ['port'] }), w('3', 'Gamma Example', 0, { off: true })], on = new Set(['1', '2']);
const html = o => QB.html({ W, C }, { esc, money, on: id => on.has(id), max: 6, title: 'Quotations for PB0958', by: 'fee', open: new Set(), load: '40HC', what: '2 x 40HC', bars: '', ...o }), h = html();
check('it says how many go into the job, and which', /2 quotations go into this job/.test(h) && (h.match(/qb-in yes/g) || []).length === 2 && (h.match(/data-qb-on="[^"]*" checked/g) || []).length === 2);
check('the amounts of the job: rate times quantity, the words of the paper', /RM 5800\.00<\/b><em>Lowest/.test(h) && /2 x RM 2900\.00, O\/F/.test(h));
check('a supplier that leaves a fee out is not the lowest total', !/RM 6000\.00<\/b><em>Lowest/.test(h) && /no price yet/.test(h) && /no price for Port &amp; handling/.test(h));
check('a quotation without a price for what is shipped cannot be ticked, and shows no price', /data-qb-on="3" disabled/.test(h) && !/RM 9\.00/.test(h) && /no price for 40HC/.test(h));
check('names are written, not run', !h.includes('<b>Example') && h.includes('Beta &lt;b&gt;Example'));
on.clear(); check('nothing ticked: it asks', /Tick the quotations this job uses/.test(html())); on.add('1');
check('many suppliers: narrower, then in lines', /lb-dense/.test(QB.html({ W: [...Array(8)].map((_, i) => w('x' + i, 'S' + i, 10)), C }, { esc, money, on: () => true, max: 6, title: '', by: 'kind', open: new Set() })) && /lb-many/.test(QB.html({ W: [...Array(11)].map((_, i) => w('x' + i, 'S' + i, 10)), C }, { esc, money, on: () => true, max: 6, title: '', by: 'kind', open: new Set() })));
// one fee, many names: as in the server (tests/python/test_v1d48.py)
for (const [a, b] of [['BAF', 'Bunker adjustment factor'], ['EBS / Emergency Bunker Surcharge', 'EBS'], ['Destination THC', 'Destination Terminal Handling Charges'], ['Courier', 'Courier of documents'], ['B/L fee', 'B/L doc fee'], ['Unloading', 'Off-loading']]) check(`${a} = ${b}`, T.sameFee(a, b) === 'same', T.sameFee(a, b));
for (const [a, b] of [['Loading', 'Off-loading'], ['LSS', 'LSF'], ['Lift on', 'Lift off']]) check(`${a} is not ${b}`, T.sameFee(a, b) !== 'same', T.sameFee(a, b));
// wired in
const wb = read('quotation_workbench.js'), page = read('quotation_workbench.html'), qr = read('quote_records.js'), lp = read('job_lorry_pick.js');
check('the file is there before the page that uses it', page.indexOf('quote_board.js') > 0 && page.indexOf('quote_board.js') < page.indexOf('src="quotation_workbench.js'));
check('two routes of one project to one place are never compared', /oneEnd\(j\.origin,r\.origin\)&&\(oneEnd\(d,r\.destination\)/.test(wb) && /ours\(x\.origin\) \? 'home' : k\.slice\(0, k\.indexOf\('>'\)\)/.test(qr));
check('a new project number: the trips of the earlier ones to click', /has no \$\{QS\.dir\} quotation yet\. The same trip as an earlier project\?/.test(wb) && /function earlierTrips/.test(lp));
check('a quotation of another project a job took is found under both', /usedFor\|\|\[\]\)\.map\(x=>x\.project\)/.test(lp) && /also used for/.test(read('local_quotes.js')) && /\/api\/quote-records\/used/.test(qr));
check('English only', !/[\u4e00-\u9fff]/.test(read('quote_board.js')));
console.log(`V1D48 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
