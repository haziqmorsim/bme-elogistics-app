/* BoilerMech 1C77 — Shipping › Lorry Quotes.
   The hauliers' rate cards in one place: a 10 ton lorry so much a trip, a 20 ton so much, a lorry crane so much a day —
   valid until when, and whether the lorry can be had.
     · Routes       1D20: a rate card — a row a route, the lorries side by side, in each the lowest rate that can be used
                    today (still valid, the lorry not "not available") and whose it is; a rate that has ended never counts.
                    Rates per trip are compared with rates per trip only.
     · Suppliers    how many routes and lorries each one quotes, how often it is the lowest, whom to ask for new rates.
     · All          quotation after quotation. A route, a supplier and a quotation open on a page of their own.
   A quotation is typed in a form (the boss's rule: type, Enter, next — no mouse needed): the supplier, their reference,
   valid until, then the lorries line by line. Saved on the server (backend/lorry_quotes.py); reading needs Quotation
   view, changing needs Quotation edit. */
(function(){'use strict';
const API='/api/quotation-lorry-quotes';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const localDay=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here — the kept time is UTC, so before 8 am it was yesterday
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

const kept=(k,d)=>{try{return localStorage.getItem(k)??d}catch(_){return d}},keepIt=(k,v)=>{try{localStorage.setItem(k,v)}catch(_){}};
const S={host:null,quotes:[],suppliers:[],places:{},today:'',loaded:false,err:'',
 // the page shown: '' the list, route (its key, the lorry on it), sup, quote, plan, insights
 page:'',rk:'',vkOn:'',sk:'',cur:'',ended:false,sortV:'',at:0,colAt:0,tlAll:false,
 // the list: how it is looked at, what narrows it, the order of each way
 view:/^(suppliers|all)$/.test(kept('bm.lq.view',''))?kept('bm.lq.view',''):'routes',show:'valid',q:'',way:'',place:'',vk:'',per:'',sorts:(()=>{try{return JSON.parse(kept('bm.lq.orders','{}'))||{}}catch(_){return {}}})(),moreF:false,
 lastRk:'',lastSup:'',last:'',marks:new Set(),flash:'',ask:'',askSup:'',askTx:null,
 route:'',trend:'',plan:{from:'',to:'',date:'',vk:'',t:'',n:'1'},planAll:false,planOff:false,insAll:false,mxAt:0,
 ed:null,edErr:'',saving:false,armClose:false,leave:null,exporting:false};
const canEdit=()=>{const u=window.BM_CURRENT_USER;if(!u)return false;return u.role==='admin'||u.permissions?.quotedata==='edit'};

async function call(url,opt={}){const o={credentials:'same-origin',cache:'no-store',...opt};
 if(o.json!==undefined){o.method='POST';o.body=JSON.stringify(o.json);o.headers={'Content-Type':'application/json'};delete o.json}
 const r=await fetch(API+url,o);let d={};try{d=await r.json()}catch(_){}
 if(!r.ok){const e=new Error(d.error||(r.status===403?'Changing lorry quotes needs Quotation Edit access':'Request failed ('+r.status+')'));e.status=r.status;throw e}return d}
async function load(){try{const d=await call('');S.places=d.places||{};S.quotes=d.quotes||[];S.suppliers=d.suppliers||[];S.used=d.used||{};S.today=d.today||localDay(new Date().toISOString());S.err='';S.loaded=true;
  const w=S.want;S.want=null;if(w&&!S.page&&!S.ed)return showPage(w)}   // 1D20: the page open before F5
 catch(e){S.err=e.message;S.loaded=true}draw()}

/* ───────── what a quotation and a rate are ───────── */
function stateOf(q){const t=S.today;if(q.validUntil&&q.validUntil<t)return 'expired';if(q.validFrom&&q.validFrom>t)return 'future';
 const left=dayNo(q.validUntil)-dayNo(t);return left<=14?'soon':'valid'}
function validityPill(q){const st=stateOf(q),left=dayNo(q.validUntil)-dayNo(S.today),pill=(t,w,h)=>`<span class="ql-pill t-${t}"${h?` title="${esc(h)}"`:''}>${w}</span>`;
 if(st==='expired')return pill('end',`Expired ${esc(dlabel(q.validUntil))}`);
 if(st==='future')return pill('later',`From ${esc(dlabel(q.validFrom))}`,`Valid from ${dlabel(q.validFrom)} to ${dlabel(q.validUntil)}`);
 if(st==='soon')return pill('soon',left<=0?'Ends today':left===1?'Ends tomorrow':`Ends in ${left} days`,`Valid until ${dlabel(q.validUntil)}`);
 return pill('ok',`Valid until ${esc(dlabel(q.validUntil))}`)}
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
  MQ.q=S.q;MQ.n=S.quotes.length;let P=SS.parse(S.q,{status:false,own:'quote',places,today:S.today});
  if(P&&S.q.trim()&&SS.relax){const R=S.quotes.flatMap(q=>[lqRec(q,null),...(q.lines||[]).map(l=>lqRec(q,l))]),hit=P=>R.some(r=>SS.test(r,P,{ignoreStatus:true}));   // 1D29: a word typed wrong, or one no quotation has
   if(!hit(P)){const X=SS.relax(P,R);if(X&&hit(X))P=X}}
  MQ.P=P}
 return MQ.P}
function lqRec(q,l){const f=l?String(l.from||'').trim():'',t=l?String(l.to||'').trim():'';
 return {origin:f,destination:t,anyRoute:!!l&&!f&&!t,date:localDay(q.quoteDate||q.validFrom||q.createdAt),
  text:[q.supplier,q.ref,q.contact,l?l.vehicle:'',l?l.note:'',l?l.availNote:'',l?l.per:'',...(l?[]:(q.lines||[]).map(x=>x.vehicle))]}}
function matchQ(q,l){if(!S.q.trim())return true;const SS=window.BMSmartSearch,P=lqParsed();
 if(SS&&P){const ok=r=>SS.test(r,P,{ignoreStatus:true});if(l)return ok(lqRec(q,l));return (q.lines||[]).some(x=>ok(lqRec(q,x)))||(!P.route&&!(P.routes&&P.routes.length)&&ok(lqRec(q,null)))}
 const w=S.q.trim().toLowerCase().split(/[\s,\uff0c;\uff1b]+/).filter(Boolean);const h=l?hay(q,l):[hay(q),...(q.lines||[]).map(x=>hay(q,x))].join(' ');return w.every(x=>h.includes(x))}
/** what the search understood, under the search box ('' for plain words) */
function lqChips(){const SS=window.BMSmartSearch,P=S.q.trim()?lqParsed():null;return SS&&P&&SS.chips?SS.chips(P,0):''}

/* every rate as an offer, grouped route by route, then lorry by lorry (and per trip / per day apart) */
/** 1D19 · the states of the list, as in Quote records */
const passShow=(q,st,show)=>{const s=show||S.show;return s==='valid'?usableState(st):s==='ask'?askable(q):s==='all'?true:s===st};
/** the rates that can be used today (Insights, the Excel file): copies, so that what is worked out on them stays theirs */
const offers=()=>rates().filter(o=>usableState(o.st)).map(o=>({...o}));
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

/* ───────── 1D20 · many hauliers, many routes. One set of rates (the state, the words searched, the lorry, the country or
   state) is looked at in three ways: by route as a rate card (the lowest rate of today for each lorry), by supplier, or
   quotation after quotation. A route, a supplier and a quotation open on a page of their own. The parts both lists of
   Quote Data share are in quote_data_ui.js, their look in quote_data_ui.css. ───────── */
const UI=window.BMQuoteUI||{};
const PER_PAGE={get routes(){return hostW()<660?10:20},suppliers:25,all:40},SOON=14,ASK_BACK=90,PLACE0='?';
// worked out once for each list of quotations: a list that changes is a new list (putQuote), never the old one changed
const once=fn=>{const m=new WeakMap();return x=>{let r=m.get(x);if(r===undefined){r=fn(x);m.set(x,r)}return r}};
const hk=n=>supK(n)||upP(n);                                        // one supplier, however its name is written
const most=m=>[...m].sort((a,b)=>b[1]-a[1]||b[0].length-a[0].length)[0][0],tally=(m,k)=>m.set(k,(m.get(k)||0)+1);
const byRate=(a,b)=>a.rate-b.rate||String(a.q.supplier).localeCompare(b.q.supplier);
const m0=v=>v%1?money(v):Number(v).toLocaleString('en-MY');         // in a rate card: 3,050 (and 3,050.50 when there are cents)
const dshort=s=>{const d=dlabel(s);return d&&d.slice(-4)===String(S.today||'').slice(0,4)?d.slice(0,-5):d};
const daysTo=q=>dayNo(q.validUntil)-dayNo(S.today),leftWords=n=>n<=0?'ends today':n===1?'1 day left':n+' days left';
/** every priced lorry of every quotation, once */
const everyRate=once(Q=>Q.flatMap(q=>{const st=stateOf(q);return (q.lines||[]).filter(l=>l.rate!=null).map(l=>{const v=vehicleKey(l.vehicle);
 return {q,l,st,rate:+l.rate,per:l.per||'Trip',vk:v.key,vlabel:v.name,written:v.label,rk:routeKey(l.from,l.to),rlabel:routeName(l.from,l.to),sk:hk(q.supplier),use:usableState(st)&&l.availability!=='Not available'}})}));
/** every lorry of every route (per trip, per day … apart) with all its rates, the lowest that can be used first */
const cells=once(Q=>new Map(groups(everyRate(Q)).map(g=>[g.k,g])));
const rates=()=>{cells(S.quotes);return everyRate(S.quotes)};
const ratesOf=once(Q=>{cells(Q);const m=new Map(Q.map(q=>[q,[]]));for(const o of everyRate(Q))m.get(o.q).push(o);return m});
const cellOf=o=>cells(S.quotes).get(o.rk+'#'+o.vk+'#'+o.per);
/** each supplier's lowest rate that can be used in it */
const bestOf=once(g=>{const m=new Map();for(const o of g.items)if(o.use&&!o.odd&&!m.has(o.sk))m.set(o.sk,o);return m});
/** where a rate stands among the suppliers of the same lorry on the same route (a second quotation of its own is not one of them) */
function standing(o){if(!o.use||o.odd)return null;const rest=[...bestOf(cellOf(o))].filter(([k])=>k!==o.sk).map(([,x])=>x.rate);
 return {of:rest.length+1,at:rest.filter(v=>v<o.rate-.005).length+1,min:rest.length?Math.min(...rest):null}}
/** every route: its name, which way it goes and what it is for, its quotations and their rates */
const routeMap=once(Q=>{cells(Q);const m=new Map();
 for(const q of Q)for(const l of (q.lines||[]).length?q.lines:[{}]){const k=routeKey(l.from,l.to),a=String(l.from||'').trim(),b=String(l.to||'').trim();
  if(!m.has(k)){const same=placeK(a)&&placeK(a)===placeK(b);m.set(k,{key:k,any:!a&&!b,origin:a?(same?a:nameOf(a)):'Anywhere',destination:b?(same?b:nameOf(b)):'Anywhere',ends:[],quotes:new Set(),rates:[]})}
  const r=m.get(k);r.quotes.add(q);r.ends.push([a,b])}
 for(const o of everyRate(Q))m.get(o.rk).rates.push(o);
 for(const r of m.values()){const W=r.any||!UI.where?[]:r.ends.map(([a,b])=>UI.where(a,b,S.places||{}));Object.assign(r,W.find(w=>w.place)||W.find(w=>w.way)||W[0]||{way:'',place:'',end:'d'});r.label=r.any?'Any route':`${r.origin} → ${r.destination}`}
 return m});
const routeOf=k=>routeMap(S.quotes).get(k)||null;
const farEnd=r=>r.any?'':r.end==='o'?r.origin:r.destination,bareEnd=r=>{const f=farEnd(r)||r.label,p=r.place?', '+r.place:'';return p&&f.endsWith(p)?f.slice(0,-p.length):f},byPlace=(a,b)=>a.any-b.any||farEnd(a).localeCompare(farEnd(b))||a.label.localeCompare(b.label);
/** every kind of lorry, the smallest first: by what it carries, then by its length, then the others by name */
const lorryMap=once(Q=>{const m=new Map();
 for(const o of everyRate(Q)){if(!m.has(o.vk)){const p=window.BMLorry?window.BMLorry.parse(o.l.vehicle):{};m.set(o.vk,{key:o.vk,t:p.tonnes??null,ft:p.feet??null,names:new Map(),n:0})}const v=m.get(o.vk);v.n++;tally(v.names,o.vlabel)}
 const big=v=>v.t!=null?0:v.ft!=null?1:2;for(const v of m.values())v.name=most(v.names);
 return new Map([...m].sort(([,a],[,b])=>big(a)-big(b)||(a.t??a.ft??0)-(b.t??b.ft??0)||a.name.localeCompare(b.name)))});
const lorryName=k=>(lorryMap(S.quotes).get(k)||{}).name||'Lorry';
/** every supplier: the name as most of its quotations write it, its quotations and its figures of today */
const supplierMap=once(Q=>{const m=new Map();for(const q of Q){const k=hk(q.supplier);if(!k)continue;if(!m.has(k))m.set(k,{key:k,names:new Map(),quotes:[]});const s=m.get(k);s.quotes.push(q);tally(s.names,q.supplier)}
 for(const s of m.values())s.name=most(s.names);return m});
const supplierFigures=once(s=>{const live=s.quotes.filter(q=>usableState(stateOf(q))),R=live.flatMap(q=>ratesOf(S.quotes).get(q)||[]).filter(o=>o.use),G=new Map(R.map(o=>[cellOf(o),o]));
 const many=[...G.keys()].filter(g=>bestOf(g).size>1),where=new Map();for(const o of R){const p=routeOf(o.rk).place;if(p)(where.get(p)||where.set(p,new Set()).get(p)).add(o.rk)}
 return {live,rates:R.length,routes:new Set(R.map(o=>o.rk)).size,lorries:new Set(R.map(o=>o.vk)).size,of:many.length,low:many.filter(g=>{const b=bestOf(g).get(s.key);return b&&g.low&&b.rate-g.low.rate<.005}).length,
  ends:live.slice().sort((a,b)=>a.validUntil.localeCompare(b.validUntil))[0]||null,ask:s.quotes.filter(askable),where:[...where].sort((a,b)=>b[1].size-a[1].size||a[0].localeCompare(b[0])).map(x=>x[0])}});

/** the quotations of a state that fit the search and the lorry, each with the rates that do */
function picked(show){const want=!!S.q.trim(),by=ratesOf(S.quotes),out=[];
 for(const q of S.quotes){if(!passShow(q,stateOf(q),show))continue;let R=by.get(q)||[];
  if(want){const hit=R.filter(o=>matchQ(q,o.l));if(!hit.length&&(R.length||!matchQ(q)))continue;R=hit}
  if(S.vk){R=R.filter(o=>o.vk===S.vk);if(!R.length)continue}
  out.push({q,rates:R})}
 return out}
/** … and of those the ones that go this way, to this country or state */
const goes=(o,way,place)=>{const r=routeOf(o.rk);return (!way||r.way===way)&&(!place||(r.place||PLACE0)===place)};
const narrow=(L,way,place)=>!way&&!place?L:L.map(p=>({q:p.q,rates:p.rates.filter(o=>goes(o,way,place))})).filter(p=>p.rates.length);
const nRoutes=L=>new Set(L.flatMap(p=>p.rates.map(o=>o.rk))).size,nSups=L=>new Set(L.map(p=>hk(p.q.supplier))).size;

/* ── the orders of each way of looking at the list ── */
const ORDERS={routes:[['place','Country and state'],['most','Most suppliers'],['ends','Ends first'],['az','Place, A to Z']],suppliers:[['most','Most routes'],['low','Lowest most often'],['ask','New rates needed'],['ends','Ends first'],['az','A to Z']],
 all:[['newest','Newest'],['ends','Ends first'],['sup','Supplier, A to Z']]};
const orderOf=v=>ORDERS[v].some(o=>o[0]===S.sorts[v])?S.sorts[v]:ORDERS[v][0][0];
const firstEnd=R=>R.reduce((m,o)=>o.use&&o.q.validUntil<m?o.q.validUntil:m,'9');
const supsOf=R=>new Set(R.filter(o=>o.use).map(o=>o.sk)).size;
function routeRows(R){const m=new Map();for(const o of R){if(!m.has(o.rk))m.set(o.rk,{r:routeOf(o.rk),rates:[]});m.get(o.rk).rates.push(o)}
 const W=UI.WAYS||[''],az=(a,b)=>byPlace(a.r,b.r);
 return [...m.values()].sort({place:(a,b)=>a.r.any-b.r.any||W.indexOf(a.r.way)-W.indexOf(b.r.way)||!a.r.place-!b.r.place||a.r.place.localeCompare(b.r.place)||az(a,b),most:(a,b)=>supsOf(b.rates)-supsOf(a.rates)||az(a,b),
  ends:(a,b)=>firstEnd(a.rates).localeCompare(firstEnd(b.rates))||az(a,b),az}[orderOf('routes')])}
function supplierRows(L){const all=supplierMap(S.quotes),f=supplierFigures,az=(a,b)=>a.name.localeCompare(b.name),end=s=>(f(s).ends||{}).validUntil||'9';
 return [...new Set(L.map(p=>all.get(hk(p.q.supplier))).filter(Boolean))].sort({most:(a,b)=>f(b).routes-f(a).routes||f(b).rates-f(a).rates||az(a,b),low:(a,b)=>f(b).low-f(a).low||az(a,b),ask:(a,b)=>f(b).ask.length-f(a).ask.length||az(a,b),ends:(a,b)=>end(a).localeCompare(end(b))||az(a,b),az}[orderOf('suppliers')])}
function quoteRows(L){const live=q=>({soon:0,valid:0,future:1,expired:2})[stateOf(q)],at=q=>String(q.quoteDate||q.validFrom||q.createdAt||''),az=(a,b)=>a.q.supplier.localeCompare(b.q.supplier);
 return L.slice().sort({newest:(a,b)=>String(b.q.createdAt||'').localeCompare(String(a.q.createdAt||''))||at(b.q).localeCompare(at(a.q)),ends:(a,b)=>live(a.q)-live(b.q)||(live(a.q)===2?b.q.validUntil.localeCompare(a.q.validUntil):a.q.validUntil.localeCompare(b.q.validUntil))||az(a,b),sup:(a,b)=>az(a,b)||b.q.validUntil.localeCompare(a.q.validUntil)}[orderOf('all')])}

/* ── a rate card: routes or suppliers going down, lorries side by side ── */
const GO='<svg class="ql-go" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>';
const hostW=()=>(S.host&&S.host.clientWidth)||1240,FIRST=()=>hostW()<1080?200:290;
/** as many lorries as can be read side by side, the others a page further: nothing is read sideways. On a phone they stand under each other */
function lorryCols(keys,first){const W=hostW(),fit=Math.max(2,Math.floor((W-first-20)/104)),last=Math.ceil(keys.length/fit)-1;if(W<660||last<1)return {keys,pager:''};
 const at=Math.min(last,Math.max(0,S.colAt||0)),from=Math.min(at*fit,keys.length-fit);S.colAt=at;
 return {keys:keys.slice(from,from+fit),pager:`<span class="ql-cols"><span>Lorries <b>${from+1} to ${from+fit}</b> of ${keys.length}</span><button type="button" class="ql-btn sm" data-lq-cols="-1"${at?'':' disabled'}>Previous</button><button type="button" class="ql-btn sm" data-lq-cols="1"${at<last?'':' disabled'}>Next</button></span>`}}
