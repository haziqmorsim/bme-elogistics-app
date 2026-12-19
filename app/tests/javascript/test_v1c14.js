// V1C·14: the intro as one bright miniature world (bm3d_diorama.js) — one map, one brand colour, the camera glides,
// and one boiler travels the whole journey: lowered onto the low-loader, over the hills, on board, across the sea,
// discharged and set on its foundation. Checked without a GPU (a stand-in engine records what is built).
const fs=require('fs'),assert=require('assert');
global.window=global;global.document={createElement:()=>({getContext:()=>null})};
const R=__dirname+'/../../';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
require(R+'web/bm3d.js');require(R+'web/bm3d_cine.js');require(R+'web/bm3d_diorama.js');
const B3=window.BM3D;let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── the world builds, with the same interface as the dusk film
const meshes=[];const mk=()=>({children:[],add(c){this.children.push(c)},remove(){},position:[0,0,0],rotation:[0,0,0],scale:[1,1,1],visible:true,
  set(p,r,s){if(p)this.position=p.slice();if(r)this.rotation=r.slice();if(s)this.scale=typeof s==='number'?[s,s,s]:s.slice();return this}});
const eng={theme:{},cam:{eye:[0,0,0],target:[0,0,0],up:[0,1,0],fov:45,near:.1,far:100},mesh(g,m){const o=Object.assign(mk(),{geo:g,mat:m||{}});meshes.push(o);return o},group:mk,add(){},sky:{top:'#000'}};
ok(typeof B3.cine.diorama==='function'&&typeof B3.cine.logistics==='function','the bright map and the dusk film are both available');
const w=B3.cine.diorama(eng,{theme:'day'});
ok(w.day===true&&w.glide===true&&Array.isArray(w.cuts)&&w.cuts.length===0,'one place: no cuts, the camera glides');
ok(w.chapters.length===6&&w.chapters.every((c,i)=>Math.abs(c.t-i/6)<1e-9),'six chapters, evenly spread');
ok(['update','camera','overview','shot'].every(k=>typeof w[k]==='function'),'same interface as the film');
ok(eng.sky===null&&eng.cam.fov<=26,'a map from above: no sky, a long lens');
const T=eng.theme;ok(T.cine&&T.cine.letter===0&&T.cine.rays===0&&T.cine.tilt===0,'no letterbox, no light shafts, sharp everywhere (1C88: the tilt-shift blur is gone)');
ok(T.ao>0&&T.shadow&&T.shadow.strength<=.8&&T.grade.exposure>1,'daylight: contact shading, shadows that read (1C80: deeper than before), bright exposure');
let verts=0;for(const m of meshes)if(m.geo&&m.geo.pos)verts+=m.geo.pos.length/3;
ok(verts>150000&&verts<900000,'a rich map within a sensible budget ('+verts+' vertices)');
const sea=meshes.filter(m=>m.mat.type==='water');ok(sea.length>=1&&sea.some(m=>m.mat.cells>0),'the sea has its drifting light cells');
ok(meshes.some(m=>m.mat.type==='std'&&m.geo&&m.geo.col),'models carry their own colours');

// ── one boiler through the whole journey, never jumping
// sampled finely, continuous motion gives small steps however fast it is (the sea crossing takes a few seconds);
// a jump would stay large at any resolution
const S=w._story;const d3=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]);let worst=0,prev=S(0).boiler,finite=true;
for(let k=.0005;k<=1.0000001;k+=.0005){const b=S(Math.min(1,k)).boiler;if(!b.every(Number.isFinite))finite=false;worst=Math.max(worst,d3(b,prev));prev=b}
ok(finite,'the boiler is always somewhere');
ok(worst<9,'the boiler never jumps between two moments of the film (largest step '+worst.toFixed(1)+' m per 1/2000 of the film)');
{const s0=S(0);ok(s0.boiler[1]>3.98+5&&Math.hypot(s0.boiler[0]-s0.tA[0],s0.boiler[2]-s0.tA[2])<3,'at the start it hangs from the yard gantry above the trailer');
 const s1=S(.25);ok(Math.hypot(s1.boiler[0]-s1.tA[0],s1.boiler[2]-s1.tA[2])<3&&s1.boiler[1]<5,'over the hills it rides on the low-loader');
 const s2=S(.5);ok(Math.abs(s2.boiler[0]-590)<1&&Math.abs(s2.boiler[2]-63)<1&&s2.boiler[1]>11,'at Port Klang it is on board, on the hatch');
 const s3=S(.58);ok(s3.boiler[0]>700&&s3.boiler[0]<1200&&Math.abs(s3.boiler[0]-s3.ship[0])<1,'at sea it sails with the ship');
 const s4=S(4/6-.0001);ok(Math.abs(s4.ship[0]-1290)<1,'the ship berths at the port of discharge');
 const s5=S(.8);ok(Math.hypot(s5.boiler[0]-s5.tB[0],s5.boiler[2]-s5.tB[2])<3,'then it rides on the second low-loader');
 const s6=S(1);ok(Math.abs(s6.boiler[0]-1575)<.2&&Math.abs(s6.boiler[2]+34)<.2&&Math.abs(s6.boiler[1]-3.95)<.2,'and ends on its foundation at the mill')}
// the cranes take part: a hook over the load during each lift
ok(S(.03).hook&&S(.42).sts&&S(.7).mhc&&S(.93).cr,'gantry, ship-to-shore crane, harbour crane and crawler crane each make their lift');

