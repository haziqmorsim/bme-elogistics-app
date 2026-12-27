/* 1D21 · The whole system used like a person uses it: "what if …" on every page. The Back button and F5, the sign-in that ran out,
   two people changing fees at once, the form of a fee, long lists, the words on the page. Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8'), J = JSON.stringify;
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : J(i)).slice(0, 700)); } };
const html = read('index.html'), between = (s, a, b) => { const i = s.indexOf(a); if (i < 0) throw new Error('not found: ' + a); const j = s.indexOf(b, i + a.length); return s.slice(i, j < 0 ? undefined : j); };
const wait = ms => new Promise(r => setTimeout(r, ms));

/* ── a browser, enough of it for bm_back.js: tabs, a history with Back, the pages' own "back" buttons and windows ── */
function workspace(state) {
  const on = {}, seen = new Set(), obs = [], fire = (t, e = {}) => { let stop = false; e.stopImmediatePropagation = () => { stop = true; }; for (const f of on[t] || []) { if (stop) break; f(e); } };
  const tabs = ['journey', 'insights', 'packing', 'lorry', 'quotation'].map(v => ({ dataset: { view: v }, hidden: false, disabled: false, on: v === 'journey', classList: { contains: () => false }, click() { fire('click', {}); W1.show(v); } }));
  const H = { L: [{ s: state || null, u: '#' }], i: 0, get state() { return this.L[this.i].s; }, put(s, u) { return { s, u: u === undefined ? this.L[this.i].u : u }; },
    pushState(s, t, u) { this.L = [...this.L.slice(0, this.i + 1), this.put(s, u)]; this.i++; loc.href = this.L[this.i].u; }, replaceState(s, t, u) { this.L[this.i] = this.put(s, u); loc.href = this.L[this.i].u; },
    back() { if (!this.i) { H.left = true; return; } this.i--; loc.href = this.L[this.i].u; fire('popstate', { state: this.state }); fire('hashchange', {}); } };
  const loc = { href: '#', get hash() { return this.href.startsWith('#') && this.href.length > 1 ? this.href : ''; } };
  const vis = o => Object.assign({ disabled: false, getClientRects() { return this.off ? [] : [1]; }, getBoundingClientRect: () => ({ width: 100, height: 30, right: 200, left: 10 }), contains: () => false, dispatchEvent(e) { this.keys = (this.keys || 0) + 1; this.off = e.key === 'Escape'; return true; } }, o);
  const W1 = { H, loc, fire, parts: [], windows: [], show(v) { tabs.forEach(t => { t.on = t.dataset.view === v; }); H.replaceState(null, '', v === 'packing' ? '#packing' : v === 'lorry' ? '#lorry' : '#'); obs.forEach(f => f()); }, active: () => (tabs.find(t => t.on) || {}).dataset?.view };
  const doc = { readyState: 'complete', body: { classList: { contains: () => false } }, activeElement: null, addEventListener() {},
    querySelector: s => /viewtab\.active/.test(s) ? tabs.find(t => t.on) || null : /data-view="(\w+)"/.test(s) ? tabs.find(t => t.dataset.view === /data-view="(\w+)"/.exec(s)[1]) || null : s === '.viewtabs' ? {} : null,
    querySelectorAll: s => /aria-modal/.test(s) ? W1.windows : /backLibrary/.test(s) ? W1.parts : /viewtab/.test(s) ? tabs : [] };
  const window = { history: H, addEventListener: (t, f) => { (on[t] = on[t] || []).push(f); }, MutationObserver: class { constructor(f) { obs.push(f); } observe() {} }, getComputedStyle: () => ({ visibility: 'visible', opacity: '1' }), innerWidth: 1300, KeyboardEvent: class { constructor(t, o) { Object.assign(this, o); } } };
  doc.defaultView = window; [W1.add = (l, o) => { const e = vis(o); e.ownerDocument = doc; l.push(e); return e; }];
  vm.runInNewContext(read('bm_back.js'), { window, document: doc, location: loc, MutationObserver: window.MutationObserver, innerWidth: 1300, setTimeout, Number, console });
  W1.api = window.BMBack; return W1;
}
(async () => {
  const w = workspace(), at = () => w.active() + ' ' + J(w.api.at());
  check('the page the workspace starts on is step 0', at() === 'journey {"view":"journey","n":0}', at());
  w.fire('click', {}); check('… it gets its twin at the first click', w.H.L.length === 2 && w.api.at().n === 1, w.H.L);
  w.show('insights'); w.show('packing'); await wait(5);
  check('each page that is opened is a step, with its own address', at() === 'packing {"view":"packing","n":3}' && J(w.H.L.map(x => [x.s.bmv, x.u])) === J([['journey', '#'], ['journey', '#'], ['insights', '#'], ['packing', '#packing']]), w.H.L);
  w.H.back(); await wait(80); check('Back shows the page that was open before', w.active() === 'insights' && w.api.at().n === 2 && !w.H.left, at());
  w.H.back(); await wait(80); check('… and the one before', w.active() === 'journey' && w.api.at().n === 1, at());
  w.H.back(); await wait(80); check('… from the first page it leaves the system, as before', w.H.left === true, at());
  // what stands open on the page is closed first
  const o = workspace(); o.fire('click', {}); o.show('insights'); o.show('quotation'); await wait(5);
  let closed = 0; const back = o.add(o.parts, { click() { closed++; this.off = true; } }), dlg = o.add(o.windows, {});
  o.H.back(); await wait(30); check('Back closes the window that stands open, the page stays', dlg.off && !closed && o.active() === 'quotation' && o.api.at().n === 3, [dlg.keys, closed, o.active(), o.api.at()]);
  o.H.back(); await wait(30); check('… then the opened job (with its own question), the page stays', closed === 1 && o.active() === 'quotation' && o.H.L.length === 4, [closed, o.active(), o.H.L.length]);
  o.H.back(); await wait(80); check('… then goes to the page before', o.active() === 'insights', o.api.at());
  // F5
  const f = workspace({ bmv: 'insights', bmn: 4 }); await wait(90); check('F5 stays on the page that was open', f.active() === 'insights' && J(f.api.at()) === '{"view":"insights","n":4}' && f.H.L.length === 1, [f.active(), f.api.at(), f.H.L]);
  f.show('packing'); check('… what the workspace opens by itself before a click is no step', f.H.L.length === 1, f.H.L);
  // the pages inside Quote Data keep the step of the whole page
  check('Quote Data keeps the step on its own pages', /bmv: s\.bmv, bmn: s\.bmn/.test(read('quote_data_ui.js')) && html.includes('<script src="bm_back.js?v=1D21"></script>'));

  /* ── the session ran out while a page is open ── */
  { let asked = 0, sent = []; const reply = (s, o) => ({ ok: s < 400, status: s, clone() { return this; }, json: async () => o });
    let live = false; const c = { URL, Headers, Object, Promise, String, console, setTimeout, addEventListener() {}, location: { href: 'http://x/index.html', origin: 'http://x', hash: '', replace() { asked = 'left'; } }, document: { querySelectorAll: () => [], getElementById: () => null, addEventListener() {} } };
    c.window = c; c.fetch = async (u, i) => { sent.push([u, i && i.headers && new Headers(i.headers).get('X-BM-CSRF')]); if (u === '/api/auth/me') return reply(200, { user: { id: 1 }, csrf: 'new' }); return live ? reply(200, { ok: true }) : reply(401, { error: 'Sign in required' }); };
    vm.runInNewContext(read('bm_session.js'), c); await c.window.fetch('/api/auth/me'); await wait(5);
    c.BMSession.again = async () => { asked++; live = true; c.BMSession.csrf = 'new'; return true; };
    const r = await c.window.fetch('/api/state', { method: 'POST', headers: { 'X-BM-CSRF': 'old' } });
    check('a request answered "sign in required" waits for the sign-in and goes out again with the new session', asked === 1 && r.status === 200 && J(sent.filter(x => x[0] === '/api/state').map(x => x[1])) === '["old","new"]', [asked, r.status, sent]); }

  { const sent = [], page = '<h1>504</h1>', reply = (s, type, body) => new Response(body, { status: s, headers: { 'content-type': type } }); let next = () => reply(200, 'application/json', '{"ok":true}');
    const make = up => { const c = { URL, Headers, Response, Object, Array, Math, Uint8Array, JSON, Promise, String, console, setTimeout, addEventListener() {}, location: { href: 'http://x/index.html', origin: 'http://x', hash: '' }, document: { querySelectorAll: () => [], addEventListener() {} } };
      c.window = c; c.parent = up || c; c.fetch = async (u, i) => { sent.push([u, i && i.headers && new Headers(i.headers).get('X-BM-Tab')]); return next(); }; vm.runInNewContext(read('bm_session.js'), c); return c; };
    const a = make(), b = make(), frame = make(a);
    await a.fetch('/api/x', { method: 'POST', body: '1' }); await a.fetch('/api/x', { method: 'DELETE' }); await frame.fetch('/api/x', { method: 'post' }); await b.fetch('/api/x', { method: 'POST' }); await a.fetch('/api/x'); await a.fetch('/other', { method: 'POST' });
    const t = sent.map(x => x[1]); check('every save carries the number of its open page (Jobs inside it has the same one), reading does not', /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(t[0]) && t[1] === t[0] && t[2] === t[0] && t[3] !== t[0] && !t[4] && !t[5], t);
    check('… a new form gets a number of its own', a.BMSession.id() !== a.BMSession.id() && frame.BMSession.id().length === 36);
    next = () => reply(504, 'text/plain', page); let r = await a.fetch('/api/x', { method: 'POST' }), j = await r.json(); check('the hosting answers instead of the server: said in words, the status stays', r.status === 504 && /did not answer in time\. Nothing on this page is lost/.test(j.error), j);
    r = await a.fetch('/api/x'); j = await r.json(); check('… also when a page is read', r.status === 504 && /did not answer in time\. Wait a moment/.test(j.error), j);
    next = () => reply(503, 'application/json', '{"error":"The database is busy"}'); j = await (await a.fetch('/api/x', { method: 'POST' })).json(); check('… what the server itself says is left as it is', j.error === 'The database is busy', j); }

  /* ── two people change fees at the same time ── */
  { const block = between(html, "const BM_STAMPS=new Set(", "window.addEventListener('beforeunload'"), said = {}, el = id => said[id] = said[id] || { textContent: '', hidden: true };
    const c = { console, JSON, Object, Math, Number, Set, Map, Array, String, setTimeout, navigator: { onLine: true }, window: {}, E: el, toast: t => { said.toast = t; }, SERVICES: { '02B': 'Delivery' }, PROJECT_LABELS: {}, baselineIds: new Set([7]), RECORDS: [], byId: new Map(), overrides: {}, archived: {}, history: [], bmStateRevision: null, bmStateWriteQueue: Promise.resolve(), saveSequence: 0, TypeError, Error };
    const fee = (id, net, who) => ({ id, code: '02B', description: 'Fee ' + id, netRM: net, ...(who ? { updatedBy: who } : {}) }); let server = { version: 2, overrides: { 512: fee(512, 10), 513: fee(513, 20) }, archived: {}, history: [], taxonomy: {} }, rev = 1;
    c.validState = s => !!s && s.version === 2; c.getState = () => ({ version: 2, overrides: c.overrides, archived: c.archived, history: c.history, taxonomy: {} });
    c.applyState = s => { c.overrides = s.overrides; c.archived = s.archived; c.history = s.history; c.RECORDS.splice(0, c.RECORDS.length, ...Object.values(s.overrides)); c.byId.clear(); for (const r of c.RECORDS) c.byId.set(+r.id, r); };
    c.fetch = async (u, i) => { if (!i || !i.method) return { ok: true, status: 200, json: async () => ({ state: JSON.parse(J(server)), stateRevision: 'r' + rev }) };
      if (i.headers['X-State-Revision'] !== 'r' + rev) return { ok: false, status: 409, json: async () => ({ error: 'conflict' }) }; server = JSON.parse(i.body); rev++; return { ok: true, status: 200, json: async () => ({ ok: true, stateRevision: 'r' + rev }) }; };
    vm.createContext(c); vm.runInContext(block + ';this.T={touch:(id,w)=>bmTouched.set(id,w),load:(s,r)=>{bmLoaded(s,r);bmBaseTax=bmTaxNow()},persist,failed:()=>bmSaveFailed}', c);
    const open = () => { const s = JSON.parse(J(server)); c.applyState(JSON.parse(J(s))); c.T.load(s, 'r' + rev); };
    const mine = (id, net) => { c.overrides[id] = { ...c.overrides[id], netRM: net }; c.T.touch(id, 'Fee ' + id); };
    open(); server.overrides[513] = fee(513, 99, 'Mira'); rev++; mine(512, 11); await c.T.persist();
    check('two people, two fees: both changes are kept', server.overrides[512].netRM === 11 && server.overrides[513].netRM === 99, server.overrides);
    open(); server.overrides[513] = fee(513, 77, 'Mira'); rev++; mine(513, 55); await c.T.persist();
    check('the same fee: the one saved first is kept, and it is said', server.overrides[513].netRM === 77 && /Not changed: “Fee 513” \(changed by Mira\)/.test(said.mgSaveState.textContent), [server.overrides[513], said.mgSaveState.textContent]);
    open(); server.overrides[514] = fee(514, 5, 'Mira'); rev++; c.overrides[514] = fee(514, 6); c.RECORDS.push(c.overrides[514]); c.T.touch(514, 'New fee'); await c.T.persist();
    check('two new fees with one number: each gets its own', J(Object.values(server.overrides).filter(r => r.id > 513).map(r => [r.id, r.netRM])) === '[[514,5],[515,6]]', server.overrides);
    open(); const good = c.fetch; c.fetch = async () => { throw new TypeError('Failed to fetch'); }; mine(512, 12); await c.T.persist();
    check('no connection: it is said, and "Save again" is there', c.T.failed() && /Not saved yet: no connection/.test(said.mgSaveState.textContent) && said.mgSaveAgain.hidden === false, said.mgSaveState.textContent);
    c.fetch = good; await c.T.persist(); check('… the change is saved when the connection is back', server.overrides[512].netRM === 12 && said.mgSaveAgain.hidden === true); }

  /* ── the form of a fee ── */
  { const c = { Number, Math, Set, String }; vm.runInNewContext(between(html, 'const mgEquip=r=>', 'function showEdit(') + ';this.eq=mgEquip;this.cents=mgCents', c);
    check('the lorry of a fee from an invoice stands in the form', c.eq({ container: '', tonnage: '20T', lengthFt: '40FT' }) === '20T · 40FT' && c.eq({ anchors: { vehicleRatedTonnage: '10T' } }) === '10T' && c.eq({ container: '40HC', tonnage: '20T' }) === '40HC' && c.eq(null) === '');
    const save = between(html, "E('mgForm').addEventListener('submit'", 'function archive(');
    check('… and stays when another field is changed; a new NET takes its SST, its total and its unit price along', save.includes("anchors:{...keepAnchors,...anchors.values}") && save.includes('mgCents(prior.sstRM/prior.netRM*net)') && save.includes('r.unitPriceRM=mgCents(net/(r.quantity||1))') && save.includes("container:lorrySame?prior.container||'':lorryNow.toUpperCase()"));
    check('… an amount of a million is asked about', /Number\(amount\)>=1e6&&.{0,120}for one fee\. Is that right\?|for one fee\. Is that right\?/.test(save));
    check('closing the form asks when something was typed', html.includes("confirm('Close without saving? What you typed is lost.')"));
    check('a fee brought back while the same one is in the list: asked, it would count twice', html.includes('This fee is in the list already: fee #${twin.id}') && html.includes('back counts it twice. Bring it back anyway?')); }

  /* ── long lists ── */
  { const c = {}; vm.runInNewContext(between(html, 'const TABLE_ROWS=200;', "$('tableResults').addEventListener") + ';this.more=tableMore', c); const t = c.more(5018, 200).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    check('the Data Table shows the first 200 rows and says so', t === 'Showing 200 of 5,018 fee records Show 200 more Show all' && c.more(200, 200) === '' && /Showing 201 of 201/.test(c.more(201, 400)) && !/button/.test(c.more(201, 400)), t);
    check('… a new search starts at the top again', html.includes('lim=S.limits.table||TABLE_ROWS') && html.includes('.sort(sorter).slice(0,lim)')); }

  /* ── the lorry of a fee, read from its own words ── */
  { const c = { WeakMap, Set, String, Number, JSON }; vm.createContext(c); vm.runInContext(between(html, 'function bmSpecCategories(', 'function bmEquipmentTags(') + between(read('unit_quantity.js'), 'const lorrySeen=', 'function enrich()') + ';this.lorry=lorry', c);
    const L = (d, k) => c.lorry({ description: d, container: k });
    check('"Transportation 20T 40ft …" is a 20T/40FT lorry; what is typed in its box goes first', L('Transportation 20T 40ft Johor Bahru to Penang') === '20T/40FT' && L('Transportation 20T 40ft', '10T') === '10T' && L('Seal fee') === '', [L('Transportation 20T 40ft Johor Bahru to Penang'), L('Transportation 20T 40ft', '10T'), L('Seal fee')]); }

  /* ── AI Verification ── */
  { const v = read('invoice_verification.js'), c = {}; vm.runInNewContext(between(v, 'const PLU=', '\nfunction msg(') + between(v, 'const vxDay=', '\nconst vxWhen') + between(v, 'function billedOn(', '\nfunction feeDiagnosis') + between(v, 'function projectKeys(', '\nfunction vxProjectHtml') + ';this.x={plu,vxDay,billedOn,projectDiffers}', c); const x = c.x;
    check('"1 fee(s) need" is written as "1 fee needs", "3 fee(s)" as "3 fees"', x.plu('1 fee(s) need a reason') === '1 fee needs a reason' && x.plu('3 fee(s) need a reason') === '3 fees need a reason', [x.plu('1 fee(s) need a reason'), x.plu('3 fee(s) need a reason')]);
    check('dates as 05/01/2027', x.vxDay('2027-01-05') === '05/01/2027' && x.vxDay('') === '' && x.vxDay('January') === 'January');
    check('which invoices charge the same fee', x.billedOn({ rows: [{ invoiceRef: 'A' }, { invoiceRef: 'B' }, { invoiceRef: 'A' }] }) === 'A and B' && x.billedOn({ rows: [{ invoiceRef: 'A' }] }) === 'A');
    check('an invoice that prints another project than its job', x.projectDiffers(['PL3002'], ['PL3001']) && !x.projectDiffers(['PL3001/A'], ['PL3001']) && !x.projectDiffers([], ['PL3001']));
    check('an invoice that is in Journey already: said to the user, to the manager and in the findings', (v.match(/rec\.inJourney/g) || []).length >= 5 && v.includes("again?'Already in Journey':'Ready for Journey'") && v.includes('archive them in Manage Fees'));
    check('one name for one step: Submit to Manager', !v.includes('Complete User Review') && v.includes("actionHtml('user-complete','Submit to Manager')")); }

  /* ── a slow line: what is typed while a form is being saved ── */
  { const wo = read('workorders.js'), dl = read('deliveries.js'), pk = read('packing_board.js'), iv = read('invoice_verification.js');
    const src = between(wo, 'const TYPED=', '/** the form cannot be typed in'), W = {}, c = { W, fromServer: o => ({ ...o }) }; vm.runInNewContext(src + ';this.takeIn=takeIn', c);
    const w = { id: '1', woNo: 'WO26-0001', header: { supplier: 'A' }, lines: [{ description: 'typed since' }], notes: 'n' }, o = { id: '1', woNo: 'WO26-0001', updatedAt: 't2', header: { supplier: 'A' }, lines: [{ description: 'sent' }], notes: '' };
    W.cur = w; W.dirty = true; c.takeIn(o, w, true, 'WO26-0001'); check('work order: words typed since Save was pressed stay, and are not saved yet', W.cur.updatedAt === 't2' && W.cur.lines[0].description === 'typed since' && W.cur.notes === 'n' && W.dirty === true, W.cur);
    W.cur = w; c.takeIn(o, w, false); check('… nothing typed since: it is as the server has it', W.cur.lines[0].description === 'sent' && W.dirty === false);
    const other = { id: '2' }; W.cur = other; check('… an order that was left meanwhile does not come back', c.takeIn(o, w, false) === false && W.cur === other && c.takeIn(o, null, false) === false);
    W.cur = null; check('… nor when the list is shown', c.takeIn(o, null, false) === false && W.cur === null);
    check('work order: somebody else saved it meanwhile: both versions are shown, the person chooses', wo.includes('was changed meanwhile') && wo.includes('data-pick="mine"') && wo.includes('data-pick="theirs"'));
    check('delivery: … the same, also when the page saves by itself (Now, the road distance)', dl.includes('function takeSaved(nd,d,sent,after)') && dl.includes('What you typed since is not saved yet: press Save again') && dl.includes("if(saving)await saving.catch(()=>{})"));
    for (const [f, k] of [['lorry_quotes.js', "${S.saving?' inert':''}"], ['quote_records.js', "${S.busy === 'save' ? ' inert' : ''}"], ['trip_requests.js', "${S.busy==='save'?' inert':''}"], ['fixed_prices.js', "${S.busy?' inert':''}"], ['packing_loadplan.js', "${saving?' inert':''}"], ['admin_accounts.js', 'editor.inert = true']]) check('a form that closes when it is saved cannot be typed in meanwhile: ' + f, read(f).includes(k));
    check('packing plan: a change made while it is being saved is still to be saved', pk.includes('const more=JSON.stringify(at.plan)!==mark;at.dirty=more;'));
    check('AI Verification: the answer about one fee does not take the panel away from the next one', iv.includes('function takeAnswer(rec,lineId)') && !/state\.record=d\.record;render\(\);showSide\(lineId\)/.test(iv));
    const dr = read('driver.js'); check('driver: a note goes into the list at once and is sent from there; a busy server throws nothing away', dr.includes('noteWait.push({cid,text,at:new Date().toISOString()});noteDraft=\'\';saveN();const going=sendNotes(true);') && (dr.match(/if\(later\(e(?:rr)?\)\)/g) || []).length === 3);
    check('jobs: the own save whose answer was lost is not "Someone else changed this job"', read('quotation_workbench.js').includes('SV.tries.includes(svContent(latest))')); }

  /* ── words, windows, colours ── */
  const css = read('bm_cobalt.css'), qr = read('quote_records.js');
  check('"Leave without saving?" of Quote Data stands over the page', /#qrLeave\{position:fixed;inset:0/.test(css) && qr.includes("m.id = 'qrLeave'"));
  check('every window of its own is one for a screen reader (and for Back)', !/setAttribute\('role','dialog'\);ov\.setAttribute\('aria-label'/.test(read('workorders.js') + read('bm_places.js')));
  check('an account without Quote Data does not get it through a link or a job', /function openQuoteRecord\(id\)\{if\(closed\(\)\)return;/.test(read('request_view.js')) && /function go\(msg\)\{if\(closed\(\)\)return;/.test(read('lorry_view.js')) && !read('quotation_workbench.js').includes('P.BMRequestView.show();P.BMRequestView.openQuoteRecord('));
  check('an account that may only read the fees is not offered "+ Add Segment"', read('auth_bootstrap.js').includes("'#taxAddStageBtn,#taxAddServiceBtn,#taxEditStageBtn,#taxEditServiceBtn'))el.hidden=true"));
  check('a job that could not be saved is not left, and says why', read('quotation_workbench.js').includes('Not saved yet, so the job stays open.') && !read('quotation_workbench.js').includes('Export JSON before leaving'));
  check('no blurred glass on any page', css.includes('1D21') && /backdrop-filter:none!important/.test(css));
  for (const s of ['bm_back.js', 'bm_session.js']) check(s + ': plain English, no other server', !/[\u4e00-\u9fff]/.test(read(s)) && !/https?:\/\//.test(read(s)));

  /* ── before 8 in the morning it is still yesterday in UTC: the day written is the day here ── */
  {
    const tz = process.env.TZ; process.env.TZ = 'Asia/Kuala_Lumpur'; const early = '2026-12-31T23:20:00.123+00:00';   // 1 January 2027, 07:20 in Malaysia
    const RD = Date; class Clock extends RD { constructor(...a) { if (a.length) super(...a); else super(early); } static now() { return RD.parse(early); } }
    for (const f of ['deliveries.js', 'lorry_quotes.js', 'quote_records.js', 'trip_requests.js', 'workorders.js', 'quotation_workbench.js']) {
      const d = /const localDay ?= ?v ?=> ?\{.*?\};(?=\s)/.exec(read(f)); const day = d && vm.runInNewContext(d[0] + 'localDay', { Date });
      check(f + ': a time kept at 07:20 is of today, a plain date stays', !!day && day(early) === '2027-01-01' && day('2026-12-31') === '2026-12-31' && day('2026-12-31T23:20') === '2026-12-31' && day('') === '' && day(null) === '', day && day(early));
    }
    const c = { window: {}, document: { addEventListener() {}, querySelectorAll: () => [] }, Date: Clock, setTimeout, console }; c.window.document = c.document; vm.runInNewContext(read('bm_review.js'), c);
    const txt = c.window.BMReview.text({ reviews: [{ by: 'Alex', role: 'COO', at: early }] }); check('"Reviewed by …" says today too', /1 Jan 2027/.test(txt), txt);
    const all = fs.readdirSync(W).filter(f => f.endsWith('.js')), bad = [];
    for (const f of all) for (const re of [/new Date\(\)\.toISOString\(\)\.slice\(0, ?10\)/, /(?:At|\bat)(?: ?\|\| ?'')?\)\.slice\(0, ?(?:7|10)\)/]) { const m = re.exec(read(f)); if (m && !read(f).slice(Math.max(0, m.index - 60), m.index + m[0].length).includes('localDay(')) bad.push(f + ': ' + m[0]); }
    check('no page takes the UTC day for today, or the UTC day of a kept time', !bad.length, bad);
    if (tz === undefined) delete process.env.TZ; else process.env.TZ = tz;
  }

  console.log(`V1D21 tests: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
})().catch(e => { console.log('FAIL', e.stack || e); process.exit(1); });