/** the rate that stands for several: the lowest that can be used, else one that starts later, else the last one there was */
function best1(L){const use=L.filter(o=>o.use&&!o.odd).sort(byRate)[0];if(use)return use;const later=L.filter(o=>o.st==='future').sort((a,b)=>a.q.validFrom.localeCompare(b.q.validFrom)||byRate(a,b))[0];
 return later||L.slice().sort((a,b)=>b.q.validUntil.localeCompare(a.q.validUntil)||byRate(a,b))[0]}
const avWord=o=>({'Limited':'limited','On request':'on request','Not available':'not available'})[o.l.availability]||'';
/** a rate in the card. who: the supplier's name under it; vs: how it stands against the others; go: what a click opens */
function rateCell(o,label,w){if(!o)return `<td class="none" data-l="${esc(label)}"><span aria-hidden="true">–</span></td>`;
 const s=standing(o),n=bestOf(cellOf(o)).size,low=s&&s.at===1&&s.of>1,more=s&&s.at>1&&s.min?Math.round((o.rate/s.min-1)*100):0,g=cellOf(o);
 const say=[w.who?esc(short(o.q.supplier)):'',w.vs&&low?'<span class="t-ok">lowest</span>':w.vs&&s&&s.at>1?`+${more||'<1'}%`:'',o.odd?'<span class="t-end" title="Far from the other rates for this lorry: a typing slip?">check</span>':'',
  o.st==='soon'?`<span class="t-soon">${leftWords(daysTo(o.q))}</span>`:o.st==='future'?`<span class="t-later">from ${dshort(o.q.validFrom)}</span>`:o.st==='expired'?`<span class="t-end">ended ${dshort(o.q.validUntil)}</span>`:'',avWord(o)&&`<span class="nb">${avWord(o)}</span>`].filter(Boolean).join(', ');
 const tip=`${o.q.supplier}, ${label}: RM ${money(o.rate)} per ${String(o.per).toLowerCase()}, ${o.st==='expired'?'ended':'until'} ${dlabel(o.q.validUntil)}${n>1?`. ${n} suppliers, RM ${m0(g.low.rate)} to RM ${m0(g.high.rate)}`:''}`;
 return `<td class="${w.vs&&low?'low':''}${o.use?'':' off'}" data-l="${esc(label)}"><button type="button" ${w.go(o)} title="${esc(tip)}"><b>${m0(o.rate)}</b>${say?`<small>${say}</small>`:''}</button></td>`}
const cardCols=(n,first)=>`<colgroup><col style="width:${Math.max(first,Math.round(hostW()-n*168))}px">${'<col>'.repeat(n)}</colgroup>`;
const unitName=p=>'per '+String(p).toLowerCase();
/** per trip | per day …: only the units there are, the most used first */
function units(R){const m=new Map();for(const o of R)(m.get(o.per)||m.set(o.per,new Set()).get(o.per)).add(o.rk);const L=[...m].sort((a,b)=>b[1].size-a[1].size||PER.indexOf(a[0])-PER.indexOf(b[0]));
 if(!m.has(S.per))S.per=L.length?L[0][0]:'Trip';return L.map(([p,k])=>[p,'Per '+p.toLowerCase(),k.size])}
const unitSeg=U=>U.length>1?UI.seg(U,S.per,'data-lq-per','Per trip, per day …'):'';

/* ── by route ── */
function routesHtml(L){const all=L.flatMap(p=>p.rates),U=units(all),R=all.filter(o=>o.per===S.per),rows0=routeRows(R),G=orderOf('routes')==='place'&&rows0.length>8?UI.sections(rows0,v=>v.r):null,rows=G?G.rows:rows0;
 const P=UI.pageOf(rows,S.at,PER_PAGE.routes);S.at=P.at;
 // a search or a state can leave suppliers out: then a rate says how it stands against all of them, and nothing is called "the lowest" that is not
 const narrowed=!!S.q.trim()||!/^(valid|all)$/.test(S.show),by1=new Map();if(narrowed)for(const o of R)if(o.use&&!o.odd){const g=cellOf(o);(by1.get(g)||by1.set(g,new Set()).get(g)).add(o.sk)}const part=narrowed&&!(by1.size&&[...by1].every(([g,x])=>x.size===bestOf(g).size));
 const keys=[...lorryMap(S.quotes).keys()].filter(k=>R.some(o=>o.vk===k)),one=keys.length===1&&!part,C=one?{keys:['0','1','2'],pager:''}:lorryCols(keys,FIRST());
 const wide=C.keys.length+1,name=(v,r)=>r.any?'Any route':UI.route(G?G.bare(v,r.origin):r.origin,G?G.bare(v,r.destination):r.destination,r.end);let last=null;
 return `<section class="ql-list" aria-label="The rates by route"><div class="ql-cap"><span>${one?`${esc(lorryName(keys[0]))}: the lowest rates today`:part?'The rates found, for each lorry one':'The lowest rate for each lorry today'}, in RM ${unitName(S.per)}</span>${one&&S.vk?'<button type="button" class="ql-link" data-lq-vk="">Every lorry</button>':''}${unitSeg(U)}${C.pager}</div>
  <table class="ql-card names" style="--n:${C.keys.length}">${cardCols(C.keys.length,FIRST())}<thead><tr><th scope="col">Route</th>${C.keys.map((k,i)=>`<th scope="col" class="n">${one?['Lowest','Second','Third'][i]:`<button type="button" class="ql-name" data-lq-vk="${esc(k)}" title="Only the ${esc(lorryName(k))}: the three lowest rates of each route">${esc(lorryName(k))}</button>`}</th>`).join('')}</tr></thead><tbody>
  ${P.rows.map(v=>{const r=v.r,h=G?(r.any?'Any route':G.head(v)):'',top=h&&h!==last?`<tr class="g"><th colspan="${wide}" scope="colgroup">${esc(h)} <small>${UI.count(G.many(G.head(v)),'route')}</small></th></tr>`:'';last=h;
   const n=supsOf(v.rates),soon=new Set(v.rates.filter(o=>o.st==='soon').map(o=>o.q)).size,by=k=>v.rates.filter(o=>o.vk===k),go=o=>`data-lq-route="${esc(o.rk)}" data-vk="${esc(o.vk)}"`,top3=one?[...new Map(by(keys[0]).filter(o=>o.use&&!o.odd).sort((a,b)=>byRate(b,a)).map(o=>[o.sk,o])).values()].sort(byRate).slice(0,3):[];
   return `${top}<tr${S.lastRk===r.key?' class="was"':''}><th scope="row"><button type="button" class="ql-name" data-lq-route="${esc(r.key)}">${name(v,r)}</button><small class="b">${n?UI.count(n,'supplier'):'none valid today'}${soon?`<span class="t-soon">, ${soon} end${soon===1?'s':''} soon</span>`:''}${r.any?', the supplier named no route':''}</small></th>
    ${one?[0,1,2].map(i=>rateCell(i||top3.length?top3[i]:best1(by(keys[0])),['Lowest','Second','Third'][i],{who:1,go})).join(''):C.keys.map(k=>{const L=by(k);return rateCell(L.length?best1(L):null,lorryName(k),{who:1,vs:part,go})}).join('')}</tr>`}).join('')}</tbody></table>
  ${UI.pager(rows.length,P.at,PER_PAGE.routes,'data-lq-at','route')}</section>`}

/* ── by supplier ── */
function suppliersHtml(L){const R=supplierRows(L),P=UI.pageOf(R,S.at,PER_PAGE.suppliers);S.at=P.at;
 return `<section class="ql-list ql-sups lq-sups" aria-label="Lorry quotes by supplier"><div class="ql-lh"><span>Supplier</span><span class="ql-n">Routes</span><span class="ql-n">Lorries</span><span class="ql-n">Lowest for</span><span>Ends first</span><span>New rates needed</span><span></span></div>
  ${P.rows.map(s=>{const f=supplierFigures(s),e=f.ends,soon=e&&stateOf(e)==='soon';
   return `<div class="ql-tr${S.lastSup===s.key?' was':''}" data-go data-lq-sup="${esc(s.key)}"><span class="a"><button type="button" class="ql-name" data-lq-sup="${esc(s.key)}">${esc(short(s.name))}</button>${f.where.length?`<small class="b">${esc(f.where.slice(0,3).join(', '))}${f.where.length>3?` and ${f.where.length-3} more`:''}</small>`:''}</span>
    <span class="ql-n b1">${f.routes||'<span class="ql-off">0</span>'}<span class="ql-q"> route${f.routes===1?'':'s'}</span></span><span class="ql-n b2">${f.lorries||'<span class="ql-off">0</span>'}<span class="ql-q"> lorr${f.lorries===1?'y':'ies'}</span></span>
    <span class="ql-n b3">${f.low?`<b class="t-ok">${f.low}</b> <small>of ${f.of}</small>`:`<span class="ql-off">${f.of?`none <small>of ${f.of}</small>`:'—'}</span>`}<span class="ql-q"> lowest</span></span>
    <span class="b4">${e?`<span class="${soon?'t-soon':''}">${dlabel(e.validUntil)}</span><small class="b${soon?' t-soon':''}">${leftWords(daysTo(e))}</small>`:'<span class="ql-off">—</span>'}</span>
    <span class="b5">${f.ask.length?`<b>${f.ask.length}</b>${canEdit()?` <button type="button" class="ql-link" data-lq-askall="${esc(s.key)}" title="A message to ${esc(short(s.name))}, ready to send">Ask</button>`:''}`:'<span class="ql-off">—</span>'}</span>${GO}</div>`}).join('')}
  ${UI.pager(R.length,P.at,PER_PAGE.suppliers,'data-lq-at','supplier')}</section>`}

/* ── quotation after quotation ── */
const span=R=>{const u=R.filter(o=>!o.odd),L=(u.length?u:R).map(o=>o.rate),a=Math.min(...L),b=Math.max(...L);return L.length?`RM ${m0(a)}${b>a?` to ${m0(b)}`:''}`:''};
/** o.on: 'route' (on the page of a route: not said again) or 'sup' (on the page of a supplier) */
function quoteRow(p,o){const q=p.q,st=stateOf(q),R=p.rates,on=o&&o.on,all=[...new Set(R.map(x=>x.rk))].map(routeOf).sort(byPlace),names=all.map(r=>r.any?'any route':bareEnd(r)),v=new Set(R.map(x=>x.vk)).size;
 return `<div class="ql-tr${st==='expired'?' ql-off':''}${S.last===q.id||S.marks.has(q.id)?' was':''}" data-go data-lq-open="${esc(q.id)}"><span class="a"><button type="button" class="ql-name" data-lq-open="${esc(q.id)}">${q.ref?esc(q.ref):'No number'}</button><small class="b">${dlabel(q.quoteDate||localDay(q.createdAt))}</small></span>
  ${on==='sup'?'':`<span class="s"><b>${esc(short(q.supplier))}</b>${q.contact||q.phone?`<small class="b">${esc([q.contact,q.phone].filter(Boolean).join(', '))}</small>`:''}</span>`}
  ${on==='route'?'':`<span class="r">${names.length?`${esc(names.slice(0,3).join(', '))}${names.length>3?` <small>and ${names.length-3} more</small>`:''}`:'<span class="ql-mute">no route</span>'}</span>`}
  <span class="c">${v?`${v} lorr${v===1?'y':'ies'}<small class="b">${on==='route'?span(R):UI.count(R.length,'rate')}</small>`:'<span class="ql-mute">no rate</span>'}</span>
  <span class="v">${validityPill(q)}${canEdit()&&askable(q)?`<small class="b"><button type="button" class="ql-link" data-lq-askopen="${esc(q.id)}">Ask for new rates</button></small>`:''}</span>${GO}</div>`}
const quoteHead=on=>`<div class="ql-lh"><span>Quotation</span>${on==='sup'?'':'<span>Supplier</span>'}${on==='route'?'':'<span>Routes</span>'}<span>Lorries</span><span>Validity</span><span></span></div>`;
function allHtml(L){const R=quoteRows(L),P=UI.pageOf(R,S.at,PER_PAGE.all);S.at=P.at;
 return `<section class="ql-list lq-ql" aria-label="All lorry quotations">${quoteHead('')}${P.rows.map(p=>quoteRow(p)).join('')}${UI.pager(R.length,P.at,PER_PAGE.all,'data-lq-at','quotation')}</section>`}

/* ── the list ── */
const FILES='.pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff';
const importBtn=()=>canEdit()?`<label class="ql-btn ql-main" title="The hauliers' own quotations: Excel, PDF or a photo. Choose one or several: they open one after another to be checked."><input type="file" class="lq-file" data-lq-import multiple accept="${FILES}">Import quotations</label>`:'';
const newBtn=()=>canEdit()?'<button type="button" class="ql-btn" data-lq-new title="Type a quotation in">New quote</button>':'';
const xlsBtn=t=>`<button type="button" class="ql-btn" data-lq-csv${S.exporting?' disabled':''} title="${esc(t)}">${S.exporting?'Making the file…':'Export to Excel'}</button>`;
function listHead(){const live=S.quotes.filter(q=>usableState(stateOf(q))),R=live.flatMap(q=>ratesOf(S.quotes).get(q)||[]),has=S.loaded&&!S.err&&S.quotes.length,many=(n,w)=>`<b>${n}</b> ${w}${n===1?'':'s'}`;
 return `<section class="ql-head"><div><h2>Lorry Quotes</h2><p>${has?`<b>${live.length}</b> quotation${live.length===1?'':'s'} valid today from ${many(new Set(live.map(q=>hk(q.supplier))).size,'supplier')} on ${many(new Set(R.map(o=>o.rk)).size,'route')}.`:'The hauliers’ rates, lorry by lorry: the lowest you can use, how long it is valid, and whether the lorry can be had.'}</p></div>
  ${S.loaded&&!S.err?`<div class="ql-acts">${has?`<button type="button" class="ql-btn" data-lq-page="plan" title="What each supplier would charge for a trip on a date">Plan a trip</button><button type="button" class="ql-btn" data-lq-page="insights" title="The suppliers side by side, how long the rates last, how they moved">Insights</button>${xlsBtn('What is listed below, as an Excel file')}`:''}${newBtn()}${importBtn()}</div>`:''}</section>`}
function listPage(){if(!S.quotes.length)return listHead()+emptyHtml();
 const pre=picked(),chips=lqChips(),unit=L=>S.view==='suppliers'?nSups(L):S.view==='all'?L.length:nRoutes(L);
 const ways=(UI.WAYS||[]).filter(w=>w&&[...routeMap(S.quotes).values()].some(r=>r.way===w));if(S.way&&!ways.includes(S.way))S.way='';
 const inWay=narrow(pre,S.way,''),places=new Map();for(const p of inWay)for(const o of p.rates){const k=routeOf(o.rk).place||PLACE0;if(!places.has(k))places.set(k,1)}if(S.place&&!places.has(S.place))places.set(S.place,1);
 const L=narrow(inWay,'',S.place),kinds=[...lorryMap(S.quotes).values()];if(S.vk&&!kinds.some(v=>v.key===S.vk))S.vk='';
 const cnt=k=>S.quotes.filter(q=>passShow(q,stateOf(q),k)).length,on=[S.place,S.vk].filter(Boolean).length,narrowed=S.q.trim()||S.way||S.place||S.vk;
 const states=[['valid','Valid now','ok'],['soon',`Ending in ${SOON} days`,'soon'],['ask','Ask for new rates','soon',`They end within ${SOON} days or ended in the last ${ASK_BACK}, and the supplier has no newer quotation`],['future','Starting later','later'],['expired','Expired','end'],['all','All quotations','']]
  .map(([k,w,t,h])=>[k,w,cnt(k),t,h]).filter(([k,,n])=>n||k==='valid'||k==='all'||k===S.show);
 const tools=`<div class="ql-bar">${UI.views([['routes','Routes',nRoutes(L)],['suppliers','Suppliers',nSups(L)],['all','All quotations',L.length]],S.view,'data-lq-view')}${ways.length>1?UI.seg([['','All',unit(pre)],...ways.map(w=>[w,w==='Abroad'?'Elsewhere':w,unit(narrow(pre,w,''))])],S.way,'data-lq-way','Domestic, export or import'):''}</div>
  <section class="ql-tools${S.moreF?' open':''}" role="search"><div class="ql-fields"><label class="ql-f grow"><span>Search</span><input type="search" data-lq-q value="${esc(S.q)}" placeholder="Supplier, lorry or place, e.g. 20T, Penang" aria-label="Find a supplier, lorry or place" autocomplete="off"></label>
   <button type="button" class="ql-btn ql-more" data-lq-moref aria-expanded="${!!S.moreF}">${S.moreF?'Fewer filters':`More filters${on?` (${on} on)`:''}`}</button>
   <label class="ql-f wide"><span>Route</span><input data-lq-pick placeholder="Type a place to open its route" aria-label="Open a route" autocomplete="off"></label>
   ${places.size>1||S.place?UI.field('Country or state','data-lq-place',[['','All'],...[...places.keys()].sort((a,b)=>(a===PLACE0)-(b===PLACE0)||a.localeCompare(b)).map(p=>[p,`${p===PLACE0?'Not known':p} (${unit(narrow(inWay,'',p))})`])],S.place):''}
   ${kinds.length>1?UI.field('Lorry','data-lq-kind',[['','Every lorry'],...kinds.map(v=>[v.key,v.name])],S.vk):''}${UI.field('Order','data-lq-sort',ORDERS[S.view],orderOf(S.view))}</div>
   ${chips?`<div class="ql-chips">${chips}</div>`:''}${foundHtml(L)}${UI.states(states,S.show,'data-lq-show')}</section>`;
 const hint=S.show==='ask'&&S.view!=='suppliers'&&L.length?'<div class="ql-note"><span>One message can ask a supplier for all its rates.</span><button type="button" class="ql-link" data-lq-view="suppliers">Show them by supplier</button></div>':'';
 // 1D39: it is there, only not among the ones chosen: said, with one click to it
 let other=[];if(!L.length&&S.q.trim()&&S.show!=='all'){const was=S.show;S.show='all';try{other=narrow(narrow(picked(),S.way,''),'',S.place)}finally{S.show=was}}
 const body=other.length?`<section class="ql-list"><div class="ql-none"><span>Not among these, but found: <b>${other.length} expired or starting later</b>.</span><button type="button" class="ql-btn sm ql-main" data-lq-showother>Show ${other.length===1?'it':'them'}</button></div></section>`
  :!L.length?`<section class="ql-list"><div class="ql-none"><span>${S.show==='soon'&&!narrowed?`Nothing ends in the next ${SOON} days.`:S.show==='ask'&&!narrowed?'Nobody needs to be asked for new rates.':S.show==='valid'&&!narrowed?'No quotation is valid today.':S.q.trim()?`Nothing matches “${esc(S.q.trim())}” here.`:'No quotation matches.'}</span>${S.show!=='all'||narrowed?'<button type="button" class="ql-btn sm" data-lq-showall>Show all quotations</button>':''}</div></section>`
  :S.view==='suppliers'?suppliersHtml(L):S.view==='all'?allHtml(L):routesHtml(L);
 return listHead()+tools+hint+body}
/** the suppliers whose name is what was searched for: straight to their page */
function foundHtml(L){const q=supK(S.q);if(S.view==='suppliers'||q.length<3)return '';const F=[...supplierMap(L.map(p=>p.q)).values()].filter(s=>s.key.includes(q)).sort((a,b)=>a.name.localeCompare(b.name)).slice(0,6);
 return F.length?`<div class="ql-found"><span>${F.length===1?'Supplier':'Suppliers'}</span>${F.map(s=>`<button type="button" class="ql-btn sm" data-lq-sup="${esc(s.key)}">${esc(short(s.name))}</button>`).join('')}</div>`:''}
