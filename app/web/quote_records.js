/* BoilerMech 1C52 — Request › Quote records.
   A quote record = the supplier name + From and To (picked from the place suggestions, as in a request — 1C53: no
   master list of routes) + the supplier's quotation scanned: its rates (one line per vehicle — 20T 40ft, 40HC container, 50T crane … — rate and unit) are read, checked
   and saved. A request for the same route then compares every supplier with a valid quote record:
   trips × number of each vehicle × rate (see trip_requests.js, step 3). Anyone with the Review right can review a
   record. Server: backend/quote_records.py (/api/quote-records). Styles: quote_records.css (scoped to .qr-app). */
(function () {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const rm = (v, cur) => v == null || !isFinite(v) ? '—' : (cur && cur !== 'MYR' ? cur + ' ' : 'RM ') + Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : '—'; };
  const L = () => window.BMLorry;
  const me = () => window.BM_CURRENT_USER || {};
  const canEdit = () => { const u = me(); return u.role === 'admin' || ['edit'].includes((u.permissions || {}).quotation); };
  const S = { list: [], filter: 'Valid', route: '', q: '', cur: null, form: null, busy: '', loaded: false };
  let host = null;

  async function api(url, opt = {}) {
    const o = { credentials: 'same-origin', cache: 'no-store', method: opt.method || 'GET', headers: {} };
    if (opt.body !== undefined) { o.method = opt.method || 'POST'; o.headers = { 'Content-Type': 'application/json', 'X-BM-CSRF': window.BM_CSRF || '' }; o.body = JSON.stringify(opt.body); }
    const r = await fetch(url, o); let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
    if (!r.ok) throw new Error(d.error || 'The server could not do that (' + r.status + ')');
    return d;
  }
  function toast(msg, tone) {
    const t = document.createElement('div'); t.className = 'qr-toast ' + (tone || ''); t.setAttribute('role', 'status'); t.innerHTML = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), 4000);
  }
  // the routes and projects already in the records (for the route filter and the suggestions while typing)
  const norm = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const routeKey = x => norm(x.origin) + '>' + norm(x.destination);
  function routes() {
    const m = new Map();
    for (const x of S.list) { const k = routeKey(x); const o = m.get(k); if (o) o.n++; else m.set(k, { key: k, label: `${x.origin} → ${x.destination}`, origin: x.origin, destination: x.destination, originGeo: x.originGeo || null, destinationGeo: x.destinationGeo || null, n: 1 }); }
    return [...m.values()].sort((a, b) => b.n - a.n || a.label.localeCompare(b.label));
  }
  const projects = () => [...new Set(S.list.map(x => String(x.project || '').trim().toUpperCase()).filter(Boolean))].sort();
  // 1C53: routes used before (quote records first, then the requests) — one click fills From and To
  function usedRoutes(f) {
    const cur = norm(f.origin) + '>' + norm(f.destination), seen = new Set([cur]), out = [];
    const trips = window.BMTripRequests && window.BMTripRequests.routes ? window.BMTripRequests.routes(12) : [];
    for (const r of [...routes(), ...trips]) { const k = norm(r.origin) + '>' + norm(r.destination); if (!r.origin || !r.destination || seen.has(k)) continue; seen.add(k); out.push(r); if (out.length >= 6) break; }
    return out;
  }
  const placesUsed = () => { const m = new Map(); for (const x of S.list) for (const g of [x.originGeo, x.destinationGeo]) if (g && g.name && !m.has(g.name)) m.set(g.name, { ...g, area: g.area || '' }); return [...m.values()].slice(0, 8); };
  const blank = () => { const r = routes().find(x => x.key === S.route);   // a new record starts on the route the list is filtered to
    return { id: '', supplier: '', origin: r ? r.origin : '', destination: r ? r.destination : '', originGeo: r ? r.originGeo : null, destinationGeo: r ? r.destinationGeo : null, project: '', quoteRef: '', quoteDate: '', validFrom: '', validUntil: '', currency: 'MYR', sstPercent: '', notes: '', lines: [{ type: '', rate: '', uom: 'TRIP' }], source: null, reading: '', fileName: '' }; };

  async function refresh() {
    try {
      const a = await api('/api/quote-records');
      S.list = a.records || []; S.loaded = true;
      if (S.cur) S.cur = S.list.find(x => x.id === S.cur.id) || null;
    } catch (e) { S.error = e.message; S.loaded = true; }
    render();
  }
  // 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last 3 months" …
  const recOf = x => ({ origin: x.origin || '', destination: x.destination || '', date: x.quoteDate || x.validFrom || String(x.createdAt || '').slice(0, 10),
    text: [x.recordNo, x.supplier, x.origin, x.destination, x.project, x.quoteRef, ...(x.lines || []).map(l => l.type)] });
  let SSQ = { P: null, back: 0 };
  function shown() {
    const q = S.q.trim().toLowerCase();
    let list = S.list.filter(x => (!S.filter || x.state === S.filter) && (!S.route || routeKey(x) === S.route));
    SSQ = { P: null, back: 0 };
    if (q && window.BMSmartSearch) { const r = window.BMSmartSearch.filter(list, S.q, recOf, { own: 'quote' }); list = r.rows; SSQ = { P: r.P, back: r.back }; }
    else if (q) list = list.filter(x => JSON.stringify([x.recordNo, x.supplier, x.origin, x.destination, x.project, x.quoteRef, (x.lines || []).map(l => l.type)]).toLowerCase().includes(q));
    return list.sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)));
  }
  function render() {
    if (!host) return;
    const counts = st => S.list.filter(x => x.state === st && (!S.route || routeKey(x) === S.route)).length;
    // 1C54: the supplier form (rates suppliers send in themselves) and older supplier uploads — one place for supplier rates
    const supplierFormLink = () => { try { const t = document.querySelector('.viewtab[data-view="supplier"]'); return t && !t.hidden && !t.classList.contains('bm-no-access') ? '<button type="button" class="qr-btn ghost" data-qa="supplierform" title="Supplier Quotes: submissions from the supplier form and older uploads">Supplier form submissions ↗</button>' : ''; } catch (_) { return ''; } };
    const list = shown();
    host.innerHTML = `<div class="qr-head"><div><span class="qr-eyebrow">Supplier rates per route</span><h2>Quote records</h2>
      <p>Write the supplier, pick the From → To route and scan the supplier's quotation — its rates are kept here. A request for the same route compares every supplier with a valid record (trips × vehicles × rate).</p></div>
      <div class="qr-head-actions">${supplierFormLink()}<button type="button" class="qr-btn primary" data-qa="new" ${canEdit() ? '' : 'disabled'}>+ New quote record</button></div></div>
      <div class="qr-tools"><div class="qr-seg" role="group" aria-label="Show">${[['Valid', 'Valid'], ['Expired', 'Expired'], ['Withdrawn', 'Withdrawn'], ['', 'All']].map(([v, t]) => `<button type="button" data-qf="${v}" aria-pressed="${S.filter === v}">${t}${v ? ` <b>${counts(v)}</b>` : ''}</button>`).join('')}</div>
      <select data-qroute aria-label="Route"><option value="">All routes</option>${routes().map(r => `<option value="${esc(r.key)}" ${S.route === r.key ? 'selected' : ''}>${esc(r.label)}</option>`).join('')}</select>
      <input type="search" data-qq value="${esc(S.q)}" placeholder="Supplier, QR no., vehicle, or “subang to sibu”…" aria-label="Search quote records"></div>
      ${window.BMSmartSearch && SSQ.P ? window.BMSmartSearch.chips(SSQ.P, SSQ.back) : ''}
      <div class="qr-body"><div class="qr-list">${list.length ? list.map(card).join('') : `<p class="qr-empty">${S.loaded ? (S.list.length ? 'Nothing matches.' : 'No quote records yet. Press “New quote record”, pick the route and scan a supplier’s quotation.') : 'Loading…'}</p>`}</div>
      <div class="qr-detail">${S.form ? formHtml() : S.cur ? detailHtml(S.cur) : '<div class="qr-blank"><b>Pick a quote record</b><span>…or start a new one: the supplier, From and To, then scan the supplier’s quotation.</span></div>'}</div></div>`;
    if (S.form) attachPlaces();
  }
  // From / To: the same place suggestions as a request (towns, ports, industrial parks …) — a request on the same
  // route then finds this record (same names, or map points within a few km)
  function attachPlaces() {
    const P = window.BMPlaces; if (!P) return;
    host.querySelectorAll('[data-qplace]').forEach(input => { const k = input.dataset.qplace, g = k + 'Geo';
      P.attach(input, { place: S.form[g] && S.form[g].name === input.value ? S.form[g] : null, extra: placesUsed,
        onPick: pl => { S.form[k] = pl.name; S.form[g] = pl; }, onClear: () => { S.form[g] = null; } }); });
  }
  function card(x) {
    const ls = x.lines || [];
    return `<button type="button" class="qr-card st-${esc(String(x.state).toLowerCase())} ${S.cur && S.cur.id === x.id ? 'on' : ''}" data-qopen="${esc(x.id)}">
      <div class="qr-card-top"><span class="qr-no">${esc(x.recordNo)}</span>${window.BMReview ? BMReview.badge(x) : ''}<span class="qr-state">${esc(x.state)}</span>${(x.history || []).length ? `<span class="qr-repl" title="Replaced by a newer quotation ${x.history.length} time${x.history.length === 1 ? '' : 's'}">replaced${x.history.length > 1 ? ' ×' + x.history.length : ''}</span>` : ''}</div>
      <b class="qr-sup">${esc(x.supplier)}</b><span class="qr-route">${esc(x.origin)} → ${esc(x.destination)}</span>
      <span class="qr-lines">${ls.slice(0, 3).map(l => `${esc(l.type)} <i>${rm(l.rate, x.currency)}</i>`).join(' · ')}${ls.length > 3 ? ` · +${ls.length - 3}` : ''}</span>
      <span class="qr-foot">${x.validUntil ? (x.validFrom ? 'Valid ' + day(x.validFrom) + ' – ' + day(x.validUntil) : 'Valid until ' + day(x.validUntil)) : 'No validity date'}${x.quoteRef ? ' · ' + esc(x.quoteRef) : ''}</span></button>`;
  }
  function detailHtml(x) {
    const rows = (x.lines || []).map(l => `<tr><td>${esc(l.type)}</td><td class="num">${rm(l.rate, x.currency)}</td><td>${esc(l.uom || 'TRIP')}</td><td>${esc(l.note || '')}</td></tr>`).join('');
    const rev = window.BMReview ? BMReview.block(x, { id: x.id, allowed: x.state !== 'Withdrawn', empty: 'Not reviewed yet. Accounts with the Review right can mark it as reviewed.' }).replace('data-bm-review=', 'data-qa="review" data-bm-review=') : '';
    const back = S.back && window.BMRequestView && BMRequestView.openRequest ? `<button type="button" class="qr-btn sm qr-back" data-qa="back">← Back to ${esc(S.back.no || 'the request')} — it compares this record now</button>` : '';
    return `${back}<div class="qr-dhead"><div><span class="qr-no">${esc(x.recordNo)}</span><h3>${esc(x.supplier)}</h3><small>${esc(x.origin)} → ${esc(x.destination)}${x.project ? ' · ' + esc(x.project) : ''}</small></div><span class="qr-state big st-${esc(String(x.state).toLowerCase())}">${esc(x.state)}</span></div>
      <dl class="qr-facts"><div><dt>Supplier quotation no.</dt><dd>${esc(x.quoteRef || '—')}</dd></div><div><dt>Quotation date</dt><dd>${day(x.quoteDate)}</dd></div><div><dt>${x.validFrom ? 'Valid from – to' : 'Valid until'}</dt><dd>${x.validFrom ? day(x.validFrom) + ' – ' : ''}${day(x.validUntil)}</dd></div><div><dt>SST</dt><dd>${esc(x.sstPercent || 0)} %</dd></div>
      <div><dt>Scanned file</dt><dd>${esc((x.source || {}).name || '—')}${(x.source || {}).ai ? ' · read by AI' : ''}</dd></div><div><dt>Added</dt><dd>${esc(x.createdBy || '')} · ${day(String(x.createdAt || '').slice(0, 10))}</dd></div>${x.replacedAt ? `<div><dt>Replaced</dt><dd>${esc(x.updatedBy || '')} · ${day(String(x.replacedAt).slice(0, 10))}</dd></div>` : ''}</dl>
      <table class="qr-table"><thead><tr><th>Vehicle / service</th><th class="num">Rate</th><th>Per</th><th>Note</th></tr></thead><tbody>${rows}</tbody></table>
      ${x.notes ? `<p class="qr-notes">${esc(x.notes)}</p>` : ''}${rev}
      ${historyHtml(x)}
      <div class="qr-dacts">${canEdit() ? `<label class="qr-btn primary qr-replace" title="The supplier sent a new quotation for this route: scan it — you see the old and the new rates, write why, and overwrite">Replace with a new quotation<input type="file" data-qreplace accept=".pdf,.xlsx,.xls,.msg,.png,.jpg,.jpeg,.webp,.tif,.tiff,application/pdf,image/*"></label><button type="button" class="qr-btn" data-qa="edit">Edit</button><button type="button" class="qr-btn ghost" data-qa="${x.state === 'Withdrawn' ? 'restore' : 'withdraw'}">${x.state === 'Withdrawn' ? 'Restore' : 'Withdraw'}</button>` : ''}</div>`;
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
  function formHtml() {
    const f = S.form;
    const lines = f.lines.map((l, i) => `<tr data-ql="${i}"><td><input data-lf="type" value="${esc(l.type)}" list="qrVehicles" placeholder="e.g. 20T 40ft" aria-label="Vehicle ${i + 1}"></td>
      <td><input data-lf="rate" value="${esc(l.rate)}" inputmode="decimal" placeholder="0.00" aria-label="Rate ${i + 1}"></td>
      <td><input data-lf="uom" value="${esc(l.uom || 'TRIP')}" aria-label="Per ${i + 1}"></td><td>${f.lines.length > 1 ? `<button type="button" class="qr-x" data-qrm="${i}" aria-label="Remove line">×</button>` : ''}</td></tr>`).join('');
    const vehicles = (L() && L().PRESETS ? L().PRESETS.flatMap(g => g.items) : []).filter((v, i, a) => a.indexOf(v) === i);
    // 1C52 (meeting): a quote record is 1 the supplier name, 2 From → To, 3 the scan of the supplier's quotation — the
    // rates, quotation no. and dates are read from it and can be checked and corrected here.
    return `<form class="qr-form" data-qform novalidate><div class="qr-form-head"><h3>${f.id ? 'Change ' + esc(f.recordNo || 'quote record') : 'New quote record'}</h3>
      <p>The supplier, the route, then scan the supplier’s quotation — its rates, quotation no. and dates are read for you. Check them against the original.</p></div>
      <ol class="qr-steps">
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">1</span><div class="qr-stepbody"><label class="qr-f"><span>Supplier name <em>*</em></span><input name="supplier" value="${esc(f.supplier)}" list="qrSuppliers" autocomplete="off" placeholder="The transport company that quoted" required></label></div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">2</span><div class="qr-stepbody qr-row3"><label class="qr-f"><span>From <em>*</em></span><input name="origin" data-qplace="origin" value="${esc(f.origin)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>To <em>*</em></span><input name="destination" data-qplace="destination" value="${esc(f.destination)}" autocomplete="off" placeholder="Town, port or site" required></label>
        <label class="qr-f"><span>Project <small>optional</small></span><input name="project" value="${esc(f.project)}" list="qrProjects" autocomplete="off" placeholder="e.g. PB0000"></label>
        ${(S._used = usedRoutes(f)).length ? `<div class="qr-used" role="group" aria-label="Routes used before"><span>Routes used before</span>${S._used.map((r, i) => `<button type="button" class="qr-chip" data-qused="${i}" title="${esc(r.origin)} → ${esc(r.destination)}">${esc(r.origin)} <i aria-hidden="true">→</i> ${esc(r.destination)}</button>`).join('')}</div>` : ''}</div></li>
      <li class="qr-step"><span class="qr-stepno" aria-hidden="true">3</span><div class="qr-stepbody">
      <label class="qr-drop ${f.reading ? 'busy' : ''}"><input type="file" data-qfile accept=".pdf,.xlsx,.xls,.msg,.png,.jpg,.jpeg,.webp,.tif,.tiff,application/pdf,image/*"><b>${f.reading ? esc(f.reading) : f.fileName ? '✓ ' + esc(f.fileName) + ' — scan another to replace the rates' : 'Scan the supplier’s quotation'}</b><small>PDF, Excel, Outlook e-mail or a photo · the rates are read into the lines below — check them against the original</small></label>
      <div class="qr-grid"><label class="qr-f"><span>Supplier quotation no.</span><input name="quoteRef" value="${esc(f.quoteRef)}" autocomplete="off"></label>
      <label class="qr-f"><span>Quotation date</span><input type="date" name="quoteDate" value="${esc(f.quoteDate)}"></label>
      <label class="qr-f"><span>SST %</span><input name="sstPercent" value="${esc(f.sstPercent)}" inputmode="decimal" placeholder="0"></label>
      <label class="qr-f qr-validity"><span>Valid from – to</span><span class="qr-vrange"><input type="date" name="validFrom" value="${esc(f.validFrom || '')}" aria-label="Valid from"><i aria-hidden="true">to</i><input type="date" name="validUntil" value="${esc(f.validUntil)}" aria-label="Valid until"></span></label></div>
      <table class="qr-table edit"><thead><tr><th>Vehicle / service</th><th>Rate (${esc(f.currency || 'MYR')})</th><th>Per</th><th></th></tr></thead><tbody>${lines}</tbody></table>
      <button type="button" class="qr-btn ghost sm qr-addline" data-qa="addline">+ Add a rate</button>
      <label class="qr-f"><span>Notes</span><input name="notes" value="${esc(f.notes)}" placeholder="Conditions, waiting time, inclusions…"></label></div></li></ol>
      <datalist id="qrVehicles">${vehicles.map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrSuppliers">${[...new Set(S.list.map(x => x.supplier))].map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <datalist id="qrProjects">${projects().map(v => `<option value="${esc(v)}">`).join('')}</datalist>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-qa="cancel">Cancel</button><button type="submit" class="qr-btn primary" ${S.busy ? 'disabled' : ''}>${S.busy === 'save' ? 'Saving…' : 'Save quote record'}</button></div></form>`;
  }
  function readForm() {
    const f = host.querySelector('[data-qform]'); if (!f || !S.form) return;
    for (const k of ['supplier', 'origin', 'destination', 'project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'sstPercent', 'notes']) { const i = f.elements[k]; if (i) S.form[k] = i.value; }
    for (const k of ['origin', 'destination']) { const g = S.form[k + 'Geo']; if (g && g.name !== S.form[k]) S.form[k + 'Geo'] = null; }   // typed over the picked place
    host.querySelectorAll('[data-ql]').forEach(tr => { const l = S.form.lines[+tr.dataset.ql]; if (!l) return; tr.querySelectorAll('[data-lf]').forEach(i => { l[i.dataset.lf] = i.value; }); });
  }
  /** 1C83 · a supplier's quotation file → what it says: its rates (one line per vehicle), supplier, quotation no., dates,
   *  SST — read from the text, or by AI when the text does not show them. Nothing is saved here. */
  async function readQuote(file, progress) {
    const buf = await file.arrayBuffer();
    const r = await fetch('/api/quotation-board/supplier-quote/extract', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/octet-stream', 'X-Original-Filename': encodeURIComponent(file.name), 'X-BM-CSRF': window.BM_CSRF || '' }, body: buf });
    let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
    if (!r.ok) throw new Error(d.error || 'This file could not be read');
    const out = [String(d.body || '')]; const add = pages => { for (const p of pages || []) for (const l of p.lines || []) out.push((l.cells || []).map(c => c.t).join(' ')); };
    add(d.pages); for (const s of d.sources || []) add(s.pages);
    const text = out.filter(Boolean).join('\n');
    let meta = {}; try { if (window.BMQuoteDoc) meta = { ...((BMQuoteDoc.parse(text, { senderCompany: d.senderCompany, subject: d.subject }) || {}).meta || {}) }; } catch (_) { /* optional */ }
    let offers = L() ? L().ratesFromText(text).filter(o => !o.extra) : [];
    let ai = false;
    if (!offers.length) {
      if (progress) progress('Not clear in the text — AI is reading it…');
      try {
        const a = await fetch('/api/quotation-board/supplier-quote/ai-read', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/octet-stream', 'X-Original-Filename': encodeURIComponent(file.name), 'X-BM-CSRF': window.BM_CSRF || '' }, body: buf });
        const ad = await a.json().catch(() => ({}));
        if (a.ok && ad.reading) { ai = true; offers = L().fromAiLines(ad.reading.lines, text).filter(o => !o.extra); if (!meta.supplier && ad.reading.supplier) meta.supplier = ad.reading.supplier; if (!meta.quotationNo && ad.reading.quotationNo) meta.quotationNo = ad.reading.quotationNo; }
      } catch (_) { /* AI not available */ }
    }
    const quoteDate = isoDate(meta.date) || isoDate(d.date) || '';
    return {
      lines: offers.slice(0, 40).map(o => ({ type: (o.spec && o.spec.known ? o.spec.label : o.label) || String(o.text || '').slice(0, 80), rate: String(o.rate), uom: o.uom || 'TRIP' })),
      supplier: meta.supplier || d.senderCompany || '', quoteRef: String(d.quoteRef || meta.quotationNo || meta.ref || '').slice(0, 60), quoteDate,
      validUntil: validTo(meta.validity || (text.match(/valid(?:ity)?\b[^\n]{0,90}/i) || [''])[0], quoteDate),
      sstPercent: L() && L().sst ? String(L().sst(text) || '') : '', source: { sha: d.sha || '', name: file.name, ai }, fileName: file.name, text: text.slice(0, 40000) };
  }
  async function scan(file) {
    if (!file) return;
    if (file.size > 25 * 1024 * 1024) { toast(esc(file.name) + ' is over 25 MB', 'bad'); return; }
    readForm(); S.form.reading = 'Reading ' + file.name + '…'; render();
    try {
      const got = await readQuote(file, msg => { S.form.reading = msg; render(); });
      const f = S.form;
      if (got.lines.length) f.lines = got.lines;
      if (!f.supplier) f.supplier = got.supplier;
      if (!f.quoteRef) f.quoteRef = got.quoteRef;
      if (!f.quoteDate) f.quoteDate = got.quoteDate;
      if (!f.validUntil) f.validUntil = got.validUntil;
      if (!f.sstPercent && got.sstPercent) f.sstPercent = got.sstPercent;
      f.source = got.source; f.fileName = got.fileName;
      f.reading = '';
      toast(got.lines.length ? `✓ ${got.lines.length} rate${got.lines.length > 1 ? 's' : ''} read — check them against the quotation` : 'No rates found in it — type them in', got.lines.length ? 'good' : 'bad');
    } catch (e) { S.form.reading = ''; toast(esc(e.message), 'bad'); }
    render();
  }

  /* ── 1C83 · Replace: the supplier sent a new quotation for this route. Scan it on the record → "Overwrite QR-0007?" —
     the old and the new rates side by side (the new ones can be corrected), the reason is required — Overwrite. The
     record keeps its number, supplier and route; the old rates stay in its history. ── */
  const vkey = t => { try { const p = L() && L().parse(t); if (p && p.known) return 'V:' + String(p.label).toUpperCase(); } catch (_) { /* plain text */ } return 'T:' + norm(t); };
  async function scanReplace(file) {
    const x = S.cur; if (!file || !x) return;
    if (file.size > 25 * 1024 * 1024) { toast(esc(file.name) + ' is over 25 MB', 'bad'); return; }
    S.rep = { x, reading: 'Reading ' + file.name + '…', got: null, reason: '', busy: false }; repPaint();
    try {
      const got = await readQuote(file, msg => { if (S.rep) { S.rep.reading = msg; repPaint(); } });
      if (!S.rep || S.rep.x !== x) return;
      got.none = !got.lines.length; if (got.none) got.lines = [{ type: '', rate: '', uom: 'TRIP' }];
      S.rep.got = { ...got, validFrom: '', sstPercent: got.sstPercent !== '' ? got.sstPercent : String(x.sstPercent ?? 0), notes: x.notes || '' }; S.rep.reading = '';
      repPaint(); setTimeout(() => document.querySelector('#qrRep [data-rep-reason]')?.focus(), 30);
    } catch (e) { S.rep = null; repPaint(); toast(esc(e.message), 'bad'); }
  }
  function repRead() {
    const m = document.getElementById('qrRep'); const R = S.rep; if (!m || !R || !R.got) return;
    m.querySelectorAll('[data-rep-f]').forEach(i => { R.got[i.dataset.repF] = i.value; });
    m.querySelectorAll('[data-rep-l]').forEach(tr => { const l = R.got.lines[+tr.dataset.repL]; if (!l) return; tr.querySelectorAll('[data-rep-lf]').forEach(i => { l[i.dataset.repLf] = i.value; }); });
    const r = m.querySelector('[data-rep-reason]'); if (r) R.reason = r.value;
  }
  function repHtml() {
    const R = S.rep, x = R.x;
    if (!R.got) return `<div class="qr-mbox" role="document"><h3 id="qrRepTitle">Replace ${esc(x.recordNo)}</h3><p class="qr-mread" role="status">${esc(R.reading || 'Reading…')}</p><div class="qr-dacts"><button type="button" class="qr-btn" data-rep="cancel">Cancel</button></div></div>`;
    const g = R.got, cur = x.currency || 'MYR';
    // each new rate beside the old rate of the same vehicle: the same name first, then the closest size ("20T 40ft flatbed"
    // is the "20T 40ft" of before) — each old rate used once
    const olds = (x.lines || []).slice(), used = new Set(), pair = new Map();
    const spec = t => { try { return L() ? L().parse(t) : null; } catch (_) { return null; } };
    g.lines.forEach((l, i) => { const k = vkey(l.type); const j = olds.findIndex((o, oi) => !used.has(oi) && vkey(o.type) === k && String(o.uom || 'TRIP').toUpperCase() === String(l.uom || 'TRIP').toUpperCase()); if (j >= 0) { used.add(j); pair.set(i, olds[j]); } });
    g.lines.forEach((l, i) => { if (pair.has(i) || !String(l.type).trim()) return; const a = spec(l.type); if (!a || !a.known) return; let best = null;
      olds.forEach((o, oi) => { if (used.has(oi)) return; const b = spec(o.type); if (!b || !b.known) return; let f = 0; try { const r = L().fit(a, b); f = Number(r && typeof r === 'object' ? r.score : r) || 0; } catch (_) { f = 0; }
        if (f >= 70 && String(o.uom || 'TRIP').toUpperCase() === String(l.uom || 'TRIP').toUpperCase() && (!best || f > best.f)) best = { oi, f }; });
      if (best) { used.add(best.oi); pair.set(i, olds[best.oi]); } });
    const rows = g.lines.map((l, i) => { const o = pair.get(i); const nv = parseFloat(String(l.rate).replace(/,/g, ''));
      const ch = o && isFinite(nv) && o.rate > 0 ? Math.round((nv - o.rate) / o.rate * 1000) / 10 : null;
      return `<tr data-rep-l="${i}"><td><input data-rep-lf="type" value="${esc(l.type)}" list="qrVehicles" aria-label="Vehicle ${i + 1}" placeholder="e.g. 20T 40ft"></td>
        <td class="num ${o ? 'old' : 'isnew'}">${o ? rm(o.rate, cur) + ' <small>/ ' + esc(String(o.uom || 'TRIP').toLowerCase()) + '</small>' : '<span class="qr-new">new</span>'}</td>
        <td class="num"><input data-rep-lf="rate" value="${esc(l.rate)}" inputmode="decimal" aria-label="New rate ${i + 1}" placeholder="0.00"></td>
        <td><input data-rep-lf="uom" value="${esc(l.uom || 'TRIP')}" aria-label="Per ${i + 1}"></td>
        <td class="num ${ch == null ? '' : ch > 0 ? 'up' : ch < 0 ? 'down' : ''}">${ch == null ? '' : (ch > 0 ? '+' : '') + ch + ' %'}</td>
        <td>${g.lines.length > 1 ? `<button type="button" class="qr-x" data-rep-rm="${i}" aria-label="Remove line ${i + 1}">×</button>` : ''}</td></tr>`; }).join('');
    const gone = olds.filter((_, oi) => !used.has(oi));
    // the record's supplier should be named in the file (its letterhead); when it is not, say so before overwriting
    const named = norm(g.text || '').includes(norm(x.supplier)) || (g.supplier && (norm(g.supplier).includes(norm(x.supplier)) || norm(x.supplier).includes(norm(g.supplier))));
    const supWarn = !named && norm(x.supplier)
      ? `<p class="qr-mwarn" role="alert"><b>${esc(x.supplier)}</b> is not named in ${esc(g.fileName || 'this file')}${g.supplier ? ` (it reads like <b>${esc(g.supplier)}</b>'s)` : ''}. Overwrite only if it is their quotation; otherwise save it as a new quote record.</p>` : '';
    const ok = String(R.reason || '').trim().length >= 3 && g.lines.some(l => String(l.type).trim() && parseFloat(String(l.rate).replace(/,/g, '')) > 0);
    return `<div class="qr-mbox" role="document"><h3 id="qrRepTitle">Overwrite ${esc(x.recordNo)} with the new quotation?</h3>
      <p class="qr-msub">${esc(x.supplier)} · ${esc(x.origin)} → ${esc(x.destination)} · from <b>${esc(g.fileName || 'the file')}</b>. The record keeps its number; the old rates stay in its history.</p>
      ${supWarn}${g.none ? `<p class="qr-mwarn" role="status">No rates could be read from ${esc(g.fileName || 'this file')} — type them below: the vehicle, the rate and per what.</p>` : ''}
      <div class="qr-mgrid"><label class="qr-f"><span>Supplier quotation no. <small>was ${esc(x.quoteRef || '—')}</small></span><input data-rep-f="quoteRef" value="${esc(g.quoteRef)}" autocomplete="off"></label>
       <label class="qr-f"><span>Quotation date <small>was ${day(x.quoteDate)}</small></span><input type="date" data-rep-f="quoteDate" value="${esc(g.quoteDate)}"></label>
       <label class="qr-f"><span>Valid from <small>was ${x.validFrom ? day(x.validFrom) : '—'}</small></span><input type="date" data-rep-f="validFrom" value="${esc(g.validFrom)}"></label>
       <label class="qr-f"><span>Valid until <small>was ${day(x.validUntil)}</small></span><input type="date" data-rep-f="validUntil" value="${esc(g.validUntil)}"></label>
       <label class="qr-f"><span>SST % <small>was ${esc(x.sstPercent || 0)}</small></span><input data-rep-f="sstPercent" value="${esc(g.sstPercent)}" inputmode="decimal"></label></div>
      <div class="qr-mscroll"><table class="qr-table edit qr-rep-table"><thead><tr><th>Vehicle / service</th><th class="num">Old rate</th><th class="num">New rate (${esc(cur)})</th><th>Per</th><th class="num">Change</th><th><span class="qr-sr">Remove</span></th></tr></thead><tbody>${rows}
       ${gone.map(l => `<tr class="gone"><td>${esc(l.type)}</td><td class="num old">${rm(l.rate, cur)}</td><td colspan="4"><i>not in the new quotation — it will be left out</i></td></tr>`).join('')}</tbody></table></div>
      <button type="button" class="qr-btn ghost sm" data-rep="addline">+ Add a rate</button>
      <label class="qr-f qr-reason"><span>Why is it replaced? <em>*</em></span><textarea data-rep-reason rows="2" maxlength="300" placeholder="e.g. New rates from 1 Jan — the supplier's quotation of 15 Dec" required>${esc(R.reason)}</textarea></label>
      <div class="qr-dacts"><button type="button" class="qr-btn" data-rep="cancel">Cancel</button><button type="button" class="qr-btn primary danger" data-rep="go" ${ok && !R.busy ? '' : 'disabled'}>${R.busy ? 'Replacing…' : 'Overwrite ' + esc(x.recordNo)}</button></div></div>`;
  }
  function repPaint() {
    let m = document.getElementById('qrRep');
    if (!S.rep) { if (m) { m.remove(); try { S.repBack && S.repBack.focus(); } catch (_) { /* gone */ } } return; }
    if (!m) { m = document.createElement('div'); m.id = 'qrRep'; m.className = 'qr-modal qr-app'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'qrRepTitle'); document.body.appendChild(m); repBind(m); }
    const a = document.activeElement, keep = a && m.contains(a) ? { sel: a.dataset.repReason !== undefined ? '[data-rep-reason]' : a.dataset.repF ? `[data-rep-f="${a.dataset.repF}"]` : a.dataset.repLf ? `[data-rep-l="${a.closest('[data-rep-l]')?.dataset.repL}"] [data-rep-lf="${a.dataset.repLf}"]` : '', s: a.selectionStart, e: a.selectionEnd } : null;
    m.innerHTML = repHtml() + `<datalist id="qrVehicles">${(L() && L().PRESETS ? L().PRESETS.flatMap(g => g.items) : []).filter((v, i, z) => z.indexOf(v) === i).map(v => `<option value="${esc(v)}">`).join('')}</datalist>`;
    if (keep && keep.sel) { const i = m.querySelector(keep.sel); if (i) { i.focus(); try { i.setSelectionRange(keep.s, keep.e); } catch (_) { /* date */ } } }
  }
  function repBind(m) {
    m.addEventListener('click', async e => {
      if (e.target === m) { S.rep = null; repPaint(); return; }
      const b = e.target.closest('[data-rep],[data-rep-rm]'); if (!b || b.disabled) return;
      repRead();
      if (b.dataset.repRm !== undefined) { S.rep.got.lines.splice(+b.dataset.repRm, 1); repPaint(); return; }
      const a = b.dataset.rep;
      if (a === 'cancel') { S.rep = null; repPaint(); return; }
      if (a === 'addline') { S.rep.got.lines.push({ type: '', rate: '', uom: 'TRIP' }); repPaint(); m.querySelector(`[data-rep-l="${S.rep.got.lines.length - 1}"] [data-rep-lf="type"]`)?.focus(); return; }
      if (a === 'go') {
        const R = S.rep; const why = String(R.reason || '').trim();
        if (why.length < 3) { toast('Write why it is replaced', 'bad'); return; }
        R.busy = true; repPaint();
        try {
          const g = R.got;
          const d = await api(`/api/quote-records/${encodeURIComponent(R.x.id)}/replace`, { body: { reason: why, record: { quoteRef: g.quoteRef, quoteDate: g.quoteDate, validFrom: g.validFrom, validUntil: g.validUntil, sstPercent: g.sstPercent, currency: R.x.currency || 'MYR', notes: g.notes, source: g.source, lines: g.lines.filter(l => String(l.type).trim() || String(l.rate).trim()) } } });
          S.rep = null; repPaint(); S.cur = d.record; await refresh();
          toast(`✓ ${esc(d.record.recordNo)} replaced — the old rates are kept in its history`, 'good');
        } catch (err) { R.busy = false; repPaint(); toast(esc(err.message), 'bad'); }
      }
    });
    m.addEventListener('input', e => { if (!S.rep || !S.rep.got) return; repRead();
      if (e.target.matches('[data-rep-reason]')) { const go = m.querySelector('[data-rep="go"]'); const ok = String(S.rep.reason).trim().length >= 3 && S.rep.got.lines.some(l => String(l.type).trim() && parseFloat(String(l.rate).replace(/,/g, '')) > 0); if (go) go.disabled = !ok; return; }
      clearTimeout(m._t); m._t = setTimeout(repPaint, 350); });
    m.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); S.rep = null; repPaint(); } });
  }
  /** what the record had before each replacement — newest first */
  function historyHtml(x) {
    const H = (x.history || []).filter(h => h && typeof h === 'object'); if (!H.length) return '';
    const cur = x.currency || 'MYR';
    return `<details class="qr-hist"><summary>Replaced ${H.length} time${H.length === 1 ? '' : 's'} — earlier quotations</summary><ol>${H.map(h => `<li><div class="qr-hist-top"><b>${day(String(h.replacedAt || '').slice(0, 10))}</b> · ${esc(h.replacedBy || '')}<span class="qr-hist-why">“${esc(h.reason || '')}”</span></div>
      <div class="qr-hist-was">Was: ${esc(h.quoteRef || 'no quotation no.')}${h.validUntil ? ' · valid ' + (h.validFrom ? day(h.validFrom) + ' – ' : 'until ') + day(h.validUntil) : ''}${(h.source || {}).name ? ' · ' + esc(h.source.name) : ''}</div>
      <div class="qr-hist-lines">${(h.lines || []).map(l => `${esc(l.type)} <i>${rm(l.rate, cur)}</i>`).join(' · ')}</div></li>`).join('')}</ol></details>`;
  }
  async function save() {
    readForm(); const f = S.form;
    if (!f.supplier.trim()) { toast('Write the supplier name', 'bad'); return; }
    if (!f.origin.trim() || !f.destination.trim()) { toast('Write From and To — pick them from the suggestions so requests on this route find the record', 'bad'); return; }
    S.busy = 'save'; render();
    try {
      const d = await api('/api/quote-records', { body: { ...f, lines: f.lines.filter(l => String(l.type).trim() || String(l.rate).trim()) } });
      const back = f.fromTrip || null;
      S.form = null; S.busy = ''; S.back = back; await refresh(); S.cur = S.list.find(x => x.id === d.record.id) || d.record; render();
      toast(`✓ ${esc(d.record.recordNo)} saved — requests for this route can compare it`, 'good');
    } catch (e) { S.busy = ''; render(); toast(esc(e.message), 'bad'); }
  }
  async function act(a) {
    const x = S.cur;
    if (a === 'new') { S.form = blank(); S.cur = null; render(); host.querySelector('[name="supplier"]')?.focus(); return; }
    if (a === 'cancel') { const back = S.form && S.form.fromTrip; S.form = null; render(); if (back && window.BMRequestView && BMRequestView.openRequest) BMRequestView.openRequest(back.id); return; }
    if (a === 'back') { const back = S.back; S.back = null; render(); if (back && window.BMRequestView) BMRequestView.openRequest(back.id); return; }
    if (a === 'addline') { readForm(); S.form.lines.push({ type: '', rate: '', uom: 'TRIP' }); render(); return; }
    if (!x) return;
    if (a === 'edit') { S.form = { ...blank(), ...x, lines: (x.lines || []).map(l => ({ ...l, rate: String(l.rate) })), fileName: (x.source || {}).name || '', sstPercent: String(x.sstPercent || '') }; render(); return; }
    try {
      if (a === 'review') { if (S.reviewing) return; S.reviewing = true; host.querySelectorAll('[data-bm-review]').forEach(b => { b.disabled = true; b.textContent = 'Saving…'; }); let d; try { d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/review`, { body: { note: '' } }); } finally { S.reviewing = false; } toast('✓ Marked as reviewed — everyone can see it', 'good'); S.cur = d.record; }
      if (a === 'withdraw' || a === 'restore') { if (a === 'withdraw' && !confirm(`Withdraw ${x.recordNo}? Requests stop comparing it; it is kept and can be restored.`)) return; const d = await api(`/api/quote-records/${encodeURIComponent(x.id)}/${a}`, { body: {} }); S.cur = d.record; toast(a === 'withdraw' ? 'Withdrawn' : 'Restored'); }
      await refresh();
    } catch (e) { toast(esc(e.message), 'bad'); if (a === 'review') render(); }
  }
  function bind() {
    host.addEventListener('click', e => {
      const t = e.target.closest('[data-qa],[data-qopen],[data-qf],[data-qrm]'); if (!t || !host.contains(t) || t.disabled) return;
      const d = t.dataset;
      if (d.qopen) { S.cur = S.list.find(x => x.id === d.qopen) || null; S.form = null; render(); return; }
      if (d.qf !== undefined) { S.filter = d.qf; render(); return; }
      if (d.qrm !== undefined) { readForm(); S.form.lines.splice(+d.qrm, 1); render(); return; }
      if (d.qa === 'supplierform') { try { if (window.BMRequestView) BMRequestView.hide(); } catch (_) { } if (window.chooseView) chooseView('supplier'); return; }
      act(d.qa);
    });
    host.addEventListener('change', e => {
      if (e.target.matches('[data-qfile]')) { scan(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qreplace]')) { S.repBack = e.target.closest('label'); scanReplace(e.target.files[0]); e.target.value = ''; }
      else if (e.target.matches('[data-qroute]')) { S.route = e.target.value; render(); }
    });
    host.addEventListener('input', e => { if (e.target.matches('[data-qq]')) { S.q = e.target.value; const pos = e.target.selectionStart; render(); const i = host.querySelector('[data-qq]'); if (i) { i.focus(); i.setSelectionRange(pos, pos); } } });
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
    S.form = { ...blank(), ...(pre || {}) }; S.cur = null; render();
    host.querySelector('[name="supplier"]')?.focus();
  }
  /** 1C83 · open one record (from a job's lorry rate taken from it): its detail, the list on every state */
  function open(id) {
    if (!host) return false;
    const go = () => { const x = S.list.find(r => r.id === id); if (!x) return false; S.filter = ''; S.route = ''; S.q = ''; S.form = null; S.cur = x; render(); host.querySelector('.qr-card.on')?.scrollIntoView({ block: 'nearest' }); return true; };
    if (go()) return true;
    refresh().then(() => { if (!go()) toast('That quote record is not there any more', 'bad'); });
    return true;
  }
  window.BMQuoteRecords = { mount, refresh, newFor, open };
})();
