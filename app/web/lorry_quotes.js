/* BoilerMech 1C77 — Shipping › Lorry Quotes.
   The hauliers' rate cards in one place: a 10 ton lorry so much a trip, a 20 ton so much, a lorry crane so much a day —
   valid until when, and whether the lorry can be had.
     · Compare      every lorry, route by route: the suppliers' rates side by side as bars, the lowest that can be used
                    (still valid, the lorry not "not available") marked; an expired rate stays visible, struck through,
                    and never counts as the lowest. Rates per trip are compared with rates per trip only.
     · Quotations   one card a supplier's quotation: its validity, its lorries and rates, who to call; Edit, Renew (the
                    same rates with a new validity), Delete.
   A quotation is typed in a form (the boss's rule: type, Enter, next — no mouse needed): the supplier, their reference,
   valid until, then the lorries line by line. Saved on the server (backend/lorry_quotes.py); reading needs Quotation
   view, changing needs Quotation edit. */
(function(){'use strict';
const API='/api/quotation-lorry-quotes';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dlabel=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s||''));return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const dayNo=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s||''));return m?Date.UTC(+m[1],+m[2]-1,+m[3])/864e5:null};
const PER=['Trip','Day','Hour','Ton','Month','Lot'];
const TOLL=[['Not stated','Not stated'],['Included','Included in the rate'],['At cost','Charged at cost']];
/** the terms in a few words: toll · waiting · payment */
function termsWords(t){t=t||{};const w=[];if(t.toll==='Included')w.push('toll included');else if(t.toll==='At cost')w.push('toll at cost');
 if(t.waitRate!=null&&t.waitRate!=='')w.push(`waiting RM ${money(t.waitRate)}/h${t.waitFree!=null&&t.waitFree!==''?` after ${t.waitFree} h`:''}`);else if(t.waitFree!=null&&t.waitFree!=='')w.push(`${t.waitFree} h free waiting`);
 if(t.payDays!=null&&t.payDays!=='')w.push(`${t.payDays} days to pay`);return w}
const AVAIL=[['Available','Available','The lorry can be had'],['Limited','Limited','A few a week — book ahead'],['On request','On request','Ask first'],['Not available','Not available','Cannot be had now']];
const AV_CLS={'Available':'ok','Limited':'mid','On request':'ask','Not available':'no'};
const ICON={
 plus:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
 truck:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 15.5V7.5c0-.6.4-1 1-1h9c.6 0 1 .4 1 1v8"/><path d="M13.5 10h3.4l2.6 3v2.5"/><circle cx="6.5" cy="17" r="1.6"/><circle cx="16.5" cy="17" r="1.6"/><path d="M8.1 17h6.8"/></svg>',
 search:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>',
 pen:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 renew:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.3-5.6"/><path d="M20 4v5h-5"/></svg>',
 bin:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13"/></svg>',
 x:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 phone:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 5a1 1 0 0 1 1-1z"/></svg>',
 up:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg>',
 down:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
 tag:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.6"/></svg>',
 clock:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>',
 cal:'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>'};

const S={page:'',cur:'',openR:new Set(),foldR:new Set(),moreR:new Set(),tlAll:false,colAt:0,tlHide:(()=>{try{return localStorage.getItem('bm_lq_tl')==='off'}catch(_){return false}})(),trend:'',plan:{from:'',to:'',date:'',vk:'',t:'',n:'1'},host:null,quotes:[],suppliers:[],today:'',loaded:false,err:'',tab:'compare',q:'',show:'valid',route:'',per:'',open:new Set(),flash:'',
 ed:null,edErr:'',saving:false,armClose:false};
const canEdit=()=>{const u=window.BM_CURRENT_USER;if(!u)return false;return u.role==='admin'||u.permissions?.quotedata==='edit'};
try{const v=localStorage.getItem('bm_lq_show');if(v==='all'||v==='valid')S.show=v}catch(_){}   // 1C85 (5): the page opens on the list of routes

async function call(url,opt={}){const o={credentials:'same-origin',cache:'no-store',...opt};
 if(o.json!==undefined){o.method='POST';o.body=JSON.stringify(o.json);o.headers={'Content-Type':'application/json'};delete o.json}
 const r=await fetch(API+url,o);let d={};try{d=await r.json()}catch(_){}
 if(!r.ok){const e=new Error(d.error||(r.status===403?'Changing lorry quotes needs Quotation Edit access':'Request failed ('+r.status+')'));e.status=r.status;throw e}return d}
async function load(){try{const d=await call('');S.quotes=d.quotes||[];S.suppliers=d.suppliers||[];S.today=d.today||new Date().toISOString().slice(0,10);S.err='';S.loaded=true}
 catch(e){S.err=e.message;S.loaded=true}draw()}

/* ───────── what a quotation and a rate are ───────── */
function stateOf(q){const t=S.today;if(q.validUntil&&q.validUntil<t)return 'expired';if(q.validFrom&&q.validFrom>t)return 'future';
 const left=dayNo(q.validUntil)-dayNo(t);return left<=14?'soon':'valid'}
function validityPill(q){const st=stateOf(q);const left=dayNo(q.validUntil)-dayNo(S.today);
 if(st==='expired')return `<span class="lq-pill bad" title="Valid until ${esc(dlabel(q.validUntil))}">Expired ${esc(dlabel(q.validUntil))}</span>`;
 if(st==='future')return `<span class="lq-pill ind" title="Valid from ${esc(dlabel(q.validFrom))} to ${esc(dlabel(q.validUntil))}">From ${esc(dlabel(q.validFrom))}</span>`;
 if(st==='soon')return `<span class="lq-pill warn" title="Valid until ${esc(dlabel(q.validUntil))}">${left<=0?'Ends today':left===1?'Ends tomorrow':`Ends in ${left} days`}</span>`;
 return `<span class="lq-pill good">Valid until ${esc(dlabel(q.validUntil))}</span>`}
const usableState=st=>st==='valid'||st==='soon';
/** the same lorry written two ways ("10 ton lorry", "10T 24ft") is one row: its kind and size, read by bm_lorry.js */
function vehicleKey(text){const L=window.BMLorry;const raw=String(text||'').trim().replace(/\s+/g,' ');
 if(L){const sp=L.parse(raw);if(sp&&sp.known&&(sp.tonnes!=null||sp.feet!=null||sp.container)){
  const kind=sp.kind||'lorry';const word=kind==='lorry'?'lorry':(L.KIND_LABEL&&L.KIND_LABEL[kind])||kind;
  const name=sp.tonnes!=null?(kind==='lorry'?`${sp.tonnes}T lorry`:sp.label):sp.label;
  return {key:[kind,sp.tonnes??'',sp.tonnes!=null?'':sp.feet??'',sp.container||'',sp.axles??''].join('|'),label:raw,name:name||word}}}
 return {key:'~'+raw.toUpperCase(),label:raw,name:raw}}
// 1D19: one place written two ways ("Penang", "Port of Penang", "Penang, Malaysia") is one route, by the name it is given most often (quote_data_tools.js)
const upP=v=>String(v||'').trim().toUpperCase().replace(/\s+/g,' ');
const placeK=v=>{const T=window.BMQuoteData;return T&&T.placeKey?T.placeKey(v):upP(v)};
const routeKey=(f,t)=>{let a=placeK(f),b=placeK(t);if(a&&a===b){a=upP(f);b=upP(t)}return (a||'*')+' → '+(b||'*')};
let NAMES={src:null,m:null};
function nameOf(v){const T=window.BMQuoteData;if(!T||!T.placeNames)return v;if(NAMES.src!==S.quotes)NAMES={src:S.quotes,m:T.placeNames(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[[l.from],[l.to]])))};const o=NAMES.m.get(placeK(v));return o?o.name:v}
const routeName=(f,t)=>placeK(f)&&placeK(f)===placeK(t)?routeLabel(f,t):routeLabel(nameOf(f),nameOf(t));
const short=n=>String(n||'').trim().replace(/\s+(sdn\.?\s*bhd\.?|berhad|\(m\)|m\.?)\.?$/i,'').replace(/\s+(sdn\.?\s*bhd\.?)\.?$/i,'');   // on the charts and the tables' headings
const routeLabel=(f,t)=>{f=String(f||'').trim();t=String(t||'').trim();return !f&&!t?'Any route':`${f||'Anywhere'} → ${t||'Anywhere'}`};
function hay(q,l){return [q.supplier,q.ref,q.contact,l?l.vehicle:'',l?l.from:'',l?l.to:'',l?l.note:'',l?l.availNote:''].join(' | ').toLowerCase()}
/* 1C89 · the search reads the way every list reads (bm_smart_search.js): a comma is the next thing looked for —
   "sample trucking, from example site to isle port, 10t" is the supplier, the route and the lorry; a rate for any route is on every route; sizes
   however written (10 ton = 10T = 10-tonne) */
const MQ={q:null,n:-1,P:null};
function lqParsed(){const SS=window.BMSmartSearch;if(!SS)return null;
 if(MQ.q!==S.q||MQ.n!==S.quotes.length){const places=[...new Set(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[l.from,l.to])).map(x=>String(x||'').trim()).filter(Boolean))];
  MQ.q=S.q;MQ.n=S.quotes.length;MQ.P=SS.parse(S.q,{status:false,own:'quote',places,today:S.today})}
 return MQ.P}
function lqRec(q,l){const f=l?String(l.from||'').trim():'',t=l?String(l.to||'').trim():'';
 return {origin:f,destination:t,anyRoute:!!l&&!f&&!t,date:String(q.quoteDate||q.validFrom||q.createdAt||'').slice(0,10),
  text:[q.supplier,q.ref,q.contact,l?l.vehicle:'',l?l.note:'',l?l.availNote:'',l?l.per:'',...(l?[]:(q.lines||[]).map(x=>x.vehicle))]}}
function matchQ(q,l){if(!S.q.trim())return true;const SS=window.BMSmartSearch,P=lqParsed();
 if(SS&&P){const ok=r=>SS.test(r,P,{ignoreStatus:true});if(l)return ok(lqRec(q,l));return (q.lines||[]).some(x=>ok(lqRec(q,x)))||(!P.route&&!(P.routes&&P.routes.length)&&ok(lqRec(q,null)))}
 const w=S.q.trim().toLowerCase().split(/[\s,\uff0c;\uff1b]+/).filter(Boolean);const h=l?hay(q,l):[hay(q),...(q.lines||[]).map(x=>hay(q,x))].join(' ');return w.every(x=>h.includes(x))}
/** what the search understood, under the search box ('' for plain words) */
function lqChips(){const SS=window.BMSmartSearch,P=S.q.trim()?lqParsed():null;return SS&&P&&SS.chips?SS.chips(P,0):''}

/* every rate as an offer, grouped route by route, then lorry by lorry (and per trip / per day apart) */
/** 1D19 · the states of the list, as in Quote records */
const passShow=(q,st)=>S.show==='valid'?usableState(st):S.show==='ask'?askable(q):S.show==='all'?true:S.show===st;
function offers(){const out=[];
 for(const q of S.quotes){const st=stateOf(q);if(S.show!=='all'&&!usableState(st))continue;
  for(const l of q.lines||[]){if(l.rate==null)continue;if(!matchQ(q,l))continue;const vk=vehicleKey(l.vehicle);
   out.push({q,l,st,rate:+l.rate,per:l.per||'Trip',vk:vk.key,vlabel:vk.name,written:vk.label,rk:routeKey(l.from,l.to),rlabel:routeName(l.from,l.to),use:usableState(st)&&l.availability!=='Not available'})}}
 return out}
function routesOf(list){const m=new Map();for(const o of list){const r=m.get(o.rk)||{rk:o.rk,label:o.rlabel,n:0};r.n++;m.set(o.rk,r)}
 return [...m.values()].sort((a,b)=>(a.rk.startsWith('* → *')?1:0)-(b.rk.startsWith('* → *')?1:0)||b.n-a.n||a.label.localeCompare(b.label))}
function groups(list){const m=new Map();
 for(const o of list){const k=o.rk+'#'+o.vk+'#'+o.per;let g=m.get(k);if(!g){g={k,rk:o.rk,rlabel:o.rlabel,vk:o.vk,labels:new Map(),per:o.per,items:[]};m.set(k,g)}
  g.items.push(o);g.labels.set(o.vlabel,(g.labels.get(o.vlabel)||0)+1)}
 for(const g of m.values()){g.label=[...g.labels.entries()].sort((a,b)=>b[1]-a[1])[0][0];
  g.items.sort((a,b)=>(b.use-a.use)||(a.rate-b.rate)||String(a.q.supplier).localeCompare(b.q.supplier));
  // 1C79: a rate far out of line with the other suppliers' rates for the same lorry (18500 for 1850, 0.01 …) is marked "check":
  // never the lowest, never the scale of the bars
  for(const o of g.items){const ot=g.items.filter(x=>String(x.q.supplier).trim().toUpperCase()!==String(o.q.supplier).trim().toUpperCase()).map(x=>x.rate).sort((a,b)=>a-b);
   const m=ot.length?(ot.length%2?ot[(ot.length-1)/2]:(ot[ot.length/2-1]+ot[ot.length/2])/2):0;o.odd=m>0&&o.rate>m*5?'high':m>0&&o.rate<m/5?'low':null}
  const use=g.items.filter(x=>x.use&&!x.odd);g.low=use[0]||null;g.high=use.length?use[use.length-1]:null;
  const sane=g.items.filter(x=>x.odd!=='high');g.max=Math.max(...(sane.length?sane:g.items).map(x=>x.rate),1)}
 const size=k=>{const p=String(k).split('|');return [p[0],+p[1]||0,+p[2]||0]};
 return [...m.values()].sort((a,b)=>{const x=size(a.vk),y=size(b.vk);return String(x[0]).localeCompare(String(y[0]))||x[1]-y[1]||x[2]-y[2]||a.label.localeCompare(b.label)||a.per.localeCompare(b.per)})}

/* ───────── the page ───────── */
function kpis(){const qs=S.quotes;const st=qs.map(stateOf);
 const valid=qs.filter((q,i)=>usableState(st[i]));const sup=new Set(valid.map(q=>q.supplier.toUpperCase()));
 const soon=st.filter(x=>x==='soon').length,exp=st.filter(x=>x==='expired').length;
 const lorries=new Set(valid.flatMap(q=>(q.lines||[]).filter(l=>l.rate!=null).map(l=>vehicleKey(l.vehicle).key)));
 // 1C79: "Ending soon" and "Expired" open those quotations (each with "Ask for new rates")
 const tile=(k,v,sub,cls,ic,go)=>`<${go?`button type="button" data-lq-kgo="${go}" title="Show ${go==='soon'?'the quotations ending soon':'the expired quotations'}"`:'div'} class="lq-kpi ${cls||''}${go?' go':''}"><i aria-hidden="true">${ic}</i><div><b>${v}</b><span>${k}</span><small>${sub}</small></div></${go?'button':'div'}>`;
 return `<div class="lq-kpis">${tile('Suppliers quoting',sup.size,`${valid.length} valid quotation${valid.length===1?'':'s'}`,'',ICON.truck)}${tile('Lorries priced',lorries.size,'with a valid rate','blue',ICON.tag)}
  ${tile('Ending soon',soon,soon?'within 14 days — ask for new rates':'nothing in the next 14 days',soon?'warn':'calm',ICON.cal,soon?'soon':'')}${tile('Expired',exp,exp?'kept, never the lowest':'nothing expired',exp?'bad':'calm',ICON.clock,exp?'expired':'')}</div>`}
function toolbar(){
 return `<div class="lq-bar">
  <span class="lq-seg" role="tablist" aria-label="Show">${[['compare','Compare'],['plan','Plan a trip'],['insights','Insights'],['quotes','Quotations']].map(([k,t])=>`<button type="button" role="tab" data-lq-tab="${k}" aria-selected="${S.tab===k}">${t}${k==='quotes'?` <small>${S.quotes.length}</small>`:''}</button>`).join('')}</span>
  <label class="lq-search">${ICON.search}<input type="search" data-lq-q value="${esc(S.q)}" placeholder="Supplier, lorry or place — e.g. 20T, Port Klang to Kuching" aria-label="Find a supplier, lorry or place" autocomplete="off" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important;-webkit-appearance:none;appearance:none"></label>
  <span class="lq-seg sm" role="group" aria-label="Which quotations">${[['valid','Valid now'],['all','All, with expired']].map(([k,t])=>`<button type="button" data-lq-show="${k}" aria-pressed="${(S.show==='all')===(k==='all')}">${t}</button>`).join('')}</span>
  </div>`}

function toolbar2(){return `<div class="lq-bar"><label class="lq-search">${ICON.search}<input type="search" data-lq-q value="${esc(S.q)}" placeholder="Supplier, lorry or place — e.g. 20T, Port Klang to Kuching" aria-label="Find a supplier, lorry or place" autocomplete="off" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important"></label>
  <span class="lq-seg sm" role="group" aria-label="Which quotations">${[['valid','Valid now'],['all','All, with expired']].map(([k,t])=>`<button type="button" data-lq-show="${k}" aria-pressed="${(S.show==='all')===(k==='all')}">${t}</button>`).join('')}</span></div>${lqChips()?`<div class="lq-sf-chips">${lqChips()}</div>`:''}`}
function compareHtml(){const all=offers();
 if(!S.quotes.length)return emptyHtml();
 const routes=routesOf(all);if(S.route&&!routes.some(r=>r.rk===S.route))S.route='';
 const list=S.route?all.filter(o=>o.rk===S.route):all;const G=groups(list);
 const routeSel=routes.length>1?`<label class="lq-route">Route <select data-lq-route><option value="">Every route (${routes.length})</option>${routes.map(r=>`<option value="${esc(r.rk)}"${r.rk===S.route?' selected':''}>${esc(r.label)} · ${r.n}</option>`).join('')}</select></label>`:'';
 if(!G.length)return `${routeSel?`<div class="lq-subbar">${routeSel}</div>`:''}<section class="lq-card lq-none"><p>${S.q?`No rate matches “${esc(S.q)}”.`:S.show==='valid'?'No valid rate now — every quotation has expired. Show <button type="button" class="lq-link" data-lq-show="all">all, with expired</button>, or ask the suppliers for new rates.':'No rates yet.'}</p></section>`;
 const byRoute=new Map();for(const g of G){if(!byRoute.has(g.rk))byRoute.set(g.rk,{label:g.rlabel,gs:[]});byRoute.get(g.rk).gs.push(g)}
 const allSups=[...new Set(S.quotes.map(q=>String(q.supplier).trim()))].sort((a,b)=>a.localeCompare(b));   // one colour a supplier, the same on every chart
 const order=[...byRoute.entries()].sort((a,b)=>(a[0].startsWith('* → *')?1:0)-(b[0].startsWith('* → *')?1:0)||b[1].gs.length-a[1].gs.length||a[1].label.localeCompare(b[1].label));
 const cv=cview();
 return `<div class="lq-subbar">${routeSel}<span class="lq-seg sm" role="group" aria-label="Show the rates as"><button type="button" data-lq-cview="cards" aria-pressed="${cv==='cards'}">Cards</button><button type="button" data-lq-cview="table" aria-pressed="${cv==='table'}" title="One table a route: a row a lorry, a column a supplier">Table</button></span><span class="lq-legend"><span><i class="lq-dot ok"></i>Available</span><span><i class="lq-dot mid"></i>Limited</span><span><i class="lq-dot ask"></i>On request</span><span><i class="lq-dot no"></i>Not available</span><span><i class="lq-bar-k low"></i>Lowest that can be used</span></span></div>
  ${order.map(([rk,r])=>`<section class="lq-route-sec"><h3 class="lq-h">${rk.startsWith('* → *')?'<span class="lq-any">Any route</span> <small>the supplier gave no route</small>':`${esc(r.label)}`} <small>${r.gs.length} lorr${r.gs.length===1?'y':'ies'}</small></h3>
   ${r.gs.some(g=>g.items.length>1)||r.gs.length>1?chartCard(r.gs,allSups):''}
   ${cv==='table'?tableCard(r.gs,allSups):`<div class="lq-grid">${r.gs.map(groupCard).join('')}</div>`}</section>`).join('')}`}
/* 1C80 · Compare as a table: a route, a row a lorry, a column a supplier — each supplier's lowest usable rate, the lowest
   of the row in green, what it is against the lowest, a rate to check marked, the lowest again at the end of the row */