function wirePick(){const i=S.host.querySelector('[data-lq-pick]');if(!i||!UI.pick)return;
 UI.pick(i,[...routeMap(S.quotes).values()].filter(r=>!(S.page==='route'&&r.key===S.rk)).sort((a,b)=>b.quotes.size-a.quotes.size).map(r=>{const n=supsOf(r.rates);return {v:r.label,id:r.key,k:[`${r.origin} ${r.destination} ${r.place}`,farEnd(r)],sub:n?UI.count(n,'supplier')+' today':'none valid today'}}),x=>openRoute(x.id,''))}

/* 1C79 · the same supplier's earlier rate for the same lorry, route and unit: how this rate moved (1D20: the quotation it replaced counts) */
function prevOf(o){const L=(historyOf(S.quotes).get(o.rk+'#'+o.vk+'#'+o.per)||[]).filter(x=>x.sk===o.sk),me=L.find(x=>x.l===o.l);if(!me)return null;
 const e=L.filter(x=>x!==me&&(x.date<me.date||x.q===o.q&&x.was)).pop();return e&&e.rate>0&&Math.abs(o.rate/e.rate-1)>=.005?{rate:e.rate,d:e.date,ref:e.ref}:null}

/* 1C79 · a rate that is ending (or has ended): the message asking the haulier for new rates, ready to send by WhatsApp,
   e-mail or to copy — every lorry and route of the quotation with today's rate, and what the new quotation should say */
function renewedBy(q){return S.quotes.some(x=>x.id!==q.id&&hk(x.supplier)===hk(q.supplier)&&String(x.validUntil||'')>String(q.validUntil||'')&&stateOf(x)!=='expired')}
const askable=q=>{const st=stateOf(q);return (st==='soon'||st==='expired'&&dayNo(S.today)-dayNo(q.validUntil)<=ASK_BACK)&&!renewedBy(q)};
function askText(q){const st=stateOf(q),L=(q.lines||[]).filter(l=>l.vehicle);
 return [`Hi${q.contact?' '+q.contact:''},`,'',
  `Our lorry rates from ${q.supplier}${q.ref?` (quotation ${q.ref})`:''} ${st==='expired'?'ended':'are valid until'} ${dlabel(q.validUntil)}. Could you send us your updated rates for:`,
  ...L.map(l=>`- ${l.vehicle}${l.from||l.to?`, ${routeLabel(l.from,l.to)}`:''}${l.rate!=null?` (now RM ${money(l.rate)} / ${String(l.per||'trip').toLowerCase()})`:''}`),'',
  'Please include the validity date, toll and waiting charges, payment terms and how many lorries of each you can give.','','Thank you.','BoilerMech Logistics'].join('\n')}
function emptyHtml(){const ed=canEdit();
 return `<section class="lq-card lq-empty"><span class="lq-big">${ICON.truck}</span><h2>No lorry quotes yet</h2>
  <p>When a haulier sends its rates — a 10 ton lorry so much a trip, a 20 ton so much, a lorry crane so much a day — type them here once, with the date they are valid until. Every supplier's rate for the same lorry is then compared side by side, and you see at a glance which rates are about to end.</p>
  ${ed?`<div class="lq-empty-acts"><label class="lq-btn"><input type="file" class="lq-file" data-lq-import accept=".pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff">${ICON.up}<span>Import a quotation (Excel, PDF, scan)</span></label><button type="button" class="lq-btn lq-primary" data-lq-new>${ICON.plus}<span>Type one in</span></button></div><p class="lq-muted lq-drophint">Or drop the supplier's file anywhere on this page.</p>`:'<p class="lq-muted">Adding quotations needs Quotation Edit access.</p>'}</section>`}

/* ── from one page to another. The browser's Back button and F5 know them too (UI.pages) ── */
const NAV=UI.pages?UI.pages('lorry',{tab:()=>{const v=document.getElementById('lorryView'),a=document.getElementById('lqApp');if(v&&(v.classList.contains('hide')||a&&a.hidden)&&window.BMLorryView)window.BMLorryView.show()},
 hold:go=>{if(!S.ed)return false;if(!S.ed.dirty&&!S.fq){S.ed=null;S.edErr='';draw();return true}S.leave=go;closeEditor(false);return true},show:st=>showPage(st)}):{now:()=>null,open(){},swap(){},back(f){f()}};
const pageNow=()=>({p:S.page||'list',k:S.page==='route'?S.rk:S.page==='sup'?S.sk:S.page==='quote'?S.cur:'',g:S.page==='route'?S.vkOn:''});
function put(st){S.page=/^(route|sup|quote|plan|insights)$/.test(st.p)?st.p:'';S.rk=st.p==='route'?st.k:'';S.vkOn=st.p==='route'?st.g||'':'';S.sk=st.p==='sup'?st.k:'';S.cur=st.p==='quote'?st.k:''}
/** a page as the browser kept it */
function showPage(st){put(st);S.at=st.at||0;S.ask='';S.askSup='';if(S.rep){S.rep=null;lqRepPaint()}draw()}
const toTop=()=>{try{window.scrollTo(0,0)}catch(_){}};
function openPage(st){NAV.open(st);put(st);S.at=0;S.ended=false;S.ask='';S.askSup='';S.colAt=0;S.tlAll=false;draw();toTop()}
function openRoute(k,vk){S.lastRk=k;S.last='';S.sortV='';openPage({p:'route',k,g:vk||''})}
function openSup(k,ask){S.lastSup=k;S.last='';openPage({p:'sup',k});if(ask){S.askSup=k;draw();focusAsk()}}
const focusAsk=()=>S.host.querySelector('[data-lq-asktx]')?.focus({preventScroll:true});
function toList(){if(!S.page)return;openPage({p:'list'})}
/** one page back: where it was opened from; the list when the browser does not know */
function back(){NAV.back(()=>{showPage({p:'list'});const r=S.host.querySelector('.was');if(r)r.scrollIntoView({block:'center'});else toTop()})}

/* ── a route on its own page ── */
const topBar=(trail,right)=>`<div class="ql-top">${UI.crumbs('data-lq-back',[['Lorry Quotes','data-lq-tolist'],...trail])}${right||''}</div>`;
const OTHER='<label class="ql-f ql-other"><input data-lq-pick placeholder="Another route: type a place" aria-label="Open another route" autocomplete="off"></label>';
const nth=n=>n+(n%100>10&&n%100<14?'th':['th','st','nd','rd'][n%10]||'th');
const panel=(title,sub,right,inner,cls)=>`<section class="ql-box ${cls||''}"><div class="ql-ph"><h3>${title}${sub?` <small>${sub}</small>`:''}</h3>${right||''}</div>${inner}</section>`;
const endedBtn=(n,what)=>n?`<button type="button" class="ql-btn sm" data-lq-ended aria-pressed="${!!S.ended}">${S.ended?'Leave out the ones that ended':`Show ${n} that ended`}</button>`:'';
/* 1D25 · how many of the haulier's lorries the jobs use: worked out from the jobs each time (backend/lorry_use.py), so a job
   changed or deleted gives them back */
const useOf=(q,l)=>(S.used&&S.used[q.id]||{})[l.id]||null;
const leftOf=(q,l)=>{const u=useOf(q,l);return l.units==null?null:Math.max(0,l.units-(u?u.used:0))};
/** "5 lorries, 2 used, 3 left" (with the jobs, when asked), "" when the quotation says no number and no job uses it */
function unitsHtml(q,l,jobs){const u=useOf(q,l),over=u&&l.units!=null&&u.used>l.units,left=leftOf(q,l),W=[];
 if(l.units!=null)W.push(esc(UI.count(l.units,'lorry','lorries')));
 if(u&&u.used)W.push(`${u.used} used`+(l.units!=null?`, ${over?`<span class="t-end">${u.used-l.units} more than they have</span>`:left?`<b>${left} left</b>`:'<span class="t-soon">none left</span>'}`:' by jobs'));
 if(u&&u.planned)W.push(`<span title="Jobs still being compared: they may take the lorries, or another haulier">${u.planned} in jobs not approved yet</span>`);
 const J=jobs&&u?`<small class="b lq-jobs">${u.jobs.map(j=>`<button type="button" class="ql-link" data-lq-job="${esc(j.job)}" title="${esc([j.project,j.state==='used'?'approved':'not approved yet',j.end?'delivery '+dlabel(j.end):''].filter(Boolean).join(', '))}">${esc(j.no||'Job')}</button> (${j.n})`).join(', ')}</small>`:'';
 return W.length?W.join(', ')+J:''}
function routePage(r){const U=units(r.rates),R=r.rates.filter(o=>o.per===S.per),keys=[...lorryMap(S.quotes).keys()].filter(k=>R.some(o=>o.vk===k)),on=keys.includes(S.vkOn)?S.vkOn:keys.length===1?keys[0]:'';
 const n=supsOf(r.rates),Q=[...r.quotes],past=q=>stateOf(q)==='expired',gone=Q.filter(past).length,shown=Q.filter(q=>S.ended||gone===Q.length||!past(q)),col=supColors([...new Set(Q.map(q=>q.supplier))],true),many=k=>supsOf(R.filter(o=>!k||o.vk===k));
 const head=`${topBar([[esc(r.label)]],OTHER)}<section class="ql-head"><div><h2>${r.any?'Any route':UI.route(r.origin,r.destination,r.end)}</h2><p>${r.any?'The rates given without a route. ':r.way?esc(UI.heading(r.way,r.place))+'. ':''}<b>${n}</b> supplier${n===1?'':'s'} valid today, <b>${Q.length}</b> quotation${Q.length===1?'':'s'} kept.</p></div>
  <div class="ql-acts">${r.any?'':`<button type="button" class="ql-btn" data-lq-plango title="What each supplier would charge for a trip on this route, on a date">Plan a trip</button>`}${xlsBtn('The rates of this route, as an Excel file')}${newBtn()}${importBtn()}</div></section>`;
 const tabs=keys.length>1||U.length>1?`<div class="ql-bar">${keys.length>1?UI.views([['','All lorries',null],...keys.map(k=>[k,lorryName(k),many(k)])],on,'data-lq-von','The lorry'):'<span></span>'}${unitSeg(U)}</div>`:'';
 if(!keys.length)return head+`<div class="ql-box ql-mute">No rate is written for this route.</div>`;
 const tl=(list,col)=>panel('Validity',`${list.length===1?'one quotation':list.length+' quotations'}, today marked`,'',timelineHtml(col,list,8,hostW()<660?hostW()-150:hostW()<1080?hostW()-225:hostW()*.48-225)||'<p class="ql-mute">No quotation is valid today.</p>','lq-tlbox');
 if(on){const g=cells(S.quotes).get(r.key+'#'+on+'#'+S.per),L=g.items.filter(o=>S.ended||o.st!=='expired'),old=g.items.length-g.items.filter(o=>o.st!=='expired').length,list=L.length?L:g.items,own=chartColors(col,[...historyOf(S.quotes).get(g.k)||[],...list].map(x=>x.q.supplier));
  return head+tabs+`<div class="ql-two">${panel('Price history',`${esc(g.label)}, RM ${unitName(S.per)}`,'',trendHtml(g.k,own))}${tl([...new Set(list.map(o=>o.q))],own)}</div>
   <div class="ql-h"><h3>${esc(g.label)}, from the lowest <small>${UI.count(new Set(list.map(o=>o.sk)).size,'supplier')}, RM ${unitName(S.per)}</small></h3>${L.length?endedBtn(old):''}</div>${rankHtml(g,list)}`}
 return head+tabs+`<div class="ql-two">${panel('The lowest for each lorry',`RM ${chartMode()==='tonne'&&S.per==='Trip'?'a tonne':unitName(S.per)}`,S.per==='Trip'&&keys.some(k=>lorryMap(S.quotes).get(k).t)?UI.seg([['trip','Per trip'],['tonne','Per tonne']],chartMode(),'data-lq-chart','The rate as it is, or divided by what the lorry carries'):'',lowestBars(r,keys),'')}${tl(shown,null)}</div>
  ${compareTable(r,R,keys)}
  <div class="ql-h"><h3>Quotations <small>${UI.count(shown.length,'quotation')}</small></h3>${gone<Q.length?endedBtn(gone):''}</div>
  <section class="ql-list lq-ql on-route" aria-label="Quotations of the route">${quoteHead('route')}${quoteRows(shown.map(q=>({q,rates:(ratesOf(S.quotes).get(q)||[]).filter(o=>o.rk===r.key)}))).map(p=>quoteRow(p,{on:'route'})).join('')}</section>`}
/** the lowest of every lorry as a bar, and up to how much the others ask: as readable with 3 suppliers as with 30 */
const CHART_KEY='bm.lq.chart';
function chartMode(){try{return localStorage.getItem(CHART_KEY)||'trip'}catch(_){return 'trip'}}
function lowestBars(r,keys){const ton=chartMode()==='tonne'&&S.per==='Trip',all=cells(S.quotes);let out=0;
 const rows=keys.map(k=>{const t=lorryMap(S.quotes).get(k).t,at=p=>all.get(r.key+'#'+k+'#'+p),L=[...(at(S.per)?bestOf(at(S.per)).values():[])].map(o=>({o,v:ton?(t?o.rate/t:null):o.rate}));
  if(ton&&at('Ton'))L.push(...[...bestOf(at('Ton')).values()].map(o=>({o,v:o.rate})));   // a rate given per ton stands beside the trip rates worked out per tonne
  const F=L.filter(x=>x.v!=null).sort((a,b)=>a.v-b.v);if(L.length&&!F.length)out++;return {k,lo:F[0],hi:F[F.length-1],n:new Set(F.map(x=>x.o.sk)).size}}).filter(x=>x.lo);
 if(!rows.length)return `<p class="ql-mute">${ton&&out?'None of these lorries says what it carries (10T, 20 ton …).':'No rate can be used today.'}</p>`;
 const max=Math.max(...rows.map(x=>x.hi.v)),w=v=>(v/max*100).toFixed(2);
 return `<ol class="lq-bars">${rows.map(x=>`<li><button type="button" data-lq-von="${esc(x.k)}" title="${esc(lorryName(x.k))}: every supplier"><span class="l">${esc(lorryName(x.k))}</span><span class="b" aria-hidden="true"><i style="width:${w(x.lo.v)}%"></i>${x.hi.v>x.lo.v?`<u style="left:${w(x.lo.v)}%;width:${w(x.hi.v-x.lo.v)}%"></u>`:''}</span><span class="v"><b>${ton?money(x.lo.v):m0(x.lo.v)}</b> ${esc(short(x.lo.o.q.supplier))}${x.n>1?`<small>${x.n} suppliers, up to ${ton?money(x.hi.v):m0(x.hi.v)}</small>`:''}</span></button></li>`).join('')}</ol>${out?`<p class="ql-mute">${UI.count(out,'lorry','lorries')} not shown: it is not said what they carry.</p>`:''}`}
/** every supplier of the route going down, every lorry side by side; a click on a lorry puts its lowest rate first */
function compareTable(r,R,keys){const C=lorryCols(keys,FIRST()),has=L=>L.some(o=>o.st!=='expired');
 const every=[...new Set(R.map(o=>o.sk))].map(k=>{const L=R.filter(o=>o.sk===k),live=L.filter(o=>o.use);return {k,s:supplierMap(S.quotes).get(k),L,live:has(L),wins:new Set(live.filter(o=>{const s=standing(o);return s&&s.at===1&&s.of>1}).map(o=>o.vk)).size,end:firstEnd(L),by:v=>best1(L.filter(o=>o.vk===v))}});
 const gone=every.filter(x=>!x.live).length,rows=every.filter(x=>x.live||S.ended||gone===every.length),v=keys.includes(S.sortV)?S.sortV:'',val=x=>{const o=x.by(v);return !o?1e12:o.use&&!o.odd?o.rate:1e9+o.rate};
 rows.sort((a,b)=>(v?val(a)-val(b):b.wins-a.wins||b.L.length-a.L.length)||a.s.name.localeCompare(b.s.name));
 return `<div class="ql-h"><h3>Compare rates <small>${UI.count(rows.length,'supplier')}, RM ${unitName(S.per)}</small></h3></div><section class="ql-list" aria-label="Compare rates"><div class="ql-cap"><span>${v?`The lowest ${esc(lorryName(v))} first`:'The supplier with the most lowest rates first'}.<span class="ql-wideonly"> Click a lorry to put its lowest rate first.</span></span>${v?'<button type="button" class="ql-link" data-lq-sortv="">Most lowest rates first</button>':''}${C.pager}</div>
  <table class="ql-card" style="--n:${C.keys.length}">${cardCols(C.keys.length,FIRST())}<thead><tr><th scope="col">Supplier</th>${C.keys.map(k=>`<th scope="col" class="n"${k===v?' aria-sort="ascending"':''}><button type="button" class="ql-name" data-lq-sortv="${esc(k)}">${esc(lorryName(k))}</button></th>`).join('')}</tr></thead><tbody>
  ${rows.map(x=>{const q=x.L.find(o=>o.q.validUntil===x.end&&o.use)||x.L[0],toll=q.q.terms&&q.q.terms.toll==='At cost'?'toll at cost':q.q.terms&&q.q.terms.toll==='Included'?'toll included':'',soon=x.end!=='9'&&daysTo(q.q)<=SOON;
   return `<tr><th scope="row"><button type="button" class="ql-name" data-lq-sup="${esc(x.k)}">${esc(short(x.s.name))}</button><small class="b">${x.end!=='9'?`<span class="${soon?'t-soon':''}">until ${dlabel(x.end)}</span>`:x.live?'not valid today':'ended'}${toll?`, <span class="${toll==='toll at cost'?'t-soon':''}">${toll}</span>`:''}</small></th>${C.keys.map(k=>rateCell(x.by(k),lorryName(k),{vs:1,go:o=>`data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}"`})).join('')}</tr>`}).join('')}</tbody></table></section>`}
/** one lorry of a route: the suppliers one under another, the lowest first */
function rankHtml(g,L){const max=Math.max(...L.filter(o=>o.odd!=='high').map(o=>o.rate),1),seen=new Set(),nr=o=>o.use&&!o.odd&&!seen.has(o.sk)?seen.add(o.sk).size:'';   // a number a supplier: its second quotation has none
 return `<section class="ql-list lq-byrate" aria-label="${esc(g.label)}, supplier by supplier"><div class="ql-lh"><span></span><span>Supplier</span><span></span><span class="ql-n">RM ${unitName(g.per)}</span><span>Availability</span><span>Validity</span><span></span></div>
  ${L.map(o=>{const s=standing(o),e=o.odd?null:prevOf(o),ch=e?o.rate/e.rate-1:0,av=o.l.availability||'Available',tw=termsWords(o.q.terms).filter(w=>/toll/.test(w)),notes=[o.written&&o.written.toUpperCase()!==String(g.label).toUpperCase()?`“${o.written}”`:'',o.l.note,...tw].filter(Boolean);
   return `<div class="ql-tr${o.use?'':' ql-off'}${S.last===o.q.id?' was':''}" data-go data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}"><span class="i">${nr(o)}</span><span class="s"><button type="button" class="ql-name" data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}">${esc(short(o.q.supplier))}</button>${notes.length?`<small class="b">${esc(notes.join(', '))}</small>`:''}</span>
    <span class="x" aria-hidden="true"><i class="${s&&s.at===1&&s.of>1?'low':''}" style="width:${Math.min(100,Math.max(2,o.rate/max*100)).toFixed(1)}%"></i></span>
    <span class="ql-n t"><b>${money(o.rate)}</b><small class="b">${o.odd?'<span class="t-end" title="Far from the other rates for this lorry: a typing slip?">check</span>':!s?'':s.of<2?'the only one':s.at===1?'<span class="t-ok">lowest</span>':`+${Math.round((o.rate/s.min-1)*100)||'<1'}%, RM ${m0(o.rate-s.min)} more`}</small>${e?`<small class="b lq-prev ${ch>0?'up':'down'}" title="RM ${money(e.rate)} on ${esc(dlabel(e.d))}${e.ref?' ('+esc(e.ref)+')':''}">${ch>0?'▲':'▼'} ${Math.abs(Math.round(ch*100))||'<1'}% since ${MON[+e.d.slice(5,7)-1]||''}${e.d.slice(0,4)!==String(S.today||'').slice(0,4)?' '+e.d.slice(0,4):''}</small>`:''}</span>
    <span class="w">${av==='Available'?'Available':`<span class="${av==='Not available'?'t-end':'t-soon'}">${esc(av)}</span>`}${(h=>h?`<small class="b">${h}</small>`:'')([unitsHtml(o.q,o.l),esc(o.l.availNote||'')].filter(Boolean).join(', '))}</span>
    <span class="v">${validityPill(o.q)}</span>${GO}</div>`}).join('')}</section>`}

