/* BoilerMech 1C39 — Work Orders (left navigation › Workspace › Work Orders).
   The subcontract work order that used to be typed in Excel, kept in BoilerMech:
     · list of work orders (search, Draft / Issued / Cancelled), numbers WO{yy}-{nnnn} given by the system
     · the form: supplier, delivery, order details, item lines (amount = qty × unit price), notes, terms, SST, totals
     · a supplier used before fills its address, GST no., contact and payment terms by itself
     · Import an Excel work order (.xls / .xlsx) — it becomes a draft; its letterhead and terms can become the standard
     · Issue (locks it), Revise (revision + 1, the issued copy is kept, "REVISED" is printed), Cancel, Duplicate
     · Print / PDF on A4 landscape like the Excel form: header on every page, Page n, totals and signatures on the last
   · 1C70: where each one has got to — job → work order → signed copy → delivery — in a small overview over the list
     (click a stage to see those), in each row, and as one strip on the work order (instead of four banners); and whether
     the work order still says what the manager approved in its job ("What differs", "Use the approved rates"). The
     supplier's invoice stays off the work order (taken off on request in 1C66 — AI Verification and Request show it).
   Server: backend/workorders.py (/api/quotation-workorders). Styles: workorders.css (scoped to .wo-app). */
(function(){
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uuid=()=>crypto.randomUUID?crypto.randomUUID():'10000000-1000-4000-8000-100000000000'.replace(/[018]/g,c=>(c^crypto.getRandomValues(new Uint8Array(1))[0]&15>>c/4).toString(16));
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const today=()=>{const d=new Date();return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)};
const localDay=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here — the kept time is UTC, so before 8 am it said yesterday
const localTime=v=>{const t=new Date(v||'');return !v||isNaN(t)?String(v||''):t.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const fmtDate=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${m[3]}-${MONTHS[+m[2]-1]}-${m[1]}`:(s||'')};
const num=v=>{if(v==null||v==='')return null;const n=Number(String(v).replace(/,/g,'').trim());return isFinite(n)?n:NaN};
const cur$=c=>!c||c==='MYR'?'RM':c;   // 1D40: RM on the screen like everywhere else; the work order itself (its totals, print and Excel) keeps MYR
const money=v=>v==null||!isFinite(v)?'':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const qtyTxt=v=>v==null||!isFinite(v)?'':Number(v).toLocaleString('en-MY',{maximumFractionDigits:4});
// 1C92: a unit price shows its own decimals (0.125, 0.333) — on the print qty × unit price = amount reads right
const price=v=>v==null||!isFinite(v)?'':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});
const me=()=>window.BM_CURRENT_USER||{};
const canEdit=()=>{const u=me();return u.role==='admin'||(u.permissions&&u.permissions.workorder==='edit')||!u.permissions};   // 1D21: by the right alone — a COO set to "view" was offered buttons the server refuses
const UOMS=['SET','LOT','UNIT','NOS','PCS','JOB','LS','M','M2','M3','KG','TON','TRIP','DAY','HOUR','MONTH'];
const CURRENCIES=['MYR','USD','SGD','IDR','THB','EUR','CNY','JPY','AUD','GBP'];
const I={
 quote:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h4"/><path d="M3 9h4M3 13h4"/></svg>',
 plus:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
 doc:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 11h7M9 15h7M9 19h4"/></svg>',
 up:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>',
 gear:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-2.7-1.1l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.6 1.6 0 0 0 3.6 15H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.1-2.7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.6 1.6 0 0 0 9 4.6V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 2.7 1.1l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1A1.6 1.6 0 0 0 19.4 9H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 2z"/></svg>',
 search:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
 print:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"><path d="M6 9V3h12v6M6 18H4v-7h16v7h-2M7 14h10v7H7z"/></svg>',
 lock:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 copy:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>',
 check:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5 10 17l9-10"/></svg>',
 back:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18 9 12l6-6"/></svg>',
 upArrow:'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 15 6-6 6 6"/></svg>',
 downArrow:'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
 edit:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 trash:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
 ban:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="m6 6 12 12"/></svg>',
 warn:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20L12 3zM12 10v4M12 17h.01"/></svg>'
};
let host=null,W=null;
function reset(){W={orders:[],loaded:false,nextNumber:'',settings:null,vendors:[],filter:'open',q:'',cur:null,dirty:false,busy:'',
  progress:{},stage:null,ovOff:lsGet('bm_wo_ov')==='0',curProg:null,jobCheck:null}}   // 1C53: opens on the open ones (draft + issued) · 1C70: progress
const lsGet=k=>{try{return localStorage.getItem(k)}catch(_){return null}};
async function api(path,opt={}){
  const o={cache:'no-store',credentials:'same-origin',...opt};
  if(o.body&&typeof o.body!=='string'&&!(o.body instanceof Blob)&&!(o.body instanceof ArrayBuffer)){o.body=JSON.stringify(o.body);o.headers={'Content-Type':'application/json',...(o.headers||{})}}
  const r=await fetch(path,o);let d={};try{d=await r.json()}catch(_){}
  if(!r.ok){const e=new Error(d.error||('Request failed ('+r.status+')'));e.status=r.status;throw e}
  return d;
}
function toast(msg,kind=''){let t=host.querySelector('.wo-toast');if(!t){t=document.createElement('div');t.className='wo-toast';t.setAttribute('role','status');host.append(t)}
  t.className='wo-toast on '+kind;t.innerHTML=msg;clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),kind==='bad'?7000:4200)}

/* ───────── page ───────── */
function mount(el){host=el;reset();el.innerHTML='';el.classList.add('wo-app');bind();render();refresh()}
async function refresh(){
  try{const [d,s,v,pr]=await Promise.all([api('/api/quotation-workorders'),api('/api/quotation-workorders/settings'),api('/api/quotation-workorders/vendors').catch(()=>({vendors:[]})),
      api('/api/quotation-workorders/progress').catch(()=>null)]);
    W.orders=d.orders||[];W.nextNumber=d.nextNumber||'';W.settings=s;W.vendors=v.vendors||[];W.loaded=true;setProgress(pr)}
  catch(e){W.loaded=true;W.loadError=e.message}
  render();
}
// 1C70 · where each work order has got to (job → work order → signed copy → delivery)
function setProgress(pr){if(!pr)return;W.progress=pr.progress||{}}
async function loadProgress(){try{setProgress(await api('/api/quotation-workorders/progress'))}catch(_){}}
const stats=()=>{const m=today().slice(0,7);const iss=W.orders.filter(o=>o.status==='Issued');
  return {draft:W.orders.filter(o=>o.status==='Draft').length,issuedMonth:iss.filter(o=>localDay(o.issuedAt).slice(0,7)===m).length,
    valueMonth:iss.filter(o=>localDay(o.issuedAt).slice(0,7)===m&&(o.currency||'MYR')==='MYR').reduce((a,o)=>a+(o.total||0),0)}};
// 1C47: issued work orders over the last six months (MYR value, one bar a month) — a glance for the manager
function trendHtml(){
  const months=[];const d=new Date();d.setDate(1);
  for(let i=5;i>=0;i--){const x=new Date(d.getFullYear(),d.getMonth()-i,1);months.push({key:x.getFullYear()+'-'+String(x.getMonth()+1).padStart(2,'0'),
    label:x.toLocaleString('en-GB',{month:'short'}),long:x.toLocaleString('en-GB',{month:'long',year:'numeric'}),value:0,n:0,other:0})}
  const by=Object.fromEntries(months.map(m=>[m.key,m]));
  for(const o of W.orders){if(o.status!=='Issued')continue;const m=by[String(o.issuedAt||'').slice(0,7)];if(!m)continue;
    if((o.currency||'MYR')==='MYR'){m.value+=Number(o.total)||0;m.n++}else m.other++}
  if(!months.some(m=>m.n||m.other))return '<div class="wo-trend"><div class="wo-trend-head"><h3>Issued per month <small>RM · last 6 months</small></h3></div><p class="wo-ov-none">Nothing issued in the last 6 months.</p></div>';
  const W0=300,H0=96,base=74,top=Math.max(...months.map(m=>m.value),1),bw=26,gap=(W0-bw*6)/6;
  const bars=months.map((m,i)=>{const x=gap/2+i*(bw+gap),h=m.value?Math.max(3,(base-8)*m.value/top):0,y=base-h,r=Math.min(4,h/2);
    const tip=`${m.long} · ${m.n} issued · RM ${money(m.value)}${m.other?` · ${m.other} in another currency`:''}`;
    const path=h?`M${x},${base}V${y+r}Q${x},${y} ${x+r},${y}H${x+bw-r}Q${x+bw},${y} ${x+bw},${y+r}V${base}Z`:'';
    return `<g class="wo-trend-m${i===5?' now':''}"><title>${esc(tip)}</title><rect x="${x-gap/2}" y="0" width="${bw+gap}" height="${H0}" fill="transparent"/>${path?`<path d="${path}"/>`:`<line x1="${x}" x2="${x+bw}" y1="${base-.5}" y2="${base-.5}"/>`}
      <text x="${x+bw/2}" y="${H0-4}" text-anchor="middle">${esc(m.label)}</text></g>`}).join('');
  const aria='Issued work orders by month, MYR: '+months.map(m=>`${m.long} RM ${money(m.value)} (${m.n})`).join('; ');
  const now=months[5];
  return `<div class="wo-trend"><div class="wo-trend-head"><h3>Issued per month <small>RM · last 6 months</small></h3><b>RM ${money(months.reduce((a,m)=>a+m.value,0))}</b></div>
    <svg viewBox="0 0 ${W0} ${H0}" role="img" aria-label="${esc(aria)}" preserveAspectRatio="xMidYMid meet"><line class="wo-trend-base" x1="0" x2="${W0}" y1="${base}" y2="${base}"/>${bars}</svg>
    <div class="wo-trend-foot">${esc(now.long)}: <b>${now.n} issued · RM ${money(now.value)}</b>${now.other?` · ${now.other} in another currency`:''}</div></div>`}
/* ───────── 1C70 · where the work orders stand ───────── */
const STAGE_TXT={Draft:'To issue','To sign':'To sign','To deliver':'To deliver','On the road':'On the road',Delivered:'Delivered',Cancelled:'Cancelled'};
const STAGE_HINT={Draft:'drafts — check them, then Issue','To sign':'issued — the signed copy is not kept yet','To deliver':'signed — no lorry planned for it yet','On the road':'a lorry planned or on its way',
  Delivered:'the lorry delivered'};
const JOBST={Finalized:'approved & locked','Manager Approved':'approved · waiting for the invoice','Manager Review':'with the manager','COO Review':'with the manager',Preparing:'being prepared'};
const DELIVERED=['Delivered','Closed'];
const stageOrder=()=>['Draft','To sign','To deliver','On the road','Delivered'];
const progOf=o=>(W.progress||{})[o.id]||null;
function stageOf(o){const p=progOf(o);if(p)return p.stage;return o.status==='Cancelled'?'Cancelled':o.status==='Draft'?'Draft':o.signed?'To deliver':'To sign'}
function overviewHtml(c){
  if(!W.loaded||!W.orders.length)return '';
  const live=W.orders.filter(o=>o.status!=='Cancelled');const n={};let unsigned=0;
  for(const o of live){const st=stageOf(o);n[st]=(n[st]||0)+1;if((progOf(o)||{}).unsigned)unsigned++}
  const head=`<div class="wo-ov-head"><b>Overview</b><span>${live.length} work order${live.length===1?'':'s'} · ${c.draft} draft${c.draft===1?'':'s'} · ${c.issuedMonth} issued this month${c.valueMonth?' · RM '+money(c.valueMonth):''}</span>
    <button type="button" class="wo-ov-tog" data-wo-ov aria-expanded="${!W.ovOff}" title="${W.ovOff?'Show':'Hide'} the overview">${W.ovOff?'Show ▾':'Hide ▴'}</button></div>`;
  if(W.ovOff)return `<section class="wo-ov off" aria-label="Work orders overview">${head}</section>`;
  const order=stageOrder();const max=Math.max(1,...order.map(k=>n[k]||0));
  const rows=order.map(k=>`<button type="button" class="wo-ov-row${W.stage===k?' on':''}" data-wo-stage="${esc(k)}" aria-pressed="${W.stage===k}" title="${esc(STAGE_HINT[k]||'')} — click to show them"><span>${esc(STAGE_TXT[k])}</span><i aria-hidden="true"><b class="${k==='Delivered'?'done':''}" style="width:${((n[k]||0)/max*100).toFixed(1)}%"></b></i><em>${n[k]||0}</em></button>`).join('');
  const warn=unsigned?`<button type="button" class="wo-ov-warn${W.stage==='~unsigned'?' on':''}" data-wo-stage="~unsigned" aria-pressed="${W.stage==='~unsigned'}">${I.warn}<span>${unsigned} on the road or delivered without a signed copy</span></button>`:'';
  return `<section class="wo-ov" aria-label="Work orders overview">${head}<div class="wo-ov-grid">
    <div class="wo-ov-card"><h3>Where they stand <small>click to show them</small></h3><div class="wo-ov-rows">${rows}</div>${warn}</div>
    <div class="wo-ov-card">${trendHtml()}</div>
    <div class="wo-ov-card">${suppliersHtml()}</div></div></section>`}
/** the suppliers given the most work in the last 12 months (issued work orders, MYR) — click one to list its work orders */
function suppliersHtml(){
  const from=new Date();from.setMonth(from.getMonth()-12);const cut=localDay(from.toISOString());const by=new Map();
  for(const o of W.orders){if(o.status!=='Issued'||(o.currency||'MYR')!=='MYR'||String(o.issuedAt||o.poDate||'').slice(0,10)<cut)continue;
    const k=String(o.supplier||'').trim();if(!k)continue;const x=by.get(k.toUpperCase())||{name:k,v:0,n:0};x.v+=Number(o.total)||0;x.n++;by.set(k.toUpperCase(),x)}
  const top=[...by.values()].sort((a,b)=>b.v-a.v).slice(0,5);const max=Math.max(1,...top.map(x=>x.v));
  return `<h3>By supplier <small>issued · last 12 months</small></h3>${top.length?`<div class="wo-ov-rows">${top.map(x=>`<button type="button" class="wo-ov-row sup" data-wo-sup="${esc(x.name)}" title="${esc(x.name)} — ${x.n} work order${x.n===1?'':'s'}, RM ${money(x.v)} · click to list them"><span>${esc(x.name)}</span><i aria-hidden="true"><b style="width:${(x.v/max*100).toFixed(1)}%"></b></i><em>RM ${money(x.v)}<small>${x.n}</small></em></button>`).join('')}</div>`:'<p class="wo-ov-none">No issued work order in the last 12 months.</p>'}`}
/** each row: where it has got to — issued · signed copy · delivered — and how long it has waited */
function stageLine(o){const p=progOf(o);if(!p||o.status==='Cancelled')return '';
  const dls=p.deliveries||[],nd=dls.filter(d=>DELIVERED.includes(d.status)).length,all=dls.length>0&&nd===dls.length;
  const steps=[['Issued',o.status==='Issued',false],['Signed copy',!!o.signed,false],['Delivered',all,dls.length>0&&!all]];
  const wait=p.stage==='On the road'&&nd?` · ${nd} of ${dls.length} delivered`   // two lorries, one there
    :['Draft','To sign','To deliver','On the road'].includes(p.stage)&&p.days>=1?` · ${p.days} day${p.days===1?'':'s'}`:'';
  const late=p.days>7&&['Draft','To sign'].includes(p.stage);
  return `<span class="wo-prog st-${esc(p.stage.replace(/\s+/g,'-').toLowerCase())}${late?' late':''}" title="${esc(steps.map(([l,d,h])=>(d?'✓ ':h?'… ':'○ ')+l).join('\n'))}"><span class="wo-dots" aria-hidden="true">${steps.map(([l,d,h])=>`<i class="${d?'on':h?'half':''}"></i>`).join('')}</span>${esc(STAGE_TXT[p.stage]||p.stage)}${wait}</span>`}
/** the work order no longer says what the manager approved in its job (another rate, quantity or line) */
function diffChip(o){const p=progOf(o);const d=p&&p.job&&p.job.diff;if(d==null||Math.abs(d)<0.01)return '';
  return `<span class="wo-diffchip" title="${esc(`${money(Math.abs(d))} ${d>0?'more':'less'} than approved in ${p.job.number} (before SST) — open it and press “What differs”`)}">≠ job ${d>0?'+':'−'}${money(Math.abs(d))}</span>`}
function render(){
  const c=stats();const st=W.settings;const noLetter=st&&!st.letterhead?.company;
  const tst=host.querySelector('.wo-toast');   // 1C43: a message shown just before the page is redrawn stays on screen
  host.innerHTML=`
  <header class="wo-hero wo-hero70">
    <div class="wo-hero-text"><div class="wo-eyebrow">${I.doc}<span>Workspace · Work Orders</span></div>
      <h1>Work <em>orders</em></h1>
      <p>One for each supplier of a job, made when the job is approved. Check it, issue it, print it, and keep the signed copy.</p></div>
    <div class="wo-hero-side">
      <div class="wo-hero-btns">
        <button type="button" class="wo-btn" data-act="settings" title="Letterhead and standard terms">${I.gear}<span>Letterhead &amp; terms</span></button>
        <label class="wo-btn ${canEdit()?'':'disabled'}" title="A new work order from a file: an Excel work order, or the items of any Excel, CSV or PDF (a quotation, a BOQ)">${I.up}<span>Import Excel / PDF</span><input type="file" accept=".xls,.xlsx,.csv,.pdf" data-import hidden ${canEdit()?'':'disabled'}></label>
        <button type="button" class="wo-btn" data-act="new" ${canEdit()?'':'disabled title="Job edit access required"'} title="A work order without a job — only for work that was not quoted (urgent, or a fixed repeat rate)">${I.plus}<span>Blank work order</span></button>
        <button type="button" class="wo-btn primary lg" data-act="fromquote" ${canEdit()?'':'disabled'} title="A work order from an approved job — its supplier, lines and rates">${I.quote}<span>From approved job</span></button></div>
    </div>
  </header>
  ${overviewHtml(c)}
  ${noLetter?`<div class="wo-banner">${I.warn}<div><b>Set the letterhead and the standard terms once</b><span>Import one of your Excel work orders — its letterhead and T &amp; C can become the standard — or type them in Letterhead &amp; terms.</span></div><button type="button" class="wo-btn sm" data-act="settings">Open</button></div>`:''}
  <div class="wo-body ${W.cur?'detail-open':''}">
    <aside class="wo-list" aria-label="Work orders">${listHtml()}</aside>
    <section class="wo-detail" aria-live="polite">${detailHtml()}</section>
  </div>`;
  if(tst)host.append(tst);
  autosize();attachJobs();
}
// 1C64: one lorry, several jobs (projects / drops) — the work order's amount shared between them (bm_jobs.js)
let jobsEd=null;
function attachJobs(){jobsEd=null;const J=window.BMJobs,box=host.querySelector('[data-wojobs]'),w=W.cur;if(!J||!box||!w)return;
  const t=totals(w);
  jobsEd=J.editor(box,{jobs:w.jobs||[],stops:w.stops||[],split:w.split||'auto',totalKm:null,amount:t.subtotal||null,readOnly:ro(),
    title:'Jobs on this lorry',hint:'One work order for a lorry carrying several jobs (projects, or drops at different places): list them — the amount before SST is shared between them, and the share prints with the work order.',
    firstJob:()=>({project:((w.lines||[]).find(l=>l.projectNo)||{}).projectNo||''}),
    onChange:({jobs,split})=>{w.jobs=jobs;w.split=split;W.dirty=true;paintHeader&&paintHeader()}})}
// 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last month" …
// 1C71: where it stands is searchable too — "unsigned work orders", "on the road", "delivered to sibu", "to issue"
const STAGE_WORDS={Draft:'to issue draft not issued','To sign':'to sign unsigned not signed','To deliver':'to deliver no lorry yet','On the road':'on the road on the way',Delivered:'delivered',Cancelled:'cancelled'};
const woRec=o=>({origin:o.origin||'',destination:o.destination||'',date:o.poDate||localDay(o.issuedAt||o.createdAt),
  text:[o.woNo,o.supplier,o.vendorNo,o.requestor,o.firstLine,o.source&&o.source.number,o.origin,o.destination,...(o.projects||[]),
    STAGE_WORDS[stageOf(o)]||'',progOf(o)?.unsigned?'unsigned not signed':'']});
let SSW={P:null,back:0};
function visibleOrders(){
  const q=W.q.trim().toLowerCase();
  let t=W.orders.slice();
  if(W.filter==='open')t=t.filter(o=>o.status!=='Cancelled');else if(W.filter!=='all')t=t.filter(o=>o.status===W.filter);
  if(W.stage)t=t.filter(o=>W.stage==='~unsigned'?!!(progOf(o)||{}).unsigned:stageOf(o)===W.stage);   // 1C70: a stage picked in the overview
  SSW={P:null,back:0};
  if(q&&window.BMSmartSearch){const r=window.BMSmartSearch.filter(t,W.q,woRec,{own:'workorder'});t=r.rows;SSW={P:r.P,back:r.back}}
  else if(q)t=t.filter(o=>[o.woNo,o.supplier,o.vendorNo,o.requestor,o.firstLine,o.source&&o.source.number,...(o.projects||[])].join(' ').toLowerCase().includes(q));
  return t}
// 1C44: the register as a CSV for Excel — the work orders the list shows (its filter and search), one row each
const csvCell=v=>{v=String(v??'');if(/^[=+\-@\t\r]/.test(v)&&!/^[-+]?\d[\d,]*(\.\d+)?$/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"'};
function exportCsv(){
  if(!W.loaded){toast('The work orders are still loading','bad');return false}
  const t=visibleOrders();if(!t.length){toast('No work order to export','bad');return false}
  const head=['WO No.','Revision','Status','Where it is','WO Date','Supplier','Vendor No.','Requestor','Project No.','Items','Currency','Subtotal','SST','Total','From job','Against the job','Signed copy','Delivery','First item','Issued at','Updated at','Updated by'];
  const rows=t.map(o=>{const p=progOf(o)||{};const dls=p.deliveries||[];const jd=p.job&&p.job.diff;
    return [o.woNo,o.revision||0,o.status,STAGE_TXT[stageOf(o)]||stageOf(o),o.poDate||'',o.supplier||'',o.vendorNo||'',o.requestor||'',(o.projects||[]).join('; '),o.items||0,o.currency||'MYR',
    (Number(o.subtotal!=null?o.subtotal:o.total)||0).toFixed(2),(Number(o.sst)||0).toFixed(2),(Number(o.total)||0).toFixed(2),o.source&&o.source.number||'',jd==null?'':Math.abs(jd)<0.01?'same':(jd>0?'+':'-')+Math.abs(jd).toFixed(2),o.signed?'Yes':'',
    dls.map(d=>(d.no||'')+' '+(d.status||'')).join('; '),o.firstLine||'',localDay(o.issuedAt),localDay(o.updatedAt),o.updatedBy||'']});
  const csv='\ufeff'+[head,...rows].map(r=>r.map(csvCell).join(',')).join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  a.download='work_orders_'+today()+'.csv';document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1500);
  toast(`${I.check} ${t.length} work order${t.length===1?'':'s'} exported`,'good');return true}
// 1C49: what this page shows, for the chat (Ollie) — the open work order, or the list as filtered
function context(){
  const w=W.cur;
  if(w){const t=totals(w);const h=w.header||{};
    return {label:'Work order '+(w.woNo||'(new)')+(w.status?' · '+w.status:''),facts:{page:'Work Orders',openWorkOrder:{
      woNo:w.woNo||null,id:w.id||null,status:w.status,revision:w.revision||0,unsaved:!!(w.isNew||W.dirty),supplier:h.supplier||'',vendorNo:h.vendorNo||'',
      attn:h.attn||'',poDate:w.poDate||h.poDate||'',requestor:h.requestor||w.requestor||'',currency:h.currency||'MYR',paymentTerms:h.paymentTerms||'',
      fromQuotation:w.source&&w.source.number?{number:w.source.number,ref:'quote:'+w.source.id}:null,signedCopy:w.signedCopy?{name:w.signedCopy.name,at:w.signedCopy.at,by:w.signedCopy.by}:null,
      lines:(w.lines||[]).filter(l=>String(l.description||'').trim()).slice(0,40).map(l=>({project:l.projectNo||'',description:String(l.description).replace(/\s+/g,' ').slice(0,160),
        qty:l.qty,uom:l.uom,unitPrice:l.unitPrice,amount:lineAmount(l)})),
      totals:{subtotal:t.subtotal,sst:t.sst,total:t.total,items:t.items},issuedAt:w.issuedAt||null,earlierIssuedCopies:(w.revisions||[]).length,
      // 1C70: where it has got to, and whether it still says what was approved in its job
      whereItIs:W.extrasFor===w.id&&W.curProg?{stage:STAGE_TXT[W.curProg.stage]||W.curProg.stage,waitingDays:W.curProg.days,deliveries:(W.curProg.deliveries||[]).map(d=>({no:d.no,status:d.status,date:d.date}))}:null,
      againstTheJob:W.extrasFor===w.id&&W.jobCheck&&W.jobCheck.diff!=null?{job:W.jobCheck.job.number,approvedBeforeSst:W.jobCheck.approved,workOrderBeforeSst:W.jobCheck.amount,difference:W.jobCheck.diff,
        lines:(W.jobCheck.lines||[]).slice(0,12).map(x=>({what:x.what,line:x.description,approved:x.job?x.job.amount:null,workOrder:x.wo?x.wo.amount:null}))}:null}}}}
  const t=visibleOrders();const n=s=>W.orders.filter(o=>o.status===s).length;
  return {label:'Work Orders · list',facts:{page:'Work Orders',list:{loaded:W.loaded,shown:t.length,filter:W.filter,search:W.q,
    counts:{all:W.orders.length,draft:n('Draft'),issued:n('Issued'),cancelled:n('Cancelled')},nextNumber:W.nextNumber||'',
    whereTheyStand:Object.fromEntries(stageOrder().map(k=>[STAGE_TXT[k],W.orders.filter(o=>o.status!=='Cancelled'&&stageOf(o)===k).length])),stageShown:W.stage||null,
    workOrders:t.slice(0,25).map(o=>({woNo:o.woNo,status:o.status,supplier:o.supplier,poDate:o.poDate||'',currency:o.currency||'MYR',total:o.total,
      fromQuotation:o.source&&o.source.number||null,signed:!!o.signed,issuedAt:localDay(o.issuedAt),whereItIs:STAGE_TXT[stageOf(o)]||stageOf(o),
      againstTheJob:((progOf(o)||{}).job||{}).diff??null}))}}}}
const ago=iso=>{if(!iso)return '';const t=new Date(iso),n=new Date();if(isNaN(t))return '';if(t.toDateString()===n.toDateString())return t.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});
  const y=new Date(n);y.setDate(n.getDate()-1);if(t.toDateString()===y.toDateString())return 'yesterday';return t.toLocaleDateString('en-GB',{day:'2-digit',month:'short'})};
function whoRows(o){const c=o.createdBy||'',u=o.updatedBy||'';const a=[];if(c)a.push('By '+c);
  if(o.updatedAt&&(o.updatedAt!==o.createdAt||!c))a.push((u&&u!==c?'Edited by '+u:c?'Edited':'By '+(u||'—'))+' · '+ago(o.updatedAt));
  return a.length?a.map(x=>`<small>${esc(x)}</small>`).join(''):'<span class="wo-muted">—</span>'}
function whoTitle(o){return [o.createdBy?'Created by '+o.createdBy+(o.createdAt?' · '+new Date(o.createdAt).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):''):'',o.updatedBy?'Last change by '+o.updatedBy+(o.updatedAt?' · '+new Date(o.updatedAt).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):''):''].filter(Boolean).join('\n')}
function listHtml(){
  const q=W.q.trim().toLowerCase();
  const t=visibleOrders();
  const n=k=>k==='all'?W.orders.length:k==='open'?W.orders.filter(o=>o.status!=='Cancelled').length:W.orders.filter(o=>o.status===k).length;
  const seg=(k,l)=>`<button type="button" class="${W.filter===k?'on':''}" data-filter="${k}" aria-pressed="${W.filter===k}">${l}<span>${W.loaded?n(k):'·'}</span></button>`;
  let h=`<div class="wo-list-panel"><div class="wo-list-title"><h3>Work orders</h3><small>${W.loaded?`${W.orders.length} in BoilerMech${W.nextNumber?' · next '+esc(W.nextNumber):''}`:'Loading…'}</small></div>
    <label class="wo-search">${I.search}<input type="search" placeholder="WO no., supplier, project, or “subang to sibu”…" value="${esc(W.q)}" data-search aria-label="Search work orders" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important"></label>
    ${window.BMSmartSearch&&SSW.P?window.BMSmartSearch.chips(SSW.P,SSW.back):''}
    ${W.stage?`<div class="wo-stagechip"><span>Showing: <b>${esc(W.stage==='~unsigned'?'without a signed copy':STAGE_TXT[W.stage]||W.stage)}</b></span><button type="button" class="wo-link" data-wo-stage="${esc(W.stage)}" aria-label="Show all again">Show all</button></div>`:''}
    <div class="wo-seg" role="group" aria-label="Show">${seg('open','Open')}${seg('Draft','Draft')}${seg('Issued','Issued')}${seg('Cancelled','Cancelled')}${seg('all','All')}</div><div class="wo-cards" role="table" aria-label="Work orders">`;
  if(!W.loaded)h+='<div class="wo-skel"></div><div class="wo-skel"></div>';
  else if(W.loadError)h+=`<div class="wo-empty-list bad">${esc(W.loadError)}</div>`;
  else if(!t.length)h+=W.orders.length?'<div class="wo-empty-list">No work order matches.</div>':`<div class="wo-empty-list">${I.doc}<b>No work orders yet</b><span>Create one, start from an approved job, or import an Excel work order.</span>${canEdit()?`<button type="button" class="wo-btn primary" data-act="new">${I.plus}<span>Create work order</span></button>`:''}</div>`;
  if(W.loaded&&t.length)h+=`<div class="wo-row-head" role="row"><span role="columnheader">WO No.</span><span role="columnheader">Supplier · first item</span><span role="columnheader">Project</span><span role="columnheader">Status</span><span role="columnheader" class="r">Total</span><span role="columnheader">Last change</span><span role="columnheader" class="r">Actions</span></div>`;
  const e=canEdit();
  // 1D02: 20 work orders a page; another filter or search starts at the first page
  const sig=[W.filter,q,W.stage||''].join('|');if(W.pageSig!==sig){W.pageSig=sig;W.page=1}
  const pages=Math.max(1,Math.ceil(t.length/PAGE));W.page=Math.min(Math.max(1,W.page||1),pages);
  for(const o of t.slice((W.page-1)*PAGE,W.page*PAGE)){
    const del=neverIssued(o)?['del','Delete the draft',I.trash]:o.status==='Cancelled'?(o.signed?null:['del','Delete this cancelled work order',I.trash]):['del','Cancel this work order (it is kept)',I.ban];
    const ed=e&&o.status==='Draft'?'Edit':'Open';
    h+=`<div class="wo-card st-${(o.status||'').toLowerCase()} ${W.cur&&W.cur.id===o.id?'on':''}" role="row" data-open="${esc(o.id)}">
      <span class="wo-c-no" role="cell"><button type="button" class="wo-no" data-open="${esc(o.id)}" aria-label="Open ${esc(o.woNo)}">${esc(o.woNo)}${o.revision?`<em>R${o.revision}</em>`:''}</button><small>${fmtDate(o.poDate)}</small></span>
      <span class="wo-c-sup" role="cell"><b class="wo-card-sup">${esc(o.supplier||'—')}</b><span class="wo-card-line">${esc(o.firstLine||'')}</span></span>
      <span class="wo-c-proj" role="cell">${(o.projects||[]).length?o.projects.slice(0,3).map(esc).join(', ')+(o.projects.length>3?' +'+(o.projects.length-3):''):'<span class="wo-muted">—</span>'}</span>
      <span class="wo-c-st" role="cell"><span class="wo-card-tags">${chip(o.status)}${window.BMReview?BMReview.badge(o):''}${o.source&&o.source.number?`<span class="wo-qchip" title="From job ${esc(o.source.number)}">${esc(o.source.number)}</span>`:''}${diffChip(o)}</span>${stageLine(o)}</span>
      <span class="wo-c-tot" role="cell"><b>${esc(cur$(o.currency))} ${money(o.total)}</b><small>${o.items||0} item${o.items===1?'':'s'}</small></span>
      <span class="wo-c-who" role="cell" title="${esc(whoTitle(o))}">${whoRows(o)}</span>
      <span class="wo-c-act" role="cell">
        <button type="button" class="wo-ib" data-lact="edit" data-id="${esc(o.id)}" title="${ed} ${esc(o.woNo)}" aria-label="${ed} ${esc(o.woNo)}">${I.edit}</button>
        ${e?`<button type="button" class="wo-ib" data-lact="dup" data-id="${esc(o.id)}" title="Duplicate — a new draft with the same supplier and items" aria-label="Duplicate ${esc(o.woNo)}">${I.copy}</button>`:''}
        <button type="button" class="wo-ib" data-lact="print" data-id="${esc(o.id)}" title="Print / PDF" aria-label="Print ${esc(o.woNo)}">${I.print}</button>
        ${e&&del?`<button type="button" class="wo-ib danger" data-lact="${del[0]}" data-id="${esc(o.id)}" title="${del[1]}" aria-label="${del[1]} ${esc(o.woNo)}">${del[2]}</button>`:''}
      </span>
    </div>`;
  }
  h+='</div>';
  if(W.loaded&&pages>1)h+=`<nav class="wo-pager" aria-label="Pages of work orders"><button type="button" class="wo-btn sm" data-wo-page="${W.page-1}" ${W.page<=1?'disabled':''}>Previous</button><span>${(W.page-1)*PAGE+1}–${Math.min(t.length,W.page*PAGE)} of ${t.length} · page ${W.page} of ${pages}</span><button type="button" class="wo-btn sm" data-wo-page="${W.page+1}" ${W.page>=pages?'disabled':''}>Next</button></nav>`;
  return h+'</div>';
}
const PAGE=20;
const chip=s=>`<span class="wo-chip ${(s||'').toLowerCase()}">${s==='Issued'?I.lock:''}${esc(s||'')}</span>`;

/* ───────── the form ───────── */
function blank(){
  const s=W.settings||{};const u=me();
  return {id:'',woNo:W.nextNumber||'',autoNo:W.nextNumber||'',revision:0,status:'Draft',isNew:true,
    header:{vendorNo:'',supplier:'',address:'',gstRegNo:'',yourReference:'',deliveryDate:'',shipTo:'',shipAddress:'',attn:'',tel:'',fax:'',
      poDate:today(),prNo:'',requestor:'',issuedBy:u.displayName||u.username||'',currency:'MYR',paymentTerms:''},
    lines:[newLine()],headNote:'',notes:'',terms:s.terms||'',sstMode:'none',sstPercent:0,sstAmount:0,supplierAcceptance:s.supplierAcceptance!==false};
}
function newLine(prev){const p=prev||{};return {id:uuid(),itemCode:p.itemCode||(W.settings&&W.settings.itemCode)||'',description:'',taxCode:p.taxCode||'',taskNo:p.taskNo||'',projectNo:p.projectNo||'',uom:p.uom||'SET',qty:'',unitPrice:'',amount:null}}   // 1C56: a new item repeats the codes of the one above
function lineAmount(l){const q=num(l.qty),p=num(l.unitPrice);return q!=null&&p!=null&&isFinite(q)&&isFinite(p)?Math.round(q*p*100)/100:null}
function totals(wo){const lines=wo.lines||[];const sub=Math.round(lines.reduce((a,l)=>a+(lineAmount(l)||0),0)*100)/100;const qty=lines.reduce((a,l)=>a+(num(l.qty)||0),0);
  const sst=wo.sstMode==='percent'?Math.round(sub*(num(wo.sstPercent)||0))/100:wo.sstMode==='amount'?Math.round((num(wo.sstAmount)||0)*100)/100:0;
  return {items:lines.filter(l=>String(l.description||'').trim()).length,qty,subtotal:sub,sst,total:Math.round((sub+sst)*100)/100}}
const ro=()=>!W.cur||W.cur.status!=='Draft'||!canEdit();
// 1C45: the signed copy of an issued work order — printed, signed, then a scan or a photo kept with it
const signedUrl=(w,rev)=>'/api/quotation-workorders/'+encodeURIComponent(w.id)+'/signed-copy'+(rev!=null?'?revision='+encodeURIComponent(rev):'');
/** 1C70: the work-order step of the strip — issued (when, by whom), the signed copy kept or still to upload */
function signedHtml(w){
  const sc=w.signedCopy,up=canEdit()&&w.status==='Issued';
  const input=label=>`<label class="wo-btn sm ${sc?'ghost':'primary'} ${W.busy==='signed'?'disabled':''}" title="A PDF, JPG or PNG, up to 15 MB">${W.busy==='signed'?'Uploading…':label}<input type="file" accept=".pdf,image/*" data-signed hidden ${W.busy?'disabled':''}></label>`;
  const sub=sc?`<span class="ok">${I.check} Signed copy kept · ${esc(fmtDate(localDay(sc.at)))}${sc.by?' · '+esc(sc.by):''}</span>`
    :'<span class="warn">Not signed yet — print it, have it signed, then keep the scan or a photo here</span>';
  const btns=(sc?`<a class="wo-btn sm ghost" href="${signedUrl(w)}" target="_blank" rel="noopener">View</a>`:'')+(up?input(sc?'Replace':'Upload the signed copy'):'');
  return {sub,btns,done:!!sc}}
/* 1C70 · where this work order is — one strip instead of four banners: the job (and whether the work order still says
   what was approved there), the work order (issued, signed copy) and the delivery. (The supplier's invoice stays off the
   work order — taken off on request in 1C66.) */
function progressHtml(w){
  if(!w)return '';
  const mine=w.id&&W.extrasFor===w.id,pr=mine?W.curProg:null,jc=mine?liveCheck():null;
  const src=w.source&&w.source.kind==='quotation'?w.source:null,e=canEdit();
  const step=(state,label,main,sub,btns)=>`<li class="${state}"><i aria-hidden="true">${state==='done'?I.check:state==='warn'||state==='bad'?'!':''}</i><div><small>${label}</small><b>${main}</b>${sub?`<span>${sub}</span>`:''}${btns?`<div class="wo-pg-btns">${btns}</div>`:''}</div></li>`;
  // 1 · the job it was made from
  let s1;
  if(src){const st=(pr&&pr.job&&pr.job.status)||(jc&&jc.job&&jc.job.status)||'';let check='',state='done';
    if(jc&&jc.gone){check='<span class="bad">The job was deleted</span>';state='warn'}
    else if(jc&&jc.note)check=esc(jc.note);
    else if(jc&&jc.diff!=null){if(Math.abs(jc.diff)<0.01)check=`<span class="ok">${I.check} The same as approved · ${esc(cur$(jc.currency))} ${money(jc.approved)} before SST</span>`;
      else{state='warn';check=`<span class="warn">${esc(cur$(jc.currency))} ${money(Math.abs(jc.diff))} ${jc.diff>0?'more':'less'} than approved (${esc(cur$(jc.currency))} ${money(jc.approved)} before SST)</span>`}}
    else if(w.isNew)check='The supplier, lines, rates and quantities come from it — check them, then save';
    s1=step(state,'Job',`${esc(src.number||'Job')}${st?' · '+esc(JOBST[st]||st):''}`,check,
      `<button type="button" class="wo-btn sm ghost" data-openq="${esc(src.id)}">Open the job</button>${jc&&(jc.lines||[]).length?'<button type="button" class="wo-btn sm" data-wo-diff>What differs</button>':''}`)}
  else s1=step('none','Job','Not made from a job','Normally the manager approves a job and its work order is made by itself — use this only for work that was not quoted',w.isNew&&e?'<button type="button" class="wo-btn sm ghost" data-act="fromquote">From approved job</button>':'');
  // 2 · the work order
  let s2;
  if(w.isNew)s2=step('now','Work order','Not saved yet','Check it, then save — then Issue');
  else if(w.status==='Draft')s2=step('now','Work order',w.revision?`Revision ${w.revision} · draft`:'Draft',w.revision?`${w.revisionNote?esc(w.revisionNote)+' · ':''}“REVISED” is printed on it — change it, then Issue it again`
    :w.autoFromApproval&&w.status==='Draft'?'Made by itself when the job was approved — check it, then Issue':'Check it, then Issue — it is locked then, ready to print and sign');
  else if(w.status==='Cancelled')s2=step('bad','Work order','Cancelled',esc(w.cancelReason||''));
  else{const sg=signedHtml(w);s2=step(sg.done?'done':'now','Work order',`Issued${w.issuedAt?' '+esc(fmtDate(localDay(w.issuedAt))):''}${w.issuedBy?' · '+esc(w.issuedBy):''}${w.revision?' · revision '+w.revision:''}`,sg.sub,sg.btns)}
  // 3 · the lorry
  let s3='';
  if(!w.isNew&&w.status!=='Cancelled'){const dls=pr?pr.deliveries||[]:[];const done=dls.length>0&&dls.every(d=>DELIVERED.includes(d.status));const can=w.status==='Issued'&&!!window.BMDeliveryView;
    s3=step(done?'done':dls.length?'now':'','Delivery',dls.length?dls.map(d=>`${esc(d.no||'Delivery')} · ${esc(d.status)}`).join(', '):'Not planned yet',
      dls.length?dls.map(d=>[d.date?fmtDate(d.date):'',d.plate,d.pod?'proof of delivery in':''].filter(Boolean).map(esc).join(' · ')).join(' / '):(w.status==='Issued'?'The lorry, its times and the driver’s photos':'After it is issued'),
      can?(dls.length?dls.map(d=>`<button type="button" class="wo-btn sm ghost" data-wo-dl="${esc(d.id)}">Open ${esc(d.no||'')}</button>`).join(''):`<button type="button" class="wo-btn sm" data-wo-delivery="${esc(w.woNo)}">${I.plus}<span>Plan the delivery</span></button>`):'')}
  return `<section class="wo-pg" data-wo-pg aria-label="Where this work order is"><ol>${s1}${s2}${s3}</ol></section>`}
function paintProgress(){const el=host&&host.querySelector('[data-wo-pg]');if(el&&W.cur)el.outerHTML=progressHtml(W.cur)}
/* 1C70 · the work order as it is now (typed, not saved yet too) against the lines the manager approved in its job — the
   same matching as the server's (workorders.job_check): by the first line of the description; the discount line by itself */
const dkey=v=>String(v||'').split('\n')[0].replace(/\s+/g,' ').trim().toLowerCase();
function jobDiff(w,jc){if(!w||!jc||!Array.isArray(jc.approvedLines)||jc.approved==null)return null;
  const have=(w.lines||[]).map((l,i)=>({l,i,a:lineAmount(l)}));const used=new Set();const out=[];
  for(const x of jc.approvedLines){const k=dkey(x.description);
    const h=have.find(y=>!used.has(y.i)&&(dkey(y.l.description)===k||(x.discount&&dkey(y.l.description).startsWith('less discount'))));
    if(!h){out.push({what:'missing',description:String(x.description).split('\n')[0],job:x});continue}
    used.add(h.i);const a=h.a==null?0:h.a,q=num(h.l.qty);
    if(Math.abs(a-x.amount)>=0.005||Math.abs((isFinite(q)?q||0:0)-x.qty)>1e-6||(!x.discount&&String(h.l.uom||'').trim().toUpperCase()!==String(x.uom||'').toUpperCase()))
      out.push({what:'changed',description:String(x.description).split('\n')[0],job:x,wo:{qty:h.l.qty,uom:h.l.uom,rate:h.l.unitPrice,amount:a,no:h.i+1}})}
  for(const h of have)if(!used.has(h.i)&&h.a)out.push({what:'added',description:String(h.l.description||'').split('\n')[0].slice(0,160),wo:{qty:h.l.qty,uom:h.l.uom,rate:h.l.unitPrice,amount:h.a,no:h.i+1}});
  const amount=totals(w).subtotal;return {...jc,lines:out,amount,diff:Math.round((amount-jc.approved)*100)/100}}
const liveCheck=()=>{const w=W.cur;const jc=w&&w.id&&W.extrasFor===w.id?W.jobCheck:null;return jc&&jc.approvedLines?jobDiff(w,jc)||jc:jc};
/* 1C70 · What differs: the work order against the lines the manager approved for this supplier in its job */
function diffDialog(){const jc=liveCheck(),w=W.cur;if(!jc||!w||!jc.lines)return;
  const cur=esc(cur$(jc.currency)),f=v=>v==null||v===''?'—':money(Number(v)),fr=v=>v==null||v===''?'—':price(Number(v));
  const rows=jc.lines.map(x=>{const j=x.job,o=x.wo;const dd=(o?Number(o.amount):0)-(j?Number(j.amount):0);
    const what=x.what==='changed'?'Changed':x.what==='added'?'Only in the work order':'Not in the work order';
    return `<tr class="${x.what}"><td><b>${esc(x.description)}</b><small>${what}${o&&o.no?' · item '+o.no:''}</small></td>
      <td>${j?`${qtyTxt(Number(j.qty))} ${esc(j.uom||'')} × ${fr(j.rate)}<br><b>${f(j.amount)}</b>`:'—'}</td>
      <td>${o?`${qtyTxt(Number(o.qty))} ${esc(o.uom||'')} × ${fr(o.rate)}<br><b>${f(o.amount)}</b>`:'—'}</td>
      <td class="${dd>0?'up':dd<0?'down':''}">${dd?(dd>0?'+':'−')+money(Math.abs(dd)):'—'}</td></tr>`}).join('');
  const canFix=w.status==='Draft'&&canEdit()&&jc.lines.some(x=>x.what==='changed');
  const ov=sheet(`${w.woNo} against ${jc.job.number||'its job'}`,`<p class="wo-muted">Approved in ${esc(jc.job.number||'the job')} for ${esc(jc.job.supplier||'this supplier')}: <b>${cur} ${money(jc.approved)}</b> before SST · this work order <b>${cur} ${money(jc.amount)}</b> (${jc.diff>0?'+':'−'}${money(Math.abs(jc.diff))}).</p>
    <div class="wo-cmp-wrap"><table class="wo-cmp wo-jc"><thead><tr><th>Line</th><th>Approved in the job</th><th>This work order</th><th>Difference</th></tr></thead><tbody>${rows}</tbody></table></div>
    ${w.status==='Draft'?'':'<p class="wo-muted">An issued work order is changed with Revise.</p>'}`,
    `<button type="button" class="wo-btn ghost" data-close>Close</button>${canFix?`<button type="button" class="wo-btn primary" data-fixrates>${I.check}<span>Use the approved rates</span></button>`:''}`);
  ov.addEventListener('click',e=>{if(e.target.closest('[data-fixrates]')){ov.remove();useApproved()}})}
function useApproved(){const jc=liveCheck(),w=W.cur;if(!jc||!w||ro())return;let n=0;
  for(const x of jc.lines){if(x.what!=='changed'||!x.wo||!x.job)continue;const l=w.lines[x.wo.no-1];if(!l)continue;
    l.qty=x.job.qty;l.unitPrice=x.job.rate;if(!x.job.discount&&x.job.uom)l.uom=x.job.uom;n++}
  if(n){W.dirty=true;render();toast(`${I.check} ${n} line${n>1?'s':''} back to the approved rate${n>1?'s':''} — save to keep it`,'good')}}
async function uploadSigned(file){
  const w=W.cur;if(!file||!w||!w.id)return;
  if(file.size>15*1024*1024){toast(esc(file.name)+' is over 15 MB','bad');return}
  if(!/\.(pdf|jpe?g|png)$/i.test(file.name)&&!/^(application\/pdf|image\/(jpeg|png))$/.test(file.type)){toast('Use a PDF, JPG or PNG','bad');return}
  W.busy='signed';render();
  try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(w.id)+'/signed-copy',{method:'POST',
      headers:{'Content-Type':file.type||'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:file});
    takeIn(d.order,w);W.busy='';await reloadList();render();toast(`${I.check} Signed copy of ${esc(d.order.woNo)} kept`,'good')}
  catch(e){W.busy='';render();toast(esc(e.message),'bad')}}
function detailHtml(){
  const w=W.cur;
  if(!w)return `<div class="wo-blank"><div class="wo-blank-art">${I.doc}</div><h2>Pick a work order, or start a new one</h2>
    <p>The form is the same as the Excel work order — supplier, delivery, order details, the items, the terms — and it prints the same way, on A4 landscape, ready to sign.</p>
    <div class="wo-blank-btns"><button type="button" class="wo-btn primary" data-act="new" ${canEdit()?'':'disabled'}>${I.plus}<span>New work order</span></button>
    <button type="button" class="wo-btn" data-act="fromquote" ${canEdit()?'':'disabled'}>${I.quote}<span>From an approved job</span></button>
    <label class="wo-btn ${canEdit()?'':'disabled'}">${I.up}<span>Import Excel</span><input type="file" accept=".xls,.xlsx" data-import hidden ${canEdit()?'':'disabled'}></label></div>
    <ol class="wo-steps-hint"><li><b>Draft</b><span>Type it or import the Excel. Save as often as you like.</span></li><li><b>Issue</b><span>Locks it. Print it and sign.</span></li><li><b>Revise</b><span>Revision + 1, “REVISED” on the print. The issued copy is kept.</span></li></ol></div>`;
  const h=w.header,r=ro(),t=totals(w);const dis=r?'disabled':'';
  const inp=(k,label,opt={})=>`<label class="wo-f ${opt.cls||''}"><span>${label}${opt.req?' <em>*</em>':''}</span>${opt.area?`<textarea data-h="${k}" rows="${opt.rows||3}" ${dis} placeholder="${esc(opt.ph||'')}">${esc(h[k])}</textarea>`
    :`<input data-h="${k}" value="${esc(h[k])}" ${opt.type?`type="${opt.type}"`:''} ${opt.list?`list="${opt.list}"`:''} ${dis} placeholder="${esc(opt.ph||'')}" autocomplete="off">`}</label>`;
  return `<div class="wo-detail-head">
      <button type="button" class="wo-back" data-act="back" aria-label="Back to the list" title="Back to the list">${I.back}</button>
      <div class="wo-detail-title"><span class="wo-no">${esc(w.woNo||'New work order')}${w.revision?`<em>R${w.revision}</em>`:''}</span><h2>${esc(h.supplier||'New work order')}</h2>
        <small>${fmtDate(h.poDate)} · ${t.items} item${t.items===1?'':'s'} · <b>${esc(cur$(h.currency))} ${money(t.total)}</b>${W.dirty?' · <span class="wo-unsaved">unsaved changes</span>':''}</small></div>
      ${chip(w.status)}
    </div>
    <div class="wo-actions-bar">${actionsHtml()}</div>
    ${progressHtml(w)}${reviewHtml(w)}
    <form class="wo-form" data-form novalidate onsubmit="return false">
      <fieldset class="wo-block order"><legend>Order</legend>
        <div class="wo-grid4"><label class="wo-f"><span>WO No. <em>*</em></span><input data-wo="woNo" value="${esc(w.woNo)}" ${dis} autocomplete="off"></label>
          <label class="wo-f"><span>Revision</span><input value="${esc(w.revision||0)}" disabled></label>${inp('poDate','WO Date',{type:'date'})}${jobNoOf(w)&&!h.prNo?`<label class="wo-f"><span>Job No.</span><input value="${esc(jobNoOf(w))}" disabled></label>`:inp('prNo','Job No.')}
          ${inp('requestor','Requestor')}${inp('issuedBy','Issued By')}${inp('currency','Currency',{list:'woCurrencies'})}${inp('paymentTerms','Payment Terms',{ph:'e.g. 30D'})}</div>
      </fieldset>
      <div class="wo-blocks">
        <fieldset class="wo-block"><legend>Supplier</legend>
          ${inp('supplier','Supplier',{req:true,list:'woVendors',ph:'Type or pick a supplier used before'})}
          <div class="wo-grid2">${inp('vendorNo','Vendor No.',{ph:'e.g. TC-S0000'})}${inp('gstRegNo','GST / SST Reg No.')}</div>
          ${inp('address','Address',{area:true,rows:4})}
        </fieldset>
        <fieldset class="wo-block"><legend>Delivery</legend>
          <div class="wo-grid2">${inp('yourReference','Your Reference')}${inp('deliveryDate','Delivery Date',{ph:'e.g. 2 weeks'})}</div>
          ${inp('shipTo','Ship To',{ph:'e.g. Customer Site'})}${inp('shipAddress','Address',{area:true,rows:2})}
          <div class="wo-grid3">${inp('attn','Attn.')}${inp('tel','Tel No.')}${inp('fax','Fax No.')}</div>
        </fieldset>
      </div>
      <div class="wo-block wide"><div class="wo-block-head"><h3>Items</h3><small>Amount = Qty × Unit price · descriptions can have several lines</small></div>
        <label class="wo-f"><span>Note above the items <i>(e.g. “REVISION 1 : ADD PAYMENT TERM”)</i></span><textarea data-w="headNote" rows="1" ${dis}>${esc(w.headNote||'')}</textarea></label>
        ${r?'':memoryHtml(w)}
        <div class="wo-items grid">${ITEMS_HEAD}${w.lines.map((l,i)=>lineHtml(l,i,r)).join('')}</div>
        ${r?'':`<button type="button" class="wo-btn ghost sm" data-act="addline">${I.plus}<span>Add item</span></button>`}
        <label class="wo-f"><span>Notes / payment milestones</span><textarea data-w="notes" rows="2" ${dis}>${esc(w.notes||'')}</textarea></label>
        ${String(w.jobNote||'').trim()?`<p class="wo-jobnote"><b>From the job — for the office, not printed</b>${esc(w.jobNote).replace(/\n/g,'<br>')}</p>`:''}
      </div>
      <div class="wo-block wide wo-jobs" data-wojobs></div>
      <div class="wo-split">
        <div class="wo-block"><div class="wo-block-head"><h3>Terms &amp; conditions</h3>${r?'':`<button type="button" class="wo-link" data-act="stdterms">Use the standard terms</button>`}</div>
          <textarea data-w="terms" rows="8" class="wo-terms" ${dis} placeholder="The standard terms come from Letterhead &amp; terms">${esc(w.terms||'')}</textarea>
          <label class="wo-check"><input type="checkbox" data-w="supplierAcceptance" ${w.supplierAcceptance!==false?'checked':''} ${dis}><span>Print a box for the supplier to sign the acceptance</span></label></div>
        <div class="wo-block wo-totals-block"><div class="wo-block-head"><h3>Totals</h3></div><div data-totals>${totalsHtml(w)}</div>
          <div class="wo-sst"><span>SST</span><div class="wo-seg sm" role="group">${[['none','None'],['percent','%'],['amount','Amount']].map(([k,l])=>`<button type="button" data-sst="${k}" class="${(w.sstMode||'none')===k?'on':''}" ${dis}>${l}</button>`).join('')}</div>
            ${w.sstMode==='percent'?`<input data-w="sstPercent" type="number" min="0" max="100" step="0.01" value="${esc(w.sstPercent)}" ${dis} aria-label="SST percent"><i>%</i>`:w.sstMode==='amount'?`<input data-w="sstAmount" type="number" min="0" step="0.01" value="${esc(w.sstAmount)}" ${dis} aria-label="SST amount">`:''}</div></div>
      </div>
      ${(w.revisions||[]).length?`<details class="wo-history wo-revs"><summary>Earlier issued copies (${w.revisions.length})</summary><ol>${w.revisions.map((r,i)=>({r,i})).reverse().map(({r,i})=>`<li><b>${esc(r.woNo||w.woNo)} · Revision ${esc(r.revision||0)}</b><span>Issued ${esc(fmtDate(localDay(r.issuedAt)))}${r.issuedBy?' by '+esc(r.issuedBy):''} · ${esc(cur$((r.header||{}).currency))} ${money((r.totals||{}).total)}</span><span class="wo-rev-btns"><button type="button" class="wo-link" data-revcmp="${i}">What changed since</button><button type="button" class="wo-link" data-revprint="${i}">Print this copy</button>${r.signedCopy?`<a class="wo-link" href="${signedUrl(w,r.revision||0)}" target="_blank" rel="noopener">Signed copy</a>`:''}</span></li>`).join('')}</ol></details>`:''}
      ${(w.history||[]).length?`<details class="wo-history"><summary>History (${w.history.length})</summary><ol>${w.history.slice().reverse().map(x=>`<li><b>${esc(x.action)}</b><span>${esc(x.by||'')} · ${esc(localTime(x.at))}</span></li>`).join('')}</ol></details>`:''}
    </form>
    <datalist id="woVendors">${W.vendors.map(v=>`<option value="${esc(v.supplier)}">${esc(v.vendorNo||'')}</option>`).join('')}</datalist>
    <datalist id="woCurrencies">${CURRENCIES.map(c=>`<option value="${c}">`).join('')}</datalist>
    <datalist id="woUoms">${UOMS.map(c=>`<option value="${c}">`).join('')}</datalist>
    <datalist id="woProjects">${[...new Set(W.orders.flatMap(o=>o.projects||[]))].map(p=>`<option value="${esc(p)}">`).join('')}</datalist>`;
}
/* 1C56 · what this supplier was given before: one click adds the item (code, description, UOM, last price);
   "Use all items of WO-…" copies the last work order's items. Paste rows copied from Excel into a description too. */
function vendorOf(name){const k=String(name||'').trim().toLowerCase();return k?W.vendors.find(x=>String(x.supplier||'').toLowerCase()===k):null}
function memoryHtml(w){
  const v=vendorOf(w.header.supplier);if(!v)return '';
  const mine=x=>x.woNo&&x.woNo===w.woNo&&!w.isNew;                          // this work order's own items are not "before"
  const items=(v.items||[]).map((x,i)=>({x,i})).filter(({x})=>!mine(x));
  const prev=(v.orders||[]).find(o=>o.id!==w.id&&o.woNo!==w.woNo);
  if(!items.length&&!prev)return '';
  const used=new Set(w.lines.map(l=>String(l.description||'').trim().toUpperCase()));
  return `<div class="wo-memory"><div class="wo-memory-head"><span>Given to ${esc(v.supplier)} before</span>${prev?`<button type="button" class="wo-link" data-act="lastitems">Use all ${prev.n} item${prev.n>1?'s':''} of ${esc(prev.woNo)}</button>`:''}</div>
    <div class="wo-memory-chips">${items.map(({x,i})=>`<button type="button" class="wo-mchip${used.has(String(x.description).trim().toUpperCase())?' used':''}" data-mitem="${i}" title="${esc(x.description)}${x.unitPrice!=null?' · '+esc(x.uom||'')+' '+price(x.unitPrice):''} · ${esc(x.woNo||'')}">${I.plus}<span>${esc(String(x.description).split('\n')[0].slice(0,46))}</span>${x.unitPrice!=null?`<i>${money(x.unitPrice)}</i>`:''}</button>`).join('')}</div></div>`;
}
function lineFromMemory(x,prev){const l=newLine(prev);return {...l,itemCode:x.itemCode||l.itemCode,description:x.description||'',taxCode:x.taxCode||l.taxCode,
  taskNo:x.taskNo||l.taskNo,projectNo:x.projectNo||l.projectNo,uom:x.uom||l.uom,qty:x.qty??'',unitPrice:x.unitPrice??''}}
function blankLine(l){return !String(l.description||'').trim()&&String(l.qty??'').trim()===''&&String(l.unitPrice??'').trim()===''}
function addItems(list){const ls=W.cur.lines;
  while(ls.length&&blankLine(ls[ls.length-1]))ls.pop();
  for(const x of list)ls.push(lineFromMemory(x,ls[ls.length-1]));
  if(!ls.length)ls.push(newLine());W.dirty=true;render()}
const NUM_CELL=/^\(?-?(?:RM|MYR|USD|SGD)?\s*[\d,]+(?:\.\d+)?\)?$/i;
function pasteRows(text){
  // rows copied from Excel: tab-separated cells, one item per row
  const rows=String(text||'').replace(/\r/g,'').split('\n').map(r=>r.split('\t').map(c=>c.trim())).filter(r=>r.some(Boolean));
  if(!rows.length||!rows.some(r=>r.length>1))return null;
  const UOMSET=new Set(UOMS.map(u=>u.toUpperCase()));
  const out=[];
  for(const r of rows){
    const nums=[],texts=[];let uom='';
    for(const c of r){if(!c)continue;
      if(NUM_CELL.test(c)){nums.push(num(c.replace(/[()]/g,'').replace(/RM|MYR|USD|SGD/i,'')))}
      else if(!uom&&c.length<=6&&UOMSET.has(c.toUpperCase()))uom=c.toUpperCase();
      else texts.push(c)}
    const desc=texts.sort((a,b)=>b.length-a.length)[0]||'';if(!desc)continue;
    if(/^(no\.?|item|description|qty|uom|unit price|amount)$/i.test(desc))continue;   // a header row
    let qty='',price='';
    const ns=nums.filter(n=>n!=null&&isFinite(n));
    if(ns.length>=3){const [a,b,c]=ns.slice(-3);if(Math.abs(a*b-c)<0.02){qty=a;price=b}else if(Math.abs(b*c-a)<0.02){qty=b;price=c}else{qty=ns[ns.length-2];price=ns[ns.length-1]}}
    else if(ns.length===2){qty=ns[0];price=ns[1]}
    else if(ns.length===1){price=ns[0];qty=1}
    out.push({description:desc,uom,qty,unitPrice:price});
  }
  return out.length?out:null;
}
// 1C70: one row per item, the columns of the Excel form (No · Item code · Description · Tax code · Task no. · Proj. no. ·
// UOM · Qty · Unit price · Amount) — the headings once above; a narrow screen puts the codes on a second line
const ITEMS_HEAD=`<div class="wo-ihead" aria-hidden="true"><span>No</span><span>Item code</span><span>Description</span><span>Tax code</span><span>Task no.</span><span>Proj. no.</span><span>UOM</span><span class="r">Qty</span><span class="r">Unit price</span><span class="r">Amount</span><span></span></div>`;
function lineHtml(l,i,r){
  const dis=r?'disabled':'';const a=lineAmount(l);
  const f=(k,label,cls,extra='')=>`<input data-l="${k}" class="${cls}" value="${esc(l[k]??'')}" placeholder="${label}" aria-label="${label} — item ${i+1}" ${extra} ${dis}>`;
  return `<div class="wo-item" data-line="${i}">
    <div class="wo-item-no c-no">${i+1}</div>
    ${f('itemCode','Item code','c-code')}
    <textarea data-l="description" class="c-desc" rows="1" ${dis} placeholder="Description — what is to be done or supplied (several lines are fine)" aria-label="Description — item ${i+1}">${esc(l.description)}</textarea>
    ${f('taxCode','Tax code','c-tax')}${f('taskNo','Task no.','c-task')}${f('projectNo','Proj. no.','c-proj','list="woProjects"')}
    ${f('uom','UOM','c-uom','list="woUoms"')}${f('qty','Qty','c-qty num','inputmode="decimal"')}${f('unitPrice','Unit price','c-price num','inputmode="decimal"')}
    <b class="c-amt" data-amt title="Amount = Qty × Unit price">${a==null?'<span class="wo-muted">—</span>':money(a)}</b>
    ${r?'<span class="c-tools"></span>':`<div class="wo-line-tools c-tools"><button type="button" data-lmove="-1" aria-label="Move item ${i+1} up" title="Move up" ${i?'':'disabled'}>${I.upArrow}</button><button type="button" data-lmove="1" aria-label="Move item ${i+1} down" title="Move down" ${i<W.cur.lines.length-1?'':'disabled'}>${I.downArrow}</button><button type="button" data-ldup aria-label="Duplicate item ${i+1}" title="Duplicate">${I.copy}</button><button type="button" data-ldel aria-label="Remove item ${i+1}" title="Remove" ${W.cur.lines.length>1?'':'disabled'}>${I.x}</button></div>`}
  </div>`;
}
function totalsHtml(w){const t=totals(w);const c=esc(w.header.currency||'MYR');
  return `<dl class="wo-totals"><div><dt>Items</dt><dd>${t.items} · qty ${qtyTxt(t.qty)}</dd></div><div><dt>Total ${c} excl. SST</dt><dd>${money(t.subtotal)}</dd></div>
    <div><dt>SST amount</dt><dd>${money(t.sst)}</dd></div><div class="grand"><dt>Total ${c} incl. SST</dt><dd>${money(t.total)}</dd></div></dl>`}
function actionsHtml(){
  const w=W.cur,e=canEdit();const b=(act,label,icon,cls='',attrs='')=>`<button type="button" class="wo-btn ${cls}" data-act="${act}" ${attrs}>${icon||''}<span>${label}</span></button>`;
  let h='';
  if(w.status==='Draft'&&e){h+=b('save',W.busy==='save'?'Saving…':'Save draft',I.check,W.dirty||w.isNew?'primary':'',W.busy?'disabled':'');h+=b('issue','Issue',I.lock,'',W.busy?'disabled':'');
    h+=`<label class="wo-btn" title="Add the items from an Excel, CSV or PDF — a supplier quotation, a BOQ, an earlier work order">${I.up}<span>Import items (Excel / PDF)</span><input type="file" accept=".xls,.xlsx,.csv,.pdf" data-import-items hidden></label>`}
  h+=b('print','Print / PDF',I.print,w.status==='Issued'?'primary':'');
  if(w.status==='Issued'&&e)h+=b('revise','Revise','','','title="It is locked since it was issued. Revise starts a new revision; the issued copy is kept"');
  if(e&&!w.isNew)h+=b('duplicate','Duplicate',I.copy,'ghost');
  if(e&&w.status!=='Cancelled'&&!w.isNew&&(w.status==='Issued'||w.revision||w.issuedAt))h+=b('cancel','Cancel WO','','ghost danger');
  if(e&&w.status==='Draft'&&!w.isNew&&!w.revision&&!w.issuedAt)h+=b('delete','Delete draft','','ghost danger');
  if(e&&w.status==='Cancelled'&&!w.signedCopy&&!(w.revisions||[]).some(x=>x.signedCopy))h+=b('delete','Delete','','ghost danger');
  if(w.status==='Issued')h+=`<span class="wo-lockhint">Issued and locked.${e?' To change it, press Revise.':''}</span>`;   // 1D75
  return h;
}
function autosize(){host.querySelectorAll('.wo-form textarea').forEach(t=>{t.style.height='auto';t.style.height=Math.min(420,t.scrollHeight+2)+'px'})}
function paintHeader(){
  const w=W.cur;if(!w)return;const t=totals(w);
  const sm=host.querySelector('.wo-detail-title small');if(sm)sm.innerHTML=`${fmtDate(w.header.poDate)} · ${t.items} item${t.items===1?'':'s'} · <b>${esc(cur$(w.header.currency))} ${money(t.total)}</b>${W.dirty?' · <span class="wo-unsaved">unsaved changes</span>':''}`;
  const h2=host.querySelector('.wo-detail-title h2');if(h2)h2.textContent=w.header.supplier||'New work order';
  const tb=host.querySelector('[data-totals]');if(tb)tb.innerHTML=totalsHtml(w);if(jobsEd)jobsEd.set({amount:totals(w).subtotal||null});
  const ab=host.querySelector('.wo-actions-bar');if(ab)ab.innerHTML=actionsHtml();
  if(w.status==='Draft'&&w.id&&W.extrasFor===w.id&&W.jobCheck&&W.jobCheck.approvedLines)paintProgress();   // 1C70: "the same as approved" follows the typing
}

/* ───────── actions ───────── */
let openTurn=0;
async function open(id){
  if(!(await leaveOk()))return;
  const was=W.cur,turn=++openTurn,typed=W.dirty;   // 1D21: on a slow line another order was clicked, or a new one started, before this one came: it does not take its place
  try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(id));if(turn!==openTurn||W.cur!==was||W.dirty!==typed)return;W.cur=fromServer(d.order);W.dirty=false;
    W.curProg=d.progress||null;W.jobCheck=d.jobCheck||null;W.extrasFor=W.cur.id;render();toTop()}catch(e){toast(esc(e.message),'bad')}
}
/* 1D02: Logistics has a job, not a purchase requisition */
const jobNoOf=w=>w&&w.source&&w.source.kind==='quotation'&&w.source.number||'';
const fromServer=o=>({...o,lines:(o.lines||[]).map(l=>({...l,qty:l.qty??'',unitPrice:l.unitPrice??''}))});
// 1C63: redraw the form and keep the cursor where it was (choosing a supplier fills its details and redraws — the
// field you moved on to keeps the focus, so what you type next is not lost)
function renderKeep(){
  const el=document.activeElement;let key=null,pos=null;
  if(el&&host.contains(el)){const d=el.dataset||{};const row=el.closest('[data-line]');
    key=d.h?`[data-h="${d.h}"]`:d.l&&row?`[data-line="${row.dataset.line}"] [data-l="${d.l}"]`:d.w?`[data-w="${d.w}"]`:d.wo!==undefined?'[data-wo]':null;
    try{pos=[el.selectionStart,el.selectionEnd]}catch(_){}}
  render();
  if(key){const n=host.querySelector(key);if(n){n.focus({preventScroll:true});try{if(pos&&pos[0]!=null)n.setSelectionRange(pos[0],pos[1])}catch(_){}}}
}
function toTop(){try{const r=host.getBoundingClientRect();if(r.top<0)scrollBy({top:r.top-8,behavior:'smooth'})}catch(_){}}
function copyOf(w){const c=JSON.parse(JSON.stringify(w)),b=blank();
  return {...b,header:{...c.header,poDate:today(),issuedBy:b.header.issuedBy},lines:(c.lines||[]).map(l=>({...l,id:uuid()})),headNote:'',notes:c.notes,terms:c.terms,
    sstMode:c.sstMode,sstPercent:c.sstPercent,sstAmount:c.sstAmount,supplierAcceptance:c.supplierAcceptance}}
// 1C63: the actions on each row of the list — open / edit, duplicate, print, delete a draft (or cancel an issued one)
const neverIssued=o=>o.status==='Draft'&&!o.revision&&!o.issuedAt;
async function listAct(a,id){
  const o=W.orders.find(x=>x.id===id);if(!o)return;
  if(a==='edit'){open(id);return}
  if(a==='dup'||a==='print'){
    if(a==='dup'&&!(await leaveOk()))return;
    try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(id));const w=fromServer(d.order);
      if(a==='print'){printPreview(w);return}
      if(!W.settings)await refresh();W.cur=copyOf(w);W.dirty=true;render();toTop();toast('A new draft made from '+esc(o.woNo)+' — check it and save')}
    catch(e){toast(esc(e.message),'bad')}return}
  if(a==='del'){
    if(neverIssued(o)){if(!(await askYes({title:`Delete the draft ${o.woNo}?`,text:'This cannot be undone.',button:'Delete',no:'Keep it',bad:true})))return;
      try{await api('/api/quotation-workorders/'+encodeURIComponent(id),{method:'DELETE'});await reloadList();render();toast('Draft '+esc(o.woNo)+' deleted')}catch(e){toast(esc(e.message),'bad')}return}
    if(o.status==='Cancelled'){if(!(await askYes({title:`Delete the cancelled work order ${o.woNo}?`,text:'This cannot be undone.',button:'Delete',no:'Keep it',bad:true})))return;   // 1D02
      try{await api('/api/quotation-workorders/'+encodeURIComponent(id),{method:'DELETE'});if(W.cur&&W.cur.id===id){W.cur=null;W.dirty=false}await reloadList();render();toast(esc(o.woNo)+' deleted')}catch(e){toast(esc(e.message),'bad')}return}
    const r=await askFor({title:`Cancel ${o.woNo}?`,text:'It was issued, so it is kept and marked Cancelled.',label:'Why is it cancelled?',hint:'For example: another supplier does the job',need:'Write why it is cancelled.',button:'Cancel the work order',no:'Keep it',bad:true});if(r==null)return;
    try{await api('/api/quotation-workorders/'+encodeURIComponent(id)+'/cancel',{method:'POST',body:{reason:r.trim()}});await reloadList();render();toast(esc(o.woNo)+' cancelled')}
    catch(e){toast(esc(e.message),'bad')}return}
}
/* 1D75 · the question before something that counts: a box of the system (bm_ask.js) */
const askYes=async o=>window.BMAsk?BMAsk.yes(o):Promise.resolve(confirm([o.title,o.warn,o.text].filter(Boolean).join('\n\n')));
const askFor=async o=>{if(window.BMAsk)return BMAsk.why(o);const r=prompt(o.title,'');if(r==null)return null;if(r.trim().length<5){toast(o.need||'Write a few words first','bad');return null}return r.trim()};
async function leaveOk(){return !W.dirty||askYes({title:'Leave without saving?',text:'This work order has changes that are not saved yet.',button:'Leave',no:'Stay',bad:true})}
function payload(){const w=W.cur;if(!w.id&&!w.newId)w.newId=uuid();return {id:w.id||'',newId:w.id?undefined:w.newId,revision:w.isNew?(w.revision||0):undefined,woNo:w.woNo,header:w.header,lines:w.lines,headNote:w.headNote,notes:w.notes,jobNote:w.jobNote||'',terms:w.terms,
  jobs:(w.jobs||[]).length>1?w.jobs:[],stops:w.stops||[],split:w.split||'auto',
  sstMode:w.sstMode,sstPercent:w.sstPercent,sstAmount:w.sstAmount,supplierAcceptance:w.supplierAcceptance!==false,updatedAt:w.updatedAt||'',source:w.source||null,
  autoNumber:!!(w.isNew&&w.autoNo&&w.woNo===w.autoNo)}}
function check(){const w=W.cur;
  if(!String(w.header.supplier||'').trim())return ['supplier','Fill in the supplier'];
  if(!/^[A-Z0-9][A-Z0-9/\-]{2,29}$/.test(String(w.woNo||'').toUpperCase()))return ['woNo','The WO number must be like WO26-1422'];
  const lines=w.lines.filter(l=>String(l.description||'').trim()||num(l.qty)!=null||num(l.unitPrice)!=null);
  if(!lines.length)return ['description','Add at least one item'];
  const bad=lines.findIndex(l=>!String(l.description||'').trim());if(bad>=0)return ['description','Item '+(w.lines.indexOf(lines[bad])+1)+' needs a description'];
  for(const l of lines)for(const k of ['qty','unitPrice'])if(isNaN(num(l[k])))return [k,'Item '+(w.lines.indexOf(l)+1)+': “'+l[k]+'” is not a number'];
  return null}
/** what is missing is said, and the cursor is put there */
function complete(){const bad=check();if(!bad)return true;toast(esc(bad[1]),'bad');host.querySelector(`[data-h="${bad[0]}"],[data-wo="${bad[0]}"],[data-l="${bad[0]}"]`)?.focus();return false}
/* 1D21: a slow line. People go on typing while an order is being saved, or leave it. What was typed since stays on the form as not saved yet
   (it was silently replaced by what had been sent), and an order that was left does not come back by itself. */
const TYPED=['header','lines','headNote','notes','jobNote','terms','jobs','stops','split','sstMode','sstPercent','sstAmount','supplierAcceptance'];
function takeIn(order,w,more,woNo){if(!w||W.cur!==w)return false;const c=fromServer(order);
  if(more){for(const k of TYPED)c[k]=w[k];if(woNo!==undefined&&w.woNo!==woNo)c.woNo=w.woNo}
  W.cur=c;W.dirty=!!more;return true}
/** the form cannot be typed in while the order is being issued, revised or cancelled */
const hold=on=>{const el=host&&host.querySelector('.wo-detail');if(el)el.inert=!!on};
async function save(quiet){
  if(!complete())return false;
  const w=W.cur,sent=payload(),mark=JSON.stringify(sent);
  W.busy='save';paintHeader();
  try{const d=await api('/api/quotation-workorders',{method:'POST',body:sent});W.busy='';
    const more=W.cur===w&&JSON.stringify(payload())!==mark;takeIn(d.order,w,more,sent.woNo);
    await reloadList();
    if(d.order.renumberedFrom)toast(`${I.check} ${esc(d.order.renumberedFrom)} was taken by someone else a moment ago — saved as <b>${esc(d.order.woNo)}</b>`,'good');
    else if(!quiet)toast(more?`${I.check} ${esc(d.order.woNo)} saved. What you typed since is not saved yet: press Save again`:`${I.check} ${esc(d.order.woNo)} saved`,'good');renderKeep();return d.order}
  catch(e){W.busy='';if(e.status===409&&w.id&&W.cur===w&&await clash(w))return false;toast(esc(e.message),'bad');paintHeader();return false}
}
/* 1D21: a colleague saved, issued or cancelled this order while it was open here. What was typed could not be saved any more ("open it again"):
   now both versions are shown side by side, and the person chooses. */
async function clash(w){
  let d;try{d=(await api('/api/quotation-workorders/'+encodeURIComponent(w.id))).order}catch(_){return false}
  if(W.cur!==w||!d||(d.updatedAt===w.updatedAt&&d.status==='Draft'))return false;
  const who=d.updatedBy||'Someone else',t=new Date(d.updatedAt||''),at=isNaN(t)?'':' at '+t.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'}),open=d.status==='Draft';
  const rows=revChanges(fromServer(d),w),did=open?'saved it':d.status==='Issued'?'issued it':d.status==='Cancelled'?'cancelled it':'changed it';
  const ov=sheet(`${w.woNo} was changed meanwhile`,`<p><b>${esc(who)}</b> ${did}${esc(at)} while you had it open. What you typed is not saved yet.${open?'':' It is locked now, so yours can only be kept as a new draft.'}</p>
    ${rows.length?`<div class="wo-cmp-wrap"><table class="wo-cmp"><thead><tr><th>What</th><th>As it is saved now</th><th>Yours</th></tr></thead><tbody>${rows.map(x=>`<tr class="${x.key?'key':''}"><td>${esc(x.what)}</td><td>${esc(x.before)}</td><td>${esc(x.now)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="wo-muted">Both say the same.</p>'}`,
    `<button type="button" class="wo-btn ghost" data-close>Not now</button><button type="button" class="wo-btn" data-pick="theirs">Show the saved one</button>${rows.length?`<button type="button" class="wo-btn primary" data-pick="mine">${open?'Save mine over it':'Keep mine as a new draft'}</button>`:''}`);
  ov.addEventListener('click',ev=>{const b=ev.target.closest('[data-pick]');if(!b)return;ov.remove();if(W.cur!==w)return;
    if(b.dataset.pick==='theirs'){W.cur=fromServer(d);W.dirty=false;render();reloadList();return}
    if(!open){W.cur=copyOf(w);W.dirty=true;render();toTop();toast('A new draft with what you typed. Check it, then save it','good');return}
    w.updatedAt=d.updatedAt;W.dirty=true;save()});
  paintHeader();return true}
async function reloadList(){try{const [d]=await Promise.all([api('/api/quotation-workorders'),loadProgress()]);W.orders=d.orders||[];W.nextNumber=d.nextNumber||W.nextNumber;
  api('/api/quotation-workorders/vendors').then(v=>{W.vendors=v.vendors||[]}).catch(()=>{})}catch(_){}
  if(W.cur&&W.cur.id)loadExtras(W.cur.id)}
/** the open work order's own progress and its check against the job (after a save, an issue, a signed copy …) */
async function loadExtras(id){try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(id));
  if(!W.cur||W.cur.id!==id)return;W.curProg=d.progress||null;W.jobCheck=d.jobCheck||null;W.extrasFor=id;paintProgress()}catch(_){}}
