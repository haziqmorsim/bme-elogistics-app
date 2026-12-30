// 1D45 · the quotations of a job are found by its number, its place, its customer; a haulier's list stands for each of its places; a kind of fee is compared with the same sum
const fs = require('fs'), path = require('path');
let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8');
global.window = globalThis; (0, eval)(read('bm_places_data.js'));
const C = require(web('quote_record_calc.js')); globalThis.BMQuoteCalc = C; globalThis.BMProject = require(web('project_no.js'));
const F = require(web('quote_find.js')); globalThis.BMQuoteFind = F; (0, eval)(read('kind_history.js')); const K = globalThis.BMKindHistory;
(0, eval)(read('bm_history_chart.js')); const same = globalThis.BMHistoryChart.same;

// ── found by one word of it
const q = (id, o) => ({ id, recordNo: 'Q-' + id, supplier: 'Orion Lavish Trading', origin: 'Boilermech, Subang', destination: 'Kulim, Kedah', project: 'PB0958', quoteDate: '2026-12-01', state: 'Valid', mode: 'Land', lines: [{ type: 'Lorry 10T', uom: 'TRIP', rate: 1200 }], ...o });
const L = [q(1), q(2, { supplier: 'Quick 2 Go Logistic', destination: 'Example Glove Sdn Bhd, 09000 Kulim', project: 'PB 0958' }), q(3, { destination: 'Ipoh, Perak', project: 'PB0940' }), q(4, { destination: 'Kota Kinabalu, Sabah', project: '' }), q(5, { destination: 'Taiping, Perak', consignee: 'Example Mill Sdn Bhd', project: 'PB0931' })];
const ids = j => F.list(j, L).map(x => x.r.id + x.k[0]).join();
check('by the project number, however it is typed', ids({ project: 'pb-0958' }) === '1p,2p' && ids({ project: 'PB0958 (boiler 2)' }) === '1p,2p', ids({ project: 'pb-0958' }));
for (const d of ['Kulim', 'kulim, kedah', 'KULIM HI-TECH PARK', 'Kuilm', 'Example Glove, Kulim']) check('by where it goes: ' + d, F.list({ destination: d }, L).filter(x => x.n >= 70).map(x => x.r.id).sort().join() === '1,2', ids({ destination: d }));
check('by the customer or the site alone', ids({ customer: 'Example Mill' }) === '5w' && ids({ site: 'EXAMPLE GLOVE SDN BHD' }) === '2w', [ids({ customer: 'Example Mill' }), ids({ site: 'EXAMPLE GLOVE SDN BHD' })]);
check('our own name is no customer', ids({ customer: 'Boilermech Sdn Bhd' }) === '', ids({ customer: 'Boilermech Sdn Bhd' }));
check('another town is another trip', !F.list({ destination: 'Kota Bharu' }, L).some(x => x.n >= 70) && F.place('Shanghai, China', 'Ningbo, China') < 3 && F.place('Busan, South Korea', 'Durban, South Africa') === 0);
check('one town for a price, not the next one', F.one('Kulim', 'Kulim, Kedah') && !F.one('Port Klang', 'Shah Alam') && F.one('Malacca', 'Melaka') && F.norm('malaccca') === 'MELAKA');

// ── a haulier's list with prices for several places
const list = q('p', { supplier: 'Quick 2 Go Logistic', consignee: 'Example Glove', quotedTotal: { total: 1200 }, lines: [{ type: 'Lorry 10T', uom: 'TRIP', rate: 1200 }, { type: 'Lorry 40ft', uom: 'TRIP', rate: 1650, alt: true }, { type: 'Lorry 40ft to Taiping, Perak', uom: 'TRIP', rate: 1190, alt: true },
  { type: 'Lorry 10T to Taiping, Perak', uom: 'TRIP', rate: 870, alt: true }, { type: 'Lorry 10T from Rawang', uom: 'TRIP', rate: 1100, alt: true }, { type: 'Additional pick up point', uom: 'UNIT', rate: 100, cond: 'if' }] });
