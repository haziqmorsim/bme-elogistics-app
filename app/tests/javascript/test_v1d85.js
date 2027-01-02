/* 1D85 · the person chooses the job and the supplier of an invoice; the fees of the invoice stand beside the fees of the job and can be moved by hand;
   the manager approves, then the COO. Synthetic data only. */
const fs = require('fs'), path = require('path'), W = path.join(__dirname, '..', '..', 'web'), web = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 700)); } };
globalThis.BMProject = globalThis.BMProject || require(path.join(W, 'project_no.js')).BMProject || require(path.join(W, 'project_no.js'));
const K = require(path.join(W, 'invoice_pick.js')), B = require(path.join(W, 'fee_match_board.js')), text = s => String(s).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
// ── which job ──
const job = (id, no, project, dest, more) => ({ id, quotationNumber: no, project, destination: dest, origin: 'Boilermech, Subang', customer: '', direction: 'Export', status: 'Finalized', approvedAt: '2027-01-04T02:00:00Z', formerNumbers: [], workOrders: [],
  suppliers: [{ id: 's1', name: 'Beta Shipping Example Sdn Bhd', role: 'chosen' }], invoices: [], waiting: true, ...more });
const J = [job('a', 'J2701-01', 'PB0981', 'Jakarta, Indonesia', { workOrders: ['WO-2701-004'], suppliers: [{ id: 's1', name: 'Beta Shipping Example Sdn Bhd', role: 'chosen' }, { id: 'svc:x', name: 'Omega Fumigation Example', role: 'service', what: 'Fumigation' }] }),
  job('b', 'J2701-02', 'PB0982 / PB0983', 'Penang', { direction: 'Local', approvedAt: '2027-01-06T02:00:00Z' }), job('c', 'J2701-11', 'MP0099T', 'Kuantan, Pahang', { status: 'Preparing', waiting: false, suppliers: [{ id: 'z', name: 'Zeta Transport Example', role: '' }] }),
  job('d', 'J2612-07', 'PB0959', 'Kulim', { invoices: [{ ref: 'INV-1', supplierId: 's1' }], waiting: false, formerNumbers: ['J2612-05'] })];