// 1C52: Review — anyone with the Review right marks a draft or issued work order as reviewed; everyone sees who did
function reviewHtml(w){
  if(!window.BMReview||!w||w.isNew)return '';
  if(w.status==='Cancelled'&&!BMReview.list(w).length)return '';   // 1C53: nothing to review on a cancelled order
  return BMReview.block(w,{id:w.id,allowed:w.status!=='Cancelled',empty:'Not reviewed yet. Accounts with the Review right can mark it as reviewed.'}).replace('data-bm-review=','data-act="review" data-bm-review=');
}
async function transition(act,reason,id){
  const w=W.cur;hold(true);
  try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(id||w.id)+'/'+act,{method:'POST',body:{reason:reason||''}});takeIn(d.order,w);await reloadList();render();return d.order}
  catch(e){hold(false);toast(esc(e.message),'bad');return false}
}
async function act(a){
  const w=W.cur;
  if(a==='new'){if(!(await leaveOk()))return;if(!W.settings)await refresh();W.cur=blank();W.dirty=false;render();toTop();setTimeout(()=>host.querySelector('[data-h="supplier"]')?.focus(),40);return}
  if(a==='back'){if(!(await leaveOk()))return;W.cur=null;W.dirty=false;render();toTop();return}
  if(a==='settings'){settingsDialog();return}
  if(a==='fromquote'){fromQuoteDialog();return}
  if(!w)return;
  if(a==='save'){await save();return}
  if(a==='review'){if(W.dirty&&!(await askYes({title:'Review the saved work order?',text:'The changes on this page are not saved yet: only the saved work order is marked as reviewed.',button:'Mark as reviewed'})))return;
    if(W.reviewing)return;W.reviewing=true;host.querySelectorAll('[data-act="review"]').forEach(b=>{b.disabled=true;b.textContent='Saving…'});   // one click, one review
    try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(w.id)+'/review',{method:'POST',body:{note:''}});takeIn(d.order,w,W.dirty,d.order.woNo);await reloadList();W.reviewing=false;renderKeep();toast(`${I.check} Marked as reviewed — everyone can see it`,'good')}
    catch(e){W.reviewing=false;render();toast(esc(e.message),'bad')}return}
  if(a==='issue'){const ap=w._approved,jc=liveCheck()||(ap?{...ap,diff:Math.round((totals(w).subtotal-ap.approved)*100)/100}:null),off=jc&&jc.diff!=null&&Math.abs(jc.diff)>=0.01;   // 1D21: the question says it when the amount is not the approved one
    if(!complete()||!(await askYes({title:`Issue ${w.woNo}?`,rows:[['To',w.header.supplier],['Total',`${cur$(w.header.currency)} ${money(totals(w).total)}`]],warn:off?`It is ${cur$(jc.currency)} ${money(Math.abs(jc.diff))} ${jc.diff>0?'more':'less'} than approved in ${jc.job&&jc.job.number||'the job'} (${cur$(jc.currency)} ${money(jc.approved)} before SST).`:'',text:'It is locked after this. To change it, press Revise.',button:'Issue & lock'}))||W.cur!==w)return;
    hold(true);let id=w.id;if(W.dirty||w.isNew){const o=await save(true);if(!o){hold(false);return}id=o.id}
    const o=await transition('issue','',id);if(o)toast(`${I.lock} ${esc(o.woNo)} issued — print it for signing`,'good');return}
  if(a==='revise'){const r=await askFor({title:`Revise ${w.woNo}`,text:'It opens again for changes. Issue it again after that: the new revision number is printed on it.',label:'What changes?',hint:'For example: add the payment term',need:'Write a few words on what changes.',button:'Start the revision'});if(r==null||W.cur!==w)return;
    const o=await transition('revise',r.trim());if(o){toast(`Revision ${o.revision} started — change it, then Issue it again`,'good');
      if(W.cur&&W.cur.id===o.id&&!W.cur.headNote){W.cur.headNote=`REVISION ${W.cur.revision} : ${r.trim().toUpperCase()}`;W.dirty=true;render()}}return}
  if(a==='cancel'){const r=await askFor({title:`Cancel ${w.woNo}?`,text:'It is kept and marked Cancelled.',label:'Why is it cancelled?',hint:'For example: another supplier does the job',need:'Write why it is cancelled.',button:'Cancel the work order',no:'Keep it',bad:true});if(r==null||W.cur!==w)return;
    if(await transition('cancel',r.trim()))toast(esc(w.woNo)+' cancelled');return}
  if(a==='delete'){if(!(await askYes({title:`Delete the ${w.status==='Cancelled'?'cancelled work order':'draft'} ${w.woNo}?`,text:'This cannot be undone.',button:'Delete',no:'Keep it',bad:true}))||W.cur!==w)return;
    hold(true);
    try{await api('/api/quotation-workorders/'+encodeURIComponent(w.id),{method:'DELETE'});if(W.cur===w){W.cur=null;W.dirty=false}await reloadList();render();toast(esc(w.woNo)+' deleted')}catch(e){hold(false);toast(esc(e.message),'bad')}return}
  if(a==='duplicate'){if(!(await leaveOk()))return;W.cur=copyOf(w);W.dirty=true;render();toTop();toast('A new draft made from '+esc(w.woNo)+' — check it and save');return}
  if(a==='print'){if(w.status==='Draft'&&(W.dirty||w.isNew)&&canEdit()&&!(await save(true)))return;if(W.cur)printPreview(W.cur);return}
  if(a==='lastitems'){const v=vendorOf(w.header.supplier);const prev=v&&(v.orders||[]).find(o=>o.id!==w.id&&o.woNo!==w.woNo);if(!prev)return;
    try{const d=await api('/api/quotation-workorders/'+encodeURIComponent(prev.id));const xs=(d.order&&d.order.lines)||[];
      if(xs.length&&W.cur===w){addItems(xs);toast(`${xs.length} item${xs.length>1?'s':''} of ${esc(prev.woNo)} added — check the quantities and prices`,'good')}}
    catch(e){toast(esc(e.message),'bad')}return}
  if(a==='addline'){readAll();w.lines.push(newLine(w.lines[w.lines.length-1]));W.dirty=true;render();const ts=host.querySelectorAll('[data-l="description"]');ts[ts.length-1]?.focus();return}
  if(a==='stdterms'){const std=String((W.settings&&W.settings.terms)||'').trim();if(!std){toast('No standard terms are kept yet — type them once in Letterhead &amp; terms (on the list of work orders).','bad');return}   // 1D21: it emptied the terms typed here
    if(w.terms&&!(await askYes({title:'Use the standard terms?',text:'They replace the terms that are on this work order now.',button:'Replace'})))return;if(W.cur!==w)return;w.terms=(W.settings&&W.settings.terms)||'';W.dirty=true;render();return}
}
function readAll(){/* every input writes the model on input — nothing to read */}
function vendorFill(name){
  const v=W.vendors.find(x=>x.supplier.toLowerCase()===String(name||'').trim().toLowerCase());if(!v)return;
  const h=W.cur.header;let n=0;
  for(const k of ['vendorNo','address','gstRegNo','attn','tel','fax','paymentTerms','currency'])if(v[k]&&!String(h[k]||'').trim()){h[k]=v[k];n++}
  setTimeout(renderKeep,0);if(n)toast(`Filled from the last work order of ${esc(v.supplier)}`,'good')   // after the cursor has moved on
}
// 1C63: the items of an Excel, CSV or PDF go into the open draft (an Excel work order form also fills the empty
// order details), so nobody types them one by one
async function importItems(file){
  if(!file||!W.cur||ro())return false;
  if(file.size>15*1024*1024){toast('The file must be under 15 MB','bad');return false}
  toast('Reading '+esc(file.name)+'…');
  let d;try{const buf=await file.arrayBuffer();
    d=await api('/api/quotation-workorders/import-items',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:buf})}
  catch(e){toast(esc(e.message),'bad');return false}
  host.querySelector('.wo-toast')?.classList.remove('on');
  const pick=await reviewImport(d,file.name);if(!pick)return false;
  const h=W.cur.header;let filled=0;
  for(const [k,v] of Object.entries(d.header||{}))if(v&&k in h&&!String(h[k]||'').trim()&&k!=='issuedBy'){h[k]=v;filled++}
  if(pick.mode==='replace')W.cur.lines=[];
  addItems(pick.lines);
  toast(`${I.check} ${pick.lines.length} item${pick.lines.length===1?'':'s'} ${pick.mode==='replace'?'put in':'added'} from ${esc(file.name)}${filled?' · '+filled+' order detail'+(filled>1?'s':'')+' filled':''}`,'good');return true
}
// 1C63b: what was read from the file is shown first — tick, fix or leave out each item, and see that it adds up to the
// file's own total — before anything goes into the work order
function reviewImport(d,name){return new Promise(res=>{
  const L=(d.lines||[]).map(l=>({on:true,description:l.description||'',qty:l.qty??'',uom:l.uom||'',unitPrice:l.unitPrice??'',amount:l.amount,no:l.no||'',check:!!l.check,itemCode:l.itemCode||'',taxCode:l.taxCode||'',taskNo:l.taskNo||'',projectNo:l.projectNo||''}));
  const cur=(d.currency||W.cur.header.currency||'MYR');const has=W.cur.lines.some(l=>!blankLine(l));
  const fileSum=d.subtotal!=null?['Sub-total in the file',d.subtotal]:d.total!=null?['Total in the file',d.total]:null;
  const ov=sheet('Check the items from '+name,'',`<span class="wo-imp-sum" data-sum></span><button type="button" class="wo-btn ghost" data-close>Cancel</button>${has?'<button type="button" class="wo-btn" data-go="replace" title="Take out the items that are there now and put these in">Replace the items</button>':''}<button type="button" class="wo-btn primary" data-go="add">${I.check}<span>Add the items</span></button>`);
  ov.classList.add('wo-imp-ov');const body=ov.querySelector('.wo-sheet-body');
  const amt=l=>{const q=num(l.qty),p=num(l.unitPrice);return q!=null&&p!=null&&isFinite(q)&&isFinite(p)?Math.round(q*p*100)/100:null};
  const paintSum=()=>{const on=L.filter(l=>l.on);const t=Math.round(on.reduce((a,l)=>a+(amt(l)||0),0)*100)/100;
    const okSum=fileSum&&Math.abs(t-fileSum[1])<0.011;const el=ov.querySelector('[data-sum]');
    el.innerHTML=`<b>${on.length}</b> of ${L.length} item${L.length===1?'':'s'} · ${esc(cur)} <b>${money(t)}</b>${fileSum?` · ${esc(fileSum[0])} ${money(fileSum[1])} <span class="${okSum?'ok':'bad'}">${okSum?I.check+' adds up':'does not add up — check the items'}</span>`:''}`;
    ov.querySelectorAll('[data-go]').forEach(b=>b.disabled=!on.length);
    const ab=ov.querySelector('[data-go="add"] span');if(ab)ab.textContent=on.length?`Add ${on.length} item${on.length===1?'':'s'}`:'Add the items'};
  body.innerHTML=`<p class="wo-imp-lead">Read from the file — untick what you do not want, fix anything that was read wrong, then add them.${L.some(l=>l.check)?` <span class="wo-imp-warn">${I.warn} Rows marked in amber: the quantity × price is not the amount printed in the file.</span>`:''}</p>
   <div class="wo-imp-table" role="table"><div class="wo-imp-row head" role="row"><span></span><span>No</span><span>Description</span><span class="r">Qty</span><span>UOM</span><span class="r">Unit price</span><span class="r">Amount</span></div>
   ${L.map((l,i)=>`<div class="wo-imp-row ${l.check?'warn':''}" role="row" data-i="${i}">
     <label class="wo-imp-tick"><input type="checkbox" data-f="on" checked aria-label="Take item ${i+1}"></label><span class="wo-imp-no">${esc(l.no||String(i+1))}</span>
     <textarea data-f="description" rows="${Math.min(4,Math.max(1,String(l.description).split('\n').length))}" aria-label="Description">${esc(l.description)}</textarea>
     <input data-f="qty" value="${esc(l.qty)}" inputmode="decimal" class="r" aria-label="Quantity"><input data-f="uom" value="${esc(l.uom)}" aria-label="Unit" maxlength="10">
     <input data-f="unitPrice" value="${esc(l.unitPrice)}" inputmode="decimal" class="r" aria-label="Unit price"><span class="r wo-imp-amt" data-amt>${amt(l)==null?'—':money(amt(l))}</span></div>`).join('')}</div>`;
  const done=v=>{ov.remove();res(v)};
  ov.addEventListener('click',e=>{const b=e.target.closest('[data-go]');if(b&&!b.disabled){const on=L.filter(l=>l.on&&String(l.description).trim());
      done({mode:b.dataset.go,lines:on.map(l=>({itemCode:l.itemCode,description:String(l.description).trim(),taxCode:l.taxCode,taskNo:l.taskNo,projectNo:l.projectNo,uom:String(l.uom||'').toUpperCase()||'SET',qty:l.qty,unitPrice:l.unitPrice}))});return}
    if(e.target===ov||e.target.closest('[data-close]'))res(null)},true);
  ov.addEventListener('keydown',e=>{if(e.key==='Escape')res(null)});
  body.addEventListener('input',e=>{const el=e.target,row=el.closest('[data-i]');if(!row)return;const l=L[+row.dataset.i],f=el.dataset.f;
    l[f]=f==='on'?el.checked:el.value;row.classList.toggle('off',!l.on);
    if(f==='qty'||f==='unitPrice'){l.check=false;row.classList.remove('warn');const a=amt(l);row.querySelector('[data-amt]').textContent=a==null?'—':money(a);el.classList.toggle('bad',String(el.value).trim()!==''&&isNaN(num(el.value)))}
    paintSum()});
  body.addEventListener('change',e=>{if(e.target.dataset.f==='on'){const row=e.target.closest('[data-i]');L[+row.dataset.i].on=e.target.checked;row.classList.toggle('off',!e.target.checked);paintSum()}});
  paintSum();setTimeout(()=>ov.querySelector('[data-go="add"]')?.focus(),30)})}
