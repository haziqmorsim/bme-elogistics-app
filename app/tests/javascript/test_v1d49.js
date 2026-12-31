// 1D49 · one quotation for several project numbers; the kind of job follows the quotations; ended quotations stand in the same table; the old list is gone
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; for (const f of ['fee_names.js', 'fee_types.js']) require(web(f)); globalThis.BMQuoteCalc = require(web('quote_record_calc.js')); globalThis.BMProject = require(web('project_no.js')); const F = globalThis.BMQuoteFind = require(web('quote_find.js'));
globalThis.BMLocalQuotes = require(web('local_quotes.js')); const LB = require(web('lorry_board.js')), QB = require(web('quote_board.js'));
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), money = v => Number(v).toFixed(2);
const wb = read('quotation_workbench.js'), lp = read('job_lorry_pick.js'), qr = read('quote_records.js');
// the kind of job a quotation is for
const jobWay = new Function('return ' + /const jobWay=(r=>[^\n]*);/.exec(lp)[1])();
for (const [r, w] of [[{ direction: 'Domestic', mode: 'Land' }, 'Local'], [{ direction: 'Domestic' }, 'Local'], [{ direction: 'Domestic', mode: 'LCL' }, 'Export'], [{ direction: 'Domestic', mode: 'Air' }, 'Export'], [{ mode: 'Land' }, 'Local'], [{ mode: 'LCL' }, ''], [{ direction: 'Import', mode: 'FCL' }, 'Import'], [{ direction: 'Export', mode: 'Land' }, 'Export']]) check(`${r.direction || '-'} ${r.mode || '-'} is ${w || 'any'}`, jobWay(r) === w, jobWay(r));
// a quotation for more than one number
const q = { id: 'a', supplier: 'Orion Lavish Trading', project: 'PB0958', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', mode: 'Land', state: 'Valid', lines: [{ type: 'Lorry 20T 40ft', rate: 1450, uom: 'TRIP' }] };
check('its own number', (F.of({ project: 'PB0958' }, q) || {}).k === 'project'); check('not another one', !F.of({ project: 'PB0999' }, q));
check('a number given in Quote Data', (F.of({ project: 'pb 0999' }, { ...q, alsoFor: ['PB0999'] }) || {}).k === 'project'); check('the number of a job that used it', (F.of({ project: 'PB0999' }, { ...q, usedFor: [{ job: 'J1', project: 'PB0999' }] }) || {}).k === 'project');
check('Local Quotes finds it by the new number', globalThis.BMLocalQuotes.find(globalThis.BMLocalQuotes.rows([{ ...q, alsoFor: ['PB0999'] }], () => 'valid'), 'PB0999').rows.length === 1);
const g = globalThis.BMLocalQuotes, H = { esc, UI: { pageOf: L => ({ rows: L, at: 0 }), pager: () => '', states: () => '' }, rm: v => 'RM ' + v, stKey: () => 'valid', stWords: () => 'Valid', supKey: v => v, short: v => v, pjName: v => v, docLink: () => '', tripKey: x => x.destination, alsoFor: x => x.alsoFor || [], canJob: true, newBtn: '', scanBtn: '', share: { btn: (at, ids) => `<button data-qshare="${esc(at)}" data-ids="${ids}">Use for another project</button>`, html: () => '' } };
const pg = g.page({ list: [{ ...q, alsoFor: ['PB0999'] }], loc: { q: '', size: '', st: 'valid' }, at: 0 }, H); check('and says so, with the button for one more', /also for <b>PB0999<\/b>/.test(pg) && /Use for another project/.test(pg));
// 1D65: a copy for another project is offered once, the one of the job's project; a changed copy stands for itself
{ const A0 = { ...q, recordNo: 'Q-1' }, C0 = { ...q, id: 'z', recordNo: 'Q-9', project: 'PB0999', copyOf: 'a' }, ids = (no, L) => F.list({ project: no, origin: q.origin, destination: q.destination }, L).map(x => x.r.id).join();
  check('one of them only', ids('PB0999', [A0, C0]) === 'z' && ids('PB0958', [A0, C0]) === 'a' && ids('PB0777', [C0, A0]) === 'a', [ids('PB0999', [A0, C0]), ids('PB0958', [A0, C0]), ids('PB0777', [C0, A0])]);
  check('both when a price was changed', ids('PB0999', [A0, { ...C0, lines: [{ ...q.lines[0], rate: 1400 }] }]) === 'z,a'); }
// an ended quotation beside the valid ones
const old = { ...q, id: 'b', supplier: 'Quick 2 Go Logistic', recordNo: 'Q-2', state: 'Expired', validUntil: '2026-11-20', lines: [{ type: 'Lorry 20T 40ft', rate: 1400, uom: 'TRIP' }] }, B = LB.build([{ r: { ...q, recordNo: 'Q-1' }, say: '' }, { r: old, say: '' }], { normSup: v => v }), st = { lorries: new Map([[B.rows[0].k, 1]]), off: new Set(['Quick 2 Go Logistic']) };
const o = { esc, money, ended: r => r.state === 'Expired', when: r => r.state === 'Expired' ? 'ended 20 Nov 2026' : 'valid', trips: 1, max: 6, note: 'Q-2 has ended.' }, h = LB.html(B, st, o);
check('an ended quotation is in the table, red, and not ticked', /<i class="end">ended 20 Nov 2026/.test(h) && /<i>valid<\/i>/.test(h) && (h.match(/data-lb-sup="[^"]*" checked/g) || []).length === 1 && /lb-end/.test(h));
st.off.clear(); const c = LB.chosen(B, st, { trips: 1, max: 6, today: '2026-12-30', paper: i => i, lineAt: () => 0 }); check('used all the same: the job knows it had ended', c.suppliers.map(s => s.cells[0].quote.state).sort().join() === 'expired,valid', c.suppliers.map(s => s.cells[0].quote.state));
const w = (id, supplier, total, x) => ({ r: { id, supplier, recordNo: 'Q-' + id, ...x }, v: {}, e: { total, sst: 0 }, off: false, lacks: [], gap: [], open: 0, ask: [] }), C = { types: [], cells: new Map(), disc: new Map(), gap: new Map() };
const b = QB.html({ W: [w('1', 'Alpha Example', 10), w('2', 'Beta Example', 9, { state: 'Expired' })], C }, { ...o, on: i => i === '1', title: '', by: 'kind', open: new Set(), note: '' }); check('the same for an export', /<i class="end">ended/.test(b) && !/Not valid today/.test(b) && (b.match(/ checked/g) || []).length === 1);
check('nothing valid: one sentence, not two', (QB.html({ W: [w('2', 'Beta Example', 9, { state: 'Expired' })], C }, { ...o, on: () => false, title: '', by: 'kind', open: new Set(), note: 'None is valid' }).match(/class="lb-ask/g) || []).length === 1);
// wired in
check('the old list of quotations is gone from Start a job', !/data-pjq-use|data-pjq-tick|data-pjq-lorry|qt-pjq-use/.test(wb) && /qbShow\(el,j,J\)\)\{sheetShow\(\);return\}/.test(wb));
check('the kind of job follows the quotations, one clicked by hand stays', /other&&QS\.dirHand!==key/.test(wb) && /QS\.dirHand=v\.trim\(\)\.length>=3/.test(wb));
check('one box: the number of the old project', /Which old project goes the same way\?/.test(wb) && /id="qtBOld"/.test(wb) && /function oldGo\(v\)/.test(wb) && !/data-fill-trip/.test(wb));
check('Quote Data: a project has them too', /for \(const \[k, n\] of pjAll\(x\)\)/.test(qr) && /\/api\/quote-records\/also/.test(qr) && /\[data-qshare\],\[data-qsharego\]/.test(qr));
// Local Quotes: by project number first, each lorry quotation in one list only
const P2 = [{ ...q, recordNo: 'Q-1' }, { ...q, id: 'c', recordNo: 'Q-3', destination: 'Taiping, Perak' }, { ...old, id: 'd' }], hp = { ...H, head: '<h2>PB0958</h2>', from: () => '', UI: { ...H.UI, field: (n, a, L) => 'STATES ' + L.map(x => x[1]).join(', ') }, stKey: x => x.state === 'Expired' ? 'expired' : 'valid' }, one = loc => g.page({ list: P2, loc: { q: '', size: '', rt: '', st: 'valid', ...loc }, at: 0 }, hp), p1 = one({});
check('a project: its own title, a card for each route: the first open, the others one line (1D55)', /^<h2>PB0958<\/h2>/.test(p1) && !/data-locrt=/.test(p1) && (p1.match(/<header/g) || []).length === 1 && (p1.match(/ql-loc shut/g) || []).length === 1 && !/data-locq/.test(p1));
check('valid, expired, all', /STATES Valid \(2\), Ending in 30 days \(0\), Expired \(1\), All \(3\)/.test(p1), /STATES[^<]*/.exec(p1)); check('one route', (one({ rt: 'Taiping, Perak' }).match(/<header/g) || []).length === 1); check('expired', /Q-2/.test(one({ st: 'ended' })) && !/Q-1/.test(one({ st: 'ended' })));
check('nothing valid: it opens on the expired ones', /Q-2/.test(g.page({ list: [P2[2]], loc: { q: '', size: '', st: 'valid' }, at: 0 }, hp)));
check('two lists, no quotation in both', /const part = loc => once\(list => \{ const L = list\.filter\(x => isLocal\(x\) === loc\)/.test(qr) && /const mine = A\(\), loc = inLoc\(\)/.test(qr) && !/data-qway/.test(qr));
check('a new quotation for another project number does not offer to replace the old one', /!other\(x\) && same\(x\)/.test(qr));
check('English only', !/[\u4e00-\u9fff]/.test(qr) && !/[\u4e00-\u9fff]/.test(read('lorry_board.js')));
console.log(`V1D49 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