const CVIEW_KEY='bm.lq.cview';
function cview(){try{return localStorage.getItem(CVIEW_KEY)==='table'?'table':'cards'}catch(_){return 'cards'}}
function tableCard(gs,allSups){const col=supColors(allSups);
 const PG=colPage([...new Set(gs.flatMap(g=>g.items.map(o=>o.q.supplier.trim())))].sort((a,b)=>a.localeCompare(b)),400),sups=PG.sups;
 const rows=gs.map(g=>{const by=new Map();for(const o of g.items){const k=o.q.supplier.trim().toUpperCase(),c=by.get(k);if(!c||(o.use&&!c.use)||(o.use===c.use&&o.rate<c.rate))by.set(k,o)}
   const use=[...by.values()].filter(o=>o.use&&!o.odd),hi=use.length?Math.max(...use.map(o=>o.rate)):null;
   return `<tr><th scope="row"><b>${esc(g.label)}</b><small>per ${esc(g.per.toLowerCase())}</small></th>${sups.map(n=>{const o=by.get(n.toUpperCase());if(!o)return '<td class="none">—</td>';
     const low=g.low===o,av=o.l.availability||'Available';const diff=g.low&&!low&&o.use&&!o.odd?Math.round((o.rate/g.low.rate-1)*100):null;
     return `<td class="${low?'low':''}${o.use?'':' off'}${o.odd?' odd':''}" data-sup="${esc(short(n))}" style="order:${[...by.values()].filter(x=>x.use&&!o.use||x.use===o.use&&x.rate<o.rate).length}"><button type="button" data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}" title="${esc(o.q.supplier)} · ${esc(g.label)} — ${esc(av)}${o.l.availNote?' ('+esc(o.l.availNote)+')':''} · ${o.st==='expired'?'expired '+esc(dlabel(o.q.validUntil)):'until '+esc(dlabel(o.q.validUntil))} — open the quotation"><b>${money(o.rate)}</b><i class="lq-dot ${AV_CLS[av]||'ok'}"></i><small>${low?'lowest':o.odd?'':o.st==='expired'?'expired':av==='Not available'?'not available':diff!=null?'+'+diff+'%':''}</small></button></td>`}).join('')}
    <td class="best">${g.low?`<b>RM ${money(g.low.rate)}</b><small>${esc(short(g.low.q.supplier))}${hi&&hi>g.low.rate?` · highest +${Math.round((hi/g.low.rate-1)*100)}%`:''}</small>`:'<small>no usable rate</small>'}</td></tr>`}).join('');
 return `<div class="lq-card lq-tblcard">${PG.pager}<div class="lq-mxwrap"><table class="lq-mx lq-cmp"><thead><tr><th scope="col">Lorry</th>${sups.map(n=>`<th scope="col" title="${esc(n)}"><i style="background:${col.get(n.toUpperCase())||'#888'}"></i>${esc(short(n))}</th>`).join('')}<th scope="col">Lowest</th></tr></thead><tbody>${rows}</tbody></table></div></div>`}
/* 1C79 · the rates side by side as a chart — route by route, a row a lorry, a bar a supplier (its lowest usable rate),
   from zero; "per tonne" divides by what the lorry carries, so a 10T and a 20T can be set against each other. Per trip
   and per day are never on one axis. */
const CHART_KEY='bm.lq.chart';
function chartMode(){try{return localStorage.getItem(CHART_KEY)||'trip'}catch(_){return 'trip'}}
const tonnesOf=g=>{try{const sp=window.BMLorry&&window.BMLorry.parse(g.items[0].l.vehicle);return sp&&sp.tonnes>0&&(sp.kind==='lorry'||sp.kind==='hiab'||!sp.kind)?sp.tonnes:null}catch(_){return null}};
function niceStep(v){if(!(v>0))return 1;const p=Math.pow(10,Math.floor(Math.log10(v)));for(const m of [1,2,2.5,5,10])if(m*p>=v)return m*p;return 10*p}
function rateChart(gs,col,per){
 const mode=chartMode(),perT=mode==='tonne'&&per==='Trip';
 const rows=gs.map(g=>{const t=tonnesOf(g),val=o=>perT&&!o.perTon?(t?o.rate/t:null):o.rate,by=new Map();
   for(const o of g.items){if(!o.use&&S.show==='valid')continue;if(val(o)==null)continue;const k=o.q.supplier.trim().toUpperCase();const c=by.get(k);if(!c||(o.use&&!c.use)||(o.use===c.use&&val(o)<val(c)))by.set(k,o)}
   const bars=[...by.values()].map(o=>({o,v:val(o)})).sort((a,b)=>String(a.o.q.supplier).localeCompare(b.o.q.supplier));
   return {g,t,bars}}).filter(r=>r.bars.length);
 if(!rows.length)return perT?'<p class="lq-chnote">None of these lorries says what it carries (10T, 20 ton …) — per tonne needs it.</p>':'';
 if(!perT&&rows.every(r=>r.bars.length<2))return '';   // 1C79: one supplier a lorry — nothing to put side by side (the card below says it)
 const sups=[...new Set(rows.flatMap(r=>r.bars.map(b=>b.o.q.supplier.trim())))].sort((a,b)=>a.localeCompare(b));
 // drawn at the width it is shown (no scaling: the words keep their size), the axis in round steps
 // a rate far out of line with the other suppliers' rates for the same lorry (a typing slip: 18500 for 1850, 0.01 …) is
 // marked "check" and does not set the scale — one slip would otherwise flatten every other bar
 for(const r of rows)for(const b of r.bars){const o=r.bars.filter(x=>x!==b).map(x=>x.v).sort((a,c)=>a-c);if(!o.length)continue;
  const m=o.length%2?o[(o.length-1)/2]:(o[o.length/2-1]+o[o.length/2])/2;b.odd=m>0&&(b.v>m*5?'high':b.v<m/5?'low':null)}
 const ok=rows.flatMap(r=>r.bars.filter(b=>b.odd!=='high').map(b=>b.v)),top=Math.max(...(ok.length?ok:rows.flatMap(r=>r.bars.map(b=>b.v)))),step=niceStep(top/4),max=Math.ceil(top/step)*step||1;
 const W=Math.max(300,Math.min(1400,((S.host&&S.host.clientWidth)||900)-(innerWidth<=720?40:76))),LW=Math.round(Math.min(170,W*.3)),named=W>=700&&sups.length>1,RW=named?Math.min(300,96+Math.max(...sups.map(n=>short(n).length))*6.3):78,BW=W-LW-RW,bh=13,gap=3,pad=12;
 let y=8;const parts=[];
 for(const r of rows){const use=r.bars.filter(b=>b.o.use&&!b.odd),lo=use.length?Math.min(...use.map(b=>b.v)):null;const h=r.bars.length*(bh+gap)-gap;   // a rate marked "check" is never called the lowest
  const lab=r.g.label.length>Math.floor(LW/7.5)?r.g.label.slice(0,Math.floor(LW/7.5)-1)+'…':r.g.label;
  parts.push(`<text class="lq-cl" x="${LW-10}" y="${(y+h/2+4).toFixed(1)}" text-anchor="end"><title>${esc(r.g.label)}</title>${esc(lab)}</text>`);
  r.bars.forEach((b,i)=>{const yy=y+i*(bh+gap),cut=b.v>max*1.0001,w=cut?BW:Math.max(2,b.v/max*BW),isLo=b.o.use&&!b.odd&&lo!=null&&Math.abs(b.v-lo)<0.005&&use.length>1;
   const c=col.get(b.o.q.supplier.trim().toUpperCase())||'#888';const val=perT?`${money(b.v)}`:money(b.v);
   const tip=`${b.o.q.supplier} · ${r.g.label}: RM ${money(b.o.rate)} per ${String(b.o.per).toLowerCase()}${perT&&r.t&&!b.o.perTon?` = RM ${money(b.v)} a tonne (${r.t} t)`:''}${!b.o.use?' · '+(b.o.st==='expired'?'expired':b.o.l.availability):''}${isLo?' · the lowest':''}${b.odd?` · far ${b.odd==='high'?'above':'below'} the other rates for this lorry — check the quotation`:''}`;
   const brk=cut?`<path class="lq-cbrk" d="M${(LW+BW-22).toFixed(1)} ${yy+bh+1} l5 ${-bh-2} M${(LW+BW-16).toFixed(1)} ${yy+bh+1} l5 ${-bh-2}"/>`:'';
   const lbl=cut?`<text class="lq-cv lq-codd" x="${(LW+BW+6).toFixed(1)}" y="${yy+bh-3}">check</text><text class="lq-cin" x="${(LW+BW-30).toFixed(1)}" y="${yy+bh-3}" text-anchor="end">${val}</text>`
     :`<text class="lq-cv" x="${(LW+w+6).toFixed(1)}" y="${yy+bh-3}">${val}${isLo?' lowest':''}${b.odd?'<tspan class="lq-codd"> check</tspan>':''}${named?`<tspan class="lq-cwho" dx="7">${esc(short(b.o.q.supplier))}</tspan>`:''}</text>`;
   parts.push(`<g class="lq-cb${b.o.use?'':' off'}${isLo?' lo':''}${b.odd?' odd':''}" data-lq-open="${esc(b.o.q.id)}" data-line="${esc(b.o.l.id)}"><title>${esc(tip)}</title><rect x="${LW}" y="${yy}" width="${w.toFixed(1)}" height="${bh}" rx="4" fill="${c}"/>${brk}${lbl}</g>`)});
  y+=h+pad}
 const H=y+16,ticks=[];for(let v=0;v<=max+1e-9;v+=step)ticks.push(v);
 const axis=ticks.map(v=>{const x=LW+v/max*BW;return `<line class="lq-cg" x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="2" y2="${H-18}"/><text class="lq-ct" x="${x.toFixed(1)}" y="${H-4}" text-anchor="middle">${v>=1000?(v/1000).toLocaleString('en-MY',{maximumFractionDigits:2})+'k':v.toLocaleString('en-MY',{maximumFractionDigits:1})}</text>`}).join('');
 // one sentence: the cheapest per tonne, against the dearest size
 let say='';if(perT){const best=rows.flatMap(r=>r.bars.filter(b=>b.o.use&&!b.odd).map(b=>({r,b}))).sort((a,b)=>a.b.v-b.b.v);const first=best[0],worst=best.filter(x=>x.r.g!==first?.r.g).pop();
  if(first)say=`<p class="lq-chsay">Cheapest a tonne: <b>${esc(first.r.g.label)}</b> from ${esc(short(first.b.o.q.supplier))} — RM ${money(first.b.v)} a tonne${worst?`; a ${esc(worst.r.g.label)} costs up to RM ${money(worst.b.v)} a tonne`:''}.</p>`}
 else{const lows=rows.map(r=>({r,b:r.bars.filter(b=>b.o.use&&!b.odd).sort((a,b)=>a.v-b.v)[0]})).filter(x=>x.b&&x.r.bars.filter(b=>b.o.use&&!b.odd).length>1);
  if(lows.length&&lows.length<=4)say=`<p class="lq-chsay">Lowest: ${lows.map(x=>`<b>${esc(short(x.b.o.q.supplier))}</b> for the ${esc(x.r.g.label)}`).join(', ')}.</p>`;
  else if(lows.length){const cnt=new Map();for(const x of lows){const k=x.b.o.q.supplier.trim();cnt.set(k,(cnt.get(k)||0)+1)}
   say=`<p class="lq-chsay">Lowest most often: ${[...cnt.entries()].sort((a,b)=>b[1]-a[1]).map(([k,n])=>`<b>${esc(short(k))}</b> ${n}×`).join(' · ')} (of ${lows.length} lorries with more than one rate).</p>`}}
 const odd=rows.flatMap(r=>r.bars.filter(b=>b.odd).map(b=>({r,b})));
 if(odd.length)say=`<p class="lq-chsay lq-chodd"><b>Check:</b> ${odd.slice(0,3).map(x=>`RM ${money(x.b.o.rate)} per ${esc(String(x.b.o.per).toLowerCase())} for the ${esc(x.r.g.label)} from ${esc(x.b.o.q.supplier)} is far ${x.b.odd==='high'?'above':'below'} the other rates`).join('; ')}${odd.length>3?` (and ${odd.length-3} more)`:''} — a typing slip? Open it to correct.</p>`+say;
 return `${say}<svg class="lq-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Rates ${perT?'per tonne':'per '+per.toLowerCase()}, lorry by lorry, supplier by supplier">${axis}${parts.join('')}</svg>
  <div class="lq-chkey">${named?'':sups.map(n=>`<span><i style="background:${col.get(n.toUpperCase())||'#888'}"></i>${esc(short(n))}</span>`).join('')}<span class="lq-chunit">RM ${perT?'a tonne':'per '+per.toLowerCase()}${S.show==='all'?' · faded: expired or not available':''}</span></div>`}
function chartCard(gs,allSups){
 const col=supColors(allSups);const byPer=new Map();for(const g of gs){if(!byPer.has(g.per))byPer.set(g.per,[]);byPer.get(g.per).push(g)}
 const mode=chartMode(),hasT=gs.some(g=>g.per==='Trip'&&tonnesOf(g));
 // per tonne: a rate quoted per ton sits beside the trip rates of the same lorry worked out per tonne — one comparison
 if(mode==='tonne'&&hasT&&byPer.has('Ton')){const m=byPer.get('Trip').map(g=>({...g,items:[...g.items]}));
  for(const g of byPer.get('Ton')){const its=g.items.map(o=>({...o,perTon:true}));const k=m.find(x=>String(x.label).toUpperCase()===String(g.label).toUpperCase());
   if(k)k.items.push(...its);else m.push({...g,items:its})}
  byPer.set('Trip',m);byPer.delete('Ton')}
 const parts=[...byPer.entries()].sort((a,b)=>PER.indexOf(a[0])-PER.indexOf(b[0])).map(([per,list])=>[per,rateChart(list,col,per)]).filter(x=>x[1]);
 if(!parts.length)return '';
 return `<section class="lq-card lq-chcard"><div class="lq-chh"><h4>Rates side by side <small>each supplier's lowest usable rate · click a bar to open its quotation</small></h4>
   ${hasT?`<span class="lq-seg sm" role="group" aria-label="Show"><button type="button" data-lq-chart="trip" aria-pressed="${mode!=='tonne'}">Per trip</button><button type="button" data-lq-chart="tonne" aria-pressed="${mode==='tonne'}" title="The rate divided by what the lorry carries">Per tonne</button></span>`:''}</div>
  ${parts.map(([per,h])=>`${parts.length>1?`<h5 class="lq-chper">Per ${esc(per.toLowerCase())}</h5>`:''}${h}`).join('')}</section>`}
function groupCard(g){const n=g.items.length,low=g.low,hi=g.high;
 const spread=low&&hi&&hi!==low?Math.round((hi.rate/low.rate-1)*100):null;
 const sup=new Set(g.items.map(x=>x.q.supplier.toUpperCase())).size;
 return `<article class="lq-card lq-veh">
  <header><span class="lq-vic">${ICON.truck}</span><div><b>${esc(g.label)}</b><small>per ${esc(g.per.toLowerCase())} · ${sup} supplier${sup===1?'':'s'}${n>sup?` · ${n} rates`:''}</small></div>
   ${low?`<span class="lq-best" title="The lowest rate that can be used now: ${esc(low.q.supplier)}"><small>Lowest</small><b>RM ${money(low.rate)}</b>${spread?`<small class="lq-spread" title="The highest usable rate is ${spread}% above the lowest">highest +${spread}%</small>`:''}</span>`:'<span class="lq-best none"><small>No usable rate</small></span>'}</header>
  <ol class="lq-offers">${(n>7&&!S.moreR.has(g.k)?g.items.slice(0,5):g.items).map(o=>offerRow(o,g)).join('')}</ol>${n>7?`<button type="button" class="lq-btn sm lq-moreb" data-lq-more="${esc(g.k)}">${S.moreR.has(g.k)?'Show the 5 lowest':`Show all ${n} rates`}</button>`:''}</article>`}
/* 1C79 · the same supplier's earlier rate for the same lorry, route and unit (an older quotation): how this rate moved */
let PREV={src:null,m:null};
function prevOf(o){
 if(PREV.src!==S.quotes){const m=new Map();for(const q of S.quotes){const d=q.quoteDate||q.validFrom||String(q.createdAt||'').slice(0,10);if(!d)continue;
   for(const l of q.lines||[]){if(l.rate==null)continue;const k=[String(q.supplier).trim().toUpperCase(),routeKey(l.from,l.to),vehicleKey(l.vehicle).key,l.per||'Trip'].join('#');
    (m.get(k)||m.set(k,[]).get(k)).push({q,d,rate:+l.rate})}}
  for(const a of m.values())a.sort((x,y)=>x.d.localeCompare(y.d));PREV={src:S.quotes,m}}
 const d=o.q.quoteDate||o.q.validFrom||String(o.q.createdAt||'').slice(0,10);if(!d)return null;
 const a=PREV.m.get([String(o.q.supplier).trim().toUpperCase(),o.rk,o.vk,o.per].join('#'))||[];
 const e=a.filter(x=>x.q.id!==o.q.id&&x.d<d).pop();return e&&e.rate>0&&Math.abs(o.rate/e.rate-1)>=0.005?e:null}
function offerRow(o,g){const isLow=g.low===o;const w=Math.min(100,Math.max(4,Math.round(o.rate/g.max*100)));const av=o.l.availability||'Available';
 const diff=g.low&&!isLow&&o.use&&!o.odd?Math.round((o.rate/g.low.rate-1)*100):null;
 return `<li class="lq-offer${isLow?' low':''}${o.use?'':' off'}${o.st==='expired'?' exp':''}"><button type="button" data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}" title="${esc(o.q.supplier)}${o.q.ref?' · ref '+o.q.ref:''} — open the quotation">
  <span class="lq-o-sup"><b>${esc(o.q.supplier)}</b><small>${o.written&&o.written.toUpperCase()!==String(g.label).toUpperCase()?`“${esc(o.written)}” · `:''}${o.st==='expired'?`<em class="bad">expired ${esc(dlabel(o.q.validUntil))}</em>`:o.st==='soon'?`<em class="warn">until ${esc(dlabel(o.q.validUntil))}</em>`:o.st==='future'?`<em class="ind">from ${esc(dlabel(o.q.validFrom))}</em>`:`until ${esc(dlabel(o.q.validUntil))}`}${o.l.note?` · ${esc(o.l.note)}`:''}${o.q.terms&&o.q.terms.toll==='At cost'?' · <em class="warn">+ toll</em>':''}</small></span>
  <span class="lq-o-bar" aria-hidden="true"><i style="width:${w}%"></i></span>
  <span class="lq-o-rate"><b>RM ${money(o.rate)}</b><small>${o.odd?`<em class="lq-oddtag" title="Far ${o.odd==='high'?'above':'below'} the other rates for this lorry — a typing slip? Open the quotation to correct it">Check</em>`:isLow?'<em class="lq-lowtag">Lowest</em>':diff!=null?`+${diff}%`:''}${(()=>{const e=o.odd?null:prevOf(o);if(!e)return '';const ch=o.rate/e.rate-1;
    return ` <em class="lq-prev ${ch>0?'up':'down'}" title="${esc(o.q.supplier)} quoted RM ${money(e.rate)} on ${esc(dlabel(e.d))}${e.q.ref?' ('+esc(e.q.ref)+')':''}">${ch>0?'▲':'▼'}${Math.abs(Math.round(ch*100))||'<1'}% since ${MON[+e.d.slice(5,7)-1]||''}${e.d.slice(0,4)!==String(S.today||'').slice(0,4)?" '"+e.d.slice(2,4):''}</em>`})()}</small></span>
  <span class="lq-o-av" title="${esc(av)}${o.l.units!=null?` · ${o.l.units} lorr${o.l.units===1?'y':'ies'}`:''}${o.l.availNote?' — '+esc(o.l.availNote):''}"><i class="lq-dot ${AV_CLS[av]||'ok'}"></i><span>${o.l.units!=null?`<b>${o.l.units}</b> lorr${o.l.units===1?'y':'ies'} · `:''}${esc(o.l.availNote||av)}</span></span></button></li>`}

/* 1C79 · a rate that is ending (or has ended): the message asking the haulier for new rates, ready to send by WhatsApp,
   e-mail or to copy — every lorry and route of the quotation with today's rate, and what the new quotation should say */
function renewedBy(q){return S.quotes.some(x=>x.id!==q.id&&String(x.supplier).trim().toUpperCase()===String(q.supplier).trim().toUpperCase()&&String(x.validUntil||'')>String(q.validUntil||'')&&stateOf(x)!=='expired')}
const askable=q=>{const st=stateOf(q);return (st==='soon'||st==='expired')&&!renewedBy(q)};
function askText(q){const st=stateOf(q),L=(q.lines||[]).filter(l=>l.vehicle);
 return [`Hi${q.contact?' '+q.contact:''},`,'',
  `Our lorry rates from ${q.supplier}${q.ref?` (quotation ${q.ref})`:''} ${st==='expired'?'ended':'are valid until'} ${dlabel(q.validUntil)}. Could you send us your updated rates for:`,
  ...L.map(l=>`- ${l.vehicle}${l.from||l.to?`, ${routeLabel(l.from,l.to)}`:''}${l.rate!=null?` (now RM ${money(l.rate)} / ${String(l.per||'trip').toLowerCase()})`:''}`),'',
  'Please include the validity date, toll and waiting charges, payment terms and how many lorries of each you can give.','','Thank you.','BoilerMech Logistics'].join('\n')}
function askHtml(q){const t=askText(q),ph=String(q.phone||'').replace(/[^\d]/g,'').replace(/^0/,'60');
 return `<div class="lq-ask" role="group" aria-label="Ask ${esc(q.supplier)} for new rates"><div class="lq-askh"><b>Ask ${esc(q.supplier)} for new rates</b><button type="button" class="lq-link" data-lq-ask="${esc(q.id)}">Close</button></div>
  <textarea class="lq-asktx" rows="${Math.min(14,8+(q.lines||[]).length)}" data-lq-asktx="${esc(q.id)}" aria-label="The message">${esc(t)}</textarea>
  <div class="lq-askb">${ph.length>=9?`<a class="lq-btn lq-primary" href="https://wa.me/${esc(ph)}?text=${encodeURIComponent(t)}" target="_blank" rel="noopener" data-lq-wa="${esc(q.id)}">WhatsApp ${esc(q.phone)}</a>`:''}
   <a class="lq-btn" href="mailto:?subject=${encodeURIComponent('Updated lorry rates — '+q.supplier)}&body=${encodeURIComponent(t)}" data-lq-mail="${esc(q.id)}">E-mail</a>
   <button type="button" class="lq-btn" data-lq-copy="${esc(q.id)}">Copy</button><small>Change the words as you like before sending.</small></div></div>`}
function quotesHtml(){if(!S.quotes.length)return emptyHtml();
 const rank={soon:0,valid:1,future:2,expired:3};
 const list=S.quotes.filter(q=>(S.show==='all'||usableState(stateOf(q)))&&matchQ(q)).sort((a,b)=>rank[stateOf(a)]-rank[stateOf(b)]||String(a.supplier).localeCompare(b.supplier)||String(b.validUntil).localeCompare(a.validUntil));
 if(!list.length)return `<section class="lq-card lq-none"><p>${S.q?`No quotation matches “${esc(S.q)}”.`:'No valid quotation now. Show <button type="button" class="lq-link" data-lq-show="all">all, with expired</button>.'}</p></section>`;
 return `<div class="lq-qlist">${list.map(quoteCard).join('')}</div>`}
function quoteCard(q){const ed=canEdit();const open=S.open.has(q.id);const st=stateOf(q);const priced=(q.lines||[]).filter(l=>l.rate!=null);
 return `<article class="lq-card lq-quote ${st}${S.flash===q.id?' flash':''}" data-q="${esc(q.id)}">
  <header><button type="button" class="lq-qhead" data-lq-toggle="${esc(q.id)}" aria-expanded="${open}">
   <span class="lq-qic">${esc(String(q.supplier).trim().slice(0,2).toUpperCase())}</span>
   <span class="lq-qt"><b>${esc(q.supplier)}</b><small>${[q.ref?'Ref '+esc(q.ref):'',q.quoteDate?'Quoted '+esc(dlabel(q.quoteDate)):'',`${priced.length} rate${priced.length===1?'':'s'}`].filter(Boolean).join(' · ')}</small></span>
   ${validityPill(q)}<svg class="lq-chev" viewBox="0 0 24 24" aria-hidden="true"><path d="m8 10 4 4 4-4"/></svg></button>
   ${askable(q)?`<button type="button" class="lq-askbtn" data-lq-ask="${esc(q.id)}" aria-expanded="${S.ask===q.id}">Ask for new rates</button>`:''}
   ${ed?`<span class="lq-qacts"><button type="button" class="lq-ibtn" data-lq-edit="${esc(q.id)}" title="Edit" aria-label="Edit ${esc(q.supplier)}">${ICON.pen}</button><button type="button" class="lq-ibtn" data-lq-renew="${esc(q.id)}" title="Renew — the same rates with a new validity (it replaces this one; the old rates stay in its history)" aria-label="Renew ${esc(q.supplier)}">${ICON.renew}</button><button type="button" class="lq-ibtn lq-del" data-lq-del="${esc(q.id)}" title="Delete" aria-label="Delete ${esc(q.supplier)}">${ICON.bin}</button></span>`:''}</header>
  ${S.ask===q.id&&askable(q)?askHtml(q):''}
  ${open?`<div class="lq-qbody"><div class="lq-tablewrap"><table class="lq-table"><thead><tr><th>Lorry</th><th>Route</th><th class="r">Rate (RM)</th><th>Per</th><th class="r">Lorries</th><th>Availability</th><th>Note</th></tr></thead><tbody>
    ${(q.lines||[]).map(l=>`<tr class="${S.flash===q.id+':'+l.id?'flash':''}"><td><b>${esc(l.vehicle)}</b></td><td>${esc(routeLabel(l.from,l.to))}</td><td class="r num">${l.rate!=null?money(l.rate):'—'}</td><td>${esc(l.per)}</td><td class="r num">${l.units!=null?l.units:'—'}</td>
     <td><span class="lq-av"><i class="lq-dot ${AV_CLS[l.availability]||'ok'}"></i>${esc(l.availability)}${l.availNote?` <small>${esc(l.availNote)}</small>`:''}</span></td><td>${esc(l.note||'')}</td></tr>`).join('')}</tbody></table></div>
   <ul class="lq-mlines">${(q.lines||[]).map(l=>`<li class="${S.flash===q.id+':'+l.id?'flash':''}"><div><b>${esc(l.vehicle)}</b><small>${esc(routeLabel(l.from,l.to))}${l.note?' · '+esc(l.note):''}</small></div>
    <div class="r"><b>${l.rate!=null?'RM '+money(l.rate):'—'}</b><small>/ ${esc(String(l.per).toLowerCase())}</small></div>
    <span class="lq-av"><i class="lq-dot ${AV_CLS[l.availability]||'ok'}"></i>${l.units!=null?`${l.units} lorr${l.units===1?'y':'ies'} · `:''}${esc(l.availNote||l.availability)}</span></li>`).join('')}</ul>
   ${termsWords(q.terms).length?`<div class="lq-tchips">${termsWords(q.terms).map(w=>`<span class="lq-tchip${/at cost/.test(w)?' warn':/included/.test(w)?' good':''}">${esc(w)}</span>`).join('')}</div>`:''}
   <dl class="lq-meta">${q.validFrom?`<div><dt>Valid from</dt><dd>${esc(dlabel(q.validFrom))}</dd></div>`:''}<div><dt>Valid until</dt><dd>${esc(dlabel(q.validUntil))}</dd></div>
    ${q.contact||q.phone?`<div><dt>Contact</dt><dd>${esc(q.contact||'')}${q.phone?` · <a href="tel:${esc(q.phone.replace(/[^\d+]/g,''))}">${esc(q.phone)}</a>`:''}</dd></div>`:''}
    <div><dt>Saved</dt><dd>${esc(q.updatedBy||q.createdBy||'')}${q.updatedAt?' · '+esc(dlabel(String(q.updatedAt).slice(0,10))):''}</dd></div></dl>
   ${q.notes?`<p class="lq-notes">${esc(q.notes).replace(/\n/g,'<br>')}</p>`:''}${lqHistHtml(q)}</div>`
  :`<div class="lq-chips">${priced.slice(0,8).map(l=>`<span class="lq-chip${l.availability==='Not available'?' off':''}" title="${esc(routeLabel(l.from,l.to))} · ${esc(l.availability)}"><b>${esc(l.vehicle)}</b> RM ${money(l.rate)}<small>/ ${esc(l.per.toLowerCase())}</small></span>`).join('')}${priced.length>8?`<span class="lq-chip more">+${priced.length-8} more</span>`:''}${termsWords(q.terms).map(w=>`<span class="lq-tchip${/at cost/.test(w)?' warn':/included/.test(w)?' good':''}">${esc(w)}</span>`).join('')}</div>`}
 </article>`}
function emptyHtml(){const ed=canEdit();
 return `<section class="lq-card lq-empty"><span class="lq-big">${ICON.truck}</span><h2>No lorry quotes yet</h2>
  <p>When a haulier sends its rates — a 10 ton lorry so much a trip, a 20 ton so much, a lorry crane so much a day — type them here once, with the date they are valid until. Every supplier's rate for the same lorry is then compared side by side, and you see at a glance which rates are about to end.</p>
  ${ed?`<div class="lq-empty-acts"><label class="lq-btn"><input type="file" class="lq-file" data-lq-import accept=".pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff">${ICON.up}<span>Import a quotation (Excel, PDF, scan)</span></label><button type="button" class="lq-btn lq-primary" data-lq-new>${ICON.plus}<span>Type one in</span></button></div><p class="lq-muted lq-drophint">Or drop the supplier's file anywhere on this page.</p>`:'<p class="lq-muted">Adding quotations needs Quotation Edit access.</p>'}</section>`}

/* ───────── 1C85 (5) · laid out like the Jobs page and Quote records (asked): the heading with New quote; the validity
   timeline; search and filters; each route folded or opened with its suppliers' quotations in a table; a quotation on a
   page of its own (its lorries and rates, edit, renew …). Compare, Plan a trip and Insights open as pages too. ───────── */
function routeGroups(){const m=new Map();
 for(const q of S.quotes){const st=stateOf(q);if(!passShow(q,st))continue;if(!matchQ(q))continue;
  const by=new Map();for(const l of q.lines||[]){const rk=routeKey(l.from,l.to);if(!by.has(rk))by.set(rk,{label:routeName(l.from,l.to),lines:[]});by.get(rk).lines.push(l)}
  if(!by.size)by.set('* → *',{label:'Any route',lines:[]});
  // 1C89: a search shows the routes where a rate matches it, the rates that match first ("…, 10t" — the 10T rate)
  const want=!!S.q.trim();
  for(const [rk,r] of by){if(S.route&&rk!==S.route)continue;let lines=r.lines,hit=null;
   if(want&&r.lines.length){hit=new Set(r.lines.filter(l=>matchQ(q,l)));if(!hit.size)continue;lines=[...r.lines.filter(l=>hit.has(l)),...r.lines.filter(l=>!hit.has(l))]}
   if(!m.has(rk))m.set(rk,{rk,label:r.label,rows:[]});m.get(rk).rows.push({q,st,lines,hit})}}
 const rank={soon:0,valid:1,future:2,expired:3};
 for(const g of m.values())g.rows.sort((a,b)=>rank[a.st]-rank[b.st]||String(a.q.supplier).localeCompare(b.q.supplier));
 return [...m.values()].sort((a,b)=>(a.rk.startsWith('* → *')?1:0)-(b.rk.startsWith('* → *')?1:0)||b.rows.filter(r=>usableState(r.st)).length-a.rows.filter(r=>usableState(r.st)).length||b.rows.length-a.rows.length||a.label.localeCompare(b.label))}
function listPage(){if(!S.quotes.length)return emptyHtml();
 const col=supColors(S.quotes.map(q=>q.supplier));const G=routeGroups();
 const all=routesOf(S.quotes.flatMap(q=>passShow(q,stateOf(q))?[...new Map((q.lines||[]).map(l=>[routeKey(l.from,l.to),{rk:routeKey(l.from,l.to),rlabel:routeName(l.from,l.to)}])).values()]:[]));
 const nq=new Set(G.flatMap(g=>g.rows.map(r=>r.q.id))).size;
 const cnt=k=>{const was=S.show;S.show=k;const n=S.quotes.filter(q=>passShow(q,stateOf(q))).length;S.show=was;return n};
 const stats=`<div class="lq-stats" role="group" aria-label="Which quotations">${[['valid','Valid now'],['soon','Ending in 14 days'],['future','Starting later'],['ask','Ask for new rates'],['expired','Expired'],['all','All quotations']].map(([k,t])=>[k,t,cnt(k)]).filter(([k,,n])=>n||k==='valid'||k==='all'||k===S.show)
  .map(([k,t,n])=>`<button type="button" class="lq-stat s-${k}" data-lq-show="${k}" aria-pressed="${S.show===k}"${k==='ask'?' title="They end within 14 days or have ended, and the haulier has no newer quotation"':''}>${t} <b>${n}</b></button>`).join('')}</div>`;
 const listed=[...new Map(G.flatMap(g=>g.rows.map(r=>[r.q.id,r.q]))).values()];   // 1D19: the timeline of the quotations listed, under the search like the comparison in Quote records
 const tl=!listed.length?'':S.tlHide?`<div class="lq-tlshow"><button type="button" class="lq-btn sm" data-lq-tl>Show the validity timeline</button></div>`
  :`<section class="lq-card lq-tlcard"><div class="lq-cardhead"><h3>Validity timeline <small>${nq} quotation${nq===1?'':'s'}</small></h3><button type="button" class="lq-btn sm" data-lq-tl title="Hide the validity timeline">Hide ▴</button></div>${timelineHtml(col,listed)}</section>`;
 const tools=`<section class="lq-card lq-search2" role="search"><label class="lq-sf grow"><span>Search lorry quotes</span><input type="search" data-lq-q value="${esc(S.q)}" placeholder="Supplier, lorry or place — e.g. 20T, Port Klang to Kuching" aria-label="Find a supplier, lorry or place" autocomplete="off"></label>
  ${all.length>1?`<label class="lq-sf"><span>Route</span><select data-lq-route aria-label="Route"><option value="">Every route (${all.length})</option>${all.map(r=>`<option value="${esc(r.rk)}"${r.rk===S.route?' selected':''}>${esc(r.label)}</option>`).join('')}</select></label>`:''}
  <span class="lq-sf lq-tools"><span>More</span><span class="lq-toolbtns"><button type="button" class="lq-btn" data-lq-page="compare">Compare rates</button><button type="button" class="lq-btn" data-lq-page="plan">Plan a trip</button><button type="button" class="lq-btn" data-lq-page="insights">Insights</button></span></span>${lqChips()?`<div class="lq-sf-chips">${lqChips()}</div>`:''}${stats}</section>`;
 const auto=!!S.q.trim()||!!S.route||G.length<=2;S._auto=auto;const isOpen=g=>auto?!S.foldR.has(g.rk):S.openR.has(g.rk);
 const body=G.length?`<section class="lq-routes" aria-label="Quotations by route"><div class="lq-routes-head"><h3>By route <small>${nq} quotation${nq===1?'':'s'} · ${G.length} route${G.length===1?'':'s'}</small></h3>${G.length>1?`<button type="button" class="lq-btn sm" data-lq-openall>${G.every(isOpen)?'Fold every route':'Open every route'}</button>`:''}</div>
   ${G.map(g=>routeHtml(g,isOpen(g))).join('')}</section>`
  :`<section class="lq-card lq-none"><p>${S.q?`No quotation matches “${esc(S.q)}”${S.show==='all'?'.':' here. <button type="button" class="lq-link" data-lq-show="all">Search all quotations</button>'}`:S.show==='valid'?'No valid quotation now. Show <button type="button" class="lq-link" data-lq-show="all">all quotations</button>.':'Nothing here now. Show <button type="button" class="lq-link" data-lq-show="all">all quotations</button>.'}</p></section>`;
 return tools+tl+body}
function routeHtml(g,open){const nv=g.rows.filter(r=>usableState(r.st)).length,soon=g.rows.filter(r=>r.st==='soon').length;
 return `<section class="lq-route2${open?' open':''}"><button type="button" class="lq-rhead2" data-lq-fold="${esc(g.rk)}" aria-expanded="${open}"><span class="lq-rcar" aria-hidden="true">${open?'▾':'▸'}</span>
  <b>${g.rk.startsWith('* → *')?'Any route <small>the supplier gave no route</small>':esc(g.label).replace(' → ',' <i aria-hidden="true">→</i> ')}</b>
  <span class="lq-rstats"><span class="lq-rs">${g.rows.length} quotation${g.rows.length===1?'':'s'}</span>${nv?`<span class="lq-rs ok">${nv} valid</span>`:'<span class="lq-rs">none valid</span>'}${soon?`<span class="lq-rs soon">${soon} ending soon</span>`:''}</span></button>
  ${open?`<div class="lq-rtable-wrap"><table class="lq-rtable"><colgroup><col class="c-sup"><col class="c-rates"><col class="c-val"><col class="c-con"><col class="c-act"></colgroup><thead><tr><th>Supplier</th><th>Lorries and rates on this route</th><th>Validity</th><th>Contact</th><th class="act"><span class="lq-sr">Open</span></th></tr></thead><tbody>
   ${g.rows.map(r=>{const q=r.q;const pr=r.lines.filter(l=>l.rate!=null);return `<tr class="${r.st}" data-lq-open="${esc(q.id)}" tabindex="0" title="Open ${esc(q.supplier)}"><td><b class="lq-sup">${esc(q.supplier)}</b>${q.ref?`<small>Ref ${esc(q.ref)}</small>`:''}${(()=>{const o=[...new Set(r.lines.map(l=>routeLabel(l.from,l.to)))].filter(x=>upP(x)!==upP(g.label)&&x!=='Any route');return o.length?`<small title="The route as this quotation writes it">${o.map(esc).join('<br>')}</small>`:''})()}</td>
    <td><span class="lq-rates">${pr.slice(0,4).map(l=>`<span class="lq-chip${l.availability==='Not available'?' off':''}${r.hit&&r.hit.has(l)?' hit':''}"><b>${esc(l.vehicle)}</b> RM ${money(l.rate)}<small>/ ${esc(String(l.per||'Trip').toLowerCase())}</small></span>`).join('')}${pr.length>4?`<span class="lq-chip more">+${pr.length-4} more</span>`:''}${!pr.length?'<span class="lq-muted">no rate</span>':''}</span></td>
    <td>${validityPill(q)}${canEdit()&&askable(q)?`<button type="button" class="lq-link lq-asklink" data-lq-askopen="${esc(q.id)}">Ask for new rates</button>`:''}</td><td>${esc(q.contact||'')}${q.phone?`<small>${esc(q.phone)}</small>`:''}</td><td class="act"><button type="button" class="lq-btn sm" data-lq-open="${esc(q.id)}">Open</button></td></tr>`}).join('')}</tbody></table></div>`:''}</section>`}
/** a quotation on a page of its own: its lorries and rates, terms and history — and every supplier's rate for the same lorries */
function quotePage(q){const st=stateOf(q);const priced=(q.lines||[]).filter(l=>l.rate!=null);
 const mine=new Set((q.lines||[]).map(l=>routeKey(l.from,l.to)+'#'+vehicleKey(l.vehicle).key+'#'+(l.per||'Trip')));
 const was=S.show;S.show='all';const G=groups(offers()).filter(g=>mine.has(g.rk+'#'+g.vk+'#'+g.per)&&g.items.length>1);S.show=was;
 return `<article class="lq-card lq-qpage ${st}" data-q="${esc(q.id)}"><header class="lq-qph"><span class="lq-qic">${esc(String(q.supplier).trim().slice(0,2).toUpperCase())}</span>
   <div><h2>${esc(q.supplier)}</h2><small>${[q.ref?'Ref '+esc(q.ref):'',q.quoteDate?'Quoted '+esc(dlabel(q.quoteDate)):'',`${priced.length} rate${priced.length===1?'':'s'}`].filter(Boolean).join(' · ')}</small></div>${validityPill(q)}</header>
  ${S.ask===q.id&&askable(q)?askHtml(q):''}
  <div class="lq-tablewrap"><table class="lq-table"><thead><tr><th>Lorry</th><th>Route</th><th class="r">Rate (RM)</th><th>Per</th><th class="r">Lorries</th><th>Availability</th><th>Note</th></tr></thead><tbody>
   ${(q.lines||[]).map(l=>`<tr class="${S.flash===q.id+':'+l.id?'flash':''}"><td><b>${esc(l.vehicle)}</b></td><td>${esc(routeLabel(l.from,l.to))}</td><td class="r num">${l.rate!=null?money(l.rate):'—'}</td><td>${esc(l.per)}</td><td class="r num">${l.units!=null?l.units:'—'}</td>
    <td><span class="lq-av"><i class="lq-dot ${AV_CLS[l.availability]||'ok'}"></i>${esc(l.availability)}${l.availNote?` <small>${esc(l.availNote)}</small>`:''}</span></td><td>${esc(l.note||'')}</td></tr>`).join('')}</tbody></table></div>
  ${termsWords(q.terms).length?`<div class="lq-tchips">${termsWords(q.terms).map(w=>`<span class="lq-tchip${/at cost/.test(w)?' warn':/included/.test(w)?' good':''}">${esc(w)}</span>`).join('')}</div>`:''}
  <dl class="lq-meta">${q.validFrom?`<div><dt>Valid from</dt><dd>${esc(dlabel(q.validFrom))}</dd></div>`:''}<div><dt>Valid until</dt><dd>${esc(dlabel(q.validUntil))}</dd></div>
   ${q.contact||q.phone?`<div><dt>Contact</dt><dd>${esc(q.contact||'')}${q.phone?` · <a href="tel:${esc(q.phone.replace(/[^\d+]/g,''))}">${esc(q.phone)}</a>`:''}</dd></div>`:''}
   <div><dt>Saved</dt><dd>${esc(q.updatedBy||q.createdBy||'')}${q.updatedAt?' · '+esc(dlabel(String(q.updatedAt).slice(0,10))):''}</dd></div></dl>
  ${q.notes?`<p class="lq-notes">${esc(q.notes).replace(/\n/g,'<br>')}</p>`:''}${lqHistHtml(q)}</article>
  ${G.length?`<section class="lq-route-sec"><h3 class="lq-h">The same lorries from the other suppliers <small>${G.length} lorr${G.length===1?'y':'ies'}</small></h3><div class="lq-grid">${G.map(groupCard).join('')}</div></section>`:''}`}
function pageBar(){const q=S.page==='quote'&&S.quotes.find(x=>x.id===S.cur);const ed=canEdit();
 const what=q?`<span class="lq-crumb"><b>${esc(q.supplier)}</b>${q.ref?' · Ref '+esc(q.ref):''}</span>`:`<span class="lq-crumb"><b>${{compare:'Compare rates',plan:'Plan a trip',insights:'Insights'}[S.page]||''}</b></span>`;
 const acts=q?`<span class="lq-pageacts">${askable(q)?`<button type="button" class="lq-btn" data-lq-ask="${esc(q.id)}" aria-expanded="${S.ask===q.id}">Ask for new rates</button>`:''}${ed?`<button type="button" class="lq-btn" data-lq-edit="${esc(q.id)}">${ICON.pen}<span>Edit</span></button><button type="button" class="lq-btn" data-lq-renew="${esc(q.id)}" title="Renew — the same rates with a new validity (it replaces this one; the old rates stay in its history)">${ICON.renew}<span>Renew</span></button><button type="button" class="lq-btn lq-del" data-lq-del="${esc(q.id)}">Delete</button>`:''}</span>`:'';
 return `<div class="lq-pagebar"><button type="button" class="lq-btn" data-lq-tolist>← Lorry Quotes</button>${what}${acts}</div>`}

/* ───────── Plan a trip: for this route, on this date, this cargo — what each supplier would charge, all in ───────── */
const normP=v=>String(v||'').trim().toUpperCase().replace(/\s+/g,' ');
function planLorries(){const m=new Map();for(const q of S.quotes)for(const l of q.lines||[]){if(l.rate==null||(l.per||'Trip')!=='Trip')continue;const vk=vehicleKey(l.vehicle);
  const sp=window.BMLorry?window.BMLorry.parse(l.vehicle):null;if(!m.has(vk.key))m.set(vk.key,{key:vk.key,name:vk.name,t:sp&&sp.tonnes!=null?+sp.tonnes:null})}
 return [...m.values()].sort((a,b)=>(a.t??999)-(b.t??999)||a.name.localeCompare(b.name))}
function planModel(){const P=S.plan;const d=P.date||S.today;const W=+String(P.t).replace(',','.')>0?+String(P.t).replace(',','.'):null;const N=Math.max(1,Math.min(99,Math.round(+P.n||1)));
 const fr=normP(P.from),to=normP(P.to);const sameP=(a,b)=>!a||!b||a===b||a.includes(b)||b.includes(a)||placeK(a)===placeK(b);
 const by=new Map();
 for(const q of S.quotes){const okDate=(!q.validFrom||q.validFrom<=d)&&q.validUntil>=d;
  for(const l of q.lines||[]){if(l.rate==null||(l.per||'Trip')!=='Trip')continue;const lf=normP(l.from),lt=normP(l.to);
   if(!sameP(fr,lf)||!sameP(to,lt))continue;
   const vk=vehicleKey(l.vehicle);const sp=window.BMLorry?window.BMLorry.parse(l.vehicle):null;
   const x={q,l,okDate,exact:!!(lf||lt),rate:+l.rate,vk:vk.key,name:vk.name,t:sp&&sp.tonnes!=null?+sp.tonnes:null,ok:okDate&&l.availability!=='Not available'};
   const k=q.supplier.toUpperCase();(by.get(k)||by.set(k,{name:q.supplier,lines:[]}).get(k)).lines.push(x)}}
 // 1C79: a rate far out of line with the other suppliers' rates for the same lorry is marked "check" and never called the cheapest
 const rv=new Map();for(const s of by.values())for(const x of s.lines)if(x.ok){const a=rv.get(x.vk)||[];a.push({k:s.name.toUpperCase(),r:x.rate});rv.set(x.vk,a)}
 for(const s of by.values())for(const x of s.lines){const ot=(rv.get(x.vk)||[]).filter(o=>o.k!==s.name.toUpperCase()).map(o=>o.r).sort((a,b)=>a-b);
  const m=ot.length?(ot.length%2?ot[(ot.length-1)/2]:(ot[ot.length/2-1]+ot[ot.length/2])/2):0;x.odd=m>0&&(x.rate>m*5||x.rate<m/5)}
 const rows=[];
 for(const s of by.values()){
  // a rate for this exact route beats one the supplier gave for any route
  const keys=new Set(s.lines.filter(x=>x.exact).map(x=>x.vk));const L=s.lines.filter(x=>x.exact||!keys.has(x.vk));
  const ok=L.filter(x=>x.ok);let best=null;
  if(P.vk){const c=ok.filter(x=>x.vk===P.vk).sort((a,b)=>a.rate-b.rate)[0];if(c)best={parts:[{x:c,n:N}],total:c.rate*N,lorries:N}}
  else if(W){const sizes=new Map();for(const x of ok)if(x.t>0&&(!sizes.has(x.t)||sizes.get(x.t).rate>x.rate))sizes.set(x.t,x);const Z=[...sizes.values()];
   const opt=parts=>({parts,total:parts.reduce((a,p)=>a+p.x.rate*p.n,0),lorries:parts.reduce((a,p)=>a+p.n,0)});const cands=[];
   for(const B of Z){cands.push(opt([{x:B,n:Math.ceil(W/B.t-1e-9)}]));const nB=Math.floor(W/B.t+1e-9),rem=W-nB*B.t;
    if(nB>0&&rem>1e-9)for(const Sm of Z)if(Sm.t<B.t)cands.push(opt([{x:B,n:nB},{x:Sm,n:Math.ceil(rem/Sm.t-1e-9)}]))}
   best=cands.sort((a,b)=>a.total-b.total||a.lorries-b.lorries)[0]||null}
  if(best){const q0=best.parts[0].x.q;rows.push({name:s.name,...best,q:q0,anyRoute:best.parts.some(p=>!p.x.exact),avail:best.parts.map(p=>p.x.l.availability),terms:q0.terms||{},use:true,odd:best.parts.some(p=>p.x.odd)});continue}
  // why this supplier cannot do it
  const want=P.vk?L.filter(x=>x.vk===P.vk):L.filter(x=>x.t>0);if(!want.length||(!P.vk&&!W))continue;
  const w0=want[0];const why=!w0.okDate?(w0.q.validUntil<d?`its rate ended ${dlabel(w0.q.validUntil)}`:`its rate starts ${dlabel(w0.q.validFrom)}`):w0.l.availability==='Not available'?`no lorry${w0.l.availNote?' — '+w0.l.availNote:''}`:'';
  rows.push({name:s.name,parts:[{x:w0,n:P.vk?N:1}],total:null,q:w0.q,why,use:false})}
 rows.sort((a,b)=>(b.use-a.use)||(!!a.odd-!!b.odd)||((a.total??1e12)-(b.total??1e12))||a.name.localeCompare(b.name));
 return {rows,W,N,d,fr,to}}
function planHtml(){if(!S.quotes.length)return emptyHtml();
 const P=S.plan;const LS=planLorries();if(P.vk&&!LS.some(x=>x.key===P.vk))P.vk='';
 const places=[...new Set(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[l.from,l.to])).filter(Boolean))].sort();
 const M=planModel();const use=M.rows.filter(r=>r.use),off=M.rows.filter(r=>!r.use);const fair=use.filter(r=>!r.odd),lo=fair[0];const max=Math.max(...(fair.length?fair:use).map(r=>r.total),1);
 const ask=!P.vk&&!M.W;
 const what=P.vk?`${M.N} × ${esc((LS.find(x=>x.key===P.vk)||{}).name||'lorry')}`:M.W?`${String(P.t).replace(/\.0+$/,'')} t of cargo`:'';
 return `<section class="lq-card lq-plan">
  <div class="lq-plan-h"><div><h3 class="lq-ch">Plan a trip <small>what each supplier would charge for this trip, on this date — valid rates only</small></h3></div></div>
  <div class="lq-plan-in">
   <label><span class="lq-lab">From</span><input data-lq-plan="from" value="${esc(P.from)}" list="lqPlanPlaces" placeholder="Any place" autocomplete="off"></label>
   <label><span class="lq-lab">To</span><input data-lq-plan="to" value="${esc(P.to)}" list="lqPlanPlaces" placeholder="Any place" autocomplete="off"></label>
   <label><span class="lq-lab">On</span><input data-lq-plan="date" type="date" value="${esc(P.date||S.today)}"></label>
   <label class="w2"><span class="lq-lab">Lorry</span><select data-lq-plan="vk"><option value="">By the cargo weight — the cheapest lorries for it</option>${LS.map(x=>`<option value="${esc(x.key)}"${x.key===P.vk?' selected':''}>${esc(x.name)}</option>`).join('')}</select></label>
   ${P.vk?`<label><span class="lq-lab">How many lorries</span><input data-lq-plan="n" value="${esc(P.n)}" inputmode="numeric" placeholder="1"></label>`
     :`<label><span class="lq-lab">Cargo weight (t)</span><input data-lq-plan="t" value="${esc(P.t)}" inputmode="decimal" placeholder="e.g. 18"></label>`}
   <datalist id="lqPlanPlaces">${places.map(v=>`<option value="${esc(v)}"></option>`).join('')}</datalist>
  </div>
  ${ask?`<p class="lq-plan-ask">Choose a lorry, or type the cargo weight — the cheapest lorries for it are worked out for each supplier (for 18 t: one 20T, or two 10T, whichever costs less).</p>`
  :!M.rows.length?`<p class="lq-plan-ask">No supplier has a rate for ${esc(what)}${M.fr||M.to?` from ${esc(P.from||'anywhere')} to ${esc(P.to||'anywhere')}`:''}. Try <b>Any place</b>, another lorry, or ask the suppliers for a quotation.</p>`
  :`<p class="lq-plan-sum">${use.length?`<b>${use.length} supplier${use.length===1?'':'s'}</b> can carry ${esc(what)}${M.fr||M.to?` from <b>${esc(P.from||'anywhere')}</b> to <b>${esc(P.to||'anywhere')}</b>`:''} on <b>${esc(dlabel(M.d))}</b>.${lo&&fair[1]?` <b>${esc(lo.name)}</b> is the cheapest — RM ${money(fair[1].total-lo.total)} less than ${esc(fair[1].name)}.`:''}${use.length>fair.length?` <span class="lq-oddtag">Check</span> ${use.filter(r=>r.odd).map(r=>esc(r.name)).join(', ')}: a rate far out of line with the others — a typing slip?`:''}`:'No supplier can do it on that date.'}</p>
   <ol class="lq-prank">${use.map((r,i)=>planRow(r,i,lo,max)).join('')}</ol>
   ${off.length?`<details class="lq-poff"><summary>${off.length} cannot be used for this trip</summary><ul>${off.map(r=>`<li><b>${esc(r.name)}</b> — ${esc(r.parts[0].x.name)}: ${esc(r.why)} <button type="button" class="lq-link" data-lq-open="${esc(r.q.id)}" data-line="${esc(r.parts[0].x.l.id)}">open</button></li>`).join('')}</ul></details>`:''}`}
 </section>`}
function planRow(r,i,lo,max){const best=r===lo;const tw=termsWords(r.terms);const ph=String(r.q.phone||'').replace(/[^\d+]/g,'');
 const av=[...new Set(r.avail)].filter(a=>a!=='Available');const left=dayNo(r.q.validUntil)-dayNo(S.today);
 const per=r.lorries>0?r.total/r.lorries:null;const pt=S.plan.vk?null:(+String(S.plan.t).replace(',','.')||0);
 return `<li class="${best?'best':''}">
  <span class="lq-rank">${i+1}</span>
  <div class="lq-p-who"><b>${esc(r.name)}${best?' <em class="lq-lowtag">Cheapest</em>':r.odd?' <em class="lq-oddtag" title="A rate far out of line with the other suppliers\' rates for this lorry — open the quotation to check it">Check</em>':''}</b>
   <small>${r.parts.map(p=>`${p.n} × ${esc(p.x.name)} <span class="lq-muted">(RM ${money(p.x.rate)})</span>${p.x.l.units!=null&&p.n>p.x.l.units?` <em class="warn">they have ${p.x.l.units}</em>`:''}`).join(' + ')}${r.anyRoute?' · <em class="ind">any-route rate</em>':''}</small>
   <small>${left<=14?`<em class="warn">valid until ${esc(dlabel(r.q.validUntil))}</em>`:`valid until ${esc(dlabel(r.q.validUntil))}`}${av.length?` · <em class="warn">${esc(av.join(', ').toLowerCase())}</em>`:''}${tw.length?' · '+tw.map(esc).join(' · '):''}</small></div>
  <div class="lq-p-bar" aria-hidden="true"><i style="width:${Math.min(100,Math.max(4,Math.round(r.total/max*100)))}%"></i></div>
  <div class="lq-p-tot"><b>RM ${money(r.total)}</b><small>${best?'the lowest':lo&&!r.odd?`+RM ${money(r.total-lo.total)} · ${pct(r.total/lo.total-1)}`:''}${pt?`${best||(lo&&!r.odd)?' · ':''}RM ${money(r.total/pt)}/t`:''}</small></div>
  <div class="lq-p-act">${ph?`<a class="lq-ibtn" href="tel:${esc(ph)}" title="Call ${esc(r.q.contact||r.name)} — ${esc(r.q.phone)}" aria-label="Call ${esc(r.name)}">${ICON.phone}</a>`:''}<button type="button" class="lq-ibtn" data-lq-open="${esc(r.q.id)}" data-line="${esc(r.parts[0].x.l.id)}" title="Open the quotation" aria-label="Open the quotation of ${esc(r.name)}">${ICON.pen}</button></div>
 </li>`}

/* ───────── Insights: which supplier for which lorry, how far apart, how long the rates last, how they moved ───────── */
const PAL={light:['#2f6fed','#e8590c','#7a1454','#4c5a09','#b3209b','#8490a6','#47158f','#a65a65'],dark:['#6c9bff','#ff8a4c','#e263b1','#70742f','#8b5689','#d8e5fd','#7c59e3','#dbb1b7']};   // 1D19: the same colours as Quote records (--qr-s1…8)
const darkUi=()=>document.documentElement.dataset.theme==='dark';
// 1C79: a supplier keeps its colour everywhere (Compare, Insights): by its place among all suppliers, A to Z
function supColors(names){const pal=PAL[darkUi()?'dark':'light'];const all=[...new Set([...S.quotes.map(q=>String(q.supplier).trim().toUpperCase()),...names.map(n=>String(n).trim().toUpperCase())])].sort();
 const m=new Map();for(const n of names){const k=String(n).trim().toUpperCase();const i=all.indexOf(k);m.set(k,i<pal.length?pal[i]:darkUi()?'#475569':'#c3ccd8')}return m}
const median=a=>{const s=[...a].sort((x,y)=>x-y);const n=s.length;return n?(n%2?s[(n-1)/2]:(s[n/2-1]+s[n/2])/2):null};
const pct=v=>{const r=Math.round(v*100);return r===0?'±0%':(r>0?'+':'−')+Math.abs(r)+'%'};
function insightModel(){
 // the valid quotations (the search and the route chosen narrow it too, like Compare)
 const save=S.show;S.show='valid';const now=offers();S.show=save;
 const list=S.route?now.filter(o=>o.rk===S.route):now;const G=groups(list).filter(g=>g.items.some(x=>x.use));
 const sup=new Map();const key=n=>String(n).toUpperCase();
 for(const g of G){const use=g.items.filter(x=>x.use);const med=median(use.map(x=>x.rate));
  for(const o of use){const k=key(o.q.supplier);const s=sup.get(k)||{name:o.q.supplier,lorries:0,wins:0,offs:[],avail:0,lines:0,ends:o.q.validUntil,quotes:new Set()};
   s.lorries++;s.lines++;if(o.l.availability==='Available')s.avail++;if(g.low===o)s.wins++;if(use.length>1&&med&&!o.odd)s.offs.push(o.rate/med-1);
   if(o.q.validUntil<s.ends)s.ends=o.q.validUntil;s.quotes.add(o.q.id);sup.set(k,s)}}
 const sups=[...sup.values()].map(s=>({...s,vs:s.offs.length?s.offs.reduce((a,b)=>a+b,0)/s.offs.length:null}))
  .sort((a,b)=>b.wins-a.wins||(a.vs??0)-(b.vs??0)||b.lorries-a.lorries||a.name.localeCompare(b.name));
 // earlier rates of the same supplier for the same lorry (any quotation, expired too): how they moved
 const all=[];for(const q of S.quotes)for(const l of q.lines||[]){if(l.rate==null)continue;const vk=vehicleKey(l.vehicle);
  all.push({q,l,rate:+l.rate,date:q.quoteDate||q.validFrom||String(q.createdAt||'').slice(0,10),k:routeKey(l.from,l.to)+'#'+vk.key+'#'+(l.per||'Trip'),sup:key(q.supplier)})}
 const moves=[];const byKS=new Map();for(const x of all){const k=x.k+'|'+x.sup;(byKS.get(k)||byKS.set(k,[]).get(k)).push(x)}
 for(const arr of byKS.values()){if(arr.length<2)continue;arr.sort((a,b)=>String(a.date).localeCompare(String(b.date)));const a=arr[arr.length-2],b=arr[arr.length-1];
  if(a.rate>0&&Math.abs(b.rate/a.rate-1)>=0.005)moves.push({sup:b.q.supplier,label:vehicleKey(b.l.vehicle).name,route:routeName(b.l.from,b.l.to),from:a.rate,to:b.rate,d0:a.date,d1:b.date,ch:b.rate/a.rate-1})}
 moves.sort((a,b)=>Math.abs(b.ch)-Math.abs(a.ch));
 return {G,sups,all,moves}}
function insightsHtml(){if(!S.quotes.length)return emptyHtml();
 const M=insightModel();
 const routes=routesOf((()=>{const s=S.show;S.show='valid';const o=offers();S.show=s;return o})());if(S.route&&!routes.some(r=>r.rk===S.route))S.route='';
 const routeSel=routes.length>1?`<label class="lq-route">Route <select data-lq-route><option value="">Every route (${routes.length})</option>${routes.map(r=>`<option value="${esc(r.rk)}"${r.rk===S.route?' selected':''}>${esc(r.label)} · ${r.n}</option>`).join('')}</select></label>`:'';
 if(!M.G.length)return `${routeSel?`<div class="lq-subbar">${routeSel}</div>`:''}<section class="lq-card lq-none"><p>No valid rate to compare${S.q?` for “${esc(S.q)}”`:''}. Insights use the quotations valid now.</p></section>`;
 const col=supColors(M.sups.map(s=>s.name));   // 1C78: the list of findings is gone (asked for) — the cards say it
 return `<div class="lq-subbar">${routeSel}<span class="lq-legend"><span>From the quotations valid today${S.q?` · matching “${esc(S.q)}”`:''}</span></span></div>
 <div class="lq-ins">
  <section class="lq-card lq-insc lq-score"><h3 class="lq-ch">Suppliers, side by side <small>lowest for · against the middle price · available</small></h3>
   <ol class="lq-sups">${M.sups.map((s,i)=>{const share=s.lines?Math.round(s.avail/s.lines*100):0;const left=dayNo(s.ends)-dayNo(S.today);
    return `<li><span class="lq-rank">${i+1}</span><span class="lq-sname"><i style="background:${col.get(s.name.toUpperCase())}"></i><b title="${esc(s.name)}">${esc(short(s.name))}</b><small>${s.lorries} lorr${s.lorries===1?'y':'ies'} · until ${esc(dlabel(s.ends))}${left<=14?' <em class="warn">soon</em>':''}</small></span>
     <span class="lq-wins" title="The lowest usable rate for ${s.wins} of ${M.G.length}">${Array.from({length:M.G.length},(_,j)=>`<i class="${j<s.wins?'on':''}"></i>`).join('')}<small>${s.wins} of ${M.G.length}</small></span>
     <span class="lq-vs ${s.vs==null||Math.round(s.vs*100)===0?'':s.vs<0?'good':'bad'}" title="On average, against the middle price of each lorry it quotes">${s.vs==null?'<small>only one</small>':pct(s.vs)}</span>
     <span class="lq-avail" title="${share}% of its lorries are available"><span class="lq-meter"><i style="width:${share}%"></i></span><small>${share}%</small></span></li>`}).join('')}</ol></section>
  <section class="lq-card lq-insc lq-wide lq-mxcard"><h3 class="lq-ch">Every lorry, every supplier <small>the lowest usable rate in green · the dearest in red · per trip and per day apart</small></h3>
   ${matrixHtml(M,col)}</section>
  <section class="lq-card lq-insc lq-tlcard"><h3 class="lq-ch">How long the rates last <small>each quotation from its date to “valid until” · today marked</small></h3>${timelineHtml(col,null,12)}</section>
  <section class="lq-card lq-insc lq-wide lq-trcard"><div class="lq-chh"><h3 class="lq-ch">How the rates moved <small>every quotation of the lorry, expired ones too</small></h3>
   <label class="lq-route">Lorry <select data-lq-trend>${trendKeys(M).map(t=>`<option value="${esc(t.k)}"${t.k===S.trend?' selected':''}>${esc(t.label)}</option>`).join('')}</select></label></div>
   <div class="lq-trend" data-lq-trendbox></div><div class="lq-tip" hidden></div></section>
 </div>`}
/* 1D19 · a column a supplier: as many as can be read, the others a page further (nothing is read sideways) */
function colPage(sups,wide){const W=(S.host&&S.host.clientWidth)||1200;if(W<640)return {sups,pager:''};
 const fit=Math.max(3,Math.floor((W-wide)/94)),pages=Math.ceil(sups.length/fit);if(pages<2)return {sups,pager:''};
 const at=Math.min(pages-1,S.colAt||0),from=Math.min(at*fit,sups.length-fit);S.colAt=at;
 return {sups:sups.slice(from,from+fit),pager:`<div class="lq-pager"><span><b>${from+1} to ${from+fit}</b> of ${sups.length} suppliers</span><button type="button" class="lq-btn sm" data-lq-cols="-1" ${at?'':'disabled'}>Previous</button><button type="button" class="lq-btn sm" data-lq-cols="1" ${at<pages-1?'':'disabled'}>Next</button></div>`}}
function matrixHtml(M,col){const PG=colPage(M.sups,310),sups=PG.sups;
 const rows=M.G.map(g=>{const by=new Map();for(const o of g.items)if(o.use){const k=o.q.supplier.toUpperCase();if(!by.has(k)||by.get(k).rate>o.rate)by.set(k,o)}
  const fair=[...by.values()].filter(o=>!o.odd),vals=(fair.length?fair:[...by.values()]).map(o=>o.rate);const lo=Math.min(...vals),hi=Math.max(...vals);   // 1C79: a rate marked "Check" sets neither end
  return `<tr><th scope="row"><b>${esc(g.label)}</b><small>${g.rk.startsWith('* → *')?'any route':esc(g.rlabel)} · per ${esc(g.per.toLowerCase())}${by.size>5?`<span class="lq-only5"> · the 5 lowest of ${by.size}</span>`:''}</small></th>${sups.map(s=>{const o=by.get(s.name.toUpperCase());if(!o)return '<td class="none">—</td>';const nth=[...by.values()].filter(x=>x.rate<o.rate).length;
   const t=o.odd?(o.odd==='high'?1:0):hi>lo?(o.rate-lo)/(hi-lo):0;const cls=o.odd?'odd':o.rate===lo&&vals.length>1?'low':o.rate===hi&&vals.length>1?'high':'';
   return `<td class="${cls}" style="--t:${t.toFixed(3)};order:${nth}" data-sup="${esc(short(s.name))}"${nth>4?' data-far':''} title="${esc(s.name)} · ${esc(g.label)}: RM ${money(o.rate)} per ${esc(g.per.toLowerCase())}${vals.length>1&&o.rate>lo?` (${pct(o.rate/lo-1)} above the lowest)`:''} · ${esc(o.l.availability)}${o.odd?` · far ${o.odd==='high'?'above':'below'} the other rates — check the quotation`:''}"><button type="button" data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}">${money(o.rate)}${o.l.availability!=='Available'?`<i class="lq-dot ${AV_CLS[o.l.availability]}"></i>`:''}</button></td>`}).join('')}</tr>`}).join('');
 return `${PG.pager}<div class="lq-mxwrap"><table class="lq-mx"><thead><tr><th scope="col">Lorry</th>${sups.map(s=>`<th scope="col" title="${esc(s.name)}"><i style="background:${col.get(s.name.toUpperCase())}"></i>${esc(short(s.name))}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`}
const TL_MAX=8;   // 1D19: a long timeline shows the quotations that end next, then "Show all"
function timelineHtml(col,list,most){const MAX=most||TL_MAX;let qs=(list||S.quotes).filter(q=>q.validUntil).sort((a,b)=>String(a.supplier).localeCompare(b.supplier)||String(a.validUntil).localeCompare(b.validUntil));
 const every=qs.length;if(every>MAX+2&&!S.tlAll)qs=[...qs].sort((a,b)=>(stateOf(a)==='expired')-(stateOf(b)==='expired')||String(a.validUntil).localeCompare(b.validUntil)).slice(0,MAX);
 if(!qs.length)return '';const t=dayNo(S.today);const start=q=>dayNo(q.validFrom||q.quoteDate||String(q.createdAt||'').slice(0,10))??dayNo(q.validUntil)-30;
 let lo=Math.min(t-30,...qs.map(start)),hi=Math.max(t+30,...qs.map(q=>dayNo(q.validUntil)));lo=Math.max(lo,t-400);hi=Math.min(hi,t+500);const span=Math.max(1,hi-lo);
 const x=d=>Math.max(0,Math.min(100,(d-lo)/span*100)),phone=((S.host&&S.host.clientWidth)||1200)<640,room=phone?30:16;   // 1D19: words that do not fit in a short bar stand beside it
 const months=[];{const d=new Date(lo*864e5);d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+1);while(d.getTime()/864e5<=hi){months.push({x:x(d.getTime()/864e5),l:MON[d.getUTCMonth()]+(d.getUTCMonth()===0?' '+d.getUTCFullYear():'')});d.setUTCMonth(d.getUTCMonth()+(span>420?2:1))}}
 return `<div class="lq-tl"><div class="lq-tlaxis"><span></span><div>${months.map(m=>`<i style="left:${m.x}%">${m.l}</i>`).join('')}</div></div>
  ${qs.map(q=>{const st=stateOf(q);const a=x(start(q)),b=x(dayNo(q.validUntil));const left=dayNo(q.validUntil)-t;
   return `<div class="lq-tlrow ${st}"><span class="lq-tlname"><i style="background:${col.get(q.supplier.toUpperCase())||'var(--faint)'}"></i><b title="${esc(q.supplier)}">${esc(short(q.supplier))}</b><small>${q.ref?esc(q.ref):''}</small></span>
    <div class="lq-tltrack"><span class="lq-tlbar${b-a<room?(b>(phone?66:74)?' out l':' out r'):''}" style="left:${a}%;width:${Math.max(.8,b-a)}%" title="${esc(q.supplier)}${q.ref?' · '+esc(q.ref):''}: ${esc(dlabel(q.validFrom||q.quoteDate))} – ${esc(dlabel(q.validUntil))}"><button type="button" data-lq-open="${esc(q.id)}">${st==='expired'?'expired':st==='soon'?(left<=0?'ends today':`${left} d left`):st==='future'?'not yet':`until ${esc(phone?dlabel(q.validUntil).replace(/ \d{4}$/,''):dlabel(q.validUntil))}`}</button></span>
     <span class="lq-tltoday" style="left:${x(t)}%"></span></div></div>`}).join('')}
  <div class="lq-tlfoot"><span></span><div><span class="lq-tltag" style="left:${x(t)}%">Today</span></div></div>
  ${every>MAX+2?`<div class="lq-tlmore"><span>${S.tlAll?`All ${every} quotations, supplier by supplier`:`The ${qs.length} that end next, of ${every} quotations`}</span><button type="button" class="lq-btn sm" data-lq-tlall>${S.tlAll?`Show the ${MAX} that end next`:`Show all ${every}`}</button></div>`:''}</div>`}
function trendKeys(M){const m=new Map();for(const x of M.all){const vk=vehicleKey(x.l.vehicle);const per=x.l.per||'Trip';const r=routeName(x.l.from,x.l.to);
  const k=x.k;const e=m.get(k)||{k,label:`${vk.name} · ${r==='Any route'?'any route':r} · per ${per.toLowerCase()}`,n:0};e.n++;m.set(k,e)}
 const out=[...m.values()].sort((a,b)=>b.n-a.n||a.label.localeCompare(b.label));if(!out.some(t=>t.k===S.trend))S.trend=out[0]?out[0].k:'';return out}
function drawTrend(){const box=S.host&&S.host.querySelector('[data-lq-trendbox]');if(!box)return;const W=Math.max(320,box.clientWidth),H=260;
 const M=insightModel();const pts=M.all.filter(x=>x.k===S.trend&&x.date).map(x=>({...x,d:dayNo(x.date)})).filter(x=>x.d!=null);
 if(!pts.length){box.innerHTML='<p class="lq-muted" style="padding:14px">No dated rate for this lorry.</p>';return}
 const names=[...new Set(M.sups.map(s=>s.name).concat(pts.map(p=>p.q.supplier)))];const col=supColors(names);
 const by=new Map();for(const p of pts){const k=p.q.supplier.toUpperCase();(by.get(k)||by.set(k,[]).get(k)).push(p)}
 const t=dayNo(S.today);let x0=Math.min(...pts.map(p=>p.d),t-30),x1=Math.max(...pts.map(p=>p.d),t);if(x1-x0<60){x0-=30;x1+=30}
 // 1C79: a rate far out of line (5× the middle, or under a fifth) does not set the scale: drawn at the edge, marked, named in the tip
 const mid=(a=>a.length%2?a[(a.length-1)/2]:(a[a.length/2-1]+a[a.length/2])/2)([...pts.map(p=>p.rate)].sort((a,b)=>a-b));
 for(const p of pts)p.odd=pts.length>2&&mid>0&&(p.rate>mid*5?'high':p.rate<mid/5?'low':null);
 const v=pts.filter(p=>!p.odd).map(p=>p.rate);let y0=Math.min(...v),y1=Math.max(...v);const pad=(y1-y0)*.18||y1*.1||10;y0=Math.max(0,y0-pad);y1+=pad;
 const step=(()=>{const r=(y1-y0)/4;const p=10**Math.floor(Math.log10(r));return [1,2,2.5,5,10].map(m=>m*p).find(m=>m>=r)||r})();
 const ticks=[];for(let y=Math.ceil(y0/step)*step;y<=y1;y+=step)ticks.push(y);
 const L=58,R=16,T=14,B=30;const X=d=>L+(d-x0)/(x1-x0)*(W-L-R),Y=r=>T+(1-(Math.min(y1,Math.max(y0,r))-y0)/(y1-y0))*(H-T-B);
 const months=[];{const d=new Date(x0*864e5);d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+1);const n=(x1-x0)/30;const every=n>18?3:n>9?2:1;
  while(d.getTime()/864e5<=x1){months.push({x:X(d.getTime()/864e5),l:MON[d.getUTCMonth()]+(d.getUTCMonth()===0?' '+String(d.getUTCFullYear()).slice(2):'')});d.setUTCMonth(d.getUTCMonth()+every)}}
 let g=`<g class="grid">${ticks.map(y=>`<line x1="${L}" x2="${W-R}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}"/><text x="${L-8}" y="${(Y(y)+4).toFixed(1)}" text-anchor="end">${Math.round(y).toLocaleString('en-MY')}</text>`).join('')}</g>`;
 g+=`<g class="ax">${months.map(m=>`<text x="${m.x.toFixed(1)}" y="${H-8}" text-anchor="middle">${m.l}</text>`).join('')}</g>`;
 g+=`<line class="today" x1="${X(t).toFixed(1)}" x2="${X(t).toFixed(1)}" y1="${T}" y2="${H-B}"/><text class="todayl" x="${X(t).toFixed(1)}" y="${T-2}" text-anchor="middle">Today</text>`;
 const hits=[];
 for(const [k,arr] of by){arr.sort((a,b)=>a.d-b.d);const c=col.get(k)||'#888';
  const ok=arr.filter(p=>!p.odd);if(ok.length>1)g+=`<path class="ln" stroke="${c}" d="${ok.map((p,i)=>(i?'L':'M')+X(p.d).toFixed(1)+' '+Y(p.rate).toFixed(1)).join(' ')}"/>`;
  for(const p of arr.filter(p=>p.odd))g+=`<text class="lq-todd" x="${X(p.d).toFixed(1)}" y="${(Y(p.rate)+(p.odd==='high'?20:-10)).toFixed(1)}" text-anchor="middle">check</text>`;
  for(const p of arr){const st=stateOf(p.q);hits.push({x:X(p.d),y:Y(p.rate),p,c});
   g+=`<circle class="pt${st==='expired'?' exp':''}" cx="${X(p.d).toFixed(1)}" cy="${Y(p.rate).toFixed(1)}" r="5" fill="${st==='expired'?'var(--panel)':c}" stroke="${c}"/>`}}
 const leg=[...by.keys()].map(k=>{const s=by.get(k)[0].q.supplier;return `<span><i style="background:${col.get(k)}"></i>${esc(short(s))}</span>`}).join('')+'<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4" fill="none" stroke="currentColor" stroke-width="2"/></svg>expired</span>';
 box.innerHTML=`<svg class="lq-tsvg" style="width:${W}px;height:${H}px" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Rates of the lorry over time, by supplier">${g}</svg><div class="lq-tleg">${leg}</div>`;
 const svg=box.querySelector('svg');const tip=S.host.querySelector('.lq-tip');
 svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();const mx=e.clientX-r.left,my=e.clientY-r.top;let best=null,bd=400;
  for(const h of hits){const d=(h.x-mx)**2+(h.y-my)**2;if(d<bd){bd=d;best=h}}
  if(!best){tip.hidden=true;return}const p=best.p;const host=box.getBoundingClientRect(),card=box.parentElement.getBoundingClientRect();
  tip.innerHTML=`<b><i style="background:${best.c}"></i>${esc(p.q.supplier)}</b><span>RM ${money(p.rate)} per ${esc((p.l.per||'Trip').toLowerCase())}${p.odd?` — far ${p.odd==='high'?'above':'below'} the others, check it`:''}</span><small>quoted ${esc(dlabel(p.date))} · ${stateOf(p.q)==='expired'?'expired '+esc(dlabel(p.q.validUntil)):'until '+esc(dlabel(p.q.validUntil))}${p.q.ref?' · '+esc(p.q.ref):''}</small>`;
  tip.hidden=false;const tw=tip.offsetWidth;let lx=host.left-card.left+best.x+12;if(lx+tw>card.width-8)lx=host.left-card.left+best.x-tw-12;tip.style.left=lx+'px';tip.style.top=(host.top-card.top+best.y-10)+'px'});
 svg.addEventListener('pointerleave',()=>{tip.hidden=true})}

