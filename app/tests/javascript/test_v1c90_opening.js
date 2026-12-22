// 1C90: the opening film made new (bm3d_opening.js + bm_intro.js) — one continuous shot from the BoilerMech yard to the
// sea, then its digital twin; a timeline that plays by itself and can be scrubbed. Checked without a GPU: a stand-in
// engine records what is built, and the film is sampled across its whole length.
const fs=require('fs'),assert=require('assert');
global.window=global;
const ctx2d={clearRect(){},fillText(){},strokeText(){},measureText:t=>({width:String(t).length*200}),font:'',fillStyle:'',strokeStyle:'',lineWidth:1,textBaseline:'',globalAlpha:1,letterSpacing:'0px'};
global.document={createElement:()=>({width:0,height:0,getContext:()=>ctx2d})};
const R=__dirname+'/../../';const read=f=>fs.readFileSync(R+'web/'+f,'utf8');
require(R+'web/bm3d.js');require(R+'web/bm3d_opening.js');
const B3=window.BM3D;let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── the stand-in engine
function mkEngine(){const meshes=[];const mk=()=>({children:[],parent:null,add(c){c.parent=this;this.children.push(c);return c},remove(c){this.children=this.children.filter(x=>x!==c)},position:[0,0,0],rotation:[0,0,0],scale:[1,1,1],visible:true,userData:{},mat:null});
  const eng={theme:{},cam:{eye:[0,0,0],target:[0,0,0],up:[0,1,0],fov:45,near:.1,far:100},scan:null,meshes,
    mesh(g,m){const o=Object.assign(mk(),{geo:g,mat:Object.assign({},m||{})});meshes.push(o);return o},group:mk,
    scene:mk(),add(o){this.scene.add(o)},remove(o){this.scene.remove(o)}};return eng}

// ── the timeline
const CH=B3.cine.openingChapters,END=B3.cine.openingEnd;
ok(typeof B3.cine.opening==='function'&&Array.isArray(CH)&&CH.length===7,'the film and its seven chapters are there');
ok(CH.map(c=>c.id).join()==='load,road,route,sea,twin,site,handover','load, road, route, sea, twin, and (1C95) site and handover');
ok(CH[0].t0===0&&CH.every((c,i)=>c.t1>c.t0&&(i===0||c.t0===CH[i-1].t1))&&CH[6].t1===END,'the chapters follow each other without gaps, to the end of the film');
ok(CH.every(c=>c.t1-c.t0>=5),'each chapter is long enough to watch and to read');

