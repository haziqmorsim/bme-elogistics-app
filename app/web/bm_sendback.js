/* 1D72 (asked) · "the box for the reason a manager sends something back": one box for jobs and invoices.
   The usual reasons are clicked, whom it is about is clicked, and a few words say what to do. What was asked stands at the top of the job or the invoice
   as a list, and whoever changed it can answer in the same way when it goes to the manager again.
   The text that is kept (and mailed) has a reason on each line, then the words. */
(function () {
  'use strict';
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const JOB = ['Price is too high', 'Ask another supplier for a price', 'A fee is missing', 'Wrong price or quantity', 'The quotation has ended', 'Choose another supplier', 'A document is missing'];
  const INVOICE = ['Ask for a new invoice', 'Ask for a credit note', 'Explain the difference', 'Proof is missing', 'A fee is matched wrongly', 'It belongs to another job'];
  const DONE = { job: ['The supplier gave a lower price', 'The fee is added', 'Price or quantity corrected', 'New quotation added', 'Another supplier chosen', 'Document added'], invoice: ['New invoice from the supplier', 'Credit note received', 'Difference explained', 'Proof added', 'Fee matched again', 'Nothing to change, see my note'] };
  const KEEP = new Map();          // what was typed in a box that was closed without sending

  /** the page the user looks at: the box stands in the middle of the window, not in the middle of a long page inside it */
  function pageOf() { try { const P = window.parent; if (P && P !== window && P.document && P.document.body) return P.document; } catch (_) { /* another site */ } return document; }
  function styled(D) { if ([...D.querySelectorAll('link[rel="stylesheet"]')].some(l => /bm_sendback\.css/.test(l.href))) return; const l = D.createElement('link'); l.rel = 'stylesheet'; l.href = new URL('bm_sendback.css?v=1D72', location.href).href; D.head.append(l); }

  /** the reasons, whom it is about and the words → the text that is kept: a reason on each line */
  function textOf(o) {
    const L = [...(o.reasons || [])], A = (o.about || []).filter(Boolean); if (A.length) L.push(`About: ${A.join(', ')}`);
    return [...L, String(o.words || '').replace(/[ \t]+/g, ' ').trim()].filter(Boolean).join('\n');
  }
  /** the text that is kept → what is shown: the lines of it, the words after them */
  function partsOf(text) {
    const L = String(text || '').split(/\r?\n/).map(t => t.trim()).filter(Boolean), known = new Set([...JOB, ...INVOICE, ...DONE.job, ...DONE.invoice]), list = []; let i = 0;
    while (i < L.length && (known.has(L[i]) || /^About: /.test(L[i]))) list.push(L[i++]);
    return { list, words: L.slice(i).join('\n') };
  }
  function listHtml(text) {
    const p = partsOf(text); return (p.list.length ? `<ul class="bsb-l">${p.list.map(t => `<li${/^About: /.test(t) ? ' class="a"' : ''}>${esc(t)}</li>`).join('')}</ul>` : '') + (p.words ? `<p class="bsb-w">${esc(p.words)}</p>` : '');
  }
  const when = at => { const d = at ? new Date(at) : null; return d && !isNaN(d) ? d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) + ', ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : ''; };
  /** what stands at the top of a job or an invoice that was sent back */
  function note(o) { return `<div class="bsb-n"><p class="bsb-h"><b>${esc(o.title)}</b>${o.at ? `<span>${esc(when(o.at))}</span>` : ''}</p>${listHtml(o.reason)}${o.more || ''}</div>`; }

  /** open the box. o: {key, title, say, reasons, about: {label, items}, words: {label, hint}, asked, warn, button, need, send(text) → true when it went} */
  function open(o) {
    const D = pageOf(); styled(D); const old = D.getElementById('bmSendBack'); if (old) { old.bmGone = true; old.remove(); }
    const was = o.start || o.key && KEEP.get(o.key) || {}, S = { r: new Set((was.r || []).filter(x => o.reasons.includes(x))), a: new Set((was.a || []).filter(x => o.about && o.about.items.includes(x))), busy: false };
    const box = D.createElement('dialog'), chip = (v, k, on) => `<button type="button" class="bsb-c" data-k="${k}" data-v="${esc(v)}" aria-pressed="${on}"><i aria-hidden="true"></i>${esc(v)}</button>`;
    box.id = 'bmSendBack'; box.className = 'bsb'; box.setAttribute('aria-labelledby', 'bsbT');
    box.innerHTML = `<form method="dialog" novalidate><header><h2 id="bsbT">${esc(o.title)}</h2><button type="button" class="bsb-x" data-do="close" aria-label="Close">\u2715</button></header>
      <div class="bsb-b">${o.warn ? `<p class="bsb-warn">${esc(o.warn)}</p>` : ''}${o.asked ? `<section class="bsb-q"><h3>${esc(o.asked.title)}</h3>${listHtml(o.asked.reason)}</section>` : ''}
      <section><h3 id="bsbR">${esc(o.ask)}</h3><div class="bsb-cs" role="group" aria-labelledby="bsbR">${o.reasons.map(v => chip(v, 'r', S.r.has(v))).join('')}</div></section>
      ${o.about && o.about.items.length ? `<section><h3 id="bsbA">${esc(o.about.label)} <small>if it is about one</small></h3><div class="bsb-cs" role="group" aria-labelledby="bsbA">${o.about.items.map(v => chip(v, 'a', S.a.has(v))).join('')}</div></section>` : ''}
      <section><h3><label for="bsbW">${esc(o.words.label)}</label></h3><textarea id="bsbW" rows="2" maxlength="${o.max || 1200}" placeholder="${esc(o.words.hint)}">${esc(was.w || '')}</textarea></section>
      </div>
      <footer><div class="bsb-s">${o.say ? `<small>${esc(o.say)}</small>` : ''}<p class="bsb-err" id="bsbE" role="alert" hidden></p></div><button type="button" class="bsb-btn" data-do="close">Cancel</button><button type="button" class="bsb-btn bsb-go" data-do="send">${esc(o.button)}</button></footer></form>`;
    D.body.append(box);
    const words = box.querySelector('#bsbW'), err = box.querySelector('#bsbE'), fail = t => { err.textContent = t; err.hidden = !t; const m = err.previousElementSibling; if (m) m.hidden = !!t; }, grow = () => { words.style.height = 'auto'; words.style.height = Math.min(260, words.scrollHeight + 2) + 'px'; };
    const keep = () => { if (o.key) KEEP.set(o.key, { r: [...S.r], a: [...S.a], w: words.value }); }, gone = () => { box.bmGone = true; if (box.open) box.close(); box.remove(); window.removeEventListener('pagehide', gone); };
    const shut = () => { if (S.busy) return; keep(); gone(); };
    async function send() {
      if (S.busy) return; const text = textOf({ reasons: o.reasons.filter(x => S.r.has(x)), about: o.about ? o.about.items.filter(x => S.a.has(x)) : [], words: words.value });
      if (o.need && (text.length < 10 || !S.r.size && String(words.value).trim().length < 10)) { fail(words.value.trim() ? 'Write a little more, so it is clear what has to change.' : o.need); (S.r.size || words.value.trim() ? words : box.querySelector('.bsb-c')).focus(); return; }
      S.busy = true; fail(''); const b = box.querySelector('[data-do="send"]'), was = b.textContent; b.textContent = 'Sending\u2026'; box.querySelector('form').inert = true;
      let ok = false, why = ''; try { ok = await o.send(text); } catch (e) { why = e && e.message || ''; }
      S.busy = false; box.querySelector('form').inert = false; b.textContent = was; if (ok) { if (o.key) KEEP.delete(o.key); gone(); } else fail(why || 'It was not sent. Nothing is lost: try again.');
    }
    let from = null; box.addEventListener('pointerdown', e => { from = e.target; });
    box.addEventListener('click', e => {
      if (e.target === box) { if (from === box) shut(); return; }          // beside the box (not when words were marked with the mouse and it was let go outside)
      const c = e.target.closest('.bsb-c'), d = e.target.closest('[data-do]');
      if (c) { const set = S[c.dataset.k], v = c.dataset.v; set.has(v) ? set.delete(v) : set.add(v); c.setAttribute('aria-pressed', String(set.has(v))); fail(''); } else if (d) d.dataset.do === 'send' ? send() : shut();
    });
    box.addEventListener('cancel', e => { e.preventDefault(); shut(); });
    box.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(); } });
    words.addEventListener('input', () => { fail(''); grow(); }); window.addEventListener('pagehide', gone);
    if (box.showModal) box.showModal(); else box.setAttribute('open', ''); grow(); (box.querySelector('.bsb-c') || words).focus({ preventScroll: true }); return box;
  }

  /** the manager sends it back */
  const back = o => open({ key: 'b:' + o.id, title: `Send ${o.name} back${o.to ? ' to ' + o.to : ''}`, ask: 'What has to change?', reasons: o.kind === 'invoice' ? INVOICE : JOB, about: o.about,
    words: { label: o.to ? `Message to ${o.to}` : 'Message', hint: o.kind === 'invoice' ? 'For example: the forwarding fee is RM 50 more than quoted. Ask for a new invoice.' : 'For example: this fee was RM 3,450 in December. Ask for the same price.' },
    need: 'Click a reason, or write what has to change.', warn: o.warn, start: o.start, max: o.kind === 'invoice' ? 900 : 1200, say: `${o.to || 'The user'} is told, and sees this at the top of the ${o.kind === 'invoice' ? 'invoice' : 'job'}.${o.also ? ` ${o.also} is told too.` : ''}`, button: 'Send back', send: o.send });
  /** it goes to the manager again, with what was changed */
  const again = o => open({ key: 'a:' + o.id, title: `Send ${o.name} to ${o.to || 'the manager'} again`, asked: { title: 'What was asked', reason: o.reason }, ask: 'What did you change?', reasons: DONE[o.kind === 'invoice' ? 'invoice' : 'job'],
    words: { label: 'Your answer', hint: 'If there is more to say. It can stay empty.' }, max: o.kind === 'invoice' ? 900 : 1200, button: 'Send', send: o.send });

  const api = { open, back, again, note, listHtml, textOf, partsOf, when, JOB, INVOICE, DONE };
  if (typeof module === 'object' && module.exports) module.exports = api; if (typeof window !== 'undefined') window.BMSendBack = api;
})();
