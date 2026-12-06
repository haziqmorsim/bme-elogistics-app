/* 1C52 · Master List › Projects and From → To routes.
   Requests and quote records pick their project and route from these two lists. Only a system administrator adds,
   changes, archives or restores them (the server refuses everyone else); everybody else reads them here. An
   administrator can start the lists from the projects and routes already written in requests and quotations. */
(() => {
  'use strict';
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const S = { tab: 'routes', q: '', data: { projects: [], routes: [] }, canEdit: false, loaded: false, busy: false };
  async function api(url, body) {
    const opt = { credentials: 'same-origin', cache: 'no-store', headers: {} };
    if (body !== undefined) { opt.method = 'POST'; opt.headers = { 'Content-Type': 'application/json', 'X-BM-CSRF': window.BM_CSRF || '' }; opt.body = JSON.stringify(body); }
    const r = await fetch(url, opt); let d = {}; try { d = await r.json(); } catch (_) { /* empty */ }
    if (!r.ok) throw new Error(d.error || 'The server could not do that (' + r.status + ')');
    return d;
  }
  function toast(msg, bad) {
    const t = document.createElement('div'); t.className = 'mdl-toast' + (bad ? ' bad' : ''); t.setAttribute('role', 'status'); t.textContent = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), 3800);
  }
  let host = null;
  function mount() {
    const view = document.getElementById('masterListView');
    if (!view || document.getElementById('mdlPanel')) return !!view;
    host = document.createElement('section'); host.id = 'mdlPanel'; host.className = 'mdl'; host.setAttribute('aria-label', 'Projects and routes');
    const frame = view.querySelector('.ml-frame'); view.insertBefore(host, frame || null);
    host.addEventListener('click', onClick); host.addEventListener('input', e => { if (e.target.matches('[data-mdl-q]')) { S.q = e.target.value; paintRows(); } });
    return true;
  }
  async function load() {
    try { const d = await api('/api/master-data'); S.data = { projects: d.projects || [], routes: d.routes || [] }; S.canEdit = !!d.canEdit; S.loaded = true; }
    catch (e) { S.error = e.message; }
    paint();
  }
  const active = x => x.active !== false;
  function rows() {
    const list = S.tab === 'projects' ? S.data.projects : S.data.routes;
    const q = S.q.trim().toLowerCase();
    return list.filter(x => S.canEdit || active(x)).filter(x => !q || JSON.stringify([x.projectNo, x.name, x.customer, x.from, x.to, x.notes]).toLowerCase().includes(q));
  }
  function paint() {
    if (!host) return;
    const nP = S.data.projects.filter(active).length, nR = S.data.routes.filter(active).length;
    host.innerHTML = `<div class="mdl-head"><div><div class="mdl-eyebrow">Master list · set by the system administrator</div><h3>Projects and From → To routes</h3>
      <p>Requests and quote records pick their project and route from these lists.${S.canEdit ? ' You can add, change, archive and restore them.' : ' Only a system administrator can add or change them — ask one when a project or route is missing.'}</p></div>
      ${S.canEdit ? `<div class="mdl-actions"><button type="button" class="mdl-btn primary" data-mdl="add-project">+ Add project</button><button type="button" class="mdl-btn primary" data-mdl="add-route">+ Add route</button><button type="button" class="mdl-btn" data-mdl="import">Import from requests &amp; quotations</button></div>` : ''}</div>
      <div class="mdl-bar"><div class="mdl-tabs" role="tablist"><button type="button" role="tab" data-mdl-tab="routes" aria-selected="${S.tab === 'routes'}">From → To routes <b>${nR}</b></button><button type="button" role="tab" data-mdl-tab="projects" aria-selected="${S.tab === 'projects'}">Projects <b>${nP}</b></button></div>
      <label class="mdl-search"><span class="mdl-sr">Search</span><input type="search" data-mdl-q value="${esc(S.q)}" placeholder="${S.tab === 'projects' ? 'Search projects or customers' : 'Search From or To'}" autocomplete="off"></label></div>
      <div class="mdl-tablewrap"><table class="mdl-table"><thead><tr>${S.tab === 'projects' ? '<th>Project no.</th><th>Name</th><th>Customer</th><th>Notes</th>' : '<th>From</th><th></th><th>To</th><th>Notes</th>'}<th>Added</th>${S.canEdit ? '<th></th>' : ''}</tr></thead><tbody data-mdl-rows></tbody></table></div>
      ${S.error ? `<p class="mdl-empty">${esc(S.error)}</p>` : ''}`;
    paintRows();
  }
  function paintRows() {
    const tb = host && host.querySelector('[data-mdl-rows]'); if (!tb) return;
    const list = rows();
    const cols = (S.tab === 'projects' ? 4 : 4) + 1 + (S.canEdit ? 1 : 0);
    if (!list.length) { tb.innerHTML = `<tr><td colspan="${cols}" class="mdl-empty">${S.loaded ? (S.q ? 'Nothing matches the search.' : S.tab === 'projects' ? 'No projects yet.' + (S.canEdit ? ' Add one, or import the ones already used.' : '') : 'No routes yet.' + (S.canEdit ? ' Add one, or import the ones already used.' : '')) : 'Loading…'}</td></tr>`; return; }
    tb.innerHTML = list.map(x => {
      const off = !active(x);
      const cells = S.tab === 'projects'
        ? `<td><b>${esc(x.projectNo)}</b></td><td>${esc(x.name || '—')}</td><td>${esc(x.customer || '—')}</td><td class="mdl-note">${esc(x.notes || '')}</td>`
        : `<td><b>${esc(x.from)}</b></td><td class="mdl-arrow" aria-hidden="true">→</td><td><b>${esc(x.to)}</b>${x.distanceKm ? `<small> · ${esc(x.distanceKm)} km</small>` : ''}</td><td class="mdl-note">${esc(x.notes || '')}</td>`;
      const added = `<td class="mdl-when">${esc(String(x.createdAt || '').slice(0, 10))}${x.createdBy ? '<small>' + esc(x.createdBy) + '</small>' : ''}</td>`;
      const acts = S.canEdit ? `<td class="mdl-acts"><button type="button" class="mdl-btn sm" data-mdl="edit" data-id="${esc(x.id)}">Edit</button><button type="button" class="mdl-btn sm ${off ? '' : 'ghost'}" data-mdl="${off ? 'restore' : 'archive'}" data-id="${esc(x.id)}">${off ? 'Restore' : 'Archive'}</button></td>` : '';
      return `<tr class="${off ? 'mdl-off' : ''}">${cells}${added}${acts}</tr>${off ? '' : ''}`;
    }).join('');
  }
  function form(kind, item) {
    item = item || {};
    const d = document.createElement('dialog'); d.className = 'mdl-dialog';
    const f = (name, label, opt = {}) => `<label class="mdl-f"><span>${label}${opt.req ? ' <em>*</em>' : ''}</span><input name="${name}" value="${esc(item[name] || '')}" ${opt.req ? 'required' : ''} autocomplete="off" placeholder="${esc(opt.ph || '')}"></label>`;
    d.innerHTML = `<form method="dialog" class="mdl-form"><h3>${item.id ? 'Change' : 'Add'} ${kind === 'project' ? 'project' : 'route'}</h3>
      ${kind === 'project' ? f('projectNo', 'Project no.', { req: true, ph: 'e.g. XP1001T' }) + f('name', 'Name', { ph: 'What the project is' }) + f('customer', 'Customer') : f('from', 'From', { req: true, ph: 'e.g. Factory, town or port' }) + f('to', 'To', { req: true, ph: 'e.g. Site, port or mill' })}
      ${kind === 'route' && window.BMPlaces ? '<p class="mdl-hint" data-geo-hint></p>' : ''}${f('notes', 'Notes')}<p class="mdl-msg" role="alert"></p>
      <div class="mdl-form-btns"><button type="button" class="mdl-btn" value="cancel" data-close>Cancel</button><button type="submit" class="mdl-btn primary">${item.id ? 'Save' : 'Add'}</button></div></form>`;
    document.body.appendChild(d);
    d.querySelector('[data-close]').onclick = () => d.close();
    d.addEventListener('close', () => d.remove());
    // 1C52: From / To from the place suggestions (the same as in requests) — requests on this route then get the road
    // distance and the map. Typing any other name still works.
    const geo = { from: item.fromGeo ? { ...item.fromGeo, name: item.fromGeo.name || item.from } : null, to: item.toGeo ? { ...item.toGeo, name: item.toGeo.name || item.to } : null };
    const geoHint = () => { const h = d.querySelector('[data-geo-hint]'); if (!h) return;
      h.innerHTML = geo.from && geo.to ? '<b>✓ Both places found</b> — requests on this route get the road distance and the map.'
        : `Pick ${[!geo.from && 'From', !geo.to && 'To'].filter(Boolean).join(' and ')} from the suggestions so requests on this route get the road distance and the map — or type any name.`; };
    if (kind === 'route' && window.BMPlaces) {
      // a modal dialog sits above the page, so the place suggestions are moved into it while it is open — and back to the
      // page when it closes (the request form uses the same list)
      let adopted = null;
      const adopt = () => { const box = document.getElementById('bmpList'); if (box && box.parentElement !== d && d.open) { d.append(box); adopted = box; } };
      const mo = new MutationObserver(adopt); mo.observe(document.body, { childList: true });
      d.addEventListener('close', () => { mo.disconnect(); try { BMPlaces.close(); } catch (_) {} if (adopted && adopted.parentElement !== document.body) document.body.append(adopted); });
      for (const side of ['from', 'to']) {
        const inp = d.querySelector(`input[name=${side}]`);
        BMPlaces.attach(inp, { place: geo[side] && geo[side].name === inp.value ? geo[side] : null,
          onPick: pl => { geo[side] = pl; geoHint(); }, onClear: () => { geo[side] = null; geoHint(); } });
        inp.addEventListener('focus', () => setTimeout(adopt, 0));
      }
      geoHint();
    }
    d.querySelector('form').addEventListener('submit', async ev => {
      ev.preventDefault(); const fd = Object.fromEntries(new FormData(ev.target).entries());
      const btn = ev.target.querySelector('[type=submit]'); btn.disabled = true;
      if (kind === 'route') {
        const g = side => geo[side] && geo[side].name === String(fd[side] || '').trim() ? { lat: geo[side].lat, lon: geo[side].lon, name: geo[side].name, area: geo[side].area || '', kind: geo[side].kind || '' } : null;
        fd.fromGeo = g('from'); fd.toGeo = g('to'); fd.distanceKm = '';
        if (fd.fromGeo && fd.toGeo && window.BMPlaces) { btn.textContent = 'Working out the distance…'; try { const r = await BMPlaces.route(fd.fromGeo, fd.toGeo); if (r && !r.noRoad && r.km) fd.distanceKm = r.km; } catch (_) {} }
        else if (item.id && item.distanceKm && item.from === fd.from && item.to === fd.to) fd.distanceKm = item.distanceKm;
        btn.textContent = item.id ? 'Save' : 'Add';
      }
      try { await api('/api/master-data', { kind, item: { ...fd, id: item.id || '' } }); d.close(); toast((item.id ? 'Saved: ' : 'Added: ') + (kind === 'project' ? fd.projectNo : fd.from + ' → ' + fd.to)); await load(); }
      catch (e) { d.querySelector('.mdl-msg').textContent = e.message; btn.disabled = false; }
    });
    d.showModal(); d.querySelector('input')?.focus();
  }
  async function importDialog() {
    let sug;
    try { sug = await api('/api/master-data/suggestions'); } catch (e) { toast(e.message, true); return; }
    const items = [...(sug.routes || []).map(x => ({ kind: 'route', ...x })), ...(sug.projects || []).map(x => ({ kind: 'project', ...x }))];
    const d = document.createElement('dialog'); d.className = 'mdl-dialog wide';
    d.innerHTML = `<form method="dialog" class="mdl-form"><h3>Import from requests and quotations</h3>
      <p class="mdl-sub">${items.length ? 'Projects and routes already written in requests and quotations that are not in the master list yet — the most used first. Tick the ones to add.' : 'Every project and route used in requests and quotations is already in the master list.'}</p>
      ${items.length ? `<div class="mdl-imp-bar"><input type="search" data-imp-q placeholder="Filter — e.g. a town, port or project no." autocomplete="off" aria-label="Filter the list"><span class="mdl-imp-count" data-imp-count></span></div>
      <div class="mdl-imp"><label class="mdl-imp-all"><input type="checkbox" data-all> <span data-all-label>Select all shown (${items.length})</span></label><ul>${items.map((x, i) => `<li data-li="${i}"><label><input type="checkbox" data-i="${i}"> <span class="mdl-kind">${x.kind === 'route' ? 'Route' : 'Project'}</span> <b>${esc(x.kind === 'route' ? x.from + ' → ' + x.to : x.projectNo)}</b>${x.kind === 'project' && x.customer ? ' · ' + esc(x.customer) : ''} <small>used ${x.uses}×</small></label></li>`).join('')}</ul></div>` : ''}
      <p class="mdl-msg" role="alert"></p><div class="mdl-form-btns"><button type="button" class="mdl-btn" data-close>Close</button>${items.length ? '<button type="submit" class="mdl-btn primary">Add selected</button>' : ''}</div></form>`;
    document.body.appendChild(d);
    d.querySelector('[data-close]').onclick = () => d.close(); d.addEventListener('close', () => d.remove());
    // 1C52: a long list — filter it; "select all" only ticks what is shown
    const shown = () => [...d.querySelectorAll('[data-li]')].filter(li => !li.hidden);
    const count = () => { const n = d.querySelectorAll('[data-i]:checked').length, c = d.querySelector('[data-imp-count]'); if (c) c.textContent = n ? n + ' ticked' : ''; };
    d.querySelector('[data-imp-q]')?.addEventListener('input', e => {
      const q = e.target.value.trim().toLowerCase();
      d.querySelectorAll('[data-li]').forEach(li => { li.hidden = !!q && !li.textContent.toLowerCase().includes(q); });
      const all = d.querySelector('[data-all]'); if (all) all.checked = false;
      const lab = d.querySelector('[data-all-label]'); if (lab) lab.textContent = `Select all shown (${shown().length})`;
    });
    d.querySelector('[data-all]')?.addEventListener('change', e => { shown().forEach(li => { li.querySelector('[data-i]').checked = e.target.checked; }); count(); });
    d.addEventListener('change', e => { if (e.target.matches('[data-i]')) count(); });
    d.querySelector('form').addEventListener('submit', async ev => {
      ev.preventDefault(); const pick = [...d.querySelectorAll('[data-i]:checked')].map(b => items[+b.dataset.i]);
      if (!pick.length) { d.querySelector('.mdl-msg').textContent = 'Tick at least one.'; return; }
      try { const r = await api('/api/master-data/import', { items: pick }); d.close(); toast(`${r.added} added to the master list${r.skipped && r.skipped.length ? ' · ' + r.skipped.length + ' left out' : ''}`); await load(); }
      catch (e) { d.querySelector('.mdl-msg').textContent = e.message; }
    });
    d.showModal();
  }
  async function onClick(e) {
    const tab = e.target.closest('[data-mdl-tab]'); if (tab) { S.tab = tab.dataset.mdlTab; S.q = ''; paint(); return; }
    const b = e.target.closest('[data-mdl]'); if (!b || b.disabled) return;
    const a = b.dataset.mdl, id = b.dataset.id;
    const item = id ? [...S.data.projects, ...S.data.routes].find(x => x.id === id) : null;
    if (a === 'add-project') form('project'); else if (a === 'add-route') form('route');
    else if (a === 'edit' && item) form(item.kind, item);
    else if (a === 'import') importDialog();
    else if ((a === 'archive' || a === 'restore') && item) {
      if (a === 'archive' && !confirm(`Archive ${item.label || ''}? It is no longer offered in requests and quote records; older records keep it. You can restore it later.`)) return;
      b.disabled = true;
      try { await api(`/api/master-data/${encodeURIComponent(id)}/${a}`, {}); toast(a === 'archive' ? 'Archived' : 'Restored'); await load(); } catch (err) { toast(err.message, true); b.disabled = false; }
    }
  }
  // the Master List page is built by master_list.js; mount when it is there and refresh whenever the page is opened
  function start() { if (!mount()) return false; load(); return true; }
  if (!start()) { let n = 0; const iv = setInterval(() => { if (start() || ++n > 40) clearInterval(iv); }, 250); }
  new MutationObserver(() => { if (document.body.dataset.bmView === 'master' && host) load(); }).observe(document.body, { attributes: true, attributeFilter: ['data-bm-view'] });
  window.BMMasterData = { load: () => api('/api/master-data') };
})();