const T = C.trips(list), rates = r => r.lines.filter(l => !l.cond).map(l => l.type + ' ' + l.rate + (l.alt ? ' alt' : '')).join('; ');
check('one quotation for each place', T.length === 3 && T.map(r => r.id).join() === 'p,p~2,p~3' && T.every(r => r.paperId === 'p'), T.map(r => r.id));
check('each with its own prices', rates(T[0]) === 'Lorry 10T 1200; Lorry 40ft 1650 alt' && rates(T[1]) === 'Lorry 40ft 1190; Lorry 10T 870 alt' && T[1].destination === 'Taiping, Perak' && T[2].origin === 'Rawang' && rates(T[2]) === 'Lorry 10T 1100', T.map(rates));
check('the extra charges are for all of them, the lines keep their place in the paper', T.every(r => r.lines.some(l => l.cond === 'if')) && T[1].lines[0].at === 2 && T[0].also.join('; ') === 'to Taiping, Perak; from Rawang', T[0].also);
check('any other quotation stays itself', C.trips(L[0])[0] === L[0] && C.trips(q(9, { mode: 'FCL', lines: [{ type: 'Haulage 40ft trailer to Kulim', uom: 'TRIP', rate: 900 }] })).length === 1 && C.trips(q(9, { lines: [{ type: 'Lorry 10T to Kulim', uom: 'TRIP', rate: 900 }] })).length === 1);
const of = j => F.list(j, T).map(x => x.r.id + ' ' + x.k).join();
check('its project number brings up the place the job goes to', of({ project: 'PB0958', destination: 'Taiping' }) === 'p~2 project' && of({ project: 'PB0958' }) === 'p project' && of({ project: 'PB0958', destination: 'Kulim' }).startsWith('p project'), [of({ project: 'PB0958', destination: 'Taiping' }), of({ project: 'PB0958' })]);
check('the place alone finds it', of({ destination: 'Taiping' }) === 'p~2 trip', of({ destination: 'Taiping' }));

// ── a kind of fee
const sea = (id, sup, ocean, thc, o) => ({ id, recordNo: 'Q-' + id, supplier: sup, mode: 'FCL', origin: 'Port Klang', destination: 'Jakarta, Indonesia', quoteDate: '2026-11-0' + id, state: 'Valid', cargo: {}, lines: [{ type: 'Ocean freight 40HC', uom: 'CONT', rate: ocean, currency: 'MYR' }, { type: 'Terminal handling charge 40HC', uom: 'CONT', rate: thc, currency: 'MYR' }, { type: 'Seal fee', uom: 'CONT', rate: 50, currency: 'MYR' }], ...o });
const R = [sea(1, 'Alpha Line', 3000, 600), sea(2, 'Beta Line', 2800, 620), sea(3, 'Beta Line', 2700, 610, { origin: 'Penang' }), sea(4, 'Gamma Line', 0, 0, { lines: [{ type: 'Ocean freight 20GP', uom: 'CONT', rate: 1500, currency: 'MYR' }, { type: 'Terminal handling charge 20GP', uom: 'CONT', rate: 400, currency: 'MYR' }] })];
const part = (d, a, r, n, u) => ({ d, a, r, q: n, u }), bid = (id, parts) => ({ rate: String(parts.reduce((t, p) => t + p.a, 0)), qty: '1', uom: 'LOT', quote: { src: 'qr', id, per: 'LOT', parts } });
const doc = { id: 'j', meta: { origin: 'Port Klang', destination: 'Jakarta' }, suppliers: [{ id: 'a', name: 'Alpha Line' }], sections: [{ rows: [{ id: 'f', name: 'Freight & surcharges', bids: { a: bid(1, [part('Ocean freight 40HC', 6000, 3000, 2, 'CONT')]) } }, { id: 'p', name: 'Port & handling', bids: { a: bid(1, [part('Terminal handling charge 40HC', 1200, 600, 2, 'CONT'), part('Seal fee', 100, 50, 2, 'CONT')]) } }] }] };
const row = i => doc.sections[0].rows[i], J = K.facts(doc, R), hist = K.history(doc, row(1), R, false);
check('what the job ships is told from its prices', J && J.load === '40HC' && J.cargo.conts === 2, J);
check('the same sum of the earlier quotations, for the same cargo', hist.suppliers.length === 1 && hist.suppliers[0].supplier === 'Beta Line' && hist.suppliers[0].points[0].rate === 1340 && hist.left.route === 1 && hist.left.size === 1, hist);
check('its own paper is not its history', !hist.suppliers.some(s => s.supplier === 'Alpha Line'));
check('any route: each with its own', K.history(doc, row(1), R, true).suppliers[0].n === 2);
check('the fees in it, one by one', K.fees(row(1), doc.suppliers).map(f => f.name + ' ' + f.bids.a.rate + '/' + f.uom).join('; ') === 'Terminal handling charge 40HC 600/CONT; Seal fee 50/CONT' && K.kindOf({ name: 'THC' }) === '');
check('a price changed by hand is no sum any more', K.partsOf({ ...row(1).bids.a, rate: '999' }).length === 0);
globalThis.BMJobLorryPick = { records: () => R };
check('a job made before kept the words only: the unit is the one of the quotation', JSON.stringify(K.partsOf({ rate: '6000', qty: '1', uom: 'LOT', quote: { src: 'qr', id: 1, per: 'LOT', vehicle: 'Ocean freight 40HC 6,000.00' } })) === '[{"name":"Ocean freight 40HC","amount":6000,"rate":3000,"qty":2,"uom":"CONT"}]');

