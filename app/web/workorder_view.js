/* BoilerMech 1C39 — "Work Orders" in the left navigation (Workspace group, under Request).
   Same pattern as request_view.js: the page sits directly in the workspace, its files load the first time the view is
   opened, and it has the same access as Quotation (editing needs Quotation Edit). */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('workOrderView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='workorder';btn.textContent='Work Orders';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const after=nav.querySelector('.viewtab[data-view="request"]')||nav.querySelector('.viewtab[data-view="quotation"]');if(after)after.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='workOrderView';root.className='hide';root.setAttribute('aria-label','Work orders');
root.innerHTML='<div id="woApp"></div>';
const anchor=$('requestView')||$('quotationView')||$('verificationView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');css.textContent='#workOrderView{width:100%;min-width:0;margin-bottom:24px}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-workorder-active .main>'+x).join(',')+'{display:none!important}';document.head.append(css);
const V='1C79',B='';let loading=null;
const Q=(f,v)=>{const h=window.BM_AH&&window.BM_AH[f];return '?v='+(v||V)+(h?'.h'+h:'');};   // 1C87: each file by its content (server.py inject_asset_map)
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  const l=document.createElement('link');l.rel='stylesheet';l.href='workorders.css'+Q('workorders.css');document.head.append(l);
  if(!document.querySelector('link[href^="bm_jobs.css"]')){const j=document.createElement('link');j.rel='stylesheet';j.href='bm_jobs.css'+Q('bm_jobs.css');document.head.append(j)}
  if(!window.BMJobs){const j=document.createElement('script');j.src='bm_jobs.js'+Q('bm_jobs.js');j.async=false;document.body.append(j)}
  if(!window.BMSmartSearch){const j=document.createElement('script');j.src='bm_smart_search.js'+Q('bm_smart_search.js');j.async=false;document.body.append(j)}   // 1C69
  if(!window.BMAsk){const j=document.createElement('script');j.src='bm_ask.js'+Q('bm_ask.js');j.async=false;document.body.append(j)}   // 1D75
  const s=document.createElement('script');s.src='workorders.js'+Q('workorders.js');s.async=false;
  s.onload=()=>{try{window.BMWorkOrders.mount($('woApp'));resolve()}catch(e){reject(e)}};
  s.onerror=()=>{loading=null;reject(new Error('The Work Orders page could not load — check the connection and try again'))};
  document.body.append(s);
 });
 return loading;
}
const OTHERS=['deliveryView','requestView','packingView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
let mounted=false;
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='workorder';
 document.body.classList.remove('bm-quotation-active','bm-verification-active','bm-packing-active','bm-request-active','bm-delivery-active');document.body.classList.add('bm-workorder-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='workorder';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('visible')}}catch(_){}
 try{window.BMPackingView&&window.BMPackingView.hide()}catch(_){}
 try{window.BMRequestView&&window.BMRequestView.hide()}catch(_){}
 root.classList.remove('hide');
 load().then(()=>{if(mounted&&window.BMWorkOrders.refresh)window.BMWorkOrders.refresh();mounted=true}).catch(e=>{$('woApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 try{window.scrollTo({top:0});}catch(_){}
 try{history.replaceState(null,'','#workorder');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-workorder-active');if(location.hash==='#workorder'){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='workorder'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='workorder'){show();return;}hide();return prior.apply(this,arguments);};}
// 1C42: the quotation page asks for a work order from an approved quotation (or to open one of its work orders)
const UUID=/^[a-f0-9-]{36}$/i;
function go(msg){if(btn.hidden||btn.disabled)return;show();
 load().then(()=>{const W=window.BMWorkOrders;if(!W)return;if(UUID.test(msg.fromQuote||''))W.fromQuotation(msg.fromQuote);else if(UUID.test(msg.openWo||''))W.open(msg.openWo)}).catch(()=>{})}
// 1C44: AI Verification opens the work order of the quotation it checks (opening only — it never makes one)
window.addEventListener('message',e=>{if(e.origin!==location.origin||!e.data||e.data.type!=='BM_WORKORDER_NAV')return;
 const qf=document.getElementById('quotationFrame'),vf=document.getElementById('verificationFrame');
 if(qf&&e.source===qf.contentWindow){go(e.data);return}
 if(vf&&e.source===vf.contentWindow&&UUID.test(e.data.openWo||''))go({openWo:e.data.openWo})});
// 1C90: #workorder/<id> opens that work order — a link from a job page opened on its own, or kept through the sign-in
const oneHash=h=>/^#workorder\/([a-f0-9-]{36})$/i.exec(h||'');
window.addEventListener('hashchange',()=>{const m=oneHash(location.hash);if(m){go({openWo:m[1]});return}
 if(location.hash==='#workorder'&&!btn.hidden&&!btn.disabled)show()});   // 1C61: a pasted link works in an open page too
window.BMWorkOrderView={show,hide,go};
const fromHash=/^#workorder-from=([a-f0-9-]{36})$/i.exec(location.hash||''),openOne=oneHash(location.hash);
// 1C92: on load a link waits for the hub to finish starting (it opens Journey first, which closed the work order again)
// and for the sign-in and the page rights (up to 20 s) — as the Deliveries and Lorry Quotes links do. It gave up after
// 0.65 s, so a link opened Journey instead of the work order. A page picked meanwhile wins.
let moved=false,done=false;
function whenReady(fn,tries=0){if(moved||done)return;
 if(btn.hidden||btn.disabled||btn.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(tries<50)setTimeout(()=>whenReady(fn,tries+1),400);return}
 done=true;fn()}
function afterBoot(fn){document.addEventListener('click',e=>{if(e.isTrusted&&e.target.closest?.('.viewtab[data-view]'))moved=true},true);
 const ready=()=>setTimeout(()=>whenReady(fn),500);if(document.body.classList.contains('bm-boot-ready'))ready();
 else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},300);setTimeout(()=>{clearInterval(t);if(root.classList.contains('hide'))whenReady(fn)},12000)}}
if(fromHash)afterBoot(()=>go({fromQuote:fromHash[1]}));
else if(openOne)afterBoot(()=>go({openWo:openOne[1]}));
else if(location.hash==='#workorder')afterBoot(show);
})();