const ids = t => K.find(J, t).map(x => x.j.id).join('');
check('by the project number, however it is typed', globalThis.BMProject && ['PB0981', 'pb 981', 'PB-0981', ' pb0981 '].every(t => ids(t)[0] === 'a') && ids('PB0983')[0] === 'b', ['pb 981', 'PB-0981', 'PB0983'].map(ids));
check('by the job number, an older one, or a work order', ids('J2701-2') === 'b' && ids('2701-11')[0] === 'c' && ids('J2612-05')[0] === 'd' && ids('WO-2701-004')[0] === 'a', ['J2701-2', '2701-11', 'J2612-05', 'WO-2701-004'].map(ids));
check('by a place or a supplier', ids('kuantan') === 'c' && ids('zeta') === 'c' && ids('omega') === 'a', [ids('kuantan'), ids('zeta')]);
check('nothing typed, nothing known', ids('') === '' && ids('qqqq') === '');
check('before anything is typed: the likely one of the paper and the one that was changed, not all the jobs that wait (1D86)', K.first(J, { likely: [{ id: 'd', why: 'x' }], before: { id: 'c' } }).map(x => x.j.id).join('') === 'dc' && K.first(J, {}).length === 0 && K.first(J, { likely: [] }).length === 0, K.first(J, {}).map(x => x.j.id));
check('a row: project, job no., where to, who', /PB0981.*J2701-01.*Jakarta, Indonesia/.test(text(K.rows([{ j: J[0] }], { at: 0 }))) && /No invoice yet/.test(text(K.rows([{ j: J[0] }], { at: 0 }))) && /1 invoice so far/.test(text(K.rows([{ j: J[3] }], { at: 0 }))) && /Not approved yet/.test(text(K.rows([{ j: J[2] }], { at: 0 }))), text(K.rows([{ j: J[0] }, { j: J[2] }, { j: J[3] }], { at: 0 })));
const S = K.sups(J[0], { at: 's1', printed: 'BETA SHIPPING EXAMPLE SDN. BHD.' });
check('who can have sent it: the approved one and the service, the one on the paper is marked', /Beta Shipping Example Sdn Bhd Approved for this job on the invoice/.test(text(S)) && /Omega Fumigation Example Fumigation/.test(text(S)) && /data-vp-sup="svc:x"/.test(S) && (S.match(/aria-checked="true"/g) || []).length === 1, text(S));
check('a firm is the same with or without Sdn Bhd', K.sameFirm('Beta Shipping Example Sdn. Bhd.', 'BETA SHIPPING EXAMPLE') && !K.sameFirm('Beta Shipping Example', 'Alpha Shipping Example') && !K.sameFirm('', ''));
const o = { project: 'PB0981', job: 'J2701-01', supplier: 'Beta Shipping Example Sdn Bhd', printed: ['PB0981'] }, yes = { nameScore: 1, projectMatch: true, feeMatches: 6, feeCount: 6 };
check('the paper agrees', K.agrees({}, { chosen: yes }, o)[0].tone === 'ok' && /Project PB0981 and Beta Shipping Example Sdn Bhd are on the invoice/.test(K.agrees({}, { chosen: yes }, o)[0].text));
const other = why => K.agrees({}, { chosen: { ...yes, projectMatch: false }, other: { why, quotationId: 'b', supplierId: 's1', supplierName: 'Gamma Heavy Lift Example', project: 'PB0982', quotationNumber: 'J2701-02', feeMatches: 5, feeCount: 6, reasons: [] } }, { ...o, printed: ['PB0982'] })[0];
check('the paper speaks for another job or supplier: it is said, and one press takes that one', ['work', 'job', 'project', 'fees'].every(w => other(w).tone === 'bad' && other(w).use.quotationId === 'b' && /J2701-02/.test(other(w).use.label)) && other('supplier').use.label === 'Gamma Heavy Lift Example' && /You chose PB0981/.test(other('project').text), ['work', 'job', 'project', 'fees', 'supplier'].map(other));
check('a paper without a number: only a note', K.agrees({ supplier: 'Beta Shipping Example' }, { chosen: { ...yes, projectMatch: false } }, { ...o, printed: [] })[0].tone === 'note');
// ── the fees of the invoice beside the fees of the job ──
const rec = { quoteFeeOptions: [{ id: 'q1', description: 'Terminal handling charge (THC)', qty: 2, uom: 'CONT', rate: 800, total: 1600 }, { id: 'q2', description: 'B/L fee', qty: 1, uom: 'BL', rate: 180, total: 180 }, { id: 'q3', description: 'Customs clearance', qty: 1, uom: 'SET', rate: 350, total: 350 }, { id: 'g', group: true, description: 'sum', total: 2130 }],
  lines: [{ id: 'a', description: 'THC ABCU1234567', quantity: 1, uom: 'CONT', netRM: 800, quoteRowId: 'q1' }, { id: 'b', description: 'THC ABCU7654321', quantity: 1, uom: 'CONT', netRM: 850, quoteRowId: 'q1' }, { id: 'c', description: 'EXPORT DECLARATION', quantity: 1, uom: 'SET', netRM: 380, quoteRowId: '', maybe: { id: 'q3', description: 'Customs clearance' } }] };
