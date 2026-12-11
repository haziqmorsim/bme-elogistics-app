/* 1C51 · Filters in view. (1C70: a search for a route or dates shows Route · Dates · Search chips)
   A bar under the search box on Journey, Data table and Insights lists every filter that is on (search words, project,
   invoice, supplier ticks, stages turned off, dates, cost and weight ranges …) with the number of fee records left.
   Each chip removes its own filter; "Clear all" resets everything. It reads the filter controls themselves, so a filter
   set on one page is visible on the others that share it. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const anchor = document.querySelector('.workspace>section.main>.searchbar');
  if (!anchor || $('bmActiveFilters')) return;
  const VIEWS = new Set(['journey', 'table', 'insights']);
  const bar = document.createElement('div');
  bar.id = 'bmActiveFilters';
  bar.className = 'bm-active-filters';
  bar.hidden = true;
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', 'Filters in use');
  anchor.after(bar);

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const val = id => ($(id)?.value ?? '').trim();
  const optText = id => { const e = $(id); const o = e && e.selectedOptions && e.selectedOptions[0]; return o ? o.textContent.trim() : val(id); };
  const isDefault = id => { const e = $(id); if (!e) return true; const v = e.value; return v === '' || v === 'all'; };
  const money = v => 'RM ' + Number(v).toLocaleString('en-MY', { maximumFractionDigits: 2 });
  const num = v => Number(v).toLocaleString('en-MY', { maximumFractionDigits: 2 });
  const day = v => { const d = new Date(v + 'T00:00:00'); return isNaN(d) ? v : d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }); };
  const range = (a, b, f) => a && b ? `${f(a)} – ${f(b)}` : a ? `from ${f(a)}` : `up to ${f(b)}`;

  function fire(el) { if (!el) return; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }
  function clearIds(ids) {
    for (const id of ids) {
      const e = $(id); if (!e) continue;
      if (e.tagName === 'SELECT') { const o = [...e.options].find(x => x.value === 'all') || [...e.options].find(x => x.value === ''); e.value = o ? o.value : e.options[0]?.value; }
      else e.value = '';
      fire(e);
    }
  }
  function clearBoxes(group) { $(group)?.querySelectorAll('input[type=checkbox]:checked').forEach(b => { b.checked = false; fire(b); }); }
  function allStagesOn() { document.querySelectorAll('#stagePills .pill:not(.on)').forEach(p => p.click()); }

  function chips() {
    const out = [];
    const add = (key, label, value, clear) => out.push({ key, label, value, clear });
    // 1C70: a search read as a route / dates shows what was understood, one chip each (× takes out only that part)
    const P = val('search') && window.BMJourneySearch ? window.BMJourneySearch.query(val('search')) : null;
    const ORDER = { route: 0, period: 1, words: 2, ignored: 3 };   // read as it is said: the route, the dates, then the words
    const parts = P ? [...P.parts, ...((P.ignored || []).length ? [{ kind: 'ignored', label: P.ignored.join(', '), text: P.ignored.join(' ') }] : [])] : [];   // 1C71: the words no record has
    if (P) for (const part of parts.sort((a, b) => (ORDER[a.kind] ?? 3) - (ORDER[b.kind] ?? 3))) add('search-' + part.kind, part.kind === 'route' ? 'Route' : part.kind === 'period' ? 'Dates' : part.kind === 'ignored' ? 'Left out' : 'Search',
      part.kind === 'words' || part.kind === 'ignored' ? `“${part.label}”` : part.label, () => { const s = $('search'); s.value = window.BMJourneySearch.without(s.value, part); fire(s); });
    else if (val('search')) add('search', 'Search', `“${val('search')}”`, () => { const s = $('search'); s.value = ''; fire(s); });
    if (!isDefault('shipment')) add('shipment', 'Project', optText('shipment'), () => clearIds(['shipment']));
    if (val('invoiceNumberFilter')) add('invoice', 'Invoice', optText('invoiceNumberFilter'), () => clearIds(['invoiceNumberFilter']));
    if (val('costMinFilter') || val('costMaxFilter')) add('cost', 'NET per fee', range(val('costMinFilter'), val('costMaxFilter'), money), () => clearIds(['costMinFilter', 'costMaxFilter']));
    if (!isDefault('origin')) add('origin', 'From', optText('origin'), () => clearIds(['origin']));
    if (!isDefault('destination')) add('destination', 'To', optText('destination'), () => clearIds(['destination']));
    if (!isDefault('basis')) add('basis', 'Records', optText('basis'), () => clearIds(['basis']));
    if (!isDefault('service')) add('service', 'Service', optText('service'), () => clearIds(['service']));
    if (val('feeSearch')) add('fee', 'Fee', `“${val('feeSearch')}”`, () => clearIds(['feeSearch']));
    if (!isDefault('status')) add('status', 'Source', optText('status'), () => clearIds(['status']));
    if (!isDefault('bmQtyExact')) add('qty', 'Quantity', optText('bmQtyExact'), () => clearIds(['bmQtyExact']));
    if (val('bmQtyMin') || val('bmQtyMax')) add('qtyRange', 'Quantity', range(val('bmQtyMin'), val('bmQtyMax'), num), () => clearIds(['bmQtyMin', 'bmQtyMax']));
    if (!isDefault('bmChargeUom')) add('uom', 'Charge unit', optText('bmChargeUom'), () => clearIds(['bmChargeUom']));
    if (val('weightMin') || val('weightMax')) add('weight', 'Weight', range(val('weightMin'), val('weightMax'), v => num(v) + ' kg'), () => clearIds(['weightMin', 'weightMax']));
    if (val('dateFrom') || val('dateTo')) add('date', optText('dateKind') || 'Date', range(val('dateFrom'), val('dateTo'), day), () => clearIds(['dateFrom', 'dateTo']));
    for (const [group, label] of [['supplierOptions', 'Supplier'], ['containerOptions', 'Equipment'], ['bmSizeOptions', 'Size'], ['bmTonOptions', 'Tonnage']]) {
      const on = [...($(group)?.querySelectorAll('input[type=checkbox]:checked') || [])].map(b => b.value);
      if (on.length) add(group, label, on.length > 3 ? `${on.slice(0, 3).join(', ')} +${on.length - 3}` : on.join(', '), () => clearBoxes(group));
    }
    const pills = [...document.querySelectorAll('#stagePills .pill')];
    const off = pills.filter(p => !p.classList.contains('on'));
    if (pills.length && off.length) add('stages', 'Stages hidden', off.map(p => (p.textContent.match(/\d{2}/) || [''])[0]).filter(Boolean).join(', ') || String(off.length), allStagesOn);
    try { if (typeof favoritesOnly !== 'undefined' && favoritesOnly) add('fav', 'Favourites', 'only', () => $('favOnly')?.click()); } catch (e) { /* not on this build */ }
    return out;
  }

  let current = [];
  function count() {
    try { if (typeof RECORDS !== 'undefined' && typeof matches === 'function') return [RECORDS.filter(r => matches(r)).length, RECORDS.length]; } catch (e) { /* data still loading */ }
    return null;
  }
  function paint() {
    const view = document.body.dataset.bmView || (typeof ACTIVE_VIEW === 'string' ? ACTIVE_VIEW : 'journey');
    current = VIEWS.has(view) ? chips() : [];
    bar.hidden = !current.length;
    document.body.classList.toggle('bm-filters-on', !!current.length);
    if (!current.length) { bar.innerHTML = ''; return; }
    const c = count();
    bar.innerHTML = `<span class="baf-title"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4 1.5v-8z"/></svg>Filters on</span>`
      + `<span class="baf-chips">${current.map((x, i) => `<button type="button" class="baf-chip" data-baf="${i}" title="Remove this filter"><span class="baf-k">${esc(x.label)}</span><span class="baf-v">${esc(x.value)}</span><span class="baf-x" aria-hidden="true">×</span><span class="baf-sr"> — remove</span></button>`).join('')}</span>`
      + (c ? `<span class="baf-count"><b>${c[0].toLocaleString('en-MY')}</b> of ${c[1].toLocaleString('en-MY')} fee records</span>` : '')
      + `<button type="button" class="baf-clear" data-baf-clear>Clear all</button>`;
  }
  bar.addEventListener('click', e => {
    const chip = e.target.closest('[data-baf]');
    if (chip) { const x = current[+chip.dataset.baf]; if (x) { x.clear(); queue(); } return; }
    if (e.target.closest('[data-baf-clear]')) { ($('resetBtn') || $('resetTop'))?.click(); const s = $('search'); if (s && s.value) { s.value = ''; fire(s); } queue(); }
  });

  let raf = 0;
  function queue() { if (raf) return; raf = requestAnimationFrame(() => { raf = 0; paint(); }); }
  // repaint after every render of the shared records, on any filter control change and when the page changes
  if (typeof render === 'function') { const before = render; render = function () { const out = before.apply(this, arguments); queue(); return out; }; }
  document.addEventListener('input', e => { if (e.target.closest && e.target.closest('#filterPanel,.searchbar')) queue(); }, true);
  document.addEventListener('change', e => { if (e.target.closest && e.target.closest('#filterPanel,.searchbar')) queue(); }, true);
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#stagePills,.presetrow,#favOnly,#resetBtn,#resetTop,#emptyReset')) setTimeout(queue, 60); }, true);
  new MutationObserver(queue).observe(document.body, { attributes: true, attributeFilter: ['data-bm-view'] });
  window.BMActiveFilters = { refresh: paint, list: () => chips().map(x => ({ key: x.key, label: x.label, value: x.value })) };
  queue();
})();
