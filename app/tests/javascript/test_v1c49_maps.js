/* 1C49 · The route maps (Request, Quotation, a fee's details, the larger map): every name has its own place — the pins,
   the km tag, the two names, the ports, the towns and the state names never sit on top of each other or across the
   route line; the km tag is halfway along the route; a phone gets the map drawn for its own size; the land is drawn
   to the edges of the box. Synthetic places (public coordinates only); no company data. */
'use strict';
const path = require('path'), fs = require('fs'), vm = require('vm');
let pass = 0, fail = 0;
const check = (name, ok, detail) => { if (ok) pass++; else { fail++; console.log('FAIL', name, detail === undefined ? '' : JSON.stringify(detail).slice(0, 400)); } };
const web = f => fs.readFileSync(path.join(__dirname, '..', '..', 'web', f), 'utf8');

const store = {};
const ctx = { console, setTimeout, clearTimeout, URLSearchParams, Promise,
  localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } },
  document: { currentScript: null, head: { append() {} }, addEventListener() {}, querySelectorAll: () => [], documentElement: { getAttribute: () => 'light' } },
  addEventListener() {}, innerHeight: 800, innerWidth: 1200, fetch: () => Promise.reject(new Error('offline')) };
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(web('bm_places_data.js'), ctx); vm.runInContext(web('bm_places.js'), ctx);
const P = ctx.BMPlaces;

// a tiny SVG reader: the boxes of what is written on the map
const num = s => parseFloat(s);
function parse(html) {
  const out = { pins: [], names: [], tag: null, scale: null, towns: [] };
  for (const m of html.matchAll(/<g class="pin (a|b)" transform="translate\(([-\d.]+),([-\d.]+)\)">/g)) out.pins.push([num(m[2]), num(m[3])]);
  for (const m of html.matchAll(/<g class="lbl (a|b)"><text x="([-\d.]+)" y="([-\d.]+)" text-anchor="(start|end)" class="n">([^<]*)<\/text>/g)) out.names.push({ x: num(m[2]), y: num(m[3]), anchor: m[4], t: m[5] });
  const t = /<g class="midtag" transform="translate\(([-\d.]+),([-\d.]+)\)"><rect x="([-\d.]+)" y="([-\d.]+)" width="([-\d.]+)" height="22"/.exec(html);
  if (t) out.tag = { cx: num(t[1]), cy: num(t[2]), x0: num(t[1]) + num(t[3]), y0: num(t[2]) + num(t[4]), w: num(t[5]) };
  const s = /<g class="scale" transform="translate\(([-\d.]+),([-\d.]+)\)">/.exec(html); if (s) out.scale = [num(s[1]), num(s[2])];
  return out;
}
const A = { name: 'Boilermech, Subang', area: 'Selangor, Malaysia', lat: 3.03, lon: 101.584 };
const B = { name: 'Example Mill Site, Kuantan', area: 'Pahang, Malaysia', lat: 3.83, lon: 103.33 };
const straight = { km: 264.8, line: [[A.lat, A.lon], [B.lat, B.lon]], estimated: true };