const M = B.model(rec); check('each fee of the job with its rows, and those the job does not have', M.rows.map(r => r.q.id + r.lines.length).join() === 'q12,q20,q30' && M.none.map(r => r.id).join() === 'c', M.rows.map(r => r.q.id + r.lines.length));
check('before it is dropped: what the difference would be', B.would(rec, 'c', 'q3').diff === 30 && B.would(rec, 'c', 'q2').diff === 200 && B.would({ ...rec, lines: [{ ...rec.lines[0], quoteRowId: '' }] }, 'a', 'q1').diff === 0, [B.would(rec, 'c', 'q3'), B.would(rec, 'c', 'q2')]);
const figs = new Map([['a', { part: '1 of 2 CONT', quote: 800, className: 'matched' }], ['b', { part: '1 of 2 CONT', quote: 800, className: 'variance' }], ['c', { className: 'unquoted' }]]);
const draw = (r, more) => B.html(r, { job: 'J2701-01', invoice: 'INV-1', figs, can: () => true, move: true, pill: () => ['OK', 'ok'], says: f => f.part || '', pick: '', ...more }), H = draw(rec), T = text(H);
check('two containers together: +RM 50.00 for both', /\+RM 50\.00 \+3\.1% 2 together: RM 1,650\.00/.test(T), T);
check('… at the quoted price they are simply the same', /Same 2 together(?!:)/.test(text(B.html({ ...rec, lines: [rec.lines[0], { ...rec.lines[1], netRM: 800 }] }, { job: 'J', invoice: 'I', figs, can: () => true, move: true, pill: () => ['OK', 'ok'], says: () => '', pick: '' }))));
check('… one of two is at the same rate', /Same rate 1 of 2 CONT/.test(text(draw({ ...rec, lines: [rec.lines[0]] }))), text(draw({ ...rec, lines: [rec.lines[0]] })));
check('a fee that the job may have under another name: the person is asked', /Is it Customs clearance of the job\? Yes, compare them/.test(T) && /data-fb-yes="q3" data-fb-for="c"/.test(H));
check('… not when it cannot be moved any more', !/data-fb-yes/.test(draw(rec, { move: false })) && !/data-fb-pick/.test(draw(rec, { move: false })));
check('a fee that is not on the invoice says so', /B\/L fee 1 BL RM 180\.00 not on this invoice/.test(T), T);
check('the words are safe', !/<script>/.test(draw({ ...rec, lines: [{ ...rec.lines[2], description: '<script>x</script>', maybe: { id: 'q3', description: '<script>y</script>' } }] })));
check('quantity and rate, the rate only where it gives the amount', B.times(2, 'CONT', 5100, 2550) === '2 CONT \u00d7 RM 2,550.00' && B.times(1, 'SET', 180, 180) === '1 SET' && !/RM/.test(B.times(2, 'CONT', 5101.5, 2550) === '2 CONT' ? '' : 'x'), [B.times(2, 'CONT', 5100, 2550), B.times(1, 'SET', 180, 180), B.times(2, 'CONT', 5101.5, 2550)]);
// ── the way of an invoice on the page ──
const iv = web('invoice_verification.js'), page = web('invoice_verification.html');
const steps = (/const steps=`<ol class="vx-steps"[^\n]*/.exec(iv) || [''])[0], at = ['Scanned', 'Checked', 'Approved by the Manager', 'Approved by the COO', 'Added to Journey'].map(x => steps.indexOf(x));
check('five steps, the COO after the manager', at.every((v, i) => v > 0 && (!i || v > at[i - 1])), at);
check('the COO approves or sends back with a reason', /Approve the invoice/.test(iv) && /return_coo/.test(iv) && /coo_approve/.test(iv));
check('the page takes the job, the supplier, then the file', ['vpJob', 'vpSup', 'vpFile'].map(x => page.indexOf(`id="${x}"`)).every((v, i, a) => v > 0 && (!i || v > a[i - 1])), ['vpJob', 'vpSup', 'vpFile'].map(x => page.indexOf(`id="${x}"`)));
check('the new pieces are loaded', /invoice_pick\.js/.test(page) && /fee_match_board\.js/.test(page) && /invoice_pick\.css/.test(page) && /fee_match_board\.css/.test(page));
const sheet = web('invoice_sheet.js'); check('printed: who checked it, the manager, the COO', /Approved by the Manager/.test(sheet) && /Approved by the COO/.test(sheet));
// ── how it is made ──
for (const f of ['invoice_pick.js', 'fee_match_board.js', 'invoice_pick.css', 'fee_match_board.css']) { const s = web(f); check(f + ': English only, no glass, nothing sticks, no plain black', !/[\u4e00-\u9fff]/.test(s) && !/backdrop-filter|position:\s*(?:sticky|fixed)|rgba\(0,\s*0,\s*0/.test(s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/[^}]*\.fb-ghost[^}]*\}/g, '')), f); }
console.log(`1D85: ${P} passed, ${F} failed`); if (F) process.exit(1);
