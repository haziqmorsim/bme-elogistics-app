/* BoilerMech 1D19 — what the Quote Data pages share (Quote records, Lorry Quotes, Price Requests):
   · excel(file, sheets)  the tables on the page as an Excel file (backend/quote_data_export.py lays them out)
   · askText(x) / send    the message that asks a supplier for new rates: WhatsApp, e-mail or copy — nothing is sent from here
   · askAll(list)         one message for all the routes a supplier should quote again
   · startJob(route)      Jobs › Start a job, with the quotation's From, To and type filled in
   · placeKey / placeNames  one place written two ways is one place, with one name on the page */
(function () {
  'use strict';
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : ''; };
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const money = v => Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 4 });

  /** a file name that a browser and Windows both keep */
  const fileName = v => (String(v || 'Quote Data').replace(/[^A-Za-z0-9 _-]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'Quote Data') + '.xlsx';
  /** columns that say nothing in any row are left out (the first three always stay) */
  function trim(sh) {
    const val = c => c && typeof c === 'object' ? c.v : c, row = r => Array.isArray(r) ? r : r.c || [];
    const keep = (sh.columns || []).map((_, i) => i < 3 || (sh.rows || []).some(r => { const v = val(row(r)[i]); return v !== '' && v != null; }));
    if (!(sh.rows || []).length || keep.every(Boolean)) return sh; const cut = a => a.filter((_, i) => keep[i] !== false);
    return { ...sh, columns: cut(sh.columns), rows: sh.rows.map(r => Array.isArray(r) ? cut(r) : { ...r, c: cut(r.c || []) }) };
  }
  async function excel(file, sheets) {
    const r = await fetch('/api/quote-data/export', { method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-BM-CSRF': window.BM_CSRF || '' }, body: JSON.stringify({ file, sheets: sheets.map(trim) }) });
    if (!r.ok) { let d = {}; try { d = await r.json(); } catch (_) { /* no words */ } throw new Error(d.error || 'The Excel file could not be made (' + r.status + ')'); }
    const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = fileName(file);
    document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
  }

  /** the message to a supplier whose quotation has ended or ends soon. x: {ref, route, what, until, ended, lines: [{name, rate, per, cur}], cargo} */
  function askText(x) {
    const L = (x.lines || []).slice(0, 25), more = (x.lines || []).length - L.length;
    return ['Hi,', '',
      `Your quotation${x.ref ? ' ' + x.ref : ''} for ${x.route}${x.what ? ' (' + x.what + ')' : ''} ${x.ended ? 'ended on' : 'is valid until'} ${day(x.until)}. Could you send us your updated rates for:`,
      ...L.map(l => `- ${l.name}${l.rate ? ` (now ${l.cur && l.cur !== 'MYR' ? l.cur : 'RM'} ${money(l.rate)}${l.per ? ' per ' + l.per : ''})` : ''}`),
      ...(more > 0 ? [`- and the other ${more} fees of that quotation`] : []),
      ...(x.cargo ? ['', 'Cargo: ' + x.cargo] : []), '',
      'Please include the validity dates, what is not included, and any charges that apply only if incurred.', '', 'Thank you.', 'BoilerMech Logistics'].join('\n');
  }
  /** 1D20 · one message for several quotations of one supplier. list: [{route, what, ref, until, ended}] */
  function askAll(list) {
    const L = list.slice(0, 40), more = list.length - L.length;
    return ['Hi,', '', L.length === 1 ? 'Could you send us your updated rates for this route:' : `Could you send us your updated rates for these ${list.length} routes:`, '',
      ...L.map((x, i) => `${L.length > 1 ? `${i + 1}. ` : '- '}${x.route}${x.what ? `, ${x.what}` : ''} (${x.ref ? `your quotation ${x.ref} ` : 'your quotation '}${x.ended ? 'ended on' : 'is valid until'} ${day(x.until)})`),
      ...(more > 0 ? [`and the other ${more} routes you quoted`] : []), '',
      'Please include the validity dates, what is not included, and any charges that apply only if incurred.', '', 'Thank you.', 'BoilerMech Logistics'].join('\n');
  }
  /** the first mobile number written in a contact ("Ms Example, 012-345 6789"), '' when there is none: a landline has no WhatsApp */
  const mobile = v => { const m = /(?:\+?\s?60\s?-?\s?|(?<!\d)0)(1\d)[\s-]?(\d{3,4})[\s-]?(\d{4})(?!\d)/.exec(String(v || '')); return m ? '60' + m[1] + m[2] + m[3] : ''; };
  /** how: 'wa' (WhatsApp, to the number when there is one), 'mail' or 'copy' */
  async function send(how, text, o) {
    o = o || {};
    if (how === 'copy') {
      try { await navigator.clipboard.writeText(text); return true; } catch (_) { /* not allowed here: the older way */ }
      const t = document.createElement('textarea'); t.value = text; t.style.cssText = 'position:fixed;left:-9999px;top:0'; document.body.append(t); t.select();
      let ok = false; try { ok = document.execCommand('copy'); } catch (_) { ok = false; } t.remove(); return ok;
    }
    const ph = String(o.phone || '').replace(/[^\d]/g, '').replace(/^0/, '60');
    const url = how === 'wa' ? `https://wa.me/${ph.length >= 9 ? ph : ''}?text=${encodeURIComponent(text)}` : `mailto:?subject=${encodeURIComponent(o.subject || 'Updated rates')}&body=${encodeURIComponent(text)}`;
    const a = document.createElement('a'); a.href = url; if (how === 'wa') { a.target = '_blank'; a.rel = 'noopener'; } document.body.append(a); a.click(); a.remove(); return true;
  }

  /* one place written two ways is one place, so quotations written by different suppliers are compared together: "Shanghai"
     and "Shanghai, China", "Penang" and "Port of Penang", the company's name and its town (place_key in quote_records.py
     keeps the same rules) */
  const AREA = /^(malaysia|(east|west|peninsular) malaysia|sarawak|sabah|labuan|selangor( darul ehsan)?|johor( darul takzim)?|perak|pahang|kedah|perlis|kelantan|terengganu|melaka|malacca|negeri sembilan|penang|pulau pinang|kuala lumpur|wilayah persekutuan|china|prc|p r china|indonesia|singapore|thailand|vietnam|viet nam|japan|(south )?korea|india|taiwan|hong kong|philippines|brunei|cambodia|myanmar|bangladesh|sri lanka|pakistan|germany|italy|netherlands|holland|belgium|france|spain|united kingdom|uk|england|turkey|usa|united states|australia|new zealand|uae|united arab emirates|denmark|sweden|finland|norway|poland|austria|switzerland)$/i;
  const HOME = 'BOILERMECHSUBANG', ITS_OWN = /\b(BOILER ?MECH|ENGINEERING|HOLDINGS|FACTORY|WAREHOUSE|OFFICE|HQ|SUBANG|JAYA|HICOM|LOT|JALAN|TAMAN|PERINDUSTRIAN|INDUSTRIAL|PARK|\d+[A-Z]?)\b/g;
  const norm = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  // worked out once for each name: hundreds of quotations stay quick to filter and to search
  const memo = fn => { const m = new Map(); return v => { const k = String(v == null ? '' : v); let r = m.get(k); if (r === undefined) { if (m.size > 6000) m.clear(); r = fn(k); m.set(k, r); } return r; }; };
  const placeKey = memo(v => {
    const parts = v.replace(/\([^)]*\)/g, ' ').split(/[,;]+/).map(x => x.replace(/[.\s]+/g, ' ').trim()).filter(Boolean);
    while (parts.length > 1 && AREA.test(parts[parts.length - 1])) parts.pop();
    const t = parts.join(' ').toUpperCase().replace(/\b(SDN|BHD|BERHAD)\b/g, ' ').replace(/\s+/g, ' ').trim();
    if (/^SUBANG( JAYA)?$/.test(t) || /\bBOILER ?MECH\b/.test(t) && !/\bPT\b|INDONESIA/.test(v.toUpperCase()) && !norm(t.replace(ITS_OWN, ' '))) return HOME;   // its yard in another town is another place
    return norm(t.replace(/^PORT OF /, '').replace(/^(\S.*?\S) (SEA ?)?PORT$/, '$1'));
  });
  /** the name each place goes by on a page — the way it is written most often, then not in capitals only, then the fuller one.
   *  pairs: [[text, map point], …] → Map(placeKey → {name, geo}) */
  const loud = v => /[A-Z]/.test(v) && !/[a-z]/.test(v);
  function placeNames(pairs) {
    const m = new Map();
    for (const [v, g] of pairs) { const k = placeKey(v), w = norm(v), s = String(v || '').trim(); if (!k) continue;
      if (!m.has(k)) m.set(k, new Map());
      const o = m.get(k).get(w) || { name: s, n: 0, geo: null, home: w === HOME }; o.n++; if (loud(o.name) && !loud(s)) o.name = s; if (!o.geo && g) o.geo = g; m.get(k).set(w, o); }
    for (const [k, c] of m) m.set(k, [...c.values()].sort((a, b) => b.home - a.home || b.n - a.n || loud(a.name) - loud(b.name) || b.name.length - a.name.length)[0]);
    return m;
  }

  const jobsTab = () => { const t = document.querySelector('.viewtab[data-view="quotation"]'); return t && !t.hidden && !t.disabled && !t.classList.contains('bm-no-access') && !t.classList.contains('bm-access-denied') ? t : null; };
  const canStart = () => { const u = window.BM_CURRENT_USER || {}; return !!jobsTab() && (u.role === 'admin' || (u.permissions || {}).quotation === 'edit'); };
  /** route: {origin, destination, direction: Export | Import | Domestic, mode} — Domestic by lorry is a Local job, by sea an Export one */
  function startJob(route) {
    const t = jobsTab(); if (!t) return false;
    const d = route.direction === 'Domestic' ? (route.mode === 'Land' ? 'Local' : 'Export') : route.direction || '';
    t.click();
    const go = n => { let w = null; try { w = document.getElementById('quotationFrame').contentWindow; } catch (_) { w = null; }
      let lib = null; try { lib = w && w.document.readyState === 'complete' && w.BMQuotationLibrary; } catch (_) { lib = null; }
      if (lib && lib.start) { lib.start({ origin: route.origin, destination: route.destination, direction: d, want: route.want || null, project: route.project || '' }); return; }
      if (n < 80) setTimeout(() => go(n + 1), 150); };
    go(0); return true;
  }
  window.BMQuoteData = { placeKey, placeNames, memo, excel, fileName, askText, askAll, mobile, send, startJob, canStart, day, today: () => iso(new Date()) };
})();