/* ── a supplier on its own page: its rate card, where it stands, whom to call, one message for all the new rates needed ── */
function supplierPage(s){const f=supplierFigures(s),past=q=>stateOf(q)==='expired',gone=s.quotes.filter(past).length,Q=s.quotes.filter(q=>S.ended||gone===s.quotes.length||!past(q)),R0=Q.flatMap(q=>ratesOf(S.quotes).get(q)||[]),U=units(R0),R=R0.filter(o=>o.per===S.per);
 const last=s.quotes.slice().sort((a,b)=>String(b.quoteDate||b.createdAt||'').localeCompare(String(a.quoteDate||a.createdAt||''))),who=(last.find(q=>q.contact)||{}).contact||'',ph=(last.find(q=>q.phone)||{}).phone||'';
 const keys=[...lorryMap(S.quotes).keys()].filter(k=>R.some(o=>o.vk===k)),C=lorryCols(keys,FIRST()),was=S.sorts;S.sorts={...was,routes:'place'};const rows=routeRows(R);S.sorts=was;const P=UI.pageOf(rows,S.at,PER_PAGE.routes);S.at=P.at;
 return `${topBar([[esc(short(s.name))]])}<section class="ql-head"><div><h2>${esc(s.name)}</h2><p>${f.live.length?`<b>${f.rates}</b> rate${f.rates===1?'':'s'} valid today, <b>${f.lorries}</b> lorr${f.lorries===1?'y':'ies'} on <b>${f.routes}</b> route${f.routes===1?'':'s'}${f.of?`, the lowest for <b>${f.low}</b> of ${f.of} compared`:''}.`:'No quotation is valid today.'}${who||ph?` ${esc(who)}${who&&ph?', ':''}${ph?`<a class="ql-link" href="tel:${esc(ph.replace(/[^\d+]/g,''))}">${esc(ph)}</a>`:''}`:''}</p></div>
   <div class="ql-acts">${xlsBtn('The rates of this supplier, as an Excel file')}${canEdit()?'<button type="button" class="ql-btn" data-lq-newsup title="A quotation of this supplier, typed in">New quote</button>':''}${f.ask.length&&canEdit()?`<button type="button" class="ql-btn ql-main" data-lq-askall="${esc(s.key)}" aria-expanded="${S.askSup===s.key}">Ask for new rates</button>`:''}</div></section>
  ${S.askSup===s.key&&f.ask.length?askBox(s.key,short(s.name),askAllText(s,f.ask),ph):''}
  ${R.length?`<section class="ql-list" aria-label="Its rates"><div class="ql-cap"><span>Its rates${Q.every(past)?', all ended':''}, in RM ${unitName(S.per)}. In green: the lowest of all suppliers.</span>${unitSeg(U)}${C.pager}</div><table class="ql-card" style="--n:${C.keys.length}">${cardCols(C.keys.length,FIRST())}<thead><tr><th scope="col">Route</th>${C.keys.map(k=>`<th scope="col" class="n">${esc(lorryName(k))}</th>`).join('')}</tr></thead><tbody>
   ${P.rows.map(v=>`<tr><th scope="row"><button type="button" class="ql-name" data-lq-route="${esc(v.r.key)}" title="Every supplier on this route">${v.r.any?'Any route':UI.route(v.r.origin,v.r.destination,v.r.end)}</button></th>${C.keys.map(k=>rateCell(best1(v.rates.filter(o=>o.vk===k)),lorryName(k),{vs:1,go:o=>`data-lq-route="${esc(o.rk)}" data-vk="${esc(o.vk)}"`})).join('')}</tr>`).join('')}</tbody></table>${UI.pager(rows.length,P.at,PER_PAGE.routes,'data-lq-at','route')}</section>`:''}
  <div class="ql-h"><h3>Quotations <small>${UI.count(Q.length,'quotation')}</small></h3>${gone<s.quotes.length?endedBtn(gone):''}</div>
  <section class="ql-list lq-ql on-sup" aria-label="Quotations of ${esc(s.name)}">${quoteHead('sup')}${quoteRows(Q.map(q=>({q,rates:ratesOf(S.quotes).get(q)||[]}))).map(p=>quoteRow(p,{on:'sup'})).join('')}</section>`}

/* ── a quotation on its own page: its rates and where each one stands, terms, history ── */
function quotePage(q){const st=stateOf(q),R=ratesOf(S.quotes).get(q)||[],of=new Map(R.map(o=>[o.l,o])),L=q.lines||[],ed=canEdit(),by=new Map();for(const l of L){const k=routeKey(l.from,l.to);(by.get(k)||by.set(k,[]).get(k)).push(l)}
 const grouped=by.size>1&&L.length/by.size>=1.5,one=by.size===1?routeOf([...by.keys()][0]):null,tw=termsWords(q.terms),perAll=new Set(L.map(l=>l.per||'Trip')).size===1?L[0].per||'Trip':'';
 const rowOf=(l,route)=>{const o=of.get(l),s=o&&standing(o),r=routeOf(routeKey(l.from,l.to)),av=l.availability||'Available';
  return `<div class="ql-tr${S.flash===q.id+':'+l.id?' flash':''}"><span class="l"><b>${esc(l.vehicle)}</b>${l.note?`<small class="b">${esc(l.note)}</small>`:''}</span>${route?`<span class="r"><button type="button" class="ql-name" data-lq-route="${esc(r.key)}" title="Every supplier on this route">${r.any?'Any route':UI.route(r.origin,r.destination,r.end)}</button></span>`:''}
   <span class="ql-n t">${l.rate!=null?`<b>${money(l.rate)}</b>${perAll?'':` <small>${unitName(l.per||'Trip')}</small>`}`:'<span class="ql-mute">no rate</span>'}</span>
   <span class="p">${!o||!s?`<span class="ql-mute">${o&&o.odd&&o.use?'<span class="t-end">check: far from the other rates</span>':'—'}</span>`:s.of<2?'<span class="ql-mute">The only one</span>':`<button type="button" class="ql-link" data-lq-route="${esc(o.rk)}" data-vk="${esc(o.vk)}" data-per="${esc(o.per)}" title="Every supplier for this lorry">${s.at===1?'Lowest':nth(s.at)} of ${s.of}</button>${s.at>1?` <small>RM ${m0(o.rate-s.min)} above the lowest</small>`:s.min-o.rate>.005?` <small>RM ${m0(s.min-o.rate)} below the next</small>`:''}`}</span>
   <span class="w">${av==='Available'?'Available':`<span class="${av==='Not available'?'t-end':'t-soon'}">${esc(av)}</span>`}${(h=>h?` <small>${h}</small>`:'')([esc(l.availNote||''),unitsHtml(q,l,true)].filter(Boolean).join(', '))}</span></div>`};
 const acts=`<span class="ql-acts">${docHtml(q)}${askable(q)&&ed?`<button type="button" class="ql-btn" data-lq-ask="${esc(q.id)}" aria-expanded="${S.ask===q.id}">Ask for new rates</button>`:''}${ed?`<button type="button" class="ql-btn" data-lq-edit="${esc(q.id)}">Edit</button><button type="button" class="ql-btn danger" data-lq-del="${esc(q.id)}">Delete</button><button type="button" class="ql-btn ql-main" data-lq-renew="${esc(q.id)}" title="Renew: the same rates with a new validity (it replaces this one; the old rates stay in its history)">Renew</button>`:''}</span>`;
 const trail=[...(one&&!one.any?[[esc(one.label),`data-lq-route="${esc(one.key)}"`]]:[[esc(short(q.supplier)),`data-lq-sup="${esc(hk(q.supplier))}"`]]),[q.ref?esc(q.ref):'Quotation']];
 return `${topBar(trail,acts)}${S.ask===q.id&&askable(q)?askBox(q.id,short(q.supplier),askText(q),q.phone):''}
  <section class="ql-box lq-q1" data-q="${esc(q.id)}"><div class="lq-q1h"><div><h2><button type="button" class="ql-name" data-lq-sup="${esc(hk(q.supplier))}" title="All its rates">${esc(q.supplier)}</button></h2><p>${[q.ref?'Ref '+esc(q.ref):'',one?(one.any?'Any route':esc(one.label)):`${by.size} routes`,UI.count(R.length,'rate')].filter(Boolean).join(', ')}</p></div>${validityPill(q)}</div>
   <dl class="lq-facts">${[['Quoted',dlabel(q.quoteDate)],['Valid from',dlabel(q.validFrom)],['Valid until',dlabel(q.validUntil)],['Contact',[esc(q.contact||''),q.phone?`<a class="ql-link" href="tel:${esc(q.phone.replace(/[^\d+]/g,''))}">${esc(q.phone)}</a>`:''].filter(Boolean).join(', '),1],['Terms',tw.join(', ')],['Earlier documents',oldDocs(q),1],['Saved',[q.updatedBy||q.createdBy||'',q.updatedAt?dlabel(localDay(q.updatedAt)):''].filter(Boolean).join(', ')]].filter(x=>x[1]).map(([k,v,h])=>`<div><dt>${k}</dt><dd>${h?v:esc(v)}</dd></div>`).join('')}</dl>${q.notes?`<p class="lq-q1n">${esc(q.notes).replace(/\n/g,'<br>')}</p>`:''}${lqHistHtml(q)}</section>
  <div class="ql-h"><h3>Lorries and rates <small>${UI.count(L.length,'line')}</small></h3></div>
  <section class="ql-list lq-lines1${grouped||one?'':' flat'}" aria-label="Lorries and rates"><div class="ql-lh"><span>Lorry</span>${grouped||one?'':'<span>Route</span>'}<span class="ql-n">RM${perAll?' '+unitName(perAll):''}</span><span>Among the suppliers</span><span>Availability</span></div>
  ${grouped?[...by].map(([k,ls])=>{const r=routeOf(k);return `<div class="ql-gh"><h3><button type="button" class="ql-name" data-lq-route="${esc(k)}" title="Every supplier on this route">${r.any?'Any route':UI.route(r.origin,r.destination,r.end)}</button></h3><small>${UI.count(ls.length,'lorry','lorries')}</small></div>${ls.map(l=>rowOf(l)).join('')}`}).join(''):L.map(l=>rowOf(l,!one)).join('')}</section>`}

/* ── asking for new rates: the message, to be changed as one likes; nothing is sent from here ── */
function askBox(key,name,text,phone){const t=S.askTx&&S.askTx.key===key?S.askTx.text:text;
 return `<section class="qr-ask lq-ask1" aria-label="Ask ${esc(name)} for new rates"><div class="qr-askh"><b>Ask ${esc(name)} for new rates</b><button type="button" class="ql-btn sm" data-lq-askclose>Close</button></div>
  <textarea data-lq-asktx="${esc(key)}" rows="${Math.min(20,t.split('\n').length+1)}" aria-label="The message">${esc(t)}</textarea>
  <div class="qr-askb"><button type="button" class="ql-btn ql-main" data-lq-send="wa">WhatsApp${phone?' '+esc(phone):''}</button><button type="button" class="ql-btn" data-lq-send="mail">E-mail</button><button type="button" class="ql-btn" data-lq-send="copy">Copy</button><small>Change the words as you like. Nothing is sent from here.</small></div></section>`}
/** one message for every quotation a supplier should send again */
function askAllText(s,L){if(L.length===1)return askText(L[0]);const c=(L.find(q=>q.contact)||{}).contact,seen=new Set(),W=[];
 for(const q of L)for(const l of (q.lines||[]).filter(l=>l.vehicle)){const k=vehicleKey(l.vehicle).key+'|'+routeKey(l.from,l.to)+'|'+(l.per||'Trip');if(seen.has(k))continue;seen.add(k);W.push(`- ${l.vehicle}${l.from||l.to?`, ${routeLabel(l.from,l.to)}`:''}${l.rate!=null?` (now RM ${money(l.rate)} / ${String(l.per||'trip').toLowerCase()})`:''}`)}
 return [`Hi${c?' '+c:''},`,'',`Our lorry rates from ${s.name} have ended or end soon (${L.map(q=>`${q.ref?'quotation '+q.ref:'your quotation'} ${stateOf(q)==='expired'?'ended':'valid until'} ${dlabel(q.validUntil)}`).join('; ')}). Could you send us your updated rates for:`,
  ...W.slice(0,60),...(W.length>60?[`- and the other ${W.length-60} rates you quoted`]:[]),'','Please include the validity date, toll and waiting charges, payment terms and how many lorries of each you can give.','','Thank you.','BoilerMech Logistics'].join('\n')}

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
 const P=S.plan,LS=planLorries();if(P.vk&&!LS.some(x=>x.key===P.vk))P.vk='';
 const places=[...new Set(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[l.from,l.to])).filter(Boolean))].sort();
 const M=planModel(),use=M.rows.filter(r=>r.use),off=M.rows.filter(r=>!r.use);const fair=use.filter(r=>!r.odd),lo=fair[0];const max=Math.max(...(fair.length?fair:use).map(r=>r.total),1);
 const what=P.vk?`${M.N} × ${esc((LS.find(x=>x.key===P.vk)||{}).name||'lorry')}`:M.W?`${String(P.t).replace(/\.0+$/,'')} t of cargo`:'',way=M.fr||M.to?` from ${esc(P.from||'anywhere')} to ${esc(P.to||'anywhere')}`:'';
 const box=(k,label,more)=>`<label class="ql-f"><span>${label}</span><input data-lq-plan="${k}" value="${esc(P[k])}" autocomplete="off" ${more}></label>`,say=t=>`<section class="ql-list"><div class="ql-none"><span>${t}</span></div></section>`;
 return `<section class="ql-head"><div><h2>Plan a trip</h2><p>What each supplier would charge for a trip on a day, from the rates valid on it.</p></div></section>
 <section class="ql-tools open lq-plan" aria-label="The trip"><div class="ql-fields">${box('from','From','list="lqPlanPlaces" placeholder="Any place"')}${box('to','To','list="lqPlanPlaces" placeholder="Any place"')}
   <label class="ql-f"><span>On</span><input data-lq-plan="date" type="date" value="${esc(P.date||S.today)}"></label>
   <label class="ql-f wide"><span>Lorry</span><select data-lq-plan="vk"><option value="">By the cargo weight</option>${LS.map(x=>`<option value="${esc(x.key)}"${x.key===P.vk?' selected':''}>${esc(x.name)}</option>`).join('')}</select></label>
   ${P.vk?box('n','How many lorries','inputmode="numeric" placeholder="1"'):box('t','Cargo weight (t)','inputmode="decimal" placeholder="e.g. 18"')}<datalist id="lqPlanPlaces">${places.map(v=>`<option value="${esc(v)}"></option>`).join('')}</datalist></div></section>
 ${!what?say('Choose a lorry, or type the cargo weight: the cheapest lorries for it are worked out for each supplier (for 18 t one 20T or two 10T, whichever costs less).')
  :!M.rows.length?say(`No supplier has a rate for ${what}${way}. Try <b>Any place</b>, another lorry, or ask the suppliers for a quotation.`)
  :`<section class="ql-list lq-byrate lq-trips" aria-label="What each supplier would charge"><div class="ql-cap"><span>${use.length?`<b>${UI.count(use.length,'supplier')}</b> can carry ${what}${way} on ${esc(dlabel(M.d))}.${lo&&fair[1]?` ${esc(short(lo.name))} is the cheapest, RM ${money(fair[1].total-lo.total)} less than ${esc(short(fair[1].name))}.`:''}${use.length>fair.length?` ${use.filter(r=>r.odd).map(r=>esc(short(r.name))).join(', ')}: a rate far from the others, a typing slip?`:''}`:`No supplier can carry ${what}${way} on ${esc(dlabel(M.d))}.`}</span></div>
   ${use.length?`<div class="ql-lh"><span></span><span>Supplier</span><span>Lorries</span><span></span><span class="ql-n">RM for the trip</span><span>Availability</span><span>Validity</span><span></span></div>`:''}
   ${use.slice(0,S.planAll||use.length<13?use.length:10).map((r,i)=>planRow(r,i,lo,max)).join('')}
   ${S.planOff||!use.length?off.map(planOffRow).join(''):''}
   ${use.length>12||off.length&&use.length?`<div class="ql-foot">${use.length>12?`<span>${S.planAll?`All ${use.length} suppliers`:`The 10 cheapest of ${use.length} suppliers`}</span><button type="button" class="ql-btn sm" data-lq-planall>${S.planAll?'Show the 10 cheapest':`Show all ${use.length}`}</button>`:''}${off.length&&use.length?`<button type="button" class="ql-link" data-lq-planoff aria-expanded="${!!S.planOff}">${S.planOff?'Leave out':'Show'} ${off.length} that cannot be used for this trip</button>`:''}</div>`:''}</section>`}`}
/** a supplier for the trip: its lorries, what they come to, and how that stands against the cheapest */
function planRow(r,i,lo,max){const best=r===lo,tw=termsWords(r.terms),ph=String(r.q.phone||'').replace(/[^\d+]/g,''),av=[...new Set(r.avail)].filter(a=>a!=='Available'),t=S.plan.vk?0:+String(S.plan.t).replace(',','.')||0,go=`data-lq-open="${esc(r.q.id)}" data-line="${esc(r.parts[0].x.l.id)}"`;
 return `<div class="ql-tr${S.last===r.q.id?' was':''}" data-go ${go}><span class="i">${r.odd?'':i+1}</span><span class="s"><button type="button" class="ql-name" ${go}>${esc(short(r.name))}</button>${tw.length||r.anyRoute?`<small class="b">${[...tw.map(esc),r.anyRoute?'<span class="t-soon">its rate for any route</span>':''].filter(Boolean).join(', ')}</small>`:''}</span>
  <span class="l">${r.parts.map(p=>`<span>${p.n} × ${esc(p.x.name)}</span><small class="b">RM ${money(p.x.rate)}${p.n>1?' each':''}${t&&r.parts.length<2?`, RM ${money(r.total/t)}/t`:''}${(f=>f!=null&&p.n>f?`, <span class="t-soon">${f===p.x.l.units?`they have ${f}`:f?`${f} left of ${p.x.l.units}`:'none left, other jobs use them'}</span>`:'')(leftOf(p.x.q,p.x.l))}</small>`).join('')}</span>
  <span class="x" aria-hidden="true"><i class="${best?'low':''}" style="width:${Math.min(100,Math.max(2,r.total/max*100)).toFixed(1)}%"></i></span>
  <span class="ql-n t"><b>${money(r.total)}</b><small class="b">${r.odd?'<span class="t-end" title="Far from the other rates for this lorry: a typing slip?">check</span>':best?'<span class="t-ok">lowest</span>':lo?`+${Math.round((r.total/lo.total-1)*100)||'<1'}%, RM ${m0(r.total-lo.total)} more`:''}</small></span>
  <span class="w">${av.length?`<span class="${av.includes('Not available')?'t-end':'t-soon'}">${esc(av.join(', '))}</span>`:'Available'}</span>
  <span class="v">${validityPill(r.q)}${ph?`<small class="b"><a class="ql-link" href="tel:${esc(ph)}" title="Call ${esc(r.q.contact||r.name)}">Call ${esc(r.q.phone)}</a></small>`:''}</span>${GO}</div>`}
