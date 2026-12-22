/* BoilerMech V164A — Journey 3D flow.
   Presentation layer only: reads the same records and filters as the Journey timeline
   (RECORDS + matches) and never changes fee data. Every stage — including stages added
   later in Manage → Segments — gets a 3D station, live prices and a guide panel. */
(()=>{'use strict';
const BM3D=window.BM3D,W=BM3D&&BM3D.world;
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
const money=n=>'RM '+(Number(n)||0).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const short=n=>{n=Number(n)||0;const a=Math.abs(n);return'RM '+(a>=1e6?(n/1e6).toFixed(2)+'M':a>=1e4?(n/1e3).toFixed(1)+'K':a>=1e3?(n/1e3).toFixed(2)+'K':n.toFixed(0))};
const VIVID={'01':'#38bdf8','02':'#f59e0b','03':'#34d399','04':'#60a5fa','05':'#a78bfa','06':'#fb7185','07':'#2dd4bf','08':'#cbd5e1'};
const EXTRA=['#f472b6','#facc15','#4ade80','#c084fc','#22d3ee','#fb923c','#93c5fd','#f87171'];
const SCENE_LABEL={factory:'Factory',truck:'Road haulage',warehouse:'Warehouse',port:'Port terminal',ship:'Sea freight',customs:'Customs',site:'Site works',plane:'Air freight',train:'Rail',generic:'Hub'};
const ICON={factory:'<path d="M3 21V10l5 3V10l5 3V8l5 3v10z"/><path d="M17 8V4h2v6"/>',truck:'<path d="M2 7h11v9H2zM13 10h4l3 3v3h-7"/><circle cx="6" cy="18" r="1.6"/><circle cx="16.5" cy="18" r="1.6"/>',warehouse:'<path d="M3 10l9-5 9 5v10H3z"/><path d="M7 20v-6h10v6M7 17h10"/>',port:'<path d="M4 20V9l4-2v13M8 9h9l3 3M12 9V4M3 20h18"/><path d="M14 14h5v6"/>',ship:'<path d="M3 15l2 5h14l2-5zM6 15V9h12v6M9 9V5h4v4"/><path d="M2 21q2.5-1.5 5 0t5 0 5 0 5 0"/>',customs:'<path d="M4 10h16M6 10v8M10 10v8M14 10v8M18 10v8M3 20h18M12 3l9 5H3z"/>',site:'<path d="M4 20V11l5-3v12M9 8h11M18 8v6"/><path d="M14 20v-5h6v5M3 20h18"/>',plane:'<path d="M2 13l9-1 4-7h2l-2 7 6 1v2l-6 1 2 6h-2l-4-6-9-1z"/>',train:'<path d="M5 4h14v11H5zM5 10h14"/><circle cx="8.5" cy="18" r="1.5"/><circle cx="15.5" cy="18" r="1.5"/>',generic:'<path d="M12 2l9 5v10l-9 5-9-5V7z"/><path d="M12 12l9-5M12 12v10M12 12L3 7"/>'};
const icon=(t)=>`<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[t]||ICON.generic}</svg>`;

const st={mode:'actual',sel:null,inspect:null,overrides:{},canEdit:false,stats:null,stations:[],built:false,tour:null,hover:null,theme:'dark'};
/* V1C: the Journey shows actual (invoiced) fees only */

/* ───── data (same scope as the Journey timeline) ───── */
const G=()=>({recs:typeof RECORDS!=='undefined'?RECORDS:[],names:typeof STAGE_NAMES!=='undefined'?STAGE_NAMES:{},services:typeof SERVICES!=='undefined'?SERVICES:{},S:typeof S!=='undefined'?S:null});
function stageList(){const {names}=G();const codes=Object.keys(names);const order=typeof window.stageOrder==='function'?window.stageOrder:(a,b)=>Number(a)-Number(b);codes.sort(order);
  let extra=0;const light=themeName()==='light';return codes.map((code,i)=>{const c=VIVID[code]||EXTRA[(extra++)%EXTRA.length];return{code,name:names[code],num:typeof window.stageDisplayNumber==='function'?window.stageDisplayNumber(code):code,color:light?BM3D.hex(BM3D.mix(c,'#0b1726',code==='08'?.5:.3)):c,vivid:c,index:i}})}
const validMoney=r=>(!r.excludeOperationalCost||r.isExcelSource)&&typeof r.netRM==='number'&&Number.isFinite(r.netRM);
function computeStats(){const {recs}=G();const by={};const tot={a:0,q:0,n:0,na:0,nq:0};
  for(const r of recs){let ok=false;try{ok=typeof matches==='function'?matches(r,true):true}catch(e){ok=false}if(!ok)continue;
    const s=by[r.stage]||(by[r.stage]={a:0,q:0,n:0,na:0,nq:0,proj:new Set(),sup:new Map(),codes:new Map()});
    const amt=validMoney(r)?r.netRM:0;const q=r.basis==='QUOTED';s.n++;tot.n++;s.proj.add(r.shipment);
    if(q){s.q+=amt;s.nq++;tot.q+=amt;tot.nq++}else{s.a+=amt;s.na++;tot.a+=amt;tot.na++}
    const sp=s.sup.get(r.supplier||'Unspecified')||{a:0,q:0,n:0};sp.n++;if(q)sp.q+=amt;else sp.a+=amt;s.sup.set(r.supplier||'Unspecified',sp);
    const c=s.codes.get(r.code||'—')||{a:0,q:0,n:0};c.n++;if(q)c.q+=amt;else c.a+=amt;s.codes.set(r.code||'—',c)}
  return{by,tot}}
function scopeText(){const {S:s}=G();if(!s)return'All records';const parts=[];
  if(s.shipment&&s.shipment!=='all')parts.push('Project '+s.shipment);if(s.destination&&s.destination!=='all')parts.push('To '+s.destination);if(s.origin&&s.origin!=='all')parts.push('From '+s.origin);
  if(s.supplier&&s.supplier.size)parts.push(s.supplier.size===1?[...s.supplier][0]:s.supplier.size+' suppliers');if(s.basis&&s.basis!=='all')parts.push(s.basis==='QUOTED'?'Quotations only':s.basis==='ACTUAL'?'Actual only':s.basis);
  if(s.service&&s.service!=='all')parts.push('Fee '+s.service);if(s.search)parts.push('“'+s.search+'”');if(s.fee)parts.push('Fee “'+s.fee+'”');if(s.container&&s.container.size)parts.push([...s.container].join(', '));
  return parts.length?parts.slice(0,4).join(' · ')+(parts.length>4?' · …':''):'All projects · all suppliers'}
function guideFor(code,name){const base=(window.BM_STAGE_GUIDE&&window.BM_STAGE_GUIDE.stages&&window.BM_STAGE_GUIDE.stages[code])||null;const ov=st.overrides[code]||null;
  const g=Object.assign({},base||{},ov||{});g.custom=!!ov;g.missing=!base&&!ov;g.scene=g.scene||(W?W.sceneFor(name,code):'generic');return g}
const visibleStage=code=>{const {S:s}=G();return!s||!s.stages||s.stages.has(code)};

/* ───── DOM ───── */
let host,root,canvas,labels,eng=null,orbit=null,drawer,rail,hud,story,hintEl,routeObjs=[],cargo=null,bars=[];
function build(){host=$('main.wrap > section.heading')||$('section.heading');if(!host||host.dataset.bmf)return false;host.dataset.bmf='1';
  root=document.createElement('div');root.className='bmf';root.id='bmFlow';root.setAttribute('aria-label','Journey 3D flow');
  root.innerHTML=`<canvas class="bmf-canvas" tabindex="0" role="img" aria-label="3D journey. Arrow keys rotate and tilt, plus and minus zoom, [ and ] move between stages, 0 resets."></canvas><div class="bmf-vignette" aria-hidden="true"></div><div class="bmf-labels" aria-hidden="true"></div>
   <div class="bmf-hud" role="toolbar" aria-label="3D flow controls">
     <button class="bmf-btn" data-act="tour" title="Play a guided tour of every stage"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg><span>Tour</span></button>
     <button class="bmf-btn icon" data-act="film" title="Play the BoilerMech journey film" aria-label="Play the journey film"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18M3 15h18M8 5v4M16 5v4M8 15v4M16 15v4"/></svg></button>
     <button class="bmf-btn icon" data-act="reset" title="Reset view" aria-label="Reset view"><svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.3-5.6M4 4v5h5"/></svg></button>
     <button class="bmf-btn icon" data-act="full" title="Full screen" aria-label="Full screen"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>
   </div>
   <div class="bmf-scope"><span class="bmf-live"></span><span class="bmf-scope-t"></span><b class="bmf-tot"></b></div>
   <div class="bmf-rail" role="tablist" aria-label="Journey stages"></div>
   <div class="bmf-story" aria-live="polite" hidden></div>
   <div class="bmf-pad" role="toolbar" aria-label="Move the 3D view"><button type="button" data-pad="prev" title="Previous stage ( [ )" aria-label="Previous stage"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button><button type="button" data-pad="left" title="Rotate left (←)" aria-label="Rotate left"><svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4.5h4.5"/></svg></button><span class="bmf-pad-v"><button type="button" data-pad="up" title="Tilt up (↑)" aria-label="Tilt up"><svg viewBox="0 0 24 24"><path d="M6 15l6-6 6 6"/></svg></button><button type="button" data-pad="down" title="Tilt down (↓)" aria-label="Tilt down"><svg viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button></span><button type="button" data-pad="right" title="Rotate right (→)" aria-label="Rotate right"><svg viewBox="0 0 24 24"><path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v4.5h-4.5"/></svg></button><i class="sep" aria-hidden="true"></i><button type="button" data-pad="in" title="Zoom in (+)" aria-label="Zoom in"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button><button type="button" data-pad="out" title="Zoom out (−)" aria-label="Zoom out"><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></button><i class="sep" aria-hidden="true"></i><button type="button" data-pad="next" title="Next stage ( ] )" aria-label="Next stage"><svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7"/></svg></button></div>
   <div class="bmf-hint" hidden>Rest the pointer on the map, then scroll to zoom · or use the ＋ − buttons · drag to rotate · right-drag to move</div>
   <aside class="bmf-drawer" aria-live="polite" hidden></aside>
   <div class="bmf-ibar" hidden><button type="button" data-ibar="back">← Back to journey</button><span class="bmf-ibar-t"></span><span class="bmf-ibar-h">Drag to rotate · scroll to zoom · click a number</span></div>
   <div class="bmf-fallback" hidden><b>3D view unavailable on this device.</b> Every stage, price and guide is still available below.</div>`;
  host.prepend(root);host.classList.add('bmf-on');
  canvas=$('.bmf-canvas',root);labels=$('.bmf-labels',root);drawer=$('.bmf-drawer',root);rail=$('.bmf-rail',root);hud=$('.bmf-hud',root);story=$('.bmf-story',root);hintEl=$('.bmf-hint',root);
  hud.addEventListener('click',e=>{const m=e.target.closest('button[data-mode]');if(m){setMode(m.dataset.mode);return}const a=e.target.closest('button[data-act]');if(!a)return;
    if(a.dataset.act==='tour')toggleTour();else if(a.dataset.act==='reset'){stopTour();if(st.inspect){exitInspect(true);return}closeDrawer();if(orbit)orbit.reset(1100)}else if(a.dataset.act==='full')fullscreen();else if(a.dataset.act==='film'){stopTour();if(window.BMIntro)BMIntro.play({manual:true})}});
  rail.addEventListener('click',e=>{const b=e.target.closest('[data-code]');if(b){stopTour();select(b.dataset.code,true)}});
  rail.addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;const bs=$$('[data-code]',rail);const i=bs.indexOf(document.activeElement);if(i<0)return;const n=bs[(i+(e.key==='ArrowRight'?1:-1)+bs.length)%bs.length];n.focus();e.preventDefault()});
  drawer.addEventListener('click',onDrawerClick);
  $('.bmf-pad',root).addEventListener('click',e=>{const b=e.target.closest('[data-pad]');if(b)pad(b.dataset.pad)});
  canvas.addEventListener('keydown',e=>{const k={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down','+':'in','=':'in','-':'out',_:'out','[':'prev',']':'next',PageUp:'prev',PageDown:'next','0':'reset'}[e.key];if(!k)return;e.preventDefault();pad(k)});
  document.addEventListener('keydown',e=>{if(e.key!=='Escape'||$('.bmf-editor'))return;if(st.inspect){exitInspect(true);return}if(!drawer.hidden)closeDrawer()});
  root.addEventListener('click',e=>{const b=e.target.closest('[data-ibar]');if(b)exitInspect(true)});
  return true}
/* V164C: on-screen / keyboard camera steps */
function pad(k){if(!orbit)return;stopTour();hideHint();const R=Math.PI/7;
  if(k==='left')orbit.nudge({theta:R});else if(k==='right')orbit.nudge({theta:-R});else if(k==='up')orbit.nudge({phi:-.16});else if(k==='down')orbit.nudge({phi:.16});
  else if(k==='in')orbit.nudge({zoom:.72});else if(k==='out')orbit.nudge({zoom:1.38});
  else if(k==='reset'){if(st.inspect)exitInspect(true);else{closeDrawer();orbit.reset(1000)}}
  else if(k==='prev'||k==='next'){const L=st.stations;if(!L.length)return;const cur=st.inspect||st.sel;let i=L.findIndex(x=>x.code===cur);i=i<0?(k==='next'?0:L.length-1):(i+(k==='next'?1:-1)+L.length)%L.length;const c=L[i].code;if(st.inspect)enterInspect(c);else select(c,true)}}
function fullscreen(){const el=root;if(document.fullscreenElement){document.exitFullscreen&&document.exitFullscreen();return}if(el.requestFullscreen)el.requestFullscreen().catch(()=>{});}
document.addEventListener('fullscreenchange',()=>{if(root)root.classList.toggle('is-full',document.fullscreenElement===root);setTimeout(()=>{if(eng)eng.resize(true);fit(false)},120)});
function setMode(m){st.mode='actual';try{localStorage.setItem('bmFlowMode',m)}catch(e){}paintHud();updateData(true)}
function paintHud(){$$('button[data-mode]',hud).forEach(b=>{const on=b.dataset.mode===st.mode;b.classList.toggle('on',on);b.setAttribute('aria-checked',String(on))});root.dataset.flowMode=st.mode}

/* ───── 3D world ───── */
/* 1C80 · the route winds: the stations stand in two staggered rows (front, back, front …) instead of one long line.
   The whole journey is two thirds as wide, so the camera stands much closer — every island is bigger and the scene has
   depth, where it was a thin row of small islands in a wide empty sea. */
const SPACING=11.6,DEPTH=8.6;
function layout(n){const pts=[];for(let i=0;i<n;i++){const x=(i-(n-1)/2)*SPACING;const z=(i%2?-1:1)*DEPTH+Math.sin(i*.9)*1.1;pts.push([x,0,z])}return pts}
/* V1C·16: dusk in the dark app theme, a bright day in the light theme (the same islands, the same sea) */
function themeName(){return document.documentElement.dataset.theme==='light'?'light':'dark'}
function stageClass(){document.body.classList.toggle('bm-stage-light',st.theme==='light')}
function initEngine(){if(!BM3D||!W||!BM3D.supported()){root.classList.add('bmf-no3d');$('.bmf-fallback',root).hidden=false;return false}
  st.theme=themeName();stageClass();const theme=W.themes[st.theme];
  eng=BM3D.create(canvas,{theme,labelLayer:labels,dprMax:2,fov:34});if(!eng){root.classList.add('bmf-no3d');$('.bmf-fallback',root).hidden=false;return false}
  orbit=new BM3D.Orbit(eng,{target:[0,0,0],distance:120,theta:0,phi:1.02,minDist:22,maxDist:260,minPhi:.32,maxPhi:1.38,damping:.16,onHint:showHint});
  canvas.addEventListener('pointermove',onMove);canvas.addEventListener('pointerleave',()=>setHover(null));canvas.addEventListener('pointerup',onUp);
  canvas.addEventListener('pointerdown',()=>{stopTour();hideHint()});
  eng.onFrame(frame);eng.start();window.BM_FLOW_ENGINE=eng;return true}
function clearWorld(){if(!eng)return;if(st.inspect){st.inspect=null;root.classList.remove('inspecting');$('.bmf-ibar',root).hidden=true;restoreOrbit()}for(const c of [...eng.scene.children])eng.remove(c);eng.clearLabels();st.stations=[];routeObjs=[];bars=[];cargo=null}
function buildWorld(){if(!eng)return;clearWorld();const day=st.theme==='light';const theme=(day?W.themes.model:W.themes.modelNight)||(day?W.themes.cineDay:W.themes.cine)||W.themes[st.theme];eng.theme=Object.assign({},eng.theme,theme);const calm=!!theme.calm;
  // V1C·9: photographed like a real place — a tilt-shift lens keeps the middle sharp and lets near and far soften
  // 1C88: an engineering model on a table — sharp from front to back (no tilt-shift lens, no grain), a sky the colour of the page
  if(calm){eng.theme.cine=null;eng.sky=day?{top:'#e2e8f0',horizon:'#f5f7fa',bottom:'#eaeef4',sun:[-.45,.55,.7],sunC:'#f3f5f8',stars:0,clouds:0}:{top:'#060b16',horizon:'#16233b',bottom:'#0a1222',sun:[-.5,.3,.8],sunC:'#16233b',stars:.12,clouds:0}}
  else{eng.theme.cine={tilt:.5,tiltC:.44,tiltW:.34,ca:.3,flare:.35};eng.sky=day?{top:'#2f7fd6',horizon:'#dff0ff',bottom:'#bfe0f7',sun:[-.45,.5,.74],sunC:'#fff3d8',stars:0,clouds:.5}:{top:'#1a2a40',horizon:'#c08a64',bottom:'#1e242c',sun:[-.55,.16,.82],sunC:'#ffbf86',stars:.4,clouds:.45};
  if(day){eng.theme.cine={tilt:.14,tiltC:.46,tiltW:.42,ca:.06,flare:.12};eng.theme.fogNear=250;eng.theme.fogFar=900;
    eng.theme.sea={deep:'#05407f',shallow:'#1596cf',sky:'#bfe2ff'};eng.theme.grade={exposure:1.14,contrast:1.2,sat:1.2,lift:[.008,.01,.016],gain:[1,1.01,1.03]}}}
  const list=stageList();const n=Math.max(1,list.length);const pts=layout(n);st.layoutPts=pts;
  if(orbit&&pts.length){const xs=pts.map(p=>p[0]),zs=pts.map(p=>p[2]);orbit.bounds=[Math.min(...xs)-24,Math.min(...zs)-24,Math.max(...xs)+24,Math.max(...zs)+24]}
  if(pts.length&&theme.pbr){const xs=pts.map(p=>p[0]),zs=pts.map(p=>p[2]);const cx=(Math.min(...xs)+Math.max(...xs))/2,cz=(Math.min(...zs)+Math.max(...zs))/2;
    eng.theme.shadow={center:[cx,0,cz],radius:Math.max(Math.max(...xs)-Math.min(...xs),Math.max(...zs)-Math.min(...zs))/2+16,size:2048,bias:.0016,strength:.78}}
  const sea=(day&&eng.theme.sea)||theme.sea;
  if(theme.pbr&&theme.sea){
    // V1C·11: the stations are islands in a sea at dusk — moving water with the low sun in it, instead of a floor grid
    const near=eng.mesh(BM3D.geo.plane(700,700,140,140),{type:'water',deep:sea.deep,shallow:sea.shallow,skyC:sea.sky,amp:calm?.05:.32,spec:calm?.28:.55,glitter:calm?0:1,micro:calm?.2:.85,microS:2.2});near.position=[0,-.05,0];near.order=-10;eng.add(near);
    const far=eng.mesh(BM3D.geo.plane(6000,6000,24,24),{type:'water',deep:sea.deep,shallow:sea.shallow,skyC:sea.sky,amp:0,spec:calm?.2:.35,glitter:calm?0:.6});far.position=[0,-.4,0];far.order=-11;eng.add(far)}
  else{const ground=eng.mesh(BM3D.geo.plane(900,900,1,1),{type:'ground',color:theme.ground,lineC:theme.grid,lineC2:theme.grid2,cell:2.5,major:4,fade:Math.max(150,n*SPACING*.9),lineK:theme.pbr?.3:st.theme==='light'?.5:.42,noBloom:!!theme.pbr});ground.order=-10;eng.add(ground)}
  // route: smooth path through every station, flowing ribbons between consecutive stations
  const path=BM3D.sampleCurve(pts.map(p=>[p[0],.09,p[2]]),Math.max(40,n*26));st.path=path;st.pathL=BM3D.pathLengths(path);
  for(let i=0;i<n-1;i++){const a=i/(n-1),b=(i+1)/(n-1);const seg=path.filter((p,k)=>{const t=k/(path.length-1);return t>=a-.001&&t<=b+.001});
    // 1C88: one solid cobalt line with a slow pulse along it (no glow beside it)
    if(calm){const m=eng.mesh(BM3D.geo.ribbon(seg,.62),{type:'flow',color:theme.accent,color2:theme.accent,blend:'premul',depthWrite:false,speed:1.6,dash:4,duty:.5,base:.7,bloomK:0});m.order=2;eng.add(m);routeObjs.push(m);continue}
    const g=BM3D.geo.ribbon(seg,1.05);const m=eng.mesh(g,{type:'flow',color:list[i].vivid,color2:list[i+1].vivid,blend:'add',depthWrite:false,speed:5,dash:3.2,duty:.42,base:.22,bloomK:.9});m.order=2;eng.add(m);routeObjs.push(m);
    const glow=eng.mesh(BM3D.geo.ribbon(seg,3.2),{type:'flow',color:list[i].vivid,color2:list[i+1].vivid,blend:'add',depthWrite:false,speed:0,dash:1000,duty:1,base:.07,bloomK:.25,edge:1});glow.order=1;eng.add(glow);routeObjs.push(glow)}
  // stations
  list.forEach((s,i)=>{const g=guideFor(s.code,s.name);const scene=W.SCENES.includes(g.scene)?g.scene:W.sceneFor(s.name,s.code);
    const sta=W.station(eng,scene,{theme,color:calm?theme.accent:s.vivid,seed:i*7+3,import:scene==='port'&&i>list.findIndex(x=>guideFor(x.code,x.name).scene==='ship')&&list.some(x=>guideFor(x.code,x.name).scene==='ship')});
    sta.grp.position=pts[i].slice();sta.grp.rotation=[0,0,0];sta.grp.dirty=true;sta.code=s.code;sta.stage=s;sta.scene=scene;eng.add(sta.grp);
    sta.imp=scene==='port'&&i>list.findIndex(x=>guideFor(x.code,x.name).scene==='ship')&&list.some(x=>guideFor(x.code,x.name).scene==='ship');
    sta.plat.userData.code=s.code;if(sta.model){sta.model.pickable=true;sta.model.userData.code=s.code}
    // price columns behind the station (actual = teal, quoted = violet)
    const mk=(col,dx)=>{const m=eng.mesh(BM3D.geo.box(1,1,1),calm?{type:'std',color:col,emissive:col,emissiveK:.14,rim:.1,noClay:true}:{type:'std',color:col,emissive:col,emissiveK:.5,rim:.6});m.position=[pts[i][0]+dx,.01,pts[i][2]-7.2];m.scale=[.85,.01,.85];m.userData.code=s.code;m.pickable=true;eng.add(m);return m};
    const ba=mk(calm?theme.accent:'#2dd4bf',-.6),bq=mk(calm?theme.quoted:'#a78bfa',.6);const cap=document.createElement('div');cap.className='bmf-barcap';
    const front=pts[i][2]>0;const lab=document.createElement('div');lab.className='bmf-label'+(front&&!st.port?' below':'');lab.dataset.code=s.code;
    // 1C80: the front row is named in front of its island (over it, the name covered the island behind)
    lab.innerHTML=`<div class="bmf-card" style="--c:${s.color}"><div class="bmf-card-h"><b>${esc(s.num)}</b><span>${esc(s.name)}</span></div><div class="bmf-card-p"></div></div>`;
    lab.querySelector('.bmf-card').addEventListener('click',()=>{stopTour();select(s.code,true)});
    sta.front=front;sta.label=eng.label(lab,()=>(front&&!st.port)?[pts[i][0],.2,pts[i][2]+7.6]:[pts[i][0],10.2,pts[i][2]],{when:()=>!st.inspect});sta.cap=eng.label(cap,()=>[pts[i][0],(sta.barTop||0)+1.2,pts[i][2]-7.2],{when:()=>!st.inspect});
    // 1C50: a ring of light in the stage's colour on the water around each island; it turns slowly
    if(theme.pbr&&!calm){const ring=[];for(let k=0;k<=56;k++){const a=k/56*Math.PI*2;ring.push([pts[i][0]+Math.cos(a)*7.3,.1,pts[i][2]+Math.sin(a)*7.3])}
      const r1=eng.mesh(BM3D.geo.ribbon(ring,.34),{type:'flow',color:s.vivid,color2:s.vivid,blend:'add',depthWrite:false,speed:1.6,dash:2.3,duty:.5,base:day?.3:.26,bloomK:.7});r1.order=3;eng.add(r1);
      const r2=eng.mesh(BM3D.geo.ribbon(ring,2.4),{type:'flow',color:s.vivid,color2:s.vivid,blend:'add',depthWrite:false,speed:0,dash:1000,duty:1,base:day?.05:.08,bloomK:.2,edge:1});r2.order=2;eng.add(r2);routeObjs.push(r1,r2)}
    buildPins(sta,s,g,scene);
    sta.bars={a:ba,q:bq,ha:0,hq:0,ta:0,tq:0};st.stations.push(sta)});
  // V1C: drifting dust and embers in the dusk light
  if(theme.pbr&&!calm&&pts.length){const xs=pts.map(p=>p[0]),zs=pts.map(p=>p[2]);const x0=Math.min(...xs)-18,x1=Math.max(...xs)+18,z0=Math.min(...zs)-18,z1=Math.max(...zs)+18;const D=[];
    for(let i=0;i<(day?90:240);i++)D.push({pos:[x0+Math.random()*(x1-x0),.4+Math.random()*8,z0+Math.random()*(z1-z0)],vel:[(Math.random()-.5)*.35,.1+Math.random()*.22,(Math.random()-.5)*.35],size:.08+Math.random()*.12,life:8+Math.random()*9,seed:Math.random(),color:day?'#ffffff':Math.random()<.72?'#ffd2a1':'#9fe8ff'});
    const dm=eng.mesh(BM3D.geo.sprites(D),{type:'sprite',blend:'add',depthWrite:false,soft:2,core:.6,bloomK:.55,opacity:day?.25:.5});dm.order=6;eng.add(dm)}
  // cargo: a glowing BoilerMech drum travelling the route
  const cg=eng.mesh(W.boilerGeo({r:.55,len:2.1}),calm?{type:'std',color:'#ffffff',noClay:true}:{type:'std',color:'#ffffff',emissive:'#38bdf8',emissiveK:.25});cg.scale=[.8,.8,.8];eng.add(cg);
  const halo=eng.mesh(BM3D.geo.sprites([{pos:[0,.9,0],size:2.6,color:'#7dd3fc'}]),{type:'sprite',blend:'add',depthWrite:false,soft:2.4,core:.25,bloomK:1.1,opacity:.55});if(!calm)cg.add(halo);cargo=cg;
  paintRail();updateData(true);fit(true);try{document.fonts&&document.fonts.status!=='loaded'&&document.fonts.ready.then(()=>fit(false))}catch(_){}}
function fit(first){if(!orbit||!st.layoutPts)return;const n=st.layoutPts.length;const span=(n-1)*SPACING+16;const aspect=(eng.w||1200)/(eng.h||600);const fov=eng.cam.fov*Math.PI/180;
  /* V164C: on a portrait screen the route runs top → bottom (stage 01 at the top) instead of shrinking to fit the width */
  const port=aspect<.85;
  /* 1C80: on a tall screen the two rows are a left and a right column; every name sits over its own island */
  const turned=st.port!==port;if(turned){st.port=port;for(const s of st.stations)if(s.label&&s.front)s.label.el.classList.toggle('below',!port)}
  const base=port?{target:[11,4,-.6],dist:Math.max(44,(span/2)/Math.tan(fov/2)*.98+8),theta:Math.PI/2,phi:.8}:{target:[0,4.6,-1.5],dist:Math.max(46,(span/2)/(Math.tan(fov/2)*aspect)*1.06+DEPTH*1.6),theta:0,phi:1.0};
  const H=port?base:clearView(base);const dist=H.dist;
  orbit.home=H;orbit.maxDist=Math.max(dist*1.9,120);
  if(!first&&(st.tour||st.inspect))return;   // 1C95: a stage being looked at stays where it is; Reset uses the new view
  if(first){orbit.target=H.target.slice();orbit.dist=dist*1.55;orbit.theta=H.theta-.5;orbit.phi=.7;orbit.flyTo({target:H.target,distance:dist,theta:H.theta,phi:H.phi},reduce?10:2800)}
  else{const near=turned||Math.abs(orbit.theta-H.theta)<.6;orbit.flyTo({target:H.target,distance:dist,theta:port||near?H.theta:orbit.theta,phi:port||near?H.phi:orbit.phi},600)}}
/* 1C95 · the view that keeps every stage name clear: of the headline and its button, the controls on the right, the stage
   strip below, the edges and the other names. The window's room decides — with the menu open on a laptop the second name lay
   over the headline. A few distances and shifts are tried (sums only, nothing is drawn); the closest clear one wins. */
function clearView(H){const w=eng.w||0,h=eng.h||0;if(!(w>0&&h>0)||!st.stations.length)return H;
  const o=root.getBoundingClientRect();const box=r=>[r.left-o.left,r.top-o.top,r.right-o.left,r.bottom-o.top];const walls=[];
  const add=(el,m)=>{if(!el||el.hidden||getComputedStyle(el).display==='none')return;const r=el.getBoundingClientRect();if(r.width&&r.height){const b=box(r);walls.push([b[0]-m,b[1]-m,b[2]+m,b[3]+m])}};
  const h1=$('h1',host);if(h1){const g=document.createRange();g.selectNodeContents(h1);for(const r of g.getClientRects())if(r.width>2){const b=box(r);walls.push([b[0]-10,b[1]-4,b[2]+12,b[3]+4])}}
  add($('.hero-action',host),10);add(hud,8);add($('.bmf-scope',root),8);add($('.bmf-pad',root),8);add(rail,8);
  const size=st.stations.map(s=>{const c=s.label&&s.label.el.firstElementChild;return [c&&c.offsetWidth||150,c&&c.offsetHeight||50]});
  const over=(a,b)=>Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]));
  const f=1/Math.tan(eng.cam.fov*Math.PI/360),asp=w/h;
  const cost=(t,d,phi)=>{const sp=Math.sin(phi),cp=Math.cos(phi);   // the camera looks along -z (theta 0): x is across, y and z give height and depth
    const at=(x,y,z)=>{const X=x-t[0],Y=y-t[1],Z=z-t[2];const up=Y*sp-Z*cp,dep=d-(Y*cp+Z*sp);return [(X*f/asp/dep*.5+.5)*w,(.5-up*f/dep*.5)*h]};
    let c=0;const R=[];st.stations.forEach((s,i)=>{const p=st.layoutPts[i];if(!p)return;const [W0,H0]=size[i];const q=s.front?at(p[0],.2,p[2]+7.6):at(p[0],10.2,p[2]);
      const r=s.front?[q[0]-W0/2,q[1]+10,q[0]+W0/2,q[1]+10+H0]:[q[0]-W0/2,q[1]-H0,q[0]+W0/2,q[1]];
      for(const b of walls)c+=over(r,b)*4;for(const b of R)c+=over(r,[b[0]-6,b[1]-4,b[2]+6,b[3]+4])*4;R.push(r);
      const out=Math.max(0,10-r[0])+Math.max(0,r[2]-w+10)+Math.max(0,10-r[1])+Math.max(0,r[3]-h+10);c+=out*240;
      const e=at(p[0],3,p[2]),k=5.2*f/d*.5*h;const isl=[e[0]-k,e[1]-k*.8,e[0]+k,e[1]+k*.8];for(const b of walls)c+=over(isl,b)*.6;   // the island itself, a little
    });return c};
  let best=H,bc=Infinity;
  for(const phi of [H.phi,.9,1.1])for(let k=.86;k<=2.06;k+=.06)for(let dy=-2;dy<=20;dy+=2)for(let dx=-20;dx<=8;dx+=2){const t=[H.target[0]+dx,H.target[1]+dy,H.target[2]],d=H.dist*k;
    const c=cost(t,d,phi)+(k-.86)*900+Math.abs(dx)*9+Math.abs(dy)*5+Math.abs(phi-H.phi)*300;if(c<bc){bc=c;best={target:t,dist:d,theta:0,phi}}}
  return best}