// ── one supplier under two spellings, never two that begin alike
check('Orion = ORION LOGISTICS SDN BHD', same('Orion', 'ORION LOGISTICS SDN BHD') && same('Quick2Go', 'Quick 2 Go Logistic') && same('Beta Shipping (M) Sdn Bhd', 'BETA SHIPPING'));
check('Beta is not Betamax, nor Alpha Marine is Alpha Machinery', !same('Beta', 'Betamax Logistics') && !same('Alpha', 'Alpha Machinery Hire') && !same('', 'Beta'));

// ── the page puts the cursor in Project No. itself: no list opens over the other fields until it is clicked or typed in
{ const on = {}, el = () => ({ style: {}, classList: { add() {}, remove() {}, toggle() {} }, setAttribute() {}, removeAttribute() {}, addEventListener() {}, appendChild() {}, append() {}, querySelectorAll: () => [], querySelector: () => null, contains: () => false, getBoundingClientRect: () => ({ left: 0, top: 0, bottom: 20, width: 200 }), remove() {}, isConnected: true });
  const input = { ...el(), value: '', addEventListener: (k, f) => (on[k] = on[k] || []).push(f) }; let asked = 0;
  globalThis.document = { activeElement: input, createElement: el, body: el(), documentElement: el(), addEventListener() {}, getElementById: () => null }; globalThis.addEventListener = globalThis.addEventListener || (() => {}); globalThis.innerHeight = 800; globalThis.innerWidth = 1200;
  const P = require(web('bm_pick.js')); P.attach(input, { items: () => { asked++; return []; } }); input._quiet = true;
  P.show(input); check('quiet: nothing is asked for a list', asked === 0, asked);
  on.click.forEach(f => f({})); check('a click ends it', input._quiet === false);
  input._quiet = true; on.blur.forEach(f => f({})); check('leaving the field ends it too', input._quiet === false);
}

