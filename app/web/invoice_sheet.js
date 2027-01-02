/* 1D75 · AI Verification on paper and in Excel: one checked invoice as an A4 sheet (Print / save as PDF), and the list of the checks as a CSV.
   BMInvoiceSheet.html(rec, x)  → the sheet; x: {rows: the fees as the page shows them, left: fees of the job that are not on the invoice,
                                   orders: [{woNo, revision, currency, subtotal}], stage: in words, reviewed: who reviewed it, now: Date,
                                   together: every invoice of the job {name, others: [{ref, net}], all, against} (1D79), null = it is the only one}
   BMInvoiceSheet.print(rec, x) → opens it in a window of its own and prints it; false when the browser did not allow the window
   BMInvoiceSheet.csv(list, x)  → the text of the CSV; x.stage(record) → its stage in words
   Nothing is worked out here that the page does not show: the figures are the page's own. */
(function (root) {
  'use strict';
  const esc = v => String(v ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const num = v => v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Number(v);
  const money = v => num(v) === null ? '' : Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const signed = v => num(v) === null ? '' : Math.abs(v) < .005 ? '0.00' : (v > 0 ? '+' : '−') + money(Math.abs(v));
  const day = v => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || '')); return m ? `${m[3]}/${m[2]}/${m[1]}` : String(v || ''); };
  const at = v => { const d = new Date(v || NaN); return isNaN(d) ? '' : d.toLocaleString('en-GB', { timeZone: 'Asia/Kuala_Lumpur', day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }); };
  const last = (rec, re) => [...(rec.workflowHistory || [])].reverse().find(h => h && re.test(String(h.action || '')));

  /** what came out for a fee, in a few words, and the reason that was written */
  function result(r) {
    const said = String(r.reason || '').replace(/\s+/g, ' ').trim(), papers = (r.papers || []).filter(Boolean);
    const what = r.quote === null || !r.quoted ? 'Not in the quotation'
      : r.includedIn ? 'Included in “' + r.includedIn + '”'
      : r.split ? 'One quoted price for several fees'
      : r.diff === null ? 'No amount to compare'
      : Math.abs(r.diff) <= .02 ? 'Same as quoted' : r.diff > 0 ? 'Higher than quoted' : 'Lower than quoted';
    return `<b>${esc(what)}</b>${said ? '<br>' + esc(said) : ''}${papers.length ? '<br>Proof: ' + esc(papers.join(', ')) : ''}`;
  }
  function html(rec, x) {
    const rows = x.rows || [], T = rec.sourceSummary || {}, net = rows.reduce((n, r) => n + (num(r.invoice) || 0), 0), cents = v => Math.round(v * 100) / 100;
    // a quoted price that several fees share is counted once
    const seen = new Set(), quoted = rows.reduce((n, r) => { if (r.quote === null || !r.quoted || seen.has(r.quoted)) return n; seen.add(r.quoted); return n + r.quote; }, 0);
    const over = rows.filter(r => r.quoted && !r.split && r.diff > .02).reduce((n, r) => n + r.diff, 0), under = rows.filter(r => r.quoted && !r.split && r.diff < -.02).reduce((n, r) => n + r.diff, 0), extra = rows.filter(r => r.quote === null || !r.quoted).reduce((n, r) => n + (num(r.invoice) || 0), 0);
    const sst = num(T.sstRM), gross = num(T.grossRM), fits = num(T.netRM) !== null && Math.abs(T.netRM - net) < .06;
    const kv = L => `<table class="kv">${L.filter(z => z && z[1]).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')}</table>`;
    const wo = (x.orders || []).map(o => `${o.woNo}${o.revision ? ' R' + o.revision : ''}, ${!o.currency || o.currency === 'MYR' ? 'RM' : o.currency} ${money(o.subtotal)} before SST`).join('; ');
    const made = last(rec, /^USER_COMPLETE/), ok = last(rec, /^COO_FINALIZE/), end = last(rec, /^COO_APPROVE$/), approved = rec.workflowStage === 'COO_APPROVED';
    // 1D85: the manager approves, then the COO. What the manager approved alone, before that, keeps its "Reviewed by"
    const old = approved && !rec.finalApprovedAt, byManager = approved || rec.workflowStage === 'WITH_COO';
    const sign = (t, who, when) => `<div><span>${esc(t)}</span><b>${esc(who || '')}</b><i>${esc(who ? when || '' : '')}</i></div>`;
    const sums = [['Higher than quoted', over], ['Lower than quoted', under], ['Not in the quotation', extra]].filter(z => Math.abs(z[1]) > .004);
    return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Invoice check ${esc(rec.invoiceRef || '')} — ${esc(rec.supplier || '')}</title><style>
@page{size:A4;margin:13mm 12mm 14mm}
*{box-sizing:border-box}body{font:9.5pt/1.32 Arial,Helvetica,sans-serif;color:#14203a;margin:0;padding:0}
.top{display:flex;align-items:center;gap:6mm;padding:0 0 3mm;border-bottom:.5mm solid #1d4e89}.top img{height:13mm;width:auto;display:block}.top h1{font-size:15pt;line-height:1.1;margin:0}.top p{margin:1mm 0 0;color:#46546e}.top .st{margin-left:auto;text-align:right;font-weight:700}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 8mm;margin:3.5mm 0;align-items:start}.kv{width:100%;border-collapse:collapse}.kv th,.kv td{border:0!important;padding:.7mm 0;text-align:left;vertical-align:top}.kv th{width:28mm;color:#46546e;font-weight:400}.kv td{font-weight:700;overflow-wrap:anywhere}
.f{width:100%;border-collapse:collapse;table-layout:fixed}.f th,.f td{border:.2mm solid #93a1b7;padding:1.1mm 1.8mm;text-align:left;vertical-align:top;overflow-wrap:anywhere}.f thead{display:table-header-group}.f tr{break-inside:avoid}.f th{font-size:8.5pt;white-space:nowrap}.f .n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.f small{display:block;color:#46546e;font-size:8pt}.f tfoot{display:table-row-group}.f tfoot td{font-weight:700}.f tfoot .l{text-align:right}
.sum{margin:3.5mm 0 0}.sum b{white-space:nowrap}.left{margin:2mm 0 0;color:#46546e}
.sig{display:grid;grid-template-columns:repeat(3,1fr);gap:8mm;margin:8mm 0 0;break-inside:avoid}.sig div{border-top:.3mm solid #14203a;padding-top:1.2mm;min-height:12mm}.sig span{display:block;color:#46546e}.sig b{display:block}.sig i{font-style:normal;color:#46546e}
.foot{margin:3mm 0 0;color:#46546e;font-size:8pt}
@media screen{body{max-width:190mm;margin:10mm auto;padding:0 4mm}}</style></head><body>
<div class="top"><img data-bm-own-logo src="${esc(x.logo || root.BM_LOGO || '')}" alt="BoilerMech Energy"><div><h1>Invoice check</h1><p>Every fee of the invoice against the approved quotation</p></div><div class="st">${esc(x.stage || (approved ? 'Approved' : 'Not approved yet'))}</div></div>
<div class="two">${kv([['Supplier', rec.supplier], ['Invoice no.', rec.invoiceRef], ['Invoice date', day(rec.invoiceDate)], ['Terms', rec.invoiceTerms]])}${kv([['Job no.', rec.quotationNumber], ['Project no.', rec.project], ['Route', [rec.origin, rec.dest].filter(Boolean).join(' → ')], ['Work order', wo]])}</div>
<table class="f"><colgroup><col style="width:9mm"><col><col style="width:22mm"><col style="width:22mm"><col style="width:20mm"><col style="width:54mm"></colgroup><thead><tr><th>No</th><th>Fee on the invoice</th><th class="n">Quoted (RM)</th><th class="n">Invoice (RM)</th><th class="n">Difference</th><th>Result and reason</th></tr></thead>
<tbody>${rows.map((r, i) => `<tr><td>${i + 1}</td><td>${esc(r.name)}${r.quoted && r.quoteName && r.quoteName.toLowerCase() !== String(r.name).toLowerCase() ? `<small>Quoted as: ${esc(r.quoteName)}</small>` : ''}</td><td class="n">${r.quoted ? money(r.quote) : '—'}</td><td class="n">${money(r.invoice) || '—'}</td><td class="n">${r.split || r.diff === null || !r.quoted ? '' : Math.abs(r.diff) < .005 ? '—' : signed(r.diff)}</td><td>${result(r)}</td></tr>`).join('')}</tbody>
<tfoot><tr><td class="l" colspan="2">Before SST</td><td class="n">${money(cents(quoted))}</td><td class="n">${money(cents(net))}</td><td class="n">${signed(cents(net - quoted))}</td><td></td></tr>${sst && fits ? `<tr><td class="l" colspan="3">SST</td><td class="n">${money(sst)}</td><td></td><td></td></tr>` : ''}${gross !== null && fits ? `<tr><td class="l" colspan="3">Total on the invoice</td><td class="n">${money(gross)}</td><td></td><td></td></tr>` : ''}</tfoot></table>
<p class="sum">${sums.length ? sums.map(([k, v]) => `${esc(k)}: <b>RM ${money(Math.abs(cents(v)))}</b>`).join(' &nbsp;·&nbsp; ') : 'Every fee is the same as quoted.'}</p>
${(x.left || []).length ? `<p class="left">Quoted, and not on this invoice: ${x.left.slice(0, 14).map(q => esc(q.name) + ' RM ' + money(q.total)).join(', ')}${x.left.length > 14 ? ` and ${x.left.length - 14} more` : ''}.</p>` : ''}
${rec.split && rec.split.of ? `<p class="left">This is a part of the invoice: RM ${money(net)} of RM ${money(rec.split.net)} before SST. ${rec.split.of > 1 ? 'The other jobs on it: ' + rec.split.parts.filter(p => p.id !== rec.id).map(p => esc([p.quotationNumber, p.project].filter(Boolean).join(' ')) + ' RM ' + money(p.net)).join(', ') + '.' : ''}${(rec.split.left || []).length ? ' Without a job yet: ' + rec.split.left.map(z => esc(z.description) + ' RM ' + money(z.netRM)).join(', ') + '.' : ''}</p>` : ''}
${x.together ? `<p class="left">Other invoices for this job: ${x.together.others.slice(0, 8).map(o => esc(o.ref) + ' RM ' + money(o.net)).join(', ')}. ${esc(x.together.name)}: <b>RM ${money(x.together.all)}</b>${x.together.against ? ', ' + esc(x.together.against) : ''}.</p>` : ''}
<div class="sig">${sign('Prepared by', made && made.by || rec.userReviewedBy || rec.createdBy, at(made && made.at || rec.userReviewedAt || rec.createdAt))}${sign(old ? 'Approved by' : 'Approved by the Manager', byManager ? ok && ok.by || rec.cooApprovedBy : '', at(ok && ok.at || rec.cooApprovedAt))}${old ? sign('Reviewed by', x.reviewed || '', '') : sign('Approved by the COO', approved ? end && end.by || rec.finalApprovedBy : '', at(end && end.at || rec.finalApprovedAt))}</div>
<p class="foot">Printed ${esc(at(x.now || new Date()))}${rec.sourceFile ? ' · from ' + esc(rec.sourceFile) : ''}</p></body></html>`;
  }
  function print(rec, x) {
    const w = root.open('', '_blank'); if (!w) return false;
    w.document.open(); w.document.write(html(rec, x)); w.document.close();
    const go = () => { try { w.focus(); w.print(); } catch (_) { /* closed already */ } }, img = w.document.images[0];
    if (!img || img.complete) setTimeout(go, 250); else { img.onload = img.onerror = () => setTimeout(go, 60); }
    return true;
  }
  const cell = v => { v = String(v ?? ''); if (/^[=+\-@\t\r]/.test(v) && !/^[-+]?\d[\d,]*(\.\d+)?$/.test(v)) v = "'" + v; return '"' + v.replace(/"/g, '""') + '"'; };
  const two = v => num(v) === null ? '' : Number(v).toFixed(2);
  function csv(list, x) {
    const head = ['Job No.', 'Project No.', 'Supplier', 'Invoice No.', 'Invoice date', 'Stage', 'Fees', 'Fees approved', 'Invoice before SST (RM)', 'SST (RM)', 'Invoice total (RM)', 'Quoted for the same fees (RM)', 'Above the quotation (RM)', 'Below the quotation (RM)', 'Not in the quotation (RM)', 'Reasons missing', 'In Journey', 'Prepared by', 'Approved by the Manager', 'Approved by the COO', 'Reviewed by', 'Scanned on', 'Approved on'];
    const local = v => { const d = new Date(v || NaN); return isNaN(d) ? '' : new Date(d.getTime() + 8 * 36e5).toISOString().slice(0, 10); };
    return '\ufeff' + [head, ...list.map(m => [m.quotationNumber, m.project, m.supplier, m.invoiceRef, m.invoiceDate, x.stage(m), m.lineCount, m.approvedCount, two(m.invoiceNet), two(m.sst), two(m.gross), two(m.comparableQuoteNet), two(m.overRM), two(m.underRM), two(m.unmatchedRM), m.unexplainedCount, m.journeyPosted ? 'Yes' : '', m.userReviewedBy || m.createdBy, m.cooApprovedBy, m.finalApprovedBy, (x.reviewed ? x.reviewed(m) : m.cooReviewedBy) || '', local(m.createdAt), local(m.approvedAt)])].map(r => r.map(cell).join(',')).join('\r\n');
  }
  root.BMInvoiceSheet = { html, print, csv };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMInvoiceSheet;
})(typeof window !== 'undefined' ? window : globalThis);
