/* BoilerMech 1C77 — "Lorry Quotes" (1C85: "Quote Data" — Quote records | Lorry Quotes) in the left navigation (Shipping › Work Orders, Packing List, Deliveries, Lorry Quotes).
   Same pattern as delivery_view.js: the page sits in the workspace, its files load the first time it is opened, and it has
   the same access as the other Shipping pages (reading needs Quotation view, changing needs Quotation edit). */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('lorryView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='lorry';btn.textContent='Quote Data';   // 1C85: "Quote Data" — Quote records and Lorry Quotes
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
// 1C84: in the place of Request (Procurement › Jobs, AI Verification, Lorry Quotes) — Requests are not used any more;
// Quote records is the second tab of this page (Request › Quote records before)
const after=nav.querySelector('.viewtab[data-view="request"]')||nav.querySelector('.viewtab[data-view="quotation"]')||nav.querySelector('.viewtab[data-view="delivery"]');if(after)after.after(btn);else nav.append(btn);
const root=document.createElement('section');root.id='lorryView';root.className='hide';root.setAttribute('aria-label','Quote Data');
root.innerHTML='<div class="rq-switch" role="tablist" aria-label="Quote Data pages"><button type="button" role="tab" data-lq-tab="records" aria-selected="false">Quote records</button><button type="button" role="tab" data-lq-tab="lorry" aria-selected="true">Lorry Quotes</button><button type="button" role="tab" data-lq-tab="fixed" aria-selected="false">Fixed Prices</button><button type="button" role="tab" data-lq-tab="asked" aria-selected="false">Price Requests</button></div><div id="lqApp"><p style="margin:0;padding:22px 4px;color:var(--c-ink3)">Loading…</p></div><div id="fpApp" hidden><p style="margin:0;padding:22px 4px;color:var(--c-ink3)">Loading…</p></div><div id="pqApp" hidden><p style="margin:0;padding:22px 4px;color:var(--c-ink3)">Loading…</p></div>';
root.querySelector('.rq-switch').addEventListener('click',e=>{const b=e.target.closest('[data-lq-tab]');if(!b)return;if(b.dataset.lqTab==='fixed')return fixed();if(b.dataset.lqTab==='asked')return asked();if(b.dataset.lqTab==='lorry'){if(e.isTrusted&&b.getAttribute('aria-selected')==='true'&&window.BMLorryQuotes&&mounted){window.BMLorryQuotes.home();return}return show()}   // 1D20: the tab clicked again goes back to the list
 remember('records');try{window.BMRequestView&&window.BMRequestView.records()}catch(_){}});
/* 1C85 · Quote Data opens on the tab used last — Quote records the first time */
function remember(t){try{localStorage.setItem('bm.qd.tab',t)}catch(_){}}
function lastTab(){try{const t=localStorage.getItem('bm.qd.tab');return t==='lorry'||t==='fixed'||t==='asked'?t:'records'}catch(_){return 'records'}}
function open(){if(lastTab()==='records'&&window.BMRequestView&&window.BMRequestView.records){window.BMRequestView.records();return}tabNow()}
function tabNow(){const t=lastTab();t==='fixed'?fixed():t==='asked'?asked():show()}
const anchor=$('deliveryView')||$('workOrderView')||$('quotationView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');
css.textContent='#lorryView{width:100%;min-width:0;margin-bottom:24px}#lorryView>[hidden]{display:none!important}'
 +'.rq-switch{display:inline-flex;gap:4px;padding:4px;margin:0 0 14px;border-radius:14px;background:color-mix(in srgb,var(--bm-mod,#0284c7) 9%,transparent)}.rq-switch button{border:0;background:none;color:inherit;font:inherit;font-weight:800;font-size:13.5px;padding:8px 16px;border-radius:10px;cursor:pointer}.rq-switch button[aria-selected="true"]{background:var(--v-s1,#fff);color:var(--bm-mod,#0284c7);box-shadow:0 2px 10px -5px rgba(15,23,42,.45)}html[data-theme="dark"] .rq-switch button[aria-selected="true"]{background:#1e293b}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-lorry-active .main>'+x).join(',')+'{display:none!important}'
 +'html body.bm-lorry-active details.bm-scope-details,html body[data-bm-view="lorry"] .workspace-heading,html body.bm-lorry-active .workspace-heading{display:none!important}';
