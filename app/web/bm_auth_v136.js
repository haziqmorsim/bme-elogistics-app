/* BoilerMech V136A — shared behaviour for sign in / register / password recovery.
   Presentation only: no credentials are stored, logged or sent anywhere except the page's own API calls. */
(()=>{
'use strict';
const KEY='boilermech_appearance_v1',root=document.documentElement;
let mode='dark';
try{const saved=localStorage.getItem(KEY);if(saved==='light'||saved==='dark')mode=saved;}catch(e){}
root.dataset.theme=mode;root.style.colorScheme=mode;

const ICON={
  mail:'<path d="M4 6h16v12H4z"/><path d="m4 7 8 6 8-6"/>',
  lock:'<rect x="5" y="10.5" width="14" height="9.5" rx="2.2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
  user:'<circle cx="12" cy="8.5" r="3.6"/><path d="M5 19.5c1.4-3.3 4-5 7-5s5.6 1.7 7 5"/>',
  key:'<circle cx="8" cy="12" r="3.5"/><path d="M11.5 12H20m-3 0v3m-3-3v2"/>',
  hash:'<path d="M9 4 7 20M17 4l-2 16M4.5 9h15M4 15h15"/>',
  eye:'<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff:'<path d="M3 3l18 18"/><path d="M10.6 6.1A9.8 9.8 0 0 1 12 6c6 0 9.5 6 9.5 6a17 17 0 0 1-3.2 3.9M6.2 7.6A16.5 16.5 0 0 0 2.5 12S6 18.5 12 18.5a9.4 9.4 0 0 0 4-.9"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon:'<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'
};
const svg=(name)=>`<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[name]||''}</svg>`;
window.BMAuth={svg};

function decorateInputs(){
  document.querySelectorAll('.input[data-icon]').forEach(box=>{
    if(!box.querySelector(':scope>svg'))box.insertAdjacentHTML('afterbegin',svg(box.dataset.icon));
    const input=box.querySelector('input');
    if(input&&input.type==='password'&&!box.querySelector('.eye')){
      input.classList.add('has-eye');
      const b=document.createElement('button');b.type='button';b.className='eye';b.setAttribute('aria-label','Show password');b.innerHTML=svg('eye');
      b.addEventListener('click',()=>{const show=input.type==='password';input.type=show?'text':'password';b.innerHTML=svg(show?'eyeOff':'eye');b.setAttribute('aria-label',show?'Hide password':'Show password');input.focus();});
      box.append(b);
    }
    if(input&&input.type==='password'){
      const caps=box.parentElement.querySelector('.caps');
      if(caps)['keydown','keyup'].forEach(ev=>input.addEventListener(ev,e=>{if(e.getModifierState)caps.classList.toggle('on',e.getModifierState('CapsLock'));}));
    }
  });
}

function strength(pw){
  if(!pw)return 0;
  let s=0;if(pw.length>=12)s++;if(pw.length>=16)s++;
  if(/[a-z]/.test(pw)&&/[A-Z]/.test(pw))s++;if(/\d/.test(pw)&&/[^A-Za-z0-9]/.test(pw))s++;
  if(pw.length<12)s=Math.min(s,1);
  return Math.max(1,Math.min(4,s));
}
function wireMeters(){
  document.querySelectorAll('.meter[data-for]').forEach(m=>{
    const input=document.getElementById(m.dataset.for),label=m.nextElementSibling;
    if(!input)return;
    const words=['','Too short — use at least 12 characters','Fair','Good','Strong'];
    input.addEventListener('input',()=>{const s=input.value?strength(input.value):0;m.dataset.s=String(s);if(label&&label.classList.contains('meter-label'))label.textContent=input.value?words[s]:'At least 12 characters';});
  });
}

function themeButton(){
  const b=document.createElement('button');b.type='button';b.className='theme-flip';
  const paint=()=>{const dark=root.dataset.theme==='dark';b.innerHTML=svg(dark?'sun':'moon');b.setAttribute('aria-label',dark?'Switch to light mode':'Switch to dark mode');b.title=b.getAttribute('aria-label');};
  b.addEventListener('click',()=>{const next=root.dataset.theme==='dark'?'light':'dark';root.dataset.theme=next;root.style.colorScheme=next;try{localStorage.setItem(KEY,next);}catch(e){}paint();});
  paint();document.body.append(b);
}

/* Factory → Port → Sea → Port → Site, with a light that travels the route. */
function scene(){
  const host=document.querySelector('.scene[data-route]');if(!host)return;
  const nodes=[[40,150,'FACTORY','M-7 5V-3l5 3v-3l5 3V-6h4v11z'],[170,92,'PORT A','M-7 5h14M-5 5V-4h10V5M-2-4v-4h4v4'],[330,128,'SEA','M-8 2l2 4h12l2-4zM-4 2v-6h8v6'],[490,70,'PORT B','M-7 5h14M-5 5V-4h10V5M-2-4v-4h4v4'],[610,132,'SITE','M-7 6V-1l7-6 7 6v7zM-2 6v-5h4v5']];
  const d='M40 150 C 95 150, 115 92, 170 92 S 265 128, 330 128 S 430 70, 490 70 S 575 132, 610 132';
  host.insertAdjacentHTML('afterbegin',`<svg viewBox="0 0 650 190" role="img" aria-label="Shipment journey from factory to site">
   <defs><linearGradient id="bmRouteG" x1="0" x2="1"><stop offset="0" stop-color="#2dd4bf"/><stop offset=".5" stop-color="#38bdf8"/><stop offset="1" stop-color="#a78bfa"/></linearGradient></defs>
   <path class="route-glow" d="${d}"/><path class="route" id="bmRoutePath" d="${d}"/>
   ${nodes.map(([x,y,t,ic])=>`<g class="node" transform="translate(${x} ${y})"><circle class="ring" r="15"/><circle class="core" r="15"/><path class="ic" d="${ic}"/><text y="34" text-anchor="middle">${t}</text></g>`).join('')}
   <circle class="runner" r="4.5" cx="40" cy="150"/></svg>`);
  const path=host.querySelector('#bmRoutePath'),dot=host.querySelector('.runner');
  if(!path||!dot||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const len=path.getTotalLength();let t0=null;
  const step=ts=>{if(t0===null)t0=ts;const k=((ts-t0)/6500)%1;const e=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;const p=path.getPointAtLength(e*len);dot.setAttribute('cx',p.x.toFixed(1));dot.setAttribute('cy',p.y.toFixed(1));requestAnimationFrame(step);};
  requestAnimationFrame(step);
}

window.BMAuth.busy=(btn,on,label)=>{if(!btn)return;btn.disabled=!!on;btn.classList.toggle('busy',!!on);const t=btn.querySelector('.t');if(t&&label)t.textContent=label;};
window.BMAuth.shake=(el)=>{if(!el)return;el.classList.remove('rise','d1','d2','d3','d4','d5','shake');void el.offsetWidth;el.classList.add('shake');};

function start(){
  decorateInputs();wireMeters();themeButton();scene();
  if(!sessionStorage.getItem('bmAuthFlash')){const f=document.createElement('div');f.className='flash';document.body.append(f);setTimeout(()=>f.remove(),1200);try{sessionStorage.setItem('bmAuthFlash','1')}catch(e){}}
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