function frame(t,dt){for(const s of st.stations){s.update(t);const b=s.bars;if(b){const k=Math.min(1,dt*4.5);b.ha+=(b.ta-b.ha)*k;b.hq+=(b.tq-b.hq)*k;
      b.a.scale=[.85,Math.max(.01,b.ha),.85];b.a.position[1]=b.ha/2+.01;b.a.dirty=true;b.q.scale=[.85,Math.max(.01,b.hq),.85];b.q.position[1]=b.hq/2+.01;b.q.dirty=true;s.barTop=Math.max(b.ha,b.hq)}
    const hi=(st.hover===s.code?1:0)+(st.sel===s.code?.8:0);if(s.cap){const sh=st.hover===s.code||st.sel===s.code;if(s.cap._sh!==sh){s.cap._sh=sh;s.cap.el.classList.toggle('show',sh)}}s._hi=(s._hi||0)+((hi)-(s._hi||0))*Math.min(1,dt*8);s.highlight(Math.min(1.4,s._hi))}
  if(cargo&&st.path){const L=st.pathL,total=L[L.length-1];const speed=reduce?3:9;const d=(t*speed)%total;const p=BM3D.pointAt(st.path,L,d);
    let near=false;for(const q of st.layoutPts){if(Math.hypot(q[0]-p.p[0],q[2]-p.p[2])<5.9){near=true;break}}cargo.visible=!near&&!st.inspect;cargo.position=[p.p[0],.18,p.p[2]];cargo.rotation=[0,Math.atan2(-p.dir[2],p.dir[0]),0];cargo.dirty=true}
  // gentle idle drift (keeps the scene alive)
  if(orbit&&!st.tour&&!st.inspect&&!reduce&&performance.now()-eng.lastInteract>9000&&!orbit.tween&&drawer.hidden){orbit.theta+=Math.sin(t*.12)*.00005}}   // 1C95: a small sway — the wide one slowly carried the names over the headline

