/* BoilerMech 1C36 — Request · Trips (left navigation › Workspace › Request, under Quotation).
   1 Trip       the engineer writes customer, from, to, validity date and the lorries (20T 40ft × 1, 10T 24ft × 1 …)
   2 Reuse      earlier trips and quotations of the same customer / route are offered first
   3 Rates      the suppliers' quotations are read and every requested lorry gets the fitting rate
                (same length, enough tonnes, closest size, then the lowest price) — with the other choices in a list
   4 History    price history of the same route + lorry type, one supplier at a time
   → Create quotation: a normal quotation with the Transport rows and the suppliers' rates filled in.
   A supplier quotation already used in another quotation (same file or same quotation number) is refused.
   Styles: trip_requests.css (scoped to .tr-app). Needs bm_lorry.js, bm_history_chart.js, quote_aligner.js, quote_doc_parser.js. */
(function(){
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rm=v=>v==null||!isFinite(v)?'—':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const uuid=()=>crypto.randomUUID?crypto.randomUUID():'10000000-1000-4000-8000-100000000000'.replace(/[018]/g,c=>(c^crypto.getRandomValues(new Uint8Array(1))[0]&15>>c/4).toString(16));
const today=()=>{const d=new Date();return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)};
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmtDate=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MONTHS[+m[2]-1]} ${m[1]}`:'—'};
const localDay=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here — the kept time is UTC, so before 8 am it was yesterday
const daysLeft=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');if(!m)return null;const t=Date.UTC(+m[1],+m[2]-1,+m[3]);const n=new Date();return Math.round((t-Date.UTC(n.getFullYear(),n.getMonth(),n.getDate()))/864e5)};
const L=()=>window.BMLorry;
const vIcon=sp=>sp&&(sp.kind==='crane'||sp.kind==='hiab'||sp.kind==='forklift')?I.crane:sp&&sp.kind==='container'?I.box:I.truck;
const I={
 plus:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
 truck:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h11v10H3zM14 9h4l3 3v4h-7"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/></svg>',
 swap:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 up:'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>',
 search:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
 back:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18 9 12l6-6"/></svg>',
 check:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5 10 17l9-10"/></svg>',
 warn:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20L12 3zM12 10v4M12 17h.01"/></svg>',
 ban:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="m5.6 5.6 12.8 12.8"/></svg>',
 file:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M14 3H6v18h12V7l-4-4z"/><path d="M14 3v4h4"/></svg>',
 open:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/></svg>',
 copy:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>',
 crane:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 21h8M7 21V4l12 3M7 4l-3 4h3M19 7v6M17.5 13h3l-1.5 3z"/></svg>',
 box:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="3" y="7" width="18" height="10" rx="1"/><path d="M7 7v10M11 7v10M15 7v10M19 7v10"/></svg>',
 spark:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/></svg>'
};
let host=null,S=null;
const blankTrip=()=>({id:'',customer:'',project:'',origin:'Boilermech, Subang',destination:'',validFrom:'',validUntil:'',lorries:[{type:'',qty:1}],trips:1,notes:'',originGeo:null,destinationGeo:null,route:null});
const P=()=>window.BMPlaces;
const km=t=>t&&t.route&&t.route.km!=null&&P()?P().fmtKm(t.route.km):'';
function reset(){S={trips:[],loaded:false,filter:'all',sort:'recent',q:'',trip:null,form:blankTrip(),step:1,similar:null,quotes:[],picks:{},histTab:0,hist:{},band:false,busy:'',mobileDetail:false,aiOn:null}}

async function api(path,opt={}){
  const o={cache:'no-store',credentials:'same-origin',...opt};
  if(o.body&&typeof o.body!=='string'&&!(o.body instanceof Blob)&&!(o.body instanceof ArrayBuffer)){o.body=JSON.stringify(o.body);o.headers={'Content-Type':'application/json',...(o.headers||{})}}
  const r=await fetch(path,o);let d={};try{d=await r.json()}catch(_){}
  if(!r.ok){const e=new Error(d.error||('Request failed ('+r.status+')'));e.status=r.status;e.data=d;throw e}
  return d;
}
function toast(msg,kind=''){let t=host.querySelector('.tr-toast');if(!t){t=document.createElement('div');t.className='tr-toast';t.setAttribute('role','status');host.append(t)}
  t.className='tr-toast on '+kind;t.innerHTML=msg;clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),kind==='bad'?7000:4200)}
const me=()=>window.BM_CURRENT_USER||{};
const canEdit=()=>{const u=me();return u.role==='admin'||u.role==='coo'||(u.permissions&&(u.permissions.quotedata==='edit'||u.permissions.quotation==='edit'))||!u.permissions};

/* ───────── page ───────── */
function mount(el){host=el;reset();el.innerHTML='';el.classList.add('tr-app');bind();render();refresh()}
async function refresh(){
  S.qrcmp={};   // 1C53: quote records may have changed (another tab, a new record) — compare again when shown
  try{const d=await api('/api/quotation-trips');S.trips=d.trips||[];S.loaded=true}catch(e){S.loaded=true;S.loadError=e.message}
  loadChains();
  if(!S.qlib)api('/api/quotation-board/templates').then(d=>{S.qlib=(d.templates||d.quotations||[]).map(x=>({customer:x.customer,project:x.project,origin:x.origin,destination:x.destination,vehicles:(x.equipment||[]).filter(e=>L().parse(e).known&&!/^\d+(GP|HC|OT|FR|RF|TK)/.test(e))}))}).catch(()=>{S.qlib=[]});
  if(S.trip){const t=S.trips.find(x=>x.id===S.trip.id);if(t)S.trip=t}
  render();
}
function counts(){const t=S.trips;const month=today().slice(0,7);
  return {open:t.filter(x=>!x.quotationId).length,quoted:t.filter(x=>x.quotationId).length,month:t.filter(x=>localDay(x.createdAt||x.date).slice(0,7)===month).length,expiring:t.filter(x=>{const d=daysLeft(x.validUntil);return d!=null&&d>=0&&d<=7}).length}}
function render(){
  const c=counts();
  const tst=host.querySelector('.tr-toast');   // 1C43: a message shown just before the page is redrawn stays on screen
  host.innerHTML=`
  <header class="tr-hero">
    <!-- 1C69: the title and New trip on one line, the numbers on the line under it (the text was squeezed to one word a line) -->
    <div class="tr-hero-head">
      <div class="tr-hero-text"><div class="tr-eyebrow">${I.truck}<span>Workspace · Request</span></div>
        <h1>Transport <em>requests</em></h1>
        <p>Someone asks for a lorry. Answer it with a job — each request then shows how far it has got.</p></div>
      <button type="button" class="tr-btn primary lg" data-act="new" ${canEdit()?'':'disabled title="Job edit access required"'}>${I.plus}<span>New trip</span></button>
    </div>
    <div class="tr-kpis">
      <div class="tr-kpi"><b>${c.open}</b><span>Waiting for a job</span></div>
      <div class="tr-kpi"><b>${c.quoted}</b><span>Job made</span></div>${S.chains?`<div class="tr-kpi"><b>${Object.values(S.chains).filter(x=>x.stage==='Approved').length}</b><span>Approved · no work order yet</span></div>`:''}
      <div class="tr-kpi ${c.expiring?'warn':''}"><b>${c.expiring}</b><span>Validity ends ≤ 7 days</span></div>
    </div>
  </header>
  <!-- 1C67: the 5-step legend is gone: each request's own chain ("Where this request is") shows the steps -->
  <div class="tr-body ${S.mobileDetail?'detail-open':''}">
    <aside class="tr-list" aria-label="Trips">${listHtml()}</aside>
    <section class="tr-detail" aria-live="polite">${detailHtml()}</section>
  </div>`;
  if(tst)host.append(tst);
  wire();attachPlaces();attachJobs();
  if(S.step===4&&S.trip)drawHistory();
}
// 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last month" …
const tripRec=x=>({origin:x.origin||'',destination:x.destination||'',date:x.date||localDay(x.createdAt),
  text:[x.tripNo,x.customer,x.origin,x.destination,x.project,x.quotationNumber,x.requestedBy,x.notes,...(x.lorries||[]).map(l=>l.type)]});
let SSR={P:null,back:0};
function visibleTrips(){
  const q=S.q.trim().toLowerCase();
  let t=S.filter==='open'?S.trips.filter(x=>!x.quotationId):S.filter==='quoted'?S.trips.filter(x=>x.quotationId):S.trips.slice();
  SSR={P:null,back:0};
  if(q&&window.BMSmartSearch){const r=window.BMSmartSearch.filter(t,S.q,tripRec,{own:'request'});t=r.rows;SSR={P:r.P,back:r.back}}
  else if(q)t=t.filter(x=>[x.tripNo,x.customer,x.origin,x.destination,x.project,x.quotationNumber,...(x.lorries||[]).map(l=>l.type)].join(' ').toLowerCase().includes(q));
  if(S.sort==='validity')t.sort((a,b)=>String(a.validUntil||'9999').localeCompare(String(b.validUntil||'9999')));
  else if(S.sort==='customer')t.sort((a,b)=>String(a.customer).localeCompare(String(b.customer)));
  return t}
// 1C44: the trips as a CSV for Excel — the ones the list shows (its filter, search and order), one row each
const csvCell=v=>{v=String(v??'');if(/^[=+\-@\t\r]/.test(v)&&!/^[-+]?\d[\d,]*(\.\d+)?$/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"'};
function exportCsv(){
  if(!S.loaded){toast('The trips are still loading','bad');return false}
  const t=visibleTrips();if(!t.length){toast('No trip to export','bad');return false}
  const head=['Trip No.','Date','Customer','Project','From','To','Road km','Vehicles','Valid from','Valid until','Job','Status','Requested by','Notes'];
  const rows=t.map(x=>[x.tripNo||'',x.date||localDay(x.createdAt),x.customer||'',x.project||'',x.origin||'',x.destination||'',
    x.route&&x.route.km!=null?Number(x.route.km).toFixed(1):'',(x.lorries||[]).map(l=>l.type+(l.qty>1?' x'+l.qty:'')).join('; '),x.validFrom||'',x.validUntil||'',x.quotationNumber||'',
    x.quotationId?'Quoted':'Waiting for a job',x.requestedBy||'',x.notes||'']);
  const csv='\ufeff'+[head,...rows].map(r=>r.map(csvCell).join(',')).join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  a.download='trips_'+today()+'.csv';document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1500);
  toast(`${I.check} ${t.length} trip${t.length===1?'':'s'} exported`,'good');return true}
// 1C49: what this page shows, for the chat (Ollie) — the trip being looked at or typed, or the list as filtered
function context(){
  const t=S.trip||(S.form&&(S.form.customer||S.form.destination)?S.form:null);
  if(t){const km=t.route&&t.route.km!=null?Math.round(Number(t.route.km)*10)/10:null;
    return {label:'Trip '+(t.tripNo||'(new)')+(t.destination?' · '+t.destination:''),facts:{page:'Request · Trips',trip:{
      tripNo:t.tripNo||null,saved:!!t.id,customer:t.customer||'',project:t.project||'',from:t.origin||'',to:t.destination||'',roadKm:km,
      vehicles:(t.lorries||[]).filter(l=>l.type).map(l=>({type:l.type,qty:l.qty||1})),validUntil:t.validUntil||'',notes:String(t.notes||'').slice(0,400),
      quotation:t.quotationId?{number:t.quotationNumber||'',ref:'quote:'+t.quotationId}:null,requestedBy:t.requestedBy||'',step:S.step,
      supplierQuotationsRead:(S.quotes||[]).filter(q=>q.state==='ready').map(q=>({file:String(q.name||'').slice(0,80),supplier:q.supplier||'',quotationRef:q.ref||'',
        offers:(q.offers||[]).slice(0,12).map(o=>({line:String(o.text||'').replace(/\s+/g,' ').slice(0,120),rate:o.rate,extra:!!o.extra}))})).slice(0,6),
      similarTrips:Array.isArray(S.similar)?S.similar.slice(0,5).map(x=>({tripNo:x.tripNo,customer:x.customer,to:x.destination,quotation:x.quotationNumber||''})):null}}}}
  const v=visibleTrips();
  return {label:'Request · trips list',facts:{page:'Request · Trips',list:{loaded:S.loaded,shown:v.length,filter:S.filter,sort:S.sort,search:S.q,
    counts:{all:S.trips.length,waitingForQuotation:S.trips.filter(x=>!x.quotationId).length,quoted:S.trips.filter(x=>x.quotationId).length},
    trips:v.slice(0,25).map(x=>({tripNo:x.tripNo,customer:x.customer,from:x.origin,to:x.destination,roadKm:x.route&&x.route.km!=null?Math.round(x.route.km*10)/10:null,
      vehicles:(x.lorries||[]).map(l=>l.type+(l.qty>1?' x'+l.qty:'')).join(', '),validUntil:x.validUntil||'',quotation:x.quotationNumber||''}))}}}}
function listHtml(){
  const q=S.q.trim().toLowerCase();
  const open=S.trips.filter(x=>!x.quotationId),quoted=S.trips.filter(x=>x.quotationId);
  const t=visibleTrips();
  const seg=(k,label,n)=>`<button type="button" class="tr-seg-btn ${S.filter===k?'on':''}" data-filter="${k}" aria-pressed="${S.filter===k}">${label}<span>${n}</span></button>`;
  const sortBtn=(k,label)=>`<button type="button" class="${(S.sort||'recent')===k?'on':''}" data-sort="${k}">${label}</button>`;
  let h=`<div class="tr-list-panel">
    <div class="tr-list-title"><div><h3>Trips</h3><small>${S.trips.length} request${S.trips.length===1?'':'s'} · ${open.length} open</small></div>
      <div class="tr-sort" role="group" aria-label="Sort">${sortBtn('recent','Recent')}${sortBtn('validity','Validity')}${sortBtn('customer','A–Z')}</div></div>
    <label class="tr-search">${I.search}<input type="search" placeholder="Customer, T-no., or “subang to sibu”…" value="${esc(S.q)}" data-search aria-label="Search trips" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important">${S.q?`<button type="button" class="tr-search-x" data-act="clearsearch" aria-label="Clear search">${I.x}</button>`:''}</label>
    ${window.BMSmartSearch&&SSR.P?window.BMSmartSearch.chips(SSR.P,SSR.back):''}
    <div class="tr-seg" role="group" aria-label="Show">${seg('all','All',S.trips.length)}${seg('open','Open',open.length)}${seg('quoted','Quoted',quoted.length)}</div>
    <div class="tr-cards">`;
  if(!S.loaded)h+='<div class="tr-skel"></div><div class="tr-skel"></div><div class="tr-skel"></div>';
  else if(S.loadError)h+=`<div class="tr-empty-list bad">${I.warn}<span>${esc(S.loadError)}</span></div>`;
  else if(!t.length)h+=S.trips.length?`<div class="tr-empty-list">${I.search}<b>No trip matches</b><span>Try another word, or show all trips.</span></div>`
    :`<div class="tr-empty-list">${I.truck}<b>No trips yet</b><span>Request the first trip — customer, from, to, validity and the vehicles.</span>${canEdit()?`<button type="button" class="tr-btn primary sm" data-act="new">${I.plus}<span>New trip</span></button>`:''}</div>`;
  let lastGroup='';
  for(const x of t){
    const d=daysLeft(x.validUntil);const tone=x.quotationId?'done':d!=null&&d<0?'bad':d!=null&&d<=7?'warn':'open';
    if(!q&&(S.sort||'recent')==='recent'){const age=Math.floor((Date.now()-Date.parse(x.createdAt||x.updatedAt||0))/864e5);const g=age<1?'Today':age<7?'This week':age<31?'This month':'Earlier';
      if(g!==lastGroup){h+=`<div class="tr-group">${g}</div>`;lastGroup=g}}
    const ls=x.lorries||[];
    h+=`<button type="button" class="tr-card tone-${tone} ${S.trip&&S.trip.id===x.id?'on':''}" data-trip="${esc(x.id)}" aria-current="${S.trip&&S.trip.id===x.id}">
      <div class="tr-card-top"><span class="tr-no">${esc(x.tripNo||'')}</span>${window.BMReview?BMReview.badge(x):''}${statusChip(x)}</div>
      <b class="tr-card-cust">${esc(x.customer)}</b>${chainDots(x)}
      <div class="tr-card-route"><i class="dot a"></i><span title="${esc(x.origin)}">${esc(x.origin)}</span><i class="line"></i><i class="dot b"></i><span title="${esc(x.destination)}">${esc(x.destination)}</span>${km(x)?`<em class="tr-km" title="Road distance">${km(x)}</em>`:''}</div>
      <div class="tr-card-foot"><div class="tr-pills">${ls.slice(0,3).map(l=>`<span class="tr-pill">${vIcon(L().parse(l.type)).replace(/width="18" height="18"/,'width="12" height="12"')}${esc(l.type)}${l.qty>1?` <em>×${l.qty}</em>`:''}</span>`).join('')}${ls.length>3?`<span class="tr-pill more">+${ls.length-3}</span>`:''}${(x.jobs||[]).length>1||(x.stops||[]).length?`<span class="tr-pill jobs" title="${esc([(x.jobs||[]).length>1?x.jobs.length+' jobs on the lorry: '+x.jobs.map(j=>j.project||j.wo||'job').join(', '):'',(x.stops||[]).length?((x.stops.length+1)+' drops'):''].filter(Boolean).join(' · '))}">${[(x.jobs||[]).length>1?x.jobs.length+' jobs':'',(x.stops||[]).length?(x.stops.length+1)+' drops':''].filter(Boolean).join(' · ')}</span>`:''}${(+x.trips||1)>1?`<span class="tr-pill trips" title="Number of trips">${+x.trips} trips</span>`:''}</div>
      ${x.validUntil?`<span class="tr-valid ${tone}">${d<0?'Expired '+fmtDate(x.validUntil):d===0?'Valid until today':d<=7?d+' day'+(d>1?'s':'')+' left':(x.validFrom?'Valid '+fmtDate(x.validFrom)+' – '+fmtDate(x.validUntil):'Valid to '+fmtDate(x.validUntil))}</span>`:''}</div>
    </button>`;
  }
  return h+'</div></div>';
}
function statusChip(x){
  const c=chainOf(x);
  if(c&&c.stage&&c.stage!=='Requested'){const tone={Quotation:'quote',Approved:'done','Work order':'done','On the road':'road',Delivered:'done','Invoice checked':'done'}[c.stage]||'done';
    const what=c.stage==='Quotation'?`${c.quotation.number} · ${qStatus(c.quotation.status)}`:c.stage==='Approved'?`${c.quotation.number} · Approved`:c.stage==='Work order'?(c.workOrders[0].woNo||'Work order'):c.stage;
    return `<span class="tr-status ${tone}" title="Where this request is: ${esc(c.stage==='Quotation'?'Job':c.stage)}">${c.stage==='Quotation'?'':I.check}${esc(what)}</span>`}
  if(x.quotationId)return `<span class="tr-status done">${I.check}${esc(x.quotationNumber||'Job')}</span>`;
  return '<span class="tr-status new">Open</span>';
}
/* 1C65 · where a request has got to: Request → Quotation → Approved → Work order → Delivered (server: /chains) */
const CHAIN=['Requested','Quotation','Approved','Work order','Delivered','Invoice checked'];
const stageName=s=>s==='Quotation'?'Job':s;   // 1C69: the stage key stays (it comes from the server); people read "Job"   // 1C66: the supplier's invoice checked in AI Verification
const qStatus=s=>({Preparing:'Preparing','Manager Review':'With the manager','COO Review':'With the manager','Manager Approved':'Approved · waiting for the invoice',Finalized:'Approved'})[s]||s||'Preparing';
function chainOf(x){return S.chains&&x&&S.chains[x.id]||null}
async function loadChains(){try{const d=await api('/api/quotation-trips/chains');S.chains=d.chains||{};
  // never redraw a form being typed in (or the search box): only the trip cards, and only when nothing there has focus
  const ae=document.activeElement,inList=ae&&ae.closest&&ae.closest('.tr-list'),busy=ae&&ae.closest&&ae.closest('.tr-detail')&&/INPUT|TEXTAREA|SELECT/.test(ae.tagName);
  if(S.editing||S.step===1||busy){const l=host.querySelector('.tr-list');if(l&&!inList)l.innerHTML=listHtml()}else if(!inList)render()}catch(_){S.chains=S.chains||null}}
function chainDots(x){const c=chainOf(x);if(!c)return '';const at=c.stage==='On the road'?3.5:CHAIN.indexOf(c.stage);
  return `<div class="tr-chain-mini" title="${esc(CHAIN.map(stageName).join(' → '))} · now: ${esc(stageName(c.stage))}">${CHAIN.map((s,i)=>`<i class="${i<=at?'on':''} ${Math.ceil(at)===i||(at===3.5&&i===4)?'now':''}"></i>`).join('')}<span>${esc(c.stage==='Requested'?'Waiting for a job':stageName(c.stage))}</span></div>`}
const rmx=v=>v==null?'':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
function chainHtml(t){const c=chainOf(t);if(!c)return '';
  const q=c.quotation,wos=c.workOrders||[],dls=c.deliveries||[];
  const node=(state,label,main,sub,btn)=>`<li class="${state}"><i>${state==='done'?I.check:''}</i><div><small>${label}</small><b>${main}</b>${sub?`<span>${sub}</span>`:''}${btn||''}</div></li>`;
  const qSub=q?(q.chosen?`Approved with ${esc(q.chosen.name)} · ${rmx(q.chosen.gross)}`:q.lowest?`Lowest so far: ${esc(q.lowest.name)} · ${rmx(q.lowest.gross)}`:'Supplier rates not complete yet'):'';
  let h=`<section class="tr-chain" aria-label="Where this request is"><header><b>Where this request is</b></header><ol>`;
  h+=node('done','Request',esc(t.tripNo||'Request'),`${esc(t.customer||'')}${t.requestedBy?' · asked by '+esc(t.requestedBy):''}`);
  h+=node(q?(q.status==='Finalized'?'done':'now'):'now','Job',q?`${esc(q.number)} · ${esc(qStatus(q.status))}`:'Not made yet',q?qSub:(c.missing?'The job it had was deleted':(()=>{const g=(t.quotationLog||[]).slice().reverse().find(x=>x.what==='deleted');return g?`${esc(g.quotationNumber||'Its job')} was deleted${g.by?' by '+esc(g.by):''} — make a new one`:'Read the suppliers’ quotations, then create it'})()),
    q?`<button type="button" class="tr-btn sm ghost" data-openq="${esc(q.id)}">${I.open}<span>Open</span></button>`:(canEdit()?`<button type="button" class="tr-btn sm" data-step="3">${I.plus}<span>Supplier rates</span></button>`:''));
  if(c.revisions&&c.revisions.length)h+=`<li class="rev"><i></i><div><small>Also made for it</small><span>${c.revisions.map(r=>`<button type="button" class="tr-link" data-openq="${esc(r.id)}">${esc(r.number)} · ${esc(qStatus(r.status))}</button>`).join(' ')}</span></div></li>`;
  const qDone=q&&q.status==='Finalized';
  h+=node(wos.length?'done':qDone?'now':'',`Work order`,wos.length?wos.map(o=>esc(o.woNo)).join(', '):'Not made yet',wos.length?wos.map(o=>`${esc(o.status)}${o.signed?' · signed':''}${o.total!=null?' · '+rmx(o.total):''}`).join(' / '):qDone?'Made from the approved job':'After the job is approved',
    wos.length?`<button type="button" class="tr-btn sm ghost" data-openwo="${esc(wos[0].id)}">${I.open}<span>Open</span></button>`:(qDone&&canEdit()?`<button type="button" class="tr-btn sm" data-makewo="${esc(q.id)}">${I.plus}<span>Make work order</span></button>`:''));
  const done=dls.find(d=>d.status==='Delivered'||d.status==='Closed');
  h+=node(done?'done':dls.length?'now':'','Delivery',dls.length?dls.map(d=>esc(d.no||'Delivery')+' · '+esc(d.status)).join(', '):'Not planned yet',dls.length?(done&&done.pod?'Proof of delivery photo in':''):'The lorry on the road, with the driver’s photos',
    `<button type="button" class="tr-btn sm ${dls.length?'ghost':''}" data-opendl="${esc(dls.length?dls[0].id:'')}" data-dltrip="${esc(t.id)}">${dls.length?I.open+'<span>Open</span>':I.plus+'<span>Plan delivery</span>'}</button>`);
  // 1C66: the supplier's invoice, checked in AI Verification (only for those who may see AI Verification)
  if(c.invoices){const iv=c.invoices,ok=iv.length&&iv.every(r=>r.stage==='COO_APPROVED'),ck=c.checkable;
    const W={USER_REVIEW:'being checked',RETURNED_USER:'returned for changes',MANAGER_REVIEW:'with the manager',RETURNED_MANAGER:'returned to the manager',COO_REVIEW:'with the manager',WITH_COO:'with the COO',COO_APPROVED:'approved'};
    h+=node(ok?'done':iv.length||done?'now':'','Supplier\'s invoice',iv.length?iv.map(r=>`<button type="button" class="tr-link" data-openinv="${esc(r.id)}">${esc(r.invoiceRef)}</button>`).join(', '):'Not checked yet',
      iv.length?iv.map(r=>`${esc(r.supplier)} · ${esc(W[r.stage]||r.stage)}`).join(' / '):ck?'Checked in AI Verification against the approved job':'After the job is approved',
      ck?`<button type="button" class="tr-btn sm ${iv.length?'ghost':''}" data-chkinv="${esc(ck.quoteId)}:${esc(ck.supplierId)}" title="${iv.length?'Check another invoice of this supplier':'Check the supplier\'s invoice in AI Verification'}">${iv.length?I.plus+'<span>Another</span>':I.check+'<span>Check it</span>'}</button>`:'')}
  if(c.invoices)h=h.replace('<ol>','<ol class="tr-five">');
  return h+'</ol></section>';
}
/* ───────── detail: stepper ───────── */
function detailHtml(){
  if(!S.trip&&S.step!==1&&!S.editing)return emptyDetail();
  if(!S.trip&&!S.editing)return emptyDetail();
  const t=S.trip;const steps=['Trip','Reuse','Supplier rates','History'];
  let h=`<div class="tr-detail-head">
    <button type="button" class="tr-back" data-act="back" aria-label="Back to trips">${I.back}</button>
    <div class="tr-detail-title"><span class="tr-no">${t?esc(t.tripNo):'New trip'}</span><h2>${t?esc(t.customer):'Request a trip'}</h2>${t?`<small>${esc(t.origin)} → ${esc(t.destination)}${km(t)?' · '+km(t)+' by road':''}${(+t.trips||1)>1?' · '+(+t.trips)+' trips':''}${t.validUntil?' · valid to '+fmtDate(t.validUntil):''}</small>`:'<small>Customer, from, to, validity date and the lorries</small>'}</div>
    ${t?statusChip(t):''}${t&&canEdit()&&!S.editing?`<button type="button" class="tr-btn ghost sm tr-dup" data-act="dup" title="Ask for the same trip again — same customer, route and vehicles, a new request">${I.copy}<span>Duplicate</span></button>`:''}
  </div>${t&&!S.editing&&window.BMReview?BMReview.strip(t,{id:t.id}).replace('data-bm-review=','data-act="review" data-bm-review='):''}
  ${t&&!S.editing?chainHtml(t):''}
  <ol class="tr-steps" role="tablist">${steps.map((s,i)=>{const n=i+1;const dis=!t&&n>1;return `<li><button type="button" role="tab" data-step="${n}" aria-selected="${S.step===n}" ${dis?'disabled':''} class="${S.step===n?'on':''} ${t&&n<S.step?'done':''}"><i>${t&&n<S.step?I.check:n}</i><span>${s}</span></button></li>`}).join('')}</ol>`;
  if(S.step===1)h+=tripForm();   // 1C52: who reviewed the request is shown under its title, on every step
  else if(S.step===2)h+=reuseHtml();
  else if(S.step===3)h+=ratesHtml();
  else h+=historyHtml();
  return h;
}
/* what was written before comes back as a suggestion: customers, places and vehicles of earlier trips and quotations,
   the most used first */
function memo(){
  if(S._memo&&S._memoAt===S.trips.length+':'+(S.qlib||[]).length)return S._memo;
  const count=(list)=>{const m=new Map();for(const v of list){const k=String(v||'').trim();if(!k)continue;const key=k.toLowerCase();const o=m.get(key);if(o)o.n++;else m.set(key,{v:k,n:1})}return [...m.values()].sort((a,b)=>b.n-a.n||a.v.localeCompare(b.v)).map(x=>x.v)};
  const q=S.qlib||[];
  const veh=[];for(const t of S.trips)for(const l of t.lorries||[])veh.push(l.type);
  for(const x of q)for(const e of x.vehicles||[])veh.push(e);
  S._memo={customers:count([...S.trips.map(t=>t.customer),...q.map(x=>x.customer)]).slice(0,300),
    places:count([...S.trips.flatMap(t=>[t.origin,t.destination]),...q.flatMap(x=>[x.origin,x.destination])]).slice(0,400),
    projects:count([...S.trips.map(t=>t.project),...q.map(x=>x.project)].map(v=>String(v||'').trim().toUpperCase())).slice(0,300),   // 1C53: the project numbers already used
    // only whole vehicle types ("20T 40ft", "50T crane", "40HC container") — not a lone "10T" or "40ft"
    vehicles:count(veh.map(v=>{const p=L().parse(v);return p.known?((p.feet!=null&&p.tonnes!=null)||(p.kind&&p.kind!=='lorry')||p.container||p.wheels!=null?p.label:''):(String(v).trim().length>3?String(v).trim():'')})).slice(0,40)};
  S._memoAt=S.trips.length+':'+q.length;return S._memo;
}
function presetsHtml(){
  const recent=memo().vehicles.slice(0,12);
  const groups=[...(recent.length?[{group:'Recently used',items:recent}]:[]),...L().PRESETS];
  const tab=groups.some(g=>g.group===S.presetTab)?S.presetTab:groups[0].group;
  return `<div class="tr-presets-wrap"><button type="button" class="tr-btn ghost sm" data-act="addlorry">${I.plus}<span>Add vehicle</span></button>
    <div class="tr-presets"><div class="tr-preset-tabs" role="tablist" aria-label="Quick add">${groups.map(g=>`<button type="button" role="tab" aria-selected="${g.group===tab}" class="${g.group===tab?'on':''}" data-ptab="${esc(g.group)}">${g.group==='Recently used'?I.spark:''}${esc(g.group)}</button>`).join('')}</div>
    <div class="tr-preset-items">${groups.find(g=>g.group===tab).items.map(p=>{const sp=L().parse(p);return `<button type="button" class="tr-preset" data-preset="${esc(p)}">${vIcon(sp).replace(/width="18" height="18"/,'width="13" height="13"')}${esc(String(p).charAt(0).toUpperCase()+String(p).slice(1))}</button>`}).join('')}</div></div></div>`;
}
function canDelete(t){const u=me();return canEdit()&&(!t.createdByUserId||t.createdByUserId===u.id||['manager','admin','coo'].includes(u.role))}
function emptyDetail(){
  return `<div class="tr-blank"><div class="tr-blank-art">${I.truck}</div><h2>Pick a trip, or request a new one</h2>
  <p>A request is where someone asks Logistics for transport — the customer, from where to where, by when and which lorries. Logistics answers it with a job; the approved job becomes a work order, and the work order a delivery. Every request shows how far it has got, and the next request on the same route finds the earlier ones and their prices.</p>
  <button type="button" class="tr-btn primary" data-act="new" ${canEdit()?'':'disabled'}>${I.plus}<span>New trip</span></button>
  <div class="tr-blank-tiles">
    <div class="tr-blank-tile"><i>${I.copy}</i><b>Reuse what was quoted</b><span>Earlier trips and jobs of the same customer or route (either direction) come first.</span></div>
    <div class="tr-blank-tile"><i>${I.truck}</i><b>Rates fall into place</b><span>Drop the suppliers’ quotations — each vehicle gets the fitting rate: same kind, same length, enough tonnes.</span></div>
    <div class="tr-blank-tile"><i>${I.spark}</i><b>Price history</b><span>Every supplier’s earlier price for the same route and vehicle, one supplier at a time.</span></div>
  </div></div>`;
}
function tripForm(){
  const f=S.form;const ro=!canEdit()||(S.trip&&S.trip.quotationId&&me().role!=='admin');
  const lor=f.lorries.map((l,i)=>{const p=L().parse(l.type);const words=l.type&&!p.known;return `<div class="tr-lorry ${words?'words':''}" data-lorry="${i}">
    <span class="tr-lorry-ico">${vIcon(p)}</span>
    <input data-lf="type" value="${esc(l.type)}" list="trLorryTypes" placeholder="e.g. 20T 40ft · 40HC container · 50T crane" aria-label="Vehicle ${i+1}" ${ro?'disabled':''}>
    <div class="tr-qty"><button type="button" data-qty="-1" aria-label="Fewer" ${ro?'disabled':''}>−</button><input data-lf="qty" type="number" min="1" max="99" value="${l.qty||1}" aria-label="Number of vehicles" ${ro?'disabled':''} style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;border-radius:0!important;width:42px!important;text-align:center"><button type="button" data-qty="1" aria-label="More" ${ro?'disabled':''}>+</button></div>
    <span class="tr-lorry-read" title="${words?'Not a size or vehicle type the system knows — it is matched by its words':''}">${words?'Matched by its words':p.known?`<b>${esc(p.label)}</b>${p.kind&&p.kind!=='lorry'?'':p.sized?'':' · add tonnes / feet'}`:''}</span>
    ${f.lorries.length>1&&!ro?`<button type="button" class="tr-icon" data-rmlorry="${i}" aria-label="Remove lorry">${I.x}</button>`:''}</div>`}).join('');
  return `<form class="tr-form" data-form novalidate${S.busy==='save'?' inert':''}>${S.conflict?conflictHtml():''}${S.gone?goneHtml():''}
    <div class="tr-grid">
      <label class="tr-field"><span>Customer <em>*</em></span><input name="customer" value="${esc(f.customer)}" placeholder="Customer / oil mill" list="trCustomers" autocomplete="off" required ${ro?'disabled':''}></label>
      <label class="tr-field"><span>Project No.</span><input name="project" value="${esc(f.project)}" placeholder="Optional, e.g. PB0000" data-pj list="trProjects" autocomplete="off" ${ro?'disabled':''}></label>
    </div>
    <div class="tr-route">
      <label class="tr-field"><span>From <em>*</em></span><input name="origin" data-place="origin" value="${esc(f.origin)}" placeholder="Type a town, port, estate or postcode" autocomplete="off" required ${ro?'disabled':''}></label>
      <button type="button" class="tr-swap" data-act="swap" aria-label="Swap from and to" ${ro?'disabled':''}>${I.swap}</button>
      <label class="tr-field"><span>To <em>*</em></span><input name="destination" data-place="destination" value="${esc(f.destination)}" placeholder="Type a town, port, estate or postcode" autocomplete="off" required ${ro?'disabled':''}></label>
    </div>
    <div data-trstops></div>
    ${ro?'':recentRoutesHtml(f)}
    <div class="tr-routebox" data-routebox>${routeBoxHtml()}</div><div class="tr-legs" data-trlegs>${legsHtml()}</div>
    <div class="tr-grid">
      <label class="tr-field tr-validity"><span>Validity <small>from – to</small></span><span class="tr-vrange"><input type="date" name="validFrom" value="${esc(f.validFrom||'')}" aria-label="Valid from" ${ro?'disabled':''}><i aria-hidden="true">to</i><input type="date" name="validUntil" value="${esc(f.validUntil)}" aria-label="Valid until" ${ro?'disabled':''}></span></label>
      <label class="tr-field"><span>Notes</span><input name="notes" value="${esc(f.notes)}" placeholder="Site access, timing, cargo…" ${ro?'disabled':''}></label>
    </div>
    <div class="tr-block"><div class="tr-block-head"><h3>Lorries &amp; vehicles</h3><small>One line per vehicle type — lorry, trailer, low loader, container, crane… with its tonnes / feet</small></div>
      <div class="tr-trips"><div class="tr-trips-f"><span class="tr-trips-l" id="trTripsL">Number of trips</span>
        <div class="tr-qty tr-qty-lg"><button type="button" data-trips="-1" aria-label="Fewer trips" ${ro?'disabled':''}>−</button><input type="number" name="trips" min="1" max="999" value="${esc(f.trips||1)}" aria-labelledby="trTripsL" ${ro?'disabled':''} style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;border-radius:0!important;width:58px!important;text-align:center;font-weight:700;font-size:15px"><button type="button" data-trips="1" aria-label="More trips" ${ro?'disabled':''}>+</button></div></div>
        <p>Each trip uses all the vehicles below. The suppliers are compared for <b>${esc(f.trips||1)} trip${(f.trips||1)>1?'s':''}</b> × the vehicles — quantity = trips × number of each vehicle.</p></div>
      <div class="tr-lorries">${lor}</div>
      ${ro?'':presetsHtml()}
      <datalist id="trLorryTypes">${[...memo().vehicles,...L().PRESETS.flatMap(g=>g.items)].filter((v,i,a)=>a.indexOf(v)===i).map(p=>`<option value="${esc(p)}">`).join('')}</datalist>
    </div>
    <div class="tr-block tr-jobs" data-trjobs></div>
    <datalist id="trCustomers">${memo().customers.map(v=>`<option value="${esc(v)}">`).join('')}</datalist>
    <datalist id="trProjects">${memo().projects.map(v=>`<option value="${esc(v)}">`).join('')}</datalist>
    <div class="tr-actions">${S.trip&&canDelete(S.trip)?`<button type="button" class="tr-btn danger ghost" data-act="delete">Delete trip</button>`:'<span></span>'}
      ${ro?(S.trip?`<button type="button" class="tr-btn primary" data-step="2">Next · Reuse</button>`:''):`<button type="submit" class="tr-btn primary" ${S.busy?'disabled':''}>${S.busy==='save'?'<span class="tr-spin"></span>Saving…':(S.trip?'Save & find matches':'Request trip & find matches')}</button>`}</div>
  </form>`;
}
// 1C53: the routes asked before, newest first — one click fills From and To with their map points
const routeKey=(a,b)=>(String(a||'')+'>'+String(b||'')).toLowerCase().replace(/[^a-z0-9>]/g,'');
function recentRoutes(n=8){
  const out=[],seen=new Set();
  for(const t of [...S.trips].sort((a,b)=>String(b.updatedAt||b.createdAt||'').localeCompare(String(a.updatedAt||a.createdAt||'')))){
    const k=routeKey(t.origin,t.destination);if(!t.origin||!t.destination||seen.has(k))continue;seen.add(k);
    out.push({origin:t.origin,destination:t.destination,originGeo:t.originGeo||null,destinationGeo:t.destinationGeo||null});if(out.length>=n)break}
  return out}
const shortPlace=v=>{v=String(v||'');return v.length>26?v.slice(0,25)+'…':v};
function recentRoutesHtml(f){
  const cur=routeKey(f.origin,f.destination);const rs=recentRoutes(10).filter(r=>routeKey(r.origin,r.destination)!==cur).slice(0,6);S._recent=rs;
  if(!rs.length)return '';
  return `<div class="tr-recent" role="group" aria-label="Recent routes"><span>Recent routes</span>${rs.map((r,i)=>`<button type="button" class="tr-chip" data-recent="${i}" title="${esc(r.origin)} → ${esc(r.destination)}">${esc(shortPlace(r.origin))} <i aria-hidden="true">→</i> ${esc(shortPlace(r.destination))}</button>`).join('')}</div>`}
function reuseHtml(){
  const s=S.similar;
  if(!s)return '<div class="tr-pane"><div class="tr-loading"><span class="tr-spin"></span>Looking for earlier trips and jobs…</div></div>';
  const t=S.trip;
  let h='<div class="tr-pane">';
  // 1C41: the quotation can be edited after it was made — say so when its route is no longer the trip's
  const own=t.quotationId&&(s.matches||[]).find(m=>m.kind==='quotation'&&m.id===t.quotationId);
  const sameText=(a,b)=>String(a||'').trim().toLowerCase().replace(/\s+/g,' ')===String(b||'').trim().toLowerCase().replace(/\s+/g,' ');
  const moved=own&&own.destination&&(!sameText(own.destination,t.destination)||(own.origin&&!sameText(own.origin,t.origin)));
  // 1C42: the whole chain — trip → quotation → work order(s)
  // 1C67: the quotation, work orders and deliveries are in "Where this request is" above — only a changed route is said here
  if(t.quotationId&&moved)h+=`<div class="tr-banner warn">${I.check}<div><b>The route was changed in ${esc(t.quotationNumber||'the job')}</b><span>Now ${own.origin?esc(own.origin)+' → ':''}${esc(own.destination)} (this trip: ${esc(t.origin)} → ${esc(t.destination)}).</span></div></div>`;
  // 1C65: its own quotation (and the quotations made for it) are in the banner / the chain, not "seen before"
  const mineQ=new Set([t.quotationId,...((chainOf(t)||{}).revisions||[]).map(r=>r.id)].filter(Boolean));
  const seen=s.matches.filter(m=>!(m.kind==='quotation'&&mineQ.has(m.id)));
  const trips=seen.filter(m=>m.kind==='trip'),quotes=seen.filter(m=>m.kind==='quotation');
  if(!seen.length&&t.quotationId){/* nothing else seen before: the banner above says it all */}
  else if(!seen.length){
    h+=`<div class="tr-new-route"><div class="tr-new-route-art">${I.spark}</div><div><h3>Nothing like this before</h3><p>No earlier trip or job for this customer or route. Read the suppliers’ quotations next — the job is created from them.</p></div></div>`;
  }else{
    h+=`<div class="tr-block-head"><h3>Seen before</h3><small>Same customer or same route · best match first</small></div><div class="tr-matches">`;
    for(const m of [...quotes,...trips]){
      const tags=[m.sameRoute?'<span class="tr-tag good">Same route</span>':'',m.sameLorries?'<span class="tr-tag good">Same lorries</span>':'',m.cooReviewed?'<span class="tr-tag">COO reviewed</span>':''].join('');
      h+=`<div class="tr-match"><div class="tr-match-score" style="--p:${Math.min(100,m.score)}"><b>${Math.min(100,m.score)}</b><span>match</span></div>
        <div class="tr-match-main"><div class="tr-match-top"><span class="tr-kind ${m.kind}">${m.kind==='trip'?'Trip':'Job'}</span><b>${esc(m.number||'')}</b>${m.status?`<span class="tr-tag">${esc(m.status)}</span>`:''}${tags}</div>
          <div class="tr-match-sub">${esc(m.customer||'')}${m.project?' · '+esc(m.project):''}</div>
          <div class="tr-match-sub">${m.origin?esc(m.origin)+' → ':''}${esc(m.destination||'')}${m.lorries?' · '+m.lorries.map(esc).join(', '):''} · ${fmtDate(m.date)}</div></div>
        <div class="tr-match-act">${m.kind==='quotation'?`<button type="button" class="tr-btn sm ghost" data-openq="${esc(m.id)}">${I.open}<span>Open</span></button>${canEdit()&&!t.quotationId?`<button type="button" class="tr-btn sm" data-reuse="${esc(m.id)}">${I.copy}<span>Reuse as new</span></button>`:''}`
          :(m.quotationId?`<button type="button" class="tr-btn sm ghost" data-openq="${esc(m.quotationId)}">${I.open}<span>${esc(m.quotationNumber||'Job')}</span></button>${canEdit()&&!t.quotationId?`<button type="button" class="tr-btn sm" data-reuse="${esc(m.quotationId)}">${I.copy}<span>Reuse as new</span></button>`:''}`:`<button type="button" class="tr-btn sm ghost" data-trip="${esc(m.id)}">View trip</button>`)}</div></div>`;
    }
    h+='</div>';
  }
  h+=`<div class="tr-actions"><button type="button" class="tr-btn ghost" data-step="1">${I.back}<span>Trip</span></button><button type="button" class="tr-btn primary" data-step="3">${t.quotationId?'Supplier rates':'Continue · read supplier quotations'}</button></div></div>`;
  return h;
}
// 1C52: the quote records of this route compared for this request (trips × vehicles × rate), cheapest first
function qrCompareHtml(t){
  const c=(S.qrcmp||{})[t.id];
  if(c===undefined){loadQrCompare(t);return '<div class="tr-qrcmp"><h4>Quote records for this route</h4><p>Looking for quote records…</p></div>'}
  const addBtn=canEdit()&&window.BMRequestView&&BMRequestView.newQuoteRecord?`<button type="button" class="tr-btn ghost sm" data-act="newqr">+ Add a quote record for this route</button>`:'';
  if(!c||!c.suppliers||!c.suppliers.length)return `<div class="tr-qrcmp"><h4>Quote records for this route</h4><p>No valid quote record for ${esc(t.origin)} → ${esc(t.destination)} yet. Add the suppliers' quotations as quote records — every later request on this route compares them — or drop them below for this request only.</p>${addBtn?`<div class="tr-actions"><span></span>${addBtn}</div>`:''}</div>`;
  const veh=(t.lorries||[]);
  const added=s=>S.quotes.some(q=>q.recordId===s.recordId);
  return `<div class="tr-qrcmp"><h4>Quote records for this route — ${c.trips} trip${c.trips>1?'s':''}</h4><p>Every supplier with a valid quote record for ${esc(t.origin)} → ${esc(t.destination)}: rate × number of each vehicle × ${c.trips} trip${c.trips>1?'s':''}.${c.cheapest?' Cheapest complete offer (SST included): <b>'+esc(c.cheapest)+'</b>.':''}</p>
    <div style="overflow:auto"><table><thead><tr><th>Supplier</th>${veh.map(v=>`<th class="num">${esc(v.type)} × ${(v.qty||1)*c.trips}</th>`).join('')}<th class="num">Total</th></tr></thead><tbody>
    ${c.suppliers.map(s=>`<tr class="${s.supplier===c.cheapest?'best':''}"><td>${esc(s.supplier)} <small>${esc(s.recordNo)}${s.validUntil?' · valid to '+fmtDate(s.validUntil):''}</small>${s.missing.length?`<div class="miss">No rate for ${s.missing.map(esc).join(', ')}</div>`:''}</td>${s.lines.map(l=>`<td class="num">${l.rate==null?'—':rm(l.amount)}<br><small>${l.rate==null?'':rm(l.rate)+' / '+esc(l.uom||'TRIP')}</small></td>`).join('')}<td class="num"><b>${s.complete?rm(s.totalWithSst!=null?s.totalWithSst:s.total):'—'}</b>${s.complete&&s.sstPercent?`<br><small>incl. SST ${s.sstPercent}%</small>`:''}</td></tr>`).join('')}</tbody></table></div>
    ${canEdit()?`<div class="tr-actions"><span>${addBtn}</span><button type="button" class="tr-btn" data-act="useqr" ${c.suppliers.every(added)?'disabled':''}>${c.suppliers.every(added)?'Added below':'Use these quote records in the job'}</button></div>`:''}</div>`;
}
async function loadQrCompare(t){
  S.qrcmp=S.qrcmp||{};S.qrcmp[t.id]=null;
  try{S.qrcmp[t.id]=await api('/api/quote-records/compare?tripId='+encodeURIComponent(t.id))}catch(_){S.qrcmp[t.id]={suppliers:[]}}
  if(S.trip&&S.trip.id===t.id&&S.step===3)render();
}
async function useQuoteRecords(){
  const t=S.trip;const c=(S.qrcmp||{})[t.id];if(!c)return;
  let recs=[];try{recs=(await api('/api/quote-records')).records||[]}catch(e){toast(esc(e.message),'bad');return}
  for(const s of c.suppliers){
    if(S.quotes.some(q=>q.recordId===s.recordId))continue;
    const r=recs.find(x=>x.id===s.recordId);if(!r)continue;
    const offers=(r.lines||[]).map(l=>{const spec=L().parse(l.type);return {spec,label:spec.known?spec.label:l.type,rate:l.rate,qty:1,uom:l.uom||'TRIP',text:l.type,extra:false,currency:r.currency||'MYR',proved:true}});
    S.quotes.push({key:uuid(),recordId:r.id,name:r.recordNo+' · '+r.supplier,state:'ready',progress:'',offers,supplier:r.supplier,ref:r.quoteRef||r.recordNo,sst:r.sstPercent||0,fromRecord:true});
  }
  render();toast(`${I.check} The quote records were added — check the rates, then create the job`,'good');
}
function ratesHtml(){
  const t=S.trip;const want=(t.lorries||[]);
  let h=`<div class="tr-pane">${qrCompareHtml(t)}<label class="tr-drop" data-drop tabindex="0"><input type="file" multiple accept=".pdf,.xlsx,.xlsm,.xls,.csv,.msg,.eml,.png,.jpg,.jpeg,.webp" data-files hidden>
    <span class="tr-drop-ico">${I.up}</span><b>Drop the suppliers’ quotations here</b><span>PDF, Excel, Outlook e-mail or a photo · several at once · nothing is stored until you create the job</span></label>`;
  if(S.quotes.length){
    h+='<div class="tr-files">'+S.quotes.map((q,i)=>fileCard(q,i)).join('')+'</div>';
  }
  const ok=S.quotes.filter(q=>q.state==='ready');
  if(ok.length){
    h+=`<div class="tr-block-head"><h3>Rates for your vehicles</h3><small>Same kind of vehicle · same length · carries / lifts at least the tonnes · closest size, then the lowest price. Change any pick.</small></div>`;
    h+='<div class="tr-matrix-wrap"><table class="tr-matrix"><thead><tr><th>Vehicle</th>'+ok.map(q=>`<th><span class="tr-sup-name" title="${esc(q.supplier)}">${esc(q.supplier||'Supplier')}</span>${q.ref?`<small>${esc(q.ref)}</small>`:''}</th>`).join('')+'</tr></thead><tbody>';
    const totals=ok.map(()=>({sum:0,missing:0}));
    want.forEach((w,wi)=>{
      const spec=L().parse(w.type);const cells=ok.map(q=>pickFor(q,wi,spec));
      const vals=cells.map(c=>c.pick?c.pick.rate:null).filter(v=>v!=null);const low=vals.length>1?Math.min(...vals):null;
      h+=`<tr><th scope="row"><div class="tr-want">${vIcon(spec)}<div><b>${esc(w.type)}</b><small>× ${w.qty||1}</small></div></div></th>`;
      cells.forEach((c,qi)=>{const q=ok[qi];
        if(c.pick){totals[qi].sum+=c.pick.rate*(w.qty||1);if(c.pick.uom&&!/^(TRIP|LORRY|LOT)$/.test(c.pick.uom))totals[qi].per=c.pick.uom.toLowerCase()}else totals[qi].missing++;
        const opts=c.ranked.map((o,oi)=>`<option value="${oi}" ${c.sel===oi?'selected':''}>${esc(o.label)} · ${rm(o.rate)}${o.fit.score<100&&o.fit.why?' — '+esc(o.fit.why):''}</option>`).join('');
        h+=`<td class="${c.pick&&low!=null&&c.pick.rate===low?'low':''} ${c.pick?'':'none'}" data-label="${esc(q.supplier||'Supplier')}">`;
        if(c.pick){
          h+=`<div class="tr-rate"><b>${rm(c.pick.rate)}</b>${c.pick.uom&&c.pick.uom!=='TRIP'?`<span class="tr-uom">/ ${esc(c.pick.uom.toLowerCase())}</span>`:''}${c.pick.currency&&c.pick.currency!=='MYR'?`<span class="tr-tag warn">${esc(c.pick.currency)}</span>`:''}${c.pick.fit.score===100?'<span class="tr-tag good">Exact</span>':`<span class="tr-tag warn">${esc(c.pick.label)}</span>`}${c.pick.ai&&!c.pick.proved?'<span class="tr-tag bad" title="Read by AI but the figure is not printed in the text — check it">Check</span>':''}${low!=null&&c.pick.rate===low?'<span class="tr-tag low">Lowest</span>':''}</div>
          <div class="tr-rate-src" title="${esc(c.pick.text)}">“${esc(c.pick.text)}”</div>`;
        }else h+=`<div class="tr-rate none">${c.manual!=null?'':'Not quoted for this vehicle'}</div>`;
        h+=`<div class="tr-rate-pick"><select data-pick="${qi}:${wi}" aria-label="Rate of ${esc(q.supplier)} for ${esc(w.type)}">${opts}<option value="manual" ${c.sel==='manual'?'selected':''}>Type a rate…</option><option value="none" ${c.sel==='none'?'selected':''}>Not quoted</option></select>
          ${c.sel==='manual'?`<input class="tr-manual" type="number" min="0" step="0.01" placeholder="RM" value="${c.manual??''}" data-manual="${qi}:${wi}" aria-label="Rate typed in">`:''}</div></td>`;
      });
      h+='</tr>';
    });
    h+=`</tbody><tfoot><tr><th scope="row">Total <small>per trip set${(+t.trips||1)>1?` · × ${+t.trips} trips below`:''}</small></th>`;
    // compared with SST: a supplier charging 6% SST is dearer than the same rate without it
    const gross=totals.map((x,qi)=>x.missing?null:Math.round(x.sum*(1+(ok[qi].sst||0)/100)*100)/100);const okG=gross.filter(v=>v!=null);const best=okG.length>1?Math.min(...okG):null;
    totals.forEach((x,qi)=>{const q=ok[qi];const tax=q.sst?Math.round(x.sum*q.sst)/100:0;const isBest=best!=null&&gross[qi]===best;
      h+=`<td class="${isBest?'low':''}" data-label="${esc(q.supplier||'Supplier')} · total"><b>${rm(x.sum)}</b>${x.per?`<small>includes rates per ${esc(x.per)} (× 1)</small>`:''}${q.sst?`<small>+ SST ${q.sst}% ${rm(tax)} = ${rm(x.sum+tax)}</small>`:'<small>No SST on the quotation</small>'}${(+t.trips||1)>1&&!x.missing?`<small class="tr-trips-total">× ${+t.trips} trips = <b>${rm(Math.round((x.sum+tax)*(+t.trips)*100)/100)}</b></small>`:''}${x.missing?`<small class="warn">${x.missing} vehicle${x.missing>1?'s':''} not quoted</small>`:isBest?'<small class="good">Lowest total incl. SST</small>':''}${perKm(x)}</td>`});
    h+='</tr></tfoot></table></div>';
    const extras=ok.flatMap(q=>q.offers.filter(o=>o.extra).map(o=>({q,o})));
    if(extras.length)h+=`<details class="tr-extras"><summary>Additional charges printed on the quotations (${extras.length})</summary><ul>${extras.map(x=>`<li><b>${esc(x.q.supplier)}</b> · ${esc(x.o.text)}</li>`).join('')}</ul><small>These are not put into the job — add the ones that apply in the job.</small></details>`;
  }else if(!S.quotes.length){
    h+=`<div class="tr-hint">${I.spark}<span>No supplier quotation yet? You can still create the job — a row for each vehicle is ready, the suppliers fill in later.</span></div>`;
  }
  const blocked=S.quotes.some(q=>q.state==='used');const reading=S.quotes.some(q=>q.state==='reading');
  h+=`<div class="tr-actions"><button type="button" class="tr-btn ghost" data-step="2">${I.back}<span>Reuse</span></button>
    <div class="tr-actions-right"><button type="button" class="tr-btn ghost" data-step="4">Price history</button>
    ${t.quotationId?`<button type="button" class="tr-btn primary" data-openq="${esc(t.quotationId)}">${I.open}<span>Open ${esc(t.quotationNumber||'quotation')}</span></button>`
      :`<button type="button" class="tr-btn primary" data-act="create" ${!canEdit()||reading||S.busy?'disabled':''} title="${blocked?'Supplier quotations already used are left out':''}">${S.busy==='create'?'<span class="tr-spin"></span>Creating…':`${I.check}<span>Create job${ok.length?` · ${ok.length} supplier${ok.length>1?'s':''}`:''}</span>`}</button>`}</div></div></div>`;
  return h;
}
/* 1C38: what a supplier asks per km of road, per vehicle — comparable across routes */
function perKm(x){const r=S.trip&&S.trip.route;if(!r||!(r.km>0)||x.missing||!x.sum||x.per)return '';
  const n=(S.trip.lorries||[]).reduce((a,l)=>a+(l.qty||1),0)||1;const v=x.sum/n/r.km;
  return `<small class="tr-perkm" title="Total ÷ ${n} vehicle${n>1?'s':''} ÷ ${P().fmtKm(r.km)} road distance">${rm(v)} / km per vehicle</small>`}
