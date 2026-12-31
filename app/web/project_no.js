/* 1D44 (asked) · one project number, however it is typed: pb0958, PB 0958, PB-0958 and PB0958 are one project, in Quote Data and in the jobs.
   Typing a part of it ("095") lists the projects with it, how many quotations and jobs each has, and the one meant is chosen.

     BMProject.key(v)       'PB0958' (what it is compared by; several in one field: 'PB0923&PB0924'), '' for nothing
     BMProject.keys(v)      ['PB0923', 'PB0924'] for "PB0923 & 0924"
     BMProject.same(a, b)   have they a number in common
     BMProject.shown(v)     as it is written: 'PB0958'
     BMProject.suggest(text, list, n)    the projects that fit, the surest first; list: [{k, no, quotes, valid, jobs, route}], the newest first
     BMProject.attach(input, {say, quotes})   the list under a field, the number written one way, and a line that says what is known of it; quotes: true: only what is in
                                              Quote Data counts, a project that has only jobs is not listed (1D63, asked: Start a job)
   backend/project_no.py has the same rules. */
(function (root) {
  'use strict';
  const up = v => String(v == null ? '' : v).toUpperCase().replace(/[\u2010-\u2015]/g, '-').replace(/\s*-\s*COPY\s*\d*$/, '').replace(/\bP\s?[./]\s?O\b\.?(?=[\s:#\d])/g, 'PO').replace(/\bPO\s*(?:NUMBER|NUM|NO)\b\s*[.:#]*\s*(?=[A-Z0-9])/g, 'PO ').replace(/\bP\.\s?B\.?(?=\s*\d)/g, 'PB').replace(/\b(PB|ST|MP|HD)[\s._-]*O(?=\d{3}(?!\d))/g, '$10').trim();
  const ONE = /^([A-Z]{1,5})[\s._-]*(\d{2,}[A-Z]?)$/, TAIL = /^\d{1,}[A-Z]?$/;
  // 1D45: words beside the number do not make another project: "P-2601 Example Mill", "Project No. PB0958 (boiler 2)", "Example Mill PB0958"
  const LEAD = /^(?:(?:PROJECT|PROJ|PJ|JOB|REF|ORDER)?\s*(?:NUMBER|NUM|NO)?\s*[.:#]*\s*)([A-Z]{1,5})[\s._-]*(\d{3,}[A-Z]?)(?=$|[^A-Z0-9/-]|-(?!\d))/, INNER = /(?:^|[^A-Z0-9/-])(?:([A-Z]{1,5})-?|(PB|MP|PO)\s)(\d{4,}[A-Z]?)(?=$|[^A-Z0-9/-]|-(?!\d))/, LONG = /^(\d{6,})(?=[^A-Z0-9/-])/;
  const NOT = /^(NO|NUM|JOB|REF|REV|LOT|UNIT|TEL|HP|KG|CBM|RM)$/;
  const code = p => { let m = LEAD.exec(p); if (m && !NOT.test(m[1])) return m[1] + m[2]; m = INNER.exec(p); if (m && !NOT.test(m[1])) return (m[1] || m[2]) + m[3]; m = LONG.exec(p); return m ? m[1] : ''; };
  function pieces(v) {
    const out = []; let head = '', wide = 0;
    for (const raw of up(v).split(/\s*[,&;+\n]\s*|(?<=\d[A-Z]?)\s+AND\s+(?=[A-Z0-9])/)) {
      const bits = raw.split('/').map(x => x.trim()), list = bits.length > 1 && ONE.test(bits[0]) && bits.slice(1).every(b => ONE.test(b) || TAIL.test(b) && b.length <= 4) ? bits : [raw.trim()];   // "PB0923/24" is two; "PO/2026/0123" is one
      for (const p of list) {
        if (!p) continue; const m = ONE.exec(p);
        if (m) { head = m[1]; wide = m[2].length; out.push(m[1] + m[2]); continue; }
        const last = out.length ? ONE.exec(out[out.length - 1]) : null;
        if (TAIL.test(p) && last && p.length <= wide) { out.push(head + last[2].slice(0, last[2].length - p.length) + p); continue; }      // "PB0923 & 0924", "PB0923/24"
        out.push(p.replace(/\s+/g, ' '));
      }
    }
    return out;
  }
  const tight = p => p.replace(/\s+/g, '');
  const four = p => p.replace(/^(PB|ST)(\d{3})$/, '$10$2');      // 1D52: "PB958" is PB0958, their numbers have four figures
  const keys = v => [...new Set(pieces(v).map(p => four(ONE.test(p) ? tight(p) : code(p) || tight(p))))].filter(p => p.length >= 2);
  const key = v => { const K = keys(v); return K.length ? K.sort().join('&') : tight(up(v)); };
  /** only the words "Project No." in front of a number are left out: "Project no: PB-9958" is PB9958 */
  const bareNo = p => { const m = LEAD.exec(p); return four(m && m[0].length === p.length && !NOT.test(m[1]) ? m[1] + m[2] : p); };
  const shown = v => pieces(v).map(bareNo).join(' & ');
  /** 1D52: the figures alone ("0958") are the project that has them, when only one has */
  function whole(v, list) { const P = pieces(v); return P.map(p => { if (!/^\d{3,}$/.test(p)) return bareNo(p); const L = (list || []).filter(x => { const m = /^[A-Z]+0*(\d+)$/.exec(x.k); return m && m[1] === p.replace(/^0+/, ''); }); return L.length === 1 && !(list || []).some(x => x.k === p) ? L[0].k : p; }).join(' & '); }
  const same = (a, b) => { const A = keys(a).filter(p => p.length >= 3); const bare = (x, y) => /^\d{4,}$/.test(x) && y.replace(/^[A-Z]+/, '') === x; return A.length > 0 && keys(b).some(p => A.some(q => p === q || bare(p, q) || bare(q, p))); };      // "0958" on a paper is PB0958
  /** a letter for a figure ("PBO958"), one missing or too many, two changed places ("PB0985"). Another figure is another project: the next number is new */
  const LIKE = { O: '0', Q: '0', D: '0', I: '1', L: '1', S: '5', B: '8', Z: '2', G: '6' }, plainly = s => s.replace(/^([A-Z]{2})(.*)$/, (m, a, b) => a + b.replace(/[A-Z]/g, c => LIKE[c] || c));
  function near(a, b) { if (plainly(a) === plainly(b)) return true; const n = a.length, m = b.length; if (Math.abs(n - m) > 1) return false; let i = 0; while (i < n && i < m && a[i] === b[i]) i++; return a.slice(i) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2); }
  function fit(t, k) { if (!t) return 1; if (t === k) return 100; if (k.startsWith(t)) return 90; const d = k.replace(/^[A-Z]+/, ''); if (d.startsWith(t) || d.replace(/^0+/, '').startsWith(t)) return 80; if (t.length >= 2 && k.includes(t)) return 65; return t.length >= 5 && near(t, k) ? 40 : 0; }
  function suggest(text, list, n) {
    const raw = String(text == null ? '' : text), cut = Math.max(...['&', ',', ';', '+'].map(c => raw.lastIndexOf(c))), front = cut >= 0 ? shown(raw.slice(0, cut)) : '', t = tight(up(cut >= 0 ? raw.slice(cut + 1) : raw)).replace(/^([A-Z]{1,5})[._-]+(?=\d)/, '$1'), had = new Set(keys(front));
    return (list || []).map((x, i) => ({ x, i, s: had.has(x.k) ? 0 : fit(t, x.k) })).filter(q => q.s > 0).sort((a, b) => b.s - a.s || a.i - b.i).slice(0, n || 8).map(q => ({ ...q.x, v: front ? front + ' & ' + q.x.no : q.x.no, s: q.s }));
  }
  const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const counts = (x, only) => [x.quotes ? many(x.quotes, 'quote') : '', x.jobs && !only ? many(x.jobs, 'job') : ''].filter(Boolean).join(', ');

  /* ── the numbers used, from the server (kept for a minute) ── */
  let had = [], at = 0, coming = null;
  function load(fresh) {
    if (!fresh && at && Date.now() - at < 60000) return Promise.resolve(had); if (coming) return coming;
    coming = fetch('/api/project-numbers', { credentials: 'same-origin', cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(d => { if (d && Array.isArray(d.projects)) { had = d.projects; at = Date.now(); } return had; }).catch(() => had).finally(() => { coming = null; });
    return coming;
  }
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  /** what is known of the number typed: {k: 'known' | 'near' | 'new', html} */
  function told(v, list, only) {
    const K = keys(v); if (!K.length) return null; const by = new Map((list || []).map(x => [x.k, x])), hit = K.filter(k => by.has(k)), none = K.filter(k => !by.has(k)), out = [];
    for (const k of hit) { const x = by.get(k), c = counts(x, only); out.push(`${K.length > 1 ? esc(x.no) + ': ' : ''}${c || 'used before'}`); }
    if (!none.length) return { k: 'known', html: '✓ ' + out.join('. ') };
    const L = suggest(none[none.length - 1], list, 3).filter(x => !K.includes(x.k));
    if (L.length) return { k: 'near', html: `No quotation${only ? '' : ' or job'} has ${esc(none.join(', '))} yet. Did you mean ${L.map(x => `<button type="button" data-pjuse="${esc(x.no)}" data-pjfor="${esc(none[none.length - 1])}">${esc(x.no)}</button>`).join(' ')}?` };
    return { k: 'new', html: only ? 'No quotation in Quote Data has this number yet' : 'New project number' };
  }
  function css() {
    if (document.getElementById('bmPjCss')) return; const s = document.createElement('style'); s.id = 'bmPjCss';
    s.textContent = 'html body .bm-pjsay{display:block;margin:4px 0 0;font-size:12px;font-weight:600;line-height:1.5;color:var(--c-ink3,#5a6478);overflow-wrap:anywhere;letter-spacing:0;text-transform:none}html body .bm-pjsay:empty{display:none}html body .bm-pjsay.known{color:var(--c-good,#0b7a4b)}html body .bm-pjsay.near{color:var(--c-warn,#9a5b00)}'
      + 'html body .bm-pjsay button{display:inline;min-height:0!important;height:auto!important;width:auto!important;margin:0 2px;padding:1px 8px!important;border:1px solid currentColor!important;border-radius:8px!important;background:transparent!important;color:var(--c-cobalt,#1d4fb8)!important;font:inherit!important;font-weight:750!important;cursor:pointer;box-shadow:none!important}html[data-theme="dark"] body .bm-pjsay{color:#a9b7d0}html[data-theme="dark"] body .bm-pjsay.known{color:#5fd39b}html[data-theme="dark"] body .bm-pjsay.near{color:#f2bf6a}html[data-theme="dark"] body .bm-pjsay button{color:#a4c1f9!important}';
    document.head.append(s);
  }
  function attach(input, o) {
    if (!input || input._bmpj || !root.BMPick) return; input._bmpj = true; o = o || {}; css();
    let say = null; if (o.say !== false) { say = document.createElement('small'); say.className = 'bm-pjsay'; say.setAttribute('aria-live', 'polite'); input.after(say); }
    const seen = () => { const L = o.quotes ? had.filter(x => x.quotes) : had; return o.list ? o.list(L) : L; }, known = () => told(input.value, o.quotes ? had.filter(x => x.quotes) : had, o.quotes);
    const fire = t => input.dispatchEvent(new Event(t, { bubbles: true }));
    const tell = () => { if (!say) return; const r = document.activeElement === input && !known()?.k.startsWith('known') ? null : known(); say.className = 'bm-pjsay' + (r ? ' ' + r.k : ''); say.innerHTML = r ? r.html : ''; };
    root.BMPick.attach(input, { two: true, free: t => !t || /[A-Z]\s*-?\s*\d{3,}$/i.test(t), items: t => suggest(t, seen(), 12).map(x => ({ v: x.v, sub: o.quotes && x.quoteRoute || x.route || '', tag: counts(x, o.quotes) })), pick: v => { input.value = v; fire('input'); fire('change'); input.focus(); tell(); } });
    input.addEventListener('focus', () => load().then(() => { if (document.activeElement === input) root.BMPick.show(input); }));
    input.addEventListener('input', () => { if (say && !known()?.k.startsWith('known')) { say.className = 'bm-pjsay'; say.innerHTML = ''; } else tell(); });
    input.addEventListener('change', () => { const v = whole(input.value, o.quotes ? had.filter(x => x.quotes) : had); if (v && v !== input.value) { input.value = v; fire('input'); } setTimeout(tell, 0); });
    input.addEventListener('blur', () => setTimeout(tell, 130));
    if (say) { say.addEventListener('mousedown', e => e.preventDefault()); say.addEventListener('click', e => { const b = e.target.closest('[data-pjuse]'); if (!b) return; e.preventDefault(); e.stopPropagation(); input.value = keys(input.value).map(k => k === b.dataset.pjfor ? b.dataset.pjuse : k).join(' & '); fire('input'); fire('change'); tell(); }); }
    load().then(() => { tell(); if (document.activeElement === input) root.BMPick.show(input); });
  }
  if (typeof document !== 'undefined') document.addEventListener('focusin', e => { if (e.target.matches && e.target.matches('input[data-pj]')) attach(e.target); });      // a field of another page: data-pj
  root.BMProject = { key, keys, same, shown, whole, suggest, told, counts, attach, load, list: () => had, forget: () => { at = 0; } };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMProject;
})(typeof window !== 'undefined' ? window : globalThis);
