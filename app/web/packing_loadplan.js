/* BoilerMech 1C82 — packing_loadplan.js: the "Load plan" page of an open packing list.

   Which lorries the draft needs, worked out by packing_lorry.js from every package's size and weight and every lorry
   type's plate (BDM, BTM, the limit of each axle BG1, BG2 …) — as few as possible, the cheapest when the rates are
   known. Shown as:
     · the answer: how many lorries of which type, against the least possible by weight and by floor
     · every lorry in 3D (lorry_3d.js) with the weight on each axle, and as a plan from above, like a load sheet
     · what decides each lorry (floor or weight) and what is left on it — length and kg
     · how each package may be stacked (stack / on top only / alone) — from what it is, from the AI, or set by hand
     · the AI check: wrong stacking rules corrected, and concrete tips (Claude, packing_load_ai.py)
     · the lorry types and their plate figures, editable (saved for everybody, lorry_fleet.py)
   Containers are still there for sea freight (packing_load.js, the earlier page).

   window.BMLoadPlanPage.render(host, {list, api, toast, board, later, goTab, changed, theme}) */
(function(){
'use strict';
const PAL=['#3d86d6','#e0814a','#2fa37c','#b764c9','#d6a533','#da5b7e','#4bb8cf','#a69c8c','#5b6ee1','#c2552d','#1f9d8b','#9a6b3f'];
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>{const n=Number(v);return isFinite(n)?n:0};
const n0=v=>Math.round(num(v)).toLocaleString('en-MY');
const t1=kg=>(Math.round(num(kg)/100)/10).toLocaleString('en-MY',{minimumFractionDigits:1,maximumFractionDigits:1});
const pc=v=>Math.round(num(v)*100)+'%';
const m2=v=>num(v).toFixed(2);
const RULE_LABEL={stack:'Stack',top:'On top only',like:'Like on like',alone:'Alone'};
const RULE_SAY={stack:'may carry others and ride on one',top:'may ride on a stronger package, carries nothing',like:'stacked only with its own kind — tube bundles on tube bundles (2 high), pipes on pipes, steel sections on sections, plates on plates — timber between; nothing else on it',alone:'nothing on it, never on another'};
const store={get(k,d){try{const v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}},set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
const jget=(k,d)=>{try{const v=JSON.parse(store.get(k,''));return v==null?d:v}catch(e){return d}};

let el=null,ctx=null,viewer=null,sel=1,fleet=null,fleetMeta={},fleetAsked=false,editing=null,editErr='',saving=false,aiOn=null,aiBusy=false,aiDeep=false,aiErr='',memo=null,quotes=null;
const ST=new Map();   // per list label: {ai, user:{pkgId:rule}}
function stateOf(l){l=l||'';if(!ST.has(l))ST.set(l,{ai:jget('bm.lp.ai.'+l,null),user:jget('bm.lp.rules.'+l,{}),pin:jget('bm.lp.pin.'+l,null)});return ST.get(l)}
function state(){return stateOf(ctx.list&&ctx.list.label)}
function saveState(){const l=ctx.list.label,S=state();store.set('bm.lp.rules.'+l,JSON.stringify(S.user));store.set('bm.lp.ai.'+l,JSON.stringify(S.ai));store.set('bm.lp.pin.'+l,JSON.stringify(S.pin||null))}
const mode=()=>store.get('bm.lp.mode','lorry')==='container'?'container':'lorry';
const isC=()=>mode()==='container';
const U=()=>isC()?{one:'container',many:'containers',One:'Container',Many:'Containers'}:{one:'lorry',many:'lorries',One:'Lorry',Many:'Lorries'};
const unit=n=>n===1?U().one:U().many;
const offMap=()=>jget(isC()?'bm.lp.con':'bm.lp.on',{});   // this person's own choice of which types to use (the fleet says the default)

/* ── the lorry types ── */
async function loadFleet(){if(fleetAsked)return;fleetAsked=true;
  try{const r=await fetch('/api/quotation-board/lorry-fleet',{credentials:'same-origin',cache:'no-store'});const d=await r.json().catch(()=>({}));
    if(r.ok){fleet=Array.isArray(d.fleet)&&d.fleet.length?d.fleet:null;fleetMeta={at:d.savedAt||'',by:d.savedBy||''};memo=null;draw();told()}}catch(e){}}
async function loadQuotes(){if(quotes)return;quotes=[];
  try{const r=await fetch('/api/quotation-lorry-quotes',{credentials:'same-origin',cache:'no-store'});if(!r.ok)return;const d=await r.json().catch(()=>({}));quotes=Array.isArray(d.quotes)?d.quotes:Array.isArray(d)?d:[];memo=null;draw();told()}catch(e){}}
let onData=null;const told=()=>{if(onData)try{onData()}catch(e){}};   // the Overview's line is worked out again with the saved lorry types and rates
// the saved lorry types, and the typical ones added since that are not among them (a new size shows up for everyone)
function baseFleet(){const D=window.BMPackLorry.FLEET,own=fleet||D,ids=new Set(own.map(t=>t.id));return own.concat(fleet?D.filter(t=>!ids.has(t.id)):[]).map(t=>JSON.parse(JSON.stringify(t)))}
/* the rate of a type: its own, or the lowest per-trip rate of a valid lorry quotation for the same kind and length */
function rateOf(t){if(t.rate>0)return {rate:+t.rate,from:'set'};
  const L=window.BMLorry;if(!L||!quotes||!quotes.length)return null;let best=null;const want=L.parse(t.name+' '+Math.round(t.deckL/.3048)+'ft');
  const today=new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10);
  for(const q of quotes){if(q.validUntil&&q.validUntil<today)continue;for(const l of q.lines||[]){if(l.rate==null||(l.per&&l.per!=='Trip')||l.availability==='Not available')continue;
    let f=0;try{const r=L.fit(want,L.parse(l.vehicle));f=r&&typeof r==='object'?num(r.score):num(r)}catch(e){f=0}if(f<70)continue;if(!best||+l.rate<best.rate)best={rate:+l.rate,from:q.supplier}}}
  return best}
function fleetNow(kind){const c=kind?kind==='container':isC(),on=jget(c?'bm.lp.con':'bm.lp.on',{});if(c)return window.BMPackLorry.CONTAINERS.map(t=>{t=Object.assign({},t);if(on[t.id]!=null)t.on=!!on[t.id];return t});return baseFleet().map(t=>{if(on[t.id]!=null)t.on=!!on[t.id];const r=rateOf(t);t.rate=r?r.rate:null;t._rateFrom=r?r.from:'';return t})}

/* ── the packages as boxes, with their stacking rule ── */
function boardPlan(){const B=ctx.board&&ctx.board();try{if(B&&B.planOf){const p=B.planOf(ctx.list);if(p)return p}}catch(e){}return ctx.list.plan||null}
function pendingGuests(plan){
  if(store.get('bm.lp.view','now')!=='after')return [];
  try{const E=window.BMPackCombine&&window.BMPackCombine._test&&window.BMPackCombine._test.engine;if(!E)return [];
    const skip=new Set(jget('bm.combine.skip.'+ctx.list.label,[]));return E(ctx.list,plan).steps.filter(s=>!skip.has(s.id)).flatMap(s=>s.guests)}catch(e){return []}}
function boxes(){
  const plan=boardPlan(),without=new Set([...(ctx.later instanceof Set?ctx.later:[]),...pendingGuests(plan)]);
  return {bx:boxesFor(ctx.list,plan,without),without}}
/* the packages as boxes with their stacking rule (you > AI > what it is) — the same for the page and the Overview */
function boxesFor(x,plan,without){
  const L=window.BMPackLoad,P=window.BMPackLorry,S=stateOf(x.label);
  const bx=L.boxesOf(x,plan,without&&without.size?{without}:undefined);
  for(const b of bx){const p=(x.packages||[])[b.i]||{};b.pid=String(p.id||b.id);b.items=(Array.isArray(p.items)?p.items:[]).map(it=>it&&it.desc||'').join('; ').slice(0,300);b.pkgItems=Array.isArray(p.items)?p.items:null;b.pkgN=Math.max(1,+p.n||1);
    const auto=P.classify(b),ai=S.ai&&Array.isArray(S.ai.handling)?S.ai.handling.find(h=>h.id===b.pid):null,me=S.user[b.pid];
    if(me&&P.RULES.includes(me)){b.rule=me;b.ruleSrc='you';b.ruleWhy='set by hand'}
    else if(ai){b.rule=ai.rule;b.ruleSrc='AI';b.ruleWhy=ai.why}
    else{b.rule=auto.rule;b.ruleSrc='rule';b.ruleWhy=auto.why}
    b.autoRule=auto.rule}
  // 1C82: every package on a lorry — one with no size or weight on the sheet goes at the size of the packages of its kind
  // (same packing and section, or same packing, or same section, or the middle of the list), marked estimated
  estimate(x,bx,P,S);
  return bx}
const med=a=>{const v=a.filter(n=>n>0).sort((p,q)=>p-q);return v.length?v[Math.floor(v.length/2)]:0};
function estimate(x,bx,P,S){
  const ok=bx.filter(b=>b.L>0&&b.W>0&&b.H>0&&b.kg>0);
  const like=(u,bs)=>{const pt=String(u.ptype||'').toUpperCase(),sec=String(u.sec||'');
    for(const f of [b=>b.ptype.toUpperCase()===pt&&b.sec===sec,b=>pt&&b.ptype.toUpperCase()===pt,b=>sec&&b.sec===sec,()=>true]){const g=bs.filter(f);if(g.length)return g}return []};
  const sizeOf=g=>g.length?{L:med(g.map(b=>b.L)),W:med(g.map(b=>b.W)),H:med(g.map(b=>b.H)),kg:med(g.map(b=>b.kg))}:{L:1.2,W:1,H:1,kg:300};
  // the packages on the list with a size or a weight missing
  for(const b of bx){if(b.L>0&&b.W>0&&b.H>0&&b.kg>0)continue;const e=sizeOf(like(b,ok));
    for(const k of ['L','W','H','kg'])if(!(b[k]>0)){b[k]=e[k];b.est=true}if(b.W>b.L){const t=b.W;b.W=b.L;b.L=t}}
  // the packages waiting for a size (not on the list yet)
  const done=new Set(bx.map(b=>b.id));
  for(const u of noSize(x)){if(done.has(u.id))continue;const e=sizeOf(like(u,ok)),b={i:-1,k:0,n:1,id:u.id,short:u.id,label:u.id,L:Math.max(e.L,e.W),W:Math.min(e.L,e.W),H:e.H,kg:e.kg,
      base:false,haz:false,sec:String(u.sec||''),desc:String(u.desc||''),ptype:String(u.ptype||''),est:true,pid:u.id,items:(u.items||[]).map(it=>it&&it.desc||'').join('; ').slice(0,300),pkgItems:null,pkgN:1};
    const auto=P.classify(b),me=S.user[b.pid];b.rule=me&&P.RULES.includes(me)?me:auto.rule;b.ruleSrc=me?'you':'rule';b.ruleWhy=me?'set by hand':auto.why;b.autoRule=auto.rule;bx.push(b)}}
/* one plan per list, lorry types and rules — shared by the page and the Overview line */
const RC=new Map();
const planKey=(list,bx,F)=>JSON.stringify([list.label,bx.map(b=>[b.i,b.id,b.k,b.L,b.W,b.H,b.kg,b.rule]),F]);
function planOf(key,bx,F){let R=RC.get(key);if(!R){R=window.BMPackLorry.optimize(bx,F,{ms:2500});if(RC.size>12)RC.delete(RC.keys().next().value);RC.set(key,R)}
  return deepPlan(key,bx,F,R)||R}
/* 1C87 · a longer search in the background (a worker: the page never waits for it). When it finds a plan that costs less —
   fewer lorries, or cheaper ones — that plan is shown, checked again here exactly like any plan (BMPackLorry.fixed: every
   lorry on its deck, stacked by its rules, every axle within its limit). Kept on this device for the same list and types. */
const DEEP=new Map();let deepW=null,deepKey='';
const hashOf=t=>{let h=2166136261>>>0;for(let i=0;i<t.length;i++){h^=t.charCodeAt(i);h=Math.imul(h,16777619)>>>0}return h.toString(36)};
function deepPlan(key,bx,F,R){let d=DEEP.get(key);
  if(!d){const kept=jget('bm.lp.deep9.'+hashOf(key),null);if(kept&&Array.isArray(kept.groups)){d={groups:kept.groups,state:'done'};DEEP.set(key,d)}}
  if(!d||!d.groups)return null;
  if(d.X===undefined){const P=window.BMPackLorry;let X=null;try{X=P.fixed(bx,F,d.groups)}catch(_){X=null}
    d.X=X&&X.ok&&X.left.length<=R.left.length&&P.scoreOf(X)<P.scoreOf(R)-1e-6?Object.assign(X,{deep:{from:R.lorries.length,cost0:R.cost}}):null}
  return d.X}
function startDeep(key,bx,F){
  if(DEEP.has(key)||typeof Worker==='undefined'||!window.BMPackLorry||!window.BMPackLorry.boxKey)return;
  if(deepW){try{deepW.terminate()}catch(_){}DEEP.delete(deepKey);deepW=null}
  const src=`importScripts(${JSON.stringify(location.origin+'/packing_lorry.js?v=1D09')});
onmessage=e=>{try{const P=self.BMPackLorry,R=P.optimize(e.data.bx,e.data.F,{ms:30000,deep:true});
postMessage({ok:true,groups:R.lorries.map(P.groupOf)})}catch(err){postMessage({ok:false})}}`;
  let w;try{w=new Worker(URL.createObjectURL(new Blob([src],{type:'text/javascript'})))}catch(_){return}
  deepW=w;deepKey=key;DEEP.set(key,{state:'running'});
  w.onmessage=e=>{const d=e.data||{};try{w.terminate()}catch(_){}if(deepW===w)deepW=null;
    DEEP.set(key,d.ok?{groups:d.groups,state:'done'}:{state:'failed'});
    if(d.ok)try{store.set('bm.lp.deep9.'+hashOf(key),JSON.stringify({groups:d.groups,at:Date.now()}))}catch(_){}
    if(el&&ctx&&ctx.list&&memo&&memo.R&&!memo.R.pinned){memo=null;draw()}};
  w.onerror=()=>{try{w.terminate()}catch(_){}if(deepW===w)deepW=null;DEEP.set(key,{state:'failed'})};
  try{w.postMessage({bx:bx.map(b=>Object.assign({},b)),F:JSON.parse(JSON.stringify(F))})}catch(_){try{w.terminate()}catch(__){}deepW=null;DEEP.set(key,{state:'failed'})}}
/* 1C83 · the plan of a list: the AI's plan when it was chosen (Use the AI plan) and still holds for the packages and the
   lorry types as they are now — checked again every time; otherwise the planner's own */
let pinLost='';
function planFor(list,bx,F,kind){const S=stateOf(list.label),pin=S.pin,P=window.BMPackLorry;
  if(pin&&pin.mode===(kind||mode())&&Array.isArray(pin.groups)&&P.fixed){const key='pin|'+planKey(list,bx,F)+'|'+pin.at;
    let X=RC.get(key);if(!X){X=P.fixed(bx,F,pin.groups);if(RC.size>12)RC.delete(RC.keys().next().value);RC.set(key,X)}
    if(X.ok){X.pinned=pin;return X}
    S.pin=null;try{store.set('bm.lp.pin.'+list.label,'null')}catch(_){}pinLost=`The AI plan chosen earlier no longer holds (${X.why}) — the planner's own plan is shown again.`}
  return planOf(planKey(list,bx,F),bx,F)}
function compute(){
  const F=fleetNow(),B=boxes(),S=state(),key=planKey(ctx.list,B.bx,F)+'|'+(S.pin&&S.pin.mode===mode()?S.pin.at:'');
  if(memo&&memo.key===key)return memo;
  const R=planFor(ctx.list,B.bx,F);
  memo={key,R,F,B};if(sel>R.lorries.length)sel=1;return memo}

/* ── drawing ── */
const secsOf=R=>[...new Set(R.lorries.flatMap(l=>l.boxes.map(b=>b.sec||'')).concat(R.left.map(x=>x.b.sec||'')))].sort();
const colOf=secs=>s=>PAL[Math.max(0,secs.indexOf(s||''))%PAL.length];
function label(st){const ids=[...new Set(st.boxes.map(q=>q.short||q.id))];return ids.length===1?ids[0]+(st.boxes.length>1?' ×'+st.boxes.length:''):ids[0]+' +'+(st.boxes.length-1)}
function deckSvg(l,col,maxL,pt){
  // every lorry at the same scale (the longest deck of the plan is 640 wide): a short lorry looks short.
  // 1C89 · pt: the drawing for a phone — the deck upright, the front at the top (turned a quarter to the right), at most
  // 600 long and 130 across, so it fits the card without scrolling sideways; the names stay upright and as large
  const V=l.V,k=pt?Math.min(600/Math.max(V.deckL,maxL||V.deckL),130/Math.max(V.deckW,pt.maxW||V.deckW)):640/Math.max(V.deckL,maxL||V.deckL),W=V.deckL*k,H=V.deckW*k,cab=V.kind==='rigid'?26:0,box=V.kind==='container';
  const r=l.stacks.map(st=>{const f=col(st.boxes[0].sec),x=cab+st.x*k,y=st.y*k,w=st.l*k,h=st.w*k,txt=label(st);
    const tip=st.boxes.map(q=>`${q.label} · ${q.desc} · ${m2(q.L)} × ${m2(q.W)} × ${m2(q.H)} m · ${n0(q.kg)} kg · ${RULE_LABEL[q.rule]||''}`).join('\n')+(st.boxes.length>1?`\nstacked ${st.levels||st.boxes.length} high · ${m2(st.h)} m — the deck is full; each one below carries what is on it`:'');
    // the name as large as fits (up to 12), turned upright in a narrow, long box; nothing smaller than 7
    const fit=(a,b)=>Math.min(12,b*.5,(a-6)/(txt.length*.62));let fs=fit(w,h),rot=false;const f2=fit(h,w);if(f2>fs+1){fs=f2;rot=true}
    // upright (the phone): across the screen is the deck's width — a name turned back a quarter reads across it
    if(pt){fs=fit(h,w);rot=true;const f3=fit(w,h);if(f3>fs+1){fs=f3;rot=false}}
    const show=fs>=7;
    return `<g class="lp-st${st.boxes.length>1?' tall':''}${st.boxes.some(b=>b.rule==='alone')?' alone':''}"><title>${esc(tip)}</title><rect x="${(x+.75).toFixed(1)}" y="${(y+.75).toFixed(1)}" width="${Math.max(1,w-1.5).toFixed(1)}" height="${Math.max(1,h-1.5).toFixed(1)}" rx="3" fill="${f}" fill-opacity="${st.boxes.length>1?.96:.8}"/>${st.boxes.length>1?(st.at||[]).slice(1).map(a=>`<rect x="${(x+a.x*k+2).toFixed(1)}" y="${(y+a.y*k+2).toFixed(1)}" width="${Math.max(1,a.l*k-4).toFixed(1)}" height="${Math.max(1,a.w*k-4).toFixed(1)}" rx="2" fill="none" class="lp-in"/>`).join(''):''}${show?`<text x="${(x+w/2).toFixed(1)}" y="${(y+h/2+fs*.36).toFixed(1)}" font-size="${fs.toFixed(1)}" text-anchor="middle"${rot?` transform="rotate(-90 ${(x+w/2).toFixed(1)} ${(y+h/2).toFixed(1)})"`:''}>${esc(txt)}</text>`:''}</g>`}).join('');
  // the axles under the deck: where they are and how loaded (green · amber over 95% · red over the limit)
  const ax=(V.kind==='rigid'?V.axles.filter(a=>a.x>=0):V.axles).map(a=>{const ld=l.axles.find(q=>q.name===a.name&&q.unit!=='prime mover');const p=ld?ld.pct:0;
    return `<g class="lp-ax ${p>1.005?'bad':p>.95?'warn':'ok'}"><title>${esc(a.name)} · ${ld?t1(ld.kg)+' of '+t1(ld.limit)+' t':''}</title><circle cx="${(cab+a.x*k).toFixed(1)}" cy="${H+9}" r="5"/></g>`}).join('');
  const cabEl=box?`<text x="-4" y="${H/2+3}" class="lp-cabt" font-size="9" text-anchor="middle" transform="rotate(-90 -4 ${H/2})">front wall</text><path d="M${W+2} 1V${H-1}" class="lp-door"/><text x="${W+9}" y="${H/2+3}" class="lp-cabt" font-size="9" text-anchor="middle" transform="rotate(-90 ${W+9} ${H/2})">doors</text>`:V.kind==='semi'?`<text x="-4" y="${H/2+3}" class="lp-cabt" font-size="9" text-anchor="middle" transform="rotate(-90 -4 ${H/2})">prime mover</text>`:`<rect x="2" y="4" width="20" height="${H-8}" rx="5" class="lp-cab"/><text x="12" y="${H/2+3}" class="lp-cabt" font-size="8.5" text-anchor="middle" transform="rotate(-90 12 ${H/2})">cab</text>`;
  const vw=W+cab+(V.kind==='rigid'?4:18),full=640+26+4;
  const inner=`${cabEl}<rect x="${cab}" y="0" width="${W}" height="${H}" rx="4" class="lp-deck"/>${V.fenceH>0?`<path d="M${cab} .8H${cab+W}M${cab} ${(H-.8).toFixed(1)}H${cab+W}M${cab+W-.8} .8V${(H-.8).toFixed(1)}" class="lp-fl"><title>High fence ${m2(V.fenceH)} m</title></path>`:''}${r}${ax}`;
  if(pt){const x0=V.kind==='rigid'?0:-14,tall=vw+(box?12:0);
    return `<svg class="lp-svg lp-up" width="${(H+20).toFixed(0)}" height="${tall.toFixed(0)}" viewBox="-18 ${x0} ${(H+20).toFixed(1)} ${tall.toFixed(1)}" role="img" aria-label="${U().One} ${l.no} from above, the front at the top: ${l.n} packages"><g transform="matrix(0,1,-1,0,${H.toFixed(1)},0)">${inner}</g></svg>`}
  return `<svg class="lp-svg" style="width:${Math.min(100,vw/full*100).toFixed(1)}%;min-width:${Math.round(Math.min(1,vw/full)*600)}px" viewBox="${V.kind==='rigid'?0:-14} -2 ${vw} ${H+20}" preserveAspectRatio="xMinYMid meet" role="img" aria-label="${U().One} ${l.no} from above: ${l.n} packages">
   ${inner}</svg>`}
function bars(l){
  const worst=l.worst||{pct:0};
  const bar=(cls,v,lab,tip)=>`<span class="lp-m" title="${esc(tip)}"><span class="lp-mt ${cls}"><i style="width:${Math.min(100,v*100).toFixed(0)}%"></i></span><small>${lab}</small></span>`;
  return bar('fl',l.floor,'floor '+pc(l.floor),'Floor of the deck covered')+bar('ln',l.len,'length '+pc(l.len),`${m2(l.len*l.V.deckL)} of ${m2(l.V.deckL)} m of the deck used — ${m2(l.freeL)} m free`)
   +bar('kg',l.kgPct,'weight '+pc(l.kgPct),`${t1(l.kg)} of ${t1(l.payMax)} t it may carry — ${t1(l.freeKg)} t free`)
   +(l.V.kind==='container'?bar('ax',Math.max(0,...l.stacks.map(s=>s.h))/l.V.innerH,`height ${pc(Math.max(0,...l.stacks.map(s=>s.h))/l.V.innerH)}`,'The highest stack against the inside height'):'')+(l.V.kind==='container'?'':bar('ax'+(worst.pct>1.005?' bad':worst.pct>.95?' warn':''),worst.pct,`axle ${pc(worst.pct)}`,worst.name?`The most loaded: ${worst.unit==='prime mover'?'prime mover ':''}${worst.name} — ${t1(worst.kg)} of ${t1(worst.limit)} t`:''))}
// 1C89: why no plan can do with fewer — by weight, by floor, by the length the wide packages need one behind the other
const leastSay=b=>b?`No plan can do with fewer: ${b.byKg} by weight, ${b.byFloor} by floor${b.byLength?`, ${b.byLength} by the deck length the wide packages need (no two side by side)`:''}`:'';
const decideSay=l=>l.decides==='weight'?`full by <b>weight</b> — ${m2(l.freeL)} m of deck still free`:l.decides==='floor'?`full by <b>floor</b> — ${t1(l.freeKg)} t of weight still free`:'floor and weight both used';

function topHtml(m){
  const R=m.R,L=R.lorries,b=R.bound,n=L.length,types=R.types.filter(V=>V.on);
  const byType=new Map();for(const V of R.types)for(const l of L)if(l.V.id===V.id)byType.set(l.name,(byType.get(l.name)||0)+1);   // in the order of the types (small to big)
  const least=b?Math.max(b.byKg,b.byFloor,b.byLength||0):null,isLeast=least!=null&&n<=least,small=L.some(l=>l.V.name!==b.type);
  const tight=L.filter(l=>l.worst&&l.worst.pct>.97),nl=R.left.length;
  const est=m.B.bx.filter(x=>x.est),sp=L.filter(l=>l.auto),wide=L.filter(l=>l.wide&&l.wide.length);
  // 1C85: no sentences — only what needs doing, as short marks (the details are where they belong: Not on a lorry, the
  // lorry itself, How each package may be stacked)
  const chips=[];
  if(R.pinned)chips.push(`<span class="lp-c ai">AI plan in use</span><button type="button" class="pkc-link" data-lp-unpin>Back to the planner's plan</button>`);
  else if(pinLost)chips.push(`<span class="lp-c warn" title="${esc(pinLost)}">The AI plan no longer holds — the planner's plan is shown</span>`);
  if(n&&isLeast)chips.push(`<span class="lp-c good" title="${esc(leastSay(b))}">✓ The least possible</span>`);
  // 1C87: the longer search — under way, or what it saved
  {const dk=DEEP.get(planKey(ctx.list,m.B.bx,m.F));
   if(R.deep)chips.push(`<span class="lp-c good" title="A longer search found a plan that costs less; every lorry checked again (deck, stacking, axles)">✓ Improved by a longer search${R.deep.from>n?`: ${R.deep.from} → ${n} ${U().many}`:' — cheaper lorries'}</span>`);
   else if(dk&&dk.state==='running'&&!R.pinned)chips.push(`<span class="lp-c" title="The planner keeps looking for a cheaper plan in the background — the page can be used meanwhile">Searching longer for a cheaper plan…</span>`)}
  if(est.length)chips.push(`<span class="lp-c warn" title="${esc(est.map(x=>x.label).join(', '))} — planned at the size of the packages of the same kind; enter the real size">${est.length} without a size (est.)</span>`);
  if(wide.length)chips.push(`<span class="lp-c info" title="${esc(wide.flatMap(l=>l.wide).join(', '))}: wider than the deck">Permit · ${unit(wide.length)} ${wide.map(l=>l.no).join(', ')}</span>`);
  if(tight.length&&!isC())chips.push(`<span class="lp-c info" title="Load it as drawn: the place along the deck matters">Axles near the limit · ${tight.map(l=>l.no).join(', ')}</span>`);
  if(sp.length)chips.push(`<span class="lp-c info" title="${esc(sp.map(l=>l.name+' for '+l.needs.map(x=>x.id).join(', ')).join('; '))}">${sp.length} special ${unit(sp.length)}</span>`);
  const cost=R.rated&&R.cost?`<b>RM ${n0(R.cost)}</b><span>for the trips</span>`:'';
  const fl2=(fleetMeta.at||isC()?'':'<span class="lp-typical" title="The figures are typical — set your lorries\' plate figures in Lorry types">typical figures</span>');
  return `<div class="lp-head"><div><h2>Load plan</h2>
      </div>
     <div class="pkl-kpi">${n?`<b>${n}</b><span>${unit(n)}${byType.size>1?'':` · ${esc(L[0].name)}`}</span>`:''}${byType.size>1?[...byType].map(([k,v])=>`<b class="sm">${v}</b><span>× ${esc(k)}</span>`).join(''):''}${cost}${nl?`<b class="warn">${nl}</b><span>not on a ${U().one}</span>`:''}</div></div>
   <div class="pkl-bar"><span class="pkl-seg" role="group" aria-label="Load on"><button type="button" data-lp-mode="lorry" aria-pressed="${!isC()}">Lorries</button><button type="button" data-lp-mode="container" aria-pressed="${isC()}">Containers</button></span>
    <span class="pkl-seg" role="group" aria-label="Which list"><button type="button" data-lp-view="now" aria-pressed="${store.get('bm.lp.view','now')!=='after'}">As it is</button><button type="button" data-lp-view="after" aria-pressed="${store.get('bm.lp.view','now')==='after'}" title="Without the packages the Combine page puts into others">After combining</button></span>
    <span class="lp-acts"><button type="button" class="pk-btn" data-lp-ai ${aiBusy?'disabled':''}>${aiBusy?'AI is checking …':'AI check'}</button>${isC()?'':'<button type="button" class="pk-btn" data-lp-edit>Lorry types</button>'}<button type="button" class="pk-btn" data-lp-print ${n?'':'disabled'}>Print load sheet</button></span></div>
   <div class="lp-fleet" role="group" aria-label="${U().One} types to use">${R.types.map(V=>`<button type="button" class="lp-type${V.on?' on':''}${V.problem?' bad':''}" data-lp-type="${esc(V.id)}" aria-pressed="${V.on}" title="${esc(V.problem||(V.kind==='container'?`${V.name}: inside ${m2(V.deckL)} × ${m2(V.deckW)} × ${m2(V.innerH)} m, door ${m2(V.doorW)} × ${m2(V.doorH)} m, payload ${t1(V.payMax)} t`:`${V.name}: deck ${m2(V.deckL)} × ${m2(V.deckW)} m, load height ${m2(V.maxH)} m, carries up to ${t1(V.payMax)} t within its axle limits${V.count!=null?` · ${V.count} available`:''}`))}"><b>${esc(V.name)}</b><span>${V.problem?'figures to check':V.kind==='container'?`${t1(V.payMax)} t · ${m2(V.deckL)} m · door ${m2(V.doorH)}`:`${t1(V.payMax)} t · ${m2(V.deckL)} m${V.fenceH>0?` · fence ${m2(V.fenceH)}`:''}${V.rate?` · RM ${n0(V.rate)}`:''}`}</span></button>`).join('')}${fl2}</div>
   ${chips.length?`<div class="lp-chips2">${chips.join('')}</div>`:''}`}

function stripHtml(m){const L=m.R.lorries;if(!L.length)return '';
  return `<div class="lp-strip" role="tablist" aria-label="${U().Many}">${L.map(l=>`<button type="button" role="tab" aria-selected="${l.no===sel}" data-lp-sel="${l.no}" class="${l.worst&&l.worst.pct>1.005?'bad':''}"><b>${l.no}</b><span>${esc(l.name)}<small>${l.n} pkg · ${t1(l.kg)} t</small></span><i style="--f:${Math.min(100,l.fill*100).toFixed(0)}%"></i></button>`).join('')}</div>`}
function sideHtml(l){if(!l)return '';
  return `<div class="lp-sidehead"><b>${U().One} ${l.no} · ${esc(l.name)}</b><span>${l.n} package${l.n>1?'s':''} · ${t1(l.kg)} of ${t1(l.payMax)} t · ${decideSay(l)}</span></div>
   <table class="lp-axt"><thead><tr><th>${isC()?'Weight':'Axle'}</th><th class="r">Load</th><th class="r">Limit</th><th></th></tr></thead><tbody>${l.axles.map(a=>`<tr class="${a.pct>1.005?'bad':a.pct>.95?'warn':''}"><td>${a.unit==='prime mover'?'Prime mover ':l.V.kind==='semi'?'Trailer ':''}${esc(a.name)}</td><td class="r">${t1(a.kg)} t</td><td class="r">${t1(a.limit)} t</td><td><span class="lp-mt ax"><i style="width:${Math.min(100,a.pct*100).toFixed(0)}%"></i></span></td></tr>`).join('')}
    ${l.gross.map(g=>`<tr class="gross${g.pct>1.005?' bad':''}"><td>${g.unit==='prime mover'?'Combination ':''}${esc(g.name)}${g.unit==='container'?'':' (gross)'}</td><td class="r">${t1(g.kg)} t</td><td class="r">${t1(g.limit)} t</td><td><span class="lp-mt kg"><i style="width:${Math.min(100,g.pct*100).toFixed(0)}%"></i></span></td></tr>`).join('')}</tbody></table>
   ${fenceSay(l)}
   <p class="lp-cog">${l.V.kind==='container'?`Centre of the load ${m2(l.cog)} m from the front wall — kept between ${m2(l.win[0])} and ${m2(l.win[1])} m, so no more than about 60 % of the weight is in one half; across, ${Math.round((l.side||0)*100)} cm off the middle.`:`Centre of the load ${m2(l.cog)} m behind the front of the deck${l.win?(l.win[0]<.05&&l.win[1]>l.V.deckL-.05?' — at this weight every axle holds wherever the load stands':` — every axle holds while it stays between ${m2(l.win[0])} and ${m2(l.win[1])} m`):''}; across the deck ${Math.round((l.side||0)*100)} cm off the middle.`}</p>${(l.beams||[]).length?`<p class="lp-fence warn">Timber or steel beams under ${l.beams.map(b=>`${esc(b.id)} (${b.tm.toFixed(1)} t per metre)`).join(', ')}: more than the container floor takes on that length.</p>`:''}
   <p class="lp-ordh">Load in this order — from the front of the deck to the back, each stack from the bottom up</p>
   <ol class="lp-pk">${runs(l).map(g=>`<li><i class="lp-step" title="Step${g.to>g.from?'s':''} ${g.from}${g.to>g.from?'–'+g.to:''}">${g.from}${g.to>g.from?'–'+g.to:''}</i><b>${esc(g.b.pid)}</b>${g.n>1?` ×${g.n}`:''}${g.b.est?'<i class="lp-est" title="No size or weight on the sheet: planned at the size of the packages of the same kind">est.</i>':''}<span>${esc(g.b.desc||g.b.sec)} · ${t1(g.kg)} t${g.on?` · on ${esc(g.on.label||g.on.pid)}`:''}</span>${g.b.rule!=='stack'?`<em class="lp-rule ${g.b.rule}">${RULE_LABEL[g.b.rule]}</em>`:''}</li>`).join('')}</ol>`}
/* 1C89 · the lorry's packages in the order to load them (BMPackLorry.loadOrder): the same package loaded one after
   another is one line (steps 3–6, R-2 ×4) */
function runs(l){const P=window.BMPackLorry,seq=P&&P.loadOrder?P.loadOrder(l):l.boxes.map((b,k)=>({step:k+1,b,level:0,on:null})),out=[];
  for(const x of seq){const g=out[out.length-1];if(g&&g.b.pid===x.b.pid&&(x.on?x.on.label||x.on.pid:'')===(g.on?g.on.label||g.on.pid:'')){g.to=x.step;g.n++;g.kg+=x.b.kg}else out.push({from:x.step,to:x.step,b:x.b,n:1,kg:x.b.kg,on:x.on})}
  return out}

function fenceSay(l){const top=Math.max(0,...l.stacks.map(st=>st.h));
  if(l.V.kind==='container')return `<p class="lp-fence ok">Inside ${m2(l.V.deckL)} × ${m2(l.V.deckW)} × ${m2(l.V.innerH)} m, door ${m2(l.V.doorW)} × ${m2(l.V.doorH)} m · highest stack ${m2(top)} m — every package goes in through the door.</p>`;
  if(!(l.V.fenceH>0))return `<p class="lp-cog">Flat deck, no sides: the highest stack is ${m2(top)} m (the lorry may carry ${m2(l.V.maxH)} m) — strap every package.</p>`;
  const over=top-l.V.fenceH;
  return `<p class="lp-fence ${over>l.V.overFence+.01?'bad':over>.02?'warn':'ok'}">High fence ${m2(l.V.fenceH)} m · highest stack ${m2(top)} m${over>.02?` — ${m2(over)} m above the fence: strap it down`:' — everything stays inside the fence'}.</p>`}
function listHtml(m){const L=m.R.lorries;if(!L.length)return '';const col=colOf(secsOf(m.R)),maxL=Math.max(...L.map(l=>l.V.deckL)),up={maxW:Math.max(...L.map(l=>l.V.deckW))};
  return `<section class="pk-card lp-cards"><div class="lp-cardhead"><h3>${U().One} by ${U().one}</h3><span class="pkl-keys">${secsOf(m.R).slice(0,9).map(s=>`<span><i style="background:${col(s)}"></i>${esc(s||'Other')}</span>`).join('')}<span><i class="tall"></i>stacked</span><span><i class="alone"></i>alone</span></span></div>
   <ol class="lp-list">${L.map(l=>`<li class="lp-c${l.no===sel?' sel':''}${l.worst&&l.worst.pct>1.005?' bad':''}" data-lp-sel="${l.no}" tabindex="0" title="Show ${U().one} ${l.no} in 3D">
     <div class="lp-ct"><b>${U().One} ${l.no} · ${esc(l.name)}</b>${l.V.fenceH>0?`<small class="lp-fz">high fence ${m2(l.V.fenceH)} m</small>`:''}<span>${l.n} package${l.n>1?'s':''} · ${t1(l.kg)} t${l.cost?` · RM ${n0(l.cost)}`:''}</span>${bars(l)}<small class="lp-dec">${decideSay(l)}</small></div>
     <div class="lp-svgw">${deckSvg(l,col,maxL)}</div><div class="lp-svgp">${deckSvg(l,col,maxL,up)}</div></li>`).join('')}</ol></section>`}

/* 1C83 · the AI's moves (a package to another lorry) and retypes (a lorry on another type) applied to the plan shown,
   and the result checked by the planner itself (deck, stacking rules, axles, gross weight, fence) — offered only when it
   holds and saves a lorry or money */
let aiTryMemo=null,aiSecond=false;
function aiTry(m,A){
  if(!A||!((A.moves||[]).length||(A.retype||[]).length||(A.deep||[]).length))return null;
  const k=m.key+'|'+A.at;if(aiTryMemo&&aiTryMemo.k===k)return aiTryMemo.v;
  const P=window.BMPackLorry,R=m.R;let v;
  if(!P.fixed){v={ok:false,why:'this page needs reloading'};aiTryMemo={k,v};return v}
  // 1C85: the planner's deeper search (run with the AI check, three times as long) — offered when it holds and is cheaper,
  // or when the AI's own changes are not
  const deep=(A.deep||[]).length?(()=>{const X=P.fixed(m.B.bx,m.F,A.deep);if(!X.ok)return null;const a=P.scoreOf(R),b=P.scoreOf(X),fewer=R.lorries.length-X.lorries.length;
    return fewer>0||b<a-1?{ok:true,said:[`a deeper search by the planner (three times as long): ${X.lorries.length} ${unit(X.lorries.length)}`],X,groups:A.deep,fewer,better:true,cost:X.cost,cost0:R.cost,deep:true}:null})():null;
  if(!((A.moves||[]).length||(A.retype||[]).length)){v=deep||{ok:false,none:true,why:'the plan above is already the best the planner and the AI found'};aiTryMemo={k,v};return v}
  const groups=R.lorries.map(l=>({no:l.no,type:l.V.id,keys:l.boxes.map(P.boxKey),pids:l.boxes.map(b=>b.pid)})),said=[];
  // 1C89: the same changes in the form the planner's salvage takes them (by lorry index), with what each says
  const base=groups.map(g=>({type:g.type,keys:g.keys.slice()})),ch={moves:[],retype:[],empty:[]};
  for(const mv of A.moves||[]){const at=groups.findIndex(g=>g.no===mv.to);if(at<0)continue;
    const keys=groups.flatMap((g,i)=>i===at?[]:g.keys.filter((k,j)=>g.pids[j]===mv.package));if(keys.length)ch.moves.push({keys,to:at,say:`<b>${esc(mv.package)}</b> → lorry ${mv.to}`})}
  for(const rt of A.retype||[]){const at=groups.findIndex(g=>g.no===rt.lorry),V=R.types.find(T=>T.id===rt.type);if(at>=0&&V&&groups[at].type!==V.id)ch.retype.push({at,type:V.id,say:`lorry ${rt.lorry} → <b>${esc(V.name)}</b>`})}
  // a lorry the AI meant to empty: every package of it moved to another lorry
  groups.forEach((g,i)=>{const gone=new Set(ch.moves.filter(mv=>mv.to!==i).flatMap(mv=>mv.keys));if(g.keys.length&&g.keys.every(k=>gone.has(k)))ch.empty.push(i)});
  for(const mv of A.moves||[]){const to=groups.find(g=>g.no===mv.to);if(!to)continue;let n=0;
    for(const g of groups){if(g===to)continue;const keep=[],kp=[];g.keys.forEach((key,i)=>{if(g.pids[i]===mv.package){to.keys.push(key);to.pids.push(g.pids[i]);n++}else{keep.push(key);kp.push(g.pids[i])}});g.keys=keep;g.pids=kp}
    if(n)said.push(`<b>${esc(mv.package)}</b> → lorry ${mv.to}`)}
  for(const rt of A.retype||[]){const g=groups.find(x=>x.no===rt.lorry);const V=R.types.find(T=>T.id===rt.type);if(!g||!V||g.type===V.id)continue;g.type=V.id;said.push(`lorry ${rt.lorry} → <b>${esc(V.name)}</b>`)}
  if(!said.length){v={ok:false,none:true,why:'the changes it named are already in the plan'};aiTryMemo={k,v};return v}
  const gs=groups.filter(g=>g.keys.length).map(g=>({type:g.type,keys:g.keys}));
  const X=P.fixed(m.B.bx,m.F,gs);
  if(!X.ok)v={ok:false,said,why:X.why};
  else{const a=P.scoreOf(R),b=P.scoreOf(X),fewer=R.lorries.length-X.lorries.length;
    v={ok:true,said,X,groups:gs,fewer,better:fewer>0||b<a-1,cost:X.cost,cost0:R.cost}}
  // 1C89: the whole set does not hold (or saves nothing): the changes that hold on their own are kept, in the AI's order,
  // and a lorry it meant to empty is emptied by the planner where the packages fit — offered when that saves
  if((!v.ok||!v.better)&&P.salvage){const S=P.salvage(m.B.bx,m.F,base,ch);
    if(S&&(S.kept.length||S.emptied.length)){const X2=P.fixed(m.B.bx,m.F,S.groups);
      if(X2.ok){const a=P.scoreOf(R),b=P.scoreOf(X2),fewer=R.lorries.length-X2.lorries.length;
        if(fewer>0||b<a-1)v={ok:true,part:true,said:S.kept.map(c=>c.say).concat(S.emptied.map(i=>`lorry ${groups[i].no} emptied by the planner onto the others`)),
          dropped:S.dropped.filter(d=>d.change&&d.change.say).map(d=>`${d.change.say} — ${esc(d.why)}`),whole:v.ok?'':v.why,X:X2,groups:S.groups,fewer,better:true,cost:X2.cost,cost0:R.cost}}}}
  if(deep&&(!v.ok||!v.better||P.scoreOf(deep.X)<P.scoreOf(v.X)-1))v=deep;
  aiTryMemo={k,v};return v}
function aiPlanHtml(m,A){const t=aiTry(m,A);if(!t)return '';
  if(t.none)return `<div class="lp-aip"><b>The AI's changes</b> <span>${esc(t.why)}.</span></div>`;
  const what=t.said&&t.said.length?`<ul>${t.said.map(x=>`<li>${x}</li>`).join('')}</ul>`:'';
  if(!t.ok)return `<div class="lp-aip no"><b>The AI proposed:</b>${what}<p>Checked by the planner — <b>it does not hold</b>: ${esc(t.why)}. The plan above stays.</p></div>`;
  const n=t.X.lorries.length,was=m.R.lorries.length;
  if(!t.better)return `<div class="lp-aip"><b>The AI proposed:</b>${what}<p>Checked — it holds, but it saves nothing (${n} ${unit(n)}${t.cost!=null&&t.cost0!=null?`, RM ${n0(t.cost)} against RM ${n0(t.cost0)}`:''}). The plan above stays.</p></div>`;
  return `<div class="lp-aip good"><b>${t.deep?'The longer search':'The AI\'s plan'}: ${n} ${unit(n)}${t.fewer>0?` instead of ${was}`:''}${t.cost!=null&&t.cost0!=null&&t.cost<t.cost0?` · RM ${n0(t.cost)} instead of RM ${n0(t.cost0)}`:t.fewer>0?'':' · a cheaper mix of lorries'}</b>${t.part?`<p>Not all of the AI's changes hold together${t.whole?` (${esc(t.whole)})`:''} — the ones that do, kept by the planner:</p>`:''}${what}
    ${t.part&&t.dropped&&t.dropped.length?`<p class="lp-aidrop">Left out: ${t.dropped.join('; ')}.</p>`:''}
    <p>Checked by the planner: every package placed by its stacking rule, every axle, the gross weight and the fence hold.</p>
    <button type="button" class="pk-btn pk-primary" data-lp-aiuse>${t.deep?'Use this plan':'Use the AI plan'}</button></div>`}
function aiHtml(m){const S=state(),A=S.ai;
  if(!A&&!aiErr&&!aiBusy)return '';
  return `<section class="pk-card lp-ai"><h3>AI check ${A&&A.at?`<small>${esc(new Date(A.at).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}))}</small>`:''}</h3>
   ${aiBusy?`<p class="pk-muted">${aiDeep?(aiErr?'The planner is searching three times as long …':'The planner is searching three times as long with the stacking the AI checked …'):aiSecond?'The planner checked its changes — Claude is looking once more with what did not hold …':'Claude is reading the packages and the lorries …'}</p>`:''}${aiErr?`<p class="lp-err">${esc(aiErr)}</p>`:''}
   ${A&&A.solo&&!aiErr&&!aiBusy?`<p class="pk-muted">The AI could not answer — the planner searched three times as long on its own${(A.deep||[]).length?'':' and found nothing cheaper than the plan above'}.</p>`:''}
   ${A&&A.summary?`<p class="lp-sum">${esc(A.summary)}</p>`:''}
   ${A&&A.tips&&A.tips.length?`<ol class="lp-tips">${A.tips.map(t=>`<li>${esc(t.text)}${(t.lorries||[]).length?`<span class="lp-chips">${t.lorries.filter(n=>n<=m.R.lorries.length).map(n=>`<button type="button" class="pk-chip" data-lp-sel="${n}">Lorry ${n}</button>`).join('')}</span>`:''}</li>`).join('')}</ol>`:''}
   ${A?aiPlanHtml(m,A):''}
   ${A&&A.handling&&A.handling.length?`<div class="lp-aih"><b>Stacking corrected by the AI</b> — used in the plan above:<ul>${A.handling.map(h=>`<li><b>${esc(h.id)}</b> → ${RULE_LABEL[h.rule]} <span>${esc(h.why)}</span> ${S.user[h.id]?'<em>(you set it otherwise)</em>':`<button type="button" class="pkc-link" data-lp-undoai="${esc(h.id)}">Not this one</button>`}</li>`).join('')}</ul></div>`:''}</section>`}

function handlingHtml(m){
  const seen=new Map();for(const b of m.B.bx)if(!seen.has(b.pid))seen.set(b.pid,b);
  const all=[...seen.values()].sort((a,b)=>({alone:0,top:1,like:2,stack:3}[a.rule]-{alone:0,top:1,like:2,stack:3}[b.rule])||String(a.pid).localeCompare(String(b.pid),undefined,{numeric:true}));
  const special=all.filter(b=>b.rule==='alone'||b.rule==='top').length;
  return `<details class="pk-card lp-hand"${store.get('bm.lp.handOpen','')==='1'?' open':''}><summary><b>How each package may be stacked</b><span class="pk-chip">${special} not stacked on</span></summary>
   <p class="pk-muted">From what the package is (glass, instruments, panels, drums, fans and bare odd pieces are loaded alone; insulation goes on top only; crates and pallets carry; tube bundles, pipes, steel sections and plates are stacked like on like, with timber between), corrected by the AI check, and by you. Change one and the plan follows.</p>
   <div class="pk-tablewrap"><table class="pk-table lp-ht"><thead><tr><th>Package</th><th>What it is</th><th class="r">Size (m)</th><th class="r">kg</th><th>Stacking</th><th>Why</th></tr></thead><tbody>
   ${all.slice(0,300).map(b=>`<tr><td><b>${esc(b.pid)}</b></td><td>${esc((b.desc||b.sec||'').slice(0,60))}</td><td class="r">${m2(b.L)} × ${m2(b.W)} × ${m2(b.H)}</td><td class="r">${n0(b.kg)}</td>
     <td><span class="pkl-seg sm" role="group" aria-label="Stacking of ${esc(b.pid)}">${['stack','top','like','alone'].map(r=>`<button type="button" data-lp-rule="${esc(b.pid)}" data-r="${r}" aria-pressed="${b.rule===r}" title="${esc(RULE_SAY[r])}">${RULE_LABEL[r]}</button>`).join('')}</span></td>
     <td class="lp-why"><em class="src ${b.ruleSrc==='you'?'me':b.ruleSrc==='AI'?'ai':''}">${b.ruleSrc==='you'?'you':b.ruleSrc==='AI'?'AI':'rule'}</em> ${esc(b.ruleWhy||'')}${b.ruleSrc==='you'?` <button type="button" class="pkc-link" data-lp-rule="${esc(b.pid)}" data-r="">back to automatic</button>`:''}</td></tr>`).join('')}</tbody></table></div></details>`}

/* packages the sheet gives no size or weight for: on no ${U().one} until they are measured */
const noSize=x=>{const u=(x&&(x.unmeasured||(x.info&&x.info.unmeasured)))||[];return Array.isArray(u)?u.filter(v=>v&&v.id):[]};
function leftHtml(m){const L=m.R.left;if(!L.length)return '';
  return `<details class="pk-card lp-left" open><summary><b>Not on a ${U().one}</b><span class="pk-chip warn">${L.length}</span></summary><ul>${L.slice(0,80).map(x=>`<li><b>${esc(x.b.label)}</b><span>${esc(x.b.desc||x.b.sec||'')}${x.b.L?` · ${m2(x.b.L)} × ${m2(x.b.W)} × ${m2(x.b.H)} m · ${n0(x.b.kg)} kg`:''} — ${esc(x.why)}</span></li>`).join('')}</ul></details>`}

function rulesHtml(){return `<details class="pk-card pkl-rules"><summary>How the plan is worked out</summary><p>Every package stands upright and is turned on the deck only. Packages are stacked only where the deck is full — first every package goes on the floor of a lorry of the plan that has room — and then only when their rule allows: at most 3 high, the upper one no heavier and standing fully on the lower one, never more on a package than it can carry (its own weight at most — a bundle of steel plates, sections or pipes twice its own; a timber crate or pallet 1,500 kg per m² of lid, a plywood case or box 600 kg per m² — also under the package itself, so a small heavy one never presses through a lid), several smaller packages side by side on a big lid, no stack taller than about twice its base, within the lorry's load height and the fence. Tube bundles, pipes, steel sections and plates are stacked like on like only (a tube bundle on a tube bundle, two high; the others three high), with timber between, never under or on a crate. The weight on every axle is worked out from where each package stands on the deck (a beam on its axle groups; the unladen weight spread as set in Lorry types); the load is moved along the deck until every axle and the gross weight are within the plate, and the steering axle keeps at least a fifth of the weight. The lorries are filled one by one so that each uses both its floor and its weight — light, long packages go with heavy, short ones — then the emptiest lorry is emptied into the others when it can be, and each lorry is put on the cheapest type that still carries its load. Last, two to four lorries at a time are emptied and loaded again in several ways, hundreds of times, and a change is kept only when the plan costs less (each lorry counted with its trip rate, or its size when no rate is set, and a quarter of a 40ft trip for the driver, the loading bay and the lashing). “The least possible” is shown when no plan can do with fewer lorries — by weight, by floor, or by the deck length that packages too wide to stand side by side need one behind the other. Each lorry lists its packages in the order to load them: from the front of the deck to the back, a row across at a time, each stack from the bottom up. It is a plan for the transport company: the lashing and the final positions are theirs.</p></details>`}

/* ── the lorry types editor ── */
const F=(lab,path,v,unit,hint)=>`<label class="lp-f"><span>${lab}${unit?` <i>${unit}</i>`:''}</span><input data-lp-f="${path}" value="${esc(v==null?'':v)}" inputmode="decimal"${hint?` title="${esc(hint)}"`:''}></label>`;
function editorHtml(){if(!editing)return '';
  const card=(t,k)=>{const semi=t.kind==='semi',tr=t.tractor||{};
    return `<fieldset class="lp-ed"><legend><input class="lp-name" data-lp-f="${k}.name" value="${esc(t.name)}" aria-label="Name of the lorry type"><span class="pkl-seg sm"><button type="button" data-lp-kind="${k}" data-r="rigid" aria-pressed="${!semi}">Rigid lorry</button><button type="button" data-lp-kind="${k}" data-r="semi" aria-pressed="${semi}">Prime mover + trailer</button></span>
      <label class="pk-check"><input type="checkbox" data-lp-f="${k}.on" ${t.on!==false?'checked':''}> use it</label><button type="button" class="pkc-link" data-lp-del="${k}">Remove</button></legend>
     <div class="lp-grid">${F('Deck length',k+'.deckL',t.deckL,'m')}${F('Deck width',k+'.deckW',t.deckW,'m')}${F('Load height',k+'.maxH',t.maxH,'m','How high the load may stand above the deck (road limit about 4.0 m minus the deck height)')}${F('Deck height',k+'.deckY',t.deckY,'m')}
      ${F(semi?'Trailer BDM (gross)':'BDM (gross)',k+'.gross',t.gross,'kg')}${F(semi?'Trailer BTM (unladen)':'BTM (unladen)',k+'.tare',t.tare,'kg')}${F('How many',k+'.count',t.count,'','Blank: as many as needed')}${F('Rate per trip',k+'.rate',t.rate,'RM','Blank: the lowest valid Lorry Quote for this lorry, when there is one')}
      ${semi?F('King pin',k+'.kingpin',t.kingpin,'m','From the front of the trailer deck'):F('Unladen on the front axle',k+'.tareFront',t.tareFront,'share','0.45 = 45% of the unladen weight on the front axle')}
      ${F('High fence',k+'.fenceH',t.fenceH,'m','Height of the side fence above the deck — blank or 0: no fence')}${F('Above the fence',k+'.overFence',t.overFence==null?.5:t.overFence,'m','How far a stack may rise above the fence (one package taller than that still goes, on its own)')}</div>
     <div class="lp-axh"><b>${semi?'Trailer axles':'Axles'}</b> <span class="pk-muted">limit from the plate (BG1, BG2 …) and where the axle is: metres from the front of the deck${semi?'':' (the steering axle is ahead of the deck: negative, e.g. −1.1)'}</span></div>
     <div class="lp-axl">${(t.axles||[]).map((a,i)=>`<span class="lp-axe">${F('Name',`${k}.axles.${i}.name`,a.name)}${F('Limit',`${k}.axles.${i}.limit`,a.limit,'kg')}${F('At',`${k}.axles.${i}.x`,a.x,'m')}<button type="button" class="pkc-link" data-lp-axdel="${k}.${i}" aria-label="Remove axle ${esc(a.name)}">×</button></span>`).join('')}<button type="button" class="pk-btn sm" data-lp-axadd="${k}">+ Axle</button></div>
     ${semi?`<div class="lp-axh"><b>Prime mover</b> <span class="pk-muted">its own plate: BGK (gross of the whole combination), BK (unladen), front and drive axles</span></div>
      <div class="lp-grid">${F('BGK (gross)',k+'.tractor.gross',tr.gross,'kg')}${F('BK (unladen)',k+'.tractor.tare',tr.tare,'kg')}${F('Front axle',k+'.tractor.front.limit',tr.front&&tr.front.limit,'kg')}${(tr.drive||[]).map((a,i)=>F('Drive axle '+(a.name||''),`${k}.tractor.drive.${i}.limit`,a.limit,'kg')).join('')}
       ${F('Wheelbase',k+'.tractor.wb',tr.wb,'m','Front axle to the middle of the drive axle(s)')}${F('Fifth wheel',k+'.tractor.fifth',tr.fifth,'m','From the front axle')}${F('Unladen on the front axle',k+'.tractor.tareFront',tr.tareFront,'share')}</div>`:''}
     ${(()=>{let V=null;try{V=window.BMPackLorry.vehicle(t)}catch(e){}return V?`<p class="lp-edsay ${V.problem?'bad':''}">${V.problem?esc('Check: '+V.problem):`Carries up to <b>${t1(V.payMax)} t</b> within its axle limits${V.kind==='semi'?'':''}.`}</p>`:''})()}</fieldset>`};
  return `<section class="pk-card lp-edit" id="lpEdit"${saving?' inert':''}><div class="lp-cardhead"><h3>Lorry types</h3><span class="pk-muted">${fleetMeta.at?`Saved ${esc(new Date(fleetMeta.at).toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric'}))}${fleetMeta.by?' by '+esc(fleetMeta.by):''} — for everybody`:'Typical figures — put in the plate of your own lorries (BDM, BTM, BG1, BG2 …) and save'}</span></div>
   ${editing.map(card).join('')}
   <div class="lp-edacts"><button type="button" class="pk-btn" data-lp-add="rigid">+ Rigid lorry</button><button type="button" class="pk-btn" data-lp-add="semi">+ Prime mover + trailer</button><span class="sp"></span>
    ${editErr?`<span class="lp-err">${esc(editErr)}</span>`:''}<button type="button" class="pk-btn" data-lp-typical>Typical figures</button><button type="button" class="pk-btn" data-lp-cancel>Cancel</button><button type="button" class="pk-btn pk-primary" data-lp-save ${saving?'disabled':''}>${saving?'Saving …':'Save lorry types'}</button></div></section>`}
function setPath(obj,path,v){const ks=path.split('.');let o=obj;for(let i=0;i<ks.length-1;i++){const k=ks[i];if(o[k]==null)o[k]=/^\d+$/.test(ks[i+1])?[]:{};o=o[k]}o[ks[ks.length-1]]=v}

/* ── the page ── */
function draw(){
  if(!el||!ctx||!ctx.list)return;
  const keep=document.activeElement&&el.contains(document.activeElement)&&document.activeElement.dataset&&document.activeElement.dataset.lpF?document.activeElement.dataset.lpF:null;
  if(false){
    el.querySelector('.lp-top').innerHTML=`<div class="lp-head"><div><h2>Load plan</h2><p>Sea freight: how many containers the draft needs.</p></div></div><div class="pkl-bar"><span class="pkl-seg" role="group" aria-label="Load on"><button type="button" data-lp-mode="lorry" aria-pressed="false">Lorries</button><button type="button" data-lp-mode="container" aria-pressed="true">Containers</button></span></div>`;
    el.querySelector('.lp-view').hidden=true;el.querySelector('.lp-body').innerHTML='<div class="lp-cont"></div>';
    if(window.BMPackCombine&&window.BMPackCombine.renderLoad)window.BMPackCombine.renderLoad(el.querySelector('.lp-cont'),{list:ctx.list,api:ctx.api,toast:ctx.toast,board:ctx.board,later:ctx.later,goTab:ctx.goTab,changed:ctx.changed});
    return}
  if(!window.BMPackLorry||!window.BMPackLoad){el.querySelector('.lp-top').innerHTML='<p class="pk-muted">The load plan could not load — reload the page.</p>';return}
  let m;try{m=compute()}catch(e){try{console.error('Load plan',e)}catch(_){}el.querySelector('.lp-top').innerHTML='<p class="pk-muted">The load plan could not be worked out for this list.</p>';return}
  const R=m.R;
  // 1C87: the longer search for this list starts once the quick plan is shown (not for a plan chosen by hand)
  if(!R.pinned&&R.lorries.length>=3){try{startDeep(planKey(ctx.list,m.B.bx,m.F),m.B.bx,m.F)}catch(_){}}
  el.querySelector('.lp-top').innerHTML=R.boxes?topHtml(m):'<div class="lp-head"><div><h2>Load plan</h2><p>No package of this list has a size yet — the ${U().many} cannot be planned.</p></div></div>';
  const vw=el.querySelector('.lp-view');vw.hidden=!R.lorries.length;
  el.querySelector('.lp-stripw').innerHTML=stripHtml(m);
  const l=R.lorries.find(x=>x.no===sel)||R.lorries[0];
  el.querySelector('.lp-side').innerHTML=sideHtml(l);
  el.querySelector('.lp-body').innerHTML=editorHtml()+aiHtml(m)+listHtml(m)+leftHtml(m)+handlingHtml(m)+rulesHtml();
  show3d(l);
  if(keep){const n=el.querySelector(`[data-lp-f="${keep}"]`);if(n){n.focus();try{const v=n.value.length;n.setSelectionRange(v,v)}catch(_){}}}}
function show3d(l){
  const host=el.querySelector('.lp-3d');if(!host)return;
  if(!l){if(viewer)viewer.show(null);return}
  if(!viewer&&window.BMLorry3D&&window.BM3D){try{viewer=window.BMLorry3D.create(host,{theme:document.documentElement.dataset.theme==='dark'?'dark':'light',onPick:pick})}catch(e){viewer=null}}
  if(!viewer){host.innerHTML='<p class="pk-muted lp-nogl">3D is not available in this browser — the plan from above is below.</p>';return}
  const d=window.BMPackLorry.plan3d(l);d.title=`${U().One} ${l.no} · ${l.name}`;d.zoom=host.clientWidth<640?1.05:.8;d.shapes=true;   // every package in its own shape, with what is inside it   // tighter on a wide screen, the whole lorry on a phone
  const col=colOf(secsOf(memo.R));d.colors={};for(const st of l.stacks)for(const b of st.boxes)d.colors[b.sec||'—']=col(b.sec);
  // a short name on every stack (on top of it), the fragile ones marked
  d.tags=l.stacks.map(st=>({text:label(st),x:st.x+st.l/2,y:st.h+.04,z:st.y+st.w/2,cls:st.boxes.some(b=>b.rule==='alone')?'alone':'',prio:st.l*st.w*st.h}));   // the biggest keep their name when names would overlap
  pickInfo(null,l);
  if(host._shown===memo.key+'#'+l.no)return;const same=host._lorry===l.no+'|'+l.type;host._shown=memo.key+'#'+l.no;host._lorry=l.no+'|'+l.type;
  if(same)d.keepView=true;   // the same lorry, worked out again: the camera stays
  viewer.show(d);viewer.mode('load',false)}

/* what was clicked in 3D: the package, its size, weight and where it stands */
function pickInfo(key,l){const el2=el&&el.querySelector('.lp-pick');if(!el2)return;
  l=l||(memo&&memo.R.lorries.find(x=>x.no===sel));
  if(!key||!l){el2.innerHTML=l?`${U().One} ${l.no} · ${esc(l.name)}${l.V.fenceH>0?` · high fence ${m2(l.V.fenceH)} m`:''} — drag to turn · scroll to zoom · click a package`:'';return}
  let hit=null;for(const st of l.stacks)st.boxes.forEach((b,k)=>{if(b.label===key)hit={b,st,k}});if(!hit){el2.textContent='';return}
  const {b,st,k}=hit;
  el2.innerHTML=`<b>${esc(b.label)}</b> ${esc(b.desc||b.sec||'')} · ${m2(b.L)} × ${m2(b.W)} × ${m2(b.H)} m · ${n0(b.kg)} kg${b.est?' (estimated — not on the sheet)':''} · ${m2(st.x)}–${m2(st.x+st.l)} m from the front${st.boxes.length>1?` · ${k===0?'at the bottom':'on '+esc((st.at&&st.at[k].on>=0?st.boxes[st.at[k].on]:st.boxes[k-1]).label)} of a stack of ${st.boxes.length}`:''} · <em class="lp-rule ${b.rule}">${RULE_LABEL[b.rule]}</em>`}
function pick(key){pickInfo(key)}

async function askAI(){
  if(aiBusy)return;const m=compute(),R=m.R;
  if(!R.lorries.length&&!R.left.length){ctx.toast('Nothing to check yet');return}
  aiBusy=true;aiErr='';draw();
  const bodyOf=(m,R)=>{const pk=new Map();for(const b of m.B.bx){if(!pk.has(b.pid))pk.set(b.pid,{id:b.pid,n:0,type:b.ptype,sec:b.sec,desc:b.desc,dims:[b.L,b.W,b.H],kg:b.kg,rule:b.rule,items:b.items?b.items.split('; ').slice(0,5):[]});pk.get(b.pid).n++}
  return {label:ctx.list.label,packages:[...pk.values()],
    lorries:R.lorries.map(l=>({no:l.no,type:l.name,kg:l.kg,payMax:l.payMax,floor:pc(l.floor),len:pc(l.len),decides:l.decides,axles:l.axles.map(a=>`${a.unit==='prime mover'?'PM ':''}${a.name} ${t1(a.kg)}/${t1(a.limit)} t`).join(', '),packages:[...new Set(l.boxes.map(b=>b.pid))],
      free:`${m2(l.freeL)} m of deck and ${t1(l.freeKg)} t free`,stacked:l.stacks.filter(st=>st.boxes.length>1).map(st=>(st.levels||st.boxes.length)>1&&st.at?st.boxes.slice(1).map((b,k)=>b.pid+' on '+st.boxes[st.at[k+1].on].pid).join(', '):st.boxes.map(b=>b.pid).join(' on ')).slice(0,12).join('; ')})),
    types:R.types.filter(V=>V.on||R.lorries.some(l=>l.V===V)).map(V=>({id:V.id,name:V.name})),rated:!!R.rated,cost:R.cost||null,
    left:R.left.map(x=>({id:x.b.pid,why:x.why})),bound:R.bound?`${Math.max(R.bound.byKg,R.bound.byFloor,R.bound.byLength||0)} ${unit(2)} — ${R.bound.byKg} by weight, ${R.bound.byFloor} by floor (${R.bound.type})${R.bound.byLength?`, ${R.bound.byLength} by the deck length the wide packages need one behind the other`:''}`:'',
    fleet:R.types.filter(V=>V.on||R.lorries.some(l=>l.V===V)).map(V=>`${V.name}: deck ${m2(V.deckL)}x${m2(V.deckW)} m, load height ${m2(V.maxH)} m, carries ${t1(V.payMax)} t${V.fenceH>0?`, fence ${m2(V.fenceH)} m`:''}${V.rate?`, RM ${n0(V.rate)} a trip`:V.cost>0?`, trip cost ${V.cost} of a 40ft trip`:''}${V.count!=null?`, ${V.count} available`:''}`).join('; ')}};
  const body=bodyOf(m,R);
  // 1C85: with the stacking the AI corrected, the planner searches three times as long — kept when it is cheaper.
  // 1C89: the deeper search of the planner (deep: every lorry emptied and loaded again, not only the emptiest); and it runs
  // when the AI cannot answer too — the check still finds what a longer search saves
  // 1C95: the AI's changes did not hold, or saved nothing, and there is something left to save — it is told what the planner
  // found and looks once more; the new changes are kept only when the planner proves them better
  const again=async S=>{try{if(!((S.ai.moves||[]).length||(S.ai.retype||[]).length))return;
      const m2=compute(),R2=m2.R,t=aiTry(m2,S.ai);if(!t||t.none||(t.ok&&t.better&&!t.part))return;
      const least=R2.bound?Math.max(R2.bound.byKg,R2.bound.byFloor,R2.bound.byLength||0):0;if(R2.lorries.length<=1||(R2.lorries.length<=least&&!R2.rated))return;
      const plain=x=>String(x||'').replace(/<[^>]+>/g,'');
      const tried=[...(t.said||[]).map(x=>'proposed: '+plain(x)),...(t.dropped||[]).map(x=>'does not hold: '+plain(x)),t.whole?'all together: '+plain(t.whole):!t.ok?'result: does not hold — '+plain(t.why):!t.better?'result: it holds but saves nothing':'result: only the part listed as proposed holds'];
      aiSecond=true;draw();const r2=await ctx.api('/load-ai',{method:'POST',body:{...bodyOf(m2,R2),tried}});
      if(!r2||r2.error||!((r2.moves||[]).length||(r2.retype||[]).length))return;
      const P=window.BMPackLorry,A2={...S.ai,moves:r2.moves||[],retype:r2.retype||[],at:Date.now()+1},t2=aiTry(m2,A2);
      if(t2&&t2.ok&&t2.better&&(!t.ok||!t.better||P.scoreOf(t2.X)<P.scoreOf(t.X)-1)){Object.assign(S.ai,{moves:A2.moves,retype:A2.retype,at:A2.at,second:true});saveState()}aiTryMemo=null}
    catch(e){aiTryMemo=null}finally{aiSecond=false;memo=null}};
  const deeper=async S=>{try{aiDeep=true;draw();await new Promise(res=>setTimeout(res,40));const m2=compute(),P=window.BMPackLorry,D=P.optimize(m2.B.bx,m2.F,{ms:7500,deep:true});
      if(!D.left.length||D.left.length<=m2.R.left.length){if(P.scoreOf(D)<P.scoreOf(m2.R)-1)S.ai.deep=D.lorries.map(P.groupOf)}
      saveState();memo=null}catch(e){}finally{aiDeep=false}};
  try{let r;try{r=await ctx.api('/load-ai',{method:'POST',body})}catch(e){r={error:e.message||'The AI check did not answer'}}
    if(r.off||(r.error&&!r.tips)){aiErr=`${r.error||'The AI check is off'} — the planner searched three times as long on its own instead.`;aiOn=false;
      const S=state();S.ai={summary:'',tips:[],handling:[],moves:[],retype:[],planNo:R.lorries.length,at:Date.now(),solo:true};saveState();memo=null;await deeper(S);
      ctx.toast(S.ai.deep?'The planner found a cheaper plan — checked below':'The planner found nothing cheaper — the plan above is the best it has')}
    else{const S=state();S.ai={summary:r.summary||'',tips:r.tips||[],handling:r.handling||[],moves:r.moves||[],retype:r.retype||[],planNo:R.lorries.length,at:Date.now()};saveState();memo=null;
      await again(S);await deeper(S);
      const n=(r.handling||[]).length,k=(r.moves||[]).length+(r.retype||[]).length;
      ctx.toast(n||k?`AI check done — ${n?`${n} stacking rule${n>1?'s':''} corrected, the plan follows`:''}${n&&k?'; ':''}${k?`${k} change${k>1?'s':''} to the plan proposed — checked below`:''}`:'AI check done')}}
  catch(e){aiErr=e.message||'The AI check did not answer'}
  finally{aiBusy=false;draw()}}

function printSheet(){
  // 1C87: printed in black and white — no coloured blocks (each package is named on its block)
  const m=compute(),R=m.R,x=ctx.list;if(!R.lorries.length)return;const col=()=>'#ffffff',maxL=Math.max(...R.lorries.map(l=>l.V.deckL));
  const when=new Date().toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const lorry=l=>{
    return `<section><h2>${U().One} ${l.no} · ${esc(l.name)} <small>${l.n} packages · ${t1(l.kg)} t · ${decideSay(l).replace(/<[^>]+>/g,'')}</small></h2>${deckSvg(l,col,maxL)}
     <p class="ax">${l.axles.map(a=>`${a.unit==='prime mover'?'Prime mover ':''}${esc(a.name)} ${t1(a.kg)} / ${t1(a.limit)} t`).join(' · ')}</p>
     <table><thead><tr><th class="st">Step</th><th>Package</th><th>What</th><th>Size (m)</th><th class="r">kg</th><th>Stands on</th><th>Loaded</th></tr></thead><tbody>${runs(l).map(g=>`<tr><td class="st">${g.from}${g.to>g.from?'–'+g.to:''}</td><td><b>${esc(g.b.pid)}</b>${g.n>1?' ×'+g.n:''}</td><td>${esc(g.b.desc||g.b.sec||'')}${g.b.rule!=='stack'?` <i>(${RULE_LABEL[g.b.rule]})</i>`:''}</td><td>${m2(g.b.L)} × ${m2(g.b.W)} × ${m2(g.b.H)}</td><td class="r">${n0(g.kg)}</td><td>${g.on?esc(g.on.label||g.on.pid):'the deck'}</td><td>&#9744;</td></tr>`).join('')}</tbody></table>
     <p class="ord">Load from the front of the deck to the back${l.V.kind==='container'?' (the front wall first, the doors last)':''}, each stack from the bottom up.</p>
     <div class="sig"><div>Lorry no.</div><div>Driver</div><div>Loaded by</div></div></section>`};
  const html=`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Load sheet — ${esc(x.label)}</title><style>
   @page{size:A4;margin:12mm}
   body{font:12px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0d1726;margin:20px}h1{font-size:18px;margin:0}h2{font-size:14px;margin:16px 0 6px}h2 small{font-weight:500;color:#3a4a62}
   svg{width:100%;max-height:190px}.lp-deck{fill:#fff;stroke:#5b6a80}.lp-cab{fill:#fff;stroke:#5b6a80}.lp-cabt{fill:#3a4a62}.lp-door{fill:none;stroke:#3a4a62;stroke-width:3}.lp-st rect{fill:#fff!important;stroke:#0d1726!important;stroke-width:1.1}.lp-st text{fill:#0d1726!important;font-weight:800;font-family:ui-monospace,Consolas,monospace}.lp-in{stroke:#0d1726;stroke-width:.8;stroke-opacity:.6}
   .lp-fl{fill:none;stroke:#5b6a80;stroke-width:2.6;stroke-dasharray:6 3}.lp-ax circle{stroke:#0d1726;stroke-width:1.2;fill:#fff}.lp-ax.warn circle{fill:#9aa5b4}.lp-ax.bad circle{fill:#0d1726}.ax{margin:2px 0 6px;color:#3a4a62}
   table{width:100%;border-collapse:collapse}th,td{border:1px solid #9aabb6;padding:5px 6px;text-align:left;overflow-wrap:anywhere}th.r,td.r{text-align:right;font-variant-numeric:tabular-nums}th.st,td.st{width:44px;text-align:center;font-variant-numeric:tabular-nums;white-space:nowrap}.ord{margin:4px 0 0;color:#3a4a62;font-size:11px}section{break-inside:avoid;margin-bottom:14px}.sig{margin-top:14px;display:flex;gap:30px}.sig div{flex:1;border-top:1px solid #9fb0c6;padding-top:3px;color:#3a4a62}
   @media print{body{margin:10mm}}</style></head><body><div class="bm-brand" style="display:flex;align-items:center;gap:5mm;margin:0 0 4mm;padding-bottom:2.5mm;border-bottom:.4mm solid #1d4e89"><img data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy" style="height:13mm;width:auto;display:block"><b style="font:700 9pt/1.2 Arial,sans-serif;letter-spacing:.12em;color:#0f2a4a">BOILERMECH · LOAD SHEET</b></div><h1>Load sheet — ${esc(x.label)}</h1><p>${R.lorries.length} ${unit(R.lorries.length)}${R.rated&&R.cost?` · RM ${n0(R.cost)}`:''} · printed ${esc(when)}. The front of each lorry is on the left; the dots are the axles.</p>
   ${R.lorries.map(lorry).join('')}${R.left.length?`<h2>Not on a ${U().one}</h2><ul>${R.left.map(q=>`<li><b>${esc(q.b.label)}</b> — ${esc(q.why)}</li>`).join('')}</ul>`:''}</body></html>`;
  const w=window.open('','_blank');if(!w){ctx.toast('Allow pop-ups for this page to print the sheet');return}
  w.document.open();w.document.write(html);w.document.close();setTimeout(()=>{try{w.focus();w.print()}catch(_){}},350)}

function readField(t){const path=t.dataset.lpF,k=path.split('.')[0];if(!editing||!editing[+k])return;const rest=path.slice(k.length+1);
  let v=t.type==='checkbox'?t.checked:t.value.trim();
  if(t.type!=='checkbox'&&!/(^|\.)name$/.test(rest)){v=v===''?null:Number(v.replace(/,/g,''));if(v!=null&&!isFinite(v))v=t.value}
  setPath(editing[+k],rest,v)}
function blank(kind){return kind==='semi'?{id:'',name:'New trailer',kind:'semi',on:true,count:null,rate:null,deckL:12.19,deckW:2.44,maxH:2.6,deckY:1.45,gross:41000,tare:7200,kingpin:.9,axles:[{name:'BG1',limit:7000,x:8.58},{name:'BG2',limit:7000,x:9.89},{name:'BG3',limit:7000,x:11.2}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}}
  :{id:'',name:'New lorry',kind:'rigid',on:true,count:null,rate:null,deckL:7.3,deckW:2.4,maxH:2.5,deckY:1.25,gross:21000,tare:9000,tareFront:.45,axles:[{name:'BG1',limit:6000,x:-1.1},{name:'BG2',limit:8000,x:4.6},{name:'BG3',limit:8000,x:5.9}]}}
async function saveFleet(){
  if(!editing||saving)return;for(const t of editing){const V=window.BMPackLorry.vehicle(t);if(V.problem){editErr=`${t.name}: ${V.problem}`;return draw()}}
  saving=true;editErr='';draw();
  try{const r=await fetch('/api/quotation-board/lorry-fleet',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({fleet:editing.map(t=>{const c=Object.assign({},t);delete c._rateFrom;return c})})});
    const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||'The lorry types could not be saved ('+r.status+')');
    fleet=d.fleet;fleetMeta={at:d.savedAt||'',by:d.savedBy||''};editing=null;memo=null;ctx.toast('Lorry types saved — for everybody')}
  catch(e){editErr=e.message}finally{saving=false;draw()}}

function onClick(e){
  const t=e.target.closest('button,[data-lp-sel],summary');if(!t||!el.contains(t))return;const d=t.dataset;
  if(t.tagName==='SUMMARY'&&t.parentElement.classList.contains('lp-hand')){store.set('bm.lp.handOpen',t.parentElement.open?'':'1');return}
  if(d.lpMode){store.set('bm.lp.mode',d.lpMode);memo=null;sel=1;editing=null;const h=el.querySelector('.lp-3d');if(h)h._shown=null;return draw()}
  if(d.lpView){store.set('bm.lp.view',d.lpView);memo=null;return draw()}
  if(d.lpSel){sel=+d.lpSel;draw();if(!t.closest('.lp-strip')){const v=el.querySelector('.lp-view');if(v&&v.scrollIntoView)v.scrollIntoView({behavior:'smooth',block:'nearest'})}return}
  if(d.lpType){const on=offMap(),cur=fleetNow().find(x=>x.id===d.lpType);if(!cur)return;on[d.lpType]=!cur.on;store.set(isC()?'bm.lp.con':'bm.lp.on',JSON.stringify(on));memo=null;if(ctx.changed)ctx.changed();return draw()}
  if(d.lpCam){if(viewer)viewer.view(d.lpCam);el.querySelectorAll('[data-lp-cam]').forEach(b=>b.setAttribute('aria-pressed',String(b===t)));return}
  if(d.lpReplay!==undefined){if(viewer)viewer.replay();return}
  if(d.lpAi!==undefined){askAI();return}
  if(d.lpPrint!==undefined){printSheet();return}
  if(d.lpEdit!==undefined){editing=editing?null:baseFleet();editErr='';draw();if(editing){const n=el.querySelector('#lpEdit');if(n&&n.scrollIntoView)n.scrollIntoView({behavior:'smooth',block:'start'})}return}
  if(d.lpCancel!==undefined){editing=null;editErr='';return draw()}
  if(d.lpTypical!==undefined){editing=JSON.parse(JSON.stringify(window.BMPackLorry.FLEET));editErr='';return draw()}
  if(d.lpSave!==undefined){saveFleet();return}
  if(d.lpAdd){editing.push(blank(d.lpAdd));return draw()}
  if(d.lpDel!=null&&d.lpDel!==''){if(editing.length<2){editErr='Keep at least one lorry type';return draw()}editing.splice(+d.lpDel,1);return draw()}
  if(d.lpKind){const t2=editing[+d.lpKind];if(t2.kind===d.r)return;const b=blank(d.r),L=num(t2.deckL)||b.deckL,r2=v=>Math.round(v*100)/100;
    // the axles where they usually are on a deck of this length (the plate's figures are then typed in)
    const ax=d.r==='semi'?[L-3.61,L-2.3,L-.99]:[-1.1,L*.63,L*.63+1.3];b.axles.forEach((a,i)=>{if(ax[i]!=null)a.x=r2(ax[i])});
    editing[+d.lpKind]=Object.assign(b,{id:t2.id,name:t2.name,deckL:L,deckW:t2.deckW,maxH:t2.maxH,on:t2.on,count:t2.count,rate:t2.rate,fenceH:t2.fenceH,overFence:t2.overFence});return draw()}
  if(d.lpAxadd){const t2=editing[+d.lpAxadd];const last=(t2.axles||[])[t2.axles.length-1]||{x:5,limit:7000};t2.axles.push({name:'BG'+(t2.axles.length+1),limit:last.limit,x:Math.round((num(last.x)+1.31)*100)/100});return draw()}
  if(d.lpAxdel){const [k,i]=d.lpAxdel.split('.').map(Number);editing[k].axles.splice(i,1);return draw()}
  if(d.lpRule!=null){const S=state();if(d.r)S.user[d.lpRule]=d.r;else delete S.user[d.lpRule];saveState();memo=null;return draw()}
  if(d.lpUndoai){const S=state(),b=compute().B.bx.find(x=>x.pid===d.lpUndoai);if(b)S.user[d.lpUndoai]=b.autoRule;saveState();memo=null;return draw()}
  if(d.lpAiuse!==undefined){const m=compute(),S=state(),t=aiTry(m,S.ai);if(!t||!t.ok||!t.better)return draw();
    S.pin={groups:t.groups,at:Date.now(),mode:mode(),from:'AI'};pinLost='';saveState();memo=null;sel=1;draw();if(ctx.changed)ctx.changed();
    ctx.toast(`${t.deep?'The longer search\'s plan':'The AI plan'} is used — ${t.X.lorries.length} ${unit(t.X.lorries.length)}`);return}
  if(d.lpUnpin!==undefined){const S=state();S.pin=null;pinLost='';saveState();memo=null;sel=1;draw();if(ctx.changed)ctx.changed();ctx.toast("The planner's own plan again");return}}
function onInput(e){const t=e.target;if(!t.dataset||!t.dataset.lpF)return;readField(t);draw()}
function onKey(e){const t=e.target;if((e.key==='Enter'||e.key===' ')&&t.classList&&t.classList.contains('lp-c')){e.preventDefault();t.click()}}

function render(host,c){
  ctx=c;if(!c||!c.list){host.innerHTML='';return}
  if(el!==host||!host.querySelector('.lp-top')){
    if(viewer){try{viewer.dispose()}catch(_){}viewer=null}
    el=host;host.innerHTML=`<div class="lp"><section class="pk-card lp-top"></section><section class="pk-card lp-view" hidden><div class="lp-stripw"></div><div class="lp-vgrid"><div class="lp-3dw"><div class="lp-3d"></div>
      <div class="lp-vctl" role="group" aria-label="Look at the lorry"><span class="pkl-seg sm">${[['hero','3/4'],['side','Side'],['top','Top'],['back','Back']].map(([v,t])=>`<button type="button" data-lp-cam="${v}" aria-pressed="${v==='hero'}">${t}</button>`).join('')}</span><button type="button" class="pk-btn sm" data-lp-replay title="Load it again, package by package">Replay loading</button></div>
      <p class="lp-pick" aria-live="polite">Drag to turn · scroll to zoom · click a package</p></div><div class="lp-side"></div></div></section><div class="lp-body"></div></div>`;
    if(!host._lp){host._lp=true;host.addEventListener('click',onClick);host.addEventListener('change',onInput);host.addEventListener('input',e=>{if(e.target.dataset&&e.target.dataset.lpF&&e.target.type!=='checkbox')readField(e.target)});host.addEventListener('keydown',onKey)}}
  loadFleet();loadQuotes();draw()}
function active(on){if(viewer)try{viewer.active(!!on)}catch(_){}}

/* the short answer for the Overview page: how many lorries, of which types (the same rules, a shorter search) */
function quick(list,plan,later,cb,kind){
  if(!list||!window.BMPackLorry||!window.BMPackLoad)return null;
  if(cb)onData=cb;loadFleet();loadQuotes();
  const bx=boxesFor(list,plan||null,later instanceof Set?later:null);if(!bx.length)return null;
  // the very plan the Load plan page shows (kept, so the page opens at once)
  const F=fleetNow(kind||'lorry'),o=sum(planFor(list,bx,F,kind||'lorry'));return o}
/* the same for containers (the Overview and the Combine page say how many, and of which sizes) */
function quickC(list,plan,later){return quick(list,plan,later,null,'container')}
function sum(R){const by=new Map();for(const V of R.types)for(const l of R.lorries)if(l.V.id===V.id)by.set(l.name,(by.get(l.name)||0)+1);
  return {n:R.lorries.length,types:[...by].map(([k,v])=>v+' × '+k).join(' + '),left:R.left.length,least:R.bound?Math.max(R.bound.byKg,R.bound.byFloor,R.bound.byLength||0):null}}

window.BMLoadPlanPage={render,active,quick,quickC,_test:{compute:()=>compute(),deckSvg,setPath}};
})();