/* ───── live data → labels, bars, rail ───── */
function updateData(force){if(!root)return;st.stats=computeStats();const list=stageList();const by=st.stats.by;
  let max=1;for(const s of list){const d=by[s.code];if(d){if(st.mode!=='quoted')max=Math.max(max,d.a);if(st.mode!=='actual')max=Math.max(max,d.q)}}
  const H=8;
  for(const sta of st.stations){const d=by[sta.code]||{a:0,q:0,n:0,na:0,nq:0};const card=sta.label.el.querySelector('.bmf-card-p');const show=visibleStage(sta.code);
    const pA=st.mode!=='quoted',pQ=st.mode!=='actual';
    card.innerHTML=(pA?`<span class="a" title="Actual invoices"><i></i>${d.na?short(d.a):'—'}</span>`:'')+(pQ?`<span class="q" title="Supplier quotations"><i></i>${d.nq?short(d.q):'—'}</span>`:'')+`<em>${d.n} line${d.n===1?'':'s'}</em>`;
    sta.label.el.classList.toggle('dim',!show);sta.bars.ta=pA?Math.max(.01,d.a/max*H):.01;sta.bars.tq=pQ?Math.max(.01,d.q/max*H):.01;
    const top=Math.max(pA?d.a:0,pQ?d.q:0);sta.cap.el.textContent=top>0?short(top):'';sta.cap.el.style.opacity=top>0?'':'0';
    if(sta.model){sta.model.mat.color=show?'#ffffff':(st.theme==='light'?'#a9bfdc':'#3b5275');sta.model._col=null}}
  $('.bmf-scope-t',root).textContent=scopeText();const T=st.stats.tot;$('.bmf-tot',root).innerHTML=(st.mode!=='quoted'?`<span class="a">Actual ${short(T.a)}</span>`:'')+(st.mode!=='actual'?`<span class="q">Quoted ${short(T.q)}</span>`:'');
  paintRail();if(st.sel&&!drawer.hidden)renderDrawer(st.sel,true)}
