/* 1D75 · the question before something that counts ("Approve J2701-01?", "Issue WO27-0001?", "Why is it cancelled?").
   It was the plain question of the browser: small, without the amounts, and a browser can be told not to show it any more — then
   Approve did nothing at all. Now it is a box of the system itself, in the middle of the window, as the box of "Send back" (bm_sendback.css).
     BMAsk.yes({title, rows: [[name, value]], warn, text, button, no, bad})  → Promise of true / false
     BMAsk.why({… label, hint, need, min, value})                            → Promise of the words / null */
(function () {
  'use strict';
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  /** the page the user looks at: the box stands in the middle of the window, not in the middle of a long page inside it */
  function pageOf() { try { const P = window.parent; if (P && P !== window && P.document && P.document.body) return P.document; } catch (_) { /* another site */ } return document; }
  function styled(D) { if ([...D.querySelectorAll('link[rel="stylesheet"]')].some(l => /bm_sendback\.css/.test(l.href))) return; const h = window.BM_AH && window.BM_AH['bm_sendback.css'], l = D.createElement('link'); l.rel = 'stylesheet'; l.href = new URL('bm_sendback.css?v=1D75' + (h ? '.h' + h : ''), location.href).href; D.head.append(l); }

  /** what stands in the box */
  function html(o) {
    const rows = (o.rows || []).filter(r => r && r[1] !== undefined && r[1] !== null && String(r[1]).trim() !== ''), paras = String(o.text || '').split(/\n+/).filter(Boolean);
    return `<form method="dialog" novalidate><header><h2 id="bmaT">${esc(o.title)}</h2><button type="button" class="bsb-x" data-do="no" aria-label="Close">\u2715</button></header>
      <div class="bsb-b">${rows.length ? `<dl class="bsb-d">${rows.map(r => `<div><dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd></div>`).join('')}</dl>` : ''}${o.warn ? `<p class="bsb-warn">${esc(o.warn)}</p>` : ''}${paras.map(t => `<p class="bsb-w">${esc(t)}</p>`).join('')}
      ${o.label ? `<section><h3><label for="bmaW">${esc(o.label)}</label></h3><textarea id="bmaW" rows="2" maxlength="${o.max || 500}" placeholder="${esc(o.hint || '')}">${esc(o.value || '')}</textarea></section>` : ''}</div>
      <footer><div class="bsb-s"><p class="bsb-err" role="alert" hidden></p></div><button type="button" class="bsb-btn" data-do="no">${esc(o.no || 'Cancel')}</button><button type="button" class="bsb-btn bsb-go${o.bad ? ' bad' : ''}" data-do="yes">${esc(o.button || 'OK')}</button></footer></form>`;
  }
  let LAST = null;
  function box(o) {
    return new Promise(done => {
      if (LAST) LAST(); const D = pageOf(); styled(D); const back = document.activeElement;
      const b = D.createElement('dialog'); b.id = 'bmAsk'; b.className = 'bsb ask'; b.setAttribute('aria-labelledby', 'bmaT'); b.innerHTML = html(o); D.body.append(b);
      const words = b.querySelector('#bmaW'), err = b.querySelector('.bsb-err'), fail = t => { err.textContent = t; err.hidden = !t; }, grow = () => { if (words) { words.style.height = 'auto'; words.style.height = Math.min(220, words.scrollHeight + 2) + 'px'; } };
      let over = false; const no = o.label ? null : false;
      const end = v => { if (over) return; over = true; LAST = null; window.removeEventListener('pagehide', away); if (b.open) b.close(); b.remove(); try { if (back && back.isConnected && back.focus) back.focus({ preventScroll: true }); } catch (_) { /* it went */ } done(v); }, away = () => end(no);
      LAST = away;
      const yes = () => { if (!words) return end(true); const t = words.value.trim(); if (t.length < (o.min || 1)) { fail(o.need || 'Write a few words first.'); words.focus(); return; } end(t); };
      let from = null; b.addEventListener('pointerdown', e => { from = e.target; });
      b.addEventListener('click', e => { if (e.target === b) { if (from === b) away(); return; } const d = e.target.closest('[data-do]'); if (d) d.dataset.do === 'yes' ? yes() : away(); });
      b.addEventListener('cancel', e => { e.preventDefault(); away(); });
      b.addEventListener('submit', e => e.preventDefault());
      b.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); yes(); } e.stopPropagation(); });
      if (words) words.addEventListener('input', () => { fail(''); grow(); }); window.addEventListener('pagehide', away);
      if (b.showModal) b.showModal(); else b.setAttribute('open', ''); grow();
      (words || b.querySelector(o.bad ? '.bsb-btn[data-do="no"]' : '[data-do="yes"]')).focus({ preventScroll: true });   // what cannot be undone does not stand under the Enter key
    });
  }
  const api = { html, yes: o => box({ ...o, label: '' }), why: o => box({ label: 'Reason', min: 5, need: 'Write a few words, so others understand it later.', ...o }) };
  if (typeof module === 'object' && module.exports) module.exports = api; if (typeof window !== 'undefined') window.BMAsk = api;
})();