/* ───────── 1C78 · import the supplier's own quotation (Excel, PDF or a scan): read, then checked in the form ───────── */
const KEYV=/\b(lorry|lorries|truck|trailer|prime\s*mover|cnc|crane|hiab|ton|tons|tonne|tonner|\d+\s*t\b|\d+\s*ft|wheeler|van|low\s*-?\s*(?:loader|bed)|flatbed|forklift|tipper|curtain)/i;
const PER_OF={TRIP:'Trip',DAY:'Day',HOUR:'Hour',MONTH:'Month',TON:'Ton',TONNE:'Ton',LOT:'Lot'};
function isoOf(v){const s=String(v||'');let m;const M={jan:1,feb:2,mar:3,apr:4,may:5,jun:6,jul:7,aug:8,sep:9,oct:10,nov:11,dec:12};const y=n=>n<100?2000+n:n;
 const out=(Y,Mo,D)=>Mo>=1&&Mo<=12&&D>=1&&D<=31?`${y(Y)}-${String(Mo).padStart(2,'0')}-${String(D).padStart(2,'0')}`:'';
 if((m=/\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b/.exec(s)))return out(+m[1],+m[2],+m[3]);
 if((m=/\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b/.exec(s)))return out(+m[3],+m[2],+m[1]);
 if((m=/\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]*([a-z]{3,9})\.?[\s\-/.,]*(\d{4}|\d{2})\b/i.exec(s))&&M[m[2].slice(0,3).toLowerCase()])return out(+m[3],M[m[2].slice(0,3).toLowerCase()],+m[1]);
 if((m=/\b([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b/i.exec(s))&&M[m[1].slice(0,3).toLowerCase()])return out(+m[3],M[m[1].slice(0,3).toLowerCase()],+m[2]);
 return ''}
function validOf(text,base){const line=(String(text).match(/valid(?:ity)?\b[^\n]{0,90}/i)||[''])[0];
 const m=/(\d{1,3})\s*(days?|weeks?|months?)\b/i.exec(line);
 if(m){const from=isoOf((/\b(?:from|of|after)\b([^\n]{0,40})/i.exec(line.slice(m.index))||['',''])[1]);const t=new Date((from||base||S.today)+'T00:00:00Z');if(isNaN(t))return '';const n=+m[1],u=m[2].toLowerCase();
  if(u.startsWith('day'))t.setUTCDate(t.getUTCDate()+n);else if(u.startsWith('week'))t.setUTCDate(t.getUTCDate()+7*n);else t.setUTCMonth(t.getUTCMonth()+n);return t.toISOString().slice(0,10)}
 const d=isoOf(line.replace(/^[^\d]*?(?=\d)/,''));return d&&d>=(base||'0')?d:''}
/** what the file says, line by line, into the form's lines (the supplier, the dates, the route and the terms too) */
function readQuotation(text,meta){const L=window.BMLorry;const lines=[];const seen=new Set();
 const all=String(text||'').split(/\n/);
 const used=new Set();   // the lines the rate reader already took
 const norm=x=>String(x||'').toLowerCase().replace(/^\s*\d{1,2}[).]\s*/,'').replace(/[^a-z0-9]+/g,' ').trim();
 // a route written on the line itself: "(EXAMPLE TOWN - EXAMPLE PORT)", "EXAMPLE SITE → EXAMPLE PORT"
 const routeOn=t=>{const m=/\(\s*([A-Za-z][^()\d]{2,40}?)\s+(?:-|–|→|->|to)\s+([A-Za-z][^()\d]{2,40}?)\s*\)/i.exec(t)||/\b([A-Z][A-Z .'&]{2,40}?)\s*(?:→|->)\s*([A-Z][A-Z .'&]{2,40})\b/.exec(t);return m?[m[1].trim(),m[2].trim()]:['','']};
 const unitsOf=t=>{const m=/\b(\d{1,3})\s*(?:units?|nos?\.?|lorries|trucks|sets?)\b/i.exec(t)||/\b(?:qty|quantity|available)\s*[:=]?\s*(\d{1,3})\b/i.exec(t);return m?m[1]:''};
 for(const o of (L?L.ratesFromText(text):[]).filter(o=>!o.extra)){const vk=vehicleKey(o.text||o.label);const k=vk.key+'|'+o.rate+'|'+o.uom;if(seen.has(k))continue;seen.add(k);
  const src=String(o.text||'');used.add(src.trim());const pw=/(?:\/|\bper)\s*(day|hour|hr|month|ton|tonne)\b/i.exec(src);const rt=routeOn(src);
  lines.push({...blankLine(),vehicle:(o.spec&&o.spec.known?(o.spec.kind==='lorry'||!o.spec.kind?`${o.spec.label} lorry`:o.spec.label):String(o.label||o.text).slice(0,60)),rate:String(o.rate),
   per:PER_OF[String(o.uom||'').toUpperCase()]&&o.uom.toUpperCase()!=='TRIP'?PER_OF[o.uom.toUpperCase()]:pw?PER_OF[pw[1].toUpperCase().replace('HR','HOUR')]:'Trip',units:unitsOf(src),from:rt[0],to:rt[1]})}
 // a lorry the reader does not know (CNC, a model name …): a line with a lorry word and a price, outside the remarks
 let inRemarks=false;
 for(const raw of all){const t=raw.trim();if(/^(remarks?|terms|notes?|conditions?|additional)\b/i.test(t))inRemarks=true;if(inRemarks||!KEYV.test(t)||used.has(t))continue;
  const m=/(?:RM|MYR)?\s*(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{3,6}(?:\.\d{1,2})?)\s*(?:\/|per)?\s*(trip|day|hour|hr|month|ton|tonne)?\b/i.exec(t.replace(/\b\d+\s*(?:ft|t|ton|tons|tonne|tonner|m)\b/gi,' '));
  if(!m)continue;const rate=+m[1].replace(/,/g,'');if(!(rate>=50))continue;
  const name=t.slice(0,t.indexOf(m[0].trim())).replace(/^\s*(?:\d{1,2}[).]|[-•*])\s*/,'').replace(/\([^)]*\)/g,' ').replace(/[-:–|\s]+$/,'').replace(/\s+/g,' ').trim().slice(0,60)||t.slice(0,40);
  const vk=vehicleKey(name);const per=PER_OF[String(m[2]||'trip').toUpperCase().replace('HR','HOUR')]||'Trip';
  const nm=norm(vk.name||name);
  if([...seen].some(k=>k.startsWith(vk.key+'|'+rate+'|'))||lines.some(l=>l.rate===String(rate)&&(norm(l.vehicle)===nm||norm(l.vehicle).includes(nm)||nm.includes(norm(l.vehicle)))))continue;
  seen.add(vk.key+'|'+rate+'|'+per.toUpperCase());const rt=routeOn(t);
  lines.push({...blankLine(),vehicle:vk.name||name,rate:String(rate),per,units:unitsOf(t),from:rt[0],to:rt[1]})}
 const route=/\bfrom\s*[:\-]?\s*([A-Za-z][\w ,.'&()-]{2,60}?)\s+(?:to|→|->)\s+([A-Za-z][\w ,.'&()-]{2,60})/i.exec(text)||/\broute\s*[:\-]\s*([A-Za-z][\w ,.'&()]{2,60}?)\s+(?:to|→|->|-|–)\s+([A-Za-z][\w ,.'&()]{2,60})/i.exec(text)||/\borigin\s*[:\-]\s*([^\n]{3,60})\n[^\n]*?\bdestination\s*[:\-]\s*([^\n]{3,60})/i.exec(text);
 if(route)for(const l of lines){if(!l.from)l.from=route[1].trim();if(!l.to)l.to=route[2].trim()}
 const terms={toll:/toll[^\n]{0,50}\b(at\s*cost|excluded|exclusive|not\s*included|chargeable|extra|borne)/i.test(text)?'At cost':/toll[^\n]{0,40}\b(included|inclusive)/i.test(text)?'Included':'Not stated',waitFree:'',waitRate:'',payDays:''};
 const w=/waiting[^\n]{0,80}?(?:RM|MYR)\s*([\d,]+(?:\.\d{1,2})?)/i.exec(text);if(w)terms.waitRate=w[1].replace(/,/g,'');
 const wf=/(?:first|free|after)\s*(\d{1,2})\s*(?:hours?|hrs?)/i.exec(text);if(wf)terms.waitFree=wf[1];
 const pd=/(\d{1,3})\s*days?\s*(?:credit|payment|term)|payment[^\n]{0,30}?(\d{1,3})\s*days/i.exec(text);if(pd)terms.payDays=pd[1]||pd[2];
 const quoteDate=isoOf(meta.date)||isoOf((text.match(/\bdate\b[^\n]{0,40}/i)||[''])[0]);
 const heads=all.map(x=>x.trim()).filter(x=>x&&x.length<=70&&!/boilermech/i.test(x)&&!/[|]|\bRM\b|\d[\d,]*\.\d\d|^\d+[).\s]/i.test(x));
 const co=heads.find(x=>/\b(sdn\.?\s*bhd|bhd|plt|enterprise|co\.?\s*ltd)\b/i.test(x))||heads.find(x=>/\b(transport|logistics|haulage|trading|services|freight|express)\b/i.test(x));
 for(const l of lines)l.vehicle=String(l.vehicle).charAt(0).toUpperCase()+String(l.vehicle).slice(1);
 return {lines,terms,supplier:meta.supplier||co||'',ref:String(meta.ref||meta.quotationNo||(text.match(/\b(?:quotation|quote|ref(?:erence)?)[ \t]*(?:no\.?|number|#)[ \t]*[:\-]?[ \t]*([A-Z0-9][\w\/-]{2,30})/i)||text.match(/\bref(?:erence)?[ \t]*[:\-][ \t]*([A-Z0-9][\w\/-]{2,30})/i)||[])[1]||'').slice(0,60),
  quoteDate,validUntil:validOf(meta.validity?'valid '+meta.validity:text,quoteDate||S.today),contact:meta.attn||'',phone:(text.match(/(?:tel|phone|hp|mobile)\s*[:.]?\s*(\+?[\d][\d\s-]{6,16}\d)/i)||[])[1]||''}}
/* 1D19 · a rate table with a row for each trip — From | To | Lorry | Rate (and Per, Remarks): every rate keeps its own trip.
   The columns are told by their headings and each cell belongs to the heading it stands under; a From or To left empty is the
   one above it (merged cells). Before, the lorry and the rate were read and the trip was left out. */
const COLS=[['from',/^(from|origin|pick[\s-]*up( point| from| location)?|collection( point)?|loading( point)?|ex)$/i],['to',/^(to|destination|drop[\s-]*(off|point)?|deliver(y|ed)?( to| point)?|unloading( point)?|consignee)$/i],
 ['route',/^(route|trip|from\s*[-–/→]\s*to|from\s*\/\s*to|location|area)$/i],['vehicle',/lorry|truck|vehicle|trailer|equipment|^(type|size|tonnage|capacity)( of (lorry|truck|vehicle))?$/i],
 ['rate',/\b(rate|price|amount|cost|charge|harga|kadar)s?\b|^\(?(rm|myr)\)?$/i],['per',/^(per|unit|uom|basis)$/i],['note',/^(remarks?|notes?|catatan)$/i]];
function tableRates(pages){const out=[];let H=null,last={from:'',to:''};
 const mid=c=>(c.x0+c.x1)/2,clean=v=>String(v||'').replace(/\s+/g,' ').trim(),num=v=>{const m=/^(?:RM|MYR)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:\/\s*\w+|nett?)?$/i.exec(clean(v));return m?+m[1].replace(/,/g,''):null};
 for(const p of pages||[])for(const l of p.lines||[]){const cs=(l.cells||[]).filter(c=>clean(c.t));if(!cs.length)continue;
  const hd=cs.map(c=>{const t=clean(c.t).replace(/[:*]+$/,'');const k=COLS.find(([,r])=>r.test(t));return k?{k:k[0],x0:c.x0,x1:c.x1}:{k:'',x0:c.x0,x1:c.x1}});
  const has=k=>hd.some(h=>h.k===k);
  if((has('to')||has('route'))&&has('rate')&&!cs.some(c=>num(c.t)!=null)){H=hd;last={from:'',to:''};continue}
  if(!H)continue;
  const row={};for(const c of cs){let best=null,bd=1e9;for(const h of H){const over=Math.min(c.x1,h.x1)-Math.max(c.x0,h.x0);const d=over>0?0:Math.min(Math.abs(c.x0-h.x0),Math.abs(mid(c)-mid(h)),Math.abs(c.x1-h.x1));if(d<bd){bd=d;best=h}}if(best&&best.k)row[best.k]=row[best.k]?row[best.k]+' '+clean(c.t):clean(c.t)}
  const rate=num(row.rate);if(!(rate>0))continue;
  if(row.route&&!row.from&&!row.to){const m=/^(?:ex\s+|from\s+)?(.{2,60}?)\s*(?:→|->|–|—|\s-\s|\s+to\s+)\s*(.{2,60})$/i.exec(row.route);if(m){row.from=m[1];row.to=m[2]}else row.to=row.route}
  if(!row.from&&!row.to&&!row.vehicle)continue;
  const from=clean(row.from)||last.from,to=clean(row.to)||last.to;last={from,to};
  const v=clean(row.vehicle);const per=PER.find(x=>new RegExp('^(per\\s+)?'+x+'s?$','i').test(clean(row.per)))||'Trip';
  if(/^(total|sub-?total|sst|tax)\b/i.test(v||to||from))continue;
  const nm=KEYV.test(v)?vehicleKey(v).name:'',ft=/(\d{2})\s*(?:ft|feet|')/i.exec(v);   // "20T 40ft" keeps its length
  out.push({...blankLine(),vehicle:nm&&!(ft&&!nm.includes(ft[1]))?nm:v.slice(0,60),from:from.slice(0,80),to:to.slice(0,80),rate:String(rate),per,note:clean(row.note).slice(0,160)})}
 return out}
/** what a haulier's file gives: who quotes, the dates, the lorries and their rates (nothing is saved here) */
async function readLorryFile(file,say){const buf=await file.arrayBuffer();
  const r=await fetch('/api/quotation-board/supplier-quote/extract',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:buf});
  let d={};try{d=await r.json()}catch(_){}if(!r.ok)throw new Error(d.error||'This file could not be read');
  const out=[String(d.body||'')];const add=pages=>{for(const p of pages||[])for(const l of p.lines||[])out.push((l.cells||[]).map(c=>c.t).join(' '))};add(d.pages);for(const x of d.sources||[])add(x.pages);
  const text=out.filter(Boolean).join('\n');
  let meta={};try{if(window.BMQuoteDoc)meta={...((window.BMQuoteDoc.parse(text,{senderCompany:d.senderCompany,subject:d.subject})||{}).meta||{})}}catch(_){}
  if(!meta.supplier&&d.senderCompany)meta.supplier=d.senderCompany;if(!meta.ref&&d.quoteRef)meta.ref=d.quoteRef;
  let got=readQuotation(text,meta);let ai=false;
  {const t=tableRates(d.pages);if(t.length&&t.length*2>=got.lines.length)got.lines=t}
  // 1D07: a table with a column for each lorry ("From | To | 3 ton | 10 ton"): the server gives every price its trip and its lorry
  if(!(d.pages||[]).some(p=>p.ocr))try{const t=await fetch('/api/quotation-board/supplier-quote/text-read',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name),'X-Without-AI':'1'},body:buf});
   const g=t.ok?await t.json():null,rows=((g&&g.record&&g.record.lines)||[]).map(l=>{const m=/^(.{2,60}?) → (.{2,60}?) — (.{2,60})$/.exec(String(l.type||''));return m&&KEYV.test(m[3])&&Number(l.rate)>0?{...blankLine(),from:m[1],to:m[2],vehicle:vehicleKey(m[3]).name||m[3],rate:String(l.rate),per:PER_OF[l.uom]||'Trip'}:null}).filter(Boolean);
   if(rows.length>=2)got.lines=rows}catch(_){}
  if(!got.lines.length){if(say)say('Not clear in the text — AI is reading it…');
   try{const a=await fetch('/api/quotation-board/supplier-quote/ai-read',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:buf});
    const ad=await a.json().catch(()=>({}));
    if(a.ok&&ad.reading&&window.BMLorry){ai=true;const offers=window.BMLorry.fromAiLines(ad.reading.lines,text).filter(o=>!o.extra);
     got.lines=offers.map(o=>{const vk=vehicleKey(o.text||o.label);return {...blankLine(),vehicle:o.spec&&o.spec.known?vk.name:String(o.label||o.text||'').slice(0,60),rate:String(o.rate),per:PER_OF[String(o.uom||'').toUpperCase()]||'Trip'}});
     if(!got.supplier&&ad.reading.supplier)got.supplier=ad.reading.supplier;if(!got.ref&&ad.reading.quotationNo)got.ref=ad.reading.quotationNo}}catch(_){}}
  return {got,ai}}
