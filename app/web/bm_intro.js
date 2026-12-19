/* BoilerMech V164A — cinematic intro after sign-in.
   Plays once per sign-in (login.html sets the sessionStorage flag), can be switched off by each
   user (localStorage) and replayed from Journey ▸ Film. It covers the workspace while it boots,
   then ends on an "at a glance" panel with live numbers from the ledger.
   Presentation only: it never changes data, filters, permissions or requests. */
(()=>{'use strict';
const OFF_KEY='bm_intro_off_v1';
const reduce=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const isOff=()=>{try{return localStorage.getItem(OFF_KEY)==='1'}catch(e){return false}};
const setOff=v=>{try{v?localStorage.setItem(OFF_KEY,'1'):localStorage.removeItem(OFF_KEY)}catch(e){}};
/* V1C·14: the intro is the bright miniature world (BM3D.cine.diorama) when it is loaded, the dusk film otherwise */
// 1C85: bright from the first moment — the 3D scripts load after this one, and until they had, the film started on the
// dark background (a black screen for a second or two, then a jump to the bright one). The main page always has the map.
const DAY=()=>{const B=window.BM3D;return !(B&&B.cine&&!B.cine.diorama)};
const theme=()=>DAY()?'light':'dark';
const durOf=c=>c.dur*(DAY()?1.4:1);   // the map has more to watch in each place
// 1C81: the chapters where the lorry, the crane or the ship moves are longer — they drove and sailed too fast

/* Film chapters. 01–06 follow the camera path of BM3D.world.cinematic (factory → site). */
const CH=[
 {id:'start',label:'Start',eye:'BoilerMech Energy · Logistics Intelligence',title:['From factory',{em:'to site.'}],line:'Every shipment, every fee and every supplier — one journey.',dur:4.4},
 {id:'factory',label:'Factory',eye:'Origin · Subang, Selangor',title:['Factory'],line:'Boilers and parts are packed, crated and lifted onto the trailer.',dur:3.9},
 {id:'haulage',label:'Haulage',eye:'Inland transport',title:['Haulage'],line:'Prime movers and low-loaders carry the load to the port, with escorts and permits for oversize cargo.',dur:5.4},
 {id:'port',label:'Port',eye:'Port of loading',title:['Port Klang'],line:'Export declaration, VGM, terminal handling and loading on board.',dur:4.4},
 {id:'ocean',label:'Ocean',eye:'Ocean freight',title:['Ocean'],line:'FCL, LCL or breakbulk — across the sea to the port of discharge.',dur:5.6},
 {id:'arrival',label:'Arrival',eye:'Port of discharge',title:['Arrival'],line:'Delivery order, import clearance and discharge at the destination port.',dur:4.3},
 {id:'site',label:'Site',eye:'Delivery & installation',title:['Site'],line:'Crane, riggers and the boiler set down on its foundation.',dur:4.6},
 {id:'glance',label:'At a glance',final:true}
];
const FILM=CH.filter(c=>!c.final).length-1; // numbered chapters (01–06)
const ACC={dark:['#2dd4bf','#38bdf8','#818cf8'],light:['#0d9488','#0284c7','#4f46e5']};
const hex2=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const mixHex=(a,b,k)=>{const A=hex2(a),B=hex2(b);return'#'+A.map((v,i)=>Math.round(v+(B[i]-v)*k).toString(16).padStart(2,'0')).join('')};
const grad=(k,th)=>{const c=ACC[th];return k<.5?mixHex(c[0],c[1],k*2):mixHex(c[1],c[2],(k-.5)*2)};

let S=null;
function userFirst(){const u=window.BM_CURRENT_USER;if(!u)return'';const n=String(u.displayName||u.name||u.username||'').trim();if(!n)return'';
  const f=n.includes('@')?n.split('@')[0].split(/[._-]/)[0]:n.split(/\s+/)[0];return f?f.charAt(0).toUpperCase()+f.slice(1):''}
function lineFor(c){if(c.id==='start'){const f=userFirst();return(f?`Welcome back, ${f}. `:'Welcome back. ')+c.line}return c.line}
function titleHTML(parts){const th=theme();let i=0;
  return parts.map(p=>{const em=typeof p==='object';const txt=em?p.em:p;const n=[...txt.replace(/\s/g,'')].length;let j=0;
    const words=txt.split(' ').map(w=>'<span class="w">'+[...w].map(ch=>{const col=em?` color:${grad(n>1?j/(n-1):0,th)}`:'';j++;return`<span class="c" style="--i:${i++};${col}">${esc(ch)}</span>`}).join('')+'</span>').join(' ');
    return em?`<em>${words}</em>`:words}).join(' ')}

/* V1C·15: the closing card shows what the workspace does — no counts, no amounts */
const FEATS=[{t:'Invoice checks',d:'AI reads each invoice and checks it against its quotation.',ic:'<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="m9.5 14 2 2 3.5-4"/>'},
  {t:'Quotations',d:'Build, compare and approve supplier rates.',ic:'<path d="M4 6h16M4 12h10M4 18h7"/><circle cx="18" cy="16" r="3"/>'},
  {t:'Packing lists',d:'Every package in 3D, planned into containers.',ic:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>'},
  {t:'Journey & insights',d:'Costs stage by stage, from Subang to site.',ic:'<path d="M4 18c3-7 6 2 9-5s5-6 7-6"/><circle cx="4" cy="18" r="1.6"/><circle cx="20" cy="7" r="1.6"/>'}];
function fillStats(s){s.statsDone=true}

/* ───── film ───── */
function play(opt){if(S)return;opt=opt||{};
  const el=document.createElement('div');el.id='bmIntro';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label','BoilerMech journey film');el.tabIndex=-1;
  el.innerHTML=`<div class="bmi-aurora" aria-hidden="true"></div><canvas class="bmi-gl" aria-hidden="true"></canvas><div class="bmi-labels" aria-hidden="true"></div><div class="bmi-veil" aria-hidden="true"></div><div class="bmi-grain" aria-hidden="true"></div>
   <div class="bmi-lb t" aria-hidden="true"></div><div class="bmi-lb b" aria-hidden="true"></div>
   <header class="bmi-top"><div class="bmi-brand"><div class="tile"><img src="/boilermech_energy_logo.png" alt=""></div><div><b>BOILERMECH</b><span>Logistics Intelligence</span></div></div>
     <button type="button" class="bmi-skip" data-act="skip">Skip intro <kbd>Esc</kbd></button></header>
   <div class="bmi-stage" aria-live="polite"><svg class="bmi-num" aria-hidden="true"><text x="0" y=".86em"></text></svg><div class="bmi-eye"><span class="n"></span><i></i><span class="t"></span></div><h1 class="bmi-title"></h1><p class="bmi-line"></p></div>
   <nav class="bmi-index" aria-label="Chapters">${CH.map((c,i)=>`<button type="button" data-go="${i}" aria-label="${esc(c.label)}"><span class="l">${i&&!c.final?String(i).padStart(2,'0')+' · ':''}${esc(c.label)}</span><i><b></b></i></button>`).join('')}</nav>
   <div class="bmi-hint" aria-hidden="true"><span class="mouse"></span>Scroll or use the arrow keys</div>
   <section class="bmi-final" aria-label="At a glance">
     <div class="k"><i></i>BoilerMech · At a glance</div>
     <h2>Your logistics, <em>in one view.</em></h2>
     <p class="lead">Invoices, quotations and packing lists — from the factory in Subang to the site, in one place.</p>
     <div class="bmi-feats">${FEATS.map(f=>`<div class="bmi-feat"><span class="ic" aria-hidden="true"><svg viewBox="0 0 24 24">${f.ic}</svg></span><b>${esc(f.t)}</b><span class="lbl">${esc(f.d)}</span></div>`).join('')}</div>
     <div class="bmi-actions"><div class="left"><button type="button" class="bmi-enter" data-act="enter">Enter workspace <svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button><button type="button" class="bmi-again" data-act="again">Watch again</button></div>
       <label class="bmi-auto"><input type="checkbox" class="bmi-auto-in"><span class="sw" aria-hidden="true"></span>Play this film after every sign-in</label></div>
   </section>
   <div class="bmi-bar" aria-hidden="true"><i></i></div>`;
  if(DAY())el.classList.add('day');
  document.body.append(el);document.documentElement.classList.add('bm-intro-open');
  const s=S={el,opt,ch:-1,chT:0,last:0,closing:false,eng:null,world:null,cam:null,ranges:null,raf:0,statWait:null,statsDone:false,prevFocus:document.activeElement,navAt:0,wheel:0,swapT:0};
  el.querySelector('.bmi-auto-in').checked=!isOff();
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!el.contains(b))return;
    if(b.dataset.go!=null)go(+b.dataset.go);else if(b.dataset.act==='skip'||b.dataset.act==='enter')close();else if(b.dataset.act==='again'){s.statsDone=false;go(1)}});
  el.querySelector('.bmi-auto-in').addEventListener('change',e=>setOff(!e.target.checked));
  el.addEventListener('wheel',e=>{e.preventDefault();if(CH[s.ch]&&CH[s.ch].final&&el.querySelector('.bmi-final').contains(e.target))return;s.wheel+=e.deltaY;const now=performance.now();
    if(Math.abs(s.wheel)>60&&now-s.navAt>750){go(s.ch+(s.wheel>0?1:-1));s.wheel=0}},{passive:false});
  let ty=null;el.addEventListener('touchstart',e=>{ty=e.touches[0].clientY},{passive:true});
  el.addEventListener('touchend',e=>{if(ty==null)return;const dy=ty-(e.changedTouches[0]||{}).clientY;ty=null;if(Math.abs(dy)>45)go(s.ch+(dy>0?1:-1))},{passive:true});
  s.onKey=e=>{if(S!==s)return;const k=e.key;const onCtl=e.target&&e.target.closest&&e.target.closest('#bmIntro button,#bmIntro input');
    if(k==='Escape'){e.preventDefault();e.stopPropagation();close();return}
    if(k==='Tab'){const f=[...el.querySelectorAll('button,input')].filter(x=>x.offsetParent!==null&&getComputedStyle(x).visibility!=='hidden');if(!f.length)return;const i=f.indexOf(document.activeElement);
      if(e.shiftKey&&(i<=0)){e.preventDefault();f[f.length-1].focus()}else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}e.stopPropagation();return}
    if(onCtl&&(k==='Enter'||k===' '))return;
    if(['ArrowRight','ArrowDown','PageDown',' '].includes(k)){e.preventDefault();e.stopPropagation();go(s.ch+1)}
    else if(['ArrowLeft','ArrowUp','PageUp'].includes(k)){e.preventDefault();e.stopPropagation();go(s.ch-1)}
    else if(k==='Enter'&&CH[s.ch]&&CH[s.ch].final){e.preventDefault();close()}};
  document.addEventListener('keydown',s.onKey,true);
  requestAnimationFrame(()=>{el.classList.add('on');setTimeout(()=>{if(S===s)el.classList.add('open')},380);
    // 1C85: once the film covers the screen, the workspace below is laid out but not painted (it kept the graphics busy)
    setTimeout(()=>{if(S===s&&!s.closing)document.documentElement.classList.add('bm-intro-cover')},900)});
  go(0);setTimeout(()=>{if(S===s)try{el.focus({preventScroll:true})}catch(e){}},60);
  s.raf=requestAnimationFrame(tick);
  // personalise the opening line once the session is known
  Promise.resolve(window.BM_AUTH_READY).then(()=>{if(S===s&&s.ch===0)el.querySelector('.bmi-line').textContent=lineFor(CH[0])},()=>{});
  const start3D=()=>init3D(s);
  // V1B: build the 3D film once the workspace has finished loading (both at once made the opening stutter);
  // the titles show straight away, the 3D fades in behind them
  const whenFree=fn=>{const b=document.body;if(!b||b.classList.contains('bm-boot-ready')){(window.requestIdleCallback||setTimeout)(fn,{timeout:300});return}
    let done=false;const go_=()=>{if(done)return;done=true;mo.disconnect();(window.requestIdleCallback||setTimeout)(fn,{timeout:300})};
    const mo=new MutationObserver(()=>{if(b.classList.contains('bm-boot-ready'))go_()});mo.observe(b,{attributes:true,attributeFilter:['class']});setTimeout(go_,1100)};   // 1C81: at most ~1 s (was 3.5 s) — the film no longer waits for the whole workspace
  if(window.BM3D&&BM3D.world)whenFree(start3D);else if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>whenFree(start3D),{once:true});else el.classList.add('nogl');
  document.addEventListener('bm:v84:ledger-ready',()=>{if(S===s&&CH[s.ch]&&CH[s.ch].final)fillStats(s)});
  return true}
