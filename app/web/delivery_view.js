/* BoilerMech 1C59 — "Deliveries" in the left navigation (Workspace group, under Work Orders).
   Same pattern as workorder_view.js: the page sits in the workspace, its files load the first time it is opened, and it
   has the same access as Request / Work Orders (editing needs Quotation Edit). */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('deliveryView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='delivery';btn.textContent='Deliveries';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const after=nav.querySelector('.viewtab[data-view="workorder"]')||nav.querySelector('.viewtab[data-view="request"]');if(after)after.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='deliveryView';root.className='hide';root.setAttribute('aria-label','Deliveries');
root.innerHTML='<div id="dlApp"></div>';
const anchor=$('workOrderView')||$('requestView')||$('quotationView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');css.textContent='#deliveryView{width:100%;min-width:0;margin-bottom:24px}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-delivery-active .main>'+x).join(',')+'{display:none!important}';document.head.append(css);
const V='1C83',B='';let loading=null;
const Q=(f,v)=>{const h=window.BM_AH&&window.BM_AH[f];return '?v='+(v||V)+(h?'.h'+h:'');};   // 1C87: each file by its content (server.py inject_asset_map)
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  const l=document.createElement('link');l.rel='stylesheet';l.href='deliveries.css'+Q('deliveries.css');document.head.append(l);
  if(!document.querySelector('link[href^="bm_jobs.css"]')){const j=document.createElement('link');j.rel='stylesheet';j.href='bm_jobs.css'+Q('bm_jobs.css');document.head.append(j)}
  const need=(window.BMLorry?[]:['bm_lorry.js'+Q('bm_lorry.js','1C83')]).concat(window.BMJobs?[]:['bm_jobs.js'+Q('bm_jobs.js')]).concat(window.BMSmartSearch?[]:['bm_smart_search.js'+Q('bm_smart_search.js')]);   // 1C69
  const files=need.concat(['deliveries.js'+Q('deliveries.js')]);let i=0;
  const next=()=>{if(i>=files.length){try{window.BMDeliveries.mount($('dlApp'));resolve()}catch(e){loading=null;reject(e)}return}
   const s=document.createElement('script');s.src=files[i++];s.async=false;s.onload=next;
   s.onerror=()=>{loading=null;reject(new Error('The Deliveries page could not load — check the connection and try again'))};document.body.append(s)};
  next();
 });
 return loading;
}
const OTHERS=['requestView','workOrderView','packingView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
let mounted=false;
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='delivery';
 document.body.classList.remove('bm-quotation-active','bm-verification-active','bm-packing-active','bm-request-active','bm-workorder-active');document.body.classList.add('bm-delivery-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='delivery';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('visible')}}catch(_){}
 for(const v of ['BMPackingView','BMRequestView','BMWorkOrderView'])try{window[v]&&window[v].hide()}catch(_){}
 root.classList.remove('hide');
 load().then(()=>{if(mounted&&window.BMDeliveries.refresh)window.BMDeliveries.refresh();mounted=true}).catch(e=>{$('dlApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 try{window.scrollTo({top:0});}catch(_){}
 try{if(!/^#delivery\//.test(location.hash))history.replaceState(null,'','#delivery');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-delivery-active');if(/^#delivery/.test(location.hash)){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='delivery'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='delivery'){show();return;}hide();return prior.apply(this,arguments);};}
/* other pages open a delivery for their request / work order: BMDeliveryView.go({woId, woNo, tripId}) */
function go(msg){if(btn.hidden||btn.disabled)return;show();load().then(()=>window.BMDeliveries&&window.BMDeliveries.go(msg||{})).catch(()=>{})}
window.BMDeliveryView={show,hide,go};
/* the Work Order and Request pages open the delivery of their trip */
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-wo-delivery],[data-trip-delivery]');if(!b)return;e.preventDefault();
 go(b.dataset.woDelivery!==undefined?{woNo:b.dataset.woDelivery}:{tripId:b.dataset.tripDelivery,woNo:b.dataset.woNo||''})});
// 1C61: a link #delivery/<id> (Copy link, Share) opens that delivery — when the page loads, and when the link is pasted into a page already open
window.addEventListener('hashchange',()=>fromHash());
// 1C63: a link (#delivery/<id>) waits for the sign-in and the page rights to arrive (up to 20 s) — it no longer gives up
// when the Deliveries button is not there yet
function fromHash(tries=0){if(!/^#delivery/.test(location.hash))return;
 if(btn.hidden||btn.disabled||btn.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(tries<50)setTimeout(()=>fromHash(tries+1),400);return}
 const m=/^#delivery\/([a-f0-9-]{36})$/i.exec(location.hash);if(m)go({id:m[1]});else show()}
// on load: after the hub has started (it opens Journey first), as the Approvals bell does with its links
if(/^#delivery/.test(location.hash)){const ready=()=>setTimeout(fromHash,500);if(document.body.classList.contains('bm-boot-ready'))ready();
 else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},300);setTimeout(()=>{clearInterval(t);if(root.classList.contains('hide'))fromHash()},12000)}}
})();