const lineSig=l=>['vehicle','from','to','rate','per','units','availability','availNote','note'].map(k=>String(l[k]??'').trim()).join('|');
/** 1D19 · what was read goes into the form. A second file read into the same form first takes away what the first one gave
 *  and nobody changed (its lorries stayed beside the new ones, under the first haulier's name) */
function fillEd(E,name,r){const {got,ai}=r,D=E.d;
 if(E.read){for(const [k,x] of Object.entries(E.read.one))if(String(D[k]||'')===String(x.now||''))D[k]=x.was;for(const [k,x] of Object.entries(E.read.terms))if(String(D.terms[k]||'')===String(x.now||''))D.terms[k]=x.was;
  D.lines=D.lines.filter(l=>!E.read.lines.has(lineSig(l)))}
 const one={},terms={},put=(o,b,k,v)=>{o[k]={was:b[k],now:v};b[k]=v};
 if(got.quoteDate&&(!D.quoteDate||D.quoteDate===(S.today||new Date().toISOString().slice(0,10))&&!E.id))put(one,D,'quoteDate',got.quoteDate);   // today was only the default
 for(const k of ['supplier','ref','quoteDate','validUntil','contact','phone'])if(!String(D[k]||'').trim()&&got[k])put(one,D,k,String(got[k]).slice(0,k==='supplier'?80:60));
 if(D.terms.toll==='Not stated'&&got.terms.toll!=='Not stated')put(terms,D.terms,'toll',got.terms.toll);for(const k of ['waitFree','waitRate','payDays'])if(!D.terms[k]&&got.terms[k])put(terms,D.terms,k,got.terms[k]);
 const typed=D.lines.filter(l=>String(l.vehicle).trim()||String(l.rate).trim());const add=got.lines.slice(0,MAXL-typed.length);D.lines=typed.concat(add);D.lines.push(blankLine());
 D.source={name,ai};E.fromFile={name,n:got.lines.length,ai};E.read={one,terms,lines:new Set(add.map(lineSig))};E.dirty=true}