for(const theme of ['light','dark']){
  const eng=mkEngine();const W=B3.cine.opening(eng,{theme});
  ok(W&&typeof W.update==='function'&&typeof W.dispose==='function'&&typeof W.redraw==='function'&&W.anchors,theme+': the world has its interface');
  ok(W.day===(theme==='light')&&W.dusk===(theme==='dark'),theme+': it says which theme it was built for');
  ok(eng.theme.grade&&eng.theme.grade.knee===true&&eng.theme.vignette===0,theme+': exact brand colours (knee curve), no vignette (it banded on the plain background)');
  ok(Array.isArray(eng.theme.fog)&&eng.theme.fog.every(v=>Number.isFinite(v)),theme+': the fog is the background seen through the tone curve');
  // the draw budget: few draw calls, a light mesh
  let verts=0;for(const m of eng.meshes)if(m.geo&&m.geo.pos)verts+=m.geo.pos.length/3;
  ok(eng.meshes.length<200&&verts<360000,theme+': a light scene ('+eng.meshes.length+' meshes, '+verts+' vertices)');
  ok(eng.meshes.some(m=>m.mat.type==='decal'&&m.mat.tex),theme+': the name on the boiler is printed and lit like its cladding');
  ok(eng.meshes.some(m=>m.mat.type==='water')&&eng.meshes.some(m=>m.mat.type==='sprite')&&eng.meshes.some(m=>m.mat.type==='flow'),theme+': a sea, the wake, the route line');
  ok(eng.meshes.some(m=>m.geo&&m.geo.mode==='lines'&&m.mat.noScan),theme+': the corridor of light is drawn in lines and is not hidden by the scan');
  // determinism: any moment can be drawn directly, forwards or backwards
  const camAt=T=>{W.update(T,0,1.6);return JSON.stringify([eng.cam.eye,eng.cam.target,eng.cam.fov].map(a=>Array.isArray(a)?a.map(v=>+v.toFixed(4)):+a.toFixed(4)))};
  const c5=camAt(5);camAt(22);camAt(31);ok(camAt(5)===c5,theme+': scrubbing back gives exactly the same picture');
  // the camera: always finite, never jumps, on a desk, a phone and an upright tablet
  // a jump is a step far larger than the steps either side of it (a fast sweep changes speed smoothly)
  for(const aspect of [1.6,.46,.75]){const eyes=[];let finite=true;
    for(let T=0;T<=END;T+=.05){W.update(T,0,aspect);const e=eng.cam.eye,t=eng.cam.target;if(!e.concat(t,[eng.cam.fov]).every(Number.isFinite))finite=false;eyes.push(e.slice())}
    const st=eyes.slice(1).map((e,i)=>Math.hypot(e[0]-eyes[i][0],e[1]-eyes[i][1],e[2]-eyes[i][2]));let worst=0;
    for(let i=1;i<st.length-1;i++){const around=(st[i-1]+st[i+1])/2;if(st[i]>6&&st[i]>2.5*Math.max(1,around))worst=Math.max(worst,st[i])}
    ok(finite,theme+' '+aspect+': the camera is always somewhere');ok(worst===0,theme+' '+aspect+': the camera never jumps between two moments ('+worst.toFixed(1)+')');
    ok(Math.max(...st.slice(Math.round(32.6/.05)))<45,theme+' '+aspect+': the flight into the corridor is quick but not a blur ('+Math.max(...st.slice(Math.round(32.6/.05))).toFixed(1)+' m per 1/20 s)')}
  // the boiler: hangs from the crane, then rides on the low-loader — no jump at the hand-over
  const boil=()=>{const a=W.anchors.boiler();return a.slice()};let bw=0,bp=null;for(let T=0;T<=9;T+=.02){W.update(T,0,1.6);const b=boil();if(bp)bw=Math.max(bw,Math.hypot(b[0]-bp[0],b[1]-bp[1],b[2]-bp[2]));bp=b}
  ok(bw<1.2,theme+': the boiler is lowered onto the trailer without a jump (largest step '+bw.toFixed(2)+' m)');
  W.update(0,0,1.6);const b0=boil();W.update(5.4,0,1.6);const b1=boil();ok(b0[1]>b1[1]+1.5,theme+': it starts up on the crane and ends lower, on the deck of the trailer');
  W.update(5.4,0,1.6);const cab0=W.anchors.cab();W.update(12,0,1.6);const cab1=W.anchors.cab();ok(cab1[0]>cab0[0]+40,theme+': the truck drives away with it');
  // the truck stops on the ship's deck and sails with it
  W.update(23.3,0,1.6);const c1=W.anchors.cab(),s1=W.anchors.ship(30,3.2,0);W.update(27,0,1.6);const c2=W.anchors.cab(),s2=W.anchors.ship(30,3.2,0);
  ok(Math.abs((c2[2]-c1[2])-(s2[2]-s1[2]))<.5&&s2[2]<s1[2]-10,theme+': the truck rides on the ship as it sails away');
  // the twin: no scan before it, a sweep, then all of it is blueprint; the fog is the plain background there
  W.update(20,0,1.6);ok(eng.scan===null,theme+': no scan before the twin');
  W.update(28.6,0,1.6);ok(eng.scan&&eng.scan.on&&eng.scan.r>0,theme+': a scan sweeps the scene');
  W.update(30,0,1.6);ok(eng.scan&&eng.scan.r<0,theme+': then all of it is its blueprint');
  ok(typeof eng.theme.fog==='string',theme+': in the twin the fog is the background itself (drawn without the tone curve)');
  // 1C95 · the site: the same lorry and boiler arrive there, the blueprint turns real, the crane sets it on its plinth
  const step=(a,b,f)=>{let w=0,q=null;for(let T=a;T<=b;T+=.02){W.update(T,0,1.6);const v=f();if(q)w=Math.max(w,Math.hypot(v[0]-q[0],v[1]-q[1],v[2]-q[2]));q=v}return w};
  W.update(35.5,0,1.6);ok(eng.scan&&eng.scan.r<0,theme+': the site is first seen as a blueprint');
  W.update(37.4,0,1.6);ok(eng.scan&&eng.scan.r>0,theme+': it turns real from the lorry outwards');
  W.update(40,0,1.6);ok(eng.scan===null&&Array.isArray(eng.theme.fog),theme+': and is solid while the boiler is lifted');
  W.update(39.5,0,1.6);const l0=boil(),d0=W.anchors.trailer();W.update(41.2,0,1.6);const l1=boil();W.update(45,0,1.6);const l2=boil(),pl=W.anchors.plinth();
  ok(Math.abs(l0[2]-d0[2])<2&&l1[1]>l0[1]+3,theme+': the crane lifts the boiler off the trailer');
  ok(Math.abs(l2[0]-(pl[0]-3.6))<.1&&Math.abs(l2[2]-(pl[2]-2))<.1&&l2[1]<l0[1],theme+': and sets it down in the middle of its plinth');
  ok(step(35.2,48.9,boil)<1.4,theme+': the boiler never jumps on the site ('+step(35.2,48.9,boil).toFixed(2)+')');
  W.update(41,0,1.6);const g0=W.anchors.cab();W.update(45.5,0,1.6);ok(W.anchors.cab()[0]>g0[0]+15,theme+': the lorry leaves once it is empty');
  W.update(48.5,0,1.6);ok(eng.scan&&eng.scan.r<0&&eng.cam.eye[1]>40,theme+': at the end the site is a blueprint again and the camera is up in the corridor');
  const at=T=>{W.update(T,1,1.6);return eng.cam.eye.slice()};const z1=at(END-.02),z2=at(END);ok(Math.abs(z1[0]-z2[0])<.5&&Math.abs(z1[1]-z2[1])<.5,theme+': the film runs into the closing glide without a jump');
  // after the film it keeps gliding down the corridor
  W.update(END+5,1,1.6);const e1=eng.cam.eye.slice();W.update(END+5,1.5,1.6);ok(e1[2]!==eng.cam.eye[2]&&Number.isFinite(eng.cam.eye[2]),theme+': after the film the corridor keeps moving');
  W.dispose();ok(eng.scene.children.length===0&&eng.scan===null,theme+': it cleans up after itself')}

