/* BoilerMech 1C83 — Jobs › Start a job › "What are you quoting?" — the lorry quotes of the job's route, ready to compare.

   Type the lorry (free text: "20T", "lorry 20t", "20T 40ft", "35T low loader" …) or pick "Lorry / low loader": the quotes
   the hauliers gave for the job's From → To come up, from both places they are kept —
     · Request › Quote records (one supplier, one route, its rates per vehicle — QR-0007 …)
     · Shipping › Lorry Quotes (a haulier's rate card: vehicle, from → to or any route, rate per trip / day …)
   1 the lorry types on this route first (tap the ones the job needs, how many of each),
   2 by trip or by day (the number of trips comes from the project, the days are typed here),
   3 every supplier with a rate for them: valid quotes first, the expired / not yet valid ones under them for reference,
     each with its rate, what it comes to (rate × trips × lorries), its validity and where it comes from. A supplier with
     several rates for one lorry: pick which one. Tick the suppliers to compare — they become the job's supplier columns.
   The job gets a "Lorry transport" fee per lorry type: each ticked supplier's rate in its column, QTY = trips × lorries
   (or days × lorries), UOM TRIP / DAY, and the quote it came from kept with the rate (bid.quote) — the worksheet shows it.
   Nothing is changed in the quotes. Installed by quotation_workbench.js (window.BMJobLorryPick). */
