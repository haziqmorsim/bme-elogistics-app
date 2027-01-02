/* BoilerMech 1D85 (asked) · AI Verification: the fees of the job at the left, the fees of the invoice at the right, each beside the one it is compared with. One that
   stands beside the wrong fee is moved there with the mouse (or: click its handle, then the right fee), and the difference is worked out at once.

     BMFeeBoard.model(rec)                    {rows: [{q: a fee of the job, lines: [the fees of the invoice beside it]}], none: [those beside no fee]}, in the order of the job
     BMFeeBoard.would(rec, lineId, rowId)     the difference there would be: {diff} (null: nothing to compare with)
     BMFeeBoard.html(rec, o)                  o: {figs: Map(line id -> its figures), move: may they be moved, pick, all, only, pill, says, same, say, by}
     BMFeeBoard.attach(box, o)                the moving itself; o: {can(id), move(id, rowId), pick(id), after()}. Gives {busy()}: a fee is on its way, draw the page
                                              again after it (after() is called then)                                                                                  */
(function (root) {
  'use strict';
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = v => v === null || v === undefined || String(v).trim() === '' || !isFinite(Number(v)) ? null : Number(v), cent = v => Math.round(Number(v) * 100);
  const money = v => Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), few = v => String(Math.round(Number(v) * 1000) / 1000);
  const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  function model(rec) {
    const Q = (rec && rec.quoteFeeOptions) || [], ids = new Set(Q.map(q => q.id)), by = new Map(), none = [];
    for (const r of (rec && rec.lines) || []) { if (!r.quoteRowId || !ids.has(r.quoteRowId)) none.push(r); else { if (!by.has(r.quoteRowId)) by.set(r.quoteRowId, []); by.get(r.quoteRowId).push(r); } }
    // a price that is the sum of several fees stands there as those fees; the sum itself only when an older check was compared with it
    const rows = Q.filter(q => by.has(q.id) || !q.group && num(q.total) !== null && !by.has(String(q.id).split('~')[0])).map(q => ({ q, lines: by.get(q.id) || [] }));
    return { rows, none };
  }
  const sumOf = lines => lines.every(r => num(r.netRM) !== null) ? lines.reduce((n, r) => n + cent(r.netRM), 0) : null;
  function would(rec, lineId, rowId) {
    const r = (rec.lines || []).find(x => x.id === lineId), q = (rec.quoteFeeOptions || []).find(x => x.id === rowId); if (!r || !q || num(q.total) === null) return { diff: null };
    const others = rec.lines.filter(x => x.quoteRowId === rowId && x !== r), s = sumOf([...others, r]), n = num(r.quantity), m = num(q.qty);
    // one container of two at the price of one is no difference
    if (!others.length && s !== null && n > 0 && m > n && Math.abs(s / 100 / n - num(q.total) / m) <= .02) return { diff: 0, part: `${few(n)} of ${few(m)} ${q.uom || r.uom || ''}`.trim() };
    return { diff: s === null ? null : (s - cent(q.total)) / 100 };
  }
  /** "2 CONT × RM 2,550.00"; the rate only where it gives the amount */
  function times(n, u, total, rate) {
    const q = num(n), t = num(total); let r = num(rate); u = String(u || '').trim(); if (q === null) return ''; const head = `${few(q)}${u ? ' ' + u : ''}`; if (q === 1 || q <= 0 || t === null) return head;
    if (r === null || Math.abs(r * q - t) > .02 * Math.max(1, q)) { r = Math.round(t / q * 100) / 100; if (Math.abs(r * q - t) > .011 * q) return head; }
    return `${head} \u00d7 RM ${money(r)}`;
  }
  const gap = (diff, quoted) => diff === null ? '' : Math.abs(diff) <= .02 ? '<b class="same">Same</b>' : `<b class="${diff > 0 ? 'up' : 'down'}">${diff > 0 ? '+' : '\u2212'}RM ${money(Math.abs(diff))}</b>${quoted ? `<small>${diff > 0 ? '+' : '\u2212'}${Math.abs(diff / quoted * 100).toFixed(1)}%</small>` : ''}`;
  const GRIP = '<svg viewBox="0 0 10 16" width="10" height="16" aria-hidden="true"><path d="M2 2h.01M8 2h.01M2 8h.01M8 8h.01M2 14h.01M8 14h.01" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>';
  function chip(r, o) {
    const f = o.figs.get(r.id) || {}, [word, look] = o.pill(f), says = f.split ? '' : o.says(f), q = o.quoteOf(r), can = o.move && o.can(r), name = r.description || 'Unknown fee', same = q && r.matchBasis === 'amount' && !f.approved && !o.same(q.description, name);
    const line = [times(r.quantity, r.uom, r.netRM, num(r.exRate) === null ? r.unitPrice : null), says, same ? 'another name, the same amount' : '', q && r.matchBasis === 'manual' && r.matchedBy ? 'placed by ' + r.matchedBy : ''].filter(Boolean).join(' \u00b7 ');
    return `<div class="fb-c${o.pick === r.id ? ' on' : ''}" data-fb-line="${esc(r.id)}">${can ? `<button type="button" class="fb-grip" data-fb-pick="${esc(r.id)}" aria-pressed="${o.pick === r.id}" aria-label="Move ${esc(name)} to another fee of the job" title="Move it to another fee of the job">${GRIP}</button>` : ''}
      <button type="button" class="fb-open" data-dash-line="${esc(r.id)}"><span class="n"><b>${esc(name)}</b>${line ? `<small>${esc(line)}</small>` : ''}${f.reason && f.className !== 'matched' && !(f.part && r.reasonAuto) ? `<small class="why">Reason: ${esc(f.reason.slice(0, 140))}</small>` : ''}</span><span class="rm">${num(r.netRM) === null ? 'no amount' : 'RM ' + money(r.netRM)}</span><span class="bm-dash-fee-status bm-dash-${look}">${esc(word)}</span><i aria-hidden="true">\u203a</i></button></div>`;
  }
  /** the one fee of the job it may be: another name for the same work, or another size. The person is asked, nothing is done by itself */
  const ask = (r, o) => r.maybe && o.move && o.can(r) ? `<p class="fb-ask"><span>Is it <b>${esc(r.maybe.description)}</b> of the job?</span><button type="button" class="ghost" data-fb-yes="${esc(r.maybe.id)}" data-fb-for="${esc(r.id)}">Yes, compare them</button></p>` : '';
  function html(rec, o) {
    const M = model(rec), Q = new Map((rec.quoteFeeOptions || []).map(q => [q.id, q])), only = o.only || null, show = r => !only || only.has(r.id), seen = new Map();
    for (const { q } of M.rows) { const k = String(q.description || '').toLowerCase(); seen.set(k, (seen.get(k) || 0) + 1); }
    const P = { ...o, quoteOf: r => Q.get(r.quoteRowId) || null }, empty = M.rows.filter(x => !x.lines.length), fold = !o.all && !M.none.length && empty.length > 4;
    const jobRow = ({ q, lines }) => {
      const L = lines.filter(show); if (!L.length && (only || lines.length || fold)) return '';
      const F = L.map(r => o.figs.get(r.id) || {}), total = num(q.total), parts = lines.length && F.length === lines.length && F.every(f => f.part), s = lines.length ? sumOf(lines) : null, quoted = parts ? F.reduce((n, f) => n + cent(f.quote), 0) : total === null ? null : cent(total), diff = s === null || quoted === null ? null : (s - quoted) / 100;
      const some = parts && Math.abs(quoted - cent(total)) > 2;      // a part of what was quoted; the rows of both containers together are all of it
      const where = seen.get(String(q.description || '').toLowerCase()) > 1 ? q.section : '', covers = (q.includes || []).length ? 'covers ' + q.includes.slice(0, 6).join(', ') : '';
      const small = [times(q.qty, q.uom, q.total, q.rate), where, covers].filter(Boolean).join(' \u00b7 ');
      return `<div class="fb-r${lines.length ? '' : ' fb-free'}" data-fb-row="${esc(q.id)}"${o.pick ? ' tabindex="0" role="button"' : ''}><div class="fb-q"><span class="n"><b>${esc(q.description || 'Fee')}</b>${small ? `<small>${esc(small)}</small>` : ''}</span><span class="rm">${total === null ? 'no price' : 'RM ' + money(total)}</span></div>
      <div class="fb-i">${L.length ? L.map(r => chip(r, P)).join('') : '<span class="fb-no">not on this invoice</span>'}</div><div class="fb-d">${!lines.length ? '' : diff === null ? '<small>nothing to compare</small>' : covers && diff < -.02 ? `<small>RM ${money(s / 100)} of it on this invoice</small>` : (some && Math.abs(diff) <= .02 ? '<b class="same">Same rate</b>' : gap(diff, quoted / 100)) + (some ? `<small>${Math.abs(diff) <= .02 ? '' : 'for '}${esc(lines.length === 1 ? F[0].part : lines.length + ' together')}</small>` : lines.length > 1 ? `<small>${lines.length} together${Math.abs(diff) <= .02 ? '' : `: <span class="nb">RM ${money(s / 100)}</span>`}</small>` : '')}</div></div>`;
    };
    const none = M.none.filter(show), noneSum = none.length ? sumOf(none) : null, canMove = o.move && (rec.lines || []).some(o.can);
    const loose = none.length || canMove ? `<div class="fb-r fb-none${none.length ? '' : ' fb-away'}" data-fb-row=""${o.pick ? ' tabindex="0" role="button"' : ''}><div class="fb-q"><span class="n"><b>Not in the job</b>${none.length && canMove ? '<small>Is it one of the fees below? Drag it there.</small>' : none.length ? '' : '<small>Put it here when the job has no such fee.</small>'}</span></div><div class="fb-i">${none.map(r => chip(r, P) + ask(r, o)).join('')}</div><div class="fb-d">${noneSum ? `<b class="up">${noneSum > 0 ? '+' : '\u2212'}RM ${money(Math.abs(noneSum) / 100)}</b><small>not quoted</small>` : ''}</div></div>` : '';
    const body = M.rows.map(jobRow).join('');
    return `<section class="fb${canMove ? ' fb-can' : ''}${o.pick ? ' fb-picking' : ''}" aria-label="The fees of the job beside the fees of the invoice">${o.say || ''}
      <div class="fb-h" aria-hidden="true"><span>Job ${esc(rec.quotationNumber || '')}</span><span>Invoice ${esc(rec.invoiceRef || '')}</span><span>Difference</span></div>
      ${none.length ? loose : ''}${body}${none.length ? '' : loose}${!only && empty.length > 4 && !M.none.length ? `<p class="fb-more"><button type="button" class="vx-linkbtn" data-fb-all="${o.all ? '' : '1'}">${o.all ? 'Hide the fees of the job that are not on this invoice' : `${many(empty.length, 'fee')} of the job ${empty.length === 1 ? 'is' : 'are'} not on this invoice. Show them`}</button></p>` : ''}</section>`;
  }

  /* ── the moving ── */
  function attach(box, o) {
    let D = null, quiet = 0;
    const rowAt = (x, y) => { const e = box.ownerDocument.elementFromPoint(x, y), r = e && e.closest && e.closest('[data-fb-row]'); return r && box.contains(r) ? r : null; };
    const leave = () => { if (D && D.over) { D.over.classList.remove('fb-over'); const d = D.over.querySelector('.fb-d'); if (d && D.was !== undefined) d.innerHTML = D.was; D.over = null; D.was = undefined; } };
    const over = r => { if (r === D.over) return; leave(); if (!r || r === D.from) return; D.over = r; r.classList.add('fb-over'); const d = r.querySelector('.fb-d'), id = r.dataset.fbRow; if (d) { D.was = d.innerHTML; if (id) { const w = would(o.rec(), D.id, id); d.innerHTML = (w.part ? `<b class="same">Same rate</b><small>${esc(w.part)}</small>` : gap(w.diff, num(((o.rec().quoteFeeOptions || []).find(q => q.id === id) || {}).total))); } else d.innerHTML = '<small>not quoted</small>'; } };
    const place = () => { D.ghost.style.transform = `translate(${Math.round(D.x - D.dx)}px,${Math.round(D.y - D.dy)}px)`; };
    function begin() {
      const c = D.chip, b = c.getBoundingClientRect(), g = c.cloneNode(true); D.dx = D.x0 - b.left; D.dy = D.y0 - b.top; g.className = 'fb-c fb-ghost'; g.style.width = b.width + 'px'; g.removeAttribute('data-fb-line'); g.querySelectorAll('button').forEach(x => { x.tabIndex = -1; });
      box.ownerDocument.body.append(g); D.ghost = g; D.on = true; D.from = c.closest('[data-fb-row]'); c.classList.add('fb-gone'); const s = c.closest('.fb'); if (s) s.classList.add('fb-moving'); D.sheet = s;
      // near the edge of the window the page goes on by itself
      D.roll = setInterval(() => { const w = root.innerHeight, e = 70, step = D.y < e ? -Math.ceil((e - D.y) / 5) : D.y > w - e ? Math.ceil((D.y - w + e) / 5) : 0; if (!step) return; const was = root.scrollY; root.scrollBy(0, step); if (root.scrollY === was) { try { if (root.parent !== root) root.parent.scrollBy(0, step); } catch (_) { /* another page around it */ } } over(rowAt(D.x, D.y)); }, 16);
    }
    function end(drop) {
      if (!D) return; const X = D, r = X.on ? rowAt(X.x, X.y) : null; if (X.roll) clearInterval(X.roll); leave(); if (X.ghost) X.ghost.remove(); X.chip.classList.remove('fb-gone'); if (X.sheet) X.sheet.classList.remove('fb-moving'); D = null;
      if (X.on) { quiet = Date.now(); if (drop && r && r !== X.from) o.move(X.id, r.dataset.fbRow); else if (o.after) o.after(); }
    }
    box.addEventListener('pointerdown', e => {
      if (e.button || D) return; const c = e.target.closest && e.target.closest('.fb-c[data-fb-line]'); if (!c || !box.contains(c) || !o.can(c.dataset.fbLine)) return;
      const grip = !!e.target.closest('.fb-grip'); if (e.pointerType !== 'mouse' && !grip) return;      // on a screen that is touched the page is scrolled over the fees: only the handle moves one
      D = { id: c.dataset.fbLine, chip: c, x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY, p: e.pointerId, on: false };
    });
    const doc = box.ownerDocument;
    doc.addEventListener('pointermove', e => { if (!D || e.pointerId !== D.p) return; if (e.pointerType === 'mouse' && !(e.buttons & 1)) { end(false); return; } D.x = e.clientX; D.y = e.clientY; if (!D.on) { if (Math.hypot(D.x - D.x0, D.y - D.y0) < 6) return; if (!D.chip.isConnected) { D = null; return; } begin(); } e.preventDefault(); place(); over(rowAt(D.x, D.y)); }, { passive: false });
    doc.addEventListener('pointerup', e => { if (D && e.pointerId === D.p) { D.x = e.clientX; D.y = e.clientY; end(true); } });
    doc.addEventListener('pointercancel', () => end(false));
    doc.addEventListener('keydown', e => { if (e.key === 'Escape' && D) { e.preventDefault(); e.stopPropagation(); end(false); } }, true);
    box.addEventListener('dragstart', e => { if (e.target.closest && e.target.closest('.fb-c')) e.preventDefault(); });
    // the click that ends a move opens nothing
    box.addEventListener('click', e => { if (quiet && Date.now() - quiet < 350 && e.target.closest && e.target.closest('.fb')) { quiet = 0; e.preventDefault(); e.stopPropagation(); } }, true);
    box.addEventListener('click', e => {
      const t = e.target.closest && e.target.closest('[data-fb-pick],[data-fb-row]'); if (!t || !box.contains(t)) return; const now = o.picked();
      if (t.dataset.fbPick) { e.stopPropagation(); o.pick(t.dataset.fbPick === now ? null : t.dataset.fbPick); return; }
      if (!now) return; e.preventDefault(); e.stopPropagation(); const cur = (o.rec().lines || []).find(r => r.id === now), ids = new Set((o.rec().quoteFeeOptions || []).map(q => q.id)), at = cur && ids.has(cur.quoteRowId) ? cur.quoteRowId : ''; if (at === t.dataset.fbRow) o.pick(null); else o.move(now, t.dataset.fbRow);
    }, true);
    box.addEventListener('keydown', e => { const now = o.picked(); if (!now) return; if (e.key === 'Escape') { e.preventDefault(); o.pick(null); return; } if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[data-fb-row]')) { e.preventDefault(); o.move(now, e.target.dataset.fbRow); } });
    return { busy: () => !!(D && D.on) };
  }
  root.BMFeeBoard = { model, would, html, attach, times };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMFeeBoard;
})(typeof window !== 'undefined' ? window : globalThis);
