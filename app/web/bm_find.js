/* 1C60 · Search — Ctrl K (⌘ K on a Mac), "/" or the Search button in the top bar.
   One box for the whole workspace: jobs (J-no., project, customer, route), work orders (WO no., supplier,
   project), deliveries (DL no., DO, plate, route), requests (trip no., customer, route) and the pages themselves,
   plus a few quick actions (new delivery, new work order, new trip, create quotation, light / dark).
   Every result opens through the page's own door (its menu tab and the same "open" the page uses), so it shows
   exactly what the page would show; a page the account may not open is not searched. Lists are read when the box
   opens (a copy younger than 15 s is reused). Nothing is sent anywhere else.
   1C71 · it reads the way the lists read (bm_smart_search.js), so a whole sentence finds it: "show me the approved jobs
   from subang to sibu last month", "work orders for sample freight in march", "deliveries to kuching yesterday",
   and a little Chinese and Malay. The name of a list says where to look (jobs, work orders, deliveries, requests, invoices /
   fee records); a route, dates and a status are matched as such; a word no record has is left out and said so. The fee
   records (Journey) are counted too — one line opens them in the Data table with the same search.
   1C95 · the lists the workspace has now: quote records, invoice reviews (AI Verification) and packing lists are found too;
   the Request page is no longer in the menu, so it is not offered as a page (an old request is still found by its number). */