function focusEd(){if(!S.ed)return;const f=S.host.querySelector(!String(S.ed.d.supplier).trim()?'.lq-form [name=supplier]':!S.ed.d.validUntil?'.lq-form [name=validUntil]':'.lq-lrow[data-i] [data-f=rate]');f&&f.focus()}
async function importFile(file){if(!canEdit()||!file)return;
 if(file.size>25*1024*1024){toast(`${file.name} is over 25 MB`);return}
 if(!S.ed)openEditor(null);const E=S.ed;E.reading=`Reading ${file.name}…`;E.fromFile=null;S.edErr='';draw();
 try{const r=await readLorryFile(file,m=>{if(S.ed===E){E.reading=m;draw()}});if(S.ed!==E)return;readForm();fillEd(E,file.name,r)}
 catch(e){if(S.ed!==E)return;S.edErr=e.message}
 E.reading='';draw();focusEd()}
/* 1D19 · several quotations at once, as in Quote records: chosen together or dropped on the page, each one opens in the form
   to be checked and saved; the next one is read meanwhile */
const okF=f=>/\.(pdf|xlsx?|xlsm|csv|png|jpe?g|webp|tiff?)$/i.test(f.name||'')||/^image\/|^application\/pdf$/.test(f.type||'');
function importMany(files){if(!canEdit())return;const all=[...(files||[])],L=all.filter(f=>okF(f)&&f.size<=25*1024*1024).slice(0,30);
 if(!L.length){if(all.length)toast('That cannot be read here: an Excel file, a PDF or a photo under 25 MB can');return}
 if(all.length>L.length)toast(`${all.length-L.length} file${all.length-L.length===1?'':'s'} left out: only Excel, PDF or photos under 25 MB can be read`);
 const item=f=>({file:f,name:f.name,st:'wait'});
 if(S.ed){if(S.ed.reading){toast('Wait until the file is read');return}
  if(S.ed.id||S.ed.mode==='renew')return importFile(L[0]);
  if(S.ed.dirty){readForm();if(!S.fq)S.fq={i:0,items:[{name:(S.ed.fromFile||{}).name||'The one below',st:'on'}]};S.fq.items.push(...L.map(item));draw();fqAhead();toast(`${L.length} more after this one`);return}
  S.ed=null}
 S.fq={i:-1,items:L.map(item)};fqNext()}
