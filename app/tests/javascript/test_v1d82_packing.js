// 1D82 · the best plan: lists cut out of full containers, so the number that is enough is known. The planner does not know it and has to find it (or do with fewer). Every plan is
// measured again by itself, without a function of the planner. Synthetic lists only
const fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 500)); } };
global.window = globalThis; require(W + 'packing_load.js'); const P = require(W + 'packing_lorry.js'), C = P.CONTAINERS, GAP = .03;
/** what is wrong with a plan, in words; [] when nothing is */
function wrong(boxes, R) {
  const bad = [], seen = new Map(), key = b => `${b.i}:${b.k}:${b.label || b.id}`, E = 1e-3;
  for (const l of R.lorries) {
    const V = C.find(c => c.id === l.type); let kg = 0, mx = 0; const all = [];
    for (const s of l.stacks) s.boxes.forEach((b, k) => { const a = s.at[k], x = s.x + a.x, y = s.y + a.y; all.push({ b, x, y, z: a.z, l: a.l, w: a.w, h: b.H, on: a.on, s, k }); });
    for (const q of all) {
      const b = q.b; seen.set(key(b), (seen.get(key(b)) || 0) + 1); kg += b.kg; mx += b.kg * (q.x + q.l / 2);
      if (Math.abs(q.l * q.w - b.L * b.W) > 1e-6) bad.push(b.id + ' is not its own size');
      const wide = V.open === 'rack' ? Math.max(V.deckW, Math.min(V.permitW, Math.max(...all.map(p => Math.min(p.b.L, p.b.W))))) : V.deckW;
      if (q.x < -E || q.x + q.l > V.deckL + E || q.y < -E || q.y + q.w > wide + E) bad.push(b.id + ' stands outside ' + V.name);
      const top = q.z + q.h; if (!V.open && top > Math.min(V.innerH, V.doorH) + E) bad.push(b.id + ' is higher than the door of ' + V.name);
      if (!V.open && Math.min(b.L, b.W) > V.doorW + E) bad.push(b.id + ' is wider than the door');
      if (V.open && top > V.maxH + E) bad.push(b.id + ' is too high');
      if (q.on >= 0) { const u = all.find(p => p.s === q.s && p.k === q.on); if (Math.abs(u.z + u.h - q.z) > E) bad.push(b.id + ' floats'); if (q.x < u.x - .031 || q.y < u.y - .031 || q.x + q.l > u.x + u.l + .031 || q.y + q.w > u.y + u.w + .031) bad.push(b.id + ' hangs over ' + u.b.id); if (b.kg > u.b.kg + E) bad.push(b.id + ' is heavier than what it stands on'); if (u.b.rule === 'alone' || u.b.rule === 'top' || b.rule === 'alone') bad.push(b.id + ' may not stand on ' + u.b.id); }
      else if (q.z > E) bad.push(b.id + ' stands on nothing');
    }
    for (let i = 0; i < all.length; i++) for (let j = 0; j < i; j++) { const a = all[i], b = all[j]; if (a.x < b.x + b.l - E && b.x < a.x + a.l - E && a.y < b.y + b.w - E && b.y < a.y + a.w - E && a.z < b.z + b.h - E && b.z < a.z + a.h - E) bad.push(a.b.id + ' and ' + b.b.id + ' are in one place'); }
    if (kg > V.payload + 1) bad.push(V.name + ' is over its payload'); if (kg > 0 && (mx / kg < V.deckL * .4 - .01 || mx / kg > V.deckL * .6 + .01)) bad.push('the weight of a ' + V.name + ' is at one end');
  }
  for (const b of boxes) { const n = (seen.get(key(b)) || 0) + R.left.filter(x => key(x.b) === key(b)).length; if (n !== 1) bad.push(b.id + ' is in the plan ' + n + ' times'); }
  return bad;
}

