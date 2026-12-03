/* BoilerMech 1C36 — "Request · Trips" in the left navigation (Workspace group, under Quotation).
   Same pattern as packing_view.js: the page sits directly in the workspace, its files load the first time the
   view is opened, and it has the same access as Quotation. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('requestView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='request';btn.textContent='Request';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const q=nav.querySelector('.viewtab[data-view="quotation"]');if(q)q.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='requestView';root.className='hide';root.setAttribute('aria-label','Transport requests');
root.innerHTML='<div id="trApp"></div>';
const anchor=$('quotationView')||$('verificationView')||$('insightsView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');css.textContent='#requestView{width:100%;min-width:0;margin-bottom:24px}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-request-active .main>'+x).join(',')+'{display:none!important}';document.head.append(css);
const V='1C39';let loading=null;
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  for(const c of ['bm_places.css','trip_requests.css']){const l=document.createElement('link');l.rel='stylesheet';l.href=c+'?v='+V;document.head.append(l);}
  const files=[...(window.BMQuoteAligner?[]:['fee_names.js','quote_aligner.js']),...(window.BMQuoteDoc?[]:['quote_doc_parser.js']),'bm_lorry.js','bm_history_chart.js','bm_places.js','trip_requests.js'];
  files.forEach((f,i)=>{const s=document.createElement('script');s.src=f+'?v='+V;s.async=false;
   if(i===files.length-1){s.onload=()=>{try{window.BMTripRequests.mount($('trApp'));resolve()}catch(e){reject(e)}};s.onerror=()=>{loading=null;reject(new Error('The Request page could not load — check the connection and try again'))};}
   document.body.append(s);});
 });
 return loading;
}
const OTHERS=['workOrderView','packingView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
let mounted=false;
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='request';
 document.body.classList.remove('bm-quotation-active','bm-packing-active','bm-workorder-active');document.body.classList.add('bm-request-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='request';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('visible')}}catch(_){}
 try{window.BMPackingView&&window.BMPackingView.hide()}catch(_){}
 root.classList.remove('hide');
 load().then(()=>{if(mounted&&window.BMTripRequests.refresh)window.BMTripRequests.refresh();mounted=true}).catch(e=>{$('trApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 try{window.scrollTo({top:0});}catch(_){}
 try{history.replaceState(null,'','#request');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-request-active');if(location.hash==='#request'){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='request'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='request'){show();return;}hide();return prior.apply(this,arguments);};}
window.BMRequestView={show,hide};
if(location.hash==='#request')setTimeout(()=>{if(!btn.hidden&&!btn.disabled)show();},400);
})();