/* 1C95 · every stage is seen at once: one row when they fit, else two even rows — no sideways scrolling; with no room
   for two rows it steps aside (the names stand on the map, the arrows go from stage to stage) */
function railRows(){if(!rail)return;const n=rail.children.length,w=(rail.clientWidth||root.clientWidth-156)-16;if(!n||w<60)return;let rows=1;while(rows<n&&w/Math.ceil(n/rows)<158)rows++;const cols=String(Math.ceil(n/rows));
  if(rail.dataset.cols!==cols){rail.dataset.cols=cols;rail.style.setProperty('--cols',cols);root.classList.toggle('rail-rows',rows>1);root.classList.toggle('rail-off',rows>2)}}
function paintRail(){const list=stageList();const by=st.stats?st.stats.by:{};
  rail.innerHTML=list.map(s=>{const d=by[s.code]||{a:0,q:0,n:0,na:0,nq:0};const g=guideFor(s.code,s.name);const v=st.mode==='quoted'?d.q:st.mode==='actual'?d.a:(d.a||d.q);
    return`<button role="tab" data-code="${esc(s.code)}" aria-selected="${st.sel===s.code}" class="${st.sel===s.code?'on':''} ${visibleStage(s.code)?'':'dim'}" style="--c:${s.color}">${icon(g.scene)}<span class="n">${esc(s.num)}</span><span class="t">${esc(s.name)}</span><span class="v">${d.n?short(v):'—'}</span></button>`}).join('');railRows()}