async function importNew(file){if(!(await leaveOk()))return;if(!W.settings)await refresh();W.cur=blank();W.dirty=false;render();toTop();
  if(!(await importItems(file))){W.cur=null;W.dirty=false;render()}}   // nothing taken: back to the list
async function importExcel(file){
  if(!file)return;if(!(await leaveOk()))return;
  if(file.size>15*1024*1024){toast('The Excel file must be under 15 MB','bad');return}
  toast('Reading '+esc(file.name)+'…');
  try{const buf=await file.arrayBuffer();
    const d=await api('/api/quotation-workorders/import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:buf});if(d&&d.notWorkOrder){W.dirty=false;return importNew(file)}
    const dr=d.draft;const exists=W.orders.find(o=>String(o.woNo).replace(/[^A-Z0-9]/gi,'').toUpperCase()===String(dr.woNo||'').replace(/[^A-Z0-9]/gi,'').toUpperCase());
    W.cur={...blank(),...dr,id:'',status:'Draft',isNew:true,revision:dr.revision||0,
      header:{...blank().header,...dr.header},lines:(dr.lines||[]).map(l=>({...newLine(),...l,qty:l.qty??'',unitPrice:l.unitPrice??''})),
      woNo:exists?W.nextNumber:(dr.woNo||W.nextNumber),autoNo:exists||!dr.woNo?W.nextNumber:''};
    W.dirty=true;
    const st=W.settings||{};const noStd=!st.letterhead||!st.letterhead.company||!st.terms;
    if(noStd&&(d.letterhead?.company||d.terms)&&await askYes({title:'Keep this letterhead for new work orders?',rows:[['Company',d.letterhead?.company],['Address',(d.letterhead?.lines||[]).join(', ')]],text:'The letterhead and the terms of this Excel file become the standard for every new work order.',button:'Keep as standard',no:'Not now'})){
      try{W.settings=await api('/api/quotation-workorders/settings',{method:'POST',body:{...st,letterhead:d.letterhead,terms:d.terms||st.terms||'',footerNote:d.footerNote||st.footerNote||'',itemCode:st.itemCode||'',supplierAcceptance:st.supplierAcceptance!==false}});
        toast('Letterhead and terms saved as the standard','good')}catch(e){toast(esc(e.message),'bad')}}
    render();
    const t=totals(W.cur);const pt=d.printedTotal;
    toast(`${I.check} ${esc(file.name)} read — ${t.items} item${t.items===1?'':'s'}${pt!=null?(Math.abs(pt-t.total)<0.01?' · the total matches the Excel ('+money(pt)+')':' · <b>check the total</b>: Excel '+money(pt)+', here '+money(t.total)):''}${exists?' · '+esc(dr.woNo)+' already exists, so it got '+esc(W.cur.woNo):''}. Check it, then save.`,pt!=null&&Math.abs(pt-t.total)>=0.01?'bad':'good');
  }catch(e){if(/not look like a work order|blocks of the work order were not found/i.test(e.message||'')){W.dirty=false;return importNew(file)}toast(esc(e.message),'bad')}
}
/* 1C42 · a work order from an approved quotation: pick the quotation (and the supplier when it has no winner yet) —
   the draft has the supplier, the quoted lines, rates, quantities, discount and SST; it is checked and saved like any */
function openQuotation(id){try{if(window.BMNotify&&window.BMNotify.go){window.BMNotify.go('quotation',id);return}}catch(_){}location.href='/quotation_workbench.html#quote='+encodeURIComponent(id)}
async function fromQuotation(id,supplierId){
  if(!(await leaveOk()))return false;
  if(!W.settings)await refresh();
  try{const d=await api('/api/quotation-workorders/from-quotation/'+encodeURIComponent(id)+(supplierId?'?supplier='+encodeURIComponent(supplierId):''));
    if(d.needSupplier){supplierDialog(id,d.needSupplier);return false}
    if(d.chooseSupplier){jobSuppliersDialog(id,d.number,d.chooseSupplier);return false}
    // 1C90: the job already has a work order for this supplier: it is opened (never a second one for the same supplier)
    if(d.existing&&d.existing.id){await open(d.existing.id);toast(`${I.check} ${esc(d.existing.woNo||'The work order')} is ${esc(d.number||'the job')}\u2019s work order${d.supplier?' for '+esc(d.supplier):''} \u2014 opened it.`,'good');return true}
    const o=d.order;W.cur=fromServer({...o,isNew:true,id:'',autoNo:o.woNo||''});W.dirty=true;render();toTop();
    const t=totals(W.cur);const q=d.quotedTotal;
    if(q!=null)Object.defineProperty(W.cur,'_approved',{value:{approved:q,currency:(W.cur.header||{}).currency||'MYR',job:{number:o.source&&o.source.number||''}}});   // 1D21: before the first save too, for the question at Issue
    toast(`${I.check} Draft from ${esc(o.source&&o.source.number||'the job')} — ${t.items} item${t.items===1?'':'s'}${q!=null?(Math.abs(q-t.subtotal)<0.02?' · the total matches the job':' · job '+money(q)+', here '+money(t.subtotal)):''}${(d.left||[]).length?' · '+d.left.length+' line'+(d.left.length>1?'s':'')+' not included (see the notes)':''}. Check it, then save.`,'good');
    return true}
  catch(e){toast(esc(e.message),'bad');return false}
}
function sheet(title,body,foot){const ov=document.createElement('div');ov.className='wo-overlay';ov.setAttribute('role','dialog');ov.setAttribute('aria-modal','true');ov.setAttribute('aria-label',title);
  ov.innerHTML=`<div class="wo-sheet"><div class="wo-sheet-head"><h3>${esc(title)}</h3><button type="button" class="wo-x" data-close aria-label="Close">${I.x}</button></div><div class="wo-sheet-body">${body}</div><div class="wo-sheet-foot">${foot||'<button type="button" class="wo-btn ghost" data-close>Close</button>'}</div></div>`;
  ov.addEventListener('click',ev=>{if(ev.target===ov||ev.target.closest('[data-close]'))ov.remove()});ov.addEventListener('keydown',ev=>{if(ev.key==='Escape')ov.remove()});
  document.body.append(ov);ov.tabIndex=-1;ov.focus();return ov}
function supplierDialog(id,list){
  const ov=sheet('Which supplier gets the work order?',`<p class="wo-muted">This job has no winning supplier yet. Choose the supplier the work goes to — its quoted lines are used.</p>
    <div class="wo-qlist">${list.map(s=>`<button type="button" class="wo-qrow" data-sup="${esc(s.id)}"><b>${esc(s.name)}</b><span>RM ${money(s.total)} quoted</span></button>`).join('')}</div>`);
  ov.addEventListener('click',async ev=>{const b=ev.target.closest('[data-sup]');if(!b)return;ov.remove();await fromQuotation(id,b.dataset.sup)})}
/* 1C85 · a job gives work to several suppliers — the forwarder chosen and each fumigation / insurance supplier: each has a
   work order of its own (never two suppliers on one). The list: every supplier, what it was quoted, its work order. */
function jobSuppliersDialog(id,number,list){
  const kind=k=>k==='service'?'Other service':k==='quoted'?'Forwarder (quoted)':'Forwarder';
  const ov=sheet(`Work orders of ${number||'the job'} — one for each supplier`,`<p class="wo-muted">Each supplier gets its own work order with only its own lines.</p>
    <div class="wo-qlist wo-sups">${list.map(s=>{const live=(s.workOrders||[]).find(w=>w.status!=='Cancelled');
      return `<button type="button" class="wo-qrow" ${live?`data-openwo="${esc(live.id)}"`:`data-sup="${esc(s.id)}"`}><div class="wo-qrow-top"><b>${esc(s.name)}</b><span class="wo-chip ${s.kind==='service'?'draft':'issued'}">${kind(s.kind)}</span>${live?`<span class="wo-qchip">${esc(live.woNo)} · ${esc(live.status)}</span>`:''}</div>
        <span>RM ${money(s.total)} quoted</span><small>${live?'Open its work order':'Make its work order'} →</small></button>`}).join('')}</div>`);
  ov.addEventListener('click',async ev=>{const b=ev.target.closest('[data-sup],[data-openwo]');if(!b)return;ov.remove();
    if(b.dataset.openwo)await open(b.dataset.openwo);else await fromQuotation(id,b.dataset.sup)})}
async function fromQuoteDialog(){
  const ov=sheet('A work order from an approved job',`<label class="wo-search">${I.search}<input type="search" data-qq placeholder="Job no., customer, project, place…" aria-label="Search jobs" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important"></label>
    <div class="wo-qlist" data-qlist><div class="wo-skel"></div><div class="wo-skel"></div></div>`);
  let all=[];const paint=()=>{const q=String(ov.querySelector('[data-qq]').value||'').trim().toLowerCase();
    // 1C89: the same reading as the lists — "sample co, example site to example port" (a route, words; a comma is the next thing looked for)
    const SS=window.BMSmartSearch;const t=!q?all:SS?SS.filter(all,q,x=>({origin:x.origin,destination:x.destination,date:localDay(x.updatedAt||x.createdAt),text:[x.quotationNumber,x.customer,x.project,x.site]}),{own:'quotation'}).rows:all.filter(x=>[x.quotationNumber,x.customer,x.project,x.origin,x.destination].join(' ').toLowerCase().includes(q));
    ov.querySelector('[data-qlist]').innerHTML=t.length?t.map(x=>`<button type="button" class="wo-qrow" data-qid="${esc(x.id)}"><div class="wo-qrow-top"><b>${esc(x.quotationNumber||'')}</b><span class="wo-chip ${x.status==='Finalized'?'issued':'draft'}">${esc(x.status==='Finalized'?'Approved':'Waiting for the invoice')}</span>${(x.workOrders||[]).map(w=>`<span class="wo-qchip" title="Already made">${esc(w.woNo)} · ${esc(w.status)}</span>`).join('')}</div>
      <span>${esc(x.customer||'No customer')}${x.project?' · '+esc(x.project):''}</span><small>${esc([x.origin,x.destination].filter(Boolean).join(' → '))}${x.selectedSupplierId?'':' · no winning supplier yet — you choose it next'}</small></button>`).join('')
      :`<p class="wo-muted">${all.length?'No approved job matches.':'No approved job yet. A job the manager has approved can become a work order here.'}</p>`};
  ov.addEventListener('input',ev=>{if(ev.target.matches('[data-qq]'))paint()});
  ov.addEventListener('click',async ev=>{const b=ev.target.closest('[data-qid]');if(!b)return;
    // 1C85: the job's suppliers are listed next (each with its own work order) — no "make another" question here
    ov.remove();await fromQuotation(b.dataset.qid)});
  ov.querySelector('[data-qq]').focus();
  try{const d=await api('/api/quotation-workorders/quotations');all=d.quotations||[];paint()}
  catch(e){ov.querySelector('[data-qlist]').innerHTML=`<p class="wo-muted">${esc(e.message)}</p>`}
}
/* 1C42 · what changed between an issued copy and now (header, items, SST, notes, terms, total) */
function revChanges(a,b){
  const out=[];const t=v=>String(v==null?'':v).trim();const first=v=>t(v).split('\n')[0].slice(0,120);
  const H=[['supplier','Supplier'],['vendorNo','Vendor No.'],['address','Supplier address'],['gstRegNo','GST / SST Reg No.'],['yourReference','Your reference'],['deliveryDate','Delivery date'],
    ['shipTo','Ship to'],['shipAddress','Delivery address'],['attn','Attn.'],['prNo','Job No.'],['requestor','Requestor'],['currency','Currency'],['paymentTerms','Payment terms']];
  for(const [k,l] of H){const x=t((a.header||{})[k]),y=t((b.header||{})[k]);if(x!==y)out.push({what:l,before:x||'—',now:y||'—'})}
  const A=new Map((a.lines||[]).map((l,i)=>[l.id||('i'+i),{l,i}])),B=new Map((b.lines||[]).map((l,i)=>[l.id||('i'+i),{l,i}]));
  const amt=l=>{const q=num(l.qty),p=num(l.unitPrice);return q!=null&&p!=null&&isFinite(q)&&isFinite(p)?Math.round(q*p*100)/100:(num(l.amount)||0)};
  for(const [id,{l,i}] of B){const o=A.get(id);
    if(!o){out.push({what:'Item '+(i+1)+' added',before:'—',now:first(l.description)+' · '+qtyTxt(num(l.qty))+' '+t(l.uom)+' × '+price(num(l.unitPrice))+' = '+money(amt(l))});continue}
    const ch=[];if(first(o.l.description)!==first(l.description)||t(o.l.description)!==t(l.description))ch.push(['description',first(o.l.description),first(l.description)]);
    for(const [k,f] of [['qty',v=>qtyTxt(num(v))],['uom',t],['unitPrice',v=>money(num(v))],['projectNo',t],['itemCode',t]])if(t(o.l[k])!==t(l[k])&&f(o.l[k])!==f(l[k]))ch.push([k==='unitPrice'?'unit price':k==='projectNo'?'project':k==='itemCode'?'item code':k,f(o.l[k])||'—',f(l[k])||'—']);
    for(const [k,x,y] of ch)out.push({what:'Item '+(i+1)+' · '+k,before:x,now:y});
    if(ch.length&&amt(o.l)!==amt(l))out.push({what:'Item '+(i+1)+' · amount',before:money(amt(o.l)),now:money(amt(l))})}
  for(const [id,{l,i}] of A)if(!B.has(id))out.push({what:'Item '+(i+1)+' removed',before:first(l.description)+' · '+money(amt(l)),now:'—'});
  const sst=w=>w.sstMode==='percent'?t(w.sstPercent)+' %':w.sstMode==='amount'?money(num(w.sstAmount)):'none';
  if(sst(a)!==sst(b))out.push({what:'SST',before:sst(a),now:sst(b)});
  if(t(a.headNote)!==t(b.headNote))out.push({what:'Note above the items',before:first(a.headNote)||'—',now:first(b.headNote)||'—'});
  if(t(a.notes)!==t(b.notes))out.push({what:'Notes / payment milestones',before:first(a.notes)||'—',now:first(b.notes)||'—'});
  if(t(a.terms)!==t(b.terms))out.push({what:'Terms & conditions',before:'(earlier text)',now:'changed'});
  const ta=totals(a),tb=totals(b);if(Math.abs(ta.total-tb.total)>=0.005)out.push({what:'Total incl. SST',before:money(ta.total),now:money(tb.total)+'  ('+(tb.total>ta.total?'+':'−')+money(Math.abs(tb.total-ta.total))+')',key:true});
  return out}
function compareDialog(i){
  const w=W.cur,r=(w.revisions||[])[i];if(!r)return;
  const now={...w,lines:w.lines};const rows=revChanges({...r,lines:(r.lines||[]).map(l=>({...l}))},now);
  sheet(`${w.woNo} · revision ${r.revision||0} → ${w.status==='Draft'?'revision '+w.revision+' (draft)':'revision '+w.revision}`,
    rows.length?`<div class="wo-cmp-wrap"><table class="wo-cmp"><thead><tr><th>What</th><th>Revision ${esc(r.revision||0)}</th><th>Now</th></tr></thead><tbody>${rows.map(x=>`<tr class="${x.key?'key':''}"><td>${esc(x.what)}</td><td>${esc(x.before)}</td><td>${esc(x.now)}</td></tr>`).join('')}</tbody></table></div>`
      :'<p class="wo-muted">Nothing changed yet since that issued copy.</p>')}
function settingsDialog(){
  const s=W.settings||{letterhead:{company:'',lines:[]},terms:'',footerNote:'',itemCode:'',supplierAcceptance:true};const e=canEdit();const dis=e?'':'disabled';
  const ov=document.createElement('div');ov.className='wo-overlay';ov.setAttribute('role','dialog');ov.setAttribute('aria-modal','true');ov.setAttribute('aria-label','Letterhead and terms');
  ov.innerHTML=`<div class="wo-sheet"><div class="wo-sheet-head"><h3>Letterhead &amp; standard terms</h3><button type="button" class="wo-x" data-close aria-label="Close">${I.x}</button></div>
    <div class="wo-sheet-body"><p class="wo-muted">Printed on every work order. Kept in BoilerMech's database (not in the program).</p>
    <label class="wo-f"><span>Company</span><input data-s="company" value="${esc(s.letterhead?.company||'')}" ${dis}></label>
    <label class="wo-f"><span>Letterhead lines (address, tel / fax, registration no. — one per line)</span><textarea data-s="lines" rows="4" ${dis}>${esc((s.letterhead?.lines||[]).join('\n'))}</textarea></label>
    <div class="wo-grid2"><label class="wo-f"><span>Default item code</span><input data-s="itemCode" value="${esc(s.itemCode||'')}" ${dis}></label>
      <label class="wo-f"><span>Note at the end of the items</span><input data-s="footerNote" value="${esc(s.footerNote||'')}" ${dis}></label></div>
    <label class="wo-f"><span>Standard terms &amp; conditions</span><textarea data-s="terms" rows="10" ${dis}>${esc(s.terms||'')}</textarea></label>
    <label class="wo-check"><input type="checkbox" data-s="supplierAcceptance" ${s.supplierAcceptance!==false?'checked':''} ${dis}><span>Print a supplier acceptance box (name, signature, date, company stamp)</span></label></div>
    <div class="wo-sheet-foot"><button type="button" class="wo-btn ghost" data-close>Close</button>${e?'<button type="button" class="wo-btn primary" data-save>Save</button>':''}</div></div>`;
  const close=()=>ov.remove();
  ov.addEventListener('click',async ev=>{if(ev.target===ov||ev.target.closest('[data-close]'))close();
    if(ev.target.closest('[data-save]')){const g=k=>ov.querySelector(`[data-s="${k}"]`);
      try{W.settings=await api('/api/quotation-workorders/settings',{method:'POST',body:{letterhead:{company:g('company').value,lines:g('lines').value.split('\n').map(x=>x.trim()).filter(Boolean)},
        terms:g('terms').value,footerNote:g('footerNote').value,itemCode:g('itemCode').value,supplierAcceptance:g('supplierAcceptance').checked}});close();toast(`${I.check} Saved`,'good');render()}
      catch(err){toast(esc(err.message),'bad')}}});
  ov.addEventListener('keydown',ev=>{if(ev.key==='Escape')close()});
  document.body.append(ov);ov.querySelector('input,textarea')?.focus();
}

/* ───────── print: A4 landscape, like the Excel form ───────── */
const PCSS=`
@page{size:A4 landscape;margin:0}
*{box-sizing:border-box}
body{margin:0;background:#eef1f5;font-family:Arial,Helvetica,sans-serif;color:#111}
.wop-page{width:297mm;height:210mm;padding:9mm 12mm 10mm;background:#fff;position:relative;overflow:hidden;margin:0 auto 6mm;display:flex;flex-direction:column;page-break-after:always;break-after:page}
.wop-page:last-child{page-break-after:auto;break-after:auto}
.wop-top{display:flex;justify-content:space-between;align-items:flex-start;gap:8mm}
.wop-co b{font-size:13pt;letter-spacing:.02em}.wop-co div{font-size:7.6pt;line-height:1.35}
.wop-right{display:flex;align-items:flex-start;gap:5mm}
.wop-stamp{border:2.2pt solid #333;padding:1.4mm 5mm;font:700 20pt 'Times New Roman',serif;letter-spacing:.06em;transform:rotate(-2deg);color:#333;margin-top:2mm}
.wop-logo{height:17mm;width:auto}
.wop-title{font-size:11pt;font-weight:700;letter-spacing:.04em;margin:1.5mm 0 0 auto;text-align:left;width:60mm}
.wop-info{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr) minmax(0,1fr);gap:6mm;margin-top:3mm;font-size:7.8pt}
.wop-kv{display:grid;grid-template-columns:24mm 3mm minmax(0,1fr);row-gap:.6mm;align-content:start;min-width:0}
.wop-kv span{white-space:pre-wrap;line-height:1.3;overflow-wrap:anywhere}
.wop-kv .big{font-size:11pt;font-weight:700}
.wop-table{margin-top:5mm;flex:1;display:flex;flex-direction:column;min-height:0}
.wop-row{display:grid;grid-template-columns:var(--cols,10mm 22mm 92mm 16mm 20mm 20mm 15mm 14mm 28mm 36mm);column-gap:0;font-size:7.8pt;line-height:1.35}
.wop-row>div{padding:0 1.2mm;white-space:pre-wrap;overflow-wrap:anywhere}
.wop-row .r{text-align:right}
.wop-head{font-size:7.4pt;font-weight:700;border-bottom:.9pt solid #111;padding-bottom:1mm;align-items:end}
.wop-head .amt{font-size:10pt}
.wop-head div{text-decoration:underline;text-underline-offset:2px;text-decoration-thickness:.6pt}
.wop-body{padding-top:1.2mm}
.wop-gap{height:2.6mm}
.wop-amtv{font-size:9.6pt}
.wop-terms{margin-top:4mm}
.wop-terms h4{margin:0 0 1.4mm;font-size:7.8pt;font-weight:700}
.wop-tc{columns:2;column-gap:9mm;font-size:7.8pt;line-height:1.4}
.wop-tc p{display:flex;gap:1.6mm;margin:0 0 .7mm;break-inside:avoid}
.wop-tc p i{flex:none;font-style:normal;min-width:4mm}
.wop-tc p span{min-width:0;overflow-wrap:anywhere}
.wop-tc .l2{padding-left:5.6mm}.wop-tc .l3{padding-left:11mm}
.wop-close{margin-top:auto;padding-top:4mm}
.wop-foot-note{font-size:7.8pt;font-weight:700;margin-left:22mm}
.wop-tot{display:grid;grid-template-columns:auto 22mm 40mm;justify-content:end;column-gap:3mm;row-gap:1.2mm;font-size:8pt;margin-top:2mm;align-items:end}
.wop-tot .v{text-align:right;border-bottom:.6pt solid #111;padding-bottom:.4mm}
.wop-tot .g{font-weight:700;border-bottom:1.6pt double #111}
.wop-sign{display:flex;justify-content:space-between;align-items:flex-end;margin-top:8mm;font-size:8pt}
.wop-sign .box{width:72mm}
.wop-sign .line{border-bottom:.7pt solid #111;height:14mm;margin-top:2mm}
.wop-sign .co{font-weight:700}
.wop-acc{width:110mm;border:.6pt solid #111;padding:2.5mm 3mm;font-size:7.6pt}
.wop-acc b{display:block;margin-bottom:1.5mm;overflow-wrap:anywhere}
.wop-acc .g{display:grid;grid-template-columns:22mm 1fr 18mm 1fr;row-gap:5mm;column-gap:2mm;align-items:end}
.wop-acc .g i{border-bottom:.5pt solid #111;height:4mm}
.wop-pgfoot{position:absolute;left:12mm;right:12mm;bottom:5mm;display:flex;justify-content:space-between;font-size:6.6pt;color:#555;border-top:.5pt solid #bbb;padding-top:1mm}
@media print{body{background:#fff}.wop-page{margin:0}}
`;
/* 1D02: item code, tax code and task no. belong to the purchasing form — on a logistics work order they are printed only when a
   line has one; their room goes to the description and the unit ("LUMP SUM" on one line) */
function printCols(w){
  const ls=(w.lines||[]).filter(l=>String(l.description||'').trim()),has=k=>ls.some(l=>String(l[k]||'').trim());
  const c=[['no',10],['itemCode',22],['description',0],['taxCode',16],['taskNo',20],['projectNo',22],['uom',24],['qty',15],['unitPrice',28],['amount',36]].filter(([k])=>!['itemCode','taxCode','taskNo'].includes(k)||has(k));
  const used=c.reduce((a,x)=>a+x[1],0);return c.map(([k,mm])=>[k,mm||273-used])}
function printBlocks(w){
  const cols=printCols(w).map(x=>x[0]),row=(cells,cls='')=>`<div class="wop-row ${cls}">${cols.map(k=>cells[k]||'<div></div>').join('')}</div>`;
  const blocks=[];const L=s=>String(s||'').replace(/\r/g,'').split('\n');
  const descRow=(txt,cls='')=>({kind:'desc',html:row({description:`<div>${esc(txt)||'&nbsp;'}</div>`},'wop-body '+cls)});
  if(String(w.headNote||'').trim())for(const x of L(w.headNote))blocks.push(descRow(x,'wop-hn'));
  if(blocks.length)blocks.push({kind:'gap',html:'<div class="wop-gap"></div>'});
  (w.lines||[]).filter(l=>String(l.description||'').trim()).forEach((l,i)=>{
    const ls=L(l.description);const a=lineAmount(l);
    blocks.push({kind:'item',html:row({no:`<div>${i+1}</div>`,itemCode:`<div>${esc(l.itemCode)}</div>`,description:`<div>${esc(ls[0])}</div>`,taxCode:`<div>${esc(l.taxCode)}</div>`,taskNo:`<div>${esc(l.taskNo)}</div>`,projectNo:`<div>${esc(l.projectNo)}</div>`,uom:`<div>${esc(l.uom)}</div>`,
      qty:`<div class="r">${qtyTxt(num(l.qty))}</div>`,unitPrice:`<div class="r">${price(num(l.unitPrice))}</div>`,amount:`<div class="r wop-amtv">${money(a)}</div>`},'wop-body')});
    for(const x of ls.slice(1))blocks.push(descRow(x));
    blocks.push({kind:'gap',html:'<div class="wop-gap"></div>'});
  });
  if(String(w.notes||'').trim()){for(const x of L(w.notes))blocks.push(descRow(x));blocks.push({kind:'gap',html:'<div class="wop-gap"></div>'})}
  // 1C64: the jobs on this lorry and their share of the amount before SST
  if((w.jobs||[]).length>1&&window.BMJobs){const sh=BMJobs.shares(w.jobs,w.stops||[],w.split),t=totals(w),rm=BMJobs.splitAmount(t.subtotal||0,sh.shares);
    const dn=id=>{const i=(w.stops||[]).findIndex(x=>x.id===id);return i<0?'':' · drop '+(i+1)+' '+w.stops[i].name};
    blocks.push(descRow('JOBS ON THIS LORRY — the amount before SST shared '+sh.label+':'));
    w.jobs.forEach((j,i)=>blocks.push(descRow(`${i+1}. ${[j.project&&'Proj. '+j.project,j.doNo&&'DO '+j.doNo,j.customer,j.cargo,window.BMJobs&&BMJobs.size?BMJobs.size(j):''].filter(Boolean).join(' · ')||'Job'}${dn(j.drop)} — ${sh.shares[j.id]} % = ${(w.header&&w.header.currency)||'MYR'} ${money(rm[j.id])}`)));
    blocks.push({kind:'gap',html:'<div class="wop-gap"></div>'})}
  while(blocks.length&&blocks[blocks.length-1].kind==='gap')blocks.pop();
  return blocks;
}
/* 1D01: the terms are printed on their own, across the page in two columns — not as lines of the item table. The Excel form
   breaks them every few words to fit its narrow column: the pieces of one clause are one paragraph again (not a word changed). */
function termClauses(text){
  const out=[];let open=false;
  for(const raw of String(text||'').replace(/\r/g,'').split('\n')){
    const x=raw.trim();if(!x){open=false;continue}
    if(!out.length&&/^(?:BM\s*)?T\s*&\s*C\b[\s:.-]*$|^terms\s*(?:&|and)\s*conditions[\s:.-]*$/i.test(x))continue;
    let m;
    if((m=/^(\d{1,2}[.)])\s*(?=\D)(.*)$/.exec(x)))out.push({no:m[1],t:m[2],lv:1});
    else if((m=/^(\(?[a-z][.)])\s+(.*)$/.exec(x)))out.push({no:m[1],t:m[2],lv:2});
    else if((m=/^([-–•*])\s+(.*)$/.exec(x)))out.push({no:m[1],t:m[2],lv:3});
    else if(open&&!(/[.:]$/.test(out[out.length-1].t)&&/^[A-Z]/.test(x))){const p=out[out.length-1];p.t+=(/[a-z]-$|\/$/i.test(p.t)?'':' ')+x}
    else out.push({no:'',t:x,lv:0});
    open=true}
  return out}