(function(){
'use strict';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const money=v=>v==null||!isFinite(v)?'—':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const L=()=>window.BMLorry;
const MAX=6;
const normSup=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
const normTxt=s=>String(s||'').trim().replace(/\s+/g,' ');
const PER={TRIP:'Trip',TRIPS:'Trip',DAY:'Day',DAYS:'Day',HOUR:'Hour',HR:'Hour',HOURS:'Hour',TON:'Ton',TONNE:'Ton',TONS:'Ton',MONTH:'Month',LOT:'Lot',LS:'Lot'};
const perOf=v=>{const w=String(v||'').trim().toUpperCase().replace(/^PER\s+/,'');return PER[w]||(['Trip','Day','Hour','Ton','Month','Lot'].includes(v)?v:'Trip')};
const RANK={valid:0,soon:0,future:1,expired:2,withdrawn:3};
const today=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
const daysTo=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');if(!m)return null;const t=new Date(),a=Date.UTC(t.getFullYear(),t.getMonth(),t.getDate()),b=Date.UTC(+m[1],+m[2]-1,+m[3]);return Math.round((b-a)/864e5)};
function samePlace(a,b){a=normTxt(a);b=normTxt(b);if(!a||!b)return false;const S=window.BMSmartSearch;
  if(S&&S.placeMatch)try{if(S.placeMatch(a,b)||S.placeMatch(b,a))return true}catch(_){}
  const k=x=>x.toUpperCase().replace(/\b(SDN|BHD|PORT|JETTY|WHARF|THE)\b/g,'').replace(/[^A-Z0-9]/g,'');return !!k(a)&&k(a)===k(b)}
/* a vehicle written any way → its spec (BMLorry) and the key its quotes are grouped by */
function specOf(text){const t=normTxt(text);let s=null;try{s=L()?L().parse(t):null}catch(_){s=null}
  return s&&s.known?{spec:s,key:'V:'+String(s.label).toUpperCase(),label:s.label,isVeh:true}:{spec:s,key:'T:'+t.toUpperCase(),label:t,isVeh:/lorry|truck|trailer|loader|lowbed|crane|hiab|prime\s*mover|tonner|wheeler|van|tipper|flat\s*bed/i.test(t)}}
function fits(want,o){if(want.key===o.key)return 100;try{if(want.spec&&o.spec&&want.spec.known&&o.spec.known)return Number((L().fit(want.spec,o.spec)||{}).score)||0}catch(_){}
  return want.label&&o.label&&o.label.toUpperCase().includes(want.label.toUpperCase())?60:0}

const S={data:null,loading:null,err:'',text:'',types:new Map(),basis:'Trip',days:'',any:false,on:new Set(),pick:new Map(),host:null,ctx:null,touched:false};
function reset(){S.text='';S.types=new Map();S.basis='Trip';S.days='';S.any=false;S.on=new Set();S.pick=new Map();S.touched=false;S.err='';S.autoDone=false}

/* ── the quotes: Lorry Quotes (rate cards) and Quote records (per route), as one list of offers ── */
async function load(force){
  if(S.data&&!force)return S.data;
  if(!S.loading)S.loading=(async()=>{
    const get=async u=>{const r=await fetch(u,{credentials:'same-origin',cache:'no-store'});let j={};try{j=await r.json()}catch(_){}if(!r.ok)throw new Error(j.error||('The quotes could not be read ('+r.status+')'));return j};
    const [a,b]=await Promise.allSettled([get('/api/quotation-lorry-quotes'),get('/api/quote-records')]);
    const offers=[];let n=0;
    if(a.status==='fulfilled')for(const q of a.value.quotes||[])for(const ln of q.lines||[]){if(!(ln&&ln.rate>0))continue;const v=specOf(ln.vehicle);
      offers.push({uid:'lq:'+q.id+':'+(ln.id||n++),src:'lq',id:q.id,lineId:ln.id||'',ref:q.ref||'Lorry quote',where:'Lorry Quotes',supplier:normTxt(q.supplier),from:normTxt(ln.from),to:normTxt(ln.to),any:!normTxt(ln.from)&&!normTxt(ln.to),
        ...v,vehicle:normTxt(ln.vehicle),rate:Number(ln.rate),per:perOf(ln.per),state:q.state||'valid',validFrom:q.validFrom||'',validUntil:q.validUntil||'',avail:ln.availability||'',note:normTxt(ln.note),sst:0})}
    if(b.status==='fulfilled')for(const r of b.value.records||[])(r.lines||[]).forEach((ln,i)=>{if(!(ln&&ln.rate>0))return;const v=specOf(ln.type);if(!v.isVeh)return;   // a customs or handling line is not a lorry
      offers.push({uid:'qr:'+r.id+':'+i,src:'qr',id:r.id,lineId:String(i),ref:r.recordNo||'Quote record',where:'Quote records',supplier:normTxt(r.supplier),from:normTxt(r.origin),to:normTxt(r.destination),any:false,
        ...v,vehicle:normTxt(ln.type),rate:Number(ln.rate),per:perOf(ln.uom),state:r.state==='Valid'?'valid':r.state==='Expired'?'expired':'withdrawn',validFrom:r.validFrom||'',validUntil:r.validUntil||'',avail:'',note:normTxt(ln.note),sst:Number(r.sstPercent)||0})});
    const errs=[a,b].filter(x=>x.status==='rejected').map(x=>x.reason&&x.reason.message||'');
    S.err=offers.length||errs.length<2?'':(errs[0]||'The quotes could not be read');
    for(const o of offers)if(o.state==='valid'){const d=daysTo(o.validUntil);if(d!=null&&d<=14)o.state='soon'}
    S.data={offers,at:Date.now(),partial:errs.length===1?errs[0]:''};return S.data})().finally(()=>{S.loading=null});
  return S.loading}

/* ── what is shown ── */
const ctx=()=>S.ctx||{};
const routeOk=()=>!!(normTxt(ctx().origin)&&normTxt(ctx().destination));
function onRoute(o){if(S.any)return true;if(!routeOk())return false;if(o.any)return true;return samePlace(o.from,ctx().origin)&&samePlace(o.to,ctx().destination)}
const offersHere=()=>(S.data?.offers||[]).filter(onRoute);
const trips=()=>{const n=parseInt(String(ctx().trips||'').replace(/[^\d]/g,''),10);return n>0?Math.min(n,999):1};
const days=()=>{const n=parseFloat(String(S.days||'').replace(',','.'));return n>0?Math.min(n,999):null};
/** the lorry types quoted on this route (and those typed), most quoted first */
function typesHere(){const m=new Map();
  for(const o of offersHere()){if(!o.isVeh)continue;const t=m.get(o.key)||{key:o.key,label:o.label,spec:o.spec,count:0,sups:new Set(),typed:false};t.count++;t.sups.add(normSup(o.supplier));m.set(o.key,t)}
  for(const t of S.types.values())if(!m.has(t.key))m.set(t.key,{key:t.key,label:t.label,spec:t.spec,count:0,sups:new Set(),typed:true});
  return [...m.values()].sort((a,b)=>(S.types.has(b.key)-S.types.has(a.key))||b.sups.size-a.sups.size||b.count-a.count||a.label.localeCompare(b.label))}
/** a free-text lorry ("20t, 10T lorry x2") → the types picked, each with its count */
function setText(t){S.text=String(t||'');const keep=new Map();
  for(const part of S.text.split(/[,;\n]+|\band\b/i)){const p=normTxt(part);if(!p)continue;const m=/(?:^|\s)[x×*]\s*(\d{1,2})\s*$|^(\d{1,2})\s*[x×*]\s+/i.exec(p);const n=m?+(m[1]||m[2]):1;
    const label=p.replace(/(?:^|\s)[x×*]\s*\d{1,2}\s*$|^\d{1,2}\s*[x×*]\s+/i,'').trim();if(!label)continue;const v=specOf(label);
    // a typed "20t" picks the quoted 20T 40ft too: the quoted types that fit it are offered under it
    keep.set(v.key,{key:v.key,label:v.label,spec:v.spec,n:Math.max(1,Math.min(n,20)),typed:true})}
  for(const [k,t] of S.types)if(!t.typed&&!keep.has(k))keep.set(k,t);   // tapped types stay
  S.types=keep;S.touched=true}
/** for one supplier and one lorry type: every rate that fits, the best first (valid, quoted in the chosen unit, closest size, lowest) */
function cands(sup,t){const out=[];for(const o of offersHere()){if(normSup(o.supplier)!==sup)continue;const f=fits(t,o);if(f<50)continue;out.push({o,f})}
  return out.sort((a,b)=>(RANK[a.o.state]-RANK[b.o.state])||((a.o.per!==S.basis)-(b.o.per!==S.basis))||(b.f-a.f)||(a.o.rate-b.o.rate)).map(x=>x.o)}
function qtyFor(o,t){const n=t.n||1;return o.per==='Day'?(days()||1)*n:o.per==='Trip'?trips()*n:n}
/** every supplier with a rate for the picked types: its chosen rate per type, what it comes to, whether it is valid */
function rows(){const types=[...S.types.values()];if(!types.length)return [];
  const sups=new Map();for(const o of offersHere())if(o.isVeh&&types.some(t=>fits(t,o)>=50)){const k=normSup(o.supplier);if(!sups.has(k))sups.set(k,o.supplier)}
  const out=[];for(const [k,name] of sups){const cells=types.map(t=>{const cs=cands(k,t),inUnit=cs.filter(o=>o.per===S.basis);const all=inUnit.length?inUnit:cs;   // in the unit asked (by trip / by day) — else what there is, marked
      const pickId=S.pick.get(k+'|'+t.key);const o=all.find(x=>x.uid===pickId)||all[0]||null;
      return {t,o,all,qty:o?qtyFor(o,t):0,amount:o?Math.round(o.rate*qtyFor(o,t)*100)/100:null,unit:o?o.per:null}});
    const priced=cells.filter(c=>c.o);const total=priced.reduce((a,c)=>a+c.amount,0);
    const best=Math.min(...priced.map(c=>RANK[c.o.state]));const valid=priced.length&&best===0&&priced.every(c=>RANK[c.o.state]===0);
    out.push({key:k,name,cells,total,complete:priced.length===types.length,valid,stale:priced.some(c=>RANK[c.o.state]>=2),units:[...new Set(priced.map(c=>c.unit))]})}
  return out.sort((a,b)=>(b.valid-a.valid)||(b.complete-a.complete)||(a.total-b.total)||a.name.localeCompare(b.name))}
/** the suppliers ticked (in the order shown), at most MAX */
function ticked(){return rows().filter(r=>S.on.has(r.key)).slice(0,MAX)}
/** first time the quotes are shown for the picked types: the cheapest valid complete ones are ticked (up to 3) */
function autoTick(){if(S.autoDone||!S.types.size)return;const R=rows();if(!R.length)return;S.autoDone=true;
  R.filter(r=>r.valid&&r.complete).slice(0,3).forEach(r=>S.on.add(r.key));notify()}

/* ── drawing ── */
const stateChip=o=>{const d=daysTo(o.validUntil);
  if(o.state==='withdrawn')return '<span class="lqp-st bad">Withdrawn</span>';
  if(o.state==='expired')return `<span class="lqp-st bad" title="Ask the supplier for a new rate">Expired ${esc(day(o.validUntil))}</span>`;
  if(o.state==='future')return `<span class="lqp-st warn">From ${esc(day(o.validFrom))}</span>`;
  if(o.state==='soon')return `<span class="lqp-st warn">Ends ${d===0?'today':d===1?'tomorrow':'in '+d+' days'}</span>`;
  return o.validUntil?`<span class="lqp-st ok">Valid to ${esc(day(o.validUntil))}</span>`:'<span class="lqp-st ok">Valid</span>'};
const perWord=p=>({Trip:'trip',Day:'day',Hour:'hour',Ton:'ton',Month:'month',Lot:'lot'}[p]||'trip');
const offerLine=o=>`RM ${money(o.rate)} / ${perWord(o.per)} · ${o.vehicle}${o.any?' · any route':S.any?` · ${o.from} → ${o.to}`:''} · ${o.ref}${o.validUntil?' · '+(RANK[o.state]>=2?'expired ':'to ')+day(o.validUntil):''}`;
function html(){const c=ctx();
  if(!S.data){if(!S.loading&&!S.err)load().then(paint,e=>{S.err=e.message;paint()});return `<p class="lqp-wait">${S.err?esc(S.err):'Reading the lorry quotes…'}</p>`}
  const route=routeOk()?`${esc(c.origin)} → ${esc(c.destination)}`:'';
  const T=typesHere();
  const typeChips=T.length?T.map(t=>{const on=S.types.get(t.key);
      return `<span class="lqp-type${on?' on':''}"><button type="button" class="qt-chip${on?' on':''}" data-lqp-type="${esc(t.key)}" title="${t.count?`${t.sups.size} supplier${t.sups.size===1?'':'s'} quoted it on ${S.any?'any route':'this route'}`:'Typed — no quote of exactly this lorry yet; the quotes that fit it are shown'}">${esc(t.label)}${t.count?`<small>${t.sups.size}</small>`:'<small>typed</small>'}</button>${on?`<span class="lqp-n" role="group" aria-label="How many ${esc(t.label)}"><button type="button" data-lqp-n="${esc(t.key)}" data-d="-1" aria-label="One lorry less">−</button><b>${on.n} lorr${on.n===1?'y':'ies'}</b><button type="button" data-lqp-n="${esc(t.key)}" data-d="1" aria-label="One lorry more">+</button></span>`:''}</span>`}).join('')
    :`<span class="qt-muted">${routeOk()||S.any?'No lorry quoted on '+(S.any?'any route':'this route')+' yet — type the lorry above, or add a quote in Request › Quote records or Shipping › Lorry Quotes.':'Type Origin and Destination in step 1 — the quotes of that route show here.'}</span>`;
  const R=rows();const anyDay=R.some(r=>r.cells.some(x=>x.all.some(o=>o.per==='Day')))||S.basis==='Day';
  const head=`<div class="lqp-bar">
    <span class="lqp-seg" role="group" aria-label="Rates by"><button type="button" data-lqp-basis="Trip" aria-pressed="${S.basis==='Trip'}">By trip</button><button type="button" data-lqp-basis="Day" aria-pressed="${S.basis==='Day'}">By day</button></span>
    <label class="lqp-num">Trips<input id="lqpTrips" inputmode="numeric" value="${esc(c.trips||'')}" placeholder="1" aria-label="Number of trips"></label>
    ${S.basis==='Day'||anyDay?`<label class="lqp-num">Days<input id="lqpDays" inputmode="decimal" value="${esc(S.days)}" placeholder="1" aria-label="Number of days"></label>`:''}
    <span class="lqp-seg sm" role="group" aria-label="Which routes"><button type="button" data-lqp-any="0" aria-pressed="${!S.any}" ${routeOk()?'':'disabled'}>This route</button><button type="button" data-lqp-any="1" aria-pressed="${S.any}">Any route</button></span></div>`;
  return `<div class="lqp-types"><span class="lqp-lab">${route?'Lorry types quoted on '+route:'Lorry types'}</span>${typeChips}</div>
   ${S.types.size?head+`<div id="lqpTable">${tableHtml(R)}</div>`:'<p class="qt-muted lqp-hint">Tap the lorry types this job needs — the suppliers\' rates for them come up to compare.</p>'}
   ${S.data.partial?`<p class="lqp-warn">Some quotes could not be read: ${esc(S.data.partial)}</p>`:''}`}
function tableHtml(R){R=R||rows();const types=[...S.types.values()];
  if(!R.length)return `<p class="qt-muted lqp-none">No supplier has quoted ${types.map(t=>esc(t.label)).join(' or ')} ${S.any?'on any route':'on this route'}${S.basis==='Day'?' by the day':''}. ${S.any?'':'Try “Any route”, or '}add the quote in Request › Quote records.</p>`;
  const lo=Math.min(...R.filter(r=>r.valid&&r.complete).map(r=>r.total));
  const unitNote=t=>S.basis==='Trip'?`${trips()} trip${trips()===1?'':'s'} × ${t.n}`:`${days()||1} day${(days()||1)===1?'':'s'} × ${t.n}`;
  const row=r=>{const on=S.on.has(r.key);const low=r.valid&&r.complete&&R.filter(x=>x.valid&&x.complete).length>1&&Math.abs(r.total-lo)<0.005;
    return `<tr class="${on?'on':''}${r.valid?'':' stale'}"><td class="lqp-tick"><input type="checkbox" data-lqp-on="${esc(r.key)}" ${on?'checked':''} aria-label="Compare ${esc(r.name)}"></td>
     <th scope="row">${esc(r.name)}${low?'<em class="lqp-low">Lowest</em>':''}</th>
     ${r.cells.map(c=>{if(!c.o)return `<td class="lqp-c none">Not quoted</td>`;const o=c.o;
       const alt=c.all.length>1?`<select data-lqp-pick="${esc(r.key+'|'+c.t.key)}" aria-label="Which rate of ${esc(r.name)} for ${esc(c.t.label)}">${c.all.map(x=>`<option value="${esc(x.uid)}" ${x.uid===o.uid?'selected':''}>${esc(offerLine(x))}</option>`).join('')}</select>`:'';
       const unitBad=o.per!==S.basis;
       return `<td class="lqp-c${RANK[o.state]>=2?' old':''}"><b>RM ${money(o.rate)}<small>/ ${perWord(o.per)}</small></b><span>× ${c.qty} = RM ${money(c.amount)}</span>
        <i title="${esc(o.where+' '+o.ref+(o.note?' · '+o.note:''))}">${esc(o.vehicle)} · ${esc(o.ref)}${o.any?' · any route':''}</i>${stateChip(o)}${unitBad?`<span class="lqp-st warn">quoted per ${perWord(o.per)}</span>`:''}${o.avail&&o.avail!=='Available'?`<span class="lqp-st warn">${esc(o.avail)}</span>`:''}${alt}</td>`}).join('')}
     <td class="lqp-tot">${r.complete?`RM ${money(r.total)}`:`RM ${money(r.total)}<small>${r.cells.filter(c=>!c.o).length} not quoted</small>`}</td></tr>`};
  const valid=R.filter(r=>r.valid),old=R.filter(r=>!r.valid);const cols=types.length+3;
  const n=ticked().length;
  return `<div class="lqp-scroll"><table class="lqp-table"><thead><tr><th class="lqp-tick"><span class="sr">Compare</span></th><th scope="col">Supplier</th>${types.map(t=>`<th scope="col">${esc(t.label)}<small>${unitNote(t)}</small></th>`).join('')}<th scope="col">Total</th></tr></thead>
   <tbody>${valid.length?`<tr class="lqp-grp"><td colspan="${cols}">Valid quotes · ${valid.length}</td></tr>`+valid.map(row).join(''):''}
   ${old.length?`<tr class="lqp-grp old"><td colspan="${cols}">Expired or not valid yet · ${old.length} — for reference, ask them for a new rate</td></tr>`+old.map(row).join(''):''}</tbody></table></div>
   <p class="lqp-foot" role="status">${n?`<b>${n} supplier${n===1?'':'s'} ticked</b> — the supplier columns of the job; their rates go into the lorry fees (QTY = ${S.basis==='Trip'?'trips':'days'} × lorries) and keep where they came from.`:'Tick the suppliers to compare — they become the supplier columns of the job.'}${R.length>MAX?` At most ${MAX}.`:''}</p>`}
function paint(){if(!S.host||!S.host.isConnected)return;const a=document.activeElement;const keep=a&&S.host.contains(a)&&a.id?{id:a.id,s:a.selectionStart,e:a.selectionEnd}:null;
  if(S.data)autoTick();S.host.innerHTML=html();
  if(keep){const i=document.getElementById(keep.id);if(i){i.focus();try{i.setSelectionRange(keep.s,keep.e)}catch(_){}}}}
function paintTable(){const t=S.host&&S.host.querySelector('#lqpTable');if(t)t.innerHTML=tableHtml();else paint()}
function notify(){try{ctx().onSuppliers&&ctx().onSuppliers(ticked().map(r=>r.name))}catch(_){}}

/* ── what the user does ── */
function bind(host){if(host._lqp)return;host._lqp=true;
  host.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!host.contains(b))return;const d=b.dataset;
    if(d.lqpType){const t=typesHere().find(x=>x.key===d.lqpType);if(S.types.has(d.lqpType))S.types.delete(d.lqpType);else if(t)S.types.set(t.key,{key:t.key,label:t.label,spec:t.spec,n:1,typed:false});S.touched=true;paint();notify();return}
    if(d.lqpN){const t=S.types.get(d.lqpN);if(t){t.n=Math.max(1,Math.min(20,(t.n||1)+(+d.d||0)));paint()}return}
    if(d.lqpBasis){S.basis=d.lqpBasis==='Day'?'Day':'Trip';paint();notify();return}
    if(d.lqpAny!==undefined){S.any=d.lqpAny==='1';paint();notify();return}});
  host.addEventListener('change',e=>{const t=e.target;
    if(t.matches('[data-lqp-on]')){const k=t.dataset.lqpOn;if(t.checked){if(ticked().length>=MAX){t.checked=false;try{ctx().toast&&ctx().toast(`Up to ${MAX} suppliers`)}catch(_){}return}S.on.add(k)}else S.on.delete(k);paintTable();notify();return}
    if(t.matches('[data-lqp-pick]')){S.pick.set(t.dataset.lqpPick,t.value);paintTable();return}});
  host.addEventListener('input',e=>{const t=e.target;
    if(t.id==='lqpTrips'){try{ctx().onTrips&&ctx().onTrips(t.value)}catch(_){}S.ctx={...ctx(),trips:t.value};paintTable();return}
    if(t.id==='lqpDays'){S.days=t.value;paintTable();return}})}
