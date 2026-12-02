/* BoilerMech V136A — hub motion & small UX helpers.
   Presentation only: never changes data, filters or permissions. Safe if any element is missing. */
(()=>{
'use strict';
const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];

/* 1 ─ Boot splash right after sign-in (once per sign-in) */
let boot=null;
try{
  if(!reduce&&sessionStorage.getItem('bmJustSignedIn')){
    sessionStorage.removeItem('bmJustSignedIn');
    boot=document.createElement('div');boot.id='bmxBoot';boot.setAttribute('aria-hidden','true');
    boot.innerHTML='<div class="core"><div style="position:relative;display:grid;place-items:center"><span class="ring"></span><div class="tile"><img src="/boilermech_energy_logo.png" alt=""></div></div><div class="word">BOILERMECH</div><div class="bar"><i></i></div></div>';
    (document.body||document.documentElement).append(boot);
  }
}catch(e){}
function endBoot(){if(!boot)return;const b=boot;boot=null;b.classList.add('out');setTimeout(()=>b.remove(),700);}

/* 2 ─ Current page name in the top bar */
const NAMES={journey:'Journey',quotation:'Quotation',verification:'AI Verification',supplier:'Supplier Quotes',insights:'Insights',table:'Data Table',invoice:'Invoice Intelligence',land:'Excel Import Center',master:'Master List',manage:'Manage fees',assistant:'Ask AI'};
function pageLabel(){
  const host=$('header.topbar .logo');if(!host)return;
  let el=$('header.topbar .bm-x-page');
  if(!el){el=document.createElement('div');el.className='bm-x-page';el.innerHTML='<i></i><span></span>';host.after(el);}
  const v=($('#bmSideMenu .viewtab.active[data-view]')?.dataset.view)||document.body.dataset.bmView||'journey';
  const name=NAMES[v]||($('#bmSideMenu .viewtab.active .bm-nav-text')?.textContent||'').trim()||'Workspace';
  el.querySelector('span').textContent=name;
  document.title='BoilerMech · '+name;
}

/* 3 ─ Smooth view changes */
function visibleView(){
  const v=document.body.dataset.bmView;
  if(v==='journey')return $('.workspace');
  return $$('section.main>section:not(.hide), .workspace>section:not(.hide)').find(s=>s.offsetParent)||$('.workspace');
}
function animateView(){
  if(reduce)return;
  const el=visibleView();if(!el)return;
  el.classList.remove('bmx-view-in');void el.offsetWidth;el.classList.add('bmx-view-in');
  setTimeout(()=>el.classList.remove('bmx-view-in'),600);
}

/* 4 ─ First-paint stagger */
function stagger(){
  if(reduce)return;
  const items=[$('section.heading'),...$$('section.metrics .metric'),$('.workspace-heading'),$('.workspace')].filter(Boolean);
  items.forEach((el,i)=>{el.classList.add('bmx-enter','d'+Math.min(5,i));setTimeout(()=>el.classList.remove('bmx-enter','d'+Math.min(5,i)),1400);});
}

/* 5 ─ Metric count-up (aborts if the app updates the number meanwhile) */
function countUp(){
  if(reduce)return;
  $$('section.metrics .metric .val').forEach(el=>{
    const final=el.textContent.trim();const m=final.match(/^([^\d-]*)([\d,]+)(.*)$/);
    if(!m)return;const target=Number(m[2].replace(/,/g,''));if(!isFinite(target)||target<5)return;
    const t0=performance.now(),dur=900;let last=final;
    const fmt=n=>m[1]+Math.round(n).toLocaleString('en-US')+m[3];
    const step=t=>{if(el.textContent!==last)return;const k=Math.min(1,(t-t0)/dur),e=1-Math.pow(1-k,3);last=k<1?fmt(target*e):final;el.textContent=last;if(k<1)requestAnimationFrame(step);};
    last=fmt(0);el.textContent=last;el.classList.add('bmx-count');requestAnimationFrame(step);
  });
}

/* 6 ─ Journey density → CSS hook */
function density(){const sel=$('#density'),shell=$('#timelineShell');if(!sel||!shell)return;const sync=()=>{shell.dataset.density=sel.value||'comfortable';};sync();sel.addEventListener('change',sync);}


/* 7 ─ View isolation guard. The legacy V39 reconcile listener is bound to a nav element that
   the side menu later rebuilds, so e.g. AI Verification stayed visible under Supplier Quotes and
   body[data-bm-view] went stale. Re-apply the same rules for every side-menu click. */
const VIEW_IDS={verification:'verificationView',quotation:'quotationView',journey:'timelineShell',insights:'insightsView',table:'tableView',invoice:'invoiceView',manage:'manageView',assistant:'aiView',master:'masterListView',supplier:'supplierWorkflowView'};
function isolate(view){
  if(!view)return;
  const active=VIEW_IDS[view];
  Object.entries(VIEW_IDS).forEach(([name,id])=>{const el=document.getElementById(id);if(!el)return;
    if(name!==view)el.classList.add('hide');else if(name!=='journey')el.classList.remove('hide');});
  if(!active&&view!=='land')return;
  ['stagePills','emptyAll','controlbar'].forEach(id=>{if(view!=='journey')document.getElementById(id)?.classList.add('hide');});
  if(view==='journey')document.getElementById('stagePills')?.classList.remove('hide');
  document.body.classList.toggle('bm-quotation-active',view==='quotation');
  document.body.classList.toggle('bm-verification-active',view==='verification');
  if(document.body.dataset.bmView!==view)document.body.dataset.bmView=view;
}
document.addEventListener('click',e=>{
  const tab=e.target.closest?.('#bmSideMenu .viewtab[data-view]');
  if(!tab||tab.hidden||tab.disabled||tab.classList.contains('bm-access-denied'))return;
  const view=tab.dataset.view;
  requestAnimationFrame(()=>{isolate(view);setTimeout(()=>isolate(view),80);});
},true);
function syncViewFromNav(){const v=$('#bmSideMenu .viewtab.active[data-view]')?.dataset.view;if(v&&document.body.dataset.bmView!==v)document.body.dataset.bmView=v;}
window.BMX={isolate};

function start(){
  pageLabel();density();
  new MutationObserver(()=>{pageLabel();animateView();}).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
  const nav=$('#bmSideMenu');if(nav)new MutationObserver(()=>{syncViewFromNav();pageLabel();}).observe(nav,{subtree:true,attributes:true,attributeFilter:['class']});
  const go=()=>{stagger();endBoot();};
  const counted=()=>setTimeout(countUp,boot?1400:350);
  if(document.readyState==='complete')counted();else window.addEventListener('load',counted,{once:true});
  if(boot)setTimeout(go,1250);else go();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
setTimeout(endBoot,4000); // never let the splash block the workspace
})();
