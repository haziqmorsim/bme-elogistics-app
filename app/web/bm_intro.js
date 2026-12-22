/* BoilerMech — the opening film after sign-in. 1C90: made new around BM3D.cine.opening (bm3d_opening.js) — one
   continuous shot from the BoilerMech yard to the sea, then its digital twin. The film is a timeline: it plays on its
   own, and the wheel, a swipe, the arrow keys or the chapter rail move through it (backwards too); the words of each
   chapter sit on the scene itself. It ends on an "at a glance" card. Plays once per sign-in (login.html sets the
   sessionStorage flag), can be switched off by each user (localStorage) and replayed from Journey ▸ Film.
   Presentation only: it never changes data, filters, permissions or requests. */
(()=>{'use strict';
const OFF_KEY='bm_intro_off_v1';
const reduce=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const isOff=()=>{try{return localStorage.getItem(OFF_KEY)==='1'}catch(e){return false}};
const setOff=v=>{try{v?localStorage.setItem(OFF_KEY,'1'):localStorage.removeItem(OFF_KEY)}catch(e){}};
const clamp=(v,a,b)=>v<a?a:v>b?b:v;
const isDark=()=>document.documentElement.dataset.theme==='dark';

/* The chapters: their words here, their times from the film (BM3D.cine.openingChapters). `key` is the moment shown
   when motion is reduced. The tones say what is behind the words in [light theme, dark theme] — ink (dark words on a
   light picture) or paper (light words on a dark one): `tone` for the chapter's words, `top` for the brand line,
   `rail` for the chapters along the bottom. 'auto' (near the port, light theme): both follow the quay line — water
   above it (light words), concrete below it (dark words).
   `show` is when the words are on screen: only while the picture behind them is the one they were set for. */
const CH=[
 {id:'load',label:'Load',kick:'BoilerMech Logistics',title:'From the factory floor to the site.',line:'Every shipment, every fee and every supplier, followed in one place.',key:5.6,show:[.25,7.3],pos:'top',tone:['ink','paper'],top:['ink','paper'],rail:['ink','paper']},
 {id:'road',label:'Road',kick:'Lorry quotes',title:'On the road',line:'Rates from every transporter, so each trip runs at the price you agreed.',key:10.8,show:[8.7,12.5],pos:'band',tone:['paper','paper'],top:['ink','paper'],rail:['paper','paper']},
 {id:'route',label:'Route',kick:'Trips and routes',title:'Every leg, priced',line:'Distances and charges checked against the quotation, leg by leg.',key:17,show:[14.7,19.4],pos:'side',tone:['ink','paper'],top:['auto','paper'],rail:['auto','paper']},
 {id:'sea',label:'Sea',kick:'Freight and port charges',title:'Checked line by line',line:'Each invoice is read and matched to its quotation before it is paid.',key:25.8,show:[22.7,27.2],pos:'side',tone:['paper','paper'],top:['auto','paper'],rail:['auto','paper']},
 {id:'twin',label:'Twin',kick:'One system',title:'The whole journey, in one place',line:'Quotes, trips, packing lists and invoices, connected.',key:30.2,show:[29.7,33.7],pos:'side',tone:['ink','paper'],top:['ink','paper'],rail:['ink','paper']},
 {id:'site',label:'Site',kick:'Deliveries',title:'Arrived on site',line:'The lorry, its times and its photos, kept with every delivery.',key:41.4,show:[37.8,42.1],pos:'top',tone:['ink','paper'],top:['ink','paper'],rail:['ink','paper']},
 {id:'handover',label:'Handover',kick:'Work orders and invoices',title:'In place, signed, settled',line:'The work order signed, the invoice checked, the job closed.',key:46.2,show:[42.8,46.7],pos:'top',tone:['ink','paper'],top:['ink','paper'],rail:['ink','paper']},
 {id:'glance',label:'At a glance',final:true}];
const FILM=CH.filter(c=>!c.final);
const TIMES=[[0,8],[8,13.4],[13.4,20.6],[20.6,27.4],[27.4,34.4],[34.4,42.4],[42.4,49]];
const span=i=>{const B=window.BM3D,c=B&&B.cine&&B.cine.openingChapters;return c&&c[i]?[c[i].t0,c[i].t1]:TIMES[i]};
const endT=()=>{const B=window.BM3D;return(B&&B.cine&&B.cine.openingEnd)||TIMES[TIMES.length-1][1]};

let S=null;
function userFirst(){const u=window.BM_CURRENT_USER;if(!u)return'';const n=String(u.displayName||u.name||u.username||'').trim();if(!n)return'';
  const f=n.includes('@')?n.split('@')[0].split(/[._-]/)[0]:n.split(/\s+/)[0];return f?f.charAt(0).toUpperCase()+f.slice(1):''}
function kickFor(c){if(c.id==='load'){const f=userFirst();return f?`Welcome back, ${f}`:c.kick}return c.kick}
function titleHTML(t){return t.split(' ').map((w,i)=>`<span class="w"><span style="--i:${i}">${esc(w)}</span></span>`).join(' ')}

/* the closing card: what the workspace does — no counts, no amounts */
const FEATS=[{t:'Invoice checks',d:'AI reads each invoice and checks every line against its quotation.',ic:'<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="m9.5 14 2 2 3.5-4"/>'},
  {t:'Quote records',d:'Rates from every supplier, ready to compare and to reuse in a job.',ic:'<path d="M4 6h16M4 12h10M4 18h7"/><circle cx="18" cy="16" r="3"/>'},
  {t:'Packing lists',d:'Every package in 3D, planned onto the fewest lorries.',ic:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>'},
  {t:'Journey and insights',d:'Costs stage by stage, from the factory to the site.',ic:'<path d="M4 18c3-7 6 2 9-5s5-6 7-6"/><circle cx="4" cy="18" r="1.6"/><circle cx="20" cy="7" r="1.6"/>'}];
function fillStats(s){s.statsDone=true}

/* ───── film ───── */
function play(opt){if(S)return;opt=opt||{};
  const el=document.createElement('div');el.id='bmIntro';el.className='op';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label','BoilerMech journey film');el.tabIndex=-1;
  const touch=!!(window.matchMedia&&matchMedia('(pointer: coarse)').matches);
  el.innerHTML=`<div class="bmi-back" aria-hidden="true"></div><canvas class="bmi-gl" aria-hidden="true"></canvas><div class="bmi-labels" aria-hidden="true"></div><div class="bmi-scrim" aria-hidden="true"></div>
   <header class="bmi-top"><div class="bmi-brand"><div class="tile"><img src="/boilermech_energy_logo.png" alt=""></div><div><b>BoilerMech</b><span>Logistics</span></div></div>
     <button type="button" class="bmi-skip" data-act="skip">Skip intro <kbd>Esc</kbd></button></header>
   <div class="bmi-copy" aria-live="polite"><p class="bmi-kick"></p><h1 class="bmi-title"></h1><p class="bmi-line"></p></div>
   <nav class="bmi-rail" aria-label="Chapters">${CH.map((c,i)=>`<button type="button" data-go="${i}" aria-label="${esc(c.label)}"><span class="l">${esc(c.label)}</span><i><b></b></i></button>`).join('')}</nav>
   <div class="bmi-hint" aria-hidden="true"><span class="${touch?'swipe':'mouse'}"></span>${touch?'Swipe up or down to move through the film':'Scroll to move through the film'}</div>
   <section class="bmi-final" aria-label="At a glance">
     <p class="k">At a glance</p>
     <h2>Your logistics, in one view.</h2>
     <p class="lead">Quotes, trips, packing lists and invoices, from the factory to the site, in one workspace.</p>
     <div class="bmi-feats">${FEATS.map(f=>`<div class="bmi-feat"><span class="ic" aria-hidden="true"><svg viewBox="0 0 24 24">${f.ic}</svg></span><b>${esc(f.t)}</b><span class="lbl">${esc(f.d)}</span></div>`).join('')}</div>
     <div class="bmi-actions"><div class="left"><button type="button" class="bmi-enter" data-act="enter">Enter workspace</button><button type="button" class="bmi-again" data-act="again">Watch again</button></div>
       <label class="bmi-auto"><input type="checkbox" class="bmi-auto-in"><span class="sw" aria-hidden="true"></span>Play this film after every sign-in</label></div>
   </section>`;
  el.classList.toggle('dusk',isDark());
  document.body.append(el);document.documentElement.classList.add('bm-intro-open');
  const s=S={el,opt,T:0,Tt:0,ch:-1,last:0,closing:false,eng:null,world:null,raf:0,statsDone:false,prevFocus:document.activeElement,inputAt:0,swapT:0,final:false,hint:true};
  if(reduce){s.T=s.Tt=CH[0].key}
  el.querySelector('.bmi-auto-in').checked=!isOff();
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!el.contains(b))return;
    if(b.dataset.go!=null)go(+b.dataset.go);else if(b.dataset.act==='skip'||b.dataset.act==='enter')close();else if(b.dataset.act==='again'){s.statsDone=false;go(0,true)}});
  el.querySelector('.bmi-auto-in').addEventListener('change',e=>setOff(!e.target.checked));
  const fin=el.querySelector('.bmi-final');
  const scrub=dt=>{const E=endT();if(reduce){if(Math.abs(dt)>.2)step(dt>0?1:-1);return}s.Tt=clamp(s.Tt+dt,0,E);s.inputAt=performance.now();hideHint()};
  let wAcc=0;el.addEventListener('wheel',e=>{if(s.final&&fin.contains(e.target)&&fin.scrollHeight>fin.clientHeight+2)return;e.preventDefault();
    const k=e.deltaMode===1?16:e.deltaMode===2?400:1;const dy=e.deltaY*k;
    if(reduce){wAcc+=dy;const now=performance.now();if(Math.abs(wAcc)>60&&now-(s.navAt||0)>700){step(wAcc>0?1:-1);s.navAt=now;wAcc=0}return}
    scrub(clamp(dy,-240,240)*.011)},{passive:false});
  let ty=null,tAcc=0;el.addEventListener('touchstart',e=>{if(e.target.closest('.bmi-final,.bmi-top,.bmi-rail'))return;ty=e.touches[0].clientY;tAcc=0},{passive:true});
  el.addEventListener('touchmove',e=>{if(ty==null)return;const y=e.touches[0].clientY,dy=ty-y;ty=y;if(reduce){tAcc+=dy;if(Math.abs(tAcc)>50){step(tAcc>0?1:-1);tAcc=0;ty=null}return}scrub(dy*.032)},{passive:true});
  el.addEventListener('touchend',()=>{ty=null},{passive:true});
  s.onKey=e=>{if(S!==s)return;const k=e.key;const onCtl=e.target&&e.target.closest&&e.target.closest('#bmIntro button,#bmIntro input');
    if(k==='Escape'){e.preventDefault();e.stopPropagation();close();return}
    if(k==='Tab'){const f=[...el.querySelectorAll('button,input')].filter(x=>x.offsetParent!==null&&getComputedStyle(x).visibility!=='hidden');if(!f.length)return;const i=f.indexOf(document.activeElement);
      if(e.shiftKey&&(i<=0)){e.preventDefault();f[f.length-1].focus()}else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}e.stopPropagation();return}
    if(onCtl&&(k==='Enter'||k===' '))return;
    if(['ArrowRight','ArrowDown','PageDown',' '].includes(k)){e.preventDefault();e.stopPropagation();step(1)}
    else if(['ArrowLeft','ArrowUp','PageUp'].includes(k)){e.preventDefault();e.stopPropagation();step(-1)}
    else if(k==='Enter'&&s.final){e.preventDefault();close()}};
  document.addEventListener('keydown',s.onKey,true);
  requestAnimationFrame(()=>{el.classList.add('on');setTimeout(()=>{if(S===s)el.classList.add('open')},380);
    // once the film covers the screen, the workspace below is laid out but not painted (it kept the graphics busy)
    setTimeout(()=>{if(S===s&&!s.closing)document.documentElement.classList.add('bm-intro-cover')},900)});
  setTimeout(()=>{if(S===s)try{el.focus({preventScroll:true})}catch(e){}},60);
  s.raf=requestAnimationFrame(tick);
  // personalise the first chapter once the session is known
  Promise.resolve(window.BM_AUTH_READY).then(()=>{if(S===s&&s.ch===0)el.querySelector('.bmi-kick').textContent=kickFor(CH[0])},()=>{});
  const start3D=()=>init3D(s);
  // build the 3D film once the workspace has finished loading (both at once made the opening stutter); the words show
  // straight away, the picture fades in behind them — at most about a second later
  const whenFree=fn=>{const b=document.body;if(!b||b.classList.contains('bm-boot-ready')){(window.requestIdleCallback||setTimeout)(fn,{timeout:300});return}
    let done=false;const go_=()=>{if(done)return;done=true;mo.disconnect();(window.requestIdleCallback||setTimeout)(fn,{timeout:300})};
    const mo=new MutationObserver(()=>{if(b.classList.contains('bm-boot-ready'))go_()});mo.observe(b,{attributes:true,attributeFilter:['class']});setTimeout(go_,1100)};
  if(window.BM3D&&BM3D.create)whenFree(start3D);else if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>whenFree(start3D),{once:true});else el.classList.add('nogl');
  document.addEventListener('bm:v84:ledger-ready',()=>{if(S===s&&s.final)fillStats(s)});
  // the other theme, from the first moment (the app may set it just after the film opens): the words' tones at once,
  // and the same film built again in its colours, at the same moment
  s.th=isDark();s.mo=new MutationObserver(()=>{if(S!==s)return;const th=isDark();if(th===s.th)return;s.th=th;el.classList.toggle('dusk',th);
    const c=CH[s.ch];if(c&&!c.final)setTones(s,c);if(s.eng&&s.rebuild)s.rebuild()});
  s.mo.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  return true}
