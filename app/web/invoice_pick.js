/* BoilerMech 1D85 (asked) · AI Verification, "Scan invoice": the person says which job the invoice is for and which supplier of it sent the invoice, then
   the paper comes. The system takes no job by itself: what it reads on the paper only puts the likely jobs first in the list, and once the job is chosen
   it is held against the paper (backend/invoice_pick.py).

     BMInvoicePick.find(jobs, text)              the jobs that fit, the surest first: the project number however it is typed, the job no., a work order,
                                                 the customer, a place, the supplier. Each {j, s}
     BMInvoicePick.first(jobs, o)                what stands there before anything is typed: the likely ones of the paper, the one before, those that wait
     BMInvoicePick.rows(list, o), now(j, o)      the list; the job that is chosen
     BMInvoicePick.sups(j, o)                    who can have sent it
     BMInvoicePick.agrees(inv, fit, o)           what the paper says of the choice                                                                       */
(function (root) {
  'use strict';
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const flat = v => String(v == null ? '' : v).toLowerCase().replace(/[^a-z0-9\u00c0-\u024f]+/g, ' ').trim(), tight = v => flat(v).replace(/ /g, '');
  const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  /** a job number: the month and its number in it, so J2701-1 is J2701-01 */
  const jobNo = v => { const m = /^\s*(?:job\s*)?j?\s*[-.]?\s*(\d{4}|\d{6})\s*[-./ ]\s*0*(\d{1,3})\s*$/i.exec(String(v == null ? '' : v)); return m ? m[1].slice(-4) + '-' + m[2] : ''; };
  const P = () => root.BMProject || null, keysOf = v => P() ? P().keys(v) : [tight(v).toUpperCase()].filter(Boolean);
  /** how well one thing that was typed fits each job: Map(job id -> 0..100) */
  function fitOf(jobs, part) {
    const out = new Map(), t = tight(part), no = jobNo(part), words = flat(part).split(' ').filter(Boolean), proj = new Map();
    if (!t) return out;
    if (P()) { const all = new Map(); for (const j of jobs) for (const k of keysOf(j.project)) if (!all.has(k)) all.set(k, { k, no: k }); for (const x of P().suggest(part, [...all.values()], 400)) proj.set(x.k, x.s); }
    const exact = new Set(keysOf(part).filter(k => /\d/.test(k)));
    for (const j of jobs) {
      let s = Math.max(0, ...keysOf(j.project).map(k => exact.has(k) ? 100 : proj.get(k) || 0));
      const up = v => { if (v > s) s = v; }, own = tight(j.quotationNumber);
      if (no && jobNo(j.quotationNumber) === no) up(100);
      if (t.length > 1 && own) { if (own === t || own === 'j' + t) up(100); else if (own.startsWith(t) || own.startsWith('j' + t)) up(88); else if (t.length > 2 && own.includes(t)) up(70); }
      if ((j.formerNumbers || []).some(n => tight(n) === t || tight(n) === 'j' + t)) up(95);
      for (const w of j.workOrders || []) { const k = tight(w); if (k === t) up(97); else if (t.length > 3 && k.includes(t)) up(72); }
      const hay = ' ' + flat([j.customer, j.origin, j.destination, j.project, j.quotationNumber, ...(j.suppliers || []).map(x => x.name)].join(' ')) + ' ';
      if (words.length && words.every(w => hay.includes(' ' + w))) up(60); else if (words.length && words.every(w => w.length > 2 && hay.includes(w))) up(45);
      if (s > 0) out.set(j.id, s);
    }
    return out;
  }
  const newest = (a, b) => String(b.approvedAt || b.updatedAt || '').localeCompare(String(a.approvedAt || a.updatedAt || ''));
  function find(jobs, text) {
    const parts = String(text == null ? '' : text).split(/[,;\uff0c\uff1b\u3001]+/).map(s => s.trim()).filter(Boolean); if (!parts.length) return [];
    const maps = parts.map(p => fitOf(jobs, p)), L = [];
    for (const j of jobs) { const S = maps.map(m => m.get(j.id) || 0); if (S.every(Boolean)) L.push({ j, s: S.reduce((a, b) => a + b, 0) / S.length }); }
    L.sort((a, b) => b.s - a.s || (b.j.waiting ? 1 : 0) - (a.j.waiting ? 1 : 0) || newest(a.j, b.j));
    const top = L.length ? L[0].s : 0; return top >= 80 ? L.filter(x => x.s >= 45) : L;      // a number that is only alike is shown when none is right
  }
  /** before anything is typed. o: {likely: [{id, why}], before: {id}, n} */
  function first(jobs, o) {
    const by = new Map(jobs.map(j => [j.id, j])), seen = new Set(), out = [], put = (id, why, sure) => { const j = by.get(id); if (!j || seen.has(id)) return; seen.add(id); out.push({ j, why: why || '', sure: !!sure }); };
    for (const x of o.likely || []) put(x.id, x.why, true);
    if (o.before) put(o.before.id, o.before.why || 'the job of the invoice before');
    for (const j of jobs.filter(x => x.waiting).sort(newest)) { if (out.length >= (o.n || 6)) break; put(j.id); }
    return out.slice(0, Math.max(o.n || 6, (o.likely || []).length));
  }
  const way = j => [j.customer, [j.origin, j.destination].filter(Boolean).join(' \u2192 ')].filter(Boolean).join(', ');
  /** in the list only the far end: where it goes, of an import where it comes from */
  const far = j => [j.customer, j.direction === 'Import' ? j.origin && 'from ' + j.origin : j.destination].filter(Boolean).join(', ');
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = v => { const d = new Date(v || NaN); if (isNaN(d)) return ''; const k = new Date(d.getTime() + 8 * 36e5); return `${k.getUTCDate()} ${MONTHS[k.getUTCMonth()]}`; };
  const chosenOf = j => (j.suppliers || []).find(s => s.role === 'chosen');
  const stand = (j, o) => j.invoices && j.invoices.length ? ['n', many(j.invoices.length, 'invoice') + ' so far'] : j.status === 'Finalized' ? ['w', o.wait && day(j.approvedAt) ? 'approved ' + day(j.approvedAt) : 'No invoice yet'] : ['p', 'Not approved yet'];
  /** list: [{j, why}]; o: {at: the one Enter takes, id: the prefix of the options, wait: all of them wait for their invoice: the day of the approval says more} */
  function rows(list, o) {
    return list.map((x, i) => { const j = x.j, [k, t] = stand(j, o), s = chosenOf(j), names = s ? s.name : (j.suppliers || []).map(y => y.name).slice(0, 3).join(', ');
      return `<li role="option" id="${o.id || 'vpj'}${i}" aria-selected="${i === o.at}" data-vp-job="${esc(j.id)}"><b>${esc(j.project || 'No project no.')}</b><span class="no">${esc(j.quotationNumber || '')}</span><span class="go"><span>${esc(far(j))}</span>${names ? `<small>${esc(names)}</small>` : ''}${x.why ? `<small class="why">${esc(x.why)}</small>` : ''}</span><em class="${k}">${t}</em></li>`; }).join('');
  }
  const now = (j, o) => `<div><b>${esc([j.project, j.quotationNumber].filter(Boolean).join(' \u00b7 '))}</b><small>${esc([way(j), (o || {}).via].filter(Boolean).join(' \u00b7 '))}</small></div><button type="button" class="vx-linkbtn" data-vp-again>Change</button>`;
  const firm = v => tight(v).replace(/(?:sdn)?bhd$|pteltd$|limited$|ltd$/, '');
  const sameFirm = (a, b) => { const x = firm(a), y = firm(b); return x.length > 3 && x === y; };
  /** who can have sent it. o: {at: the chosen one, printed: the name on the paper, names: {supplier id: 0..1 how alike}} */
  function sups(j, o) {
    return (j.suppliers || []).map(s => { const had = (j.invoices || []).filter(r => r.supplierId === s.id), on = s.id === o.at, paper = o.printed && (sameFirm(o.printed, s.name) || (o.names || {})[s.id] >= .8);
      const say = [s.role === 'chosen' ? 'Approved for this job' : s.role === 'service' ? s.what || 'Other service' : '', had.length ? `${many(had.length, 'invoice')} so far: ${had.slice(0, 2).map(r => r.ref).join(', ')}${had.length > 2 ? ` and ${had.length - 2} more` : ''}` : ''].filter(Boolean).join(' \u00b7 ');
      return `<button type="button" role="radio" aria-checked="${on}" data-vp-sup="${esc(s.id)}"><i aria-hidden="true"></i><span><b lang="en">${esc(s.name)}</b>${say ? `<small>${esc(say)}</small>` : ''}</span>${paper ? '<em>on the invoice</em>' : ''}</button>`; }).join('');
  }
  const nos = v => [...new Set([].concat(v || []).map(x => String(x || '').trim()).filter(Boolean))].slice(0, 3).join(', ');
  /** What the paper says of the choice: [{tone: 'ok' | 'bad' | 'note', text, use: {quotationId, supplierId, label}}]. fit: {chosen, other} of the server; o: {project, job, supplier,
      printed: the project numbers read, otherProject: they are of another project} */
  function agrees(inv, fit, o) {
    const c = fit && fit.chosen, x = fit && fit.other, out = [], paper = nos(o.printed), here = [o.project, o.job].filter(Boolean).join(' \u00b7 ');
    if (x) {
      const there = [x.project, x.quotationNumber].filter(Boolean).join(' \u00b7 '), use = { quotationId: x.quotationId, supplierId: x.supplierId, label: x.why === 'supplier' ? x.supplierName : there };
      const reason = (x.reasons || [])[0] || '';
      out.push({ tone: 'bad', use, text: x.why === 'work' ? `${reason || 'Our work order on the invoice is another job\u2019s'}. That is ${there}. You chose ${here}.`
        : x.why === 'job' ? `The invoice prints ${x.quotationNumber}. You chose ${here}.`
        : x.why === 'project' ? `The invoice prints project ${paper || x.project}. You chose ${here}.`
        : x.why === 'supplier' ? `The invoice is from ${x.supplierName}. You chose ${o.supplier}.`
        : `The fees are more like those of ${there}: ${x.feeMatches} of ${x.feeCount} match there, ${c ? c.feeMatches : 0} here.` });
      return out;
    }
    if (o.otherProject) { out.push({ tone: 'bad', text: `The invoice prints project ${paper}. You chose ${here}. Press Change, or go on if you are sure it belongs here.` }); return out; }
    const proj = c ? c.projectMatch || c.workLink || c.jobPrinted : false, sup = c ? c.nameScore >= .8 : sameFirm(inv && inv.supplier, o.supplier), work = c && !c.projectMatch ? (c.workLink ? 'our work order' : c.jobPrinted ? 'our job number' : '') : '';
    if (proj && sup) out.push({ tone: 'ok', text: `${work ? 'This job\u2019s number' : `Project ${o.project || paper}`} and ${o.supplier} are on the invoice.` });
    else if (proj) out.push({ tone: 'ok', text: `${work ? 'This job\u2019s number' : `Project ${o.project || paper}`} is on the invoice.` });
    else if (sup) out.push({ tone: 'note', text: `The invoice is from ${o.supplier}. It prints no project number: make sure it is for this job.` });
    else if (c) out.push({ tone: 'note', text: 'No project number was read on the invoice: make sure it is for this job.' });
    return out;
  }
  root.BMInvoicePick = { find, first, rows, now, sups, agrees, sameFirm, jobNo, way };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMInvoicePick;
})(typeof window !== 'undefined' ? window : globalThis);