/** N containers, each cut into 6 to 14 stacks of one or two packages that fill it; the weight over the middle */
function known(seed, o) {
  let s = (seed * 48271 + 11) % 2147483647; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647, dn = v => Math.floor(v * 100 + 1e-6) / 100, T = o.type, out = [], maxH = Math.min(T.innerH, T.doorH) - .02;
  for (let c = 0; c < o.n; c++) { let good = null;
    for (let tries = 0; tries < 400 && !good; tries++) {
      const parts = [{ x: 0, y: 0, w: T.deckL + GAP, h: T.deckW + GAP }], min = .8, want = 6 + Math.floor(rnd() * 9);
      for (let g = 0; g < 200 && parts.length < want; g++) { const k = Math.floor(rnd() * parts.length), p = parts[k], ww = p.w > 2 * min, hh = p.h > 2 * min; if (!ww && !hh) continue; const v = ww && (!hh || rnd() < p.w / (p.w + p.h * 1.4)), L = v ? p.w : p.h, q = min + rnd() * (L - 2 * min);
        parts.splice(k, 1, v ? { ...p, w: q } : { ...p, h: q }, v ? { ...p, x: p.x + q, w: p.w - q } : { ...p, y: p.y + q, h: p.h - q }); }
      const S = parts.map(p => { let l = dn(p.w - GAP - (o.slack || 0) * rnd() * .2), w = dn(p.h - GAP - (o.slack || 0) * rnd() * .1); if (Math.min(l, w) > T.doorW) { if (l < w) l = T.doorW; else w = T.doorW; } const nar = Math.min(l, w), top = Math.min(maxH, 2.2 * nar), two = rnd() < .5 && top > 1, h1 = dn(.4 + rnd() * (top - .8)), h2 = dn(Math.min(top - h1, 1.5 * nar));
        return { ...p, l, w, area: l * w, b: two && h2 > .25 ? [{ h: h1 }, { h: h2 }] : [{ h: dn(Math.min(maxH, .5 + rnd() * (maxH - .5))) }] }; });
      const A = S.reduce((a, x) => a + x.area, 0);
      for (const x of S) { const kg = T.payload * o.fill * x.area / A * (.55 + rnd() * .9); if (x.b.length > 1) { const up = Math.min(.2 + rnd() * .28, .48) * kg; x.b[0].kg = Math.round(kg - up); x.b[1].kg = Math.max(20, Math.round(Math.min(up, kg - up, 1400 * x.area))); } else x.b[0].kg = Math.round(kg); x.kg = x.b.reduce((a, b) => a + b.kg, 0); }
      const kg = S.reduce((a, x) => a + x.kg, 0), mx = S.reduce((a, x) => a + x.kg * (x.x + x.l / 2), 0) / kg, my = S.reduce((a, x) => a + x.kg * (x.y + x.w / 2), 0) / kg;
      if (kg <= T.payload && Math.abs(mx - T.deckL / 2) < T.deckL * .08 && Math.abs(my - T.deckW / 2) < T.deckW * .08) good = S; }
    for (const x of good) for (const b of x.b) out.push({ L: Math.max(x.l, x.w), W: Math.min(x.l, x.w), H: b.h, kg: b.kg, rule: x.b.length > 1 || rnd() < .5 ? 'stack' : 'alone' }); }
  for (let k = out.length - 1; k > 0; k--) { const j = Math.floor(rnd() * (k + 1)); [out[k], out[j]] = [out[j], out[k]]; }
  return out.map((b, i) => ({ i, k: 0, n: 1, id: 'P-' + (i + 1), label: 'P-' + (i + 1), sec: '', desc: '', ptype: 'CRATE', base: true, ...b }));
}
const only = id => C.map(t => ({ ...t, on: t.id === id })), H = C.find(t => t.id === 'c40h'), S20 = C.find(t => t.id === 'c20');
let more = 0, all = 0;
for (const [name, o, seeds] of [['one full container', { n: 1, type: H, fill: .6 }, [1, 2, 3, 4, 5, 6]], ['two full containers', { n: 2, type: H, fill: .7 }, [1, 2, 3]], ['three, a little room in each', { n: 3, type: H, fill: .7, slack: .5 }, [1, 2]], ['four 20ft', { n: 4, type: S20, fill: .5, slack: .5 }, [1, 2]]])
  for (const s of seeds) { const B = known(s * 100 + name.length, o), R = P.optimize(B, only(o.type.id), { ms: 2500 }), bad = wrong(B, R); all += o.n; more += Math.max(0, R.lorries.length - o.n);
    check(`${name}, list ${s}: every rule kept`, !bad.length && !R.left.length, bad.slice(0, 4)); check(`${name}, list ${s}: at most one more than is known to do`, R.lorries.length <= o.n + 1, [R.lorries.length, o.n, B.length]); check(`${name}, list ${s}: not fewer than the least possible`, R.lorries.length >= P.leastOf(R.bound));
    // kept and opened again: every package where it stood, without a search
    const G = R.lorries.map(P.groupOf), X = P.fixed(B, only(o.type.id), JSON.parse(JSON.stringify(G))); check(`${name}, list ${s}: opened again the same`, X.ok && X.lorries.length === R.lorries.length && !wrong(B, X).length, X.why);
    if (X.ok) { const at = Q => new Map(Q.lorries.flatMap(l => l.stacks.map(t => [t.boxes[0].label, [t.x, t.y].map(v => Math.round(v * 200))]))), a = at(R), b = at(X); let moved = 0; for (const [k, v] of a) if (b.has(k) && Math.hypot(v[0] - b.get(k)[0], v[1] - b.get(k)[1]) > 3) moved++; check(`${name}, list ${s}: nothing moved when it is opened again`, moved === 0, moved); } }
