/* BoilerMech 1C85 — a supplier's new quotation against the one it replaces, rate by rate (Quote records and Lorry Quotes).
   The same vehicle is found under another spelling ("20T 40ft flatbed" is the "20T 40ft" of before — BMLorry reads it), a
   rate is compared only with a rate of the same unit (and, for a rate card, the same route). Each new rate gets the old
   one beside it: went up (dearer — red), went down (cheaper — green), unchanged, new; what the old quotation had and the
   new one leaves out is listed too. The server keeps the same comparison with the history (backend/quote_changes.py).
     BMQuoteDiff.diff(oldLines, newLines, {type, rate, unit, route}) → [{type, unit, route, old, new, diff, pct, dir, i, j}]
     BMQuoteDiff.summary(changes) → {up, down, same, new, gone, avg}
     BMQuoteDiff.chips(summary) · cell(change, cur) — drawn the same way on both pages */
(function () {
  'use strict';
  if (window.BMQuoteDiff) return;
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const norm = s => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const L = () => window.BMLorry;
  const parse = t => { try { return L() ? L().parse(String(t || '')) : null; } catch (_) { return null; } };
  const key = t => { const p = parse(t); return p && p.known ? 'V:' + norm(p.label) : 'T:' + norm(t); };
  const num = v => { const x = parseFloat(String(v == null ? '' : v).replace(/,/g, '').replace(/^(RM|MYR)\s*/i, '')); return x > 0 ? x : null; };
  const money = v => Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function diff(old, neu, o) {
    o = o || {}; const T = o.type || 'type', R = o.rate || 'rate', U = o.unit || 'uom', RT = o.route || null;
    old = (old || []).filter(Boolean); neu = (neu || []).filter(Boolean);
    const unit = x => norm(x[U] || 'TRIP'), rk = x => RT ? norm(RT(x)) : '';
    const used = new Set(), pair = new Map(); const sec = x => norm(x.section);   // 1C85: a fee under its heading
    // 1D22: a 40HC's freight is not compared with a 20ft's, nor a 10-tonne lorry with a 40ft trailer (as backend/quote_loads.py same_size)
    const QC = T === 'type' && window.BMQuoteCalc && window.BMQuoteCalc.sameSize ? window.BMQuoteCalc : null, fits = (a, b) => !QC || QC.sameSize(a, b);
    for (const same of [true, false]) neu.forEach((n, i) => { if (pair.has(i) || !String(n[T] || '').trim()) return; const k = key(n[T]);
      const j = old.findIndex((x, oi) => !used.has(oi) && key(x[T]) === k && unit(x) === unit(n) && rk(x) === rk(n) && (!same || sec(x) === sec(n)) && fits(n, x)); if (j >= 0) { used.add(j); pair.set(i, j); } });
    // the closest size of the same kind ("20T 40ft flatbed" for "20T 40ft"), when the words differ
    neu.forEach((n, i) => { if (pair.has(i) || !String(n[T] || '').trim()) return; const a = parse(n[T]); if (!a || !a.known) return; let best = null;
      old.forEach((x, oi) => { if (used.has(oi) || unit(x) !== unit(n) || rk(x) !== rk(n)) return; const b = parse(x[T]); if (!b || !b.known) return;
        let f = 0; try { const r = L().fit(a, b); f = Number(r && typeof r === 'object' ? r.score : r) || 0; } catch (_) { f = 0; }
        if (f >= 70 && (!best || f > best.f)) best = { oi, f }; });
      if (best) { used.add(best.oi); pair.set(i, best.oi); } });
    // then the same kind of fee in the same unit ("Option 1: transport - normal lorry" is the "Transportation - normal lorry")
    const fam = t => { try { return window.BMQuoteAligner ? window.BMQuoteAligner.family(t) : ''; } catch (_) { return ''; } };
    neu.forEach((n, i) => { if (pair.has(i)) return; const f = fam(n[T]); if (!f) return;
      let j = old.findIndex((x, oi) => !used.has(oi) && fam(x[T]) === f && unit(x) === unit(n) && rk(x) === rk(n) && sec(x) === sec(n) && fits(n, x));
      if (j < 0) j = old.findIndex((x, oi) => !used.has(oi) && fam(x[T]) === f && unit(x) === unit(n) && rk(x) === rk(n) && fits(n, x)); if (j >= 0) { used.add(j); pair.set(i, j); } });
    // 1D27: USD 100 is not "cheaper" than RM 440: a price in another currency says which, and is only compared with one in the same
    const cu = x => T === 'type' ? String(x.currency || 'MYR').toUpperCase() : 'MYR', tag = (k, x) => cu(x) === 'MYR' ? {} : { [k]: cu(x) };
    const out = neu.map((n, i) => { const nv = num(n[R]), j = pair.get(i), base = { type: n[T], unit: n[U] || 'TRIP', route: RT ? RT(n) : '', section: n.section || '', i, ...tag('newCur', n) };
      if (j == null) return { ...base, old: null, new: nv, diff: null, pct: null, dir: String(n[T] || '').trim() ? (nv == null ? 'blank' : 'new') : 'blank' };
      const ov = num(old[j][R]), d = nv != null && ov != null && cu(old[j]) === cu(n) ? Math.round((nv - ov) * 100) / 100 : null, pct = d != null && ov ? Math.round(d / ov * 1000) / 10 : null;
      return { ...base, ...tag('oldCur', old[j]), oldType: old[j][T], j, old: ov, new: nv, diff: d, pct, dir: d == null ? (nv == null && ov == null ? 'same' : 'other') : Math.abs(d) < 0.005 ? 'same' : d > 0 ? 'up' : 'down' }; });
    old.forEach((x, oi) => { if (!used.has(oi)) out.push({ type: x[T], unit: x[U] || 'TRIP', route: RT ? RT(x) : '', section: x.section || '', j: oi, ...tag('oldCur', x), old: num(x[R]), new: null, diff: null, pct: null, dir: 'gone' }); });
    return out;
  }
  function summary(c) {
    const n = k => c.filter(x => x.dir === k).length; const p = c.filter(x => x.pct != null).map(x => x.pct);
    return { up: n('up'), down: n('down'), same: n('same'), new: n('new'), gone: n('gone'), other: n('other'), avg: p.length ? Math.round(p.reduce((a, b) => a + b, 0) / p.length * 10) / 10 : null };
  }
  function chips(s) {
    const c = (k, t) => `<span class="qd-chip ${k}">${t}</span>`;
    return `<span class="qd-chips" role="status">${[s.up ? c('up', `▲ ${s.up} up`) : '', s.down ? c('down', `▼ ${s.down} down`) : '', s.same ? c('same', `= ${s.same} unchanged`) : '',
      s.new ? c('new', `+ ${s.new} new`) : '', s.gone ? c('gone', `− ${s.gone} left out`) : '', s.other ? c('new', `${s.other} changed terms`) : '',
      s.avg != null && s.avg !== 0 ? c(s.avg > 0 ? 'up' : 'down', `average ${s.avg > 0 ? '+' : ''}${s.avg} %`) : ''].join('') || c('same', 'No rate to compare yet')}</span>`;
  }
  /** one change in a table cell: "▲ +RM 150.00 · +8.3 %" */
  function cell(x, cur) {
    cur = x.newCur || x.oldCur || cur;
    if (x.dir === 'other' && x.old != null && x.new != null) return `<span class="qd new">now in ${esc(x.newCur || 'RM')}</span>`;
    const rm = v => (cur && cur !== 'MYR' && cur !== 'RM' ? cur + ' ' : 'RM ') + money(v);
    if (x.dir === 'up') return `<span class="qd up" title="Dearer than before">▲ +${esc(rm(x.diff))}<b>+${x.pct} %</b></span>`;
    if (x.dir === 'down') return `<span class="qd down" title="Cheaper than before">▼ −${esc(rm(-x.diff))}<b>${x.pct} %</b></span>`;
    if (x.dir === 'same') return '<span class="qd same">= unchanged</span>';
    if (x.dir === 'new') return '<span class="qd new">+ new rate</span>';
    if (x.dir === 'gone') return '<span class="qd gone">− left out</span>';
    if (x.dir === 'other') return `<span class="qd new" title="A rate on one side only — to be advised, at cost or if incurred">${x.new == null ? 'now no fixed rate' : 'now a fixed rate'}</span>`;
    return '';
  }
  // the colours: dearer is red, cheaper is green (it is the company paying)
  const css = document.createElement('style');
  css.textContent = '.qd-chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}.qd-chip{display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:800;line-height:1.4}'
    + '.qd-chip.up{background:#ffe4e6;color:#be123c}.qd-chip.down{background:#dcfce7;color:#047857}.qd-chip.same{background:#e2e8f0;color:#334155}.qd-chip.new{background:#dbeafe;color:#1d4ed8}.qd-chip.gone{background:#fef3c7;color:#92400e}'
    + 'html[data-theme="dark"] .qd-chip.up{background:rgba(244,63,94,.18);color:#fda4af}html[data-theme="dark"] .qd-chip.down{background:rgba(16,185,129,.18);color:#6ee7b7}html[data-theme="dark"] .qd-chip.same{background:rgba(148,163,184,.18);color:#cbd5e1}'
    + 'html[data-theme="dark"] .qd-chip.new{background:rgba(59,130,246,.2);color:#93c5fd}html[data-theme="dark"] .qd-chip.gone{background:rgba(251,191,36,.16);color:#fcd34d}'
    + '.qd{display:inline-flex;flex-wrap:wrap;align-items:baseline;gap:2px 6px;font-size:12px;font-weight:800;white-space:nowrap}.qd b{font-weight:800}.qd.up{color:#be123c}.qd.down{color:#047857}.qd.same{color:#64748b;font-weight:600}.qd.new{color:#1d4ed8}.qd.gone{color:#92400e}'
    + 'html[data-theme="dark"] .qd.up{color:#fb7185}html[data-theme="dark"] .qd.down{color:#34d399}html[data-theme="dark"] .qd.same{color:#94a3b8}html[data-theme="dark"] .qd.new{color:#93c5fd}html[data-theme="dark"] .qd.gone{color:#fcd34d}';
  document.head.appendChild(css);
  window.BMQuoteDiff = { diff, summary, chips, cell, key, num };
})();
