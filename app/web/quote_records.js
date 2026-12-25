/* BoilerMech 1C52 — Quote records (1C84: Lorry Quotes › Quote records; Request › Quote records before).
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
  const S = { cxHide: (() => { try { return JSON.parse(localStorage.getItem('bm.qr.cxhide') || '{}') || {}; } catch (_) { return {}; } })(), cxListAll: false, list: [], filter: 'Valid', route: '', q: '', cur: null, form: null, busy: '', loaded: false, gHide: (() => { try { return localStorage.getItem('bm.qr.gantt') === 'off'; } catch (_) { return false; } })(), gAll: false,
    // 1C85: many quotations — the list order, a mode, routes folded or opened in the list and on the timeline, its window
    sort: (() => { try { return localStorage.getItem('bm.qr.sort') || 'ends'; } catch (_) { return 'ends'; } })(), mode: '', fold: new Set(), openR: new Set(), more: new Set(), gFold: new Set(), gRange: (() => { try { return localStorage.getItem('bm.qr.grange') ?? '1y'; } catch (_) { return '1y'; } })(), calc: null };
  let host = null;

  async function api(url, opt = {}) {
    const o = { credentials: 'same-origin', cache: 'no-store', method: opt.method || 'GET', headers: {} };
    if (opt.body !== undefined) { o.method = opt.method || 'POST'; o.headers = { 'Content-Type': 'application/json', 'X-BM-CSRF': window.BM_CSRF || '' }; o.body = JSON.stringify(opt.body); }
    const r = await fetch(url, o); let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
    if (!r.ok) { const e = new Error(d.error || 'The server could not do that (' + r.status + ')'); e.status = r.status; e.data = d; throw e; }
    return d;
  }
  function toast(msg, tone) {
    const t = document.createElement('div'); t.className = 'qr-toast ' + (tone || ''); t.setAttribute('role', 'status'); t.innerHTML = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), 4000);
  }
  // the routes and projects already in the records (for the route filter and the suggestions while typing)
  const norm = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  /* 1D19 · one place written two ways is one place (quote_data_tools.js) */
  const QD = window.BMQuoteData || {}, placeKey = QD.placeKey || norm, memo = QD.memo || (fn => fn);
  // worked out once for each record: hundreds of quotations stay quick to filter and to search
  const once = fn => { const m = new WeakMap(); return x => { let r = m.get(x); if (r === undefined) { r = fn(x); m.set(x, r); } return r; }; };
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
  const projects = () => [...new Set(S.list.map(x => String(x.project || '').trim().toUpperCase()).filter(Boolean))].sort();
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
    return { id: '', supplier: '', origin: r ? r.origin : '', destination: r ? r.destination : '', originGeo: r ? r.originGeo : null, destinationGeo: r ? r.destinationGeo : null, project: '', quoteRef: '', quoteDate: '', validFrom: '', validUntil: '', currency: 'MYR', sstPercent: '', notes: '', lines: [blankLine('')], source: null, reading: '', fileName: '', readBy: '', mode: '', direction: '', term: '', pol: '', pod: '', consignee: '', contact: '', payment: '', validityNote: '', terms: '', cargo: {}, quotedTotal: {} }; };

  const wide = () => { try { return window.matchMedia('(min-width: 901px)').matches; } catch (_) { return true; } };
  async function refresh(quiet) {
    try {
      const a = await api('/api/quote-records');
      S.list = a.records || []; S.loaded = true; S.error = '';
      if (!S._gAuto && S.list.length > 16) { S._gAuto = true; for (const x of S.list) S.gFold.add(routeKey(x)); }   // many quotations: one timeline line per route
      if (S.cur) S.cur = S.list.find(x => x.id === S.cur.id) || null;
      // 1C84: no valid quote yet but older ones — show them all rather than an empty page; a wide screen opens the first
      if (!S.fTouched && S.filter === 'Valid' && S.list.length && !S.list.some(x => x.state === 'Valid')) S.filter = '';
    } catch (e) { S.error = e.message; S.loaded = true; }
    if (quiet !== true) { if (S.form && host) readForm(); render(); }
  }
  // 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last 3 months" …
  const recOf = x => ({ origin: x.origin || '', destination: x.destination || '', date: x.quoteDate || x.validFrom || String(x.createdAt || '').slice(0, 10),
    text: [x.recordNo, ...(x.formerNumbers || []), x.supplier, x.origin, x.destination, x.project, x.quoteRef, x.mode, x.consignee, x.pol, x.pod, ...(x.lines || []).map(l => l.type)] });
  let SSQ = { P: null, back: 0 };

  /* ── 1C84 · validity: how long each quote still holds — the tiles, the timeline, the cards and the record use it ── */
  const SOON = 30;
  const todayIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const dnum = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? Math.round(Date.UTC(+m[1], +m[2] - 1, +m[3]) / 864e5) : null; };
  const isoOf = n => new Date(n * 864e5).toISOString().slice(0, 10);
  const startOf = x => x.validFrom || x.quoteDate || String(x.createdAt || '').slice(0, 10) || '';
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
  const pill = (x, big) => `<span class="qr-pill st-${stKey(x)}${big ? ' big' : ''}">${esc(stWords(x))}</span>`;
  /** how far into its validity a quote is (0 – 100 %), for the small bars */
  function elapsed(x) { const s = dnum(startOf(x)), e = dnum(x.validUntil), t = dnum(todayIso()); if (s == null || e == null || e <= s) return x.state === 'Expired' ? 100 : null; return Math.max(0, Math.min(100, (t - s) / (e - s) * 100)); }
  const matches = (x, f) => !f || (f === 'Soon' ? isSoon(x) : f === 'Future' ? isFuture(x) : f === 'Ask' ? askable(x) : x.state === f);
  /** 1D19 · worth asking for new rates: it ends within 30 days or ended in the last 90, and the same supplier has no newer
   *  quotation for the same thing on the route */
  const ASK_BACK = 90;
  function askable(x) {
    if (!x || !x.validUntil || x.state === 'Withdrawn' || isFuture(x)) return false;
    const n = daysLeft(x); if (n == null || n > SOON || n < -ASK_BACK) return false;
    const sup = supKey(x.supplier), rk = routeKey(x), kind = kind1(x);
    return !S.list.some(y => y.id !== x.id && y.state === 'Valid' && (!y.validUntil || y.validUntil > x.validUntil) && routeKey(y) === rk && supKey(y.supplier) === sup && kind1(y) === kind);
  }

  /** 1C87 · the Route picker at the top: every route (of the Status and Mode chosen), the most quotations first */
  function routeOpts() {
    const G = byRoute(S.list.filter(x => matches(x, S.filter) && (!S.mode || x.mode === S.mode)));
    if (S.route && !G.some(g => g.key === S.route)) { const x = S.list.find(r => routeKey(r) === S.route); if (x) { const { o, d } = routeName(x); G.unshift({ key: S.route, origin: o.name, destination: d.name, rows: [] }); } }
    // 1C95: every figure in the list counts the same thing — quotations ("All routes" showed how many routes there are)
    const nq = n => `${n} quote${n === 1 ? '' : 's'}`;
    return `<option value="">All routes — ${nq(G.reduce((a, g) => a + g.rows.length, 0))}</option>` + G.map(g => `<option value="${esc(g.key)}"${g.key === S.route ? ' selected' : ''}>${esc(g.origin)} → ${esc(g.destination)} — ${nq(g.rows.length)}</option>`).join('');
  }
  function shown(state) {
    const q = S.q.trim().toLowerCase(), f = state == null ? S.filter : state;
    let list = S.list.filter(x => matches(x, f) && (!S.route || routeKey(x) === S.route) && (!S.mode || x.mode === S.mode));
    SSQ = { P: null, back: 0 };
    if (q && window.BMSmartSearch) { const r = window.BMSmartSearch.filter(list, S.q, recOf, { own: 'quote' }); list = r.rows; SSQ = { P: r.P, back: r.back }; }
    else if (q) list = list.filter(x => JSON.stringify([x.recordNo, x.supplier, x.origin, x.destination, x.project, x.quoteRef, (x.lines || []).map(l => l.type)]).toLowerCase().includes(q));
    return list.sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)));
  }
  /** the records of a list by route — the routes with the most valid quotes first; in a route, the chosen order */
  function byRoute(list) {
    const m = new Map();
    for (const x of list) { const k = routeKey(x); if (!m.has(k)) { const { o, d } = routeName(x, list); m.set(k, { key: k, origin: o.name, destination: d.name, rows: [] }); } m.get(k).rows.push(x); }
    const rank = x => ({ valid: 0, soon: 1, future: 2, expired: 3, withdrawn: 4 })[stKey(x)];
    const tot = x => { const t = total1(x); return t == null ? Infinity : t.v; };
    const by = { ends: (a, b) => rank(a) - rank(b) || String(b.validUntil || '9').localeCompare(String(a.validUntil || '9')),
      cheap: (a, b) => rank(a) - rank(b) || tot(a) - tot(b), newest: (a, b) => String(b.quoteDate || b.createdAt || '').localeCompare(String(a.quoteDate || a.createdAt || '')),
      supplier: (a, b) => String(a.supplier).localeCompare(String(b.supplier)) };
    const f = by[S.sort] || by.ends;
    for (const g of m.values()) g.rows.sort((a, b) => f(a, b) || String(a.supplier).localeCompare(String(b.supplier)));
    return [...m.values()].sort((a, b) => b.rows.filter(isLive).length - a.rows.filter(isLive).length || b.rows.length - a.rows.length || `${a.origin}${a.destination}`.localeCompare(`${b.origin}${b.destination}`));
  }
  /** what a quotation comes to: their own total when written, else the fees read for the cargo it was quoted for */
  function totalOf(x) {
    const qt = x.quotedTotal || {}; if (qt.total > 0) return { v: qt.total, how: 'their total' }; if (qt.before > 0) return { v: qt.before, how: 'their total before SST' };
    if (!C()) return null; const e = C().estimate(x); return e.total > 0 ? { v: e.total, how: 'the fees read' } : null;
  }
  const total1 = once(totalOf);
  const cargoLine = x => { const c = x.cargo || {}; const p = [c.pkgs, c.cbm ? c.cbm + ' CBM' : '', c.kg ? Number(c.kg).toLocaleString('en-MY') + ' kg' : ''].filter(Boolean); return p.join(' · '); };
  /** the cheapest valid quotation on a route — "lowest RM 924.32 · FTL" */
  function routeLow(rows) {
    const v = rows.filter(isLive).map(x => ({ x, t: total1(x) })).filter(r => r.t).sort((a, b) => a.t.v - b.t.v)[0];
    return v ? `lowest <b>${rm(v.t.v)}</b> · ${esc(short(v.x.supplier))}` : '';
  }
  const short = s => String(s || '').replace(/\s+(sdn\.?\s*bhd\.?|berhad|\(m\)|m\.?)\.?$/i, '').replace(/\s+(sdn\.?\s*bhd\.?)\.?$/i, '');
  const modeOf = x => [x.mode, x.direction].filter(Boolean).join(' · ');

  /* 1C85 (5) · laid out like the Jobs page (asked): the heading with New quote record; the validity timeline; search
     and filters; then each route, folded or opened, with its suppliers' quotations in a table. A quotation opens on a
     page of its own (its details, edit, replace …) with a way back to the list. */
  function render() {
    if (!host) return;
    if (S.form) { host.innerHTML = pageHtml(formHtml(), 'form'); attachPlaces(); return; }
    if (S.cur) { host.innerHTML = pageHtml(detailHtml(S.cur), 'detail'); return; }
    const count = f => S.list.filter(x => matches(x, f)).length;
    const supplierFormLink = () => { try { const t = document.querySelector('.viewtab[data-view="supplier"]'); return t && !t.hidden && !t.classList.contains('bm-no-access') ? '<button type="button" class="qr-btn ghost" data-qa="supplierform" title="Supplier Quotes: submissions from the supplier form and older uploads">Supplier form submissions ↗</button>' : ''; } catch (_) { return ''; } };
    const list = shown(); let boardList = list.length ? list.slice() : S.list;   // 1C87: the comparison takes the whole route even when the list below follows one comparison
    // 1D19: "Ending soon", "Ask for new rates" or "Expired" choose what is listed — the comparison still has every valid quotation of those routes
    if (list.length && S.filter && S.filter !== 'Valid') { const on = new Set(list.map(routeKey)), keep = SSQ, more = shown('Valid').filter(x => on.has(routeKey(x))); SSQ = keep; const ids = new Set(more.map(x => x.id)); boardList = [...more, ...list.filter(x => !ids.has(x.id))]; }
    S._board = boardList;
    const valid = S.list.filter(isLive), nLater = count('Future');
    const nSup = new Set(valid.map(x => norm(x.supplier))).size, nRoute = new Set(valid.map(routeKey)).size;
    const modes = [...new Set(S.list.map(x => x.mode).filter(Boolean))];
    const none = S.loaded && !S.list.length;
    const groups = byRoute(list);
    // 1D19: how many there are of each, at a glance — a click shows them ("Ask for new rates" only when there are some)
    const states = [['Valid', 'Valid'], ['Soon', `Ending in ${SOON} days`], ['Future', 'Starting later'], ['Ask', 'Ask for new rates'], ['Expired', 'Expired'], ['Withdrawn', 'Withdrawn'], ['', 'All records']];
    const stats = `<div class="qr-stats" role="group" aria-label="Status" data-qstatus>${states.map(([f, l]) => [f, l, count(f)]).filter(([f, , n]) => n || f === 'Valid' || f === '' || f === S.filter)
      .map(([f, l, n]) => `<button type="button" class="qr-stat${f ? ' s-' + f.toLowerCase() : ''}" data-qf="${f}" aria-pressed="${S.filter === f}"${f === 'Ask' ? ` title="They end within ${SOON} days or ended in the last ${ASK_BACK}, and the supplier has no newer quotation for the route"` : ''}>${l} <b>${n}</b></button>`).join('')}</div>`;
    const head = `<section class="qr-hero2"><div><h2>Quote records</h2>
      <p>${S.loaded && S.list.length ? `<b>${valid.length}</b> quotation${valid.length === 1 ? '' : 's'} valid today, from <b>${nSup}</b> supplier${nSup === 1 ? '' : 's'} on <b>${nRoute}</b> route${nRoute === 1 ? '' : 's'}${nLater ? `, and <b>${nLater}</b> that start${nLater === 1 ? 's' : ''} later` : ''}.` : 'Every supplier’s quotation per route. Start a job takes its suppliers and rates from here.'}</p></div>
      <div class="qr-head-actions">${supplierFormLink()}${S.list.length && window.BMQuoteData ? `<button type="button" class="qr-btn" data-qa="export" ${S.busy === 'export' ? 'disabled' : ''} title="The quotations listed below and the comparison, as an Excel file">${S.busy === 'export' ? 'Making the file…' : 'Export to Excel'}</button>` : ''}<button type="button" class="qr-btn" data-qa="new" ${canEdit() ? '' : 'disabled'}>+ New quote record</button>${canEdit() ? `<label class="qr-btn primary big qr-scanbtn" title="PDF, Excel, Outlook e-mail or photo. Choose one or several: they open one after another to be checked">Scan quotations<input type="file" data-qscan multiple accept="${ACCEPT}"></label>` : ''}</div></section>`;
    const tools = `<section class="qr-search2 qr-tools" role="search"><label class="qr-sf grow"><span>Search quote records</span><input type="search" data-qq value="${esc(S.q)}" placeholder="A supplier, QR no., fee, project, or “subang to miri”" aria-label="Search quote records"></label>
      <label class="qr-sf qr-sf-route"><span>Route</span><select data-qroute aria-label="Route">${routeOpts()}</select></label>
      ${modes.length > 1 ? `<label class="qr-sf"><span>Mode</span><select data-qmode aria-label="Mode"><option value="">All modes</option>${modes.map(m => `<option ${S.mode === m ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select></label>` : ''}
      <label class="qr-sf qr-sf-sort${modes.length > 1 ? '' : ' qr-sf-alone'}"><span>Sort</span><select data-qsort aria-label="Order"><option value="ends" ${S.sort === 'ends' ? 'selected' : ''}>Longest valid</option><option value="cheap" ${S.sort === 'cheap' ? 'selected' : ''}>Cheapest</option><option value="newest" ${S.sort === 'newest' ? 'selected' : ''}>Newest</option><option value="supplier" ${S.sort === 'supplier' ? 'selected' : ''}>Supplier A–Z</option></select></label>
      ${window.BMSmartSearch && SSQ.P ? `<div class="qr-sf-chips">${window.BMSmartSearch.chips(SSQ.P, SSQ.back)}</div>` : ''}${stats}</section>`;
    // 1C87 · the list follows the comparison (asked): a route picked in Route shows that route; on it, the like-for-like
    // comparison picked above shows only its quotations (a button shows the whole route again)
    const X = !S.gHide && list.length ? cxContext(boardList) : null; S._cx = X;
    let follow = '';
    if (X && X.picked && X.GG.length > 1 && !S.cxListAll) {
      const ids = new Set(X.grp.rows.map(y => y.id)); const keep = list.filter(y => ids.has(y.id)); list.length = 0; list.push(...keep);
      groups.length = 0; groups.push(...byRoute(list));
      follow = `<div class="qr-follow"><span>Only <b>${esc(X.grp.label)}</b> — the comparison above</span><button type="button" class="qr-btn ghost sm" data-qa="cxlistall">Show every quotation on the route</button></div>`;
    }
    const auto = S.q.trim() || S.mode || S.route || groups.length <= 2;     // a search shows what it found; few routes are open
    S._auto = !!auto; const isOpen = g => auto ? !S.fold.has(g.key) : S.openR.has(g.key);
    const routesBlock = list.length ? `<section class="qr-routes" aria-label="Quotations by route"><div class="qr-routes-head"><h3>By route <small>${list.length} quotation${list.length === 1 ? '' : 's'} · ${groups.length} route${groups.length === 1 ? '' : 's'}</small></h3>
        ${groups.length > 1 ? `<button type="button" class="qr-btn ghost sm" data-qa="openall">${groups.every(isOpen) ? 'Fold every route' : 'Open every route'}</button>` : ''}</div>
        ${follow}${groups.map(g => routeHtml(g, isOpen(g))).join('')}</section>`
      : `<div class="qr-empty">${S.loaded ? `Nothing ${S.filter === 'Soon' ? `ends in the next ${SOON} days` : S.filter === 'Ask' ? 'needs new rates' : 'matches'}${S.q || S.mode ? ' here' : ''}.${S.route && S.q.trim() ? ' <button type="button" class="qr-btn sm" data-qa="allroutes">Search every route</button>' : ''}${S.filter || S.q || S.mode ? ' <button type="button" class="qr-btn sm ghost" data-qa="showall">Show all records</button>' : ''}` : '<span class="qr-loading">Loading the quote records…</span>'}</div>`;
    host.innerHTML = head + (S.error ? `<div class="qr-onboard bad"><h3>The quote records could not be read</h3><p>${esc(S.error)}</p><button type="button" class="qr-btn" data-qa="reload">Try again</button></div>` : '')
      + (none ? onboardHtml() : (S.error ? '' : `${tools}${list.length || S.list.length ? (S.gHide ? `<div class="qr-gshow"><button type="button" class="qr-btn ghost sm" data-qa="gfold">Show the comparison</button></div>` : compareBoardHtml(boardList)) : ''}${routesBlock}`));
    const gs = host.querySelector('.qr-g-scroll'), gg = gs && gs.querySelector('.qr-g');
    if (gs && gg && gs.scrollWidth > gs.clientWidth + 4) { const lab = gg.querySelector('.qr-g-lab'), tr = gg.querySelector('.qr-g-axis .qr-g-track'); const now = parseFloat(gg.style.getPropertyValue('--qr-now')) || 0;
      if (tr) gs.scrollLeft = Math.max(0, (lab ? lab.offsetWidth : 0) + tr.offsetWidth * now / 100 - gs.clientWidth * .45); }
  }
  /** a quotation or the form on a page of its own: the way back to the list, where it is, and what can be done */
  function pageHtml(inner, kind) {
    const x = S.cur;
    const where = kind === 'detail' ? '' : `<span class="qr-crumb"><b>${S.form && S.form.id ? 'Change ' + esc(S.form.recordNo || 'quote record') : S.form && S.form.replaceOf ? 'Replace ' + esc(S.form.replaceNo || 'the quote record') : 'New quote record'}</b></span>`;
    const acts = kind === 'detail' && x && canEdit() ? `<span class="qr-pageacts"><button type="button" class="qr-btn" data-qa="edit">Edit</button><label class="qr-btn primary qr-replace" title="The supplier sent a new quotation for this route: scan it, check it, see every rate that went up or down, write why, and overwrite">Replace with a new quotation<input type="file" data-qreplace accept=".pdf,.xlsx,.xls,.msg,.eml,.png,.jpg,.jpeg,.webp,.tif,.tiff,application/pdf,image/*"></label><button type="button" class="qr-btn ghost" data-qa="${x.state === 'Withdrawn' ? 'restore' : 'withdraw'}">${x.state === 'Withdrawn' ? 'Restore' : 'Withdraw'}</button>${canDelete() ? '<button type="button" class="qr-btn ghost danger" data-qa="delask">Delete</button>' : ''}</span>` : '';
    return `<div class="qr-pagebar"><button type="button" class="qr-btn ghost qr-tolist" data-qa="${kind === 'form' ? 'cancel' : 'tolist'}">← Quote records</button>${where}${acts}</div><div class="qr-detail qr-page ${kind}">${inner}</div>`;
  }
  /** one route: its heading (how many quotations, how many valid, the lowest) — opened, its quotations in a table */
  function routeHtml(g, open) {
    const nv = g.rows.filter(isLive).length, soon = g.rows.filter(isSoon).length, later = g.rows.filter(isFuture).length, low = routeLow(g.rows);
    const rows = open ? g.rows.map(x => rowHtml(x, g)).join('') : '';
    const job = open && canJob() ? `<button type="button" class="qr-btn sm qr-rjob" data-qjob="${esc(g.rows[0].id)}" title="Jobs › Start a job, with this route filled in and its quotations to pick from">Start a job</button>` : '';
    return `<section class="qr-route2${open ? ' open' : ''}" aria-label="${esc(g.origin)} to ${esc(g.destination)}"><div class="qr-rbar"><button type="button" class="qr-rhead2" data-qfold="${esc(g.key)}" aria-expanded="${open}">
      <span class="qr-rcar" aria-hidden="true">${open ? '▾' : '▸'}</span><b>${esc(g.origin)} <i aria-hidden="true">→</i> ${esc(g.destination)}</b>
      <span class="qr-rstats"><span class="qr-rs">${g.rows.length} quotation${g.rows.length === 1 ? '' : 's'}</span>${nv ? `<span class="qr-rs ok">${nv} valid</span>` : '<span class="qr-rs">none valid now</span>'}${soon ? `<span class="qr-rs soon">${soon} ending soon</span>` : ''}${later ? `<span class="qr-rs later">${later} start${later === 1 ? 's' : ''} later</span>` : ''}</span>
      ${low ? `<span class="qr-rlow">${low}</span>` : ''}</button>${job}</div>
      ${open ? `<div class="qr-rtable-wrap"><table class="qr-rtable"><colgroup><col class="c-no"><col class="c-sup"><col class="c-mode"><col class="c-cargo"><col class="c-amt"><col class="c-val"><col class="c-fees"><col class="c-act"></colgroup><thead><tr><th>QR no.</th><th>Supplier</th><th>Mode · their ref.</th><th>Cargo quoted</th><th class="num">Comes to</th><th>Validity</th><th class="num">Fees</th><th class="act"><span class="qr-sr">Open</span></th></tr></thead><tbody>${rows}</tbody></table></div>` : ''}</section>`;
  }
  const canJob = () => !!(window.BMQuoteData && window.BMQuoteData.canStart && window.BMQuoteData.canStart());
  /** one quotation in its route's table — the whole row opens it */
  function rowHtml(x, g) {
    const own = g && (norm(x.origin) !== norm(g.origin) || norm(x.destination) !== norm(g.destination));   // 1D19
    const ls = x.lines || [], k = stKey(x), el = elapsed(x), t = total1(x), cg = cargoLine(x);
    const out = S._cx && S._cx.hide.size && S._cx.hide.has(cxSup(x)) && S._cx.grp.rows.some(y => y.id === x.id);   // 1C87
    return `<tr class="k-${k}${out ? ' qr-out' : ''}" data-qopen="${esc(x.id)}" tabindex="0" title="Open ${esc(x.recordNo)}"><td class="qr-no">${esc(x.recordNo)}</td>
      <td><b class="qr-sup">${esc(x.supplier)}</b>${x.project ? `<small>${esc(x.project)}</small>` : ''}${own ? `<small title="The route as this quotation writes it">${esc(x.origin)} → ${esc(x.destination)}</small>` : ''}${out ? '<small class="qr-outtag">left out of the comparison</small>' : ''}</td>
      <td>${modeOf(x) ? `<span class="qr-mode">${esc(modeOf(x))}</span>` : ''}${x.quoteRef ? `<small class="qr-ref">${esc(x.quoteRef)}</small>` : ''}</td>
      <td>${cg ? esc(cg) : '<span class="qr-muted">—</span>'}</td>
      <td class="num">${t ? `<b>${rm(t.v)}</b><small>${esc(t.how)}</small>` : '<span class="qr-muted">no total</span>'}</td>
      <td>${pill(x)}${el == null ? '' : `<span class="qr-vbar" aria-hidden="true"><i style="width:${el.toFixed(1)}%"></i></span>`}${canEdit() && askable(x) ? `<button type="button" class="qr-asklink" data-qask="${esc(x.id)}" title="A message to ${esc(x.supplier)}, ready to send">Ask for new rates</button>` : ''}</td>
      <td class="num">${ls.length}<span class="qr-nf"> fee${ls.length === 1 ? '' : 's'}</span></td>
      <td class="act"><button type="button" class="qr-btn sm" data-qopen="${esc(x.id)}">Open</button></td></tr>`;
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
  const CX_COL = { freight: '#0ea5a4', port: '#3b82f6', docs: '#8b5cf6', haul: '#f59e0b', other: '#94a3b8' };
  /* 1C87 · a route is not always one comparison (asked): a 10-tonne lorry, a 40ft trailer, a barge, LCL by the CBM and a
     container are not the same thing. Each quotation gets a kind (Lorry / Container / Barge / LCL / Air / Courier / Other)
     and its equipment sizes read from its fee names (10T, 40ft, 20GP, 40HC, 300ft…); quotations of one kind that share a
     size are compared together, the others in a comparison of their own. */
  const EQ_NOUN = [[/barge/i, 'barge'], [/landing\s*craft|\blct\b/i, 'landing craft'], [/\btug\b/i, 'tug'], [/crane/i, 'crane'], [/trailer|prime\s*mover|low\s*bed|lowbed|flat\s*bed/i, 'trailer'], [/lorry|truck/i, 'lorry'], [/container|\b(?:20|40|45)\s*(?:gp|hc|hq|dc|rf|ot|fr)\b/i, 'container']];
  function eqKey(text) {
    const t = String(text || ''), ft = [], to = [], ct = [];
    t.replace(/\b(20|40|45)\s*'?\s*(gp|hc|hq|dc|rf|ot|fr)\b/gi, (m, a, b) => { b = b.toUpperCase(); ct.push(a + (b === 'HQ' ? 'HC' : b)); return m; });
    t.replace(/\b(\d{2,3})\s*(?:ft|fts|feet|foot|')(?![a-z])/gi, (m, a) => { ft.push(a + 'ft'); return m; });
    t.replace(/\b(\d{1,3}(?:\.\d+)?)\s*(?:t|ton|tons|tonne|tonnes|mt)\b/gi, (m, a) => { to.push(String(+a) + 'T'); return m; });
    return [...new Set([...ct, ...ft, ...to])].join(' ');
  }
  const eqNoun = text => { const f = EQ_NOUN.find(([r]) => r.test(String(text || ''))); return f ? f[1] : ''; };
  function kindOf(x) {
    const ls = x.lines || [], all = ls.map(l => l.type || '').join(' | '), m = String(x.mode || '');
    if (m === 'Air') return 'Air'; if (m === 'Courier') return 'Courier';
    if (/barge|landing\s*craft|\blct\b|\btug\b/i.test(all) || m === 'Conventional') return 'Barge';
    const byVol = ls.filter(l => !l.cond && /^(CBM|W\/M|KG)$/i.test(String(l.uom || ''))).length;
    if (m === 'LCL' || (!m && byVol && byVol * 2 >= ls.filter(l => !l.cond).length)) return 'LCL';
    if (m === 'FCL' || /\b(?:20|40|45)\s*'?\s*(?:gp|hc|hq|dc|rf|ot|fr)\b|container/i.test(all)) return 'Container';
    if (m === 'Land' || /lorry|truck|trailer|prime\s*mover|crane|\b\d+(?:\.\d+)?\s*(?:t|ton|tonne)s?\b/i.test(all)) return 'Lorry';
    return m || 'Other';
  }
  const kind1 = once(kindOf);
  const KIND_WORD = { Lorry: 'Lorry & haulage', Container: 'Container (FCL)', Barge: 'Barge & vessel', LCL: 'LCL (by CBM)', Air: 'Air', Courier: 'Courier', Other: 'Other' };
  /** a route's quotations in like-for-like groups: by kind, then by shared equipment sizes */
  function cxGroups(g) {
    const sizes = y => new Set((y.lines || []).flatMap(l => eqKey(l.type).split(' ')).filter(Boolean));
    const byKind = new Map(); for (const y of g.rows) { const k = kind1(y); if (!byKind.has(k)) byKind.set(k, []); byKind.get(k).push(y); }
    const out = [];
    for (const [kind, ys] of byKind) {
      const sets = ys.map(sizes), par = ys.map((_, i) => i), f = i => par[i] === i ? i : (par[i] = f(par[i]));
      for (let i = 0; i < ys.length; i++) for (let j = i + 1; j < ys.length; j++) if ([...sets[i]].some(v => sets[j].has(v))) par[f(i)] = f(j);
      const parts = new Map(); ys.forEach((y, i) => { const r = sets[i].size ? f(i) : -1; if (!parts.has(r)) parts.set(r, []); parts.get(r).push(i); });
      const keyed = [...parts.keys()].filter(r => r !== -1);
      if (parts.has(-1) && keyed.length === 1) { parts.get(keyed[0]).push(...parts.get(-1)); parts.delete(-1); }   // no size written: with the only size group
      for (const [r, idx] of parts) { const rows = idx.map(i => ys[i]); const cnt = new Map(); idx.forEach(i => sets[i].forEach(v => cnt.set(v, (cnt.get(v) || 0) + 1)));
        const top = [...cnt].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], undefined, { numeric: true })).map(([v]) => v);
        out.push({ key: kind + '|' + (top.slice(0, 4).join(',') || '-'), kind, sizes: top, rows,
          label: KIND_WORD[kind] + (top.length ? ' · ' + top.slice(0, 3).join(' · ') + (top.length > 3 ? ' …' : '') : '') }); }
    }
    const live = y => /valid|soon/.test(stKey(y));
    return out.sort((a, b) => b.rows.filter(live).length - a.rows.filter(live).length || b.rows.length - a.rows.length || a.label.localeCompare(b.label));
  }
  /* 1C87 · the price history (asked): what each supplier's quotation came to over time, for the same cargo — every
     earlier quotation of the record (replaced ones stay in its history) and the supplier's earlier records on the same
     like-for-like comparison. A step line per supplier: a price holds from the quotation's date until the next one. */
  const PH_COL = ['--qr-s1', '--qr-s2', '--qr-s3', '--qr-s4', '--qr-s5', '--qr-s6', '--qr-s7', '--qr-s8'];
  function phSeries(cols, cargo, order) {
    const calc = C(); if (!calc) return [];
    const m = new Map();
    for (const c of cols) { const y = c.y, k = short(y.supplier).toLowerCase(); if (!m.has(k)) m.set(k, { name: short(y.supplier), pts: [], cur: null });
      const S0 = m.get(k), H = (y.history || []).filter(h => h && typeof h === 'object' && Array.isArray(h.lines));
      // oldest first: an earlier quotation is dated by its own dates, else by when the one before it was replaced
      const vs = [...H].reverse().map((h, i, a) => ({ h, d: h.validFrom || h.quoteDate || (i ? String(a[i - 1].replacedAt || '').slice(0, 10) : '') || String(y.createdAt || '').slice(0, 10), was: true }));
      vs.push({ h: y, d: y.validFrom || y.quoteDate || String(y.replacedAt || y.createdAt || '').slice(0, 10), was: false });
      for (const v of vs) { let tot = null; try { const e = calc.estimate({ ...y, ...v.h, lines: v.h.lines, sstPercent: v.h.sstPercent }, cargo); tot = e.total > 0 ? e.total : null; } catch (_) { tot = null; }
        const d = dnum(v.d); if (tot == null || d == null) continue;
        S0.pts.push({ d, v: tot, until: dnum(v.h.validUntil), ref: v.h.quoteRef || '', no: y.recordNo, id: y.id, was: v.was, live: !v.was && /valid|soon/.test(stKey(y)), st: v.was ? 'was' : stKey(y) }); }
      if (/valid|soon/.test(stKey(y)) && c.total != null && (S0.cur == null || c.total < S0.cur)) S0.cur = c.total; }
    const out = [...m.values()].filter(x => x.pts.length).map(x => ({ ...x, pts: x.pts.sort((a, b) => a.d - b.d || a.was - b.was) }));
    const last = x => x.pts[x.pts.length - 1].v;
    return out.sort((a, b) => (a.cur == null) - (b.cur == null) || (a.cur ?? last(a)) - (b.cur ?? last(b)) || a.name.localeCompare(b.name)).slice(0, 8)
      .map((x, i) => { const at = (order || []).indexOf(x.name.toLowerCase().trim()); return { ...x, col: PH_COL[(at >= 0 ? at : i) % PH_COL.length] }; });   // 1D19: the colour follows the supplier, not its rank
  }
  function priceChartHtml(cols, cargo, order) {
    const ser = phSeries(cols, cargo, order); const pts = ser.flatMap(x => x.pts);
    const head = `<div class="qr-cx-ct">Price history <small>what each came to, for the same cargo</small></div>`;
    if (!pts.length) return `<div class="qr-cx-card">${head}<p class="qr-muted qr-ph-none">No totals to chart yet — the quotations have no fees that count for this cargo.</p></div>`;
    const t = dnum(todayIso()), phone = typeof window !== 'undefined' && window.innerWidth < 640;
    const W = phone ? 340 : 640, H = phone ? 240 : 250, R = phone ? 58 : 74, T = 14, B = 26; let L = phone ? 58 : 62;
    let x0 = Math.min(...pts.map(p => p.d), t - 60), x1 = Math.max(t + 20, ...pts.map(p => p.d + 20), ...ser.map(x => { const p = x.pts[x.pts.length - 1]; return p.until != null ? Math.min(p.until, t + 400) : t + 20; }));
    const a = new Date(x0 * 864e5); a.setUTCDate(1); x0 = Math.round(a.getTime() / 864e5);
    const bb = new Date(x1 * 864e5); bb.setUTCMonth(bb.getUTCMonth() + 1, 1); x1 = Math.round(bb.getTime() / 864e5);
    const vs = pts.map(p => p.v); let y0 = Math.min(...vs), y1 = Math.max(...vs); const pad = Math.max((y1 - y0) * .18, y1 * (y1 - y0 < y1 * .004 ? .06 : .004), 1);   // 1D19: prices that differ by little are still told apart
    y0 = Math.max(0, y0 - pad); y1 += pad;
    const st = Math.pow(10, Math.floor(Math.log10((y1 - y0) / 4))), stp = [1, 2, 2.5, 5, 10].map(k => k * st).find(k => (y1 - y0) / k <= 5) || st * 10;
    y0 = Math.floor(y0 / stp) * stp; y1 = Math.ceil(y1 / stp) * stp;
    const X = d => L + (d - x0) / (x1 - x0) * (W - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
    const kfmt = v => stp >= 1e5 && v >= 1e6 ? +(v / 1e6).toFixed(2) + 'M' : stp >= 1e3 && v >= 1e3 ? +(v / 1e3).toFixed(2) + 'k' : Number(v).toLocaleString('en-MY', { maximumFractionDigits: 0 });
    for (let v = y0; v <= y1 + stp / 2; v += stp) L = Math.max(L, Math.ceil(26 + kfmt(v).length * (phone ? 6.4 : 5.6)));
    let grid = ''; for (let v = y0; v <= y1 + stp / 2; v += stp) grid += `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="g"/><text x="${L - 6}" y="${(Y(v) + 4).toFixed(1)}" class="yl">RM ${kfmt(v)}</text>`;
    const months = (x1 - x0) / 30.4, every = phone ? (months > 18 ? 6 : months > 8 ? 3 : months > 4 ? 2 : 1) : (months > 30 ? 6 : months > 14 ? 3 : months > 7 ? 2 : 1);
    for (const m = new Date(x0 * 864e5); m.getTime() / 864e5 <= x1; m.setUTCMonth(m.getUTCMonth() + every)) { const d = Math.round(m.getTime() / 864e5); if (d < x0 || d > x1 - 5) continue;
      grid += `<text x="${X(d).toFixed(1)}" y="${H - 8}" class="xl">${MONTHS[m.getUTCMonth()]}${m.getUTCMonth() < every || d === x0 ? ' ' + String(m.getUTCFullYear()).slice(2) : ''}</text>`; }
    grid += `<line x1="${X(t).toFixed(1)}" x2="${X(t).toFixed(1)}" y1="${T - 4}" y2="${H - B}" class="now"/><text x="${(X(t) + 4).toFixed(1)}" y="${T + 6}" class="nowl">today</text>`;
    // 1C87: a dot where each price starts and one where the line ends (its valid-until date, or an arrow when the quotation
    // has no end date); the latest price written at the end of its line; a line that has ended is drawn fainter
    const labs = [];
    const lines = ser.map(x => { const P = x.pts; let dd = '';
      const lp = P[P.length - 1], open = lp.until == null, endD = Math.max(lp.d + 1, open ? t + 20 : Math.min(lp.until, t + 400)), ended = !open && lp.until < t;
      P.forEach((p, i) => { const end = i < P.length - 1 ? P[i + 1].d : endD;
        dd += `${i ? 'L' : 'M'}${X(p.d).toFixed(1)},${Y(p.v).toFixed(1)}H${X(Math.max(end, p.d)).toFixed(1)}`; });
      const dots = P.map(p => { const tip = `${x.name} · ${p.no}${p.ref ? ' · ' + p.ref : ''}|${rm(p.v)}|${p.was ? 'Earlier quotation from ' + day(isoOf(p.d)) + (p.until != null ? ' to ' + day(isoOf(p.until)) : '') : 'From ' + day(isoOf(p.d)) + (p.until != null ? ' to ' + day(isoOf(p.until)) : ' · no end date')}`;
        return `<g class="dot${p.was ? ' was' : ''}" data-qph="${esc(tip)}" data-qopen="${esc(p.id)}"><circle cx="${X(p.d).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="11" class="hit"/><circle cx="${X(p.d).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="4.5"/></g>`; }).join('');
      const ex = X(endD), ey = Y(lp.v);
      const etip = `${x.name} · ${lp.no}|${rm(lp.v)}|${open ? 'No end date written' : (ended ? 'Ended ' : 'Valid until ') + day(isoOf(lp.until))}`;
      const endMark = open ? `<path d="M${(ex - 1).toFixed(1)},${(ey - 5).toFixed(1)}L${(ex + 5).toFixed(1)},${ey.toFixed(1)}L${(ex - 1).toFixed(1)},${(ey + 5).toFixed(1)}" class="arr"/>`
        : `<circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="3.6" class="endc"/>`;
      labs.push({ x: ex, y: ey, t: rm(lp.v).replace('.00', ''), col: x.col, ended });
      return `<g class="ser${ended ? ' ended' : ''}" style="--c:var(${x.col})"><path d="${dd}" class="ln"/><g class="dot end" data-qph="${esc(etip)}" data-qopen="${esc(lp.id)}"><circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="10" class="hit"/>${endMark}</g>${dots}</g>`; }).join('');
    // the end labels: on the lines still running (on all when every line has ended), inside the plot; one that would touch
    // another is moved up or down (1D19: only then, with a thin line back to its end)
    if (labs.some(l => !l.ended)) for (let i = labs.length - 1; i >= 0; i--) if (labs[i].ended) labs.splice(i, 1);
    labs.sort((a, b) => a.y - b.y); const put = [];
    const lbl = labs.map(l => { const w = l.t.length * (phone ? 6.9 : 6.4), right = l.x + 8 + w < W - 2, a0 = right ? l.x + 8 : l.x - 4 - w, own = Math.min(H - B - 2, Math.max(T + 8, right ? l.y + 4 : l.y - 7));
      const ty = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6].map(k => own + k * 13).find(y => y >= T + 8 && y <= H - B - 2 && !put.some(q => q.a < a0 + w + 4 && q.a + q.w > a0 - 4 && Math.abs(q.y - y) < 12.5)) ?? own;
      put.push({ a: a0, w, y: ty });
      return `${Math.abs(ty - own) > 3 ? `<path d="M${l.x.toFixed(1)},${l.y.toFixed(1)}L${(right ? a0 - 2 : a0 + w + 2).toFixed(1)},${(ty - 4).toFixed(1)}" class="lead" style="--c:var(${l.col})"/>` : ''}<text x="${(right ? l.x + 8 : l.x - 4).toFixed(1)}" y="${ty.toFixed(1)}" class="endl${l.ended ? ' ended' : ''}${right ? '' : ' left'}" style="--c:var(${l.col})">${esc(l.t)}</text>`; }).join('');
    const earlier = ser.reduce((n, x) => n + x.pts.filter(p => p.was).length, 0);
    const legend = `<div class="qr-ph-legend">${ser.map(x => { const lp = x.pts[x.pts.length - 1], fp = x.pts[0], ch = x.pts.length > 1 ? lp.v - fp.v : null;
      return `<span style="--c:var(${x.col})"><i></i><b>${esc(x.name)}</b> ${rm(x.cur != null ? x.cur : lp.v)}${ch != null && Math.abs(ch) >= .005 ? `<small class="${ch > 0 ? 'up' : 'down'}">${ch > 0 ? '▲' : '▼'} ${rm(Math.abs(ch))} since ${day(isoOf(fp.d)).replace(/^\d+ /, '')}</small>` : ''}${x.cur == null && lp.until != null && lp.until < t ? `<small>ended ${day(isoOf(lp.until))}</small>` : ''}</span>`; }).join('')}</div>`;
    return `<div class="qr-cx-card qr-ph">${head}${legend}
      <div class="qr-ph-plot"><svg viewBox="0 0 ${W} ${H}"${phone ? ' class="sm"' : ''} role="img" aria-label="Price history of the quotations">${grid}${lines}${lbl}</svg><div class="qr-ph-tip" hidden></div></div>
      <p class="qr-muted qr-ph-note">${earlier ? `${earlier} earlier quotation${earlier === 1 ? '' : 's'} on the chart — replaced quotations are kept. ` : 'No earlier quotations yet — when a supplier sends new rates, replace the quotation and its old price stays here. '}Point at a dot for its price; click to open it.</p></div>`;
  }
  function cxData(g) {
    const calc = C(); if (!calc) return null;
    const ref = g.rows.find(isLive) || g.rows[0]; const cargo = calc.cargoOf(ref);
    const live = y => /valid|soon/.test(stKey(y));   // valid today (a quotation not valid yet is shown, not ranked)
    const cols = g.rows.map(y => { let e = null; try { e = calc.estimate(y, cargo); } catch (_) { e = null; }
      const by = {}, names = {}, eq = {}, eqNames = {}, kb = {}, kNames = {}; let cond = 0;
      if (e) for (const sec of e.sections) for (const r of sec.rows) { const k = bucketOf(r.line, y), q = eqKey(r.line.type);
        if (r.counted) { by[k] = (by[k] || 0) + r.amount;
          if (q) { eq[q] = (eq[q] || 0) + r.amount; (eqNames[q] = eqNames[q] || []).push(r.line.type || 'Fee'); }
          else { kb[k] = (kb[k] || 0) + r.amount; (kNames[k] = kNames[k] || []).push(r.line.type || 'Fee'); } }
        else if (isOpen(r.line)) cond++; }
      const sz = [...new Set((y.lines || []).map(l => eqKey(l.type)).filter(Boolean))];
      return { y, e, by, names, eq, eqNames, kb, kNames, sz, cond, total: e && e.total > 0 ? e.total : null }; });
    const rank = c => ({ valid: 0, soon: 0, future: 1, expired: 2, withdrawn: 3 })[stKey(c.y)];
    cols.sort((a, b) => rank(a) - rank(b) || (a.total == null) - (b.total == null) || (a.total || 0) - (b.total || 0) || String(a.y.supplier).localeCompare(String(b.y.supplier)));
    const lv = cols.filter(c => live(c.y) && c.total != null); const low = lv.length > 1 ? Math.min(...lv.map(c => c.total)) : null;
    const kinds = calc.BUCKETS.filter(([k]) => cols.some(c => c.by[k]));
    const restKinds = calc.BUCKETS.filter(([k]) => cols.some(c => c.kb[k]));
    const eqCnt = new Map(); cols.forEach(c => Object.keys(c.eq).forEach(q => eqCnt.set(q, (eqCnt.get(q) || 0) + 1)));
    const eqRows = [...eqCnt].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], undefined, { numeric: true })).map(([q]) => q);
    return { cargo, cols, low, kinds, restKinds, eqRows };
  }
  /* 1C87 · what is compared (asked): the route picked in Route at the top (else the route with the most quotations),
     one like-for-like comparison on it, and the suppliers left out of it — the list below follows the same choice */
  const cxSup = y => short(y.supplier).toLowerCase().trim();
  function cxContext(list) {
    const G = byRoute(list); if (!G.length) return null;
    const route = G.find(x => x.key === S.route) || G[0];
    const GG = cxGroups(route); const grp = GG.find(x => x.key === S.cxGroup) || GG[0]; S.cxGroup = grp.key;
    const key = route.key + '|' + grp.key, hide = new Set(S.cxHide[key] || []);
    return { G, route, GG, grp, key, hide, picked: !!S.route && route.key === S.route };
  }
  function setHide(key, set) { if (set.size) S.cxHide[key] = [...set]; else delete S.cxHide[key]; try { localStorage.setItem('bm.qr.cxhide', JSON.stringify(S.cxHide)); } catch (_) { /* private mode */ } }
  /** the validity in a few words, beside its dates (1C87) */
  function vShort(x) { const k = stKey(x), n = daysLeft(x);
    return k === 'expired' ? 'ended' : k === 'withdrawn' ? 'withdrawn' : k === 'future' ? 'not valid yet' : n == null ? 'valid' : n <= 0 ? 'ends today' : `${n} day${n === 1 ? '' : 's'} left`; }
  function compareBoardHtml(list) {
    const live = y => /valid|soon/.test(stKey(y));
    const X = cxContext(list); if (!X) return '';
    const { route, GG, grp, hide } = X;
    const sups = [...new Map(grp.rows.map(y => [cxSup(y), short(y.supplier)])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
    const order = sups.map(([k]) => k), slot = new Map(order.length <= PH_COL.length ? order.map((k, i) => [k, i]) : []), colOf = k => slot.has(k) ? `var(${PH_COL[slot.get(k)]})` : 'var(--qr-muted)';
    const g = { key: route.key, origin: route.origin, destination: route.destination, rows: grp.rows.filter(y => !hide.has(cxSup(y))) };
    const supBar = () => sups.length > 1 ? `<div class="qr-cx-sups" aria-label="Suppliers in this comparison"><span>Suppliers</span>${sups.map(([k, n]) => `<button type="button" class="qr-cx-sup${hide.has(k) ? ' off' : ''}" data-qcxsup="${esc(k)}" aria-pressed="${!hide.has(k)}"${slot.has(k) ? ` style="--c:${colOf(k)}"` : ' data-far'} title="${hide.has(k) ? 'Put ' + esc(n) + ' back in the comparison' : 'Leave ' + esc(n) + ' out of the comparison'}"><i aria-hidden="true">${hide.has(k) ? '+' : '✓'}</i>${esc(n)}</button>`).join('')}${hide.size ? `<button type="button" class="qr-btn ghost sm" data-qcxsupall>Show all (${hide.size} left out)</button>` : '<small>click a supplier to leave it out</small>'}</div>` : '';
    if (!g.rows.length) return `<section class="qr-gantt qr-cx" aria-label="Compare quotations"><div class="qr-cx-head"><h3>Compare quotations <small>${esc(route.origin)} → ${esc(route.destination)} · ${esc(grp.label)}</small></h3><button type="button" class="qr-btn ghost sm qr-g-hide" data-qa="gfold">Hide ▴</button></div>${supBar()}<p class="qr-muted">Every supplier is left out — click one to put it back.</p></section>`;
    const D = cxData(g); if (!D) return '';
    const { low, cargo, restKinds, eqRows } = D, every = D.cols;
    /* 1D19: as many quotations side by side as can be read, the lowest first; the others a page further — nothing is read sideways */
    const hostW = (host && host.clientWidth) || 1200, fit = hostW < 640 ? (every.some(c => c.total >= 1e4) ? 2 : 3) : Math.max(4, Math.min(PH_COL.length, Math.floor((hostW - 240) / 112)));
    const pages = Math.ceil(every.length / fit), at = S.cxPage && S.cxPage.key === X.key ? Math.max(0, Math.min(pages - 1, S.cxPage.n)) : 0, from = Math.min(at * fit, Math.max(0, every.length - fit)), cols = every.slice(from, from + fit);
    S.cxPage = { key: X.key, n: at };
    if (order.length > PH_COL.length) { const used = new Set(); for (const c of cols) { const k = cxSup(c.y); if (slot.has(k)) continue; let n = order.indexOf(k) % PH_COL.length; while (used.has(n)) n = (n + 1) % PH_COL.length; used.add(n); slot.set(k, n); } }   // more suppliers than colours: those on this page have one each
    const bySlot = []; slot.forEach((n, k) => { bySlot[n] = k; });
    const pager = pages > 1 ? `<div class="qr-cx-pager"><span><b>${from + 1} to ${from + cols.length}</b> of ${every.length} quotations, the lowest first</span><button type="button" class="qr-btn ghost sm" data-qcxpage="-1" ${at ? '' : 'disabled'}>Previous</button><button type="button" class="qr-btn ghost sm" data-qcxpage="1" ${at < pages - 1 ? '' : 'disabled'}>Next</button></div>` : '';
    const head = `<div class="qr-cx-head"><h3>Compare quotations <small>${esc(g.origin)} → ${esc(g.destination)} · ${esc(grp.label)} · ${every.length} quotation${every.length === 1 ? '' : 's'} · for ${esc(cargoWords(cargo))}</small></h3>
      ${X.picked || X.G.length < 2 ? '' : '<span class="qr-cx-hint">the route with the most quotations — pick another in Route above</span>'}
      <button type="button" class="qr-btn ghost sm qr-g-hide" data-qa="gfold" title="Hide the comparison">Hide ▴</button></div>
      ${GG.length > 1 ? `<div class="qr-cx-groups" role="tablist" aria-label="Like-for-like comparisons on this route"><span>Compare like for like</span>${GG.map(x => `<button type="button" role="tab" class="qr-cx-grp${x.key === grp.key ? ' on' : ''}" aria-selected="${x.key === grp.key}" data-qcxgrp="${esc(x.key)}">${esc(x.label)}<em>${x.rows.length}</em></button>`).join('')}</div>` : ''}${supBar()}`;
    // what the comparison says, in three lines (the analysis first)
    const vt = every.filter(c => live(c.y) && c.total != null).sort((a, b) => a.total - b.total);
    // 1D19: against the next price that is not the same; another supplier that asks the same is named
    const lessThan = v => { const next = v.find(c => c.total - v[0].total > .005), eq = [...new Set(v.slice(1).filter(c => c.total - v[0].total <= .005).map(c => short(c.y.supplier)))].filter(n => n !== short(v[0].y.supplier));
      return [eq.length ? `the same from ${eq.join(', ')}` : '', next ? `${rm(next.total - v[0].total)} less than ${short(next.y.supplier)}` : eq.length ? '' : 'every valid quotation here comes to the same'].filter(Boolean).join(' · '); };
    const sum = [];
    if (vt.length === 1) sum.push(['Only valid quotation', `${short(vt[0].y.supplier)} · ${rm(vt[0].total)}`, 'no other valid quotation on this route to compare']);
    else if (vt.length) sum.push(['Lowest valid', `${short(vt[0].y.supplier)} · ${rm(vt[0].total)}`, lessThan(vt)]);
    let gap = null; const rowsCmp = [...eqRows.map(q => [q, c => c.eq[q]]), ...restKinds.map(([k, l]) => [l, c => c.kb[k]])];
    for (const [l, val] of rowsCmp) { const v = every.filter(c => live(c.y) && val(c)); if (v.length < 2) continue;
      v.sort((a, b) => val(a) - val(b)); const d = val(v[v.length - 1]) - val(v[0]); if (d > 0.005 && (!gap || d > gap.d)) gap = { d, l, a: v[0], b: v[v.length - 1], val }; }
    if (gap) sum.push(['Biggest difference', `${gap.l} · ${rm(gap.d)}`, `${short(gap.a.y.supplier)} ${rm(gap.val(gap.a))} vs ${short(gap.b.y.supplier)} ${rm(gap.val(gap.b))}`]);
    const ends = every.filter(c => live(c.y) && c.y.validUntil).sort((a, b) => String(a.y.validUntil).localeCompare(String(b.y.validUntil)));
    if (ends.length) { const dl = daysLeft(ends[0].y); sum.push(['Ends first', `${short(ends[0].y.supplier)} · ${day(ends[0].y.validUntil)}`, dl == null ? '' : dl <= 0 ? 'ends today' : `${dl} day${dl === 1 ? '' : 's'} left`, stKey(ends[0].y)]); }
    // 1C87: a price that has ended but was lower than the lowest valid one — worth asking that supplier again
    const lowV = vt.length ? vt[0].total : null;
    const was = every.filter(c => !live(c.y) && stKey(c.y) !== 'future' && c.total != null && (lowV == null || c.total < lowV - .005)).sort((a, b) => a.total - b.total)[0];
    if (was) sum.push(['Lower before', `${short(was.y.supplier)} · ${rm(was.total)}`, `${was.y.validUntil ? (stKey(was.y) === 'withdrawn' ? 'withdrawn' : 'ended ' + day(was.y.validUntil)) : 'ended'}${lowV != null ? ' · ' + rm(lowV - was.total) + ' less than now — ask for new rates' : ''}`, 'expired']);
    const nx = every.filter(c => stKey(c.y) === 'future').sort((a, b) => String(startOf(a.y)).localeCompare(String(startOf(b.y))))[0];
    if (nx) sum.push(['Starts next', `${short(nx.y.supplier)} · ${day(startOf(nx.y))}`, nx.total != null ? `comes to ${rm(nx.total)}` : '', 'future']);
    else if (!vt.length) sum.push(['No valid quotation', 'on this route today', 'ask the suppliers for a new quotation', 'expired']);
    const sumHtml = sum.length ? `<div class="qr-cx-sum">${sum.map(([h, b, s2, k]) => `<div class="qr-cx-stat${k ? ' st-' + k : ''}"><span>${esc(h)}</span><b>${esc(b)}</b>${s2 ? `<small>${esc(s2)}</small>` : ''}</div>`).join('')}</div>` : '';
    // left · the price history (priceChartHtml) — 1C87: it took the place of the bars by kind of fee (asked)
    const isLow = c => low != null && c.total != null && live(c.y) && Math.abs(c.total - low) < 0.005;
    // right · the validity: from → until on one scale, today marked
    const t = dnum(todayIso()); const ss = cols.map(c => dnum(startOf(c.y))).filter(v => v != null), es = cols.map(c => dnum(c.y.validUntil)).filter(v => v != null);
    let lo = Math.min(t - 30, ...ss), hi = Math.max(t + 60, ...es); lo = Math.max(lo, t - 400); hi = Math.min(hi, t + 540); const span = Math.max(1, hi - lo), pc = n => Math.max(0, Math.min(100, (n - lo) / span * 100));
    const valid = `<div class="qr-cx-card"><div class="qr-cx-ct">Validity <small>${day(isoOf(lo))} – ${day(isoOf(hi))} · today marked</small></div>
      <div class="qr-cx-legend"><span><i class="st-valid"></i>Valid</span><span><i class="st-soon"></i>Ends within ${SOON} days</span><span><i class="st-future"></i>Not valid yet</span><span><i class="st-expired"></i>Ended</span></div>
      ${cols.map(c => { const x = c.y, k = stKey(x), s0 = dnum(startOf(x)), e0 = dnum(x.validUntil), open = e0 == null;
        const L = pc(s0 == null ? t : s0), R = open ? Math.min(100, pc(Math.max((s0 == null ? t : s0) + 21, t + 14))) : pc(e0 + 1);   // no end date: dashed, past today
        return `<button type="button" class="qr-cx-vrow st-${k}" data-qopen="${esc(x.id)}" title="${esc(stWords(x))}"><span class="qr-cx-dates"><b>${esc(short(x.supplier))}</b><small>${x.validUntil ? `${startOf(x) ? day(startOf(x)).replace(startOf(x).slice(0, 4) === x.validUntil.slice(0, 4) ? / \d{4}$/ : /$^/, '') : '—'} → ${day(x.validUntil)} · ${esc(vShort(x))}` : `from ${startOf(x) ? day(startOf(x)) : '—'} · no end date`}</small></span>
          <span class="qr-cx-vtrack" style="--now:${pc(t).toFixed(2)}%"><i class="${open ? 'open' : ''}" style="left:${L.toFixed(2)}%;width:${Math.max(1.2, R - L).toFixed(2)}%"></i></span></button>`; }).join('')}</div>`;
    // the compare list going down — beside the chart (under the validity) when it fits there whole, else across the page
    const side = hostW >= 1000 && 150 + every.length * 165 <= (hostW - 60) * 0.46;
    // the compare list going down (1D19: a row that says nothing for anyone is left out — without SST the fees are the total)
    const anySst = every.some(c => c.e && c.e.sst > 0);
    const cell = (c, v, isL, sub) => `<td class="num${isL ? ' low' : ''}${/valid|soon/.test(stKey(c.y)) ? '' : ' off'}">${v != null && v > 0 ? `<b>${rm(v)}</b>` : '<span class="qr-muted">—</span>'}${sub || ''}</td>`;
    const table = `<div class="qr-cx-wrap"><table class="qr-table qr-cx-t" style="--n:${cols.length}"><thead><tr><th class="qr-cx-k">Compare list</th>${cols.map(c => `<th><button type="button" class="qr-cx-th" data-qopen="${esc(c.y.id)}" title="Open ${esc(c.y.recordNo)}"><b><i class="qr-cx-c" style="background:${colOf(cxSup(c.y))}" aria-hidden="true"></i>${esc(short(c.y.supplier))}</b><small>${esc(c.y.recordNo)}${modeOf(c.y) ? ' · ' + esc(modeOf(c.y)) : ''}</small></button>${pill(c.y)}</th>`).join('')}</tr></thead><tbody>
      ${every.some(c => c.sz.length) ? `<tr class="eqs"><th class="qr-cx-k">Equipment</th>${cols.map(c => `<td class="num${live(c.y) ? '' : ' off'}">${c.sz.length ? c.sz.map(q => `<span class="qr-cx-eq">${esc(q)}</span>`).join('') : '<span class="qr-muted">—</span>'}</td>`).join('')}</tr>` : ''}
      ${eqRows.length ? `<tr class="sec"><th class="qr-cx-k" colspan="${cols.length + 1}">By equipment</th></tr>` : ''}
      ${eqRows.map(q => { const v = every.filter(c => live(c.y) && c.eq[q]).map(c => c.eq[q]); const lw = v.length > 1 ? Math.min(...v) : null;
        const nouns = [...new Set(every.flatMap(c => (c.eqNames[q] || []).map(eqNoun)).filter(Boolean))];
        return `<tr><th class="qr-cx-k">${esc(q)}${nouns.length ? `<small>${esc(nouns.join(' · '))}</small>` : ''}</th>${cols.map(c => { const nm = c.eqNames[q] || [];
        return cell(c, c.eq[q], lw != null && live(c.y) && c.eq[q] && Math.abs(c.eq[q] - lw) < 0.005, nm.length ? `<small class="qr-cx-fees">${esc(nm.slice(0, 3).join(' · '))}${nm.length > 3 ? ` +${nm.length - 3}` : ''}</small>` : ''); }).join('')}</tr>`; }).join('')}
      ${restKinds.length ? `<tr class="sec"><th class="qr-cx-k" colspan="${cols.length + 1}">${eqRows.length ? 'Other fees, by kind' : 'By kind of fee'}</th></tr>` : ''}
      ${restKinds.map(([k, l]) => { const v = every.filter(c => live(c.y) && c.kb[k]).map(c => c.kb[k]); const lw = v.length > 1 ? Math.min(...v) : null;
        return `<tr><th class="qr-cx-k"><i style="background:${CX_COL[k]}"></i>${esc(l)}</th>${cols.map(c => { const nm = c.kNames[k] || [];
        if (!(c.kb[k] > 0) && inclCell(c.y, k)) return `<td class="num${live(c.y) ? '' : ' off'}"><span class="qr-incl" title="In another of its prices, or free">Included</span></td>`;
        return cell(c, c.kb[k], lw != null && live(c.y) && c.kb[k] && Math.abs(c.kb[k] - lw) < 0.005, nm.length ? `<small class="qr-cx-fees">${esc(nm.slice(0, 3).join(' · '))}${nm.length > 3 ? ` +${nm.length - 3}` : ''}</small>` : ''); }).join('')}</tr>`; }).join('')}
      ${anySst ? `<tr class="sub"><th class="qr-cx-k">Fees</th>${cols.map(c => cell(c, c.e ? c.e.fees : null, false)).join('')}</tr>
      <tr class="sub"><th class="qr-cx-k">SST</th>${cols.map(c => cell(c, c.e ? c.e.sst : null, false, c.e && c.e.sst > 0 && c.e.sstPercent ? `<small>${c.e.sstPercent}%</small>` : '')).join('')}</tr>` : ''}
      <tr class="tot"><th class="qr-cx-k">${anySst ? 'Total incl. SST' : 'Total'}</th>${cols.map(c => cell(c, c.total, isLow(c), isLow(c) ? '<em>lowest</em>' : low != null && c.total != null && live(c.y) ? `<small>+${rm(c.total - low)}</small>` : '')).join('')}</tr>
      ${every.some(c => c.cond) ? `<tr><th class="qr-cx-k">Only if incurred</th>${cols.map(c => `<td class="num">${c.cond ? `${c.cond} fee${c.cond === 1 ? '' : 's'}` : '<span class="qr-muted">—</span>'}</td>`).join('')}</tr>` : ''}
      ${every.some(c => (c.y.excludes || []).length) ? `<tr class="ex"><th class="qr-cx-k">Not included</th>${cols.map(c => `<td class="num">${(c.y.excludes || []).length ? `<small class="qr-cx-fees">${esc(c.y.excludes.slice(0, 4).join(' · '))}${c.y.excludes.length > 4 ? ` +${c.y.excludes.length - 4}` : ''}</small>` : '<span class="qr-muted">—</span>'}</td>`).join('')}</tr>` : ''}
      <tr class="vd"><th class="qr-cx-k">Valid until</th>${cols.map(c => `<td class="num st-${stKey(c.y)}"><b>${c.y.validUntil ? day(c.y.validUntil) : 'no end date'}</b><small>${esc(stWords(c.y))}</small></td>`).join('')}</tr>
      </tbody></table></div>
      <p class="qr-muted qr-cx-note">Fees for the same cargo (${esc(cargoWords(cargo))}). The lowest of each row and the lowest total among the valid quotations are marked; fees only if incurred, at cost or to be advised are not in the totals.</p>`;
    return `<section class="qr-gantt qr-cx" aria-label="Compare quotations">${head}${sumHtml}${pager}<div class="qr-cx-top${side ? ' beside' : ''}">${priceChartHtml(cols, cargo, bySlot)}${side ? `<div class="qr-cx-side">${valid}${table}</div>` : valid}</div>${side ? '' : table}</section>`;   // 1C87: a few quotations — the compare list beside the chart, under the validity
  }
  /* ── 1D19 · Export to Excel: the comparison on the page, the quotations listed, and every fee of each ── */
  function compareSheet(X, D) {
    const { cols, low, eqRows, restKinds, cargo } = D, live = c => isLive(c.y), N = cols.length;
    const line = (t, f, s) => ({ c: [t, ...cols.map(f)], ...(s ? { s } : {}) });
    // the lowest of a row among the quotations valid today
    const least = (t, val, s) => { const v = cols.filter(c => live(c) && val(c) > 0).map(val), lw = v.length > 1 ? Math.min(...v) : null; return line(t, c => { const n = val(c); return n > 0 ? { v: n, low: lw != null && live(c) && Math.abs(n - lw) < 0.005 } : ''; }, s); };
    const words = f => c => ({ v: f(c), k: 'text' });
    return { name: 'Comparison', title: `${X.route.origin} to ${X.route.destination}`, sub: `${X.grp.label}. ${N} quotation${N === 1 ? '' : 's'}, for ${cargoWords(cargo)}`, wide: N > 3,
      columns: [{ t: 'Compared', w: 30 }, ...cols.map(c => ({ t: short(c.y.supplier) + '\n' + c.y.recordNo, w: 22, k: 'money' }))],
      rows: [line('Their quotation no.', words(c => c.y.quoteRef || '')), line('Validity', words(c => stWords(c.y))), line('Mode', words(c => modeOf(c.y))),
        ...(eqRows.length ? [{ c: ['By equipment'], s: 'head' }] : []), ...eqRows.map(q => least(q, c => c.eq[q] || 0)),
        ...(restKinds.length ? [{ c: [eqRows.length ? 'Other fees, by kind' : 'By kind of fee'], s: 'head' }] : []), ...restKinds.map(([k, l]) => { const r = least(l, c => c.kb[k] || 0); r.c = r.c.map((v, i) => i && v === '' && inclCell(cols[i - 1].y, k) ? { v: 'Included', k: 'text' } : v); return r; }),
        ...(cols.some(c => c.e && c.e.sst > 0) ? [line('Fees', c => c.e ? c.e.fees : '', 'sub'), line('SST', c => c.e && c.e.sst > 0 ? c.e.sst : '')] : []), line('Total incl. SST', c => c.total != null ? { v: c.total, low: low != null && live(c) && Math.abs(c.total - low) < 0.005 } : '', 'total'),
        ...[line('Only if incurred', words(c => c.cond ? c.cond + ' fee' + (c.cond === 1 ? '' : 's') : '')), line('Not included', words(c => (c.y.excludes || []).join(', ')))].filter(r => r.c.slice(1).some(v => v.v)), line('Valid until', c => ({ v: c.y.validUntil || 'no end date', k: 'date' }))],
      note: 'In green: the lowest of the row among the quotations valid on the day of this file. Fees only if incurred, at cost or to be advised are not in the totals.' };
  }
  function listSheets(list) {
    const calc = C(), est = new Map(list.map(x => [x.id, calc ? calc.estimate(x) : null])), how = c => ({ if: 'If incurred', cost: 'At cost', tba: 'To be advised', incl: 'Included' })[c] || 'Always';
    const own = x => { const t = totalOf(x); return t ? t.v : ''; };
    return [{ name: 'Quotations', title: 'Quote records', sub: `${list.length} quotation${list.length === 1 ? '' : 's'}`, wide: true, filter: true,
      columns: [['QR no.', 11], ['Supplier', 28], ['From', 20], ['To', 20], ['Project', 12], ['Mode', 9], ['Direction', 11], ['Term', 14], ['Their quotation no.', 18], ['Quotation date', 13, 'date'], ['Valid from', 13, 'date'], ['Valid until', 13, 'date'], ['Validity', 20], ['Cargo quoted', 22], ['Fees', 7, 'num'], ['Comes to (RM)', 15, 'money'], ['SST %', 8, 'num'], ['Payment', 12], ['Not included', 28], ['Notes', 30]].map(([t, w, k]) => ({ t, w, k })),
      rows: list.map(x => [x.recordNo, x.supplier, x.origin, x.destination, x.project, x.mode, x.direction, x.term, x.quoteRef, x.quoteDate, x.validFrom, x.validUntil, stWords(x), cargoLine(x) || (x.cargo || {}).text, (x.lines || []).length, own(x), x.sstPercent || '', x.payment, (x.excludes || []).join(', '), x.notes]) },
    { name: 'Fees', title: 'Fees of these quotations', sub: 'Each fee with its own rate, and what it comes to for the cargo of its quotation', wide: true, filter: true,
      columns: [['QR no.', 11], ['Supplier', 26], ['From', 18], ['To', 18], ['Heading', 20], ['Fee', 34], ['Rate', 12, 'num'], ['Currency', 10], ['Ex. rate', 9, 'num'], ['Per', 12], ['Quantity', 10, 'num'], ['Minimum', 11, 'num'], ['SST', 7], ['Charged', 14], ['Comes to (RM)', 15, 'money'], ['Note', 30]].map(([t, w, k]) => ({ t, w, k })),
      rows: list.flatMap(x => { const e = est.get(x.id); return (e ? e.sections.flatMap(q => q.rows) : (x.lines || []).map(l => ({ line: l }))).map(r => { const l = r.line; return [x.recordNo, x.supplier, x.origin, x.destination, l.section || '', l.type, l.rate == null || l.rate === 0 ? '' : l.rate, l.currency || x.currency || 'MYR', l.fx || '', perW(l.uom), l.qty || '', l.min || '', l.sst ? 'Yes' : '', l.alt ? 'Alternative' : how(l.cond), r.counted ? r.amount : '', [l.note, inclList(l.incl).length ? 'Includes ' + inclList(l.incl).join(', ') : ''].filter(Boolean).join('. ')]; }); }) }];
  }
  async function exportList() {
    const list = byRoute(shown()).flatMap(g => g.rows); if (!list.length || S.busy || !window.BMQuoteData) return;
    const X = S.gHide ? null : cxContext(S._board || list), rows = X ? X.grp.rows.filter(y => !X.hide.has(cxSup(y))) : [], D = rows.length ? cxData({ rows }) : null;
    S.busy = 'export'; render();
    try { await window.BMQuoteData.excel('Quote records ' + (S.route && X ? `${X.route.origin} to ${X.route.destination} ` : '') + todayIso(), [...(D ? [compareSheet(X, D)] : []), ...listSheets(list)]); toast('✓ The Excel file is in your downloads', 'good'); }
    catch (e) { toast(esc(e.message), 'bad'); }
    S.busy = ''; render();
  }
  /** 1C84 · the validity timeline: one bar per quote, from when it is valid to when it ends, by route; today a line.
   *  1C85: many quotations stay tidy — a route can be folded to one line (its quotes stacked thin in it), a window of
   *  6 months / 1 year / 2 years / all, the first 24 quotes then "show all". */
  function ganttHtml(list) {
    const t = dnum(todayIso());
    const rows = list.map(x => { const s = dnum(startOf(x)), e = dnum(x.validUntil); return { x, s: s == null ? (e == null ? t : Math.min(t, e)) : s, e, open: e == null }; });
    const W = { '6m': [60, 120], '1y': [120, 240], '2y': [240, 480] }[S.gRange];
    let lo, hi;
    if (W) { lo = t - W[0]; hi = t + W[1]; }
    else { lo = Math.min(t - 30, ...rows.map(r => r.s)); hi = Math.max(t + 90, ...rows.map(r => r.e == null ? t + 90 : r.e)); lo = Math.max(lo, t - 400); hi = Math.min(hi, t + 540); }
    const a = new Date(lo * 864e5); a.setUTCDate(1); lo = Math.round(a.getTime() / 864e5);
    const b = new Date(hi * 864e5); b.setUTCMonth(b.getUTCMonth() + 1, 1); hi = Math.round(b.getTime() / 864e5);
    const span = hi - lo, pc = n => Math.max(0, Math.min(100, (n - lo) / span * 100));
    const ticks = []; for (const m = new Date(lo * 864e5); m.getTime() / 864e5 < hi; m.setUTCMonth(m.getUTCMonth() + 1)) ticks.push({ at: pc(m.getTime() / 864e5), mo: MONTHS[m.getUTCMonth()], y: m.getUTCMonth() === 0 || !ticks.length ? m.getUTCFullYear() : '' });
    const now = pc(t).toFixed(2);
    const grid = ticks.map(k => `linear-gradient(90deg,transparent calc(${k.at.toFixed(2)}% - .5px),var(--qr-gline) calc(${k.at.toFixed(2)}% - .5px),var(--qr-gline) calc(${k.at.toFixed(2)}% + .5px),transparent calc(${k.at.toFixed(2)}% + .5px))`).join(',');
    // 1C85: a quotation with no end date written is a short dashed stub from its start (not a bar to the end of the
    // timeline); the words are beside the bar (after it, or before it near the right edge)
    const bar = (x, thin) => { const r = rows.find(y => y.x === x), s = r.s, e = r.e == null ? Math.min(hi, s + 21) : r.e, k = stKey(x);
      if (e < lo || s > hi) return ''; const L0 = pc(s), Wd = Math.max(pc(e + 1) - L0, .8), cutL = s < lo, cutR = r.e != null && r.e > hi;
      const lab = r.open ? 'no end date written' : k === 'expired' ? 'ended ' + day(x.validUntil).replace(/ \d{4}$/, '') : k === 'withdrawn' ? 'withdrawn' : k === 'soon' ? 'ends ' + inDays(daysLeft(x)) : 'to ' + day(x.validUntil);
      const narrow = !thin, flip = narrow && L0 + Wd > 72;   // 1C85 (5): the words always beside the bar, never inside it (asked)
      return `<span class="qr-g-bar st-${k}${r.open ? ' open' : ''}${cutL ? ' cutl' : ''}${cutR ? ' cutr' : ''}${thin ? ' thin' : ''}${narrow ? ' narrow' : ''}${flip ? ' flip' : ''}" style="left:${L0.toFixed(2)}%;width:${Wd.toFixed(2)}%">${thin ? '' : `<i>${esc(lab)}</i>`}</span>`; };
    const G = byRoute(list); const MAXR = S.gAll ? 400 : 24; let n = 0, cut = 0;
    // 1C87 · like Job › Analysis: the quotations of a route compared on the left (each for the same cargo — the cargo of
    // the route's first valid quotation — the lowest valid marked), their validity on the right
    const cmpOf = g => { const calc = C(); if (!calc) return null; const ref = g.rows.find(y => y.state === 'Valid') || g.rows[0];
      const cargo = calc.cargoOf(ref), tot = new Map(); for (const y of g.rows) { let v = null; try { v = calc.estimate(y, cargo).total; } catch (_) { v = null; } tot.set(y.id, v > 0 ? v : null); }
      const live = g.rows.filter(y => y.state === 'Valid' && tot.get(y.id)); const low = live.length ? Math.min(...live.map(y => tot.get(y.id))) : null;
      const lowRow = low == null ? null : live.find(y => Math.abs(tot.get(y.id) - low) < 0.005);
      return { cargo, tot, low, lowRow, n: live.length }; };
    const g1 = cm => cm.tot.size > 1;   // a route with one quotation: nothing to compare
    const cmpCells = (x, cm) => { const v = cm ? cm.tot.get(x.id) : null, isLow = cm && cm.n > 1 && cm.low != null && x.state === 'Valid' && v != null && Math.abs(v - cm.low) < 0.005;
      const more = cm && cm.n > 0 && cm.low != null && v != null && !isLow && g1(cm) ? v - cm.low : null;
      return `<span class="c-s"><b>${esc(short(x.supplier))}</b><small>${esc(x.recordNo)}${modeOf(x) ? ' · ' + esc(modeOf(x)) : ''}</small></span>
        <span class="c-t${isLow ? ' low' : ''}">${v != null ? `<b>${rm(v)}</b>` : '<span class="qr-muted">no total</span>'}${isLow ? '<em>lowest</em>' : more != null && more > 0.005 ? `<small>+${rm(more)}</small>` : ''}</span>
        <span class="c-f">${(x.lines || []).length}</span>`; };
    const body = G.map(g => { const fold = S.gFold.has(g.key), cm = cmpOf(g);
      const basis = cm ? `for ${esc(cargoWords(cm.cargo))}` : '';
      const head = `<button type="button" class="qr-g-route${fold ? '' : ' open'}" data-qgfold="${esc(g.key)}" aria-expanded="${!fold}" title="${esc(g.origin)} → ${esc(g.destination)} — ${fold ? 'show each quotation' : 'one line for this route'}"><span class="qr-g-rt"><span aria-hidden="true">${fold ? '▸' : '▾'}</span> ${esc(g.origin)} <i aria-hidden="true">→</i> ${esc(g.destination)} <small>${g.rows.length}</small>${!fold && basis && g.rows.length > 1 ? `<span class="qr-g-basis">compared ${basis}</span>` : ''}${fold && cm && cm.lowRow ? `<span class="qr-g-basis">lowest <b>${rm(cm.low)}</b> · ${esc(short(cm.lowRow.supplier))}</span>` : ''}</span>${fold ? `<span class="qr-g-track qr-g-stack">${g.rows.slice(0, 8).map(x => bar(x, true)).join('')}</span>` : ''}</button>`;
      if (fold) return head;
      const rs = g.rows.filter(() => { if (n >= MAXR) { cut++; return false; } n++; return true; }); if (!rs.length) return head;
      return head + rs.map(x => {
        const tip = `${x.recordNo} · ${x.supplier} · ${x.origin} → ${x.destination} · ${startOf(x) ? day(startOf(x)) : '?'} – ${x.validUntil ? day(x.validUntil) : 'no end date'} · ${stWords(x)}`;
        return `<button type="button" class="qr-g-row k-${stKey(x)}${S.cur && S.cur.id === x.id ? ' on' : ''}" data-qopen="${esc(x.id)}" title="${esc(tip)}"><span class="qr-g-lab qr-g-cmp">${cmpCells(x, cm)}</span>
          <span class="qr-g-track">${bar(x)}</span></button>`; }).join(''); }).join('');
    const legend = [['valid', 'Valid'], ['soon', `Ends within ${SOON} days`], ['future', 'Not valid yet'], ['expired', 'Expired'], ['withdrawn', 'Withdrawn']].filter(([k]) => list.some(x => stKey(x) === k));
    const ranges = [['6m', '6 months'], ['1y', '1 year'], ['2y', '2 years'], ['', 'All']];
    return `<section class="qr-gantt" aria-label="Validity timeline"><div class="qr-g-head"><h3>Compare &amp; validity <small>${day(isoOf(lo)).replace(/^\d+ /, '')} – ${day(isoOf(hi - 1)).replace(/^\d+ /, '')}</small></h3>
      <span class="qr-g-range" role="group" aria-label="Time window">${ranges.map(([k, l]) => `<button type="button" data-qgrange="${k}" aria-pressed="${(S.gRange || '') === k}">${l}</button>`).join('')}</span>
      ${G.length > 1 ? `<button type="button" class="qr-btn ghost sm" data-qa="gfoldall">${G.every(g => S.gFold.has(g.key)) ? 'Open every route' : 'One line per route'}</button>` : ''}
      <span class="qr-g-legend">${legend.map(([k, l]) => `<span><i class="st-${k}"></i>${l}</span>`).join('')}<span><i class="now"></i>Today</span></span>
      <button type="button" class="qr-btn ghost sm qr-g-hide" data-qa="gfold" title="Hide the validity timeline">Hide ▴</button></div>
      <div class="qr-g-scroll"><div class="qr-g" style="--qr-now:${now}%;--qr-grid:${grid || 'none'}">
       <div class="qr-g-axis"><span class="qr-g-lab qr-g-cmp qr-g-cmph"><span class="c-s">Supplier</span><span class="c-t" title="Each quotation's fees for the same cargo (the route's first valid quotation's), SST included">Comes to</span><span class="c-f" title="Fees on the quotation">Fees</span></span><span class="qr-g-track">${ticks.map(k => `<i style="left:${k.at.toFixed(2)}%">${k.mo}${k.y ? ' <b>' + k.y + '</b>' : ''}</i>`).join('')}<em style="left:${now}%">Today</em></span></div>
       ${body}</div></div>
      ${cut ? `<button type="button" class="qr-btn ghost sm qr-g-more" data-qa="gall">Show all ${n + cut} quotes on the timeline</button>` : S.gAll && n > 24 ? '<button type="button" class="qr-btn ghost sm qr-g-more" data-qa="gall">Show fewer</button>' : ''}</section>`;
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
  /** the other suppliers' quotations on the same route, for the same cargo: what each comes to, by kind of fee */
  function compareHtml(x) {
    const same = S.list.filter(y => routeKey(y) === routeKey(x));
    if (same.length < 2) return `<div class="qr-cmp none"><h4>Other suppliers on this route</h4><p>No other supplier has a quotation for ${esc(x.origin)} → ${esc(x.destination)} yet — add one to compare.</p></div>`;
    const calc = C(); if (!calc) return '';
    const cargo = S.calc && S.calc.id === x.id ? S.calc.cargo : calc.cargoOf(x);
    const rank = y => ({ valid: 0, soon: 1, future: 2, expired: 3, withdrawn: 4 })[stKey(y)];
    const rows = same.slice().sort((a, b) => (a.id === x.id ? -1 : b.id === x.id ? 1 : 0) || rank(a) - rank(b)).map(y => { const e = calc.estimate(y, cargo);
      const by = {}; for (const s of e.sections) for (const r of s.rows) if (r.counted) { const k = bucketOf(r.line, y); by[k] = (by[k] || 0) + r.amount; }
      return { y, e, by, open: (y.lines || []).filter(isOpen).length }; });
    const cols = calc.BUCKETS.filter(([k]) => rows.some(r => r.by[k]));
    const live = rows.filter(r => isLive(r.y) && r.e.total > 0);
    const low = live.length > 1 ? Math.min(...live.map(r => r.e.total)) : null;
    return `<div class="qr-cmp"><h4>Other suppliers on this route <small>${same.length - 1} other quotation${same.length === 2 ? '' : 's'} · for ${esc(cargoWords(cargo))}${cargo.trips > 1 ? ' · ' + cargo.trips + ' trips' : ''}</small></h4>
      <div class="qr-cmp-scroll"><table class="qr-table qr-cmp-t"><thead><tr><th>Supplier</th>${cols.map(([, l]) => `<th class="num">${esc(l)}</th>`).join('')}<th class="num">Total incl. SST</th><th>Validity</th></tr></thead><tbody>
      ${rows.map(r => { const y = r.y; const isLow = low != null && isLive(y) && Math.abs(r.e.total - low) < 0.005;
        return `<tr class="${y.id === x.id ? 'me' : ''} k-${stKey(y)}"${y.id === x.id ? '' : ` data-qopen="${esc(y.id)}" tabindex="0" title="Open ${esc(y.recordNo)}"`}><td><b>${esc(short(y.supplier))}</b><small>${esc(y.recordNo)}${y.id === x.id ? ' · this record' : ''}</small></td>
        ${cols.map(([k]) => `<td class="num">${r.by[k] ? rm(r.by[k]) : inclCell(y, k) ? '<span class="qr-incl">Included</span>' : '<span class="qr-muted">—</span>'}</td>`).join('')}
        <td class="num${isLow ? ' low' : ''}"><b>${r.e.total ? rm(r.e.total) : '—'}</b>${isLow ? '<em>lowest</em>' : ''}${r.open ? `<small>+ ${r.open} if incurred</small>` : ''}</td><td>${pill(y)}</td></tr>`; }).join('')}</tbody></table></div>
      <p class="qr-muted">Each quotation's own fees for the same cargo; fees only if incurred, at cost or to be advised are not in the totals.</p></div>`;
  }
  /** 1C85 (5) · under an amount: the quantity it was charged for (× 2.4), or "minimum" when the minimum was charged —
   *  nothing for a fee charged once (per B/L, per set, one trip) */
  function howMuch(r, l, lc) {
    const fx = lc !== 'MYR' ? (Number(l.fx) || 0) : 1;
    if (!(l.rate > 0) || r.qty == null || !fx) return '';
    if (l.min && Math.abs(r.amount - l.min * fx) < 0.01 && l.rate * r.qty * fx < r.amount - 0.005) return '<small>minimum</small>';
    if (Math.abs(r.qty - 1) < 0.0005) return '';
    return Math.abs(r.amount - l.rate * r.qty * fx) < 0.01 ? `<small>× ${+r.qty.toFixed(3)}</small>` : '';
  }
  /** the fees of a record under their headings: rate, per, minimum, how it is charged, and what it comes to for the cargo */
  function feesTable(x, cargo) {
    const calc = C(); const e = calc ? calc.estimate(x, cargo) : null; const cur = x.currency || 'MYR';
    if (!e) return '';
    const rem = e.sections.some(s => s.rows.some(r => r.line.sst || r.line.alt || r.line.cond || r.line.from === 'terms')), W = rem ? 4 : 3;   // 1D19
    const body = e.sections.map(s => `${e.sections.length > 1 || s.name !== 'Charges' ? `<tr class="qr-sec"><th colspan="${W}">${esc(s.name)}</th><th class="num">${s.total && s.rows.length > 1 ? rm(s.total) : ''}</th></tr>` : ''}
      ${s.rows.map(r => { const l = r.line; const lc = l.currency && l.currency !== 'MYR' ? l.currency : cur;
        const how = l.alt ? 'alternative — not counted' : l.cond ? calc.condWord(l.cond).toLowerCase() : '';
        const pc = String(l.uom || '').toUpperCase() === '%', incl = Array.isArray(l.incl) ? l.incl : [];
        const of = { freight: 'of the freight', all: 'of all the fees', value: 'of the cargo value' }[(calc.pctOn ? calc.pctOn(l) : 'freight')];
        return `<tr class="${r.counted ? '' : 'nc'}"><td>${esc(l.type)}${incl.length ? `<small>Includes ${esc(incl.join(', '))}</small>` : ''}${l.note ? `<small>${esc(l.note)}</small>` : ''}</td>
          <td class="num">${l.rate != null && l.rate !== 0 ? (pc ? `${esc(+l.rate)} %` : rmRate(l.rate, lc)) : '<span class="qr-muted">—</span>'}${l.fx && lc !== 'MYR' && !pc ? `<small>× ${esc(l.fx)}</small>` : ''}</td>
          <td>${pc ? esc(of) : esc(perW(l.uom))}${l.min && !(l.rate > 0 && Math.abs(l.min - l.rate) < 0.005) ? `<small>min ${rmRate(l.min, lc)}</small>` : ''}</td>
          ${rem ? `<td class="qr-rem">${l.sst ? '<span class="qr-tag">SST</span>' : ''}${how ? `<span class="qr-tag soft">${esc(how)}</span>` : ''}${l.from === 'terms' ? '<span class="qr-tag soft" title="Found in the supplier’s notes or terms, not in their table of fees">from the terms</span>' : ''}</td>` : ''}
          <td class="num">${r.counted ? `${rm(r.amount)}${pc && r.base ? `<small>of ${rm(r.base)}</small>` : howMuch(r, l, lc)}` : l.cond === 'incl' ? '<span class="qr-incl">Included</span>' : '<span class="qr-muted">—</span>'}</td></tr>`; }).join('')}`).join('');
    const ck = e.check && (!S.calc || S.calc.id !== x.id || S.calc.own);
    // a minimum of one unit on the per-CBM / W/M fees is said once, above the table
    const one = (x.lines || []).filter(l => l.min && l.rate > 0 && Math.abs(l.min - l.rate) < 0.005 && !/^(BL|SET|SHPT|LOT|UNIT|TXN|TRIP)$/i.test(String(l.uom)));
    return `${one.length ? `<p class="qr-minnote">Minimum one unit (1 ${esc(perW(one[0].uom))}) on ${one.length === (x.lines || []).filter(l => /^(CBM|W\/M|KG|TON)$/i.test(String(l.uom))).length ? 'every per-' + esc(perW(one[0].uom)) + ' fee' : one.length + ' fee' + (one.length === 1 ? '' : 's')}.</p>` : ''}<div class="qr-fees-wrap"><table class="qr-table qr-rates-t"><thead><tr><th>Fee</th><th class="num">Rate</th><th>Per</th>${rem ? '<th>Charged</th>' : ''}<th class="num">Comes to</th></tr></thead><tbody>${body || `<tr><td colspan="${W + 1}" class="qr-muted">No fees written.</td></tr>`}</tbody>
      <tfoot>${e.sst ? `<tr><th colspan="${W}">Fees</th><td class="num">${rm(e.fees)}</td></tr><tr><th colspan="${W}">SST ${esc(e.sstPercent)} %</th><td class="num">${rm(e.sst)}</td></tr>` : ''}<tr class="qr-total"><th colspan="${W}">Total</th><td class="num">${rm(e.total)}</td></tr></tfoot></table>
      ${ck ? (e.check.ok ? `<p class="qr-ok">✓ The same as the supplier’s own total ${rm(e.check.theirs)}${e.check.terms ? ` — plus ${rm(e.check.terms)} of charges written only in their terms, counted here` : ''}</p>` : `<p class="qr-bad">The supplier’s own total is ${rm(e.check.theirs)} — check the fees against the quotation</p>`) : ''}
      ${(x.excludes || []).length ? `<p class="qr-excl"><b>Not included</b> ${esc(x.excludes.join(' · '))}</p>` : ''}</div>`;
  }
  /** 1C85 · what the quotation comes to for the cargo, at a glance, and whether it is the same as their own total */
  function heroHtml(x, cargo) {
    const calc = C(); if (!calc) return ''; const e = calc.estimate(x, cargo); if (!e || !(e.total > 0)) return '';
    // 1C85 (5): no comparison sentence here (asked) — the other suppliers are compared in the table further down
    const ck = e.check && (!S.calc || S.calc.id !== x.id || S.calc.own) ? (e.check.ok ? `<span class="qr-hck ok">✓ Same as their own total${e.check.terms ? ' + ' + rm(e.check.terms) + ' in their terms' : ''}</span>` : `<span class="qr-hck bad">Their own total is ${rm(e.check.theirs)} — check</span>`) : '';
    const open = (x.lines || []).filter(isOpen).length;
    return `<div class="qr-hero"><div class="qr-hmain"><span class="qr-hlab">Comes to</span><b class="qr-hamt">${rm(e.total)}</b>
      <span class="qr-hsub">for ${esc(cargoWords(cargo))}${cargo.trips > 1 ? ' · ' + cargo.trips + ' trips' : ''} ${e.sst ? ' · fees ' + rm(e.fees) + ' + SST ' + rm(e.sst) : ''}${open ? ` · + ${open} only if incurred` : ''}</span></div>
      <div class="qr-hside">${ck}</div></div>`;
  }
  /** 1D19 · the message that asks the supplier for new rates: written from the quotation, changed as you like, sent from
   *  WhatsApp or your own mail program (nothing is sent from here) */
  function askWords(x) {
    const cur = x.currency || 'MYR';
    return window.BMQuoteData.askText({ ref: x.quoteRef, route: `${x.origin} → ${x.destination}`, what: [x.mode, x.term].filter(Boolean).join(', '), until: x.validUntil, ended: x.state === 'Expired',
      lines: (x.lines || []).filter(l => l.cond !== 'incl' && !l.alt && !(Number(l.rate) < 0)).map(l => { const pc = String(l.uom || '').toUpperCase() === '%';
        return { name: l.type + (pc && l.rate ? ` (now ${+l.rate} %)` : ''), rate: pc ? 0 : Number(l.rate) || 0, per: perW(l.uom), cur: l.currency || cur }; }), cargo: cargoLine(x) });
  }
  function askHtml(x) {
    if (!window.BMQuoteData) return ''; const t = S.askTx && S.askTx.id === x.id ? S.askTx.text : askWords(x);
    return `<section class="qr-ask" aria-label="Ask ${esc(x.supplier)} for new rates"><div class="qr-askh"><b>Ask ${esc(x.supplier)} for new rates</b><button type="button" class="qr-btn ghost sm" data-qa="askclose">Close</button></div>
      <textarea data-qasktx rows="${Math.min(18, t.split('\n').length + 1)}" aria-label="The message">${esc(t)}</textarea>
      <div class="qr-askb"><button type="button" class="qr-btn primary" data-qasksend="wa">WhatsApp</button><button type="button" class="qr-btn" data-qasksend="mail">E-mail</button><button type="button" class="qr-btn" data-qasksend="copy">Copy</button><small>Change the words as you like. When the new quotation arrives: Replace with a new quotation.</small></div></section>`;
  }
  function detailHtml(x) {
    // 1C85: quote records are not reviewed any more (the Review block is gone)
    const back = S.back && window.BMRequestView && BMRequestView.openRequest ? `<button type="button" class="qr-btn sm qr-back" data-qa="back">← Back to ${esc(S.back.no || 'the request')} — it compares this record now</button>` : '';
    const calc = C(); const own = calc ? calc.cargoOf(x) : {}; const cargo = S.calc && S.calc.id === x.id ? S.calc.cargo : own;
    const fact = (t, v) => v ? `<div><dt>${t}</dt><dd>${v}</dd></div>` : '';
    const ports = x.pol || x.pod ? `${esc(x.pol || '—')} <i aria-hidden="true">→</i> ${esc(x.pod || '—')}` : '';
    const cg = x.cargo || {};
    return `${back}<div class="qr-dhead"><div class="qr-dtitle"><span class="qr-no">${esc(x.recordNo)}</span><h3>${esc(x.supplier)}</h3><div class="qr-droute"><span>${esc(x.origin)}</span><i aria-hidden="true">→</i><span>${esc(x.destination)}</span>${x.project ? `<em>${esc(x.project)}</em>` : ''}</div></div>
      <div class="qr-dside">${pill(x, true)}<span class="qr-dgo">${canEdit() && askable(x) && window.BMQuoteData ? `<button type="button" class="qr-btn sm" data-qask="${esc(x.id)}" aria-expanded="${S.ask === x.id}">Ask for new rates</button>` : ''}${canJob() && x.state === 'Valid' ? `<button type="button" class="qr-btn sm" data-qjob="${esc(x.id)}" title="Jobs › Start a job, with this route filled in and its quotations to pick from">Start a job</button>` : ''}</span></div></div>
      ${S.ask === x.id ? askHtml(x) : ''}
      <div class="qr-dtop"><div id="qrHero">${heroHtml(x, cargo)}</div>${validityHtml(x)}</div>
      <dl class="qr-facts qr-ship">${fact('Supplier quotation no.', esc(x.quoteRef || 'not written'))}${fact('Quotation date', x.quoteDate ? day(x.quoteDate) : 'not written')}${fact('Mode', esc(modeOf(x)))}${fact('Term', esc(x.term || ''))}${fact('Ports', ports)}${fact('Consignee / site', esc(x.consignee || ''))}${fact('Cargo quoted', esc(cargoLine(x) || cg.text || ''))}${fact('Contact', esc(x.contact || ''))}${fact('Payment', esc(x.payment || ''))}${fact('Scanned file', (x.source || {}).name ? esc(x.source.name + (x.source.ai ? ' · read by AI' : '')) : '')}${fact('Added', [esc(x.createdBy || ''), day(String(x.createdAt || '').slice(0, 10))].filter(Boolean).join(' · '))}${x.replacedAt ? fact('Replaced', [esc(x.updatedBy || ''), day(String(x.replacedAt).slice(0, 10))].filter(Boolean).join(' · ')) : ''}</dl>
      <h4 class="qr-subh">Fees <small>${(x.lines || []).length} · ${esc(x.currency || 'MYR')}${Number(x.sstPercent) ? ' · SST ' + esc(x.sstPercent) + ' % on the fees marked' : ''}</small></h4>
      <div class="qr-calc" role="group" aria-label="What it comes to for another cargo"><span>For</span><label><input data-qcalc="cbm" value="${esc(cargo.cbm ?? '')}" inputmode="decimal" placeholder="—" aria-label="Volume (CBM)"> CBM</label><label><input data-qcalc="kg" value="${esc(cargo.kg ?? '')}" inputmode="decimal" placeholder="—" aria-label="Weight (kg)"> kg</label><label><input data-qcalc="trips" value="${esc(cargo.trips ?? 1)}" inputmode="numeric" aria-label="Trips"> trip(s)</label>${S.calc && S.calc.id === x.id && !S.calc.own ? '<button type="button" class="qr-btn ghost sm" data-qa="calcreset">The cargo quoted</button>' : '<small>the cargo quoted — change it to see another load</small>'}</div>
      <div id="qrFees">${feesTable(x, cargo)}</div>
      ${x.notes ? `<p class="qr-notes">${esc(x.notes)}</p>` : ''}${x.terms ? `<details class="qr-terms"><summary>The supplier’s terms</summary><p>${esc(x.terms)}</p></details>` : ''}
      <div id="qrCmp">${compareHtml(x)}</div>
      ${historyHtml(x)}
      ${S.delAsk === x.id ? `<div class="qr-delask" role="alertdialog" aria-labelledby="qrDelT"><b id="qrDelT">Delete ${esc(x.recordNo)} for good?</b><span>${esc(x.supplier)} · ${esc(x.origin)} → ${esc(x.destination)} — it cannot be brought back. Jobs that took a rate from it keep their rates. To stop offering it but keep it, use Withdraw.</span><div class="qr-dacts"><button type="button" class="qr-btn" data-qa="delno">Keep it</button><button type="button" class="qr-btn primary danger" data-qa="delyes" ${S.busy === 'del' ? 'disabled' : ''}>${S.busy === 'del' ? 'Deleting…' : 'Delete for good'}</button></div></div>` : ''}`;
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
  const blankLine = sec => ({ section: sec || '', type: '', rate: '', uom: 'W/M', min: '', currency: 'MYR', fx: '', sst: false, cond: '', alt: false, note: '', qty: '', kind: '', incl: '', pctOf: '' });
  // 1C87: the quantity priced, the kind of fee (blank: from its name), the fees a price includes, what a percentage is of
  const formLines = lines => (lines || []).map(l => ({ ...blankLine(l.section), ...l, rate: l.rate == null ? '' : String(l.rate), min: l.min == null ? '' : String(l.min), fx: l.fx == null ? '' : String(l.fx), currency: l.currency || 'MYR', uom: l.uom || 'TRIP',
    qty: l.qty == null ? '' : String(l.qty), kind: l.kind || '', incl: Array.isArray(l.incl) ? l.incl.join(', ') : String(l.incl || ''), pctOf: l.pctOf || '' }));
  const COUNTED_U = /^(TRIP|CONT|UNIT|SET|BL|SHPT|DAY|HOUR|LOT|TXN)$/;
  const inclList = v => (Array.isArray(v) ? v : String(v || '').split(/[,;\n]+/)).map(x => String(x).trim()).filter(Boolean).slice(0, 12);
  /** 1D19 · what a fee's second line says, in a few words (shown while it is folded) */
  function moreWords(l) {
    const w = [];
    if (l.qty && Number(l.qty) !== 1) w.push('× ' + l.qty); if (l.min) w.push('min ' + l.min); if (l.currency && l.currency !== 'MYR') w.push(l.currency + (l.fx ? ' × ' + l.fx : ''));
    if (l.cond) w.push({ if: 'if incurred', cost: 'at cost', tba: 'to be advised', incl: 'included' }[l.cond] || ''); if (l.alt) w.push('alternative');
    if (l.kind && C()) w.push((C().BUCKETS.find(b => b[0] === l.kind) || ['', ''])[1]); if (inclList(l.incl).length) w.push('includes ' + inclList(l.incl).join(', ')); if (l.note) w.push(l.note);
    return w.filter(Boolean).join(' · ');
  }
  function lineRow(l, i) {
    const opt = (v, t, cur) => `<option value="${esc(v)}"${v === cur ? ' selected' : ''}>${esc(t)}</option>`;
    const u = String(l.uom || 'TRIP').toUpperCase(); const units = UNITS.includes(u) ? UNITS : [u, ...UNITS];
    const allIn = /\ball[\s-]*in\b|inclusive|\bincl\b|including|door[\s-]*to[\s-]*door|package|lump\s*sum/i.test(l.type || '');
    const more = l.open != null ? l.open : !!(moreWords(l) || l.doubt || l.from === 'terms' || u === '%' || allIn);
    return `<div class="qr-fee${l.cond ? ' cond' : ''}${l.alt ? ' alt' : ''}" data-ql="${i}">
      <div class="qr-fee-a"><input data-lf="type" value="${esc(l.type)}" list="qrFees" placeholder="Fee — e.g. Ocean freight, BL fee, Delivery charges" aria-label="Fee ${i + 1}">
       <span class="qr-fee-rate"><input data-lf="rate"${l.doubt ? ' class="qr-doubted"' : ''} value="${esc(l.rate)}" inputmode="decimal" placeholder="${l.cond ? '—' : '0.00'}" aria-label="Rate ${i + 1}"><select data-lf="uom" aria-label="Per, fee ${i + 1}" title="${esc((C() && C().UNIT_HINT[u]) || '')}">${units.map(x => opt(x, 'per ' + (C() ? C().unitWord(x) : x), u)).join('')}</select></span>
       <label class="qr-ck qr-fee-sst" title="SST is charged on this fee"><input type="checkbox" data-lf="sst" ${l.sst ? 'checked' : ''}>SST</label>
       <button type="button" class="qr-btn ghost sm qr-fee-more" data-qmorefee="${i}" aria-expanded="${more}" title="Quantity, minimum, currency, when it is charged, kind and note">${more ? 'Less' : 'More'}</button>
       <button type="button" class="qr-x" data-qrm="${i}" aria-label="Remove fee ${i + 1}">×</button></div>
      <small class="qr-fee-sum"${more || !moreWords(l) ? ' hidden' : ''}>${esc(moreWords(l))}</small>
      <div class="qr-fee-b"${more ? '' : ' hidden'}>${l.from === 'terms' ? '<span class="qr-tag soft qr-fromterms" title="Found in the supplier’s notes or terms, not in their table of fees">From the terms</span>' : ''}${l.doubt ? `<button type="button" class="qr-tag soft qr-doubt" data-qdoubt="${i}" title="Not read the same way twice. Click when you have checked it against the original">${l.unreadable && !l.rate ? 'Type the price' : 'Check' + (l.doubt.length ? ' — or ' + esc(l.doubt.join(' / ')) : '')}</button>` : ''}
       ${u === '%' ? `<label title="What the percentage is of">Of<select data-lf="pctOf" aria-label="Percentage of, fee ${i + 1}">${[['freight', 'the freight'], ['all', 'all the fees'], ['value', 'the cargo value']].map(([v, t]) => opt(v, t, l.pctOf || 'freight')).join('')}</select></label>`
         : COUNTED_U.test(u) ? `<label title="How many the quotation priced — e.g. 2 for “2 x 40HC”">Qty<input data-lf="qty" value="${esc(l.qty || '')}" inputmode="decimal" placeholder="1" aria-label="Quantity, fee ${i + 1}"></label>` : ''}
       <label title="Minimum charge (amount)">Min<input data-lf="min" value="${esc(l.min)}" inputmode="decimal" placeholder="—" aria-label="Minimum, fee ${i + 1}"></label>
       <label>Cur<select data-lf="currency" aria-label="Currency, fee ${i + 1}">${['MYR', 'USD', 'SGD', 'EUR', 'CNY'].map(x => opt(x, x, l.currency || 'MYR')).join('')}</select></label>
       ${(l.currency || 'MYR') !== 'MYR' ? `<label title="MYR for 1 ${esc(l.currency)}">Ex. rate<input data-lf="fx" value="${esc(l.fx)}" inputmode="decimal" placeholder="e.g. 4.30" aria-label="Exchange rate, fee ${i + 1}"></label>` : ''}
       <label>Charged<select data-lf="cond" aria-label="Charged, fee ${i + 1}">${[['', 'Always'], ['if', 'If incurred'], ['cost', 'At cost / as per receipt'], ['tba', 'To be advised'], ['incl', 'Included / free']].map(([v, t]) => opt(v, t, l.cond || '')).join('')}</select></label>
       <label class="qr-ck" title="An alternative to another fee (e.g. tailgate instead of the normal truck) — not counted"><input type="checkbox" data-lf="alt" ${l.alt ? 'checked' : ''}>Alternative</label>
       <label title="The kind of fee, for comparing quotations — Auto follows the fee’s name">Kind<select data-lf="kind" aria-label="Kind of fee ${i + 1}">${opt('', 'Auto · ' + (C() ? (C().BUCKETS.find(b => b[0] === C().bucketOf({ ...l, kind: '' })) || ['', ''])[1] : ''), l.kind || '')}${(C() ? C().BUCKETS : []).map(([v, t]) => opt(v, t, l.kind || '')).join('')}</select></label>
       ${inclList(l.incl).length || allIn ? `<label class="qr-fee-incl" title="The fees this price includes, e.g. THC, D/O, haulage — they show as Included when quotations are compared">Includes<input data-lf="incl" value="${esc(inclList(l.incl).join(', '))}" placeholder="e.g. THC, D/O, haulage" aria-label="Includes, fee ${i + 1}"></label>` : ''}
       <input data-lf="note" class="qr-fee-note" value="${esc(l.note || '')}" placeholder="Note — e.g. per m3 or MT, whichever is higher" aria-label="Note, fee ${i + 1}"></div></div>`;
  }
  function feesHtml(f) {
    const groups = []; const at = new Map();
    f.lines.forEach((l, i) => { const k = String(l.section || '').trim(); if (!at.has(k)) { at.set(k, groups.length); groups.push({ name: k, idx: [] }); } groups[at.get(k)].idx.push(i); });
    return groups.map(g => `<section class="qr-fsec"><div class="qr-fsec-h"><input data-secname="${esc(g.name)}" value="${esc(g.name)}" list="qrSections" placeholder="Heading — e.g. Ocean freight, Destination charges" aria-label="Heading of these fees"><button type="button" class="qr-btn ghost sm" data-qa="addline" data-sec="${esc(g.name)}">+ Fee</button></div>
      ${g.idx.map(i => lineRow(f.lines[i], i)).join('')}</section>`).join('');
  }
  function checkHtml(f) {
    if (!C()) return '';
    const rec = recOfForm(f); const e = C().estimate(rec, C().cargoOf(rec)); const ck = e.check;
    const n = rec.lines.filter(l => !l.cond && !l.alt).length, cond = rec.lines.filter(isOpen).length, alt = rec.lines.filter(l => l.alt).length, inc = rec.lines.filter(l => l.cond === 'incl').length;
    return `<div class="qr-check${ck ? (ck.ok ? ' ok' : ' bad') : ''}" role="status"><b>${n} fee${n === 1 ? ' comes' : 's come'} to ${rm(e.fees)}${e.sst ? ` + SST ${rm(e.sst)} = ${rm(e.total)}` : ''}</b>
      <span>for the cargo above${cond ? ` · ${cond} only if incurred / at cost` : ''}${inc ? ` · ${inc} included / free` : ''}${alt ? ` · ${alt} alternative${alt === 1 ? '' : 's'} not counted` : ''}</span>
      ${ck ? (ck.ok ? `<span class="qr-ok">✓ the same as their total ${rm(ck.theirs)}${ck.terms ? ` — plus ${rm(ck.terms)} of charges written only in their terms, counted here` : ''}</span>` : `<span class="qr-bad">Their total is ${rm(ck.theirs)} — ${ck.diff > 0 ? rm(ck.diff) + ' more' : rm(-ck.diff) + ' less'} here: check the rates, the units, SST or the cargo</span>`) : '<span>Type their total to check the reading</span>'}</div>`;
  }
  /** the form as a record (numbers as numbers), for the live check and for saving */
  function recOfForm(f) {
    const num = v => { const x = parseFloat(String(v == null ? '' : v).replace(/,/g, '')); return isFinite(x) ? x : null; };
    const cargo = f.cargo || {}; const qt = f.quotedTotal || {};
    return { ...f, sstPercent: num(f.sstPercent) || 0, cargo: { pkgs: cargo.pkgs || '', kg: num(cargo.kg), cbm: num(cargo.cbm), text: cargo.text || '' },
      quotedTotal: { before: num(qt.before), sst: num(qt.sst), total: num(qt.total) },
      excludes: inclList(f.excludes),
      lines: f.lines.filter(l => String(l.type).trim() || String(l.rate).trim()).map(l => { const u = String(l.uom || '').toUpperCase();
        return { ...l, rate: num(l.rate), min: num(l.min), fx: num(l.fx), sst: !!l.sst, alt: !!l.alt, cond: l.cond || '', qty: COUNTED_U.test(u) ? num(l.qty) : null,
          kind: l.kind || '', incl: inclList(l.incl), pctOf: u === '%' ? (l.pctOf || 'freight') : '' }; }) };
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
  function formHtml() {
    const f = S.form; if (!f.cargo) f.cargo = {}; if (!f.quotedTotal) f.quotedTotal = {};
    const fees = [...new Set([...S.list.flatMap(x => (x.lines || []).map(l => l.type)), ...((L() && L().PRESETS) ? L().PRESETS.flatMap(g => g.items) : [])])].slice(0, 400);
    const sel = (name, list, cur, blankText) => `<select name="${name}">${blankText != null ? `<option value="">${esc(blankText)}</option>` : ''}${list.map(v => `<option${v === cur ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select>`;
    const conflict = !f.id ? conflictsOf(f) : [];
    const twins = !f.id && !f.replaceOf ? twinsOf(f).filter(x => !conflict.includes(x)) : [];
    // 1C52 (meeting): a quote record is 1 the supplier name, 2 From → To, 3 the scan of the supplier's quotation — the
    // rates, quotation no. and dates are read from it and can be checked and corrected here.
    const left = S.queue ? S.queue.items.length - S.queue.i - 1 : 0;
    return `<form class="qr-form" data-qform novalidate>${S.stale ? staleHtml() : ''}<div id="qrQueue">${queueHtml()}</div><div class="qr-form-head"><h3>${f.id ? 'Change ' + esc(f.recordNo || 'quote record') : f.replaceOf ? 'Replace ' + esc(f.replaceNo || 'the quote record') + ' — the new quotation' : 'New quote record'}</h3>
      <p>${S.queue ? 'Read from the file. Check it against the original, then save: the next one opens.' : 'Scan the supplier’s quotation (PDF, Excel, an Outlook e-mail or a photo): the supplier, the route, the cargo and every fee are read for you. Check them against the original, then save.'}</p></div>
      <label class="qr-drop big ${f.reading ? 'busy' : ''}"><input type="file" data-qfile accept="${ACCEPT}"><b>${f.reading ? esc(f.reading) : f.fileName ? '✓ ' + esc(f.fileName) + ' — scan another to read it again' : 'Scan the supplier’s quotation'}</b><small>${f.fileName && !f.reading ? (f.readBy === 'ai' ? 'Read by AI — ' : 'Read from the text — ') + 'check each fee against the original' : 'Drop the file here or click · everything below is filled in for you'}</small></label>
      ${f.readErr && !f.reading ? `<div class="qr-aicheck bad" role="status"><b>${esc(f.readErrName || 'The file')} could not be read.</b> ${esc(f.readErr)} Type the quotation in below${S.queue ? ', or skip this one' : ', or try a clearer copy'}.</div>` : ''}
      ${f.aiCheck && f.fileName && !f.reading ? `<div class="qr-aicheck ${f.aiCheck.theirs == null || nearly(f.aiCheck) ? 'plain' : f.aiCheck.ok ? 'ok' : 'bad'}" role="status">${f.aiCheck.theirs == null ? 'No total is printed in this quotation — check each price against it' : nearly(f.aiCheck) ? `The fees read come to ${rm(f.aiCheck.mine)}, the supplier’s own total is ${rm(f.aiCheck.theirs)} — check each price` : f.aiCheck.ok ? `✓ The fees read add up to the supplier’s own total${f.aiCheck.theirs != null ? ' (' + rm(f.aiCheck.theirs) + ')' : ''}${f.aiCheck.terms ? ` — plus ${rm(f.aiCheck.terms)} of charges written only in their terms` : ''}` : `Check the fees: they do not add up to the supplier’s total${f.aiCheck.theirs != null ? ' (' + rm(f.aiCheck.theirs) + ')' : ''}`}${(f.aiCheck.fixed || []).length ? `<small>Corrected while reading: ${f.aiCheck.fixed.map(esc).join(' · ')}</small>` : ''}</div>` : ''}
      <div id="qrLump">${f.fileName && !f.reading ? lumpHtml(f) : ''}</div>
      ${conflict.length ? `<div class="qr-conflict" role="status"><b>${esc(conflict[0].supplier)} already has ${conflict.map(x => esc(x.recordNo)).join(', ')} for ${esc(f.origin)} → ${esc(f.destination)}</b><span>${conflict.map(x => `${esc(x.recordNo)} · ${esc(stWords(x))}${x.quoteRef ? ' · ' + esc(x.quoteRef) : ''}`).join(' — ')}. Saving asks whether this quotation replaces it (you see every rate that went up or down, and write why).</span></div>` : ''}
      ${twins.length ? `<div class="qr-conflict" role="status"><b>This quotation is already saved in ${twins.map(x => esc(x.recordNo)).join(', ')}</b><span>${twins.map(x => `${esc(x.recordNo)} · ${esc(x.supplier)} · ${esc(x.origin)} → ${esc(x.destination)}${x.quoteRef ? ' · ' + esc(x.quoteRef) : ''}`).join(' — ')}. Save it again only if this is another route of the same quotation.</span></div>` : ''}
      <ol class="qr-steps">
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">1</span><div class="qr-stepbody"><div class="qr-steph">Supplier</div><div class="qr-grid"><label class="qr-f"><span>Supplier name <em>*</em></span><input name="supplier" value="${esc(f.supplier)}" list="qrSuppliers" autocomplete="off" placeholder="The company that quoted" required></label>
        <label class="qr-f"><span>Contact <small>optional</small></span><input name="contact" value="${esc(f.contact || '')}" autocomplete="off" placeholder="Who it was addressed to"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">2</span><div class="qr-stepbody qr-row3"><div class="qr-steph">Route and shipment</div><label class="qr-f"><span>From <em>*</em></span><input name="origin" data-qplace="origin" value="${esc(f.origin)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>To <em>*</em></span><input name="destination" data-qplace="destination" value="${esc(f.destination)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>Project <small>optional</small></span><input name="project" value="${esc(f.project)}" list="qrProjects" autocomplete="off" placeholder="e.g. ST7085, PO26-2175"></label>
        ${f.readRoute ? `<p class="qr-readroute">${routeKey(f.readRoute) === routeKey(f) ? 'Named as this route is kept here. ' : ''}The quotation says <b>${esc(f.readRoute.origin)} → ${esc(f.readRoute.destination)}</b> <button type="button" class="qr-btn sm" data-qa="readroute">Use this route</button></p>` : ''}
        ${(S._used = usedRoutes(f)).length ? `<div class="qr-used" role="group" aria-label="Routes used before"><span>Routes used before</span>${S._used.map((r, i) => `<button type="button" class="qr-chip" data-qused="${i}" title="${esc(r.origin)} → ${esc(r.destination)}">${esc(r.origin)} <i aria-hidden="true">→</i> ${esc(r.destination)}</button>`).join('')}</div>` : ''}
        <label class="qr-f"><span>Mode</span>${sel('mode', MODES, f.mode || '', '—')}</label>
        <label class="qr-f"><span>Direction</span>${sel('direction', ['Export', 'Import', 'Domestic'], f.direction || '', '—')}</label>
        <label class="qr-f"><span>Term</span><input name="term" value="${esc(f.term || '')}" autocomplete="off" placeholder="Door to door, DAP, CIF, FOT…"></label>
        <label class="qr-f"><span>Port of loading</span><input name="pol" value="${esc(f.pol || '')}" autocomplete="off" placeholder="e.g. Port Klang"></label>
        <label class="qr-f"><span>Port of discharge</span><input name="pod" value="${esc(f.pod || '')}" autocomplete="off" placeholder="e.g. Bintulu"></label>
        <label class="qr-f"><span>Consignee / site</span><input name="consignee" value="${esc(f.consignee || '')}" autocomplete="off" placeholder="Who receives it"></label></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">3</span><div class="qr-stepbody"><div class="qr-steph">Quotation and validity</div>
      <div class="qr-grid"><label class="qr-f"><span>Supplier quotation no.</span><input name="quoteRef" value="${esc(f.quoteRef)}" autocomplete="off"></label>
      <label class="qr-f"><span>Quotation date</span><input type="date" name="quoteDate" value="${esc(f.quoteDate)}"></label>
      <label class="qr-f"><span>SST %</span><input name="sstPercent" value="${esc(f.sstPercent)}" inputmode="decimal" placeholder="0"></label>
      <label class="qr-f"><span>Payment</span><input name="payment" value="${esc(f.payment || '')}" autocomplete="off" placeholder="e.g. 30 days"></label>
      <label class="qr-f qr-validity"><span>Valid from – to</span><span class="qr-vrange"><input type="date" name="validFrom" value="${esc(f.validFrom || '')}" aria-label="Valid from"><i aria-hidden="true">to</i><input type="date" name="validUntil" value="${esc(f.validUntil)}" aria-label="Valid until"></span></label>
      ${f.validityCounted ? `<p class="qr-counted qr-wide">Valid until counted: ${esc(f.validityCounted.replace(/(\d{4}-\d{2}-\d{2})/, d => day(d)))}</p>` : ''}
      <label class="qr-f qr-wide"><span>Validity as written <small>optional — "90 days", "end of the month": the end date is counted</small></span><input name="validityNote" value="${esc(f.validityNote || '')}" autocomplete="off" placeholder="e.g. End of the month of the quotation date"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">4</span><div class="qr-stepbody"><div class="qr-steph">Cargo quoted and their total <small>— to check the reading</small></div>
      <div class="qr-grid qr-grid-s"><label class="qr-f"><span>Packages</span><input name="cargo.pkgs" value="${esc(f.cargo.pkgs || '')}" placeholder="e.g. 1 case"></label>
       <label class="qr-f"><span>Weight (kg)</span><input name="cargo.kg" value="${esc(f.cargo.kg ?? '')}" inputmode="decimal"></label>
       <label class="qr-f"><span>Volume (CBM)</span><input name="cargo.cbm" value="${esc(f.cargo.cbm ?? '')}" inputmode="decimal"></label>
       <label class="qr-f"><span>Their total before SST</span><input name="qt.before" value="${esc(f.quotedTotal.before ?? '')}" inputmode="decimal"></label>
       <label class="qr-f"><span>Their SST</span><input name="qt.sst" value="${esc(f.quotedTotal.sst ?? '')}" inputmode="decimal"></label>
       <label class="qr-f"><span>Their total</span><input name="qt.total" value="${esc(f.quotedTotal.total ?? '')}" inputmode="decimal"></label></div></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">5</span><div class="qr-stepbody"><div class="qr-steph">Fees <small>— under the quotation's own headings</small></div>
      <div class="qr-fees">${feesHtml(f)}</div>
      <div class="qr-fee-adds"><button type="button" class="qr-btn ghost sm qr-addline" data-qa="addline">+ Add a fee</button><button type="button" class="qr-btn ghost sm" data-qa="addsec">+ Add a heading</button></div>
      <div id="qrCheck">${checkHtml(f)}</div>
      <label class="qr-f"><span>Not included <small>— what the quotation says it does not cover, e.g. duties and taxes, insurance, storage</small></span><input name="excludes" value="${esc(inclList(f.excludes).join(', '))}" autocomplete="off" placeholder="e.g. Duties and taxes, insurance, storage"></label>
      <label class="qr-f"><span>Notes</span><input name="notes" value="${esc(f.notes)}" placeholder="Conditions, waiting time, inclusions…"></label>
      <label class="qr-f"><span>Terms <small>optional</small></span><textarea name="terms" rows="3" placeholder="The supplier's terms and conditions in short">${esc(f.terms || '')}</textarea></label></div></li></ol>
      <datalist id="qrFees">${fees.map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrSections">${[...new Set([...SECTIONS, ...S.list.flatMap(x => (x.lines || []).map(l => l.section).filter(Boolean))])].map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrSuppliers">${[...new Set(S.list.map(x => x.supplier))].map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrProjects">${projects().map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-qa="cancel">Cancel</button><button type="submit" class="qr-btn primary" ${S.busy || f.reading ? 'disabled' : ''}>${S.busy === 'save' ? 'Saving…' : f.reading ? 'Reading the file…' : left ? 'Save and open the next' : 'Save quote record'}</button></div></form>`;
  }
  function readForm() {
    const f = host.querySelector('[data-qform]'); if (!f || !S.form) return;
    for (const k of ['supplier', 'origin', 'destination', 'project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'sstPercent', 'notes', 'contact', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'payment', 'validityNote', 'terms', 'excludes']) { const i = f.elements[k]; if (i) S.form[k] = i.value; }
    S.form.cargo = S.form.cargo || {}; S.form.quotedTotal = S.form.quotedTotal || {};
    for (const k of ['pkgs', 'kg', 'cbm']) { const i = f.elements['cargo.' + k]; if (i) S.form.cargo[k] = i.value; }
    for (const k of ['before', 'sst', 'total']) { const i = f.elements['qt.' + k]; if (i) S.form.quotedTotal[k] = i.value; }
    for (const k of ['origin', 'destination']) { const g = S.form[k + 'Geo']; if (g && g.name !== S.form[k]) S.form[k + 'Geo'] = null; }   // typed over the picked place
    host.querySelectorAll('[data-ql]').forEach(tr => { const l = S.form.lines[+tr.dataset.ql]; if (!l) return; tr.querySelectorAll('[data-lf]').forEach(i => { l[i.dataset.lf] = i.type === 'checkbox' ? i.checked : i.value; }); });
    host.querySelectorAll('[data-secname]').forEach(i => { const old = i.dataset.secname; if (i.value !== old) for (const l of S.form.lines) if (String(l.section || '').trim() === old) l.section = i.value; });
  }
  const UNIT_OF = { CBM: 'CBM', 'W/M': 'W/M', BL: 'BL', SET: 'SET', TRIP: 'TRIP', CNTR: 'CONT', TON: 'TON', KG: 'KG', DAY: 'DAY', HOUR: 'HOUR', 'LUMP SUM': 'LOT', SHIPMENT: 'SHPT', UNIT: 'UNIT', TRUCK: 'TRIP', DECLARATION: 'SET', PERMIT: 'SET' };
  const NOISE = /\b(tel|fax|phone|e-?mail|www\.|website|jalan|lot\s*\d|taman|selangor|kuala lumpur|sdn\s*bhd|berhad|page\s*\d|attn|dear|regards|quotation\s*no|ref(erence)?\s*no|date|validity|total|sub-?total|grand|amount in words|ringgit|thank|signature|chop|bank|account)\b/i;
  /** 1C85 · a supplier's quotation file → a quote record draft: read by AI (the whole quotation: the route, the cargo, every
   *  fee with its unit, minimum, SST and condition); without AI, the fee lines of the text. Nothing is saved here. */
  async function readQuote(file, progress) {
    const buf = await file.arrayBuffer();
    const hdr = { 'Content-Type': 'application/octet-stream', 'X-Original-Filename': encodeURIComponent(file.name), 'X-BM-CSRF': window.BM_CSRF || '' };
    let extract = null;
    const getText = async () => { if (extract) return extract;
      const r = await fetch('/api/quotation-board/supplier-quote/extract', { method: 'POST', credentials: 'same-origin', headers: hdr, body: buf });
      let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
      if (!r.ok) throw new Error(d.error || 'This file could not be read');
      const out = [String(d.body || '')]; const add = pages => { for (const p of pages || []) for (const l of p.lines || []) out.push((l.cells || []).map(c => c.t).join(' ')); };
      add(d.pages); for (const s of d.sources || []) add(s.pages);
      return (extract = { d, text: out.filter(Boolean).join('\n') }); };
    const post = async url => { const r = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: hdr, body: buf }); const d = await r.json().catch(() => ({}));
      return r.ok && d.record && (d.record.lines || []).length ? d : null; };
    // 1C87: the file's fingerprint here (the same as the server's) — no second upload just for it
    const shaOf = async () => { try { const h = await crypto.subtle.digest('SHA-256', buf); return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join(''); } catch (_) { return ''; } };
    const adds = r => !!(r && r.check && r.check.ok && r.check.theirs != null);
    const draft = (r, by, sha) => ({ ...r, lines: formLines(r.lines), sstPercent: r.sstPercent != null ? String(r.sstPercent) : '', cargo: r.cargo || {}, quotedTotal: r.quotedTotal || {},
      excludes: r.excludes || [], source: { sha, name: file.name, ai: by === 'ai' }, fileName: file.name, readBy: by, text: '' });
    if (progress) progress('AI is reading ' + file.name + ' — the route, the cargo and every fee…');
    let ai = null; try { ai = await post('/api/quote-records/read'); } catch (_) { ai = null; }
    if (ai && adds(ai.record)) return draft(ai.record, 'ai', await shaOf());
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
      sstPercent: L() && L().sst ? String(L().sst(text) || '') : '', source: { sha: d.sha || '', name: file.name, ai: false }, fileName: file.name, readBy: 'text', text: text.slice(0, 40000) };
  }
  /** 1D03 · the fees come near the supplier's own total, not to the cent (a digit misread, or their rounding) */
  const nearly = c => !!(c && c.ok && c.theirs != null && !c.terms && Math.abs(Number(c.diff) || 0) > 0.055);
  /** 1D03 · a scan's prices that are hard to read: marked on their fee until the price is typed or confirmed */
  const markDoubts = (lines, list) => { for (const u of list || []) { const l = lines.find(x => !x.doubt && String(x.type || '').slice(0, 80) === u.text && Number(x.rate) > 0) || lines.find(x => !x.doubt && String(x.type || '').slice(0, 80) === u.text); if (l) { l.doubt = u.other || []; if (u.amount === 'no price' && !l.rate) { l.unreadable = true; if (l.cond === 'tba') l.cond = ''; } } } return lines; };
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
    f.lines = [blankLine('')]; f.aiCheck = null; f.source = null;
  }
  /** what was read goes into the form: only what the form does not have yet */
  function fill(f, got) {
    unfill(f); const one = {}, was = { cargo: { ...(f.cargo || {}) }, quotedTotal: { ...(f.quotedTotal || {}) } };
    const had = { o: String(f.origin || '').trim(), d: String(f.destination || '').trim() }, like = (a, b) => { a = norm(a); b = norm(b); return !a || !b || a.includes(b) || b.includes(a); };
    if (got.lines.length) f.lines = got.lines;
    for (const k of ['supplier', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'validityNote', 'origin', 'destination', 'project', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact', 'payment', 'terms', 'excludes'])
      if (!inclList(f[k]).length && inclList(got[k]).length) { one[k] = { was: f[k], now: got[k] }; f[k] = got[k]; }   // only what the form does not have yet
    // 1D19: a form opened on the route of the list keeps it — and says so when the quotation is for another one
    f.readRoute = !f.replaceOf && had.o && had.d && got.origin && got.destination && !(like(had.o, got.origin) && like(had.d, got.destination)) ? { origin: got.origin, destination: got.destination } : null;
    if (!f.replaceOf && !had.o && !had.d && f.origin && f.destination) { const r = routes().find(x => x.key === routeKey(f));   // the name the route goes by here
      if (r && (norm(r.origin) !== norm(f.origin) || norm(r.destination) !== norm(f.destination))) { f.readRoute = { origin: f.origin, destination: f.destination };
        for (const k of ['origin', 'destination']) { one[k] = { was: '', now: r[k] }; f[k] = r[k]; if (r[k + 'Geo']) f[k + 'Geo'] = r[k + 'Geo']; } } }
    if (!String(f.sstPercent || '').trim() && got.sstPercent) { one.sstPercent = { was: '', now: got.sstPercent }; f.sstPercent = got.sstPercent; }
    f.cargo = { ...(got.cargo || {}), ...Object.fromEntries(Object.entries(f.cargo || {}).filter(([, v]) => String(v ?? '').trim())) };
    f.quotedTotal = { ...(got.quotedTotal || {}), ...Object.fromEntries(Object.entries(f.quotedTotal || {}).filter(([, v]) => String(v ?? '').trim())) };
    f.source = got.source; f.fileName = got.fileName; f.readBy = got.readBy; f.readSupplier = got.supplier || ''; f.readDate = got.quoteDate || ''; f.readRef = got.quoteRef || ''; f.refOther = got.refOther || [];
    f.aiCheck = got.check || null; f.lump = !!got.lump; f.unread = got.unread || []; f.unprinted = got.unprinted || []; f.unsure = got.unsure || []; f.blur = !!got.blur; markDoubts(f.lines, f.unsure); f.validityCounted = got.validityCounted || '';
    const added = part => Object.fromEntries(Object.entries(f[part]).filter(([k]) => !String(was[part][k] ?? '').trim()));
    f._read = { one, cargo: added('cargo'), quotedTotal: added('quotedTotal') };
    f.reading = ''; f.readErr = '';
  }
  function sayReading(f, msg) { f.reading = msg; const b = host.querySelector('[data-qform] .qr-drop b'); if (b) b.textContent = msg; }
  const tooBig = file => { if (file.size <= 25 * 1024 * 1024) return false; toast(esc(file.name) + ' is over 25 MB', 'bad'); return true; };
  async function scan(file) {
    if (!file || tooBig(file)) return;
    readForm(); S.form.reading = 'Reading ' + file.name + '…'; render();
    // 1D00: what is read belongs to this form — closed or another one opened meanwhile, it is dropped (it went into the next form)
    const f = S.form;
    try {
      const got = await readQuote(file, msg => { if (S.form === f) sayReading(f, msg); });
      if (S.form !== f) return;
      readForm(); fill(f, got);
      toast(got.lines.length ? `✓ ${got.lines.length} fee${got.lines.length > 1 ? 's' : ''} read${got.readBy === 'ai' ? ' by AI' : ''} — check them against the quotation` : 'No fees found in it — type them in', got.lines.length ? 'good' : 'bad');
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
  function qRead(it) {
    if (!it.p) { it.st = it.st === 'on' ? 'on' : 'reading'; it.p = readQuote(it.file, m => { if (it.say) it.say(m); }).then(g => { it.got = g; }, e => { it.err = e.message || 'It could not be read.'; }).then(() => { if (it.st === 'reading') it.st = 'ready'; qPaint(); }); }
    return it.p;
  }
  /** the one after this is read meanwhile (one at a time) */
  function qAhead() { const Q = S.queue, nx = Q && Q.items[Q.i + 1]; if (nx && !nx.p) { qRead(nx); qPaint(); } }
  function qPaint() { const b = host && host.querySelector('#qrQueue'); if (b) b.innerHTML = queueHtml(); }
  function queueHtml() {
    const Q = S.queue; if (!Q || Q.items.length < 2) return '';
    const word = it => ({ saved: esc(it.no || 'saved'), skipped: 'skipped', on: 'this one', reading: 'reading…', ready: it.err ? 'could not be read' : 'read', wait: 'waiting' })[it.st];
    return `<section class="qr-queue" aria-label="The quotations chosen"><div class="qr-queue-h"><b>Quotation ${Math.max(0, Q.i) + 1} of ${Q.items.length}</b><span><button type="button" class="qr-btn sm" data-qa="qskip">Skip this one</button><button type="button" class="qr-btn sm" data-qa="cancel">Stop here</button></span></div>
      <ol>${Q.items.map(it => `<li class="q-${it.st}${it.err && it.st === 'ready' ? ' q-err' : ''}"${it.st === 'on' ? ' aria-current="step"' : ''}><span>${esc(it.name)}</span><small>${word(it)}</small></li>`).join('')}</ol></section>`;
  }
  async function qNext() {
    const Q = S.queue; if (!Q) return; Q.i++; const it = Q.items[Q.i]; if (!it) return qEnd();
    it.st = 'on'; S.stale = null; const f = { ...blank(true) }; f.reading = it.got || it.err ? '' : 'Reading ' + it.name + '…'; openForm(f); host.scrollIntoView({ block: 'start' });
    it.say = m => { if (S.form === f) sayReading(f, m); };
    await qRead(it); it.say = null; if (S.form !== f) return;
    readForm(); if (it.got) fill(f, it.got); else { f.reading = ''; f.readErr = it.err; f.readErrName = it.name; }
    if (Q.items.length === 1) S.queue = null;                      // one file: the usual form, the record opens when it is saved
    render(); qAhead();
  }
  /** this one is saved or skipped: the next one opens; after the last, the list with what was saved */
  async function qDone(st, rec) {
    const Q = S.queue, it = Q.items[Q.i]; it.st = st; if (rec) { it.no = rec.recordNo; it.id = rec.id; it.rk = routeKey(rec); }
    S.form = null; S.busy = ''; S.stale = null; S.cur = null; await refresh(true); if (S.queue !== Q) return render();
    if (rec && Q.items[Q.i + 1]) toast(`✓ ${esc(rec.recordNo)} saved — the next one is open`, 'good'); return qNext();
  }
  function qEnd() {
    const Q = S.queue, ok = Q.items.filter(x => x.st === 'saved'), no = Q.items.length - ok.length; S.queue = null; S.form = null; S.cur = null;
    if (ok.length) { S.last = ok[ok.length - 1].id; ok.forEach(x => S.openR.add(x.rk)); S.route = ''; S.q = ''; S.mode = ''; S.filter = ok.every(x => (S.list.find(r => r.id === x.id) || {}).state === 'Valid') ? S.filter && 'Valid' : ''; }
    render(); host.scrollIntoView({ block: 'start' });
    toast(ok.length ? `✓ ${ok.length} quotation${ok.length === 1 ? '' : 's'} saved: ${esc([...new Set(ok.map(x => x.no))].join(', '))}${no ? ` · ${no} not saved` : ''}` : 'No quotation was saved', ok.length ? 'good' : 'bad');
  }

  /* ── 1D19 · a form with something in it is not left without asking (it was dropped at once) ── */
  const sigOf = f => { const p0 = payloadOf(f); delete p0.rev; return JSON.stringify(p0); };
  function openForm(f) { S.form = f; S.stale = null; render(); readForm(); f._was = sigOf(f); }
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
    if (!f || !String(f.supplier || '').trim() || !String(f.origin || '').trim() || !String(f.destination || '').trim()) return [];
    return S.list.filter(x => x.id !== f.id && x.state !== 'Withdrawn' && supKey(x.supplier) === supKey(f.supplier) && routeKey(x) === routeKey(f));
  }

  /** 1D03 · the same quotation saved before, whatever its route is called: the same file, or the same supplier's quotation number */
  function twinsOf(f) {
    const sha = String((f.source || {}).sha || ''), ref = norm(f.quoteRef), sup = supKey(f.supplier);
    return S.list.filter(x => x.id !== f.id && x.state !== 'Withdrawn' && (sha && String((x.source || {}).sha || '') === sha || ref.length >= 3 && sup && norm(x.quoteRef) === ref && supKey(x.supplier) === sup)).slice(0, 5);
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
    const keep = {}; for (const k of ['supplier', 'origin', 'destination', 'originGeo', 'destinationGeo', 'project', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact']) keep[k] = x[k] || (k.endsWith('Geo') ? null : '');
    S.cur = null; openForm({ ...blank(true), ...keep, lines: [blankLine('')], replaceOf: x.id, replaceNo: x.recordNo });
    await scan(file);
  }
  const payloadOf = f => { const r = recOfForm(f); const out = {};
    for (const k of ['supplier', 'origin', 'destination', 'originGeo', 'destinationGeo', 'project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'sstPercent', 'notes', 'currency', 'mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact', 'payment', 'validityNote', 'terms', 'cargo', 'quotedTotal', 'excludes', 'source', 'lines']) if (r[k] !== undefined) out[k] = r[k];
    if (f.id) { out.id = f.id; out.rev = f.rev || 0; } return out; };   // 1C93: the revision this form was opened on
  function repOpen(f, cands) {
    const pre = cands.find(c => c.id === f.replaceOf) || cands[0];
    S.rep = { cands, x: pre, got: payloadOf(f), form: f, reason: '', busy: false };
    repPaint(); setTimeout(() => document.querySelector('#qrRep [data-rep-reason]')?.focus(), 30);
  }
  function repRead() { const m = document.getElementById('qrRep'); const R = S.rep; if (!m || !R) return; const r = m.querySelector('[data-rep-reason]'); if (r) R.reason = r.value; }
  function repHtml() {
    const R = S.rep, x = R.x, g = R.got, cur = x.currency || 'MYR';
    const D = window.BMQuoteDiff; const changes = D ? D.diff(x.lines, g.lines) : []; const sum = D ? D.summary(changes) : null;
    // what both quotations come to for the cargo of the new one (or the old one's when the new says none)
    const calc = C(); const cargo = calc ? (g.cargo && (g.cargo.cbm || g.cargo.kg) ? calc.cargoOf(g) : calc.cargoOf(x)) : null;
    const eo = calc ? calc.estimate(x, cargo) : null, en = calc ? calc.estimate(g, cargo) : null;
    const tdiff = eo && en && eo.total ? Math.round((en.total - eo.total) * 100) / 100 : null;
    // the supplier named in the file read (its letterhead) — not the name kept from the record
    const who = R.form.readSupplier || g.supplier;
    const named = !who || supKey(who) === supKey(x.supplier) || supKey(who).includes(supKey(x.supplier)) || supKey(x.supplier).includes(supKey(who));
    const rows = changes.map(c => `<tr class="qd-${c.dir}"><td>${esc(c.type)}${c.oldType && norm(c.oldType) !== norm(c.type) ? `<small>was “${esc(c.oldType)}”</small>` : ''}${c.section && norm(c.section) !== norm(c.type) ? `<small>${esc(c.section)}</small>` : ''}</td>
      <td class="num">${c.old != null ? rm(c.old, cur) : '—'} <small>/ ${esc(C() ? C().unitWord(c.unit) : c.unit)}</small></td><td class="num">${c.new != null ? rm(c.new, cur) : '—'}</td><td class="num">${D ? D.cell(c, cur) : ''}</td></tr>`).join('');
    const ok = String(R.reason || '').trim().length >= 3;   // a misread letterhead is warned about, not blocked
    const was = (a, b) => (a || '—') === (b || '—') ? `<b>${esc(b || '—')}</b>` : `<s>${esc(a || '—')}</s> <b>${esc(b || '—')}</b>`;
    return `<div class="qr-mbox wide" role="document"><h3 id="qrRepTitle">Overwrite ${esc(x.recordNo)} with the new quotation?</h3>
      <p class="qr-msub">${esc(x.supplier)} already has ${R.cands.length > 1 ? R.cands.length + ' quote records' : esc(x.recordNo)} for <b>${esc(x.origin)} → ${esc(x.destination)}</b>. Replace it — the record keeps its number and the old quotation stays in its history — or keep both.</p>
      ${R.cands.length > 1 ? `<div class="qr-mpick" role="radiogroup" aria-label="Which quote record it replaces">${R.cands.map(c => `<button type="button" role="radio" aria-checked="${c.id === x.id}" class="qr-chip${c.id === x.id ? ' on' : ''}" data-rep-pick="${esc(c.id)}">${esc(c.recordNo)} · ${esc(stWords(c))}${c.quoteRef ? ' · ' + esc(c.quoteRef) : ''}</button>`).join('')}</div>` : ''}
      ${named ? '' : `<p class="qr-mwarn" role="alert">The file reads like <b>${esc(who)}</b>'s quotation, ${esc(x.recordNo)} is <b>${esc(x.supplier)}</b>'s — check the file; if it is another supplier's, go back and save it as a new quote record.</p>`}
      <dl class="qr-mwas"><div><dt>Quotation no.</dt><dd>${was(x.quoteRef, g.quoteRef)}</dd></div><div><dt>Quotation date</dt><dd>${was(x.quoteDate ? day(x.quoteDate) : '', g.quoteDate ? day(g.quoteDate) : '')}</dd></div>
       <div><dt>Valid until</dt><dd>${was(x.validUntil ? day(x.validUntil) : '', g.validUntil ? day(g.validUntil) : '')}</dd></div><div><dt>SST</dt><dd>${was(String(x.sstPercent || 0) + ' %', String(g.sstPercent || 0) + ' %')}</dd></div>
       ${eo && en ? `<div class="qr-mtot"><dt>For ${esc(cargoWords(cargo))}</dt><dd><s>${rm(eo.total, cur)}</s> <b>${rm(en.total, cur)}</b> ${tdiff == null || Math.abs(tdiff) < 0.005 ? '<span class="qd same">= the same</span>' : `<span class="qd ${tdiff > 0 ? 'up' : 'down'}">${tdiff > 0 ? '▲ +' : '▼ −'}${rm(Math.abs(tdiff), cur)}<b>${eo.total ? (tdiff > 0 ? '+' : '') + Math.round(tdiff / eo.total * 1000) / 10 + ' %' : ''}</b></span>`}</dd></div>` : ''}</dl>
      ${sum && D ? D.chips(sum) : ''}
      <div class="qr-mscroll"><table class="qr-table qr-rep-table qr-rep2"><thead><tr><th>Fee</th><th class="num">${esc(x.recordNo)} (now)</th><th class="num">New quotation</th><th class="num">Change</th></tr></thead><tbody>${rows || '<tr><td colspan="4">No fees to compare</td></tr>'}</tbody></table></div>
      <label class="qr-f qr-reason"><span>Why is it replaced? <em>*</em></span><textarea data-rep-reason rows="2" maxlength="300" placeholder="e.g. Requote — the crane option is dropped; new rates from 23 Nov" required>${esc(R.reason)}</textarea></label>
      <p class="qr-mtell">The managers and the COO get an e-mail: which quotation was replaced, ${esc(x.origin)} → ${esc(x.destination)}, ${esc(x.supplier)}, each rate that changed, and why.</p>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-rep="cancel">Back to the form</button>${R.form.replaceOf ? '' : `<button type="button" class="qr-btn" data-rep="keep" ${R.busy ? 'disabled' : ''}>Keep both — save as a new record</button>`}<button type="button" class="qr-btn primary danger" data-rep="go" ${ok && !R.busy ? '' : 'disabled'}>${R.busy === 'go' ? 'Replacing…' : 'Overwrite ' + esc(x.recordNo)}</button></div></div>`;
  }
  const cargoWords = c => { const p = []; if (c && c.cbm) p.push(c.cbm + ' CBM'); if (c && c.kg) p.push(Number(c.kg).toLocaleString('en-MY') + ' kg'); return p.length ? p.join(' · ') : 'one shipment'; };
  function repPaint() {
    let m = document.getElementById('qrRep');
    if (!S.rep) { if (m) { m.remove(); try { S.repBack && S.repBack.focus(); } catch (_) { /* gone */ } } return; }
    if (!m) { m = document.createElement('div'); m.id = 'qrRep'; m.className = 'qr-modal qr-app'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrRepTitle'); document.body.appendChild(m); repBind(m); }
    const a = document.activeElement, keep = a && m.contains(a) && a.dataset.repReason !== undefined ? { s: a.selectionStart, e: a.selectionEnd } : null;
    m.innerHTML = repHtml();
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
        if (why.length < 3) { toast('Write why it is replaced', 'bad'); return; }
        R.busy = 'go'; repPaint();
        try {
          const d = await api(`/api/quote-records/${encodeURIComponent(R.x.id)}/replace`, { body: { reason: why, record: { ...R.got, currency: R.got.currency || R.x.currency || 'MYR', lines: R.got.lines } } });
          S.rep = null; repPaint(); if (S.queue) { await qDone('saved', d.record); return; }
          S.form = null; S.cur = d.record; await refresh();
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
    const E = (x.edits || []).filter(h => h && typeof h === 'object'); if (!E.length) return ''; const cur = x.currency || 'MYR';
    return `<details class="qr-hist qr-edits"><summary>Edited ${E.length} time${E.length === 1 ? '' : 's'} — the figures before each edit are kept</summary><ol>${E.map(h => `<li><div class="qr-hist-top"><b>${day(String(h.editedAt || '').slice(0, 10))}</b> · ${esc(h.editedBy || '')}</div>
      <div class="qr-hist-was">Before: ${esc(h.quoteRef || 'no quotation no.')}${h.validUntil ? ' · valid ' + (h.validFrom ? day(h.validFrom) + ' – ' : 'until ') + day(h.validUntil) : ''}${h.sstPercent ? ' · SST ' + esc(h.sstPercent) + '%' : ''}</div>
      <div class="qr-hist-lines">${(h.lines || []).slice(0, 8).map(l => `${esc(l.type)} <i>${rmRate(l.rate, cur)}</i>`).join(' · ')}${(h.lines || []).length > 8 ? ' …' : ''}</div></li>`).join('')}</ol></details>`;
  }
  function historyHtml(x) {
    const H = (x.history || []).filter(h => h && typeof h === 'object'); if (!H.length) return editsHtml(x);
    const cur = x.currency || 'MYR'; const D = window.BMQuoteDiff;
    const cg = t => [t.cbm ? t.cbm + ' CBM' : '', t.kg ? Number(t.kg).toLocaleString('en-MY') + ' kg' : ''].filter(Boolean).join(' · ') || 'one shipment';
    // 1C85: each replacement with what changed — the whole quotation for the same cargo, and rate by rate
    return `<details class="qr-hist"><summary>Replaced ${H.length} time${H.length === 1 ? '' : 's'} — earlier quotations</summary><ol>${H.map(h => { const t = h.totals || {}; const ch = (h.changes || []).filter(c => c.dir !== 'same');
      return `<li><div class="qr-hist-top"><b>${day(String(h.replacedAt || '').slice(0, 10))}</b> · ${esc(h.replacedBy || '')}<span class="qr-hist-why">“${esc(h.reason || '')}”</span></div>
      <div class="qr-hist-was">Was: ${esc(h.quoteRef || 'no quotation no.')}${h.validUntil ? ' · valid ' + (h.validFrom ? day(h.validFrom) + ' – ' : 'until ') + day(h.validUntil) : ''}${(h.source || {}).name ? ' · ' + esc(h.source.name) : ''}</div>
      ${t.was || t.now ? `<div class="qr-hist-tot">For ${esc(cg(t))}: <s>${rm(t.was, cur)}</s> → <b>${rm(t.now, cur)}</b></div>` : ''}
      ${h.changeSummary ? `<div class="qr-hist-sum">${esc(h.changeSummary)}</div>` : ''}
      ${ch.length && D ? `<ul class="qr-hist-ch">${ch.slice(0, 12).map(c => `<li><span>${esc(c.type)}</span>${D.cell({ ...c, diff: c.diff }, cur)}${c.old != null || c.new != null ? `<small>${c.old != null ? rm(c.old, cur) : '—'} → ${c.new != null ? rm(c.new, cur) : '—'}</small>` : ''}</li>`).join('')}${ch.length > 12 ? `<li><small>… and ${ch.length - 12} more</small></li>` : ''}</ul>`
        : `<div class="qr-hist-lines">${(h.lines || []).slice(0, 8).map(l => `${esc(l.type)} <i>${rmRate(l.rate, cur)}</i>`).join(' · ')}${(h.lines || []).length > 8 ? ' …' : ''}</div>`}</li>`; }).join('')}</ol></details>${editsHtml(x)}`;
  }
  async function save(asNew) {
    readForm(); const f = S.form; if (!f || f.reading || S.busy) return;
    if (!f.supplier.trim()) { toast('Write the supplier name', 'bad'); return; }
    if (!f.origin.trim() || !f.destination.trim()) { toast('Write From and To — pick them from the suggestions so jobs on this route find the record', 'bad'); return; }
    const rec = recOfForm(f);
    if (!rec.lines.length) { toast('Add the fees — scan the quotation or type them', 'bad'); return; }
    if (rec.lines.some(l => String(l.type || '').trim() && (l.rate == null || l.rate === 0) && !l.cond)) { toast('A fee has no rate — type it, or set “Charged” to included, if incurred, at cost or to be advised', 'bad'); return; }
    // 1C85: the same supplier already has a quotation on this route → replace it (with a reason) or keep both
    if (!f.id && asNew !== true) { const c = conflictsOf(f); if (c.length) { repOpen(f, c); return; } }
    S.busy = 'save'; render();
    try {
      const d = await api('/api/quote-records', { body: payloadOf(f) });
      if (S.queue && S.form === f) { await qDone('saved', d.record); return; }   // 1D19: the next quotation chosen
      const back = f.fromTrip || null;
      S.form = null; S.busy = ''; S.stale = null; S.back = back; await refresh(); S.cur = S.list.find(x => x.id === d.record.id) || d.record; render();
      toast(`✓ ${esc(d.record.recordNo)} saved — jobs on this route can use it`, 'good');
    } catch (e) {
      S.busy = '';
      if (e.status === 409 && e.data && e.data.conflict && S.form) { S.stale = { ...e.data.conflict }; render(); host.querySelector('.qr-changed')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); toast('Not saved — someone else changed this quote record meanwhile', 'bad'); return; }
      if (e.status === 404 && S.form && S.form.id) { S.stale = { gone: true }; render(); host.querySelector('.qr-changed')?.scrollIntoView({ block: 'center', behavior: 'smooth' }); toast('Not saved — this quote record was deleted meanwhile', 'bad'); return; }
      render(); toast(esc(e.message), 'bad');
    }
  }
  async function act(a, sec_) {
    const x = S.cur;
    if (a === 'new') { S.cur = null; S.queue = null; openForm(blank()); host.scrollIntoView({ block: 'start' }); host.querySelector('[name="supplier"]')?.focus({ preventScroll: true }); return; }
    if (a === 'stalemine' && S.form && S.stale && !S.stale.gone) { readForm(); S.form.rev = S.stale.rev; S.stale = null; return save(true); }   // 1C93
    if (a === 'staletheirs' && S.form) { const id = S.form.id; S.form = null; S.stale = null; await refresh(); S.cur = S.list.find(x => x.id === id) || null; render(); toast('Their version is shown — your changes were dropped', 'good'); return; }
    if (a === 'gonenew' && S.form) { readForm(); S.form.id = ''; S.form.rev = 0; S.form.recordNo = ''; S.stale = null; const keep = S.form; await refresh(); S.form = keep; return save(); }   // the list first: the deleted one is no longer offered to be replaced
    if (a === 'cancel') { const back = S.form && S.form.fromTrip, id = S.form && (S.form.id || S.form.replaceOf);   // 1D19: asked first when something would be lost; a record that was being changed is shown again
      leaveThen(() => { S.cur = id ? S.list.find(r => r.id === id) || null : null; render(); if (back && window.BMRequestView && BMRequestView.openRequest) BMRequestView.openRequest(back.id); }); return; }
    if (a === 'qskip' && S.queue) return qDone('skipped');
    if (a === 'readroute' && S.form && S.form.readRoute) { readForm(); Object.assign(S.form, { origin: S.form.readRoute.origin, destination: S.form.readRoute.destination, originGeo: null, destinationGeo: null, readRoute: null }); render(); return; }
    if (a === 'export') return exportList();
    if (a === 'askclose') { S.ask = null; render(); return; }
    if (a === 'back') { const back = S.back; S.back = null; render(); if (back && window.BMRequestView) BMRequestView.openRequest(back.id); return; }
    if (a === 'addline') { readForm(); const L0 = S.form.lines; const sec = sec_ != null ? sec_ : (L0.length ? L0[L0.length - 1].section || '' : '');
      let at = -1; L0.forEach((l, i) => { if (String(l.section || '').trim() === String(sec).trim()) at = i; });
      const pre = at >= 0 ? L0[at] : null; const nl = { ...blankLine(sec), uom: pre ? pre.uom : 'W/M', sst: pre ? !!pre.sst : false };
      if (at >= 0) L0.splice(at + 1, 0, nl); else L0.push(nl); render();
      host.querySelector(`[data-ql="${at >= 0 ? at + 1 : L0.length - 1}"] [data-lf="type"]`)?.focus(); return; }
    if (a === 'addsec') { readForm(); S.form.lines.push(blankLine('New heading')); render(); const i = host.querySelectorAll('[data-secname]'); const last = i[i.length - 1]; if (last) { last.focus(); last.select(); } return; }
    if (a === 'cxlistall') { S.cxListAll = true; render(); return; }
    if (a === 'allroutes') { S.route = ''; S.cxGroup = ''; render(); return; }   // 1C87: the search finds nothing on the route picked
    if (a === 'gfold') { S.gHide = !S.gHide; try { localStorage.setItem('bm.qr.gantt', S.gHide ? 'off' : 'on'); } catch (_) { /* private mode */ } render(); return; }
    if (a === 'gall') { S.gAll = !S.gAll; render(); return; }
    if (a === 'tolist') { S.cur = null; S.delAsk = null; S.calc = null; render(); const r = S.last && host.querySelector(`tr[data-qopen="${CSS.escape(S.last)}"]`); if (r) { r.scrollIntoView({ block: 'center' }); r.classList.add('was'); } else host.scrollIntoView({ block: 'start' }); return; }
    if (a === 'openall') { const keys = byRoute(shown()).map(g => g.key); const set = S._auto ? S.fold : S.openR; const allOpen = S._auto ? keys.every(k => !set.has(k)) : keys.every(k => set.has(k));
      keys.forEach(k => (S._auto ? !allOpen : allOpen) ? set.delete(k) : set.add(k)); render(); return; }
    if (a === 'foldall' || a === 'gfoldall') { const set = a === 'foldall' ? S.fold : S.gFold; const keys = byRoute(shown()).map(g => g.key); const all = keys.every(k => set.has(k)); keys.forEach(k => all ? set.delete(k) : set.add(k)); render(); return; }
    if (a === 'calcreset') { S.calc = null; render(); return; }
    if (a === 'delask' && S.cur && canDelete()) { S.delAsk = S.cur.id; render(); host.querySelector('[data-qa="delno"]')?.focus(); host.querySelector('.qr-delask')?.scrollIntoView({ block: 'nearest' }); return; }
    if (a === 'delno') { S.delAsk = null; render(); return; }
    if (a === 'delyes' && S.cur && S.delAsk === S.cur.id) {
      const x0 = S.cur; S.busy = 'del'; render();
      try { await api(`/api/quote-records/${encodeURIComponent(x0.id)}/delete`, { body: {} }); S.busy = ''; S.delAsk = null; S.cur = null; await refresh(); toast(`${esc(x0.recordNo)} deleted`, 'good'); }
      catch (e) { S.busy = ''; render(); toast(esc(e.message), 'bad'); }
      return; }
    if (a === 'showall') { S.filter = ''; S.route = ''; S.q = ''; S.mode = ''; S.fTouched = true; render(); return; }
    if (a === 'reload') { S.error = ''; S.loaded = false; render(); refresh(); return; }
    if (!x) return;
    if (a === 'edit') {
      // 1C93: the form starts from the record as it is stored now — the list may be from a while ago
      S.stale = null; const was = x.rev || 0; await refresh();
      const y = S.list.find(r => r.id === x.id);
      if (!y) { S.cur = null; render(); toast('This quote record was deleted by someone else', 'bad'); return; }
      S.cur = y; S.form = { ...blank(), ...y, cargo: { ...(y.cargo || {}) }, quotedTotal: { ...(y.quotedTotal || {}) }, lines: formLines(y.lines), fileName: (y.source || {}).name || '', sstPercent: String(y.sstPercent || '') }; openForm(S.form);
      if ((y.rev || 0) !== was) { const w = whenTxt(y.revAt); toast(`Shows the latest version — ${esc(y.revBy || 'someone else')} changed it${w ? ' at ' + esc(w) : ''}`, 'good'); }
      return;
    }
    try {
      if (a === 'review') { if (S.reviewing) return; S.reviewing = true; host.querySelectorAll('[data-bm-review]').forEach(b => { b.disabled = true; b.textContent = 'Saving…'; }); let d; try { d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/review`, { body: { note: '' } }); } finally { S.reviewing = false; } toast('✓ Marked as reviewed — everyone can see it', 'good'); S.cur = d.record; }
      if (a === 'withdraw' || a === 'restore') { if (a === 'withdraw' && !confirm(`Withdraw ${x.recordNo}? New jobs stop offering it; it is kept and can be restored.`)) return; const d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/${a}`, { body: {} }); S.cur = d.record; toast(a === 'withdraw' ? 'Withdrawn' : 'Restored'); }
      await refresh();
    } catch (e) { toast(esc(e.message), 'bad'); if (a === 'review') render(); }
  }
  function bind() {
    host.addEventListener('click', e => {
      const t = e.target.closest('[data-qa],[data-qopen],[data-qf],[data-qrm],[data-qfold],[data-qmore],[data-qgfold],[data-qgrange],[data-qcxgrp],[data-qcxsup],[data-qcxsupall],[data-qcxpage],[data-qask],[data-qjob],[data-qasksend],[data-qmorefee]'); if (!t || !host.contains(t) || t.disabled) return;
      const d = t.dataset;
      if (d.qcxgrp !== undefined) { S.cxGroup = d.qcxgrp; S.cxListAll = false; render(); return; }   // 1C87: a like-for-like comparison on the route
      if (d.qcxpage !== undefined) { if (S.cxPage) S.cxPage.n += +d.qcxpage; render(); return; }   // 1D19
      if (d.qcxsup !== undefined || d.qcxsupall !== undefined) {   // 1C87: leave a supplier out of the comparison (or put it back)
        const X = cxContext(S._board || shown()); if (!X) return; if (d.qcxsupall !== undefined) X.hide.clear(); else if (X.hide.has(d.qcxsup)) X.hide.delete(d.qcxsup); else X.hide.add(d.qcxsup);
        setHide(X.key, X.hide); render(); return; }
      // 1D19: the message to the supplier, a job on the route, the rest of a fee
      if (d.qask !== undefined) { const x = S.list.find(r => r.id === d.qask); if (!x) return; const same = S.cur && S.cur.id === x.id; S.ask = same && S.ask === x.id ? null : x.id; S.cur = x; S.last = x.id; S.openR.add(routeKey(x)); render(); if (!same) host.scrollIntoView({ block: 'start' }); if (S.ask) host.querySelector('[data-qasktx]')?.focus({ preventScroll: true }); return; }
      if (d.qasksend !== undefined) { const b = host.querySelector('[data-qasktx]'); if (!b || !S.cur) return;
        window.BMQuoteData.send(d.qasksend, b.value, { subject: 'Updated rates: ' + S.cur.origin + ' to ' + S.cur.destination + (S.cur.quoteRef ? ' (' + S.cur.quoteRef + ')' : '') }).then(ok => { if (d.qasksend === 'copy') toast(ok ? '✓ Copied' : 'It could not be copied — select the words and press Ctrl C', ok ? 'good' : 'bad'); }); return; }
      if (d.qjob !== undefined) { const x = S.list.find(r => r.id === d.qjob); if (x && !window.BMQuoteData.startJob(x)) toast('The Jobs page is not open to your account', 'bad'); return; }
      if (d.qmorefee !== undefined) { readForm(); const row = t.closest('[data-ql]'), b = row.querySelector('.qr-fee-b'), sm = row.querySelector('.qr-fee-sum'), l = S.form.lines[+d.qmorefee], on = b.hidden;
        l.open = on; b.hidden = !on; t.textContent = on ? 'Less' : 'More'; t.setAttribute('aria-expanded', String(on)); if (sm) { sm.textContent = moreWords(l); sm.hidden = on || !sm.textContent; } if (on) b.querySelector('input,select')?.focus(); return; }
      // 1C85: a route folded / opened in the list or on the timeline, more of a route, the timeline's window
      const flip = (set, k) => { if (set.has(k)) set.delete(k); else set.add(k); render(); };
      if (d.qfold !== undefined) return flip(S._auto ? S.fold : S.openR, d.qfold);
      if (d.qmore !== undefined) return flip(S.more, d.qmore);
      if (d.qgfold !== undefined) return flip(S.gFold, d.qgfold);
      if (d.qgrange !== undefined) { S.gRange = d.qgrange; try { localStorage.setItem('bm.qr.grange', S.gRange); } catch (_) { /* private mode */ } render(); return; }
      if (d.qopen) { S.cur = S.list.find(x => x.id === d.qopen) || null; S.form = null; S.delAsk = null; if (S.cur) { S.openR.add(routeKey(S.cur)); S.last = S.cur.id; } if (S.calc && (!S.cur || S.calc.id !== S.cur.id)) S.calc = null; render(); host.scrollIntoView({ block: 'start' }); return; }
      if (d.qf !== undefined) { S.filter = d.qf; S.fTouched = true; render(); return; }
      if (d.qrm !== undefined) { readForm(); S.form.lines.splice(+d.qrm, 1); render(); return; }
      if (d.qa === 'supplierform') { try { if (window.BMRequestView) BMRequestView.hide(); } catch (_) { } if (window.chooseView) chooseView('supplier'); return; }
      act(d.qa, d.sec);
    });
    // 1C87 · the price history: point at a dot for its price
    host.addEventListener('mouseover', e => { const d = e.target.closest && e.target.closest('[data-qph]'); const plot = d && d.closest('.qr-ph-plot'); if (!plot) return;
      const tip = plot.querySelector('.qr-ph-tip'); const [a, b, c] = d.getAttribute('data-qph').split('|');
      tip.innerHTML = `<span>${esc(a)}</span><b>${esc(b)}</b><small>${esc(c || '')}</small>`; tip.hidden = false;
      const r = plot.getBoundingClientRect(), q = d.getBoundingClientRect(), x = q.left + q.width / 2 - r.left, y = q.top - r.top;
      tip.style.left = Math.max(4, Math.min(r.width - tip.offsetWidth - 4, x - tip.offsetWidth / 2)) + 'px'; tip.style.top = (y - tip.offsetHeight - 6 < 0 ? y + q.height + 6 : y - tip.offsetHeight - 6) + 'px'; });
    host.addEventListener('mouseout', e => { const d = e.target.closest && e.target.closest('[data-qph]'); if (!d) return; const pl = d.closest('.qr-ph-plot'); const tip = pl && pl.querySelector('.qr-ph-tip'); if (tip) tip.hidden = true; });
    host.addEventListener('change', e => {
      if (e.target.matches('[data-qfile]')) { scan(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qscan]')) { const f = [...e.target.files]; e.target.value = ''; take(f); }   // 1D19
      else if (e.target.matches('[data-qreplace]')) { S.repBack = e.target.closest('label'); scanReplace(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qroute]')) { S.route = e.target.value; S.cxGroup = ''; S.cxListAll = false; S.fold.clear(); render(); }   // 1C87: the comparison and the list follow
      else if (e.target.matches('[data-qmode]')) { S.mode = e.target.value; render(); }
      else if (e.target.matches('[data-qsort]')) { S.sort = e.target.value; try { localStorage.setItem('bm.qr.sort', S.sort); } catch (_) { /* private mode */ } render(); }
    });
    host.addEventListener('input', e => {   // 1C85: the live check of the fees against their total
      if (!S.form || !e.target.closest('[data-qform]') || e.target.matches('[data-qq]')) return;
      clearTimeout(S._ck); S._ck = setTimeout(() => { readForm(); const c = host.querySelector('#qrCheck'); if (c) c.innerHTML = checkHtml(S.form); }, 250); });
    // 1D03: a price that was hard to read — typed again, or clicked when it was checked: the mark goes
    const checked = row => { const l = row && S.form && S.form.lines[+row.dataset.ql]; if (!l || !l.doubt) return; readForm(); l.doubt = null;
      row.querySelector('.qr-doubt')?.remove(); row.querySelector('.qr-doubted')?.classList.remove('qr-doubted'); const box = host.querySelector('#qrLump'); if (box) box.innerHTML = lumpHtml(S.form); };
    host.addEventListener('change', e => { if (S.form && e.target.matches('[data-lf="rate"]')) checked(e.target.closest('[data-ql]')); });
    host.addEventListener('click', e => { const b = e.target.closest('[data-qdoubt]'); if (b) checked(b.closest('[data-ql]')); });
    host.addEventListener('change', e => {   // a fee's unit, currency or condition changes what the row shows
      if (S.form && e.target.matches('[data-lf="currency"],[data-lf="cond"],[data-lf="alt"],[data-lf="uom"]')) { readForm(); const y = window.scrollY; render(); window.scrollTo(0, y); return; }
      // 1C87: a fee renamed — its "Auto" kind follows the new name, in place (the cursor stays where it goes next)
      if (S.form && e.target.matches('[data-lf="type"]') && C()) { const row = e.target.closest('[data-ql]'); const o = row && row.querySelector('[data-lf="kind"] option[value=""]');
        if (o) { readForm(); const l = S.form.lines[+row.dataset.ql]; const b = l && C().BUCKETS.find(x => x[0] === C().bucketOf({ ...l, kind: '' })); if (b) o.textContent = 'Auto · ' + b[1]; } } });
    host.addEventListener('input', e => {   // 1C85: the record's fees for another cargo (CBM, kg, trips)
      if (!e.target.matches('[data-qcalc]') || !S.cur) return; const x = S.cur; const box = e.target.closest('.qr-calc');
      const v = k => { const i = box.querySelector(`[data-qcalc="${k}"]`); const n = parseFloat(String(i ? i.value : '').replace(/,/g, '')); return isFinite(n) && n > 0 ? n : null; };
      const own = C() ? C().cargoOf(x) : {}; const cargo = { cbm: v('cbm'), kg: v('kg'), trips: v('trips') || 1, conts: 1 };
      S.calc = { id: x.id, cargo, own: cargo.cbm === own.cbm && cargo.kg === own.kg && cargo.trips === 1 };
      clearTimeout(S._ct); S._ct = setTimeout(() => { const f = host.querySelector('#qrFees'), c = host.querySelector('#qrCmp'), h = host.querySelector('#qrHero'); if (f) f.innerHTML = feesTable(x, cargo); if (c) c.innerHTML = compareHtml(x); if (h) h.innerHTML = heroHtml(x, cargo); }, 200); });
    host.addEventListener('input', e => { if (!e.target.matches('[data-qq]')) return; S.q = e.target.value; S.fold.clear(); clearTimeout(S._qt);   // 1D19: the list follows a moment after the last letter
      S._qt = setTimeout(() => { const a = document.activeElement, on = a && a.matches && a.matches('[data-qq]') && host.contains(a), pos = on ? a.selectionStart : 0; if (S.form || S.cur) return; render(); const i = on && host.querySelector('[data-qq]'); if (i) { i.focus(); i.setSelectionRange(pos, pos); } }, 140); });
    host.addEventListener('keydown', e => { const r = e.target.closest && e.target.closest('tr[data-qopen]'); if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); r.click(); } });
    host.addEventListener('input', e => { if (e.target.matches('[data-qasktx]') && S.cur) S.askTx = { id: S.cur.id, text: e.target.value }; });
    // 1D19: a quotation dropped anywhere on the page is scanned (the box said "drop the file here", and nothing took it)
    const files = e => [...((e.dataTransfer && e.dataTransfer.types) || [])].includes('Files');
    host.addEventListener('dragover', e => { if (!files(e)) return; e.preventDefault(); if (canEdit()) host.classList.add('qr-dropping'); });
    host.addEventListener('dragleave', e => { if (!host.contains(e.relatedTarget)) host.classList.remove('qr-dropping'); });
    host.addEventListener('drop', e => { host.classList.remove('qr-dropping'); if (!files(e)) return; e.preventDefault(); take(e.dataTransfer.files); });
    window.addEventListener('beforeunload', e => { if (S.form && unsaved()) { e.preventDefault(); e.returnValue = ''; } });
    host.addEventListener('submit', e => { if (e.target.matches('[data-qform]')) { e.preventDefault(); save(); } });
    host.addEventListener('click', e => {   // 1C53: a route used before → From and To with their map points
      const b = e.target.closest('[data-qused]'); if (!b || !S.form) return;
      const r = (S._used || [])[+b.dataset.qused]; if (!r) return;
      readForm(); Object.assign(S.form, { origin: r.origin, destination: r.destination, originGeo: r.originGeo || null, destinationGeo: r.destinationGeo || null }); render();
    });
  }
  function mount(el) { host = el; el.classList.add('qr-app'); bind(); render(); refresh(); }
  // 1C53: a new record on a request's route (Request → step 3 → "Add a quote record for this route")
  function newFor(pre) {
    if (!host) return;
    const go = () => { S.cur = null; openForm({ ...blank(), ...(pre || {}) }); host.querySelector('[name="supplier"]')?.focus(); };
    if (S.form) leaveThen(go); else go();
  }
  /** 1C83 · open one record (from a job's lorry rate taken from it): its detail, the list on every state */
  function open(id) {
    if (!host) return false;
    if (S.form && unsaved()) { leaveThen(() => open(id)); return true; }   // 1D19
    const go = () => { const x = S.list.find(r => r.id === id); if (!x) return false; S.filter = ''; S.route = ''; S.q = ''; S.form = null; S.cur = x; S.last = x.id; S.openR.add(routeKey(x)); render(); host.scrollIntoView({ block: 'start' }); return true; };
    if (go()) return true;
    refresh().then(() => { if (!go()) toast('That quote record is not there any more', 'bad'); });
    return true;
  }
  window.BMQuoteRecords = { mount, refresh, newFor, open, _test: { S, placeKey, routeKey, routes, byRoute, stKey, stWords, isFuture, isLive, isSoon, askable, routeLow, blankLine, fill, unfill, moreWords, compareSheet, listSheets, cxData, cxContext, compareBoardHtml, okFile } };
})();
