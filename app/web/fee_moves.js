/* BoilerMech 1D60 (asked) . the worksheet of a job is laid out before the job is made. Where the system put one fee on two rows (or two fees on one row) the user puts it right: click
   a price, or the name of a fee, then the row it belongs to. Kept by what was moved (the line of whose quotation), not by the place of a row: a supplier ticked later changes nothing.

     BMFeeMoves.arrange(types, list, moves)   types: the rows; list: [{s: the supplier, c: the price (c.typeKey, c.quote)}]. Gives the rows as moved; each c.typeKey and c.mid is set
     BMFeeMoves.bar(M), attr(M, ...), pick(M, ...), place(M, ...)   the moving itself. M: {on, pick: null or {ids, label}, moves: [...], rows: Map}
     BMFeeMoves.sheet(lp, M, H)               the worksheet of a Local job: a row for each fee, a column for each supplier                                                              */
(function (root) {
  'use strict';
  const words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), cent = v => Math.round(v * 100) / 100;
  /** one price of one supplier: its line in the quotation; a sum of several fees has no line, its row says which */
  const idOf = (s, c, label) => { const q = c.quote || {}; return [s, q.id || '', q.lineId !== undefined && q.lineId !== '' ? q.lineId : 'K:' + words(label).toLowerCase()].join('\u00a7'); };
  function arrange(types, list, moves) {
    const R = types.map(t => ({ t, m: new Map() })), by = new Map(R.map(r => [r.t.key, r])), X = new Map();
    for (const x of list) { const r = by.get(x.c.typeKey); if (!r || x.c.rate == null) continue; const y = { s: x.s, c: x.c, id: idOf(x.s, x.c, r.t.label), r }; x.c.mid = y.id; if (!r.m.has(x.s)) r.m.set(x.s, y); X.set(y.id, y); }
    if (!(moves || []).length) return types;
    const had = new Set(R.filter(r => r.m.size)), put = (y, r) => { r.m.set(y.s, y); y.r = r; };
    for (const mv of moves) {
      const L = mv.ids.map(id => X.get(id)).filter(Boolean); if (!L.length) continue; let to = null;
      if (mv.own) { to = R.find(r => r.own === mv.own); if (!to) { const from = L[0].r; to = { t: { ...from.t, key: 'M:' + mv.own, label: mv.label, name: mv.label, rest: undefined }, m: new Map(), own: mv.own }; R.splice(R.indexOf(from) + 1, 0, to); } }
      else to = R.find(r => [...r.m.values()].some(y => mv.to.includes(y.id) && !mv.ids.includes(y.id))) || R.find(r => r.t.label === mv.label && !L.some(y => y.r === r)) || null;
      if (!to) continue;
      for (const y of L) { const from = y.r, z = to.m.get(y.s); if (from === to || z && L.length > 1) continue; from.m.delete(y.s); if (z) put(z, from); put(y, to); }      // one price onto another: they change places
    }
    const out = R.filter(r => r.m.size || !had.has(r) && !r.own); for (const r of out) for (const y of r.m.values()) y.c.typeKey = r.t.key;
    return out.map(r => r.t);
  }
  /* -- the moving -- */
  const fresh = () => ({ on: false, pick: null, moves: [], rows: new Map(), by: '' });
  /** what a row is while it is drawn: its prices, its name */
  const row = (M, key, label, cells) => { M.rows.set(key, { label, ids: cells.filter(Boolean).map(c => c.mid).filter(Boolean), cells: new Map(cells.filter(c => c && c.mid).map(c => [c.mid, c])) }); };
  const picked = (M, id) => !!(M.pick && M.pick.ids.includes(id));
  const cell = (M, c) => M && M.on && c && c.mid ? ` data-mv="${root.BMFeeMoves.esc(c.mid)}" tabindex="0" role="button" draggable="true" aria-pressed="${picked(M, c.mid)}"` : '';
  const line = (M, key) => M && M.on ? ` data-mv-row="${root.BMFeeMoves.esc(key)}"` : '';
  const name = (M, key) => M && M.on ? ` data-mv-name="${root.BMFeeMoves.esc(key)}" tabindex="0" role="button"` : '';
  const cls = (M, c) => M && M.on && c && c.mid ? ' mv-c' + (picked(M, c.mid) ? ' mv-p' : '') : '';
  function bar(M) {
    if (!M) return ''; const b = (d, t, off) => `<button type="button" data-mv-do="${d}"${off ? ' disabled' : ''}>${t}</button>`;
    if (!M.on) return `<div class="mv-bar off">${b('on', 'Same fee on two rows? Move it')}${M.moves.length ? b('undo', 'Undo the last move') : ''}</div>`;
    return `<div class="mv-bar"><span role="status">${M.pick ? `<b>${root.BMFeeMoves.esc(M.pick.label)}</b> Now click the row it belongs to.` : '<b>Click a price.</b> Or click the name of a fee, to move all its prices.'}</span>${M.pick ? b('own', 'Give it its own row') + b('drop', 'Cancel') : b('undo', 'Undo', !M.moves.length)}${b('off', 'Done')}</div>`;
  }
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  /** a click: on a price (id), on the name of a row, or anywhere in a row. Gives what to say, or '' */
  function click(M, at) {
    const R = M.rows.get(at.row); if (!R) return '';
    if (!M.pick) { const ids = at.id ? [at.id] : at.name ? R.ids : []; if (!ids.length) return ''; M.pick = { ids, from: at.row, label: at.id ? `${at.said || R.label}.` : `${R.label}.` }; return ''; }
    if (M.pick.from === at.row) { M.pick = null; return ''; }
    const ids = M.pick.ids, sup = id => id.split('\u00a7')[0], both = ids.length > 1 ? ids.filter(id => R.ids.some(x => sup(x) === sup(id))) : []; M.pick = null;
    if (ids.length > 1 && both.length === ids.length) return 'Each supplier has a price in both rows. These are two fees.';
    M.moves.push({ ids, to: R.ids.slice(), label: R.label, by: M.by }); return both.length ? 'A supplier with a price in both rows keeps both.' : '';
  }
  function act(M, d) {
    if (d === 'on') { M.on = true; M.pick = null; } else if (d === 'off') { M.on = false; M.pick = null; } else if (d === 'drop') M.pick = null; else if (d === 'undo') { M.moves.pop(); M.pick = null; }
    else if (d === 'own' && M.pick) { const R = M.rows.get(M.pick.from), c = R && R.cells.get(M.pick.ids[0]), v = words(c && c.quote && !c.quote.parts && c.quote.vehicle) || (R ? R.label : ''); M.moves.push({ ids: M.pick.ids, own: uid(), label: v || 'Fee', by: M.by }); M.pick = null; }
  }
  /* -- the worksheet of a Local job -- */
  function sheet(lp, M, H) {
    const { esc, money } = H, S = lp.suppliers.filter(s => s.cells.some(c => c.rate != null)); if (!lp.types.length || !S.length) return ''; M.rows = new Map();
    const secs = [...new Set(lp.types.map(t => t.section || ''))], order = t => secs.indexOf(t.section || ''), at = (s, t) => s.cells.find(c => c.typeKey === t.key && c.rate != null), sum = c => cent(c.rate * (Number(c.qty) || 0)), N = S.length;
    let sec = ''; const head = t => { const v = t.section || '', two = new Set(lp.types.map(x => x.section || '')).size > 1; if (!two || v === sec) return ''; sec = v; return `<tr class="mv-sec"><th scope="rowgroup" colspan="${N + 1}">${esc(v)}</th></tr>`; };
    const body = lp.types.slice().sort((a, b) => order(a) - order(b)).map(t => { const L = S.map(s => at(s, t)), P = L.filter(Boolean).map(sum), lo = P.length > 1 && P.some(v => v - Math.min(...P) > .004) ? Math.min(...P) : null; row(M, t.key, t.label, L);
      return `${head(t)}<tr${line(M, t.key)}><th scope="row"${name(M, t.key)}><b>${esc(t.name || t.label)}</b></th>${L.map((c, i) => c ? `<td class="${lo != null && Math.abs(sum(c) - lo) < .005 ? 'low' : ''}${cls(M, c)}"${cell(M, c)}><span class="lb-who">${esc(S[i].name)}</span><b>RM ${money(sum(c))}</b>${lo != null && Math.abs(sum(c) - lo) < .005 ? '<em>Lowest</em>' : ''}${Number(c.qty) !== 1 ? `<small>${esc(String(c.qty))} x RM ${money(c.rate)}</small>` : ''}</td>` : `<td class="none"><span class="lb-who">${esc(S[i].name)}</span><span>no price</span></td>`).join('')}</tr>`; }).join('');
    const tot = S.map(s => ({ v: cent(s.cells.reduce((n, c) => n + (c.rate != null ? sum(c) : 0), 0) + (s.sst || 0)), sst: cent(s.sst || 0), miss: lp.types.filter(t => !at(s, t)).length })), full = tot.filter(x => !x.miss), low = full.length > 1 && full.some(x => x.v - Math.min(...full.map(y => y.v)) > .004) ? Math.min(...full.map(x => x.v)) : null;
    return `<div class="lb mv-sheet${N > 9 ? ' lb-many' : N > 4 ? ' lb-dense' : ''}" style="--lb:${N}"><div class="lb-h"><b>The worksheet of this job</b><span>${lp.types.length} row${lp.types.length === 1 ? '' : 's'}, ${N} supplier${N === 1 ? '' : 's'}</span></div>${lp.types.length > 1 ? bar(M) : ''}
     <table class="lb-t${M.on ? ' mv-on' : ''}"><thead><tr><th scope="col">Fee</th>${S.map(s => `<th scope="col"><b lang="en">${esc(s.name)}</b></th>`).join('')}</tr></thead><tbody>${body}</tbody><tfoot><tr><th scope="row">Total</th>${tot.map((x, i) => `<td class="${low != null && !x.miss && Math.abs(x.v - low) < .005 ? 'low' : ''}"><span class="lb-who">${esc(S[i].name)}</span><b>RM ${money(x.v)}</b>${low != null && !x.miss && Math.abs(x.v - low) < .005 ? '<em>Lowest</em>' : ''}<small>${x.sst ? `incl. SST RM ${money(x.sst)}` : 'no SST'}${x.miss ? `<i>${x.miss} row${x.miss === 1 ? '' : 's'} without a price</i>` : ''}</small></td>`).join('')}</tr></tfoot></table></div>`;
  }
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  root.BMFeeMoves = { arrange, idOf, fresh, row, cell, line, name, cls, bar, click, act, sheet, esc };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMFeeMoves;
})(typeof window !== 'undefined' ? window : globalThis);
