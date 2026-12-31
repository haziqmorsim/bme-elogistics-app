/* BoilerMech 1D55 (asked) . a Local job whose lorry loads or unloads somewhere else on the way: Boilermech, then a fabricator, then the mill. The stops stand with the job
   (meta.via = [{kind: 'pick' | 'drop', place}]) and each kind has a row in the worksheet, "Additional pick-up point", with every haulier's own price for it.

     BMJobStops.clean(list)            the stops that name a place, at most 8
     BMJobStops.count(list)            {pick, drop}: how many of each
     BMJobStops.kinds(name)            the kinds a fee is for: "Additional pick up / drop point" is for both; [] for any other fee
     BMJobStops.fee(extras, kind)      the extra of a haulier's paper for such a stop, or null
     BMJobStops.way(from, list, to)    "Boilermech, Subang -> Example Works, Kapar -> Example Mill, Kulim"
     BMJobStops.ways(routes, job, same)   1D58: the routes of the project beside the job: its own one, those that can be a stop, those that are another trip
     BMJobStops.edit(box, c)           the list to tick, with Pick up or Drop off, and a place typed by hand                                                             */
(function (root) {
  'use strict';
  const NAME = { pick: 'Additional pick-up point', drop: 'Additional drop-off point' }, WORD = { pick: 'Pick-up point', drop: 'Drop-off point' }, ALSO = { pick: 'Also pick up at', drop: 'Also drop off at' }, MAX = 8;
  const tidy = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, 160);
  const clean = L => (Array.isArray(L) ? L : []).filter(x => x && typeof x === 'object').map(x => ({ kind: x.kind === 'drop' ? 'drop' : 'pick', place: tidy(x.place), ...(x.own ? { own: true } : {}) })).filter(x => x.place).slice(0, MAX);
  /** 1D59 (asked): a route ticked has a lorry of its own with the price of that route (own); only a place typed by hand is a stop of the same lorry, charged as one */
  const count = L => clean(L).filter(x => !x.own).reduce((n, x) => (n[x.kind]++, n), { pick: 0, drop: 0 });
  const MORE = /\b(?:add(?:ition(?:al)?|'?l)?|extra|multi(?:ple)?|another|second|2nd|each|every|per|more|points?|places?|locations?|stops?)\b/i, NOT = /\b(?:cancel\w*|wait\w*|overtime|detention|demurrage|fork\s*lift|crane|labou?r|escort|permit|storage|tarp\w*|insur\w*)\b/i;
  const PICK = /\bpick\s*-?\s*ups?\b|\bcollections?\b|\b(?:loading|collecting)\s+(?:points?|places?|locations?|stops?)\b/i, DROP = /\bdrops?(?:\s*-?\s*offs?)?\b|\b(?:unloading|delivery|discharg\w*)\s+(?:points?|places?|locations?|stops?)\b/i;
  const ANY = /\b(?:add(?:ition(?:al)?|'?l)?|extra|multi(?:ple)?|another)\s+(?:points?|stops?|locations?|places?)\b/i;   // "Additional point", "Extra stop": for either
  function kinds(name) { const s = String(name || ''); if (NOT.test(s) || !MORE.test(s)) return []; const L = [PICK.test(s) && 'pick', DROP.test(s) && 'drop'].filter(Boolean); return L.length ? L : ANY.test(s) ? ['pick', 'drop'] : []; }
  const fee = (extras, kind) => { const L = (extras || []).filter(e => e && parseFloat(e.rate) > 0 && e.uom !== '%' && kinds(e.type).includes(kind)); return L.find(e => kinds(e.type).length === 1) || L[0] || null; };
  const way = (a, L, b) => [tidy(a), ...clean(L).map(x => x.place), tidy(b)].filter(Boolean).join(' \u2192 ');
  const keyOf = v => tidy(v).toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim();
  /** 1D58 (asked) . the routes of a project beside the job: the job's own one ('main'); one that starts or ends somewhere else but shares the other end is a stop on the way
      ('stop', its place); one that shares neither is another trip ('other'). same(a, b, start): are two places the same */
  function ways(R, job, same) {
    const o = tidy(job.origin), d = tidy(job.destination); let main = -1;
    const L = (R || []).map((r, i) => { const a = !!o && !!r.origin && same(o, r.origin, true), b = !!d && !!r.destination && same(d, r.destination, false); return { i, id: keyOf(r.origin) + '>' + keyOf(r.destination), origin: tidy(r.origin), destination: tidy(r.destination), ids: r.ids || [], a, b }; });
    const M = L.filter(x => x.a && x.b); if (M.length) main = (M.find(x => x.i === job.at) || M[0]).i;
    return L.map(x => x.i === main ? { ...x, is: 'main' } : x.a && x.b ? { ...x, is: 'same' } : x.b && x.origin ? { ...x, is: 'stop', place: x.origin, kind: 'pick' } : x.a && x.destination ? { ...x, is: 'stop', place: x.destination, kind: 'drop' } : { ...x, is: 'other' }).filter(x => x.is !== 'same');
  }
  /** 1D60 (asked): its row in the worksheet, in a section of its own: "Pick up: from Alpha Works, Kapar (Low loader 45ft)", "Drop off: to Ipoh, Perak (Lorry 10T 24ft)" */
  const SECTION = 'Pick up / Drop off', title = (w, kind, lorry) => `${kind === 'drop' ? 'Drop off' : 'Pick up'}: ${w.kind === 'pick' ? 'from ' + w.origin : 'to ' + w.destination} (${lorry})`;
  /** the list: c.routes(), c.job(), c.same, c.title(), c.page: the page of a job (its route stays as it is) */
  function state(c) {
    const V = Array.isArray(c.get()) ? c.get() : [], job = c.job ? c.job() : {}, all = ways(c.routes ? c.routes() : [], job, c.same || ((a, b) => keyOf(a) === keyOf(b))), W = c.page ? all.filter(x => x.is !== 'other') : all, used = new Set();
    for (const w of W) if (w.is === 'stop') { w.v = V.findIndex((x, i) => !used.has(i) && keyOf(x.place) === keyOf(w.place)); if (w.v >= 0) used.add(w.v); }
    return { V, job, W, own: V.map((x, i) => ({ x, i })).filter(y => !used.has(y.i)), main: W.find(w => w.is === 'main') || null };
  }
  function html(c) {
    const { esc } = c, ro = !!(c.ro && c.ro()), S = state(c), { V, W, own, job } = S, arrow = '<i aria-hidden="true">\u2192</i>', seg = (k, i, place) => `<span class="js-seg" role="group" aria-label="What the lorry does at ${esc(place || 'this place')}">${['pick', 'drop'].map(x => `<button type="button" data-via-kind="${x}" data-i="${i}" aria-pressed="${k === x}">${x === 'pick' ? 'Pick up' : 'Drop off'}</button>`).join('')}</span>`;
    const idOf = w => w.is === 'main' ? '' : w.id, see = w => !ro && !!c.shown && w.is !== 'other' && !(c.page && w.is === 'main') && !!c.priced(w), show = W.some(w => w.is !== 'main') ? W : [], stops = show.filter(w => w.is === 'stop' && (!ro || w.v >= 0)), row = w => { const on = w.is === 'main' || w.is === 'stop' && w.v >= 0, fixed = ro || c.page && w.is === 'main';
      return `<div class="js-way${on ? ' on' : ''}${see(w) && c.shown() === idOf(w) ? ' now' : ''}"><label><input type="checkbox" data-via-way="${w.i}"${on ? ' checked' : ''}${fixed ? ' disabled' : ''}><span>${esc(w.is === 'main' && tidy(job.origin) || w.origin)} ${arrow} ${esc(w.is === 'main' && tidy(job.destination) || w.destination)}${c.note && c.note(w, on) ? `<small>${esc(c.note(w, on))}</small>` : ''}</span></label>${see(w) ? `<button type="button" class="js-see" data-via-see="${w.i}" aria-pressed="${c.shown() === idOf(w)}">${c.shown() === idOf(w) ? 'Prices shown' : 'See prices'}</button>` : ''}${w.is === 'main' ? '<em>This job</em>' : on ? ro ? `<em>${V[w.v].kind === 'drop' ? 'Drop off' : 'Pick up'}</em>` : seg(V[w.v].kind, w.v, w.place) : w.is === 'other' ? '<small>another trip</small>' : ''}</div>`; };
    const list = ro ? show.filter(w => w.is === 'main' || w.v >= 0) : show, typed = own.map(({ x, i }) => ro ? `<div class="js-way on"><span class="js-t">${esc(x.place || '')}</span><em>${x.kind === 'drop' ? 'Drop off' : 'Pick up'}</em></div>` : `<div class="js-row"><input data-via="${i}" value="${esc(x.place || '')}" maxlength="160" placeholder="Choose a place, or type it" aria-label="Another place on the way" autocomplete="off">${seg(x.kind, i, x.place)}<button type="button" class="js-del" data-via-del="${i}" aria-label="Remove this place">Remove</button></div>`).join('');
    const say = stops.length || S.main ? `${c.title && c.title() ? `<b>${esc(c.title())} has ${list.length} route${list.length === 1 ? '' : 's'}.</b> ` : ''}${c.page ? 'Another route in this job? Tick it, then tick its lorry.' : `Tick the route of this job.${stops.length ? ' Another route in the same job? Tick it too, then tick its lorry below.' : ''}`}` : `${c.title && c.title() ? `<b>${esc(c.title())} has ${list.length} routes.</b> ` : ''}Tick the route of this job.`;
    const P = clean(V).filter(x => !x.own), at = [...P.filter(x => x.kind === 'pick'), ...P.filter(x => x.kind === 'drop')], C = count(V), rows = ['pick', 'drop'].filter(k => C[k]).map(k => `\u201c${NAME[k]}\u201d`);
    return `${list.length && !ro ? `<p class="js-h">${say}</p>` : ''}${list.length ? `<div class="js-ways">${list.map(row).join('')}</div>` : ''}${typed}${ro || V.length >= MAX ? '' : `<div class="js-adds"><button type="button" class="js-add" data-via-add="pick">+ ${list.length || own.length ? 'Another place' : 'Another stop on the way'}</button></div>`}${at.length ? `<p class="js-sum" role="status"><b>The lorry goes</b> ${[esc(tidy(job.origin)), ...at.map(x => `${esc(x.place)} (${x.kind === 'drop' ? 'drop off' : 'pick up'})`), esc(tidy(job.destination))].filter(Boolean).join(` ${arrow} `)}.${ro ? '' : ` The worksheet ${c.page ? 'has' : 'gets'} the row${rows.length > 1 ? 's' : ''} ${rows.join(' and ')}, with each supplier\u2019s price for it.`}</p>` : ''}${!ro && c.below ? c.below() : ''}`;
  }
  /** c: {get, set(list, done), routes, job, same, main(i): the route of the job becomes this one, wire(input): the suggestions of a place, esc, ro, title, page}. set's done: a place is
      complete, a stop came or went. Gives back a function that draws the list again when what it is made of changed (never under the cursor of somebody who types) */
  function edit(box, c) {
    box._c = c; const typing = () => { const a = root.document && root.document.activeElement; return !!a && box.contains(a) && a.matches('[data-via]'); };
    const draw = focus => { const h = html(box._c); if (h === box._h && box.childElementCount && !focus) return; box._h = h; box.innerHTML = h; if (box._c.wire) box.querySelectorAll('[data-via]').forEach(box._c.wire); const f = focus && box.querySelector(focus); if (f) f.focus({ preventScroll: true }); };
    if (!box.dataset.on) { box.dataset.on = '1'; const own = y => box._c.priced && box._c.priced(y) ? { own: true } : {}, cur = () => (box._c.get() || []).map(x => ({ ...x })), put = (L, focus) => { box._c.set(L, true); draw(focus); };
      box.addEventListener('click', e => { const b = e.target.closest('button'), d = b && b.dataset; if (!d) return; const L = cur();
        if (d.viaAdd) { const i = L.findIndex(x => !tidy(x.place)); if (i < 0) L.push({ kind: d.viaAdd, place: '' }); box._c.set(L, false); draw(`[data-via="${i < 0 ? L.length - 1 : i}"]`); }
        else if (d.viaKind && L[+d.i]) { L[+d.i].kind = d.viaKind; put(L, `[data-via-kind="${d.viaKind}"][data-i="${d.i}"]`); }
        else if (d.viaSee !== undefined) { const w = state(box._c).W.find(y => y.i === +d.viaSee); if (w) { box._c.show(w.is === 'main' ? '' : w.id); box._h = null; draw(`[data-via-see="${d.viaSee}"]`); } }
        else if (d.viaDel) { L.splice(+d.viaDel, 1); put(L, '[data-via-add]'); } });
      box.addEventListener('input', e => { const i = e.target.closest('[data-via]'); if (!i) return; const L = cur(); if (L[+i.dataset.via]) { L[+i.dataset.via].place = i.value; delete L[+i.dataset.via].route; } box._c.set(L, false); });
      box.addEventListener('change', e => { const t = e.target; if (t.closest('[data-via]')) { box._c.set(cur(), true); setTimeout(() => { if (!typing()) draw(); }, 0); return; } const w = t.closest('[data-via-way]'); if (!w) return;
        const S = state(box._c), i = +w.dataset.viaWay, x = S.W.find(y => y.i === i), back = `[data-via-way="${i}"]`, L = cur(); if (!x) return; const go = (to, ticked) => { box._c.set(S.own.map(y => ({ ...y.x })), true); box._c.main(to); const N = state(box._c), more = N.W.filter(y => y.is === 'stop' && y.v < 0 && ticked.has(y.i)).map(y => ({ kind: ticked.get(y.i) || y.kind, place: y.place, route: true, ...own(y) })); if (more.length) box._c.set([...cur(), ...more], true); box._h = null; draw(back); };
        if (x.is === 'stop') { const on = x.v < 0; if (!on) L.splice(x.v, 1); else if (L.length < MAX) L.push({ kind: x.kind, place: x.place, route: true, ...own(x) }); if (box._c.ticked) box._c.ticked(x, on); box._h = null; put(L, back); }
        // the job's own route unticked: another one that is ticked becomes it; alone, it stays
        else if (x.is === 'main') { const T = S.W.filter(y => y.is === 'stop' && y.v >= 0); if (T.length) go(T[0].i, new Map(T.slice(1).map(y => [y.i, S.V[y.v].kind]))); else { box._h = null; draw(back); } }
        else go(i, new Map()); }); }
    box._h = null; draw(); return () => { if (!typing()) draw(); };
  }
  /** the places to choose from, the likely ones first. S: [[places, the words beside them], ...]; not: places of the job itself. text: what is typed ('' for the whole list) */
  function choices(S, not, text, max) {
    const key = v => tidy(v).toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim(), no = new Set((not || []).map(key)), seen = new Map(), T = key(text).split(' ').filter(Boolean);
    for (const [L, tag] of S || []) for (const v of L || []) { const k = key(v); if (!/[A-Z]{2}/.test(k) || no.has(k) || seen.has(k)) continue; seen.set(k, { v: tidy(v), tag }); }
    return [...seen].filter(([k]) => T.every(t => k.split(' ').some(w => w.startsWith(t)) || k.includes(t) && t.length > 2)).map(([, x]) => x).slice(0, max || 12);
  }
  root.BMJobStops = { choices, NAME, WORD, ALSO, clean, count, kinds, fee, way, ways, SECTION, title, state, html, edit };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMJobStops;
})(typeof window !== 'undefined' ? window : globalThis);
