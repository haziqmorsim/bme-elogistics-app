/* BoilerMech 1C77 — "Lorry Quotes" in the left navigation (Shipping › Work Orders, Packing List, Deliveries, Lorry Quotes).
   Same pattern as delivery_view.js: the page sits in the workspace, its files load the first time it is opened, and it has
   the same access as the other Shipping pages (reading needs Quotation view, changing needs Quotation edit). */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('lorryView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='lorry';btn.textContent='Lorry Quotes';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const after=nav.querySelector('.viewtab[data-view="delivery"]')||nav.querySelector('.viewtab[data-view="packing"]')||nav.querySelector('.viewtab[data-view="workorder"]');if(after)after.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='lorryView';root.className='hide';root.setAttribute('aria-label','Lorry Quotes');
root.innerHTML='<div id="lqApp"></div>';
const anchor=$('deliveryView')||$('workOrderView')||$('quotationView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');
css.textContent='#lorryView{width:100%;min-width:0;margin-bottom:24px}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-lorry-active .main>'+x).join(',')+'{display:none!important}'
 +'html body.bm-lorry-active details.bm-scope-details,html body[data-bm-view="lorry"] .workspace-heading,html body.bm-lorry-active .workspace-heading{display:none!important}';
document.head.append(css);
const V='1C79';let loading=null;
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  const l=document.createElement('link');l.rel='stylesheet';l.href='lorry_quotes.css?v='+V;document.head.append(l);
  const files=(window.BMLorry?[]:['bm_lorry.js?v=1C59']).concat(window.BMQuoteDoc?[]:['quote_doc_parser.js?v=1C33']).concat(['lorry_quotes.js?v='+V]);   // 1C78: the supplier's file is read with the same reader as Quote records
  let i=0;
  const next=()=>{if(i>=files.length){try{window.BMLorryQuotes.mount($('lqApp'));resolve()}catch(e){reject(e)}return}
   const s=document.createElement('script');s.src=files[i++];s.async=false;s.onload=next;
   s.onerror=()=>{loading=null;reject(new Error('The Lorry Quotes page could not load — check the connection and try again'))};document.body.append(s)};
  next();
 });
 return loading;
}
const OTHERS=['requestView','workOrderView','packingView','deliveryView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
let mounted=false,showing=false;
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='lorry';
 showing=true;
 document.body.classList.remove('bm-quotation-active','bm-packing-active','bm-request-active','bm-workorder-active','bm-delivery-active');document.body.classList.add('bm-lorry-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='lorry';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('active')}}catch(_){}
 for(const v of ['BMPackingView','BMRequestView','BMWorkOrderView','BMDeliveryView'])try{window[v]&&window[v].hide()}catch(_){}
 document.body.classList.add('bm-lorry-active');root.classList.remove('hide');showing=false;
 load().then(()=>{if(mounted&&window.BMLorryQuotes.refresh)window.BMLorryQuotes.refresh();mounted=true}).catch(e=>{$('lqApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 try{window.scrollTo({top:0});}catch(_){}
 try{if(!/^#lorry/.test(location.hash))history.replaceState(null,'','#lorry');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-lorry-active');if(/^#lorry/.test(location.hash)){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='lorry'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='lorry'){show();return;}hide();return prior.apply(this,arguments);};}
// another page opened by code (a delivery from a work order, a search result …): this one steps aside
new MutationObserver(()=>{if(showing||root.classList.contains('hide'))return;
 if(/\bbm-(quotation|packing|request|workorder|delivery)-active\b/.test(document.body.className))hide()}).observe(document.body,{attributes:true,attributeFilter:['class']});
/* other pages open the Lorry Quotes: BMLorryView.go({create:true}) · go({id}) · go({q}) · go({plan:{from,to,date}}) (a job's route) */
function go(msg){if(btn.hidden||btn.disabled)return;show();load().then(()=>window.BMLorryQuotes&&window.BMLorryQuotes.go(msg||{})).catch(()=>{})}
window.BMLorryView={show,hide,go};
window.addEventListener('hashchange',()=>fromHash());
function fromHash(tries=0){if(!/^#lorry/.test(location.hash))return;
 if(btn.hidden||btn.disabled||btn.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(tries<50)setTimeout(()=>fromHash(tries+1),400);return}
 const m=/^#lorry\/([a-f0-9-]{36})$/i.exec(location.hash);if(m)go({id:m[1]});else show()}
if(/^#lorry/.test(location.hash)){const ready=()=>setTimeout(fromHash,500);if(document.body.classList.contains('bm-boot-ready'))ready();
 else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},300);setTimeout(()=>{clearInterval(t);if(root.classList.contains('hide'))fromHash()},12000)}}
})();