const planOffRow=r=>{const x=r.parts[0].x,go=`data-lq-open="${esc(r.q.id)}" data-line="${esc(x.l.id)}"`;return `<div class="ql-tr ql-off" data-go ${go}><span class="i"></span><span class="s"><button type="button" class="ql-name" ${go}>${esc(short(r.name))}</button></span><span class="l">${esc(x.name)}</span><span class="why">${esc(r.why)}</span>${GO}</div>`};

/* ───────── Insights: which supplier for which lorry, how far apart, how long the rates last, how they moved ───────── */
const PAL={light:['#2f6fed','#e8590c','#7a1454','#4c5a09','#b3209b','#8490a6','#47158f','#a65a65'],dark:['#6c9bff','#ff8a4c','#e263b1','#70742f','#8b5689','#d8e5fd','#7c59e3','#dbb1b7']};   // 1D19: the same colours as Quote records (--qr-s1…8)
const darkUi=()=>document.documentElement.dataset.theme==='dark';
// 1C79: a supplier keeps its colour everywhere (Compare, Insights): by its place among all suppliers, A to Z
function supColors(names,only){const pal=PAL[darkUi()?'dark':'light'],U=n=>String(n).trim().toUpperCase();const all=[...new Set([...(only?[]:S.quotes.map(q=>U(q.supplier))),...names.map(U)])].sort();
 const m=new Map();for(const n of names){const k=U(n);const i=all.indexOf(k);m.set(k,i<pal.length?pal[i]:darkUi()?'#475569':'#c3ccd8')}return m}
/** 1D20 · the colours of one chart: a supplier keeps its own; one past the last colour takes one that nobody on this chart has */
function chartColors(col,names){const pal=PAL[darkUi()?'dark':'light'],N=[...new Set(names.map(n=>String(n).trim().toUpperCase()))],used=new Set(N.map(n=>col.get(n))),free=pal.filter(c=>!used.has(c)),m=new Map(col);
 for(const n of N)if(!pal.includes(m.get(n))&&free.length)m.set(n,free.shift());return m}
const swatch=(col,name)=>col?`<i style="background:${col.get(String(name).trim().toUpperCase())||'var(--c-line3)'}"></i>`:'';   // only where a chart on the page has the same colours
const median=a=>{const s=[...a].sort((x,y)=>x-y);const n=s.length;return n?(n%2?s[(n-1)/2]:(s[n/2-1]+s[n/2])/2):null};
const pct=v=>{const r=Math.round(v*100);return r===0?'±0%':(r>0?'+':'−')+Math.abs(r)+'%'};
/** every rate there ever was: the quotations kept and, in each, the ones it replaced (a renewal replaces the old one) */
const history=once(Q=>{const out=[],add=(q,h,was,first)=>{const date=h.validFrom||h.quoteDate||first;if(!date)return;for(const l of h.lines||[]){if(l.rate==null||!String(l.vehicle||'').trim())continue;const v=vehicleKey(l.vehicle),rk=routeKey(l.from,l.to),per=l.per||'Trip';
   out.push({q,l,was,date,until:h.validUntil||'',ref:h.ref||'',rate:+l.rate,per,vlabel:v.name,rlabel:routeName(l.from,l.to),k:rk+'#'+v.key+'#'+per,sk:hk(q.supplier)})}};
 for(const q of Q){const H=(q.history||[]).filter(h=>h&&Array.isArray(h.lines)).reverse(),day0=x=>String(x||'').slice(0,10);   // the oldest first
  H.forEach((h,i)=>add(q,h,true,day0(i?H[i-1].replacedAt:q.createdAt)));add(q,q,false,day0(q.replacedAt||q.createdAt))}
 return out});
const historyOf=once(Q=>{const m=new Map();for(const x of history(Q))(m.get(x.k)||m.set(x.k,[]).get(x.k)).push(x);for(const a of m.values())a.sort((x,y)=>x.date.localeCompare(y.date)||y.was-x.was);return m});
/** the rates of one lorry on one route over time, a line a supplier (the chart of Quote records): {chart, note} */
function trendHtml(key,col,wide){const g=cells(S.quotes).get(key),far=new Set(g?g.items.filter(o=>o.odd).map(o=>o.l):[]),m=new Map();let odd=0;
 for(const x of historyOf(S.quotes).get(key)||[]){if(far.has(x.l)){odd++;continue}if(!m.has(x.sk))m.set(x.sk,{name:short(x.q.supplier),full:x.q.supplier,cur:null,pts:[]});const s=m.get(x.sk),st=x.was?'was':stateOf(x.q);
  s.pts.push({d:dayNo(x.date),until:x.until?dayNo(x.until):null,v:x.rate,id:x.q.id,no:x.ref||'quotation',ref:'',was:x.was,st});if(usableState(st)&&(s.cur==null||x.rate<s.cur))s.cur=x.rate}
 const last=s=>s.pts[s.pts.length-1].v,all=[...m.values()].sort((a,b)=>(a.cur==null)-(b.cur==null)||(a.cur??last(a))-(b.cur??last(b))||a.name.localeCompare(b.name)),L=all.slice(0,8).map(s=>({...s,col:col.get(s.full.trim().toUpperCase())||'#8490a6'}));
 if(!L.length)return '<p class="ql-mute">No dated rate for this lorry.</p>';
 const G=UI.prices(L,{today:dayNo(S.today),rm:v=>'RM '+money(v),day:n=>dlabel(new Date(n*864e5).toISOString().slice(0,10)),open:'data-lq-open',wide}),n=G.earlier;
 return `<div class="qr-ph">${G.legend}${G.plot}<p class="qr-ph-note">${all.length>8?`The 8 lowest of ${all.length} suppliers. `:''}${n?`${n} earlier rate${n===1?'':'s'} on the chart. `:'No earlier rates yet: when a quotation is renewed, its old rates stay here. '}${odd?`${odd} rate${odd===1?' is':'s are'} far from the others and not drawn: check ${odd===1?'it':'them'}. `:''}Point at a dot for its rate; click to open it.</p></div>`}
function insightModel(){
 const now=offers();   // the quotations valid today; the route chosen narrows them
 const list=S.route?now.filter(o=>o.rk===S.route):now;const G=groups(list).filter(g=>g.items.some(x=>x.use));
 const sup=new Map();const key=n=>String(n).toUpperCase();
 for(const g of G){const use=g.items.filter(x=>x.use);const med=median(use.map(x=>x.rate));
  for(const o of use){const k=key(o.q.supplier);const s=sup.get(k)||{name:o.q.supplier,lorries:0,wins:0,offs:[],avail:0,lines:0,ends:o.q.validUntil,quotes:new Set()};
   s.lorries++;s.lines++;if(o.l.availability==='Available')s.avail++;if(g.low===o)s.wins++;if(use.length>1&&med&&!o.odd)s.offs.push(o.rate/med-1);
   if(o.q.validUntil<s.ends)s.ends=o.q.validUntil;s.quotes.add(o.q.id);sup.set(k,s)}}
 const sups=[...sup.values()].map(s=>({...s,vs:s.offs.length?s.offs.reduce((a,b)=>a+b,0)/s.offs.length:null}))
  .sort((a,b)=>b.wins-a.wins||(a.vs??0)-(b.vs??0)||b.lorries-a.lorries||a.name.localeCompare(b.name));
 return {G,sups}}

function insightsHtml(){if(!S.quotes.length)return emptyHtml();
 const M=insightModel();
 const routes=routesOf(offers());if(S.route&&!routes.some(r=>r.rk===S.route))S.route='';
 const head=`<section class="ql-head"><div><h2>Insights</h2><p>${M.G.length?`From the rates valid today: <b>${M.sups.length}</b> supplier${M.sups.length===1?'':'s'} on ${S.route?esc((routes.find(r=>r.rk===S.route)||{}).label||'this route'):`<b>${routes.length}</b> route${routes.length===1?'':'s'}`}.`:'No rate is valid today, so there is nothing to compare.'}</p></div>${routes.length>1?`<div class="ql-acts">${UI.field('Route','data-lq-insroute',[['',`Every route (${routes.length})`],...routes.map(r=>[r.rk,`${r.label} (${r.n} rate${r.n===1?'':'s'})`])],S.route,'wide')}</div>`:''}</section>`;
 if(!M.G.length)return head;
 const all=supColors(S.quotes.map(q=>q.supplier)),col=all.size<=PAL.light.length?all:null;   // 1D20: more suppliers than colours: the names say it   // 1C78: the list of findings is gone (asked for) — the cards say it
 const sups=S.insAll||M.sups.length<13?M.sups:M.sups.slice(0,10);
 return `${head}
 <div class="lq-ins">
  <section class="lq-card lq-insc lq-score"><h3 class="lq-ch">Suppliers, side by side</h3>
   <ol class="lq-sups"><li class="h"><span></span><span>Supplier</span><span>Lowest for</span><span title="On average, against the middle price of each lorry it quotes">Price level</span><span>Available</span></li>${sups.map((s,i)=>{const share=s.lines?Math.round(s.avail/s.lines*100):0;const left=dayNo(s.ends)-dayNo(S.today);
    return `<li><span class="lq-rank">${i+1}</span><span class="lq-sname${col?'':' nd'}">${swatch(col,s.name)}<b><button type="button" class="ql-name" data-lq-sup="${esc(hk(s.name))}" title="${esc(s.name)}: its rates and quotations">${esc(short(s.name))}</button></b><small>${s.lorries} rate${s.lorries===1?'':'s'}, ${left<=SOON?`<em class="warn">until ${esc(dlabel(s.ends))}</em>`:`until ${esc(dlabel(s.ends))}`}</small></span>
     <span class="lq-wins" title="The lowest usable rate for ${s.wins} of ${M.G.length}"><span class="lq-meter"><i style="width:${(s.wins/M.G.length*100).toFixed(1)}%"></i></span><small>${s.wins} of ${M.G.length}</small></span>
     <span class="lq-vs ${s.vs==null||Math.round(s.vs*100)===0?'':s.vs<0?'good':'bad'}" title="On average, against the middle price of each lorry it quotes">${s.vs==null?'<small>only one</small>':pct(s.vs)}</span>
     <span class="lq-avail" title="${share}% of its lorries are available"><span class="lq-meter"><i style="width:${share}%"></i></span><small>${share}%</small></span></li>`}).join('')}</ol>${M.sups.length>12?`<div class="lq-tlmore"><span>${S.insAll?`All ${M.sups.length} suppliers`:`The 10 that are the lowest most often, of ${M.sups.length}`}</span><button type="button" class="ql-btn sm" data-lq-insall>${S.insAll?'Show the first 10':`Show all ${M.sups.length}`}</button></div>`:''}</section>
  <section class="lq-card lq-insc lq-wide lq-mxcard"><h3 class="lq-ch">Every lorry, every supplier <small>the lowest rate in green, the dearest in red</small></h3>
   ${matrixHtml(M,col)}</section>
  <section class="lq-card lq-insc lq-tlcard"><h3 class="lq-ch">How long the rates last <small>each quotation, today marked</small></h3>${timelineHtml(col,null,12,hostW()<1080?hostW()-240:hostW()*.5-240)}</section>
  <section class="lq-card lq-insc lq-wide lq-trcard"><div class="lq-chh"><h3 class="lq-ch">How the rates moved <small>every quotation of the lorry, expired ones too</small></h3>
   ${UI.field('Lorry and route','data-lq-trend',trendKeys().map(t=>[t.k,t.label]),S.trend,'wide')}</div>
   ${trendHtml(S.trend,chartColors(all,(historyOf(S.quotes).get(S.trend)||[]).map(x=>x.q.supplier)),hostW()>=1000)}</section>
 </div>`}
/* 1D19 · a column a supplier: as many as can be read, the others a page further (nothing is read sideways) */
function colPage(sups,wide){const W=(S.host&&S.host.clientWidth)||1200;if(W<640)return {sups,pager:''};
 const fit=Math.max(3,Math.floor((W-wide)/94)),pages=Math.ceil(sups.length/fit);if(pages<2)return {sups,pager:''};
 const at=Math.min(pages-1,S.colAt||0),from=Math.min(at*fit,sups.length-fit);S.colAt=at;
 return {sups:sups.slice(from,from+fit),pager:`<div class="lq-pager"><span><b>${from+1} to ${from+fit}</b> of ${sups.length} suppliers</span><button type="button" class="lq-btn sm" data-lq-cols="-1" ${at?'':'disabled'}>Previous</button><button type="button" class="lq-btn sm" data-lq-cols="1" ${at<pages-1?'':'disabled'}>Next</button></div>`}}