// ── the shell: its chapters are the film's, the words show only inside their chapter
{const js=read('bm_intro.js'),css=read('bm_intro.css');
 const ids=[...js.matchAll(/\{id:'(\w+)',label:'[^']+',(?:kick|final)/g)].map(m=>m[1]);
 ok(ids.slice(0,7).join()===CH.map(c=>c.id).join()&&ids[7]==='glance','the shell has the film\'s chapters and the closing card');
 const shows=[...js.matchAll(/\{id:'(\w+)',[^}]*?show:\[([\d.]+),([\d.]+)\]/g)].map(m=>({id:m[1],a:+m[2],b:+m[3]}));
 ok(shows.length===7&&shows.every(s=>{const c=CH.find(x=>x.id===s.id);return s.a>=c.t0&&s.b<=c.t1&&s.b-s.a>=3.5}),'the words of each chapter show inside it, for at least 3.5 s');
 const keys=[...js.matchAll(/\{id:'(\w+)',[^}]*?key:([\d.]+),show:\[([\d.]+),([\d.]+)\]/g)];
 ok(keys.length===7&&keys.every(m=>+m[2]>=+m[3]&&+m[2]<=+m[4]),'the still moment of each chapter (reduced motion) has its words on screen');
 ok(/s\.Tt=clamp\(s\.Tt\+dt,0,E\)/.test(js)&&/scrub\(clamp\(dy,-240,240\)\*\.011\)/.test(js)&&/scrub\(dy\*\.032\)/.test(js),'the wheel and a swipe move through the film, forwards and backwards');
 ok(/const held=now-s\.inputAt<1700/.test(js)&&/if\(!held&&s\.Tt<E\)s\.Tt=Math\.min\(E,s\.Tt\+dt\)/.test(js),'it plays by itself, and waits while the person moves through it');
 ok(/function autoTones\(s\)/.test(js)&&/top=qy>64\?'paper':'ink'/.test(js),'near the port the brand line and the rail follow the quay line (light words over water, dark over concrete)');
 ok(/s\.mo=new MutationObserver/.test(js)&&js.indexOf('s.mo=new MutationObserver')<js.indexOf('function hideHint'),'the theme is followed from the moment the film opens');
 ok(/eng\.label\(d,pos,\{when:live\(a,b\),inside:true/.test(js)&&/call\('Quote records'/.test(js)&&/call\('Work orders'/.test(js),'pins on the road and callouts round the ship');
 ok(/_seek:T=>/.test(js)&&/'bm_intro_off_v1'/.test(js)&&/BMIntro=\{play:/.test(js),'its interface: play, close, switch off, and a hold for screenshots');
 ok(!/backdrop-filter/.test(css)&&!/rgba\(0,\s*0,\s*0/.test(css),'no blur over the moving picture, no plain black');
 ok(/@media \(max-width:760px\),\(max-aspect-ratio:4\/5\)\{/.test(css)&&/#bmIntro \.bmi-scrim\{display:block\}/.test(css),'upright screens: the words at the top over a soft fade');
 ok(/@media \(prefers-reduced-motion:reduce\)/.test(css),'reduced motion is respected in the styles');
 for(const f of ['bm3d_opening.js','bm_intro.js','bm_intro.css'])ok(!/[\u3000-\u9fff\uac00-\ud7af]/.test(read(f)),f+': English only')}

// ── the engine additions
{const e=read('bm3d.js');
 ok(/SH\.decal=\{/.test(e)&&/\(type==='tex'\|\|type==='decal'\)&&m\.tex/.test(e)&&/type==='decal'\|\|type==='ground'/.test(e),'a lit printed surface (decal) in the engine');
 ok(/gl_FragColor=vec4\(c\*a\*\(1\.0-f\),a\*\(1\.0-f\)\);\}`\};/.test(e),'far textures fade out instead of darkening a light ground')}

// ── the page loads it
{const idx=read('index.html');
 ok(/<script src="bm3d_opening\.js\?v=1C9\d"><\/script>/.test(idx)&&idx.indexOf('bm3d.js?v=')<idx.indexOf('bm3d_opening.js?v=')&&/<link rel="preload" as="script" href="bm3d_opening\.js\?v=1C9\d">/.test(idx),'index.html loads (and preloads) the film after the engine');
 ok(/bm_intro\.js\?v=1C9\d/.test(idx)&&/bm_intro\.css\?v=1C9\d/.test(idx)&&!/bm3d_diorama/.test(idx),'fresh intro files; the old map is gone')}

console.log('test_v1c90_opening.js: '+n+' checks passed');