// ── one camera direction for the whole film, always above the map
{const dirs=[];for(let k=.01;k<1;k+=.04){const c=w.camera(k);ok(c.eye.every(Number.isFinite)&&c.target.every(Number.isFinite),'camera at k='+k.toFixed(2));
   const v=[c.eye[0]-c.target[0],c.eye[1]-c.target[1],c.eye[2]-c.target[2]],l=Math.hypot(...v);dirs.push(v.map(x=>x/l));ok(v[1]/l>.55,'looking down on the map')}
 const ref=dirs[0];ok(dirs.every(d=>d[0]*ref[0]+d[1]*ref[1]+d[2]*ref[2]>.98),'the same direction in every chapter (a map, not a fly-through)');
 const o=w.overview(3);ok(Math.hypot(o.eye[0]-o.target[0],o.eye[1]-o.target[1],o.eye[2]-o.target[2])>500,'the opening and closing views are wide')}
w.update(1);w.update(30);ok(true,'the map animates (traffic, ships, cranes) without errors');

// ── engine additions
{const src=read('bm3d.js');
 ok(/float cells\(vec2 p,float t\)/.test(src)&&/uCells,uCellS/.test(src)&&/for\(int y=-1;y<=1;y\+\+\)\{for\(int x=-1;x<=1;x\+\+\)/.test(src),'water: light cells with constant loop bounds');
 ok(/uniform float[^;]*uAo;/.test(src)&&/if\(uAo>0\.0\)\{base\*=1\.0-uAo/.test(src),'clay look: soft darkening at the foot of walls');
 ok(/generateMipmap/.test(src)&&/EXT_texture_filter_anisotropic/.test(src)&&/m\.mip&&pot\(m\.tex\.width\)/.test(src),'printed signs stay sharp at an angle (mipmaps for power-of-two pictures)')}

// ── the intro uses it: bright mode, place pins, the glide, no letterbox
{const js=read('bm_intro.js'),css=read('bm_intro.css'),dio=read('bm3d_diorama.js');
 ok(/B\.cine&&B\.cine\.diorama\?B\.cine\.diorama\(eng,\{theme:document\.documentElement\.dataset\.theme==='dark'\?'dusk':'day'\}\)/.test(js)&&/B\.cine\?B\.cine\.logistics/.test(js),'the intro plays the map (1C88: in daylight, or at dusk in the dark theme), the old dusk film stays the fallback');
 ok(/classList\.toggle\('day',!!s\.world\.day\)/.test(js)&&/if\(DAY\(\)\)el\.classList\.add\('day'\)/.test(js),'the words switch to the daylight style');
 ok(/if\(!s\.world\.day\)eng\.theme\.cine=Object\.assign\(\{ca:\.55,flare:\.38\},eng\.theme\.cine,\{letter:\.068,shots:true\}\)/.test(js),'the letterbox stays with the dusk film only');
 ok(/!s\.world\.glide&&jump>300/.test(js),'between chapters the camera glides over the map');
 // the glide must be live code, not swallowed by a comment on the line before it
 const code=js.replace(/(^|[^:'"\\])\/\/[^\n]*/g,'$1');
 ok(/s\.cam=\{eye:d\.eye\.slice\(\),target:d\.target\.slice\(\)\};\s*else\{\s*const now=performance\.now\(\),rt=/.test(code)&&/s\.cam\.eye\[i\]\+=\(d\.eye\[i\]-s\.cam\.eye\[i\]\)\*a/.test(code),'the glide runs (it is code, not a comment)');
 ok(/const durOf=c=>c\.dur\*\(DAY\(\)\?1\.4:1\)/.test(js)&&(js.match(/durOf\(/g)||[]).length>=4,'a little longer in each place');
 ok(/labelLayer:s\.el\.querySelector\('\.bmi-labels'\)/.test(js)&&/class="bmi-labels"/.test(js),'place pins have their own layer');
 ok(/pin\('BoilerMech · Subang'/.test(dio)&&/pin\('Steam drum'/.test(dio)&&/const at_=i=>\(\)=>!inOverview&&shot===i/.test(dio),'one place pin per chapter and one over the boiler');
 ok(/#bmIntro\.day\{/.test(css)&&/#bmIntro\.day \.bmi-lb\{display:none\}|#bmIntro\.day \.bmi-grain,#bmIntro\.day \.bmi-lb\{display:none\}/.test(css)&&/#bmIntro \.bm3d-pin span\{/.test(css),'daylight styles and pins are styled');
 ok(/@media \(max-width:820px\)\{#bmIntro\.day \.bmi-veil/.test(css),'phones get a stronger backdrop behind the words')}

// ── fresh files
{const idx=read('index.html');const i1=idx.indexOf('bm3d_cine.js?v='),i2=idx.search(/bm3d_diorama\.js\?v=1C(?:1[4-9]|[2-9]\d)/);
 ok(i1>0&&i2>i1,'the map loads after the film it extends');
 ok(/bm_intro\.js\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx)&&/bm_intro\.css\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx)&&/bm3d\.js\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx),'fresh intro and engine files');
 ok(/第 14 版（1C14）/.test(read('../docs/CHANGELOG_zh.txt')),'README explains round 14')}

console.log(`V1C14 JS TESTS: ${n} passed, 0 failed (largest boiler step ${worst.toFixed(1)} m, ${verts} vertices)`);