const termsHtml=(list,title)=>`<div class="wop-terms">${title?`<h4>${title}</h4>`:''}<div class="wop-tc">${list.map(c=>`<p class="l${c.lv}">${c.no?`<i>${esc(c.no)}</i>`:''}<span>${esc(c.t)}</span></p>`).join('')}</div></div>`;
function printPages(w){
  const s=W.settings||{letterhead:{company:'',lines:[]}};const h=w.header;const t=totals(w);const cur=esc(h.currency||'MYR');
  const kv=(rows)=>`<div class="wop-kv">${rows.map(([k,v,cls])=>`<span>${k}</span><span>${k?':':''}</span><span class="${cls||''}">${esc(v||'')}</span>`).join('')}</div>`;
  const head=page=>`<div class="wop-top"><div class="wop-co"><b>${esc(s.letterhead?.company||'')}</b>${(s.letterhead?.lines||[]).map(x=>`<div>${esc(x)}</div>`).join('')}</div>
      <div class="wop-right">${w.revision?'<div class="wop-stamp">REVISED</div>':''}<img class="wop-logo" data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy"></div></div>
    <div class="wop-title">WORK ORDER</div>
    <div class="wop-info">${kv([['Vendor No.',h.vendorNo],['Supplier',h.supplier],['Address',h.address],['',''],['GST Reg No.',h.gstRegNo]])}
      ${kv([['Your Reference',h.yourReference],['Delivery Date',fmtDate(h.deliveryDate)],['Ship To',h.shipTo],['Address',h.shipAddress],['Attn.',h.attn],['Tel No.',h.tel],['Fax No.',h.fax]])}
      ${kv([['WO No.',w.woNo,'big'],['Revision',String(w.revision||0)],['WO Date',fmtDate(h.poDate)],['Job No.',h.prNo||jobNoOf(w)],['Requestor',h.requestor],['Issued By',h.issuedBy],['Currency',h.currency||'MYR'],['Payment Terms',h.paymentTerms],['Page',String(page)]])}</div>`;
  const HEAD={no:'NO.',itemCode:'ITEM CODE',description:'DESCRIPTION',taxCode:'TAX CODE',taskNo:'TASK NO.',projectNo:'PROJ. NO.',uom:'UOM',qty:'QTY',unitPrice:'UNIT PRICE',amount:'AMOUNT'};
  const cols=printCols(w),colCss=`--cols:${cols.map(x=>x[1]+'mm').join(' ')}`;
  const thead=`<div class="wop-row wop-head">${cols.map(([k])=>`<div class="${['qty','unitPrice','amount'].includes(k)?'r':''}${k==='amount'?' amt':''}">${HEAD[k]}</div>`).join('')}</div>`;
  const close=`<div class="wop-close">${String(s.footerNote||'').trim()?`<div class="wop-foot-note">${esc(s.footerNote)}</div>`:''}
    <div class="wop-tot"><span>Total ${cur} Excl. SST</span><span class="v">${qtyTxt(t.qty)}</span><span class="v">${money(t.subtotal)}</span>
      <span>SST Amount</span><span></span><span class="v">${money(t.sst)}</span><span><b>Total ${cur} Incl. SST</b></span><span></span><span class="v g">${money(t.total)}</span></div>
    <div class="wop-sign"><div class="box"><div class="co">${esc(s.letterhead?.company||'')}</div><div class="line"></div><div>Authorized Signature</div></div>
      ${w.supplierAcceptance!==false?`<div class="wop-acc"><b>Accepted by the supplier — ${esc(h.supplier||'')}</b><div class="g"><span>Name</span><i></i><span>Date</span><i></i><span>Signature</span><i></i><span>Company stamp</span><i></i></div></div>`:''}</div></div>`;
  // measure in a hidden copy with the same styles
  const frame=document.createElement('div');frame.style.cssText='position:fixed;left:-10000px;top:0;visibility:hidden';
  frame.innerHTML=`<style>${PCSS.replace(/@page[^}]*}/,'')}</style><div class="wop-page" id="m" style="${colCss}"><div class="wop-head-wrap">${head(1)}</div><div class="wop-table">${thead}<div class="wop-flow"></div></div>${close}</div>`;
  document.body.append(frame);
  const pg=frame.querySelector('#m'),mm=pg.getBoundingClientRect().height/210;
  const headH=frame.querySelector('.wop-head-wrap').getBoundingClientRect().height+frame.querySelector('.wop-head').getBoundingClientRect().height+5*mm;
  const closeH=frame.querySelector('.wop-close').getBoundingClientRect().height;
  const avail=210*mm-19*mm-headH-6*mm;           // page minus padding, header, table head and the page foot
  const flow=frame.querySelector('.wop-flow');
  const blocks=printBlocks(w).map(b=>{flow.innerHTML=b.html;return {...b,h:flow.getBoundingClientRect().height}});
  // 1D01: the terms, measured across the page; a page of terms has no item table, so it has the room of its heading too
  const clauses=termClauses(w.terms),TT='TERMS &amp; CONDITIONS';
  const tBox=document.createElement('div');tBox.style.cssText='display:flow-root';pg.append(tBox);
  const tH=(list,title)=>{tBox.innerHTML=termsHtml(list,title);return tBox.getBoundingClientRect().height};
  const headRow=frame.querySelector('.wop-head').getBoundingClientRect().height+5*mm;
  const termPages=[];                               // the terms that get pages of their own (none when they fit under the items)
  const pages=[];let cur2=[],used=0;
  for(let i=0;i<blocks.length;i++){const b=blocks[i];
    // an item's first line stays with at least its next line
    const need=b.h+(b.kind==='item'&&blocks[i+1]&&blocks[i+1].kind==='desc'?blocks[i+1].h:0);
    if(used+need>avail&&cur2.length){pages.push(cur2);cur2=[];used=0;if(b.kind==='gap')continue}
    cur2.push(b);used+=b.h}
  // The order itself — items, totals, signatures — is complete on its own pages; the terms follow it on a page of their own
  // (or stand under the items when they are short enough).
  const room=avail+headRow;let under=false;
  if(clauses.length){
    under=used+tH(clauses,TT)+closeH<=avail;
    if(!under){let list=[];
      for(const c of clauses){if(list.length&&tH([...list,c],termPages.length?'':TT)>room){termPages.push(list);list=[]}list.push(c)}
      termPages.push(list)}}
  if(!under&&used+closeH>avail&&cur2.length){
    // the totals and signatures need a new page: the last lines go with them (never a page with the totals only)
    const carry=[];let ch=0;
    // whole items: the lines of one item are not parted from its first line
    while(cur2.length>1&&(carry.filter(b=>b.kind!=='gap').length<3||carry[0].kind==='desc'&&cur2.some(b=>b.kind==='item'))){const b=cur2[cur2.length-1];if(ch+b.h+closeH>avail)break;carry.unshift(cur2.pop());ch+=b.h}
    while(carry.length&&carry[0].kind==='gap')carry.shift();
    pages.push(cur2);cur2=carry;used=ch}
  frame.remove();
  pages.push(cur2);
  const n=pages.length+termPages.length;
  // what a person must not miss on a paper copy is still said (cancelled, replaced by a later revision); a draft says nothing
  const mark=w.status==='Cancelled'?esc(w.woNo)+' · CANCELLED':w.supersededBy!=null?esc(w.woNo)+' · SUPERSEDED by revision '+esc(w.supersededBy):'';
  const last=pages.length;                          // the page with the totals and the signatures
  const page=(k,body)=>`<div class="wop-page" style="${colCss}">${head(k)}${body}${k===last?close:''}
    <div class="wop-pgfoot"><span>${mark}</span><span>Page ${k} of ${n}</span></div></div>`;
  return pages.map((bl,i)=>page(i+1,`<div class="wop-table">${thead}<div class="wop-flow">${bl.map(b=>b.html).join('')}</div>${under&&i===pages.length-1?termsHtml(clauses,TT):''}</div>`)).join('')
    +termPages.map((l,i)=>page(pages.length+i+1,`<div class="wop-table">${termsHtml(l,i?'':TT)}</div>`)).join('');
}
function printPreview(w){
  let html;try{html=printPages(w)}catch(e){toast('Could not lay out the pages: '+esc(e.message),'bad');return}
  const ov=document.createElement('div');ov.className='wo-overlay wo-print-ov';ov.setAttribute('role','dialog');ov.setAttribute('aria-modal','true');ov.setAttribute('aria-label','Print preview');
  ov.innerHTML=`<div class="wo-print-sheet"><div class="wo-sheet-head"><h3>${esc(w.woNo)} · print preview</h3>${w.status==='Draft'?'<span class="wo-chip draft">Draft — not issued yet</span>':''}
    <button type="button" class="wo-btn primary" data-p>${I.print}<span>Print / Save as PDF</span></button><button type="button" class="wo-x" data-close aria-label="Close">${I.x}</button></div>
    <div class="wo-print-pages"><iframe title="Work order pages"></iframe></div></div>`;
  document.body.append(ov);
  const fr=ov.querySelector('iframe');const doc=`<!DOCTYPE html><html><head><meta charset="utf-8"><title>${esc(w.woNo)}${w.revision?' R'+w.revision:''} — ${esc(w.header.supplier||'')}</title><style>${PCSS}</style></head><body>${html}</body></html>`;
  fr.srcdoc=doc;
  const close=()=>ov.remove();
  ov.addEventListener('click',e=>{if(e.target===ov||e.target.closest('[data-close]'))close();if(e.target.closest('[data-p]')){try{fr.contentWindow.focus();fr.contentWindow.print()}catch(_){toast('Printing is blocked in this browser window','bad')}}});
  ov.addEventListener('keydown',e=>{if(e.key==='Escape')close()});ov.tabIndex=-1;ov.focus();
}

