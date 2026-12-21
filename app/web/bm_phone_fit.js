/* BoilerMech 1C87 · phone screens fit the screen (asked: "only up and down, nothing sideways, nothing that stays put while
   the page moves"). On a phone (640 px wide or less) a table wider than its place becomes a list of small cards — each row
   a card, each cell with its column name above it — instead of a table to swipe sideways; its headings and first column
   are not pinned any more. The job worksheet has its own phone layout (quotation_workbench.js · phoneOne) and is left out,
   as is any table marked data-bm-nostack. The styles are in bm_phone_fit.css. */
(function () {
  'use strict';
  if (window.BMPhoneFit) return;
  const mq = window.matchMedia ? matchMedia('(max-width: 640px)') : { matches: false, addEventListener() {} };
  const SKIP = '.quote-grid,[data-bm-nostack],.qr-cx-t';
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim();
  // 1C90: the words of a heading with a space where one part ends and the next begins ("For this job<small>3.4 CBM</small>"
  // read "For this job3.4 CBM" on a phone card)
  const words = el => { let s = ''; for (const n of el.childNodes) s += n.nodeType === 3 ? n.nodeValue : n.nodeType === 1 ? ' ' + words(n) + ' ' : ''; return s; };
  /** the column names of a table, by column — header rows with colspans and rowspans put together ("Supplier 1 · QTY") */
  function names(t) {
    const head = t.tHead; if (!head || !head.rows.length) return [];
    const grid = [];
    [...head.rows].forEach((tr, ri) => {
      let c = 0; grid[ri] = grid[ri] || [];
      for (const th of tr.cells) {
        while (grid[ri][c] !== undefined) c++;
        const cs = th.colSpan || 1, rs = th.rowSpan || 1, txt = clean(th.getAttribute('aria-label') || words(th));
        for (let r = ri; r < ri + rs; r++) { grid[r] = grid[r] || []; for (let k = 0; k < cs; k++) grid[r][c + k] = txt; }
        c += cs;
      }
    });
    const n = Math.max(0, ...grid.map(r => r.length)), out = [];
    for (let c = 0; c < n; c++) { const parts = []; for (const r of grid) { const v = r[c]; if (v && parts[parts.length - 1] !== v) parts.push(v); } out[c] = parts.join(' · '); }
    return out;
  }
  function label(t) {
    const lab = names(t);
    for (const sec of [...t.tBodies, t.tFoot].filter(Boolean)) for (const tr of sec.rows) {
      let c = 0;
      for (const td of tr.cells) {
        const span = td.colSpan || 1, l = span > 2 ? '' : (lab[c] || '');
        if (td.getAttribute('data-bm-label') !== l) td.setAttribute('data-bm-label', l);
        c += span;
      }
    }
  }
  function wide(t) {
    if (!t.offsetWidth) return false;
    const p = t.parentElement; const room = p ? p.clientWidth : innerWidth;
    return t.offsetWidth > room + 4 || t.scrollWidth > room + 4 || t.getBoundingClientRect().right > innerWidth + 2;
  }
  function check() {
    const tables = document.querySelectorAll('table');
    for (const t of tables) {
      if (t.closest(SKIP)) continue;
      if (!mq.matches) { if (t.classList.contains('bm-stack')) { t.classList.remove('bm-stack'); const p = t.parentElement; if (p) p.classList.remove('bm-stack-wrap'); } continue; }
      if (t.classList.contains('bm-stack')) { label(t); continue; }
      if (wide(t)) { label(t); t.classList.add('bm-stack'); let p = t.parentElement;
        for (let i = 0; p && i < 3; i++, p = p.parentElement) {
          const cs = getComputedStyle(p);
          // 1C91: a drawer or a pop-up (fixed, or placed over the page with its own scrolling) keeps scrolling inside —
          // unrolling it made its lower part (the reason buttons, Approve this fee) impossible to reach on a phone
          if (cs.position === 'fixed' || (cs.position === 'absolute' && /auto|scroll/.test(cs.overflowY))) break;
          if (p.scrollWidth > p.clientWidth + 4 || /auto|scroll/.test(cs.overflowX)) p.classList.add('bm-stack-wrap');
        } }
    }
  }
  /* 1C87 (asked, phone and computer): nothing stays put while the page scrolls — every style that pins something
     (position: sticky: table headings, the first column of a wide table, section titles, bars) is answered by a later,
     equally strong rule that lets it move with the page. Drawn again when a page loads more styles. */
  let unpinKey = '';
  function unpin() {
    const sels = new Set();
    const walk = rules => { for (const r of rules) {
      if (r.cssRules && !r.selectorText) { try { walk(r.cssRules); } catch (_) { /* unreadable */ } continue; }
      if (r.selectorText && r.style && /sticky/.test(r.style.position || '')) sels.add(r.selectorText);
    } };
    for (const sh of document.styleSheets) { if (sh.ownerNode && sh.ownerNode.id === 'bmUnpin') continue; try { walk(sh.cssRules); } catch (_) { /* another site's sheet */ } }
    const key = [...sels].join('|');
    let st = document.getElementById('bmUnpin');
    if (key === unpinKey && st && st === document.head.lastElementChild) return;
    unpinKey = key;
    if (!st) { st = document.createElement('style'); st.id = 'bmUnpin'; }
    // a table cell, row or heading: back to plain (its offsets then do nothing); anything else: moves with the page but
    // stays the box its own pieces are placed in
    st.textContent = [...sels].filter(s => !s.includes('::')).map(s => `${s}{position:relative!important;top:auto!important;bottom:auto!important;left:auto!important;right:auto!important}\n:is(${s}):is(th,td,tr,thead,tbody,tfoot){position:static!important}`).join('\n');
    document.head.appendChild(st);   // last, so it answers every earlier rule of the same strength
  }
  let timer = 0, styles = true;
  const restyle = () => { styles = true; soon(); };
  const soon = () => { if (timer) return; timer = setTimeout(() => { timer = 0; if (styles) { styles = false; try { unpin(); } catch (_) { /* never break a page */ } } try { check(); } catch (_) { /* never break a page */ } }, 150); };
  const start = () => {
    soon();
    try { new MutationObserver(soon).observe(document.body, { childList: true, subtree: true }); } catch (_) { /* old browser */ }
    try { new MutationObserver(restyle).observe(document.head, { childList: true }); document.addEventListener('load', e => { if (e.target && e.target.tagName === 'LINK') restyle(); }, true); } catch (_) { /* old browser */ }
    addEventListener('resize', soon);
    try { mq.addEventListener('change', soon); } catch (_) { try { mq.addListener(soon); } catch (__) { /* old browser */ } }
    // a table shown later (a tab opened, a section unfolded) is measured too
    setInterval(() => { if (mq.matches && document.visibilityState === 'visible') soon(); }, 1500);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  window.BMPhoneFit = { check, unpin };
})();