(function(){
'use strict';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const SVG=p=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
const I={search:SVG('<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>'),
 plus:SVG('<path d="M12 5v14M5 12h14"/>'),moon:SVG('<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'),
 clock:SVG('<circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 2"/>'),cube:SVG('<path d="M12 3 4 7.5v9L12 21l8-4.5v-9z"/><path d="M4 7.5 12 12l8-4.5M12 12v9"/>')};
const IS_MAC=/Mac|iPhone|iPad/.test(navigator.platform||'');
const tabOf=v=>document.querySelector('#bmSideMenu .viewtabs > .viewtab[data-view="'+v+'"]');
const usable=t=>!!t&&!t.hidden&&!t.disabled&&!t.classList.contains('bm-access-denied');
const can=v=>usable(tabOf(v));
const icoOf=v=>tabOf(v)?.querySelector('.bm-nav-ico')?.innerHTML||I.search;
const colOf=v=>{try{return getComputedStyle(tabOf(v)).getPropertyValue('--nav').trim()}catch(_){return ''}};
const nameOf=t=>(t.querySelector('.bm-nav-text')?.textContent||t.getAttribute('aria-label')||t.dataset.view||'').trim();
const HINT={quotation:'Build, compare and approve jobs',verification:'Check supplier invoices against the job',request:'Trips',
 workorder:'Subcontract work orders',packing:'Packing lists, volume and 3D packing',delivery:'The lorry, its times and photos',lorry:'Quote records and lorry quotes, compared',journey:'The whole route, stage by stage',
 insights:'Costs by stage, supplier and project',table:'Every cost record',invoice:'Invoices read and matched',land:'Bring Excel files in',manage:'Fees and tax settings',master:'The master list'};
const route=(a,b)=>[a,b].filter(Boolean).join(' → ');
const day=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here, not the UTC day
const dmy=v=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(String(v||''));return m?`${m[3]}/${m[2]}/${m[1]}`:String(v||'')};   // 1D21
const isoDay=v=>{const s=String(v||'').trim();if(/^\d{4}-\d{2}-\d{2}/.test(s))return s.slice(0,10);const m=/^(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{4})$/.exec(s);return m?m[3]+'-'+m[2].padStart(2,'0')+'-'+m[1].padStart(2,'0'):''};
// the page a kind of record is on (quote records are a tab of Quote Data)
const tabFor=k=>k==='quote'||k==='asked'?'lorry':k;
const STATUS_WORD={Finalized:'Approved & locked','Manager Approved':'Approved','Manager Review':'In review'};
// 1D21: the stage of an invoice check in words, not in code; the vendors of a packing list are records now (they read "[object Object]")
const INV_WORD={USER_REVIEW:'Being prepared',MANAGER_REVIEW:'With the manager',COO_REVIEW:'With the manager',WITH_COO:'With the COO',COO_APPROVED:'Approved',RETURNED_USER:'Returned to the user',RETURNED_MANAGER:'Returned to the manager'};
const vendorNames=x=>(x.vendors||[]).map(v=>typeof v==='string'?v:(v&&(v.name||v.vendor))||'').filter(v=>v&&typeof v==='string');
const SOURCES=[
 {k:'quotation',label:'Jobs',url:'/api/quotation-board',arr:'quotations',
  map:x=>({id:x.id,title:x.quotationNumber||'Job',sub:[x.project,x.customer,route(x.origin,x.destination)].filter(Boolean).join(' · '),tag:STATUS_WORD[x.status]||x.status||'',own:x.project||'',
   hay:[x.quotationNumber,x.project,x.customer,x.origin,x.destination,x.status,x.createdBy].join(' '),at:x.updatedAt||'',
   rec:{origin:x.origin||'',destination:x.destination||'',date:day((x.meta&&x.meta.date)||x.createdAt||x.updatedAt),status:x.status||'Preparing',text:[x.quotationNumber,x.project,x.customer,x.origin,x.destination,STATUS_WORD[x.status]||x.status,x.createdBy]}})},
 {k:'workorder',label:'Work orders',url:'/api/quotation-workorders',arr:'orders',
  map:x=>({id:x.id,title:x.woNo||'Work order (draft)',sub:[x.supplier,(x.projects||[]).join(', '),x.firstLine].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.woNo,x.supplier,(x.projects||[]).join(' '),x.firstLine,x.status,x.vendorNo,x.requestor].join(' '),at:x.updatedAt||'',
   rec:{origin:x.origin||'',destination:x.destination||'',date:x.poDate||day(x.issuedAt||x.createdAt),text:[x.woNo,x.supplier,...(x.projects||[]),x.firstLine,x.status,x.vendorNo,x.requestor,x.source&&x.source.number,x.origin,x.destination,
     x.status==='Draft'?'to issue not issued':x.status==='Issued'&&!x.signed?'to sign unsigned not signed':'']}})},   // 1C71: "unsigned work orders"
 {k:'delivery',label:'Deliveries',url:'/api/deliveries',arr:'deliveries',
  map:x=>({id:x.id,title:x.no||'Delivery',sub:[route(x.from,x.to),x.plate,x.doNo,x.projectNo].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.no,x.from,x.to,x.plate,x.doNo,x.woNo,x.projectNo,x.haulier,x.type,x.status,x.tripLabel].join(' '),at:x.updatedAt||x.date||'',
   rec:{origin:x.from||'',destination:x.to||'',date:day(x.date||x.createdAt),text:[x.no,x.projectNo,x.doNo,x.woNo,x.tripLabel,x.from,x.to,x.plate,x.haulier,x.type,x.status]}})},
 {k:'lorry',label:'Lorry quotes',url:'/api/quotation-lorry-quotes',arr:'quotes',   // 1C77
  map:x=>({id:x.id,title:x.supplier||'Lorry quote',sub:[(x.lines||[]).slice(0,4).map(l=>l.vehicle).filter(Boolean).join(', '),x.validUntil?'valid until '+dmy(x.validUntil):''].filter(Boolean).join(' · '),tag:x.state==='expired'?'Expired':x.state==='soon'?'Ending soon':'',
   hay:[x.supplier,x.ref,x.contact,...(x.lines||[]).flatMap(l=>[l.vehicle,l.from,l.to,l.note])].join(' '),at:x.updatedAt||'',
   rec:{origin:'',destination:'',date:x.quoteDate||day(x.updatedAt),text:[x.supplier,x.ref,...(x.lines||[]).flatMap(l=>[l.vehicle,l.from,l.to])]}})},
 {k:'quote',tab:'lorry',label:'Quote records',url:'/api/quote-records',arr:'records',   // 1C95
  map:x=>({id:x.id,title:[x.recordNo||'Quote record',x.supplier].filter(Boolean).join(' · '),sub:[route(x.origin,x.destination),x.mode,x.quoteRef,x.validUntil?'valid until '+dmy(x.validUntil):''].filter(Boolean).join(' · '),tag:x.state&&x.state!=='Valid'?x.state:'',
   hay:[x.recordNo,x.supplier,x.quoteRef,x.origin,x.destination,x.project,x.mode,x.direction,x.notes,...(x.lines||[]).map(l=>l.type)].join(' '),at:x.updatedAt||'',
   rec:{origin:x.origin||'',destination:x.destination||'',date:x.quoteDate||day(x.createdAt),text:[x.recordNo,x.supplier,x.quoteRef,x.project,x.mode,x.direction,x.state,...(x.lines||[]).map(l=>l.type)]}})},
 {k:'asked',tab:'lorry',label:'Price requests',url:'/api/price-requests',arr:'requests',   // 1D31
  map:x=>({id:x.id,title:[x.no||'Price request',x.supplier||(x.answer&&x.answer.company)].filter(Boolean).join(' · '),sub:[route(x.origin,x.destination),x.loadWords].filter(Boolean).join(' · '),tag:{answered:'To approve',approved:'Approved',rejected:'Turned down',stopped:'Stopped',returned:'Sent back'}[x.status]||'Waiting',
   hay:[x.no,x.supplier,x.answer&&x.answer.company,x.origin,x.destination,x.project,x.loadWords,x.recordNo,'price request',...(x.fees||[]).map(l=>l.name)].join(' '),at:x.updatedAt||'',
   rec:{origin:x.origin||'',destination:x.destination||'',date:day(x.createdAt),text:[x.no,x.supplier,x.project,x.loadWords,...(x.fees||[]).map(l=>l.name)]}})},
 {k:'verification',label:'Invoice reviews',url:'/api/invoice-verification',arr:'records',   // 1C95
  map:x=>({id:x.id,title:x.invoiceRef||'Invoice review',sub:[x.supplier,x.quotationNumber,x.project].filter(Boolean).join(' · '),tag:INV_WORD[x.workflowStage]||x.workflowStage||'',
   hay:[x.invoiceRef,x.supplier,x.quotationNumber,x.project,INV_WORD[x.workflowStage]||x.workflowStage].join(' '),at:x.createdAt||'',
   rec:{origin:'',destination:'',date:isoDay(x.invoiceDate)||day(x.createdAt),text:[x.invoiceRef,x.supplier,x.quotationNumber,x.project,INV_WORD[x.workflowStage]||x.workflowStage]}})},
 {k:'packing',label:'Packing lists',url:'/api/quotation-board/packing-list/history',arr:'lists',   // 1C95
  map:x=>({id:x.id,title:x.label||'Packing list',sub:[(x.info||{}).project,(x.info||{}).customer,x.file,vendorNames(x).slice(0,3).join(', ')].filter(v=>v&&typeof v==='string').join(' · '),tag:'',
   hay:[x.label,x.file,x.find,...Object.values(x.info||{}).filter(v=>typeof v==='string'),...vendorNames(x)].join(' '),at:x.savedAt||'',
   rec:{origin:'',destination:'',date:day(x.savedAt),text:[x.label,x.file,x.find,...Object.values(x.info||{}).filter(v=>typeof v==='string'),...vendorNames(x)]}})},
 {k:'request',label:'Requests',url:'/api/quotation-trips',arr:'trips',
  map:x=>({id:x.id,title:x.tripNo||x.customer||'Trip request',sub:[x.tripNo?x.customer:'',route(x.origin,x.destination),x.project].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.tripNo,x.customer,x.origin,x.destination,x.project,x.status].join(' '),at:x.updatedAt||x.createdAt||'',
   rec:{origin:x.origin||'',destination:x.destination||'',date:x.date||day(x.createdAt),text:[x.tripNo,x.customer,x.origin,x.destination,x.project,x.quotationNumber,x.requestedBy,x.status,...(x.lorries||[]).map(l=>l.type)]}})}
];
const ACTIONS=[
 {id:'new-delivery',title:'New delivery',sub:'Start a delivery record — lorry, times and photos',view:'delivery',words:'new delivery add lorry photo',run:()=>window.BMDeliveryView&&window.BMDeliveryView.go({create:true})},
 {id:'compare',title:'Compare suppliers',sub:'Every supplier of one project, side by side',view:'lorry',words:'compare supplier project quotation cheapest lowest',run:()=>window.BMRequestView&&window.BMRequestView.compare()},
 {id:'new-wo',title:'New work order',sub:'A blank work order',view:'workorder',words:'new work order wo add subcontract',run:()=>{window.BMWorkOrderView&&window.BMWorkOrderView.show();clickWhen('#workOrderView [data-act="new"]')}},
 {id:'new-record',title:'New quote record',sub:'Keep a supplier’s quotation for a route — type it or drop the file',view:'lorry',words:'new quote record supplier quotation rate route add upload scan lorry haulier',run:()=>window.BMRequestView&&window.BMRequestView.newQuoteRecord()},
 {id:'check-invoice',title:'Check an invoice',sub:'Scan a supplier invoice against its job',view:'verification',words:'check verify scan invoice review new upload',run:()=>tabOf('verification')?.click()},
 {id:'new-quote',title:'Create job',sub:'Reuse a past one, a standard scenario or Excel',view:'quotation',words:'new create job quotation quote',run:()=>{tabOf('quotation')?.click();inQuotation(lib=>lib.create&&lib.create())}},
 {id:'planner',title:'Load planner (3D)',sub:'How the cargo fits on the lorry',view:'delivery',words:'load planner 3d lorry cargo pack fit',run:()=>{window.BMDeliveryView&&window.BMDeliveryView.show();clickWhen('#deliveryView [data-act="planner"]')}},
 {id:'users',title:'User Management',sub:'Accounts, module permissions and e-mail',view:null,only:()=>!!document.getElementById('bm-admin-link'),words:'user management accounts permission permissions module role access admin invite',run:()=>document.getElementById('bm-admin-link')?.click()},
 {id:'profile',title:'My Profile',sub:'Your name, department and password',view:null,only:()=>!!document.getElementById('bm-profile-link'),words:'my profile password account name',run:()=>document.getElementById('bm-profile-link')?.click()},
 {id:'theme',title:'Switch light / dark',sub:'The same as the top-bar button',view:null,words:'theme dark light mode night',run:()=>document.getElementById('bmThemeToggle')?.click(),icon:I.moon}
];
function clickWhen(sel,n){n=n||0;const el=[...document.querySelectorAll(sel)].find(x=>x.offsetParent!==null&&!x.disabled);if(el){el.click();return}if(n<40)setTimeout(()=>clickWhen(sel,n+1),150)}
function inQuotation(fn,n){n=n||0;try{const w=document.getElementById('quotationFrame')?.contentWindow;const lib=w&&w.BMQuotationLibrary;if(lib&&lib.open&&w.document.readyState==='complete'){fn(lib);return}}catch(_){}
 if(n<60)setTimeout(()=>inQuotation(fn,n+1),150)}
