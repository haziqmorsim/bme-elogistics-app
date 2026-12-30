/* BoilerMech 1D55 (asked) . a Local job whose lorry loads or unloads somewhere else on the way: Boilermech, then a fabricator, then the mill. The stops stand with the job
   (meta.via = [{kind: 'pick' | 'drop', place}]) and each kind has a row in the worksheet, "Additional pick-up point", with every haulier's own price for it.

     BMJobStops.clean(list)            the stops that name a place, at most 8
     BMJobStops.count(list)            {pick, drop}: how many of each
     BMJobStops.kinds(name)            the kinds a fee is for: "Additional pick up / drop point" is for both; [] for any other fee
     BMJobStops.fee(extras, kind)      the extra of a haulier's paper for such a stop, or null
     BMJobStops.way(from, list, to)    "Boilermech, Subang -> Example Works, Kapar -> Example Mill, Kulim"
     BMJobStops.html(list, esc, ro)    the fields; BMJobStops.edit(box, get, set, wire) makes them work                                                                 */
(function (root) {
  'use strict';
  const NAME = { pick: 'Additional pick-up point', drop: 'Additional drop-off point' }, WORD = { pick: 'Pick-up point', drop: 'Drop-off point' }, ALSO = { pick: 'Also pick up at', drop: 'Also drop off at' }, MAX = 8;
  const tidy = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, 160);
  const clean = L => (Array.isArray(L) ? L : []).filter(x => x && typeof x === 'object').map(x => ({ kind: x.kind === 'drop' ? 'drop' : 'pick', place: tidy(x.place) })).filter(x => x.place).slice(0, MAX);
  const count = L => clean(L).reduce((n, x) => (n[x.kind]++, n), { pick: 0, drop: 0 });
  const MORE = /\b(?:add(?:ition(?:al)?|'?l)?|extra|multi(?:ple)?|another|second|2nd|each|every|per|more|points?|places?|locations?|stops?)\b/i, NOT = /\b(?:cancel\w*|wait\w*|overtime|detention|demurrage|fork\s*lift|crane|labou?r|escort|permit|storage|tarp\w*|insur\w*)\b/i;
  const PICK = /\bpick\s*-?\s*ups?\b|\bcollections?\b|\b(?:loading|collecting)\s+(?:points?|places?|locations?|stops?)\b/i, DROP = /\bdrops?(?:\s*-?\s*offs?)?\b|\b(?:unloading|delivery|discharg\w*)\s+(?:points?|places?|locations?|stops?)\b/i;
  const ANY = /\b(?:add(?:ition(?:al)?|'?l)?|extra|multi(?:ple)?|another)\s+(?:points?|stops?|locations?|places?)\b/i;   // "Additional point", "Extra stop": for either
  function kinds(name) { const s = String(name || ''); if (NOT.test(s) || !MORE.test(s)) return []; const L = [PICK.test(s) && 'pick', DROP.test(s) && 'drop'].filter(Boolean); return L.length ? L : ANY.test(s) ? ['pick', 'drop'] : []; }
  const fee = (extras, kind) => { const L = (extras || []).filter(e => e && parseFloat(e.rate) > 0 && e.uom !== '%' && kinds(e.type).includes(kind)); return L.find(e => kinds(e.type).length === 1) || L[0] || null; };
  const way = (a, L, b) => [tidy(a), ...clean(L).map(x => x.place), tidy(b)].filter(Boolean).join(' \u2192 ');
  function html(L, esc, ro) {
    const list = Array.isArray(L) ? L : [], add = k => `<button type="button" class="js-add" data-via-add="${k}">+ ${WORD[k]}</button>`;
    return `${list.map((x, i) => `<div class="js-row"><label>${WORD[x.kind] || WORD.pick}<input data-via="${i}" value="${esc(x.place || '')}" maxlength="160" placeholder="Choose a place, or type it" autocomplete="off"${ro ? ' disabled' : ''}></label>${ro ? '' : `<button type="button" class="js-pick" data-via-pick="${i}" aria-label="Choose the place from a list">Choose</button><button type="button" class="js-del" data-via-del="${i}" aria-label="Remove this stop">Remove</button>`}</div>`).join('')}${ro ? '' : `<div class="js-adds"><span>${list.length ? '' : 'Another stop on the way?'}</span>${list.length < MAX ? add('pick') + add('drop') : ''}</div>`}`;
  }
  /** get(): the list as it is typed (also the empty ones); set(list, done): done when a place is complete, a stop is gone. wire(input): the suggestions of a place */
  function edit(box, get, set, wire, esc, ro) {
    const draw = focus => { box.innerHTML = html(get(), esc, ro && ro()); const I = [...box.querySelectorAll('[data-via]')]; if (wire) I.forEach(wire); if (focus != null && I[focus]) I[focus].focus(); };
    if (!box.dataset.on) { box.dataset.on = '1';
      box.addEventListener('click', e => { const a = e.target.closest('[data-via-add]'), d = e.target.closest('[data-via-del]'), c = e.target.closest('[data-via-pick]'); if (c) { const i = box.querySelector(`[data-via="${c.dataset.viaPick}"]`); if (i) { i._all = true; i._quiet = false; i.focus(); if (root.BMPick && root.BMPick.show) root.BMPick.show(i); } return; } if (!a && !d) return; const L = [...(get() || [])]; if (a) L.push({ kind: a.dataset.viaAdd, place: '' }); else L.splice(+d.dataset.viaDel, 1); set(L, !!d); draw(a ? L.length - 1 : null); });
      box.addEventListener('input', e => { const i = e.target.closest('[data-via]'); if (!i) return; i._all = false; const L = (get() || []).map(x => ({ ...x })); if (L[+i.dataset.via]) L[+i.dataset.via].place = i.value; set(L, false); });
      box.addEventListener('change', e => { if (e.target.closest('[data-via]')) set(get() || [], true); }); }
    draw(); return draw;
  }
  /** the places to choose from, the likely ones first. S: [[places, the words beside them], ...]; not: places of the job itself. text: what is typed ('' for the whole list) */
  function choices(S, not, text, max) {
    const key = v => tidy(v).toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim(), no = new Set((not || []).map(key)), seen = new Map(), T = key(text).split(' ').filter(Boolean);
    for (const [L, tag] of S || []) for (const v of L || []) { const k = key(v); if (!/[A-Z]{2}/.test(k) || no.has(k) || seen.has(k)) continue; seen.set(k, { v: tidy(v), tag }); }
    return [...seen].filter(([k]) => T.every(t => k.split(' ').some(w => w.startsWith(t)) || k.includes(t) && t.length > 2)).map(([, x]) => x).slice(0, max || 12);
  }
  root.BMJobStops = { choices, NAME, WORD, ALSO, clean, count, kinds, fee, way, html, edit };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMJobStops;
})(typeof window !== 'undefined' ? window : globalThis);
