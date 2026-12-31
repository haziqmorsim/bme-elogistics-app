// 1D66 · AI advice: the containers a list needs. Every plan is measured here again, by itself, without a function of the planner: each package once, inside, through the door, on what
// carries it, nothing in the same place, the payload and the middle of the weight. Synthetic lists only
const fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 500)); } };
global.window = globalThis; require(W + 'packing_load.js'); const P = require(W + 'packing_lorry.js'), C = P.CONTAINERS;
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
let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, r = (a, b) => Math.round((a + rnd() * (b - a)) * 100) / 100, rules = ['stack', 'stack', 'stack', 'top', 'alone'];
const box = (i, L, W1, H, kg, rule) => ({ i, k: 0, n: 1, id: 'P-' + i, label: 'P-' + i, L: Math.max(L, W1), W: Math.min(L, W1), H, kg, rule: rule || 'stack', sec: '', desc: '', ptype: 'CRATE', base: true });
for (let t = 0; t < 14; t++) { const B = [...Array(10 + t * 5)].map((_, i) => { const big = rnd() < .12; return big ? box(i, r(3, 11), r(1.5, 4), r(.5, 3.8), r(900, 20000), 'alone') : box(i, r(.8, 6), r(.6, 2.3), r(.4, 2.5), r(80, 2600), rules[Math.floor(rnd() * 5)]); });
  const R = P.optimize(B, C, { ms: 700 }), bad = wrong(B, R); check('a mixed list, measured again: ' + t, !bad.length, bad.slice(0, 4)); check('not fewer than the least possible: ' + t, R.lorries.length >= P.leastOf(R.bound), [R.lorries.length, R.bound]);
  const X = P.fixed(B, C, R.lorries.map(P.groupOf)); check('kept and opened again: the same containers: ' + t, X.ok && X.lorries.length === R.lorries.length && !wrong(B, X).length, X.why); }
const names = R => R.lorries.map(l => l.name).sort().join(', '), opt = (B, o) => P.optimize(B, o && o.F || C, { ms: 700, ...o });
check('a crate 2.45 m high: a high cube', names(opt([box(0, 3, 2, 2.45, 900)])) === "40' HC", names(opt([box(0, 3, 2, 2.45, 900)])));
check('one small crate: a 20ft', names(opt([box(0, 2, 1, 1, 900)])) === "20' GP"); check('3.6 m wide: a flat rack', /flat rack/.test(names(opt([box(0, 4.7, 3.6, 2, 7000, 'alone')]))));
check('3 m high and narrow: an open top or a flat rack', /open top|flat rack/.test(names(opt([box(0, 8, 2, 3, 7000, 'alone')])))); check('14 m long: on none, and it says so', /break bulk/.test((opt([box(0, 14, 2, 2, 7000, 'alone')]).left[0] || {}).why || ''));
{ const R = opt([box(0, 4.7, 3.6, 2, 7000, 'alone'), ...[1, 2, 3].map(i => box(i, 1.2, 1, 1, 400))]), rack = R.lorries.find(l => l.V.open); check('a flat rack carries only what needs it', rack.boxes.length === 1 && R.lorries.length === 2); }
{ const B = [...Array(26)].map((_, i) => box(i, r(2, 6), r(1, 2.3), r(1, 2.2), r(500, 4000), rules[i % 5])), only = id => C.map(t => ({ ...t, on: t.id === id })), a = opt(B, { F: only('c40h') }), b = opt(B, { F: only('c20') }); check('one size only, when it is asked', a.lorries.every(l => l.type === 'c40h') && b.lorries.every(l => l.type === 'c20' || l.V.open));
  const q = opt(B), again = opt(B, { deep: true, seed: 991, from: q.lorries.map(P.groupOf), ms: 1200 }); check('looked at again from a plan: never worse', P.scoreOf(again) <= P.scoreOf(q) + 1e-6 && !wrong(B, again).length, [P.scoreOf(q), P.scoreOf(again)]);
  const s1 = opt(B, { deep: true, seed: 5, ms: 900 }), s2 = opt(B, { deep: true, seed: 5, ms: 900 }); check('the same start gives the same plan', names(s1) === names(s2)); }
const lp = fs.readFileSync(W + 'packing_loadplan.js', 'utf8'), pg = fs.readFileSync(W + 'packing_page.js', 'utf8'), cb = fs.readFileSync(W + 'packing_combine.js', 'utf8');
check('AI advice in the place of Packages, which open from it', />AI advice<\/button>/.test(pg) && !/role="tab" data-tab="photos"/.test(pg) && /data-tab="photos">Open the packages/.test(pg)); check('saved, undone, checked again', /data-lp-savep/.test(lp) && /data-lp-unsave/.test(lp) && /from,ms:30000/.test(lp) && /'\/advice'/.test(lp));
check('worked out in a worker', /new Worker\(/.test(lp) && /if\(!canWork\(\)\)/.test(lp)); check('Combine says what it saves', /As it is<\/th><th>Packed better/.test(cb) && /LP\.pair\(/.test(cb)); check('English only', ![lp, pg, cb].some(s => /[\u4e00-\u9fff]/.test(s)));
console.log(`V1D66 TESTS: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
