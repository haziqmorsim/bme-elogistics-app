/* BoilerMech 1D48 (asked) · the quotations of an export or import job, side by side in Start a job: a column for each supplier, a line for each fee, just as they go
   into the job. The suppliers ticked are in the job; there is no other button to press. (A job by road has lorry_board.js.)

     BMQuoteBoard.html(P, H)   P: {W, C} of BMJobLorryPick.preview(ids): the quotations and the rows and prices they give the job
                               H: {esc, money, on(id), able: how many are ticked, max, title, sub, own, bars, by: 'kind' or 'fee', open: Set of rows opened, doc(r), when(r), ended(r), note} */
(function (root) {
  'use strict';
  const words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), cent = v => Math.round(v * 100) / 100, count = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const plain = v => words(v).toLowerCase().replace(/[^a-z0-9]/g, '');
  const amountOf = c => c && c.rate != null ? cent(c.rate * (Number(c.qty) || 0)) : null;
  /** the lowest of some amounts, null when there is one only or all are the same */
  const lowest = L => { const A = L.filter(v => v > 0); if (A.length < 2) return null; const lo = Math.min(...A); return A.some(v => v - lo > .004) ? lo : null; };
  function html(P, H) {
    const { esc, money } = H, W = P.W.slice().sort((a, b) => a.off - b.off), C = P.C, C0 = root.BMQuoteCalc, N = W.length, n = W.filter(w => H.on(w.r.id)).length, load = k => C0 ? C0.loadName(k) : k;
    const M = H.mv, MV = M && root.BMFeeMoves; if (MV) M.rows = new Map();
    const short = w => w.off || !(w.e.total > 0), full = W.filter(w => H.on(w.r.id) && !short(w) && !(w.gap || []).length && !(w.lacks || []).length && !(w.short || []).length), low = lowest(full.map(w => w.e.total));
    const head = w => { const r = w.r, on = H.on(r.id); return `<th scope="col" class="${on || !n && !w.off ? '' : 'off'}"><label><input type="checkbox" data-qb-on="${esc(r.id)}"${on ? ' checked' : ''}${w.off ? ` disabled title="No price for ${esc(load(H.load))}"` : ''} aria-label="Use the quotation of ${esc(r.supplier)}"><b lang="en">${esc(r.supplier)}</b></label><small><button type="button" class="lb-a" data-lb-open="${esc(r.id)}">${esc(r.recordNo || 'Open')}</button>${H.doc && H.doc(r) ? ` ${H.doc(r)}` : ''}<i${H.ended && H.ended(r) ? ' class="end"' : ''}>${esc(H.when ? H.when(r) : '')}</i>${H.say && H.say(r) ? `<i>${esc(H.say(r))}</i>` : ''}</small><em class="qb-in${on ? ' yes' : ''}">${on ? 'In this job' : 'Not in this job'}</em></th>`; };
    const who = w => `<span class="lb-who">${esc(w.r.supplier)}</span>`, off = w => H.on(w.r.id) || !n && !w.off ? '' : ' off';      // nothing ticked yet: the prices to choose from are as clear as any
    const row = t => {
      const L = W.map(w => w.off ? null : C.cells.get(w.r.id + '|' + t.key)), lo = t.rest ? null : lowest(L.map((c, i) => H.on(W[i].r.id) ? amountOf(c) : null)), parts = L.some(c => c && c.quote && c.quote.parts && c.quote.parts.length), open = parts && H.open.has(t.key), most = parts ? Math.max(...L.map(c => c && c.quote && c.quote.parts ? c.quote.parts.length : 0)) : 0;
      if (MV) MV.row(M, t.key, t.label, L);
      return `<tr${MV ? MV.line(M, t.key) : ''}><th scope="row"${MV ? MV.name(M, t.key) : ''}><b>${esc(t.label)}</b>${parts ? `<button type="button" class="lb-a qb-more" data-qb-row="${esc(t.key)}" aria-expanded="${open}">${open ? 'Hide the fees' : most === 1 ? 'Show the fee' : 'Show the fees'}</button>` : ''}</th>${W.map((w, i) => {
        const c = L[i], v = amountOf(c); if (v == null) return `<td class="none${off(w)}">${who(w)}<span>${short(w) ? '\u2014' : (C.gap && C.gap.get(w.r.id) || []).includes(t.fkind) || C.openKeys && C.openKeys.has(w.r.id) && C.openKeys.get(w.r.id).has(t.key) ? 'no price yet' : 'not charged'}</span></td>`;
        const q = Number(c.qty) || 0, said = words(c.quote && c.quote.vehicle), P0 = c.quote && c.quote.parts || [], best = lo != null && H.on(w.r.id) && Math.abs(v - lo) < .005;
        return `<td class="${best ? 'low' : ''}${off(w)}${MV ? MV.cls(M, c) : ''}"${MV ? MV.cell(M, c) : ''}>${who(w)}<b>RM ${money(v)}</b>${best ? '<em>Lowest</em>' : ''}${P0.length ? open ? `<ul>${P0.map(p => `<li><span>${esc(p.d)}</span> <span class="nb">${money(p.a)}</span></li>`).join('')}</ul>` : `<small>${count(P0.length, 'fee')}</small>` : `<small>${q !== 1 ? `${esc(String(cent(q)))} x RM ${money(c.rate)}` : ''}${said && plain(said) !== plain(t.label) ? `${q !== 1 ? ', ' : ''}${esc(said)}` : ''}</small>`}</td>`;
      }).join('')}</tr>`;
    };
    const cut = W.some(w => C.disc && C.disc.get(w.r.id)) ? `<tr><th scope="row"><b>Discount</b></th>${W.map(w => { const d = C.disc.get(w.r.id); return d ? `<td class="${off(w)}">${who(w)}<b>\u2212 RM ${money(d.amount)}</b></td>` : `<td class="none${off(w)}">${who(w)}<span>none</span></td>`; }).join('')}</tr>` : '';
    const total = w => { if (w.off) return `<td class="none${off(w)}">${who(w)}<span>no price for ${esc(load(H.load))}</span></td>`; if (!(w.e.total > 0)) return `<td class="none${off(w)}">${who(w)}<span>${(w.ask || []).length ? `needs the ${esc(w.ask.join(', '))} rate` : 'to be advised'}</span></td>`;
      const best = low != null && full.includes(w) && Math.abs(w.e.total - low) < .005, gap = (w.gap || []).map(k => ((C0 && C0.BUCKETS || []).find(b => b[0] === k) || ['', k])[1]);
      return `<td class="${best ? 'low' : ''}${off(w)}">${who(w)}<b>RM ${money(w.e.total)}</b>${best ? '<em>Lowest</em>' : ''}<small>${w.e.sst ? `incl. SST RM ${money(w.e.sst)}` : 'no SST'}${gap.length ? `<i>no price for ${esc(gap.join(', '))}</i>` : ''}${(w.short || []).length ? `<i>no price for ${esc(w.short.join(', '))}</i>` : ''}${(w.lacks || []).length ? `<i>no price for ${esc(w.lacks.map(load).join(', '))}</i>` : ''}</small></td>`; };
    const later = W.filter(w => w.open), ask = !n && H.note ? '' : !n ? `<p class="lb-ask" role="status">Tick the quotations this job uses.${H.sub ? ` ${esc(H.sub)}` : ''}</p>` : `<p class="lb-ask qb-ok" role="status">${count(n, 'quotation')} ${n === 1 ? 'goes' : 'go'} into this job.${n < N && n >= H.max ? ` A job compares up to ${H.max} suppliers.` : N > 1 && n > 1 ? ' Untick one you do not want.' : ''}</p>`;
    return `<div class="lb qb${N > 9 ? ' lb-many' : N > 4 ? ' lb-dense' : ''}" style="--lb:${N}"><div class="lb-h"><b>${esc(H.title)}</b><span class="qb-by" role="group" aria-label="One row in the job for">${[['kind', 'By kind of fee'], ['fee', 'Every fee']].map(([k, l]) => `<button type="button" data-lqp-wby="${k}" aria-pressed="${H.by === k}">${l}</button>`).join('')}</span></div>${H.note ? `<p class="lb-ask lb-end" role="status">${esc(H.note)}</p>` : ''}<div class="qb-line">${ask}${MV && C.types.length > 1 ? MV.bar(M) : ''}${H.bars ? `<div class="lqp qb-bars">${H.bars}</div>` : ''}</div>
     <table class="lb-t${MV && M.on ? ' mv-on' : ''}"><thead><tr><th scope="col">Fee</th>${W.map(head).join('')}</tr></thead><tbody>${C.types.filter(t => W.some(w => !w.off && C.cells.has(w.r.id + '|' + t.key))).map(row).join('')}${cut}</tbody><tfoot><tr><th scope="row">Total<small>${esc(H.what || '')}</small></th>${W.map(total).join('')}</tr></tfoot></table>
     ${later.length ? `<p class="lb-x"><b>Only if it happens</b> ${later.map(w => `${esc(w.r.supplier)}: ${count(w.open, 'fee')}`).join('; ')}. Not in the total.</p>` : ''}</div>`;
  }
  root.BMQuoteBoard = { html, amountOf };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteBoard;
})(typeof window !== 'undefined' ? window : globalThis);
