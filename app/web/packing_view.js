/* BoilerMech V1C — "Packing List" in the left navigation (Workspace group).
   The page sits directly in the workspace (one scroll bar — the page's own). Its styles are scoped to
   .pk-app and its files load the first time the view is opened. Same access as Quotation. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('packingView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='packing';btn.textContent='Packing List';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const sup=nav.querySelector('.viewtab[data-view="supplier"]');if(sup)sup.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='packingView';root.className='hide';root.setAttribute('aria-label','Packing list');
root.innerHTML='<div id="pkApp" class="pk-app"></div>';
const anchor=$('quotationView')||$('verificationView')||$('insightsView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');css.textContent='#packingView{width:100%;min-width:0;margin-bottom:24px}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-packing-active .main>'+x).join(',')+'{display:none!important}';document.head.append(css);
const V='1C83';let loading=null;
// 1C87: each file by its content (the page carries the map, see server.py inject_asset_map) — a new deployment is seen at once
const Q=(f,v)=>{const h=window.BM_AH&&window.BM_AH[f];return '?v='+(v||V)+(h?'.h'+h:'');};
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  const l=document.createElement('link');l.rel='stylesheet';l.href='packing_page.css'+Q('packing_page.css');document.head.append(l);
  // V1C·5: the 3D packing page needs its fit engine, viewer and board; they run in this order, the page last
  // 1C77: the Photos tab (its own version token: the page's files keep theirs)
  const p=document.createElement('link');p.rel='stylesheet';p.href='packing_photos.css'+Q('packing_photos.css','1C80');document.head.append(p);
  const c=document.createElement('link');c.rel='stylesheet';c.href='packing_combine.css'+Q('packing_combine.css','1C83');document.head.append(c);   // 1C79: Combine
  const lp=document.createElement('link');lp.rel='stylesheet';lp.href='packing_loadplan.css'+Q('packing_loadplan.css','1C83');document.head.append(lp);   // 1C82: Load plan
  const n=document.createElement('link');n.rel='stylesheet';n.href='packing_list.css'+Q('packing_list.css','1C82');document.head.append(n);    // 1C80: the open list (bar, Overview, Packages, Containers) — loaded last
  const files=[...(window.BM3D?[]:['bm3d.js']),'packing_fit.js','packing_shapes.js','packing_3d.js','packing_board.js','packing_photos.js?v=1C80','packing_load.js','packing_combine.js',...(window.BMLorry?[]:['bm_lorry.js']),'lorry_3d.js','packing_combine3d.js','packing_lorry.js','packing_loadplan.js','packing_draft.js','packing_page.js'];
  files.forEach((f,i)=>{const s=document.createElement('script');s.src=f.includes('?')?f.replace(/\?v=([\w.-]+)$/,(m,v)=>Q(f.split('?')[0],v)):f+Q(f);s.async=false;
   if(i===files.length-1)s.onload=()=>{try{window.BMPackingPage.mount($('pkApp'));resolve()}catch(e){loading=null;reject(e)}};
   s.onerror=()=>{loading=null;reject(new Error('The Packing List could not load — check the connection and try again'))};   // 1D21: any of its files, and the page can be opened again
   document.body.append(s);});
 });
 return loading;
}
const OTHERS=['deliveryView','requestView','workOrderView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='packing';
 document.body.classList.remove('bm-quotation-active','bm-verification-active','bm-workorder-active','bm-request-active','bm-delivery-active');document.body.classList.add('bm-packing-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='packing';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 // V1C·16: the Excel Import Center is shown by a class, not hidden by .hide — close it, or it stays on top
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('visible')}}catch(_){}
 root.classList.remove('hide');
 load().then(()=>window.BMPackingPage.refresh&&window.BMPackingPage.refresh()).catch(e=>{$('pkApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 try{window.scrollTo({top:0});}catch(_){}
 try{history.replaceState(null,'','#packing');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-packing-active');if(location.hash==='#packing'){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
// other modules stop propagation on the nav itself — listen on the document first
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='packing'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='packing'){show();return;}hide();return prior.apply(this,arguments);};}
window.BMPackingView={show,hide};
// 1C92: on load the link waits for the hub to finish starting and for the page rights (up to 20 s), as the Deliveries
// link does — it gave up after 0.4 s, so on a slow start (the cloud server waking up) the link opened Journey instead.
// A page picked meanwhile wins.
function linkOnLoad(fn){let moved=false,done=false;
 document.addEventListener('click',e=>{if(e.isTrusted&&e.target.closest?.('.viewtab[data-view]'))moved=true},true);
 const when=(tries=0)=>{if(moved||done)return;
  if(btn.hidden||btn.disabled||btn.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(tries<50)setTimeout(()=>when(tries+1),400);return}
  done=true;fn()};
 const ready=()=>setTimeout(when,500);if(document.body.classList.contains('bm-boot-ready'))ready();
 else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},300);setTimeout(()=>{clearInterval(t);if(root.classList.contains('hide'))when()},12000)}}
// a link such as index.html#packing opens the page directly (after sign-in has settled)
if(location.hash==='#packing')linkOnLoad(show);
})();