function hideHint(){const s=S;if(!s||!s.hint)return;s.hint=false;s.el.classList.add('nohint')}
function chapterAt(T){const E=endT();if(T>=E-.02)return CH.length-1;let i=0;for(let k=0;k<FILM.length;k++)if(T>=span(k)[0]-.001)i=k;return i}
function tick(now){const s=S;if(!s)return;const dt=Math.min(.2,Math.max(0,(now-(s.last||now))/1000));s.last=now;const E=endT();   // a slow PC still plays in about real time
  if(!reduce){const held=now-s.inputAt<1700;   // the person is moving through the film themselves: wait for them
    if(!held&&s.Tt<E)s.Tt=Math.min(E,s.Tt+dt);
    const d=s.Tt-s.T;if(Math.abs(d)<.004)s.T=s.Tt;else s.T+=d*(1-Math.exp(-dt*(held||Math.abs(d)>.25?5.2:40)))}
  if(s.T>=E*.18)hideHint();
  const ci=chapterAt(s.T);if(ci!==s.ch)setChapter(ci);
  if(s.autoTone)autoTones(s);
  copyShow(s);
  // the rail: each chapter fills while it plays
  const bs=s.el.querySelectorAll('.bmi-rail button');bs.forEach((b,i)=>{const f=CH[i].final?(s.final?1:0):clamp((s.T-span(i)[0])/(span(i)[1]-span(i)[0]),0,1);const bb=b.firstElementChild.nextElementSibling.firstElementChild;const w=(f*100).toFixed(1)+'%';if(bb.style.width!==w)bb.style.width=w});
  s.raf=requestAnimationFrame(tick)}
