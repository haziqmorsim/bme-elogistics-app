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
   1D66 (asked): the same planner twice. "AI advice" (mode 'container') says how many containers the list needs, how many of them high cubes, open tops or flat
   racks, and why; "Load plan" (mode 'lorry') says how the lorries are loaded. The plan is worked out in workers, the page never waits for it. "Save this plan"
   keeps it for everybody (packing_advice.py); "Undo save" takes it off, and the AI check then goes on from it, so it only ever gets better.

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
function stateOf(l){l=l||'';if(!ST.has(l))ST.set(l,{ai:jget('bm.lp.ai.'+l,null),user:jget('bm.lp.rules.'+l,{}),pins:jget('bm.lp.pins.'+l,null)||{}});return ST.get(l)}
function state(){return stateOf(ctx.list&&ctx.list.label)}
function saveState(){const l=ctx.list.label,S=state();store.set('bm.lp.rules.'+l,JSON.stringify(S.user));store.set('bm.lp.ai.'+l,JSON.stringify(S.ai));store.set('bm.lp.pins.'+l,JSON.stringify(S.pins||{}))}
const mode=()=>ctx&&ctx.mode==='container'?'container':'lorry';
const isC=()=>mode()==='container';
/* 1D66 · the plans saved for everybody: {list label: {id, container:{groups, on, rules, handling, view, without, sum, savedAt, savedBy}, lorry:{…}}} */
const SV=new Map();
const savedOf=(l,k)=>{const v=SV.get(l||'');return v&&v[k||mode()]||null};
function setSaved(all){for(const [l,v] of Object.entries(all||{}))SV.set(l,v||{});memo=null}
const CHECKED=new Map();   // list + mode → what the last AI check said: {from, to, n, better, at}
const U=()=>isC()?{one:'container',many:'containers',One:'Container',Many:'Containers'}:{one:'lorry',many:'lorries',One:'Lorry',Many:'Lorries'};
const unit=n=>n===1?U().one:U().many;
const offMap=()=>jget(isC()?'bm.lp.con':'bm.lp.on',{});   // this person's own choice of which types to use (the fleet says the default)

/* ── the lorry types ── */
async function loadFleet(){if(fleetAsked)return;fleetAsked=true;
  try{const r=await fetch('/api/quotation-board/lorry-fleet',{credentials:'same-origin',cache:'no-store'});const d=await r.json().catch(()=>({}));
    if(r.ok){fleet=Array.isArray(d.fleet)&&d.fleet.length?d.fleet:null;fleetMeta={at:d.savedAt||'',by:d.savedBy||''};fresh();told()}}catch(e){}}
async function loadQuotes(){if(quotes)return;quotes=[];
  try{const r=await fetch('/api/quotation-lorry-quotes',{credentials:'same-origin',cache:'no-store'});if(!r.ok)return;const d=await r.json().catch(()=>({}));quotes=Array.isArray(d.quotes)?d.quotes:Array.isArray(d)?d:[];fresh();told()}catch(e){}}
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
function fleetNow(kind){const c=kind?kind==='container':isC(),on=jget(c?'bm.lp.con':'bm.lp.on',{});if(c)return window.BMPackLorry.CONTAINERS.map(t=>{t=Object.assign({},t);if(on[t.id]!=null&&!t.open)t.on=!!on[t.id];return t});return baseFleet().map(t=>{if(on[t.id]!=null)t.on=!!on[t.id];const r=rateOf(t);t.rate=r?r.rate:null;t._rateFrom=r?r.from:'';return t})}

/* ── the packages as boxes, with their stacking rule ── */
function boardPlan(){const B=ctx.board&&ctx.board();try{if(B&&B.planOf){const p=B.planOf(ctx.list);if(p)return p}}catch(e){}return ctx.list.plan||null}
function pendingGuests(plan){
  if(store.get('bm.lp.view','now')!=='after')return [];
  try{const E=window.BMPackCombine&&window.BMPackCombine._test&&window.BMPackCombine._test.engine;if(!E)return [];
    const skip=new Set(jget('bm.combine.skip.'+ctx.list.label,[]));return E(ctx.list,plan).steps.filter(s=>!skip.has(s.id)).flatMap(s=>s.guests)}catch(e){return []}}
function boxes(){
  const plan=boardPlan(),sv=savedOf(ctx.list.label);
  if(sv){const without=outOf(ctx.list,sv);return {bx:boxesFor(ctx.list,plan,without,sv),without,sv}}
  const without=new Set([...(ctx.later instanceof Set?ctx.later:[]),...pendingGuests(plan)]);
  return {bx:boxesFor(ctx.list,plan,without),without}}