function fqRead(it){if(!it.p){if(it.st!=='on')it.st='reading';it.p=readLorryFile(it.file,m=>{if(it.say)it.say(m)}).then(r=>{it.got=r},e=>{it.err=e.message||'it could not be read'}).then(()=>{if(it.st==='reading')it.st='ready';fqPaint()})}return it.p}
function fqAhead(){const Q=S.fq,nx=Q&&Q.items[Q.i+1];if(nx&&!nx.p){fqRead(nx);fqPaint()}}
function fqPaint(){const b=S.host&&S.host.querySelector('.lq-fqbox');if(b)b.innerHTML=fqHtml()}
function fqHtml(){const Q=S.fq;if(!Q||Q.items.length<2)return '';
 const word=it=>({saved:'saved',skipped:'skipped',on:'this one',reading:'reading…',ready:it.err?'could not be read':'read',wait:'waiting'})[it.st];
 return `<section class="lq-fq" aria-label="The files chosen"><div><b>Quotation ${Math.max(0,Q.i)+1} of ${Q.items.length}</b><button type="button" class="lq-btn lq-sm" data-lq-fskip>Skip this one</button></div><ol>${Q.items.map(it=>`<li class="q-${it.st}${it.err&&it.st==='ready'?' q-err':''}"><span>${esc(it.name)}</span><small>${word(it)}</small></li>`).join('')}</ol></section>`}
async function fqNext(){const Q=S.fq;if(!Q)return;Q.i++;const it=Q.items[Q.i];if(!it){const n=Q.items.filter(x=>x.st==='saved').length;S.fq=null;S.ed=null;draw();toast(n?`${n} quotation${n===1?'':'s'} saved${n<Q.items.length?`, ${Q.items.length-n} not saved`:''}`:'No quotation was saved');return}
 it.st='on';openEditor(null);const E=S.ed;if(!it.got&&!it.err){E.reading=`Reading ${it.name}…`;it.say=m=>{if(S.ed===E){E.reading=m;draw()}}}draw();
 await fqRead(it);it.say=null;if(S.ed!==E)return;readForm();E.reading='';if(it.got)fillEd(E,it.name,it.got);else S.edErr=`${it.name}: ${it.err}. Type it in, or skip it.`;
 if(Q.items.length===1)S.fq=null;draw();focusEd();fqAhead()}
function fqDone(st){const Q=S.fq;if(!Q)return;Q.items[Q.i].st=st;S.ed=null;S.edErr='';S.armClose=false;return fqNext()}
const MAXL=80;

/* ───────── the form ───────── */
const blankLine=()=>({id:'',vehicle:'',from:'',to:'',rate:'',per:'Trip',units:'',availability:'Available',availNote:'',note:''});
/** valid for n months from a date: the day before the same date n months later (14 Dec + 1 month → 13 Jan) */
function addMonths(iso,n){const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(iso||S.today||'');if(!m)return '';const y=+m[1],mo=+m[2]-1+n,d=+m[3];
 const last=new Date(Date.UTC(y,mo+1,0)).getUTCDate();const t=new Date(Date.UTC(y,mo,Math.min(d,last)));t.setUTCDate(t.getUTCDate()-1);return t.toISOString().slice(0,10)}
function openEditor(q,mode){if(!canEdit())return;
 const base=q?JSON.parse(JSON.stringify(q)):{supplier:'',ref:'',quoteDate:S.today,validFrom:'',validUntil:'',contact:'',phone:'',notes:'',lines:[]};
 if(mode==='renew'){base.id=null;base.stamp=null;base.quoteDate=S.today;base.validFrom=S.today;base.validUntil='';base.ref=''}
 else base.stamp=q?q.updatedAt:null;
 base.lines=(base.lines||[]).map(l=>({...blankLine(),...l,rate:l.rate==null?'':String(l.rate),units:l.units==null?'':String(l.units)}));
 const tm=base.terms||{};base.terms={toll:tm.toll||'Not stated',waitFree:tm.waitFree==null?'':String(tm.waitFree),waitRate:tm.waitRate==null?'':String(tm.waitRate),payDays:tm.payDays==null?'':String(tm.payDays)};
 const want=q?base.lines.length+1:3;while(base.lines.length<want)base.lines.push(blankLine());   // one empty line to type the next lorry
 S.ed={mode:mode||(q?'edit':'new'),renewOf:mode==='renew'&&q?q.id:null,id:mode==='renew'?null:(q?q.id:null),from:q?q.supplier:'',d:base,dirty:false};S.edErr='';S.armClose=false;draw();
 requestAnimationFrame(()=>{const f=S.host.querySelector(mode==='renew'?'.lq-form [name=validUntil]':'.lq-form [name=supplier]');if(f){f.focus();if(f.select)f.select()}})}