// 1. the km tag sits halfway along a straight (two-point) line, not on B
{
  const h = P.mapHtml(straight, A, B, 760, 380, {}); const m = parse(h);
  const mid = [(m.pins[0][0] + m.pins[1][0]) / 2, (m.pins[0][1] + m.pins[1][1]) / 2];
  check('the km tag is halfway between the pins', m.tag && Math.hypot(m.tag.cx - mid[0], m.tag.cy - mid[1]) < 2, { tag: m.tag, mid });
  check('… and not on pin B', m.tag && Math.hypot(m.tag.cx - m.pins[1][0], m.tag.cy - m.pins[1][1]) > 60);
}
// 2. the names never cross the route line and stay inside the map, on wide and phone-size maps
const crosses = (R, p, q) => { // segment p→q against box R (Liang–Barsky)
  let t0 = 0, t1 = 1; const dx = q[0] - p[0], dy = q[1] - p[1];
  for (const [pp, qq] of [[-dx, p[0] - R[0]], [dx, R[2] - p[0]], [-dy, p[1] - R[1]], [dy, R[3] - p[1]]]) {
    if (pp === 0) { if (qq < 0) return false; continue; } const t = qq / pp; if (pp < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  } return true; };
for (const [w, h] of [[760, 380], [640, 380], [1280, 760], [304, 190], [330, 206]]) {
  for (const [a, b] of [[A, B], [B, A], [A, { name: 'Westports', area: 'Port Klang, Selangor', lat: 2.9488, lon: 101.3082 }]]) {
    const r = { km: 100, line: [[a.lat, a.lon], [b.lat, b.lon]] };
    const html = P.mapHtml(r, a, b, w, h, {}); const m = parse(html);
    const boxes = m.names.map(n => { const wd = n.t.length * 13 * 0.55; const x0 = n.anchor === 'start' ? n.x : n.x - wd; return [x0, n.y - 10, x0 + wd, n.y + 3]; });
    check(`two names drawn (${w}×${h})`, m.names.length === 2, m.names);
    check(`the names stay inside the map (${w}×${h}, ${a.name} → ${b.name})`, boxes.every(R => R[0] >= 0 && R[2] <= w + 2 && R[1] >= 0 && R[3] <= h), boxes);
    check(`the names do not cross the route (${w}×${h}, ${a.name} → ${b.name})`, boxes.every(R => !crosses(R, m.pins[0], m.pins[1])), { boxes, pins: m.pins });
    check(`the two names do not overlap (${w}×${h})`, !(boxes[0][0] < boxes[1][2] && boxes[0][2] > boxes[1][0] && boxes[0][1] < boxes[1][3] && boxes[0][3] > boxes[1][1]), boxes);
    if (m.tag) check(`the km tag does not cover a pin (${w}×${h})`, m.pins.every(p => !(p[0] > m.tag.x0 - 10 && p[0] < m.tag.x0 + m.tag.w + 10 && p[1] > m.tag.y0 - 10 && p[1] < m.tag.y0 + 32)), { tag: m.tag, pins: m.pins });
    if (m.scale) { const S = [m.scale[0] - 6, m.scale[1] - 17, m.scale[0] + 120, m.scale[1] + 7]; check(`the scale bar keeps off the pins (${w}×${h})`, m.pins.every(p => !(p[0] > S[0] - 12 && p[0] < S[2] + 12 && p[1] > S[1] - 12 && p[1] < S[3] + 12)), { scale: m.scale, pins: m.pins }); }
  }
}
// 3. the code: placed labels, the whole box drawn, a phone redraw, the larger map full screen on a phone
const src = web('bm_places.js'), css = web('bm_places.css');
check('names are placed against the route and each other', src.includes('const crosses=R=>segs.some(') && src.includes('const free=(R,g=2)=>!boxes.some(B=>ov(R,B,g));'));
check('towns try four sides, else stay off the map', src.includes("['middle',p[0],p[1]-7,") && src.includes('const pick=sidesT.find(([,,,R])=>inside(R)&&free(R,3)&&!crosses(R));if(!pick)continue;'));
check('state names give way to the towns and the route', src.includes("if(!inside(R)||!free(R,3)||(k!=='c'&&crosses(R)))continue;"));
check('the land is drawn to the corners of the box', src.includes('vLa1=Math.max(la1,LA(oy-80))') && !src.includes('vLa1=la1+30/2**z'));
check('a box much smaller or larger than the drawing is drawn again for its size', src.includes('Math.abs(nw-w)/w>0.22') && src.includes('Math.max(300,cw)'));
check('a phone card keeps the map inside the screen', css.includes('.bmp-body{grid-template-columns:minmax(0,1fr)}') && css.includes('.bmp-body>*,.bmp-stats>*{min-width:0}'));
check('the names on a phone may take two lines, the km one', css.includes('-webkit-line-clamp:2') && css.includes('.bmp-arrow em{white-space:nowrap'));
check('the larger map fills a phone screen', /@media \(max-width:640px\)\{\.bmp-overlay\{padding:0;place-items:stretch\}\.bmp-sheet\{width:100vw;height:100dvh/.test(css));
const idx = web('index.html'), qh = web('quotation_workbench.html');
check('the pages load the new map files', /bm_places\.js\?v=1C(49|[5-9]\d)/.test(idx) && /bm_places\.css\?v=1C(49|[5-9]\d)/.test(idx) && /bm_places\.js\?v=1C(49|[5-9]\d)/.test(qh) && /const V='1C(49|[5-9]\d)'/.test(web('request_view.js')));

// 4. the Insights cost map on a phone; no empty bands
const icss = web('insights_map3d.css'), ijs = web('insights_map3d.js');
check('no empty yellow band above the cost map', icss.includes('.bmm-jnote[hidden]{display:none!important}'));
check('the hidden "Source" filter stays hidden', idx.includes('.bm-v1c-hidden[hidden]{display:none!important}'));
check('the cost map has a phone layout', icss.includes('/* 1C49 · the cost map on a phone') && icss.includes('.bmm-ctrl>button[data-c="auto"]{display:none}') && icss.includes('.bmm .bmm-scan small{font-size:9px'));
check('a phone starts with the layer list folded', ijs.includes("if(sv.lyrOpen===undefined&&window.matchMedia&&matchMedia('(max-width:640px)').matches)st.lyrOpen=false"));
check('the cost map loads fresh', /insights_map3d\.js\?v=1C(49|[5-9]\d)/.test(idx) && /insights_map3d\.css\?v=1C(49|[5-9]\d)/.test(idx));

// 5. one page at a time, whatever opens it
check('the last page switch closes the pages that open themselves', idx.includes('<script id="bm-1c49-view-guard">') && idx.indexOf('bm-1c49-view-guard') > idx.indexOf('bm-v100-verification-route'));
check('… and keeps a page the account may not open closed', /if\(tab&&tab\.classList\.contains\('bm-access-denied'\)\)return;/.test(idx));
check('… and opens the Excel Import Center the way its tab does', idx.includes("if(name==='land'&&L&&tab){tab.click();return}"));

console.log(`V1C49 MAP TESTS: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