/* ───── interaction ───── */
function pickCode(e){if(!eng)return null;const h=eng.pick(e.clientX,e.clientY,o=>o.userData&&o.userData.code);return h?h.obj.userData.code:null}
function onMove(e){if(e.buttons)return;const code=pickCode(e);setHover(code)}
function setHover(code){if(st.hover===code)return;st.hover=code;canvas.style.cursor=code?'pointer':'';for(const s of st.stations)s.label.el.classList.toggle('hover',s.code===code)}
function onUp(e){if(orbit&&orbit.moved())return;const code=pickCode(e);if(!code)return;const now=performance.now();if(code===onUp.last&&now-onUp.at<380){onUp.last=null;enterInspect(code);return}onUp.last=code;onUp.at=now;if(!st.inspect)select(code,true)}
function select(code,fly){if(st.inspect&&st.inspect!==code){enterInspect(code);return}st.sel=code;paintRail();for(const s of st.stations)s.label.el.classList.toggle('sel',s.code===code);
  const sta=st.stations.find(s=>s.code===code);if(sta&&orbit&&fly&&!st.inspect){const p=sta.grp.position;orbit.flyTo({target:[p[0]+4.2,2.2,p[2]-1.2],distance:27,theta:-.32,phi:.98},reduce?10:1300)}
  renderDrawer(code,false)}
function closeDrawer(){if(st.inspect){exitInspect(false)}drawer.hidden=true;root.classList.remove('drawer-open');st.sel=null;paintRail();for(const s of st.stations)s.label.el.classList.remove('sel')}
function showHint(){hintEl.hidden=false;hintEl.classList.add('on');clearTimeout(showHint.t);showHint.t=setTimeout(hideHint,2600)}
function hideHint(){hintEl.classList.remove('on');setTimeout(()=>{if(!hintEl.classList.contains('on'))hintEl.hidden=true},300)}

/* ───── zoom-in view: one station, numbered hotspots on the model ─────
   Positions are model coordinates of BM3D.world (see bm3d_world.js). Texts follow the researched
   stage guide. Stages without their own set use the scene's set, or their guide activities. */
const HS={
 factory:[
  {p:[-.8,3.5,-.6],t:'Fabrication hall',d:'The boiler is completed and inspected here before it is released for shipping.'},
  {p:[3.35,2.85,1.3],t:'Packing list',d:'Every package is numbered, weighed and measured for the forwarder and the haulier.'},
  {p:[-2.15,1.45,2.35],t:'Crates · ISPM 15',d:'Loose parts go into crates or bundles. Export timber is heat-treated (core 56 °C for 30 min) or fumigated, then stamped.'},
  {p:[1.05,3.8,2.15],t:'Lift & secure',d:'The drum rests on steel saddles. A crane and riggers lift it onto the trailer, then it is lashed and braced.'},
  {p:[0,1.3,3.0],t:'Final check',d:'The load is photographed and checked against the packing list before dispatch.'}],
 truck:[
  {on:'truck',p:[2.3,2.8,0],t:'Prime mover & trailer',d:'Flatbed, low loader, side curtain or container chassis — chosen for the size and weight of the cargo.'},
  {on:'truck',p:[5.3,1.5,0],t:'Escort & permit',d:'Oversized or heavy loads need a route survey and a Special Movement Permit; escorts and night moves may be required.'},
  {p:[-3.8,3.05,.6],t:'Route',d:'Bridges, height limits and tight turns are checked before an abnormal load travels.'},
  {p:[3.9,1.75,-2.0],t:'Waiting & surcharges',d:'Waiting time, tolls and fuel surcharges are added to the haulage bill when they happen.'}],
 truck07:[
  {on:'truck',p:[2.3,2.8,0],t:'Gate pass',d:'The haulier books a window and collects the box or cargo from the terminal with the gate pass.'},
  {on:'truck',p:[5.3,1.5,0],t:'Escort & permit',d:'Oversized cargo needs a movement permit for the route to site; escorts may be required.'},
  {p:[-3.8,3.05,.6],t:'Route to site',d:'The truck drives the approved route to the customer’s gate and the cargo is unloaded at site.'},
  {p:[3.9,1.75,-2.0],t:'Empty return',d:'The empty container goes back to the carrier’s depot — detention only stops then.'}],
 warehouse:[
  {p:[-1.9,1.85,2.15],t:'Receive & tally',d:'Cargo is received, counted and checked for damage on arrival.'},
  {p:[0,4.1,-.9],t:'Storage',d:'Charged per day or week and per cubic metre (CBM) while it waits for the next leg.'},
  {p:[2.4,1.65,3.05],t:'Stuffing / CFS',d:'Containers are stuffed or unstuffed here. A carrier’s box kept outside the terminal may already be on detention.'},
  {on:'forklift',p:[.2,1.5,0],t:'Handling',d:'Forklifts, cranes and labour move the cargo — billed as handling.'},
  {p:[3.85,1.25,-.2],t:'Fumigation',d:'The cargo is fumigated under a sheet when the destination requires it.'}],
 port:[
  {p:[3.0,2.0,-2.2],t:'Shipping instruction & B/L',d:'The SI goes to the carrier and the draft B/L is checked. After loading the carrier issues the B/L (original, telex release or sea waybill).'},
  {p:[4.4,4.35,-1.9],t:'Export declaration K2',d:'The forwarding agent files Customs Form K2 through SMK / uCustoms. Customs may select the cargo for examination.'},
  {p:[3.25,.95,.45],t:'Weighbridge · VGM',d:'Every packed container needs a verified gross mass (VGM) before loading — a SOLAS rule since 1 July 2016.'},
  {p:[4.6,1.45,.4],t:'Gate-in & cut-off',d:'Boxes gate in before the CY cut-off; the terminal checks them and stacks them for their vessel.'},
  {p:[-3.6,3.05,-2.4],t:'Container yard',d:'RTG cranes stack boxes by vessel and port of discharge; terminal handling (THC) is charged here.'},
  {p:[2.4,4.95,1.4],t:'Ship-to-shore crane',d:'STS cranes load the box on board. Out-of-gauge cargo on flat racks needs engineered lashing.'}],
 portImport:[
  {p:[3.0,2.0,-2.2],t:'Arrival notice & D/O',d:'The carrier sends the arrival notice; the B/L is exchanged for the delivery order (D/O).'},
  {p:[4.4,4.35,-1.9],t:'Import declaration K1',d:'Customs Form K1 is filed through SMK and import duty / SST paid where due.'},
  {p:[3.25,.95,.45],t:'Inspection',d:'Customs or other agencies inspect the cargo if it is selected.'},
  {p:[4.6,1.45,.4],t:'Gate pass',d:'The haulier collects with the gate pass. Demurrage starts once the free time ends.'},
  {p:[-3.6,3.05,-2.4],t:'Yard & free time',d:'Discharged boxes wait in the yard until they are cleared and collected.'},
  {p:[2.4,4.95,1.4],t:'Discharge · DTHC',d:'STS cranes discharge the cargo; destination terminal handling (DTHC) is charged.'}],
 ship:[
  {on:'ship',p:[-2.35,3.4,0],t:'Carrier booking',d:'Space is booked with the carrier; the voyage may tranship at a hub port.'},
  {on:'ship',p:[.6,2.95,0],t:'Freight + surcharges',d:'Priced per container, plus BAF (bunker), LSS (low-sulphur) and CAF (currency) that move with fuel and exchange rates.'},
  {on:'ship',p:[3.0,1.75,0],t:'Insurance',d:'Cargo is insured according to the Incoterms — Institute Cargo Clauses A, B or C, usually on CIF value + 10%.'},
  {on:'grp',p:[-3.9,4.4,-2.6],t:'ETD / ETA',d:'The carrier tracks the voyage and updates ETD / ETA; a delay moves every date after it.'},
  {on:'grp',p:[3.9,1.7,2.4],t:'East Malaysia',d:'Peninsular Malaysia ↔ Sarawak legs use domestic vessels again (cabotage, since 2024). Check the current rule for Sabah and Labuan.'}],
 site:[
  {p:[.6,1.35,-2.25],t:'Lift plan & permit',d:'The lift is planned from a risk assessment; work starts under a permit-to-work after the site safety induction.'},
  {p:[-2.6,2.55,2.4],t:'Mobile crane · PMA',d:'The crane holds a valid certificate of fitness (PMA); DOSH inspects mobile cranes every 15 months.'},
  {p:[.2,1.5,1.25],t:'Lifting team',d:'A competent crane operator works with a lifting supervisor, rigger and signalman.'},
  {p:[1.0,1.0,2.2],t:'Set on foundation',d:'The boiler is rigged and set onto its foundation or plinth.'},
  {p:[1.9,1.65,.2],t:'Small parts',d:'Forklifts and labour handle the smaller parts.'}],
 customs:[
  {p:[-1.6,2.8,-1.6],t:'Declaration',d:'The declaration is lodged electronically and checked by Customs.'},
  {p:[2.1,3.3,1.8],t:'Scanning',d:'Selected containers drive through the scanner.'},
  {p:[1.2,1.4,.9],t:'Examination',d:'Officers may open and examine the cargo.'},
  {p:[-2.5,1.3,2.2],t:'Release',d:'Once released, the haulier can move the cargo on.'}],
 train:[
  {p:[-1,3.5,-1.25],t:'Rail gantry',d:'Containers are lifted between trucks and wagons by gantry crane or reach stacker.'},
  {p:[-2,1.4,0],t:'Wagons',d:'Boxes travel on flat wagons between the port and the inland depot.'},
  {p:[4.6,2.1,.9],t:'Schedule',d:'Trains run to a fixed schedule — the rail cut-off applies.'}],
 plane:[
  {p:[1,2.4,0],t:'Air waybill',d:'The airline or agent issues the air waybill (AWB).'},
  {p:[0,1.2,1.6],t:'Screening & ULDs',d:'Cargo is screened and built up on pallets or into ULDs.'},
  {p:[-2.4,2.2,-2.6],t:'Airline handling',d:'Handling and security charges are billed per kilogram.'}]};