function mount(host,c){S.host=host;S.ctx=c||{};bind(host);paint()}
function update(c){S.ctx={...ctx(),...(c||{})};paint()}

/* ── into the job ── */
const ROWNAME=t=>{try{return t.spec&&t.spec.known&&L().rowName?L().rowName(t.spec):'Transportation — '+t.label}catch(_){return 'Transportation — '+t.label}};
/** what the job is made of: the lorry fee rows and, per ticked supplier, its rate for each — with the quote it came from */
function chosen(){const types=[...S.types.values()];const R=ticked();
  return {basis:S.basis,trips:trips(),days:days(),route:{from:normTxt(ctx().origin),to:normTxt(ctx().destination)},
    types:types.map(t=>({key:t.key,label:t.label,n:t.n||1,name:ROWNAME(t)})),
    suppliers:R.map(r=>({name:r.name,cells:r.cells.map(c=>c.o?{typeKey:c.t.key,rate:c.o.rate,qty:c.qty,uom:c.o.per==='Day'?'DAY':c.o.per==='Trip'?'TRIP':c.o.per.toUpperCase(),
      quote:{src:c.o.src,id:c.o.id,lineId:c.o.lineId,ref:c.o.ref,where:c.o.where,vehicle:c.o.vehicle,rate:c.o.rate,per:c.o.per,lorries:c.t.n||1,validUntil:c.o.validUntil,state:c.o.state,route:c.o.any?'any route':`${c.o.from} → ${c.o.to}`,at:today()}}:{typeKey:c.t.key,rate:null})}))}}
const active=()=>S.types.size>0;
/** a supplier left out in the job's supplier list is unticked here too */
function untick(name){const k=normSup(name);if(S.on.delete(k))paintTable()}
window.BMJobLorryPick={reset,load,setText,mount,update,chosen,active,rows,ticked,untick,_test:{specOf,fits,perOf,samePlace,S}};
})();