function matrixHtml(M,col){const PG=colPage(M.sups,310),sups=PG.sups;
 const order=[...lorryMap(S.quotes).keys()],G=M.G.slice().sort((a,b)=>order.indexOf(a.vk)-order.indexOf(b.vk)||a.rlabel.localeCompare(b.rlabel)),PR=UI.pageOf(G,S.mxAt,12);S.mxAt=PR.at;
 const rows=PR.rows.map(g=>{const by=new Map();for(const o of g.items)if(o.use){const k=o.q.supplier.toUpperCase();if(!by.has(k)||by.get(k).rate>o.rate)by.set(k,o)}
  const fair=[...by.values()].filter(o=>!o.odd),vals=(fair.length?fair:[...by.values()]).map(o=>o.rate);const lo=Math.min(...vals),hi=Math.max(...vals);   // 1C79: a rate marked "Check" sets neither end
  return `<tr><th scope="row"><b><button type="button" class="ql-name" data-lq-route="${esc(g.rk)}" data-vk="${esc(g.vk)}" data-per="${esc(g.per)}" title="Every supplier for this lorry on this route">${esc(g.label)}</button></b><small>${g.rk.startsWith('* → *')?'any route':esc(g.rlabel)}, per ${esc(g.per.toLowerCase())}${by.size>5?`<span class="lq-only5">, the 5 lowest of ${by.size}</span>`:''}</small></th>${sups.map(s=>{const o=by.get(s.name.toUpperCase());if(!o)return '<td class="none">—</td>';const nth=[...by.values()].filter(x=>x.rate<o.rate).length;
   const t=o.odd?(o.odd==='high'?1:0):hi>lo?(o.rate-lo)/(hi-lo):0;const cls=o.odd?'odd':o.rate===lo&&vals.length>1?'low':o.rate===hi&&vals.length>1?'high':'';
   return `<td class="${cls}" style="--t:${t.toFixed(3)};order:${nth}" data-sup="${esc(short(s.name))}"${nth>4?' data-far':''} title="${esc(s.name)} · ${esc(g.label)}: RM ${money(o.rate)} per ${esc(g.per.toLowerCase())}${vals.length>1&&o.rate>lo?` (${pct(o.rate/lo-1)} above the lowest)`:''} · ${esc(o.l.availability)}${o.odd?` · far ${o.odd==='high'?'above':'below'} the other rates — check the quotation`:''}"><button type="button" data-lq-open="${esc(o.q.id)}" data-line="${esc(o.l.id)}">${money(o.rate)}${o.l.availability!=='Available'?`<i class="lq-dot ${AV_CLS[o.l.availability]}"></i>`:''}</button></td>`}).join('')}</tr>`}).join('');
 return `${PG.pager}<div class="lq-mxwrap"><table class="lq-mx"><thead><tr><th scope="col">Lorry</th>${sups.map(s=>`<th scope="col" title="${esc(s.name)}">${swatch(col,s.name)}${esc(short(s.name))}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>${UI.pager(M.G.length,PR.at,12,'data-lq-mxat','lorry on a route','lorries on routes')}`}
const TL_MAX=8;   // 1D19: a long timeline shows the quotations that end next, then "Show all"
/** the validity of some quotations, one a line: who, until when and how long, and beside it the bar (px: how wide the bars are) */
function timelineHtml(col,list,most,px){const MAX=most||TL_MAX;let qs=(list||S.quotes).filter(q=>q.validUntil).sort((a,b)=>String(a.supplier).localeCompare(b.supplier)||String(a.validUntil).localeCompare(b.validUntil));
 const every=qs.length;if(every>MAX+2&&!S.tlAll)qs=[...qs].sort((a,b)=>(stateOf(a)==='expired')-(stateOf(b)==='expired')||String(a.validUntil).localeCompare(b.validUntil)).slice(0,MAX);
 if(!qs.length)return '';const t=dayNo(S.today);const start=q=>dayNo(q.validFrom||q.quoteDate||localDay(q.createdAt))??dayNo(q.validUntil)-30;
 let lo=Math.min(t-30,...qs.map(start)),hi=Math.max(t+30,...qs.map(q=>dayNo(q.validUntil)));lo=Math.max(lo,t-400);hi=Math.min(hi,t+500);const span=Math.max(1,hi-lo);
 const x=d=>Math.max(0,Math.min(100,(d-lo)/span*100)),every1=[1,2,3,4,6,12].find(n=>span/30.4/n<=(px||600)/52)||12;   // as many months as can be read side by side
 const months=[];{const d=new Date(lo*864e5);d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+1);while(d.getTime()/864e5<=hi){const at=x(d.getTime()/864e5),mo=d.getUTCMonth();if(mo%every1===0&&at>2&&at<98)months.push({x:at,l:MON[mo]+(mo===0?' '+d.getUTCFullYear():'')});d.setUTCMonth(mo+1)}}
 return `<div class="lq-tl"><div class="lq-tlaxis"><span></span><div>${months.map(m=>`<i style="left:${m.x}%">${m.l}</i>`).join('')}</div></div>
  ${qs.map(q=>{const st=stateOf(q),a=x(start(q)),b=x(dayNo(q.validUntil)),say=st==='expired'?`ended ${dlabel(q.validUntil)}`:st==='future'?`from ${dlabel(q.validFrom)} to ${dlabel(q.validUntil)}`:`until ${dlabel(q.validUntil)}, ${leftWords(daysTo(q))}`;
   return `<div class="lq-tlrow ${st}"><span class="lq-tlname${col?'':' nd'}">${swatch(col,q.supplier)}<b>${esc(short(q.supplier))}</b><small class="t-${{soon:'soon',future:'later',expired:'end'}[st]||'none'}">${say}</small></span>
    <div class="lq-tltrack"><button type="button" class="lq-tlbar" data-lq-open="${esc(q.id)}" style="left:${a.toFixed(2)}%;width:${Math.max(.8,b-a).toFixed(2)}%" title="${esc(q.supplier)}${q.ref?', '+esc(q.ref):''}: ${esc(dlabel(q.validFrom||q.quoteDate))} to ${esc(dlabel(q.validUntil))}" aria-label="${esc(q.supplier)}, ${say}: open the quotation"></button>
     <span class="lq-tltoday" style="left:${x(t)}%"></span></div></div>`}).join('')}
  <div class="lq-tlfoot"><span></span><div><span class="lq-tltag" style="left:${Math.max(5,Math.min(95,x(t)))}%">Today</span></div></div>
  ${every>MAX+2?`<div class="lq-tlmore"><span>${S.tlAll?`All ${every} quotations, supplier by supplier`:`The ${qs.length} that end next, of ${every} quotations`}</span><button type="button" class="ql-btn sm" data-lq-tlall>${S.tlAll?`Show the ${MAX} that end next`:`Show all ${every}`}</button></div>`:''}</div>`}
function trendKeys(){const L=[...historyOf(S.quotes)].map(([k,a])=>({k,n:a.length,label:`${a[a.length-1].vlabel}, ${a[a.length-1].rlabel==='Any route'?'any route':a[a.length-1].rlabel}, ${unitName(a[0].per)}`})).sort((a,b)=>b.n-a.n||a.label.localeCompare(b.label));
 if(!L.some(t=>t.k===S.trend))S.trend=L[0]?L[0].k:'';return L}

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
  return {got,ai,file}}
const lineSig=l=>['vehicle','from','to','rate','per','units','availability','availNote','note'].map(k=>String(l[k]??'').trim()).join('|');
/** 1D19 · what was read goes into the form. A second file read into the same form first takes away what the first one gave
 *  and nobody changed (its lorries stayed beside the new ones, under the first haulier's name) */
function fillEd(E,name,r){const {got,ai}=r,D=E.d;
 if(E.read){for(const [k,x] of Object.entries(E.read.one))if(String(D[k]||'')===String(x.now||''))D[k]=x.was;for(const [k,x] of Object.entries(E.read.terms))if(String(D.terms[k]||'')===String(x.now||''))D.terms[k]=x.was;
  D.lines=D.lines.filter(l=>!E.read.lines.has(lineSig(l)));D.routes=D.routes.filter(r=>!E.read.routes.has(r.k)||D.lines.some(l=>l.g===r.k&&lineFilled(l)))}
 const one={},terms={},put=(o,b,k,v)=>{o[k]={was:b[k],now:v};b[k]=v};
 if(got.quoteDate&&(!D.quoteDate||D.quoteDate===(S.today||localDay(new Date().toISOString()))&&!E.id))put(one,D,'quoteDate',got.quoteDate);   // today was only the default
 for(const k of ['supplier','ref','quoteDate','validUntil','contact','phone'])if(!String(D[k]||'').trim()&&got[k])put(one,D,k,String(got[k]).slice(0,k==='supplier'?80:60));
 if(D.terms.toll==='Not stated'&&got.terms.toll!=='Not stated')put(terms,D.terms,'toll',got.terms.toll);for(const k of ['waitFree','waitRate','payDays'])if(!D.terms[k]&&got.terms[k])put(terms,D.terms,k,got.terms[k]);
 const typed=D.lines.filter(lineFilled),add=got.lines.slice(0,MAXL-typed.length),was=new Set(D.routes.map(r=>r.k));
 // the route typed on top is the route of what is read without one; the empty one on top gives way to the ones read
 if(D.routes.length===1){const r=D.routes[0],own=word(r.from)||word(r.to);if(own)for(const l of add){if(!word(l.from)&&!word(l.to))l.g=r.k}else if(!typed.length&&add.length){D.routes=[];was.clear()}}
 D.lines=typed.concat(add);arrange(D);if(D.routes.length===1&&D.lines.some(lineFilled))D.lines.push({...blankLine(),g:D.routes[0].k});
 D.source={name,ai};E.file=r.file||null;E.fromFile={name,n:got.lines.length,ai};E.read={one,terms,lines:new Set(add.map(lineSig)),routes:new Set(D.routes.map(r=>r.k).filter(k=>!was.has(k)))};E.dirty=true}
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
async function fqNext(){const Q=S.fq;if(!Q)return;Q.i++;const it=Q.items[Q.i];if(!it){const ids=Q.items.map(x=>x.id).filter(Boolean),n=Q.items.filter(x=>x.st==='saved').length;S.fq=null;S.ed=null;
  if(ids.length){Object.assign(S,{view:'all',show:'all',q:'',way:'',place:'',vk:'',at:0,marks:new Set(ids),last:ids[ids.length-1]});S.sorts.all='newest';put({p:'list'});NAV.swap({p:'list'})}   // 1D20: the list, with the ones just saved marked
  draw();if(ids.length)toTop();toast(n?`${n} quotation${n===1?'':'s'} saved${n<Q.items.length?`, ${Q.items.length-n} not saved`:''}`:'No quotation was saved');return}
 it.st='on';openEditor(null);const E=S.ed;if(!it.got&&!it.err){E.reading=`Reading ${it.name}…`;it.say=m=>{if(S.ed===E){E.reading=m;draw()}}}draw();
 await fqRead(it);it.say=null;if(S.ed!==E)return;readForm();E.reading='';if(it.got)fillEd(E,it.name,it.got);else S.edErr=`${it.name}: ${it.err}. Type it in, or skip it.`;
 if(Q.items.length===1)S.fq=null;draw();focusEd();fqAhead()}
function fqDone(st){const Q=S.fq;if(!Q)return;Q.items[Q.i].st=st;if(st==='saved')Q.items[Q.i].id=S.last;S.ed=null;S.edErr='';S.armClose=false;return fqNext()}
const MAXL=80;

/* ───────── the form ───────── */
const blankLine=()=>({id:'',vehicle:'',from:'',to:'',rate:'',per:'Trip',units:'',availability:'Available',availNote:'',note:''});
/* 1D28 · a haulier quotes a route and then the price of each lorry on it: From and To stand once, on top; under them a line is
   a lorry and its price. A quotation with more routes has a block for each. In the form a line knows its route by l.g (the k of
   d.routes); what is saved is as before: every line with its own from and to */
let rkN=0;
const word=v=>String(v??'').replace(/\s+/g,' ').trim();
const lineFilled=l=>['vehicle','rate','units','availNote','note'].some(k=>word(l[k]));
/** every line under its route, the routes in the order they came, no route without a line to type in */
function arrange(D){const R=D.routes=D.routes||[];
 for(const l of D.lines){if(l.g&&R.some(r=>r.k===l.g))continue;const f=word(l.from),t=word(l.to);
  let r=!f&&!t&&!lineFilled(l)?R[R.length-1]:R.find(r=>word(r.from)===f&&word(r.to)===t);
  if(!r){r={k:++rkN,from:f,to:t};R.push(r)}l.g=r.k}
 if(!R.length)R.push({k:++rkN,from:'',to:''});
 for(const r of R)if(!D.lines.some(l=>l.g===r.k))D.lines.push({...blankLine(),g:r.k});
 D.lines=R.flatMap(r=>D.lines.filter(l=>l.g===r.k));routesIn(D);return D}
/** the from and to of its route into every line (an empty line has none: it is not saved) */
function routesIn(D){const m=new Map((D.routes||[]).map(r=>[r.k,r]));for(const l of D.lines){const r=m.get(l.g);if(!r)continue;const on=lineFilled(l);l.from=on?word(r.from):'';l.to=on?word(r.to):''}}
const routeWords=r=>{const f=word(r&&r.from),t=word(r&&r.to);return f&&t?`${f} → ${t}`:f?`from ${f}`:t?`to ${t}`:'any route'};
/** valid for n months from a date: the day before the same date n months later (14 Dec + 1 month → 13 Jan) */
function addMonths(iso,n){const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(iso||S.today||'');if(!m)return '';const y=+m[1],mo=+m[2]-1+n,d=+m[3];
 const last=new Date(Date.UTC(y,mo+1,0)).getUTCDate();const t=new Date(Date.UTC(y,mo,Math.min(d,last)));t.setUTCDate(t.getUTCDate()-1);return t.toISOString().slice(0,10)}
function openEditor(q,mode){if(!canEdit())return;
 const base=q?JSON.parse(JSON.stringify(q)):{supplier:'',ref:'',quoteDate:S.today,validFrom:'',validUntil:'',contact:'',phone:'',notes:'',lines:[]};
 if(mode==='renew'){base.id=null;base.stamp=null;base.quoteDate=S.today;base.validFrom=S.today;base.validUntil='';base.ref=''}
 else base.stamp=q?q.updatedAt:null;
 base.lines=(base.lines||[]).map(l=>({...blankLine(),...l,rate:l.rate==null?'':String(l.rate),units:l.units==null?'':String(l.units)}));
 const tm=base.terms||{};base.terms={toll:tm.toll||'Not stated',waitFree:tm.waitFree==null?'':String(tm.waitFree),waitRate:tm.waitRate==null?'':String(tm.waitRate),payDays:tm.payDays==null?'':String(tm.payDays)};
 if(!q)while(base.lines.length<3)base.lines.push(blankLine());
 arrange(base);if(q&&base.routes.length===1)base.lines.push({...blankLine(),g:base.routes[0].k});   // one empty line to type the next lorry
 S.ed={mode:mode||(q?'edit':'new'),renewOf:mode==='renew'&&q?q.id:null,id:mode==='renew'?null:(q?q.id:null),from:q?q.supplier:'',d:base,dirty:false};S.edErr='';S.armClose=false;draw();
 requestAnimationFrame(()=>{const f=S.host.querySelector(mode==='renew'?'.lq-form [name=validUntil]':'.lq-form [name=supplier]');if(f){f.focus();if(f.select)f.select()}})}
/** 1D25 · under a line of the form: how many of its lorries the jobs use */
function lineUse(id,l){const n=parseInt(l.units,10),h=useOf({id},l)?unitsHtml({id},{...l,units:Number.isFinite(n)?n:null}):'';return h?`<p class="lq-luse">${h}</p>`:''}
/** From and To of a route: the first one stands on top of the form, the others on top of their lorries */
function ftBoxes(r,n){return [['from','From','e.g. Port Klang'],['to','To','e.g. Ipoh']].map(([k,t,ph])=>`<label class="w2 ft"><span class="lq-lab">${t}${n?` (route ${n})`:''}</span><input data-rf="${k}" data-r="${r.k}" value="${esc(r[k])}" list="lqPlaces" maxlength="80" placeholder="${ph}, empty = any place"></label>`).join('')}
/** the lorries of a route: a line is a lorry, its rate, per what, how many, whether it can be had, and the notes */
function routeHtml(E,r,n){const d=E.d,many=d.routes.length>1,L=d.lines.map((l,i)=>[l,i]).filter(([l])=>l.g===r.k);
 return `<section class="lq-rt${n?' next':''}" data-rt="${r.k}">
   <div class="lq-lhead"><h3>${many?`Route ${n+1}`:'Lorries and rates'}</h3><small data-lq-rw="${r.k}">${esc(routeWords(r))}</small>${n?`<button type="button" class="lq-btn lq-sm" data-lq-rmroute="${r.k}">Remove this route</button>`:''}</div>
   ${n?`<div class="lq-fgrid">${ftBoxes(r,0)}</div>`:''}
   <div class="lq-lines" role="group" aria-label="${esc(many?`Lorries and rates, route ${n+1}`:'Lorries and rates')}">
    <div class="lq-lrow lq-lth" aria-hidden="true"><span>Lorry <em>*</em></span><span class="r">Rate (RM) <em>*</em></span><span>Per</span><span class="r" title="How many lorries of this kind the supplier can give">Lorries</span><span>Availability</span><span>Availability note</span><span>Note</span><span></span></div>
    ${L.map(([l,i],x)=>{const at=`${many?`route ${n+1}, `:''}line ${x+1}`;return `<div class="lq-lrow" data-i="${i}">
     <input data-f="vehicle" value="${esc(l.vehicle)}" list="lqVeh" maxlength="60" placeholder="e.g. 10T lorry" aria-label="Lorry, ${at}">
     <input data-f="rate" value="${esc(l.rate)}" inputmode="decimal" class="r" placeholder="Rate (RM)" aria-label="Rate in RM, ${at}">
     <select data-f="per" aria-label="Per, ${at}">${PER.map(p=>`<option${p===l.per?' selected':''}>${p}</option>`).join('')}</select>
     <input data-f="units" value="${esc(l.units)}" inputmode="numeric" class="r" placeholder="Lorries" aria-label="How many lorries, ${at}" title="How many lorries of this kind they can give">
     <select data-f="availability" class="av ${AV_CLS[l.availability]||'ok'}" aria-label="Availability, ${at}">${AVAIL.map(([k,t,h])=>`<option value="${k}"${k===l.availability?' selected':''} title="${h}">${t}</option>`).join('')}</select>
     <input data-f="availNote" value="${esc(l.availNote)}" maxlength="80" placeholder="Availability note" aria-label="Availability note, ${at}">
     <input data-f="note" value="${esc(l.note)}" maxlength="160" placeholder="Note" aria-label="Note, ${at}">
     <button type="button" class="lq-ibtn sm" data-lq-rmline="${i}" title="Remove this line" aria-label="Remove ${at}">${ICON.x}</button>${E.id?lineUse(E.id,l):''}</div>`}).join('')}
   </div>
   <button type="button" class="lq-btn lq-addline" data-lq-addline="${r.k}">${ICON.plus}<span>Add a lorry</span></button></section>`}
function editorHtml(){const E=S.ed;if(!E)return '';const d=E.d;
 const vehicles=[...new Set([...(window.BMLorry?window.BMLorry.PRESETS.flatMap(g=>g.items):[]),...S.quotes.flatMap(q=>(q.lines||[]).map(l=>l.vehicle))])];
 const places=[...new Set(S.quotes.flatMap(q=>(q.lines||[]).flatMap(l=>[l.from,l.to])).filter(Boolean))].sort();
 const sups=[...new Set([...S.quotes.map(q=>q.supplier),...S.suppliers])].sort((a,b)=>a.localeCompare(b));
 const title=E.mode==='renew'?`Renew ${esc(E.from)}`:E.mode==='edit'?`Edit ${esc(E.from)}`:'New lorry quotation';
 return `<div class="lq-modal" role="dialog" aria-modal="true" aria-labelledby="lqEdT"><form class="lq-form" novalidate autocomplete="off"${S.saving?' inert':''}>
  <header><div><span class="lq-eyebrow">${E.mode==='renew'?'The same rates, a new validity':'Lorry quote'}</span><h2 id="lqEdT">${title}</h2></div>
   <span class="lq-fhacts"><label class="lq-btn lq-sm" title="Read the supplier's quotation (Excel, PDF or a scan) into this form"><input type="file" class="lq-file" data-lq-import accept=".pdf,.xlsx,.xls,.xlsm,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff">${ICON.up}<span>Read a file</span></label><button type="button" class="lq-ibtn" data-lq-close aria-label="Close">${ICON.x}</button></span></header>
  <div class="lq-fbody">
   <div class="lq-fqbox">${fqHtml()}</div>${E.reading?`<p class="lq-reading" role="status"><span class="lq-spin" aria-hidden="true"></span>${esc(E.reading)}</p>`:''}
   ${E.fromFile&&!E.reading?`<p class="lq-fromfile" role="status"><b>Read from ${esc(E.fromFile.name)}</b>${E.fromFile.n?` — ${E.fromFile.n} lorr${E.fromFile.n===1?'y':'ies'} found${E.fromFile.ai?' (read by AI)':''}. Check each line and its From and To, then save.`:' — no lorry rate found in it. Type them in below.'}</p>`:''}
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
    ${ftBoxes(d.routes[0],d.routes.length>1?1:0)}
   </div>
   <fieldset class="lq-terms"><legend>Terms — what the rate leaves out <small>they change the real cost</small></legend>
    <label><span class="lq-lab">Toll &amp; permits</span><select name="terms.toll">${TOLL.map(([k,t])=>`<option value="${k}"${k===d.terms.toll?' selected':''}>${t}</option>`).join('')}</select></label>
    <label><span class="lq-lab">Free waiting (hours)</span><input name="terms.waitFree" value="${esc(d.terms.waitFree)}" inputmode="decimal" placeholder="e.g. 2"></label>
    <label><span class="lq-lab">Waiting after that (RM / hour)</span><input name="terms.waitRate" value="${esc(d.terms.waitRate)}" inputmode="decimal" placeholder="e.g. 50"></label>
    <label><span class="lq-lab">Payment (days)</span><input name="terms.payDays" value="${esc(d.terms.payDays)}" inputmode="numeric" placeholder="e.g. 30"></label>
   </fieldset>
   ${d.routes.map((r,n)=>routeHtml(E,r,n)).join('')}
   <button type="button" class="lq-btn lq-addroute" data-lq-addroute title="The same supplier quotes another From and To">${ICON.plus}<span>Another route</span></button>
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
 if(t.dataset.rf){const o=E.d.routes.find(x=>x.k===+t.dataset.r);if(o){o[t.dataset.rf]=t.value;const w=S.host.querySelector(`[data-lq-rw="${o.k}"]`);if(w)w.textContent=routeWords(o)}return}
 const r=t.closest('.lq-lrow[data-i]');if(r&&t.dataset.f){const l=E.d.lines[+r.dataset.i];if(l)l[t.dataset.f]=t.value}}
function readForm(){const f=S.host.querySelector('.lq-form');const E=S.ed;if(!f||!E)return;
 for(const k of ['supplier','ref','quoteDate','validFrom','validUntil','contact','phone','notes']){const el=f.elements[k];if(el)E.d[k]=el.value}
 for(const k of ['toll','waitFree','waitRate','payDays']){const el=f.elements['terms.'+k];if(el)E.d.terms[k]=el.value}
 f.querySelectorAll('.lq-lrow[data-i]').forEach(r=>{const l=E.d.lines[+r.dataset.i];if(!l)return;r.querySelectorAll('[data-f]').forEach(x=>{l[x.dataset.f]=x.value})});
 f.querySelectorAll('[data-rf]').forEach(x=>{const o=E.d.routes.find(r=>r.k===+x.dataset.r);if(o)o[x.dataset.rf]=x.value});routesIn(E.d)}
/* 1D41 · the haulier's own file, one click away, as in Quote records */
const API_DOC='/api/quote-records/files/lorry/';
function docHtml(q){const F=q.files||[],one=F[0];if(!one)return canEdit()?`<label class="ql-btn lq-docadd" title="Keep the haulier’s file with this quotation"><input type="file" data-lq-doc="${esc(q.id)}" accept=".pdf,.xlsx,.xls,.msg,.eml,.png,.jpg,.jpeg,.webp,.tif,.tiff">${S.docBusy===q.id?'Keeping the file…':'Add the document'}</label>`:'';
 return `<a class="ql-btn" href="${API_DOC}${esc(q.id)}/${one.sha}" target="_blank" rel="noopener" title="${esc(one.name)}, kept ${esc(dlabel(localDay(one.at)))}">View document</a>`}
const oldDocs=q=>(q.files||[]).slice(1).map(f=>`<a class="ql-link" href="${API_DOC}${esc(q.id)}/${f.sha}" target="_blank" rel="noopener">${esc(f.name)}</a>`).join(', ');
async function keepDoc(q,file){if(!file||!q)return false;
 try{const r=await fetch(API_DOC+q.id,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name),'X-BM-CSRF':window.BM_CSRF||''},body:await file.arrayBuffer()});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||'the server did not take it');q.files=d.files;return true}
 catch(e){toast(`The quotation is saved. Its file could not be kept: ${e.message}. Open it and add the document again`);return false}}