function editorHtml(){const E=S.ed;if(!E)return '';const d=E.d;
 const vehicles=[...new Set([...(window.BMLorry?window.BMLorry.PRESETS.flatMap(g=>g.items):[]),...S.quotes.flatMap(q=>(q.lines||[]).map(l=>l.vehicle))])];
 const places=[...new Set(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[l.from,l.to])).filter(Boolean))].sort();
 const sups=[...new Set([...S.quotes.map(q=>q.supplier),...S.suppliers])].sort((a,b)=>a.localeCompare(b));
 const title=E.mode==='renew'?`Renew ${esc(E.from)}`:E.mode==='edit'?`Edit ${esc(E.from)}`:'New lorry quotation';
 return `<div class="lq-modal" role="dialog" aria-modal="true" aria-labelledby="lqEdT"><form class="lq-form" novalidate autocomplete="off">
  <header><div><span class="lq-eyebrow">${E.mode==='renew'?'The same rates, a new validity':'Lorry quote'}</span><h2 id="lqEdT">${title}</h2></div>
   <span class="lq-fhacts"><label class="lq-btn lq-sm" title="Read the supplier's quotation (Excel, PDF or a scan) into this form"><input type="file" class="lq-file" data-lq-import accept=".pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff">${ICON.up}<span>Read a file</span></label><button type="button" class="lq-ibtn" data-lq-close aria-label="Close">${ICON.x}</button></span></header>
  <div class="lq-fbody">
   <div class="lq-fqbox">${fqHtml()}</div>${E.reading?`<p class="lq-reading" role="status"><span class="lq-spin" aria-hidden="true"></span>${esc(E.reading)}</p>`:''}
   ${E.fromFile&&!E.reading?`<p class="lq-fromfile" role="status"><b>Read from ${esc(E.fromFile.name)}</b>${E.fromFile.n?` — ${E.fromFile.n} lorr${E.fromFile.n===1?'y':'ies'} found${E.fromFile.ai?' (read by AI)':''}. Check each line (the lorry, the rate, per what, how many lorries), then save.`:' — no lorry rate found in it. Type them in below.'}</p>`:''}
   ${S.edErr?`<p class="lq-err" role="alert">${esc(S.edErr)}</p>`:''}
   <div class="lq-fgrid">
    <label class="w2"><span class="lq-lab">Supplier <em>*</em></span><input name="supplier" value="${esc(d.supplier)}" maxlength="80" list="lqSups" required placeholder="e.g. Example Haulage Sdn Bhd"></label>
    <label><span class="lq-lab">Their reference</span><input name="ref" value="${esc(d.ref)}" maxlength="60" placeholder="Quotation no."></label>
    <label><span class="lq-lab">Quotation date</span><input name="quoteDate" type="date" value="${esc(d.quoteDate)}"></label>
    <label><span class="lq-lab">Valid from</span><input name="validFrom" type="date" value="${esc(d.validFrom)}"></label>
    <div class="lq-vu"><span class="lq-lab"><label for="lqVU">Valid until <em>*</em></label><span class="lq-quick" role="group" aria-label="Valid for">${[[1,'1M','1 month'],[3,'3M','3 months'],[6,'6M','6 months'],[12,'1Y','1 year']].map(([n,t,l])=>`<button type="button" data-lq-valid="${n}" aria-label="Valid for ${l}" title="${l}: valid until ${esc(dlabel(addMonths(d.validFrom||d.quoteDate||S.today,n)))}">${t}</button>`).join('')}</span></span>
     <input id="lqVU" name="validUntil" type="date" value="${esc(d.validUntil)}" required></div>
    <label><span class="lq-lab">Contact person</span><input name="contact" value="${esc(d.contact)}" maxlength="80"></label>
    <label><span class="lq-lab">Phone</span><input name="phone" value="${esc(d.phone)}" maxlength="40" inputmode="tel"></label>
   </div>
   <fieldset class="lq-terms"><legend>Terms — what the rate leaves out <small>they change the real cost</small></legend>
    <label><span class="lq-lab">Toll &amp; permits</span><select name="terms.toll">${TOLL.map(([k,t])=>`<option value="${k}"${k===d.terms.toll?' selected':''}>${t}</option>`).join('')}</select></label>
    <label><span class="lq-lab">Free waiting (hours)</span><input name="terms.waitFree" value="${esc(d.terms.waitFree)}" inputmode="decimal" placeholder="e.g. 2"></label>
    <label><span class="lq-lab">Waiting after that (RM / hour)</span><input name="terms.waitRate" value="${esc(d.terms.waitRate)}" inputmode="decimal" placeholder="e.g. 50"></label>
    <label><span class="lq-lab">Payment (days)</span><input name="terms.payDays" value="${esc(d.terms.payDays)}" inputmode="numeric" placeholder="e.g. 30"></label>
   </fieldset>
   <div class="lq-lhead"><h3>Lorries and rates</h3><small>Leave From / To empty when the rate is for any route · Enter in the last box adds a line</small></div>
   <div class="lq-lines" role="table" aria-label="Lorries and rates">
    <div class="lq-lrow lq-lth" role="row"><span role="columnheader">Lorry <em>*</em></span><span role="columnheader">From</span><span role="columnheader">To</span><span role="columnheader" class="r">Rate (RM)</span><span role="columnheader">Per</span><span role="columnheader" class="r" title="How many lorries of this kind the supplier can give">Lorries</span><span role="columnheader">Availability</span><span role="columnheader">Availability note</span><span role="columnheader">Note</span><span></span></div>
    ${d.lines.map((l,i)=>`<div class="lq-lrow" role="row" data-i="${i}">
     <input data-f="vehicle" value="${esc(l.vehicle)}" list="lqVeh" maxlength="60" placeholder="e.g. 10T lorry" aria-label="Lorry, line ${i+1}">
     <input data-f="from" value="${esc(l.from)}" list="lqPlaces" maxlength="80" placeholder="From · any" aria-label="From, line ${i+1}">
     <input data-f="to" value="${esc(l.to)}" list="lqPlaces" maxlength="80" placeholder="To · any" aria-label="To, line ${i+1}">
     <input data-f="rate" value="${esc(l.rate)}" inputmode="decimal" class="r" placeholder="Rate (RM)" aria-label="Rate in RM, line ${i+1}">
     <select data-f="per" aria-label="Per, line ${i+1}">${PER.map(p=>`<option${p===l.per?' selected':''}>${p}</option>`).join('')}</select>
     <input data-f="units" value="${esc(l.units)}" inputmode="numeric" class="r" placeholder="Lorries" aria-label="How many lorries, line ${i+1}" title="How many lorries of this kind they can give">
     <select data-f="availability" class="av ${AV_CLS[l.availability]||'ok'}" aria-label="Availability, line ${i+1}">${AVAIL.map(([k,t,h])=>`<option value="${k}"${k===l.availability?' selected':''} title="${h}">${t}</option>`).join('')}</select>
     <input data-f="availNote" value="${esc(l.availNote)}" maxlength="80" placeholder="e.g. 2 a week, book 3 days ahead" aria-label="Availability note, line ${i+1}">
     <input data-f="note" value="${esc(l.note)}" maxlength="160" placeholder="e.g. toll not included" aria-label="Note, line ${i+1}">
     <button type="button" class="lq-ibtn sm" data-lq-rmline="${i}" title="Remove this line" aria-label="Remove line ${i+1}">${ICON.x}</button></div>`).join('')}
   </div>
   <button type="button" class="lq-btn lq-addline" data-lq-addline>${ICON.plus}<span>Add a lorry</span></button>
   <label class="lq-notesf"><span class="lq-lab">Notes — terms, what is included</span><textarea name="notes" rows="3" maxlength="1000" placeholder="e.g. Rates include driver and diesel; tolls and permits charged at cost; waiting time RM 50 / hour after 2 hours">${esc(d.notes)}</textarea></label>
  </div>
  <footer><span class="lq-fhint">Ctrl + S saves · Esc closes</span>${S.armClose?`<span class="lq-warn">${S.fq&&S.fq.items.length>S.fq.i+1?`Not saved, and ${S.fq.items.length-S.fq.i-1} more waiting. Close anyway?`:'Unsaved changes. Close anyway?'}</span><button type="button" class="lq-btn lq-danger" data-lq-discard>Discard changes</button><button type="button" class="lq-btn" data-lq-keep>Keep editing</button>`:''}
   <button type="button" class="lq-btn" data-lq-close>Cancel</button><button type="submit" class="lq-btn lq-primary"${S.saving||E.reading?' disabled':''}>${S.saving?'Saving…':E.reading?'Reading the file…':E.mode==='edit'?'Save changes':S.fq&&S.fq.items[S.fq.i+1]?'Save and open the next':'Save quotation'}</button></footer>
  <datalist id="lqVeh">${vehicles.map(v=>`<option value="${esc(v)}"></option>`).join('')}</datalist>
  <datalist id="lqPlaces">${places.map(v=>`<option value="${esc(v)}"></option>`).join('')}</datalist>
  <datalist id="lqSups">${sups.map(v=>`<option value="${esc(v)}"></option>`).join('')}</datalist>
 </form></div>`}
/** every box writes into the form's record as it is typed in, so a redraw (a toast, a line added) never loses a word */
function keep(t){const E=S.ed;if(!E)return;if(t.name&&t.name.startsWith('terms.')){E.d.terms[t.name.slice(6)]=t.value;return}if(t.name&&t.name in E.d){E.d[t.name]=t.value;return}
 const r=t.closest('.lq-lrow[data-i]');if(r&&t.dataset.f){const l=E.d.lines[+r.dataset.i];if(l)l[t.dataset.f]=t.value}}
function readForm(){const f=S.host.querySelector('.lq-form');const E=S.ed;if(!f||!E)return;
 for(const k of ['supplier','ref','quoteDate','validFrom','validUntil','contact','phone','notes']){const el=f.elements[k];if(el)E.d[k]=el.value}
 for(const k of ['toll','waitFree','waitRate','payDays']){const el=f.elements['terms.'+k];if(el)E.d.terms[k]=el.value}
 f.querySelectorAll('.lq-lrow[data-i]').forEach(r=>{const l=E.d.lines[+r.dataset.i];if(!l)return;r.querySelectorAll('[data-f]').forEach(x=>{l[x.dataset.f]=x.value})})}
async function save(){const E=S.ed;if(!E||S.saving||E.reading)return;readForm();
 const d=E.d;const local=!String(d.supplier).trim()?'Who quoted? Write the supplier':!d.validUntil?'Valid until is needed — when do these rates end?':!d.lines.some(l=>String(l.vehicle).trim()&&String(l.rate).trim())?'Add at least one lorry and its rate':'';
 if(local){S.edErr=local;draw();const k=!String(d.supplier).trim()?'supplier':!d.validUntil?'validUntil':'';const el=k?S.host.querySelector(`.lq-form [name=${k}]`):S.host.querySelector('.lq-lrow[data-i] [data-f=vehicle]');el&&el.focus();return}
 const body={...d,lines:d.lines.map(({id,vehicle,from,to,rate,per,units,availability,availNote,note})=>({id,vehicle,from,to,rate,per,units,availability,availNote,note}))};
 // 1C85: a new (or renewed) quotation of a haulier that already has one → replace it with a reason, or keep both
 if(!E.id&&!S.keepBoth){const c=lqConflicts(d);const ro=E.renewOf&&S.quotes.find(x=>x.id===E.renewOf);if(ro&&!c.includes(ro))c.unshift(ro);if(c.length){const pre=E.mode==='renew'?c.find(x=>x.id===E.renewOf)||c[0]:c[0];S.rep={cands:c,x:pre,body,reason:'',busy:false};lqRepPaint();return}}
 S.keepBoth=false;
 S.saving=true;S.edErr='';draw();
 try{const r=E.id?await call('/'+E.id,{json:{quote:body}}):await call('',{json:{quote:body}});
  const q=r.quote;const i=S.quotes.findIndex(x=>x.id===q.id);if(i>=0)S.quotes[i]=q;else S.quotes.unshift(q);
  if(S.fq&&S.ed===E){S.saving=false;S.last=q.id;return fqDone('saved')}   // 1D19: the next file chosen
  S.ed=null;S.saving=false;S.flash=q.id;S.open.add(q.id);toast(E.mode==='edit'?`${q.supplier}: saved`:`${q.supplier}: quotation saved — valid until ${dlabel(q.validUntil)}`);draw();setTimeout(()=>{if(S.flash===q.id){S.flash='';S.host.querySelectorAll('.flash').forEach(x=>x.classList.remove('flash'))}},2600)}
 catch(e){S.saving=false;S.edErr=e.message;if(e.status===409){try{const fresh=(await call('/'+E.id)).quote;E.d.stamp=fresh.updatedAt}catch(_){}}draw();
  const m=/^Line (\d+)/.exec(e.message);const at=m?S.host.querySelector(`.lq-lrow[data-i="${+m[1]-1}"] [data-f=${/amount/.test(e.message)?'rate':'vehicle'}]`):null;
  (at||S.host.querySelector(/Valid/.test(e.message)?'.lq-form [name=validUntil]':/supplier/i.test(e.message)?'.lq-form [name=supplier]':'.lq-form button[type=submit]'))?.focus()}}
/* ───────── 1C85 · the same haulier already has a quotation: replace it (rate by rate what went up or down, a reason, the
   managers and the COO are e-mailed) or keep both ───────── */
const supK=v=>String(v||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
function lqConflicts(d,exceptId){const k=supK(d.supplier);if(!k)return [];
 return S.quotes.filter(x=>x.id!==exceptId&&stateOf(x)!=='expired'&&(supK(x.supplier)===k||(k.length>3&&(supK(x.supplier).includes(k)||k.includes(supK(x.supplier))))))}
const lqRoute=l=>[l.from,l.to].filter(Boolean).join(' → ');
function lqRepHtml(){const R=S.rep,x=R.x,D=window.BMQuoteDiff;
 const ch=D?D.diff(x.lines,(R.body.lines||[]).filter(l=>String(l.vehicle||'').trim()),{type:'vehicle',rate:'rate',unit:'per',route:lqRoute}):[];const sum=D?D.summary(ch):null;
 const ok=String(R.reason||'').trim().length>=3;
 return `<div class="lq-rbox" role="document"><h2 id="lqRepT">Replace ${esc(x.supplier)}'s quotation${x.ref?' '+esc(x.ref):''}?</h2>
  <p class="lq-muted">${esc(x.supplier)} already has ${R.cands.length>1?R.cands.length+' quotations':'a quotation'} (valid until ${esc(dlabel(x.validUntil))}). Replace it — the old rates stay in its history — or keep both.</p>
  ${R.cands.length>1?`<div class="lq-rpick">${R.cands.map(c=>`<button type="button" class="lq-btn${c.id===x.id?' lq-primary':''}" data-lq-rpick="${esc(c.id)}">${esc(c.ref||'No ref')} · until ${esc(dlabel(c.validUntil))}</button>`).join('')}</div>`:''}
  <dl class="lq-rwas"><div><dt>Ref</dt><dd>${esc(x.ref||'—')} → <b>${esc(R.body.ref||'—')}</b></dd></div><div><dt>Valid until</dt><dd>${esc(dlabel(x.validUntil)||'—')} → <b>${esc(dlabel(R.body.validUntil)||'—')}</b></dd></div></dl>
  ${sum&&D?D.chips(sum):''}
  <div class="lq-tablewrap"><table class="lq-table"><thead><tr><th>Lorry</th><th>Route</th><th class="r">Now</th><th class="r">New</th><th class="r">Change</th></tr></thead><tbody>
   ${ch.map(c=>`<tr><td><b>${esc(c.type)}</b><small> / ${esc(String(c.unit||'').toLowerCase())}</small></td><td>${esc(c.route||'any route')}</td><td class="r num">${c.old!=null?money(c.old):'—'}</td><td class="r num">${c.new!=null?money(c.new):'—'}</td><td class="r">${D.cell(c,'MYR')}</td></tr>`).join('')}</tbody></table></div>
  <label class="lq-rwhy"><span>Why is it replaced? <em>*</em></span><textarea data-lq-rwhy rows="2" maxlength="300" placeholder="e.g. New rates from 1 Jan — diesel price up">${esc(R.reason)}</textarea></label>
  <p class="lq-muted">The managers and the COO get an e-mail: which quotation, which haulier, each rate that changed, and why.</p>
  <div class="lq-racts"><button type="button" class="lq-btn" data-lq-rep="cancel">Back to the form</button><button type="button" class="lq-btn" data-lq-rep="keep" ${R.busy?'disabled':''}>Keep both — save as a new quotation</button><button type="button" class="lq-btn lq-primary" data-lq-rep="go" ${ok&&!R.busy?'':'disabled'}>${R.busy?'Replacing…':'Replace it'}</button></div></div>`}
function lqRepPaint(){let m=document.getElementById('lqRep');
 if(!S.rep){if(m)m.remove();return}
 if(!m){m=document.createElement('div');m.id='lqRep';m.className='lq-app lq-rmodal';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-labelledby','lqRepT');document.body.appendChild(m);
  m.addEventListener('click',async e=>{if(e.target===m){S.rep=null;lqRepPaint();return}
   const p=e.target.closest('[data-lq-rpick]');if(p){S.rep.x=S.rep.cands.find(c=>c.id===p.dataset.lqRpick)||S.rep.x;lqRepPaint();return}
   const b=e.target.closest('[data-lq-rep]');if(!b||b.disabled)return;const R=S.rep;const a=b.dataset.lqRep;
   if(a==='cancel'){S.rep=null;lqRepPaint();return}
   if(a==='keep'){S.rep=null;lqRepPaint();S.keepBoth=true;save();return}
   if(a==='go'){R.busy=true;lqRepPaint();
    try{const r=await call('/'+R.x.id+'/replace',{json:{quote:R.body,reason:String(R.reason).trim()}});const q=r.quote;const i=S.quotes.findIndex(x=>x.id===q.id);if(i>=0)S.quotes[i]=q;else S.quotes.unshift(q);
     S.rep=null;lqRepPaint();if(S.fq){S.last=q.id;fqDone('saved');return}S.ed=null;S.flash=q.id;S.open.add(q.id);
     const told=(r.told||[]).map(t=>{const ro=String(t.role||'').toLowerCase();return t.name+(ro?' ('+(ro==='coo'?'COO':ro.charAt(0).toUpperCase()+ro.slice(1))+')':'')});
     toast(`${q.supplier}: quotation replaced — the old rates are kept in its history${told.length?' · e-mailed '+told.join(', '):''}`);draw()}
    catch(err){R.busy=false;lqRepPaint();toast(err.message)}}});
  m.addEventListener('input',e=>{if(!S.rep||!e.target.matches('[data-lq-rwhy]'))return;S.rep.reason=e.target.value;const g=m.querySelector('[data-lq-rep=go]');if(g)g.disabled=String(S.rep.reason).trim().length<3});
  m.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();S.rep=null;lqRepPaint()}})}
 m.innerHTML=lqRepHtml();setTimeout(()=>{const t=m.querySelector('[data-lq-rwhy]');if(t&&document.activeElement!==t&&!m.contains(document.activeElement))t.focus()},20)}
/** what the quotation had before each replacement — newest first */
function lqHistHtml(q){const H=(q.history||[]).filter(h=>h&&typeof h==='object');if(!H.length)return '';const D=window.BMQuoteDiff;
 return `<details class="lq-hist"><summary>Replaced ${H.length} time${H.length===1?'':'s'} — earlier quotations</summary><ol>${H.map(h=>{const ch=(h.changes||[]).filter(c=>c.dir!=='same');
  return `<li><b>${esc(dlabel(String(h.replacedAt||'').slice(0,10)))}</b> · ${esc(h.replacedBy||'')} — “${esc(h.reason||'')}”<div class="lq-muted">Was: ${esc(h.ref||'no ref')}${h.validUntil?' · valid until '+esc(dlabel(h.validUntil)):''}${h.changeSummary?' · '+esc(h.changeSummary):''}</div>
   ${ch.length&&D?`<div class="lq-hch">${ch.slice(0,10).map(c=>`<span><b>${esc(c.type)}</b>${c.route?' <small>'+esc(c.route)+'</small>':''} ${D.cell(c,'MYR')}</span>`).join('')}</div>`:''}</li>`}).join('')}</ol></details>`}