function fileCard(q,i){
  const head=`<span class="tr-file-ico">${I.file}</span><div class="tr-file-main"><b title="${esc(q.name)}">${esc(q.name)}</b>`;
  if(q.state==='reading')return `<div class="tr-file reading">${head}<small><span class="tr-spin"></span>${esc(q.progress||'Reading…')}</small></div></div>`;
  if(q.state==='error')return `<div class="tr-file bad">${head}<small>${esc(q.error)}</small></div><button type="button" class="tr-icon" data-rmq="${i}" aria-label="Remove">${I.x}</button></div>`;
  if(q.state==='used'){const u=q.used[0]||{};return `<div class="tr-file used">${head}<div class="tr-used">${I.ban}<div><b>Duplicate quotation — already used, it cannot be used again</b><span>This supplier quotation${u.quoteRef?' ('+esc(u.quoteRef)+')':''} was already used in <button type="button" class="tr-link" data-openq="${esc(u.quotationId)}">${esc(u.quotationNumber||'another quotation')}</button>${u.project?' · '+esc(u.project):''}${u.usedAt?' on '+fmtDate(localDay(u.usedAt)):''} (${esc(u.match)}). Each supplier quotation can be used for one quotation only.</span></div></div></div><button type="button" class="tr-icon" data-rmq="${i}" aria-label="Remove">${I.x}</button></div>`}
  const n=q.offers.filter(o=>!o.extra).length;
  return `<div class="tr-file ready">${head}<div class="tr-file-meta"><label class="tr-inline"><span>Supplier</span><input value="${esc(q.supplier)}" data-supname="${i}" aria-label="Supplier name"></label>${q.ref?`<span class="tr-tag">Ref ${esc(q.ref)}</span>`:''}${q.sst?`<span class="tr-tag">SST ${q.sst}%</span>`:''}<span class="tr-tag ${n?'good':'warn'}">${n} vehicle rate${n===1?'':'s'}${q.ai?' · AI read':''}</span></div>${q.warn?`<div class="tr-file-warn">${I.warn}<span>Looks like a quotation already used: ${esc(q.warn.match)} are already in <button type="button" class="tr-link" data-openq="${esc(q.warn.quotationId)}">${esc(q.warn.quotationNumber)}</button>${q.warn.project?' · '+esc(q.warn.project):''}. Make sure this is a new quotation from the supplier.</span></div>`:''}</div><button type="button" class="tr-icon" data-rmq="${i}" aria-label="Remove">${I.x}</button></div>`;
}
/* the pick for one supplier and one requested lorry (user's choice remembered per file) */
function pickFor(q,wi,spec){
  const ranked=L().ranked(spec,q.offers);const k=q.key+':'+wi;const p=S.picks[k];
  let sel=p?p.sel:(ranked.length?0:'none');if(typeof sel==='number'&&sel>=ranked.length)sel=ranked.length?0:'none';
  let pick=null;
  if(typeof sel==='number')pick=ranked[sel];
  else if(sel==='manual'&&p&&p.manual>0)pick={rate:+p.manual,label:'typed in',text:'Rate typed in by '+(me().displayName||me().username||'the user'),fit:{score:100,why:''},manual:true};
  return {ranked,sel,pick,manual:p?p.manual:null};
}
function historyHtml(){
  const t=S.trip;const ls=t.lorries||[];
  return `<div class="tr-pane"><div class="tr-tabs" role="tablist" aria-label="Lorry">${ls.map((l,i)=>`<button type="button" role="tab" class="${S.histTab===i?'on':''}" aria-selected="${S.histTab===i}" data-htab="${i}">${vIcon(L().parse(l.type))}<span>${esc(l.type)}</span></button>`).join('')}</div>
    <div class="tr-chart" data-chart><div class="tr-loading"><span class="tr-spin"></span>Loading price history…</div></div>
    <div class="tr-actions"><button type="button" class="tr-btn ghost" data-step="3">${I.back}<span>Supplier rates</span></button></div></div>`;
}
async function drawHistory(){
  const t=S.trip;const l=(t.lorries||[])[S.histTab];const box=host.querySelector('[data-chart]');if(!l||!box)return;
  const key=[t.origin,t.destination,l.type,S.band?4:0,t.quotationNumber||''].join('|');
  try{
    if(!S.hist[key])S.hist[key]=await api('/api/quotation-trips/history?'+new URLSearchParams({origin:t.origin,destination:t.destination,lorry:l.type,band:S.band?'4':'0',exclude:t.quotationNumber||''}));
    const cur={};const ok=S.quotes.filter(q=>q.state==='ready');const spec=L().parse(l.type);
    for(const q of ok){const c=pickFor(q,S.histTab,spec);if(c.pick)cur[q.supplier]=c.pick.rate}
    if(!host.contains(box))return;
    window.BMHistoryChart.mount(box,{data:S.hist[key],current:cur,onBand:v=>{S.band=v;drawHistory()}});
  }catch(e){box.innerHTML=`<div class="tr-banner bad">${I.warn}<div><b>Price history not available</b><span>${esc(e.message)}</span></div></div>`}
}
/* ───────── reading the suppliers' quotations ───────── */
let readChain=Promise.resolve();
async function addFiles(files){
  for(const f of files){
    if(f.size>25*1024*1024){toast(esc(f.name)+' is over 25 MB','bad');continue}
    const q={key:uuid(),name:f.name,file:f,state:'reading',progress:'Waiting for its turn…',offers:[],supplier:'',ref:'',sst:0};
    S.quotes.push(q);
    // one file after the other: the server reads one PDF at a time
    readChain=readChain.then(()=>{q.progress='Reading the document…';render();return read(q)}).catch(()=>{}).finally(render);
  }
  render();
}
async function read(q){
  try{
    const buf=await q.file.arrayBuffer();
    const r=await fetch('/api/quotation-board/supplier-quote/extract',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(q.name)},body:buf});
    let d={};try{d=await r.json()}catch(_){}
    if(!r.ok)throw new Error(d.error||'This file could not be read');
    q.sha=d.sha||'';q.ref=d.quoteRef||'';
    if(d.usedBefore&&d.usedBefore.length){q.state='used';q.used=d.usedBefore;return}
    if(S.quotes.some(o=>o!==q&&o.sha&&o.sha===q.sha)){q.state='error';q.error='The same file is already added above';return}
    const text=docText(d);q.text=text;
    let meta={};try{if(window.BMQuoteDoc){const pages=d.pages&&d.pages.length?d.pages:(d.sources||[]).flatMap(s=>s.pages||[]);meta=(pages.length?BMQuoteDoc.parse({pages},{subject:d.subject,bodyText:d.body,senderCompany:d.senderCompany}):BMQuoteDoc.parse(text)).meta||{}}}catch(_){}
    q.supplier=meta.supplier||((d.drafts||[])[0]||{}).supplier||d.senderCompany||q.name.replace(/\.[a-z0-9]+$/i,'').replace(/[_-]+/g,' ');
    q.sst=L().sst(text);
    q.offers=L().ratesFromText(text);
    if(!q.offers.filter(o=>!o.extra).length&&S.aiOn!==false){
      // the lorry rates were not found in the printed text: let Claude read the file (only figures printed in it are trusted)
      q.progress='Not clear in the text — AI is reading it…';render();
      try{
        const a=await fetch('/api/quotation-board/supplier-quote/ai-read',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(q.name)},body:buf});
        const ad=await a.json().catch(()=>({}));
        if(a.status===409)S.aiOn=false;
        if(a.ok&&ad.reading){q.ai=true;q.offers=L().fromAiLines(ad.reading.lines,text);if(!meta.supplier&&ad.reading.supplier)q.supplier=ad.reading.supplier;if(!q.ref&&ad.reading.quotationNo)q.ref=String(ad.reading.quotationNo).slice(0,40);
          if(!q.sst){const tp=(ad.reading.lines||[]).find(l=>l.taxPercent);if(tp)q.sst=tp.taxPercent}}
      }catch(_){}
    }
    // 1C37: the same supplier quotation found by its content (another file of it, or used before the register)
    try{const lines=q.offers.filter(o=>!o.extra).map(o=>({description:o.text,rate:o.rate}));
      if(lines.length){const c=await api('/api/quotation-trips/check-content',{method:'POST',body:{supplier:q.supplier,lines}});
        if(c.block&&c.block.length){q.state='used';q.used=c.block.map(u=>({...u,quoteRef:q.ref,usedAt:'',content:true}));return}
        if(c.warn&&c.warn.length)q.warn=c.warn[0]}}catch(_){}
    // the quotation number read later (AI) may still be one already used
    if(q.ref){try{const u=await api('/api/quotation-trips/check-used',{method:'POST',body:{sha:q.sha,ref:q.ref,supplier:q.supplier}});if(u.used&&u.used.length){q.state='used';q.used=u.used;return}}catch(_){}}
    q.state='ready';
  }catch(e){q.state='error';q.error=e.message||String(e)}
}
function docText(d){const out=[String(d.body||'')];const add=pages=>{for(const p of pages||[])for(const l of p.lines||[])out.push((l.cells||[]).map(c=>c.t).join(' '))};add(d.pages);for(const s of d.sources||[])add(s.pages);return out.filter(Boolean).join('\n')}