function inPacking(fn,n){n=n||0;const P=window.BMPackingPage;if(P&&P.openSaved&&P.state().history){fn(P);return}if(n<60)setTimeout(()=>inPacking(fn,n+1),150)}
function openRecord(k,id){
 if(k==='quotation'){tabOf('quotation')?.click();inQuotation(lib=>lib.open(id));return}
 if(k==='workorder'){window.BMWorkOrderView&&window.BMWorkOrderView.go({openWo:id});return}
 if(k==='delivery'){window.BMDeliveryView&&window.BMDeliveryView.go({id});return}
 if(k==='lorry'){window.BMLorryView&&window.BMLorryView.go({id});return}
 if(k==='asked'){window.BMLorryView&&window.BMLorryView.asked({id});return}
 if(k==='quote'){window.BMRequestView&&window.BMRequestView.openQuoteRecord(id);return}
 if(k==='verification'){window.BMNotify&&window.BMNotify.go('verification',id);return}
 if(k==='packing'){tabOf('packing')?.click();inPacking(P=>P.openSaved(id));return}
 if(k==='request'){tabOf('request')?.click();window.BMRequestView&&window.BMRequestView.openRequest(id)}
}

// ── data ─────────────────────────────────────────────────────────────────────────────────────────────────────
const cache={};let loadingAll=null;
async function fetchSource(s){
 const c=cache[s.k];if(c&&Date.now()-c.at<15000)return c.rows;
 try{const r=await fetch(s.url,{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json'}});if(!r.ok)throw 0;
  const j=await r.json();const rows=(j[s.arr]||[]).map(s.map);cache[s.k]={at:Date.now(),rows};return rows}
 catch(_){cache[s.k]={at:Date.now()-5000,rows:(c&&c.rows)||[],failed:true};return (c&&c.rows)||[]}
}
function loadAll(){if(!loadingAll)loadingAll=Promise.all(SOURCES.filter(s=>can(tabFor(s.k))).map(fetchSource)).finally(()=>{loadingAll=null;draw()});return loadingAll}
// a record saved anywhere makes the copies stale (Work Orders, Deliveries, Quotation and Request all save with POST)
const origFetch=window.fetch;
window.fetch=function(u,o){const p=origFetch.apply(this,arguments);try{const m=String((o&&o.method)||'GET').toUpperCase();if(m!=='GET'&&m!=='HEAD'&&/\/api\/(quotation-board|quotation-workorders|deliveries|quotation-trips|quote-records|quotation-lorry-quotes|price-requests|invoice-verification)/.test(String(u&&u.url||u)))
 p.then(()=>{for(const k in cache)cache[k].at=0}).catch(()=>{})}catch(_){}return p};

// ── recent ───────────────────────────────────────────────────────────────────────────────────────────────────
const RKEY='bm_find_recent_v1';
const recent=()=>{try{const v=JSON.parse(localStorage.getItem(RKEY)||'[]');return Array.isArray(v)?v.map(x=>x&&typeof x.title==='string'?{...x,title:x.title.replace(/^Q-(\d+)$/,(_,d)=>(d=>{const m=/^(\d{2})(\d{2})(\d{2})(\d{2,3})$/.exec(d);return m&&+m[1]>=20&&+m[2]>=1&&+m[2]<=12&&+m[3]>=1&&+m[3]<=31&&+m[4]>=1&&(m[4].length===2||+m[4]>=100)?'J'+m[1]+m[2]+m[3]+'-'+m[4]:'J-'+d})(d))}:x):[]}catch(_){return []}};   // 1C75: a job opened before is J-<n>
function remember(it){if(!it.k||!it.id)return;try{const r=recent().filter(x=>!(x.k===it.k&&x.id===it.id));r.unshift({k:it.k,id:it.id,title:it.title,sub:it.sub,tag:it.tag});localStorage.setItem(RKEY,JSON.stringify(r.slice(0,8)))}catch(_){}}

// ── search ───────────────────────────────────────────────────────────────────────────────────────────────────
const norm=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'');
function score(it,words,hay){
 const t=norm(it.title),own=norm(it.own);let sc=0;
 for(const w of words){if(!hay.includes(w))return -1;if(t===w)sc+=120;else if(own&&own===w)sc+=75;   // 1D21: a project number typed in full: its jobs first
  else if(t.startsWith(w))sc+=60;else if(t.includes(w))sc+=30;else sc+=8}
 return sc+(it.at?Math.min(10,Math.max(0,10-(Date.now()-Date.parse(it.at))/864e5/30)):0);
}
/* 1C71 · the query read like the lists read it: route, dates, status, the list's name, the words around it */
const todayIso=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
let LAST={q:null,P:null};
function understood(q){const SS=window.BMSmartSearch;if(!SS||!q.trim())return null;if(LAST.q===q)return LAST.P;
 const places=new Set();for(const s of SOURCES){for(const r of (cache[s.k]&&cache[s.k].rows)||[]){if(r.rec&&r.rec.origin)places.add(r.rec.origin);if(r.rec&&r.rec.destination)places.add(r.rec.destination)}}
 let P=null;try{P=SS.parse(q,{today:todayIso(),own:'all',places:[...places]})}catch(_){P=null}
 LAST={q,P};return P}
/* the fee records (Journey) that the same search finds — counted on the page itself, opened in the Data table */
function feeCount(q){try{if(typeof RECORDS==='undefined'||!Array.isArray(RECORDS)||!window.BMJourneySearch||typeof bmDetailSearch!=='function')return null;
 if(RECORDS.length>40000)return null;let n=0;for(const r of RECORDS)if(window.BMJourneySearch.test(r,q,bmDetailSearch))n++;return n}catch(_){return null}}
/* "Show all … in <list>": the list itself, its search box filled with the same words (the list reads them the same way) */
function openList(k,q){
 if(k==='quotation'){tabOf('quotation')?.click();inQuotation(lib=>lib.list&&lib.list(q));return}
 const host={workorder:'#workOrderView',delivery:'#deliveryView',request:'#requestView',lorry:'#lorryView',quote:'#requestView',asked:'#lorryView',packing:'#packingView',verification:null}[k];
 if(k==='verification'){tabOf(k)?.click();return}if(!host)return;
 if(k==='workorder'&&window.BMWorkOrderView)window.BMWorkOrderView.show();else if(k==='delivery'&&window.BMDeliveryView)window.BMDeliveryView.show();else if(k==='lorry'&&window.BMLorryView)window.BMLorryView.show();else if(k==='asked'&&window.BMLorryView)window.BMLorryView.asked();else if(k==='quote'&&window.BMRequestView)window.BMRequestView.records();else tabOf(k)?.click();
 const fill=n=>{const i=[...document.querySelectorAll(host+' input[type="search"]')].find(x=>x.offsetParent!==null&&!x.closest('[role="dialog"]'));if(!i){if(n<40)setTimeout(()=>fill(n+1),150);return}
  i.value=q;i.dispatchEvent(new Event('input',{bubbles:true}))};fill(0)}
function openFees(q){const v=tabOf('table')||tabOf('journey');if(!v)return;const k=v.dataset.view;if(!v.classList.contains('active'))v.click();
 const go=(n)=>{const i=document.getElementById('search');if(!i){if(n<20)setTimeout(()=>go(n+1),150);return}i.value=q;i.dispatchEvent(new Event('input',{bubbles:true}))};setTimeout(()=>go(0),k==='table'?250:150)}
function results(q,again){
 const words=norm(q).split(/[\s,]+/).filter(Boolean);const groups=[];
 const pages=[...document.querySelectorAll('#bmSideMenu .viewtabs > .viewtab[data-view]')].filter(usable).filter(t=>t.dataset.view!=='supplier'&&t.dataset.view!=='request')   // 1C95: neither is in the menu
  .map(t=>({kind:'page',k:t.dataset.view,id:t.dataset.view,title:nameOf(t),sub:HINT[t.dataset.view]||'',view:t.dataset.view}));
 const acts=ACTIONS.filter(a=>(!a.view||can(a.view))&&(!a.only||a.only())).map(a=>({kind:'action',id:a.id,title:a.title,sub:a.sub,view:a.view,icon:a.icon||I.plus,run:a.run,words:a.words}));
 if(!words.length){
  const r=recent().filter(x=>can(tabFor(x.k)));if(r.length)groups.push(['Recent',r.map(x=>({kind:'record',...x,recent:true}))]);
  groups.push(['Quick actions',acts.slice(0,6)]);groups.push(['Pages',pages]);return groups}
 const pick=(list,hayOf,n)=>list.map(it=>({it,s:score(it,words,norm(hayOf(it)))})).filter(x=>x.s>=0).sort((a,b)=>b.s-a.s).slice(0,n).map(x=>x.it);
 const pg=pick(pages,p=>p.title+' '+p.sub+' '+p.k,4);const ac=pick(acts,a=>a.title+' '+a.words,3);
 const recs=[];
 const SS=window.BMSmartSearch;let P=understood(q);
 const smart=!!(SS&&P&&(P.route||P.period||P.status||P.kinds.length||P.terms.join(' ').toLowerCase()!==q.trim().replace(/\s+/g,' ').toLowerCase()));
 if(smart){
  // where to look: the lists named ("jobs", "work orders" …), else every list the account may open
  const want=P.kinds.length?new Set(P.kinds):null;if(want&&want.has('fees')&&/\binvoices?\b/i.test(q))want.add('verification');   // 1C95: an invoice is a review too
  const srcs=SOURCES.filter(s=>can(tabFor(s.k))&&(!want||want.has(s.k)));
  const rowsOf=s=>((cache[s.k]&&cache[s.k].rows)||[]).filter(r=>r.rec);
  const hitAll=PP=>srcs.map(s=>[s,rowsOf(s).filter(r=>SS.test(r.rec,PP,{ignoreStatus:s.k!=='quotation'}))]);
  let found=hitAll(P);
  if(!found.some(([,h])=>h.length)&&(P.terms.length||P.route)){const R=SS.relax(P,srcs.flatMap(s=>rowsOf(s).map(r=>r.rec)));if(R){P=R;LAST.P=R;found=hitAll(P)}}
  const tw=P.terms.map(norm);
  const rank=r=>(tw.length?Math.max(0,score(r,tw,norm(r.hay))):0)+(r.at?Math.min(10,Math.max(0,10-(Date.now()-Date.parse(r.at))/864e5/30)):0);
  for(const [s,h] of found){if(!h.length)continue;const top=h.map(r=>({kind:'record',k:s.k,...r,_s:rank(r)})).sort((a,b)=>b._s-a._s);
   const more=h.length>6?[{kind:'action',id:'all-'+s.k,title:`Show all ${h.length} in ${s.label}`,sub:s.k==='verification'?'All invoice reviews, on AI Verification':'The list itself, with this search',view:tabFor(s.k),icon:icoOf(tabFor(s.k)),run:()=>openList(s.k,q)}]:[];
   recs.push([s.label+(h.length>6?` · ${h.length}`:''),[...top.slice(0,6),...more],top[0]._s])}
  recs.sort((a,b)=>b[2]-a[2]);
  if(!want||want.has('fees')){const n=(can('table')||can('journey'))?feeCount(q):null;
   if(n)recs.push(['Fee records',[{kind:'action',id:'fees',title:`${n} fee record${n===1?'':'s'}`,sub:'Open them in the Data table — the same search',view:can('table')?'table':'journey',icon:icoOf(can('table')?'table':'journey'),run:()=>openFees(q)}],0])}
  for(const g of recs)groups.push([g[0],g[1]]);
  const named=[...new Set([...(want||[])].map(tabFor))].map(k=>pages.find(p=>p.k===k)).filter(Boolean);
  if(named.length&&!recs.length)groups.push(['Pages',named]);
  else if(pg.length)groups.push(['Pages',pg]);
  groups.understood=P;return groups}
 for(const s of SOURCES){if(!can(tabFor(s.k)))continue;const rows=(cache[s.k]&&cache[s.k].rows)||[];
  const hits=pick(rows.map(r=>({kind:'record',k:s.k,...r})),r=>r.hay,6);if(hits.length)recs.push([s.label,hits,hits[0]._s])}
 // the group whose best hit is best comes first; a number typed in full puts its record on top
 recs.forEach(g=>g[2]=score(g[1][0],words,norm(g[1][0].hay)));recs.sort((a,b)=>b[2]-a[2]);
 for(const g of recs)groups.push([g[0],g[1]]);
 if(!recs.length&&words.length){const n=(can('table')||can('journey'))?feeCount(q):null;   // 1C71: no list has it — the fee records may
  if(n)groups.push(['Fee records',[{kind:'action',id:'fees',title:`${n} fee record${n===1?'':'s'}`,sub:'Open them in the Data table — the same search',view:can('table')?'table':'journey',icon:icoOf(can('table')?'table':'journey'),run:()=>openFees(q)}]]);
  else if(!again&&!pg.length&&!ac.length&&SS&&SS.mend){   // 1D29: nothing anywhere: a word typed wrong ("jakata", "PB950") is read as the one it stands nearest to
   const M=P?SS.mend(P,SOURCES.filter(s=>can(tabFor(s.k))).flatMap(s=>((cache[s.k]&&cache[s.k].rows)||[]).map(r=>r.rec).filter(Boolean))):null;
   if(M){const G=results(M.text,true);if(G.length){G.understood={...(G.understood||{kinds:[],parts:[],terms:M.terms}),mended:M.mended};return G}}}}
 if(!groups.length&&!pg.length&&words.length&&SS&&SS.nearWord){const near=pages.filter(p=>{const T=norm(p.title).split(/[^a-z0-9]+/);return words.every(w=>T.some(t=>SS.nearWord(w,t)))});if(near.length)groups.push(['Pages',near.slice(0,4)])}   // 1D29: "wrk order"
 if(pg.length)groups.push(['Pages',pg]);if(ac.length)groups.push(['Actions',ac]);
 return groups;
}

// ── the box ──────────────────────────────────────────────────────────────────────────────────────────────────
let wrap=null,input=null,list=null,flat=[],sel=0,lastFocus=null,btn=null;
function mark(text,words){let h=esc(text);for(const w of words.filter(x=>x.length>1).sort((a,b)=>b.length-a.length)){const re=new RegExp('('+w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','ig');h=h.replace(/(<[^>]*>)|([^<]+)/g,(m,tag,txt)=>tag?tag:txt.replace(re,'<mark>$1</mark>'))}return h}
function draw(){
 if(!wrap)return;const q=input.value;let words=norm(q).split(/[\s,]+/).filter(Boolean);
 const groups=results(q);flat=[];let html='';
 const P=groups.understood;if(P){words=P.terms.map(norm);   // 1C71: what was understood, as the lists say it
  const KIND={quotation:'Jobs',workorder:'Work orders',delivery:'Deliveries',lorry:'Lorry quotes',request:'Requests',fees:'Fee records',quote:'Quote records',asked:'Price requests',verification:'Invoice reviews',packing:'Packing lists'};
  const bits=[...(P.kinds||[]).map(k=>['In',KIND[k]||k]),...P.parts.filter(x=>x.kind!=='words').map(x=>[x.kind==='route'?'Route':x.kind==='period'?'Dates':x.kind==='status'?'Status':x.kind,x.label]),...(P.terms.length?[['Words',P.terms.join(' ')]]:[])];
  if(bits.length||(P.ignored||[]).length||(P.mended||[]).length)html+='<div class="bmf-understood" role="status"><span>Searching</span>'+bits.map(([k,v])=>'<span class="bmf-uc"><b>'+esc(k)+'</b>'+esc(v)+'</span>').join('')+((P.ignored||[]).length?'<span class="bmf-ign">Left out: <b>'+esc(P.ignored.join(', '))+'</b></span>':'')+((P.mended||[]).length?'<span class="bmf-ign">'+window.BMSmartSearch.mendedWords(P)+'</span>':'')+'</div>'}
 for(const [label,items] of groups){if(!items.length)continue;
  html+='<div class="bmf-group" role="group" aria-label="'+esc(label)+'"><p class="bmf-gl">'+esc(label)+'</p>';
  for(const it of items){const i=flat.length;flat.push(it);
   const v=it.kind==='page'?it.view:it.kind==='record'?tabFor(it.k):it.view;const c=v?colOf(v):'';
   const ico=it.kind==='action'?it.icon:icoOf(v);
   html+='<div class="bmf-item" role="option" id="bmf-o'+i+'" data-i="'+i+'" aria-selected="false"'+(c?' style="--c:'+esc(c)+'"':'')+'>'
    +'<span class="bmf-ico">'+ico+'</span><span class="bmf-t"><b>'+mark(it.title,words)+'</b>'+(it.sub?'<small>'+mark(it.sub,words)+'</small>':'')+'</span>'
    +(it.tag?'<em class="bmf-tag">'+esc(it.tag)+'</em>':'')+(it.recent?'<span class="bmf-r" aria-hidden="true">'+I.clock+'</span>':'')
    +'<span class="bmf-go" aria-hidden="true">'+(it.kind==='action'?'Run':'Open')+' ↵</span></div>'}
  html+='</div>'}
 const busy=!!loadingAll,failed=SOURCES.filter(s=>can(tabFor(s.k))&&cache[s.k]&&cache[s.k].failed).map(s=>s.label.toLowerCase());
 if(!flat.length)html+='<div class="bmf-empty">'+(busy?'<span class="bmf-spin" aria-hidden="true"></span>Looking…':'<b>Nothing found for “'+esc(q)+'”</b><span>Try a number (J-12, QR-0007, WO26-0003, DL2612-004), an invoice no., a project, a customer, a supplier, a plate or a place — or say it: “jobs from subang to sibu last month”.</span>')+'</div>';
 list.innerHTML=html;sel=Math.min(sel,Math.max(0,flat.length-1));select(sel,false);
 const st=wrap.querySelector('.bmf-status');st.textContent=busy?'Reading the lists…':failed.length?'Could not read '+failed.join(', '):'';
}
function select(i,scroll){
 const items=list.querySelectorAll('.bmf-item');items.forEach(e=>e.setAttribute('aria-selected','false'));
 const el=items[i];if(!el){input.removeAttribute('aria-activedescendant');return}
 el.setAttribute('aria-selected','true');input.setAttribute('aria-activedescendant',el.id);if(scroll!==false)el.scrollIntoView({block:'nearest'});
}
function run(i){
 const it=flat[i];if(!it)return;close(true);
 if(it.kind==='page'){const t=tabOf(it.view);if(t&&!t.classList.contains('active'))t.click()}
 else if(it.kind==='action'){it.run()}
 else{remember(it);openRecord(it.k,it.id)}
}
function open(){
 if(wrap){input.focus();input.select();return}
 lastFocus=document.activeElement;
 wrap=document.createElement('div');wrap.className='bmf-wrap';
 wrap.innerHTML='<div class="bmf-box" role="dialog" aria-modal="true" aria-label="Search the workspace"><label class="bmf-in"><span class="bmf-lens">'+I.search+'</span>'
  +'<input type="search" role="combobox" aria-expanded="true" aria-controls="bmfList" aria-autocomplete="list" autocomplete="off" spellcheck="false" placeholder="Search anything — “jobs from subang to sibu last month”, WO26-0003, a plate…">'
  +'<button type="button" class="bmf-esc" aria-label="Close">Esc</button></label><div class="bmf-list" id="bmfList" role="listbox" aria-label="Results"></div>'
  +'<div class="bmf-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>'+(IS_MAC?'⌘':'Ctrl')+'</kbd><kbd>K</kbd> from any page</span><span class="bmf-status" role="status"></span></div></div>';
 document.body.append(wrap);document.body.classList.add('bmf-locked');
 input=wrap.querySelector('input');list=wrap.querySelector('.bmf-list');
 input.addEventListener('input',()=>{sel=0;draw()});
 input.addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!flat.length)return;sel=(sel+(e.key==='ArrowDown'?1:-1)+flat.length)%flat.length;select(sel)}
  else if(e.key==='Home'&&e.ctrlKey){e.preventDefault();sel=0;select(0)}
  else if(e.key==='End'&&e.ctrlKey){e.preventDefault();sel=flat.length-1;select(sel)}
  else if(e.key==='Enter'){e.preventDefault();run(sel)}
  else if(e.key==='Escape'){e.preventDefault();if(input.value){input.value='';sel=0;draw()}else close()}
  else if(e.key==='Tab'){e.preventDefault()}});
 list.addEventListener('mousemove',e=>{const it=e.target.closest('.bmf-item');if(it&&+it.dataset.i!==sel){sel=+it.dataset.i;select(sel,false)}});
 list.addEventListener('click',e=>{const it=e.target.closest('.bmf-item');if(it)run(+it.dataset.i)});
 wrap.addEventListener('mousedown',e=>{if(e.target===wrap)close()});
 wrap.querySelector('.bmf-esc').addEventListener('click',()=>close());
 requestAnimationFrame(()=>wrap&&wrap.classList.add('on'));
 draw();loadAll();input.focus();
}
function close(keepFocus){
 if(!wrap)return;wrap.remove();wrap=null;input=null;list=null;flat=[];document.body.classList.remove('bmf-locked');
 if(!keepFocus&&lastFocus&&document.contains(lastFocus))try{lastFocus.focus({preventScroll:true})}catch(_){}
}
// another dialog on screen (a drawer that slid away does not count)
const modalOpen=()=>[...document.querySelectorAll('[aria-modal="true"],dialog[open]')].some(m=>{if(m.hidden||m.closest('[hidden],.hide'))return false;const c=getComputedStyle(m);if(c.display==='none'||c.visibility==='hidden'||+c.opacity===0)return false;
 const r=m.getBoundingClientRect();return r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight});
