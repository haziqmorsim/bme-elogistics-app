/* BoilerMech 1C36 — "Request · Trips" in the left navigation (Workspace group, under Quotation).
   Same pattern as packing_view.js: the page sits directly in the workspace, its files load the first time the
   view is opened, and it has the same access as Quotation. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('.viewtabs');if(!nav||$('requestView'))return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='request';btn.textContent='Request';
btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');
const q=nav.querySelector('.viewtab[data-view="quotation"]');if(q)q.after(btn);else nav.append(btn);
// 1C84: Requests are not used any more — the menu shows Lorry Quotes in this place, with Lorry Quotes | Quote records on
// top; this page is its Quote records tab (and a request opened from an old link still opens here)
btn.classList.add('bm-merged');btn.setAttribute('aria-hidden','true');btn.tabIndex=-1;btn.style.setProperty('display','none','important');
const root=document.createElement('section');root.id='requestView';root.className='hide';root.setAttribute('aria-label','Transport requests');
root.innerHTML='<div class="rq-switch" role="tablist" aria-label="Quote Data pages"><button type="button" role="tab" data-rq="records" aria-selected="true">Quote records</button><button type="button" role="tab" data-rq="local" aria-selected="false">Local Quotes</button><button type="button" role="tab" data-rq="compare" aria-selected="false">Compare</button><button type="button" role="tab" data-rq="asked" aria-selected="false">Price Requests</button><button type="button" role="tab" data-rq="requests" aria-selected="false" hidden>Request</button></div><div id="trApp" hidden></div><div id="qrApp"><p style="margin:0;padding:22px 4px;color:var(--c-ink3)">Loading…</p></div>';
// 1C52: Requests | Quote records (supplier rates per From → To route, used to compare the suppliers of a request)
root.addEventListener('click',e=>{const b=e.target.closest('[data-rq]');if(!b)return;try{if(b.dataset.rq==='records')localStorage.setItem('bm.qd.tab','records')}catch(_){}if(b.dataset.rq==='asked'){try{window.BMLorryView&&window.BMLorryView.asked()}catch(_){}return}if(b.dataset.rq==='compare'){compare();return}if(b.dataset.rq==='local'){local();return}if(b.dataset.rq==='records'&&window.BMQuoteRecords&&window.BMQuoteRecords.comparing&&window.BMQuoteRecords.comparing()&&$('qrApp').dataset.on&&!$('qrApp').hidden){window.BMQuoteRecords.home();return}const rec=b.dataset.rq==='records';
 if(rec&&e.isTrusted&&b.getAttribute('aria-selected')==='true'&&window.BMQuoteRecords&&$('qrApp').dataset.on){window.BMQuoteRecords.home();return}   // 1D20: the tab clicked again goes back to the list
 root.querySelector('[data-rq="requests"]').hidden=rec;root.querySelectorAll('[data-rq]').forEach(x=>x.setAttribute('aria-selected',String(x===b)));$('trApp').hidden=rec;$('qrApp').hidden=!rec;
 if(rec)load().then(()=>{if(!window.BMQuoteRecords)return;if(!$('qrApp').dataset.on){$('qrApp').dataset.on='1';window.BMQuoteRecords.mount($('qrApp'))}else window.BMQuoteRecords.refresh()});else if(window.BMTripRequests&&window.BMTripRequests.refresh)window.BMTripRequests.refresh()});
const anchor=$('quotationView')||$('verificationView')||$('insightsView');
if(anchor)anchor.parentNode.insertBefore(root,anchor.nextSibling);else document.body.append(root);
const css=document.createElement('style');css.textContent='.viewtabs .viewtab.bm-merged{display:none!important}#requestView{width:100%;min-width:0;margin-bottom:24px}#requestView #trApp[hidden],#requestView #qrApp[hidden]{display:none!important}'+['.search-context','.presetrow','.searchbar','.controlbar','.bm-journey-saved-tools','#bmFilterControlRow'].map(x=>'body.bm-request-active .main>'+x).join(',')+'{display:none!important}';document.head.append(css);
const V='1C87',B='';let loading=null;
// 1C87: each file by its content (the page carries the map, see server.py inject_asset_map) — a new deployment is seen at once
const Q=f=>{const h=window.BM_AH&&window.BM_AH[f];return '?v='+V+(h?'.h'+h:B);};
function load(){
 if(loading)return loading;
 loading=new Promise((resolve,reject)=>{
  for(const c of ['bm_places.css','bm_jobs.css','trip_requests.css','quote_records.css','quote_data_ui.css']){const l=document.createElement('link');l.rel='stylesheet';l.href=c+Q(c);document.head.append(l);}
  const files=[...(window.BMAsk?[]:['bm_ask.js']),...(window.BMSmartSearch?[]:['bm_smart_search.js']),...(window.BMQuoteAligner?[]:['fee_names.js','fee_types.js','quote_aligner.js']),...(window.BMQuoteDoc?[]:['quote_doc_parser.js']),...(window.BMCur?[]:['bm_currency.js']),'bm_lorry.js','bm_history_chart.js','bm_places.js',...(window.BMJobs?[]:['bm_jobs.js']),...(window.BMQuoteDiff?[]:['quote_diff.js']),...(window.BMQuoteCalc?[]:['quote_record_calc.js']),...(window.BMQuoteSame?[]:['quote_same.js']),...(window.BMProject?[]:['project_no.js']),...(window.BMQuoteData?[]:['quote_data_tools.js']),...(window.BMPick?[]:['bm_pick.js']),...(window.BMQuoteUI?[]:['quote_data_ui.js']),...(window.BMQuoteFind?[]:['quote_find.js']),...(window.BMLocalQuotes?[]:['local_quotes.js']),...(window.BMQuoteSwap?[]:['quote_swap.js']),'quote_records.js','trip_requests.js'];
  files.forEach((f,i)=>{const s=document.createElement('script');s.src=f+Q(f);s.async=false;
   if(i===files.length-1)s.onload=()=>{try{window.BMTripRequests.mount($('trApp'));resolve()}catch(e){loading=null;reject(e)}};
   s.onerror=()=>{loading=null;reject(new Error('Quote Data could not load — check the connection and try again'))};   // 1D21: any of its files; "The Request page" was its old name
   document.body.append(s);});
 });
 return loading;
}
const OTHERS=['deliveryView','workOrderView','packingView','timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','supplierWorkflowView','quotationView','verificationView','stagePills','emptyAll','controlbar'];
let mounted=false;
function show(){
 if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='request';
 document.body.classList.remove('bm-quotation-active','bm-verification-active','bm-packing-active','bm-workorder-active','bm-delivery-active');document.body.classList.add('bm-request-active');
 nav.querySelectorAll('.viewtab').forEach(b=>{const on=b.dataset.view==='lorry';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});   // 1C84: shown as Lorry Quotes › Quote records
 for(const id of OTHERS)$(id)?.classList.add('hide');
 try{if(window.BMLandView)window.BMLandView.hide();else{document.body.classList.remove('land-active');document.querySelector('.workspace.land-active')?.classList.remove('land-active');$('landDashboard')?.classList.remove('visible')}}catch(_){}
 try{window.BMPackingView&&window.BMPackingView.hide()}catch(_){}
 root.classList.remove('hide');
 load().then(()=>{if(!$('trApp').hidden&&mounted&&window.BMTripRequests.refresh)window.BMTripRequests.refresh();mounted=true;
  if(!$('qrApp').hidden&&window.BMQuoteRecords){if(!$('qrApp').dataset.on){$('qrApp').dataset.on='1';window.BMQuoteRecords.mount($('qrApp'))}else window.BMQuoteRecords.refresh()}}).catch(e=>{$('qrApp').innerHTML='<p style="padding:20px">'+String(e.message||e)+'</p>'});
 // 1D20: a page inside Quote records (a route, a supplier, a quotation) kept by the browser stays the page shown
 const at=(()=>{try{const h=history.state;return h&&h.qd==='records'?h:null}catch(_){return null}})();
 if(!at)try{window.scrollTo({top:0});}catch(_){}
 try{history.replaceState(at,'','#request');}catch(_){}
}
function hide(){root.classList.add('hide');document.body.classList.remove('bm-request-active');if(location.hash==='#request'){try{history.replaceState(null,'',location.pathname+location.search);}catch(_){}}}
document.addEventListener('click',e=>{const b=e.target.closest?.('.viewtab[data-view]');if(!b||!nav.contains(b))return;
 if(b.dataset.view==='request'){e.preventDefault();e.stopImmediatePropagation();show();}else hide();},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='request'){show();return;}hide();return prior.apply(this,arguments);};}
// 1C53: from a request straight to a new quote record on its route (the Quote records tab, the form filled in)
function tab(which){if(root.classList.contains('hide'))show();const b=root.querySelector(`[data-rq="${which}"]`);if(b&&b.getAttribute('aria-selected')!=='true'){b.hidden=false;b.click()}}
/* 1D21: an account without Quote Data does not get the page through a link or a job either (the menu hides it) */
function closed(){const t=nav.querySelector('.viewtab[data-view="lorry"]');if(!t||!t.classList.contains('bm-access-denied'))return false;
 try{toast('Your account cannot open Quote Data. An administrator can give the access in User Management.',5200)}catch(_){}return true}