/* ───────── 1C38 · From / To like a map app + road distance ───────── */
const GEO={origin:'originGeo',destination:'destinationGeo'};
function tripPlaces(){const m=new Map();for(const t of S.trips)for(const g of [t.originGeo,t.destinationGeo])if(g&&g.name&&!m.has(g.name))m.set(g.name,{...g,area:g.area||''});return [...m.values()].slice(0,8)}
// 1C64: drops on the way and several jobs on one lorry (bm_jobs.js — the same as Deliveries)
let stopsEd=null,jobsEd=null;
function attachJobs(){
  stopsEd=jobsEd=null;const J=window.BMJobs;if(!J||!host)return;const sb=host.querySelector('[data-trstops]'),jb=host.querySelector('[data-trjobs]');if(!sb&&!jb)return;
  const f=S.form,ro=!canEdit()||(S.trip&&S.trip.quotationId&&me().role!=='admin');f.stops=f.stops||[];f.jobs=f.jobs||[];
  const named=()=>f.stops.filter(x=>String(x.name||'').trim());const sig=l=>(l||[]).map(x=>x.geo?x.geo.lat+','+x.geo.lon:'-').join('|');let last=sig(f.stops);
  if(sb)stopsEd=J.stopsEditor(sb,{stops:f.stops,toName:f.destination||'',readOnly:ro,onChange:list=>{f.stops=list;jobsEd&&jobsEd.set({stops:named()});const n=sig(list);if(n!==last){last=n;f.route=null;updateRoute()}}});
  if(jb)jobsEd=J.editor(jb,{jobs:f.jobs,stops:named(),split:f.split||'auto',totalKm:f.route&&f.route.km,toName:f.destination||'',readOnly:ro,
    hint:'Two projects on one lorry, or a lorry that unloads at more than one place: list each project — they share one job.',
    firstJob:()=>({project:(host.querySelector('[name="project"]')||{}).value||f.project||'',customer:(host.querySelector('[name="customer"]')||{}).value||f.customer||''}),
    onChange:({jobs,split})=>{f.jobs=jobs;f.split=split}});
}
function legsHtml(){const r=S.form&&S.form.route;if(!r||!r.via||r.via.length<2)return '';
  return `<ol class="tr-leglist">${r.via.map((l,i)=>`<li><i>${i+1}</i><span>${esc(l.from)} → ${esc(l.to)}</span><b>${Math.round(l.km).toLocaleString('en-GB')} km</b></li>`).join('')}</ol>`}