/* go to a chapter (its start; with reduced motion, its key moment); the film plays on from there */
function go(i,again){const s=S;if(!s||s.closing)return;i=clamp(i,0,CH.length-1);const c=CH[i],E=endT();
  if(c.final){s.Tt=E;if(reduce)s.T=E}else{s.Tt=reduce?c.key:span(i)[0]+.01;if(reduce)s.T=s.Tt}
  if(again){s.T=Math.min(s.T,E);s.Tt=reduce?CH[0].key:0;if(reduce)s.T=s.Tt}
  s.inputAt=0;hideHint()}
function step(d){const s=S;if(!s)return;const i=chapterAt(s.Tt);if(d>0)go(i+1);else{const c=CH[i];if(!c.final&&!reduce&&s.Tt-span(i)[0]>1.2)go(i);else go(i-1)}}
function setTones(s,c){const d=isDark()?1:0;s.el.dataset.tone=c.tone[d];s.autoTone=c.top[d]==='auto'||c.rail[d]==='auto';if(c.top[d]!=='auto')s.el.dataset.top=c.top[d];if(c.rail[d]!=='auto')s.el.dataset.rail=c.rail[d];if(s.autoTone)autoTones(s)}
/* near the port the screen is water above the quay line and concrete below it: the brand line at the top and the rail at
   the bottom take light or dark words from which side of that line they are on */
