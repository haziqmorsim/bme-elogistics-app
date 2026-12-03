/* BoilerMech V139A — command header helper (presentation only).
   Fills the eyebrow / one-line description / live status of the shared
   workspace heading for the current module. Never touches data or filters. */
(()=>{
'use strict';
const META={
  journey:['01','JOURNEY','Follow every fee from factory to site — stage by stage, with the original source one click away.'],
  quotation:['02','QUOTATION','Build cost comparisons from verified history.'],
  verification:['03','AI VERIFICATION','Check supplier invoices against quotations.'],
  supplier:['04','SUPPLIER QUOTES','Collect and compare supplier rate submissions.'],
  insights:['05','INSIGHTS','Cost intelligence across suppliers, stages, fees and months — every chart follows your filters.'],
  table:['06','DATA TABLE','The searchable fee register. Open any row for its full source trace.'],
  invoice:['07','INVOICE INTELLIGENCE','Scan, verify and import supplier invoices.'],
  land:['08','EXCEL IMPORT','Map worksheets and review records before import.'],
  master:['09','MASTER LIST','A clean, searchable index of the exact values used by your logistics records. Explore a value to view every linked fee line.'],
  manage:['10','MANAGE FEES','Segments, services and the live fee ledger — edits flow straight into Journey and Insights.'],
  assistant:['11','ASK AI','Evidence-based answers from your logistics records and live market sources.'],
  request:['13','REQUEST · TRIPS','Ask for transport, reuse what was quoted before, compare the suppliers’ vehicle rates — with the real road distance.'],
  workorder:['14','WORK ORDERS','Subcontract work orders — numbered, issued, revised and printed for signing like the Excel form.'],
  packing:['12','PACKING LIST','Why each boiler ships with the volume and the packages it does — by supplier, by component, crate by crate — and how to bring it down.']
};
const $=s=>document.querySelector(s);
function view(){return document.body.dataset.bmView||($('#bmSideMenu .viewtab.active[data-view]')?.dataset.view)||'journey';}
function clock(){const d=new Date(),p=n=>String(n).padStart(2,'0');return p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds());}
let last='';
function paint(){
  const head=$('.workspace-heading');if(!head)return;
  const v=view(),m=META[v]||['··',v.toUpperCase(),''];
  const box=head.firstElementChild;if(!box)return;
  if(last!==v){
    last=v;
    let eb=box.querySelector('.eyebrow');
    if(!eb){eb=document.createElement('span');eb.className='eyebrow';box.prepend(eb);}
    eb.textContent='MODULE '+m[0]+' · '+m[1];
    let ds=box.querySelector('.bmq-desc');
    if(!ds){ds=document.createElement('p');ds.className='bmq-desc';box.append(ds);}
    ds.textContent=m[2];ds.hidden=!m[2];
  }
  let hint=head.querySelector('.workspace-hint');
  if(!hint){hint=document.createElement('span');hint.className='workspace-hint';head.append(hint);}
  if(!hint.querySelector('.bmq-clock')){hint.innerHTML='<span class="bmq-live">LIVE</span><span class="bmq-sep"></span><span>SYS <b class="bmq-clock"></b></span>';}
  hint.querySelector('.bmq-clock').textContent=clock();
}
function start(){
  paint();
  new MutationObserver(()=>paint()).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
  document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('[data-view]'))setTimeout(paint,60);},true);
  setInterval(()=>{if(!document.hidden)paint();},1000);
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
/* V139B — labels for the collapsed side rail (the buttons clip their own overflow). */
(()=>{
'use strict';
let tip=null,hideT=0;
function show(el){
  if(!document.body.classList.contains('bm-nav-minimized'))return;
  const text=(el.querySelector('.bm-nav-text,.bm-group-caption')?.textContent||el.getAttribute('aria-label')||el.getAttribute('title')||'').trim();if(!text)return;
  if(!tip){tip=document.createElement('div');tip.id='bmqRailTip';tip.setAttribute('role','tooltip');document.body.append(tip);}
  const badge=el.querySelector('.bm-queue-badge')?.textContent.trim();
  const sub=el.classList.contains('bm-nav-group-head')?(el.getAttribute('aria-expanded')==='true'?'Click to hide pages':'Click to show pages'):(badge?badge+' waiting for you':'');
  tip.innerHTML='';tip.append(document.createTextNode(text.replace(/\s+/g,' ')));if(sub){const s=document.createElement('small');s.textContent=sub;tip.append(s);}
  const r=el.getBoundingClientRect();
  // V1C·5: the menu button sits beside the logo — its label goes under the button, never over the brand
  if(el.id==='bmMenuToggle'){tip.style.left=Math.max(6,r.left)+'px';tip.style.top=(r.bottom+8)+'px';}
  else{tip.style.left=(r.right+10)+'px';tip.style.top=Math.max(6,r.top+r.height/2-16)+'px';}
  clearTimeout(hideT);requestAnimationFrame(()=>tip.classList.add('on'));
}
function hide(){if(tip){hideT=setTimeout(()=>tip&&tip.classList.remove('on'),40);}}
function bind(){
  const rail=document.getElementById('bmSideMenu');if(!rail||rail.dataset.bmqTips)return;rail.dataset.bmqTips='1';
  const controls='.viewtab,.bm-nav-group-head,#bmMenuToggle,#bm-account-controls a,#bm-account-controls button';
  rail.addEventListener('mouseover',e=>{const el=e.target.closest(controls);if(el&&rail.contains(el))show(el);});
  rail.addEventListener('mouseout',e=>{const el=e.target.closest(controls);if(el&&!el.contains(e.relatedTarget))hide();});
  // only keyboard focus shows a label: focus that lands on a button after a click or a closed dialog must not leave one hanging
  rail.addEventListener('focusin',e=>{const el=e.target.closest(controls);let kb=true;try{kb=el&&el.matches(':focus-visible');}catch(_){ }if(el&&kb)show(el);});
  rail.addEventListener('focusout',hide);rail.addEventListener('click',hide);
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>setTimeout(bind,300));else setTimeout(bind,300);
setTimeout(bind,2500);
})();