function hotspotsFor(code,scene,g,imp){
  if(code==='07'&&scene==='truck')return HS.truck07;if(scene==='port'&&imp)return HS.portImport;if(HS[scene])return HS[scene];
  const acts=(g.activities||[]).slice(0,5);return acts.map((a,i)=>{const ang=i/Math.max(1,acts.length)*Math.PI*2;const t=a.split(/[:.—]/)[0].slice(0,34);return{p:[Math.cos(ang)*3,3.2+(i%2)*.6,Math.sin(ang)*3],t,d:a}})}
function buildPins(sta,s,g,scene){sta.pins=[];const list=hotspotsFor(s.code,scene,g,sta.imp);
  list.forEach((h,i)=>{const obj=h.on==='truck'?sta.truck:h.on==='ship'?sta.ship:h.on==='forklift'?sta.forklift:h.on==='grp'?sta.grp:sta.lift;if(!obj)return;
    const el=document.createElement('div');el.className='bmf-pinwrap';el.innerHTML=`<button type="button" class="bmf-pin" style="--c:${s.color}" aria-label="${esc(h.t)}"><b>${i+1}</b><span class="t">${esc(h.t)}</span><span class="d">${esc(h.d)}</span></button>`;
    el.querySelector('button').addEventListener('click',ev=>{ev.stopPropagation();focusPin(s.code,i)});
    const L=eng.label(el,h.p,{obj,when:()=>st.inspect===s.code});sta.pins.push({h,el,L,obj})})}
function pinsHTML(code){if(st.inspect!==code)return'';const sta=st.stations.find(x=>x.code===code);if(!sta||!sta.pins||!sta.pins.length)return'';
  return`<section class="bmf-inview"><h4>In this 3D view</h4><ol>${sta.pins.map((p,i)=>`<li><button data-dact="pin" data-pin="${i}" class="${st.pin===i?'on':''}"><b>${i+1}</b><span><strong>${esc(p.h.t)}</strong>${esc(p.h.d)}</span></button></li>`).join('')}</ol></section>`}
function pinWorld(pin){const w=pin.obj.world;return w?BM3D.M4.point(w,pin.h.p):[0,0,0]}
function focusPin(code,i){const sta=st.stations.find(x=>x.code===code);if(!sta||!sta.pins[i])return;if(st.inspect!==code){enterInspect(code);setTimeout(()=>focusPin(code,i),900);return}
  st.pin=i;sta.pins.forEach((p,k)=>p.el.classList.toggle('open',k===i));const w=pinWorld(sta.pins[i]);
  if(orbit){const off=drawerW()?2.4:0,th=-.5;/* fixed, readable angle */orbit.flyTo({target:[w[0]+Math.cos(th)*off,drawerW()?Math.max(1.2,w[1]-.6):w[1]-3.4,w[2]-Math.sin(th)*off],distance:({port:19,customs:15,ship:14}[sta.scene]||12),theta:th,phi:Math.min(orbit.phi,1.0)},reduce?10:900)}
  $$('.bmf-inview button',drawer).forEach(b=>b.classList.toggle('on',Number(b.dataset.pin)===i))}
const drawerW=()=>root&&root.offsetWidth>900?1:0;
const ORB={};function restoreOrbit(){if(!orbit)return;orbit.minDist=ORB.minDist||22;orbit.maxDist=ORB.maxDist||orbit.maxDist;orbit.auto=0;orbit.zoomNeedsFocus=true}
function enterInspect(code){if(!eng||!orbit)return;const sta=st.stations.find(x=>x.code===code);if(!sta)return;stopTour();
  if(st.inspect&&st.inspect!==code){const prev=st.stations.find(x=>x.code===st.inspect);if(prev){prev.setInspect(false);prev.pins.forEach(p=>p.el.classList.remove('open'))}}
  if(!st.inspect){ORB.minDist=orbit.minDist;ORB.maxDist=orbit.maxDist}
  st.inspect=code;st.pin=null;root.classList.add('inspecting');
  for(const s of st.stations){const on=s.code===code;s.grp.visible=on;s.bars.a.visible=s.bars.q.visible=false}for(const r of routeObjs)r.visible=false;if(cargo)cargo.visible=false;
  sta.setInspect(true);orbit.minDist=6;orbit.maxDist=70;orbit.auto=.07;orbit.zoomNeedsFocus=false;
  const p=sta.grp.position,th=-.5;// keep the model left of the details panel: shift the target to the camera's right
  const off=drawerW()?4.6:0,ty=drawerW()?2.4:-1.4;/* narrow screens: bottom sheet, so lift the model above it */orbit.flyTo({target:[p[0]+Math.cos(th)*off,ty,p[2]-Math.sin(th)*off],distance:drawerW()?23:27,theta:th,phi:.94},reduce?10:1400);
  const ib=$('.bmf-ibar',root);ib.hidden=false;$('.bmf-ibar-t',ib).textContent=`Stage ${sta.stage.num} · ${sta.stage.name}`;ib.style.setProperty('--c',sta.stage.color);
  st.sel=null;select(code,false)}
function exitInspect(fly){if(!st.inspect)return;const code=st.inspect;const sta=st.stations.find(x=>x.code===code);st.inspect=null;st.pin=null;root.classList.remove('inspecting');$('.bmf-ibar',root).hidden=true;
  for(const s of st.stations){s.grp.visible=true;s.bars.a.visible=s.bars.q.visible=true;if(s.pins)s.pins.forEach(p=>p.el.classList.remove('open'))}for(const r of routeObjs)r.visible=true;
  if(sta)sta.setInspect(false);restoreOrbit();
  if(fly&&sta){const p=sta.grp.position;orbit.flyTo({target:[p[0]+4.2,2.2,p[2]-1.2],distance:27,theta:-.32,phi:.98},reduce?10:1200)}
  if(!drawer.hidden&&st.sel)renderDrawer(st.sel,true)}

