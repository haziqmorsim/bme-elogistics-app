/* 1C60 · Phone bar. Four big tabs a thumb can reach — Journey · Procurement · Shipping · More — instead of nine small
   ones that had to be scrolled sideways. Procurement, Shipping and More open a sheet from the bottom with their pages
   (with the same badges as the menu); More also holds My Profile, User Management and Log out.
   The pages themselves are still the menu's own tabs: a row here only clicks that tab, so every page opens exactly as
   it does from the menu, and a page the account may not open is not listed. Computer screens are not touched. */
(function(){
'use strict';
const MQ=window.matchMedia('(max-width:760px)');
const SVG=p=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
const GROUPS=[
 {id:'journey',label:'Journey',views:['journey'],direct:true},
 {id:'quote',label:'Procurement',hint:'Jobs, invoice checks and the suppliers’ rates',views:['quotation','verification','lorry'],
  icon:SVG('<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.6"/>')},
 {id:'wo',label:'Shipping',hint:'Work orders, packing lists and deliveries',views:['workorder','packing','delivery'],
  icon:SVG('<path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5 12 12l9-4.5M12 12v9M7.5 5.2l9 4.6"/>')},
 {id:'more',label:'More',hint:'Analysis, data, tools and your account',views:['insights','table','invoice','land','manage','master'],
  sections:[['Data & analysis',['insights','table','invoice','land']],['Tools & admin',['manage','master']]],
  icon:SVG('<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>')}
];
const HINT={quotation:'Build, compare and approve jobs',verification:'Check supplier invoices against the job',request:'Trips, and the suppliers’ quote records',
 workorder:'Subcontract work orders, printed like the Excel form',packing:'Packing lists, volume and 3D packing',delivery:'The lorry, its times and photos for every trip',lorry:'Quote Data: the suppliers’ quotations per route and the hauliers’ rate cards — and how long they are valid',
 journey:'The whole route, stage by stage',insights:'Costs by stage, supplier and project',table:'Every cost record, with filters',invoice:'Invoices read and matched',
 land:'Bring Excel files in',manage:'Fees and tax settings',master:'The master list'};
let bar=null,wrap=null,openId='',lastFocus=null,queued=false;
const menu=()=>document.querySelector('#bmSideMenu .viewtabs');
const tabOf=v=>document.querySelector('#bmSideMenu .viewtabs > .viewtab[data-view="'+v+'"]');
const usable=t=>!!t&&!t.hidden&&!t.disabled&&!t.classList.contains('bm-access-denied');
const nameOf=t=>(t.querySelector('.bm-nav-text')?.textContent||t.getAttribute('aria-label')||t.dataset.view||'').trim();
const badgeOf=t=>{const b=t&&t.querySelector('.bm-queue-badge');if(!b||b.hidden||getComputedStyle(b).display==='none')return 0;const n=parseInt(b.textContent,10);return isNaN(n)?0:n};
const current=()=>document.querySelector('#bmSideMenu .viewtabs > .viewtab.active[data-view]')?.dataset.view||'journey';
const navColour=t=>{try{return getComputedStyle(t).getPropertyValue('--nav').trim()||''}catch(_){return ''}};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function build(){
 bar=document.createElement('nav');bar.id='bmPhoneBar';bar.setAttribute('aria-label','Pages');
 bar.innerHTML=GROUPS.map(g=>'<button type="button" class="bpb-tab" data-g="'+g.id+'"'+(g.direct?'':' aria-haspopup="dialog" aria-expanded="false"')+'><span class="bpb-ico"></span><span class="bpb-label">'+g.label+'</span><i class="bpb-badge" hidden></i></button>').join('');
 document.body.append(bar);
 bar.addEventListener('click',e=>{const b=e.target.closest('.bpb-tab');if(!b)return;const g=GROUPS.find(x=>x.id===b.dataset.g);
  if(g.direct){closeSheet();tabOf(g.views[0])?.click();return}
  openId===g.id?closeSheet():openSheet(g)});
}
function paint(){
 queued=false;if(!bar)return;const cur=current();let shown=0;
 for(const g of GROUPS){const b=bar.querySelector('[data-g="'+g.id+'"]');if(!b)continue;
  const pages=g.views.map(tabOf).filter(usable);const here=g.views.includes(cur);
  b.hidden=g.id!=='more'&&!pages.length;if(!b.hidden)shown++;
  b.classList.toggle('on',here);if(here)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  const ico=b.querySelector('.bpb-ico');const want=g.direct?(tabOf(g.views[0])?.querySelector('.bm-nav-ico')?.innerHTML||''):g.icon;
  if(ico.dataset.k!==g.id+want.length){ico.innerHTML=want;ico.dataset.k=g.id+want.length}
  // inside a family the tab also says which page is open
  const sub=here&&!g.direct&&tabOf(cur)?nameOf(tabOf(cur)):'';b.title=g.label+(sub?' · '+sub:'');b.setAttribute('aria-label',g.label+(sub?', '+sub+' open':''));
  const n=pages.reduce((a,t)=>a+badgeOf(t),0);const bd=b.querySelector('.bpb-badge');bd.hidden=!n;bd.textContent=n>99?'99+':String(n||'');
 }
 bar.style.setProperty('--n',String(shown||4));
}
const schedule=()=>{if(!queued){queued=true;requestAnimationFrame(paint)}};

function row(t,cur){
 const v=t.dataset.view,n=badgeOf(t),c=navColour(t);
 return '<button type="button" class="bpb-row'+(v===cur?' cur':'')+'" data-view="'+v+'"'+(c?' style="--nav:'+esc(c)+'"':'')+(v===cur?' aria-current="page"':'')+'>'
  +'<span class="bi">'+(t.querySelector('.bm-nav-ico')?.innerHTML||'')+'</span><span class="bt"><b>'+esc(nameOf(t))+'</b><small>'+esc(HINT[v]||'')+'</small></span>'
  +(n?'<i class="bn">'+n+'</i>':'')+(v===cur?'<em class="bo">Open</em>':'<span class="bc" aria-hidden="true">›</span>')+'</button>';
}
function openSheet(g){
 closeSheet(true);lastFocus=document.activeElement;openId=g.id;const cur=current();
 const secs=g.sections||[[null,g.views]];
 let html='';
 for(const [title,views] of secs){const pages=views.map(tabOf).filter(usable);if(!pages.length)continue;
  html+=(title?'<p class="bpb-sec">'+esc(title)+'</p>':'')+pages.map(t=>row(t,cur)).join('')}
 if(g.id==='more'){
  const acc=[['bm-profile-link','My Profile','Your name, password and sign-in','<circle cx="12" cy="8" r="3.2"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/>'],
   ['bm-admin-link','User Management','Accounts, roles and access','<circle cx="9" cy="8" r="3"/><path d="M3 20v-1a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v1m0-15a3 3 0 0 1 0 6m3 3a5 5 0 0 1 3 5v1"/>'],
   ['bm-logout','Log out','Sign out of BoilerMech on this phone','<path d="M11 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5m4-4 4-4-4-4m-6 4h10"/>']].filter(a=>document.getElementById(a[0]));
  if(acc.length){
   const who=document.querySelector('#bm-account-controls .bm-account-name')?.textContent||'',role=document.querySelector('#bm-account-controls .bm-account-role')?.textContent||'';
   html+='<p class="bpb-sec">Account'+(who?' · '+esc(who)+(role&&role!==who?' ('+esc(role)+')':''):'')+'</p>'+acc.map(a=>'<button type="button" class="bpb-row bpb-acc'+(a[0]==='bm-logout'?' out':'')+'" data-acc="'+a[0]+'"><span class="bi">'+SVG(a[3])+'</span><span class="bt"><b>'+a[1]+'</b><small>'+a[2]+'</small></span><span class="bc" aria-hidden="true">›</span></button>').join('');
  }
 }
 if(!html)html='<p class="bpb-empty">Nothing here for this account.</p>';
 wrap=document.createElement('div');wrap.className='bpb-wrap';
 wrap.innerHTML='<div class="bpb-scrim"></div><section class="bpb-sheet" role="dialog" aria-modal="true" aria-labelledby="bpbT"><div class="bpb-grab"><span class="bpb-handle" aria-hidden="true"></span>'
  +'<header><span class="bpb-hi">'+g.icon+'</span><span><b id="bpbT">'+g.label+'</b><small>'+esc(g.hint)+'</small></span><button type="button" class="bpb-x" aria-label="Close">'+SVG('<path d="M6 6l12 12M18 6 6 18"/>')+'</button></header></div><div class="bpb-list">'+html+'</div></section>';
 document.body.append(wrap);document.body.classList.add('bpb-locked');
 bar.querySelector('[data-g="'+g.id+'"]')?.setAttribute('aria-expanded','true');
 requestAnimationFrame(()=>requestAnimationFrame(()=>wrap&&wrap.classList.add('on')));
 wrap.addEventListener('click',onSheetClick);document.addEventListener('keydown',onKey,true);
 dragToClose(wrap.querySelector('.bpb-grab'),wrap.querySelector('.bpb-sheet'));
 (wrap.querySelector('.bpb-row.cur')||wrap.querySelector('.bpb-row'))?.focus({preventScroll:true});
}
function closeSheet(now){
 if(!wrap)return;const w=wrap;wrap=null;const was=openId;openId='';
 document.removeEventListener('keydown',onKey,true);document.body.classList.remove('bpb-locked');
 bar?.querySelector('[data-g="'+was+'"]')?.setAttribute('aria-expanded','false');
 if(now===true||matchMedia('(prefers-reduced-motion:reduce)').matches){w.remove()}else{w.classList.remove('on');setTimeout(()=>w.remove(),240)}
 if(now!==true&&lastFocus&&document.contains(lastFocus))try{lastFocus.focus({preventScroll:true})}catch(_){}
}
function onSheetClick(e){
 if(e.target.classList.contains('bpb-scrim')||e.target.closest('.bpb-x'))return closeSheet();
 const r=e.target.closest('.bpb-row');if(!r)return;
 if(r.dataset.acc){const el=document.getElementById(r.dataset.acc);closeSheet(true);el?.click();return}
 const t=tabOf(r.dataset.view);closeSheet(true);if(t&&!t.classList.contains('active'))t.click();
 try{window.scrollTo({top:0,behavior:'smooth'})}catch(_){}
}
function onKey(e){
 if(!wrap)return;
 if(e.key==='Escape'){e.preventDefault();closeSheet();return}
 if(e.key==='Tab'){const f=[...wrap.querySelectorAll('button')];const i=f.indexOf(document.activeElement);e.preventDefault();f[(i+(e.shiftKey?-1:1)+f.length)%f.length]?.focus()}
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){const f=[...wrap.querySelectorAll('.bpb-row')];const i=f.indexOf(document.activeElement);e.preventDefault();f[(i+(e.key==='ArrowDown'?1:-1)+f.length)%f.length]?.focus()}
}
// pull the sheet down to close it
function dragToClose(grip,sheet){
 let y0=null,dy=0;
 grip.addEventListener('pointerdown',e=>{if(e.target.closest('.bpb-x'))return;y0=e.clientY;dy=0;sheet.style.transition='none';grip.setPointerCapture?.(e.pointerId)});
 grip.addEventListener('pointermove',e=>{if(y0==null)return;dy=Math.max(0,e.clientY-y0);sheet.style.transform='translateY('+dy+'px)'});
 const end=()=>{if(y0==null)return;y0=null;sheet.style.transition='';sheet.style.transform='';if(dy>80)closeSheet()};
 grip.addEventListener('pointerup',end);grip.addEventListener('pointercancel',end);
}
function sync(){
 const on=MQ.matches;document.body.classList.toggle('bm-phone-bar',on);
 if(on&&!bar)build();if(!on)closeSheet(true);if(on)paint();
}
// 1C61: on a phone the round buttons at the bottom right (the assistant, back to top) step aside while you scroll down
// or type, so they never sit on a field or a button; they come back when you scroll up or stop for a moment
function floaters(){
 let lastY=window.scrollY,timer=null;
 const isField=t=>!!t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
 const hide=v=>document.body.classList.toggle('bpb-float-hide',!!v);
 window.addEventListener('scroll',()=>{if(!MQ.matches)return;const y=window.scrollY;if(y>lastY+6)hide(true);else if(y<lastY-6&&!isField(document.activeElement))hide(false);lastY=y;
  clearTimeout(timer);timer=setTimeout(()=>{if(!isField(document.activeElement))hide(false)},1200)},{passive:true});
 document.addEventListener('focusin',e=>{if(MQ.matches&&isField(e.target))hide(true)});
 document.addEventListener('focusout',()=>{if(MQ.matches)setTimeout(()=>{if(!isField(document.activeElement))hide(false)},200)});
}
function start(){
 sync();floaters();
 (MQ.addEventListener?MQ.addEventListener('change',sync):MQ.addListener(sync));
 const watch=()=>{const m=menu();if(!m)return setTimeout(watch,400);
  new MutationObserver(()=>{if(bar)schedule()}).observe(m,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['class','hidden','disabled']});schedule()};
 watch();
 // a page change from anywhere else (a link inside a page, the browser's back button) closes the sheet
 new MutationObserver(()=>{if(wrap&&document.body.dataset.bmView&&!openId)closeSheet(true)}).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
window.BMPhoneBar={open:id=>{const g=GROUPS.find(x=>x.id===id);if(g&&!g.direct&&MQ.matches)openSheet(g)},close:()=>closeSheet()};
})();