function attachPlaces(){
  if(!P())return;
  host.querySelectorAll('[data-place]').forEach(input=>{const k=input.dataset.place;
    P().attach(input,{place:S.form[GEO[k]]||null,extra:tripPlaces,
      onPick:p=>{S.form[k]=p.name;S.form[GEO[k]]=p;S.form.route=null;updateRoute()},
      onClear:()=>{S.form[GEO[k]]=null;S.form.route=null;paintRoute()}})});
  ensureGeo();
}
let geoTurn=0;
async function ensureGeo(){
  if(!P()||(!host.querySelector('[data-routebox]')&&!(S.trip&&!S.trip.route)))return;const turn=++geoTurn;let changed=false;
  for(const k of ['origin','destination']){
    if(S.form[GEO[k]]||!String(S.form[k]||'').trim())continue;
    const g=await P().resolve(S.form[k]);if(turn!==geoTurn)return;
    if(g&&!S.form[GEO[k]]){S.form[GEO[k]]=g;changed=true;const i=host.querySelector(`[data-place="${k}"]`);if(i&&i.value===S.form[k]){i._bmPlace=g;i._bmPicked=i.value;i.classList.add('bmp-picked')}}
  }
  const r=S.form.route;
  if(changed||(S.form.originGeo&&S.form.destinationGeo&&(!r||!r.line||P().stale(r))))updateRoute(!changed&&r&&!P().stale(r)&&r);else paintRoute();
}
let routeTurn=0;
async function updateRoute(keep){
  const a=S.form.originGeo,b=S.form.destinationGeo;const turn=++routeTurn;
  if(!a||!b||!P()){paintRoute();return}
  if(!keep){S.form.route=null;paintRoute()}
  const r=window.BMJobs&&(S.form.stops||[]).length?await BMJobs.routeThrough(P(),a,S.form.stops,b,{from:S.form.origin,to:S.form.destination}):await P().route(a,b);if(turn!==routeTurn||S.form.originGeo!==a||S.form.destinationGeo!==b)return;
  S.form.route=r;paintRoute();if(stopsEd&&(S.form.stops||[]).length)stopsEd.setKm(Object.fromEntries(S.form.stops.map(x=>[x.id,x.km])));if(jobsEd)jobsEd.set({totalKm:r.km});
  if(S.trip&&S.trip.originGeo&&S.trip.destinationGeo&&S.trip.originGeo.lat===a.lat&&S.trip.destinationGeo.lat===b.lat&&!(S.trip.route&&S.trip.route.line))S.trip.route={...(S.trip.route||{}),line:r.line};
  backfill(r);
}
/* an older trip (before 1C38) whose From / To name known places gets its distance stored once, quietly */
async function backfill(r){
  const t=S.trip,f=S.form;
  if(!t||(t.route&&!P().stale(t.route))||!canEdit()||r.estimated||t.quotationId&&me().role!=='admin'||f.origin!==t.origin||f.destination!==t.destination||!f.originGeo||!f.destinationGeo)return;
  try{const d=await api('/api/quotation-trips',{method:'POST',body:{...formOf(t),originGeo:f.originGeo,destinationGeo:f.destinationGeo,route:{...r,line:undefined,legs:r.legs?r.legs.map(l=>({...l,line:undefined})):undefined},id:t.id,rev:t.rev||0,date:t.date,requestedBy:t.requestedBy}});
    const i=S.trips.findIndex(x=>x.id===t.id);if(i>=0)S.trips[i]=d.trip;if(S.trip&&S.trip.id===t.id){S.trip={...d.trip,route:{...d.trip.route,line:r.line}}}
    const list=host.querySelector('.tr-list');if(list){const sc=list.querySelector('.tr-cards')?.scrollTop||0;list.innerHTML=listHtml();const c=list.querySelector('.tr-cards');if(c)c.scrollTop=sc}
    const sm=host.querySelector('.tr-detail-title small');if(sm&&S.trip)sm.textContent=`${S.trip.origin} → ${S.trip.destination}${km(S.trip)?' · '+km(S.trip)+' by road':''}${(+S.trip.trips||1)>1?' · '+(+S.trip.trips)+' trips':''}${S.trip.validUntil?' · valid to '+fmtDate(S.trip.validUntil):''}`;
  }catch(_){}
}
function routeBoxHtml(){
  if(!P())return '';const f=S.form,a=f.originGeo,b=f.destinationGeo;
  if(a&&b)return P().routeCard(f.route,a,b,{w:640,h:380});
  const miss=[!a&&'From',!b&&'To'].filter(Boolean).join(' and ');
  return `<div class="tr-route-hint"><span class="tr-route-pin">${I.spark}</span><div><b>Road distance is worked out for you</b><span>Pick ${miss} from the suggestions — towns, ports, industrial areas, estates and postcodes. Nobody types a distance.</span></div></div>`;
}
function paintRoute(){const lg=host&&host.querySelector('[data-trlegs]');if(lg)lg.innerHTML=legsHtml();const box=host&&host.querySelector('[data-routebox]');if(!box)return;box.innerHTML=routeBoxHtml();const c=box.querySelector('.bmp-card');if(c&&P().isDark(box))c.classList.add('dark');P().fit(box)}
/* ───────── actions ───────── */
function readForm(){
  const f=host.querySelector('[data-form]');if(!f)return;
  for(const k of ['customer','project','origin','destination','validFrom','validUntil','notes']){const i=f.elements[k];if(i)S.form[k]=i.value}
  if(f.elements.trips)S.form.trips=Math.max(1,Math.min(999,parseInt(f.elements.trips.value,10)||1));
  host.querySelectorAll('[data-lorry]').forEach(row=>{const i=+row.dataset.lorry;const l=S.form.lorries[i];if(!l)return;l.type=row.querySelector('[data-lf="type"]').value;l.qty=Math.max(1,Math.min(99,parseInt(row.querySelector('[data-lf="qty"]').value,10)||1))});
}
// 1C92: one save at a time — a second click while the road distance is still being worked out made a second trip
let tripSaving=false;
async function saveTrip(){if(tripSaving)return;tripSaving=true;try{await saveTrip0()}finally{tripSaving=false}}
async function saveTrip0(){
  readForm();const f=S.form;
  const miss=['customer','origin','destination'].filter(k=>!String(f[k]||'').trim());
  if(miss.length){toast('Fill in '+miss.map(k=>({customer:'Customer',origin:'From',destination:'To'})[k]).join(', '),'bad');host.querySelector(`[name="${miss[0]}"]`)?.focus();return}
  const lorries=f.lorries.filter(l=>String(l.type).trim());
  if(!lorries.length){toast('Add at least one vehicle, e.g. 20T 40ft, 40HC container or 50T crane','bad');return}
  // 1C38: the road distance is worked out from the two places — pick them from the suggestions
  if(P()){const nogeo=['origin','destination'].find(k=>!f[k+'Geo']);
    if(nogeo){toast(`Pick <b>${nogeo==='origin'?'From':'To'}</b> from the suggestions — the road distance is worked out from it`,'bad');const i=host.querySelector(`[name="${nogeo}"]`);if(i){i.focus();i.select&&i.select()}return}
    if(!f.route)await updateRoute();}
  S.busy='save';render();
  try{
    const route=f.route?{...f.route,line:undefined,legs:f.route.legs?f.route.legs.map(l=>({...l,line:undefined})):undefined}:null;
    const stops=(f.stops||[]).filter(x=>String(x.name||'').trim()).map(x=>({id:x.id,name:x.name,geo:x.geo||null,km:x.km??null}));
    const d=await api('/api/quotation-trips',{method:'POST',body:{...f,route,id:S.trip?S.trip.id:'',newId:S.trip?undefined:(f.newId=f.newId||uuid()),rev:S.trip?(S.trip.rev||0):undefined,lorries,stops,jobs:(f.jobs||[]).length>1?f.jobs:[],split:f.split||'auto'}});
    S.conflict=null;S.gone=false;
    const line=f.route&&f.route.line;S.trip=d.trip;S.form=formOf(d.trip);if(line&&S.form.route)S.form.route.line=line;S.editing=false;S.similar=null;S.step=2;
    const i=S.trips.findIndex(x=>x.id===d.trip.id);if(i>=0)S.trips[i]=d.trip;else S.trips.unshift(d.trip);
    toast(`${I.check} ${esc(d.trip.tripNo)} saved`,'good');
  }catch(e){
    if(e.status===409&&e.data&&e.data.conflict){S.conflict=e.data.conflict;S.gone=false;toast('Not saved — someone else changed this trip meanwhile','bad')}
    else if(e.status===404&&S.trip){S.gone=true;S.conflict=null;toast('Not saved — this trip was deleted meanwhile','bad')}
    else toast(esc(e.message),'bad')}finally{S.busy=''}
  render();if(!S.conflict&&!S.gone)loadSimilar();
  if(S.conflict||S.gone)host.querySelector('.tr-conflict')?.scrollIntoView({block:'center',behavior:'smooth'});
}
async function loadSimilar(){
  const t=S.trip;if(!t)return;
  try{const d=await api('/api/quotation-trips/similar',{method:'POST',body:t});if(S.trip&&S.trip.id===t.id){S.similar=d;if(S.step===2)render()}}
  catch(e){S.similar={matches:[]};if(S.step===2)render()}
}
// 1C93 · someone else changed (or deleted) the trip while this page had it open: nothing was saved, what was typed stays —
// keep theirs, or save mine over it (the choice is the person's, never made silently)
const typedOf=f=>JSON.stringify([f.customer,f.project,f.origin,f.destination,f.validFrom,f.validUntil,f.notes,(f.lorries||[]).map(l=>[l.type,+l.qty||1]),+f.trips||1,(f.stops||[]).map(x=>x.name),(f.jobs||[]).map(j=>[j.project,j.wo,j.doNo,j.customer,j.cargo,j.drop]),f.split||'auto']);
const whenTxt=v=>{const t=new Date(v||'');return isNaN(t)?'':t.toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})};
function conflictHtml(){const c=S.conflict,w=whenTxt(c.at);
  return `<div class="tr-conflict" role="alert"><p><b>${esc(c.by||'Someone else')} changed this trip${w?' at '+esc(w):''} while you had it open.</b> Nothing was saved — your changes are still here.</p>
    <div class="tr-conflict-acts"><button type="button" class="tr-btn primary" data-act="conflictmine">Save mine over theirs</button><button type="button" class="tr-btn" data-act="conflicttheirs">Use their version (drop mine)</button></div></div>`}
