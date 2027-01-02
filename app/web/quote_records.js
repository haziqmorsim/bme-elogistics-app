/* BoilerMech 1C52 — Quote records (1C84: Lorry Quotes › Quote records; Request › Quote records before; 1D20: a list by
   route, by supplier or one after another, and a page for each route and each supplier, for many quotations).
   A quote record = the supplier name + From and To (picked from the place suggestions, as in a request — 1C53: no
   master list of routes) + the supplier's quotation scanned: its rates (one line per vehicle — 20T 40ft, 40HC container, 50T crane … — rate and unit) are read, checked
   and saved. A request for the same route then compares every supplier with a valid quote record:
   trips × number of each vehicle × rate (see trip_requests.js, step 3). Anyone with the Review right can review a
   record. Server: backend/quote_records.py (/api/quote-records). Styles: quote_records.css (scoped to .qr-app). */
(function () {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const rm = (v, cur) => v == null || !isFinite(v) ? '—' : (cur && cur !== 'MYR' ? cur + ' ' : 'RM ') + Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  // 1C92: a rate shows its own decimals (RM 0.125 per kg) — amounts stay to the cent
  const rmRate = (v, cur) => v == null || !isFinite(v) ? '—' : (cur && cur !== 'MYR' ? cur + ' ' : 'RM ') + Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : '—'; };
  const L = () => window.BMLorry;
  const me = () => window.BM_CURRENT_USER || {};
  const canEdit = () => { const u = me(); return u.role === 'admin' || ['edit'].includes((u.permissions || {}).quotedata); };
  // 1C85: deleting a quote record for good is for a manager, the COO or an administrator
  const canDelete = () => ['admin', 'manager', 'coo'].includes(String(me().role || '').toLowerCase());
  const ACCEPT = '.pdf,.xlsx,.xls,.msg,.eml,.png,.jpg,.jpeg,.webp,.tif,.tiff,application/pdf,image/*';
  const kept = (k, d) => { try { return localStorage.getItem(k) ?? d; } catch (_) { return d; } }, keep = (k, v) => { try { localStorage.setItem(k, v); } catch (_) { /* private mode */ } };
  const asked = k => { try { return JSON.parse(kept(k, '{}')) || {}; } catch (_) { return {}; } };
  const S = { list: [], places: {}, loaded: false, error: '', busy: '', filter: 'Valid', q: '', cur: null, form: null, calc: null,
    // 1D20: the list by route, by supplier or one after another; what narrows it, the order of each, the page of the list
    view: /^(suppliers|all)$/.test(kept('bm.qr.view', '')) ? kept('bm.qr.view', '') : 'projects', kind: '', sorts: asked('bm.qr.orders'), at: 0,
    // the page shown: the list, a route (its key, the comparison on it) or a supplier; S.cur is a quotation opened from it
    page: 'list', loc: { q: '', size: '', st: 'valid' }, route: '', cxGroup: '', sup: '', proj: '', cmp: false, ended: false, cxHide: asked('bm.qr.cxhide'), cxPage: null,
    // 1D22: the detail shown on a route (fees, price history, validity) and the load shown of a quotation
    cxView: kept('bm.qr.cxview', ''), load: '',
    // 1D24: the quantity the prices are for: so many containers or trips, so many CBM and kg (0: one of them, the cargo they were quoted for)
    many: { n: 0, cbm: 0, kg: 0 } };
  let host = null;

  async function api(url, opt = {}) {
    const o = { credentials: 'same-origin', cache: 'no-store', method: opt.method || 'GET', headers: {} };
    if (opt.body !== undefined) { o.method = opt.method || 'POST'; o.headers = { 'Content-Type': 'application/json', 'X-BM-CSRF': window.BM_CSRF || '' }; o.body = JSON.stringify(opt.body); }
    const r = await fetch(url, o); let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
    if (!r.ok) { const e = new Error(d.error || 'The server could not do that (' + r.status + ')'); e.status = r.status; e.data = d; throw e; }
    if (o.method !== 'GET' && /\/api\/quote-records(?:\/|$)/.test(url)) said();
    return d;
  }
  /** 1D61: a quotation was saved, changed or deleted: a job that is being made has it at once (quotation_workbench.js) */
  const said = () => { try { localStorage.setItem('bm.qr.changed', String(Date.now())); } catch (_) { /* the job reads them again when it is opened */ } };
  function toast(msg, tone, ms) {
    const t = document.createElement('div'); t.className = 'qr-toast ' + (tone || ''); t.setAttribute('role', 'status'); t.innerHTML = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), ms || 4000);
  }
  // the routes and projects already in the records (for the route filter and the suggestions while typing)
  const norm = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  /* 1D19 · one place written two ways is one place (quote_data_tools.js) */
  const QD = window.BMQuoteData || {}, placeKey = QD.placeKey || norm, memo = QD.memo || (fn => fn);
  // worked out once for each record: hundreds of quotations stay quick to filter and to search
  const once = fn => { const m = new WeakMap(); return x => { let r = m.get(x); if (r === undefined) { r = fn(x); m.set(x, r); } return r; }; };
  // … and once for each quantity asked for (1D24)
  let ASKED = 0; const onceQ = fn => { let m = new WeakMap(), v = ASKED; return x => { if (v !== ASKED) { m = new WeakMap(); v = ASKED; } let r = m.get(x); if (r === undefined) { r = fn(x); m.set(x, r); } return r; }; };
  const routeKey = x => { const a = placeKey(x.origin), b = placeKey(x.destination); return a === b ? norm(x.origin) + '>' + norm(x.destination) : a + '>' + b; };   // from a port to its own town: told apart letter by letter
  const placeNames = once(list => QD.placeNames ? QD.placeNames(list.flatMap(x => [[x.origin, x.originGeo], [x.destination, x.destinationGeo]])) : new Map());
  /** how the route of a record is written on this page: {o, d}, each {name, geo} */
  const routeName = (x, list) => { const a = placeKey(x.origin), b = placeKey(x.destination), one = (k, v, g) => a !== b && (placeNames(S.list).get(k) || list && placeNames(list).get(k)) || { name: String(v || ''), geo: g || null };
    return { o: one(a, x.origin, x.originGeo), d: one(b, x.destination, x.destinationGeo) }; };
  function routes() {
    const m = new Map();
    for (const x of S.list) { const k = routeKey(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); }
    for (const [k, rows] of m) { const { o, d } = routeName(rows[0]); m.set(k, { key: k, label: `${o.name} → ${d.name}`, origin: o.name, destination: d.name, originGeo: o.geo, destinationGeo: d.geo, n: rows.length }); }
    return [...m.values()].sort((a, b) => b.n - a.n || a.label.localeCompare(b.label));
  }
  const projects = () => [...new Set(S.list.map(x => pjName(x.project)).filter(Boolean))].sort();
  // 1C53: routes used before (quote records first, then the requests) — one click fills From and To
  function usedRoutes(f) {
    const cur = norm(f.origin) + '>' + norm(f.destination), seen = new Set([cur]), out = [], sup = supKey(f.supplier), a = placeKey(f.origin), b = placeKey(f.destination);
    const mine = new Set(sup ? S.list.filter(x => supKey(x.supplier) === sup).map(routeKey) : []), near = r => (mine.has(r.key) ? 3 : 0) + (a && placeKey(r.origin) === a ? 2 : 0) + (b && placeKey(r.destination) === b ? 2 : 0);
    const trips = window.BMTripRequests && window.BMTripRequests.routes ? window.BMTripRequests.routes(12) : [];
    for (const r of [...routes().sort((x, y) => near(y) - near(x)), ...trips]) { const k = norm(r.origin) + '>' + norm(r.destination); if (!r.origin || !r.destination || seen.has(k)) continue; seen.add(k); out.push(r); if (out.length >= 6) break; }
    return out;
  }
  const placesUsed = () => { const m = new Map(); for (const x of S.list) for (const g of [x.originGeo, x.destinationGeo]) if (g && g.name && !m.has(g.name)) m.set(g.name, { ...g, area: g.area || '' }); return [...m.values()].slice(0, 8); };
  const blank = bare => { const r = bare ? null : routes().find(x => x.key === S.route);   // a new record starts on the route the list is filtered to
    return { id: '', supplier: '', origin: r ? r.origin : '', destination: r ? r.destination : '', originGeo: r ? r.originGeo : null, destinationGeo: r ? r.destinationGeo : null, project: !bare && S.page === 'proj' && S.proj !== '-' ? (projectMap(S.list).get(S.proj) || { name: '' }).name : '', quoteRef: '', quoteDate: '', validFrom: '', validUntil: '', currency: 'MYR', sstPercent: '', notes: '', lines: [blankLine('')], source: null, reading: '', fileName: '', readBy: '', mode: '', direction: '', term: '', pol: '', pod: '', consignee: '', contact: '', payment: '', validityNote: '', terms: '', cargo: {}, quotedTotal: {} }; };

  let warmed = false;   // 1D44: the server loads its readers while the file is still being chosen
  const warmUp = () => { if (warmed || !canEdit()) return; warmed = true; setTimeout(() => api('/api/quote-records/warm').catch(() => {}), 1500); };
  /** 1D48 (asked): the jobs that took a price of a quotation, with their projects: a quotation of PB0958 used for PB0999 is found under both */
  /* 1D49 (asked) · two lists that never hold the same quotation: a haulier's lorry prices inside Malaysia are in Local Quotes, every other quotation is in Quote records.
     Both are the same pages (projects, suppliers, all quotations, the filters); S.area says which one is looked at */
  const isLocal = once(x => !!window.BMLocalQuotes && (x.direction === 'Domestic' || !x.direction && /^(Domestic)?$/.test((UI.where ? UI.where(x.origin, x.destination, S.places, '') : {}).way || '')) && window.BMLocalQuotes.rows([x]).length > 0);
  const part = loc => once(list => { const L = list.filter(x => isLocal(x) === loc); return L.length === list.length ? list : L; }), partRec = part(false), partLoc = part(true);
  const inLoc = () => S.area === 'loc', A = () => inLoc() ? partLoc(S.list) : partRec(S.list), areaName = loc => loc ? 'Local Quotes' : 'Quote records', areaOf = x => isLocal(x) ? 'loc' : 'rec';
  const pjIn = p => ({ ...p, rows: p.rows.filter(x => isLocal(x) === inLoc()) }), supIn = k => supplierMap(A()).get(k) || supplierMap(S.list).get(k);
  const useMark = () => { for (const x of S.list) x.usedFor = (S.used || {})[x.id] || []; };
  /** 1D49: the other project numbers it is for: those typed here (alsoFor), and those of the jobs that took a price of it */
  const alsoFor = x => [...new Set([...(x.alsoFor || []), ...(x.usedFor || []).map(u => u.project)].filter(n => n && !(window.BMProject ? window.BMProject.same(n, x.project) : n === x.project)).map(pjName))];
  async function refresh(quiet) {
    try {
      const a = await api('/api/quote-records'); warmUp();
      S.places = a.places || {}; S.list = a.records || []; S.loaded = true; S.error = ''; useMark(); api('/api/quote-records/used').then(d => { const was = S.list.map(alsoFor).join('|'); S.used = d.used || {}; useMark(); if (S.list.map(alsoFor).join('|') !== was) S.list = [...S.list]; else if (!S.list.some(x => x.usedFor.length)) return; if (S.form) return; if (S.cur) render(); else if ((S.page === 'proj' || S.page === 'list' && S.view === 'projects') && !S.share) { const y = window.scrollY, a = document.activeElement; if (!(a && host && host.contains(a) && /^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName))) { render(); window.scrollTo(0, y); } } }).catch(() => {});
      if (S.lorryN === undefined) { S.lorryN = 0; api('/api/quotation-lorry-quotes').then(d => { S.lorryN = (d.quotes || []).length; if (S.lorryN && !S.form && !S.cur && S.page === 'list') render(); }).catch(() => {}); }
      if (canEdit()) api('/api/quote-records/deleted').then(d => { const was = (S.gone || []).map(x => x.id).join(); S.gone = d.records || []; if (was !== S.gone.map(x => x.id).join() && !S.form && !S.cur) { const y = window.scrollY, a = document.activeElement; if (!(a && host && host.contains(a) && /^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName))) { render(); window.scrollTo(0, y); } } }).catch(() => {});   // 1D55
      if (S.cur) S.cur = S.list.find(x => x.id === S.cur.id) || null;
      if (S.want) { const w = S.want; S.want = null; if (!S.form && !S.cur) { showPage(w); return; } }   // 1D20: the page open before F5
      // 1C84: no valid quote yet but older ones — show them all rather than an empty page; a wide screen opens the first
      if (!S.fTouched && S.filter === 'Valid' && S.list.length && !A().some(x => x.state === 'Valid')) S.filter = '';
    } catch (e) { S.error = e.message; S.loaded = true; }
    if (quiet !== true) { if (S.form && host) readForm(); render(); }
  }
  // 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last 3 months" …
  const localDay = v => { const s = String(v || ''); if (!/T\d\d:/.test(s)) return s.slice(0, 10); const t = new Date(s); return isNaN(t) ? s.slice(0, 10) : `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`; };   // 1D21: the day here — the kept time is UTC, so before 8 am it was yesterday
  const recOf = x => ({ origin: x.origin || '', destination: x.destination || '', date: x.quoteDate || x.validFrom || localDay(x.createdAt),
    text: [x.recordNo, ...(x.formerNumbers || []), x.supplier, x.origin, x.destination, x.project, ...(x.alsoFor || []), ...(x.usedFor || []).flatMap(u => [u.project, u.job]), x.quoteRef, x.mode, x.consignee, x.pol, x.pod, ...loads1(x).map(k => loadName(k, true)), ...(x.lines || []).map(l => l.type), ...(x.lines || []).map(l => C() && C().lorryWords ? C().lorryWords(l) : '')] });
  let SSQ = { P: null, back: 0 };

  /* ── 1C84 · validity: how long each quote still holds — the tiles, the timeline, the cards and the record use it ── */
  const SOON = 30;
  const todayIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const dnum = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? Math.round(Date.UTC(+m[1], +m[2] - 1, +m[3]) / 864e5) : null; };
  const isoOf = n => new Date(n * 864e5).toISOString().slice(0, 10);
  const startOf = x => x.validFrom || x.quoteDate || localDay(x.createdAt);
  const daysLeft = x => { const e = dnum(x.validUntil), t = dnum(todayIso()); return e == null ? null : e - t; };
  // 1D19: a quotation that starts later is kept and shown, but it is not valid now: never counted as valid, never the lowest
  const isFuture = x => x.state === 'Valid' && !!x.validFrom && x.validFrom > todayIso();
  const isLive = x => x.state === 'Valid' && !isFuture(x);
  const isSoon = x => isLive(x) && daysLeft(x) != null && daysLeft(x) <= SOON;
  /** valid · soon (ends within 30 days) · future (not valid yet) · expired · withdrawn */
  const stKey = x => x.state === 'Withdrawn' ? 'withdrawn' : x.state === 'Expired' ? 'expired' : isFuture(x) ? 'future' : isSoon(x) ? 'soon' : 'valid';
  const inDays = n => n === 0 ? 'today' : n === 1 ? 'tomorrow' : `in ${n} days`;
  /** the state in words: "Valid · 104 days left", "Ends in 12 days", "Expired 3 Dec 2026" … */
  function stWords(x) {
    const k = stKey(x), n = daysLeft(x);
    if (k === 'withdrawn') return 'Withdrawn';
    if (k === 'expired') return 'Expired ' + day(x.validUntil);
    if (k === 'future') return 'Starts ' + day(x.validFrom);
    if (k === 'soon') return 'Ends ' + inDays(n);
    return n == null ? 'Valid · no end date' : `Valid · ${n} days left`;
  }
  /** 1D65 (asked: the dates easy to see) · until when, the same everywhere in the lists: the date, under it how long that still is, in the colour of its state */
  function whenBox(x) {
    const k = stKey(x), n = daysLeft(x), w = v => `${v} day${v === 1 ? '' : 's'}`, box = (t, a, d, s) => `<span class="ql-when t-${t}"><b>${a ? `<i>${a}</i> ` : ''}${d}</b>${s ? `<small>${s}</small>` : ''}</span>`;
    if (k === 'withdrawn') return box('none', '', 'Withdrawn');
    if (k === 'expired') return box('end', 'Ended', day(x.validUntil), n == null ? 'Expired' : `Expired ${n === -1 ? 'yesterday' : w(-n) + ' ago'}`);
    if (k === 'future') { const s = dnum(x.validFrom) - dnum(todayIso()); return box('later', 'From', day(x.validFrom), `Starts ${inDays(s)}`); }
    if (n == null) return box('none', '', 'No end date');
    return box(k === 'soon' ? 'soon' : 'ok', 'Until', day(x.validUntil), k === 'soon' ? `Ends ${inDays(n)}` : `${w(n)} left`);
  }
  const pill = (x, big) => `<span class="qr-pill st-${stKey(x)}${big ? ' big' : ''}">${esc(stWords(x))}</span>`;
  /** how far into its validity a quote is (0 – 100 %), for the small bars */
  function elapsed(x) { const s = dnum(startOf(x)), e = dnum(x.validUntil), t = dnum(todayIso()); if (s == null || e == null || e <= s) return x.state === 'Expired' ? 100 : null; return Math.max(0, Math.min(100, (t - s) / (e - s) * 100)); }
  const matches = (x, f) => !f || (f === 'Valid' ? isLive(x) : f === 'Soon' ? isSoon(x) : f === 'Week' ? isLive(x) && daysLeft(x) != null && daysLeft(x) <= 7 && askable(x) : f === 'Future' ? isFuture(x) : f === 'Ask' ? askable(x) : f === 'Gone' ? !routeOf(x).valid : f === 'Twice' ? twinIds(S.list).has(x.id) : x.state === f);
  /** 1D19 · worth asking for new rates: it ends within 30 days or ended in the last 90, and the same supplier has no newer
   *  quotation for the same thing on the route */
  const ASK_BACK = 90;
  const bySup = once(list => { const m = new Map(); for (const y of list) { const k = supKey(y.supplier) + '>' + routeKey(y); if (!m.has(k)) m.set(k, []); m.get(k).push(y); } return m; });
  const askLoad = (x, l) => !(bySup(S.list).get(supKey(x.supplier) + '>' + routeKey(x)) || []).some(y => y.id !== x.id && y.state === 'Valid' && (!y.validUntil || y.validUntil > x.validUntil) && loads1(y).some(k => sameLoad(k, l)));
  function askable(x) {
    if (!x || !x.validUntil || x.state === 'Withdrawn' || isFuture(x)) return false;
    const n = daysLeft(x); if (n == null || n > SOON || n < -ASK_BACK) return false;
    return loads1(x).some(l => askLoad(x, l));
  }

  /* ── 1D20 · the list of Quote Data, however many quotations there are. One set of quotations (the state, the words
     searched, which way, the country or state, the cargo) is looked at in three ways: by route, by supplier, one after
     another. A route and a supplier open on a page of their own; so does a quotation. ── */
  const UI = window.BMQuoteUI || {}, PER = { projects: 25, routes: 20, suppliers: 25, all: 40 };
  /* 1D45: a haulier's list with prices for several places ("Lorry 10T to Ipoh") stands on the route of each of them, with that place's prices: '<its id>~2' there, one quotation
     everywhere else (BMQuoteCalc.trips) */
  const tripsOf = once(x => C() && C().trips ? C().trips(x) : [x]), paperId = id => String(id || '').split('~')[0], viewAt = id => S.list.flatMap(tripsOf).find(x => x.id === id) || null;
  const alsoTo = x => { const a = (tripsOf(x)[0] || {}).also || []; return a.length ? `also ${a.slice(0, 3).join('; ')}${a.length > 3 ? ` and ${a.length - 3} more` : ''}` : ''; };
  /** every route there is: its name, which way it goes and what it is for, all its quotations (worked out once a list) */
  const routeMap = once(list => {
    const m = new Map();
    for (const x of list.flatMap(tripsOf)) { const k = routeKey(x); if (!m.has(k)) m.set(k, { key: k, rows: [] }); m.get(k).rows.push(x); }
    for (const r of m.values()) { const { o, d } = routeName(r.rows[0]), W = r.rows.map(x => UI.where(x.origin, x.destination, S.places, x.direction));
      Object.assign(r, { origin: o.name, destination: d.name }, W.find(w => w.place) || W.find(w => w.way) || W[0]); r.valid = r.rows.some(x => isLive(x) || isFuture(x)); }
    return m; });
  const routeOf = x => typeof x === 'string' && x.startsWith('pj:') ? tripMap(S.list).get(x) || null : routeMap(S.list).get(typeof x === 'string' ? x : routeKey(x)) || null;
  /* 1D42 · the trips of the projects: inside one project number the same place written in several ways is one trip, looked at and compared like
     a route. Its key: the project and the way the first one is written. */
  const tripMap = once(list => {
    const m = new Map(); if (!C() || !C().tripGroups) return m;
    for (const p of projectMap(list).values()) if (p.key !== '-') for (const rows of C().tripGroups(p.rows.flatMap(tripsOf).sort((a, b) => String(a.createdAt).localeCompare(String(b.createdAt)) || String(a.id).localeCompare(String(b.id))))) {
      const x = C().fullest(rows), r = routeMap(list).get(routeKey(x)) || {}, key = `pj:${p.key}|${routeKey(rows[0])}`, one = new Set(rows.map(routeKey)).size < 2;
      m.set(key, { ...r, key, proj: p, rows, origin: one ? r.origin || x.origin : x.origin, destination: one ? r.destination || x.destination : x.destination, mixed: !one, valid: rows.some(y => isLive(y) || isFuture(y)) }); }
    return m; });
  const tripBy = once(list => { const m = new Map(); for (const t of tripMap(list).values()) for (const x of t.rows) if (t.proj.key === pjKey(x) || !m.has(x.id)) m.set(x.id, t); return m; });
  /** what a quotation is compared on: the trip of its project, else its route */
  const tripOf = x => tripBy(S.list).get(x.id) || routeOf(x);
  /** From and To as this paper writes them, when the trip goes by another name */
  const ownRoute = (x, r) => r && r.mixed && (placeKey(x.origin) !== placeKey(r.origin) || placeKey(x.destination) !== placeKey(r.destination)) ? `${x.origin} → ${x.destination}` : '';
  /* ── 1D22 · what a quotation is for: LCL, a 20ft, a 40ft, a 40HC, a lorry, a barge … (the loads, quote_record_calc.js). A paper
     with a price for each container size is a quotation for each of them. So that one route does not become five lines, the list
     has the route once and a line under it for each load; the page of a route or of a quotation shows one load at a time. ── */
  const loads1 = once(x => C() && C().loads ? C().loads(x) : ['OTHER']), loadName = (k, long) => C() ? C().loadName(k, long) : String(k), loadAt = k => C() ? C().loadOrder(k) : 0, isBox = k => !!C() && C().isBoxLoad(k);
  const viewOf = (x, k) => (C() && C().forLoad ? C().forLoad(x, k) : null) || x, ANYBOX = 'BOX';
  const sameLoad = (a, b) => C() && C().sameLoad ? C().sameLoad(a, b) : a === b, famOf = k => C() && C().loadFam ? C().loadFam(k) : String(k), isVehicle = k => /^(LORRY|BARGE)$/.test(famOf(k)), ANY = '*';   // '*LORRY': a lorry of any size
  /** the loads named in the search: "40hc jakarta" → 40HC, "10t penang" → a 10-tonne lorry */
  const saidLoads = memo(q => { if (!C()) return []; const b = C().boxes(q).map(k => k === '40' || k === '40GP' ? '40FT' : k), out = b.length ? b : /\bh[cq]\b|high\s*cube/i.test(q) ? ['40HC'] : [];
    if (/\blcl\b/i.test(q)) out.push('LCL'); const sea = /\b(barge|lct|landing\s*craft)\b/i.test(q), v = q && C().vehicleOf ? !sea && C().lorryOf ? C().lorryOf(`lorry ${q}`) : C().vehicleOf({ type: `${sea ? 'barge' : 'lorry'} ${q}` }, sea ? 'BARGE' : 'LORRY') : ''; if (v) out.push(`${sea ? 'BARGE' : 'LORRY'} ${v}`); return out; });
  const isSaid = (k, W) => W.some(w => k === w || isVehicle(w) && k.startsWith(w + ' '));   // "35t": a 35-tonne low loader too
  const isLoad = (k, w) => !w || k === w || w === ANYBOX && isBox(k) || w === ANY + famOf(k);
  /** several loads in words: "20ft, 40ft, 40HC", "Lorry 10T, 40ft, Low loader 35T" (the word lorry once) */
  const loadWords = (L, long) => L.map((k, i) => { const n = loadName(k, long && L.length < 2), w = n.split(' ')[0]; return i && isVehicle(k) && n.includes(' ') && loadName(L[i - 1]).split(' ')[0] === w && /^\d/.test(n.slice(w.length + 1)) ? n.slice(w.length + 1) : n; }).join(', ');
  /** the comparisons of a route: a group of quotations for each load, each with the fees of that load only */
  const comparisons = once(r => cxGroups(r));
  const idIn = (g, id) => g.rows.find(y => y.id === id) || null, linesOf = x => { const r = routeOf(x); return r ? comparisons(r).filter(g => idIn(g, x.id)) : []; };
  const sizeless = k => isVehicle(k) && k === famOf(k), own1 = (x, k) => C() && C().ownLoad ? C().ownLoad(recOf1(x), k) : k, groupFor = (x, k) => { const L = linesOf(x); return L.find(g => g.load === k) || L.find(g => own1(x, g.load) === k) || sizeless(k) && L.find(g => famOf(g.load) === k) || null; };
  /** 1D45: the comparison a quotation stands in for a load: inside its project the same trip, however each supplier writes its places */
  const standGroup = (x, k) => { const T = tripOf(x); if (!T || !T.mixed) return groupFor(x, k); const L = comparisons(T).filter(g => idIn(g, x.id)); return L.find(g => g.load === k) || L.find(g => own1(x, g.load) === k) || sizeless(k) && L.find(g => famOf(g.load) === k) || groupFor(x, k); };
  /** the comparison a route opens on: the load most suppliers quote today */
  const mostOf = L => { const n = g => figures(g).sups * 1000 + g.rows.length; return L.slice().sort((a, b) => n(b) - n(a) || loadAt(a.load) - loadAt(b.load))[0] || null; }, mainOf = onceQ(r => mostOf(comparisons(r)));
  /** every quotation of a comparison with what it comes to for the same cargo (worked out once) */
  const priced = onceQ(g => { const D = cxData(g, g.rows); return { cargo: D ? D.cargo : {}, by: new Map((D ? D.cols : []).map(c => [c.y.id, c])) }; });
  /** what one comparison comes to today: how many suppliers, the lowest, what ends soon */
  const figures = onceQ(g => {
    const live = g.rows.filter(isLive), P = priced(g), top = live.map(y => P.by.get(y.id)).filter(c => c && c.total != null).sort((a, b) => !!a.short - !!b.short || a.total - b.total || String(a.y.supplier).localeCompare(String(b.y.supplier)));
    const best = new Map(); for (const c of top) if (!best.has(supKey(c.y.supplier))) best.set(supKey(c.y.supplier), c);
    const next = g.rows.filter(isFuture).sort((a, b) => String(a.validFrom).localeCompare(String(b.validFrom)))[0], gone = g.rows.filter(x => x.state === 'Expired').sort((a, b) => String(b.validUntil).localeCompare(String(a.validUntil)))[0];
    const all = [...best.values()]; return { sups: new Set(live.map(x => supKey(x.supplier))).size, soon: live.filter(isSoon).length, low: all[0] || null, high: all.reduce((m, c) => !m || c.total > m.total ? c : m, null), best, next, gone, cargo: P.cargo }; });
  /** a comparison in words: "40HC container", "Lorry 10T" */
  const groupName = g => loadName(g.load, true);
  /** the size of a lorry or a barge under its column: "10T", "40ft", "Low loader 35T"; '' for the other loads */
  const sizeName = k => isVehicle(k) && k !== famOf(k) ? loadName(k).replace(/^(Lorry|Barge) (?=\d)/, '') : '';
  /** what a quotation is for, in words: "20ft, 40ft, 40HC", "LCL", "Lorry 10T, 40ft" */
  const forWhat = x => loadWords(loads1(x));
  /** what the figures of a load are for, when its price goes by it: "12 CBM, 8,200 kg", "2 containers", "3 trips"; '' for one */
  const forWords = (c, k) => !c || String(k).includes('+') ? '' : isBox(k) ? (c.conts > 1 ? c.conts + ' containers' : '') : isVehicle(k) ? (c.trips > 1 ? c.trips + ' trips' : '') : [c.cbm ? c.cbm + ' CBM' : '', c.kg ? Number(c.kg).toLocaleString('en-MY') + ' kg' : ''].filter(Boolean).join(', ');
  const untilWords = x => { const n = daysLeft(x); return n == null ? 'no end date' : n <= 0 ? 'ends today' : n === 1 ? '1 day left' : n + ' days left'; };
  const GO = '<svg class="ql-go" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>';

  /** the suppliers of some quotations: the name as most of them write it, theirs and all they ever sent */
  const supplierMap = once(list => {
    const m = new Map();
    for (const x of list) { const k = supKey(x.supplier); if (!k) continue; if (!m.has(k)) m.set(k, { key: k, rows: [], names: new Map() }); const s = m.get(k); s.rows.push(x); s.names.set(x.supplier, (s.names.get(x.supplier) || 0) + 1); }
    for (const s of m.values()) s.name = [...s.names].sort((a, b) => b[1] - a[1] || b[0].length - a[0].length)[0][0];
    return m; });
  /** a supplier's figures of today: its valid quotations, its routes, what it quotes for, how often it is the lowest, what to ask for */
  const supplierFigures = onceQ(s => {
    const live = s.rows.filter(isLive), G = [...new Set(live.flatMap(linesOf))], ends = live.filter(x => x.validUntil).sort((a, b) => a.validUntil.localeCompare(b.validUntil))[0] || null, many = G.filter(g => figures(g).best.size > 1);
    const where = live.reduce((m, x) => { const p = routeOf(x).place; return p ? m.set(p, (m.get(p) || new Set()).add(routeKey(x))) : m; }, new Map());
    return { live, routes: new Set(live.map(routeKey)).size, loads: [...new Set(live.flatMap(loads1))].sort((a, b) => loadAt(a) - loadAt(b)), where: [...where].sort((a, b) => b[1].size - a[1].size || a[0].localeCompare(b[0])).map(p => p[0]),
      lines: many.length, low: many.filter(g => { const f = figures(g), me = f.best.get(s.key); return me && me.total - f.low.total < .005; }).length, ends, ask: s.rows.filter(askable) }; });

  const matchQ = list => {                                          // 1C69: the search reads routes and dates like the Jobs page
    SSQ = { P: null, back: 0 }; const q = S.q.trim().toLowerCase(); if (!q) return list;
    if (window.BMSmartSearch) { const r = window.BMSmartSearch.filter(list, S.q, recOf, { own: 'quote' }); SSQ = { P: r.P, back: r.back }; return r.rows; }
    return list.filter(x => JSON.stringify([x.recordNo, x.supplier, x.origin, x.destination, x.project, x.quoteRef, loads1(x).map(k => loadName(k, true)), (x.lines || []).map(l => l.type)]).toLowerCase().includes(q)); };
  /** the quotations of a state that fit the search and the load; then the ones that go this way, to this country or state */
  const chosen = state => { const L = A().filter(x => matches(x, state) && (!S.kind || loads1(x).some(k => isLoad(k, S.kind)))); if (!inLoc() || !S.q.trim()) return matchQ(L);
    const got = LQ().find(LQ().rows(L, stKey), S.q), ids = new Set(got.near ? [] : got.rows.map(w => w.x.id)); matchQ([]); return ids.size ? L.filter(x => ids.has(x.id)) : matchQ(L); };   // "Kulim 10T", "PB0958 40ft"
  function shown(state) {
    return chosen(state == null ? S.filter : state).sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)));
  }
  /** the records of a list by route — the routes with the most valid quotes first; in a route, valid ones first, then the longest valid */
  function byRoute(list) {
    const m = new Map();
    for (const x of list) { const k = routeKey(x); if (!m.has(k)) { const { o, d } = routeName(x, list); m.set(k, { key: k, origin: o.name, destination: d.name, rows: [] }); } m.get(k).rows.push(x); }
    for (const g of m.values()) g.rows.sort((a, b) => rankOf(a) - rankOf(b) || String(b.validUntil || '9').localeCompare(String(a.validUntil || '9')) || String(a.supplier).localeCompare(String(b.supplier)));
    return [...m.values()].sort((a, b) => b.rows.filter(isLive).length - a.rows.filter(isLive).length || b.rows.length - a.rows.length || `${a.origin}${a.destination}`.localeCompare(`${b.origin}${b.destination}`));
  }
  /** 1D65 · the copies of one quotation (one for each project) are one supplier's one price: side by side with the others it stands once. keep: the one that is looked at.
      A copy whose prices or dates were changed stands for itself */
  function noKin(rows, keep) {
    const key = y => `${y.copyOf || paperId(y.id)}|${y.validFrom || ''}|${y.validUntil || ''}|${y.state}|${(y.lines || []).map(l => `${l.type}:${l.rate}:${l.currency || ''}:${l.uom || ''}`).join(',')}`, at = new Map();
    for (const y of rows) { const k = key(y), b = at.get(k); if (!b || y.id === keep || b.id !== keep && b.copyOf && !y.copyOf) at.set(k, y); }
    return at.size === rows.length ? rows : rows.filter(y => at.get(key(y)) === y);
  }
  const rankOf = x => ({ valid: 0, soon: 1, future: 2, expired: 3, withdrawn: 4 })[stKey(x)];
  /** what a quotation comes to: their own total when written, else the fees read for the cargo it was quoted for */
  function totalOf(x) {
    // 1D41 (asked): worked out here from the prices and the quantities, never the total the supplier wrote (it adds up wrong now and then); that one
    // only when there is no price to work with, and beside ours when it differs
    if (C() && C().noFx(x).length) return null; const qt = x.quotedTotal || {}, e = C() && C().estimate(x);
    if (e && e.total > 0) { const k = e.check; return { v: e.total, how: 'the fees read', fits: !!(k && k.ok), paper: k && !k.hidden && !k.terms && Math.abs(k.diff) > .055 ? k.theirs : null }; }
    if (qt.total > 0) return { v: qt.total, how: 'their total' }; return qt.before > 0 ? { v: qt.before, how: 'their total before SST' } : null;
  }
  /** the loads one shipment had together (2 x 20ft and a 40HC on one paper): '20FT+40HC'; '' when its prices are to choose from */
  const shipped1 = once(x => C() && C().shippedLoads ? C().shippedLoads(x).join('+') : '');
  /** the total of a quotation in a list; with a price for each container size: from the lowest (v) to the highest (hi) — unless their own
   *  total says what the shipment comes to, or all of them were one shipment */
  const total1 = once(x => { const all = shipped1(x) && totalOf(x); if (all) return { ...all, hi: all.v }; const L = loads1(x).map(k => totalOf(viewOf(x, k))).filter(Boolean), own = L.find(t => t.fits || t.how !== 'the fees read'), s = own ? [own] : L.sort((a, b) => a.v - b.v); return s.length ? { ...s[0], hi: s[s.length - 1].v } : null; });
  const cargoLine = x => { const c = x.cargo || {}; const p = [c.pkgs, c.cbm ? c.cbm + ' CBM' : '', c.kg ? Number(c.kg).toLocaleString('en-MY') + ' kg' : ''].filter(Boolean); return p.join(' · '); };
  const short = s => String(s || '').replace(/\s+(sdn\.?\s*bhd\.?|berhad|\(m\)|m\.?)\.?$/i, '').replace(/\s+(sdn\.?\s*bhd\.?)\.?$/i, '');
  /** 1D86: an import or an export, as the two countries say it; what was typed or read counts when they do not */
  const wayFor = (x, r) => { const w = r && r.way !== 'Abroad' ? r.way || '' : ''; return /^(Import|Export)$/.test(w) ? w : x.direction || w; };
  const modeOf = x => [x.mode, x.direction].filter(Boolean).join(' · ');

  /* ── the orders of each way of looking at the list ── */
  const ORDERS = { projects: [['newest', 'Newest quotation'], ['ends', 'Ends first'], ['az', 'Project number']], routes: [['place', 'Country and state'], ['most', 'Most suppliers'], ['ends', 'Ends first'], ['az', 'Place, A to Z']],
    suppliers: [['most', 'Most routes'], ['ask', 'New rates needed'], ['ends', 'Ends first'], ['az', 'A to Z']],
    all: [['newest', 'Newest'], ['ends', 'Ends first'], ['long', 'Longest valid'], ['cheap', 'Cheapest'], ['sup', 'Supplier, A to Z'], ['az', 'Place, A to Z']] };
  const orderOf = v => ORDERS[v].some(o => o[0] === S.sorts[v]) ? S.sorts[v] : ORDERS[v][0][0];
  const farEnd = r => r.end === 'o' ? r.origin : r.destination, byPlace = (a, b) => farEnd(a).localeCompare(farEnd(b)) || a.origin.localeCompare(b.origin) || a.destination.localeCompare(b.destination);
  const firstEnd = rows => rows.filter(x => isLive(x) && x.validUntil).reduce((m, x) => x.validUntil < m ? x.validUntil : m, '9');
  function routeRows(list) {
    const m = new Map(); for (const x of list) { const r = routeOf(x); if (!m.has(r)) m.set(r, { r, set: new Set() }); m.get(r).set.add(x); }
    const nSup = v => new Set(v.r.rows.filter(isLive).map(x => supKey(x.supplier))).size, W = UI.WAYS, how = orderOf('routes');
    const by = { place: (a, b) => W.indexOf(a.r.way) - W.indexOf(b.r.way) || !a.r.place - !b.r.place || a.r.place.localeCompare(b.r.place) || byPlace(a.r, b.r), most: (a, b) => nSup(b) - nSup(a) || byPlace(a.r, b.r),
      ends: (a, b) => firstEnd(a.r.rows).localeCompare(firstEnd(b.r.rows)) || byPlace(a.r, b.r), az: (a, b) => byPlace(a.r, b.r) }[how];
    return [...m.values()].sort(by);
  }
  function supplierRows(list) {
    const all = supplierMap(A()), m = new Map(); for (const x of list) { const s = all.get(supKey(x.supplier)); if (s && !m.has(s)) m.set(s, 1); }
    const f = supplierFigures, az = (a, b) => a.name.localeCompare(b.name);
    return [...m.keys()].sort({ most: (a, b) => f(b).routes - f(a).routes || f(b).live.length - f(a).live.length || az(a, b), ask: (a, b) => f(b).ask.length - f(a).ask.length || az(a, b),
      ends: (a, b) => firstEnd(a.rows).localeCompare(firstEnd(b.rows)) || az(a, b), az }[orderOf('suppliers')]);
  }
  function allRows(list) {
    const end = x => x.validUntil || '9', v = x => { const t = total1(x); return t ? t.v : Infinity; }, live = x => isLive(x) ? 0 : isFuture(x) ? 1 : 2, az = (a, b) => String(a.supplier).localeCompare(String(b.supplier));
    const by = { newest: (a, b) => String(b.createdAt).localeCompare(String(a.createdAt)), ends: (a, b) => live(a) - live(b) || end(a).localeCompare(end(b)), long: (a, b) => live(a) - live(b) || end(b).localeCompare(end(a)),
      cheap: (a, b) => live(a) - live(b) || v(a) - v(b), sup: az, az: (a, b) => byPlace(routeOf(a), routeOf(b)) }[orderOf('all')];
    return list.slice().sort((a, b) => by(a, b) || az(a, b));
  }

  /* ── by route: a route, and under it a line for each load it is quoted for (LCL, 20ft, 40HC, Lorry 10T …): how many suppliers, the
     lowest price of today for the quantity asked, whose it is and how long it holds. However many loads there are, they go down the
     page, never sideways (1D24; they were columns). ── */
  const hostW = () => (host && host.clientWidth) || 1216, whole = v => Math.round(v).toLocaleString('en-MY');
  const dshort = s => { const d = day(s); return d.slice(-4) === todayIso().slice(0, 4) ? d.slice(0, -5) : d; };
  /** the quotation that stands for several: the lowest that can be used today, else the one that starts next, else the last there was */
  function cellPick(g, ids) {
    const P = priced(g), L = g.rows.filter(y => !ids || ids.has(y.id)).map(y => P.by.get(y.id) || { y, total: null, miss: [] }), end = c => c.y.validUntil || '9';
    const live = L.filter(c => isLive(c.y)); if (live.length) return live.sort((a, b) => (a.total == null) - (b.total == null) || (a.total || 0) - (b.total || 0))[0];
    return L.filter(c => isFuture(c.y)).sort((a, b) => String(a.y.validFrom).localeCompare(String(b.y.validFrom)))[0] || L.sort((a, b) => end(b).localeCompare(end(a)))[0] || null;
  }
  /** where a quotation stands among the suppliers of its comparison, for the same cargo (another quotation of its own supplier is not
   *  one of the others); null when it cannot be used today */
  function standing(g, id) {
    const c = g && priced(g).by.get(id); if (!c || !isLive(c.y)) return null; if (c.total == null) return { total: null };
    const me = supKey(c.y.supplier), rest = [...figures(g).best].filter(([k]) => k !== me).map(([, b]) => b.total);
    return { total: c.total, of: rest.length + 1, at: rest.filter(v => v < c.total - .005).length + 1, more: rest.length ? c.total - Math.min(...rest) : 0, pct: rest.length && c.total - Math.min(...rest) > .005 ? Math.round((c.total / Math.min(...rest) - 1) * 100) || '&lt;1' : 0 };
  }
  /** what a line's price is for: "12 CBM", "3 containers"; '' for one container or one trip */
  const forLine = g => { const c = priced(g).cargo; return forWords(c.cbm ? { ...c, kg: 0 } : c, g.load); };
  /** how a price stands against the other suppliers of its load, in a few words */
  /** 1D27 · under "no total": what is missing for it */
  /** the currencies of the prices of a quotation: "MYR", "USD and MYR" */
  const curWords = L => { const c = [...new Set(L.filter(l => Number(l.rate)).map(l => l.currency || 'MYR'))].sort((a, b) => (a === 'MYR') - (b === 'MYR')); return c.length ? c.join(' and ') : 'MYR'; };
  const fxShort = L => L && L.length ? `<small class="b t-soon" title="Open it, click Edit and type what 1 ${esc(L[0])} is in RM">${esc(L.join(', '))} rate not typed</small>` : '';
  const standWords = s => !s || s.total == null || s.of < 2 ? '' : s.at === 1 ? `<small class="b t-ok">lowest of ${s.of}</small>` : `<small class="b">+${s.pct || 0}%, ${nth(s.at)} of ${s.of}</small>`;
  /** the last columns of a line: the price, whose it is (or which quotation), until when. c: the quotation, o.vs: how it stands is said */
  function lineEnd(g, c, o) {
    const x = c.y, k = stKey(x), f = figures(g), few = c.miss && c.miss.length ? `<small class="b t-soon" title="No price written for ${esc(missWords(c))}: the others charge it">fewer fees</small>` : '';
    const until = `<span class="u">${whenBox(x)}</span>`;
    const tip = f.sups > 1 && f.low && f.high && f.high.total > f.low.total ? ` title="${esc(`${f.sups} suppliers, ${rm(f.low.total)} to ${rm(f.high.total)}`)}"` : '';
    return `<span class="ql-n p"${tip}><b>${c.total == null ? '<span class="ql-off">no total</span>' : rm(c.total)}</b>${fxShort(c.fx)}${(o.vs ? standWords(standing(g, x.id)) : '') || few}</span><span class="w">${o.who}</span>${until}`;
  }
  /** a load of a route as a line. o.part: the search left suppliers out, the price is the lowest one found and says how it stands */
  function loadLine(r, g, o) {
    const f = figures(g), c = o.part ? cellPick(g, o.ids) : f.low, at = `data-qroute="${esc(r.key)}" data-qg="${esc(g.key)}"`, w = forLine(g);
    return `<div class="ql-l${S.lastLine === r.key + '|' + g.key ? ' was' : ''}" data-go ${at}><span class="c"><button type="button" class="ql-name" ${at}>${esc(loadName(g.load))}</button>${w ? `<small class="b">for ${esc(w)}</small>` : ''}</span>
      <span class="ql-n q">${f.sups || '<span class="ql-off">0</span>'}<span class="ql-q"> supplier${f.sups === 1 ? '' : 's'}</span>${f.soon ? `<small class="b t-soon">${f.soon} end${f.soon === 1 ? 's' : ''} soon</small>` : ''}</span>
      ${c ? lineEnd(g, c, { vs: o.part, who: esc(short(c.y.supplier)) }) : `<span class="none">${f.sups ? 'No total to compare' : f.next ? `Nothing valid today, one starts ${day(f.next.validFrom)}` : `No valid quotation now${f.gone && f.gone.validUntil ? `, the last one ended ${day(f.gone.validUntil)}` : ''}`}</span>`}${GO}</div>`;
  }
  /** a route's comparisons that the list shows: those with a quotation that was found, for the load that is wanted */
  function shownLines(v) {
    v.ids = v.ids || new Set([...v.set].map(x => x.id)); const L = comparisons(v.r).filter(g => g.rows.some(y => v.ids.has(y.id) && (isLoad(g.load, S.kind) || sizeless(S.kind) && loads1(recOf1(y)).includes(S.kind))));
    const W = S.kind ? [] : saidLoads(S.q), said = W.length ? L.filter(g => isSaid(g.load, W)) : L; return said.length ? said : L;
  }
  function routesHtml(list) {
    const R0 = routeRows(list), G = orderOf('routes') === 'place' && R0.length > 8 ? UI.sections(R0, v => v.r) : null, R = G ? G.rows : R0, P = UI.pageOf(R, S.at, PER.routes), name = (v, n) => G ? G.bare(v, n) : n; S.at = P.at;
    // a search or a state can leave suppliers out: then a price says how it stands against all of them
    const part = !!S.q.trim() || !/^(Valid|Gone|)$/.test(S.filter); let last = null;
    return `<section class="ql-list ql-byroute" aria-label="Quotations by route"><div class="ql-lh ql-rh"><span>Route</span><div class="ql-l"><span class="c">Cargo</span><span class="ql-n q">Suppliers</span><span class="ql-n p" title="In RM, with every fee and SST">${part ? 'Lowest found' : 'Lowest today'}</span><span class="w">From</span><span class="u">Valid until</span><span></span></div></div>
      ${P.rows.map(v => { const r = v.r, h = G ? G.head(v) : '', top = h && h !== last ? `<div class="ql-gh"><h3>${esc(h)}</h3><small>${UI.count(G.many(h), 'route')}</small></div>` : ''; last = h; const L = shownLines(v);
        return `${top}<section class="ql-r" aria-label="${esc(r.origin)} to ${esc(r.destination)}"><div class="ql-rn"><button type="button" class="ql-name" data-qroute="${esc(r.key)}" data-qg="${esc(L.length === 1 ? L[0].key : '')}">${UI.route(name(v, r.origin), name(v, r.destination), r.end)}</button>${G || !r.way ? '' : `<small>${esc(r.way)}</small>`}</div><div class="ql-ls">${L.map(g => loadLine(r, g, { part, ids: v.ids })).join('')}</div></section>`; }).join('')}
      ${UI.pager(R.length, P.at, PER.routes, 'data-qpage', 'route')}</section>`;
  }

  /* ── 1D41 (asked) · by project number: what was quoted for it, from where to where. The routes are inside a project now (their own list
     shows only for "Routes with none valid"); a route's comparison opens from there. ── */
  const PJ = () => window.BMProject, pjKey = x => (PJ() ? PJ().key(x.project) : String(x.project || '').toUpperCase().replace(/\s+/g, '')) || '-', pjName = v => PJ() ? PJ().shown(v) : String(v || '').trim().toUpperCase(), pjNone = 'No project number';
  /** every project number with its quotations: { key, name, rows } */
  /** 1D49 (asked): every project a quotation is for: its own, and the later ones that ship the same way: [key, name] */
  const pjAll = x => [[pjKey(x), pjName(x.project)], ...alsoFor(x).map(n => [PJ() ? PJ().key(n) : n, n])].filter(([k], i, L) => L.findIndex(y => y[0] === k) === i);
  const pjKeys = x => pjAll(x).map(y => y[0]);
  const projectMap = once(list => { const m = new Map(); for (const x of list) for (const [k, n] of pjAll(x)) { if (!m.has(k)) m.set(k, { key: k, name: k === '-' ? pjNone : n, rows: [] }); m.get(k).rows.push(x); } return m; });
  /** the trip of a quotation inside one of its projects */
  const tripIn = (p, x) => tripsByProject(S.list).get(p.key + '|' + x.id) || tripOf(x);
  const tripsByProject = once(list => { const m = new Map(); for (const t of tripMap(list).values()) for (const x of t.rows) m.set(t.proj.key + '|' + x.id, t); return m; });
  function projectRows(list) {
    const m = new Map(); for (const x of list) for (const k of pjKeys(x)) { if (!m.has(k)) m.set(k, { key: k, name: projectMap(S.list).get(k).name, rows: [] }); m.get(k).rows.push(x); }
    const said = PJ() && S.q.trim() ? PJ().key(S.q.trim().split(/\s+/)[0]) : ''; if (said && m.has(said)) for (const k of [...m.keys()]) if (k !== said) m.delete(k);      // its number typed: that project, not the others its quotations are for
    const last = v => v.rows.reduce((t, x) => String(x.createdAt) > t ? String(x.createdAt) : t, ''), az = (a, b) => a.name.localeCompare(b.name, 'en', { numeric: true });
    const by = { newest: (a, b) => last(b).localeCompare(last(a)) || az(a, b), ends: (a, b) => firstEnd(a.rows).localeCompare(firstEnd(b.rows)) || az(a, b), az }[orderOf('projects')];
    return [...m.values()].sort((a, b) => (a.key === '-') - (b.key === '-') || by(a, b));
  }
  /** the lowest of some quotations, when they are for the same thing: one route, one load, the same cargo; else null */
  function lowestOf(rows) {
    const L = rows.filter(isLive), same = f => new Set(L.map(f)).size < 2, G = L.map(x => C() ? C().cargoOf(x) : x.cargo || {}), byCbm = G.every(c => c.cbm > 0);   // 1D42: the same CBM is the same cargo, one paper has the net weight and another the gross
    if (L.length < 2 || !same(tripOf) || !same(forWhat) || new Set(G.map(c => [c.cbm || 0, byCbm ? 0 : c.kg || 0, c.conts || 1, c.trips || 1].join())).size > 1) return null;
    const T = L.map(x => ({ x, t: total1(x) })).filter(v => v.t && v.t.hi - v.t.v < .005).sort((a, b) => a.t.v - b.t.v); return T.length > 1 && T[1].t.v - T[0].t.v > .005 ? T[0] : null;
  }
  /** 1D86: a trip with prices for several loads: the lowest of each ("20ft", "40HC"), for who only wants to know what one costs */
  const lowsIn = onceQ(T => comparisons(T).map(g => ({ g, f: figures(g) })).filter(v => v.f.low && v.f.low.total != null).sort((a, b) => loadAt(a.g.load) - loadAt(b.g.load)));
  const lowsHtml = r => { const L = lowsIn(r); return L.length < 2 ? '' : `<div class="ql-lows"><span>Lowest today</span>${L.slice(0, 8).map(({ g, f }) => `<button type="button" data-qroute="${esc(r.key)}" data-qg="${esc(g.key)}" title="The suppliers for ${esc(loadName(g.load, true))}, compared"><small>${esc([loadName(g.load), forLine(g)].filter(Boolean).join(' '))}</small><b>${rm(f.low.total)}</b><span>${esc(short(f.low.y.supplier))}</span></button>`).join('')}</div>`; };
  /** 1D44: why there is no lowest one, in two words */
  const noLowest = rows => { const L = rows.filter(isLive), same = f => new Set(L.map(f)).size < 2; return L.length < 2 ? '' : !same(tripOf) ? 'different routes' : !same(forWhat) ? 'different loads' : L.some(x => !total1(x)) ? 'a total is missing' : 'different cargo'; };
  const PROJ_HEAD = '<div class="ql-lh"><span>Project no.</span><span class="r">From and to</span><span class="s">Suppliers</span><span class="ql-n" title="When its quotations are for the same route and cargo">Lowest today</span><span>Ends first</span><span></span></div>';
  function projectsHtml(list) {
    const loc = inLoc(), lorries = v => { const m = new Map(), W = LQ().rows(v.rows, stKey).filter(w => w.load); for (const w of W) { if (!m.has(w.load)) m.set(w.load, []); m.get(w.load).push(w); } const N = [...m.values()].sort((a, b) => LQ().loadAt(a[0]) - LQ().loadAt(b[0])).map(G => LQ().title(G[0], G)); return N.length ? `${esc(N.slice(0, 4).join(', '))}${N.length > 4 ? `<small class="b">and ${N.length - 4} more</small>` : ''}` : '<span class="ql-off">size not written</span>'; };
    const L = projectRows(list), P = UI.pageOf(L, S.at, PER.projects); S.at = P.at;
    return `<section class="ql-list ql-projs${loc ? ' ql-projl' : ''}${canEdit() ? ' ql-projd' : ''}" aria-label="Quotations by project number">${(loc ? PROJ_HEAD.replace(/<span class="ql-n"[^>]*>Lowest today/, '<span class="lo">Lorries').replace('Suppliers', 'Hauliers') : PROJ_HEAD).replace(/<span><\/span><\/div>$/, canEdit() ? '<span></span><span></span></div>' : '$&')}${P.rows.map(v => {
      const R = [...new Set(v.rows.flatMap(tripsOf).map(x => tripIn(v, x)))].filter(Boolean), sup = [...new Map(v.rows.map(x => [supKey(x.supplier), short(x.supplier)])).values()], live = v.rows.filter(isLive), e = live.filter(x => x.validUntil).sort((a, b) => a.validUntil.localeCompare(b.validUntil))[0], U = v.rows.filter(x => !twinMap(S.list).has(x.id)), low = lowestOf(U), one = !low && U.length === 1 && total1(U[0]), by = low || one || loc || R.length !== 1 ? [] : lowsIn(R[0]).map(w => w.f.low.total).sort((a, b) => a - b);
      return `<div class="ql-tr${S.lastProj === v.key ? ' was' : ''}" data-go data-qproj="${esc(v.key)}"><span class="a"><button type="button" class="ql-name" data-qproj="${esc(v.key)}">${esc(v.name)}</button><small class="b">${UI.count(v.rows.length, 'quotation')}</small></span>
        <span class="r">${v.key === '-' ? `<span class="ql-mute">Saved before a number was needed${canEdit() ? '. Open to type them' : ''}</span>` : R.slice(0, 3).map(r => UI.route(r.origin, r.destination, r.end)).join('') + (R.length > 3 ? `<small class="b">and ${R.length - 3} more</small>` : '')}</span>
        <span class="s">${esc(sup.slice(0, 3).join(', '))}${sup.length > 3 ? ` and ${sup.length - 3} more` : ''}</span>
        ${loc ? `<span class="lo">${lorries(v)}</span>` : `<span class="ql-n t">${low ? `<b>${rm(low.t.v)}</b><small class="b">${esc(short(low.x.supplier))}</small>` : one ? `<b>${one.hi - one.v > .005 ? 'RM ' + whole(one.v) : rm(one.v)}</b>${one.hi - one.v > .005 ? `<small class="b">to ${whole(one.hi)}, by load</small>` : ''}` : by.length > 1 ? `<b>RM ${whole(by[0])}</b><small class="b">to ${whole(by[by.length - 1])}, by load</small>` : `<span class="ql-off">—</span>${noLowest(U) ? `<small class="b">${noLowest(U)}</small>` : ''}`}</span>`}
        <span class="v">${e ? `${whenBox(e)}` : `<span class="ql-off">${live.length ? 'no end date' : 'none valid'}</span>`}</span>${canEdit() ? `<span class="pd">${v.key === '-' ? '' : `<button type="button" class="ql-btn sm text danger" data-qpjdel="${esc(v.name)}" aria-label="Delete project ${esc(v.name)}">Delete</button>`}</span>` : ''}${GO}</div>`; }).join('')}
      ${UI.pager(L.length, P.at, PER.projects, 'data-qpage', 'project')}</section>`;
  }
  /** a project on its own page: under each route what was quoted, by whom, for how much and until when */
  function projectPage(p0) {
    const p = pjIn(p0), rest = p0.rows.length - p.rows.length; if (inLoc()) return localProject(p, rest);
    const now = p.rows.filter(x => isLive(x) || isFuture(x)), gone = p.rows.filter(x => !now.includes(x)), rows = S.ended || !now.length ? p.rows : now, live = p.rows.filter(isLive), none = p.key === '-';
    const by = new Map(), routes = new Set(live.flatMap(tripsOf).map(x => tripIn(p, x))).size; for (const x of rows.flatMap(tripsOf)) { const r = tripIn(p, x); if (!by.has(r)) by.set(r, []); by.get(r).push(x); }
    const v = x => { const t = total1(x); return t ? t.v : Infinity; }, R = [...by].sort((a, b) => byPlace(a[0], b[0])), nS = new Set(live.map(x => supKey(x.supplier))).size, P = UI.pageOf(R, S.at, PER.routes); S.at = P.at;
    return `<div class="ql-top">${UI.crumbs('data-qa="back1"', [['Quote records', 'data-qa="tolist"'], [esc(p.name)]])}</div>
      <section class="ql-head"><div><h2>${esc(p.name)}</h2><p>${none ? canEdit() ? 'These were saved before a project number was needed. Type it here and it goes to its project.' : 'These were saved before a project number was needed.' : live.length ? `<b>${live.length}</b> quotation${live.length === 1 ? '' : 's'} valid today from <b>${nS}</b> supplier${nS === 1 ? '' : 's'} on <b>${routes}</b> route${routes === 1 ? '' : 's'}.` : 'No quotation is valid today.'}</p></div>
        <div class="ql-acts">${xlsBtn('The quotations of this project, as an Excel file')}${canEdit() && !none ? `${pjDelBtn(p)}<button type="button" class="ql-btn" data-qa="new">New quote record</button>${scanBtn()}` : ''}</div></section>
      ${gone.length && now.length ? `<div class="ql-cap ql-pjend"><span></span>${endedBtn(gone)}</div>` : ''}
      <section class="ql-list ql-proj1" aria-label="Quotations of ${esc(p.name)}">${none ? `<datalist id="qrProjectsL">${projects().map(v => `<option value="${esc(v)}"></option>`).join('')}</datalist>` : ''}${QUOTE_HEAD.replace('<span>Route</span>', none && canEdit() ? '<span>Its project number</span>' : '<span>Mode and ports</span>')}${P.rows.map(([r, L]) => { const low = lowestOf(L), usable = L.filter(isLive), job = !none && usable.length && canStart();
        return `<div class="ql-gh"><h3><button type="button" class="ql-name" data-qroute="${esc(r.key)}" data-qg="" title="Every supplier on this route, compared">${esc(r.origin)} → ${esc(r.destination)}</button></h3><small>${UI.count(L.length, 'quotation')}</small>${job ? `<button type="button" class="ql-btn sm" data-qpjob="${esc(p.key)}" data-r="${esc(r.key)}" title="A job with this project number, this route and ${usable.length === 1 ? 'this quotation' : 'these quotations'}">Start a job</button>` : ''}${!none && canEdit() ? shareBtn(p.key + '|' + r.key, (usable.length ? usable : L).map(x => x.id)) : ''}</div>${low ? '' : lowsHtml(r)}${shareHtml(p.key + '|' + r.key)}${L.sort((a, b) => rankOf(a) - rankOf(b) || v(a) - v(b)).map(x => quoteRow(x, low && low.x.id === x.id, r)).join('')}`; }).join('')}
      ${UI.pager(R.length, P.at, PER.routes, 'data-qpage', 'route')}</section>${restNote(p, rest)}`;
  }
  /* 1D64 (asked: how do I delete a project?) · a project number out of Quote Data. What is for this project only is deleted (and can be put back); a quotation
     that is for another project too stays there. Said first, quotation by quotation, then done as it was said */
  const pjDelBtn = p => `<button type="button" class="ql-btn danger" data-qpjdel="${esc(p.name)}">Delete project</button>`;
  async function askDelProject(no) {
    if (!canEdit() || S.busy) return; let d; S.busy = 'pjdel';
    try { d = await api('/api/quote-records/delete-project', { body: { project: no, ask: true } }); } catch (e) { toast(esc(e.message), 'bad'); return; } finally { S.busy = ''; }
    const nos = L => { const T = L.slice(0, 8).map(x => `${esc(x.recordNo)} <small>${esc(short(x.supplier))}</small>`); return `<ul class="qr-pjl">${T.map(t => `<li>${t}</li>`).join('')}${L.length > 8 ? `<li>and ${L.length - 8} more</li>` : ''}</ul>`; };
    const D = d.delete || [], K = d.keep || [], pj = esc(d.project), other = [...new Set(K.flatMap(x => x.for))], may = !D.length || canDelete(), from = document.activeElement;
    if (!D.length && !K.length) { toast(`${pj} has no quotation any more`); refresh(true); return; }
    document.getElementById('qrPjDel')?.remove(); const m = document.createElement('div'); m.className = 'qr-modal qr-app'; m.id = 'qrPjDel'; m.setAttribute('role', 'alertdialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrPjDelT');
    m.innerHTML = `<div class="qr-mbox"><h3 id="qrPjDelT">Delete ${pj} from Quote Data?</h3>
      ${D.length ? `<p class="qr-msub"><b>${UI.count(D.length, 'quotation')} will be deleted.</b> Deleted by mistake? You can put ${D.length === 1 ? 'it' : 'them'} back for 2 days, under the list.</p>${nos(D)}` : ''}
      ${K.length ? `<p class="qr-msub"><b>${UI.count(K.length, 'quotation')} will stay</b>, under ${esc(other.slice(0, 4).join(', '))}${other.length > 4 ? ` and ${other.length - 4} more` : ''}. Only the number ${pj} is taken off.</p>${nos(K)}` : ''}
      <p class="qr-msub">Your jobs are not changed.${may ? '' : ' Only a manager, the COO or an administrator can delete a quotation.'}</p>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-pd="no">Keep it</button>${may ? `<button type="button" class="qr-btn primary danger" data-pd="yes">Delete ${pj}</button>` : ''}</div></div>`;
    document.body.appendChild(m); const end = () => { m.remove(); try { from && from.isConnected && from.focus(); } catch (_) { /* gone */ } };
    m.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); end(); } });
    m.addEventListener('click', async e => { const b = e.target.closest('[data-pd]'); if (!b) { if (e.target === m) end(); return; } if (b.dataset.pd === 'no') return end(); if (m.dataset.on) return; m.dataset.on = '1'; b.disabled = true; b.textContent = 'Deleting…';
      try { await api('/api/quote-records/delete-project', { body: { project: d.project, ids: D.map(x => x.id) } }); m.remove(); const inside = S.page === 'proj'; await refresh(true); if (inside && !projectMap(S.list).has(S.proj)) back(); toast(`${pj} is deleted from Quote Data`, 'good'); }
      catch (err) { m.remove(); toast(esc(err.message), 'bad', 6000); await refresh(true); } });
    m.querySelector('[data-pd="no"]').focus();
  }
  /** what the project has in the other list */
  const restNote = (p, n) => n ? `<div class="ql-note"><span>${esc(p.name)} has ${UI.count(n, inLoc() ? 'other quotation' : 'lorry quotation')} too, in ${areaName(!inLoc())}.</span><button type="button" class="ql-link" data-qproj="${esc(p.key)}" data-area="${inLoc() ? 'rec' : 'loc'}">Show ${n === 1 ? 'it' : 'them'}</button></div>` : '';
  /** 1D49 (asked) · a project of Local Quotes: a card for each of its routes, a line in it for each lorry; valid, ending, expired */
  const wayKey = x => { const k = routeKey(x), F = window.BMQuoteFind; return (F && F.ours && F.ours(x.origin) ? 'home' : k.slice(0, k.indexOf('>'))) + k.slice(k.indexOf('>')); };
  function localProject(p, rest) {
    const none = p.key === '-', live = p.rows.filter(isLive), nS = new Set(live.map(x => supKey(x.supplier))).size, nR = new Set(live.flatMap(tripsOf).map(wayKey)).size, ways = new Set(p.rows.flatMap(tripsOf).map(wayKey)).size;
    const head = `<div class="ql-top">${UI.crumbs('data-qa="back1"', [['Local Quotes', 'data-qa="tolist"'], [esc(p.name)]])}</div>
      <section class="ql-head"><div><h2>${esc(p.name)}</h2><p>${none ? 'These were saved before a project number was needed.' : ''}${live.length ? `${none ? ' ' : ''}<b>${live.length}</b> quotation${live.length === 1 ? '' : 's'} valid today from <b>${nS}</b> haulier${nS === 1 ? '' : 's'} on <b>${nR}</b> route${nR === 1 ? '' : 's'}.` : none ? '' : `No quotation is valid today${ways > 1 ? ` on its ${ways} routes` : ''}.`}</p></div>
        <div class="ql-acts">${xlsBtn('The quotations of this project, as an Excel file')}${canEdit() && !none ? `${pjDelBtn(p)}<button type="button" class="ql-btn" data-qa="new">New quote record</button>${scanBtn()}` : ''}</div></section>`;
    const type = none && canEdit() ? `<section class="ql-list ql-proj1"><datalist id="qrProjectsL">${projects().map(v => `<option value="${esc(v)}"></option>`).join('')}</datalist>${QUOTE_HEAD.replace('<span>Route</span>', '<span>Its project number</span>')}${p.rows.map(x => quoteRow(x)).join('')}</section>` : '';
    return LQ().page({ list: p.rows, loc: S.loc, get at() { return S.at; }, set at(v) { S.at = v; } }, { head: head + type, esc, UI, rm, short, day, twice: canEdit() ? w => { const x = S.list.find(r => r.id === paperId(w.x.id)); const one = x && !(x.lines || []).some(l => l !== w.l && !(l.type === w.l.type && l.rate === w.l.rate) && !l.cond && Number(l.rate) > 0), at = !x ? -1 : one ? canDelete() ? 'all' : -1 : placeOf(x, w.l); return `<span class="ql-dupb">${peekBtn(x || w.x, 'ql-btn sm')}${at === -1 ? '' : delBtn(x, w.l, at)}</span>`; } : null, stKey, stWords, supKey, docLink, pjName, loadName: k => loadName(k), alsoFor, tripKey: wayKey, asks: askable, canJob: canJob() && !none, scanBtn: '', newBtn: '',
      from: x => none || pjKey(x) === p.key ? alsoFor(x).length ? `also for ${alsoFor(x).slice(0, 3).join(', ')}` : '' : `quoted for ${pjName(x.project) || 'no project'}`, share: canEdit() && !none ? { btn: shareBtn, html: shareHtml } : null,
      routeJob: g => canJob() && !none && g.rows.some(w => /valid|soon/.test(w.st) && w.rate) ? `<button type="button" class="ql-btn sm" data-locroute="${esc(g.key)}" title="A job with this project number and this route: every haulier side by side">Start a job</button>` : '',
      when: whenBox, askBtn: x => canEdit() && askable(x) && window.BMQuoteData ? `<small class="b"><button type="button" class="ql-link" data-qask="${esc(x.id)}">Ask for new rates</button></small>` : '' }) + restNote(p, rest);
  }
  async function saveProject(id) {
    const x = S.list.find(r => r.id === id), i = host.querySelector(`[data-qpjset="${CSS.escape(id)}"]`), v = i ? i.value.trim() : ''; if (!x || S.busy) return; if (!v) { toast('Type the project number first', 'bad'); if (i) i.focus(); return; }
    const kept0 = Object.fromEntries([...host.querySelectorAll('[data-qpjset]')].filter(n => n !== i && n.value.trim()).map(n => [n.dataset.qpjset, n.value])); S.busy = 'pj'; i.disabled = true;
    try { const r = await api(`/api/quote-records/${encodeURIComponent(id)}/project`, { body: { project: v, rev: x.rev || 0 } }); S.list = S.list.map(y => y.id === id ? { ...y, ...r.record } : y); toast(`✓ ${esc(x.recordNo)} is in ${esc(v.toUpperCase())}`, 'good'); if (!projectMap(S.list).has('-')) put({}); }
    catch (e) { toast(esc(e.message), 'bad'); if (e.status === 409) await refresh(true); }
    S.busy = ''; const y = window.scrollY; render(); window.scrollTo(0, y); for (const [k, w] of Object.entries(kept0)) { const n = host.querySelector(`[data-qpjset="${CSS.escape(k)}"]`); if (n) n.value = w; } host.querySelector('[data-qpjset]')?.focus({ preventScroll: true });
  }
  const canStart = () => !!(window.BMQuoteData && window.BMQuoteData.startJob);
  /** a job for a project's route: with its number and the newest valid quotation of each supplier */
  function startProject(k, rk) {
    const p = projectMap(S.list).get(k), seen = new Set(), L = p ? p.rows.flatMap(tripsOf).filter(x => isLive(x) && (tripIn(p, x) || {}).key === rk).sort((a, b) => String(b.quoteDate || b.createdAt).localeCompare(String(a.quoteDate || a.createdAt)) || String(b.createdAt).localeCompare(String(a.createdAt))).filter(x => !seen.has(supKey(x.supplier)) && seen.add(supKey(x.supplier))).slice(0, 6) : []; if (!L.length) return;
    const r = tripIn(p, L[0]), x = C().fullest(L), c = (L.find(y => (y.cargo || {}).cbm) || x).cargo || {}; if (!window.BMQuoteData.startJob({ ...x, direction: wayFor(x, r), project: p.name, want: { load: loadOn(x), ids: L.map(y => y.id), cbm: c.cbm || 0, kg: c.kg || 0 } })) toast('The Jobs page is not open to your account', 'bad');
  }

  /* ── 1D49, 1D65 (asked) · the quotations of an old project for a new project number: the number is typed once, and the new project gets a copy of each, with its own number.
     What is deleted or changed in one project stays as it is in the other ── */
  const shareBtn = (at, ids) => `<button type="button" class="ql-btn sm" data-qshare="${esc(at)}" data-ids="${esc([...new Set(ids.map(paperId))].join(','))}" aria-expanded="${!!(S.share && S.share.at === at)}">Use for another project</button>`;
  function shareHtml(at) {
    const s = S.share; if (!s || s.at !== at) return ''; const n = s.ids.length, busy = S.busy === 'share' ? ' disabled' : '';
    return `<div class="ql-share"><label class="ql-f"><span>New project number</span><input data-qshareno maxlength="60" autocomplete="off" placeholder="e.g. PB0999" value="${esc(s.no || '')}"></label><button type="button" class="ql-btn ql-main" data-qsharego=""${busy}>Save</button>${canStart() && canJob() && s.live ? `<button type="button" class="ql-btn" data-qsharego="job"${busy}>Save and start a job</button>` : ''}<button type="button" class="ql-link" data-qshareno1>Cancel</button><p>That project gets its own copy of ${n === 1 ? 'this quotation' : `these ${n} quotations`}. Deleting or changing a copy does not touch the original.</p></div>`;
  }
  function openShare(at, ids) { S.share = S.share && S.share.at === at ? null : { at, ids, no: '', live: ids.some(i => isLive(S.list.find(x => x.id === i) || {})) }; const y = window.scrollY; render(); window.scrollTo(0, y); (host.querySelector('[data-qshareno]') || [...host.querySelectorAll('[data-qshare]')].find(b => b.dataset.qshare === at))?.focus({ preventScroll: true }); }
  /** the numbers one quotation serves: two on one paper, or given before a copy was made of it. Deleted for one of them, it stays for the others */
  const delFor = x => [...new Set([...String(x.project || '').split(/\s*[&,;]\s*/), ...(x.alsoFor || [])].filter(Boolean).map(pjName))];
  async function saveShare(then) {
    const s = S.share, i = host.querySelector('[data-qshareno]'), v = i ? pjName(i.value.trim()) : ''; if (!s || S.busy) return; s.no = v; if (!v || !/\d/.test(v) || PJ() && !PJ().keys(v).length) { toast('Type the new project number first, e.g. PB0999', 'bad'); if (i) i.focus(); return; }
    const all = s.ids.map(id => S.list.find(x => x.id === id)).filter(Boolean); if (all.length && all.every(x => pjKeys(x).includes(PJ() ? PJ().key(v) : v))) { toast(`${esc(v)} has ${all.length === 1 ? 'this quotation' : 'these quotations'} already`, 'bad'); if (i) i.focus(); return; }
    S.busy = 'share'; for (const b of host.querySelectorAll('[data-qsharego]')) b.disabled = true;
    try {
      const d = await api('/api/quote-records/also', { body: { ids: s.ids, project: v } }), made = d.records || [], ids = new Set(made.map(x => x.id)); S.list = [...made, ...S.list.filter(x => !ids.has(x.id))]; useMark();
      if (PJ() && PJ().forget) PJ().forget(); S.share = null; S.busy = ''; toast(`✓ ${esc(v)} has its own copy of ${made.length === 1 ? 'the quotation' : `${made.length} quotations`}`, 'good');
      const k = PJ() ? PJ().key(v) : v, p = projectMap(S.list).get(k); if (then === 'job' && p) { const x = p.rows.flatMap(tripsOf).find(y => (ids.has(paperId(y.id)) || s.ids.includes(paperId(y.id))) && isLive(y)); if (x) { render(); return startProject(k, tripIn(p, x).key); } } if (p) openProj(k); else render();
    } catch (e) { S.busy = ''; toast(esc(e.message), 'bad'); render(); }
  }
  /** a number typed by mistake is taken off again */
  async function dropShare(no) { const x = S.cur; if (!x || S.busy) return; S.busy = 'share'; try { const d = await api('/api/quote-records/also', { body: { ids: [x.id], project: no, on: false } }), r = (d.records || [])[0]; if (r) { S.list = S.list.map(y => y.id === r.id ? { ...y, ...r, alsoFor: r.alsoFor || [] } : y); useMark(); S.cur = S.list.find(y => y.id === r.id); if (PJ() && PJ().forget) PJ().forget(); toast(`${esc(x.recordNo)} is not for ${esc(no)} any more`, 'good'); } } catch (e) { toast(esc(e.message), 'bad'); } S.busy = ''; render(); }
  /** the project a job is started for: the one looked at, when the quotation is for it as well */
  const numberFor = x => { const p = S.page === 'proj' && S.proj !== '-' ? S.proj : '', hit = pjAll(x).slice(1).find(([k]) => k === p); return hit ? hit[1] : x.project || ''; };

  /* ── by supplier: what each one quotes for, how often it is the lowest, whom to ask for new rates ── */
  function suppliersHtml(list) {
    const L = supplierRows(list), P = UI.pageOf(L, S.at, PER.suppliers), loadsOf = f => esc(loadWords(f.loads)); S.at = P.at;
    return `<section class="ql-list ql-sups" aria-label="Quotations by supplier"><div class="ql-lh"><span>Supplier</span><span class="b0">Quotes for</span><span class="ql-n">Routes</span><span class="ql-n">Valid quotations</span><span class="ql-n" title="Of the routes and loads that others quote too">Lowest on</span><span>Ends first</span><span>New rates needed</span><span></span></div>
      ${P.rows.map(s => { const f = supplierFigures(s), e = f.ends;
        return `<div class="ql-tr${S.lastSup === s.key ? ' was' : ''}" data-go data-qsup="${esc(s.key)}"><span class="a"><button type="button" class="ql-name" data-qsup="${esc(s.key)}">${esc(short(s.name))}</button>${f.where.length ? `<small class="b">${esc(f.where.slice(0, 3).join(', '))}${f.where.length > 3 ? ` and ${f.where.length - 3} more` : ''}</small>` : ''}${f.loads.length ? `<small class="b ql-mid">${loadsOf(f)}</small>` : ''}</span><span class="b0">${loadsOf(f) || '<span class="ql-off">—</span>'}</span>
          <span class="ql-n b1">${f.routes || '<span class="ql-off">0</span>'}<span class="ql-q"> route${f.routes === 1 ? '' : 's'}</span></span><span class="ql-n b2">${f.live.length || '<span class="ql-off">0</span>'}<span class="ql-q"> valid</span></span>
          <span class="ql-n b3">${f.low ? `<b class="t-ok">${f.low}</b> <small>of ${f.lines}</small>` : `<span class="ql-off">${f.lines ? `none <small>of ${f.lines}</small>` : '—'}</span>`}<span class="ql-q"> lowest</span></span>
          <span class="b4">${e ? `${whenBox(e)}` : '<span class="ql-off">—</span>'}</span>
          <span class="b5">${f.ask.length ? `<b>${f.ask.length}</b>${canEdit() && window.BMQuoteData ? ` <button type="button" class="ql-link" data-qaskall="${esc(s.key)}" title="One message to ${esc(short(s.name))} for all of them">Ask</button>` : ''}` : '<span class="ql-off">—</span>'}</span>${GO}</div>`; }).join('')}
      ${UI.pager(L.length, P.at, PER.suppliers, 'data-qpage', 'supplier')}</section>`;
  }

  /* ── one after another ── */
  /** a quotation in the list: whose it is, its route, what it is for, what it comes to, how long it is valid */
  /** 1D41 (asked): the supplier's own document, from the list as well */
  const docLink = x => (x.files || []).length ? `<a class="ql-link qr-doc1" href="${esc(docUrl(x, x.files[0]))}" target="_blank" rel="noopener" title="${esc(x.files[0].name)}">View document</a>` : '';
  function quoteRow(x, low, trip) {
    const k = stKey(x), t = total1(x), r = routeOf(x), cg = cargoLine(x).replace(/ · /g, ', '), up = t && t.hi - t.v > .005;
    // 1D75: how many its total is for ("2 x 40HC", "3 trips"): RM 9,171.60 beside "40HC" read as the price of one
    const L1 = loads1(x), cm = L1.length === 1 && C() ? C().cargoOf(x) : null, box = cm && isBox(L1[0]) && cm.conts > 1 ? cm.conts : 0, go = cm && isVehicle(L1[0]) && cm.trips > 1 ? cm.trips : 0;
    return `<div class="ql-tr rec${/expired|withdrawn/.test(k) ? ' ql-off' : ''}${S.last === x.id || S.marks && S.marks.has(x.id) ? ' was' : ''}" data-go data-qopen="${esc(x.id)}"><span class="a"><button type="button" class="ql-name" data-qopen="${esc(x.id)}">${esc(x.recordNo)}</button><small class="b">${day(x.quoteDate || localDay(x.createdAt))}</small>${docLink(x) ? `<small class="b">${docLink(x)}</small>` : ''}${twinTag(x)}</span>
      <span class="s"><b>${esc(short(x.supplier))}</b>${low === true ? ' <em class="ql-lowest">Lowest</em>' : ''}${x.quoteRef ? `<small class="b" title="Their quotation number">${esc(x.quoteRef)}</small>` : ''}${S.page === 'proj' && S.proj !== '-' ? S.proj !== pjKey(x) ? `<small class="b">quoted for ${esc(pjName(x.project) || 'no project')}</small>` : alsoFor(x).length ? `<small class="b">also for ${esc(alsoFor(x).slice(0, 4).join(', '))}</small>` : '' : ''}</span>
      <span class="r">${S.page === 'proj' && (S.proj === '-' || !inLoc()) ? (S.proj === '-' && canEdit() ? `<span class="ql-setpj"><input data-qpjset="${esc(x.id)}" list="qrProjectsL" maxlength="60" autocomplete="off" placeholder="e.g. PB0923" aria-label="Project number of ${esc(x.recordNo)}"><button type="button" class="ql-btn sm" data-qpjsave="${esc(x.id)}">Save</button></span>` : `${esc([x.mode, x.term].filter(Boolean).join(', ')) || (x.pol || x.pod ? '' : '<span class="ql-off">—</span>')}${ownRoute(x, trip) ? `<small class="b" title="From and To as this supplier writes them">${esc(ownRoute(x, trip))}</small>` : x.pol || x.pod ? `<small class="b">${esc(x.pol || '?')} to ${esc(x.pod || '?')}</small>` : ''}`) : (r ? UI.route(r.origin, r.destination, r.end) : '') + (alsoTo(x) ? `<small class="b">${esc(alsoTo(x))}</small>` : '') + (x.project ? `<small class="b">${esc(x.project)}</small>` : '')}</span>
      <span class="c">${box ? box + ' x ' : ''}${esc(forWhat(x))}${cg || go ? `<small class="b">${esc([go ? go + ' trips' : '', cg].filter(Boolean).join(', '))}</small>` : ''}</span>
      <span class="ql-n t">${t ? `<b title="${t.how === 'the fees read' ? 'From the fees read' : 'Their own total'}">${up ? 'RM ' + whole(t.v) : rm(t.v)}</b>${up ? `<small class="b">to ${whole(t.hi)}, by load</small>` : /before/.test(t.how) ? '<small class="b">before SST</small>' : ''}${!up && t.paper ? `<small class="b t-soon" title="The supplier’s own total. It is not what its prices come to">their paper: <span class="nb">${rm(t.paper)}</span></small>` : ''}` : '<span class="ql-off">no total</span>' + fxShort(C() ? C().noFx(x) : [])}</span>
      <span class="v">${whenBox(x)}${canEdit() && askable(x) && window.BMQuoteData ? `<small class="b"><button type="button" class="ql-link" data-qask="${esc(x.id)}" title="A message to ${esc(short(x.supplier))}, ready to send">Ask for new rates</button></small>` : ''}</span>${GO}</div>`;
  }
  const QUOTE_HEAD = '<div class="ql-lh rec"><span>No.</span><span>Supplier</span><span>Route</span><span class="c">Cargo</span><span class="ql-n" title="Worked out from its prices, for the cargo it was quoted for">Comes to</span><span>Validity</span><span></span></div>';
  function allHtml(list) {
    const L = allRows(list), P = UI.pageOf(L, S.at, PER.all); S.at = P.at;
    return `<section class="ql-list" aria-label="All quotations">${QUOTE_HEAD}${P.rows.map(quoteRow).join('')}${UI.pager(L.length, P.at, PER.all, 'data-qpage', 'quotation')}</section>`;
  }

  /* ── the page ── */
  const canJob = () => !!(window.BMQuoteData && window.BMQuoteData.canStart && window.BMQuoteData.canStart());
  const scanBtn = () => canEdit() ? `<label class="ql-btn ql-main" title="PDF, Excel, Outlook e-mail or photo. Choose one or several: they open one after another to be checked">Scan quotations<input type="file" data-qscan multiple accept="${ACCEPT}"></label>` : '';
  const xlsBtn = t => window.BMQuoteData ? `<button type="button" class="ql-btn" data-qa="export" ${S.busy === 'export' ? 'disabled' : ''} title="${esc(t)}">${S.busy === 'export' ? 'Making the file…' : 'Export to Excel'}</button>` : '';
  function render() { if (!host) return; tabs(); if (UI.fit) UI.fit(host); S.drawing = true; try { drawPage(); } finally { S.drawing = false; } if (PJ()) host.querySelectorAll('[data-qform] [name="project"],[data-qpjset],[data-qshareno]').forEach(i => PJ().attach(i, { say: i.dataset.qpjset === undefined && i.dataset.qshareno === undefined })); if (UI.plots) UI.plots(host); tidy(); }
  /** 1D20: the other suppliers of a record keep a column a kind of fee while the columns can be read side by side; else the total only */
  function tidy() { if (host && host.querySelectorAll) host.querySelectorAll('.qr-cmp-scroll').forEach(w => { w.classList.remove('tight'); if (w.scrollWidth > w.clientWidth + 1) w.classList.add('tight'); }); }
  function drawPage() {
    if (!S.form && S.paper) paperOf(null);
    if (S.form) { putForm(pageHtml(formHtml(), 'form')); attachPlaces(); setTimeout(showRead, 60); return; }
    if (S.cur) { host.innerHTML = pageHtml(detailHtml(S.cur), 'detail'); return; }
    if (S.loaded && !S.error && S.list.length && S.page === 'route' && S.cmp) { host.innerHTML = comparePage(); return; }
    if (S.loaded && !S.error && S.list.length && S.page === 'route' && routeOf(S.route)) { host.innerHTML = routePage(routeOf(S.route)); wirePick(); return; }
    if (S.loaded && !S.error && S.list.length && S.page === 'sup' && supIn(S.sup)) { host.innerHTML = supplierPage(supIn(S.sup)); return; }
    if (S.loaded && !S.error && S.list.length && S.page === 'proj' && projectMap(S.list).has(S.proj)) { host.innerHTML = projectPage(projectMap(S.list).get(S.proj)) + goneHtml(S.proj); return; }
    host.innerHTML = listPage() + goneHtml(); wirePick();
  }
  /* ── 1D55, 1D65 (asked) · the quotations deleted lately stand under the list for two days: put back, or deleted for good now. After the two days each is gone by itself ── */
  const goneAt = x => Date.parse(x.until || '') || 0;
  const goneIn = x => { const t = goneAt(x), h = (t - Date.now()) / 36e5; return h <= 1 ? 'in less than an hour' : h < 24 ? `in ${Math.floor(h)} hour${h < 2 ? '' : 's'}` : `on ${day(localDay(x.until))}`; };
  const goneList = pj => (S.gone || []).filter(x => (areaOf(x) === 'loc') === inLoc() && (!pj || pjKey(x) === pj) && (!x.until || goneAt(x) > Date.now()) && !S.list.some(y => y.id === x.id));
  function goneHtml(pj) {
    if (!S.loaded || S.error || !canEdit()) return ''; const L = goneList(pj); if (!L.length) return '';
    const price = x => (x.lines || []).filter(l => !l.cond && Number(l.rate) > 0), said = x => { const P = price(x); return P.slice(0, 5).map(l => `${esc(l.type)} <span class="nb">${rmRate(l.rate, l.currency)}</span>`).join(', ') + (P.length > 5 ? `, and ${P.length - 5} more` : ''); };
    const off = S.busy === 'gone' ? 'disabled' : '', it = L.length === 1 ? 'it' : 'them', may = canDelete();
    const sure = (id, q) => `<span class="qr-delq" role="group" aria-label="${esc(q)}"><b>${esc(q)}</b><button type="button" class="ql-btn sm" data-qgone="no">Keep</button><button type="button" class="ql-btn sm danger" data-qgone="purge" data-id="${esc(id)}" ${off}>Delete for good</button></span>`;
    return `<div class="ql-note qr-gonebar"><span><b>${UI.count(L.length, 'quotation')} deleted lately.</b> ${L.length === 1 ? 'It goes' : 'Each goes'} away for good 2 days after it was deleted.</span><button type="button" class="ql-link" data-qgone="open" aria-expanded="${!!S.goneOn}">${S.goneOn ? 'Close' : `Show ${it}`}</button></div>${S.goneOn ? `<section class="ql-list qr-gone" aria-label="Deleted lately">${may && L.length > 1 ? `<div class="qr-goneall">${S.goneAsk === '*' ? sure('*', `Delete all ${L.length} for good? They cannot be put back.`) : `<button type="button" class="ql-btn sm danger" data-qgone="ask" data-id="*" ${off}>Delete all ${L.length} for good</button>`}</div>` : ''}${L.slice(0, 30).map(x => `<div class="qr-gonerow"><div><b>${esc(short(x.supplier))}</b> <span class="ql-mute">${esc([x.recordNo, x.quoteRef, pj ? '' : pjName(x.project)].filter(Boolean).join(', '))}</span><small class="b">${esc(x.origin)} → ${esc(x.destination)}</small><small class="b">${said(x)}</small><small class="b">Deleted on ${day(localDay(x.deletedAt))}${x.deletedBy ? ' by ' + esc(x.deletedBy) : ''}${x.until ? `. <b class="t-soon">Gone for good ${goneIn(x)}</b>` : ''}</small></div>${S.goneAsk === x.id ? sure(x.id, 'Delete it for good? It cannot be put back.') : `<span class="qr-goneb">${peekBtn(x, 'ql-btn sm')}<button type="button" class="ql-btn sm ql-main" data-qgone="back" data-id="${esc(x.id)}" ${off}>Put back</button>${may ? `<button type="button" class="ql-btn sm danger" data-qgone="ask" data-id="${esc(x.id)}" ${off} aria-label="Delete ${esc(x.recordNo)} for good">Delete</button>` : ''}</span>`}</div>`).join('')}</section>` : ''}`;
  }
  async function goneDo(a, id) {
    const still = () => { const y = window.scrollY; render(); window.scrollTo(0, y); };
    if (a === 'open') { S.goneOn = !S.goneOn; S.goneAsk = ''; return still(); }
    if (a === 'ask' || a === 'no') { S.goneAsk = a === 'ask' ? id : ''; still(); if (S.goneAsk) host.querySelector('.qr-gone [data-qgone="no"]')?.focus(); return; }
    if (a === 'purge') { if (S.busy) return; const ids = id === '*' ? goneList(S.page === 'proj' && !S.cur ? S.proj : '').map(x => x.id) : [id]; S.busy = 'gone';
      try { await api('/api/quote-records/purge', { body: { ids } }); S.gone = (S.gone || []).filter(x => !ids.includes(x.id)); toast(`${ids.length === 1 ? 'It is' : 'They are'} deleted for good`, 'good'); } catch (e) { toast(esc(e.message), 'bad'); }
      S.busy = ''; S.goneAsk = ''; return still(); }
    const x = (S.gone || []).find(q => q.id === id); if (!x || S.busy) return; S.busy = 'gone';
    try { const d = await api(`/api/quote-records/${encodeURIComponent(id)}/undelete`, { body: {} }); S.busy = ''; S.last = id; await refresh(true); render(); toast(`✓ ${esc(d.record.recordNo)} of ${esc(short(d.record.supplier))} is back`, 'good'); }
    catch (e) { S.busy = ''; render(); toast(esc(e.message), 'bad'); }
  }

  /* ── 1D55 (asked) · a new quotation of a haulier is scanned: its older one for the same trip is shown at once, price beside price, and only the ticked prices are
     replaced ("Low loader RM 3,300.00 becomes RM 3,150.00. The other 5 prices stay in Q2612-07.") ── */
  const SW = () => window.BMQuoteSwap;
  function swapOf(f) { if (!SW() || !f || f.id || f.known || f.reading) return []; const own = f.replaceOf && S.list.filter(x => x.id === f.replaceOf && x.mode === 'Land'); if (own && !own.length) return [];   // 1D56: "Replace with a new quotation" of a lorry quotation: its prices are ticked too
    const T = new Set(sameAs(f).filter(t => t.k === 'file' || t.k === 'same').map(t => t.x.id)); try { return SW().of({ ...recOfForm(f), project: f.project }, own || S.list, wayKey, pjName(f.project)).filter(g => !T.has(g.x.id)).slice(0, 4); } catch (_) { return []; } }
  function swapHtml(f) {
    if (!SW() || f.id || f.reading) return ''; const G = swapOf(f), nm = f.nameOk ? '' : SW().name(f.supplier, S.list.map(x => x.supplier));
    const who = nm ? `<div class="qr-swapn"><span>Is <b>${esc(f.supplier)}</b> the same company as <b>${esc(nm)}</b>?</span><button type="button" class="qr-btn" data-qswap="name" data-v="${esc(nm)}">Yes, use that name</button><button type="button" class="qr-btn" data-qswap="other">No</button></div>` : '';
    return who + G.map(g => { const x = g.x, no = esc(x.recordNo), L = new Set(SW().on(g, f.swap).map(r => r.at)), same = r => r.now != null && r.now === r.old && r.cur === r.nowCur, stay = g.rows.length > 12 && !(f._swapAll && f._swapAll.has(x.id)) ? g.rows.filter(same) : [], rows = stay.length > 3 ? g.rows.filter(r => !same(r)) : g.rows;   // 1D70: of a long list the prices that changed; those that are the same with one click
      return `<section class="qr-swap" data-swap="${esc(x.id)}"><div class="qr-swaph"><div><b>${no} is their older quotation for this trip</b><p>${esc([x.quoteRef, x.quoteDate ? day(x.quoteDate) : '', x.state === 'Expired' ? 'ended' : ''].filter(Boolean).join(', '))}</p></div>${peekBtn(x)}</div>
        ${g.newer ? '<p class="qr-swapw">Its date is later than the one you scanned. Look before you tick.</p>' : ''}
        <table class="qr-swapt"><thead><tr><th><span class="sr">Replace</span></th><th>Tick what the new one replaces</th><th class="num">Old price</th><th class="num">New price</th></tr></thead><tbody>${rows.map(r => `<tr class="${L.has(r.at) ? 'on' : ''}"><td><input type="checkbox" id="sw${esc(x.id)}${r.at}" data-qswapt="${esc(x.id)}" value="${r.at}" ${L.has(r.at) ? 'checked' : ''}></td><td><label for="sw${esc(x.id)}${r.at}">${esc(r.type)}</label></td><td class="num">${L.has(r.at) ? `<s>${rmRate(r.old, r.cur)}</s>` : rmRate(r.old, r.cur)}</td><td class="num">${r.now == null ? '<span class="qr-swap0">not in the new one</span>' : r.now === r.old && r.cur === r.nowCur ? 'the same' : `<b>${rmRate(r.now, r.nowCur)}</b>`}</td></tr>`).join('')}</tbody></table>${stay.length > 3 ? `<button type="button" class="qr-btn sm qr-swapmore" data-qswapall="${esc(x.id)}">Show the ${stay.length} prices that are the same</button>` : ''}
        <p class="qr-swaps" role="status">${esc(SW().say(g, f.swap, (v, c) => rmRate(v, c).replace(/<[^>]*>/g, '')).replace(x.id === f.replaceOf ? / is then out of use\./ : /$^/, ' keeps its number.'))}</p></section>`; }).join('');
  }
  const swapN = f => { const P = SW() ? SW().picks(swapOf(f), f.swap) : []; return P.reduce((n, p) => n + p.at.length, 0); };
  /* 1D56 (asked) · "View": the old quotation in a window over the form, its prices and the supplier's own paper; what is being scanned stays as it is */
  const peekBtn = (x, cls) => `<button type="button" class="${cls || 'qr-btn sm'} qr-peekb" data-qpeek="${esc(x.id)}" title="See ${esc(x.recordNo)} without leaving this page">View</button>`;
  /* 1D67 (asked) · "View" on a quotation that is there already: what is different, fee by fee — the price kept, the price of the new one, how much it went up or
     down, and what each comes to. The new one is the form that is open, or (a quotation saved twice) the one on the page. */
  function peekWith(x) {
    const R = S.rep, f = S.form; if (R && !R.edit && R.x && R.x.id === x.id) return { g: R.got, name: 'New one' };
    if (f) { if (f.id || f.known || f.reading || !(f.lines || []).length) return null; readForm(); return f.replaceOf === x.id || sameAs(f).some(t => t.x.id === x.id) ? { g: payloadOf(f), name: 'New one' } : null; }
    const t = S.cur && S.cur.id !== x.id ? twinOf(S.cur) : null; return t && t.x.id === x.id ? { g: S.cur, name: S.cur.recordNo } : null;
  }
  const PEEKF = new Set(['Quotation no.', 'Quotation date', 'Valid until', 'From', 'To', 'Project', 'Term', 'SST %', 'Payment', 'Port of loading', 'Port of discharge']), PEEKL = /, (Qty|minimum|SST|charged|alternative|exchange rate|included|percentage of)$/;
  function peekDiff(x, w) {
    const D = window.BMQuoteDiff; if (!D || !w) return ''; const g = w.g, all = D.diff(x.lines || [], g.lines || []), sum = D.summary(all), calc = C(), cargo = calc ? (g.cargo && (g.cargo.cbm || g.cargo.kg) ? calc.cargoOf(g) : calc.cargoOf(x)) : null;
    const F = editFacts(x, g, all).filter(([t, , b]) => PEEKF.has(t) && (b || t !== 'Project')), own = editFacts(x, g, all).filter(([t]) => PEEKL.test(t)), T = calc ? totalsOf(x, g, cargo) : [], still_ = !all.some(c => c.dir !== 'same');
    const more = c => own.filter(([t]) => t.replace(PEEKL, '') === c.type).map(([t, a, b]) => `<small class="qr-peekq">${esc(PEEKL.exec(t)[1])} ${esc(a || '\u2014')} \u2192 ${esc(b || '\u2014')}</small>`).join('');
    const at = (v, c, u) => v == null ? '\u2014' : u === '%' ? `${esc(+v)} %` : rmRate(v, c), unit = c => c.unit && c.unit !== '%' ? `<small>/ ${esc(calc ? calc.unitWord(c.unit) : c.unit)}</small>` : '';
    const pct = c => c.unit === '%' && c.old != null && c.new != null && c.dir !== 'same' ? `<span class="qd ${c.dir}">${c.dir === 'up' ? '\u25b2 +' : '\u25bc \u2212'}${Math.abs(Math.round((c.new - c.old) * 100) / 100)} points</span>` : D.cell(c, 'MYR');
    const tot = t => { const d = t.was != null && t.now != null ? Math.round((t.now - t.was) * 100) / 100 : null; return d == null ? '' : D.cell({ dir: Math.abs(d) < .005 ? 'same' : d > 0 ? 'up' : 'down', diff: d, pct: t.was ? Math.round(d / t.was * 1000) / 10 : 0, old: t.was, new: t.now }, 'MYR'); };
    return `<div class="qr-peekc"><h4>What is different</h4>${still_ ? `<p class="qr-peeksame">${all.length === 1 ? 'The price is the same.' : `All ${all.length} prices are the same.`}</p>` : D.chips({ ...sum, avg: null })}
      <table class="qr-swapt qr-peekt"><thead><tr><th>Fee</th><th class="num">${esc(x.recordNo)}</th><th class="num">${esc(w.name)}</th><th class="num">Change</th></tr></thead>
      <tbody>${all.map(c => `<tr class="qd-${c.dir}"><td>${esc(c.type)}${c.oldType && norm(c.oldType) !== norm(c.type) ? `<small>was \u201c${esc(c.oldType)}\u201d</small>` : ''}${more(c)}</td><td class="num">${at(c.old, c.oldCur, c.unit)}${c.old != null ? unit(c) : ''}</td><td class="num">${at(c.new, c.newCur, c.unit)}${c.old == null ? unit(c) : ''}</td><td class="num">${pct(c)}</td></tr>`).join('')}</tbody>
      ${T.length ? `<tfoot>${T.map(t => `<tr><td>Total${T.length > 1 || t.k && isBox(t.k) ? `<small>${esc([loadName(t.k, true), forWords(t.as || cargo || {}, t.k)].filter(Boolean).join(', '))}</small>` : ''}</td><td class="num">${t.was == null ? 'not quoted' : rm(t.was)}</td><td class="num">${t.now == null ? 'no price' : rm(t.now)}</td><td class="num">${tot(t)}</td></tr>`).join('')}</tfoot>` : ''}</table>
      ${F.length ? `<h4>Also different</h4><table class="qr-swapt qr-peekt three"><tbody>${F.slice(0, 20).map(([t, a, b]) => `<tr><td>${esc(t)}</td><td class="num">${esc(a || '\u2014')}</td><td class="num"><b>${esc(b || '\u2014')}</b></td></tr>`).join('')}</tbody></table>` : ''}</div>`;
  }
  /** a lorry quotation: the prices of the same trip come from BMQuoteSwap, the others stay as they are */
  function peekSwap(x, g, out, when) {
    const D = window.BMQuoteDiff, by = new Map(g.rows.map(r => [r.at, r])), cell = r => { if (!r || r.now == null || !(r.old > 0) || r.cur !== r.nowCur) return ''; const d = Math.round((r.now - r.old) * 100) / 100; return D ? D.cell({ dir: d > 0 ? 'up' : d < 0 ? 'down' : 'same', diff: d, pct: Math.round(d / r.old * 1000) / 10, old: r.old, new: r.now, oldCur: r.cur, newCur: r.nowCur }, 'MYR') : ''; };
    return `<div class="qr-peekc"><h4>What is different</h4><table class="qr-swapt qr-peekt"><thead><tr><th>Fee</th><th class="num">${esc(x.recordNo)}</th><th class="num">New one</th><th class="num">Change</th></tr></thead><tbody>${(x.lines || []).map((l, i) => { const r = by.get(i);
      return `<tr class="${out.has(i) ? 'out' : ''}"><td>${esc(l.type)}${when(l) ? `<small>${when(l)}</small>` : ''}<small>${out.has(i) ? 'replaced by the new one' : 'stays'}</small></td><td class="num">${Number(l.rate) > 0 ? rmRate(l.rate, l.currency) : '\u2014'}</td><td class="num">${r && r.now != null ? rmRate(r.now, r.nowCur) : '\u2014'}</td><td class="num">${cell(r) || (r && r.now != null ? '' : '<span class="qd same">not in the new one</span>')}</td></tr>`; }).join('')}</tbody></table></div>`;
  }
  function peek(id) {
    const x = S.list.find(q => q.id === id) || (S.gone || []).find(q => q.id === id); if (!x) return; document.getElementById('qrPeek')?.remove();
    const g = S.form ? swapOf(S.form).find(q => q.x.id === id) : null, out = new Set(g ? SW().on(g, S.form.swap).map(r => r.at) : []), F = (x.files || [])[0], url = F ? docUrl(x, F) : '', pic = F && /\.(?:png|jpe?g|webp|gif)$/i.test(F.name || F.ext || ''), when = l => ({ if: 'only if needed', incl: 'included', cost: 'at cost', tba: 'to be advised' }[l.cond] || (l.cond ? 'only if needed' : ''));
    const row = (l, i) => `<tr class="${out.has(i) ? 'out' : ''}"><td>${esc(l.type)}${when(l) ? `<small>${when(l)}</small>` : ''}</td><td class="num">${Number(l.rate) > 0 ? out.has(i) ? `<s>${rmRate(l.rate, l.currency)}</s>` : rmRate(l.rate, l.currency) : '\u2014'}</td><td>${out.has(i) ? 'replaced by the new one' : g ? 'stays' : ''}</td></tr>`;
    const facts = [pjName(x.project), x.quoteRef, x.quoteDate ? day(x.quoteDate) : '', x.validUntil ? 'valid until ' + day(x.validUntil) : ''].filter(Boolean), was = (x.replacedLines || []).filter(l => l && l.type);
    const cmp = peekDiff(x, peekWith(x)) || (g ? peekSwap(x, g, out, when) : '');
    const m = document.createElement('div'); m.className = 'qr-modal qr-app'; m.id = 'qrPeek'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrPeekT');
    m.innerHTML = `<div class="qr-mbox${F ? ' doc' : ''}${cmp ? ' cmp' : ''}"><div class="qr-peekh"><div><h3 id="qrPeekT">${esc(x.recordNo)}, ${esc(short(x.supplier))}</h3><p><b>${esc(x.origin)} \u2192 ${esc(x.destination)}</b></p><p>${facts.map(esc).join(', ')}</p></div><button type="button" class="qr-btn" data-peek="close">Close</button></div>
      <div class="qr-peekg"><div>${cmp || `<table class="qr-swapt"><thead><tr><th>Fee</th><th class="num">Price</th><th></th></tr></thead><tbody>${(x.lines || []).map(row).join('')}</tbody></table>`}${was.length ? `<p class="qr-peekw">Replaced before: ${was.map(l => `${esc(l.type)} ${rmRate(l.rate, l.currency)}`).join(', ')}</p>` : ''}${Number(x.sstPercent) > 0 ? `<p class="qr-peekw">SST ${esc(x.sstPercent)}% on the prices marked in the paper.</p>` : ''}</div>
      ${F ? `<div class="qr-peekd">${pic ? `<a href="${esc(url)}" target="_blank" rel="noopener"><img src="${esc(url)}" alt="The paper of ${esc(x.recordNo)}"></a>` : `<iframe src="${esc(url)}#navpanes=0&view=FitH" title="The paper of ${esc(x.recordNo)}"></iframe>`}<a class="qr-btn" href="${esc(url)}" target="_blank" rel="noopener">Open the paper</a></div>` : `<p class="qr-peekw">${x.deletedAt ? 'Put it back first, then its paper can be opened.' : 'The paper is not kept with this quotation.'}</p>`}</div></div>`;
    document.body.appendChild(m); const from = document.activeElement, end = () => { m.remove(); document.removeEventListener('keydown', key, true); try { from && from.focus({ preventScroll: true }); } catch (_) { /* gone */ } }, key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); end(); } };
    m.addEventListener('click', e => { if (e.target === m || e.target.closest('[data-peek]')) end(); }); document.addEventListener('keydown', key, true); m.querySelector('[data-peek]').focus();
  }
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-qpeek]'); if (b) { e.preventDefault(); e.stopPropagation(); peek(b.dataset.qpeek); } }, true);
  const saveWord = (f, left) => { const n = swapN(f), r = n ? `replace ${n} price${n === 1 ? '' : 's'}` : ''; return left ? r ? `Save, ${r}, open the next` : 'Save and open the next' : r ? `Save and ${r}` : 'Save quote record'; };
  /** a tick, the supplier or a price was changed: the box and the words of the button follow, the form is not drawn again */
  function saySwap() { const f = S.form, b = f && host.querySelector('#qrSwap'); if (!b || f.reading) return; const h = swapHtml(f); if (b._h !== h) { const a = document.activeElement, id = a && b.contains(a) ? a.id : ''; b._h = h; b.innerHTML = h; if (id) document.getElementById(id)?.focus({ preventScroll: true }); } if (!S.busy) for (const s of host.querySelectorAll('[data-qsave]')) s.textContent = saveWord(f, S.queue ? S.queue.items.length - S.queue.i - 1 : 0); }
  function swapTick(id, at, on) { const f = S.form, g = swapOf(f).find(q => q.x.id === id); if (!g) return; if (!(f.swap instanceof Map)) f.swap = new Map(); const s = new Set(SW().on(g, f.swap).map(r => r.at)); if (on) s.add(at); else s.delete(at); f.swap.set(id, s); saySwap(); }
  /** under the fees of the old quotation: the prices a newer one replaced, with the paper that did it */
  function swappedHtml(x) {
    const L = (x.replacedLines || []).filter(l => l && typeof l === 'object'), by = x.withdrawn && x.replacedByNo ? `<p class="qr-notes">Replaced by ${esc(x.replacedByNo)}${x.withdrawnAt ? ' on ' + day(localDay(x.withdrawnAt)) : ''}.</p>` : ''; if (!L.length) return by;
    return `${by}<details class="qr-hist qr-swapped" open><summary>${L.every(l => l.deleted) ? `${UI.count(L.length, 'fee')} deleted` : L.some(l => l.deleted) ? `${UI.count(L.length, 'fee')} replaced or deleted` : `${UI.count(L.length, 'price')} replaced by a newer quotation`}</summary><table class="qr-swapt"><thead><tr><th>Fee</th><th class="num">Old price</th><th class="num">${L.some(l => l.now) ? 'Now' : ''}</th><th></th></tr></thead><tbody>${L.map((l, i) => `<tr><td>${esc(l.type)}<small>${l.deleted ? 'Deleted' : l.byNo ? 'Replaced by ' + esc(l.byNo) : ''}${l.when ? ', ' + day(localDay(l.when)) : ''}${l.who ? ', ' + esc(l.who) : ''}</small></td><td class="num"><s>${rmRate(l.rate, l.currency)}</s></td><td class="num">${l.now ? rmRate(l.now) : ''}</td><td class="num">${canEdit() ? `<button type="button" class="ql-link" data-qswap="undo" data-i="${i}">Put back</button>` : ''}</td></tr>`).join('')}</tbody></table></details>`;
  }
  async function swapDo(d) {
    const f = S.form;
    if (d.qswap === 'name' && f) { readForm(); f.supplier = d.v; render(); return; }
    if (d.qswap === 'other' && f) { readForm(); f.nameOk = true; saySwap(); return; }
    if (d.qswap === 'undo' && S.cur && !S.busy) { S.busy = 'undo'; const x = S.cur; try { const r = await api(`/api/quote-records/${encodeURIComponent(x.id)}/putback`, { body: { at: +d.i, rev: x.rev || 0 } }); S.busy = ''; await refresh(true); render(); toast(`✓ The fee is back in ${esc(r.record.recordNo)}`, 'good'); } catch (e) { S.busy = ''; await refresh(true); render(); toast(esc(e.message), 'bad'); } }
  }
  function listPage() {
    // 1D30: the older supplier form is gone; its tab "Price Requests" asks a supplier with a link
    const mine = A(), loc = inLoc(), valid = mine.filter(isLive), nSup = new Set(valid.map(x => supKey(x.supplier))).size, nRoute = new Set(valid.map(routeKey)).size, some = S.loaded && !S.error && mine.length;
    const head = `<section class="ql-head"><div><h2>${areaName(loc)}</h2><p>${some ? `<b>${valid.length}</b> quotation${valid.length === 1 ? '' : 's'} valid today from <b>${nSup}</b> ${loc ? 'haulier' : 'supplier'}${nSup === 1 ? '' : 's'} on <b>${nRoute}</b> route${nRoute === 1 ? '' : 's'}.` : loc ? 'The lorry prices of the hauliers inside Malaysia, by project number.' : 'Every supplier’s quotation per route. Start a job takes its suppliers and rates from here.'}</p></div>
      <div class="ql-acts">${some ? xlsBtn('What is listed below, as an Excel file') : ''}${canEdit() ? '<button type="button" class="ql-btn" data-qa="new">New quote record</button>' : ''}${scanBtn()}</div></section>`;
    if (S.error) return head + `<div class="ql-box"><h3>The quote records could not be read</h3><p class="ql-mute">${esc(S.error)}</p><p><button type="button" class="ql-btn" data-qa="reload">Try again</button></p></div>`;
    if (!S.loaded) return head + '<div class="ql-box ql-mute">Loading the quote records…</div>';
    if (!S.list.length) return head + onboardHtml();
    const over = `<div class="ql-note"><span>${loc ? 'Quotations for export, import and shipments by sea or air are in' : 'The lorry quotations inside Malaysia are in'}</span><button type="button" class="ql-link" data-qarea="${loc ? 'rec' : 'loc'}">${areaName(!loc)}</button></div>`;
    if (!mine.length) return head + `<section class="ql-list"><div class="ql-none"><span>${loc ? 'No lorry quotation yet. Scan one: every lorry on it comes here with its own price.' : 'No quotation here yet.'}</span></div></section>` + over;
    const byR = S.view === 'routes' || S.filter === 'Gone';   // 1D41: the list goes by project; by route it is for "Routes with none valid"
    const pre = chosen(S.filter), search = SSQ;
    const list = pre, kinds = [...new Set(mine.flatMap(loads1))].sort((a, b) => loadAt(a) - loadAt(b));
    const nP = projectRows(list).length, nS = new Set(list.map(x => supKey(x.supplier))).size, count = f => mine.filter(x => matches(x, f)).length, none = [...routeMap(mine).values()].filter(r => !r.valid).length;
    const states = [['Valid', 'Valid', 'ok'], ...(S.filter === 'Week' ? [['Week', 'Ending in 7 days', 'soon', 'From your To do list: the supplier has no newer quotation for the route']] : []), ['Soon', `Ending in ${SOON} days`, 'soon'], ['Ask', 'Ask for new rates', 'soon', `They end within ${SOON} days or ended in the last ${ASK_BACK}, and the supplier has no newer quotation for the route`], ['Future', 'Starting later', 'later'], ['Expired', 'Expired', 'end'], ['Twice', 'Saved twice', 'soon', 'The same quotation is in the list two times'], ['Withdrawn', 'Withdrawn', ''], ['', 'All', '', 'Every quotation, also expired and withdrawn ones']]
      .map(([k, w, tone, t]) => [k, w, count(k), tone, t]).filter(([k, , n]) => n || ['Valid', 'Soon', 'Expired', ''].includes(k) || k === S.filter);   // 1D65 (asked): valid, ending and expired are always there to choose
    if (none && (S.view === 'projects' || byR)) states.splice(-1, 0, ['Gone', 'None valid', none, 'end', 'Every quotation of these routes has ended']);
    const narrowed = S.q.trim() || S.kind;
    const tools = `<div class="ql-bar">${UI.views([['projects', 'Projects', nP], ['suppliers', loc ? 'Hauliers' : 'Suppliers', nS], ['all', 'All quotations', list.length]], S.view, 'data-qview')}</div>
      <section class="ql-tools${S.moreF ? ' open' : ''}" role="search"><div class="ql-fields"><label class="ql-f grow"><span>Search</span><input type="search" data-qq value="${esc(S.q)}" placeholder="${loc ? 'Haulier, place and lorry: Kulim 10T' : 'Supplier, place, quotation no., fee …'}" aria-label="Search quote records" autocomplete="off"></label>
        <button type="button" class="ql-btn ql-more" data-qa="moref" aria-expanded="${!!S.moreF}">${S.moreF ? 'Fewer filters' : `More filters${S.kind ? ' (1 on)' : ''}`}</button>
        <label class="ql-f wide"><span>Project or route</span><input data-qpick placeholder="Type a project number or a place" aria-label="Open a project or a route" autocomplete="off"></label>
        ${UI.field('Status', 'data-qfs', states.map(([k, w, n]) => [k, `${w} (${n})`]), S.filter, 'st')}
        ${kinds.length > 1 ? UI.field(loc ? 'Lorry' : 'Cargo', 'data-qkind', [['', loc ? 'All lorries' : 'All cargo'], ...(kinds.filter(isBox).length > 1 ? [[ANYBOX, 'Any container']] : []), ...['LORRY', 'BARGE'].filter(f => kinds.filter(k => famOf(k) === f).length > 1).map(f => [ANY + f, `Any ${f.toLowerCase()}`]), ...kinds.map(k => [k, loadName(k, true)])], S.kind) : ''}${S.view === 'suppliers' || byR && S.view !== 'all' ? manyField(kinds) : ''}${UI.field('Order', 'data-qsort', ORDERS[S.view], orderOf(S.view))}</div>
        ${window.BMSmartSearch && search.P ? `<div class="ql-chips">${window.BMSmartSearch.chips(search.P, search.back)}</div>` : ''}${foundHtml(list)}</section>`;
    const twin = S.filter === 'Week' ? (loc ? partRec : partLoc)(S.list).filter(x => matches(x, 'Week')).length : 0, too = twin ? `<div class="ql-note"><span>${UI.count(twin, 'quotation')} more ending in 7 days in ${areaName(!loc)}.</span><button type="button" class="ql-link" data-qarea="${loc ? 'rec' : 'loc'}" data-f="Week">Show ${twin === 1 ? 'it' : 'them'}</button></div>` : '';
    const hint = S.filter === 'Ask' && S.view !== 'suppliers' && list.length ? '<div class="ql-note"><span>One message can ask a supplier for all its routes.</span><button type="button" class="ql-link" data-qview="suppliers">Show them by supplier</button></div>' : '';
    // 1D39: what is looked for is there, only not among the ones chosen (a number of last year's quotation said "No quotation matches")
    const other = !list.length && narrowed && S.filter ? shown('') : [], few = k => other.filter(x => stKey(x) === k).length;
    const said = [[few('expired'), 'expired'], [few('withdrawn'), 'withdrawn'], [few('future'), 'starting later'], [few('valid') + few('soon'), 'valid']].filter(([n]) => n).map(([n, w]) => `${n} ${w}`).join(', ');
    // 1D52: a lorry quotation looked for in Quote Data (or the other way round) is one click away
    const there = !list.length && !other.length && S.q.trim() ? (() => { const keep = SSQ, n = matchQ((loc ? partRec : partLoc)(S.list)).length; SSQ = keep; return n; })() : 0;
    const body = there ? `<section class="ql-list"><div class="ql-none"><span>Nothing in ${areaName(loc)}, but <b>${UI.count(there, 'quotation')}</b> found in ${areaName(!loc)}.</span><button type="button" class="ql-btn sm ql-main" data-qarea="${loc ? 'rec' : 'loc'}" data-f="" data-keep="1">Show ${there === 1 ? 'it' : 'them'}</button></div></section>`
      : other.length ? `<section class="ql-list"><div class="ql-none"><span>Not among these, but found: <b>${said}</b>.</span><button type="button" class="ql-btn sm ql-main" data-qa="showother">Show ${other.length === 1 ? 'it' : 'them'}</button></div></section>`
      : !list.length ? `<section class="ql-list"><div class="ql-none"><span>${S.filter === 'Soon' && !narrowed ? `Nothing ends in the next ${SOON} days.` : S.filter === 'Ask' && !narrowed ? 'Nobody needs to be asked for new rates.' : S.filter === 'Valid' && !narrowed ? 'No quotation is valid today.' : 'No quotation matches.'}</span>${S.filter || narrowed ? '<button type="button" class="ql-btn sm" data-qa="showall">Show all quotations</button>' : ''}</div></section>`
      : S.view === 'suppliers' ? suppliersHtml(list) : S.view === 'all' ? allHtml(list) : byR ? routesHtml(list) : projectsHtml(list);
    return head + tools + hint + too + body + (S.lorryN && loc ? `<div class="ql-note ql-oldlorry"><span>${UI.count(S.lorryN, 'lorry price list')} from the old Lorry Quotes tab. Jobs still use ${S.lorryN === 1 ? 'it' : 'them'}.</span><button type="button" class="ql-link" data-qa="lorrylists">Open</button></div>` : '');
  }
  /** 1D24 · how many: the containers or trips the prices of the list are for; the volume when only LCL (or air) is looked at */
  function manyField(kinds) {
    const by = S.kind ? !isBox(S.kind) && S.kind !== ANYBOX && !isVehicle(S.kind.replace(ANY, '')) : !kinds.some(k => isBox(k) || isVehicle(k)), v = by ? S.many.cbm : S.many.n || 1;
    return `<label class="ql-f qty" title="${by ? 'The volume the prices are for. Empty: the volume they were quoted for' : 'How many containers or trips the prices are for'}"><span>${by ? 'Volume (CBM)' : 'Quantity'}</span><input data-qmany="${by ? 'cbm' : 'n'}" value="${esc(v || '')}" inputmode="${by ? 'decimal' : 'numeric'}" placeholder="${by ? 'as quoted' : '1'}" autocomplete="off" aria-label="${by ? 'Volume in CBM' : 'How many containers or trips'}"></label>`;
  }
  /** the same on the page of a route, for the load shown */
  function manyBar(g, cargo) {
    const box = isBox(g.load), one = (k, w, t, v, ph, step) => `<label><input data-qmany="${k}" value="${esc(v || '')}" inputmode="${step ? 'numeric' : 'decimal'}" placeholder="${esc(ph)}" autocomplete="off" aria-label="${esc(t)}"> ${w}</label>`;
    if (box || isVehicle(g.load)) { const k = manyN(g), w = box ? (k === 1 ? 'container' : 'containers') : k === 1 ? 'trip' : 'trips';
      return `<div class="ql-many" role="group" aria-label="Quantity"><span>Quantity</span><button type="button" class="ql-btn sm" data-qstep="-1" aria-label="One less"${k < 2 ? ' disabled' : ''}>−</button>${one('n', w, box ? 'How many containers' : 'How many trips', k, String(papersN(g.rows, g.load) || 1), 1)}<button type="button" class="ql-btn sm" data-qstep="1" aria-label="One more">+</button></div>`; }
    const u = new Set(g.rows.flatMap(y => (y.lines || []).map(l => C().unitOf(l)))), F = [['cbm', 'CBM', 'Volume in CBM', u.has('CBM') || u.has('W/M')], ['kg', 'kg', 'Weight in kg', u.has('KG') || u.has('TON') || u.has('W/M')]].filter(f => f[3]); if (!F.length) return '';
    return `<div class="ql-many" role="group" aria-label="Quantity"><span>Quantity</span>${F.map(([k, w, t]) => one(k, w, t, S.many.cbm || S.many.kg ? S.many[k] : cargo[k], '–')).join('')}${S.many.cbm || S.many.kg ? '<button type="button" class="ql-link" data-qstep="0">As quoted</button>' : ''}</div>`;
  }
  /** the suppliers whose name is what was searched for: straight to their page */
  function foundHtml(list) {
    const q = norm(S.q); if (S.view === 'suppliers' || q.length < 3) return '';
    const L = [...supplierMap(list).values()].filter(s => s.key.includes(q) || norm(s.name).includes(q)).sort((a, b) => a.name.localeCompare(b.name)).slice(0, 6);
    return L.length ? `<div class="ql-found"><span>${L.length === 1 ? 'Supplier' : 'Suppliers'}</span>${L.map(s => `<button type="button" class="ql-btn sm" data-qsup="${esc(s.key)}">${esc(short(s.name))}</button>`).join('')}</div>` : '';
  }
  /** the Route field: a few letters of a place, then the page of the route */
  function wirePick() {
    const i = host.querySelector('[data-qpick]'); if (!i || !UI.pick) return;
    const P = S.page === 'route' ? [] : [...projectMap(A()).values()].filter(p => p.key !== '-').map(p => ({ v: p.name, id: 'p:' + p.key, k: [p.name, p.key], sub: UI.count(p.rows.length, 'quotation') }));
    UI.pick(i, [...P, ...[...routeMap(A()).values()].filter(r => r.key !== S.route || S.page !== 'route').sort((a, b) => b.rows.length - a.rows.length).map(r => ({ v: `${r.origin} → ${r.destination}`, id: r.key, k: [`${r.origin} ${r.destination} ${r.place}`, farEnd(r)], sub: `${UI.count(r.rows.filter(isLive).length, 'valid quotation')}` }))], x => String(x.id).startsWith('p:') ? openProj(x.id.slice(2)) : openRoute(x.id, ''));
  }

  /** 1D27 · what "Start a job" takes along: the load looked at, how many, and the quotations compared there (or the one that is open), so
   *  nobody has to choose the 40HC and tick the suppliers a second time */
  function jobWant(x) {
    const X = !S.cur && S.page === 'route' && S._cx, load = X ? X.grp.load : loadOn(recOf1(x)), usable = c => isLive(c.y) && c.total != null;
    if (!X) return { load, ids: isLive(x) ? [x.id] : [] };
    const seen = new Set(), ids = (X.D ? X.D.cols : []).filter(c => usable(c) && !seen.has(cxSup(c.y)) && seen.add(cxSup(c.y))).map(c => recOf1(c.y).id).slice(0, 6);
    return { load, ids, n: isBox(load) ? manyN(X.grp) : 0, trips: isVehicle(load) && manyN(X.grp) > 1 ? manyN(X.grp) : 0, cbm: isBox(load) || isVehicle(load) ? 0 : S.many.cbm || 0, kg: isBox(load) || isVehicle(load) ? 0 : S.many.kg || 0 };
  }
  const nth = n => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
  /* ── a route on its own page: what it is quoted for (one load at a time), the suppliers from the lowest, then the details one after
     another: the fees side by side, the price history, the validity (1C87) ── */
  /** a load as a tile: its name, the lowest price of today, how many suppliers quote it */
  function loadTile(g) {
    const f = figures(g), c = f.low || f.next && priced(g).by.get(f.next.id) || f.gone && priced(g).by.get(f.gone.id), k = c && stKey(c.y);
    return { key: g.key, name: groupName(g).replace(/ container$/, ''), v: c && c.total != null ? 'RM ' + whole(c.total) : '', off: !f.low, sub: f.sups ? UI.count(f.sups, 'supplier') : k === 'future' ? `from ${dshort(c.y.validFrom)}` : k === 'expired' ? `ended ${dshort(c.y.validUntil)}` : 'none valid today', warn: f.soon ? `${f.soon} end${f.soon === 1 ? 's' : ''} soon` : '' };
  }
  const endedWords = L => `Show ${L.length} that ended${L.some(x => x.state === 'Withdrawn') ? ' or were withdrawn' : ''}`;
  const endedBtn = L => `<button type="button" class="ql-btn sm" data-qa="ended" aria-pressed="${!!S.ended}">${S.ended ? 'Leave out the ones that ended' : endedWords(L)}</button>`;
  function routePage(r) {
    const X = routeContext(r, S.ended), { GG, grp: g } = X, live = r.rows.filter(isLive), nSup = new Set(live.map(x => supKey(x.supplier))).size; S._cx = X;
    const head = UI.heading(r.way, r.place), x0 = g.rows.find(isLive) || live[0] || r.rows[0];
    return `<div class="ql-top">${UI.crumbs('data-qa="back1"', [[areaName(inLoc()), 'data-qa="tolist"'], ...(r.proj ? [[esc(r.proj.name), `data-qproj="${esc(r.proj.key)}"`]] : []), [`${esc(r.origin)} → ${esc(r.destination)}`]])}<label class="ql-f ql-other"><input data-qpick placeholder="Another route: type a place" aria-label="Open another route" autocomplete="off"></label></div>
      <section class="ql-head"><div><h2>${UI.route(r.origin, r.destination, r.end)}</h2><p>${r.way ? esc(head) + '. ' : ''}<b>${nSup}</b> supplier${nSup === 1 ? '' : 's'} valid today, <b>${r.rows.length}</b> quotation${r.rows.length === 1 ? '' : 's'} kept.</p></div>
        <div class="ql-acts">${canJob() ? `<button type="button" class="ql-btn" data-qjob="${esc(x0.id)}" title="Jobs › Start a job, with this route filled in and its quotations to pick from">Start a job</button>` : ''}${xlsBtn('What is compared here and the quotations of this route, as an Excel file')}${canEdit() && window.BMLorryView && BMLorryView.asked ? `<button type="button" class="ql-btn" data-qa="askroute" data-rec="${esc(x0.id)}" title="Send suppliers a link where they type their price for this route">Ask for a price</button>` : ''}${canEdit() ? '<button type="button" class="ql-btn" data-qa="new" title="A quotation for this route, typed in">New quote record</button>' : ''}${scanBtn()}</div></section>
      ${GG.length > 1 ? UI.tiles(GG.map(loadTile), g.key, 'data-qcxgrp', 'What it is quoted for') : ''}
      ${rankHtml(X)}${moreHtml(X)}`;
  }
  /** the columns of the ranking: the main kind of fee of this load on its own, the others together */
  function rankKinds(cols) { const has = k => cols.some(c => c.by[k] > 0), main = ['freight', 'haul', 'port', 'docs', 'other'].find(has) || 'freight', rest = cols.some(c => Object.keys(c.by).some(k => k !== main && c.by[k])); return { main, name: main === 'freight' ? 'Freight' : (C().BUCKETS.find(b => b[0] === main) || ['', 'Fees'])[1], rest }; }
  /** the suppliers of the load shown, the lowest first; the tick leaves a supplier out of what is compared */
  function rankHtml(X) {
    const { grp, hide, past } = X, D = X.D, all = X.all, gone = past.filter(x => !(isLive(x) || isFuture(x))), sups = new Set(grp.rows.map(cxSup)), tick = sups.size > 1, K = rankKinds(all), w = forWords(D ? D.cargo : X.cargo, grp.load), low = D && D.low;
    const others = y => loads1(recOf1(y)).filter(k => k !== grp.load && k !== own1(y, grp.load) && !sizeless(k)), bare = y => !sizeless(grp.load) && sizeless(loads1(recOf1(y))[0]), bk = k => (C().BUCKETS.find(b => b[0] === k) || ['', k])[1];
    const row = c => { const y = c.y, k = stKey(y), out = hide.has(cxSup(y)), n = short(y.supplier), f = c.by[K.main] || 0, fees = c.e ? c.e.fees : 0, rest = Math.round((fees - f) * 100) / 100, isLow = low != null && !out && isLive(y) && c.total != null && Math.abs(c.total - low) < .005, more = low != null && !out && isLive(y) && c.total != null && !isLow ? Math.max(0, c.total - low) : 0;
      const also = others(y), note = [c.miss.length ? `<span class="t-soon">no price for ${esc(missWords(c))}</span>` : '', c.cond ? `${c.cond} more only if incurred` : ''].filter(Boolean).join(', '), kinds = Object.entries(c.by).filter(([q, v]) => q !== K.main && v).map(([q, v]) => `${bk(q)} ${rm(v)}`).join(', ');
      const main = f ? rm(f) : inclCell(y, K.main) ? '<span class="qr-incl">Included</span>' : '<span class="ql-off">—</span>';
      return `<div class="ql-tr${isLive(y) && !out ? '' : ' ql-off'}${isLow ? ' low' : ''}${S.last === y.id ? ' was' : ''}" data-go data-qopen="${esc(y.id)}">${tick ? `<span class="k"><button type="button" class="ql-tick" role="checkbox" data-qcxsup="${esc(cxSup(y))}" aria-checked="${!out}" aria-label="Compare ${esc(n)}" title="${out ? `Put ${esc(n)} back` : `Leave ${esc(n)} out of what is compared`}"></button></span>` : ''}
        <span class="s"><button type="button" class="ql-name" data-qopen="${esc(y.id)}" title="Open the quotation">${esc(n)}</button><small class="b">${esc([y.recordNo, y.quoteRef, X.route.proj ? '' : y.project].filter(Boolean).join(', '))}</small>${ownRoute(y, X.route) ? `<small class="b" title="From and To as this supplier writes them">${esc(ownRoute(y, X.route))}</small>` : ''}${docLink(y) ? `<small class="b">${docLink(y)}</small>` : ''}${also.length ? `<small class="b">also for ${esc(loadWords(also))}</small>` : bare(y) ? '<small class="b">no size written</small>' : ''}</span>
        <span class="ql-n f" data-l="${esc(K.name)}">${main}</span>${K.rest ? `<span class="ql-n o" data-f="${esc(`${K.name} ${f ? rm(f) : inclCell(y, K.main) ? 'included' : '—'}`)}"${kinds ? ` title="${esc(kinds)}"` : ''}>${rest > 0 ? `<span class="nb">${rm(rest)}</span>` : '<span class="ql-off">—</span>'}${note ? `<small class="b">${note}</small>` : ''}</span>` : ''}
        <span class="ql-n t"><b>${c.total != null ? rm(c.total) : '<span class="ql-off">no total</span>'}</b>${fxShort(c.fx)}${(p => p ? `<small class="b t-soon" title="The supplier’s own total. It is not what its prices come to">their paper: <span class="nb">${rm(p)}</span></small>` : '')((total1(recOf1(y)) || {}).paper)}${out ? '<small class="b">left out</small>' : isLow ? `<small class="b t-ok">lowest</small>` : more ? `<small class="b">+${rm(more)}, ${Math.round(more / low * 100) || '&lt;1'}%</small>` : ''}${!K.rest && note ? `<small class="b">${note}</small>` : ''}</span>
        <span class="v">${whenBox(y)}${canEdit() && askable(recOf1(y)) && window.BMQuoteData ? `<small class="b"><button type="button" class="ql-link" data-qask="${esc(y.id)}" title="A message to ${esc(n)}, ready to send">Ask for new rates</button></small>` : ''}</span>${GO}</div>`; };
    const sst = all.some(c => c.e && c.e.sst > 0), say = noteLines(X);
    return `<section class="ql-list ql-rank${tick ? '' : ' one'}${K.rest ? '' : ' flat'}" aria-label="${esc(groupName(grp))}, supplier by supplier"><div class="ql-cap"><span><b>${esc(groupName(grp))}</b>${w ? `, for ${esc(w)}` : ''}${sst ? '. Totals with SST' : ''}.${tick ? '<span class="ql-wideonly"> Untick a supplier to leave it out.</span>' : ''}</span>${manyBar(grp, D ? D.cargo : X.cargo)}${hide.size ? `<button type="button" class="ql-link" data-qcxsupall>Put ${hide.size === 1 ? 'it' : `all ${hide.size}`} back</button>` : ''}${gone.length && gone.length < past.length ? endedBtn(gone) : ''}</div>
      <div class="ql-lh">${tick ? '<span></span>' : ''}<span>Supplier</span><span class="ql-n f">${esc(K.name)}</span>${K.rest ? '<span class="ql-n o">Other fees</span>' : ''}<span class="ql-n">Total</span><span>Validity</span><span></span></div>
      ${all.map(row).join('')}${say.length ? `<div class="ql-foot">${say.map(([h, t]) => `<span><b>${esc(h)}</b> ${t}</span>`).join('')}</div>` : ''}</section>`;
  }
  /** what the ranking does not show: the kind of fee that differs most, a price that was lower before */
  function noteLines(X) {
    const D = X.D, out = []; if (!D) return out; const every = D.cols, live = c => isLive(c.y); let gap = null;
    for (const { id: k, label: l, split, size } of D.krows) { if (split && !size) continue; const val = c => (c.at || {})[k], v = every.filter(c => live(c) && val(c)).sort((a, b) => val(a) - val(b)); if (v.length < 2) continue; const d = val(v[v.length - 1]) - val(v[0]); if (d > .005 && (!gap || d > gap.d)) gap = { d, l, a: v[0], b: v[v.length - 1], val }; }
    if (gap) out.push(['Biggest difference:', `${esc(gap.l)}, ${rm(gap.val(gap.a))} from ${esc(short(gap.a.y.supplier))} and ${rm(gap.val(gap.b))} from ${esc(short(gap.b.y.supplier))}.`]);
    // 1C87: a price that has ended but was lower than the lowest valid one — worth asking that supplier again
    const vt = every.filter(c => live(c) && c.total != null).sort((a, b) => a.total - b.total), low = vt.length ? vt[0].total : null, was = [...every, ...X.ended].filter(c => !live(c) && stKey(c.y) !== 'future' && c.total != null && (low == null || c.total < low - .005)).sort((a, b) => a.total - b.total)[0];
    if (was) { const miss = missOf(was, every.filter(c => c.total != null && !/expired|withdrawn/.test(stKey(c.y)))), end = stKey(was.y) === 'withdrawn' ? 'withdrawn' : was.y.validUntil ? 'ended ' + day(was.y.validUntil) : 'ended';
      out.push(['Lower before:', `<button type="button" class="ql-link" data-qopen="${esc(was.y.id)}">${rm(was.total)}</button> from ${esc(short(was.y.supplier))}, ${end}${low == null ? '' : miss.length ? `, but with no price for ${esc(missWords({ miss }))}` : `, ${rm(low - was.total)} less than now`}.`]); }
    return out;
  }
  /** the details of the load shown, one at a time: the choice is remembered */
  const CXV = [['fees', 'Fees'], ['history', 'Price history'], ['valid', 'Validity']];
  function moreHtml(X) {
    const D = X.D; if (!D || X.past.length < 2 && !(X.past[0].history || []).length) return X.past.length < 2 ? '<p class="ql-mute ql-say">One quotation for this so far. When another supplier quotes it, the two are compared here.</p>' : '';
    const on = CXV.some(([k]) => k === S.cxView) ? S.cxView : 'fees', B = boardOf(X);
    return `<div class="ql-h"><h3>${{ fees: 'The fees side by side', history: 'Price history', valid: 'Validity' }[on]}</h3>${UI.seg(CXV, on, 'data-qcxview', 'What is shown')}</div>
      <section class="qr-cx" aria-label="${CXV.find(([k]) => k === on)[1]}">${B.pager}${on === 'fees' ? feesHtmlOf(B) : on === 'history' ? B.chart() : validHtmlOf(B)}</section>`;
  }

  /* ── a supplier on its own page: what it asks on each route for each load and where that stands, the quotations it is from, one
     message for all the new rates needed ── */
  function supplierPage(s) {
    const f = supplierFigures(s), now = s.rows.filter(x => isLive(x) || isFuture(x)), gone = s.rows.filter(x => !now.includes(x)), all = S.ended || !now.length, contacts = [...new Set(s.rows.map(x => String(x.contact || '').trim()).filter(Boolean))].slice(0, 3);
    const rows = all ? s.rows : now, ids = new Set(rows.map(x => x.id)), by = new Map(); for (const x of rows) { const r = routeOf(x); if (!by.has(r)) by.set(r, []); by.get(r).push(x); }
    const best = L => Math.min(...L.map(rankOf)), R = [...by].map(([r, L]) => ({ r, Q: L.sort((a, b) => rankOf(a) - rankOf(b) || String(b.validUntil || '9').localeCompare(String(a.validUntil || '9'))), L: comparisons(r).filter(g => g.rows.some(y => ids.has(y.id))) })).sort((a, b) => (best(a.Q) > 2) - (best(b.Q) > 2) || byPlace(a.r, b.r));
    const P = UI.pageOf(R, S.at, PER.routes); S.at = P.at;
    const paper = x => { const k = stKey(x), w = k === 'valid' || k === 'soon' ? untilWords(x) : k === 'future' ? `from ${dshort(x.validFrom)}` : k === 'expired' ? `ended ${dshort(x.validUntil)}` : 'withdrawn'; return `<small class="b"><button type="button" class="ql-link" data-qopen="${esc(x.id)}" title="Open the quotation">${esc(x.recordNo)}</button>, ${x.quoteRef ? `${esc(x.quoteRef)}, ` : ''}<span class="nb${k === 'soon' ? ' t-soon' : k === 'expired' ? ' t-end' : k === 'future' ? ' t-later' : ''}">${w}</span></small>`; };
    return `<div class="ql-top">${UI.crumbs('data-qa="back1"', [[areaName(inLoc()), 'data-qa="tolist"'], [esc(short(s.name))]])}</div>
      <section class="ql-head"><div><h2>${esc(s.name)}</h2><p>${f.live.length ? `<b>${f.live.length}</b> quotation${f.live.length === 1 ? '' : 's'} valid today on <b>${f.routes}</b> route${f.routes === 1 ? '' : 's'}${f.lines ? `, the lowest for <b>${f.low}</b> of ${f.lines} compared` : ''}.` : 'No quotation is valid today.'}${contacts.length ? ` ${esc(contacts.join(', '))}` : ''}</p></div>
        <div class="ql-acts">${canEdit() ? '<button type="button" class="ql-btn" data-qa="newsup" title="A quotation of this supplier, typed in">New quote record</button>' : ''}${xlsBtn('The quotations of this supplier, as an Excel file')}${f.ask.length && canEdit() && window.BMQuoteData ? `<button type="button" class="ql-btn ql-main" data-qaskall="${esc(s.key)}" aria-expanded="${S.askSup === s.key}">Ask for ${f.ask.length === 1 ? 'new rates' : `${f.ask.length} new rates`}</button>` : ''}</div></section>
      ${S.askSup === s.key && f.ask.length ? askAllHtml(s, f.ask) : ''}
      <section class="ql-list" aria-label="Quotations of ${esc(s.name)}"><div class="ql-cap"><span>Its prices${now.length ? '' : ', all ended'}. In RM, with every fee and SST${S.many.n > 1 ? `, for ${S.many.n} containers or trips` : ''}.</span>${gone.length && now.length ? endedBtn(gone) : ''}</div>
      <div class="ql-lh ql-rh"><span>Route</span><div class="ql-l"><span class="c">Cargo</span><span class="ql-n q">Suppliers</span><span class="ql-n p">Its price</span><span class="w">Quotation</span><span class="u">Valid until</span><span></span></div></div>
      ${P.rows.map(({ r, Q, L }) => `<section class="ql-r${Q.some(x => x.id === S.last) ? ' was' : ''}" aria-label="${esc(r.origin)} to ${esc(r.destination)}"><div class="ql-rn"><button type="button" class="ql-name" data-qroute="${esc(r.key)}" data-qg="${esc(L.length === 1 ? L[0].key : '')}" title="Every supplier on this route">${UI.route(r.origin, r.destination, r.end)}</button>${(on => Q.filter(x => !on.has(x.id)))(new Set(L.map(g => cellPick(g, ids)).filter(Boolean).map(c => c.y.id))).map(paper).join('')}</div><div class="ql-ls">${L.map(g => { const c = cellPick(g, ids), at = `data-qroute="${esc(r.key)}" data-qg="${esc(g.key)}"`, w = forLine(g), n = figures(g).sups; if (!c) return '';
        return `<div class="ql-l${isLive(c.y) ? '' : ' ql-off'}" data-go ${at}><span class="c"><button type="button" class="ql-name" ${at}>${esc(loadName(g.load))}</button>${w ? `<small class="b">for ${esc(w)}</small>` : ''}</span><span class="ql-n q">${n || '<span class="ql-off">0</span>'}<span class="ql-q"> supplier${n === 1 ? '' : 's'}</span></span>${lineEnd(g, c, { vs: 1, who: `<button type="button" class="ql-link" data-qopen="${esc(c.y.id)}" title="Open the quotation">${esc(c.y.recordNo)}</button>${c.y.quoteRef ? `<small class="b">${esc(c.y.quoteRef)}</small>` : ''}` })}${GO}</div>`; }).join('')}</div></section>`).join('')}${UI.pager(R.length, P.at, PER.routes, 'data-qpage', 'route')}</section>`;
  }
  /** what should be quoted again, in words: the loads that have no newer quotation */
  const askWhat = x => { const L = linesOf(x).filter(g => askLoad(x, own1(x, g.load) || famOf(g.load))), one = L.length === 1 && forWords(x.cargo, L[0].load); return [loadWords(L.map(g => g.load), true) || forWhat(x), one, x.term].filter(Boolean).join(', '); };
  /** one message for everything a supplier should quote again */
  function askAllHtml(s, L) {
    const t = S.askTx && S.askTx.id === s.key ? S.askTx.text : window.BMQuoteData.askAll(L.slice().sort((a, b) => byPlace(routeOf(a), routeOf(b))).map(x => { const r = routeOf(x);
      return { route: `${r.origin} → ${r.destination}`, what: askWhat(x), ref: x.quoteRef, until: x.validUntil, ended: x.state === 'Expired' }; }));
    return `<section class="qr-ask" aria-label="Ask ${esc(short(s.name))} for new rates"><div class="qr-askh"><b>Ask ${esc(short(s.name))} for new rates</b><button type="button" class="ql-btn sm" data-qa="askclose">Close</button></div>
      <textarea data-qasktx rows="${Math.min(20, t.split('\n').length + 1)}" aria-label="The message">${esc(t)}</textarea>
      <div class="qr-askb"><button type="button" class="ql-btn ql-main" data-qasksend="wa">WhatsApp</button><button type="button" class="ql-btn" data-qasksend="mail">E-mail</button><button type="button" class="ql-btn" data-qasksend="copy">Copy</button><small>Change the words as you like. Nothing is sent from here.</small></div></section>`;
  }

  /* ── from one page to another. The browser's Back button and F5 know them too (UI.pages) ── */
  const NAV = UI.pages ? UI.pages('records', { tab: () => { const v = document.getElementById('requestView'); if (v && v.classList.contains('hide') && window.BMRequestView) window.BMRequestView.records(); }, hold: go => { if (!S.form || S._free) return false; if (!unsaved()) return false; leaveThen(() => { S._free = true; go(); }); return true; }, show: st => { S._free = false; showPage(st); } }) : { now: () => null, open() {}, swap() {}, back(f) { f(); } };
  /** the page shown now, as the browser keeps it */
  const place = () => ({ p: S.page, k: S.page === 'route' ? S.route : S.page === 'sup' ? S.sup : S.page === 'proj' ? S.proj : '', g: S.page === 'route' ? S.cxGroup : '', ...(inLoc() ? { a: 1 } : {}), ...(S.page === 'route' && S.cmp ? { c: 1 } : {}) });
  function put(st) { S.share = null; if (st.p === 'loc') st = { p: 'list', a: 1 }; S.area = st.a ? 'loc' : 'rec'; S.cmp = st.p === 'route' && !!st.c; S.page = /^(route|sup|proj)$/.test(st.p) ? st.p : 'list'; S.route = st.p === 'route' ? st.k : ''; S.cxGroup = st.p === 'route' ? st.g || '' : ''; S.sup = st.p === 'sup' ? st.k : ''; S.proj = st.p === 'proj' ? st.k : ''; }
  /** a page as the browser kept it: the list, a route, a supplier, or a quotation (and the page it was opened from) */
  function showPage(st) {
    const rec = st.p === 'rec' && S.list.find(x => x.id === st.k) || null; S.form = null; S.queue = null; S.stale = null; S.delAsk = null; S.calc = null; if (S.rep) { S.rep = null; repPaint(); }
    put(st.p === 'rec' || st.p === 'form' ? st.up || {} : st); S.cur = rec; S.load = st.l || ''; S.at = st.at || 0; S.ask = null; render();
  }
  const toTop = () => { try { window.scrollTo(0, 0); } catch (_) { /* not on the page */ } };
  function openRoute(k, g) { S.lastLine = k + '|' + (g || ''); S.last = ''; const a = inLoc() ? 1 : 0; NAV.open({ p: 'route', k, g: g || '', a }); S.cur = null; S.ended = false; S.ask = null; put({ p: 'route', k, g, a }); S.cxPage = null; render(); toTop(); }
  function openProj(k, area) {
    const p = projectMap(S.list).get(k), here = (area || (S.cur ? areaOf(S.cur) : S.area)) === 'loc', a = p && !p.rows.some(x => isLocal(x) === here) ? !here : here;      // the list that has it
    S.lastProj = k; S.last = ''; NAV.open({ p: 'proj', k, a: a ? 1 : 0 }); if (a) S.loc = locStart(p); S.cur = null; S.ended = false; S.ask = null; S.at = 0; put({ p: 'proj', k, a }); render(); toTop(); }
  /** what a project of Local Quotes opens with: the state, the lorry and the place looked for in the list */
  function locStart(p) {
    const V = { q: '', size: '', rt: '', st: { Soon: 'soon', Week: 'soon', Ask: 'ask', Future: 'future', Expired: 'ended', Withdrawn: 'ended', '': 'all' }[S.filter] || 'valid' }; if (S.area !== 'loc' || S.cur || !p) return V;
    if (S.kind && !S.kind.startsWith(ANY)) V.size = S.kind; if (!S.q.trim()) return V;
    const W = LQ().rows(p.rows, stKey), P = LQ().read(S.q), got = LQ().find(W, S.q), R = new Set(got.rows.map(w => wayKey(w.r))); if (P.f || P.t || P.n.length || P.kind) V.q = [P.f ? P.f + 'ft' : '', P.t ? P.t + 'T' : '', ...P.n, P.what].filter(Boolean).join(' ');
    if (R.size === 1 && new Set(W.map(w => wayKey(w.r))).size > 1) V.rt = [...R][0]; return V;
  }
  /* 1D45 (asked) · Local Quotes: every lorry price on a line of its own (local_quotes.js). 1D49 (asked): by project number first, as Quote records */
  const LQ = () => window.BMLocalQuotes;
  function openLocal(q) {
    if (q !== undefined || S.area !== 'loc') Object.assign(S, { q: q || '', kind: '', filter: 'Valid', marks: null }); toList('loc'); if (S.filter === 'Valid' && A().length && !A().some(x => x.state === 'Valid')) { S.filter = ''; render(); }
    const no = q && PJ() ? pjName(q.split(/\s+/)[0]) : '', p = no && projectMap(partLoc(S.list)).get(PJ().key(no)); if (p) return openProj(p.key, 'loc');      // "PB0958 40ft": the project itself
    if (window.BMQuoteFind && !window.BM_PLACES_DATA) window.BMQuoteFind.ready().catch(() => 0);
  }
  function localClick(t) {
    const d = t.dataset, V = S.loc;
    if (d.locst !== undefined) { V.st = d.locst; V.size = ''; S.at = 0; render(); return; }
    if (d.locmore !== undefined) { const M = V.more instanceof Set ? V.more : (V.more = new Set()); M.has(d.locmore) ? M.delete(d.locmore) : M.add(d.locmore); render(); const b = [...host.querySelectorAll('[data-locmore]')].find(x => x.dataset.locmore === d.locmore); if (b) b.focus({ preventScroll: true }); return; }
    if (d.locfold !== undefined) { (V.fold instanceof Map ? V.fold : (V.fold = new Map())).set(d.locfold, !!d.on); const y = window.scrollY; render(); window.scrollTo(0, y); [...host.querySelectorAll('[data-locfold]')].find(b => b.dataset.locfold === d.locfold)?.focus({ preventScroll: true }); return; }   // 1D55
    if (d.locclear !== undefined) { V.q = V.size = V.rt = ''; V.st = 'all'; S.at = 0; render(); return; }
    if (d.locrt !== undefined) { V.rt = d.locrt; S.at = 0; render(); [...host.querySelectorAll('[data-locrt]')].find(b => b.dataset.locrt === d.locrt)?.focus({ preventScroll: true }); return; }
    if (d.locroute !== undefined) {   // every haulier of this route
      const p = projectMap(S.list).get(S.proj), L = p ? pjIn(p).rows.filter(isLive).flatMap(tripsOf).filter(x => wayKey(x) === d.locroute) : []; if (!L.length) return; const x = C().fullest ? C().fullest(L) : L[0];
      if (!window.BMQuoteData.startJob({ ...x, direction: 'Domestic', mode: 'Land', want: null, project: p.name })) toast('Your account cannot start a job', 'bad'); return; }
    if (d.locsize !== undefined) {   // the lorry clicked is the one asked for: a size typed before goes
      const P = LQ().read(V.q); if (P.f || P.t || P.n.length || P.kind) V.q = P.words.join(' ').toUpperCase(); V.size = d.locsize; S.at = 0; render(); return; }
    if (d.locjob !== undefined) {
      const w = LQ().rows(S.list, stKey).find(r => r.id === d.locjob); if (!w) return;
      if (!window.BMQuoteData.startJob({ ...w.r, direction: w.x.direction || 'Domestic', mode: 'Land', want: { load: w.load, ids: [w.r.id] }, project: numberFor(w.x) })) toast('Your account cannot start a job', 'bad'); return; }
    if (d.locopen) { const x = S.list.find(r => r.id === d.locopen); if (!x) return; openRec(x); if (d.load && loads1(x).includes(d.load)) { S.load = d.load; const n = NAV.now(); if (n) NAV.swap({ ...n, l: S.load }); render(); } }
  }
  /* 1D42 (asked) · Compare, the tab in the place of Lorry Quotes: one project, every supplier side by side */
  function tabs() { const w = host.closest && host.closest('#requestView'), app = w && w.querySelector('#trApp'); if (!w || app && !app.hidden) return; for (const [k, on] of [['records', !S.cmp && !(S.cur && !S.form ? isLocal(S.cur) : inLoc())], ['local', !S.cmp && (S.cur && !S.form ? isLocal(S.cur) : inLoc())], ['compare', S.cmp]]) { const b = w.querySelector(`[data-rq="${k}"]`); if (b) b.setAttribute('aria-selected', String(on)); } }
  /** what can be compared: the trips of the projects, and the routes of quotations without a number; how many suppliers are valid today */
  const comparable = once(list => {
    const nS = r => new Set(r.rows.filter(isLive).map(x => supKey(x.supplier))).size, last = r => r.rows.reduce((t, x) => String(x.createdAt) > t ? String(x.createdAt) : t, ''), by = (a, b) => last(b.r).localeCompare(last(a.r));
    const T = [...tripMap(list).values()].map(r => ({ r, n: nS(r) })).filter(v => v.n > 1).sort(by), W = [...routeMap(list).values()].filter(r => r.rows.some(x => pjKey(x) === '-')).map(r => ({ r, n: nS(r) })).filter(v => v.n > 1).sort(by);
    return { T, W }; });
  function openCompare(k) { const L = comparable(S.list), one = L.T[0] || L.W[0]; k = k || S.lastCmp || (one ? one.r.key : ''); if (k && !routeOf(k)) k = one ? one.r.key : ''; S.lastCmp = k; const st = { p: 'route', k, g: '', c: 1 }; NAV.open(st); S.cur = null; S.ended = false; S.ask = null; put(st); S.cxPage = null; render(); toTop(); }
  function comparePage() {
    const { T, W } = comparable(S.list), r = S.route && routeOf(S.route), opt = v => `<option value="${esc(v.r.key)}"${v.r.key === S.route ? ' selected' : ''}>${v.r.proj ? esc(v.r.proj.name) + ': ' : ''}${esc(v.r.origin)} → ${esc(v.r.destination)} (${v.n} suppliers)</option>`, known = [...T, ...W].some(v => v.r.key === S.route);
    const pick = T.length + W.length || r ? `<label class="ql-f ql-cmppick"><span>Project no.</span><select data-qcmp aria-label="The project to compare">${r && !known ? opt({ r, n: new Set(r.rows.map(x => supKey(x.supplier))).size }) : ''}${T.length ? `<optgroup label="Projects">${T.map(opt).join('')}</optgroup>` : ''}${W.length ? `<optgroup label="Without a project number">${W.map(opt).join('')}</optgroup>` : ''}</select></label>` : '';
    if (!r) return `<section class="ql-head"><div><h2>Compare</h2><p>Every supplier of one project, side by side.</p></div></section><section class="ql-list"><div class="ql-none"><span>Nothing to compare yet. When two suppliers have a valid quotation for the same project number, they stand side by side here.</span></div></section>`;
    const X = routeContext(r, S.ended), { GG, grp: g } = X, live = r.rows.filter(isLive), x0 = g.rows.find(isLive) || live[0] || r.rows[0], n = new Set(live.map(x => supKey(x.supplier))).size; S._cx = X;
    return `<section class="ql-head"><div><h2>Compare${r.proj ? ' ' + esc(r.proj.name) : ''}</h2><p>${esc(r.origin)} → ${esc(r.destination)}. <b>${n}</b> supplier${n === 1 ? '' : 's'} valid today.</p></div>
        <div class="ql-acts">${xlsBtn('What is compared here, as an Excel file')}${canJob() ? `<button type="button" class="ql-btn ql-main" data-qjob="${esc(x0.id)}" title="A job with the suppliers compared here">Start a job</button>` : ''}</div></section>
      <section class="ql-tools open"><div class="ql-fields">${pick}</div></section>
      ${GG.length > 1 ? UI.tiles(GG.map(loadTile), g.key, 'data-qcxgrp', 'What it is quoted for') : ''}
      ${rankHtml(X)}${moreHtml(X)}`;
  }
  function openSup(k, ask) { S.lastSup = k; S.last = ''; NAV.open({ p: 'sup', k, a: inLoc() ? 1 : 0 }); S.cur = null; S.ended = false; S.at = 0; S.askSup = ask ? k : ''; S.askTx = null; put({ p: 'sup', k, a: inLoc() }); render(); toTop(); if (ask) host.querySelector('[data-qasktx]')?.focus({ preventScroll: true }); }
  function openRec(x, ask) { const up = place(), l = up.p === 'route' ? up.g : ''; NAV.open({ p: 'rec', k: x.id, l, up }); S.cur = x; S.load = l; S.last = x.id; S.form = null; S.delAsk = null; S.calc = null; S.ask = ask ? x.id : null; render(); toTop(); if (ask) host.querySelector('[data-qasktx]')?.focus({ preventScroll: true }); }
  /** one page back: where it was opened from; the list when the browser does not know */
  function back() { NAV.back(() => { if (S.cur) S.cur = null; else put({ a: inLoc() ? 1 : 0 }); S.delAsk = null; S.calc = null; render(); const r = host.querySelector('.was'); if (r) r.scrollIntoView({ block: 'center' }); else toTop(); }); }
  /** the list, from any page */
  function toList(area) { const a = (area || (S.cur ? areaOf(S.cur) : S.area)) === 'loc' ? 1 : 0; if (S.page === 'list' && !S.cur && inLoc() === !!a) { render(); return; } if (inLoc() !== !!a) Object.assign(S, { kind: '', marks: null }); NAV.open({ p: 'list', a }); S.cur = null; S.delAsk = null; S.calc = null; put({ a }); S.at = 0; render(); toTop(); }
  /** a quotation or the form on a page of its own: the way back, where it is, and what can be done */
  function pageHtml(inner, kind) {
    const x = S.cur, r = x && routeOf(x), f = S.form;
    const trail = [[areaName(kind === 'detail' && x ? isLocal(x) : inLoc()), kind === 'form' ? '' : 'data-qa="tolist"'], ...(kind === 'detail' && x.project ? [[esc(pjName(x.project)), `data-qproj="${esc(pjKey(x))}"`]] : []), ...(kind === 'detail' && r ? [[`${esc(r.origin)} → ${esc(r.destination)}`, `data-qroute="${esc(r.key)}" data-qg="${esc((groupFor(x, loadOn(x)) || { key: '' }).key)}"`]] : []),
      [kind === 'detail' ? esc(x.recordNo) : f && f.id ? 'Change ' + esc(f.recordNo || 'quote record') : f && f.replaceOf ? 'Replace ' + esc(f.replaceNo || 'the quote record') : 'New quote record']];
    const acts = kind === 'detail' && x && canEdit() ? `<span class="ql-acts"><button type="button" class="ql-btn" data-qa="edit">Edit</button><button type="button" class="ql-btn" data-qa="${x.state === 'Withdrawn' ? 'restore' : 'withdraw'}">${x.state === 'Withdrawn' ? 'Restore' : 'Withdraw'}</button>${canDelete() ? '<button type="button" class="ql-btn danger" data-qa="delask">Delete</button>' : ''}<label class="ql-btn ql-main qr-replace" title="The supplier sent a new quotation for this route: scan it, check it, see every rate that went up or down, write why, and overwrite">Replace with a new quotation<input type="file" data-qreplace accept=".pdf,.xlsx,.xls,.msg,.eml,.png,.jpg,.jpeg,.webp,.tif,.tiff,application/pdf,image/*"></label></span>` : '';
    return `<div class="ql-top">${UI.crumbs(kind === 'form' ? 'data-qa="cancel"' : 'data-qa="back1"', trail)}${acts}</div><div class="qr-detail qr-page ${kind}">${inner}</div>`;
  }
  /** no record yet: what a quote record is, in three steps, and the button */
  function onboardHtml() {
    return `<div class="qr-onboard"><svg class="qr-ob-art" viewBox="0 0 220 90" aria-hidden="true"><rect x="8" y="14" width="204" height="62" rx="10" class="b"/><line x1="20" y1="34" x2="200" y2="34" class="g"/><line x1="20" y1="50" x2="200" y2="50" class="g"/><line x1="20" y1="66" x2="200" y2="66" class="g"/>
      <rect x="28" y="28" width="96" height="12" rx="6" class="v"/><rect x="60" y="44" width="120" height="12" rx="6" class="s"/><rect x="20" y="60" width="54" height="12" rx="6" class="x"/><line x1="112" y1="20" x2="112" y2="72" class="t"/></svg>
      <h3>No quote records yet</h3><p>Keep every supplier’s quotation here, per route. A job from Subang to Miri then shows every supplier with a quotation for that route — its fees, what it comes to and how long it is valid — to pick and compare.</p>
      <ol class="qr-ob-steps"><li><b>1</b><span>Scan the supplier’s quotation</span></li><li><b>2</b><span>Check the route, the cargo and the fees read</span></li><li><b>3</b><span>Save — jobs on the route can use it</span></li></ol>
      ${canEdit() ? '<button type="button" class="qr-btn primary" data-qa="new">+ New quote record</button>' : '<p class="qr-muted">Ask someone with edit access to Jobs to add them.</p>'}</div>`;
  }
  /* 1C87 · Compare quotations — one route at a time, laid out like Job › Analysis (asked): the graph on the left (what each
     quotation comes to for the same cargo, by kind of fee — the lowest valid marked), the validity on the right (from → until,
     days left, ended, today on it); under them the compare list going down: each kind of fee a row, each quotation a column
     (its fees counted for the same cargo, the lowest of the row marked), then fees, SST, the total and the validity date. */
  const CX_COL = { freight: '#2f6fed', port: '#8fb0f7', docs: '#8b5cf6', haul: '#e8890c', other: '#94a3b8' };
  /* 1C87 · a route is not always one comparison (asked): a 10-tonne lorry, a 40ft trailer, a barge, LCL by the CBM and a
     container are not the same thing. 1D22: each load is a comparison of its own (LCL, a 20ft, a 40ft, a 40HC, a lorry of 10
     tonnes, a barge of 300ft … — the loads of quote_record_calc.js), LCL first, then each kind from the smallest. A lorry whose size is
     not written goes with the only size there is (routeLoads). */
  function cxGroups(g) {
    const by = new Map(), at = C() && C().routeLoads ? C().routeLoads(g.rows) : g.rows.map(loads1);
    g.rows.forEach((y, i) => { for (const k of at[i]) { if (!by.has(k)) by.set(k, []); by.get(k).push(viewOf(y, k)); } });
    return [...by].map(([load, rows]) => ({ key: load, load, rows, route: g })).sort((a, b) => loadAt(a.load) - loadAt(b.load));
  }
  /* 1C87 · the price history (asked): what each supplier's quotation came to over time, for the same cargo — every
     earlier quotation of the record (replaced ones stay in its history) and the supplier's earlier records on the same
     like-for-like comparison. A step line per supplier: a price holds from the quotation's date until the next one. */
  const PH_COL = ['--qr-s1', '--qr-s2', '--qr-s3', '--qr-s4', '--qr-s5', '--qr-s6', '--qr-s7', '--qr-s8'];
  function phSeries(cols, cargo, order, load) {
    const calc = C(); if (!calc) return [];
    const m = new Map();
    for (const c of cols) { const y = c.y, k = short(y.supplier).toLowerCase(); if (!m.has(k)) m.set(k, { name: short(y.supplier), pts: [], cur: null });
      const S0 = m.get(k), H = (y.history || []).filter(h => h && typeof h === 'object' && Array.isArray(h.lines));
      // oldest first: an earlier quotation is dated by its own dates, else by when the one before it was replaced
      const vs = [...H].reverse().map((h, i, a) => ({ h, d: h.validFrom || h.quoteDate || (i ? localDay(a[i - 1].replacedAt) : '') || localDay(y.createdAt), was: true }));
      vs.push({ h: y, d: y.validFrom || y.quoteDate || localDay(y.replacedAt || y.createdAt), was: false });
      for (const v of vs) { let tot = null; try { const h = { ...y, ...v.h, lines: v.h.lines, sstPercent: v.h.sstPercent }, w = v.was && load && calc.forLoad ? calc.forLoad(h, load) : h, e = w && calc.estimate(w, cargo); tot = e && e.total > 0 && !e.noFx.length ? e.total : null; } catch (_) { tot = null; }   // 1D22: an earlier paper without this load is not on its chart
        const d = dnum(v.d); if (tot == null || d == null) continue;
        S0.pts.push({ d, v: tot, until: dnum(v.h.validUntil), ref: v.h.quoteRef || '', no: y.recordNo, id: y.id, was: v.was, live: !v.was && /valid|soon/.test(stKey(y)), st: v.was ? 'was' : stKey(y) }); }
      if (/valid|soon/.test(stKey(y)) && c.total != null && (S0.cur == null || c.total < S0.cur)) S0.cur = c.total; }
    const out = [...m.values()].filter(x => x.pts.length).map(x => ({ ...x, pts: x.pts.sort((a, b) => a.d - b.d || a.was - b.was) }));
    const last = x => x.pts[x.pts.length - 1].v;
    return out.sort((a, b) => (a.cur == null) - (b.cur == null) || (a.cur ?? last(a)) - (b.cur ?? last(b)) || a.name.localeCompare(b.name)).slice(0, 8)
      .map((x, i) => { const at = (order || []).indexOf(x.name.toLowerCase().trim()); return { ...x, col: PH_COL[(at >= 0 ? at : i) % PH_COL.length] }; });   // 1D19: the colour follows the supplier, not its rank
  }
  function priceChartHtml(cols, cargo, order, load) {
    const ser = phSeries(cols, cargo, order, load); const pts = ser.flatMap(x => x.pts);
    const head = `<div class="qr-cx-ct"><small>What each came to, for the same cargo</small></div>`;
    if (!pts.length) return `<div class="qr-cx-card">${head}<p class="qr-muted qr-ph-none">No totals to chart yet — the quotations have no fees that count for this cargo.</p></div>`;
    const G = UI.prices(ser, { today: dnum(todayIso()), rm, day: n => day(isoOf(n)), open: 'data-qopen', wide: true }), n = G.earlier;
    return `<div class="qr-cx-card qr-ph">${head}${G.legend}${G.plot}
      <p class="qr-muted qr-ph-note">${n ? `${n} earlier quotation${n === 1 ? '' : 's'} on the chart. ` : 'No earlier quotations yet — when a supplier sends new rates, replace the quotation and its old price stays here. '}Point at a dot for its price; click to open it.</p></div>`;
  }
  /** 1D20 · the cargo a comparison is for: the one most of its quotations were quoted for, those valid today first, then the
   *  newest (it was the first quotation of the list, so another order of the list changed every price). 1D22: as many for one container
   *  as for three: for one, as on the other routes */
  /** 1D68 · on the page of a project every paper is for two 40HC: the page says 2 containers, as the papers and the job do, not one. 0 when they differ */
  function papersN(rows, load) {
    if (S.page !== 'route' || !(isBox(load) || isVehicle(load))) return 0; const L = (rows || []).filter(isLive), N = new Set((L.length ? L : rows || []).map(y => { const c = C().cargoOf(y); return isBox(load) ? c.conts : c.trips; }));
    return N.size === 1 && [...N][0] > 1 ? [...N][0] : 0;
  }
  const manyN = g => S.many.n || papersN(g.rows, g.load) || 1;
  function refCargo(rows, load) {
    const live = rows.filter(isLive), m = new Map();
    for (const y of live.length ? live : rows) { const c = C().cargoOf(y), k = [c.cbm, c.kg, c.trips, c.conts].join('|'), e = m.get(k) || { c, n: 0, d: '' }, d = y.quoteDate || String(y.createdAt || '');
      e.n++; if (d > e.d) { e.d = d; e.c = c; } m.set(k, e); }
    const said = e => e.c.cbm || e.c.kg ? 1 : 0;
    const c = [...m.values()].sort((a, b) => said(b) - said(a) || b.n - a.n || a.c.conts * a.c.trips - b.c.conts * b.c.trips || b.d.localeCompare(a.d))[0].c;
    // 1D24: for ONE container or trip, or as many as were asked for — a paper for ten 40ft stood beside one for a single 40ft, ten times as dear
    if (isBox(load) || isVehicle(load)) { const k = S.many.n || papersN(rows, load) || 1; return { cbm: c.cbm, kg: c.kg, conts: k, trips: k, own: false, each: true }; }
    return S.many.cbm || S.many.kg ? { cbm: S.many.cbm || null, kg: S.many.kg || null, conts: c.conts, trips: c.trips, own: false, each: true } : { ...c, own: false, each: true };
  }
  /** another quantity: every price of the list and of the comparisons follows */
  function askFor(o) { const v = { ...S.many, ...o }; if (['n', 'cbm', 'kg'].every(k => v[k] === S.many[k])) return false; S.many = v; ASKED++; return true; }
  /** 1D21: what the others charge for and this one does not mention: "Port & handling and Customs & documents" */
  const missOf = (c, ref) => c.total == null || !C().gaps ? [] : C().gaps(c.y, c.by, ref.filter(o => o !== c && o.y !== c.y).map(o => ({ rec: o.y, by: o.by })));
  const missWords = c => (c.miss || []).map(k => (C().BUCKETS.find(b => b[0] === k) || ['', k])[1]).join(', ').replace(/, ([^,]*)$/, ' and $1');
  /** g.rows side by side; `from`: every quotation of the comparison (the cargo is chosen from them) */
  function cxData(g, from) {
    const calc = C(); if (!calc || !g.rows.length) return null;
    const cargo = refCargo(from || g.rows, g.load), nameOf = l => (isVehicle(g.load) ? l.type : calc.feeName(l)) || 'Fee';   // 1D22: under a load every fee is for that size
    const live = y => /valid|soon/.test(stKey(y));   // valid today (a quotation not valid yet is shown, not ranked)
    const cols = g.rows.map(y => { let e = null; try { e = calc.estimate(y, cargo); } catch (_) { e = null; }
      const by = {}, names = {}, own = []; let cond = 0;
      if (e) for (const sec of e.sections) for (const r of sec.rows) { const k = bucketOf(r.line, y);
        if (r.counted) { by[k] = (by[k] || 0) + r.amount; (names[k] = names[k] || []).push(nameOf(r.line)); own.push(r); } else if (isOpen(r.line)) cond++; }
      return { y, e, by, names, own, cond, fx: e ? e.noFx : [], total: e && e.total > 0 && !e.noFx.length ? e.total : null }; });
    { const ref = cols.filter(c => c.total != null && !/expired|withdrawn/.test(stKey(c.y))); for (const c of cols) c.miss = missOf(c, ref); }
    const rank = c => ({ valid: 0, soon: 0, future: 1, expired: 2, withdrawn: 3 })[stKey(c.y)];
    cols.sort((a, b) => rank(a) - rank(b) || (a.total == null) - (b.total == null) || (a.total || 0) - (b.total || 0) || String(a.y.supplier).localeCompare(String(b.y.supplier)));
    const krows = byRow(cols, nameOf);
    for (const [n, c] of cols.entries()) if (c.total != null) for (const x of calc.lackingRows(krows.K, n, cols.length, (i, id) => cols[i].at[id] > 0)) { c.miss = [...(c.miss || []), loadName(x.size)]; c.short = true; }     // 1D51: a price for the 40ft and none for the low loader: its total is not the lowest
    const lv = cols.filter(c => live(c.y) && c.total != null), full = lv.filter(c => !c.short), low = lv.length > 1 ? Math.min(...(full.length ? full : lv).map(c => c.total)) : null;
    return { cargo, cols, low, krows, kinds: calc.BUCKETS.filter(([k]) => cols.some(c => c.by[k])) };
  }
  /** 1D51 (asked): a 40ft lorry and a low loader are two rows, never one sum (kindRows of quote_record_calc.js, as in Start a job). Each column gets at[row], nm[row] */
  function byRow(cols, nameOf) { const K = C().kindRows(cols.map(c => ({ rec: c.y, lines: c.own.map(r => r.line) })));
    for (const c of cols) { c.at = {}; c.nm = {}; for (const r of c.own) { const id = K.of.get(r.line); c.at[id] = (c.at[id] || 0) + r.amount; if (nameOf) (c.nm[id] = c.nm[id] || []).push(nameOf(r.line)); } }
    return Object.assign(K.rows.filter(x => cols.some(c => c.at[x.id])).map(x => ({ ...x, incl: x.split && x.size ? '' : x.kind })), { K }); }
  /* 1C87 · what is compared (asked): one route at a time, one load of it, and the suppliers left out of it */
  const cxSup = y => short(y.supplier).toLowerCase().trim();
  const recOf1 = y => S.list.find(x => x.id === y.id) || y;         // the whole quotation of a view (the fees of one load)
  /** what the page of a route compares: the load picked (else the one most suppliers quote), the quotations that can be used today or
   *  later (all of them with `every`), the suppliers left out. D: those compared; all: every one of the list, the ones left out last;
   *  past: every quotation of the comparison, ended: the ended ones that are not in the list */
  function routeContext(r, every) {
    const GG = comparisons(r), g = GG.find(x => x.key === S.cxGroup) || S.kind && mostOf(GG.filter(x => isLoad(x.load, S.kind))) || mainOf(r), whole1 = noKin(g.rows), now = whole1.filter(x => isLive(x) || isFuture(x)), key = r.key + '|' + g.key; S.cxGroup = g.key;
    const grp = { ...g, rows: every || !now.length ? whole1 : now }, P = priced(g), hide = new Set((S.cxHide[key] || []).filter(k => g.rows.some(y => cxSup(y) === k))), on = grp.rows.filter(y => !hide.has(cxSup(y)));
    const D = on.length ? cxData({ ...grp, rows: on }, g.rows) : null, at = y => P.by.get(y.id), out = grp.rows.filter(y => hide.has(cxSup(y))).map(at).filter(Boolean).sort((a, b) => (a.total == null) - (b.total == null) || (a.total || 0) - (b.total || 0));
    return { route: r, GG, grp, key, hide, D, all: [...(D ? D.cols : []), ...out], past: whole1, cargo: P.cargo, ended: whole1.filter(y => !grp.rows.includes(y) && y.state === 'Expired' && !hide.has(cxSup(y))).map(at).filter(Boolean) };
  }
  function setHide(key, set) { if (set.size) S.cxHide[key] = [...set]; else delete S.cxHide[key]; keep('bm.qr.cxhide', JSON.stringify(S.cxHide)); }
  /** the validity in a few words, beside its bar (1C87; 1D20: the words Lorry Quotes uses, the bar shows where it starts) */
  function vShort(x) { const k = stKey(x), a = startOf(x) ? day(startOf(x)) : '', b = x.validUntil ? day(x.validUntil) : '';
    return k === 'expired' ? `ended ${b}` : k === 'withdrawn' ? 'withdrawn' : k === 'future' ? `from ${a}${b ? ` to ${b}` : ', no end date'}` : b ? `until ${b}, ${untilWords(x)}` : `${a ? `from ${a}, ` : ''}no end date`; }
  /** what the details are drawn from: a colour for each supplier, as many quotations side by side as can be read (1D19: the lowest
   *  first, the others a page further — nothing is read sideways) */
  function boardOf(X) {
    const { grp, D } = X, every = D.cols, order = [...new Map(grp.rows.map(y => [cxSup(y), short(y.supplier)])).entries()].sort((a, b) => a[1].localeCompare(b[1])).map(([k]) => k);
    const slot = new Map(order.length <= PH_COL.length ? order.map((k, i) => [k, i]) : []), colOf = k => slot.has(k) ? `var(${PH_COL[slot.get(k)]})` : 'var(--qr-muted)', W = hostW();
    const fit = W < 640 ? (every.some(c => c.total >= 1e4) ? 2 : 3) : Math.max(4, Math.min(PH_COL.length, Math.floor((W - 240) / 112)));
    const pages = Math.ceil(every.length / fit), at = S.cxPage && S.cxPage.key === X.key ? Math.max(0, Math.min(pages - 1, S.cxPage.n)) : 0, from = Math.min(at * fit, Math.max(0, every.length - fit)), cols = every.slice(from, from + fit); S.cxPage = { key: X.key, n: at };
    if (order.length > PH_COL.length) { const used = new Set(); for (const c of cols) { const k = cxSup(c.y); if (slot.has(k)) continue; let n = order.indexOf(k) % PH_COL.length; while (used.has(n)) n = (n + 1) % PH_COL.length; used.add(n); slot.set(k, n); } }   // more suppliers than colours: those on this page have one each
    const bySlot = []; slot.forEach((n, k) => { bySlot[n] = k; });
    const pager = pages > 1 ? `<div class="qr-cx-pager"><span><b>${from + 1} to ${from + cols.length}</b> of ${every.length} quotations, the lowest first</span><button type="button" class="qr-btn ghost sm" data-qcxpage="-1" ${at ? '' : 'disabled'}>Previous</button><button type="button" class="qr-btn ghost sm" data-qcxpage="1" ${at < pages - 1 ? '' : 'disabled'}>Next</button></div>` : '';
    // 1D20: the price history has the earlier quotations of these suppliers too, also those kept as a record of their own
    const here = new Set(cols.map(c => cxSup(c.y))), chart = () => priceChartHtml([...cols, ...X.ended.filter(c => here.has(cxSup(c.y)))], D.cargo, bySlot, grp.load);
    return { ...D, X, every, cols, pager, colOf, chart };
  }
  /** the validity: from → until on one scale, today marked */
  function validHtmlOf(B) {
    const { cols } = B, t = dnum(todayIso()), ss = cols.map(c => dnum(startOf(c.y))).filter(v => v != null), es = cols.map(c => dnum(c.y.validUntil)).filter(v => v != null), has = k => cols.some(c => stKey(c.y) === k);
    let lo = Math.min(t - 30, ...ss), hi = Math.max(t + 60, ...es); lo = Math.max(lo, t - 400); hi = Math.min(hi, t + 540); const span = Math.max(1, hi - lo), pc = n => Math.max(0, Math.min(100, (n - lo) / span * 100));
    return `<div class="qr-cx-card"><div class="qr-cx-ct"><small>${day(isoOf(lo))} to ${day(isoOf(hi))}, today marked</small></div>
      <div class="qr-cx-legend">${[['valid', 'Valid'], ['soon', `Ends within ${SOON} days`], ['future', 'Not valid yet'], ['expired', 'Ended']].filter(([k]) => has(k)).map(([k, w]) => `<span><i class="st-${k}"></i>${w}</span>`).join('')}</div>
      ${cols.map(c => { const x = c.y, k = stKey(x), s0 = dnum(startOf(x)), e0 = dnum(x.validUntil), open = e0 == null;
        const L = pc(s0 == null ? t : s0), R = open ? Math.min(100, pc(Math.max((s0 == null ? t : s0) + 21, t + 14))) : pc(e0 + 1);   // no end date: dashed, past today
        return `<button type="button" class="qr-cx-vrow st-${k}" data-qopen="${esc(x.id)}" title="${esc(stWords(x))}${startOf(x) && x.validUntil ? `: ${day(startOf(x))} to ${day(x.validUntil)}` : ''}"><span class="qr-cx-dates"><b>${esc(short(x.supplier))}</b><small>${esc(vShort(x))}</small></span>
          <span class="qr-cx-vtrack" style="--now:${pc(t).toFixed(2)}%"><i class="${open ? 'open' : ''}" style="left:${L.toFixed(2)}%;width:${Math.max(1.2, R - L).toFixed(2)}%"></i></span></button>`; }).join('')}</div>`;
  }
  /** the fees side by side, going down: each kind of fee a row, each quotation a column, the lowest of a row marked (1D19: a row that
   *  says nothing for anyone is left out — without SST the fees are the total) */
  function feesHtmlOf(B) {
    const { every, cols, low, cargo, krows, colOf, X } = B, live = y => /valid|soon/.test(stKey(y)), isLow = c => low != null && c.total != null && live(c.y) && Math.abs(c.total - low) < .005, anySst = every.some(c => c.e && c.e.sst > 0);
    const names = nm => nm.length ? `<small class="qr-cx-fees">${esc(nm.slice(0, 4).join(', '))}${nm.length > 4 ? ` and ${nm.length - 4} more` : ''}</small>` : '', none = '<span class="qr-muted">—</span>';
    const cell = (c, v, isL, sub) => `<td class="num${isL ? ' low' : ''}${live(c.y) ? '' : ' off'}">${v != null && v > 0 ? `<b>${rm(v)}</b>` : none}${sub || ''}</td>`;
    const least = f => { const v = every.filter(c => live(c.y) && f(c)).map(f); return v.length > 1 ? Math.min(...v) : null; }, at = (c, v, lw) => lw != null && live(c.y) && v && Math.abs(v - lw) < .005;
    return `<div class="qr-cx-wrap"><table class="qr-table qr-cx-t" style="--n:${cols.length}"><thead><tr><th class="qr-cx-k">${esc(groupName(X.grp))}</th>${cols.map(c => `<th><button type="button" class="qr-cx-th" data-qopen="${esc(c.y.id)}" title="Open ${esc(c.y.recordNo)}"><b><i class="qr-cx-c" style="background:${colOf(cxSup(c.y))}" aria-hidden="true"></i>${esc(short(c.y.supplier))}</b><small>${esc(c.y.recordNo)}</small></button></th>`).join('')}</tr></thead><tbody>
      ${krows.map(x => { const k = x.id, lw = x.split && !x.size ? null : least(c => c.at[k]);
        return `<tr><th class="qr-cx-k"><i style="background:${CX_COL[x.kind]}"></i>${esc(x.label)}</th>${cols.map(c => !(c.at[k] > 0) && x.incl && !(c.by[x.kind] > 0) && inclCell(c.y, x.kind) ? `<td class="num${live(c.y) ? '' : ' off'}"><span class="qr-incl" title="In another of its prices, or free">Included</span></td>` : cell(c, c.at[k], at(c, c.at[k], lw), names(c.nm[k] || []))).join('')}</tr>`; }).join('')}
      ${anySst ? `<tr class="sub"><th class="qr-cx-k">Fees</th>${cols.map(c => cell(c, c.e ? c.e.fees : null, false)).join('')}</tr>
      <tr class="sub"><th class="qr-cx-k">SST</th>${cols.map(c => cell(c, c.e ? c.e.sst : null, false, c.e && c.e.sst > 0 && c.e.sstPercent ? `<small>${c.e.sstPercent}%</small>` : '')).join('')}</tr>` : ''}
      <tr class="tot"><th class="qr-cx-k">${anySst ? 'Total incl. SST' : 'Total'}</th>${cols.map(c => cell(c, c.total, isLow(c), fxShort(c.fx) + (isLow(c) ? '<em>lowest</em>' : low != null && c.total != null && c.total > low && live(c.y) ? `<small>+${rm(c.total - low)}</small>` : '') + (c.miss.length ? `<small class="qr-cx-miss">no price for ${esc(missWords(c))}</small>` : ''))).join('')}</tr>
      ${every.some(c => c.cond) ? `<tr><th class="qr-cx-k">Only if incurred</th>${cols.map(c => `<td class="num">${c.cond ? `${c.cond} fee${c.cond === 1 ? '' : 's'}` : none}</td>`).join('')}</tr>` : ''}
      ${every.some(c => (c.y.excludes || []).length) ? `<tr class="ex"><th class="qr-cx-k">Not included</th>${cols.map(c => `<td class="num">${(c.y.excludes || []).length ? names(c.y.excludes) : none}</td>`).join('')}</tr>` : ''}
      <tr class="vd"><th class="qr-cx-k">Valid until</th>${cols.map(c => `<td class="num st-${stKey(c.y)}"><b>${c.y.validUntil ? day(c.y.validUntil) : 'no end date'}</b>${stKey(c.y) === 'valid' ? '' : `<small>${esc(stWords(c.y))}</small>`}</td>`).join('')}</tr>
      </tbody></table></div>
      <p class="qr-muted qr-cx-note">For ${esc(forWords(cargo, X.grp.load) || (isBox(X.grp.load) ? 'one container' : 'one shipment'))}. In green: the lowest of the row among the quotations valid today. Fees only if incurred, at cost or to be advised are not in the totals.</p>`;
  }
  /* ── 1D19 · Export to Excel: the comparison on the page, the quotations listed, and every fee of each ── */
  function compareSheet(X) {
    const D = X.D, { cols, low, krows, cargo } = D, live = c => isLive(c.y), N = cols.length;
    const line = (t, f, s) => ({ c: [t, ...cols.map(f)], ...(s ? { s } : {}) });
    // the lowest of a row among the quotations valid today
    const least = (t, val, s) => { const v = cols.filter(c => live(c) && val(c) > 0).map(val), lw = v.length > 1 ? Math.min(...v) : null; return line(t, c => { const n = val(c); return n > 0 ? { v: n, low: lw != null && live(c) && Math.abs(n - lw) < 0.005 } : ''; }, s); };
    const words = f => c => ({ v: f(c), k: 'text' });
    return { name: 'Comparison', title: `${X.route.origin} to ${X.route.destination}`, sub: `${groupName(X.grp)}. ${N} quotation${N === 1 ? '' : 's'}, for ${forWords(cargo, X.grp.load) || (isBox(X.grp.load) ? 'one container' : 'one shipment')}`, wide: N > 3,
      columns: [{ t: 'Compared', w: 30 }, ...cols.map(c => ({ t: short(c.y.supplier) + '\n' + c.y.recordNo, w: 22, k: 'money' }))],
      rows: [line('Their quotation no.', words(c => c.y.quoteRef || '')), line('Validity', words(c => stWords(c.y))), line('Mode', words(c => modeOf(c.y))),
        ...(krows.length ? [{ c: ['By kind of fee'], s: 'head' }] : []), ...krows.map(x => { const r = (x.split && !x.size ? (t, f) => line(t, c => f(c) > 0 ? { v: f(c) } : '') : least)(x.label, c => c.at[x.id] || 0); r.c = r.c.map((v, i) => i && v === '' && x.incl && !(cols[i - 1].by[x.kind] > 0) && inclCell(cols[i - 1].y, x.kind) ? { v: 'Included', k: 'text' } : v); return r; }),
        ...(cols.some(c => c.e && c.e.sst > 0) ? [line('Fees', c => c.e ? c.e.fees : '', 'sub'), line('SST', c => c.e && c.e.sst > 0 ? c.e.sst : '')] : []), line('Total incl. SST', c => c.total != null ? { v: c.total, low: low != null && live(c) && Math.abs(c.total - low) < 0.005 } : '', 'total'),
        ...[line('No price written for', words(c => missWords(c))), line('Only if incurred', words(c => c.cond ? c.cond + ' fee' + (c.cond === 1 ? '' : 's') : '')), line('Not included', words(c => (c.y.excludes || []).join(', ')))].filter(r => r.c.slice(1).some(v => v.v)), line('Valid until', c => ({ v: c.y.validUntil || 'no end date', k: 'date' }))],
      note: 'In green: the lowest of the row among the quotations valid on the day of this file. Fees only if incurred, at cost or to be advised are not in the totals.' };
  }
  /** 1D22 · the comparison of every load of a route on one sheet: a supplier a row, a load a column */
  function loadsSheet(r, every) {
    const GG = comparisons(r).map(g => ({ g, L: noKin(g.rows).filter(x => every || isLive(x) || isFuture(x)) })).filter(v => v.L.length), names = new Map(); for (const v of GG) for (const x of v.L) if (!names.has(supKey(x.supplier))) names.set(supKey(x.supplier), short(x.supplier));
    if (GG.length < 2) return null;
    return { name: 'By load', title: `${r.origin} to ${r.destination}`, sub: 'What each supplier comes to for each load (RM, with SST)', wide: GG.length > 4, columns: [{ t: 'Supplier', w: 32 }, ...GG.map(v => ({ t: groupName(v.g) + (forWords(figures(v.g).cargo, v.g.load) ? '\n' + forWords(figures(v.g).cargo, v.g.load) : ''), w: 18, k: 'money' }))],
      rows: [...names].sort((a, b) => a[1].localeCompare(b[1])).map(([k, n]) => [n, ...GG.map(({ g, L }) => { const c = cellPick(g, new Set(L.filter(x => supKey(x.supplier) === k).map(x => x.id))), f = figures(g); return c && c.total != null ? { v: c.total, low: f.best.size > 1 && isLive(c.y) && c.total - f.low.total < .005 } : ''; })]),
      note: 'In green: the lowest of the column among the quotations valid on the day of this file.' };
  }
  function listSheets(list) {
    const calc = C(), how = c => ({ if: 'If incurred', cost: 'At cost', tba: 'To be advised', incl: 'Included' })[c] || 'Always';
    const loadsOf = x => [...(shipped1(x) ? [shipped1(x)] : []), ...loads1(x)], another = (x, l) => sizeWord(l, x) && !(x.lines || []).some(o => !o.alt && sizeWord(o, x) === sizeWord(l, x));
    const est = new Map(list.map(x => [x.id, calc ? calc.estimate({ ...x, lines: (x.lines || []) }) : null])), many = list.some(x => loads1(x).length > 1);
    return [{ name: 'Quotations', title: 'Quote records', sub: `${list.length} quotation${list.length === 1 ? '' : 's'}${many ? ', a row for each load' : ''}`, wide: true, filter: true,
      columns: [['QR no.', 11], ['Supplier', 28], ['From', 20], ['To', 20], ['For', 16], ['Project', 12], ['Mode', 9], ['Direction', 11], ['Term', 14], ['Their quotation no.', 18], ['Quotation date', 13, 'date'], ['Valid from', 13, 'date'], ['Valid until', 13, 'date'], ['Validity', 20], ['Cargo quoted', 22], ['Fees', 7, 'num'], ['Comes to (RM)', 15, 'money'], ['SST %', 8, 'num'], ['Payment', 12], ['Not included', 28], ['Notes', 30]].map(([t, w, k]) => ({ t, w, k })),
      rows: list.flatMap(x => loadsOf(x).map(k => { const v = viewOf(x, k), t = totalOf(v); return [x.recordNo, x.supplier, x.origin, x.destination, loadName(k), x.project, x.mode, x.direction, x.term, x.quoteRef, x.quoteDate, x.validFrom, x.validUntil, stWords(x), cargoLine(x) || (x.cargo || {}).text, (v.lines || []).length, t ? t.v : '', x.sstPercent || '', x.payment, (x.excludes || []).join(', '), x.notes]; })) },
    { name: 'Fees', title: 'Fees of these quotations', sub: 'Each fee with its own rate, and what it comes to for the cargo of its quotation', wide: true, filter: true,
      columns: [['QR no.', 11], ['Supplier', 26], ['From', 18], ['To', 18], ['Heading', 20], ['Fee', 34], ['For', 14], ['Rate', 12, 'num'], ['Currency', 10], ['Ex. rate', 9, 'num'], ['Per', 12], ['Quantity', 10, 'num'], ['Minimum', 11, 'num'], ['SST', 7], ['Charged', 14], ['Comes to (RM)', 15, 'money'], ['Note', 30]].map(([t, w, k]) => ({ t, w, k })),
      rows: list.flatMap(x => { const e = est.get(x.id); return (e ? e.sections.flatMap(q => q.rows) : (x.lines || []).map(l => ({ line: l }))).map(r => { const l = r.line; return [x.recordNo, x.supplier, x.origin, x.destination, l.section || '', l.type, sizeWord(l, x), l.rate == null || l.rate === 0 ? '' : l.rate, l.currency || 'MYR', l.fx || '', perW(l.uom), l.qty || '', l.min || '', l.sst ? 'Yes' : '', l.alt ? (another(x, l) ? 'Another size' : 'Alternative') : how(l.cond), r.counted ? r.amount : '', [l.note, inclList(l.incl).length ? 'Includes ' + inclList(l.incl).join(', ') : ''].filter(Boolean).join('. ')]; }); }) }];
  }
  /** 1D20 · the list of routes as a sheet: a row for each load a route is quoted for, with the lowest of today */
  function routeSheet(list) {
    const rows = routeRows(list).flatMap(v => shownLines(v).map(g => { const f = figures(g), x = f.low && f.low.y;
      return [v.r.origin, v.r.destination, v.r.way, v.r.place, loadName(g.load), forWords(f.cargo, g.load), f.sups || '', x ? f.low.total : '', x ? x.supplier : '', x ? x.validUntil || 'no end date' : f.gone ? 'ended ' + day(f.gone.validUntil) : '']; }));
    return { name: 'Routes', title: 'Routes', sub: 'The lowest quotation valid today for each load of a route', wide: true, filter: true, rows,
      columns: [['From', 24], ['To', 24], ['Direction', 11], ['Country or state', 18], ['For', 18], ['Compared for', 20], ['Suppliers', 10, 'num'], ['Lowest today (RM)', 16, 'money'], ['Supplier', 30], ['Valid until', 14, 'date']].map(([t, w, k]) => ({ t, w, k })) };
  }
  function projectSheet(list) {
    return { name: 'Projects', title: 'Projects', sub: 'What was quoted for each project number, from where to where', wide: true, filter: true,
      columns: [['Project no.', 18], ['From', 26], ['To', 30], ['Quotations', 11, 'num'], ['Suppliers', 44], ['Ends first', 14, 'date']].map(([t, w, k]) => ({ t, w, k })),
      rows: projectRows(list).flatMap(p => byRoute(p.rows).map(g => { const e = firstEnd(g.rows); return [p.key === '-' ? '' : p.name, g.origin, g.destination, g.rows.length, [...new Set(g.rows.map(x => short(x.supplier)))].join(', '), e === '9' ? '' : e]; })) };
  }
  function supplierSheet(list) {
    return { name: 'Suppliers', title: 'Suppliers', sub: 'Their quotations valid today', wide: true, filter: true,
      columns: [['Supplier', 34], ['Quotes for', 26], ['Routes', 10, 'num'], ['Valid quotations', 12, 'num'], ['Compared with others', 14, 'num'], ['Lowest on', 11, 'num'], ['Ends first', 14, 'date'], ['New rates needed', 13, 'num']].map(([t, w, k]) => ({ t, w, k })),
      rows: supplierRows(list).map(s => { const f = supplierFigures(s); return [s.name, loadWords(f.loads), f.routes, f.live.length, f.lines, f.low, f.ends ? f.ends.validUntil : '', f.ask.length]; }) };
  }
  async function exportList() {
    if (S.busy || !window.BMQuoteData) return; const T = todayIso(); let file, sheets, list;
    if (S.page === 'route' && routeOf(S.route)) {
      const r = routeOf(S.route), X = routeContext(r, S.ended);
      list = byRoute(r.rows).flatMap(g => g.rows); file = `${areaName(inLoc())} ${r.origin} to ${r.destination} ${T}`; sheets = [X.D ? compareSheet(X) : null, loadsSheet(r, S.ended)].filter(Boolean);
    } else if (S.page === 'sup' && supIn(S.sup)) { const s = supIn(S.sup); list = byRoute(s.rows).flatMap(g => g.rows); file = `${areaName(inLoc())} ${short(s.name)} ${T}`; sheets = [];
    } else if (S.page === 'proj' && projectMap(S.list).has(S.proj)) { const p = pjIn(projectMap(S.list).get(S.proj)); list = byRoute(p.rows).flatMap(g => g.rows); file = `${areaName(inLoc())} ${p.name} ${T}`; sheets = [];
    } else { list = shown(); file = `${areaName(inLoc())} ${T}`; sheets = !list.length ? [] : S.view === 'suppliers' ? [supplierSheet(list)] : S.view === 'all' ? [] : S.view === 'routes' || S.filter === 'Gone' ? [routeSheet(list)] : [projectSheet(list), routeSheet(list)]; list = S.view === 'all' ? allRows(list) : byRoute(list).flatMap(g => g.rows); }
    if (!list.length) return;
    S.busy = 'export'; render();
    try { await window.BMQuoteData.excel(file, [...sheets, ...listSheets(list)]); toast('✓ The Excel file is in your downloads', 'good'); }
    catch (e) { toast(esc(e.message), 'bad'); }
    S.busy = ''; render();
  }
  // From / To: the same place suggestions as a request (towns, ports, industrial parks …) — a request on the same
  // route then finds this record (same names, or map points within a few km)
  function attachPlaces() {
    const P = window.BMPlaces; if (!P) return;
    host.querySelectorAll('[data-qplace]').forEach(input => { const k = input.dataset.qplace, g = k + 'Geo';
      P.attach(input, { place: S.form[g] && S.form[g].name === input.value ? S.form[g] : null, extra: placesUsed,
        onPick: pl => { S.form[k] = pl.name; S.form[g] = pl; }, onClear: () => { S.form[g] = null; } }); });
  }
  const perW = u => C() ? C().unitWord(u) : String(u || 'TRIP').toLowerCase();
  /** the validity of one record: the days left, a bar from its start to its end with today on it */
  function validityHtml(x) {
    const k = stKey(x), s = startOf(x), n = daysLeft(x), el = elapsed(x);
    const big = k === 'withdrawn' ? 'Withdrawn — new jobs do not offer it' : k === 'expired' ? `Expired ${Math.abs(n)} day${Math.abs(n) === 1 ? '' : 's'} ago` : k === 'future' ? `Starts ${day(x.validFrom)} — jobs before that cannot use it` : n == null ? 'Valid — no end date written' : k === 'soon' ? `Ends ${inDays(n)}` : `${n} days left`;
    return `<div class="qr-valid st-${k}"><div class="qr-valid-top"><b>${big}</b><span>${s ? day(s) : '—'} <i aria-hidden="true">→</i> ${x.validUntil ? day(x.validUntil) : 'open'}</span></div>
      ${x.validityNote ? `<div class="qr-valid-note">As written: “${esc(x.validityNote)}”</div>` : ''}
      ${el == null ? '' : `<div class="qr-valid-bar" role="img" aria-label="${Math.round(el)} % of its validity has passed"><i style="width:${el.toFixed(1)}%"></i>${k !== 'expired' && k !== 'withdrawn' ? `<em style="left:${el.toFixed(1)}%" title="Today"></em>` : ''}</div>
      <div class="qr-valid-ends"><span>${x.validFrom ? 'valid from' : x.quoteDate ? 'quoted' : 'added'} ${s ? day(s) : ''}</span><span>${x.validUntil ? 'until ' + day(x.validUntil) : ''}</span></div>`}</div>`;
  }
  // the kinds of fee compared between suppliers (quote_record_calc.js — the same in Start a job)
  const bucketOf = (l, rec) => (C() ? C().bucketOf(l, rec) : 'other');
  const isOpen = l => !!l.cond && l.cond !== 'incl';   // 1C87: only if incurred, at cost or to be advised — not "included"
  /** 1C87 · a kind of fee a quotation has in another of its prices or free ("THC included"): shown as Included */
  const inclCell = (y, k) => C() && C().includedKinds ? C().includedKinds(y).has(k) : false;
  /** the other suppliers' quotations for the same load on the same route: what each comes to, by kind of fee, the lowest
   *  first (1D20: the same comparison as on the page of the route; the eight lowest, all of them there) */
  function compareHtml(x) {
    const k0 = loadOn(x), T0 = tripOf(x), g = T0 && T0.mixed ? comparisons(T0).filter(v => idIn(v, x.id)).sort((a, b) => (b.load === k0) - (a.load === k0))[0] || groupFor(x, k0) : groupFor(x, k0), same = g ? noKin(g.rows.filter(y => y.id === x.id || isLive(y) || isFuture(y)), x.id) : [viewOf(x, k0)], link = (w, n) => `<button type="button" class="ql-link" data-qroute="${esc(T0 ? T0.key : routeKey(x))}" data-qg="${esc(g ? g.key : '')}">${w}</button>`;
    if (k0.includes('+')) return `<div class="qr-cmp none"><h4>Other suppliers on this route</h4><p>Click one load above to compare it with the other suppliers. ${link('Every quotation of the route')}</p></div>`;
    if (same.length < 2) return `<div class="qr-cmp none"><h4>Other suppliers on this route</h4><p>No other supplier has a quotation for ${esc(loads1(x).length > 1 && k0 !== 'LCL' || isBox(k0) ? k0 === 'CONT' ? 'a container' : 'a ' + loadName(k0, true).replace(/^[A-Z](?=[a-z])/, w => w.toLowerCase()) : k0 === 'LCL' ? 'LCL' : 'this cargo')} from ${esc(x.origin)} to ${esc(x.destination)} today. ${link('Every quotation of the route')}</p></div>`;
    const calc = C(); if (!calc) return '';
    const cargo = cargoOn(x);
    const every = same.map(y => { const e = calc.estimate(y, cargo); if (e.noFx.length) e.total = 0;
      const by = {}, own = []; for (const s of e.sections) for (const r of s.rows) if (r.counted) { const k = bucketOf(r.line, y); by[k] = (by[k] || 0) + r.amount; own.push(r); }
      return { y, e, by, own, open: (y.lines || []).filter(isOpen).length }; }).sort((a, b) => !isLive(a.y) - !isLive(b.y) || !(a.e.total > 0) - !(b.e.total > 0) || a.e.total - b.e.total);
    const rows = every.slice(0, 8); if (!rows.some(r => r.y.id === x.id)) rows[7] = every.find(r => r.y.id === x.id);
    const cols = byRow(rows);
    const live = every.filter(r => isLive(r.y) && r.e.total > 0);
    const low = live.length > 1 ? Math.min(...live.map(r => r.e.total)) : null;
    return `<div class="qr-cmp"><h4>Other suppliers on this route <small>${same.length - 1} other quotation${same.length === 2 ? '' : 's'}, ${esc([groupName(g), forWords(cargo, k0)].filter(Boolean).join(', '))}</small></h4>
      <div class="qr-cmp-scroll"><table class="qr-table qr-cmp-t"><thead><tr><th>Supplier</th>${cols.map(k => `<th class="num kc">${esc(k.label)}</th>`).join('')}<th class="num">Total incl. SST</th><th>Validity</th></tr></thead><tbody>
      ${rows.map(r => { const y = r.y; const isLow = low != null && isLive(y) && Math.abs(r.e.total - low) < 0.005;
        return `<tr class="${y.id === x.id ? 'me' : ''} k-${stKey(y)}"${y.id === x.id ? '' : ` data-qopen="${esc(y.id)}" tabindex="0" title="Open ${esc(y.recordNo)}"`}><td><b>${esc(short(y.supplier))}</b><small>${esc(y.recordNo)}${y.id === x.id ? ', this one' : ''}</small></td>
        ${cols.map(k => `<td class="num kc">${r.at[k.id] ? rm(r.at[k.id]) : k.incl && !r.by[k.kind] && inclCell(y, k.kind) ? '<span class="qr-incl">Included</span>' : '<span class="qr-muted">—</span>'}</td>`).join('')}
        <td class="num${isLow ? ' low' : ''}"><b>${r.e.total ? rm(r.e.total) : '—'}</b>${fxShort(r.e.noFx)}${isLow ? '<em>lowest</em>' : ''}${r.open ? `<small>+ ${r.open} if incurred</small>` : ''}</td><td>${pill(y)}</td></tr>`; }).join('')}</tbody></table></div>
      <p class="qr-muted">Each quotation's own fees for the same cargo; fees only if incurred, at cost or to be advised are not in the totals. ${link(every.length > rows.length ? `All ${every.length} on the page of the route` : 'The page of the route')}</p></div>`;
  }
  /* 1D22 · a quotation with a price for several loads shows one of them at a time: the one it was opened on, else the one it was
     quoted for (their own total is for that one), else its first. One shipment of several loads (2 x 20ft and a 40HC): all of it */
  const quotedFor = once(x => C() && C().quotedLoad ? C().quotedLoad(x) : loads1(x)[0]);
  const loadOn = x => S.load && (loads1(x).includes(S.load) || S.load === shipped1(x)) ? S.load : S.kind && loads1(x).find(k => isLoad(k, S.kind)) || quotedFor(x);
  /** the cargo the fees are worked out for: what was typed on the page, else what the quotation was quoted for */
  const cargoOn = x => S.calc && S.calc.id === x.id && S.calc.load === loadOn(x) ? S.calc.cargo : C() ? C().cargoOf(viewOf(x, loadOn(x))) : {};
  const ownCargo = x => !(S.calc && S.calc.id === x.id && S.calc.load === loadOn(x)) || S.calc.own;
  /** the loads of a quotation as tiles: what it comes to for each, and where that stands among the suppliers */
  function recTiles(x) {
    const all = shipped1(x), L = [...(all ? [all] : []), ...loads1(x)]; if (L.length < 2) return '';
    return UI.tiles(L.map(k => { const t = totalOf(viewOf(x, k)), g = standGroup(x, k), s = g && standing(g, x.id), low = s && s.of > 1 && s.at === 1;
      return { key: k, name: loadName(k), v: t ? 'RM ' + whole(t.v) : '', sub: k === all ? 'the whole shipment' : !s ? (t ? 'not valid today' : 'no total') : s.total == null ? 'no total' : s.of < 2 ? 'the only one' : low ? `lowest of ${s.of}` : `${nth(s.at)} of ${s.of}`, tone: low ? 'ok' : '' }; }), loadOn(x), 'data-qload1', 'What it is quoted for');
  }
  /** 1C85 (5) · under an amount: the quantity it was charged for (× 2.4), or "minimum" when the minimum was charged —
   *  nothing for a fee charged once (per B/L, per set, one trip) */
  function howMuch(r, l, lc) {
    const fx = lc !== 'MYR' ? (Number(l.fx) || 0) : 1;
    if (!(l.rate > 0) || r.qty == null || !fx) return '';
    if (l.min && Math.abs(r.amount - l.min * fx) < 0.01 && l.rate * r.qty * fx < r.amount - 0.005) return '<small>minimum</small>';
    return '';
  }
  /** the fees of a record under their headings: rate, per, minimum, how it is charged, and what it comes to for the cargo */
  function feesTable(x, cargo) {
    const calc = C(); const e = calc ? calc.estimate(x, cargo) : null; 
    if (!e) return '';
    const rem = e.sections.some(s => s.rows.some(r => r.line.sst || r.line.alt || r.line.cond || r.line.from === 'terms')), W = rem ? 5 : 4;   // 1D19; 1D24: how many of each it is charged for
    const many = r => { const u = String(r.line.uom || '').toUpperCase(), q = r.qty; return r.counted && q != null && u !== '%' && r.line.rate > 0 ? `${+q.toFixed(3)}` : '<span class="qr-muted">—</span>'; };
    const body = e.sections.map(s => `${e.sections.length > 1 || s.name !== 'Charges' ? `<tr class="qr-sec"><th colspan="${W}">${esc(s.name)}</th><th class="num">${s.total && s.rows.length > 1 ? rm(s.total) : ''}</th></tr>` : ''}
      ${s.rows.map(r => { const l = r.line; const lc = l.currency || 'MYR';   // 1D27: a fee that names no currency is in RM (THC RM 500 of a paper in USD was shown as USD 500)
       
        const how = l.alt ? 'alternative — not counted' : l.cond ? calc.condWord(l.cond).toLowerCase() : '';
        const pc = String(l.uom || '').toUpperCase() === '%', incl = Array.isArray(l.incl) ? l.incl : [];
        const of = { freight: 'of the freight', all: 'of all the fees', value: 'of the cargo value' }[(calc.pctOn ? calc.pctOn(l) : 'freight')];
        return `<tr class="${r.counted ? '' : 'nc'}"><td><span class="qr-fn">${esc(l.type)}</span>${hideBtn(x, l)}${incl.length ? `<small>Includes ${esc(incl.join(', '))}</small>` : ''}${l.note ? `<small>${esc(l.note)}</small>` : ''}</td>
          <td class="num">${l.rate != null && l.rate !== 0 ? (pc ? `${esc(+l.rate)} %` : rmRate(l.rate, lc)) : '<span class="qr-muted">—</span>'}${l.fx && lc !== 'MYR' && !pc ? `<small>${esc(BMCur.words(lc, l.fx))}</small>` : ''}</td>
          <td>${pc ? esc(of) : esc(perW(l.uom))}${l.min && !(l.rate > 0 && Math.abs(l.min - l.rate) < 0.005) ? `<small>min ${rmRate(l.min, lc)}</small>` : ''}</td>
          <td class="num">${many(r)}</td>
          ${rem ? `<td class="qr-rem">${l.sst ? '<span class="qr-tag">SST</span>' : ''}${how ? `<span class="qr-tag soft">${esc(how)}</span>` : ''}${l.from === 'terms' ? '<span class="qr-tag soft" title="Found in the supplier’s notes or terms, not in their table of fees">from the terms</span>' : ''}</td>` : ''}
          <td class="num">${r.counted ? `${rm(r.amount)}${pc && r.base ? `<small>of ${rm(r.base)}</small>` : howMuch(r, l, lc)}` : l.cond === 'incl' ? '<span class="qr-incl">Included</span>' : '<span class="qr-muted">—</span>'}</td></tr>`; }).join('')}`).join('');
    const ck = e.check && ownCargo(recOf1(x));
    // a minimum of one unit on the per-CBM / W/M fees is said once, above the table
    const one = (x.lines || []).filter(l => l.min && l.rate > 0 && Math.abs(l.min - l.rate) < 0.005 && !/^(BL|SET|SHPT|LOT|UNIT|TXN|TRIP)$/i.test(String(l.uom)));
    return `${one.length ? `<p class="qr-minnote">Minimum one unit (1 ${esc(perW(one[0].uom))}) on ${one.length === (x.lines || []).filter(l => /^(CBM|W\/M|KG|TON)$/i.test(String(l.uom))).length ? 'every per-' + esc(perW(one[0].uom)) + ' fee' : one.length + ' fee' + (one.length === 1 ? '' : 's')}.</p>` : ''}<div class="qr-fees-wrap"><table class="qr-table qr-rates-t"><thead><tr><th>Fee</th><th class="num">Rate</th><th>Per</th><th class="num">Quantity</th>${rem ? '<th>Charged</th>' : ''}<th class="num">Comes to</th></tr></thead><tbody>${body || `<tr><td colspan="${W + 1}" class="qr-muted">No fees written.</td></tr>`}</tbody>
      <tfoot>${e.sst ? `<tr><th colspan="${W}">Fees</th><td class="num">${rm(e.fees)}</td></tr><tr><th colspan="${W}">SST ${esc(e.sstPercent)} %${e.sstPart ? `<small>${esc(x.sstNote || 'on a part of the price, as their quotation says')}</small>` : ''}</th><td class="num">${rm(e.sst)}</td></tr>` : ''}<tr class="qr-total"><th colspan="${W}">Total${e.noFx.length ? ` without the prices in ${esc(e.noFx.join(' and '))}` : ''}</th><td class="num">${rm(e.total)}</td></tr></tfoot></table>
      ${ck ? (slipsOf(x).length || e.check.ok && offBy(e.check) ? `<div class="qr-slips"><b>${esc(offWords(e.check))}</b>${slipsOf(x).map(k => `<p>${esc(k.say)}</p>`).join('')}</div>` : e.check.ok ? `<p class="qr-ok">✓ The same as the supplier’s own total ${rm(e.check.theirs)}${e.check.hidden ? ` with the hidden fees (${rm(e.check.hidden)})` : ''}${e.check.terms ? ` — plus ${rm(e.check.terms)} of charges written only in their terms, counted here` : ''}</p>` : `<p class="qr-bad">The supplier’s own total is ${rm(e.check.theirs)} — check the fees against the quotation</p>`) : ''}
      ${(x.excludes || []).length ? `<p class="qr-excl"><b>Not included</b> ${esc(x.excludes.join(' · '))}</p>` : ''}</div>`;
  }
  /* 1D41 · fees that are not needed for now (asked): put away with one click and shown again with another. A hidden fee stays with the
     quotation, but it is in no total, no comparison and no job. */
  const placeOf = (x, l) => { let at = l.at != null && x.lines[l.at] && x.lines[l.at].type === l.type ? l.at : x.lines.indexOf(l); if (at < 0) at = x.lines.findIndex(y => y.type === l.type && y.rate === l.rate && y.uom === l.uom && (y.section || '') === (l.section || '')); if (at < 0) return -1;
    for (const h of [...(x.hiddenLines || [])].sort((a, b) => a.at - b.at)) if (h.at <= at) at++; return at; };
  function hideBtn(v, l) { const x = recOf1(v); if (!canEdit() || !x || S.form || (x.lines || []).length < 2) return ''; const at = placeOf(x, l);
    return at < 0 ? '' : `<button type="button" class="qr-hide" data-qhide="${at}"${S.busy === 'hide' ? ' disabled' : ''} title="Not needed for now: out of the total, the comparison and new jobs. It can be shown again" aria-label="Hide ${esc(l.type)}">Hide</button>${delBtn(x, l, at)}`; }
  /* 1D57 (asked) · a fee that should have been replaced, or is wrong: deleted from its quotation; it stands under the fees, to put back */
  function delBtn(x, l, at) {
    const on = S.delFee && S.delFee.id === x.id && S.delFee.at === at;
    return on ? `<span class="qr-delq" role="group" aria-label="Delete ${esc(l.type)}?"><b>${at === 'all' ? `It is the only price of ${esc(x.recordNo)}. Delete the quotation?` : 'Delete this fee?'}</b><button type="button" class="qr-hide yes" data-qdel="yes" data-id="${esc(x.id)}" data-at="${at}"${S.busy ? ' disabled' : ''}>Yes, delete</button><button type="button" class="qr-hide" data-qdel="no">No</button></span>` : `<button type="button" class="qr-hide del" data-qdel="ask" data-id="${esc(x.id)}" data-at="${at}" title="Take this fee out of the quotation. It can be put back" aria-label="Delete ${esc(l.type)}">Delete</button>`;
  }
  async function delFee(d) {
    const y0 = window.scrollY, back = s => { render(); window.scrollTo(0, y0); if (s) host.querySelector(s)?.focus({ preventScroll: true }); };
    if (d.qdel === 'ask') { S.delFee = { id: d.id, at: d.at === 'all' ? 'all' : +d.at }; return back('[data-qdel="yes"]'); }
    if (d.qdel === 'no') { S.delFee = null; return back(); }
    const x = S.list.find(r => r.id === d.id); if (!x || S.busy) return; S.busy = 'delfee';
    try { if (d.at === 'all') { await api(`/api/quote-records/${encodeURIComponent(x.id)}/delete`, { body: {} }); S.busy = ''; S.delFee = null; await refresh(true); back(); toast(`✓ ${esc(x.recordNo)} is deleted. It is under the list, to put back`, 'good'); return; }
      const r = await api(`/api/quote-records/${encodeURIComponent(x.id)}/deletefee`, { body: { at: [+d.at], rev: x.rev || 0 } }), g = (r.record.replacedLines || [])[0] || {}; S.busy = ''; S.delFee = null; if (S.cur && S.cur.id === x.id) S.load = ''; await refresh(true); back(); toast(`✓ ${esc(g.type || 'The fee')} is deleted. ${S.cur ? 'It is under the fees, to put back' : `Open ${esc(x.recordNo)} to put it back`}`, 'good'); }
    catch (e) { S.busy = ''; S.delFee = null; await refresh(true); back(); toast(esc(e.message), 'bad'); }
  }
  function hiddenHtml(x) {
    const H = x.hiddenLines || []; if (!H.length) return '';
    return `<section class="qr-hidden" aria-label="Hidden fees"><div class="qr-hidden-h"><button type="button" class="qr-btn ghost sm" data-qa="hidden" aria-expanded="${!!S.hidOpen}">${S.hidOpen ? '▾' : '▸'} ${UI.count(H.length, 'hidden fee')}</button><small>not in the total, the comparison or a new job</small>${canEdit() && H.length > 1 ? `<button type="button" class="qr-btn sm" data-qshow="all">Show all</button>` : ''}</div>
      ${S.hidOpen ? `<ul>${H.map(l => `<li><span>${esc(l.type)}${l.note ? `<small>${esc(l.note)}</small>` : ''}</span><b>${l.rate ? esc(rmRate(l.rate, l.currency || 'MYR')) + ' <small>per ' + esc(perW(l.uom)) + '</small>' : esc(C().condWord(l.cond))}</b>${canEdit() ? `<button type="button" class="qr-btn sm" data-qshow="${l.at}" aria-label="Show ${esc(l.type)} again">Show</button>` : ''}</li>`).join('')}</ul>` : ''}</section>`;
  }
  async function setHidden(at, away) {
    const x = S.cur; if (!x || S.busy) return; S.busy = 'hide';
    try { const r = await api(`/api/quote-records/${encodeURIComponent(x.id)}/${away ? 'hide' : 'show'}`, { body: { at, rev: x.rev || 0 } }); S.cur = r.record; S.list = S.list.map(y => y.id === x.id ? { ...y, ...r.record } : y); if (!(r.record.hiddenLines || []).length) S.hidOpen = false; toast(away ? 'Hidden. It is under the fees, to show again' : 'Shown again', 'good'); }
    catch (e) { toast(esc(e.message), 'bad'); if (e.status === 409) { S.busy = ''; await refresh(); return; } }
    S.busy = ''; render();
  }
  /* 1D41 · the supplier's own file (asked): every quotation has it one click away */
  const docUrl = (x, f) => `${window.BM_BASE || ''}/api/quote-records/files/record/${encodeURIComponent(paperId(x.id))}/${f.sha}`;
  function docHtml(x) {
    const F = x.files || [], [one, ...more] = F;
    if (!one) return canEdit() ? `<label class="qr-btn sm qr-docadd" title="${(x.source || {}).name ? 'The file of this quotation was not kept: it was scanned before files were. Choose it once more to keep it here' : 'Keep the supplier’s file with this quotation'}"><input type="file" data-qdocadd accept="${ACCEPT}">${S.busy === 'doc' ? 'Keeping the file…' : 'Add the document'}</label>` : '';
    return `<a class="qr-btn sm qr-doc" href="${esc(docUrl(x, one))}" target="_blank" rel="noopener" title="${esc(one.name)}, kept ${esc(day(localDay(one.at)))}">View document</a>${more.length ? `<details class="qr-docs"><summary>${more.length} earlier</summary><ul>${more.map(f => `<li><a href="${esc(docUrl(x, f))}" target="_blank" rel="noopener">${esc(f.name)}</a> <small>${esc(day(localDay(f.at)))}</small></li>`).join('')}</ul></details>` : ''}`;
  }
  /** the file goes up after the quotation is saved: a quotation is never lost because its file could not be kept */
  async function keepDoc(id, file, kind = 'record') {
    if (!file || !id) return null;
    try { const r = await fetch(`${window.BM_BASE || ''}/api/quote-records/files/${kind}/${encodeURIComponent(id)}`, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/octet-stream', 'X-Original-Filename': encodeURIComponent(file.name), 'X-BM-CSRF': window.BM_CSRF || '' }, body: await file.arrayBuffer() });
      const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'the server did not take it'); said(); return d.files; }
    catch (e) { toast(`The quotation is saved. Its file could not be kept: ${esc(e.message)}. Open the quotation and add the document again`, 'bad'); return null; }
  }
  window.BMQuoteFiles = { keep: keepDoc };
  /* 1D41 (asked): the supplier's arithmetic is not taken over. What it multiplied, taxed or added wrong is worked out again; this is what it says about it */
  const offBy = ck => !ck.hidden && !ck.terms && Math.abs(ck.diff) > .055;
  const offWords = ck => `Their paper says ${rm(ck.theirs)}, ${rm(Math.abs(ck.diff))} ${ck.diff < 0 ? 'more' : 'less'} than its own prices come to. ${rm(ck.mine)} is worked out again here.`;
  /** the mistakes of the paper that still stand: the price they are about is still in it */
  const slipsOf = x => (x.slips || []).filter(k => k && k.say && (!k.rate || (x.lines || []).some(l => Number(l.rate) === Number(k.rate))));
  /** 1C85 · what the quotation comes to for the cargo, at a glance, and whether it is the same as their own total */
  function heroHtml(x, cargo) {
    const calc = C(); if (!calc) return ''; const e = calc.estimate(x, cargo); if (!e || !(e.total > 0) && !e.noFx.length) return '';
    // 1C85 (5): no comparison sentence here (asked) — the other suppliers are compared in the table further down
    const ck = e.check && ownCargo(recOf1(x)) ? (slipsOf(x).length || e.check.ok && offBy(e.check) ? `<span class="qr-hck warn">Their paper says ${rm(e.check.theirs)}</span>` : e.check.ok ? `<span class="qr-hck ok">✓ Same as their own total${e.check.hidden ? ' with the hidden fees' : ''}${e.check.terms ? ' + ' + rm(e.check.terms) + ' in their terms' : ''}</span>` : `<span class="qr-hck bad">Their own total is ${rm(e.check.theirs)} — check</span>`) : '';
    const open = (x.lines || []).filter(isOpen).length;
    return `<div class="qr-hero"><div class="qr-hmain"><span class="qr-hlab">Comes to</span><b class="qr-hamt">${e.noFx.length ? 'No total yet' : rm(e.total)}</b>
      <span class="qr-hsub">for ${esc(forWords(cargo, loadOn(recOf1(x))) || (isBox(loadOn(recOf1(x))) ? 'one container' : 'one shipment'))}${e.sst ? ', fees ' + rm(e.fees) + ' and SST ' + rm(e.sst) : ''}${open ? `, ${open} more only if incurred` : ''}</span></div>
      <div class="qr-hside">${e.noFx.length ? `<span class="qr-hck bad">${canEdit() ? 'Click Edit and type the exchange rate:' : 'Not typed yet:'} ${esc(BMCur.ask(e.noFx[0]))}</span>` : ck}</div></div>`;
  }
  /** the size a fee of a quotation is for, in words: "20ft, 40HC"; "Lorry 10T" when the quotation is by road; '' when it says none */
  const sizeWord = (l, x) => { const c = C(); if (!c || !c.boxesOf) return ''; const f = famOf(loads1(x)[0]), v = isVehicle(f) && (f === 'LORRY' && c.lorryOf ? c.lorryOf(l.type) || c.lorryOf(l.section) : c.vehicleOf(l, f)); if (v) return loadName(f + ' ' + v);      // 1D53: "40ft side loader" of a haulier is a lorry, not a 40ft container
    return c.boxesOf(l).map(k => loadName(k === '40' || k === '40GP' ? '40FT' : k)).join(', '); };
  /** 1D19 · the message that asks the supplier for new rates: written from the quotation, changed as you like, sent from
   *  WhatsApp or your own mail program (nothing is sent from here) */
  function askWords(x) {
    return window.BMQuoteData.askText({ ref: x.quoteRef, route: `${x.origin} → ${x.destination}`, what: [x.mode, x.term].filter(Boolean).join(', '), until: x.validUntil, ended: x.state === 'Expired',
      lines: (x.lines || []).filter(l => l.cond !== 'incl' && (!l.alt || !!sizeWord(l, x)) && !(Number(l.rate) < 0)).map(l => { const pc = String(l.uom || '').toUpperCase() === '%';
        return { name: l.type + (pc && l.rate ? ` (now ${+l.rate} %)` : ''), rate: pc ? 0 : Number(l.rate) || 0, per: perW(l.uom), cur: l.currency || 'MYR' }; }), cargo: cargoLine(x) });
  }
  /** 1D30 · the same shipment for Price Requests: the route, what is shipped, and the fees of the quotation in its own words */
  function askFill(x, supplier, k) {
    const v = viewOf(x, k), one = supplier ? shownFees(v) : null, box = isBox(k), barge = famOf(k) === 'BARGE', road = isVehicle(k) && !barge, cg = x.cargo || {};
    const o = { origin: x.origin, destination: x.destination, originGeo: x.originGeo || null, destinationGeo: x.destinationGeo || null, direction: wayFor(x, routeOf(x)), project: supplier ? x.project || '' : '', suppliers: supplier ? [supplier] : [],
      mode: box ? 'FCL' : barge ? 'Conventional' : road ? 'Land' : /^(LCL|Air|Conventional)$/.test(x.mode || '') ? x.mode : k === 'LCL' ? 'LCL' : 'FCL', cbm: box ? '' : String(cg.cbm || ''), kg: box ? '' : String(cg.kg || ''), vehicle: road ? loadName(k).replace(/^Lorry(?:\s+(?=\d)|$)/, '') : '' };
    if (box) o.size = ({ '40': '40FT', '40GP': '40FT', '20': '20FT', '20GP': '20FT' })[k] || k;
    if (one && one.length) o.fees = one;
    return o;
  }
  /** the fees of a quotation as they are asked for again: each once, without its size, per what it was charged */
  function shownFees(v) {
    const U = { LOT: 'SHPT', UNIT: 'SHPT', TXN: 'SHPT' }, seen = new Set(), out = [];
    for (const l of v.lines || []) { const n = (plain(l) || l.type || '').trim(), u = C().unitOf(l); if (!n || u === '%' || Number(l.rate) < 0 || seen.has(n.toUpperCase())) continue; seen.add(n.toUpperCase()); out.push({ name: n, per: U[u] || (/^(CONT|W\/M|CBM|KG|TON|BL|SET|SHPT|TRIP|DAY|HOUR)$/.test(u) ? u : 'SHPT'), on: true, own: true, hand: true }); }
    return out.slice(0, 40);
  }
  function askHtml(x) {
    if (!window.BMQuoteData) return ''; const t = S.askTx && S.askTx.id === x.id ? S.askTx.text : askWords(x);
    return `<section class="qr-ask" aria-label="Ask ${esc(x.supplier)} for new rates"><div class="qr-askh"><b>Ask ${esc(x.supplier)} for new rates</b><button type="button" class="qr-btn ghost sm" data-qa="askclose">Close</button></div>
      <textarea data-qasktx rows="${Math.min(18, t.split('\n').length + 1)}" aria-label="The message">${esc(t)}</textarea>
      <div class="qr-askb"><button type="button" class="qr-btn primary" data-qasksend="wa">WhatsApp</button><button type="button" class="qr-btn" data-qasksend="mail">E-mail</button><button type="button" class="qr-btn" data-qasksend="copy">Copy</button>${window.BMLorryView && BMLorryView.asked ? `<button type="button" class="qr-btn" data-qasklink="${esc(x.id)}" title="The supplier types its new prices in a short form, without an account">Ask with a link</button>` : ''}<small>Change the words as you like. When the new quotation arrives: Replace with a new quotation.</small></div></section>`;
  }
  /** the cargo the fees are worked out for: only what a fee goes by (CBM, kg, trips, containers) */
  function calcHtml(x, v, cargo) {
    const U = new Set((v.lines || []).map(l => C() ? C().unitOf(l) : '')), F = [['cbm', 'CBM', 'Volume (CBM)', U.has('CBM') || U.has('W/M')], ['kg', 'kg', 'Weight (kg)', U.has('KG') || U.has('TON') || U.has('W/M')], ['conts', 'container(s)', 'Containers', U.has('CONT')], ['trips', 'trip(s)', 'Trips', U.has('TRIP')]].filter(f => f[3]);
    return !F.length || String(v.load || '').includes('+') ? '' : `<div class="qr-calc" role="group" aria-label="What it comes to for another cargo"><span>Quantity</span>${F.map(([k, w, t]) => `<label><input data-qcalc="${k}" value="${esc(cargo[k] ?? (/conts|trips/.test(k) ? 1 : ''))}" inputmode="${/conts|trips/.test(k) ? 'numeric' : 'decimal'}" placeholder="—" aria-label="${t}"> ${w}</label>`).join('')}<span id="qrCalcEnd">${calcEnd(x)}</span></div>`;
  }
  const calcEnd = x => ownCargo(x) ? '<small>as quoted. Change it to see what another quantity comes to</small>' : '<button type="button" class="qr-btn ghost sm" data-qa="calcreset">As quoted</button>';
  function detailHtml(x) {
    // 1C85: quote records are not reviewed any more (the Review block is gone)
    const back = S.back && window.BMRequestView && BMRequestView.openRequest ? `<button type="button" class="qr-btn sm qr-back" data-qa="back">← Back to ${esc(S.back.no || 'the request')} — it compares this record now</button>` : '';
    const k = loadOn(x), v = viewOf(x, k), many = loads1(x).length > 1, cargo = cargoOn(x);   // 1D22: one load of the quotation at a time
    const fact = (t, v) => v ? `<div><dt>${t}</dt><dd>${v}</dd></div>` : '';
    const ports = x.pol || x.pod ? `${esc(x.pol || '—')} <i aria-hidden="true">→</i> ${esc(x.pod || '—')}` : '';
    const cg = x.cargo || {};
    return `${back}<div class="qr-dhead"><div class="qr-dtitle"><span class="qr-no">${esc(x.recordNo)}</span><h3>${esc(x.supplier)}</h3><div class="qr-droute"><span>${esc(x.origin)}</span><i aria-hidden="true">→</i><span>${esc(x.destination)}</span>${x.project ? `<em>${esc(x.project)}</em>` : ''}</div>${x.copiedFrom && x.copiedFrom.recordNo ? `<p class="qr-used">Copy of ${esc(x.copiedFrom.recordNo)}${x.copiedFrom.project ? ` (${esc(pjName(x.copiedFrom.project))})` : ''}</p>` : ''}${(x.alsoFor || []).length ? `<p class="qr-used">Also for ${x.alsoFor.map(n => `<b>${esc(pjName(n))}</b>${canEdit() ? ` <button type="button" class="qr-unlink" data-qshareoff="${esc(n)}" aria-label="${esc(pjName(n))}: take it off">Remove</button>` : ''}`).join(', ')}</p>` : ''}${(x.usedFor || []).length ? `<p class="qr-used">Used in ${esc(x.usedFor.slice(0, 6).map(u => u.job + (u.project ? ` (${pjName(u.project)})` : '')).join(', '))}${x.usedFor.length > 6 ? ` and ${x.usedFor.length - 6} more` : ''}</p>` : ''}</div>
      <div class="qr-dside">${pill(x, true)}<span class="qr-dgo">${docHtml(x)}${canEdit() && askable(x) && window.BMQuoteData ? `<button type="button" class="qr-btn sm" data-qask="${esc(x.id)}" aria-expanded="${S.ask === x.id}">Ask for new rates</button>` : ''}${canJob() && x.state === 'Valid' ? `<button type="button" class="qr-btn sm" data-qjob="${esc(x.id)}" title="Jobs › Start a job, with this route filled in and its quotations to pick from">Start a job</button>` : ''}${canEdit() && x.project ? shareBtn('rec|' + x.id, [x.id]).replace('ql-btn sm', 'qr-btn sm') : ''}</span></div></div>
      ${shareHtml('rec|' + x.id)}
      ${twinHtml(x)}${S.ask === x.id ? askHtml(x) : ''}
      ${recTiles(x)}<div class="qr-dtop"><div id="qrHero">${heroHtml(v, cargo)}</div>${validityHtml(x)}</div>
      <dl class="qr-facts qr-ship">${fact('Supplier quotation no.', esc(x.quoteRef || 'not written'))}${fact('Quotation date', x.quoteDate ? day(x.quoteDate) : 'not written')}${fact('Mode', esc(modeOf(x)))}${fact('Term', esc(x.term || ''))}${fact('Ports', ports)}${fact('Consignee / site', esc(x.consignee || ''))}${fact('Cargo quoted', esc(cargoLine(x) || cg.text || ''))}${fact('Contact', esc(x.contact || ''))}${fact('Payment', esc(x.payment || ''))}${fact('Scanned file', (x.source || {}).name ? esc(x.source.name + (x.source.ai ? ' · read by AI' : '')) : '')}${fact('Added', [esc(x.createdBy || ''), day(localDay(x.createdAt))].filter(Boolean).join(' · '))}${x.replacedAt ? fact('Replaced', [esc(x.updatedBy || ''), day(localDay(x.replacedAt))].filter(Boolean).join(' · ')) : ''}</dl>
      <h4 class="qr-subh">Fees${many ? ` for ${esc(k === 'LCL' || k.includes('+') ? loadName(k) : 'a ' + loadName(k, true).replace(/^[A-Z](?=[a-z])/, w => w.toLowerCase()))}` : ''} <small>${UI.count((v.lines || []).length, 'fee')} in ${esc(curWords(v.lines || []))}${Number(x.sstPercent) ? ', SST ' + esc(x.sstPercent) + '% on the ones marked' : ''}</small></h4>
      ${calcHtml(x, v, cargo)}
      <div id="qrFees">${feesTable(v, cargo)}</div>
      ${swappedHtml(x)}
      ${hiddenHtml(x)}
      ${x.notes ? `<p class="qr-notes">${esc(x.notes)}</p>` : ''}${x.terms ? `<details class="qr-terms"><summary>The supplier’s terms</summary><p>${esc(x.terms)}</p></details>` : ''}
      <div id="qrCmp">${compareHtml(x)}</div>
      ${historyHtml(x)}
      ${S.delAsk === x.id ? `<div class="qr-delask" role="alertdialog" aria-labelledby="qrDelT"><b id="qrDelT">Delete ${esc(x.recordNo)}?</b><span>${esc(x.supplier)} · ${esc(x.origin)} → ${esc(x.destination)} — deleted by mistake, it can be put back for 2 days, under the list of Quote Data. Jobs that took a rate from it keep their rates. To stop offering it but keep it, use Withdraw.${delFor(x).length > 1 ? ` <b>It serves ${esc(delFor(x).join(' and '))}: choose which one to delete it for.</b>` : ''}</span><div class="qr-dacts"><button type="button" class="qr-btn" data-qa="delno">Keep it</button>${delFor(x).length > 1 ? delFor(x).map(n => `<button type="button" class="qr-btn danger" data-qa="delyes" data-sec="${esc(n)}" ${S.busy === 'del' ? 'disabled' : ''}>Delete for ${esc(n)} only</button>`).join('') : ''}<button type="button" class="qr-btn primary danger" data-qa="delyes" ${S.busy === 'del' ? 'disabled' : ''}>${S.busy === 'del' ? 'Deleting…' : delFor(x).length > 1 ? 'Delete for all' : 'Delete'}</button></div></div>` : ''}`;
  }
  // dates written in a quotation: 2026-12-31, 31/12/2026 (day first, as in Malaysia), 31 Dec 2026, Dec 31, 2026
  const MON = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
  function ymd(y, mo, d) { if (y < 100) y += 2000; if (!(y > 1990 && y < 2100 && mo >= 1 && mo <= 12 && d >= 1 && d <= 31)) return ''; const t = new Date(Date.UTC(y, mo - 1, d)); return t.getUTCMonth() === mo - 1 ? t.toISOString().slice(0, 10) : ''; }
  function isoDate(v) {
    const s = String(v || ''); let m;
    if ((m = /\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b/.exec(s))) return ymd(+m[1], +m[2], +m[3]);
    if ((m = /\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b/.exec(s))) return ymd(+m[3], +m[2], +m[1]);
    if ((m = /\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]*([a-z]{3,9})\.?[\s\-/.,]*(\d{4}|\d{2})\b/i.exec(s)) && MON[m[2].slice(0, 3).toLowerCase()]) return ymd(+m[3], MON[m[2].slice(0, 3).toLowerCase()], +m[1]);
    if ((m = /\b([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b/i.exec(s)) && MON[m[1].slice(0, 3).toLowerCase()]) return ymd(+m[3], MON[m[1].slice(0, 3).toLowerCase()], +m[2]);
    return '';
  }
  // "valid until 31/03/2027", "validity: 30 days", "valid for 1 month" (counted from the quotation date)
  function validTo(v, base) {
    const s = String(v || ''); const d = isoDate(s); if (d) return d;
    const m = /(\d{1,3})\s*(days?|weeks?|months?)\b/i.exec(s); if (!m || !base) return '';
    const t = new Date(base + 'T00:00:00Z'); if (isNaN(t)) return ''; const n = +m[1], u = m[2].toLowerCase();
    if (u.startsWith('day')) t.setUTCDate(t.getUTCDate() + n); else if (u.startsWith('week')) t.setUTCDate(t.getUTCDate() + 7 * n); else { const day = t.getUTCDate(); t.setUTCDate(1); t.setUTCMonth(t.getUTCMonth() + n); t.setUTCDate(Math.min(day, new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate())); }
    return t.toISOString().slice(0, 10);
  }
  window.BMQuoteRecordDates = { isoDate, validTo };
  /* ── 1C85 · the form, as forwarders write their quotations: who quotes, the route and the shipment, the scan, the cargo
     it was quoted for and their own total, then the fees under their headings — each a rate per unit, a minimum, SST,
     always / if incurred / at cost / to be advised, or an alternative. A live check: what the fees come to against the
     supplier's own total. ── */
  const C = () => window.BMQuoteCalc;
  const UNITS = ['W/M', 'CBM', 'KG', 'TON', 'BL', 'SET', 'SHPT', 'TRIP', 'CONT', 'DAY', 'HOUR', 'LOT', 'UNIT', 'TXN', '%'];
  const MODES = ['LCL', 'FCL', 'Land', 'Air', 'Conventional', 'Courier', 'Other'];
  const SECTIONS = ['Ocean freight', 'Origin charges', 'Destination charges', 'Local charges at Port Klang', 'Import handling at Port Klang', 'Delivery', 'Haulage', 'Incidental charges (only when applicable)', 'Charges'];
  // 1D29: a new fee starts with the unit of its mode (it was per W/M for a container too)
  const unitOf = mode => ({ FCL: 'CONT', LCL: 'W/M', Air: 'KG', Land: 'TRIP' }[mode] || 'SHPT');
  const blankLine = (sec, mode) => ({ section: sec || '', type: '', rate: '', uom: unitOf(mode), min: '', currency: 'MYR', fx: '', sst: false, cond: '', alt: false, note: '', qty: '', kind: '', incl: '', pctOf: '', load: '' });
  /** 1D22 · which load a fee is for, as its name, its unit or its heading says */
  const autoLoad = l => { const c = C(), b = c && c.boxesOf ? c.boxesOf({ ...l, load: '' }) : []; return b.length ? b.map(k => loadName(k === '40' || k === '40GP' ? '40FT' : k)).join(', ') : /\blcl\b/i.test(`${l.type || ''} ${l.section || ''}`) ? 'LCL' : 'every load'; };
  const FORS = () => [['ALL', 'Every load'], ...(C() ? C().LOADS : []).filter(([k]) => k === 'LCL' || isBox(k) && k !== 'CONT').map(([k]) => [k, loadName(k)])];
  // 1C87: the quantity priced, the kind of fee (blank: from its name), the fees a price includes, what a percentage is of
  const formLines = lines => (lines || []).map(l => ({ ...blankLine(l.section), ...l, rate: l.rate == null ? '' : String(l.rate), min: l.min == null ? '' : String(l.min), fx: l.fx == null ? '' : BMCur.shown(l.currency, l.fx), currency: l.currency || 'MYR', uom: l.uom || 'TRIP',
    qty: l.qty == null ? '' : String(l.qty), kind: l.kind || '', incl: Array.isArray(l.incl) ? l.incl.join(', ') : String(l.incl || ''), pctOf: l.pctOf || '' }));
  const COUNTED_U = /^(TRIP|CONT|UNIT|SET|BL|SHPT|DAY|HOUR|LOT|TXN)$/;
  const inclList = v => (Array.isArray(v) ? v : String(v || '').split(/[,;\n]+/)).map(x => String(x).trim()).filter(Boolean).slice(0, 12);
  /** 1D19 · what a fee's second line says, in a few words (shown while it is folded); real: it is an alternative of one load, not the price of
   *  another; boxed: the box says which load it is for */
  function moreWords(l, real = true, boxed) {
    const w = [];
    if (l.load && !boxed) w.push('for ' + (l.load === 'ALL' ? 'every load' : loadName(l.load))); if (l.min) w.push('min ' + l.min); if (l.currency && l.currency !== 'MYR' && boxed !== 'fx') w.push(l.fx ? BMCur.words(l.currency, BMCur.toFx(l.currency, l.fx)) : l.currency);
    if (l.cond) w.push({ if: 'if incurred', cost: 'at cost', tba: 'to be advised', incl: 'included' }[l.cond] || ''); if (l.alt && real) w.push('alternative');
    if (l.kind && !boxed && C()) w.push((C().BUCKETS.find(b => b[0] === l.kind) || ['', ''])[1]); if (inclList(l.incl).length) w.push('includes ' + inclList(l.incl).join(', ')); if (l.note) w.push(l.note);
    return w.filter(Boolean).join(' · ');
  }
  /** 1D24 · the quantity of a fee, on its line: how many the paper charges; for a fee per CBM, W/M or kg it is the cargo (step 4). Then
   *  what the line comes to */
  const formCargo = f => { const v = k => { const x = parseFloat(String((f.cargo || {})[k] ?? '').replace(/,/g, '')); return x > 0 ? x : null; }; return { cbm: v('cbm'), kg: v('kg'), own: true }; };
  const calcLine = l => { const v = x => { const y = parseFloat(String(x ?? '').replace(/,/g, '')); return isFinite(y) ? y : null; }; return { ...l, rate: v(l.rate), qty: v(l.qty), min: v(l.min), fx: BMCur.toFx(l.currency, l.fx) }; };
  function lineSays(l, f) {
    const x = calcLine(l), c = formCargo(f), u = C() ? C().unitOf(x) : '', q = C() ? C().qty(x, c) : null, a = C() && !l.cond && !l.alt && u !== '%' ? C().amount(x, c) : null;
    return { q: q == null || u === '%' ? '' : String(+q.toFixed(3)), a: a == null ? '' : rm(a), low: a != null && x.min && x.rate * q * (l.currency && l.currency !== 'MYR' ? x.fx || 0 : 1) < a - .005 };
  }
  function qtyBox(l, i, u) {
    const f = S.form || {}, s = lineSays(l, f), cnt = COUNTED_U.test(u);   // 1D25: a box on every fee, whatever it is charged per; empty: the cargo of step 4
    return `<span class="qr-fee-qty">${u === '%' ? '' : `<label title="${cnt ? 'How many the quotation charges, e.g. 2 for “2 x 40HC”' : `How many ${esc(C() ? C().unitWord(u) : u)} the quotation charges. It follows ${/^(KG|TON)$/.test(u) ? 'the weight' : 'the volume'} in step 4 until you type another`}">Qty<input data-lf="qty"${cnt ? '' : ` data-fq="${i}"`} value="${esc(l.qty || '')}" inputmode="decimal" placeholder="${cnt ? '1' : esc(s.q || '1')}" autocomplete="off" aria-label="Quantity, fee ${i + 1}"></label>`}</span><output class="qr-fee-amt" data-fa="${i}"${s.low ? ' title="The minimum charge"' : ''}>${esc(s.a)}</output>`;
  }
  /** the quantity and the amount of every line follow what is typed */
  function sayLines(f) { host.querySelectorAll('[data-fa]').forEach(o => { const i = +o.dataset.fa, l = f.lines[i]; if (!l) return; const s = lineSays(l, f), q = host.querySelector(`[data-fq="${i}"]`); o.textContent = s.a; o.title = s.low ? 'The minimum charge' : ''; if (q && !String(l.qty || '').trim()) q.placeholder = s.q || '1'; }); host.querySelectorAll('[data-bq]').forEach(e => { const l = f.lines[+e.dataset.bq]; e.textContent = l && Number(l.qty) > 1 ? ` × ${l.qty}` : ''; }); }
  /** 1D24 · how many containers (or lorry trips) of each load the quotation is for: typed once in step 4, every fee charged per container
   *  or per trip follows. For a paper with a price for each size: the number of each size it ships */
  function countsOf(f) {
    if (!C() || !C().linesFor) return []; const N = inPlace(f), all = C().loads(N).filter(k => isBox(k) || isVehicle(k));
    return all.map(k => { const L = (C().linesFor(N, k) || []).filter(({ l }) => perOne(l)); return { k, at: L.map(x => x.i), one: L.filter(({ l }) => all.length < 2 || C().boxesOf(l).length || C().vehicleOf(l)).map(x => x.i) }; }).filter(x => x.at.length);
  }
  const perOne = l => { const u = C().unitOf(l); return u === 'CONT' || u === 'TRIP' || C().perBox(l); };
  function countsHtml(f) {
    const L = countsOf(f); if (!L.length) return '';
    return L.map(({ k, one, at }) => { const n = Math.max(0, ...(one.length ? one : at).map(i => Number(f.lines[i].qty) || 0)); return `<label class="qr-f"><span>${L.length > 1 || isVehicle(k) && k !== famOf(k) ? `${esc(loadName(k))}, how many` : isBox(k) ? `Containers${k === 'CONT' ? '' : ` (${esc(loadName(k))})`}` : 'Trips'}</span><input data-fcount="${esc(k)}" value="${n > 0 ? esc(+n.toFixed(2)) : ''}" inputmode="numeric" autocomplete="off" placeholder="1"></label>`; }).join('');
  }
  function setCounts(f) {
    const L = countsOf(f), n = {}; host.querySelectorAll('[data-fcount]').forEach(i => { const v = Math.round(parseFloat(i.value)); n[i.dataset.fcount] = v > 0 ? Math.min(v, 999) : 0; });
    const sum = new Map(); for (const { k, at } of L) for (const i of at) sum.set(i, (sum.get(i) || 0) + (n[k] || 0));
    for (const [i, v] of sum) { f.lines[i].qty = v > 1 ? String(v) : ''; const b = host.querySelector(`[data-ql="${i}"] [data-lf="qty"]`); if (b) b.value = f.lines[i].qty; }
  }
  function lineRow(l, i, real = true) {
    const opt = (v, t, cur) => `<option value="${esc(v)}"${v === cur ? ' selected' : ''}>${esc(t)}</option>`;
    const u = String(l.uom || 'TRIP').toUpperCase(); const units = UNITS.includes(u) ? UNITS : [u, ...UNITS];
    const allIn = /\ball[\s-]*in\b|inclusive|\bincl\b|including|door[\s-]*to[\s-]*door|package|lump\s*sum/i.test(l.type || '');
    const more = l.open != null ? l.open : !!(moreWords(l, real) || l.doubt || l.from === 'terms' || u === '%' || allIn);
    return `<div class="qr-fee${l.cond ? ' cond' : ''}${l.alt && real ? ' alt' : ''}" data-ql="${i}">
      <div class="qr-fee-a"><input data-lf="type" value="${esc(l.type)}" list="qrFees" placeholder="Fee — e.g. Ocean freight, BL fee, Delivery charges" aria-label="Fee ${i + 1}">
       <span class="qr-fee-rate"><input data-lf="rate"${l.doubt ? ' class="qr-doubted"' : ''} value="${esc(l.rate)}" inputmode="decimal" placeholder="${l.cond ? '—' : '0.00'}" aria-label="Rate ${i + 1}"><select data-lf="uom" aria-label="Per, fee ${i + 1}" title="${esc((C() && C().UNIT_HINT[u]) || '')}">${units.map(x => opt(x, 'per ' + (C() ? C().unitWord(x) : x), u) + (x === 'CONT' && bySize(S.form) ? opt('*', 'a price for each load: LCL, 20ft, 40ft, 40HC', u) : '')).join('')}</select></span>
       ${qtyBox(l, i, u)}
       <label class="qr-ck qr-fee-sst" title="SST is charged on this fee"><input type="checkbox" data-lf="sst" ${l.sst ? 'checked' : ''}>SST</label>
       <button type="button" class="qr-btn ghost sm qr-fee-more" data-qmorefee="${i}" aria-expanded="${more}" title="Minimum, currency, when it is charged, kind and note">${more ? 'Less' : 'More'}</button>
       <button type="button" class="qr-x" data-qrm="${i}" aria-label="Remove fee ${i + 1}">×</button></div>
      <small class="qr-fee-sum"${more || !moreWords(l, real) ? ' hidden' : ''}>${esc(moreWords(l, real))}</small>
      <div class="qr-fee-b"${more ? '' : ' hidden'}>${l.from === 'terms' ? '<span class="qr-tag soft qr-fromterms" title="Found in the supplier’s notes or terms, not in their table of fees">From the terms</span>' : ''}${l.doubt ? `<button type="button" class="qr-tag soft qr-doubt" data-qdoubt="${i}" title="Not read the same way twice. Click when you have checked it against the original">${l.unreadable && !l.rate ? 'Type the price' : 'Check' + (l.doubt.length ? ' — or ' + esc(l.doubt.join(' / ')) : '')}</button>` : ''}
       ${u === '%' ? `<label title="What the percentage is of">Of<select data-lf="pctOf" aria-label="Percentage of, fee ${i + 1}">${[['freight', 'the freight'], ['all', 'all the fees'], ['value', 'the cargo value']].map(([v, t]) => opt(v, t, l.pctOf || 'freight')).join('')}</select></label>`
         : ''}
       <label title="Minimum charge (amount)">Min<input data-lf="min" value="${esc(l.min)}" inputmode="decimal" placeholder="—" aria-label="Minimum, fee ${i + 1}"></label>
       <label>Cur<select data-lf="currency" aria-label="Currency, fee ${i + 1}">${BMCur.options(l.currency || 'MYR')}</select></label>
       ${(l.currency || 'MYR') !== 'MYR' ? `<label title="The exchange rate">${esc(BMCur.ask(l.currency))}<input data-lf="fx" value="${esc(l.fx)}" inputmode="decimal" placeholder="${esc(BMCur.eg(l.currency))}" aria-label="Exchange rate, fee ${i + 1}"></label>` : ''}
       <label>Charged<select data-lf="cond" aria-label="Charged, fee ${i + 1}">${[['', 'Always'], ['if', 'If incurred'], ['cost', 'At cost / as per receipt'], ['tba', 'To be advised'], ['incl', 'Included / free']].map(([v, t]) => opt(v, t, l.cond || '')).join('')}</select></label>
       <label class="qr-ck" title="An alternative to another fee (e.g. tailgate instead of the normal truck) — not counted"><input type="checkbox" data-lf="alt" ${l.alt ? 'checked' : ''}>Alternative</label>
       ${S.form && /^(Land|Air|Courier|Conventional)$/.test(S.form.mode || '') ? '' : `<label title="Which load this fee is for — Auto follows its name, its unit and its heading">For<select data-lf="load" aria-label="For, fee ${i + 1}">${opt('', 'Auto · ' + autoLoad(l), l.load || '')}${FORS().map(([v, t]) => opt(v, t, l.load || '')).join('')}</select></label>`}
       <label title="The kind of fee, for comparing quotations — Auto follows the fee’s name">Kind<select data-lf="kind" aria-label="Kind of fee ${i + 1}">${opt('', 'Auto · ' + (C() ? (C().BUCKETS.find(b => b[0] === C().bucketOf({ ...l, kind: '' })) || ['', ''])[1] : ''), l.kind || '')}${(C() ? C().BUCKETS : []).map(([v, t]) => opt(v, t, l.kind || '')).join('')}</select></label>
       ${inclList(l.incl).length || allIn ? `<label class="qr-fee-incl" title="The fees this price includes, e.g. THC, D/O, haulage — they show as Included when quotations are compared">Includes<input data-lf="incl" value="${esc(inclList(l.incl).join(', '))}" placeholder="e.g. THC, D/O, haulage" aria-label="Includes, fee ${i + 1}"></label>` : ''}
       ${(S.form && S.form.lines.length > 1) ? `<button type="button" class="qr-btn ghost sm" data-qfhide="${i}" title="Not needed for now: kept with the quotation, not counted">Hide this fee</button>` : ''}
       <input data-lf="note" class="qr-fee-note" value="${esc(l.note || '')}" placeholder="Note — e.g. per m3 or MT, whichever is higher" aria-label="Note, fee ${i + 1}"></div></div>`;
  }
  function feesHtml(f) {
    const groups = []; const at = new Map();
    f.lines.forEach((l, i) => { const k = String(l.section || '').trim(); if (!at.has(k)) { at.set(k, groups.length); groups.push({ name: k, idx: [] }); } groups[at.get(k)].idx.push(i); });
    const M = new Map(), N = inPlace(f), on = C() && C().together, T = on ? C().together(N) : [], K = loadsTyped(f, T), own = on ? C().extras(N) : new Set(f.lines.map((l, i) => i)); S._real = own; for (const t of T) t.at.forEach((i, j) => M.set(i, j ? null : t));   // 1D23
    const row = i => { const t = M.get(i), l = f.lines[i]; if (t) return manyRow(f, t, K, N); if (t === null) return ''; const s = l.split, one = s && f.lines.findIndex(x => x.split === s) === i;
      return (one ? `<div class="qr-fee-join"><span>${esc(plain(l) || 'This fee')}: a price for each load, one by one</span><button type="button" class="qr-btn ghost sm" data-fgjoin="${esc(s)}">Show on one line</button></div>` : '') + lineRow(l, i, own.has(i)); };
    return groups.map(g => `<section class="qr-fsec"><div class="qr-fsec-h"><input data-secname="${esc(g.name)}" value="${esc(g.name)}" list="qrSections" placeholder="Heading — e.g. Ocean freight, Destination charges" aria-label="Heading of these fees"><button type="button" class="qr-btn ghost sm" data-qa="addline" data-sec="${esc(g.name)}">+ Fee</button></div>
      ${g.idx.map(row).join('')}</section>`).join('');
  }
  /* ── 1D23 · one paper often has a price for LCL, a 20ft, a 40ft and a 40HC: "Ocean freight" stood in the form four times, "Terminal
     handling" four times … Such a fee is one line with a box for each load, as the paper prints it. In the record each price stays a fee of
     its own; "More" shows them one by one. A price typed in an empty box is a new one. ── */
  const bySize = f => !!f && !/^(Land|Air|Courier|Conventional)$/.test(f.mode || '');
  /** the form's fees each in its place, as the calculator takes them (recOfForm leaves the empty ones out) */
  const inPlace = f => ({ ...f, lines: f.lines.map(l => ({ ...l, alt: !!l.alt, cond: l.cond || '', load: l.load || '' })) });
  /** the fee's name without the load; '' when its name is only that ("20GP" under the heading Ocean freight) */
  const plain = l => { const t = String(l.type || '').trim(), w = C().feeName(l); return w === t && (C().boxes(t).length || /^\W*[lf]cl\W*$/i.test(t)) ? '' : w; };
  const sized = (name, k) => name ? `${name} (${loadName(k)})` : loadName(k);
  /** what the LCL prices of this quotation are per: W/M when its other ones are */
  const lclUnit = lines => (lines.find(l => String(l.rate || '').trim() && /^(CBM|W\/M)$/.test(l.uom) && !C().boxesOf(l).length) || { uom: 'CBM' }).uom;
  /** the boxes of the form: the loads its fees are for, and those added by hand */
  const loadsTyped = (f, T) => [...new Set([...T.flatMap(t => t.on.flat()), ...(T.length ? f.sizes || [] : [])])].sort((a, b) => loadAt(a) - loadAt(b));
  /** a box for one more load, on every fee that has them */
  const addLoad = f => { const T = C() && C().together ? C().together(inPlace(f)) : []; if (!T.length) return ''; const K = loadsTyped(f, T);
    return `<select class="qr-addload" data-qaddload aria-label="Add a price for another load"><option value="">+ Another load</option>${C().LOADS.filter(([k]) => (k === 'LCL' || isBox(k) && k !== 'CONT') && !K.includes(k)).map(([k]) => `<option value="${esc(k)}">${esc(loadName(k))}</option>`).join('')}</select>`; };
  function manyRow(f, t, K, rec) {
    const L = t.at.map(i => f.lines[i]), name = L.map(plain).find(Boolean) || '', at = t.at.join(), end = Math.max(...t.at), all = L.every(l => l.sst), lu = lclUnit(f.lines), put = (f.lines[end].boxes) || {}, say = name || 'Fee';
    for (const l of L) { l._t = l.type; l._b = plain(l); }
    const unit = (k, l) => { const u = l ? C().unitOf(l) : k === 'LCL' ? lu : 'CONT', w = [l && l.currency && l.currency !== 'MYR' ? l.currency : '', u === 'CONT' && k !== 'LCL' ? '' : 'per ' + C().unitWord(u)].filter(Boolean).join(' '); return w; };
    // "THC 40'" is the 40HC's too when that has no price of its own
    const as = k => { const x = K.length > 1 && (C().linesFor(rec, k) || []).find(o => t.at.includes(o.i)); return x ? 'as ' + loadName((t.on[t.at.indexOf(x.i)] || [''])[0]) : '–'; };
    const box = (k, i, l, n = 1) => { const on = l ? t.on[t.at.indexOf(i)] : [k], w = on.map(o => loadName(o)).join(', '), u = unit(k, l), lab = `<span>${esc(w)}${l ? `<em data-bq="${i}">${Number(l.qty) > 1 ? ` × ${esc(l.qty)}` : ''}</em>` : ''}${u ? ` <small>${esc(u)}</small>` : ''}</span>`, aria = ` aria-label="${esc(`${say}, ${w}${u ? ', ' + u : ''}`)}" autocomplete="off" inputmode="decimal"`;
      return l ? `<div class="qr-box" data-ql="${i}"${n > 1 ? ` style="--s:${n}"` : ''}><label>${lab}<input data-lf="rate"${l.doubt ? ' class="qr-doubted"' : ''} value="${esc(l.rate)}" placeholder="${l.cond && l.cond !== 'if' ? esc({ cost: 'at cost', tba: 'not yet', incl: 'included' }[l.cond] || '–') : '–'}"${aria}></label>${l.doubt ? `<button type="button" class="qr-tag soft qr-doubt" data-qdoubt="${i}" title="Not read the same way twice. Click when you have checked it against the original">${l.unreadable && !l.rate ? 'Type the price' : 'Check' + (l.doubt.length ? ', or ' + esc(l.doubt.join(' / ')) : '')}</button>` : ''}</div>`
        : `<div class="qr-box none"><label>${lab}<input data-gbox="${esc(k)}" value="${esc(put[k] || '')}" placeholder="${esc(as(k))}"${aria}></label></div>`; };
    // prices in another currency: what one of it is in RM, once for all of them
    const cur = [...new Set(L.map(l => l.currency || 'MYR'))].filter(c => c !== 'MYR'), fx = cur.length === 1 && new Set(L.filter(l => l.currency === cur[0]).map(l => String(l.fx || ''))).size === 1 ? L.find(l => l.currency === cur[0]).fx || '' : null;
    const cells = [], done = new Set(); if (fx != null) cells.push(`<div class="qr-box fx"><label><span>${esc(BMCur.ask(cur[0]))}</span><input data-gfx value="${esc(fx)}" inputmode="decimal" autocomplete="off" placeholder="${esc(BMCur.eg(cur[0]))}" aria-label="${esc(`${say}, ${BMCur.ask(cur[0])}`)}"></label></div>`);
    for (const k of K) { if (done.has(k)) continue; const j = t.on.findIndex(o => o.includes(k)); if (j < 0) { cells.push(box(k)); continue; } t.on[j].forEach(o => done.add(o)); cells.push(box(k, t.at[j], L[j], t.on[j].length)); }
    // what More says of each of them, once when it is the same for all
    const W = L.map((l, j) => [t.on[j].map(o => loadName(o)).join(', '), [moreWords(l, false, fx != null ? 'fx' : true), l.sst && !all ? 'SST' : '', l.from === 'terms' ? 'from the terms' : ''].filter(Boolean).join(' · ')]), same = W.every(w => w[1] === W[0][1]), words = same ? W[0][1] : W.filter(w => w[1]).map(w => (w[0] ? w[0] + ': ' : '') + w[1]).join('; ');
    return `<div class="qr-fee many${L.every(l => l.cond) ? ' cond' : ''}" data-fg="${at}"><div class="qr-many-a${K.length + (fx != null ? 1 : 0) > 5 ? ' long' : ''}" style="--n:${K.length + (fx != null ? 1 : 0)}">
      <input data-gname="${esc(name)}" value="${esc(name)}" list="qrFeeNames" autocomplete="off" placeholder="${esc(name ? 'Fee' : String(L[0].section || '').trim() || 'Fee, e.g. Ocean freight')}" aria-label="Fee, with a price for each load">
      <div class="qr-boxes">${cells.join('')}</div>
      <label class="qr-ck qr-fee-sst" title="SST is charged on this fee"><input type="checkbox" data-gsst data-was="${all}"${all ? ' checked' : ''}>SST</label>
      <button type="button" class="qr-btn ghost sm qr-fee-more" data-fgmore="${at}" title="One by one: minimum, currency, when it is charged, kind and note">More</button>
      <button type="button" class="qr-x" data-fgrm="${at}" aria-label="Remove ${esc(say)}, every price">×</button></div>
      ${words ? `<small class="qr-fee-sum">${esc(words)}</small>` : ''}</div>`;
  }
  /** the fee renamed, each price keeps the load it is for as it was written */
  const renamed = (l, now) => { const t = String(l._t || ''), b = l._b || ''; if (b && t.includes(b)) return now ? t.replace(b, () => now) : t.replace(b, '').replace(/^[\s([]+|[\s)\]]+$/g, '');
    const on = C().boxes(t).length ? (b ? C().sizesOf({ type: t }).map(k => loadName(k)).join(' / ') : t) : /\blcl\b/i.test(t) ? 'LCL' : ''; return now && on ? `${now} (${on})` : now || on; };
  /** the prices typed in empty boxes are fees of their own, right after the ones of the same name */
  function spread(lines, mode) {
    if (!lines.some(l => l.boxes)) return lines; const out = [], lu = lclUnit(lines), all = C().loads({ lines, mode }), has = (k, alt) => lines.some(l => !!l.alt === alt && C().sizesOf(l, all).includes(k)), shipped = lines.some(l => l.alt && C().sizesOf(l, all).length);
    for (const l of lines) { const b = l.boxes; if (!b) { out.push(l); continue; }
      const { boxes, _t, _b, ...own } = l, name = plain(l), held = l.many && !String(l.rate || '').trim() && !C().sizesOf(l, all).length;   // held: no price yet
      if (!held) out.push(own);
      for (const k of Object.keys(b).sort((x, y) => loadAt(x) - loadAt(y))) out.push({ ...blankLine(l.section), ...(held ? own : { currency: l.currency, fx: l.fx, sst: !!l.sst, cond: l.cond || '', kind: l.kind || '', from: '' }), type: sized(name, k), rate: b[k], uom: k === 'LCL' ? lu : 'CONT', load: '', many: true, alt: shipped && !has(k, false) }); }
    return out;
  }
  /** "a price for each load" chosen on a fee: its line gets the boxes; a price already typed stands in the box of the load it is for */
  function toMany(i, was) {
    const f = S.form, l = f.lines[i], n0 = f.mode === 'FCL' ? [] : ['LCL'], on = C().sizesOf(l, []);
    f.sizes = [...new Set([...(f.sizes || []), ...n0, '20FT', '40FT', '40HC'])]; l.many = true; l.split = ''; l.open = undefined; if (!on.length) l.qty = '';
    const k = on[0] || (/^(CBM|W\/M)$/.test(was) && f.mode === 'LCL' || was === 'CBM' ? 'LCL' : '20FT'); l.uom = k === 'LCL' ? (was === 'W/M' ? 'W/M' : 'CBM') : 'CONT';
    if (String(l.rate || '').trim() && !on.length) l.type = sized(plain(l), k);
    render(); const row = [...host.querySelectorAll('[data-fg]')].find(x => x.dataset.fg.split(',').includes(String(i))); if (!row) return;
    const nm = row.querySelector('[data-gname]'), i1 = nm.value.trim() ? row.querySelector(String(l.rate || '').trim() ? '[data-lf="rate"]' : '.qr-box input') : nm; if (i1) { i1.focus(); if (i1.select) i1.select(); }
  }
  function checkHtml(f) {
    if (!C()) return '';
    const rec = recOfForm(f), P = C().trips ? C().trips(rec) : [rec]; if (P.length > 1) return checkTrips(rec, P);
    const K = C().loads ? C().loads(rec) : []; if (K.length > 1) return checkLoads(rec, K);
    const e = C().estimate(rec, C().cargoOf(rec)); const ck = e.check;
    const n = rec.lines.filter(l => !l.cond && !l.alt).length, cond = rec.lines.filter(isOpen).length, alt = rec.lines.filter(l => l.alt).length, inc = rec.lines.filter(l => l.cond === 'incl').length;
    return `<div class="qr-check${ck ? (ck.ok ? ' ok' : ' bad') : ''}" role="status"><b>${n} fee${n === 1 ? ' comes' : 's come'} to ${rm(e.fees)}${e.sst ? ` + SST ${rm(e.sst)} = ${rm(e.total)}` : ''}</b>
      <span>for the cargo above${cond ? ` · ${cond} only if incurred / at cost` : ''}${inc ? ` · ${inc} included / free` : ''}${alt ? ` · ${alt} alternative${alt === 1 ? '' : 's'} not counted` : ''}</span>${noFx(rec)}
      ${ck ? (slipsOf(f).length || ck.ok && offBy(ck) ? `<span class="qr-warn">${esc(offWords(ck))}</span>` : ck.ok ? `<span class="qr-ok">✓ the same as their total ${rm(ck.theirs)}${ck.hidden ? ` with the hidden fees (${rm(ck.hidden)})` : ''}${ck.terms ? ` — plus ${rm(ck.terms)} of charges written only in their terms, counted here` : ''}</span>` : `<span class="qr-bad">Their total is ${rm(ck.theirs)} — ${ck.diff > 0 ? rm(ck.diff) + ' more' : rm(-ck.diff) + ' less'} here: check the rates, the units, SST or the cargo</span>`) : f._few ? '' : '<span>Type their total to check the reading</span>'}</div>`;
  }
  /** 1D23 · prices in another currency whose rate is not typed are in no total: said, not left out in silence */
  const noFx = rec => { const c = [...new Set(rec.lines.filter(l => l.currency && l.currency !== 'MYR' && Number(l.rate) && !(Number(l.fx) > 0) && (!l.cond || l.cond === 'if')).map(l => l.currency))]; return c.length ? `<span class="${rec.lines.some(l => c.includes(l.currency) && !l.cond && !l.alt) ? 'qr-bad' : 'qr-sub'}">${rec.lines.some(l => c.includes(l.currency) && !l.cond && !l.alt) ? 'Not counted yet' : 'Only if incurred, to see it in RM'}: the prices in ${esc(c.join(' and '))}. Type the exchange rate: ${esc(BMCur.ask(c[0]))}</span>` : ''; };
  /** 1D45 · a haulier's list with several places: what each lorry comes to, place by place */
  function checkTrips(rec, P) {
    const sum = (p, k) => { const v = k ? viewOf(p, k) : p; return (k ? esc(loadName(k)) + ' ' : '') + rm(C().estimate(v, C().cargoOf(v)).total); };
    const line = p => { const K = C().loads(p); return `<span><b>${esc([p.origin, p.destination].filter(Boolean).join(' \u2192 ') || 'This trip')}</b> ${(K.length ? K : ['']).map(k => sum(p, k)).join(', ')}</span>`; };
    return `<div class="qr-check" role="status"><b>Prices for ${P.length} trips</b>${P.map(line).join('')}<span>Each trip is compared on its own.</span>${noFx(rec)}</div>`;
  }
  /** 1D22 · a price for several loads: what the fees come to for each of them; their total is for one of them */
  function checkLoads(rec, K) {
    const all = C().shippedLoads(rec).join('+'), E = [...(all ? [all] : []), ...K].map(k => { const v = viewOf(rec, k); return { k, e: C().estimate(v, C().cargoOf(v)) }; }), qt = rec.quotedTotal || {}, t = qt.total != null ? qt.total : qt.before, mine = o => qt.total != null ? o.e.total : o.e.fees;
    const hit = t == null ? null : E.find(o => Math.abs(mine(o) - t) <= Math.max(1, t * .005));
    return `<div class="qr-check${t == null ? '' : hit ? ' ok' : ' bad'}" role="status"><b>${E.map(o => `${esc(loadName(o.k))} ${rm(o.e.total)}${o.k === 'LCL' ? ' for ' + esc(forWords(C().cargoOf(rec), 'LCL') || '1 CBM') : ''}`).join(', ')}</b><span>${all ? `One shipment of ${K.length} loads. Each is compared on its own too` : `This quotation has a price for ${K.length} loads: each is compared on its own`}</span>${noFx(rec)}
      ${t == null ? '' : hit ? `<span class="qr-ok">✓ ${esc(loadName(hit.k))} ${hit.k === all ? 'together come to' : 'is the same as'} their total ${rm(t)}</span>` : `<span class="qr-bad">Their total is ${rm(t)}: none of these comes to it. Check the rates, the units and which load each fee is for</span>`}</div>`;
  }
  /** the fees that are written; a box left empty beside the prices of the same fee is no price for that load (1D23) */
  function keptLines(f) {
    const L = spread(f.lines, f.mode).filter(l => String(l.type).trim() || String(l.rate).trim()), bare = i => !String(L[i].rate || '').trim() && !L[i].cond && !L[i].unreadable, drop = new Set();
    if (C() && C().together) for (const t of C().together(inPlace({ ...f, lines: L }))) if (t.at.some(i => !bare(i))) t.at.filter(bare).forEach(i => drop.add(i));
    return drop.size ? L.filter((l, i) => !drop.has(i)) : L;
  }
  /** the form as a record (numbers as numbers), for the live check and for saving */
  function recOfForm(f) {
    const num = v => { const x = parseFloat(String(v == null ? '' : v).replace(/,/g, '')); return isFinite(x) ? x : null; };
    const cargo = f.cargo || {}; const qt = f.quotedTotal || {};
    const out = { ...f, sstPercent: num(f.sstPercent) || 0, sstShare: null, cargo: { pkgs: cargo.pkgs || '', kg: num(cargo.kg), cbm: num(cargo.cbm), text: cargo.text || '' },
      quotedTotal: { before: num(qt.before), sst: num(qt.sst), total: num(qt.total) },
      excludes: inclList(f.excludes),
      lines: keptLines(f).map(({ open, many, split, boxes, _t, _b, ...l }) => { const u = String(l.uom || '').toUpperCase();
        return { ...l, rate: num(l.rate), min: num(l.min), fx: BMCur.toFx(l.currency, l.fx), sst: !!l.sst, alt: !!l.alt, cond: l.cond || '', qty: u !== '%' && num(l.qty) > 0 ? num(l.qty) : null,
          kind: l.kind || '', load: l.load || '', incl: inclList(l.incl), pctOf: u === '%' ? (l.pctOf || 'freight') : '' }; }) };
    // 1D41: their SST in RM, when it is not the % of every fee ticked: kept as the part of the price that carries it
    const amt = num(f.sstAmt); if (amt > 0 && out.sstPercent > 0 && C()) { const full = C().estimate(out, C().cargoOf(out)).sst; if (full > 0 && amt < full - .005) out.sstShare = +(amt / full).toFixed(9); }
    if (!out.sstShare) out.sstNote = '';
    out.slips = slipsOf(out);
    return out;
  }
  // 1C93 · someone else changed (or deleted) the record while this form was open: nothing was saved, what was typed
  // stays — keep theirs, or save mine over it (their figures stay in the record's edits)
  const whenTxt = v => { const t = new Date(v || ''); return isNaN(t) ? '' : t.toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }); };
  function staleHtml() {
    const c = S.stale; const w = whenTxt(c.at);
    if (c.gone) return `<div class="qr-changed" role="alert"><p><b>This quote record was deleted by someone else while you had it open.</b> Nothing was saved — your changes are still here.</p>
      <div class="qr-changed-acts"><button type="button" class="qr-btn primary" data-qa="gonenew">Save it as a new quote record</button></div></div>`;
    return `<div class="qr-changed" role="alert"><p><b>${esc(c.by || 'Someone else')} changed this quote record${w ? ' at ' + esc(w) : ''} while you had it open.</b> Nothing was saved — your changes are still here.</p>
      <div class="qr-changed-acts"><button type="button" class="qr-btn primary" data-qa="stalemine">Save mine over theirs</button><button type="button" class="qr-btn ghost" data-qa="staletheirs">Use their version (drop mine)</button></div></div>`;
  }
  /* ── 1D70 · what was read, beside the paper itself: the supplier, the trip, the validity, every price and what they come to in one look, the button to save
     right there. Before, the whole form (four screens, a haulier's list more than ten) had to be gone through to save a quotation that was read well. A price that is
     wrong is typed in its place, with the paper beside it; every other field of the form is one click away ── */
  const SEEN = /\.(?:pdf|png|jpe?g|webp|gif)$/i;
  /** the address of the paper on this form: the file that was read, or the one that is being read */
  function paperOf(f) {
    const F = f && (f.reading ? f._paper || f._file : f._file || f._paper), P = S.paper; if (P && F && P.of === F) return P.url; if (P) { S.paper = null; try { URL.revokeObjectURL(P.url); } catch (_) { /* gone */ } }
    if (!F || !SEEN.test(F.name || '') || typeof URL === 'undefined' || !URL.createObjectURL) return '';
    try { const pdf = /\.pdf$/i.test(F.name); S.paper = { of: F, pdf, url: URL.createObjectURL(pdf && F.type !== 'application/pdf' ? new Blob([F], { type: 'application/pdf' }) : F) }; return S.paper.url; } catch (_) { return ''; }
  }
  const paperHtml = url => !url ? '' : `<div class="qr-read-p">${S.paper.pdf ? `<iframe src="${esc(url)}#navpanes=0&view=FitH" title="The paper that was scanned"></iframe>` : `<a href="${esc(url)}" target="_blank" rel="noopener" title="Open it in full size"><img src="${esc(url)}" alt="The paper that was scanned"></a>`}</div>`;
  const PLACE_OF = [['origin', 'where it goes from'], ['destination', 'where it goes to']], gapsOf = f => PLACE_OF.filter(([n]) => !String(f[n] || '').trim());
  const money = v => Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), priceOf = (v, cur) => (cur && cur !== 'MYR' ? cur + ' ' : '') + Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const whenOf = l => ({ if: 'only if needed', incl: 'included', cost: 'at cost', tba: 'to be advised' }[l.cond] || (l.cond ? 'only if needed' : l.alt ? 'another choice, not counted' : ''));
  /** a price that was not read the same way twice: typed over, or said to be right */
  const doubtOf = (l, i) => { if (!l || !l.doubt) return ''; const none = l.unreadable && !String(l.rate || '').trim(); return `<small class="bad">${none ? 'type the price' : `check it${l.doubt.length ? ', or ' + esc(l.doubt.join(' / ')) : ''}`}${none || !(i >= 0) ? '' : ` <button type="button" data-qok="${i}">It is right</button>`}</small>`; };
  const perOf = l => { const u = C().unitOf(l); return !u || /^(CONT|TRIP|SHPT|LOT|UNIT|TXN|%)$/.test(u) ? '' : 'per ' + C().unitWord(u); };
  /** a price (or how many) that can be typed over where it stands; i: its line on the form */
  const cellOf = (i, v, say, at = 'rate') => { if (!(i >= 0)) return esc(v); const own = (S.form.lines[i] || {})[at], bad = !!window.BMTypedNumber && BMTypedNumber.wrong(String(own ?? '')); if (bad) v = own;      // what is no number stays as it was typed
    return `<input class="qr-cell" data-qcell="${i}" data-at="${at}" value="${esc(v)}"${bad ? ' aria-invalid="true" title="Type a number"' : ''} size="${Math.max(at === 'qty' ? 3 : 6, String(v).length)}" inputmode="decimal" autocomplete="off" aria-label="${esc(say)}">`; };
  /** one kind of load: every fee as it is on the paper and what it comes to → {off: it is not the total of the paper, html} */
  function readOne(f, rec) {
    const e = C().estimate(rec, C().cargoOf(rec)), ck = e.check, k = f.aiCheck || {}, off = !!ck && !ck.ok, near = ck && ck.ok && offBy(ck);
    const row = (l, i) => { const a = lineSays(l, f), w = whenOf(l), u = calcLine(l), pc = String(l.uom).trim() === '%', nm = l.type || 'Fee ' + (i + 1), typed = String(l.rate || '').trim(), q = a.a && a.q && !pc ? a.q : '';
      const v = !typed && l.cond ? '\u2014' : pc ? `${cellOf(i, l.rate, 'Price of ' + nm)} %` : cellOf(i, u.rate == null ? l.rate : priceOf(u.rate, l.currency), 'Price of ' + nm);
      return `<tr><td>${esc(l.type || 'No name')}${w ? `<small>${w}</small>` : ''}${doubtOf(l, i)}</td><td class="num">${v}</td><td class="num">${q ? cellOf(i, q, 'How many, ' + nm, 'qty') : ''}</td><td class="num" data-qamt="${i}">${a.a ? esc(a.a.replace(/^RM /, '')) : '\u2014'}</td></tr>`; };
    const say = ck ? off || near ? `<small class="bad">${rm(ck.theirs)} on the paper</small>` : `<small>the same as on the paper${ck.hidden ? ` with the hidden fees (${rm(ck.hidden)})` : ''}</small>${ck.terms ? `<small class="soft">${rm(ck.terms)} of it is written only in their terms</small>` : ''}` : k.printed ? '<small>every price as on the paper</small>' : `<small class="soft">${f.aiCheck ? 'no total on the paper: ' : ''}check each price</small>`;
    return { off, html: `<table class="qr-read-t"><thead><tr><th>Fee</th><th class="num">Price</th><th class="num">Qty</th><th class="num">In RM</th></tr></thead><tbody>${f.lines.map((l, i) => String(l.type || '').trim() || String(l.rate || '').trim() ? row(l, i) : '').join('')}</tbody>
      <tfoot>${e.sst ? `<tr class="sst"><td>SST</td><td></td><td></td><td class="num">${money(e.sst)}</td></tr>` : ''}<tr><td>Total${say}</td><td></td><td></td><td class="num">${rm(e.total)}</td></tr></tfoot></table>` };
  }
  /** where a line of the record stands on the form (the record has no empty lines) */
  function placesOf(f) { const L = keptLines(f).map(l => f.lines.indexOf(l)); return i => i in L ? L[i] : -1; }
  /** a price for several loads: a fee on one line, its price under each load it is for, and what each load comes to */
  function readLoads(f, rec, K) {
    const put = placesOf(f), LF = K.map(k => C().linesFor(rec, k) || []), M = new Map(), E = K.map(k => { const v = viewOf(rec, k), c = C().cargoOf(v); return { k, n: forWords(c, k), e: C().estimate(v, c) }; }); for (const t of C().together(rec)) t.at.forEach((i, j) => M.set(i, j ? null : t));
    const all = C().shippedLoads(rec).join('+'), A = all && all.includes('+') ? C().estimate(viewOf(rec, all), C().cargoOf(viewOf(rec, all))) : null, q = rec.quotedTotal || {}, t = q.total != null ? q.total : q.before, mine = e => q.total != null ? e.total : e.fees, near = e => Math.abs(mine(e) - t) <= Math.max(1, t * .005);
    const hit = t == null ? null : A && near(A) ? all : (E.find(o => near(o.e)) || {}).k;
    const cell = (x, nm) => { const l = rec.lines[x], pc = String(l.uom).trim() === '%'; return Number(l.rate) ? `${cellOf(put(x), pc ? +l.rate : priceOf(l.rate, l.currency), 'Price of ' + nm)}${pc ? ' %' : ''}` : whenOf(l) || '\u2014'; };
    const rows = rec.lines.map((l, i) => { const g = M.get(i); if (g === null) return ''; const at = g ? g.at : [i], H = LF.map(L => (L.find(x => at.includes(x.i)) || {}).i), on = [...new Set(H.filter(x => x != null))], U = new Set((on.length ? on.map(x => rec.lines[x]) : [l]).map(perOf)), w = whenOf(l), seen = new Set();
      const name = (g ? g.at.map(x => plain(rec.lines[x])).find(Boolean) : '') || l.type || 'No name', sm = [U.size === 1 ? [...U][0] : '', w].filter(Boolean).join(', ');
      const td = (x, j) => { if (x == null) return '<td class="num">\u2014</td>'; const two = seen.has(x); seen.add(x); return `<td class="num">${two ? esc(Number(rec.lines[x].rate) ? priceOf(rec.lines[x].rate, rec.lines[x].currency) : whenOf(rec.lines[x]) || '\u2014') : cell(x, `${name}, ${loadName(K[j])}`)}${U.size > 1 && perOf(rec.lines[x]) ? `<small>${esc(perOf(rec.lines[x]))}</small>` : ''}</td>`; };
      return `<tr><td>${esc(name)}${sm ? `<small>${esc(sm)}</small>` : ''}${at.map(x => doubtOf(rec.lines[x], put(x))).join('')}</td>${on.length ? H.map(td).join('') : `<td class="num" colspan="${K.length}">${cell(i, name)}</td>`}</tr>`; }).join('');
    const say = t == null ? '<small class="soft">no total on the paper: check each price</small>' : hit ? `<small>${esc(hit === all ? 'together' : loadName(hit))}: the same as on the paper</small>` : `<small class="bad">${rm(t)} on the paper</small>`;
    return { off: t != null && !hit, html: `<table class="qr-read-t many"><thead><tr><th>Fee</th>${E.map(o => `<th class="num">${esc(loadName(o.k))}${o.n ? `<small>${esc(o.n)}</small>` : ''}</th>`).join('')}</tr></thead><tbody>${rows}</tbody>
      <tfoot>${E.some(o => o.e.sst) ? `<tr class="sst"><td>SST</td>${E.map(o => `<td class="num">${o.e.sst ? money(o.e.sst) : '\u2014'}</td>`).join('')}</tr>` : ''}<tr><td>Total in RM${say}</td>${E.map(o => `<td class="num">${money(o.e.total)}</td>`).join('')}</tr>${A ? `<tr class="sst"><td>All of them together</td><td class="num" colspan="${K.length}">${money(A.total)}</td></tr>` : ''}</tfoot></table>` };
  }
  /** a haulier's list: one line for each place, its price under each lorry */
  function readTrips(f, rec, P) {
    const put = placesOf(f), K = [...new Set(P.flatMap(p => C().loads(p)))].sort((a, b) => loadAt(a) - loadAt(b)), from = new Set(P.map(p => norm(p.origin))).size === 1, L = f._allRead || P.length <= 16 ? P : P.slice(0, 14), wide = K.length > 5 || !K.length;
    const name = p => (from ? p.destination : [p.origin, p.destination].filter(Boolean).join(' \u2192 ')) || 'This trip';
    /** the price of one lorry to one place: {v, at: its line when it is one price} */
    const fee = (p, k) => { if (k && !C().loads(p).includes(k)) return null; const v = k ? viewOf(p, k) : p, own = (v.lines || []).filter(l => !l.cond && !l.alt && Number(l.rate) > 0), e = C().estimate(v, C().cargoOf(v)).fees; return e ? { v: e, l: own.length === 1 && own[0].at != null ? own[0] : null } : null; };
    const row = p => `<tr><td>${esc(name(p))}</td>${wide ? `<td class="num wrap">${(K.length ? K : ['']).map(k => [k, fee(p, k)]).filter(q => q[1]).map(([k, o]) => `${k ? esc(loadName(k)) + ' ' : ''}${money(o.v)}`).join(', ') || '\u2014'}</td>` : K.map(k => { const o = fee(p, k); return `<td class="num">${!o ? '\u2014' : o.l ? cellOf(put(o.l.at), priceOf(o.l.rate, o.l.currency), `${name(p)}, ${loadName(k)}`) + doubtOf(rec.lines[o.l.at], put(o.l.at)) : money(o.v)}</td>`; }).join('')}</tr>`;
    return { off: false, lorries: K.length, html: `<table class="qr-read-t many"><thead><tr><th>${from ? 'To' : 'Trip'}</th>${wide ? '<th class="num">Price in RM</th>' : K.map(k => `<th class="num">${esc(loadName(k))}</th>`).join('')}</tr></thead><tbody>${L.map(row).join('')}</tbody></table>
      <p class="qr-read-n">${L.length < P.length ? `<button type="button" class="qr-btn sm" data-qreadall>Show all ${P.length} places</button>` : ''}<span>In RM${Number(rec.sstPercent) > 0 && rec.lines.some(l => l.sst) ? `, SST ${esc(rec.sstPercent)} % comes on top` : ''}. Check each price against the paper.</span></p>` };
  }
  function readParts(f) { const rec = recOfForm(f), P = C().trips ? C().trips(rec) : [rec], K = C().loads ? C().loads(rec) : [], T = P.length > 1 ? readTrips(f, rec, P) : K.length > 1 && K.length < 6 && C().together ? readLoads(f, rec, K) : readOne(f, rec); return { rec, P, K, ...T }; }
  /** what is still open: 'ask' it is decided in the box above, 'gap' a place is missing, 'look' a price is not sure or the total is another one, '' nothing */
  const readOpen = (f, T) => S.stale || sameAs(f).length ? 'ask' : gapsOf(f).length ? 'gap' : T.off || (f.lines || []).some(l => l.doubt) ? 'look' : '';
  /** nothing above the card has to be read first */
  const readQuiet = f => !(f.readErr || (f.ask || []).length || (f.mail && f.mail.shut.length) || slipsOf(f).length || swapOf(f).length || !f.id && conflictsOf(f).some(x => x.id !== f.replaceOf) || String(lumpHtml(f) || '').trim());
  function readHead(f, T) {
    const on = readOpen(f, T), gap = gapsOf(f), url = paperOf(f), look = url ? `<a class="qr-btn qr-read-o" href="${esc(url)}" target="_blank" rel="noopener">View the paper</a>` : '', save = cls => `<button type="submit" class="qr-btn${cls}" data-qsave${S.busy ? ' disabled' : ''}>${S.busy === 'save' ? 'Saving\u2026' : esc(saveWord(f, S.queue ? S.queue.items.length - S.queue.i - 1 : 0))}</button>`;
    const Q = S.queue && S.queue.items.length > 1 ? ` <small>${S.queue.i + 1} of ${S.queue.items.length}</small>` : ''; return `<h4>What was read${Q}</h4>${on === 'ask' ? look ? `<span>${look}</span>` : '' : `<span>${look}${on === 'gap' ? `<button type="button" class="qr-btn primary" data-qread="${gap[0][0]}">Type ${gap[0][1]}</button>` : on ? `${T.off ? '<button type="button" class="qr-btn" data-qread="add">Add a fee</button>' : ''}${save('')}` : save(' primary')}</span>`}`;
  }
  function readFacts(f, T) {
    if (!f._gaps) f._gaps = ['supplier', 'project'].filter(n => !String(f[n] || '').trim());      // not on the paper: typed right here
    const N = T.P.length > 1 ? (T.lorries ? [UI.count(T.lorries, 'lorry size')] : []) : T.K.length > 1 ? T.K.map(k => loadName(k)) : countsOf(f).map(({ k, one, at }) => { const n = Math.max(1, ...(one.length ? one : at).map(i => Number(f.lines[i].qty) || 0)); return isBox(k) || isVehicle(k) ? `${+n.toFixed(2)} x ${loadName(k)}` : ''; }).filter(Boolean);
    const fact = (t, v, sm = '') => `<div><dt>${t}</dt><dd>${v || '\u2014'}${sm ? `<small>${sm}</small>` : ''}</dd></div>`, own = (n, eg, more) => f._gaps.includes(n) ? `<input class="qr-gap" data-qgap="${n}" value="${esc(f[n] || '')}" ${more} maxlength="120" autocomplete="off" placeholder="${eg}" aria-label="${n === 'project' ? 'Project number' : 'Supplier'}">` : esc(f[n] || '');
    const way = [f.origin, f.destination].filter(v => String(v || '').trim()), R = f.readRoute;
    return `${fact('Supplier', own('supplier', 'Type the supplier', 'list="qrSuppliers"'))}${fact('From, to', way.length === 2 ? esc(way.join(' \u2192 ') + (T.P.length > 1 ? `, and ${T.P.length - 1} more` : '')) : `<button type="button" class="qr-btn sm" data-qread="${String(f.origin || '').trim() ? 'destination' : 'origin'}">Type it</button>`, R ? `The quotation says ${esc(R.origin)} \u2192 ${esc(R.destination)} <button type="button" class="qr-btn sm" data-qa="readroute">Use this route</button>` : '')}${fact('Project no.', own('project', 'e.g. PB0923', 'data-pj'))}${fact('Quotation no., date', esc([f.quoteRef, f.quoteDate ? day(f.quoteDate) : ''].filter(Boolean).join(', ')))}${fact('Valid until', f.validUntil ? day(f.validUntil) : '', f.validityCounted && f.validUntil ? esc(f.validityCounted.replace(/(\d{4}-\d{2}-\d{2})/, d => day(d))) : '')}${fact('Cargo', esc([...N, cargoLine(f)].filter(Boolean).join(', ')))}`;
  }
  const readTable = T => T.html + noFx(T.rec);
  /** what is said of the reading: whether the fees come to the total of the paper */
  const checkWords = f => f.aiCheck.theirs == null ? 'No total is printed in this quotation — check each price against it' : f.aiCheck.printed ? '✓ Every fee and the SST are read as printed' : nearly(f.aiCheck) ? `The fees read come to ${rm(f.aiCheck.mine)}, the supplier’s own total is ${rm(f.aiCheck.theirs)} — check each price` : f.aiCheck.ok ? `✓ The fees read add up to the supplier’s own total${f.aiCheck.theirs != null ? ' (' + rm(f.aiCheck.theirs) + ')' : ''}${f.aiCheck.terms ? ` — plus ${rm(f.aiCheck.terms)} of charges written only in their terms` : ''}` : f.aiCheck.added ? `Each fee is as printed, but they add up to ${rm(f.aiCheck.mine)}, not to the ${rm(f.aiCheck.theirs)} the supplier writes. Look if a fee is missing, or the supplier added wrong` : `Check the fees: they do not add up to the supplier’s total${f.aiCheck.theirs != null ? ' (' + rm(f.aiCheck.theirs) + ')' : ''}`;
  const checkLine = f => `<div class="qr-aicheck ${f.aiCheck.theirs == null || nearly(f.aiCheck) && !f.aiCheck.printed ? 'plain' : f.aiCheck.ok ? 'ok' : 'bad'}" role="status">${checkWords(f)}${(f.aiCheck.fixed || []).length ? `<small>Corrected while reading: ${f.aiCheck.fixed.map(esc).join(' \u00b7 ')}</small>` : ''}</div>`;
  /** on the card only what its figures do not say: the total is another one (as long as it is), what was corrected while reading */
  function readSays(f, T) { const k = f.aiCheck || {}, off = T.off && k.theirs != null && !k.ok || nearly(k) && !k.printed && T.P.length < 2; return (off ? `<p class="qr-read-say">${checkWords(f)}</p>` : '') + ((k.fixed || []).length ? `<p class="qr-read-say soft">Corrected while reading: ${k.fixed.map(esc).join(' \u00b7 ')}</p>` : ''); }
  /** the card stands as soon as a file is read and has a price in it */
  const readOn = f => !!C() && !!f && !f.reading && !f.known && !f.readErr && !!f.fileName && (f.lines || []).some(l => String(l.rate || '').trim());
  function readHtml(f) {
    const box = (cls, body, url) => `<section class="qr-read${cls}${url ? ' doc' : ''}" aria-label="What was read"><div class="qr-read-l">${body}</div>${paperHtml(url)}</section>`;
    if (f && f.reading && f._paper) return box(' wait', `<div class="qr-read-h"><h4>Reading the quotation</h4></div><div class="qr-read-w" aria-hidden="true">${[46, 62, 38, 100, 100, 100, 100, 100].map(w => `<i style="width:${w}%"></i>`).join('')}</div>`, paperOf(f));
    if (!readOn(f)) return ''; const T = readParts(f);
    return box('', `<div class="qr-read-h" id="qrReadH">${readHead(f, T)}</div><div id="qrReadS">${readSays(f, T)}</div><dl class="qr-read-f" id="qrReadF">${readFacts(f, T)}</dl><div id="qrReadT">${readTable(T)}</div><p class="qr-read-n hint">A price that is wrong can be typed over right here.</p>`, paperOf(f));
  }
  /** the card follows what is typed; the box that is being typed in is left alone */
  /** 1D71: not while the mouse is pressed: the button under it would be another one when it is let go, and the click is lost (a price typed, then "Save" at once) */
  const calm = fn => { if (S.press) (S.wait = S.wait || new Set()).add(fn); else fn(); };
  function sayRead() {
    if (S.press) return calm(sayRead);
    const f = S.form, H = f && host.querySelector('#qrReadH'), F = host.querySelector('#qrReadF'), B = host.querySelector('#qrReadT'); if (!H || !F || !B || !readOn(f)) return; const T = readParts(f), a = document.activeElement;
    const put = (b, h) => { if (b._h === h) return; const n = document.createElement('div'); n.innerHTML = h; if (!(b.contains(a) && a.matches('[data-qcell],[data-qgap]'))) { b._h = h; if (n.innerHTML !== b.innerHTML || b.querySelector('[data-qcell]')) b.innerHTML = h; return; } b._h = '';      // typing in it: only what stands around the box
      const A = [...b.querySelectorAll('tbody td')], B = [...n.querySelectorAll('tbody td')];
      if (A.length === B.length) A.forEach((d, i) => { if (!d.contains(a) && d.innerHTML !== B[i].innerHTML) d.innerHTML = B[i].innerHTML; }); const o = b.querySelector('tfoot'), x = n.querySelector('tfoot'); if (o && x) o.innerHTML = x.innerHTML; };
    const w = host.querySelector('#qrReadS'), ws = readSays(f, T); if (w && w._h !== ws) { w._h = ws; w.innerHTML = ws; } const h = readHead(f, T); if (H._h !== h) { const on = H.contains(a), n = document.createElement('div'); n.innerHTML = h; H._h = h; if (n.innerHTML !== H.innerHTML) { H.innerHTML = h; if (on) H.querySelector('[data-qsave],button')?.focus({ preventScroll: true }); } } put(F, readFacts(f, T)); put(B, readTable(T));
  }
  /** a quotation read well is shown at once: the card comes to the top of the window; with something to decide first, the page stays at its notes */
  function showRead() {
    const f = S.form; if (!f || !f._show || f.reading) return; f._show = false; const b = host.querySelector('.qr-read'), go = y => window.scrollTo({ top: Math.max(0, y), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    if (!b || !readOn(f) || readOpen(f, readParts(f)) === 'ask' || !readQuiet(f)) { if (window.scrollY > 0 && f._kept) go(0); return; }
    const r = b.getBoundingClientRect(); if (r.top < 0 || r.bottom > window.innerHeight && r.top > 90) go(window.scrollY + r.top - 64);
  }
  /** the other fields of the form: put away while the card says it all, there with one click */
  function openAll() { const f = S.form, a = host.querySelector('#qrAll'), b = host.querySelector('.qr-fold'); if (f) { f._open = true; f._full = true; f._few = false; } if (a) a.hidden = false; if (b) b.hidden = true; host.querySelectorAll('.qr-opt').forEach(x => x.classList.remove('qr-opt')); }
  /** the paper beside the form stays as it is (its page, its zoom) while the form is drawn again */
  function putForm(html) {
    const old = host.querySelector('.qr-read-p iframe'), box = old && old.parentNode.moveBefore ? document.createElement('div') : null; if (!box) { host.innerHTML = html; return; }
    box.innerHTML = html; const now = box.querySelector('.qr-read-p iframe'); if (!now || now.getAttribute('src') !== old.getAttribute('src')) { host.innerHTML = html; return; }
    const was = [...host.childNodes], hold = document.createElement('i'); now.replaceWith(hold); host.append(...box.childNodes);
    try { hold.parentNode.moveBefore(old, hold); hold.remove(); } catch (_) { hold.replaceWith(now); } for (const n of was) n.remove();
  }
  function formHtml() {
    const f = S.form; if (!f.cargo) f.cargo = {}; if (!f.quotedTotal) f.quotedTotal = {}; f.lines = spread(f.lines, f.mode);
    const fees = [...new Set([...S.list.flatMap(x => (x.lines || []).map(l => l.type)), ...((L() && L().PRESETS) ? L().PRESETS.flatMap(g => g.items) : [])])].slice(0, 400);
    const sel = (name, list, cur, blankText) => `<select name="${name}">${blankText != null ? `<option value="">${esc(blankText)}</option>` : ''}${list.map(v => `<option${v === cur ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select>`;
    const conflict = !f.id ? conflictsOf(f) : [];
    const swaps = f.reading ? [] : swapOf(f), inSwap = new Set(swaps.map(g => g.x.id)), twins = f.reading ? [] : sameAs(f).filter(t => !inSwap.has(t.x.id)), told = new Set([...twins.map(t => t.x.id), ...inSwap]), other = conflict.filter(x => !told.has(x.id) && x.id !== f.replaceOf);   // 1D44
    // 1C52 (meeting): a quote record is 1 the supplier name, 2 From → To, 3 the scan of the supplier's quotation — the
    // rates, quotation no. and dates are read from it and can be checked and corrected here.
    const left = S.queue ? S.queue.items.length - S.queue.i - 1 : 0, card = readHtml(f);
    // 1D86: typed by hand only what every quotation has is asked; the other fields are one press away, and one that holds something is always there
    const few = f._few = !f.id && !f.fileName && !f.reading && !f.replaceOf && !f._full, opt = (...v) => few && !v.some(x => String(x ?? '').trim()) ? ' qr-opt' : '';
    return `<form class="qr-form${f.known && !f.reading ? ' known' : ''}" data-qform novalidate${S.busy === 'save' ? ' inert' : ''}>${S.stale ? staleHtml() : ''}<div id="qrQueue">${queueHtml()}</div><div class="qr-form-head"><h3>${f.id ? 'Change ' + esc(f.recordNo || 'quote record') : f.replaceOf ? 'Replace ' + esc(f.replaceNo || 'the quote record') + ' — the new quotation' : 'New quote record'}</h3>
      <p>${S.queue && S.queue.items.length > 1 ? 'Read from the file. Check it against the original, then save: the next one opens.' : f.fileName && !f.reading && !f.known ? 'Read from the file. Check it against the original, then save.' : 'Scan the supplier’s quotation (PDF, Excel, an Outlook e-mail or a photo): the supplier, the route, the cargo and every fee are read for you. Check them against the original, then save.'}</p></div>
      <label class="qr-drop big ${f.reading ? 'busy' : f.fileName && !f.known ? 'done' : ''}"><input type="file" data-qfile accept="${ACCEPT}"><b>${f.reading ? esc(f.reading) : f.known ? esc(f.fileName) + ' — choose another file' : f.fileName ? '✓ ' + esc(f.fileName) + ' — scan another to read it again' : 'Scan the supplier’s quotation'}</b><small>${f.known && !f.reading ? 'It is saved already, so it was not read' : f.fileName && !f.reading ? (f.readBy === 'ai' ? 'Read by AI — ' : 'Read from the text — ') + 'check each fee against the original' + (f.mail && f.mail.from.length ? ` · from ${esc(mailFrom(f.mail.from))}` : '') + (f.readSecs ? ` · read in ${f.readSecs} s` : '') + `<span data-again>${againText(f)}</span>` : 'Drop the file here or click · everything below is filled in for you'}</small></label>
      <div id="qrSame">${sameHtml(f, twins)}</div>
      <div id="qrSwap">${swapHtml(f)}</div>
      ${f.mail && f.mail.shut.length && !f.reading && !f.readErr ? f.mail.shut.map(x => `<div class="qr-aicheck bad" role="status"><b>“${esc(x.name)}” in this e-mail was not read.</b> ${esc(x.why)}</div>`).join('') : ''}
      ${f.readErr && !f.reading ? `<div class="qr-aicheck bad" role="status"><b>${esc(f.readErrName || 'The file')} could not be read.</b> ${esc(f.readErr)} Type the quotation in below${S.queue ? ', or skip this one' : ', or try a clearer copy'}.</div>` : ''}
      ${slipsOf(f).length && f.fileName && !f.reading ? `<div class="qr-slips" role="status"><b>The supplier’s figures are wrong. They are worked out again here.</b>${slipsOf(f).map(k => `<p>${esc(k.say)}</p>`).join('')}${f.aiCheck && f.aiCheck.theirs != null ? `<p>${esc(offWords(f.aiCheck))}</p>` : ''}</div>` : card ? '' : f.aiCheck && f.fileName && !f.reading ? checkLine(f) : ''}
      ${(f.ask || []).length && !f.reading ? `<div class="qr-askthem" role="status"><b>Ask the supplier</b>${f.ask.map(t => `<p>${esc(t)}</p>`).join('')}</div>` : ''}
      <div id="qrLump">${f.fileName && !f.reading ? lumpHtml(f) : ''}</div>
      ${other.length ? `<div class="qr-conflict" role="status"><b>${esc(other[0].supplier)} already has ${other.map(x => esc(x.recordNo)).join(', ')} for ${esc(f.origin)} → ${esc(f.destination)}</b><span>${other.map(x => `${esc(x.recordNo)} · ${esc(stWords(x))}${x.quoteRef ? ' · ' + esc(x.quoteRef) : ''}`).join(' — ')}. Saving asks whether this quotation replaces it (you see every rate that went up or down, and write why).</span><div class="qr-peeks">${other.map(x => `<button type="button" class="qr-btn sm qr-peekb" data-qpeek="${esc(x.id)}">View ${esc(x.recordNo)}</button>`).join('')}</div></div>` : ''}
      ${card}
      ${card && !f._open ? `<div class="qr-fold"><button type="button" class="qr-btn" data-qall>Show all fields</button><span>${f.reading ? 'to type something already' : 'to correct something else, or to add a note'}</span>${S.queue && S.queue.items.length > 1 ? '<button type="button" class="qr-btn" data-qa="qskip">Skip this one</button>' : ''}<button type="button" class="qr-btn" data-qa="cancel">${S.queue && S.queue.items.length > 1 ? 'Stop here' : 'Cancel'}</button></div>` : ''}
      <div id="qrAll" class="qr-all"${card && !f._open ? ' hidden' : ''}><ol class="qr-steps">
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">1</span><div class="qr-stepbody"><div class="qr-steph">Supplier</div><div class="qr-grid"><label class="qr-f"><span>Supplier name <em>*</em></span><input name="supplier" value="${esc(f.supplier)}" list="qrSuppliers" autocomplete="off" placeholder="The company that quoted" required></label>
        <label class="qr-f${opt(f.contact)}"><span>Contact <small>optional</small></span><input name="contact" value="${esc(f.contact || '')}" autocomplete="off" placeholder="Who it was addressed to"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">2</span><div class="qr-stepbody qr-row3"><div class="qr-steph">Route and shipment</div><label class="qr-f"><span>From <em>*</em></span><input name="origin" data-qplace="origin" value="${esc(f.origin)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>To <em>*</em></span><input name="destination" data-qplace="destination" value="${esc(f.destination)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>Project no. <em>*</em></span><input name="project" value="${esc(f.project)}" list="qrProjects" autocomplete="off" placeholder="e.g. PB0923" title="A job with the same project number finds this quotation" required></label>
        ${f.readRoute ? `<p class="qr-readroute">${routeKey(f.readRoute) === routeKey(f) ? 'Named as this route is kept here. ' : ''}The quotation says <b>${esc(f.readRoute.origin)} → ${esc(f.readRoute.destination)}</b> <button type="button" class="qr-btn sm" data-qa="readroute">Use this route</button></p>` : ''}
        ${(S._used = usedRoutes(f)).length ? `<div class="qr-used" role="group" aria-label="Routes used before"><span>Routes used before</span>${S._used.map((r, i) => `<button type="button" class="qr-chip" data-qused="${i}" title="${esc(r.origin)} → ${esc(r.destination)}">${esc(r.origin)} <i aria-hidden="true">→</i> ${esc(r.destination)}</button>`).join('')}</div>` : ''}
        <label class="qr-f${opt(f.mode)}"><span>Mode</span>${sel('mode', MODES, f.mode || '', '—')}</label>
        <label class="qr-f${opt(f.direction)}"><span>Direction</span>${sel('direction', ['Export', 'Import', 'Domestic'], f.direction || '', '—')}</label>
        <label class="qr-f${opt(f.term)}"><span>Term</span><input name="term" value="${esc(f.term || '')}" autocomplete="off" placeholder="Door to door, DAP, CIF, FOT…"></label>
        <label class="qr-f${opt(f.pol)}"><span>Port of loading</span><input name="pol" value="${esc(f.pol || '')}" autocomplete="off" placeholder="e.g. Port Klang"></label>
        <label class="qr-f${opt(f.pod)}"><span>Port of discharge</span><input name="pod" value="${esc(f.pod || '')}" autocomplete="off" placeholder="e.g. Bintulu"></label>
        <label class="qr-f${opt(f.consignee)}"><span>Consignee / site</span><input name="consignee" value="${esc(f.consignee || '')}" autocomplete="off" placeholder="Who receives it"></label></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">3</span><div class="qr-stepbody"><div class="qr-steph">Quotation and validity</div>
      <div class="qr-grid"><label class="qr-f"><span>Supplier quotation no.</span><input name="quoteRef" value="${esc(f.quoteRef)}" autocomplete="off"></label>
      <label class="qr-f"><span>Quotation date</span><input type="date" name="quoteDate" value="${esc(f.quoteDate)}"></label>
      <label class="qr-f"><span>SST %</span><input name="sstPercent" value="${esc(f.sstPercent)}" inputmode="decimal" placeholder="0"></label>
      <label class="qr-f${opt(f.sstAmt)}" title="${esc(f.sstNote || 'Some suppliers charge SST on a part of the price only. Type the SST their quotation prints')}"><span>SST in RM <small>if not on the full price</small></span><input name="sstAmt" value="${esc(f.sstAmt || '')}" inputmode="decimal" autocomplete="off" placeholder="worked out"></label>
      <label class="qr-f${opt(f.payment)}"><span>Payment</span><input name="payment" value="${esc(f.payment || '')}" autocomplete="off" placeholder="e.g. 30 days"></label>
      <label class="qr-f qr-validity"><span>Valid from – to</span><span class="qr-vrange"><input type="date" name="validFrom" value="${esc(f.validFrom || '')}" aria-label="Valid from"><i aria-hidden="true">to</i><input type="date" name="validUntil" value="${esc(f.validUntil)}" aria-label="Valid until"></span></label>
      ${f.validityCounted ? `<p class="qr-counted qr-wide">Valid until counted: ${esc(f.validityCounted.replace(/(\d{4}-\d{2}-\d{2})/, d => day(d)))}</p>` : ''}
      <label class="qr-f qr-wide${opt(f.validityNote)}"><span>Validity as written <small>optional — "90 days", "end of the month": the end date is counted</small></span><input name="validityNote" value="${esc(f.validityNote || '')}" autocomplete="off" placeholder="e.g. End of the month of the quotation date"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">4</span><div class="qr-stepbody"><div class="qr-steph">${few ? 'Cargo' : 'Cargo quoted and their total <small>— to check the reading</small>'}</div>
      <div class="qr-grid qr-grid-s"><label class="qr-f${opt(f.cargo.pkgs)}"><span>Packages</span><input name="cargo.pkgs" value="${esc(f.cargo.pkgs || '')}" placeholder="e.g. 1 case"></label>
       <label class="qr-f"><span>Weight (kg)</span><input name="cargo.kg" value="${esc(f.cargo.kg ?? '')}" inputmode="decimal"></label>
       <label class="qr-f"><span>Volume (CBM)</span><input name="cargo.cbm" value="${esc(f.cargo.cbm ?? '')}" inputmode="decimal"></label>
       <span id="qrCounts" class="qr-counts">${countsHtml(f)}</span>
       <label class="qr-f${opt(f.quotedTotal.before)}"><span>Their total before SST</span><input name="qt.before" value="${esc(f.quotedTotal.before ?? '')}" inputmode="decimal"></label>
       <label class="qr-f${opt(f.quotedTotal.sst)}"><span>Their SST</span><input name="qt.sst" value="${esc(f.quotedTotal.sst ?? '')}" inputmode="decimal"></label>
       <label class="qr-f${opt(f.quotedTotal.total)}"><span>Their total</span><input name="qt.total" value="${esc(f.quotedTotal.total ?? '')}" inputmode="decimal"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">5</span><div class="qr-stepbody"><div class="qr-steph">Fees <small>— under the quotation's own headings</small></div>
      <div class="qr-fees">${feesHtml(f)}</div>
      <div class="qr-fee-adds"><button type="button" class="qr-btn ghost sm qr-addline" data-qa="addline">+ Add a fee</button><button type="button" class="qr-btn ghost sm" data-qa="addsec">+ Add a heading</button>${addLoad(f)}</div>
      ${(f.hiddenLines || []).length ? `<div class="qr-hidden"><div class="qr-hidden-h"><b>${UI.count(f.hiddenLines.length, 'hidden fee')}</b><small>not counted</small></div><ul>${f.hiddenLines.map((l, i) => `<li><span>${esc(l.type)}</span><b>${l.rate ? esc(rmRate(l.rate, l.currency || 'MYR')) : ''}</b><button type="button" class="qr-btn sm" data-qfshow="${i}" aria-label="Show ${esc(l.type)} again">Show</button></li>`).join('')}</ul></div>` : ''}
      <div id="qrCheck">${checkHtml(f)}</div>
      <label class="qr-f${opt(inclList(f.excludes).join(''))}"><span>Not included <small>— what the quotation says it does not cover, e.g. duties and taxes, insurance, storage</small></span><input name="excludes" value="${esc(inclList(f.excludes).join(', '))}" autocomplete="off" placeholder="e.g. Duties and taxes, insurance, storage"></label>
      <label class="qr-f"><span>Notes</span><input name="notes" value="${esc(f.notes)}" placeholder="Conditions, waiting time, inclusions…"></label>
      <label class="qr-f${opt(f.terms)}"><span>Terms <small>optional</small></span><textarea name="terms" rows="3" placeholder="The supplier's terms and conditions in short">${esc(f.terms || '')}</textarea></label></div></li></ol>
      <datalist id="qrFees">${fees.map(v => `<option value="${esc(v)}">`).join('')}</datalist><datalist id="qrFeeNames">${C() && C().feeName ? [...new Set(fees.map(v => plain({ type: v })).filter(Boolean))].map(v => `<option value="${esc(v)}">`).join('') : ''}</datalist>
      <datalist id="qrSections">${[...new Set([...SECTIONS, ...S.list.flatMap(x => (x.lines || []).map(l => l.section).filter(Boolean))])].map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrSuppliers">${[...new Set(S.list.map(x => x.supplier))].map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrProjects">${projects().map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      ${few ? '<div class="qr-fold qr-few"><button type="button" class="qr-btn" data-qall>More details</button><span>mode, ports, term, payment, their total, their terms</span></div>' : ''}
      <div class="qr-dacts"><button type="button" class="qr-btn" data-qa="cancel">Cancel</button><button type="submit" class="qr-btn primary" data-qsave ${S.busy || f.reading ? 'disabled' : ''}>${S.busy === 'save' ? 'Saving…' : f.reading ? 'Reading the file…' : saveWord(f, left)}</button></div></div></form>`;
  }
  function readForm() {
    // 1D23: while the page is drawn the browser says "changed" for the field it takes away: the old page is not read then
    const f = host.querySelector('[data-qform]'); if (!f || !S.form || S.drawing) return;
    for (const k of ['supplier', 'origin', 'destination', 'project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'sstPercent', 'sstAmt', 'notes', 'contact', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'payment', 'validityNote', 'terms', 'excludes']) { const i = f.elements[k]; if (i) S.form[k] = i.value; }
    S.form.cargo = S.form.cargo || {}; S.form.quotedTotal = S.form.quotedTotal || {};
    for (const k of ['pkgs', 'kg', 'cbm']) { const i = f.elements['cargo.' + k]; if (i) S.form.cargo[k] = i.value; }
    for (const k of ['before', 'sst', 'total']) { const i = f.elements['qt.' + k]; if (i) S.form.quotedTotal[k] = i.value; }
    for (const k of ['origin', 'destination']) { const g = S.form[k + 'Geo']; if (g && g.name !== S.form[k]) S.form[k + 'Geo'] = null; }   // typed over the picked place
    host.querySelectorAll('[data-ql]').forEach(tr => { const l = S.form.lines[+tr.dataset.ql]; if (!l) return; tr.querySelectorAll('[data-lf]').forEach(i => { l[i.dataset.lf] = i.type === 'checkbox' ? i.checked : i.value; }); });
    host.querySelectorAll('[data-fg]').forEach(g => { const at = g.dataset.fg.split(',').map(Number), L = at.map(i => S.form.lines[i]).filter(Boolean), q = s => g.querySelector(s), nm = q('[data-gname]'), sst = q('[data-gsst]'); if (!L.length || !nm) return;   // 1D23
      const now = plain({ type: nm.value }), fx = q('[data-gfx]'); if (now !== nm.dataset.gname) { for (const l of L) l.type = renamed(l, now); nm.dataset.gname = now; }   // a size typed in the name is not one of the name
      if (fx) for (const l of L) if (l.currency && l.currency !== 'MYR') l.fx = fx.value;
      if (sst && String(sst.checked) !== sst.dataset.was) { for (const l of L) l.sst = sst.checked; sst.dataset.was = String(sst.checked); }
      const b = {}; g.querySelectorAll('[data-gbox]').forEach(i => { if (i.value.trim()) b[i.dataset.gbox] = i.value.trim(); }); const last = S.form.lines[Math.max(...at)]; if (Object.keys(b).length) last.boxes = b; else delete last.boxes; });
    host.querySelectorAll('[data-secname]').forEach(i => { const old = i.dataset.secname; if (i.value !== old) for (const l of S.form.lines) if (String(l.section || '').trim() === old) l.section = i.value; });
  }
  const UNIT_OF = { CBM: 'CBM', 'W/M': 'W/M', BL: 'BL', SET: 'SET', TRIP: 'TRIP', CNTR: 'CONT', TON: 'TON', KG: 'KG', DAY: 'DAY', HOUR: 'HOUR', 'LUMP SUM': 'LOT', SHIPMENT: 'SHPT', UNIT: 'UNIT', TRUCK: 'TRIP', DECLARATION: 'SET', PERMIT: 'SET' };
  const NOISE = /\b(tel|fax|phone|e-?mail|www\.|website|jalan|lot\s*\d|taman|selangor|kuala lumpur|sdn\s*bhd|berhad|page\s*\d|attn|dear|regards|quotation\s*no|ref(erence)?\s*no|date|validity|total|sub-?total|grand|amount in words|ringgit|thank|signature|chop|bank|account)\b/i;
  /** 1C85 · a supplier's quotation file → a quote record draft: read by AI (the whole quotation: the route, the cargo, every
   *  fee with its unit, minimum, SST and condition); without AI, the fee lines of the text. Nothing is saved here. */
  async function readQuote(file, progress) {
    // 1D38: how long it has been, while it is read and when it is done
    const t0 = Date.now(), secs = () => Math.round((Date.now() - t0) / 1000); let msg = '';
    const show = () => { if (progress && msg) progress(secs() < 2 ? msg : `${msg} ${secs()} s`); }, tick = setInterval(show, 1000);
    try { const got = await readFileOf(file, m => { msg = m; show(); }); got.readSecs = Math.max(1, secs()); got.file = got.file || file; return got; } finally { clearInterval(tick); }
  }
  async function readFileOf(file, progress) {
    const buf = await file.arrayBuffer();
    const hdr = { 'Content-Type': 'application/octet-stream', 'X-Original-Filename': encodeURIComponent(file.name), 'X-BM-CSRF': window.BM_CSRF || '' };
    let extract = null, mail = null;
    const getText = async () => { if (extract) return extract;
      const r = await fetch('/api/quotation-board/supplier-quote/extract', { method: 'POST', credentials: 'same-origin', headers: hdr, body: buf });
      let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
      if (!r.ok) throw new Error(d.error || 'This file could not be read');
      const out = [String(d.body || '')]; const add = pages => { for (const p of pages || []) for (const l of p.lines || []) out.push((l.cells || []).map(c => c.t).join(' ')); };
      add(d.pages); for (const s of d.sources || []) add(s.pages);
      return (extract = { d, text: out.filter(Boolean).join('\n') }); };
    const post = async url => { const r = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { ...hdr, 'X-Check-Later': '1', 'X-Mail-Split': '1' }, body: buf }); const d = await r.json().catch(() => ({}));
      if (d.mail) mail = d.mail; if (r.status === 422 && d.error && /in this e-mail:/.test(d.error)) throw Object.assign(new Error(d.error), { final: true });   // 1D43
      return r.ok && d.record && (d.record.lines || []).length ? d : null; };
    // 1C87: the file's fingerprint here (the same as the server's) — no second upload just for it
    const shaOf = async () => { try { const h = await crypto.subtle.digest('SHA-256', buf); return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join(''); } catch (_) { return ''; } };
    const adds = r => !!(r && r.check && r.check.ok && r.check.theirs != null);
    const draft = (r, by, sha) => ({ ...r, lines: formLines(r.lines), sstPercent: r.sstPercent != null ? String(r.sstPercent) : '', cargo: r.cargo || {}, quotedTotal: r.quotedTotal || {},
      excludes: r.excludes || [], source: { sha, name: file.name, ai: by === 'ai' }, fileName: file.name, readBy: by, mail, later: by === 'ai' && ai.later ? { rec: r, buf, hdr } : null, text: '' });
    // 1D44: the same file is saved already: it is not read (and paid for) a second time
    const sha0 = file.bmAgain ? '' : await shaOf(), here = sha0 && S.list.find(x => x.state !== 'Withdrawn' && ((x.source || {}).sha === sha0 || (x.files || []).some(q => q.sha === sha0)));
    if (here) return { known: here.id, knownFile: file, lines: [], fileName: file.name, source: { sha: sha0, name: file.name, ai: false } };
    if (progress) progress('Reading ' + file.name + ' — the route, the cargo and every fee…');
    let ai = null; try { ai = await post('/api/quote-records/read'); } catch (e) { if (e && e.final) throw e; ai = null; }
    if (mail && (mail.several || []).length > 1 && /\.(msg|eml)$/i.test(file.name)) {   // 1D43: two quotations in one e-mail: each is read for itself, one after another
      const one = async (x, k) => { const r = await fetch('/api/quote-records/read', { method: 'POST', credentials: 'same-origin', headers: { ...hdr, 'X-Mail-Part': String(k) }, body: buf }); if (!r.ok) throw new Error('The files of this e-mail could not be opened'); return new File([await r.blob()], x.name, { type: /\.pdf$/i.test(x.name) ? 'application/pdf' : '' }); };
      const parts = await Promise.all(mail.several.map(one)), got = await readFileOf(parts[0], progress); got.file = parts[0]; got.more = parts.slice(1); return got;
    }
    // 1D35: the server reads it itself when the file allows (no credit used); 'settled': nothing is left to ask
    if (ai && (ai.settled || ai.later || ai.readBy === 'text' || adds(ai.record))) return draft(ai.record, ai.readBy === 'text' ? 'text' : 'ai', ai.sha || await shaOf());
    // 1C87: without AI — or when the AI's fees do not add up to the supplier's own total — the server reads the
    // quotation's own text (tables, fees written as text, included / at cost / if incurred, charges in the terms, the
    // printed totals); the reading that adds up to their total is used
    if (progress) progress('Reading the text of ' + file.name + ' — every fee, the totals and the terms…');
    // 1D10: the system's reading comes with Claude's when nothing proved it — the file is not sent a second time
    // 1D11: every price was seen a second time on its own fee's line: nothing else to read
    if (ai && ai.seen && ai.record.check && ai.record.check.ok) return draft(ai.record, 'ai', await shaOf());
    let tx = (ai && ai.text) || null; if (!tx) try { tx = await post('/api/quote-records/read-text'); } catch (_) { tx = null; }
    if (tx && (!ai || adds(tx.record))) return draft(tx.record, 'text', tx.sha || await shaOf());
    // 1D00: nothing adds up to a printed total — Claude's reading stays, unless it gives a price that is printed nowhere
    if (ai && tx && tx.prose && (ai.record.unprinted || []).length && (tx.record.unread || []).length <= (ai.record.unread || []).length) return draft(tx.record, 'text', tx.sha || await shaOf());
    if (ai) return draft(ai.record, 'ai', (tx && tx.sha) || await shaOf());
    if (progress) progress('Reading the text of ' + file.name + '…');
    const { d, text } = await getText();
    let meta = {}; try { if (window.BMQuoteDoc) meta = { ...((BMQuoteDoc.parse(text, { senderCompany: d.senderCompany, subject: d.subject }) || {}).meta || {}) }; } catch (_) { /* optional */ }
    // the fee lines of the text — only the latest message of an e-mail thread, never addresses, phones or totals
    const latest = text.split(/\n\s*(?:From:|-----Original Message-----|On .{6,60} wrote:)/i)[0];
    let lines = [];
    if (window.BMQuoteAligner) {
      for (const it of BMQuoteAligner.parseText(latest)) {
        const fam = BMQuoteAligner.family(it.description); const u = UNIT_OF[it.uom] || '';
        if (it.status === 'excluded' || NOISE.test(it.description) || it.description.length < 3) continue;
        if (!fam && !u && !/\b(rm|myr|usd)\b/i.test(it.raw || '')) continue;
        if (it.rate != null && (it.rate > 500000 || /^\d{5,}$/.test(String(it.rate)))) continue;
        const cond = it.status === 'tba' ? 'tba' : /cost|receipt/.test(it.status || '') ? 'cost' : (/\bif\s+(required|incur\w*|applicable|any)\b|optional/i.test(it.raw || '') ? 'if' : '');
        if ((it.rate == null || it.rate === 0) && !cond) continue;
        lines.push({ ...blankLine(''), type: it.description.replace(/^[.\s]+/, '').slice(0, 200), rate: it.rate == null ? '' : String(it.rate), uom: u || 'SHPT', currency: it.currency || 'MYR', cond, sst: /\bsst\b/i.test(it.raw || '') });
      }
    }
    if (!lines.length && L()) lines = L().ratesFromText(text).filter(o => !o.extra).map(o => ({ ...blankLine(''), type: (o.spec && o.spec.known ? o.spec.label : o.label) || String(o.text || '').slice(0, 80), rate: String(o.rate), uom: o.uom || 'TRIP' }));
    const quoteDate = isoDate(meta.date) || isoDate(d.date) || '';
    return { lines: lines.slice(0, 80), supplier: meta.supplier || d.senderCompany || '', quoteRef: String(d.quoteRef || meta.quotationNo || meta.ref || '').slice(0, 60), quoteDate,
      validUntil: validTo(meta.validity || (text.match(/valid(?:ity)?\b[^\n]{0,90}/i) || [''])[0], quoteDate),
      sstPercent: L() && L().sst ? String(L().sst(text) || '') : '', source: { sha: d.sha || '', name: file.name, ai: false }, fileName: file.name, mail, readBy: 'text', text: text.slice(0, 40000) };
  }
  /** 1D03 · the fees come near the supplier's own total, not to the cent (a digit misread, or their rounding) */
  /** 1D43 · which parts of an e-mail the fees come from: "the message and Quote.pdf" */
  const mailFrom = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`;
  const nearly = c => !!(c && c.ok && c.theirs != null && !c.terms && Math.abs(Number(c.diff) || 0) > 0.055);
  /** 1D03 · a scan's prices that are hard to read: marked on their fee until the price is typed or confirmed */
  const markDoubts = (lines, list) => { for (const u of list || []) { const mine = lines.filter(x => !x.doubt && String(x.type || '').slice(0, 80) === u.text), v = Number(String(u.amount || '').replace(/[^\d.]/g, '')), l = u.amount === 'no price' ? mine.find(x => !(Number(x.rate) > 0)) || mine[0] : mine.find(x => Math.abs(Number(x.rate) - v) < .006) || mine.find(x => Number(x.rate) > 0) || mine[0]; if (l) { l.doubt = u.other || []; if (u.amount === 'no price' && !l.rate) { l.unreadable = true; if (l.cond === 'tba') l.cond = ''; } } } return lines; };
  /** 1D03 · a date read from the file that lies more than thirteen months back (a year with a digit misread), until it is changed */
  const oldDate = f => !!(f.readDate && f.readDate === f.quoteDate && Date.now() - Date.parse(f.readDate) > 400 * 864e5);
  /** 1D00 · one price for the whole job, a price that is in no fee, a fee whose price is not printed — said under the file */
  function lumpHtml(f) {
    const main = (f.lines || []).filter(l => Number(l.rate) > 0 && !l.cond && !l.alt), inc = [...new Set(main.flatMap(l => inclList(l.incl)))], ex = inclList(f.excludes), un = f.unread || [], np = f.unprinted || [], us = (f.lines || []).filter(l => l.doubt).map(l => ({ amount: String(l.rate || '').trim() || 'no price', text: l.type, other: l.doubt }));
    const ck = [];                                                        // 1D04: one short line; each doubtful price has its own small mark on its fee
    if (f.blur && main.length) ck.push(['Photo not clear', 'The picture is out of focus: compare the prices with the original, or take the photo again closer']);
    if ((f.refOther || []).length && f.quoteRef && f.quoteRef === f.readRef) ck.push([`Quotation number — or ${f.refOther.join(' / ')}`, 'It was read as ' + f.quoteRef]);
    if (oldDate(f)) ck.push(['Quotation date', 'It was read as ' + day(f.quoteDate) + ', more than a year ago']);
    if (us.length) ck.push([us.length === 1 ? 'The marked price' : `The ${us.length} marked prices`, us.map(u => `${u.amount} ${u.text}`).join(' · ')]);
    for (const u of un) ck.push([`${u.amount} is in no fee below`, u.text]);
    for (const x of np) ck.push([`${x} — not found in the file`, '']);
    return (ck.length ? `<div class="qr-aicheck bad qr-tocheck" role="status"><b>Please check</b>${ck.map(([t, why]) => `<span${why ? ` title="${esc(why)}"` : ''}>${esc(t)}</span>`).join('')}</div>` : '')
      + (f.lump && main.length ? `<div class="qr-aicheck lump" role="status"><b>Lump sum — one price for the whole job.</b> ${inc.length ? `It covers: ${esc(inc.join(', '))}.` : 'The quotation does not say what it covers — ask the supplier before you compare it.'}${ex.length ? ` Not included: ${esc(ex.join(', '))}.` : ''}</div>` : '');
  }
  /** 1D19 · a second file read into the same form: what the first one gave, and nobody changed since, goes first (the
   *  supplier and the dates of the first file stayed with the fees of the second) */
  const flat = v => Array.isArray(v) ? v.join(', ') : String(v == null ? '' : v);
  function unfill(f) {
    const R = f._read; if (!R) return; f._read = null;
    for (const [k, x] of Object.entries(R.one)) if (flat(f[k]) === flat(x.now)) f[k] = x.was;
    for (const part of ['cargo', 'quotedTotal']) for (const [k, v] of Object.entries(R[part])) if (flat((f[part] || {})[k]) === flat(v)) delete f[part][k];
    f.lines = [blankLine('')]; f.aiCheck = null; f.source = null; f.ask = []; f.slips = []; f.sstNote = ''; f.sstAmt = ''; f._file = null;
  }
  /** what was read goes into the form: only what the form does not have yet */
  function fill(f, got) {
    f.again = ''; f._again = null; f.known = ''; f.knownFile = null; f.both = null; unfill(f); const one = {}, was = { cargo: { ...(f.cargo || {}) }, quotedTotal: { ...(f.quotedTotal || {}) } };
    const had = { o: String(f.origin || '').trim(), d: String(f.destination || '').trim() }, like = (a, b) => { a = norm(a); b = norm(b); return !a || !b || a.includes(b) || b.includes(a); };
    if (got.lines.length) { f.lines = got.lines; f.sizes = []; }
    for (const k of ['supplier', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'validityNote', 'origin', 'destination', 'project', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact', 'payment', 'terms', 'excludes'])
      if (!inclList(f[k]).length && inclList(got[k]).length) { one[k] = { was: f[k], now: got[k] }; f[k] = got[k]; }   // only what the form does not have yet
    // 1D19: a form opened on the route of the list keeps it — and says so when the quotation is for another one
    f.readRoute = !f.replaceOf && had.o && had.d && got.origin && got.destination && !(like(had.o, got.origin) && like(had.d, got.destination)) ? { origin: got.origin, destination: got.destination } : null;
    if (!f.replaceOf && !had.o && !had.d && f.origin && f.destination) { const r = routes().find(x => x.key === routeKey(f));   // the name the route goes by here
      if (r && (norm(r.origin) !== norm(f.origin) || norm(r.destination) !== norm(f.destination))) { f.readRoute = { origin: f.origin, destination: f.destination };
        for (const k of ['origin', 'destination']) { one[k] = { was: '', now: r[k] }; f[k] = r[k]; if (r[k + 'Geo']) f[k + 'Geo'] = r[k + 'Geo']; } } }
    if (!String(f.sstPercent || '').trim() && got.sstPercent) { one.sstPercent = { was: '', now: got.sstPercent }; f.sstPercent = got.sstPercent; }
    if (got.sstShare && String(f.sstPercent) === String(got.sstPercent)) { f.sstAmt = C() ? C().estimate(got).sst.toFixed(2) : ''; f.sstNote = got.sstNote || ''; }   // 1D41
    f._file = got.file || null; f.ask = got.ask || []; f.slips = got.slips || [];
    f.cargo = { ...(got.cargo || {}), ...Object.fromEntries(Object.entries(f.cargo || {}).filter(([, v]) => String(v ?? '').trim())) };
    f.quotedTotal = { ...(got.quotedTotal || {}), ...Object.fromEntries(Object.entries(f.quotedTotal || {}).filter(([, v]) => String(v ?? '').trim())) };
    f.source = got.source; f.fileName = got.fileName; f.readBy = got.readBy; f.mail = got.mail || null; f.readSecs = got.readSecs || 0; f.readSupplier = got.supplier || ''; f.readDate = got.quoteDate || ''; f.readRef = got.quoteRef || ''; f.refOther = got.refOther || [];
    f.aiCheck = got.check || null; f.lump = !!got.lump; f.unread = got.unread || []; f.unprinted = got.unprinted || []; f.unsure = got.unsure || []; f.blur = !!got.blur; markDoubts(f.lines, f.unsure); f.validityCounted = got.validityCounted || '';
    const added = part => Object.fromEntries(Object.entries(f[part]).filter(([k]) => !String(was[part][k] ?? '').trim()));
    f._read = { one, cargo: added('cargo'), quotedTotal: added('quotedTotal') };
    f.reading = ''; f.readErr = ''; f._show = true; f._gaps = null;
  }
  /** 1D37 · a scan is on the page as soon as the AI has read it; the second reading (slower, no credit) comes after it and marks what it reads
   *  differently. A price changed by hand meanwhile is left alone; a form saved meanwhile: it is said in a message */
  async function again(f, got) {
    const L = got && got.later; if (!L) return; f.again = 'on'; f._again = L; sayAgain(f);
    let r = null; try { const j = new TextEncoder().encode(JSON.stringify(L.rec)); const a = await fetch('/api/quote-records/second-look', { method: 'POST', credentials: 'same-origin', headers: { ...L.hdr, 'X-Record-Bytes': String(j.length) }, body: new Blob([j, L.buf]) }); r = a.ok ? await a.json() : null; } catch (_) { r = null; }
    if (f._again !== L) return; f._again = null; const un = (r && r.unsure) || [], left = (r && r.unread) || [];
    if (S.form !== f) { f.again = ''; if (un.length || left.length) toast(`${esc(got.fileName || 'The scan')}: check ${esc([...un, ...left].slice(0, 3).map(u => `${u.amount} ${u.text}${(u.other || [])[0] ? ` (or ${u.other[0]})` : ''}`).join(' · '))} with the original`, 'bad', 20000); return; }   // it is saved already: said long enough to be seen
    f.again = r && r.checked ? (un.length || left.length ? 'found' : 'ok') : ''; if (!un.length && !left.length) return sayAgain(f);
    readForm(); const was = t => (L.rec.lines.find(x => String(x.type || '').slice(0, 80) === t) || {}).rate;
    const same = un.filter(u => f.lines.some(l => String(l.type || '').slice(0, 80) === u.text && Number(l.rate || 0) === Number(was(u.text) || 0)));
    f.unsure = same; f.unread = left; f.blur = !!r.blur; markDoubts(f.lines, same);
    const a = document.activeElement, on = a && host.contains(a) ? { n: a.name, row: a.closest && a.closest('[data-ql]')?.dataset.ql, lf: a.dataset.lf, c: a.dataset.qcell ? `[data-qcell="${a.dataset.qcell}"][data-at="${a.dataset.at}"]` : a.dataset.qgap ? `[data-qgap="${a.dataset.qgap}"]` : '' } : null; render();
    const b = on && (on.c ? host.querySelector(on.c) : on.lf ? host.querySelector(`[data-ql="${on.row}"] [data-lf="${on.lf}"]`) : on.n ? host.querySelector(`[data-qform] [name="${on.n}"]`) : null); if (b) b.focus({ preventScroll: true });
    if (same.length || left.length) toast(`Checked a second time: ${same.length + left.length} price${same.length + left.length === 1 ? '' : 's'} to compare with the original`, 'bad');
  }
  const againText = f => ({ on: ' · checking the prices a second time…', ok: ' · every price checked twice' })[f.again] || '';
  function sayAgain(f) { const b = S.form === f && host.querySelector('[data-qform] [data-again]'); if (b) b.textContent = againText(f); }
  function sayReading(f, msg) { f.reading = msg; const b = host.querySelector('[data-qform] .qr-drop b'); if (b) b.textContent = msg; }
  /** the file on the form is one that is saved already: nothing of it is filled in */
  function knownOn(f, got) { f.reading = ''; f.readErr = ''; f.known = got.known; f.knownFile = got.knownFile; f.fileName = got.fileName; f.readBy = ''; toast(`You have this quotation already: ${esc((S.list.find(x => x.id === got.known) || {}).recordNo || '')}`, 'bad', 6000); }
  const tooBig = file => { if (file.size <= 25 * 1024 * 1024) return false; toast(esc(file.name) + ' is over 25 MB', 'bad'); return true; };
  async function scan(file) {
    if (!file || tooBig(file)) return;
    readForm(); S.form.reading = 'Reading ' + file.name + '…'; S.form._paper = file; S.form._open = false; S.form.readErr = ''; render();
    // 1D00: what is read belongs to this form — closed or another one opened meanwhile, it is dropped (it went into the next form)
    const f = S.form;
    try {
      const got = await readQuote(file, msg => { if (S.form === f) sayReading(f, msg); });
      if (S.form !== f) return;
      readForm(); if (got.known && f.replaceOf) { f.reading = ''; f.readErrName = file.name; f.readErr = `This file is saved already in ${(S.list.find(x => x.id === got.known) || {}).recordNo || 'Quote Data'}. Choose the new quotation.`; render(); return; }
      if (got.known) { knownOn(f, got); more(f, got); render(); return; }
      fill(f, got);
      more(f, got);
      toast(got.lines.length ? `✓ ${got.lines.length} fee${got.lines.length > 1 ? 's' : ''} read${got.readBy === 'ai' ? ' by AI' : ''} — check them against the quotation` : 'No fees found in it — type them in', got.lines.length ? 'good' : 'bad'); setTimeout(() => again(f, got), 0);
    } catch (e) { if (S.form !== f) return; readForm(); f.reading = ''; f.readErr = e.message; f.readErrName = file.name; toast(esc(e.message), 'bad'); }
    render();
  }

  /* ── 1D19 · several quotations at once: chosen together (Scan quotations) or dropped on the page. Each is read and opened
     in the form to be checked and saved, one after another; the next one is read while this one is being checked. Nothing
     is saved without a look at it. ── */
  const okFile = f => /\.(pdf|xlsx?|msg|eml|png|jpe?g|webp|tiff?)$/i.test(f.name || '') || /^image\/|^application\/pdf$/.test(f.type || '');
  function take(files) {
    if (!canEdit()) return; const all = [...(files || [])], bad = all.filter(f => !okFile(f)), L0 = all.filter(okFile).filter(f => !tooBig(f)).slice(0, 30);
    if (bad.length) toast(`${esc(bad.map(f => f.name).slice(0, 3).join(', '))}${bad.length > 3 ? ' …' : ''} cannot be read here — a PDF, Excel, Outlook e-mail or photo can`, 'bad');
    if (!L0.length) return;
    if (S.queue) { S.queue.items.push(...L0.map(qItem)); qPaint(); qAhead(); toast(`${L0.length} more added after these`, 'good'); return; }
    if (S.form) {
      if (S.form.reading) { toast('Wait until the file is read', 'bad'); return; }
      if (S.form.id || S.form.replaceOf) { scan(L0[0]); return; }     // a record being changed or replaced: its own new quotation
      // the quotation on the form is kept, the new ones wait behind it; an empty form takes the first one
      if (unsaved()) { S.queue = { i: 0, items: [{ name: S.form.fileName || 'The one below', st: 'on' }, ...L0.map(qItem)] }; render(); qAhead(); toast(`${L0.length} more after this one`, 'good'); return; }
    }
    leaveThen(() => { S.queue = { i: -1, items: L0.map(qItem) }; S.cur = null; qNext(); });
  }
  const qItem = f => ({ file: f, name: f.name, st: 'wait' });
  /** 1D43 · the other quotations of the same e-mail wait behind the one on the page */
  function more(f, got) {
    const L = got.more || []; if (!L.length) return; got.more = [];
    if (f.id || f.replaceOf) { toast(`This e-mail holds ${L.length + 1} quotations: ${esc(got.fileName)} was read. Scan ${esc(L.map(x => x.name).join(', '))} as a new quotation`, 'bad', 15000); return; }
    if (S.queue) { S.queue.items.splice(S.queue.i + 1, 0, ...L.map(qItem)); S.queue.items[S.queue.i].name = got.fileName; } else S.queue = { i: 0, items: [{ name: got.fileName, st: 'on' }, ...L.map(qItem)] };
    toast(`${L.length + 1} quotations in this e-mail: they open one after another`, 'good', 9000); setTimeout(() => { render(); qAhead(); }, 0);
  }
  function qRead(it) {
    if (!it.p) { it.st = it.st === 'on' ? 'on' : 'reading'; it.p = readQuote(it.file, m => { if (it.say) it.say(m); }).then(g => { it.got = g; const Q = S.queue, L = g.more || []; if (L.length && Q && Q.items.includes(it)) { g.more = []; it.name = g.fileName; Q.items.splice(Q.items.indexOf(it) + 1, 0, ...L.map(qItem)); toast(`${L.length + 1} quotations in one e-mail: they open one after another`, 'good', 9000); } }, e => { it.err = e.message || 'It could not be read.'; }).then(() => { if (it.st === 'reading') it.st = 'ready'; qPaint(); }); }
    return it.p;
  }
  /** the one after this is read meanwhile (one at a time) */
  function qAhead() { const Q = S.queue, nx = Q && Q.items[Q.i + 1]; if (nx && !nx.p) { qRead(nx); qPaint(); } }
  function qPaint() { const b = host && host.querySelector('#qrQueue'); if (b) b.innerHTML = queueHtml(); }
  function queueHtml() {
    const Q = S.queue; if (!Q || Q.items.length < 2) return '';
    const word = it => ({ saved: esc(it.no || 'saved'), skipped: 'skipped', on: 'this one', reading: 'reading…', ready: it.err ? 'could not be read' : it.got && it.got.known ? 'saved already' : 'read', wait: 'waiting' })[it.st];
    return `<section class="qr-queue" aria-label="The quotations chosen"><div class="qr-queue-h"><b>Quotation ${Math.max(0, Q.i) + 1} of ${Q.items.length}</b><span><button type="button" class="qr-btn sm" data-qa="qskip">Skip this one</button><button type="button" class="qr-btn sm" data-qa="cancel">Stop here</button></span></div>
      <ol>${Q.items.map(it => `<li class="q-${it.st}${it.err && it.st === 'ready' ? ' q-err' : ''}"${it.st === 'on' ? ' aria-current="step"' : ''}><span>${esc(it.name)}</span><small>${word(it)}</small></li>`).join('')}</ol></section>`;
  }
  async function qNext() {
    const Q = S.queue; if (!Q) return; Q.i++; const it = Q.items[Q.i]; if (!it) return qEnd();
    it.st = 'on'; S.stale = null; const f = { ...blank(true), _paper: it.file || null }, y = window.scrollY; f.reading = it.got || it.err ? '' : 'Reading ' + it.name + '…'; f._kept = Q.i > 0 && y > 0; openForm(f); if (!f._kept) toTop();
    it.say = m => { if (S.form === f) sayReading(f, m); };
    await qRead(it); it.say = null; if (S.form !== f) return;
    readForm(); if (it.got && it.got.known) knownOn(f, it.got); else if (it.got) { fill(f, it.got); if (!String(f.project || '').trim() && S.page === 'proj' && S.proj !== '-') f.project = (projectMap(S.list).get(S.proj) || { name: '' }).name; } else { f.reading = ''; f.readErr = it.err; f.readErrName = it.name; }
    if (Q.items.length === 1) S.queue = null;                      // one file: the usual form, the record opens when it is saved
    render(); qAhead(); const nx = Q.items[Q.i + 1], got = it.got; ((nx && nx.p) || Promise.resolve()).then(() => again(f, got));   // the next file first
  }
  /** this one is saved or skipped: the next one opens; after the last, the list with what was saved */
  async function qDone(st, rec) {
    const Q = S.queue, it = Q.items[Q.i]; it.st = st; if (rec) { it.no = rec.recordNo; it.id = rec.id; }
    S.form = null; S.busy = ''; S.stale = null; S.cur = null; await refresh(true); if (S.queue !== Q) return render();
    if (rec && Q.items[Q.i + 1]) toast(`✓ ${esc(rec.recordNo)} saved — the next one is open`, 'good'); return qNext();
  }
  function qEnd() {
    const Q = S.queue, ok = Q.items.filter(x => x.st === 'saved'), no = Q.items.length - ok.length, L = ok.map(x => S.list.find(r => r.id === x.id)).filter(Boolean);
    if (!ok.length) closeForm();
    else { Object.assign(S, { queue: null, form: null, cur: null, q: '', kind: '', view: 'all', at: 0, marks: new Set(ok.map(x => x.id)), last: ok[ok.length - 1].id, filter: S.filter && L.every(x => x.state === 'Valid') ? 'Valid' : '' });
      const a = L.filter(isLocal).length * 2 > L.length ? 1 : 0; S.sorts.all = 'newest'; put({ a }); NAV.swap({ p: 'list', a }); render(); toTop(); }
    toast(ok.length ? `✓ ${ok.length} quotation${ok.length === 1 ? '' : 's'} saved: ${esc([...new Set(ok.map(x => x.no))].join(', '))}${no ? ` · ${no} not saved` : ''}${L.some(isLocal) && !L.every(isLocal) ? `. ${L.filter(isLocal).length} of them in Local Quotes, ${L.filter(x => !isLocal(x)).length} in Quote records` : ''}` : 'No quotation was saved', ok.length ? 'good' : 'bad');
  }

  /* ── 1D19 · a form with something in it is not left without asking (it was dropped at once) ── */
  const sigOf = f => { const p0 = payloadOf(f); delete p0.rev; return JSON.stringify(p0); };
  /** the form is a page of its own; `from`: the page it was opened from, shown again when it is closed (1D20) */
  function openForm(f, from) {
    const n = NAV.now(); if (!(n && n.p === 'form')) { S.formUp = from || (S.cur ? { p: 'rec', k: S.cur.id, up: place() } : place()); NAV.open({ p: 'form', up: S.formUp }); }
    S.form = f; S.stale = null; S.marks = null; render(); readForm(); f._was = sigOf(f);
  }
  function closeForm() { const up = S.formUp || {}; S.form = null; S.queue = null; S.stale = null; NAV.back(() => { showPage(up); toTop(); }); }
  /** what was saved: its own page in the place of the form (a record that was changed is the page behind the form) */
  function showSaved(rec) {
    const up = S.formUp || {}; S.form = null; S.queue = null; S.stale = null;
    if (up.p === 'rec' && up.k === rec.id) { NAV.back(() => showPage(up)); return; }
    const from = up.p === 'rec' ? up.up || {} : up; NAV.swap({ p: 'rec', k: rec.id, up: from }); put({ ...from, a: areaOf(rec) === 'loc' ? 1 : 0 }); S.cur = rec; S.last = rec.id; S.delAsk = null; S.calc = null; S.ask = null; render(); toTop();
  }
  function unsaved() { const f = S.form; if (!f) return false; readForm(); return !!(S.queue || f.reading || f._was === undefined || sigOf(f) !== f._was); }
  function leaveThen(fn) {
    if (!unsaved()) { S.form = null; S.stale = null; fn(); return; }
    const wait = S.queue ? S.queue.items.length - S.queue.i - 1 : 0;
    const m = document.createElement('div'); m.className = 'qr-modal qr-app'; m.id = 'qrLeave'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrLeaveT');
    m.innerHTML = `<div class="qr-mbox"><h3 id="qrLeaveT">Leave without saving?</h3><p class="qr-msub">${S.form.id ? 'The changes to ' + esc(S.form.recordNo || 'this quote record') + ' are' : 'This quotation is'} not saved yet${wait ? `, and ${wait} more ${wait === 1 ? 'is' : 'are'} waiting to be checked` : ''}.</p>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-lv="go">Leave without saving</button><button type="button" class="qr-btn primary" data-lv="stay">Keep editing</button></div></div>`;
    document.getElementById('qrLeave')?.remove(); document.body.appendChild(m); const from = document.activeElement;
    const end = go => { m.remove(); if (go) { S.queue = null; S.form = null; S.stale = null; fn(); } else try { from && from.focus(); } catch (_) { /* gone */ } };
    m.addEventListener('click', e => { const b = e.target.closest('[data-lv]'); if (b) end(b.dataset.lv === 'go'); else if (e.target === m) end(false); });
    m.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); end(false); } });
    m.querySelector('[data-lv="stay"]').focus();
  }
  /** 1C85 · a saved quote record of the same supplier on the same route (not withdrawn): the new quotation may replace it */
  const supKey = memo(v => norm(String(v || '').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g, '')));
  function conflictsOf(f) {
    const mine = PJ() ? PJ().keys(f.project) : [], other = x => mine.length > 0 && !!String(x.project || '').trim() && !pjAll(x).some(([, n]) => PJ().same(n, f.project));   // 1D49: a quotation for another project number is never written over
    if (!f || !String(f.supplier || '').trim() || !String(f.origin || '').trim() || !String(f.destination || '').trim()) return [];
    const L = C() && C().loads ? C().loads(recOfForm(f)) : [], same = x => !L.length || !recOfForm(f).lines.length || loads1(x).some(k => L.some(q => sameLoad(k, q)));   // 1D22: its LCL quotation stays beside its container quotation
    return S.list.filter(x => x.id !== f.id && x.state !== 'Withdrawn' && supKey(x.supplier) === supKey(f.supplier) && routeKey(x) === routeKey(f) && !other(x) && same(x));
  }

  /* ── 1D44 (asked) · the same quotation scanned a second time: said as soon as the file is chosen (the same file is not even read again) or
     as soon as it is read, asked once more when it is saved, and marked in the list when it is there twice (quote_same.js). ── */
  const SAME = () => window.BMQuoteSame;
  /** the quotations kept that the one on the form is, the surest first: [{x, k}] */
  function sameAs(f) {
    if (!SAME() || f.id || f.replaceOf || f.both) return [];
    if (f.known) { const x = S.list.find(y => y.id === f.known); return x ? [{ x, k: 'file' }] : []; }
    if (!String(f.supplier || '').trim() && !(f.source || {}).sha) return [];
    const T = SAME().among({ ...recOfForm(f), id: '' }, S.list), far = t => otherProject(f, t.x) ? 1 : 0;      // 1D67: the one of the same project first
    return T.map((t, i) => [t, i]).sort((a, b) => a[0].k === b[0].k ? far(a[0]) - far(b[0]) || a[1] - b[1] : a[1] - b[1]).map(q => q[0]);
  }
  const sure = T => T.filter(t => t.k === 'file' || t.k === 'same');
  /** 1D67: the paper is kept for another project than the one on the form: {own: 'PB0967', now: 'PB0968'} */
  function otherProject(f, x) { const own = delFor(x), now = delFor({ project: f.project }); return own.length && now.length && !now.some(n => own.includes(n)) ? { own: own.map(esc).join(', '), now: now.map(esc).join(', ') } : null; }
  const savedBy = x => [x.createdBy ? 'by ' + esc(x.createdBy) : '', x.createdAt ? 'on ' + day(localDay(x.createdAt)) : ''].filter(Boolean).join(' ');
  /** what is the same, in words: how many of the prices, the day, the total */
  function sameWords(f, t) {
    const x = t.x, tot = total1(x), rate = r => (r.lines || []).filter(l => Number(l.rate) > 0).map(l => `${l.currency || 'MYR'}${Number(l.rate).toFixed(2)}`), A = f.known ? [] : rate(recOfForm(f)), B = rate(x), left = [...B]; let n = 0;
    for (const r of A) { const i = left.indexOf(r); if (i >= 0) { left.splice(i, 1); n++; } }
    const all = Math.max(A.length, B.length), facts = [esc(short(x.supplier)), x.quoteDate ? day(x.quoteDate) : '', `${esc(x.origin)} → ${esc(x.destination)}`, tot ? rm(tot.v) : ''].filter(Boolean).join(', ');
    const why = f.known ? 'It is the same file, so it was not read again.' : t.k === 'number' ? `It has the same quotation number${n < all ? `, but ${all - n} of ${all} prices are different` : ''}.` : t.k === 'again' ? 'All prices are the same, only the date is new.' : t.k === 'like' ? 'The day and all prices are the same, only the quotation number is not.' : t.k === 'file' ? 'It is the same file.' : n && n === all ? `All ${all === 1 ? 'the' : all} prices are the same.` : n ? `${n} of ${all} prices are the same.` : 'The day and the total are the same.';
    return { facts, why };
  }
  function sameHtml(f, T) {
    if (!T.length) return ''; const t = T[0], x = t.x, w = sameWords(f, t), known = !!f.known, no = esc(x.recordNo), hard = t.k === 'file' || t.k === 'same';
    const head = hard ? `You have this quotation already: <span class="nb">${no}</span>` : t.k === 'number' ? `${no} has the same quotation number` : t.k === 'again' ? `${no} has the same prices` : `This looks like ${no}`;
    return `<section class="qr-same${hard ? ' hard' : ''}" role="alert"><div><b>${head}</b><p>${w.facts}. ${w.why}${savedBy(x) ? ` Saved ${savedBy(x)}.` : ''}${T.length > 1 ? ` Also: ${T.slice(1).map(q => esc(q.x.recordNo)).join(', ')}.` : ''}</p></div>
      <div class="qr-same-b">${peekBtn(x, 'qr-btn')}<button type="button" class="qr-btn primary" data-qsame="open" data-id="${esc(x.id)}">Open ${no}</button>${known ? '' : `<button type="button" class="qr-btn" data-qsame="replace" data-id="${esc(x.id)}">Replace ${no} with this</button>`}${S.queue && S.queue.items.length > 1 ? '<button type="button" class="qr-btn" data-qa="qskip">Skip this one</button>' : ''}${known ? '<button type="button" class="qr-btn" data-qsame="read">Read it again</button>' : '<button type="button" class="qr-btn" data-qsame="both">It is another quotation</button>'}</div></section>`;
  }
  /** the supplier, the number or a price was typed: asked again without drawing the form again */
  function sayKnown() { const f = S.form, b = f && host.querySelector('#qrSame'); if (!b || f.reading) return; const I = new Set(swapOf(f).map(g => g.x.id)), h = sameHtml(f, sameAs(f).filter(t => !I.has(t.x.id))); if (b.innerHTML !== h) b.innerHTML = h; saySwap(); }
  /** saving one that is there already: asked first. → true when the dialog is open */
  function askSame(f, T) {
    if (!T.length) return false; const t = T[0], x = t.x, no = esc(x.recordNo), w = sameWords(f, t), o = otherProject(f, x);
    document.getElementById('qrTwice')?.remove(); const m = document.createElement('div'); m.className = 'qr-modal qr-app'; m.id = 'qrTwice'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrTwiceT');
    m.innerHTML = `<div class="qr-mbox"><h3 id="qrTwiceT">This quotation is saved already as ${no}</h3><p class="qr-msub">${w.facts}. ${w.why}${savedBy(x) ? ` Saved ${savedBy(x)}.` : ''}</p><p class="qr-msub">${o ? `${no} is for <b>${o.own}</b>. This one is for <b>${o.now}</b>.` : 'Saved a second time, the same price stands twice in Quote Data.'}</p>
      <div class="qr-dacts">${peekBtn(x, 'qr-btn')}<button type="button" class="qr-btn" data-tw="replace">Replace ${no}</button>${o ? `<button type="button" class="qr-btn" data-tw="no">Do not save it</button><button type="button" class="qr-btn primary" data-tw="both">Save it for ${o.now} too</button>` : '<button type="button" class="qr-btn" data-tw="both">Save it as another one</button><button type="button" class="qr-btn primary" data-tw="no">Do not save it again</button>'}</div></div>`;
    document.body.appendChild(m); const from = document.activeElement, end = () => { m.remove(); try { from && from.focus(); } catch (_) { /* gone */ } };
    m.addEventListener('click', e => { const b = e.target.closest('[data-tw]'); if (!b) { if (e.target === m) end(); return; } end(); if (S.form !== f) return; const a = b.dataset.tw;
      if (a === 'both') { f.both = T.map(q => q.x.id); save(true); } else if (a === 'replace') repOpen(f, [x]); else dropSame(x); });
    m.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); end(); } });
    m.querySelector('.primary').focus(); return true;
  }
  /** not saved a second time: the next file, or the one that is there */
  function dropSame(x) { if (S.queue && S.queue.items.length > 1) { qDone('skipped'); return; } S.queue = null; S.form = null; S.stale = null; const y = S.list.find(q => q.id === x.id); if (y) showSaved(y); else closeForm(); }
  async function sameDo(a, id) {
    const f = S.form, x = S.list.find(q => q.id === id); if (!f) return;
    if (a === 'both') { readForm(); f.both = sameAs(f).map(t => t.x.id); render(); return; }
    if (a === 'read' && f.known) { const file = f.knownFile; f.known = ''; f.knownFile = null; if (file) { file.bmAgain = true; const it = S.queue && S.queue.items[S.queue.i]; if (it) { it.p = null; it.got = null; } scan(file); } return; }
    if (!x) return;
    if (a === 'replace') { readForm(); repOpen(f, [x]); return; }
    if (a === 'open') { if (f.known && !S.queue) { dropSame(x); return; } leaveThen(() => { S.queue = null; const y = S.list.find(q => q.id === id); if (y) showSaved(y); }); }
  }
  /* … and in the list: one quotation saved twice */
  const twinMap = once(list => SAME() ? SAME().twins(list) : new Map());
  const twinIds = once(list => { const s = new Set(); for (const [id, t] of twinMap(list)) { s.add(id); s.add(t.x.id); } return s; });
  /** the other one of a quotation saved twice: {x, first: is this the one saved first} */
  function twinOf(x) { const t = twinMap(S.list).get(x.id); if (t) return { x: t.x, first: false }; for (const [id, q] of twinMap(S.list)) if (q.x.id === x.id) { const y = S.list.find(r => r.id === id); if (y) return { x: y, first: true }; } return null; }
  const twinTag = x => { const t = twinMap(S.list).get(x.id); return t ? `<small class="b"><button type="button" class="ql-link t-soon qr-twin" data-qopen="${esc(t.x.id)}" title="The same quotation is saved twice">Same as ${esc(t.x.recordNo)}</button></small>` : ''; };
  function twinHtml(x) {
    const t = twinOf(x); if (!t || !canEdit()) return ''; const no = esc(t.x.recordNo), old = t.first ? x : t.x, late = t.first ? t.x : x;
    // the one to keep: with its document and the most fees, else the one saved first
    const worth = y => ((y.files || []).length ? 100 : 0) + (y.lines || []).length, [keep, copy] = worth(late) > worth(old) ? [late, old] : [old, late];
    const btn = (k, c, main) => `<button type="button" class="qr-btn${main ? ' primary' : ''}" data-qtwin="merge" data-keep="${esc(k.id)}" data-copy="${esc(c.id)}"${S.busy === 'twin' ? ' disabled' : ''}>${main && S.busy === 'twin' ? 'One moment…' : `Keep ${esc(k.recordNo)}`}</button>`;
    const is = y => `${esc(y.recordNo)}: ${(y.lines || []).length} fee${(y.lines || []).length === 1 ? '' : 's'}, ${(y.files || []).length ? 'with its document' : 'no document'}, saved ${y.createdAt ? day(localDay(y.createdAt)) : 'before'}`;
    return `<section class="qr-same hard" role="status"><div><b>This quotation is saved twice: ${esc(x.recordNo)} and ${no}</b><p>${is(old)}.<br>${is(late)}.</p><p>${canDelete() ? 'Choose the one to keep. It takes the document and the project number of the other one, which is deleted.' : 'Ask a manager to make them one, or say that they are two.'}</p></div>
      <div class="qr-same-b">${canDelete() ? btn(keep, copy, true) + btn(copy, keep) : ''}${peekBtn(t.x, 'qr-btn')}<button type="button" class="qr-btn" data-qopen="${esc(t.x.id)}">Open ${no}</button><button type="button" class="qr-btn" data-qtwin="apart" data-keep="${esc(old.id)}" data-copy="${esc(late.id)}">They are two quotations</button></div></section>`;
  }
  async function twinDo(d) {
    if (S.busy) return; const A = S.list.find(x => x.id === d.keep), B = S.list.find(x => x.id === d.copy); if (!A || !B) return; S.busy = 'twin'; render();
    try { await api(`/api/quote-records/${encodeURIComponent(d.qtwin === 'merge' ? A.id : B.id)}/${d.qtwin}`, { body: { other: d.qtwin === 'merge' ? B.id : A.id } });
      const here = S.cur && S.cur.id; S.busy = ''; await refresh(true); if (d.qtwin === 'merge') { const y = S.list.find(x => x.id === A.id); if (here && y) { S.cur = y; const n = NAV.now(); if (n && n.p === 'rec') NAV.swap({ ...n, k: y.id }); } toast(`✓ ${esc(A.recordNo)} is kept, ${esc(B.recordNo)} is gone`, 'good'); } else toast('They are kept as two quotations', 'good'); render(); }
    catch (e) { S.busy = ''; render(); toast(esc(e.message), 'bad'); }
  }

  /* ── 1C85 · Replace: the supplier sent a new quotation. Two ways in — "Scan a new quotation" on a record, or saving a
     quotation of a supplier that already has one on the route (the conflict check). The new quotation is checked in the
     full form first; then "Overwrite QR-0007 with the new quotation?": each fee beside the one it replaces — up (dearer,
     red), down (cheaper, green), unchanged, new, left out — what the quotation comes to before and after for the same
     cargo, and the reason (required). The record keeps its number; the old quotation stays in its history; the managers
     and the COO get an e-mail saying which quotation was replaced, from where to where, which supplier, what changed and
     why. ── */
  async function scanReplace(file) {
    const x = S.cur; if (!file || !x) return;
    if (file.size > 25 * 1024 * 1024) { toast(esc(file.name) + ' is over 25 MB', 'bad'); return; }
    // the new quotation is read into the full form, with the record's supplier and route — then Save asks to overwrite it
    const had = {}; for (const k of ['supplier', 'origin', 'destination', 'originGeo', 'destinationGeo', 'project', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact']) had[k] = x[k] || (k.endsWith('Geo') ? null : '');
    const from = { p: 'rec', k: x.id, up: place() }; S.cur = null; openForm({ ...blank(true), ...had, lines: [blankLine('')], replaceOf: x.id, replaceNo: x.recordNo }, from);
    await scan(file);
  }
  const payloadOf = f => { const r = recOfForm(f); const out = {};
    for (const k of ['supplier', 'origin', 'destination', 'originGeo', 'destinationGeo', 'project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'sstPercent', 'notes', 'currency', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact', 'payment', 'validityNote', 'terms', 'cargo', 'quotedTotal', 'excludes', 'source', 'sstShare', 'sstNote', 'slips', 'lines', 'hiddenLines']) if (r[k] !== undefined) out[k] = r[k];
    if (f.id) { out.id = f.id; out.rev = f.rev || 0; } return out; };   // 1C93: the revision this form was opened on
  function repOpen(f, cands) {
    const pre = cands.find(c => c.id === f.replaceOf) || cands[0];
    S.rep = { cands, x: pre, got: payloadOf(f), form: f, reason: '', busy: false };
    repPaint(); setTimeout(() => document.querySelector('#qrRep [data-rep-reason]')?.focus(), 30);
  }
  /** 1D25 · an edit saved over the quotation kept: what changes is shown and a reason is asked, as for a new quotation (asked) */
  function editAsk(f) {
    const x = S.list.find(r => r.id === f.id); if (!x) return false;
    S.rep = { edit: true, cands: [x], x, got: payloadOf(f), form: f, reason: f.reason || '', busy: false };
    repPaint(); setTimeout(() => document.querySelector('#qrRep [data-rep-reason]')?.focus(), 30); return true;
  }
  const FACTS = [['supplier', 'Supplier'], ['origin', 'From'], ['destination', 'To'], ['quoteRef', 'Quotation no.'], ['quoteDate', 'Quotation date', 1], ['validFrom', 'Valid from', 1], ['validUntil', 'Valid until', 1], ['currency', 'Currency'], ['sstPercent', 'SST %'], ['sstShare', 'Part of the price with SST'], ['mode', 'Mode'], ['direction', 'Direction'], ['term', 'Term'],
    ['pol', 'Port of loading'], ['pod', 'Port of discharge'], ['project', 'Project'], ['consignee', 'Consignee'], ['contact', 'Contact'], ['payment', 'Payment'], ['validityNote', 'Validity'], ['terms', 'Terms'], ['notes', 'Notes'], ['cargo.pkgs', 'Packages'], ['cargo.cbm', 'CBM'], ['cargo.kg', 'Weight (kg)'], ['cargo.text', 'Cargo'], ['quotedTotal.total', 'Their total'], ['quotedTotal.before', 'Their total before SST'], ['quotedTotal.sst', 'Their SST'], ['excludes', 'Not included']];
  const FEE = [['qty', 'Qty'], ['min', 'minimum'], ['sst', 'SST'], ['cond', 'charged'], ['alt', 'alternative'], ['currency', 'currency'], ['fx', 'exchange rate'], ['section', 'heading'], ['kind', 'kind'], ['load', 'load'], ['incl', 'included'], ['pctOf', 'percentage of'], ['note', 'note']];
  /** everything an edit changes besides the rates: [[what, before, after]] */
  function editFacts(x, g, changes) {
    const at = (r, k) => k.split('.').reduce((o, p) => o == null ? o : o[p], r), say = (v, d) => v == null || v === '' || v === false || v === 0 || Array.isArray(v) && !v.length ? '' : v === true ? 'yes' : Array.isArray(v) ? v.join(', ') : d ? day(v) : typeof v === 'object' ? JSON.stringify(v) : String(v).replace(/\s+/g, ' ').trim();
    const out = []; for (const [k, t, d] of FACTS) { const cur = k === 'currency' ? 'MYR' : '', a = say(at(x, k), d) || cur, b = say(at(g, k), d) || cur; if (a !== b) out.push([t, a, b]); }
    for (const c of changes) { if (c.j == null || c.i == null) continue; const a = x.lines[c.j], b = g.lines[c.i]; if (!a || !b) continue;
      if (String(a.type).trim() !== String(b.type).trim()) out.push([c.type, a.type, b.type]);
      for (const [k, t] of FEE) { const none = k === 'currency' ? 'MYR' : k === 'pctOf' && String(b.uom) === '%' ? 'freight' : '', own = (l, r) => /^(CBM|W\/M|KG|TON)$/.test(String(l.uom || '')) && C() ? String(C().qty({ ...l, qty: null }, C().cargoOf(r))) : '1', u = say(a[k]) || (k === 'qty' ? own(a, x) : none), v = say(b[k]) || (k === 'qty' ? own(b, g) : none); if (u !== v) out.push([`${b.type}, ${t}`, u, v]); } }
    return out;
  }
  function editHtml() {
    const R = S.rep, x = R.x, g = R.got, cur = 'MYR', D = window.BMQuoteDiff, all = D ? D.diff(x.lines, g.lines) : [], ch = all.filter(c => c.dir !== 'same'), F = editFacts(x, g, all), ok = String(R.reason || '').trim().length >= 3;
    return `<div class="qr-mbox wide" role="document"><h3 id="qrRepTitle">Overwrite ${esc(x.recordNo)} with your changes?</h3>
      <p class="qr-msub">${esc(x.supplier)}, <b>${esc(x.origin)} → ${esc(x.destination)}</b>. New jobs take the new figures; a job made before keeps its own. The figures of before are kept with the record.</p>
      ${ch.length ? `<div class="qr-mscroll"><table class="qr-table qr-rep-table qr-rep2"><thead><tr><th>Fee</th><th class="num">Now</th><th class="num">After</th><th class="num">Change</th></tr></thead><tbody>${ch.map(c => `<tr class="qd-${c.dir}"><td>${esc(c.type)}</td><td class="num">${c.old != null ? rm(c.old, c.oldCur) : '—'} <small>/ ${esc(C() ? C().unitWord(c.unit) : c.unit)}</small></td><td class="num">${c.new != null ? rm(c.new, c.newCur) : '—'}</td><td class="num">${D.cell(c, cur)}</td></tr>`).join('')}</tbody></table></div>` : ''}
      ${F.length ? `<dl class="qr-mwas qr-mfacts">${F.slice(0, 40).map(([t, a, b]) => `<div><dt>${esc(t)}</dt><dd><s>${esc(a || 'empty')}</s> <b>${esc(b || 'empty')}</b></dd></div>`).join('')}</dl>` : ''}
      ${ch.length || F.length ? '' : '<p class="qr-msub">The order of the fees or a map point changed.</p>'}
      <label class="qr-f qr-reason"><span>Why is it changed? <em>*</em></span><textarea data-rep-reason rows="2" maxlength="300" placeholder="e.g. Typing mistake in the THC, new price agreed by phone" required>${esc(R.reason)}</textarea></label>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-rep="cancel">Back to the form</button><button type="button" class="qr-btn primary danger" data-rep="go" ${ok ? '' : 'disabled'}>Overwrite ${esc(x.recordNo)}</button></div></div>`;
  }
  function repRead() { const m = document.getElementById('qrRep'); const R = S.rep; if (!m || !R) return; const r = m.querySelector('[data-rep-reason]'); if (r) R.reason = r.value; }
  /** 1D22 · what a quotation came to and comes to now, for each load that one of them has a price for: [{k, was, now}] */
  function totalsOf(a, b, cargo) {
    const c = C(), [A, B] = c.routeLoads([a, b]), count = (r, k) => { const o = c.cargoOf(c.forLoad(r, k)); return isBox(k) ? o.conts : isVehicle(k) ? o.trips : 1; };
    // 1D86: one quotation is for 2 containers, the other for 1 (or as many trips): both for as many as the new one
    const as = new Map(A.filter(k => B.includes(k) && count(a, k) !== count(b, k)).map(k => { const n = count(b, k); return [k, { cbm: cargo.cbm, kg: cargo.kg, conts: n, trips: n, own: false, each: true }]; }));
    const at = (r, L, k) => { if (!L.includes(k)) return null; const v = c.forLoad(r, k), e = c.estimate(v, as.get(k) || (isBox(k) && !(cargo.cbm || cargo.kg) ? c.cargoOf(v) : cargo)); return e.total > 0 && !e.noFx.length ? e.total : null; };
    const whole1 = r => { const e = c.estimate(r, cargo); return e.total > 0 && !e.noFx.length ? e.total : null; };
    const T = [...A, ...B.filter(k => !A.includes(k))].map(k => ({ k, was: at(a, A, k), now: at(b, B, k), as: as.get(k) || null })).filter(t => t.was != null || t.now != null);
    return T.length && !T.some(t => t.was != null && t.now != null) ? [{ k: '', was: whole1(a), now: whole1(b) }] : T;
  }
  function repHtml() {
    const R = S.rep, x = R.x, g = R.got, cur = 'MYR';
    const D = window.BMQuoteDiff; const changes = D ? D.diff(x.lines, g.lines) : []; const sum = D ? D.summary(changes) : null;
    // what both quotations come to for the cargo of the new one (or the old one's when the new says none)
    const calc = C(); const cargo = calc ? (g.cargo && (g.cargo.cbm || g.cargo.kg) ? calc.cargoOf(g) : calc.cargoOf(x)) : null;
    // 1D22: load by load — a 40HC with a 40HC; what the new one has no price for is said
    const T = calc ? totalsOf(x, g, cargo) : [], lost = T.filter(t => t.was != null && t.now == null && t.k).map(t => loadName(t.k)), alone = T.length < 2 && !(T[0] && isBox(T[0].k));
    const gone = t => { const d = t.was != null && t.now != null ? Math.round((t.now - t.was) * 100) / 100 : null; return d == null ? '' : Math.abs(d) < 0.005 ? '<span class="qd same">= the same</span>' : `<span class="qd ${d > 0 ? 'up' : 'down'}">${d > 0 ? '▲ +' : '▼ −'}${rm(Math.abs(d), cur)}<b>${t.was ? (d > 0 ? '+' : '') + Math.round(d / t.was * 1000) / 10 + ' %' : ''}</b></span>`; };
    // the supplier named in the file read (its letterhead) — not the name kept from the record
    const who = R.form.readSupplier || g.supplier;
    const named = !who || supKey(who) === supKey(x.supplier) || supKey(who).includes(supKey(x.supplier)) || supKey(x.supplier).includes(supKey(who));
    const rows = changes.map(c => `<tr class="qd-${c.dir}"><td>${esc(c.type)}${c.oldType && norm(c.oldType) !== norm(c.type) ? `<small>was “${esc(c.oldType)}”</small>` : ''}${c.section && norm(c.section) !== norm(c.type) ? `<small>${esc(c.section)}</small>` : ''}</td>
      <td class="num">${c.old != null ? rm(c.old, c.oldCur) : '—'} <small>/ ${esc(C() ? C().unitWord(c.unit) : c.unit)}</small></td><td class="num">${c.new != null ? rm(c.new, c.newCur) : '—'}</td><td class="num">${D ? D.cell(c, cur) : ''}</td></tr>`).join('');
    const ok = String(R.reason || '').trim().length >= 3;   // a misread letterhead is warned about, not blocked
    const was = (a, b) => (a || '—') === (b || '—') ? `<b>${esc(b || '—')}</b>` : `<s>${esc(a || '—')}</s> <b>${esc(b || '—')}</b>`;
    return `<div class="qr-mbox wide" role="document"><h3 id="qrRepTitle">Overwrite ${esc(x.recordNo)} with the new quotation?</h3>
      <p class="qr-msub">${esc(x.supplier)} already has ${R.cands.length > 1 ? R.cands.length + ' quote records' : esc(x.recordNo)} for <b>${esc(x.origin)} → ${esc(x.destination)}</b>. Replace it — the record keeps its number and the old quotation stays in its history — or keep both.</p>
      ${R.cands.length > 1 ? `<div class="qr-mpick" role="radiogroup" aria-label="Which quote record it replaces">${R.cands.map(c => `<button type="button" role="radio" aria-checked="${c.id === x.id}" class="qr-chip${c.id === x.id ? ' on' : ''}" data-rep-pick="${esc(c.id)}">${esc(c.recordNo)} · ${esc(stWords(c))}${c.quoteRef ? ' · ' + esc(c.quoteRef) : ''}</button>`).join('')}</div>` : ''}
      ${named ? '' : `<p class="qr-mwarn" role="alert">The file reads like <b>${esc(who)}</b>'s quotation, ${esc(x.recordNo)} is <b>${esc(x.supplier)}</b>'s — check the file; if it is another supplier's, go back and save it as a new quote record.</p>`}
      <dl class="qr-mwas"><div><dt>Quotation no.</dt><dd>${was(x.quoteRef, g.quoteRef)}</dd></div><div><dt>Quotation date</dt><dd>${was(x.quoteDate ? day(x.quoteDate) : '', g.quoteDate ? day(g.quoteDate) : '')}</dd></div>
       <div><dt>Valid until</dt><dd>${was(x.validUntil ? day(x.validUntil) : '', g.validUntil ? day(g.validUntil) : '')}</dd></div><div><dt>SST</dt><dd>${was(String(x.sstPercent || 0) + ' %', String(g.sstPercent || 0) + ' %')}</dd></div>
       ${T.map(t => `<div class="qr-mtot"><dt>${esc(alone ? 'For ' + cargoWords(cargo) : loadName(t.k, true) + (forWords(t.as || cargo, t.k) ? ', ' + forWords(t.as || cargo, t.k) : ''))}</dt><dd><s>${t.was == null ? 'not quoted' : rm(t.was, cur)}</s> <b>${t.now == null ? 'no price' : rm(t.now, cur)}</b> ${gone(t)}</dd></div>`).join('')}</dl>
      ${lost.length ? `<p class="qr-mwarn" role="alert">The new quotation has no price for ${esc(lost.join(', ').replace(/, ([^,]*)$/, ' and $1'))}. To keep ${lost.length === 1 ? 'that price' : 'those prices'}, ${R.form.replaceOf ? 'go back and save it as a new quote record' : 'keep both'}.</p>` : ''}${sum && D ? D.chips(sum) : ''}
      <div class="qr-mscroll"><table class="qr-table qr-rep-table qr-rep2"><thead><tr><th>Fee</th><th class="num">${esc(x.recordNo)} (now)</th><th class="num">New quotation</th><th class="num">Change</th></tr></thead><tbody>${rows || '<tr><td colspan="4">No fees to compare</td></tr>'}</tbody></table></div>
      <label class="qr-f qr-reason"><span>Why is it replaced? <em>*</em></span><textarea data-rep-reason rows="2" maxlength="300" placeholder="e.g. Requote — the crane option is dropped; new rates from 23 Nov" required>${esc(R.reason)}</textarea></label>
      <p class="qr-mtell">The managers and the COO get an e-mail: which quotation was replaced, ${esc(x.origin)} → ${esc(x.destination)}, ${esc(x.supplier)}, each rate that changed, and why.</p>
      <div class="qr-dacts"><button type="button" class="qr-btn qr-peekb" data-qpeek="${esc(x.id)}">View ${esc(x.recordNo)}</button><button type="button" class="qr-btn" data-rep="cancel">Back to the form</button>${R.form.replaceOf ? '' : `<button type="button" class="qr-btn" data-rep="keep" ${R.busy ? 'disabled' : ''}>Keep both — save as a new record</button>`}<button type="button" class="qr-btn primary danger" data-rep="go" ${ok && !R.busy ? '' : 'disabled'}>${R.busy === 'go' ? 'Replacing…' : 'Overwrite ' + esc(x.recordNo)}</button></div></div>`;
  }
  const cargoWords = c => { const p = []; if (c && c.cbm) p.push(c.cbm + ' CBM'); if (c && c.kg) p.push(Number(c.kg).toLocaleString('en-MY') + ' kg'); return p.length ? p.join(' · ') : 'one shipment'; };
  function repPaint() {
    let m = document.getElementById('qrRep');
    if (!S.rep) { if (m) { m.remove(); try { S.repBack && S.repBack.focus(); } catch (_) { /* gone */ } } return; }
    if (!m) { m = document.createElement('div'); m.id = 'qrRep'; m.className = 'qr-modal qr-app'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrRepTitle'); document.body.appendChild(m); repBind(m); }
    const a = document.activeElement, keep = a && m.contains(a) && a.dataset.repReason !== undefined ? { s: a.selectionStart, e: a.selectionEnd } : null;
    m.innerHTML = S.rep.edit ? editHtml() : repHtml();
    if (keep) { const i = m.querySelector('[data-rep-reason]'); if (i) { i.focus(); try { i.setSelectionRange(keep.s, keep.e); } catch (_) { /* gone */ } } }
  }
  const toldWords = told => (told || []).length ? ' — e-mailed ' + told.map(t => { const r = String(t.role || '').toLowerCase(); return `${esc(t.name)}${r ? ' (' + esc(r === 'coo' ? 'COO' : r.charAt(0).toUpperCase() + r.slice(1)) + ')' : ''}`; }).join(', ') : '';
  function repBind(m) {
    m.addEventListener('click', async e => {
      if (e.target === m) { S.rep = null; repPaint(); return; }
      const p = e.target.closest('[data-rep-pick]'); if (p) { repRead(); S.rep.x = S.rep.cands.find(c => c.id === p.dataset.repPick) || S.rep.x; repPaint(); return; }
      const b = e.target.closest('[data-rep]'); if (!b || b.disabled) return;
      repRead(); const R = S.rep; const a = b.dataset.rep;
      if (a === 'cancel') { S.rep = null; repPaint(); return; }
      if (a === 'keep') { S.rep = null; repPaint(); await save(true); return; }
      if (a === 'go') {
        const why = String(R.reason || '').trim();
        if (why.length < 3) { toast(R.edit ? 'Write why it is changed' : 'Write why it is replaced', 'bad'); return; }
        if (R.edit) { S.rep = null; repPaint(); if (S.form !== R.form) return; R.form.reason = why; await save('sure'); return; }
        R.busy = 'go'; repPaint();
        try {
          const d = await api(`/api/quote-records/${encodeURIComponent(R.x.id)}/replace`, { body: { reason: why, record: { ...R.got, project: (R.form || {}).project || R.x.project || '', currency: R.got.currency || R.x.currency || 'MYR', lines: R.got.lines } } });
          if (R.form && R.form._file) await keepDoc(d.record.id, R.form._file);   // 1D41: the new quotation's own file; the old one stays under it
          S.rep = null; repPaint(); if (S.queue) { await qDone('saved', d.record); return; }
          S.form = null; await refresh(true); showSaved(S.list.find(r => r.id === d.record.id) || d.record);
          toast(`✓ ${esc(d.record.recordNo)} replaced — the old quotation is kept in its history${toldWords(d.told)}`, 'good');
        } catch (err) { R.busy = false; repPaint(); toast(esc(err.message), 'bad'); }
      }
    });
    m.addEventListener('input', e => { if (!S.rep || !e.target.matches('[data-rep-reason]')) return; repRead();
      const go = m.querySelector('[data-rep="go"]'); if (go) go.disabled = String(S.rep.reason).trim().length < 3; });
    m.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); S.rep = null; repPaint(); } });
  }
  /** what the record had before each replacement — newest first */
  /** 1C87 · the figures before each edit that changed the rates or the validity — kept, never lost (asked) */
  function editsHtml(x) {
    const E = (x.edits || []).filter(h => h && typeof h === 'object'); if (!E.length) return '';
    return `<details class="qr-hist qr-edits"><summary>Edited ${E.length} time${E.length === 1 ? '' : 's'} — the figures before each edit are kept</summary><ol>${E.map(h => `<li><div class="qr-hist-top"><b>${day(localDay(h.editedAt))}</b> · ${esc(h.editedBy || '')}${h.reason ? `<span class="qr-hist-why">“${esc(h.reason)}”</span>` : ''}</div>
      <div class="qr-hist-was">Before: ${esc(h.quoteRef || 'no quotation no.')}${h.validUntil ? ' · valid ' + (h.validFrom ? day(h.validFrom) + ' – ' : 'until ') + day(h.validUntil) : ''}${h.sstPercent ? ' · SST ' + esc(h.sstPercent) + '%' : ''}</div>
      <div class="qr-hist-lines">${(h.lines || []).slice(0, 8).map(l => `${esc(l.type)} <i>${l.qty ? esc(l.qty) + ' × ' : ''}${rmRate(l.rate, l.currency)}</i>`).join(' · ')}${(h.lines || []).length > 8 ? ' …' : ''}</div></li>`).join('')}</ol></details>`;
  }
  function historyHtml(x) {
    const H = (x.history || []).filter(h => h && typeof h === 'object'); if (!H.length) return editsHtml(x);
    const cur = 'MYR'; const D = window.BMQuoteDiff;
    const cg = t => [t.cbm ? t.cbm + ' CBM' : '', t.kg ? Number(t.kg).toLocaleString('en-MY') + ' kg' : ''].filter(Boolean).join(' · ') || 'one shipment';
    // 1C85: each replacement with what changed — the whole quotation for the same cargo, and rate by rate
    return `<details class="qr-hist"><summary>Replaced ${H.length} time${H.length === 1 ? '' : 's'} — earlier quotations</summary><ol>${H.map(h => { const t = h.totals || {}; const ch = (h.changes || []).filter(c => c.dir !== 'same');
      return `<li><div class="qr-hist-top"><b>${day(localDay(h.replacedAt))}</b> · ${esc(h.replacedBy || '')}<span class="qr-hist-why">“${esc(h.reason || '')}”</span></div>
      <div class="qr-hist-was">Was: ${esc(h.quoteRef || 'no quotation no.')}${h.validUntil ? ' · valid ' + (h.validFrom ? day(h.validFrom) + ' – ' : 'until ') + day(h.validUntil) : ''}${(h.source || {}).name ? ' · ' + esc(h.source.name) : ''}</div>
      ${t.was || t.now ? `<div class="qr-hist-tot">For ${esc(cg(t))}: ${(t.loads || [t]).map(v => `${v.load && (t.loads || isBox(v.load)) ? esc(loadName(v.load)) + ' ' : ''}<s>${v.was == null ? 'not quoted' : rm(v.was, cur)}</s> → <b>${v.now == null ? 'no price' : rm(v.now, cur)}</b>`).join(', ')}</div>` : ''}
      ${h.changeSummary ? `<div class="qr-hist-sum">${esc(h.changeSummary)}</div>` : ''}
      ${ch.length && D ? `<ul class="qr-hist-ch">${ch.slice(0, 12).map(c => `<li><span>${esc(c.type)}</span>${D.cell({ ...c, diff: c.diff }, cur)}${c.old != null || c.new != null ? `<small>${c.old != null ? rm(c.old, c.oldCur) : '—'} → ${c.new != null ? rm(c.new, c.newCur) : '—'}</small>` : ''}</li>`).join('')}${ch.length > 12 ? `<li><small>… and ${ch.length - 12} more</small></li>` : ''}</ul>`
        : `<div class="qr-hist-lines">${(h.lines || []).slice(0, 8).map(l => `${esc(l.type)} <i>${rmRate(l.rate, l.currency)}</i>`).join(' · ')}${(h.lines || []).length > 8 ? ' …' : ''}</div>`}</li>`; }).join('')}</ol></details>${editsHtml(x)}`;
  }
  async function save(asNew) {
    readForm(); const f = S.form; if (!f || f.reading || S.busy) return;
    // 1D29: what is missing is said, and the page goes there
    const miss = (at, say) => { toast(say, 'bad'); const i = typeof at === 'string' ? host.querySelector(at.replace('[name=', '[data-qgap=')) || host.querySelector(at) : at; if (i && i.closest('#qrAll[hidden],.qr-opt')) openAll(); if (i) { i.scrollIntoView({ block: 'center', behavior: 'smooth' }); i.focus({ preventScroll: true }); } };
    if (!f.supplier.trim()) { miss('[name="supplier"]', 'Write the supplier name'); return; }
    if (!String(f.project || '').trim()) { miss('[name="project"]', 'Write the project number, e.g. PB0923. A job with the same number finds this quotation'); return; }   // 1D41 (asked)
    if (!f.origin.trim() || !f.destination.trim()) { miss(f.origin.trim() ? '[name="destination"]' : '[name="origin"]', 'Write From and To — pick them from the suggestions so jobs on this route find the record'); return; }
    const rec = recOfForm(f);
    if (!rec.lines.length) { miss('[data-lf="type"]', 'Add the fees — scan the quotation or type them'); return; }
    if (rec.lines.some(l => String(l.type || '').trim() && (l.rate == null || l.rate === 0) && !l.cond)) { const i = f.lines.findIndex(l => String(l.type || '').trim() && !(parseFloat(String(l.rate || '').replace(/,/g, '')) > 0) && !l.cond); miss(host.querySelector(`[data-ql="${i}"] [data-lf="rate"]`), 'A fee has no rate — type it, or set “Charged” to included, if incurred, at cost or to be advised'); return; }
    // 1C85: the same supplier already has a quotation on this route → replace it (with a reason) or keep both
    const whole = g => g.x.id === f.replaceOf && SW().empty(g, f.swap), swaps = f.id ? [] : swapOf(f).filter(g => !whole(g)), inSwap = new Set(swaps.map(g => g.x.id)), picks = swaps.length ? SW().picks(swaps, f.swap) : [];   // 1D55: said and ticked on the form already
    if (!f.id && asNew !== true && askSame(f, sameAs(f).filter(t => t.k !== 'again' && t.k !== 'like' && !inSwap.has(t.x.id)))) return;   // 1D44
    if (!f.id && asNew !== true) { const c = conflictsOf(f).filter(x => !inSwap.has(x.id)), old = f.replaceOf && !inSwap.has(f.replaceOf) && !c.some(x => x.id === f.replaceOf) && S.list.find(x => x.id === f.replaceOf); if (old) c.unshift(old);   // 1D44: “Replace Q…” with other loads or another route was saved as one more quotation, the old one left as it was
      if (c.length) { repOpen(f, c); return; } }
    if (f.id && !asNew && (f._was === undefined || sigOf(f) !== f._was) && editAsk(f)) return;   // 1D25: an edit is asked for too, with its reason
    S.busy = 'save'; render();
    try {
      if (!f.id && !f.newId && window.BMSession) f.newId = BMSession.id();   // 1D21: sent again after a lost answer it is the same record
      const d = await api('/api/quote-records', { body: f.id ? { ...payloadOf(f), reason: f.reason || '' } : { ...payloadOf(f), newId: f.newId, askSame: true, apart: [...new Set([...(f.both || []), ...inSwap, ...(asNew === true ? conflictsOf(f).map(x => x.id) : [])])], ...(picks.length ? { supersede: picks } : {}), ...(f.rev ? { rev: f.rev } : {}) } });
      if (f._file) { const F = await keepDoc(d.record.id, f._file); if (F) { d.record.files = F; f._file = null; } }   // 1D41
      if (S.queue && S.form === f) { await qDone('saved', d.record); return; }   // 1D19: the next quotation chosen
      const back = f.fromTrip || null;
      S.form = null; S.busy = ''; S.stale = null; S.back = back; await refresh(true); showSaved(S.list.find(x => x.id === d.record.id) || d.record);
      { const y = S.list.find(q => q.id === d.record.id) || d.record, k = stKey(y);   // 1D21: an ended quotation is kept for its price, a job does not take it
        toast(`✓ ${esc(d.record.recordNo)} saved — ${k === 'expired' ? `it ended on ${day(y.validUntil)}, so jobs do not use it` : k === 'future' ? `jobs can use it from ${day(startOf(y))}` : 'jobs on this route can use it'}`, 'good'); }
    } catch (e) {
      S.busy = '';
      if (e.status === 409 && e.data && e.data.same && S.form === f) { const mine = S.form; await refresh(true); S.form = mine; render(); const T = e.data.same.map(q => ({ x: S.list.find(r => r.id === q.id), k: q.k })).filter(q => q.x); if (T.length) askSame(f, T); else toast(esc(e.message), 'bad'); return; }   // 1D44: somebody saved it meanwhile
      if (e.status === 409 && e.data && e.data.conflict && S.form) { S.stale = { ...e.data.conflict }; render(); host.querySelector('.qr-changed')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); toast('Not saved — someone else changed this quote record meanwhile', 'bad'); return; }
      if (e.status === 404 && S.form && S.form.id) { S.stale = { gone: true }; render(); host.querySelector('.qr-changed')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); toast('Not saved — this quote record was deleted meanwhile', 'bad'); return; }
      render(); toast(esc(e.message), 'bad');
    }
  }
  async function act(a, sec_) {
    const x = S.cur;
    if (a === 'new' || a === 'newsup') { const s = a === 'newsup' && supIn(S.sup), last = s && s.rows.find(r => r.contact); S.cur = null; S.queue = null;
      openForm({ ...blank(), ...(inLoc() ? { mode: 'Land', direction: 'Domestic' } : {}), ...(s ? { supplier: s.name, contact: last ? last.contact : '' } : {}) }); toTop(); host.querySelector(s ? '[name="origin"]' : '[name="supplier"]')?.focus({ preventScroll: true }); return; }
    if (a === 'stalemine' && S.form && S.stale && !S.stale.gone) { readForm(); S.form.rev = S.stale.rev; S.stale = null; return save(true); }   // 1C93
    if (a === 'staletheirs' && S.form) { const id = S.form.id; S.form = null; S.stale = null; await refresh(true); const r = S.list.find(q => q.id === id); if (r) showSaved(r); else closeForm(); toast('Their version is shown — your changes were dropped', 'good'); return; }
    if (a === 'gonenew' && S.form) { readForm(); S.form.id = ''; S.form.rev = 0; S.form.recordNo = ''; S.stale = null; const mine = S.form; await refresh(true); S.form = mine; return save(); }   // the list first: the deleted one is no longer offered to be replaced
    if (a === 'cancel') { const trip = S.form && S.form.fromTrip;   // 1D19: asked first when something would be lost; the page the form was opened from is shown again
      leaveThen(() => { if (trip && window.BMRequestView && BMRequestView.openRequest) { NAV.swap({ p: 'list' }); S.cur = null; put({}); render(); BMRequestView.openRequest(trip.id); return; } closeForm(); }); return; }
    if (a === 'back1') return back();
    if (a === 'tolist') return toList();
    if (a === 'ended') { S.ended = !S.ended; render(); return; }
    if (a === 'moref') { S.moreF = !S.moreF; render(); return; }
    if (a === 'qskip' && S.queue) return qDone('skipped');
    if (a === 'readroute' && S.form && S.form.readRoute) { readForm(); Object.assign(S.form, { origin: S.form.readRoute.origin, destination: S.form.readRoute.destination, originGeo: null, destinationGeo: null, readRoute: null }); render(); return; }
    if (a === 'export') return exportList();
    if (a === 'askclose') { S.ask = null; S.askSup = ''; render(); return; }
    if (a === 'back') { const trip = S.back; S.back = null; render(); if (trip && window.BMRequestView) BMRequestView.openRequest(trip.id); return; }
    if (a === 'addline') { readForm(); const L0 = S.form.lines; const sec = sec_ != null ? sec_ : (L0.length ? L0[L0.length - 1].section || '' : '');
      let at = -1; L0.forEach((l, i) => { if (String(l.section || '').trim() === String(sec).trim()) at = i; });
      const pre = at >= 0 ? L0[at] : null; const nl = { ...blankLine(sec), uom: pre ? pre.uom : unitOf(S.form.mode), sst: pre ? !!pre.sst : false };
      if (at >= 0) L0.splice(at + 1, 0, nl); else L0.push(nl); render();
      host.querySelector(`[data-ql="${at >= 0 ? at + 1 : L0.length - 1}"] [data-lf="type"]`)?.focus(); return; }
    if (a === 'addsec') { readForm(); S.form.lines.push(blankLine('New heading', S.form.mode)); render(); const i = host.querySelectorAll('[data-secname]'); const last = i[i.length - 1]; if (last) { last.focus(); last.select(); } return; }
    if (a === 'calcreset') { S.calc = null; render(); return; }
    if (a === 'lorrylists') { window.BMLorryView && BMLorryView.show(); return; }
    if (a === 'hidden') { S.hidOpen = !S.hidOpen; render(); return; }
    if (a === 'delask' && S.cur && canDelete()) { S.delAsk = S.cur.id; render(); host.querySelector('[data-qa="delno"]')?.focus(); host.querySelector('.qr-delask')?.scrollIntoView({ block: 'nearest' }); return; }
    if (a === 'delno') { S.delAsk = null; render(); return; }
    if (a === 'delyes' && S.cur && S.delAsk === S.cur.id) {
      const x0 = S.cur; S.busy = 'del'; render();
      try { await api(`/api/quote-records/${encodeURIComponent(x0.id)}/delete`, { body: sec_ ? { for: sec_ } : {} }); S.busy = ''; S.delAsk = null; await refresh(true); back(); toast(sec_ ? `${esc(x0.recordNo)} is deleted for ${esc(sec_)}` : `${esc(x0.recordNo)} deleted`, 'good'); }
      catch (e) { S.busy = ''; render(); toast(esc(e.message), 'bad'); }
      return; }
    if (a === 'showother') { Object.assign(S, { filter: '', view: 'all', at: 0, fTouched: true }); render(); return; }
    if (a === 'showall') { Object.assign(S, { filter: '', q: '', kind: '', at: 0, fTouched: true }); render(); return; }
    if (a === 'reload') { S.error = ''; S.loaded = false; render(); refresh(); return; }
    if (!x) return;
    if (a === 'edit') {
      // 1C93: the form starts from the record as it is stored now — the list may be from a while ago
      S.stale = null; const was = x.rev || 0; await refresh();
      const y = S.list.find(r => r.id === x.id);
      if (!y) { back(); toast('This quote record was deleted by someone else', 'bad'); return; }
      S.cur = y; const f = { ...blank(), ...y, cargo: { ...(y.cargo || {}) }, quotedTotal: { ...(y.quotedTotal || {}) }, lines: formLines(y.lines), hiddenLines: (y.hiddenLines || []).map(l => ({ ...l })), fileName: (y.source || {}).name || '', sstPercent: String(y.sstPercent || ''), sstAmt: y.sstShare && C() ? C().estimate(y).sst.toFixed(2) : '' }; openForm(f); toTop();
      if ((y.rev || 0) !== was) { const w = whenTxt(y.revAt); toast(`Shows the latest version — ${esc(y.revBy || 'someone else')} changed it${w ? ' at ' + esc(w) : ''}`, 'good'); }
      return;
    }
    try {
      if (a === 'review') { if (S.reviewing) return; S.reviewing = true; host.querySelectorAll('[data-bm-review]').forEach(b => { b.disabled = true; b.textContent = 'Saving…'; }); let d; try { d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/review`, { body: { note: '' } }); } finally { S.reviewing = false; } toast('✓ Marked as reviewed — everyone can see it', 'good'); S.cur = d.record; }
      if (a === 'withdraw' || a === 'restore') { if (a === 'withdraw' && !(window.BMAsk ? await BMAsk.yes({ title: `Withdraw ${x.recordNo}?`, rows: [['Supplier', x.supplier]], text: 'New jobs stop offering it. It is kept and can be restored.', button: 'Withdraw', no: 'Keep it' }) : confirm(`Withdraw ${x.recordNo}? New jobs stop offering it; it is kept and can be restored.`))) return; const d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/${a}`, { body: {} }); S.cur = d.record; toast(a === 'withdraw' ? 'Withdrawn' : 'Restored'); }
      await refresh();
    } catch (e) { toast(esc(e.message), 'bad'); if (a === 'review') render(); }
  }
  function bind() {
    host.addEventListener('click', e => {
      const pjs = e.target.closest('[data-qpjsave]'); if (pjs) return saveProject(pjs.dataset.qpjsave); if (e.target.closest('.ql-setpj')) return;
      if (e.target.closest('a[target="_blank"]')) return;   // 1D41: the document opens, not the quotation
      const df = e.target.closest('[data-qdel]'); if (df) { e.stopPropagation(); return delFee(df.dataset); }   // 1D57
      const lq = e.target.closest('[data-locjob],[data-locmore],[data-locrt],[data-locfold],[data-locroute],[data-locst],[data-locsize],[data-locclear],[data-locopen]'); if (lq) return localClick(lq);   // 1D45
      const pd = e.target.closest('[data-qpjdel]'); if (pd) { e.stopPropagation(); return askDelProject(pd.dataset.qpjdel); }   // 1D64
      const gn = e.target.closest('[data-qgone]'); if (gn) return goneDo(gn.dataset.qgone, gn.dataset.id);   // 1D55
      const sw = e.target.closest('[data-qswap]'); if (sw) return swapDo(sw.dataset);
      const sa = e.target.closest('[data-qswapall]'); if (sa && S.form) { (S.form._swapAll = S.form._swapAll || new Set()).add(sa.dataset.qswapall); return saySwap(); }
      const sm = e.target.closest('[data-qsame]'); if (sm) return sameDo(sm.dataset.qsame, sm.dataset.id);   // 1D44
      const tw = e.target.closest('[data-qtwin]'); if (tw) return twinDo(tw.dataset);
      const t = e.target.closest('[data-qa],[data-qhide],[data-qshow],[data-qfhide],[data-qfshow],[data-qopen],[data-qf],[data-qrm],[data-qview],[data-qpage],[data-qload1],[data-qstep],[data-qcxview],[data-qroute],[data-qproj],[data-qarea],[data-qpjob],[data-qshare],[data-qsharego],[data-qshareno1],[data-qshareoff],[data-qsup],[data-qcxgrp],[data-qcxsup],[data-qcxsupall],[data-qcxpage],[data-qask],[data-qaskall],[data-qjob],[data-qasksend],[data-qasklink],[data-qmorefee],[data-fgmore],[data-fgjoin],[data-fgrm]'); if (!t || !host.contains(t) || t.disabled) return;
      const d = t.dataset;
      // 1D20: the list — how it is looked at, which way, its pages; a route, a supplier, a quotation on a page of its own
      if (d.qview !== undefined) { S.view = d.qview; S.at = 0; S.marks = null; keep('bm.qr.view', S.view); render(); return; }
      if (d.qpage !== undefined) { S.at = +d.qpage; NAV.swap({ ...place(), at: S.at }); render(); host.querySelector('.ql-list')?.scrollIntoView({ block: 'start' }); return; }
      if (d.qstep !== undefined) { const n = Number(d.qstep), sel = `[data-qstep="${d.qstep}"]`; clearTimeout(S._mt); const g = S.page === 'route' && S._cx && S._cx.grp, own = g ? papersN(g.rows, g.load) : 0; if (askFor(n ? { n: (v => v > 1 || own > 1 ? v : 0)(Math.min(999, Math.max(1, (S.many.n || own || 1) + n))) } : { cbm: 0, kg: 0 })) { render(); const b = host.querySelector(sel); if (b && !b.disabled) b.focus(); } return; }   // 1D24: one more, one less
      if (d.qload1 !== undefined) { S.load = d.qload1; S.calc = null; const n = NAV.now(); if (n && n.p === 'rec') NAV.swap({ ...n, l: S.load }); render(); return; }
      if (d.qcxview !== undefined) { S.cxView = d.qcxview; keep('bm.qr.cxview', S.cxView); render(); return; }
      if (d.qroute !== undefined) return openRoute(d.qroute, d.qg);
      if (d.qproj !== undefined) return openProj(d.qproj, d.area);
      if (d.qarea !== undefined) { const f = d.f; if (f === undefined) S.q = ''; toList(d.qarea); if (f !== undefined) { S.filter = f; S.fTouched = true; } render(); return; }
      if (d.qpjob !== undefined) return startProject(d.qpjob, d.r);
      if (d.qshare !== undefined) return openShare(d.qshare, d.ids.split(',').filter(Boolean));   // 1D49
      if (d.qsharego !== undefined) return saveShare(d.qsharego);
      if (d.qshareno1 !== undefined) return openShare(S.share && S.share.at, []);
      if (d.qshareoff !== undefined) return dropShare(d.qshareoff);
      if (d.qsup !== undefined) return openSup(d.qsup);
      if (d.qaskall !== undefined) { if (S.page === 'sup' && S.sup === d.qaskall && !S.cur) { S.askSup = S.askSup ? '' : d.qaskall; S.askTx = null; render(); if (S.askSup) host.querySelector('[data-qasktx]')?.focus({ preventScroll: true }); return; } return openSup(d.qaskall, true); }
      if (d.qcxgrp !== undefined) { S.cxGroup = d.qcxgrp; S.cxPage = null; S.lastLine = S.route + '|' + S.cxGroup; NAV.swap(place()); render(); return; }   // 1C87: a like-for-like comparison on the route
      if (d.qcxpage !== undefined) { if (S.cxPage) S.cxPage.n += +d.qcxpage; render(); return; }   // 1D19
      if (d.qcxsup !== undefined || d.qcxsupall !== undefined) {   // 1C87: leave a supplier out of the comparison (or put it back)
        const X = S._cx; if (!X) return; if (d.qcxsupall !== undefined) X.hide.clear(); else if (X.hide.has(d.qcxsup)) X.hide.delete(d.qcxsup); else X.hide.add(d.qcxsup);
        setHide(X.key, X.hide); S.cxPage = null; render(); if (d.qcxsup !== undefined) [...host.querySelectorAll('[data-qcxsup]')].find(b => b.dataset.qcxsup === d.qcxsup)?.focus({ preventScroll: true }); return; }
      // 1D19: the message to the supplier, a job on the route, the rest of a fee
      if (d.qask !== undefined) { const x = S.list.find(r => r.id === paperId(d.qask)); if (!x) return; if (!S.cur || S.cur.id !== x.id) return openRec(x, true); S.ask = S.ask === x.id ? null : x.id; render(); if (S.ask) host.querySelector('[data-qasktx]')?.focus({ preventScroll: true }); return; }
      if (d.qa === 'askroute') { const x = viewAt(d.rec), w = x && jobWant(x); if (x) window.BMLorryView.asked({ ask: { ...askFill(x, '', w.load), n: String(w.n || w.trips || 1), ...(w.cbm ? { cbm: String(w.cbm) } : {}), ...(w.kg ? { kg: String(w.kg) } : {}) } }); return; }
      if (d.qasklink) { const x = viewAt(d.qasklink); if (x) window.BMLorryView.asked({ ask: askFill(x, x.supplier, loadOn(x)) }); return; }
      if (d.qasksend !== undefined) { const b = host.querySelector('[data-qasktx]'), s = !S.cur && supIn(S.sup); if (!b || !S.cur && !s) return;
        window.BMQuoteData.send(d.qasksend, b.value, { phone: window.BMQuoteData.mobile(S.cur ? S.cur.contact : s.rows.map(x => x.contact || '').join(' ')), subject: S.cur ? 'Updated rates: ' + S.cur.origin + ' to ' + S.cur.destination + (S.cur.quoteRef ? ' (' + S.cur.quoteRef + ')' : '') : 'Updated rates' }).then(ok => { if (d.qasksend === 'copy') toast(ok ? '✓ Copied' : 'It could not be copied — select the words and press Ctrl C', ok ? 'good' : 'bad'); }); return; }
      if (d.qjob !== undefined) { const x = viewAt(d.qjob), r = x && routeOf(x); if (x && !window.BMQuoteData.startJob({ ...x, direction: wayFor(x, r), want: jobWant(x), project: S.cur && S.cur.id === x.id ? numberFor(x) : S.page === 'route' && S._cx && S._cx.route.proj ? S._cx.route.proj.name : '' })) toast('The Jobs page is not open to your account', 'bad'); return; }
      if (d.qmorefee !== undefined) { readForm(); const row = t.closest('[data-ql]'), b = row.querySelector('.qr-fee-b'), sm = row.querySelector('.qr-fee-sum'), l = S.form.lines[+d.qmorefee], on = b.hidden;
        l.open = on; b.hidden = !on; t.textContent = on ? 'Less' : 'More'; t.setAttribute('aria-expanded', String(on)); if (sm) { sm.textContent = moreWords(l, !S._real || S._real.has(+d.qmorefee)); sm.hidden = on || !sm.textContent; } if (on) b.querySelector('input,select')?.focus(); return; }
      if (d.qopen) { const x = S.list.find(r => r.id === paperId(d.qopen)); if (x) openRec(x); return; }
      if (d.qf !== undefined) { S.filter = d.qf; S.fTouched = true; S.at = 0; S.marks = null; render(); return; }
      if (d.qhide !== undefined) return setHidden([+d.qhide], true);   // 1D41
      if (d.qshow !== undefined) return setHidden(d.qshow === 'all' ? 'all' : [+d.qshow], false);
      if (d.qfhide !== undefined) { readForm(); const F = S.form, [l] = F.lines.splice(+d.qfhide, 1); if (l) { const [r] = recOfForm({ ...F, lines: [l] }).lines; if (!r || (r.rate == null || r.rate === 0) && !r.cond) { F.lines.splice(+d.qfhide, 0, l); toast('Type its price first', 'bad'); return; } F.hiddenLines = [...(F.hiddenLines || []), { ...r, at: +d.qfhide }]; } const y = window.scrollY; render(); window.scrollTo(0, y); return; }
      if (d.qfshow !== undefined) { readForm(); const F = S.form, [h] = (F.hiddenLines || []).splice(+d.qfshow, 1); if (h) { const { at, ...l } = h; F.lines.splice(Math.min(at == null ? F.lines.length : at, F.lines.length), 0, ...formLines([l])); } const y = window.scrollY; render(); window.scrollTo(0, y); return; }
      if (d.qrm !== undefined) { readForm(); S.form.lines.splice(+d.qrm, 1); render(); return; }
      // 1D23: a fee with a price for each load: shown one by one, put together again, removed with all of them
      if (d.fgmore !== undefined || d.fgjoin !== undefined) { readForm(); const L = S.form.lines, id = d.fgjoin || 's' + Date.now(), I = d.fgmore !== undefined ? d.fgmore.split(',').map(Number) : L.flatMap((l, i) => l.split === id ? [i] : []); if (!I.length) return;
        const kept = I.map(i => L[i]); for (const l of kept) { l.split = d.fgmore !== undefined ? id : ''; l.many = true; l.open = d.fgmore !== undefined ? true : undefined; }
        const y = window.scrollY; render(); window.scrollTo(0, y); const at = S.form.lines.indexOf(kept[0]); (d.fgmore !== undefined ? host.querySelector(`[data-fgjoin="${id}"]`) : [...host.querySelectorAll('[data-fg]')].find(x => x.dataset.fg.split(',').includes(String(at)))?.querySelector('[data-fgmore]'))?.focus({ preventScroll: true }); return; }
      if (d.fgrm !== undefined) { readForm(); const gone = new Set(d.fgrm.split(',').map(Number)); S.form.lines = S.form.lines.filter((l, i) => !gone.has(i)); if (!S.form.lines.length) S.form.lines = [blankLine('')]; render(); return; }
      act(d.qa, d.sec);
    });
    if (UI.tips) UI.tips(host);   // 1C87 · the price history: point at a dot for its price
    host.addEventListener('change', e => {
      if (e.target.matches('[data-qfile]')) { scan(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qdocadd]')) { const f = e.target.files[0], x0 = S.cur; e.target.value = ''; if (f && x0 && !tooBig(f) && !S.busy) { S.busy = 'doc'; render(); keepDoc(x0.id, f).then(F => { S.busy = ''; if (F) { const y = S.list.find(r => r.id === x0.id); if (y) y.files = F; if (S.cur && S.cur.id === x0.id) S.cur.files = F; toast('✓ The document is kept with this quotation', 'good'); } render(); }); } }   // 1D41
      else if (e.target.matches('[data-qscan]')) { const f = [...e.target.files]; e.target.value = ''; take(f); }   // 1D19
      else if (e.target.matches('[data-qswapt]')) { readForm(); swapTick(e.target.dataset.qswapt, +e.target.value, e.target.checked); }   // 1D55
      else if (e.target.matches('[data-qreplace]')) { S.repBack = e.target.closest('label'); scanReplace(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qfs]')) { S.filter = e.target.value; S.fTouched = true; S.at = 0; S.marks = null; render(); host.querySelector('[data-qfs]')?.focus({ preventScroll: true }); }   // 1D49 (asked): chosen from a list, in the place of the country
      else if (e.target.matches('[data-locsizes]')) { S.loc.size = e.target.value; S.loc.fold = null; S.at = 0; render(); host.querySelector('[data-locsizes]')?.focus({ preventScroll: true }); }
      else if (e.target.matches('[data-locsts]')) { S.loc.st = e.target.value; S.loc.size = ''; S.at = 0; render(); host.querySelector('[data-locsts]')?.focus({ preventScroll: true }); }
      else if (e.target.matches('[data-qcmp]')) openCompare(e.target.value);   // 1D42
      else if (e.target.matches('[data-qkind]')) { S.kind = e.target.value; S.at = 0; render(); }
      else if (e.target.matches('[data-qsort]')) { S.sorts[S.view] = e.target.value; S.at = 0; keep('bm.qr.orders', JSON.stringify(S.sorts)); render(); }
    });
    host.addEventListener('input', e => {   // 1C85: the live check of the fees against their total
      if (!S.form || !e.target.closest('[data-qform]') || e.target.matches('[data-qq]')) return;
      clearTimeout(S._ck); const all = () => { if (!S.form) return; readForm(); const c = host.querySelector('#qrCheck'); if (c) c.innerHTML = checkHtml(S.form); sayLines(S.form); sayRead();
        const q = host.querySelector('#qrCounts'); if (q && !q.contains(document.activeElement)) { const h = countsHtml(S.form); if (h !== q._h) { q._h = h; q.innerHTML = h; } } sayKnown(); }; S._ck = setTimeout(() => calm(all), 250); });
    host.addEventListener('input', e => { if (!e.target.matches('[data-fcount]') || !S.form) return; readForm(); setCounts(S.form); });   // 1D24
    // 1D03: a price that was hard to read — typed again, or clicked when it was checked: the mark goes
    const checked = row => { const l = row && S.form && S.form.lines[+row.dataset.ql]; if (!l || !l.doubt) return; readForm(); l.doubt = null;
      row.querySelector('.qr-doubt')?.remove(); row.querySelector('.qr-doubted')?.classList.remove('qr-doubted'); const box = host.querySelector('#qrLump'); if (box) box.innerHTML = lumpHtml(S.form); };
    host.addEventListener('change', e => {   // 1D29: the mode chosen: the fees not typed yet take its unit
      if (!S.form || !e.target.matches('[data-qform] select[name="mode"]')) return; readForm(); let n = 0;
      for (const l of S.form.lines) if (!String(l.type || '').trim() && !String(l.rate || '').trim() && l.uom !== unitOf(S.form.mode)) { l.uom = unitOf(S.form.mode); n++; }
      if (n) { const y = window.scrollY; render(); window.scrollTo(0, y); host.querySelector('select[name="mode"]')?.focus({ preventScroll: true }); } });
    host.addEventListener('change', e => {   // 1D29: "USD 120" typed as the price: its currency is chosen; what is no number is marked
      const i = e.target; if (!S.form || !i.matches('[data-qform] input[inputmode="decimal"]')) return; const l = i.dataset.lf === 'rate' && S.form.lines[+(i.closest('[data-ql]') || { dataset: {} }).dataset.ql];
      const m = l && /^\s*([A-Za-z]{2,3}\$?|[$€£₩฿₫₹₱]|[A-Za-z]{1,2}\$)\s*([\d., ]*\d)\s*$/i.exec(i.value), cm = m ? BMCur.codeIn(m[1]) : '';
      if (m && cm && cm !== 'MYR') { readForm(); l.rate = (window.BMTypedNumber && BMTypedNumber.clean(m[2])) || m[2]; l.currency = cm; if (!(parseFloat(l.fx) > 0)) l.open = true; const y = window.scrollY; render(); window.scrollTo(0, y); return; }
      const bad = !!window.BMTypedNumber && BMTypedNumber.wrong(i.value); i.toggleAttribute('aria-invalid', bad); if (bad) { i.setAttribute('aria-invalid', 'true'); i.title = 'Type a number'; } else if (i.title === 'Type a number') i.title = ''; });
    host.addEventListener('change', e => { if (S.form && e.target.matches('[data-lf="rate"]')) checked(e.target.closest('[data-ql]')); });
    host.addEventListener('click', e => { const b = e.target.closest('[data-qdoubt]'); if (b) checked(b.closest('[data-ql]')); });
    host.addEventListener('change', e => {   // a fee's unit, currency or condition changes what the row shows
      if (S.form && e.target.matches('[data-lf="uom"]') && e.target.value === '*') { const i = +e.target.closest('[data-ql]').dataset.ql, was = S.form.lines[i].uom; readForm(); const y = window.scrollY; toMany(i, was); window.scrollTo(0, y); return; }   // 1D23
      if (S.form && e.target.matches('[data-qaddload]')) { readForm(); S.form.sizes = [...new Set([...(S.form.sizes || []), e.target.value])]; const y = window.scrollY; render(); window.scrollTo(0, y); host.querySelector(`[data-gbox="${CSS.escape(e.target.value)}"]`)?.focus({ preventScroll: true }); return; }
      if (S.form && e.target.matches('[data-lf="currency"],[data-lf="cond"],[data-lf="alt"],[data-lf="uom"],[data-lf="load"]')) { readForm(); const y = window.scrollY; render(); window.scrollTo(0, y); return; }
      // 1C87: a fee renamed — its "Auto" kind follows the new name, in place (the cursor stays where it goes next)
      if (S.form && e.target.matches('[data-lf="type"]') && C()) { const row = e.target.closest('[data-ql]'); const o = row && row.querySelector('[data-lf="kind"] option[value=""]');
        if (o) { readForm(); const l = S.form.lines[+row.dataset.ql]; const b = l && C().BUCKETS.find(x => x[0] === C().bucketOf({ ...l, kind: '' })); if (b) o.textContent = 'Auto · ' + b[1]; const q = row.querySelector('[data-lf="load"] option[value=""]'); if (q && l) q.textContent = 'Auto · ' + autoLoad(l); } } });
    host.addEventListener('input', e => {   // 1C85: the record's fees for another cargo (CBM, kg, trips)
      if (!e.target.matches('[data-qcalc]') || !S.cur) return; const x = S.cur; const box = e.target.closest('.qr-calc');
      const v = k => { const i = box.querySelector(`[data-qcalc="${k}"]`); const n = parseFloat(String(i ? i.value : '').replace(/,/g, '')); return isFinite(n) && n > 0 ? n : null; };
      const w = viewOf(x, loadOn(x)), own = C() ? C().cargoOf(w) : {}, has = k => !!box.querySelector(`[data-qcalc="${k}"]`);
      const cargo = { cbm: has('cbm') ? v('cbm') : own.cbm, kg: has('kg') ? v('kg') : own.kg, trips: has('trips') ? v('trips') || 1 : own.trips || 1, conts: has('conts') ? v('conts') || 1 : own.conts || 1 };
      S.calc = ['cbm', 'kg', 'trips', 'conts'].every(k => (cargo[k] || null) === (own[k] || null)) ? null : { id: x.id, load: loadOn(x), cargo, own: false };
      clearTimeout(S._ct); S._ct = setTimeout(() => { if (S.cur !== x) return; const at = q => host.querySelector(q) || {}, c = cargoOn(x); at('#qrFees').innerHTML = feesTable(w, c); at('#qrCmp').innerHTML = compareHtml(x); at('#qrHero').innerHTML = heroHtml(w, c); at('#qrCalcEnd').innerHTML = calcEnd(x); }, 200); });
    // 1D24: the quantity: the prices follow a moment after the last figure
    host.addEventListener('input', e => { if (!e.target.matches('[data-qmany]')) return; const k = e.target.dataset.qmany, v = parseFloat(String(e.target.value).replace(/,/g, '')), max = k === 'n' ? 999 : 1e6, x = isFinite(v) && v > 0 ? Math.min(max, k === 'n' ? Math.max(1, Math.round(v)) : v) : 0;
      const o = { [k]: k === 'n' && x === 1 && !(S.page === 'route' && S._cx && S._cx.grp && papersN(S._cx.grp.rows, S._cx.grp.load) > 1) ? 0 : x }; if (k !== 'n' && S.page === 'route' && !S.many.cbm && !S.many.kg) host.querySelectorAll('.ql-many [data-qmany]').forEach(i => { const w = parseFloat(String(i.value).replace(/,/g, '')); if (i !== e.target && w > 0) o[i.dataset.qmany] = w; });
      clearTimeout(S._mt); S._mt = setTimeout(() => { if (S.form || S.cur || !askFor(o)) return; const a = document.activeElement, on = a && a.matches && a.matches('[data-qmany]') && host.contains(a) ? [a.dataset.qmany, a.value] : null; render(); const i = on && host.querySelector(`[data-qmany="${on[0]}"]`); if (i) { i.focus(); i.value = on[1]; i.setSelectionRange(on[1].length, on[1].length); } }, 350); });
    host.addEventListener('focusin', e => { if (e.target.matches('.ql-many [data-qmany]')) e.target.select(); });
    host.addEventListener('input', e => { if (!e.target.matches('[data-qq]')) return; S.q = e.target.value; S.at = 0; clearTimeout(S._qt);   // 1D19: the list follows a moment after the last letter
      S._qt = setTimeout(() => { const a = document.activeElement, on = a && a.matches && a.matches('[data-qq]') && host.contains(a), pos = on ? a.selectionStart : 0; if (S.form || S.cur || S.page !== 'list') return; render(); const i = on && host.querySelector('[data-qq]'); if (i) { i.focus(); i.setSelectionRange(pos, pos); } }, 140); });
    host.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('[data-qshareno]')) { e.preventDefault(); saveShare(''); } });
    host.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('[data-qpjset]')) { e.preventDefault(); saveProject(e.target.dataset.qpjset); } });
    host.addEventListener('keydown', e => { const r = e.target.closest && e.target.closest('tr[data-qopen]'); if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); r.click(); } });
    host.addEventListener('input', e => { if (e.target.matches('[data-qasktx]') && (S.cur || S.sup)) S.askTx = { id: S.cur ? S.cur.id : S.sup, text: e.target.value }; });
    // 1D19: a quotation dropped anywhere on the page is scanned (the box said "drop the file here", and nothing took it)
    const files = e => [...((e.dataTransfer && e.dataTransfer.types) || [])].includes('Files');
    host.addEventListener('dragover', e => { if (!files(e)) return; e.preventDefault(); if (canEdit()) host.classList.add('qr-dropping'); });
    host.addEventListener('dragleave', e => { if (!host.contains(e.relatedTarget)) host.classList.remove('qr-dropping'); });
    host.addEventListener('drop', e => { host.classList.remove('qr-dropping'); if (!files(e)) return; e.preventDefault(); take(e.dataTransfer.files); });
    window.addEventListener('beforeunload', e => { if (S.form && unsaved()) { e.preventDefault(); e.returnValue = ''; } });
    host.addEventListener('submit', e => { if (e.target.matches('[data-qform]')) { e.preventDefault(); save(); } });
    // 1D70: the card. What is typed in it goes to its field of the form, which does all the rest
    const fieldOf = i => i.dataset.qgap ? host.querySelector(`[data-qform] [name="${i.dataset.qgap}"]`) : host.querySelector(`[data-ql="${i.dataset.qcell}"] [data-lf="${i.dataset.at}"]`), figure = i => { const l = S.form.lines[+i.dataset.qcell] || {}, v = i.value.trim(), c = l.currency && l.currency !== 'MYR' ? l.currency : 'RM'; return v.toUpperCase().startsWith(c) ? v.slice(c.length).trim() : v; };
    const over = (i, t) => { const o = S.form && fieldOf(i); if (!o) return; const v = i.dataset.qgap ? i.value : figure(i).replace(/,(?=\d{3}(?:\D|$))/g, ''); if (o.value !== v) { o.value = v; o.dispatchEvent(new Event('input', { bubbles: true })); } if (t) o.dispatchEvent(new Event('change', { bubbles: true })); if (t && i.isConnected) i.toggleAttribute('aria-invalid', o.hasAttribute('aria-invalid')); };
    host.addEventListener('input', e => { if (e.target.matches('[data-qcell],[data-qgap]')) { e.target.dataset.t = '1'; over(e.target); } });
    host.addEventListener('change', e => { if (e.target.matches('[data-qcell],[data-qgap]') && e.target.dataset.t) { delete e.target.dataset.t; over(e.target, true); } });
    host.addEventListener('pointerdown', () => { S.press = true; }); const up = () => { const W = S.wait; S.press = false; S.wait = null; if (W) setTimeout(() => { if (S.form && !S.drawing) { readForm(); W.forEach(f => f()); } }, 0); };
    for (const t of ['pointerup', 'pointercancel']) window.addEventListener(t, up, true); window.addEventListener('blur', up); host.addEventListener('dragend', up);
    host.addEventListener('focusin', e => { if (e.target.matches('[data-qcell]')) { e.target._was = e.target.value; e.target.select(); } });
    host.addEventListener('focusout', e => { if (e.target.matches('[data-qcell],[data-qgap]')) setTimeout(() => { if (S.form && !S.drawing) { readForm(); sayRead(); } }, 0); });
    host.addEventListener('keydown', e => { const i = e.target; if (!i.matches || !i.matches('[data-qcell],[data-qgap]')) return;      // Enter: the next price, as in a table; it does not save
      if (e.key === 'Escape' && i._was != null && i.dataset.t) { e.preventDefault(); e.stopPropagation(); i.value = i._was; over(i); i.select(); return; } if (e.key !== 'Enter') return; e.preventDefault();
      if (i.dataset.qgap) { setTimeout(() => host.querySelector('#qrReadH [data-qsave]')?.focus({ preventScroll: true }), 0); return; } const L = [...host.querySelectorAll(`#qrReadT [data-qcell][data-at="${i.dataset.at}"]`)], n = L[L.indexOf(i) + 1]; if (n) n.focus(); else i.blur(); });
    host.addEventListener('click', e => {
      if (e.target.closest('[data-qall]')) { const more = host.querySelector('.qr-opt'); openAll(); const a = more || host.querySelector('#qrAll'); if (a) a.scrollIntoView({ block: more ? 'center' : 'start', behavior: 'smooth' }); if (more) more.querySelector('input,select,textarea')?.focus({ preventScroll: true }); return; } if (e.target.closest('[data-qreadall]')) { S.form._allRead = true; sayRead(); return; }
      const ok = e.target.closest('[data-qok]'); if (ok) { checked(host.querySelector(`[data-ql="${ok.dataset.qok}"]`)); sayRead(); return; }
      const b = e.target.closest('[data-qread]'); if (!b) return; const n = b.dataset.qread; openAll(); if (n === 'add') { act('addline'); return; } const i = host.querySelector(`[data-qform] [name="${n}"]`); if (i) { i.scrollIntoView({ block: 'center', behavior: 'smooth' }); i.focus({ preventScroll: true }); }
    });
    host.addEventListener('click', e => {   // 1C53: a route used before → From and To with their map points
      const b = e.target.closest('[data-qused]'); if (!b || !S.form) return;
      const r = (S._used || [])[+b.dataset.qused]; if (!r) return;
      readForm(); Object.assign(S.form, { origin: r.origin, destination: r.destination, originGeo: r.originGeo || null, destinationGeo: r.destinationGeo || null }); render();
    });
  }
  function mount(el) { host = el; el.classList.add('qr-app', 'ql'); if (UI.fit) UI.fit(el, true, tidy); S.want = NAV.now(); bind(); render(); refresh(); }
  /** 1D20 · the tab clicked again: the list */
  function home() { if (!host) return; if (S.form) leaveThen(() => { NAV.swap({ p: 'list' }); S.cur = null; put({}); render(); toTop(); }); else toList('rec'); }
  // 1C53: a new record on a request's route (Request → step 3 → "Add a quote record for this route")
  function newFor(pre) {
    if (!host) return;
    const { file, ...rest } = pre || {};     // 1D31: a file that a supplier sent with its answer is read at once
    const go = () => { S.cur = null; openForm({ ...blank(), ...rest }); if (file) scan(file); else host.querySelector('[name="supplier"]')?.focus(); };
    if (S.form) leaveThen(go); else go();
  }
  /** 1C83 · open one record (from a job's lorry rate taken from it): its detail, the list on every state */
  function open(id) {
    if (!host) return false;
    if (S.form && unsaved()) { leaveThen(() => open(id)); return true; }   // 1D19
    const go = () => { const x = S.list.find(r => r.id === id); if (!x) return false; if (S.cur && S.cur.id === id && !S.form) return true; Object.assign(S, { filter: '', q: '', kind: '', at: 0, fTouched: true, form: null, want: null }); put({ a: isLocal(x) ? 1 : 0 }); openRec(x); return true; };
    if (go()) return true;
    refresh().then(() => { if (!go()) toast('That quote record is not there any more', 'bad'); });
    return true;
  }
  /** 1D34: the list with only one state ('Soon'), from the To do list; false while the page is still starting */
  /** the page shown when a tab is clicked, or a job asks for the lorry rates of its route */
  const compare = () => { if (!host) return; const go = () => S.list.length || S.loaded ? openCompare() : setTimeout(go, 150); if (S.form) leaveThen(go); else go(); };
  const local = q => { if (!host) return; const go = () => S.list.length || S.loaded ? openLocal(q) : setTimeout(go, 150); if (S.form) leaveThen(go); else go(); };
const lorries = q => local(q || '');
  const only = k => { if (!host || !S.list.length) return false; home(); if (S.form) return true; if (!partRec(S.list).some(x => matches(x, k)) && partLoc(S.list).some(x => matches(x, k))) toList('loc'); S.filter = k; S.fTouched = true; S.at = 0; S.marks = null; render(); return true; };
  window.BMQuoteRecords = { mount, refresh, newFor, open, home, only, compare, local, lorries, comparing: () => S.cmp || inLoc(), _test: { tripMap, tripOf, tripBy, ownRoute, comparePage, comparable,  slipsOf, projectRows, projectPage, projectMap, lowestOf, lowsHtml, totalsOf, wayFor, placeOf, hiddenHtml, docHtml, payloadOf, S, feesHtml, spread, renamed, recOfForm, readParts, readOpen, readHtml, formHtml, placeKey, routeKey, routes, routeOf, comparisons, figures, priced, linesOf, shipped1, recTiles, forWhat, loadWords, loads1, cellPick, shownLines, mainOf, byRoute, shown, routeRows, supplierRows, supplierFigures, allRows, standing, total1, loadOn, quotedFor, stKey, stWords, isFuture, isLive, isSoon, askable, blankLine, fill, unfill, moreWords, compareSheet, loadsSheet, listSheets, routeSheet, supplierSheet, cxData, refCargo, routeContext, rankHtml, noteLines, moreHtml, checkHtml, askWhat, detailHtml, compareHtml, listPage, askFor, routePage, supplierPage, showPage, okFile } };
})();