function newQuoteRecord(prefill){if(closed())return;tab('records');load().then(()=>{const go=()=>window.BMQuoteRecords&&window.BMQuoteRecords.newFor?window.BMQuoteRecords.newFor(prefill):setTimeout(go,120);go();});try{window.scrollTo({top:0,behavior:'smooth'});}catch(_){}}
function openRequest(id){tab('requests');const go=(n=0)=>{if(window.BMTripRequests&&window.BMTripRequests.open&&window.BMTripRequests.open(id))return;if(n<25)setTimeout(()=>go(n+1),160);};go();}
window.addEventListener('hashchange',()=>{if(location.hash==='#request'&&!btn.hidden&&!btn.disabled)show()});   // 1C61: a pasted link works in an open page too
// 1C83: a job's lorry rate taken from a quote record → that record (Request › Quote records, its detail open)
function openQuoteRecord(id){if(closed())return;tab('records');load().then(()=>{const go=(n=0)=>{if(window.BMQuoteRecords&&window.BMQuoteRecords.open&&$('qrApp').dataset.on){window.BMQuoteRecords.open(id);return}if(n<25)setTimeout(()=>go(n+1),160)};go()});try{window.scrollTo({top:0,behavior:'smooth'})}catch(_){}}
/** 1C84 · Lorry Quotes › Quote records */
function records(){if(closed())return;tab('records');try{window.scrollTo({top:0})}catch(_){}}
/** 1D42 · the Compare tab (in the place of Lorry Quotes), and the lorry quotations of a job's route */
function inside(fn){load().then(()=>{const go=(n=0)=>{if(window.BMQuoteRecords&&window.BMQuoteRecords.compare&&$('qrApp').dataset.on)fn();else if(n<25)setTimeout(()=>go(n+1),160)};go()})}
function compare(){if(closed())return;try{localStorage.setItem('bm.qd.tab','records')}catch(_){}tab('records');inside(()=>window.BMQuoteRecords.compare())}
/** 1D45 (asked) · Local Quotes: the lorry prices, each on a line of its own */
function local(q){if(closed())return;try{localStorage.setItem('bm.qd.tab','records')}catch(_){}tab('records');inside(()=>window.BMQuoteRecords.local(q))}
function lorries(q){if(closed())return;tab('records');inside(()=>window.BMQuoteRecords.lorries(q))}
window.BMRequestView={show,hide,newQuoteRecord,openRequest,openQuoteRecord,records,compare,local,lorries};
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
if(location.hash==='#request')linkOnLoad(show);
})();