function autoTones(s){const W=s.world,e=s.eng;let qy=-1e9;if(W&&W.anchors&&W.anchors.port&&e&&e.h){const q=e.project(W.anchors.port());if(isFinite(q.y))qy=q.y}
  const h=e&&e.h?e.h:window.innerHeight,top=qy>64?'paper':'ink',rail=qy>h-36?'paper':'ink';if(s.el.dataset.top!==top)s.el.dataset.top=top;if(s.el.dataset.rail!==rail)s.el.dataset.rail=rail}
function setChapter(i){const s=S;if(!s||s.closing)return;s.ch=i;const c=CH[i];
  s.el.querySelectorAll('.bmi-rail button').forEach((b,n)=>{b.classList.toggle('on',n===i);b.classList.toggle('done',n<i);if(n===i)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current')});
  s.final=!!c.final;s.el.classList.toggle('final',s.final);
  if(s.final){fillStats(s);setTimeout(()=>{if(S===s&&s.final)try{s.el.querySelector('.bmi-enter').focus({preventScroll:true})}catch(e){}},650);return}
  const copy=s.el.querySelector('.bmi-copy');clearTimeout(s.swapT);
  setTones(s,c);s.el.dataset.ch=c.id;
  copy.className='bmi-copy pos-'+c.pos;s.copyVis=false;
  copy.querySelector('.bmi-kick').textContent=kickFor(c);copy.querySelector('.bmi-title').innerHTML=titleHTML(c.title);copy.querySelector('.bmi-line').textContent=c.line;
  copyShow(s)}
/* the words come in when the picture behind them is ready, and leave before it changes (a fade; the words are set
   back below their line only once they are invisible, so they rise again the next time) */
function copyShow(s){const c=CH[s.ch];if(!c||c.final)return;const vis=reduce||(s.T>=c.show[0]&&s.T<=c.show[1]);if(vis===s.copyVis)return;s.copyVis=vis;
  const copy=s.el.querySelector('.bmi-copy');clearTimeout(s.swapT);
  if(vis){copy.classList.remove('gone');void copy.offsetWidth;copy.classList.add('in')}
  else{copy.classList.add('gone');s.swapT=setTimeout(()=>{if(S===s&&!s.copyVis)copy.classList.remove('in')},420)}}
/* the words that point at things in the picture */
function labels(s){const W=s.world,eng=s.eng;eng.clearLabels();if(!W||!W.anchors)return;const A=W.anchors;
  const live=(a,b)=>()=>S===s&&!s.final&&s.T>=a&&s.T<=b;
  const pin=(text,pos,a,b)=>{const d=document.createElement('div');d.className='bm3d-op-pin';d.innerHTML=`<div><span>${esc(text)}</span><i></i><b></b></div>`;eng.label(d,pos,{when:live(a,b),inside:true,ax:.5,ay:1})};
  pin('Prime mover',A.cab,8.6,12.3);pin('Low-loader with the boiler',A.trailer,9.1,12.3);pin('Port gate',A.gate,16.4,19.4);
  pin('Mobile crane',A.crane,39.4,42.2);pin('First steam',A.stack,45.2,46.6);
  const call=(t,d,pos,dir,a,b)=>{const el=document.createElement('div');el.className='bm3d-call '+dir;el.innerHTML=`<div><span class="d"></span><span class="l"></span><p><b>${esc(t)}</b><span>${esc(d)}</span></p></div>`;eng.label(el,pos,{when:live(a,b)})};
  call('Quote records','Rates from every supplier',()=>A.ship(80,9,10),'ur',24.3,27.3);
  call('Invoice checks','AI matches every line',()=>A.ship(80,9,-10),'ul',24.6,27.3);
  call('Packing lists','Every package, planned',()=>A.ship(14,4,10.5),'dr',24.9,27.3);
  call('Work orders','From job to sign-off',()=>A.ship(14,4,-10.5),'dl',25.2,27.3)}
function init3D(s){if(S!==s||s.eng)return;const B=window.BM3D;
  if(!B||!B.create||!B.supported()||!(B.cine&&(B.cine.opening||B.cine.logistics)||B.world)){s.el.classList.add('nogl');return}
  const eng=B.create(s.el.querySelector('.bmi-gl'),{dprMax:2,fov:16,far:4000,labelLayer:s.el.querySelector('.bmi-labels')});if(!eng){s.el.classList.add('nogl');return}
  s.eng=eng;B.exclusive=eng;
  const build=()=>{const th=isDark()?'dark':'light';
    if(B.cine&&B.cine.opening){s.world=B.cine.opening(eng,{theme:th});s.kind='opening'}
    else{s.world=B.cine?B.cine.logistics(eng,{theme:th}):B.world.cinematic(eng,{theme:th});s.kind='older';   // only if the new film is missing
      if(!s.world.day)eng.theme.cine=Object.assign({ca:.55,flare:.38},eng.theme.cine,{letter:.068,shots:true})}
    s.el.classList.toggle('dusk',th==='dark');labels(s);const c=CH[s.ch];if(c&&!c.final)setTones(s,c);
    if(document.fonts&&document.fonts.ready)document.fonts.ready.then(()=>{if(S===s&&s.world&&s.world.redraw)s.world.redraw()},()=>{})};
  build();
  eng.onFrame(()=>{if(!s.world)return;const a=(eng.w||1)/(eng.h||1);
    if(s.kind==='opening'){s.world.update(s.T,performance.now()/1000,a);return}
    s.world.update(performance.now()/1000);const c=s.world.camera?s.world.camera(Math.min(1,s.T/endT())):null;if(c){eng.cam.eye=c.eye;eng.cam.target=c.target}});
  // the picture fades in once it has really been drawn a few times (the first frame compiles the shaders and sends the
  // shapes to the graphics card — shown at once it was a blank, then a jerk); at most 2.5 s later in any case
  let drawn=0;const show=()=>{if(S===s&&!s.el.classList.contains('gl')){s.el.classList.add('gl');setTimeout(()=>{if(S===s)s.el.classList.add('glon')},1700)}};
  eng.onFrame(()=>{if(++drawn===4)requestAnimationFrame(show)});setTimeout(show,2500);
  eng.start();
  s.rebuild=()=>{if(s.world&&s.world.dispose)s.world.dispose();else for(const c of [...eng.scene.children])eng.remove(c);build()}}
function close(){const s=S;if(!s||s.closing)return;s.closing=true;document.documentElement.classList.remove('bm-intro-cover');s.el.classList.add('out');document.removeEventListener('keydown',s.onKey,true);
  clearTimeout(s.swapT);
  setTimeout(()=>{cancelAnimationFrame(s.raf);if(s.mo)s.mo.disconnect();try{if(s.eng)s.eng.dispose()}catch(e){}if(window.BM3D&&BM3D.exclusive===s.eng)BM3D.exclusive=null;
    s.el.remove();document.documentElement.classList.remove('bm-intro-open');if(S===s)S=null;
    try{if(s.prevFocus&&s.prevFocus.focus&&document.contains(s.prevFocus)&&s.prevFocus!==document.body)s.prevFocus.focus({preventScroll:true})}catch(e){}
    document.dispatchEvent(new CustomEvent('bm:intro-closed'))},650)}

window.BMIntro={play:o=>play(o||{manual:true}),close,isOpen:()=>!!S,isOff,setOff,chapters:CH.map(c=>c.id),
  _state:()=>S&&{ch:S.ch,id:CH[S.ch]&&CH[S.ch].id,gl:!!S.eng,stats:S.statsDone,T:S.T,final:S.final},
  _seek:T=>{if(S){S.T=S.Tt=Math.max(0,+T||0);S.inputAt=performance.now()+6e4}}};   // for screenshots: hold the film at T
/* once per sign-in: consume the flag before the older boot splash (bm_v136_motion.js) sees it */
let just=false;try{just=sessionStorage.getItem('bmJustSignedIn')==='1'}catch(e){}
if(just&&!reduce&&!isOff()){try{sessionStorage.removeItem('bmJustSignedIn')}catch(e){}play({auto:true})}
})();