check('of all these containers hardly one more than is known to do', more <= 2, [more, all]);
// a plan kept, with packages taken out of it: what stood on one of them stands on what is under it, or on the deck in its place
{ const box = (i, L, Wd, Hh, kg) => ({ i, k: 0, n: 1, id: 'Q-' + i, label: 'Q-' + i, L, W: Wd, H: Hh, kg, rule: 'stack', sec: '', desc: '', ptype: 'CRATE', base: true }), B = [];
  for (let i = 0; i < 26; i++) B.push(box(i, 2.2, 1.12, .8, 900 - i)); const R = P.optimize(B, only('c40h'), { ms: 600 }), gone = new Set(['Q-0', 'Q-3', 'Q-7', 'Q-12']), rest = B.filter(b => !gone.has(b.label));
  const G = R.lorries.map(l => P.groupOf(l, b => gone.has(b.label))).filter(g => g.keys.length), X = P.fixed(rest, only('c40h'), JSON.parse(JSON.stringify(G)));
  check('a plan with packages taken out still stands', X.ok && !X.left.length && !wrong(rest, X).length, X.why || wrong(rest, X).slice(0, 3)); check('a position for every stack on the deck', G.every(g => g.pos.length === g.on.filter(x => x < 0).length)); }
// not enough lorries of a type: what is left out when the plan is kept is no fault when it is opened again; a special one that was brought in is not counted against "How many"
{ const box = (i, L, Wd, Hh, kg) => ({ i, k: 0, n: 1, id: 'R-' + i, label: 'R-' + i, L, W: Wd, H: Hh, kg, rule: 'alone', sec: '', desc: '', ptype: 'CRATE', base: true }), B = [...Array(14)].map((_, i) => box(i, 5.8, 2.2, 2, 3000));
  const F = C.map(t => ({ ...t, on: t.id === 'c40', count: t.id === 'c40' ? 3 : t.open ? 0 : null })), R = P.optimize(B, F, { ms: 600 }), G = JSON.parse(JSON.stringify(R.lorries.map(l => P.groupOf(l))));
  check('three containers there are, three are used, the rest is left out', R.lorries.length === 3 && R.left.length === 14 - R.lorries.reduce((a, l) => a + l.n, 0) && R.left.length > 0, [R.lorries.length, R.left.length]);
  check('opened again with what was left out', P.fixed(B, F, G, { left: new Set(R.left.map(x => P.boxKey(x.b))) }).ok && !P.fixed(B, F, G).ok);
  const wide = [box(0, 4.7, 3.6, 2, 7000)], Q = P.optimize(wide, F, { ms: 300 }), X = P.fixed(wide, F, Q.lorries.map(l => P.groupOf(l))); check('a flat rack that was brought in opens again', Q.lorries.length === 1 && X.ok, X.why); }
// Combine: the order in which the packages are asked no longer decides how much is saved
{ const vm = require('vm'); global.document = { addEventListener() {}, documentElement: { dataset: {} } }; global.localStorage = { getItem: () => null, setItem() {} }; vm.runInThisContext(fs.readFileSync(W + 'packing_combine.js', 'utf8')); const find = l => { const r = globalThis.BMPackCombine.find(l, null); return r.steps || r; };
  const crate = (id, n, per, L = 1.2, Wd = 1, Hh = 1) => ({ id, n, L, W: Wd, H: Hh, kg: n * per * 3, ptype: 'CRATE', sec: 'REFRACTORY', cat: 'REFRACTORY', pickup: 'A', items: [{ desc: 'SK 34 FIREBRICKS', qty: n * per, uom: 'PCS' }] });
  // full: 300 a crate. 20 %, 25 %, 30 %, 50 % and 60 % go into two crates (60 + 30, 50 + 25 + 20); the emptiest first into the one it fills best saves only two of them
  const list = { label: 'x', packages: [crate('F', 3, 300), ...[60, 75, 90, 150, 180].map((q, i) => crate('G-' + (i + 1), 1, q))] }, S = find(list), saved = S.reduce((a, x) => a + x.pkgs, 0);
  check('no crate is filled over 95 %', S.every(x => x.after <= .95 + 1e-9), S.map(x => x.after)); check('three crates are saved', saved === 3, S.map(x => [x.hostId, x.guestIds, x.after])); check('the same list, the same answer', JSON.stringify(find(list).map(x => x.id)) === JSON.stringify(S.map(x => x.id)));
  const used = new Set(); check('no crate in two steps', S.every(x => [x.hostId, ...x.guestIds].every(k => !used.has(k) && used.add(k)))); }
// the page: the answer first, the choices behind one line; a list without sizes says so in words
const lp = fs.readFileSync(W + 'packing_loadplan.js', 'utf8'), css = fs.readFileSync(W + 'packing_loadplan.css', 'utf8');
check('the lorry types and the container sizes are folded', /la-choose/.test(lp) && /Choose the lorries, or plan it after combining/.test(lp) && /Choose the container sizes, or plan it after combining/.test(lp));
check('no template mark in plain quotes', !/'[^'`\n]*\$\{U\(\)[^'`\n]*'\s*;/.test(lp)); check('the lorries of a long list stand in rows, nothing is pushed out to the side', /\.lp-strip\{display:flex;flex-wrap:wrap/.test(css) && !/\.lp-strip\{[^}]*overflow-x/.test(css));
check('the longer search goes on in rounds from the best plan so far', /round\(n\+1,groups,now\)/.test(lp) && /else DEEP\.get\(key\)\.state='done'/.test(lp));
console.log(`test_v1d82_packing: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