function closeEditor(force){if(!S.ed)return;readForm();if((S.ed.dirty||S.fq)&&!force){S.armClose=true;draw();S.host.querySelector('[data-lq-keep]')?.focus();return}
 const id=S.ed.id;S.fq=null;S.ed=null;S.armClose=false;S.edErr='';draw();if(id){const b=S.host.querySelector(`[data-lq-edit="${CSS.escape(id)}"]`);b&&b.focus()}}

/* ───────── drawing and events ───────── */
let toastT=0;
function toast(msg){const t=S.host&&S.host.querySelector(':scope > .lq-app > .lq-toast');if(!t)return;t.textContent=msg;t.hidden=false;clearTimeout(toastT);toastT=setTimeout(()=>{t.hidden=true},3200)}
function shell(){if(S.host.querySelector(':scope > .lq-app > .lq-view'))return;S.host.innerHTML='<div class="lq-app"><div class="lq-view"></div><div class="lq-toast" role="status" aria-live="polite" hidden></div></div>'}
function draw(){if(!S.host)return;shell();const a=document.activeElement;
 const keep=a&&S.host.contains(a)?(a.matches('[data-lq-q]')?{sel:'[data-lq-q]',p:a.selectionStart}:a.dataset&&a.dataset.lqPlan?{sel:`[data-lq-plan="${a.dataset.lqPlan}"]`,p:a.type==='date'?null:a.selectionStart}:a.closest('.lq-form')?{form:true,name:a.name,f:a.dataset.f,i:a.closest('[data-i]')?.dataset.i,p:a.selectionStart}:null):null;
 const fb=S.host.querySelector('.lq-fbody');const fscroll=fb?fb.scrollTop:0;
 S.host.querySelector('.lq-view').innerHTML=`
  <header class="lq-top"><div class="lq-top-title"><h1>Lorry Quotes</h1><p>The hauliers' rates, lorry by lorry: the lowest you can use, how long each one is valid, and whether the lorry can be had.</p></div>
   ${S.loaded&&!S.err?`<div class="lq-top-act">${S.quotes.length?`<button type="button" class="lq-btn" data-lq-csv title="Every rate, and the rates compared lorry by lorry, as an Excel file">${ICON.down}<span>Export to Excel</span></button>`:''}${canEdit()?`<label class="lq-btn" title="The hauliers' own quotations: Excel, PDF or a photo. Choose one or several: they open one after another to be checked."><input type="file" class="lq-file" data-lq-import multiple accept=".pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff">${ICON.up}<span>Import quotations</span></label><button type="button" class="lq-btn lq-primary" data-lq-new>${ICON.plus}<span>New quote</span></button>`:''}</div>`:''}</header>
  ${!S.loaded?'<section class="lq-card"><p class="lq-muted">Loading the lorry quotes…</p></section>':S.err?`<section class="lq-card"><p class="lq-bad">${esc(S.err)}</p><button type="button" class="lq-btn" data-lq-reload>Try again</button></section>`
   :S.page&&S.quotes.length?`${pageBar()}<div class="lq-main">${S.page==='quote'?(S.quotes.find(x=>x.id===S.cur)?quotePage(S.quotes.find(x=>x.id===S.cur)):'<section class="lq-card lq-none"><p>That quotation is not there any more.</p></section>'):S.page==='compare'?`${toolbar2()}${compareHtml()}`:S.page==='plan'?planHtml():insightsHtml()}</div>`
   :`<div class="lq-main">${listPage()}</div>`}
  ${editorHtml()}`;
 S.host.querySelector('.lq-view').classList.toggle('onpage',!!(S.page&&S.quotes.length));   // 1C85 (5): a page of its own shows the way back, not the heading
 const nb=S.host.querySelector('.lq-fbody');if(nb)nb.scrollTop=fscroll;
 if(S.tab==='insights'&&S.loaded&&!S.err)drawTrend();
 if(keep){let n=null;if(keep.sel)n=S.host.querySelector(keep.sel);else if(keep.form)n=keep.name?S.host.querySelector(`.lq-form [name="${keep.name}"]`):S.host.querySelector(`.lq-lrow[data-i="${keep.i}"] [data-f="${keep.f}"]`);
  if(n){n.focus({preventScroll:true});try{if(keep.p!=null)n.setSelectionRange(keep.p,keep.p)}catch(_){}}}
 document.documentElement.classList.toggle('lq-modal-open',!!S.ed)}
/** 1D19 · Export to Excel: each lorry on each route with every haulier's rate valid today side by side, then every rate */
async function csv(){const T=window.BMQuoteData;if(!T||S.exporting)return;
 const was=S.show,q0=S.q;S.show='valid';S.q='';const G=groups(offers());S.show=was;S.q=q0;
 const per=new Map();for(const g of G)per.set(g.rk,(per.get(g.rk)||0)+1);const any=g=>g.rk.startsWith('* → *')?1:0;   // route by route, as on the page
 G.sort((a,b)=>any(a)-any(b)||per.get(b.rk)-per.get(a.rk)||a.rlabel.localeCompare(b.rlabel));
 const sups=[...new Set(G.flatMap(g=>g.items.map(o=>o.q.supplier)))].sort((a,b)=>a.localeCompare(b));
 const word={valid:'Valid',soon:'Ends soon',future:'Not valid yet',expired:'Expired'};
 const sheets=[...(G.length?[{name:'Compare',title:'Lorry rates, haulier by haulier',sub:'The rates valid today, in RM',wide:sups.length>3,columns:[{t:'Route',w:34},{t:'Lorry',w:22},{t:'Per',w:9},...sups.map(n=>({t:n,w:18,k:'money'}))],
   rows:G.map(g=>[g.rlabel,g.label,String(g.per).toLowerCase(),...sups.map(n=>{const o=g.items.filter(x=>x.q.supplier===n&&x.use).sort((a,b)=>a.rate-b.rate)[0];return o?{v:o.rate,low:g.low===o&&new Set(g.items.filter(x=>x.use).map(x=>x.q.supplier.toUpperCase())).size>1}:''})]),note:'In green: the lowest rate of the row. A lorry that is not available now is left out.'}]:[]),
  {name:'Rates',title:'Lorry quotes',sub:`${S.quotes.length} quotation${S.quotes.length===1?'':'s'}, every rate`,wide:true,filter:true,columns:[['Supplier',28],['Lorry',22],['From',22],['To',22],['Rate (RM)',13,'money'],['Per',9],['Valid from',13,'date'],['Valid until',13,'date'],['State',13],['Reference',18],['Lorries',9,'num'],['Availability',16],['Availability note',24],['Note',26],['Contact',18],['Phone',16]].map(([t,w,k])=>({t,w,k})),
   rows:S.quotes.slice().sort((a,b)=>a.supplier.localeCompare(b.supplier)).flatMap(q=>(q.lines||[]).map(l=>[q.supplier,l.vehicle,l.from,l.to,l.rate==null?'':l.rate,String(l.per||'').toLowerCase(),q.validFrom,q.validUntil,word[stateOf(q)],q.ref,l.units==null?'':l.units,l.availability,l.availNote,l.note,q.contact,q.phone]))}];
 S.exporting=true;try{await T.excel('Lorry quotes '+(S.today||''),sheets);toast('The Excel file is in your downloads')}catch(e){toast(e.message)}S.exporting=false}
function openQuote(id,line){const q=S.quotes.find(x=>x.id===id);if(!q)return;S.page='quote';S.cur=id;S.last=id;S.flash=line?id+':'+line:id;draw();
 try{S.host.scrollIntoView({block:'start'})}catch(_){}
 setTimeout(()=>{S.flash='';const f=S.host.querySelectorAll('.flash');f.forEach(x=>x.classList.remove('flash'))},2600)}
let qT=0;
function wire(host){if(host._lq)return;host._lq=true;
 host.addEventListener('click',e=>{const t=e.target.closest('button,[data-lq-open]');if(!t||!host.contains(t)||t.disabled)return;
  if(t.dataset.lqTab){S.tab=t.dataset.lqTab;return draw()}
  if(t.dataset.lqPage){S.page=t.dataset.lqPage;S.tab=S.page;draw();try{S.host.scrollIntoView({block:'start'})}catch(_){}return}
  if(t.hasAttribute('data-lq-tolist')){S.page='';S.ask='';draw();const r=S.last&&S.host.querySelector(`tr[data-lq-open="${CSS.escape(S.last)}"]`);if(r){r.scrollIntoView({block:'center'});r.classList.add('was')}else try{S.host.scrollIntoView({block:'start'})}catch(_){}return}
  if(t.hasAttribute('data-lq-tl')){S.tlHide=!S.tlHide;try{localStorage.setItem('bm_lq_tl',S.tlHide?'off':'on')}catch(_){}return draw()}
  if(t.hasAttribute('data-lq-tlall')){S.tlAll=!S.tlAll;return draw()}   // 1D19
  if(t.dataset.lqMore!=null){const k=t.dataset.lqMore;S.moreR.has(k)?S.moreR.delete(k):S.moreR.add(k);return draw()}
  if(t.dataset.lqCols){S.colAt=Math.max(0,(S.colAt||0)+ +t.dataset.lqCols);return draw()}
  if(t.dataset.lqFold!=null){const k=t.dataset.lqFold,set=S._auto?S.foldR:S.openR;set.has(k)?set.delete(k):set.add(k);return draw()}
  if(t.hasAttribute('data-lq-openall')){const keys=routeGroups().map(g=>g.rk);const set=S._auto?S.foldR:S.openR;const allOpen=S._auto?keys.every(k=>!set.has(k)):keys.every(k=>set.has(k));keys.forEach(k=>(S._auto?!allOpen:allOpen)?set.delete(k):set.add(k));return draw()}
  if(t.dataset.lqShow){S.show=t.dataset.lqShow;S.route='';try{localStorage.setItem('bm_lq_show',S.show==='all'?'all':'valid')}catch(_){}return draw()}
  if(t.hasAttribute('data-lq-new'))return openEditor(null);
  if(t.dataset.lqOpen)return openQuote(t.dataset.lqOpen,t.dataset.line);
  if(t.dataset.lqToggle){const id=t.dataset.lqToggle;S.open.has(id)?S.open.delete(id):S.open.add(id);draw();host.querySelector(`[data-lq-toggle="${CSS.escape(id)}"]`)?.focus({preventScroll:true});return}
  if(t.dataset.lqEdit)return openEditor(S.quotes.find(x=>x.id===t.dataset.lqEdit),'edit');
  if(t.dataset.lqRenew)return openEditor(S.quotes.find(x=>x.id===t.dataset.lqRenew),'renew');
  if(t.dataset.lqChart){try{localStorage.setItem(CHART_KEY,t.dataset.lqChart)}catch(_){}return draw()}
  if(t.dataset.lqCview){try{localStorage.setItem(CVIEW_KEY,t.dataset.lqCview)}catch(_){}return draw()}
  if(t.dataset.lqKgo){S.tab='quotes';S.page='';S.q='';if(t.dataset.lqKgo==='expired')S.show='all';const f=S.quotes.find(q=>stateOf(q)===t.dataset.lqKgo&&askable(q));S.ask=f?f.id:'';draw();
   const c=f&&S.host.querySelector(`.lq-quote[data-q="${CSS.escape(f.id)}"]`);if(c)try{c.scrollIntoView({block:'center',behavior:'smooth'})}catch(_){}return}
  if(t.dataset.lqAskopen){S.ask=t.dataset.lqAskopen;return openQuote(t.dataset.lqAskopen)}
  if(t.dataset.lqAsk){S.ask=S.ask===t.dataset.lqAsk?'':t.dataset.lqAsk;return draw()}
  if(t.dataset.lqCopy){const ta=S.host&&S.host.querySelector(`[data-lq-asktx="${CSS.escape(t.dataset.lqCopy)}"]`);const v=ta?ta.value:'';
   (navigator.clipboard&&navigator.clipboard.writeText?navigator.clipboard.writeText(v):Promise.reject()).then(()=>toast('Message copied — paste it in WhatsApp or an e-mail')).catch(()=>{if(ta){ta.select();try{document.execCommand('copy');toast('Message copied')}catch(e){toast('Select the text and copy it')}}});return}
  if(t.dataset.lqDel){const id=t.dataset.lqDel;if(t.dataset.arm!=='1'){t.dataset.arm='1';t.classList.add('armed');t.innerHTML='Delete — sure?';setTimeout(()=>{if(t.isConnected&&t.dataset.arm==='1')draw()},3500);return}
   call('/'+id+'/delete',{json:{}}).then(()=>{const q=S.quotes.find(x=>x.id===id);S.quotes=S.quotes.filter(x=>x.id!==id);S.open.delete(id);if(S.cur===id){S.page='';S.cur=''}draw();toast(`${q?q.supplier:'The quotation'}: deleted`)}).catch(err=>{toast(err.message);draw()});return}
  if(t.hasAttribute('data-lq-csv'))return csv();
  if(t.hasAttribute('data-lq-reload')){S.loaded=false;draw();return load()}
  // the form
  if(t.hasAttribute('data-lq-close'))return closeEditor(false);
  if(t.hasAttribute('data-lq-fskip'))return fqDone('skipped');
  if(t.hasAttribute('data-lq-discard'))return closeEditor(true);
  if(t.hasAttribute('data-lq-keep')){S.armClose=false;draw();host.querySelector('.lq-form [name=supplier]')?.focus();return}
  if(t.hasAttribute('data-lq-addline')){readForm();S.ed.d.lines.push(blankLine());S.ed.dirty=true;draw();const rs=host.querySelectorAll('.lq-lrow[data-i] [data-f=vehicle]');rs[rs.length-1]?.focus();return}
  if(t.dataset.lqRmline!=null){readForm();const i=+t.dataset.lqRmline;S.ed.d.lines.splice(i,1);if(!S.ed.d.lines.length)S.ed.d.lines.push(blankLine());S.ed.dirty=true;draw();
   const rs=host.querySelectorAll('.lq-lrow[data-i] [data-f=vehicle]');(rs[Math.min(i,rs.length-1)])?.focus();return}
  if(t.dataset.lqValid){readForm();const d=S.ed.d;d.validUntil=addMonths(d.validFrom||d.quoteDate||S.today,+t.dataset.lqValid);S.ed.dirty=true;draw();host.querySelector('.lq-form [name=validUntil]')?.focus();return}});
 host.addEventListener('keydown',e=>{const r=e.target.closest&&e.target.closest('tr[data-lq-open]');if(r&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openQuote(r.dataset.lqOpen)}});
 host.addEventListener('submit',e=>{if(!e.target.closest('.lq-form'))return;e.preventDefault();save()});
 host.addEventListener('input',e=>{const t=e.target;
  if(t.matches('[data-lq-q]')){S.q=t.value;S.foldR.clear();clearTimeout(qT);qT=setTimeout(draw,160);return}
  if(t.dataset&&t.dataset.lqPlan&&t.tagName==='INPUT'&&t.type!=='date'){S.plan[t.dataset.lqPlan]=t.value;clearTimeout(qT);qT=setTimeout(draw,200);return}
  if(t.closest('.lq-form')){if(S.ed){S.ed.dirty=true;keep(t)}if(t.dataset.f==='rate'){const ok=!t.value.trim()||/^(RM|MYR)?\s*[\d,]*\.?\d*$/i.test(t.value.trim());t.classList.toggle('bad',!ok)}}});
 host.addEventListener('change',e=>{const t=e.target;
  if(t.matches('[data-lq-import]')){const f=[...(t.files||[])];t.value='';if(!f.length)return;if(t.multiple)importMany(f);else importFile(f[0]);return}
  if(t.matches('[data-lq-route]')){S.route=t.value;return draw()}
  if(t.matches('[data-lq-trend]')){S.trend=t.value;return drawTrend()}
  if(t.dataset&&t.dataset.lqPlan&&(t.tagName==='SELECT'||t.type==='date')){S.plan[t.dataset.lqPlan]=t.value;return draw()}
  if(t.closest('.lq-form')&&S.ed){keep(t);S.ed.dirty=true}
  if(t.matches('select[data-f=availability]')){t.className='av '+(AV_CLS[t.value]||'ok')}});
 document.addEventListener('keydown',e=>{if(!S.ed||!host.isConnected||host.closest('.hide'))return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save();return}
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(S.armClose){S.armClose=false;draw();return}closeEditor(false);return}
  const t=e.target;if(e.key==='Enter'&&t.matches('.lq-lrow [data-f]')&&t.tagName!=='SELECT'){e.preventDefault();
   const row=t.closest('.lq-lrow');const fs=[...row.querySelectorAll('[data-f]')];const i=fs.indexOf(t);
   if(i<fs.length-1){fs[i+1].focus();fs[i+1].select&&fs[i+1].select();return}
   const rows=[...host.querySelectorAll('.lq-lrow[data-i]')];const ri=rows.indexOf(row);
   if(ri<rows.length-1){rows[ri+1].querySelector('[data-f=vehicle]').focus();return}
   readForm();S.ed.d.lines.push(blankLine());S.ed.dirty=true;draw();const rs=host.querySelectorAll('.lq-lrow[data-i] [data-f=vehicle]');rs[rs.length-1]?.focus();return}
  // Tab stays inside the form
  if(e.key==='Tab'){const f=host.querySelector('.lq-modal');if(!f)return;const all=[...f.querySelectorAll('input,select,textarea,button')].filter(x=>!x.disabled&&x.offsetParent);if(!all.length)return;
   if(e.shiftKey&&document.activeElement===all[0]){e.preventDefault();all[all.length-1].focus()}else if(!e.shiftKey&&document.activeElement===all[all.length-1]){e.preventDefault();all[0].focus()}}});
 host.addEventListener('mousedown',e=>{if(S.ed&&e.target.classList&&e.target.classList.contains('lq-modal'))closeEditor(false)});
 host.addEventListener('dragover',e=>{if(![...(e.dataTransfer?.types||[])].includes('Files'))return;e.preventDefault();if(canEdit())host.classList.add('lq-dropping')});
 host.addEventListener('dragleave',e=>{if(!host.contains(e.relatedTarget))host.classList.remove('lq-dropping')});
 host.addEventListener('drop',e=>{host.classList.remove('lq-dropping');if(![...(e.dataTransfer?.types||[])].includes('Files'))return;e.preventDefault();importMany(e.dataTransfer.files)})}

try{new MutationObserver(()=>{if(S.host&&S.host.isConnected&&S.tab==='insights'&&!S.ed)draw()}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}catch(_){}   // the colours of light / dark
let rzT=0,rzW=0;window.addEventListener('resize',()=>{clearTimeout(rzT);rzT=setTimeout(()=>{if(!S.host||!S.host.isConnected)return;if(S.tab==='insights')drawTrend();
 // 1C79: the Compare chart is drawn at its width — again when the width really changed, never while typing in a form
 const w=S.host.clientWidth;if(S.tab==='compare'&&!S.ed&&Math.abs(w-rzW)>30&&S.host.querySelector('.lq-chart')){rzW=w;draw()}else if(!rzW)rzW=w},150)});
function mount(el){S.host=el;wire(el);draw();load();return el}
function refresh(){if(S.host&&!S.ed)load()}
/** other pages: go({create:true}) · go({id}) · go({q:'20T'}) */
async function go(msg){if(!S.loaded)await load();msg=msg||{};
 if(msg.create)return openEditor(null);
 if(msg.import){openEditor(null);requestAnimationFrame(()=>S.host.querySelector('.lq-form [data-lq-import]')?.click());return}
 if(msg.id)return openQuote(msg.id);
 if(msg.plan){S.tab='plan';S.page='plan';S.plan.from=String(msg.plan.from||'').slice(0,80);S.plan.to=String(msg.plan.to||'').slice(0,80);if(msg.plan.t&&+msg.plan.t>0){S.plan.t=String(msg.plan.t).slice(0,8);S.plan.vk=''}   // the job's cargo weight: the cheapest lorries for it
 const pd=String(msg.plan.date||'').slice(0,10);if(pd&&pd>=(S.today||''))S.plan.date=pd;   // a job dated in the past: plan for today
 draw();S.host&&S.host.scrollIntoView&&S.host.scrollIntoView({block:'start'});return}
 if(msg.q!=null){S.q=String(msg.q);S.page='';S.tab='quotes';draw()}}
window.BMLorryQuotes={mount,refresh,go,_test:{S,listPage,compareHtml,insightsHtml,readQuotation,tableRates,vehicleKey,routeKey,groups:list=>groups(list),stateOf:(q,today)=>{const t=S.today;S.today=today;const r=stateOf(q);S.today=t;return r},addMonths}};
})();