function tick(now){const s=S;if(!s)return;const dt=Math.min(.1,Math.max(0,(now-(s.last||now))/1000));s.last=now;
  const c=CH[s.ch];if(c&&!c.final){s.chT+=dt;if(s.chT>=durOf(c))go(s.ch+1,true)}
  // progress: overall bar + the active chapter's tick
  let tot=0,done=0;CH.forEach((x,i)=>{if(x.final)return;const d=durOf(x);tot+=d;if(i<s.ch)done+=d;else if(i===s.ch)done+=Math.min(d,s.chT)});
  const fin=c&&c.final;const bar=s.el.querySelector('.bmi-bar i');if(bar)bar.style.width=(fin?100:done/tot*100).toFixed(2)+'%';
  const cur=s.el.querySelector('.bmi-index button.on i b');if(cur)cur.style.width=(fin?100:Math.min(100,s.chT/durOf(c)*100)).toFixed(1)+'%';
  s.raf=requestAnimationFrame(tick)}
function go(i,auto){const s=S;if(!s||s.closing)return;i=Math.max(0,Math.min(CH.length-1,i));if(i===s.ch)return;
  s.navAt=performance.now();const prev=s.ch;s.ch=i;s.chT=0;const c=CH[i];
  s.el.querySelectorAll('.bmi-index button').forEach((b,n)=>{b.classList.toggle('on',n===i);b.classList.toggle('done',n<i);const bb=b.querySelector('i b');if(bb&&n!==i)bb.style.width=n<i?'100%':'0%';if(n===i)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current')});
  s.el.classList.toggle('final',!!c.final);
  if(c.final){fillStats(s);setTimeout(()=>{if(S===s&&CH[s.ch].final)try{s.el.querySelector('.bmi-enter').focus({preventScroll:true})}catch(e){}},700);return}
  const stage=s.el.querySelector('.bmi-stage');clearTimeout(s.swapT);
  const paint=()=>{stage.classList.remove('leave','in');stage.querySelector('.n').textContent=i?String(i).padStart(2,'0')+' / '+String(FILM).padStart(2,'0'):'';
    // 1C89: the chapter number drawn in outline above the card
    stage.querySelector('.bmi-num text').textContent=i?String(i).padStart(2,'0'):'';stage.classList.toggle('nonum',!i);
    stage.querySelector('.bmi-eye i').style.display=i?'':'none';stage.querySelector('.t').textContent=c.eye;
    stage.querySelector('.bmi-title').innerHTML=titleHTML(c.title);stage.querySelector('.bmi-line').textContent=lineFor(c);void stage.offsetWidth;stage.classList.add('in')};
  if(prev<0||reduce||CH[prev].final)paint();else{stage.classList.remove('in');stage.classList.add('leave');s.swapT=setTimeout(()=>{if(S===s&&s.ch===i)paint()},400)}}
function desired(s,t){const c=CH[s.ch]||CH[0];
  if((c.id==='start'||c.final)&&s.world&&s.world.overview)return s.world.overview(t);
  if(c.id==='start')return{eye:[-30+Math.sin(t*.07)*26,62,104+Math.cos(t*.07)*8],target:[-8,0,0]};
  if(c.final)return{eye:[46+Math.sin(t*.05)*20,50,98],target:[18,0,0]};
  const r=s.ranges[Math.min(s.ranges.length-1,s.ch-1)];const p=Math.min(1,s.chT/durOf(c));return s.world.camera(r[0]+(r[1]-r[0])*p)}
function init3D(s){if(S!==s||s.eng)return;const B=window.BM3D;if(!B||!B.world||!B.supported()){s.el.classList.add('nogl');return}
  const eng=B.create(s.el.querySelector('.bmi-gl'),{dprMax:2,fov:40,far:B.cine?6000:800,labelLayer:s.el.querySelector('.bmi-labels')});if(!eng){s.el.classList.add('nogl');return}
  s.eng=eng;B.exclusive=eng;
  const build=()=>{s.world=B.cine&&B.cine.diorama?B.cine.diorama(eng,{theme:document.documentElement.dataset.theme==='dark'?'dusk':'day'}):B.cine?B.cine.logistics(eng,{theme:theme()}):B.world.cinematic(eng,{theme:theme()});
    if(!s.world.day)eng.theme.cine=Object.assign({ca:.55,flare:.38},eng.theme.cine,{letter:.068,shots:true});   // V1C·9: framed like a film (2.39 : 1 bars); the bright map is not letterboxed
    s.el.classList.toggle('day',!!s.world.day);s.el.classList.toggle('dusk',!!s.world.dusk);
    const ch=s.world.chapters;s.ranges=ch.map((c,i)=>[c.t,i+1<ch.length?ch[i+1].t:1])};build();
  eng.onFrame((t,dt)=>{if(!s.world)return;
    // 1C89: the scan — the world is its blueprint until the picture is on screen, then built from the factory outward
    // (Start); a chapter chosen before it has finished finishes it quickly; at the end it goes back to the blueprint.
    // The place of each chapter gets a ring of light. Reduced motion: built from the start, no rings.
    if(s.world.scanTo){const c=CH[s.ch]||CH[0],rt=Math.min(.1,Math.max(0,dt||.016));let k=s.scanK==null?(reduce?1:0):s.scanK;
      if(reduce)k=1;else if(c.final)k=Math.max(0,k-rt/2.6);else if(c.id==='start'){if(s.glShownAt&&performance.now()-s.glShownAt>650)k=Math.min(1,k+rt/3.6)}else k=Math.min(1,k+rt/1.1);
      s.scanK=k;s.world.scanTo(k);
      if(s.world.pingAt){if(!reduce&&!c.final&&c.id!=='start'&&k>=1)s.world.pingAt(s.world.hero(),(s.chT-.3)/1.8);else s.world.pingAt(null)}}
    s.world.update(t);const d=desired(s,t);
    // portrait phones: pull the camera back so the landscape still fits the narrow view
    const asp=(eng.h||1)/(eng.w||1),k=asp>1?Math.min(1.5,.7+asp*.35):1;if(k>1)for(let i=0;i<3;i++)d.eye[i]=d.target[i]+(d.eye[i]-d.target[i])*k;
    // a cut to another set (hundreds of metres away) is a cut, not a fly-over
    // V1C·14: the bright map is one place — the camera always glides there, never cuts
    const jump=s.cam?Math.hypot(d.target[0]-s.cam.target[0],d.target[2]-s.cam.target[2]):0;
    // (window.__bmIntroSnap: no glide, for screenshots on slow test machines)
    if(!s.cam||(!s.world.glide&&jump>300)||window.__bmIntroSnap)s.cam={eye:d.eye.slice(),target:d.target.slice()};
    else{// the glide follows real seconds (at most a quarter of a second per frame): a slow PC still arrives in time
      const now=performance.now(),rt=Math.min(.25,Math.max(0,(now-(s.glideT||now))/1000));s.glideT=now;
      // 1C50: once the camera has arrived it follows faster, so a moving truck or ship stays in the middle of the shot
      const rem=Math.hypot(d.target[0]-s.cam.target[0],d.target[1]-s.cam.target[1],d.target[2]-s.cam.target[2]),near=1-Math.min(1,Math.max(0,(rem-60)/110));
      const a=1-Math.exp(-(s.world.glide?Math.max(dt||.016,rt):(dt||.016))*(s.world.glide?1.55+2.75*near:1.9));for(let i=0;i<3;i++){s.cam.eye[i]+=(d.eye[i]-s.cam.eye[i])*a;s.cam.target[i]+=(d.target[i]-s.cam.target[i])*a}}
    eng.cam.eye=s.cam.eye.slice();eng.cam.target=s.cam.target.slice()});
  // 1C85: the picture fades in once it has really been drawn a few times (the first frame compiles the shaders and sends
  // the shapes to the graphics card — shown at once it was a blank, then a jerk); at most 2.5 s later in any case
  let drawn=0;const show=()=>{if(S===s&&!s.el.classList.contains('gl')){s.el.classList.add('gl');s.glShownAt=performance.now();setTimeout(()=>{if(S===s)s.el.classList.add('glon')},1700)}};
  eng.onFrame(()=>{if(++drawn===4)requestAnimationFrame(show)});setTimeout(show,2500);
  eng.start();
  s.mo=new MutationObserver(()=>{if(S!==s||!s.eng)return;const th=theme();if(th===s.th)return;s.th=th;for(const c of [...eng.scene.children])eng.remove(c);build();
    const st=s.el.querySelector('.bmi-stage');if(st&&!CH[s.ch].final)st.querySelector('.bmi-title').innerHTML=titleHTML(CH[s.ch].title)});
  s.th=theme();s.mo.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}
function close(){const s=S;if(!s||s.closing)return;s.closing=true;document.documentElement.classList.remove('bm-intro-cover');s.el.classList.add('out');document.removeEventListener('keydown',s.onKey,true);
  if(s.statWait)clearInterval(s.statWait);clearTimeout(s.swapT);
  setTimeout(()=>{cancelAnimationFrame(s.raf);if(s.mo)s.mo.disconnect();try{if(s.eng)s.eng.dispose()}catch(e){}if(window.BM3D&&BM3D.exclusive===s.eng)BM3D.exclusive=null;
    s.el.remove();document.documentElement.classList.remove('bm-intro-open');if(S===s)S=null;
    try{if(s.prevFocus&&s.prevFocus.focus&&document.contains(s.prevFocus)&&s.prevFocus!==document.body)s.prevFocus.focus({preventScroll:true})}catch(e){}
    document.dispatchEvent(new CustomEvent('bm:intro-closed'))},650)}

window.BMIntro={play:o=>play(o||{manual:true}),close,isOpen:()=>!!S,isOff,setOff,chapters:CH.map(c=>c.id),
  _state:()=>S&&{ch:S.ch,id:CH[S.ch]&&CH[S.ch].id,gl:!!S.eng,stats:S.statsDone}};
/* once per sign-in: consume the flag before the older boot splash (bm_v136_motion.js) sees it */
let just=false;try{just=sessionStorage.getItem('bmJustSignedIn')==='1'}catch(e){}
if(just&&!reduce&&!isOff()){try{sessionStorage.removeItem('bmJustSignedIn')}catch(e){}play({auto:true})}
})();