function goneHtml(){return `<div class="tr-conflict" role="alert"><p><b>This trip was deleted by someone else while you had it open.</b> Nothing was saved — your changes are still here.</p>
    <div class="tr-conflict-acts"><button type="button" class="tr-btn primary" data-act="gonenew">Save it as a new trip</button></div></div>`}
const formOf=t=>({customer:t.customer||'',project:t.project||'',origin:t.origin||'',destination:t.destination||'',validFrom:t.validFrom||'',validUntil:t.validUntil||'',notes:t.notes||'',lorries:(t.lorries||[]).map(l=>({type:l.type,qty:l.qty||1})),trips:t.trips||1,
  originGeo:t.originGeo||null,destinationGeo:t.destinationGeo||null,route:t.route||null,
  stops:(t.stops||[]).map(x=>({...x})),jobs:(t.jobs||[]).map(x=>({...x})),split:t.split||'auto'});
function openTrip(id){
  const t=S.trips.find(x=>x.id===id);if(!t)return;
  if(!S.trip||S.trip.id!==id){S.quotes=[];S.picks={};S.hist={};S.histTab=0}
  S.trip=t;S.form=formOf(t);S.editing=false;S.conflict=null;S.gone=false;S.step=t.quotationId?2:3;S.similar=null;S.mobileDetail=true;render();loadSimilar();
  host.querySelector('.tr-detail')?.scrollIntoView({block:'nearest',behavior:'smooth'});
}
function openQuotation(id){
  if(!id)return;
  const f=document.getElementById('quotationFrame');
  if(f){const base=(f.getAttribute('src')||'quotation_workbench.html').split('#')[0];f.src=base+'#quote='+id}
  const tab=document.querySelector('.viewtab[data-view="quotation"]');if(tab)tab.click();else location.assign('quotation_workbench.html#quote='+id);
}
async function reuse(qid){
  const t=S.trip;if(!t||!qid)return;
  if(!confirm('Make a new job from this earlier one for '+t.tripNo+'?\nThe earlier job stays as it is.'))return;
  S.busy='reuse';
  try{
    const r=await api('/api/quotation-board/'+encodeURIComponent(qid)+'/duplicate',{method:'POST'});
    // the copy takes this trip's customer, route, validity and lorries
    try{const g=await api('/api/quotation-board/'+encodeURIComponent(r.id));const doc=g.quotation;Object.assign(doc.meta,{customer:t.customer,origin:t.origin,destination:t.destination,validUntil:t.validUntil||'',lorry:lorryText(t),tripId:t.id,tripNo:t.tripNo||'',project:t.project||doc.meta.project||'',date:today(),...jobsMeta(t),...routeMeta(t)});
      await api('/api/quotation-board',{method:'POST',body:doc})}catch(_){}
    const l=await api('/api/quotation-trips/link',{method:'POST',body:{tripId:t.id,quotationId:r.id,quotationNumber:r.quotationNumber,how:'reuse'}});
    S.trip=l.trip;const i=S.trips.findIndex(x=>x.id===t.id);if(i>=0)S.trips[i]=l.trip;
    toast(`${I.check} ${esc(r.quotationNumber)} created from the earlier job`,'good');render();
    setTimeout(()=>openQuotation(r.id),500);
  }catch(e){toast(esc(e.message),'bad')}finally{S.busy=''}
}
/* 1C38: the quotation keeps the places and the road distance of its trip */
// 1C64: the jobs and drops of the trip go with it into the quotation
const jobsMeta=t=>((t.jobs||[]).length>1||(t.stops||[]).length?{jobs:(t.jobs||[]).map(j=>({...j})),stops:(t.stops||[]).map(x=>({...x})),split:t.split||'auto'}:{});
const routeMeta=t=>({originGeo:t.originGeo||null,destinationGeo:t.destinationGeo||null,route:t.route?{...t.route,line:undefined,legs:t.route.legs?t.route.legs.map(l=>({...l,line:undefined})):undefined}:null,distanceKm:t.route&&t.route.km!=null?t.route.km:''});
const lorryText=t=>(t.lorries||[]).map(l=>l.type+(l.qty>1?' ×'+l.qty:'')).join(' · ');
/* 1D17: a trip by road between two places in Malaysia is a Local job; to a port, an airport or across the border it stays an Export */
const inMalaysia=g=>!!g&&/Malaysia$/.test(String(g.area||''))&&g.kind!=='p'&&g.kind!=='a';
const dirOfTrip=t=>t.route&&(!t.route.mode||t.route.mode==='road')&&inMalaysia(t.originGeo)&&inMalaysia(t.destinationGeo)&&!/\b(port|pelabuhan|westports?|northport|airport)\b/i.test(t.destination||'')?'Local':'Export';
async function createQuotation(){
  const t=S.trip;if(!t)return;
  if(S.quotes.some(q=>q.state==='reading')){toast('Wait until every quotation is read','bad');return}
  const ok=S.quotes.filter(q=>q.state==='ready');
  const used=S.quotes.filter(q=>q.state==='used').length;
  if(used&&!confirm(`${used} supplier quotation${used>1?'s were':' was'} already used before and will be left out. Continue?`))return;
  S.busy='create';render();
  try{
    const u=me();const id=uuid();
    const sups=ok.map(q=>({id:uuid(),name:q.supplier||'Supplier',tax:String(q.sst||0),discount:'0',sstAmount:q.sst?'':'0',equipmentPlan:[]}));
    // a quotation compares 2 to 6 suppliers: empty columns are added for the ones still to come
    if(ok.length>6)throw new Error('A job compares up to 6 suppliers — remove '+(ok.length-6)+' of the supplier quotations');
    while(sups.length<(ok.length?2:3))sups.push({id:uuid(),name:'',tax:'0',discount:'0',sstAmount:'0',equipmentPlan:[]});
    const rows=(t.lorries||[]).map((l,wi)=>{const spec=L().parse(l.type);const name=spec.known?L().rowName(spec):'Transportation — '+l.type;
      const cont=spec.container&&spec.container.length>2?spec.container:({lowloader:'Low loader',crane:'Crane',forklift:'Forklift',hiab:'Lorry crane (HIAB)'})[spec.kind]||'';
      const row={id:uuid(),name,description:name+(l.qty>1?' × '+l.qty:'')+((t.trips||1)>1?' × '+t.trips+' trips':''),explanation:'',tonnage:spec.tonnes!=null?spec.tonnes+'T':'',lengthFt:spec.feet!=null?spec.feet+'FT':'',container:cont,measurement:'',evidence:'',extraDetails:{trip:t.tripNo},images:[],bids:{}};
      const ev=[];
      ok.forEach((q,qi)=>{const c=pickFor(q,wi,spec);if(!c.pick)return;
        row.bids[sups[qi].id]={rate:String(c.pick.rate),qty:String((l.qty||1)*(t.trips||1)),uom:c.pick.uom||'TRIP',fx:'1'};
        ev.push(`${q.supplier}${q.ref?' ('+q.ref+')':''}: ${c.pick.manual?'typed in':'“'+c.pick.text+'”'}${c.pick.currency&&c.pick.currency!=='MYR'?' — '+c.pick.currency+' rate, enter the exchange rate':''}${c.pick.fit&&c.pick.fit.score<100&&c.pick.fit.why?' — '+c.pick.fit.why:''}`)});
      row.evidence=ev.join('\n').slice(0,1800);return row});
    const doc={id,version:59,status:'Preparing',managementDecision:{status:'Preparing'},
      meta:{direction:dirOfTrip(t),project:t.project||'',customer:t.customer,origin:t.origin,destination:t.destination,term:'',requestedBy:t.requestedBy||'',date:today(),cbm:'',weight:'',cargo:'',
        preparedBy:u.displayName||u.username||'',managerName:'',managerEmail:'',cooEmail:'',notes:`From trip ${t.tripNo}${t.notes?' · '+t.notes:''}`,showFx:false,validFrom:t.validFrom||'',validUntil:t.validUntil||'',lorry:lorryText(t),tripId:t.id,...routeMeta(t),...jobsMeta(t)},
      approvals:{},suppliers:sups,sections:[{id:uuid(),name:'Transport',rows}]};
    // 1 · the supplier quotations are taken for this quotation (refused when used elsewhere in the meantime)
    const reg=ok.filter(q=>!q.fromRecord&&(q.sha||q.ref)).map(q=>({sha:q.sha,ref:q.ref,supplier:q.supplier}));   // 1C52: a quote record is meant to be used again
    if(reg.length)await api('/api/quotation-trips/register',{method:'POST',body:{quotationId:id,tripId:t.id,quotes:reg}});
    // 2 · the quotation
    const saved=await api('/api/quotation-board',{method:'POST',body:doc});
    // 3 · the trip points to it
    const l=await api('/api/quotation-trips/link',{method:'POST',body:{tripId:t.id,quotationId:id,quotationNumber:saved.quotationNumber||'',how:'create'}});
    S.trip=l.trip;const i=S.trips.findIndex(x=>x.id===t.id);if(i>=0)S.trips[i]=l.trip;
    toast(`${I.check} ${esc(saved.quotationNumber||'Job')} created — opening it`,'good');
    S.busy='';render();setTimeout(()=>openQuotation(id),650);
  }catch(e){S.busy='';toast(esc(e.message),'bad');render()}
}
async function reviewTrip(){   // 1C52: anyone with the Review right; everyone sees who reviewed it
  const t=S.trip;if(!t||S.reviewing)return;S.reviewing=true;host.querySelectorAll('[data-act="review"]').forEach(b=>{b.disabled=true;b.textContent='Saving…'});
  try{const d=await api('/api/quotation-trips/'+encodeURIComponent(t.id)+'/review',{method:'POST',body:{note:''}});S.trip=d.trip;const i=S.trips.findIndex(x=>x.id===t.id);if(i>=0)S.trips[i]=d.trip;S.reviewing=false;render();toast(`${I.check} Marked as reviewed — everyone can see it`,'good')}
  catch(e){S.reviewing=false;render();toast(esc(e.message),'bad')}
}
async function deleteTrip(){
  const t=S.trip;if(!t||!confirm('Delete '+t.tripNo+'?'))return;
  try{await api('/api/quotation-trips/'+encodeURIComponent(t.id),{method:'DELETE'});S.trips=S.trips.filter(x=>x.id!==t.id);S.trip=null;S.editing=false;S.mobileDetail=false;toast('Trip deleted');render()}
  catch(e){toast(esc(e.message),'bad')}
}
function refreshLorryRow(row){
  if(!row)return;const l=S.form.lorries[+row.dataset.lorry];if(!l)return;const p=L().parse(l.type);const words=l.type&&!p.known;
  row.classList.toggle('words',!!words);
  const ico=row.querySelector('.tr-lorry-ico');if(ico)ico.innerHTML=vIcon(p);
  const rd=row.querySelector('.tr-lorry-read');if(rd){rd.title=words?'Not a size or vehicle type the system knows — it is matched by its words':'';rd.innerHTML=words?'Matched by its words':p.known?`<b>${esc(p.label)}</b>${p.kind&&p.kind!=='lorry'?'':p.sized?'':' · add tonnes / feet'}`:''}
}
function wire(){/* 1C37: every handler is delegated once from the page (see bind) — nothing to attach after a render */}
// one set of listeners for the whole page: a re-render never adds a second handler to anything
function bind(){
  host.addEventListener('click',e=>{
    const t=e.target.closest('[data-ptab],[data-act],[data-trip],[data-filter],[data-step],[data-preset],[data-rmlorry],[data-qty],[data-trips],[data-recent],[data-openq],[data-openwo],[data-makewo],[data-opendl],[data-chkinv],[data-openinv],[data-reuse],[data-rmq],[data-htab],[data-sort]');
    if(!t||!host.contains(t)||t.disabled)return;
    const d=t.dataset;
    if(d.ptab!==undefined){readForm();S.presetTab=d.ptab;render();return}
    // 1C61: the same trip again — customer, route, vehicles and notes copied; a new validity date, a new number
    if(d.act==='dup'&&S.trip){const src=S.trip;S.form=Object.assign(blankTrip(),formOf(src),{id:'',validFrom:'',validUntil:''});S.trip=null;S.editing=true;S.conflict=null;S.gone=false;S.step=1;S.quotes=[];S.picks={};S.hist={};S.histTab=0;S.mobileDetail=true;render();
      toast('Copy of '+(src.tripNo||'the trip')+' — set the validity date, then Request trip');setTimeout(()=>host.querySelector('[name="validUntil"]')?.focus(),40);return}
    if(d.act==='new'){S.trip=null;S.form=blankTrip();S.editing=true;S.conflict=null;S.gone=false;S.step=1;S.quotes=[];S.picks={};S.hist={};S.histTab=0;S.mobileDetail=true;render();setTimeout(()=>host.querySelector('[name="customer"]')?.focus(),30)}
    else if(d.act==='back'){S.mobileDetail=false;if(!S.trip)S.editing=false;render()}
    else if(d.act==='swap'){readForm();[S.form.origin,S.form.destination]=[S.form.destination,S.form.origin];[S.form.originGeo,S.form.destinationGeo]=[S.form.destinationGeo,S.form.originGeo];S.form.route=null;render();updateRoute()}
    else if(d.act==='addlorry'){readForm();S.form.lorries.push({type:'',qty:1});render();const ins=host.querySelectorAll('[data-lf="type"]');ins[ins.length-1]?.focus()}
    else if(d.act==='conflictmine'&&S.conflict&&S.trip){readForm();S.trip={...S.trip,rev:S.conflict.rev};S.conflict=null;saveTrip()}   // 1C93
    else if(d.act==='conflicttheirs'&&S.trip){const id=S.trip.id;S.conflict=null;S.gone=false;S.editing=false;refresh().then(()=>{openTrip(id);toast('Their version is shown — your changes were dropped')})}
    else if(d.act==='gonenew'){readForm();S.trip=null;S.gone=false;S.conflict=null;saveTrip()}
    else if(d.act==='delete')deleteTrip();
    else if(d.act==='review')reviewTrip();
    else if(d.act==='newqr'&&S.trip&&window.BMRequestView&&BMRequestView.newQuoteRecord){const x=S.trip;   // 1C53: straight to a new quote record on this route
      BMRequestView.newQuoteRecord({origin:x.origin,destination:x.destination,originGeo:x.originGeo||null,destinationGeo:x.destinationGeo||null,project:x.project||'',fromTrip:{id:x.id,no:x.tripNo}})}
    else if(d.act==='useqr')useQuoteRecords();
    else if(d.act==='create')createQuotation();
    else if(d.act==='clearsearch'){S.q='';render()}
    else if(d.trip!==undefined&&!t.closest('.bmhc'))openTrip(d.trip);
    else if(d.filter!==undefined){S.filter=d.filter;render()}
    else if(d.sort!==undefined){S.sort=d.sort;render()}
    else if(d.step!==undefined){const n=+d.step;if(!S.trip&&n>1)return;const into=n===1&&S.step!==1&&S.trip;if(S.step===1)readForm();S.step=n;if(n===2&&!S.similar)loadSimilar();render();
      // 1C93: the trip's form starts from the trip as it is stored now, when nothing was typed in it yet — the list may be old
      // (what was typed is compared, not the road line the page draws itself)
      if(into&&!S.conflict&&!S.gone&&typedOf(S.form)===typedOf(formOf(S.trip))){const id=S.trip.id,was=S.trip.rev||0,snap=typedOf(S.form);
        refresh().then(()=>{if(S.step!==1||!S.trip||S.trip.id!==id)return;readForm();if(typedOf(S.form)!==snap||(S.trip.rev||0)===was)return;
          S.form=formOf(S.trip);render();toast(`Shows the latest version — ${esc(S.trip.revBy||'someone else')} changed it${whenTxt(S.trip.revAt)?' at '+esc(whenTxt(S.trip.revAt)):''}`)})}}
    else if(d.preset!==undefined){readForm();const v=d.preset;const ex=S.form.lorries.find(l=>L().key(L().parse(l.type))===L().key(L().parse(v)));if(ex)ex.qty=(ex.qty||1)+1;else{const empty=S.form.lorries.find(l=>!String(l.type).trim());if(empty)empty.type=v;else S.form.lorries.push({type:v,qty:1})}render()}
    else if(d.rmlorry!==undefined){readForm();S.form.lorries.splice(+d.rmlorry,1);render()}
    else if(d.recent!==undefined){readForm();const r=(S._recent||[])[+d.recent];   // 1C53: a route asked before
      if(r){S.form.origin=r.origin;S.form.destination=r.destination;S.form.originGeo=r.originGeo;S.form.destinationGeo=r.destinationGeo;S.form.route=null;render();
        if(S.form.originGeo&&S.form.destinationGeo)updateRoute();else ensureGeo()}}
    else if(d.trips!==undefined){readForm();S.form.trips=Math.max(1,Math.min(999,(parseInt(S.form.trips,10)||1)+(+d.trips)));render()}   // 1C52
    else if(d.qty!==undefined){readForm();const row=t.closest('[data-lorry]');const l=S.form.lorries[+row.dataset.lorry];l.qty=Math.max(1,Math.min(99,(l.qty||1)+(+d.qty)));render()}
    else if(d.openq!==undefined){e.preventDefault();openQuotation(d.openq)}
    else if(d.openwo!==undefined){e.preventDefault();try{window.BMWorkOrderView&&window.BMWorkOrderView.go({openWo:d.openwo})}catch(_){}}
    else if(d.makewo!==undefined){e.preventDefault();try{window.BMWorkOrderView&&window.BMWorkOrderView.go({fromQuote:d.makewo})}catch(_){}}   // 1C65
    else if(d.chkinv!==undefined){e.preventDefault();const [q,sp]=d.chkinv.split(':');if(!(window.BMNotify&&window.BMNotify.check(q,sp,(S.trip&&S.trip.tripNo)||'')))toast('Open AI Verification to check the invoice','bad')}   // 1C66
    else if(d.openinv!==undefined){e.preventDefault();window.BMNotify&&window.BMNotify.go('verification',d.openinv)}
    else if(d.opendl!==undefined){e.preventDefault();try{window.BMDeliveryView&&window.BMDeliveryView.go(d.opendl?{id:d.opendl}:{tripId:d.dltrip})}catch(_){}}
    else if(d.reuse!==undefined)reuse(d.reuse);
    else if(d.rmq!==undefined){S.quotes.splice(+d.rmq,1);render()}
    else if(d.htab!==undefined){S.histTab=+d.htab;render()}
  });
  host.addEventListener('input',e=>{
    const s=e.target.closest('[data-search]');if(!s)return;
    S.q=s.value;const pos=s.selectionStart;const list=host.querySelector('.tr-list');if(!list)return;list.innerHTML=listHtml();
    const n=host.querySelector('[data-search]');n.focus();try{n.setSelectionRange(pos,pos)}catch(_){}
  });
  host.addEventListener('change',e=>{
    const t=e.target;const d=t.dataset||{};
    if(d.lf==='type'){readForm();refreshLorryRow(t.closest('[data-lorry]'))}   // no re-render: a click that caused this blur must still land
    else if(t.name==='trips'&&t.closest('[data-form]')){readForm();render()}
    else if(d.files!==undefined){addFiles([...t.files]);t.value=''}
    else if(d.supname!==undefined){const q=S.quotes[+d.supname];if(q){q.supplier=t.value.trim();render()}}
    else if(d.pick!==undefined){const [qi,wi]=d.pick.split(':').map(Number);const q=S.quotes.filter(x=>x.state==='ready')[qi];const v=t.value;
      const k=q.key+':'+wi;S.picks[k]={...(S.picks[k]||{}),sel:v==='manual'||v==='none'?v:+v};render();if(v==='manual')host.querySelector(`[data-manual="${qi}:${wi}"]`)?.focus()}
    else if(d.manual!==undefined){const [qi,wi]=d.manual.split(':').map(Number);const q=S.quotes.filter(x=>x.state==='ready')[qi];const k=q.key+':'+wi;const v=parseFloat(t.value);S.picks[k]={sel:'manual',manual:v>0?Math.round(v*100)/100:null};render()}
  });
  host.addEventListener('submit',e=>{if(e.target.matches('[data-form]')){e.preventDefault();saveTrip()}});
  ['dragenter','dragover'].forEach(ev=>host.addEventListener(ev,e=>{const dz=e.target.closest&&e.target.closest('[data-drop]');if(dz){e.preventDefault();dz.classList.add('over')}}));
  host.addEventListener('dragleave',e=>{const dz=e.target.closest&&e.target.closest('[data-drop]');if(dz&&!dz.contains(e.relatedTarget))dz.classList.remove('over')});
  host.addEventListener('drop',e=>{const dz=e.target.closest&&e.target.closest('[data-drop]');if(!dz)return;e.preventDefault();dz.classList.remove('over');const fs=[...(e.dataTransfer&&e.dataTransfer.files||[])];if(fs.length)addFiles(fs)});
  host.addEventListener('keydown',e=>{const dz=e.target.closest&&e.target.closest('[data-drop]');if(dz&&(e.key==='Enter'||e.key===' ')){e.preventDefault();dz.querySelector('[data-files]')?.click()}});
}
window.BMTripRequests={mount,refresh:()=>host&&refresh(),routes:n=>host&&S?recentRoutes(n||8):[],exportCsv:()=>host?exportCsv():false,context:()=>host?context():null,open:id=>{if(!host||!(S.trips||[]).some(x=>x.id===id))return null;openTrip(id);return true}};   // null until the list is loaded
})();