/* ───── drawer ───── */
function L(g,key){return g[key]}
function renderDrawer(code,keepScroll){const s=stageList().find(x=>x.code===code);if(!s){closeDrawer();return}const g=guideFor(code,s.name);const d=(st.stats&&st.stats.by[code])||{a:0,q:0,n:0,na:0,nq:0,proj:new Set(),sup:new Map(),codes:new Map()};
  const {services}=G();const feeNotes=(window.BM_STAGE_GUIDE&&window.BM_STAGE_GUIDE.fees)||{};
  const codes=Object.keys(services).filter(c=>c.slice(0,2)===code).sort();for(const c of d.codes.keys())if(c.slice(0,2)===code&&!codes.includes(c))codes.push(c);
  const maxAQ=Math.max(1,d.a,d.q);const sup=[...d.sup.entries()].sort((a,b)=>(b[1].a+b[1].q)-(a[1].a+a[1].q)).slice(0,5);
  const list=(arr,cls)=>arr&&arr.length?`<ul class="${cls||''}">${arr.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:'';
  const chips=arr=>arr&&arr.length?`<div class="bmf-chips">${arr.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`:'';
  const summary=L(g,'summary')||autoSummary(code,s.name,codes,services);
  const html=`<header class="bmf-dh" style="--c:${s.color}"><div class="bmf-dh-ic">${icon(g.scene)}</div><div><small>STAGE ${esc(s.num)} · ${esc(SCENE_LABEL[g.scene]||'Stage')}</small><h3>${esc(s.name)}</h3>${g.tagline?`<p>${esc(g.tagline)}</p>`:''}</div><button class="bmf-x" data-dact="close" aria-label="Close stage details">×</button></header>
  <div class="bmf-db">
   <div class="bmf-kpi"><div class="a"><span>Actual</span><b>${d.na?money(d.a):'—'}</b><small>${d.na} invoice line${d.na===1?'':'s'}</small></div></div>
   <p class="bmf-meta">${d.proj.size} project${d.proj.size===1?'':'s'} · scope: ${esc(scopeText())}</p>
   ${pinsHTML(code)}
   <section><h4>What happens here</h4><p>${esc(summary)}</p>${g.missing?`<p class="bmf-note">No written guide for this stage yet${st.canEdit?' — use “Edit guide” to add one.':'.'}</p>`:''}</section>
   ${L(g,'activities')&&L(g,'activities').length?`<section><h4>Key activities</h4>${list(L(g,'activities'),'bmf-steps')}</section>`:''}
   <section><h4>Charges in this stage</h4><div class="bmf-fees">${codes.length?codes.map(c=>{const v=d.codes.get(c)||{a:0,q:0,n:0};return`<div class="bmf-fee ${v.n?'':'empty'}"><div class="bmf-fee-h"><b>${esc(c)}</b><span>${esc(services[c]||'')}</span></div>${feeNotes[c]?`<p>${esc(feeNotes[c])}</p>`:''}<div class="bmf-fee-v"><span class="a">${v.a?short(v.a):'—'}</span><em>${v.n} line${v.n===1?'':'s'}</em>${v.n?`<button data-dact="fee" data-fee="${esc(c)}" title="Filter the Journey to ${esc(c)}">Filter ↘</button>`:''}</div></div>`}).join(''):'<p class="bmf-note">No service codes yet.</p>'}</div></section>
   ${L(g,'watch')&&L(g,'watch').length?`<section class="warn"><h4>Watch out</h4>${list(L(g,'watch'),'bmf-warn')}</section>`:''}
   ${g.documents&&g.documents.length?`<section><h4>Documents</h4>${chips(g.documents)}</section>`:''}
   ${g.parties&&g.parties.length?`<section><h4>Who is involved</h4>${chips(g.parties)}</section>`:''}
   ${g.duration?`<section><h4>Typical timing</h4><p>${esc(g.duration)}</p></section>`:''}
   ${sup.length?`<section><h4>Top suppliers in this scope</h4><div class="bmf-sup">${sup.map(([n,v])=>`<div><span>${esc(n)}</span><b>${short(v.a+v.q)}</b><small>${v.n} line${v.n===1?'':'s'}</small></div>`).join('')}</div></section>`:''}
   ${g.sources&&g.sources.length?`<section class="src"><h4>Sources</h4><ol>${g.sources.map(x=>`<li>${x.u?`<a href="${esc(x.u)}" target="_blank" rel="noopener noreferrer">${esc(x.t||x.u)}</a>`:esc(x.t)}</li>`).join('')}</ol>${g.custom?`<p class="bmf-note">Edited by ${esc(g.updatedBy||'—')}${g.updatedAt?' · '+esc(String(g.updatedAt).slice(0,10)):''}</p>`:`<p class="bmf-note">Reviewed ${esc((window.BM_STAGE_GUIDE&&window.BM_STAGE_GUIDE.reviewed)||'')} · general guidance, always follow your forwarder and the authorities.</p>`}</section>`:''}
  </div>
  <footer class="bmf-df">${eng?(st.inspect===code?`<button data-dact="uninspect" class="ghost">← Back</button>`:`<button data-dact="inspect" class="zoom">⤢ Zoom in</button>`):''}<button data-dact="lanes">Show these fees ↓</button>${st.canEdit?`<button data-dact="edit" class="ghost">✎ Edit guide</button>`:''}</footer>`;
  const sc=keepScroll?$('.bmf-db',drawer)?.scrollTop:0;drawer.innerHTML=html;drawer.style.setProperty('--c',s.color);drawer.hidden=false;root.classList.add('drawer-open');if(keepScroll&&sc)$('.bmf-db',drawer).scrollTop=sc}
function autoSummary(code,name,codes,services){const parts=codes.slice(0,4).map(c=>services[c]).filter(Boolean);return name+(parts.length?' covers: '+parts.join('; ')+'.':'.')}
function onDrawerClick(e){const b=e.target.closest('[data-dact]');if(!b)return;
  const a=b.dataset.dact;if(a==='close'){if(st.inspect)exitInspect();closeDrawer()}else if(a==='inspect')enterInspect(st.sel);else if(a==='uninspect')exitInspect(true);else if(a==='pin')focusPin(st.sel,Number(b.dataset.pin));else if(a==='lanes')scrollToLane(st.sel);else if(a==='edit')openEditor(st.sel);else if(a==='fee')filterFee(b.dataset.fee)}
function scrollToLane(code){const lanes=$('#lanes');if(!lanes)return;const heads=$$('.lane',lanes);const lane=heads.find(l=>(l.querySelector('.lane-no')?.textContent||'').includes(code)||l.dataset.stage===code)||null;
  const target=lane||$('#timelineShell');if(target){target.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start'});if(lane){lane.classList.add('bmf-flash');setTimeout(()=>lane.classList.remove('bmf-flash'),2200);const sc=lane.closest('.timeline-scroll');if(sc){const r=lane.getBoundingClientRect(),rs=sc.getBoundingClientRect();sc.scrollBy({left:r.left-rs.left-20,behavior:reduce?'auto':'smooth'})}}}}
function filterFee(code){const sel=$('#service');if(!sel)return;if(![...sel.options].some(o=>o.value===code)){toast('This fee type is not in the filter list');return}sel.value=code;sel.dispatchEvent(new Event('change',{bubbles:true}));sel.dispatchEvent(new Event('input',{bubbles:true}));toast('Journey filtered to '+code+' — use “Clear filters” to undo');setTimeout(()=>scrollToLane(st.sel),250)}
function toast(msg){if(typeof window.toast==='function'){try{window.toast(msg);return}catch(e){}}let t=$('.bmf-toast');if(!t){t=document.createElement('div');t.className='bmf-toast';document.body.append(t)}t.textContent=msg;t.classList.add('on');clearTimeout(toast.t);toast.t=setTimeout(()=>t.classList.remove('on'),2600)}

/* ───── guide editor (managers / admins) ───── */
function openEditor(code){const s=stageList().find(x=>x.code===code);if(!s)return;const g=guideFor(code,s.name);const lines=a=>(a||[]).join('\n');
  const wrap=document.createElement('div');wrap.className='bmf-editor';wrap.setAttribute('role','dialog');wrap.setAttribute('aria-modal','true');wrap.setAttribute('aria-label','Edit stage guide');
  wrap.innerHTML=`<form class="bmf-ed"><header><div><small>STAGE ${esc(s.num)} GUIDE</small><h3>${esc(s.name)}</h3></div><button type="button" class="bmf-x" data-ed="cancel" aria-label="Close">×</button></header>
  <div class="bmf-ed-b"><label>3D scene<select name="scene">${W.SCENES.map(t=>`<option value="${t}" ${g.scene===t?'selected':''}>${SCENE_LABEL[t]}</option>`).join('')}</select></label>
  <label>One-line tagline<input name="tagline" maxlength="200" value="${esc(g.tagline||'')}"></label>
  <label>What happens here<textarea name="summary" rows="3" maxlength="1200">${esc(g.summary||'')}</textarea></label>
  <div class="bmf-ed-g"><label>Key activities <small>one per line</small><textarea name="activities" rows="6">${esc(lines(g.activities))}</textarea></label>
  <label>Watch out <small>one per line</small><textarea name="watch" rows="6">${esc(lines(g.watch))}</textarea></label>
  <label>Documents <small>one per line</small><textarea name="documents" rows="4">${esc(lines(g.documents))}</textarea></label>
  <label>Who is involved <small>one per line</small><textarea name="parties" rows="4">${esc(lines(g.parties))}</textarea></label></div>
  <label>Typical timing<input name="duration" maxlength="160" value="${esc(g.duration||'')}"></label>
  <label>Sources <small>one per line: Title | https://link</small><textarea name="sources" rows="3">${esc((g.sources||[]).map(x=>(x.t||'')+(x.u?' | '+x.u:'')).join('\n'))}</textarea></label>
  <p class="bmf-ed-msg" role="alert"></p></div>
  <footer>${g.custom?'<button type="button" class="ghost danger" data-ed="reset">Reset to default</button>':''}<span></span><button type="button" class="ghost" data-ed="cancel">Cancel</button><button type="submit">Save guide</button></footer></form>`;
  document.body.append(wrap);const form=$('form',wrap);setTimeout(()=>form.elements.tagline.focus(),30);
  const close=()=>wrap.remove();
  wrap.addEventListener('click',async e=>{const b=e.target.closest('[data-ed]');if(e.target===wrap||b&&b.dataset.ed==='cancel'){close();return}
    if(b&&b.dataset.ed==='reset'){if(!confirm('Reset this stage guide to the shipped default?'))return;try{const r=await fetch('/api/journey-guide/'+encodeURIComponent(code),{method:'DELETE'});const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'Reset failed');delete st.overrides[code];close();afterGuideChange(code);toast('Guide reset to default')}catch(err){$('.bmf-ed-msg',wrap).textContent=err.message}}});
  wrap.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();close()}});
  form.addEventListener('submit',async e=>{e.preventDefault();const f=form.elements;const split=v=>String(v||'').split('\n').map(x=>x.trim()).filter(Boolean);
    const guide={scene:f.scene.value,tagline:f.tagline.value,summary:f.summary.value,activities:split(f.activities.value),watch:split(f.watch.value),documents:split(f.documents.value),parties:split(f.parties.value),duration:f.duration.value,
      sources:split(f.sources.value).map(l=>{const i=l.lastIndexOf('|');return i>0?{t:l.slice(0,i).trim(),u:l.slice(i+1).trim()}:/^https?:\/\//i.test(l)?{t:l,u:l}:{t:l,u:''}})};
    const btn=form.querySelector('[type=submit]');btn.disabled=true;btn.textContent='Saving…';
    try{const r=await fetch('/api/journey-guide/'+encodeURIComponent(code),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({guide})});const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'Save failed');
      st.overrides[code]=d;close();afterGuideChange(code);toast('Stage guide saved for everyone')}catch(err){$('.bmf-ed-msg',wrap).textContent=err.message;btn.disabled=false;btn.textContent='Save guide'}})}
function afterGuideChange(code){const sta=st.stations.find(s=>s.code===code);const s=stageList().find(x=>x.code===code);if(sta&&s&&guideFor(code,s.name).scene!==sta.scene)buildWorld();renderDrawer(code,true);paintRail()}

/* ───── guided tour (video-style chapters) ───── */
function toggleTour(){if(st.tour)stopTour();else startTour()}
function startTour(){const list=stageList();if(!list.length)return;if(st.inspect)exitInspect(false);closeDrawer();st.tour={i:-1,list,timer:0};root.classList.add('touring');host.classList.add('bmf-touring');$('[data-act="tour"] span',hud).textContent='Stop';story.hidden=false;nextStop()}
function nextStop(){const t=st.tour;if(!t)return;t.i++;if(t.i>=t.list.length){stopTour(true);return}const s=t.list[t.i];const sta=st.stations.find(x=>x.code===s.code);const d=(st.stats&&st.stats.by[s.code])||{a:0,q:0,n:0,na:0,nq:0};const g=guideFor(s.code,s.name);
  st.sel=s.code;paintRail();for(const x of st.stations)x.label.el.classList.toggle('sel',x.code===s.code);
  if(sta&&orbit){const p=sta.grp.position;orbit.flyTo({target:[p[0]-6.5,3.2,p[2]-.8],distance:36,theta:(t.i%2?.36:-.3),phi:.98},reduce?10:1700)}
  story.style.setProperty('--c',s.color);story.innerHTML=`<div class="bmf-story-n">${esc(s.num)}</div><div class="bmf-story-b"><small>${esc(SCENE_LABEL[g.scene]||'Stage')} · ${t.i+1} / ${t.list.length}</small><h3>${esc(s.name)}</h3><p>${esc(g.tagline||g.summary||'')}</p><div class="bmf-story-v">${st.mode!=='quoted'?`<span class="a">Actual ${d.na?short(d.a):'—'}</span>`:''}${st.mode!=='actual'?`<span class="q">Quoted ${d.nq?short(d.q):'—'}</span>`:''}<em>${d.n} lines</em></div></div><div class="bmf-story-bar"><i></i></div>`;
  story.classList.remove('in');void story.offsetWidth;story.classList.add('in');t.timer=setTimeout(nextStop,reduce?2600:4600)}
function stopTour(finished){const t=st.tour;if(!t)return;clearTimeout(t.timer);st.tour=null;root.classList.remove('touring');host.classList.remove('bmf-touring');const b=$('[data-act="tour"] span',hud);if(b)b.textContent='Tour';story.hidden=true;if(finished&&orbit)orbit.reset(1400);st.sel=null;paintRail();for(const x of st.stations)x.label.el.classList.remove('sel')}

/* ───── lifecycle ───── */
let pending=0;function schedule(){clearTimeout(pending);pending=setTimeout(()=>{if(!root)return;const sig=stageList().map(s=>s.code+':'+s.name+':'+guideFor(s.code,s.name).scene).join('|');if(eng&&sig!==st.sig){st.sig=sig;buildWorld()}else updateData()},140)}
function viewActive(){const v=document.body.dataset.bmView||'journey';return v==='journey'}
function syncActive(){if(eng)eng.setActive(viewActive())}
async function loadOverrides(){try{const r=await fetch('/api/journey-guide',{cache:'no-store'});if(r.ok){const d=await r.json();st.overrides=d.overrides||{};schedule();if(st.sel&&!drawer.hidden)renderDrawer(st.sel,true)}}catch(e){}}
function start(){if(!build())return;paintHud();
  const user=window.BM_CURRENT_USER;const perm=u=>u&&(u.role==='admin'||(['manager','coo'].includes(u.role)&&u.permissions&&u.permissions.journey==='edit'));st.canEdit=perm(user);
  if(window.BM_AUTH_READY)window.BM_AUTH_READY.then(u=>{st.canEdit=perm(u);if(st.sel&&!drawer.hidden)renderDrawer(st.sel,true)}).catch(()=>{});
  const ok=initEngine();st.sig=stageList().map(s=>s.code+':'+s.name+':'+guideFor(s.code,s.name).scene).join('|');if(ok)buildWorld();else{paintRail();updateData(true)}
  const lanes=$('#lanes');if(lanes)new MutationObserver(schedule).observe(lanes,{childList:true});const pills=$('#stagePills');if(pills)new MutationObserver(schedule).observe(pills,{childList:true,subtree:true,attributes:true,attributeFilter:['class','aria-pressed']});
  new MutationObserver(syncActive).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});syncActive();
  new MutationObserver(()=>{const t=themeName();if(t!==st.theme){st.theme=t;stageClass();if(eng)buildWorld()}}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  loadOverrides();window.addEventListener('resize',()=>{clearTimeout(start.rt);start.rt=setTimeout(()=>{railRows();fit(false)},300)});
  // 1C95: opening or folding the side menu changes the room without a window resize
  if(window.ResizeObserver){let was=0;new ResizeObserver(e=>{const w=Math.round(e[0].contentRect.width);if(!w||Math.abs(w-was)<24)return;const first=!was;was=w;railRows();if(first)return;clearTimeout(start.rt);start.rt=setTimeout(()=>fit(false),300)}).observe(root)}
  window.BMFlow={select:c=>select(c,true),inspect:c=>enterInspect(c),uninspect:()=>exitInspect(true),close:closeDrawer,tour:startTour,stop:stopTour,refresh:()=>{st.sig='';schedule()},state:st,cam:()=>orbit?{dist:orbit.dist,theta:orbit.theta,phi:orbit.phi,target:orbit.target.slice()}:null}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>setTimeout(start,60));else setTimeout(start,60);
})();