const typing=t=>t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&String(e.key).toLowerCase()==='k'){e.preventDefault();wrap?close():open();return}
 if(e.key==='/'&&!wrap&&!typing(e.target)&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!modalOpen()){e.preventDefault();open()}
});
// the button in the top bar
function mount(n){
 n=n||0;const theme=document.getElementById('bmThemeToggle');if(!theme){if(n<40)setTimeout(()=>mount(n+1),250);return}
 if(document.getElementById('bmFindBtn'))return;
 btn=document.createElement('button');btn.type='button';btn.id='bmFindBtn';btn.className='bmf-btn';btn.setAttribute('aria-label','Search the workspace ('+(IS_MAC?'⌘':'Ctrl')+' K)');btn.setAttribute('aria-haspopup','dialog');
 btn.title='Search jobs, quotes, invoices, work orders, packing lists and deliveries — '+(IS_MAC?'⌘':'Ctrl')+' K or /';
 btn.innerHTML=I.search+'<span class="bmf-lab">Search</span><kbd class="bmf-k">'+(IS_MAC?'⌘':'Ctrl')+' K</kbd>';
 const bar=theme.parentNode;bar.insertBefore(btn,bar.firstChild);btn.addEventListener('click',open);
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>mount());else mount();
window.BMFind={open,close,_results:results,_cache:cache};
})();