/* the packages a saved plan was made without (combined into others, or shipped later), by their number */
function outOf(x,sv){const no=new Set(sv.without||[]),out=new Set();(x.packages||[]).forEach((p,i)=>{if(no.has(String(p.id||'#'+(i+1))))out.add(i)});return out}
/* the packages as boxes with their stacking rule (you > AI > what it is) — the same for the page and the Overview */
function boxesFor(x,plan,without,sv){
  const L=window.BMPackLoad,P=window.BMPackLorry,S=sv?{user:sv.rules||{},ai:{handling:sv.handling||[]}}:stateOf(x.label);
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
/* 1D66 · the planner runs in workers (a thread of its own): the page opens at once and never stands still, whatever the size of the list. null: it is being
   worked out; the page is drawn again when it is there (a 'bm-loadplan' event tells the other pages) */
const canWork=()=>typeof Worker!=='undefined'&&typeof Blob!=='undefined'&&typeof URL!=='undefined'&&!!URL.createObjectURL;
const CORES=()=>Math.max(1,Math.min(3,((typeof navigator!=='undefined'&&navigator.hardwareConcurrency)||2)-1));
function lorryUrl(){const h=window.BM_AH&&window.BM_AH['packing_lorry.js'];return new URL('packing_lorry.js?v=1D66'+(h?'.h'+h:''),document.baseURI||location.href).href}
/* one search: opt as for optimize(); cb(R or null). Returns {stop} */
function search(bx,F,opt,cb){let w=null,over=false;const end=R=>{if(over)return;over=true;try{w&&w.terminate()}catch(_){}cb(R)};
  try{w=new Worker(URL.createObjectURL(new Blob([`importScripts(${JSON.stringify(lorryUrl())});
onmessage=e=>{try{postMessage({R:self.BMPackLorry.optimize(e.data.bx,e.data.F,e.data.opt)})}catch(err){postMessage({err:String(err)})}}`],{type:'text/javascript'})));
    w.onmessage=e=>end((e.data||{}).R||null);w.onerror=()=>end(null);
    w.postMessage({bx:bx.map(b=>Object.assign({},b)),F:JSON.parse(JSON.stringify(F)),opt})}
  catch(_){setTimeout(()=>end(null),0)}
  return {stop:()=>{over=true;try{w&&w.terminate()}catch(_){}}}}
const WAIT=new Map(),QUEUE=[];let running=0;
const keep=(key,R)=>{if(RC.size>24)RC.delete(RC.keys().next().value);RC.set(key,R)};
/* something was worked out: drawn again only when it changes what this page shows (the 3D is not built twice for nothing) */
function fresh(all){const was=memo&&memo.R,open=el&&ctx&&ctx.list&&el.isConnected&&!el.closest('[hidden]');memo=null;if(!open)return;
  let now=null;try{now=compute().R}catch(_){}if(!all&&was&&now===was&&store.get('bm.lp.ways','')!=='1')return;draw()}
function news(all){fresh(all);told();try{document.dispatchEvent(new CustomEvent('bm-loadplan'))}catch(_){}}
function nextJob(){while(running<2&&QUEUE.length){const j=QUEUE.shift();running++;
  search(j.bx,j.F,j.bx.length<=90?{ms:5000,deep:true}:{ms:2500},R=>{running--;if(!R){try{R=window.BMPackLorry.optimize(j.bx,j.F,{ms:2500})}catch(_){R=null}}   // no worker after all: here
    if(R)keep(j.key,R);WAIT.delete(j.key);if(!R)WAIT.set(j.key,'failed');news();nextJob()})}}
function planOf(key,bx,F,first){const R=RC.get(key);if(R)return deepPlan(key,bx,F,R)||R;
  if(!canWork()){const Q=window.BMPackLorry.optimize(bx,F,{ms:2500});keep(key,Q);return deepPlan(key,bx,F,Q)||Q}
  if(WAIT.get(key)==='failed')throw new Error('no plan');
  if(!WAIT.has(key)){const j={key,bx,F};WAIT.set(key,j);if(first)QUEUE.unshift(j);else QUEUE.push(j);nextJob()}
  else if(first){const j=WAIT.get(key),i=QUEUE.indexOf(j);if(i>0){QUEUE.splice(i,1);QUEUE.unshift(j)}}
  return null}
/* 1C87, 1D66 · a longer search in the background, on as many processor cores as there are to spare, each from another starting point. When one finds a plan that
   costs less, that plan is shown, checked again here exactly like any plan (BMPackLorry.fixed). Kept on this device for the same list and types. */
/* what a plan leaves out (not enough lorries of the types that carry it): the same may be left out when it is opened again */
const leftOf=R=>({left:new Set(((R&&R.left)||[]).map(x=>window.BMPackLorry.boxKey(x.b)))});
const DEEP=new Map();let deepRun=null;
const hashOf=t=>{let h=2166136261>>>0;for(let i=0;i<t.length;i++){h^=t.charCodeAt(i);h=Math.imul(h,16777619)>>>0}return h.toString(36)};
const DK=key=>'bm.lp.deep11.'+hashOf(key);   // 1D82: looked for again with the better search
function deepPlan(key,bx,F,R){let d=DEEP.get(key);
  if(!d){const kept=jget(DK(key),null);if(kept&&Array.isArray(kept.groups)){d={groups:kept.groups,runs:kept.runs||1,state:'done'};DEEP.set(key,d)}}
  if(!d||!d.groups)return null;
  if(d.X===undefined){const P=window.BMPackLorry;let X=null;try{X=P.fixed(bx,F,d.groups,leftOf(R))}catch(_){X=null}
    d.X=X&&X.ok&&X.left.length<=R.left.length&&P.scoreOf(X)<P.scoreOf(R)-1e-6?Object.assign(X,{deep:{from:R.lorries.length,cost0:R.cost}}):null}
  return d.X}
/* several searches at once; the best of them. from: the plan they begin with. cb(best plan or null, how many ran) */
function many(bx,F,o,cb){const P=window.BMPackLorry,n=o.n||CORES(),out=[];let left=n;
  const L=[...Array(n)].map((_,k)=>search(bx,F,{ms:o.ms||30000,deep:true,seed:o.seed+k*7919,from:o.from||undefined},R=>{if(R)out.push(R);if(--left)return;
    out.sort((a,b)=>a.left.length-b.left.length||P.scoreOf(a)-P.scoreOf(b));cb(out[0]||null,out.length)}));
  return {stop:()=>L.forEach(x=>x.stop())}}
function keepDeep(key,groups,runs){DEEP.set(key,{groups,runs,state:'done'});try{store.set(DK(key),JSON.stringify({groups,runs,at:Date.now()}))}catch(_){}}
/* the search in the background rests: its plan is not needed any more */
function restDeep(){if(!deepRun)return;deepRun.stop();const d=DEEP.get(deepRun.key);if(d&&d.state==='running'){if(d.groups)d.state='done';else DEEP.delete(deepRun.key)}deepRun=null}
function startDeep(key,bx,F){
  if(DEEP.has(key)||!canWork()||!window.BMPackLorry||!window.BMPackLorry.boxKey||aiBusy)return;
  restDeep();
  DEEP.set(key,{state:'running'});
  // 1D82 (asked: the best plan): up to three rounds on every core there is to spare, each goes on from the best plan so far. It ends when a round finds nothing better, or when no
  // plan can do with less
  const P=window.BMPackLorry,round=(n,from,had)=>{const r=many(bx,F,{seed:12345+n*104729,from},R=>{if(deepRun!==r)return;deepRun=null;if(!R){if(n)DEEP.get(key).state='done';else DEEP.set(key,{state:'failed'});return news(true)}
      const now=P.scoreOf(R),better=now<had-1e-6,groups=better?R.lorries.map(l=>P.groupOf(l)):from;if(better)keepDeep(key,groups,n+1);
      if(n<2&&better&&R.lorries.length>1&&(R.rated||R.lorries.length>P.leastOf(R.bound))){DEEP.get(key).state='running';round(n+1,groups,now)}else DEEP.get(key).state='done';news(true)});
    r.key=key;deepRun=r};
  round(0,null,Infinity)}
/* 1C83 · the plan of a list: the AI's plan when it was chosen (Use the AI plan) and still holds for the packages and the
   lorry types as they are now — checked again every time; otherwise the planner's own */
let pinLost='';const LOST=new Map();   // list + mode → why the saved plan is not shown
function planFor(list,bx,F,kind,o){const S=stateOf(list.label),k=kind||mode(),pin=S.pins[k],P=window.BMPackLorry,sv=o&&o.sv;
  if(sv&&P.fixed){const on=new Set(sv.on||[]),FS=F.map(t=>Object.assign({},t,{on:on.size?on.has(t.id):t.on})),key='sv|'+planKey(list,bx,FS)+'|'+sv.savedAt;
    let X=RC.get(key);if(!X){try{X=P.fixed(bx,FS,sv.groups,{left:new Set(sv.left||[])})}catch(_){X={ok:false,why:'the list changed'}}keep(key,X)}
    if(X.ok){X.saved=sv;return X}
    LOST.set(list.label+'|'+k,X.why||'the list changed');return null}
  if(pin&&Array.isArray(pin.groups)&&P.fixed){const key='pin|'+planKey(list,bx,F)+'|'+pin.at;
    let X=RC.get(key);if(!X){X=P.fixed(bx,F,pin.groups,{left:new Set(pin.left||[])});keep(key,X)}
    if(X.ok){X.pinned=pin;return X}
    delete S.pins[k];try{store.set('bm.lp.pins.'+list.label,JSON.stringify(S.pins))}catch(_){}pinLost=`The plan chosen earlier no longer holds (${X.why}). The planner's own plan is shown again.`}
  return planOf(planKey(list,bx,F),bx,F,o&&o.first)}
function compute(){
  const F=fleetNow(),S=state(),k=mode();let B=boxes(),R=null;
  if(B.sv){R=planFor(ctx.list,B.bx,F,k,{sv:B.sv});if(!R){const without=new Set([...(ctx.later instanceof Set?ctx.later:[]),...pendingGuests(boardPlan())]);B={bx:boxesFor(ctx.list,boardPlan(),without),without,lost:LOST.get(ctx.list.label+'|'+k)}}}
  const key=planKey(ctx.list,B.bx,F)+'|'+k+'|'+(B.sv?B.sv.savedAt:S.pins[k]?S.pins[k].at:'');
  if(memo&&memo.key===key&&memo.R)return memo;
  if(!R)R=planFor(ctx.list,B.bx,F,k,{first:true});
  memo={key,R,F,B};if(R&&sel>R.lorries.length)sel=1;return memo}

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

const when=t=>{const d=new Date(t);return isNaN(d)?'':d.toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const mayEdit=()=>!(el&&el.closest('.pk-ro'));
const canSave=()=>!!(ctx&&ctx.savedId);
/* 1D66 · one line over the plan: is it saved, by whom, and what to do next. Saved: "Undo save", then the AI check may look for a better one */
function saveBar(m){const R=m.R,sv=R&&R.saved,k=CHECKED.get(ctx.list.label+'|'+mode()),n=R?R.lorries.length:0,ed=mayEdit();
  const said=k&&!sv&&!aiBusy?k.better?`<p class="la-said good"><b>The AI check found a better plan${k.to<k.from?`: ${k.to} ${unit(k.to)} instead of ${k.from}`:`: ${esc(k.types)}`}.</b> Every package was placed and checked again.</p>`
    :`<p class="la-said"><b>The AI check found nothing better.</b> The best plan is still ${n} ${unit(n)}${k.runs>1?`, after ${k.runs} checks`:''}.</p>`:'';
  if(aiBusy)return `<div class="la-bar busy" role="status"><i class="la-spin" aria-hidden="true"></i><span><b>AI check is looking for a better plan.</b> <span class="la-sec">${chkText()}</span> You can use the page meanwhile.</span><button type="button" class="pk-btn sm" data-lp-stop>Stop</button></div>`;
  if(sv)return `<div class="la-bar ok"><span><b>Saved by ${esc(sv.savedBy||'someone')}</b>, ${esc(when(sv.savedAt))}. Everybody who opens ${esc(ctx.list.label)} sees this plan.</span>${ed?`<button type="button" class="pk-btn" data-lp-unsave ${saving?'disabled':''} title="Takes the saved plan off. You can then run the AI check again">Undo save</button>`:''}</div>`;
  const lost=m.B.lost?savedOf(ctx.list.label):null;
  const L0=lost?`<p class="la-said warn"><b>The plan saved by ${esc(lost.savedBy||'someone')} on ${esc(when(lost.savedAt))} no longer fits.</b> ${esc(String(m.B.lost).replace(/\blorry\b/g,U().one).replace(/\blorries\b/g,U().many).replace(/ on the deck of a /,isC()?' in a ':' on the deck of a ').replace(/^./,c=>c.toUpperCase()))}. This is a new plan. Save it to replace the old one.</p>`:'';
  return `${L0}${said}${ed&&n?`<div class="la-bar"><span>${canSave()?`Happy with this plan? Save it, and everybody who opens ${esc(ctx.list.label)} sees it.`:'Save the packing list first. Then its plan can be saved for everybody.'}</span><button type="button" class="pk-btn" data-lp-ai title="Looks longer for a plan with fewer or cheaper ${U().many}">AI check</button><button type="button" class="pk-btn pk-primary" data-lp-savep ${saving||!canSave()?'disabled':''}>${saving?'Saving…':'Save this plan'}</button></div>`:''}`}
/* how many of each type, in the order of the types */
function mixOf(R){const by=new Map();for(const V of R.types)for(const l of R.lorries)if(l.V.id===V.id){if(!by.has(V.id))by.set(V.id,{V,L:[]});by.get(V.id).L.push(l)}return [...by.values()]}
const short=(L,n)=>{const a=[...new Set(L)];return a.length>n?`${a.slice(0,n).join(', ')} and ${a.length-n} more`:a.join(', ')};
/* why this many of a container type: what is in them that needs it */
function whyType(g,R){const V=g.V,L=g.L,n=L.length,gp=window.BMPackLorry.CONTAINERS.find(c=>c.id==='c40').doorH;
  if(V.open){const out=L.flatMap(l=>l.boxes),wide=out.filter(b=>Math.min(b.L,b.W)>V.deckW+.001||b.H>V.gaugeH+.001);
    return `For ${esc(short(out.map(b=>b.pid),4))}: too ${out.some(b=>Math.min(b.L,b.W)>2.34)?'wide':'high'} for a container door.${wide.length?' Out of gauge: ask the carrier for a price first.':''}`}
  if(V.innerH>2.5){const tall=L.flatMap(l=>l.boxes).filter(b=>b.H>gp),st=L.filter(l=>Math.max(...l.stacks.map(q=>q.h))>gp-.02).length;
    return tall.length?`${esc(short(tall.map(b=>b.pid),4))} ${tall.length>1?'are':'is'} higher than the door of a 40' GP (${m2(gp)} m).${L.some(l=>!l.boxes.some(b=>b.H>gp))?' In the others the stacks are higher than a 40\' GP takes.':''}`:st?`${st===n?(n>1?'Their':'Its'):st+' of their'} stacks are higher than a 40' GP takes (${m2(gp)} m), so more fits in.`:'What is in them needs the extra height.'}
  if(V.deckL<8)return `For what is left over: a 40ft would stand half empty.`;
  return `Packages and stacks up to ${m2(gp)} m high.`}
function factsLine(m){const R=m.R,L=R.lorries.filter(l=>!l.V.open),av=(f)=>L.length?pc(L.reduce((a,l)=>a+f(l),0)/L.length):'';
  const cbm=m.B.bx.reduce((a,b)=>a+b.L*b.W*b.H,0);
  return `<p class="la-facts"><span><b>${n0(m.B.bx.length)}</b> packages</span><span><b>${n0(cbm)}</b> m³</span><span><b>${t1(m.B.bx.reduce((a,b)=>a+b.kg,0))}</b> t</span>${L.length?`<span>floor used <b>${av(l=>l.floor)}</b></span><span>weight used <b>${av(l=>l.kgPct)}</b></span>`:''}</p>`}
/* the other ways to ship it: one container size only. Worked out when it is opened */
const WAYS=[['c40h',"Only 40' HC"],['c40',"Only 40' GP"],['c20',"Only 20' GP"]];
/* the plan shown, tried with that one size in the place of the others (every rule checked): a size is never said to need more containers than it does; and when one size
   alone does better than the plan shown, that is the plan */
function sameShape(m,F,id,R){const P=window.BMPackLorry,key=planKey(ctx.list,m.B.bx,F);
  try{const X=P.fixed(m.B.bx,F,m.R.lorries.map(l=>P.groupOf(l)).map(g=>P.CONTAINERS.some(c=>c.id===g.type&&c.open)?g:{...g,type:id}),leftOf(m.R));
    if(X.ok&&X.left.length<=R.left.length&&P.scoreOf(X)<P.scoreOf(R)-1){keepDeep(key,X.lorries.map(l=>P.groupOf(l)),1);return planOf(key,m.B.bx,F)||R}
    if(!m.R.saved&&!m.R.pinned&&F.find(t=>t.id===id&&m.F.some(q=>q.id===id&&q.on))&&!R.left.length&&P.scoreOf(R)<P.scoreOf(m.R)-1){const k0=planKey(ctx.list,m.B.bx,m.F);keepDeep(k0,R.lorries.map(l=>P.groupOf(l)),((DEEP.get(k0)||{}).runs||0)+1);setTimeout(()=>news(true),0)}}catch(_){}
  return R}
function waysHtml(m){const open=store.get('bm.lp.ways','')==='1',n=m.R.lorries.length;let rows='';
  const long=m.B.bx.filter(b=>!b.oog&&b.L>5.898&&b.L<=12.032);
  if(open)rows=WAYS.map(([id,name])=>{if(id==='c20'&&long.length)return `<tr><td>${name}</td><td class="r" colspan="2">not possible: ${esc(short(long.map(b=>b.pid),3))} ${new Set(long.map(b=>b.pid)).size>1?'are':'is'} longer than 5.90 m</td></tr>`;const F=m.F.map(t=>Object.assign({},t,{on:t.id===id}));let R=null,bad=false;try{R=planOf(planKey(ctx.list,m.B.bx,F),m.B.bx,F)}catch(_){bad=true}
    if(R)R=sameShape(m,F,id,R);
    if(!R)return `<tr><td>${name}</td><td class="r" colspan="2">${bad?'could not be worked out':'<i class="la-spin sm" aria-hidden="true"></i> working it out'}</td></tr>`;
    const d=R.lorries.length-n,x=mixOf(R).filter(g=>g.V.id!==id).map(g=>`${g.L.length} × ${g.V.name}`);
    return `<tr><td>${name}${x.length?`<small>and ${esc(x.join(', '))} for what does not go in</small>`:''}</td><td class="r"><b>${R.lorries.length}</b></td><td class="r">${d>0?`${d} more`:d<0?`${-d} fewer`:'the same'}${R.left.length?`, ${R.left.length} left out`:''}</td></tr>`}).join('');
  return `<details class="la-ways"${open?' open':''}><summary>Compare with one container size only</summary>${open?`<table class="pk-table"><thead><tr><th>Way</th><th class="r">Containers</th><th class="r">Against this plan</th></tr></thead><tbody><tr class="me"><td>This plan<small>${esc(sum(m.R).types)}</small></td><td class="r"><b>${n}</b></td><td class="r"></td></tr>${rows}</tbody></table>`:''}</details>`}
function topHtml(m){
  const R=m.R,L=R.lorries,b=R.bound,n=L.length,P=window.BMPackLorry;
  const least=b?P.leastOf(b):null,isLeast=least!=null&&n<=least;
  const tight=L.filter(l=>l.worst&&l.worst.pct>.97),nl=R.left.length;
  const est=m.B.bx.filter(x=>x.est),sp=L.filter(l=>l.auto),wide=L.filter(l=>l.wide&&l.wide.length),S=state(),pin=R.pinned;
  // 1C85: no sentences — only what needs doing, as short marks (the details are where they belong: Not on a lorry, the
  // lorry itself, How each package may be stacked)
  const chips=[];
  if(pin&&pin.from==='AI')chips.push(`<span class="lp-c ai">AI plan in use</span><button type="button" class="pkc-link" data-lp-unpin>Back to the planner's plan</button>`);
  else if(pinLost&&!R.saved)chips.push(`<span class="lp-c warn" title="${esc(pinLost)}">The plan chosen earlier no longer holds</span>`);
  if(n&&isLeast)chips.push(`<span class="lp-c good" title="${esc(leastSay(b))}">✓ The least possible</span>`);
  {const dk=DEEP.get(planKey(ctx.list,m.B.bx,m.F));
   if(R.deep&&R.deep.from>n)chips.push(`<span class="lp-c good" title="A longer search found a plan that costs less; every ${U().one} checked again">✓ Improved by a longer search: ${R.deep.from} → ${n} ${U().many}</span>`);
   if(dk&&dk.state==='running'&&!pin&&!R.saved&&!aiBusy)chips.push(`<span class="lp-c" title="The planner keeps looking for a better plan in the background. The page can be used meanwhile">Still looking for a better plan…</span>`)}
  if(est.length)chips.push(`<span class="lp-c warn" title="${esc(est.map(x=>x.label).join(', '))}: planned at the size of the packages of the same kind. Enter the real size">${est.length} without a size (est.)</span>`);
  if(wide.length&&!isC())chips.push(`<span class="lp-c info" title="${esc(wide.flatMap(l=>l.wide).join(', '))}: wider than the deck">Permit · ${unit(wide.length)} ${wide.map(l=>l.no).join(', ')}</span>`);
  if(tight.length&&!isC())chips.push(`<span class="lp-c info" title="Load it as drawn: the place along the deck matters">Axles near the limit · ${tight.map(l=>l.no).join(', ')}</span>`);
  if(sp.length&&!isC())chips.push(`<span class="lp-c info" title="${esc(sp.map(l=>l.name+' for '+l.needs.map(x=>x.id).join(', ')).join('; '))}">${sp.length} special ${unit(sp.length)}</span>`);
  if(nl)chips.push(`<span class="lp-c warn">${nl} not on a ${U().one}</span>`);
  const cost=R.rated&&R.cost?`<span class="la-cost"><b>RM ${n0(R.cost)}</b> for the trips</span>`:'';
  const fl2=(fleetMeta.at||isC()?'':'<span class="lp-typical" title="The figures are typical — set your lorries\' plate figures in Lorry types">typical figures</span>');
  const G=mixOf(R),after=(R.saved?R.saved.view:store.get('bm.lp.view','now'))==='after';
  const tiles=G.map(g=>`<li><b>${g.L.length}</b><span class="nm">× ${esc(g.V.name)}</span><small>${isC()?whyType(g,R):`${n0(g.L.reduce((a,l)=>a+l.n,0))} packages, ${t1(g.L.reduce((a,l)=>a+l.kg,0))} t${g.L.some(l=>l.auto)?`. For ${esc(short(g.L.flatMap(l=>(l.needs||[]).map(x=>x.id)),3))}`:''}`}</small></li>`).join('');
  return `<div class="la-head"><div class="la-ans"><h2>${isC()?'AI advice':'Load plan'}</h2><p>${n?`<b>${esc(ctx.list.label)}</b> needs <b>${n} ${unit(n)}</b>${after?' after combining':''}.`:`No ${U().one} can be planned yet.`} ${cost}</p></div>
     <button type="button" class="pk-btn" data-lp-print ${n?'':'disabled'}>Print load sheet</button></div>
   ${tiles?`<ul class="la-mix">${tiles}</ul>`:''}
   ${n?factsLine(m):''}
   ${chips.length?`<div class="lp-chips2">${chips.join('')}</div>`:''}
   ${saveBar(m)}
   ${R.saved?'':`<details class="la-ways la-choose"${store.get('bm.lp.choose','')==='1'?' open':''}><summary>${isC()?'Choose the container sizes, or plan it after combining':'Choose the lorries, or plan it after combining'}</summary><div class="pkl-bar la-set"><span class="pkl-seg" role="group" aria-label="Which list"><button type="button" data-lp-view="now" aria-pressed="${!after}">As it is</button><button type="button" data-lp-view="after" aria-pressed="${after}" title="Without the packages the Combine page puts into others">After combining</button></span>
    ${isC()?'':'<span class="lp-acts"><button type="button" class="pk-btn" data-lp-edit>Lorry types</button></span>'}</div>
   <div class="lp-fleet" role="group" aria-label="${U().One} types to use">${R.types.filter(V=>!V.open).map(V=>`<button type="button" class="lp-type${V.on?' on':''}${V.problem?' bad':''}" data-lp-type="${esc(V.id)}" aria-pressed="${V.on}" title="${esc(V.problem||(V.kind==='container'?`${V.name}: inside ${m2(V.deckL)} × ${m2(V.deckW)} × ${m2(V.innerH)} m, door ${m2(V.doorW)} × ${m2(V.doorH)} m, payload ${t1(V.payMax)} t`:`${V.name}: deck ${m2(V.deckL)} × ${m2(V.deckW)} m, load height ${m2(V.maxH)} m, carries up to ${t1(V.payMax)} t within its axle limits${V.count!=null?` · ${V.count} available`:''}`))}"><b>${esc(V.name)}</b><span>${V.problem?'figures to check':V.kind==='container'?`${t1(V.payMax)} t · ${m2(V.deckL)} m · door ${m2(V.doorH)}`:`${t1(V.payMax)} t · ${m2(V.deckL)} m${V.fenceH>0?` · fence ${m2(V.fenceH)}`:''}${V.rate?` · RM ${n0(V.rate)}`:''}`}</span></button>`).join('')}${fl2}</div>${isC()&&n?waysHtml(m):''}</details>`}
   ${R.saved&&isC()&&n?waysHtml(m):''}`}
/* while the planner works the first plan out */
const busyHtml=()=>`<div class="la-head"><div class="la-ans"><h2>${isC()?'AI advice':'Load plan'}</h2><p class="la-wait" role="status"><i class="la-spin" aria-hidden="true"></i> Placing every package. This takes a few seconds…</p></div></div>`;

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
  const deep=(A.deep||[]).length?(()=>{const X=P.fixed(m.B.bx,m.F,A.deep,leftOf(R));if(!X.ok)return null;const a=P.scoreOf(R),b=P.scoreOf(X),fewer=R.lorries.length-X.lorries.length;
    return fewer>0||b<a-1?{ok:true,said:[`a deeper search by the planner (three times as long): ${X.lorries.length} ${unit(X.lorries.length)}`],X,groups:A.deep,fewer,better:true,cost:X.cost,cost0:R.cost,deep:true}:null})():null;
  if(!((A.moves||[]).length||(A.retype||[]).length)){v=deep||{ok:false,none:true,why:'the plan above is already the best the planner and the AI found'};aiTryMemo={k,v};return v}
  const as=R.lorries.map(l=>P.groupOf(l)),byKey=new Map(m.B.bx.map(b=>[P.boxKey(b),b])),groups=R.lorries.map((l,i)=>({no:l.no,type:l.V.id,keys:as[i].keys.slice(),pids:as[i].keys.map(k=>byKey.get(k).pid)})),said=[];
  // 1C89: the same changes in the form the planner's salvage takes them (by lorry index), with what each says
  const base=as,ch={moves:[],retype:[],empty:[]};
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
  // 1D82: a lorry the changes do not touch stays as it stands
  const gs=groups.map((g,i)=>g.type===as[i].type&&g.keys.length===as[i].keys.length&&g.keys.every((k,j)=>k===as[i].keys[j])?as[i]:{type:g.type,keys:g.keys}).filter(g=>g.keys.length);
  const X=P.fixed(m.B.bx,m.F,gs,leftOf(R));
  if(!X.ok)v={ok:false,said,why:X.why};
  else{const a=P.scoreOf(R),b=P.scoreOf(X),fewer=R.lorries.length-X.lorries.length;
    v={ok:true,said,X,groups:gs,fewer,better:fewer>0||b<a-1,cost:X.cost,cost0:R.cost}}
  // 1C89: the whole set does not hold (or saves nothing): the changes that hold on their own are kept, in the AI's order,
  // and a lorry it meant to empty is emptied by the planner where the packages fit — offered when that saves
  if((!v.ok||!v.better)&&P.salvage){const S=P.salvage(m.B.bx,m.F,base,ch);
    if(S&&(S.kept.length||S.emptied.length)){const X2=P.fixed(m.B.bx,m.F,S.groups,leftOf(R));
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
function aiHtml(m){const S=state(),A=S.ai;if(m.R.saved)return '';
  const has=A&&(A.summary||(A.tips||[]).length||(A.handling||[]).length||(A.moves||[]).length||(A.retype||[]).length);
  if(!has&&!aiErr)return '';
  return `<section class="pk-card lp-ai"><h3>What the AI check says ${A&&A.at?`<small>${esc(new Date(A.at).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}))}</small>`:''}</h3>
   ${aiErr?`<p class="lp-err">${esc(aiErr)}</p>`:''}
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
     <td><span class="pkl-seg sm" role="group" aria-label="Stacking of ${esc(b.pid)}">${['stack','top','like','alone'].map(r=>`<button type="button" data-lp-rule="${esc(b.pid)}" data-r="${r}" ${m.R.saved?'disabled':''} aria-pressed="${b.rule===r}" title="${esc(RULE_SAY[r])}">${RULE_LABEL[r]}</button>`).join('')}</span></td>
     <td class="lp-why"><em class="src ${b.ruleSrc==='you'?'me':b.ruleSrc==='AI'?'ai':''}">${b.ruleSrc==='you'?'you':b.ruleSrc==='AI'?'AI':'rule'}</em> ${esc(b.ruleWhy||'')}${b.ruleSrc==='you'&&!m.R.saved?` <button type="button" class="pkc-link" data-lp-rule="${esc(b.pid)}" data-r="">back to automatic</button>`:''}</td></tr>`).join('')}</tbody></table></div></details>`}

/* packages the sheet gives no size or weight for: on no ${U().one} until they are measured */
const noSize=x=>{const u=(x&&(x.unmeasured||(x.info&&x.info.unmeasured)))||[];return Array.isArray(u)?u.filter(v=>v&&v.id):[]};
function leftHtml(m){const L=m.R.left;if(!L.length)return '';
  return `<details class="pk-card lp-left" open><summary><b>Not on a ${U().one}</b><span class="pk-chip warn">${L.length}</span></summary><ul>${L.slice(0,80).map(x=>`<li><b>${esc(x.b.label)}</b><span>${esc(x.b.desc||x.b.sec||'')}${x.b.L?` · ${m2(x.b.L)} × ${m2(x.b.W)} × ${m2(x.b.H)} m · ${n0(x.b.kg)} kg`:''} — ${esc(x.why)}</span></li>`).join('')}</ul></details>`}

const RULES_L=['Every package is placed at its real size and weight, upright, with 3 cm of room around it.','Heavy below, light on top, at most 3 high. No package carries more than its own weight or than its lid takes. Fragile goods stand alone.',
  'Tube bundles, pipes, steel sections and plates are stacked only on their own kind, with timber between.','No stack is higher than the fence or than the lorry may load.',
  'The weight on every axle is worked out from where each package stands. Every axle and the total stay within the plate of the lorry, and the steering axle keeps at least a fifth of it.',
  'The plan is loaded again in thousands of ways, and the one that costs least is kept: by the trip rates when they are set, otherwise by the size of the lorries.','“The least possible” is shown when no plan can do with fewer lorries.',
  'It is a plan for the transport company. The lashing and the final positions are for them to decide.'];
const RULES_C=['Every package is placed at its real size and weight, upright, with 3 cm of room around it.','It goes in through the door, and no stack is higher than the door. A 20\' GP and a 40\' GP have a door of 2.28 m, a high cube 2.58 m.',
  'Heavy below, light on top, at most 3 high. No package carries more than its own weight or than its lid takes. Fragile goods stand alone.','No container is over its payload, and not more than 60 % of the weight stands in one half.',
  'What is too wide or too high for every door goes on a flat rack or in an open top. If it is out of gauge, the carrier gives the price.','Then the plan is loaded again in thousands of ways, and the one with the fewest containers is kept. A high cube is used only where the height is needed.',
  'The sizes inside are typical. Your carrier\'s containers can differ by a few centimetres. Lashing is for the forwarder to decide.'];
function rulesHtml(){return `<details class="pk-card pkl-rules"><summary>How the plan is worked out</summary><ul class="la-rules">${(isC()?RULES_C:RULES_L).map(t=>`<li>${esc(t)}</li>`).join('')}</ul></details>`}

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
  if(!window.BMPackLorry||!window.BMPackLoad){el.querySelector('.lp-top').innerHTML='<p class="pk-muted">The load plan could not load — reload the page.</p>';return}
  let m;try{m=compute()}catch(e){try{console.error('Load plan',e)}catch(_){}el.querySelector('.lp-top').innerHTML='<p class="pk-muted">The load plan could not be worked out for this list.</p>';return}
  const R=m.R;
  if(!R){el.querySelector('.lp-top').innerHTML=busyHtml();el.querySelector('.lp-view').hidden=true;el.querySelector('.lp-body').innerHTML='';return}
  // 1C87: the longer search for this list starts once the quick plan is shown (not for a plan chosen by hand)
  if(!R.pinned&&!R.saved&&!saving&&R.lorries.length>=2&&(R.rated||R.lorries.length>window.BMPackLorry.leastOf(R.bound))){try{startDeep(planKey(ctx.list,m.B.bx,m.F),m.B.bx,m.F)}catch(_){}}
  el.querySelector('.lp-top').innerHTML=R.boxes?topHtml(m):`<div class="lp-head"><div><h2>${isC()?'AI advice':'Load plan'}</h2><p>No package has a size yet. Give the packages their sizes first, then the ${U().many} are planned.</p></div></div>`;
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
  if(aiBusy||saving)return;const m=compute(),R=m.R;
  if(!R||!R.lorries.length&&!R.left.length){ctx.toast('Nothing to check yet');return}
  if(R.saved){ctx.toast('This plan is saved. Click Undo save first');return}
  aiBusy=true;aiErr='';const me={t0:Date.now(),timer:setInterval(tick,1000)};chk=me;draw();
  const bodyOf=(m,R)=>{const pk=new Map();for(const b of m.B.bx){if(!pk.has(b.pid))pk.set(b.pid,{id:b.pid,n:0,type:b.ptype,sec:b.sec,desc:b.desc,dims:[b.L,b.W,b.H],kg:b.kg,rule:b.rule,items:b.items?b.items.split('; ').slice(0,5):[]});pk.get(b.pid).n++}
  return {label:ctx.list.label,packages:[...pk.values()],
    lorries:R.lorries.map(l=>({no:l.no,type:l.name,kg:l.kg,payMax:l.payMax,floor:pc(l.floor),len:pc(l.len),decides:l.decides,axles:l.axles.map(a=>`${a.unit==='prime mover'?'PM ':''}${a.name} ${t1(a.kg)}/${t1(a.limit)} t`).join(', '),packages:[...new Set(l.boxes.map(b=>b.pid))],
      free:`${m2(l.freeL)} m of deck and ${t1(l.freeKg)} t free`,stacked:l.stacks.filter(st=>st.boxes.length>1).map(st=>(st.levels||st.boxes.length)>1&&st.at?st.boxes.slice(1).map((b,k)=>b.pid+' on '+st.boxes[st.at[k+1].on].pid).join(', '):st.boxes.map(b=>b.pid).join(' on ')).slice(0,12).join('; ')})),
    types:R.types.filter(V=>V.on||R.lorries.some(l=>l.V===V)).map(V=>({id:V.id,name:V.name})),rated:!!R.rated,cost:R.cost||null,
    left:R.left.map(x=>({id:x.b.pid,why:x.why})),bound:R.bound?`${window.BMPackLorry.leastOf(R.bound)} ${unit(2)} — ${R.bound.byKg} by weight, ${R.bound.byFloor} by floor (${R.bound.type})${R.bound.byLength?`, ${R.bound.byLength} by the deck length the wide packages need one behind the other`:''}`:'',
    fleet:R.types.filter(V=>V.on||R.lorries.some(l=>l.V===V)).map(V=>`${V.name}: deck ${m2(V.deckL)}x${m2(V.deckW)} m, load height ${m2(V.maxH)} m, carries ${t1(V.payMax)} t${V.fenceH>0?`, fence ${m2(V.fenceH)} m`:''}${V.rate?`, RM ${n0(V.rate)} a trip`:V.cost>0?`, trip cost ${V.cost} of a 40ft trip`:''}${V.count!=null?`, ${V.count} available`:''}`).join('; ')}};
  const body=bodyOf(m,R);
  // 1C85: with the stacking the AI corrected, the planner searches three times as long — kept when it is cheaper.
  // 1C89: the deeper search of the planner (deep: every lorry emptied and loaded again, not only the emptiest); and it runs
  // when the AI cannot answer too — the check still finds what a longer search saves
  // 1C95: the AI's changes did not hold, or saved nothing, and there is something left to save — it is told what the planner
  // found and looks once more; the new changes are kept only when the planner proves them better
  const again=async S=>{try{if(!((S.ai.moves||[]).length||(S.ai.retype||[]).length))return;
      const m2=compute(),R2=m2.R,t=aiTry(m2,S.ai);if(!t||t.none||(t.ok&&t.better&&!t.part))return;
      const least=R2.bound?window.BMPackLorry.leastOf(R2.bound):0;if(R2.lorries.length<=1||(R2.lorries.length<=least&&!R2.rated))return;
      const plain=x=>String(x||'').replace(/<[^>]+>/g,'');
      const tried=[...(t.said||[]).map(x=>'proposed: '+plain(x)),...(t.dropped||[]).map(x=>'does not hold: '+plain(x)),t.whole?'all together: '+plain(t.whole):!t.ok?'result: does not hold — '+plain(t.why):!t.better?'result: it holds but saves nothing':'result: only the part listed as proposed holds'];
      aiSecond=true;draw();const r2=await ctx.api('/load-ai',{method:'POST',body:{...bodyOf(m2,R2),tried}});
      if(!r2||r2.error||!((r2.moves||[]).length||(r2.retype||[]).length))return;
      const P=window.BMPackLorry,A2={...S.ai,moves:r2.moves||[],retype:r2.retype||[],at:Date.now()+1},t2=aiTry(m2,A2);
      if(t2&&t2.ok&&t2.better&&(!t.ok||!t.better||P.scoreOf(t2.X)<P.scoreOf(t.X)-1)){Object.assign(S.ai,{moves:A2.moves,retype:A2.retype,at:A2.at,second:true});saveState()}aiTryMemo=null}
    catch(e){aiTryMemo=null}finally{aiSecond=false;memo=null}};
  const mine=ctx.list,k=mode(),lab=mine.label+'|'+k,here=()=>ctx&&ctx.list===mine&&mode()===k&&!me.stop,P0=window.BMPackLorry,sc0=P0.scoreOf(R),n0a=R.lorries.length;
  /* the planner looks again from the plan it has, on every core there is to spare, each from another starting point than the last time: only a better plan replaces it */
  const deeper=async()=>{aiDeep=true;tick();const m2=await ready();if(!m2||!here())return;
    const key=planKey(ctx.list,m2.B.bx,m2.F),runs=((DEEP.get(key)||{}).runs||0)+1,from=m2.R.lorries.map(l=>P0.groupOf(l));
    restDeep();
    const best=canWork()?await new Promise(res=>{me.run=many(m2.B.bx,m2.F,{seed:20011*runs+k.length,from,ms:30000},res);me.end=()=>res(null)}):P0.optimize(m2.B.bx,m2.F,{ms:7500,deep:true,seed:20011*runs,from});
    me.run=null;if(!here())return;
    if(best&&best.left.length<=m2.R.left.length&&P0.scoreOf(best)<P0.scoreOf(m2.R)-1){const S=state();delete S.pins[k];saveState();keepDeep(key,best.lorries.map(l=>P0.groupOf(l)),runs)}
    else{const d=DEEP.get(key);if(d&&d.groups)keepDeep(key,d.groups,runs);else keepDeep(key,from,runs)}
    memo=null;const m3=await ready();if(!m3||!here())return;const s1=P0.scoreOf(m3.R),better=s1<sc0-1;
    CHECKED.set(lab,{from:n0a,to:m3.R.lorries.length,types:sum(m3.R).types,better,runs,at:Date.now()});
    ctx.toast(better?(m3.R.lorries.length<n0a?`A better plan: ${m3.R.lorries.length} ${unit(m3.R.lorries.length)} instead of ${n0a}`:'A better plan was found'):'Nothing better was found. This plan stays')};
  try{let r;try{r=await ctx.api('/load-ai',{method:'POST',body})}catch(e){r={error:e.message||'Claude did not answer'}}
    if(!here())return;
    if(r.off){aiOn=false}
    else if(r.error&&!r.tips)aiErr=`${r.error}. The planner checked on its own.`;
    else{const S=state();S.ai={summary:r.summary||'',tips:r.tips||[],handling:r.handling||[],moves:r.moves||[],retype:r.retype||[],planNo:R.lorries.length,at:Date.now()};saveState();memo=null;
      await ready();if(!here())return;await again(S);if(!here())return}
    await deeper()}
  catch(e){aiErr=e.message||'The AI check did not finish'}
  finally{clearInterval(me.timer);if(chk===me){aiBusy=false;aiDeep=false;chk=null;memo=null;draw()}}}
/* the plan once it is worked out (it is made in a worker) */
async function ready(){for(let i=0;i<600;i++){let m=null;try{m=compute()}catch(_){return null}if(m.R)return m;await new Promise(r=>setTimeout(r,150));if(!aiBusy&&!saving)return null}return null}
let chk=null;
const chkText=()=>chk?`${Math.round((Date.now()-chk.t0)/1000)} s, usually under a minute.`:'';
function tick(){const e=el&&el.querySelector('.la-sec');if(e)e.textContent=chkText()}
function stopAI(){if(!chk)return;chk.stop=true;if(chk.run){chk.run.stop();chk.run=null}if(chk.end)chk.end();clearInterval(chk.timer);chk=null;aiBusy=false;draw()}

/* 1D66 · the plan shown, kept for everybody */
async function savePlan(){
  if(saving||aiBusy)return;const m=compute(),R=m.R,k=mode(),x=ctx.list;if(!R||!R.lorries.length)return;if(!ctx.savedId){ctx.toast('Save the packing list to the library first');return}
  const P=window.BMPackLorry,S=state(),rules={};for(const b of m.B.bx)if(b.ruleSrc==='you')rules[b.pid]=b.rule;
  saving=true;restDeep();draw();
  try{
    // the packing plan the boxes come from (packages combined, resized) has to be there for the others too
    const bp=boardPlan();if(bp&&JSON.stringify(bp)!==JSON.stringify(x.plan||null)&&ctx.keepPlan)await ctx.keepPlan(x,bp);
    const d=await ctx.api('/advice',{method:'POST',body:{id:ctx.savedId,kind:k,plan:{groups:R.lorries.map(l=>P.groupOf(l)),left:[...leftOf(R).left],on:m.F.filter(t=>t.on).map(t=>t.id),view:store.get('bm.lp.view','now')==='after'?'after':'now',
      without:[...m.B.without].map(i=>String(((x.packages||[])[i]||{}).id||'#'+(i+1))),rules,handling:(S.ai&&S.ai.handling)||[],
      sum:{...sum(R),packages:m.B.bx.length,kg:Math.round(m.B.bx.reduce((a,b)=>a+b.kg,0)),cbm:Math.round(m.B.bx.reduce((a,b)=>a+b.L*b.W*b.H,0)*10)/10}}}});
    SV.set(x.label,{...(SV.get(x.label)||{id:ctx.savedId}),[k]:d.saved});CHECKED.delete(x.label+'|'+k);if(ctx.planKept)ctx.planKept(k,(d.saved.sum||{}).types);
    ctx.toast(`Saved. Everybody who opens ${x.label} sees this plan`)}
  catch(e){ctx.toast(e.message||'The plan could not be saved')}
  finally{saving=false;memo=null;draw();if(ctx.changed)ctx.changed()}}
/* taken off again: the same plan stays on the page, as the one the next AI check begins with */
async function undoSave(){
  if(saving)return;const k=mode(),x=ctx.list,sv=savedOf(x.label,k);if(!sv)return;saving=true;draw();
  try{await ctx.api('/advice',{method:'POST',body:{id:ctx.savedId,kind:k,plan:null}});
    SV.set(x.label,{...(SV.get(x.label)||{}),[k]:null});if(ctx.planKept)ctx.planKept(k,'');LOST.delete(x.label+'|'+k);
    const S=state();S.user={...(sv.rules||{})};if((sv.handling||[]).length)S.ai={...(S.ai||{summary:'',tips:[],moves:[],retype:[]}),handling:sv.handling};
    store.set('bm.lp.view',sv.view==='after'?'after':'now');if((sv.on||[]).length){const on={};for(const t of fleetNow())on[t.id]=sv.on.includes(t.id);store.set(k==='container'?'bm.lp.con':'bm.lp.on',JSON.stringify(on))}
    S.pins[k]={groups:sv.groups,left:sv.left||[],at:Date.now(),from:'saved'};saveState();CHECKED.delete(x.label+'|'+k);
    ctx.toast('The plan is not saved any more. Run the AI check to look for a better one')}
  catch(e){ctx.toast(e.message||'It could not be undone')}
  finally{saving=false;memo=null;draw();if(ctx.changed)ctx.changed()}}

function printSheet(){
  // 1C87: printed in black and white — no coloured blocks (each package is named on its block)
  const m=compute(),R=m.R,x=ctx.list;if(!R.lorries.length)return;const col=()=>'#ffffff',maxL=Math.max(...R.lorries.map(l=>l.V.deckL));
  const when=new Date().toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const lorry=l=>{
    return `<section><h2>${U().One} ${l.no} · ${esc(l.name)} <small>${l.n} packages · ${t1(l.kg)} t · ${decideSay(l).replace(/<[^>]+>/g,'')}</small></h2>${deckSvg(l,col,maxL)}
     <p class="ax">${l.axles.map(a=>`${a.unit==='prime mover'?'Prime mover ':''}${esc(a.name)} ${t1(a.kg)} / ${t1(a.limit)} t`).join(' · ')}</p>
     <table><thead><tr><th class="st">Step</th><th>Package</th><th>What</th><th>Size (m)</th><th class="r">kg</th><th>Stands on</th><th>Loaded</th></tr></thead><tbody>${runs(l).map(g=>`<tr><td class="st">${g.from}${g.to>g.from?'–'+g.to:''}</td><td><b>${esc(g.b.pid)}</b>${g.n>1?' ×'+g.n:''}</td><td>${esc(g.b.desc||g.b.sec||'')}${g.b.rule!=='stack'?` <i>(${RULE_LABEL[g.b.rule]})</i>`:''}</td><td>${m2(g.b.L)} × ${m2(g.b.W)} × ${m2(g.b.H)}</td><td class="r">${n0(g.kg)}</td><td>${g.on?esc(g.on.label||g.on.pid):'the deck'}</td><td>&#9744;</td></tr>`).join('')}</tbody></table>
     <p class="ord">Load from the front of the deck to the back${l.V.kind==='container'?' (the front wall first, the doors last)':''}, each stack from the bottom up.</p>
     <div class="sig">${l.V.kind==='container'?'<div>Container no.</div><div>Seal no.</div><div>Loaded by</div>':'<div>Lorry no.</div><div>Driver</div><div>Loaded by</div>'}</div></section>`};
  const html=`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Load sheet — ${esc(x.label)}</title><style>
   @page{size:A4;margin:12mm}
   body{font:12px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0d1726;margin:20px}h1{font-size:18px;margin:0}h2{font-size:14px;margin:16px 0 6px}h2 small{font-weight:500;color:#3a4a62}
   svg{width:100%;max-height:190px}.lp-deck{fill:#fff;stroke:#5b6a80}.lp-cab{fill:#fff;stroke:#5b6a80}.lp-cabt{fill:#3a4a62}.lp-door{fill:none;stroke:#3a4a62;stroke-width:3}.lp-st rect{fill:#fff!important;stroke:#0d1726!important;stroke-width:1.1}.lp-st text{fill:#0d1726!important;font-weight:800;font-family:ui-monospace,Consolas,monospace}.lp-in{stroke:#0d1726;stroke-width:.8;stroke-opacity:.6}
   .lp-fl{fill:none;stroke:#5b6a80;stroke-width:2.6;stroke-dasharray:6 3}.lp-ax circle{stroke:#0d1726;stroke-width:1.2;fill:#fff}.lp-ax.warn circle{fill:#9aa5b4}.lp-ax.bad circle{fill:#0d1726}.ax{margin:2px 0 6px;color:#3a4a62}
   table{width:100%;border-collapse:collapse}th,td{border:1px solid #9aabb6;padding:5px 6px;text-align:left;overflow-wrap:anywhere}th{white-space:nowrap}td:nth-child(4){white-space:nowrap}th.r,td.r{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}th.st,td.st{width:44px;text-align:center;font-variant-numeric:tabular-nums;white-space:nowrap}.ord{margin:4px 0 0;color:#3a4a62;font-size:11px}section{break-inside:avoid;margin-bottom:14px}.sig{margin-top:14px;display:flex;gap:30px}.sig div{flex:1;border-top:1px solid #9fb0c6;padding-top:3px;color:#3a4a62}
   @media print{body{margin:10mm}}</style></head><body><div class="bm-brand" style="display:flex;align-items:center;gap:5mm;margin:0 0 4mm;padding-bottom:2.5mm;border-bottom:.4mm solid #1d4e89"><img data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy" style="height:13mm;width:auto;display:block"><b style="font:700 9pt/1.2 Arial,sans-serif;letter-spacing:.12em;color:#0f2a4a">BOILERMECH · LOAD SHEET</b></div><h1>Load sheet — ${esc(x.label)}</h1><p>${R.lorries.length} ${unit(R.lorries.length)}${R.rated&&R.cost?` · RM ${n0(R.cost)}`:''} · printed ${esc(when)}. ${isC()?'The front wall of each container is on the left, the doors on the right.':'The front of each lorry is on the left; the dots are the axles.'}</p>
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
  if(t.tagName==='SUMMARY'&&t.parentElement.classList.contains('la-choose')){store.set('bm.lp.choose',t.parentElement.open?'':'1');return}
  if(t.tagName==='SUMMARY'&&t.parentElement.classList.contains('la-ways')){e.preventDefault();store.set('bm.lp.ways',t.parentElement.open?'':'1');draw();const q=el.querySelector('.la-ways:not(.la-choose) summary');if(q)q.focus({preventScroll:true});return}
  if(t.tagName==='SUMMARY'&&t.parentElement.classList.contains('lp-hand')){store.set('bm.lp.handOpen',t.parentElement.open?'':'1');return}
  if(d.lpView){store.set('bm.lp.view',d.lpView);memo=null;return draw()}
  if(d.lpSel){sel=+d.lpSel;draw();if(!t.closest('.lp-strip')){const v=el.querySelector('.lp-view');if(v&&v.scrollIntoView)v.scrollIntoView({behavior:'smooth',block:'nearest'})}return}
  if(d.lpType){const on=offMap(),cur=fleetNow().find(x=>x.id===d.lpType);if(!cur)return;on[d.lpType]=!cur.on;store.set(isC()?'bm.lp.con':'bm.lp.on',JSON.stringify(on));memo=null;if(ctx.changed)ctx.changed();return draw()}
  if(d.lpCam){if(viewer)viewer.view(d.lpCam);el.querySelectorAll('[data-lp-cam]').forEach(b=>b.setAttribute('aria-pressed',String(b===t)));return}
  if(d.lpReplay!==undefined){if(viewer)viewer.replay();return}
  if(d.lpAi!==undefined){askAI();return}
  if(d.lpStop!==undefined){stopAI();return}
  if(d.lpSavep!==undefined){savePlan();return}
  if(d.lpUnsave!==undefined){undoSave();return}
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
    S.pins[mode()]={groups:t.groups,left:[...leftOf(t.X).left],at:Date.now(),from:'AI'};pinLost='';saveState();memo=null;sel=1;draw();if(ctx.changed)ctx.changed();
    ctx.toast(`${t.deep?'The longer search\'s plan':'The AI plan'} is used — ${t.X.lorries.length} ${unit(t.X.lorries.length)}`);return}
  if(d.lpUnpin!==undefined){const S=state();delete S.pins[mode()];pinLost='';saveState();memo=null;sel=1;draw();if(ctx.changed)ctx.changed();ctx.toast("The planner's own plan again");return}}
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
function quick(list,plan,later,cb,kind,o){
  if(!list||!window.BMPackLorry||!window.BMPackLoad)return null;
  if(cb)onData=cb;loadFleet();loadQuotes();kind=kind||'lorry';
  // the very plan the page shows (kept, so the page opens at once); a saved one first, unless the question is "what if" (o.plain)
  const F=fleetNow(kind),sv=o&&o.plain?null:savedOf(list.label,kind);
  if(sv){const X=planFor(list,boxesFor(list,plan||null,outOf(list,sv),sv),F,kind,{sv});if(X)return sum(X)}
  const bx=boxesFor(list,plan||null,later instanceof Set?later:null);if(!bx.length)return null;
  let R=null;try{R=planFor(list,bx,F,kind)}catch(_){return null}
  return R?sum(R):{pending:true}}
/* 1D66 · two versions of one list (as it is, and with some packages combined) are only told apart by what really changes: a plan found for one of them is tried for
   the other too, the packages between them added or taken out, every rule checked. So a saving that is shown is a saving, not one search being luckier than the other.
   a, b: {plan, out}. Returns what quick() says for each */
const PAIR=new Set();
function pair(list,a,b,kind){
  const qa=quick(list,a.plan,a.out,null,kind,{plain:true}),qb=quick(list,b.plan,b.out,null,kind,{plain:true});if(!qa||!qb||qa.pending||qb.pending)return {a:qa,b:qb};
  const P=window.BMPackLorry,F=fleetNow(kind),one=v=>{const bx=boxesFor(list,v.plan||null,v.out),key=planKey(list,bx,F);return {bx,key,R:planOf(key,bx,F)}},A=one(a),B=one(b),id=A.key.length+hashOf(A.key)+'|'+hashOf(B.key);
  if(!A.R||!B.R||PAIR.has(id))return {a:qa,b:qb};PAIR.add(id);
  const lend=(from,to)=>{                                   // the plan of `from`, for the packages of `to`
    const have=new Set(to.bx.map(P.boxKey)),gs=from.R.lorries.map(l=>P.groupOf(l,b=>!have.has(P.boxKey(b)))).filter(g=>g.keys.length),got=new Set(gs.flatMap(g=>g.keys));
    const more=to.R.lorries.map(l=>P.groupOf(l,b=>got.has(P.boxKey(b)))).filter(g=>g.keys.length);
    const S=P.salvage(to.bx,F,gs.concat(more),{empty:more.map((_,i)=>gs.length+i)});if(!S)return;
    const X=P.fixed(to.bx,F,S.groups,leftOf(to.R));if(X.ok&&X.left.length<=to.R.left.length&&P.scoreOf(X)<P.scoreOf(to.R)-1)keepDeep(to.key,X.lorries.map(l=>P.groupOf(l)),((DEEP.get(to.key)||{}).runs||0)+1)};
  try{lend(B,A);lend(A,B)}catch(_){}
  memo=null;return {a:quick(list,a.plan,a.out,null,kind,{plain:true}),b:quick(list,b.plan,b.out,null,kind,{plain:true})}}
/* the same for containers (the Overview and the Combine page say how many, and of which sizes) */
function quickC(list,plan,later,o){return quick(list,plan,later,null,'container',o)}
function sum(R){const by=new Map();for(const V of R.types)for(const l of R.lorries)if(l.V.id===V.id)by.set(l.name,(by.get(l.name)||0)+1);
  return {n:R.lorries.length,types:[...by].map(([k,v])=>v+' × '+k).join(' + '),left:R.left.length,least:R.bound?window.BMPackLorry.leastOf(R.bound):null,open:R.lorries.filter(l=>l.V.open).length,saved:R.saved?{by:R.saved.savedBy,at:R.saved.savedAt}:null}}

window.BMLoadPlanPage={render,active,quick,quickC,pair,setSaved,_test:{compute:()=>compute(),deckSvg,setPath}};
})();