// ── said plainly on the page
const ja = read('job_analysis.js'), hc = read('bm_history_chart.js');
check('Analysis says what counts and what is left out, and lists it', /Same route, same way round/.test(ja) && /Not shown: \$\{esc\(text\)\}/.test(ja) && /function leftList\(\)/.test(ja) && !/⇄/.test(hc));
check('nothing is kept from the last time it was opened', /S\.cache\.clear\(\);S\.kmCache\.clear\(\)/.test(ja));
const wb = read('quotation_workbench.js'), qr = read('quote_records.js');
check('the form says what each lorry comes to, trip by trip', /P = C\(\)\.trips \? C\(\)\.trips\(rec\) : \[rec\]; if \(P\.length > 1\) return checkTrips\(rec, P\);/.test(qr) && /Prices for \$\{P\.length\} trips/.test(qr));
check('the first field of a new job is quiet, and the note names the place that was typed', /function qsFirst\(\)\{const i=\$\('#qtBProject'\);if\(i\)\{i\._quiet=true;/.test(wb) && /function pjqTo\(j,L\)/.test(wb));
check('a trip in the words of a fee', JSON.stringify(C.awayOf({ type: 'Transport from Klang to Kulim, Kedah by 10T lorry', rate: 5 })) === JSON.stringify({ to: 'Kulim, Kedah', from: 'Klang', name: '10T lorry' }));
// ── a lorry with no price yet, and a price that a scan could not read
const soon = q('o', { lines: [{ type: 'Lorry 10T', uom: 'TRIP', rate: 700 }, { type: 'Lorry 5T', uom: 'TRIP', rate: null, cond: 'tba' }, { type: 'Lorry 40ft to Seremban', uom: 'TRIP', rate: 1960, alt: true },
  { type: 'Lorry 10T to Seremban', uom: 'TRIP', rate: '', cond: '' }, { type: 'Lorry 3T to Muar, Johor', uom: 'TRIP', rate: null, cond: 'tba' }, { type: 'Overnight', uom: 'DAY', rate: 280, cond: 'if' }] }), S = C.trips(soon);
check('an open price stays with its own place, and makes no trip of its own', S.length === 2 && S[0].lines.map(l => l.type).join() === 'Lorry 10T,Lorry 5T,Overnight' && S[1].destination === 'Seremban' && S[1].lines.map(l => l.type).join() === 'Lorry 40ft,Lorry 10T,Overnight', S.map(r => r.lines.map(l => l.type)));
check('a lorry without a price is no price for that lorry', C.loads(S[0]).join() === 'LORRY 10T' && C.loads(S[1]).join() === 'LORRY 40FT'.replace('FT', 'ft'), S.map(r => C.loads(r)));
const marks = (0, eval)('(' + /const markDoubts = (\(lines, list\) => \{.*\});\n/.exec(qr)[1] + ')');
const M = marks([{ type: 'Lorry', rate: 700 }, { type: 'Lorry', rate: 920 }, { type: 'Lorry 5T', rate: 810 }, { type: 'Lorry 5T', rate: '', cond: 'tba' }], [{ amount: '920.00', text: 'Lorry', other: [] }, { amount: 'no price', text: 'Lorry 5T', other: [] }]);
check('the mark stands on the price it is about', !M[0].doubt && !!M[1].doubt && !M[2].doubt && !!M[3].doubt && M[3].unreadable === true && M[3].cond === '', M);
// ── Local Quotes (asked): one lorry of the paper, found by the project number or the place, and its size
{ (0, eval)(read('local_quotes.js')); const LQ = globalThis.BMLocalQuotes, t = (type, rate, o) => ({ type, uom: 'TRIP', rate, sst: true, ...o });
  const big = q('L1', { supplier: 'Orion Lavish Trading', quoteRef: 'OLT26-M027', sstPercent: 6, lines: [t('Transportation, 40 ft lorry, below 22T', 1450), t('Transportation, 24 ft lorry, below 10T', 1350, { alt: true }), t('Transportation, 15 ft lorry, below 5T', 1100, { alt: true }),
    t('Transportation, 13 ft lorry, below 3T', 1000, { alt: true }), t('Transportation, 11 ft lorry, below 1T', 750, { alt: true }), t('Additional pick up point (40ft)', 200, { cond: 'if' }), t('Additional pick up point (<10T)', 100, { cond: 'if' })] });
  const two = q('L2', { supplier: 'Quick 2 Go Logistic', project: 'pb 0958', lines: [t('Lorry 10T', 1200), t('Lorry 40ft', 1650, { alt: true })] }), far = q('L3', { project: 'PB0940', destination: 'Ipoh, Perak', lines: [t('Low loader 40ft', 2600), t('Lorry 5T', 800, { alt: true })] });
  const none = [q('S', { mode: 'FCL', lines: [{ type: 'Ocean freight 40HC', uom: 'CONT', rate: 3000 }] }), q('E', { lines: [t('Lorry 10T', 990)], state: 'Expired' })];
  const all = LQ.rows([big, two, far, none[0]]), say = x => LQ.find(all, x).rows.map(w => `${w.x.id} ${LQ.lorry(w)} ${w.rate}`).join('; ');
  check('every lorry on a line of its own, nothing by sea among them', all.length === 9 && !all.some(w => w.x.id === 'S'), all.map(w => w.x.id + w.name));
  for (const [x, want] of [['PB0958 40ft', 'L1 40ft, below 22T 1450; L2 40ft 1650'], ['0958 24ft', 'L1 24ft, below 10T 1350; L2 10T 1200'], ['pb0958 5T', 'L1 15ft, below 5T 1100'], ['Kulim 10T', 'L1 24ft, below 10T 1350; L2 10T 1200'], ['kulim 10 ton lorry', 'L1 24ft, below 10T 1350; L2 10T 1200'], ['Kuilm 1t', 'L1 11ft, below 1T 750'], ['OLT26-M027 13 feet', 'L1 13ft, below 3T 1000'], ['quick2go 40ft', 'L2 40ft 1650'], ['ipoh', 'L3 Low loader 40ft 2600; L3 5T 800'], ['perak low loader', 'L3 Low loader 40ft 2600']])
    check('found: ' + x, say(x) === want, say(x));
  const no = LQ.find(all, 'PB0958 45ft'); check('a size nobody quoted is said, the others stay', no.near && no.rows.length === 7, no.rows.length); check('no such project', !LQ.find(all, 'PB7777 40ft').rows.length);
  const by = f => all.find(w => w.x.id === 'L1' && w.f === f).extra.map(e => e.rate).join(); check('the extra charge of this lorry, not of another', by(40) === '200' && by(24) === '100' && by(11) === '100', [by(40), by(24), by(11)]);
  const G = LQ.groups(LQ.find(all, 'PB0958').rows, r => r.destination), low = G.flatMap(g => g.rows).filter(w => w.low).map(w => w.x.id + w.rate).sort().join(); check('one trip together, the lowest of each size marked', G.length === 1 && low === 'L11450,L21200', [G.length, low]);
  const P = read('local_quotes.js'), pr = read('quotation_workbench.js'), pick = read('job_lorry_pick.js');
  check('the line starts a job with that lorry only', /want: \{ load: w\.load, ids: \[w\.r\.id\] \}/.test(qr) && /data-locjob/.test(P));
  check('Start a job shows which lorry it takes, and lets it be changed', /data-pjq-lorry/.test(pr) && /LP0\(\)\.setLoad\(k\)/.test(pr) && /function atLoad\(r,k\)/.test(pick));
  check('the tab is there', /data-rq="local"/.test(read('request_view.js')) && /Local Quotes/.test(read('lorry_view.js')));
  // what a scan costs is not for the people who use the page
  for (const f of ['quote_records.js', 'local_quotes.js', 'quotation_workbench.js', 'quote_aligner.js'].filter(f => fs.existsSync(web(f)))) check('nothing about AI credit: ' + f, !/AI credit|US\$\$?\{|readCost/.test(read(f)), f);
  check('nor in the answer of the server', /got\.pop\(['"]cost['"], ?None\)/.test(fs.readFileSync(path.join(__dirname, '../../server.py'), 'utf8')));
}
console.log(`V1D45 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