document.head.append(css);
const V='1C85';let loading=null;
const Q=(f,v)=>{const h=window.BM_AH&&window.BM_AH[f];return '?v='+(v||V)+(h?'.h'+h:'');};   // 1C87: each file by its content (server.py inject_asset_map)
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  for(const f of ['lorry_quotes.css','quote_data_ui.css'])if(!document.querySelector(`link[href^="${f}"]`)){const l=document.createElement('link');l.rel='stylesheet';l.href=f+Q(f);document.head.append(l)}   // 1D20: the look the three tabs share
  const files=(window.BMLorry?[]:['bm_lorry.js'+Q('bm_lorry.js','1C83')]).concat(window.BMQuoteDoc?[]:['quote_doc_parser.js'+Q('quote_doc_parser.js','1C33')]).concat(window.BMQuoteDiff?[]:['quote_diff.js'+Q('quote_diff.js')]).concat(window.BMQuoteData?[]:['quote_data_tools.js'+Q('quote_data_tools.js')]).concat(window.BMPick?[]:['bm_pick.js'+Q('bm_pick.js')]).concat(window.BMQuoteUI?[]:['quote_data_ui.js'+Q('quote_data_ui.js')]).concat(['lorry_quotes.js'+Q('lorry_quotes.js')]);   // 1C78: the supplier's file is read with the same reader as Quote records
  let i=0;
  const next=()=>{if(i>=files.length){try{window.BMLorryQuotes.mount($('lqApp'));resolve()}catch(e){loading=null;reject(e)}return}
   const s=document.createElement('script');s.src=files[i++];s.async=false;s.onload=next;
   s.onerror=()=>{loading=null;reject(new Error('The Lorry Quotes page could not load — check the connection and try again'))};document.body.append(s)};
  next();
 });
 return loading;
}
const OTHERS=['requestView','workOrderView','packingView','deliveryView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
/* 1D16 · Fixed Prices: its own files, loaded the first time the tab is opened */
let fxLoading=null;
function loadFixed(){return fxLoading||(fxLoading=new Promise((resolve,reject)=>{
 for(const f of ['quote_data_ui.css','fixed_prices.css'])if(!document.querySelector(`link[href^="${f}"]`)){const l=document.createElement('link');l.rel='stylesheet';l.href=f+Q(f,'1D16');document.head.append(l)}
 const files=[...(window.BMQuoteData?[]:['quote_data_tools.js']),...(window.BMPick?[]:['bm_pick.js']),...(window.BMQuoteUI?[]:['quote_data_ui.js']),'fixed_price_calc.js','fixed_prices.js'];files.forEach((f,i)=>{const s=document.createElement('script');s.src=f+Q(f,'1D16');s.async=false;
  if(i===files.length-1)s.onload=()=>{try{window.BMFixedPage.mount($('fpApp'));resolve()}catch(e){fxLoading=null;reject(e)}};
  s.onerror=()=>{fxLoading=null;reject(new Error('The Fixed Prices page could not load — check the connection and try again'))};document.body.append(s)})}))}
function fixed(msg){show('fixed');const was=fxLoading;loadFixed().then(()=>{if(was)window.BMFixedPage.refresh();if(msg)window.BMFixedPage.go(msg)}).catch(e=>{$('fpApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'})}
/* 1D30 · Price Requests: a price asked of a supplier with a link (its own files, loaded the first time) */
let pqLoading=null;
function loadAsked(){return pqLoading||(pqLoading=new Promise((resolve,reject)=>{
 for(const f of ['quote_data_ui.css','bm_places.css','price_requests.css'])if(!document.querySelector(`link[href^="${f}"]`)){const l=document.createElement('link');l.rel='stylesheet';l.href=f+Q(f,'1D30');document.head.append(l)}
 const files=[...(window.BMSmartSearch?[]:['bm_smart_search.js']),...(window.BMPlaces?[]:['bm_places.js']),...(window.BMQuoteData?[]:['quote_data_tools.js']),...(window.BMQuoteUI?[]:['quote_data_ui.js']),'price_requests.js'];files.forEach((f,i)=>{const s=document.createElement('script');s.src=f+Q(f,'1D30');s.async=false;
  if(i===files.length-1)s.onload=()=>{try{window.BMPriceAsk.mount($('pqApp')).then(resolve)}catch(e){pqLoading=null;reject(e)}};
  s.onerror=()=>{pqLoading=null;reject(new Error('The Price Requests page could not load — check the connection and try again'))};document.body.append(s)})}))}
function asked(msg){show('asked');const was=pqLoading;loadAsked().then(()=>{if(msg&&(msg.id||msg.ask))window.BMPriceAsk.go(msg);else if(was)window.BMPriceAsk.refresh()}).catch(e=>{$('pqApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'})}
let mounted=false,showing=false;
function show(t){const pq=t==='asked',fx=t==='fixed'||pq,cur=pq?'asked':fx?'fixed':'lorry';
 root.querySelectorAll('.rq-switch [data-lq-tab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.lqTab===cur)));$('lqApp').hidden=fx;$('fpApp').hidden=cur!=='fixed';$('pqApp').hidden=!pq;
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='lorry';remember(cur);
 showing=true;
 document.body.classList.remove('bm-quotation-active','bm-verification-active','bm-packing-active','bm-request-active','bm-workorder-active','bm-delivery-active');document.body.classList.add('bm-lorry-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='lorry';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('active')}}catch(_){}
 for(const v of ['BMPackingView','BMRequestView','BMWorkOrderView','BMDeliveryView'])try{window[v]&&window[v].hide()}catch(_){}
 document.body.classList.add('bm-lorry-active');root.classList.remove('hide');showing=false;
 if(!fx)load().then(()=>{if(mounted&&window.BMLorryQuotes.refresh)window.BMLorryQuotes.refresh();mounted=true}).catch(e=>{$('lqApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 // 1D20: a page inside Lorry Quotes (a route, a supplier, a quotation) kept by the browser stays the page shown
 const at=(()=>{try{const h=history.state;return !fx&&h&&h.qd==='lorry'?h:null}catch(_){return null}})();
 if(!at)try{window.scrollTo({top:0});}catch(_){}
 try{if(!/^#lorry/.test(location.hash))history.replaceState(at,'','#lorry');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-lorry-active');if(/^#lorry/.test(location.hash)){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='lorry'){e.preventDefault();e.stopImmediatePropagation();open();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='lorry'){open();return;}hide();return prior.apply(this,arguments);};}
// another page opened by code (a delivery from a work order, a search result …): this one steps aside
new MutationObserver(()=>{if(showing||root.classList.contains('hide'))return;
 if(/\bbm-(quotation|packing|request|workorder|delivery)-active\b/.test(document.body.className))hide()}).observe(document.body,{attributes:true,attributeFilter:['class']});
/* other pages open the Lorry Quotes: BMLorryView.go({create:true}) · go({id}) · go({q}) · go({plan:{from,to,date}}) (a job's route) */
function closed(){if(!btn.hidden&&!btn.disabled)return false;try{if(btn.classList.contains('bm-access-denied'))toast('Your account cannot open Quote Data. An administrator can give the access in User Management.',5200)}catch(_){}return true}   // 1D21: nothing happened, without a word
function go(msg){if(closed())return;show();load().then(()=>window.BMLorryQuotes&&window.BMLorryQuotes.go(msg||{})).catch(()=>{})}
window.BMLorryView={show,hide,go,open,fixed:m=>{if(!closed())fixed(m)},asked:m=>{if(!closed())asked(m)}};
window.addEventListener('hashchange',()=>fromHash());
function fromHash(tries=0){if(!/^#lorry/.test(location.hash))return;
 if(btn.hidden||btn.disabled||btn.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(tries<50)setTimeout(()=>fromHash(tries+1),400);return}
 const m=/^#lorry\/([a-f0-9-]{36})$/i.exec(location.hash);if(m)go({id:m[1]});else tabNow()}   // 1D19: the page opened again stays on Fixed Prices
if(/^#lorry/.test(location.hash)){const ready=()=>setTimeout(fromHash,500);if(document.body.classList.contains('bm-boot-ready'))ready();
 else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},300);setTimeout(()=>{clearInterval(t);if(root.classList.contains('hide'))fromHash()},12000)}}
})();
