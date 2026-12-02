/* BoilerMech V1C — cinematic 3D background (the logistics film of bm3d_cine.js: factory → highway → port → sea → site) for sign-in, registration and password pages.
   Presentation only: it never touches the forms, credentials or any request. If WebGL is not
   available (or the user prefers reduced motion) the page keeps its original 2D artwork. */
(()=>{'use strict';
const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function start(){const BM3D=window.BM3D;if(!BM3D||!BM3D.world||!BM3D.supported())return;
  const host=document.createElement('div');host.className='bml3d';host.setAttribute('aria-hidden','true');
  host.innerHTML='<canvas></canvas><div class="bml3d-shade"></div><div class="bml3d-grain"></div>';
  document.body.prepend(host);document.documentElement.classList.add('bml3d-on');
  const canvas=host.querySelector('canvas');const theme=()=>document.documentElement.dataset.theme==='light'?'light':'dark';
  let eng=BM3D.create(canvas,{dprMax:1.25,fov:42,far:BM3D.cine?4200:700});if(!eng){host.remove();document.documentElement.classList.remove('bml3d-on');return}
  const make=t=>BM3D.cine?BM3D.cine.logistics(eng,{theme:t}):BM3D.world.cinematic(eng,{theme:t});
  let world=make(theme());let curTheme=theme();
  // chapter caption (left column, under the headline)
  const story=document.querySelector('.auth .story');let cap=null;
  if(story){cap=document.createElement('div');cap.className='bml3d-cap';cap.setAttribute('aria-hidden','true');cap.innerHTML='<div class="k"></div><div class="b"><b></b><span></span></div><div class="rail"></div>';story.append(cap);
    cap.querySelector('.rail').innerHTML=world.chapters.map(()=>'<i></i>').join('')}
  const LOOP=reduce?1e9:(world.loop||46);let lastCh=-1;
  const pin=/[#&]film=([\d.]+)/.exec(location.hash||'');// #film=0.5 freezes the film at that point (screenshots)
  eng.onFrame((t)=>{if(!world)return;world.update(pin?(+pin[1])*LOOP:t);let k=pin?Math.min(.999,+pin[1]):reduce?.36:(t%LOOP)/LOOP;const e=world.cuts?k:BM3D.ease.smooth(k);const c=world.camera(e);
    // gentle hand-held drift
    const d=reduce?0:Math.sin(t*.35)*.6;const asp=(eng.h||1)/(eng.w||1),pk=asp>1?Math.min(1.5,.7+asp*.35):1;
    eng.cam.eye=[0,1,2].map(i=>c.target[i]+(c.eye[i]-c.target[i])*pk+(i===1?d*.4:i===2?d:0));eng.cam.target=c.target;
    let fade=reduce?0:Math.max(0,1-Math.min(k,1-k)*24);if(!reduce&&!pin&&world.cuts)for(const c of world.cuts)fade=Math.max(fade,1-Math.abs(k-c)*LOOP/.55);host.style.setProperty('--fade',fade.toFixed(3));
    if(cap){let i=0;for(let j=0;j<world.chapters.length;j++)if(e>=world.chapters[j].t)i=j;if(i!==lastCh){lastCh=i;const ch=world.chapters[i];cap.querySelector('.k').textContent=ch.k;cap.querySelector('b').textContent=ch.title;cap.querySelector('span').textContent=ch.sub;cap.classList.remove('in');void cap.offsetWidth;cap.classList.add('in');[...cap.querySelectorAll('.rail i')].forEach((x,n)=>x.classList.toggle('on',n<=i))}}});
  eng.start();window.BM_LOGIN_ENGINE=eng;
  // signing in: free the GPU / main thread for the request and the next page
  document.addEventListener('submit',()=>{try{eng.stop()}catch(e){}},true);
  new MutationObserver(()=>{const t=theme();if(t===curTheme)return;curTheme=t;for(const c of [...eng.scene.children])eng.remove(c);world=make(t)}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  // pause when the tab is hidden (the engine also does this) and on very small screens keep it light
  if(Math.min(innerWidth,innerHeight)<520)eng.dprMax=1;}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