const putQuote=q=>{if(!q.files){const was=S.quotes.find(x=>x.id===q.id);q.files=(was&&was.files)||[]}S.quotes=S.quotes.some(x=>x.id===q.id)?S.quotes.map(x=>x.id===q.id?q:x):[q,...S.quotes];return q};
async function save(){const E=S.ed;if(!E||S.saving||E.reading)return;readForm();
 const d=E.d;const local=!String(d.supplier).trim()?'Who quoted? Write the supplier':!d.validUntil?'Valid until is needed — when do these rates end?':!d.lines.some(l=>String(l.vehicle).trim()&&String(l.rate).trim())?'Add at least one lorry and its rate':'';
 const bare=local?null:d.routes.find((r,n)=>n&&(word(r.from)||word(r.to))&&!d.lines.some(l=>l.g===r.k&&lineFilled(l)));   // a second route typed and no lorry on it
 if(bare){S.edErr=`Route ${d.routes.indexOf(bare)+1} (${routeWords(bare)}) has no lorry yet. Add its lorry and rate, or remove the route`;draw();S.host.querySelector(`[data-rt="${bare.k}"] [data-f=vehicle]`)?.focus();return}
 if(local){S.edErr=local;draw();const k=!String(d.supplier).trim()?'supplier':!d.validUntil?'validUntil':'';const el=k?S.host.querySelector(`.lq-form [name=${k}]`):S.host.querySelector('.lq-lrow[data-i] [data-f=vehicle]');el&&el.focus();return}
 const body={...d,routes:undefined,lines:d.lines.map(({id,vehicle,from,to,rate,per,units,availability,availNote,note})=>({id,vehicle,from,to,rate,per,units,availability,availNote,note}))};
 // 1C85: a new (or renewed) quotation of a haulier that already has one → replace it with a reason, or keep both
 if(!E.id&&!S.keepBoth){const c=lqConflicts(d);const ro=E.renewOf&&S.quotes.find(x=>x.id===E.renewOf);if(ro&&!c.includes(ro))c.unshift(ro);if(c.length){const pre=E.mode==='renew'?c.find(x=>x.id===E.renewOf)||c[0]:c[0];S.rep={cands:c,x:pre,body,reason:'',busy:false};lqRepPaint();return}}
 // 1D25: an edit saved over the quotation: what changes, and why (asked)
 if(E.id&&!E.sure){const x=S.quotes.find(q=>q.id===E.id);if(x&&lqEdits(x,body).any){S.rep={edit:true,cands:[x],x,body,reason:E.reason||'',busy:false};lqRepPaint();return}}
 S.keepBoth=false;E.sure=false;
 S.saving=true;S.edErr='';draw();
 if(!E.id&&!E.newId&&window.BMSession)E.newId=BMSession.id();   // 1D21: sent again after a lost answer it is the same quotation
 try{const r=E.id?await call('/'+E.id,{json:{quote:body,reason:E.reason||''}}):await call('',{json:{quote:{...body,newId:E.newId}}});
  const q=putQuote(r.quote);if(E.file&&await keepDoc(q,E.file))E.file=null;
  if(S.fq&&S.ed===E){S.saving=false;S.last=q.id;return fqDone('saved')}   // 1D19: the next file chosen
  S.ed=null;S.saving=false;toast(E.mode==='edit'?`${q.supplier}: saved`:`${q.supplier}: quotation saved, valid until ${dlabel(q.validUntil)}`);openQuote(q.id)}
 catch(e){S.saving=false;S.edErr=e.message;if(e.status===409){try{const fresh=(await call('/'+E.id)).quote;E.d.stamp=fresh.updatedAt;putQuote(fresh)}catch(_){}}draw();
  const m=/^Line (\d+)/.exec(e.message),k=/how many/.test(e.message)?'units':/amount/.test(e.message)?'rate':'vehicle',l=m&&d.lines[+m[1]-1];if(l){S.edErr=e.message.replace(/^Line \d+/,word(l.vehicle)||'A line without a lorry'+(word(l.rate)?` (RM ${word(l.rate)})`:''));draw()}
  const at=m?S.host.querySelector(`.lq-lrow[data-i="${+m[1]-1}"] [data-f=${k}]`):null;
  (at||S.host.querySelector(/Valid/.test(e.message)?'.lq-form [name=validUntil]':/supplier/i.test(e.message)?'.lq-form [name=supplier]':'.lq-form button[type=submit]'))?.focus()}}
/* ───────── 1C85 · the same haulier already has a quotation: replace it (rate by rate what went up or down, a reason, the
   managers and the COO are e-mailed) or keep both ───────── */
const supK=v=>String(v||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
function lqConflicts(d,exceptId){const k=supK(d.supplier);if(!k)return [];
 return S.quotes.filter(x=>x.id!==exceptId&&stateOf(x)!=='expired'&&(supK(x.supplier)===k||(k.length>3&&(supK(x.supplier).includes(k)||k.includes(supK(x.supplier))))))}
const lqRoute=l=>[l.from,l.to].filter(Boolean).join(' → ');
/** 1D25 · what an edit changes: the rates (BMQuoteDiff), then everything else: [what, before, after] */
function lqEdits(x,b){const D=window.BMQuoteDiff,L=(b.lines||[]).filter(l=>['vehicle','rate','from','to'].some(k=>String(l[k]??'').trim())),all=D?D.diff(x.lines,L,{type:'vehicle',rate:'rate',unit:'per',route:lqRoute}):[],F=[];
 const s=v=>String(v??'').replace(/\s+/g,' ').trim(),n=v=>{const t=s(v).replace(/,/g,'').replace(/^(RM|MYR)\s*/i,'');return t!==''&&isFinite(t)?String(+t):s(v)},put=(t,a,c)=>{if(a!==c)F.push([t,a,c])};
 for(const [k,t,d] of [['supplier','Supplier'],['ref','Their reference'],['quoteDate','Quotation date',1],['validFrom','Valid from',1],['validUntil','Valid until',1],['contact','Contact person'],['phone','Phone'],['notes','Notes']])put(t,d?dlabel(x[k]):s(x[k]),d?dlabel(b[k]):s(b[k]));
 const A=x.terms||{},B=b.terms||{};put('Toll & permits',A.toll||'Not stated',B.toll||'Not stated');put('Free waiting (hours)',n(A.waitFree),n(B.waitFree));put('Waiting (RM / hour)',n(A.waitRate),n(B.waitRate));put('Payment (days)',n(A.payDays),n(B.payDays));
 for(const c of all){const o=c.j!=null&&x.lines[c.j],w=c.i!=null&&L[c.i];if(!o||!w)continue;const at=`${w.vehicle}${lqRoute(w)?', '+lqRoute(w):''}`;if(s(o.vehicle)!==s(w.vehicle))F.push([at,s(o.vehicle),s(w.vehicle)]);
  put(at+': lorries',n(o.units),n(w.units));put(at+': availability',o.availability||'Available',w.availability||'Available');put(at+': availability note',s(o.availNote),s(w.availNote));put(at+': note',s(o.note),s(w.note))}
 const ch=all.filter(c=>c.dir!=='same');return {ch,F,any:ch.length>0||F.length>0}}
function lqEditHtml(){const R=S.rep,x=R.x,D=window.BMQuoteDiff,{ch,F}=lqEdits(x,R.body),ok=String(R.reason||'').trim().length>=3;
 return `<div class="lq-rbox" role="document"><h2 id="lqRepT">Overwrite ${esc(x.supplier)}'s quotation${x.ref?' '+esc(x.ref):''}?</h2>
  <p class="lq-muted">New jobs take the new figures; a job made before keeps its own. The figures of before are kept with the quotation.</p>
  ${ch.length?`<div class="lq-tablewrap"><table class="lq-table"><thead><tr><th>Lorry</th><th>Route</th><th class="r">Now</th><th class="r">After</th><th class="r">Change</th></tr></thead><tbody>${ch.map(c=>`<tr><td><b>${esc(c.type)}</b><small> / ${esc(String(c.unit||'').toLowerCase())}</small></td><td>${esc(c.route||'any route')}</td><td class="r num">${c.old!=null?money(c.old):'—'}</td><td class="r num">${c.new!=null?money(c.new):'—'}</td><td class="r">${D.cell(c,'MYR')}</td></tr>`).join('')}</tbody></table></div>`:''}
  ${F.length?`<dl class="lq-rwas lq-rfacts">${F.slice(0,40).map(([t,a,b])=>`<div><dt>${esc(t)}</dt><dd><s>${esc(a||'empty')}</s> → <b>${esc(b||'empty')}</b></dd></div>`).join('')}</dl>`:''}
  <label class="lq-rwhy"><span>Why is it changed? <em>*</em></span><textarea data-lq-rwhy rows="2" maxlength="300" placeholder="e.g. Typing mistake in the 10T rate, new price agreed by phone">${esc(R.reason)}</textarea></label>
  <div class="lq-racts"><button type="button" class="lq-btn" data-lq-rep="cancel">Back to the form</button><button type="button" class="lq-btn lq-primary" data-lq-rep="go" ${ok?'':'disabled'}>Overwrite it</button></div></div>`}
function lqRepHtml(){const R=S.rep,x=R.x,D=window.BMQuoteDiff;if(R.edit)return lqEditHtml();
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
   if(a==='go'&&R.edit){const E=S.ed;S.rep=null;lqRepPaint();if(!E||E.id!==R.x.id)return;E.reason=String(R.reason).trim();E.sure=true;save();return}
   if(a==='go'){R.busy=true;lqRepPaint();
    try{const r=await call('/'+R.x.id+'/replace',{json:{quote:R.body,reason:String(R.reason).trim()}});const q=putQuote(r.quote);if(S.ed&&S.ed.file)await keepDoc(q,S.ed.file);
     S.rep=null;lqRepPaint();if(S.fq){S.last=q.id;fqDone('saved');return}S.ed=null;
     const told=(r.told||[]).map(t=>{const ro=String(t.role||'').toLowerCase();return t.name+(ro?' ('+(ro==='coo'?'COO':ro.charAt(0).toUpperCase()+ro.slice(1))+')':'')});
     toast(`${q.supplier}: quotation replaced — the old rates are kept in its history${told.length?' · e-mailed '+told.join(', '):''}`);openQuote(q.id)}
    catch(err){R.busy=false;lqRepPaint();toast(err.message)}}});
  m.addEventListener('input',e=>{if(!S.rep||!e.target.matches('[data-lq-rwhy]'))return;S.rep.reason=e.target.value;const g=m.querySelector('[data-lq-rep=go]');if(g)g.disabled=String(S.rep.reason).trim().length<3});
  m.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();S.rep=null;lqRepPaint()}})}
 m.innerHTML=lqRepHtml();setTimeout(()=>{const t=m.querySelector('[data-lq-rwhy]');if(t&&document.activeElement!==t&&!m.contains(document.activeElement))t.focus()},20)}
/** what the quotation had before each replacement — newest first */
function lqEditedHtml(q){const H=(q.edits||[]).filter(h=>h&&typeof h==='object');if(!H.length)return '';const D=window.BMQuoteDiff;
 return `<details class="lq-hist"><summary>Edited ${H.length} time${H.length===1?'':'s'}, the figures before each edit</summary><ol>${H.map(h=>{const ch=(h.changes||[]).filter(c=>c.dir!=='same');
  return `<li><b>${esc(dlabel(localDay(h.editedAt)))}</b> · ${esc(h.editedBy||'')}${h.reason?` — “${esc(h.reason)}”`:''}<div class="lq-muted">Before: ${esc(h.ref||'no ref')}${h.validUntil?', valid until '+esc(dlabel(h.validUntil)):''}. ${esc((h.lines||[]).slice(0,8).map(l=>`${l.vehicle} ${l.rate!=null?'RM '+money(l.rate):'no rate'}${l.units!=null?', '+UI.count(l.units,'lorry','lorries'):''}`).join('; '))}${(h.lines||[]).length>8?' …':''}</div>
   ${ch.length&&D?`<div class="lq-hch">${ch.slice(0,10).map(c=>`<span><b>${esc(c.type)}</b>${c.route?' <small>'+esc(c.route)+'</small>':''} ${D.cell(c,'MYR')}</span>`).join('')}</div>`:''}</li>`}).join('')}</ol></details>`}
function lqHistHtml(q){const H=(q.history||[]).filter(h=>h&&typeof h==='object');if(!H.length)return lqEditedHtml(q);const D=window.BMQuoteDiff;
 return lqEditedHtml(q)+`<details class="lq-hist"><summary>Replaced ${H.length} time${H.length===1?'':'s'} — earlier quotations</summary><ol>${H.map(h=>{const ch=(h.changes||[]).filter(c=>c.dir!=='same');
  return `<li><b>${esc(dlabel(localDay(h.replacedAt)))}</b> · ${esc(h.replacedBy||'')} — “${esc(h.reason||'')}”<div class="lq-muted">Was: ${esc(h.ref||'no ref')}${h.validUntil?' · valid until '+esc(dlabel(h.validUntil)):''}${h.changeSummary?' · '+esc(h.changeSummary):''}</div>
   ${ch.length&&D?`<div class="lq-hch">${ch.slice(0,10).map(c=>`<span><b>${esc(c.type)}</b>${c.route?' <small>'+esc(c.route)+'</small>':''} ${D.cell(c,'MYR')}</span>`).join('')}</div>`:''}</li>`}).join('')}</ol></details>`}
function closeEditor(force){if(!S.ed)return;readForm();if((S.ed.dirty||S.fq)&&!force){S.armClose=true;draw();S.host.querySelector('[data-lq-keep]')?.focus();return}
 const id=S.ed.id,go=S.leave;S.fq=null;S.ed=null;S.leave=null;S.armClose=false;S.edErr='';draw();if(go)return go();if(id){const b=S.host.querySelector(`[data-lq-edit="${CSS.escape(id)}"]`);b&&b.focus({preventScroll:true})}}

/* ───────── drawing and events ───────── */
let toastT=0;
function toast(msg){const t=S.host&&S.host.querySelector(':scope > .lq-app > .lq-toast');if(!t)return;t.textContent=msg;t.hidden=false;clearTimeout(toastT);toastT=setTimeout(()=>{t.hidden=true},3200)}
function shell(){if(S.host.querySelector(':scope > .lq-app > .lq-view'))return;S.host.innerHTML='<div class="lq-app"><div class="lq-view"></div><div class="lq-toast" role="status" aria-live="polite" hidden></div></div>'}
/** the page shown now; one that is not there any more (a quotation deleted meanwhile) is the list */
function pageHtml(){if(!S.loaded)return listHead()+'<div class="ql-box ql-mute">Loading the lorry quotes…</div>';
 if(S.err)return listHead()+`<div class="ql-box"><p class="lq-bad">${esc(S.err)}</p><p><button type="button" class="ql-btn" data-lq-reload>Try again</button></p></div>`;
 if(S.quotes.length){const r=S.page==='route'&&routeOf(S.rk),s=S.page==='sup'&&supplierMap(S.quotes).get(S.sk),q=S.page==='quote'&&S.quotes.find(x=>x.id===S.cur);
  if(r)return routePage(r);if(s)return supplierPage(s);if(q)return quotePage(q);if(S.page==='plan')return topBar([['Plan a trip']])+planHtml();if(S.page==='insights')return topBar([['Insights']])+insightsHtml()}
 if(S.page){put({p:'list'});NAV.swap({p:'list'})}return listPage()}
function draw(){if(!S.host)return;if(UI.fit)UI.fit(S.host);shell();const a=document.activeElement;
 const keep=a&&S.host.contains(a)?(a.matches('[data-lq-q]')?{sel:'[data-lq-q]',p:a.selectionStart}:a.dataset&&a.dataset.lqPlan?{sel:`[data-lq-plan="${a.dataset.lqPlan}"]`,p:a.type==='date'?null:a.selectionStart}:a.closest('.lq-form')?{form:true,name:a.name,rf:a.dataset.rf,r:a.dataset.r,f:a.dataset.f,i:a.closest('[data-i]')?.dataset.i,p:a.selectionStart,e:a.selectionEnd}:null):null;
 const fb=S.host.querySelector('.lq-fbody');const fscroll=fb?fb.scrollTop:0;
 S.host.querySelector('.lq-view').innerHTML=pageHtml()+editorHtml();
 const nb=S.host.querySelector('.lq-fbody');if(nb)nb.scrollTop=fscroll;if(UI.plots)UI.plots(S.host);
 if(!S.ed)wirePick();
 if(keep){let n=null;if(keep.sel)n=S.host.querySelector(keep.sel);else if(keep.form)n=keep.name?S.host.querySelector(`.lq-form [name="${keep.name}"]`):keep.rf?S.host.querySelector(`.lq-form [data-rf="${keep.rf}"][data-r="${keep.r}"]`):S.host.querySelector(`.lq-lrow[data-i="${keep.i}"] [data-f="${keep.f}"]`);
  if(n){n.focus({preventScroll:true});try{if(keep.p!=null)n.setSelectionRange(keep.p,keep.e??keep.p)}catch(_){}}}
 document.documentElement.classList.toggle('lq-modal-open',!!S.ed)}
/** 1D19 · Export to Excel, what the page shows (1D20): each lorry on each route with the suppliers' rates of today — side by
 *  side, or the three lowest when there are many — then every rate */
async function csv(){const T=window.BMQuoteData;if(!T||S.exporting)return;
 const by=ratesOf(S.quotes),r=S.page==='route'&&routeOf(S.rk),s=S.page==='sup'&&supplierMap(S.quotes).get(S.sk),all=!S.q.trim()&&!S.vk&&!S.way&&!S.place;
 const L=r?[...r.quotes].map(q=>({q,rates:by.get(q).filter(o=>o.rk===r.key)})):s?s.quotes.map(q=>({q,rates:by.get(q)})):narrow(picked(),S.way,S.place);
 const G=[...new Set(L.flatMap(p=>p.rates.map(cellOf)))].filter(g=>bestOf(g).size),at=new Map(routeRows(G.flatMap(g=>g.items)).map((v,i)=>[v.r.key,i])),kinds=[...lorryMap(S.quotes).keys()];
 G.sort((a,b)=>at.get(a.rk)-at.get(b.rk)||kinds.indexOf(a.vk)-kinds.indexOf(b.vk)||PER.indexOf(a.per)-PER.indexOf(b.per));
 const M=supplierMap(S.quotes),sups=[...new Set(G.flatMap(g=>[...bestOf(g).keys()]))].sort((a,b)=>M.get(a).name.localeCompare(M.get(b).name)),many=sups.length>12;
 const head=[{t:'Route',w:34},{t:'Lorry',w:22},{t:'Per',w:9}],row=g=>[g.rlabel,g.label,String(g.per).toLowerCase()];
 const cmp=!G.length?[]:[{name:'Compare',title:'Lorry rates, haulier by haulier',sub:'The rates valid today, in RM',wide:many||sups.length>3,columns:many?[...head,{t:'Suppliers',w:10,k:'num'},...['Lowest','Second','Third'].flatMap(t=>[{t,w:13,k:'money'},{t:'From',w:26}])]:[...head,...sups.map(k=>({t:M.get(k).name,w:18,k:'money'}))],
  rows:G.map(g=>{const b=bestOf(g);if(!many)return [...row(g),...sups.map(k=>{const o=b.get(k);return o?{v:o.rate,low:g.low===o&&b.size>1}:''})];const T3=[...b.values()].sort(byRate).slice(0,3);return [...row(g),b.size,...[0,1,2].flatMap(i=>T3[i]?[{v:T3[i].rate,low:!i&&b.size>1},T3[i].q.supplier]:['',''])]}),note:'In green: the lowest rate of the row. A lorry that is not available now is left out.'}];
 const word={valid:'Valid',soon:'Ends soon',future:'Not valid yet',expired:'Expired'},linesOf=p=>r?(p.q.lines||[]).filter(l=>routeKey(l.from,l.to)===r.key):s||all?p.q.lines||[]:p.rates.map(o=>o.l);
 const sheets=[...cmp,{name:'Rates',title:r?`Lorry quotes, ${r.label}`:s?`Lorry quotes, ${s.name}`:'Lorry quotes',sub:`${L.length} quotation${L.length===1?'':'s'}, every rate`,wide:true,filter:true,columns:[['Supplier',28],['Lorry',22],['From',22],['To',22],['Rate (RM)',13,'money'],['Per',9],['Valid from',13,'date'],['Valid until',13,'date'],['State',13],['Reference',18],['Lorries',9,'num'],['Availability',16],['Availability note',24],['Note',26],['Contact',18],['Phone',16]].map(([t,w,k])=>({t,w,k})),
   rows:L.slice().sort((a,b)=>a.q.supplier.localeCompare(b.q.supplier)).flatMap(p=>linesOf(p).map(l=>[p.q.supplier,l.vehicle,l.from,l.to,l.rate==null?'':l.rate,String(l.per||'').toLowerCase(),p.q.validFrom,p.q.validUntil,word[stateOf(p.q)],p.q.ref,l.units==null?'':l.units,l.availability,l.availNote,l.note,p.q.contact,p.q.phone]))}];
 S.exporting=true;try{await T.excel('Lorry quotes '+(r?r.label+' ':s?short(s.name)+' ':'')+(S.today||''),sheets);toast('The Excel file is in your downloads')}catch(e){toast(e.message)}S.exporting=false}