/* ───────── events ───────── */
function bind(){
  host.addEventListener('click',async e=>{
    const t=e.target.closest('[data-lact],[data-act],[data-open],[data-filter],[data-sst],[data-lmove],[data-ldup],[data-ldel],[data-openq],[data-revcmp],[data-revprint],[data-mitem],[data-wo-ov],[data-wo-stage],[data-wo-sup],[data-wo-dl],[data-wo-diff],[data-wo-page]');if(!t||!host.contains(t)||t.disabled)return;
    const d=t.dataset;
    // 1C70: the overview, the progress strip
    if(d.woOv!==undefined){W.ovOff=!W.ovOff;try{localStorage.setItem('bm_wo_ov',W.ovOff?'0':'1')}catch(_){}render();return}
    if(d.woStage!==undefined){W.stage=W.stage===d.woStage?null:d.woStage;if(W.stage&&W.filter!=='all'&&W.filter!=='open')W.filter='open';render();host.querySelector('.wo-list')?.scrollIntoView({block:'start',behavior:'smooth'});return}
    if(d.woSup!==undefined){W.q=d.woSup;W.stage=null;render();host.querySelector('.wo-list')?.scrollIntoView({block:'start',behavior:'smooth'});return}
    if(d.woPage!==undefined){W.page=+d.woPage;const l=host.querySelector('.wo-list');if(l){l.innerHTML=listHtml();l.scrollIntoView({block:'start',behavior:'smooth'})}return}
    if(d.woDl!==undefined){window.BMDeliveryView&&window.BMDeliveryView.go({id:d.woDl});return}
    if(d.woDiff!==undefined){diffDialog();return}
    if(d.mitem!==undefined){if(ro())return;const v=vendorOf(W.cur.header.supplier);const x=v&&(v.items||[])[+d.mitem];if(x){addItems([x]);toast('Item added — check the quantity and price','good')}return}
    if(d.lact){listAct(d.lact,d.id);return}
    if(d.openq){openQuotation(d.openq);return}
    if(d.revcmp!==undefined){compareDialog(+d.revcmp);return}
    if(d.revprint!==undefined){const r=(W.cur.revisions||[])[+d.revprint];if(r)printPreview({...W.cur,...r,status:'Issued',supersededBy:(Number(r.revision)||0)+1});return}
    if(d.act){act(d.act);return}
    if(d.open){open(d.open);return}
    if(d.filter){W.filter=d.filter;const l=host.querySelector('.wo-list');if(l)l.innerHTML=listHtml();return}
    if(d.sst){if(ro())return;W.cur.sstMode=d.sst;W.dirty=true;render();return}
    const row=t.closest('[data-line]');if(!row||ro())return;const i=+row.dataset.line;const ls=W.cur.lines;
    if(d.lmove!==undefined){const j=i+(+d.lmove);if(j<0||j>=ls.length)return;[ls[i],ls[j]]=[ls[j],ls[i]];W.dirty=true;render();return}
    if(d.ldup!==undefined){ls.splice(i+1,0,{...ls[i],id:uuid()});W.dirty=true;render();return}
    if(d.ldel!==undefined){const w=W.cur,x=ls[i],t=String(x.description||'').split('\n')[0].trim();if(t&&!(await askYes({title:`Remove item ${i+1}?`,rows:[['Item',t]],button:'Remove',no:'Keep it',bad:true})))return;const at=ls.indexOf(x);if(at<0||W.cur!==w)return;ls.splice(at,1);W.dirty=true;render();return}
  });
  host.addEventListener('input',e=>{
    const el=e.target;
    if(el.matches('[data-search]')){W.q=el.value;const c=host.querySelector('.wo-cards');if(c){const l=host.querySelector('.wo-list');const pos=el.selectionStart;l.innerHTML=listHtml();const n=host.querySelector('[data-search]');n.focus();try{n.setSelectionRange(pos,pos)}catch(_){}}return}
    if(!W.cur||ro())return;
    if(el.tagName==='TEXTAREA'){el.style.height='auto';el.style.height=Math.min(420,el.scrollHeight+2)+'px'}
    const d=el.dataset;
    if(d.h){W.cur.header[d.h]=el.value}
    else if(d.wo){W.cur.woNo=el.value.toUpperCase()}
    else if(d.w){W.cur[d.w]=el.type==='checkbox'?el.checked:el.value}
    else if(d.l){const row=el.closest('[data-line]');const l=W.cur.lines[+row.dataset.line];l[d.l]=el.value;
      if(d.l==='qty'||d.l==='unitPrice'){const a=lineAmount(l);const c=row.querySelector('[data-amt]');if(c)c.innerHTML=a==null?'<span class="wo-muted">—</span>':money(a);el.classList.toggle('bad',isNaN(num(el.value)))}}
    else return;
    W.dirty=true;paintHeader();
  });
  host.addEventListener('change',e=>{
    const el=e.target;
    if(el.matches('[data-import]')){const f=el.files&&el.files[0];el.value='';if(f&&!/\.xlsx?$/i.test(f.name)){importNew(f)}else importExcel(f);return}
    if(el.matches('[data-import-items]')){const f=el.files&&el.files[0];el.value='';importItems(f);return}
    if(el.matches('[data-signed]')){const f=el.files&&el.files[0];el.value='';uploadSigned(f);return}
    if(el.matches('[data-h="supplier"]')&&W.cur)vendorFill(el.value);   // 1D21: closed while the name was being typed
    if(el.matches('[data-w="supplierAcceptance"]')&&W.cur&&!ro()){W.cur.supplierAcceptance=el.checked;W.dirty=true;paintHeader()}
  });
  host.addEventListener('paste',e=>{
    const el=e.target;if(!W.cur||ro()||!el.matches||!el.matches('[data-l]'))return;
    const rows=pasteRows(e.clipboardData&&e.clipboardData.getData('text/plain'));if(!rows)return;   // ordinary text: pasted as usual
    e.preventDefault();const i=+el.closest('[data-line]').dataset.line;const ls=W.cur.lines;
    const fresh=rows.map(x=>({...lineFromMemory(x,ls[i]),qty:x.qty,unitPrice:x.unitPrice}));
    if(blankLine(ls[i]))ls.splice(i,1,...fresh);else ls.splice(i+1,0,...fresh);   // a typed item stays; the rows come after it
    W.dirty=true;render();toast(`${rows.length} item${rows.length>1?'s':''} pasted from Excel — check them`,'good');
  });
  addEventListener('beforeunload',e=>{if(W&&W.dirty){e.preventDefault();e.returnValue=''}});
}
window.BMWorkOrders={mount,refresh:()=>host&&refresh(),exportCsv:()=>host?exportCsv():false,context:()=>host?context():null,fromQuotation:(id,sid)=>host?fromQuotation(id,sid):Promise.resolve(false),
  open:id=>host?open(id):null,
  /* 1D34: the list with one stage only ('Draft', 'To sign'), from the To do list */
  only:k=>{if(!host||!W.loaded||W.cur&&W.dirty)return !!(W.cur&&W.dirty);W.cur=null;W.q='';W.stage=k;W.filter='open';render();return true},_test:{totals,lineAmount,printBlocks,blank:()=>blank(),revChanges,jobDiff}};
})();