/** a quotation on its own page, one of its lines marked; ask: with the message for new rates open */
function openQuote(id,line,ask){if(!S.quotes.some(x=>x.id===id))return;const here=S.page==='quote'&&S.cur===id;S.last=id;S.marks=new Set();if(!here){NAV.open({p:'quote',k:id});put({p:'quote',k:id});S.at=0}
 S.ask=ask?id:'';S.flash=line?id+':'+line:'';draw();if(!here)toTop();if(ask)focusAsk();if(!line)return;
 const f=S.host.querySelector('.flash');if(f&&f.getBoundingClientRect().bottom>innerHeight)f.scrollIntoView({block:'center'});setTimeout(()=>{S.flash='';S.host.querySelectorAll('.flash').forEach(x=>x.classList.remove('flash'))},2600)}
/** another lorry on a route: the empty line that is there already, or a new one */
function addLorry(k){readForm();const D=S.ed.d,own=D.lines.filter(l=>l.g===k);if(!own.length||lineFilled(own[own.length-1])){D.lines.push({...blankLine(),g:k});arrange(D);S.ed.dirty=true}draw();
 const rs=S.host.querySelectorAll(`[data-rt="${k}"] .lq-lrow[data-i] [data-f=vehicle]`);rs[rs.length-1]?.focus()}
let qT=0;
function wire(host){if(host._lq)return;host._lq=true;
 host.addEventListener('click',e=>{const t=e.target.closest('a,button,[data-go]');if(!t||t.tagName==='A'||!host.contains(t)||t.disabled)return;
  const d=t.dataset,has=a=>t.hasAttribute('data-lq-'+a),redo=o=>{Object.assign(S,o);S.marks=new Set();draw()},again=a=>S.host.querySelector(a)?.focus({preventScroll:true});
  // 1D20: the list, its pages, and a route, a supplier, a quotation on a page of its own
  if(d.lqPage){S.planAll=S.insAll=false;return openPage({p:d.lqPage})}
  if(has('tolist'))return toList();
  if(has('back'))return back();
  if(d.lqView){keepIt('bm.lq.view',d.lqView);return redo({view:d.lqView,at:0,colAt:0})}
  if(d.lqWay!=null)return redo({way:d.lqWay,place:'',at:0,colAt:0});
  if(d.lqShow)return redo({show:d.lqShow,at:0});
  if(has('showother'))return redo({show:'all',view:'all',at:0});
  if(has('showall'))return redo({show:'all',q:'',way:'',place:'',vk:'',at:0});
  if(d.lqAt!=null){S.at=+d.lqAt;NAV.swap({...pageNow(),at:S.at});draw();const l=S.host.querySelector('.ql-list');if(l&&l.getBoundingClientRect().top<0)l.scrollIntoView({block:'start'});return}
  if(d.lqCols){S.colAt=Math.max(0,(S.colAt||0)+ +d.lqCols);draw();again(`[data-lq-cols="${d.lqCols}"]:not(:disabled)`);return}
  if(d.lqMxat!=null){S.mxAt=+d.lqMxat;return draw()}
  if(d.lqPer){S.per=d.lqPer;S.at=0;S.colAt=0;if(S.page==='route'){S.vkOn='';NAV.swap(pageNow())}draw();again('[data-lq-per][aria-pressed="true"]');return}
  if(d.lqVk!=null)return redo({vk:d.lqVk,at:0,colAt:0});
  if(d.lqVon!=null){S.vkOn=d.lqVon;S.tlAll=false;NAV.swap(pageNow());draw();again('[data-lq-von][aria-selected="true"]');return}
  if(d.lqSortv!=null){S.sortV=d.lqSortv;draw();again(`th [data-lq-sortv="${CSS.escape(d.lqSortv)}"]`);return}
  if(has('moref')){S.moreF=!S.moreF;return draw()}
  if(has('ended')){S.ended=!S.ended;draw();again('[data-lq-ended]');return}
  if(d.lqRoute!=null&&t.tagName!=='SELECT'){if(d.per)S.per=d.per;return openRoute(d.lqRoute,d.vk)}
  if(d.lqAskall){if(S.page==='sup'&&S.sk===d.lqAskall){S.askSup=S.askSup?'':d.lqAskall;S.askTx=null;draw();if(S.askSup)focusAsk();return}return openSup(d.lqAskall,true)}
  if(d.lqSup)return openSup(d.lqSup);
  if(has('plango')){const r=routeOf(S.rk);if(!r)return;Object.assign(S.plan,{from:r.origin==='Anywhere'?'':r.origin,to:r.destination==='Anywhere'?'':r.destination});if(S.vkOn&&planLorries().some(x=>x.key===S.vkOn))S.plan.vk=S.vkOn;S.planAll=false;return openPage({p:'plan'})}
  if(has('planall')){S.planAll=!S.planAll;return draw()}if(has('planoff')){S.planOff=!S.planOff;return draw()}
  if(has('insall')){S.insAll=!S.insAll;return draw()}
  if(has('tlall')){S.tlAll=!S.tlAll;return draw()}   // 1D19
  if(has('new'))return openEditor(null);
  if(has('newsup')){const s=supplierMap(S.quotes).get(S.sk),q=s&&(s.quotes.find(x=>x.phone)||s.quotes[0]);openEditor(null);if(S.ed&&q){Object.assign(S.ed.d,{supplier:s.name,contact:q.contact||'',phone:q.phone||''});draw();again('.lq-form [name=ref]')}return}
  if(d.lqOpen)return openQuote(d.lqOpen,d.line);
  if(t.dataset.lqEdit)return openEditor(S.quotes.find(x=>x.id===t.dataset.lqEdit),'edit');
  if(t.dataset.lqRenew)return openEditor(S.quotes.find(x=>x.id===t.dataset.lqRenew),'renew');
  if(d.lqChart){keepIt(CHART_KEY,d.lqChart);draw();again('[data-lq-chart][aria-pressed="true"]');return}
  if(d.lqAskopen)return openQuote(d.lqAskopen,'',true);
  if(d.lqAsk){S.ask=S.ask===d.lqAsk?'':d.lqAsk;S.askTx=null;draw();if(S.ask)focusAsk();return}
  if(has('askclose')){S.ask='';S.askSup='';return draw()}
  if(d.lqJob){try{if(window.BMNotify&&BMNotify.go)return BMNotify.go('quotation',d.lqJob)}catch(_){}location.href='/quotation_workbench.html#quote='+encodeURIComponent(d.lqJob);return}   // 1D25: the job that uses them
  if(d.lqSend){const ta=S.host.querySelector('[data-lq-asktx]'),q=S.quotes.find(x=>x.id===S.cur),s=supplierMap(S.quotes).get(S.sk),L=q?[q]:s?s.quotes:[],ph=(L.find(x=>x.phone)||{}).phone||'';if(!ta||!window.BMQuoteData)return;   // the words as they were changed, not the ones first written
   window.BMQuoteData.send(d.lqSend,ta.value,{phone:ph,subject:'Updated lorry rates: '+((q||s||{}).supplier||(s||{}).name||'')}).then(ok=>{if(d.lqSend==='copy')toast(ok?'Copied. Paste it in WhatsApp or an e-mail':'It could not be copied: select the words and press Ctrl C')});return}
  if(t.dataset.lqDel){const id=t.dataset.lqDel;if(t.dataset.arm!=='1'){t.dataset.arm='1';t.dataset.armAt=Date.now();t.classList.add('armed');t.innerHTML='Delete — sure?';setTimeout(()=>{if(t.isConnected&&t.dataset.arm==='1')draw()},3500);return}
    if(Date.now()-Number(t.dataset.armAt||0)<600)return;   // 1D21: a double click is not a yes
   call('/'+id+'/delete',{json:{}}).then(()=>{const q=S.quotes.find(x=>x.id===id);S.quotes=S.quotes.filter(x=>x.id!==id);if(S.cur===id)back();else draw();toast(`${q?q.supplier:'The quotation'}: deleted`)}).catch(err=>{toast(err.message);draw()});return}
  if(t.hasAttribute('data-lq-csv'))return csv();
  if(t.hasAttribute('data-lq-reload')){S.loaded=false;draw();return load()}
  // the form
  if(t.hasAttribute('data-lq-close'))return closeEditor(false);
  if(t.hasAttribute('data-lq-fskip'))return fqDone('skipped');
  if(t.hasAttribute('data-lq-discard'))return closeEditor(true);
  if(t.hasAttribute('data-lq-keep')){S.armClose=false;S.leave=null;draw();host.querySelector('.lq-form [name=supplier]')?.focus();return}
  if(d.lqAddline)return addLorry(+d.lqAddline);
  if(has('addroute')){readForm();const D=S.ed.d,r={k:++rkN,from:'',to:''},p=D.routes[D.routes.length-1];if(p&&word(p.from))r.from=word(p.from);   // mostly the same place it leaves from
   D.routes.push(r);D.lines.push({...blankLine(),g:r.k});S.ed.dirty=true;draw();const f=S.host.querySelector(`[data-rt="${r.k}"] [data-rf=${r.from?'to':'from'}]`);f?.focus();f?.closest('.lq-rt').scrollIntoView({block:'nearest'});return}
  if(d.lqRmroute){readForm();const D=S.ed.d,k=+d.lqRmroute;D.routes=D.routes.filter(r=>r.k!==k);D.lines=D.lines.filter(l=>l.g!==k);arrange(D);S.ed.dirty=true;draw();again('[data-lq-addroute]');return}
  if(d.lqRmline!=null){readForm();const D=S.ed.d,i=+d.lqRmline,k=(D.lines[i]||{}).g;D.lines.splice(i,1);arrange(D);S.ed.dirty=true;draw();
   const rs=S.host.querySelectorAll(`[data-rt="${k}"] .lq-lrow[data-i] [data-f=vehicle]`),at=D.lines.slice(0,i).filter(l=>l.g===k).length;(rs[Math.min(at,rs.length-1)])?.focus();return}
  if(t.dataset.lqValid){readForm();const d=S.ed.d;d.validUntil=addMonths(d.validFrom||d.quoteDate||S.today,+t.dataset.lqValid);S.ed.dirty=true;draw();host.querySelector('.lq-form [name=validUntil]')?.focus();return}});
 host.addEventListener('submit',e=>{if(!e.target.closest('.lq-form'))return;e.preventDefault();save()});
 host.addEventListener('input',e=>{const t=e.target;
  if(t.matches('[data-lq-q]')){S.q=t.value;S.at=0;S.colAt=0;clearTimeout(qT);qT=setTimeout(()=>{if(!S.page&&!S.ed)draw()},160);return}
  if(t.matches('[data-lq-asktx]')){S.askTx={key:t.dataset.lqAsktx,text:t.value};return}
  if(t.dataset&&t.dataset.lqPlan&&t.tagName==='INPUT'&&t.type!=='date'){S.plan[t.dataset.lqPlan]=t.value;clearTimeout(qT);qT=setTimeout(draw,200);return}
  if(t.closest('.lq-form')){if(S.ed){S.ed.dirty=true;keep(t)}if(t.dataset.f==='units'){const r=t.closest('.lq-lrow'),u=r.querySelector('.lq-luse'),l=S.ed.d.lines[+r.dataset.i];if(u&&l)u.innerHTML=lineUse(S.ed.id,l).replace(/^<p[^>]*>|<\/p>$/g,'')}
   if(t.dataset.f==='rate'){const ok=!t.value.trim()||/^(RM|MYR)?\s*[\d,]*\.?\d*$/i.test(t.value.trim());t.classList.toggle('bad',!ok)}}});
 host.addEventListener('change',e=>{const t=e.target;
  if(t.dataset.lqDoc){const q=S.quotes.find(x=>x.id===t.dataset.lqDoc),f=t.files[0];t.value='';if(!q||!f||S.docBusy)return;if(f.size>25*1024*1024){toast(`${f.name} is over 25 MB`);return}S.docBusy=q.id;draw();keepDoc(q,f).then(ok=>{S.docBusy='';if(ok)toast('The document is kept with this quotation');draw()});return}   // 1D41
  if(t.matches('[data-lq-import]')){const f=[...(t.files||[])];t.value='';if(!f.length)return;if(t.multiple)importMany(f);else importFile(f[0]);return}
  if(t.matches('[data-lq-insroute]')){S.route=t.value;S.mxAt=0;return draw()}
  if(t.matches('[data-lq-place]')){S.place=t.value;S.at=0;S.colAt=0;return draw()}   // 1D20
  if(t.matches('[data-lq-kind]')){S.vk=t.value;S.at=0;S.colAt=0;return draw()}
  if(t.matches('[data-lq-sort]')){S.sorts[S.view]=t.value;S.at=0;keepIt('bm.lq.orders',JSON.stringify(S.sorts));return draw()}
  if(t.matches('[data-lq-trend]')){S.trend=t.value;return draw()}
  if(t.dataset&&t.dataset.lqPlan&&(t.tagName==='SELECT'||t.type==='date')){S.plan[t.dataset.lqPlan]=t.value;return draw()}
  if(t.closest('.lq-form')&&S.ed){keep(t);S.ed.dirty=true}
  if(t.matches('select[data-f=availability]')){t.className='av '+(AV_CLS[t.value]||'ok')}});
 document.addEventListener('keydown',e=>{if(!S.ed||!host.isConnected||host.closest('.hide'))return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save();return}
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(S.armClose){S.armClose=false;S.leave=null;draw();return}closeEditor(false);return}
  const t=e.target;
  if(e.key==='Enter'&&t.matches('.lq-form [data-rf]')){e.preventDefault();const k=t.dataset.r,n=t.dataset.rf==='from'?host.querySelector(`[data-rf=to][data-r="${k}"]`):host.querySelector(`[data-rt="${k}"] [data-f=vehicle]`);n?.focus();n?.select?.();return}
  if(e.key==='Enter'&&t.matches('.lq-lrow [data-f]')&&t.tagName!=='SELECT'){e.preventDefault();
   const row=t.closest('.lq-lrow'),fs=[...row.querySelectorAll('[data-f]')],i=fs.indexOf(t);
   if(i<fs.length-1){fs[i+1].focus();fs[i+1].select&&fs[i+1].select();return}
   const rt=row.closest('[data-rt]'),rows=[...rt.querySelectorAll('.lq-lrow[data-i]')],ri=rows.indexOf(row);
   if(ri<rows.length-1){rows[ri+1].querySelector('[data-f=vehicle]').focus();return}
   addLorry(+rt.dataset.rt);return}
  // Tab stays inside the form
  if(e.key==='Tab'){const f=host.querySelector('.lq-modal');if(!f)return;const all=[...f.querySelectorAll('input,select,textarea,button')].filter(x=>!x.disabled&&x.offsetParent);if(!all.length)return;
   if(e.shiftKey&&document.activeElement===all[0]){e.preventDefault();all[all.length-1].focus()}else if(!e.shiftKey&&document.activeElement===all[all.length-1]){e.preventDefault();all[0].focus()}}});
 host.addEventListener('mousedown',e=>{if(S.ed&&e.target.classList&&e.target.classList.contains('lq-modal'))closeEditor(false)});
 host.addEventListener('dragover',e=>{if(![...(e.dataTransfer?.types||[])].includes('Files'))return;e.preventDefault();if(canEdit())host.classList.add('lq-dropping')});
 host.addEventListener('dragleave',e=>{if(!host.contains(e.relatedTarget))host.classList.remove('lq-dropping')});
 host.addEventListener('drop',e=>{host.classList.remove('lq-dropping');if(![...(e.dataTransfer?.types||[])].includes('Files'))return;e.preventDefault();importMany(e.dataTransfer.files)})}

try{new MutationObserver(()=>{if(S.host&&S.host.isConnected&&!S.ed&&S.host.querySelector('.lq-tl,.qr-ph'))draw()}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}catch(_){}   // the colours of light / dark
/* as many lorries as the width allows stand side by side: drawn again when it really changed, never while a form is open */
let rzT=0,rzW=0;function resized(){const w=hostW();if(!S.host||!S.host.isConnected||!S.host.clientWidth||Math.abs(w-rzW)<=30)return;const first=!rzW;rzW=w;if(!first&&S.loaded&&!S.ed)draw()}
function mount(el){S.host=el;el.classList.add('ql');if(UI.fit)UI.fit(el,true);S.want=NAV.now();wire(el);if(UI.tips)UI.tips(el);rzW=el.clientWidth;try{new ResizeObserver(()=>{clearTimeout(rzT);rzT=setTimeout(resized,120)}).observe(el)}catch(_){}draw();load();return el}
/** the tab clicked again: the list */
function home(){if(S.host&&!S.ed)toList()}
function refresh(){if(S.host&&!S.ed)load()}
/** other pages: go({create:true}) · go({id}) · go({q:'20T'}) */
async function go(msg){if(!S.loaded)await load();msg=msg||{};
 if(msg.create)return openEditor(null);
 if(msg.import){openEditor(null);requestAnimationFrame(()=>S.host.querySelector('.lq-form [data-lq-import]')?.click());return}
 if(msg.id)return openQuote(msg.id);
 if(msg.plan){S.plan.from=String(msg.plan.from||'').slice(0,80);S.plan.to=String(msg.plan.to||'').slice(0,80);if(msg.plan.t&&+msg.plan.t>0){S.plan.t=String(msg.plan.t).slice(0,8);S.plan.vk=''}   // the job's cargo weight: the cheapest lorries for it
 const pd=String(msg.plan.date||'').slice(0,10);if(pd&&pd>=(S.today||''))S.plan.date=pd;   // a job dated in the past: plan for today
 S.planAll=false;if(S.page==='plan')draw();else openPage({p:'plan'});return}
 if(msg.q!=null){Object.assign(S,{q:String(msg.q),show:'all',way:'',place:'',vk:'',at:0});if(S.page)openPage({p:'list'});else draw()}}
window.BMLorryQuotes={mount,refresh,go,home,_test:{S,listPage,routePage,supplierPage,quotePage,insightsHtml,planHtml,supColors,chartColors,readQuotation,tableRates,vehicleKey,routeKey,everyRate,cells,cellOf,bestOf,standing,routeMap,routeOf,lorryMap,supplierMap,supplierFigures,picked,narrow,routeRows,supplierRows,quoteRows,best1,askable,askText,askAllText,groups:list=>groups(list),arrange,routeWords,fillEd,stateOf:(q,today)=>{const t=S.today;S.today=today;const r=stateOf(q);S.today=t;return r},addMonths}};
})();
