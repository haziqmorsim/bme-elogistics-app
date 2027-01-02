/* BoilerMech 1C82 — packing_lorry.js: how a packing list loads onto lorries, as few as possible, within every limit
   written on the lorry's plate.

   A lorry type (the fleet) is what its plate says and how it is built:
     rigid lorry   deck L × W, the load height allowed, BDM (gross), BTM (unladen) and each axle's limit (BG1, BG2 …)
                   with where the axle is under the deck (metres from the front of the deck; the steering axle is ahead
                   of it, so negative)
     prime mover + trailer
                   the trailer's BDM / BTM and its axles (BG1, BG2, BG3), the king pin; the prime mover's BGK (gross for
                   the combination), BK (unladen), its steering axle and drive axle(s), wheelbase and fifth wheel
   The weight on every axle is worked out from where each package stands (a beam on its axle groups; the unladen weight
   is spread as set), so a lorry that is full by weight but loaded too far forward or back is caught — and the load is
   moved along the deck until every axle is within its limit, when the room allows.

   Packages (packing_load.js boxesOf: every package of a range is one box of its outer size and weight):
     · they stand upright and are turned on the deck only
     · stacking follows a rule per package — 'stack' (carries and rides), 'top' (rides on another, carries nothing),
       'like' (1C85: long steel and plate stacked only on its own kind with timber between — tube bundles two high,
       pipes, sections, plates three high), 'alone' (neither) — from what it is (fragile: glass, instruments, panels … →
       alone; insulation and soft goods → top; crates, cases, pallets → stack; dangerous goods → alone), changed by the
       AI or by hand
     · the upper one is no heavier and stands fully on the lower one, at most 3 high, within the load height
     · 1D09: several smaller packages may stand side by side on one big lid (centred, the weight of the stack over the middle third
       of its base); nothing below is crushed, neither under all that stands on it nor at the place a small heavy one presses
     · 1D09: the weight stands over the middle of the deck, across it (within a tenth of its width) as well as along it (the axles);
       in a container no more than 60 % of it in one half; the rows of the load are turned over or change places for that
   The lorries are filled one by one so that each carries as much as it can of BOTH what decides it — floor and weight:
   a lorry full of light, long packages takes the heavy short ones too. Then the emptiest lorry is emptied into the
   others when it can be, and every lorry is put on the cheapest (or smallest) type that still carries its load.
   1D82 (asked: the best plan): each lorry is filled by a search of its floor that follows the best few ways side by side (pickFloor), and then two to
   four lorries at a time are emptied and filled again (rebuild): kept when the plan costs less, or costs the same and the room left is together on
   one lorry, until that one can go. The work is counted, not timed, so a list always gives the same plan.
   It also says the least number of lorries possible (by weight, by floor), so a plan can be judged.

   window.BMPackLorry.optimize(boxes, fleet, opt) → {lorries:[…], left:[…], bound, cost, …}
   window.BMPackLorry.FLEET (typical types — the plate of the real lorry decides), vehicle(spec), axleLoads(V, loads),
   window.BMPackLorry.classify(box), plan3d(lorry) (the form lorry_3d.js draws). Pure — node-tested. */
(function(root){
'use strict';
const EPS=1e-6;
const num=v=>{const n=Number(v);return isFinite(n)?n:0};
const pos=v=>{const n=num(v);return n>0?n:0};
const r2=v=>Math.round(v*100)/100;

/* ── the fleet: typical figures, to be replaced by the plate of the company's own lorries ── */
const FLEET=[
 {id:'t40f',name:"40ft trailer high fence",kind:'semi',on:true,cost:1,count:null,rate:null,deckL:12.19,deckW:2.44,maxH:2.6,deckY:1.45,fenceH:2.0,overFence:.5,
  gross:41000,tare:7800,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:7000,x:8.58},{name:'BG2',limit:7000,x:9.89},{name:'BG3',limit:7000,x:11.2}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'t20',name:"20ft trailer",kind:'semi',on:true,cost:.78,count:null,rate:null,deckL:6.1,deckW:2.44,maxH:2.6,deckY:1.45,
  gross:24000,tare:4200,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:9000,x:3.65},{name:'BG2',limit:9000,x:4.95}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'t40',name:"40ft trailer",kind:'semi',on:false,cost:.97,count:null,rate:null,deckL:12.19,deckW:2.44,maxH:2.6,deckY:1.45,
  gross:41000,tare:7200,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:7000,x:8.58},{name:'BG2',limit:7000,x:9.89},{name:'BG3',limit:7000,x:11.2}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'r24',name:"10-wheel lorry 24ft",kind:'rigid',on:true,cost:.62,count:null,rate:null,deckL:7.3,deckW:2.4,maxH:2.7,deckY:1.25,fenceH:2.3,overFence:.3,
  gross:21000,tare:9000,tareFront:.45,axles:[{name:'BG1',limit:6000,x:-1.1},{name:'BG2',limit:8000,x:4.6},{name:'BG3',limit:8000,x:5.9}]},
 {id:'r17',name:"5-ton lorry 17ft",kind:'rigid',on:true,cost:.38,count:null,rate:null,deckL:5.2,deckW:2.3,maxH:2.5,deckY:1.05,fenceH:2.1,overFence:.3,
  gross:11000,tare:4800,tareFront:.5,axles:[{name:'BG1',limit:4000,x:-1.0},{name:'BG2',limit:8000,x:3.4}]},
 // 1C82: more sizes — the small lorries for a few packages, a 12-wheeler, a 45ft trailer, a short lowbed
 {id:'r10',name:"1-ton lorry 10ft",kind:'rigid',on:true,cost:.22,count:null,rate:null,deckL:3.0,deckW:1.7,maxH:1.9,deckY:.75,fenceH:1.2,overFence:.3,
  gross:3500,tare:1900,tareFront:.55,axles:[{name:'BG1',limit:1600,x:-.9},{name:'BG2',limit:2600,x:2.1}]},
 {id:'r14',name:"3-ton lorry 14ft",kind:'rigid',on:true,cost:.3,count:null,rate:null,deckL:4.3,deckW:2.1,maxH:2.3,deckY:.9,fenceH:1.8,overFence:.3,
  gross:7500,tare:3300,tareFront:.5,axles:[{name:'BG1',limit:2800,x:-1.0},{name:'BG2',limit:5200,x:2.9}]},
 {id:'r28',name:"12-wheel lorry 28ft",kind:'rigid',on:true,cost:.75,count:null,rate:null,deckL:8.5,deckW:2.45,maxH:2.7,deckY:1.3,fenceH:2.3,overFence:.3,
  gross:30000,tare:12000,tareFront:.45,axles:[{name:'BG1',limit:6000,x:-1.6},{name:'BG2',limit:6000,x:-.3},{name:'BG3',limit:9000,x:6.3},{name:'BG4',limit:9000,x:7.6}]},
 {id:'t45',name:"45ft trailer high fence",kind:'semi',on:false,cost:1.08,count:null,rate:null,deckL:13.7,deckW:2.44,maxH:2.6,deckY:1.45,fenceH:2.0,overFence:.5,
  gross:44000,tare:8600,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:7500,x:10.1},{name:'BG2',limit:7500,x:11.4},{name:'BG3',limit:7500,x:12.7}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'lb30',name:"Lowbed 30ft (gooseneck)",kind:'semi',low:true,special:true,cost:1.6,permitW:3.5,on:false,count:null,rate:null,deckL:9,deckW:2.5,maxH:3.4,deckY:.9,
  gross:38000,tare:8500,kingpin:.9,tareAt:.55,axles:[{name:'BG1',limit:9000,x:6.6},{name:'BG2',limit:9000,x:7.9}],
  tractor:{gross:45000,tare:8000,tareFront:.55,wb:4.0,fifth:3.6,front:{name:'BG1',limit:7000},drive:[{name:'BG2',limit:10500},{name:'BG3',limit:10500}]}},
 {id:'x40',name:"Extendable trailer 40-60ft",kind:'semi',special:true,cost:1.9,permitW:3.5,on:false,count:null,rate:null,deckL:18.3,deckW:2.44,maxH:2.6,deckY:1.45,
  gross:46000,tare:10500,kingpin:.9,tareAt:.6,axles:[{name:'BG1',limit:8000,x:14.2},{name:'BG2',limit:8000,x:15.5},{name:'BG3',limit:8000,x:16.8}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'ll40',name:"Lowbed / low loader 40ft",kind:'semi',low:true,special:true,cost:2.1,permitW:3.5,on:false,count:null,rate:null,deckL:12,deckW:2.5,maxH:3.3,deckY:.95,
  gross:50000,tare:11000,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:10000,x:8.3},{name:'BG2',limit:10000,x:9.6},{name:'BG3',limit:10000,x:10.9}],
  tractor:{gross:55000,tare:9000,tareFront:.55,wb:4.3,fifth:3.9,front:{name:'BG1',limit:7000},drive:[{name:'BG2',limit:10500},{name:'BG3',limit:10500}]}},
 // 1C82: a deep low loader on several lines of axles for the piece nothing else carries (a heavy, tall drum, a boiler) — with a permit
 {id:'hh',name:"Heavy-haul low loader (multi-axle)",kind:'semi',low:true,special:true,cost:3.4,permitW:4.0,on:false,count:null,rate:null,deckL:13,deckW:3.0,maxH:3.8,deckY:.8,
  gross:110000,tare:22000,kingpin:1.0,tareAt:.55,axles:[{name:'BG1',limit:12000,x:5.4},{name:'BG2',limit:12000,x:6.8},{name:'BG3',limit:12000,x:8.2},{name:'BG4',limit:12000,x:9.6},{name:'BG5',limit:12000,x:11.0},{name:'BG6',limit:12000,x:12.4}],
  tractor:{gross:130000,tare:12000,tareFront:.5,wb:4.6,fifth:4.0,front:{name:'BG1',limit:9000},drive:[{name:'BG2',limit:16000},{name:'BG3',limit:16000}]}}];
/* the special lorries (extendable, low loaders): brought in on their own for a package no chosen type carries, so every
   package is on a lorry — they are dearer, so they carry only what needs them and what fits beside it */
const SPECIAL=['lb30','x40','ll40','hh'];
// small to big, the special trailers last (how the page lists them)
{const ORDER=['r10','r14','r17','r24','r28','t20','t40f','t40','t45','lb30','x40','ll40','hh'];FLEET.sort((a,b)=>ORDER.indexOf(a.id)-ORDER.indexOf(b.id))}

/* ── sea containers: inside size, door opening and payload (ISO 668 typical; the carrier's figures may differ a little).
   A stack is never higher than the door — the forklift lifts the top crate in through it. `cost` compares the types
   when no rate is given (a 20ft costs less than a 40ft, a 40ft less than two 20ft). ── */
const CONTAINERS=[
 {id:'c20',name:"20' GP",kind:'container',on:true,rate:null,cost:1,contL:6.058,deckL:5.898,deckW:2.352,innerH:2.393,doorW:2.340,doorH:2.280,payload:28200,tare:2230},
 {id:'c40',name:"40' GP",kind:'container',on:true,rate:null,cost:1.35,contL:12.192,deckL:12.032,deckW:2.352,innerH:2.393,doorW:2.340,doorH:2.280,payload:26700,tare:3750},
 {id:'c40h',name:"40' HC",kind:'container',on:true,rate:null,cost:1.4,contL:12.192,deckL:12.032,deckW:2.352,innerH:2.698,doorW:2.340,doorH:2.585,payload:26460,tare:3940},
 // 1D66: what goes through no door — loaded from the top (open top) or on a floor without sides (flat rack). Brought in on their own, only for the packages
 // that need them. gaugeH: the height a normal slot takes; a piece above it, or wider than the floor, is "out of gauge" (the carrier is asked first)
 {id:'c40t',name:"40' open top",kind:'container',open:'top',special:true,on:false,rate:null,cost:1.9,contL:12.192,deckL:12.029,deckW:2.350,innerH:2.344,doorW:2.340,doorH:2.276,roofW:2.230,roofL:11.552,maxH:3.6,payload:26600,tare:3850},
 {id:'c20r',name:"20' flat rack",kind:'container',open:'rack',special:true,on:false,rate:null,cost:2,contL:6.058,deckL:5.6,deckW:2.400,innerH:2.150,maxH:4,permitW:4.2,payload:27500,tare:2900},
 {id:'c40r',name:"40' flat rack",kind:'container',open:'rack',special:true,on:false,rate:null,cost:2.7,contL:12.192,deckL:11.65,deckW:2.400,innerH:1.955,maxH:4,permitW:4.2,payload:38800,tare:6200}];

/* ── a lorry type as the engine uses it ── */
function vehicle(spec){
  const s=spec&&typeof spec==='object'?spec:{};
  if(s.kind==='container'){
    const C={id:String(s.id||''),name:String(s.name||'Container').slice(0,40),kind:'container',on:s.on!==false,count:s.count==null||s.count===''?null:Math.max(0,Math.round(num(s.count))),
      rate:s.rate==null||s.rate===''?null:pos(s.rate)||null,cost:pos(s.cost)||1,contL:pos(s.contL)||pos(s.deckL)+.16,deckL:pos(s.deckL)||5.898,deckW:pos(s.deckW)||2.352,
      innerH:pos(s.innerH)||2.393,doorW:pos(s.doorW)||2.34,doorH:pos(s.doorH)||2.28,tare:pos(s.tare),gross:pos(s.payload)+pos(s.tare),axles:[],fenceH:0,overFence:0,deckY:1.6};
    C.maxH=Math.min(C.innerH,C.doorH);C.payMax=pos(s.payload);
    if(s.open==='top'||s.open==='rack'){C.open=s.open;C.special=true;C.maxH=pos(s.maxH)||C.innerH;C.gaugeH=C.innerH;C.permitW=s.open==='rack'?pos(s.permitW):0;C.roofW=pos(s.roofW)||C.deckW;C.roofL=pos(s.roofL)||C.deckL}
C.problem=C.payMax>0?'':'the payload is missing';return C}
  const kind=s.kind==='semi'?'semi':'rigid';
  const axles=(Array.isArray(s.axles)?s.axles:[]).filter(a=>a&&pos(a.limit)>0&&isFinite(Number(a.x))).map((a,k)=>({name:String(a.name||'BG'+(k+1)).slice(0,12),limit:pos(a.limit),x:num(a.x)})).sort((a,b)=>a.x-b.x);
  const V={fenceH:Math.min(3.5,Math.max(0,num(s.fenceH))),overFence:s.overFence==null||s.overFence===''?.5:Math.max(0,num(s.overFence)),id:String(s.id||''),name:String(s.name||'Lorry').slice(0,60),kind,on:s.on!==false,count:s.count==null||s.count===''?null:Math.max(0,Math.round(num(s.count))),
    rate:s.rate==null||s.rate===''?null:pos(s.rate)||null,cost:pos(s.cost)||0,deckL:pos(s.deckL)||7.3,deckW:pos(s.deckW)||2.4,maxH:pos(s.maxH)||2.4,deckY:pos(s.deckY)||(kind==='semi'?1.45:1.2),
    gross:pos(s.gross),tare:pos(s.tare),low:!!s.low,special:!!s.special,permitW:pos(s.permitW),axles,tareFront:Math.min(.95,Math.max(.05,num(s.tareFront)||.45)),kingpin:num(s.kingpin)||.9,tareAt:Math.min(1,Math.max(0,s.tareAt==null?.5:num(s.tareAt)))};
  if(kind==='semi'){const t=s.tractor&&typeof s.tractor==='object'?s.tractor:{};
    V.tractor={gross:pos(t.gross),tare:pos(t.tare),tareFront:Math.min(.95,Math.max(.05,num(t.tareFront)||.6)),wb:pos(t.wb)||3.8,fifth:pos(t.fifth)||3.35,
      front:{name:String((t.front&&t.front.name)||'BG1').slice(0,12),limit:pos(t.front&&t.front.limit)},
      drive:(Array.isArray(t.drive)?t.drive:[]).filter(a=>a&&pos(a.limit)>0).map((a,k)=>({name:String(a.name||'BG'+(k+2)).slice(0,12),limit:pos(a.limit)}))}}
  V.problem=checkSpec(V);
  V.payMax=V.problem?0:maxPayload(V);
  return V}
function checkSpec(V){
  if(!(V.gross>V.tare))return 'the gross weight (BDM) must be more than the unladen weight (BTM)';
  if(V.kind==='rigid'){const g=groups(V.axles);if(g.length<2)return 'a lorry needs a front axle and a rear axle (with where they are)';if(!(g[g.length-1].x>g[0].x+.5))return 'the rear axle must be behind the front axle'}
  else{if(!V.axles.length)return 'the trailer needs its axles (BG1, BG2 …) with their limits';const t=V.tractor;
    if(!(t.wb>.5)||!(t.fifth>0&&t.fifth<=t.wb+.5))return 'the prime mover needs its wheelbase and where the fifth wheel is';
    const xt=mean(V.axles.map(a=>a.x));if(!(xt>V.kingpin+.5))return 'the trailer axles must be behind the king pin'}
  return ''}
const mean=a=>a.reduce((s,v)=>s+v,0)/(a.length||1);
/* axles closer than 1.85 m share the weight (a tandem or tridem) */
function groups(axles){const out=[];for(const a of axles){const g=out[out.length-1];if(g&&a.x-g.axles[g.axles.length-1].x<=1.85)g.axles.push(a);else out.push({axles:[a]})}
  for(const g of out){g.x=mean(g.axles.map(a=>a.x));g.limit=g.axles.reduce((s,a)=>s+a.limit,0)}return out}
/* a group's load on its axles, in proportion to their limits */
const share=(g,kg,unit,out)=>{for(const a of g.axles)out.push({unit,name:a.name,kg:kg*a.limit/g.limit,limit:a.limit})};

/** the weight on every axle, and the gross, for point loads [{x (m from the front of the deck), kg}] */
function axleLoads(V,loads){
  const W=loads.reduce((s,l)=>s+l.kg,0),M=loads.reduce((s,l)=>s+l.kg*l.x,0),out=[],gross=[];
  if(V.kind==='container')return {axles:[],gross:[{unit:'container',name:'Payload',kg:W,limit:V.payMax}],steer:{kg:1,min:0},W};
  if(V.kind==='rigid'){
    const G=groups(V.axles),f=G[0],rr=G.slice(1),xr=rr.reduce((s,g)=>s+g.x*g.limit,0)/rr.reduce((s,g)=>s+g.limit,0),span=xr-f.x;
    const R=(M-W*f.x)/span,Fr=W-R;           // the payload on the rear groups and on the front one
    share(f,Fr+V.tare*V.tareFront,'lorry',out);
    const RL=R+V.tare*(1-V.tareFront),rl=rr.reduce((s,g)=>s+g.limit,0);for(const g of rr)share(g,RL*g.limit/rl,'lorry',out);
    gross.push({unit:'lorry',name:'BDM',kg:V.tare+W,limit:V.gross});
    // the steering axle keeps a fifth of the weight, or the lorry does not steer safely
    const tot=V.tare+W,front=Fr+V.tare*V.tareFront;
    return {axles:out,gross,steer:{kg:front,min:.18*tot},W}}
  const xt=mean(V.axles.map(a=>a.x)),kp=V.kingpin,span=xt-kp,tx=V.deckL*V.tareAt;
  const Rt=(M-W*kp)/span+V.tare*(tx-kp)/span,K=W+V.tare-Rt;
  const tg={axles:V.axles,limit:V.axles.reduce((s,a)=>s+a.limit,0)};share(tg,Rt,'trailer',out);
  const T=V.tractor,drive=K*T.fifth/T.wb+T.tare*(1-T.tareFront),front=K*(1-T.fifth/T.wb)+T.tare*T.tareFront;
  if(T.front.limit)out.push({unit:'prime mover',name:T.front.name,kg:front,limit:T.front.limit});
  if(T.drive.length){const dg={axles:T.drive,limit:T.drive.reduce((s,a)=>s+a.limit,0)};share(dg,drive,'prime mover',out)}
  gross.push({unit:'trailer',name:'BDM',kg:V.tare+W,limit:V.gross});
  if(T.gross)gross.push({unit:'prime mover',name:'BGK',kg:T.tare+V.tare+W,limit:T.gross});
  return {axles:out,gross,steer:{kg:front,min:.2*(T.tare+K)},W,kingpin:K}}

/** where the centre of a payload of W kg may be (m from the front of the deck) so that every axle stays within its
    limit — null when W is too heavy anywhere */
function cogWindow(V,W){
  if(V.problem)return null;
  // a container: no more than about 60 % of the weight in one half of its length (CTU code) — it is lifted by its corners
  if(V.kind==='container')return W>V.payMax+EPS?null:[V.deckL*.4,V.deckL*.6];
  const a=axleLoads(V,[{x:0,kg:W}]),b=axleLoads(V,[{x:1,kg:W}]);
  if(a.gross.some(g=>g.kg>g.limit+EPS))return null;
  let lo=0,hi=V.deckL;
  const lim=(f0,f1,limit)=>{const d=f1-f0;if(Math.abs(d)<1e-9){if(f0>limit+EPS){lo=1;hi=0}return}const c=(limit-f0)/d;if(d>0)hi=Math.min(hi,c);else lo=Math.max(lo,c)};
  a.axles.forEach((x,k)=>lim(x.kg,b.axles[k].kg,x.limit));
  // the steering axle: at least its share (kg - min ≥ 0 → -(kg-min) ≤ 0)
  lim(-(a.steer.kg-a.steer.min),-(b.steer.kg-b.steer.min),0);
  return hi>=lo-EPS?[Math.max(0,lo),Math.min(V.deckL,hi)]:null}
/** the most a lorry carries, with the load where its axles like it best */
function maxPayload(V){let lo=0,hi=Math.max(0,V.gross-V.tare);if(V.kind==='semi'&&V.tractor.gross)hi=Math.min(hi,V.tractor.gross-V.tractor.tare-V.tare);
  if(hi<=0)return 0;if(cogWindow(V,hi))return hi;for(let k=0;k<40;k++){const m=(lo+hi)/2;if(cogWindow(V,m))lo=m;else hi=m}return Math.floor(lo)}

/* ── what may go on what ── */
const BASE=/CRATE|CASE|PALLET|BOX|SKID|BUNDLE|CARTON/i;
const UNITUOM=/^(UNIT|UNITS|SET|SETS|NOS|NO|EA|LOT)?$/i;
const FRAGILE=/\bTUBES?\b|\bGLASS\b|SIGHT\s*GLASS|CERAMIC(?!\s*FIB)|PORCELAIN|INSTRUMENT|GAUGES?\b|TRANSMITTER|SENSOR|ANALY[SZ]ER|THERMOCOUPLE|\b(CONTROL|ELECTRICAL|MCC|LCP|VFD|PLC)\s*PANEL|SWITCH\s*(BOARD|GEAR)|ELECTRONIC|COMPUTER|MONITOR|\bLAMPS?\b|FRAGILE|HANDLE\s*WITH\s*CARE|\bPLC\b|\bVFD\b|\bHMI\b/i;
const SOFT=/INSULATION|ROCK\s*WOOL|MINERAL\s*WOOL|GLASS\s*WOOL|CERAMIC\s*FIB(RE|ER)|BLANKET|GASKET|\bFOAM\b|CLADDING\s*SHEET|LAGGING/i;
/* 1C85 · long steel and plate, bare or in bundles, is stacked LIKE ON LIKE with timber between the layers — as a yard and a
   haulier load it: tube bundles on tube bundles (two high: thin walls), pipes on pipes, steel sections (I, H, C beams, the
   boiler structure) on sections, plates on plates. Never a crate on them, never they on a crate (a crate's lid takes no
   long point load). Read from what the package is (its section and description), not from every item inside. */
const LIKE=[
 ['tube',/\b\d+(\.\d+)?\s*("|''|IN(CH)?)?\s*(DIA\.?\s*)?(BOILER\s*)?TUBES?\b|\bBOILER\s*TUBES?\b|\bTUBE\s*BUNDLES?\b|\bWATER\s*WALL\s*TUBES?\b|\bFIN(NED)?\s*TUBES?\b/i,2],
 ['pipe',/\bPIPES?\b(?!\s*(FITTINGS?|SUPPORTS?|CLAMPS?|HANGERS?))|\bPIPING\b/i,3],
 ['section',/\b\d{2,3}\s*X\s*\d{2,3}\s*[ICHU]\b|\b[IHU][-\s]?BEAMS?\b|\bBEAMS?\b|\bCHANNELS?\b|\bANGLE\s*(BARS?|IRON)\b|\bSTRUCTURE\b|\bSTRUCTURAL\b|\bRAFTERS?\b|\bCOLUMNS?\b|\bPURLINS?\b|\bRAILS?\b/i,3],
 ['plate',/\bPLATES?\b(?!\s*HEAT)|\bSTEEL\s*SHEETS?\b|\bMS\s*SHEETS?\b|EXPANDED\s*METAL|CHEQUER(ED)?\s*PLATE|\bCASING\b/i,3]];
const LIKE_SAY={tube:'tube bundles',pipe:'pipes',section:'steel sections',plate:'plates'};
const LIKE_MAX={tube:2,pipe:3,section:3,plate:3};
/** what kind of long steel or plate a package is (for like-on-like stacking), or '' */
function likeOf(b){const t=((b.sec||'')+' '+(b.desc||'')).replace(/\s+/g,' ');
  if(!t.trim()||/\b(CRATE|CASE|BOX|CARTON|PALLET)\b/i.test(String(b.ptype||'')))return '';
  if(/DRUM|VESSEL|TANK|HOPPER|DUCT|FAN|CHUTE|CONVEYOR|PLATFORM|WALKWAY|LADDER|STAIR|HANDRAIL|GRAT(E|ING)|DAMPER|VALVE|PUMP|MOTOR|PANEL/i.test(t)&&!/\bPLATES?\b|\bCASING\b/i.test(b.sec||''))return '';
  for(const [k,re] of LIKE)if(re.test(t))return k;return ''}
/** the rule a package gets from what it is: {rule:'stack'|'top'|'alone', why} */
function classify(b){
  const txt=(b.sec||'')+' '+(b.desc||'')+' '+(b.items||'');
  if(b.haz)return {rule:'alone',why:'dangerous goods — nothing on it, not on others',src:'rule'};
  // 1C85: long steel and plate (bare or a bundle) — like on like, with timber between; tubes are not "fragile" for this
  const lk=likeOf(b);
  if(lk&&!FRAGILE.test(((b.sec||'')+' '+(b.desc||'')).replace(/\bTUBES?\b/gi,'')))
    return {rule:'like',like:lk,why:`${LIKE_SAY[lk]} — stacked only on ${LIKE_SAY[lk]}, timber between, at most ${LIKE_MAX[lk]} high; nothing else on them`,src:'rule'};
  if(FRAGILE.test(txt)&&!/\bTUBE\s*PLATE|TUBE\s*SHEET/i.test(txt)){const w=(txt.match(FRAGILE)||[''])[0].trim().toLowerCase();
    return {rule:'alone',why:'fragile ('+w+') — nothing on it, not on others',src:'rule'}}
  // a heavy piece that is not a crate (a drum, a vessel, a skid of steel) carries nothing and rides on nothing
  if(b.kg>=2500&&!BASE.test(String(b.ptype||'')))return {rule:'alone',why:`heavy piece (${(b.kg/1000).toFixed(1)} t), not a crate — stands on the deck on its own`,src:'rule'};
  // 1C85: insulating bricks, tiles and castable are rigid (refractory) — not soft goods; and in a crate, a little rope or a
  // gasket among the items does not make the crate soft: what the package is (its section and description) decides
  const hard=t=>String(t||'').replace(/INSULATI(ON|NG)\s*(FIRE\s*)?(TILES?|BRICKS?|CASTABLES?|CONCRETE|BOARDS?\s*\(?CALCIUM)/gi,'');
  const main=hard((b.sec||'')+' '+(b.desc||'')),inside=hard(b.items||'');
  if(SOFT.test(main)||(SOFT.test(inside)&&!BASE.test(String(b.ptype||'')))){const w=(main.match(SOFT)||inside.match(SOFT)||[''])[0];
    return {rule:'top',why:'soft goods ('+w.trim().toLowerCase()+') — may go on top, carries nothing',src:'rule'}}
  if(b.unit||(b.base===false&&BASE.test(String(b.ptype||''))))return {rule:'top',why:'one machine crated on its own — carries nothing',src:'rule'};
  if(BASE.test(String(b.ptype||'')))return {rule:'stack',why:(String(b.ptype||'').toLowerCase()||'crate')+' — may carry and ride',src:'rule'};
  // 1C82: a bare piece (loose, a bundle of sections, an odd shape — not in a crate, case, box or on a pallet) rides on the
  // deck: on top of the crates of an open lorry it could slide or blow off
  if(/\b(BAGS?|SACKS?|JUMBO)\b/i.test(String(b.ptype||'')))return {rule:'top',why:String(b.ptype).toLowerCase()+' — lies flat on a crate, carries nothing',src:'rule'};
  return {rule:'alone',why:(b.ptype?String(b.ptype).toLowerCase():'no packing type')+' — a bare piece, not in a crate: on the deck, nothing on it',src:'rule'}}
const RULES=['stack','top','like','alone'];
/** a package with its stacking rule (as given, else from what it is) — and, like on like, which kind it stacks with: its
    own kind of steel, or (set by hand on something else) the packages of its own section */
function withRule(b){const c=RULES.includes(b.rule)?null:classify(b),rule=c?c.rule:b.rule;
  const o=Object.assign({},b,{rule});if(rule==='like')o.like=(c&&c.like)||likeOf(b)||'same:'+String(b.sec||b.desc||b.ptype||'').trim().toUpperCase();
  o.lidT=lid(o);o.bearT=bear(o);return o}
/** what a package can carry on its lid without being crushed: never more than its own weight, and no more than its
    top takes — a timber crate, pallet or skid 1,500 kg/m², a plywood case, box or carton 600 kg/m² */
function bear(j){if(j.rule==='like'&&j.like!=='tube')return Math.min(2*j.kg,5000*j.L*j.W);   // 1C85: steel plates, sections, pipes on timber: twice their own weight
  return Math.min(j.kg,lid(j)*j.L*j.W)}
/** what a square metre of its top takes */
function lid(j){if(j.rule==='like'&&j.like!=='tube')return 5000;const pt=String(j.ptype||'').toUpperCase();return /CASE|\bBOX|CARTON/.test(pt)&&!/CRATE/.test(pt)?600:1500}

/* ── a stack ──
   1D09: a stack is a package on the deck and what stands on it — on a big lid several smaller packages side by side, not only one.
   boxes: in the order they are loaded (a package always after the one it stands on); at[k]: where box k is in the stack —
   on (the index of the package under it, -1 on the deck), l × w as it is turned, r (its place on that lid), and, worked out by
   layout(): x, y from the corner of the stack and z (its underside). What stands on a lid is centred on it as a group. */
const OVER=.03;                          // a package may be this much longer than the lid it stands on
const newStack=b=>({L:b.L,W:b.W,h:b.H,kg:b.kg,area:b.L*b.W,cx:b.L/2,cy:b.W/2,boxes:[b],at:[{on:-1,l:b.L,w:b.W,rx:0,ry:0,x:0,y:0,z:0,lev:1}]});
function layout(boxes,at){
  const box=new Map();for(let k=1;k<at.length;k++){const a=at[k],g=box.get(a.on)||{x1:0,y1:0};g.x1=Math.max(g.x1,a.rx+a.l);g.y1=Math.max(g.y1,a.ry+a.w);box.set(a.on,g)}
  for(let k=1;k<at.length;k++){const a=at[k],p=at[a.on],g=box.get(a.on);a.x=p.x+(p.l-g.x1)/2+a.rx;a.y=p.y+(p.w-g.y1)/2+a.ry;a.z=p.z+boxes[a.on].H;a.lev=p.lev+1}
  return at}
/** 1D66 · the floor a stack takes: a package up to 3 cm longer than its lid sticks out, and that room is counted too (it stood 5 mm in the wall of a container) */
function foot(s){const at=s.at;at[0].x=at[0].y=0;layout(s.boxes,at);let x0=0,y0=0,x1=at[0].l,y1=at[0].w;
  for(const a of at){x0=Math.min(x0,a.x);y0=Math.min(y0,a.y);x1=Math.max(x1,a.x+a.l);y1=Math.max(y1,a.y+a.w)}
  if(x0<-1e-9||y0<-1e-9){at[0].x=-x0;at[0].y=-y0;layout(s.boxes,at)}
  s.L=x1-x0;s.W=y1-y0;s.area=s.L*s.W;return s}
/** the stack with the first n packages of it (what is loaded last comes off first) */
function cut(s,n){const boxes=s.boxes.slice(0,n),at=s.at.slice(0,n).map(a=>Object.assign({},a)),t=foot({boxes,at});
  return Object.assign(t,{h:boxes.reduce((m,b,k)=>Math.max(m,at[k].z+b.H),0),kg:boxes.reduce((m,b)=>m+b.kg,0),...weigh(boxes,at)})}
/** where the weight of a stack is, from its corner */
function weigh(boxes,at){let W=0,x=0,y=0;for(let k=0;k<boxes.length;k++){const q=boxes[k].kg,a=at[k];W+=q;x+=q*(a.x+a.l/2);y+=q*(a.y+a.w/2)}
  return W>0?{cx:x/W,cy:y/W}:{cx:at[0].l/2,cy:at[0].w/2}}
/** the same for a stack standing on the deck: turned, or loaded the other way round (mx along, my across) */
const alongOf=p=>{const c=p.rot?p.s.cy:p.s.cx;return p.mx?p.l-c:c},acrossOf=p=>{const c=p.rot?p.s.cx:p.s.cy;return p.my?p.w-c:c};
const levels=s=>s.at?s.at.reduce((m,a)=>Math.max(m,a.lev),1):s.boxes.length;
/** where b may stand on package j of stack s, or null: the rules of what goes on what, nothing under it crushed, firm */
function onto(s,j,b,maxH,cap){
  const top=s.boxes[j],A=s.at[j],z=A.z+top.H;
  // 1C85: like on like — a tube bundle only on tube bundles (two high), pipes on pipes, sections on sections, plates on
  // plates (three high); a crate never on them and they never on a crate
  if(b.rule==='like'){if(top.rule!=='like'||top.like!==b.like||A.lev>=(LIKE_MAX[b.like]||2))return null}
  else if(top.rule!=='stack')return null;
  if(A.lev>=3||z+b.H>maxH+EPS||b.kg>top.kg+EPS)return null;
  if(b.L>A.l+OVER&&b.L>A.w+OVER||b.W>Math.min(A.l,A.w)+OVER)return null;
  // 1C82: no stack taller than about twice its base is narrow, so it cannot topple when the lorry brakes or turns
  if(z+b.H>2.2*Math.min(s.at[0].l,s.at[0].w)+EPS)return null;
  // what rides on top sits flat and firm: it covers at least a third of the lid below (or weighs 150 kg or more), and
  // it is not taller than one and a half times its own narrow side — a small, light or tall piece goes on the deck
  if(b.L*b.W<(top.L*top.W)/3-EPS&&b.kg<150)return null;
  if(b.H>1.5*Math.min(b.L,b.W)+EPS)return null;
  // 1C82: nothing crushed — every package below carries what is above it (at most its own weight, and what its lid takes).
  // 1D09: and at the place it stands: what presses on a lid, over the floor of the package that presses (a small heavy one
  // goes through a lid that would carry the same weight spread over the whole of it)
  const nb=s.boxes.length,above=k=>{let m=0;for(let q=k+1;q<nb;q++){let u=s.at[q].on;while(u>k)u=s.at[u].on;if(u===k)m+=s.boxes[q].kg}return m};
  const lidOf=x=>x.lidT||lid(x),bearOf=x=>x.bearT||bear(x);
  if(b.kg>lidOf(top)*b.L*b.W+EPS)return null;
  for(let k=j,c=-1;k>=0;c=k,k=s.at[k].on){const w=above(k)+b.kg;if(w>bearOf(s.boxes[k])+EPS)return null;
    if(c>=0&&s.boxes[c].kg+above(c)+b.kg>lidOf(s.boxes[k])*s.boxes[c].L*s.boxes[c].W+EPS)return null}
  // a place on the lid beside what already stands there
  const kids=[];for(let q=j+1;q<s.boxes.length;q++)if(s.at[q].on===j)kids.push(s.at[q]);
  const xs=[0],ys=[0];for(const k of kids){xs.push(k.rx+k.l+GAP);ys.push(k.ry+k.w+GAP)}
  let best=null;
  for(let t=0;t<(b.L===b.W?1:2);t++){const l=t?b.W:b.L,w=t?b.L:b.W;if(l>A.l+OVER+EPS||w>A.w+OVER+EPS)continue;for(const rx of xs)for(const ry of ys){
    if(rx+l>A.l+OVER+EPS||ry+w>A.w+OVER+EPS)continue;
    if(kids.some(k=>rx<k.rx+k.l+GAP-EPS&&k.rx<rx+l+GAP-EPS&&ry<k.ry+k.w+GAP-EPS&&k.ry<ry+w+GAP-EPS))continue;
    let ex=rx+l,ey=ry+w;for(const k of kids){ex=Math.max(ex,k.rx+k.l);ey=Math.max(ey,k.ry+k.w)}const sc=ex*ey+1e-3*(rx+ry);
    if(!best||sc<best.sc-1e-9)best={on:j,l,w,rx,ry,sc}}}
  if(!best)return null;
  const next=cut(s,s.boxes.length);next.boxes.push(b);next.at.push({on:j,l:best.l,w:best.w,rx:best.rx,ry:best.ry,x:0,y:0,z:0,lev:0});foot(next);if(cap&&(next.L>cap.L+EPS||next.W>cap.W+EPS))return null;next.kg+=b.kg;next.h=Math.max(next.h,z+b.H);
  // the weight of the stack over the middle third of its base: it does not tip towards one side
  Object.assign(next,weigh(next.boxes,next.at));
  if(Math.abs(next.cx-next.at[0].x-next.at[0].l/2)>next.at[0].l/6+EPS||Math.abs(next.cy-next.at[0].y-next.at[0].w/2)>next.at[0].w/6+EPS)return null;
  return {next,left:maxH-(z+b.H),lidLeft:A.l*A.w-kids.reduce((m,k)=>m+k.l*k.w,0)-b.L*b.W}}
/** a package riding on top on one lorry while another of the plan has floor for it: it goes there, on the deck (the
    same number of lorries, fewer packages on top) */
function spread(lorries){
  const stacksOf=l=>l.res.placed.map(p=>p.s);
  for(let guard=0;guard<80;guard++){let moved=false;
    for(const l of lorries){if(!l.res||!l.res.ok)continue;const st=stacksOf(l);
      const tops=st.filter(s=>s.boxes.length>1).map(s=>({s,b:s.boxes[s.boxes.length-1]})).sort((a,b)=>b.b.kg-a.b.kg);
      for(const {s,b} of tops){
        for(const o of lorries){if(o===l||!o.res||!o.res.ok||!fits(b,o.V))continue;
          const r=arrange(o.V,stacksOf(o).concat([newStack(b)]));if(!r.ok)continue;
          const rest=st.map(x=>x===s?cut(s,s.boxes.length-1):x),r2=arrange(l.V,rest);if(!r2.ok)continue;
          o.res=r;o.boxes=o.boxes.concat([b]);l.res=r2;l.boxes=l.boxes.filter(x=>x!==b);moved=true;break}
        if(moved)break}
      if(moved)break}
    if(!moved)break}}
/** stack only what the floor needs: take the top packages off onto the deck, one by one, as long as the lorry still
    takes it all within its axles — the heaviest first. What stays stacked is what saves a lorry. */
function settle(l){if(!l||!l.res||!l.res.ok)return;
  let stacks=l.res.placed.map(p=>p.s);
  for(let guard=0;guard<60;guard++){
    const tops=stacks.filter(s=>s.boxes.length>1).map(s=>({s,b:s.boxes[s.boxes.length-1]})).sort((a,b)=>b.b.kg-a.b.kg||b.s.h-a.s.h);let moved=false;
    for(const {s,b} of tops){const rest=cut(s,s.boxes.length-1),solo=newStack(b);
      const next=stacks.map(x=>x===s?rest:x).concat([solo]),r=arrange(l.V,next);
      if(r.ok){stacks=next;l.res=r;moved=true;break}}
    if(!moved)break}}

const capOf=V=>({L:V.deckL,W:V.special&&V.permitW>V.deckW?V.permitW:V.deckW});
const stackH=V=>Math.min(V.maxH,V.gaugeH>0?V.gaugeH:99,V.fenceH>0?V.fenceH:99)-.02;
const WAYS_UP=[(a,b)=>b.L*b.W-a.L*a.W||b.kg-a.kg||b.H-a.H,(a,b)=>b.kg-a.kg||b.L*b.W-a.L*a.W,(a,b)=>b.L*b.W*b.H-a.L*a.W*a.H||b.kg-a.kg,(a,b)=>b.kg/(b.L*b.W)-a.kg/(a.L*a.W)||b.L*b.W-a.L*a.W];
/** these packages on this lorry: stacked and placed — in the usual way, else in seven others (1D09: a plan kept as "which package
    on which lorry" is worked out again from that alone), and when no quick way does it, with the floor searched (1D82) */
function load(V,bx){let r=null;const S=[],seen=new Set();
  for(let w=0;w<2*WAYS_UP.length;w++){const st=stacksFor(bx,V,w),sig=st.map(s=>mm(s.L)+'x'+mm(s.W)+'x'+Math.round(s.kg)).sort().join();if(seen.has(sig))continue;seen.add(sig);
    const q=arrange(V,st);if(q.ok)return q;if(!r)r=q;if(q.why==='weight')return r;S.push({st,a:st.reduce((m,s)=>m+(s.L+GAP)*(s.W+GAP),0)})}
  for(const {st} of S.sort((a,b)=>a.a-b.a).slice(0,3)){const q=arrange(V,st,BEAMS);if(q.ok)return q}
  return r}
/** stacks for a lorry of load height maxH: the biggest, heaviest first; a box goes on the stack it fits best */
function stacksFor(boxes,V,way){WORK.n+=2*boxes.length;
  // 1C82: with a fence, a stack stays inside it — a package on top never rides above the fence, where it would be
  // blown or shaken off (one package taller than the fence still stands on the deck on its own, strapped down)
  const maxH=stackH(V),st=[],cap=capOf(V);
  const order=boxes.slice().sort(WAYS_UP[(way||0)%WAYS_UP.length]),snug=way>=WAYS_UP.length;   // snug (1D82): on the lid it covers best, before the height it fills best
  for(const b of order){let best=null;
    if(b.rule!=='alone'&&b.H<=1.5*b.W+EPS)for(let i=0;i<st.length;i++){const s=st[i],d=s.boxes[0];
      if(d.rule==='alone'||d.rule==='top'||b.kg>d.kg+EPS||b.L>d.L+OVER||b.W>d.W+OVER||d.H+b.H>maxH+EPS||d.H+b.H>2.2*d.W+EPS||(b.rule==='like')!==(d.rule==='like')||b.rule==='like'&&b.like!==d.like)continue;
      // on this stack: the lowest place (beside what stands there, before on top of it)
      let mine=null;for(let j=0;j<s.boxes.length;j++){if(mine&&s.at[j].z+s.boxes[j].H>mine.z-1e-9)continue;const r=onto(s,j,b,maxH,cap);if(r)mine={r,z:s.at[j].z+s.boxes[j].H}}
      // of the stacks: the one it fills best
      if(mine){const a=maxH-mine.r.next.h,l=mine.r.lidLeft,left=snug?l:a,then=snug?a:l;if(!best||left<best.left-1e-9||Math.abs(left-best.left)<1e-9&&then<best.then-1e-9)best={i,left,then,r:mine.r}}}
    if(best)st[best.i]=best.r.next;else st.push(newStack(b))}
  return st}

/* ── the deck: maximal rectangles, x along the deck from the front, y across ── */
/* a working gap between packages (forklift tines, a hand between crates, lashing): every package takes GAP more floor
   along and across, the deck GAP more too — so packages never touch each other, and a plan never needs a perfect fit */
const GAP=.03;
function Floor(L,W){this.L=L;this.W=W;this.free=[{x:0,y:0,w:L,h:W}]}
Floor.prototype.find=function(a,b,how){let best=null;
  for(const f of this.free)for(const [w,h,rot] of [[a,b,false],[b,a,true]]){
    if(w<=f.w+EPS&&h<=f.h+EPS){const ss=Math.min(f.w-w,f.h-h);
      // 'front': the front first (the deck fills from the cab), then the tightest gap;
      // 'fit': the tightest gap first (best short side), then the front — packs mixed sizes closer
      const sc=how==='fit'?ss*10+f.x*.01+f.y*.001:f.x*10+ss;if(!best||sc<best.sc-1e-9)best={x:f.x,y:f.y,w,h,rot,sc}}}
  return best};
Floor.prototype.place=function(r){
  const next=[];
  for(const f of this.free){
    if(r.x>=f.x+f.w-EPS||r.x+r.w<=f.x+EPS||r.y>=f.y+f.h-EPS||r.y+r.h<=f.y+EPS){next.push(f);continue}
    if(r.x>f.x+EPS)next.push({x:f.x,y:f.y,w:r.x-f.x,h:f.h});
    if(r.x+r.w<f.x+f.w-EPS)next.push({x:r.x+r.w,y:f.y,w:f.x+f.w-r.x-r.w,h:f.h});
    if(r.y>f.y+EPS)next.push({x:f.x,y:f.y,w:f.w,h:r.y-f.y});
    if(r.y+r.h<f.y+f.h-EPS)next.push({x:f.x,y:r.y+r.h,w:f.w,h:f.y+f.h-r.y-r.h})}
  this.free=next.filter((a,i)=>!next.some((b,j)=>j!==i&&a.x>=b.x-EPS&&a.y>=b.y-EPS&&a.x+a.w<=b.x+b.w+EPS&&a.y+a.h<=b.y+b.h+EPS&&(j<i||a.w*a.h<b.w*b.h-EPS)))};

/* whole mm, rounded up; the places a search found, as arrange() has them */
const mm=v=>Math.ceil(v*1000-1e-6),onDeck=(st,q)=>q.map((p,k)=>({s:st[k],x:p.x/1000,y:p.y/1000,l:p.l/1000-GAP,w:p.w/1000-GAP,rot:p.rot}));
/* 1D82 (asked: the best plan) · the floor searched. The quick ways put one package after the other and never look back; here the lowest place along the deck is filled next, and of
   all that can stand there the few ways that lose the least floor are followed side by side (a beam search along the skyline of the load).
   rects: [[length, width]] in whole mm, the gap in them. Returns the ways found, each [{x, y, l, w, rot}] in the order of rects, the shortest load first; [] when none is */
function searchFloor(LL,WW,rects,beam){
  const n=rects.length;let A=0;for(const q of rects)A+=q[0]*q[1];const allow=LL*WW-A;if(!n||allow<0)return [];
  const T=[],at=new Map();rects.forEach((q,i)=>{const a=Math.max(q[0],q[1]),b=Math.min(q[0],q[1]),k=a*1e5+b;let t=at.get(k);if(t===undefined){t=T.length;at.set(k,t);T.push({a,b,n:0,ids:[]})}T[t].n++;T[t].ids.push(i)});
  const K=T.length,MU=.05,fine=.002*A/n;if(T.some(t=>t.b>WW||t.b>LL||t.a>LL&&t.a>WW))return [];
  let S=[{Y:[0],X:[0],left:T.map(t=>t.n),lost:0,put:0,back:null,p:null}],work=0;
  for(let lev=0;lev<n;lev++){const C=[];
    for(const s of S){let Y=s.Y,X=s.X,lost=s.lost;const left=s.left;let md=Infinity;for(let t=0;t<K;t++)if(left[t]&&T[t].b<md)md=T[t].b;
      for(let g=0;g<40;g++){const k=Y.length;let i=0;for(let j=1;j<k;j++)if(X[j]<X[i])i=j;
        const x=X[i],y=Y[i],w=(i+1<k?Y[i+1]:WW)-y,hl=i>0?X[i-1]-x:LL-x,hr=i+1<k?X[i+1]-x:LL-x,right=hr>hl,hi=right?hr:hl,lo=right?hl:hr;let any=false;
        if(w>=md)for(let t=0;t<K;t++){if(!left[t])continue;const q=T[t];for(let r=0;r<2;r++){if(r&&q.a===q.b)break;const p=r?q.a:q.b,l=r?q.b:q.a;if(p>w||x+l>LL)continue;any=true;
          // what nothing that is left can use any more: a strip beside it, the end of the deck behind it
          const rest=w-p,end=LL-x-l;let v=lost;if(rest>0&&rest<md)v+=rest*Math.min(l,lo);if(end>0&&end<md)v+=end*p;if(v>allow)continue;
          C.push({v:v-MU*(s.put+p*l)-(rest===0?fine:0)-(l===hi||rest===0&&l===lo?fine:0),s,Y,X,lost,i,x,y:right?y+rest:y,p,l,t,right,rest})}}
        // or the place is left empty, up to its lower neighbour
        if(k===1)break;lost+=w*lo;if(lost>allow||any&&g>=1)break;
        const nx=x+lo,Y2=[],X2=[];for(let j=0;j<k;j++){const u=j===i?nx:X[j];if(Y2.length&&X2[X2.length-1]===u)continue;Y2.push(Y[j]);X2.push(u)}Y=Y2;X=X2}}
    work+=C.length;if(!C.length){WORK.n+=work;return []}C.sort((a,b)=>a.v-b.v);const N=[],seen=new Set();
    for(const c of C){if(N.length>=beam)break;const {Y,X,i,x,p,l}=c,Y2=[],X2=[],add=(y,v)=>{if(X2.length&&X2[X2.length-1]===v)return;Y2.push(y);X2.push(v)};
      for(let j=0;j<Y.length;j++){if(j!==i)add(Y[j],X[j]);else if(c.right){if(c.rest>0)add(Y[j],x);add(c.y,x+l)}else{add(Y[j],x+l);if(c.rest>0)add(Y[j]+p,x)}}
      const left=c.s.left.slice();left[c.t]--;const h=Y2.join()+'|'+X2.join()+'|'+left.join();if(seen.has(h))continue;seen.add(h);
      N.push({Y:Y2,X:X2,left,lost:c.lost,put:c.s.put+p*l,back:c.s,p:{t:c.t,x:c.x,y:c.y,l,w:p}})}
    S=N}
  WORK.n+=work;
  return S.map(s=>{const pl=new Array(n),used=T.map(()=>0);for(let q=s;q.back;q=q.back){const d=q.p,i=T[d.t].ids[used[d.t]++];pl[i]={x:d.x,y:d.y,l:d.l,w:d.w,rot:d.l!==rects[i][0]}}return {pl,m:Math.max(...s.X)}}).sort((a,b)=>a.m-b.m).map(o=>o.pl)}

/** the width a load may take: the deck — or, on a special trailer with a permit, as wide as the widest piece on it */
function floorW(V,stacks){if(!(V.special&&V.permitW>V.deckW))return V.deckW;let w=V.deckW;for(const s of stacks){const n=Math.min(s.L,s.W);if(n>w&&n<=V.permitW+EPS)w=n}return w}
/** do these stacks go on one lorry — and where, so every axle is within its limit? */
const HOWS=['front','fit'],BEAMS=[8,30];
const ORDERS=[(a,b)=>b.area-a.area||b.kg-a.kg,(a,b)=>b.L-a.L||b.area-a.area,(a,b)=>b.kg-a.kg||b.area-a.area,(a,b)=>b.kg/b.area-a.kg/a.area||b.area-a.area];
/* 1C85: the work done, counted (not timed) — so the same list on the same lorry types always gives the same plan, on a
   fast PC or a slow phone; the time is only a guard */
const WORK={n:0};
/** beams: how wide the floor is searched when the quick ways find no place (none: not at all); given: where they stand already, tried first */
function arrange(V,stacks,beams,given){
  const W=stacks.reduce((s,x)=>s+x.kg,0);
  if(stacks.some(s=>s.h>V.maxH+EPS))return {ok:false,why:'height'};
  if(W>V.payMax+EPS)return {ok:false,why:'weight',W};
  const win=W>0?cogWindow(V,W):[0,V.deckL];if(!win)return {ok:false,why:'weight',W};
  let best=null,room=false;
  const W0=floorW(V,stacks);
  if(stacks.reduce((s,x)=>s+(x.L+GAP)*(x.W+GAP),0)>(V.deckL+GAP)*(W0+GAP)+EPS)return {ok:false,why:'room',W};     // more floor than there is
  WORK.n+=8*stacks.length+4;
  const mg=Math.min(.5,.25*Math.max(0,win[1]-win[0])),limit=W>.25*V.payMax?SIDE*V.deckW:Infinity;
  const look=(pl,maxX,mirror,turned)=>{
    const slack=V.deckL-maxX,c0=W>0?pl.reduce((s,p)=>s+p.s.kg*(p.x+alongOf(p)),0)/W:0,c=mirror?maxX-c0:c0;
    // the load as far forward as the axles allow (against the headboard, as it is loaded), keeping its centre a little
    // inside the window where every axle holds; among those, the shortest move back, then the shortest load
    const want=c>=win[0]+mg?c:Math.min(c+slack,win[0]+mg),inside=want>=win[0]-EPS&&want<=win[1]+EPS;
    const margin=inside?Math.min(want-win[0],win[1]-want):-Math.min(Math.abs(want-win[0]),Math.abs(want-win[1]));
    // 1D09: and its weight over the middle of the deck, not on one side (within a tenth of the width)
    const sd=turned||sideways(pl,W0,W),level=sd.off<=limit+EPS;
    const safe=inside&&margin>=mg-1e-6;
    const rank=(level?4:0)+(inside?2:0)+(safe?1:0),better=!best?true:rank!==best.rank?rank>best.rank:!level?sd.off<best.side-1e-9:safe?(want-c<best.shift-1e-6||(Math.abs(want-c-best.shift)<1e-6&&maxX<best.maxX)):margin>best.margin+1e-9;
    if(better)best={pl,mirror,shift:want-c,cog:want,margin,inside,maxX,safe,side:sd.off,ys:sd.ys,fl:sd.fl,level,rank};return sd};
  const seen=[];
  if(given){room=true;const maxX=given.reduce((m,p)=>Math.max(m,p.x+p.l),0),sd=look(given,maxX,false);look(given,maxX,true,sd);seen.push([given,maxX,sd])}
  if(!(given&&best.inside&&best.level))for(const how of HOWS)for(const cmp of ORDERS){
    const F=new Floor(V.deckL+GAP,W0+GAP),pl=[];let fail=false;
    for(const s of stacks.slice().sort(cmp)){const r=F.find(s.L+GAP,s.W+GAP,how);if(!r){fail=true;break}F.place(r);pl.push({s,x:r.x,y:r.y,l:r.w-GAP,w:r.h-GAP,rot:r.rot})}
    if(fail)continue;room=true;
    const maxX=pl.reduce((m,p)=>Math.max(m,p.x+p.l),0),sd=look(pl,maxX,false);look(pl,maxX,true,sd);seen.push([pl,maxX,sd])}
  // 1D82: no place for one of them in the quick ways, or the weight is wrong in all of them: the floor is searched
  if(beams&&!(best&&best.inside&&best.level)){const o=stacks.slice().sort((a,b)=>b.area-a.area||b.L-a.L||b.kg-a.kg||(boxKey(a.boxes[0])<boxKey(b.boxes[0])?-1:1)),g=GAP*1000,it=o.map(s=>[mm(s.L)+g,mm(s.W)+g]);
    for(const beam of beams){if(best&&best.inside&&best.level)break;
      for(const q of searchFloor(Math.floor((V.deckL+GAP)*1000+1e-6),Math.floor((W0+GAP)*1000+1e-6),it,beam)){const pl=onDeck(o,q),maxX=pl.reduce((m,p)=>Math.max(m,p.x+p.l),0),sd=look(pl,maxX,false);room=true;look(pl,maxX,true,sd);seen.push([pl,maxX,sd]);if(best.inside&&best.level)break}}}
  // 1D09: no order of packing keeps the axles (or the two halves of a container) within their limits: the rows of the load change
  // places along the deck until they do
  if(best&&!(best.inside&&best.level))for(const [pl,maxX,sd] of seen){if(best.inside&&best.level)break;const q=reorder(pl,maxX,V.deckL,win,mg,W);if(q)look(q,maxX,false,{off:sd.off,ys:sd.ys,fl:sd.fl})}
  if(!best)return {ok:false,why:room?'axle':'room',W};
  const placed=best.pl.map((p,k)=>({s:p.s,x:(best.mirror?best.maxX-p.x-p.l:p.x)+best.shift,y:best.ys[k],l:p.l,w:p.w,rot:p.rot,mx:best.mirror,my:best.fl[k]}));
  const loads=axleLoads(V,placed.map(p=>({x:p.x+alongOf(p),kg:p.s.kg})));
  const holds=best.inside&&loads.axles.every(a=>a.kg<=a.limit+1)&&loads.gross.every(g=>g.kg<=g.limit+1),ok=holds&&best.level;
  return {ok,why:ok?'':holds?'side':'axle',placed,W,cog:best.cog,win,loads,maxX:best.maxX,side:best.side}}
/* 1D09 · the weight across the deck: at most a tenth of the deck's width off its middle line (one side of the springs and tyres carries
   more, and a loaded lorry leans in a bend) */
const SIDE=.1;
/** the rows of a load: packages that overlap along the deck move together — and those with less than the working gap between them (1D82: one turned over stood 2 cm from the next) */
let apart=GAP-1e-4;
function rowsOf(pl){const o=pl.map((p,k)=>({p,k})).sort((a,b)=>a.p.x-b.p.x),out=[];
  for(const q of o){const r=out[out.length-1];if(r&&q.p.x<r.x1+apart){r.items.push(q);r.x1=Math.max(r.x1,q.p.x+q.p.l)}else out.push({x0:q.p.x,x1:q.p.x+q.p.l,items:[q]})}return out}
/** each row moved across the deck, or turned over from left to right, so that the weight is over the middle: {off, ys} */
function sideways(pl,W0,W){
  const ys=pl.map(p=>p.y),fl=pl.map(()=>false),rows=rowsOf(pl).map(r=>{const lo=Math.min(...r.items.map(q=>q.p.y)),hi=Math.max(...r.items.map(q=>q.p.y+q.p.w)),kg=r.items.reduce((s,q)=>s+q.p.s.kg,0);
    const c=kg>0?r.items.reduce((s,q)=>s+q.p.s.kg*(q.p.y+acrossOf(q.p)),0)/kg-lo:(hi-lo)/2,free=Math.max(0,W0-(hi-lo));
    return {r,lo,hi,kg,c,free}});
  // what each row adds: its centre may stand between c and c + free from the edge — or, turned over, as far from the other edge
  rows.sort((a,b)=>b.kg*Math.abs(b.c-W0/2)-a.kg*Math.abs(a.c-W0/2));let m=0;
  for(const w of rows){let best=null;
    for(const flip of [false,true]){const c0=flip?(w.hi-w.lo)-w.c:w.c,d=Math.min(c0+w.free,Math.max(c0,W0/2))-W0/2,v=Math.abs(m+w.kg*d);if(!best||v<best.v-1e-9)best={v,flip,at:d+W0/2-c0,d,c0}}
    w.flip=best.flip;w.at=best.at;w.c0=best.c0;w.d=best.d;m+=w.kg*best.d}
  // what is left over: rows with room beside them move a little the other way
  for(const w of rows){if(Math.abs(m)<1e-6||!(w.kg>0))continue;const room=m>0?-w.at:w.free-w.at,mv=m>0?Math.max(room,-m/w.kg):Math.min(room,-m/w.kg);w.at+=mv;m+=w.kg*mv}
  for(const w of rows)for(const q of w.r.items){fl[q.k]=w.flip;ys[q.k]=w.at+(w.flip?w.hi-(q.p.y+q.p.w):q.p.y-w.lo)}
  return {off:W>0?Math.abs(m)/W:0,ys,fl}}
/** the rows of the load in another order along the deck, so that its centre comes inside the window — or null */
function reorder(pl,maxX,deckL,win,mg,W){
  const rows=rowsOf(pl);if(rows.length<2||!(W>0))return null;const slack=deckL-maxX;
  const R=rows.map((r,i)=>({r,i,len:r.x1-r.x0,gap:i+1<rows.length?Math.max(GAP,rows[i+1].x0-r.x1):GAP,kg:r.items.reduce((s,q)=>s+q.p.s.kg,0),m:r.items.reduce((s,q)=>s+q.p.s.kg*(q.p.x-r.x0+alongOf(q.p)),0)}));
  const cog=o=>{let x=0,m=0;for(const r of o){m+=r.kg*x+r.m;x+=r.len+GAP}return m/W};
  const far=o=>{const c=cog(o);return Math.max(0,win[0]+mg-(c+slack),c-(win[1]-mg))};
  let best=null;
  for(const start of [R.slice(),R.slice().sort((a,b)=>b.kg/b.len-a.kg/a.len),R.slice().sort((a,b)=>a.kg/a.len-b.kg/b.len)]){
    const o=start;let d=far(o);
    for(let g=0;g<30&&d>1e-6;g++){let mv=null;for(let i=0;i<o.length;i++)for(let j=i+1;j<o.length;j++){[o[i],o[j]]=[o[j],o[i]];const e=far(o);[o[i],o[j]]=[o[j],o[i]];if(e<d-1e-6&&(!mv||e<mv.e))mv={i,j,e}}
      if(!mv)break;[o[mv.i],o[mv.j]]=[o[mv.j],o[mv.i]];d=mv.e}
    if(!best||d<best.d-1e-9)best={d,o:o.slice()};if(best.d<=1e-6)break}
  const out=pl.slice();let x=0;for(const r of best.o){for(const q of r.r.items)out[q.k]=Object.assign({},q.p,{x:x+q.p.x-r.r.x0});x+=r.len+GAP}
  return x-GAP<=maxX+1e-6?out:null}

/* ── one lorry filled: floor and weight both used, the heavy-short and the light-long together ── */
function fill(V,pool,mode,rnd){WORK.n+=pool.length;
  const pay=V.payMax;if(!(pay>0))return null;
  const how=rnd&&rnd()<.5?'fit':'front',noise=new Map();   // a restart: a slightly different choice each time
  const A=V.deckL*V.deckW,F=new Floor(V.deckL+GAP,floorW(V,pool)+GAP),chosen=[],free=new Set(pool);let kg=0,area=0;
  const score=s=>{const a=s.area/A,k=s.kg/pay,fa=area/A,fk=kg/pay;
    if(mode==='area')return a+.15*k+.02*s.L/V.deckL;
    if(mode==='kg')return k+.15*a+.02*s.L/V.deckL;
    return a*(1+3*Math.max(0,fk-fa))+k*(1+3*Math.max(0,fa-fk))+.02*s.L/V.deckL};
  const sc=rnd?s=>{if(!noise.has(s))noise.set(s,.75+rnd()*.5);return score(s)*noise.get(s)}:score;
  for(;;){
    const cand=[];for(const s of free)if(kg+s.kg<=pay+EPS&&s.h<=V.maxH+EPS)cand.push({s,v:sc(s)});cand.sort((a,b)=>b.v-a.v);let put=null;
    for(const {s} of cand){const r=F.find(s.L+GAP,s.W+GAP,how);if(r){put={s,r};break}}
    if(!put)break;F.place(put.r);free.delete(put.s);chosen.push(put.s);kg+=put.s.kg;area+=put.s.area}
  let res=arrange(V,chosen);
  // the load cannot be placed so the axles hold: take off the package that helps most, until it can
  while(!res.ok&&chosen.length){let pick=null;
    for(const s of chosen.slice(-12)){const t=arrange(V,chosen.filter(x=>x!==s));if(t.ok&&(!pick||s.kg<pick.s.kg))pick={s,t}}
    if(!pick){const s=chosen.reduce((m,x)=>x.kg>m.kg?x:m,chosen[0]);chosen.splice(chosen.indexOf(s),1);res=arrange(V,chosen);continue}
    chosen.splice(chosen.indexOf(pick.s),1);res=pick.t}
  return chosen.length?{chosen,res}:null}

/* 1D82 · one lorry filled from all that is left: the same search along the skyline, but not everything has to go on. What counts is the floor that is used (and, when the list is
   heavy, the weight); a lorry that is heavy early has floor left over at the end, so the weight goes along with the floor.
   o: {beam, heavy: what a full payload is worth in decks of floor, rnd, order: 1 the heavy ones of a size first, -1 the light ones}. Returns [[{k (the stack), x, y, l, w, rot}] …], the best first */
function pickFloor(V,stacks,o){
  const g=GAP*1000,LL=Math.floor((V.deckL+GAP)*1000+1e-6),WW=Math.floor((V.deckW+GAP)*1000+1e-6),pay=V.payMax+EPS,DECK=LL*WW,beam=o.beam||6,rnd=o.rnd,heavy=(o.heavy||0)*DECK/V.payMax;
  const T=[],at=new Map();stacks.forEach((s,k)=>{const a=mm(s.L)+g,b=mm(s.W)+g,key=Math.max(a,b)*1e5+Math.min(a,b);let t=at.get(key);if(t===undefined){t=T.length;at.set(key,t);T.push({a:Math.max(a,b),b:Math.min(a,b),n:0,ids:[],long:a>=b})}T[t].n++;T[t].ids.push(k)});
  const K=T.length,MU=.12,keep=3*beam,snug=.003*DECK;for(const t of T){if(o.order)t.ids.sort((x,y)=>o.order*(stacks[y].kg-stacks[x].kg));t.w=rnd?.8+.4*rnd():1;t.v=t.a*t.b*t.w}
  const TA=T.map(t=>t.a),TB=T.map(t=>t.b);
  let S=[{Y:[0],X:[0],left:T.map(t=>t.n),lost:0,put:0,val:0,kg:0,back:null,p:null}],work=0;const done=[];
  for(let lev=0;lev<80&&S.length;lev++){const C=[];let worst=Infinity;
    for(const s of S){let Y=s.Y,X=s.X,lost=s.lost,some=false;const left=s.left;let md=Infinity;for(let t=0;t<K;t++)if(left[t]>0&&TB[t]<md)md=TB[t];
      for(let h=0;h<60;h++){const k=Y.length;let i=0;for(let j=1;j<k;j++)if(X[j]<X[i])i=j;
        const x=X[i],y=Y[i],w=(i+1<k?Y[i+1]:WW)-y,hl=i>0?X[i-1]-x:LL-x,hr=i+1<k?X[i+1]-x:LL-x,right=hr>hl,hi=right?hr:hl,lo=right?hl:hr,room=LL-x;let any=false;
        if(w>=md)for(let t=0;t<K;t++){const b=TB[t];if(!left[t]||b>w||b>room)continue;const q=T[t],kk=q.ids[q.n-left[t]],skg=stacks[kk].kg,kg=s.kg+skg;if(kg>pay)continue;const a=TA[t];
          for(let r=0;r<2;r++){if(r&&a===b)break;const p=r?a:b,l=r?b:a;if(p>w||l>room)continue;any=true;work++;
            const rest=w-p,end=room-l;let v=lost;if(rest>0&&rest<md)v+=rest*Math.min(l,lo);if(end>0&&end<md)v+=end*p;
            const put=s.put+p*l,val=s.val+q.v+heavy*skg*q.w,over=kg/V.payMax-(put+lost)/DECK;
            v-=MU*val;if(over>.12)v+=.5*DECK*(over-.12);if(rest===0)v-=snug;if(l===hi||rest===0&&l===lo)v-=snug;
            if(v>=worst)continue;
            const c={v,s,Y,X,lost,i,x,y:right?y+rest:y,p,l,t,right,rest,kk,kg,put,val};let z=C.length;C.push(c);while(z>0&&C[z-1].v>v){C[z]=C[z-1];z--}C[z]=c;if(C.length>keep)C.pop();if(C.length===keep)worst=C[keep-1].v}}
        if(any)some=true;if(k===1)break;lost+=w*lo;if(any&&h>=1||some&&lost-s.lost>.04*DECK)break;
        const nx=x+lo,Y2=[],X2=[];for(let j=0;j<k;j++){const u=j===i?nx:X[j];if(Y2.length&&X2[X2.length-1]===u)continue;Y2.push(Y[j]);X2.push(u)}Y=Y2;X=X2}
      if(!some&&s.p)done.push(s)}
    const N=[],seen=new Set();
    for(const c of C){if(N.length>=beam)break;const {Y,X,i,x,p,l}=c,Y2=[],X2=[],add=(y,v)=>{if(X2.length&&X2[X2.length-1]===v)return;Y2.push(y);X2.push(v)};
      for(let j=0;j<Y.length;j++){if(j!==i)add(Y[j],X[j]);else if(c.right){if(c.rest>0)add(Y[j],x);add(c.y,x+l)}else{add(Y[j],x+l);if(c.rest>0)add(Y[j]+p,x)}}
      let h1=7,h2=11;for(let j=0;j<X2.length;j++){h1=Math.imul(h1,31)+X2[j]|0;h2=Math.imul(h2,131)+Y2[j]|0}for(let t=0;t<K;t++){const u=c.s.left[t]-(t===c.t?1:0);h1=Math.imul(h1,31)+u|0;h2=Math.imul(h2,131)+u|0}
      const h=(h1>>>0)*2097152+(h2>>>11);if(seen.has(h))continue;seen.add(h);const left=c.s.left.slice();left[c.t]--;
      N.push({Y:Y2,X:X2,left,lost:c.lost,put:c.put,val:c.val,kg:c.kg,back:c.s,p:{k:c.kk,x:c.x,y:c.y,l,w:p,rot:(l>p)!==T[c.t].long&&l!==p}})}
    S=N}
  WORK.n+=work;for(const s of S)if(s.p)done.push(s);
  return done.sort((a,b)=>b.val-a.val).slice(0,8).map(s=>{const out=[];for(let q=s;q.back;q=q.back)out.push(q.p);return out.reverse()})}
/** one lorry filled well: {chosen, res} as fill() gives it, or null */
function fillWell(V,pool,o){
  const list=pickFloor(V,pool,o);if(!list.length)return null;let first=null;
  for(const pl of list){const st=pl.map(p=>pool[p.k]),res=arrange(V,st,null,onDeck(st,pl));if(res.ok)return {chosen:st,res};if(!first)first=st}
  // the weight stands wrong in all of them: packages come off until it does not
  const chosen=first.slice();for(let g=0;g<6&&chosen.length>1;g++){let pick=null;for(const s of chosen){const t=arrange(V,chosen.filter(x=>x!==s));if(t.ok&&(!pick||s.area<pick.s.area))pick={s,t}}
    if(pick){chosen.splice(chosen.indexOf(pick.s),1);return {chosen,res:pick.t}}chosen.splice(chosen.indexOf(chosen.reduce((m,x)=>x.kg>m.kg?x:m,chosen[0])),1);const t=arrange(V,chosen);if(t.ok)return {chosen,res:t}}
  return null}

/* ── the whole list ── */
/* 1D66 · a flat rack or an open top carries only what goes through no container door (b.oog: it stands in the open, lashed on its own); the open top through its
   doors, or from above through the roof */
const throughRoof=(b,V)=>b.H<=V.doorH+EPS&&Math.min(b.L,b.W)<=V.doorW+EPS||Math.min(b.L,b.W)<=V.roofW+EPS&&Math.max(b.L,b.W)<=V.roofL+EPS;
const fits=(b,V)=>(!V.open||!!b.oog&&(V.open!=='top'||throughRoof(b,V)))&&b.L<=V.deckL+EPS&&(b.W<=V.deckW+EPS||(V.special&&V.permitW>0&&b.W<=V.permitW+EPS&&b.L>=b.W))&&b.H<=V.maxH+EPS&&b.kg<=V.payMax+EPS&&(V.kind!=='container'||!!V.open||Math.min(b.L,b.W)<=V.doorW+EPS);   // a container: through its door
function whyNot(b,types){
  if(!types.length)return 'no lorry type is chosen';
  const longest=Math.max(...types.map(V=>V.deckL)),widest=Math.max(...types.map(V=>V.special&&V.permitW>V.deckW?V.permitW:V.deckW)),spec=types.some(V=>V.special),tallest=Math.max(...types.map(V=>V.maxH)),heaviest=Math.max(...types.map(V=>V.payMax));
  const box=types.every(V=>V.kind==='container');
  if(!box&&b.L>longest+EPS)return `${b.L.toFixed(2)} m long — longer than any deck (${longest.toFixed(2)} m): ${longest>=18?'a modular heavy-haul trailer (ask a specialist haulier)':'an extendable trailer'}`;
  const rack=types.some(V=>V.open==='rack');
  if(box&&rack)return `${b.L.toFixed(2)} × ${b.W.toFixed(2)} × ${b.H.toFixed(2)} m, ${Math.round(b.kg).toLocaleString('en-MY')} kg — too big for a flat rack too: break bulk (ask the forwarder for a conventional vessel)`;
  if(box&&b.L>longest+EPS)return `${b.L.toFixed(2)} m long — longer than a 40ft container inside (${longest.toFixed(2)} m): a flat rack or break bulk`;
  if(box&&(b.W>widest+EPS||Math.min(b.L,b.W)>Math.max(...types.map(V=>V.doorW))+EPS))return `${b.W.toFixed(2)} m wide — wider than a container door (${Math.max(...types.map(V=>V.doorW)).toFixed(2)} m): a flat rack or open top`;
  if(b.W>widest+EPS)return `${b.W.toFixed(2)} m wide — wider than any lorry may carry (${widest.toFixed(2)} m): ${spec?'ask a specialist haulier':'a wide-load permit and escort'}`;
  if(b.H>tallest+EPS)return `${b.H.toFixed(2)} m high — higher than any lorry may load (${tallest.toFixed(2)} m): ${spec?'ask a specialist haulier':'a low loader'}`;
  if(types.every(V=>V.kind==='container')&&b.H>Math.max(...types.map(V=>V.doorH))+EPS)return `${b.H.toFixed(2)} m high — higher than the container doors (${Math.max(...types.map(V=>V.doorH)).toFixed(2)} m): an open top or flat rack`;
  if(b.kg>heaviest+EPS)return `${Math.round(b.kg).toLocaleString('en-MY')} kg — more than any lorry carries within its axle limits (${Math.round(heaviest).toLocaleString('en-MY')} kg)${types.some(V=>V.special)?': a modular heavy-haul trailer (ask a specialist haulier)':''}`;
  return 'no single lorry type takes its length, width, height and weight together'}
/* what a trip costs, to compare the types: its rate when every type has one; otherwise an index by size (a 5-ton lorry
   about 0.38 of a 40ft trailer, a 10-wheeler 0.62, a 20ft trailer 0.78, the special trailers 1.9–3.4) — a type without one
   is judged from what it carries */
const costIdx=V=>V.cost>0?V.cost:V.kind==='container'?1:Math.min(1.2,.25+.032*V.payMax/1000);
const costOf=(V,rated)=>rated?V.rate:1e3*costIdx(V);

/** 1C85 · one plan: lorry after lorry, the one that carries most of what is left for what it costs (or, flat, the most
    alone — the big ones first). Returns the lorries and what no lorry took (avail is counted down). */
function build(pool,TT,avail,mode,rr,flat,rated,over){
  let rest=pool.slice();const lorries=[];
  while(rest.length){
    let best=null;const totKg=rest.reduce((s,b)=>s+b.kg,0)||1,totA=rest.reduce((s,b)=>s+b.L*b.W,0)||1;
    for(const V of TT){if(!(avail.get(V.id)>0))continue;
      const mine=rest.filter(b=>fits(b,V));if(!mine.length)continue;
      const f=fill(V,stacksFor(mine,V),mode,rr);if(!f)continue;
      const bx=f.chosen.flatMap(s=>s.boxes),all=bx.length===rest.length;
      const share=Math.max(bx.reduce((s,b)=>s+b.kg,0)/totKg,bx.reduce((s,b)=>s+b.L*b.W,0)/totA);
      const val=all?1e6-costOf(V,rated):flat?share*(1+1e-3/costIdx(V)):share/(costOf(V,rated)+over);
      if(!best||val>best.val)best={V,f,bx,val}}
    if(!best)break;
    avail.set(best.V.id,avail.get(best.V.id)-1);
    lorries.push({V:best.V,boxes:best.bx,res:best.f.res});const used=new Set(best.bx);rest=rest.filter(b=>!used.has(b))}
  return {lorries,rest}}
/* 1D82 (asked: the best plan) · how full a lorry is, and the room on it that more of this list could use: the floor left, as far as the weight that is left goes with it (mix: how
   heavy the list is for its floor). The room is worth more when it is together on one lorry than a little on each */
function measure(l,mix){const f=l.res.placed.reduce((s,p)=>s+(p.l+GAP)*(p.w+GAP),0)/((l.V.deckL+GAP)*(floorW(l.V,l.res.placed.map(p=>p.s))+GAP)),w=l.res.W/l.V.payMax;l.spare=Math.max(0,Math.min(1-f,(1-w)/mix));return l}
const together=ls=>ls.reduce((s,l)=>s+(l.spare+l.spare*l.spare)*l.V.deckL,0);
const mixOf=(boxes,V)=>{let kg=0,a=0;for(const b of boxes){kg+=b.kg;a+=(b.L+GAP)*(b.W+GAP)}return Math.min(5,Math.max(.25,(kg/V.payMax)/(.7*a/((V.deckL+GAP)*(V.deckW+GAP))||1)))};
/** lorry after lorry from a pool of packages, each filled well, the one that carries most for its price first. o: as for pickFloor, way: how they are stacked. null when a package is
    left over or it costs more than `limit` */
function buildWell(pool,TT,avail,o,rated,over,limit,mix){
  let rest=pool.slice(),sum=0;const out=[];
  while(rest.length){let best=null,kg=0,ar=0;for(const b of rest){kg+=b.kg;ar+=b.L*b.W}
    for(const V of TT){if(!(avail.get(V.id)>0))continue;const c=costOf(V,rated)+over;if(sum+c>limit+1e-6)continue;
      if(best&&Math.min(1,V.payMax/(kg||1))/c<=best.val&&3*V.deckL*V.deckW/(ar||1)/c<=best.val)continue;   // it cannot carry more for its price
      const mine=rest.filter(b=>fits(b,V));if(!mine.length)continue;
      const st=stacksFor(mine,V,o.way),f=V.special?fill(V,st,o.heavy?'balance':'area',o.rnd):fillWell(V,st,o);if(!f)continue;
      const bx=f.chosen.flatMap(s=>s.boxes),all=bx.length===rest.length;let k=0,a=0;for(const b of bx){k+=b.kg;a+=b.L*b.W}
      const val=all?1e6-c:Math.max(kg?k/kg:0,a/ar)/c;if(!best||val>best.val)best={V,f,bx,val,c}}
    if(!best)return null;avail.set(best.V.id,avail.get(best.V.id)-1);sum+=best.c;
    out.push(measure({V:best.V,boxes:best.bx,res:best.f.res},mix));const on=new Set(best.bx);rest=rest.filter(b=>!on.has(b))}
  return out}
/** 1D82 · a plan made better: 2 to 4 of its lorries (the ones with room more often) are emptied and filled again in four ways — kept when it costs less, or the same with the room
    left more together. It ends when the work is done, or when nothing better came for long */
function rebuild(lorries,types,rated,over,rnd,wEnd,stop,mix){
  const cost=ls=>ls.reduce((s,l)=>s+costOf(l.V,rated)+over,0),cap=new Map(types.map(V=>[V.id,V.count==null?Infinity:V.count])),one=a=>a[Math.floor(rnd()*a.length)];
  let cur=lorries.slice(),best=cur,bestS=cost(cur),miss=0;for(const l of cur)measure(l,mix);
  while(cur.length>1&&WORK.n<wEnd&&!stop()&&miss++<400+250*cur.length){
    const by=cur.slice().sort((a,b)=>b.spare-a.spare),k=Math.min(cur.length,2+Math.floor(rnd()*3)),pick=new Set([by[Math.floor(rnd()*rnd()*by.length)]]);let g=0;
    while(pick.size<k&&g++<50)pick.add(by[Math.floor(Math.pow(rnd(),1.3)*by.length)]);
    const sub=[...pick],pool=sub.flatMap(l=>l.boxes),s0=cost(sub),c0=together(sub),left=new Map(cap);for(const l of cur)if(!pick.has(l)&&left.has(l.V.id))left.set(l.V.id,left.get(l.V.id)-1);let bb=null;
    for(let j=0;j<5;j++){let X;
      if(j<4)X=buildWell(pool,types,new Map(left),{beam:one([4,8,16]),heavy:one([0,.3,.6,1]),rnd:j?rnd:null,order:one([-1,0,1]),way:Math.floor(rnd()*8)},rated,over,bb?bb.s:s0,mix);
      // and the quick way of filling, the emptiest lorry given to the others, each on the cheapest type that carries its load
      else{const avail=new Map(left),r=build(pool,types,avail,one(['balance','area','kg']),rnd()<.3?null:rnd,rnd()<.5?1:0,rated,over);if(r.rest.length)continue;if(r.lorries.length>1)improve(r.lorries,types,avail,rated,Date.now(),1e4,WORK.n+30000);X=r.lorries.map(l=>measure(l,mix))}
      if(!X)continue;
      const s=cost(X),c=together(X);if(!bb||s<bb.s-1e-6||Math.abs(s-bb.s)<1e-6&&c>bb.c)bb={X,s,c}}
    if(bb&&(bb.s<s0-1e-6||bb.s<s0+1e-6&&bb.c>c0+1e-9)){cur=cur.filter(l=>!pick.has(l)).concat(bb.X);const s=cost(cur);if(s<bestS-1e-6||bb.c>c0+.02*together(cur)){miss=0}if(s<bestS+1e-6){bestS=s;best=cur}}}
  return best}
/** every lorry on the cheapest type that carries all of its load, the floor searched */
function cheapen(lorries,types,rated){const n=new Map();for(const l of lorries)n.set(l.V.id,(n.get(l.V.id)||0)+1);
  for(const l of lorries)for(const V of types.slice().sort((a,b)=>costOf(a,rated)-costOf(b,rated))){if(!(costOf(V,rated)<costOf(l.V,rated)))break;if(V.count!=null&&(n.get(V.id)||0)>=V.count||tooHeavy(l.boxes,V)||!l.boxes.every(b=>fits(b,V)))continue;
    const r=load(V,l.boxes);if(r.ok){n.set(l.V.id,n.get(l.V.id)-1);n.set(V.id,(n.get(V.id)||0)+1);l.V=V;l.res=r;break}}}
/** a plan kept as groups, as the search uses it: [{V, boxes, res}] — or null when one of them does not hold any more */
function revive(groups,items,all){
  const byId=new Map(all.map(V=>[V.id,V])),byKey=new Map(items.map(b=>[boxKey(b),b])),out=[],used=new Set();
  for(const g of Array.isArray(groups)?groups:[]){const V=byId.get(g&&g.type);if(!V||V.problem||!(V.payMax>0))return null;const bx=(g.keys||[]).map(k=>byKey.get(k));
    if(!bx.length)continue;if(bx.some(b=>!b||used.has(b)||!fits(b,V)))return null;bx.forEach(b=>used.add(b));
    const kept=asGiven(V,bx,g.on,g.pos),r=kept&&kept.ok?kept:load(V,bx);if(!r.ok)return null;out.push({V,boxes:bx,res:r})}
  return out}
/** the packages that go through no door of the containers chosen (b.oog is set on each) */
function markOog(boxes,types){const closed=types.filter(V=>!V.open),out=[];for(const b of boxes){b.oog=b.L>0&&b.W>0&&b.H>0&&closed.length>0&&!closed.some(V=>fits(b,V));if(b.oog)out.push(b)}return out}
function optimize(boxes,fleet,opt){
  opt=opt||{};const t0=Date.now(),budget=num(opt.ms)||2500;
  const all=(fleet||FLEET).map(vehicle);
  const types=all.filter(V=>V.on&&!V.problem&&V.payMax>0&&(V.count==null||V.count>0));
  // 1C82: every package on a lorry — one that no chosen type carries (too long, too high, too wide, too heavy) brings in the
  // cheapest special trailer that does (turned off or not in the list: the typical one), and only for as many as it needs
  const lorryList=!all.length||all.some(V=>V.kind!=='container');let pool=[];
  // 1D66: the same for sea freight: an open top or a flat rack for what goes through no door of the containers chosen
  if(!lorryList){const need=markOog(boxes,types);
    if(opt.special!==false&&need.length){pool=all.filter(V=>V.open).concat(CONTAINERS.filter(t=>t.open&&!all.some(V=>V.id===t.id)).map(vehicle));
      for(const V of pool){V.on=true;V.count=null}
      // every type one of them needs; the plan takes the cheaper of them (a short piece on a 20' rack, or two on a 40' one)
      for(const V of pool){const f=need.filter(b=>fits(b,V));if(!f.length)continue;V.auto=true;V.autoFor=f.map(b=>b.label||b.id);if(!types.includes(V))types.push(V);if(!all.includes(V))all.push(V)}
      for(const V of pool)if(!types.includes(V))V.on=false}}
  if(lorryList&&opt.special!==false){
    pool=all.filter(V=>V.special).concat(FLEET.filter(t=>SPECIAL.includes(t.id)&&!all.some(V=>V.id===t.id)).map(vehicle)).filter(V=>!V.problem&&V.payMax>0);
    for(const b of boxes){if(!(b.L>0&&b.W>0&&b.H>0)||types.some(V=>fits(b,V)))continue;
      const c=pool.filter(V=>fits(b,V)).sort((x,y)=>costIdx(x)-costIdx(y))[0];if(!c)continue;
      if(!types.includes(c)){c.auto=true;c.autoFor=[];c.count=null;c.on=true;types.push(c);if(!all.includes(c))all.push(c)}
      if(c.auto)c.autoFor.push(b.label||b.id)}}
  const rated=types.length>0&&types.every(V=>V.rate>0);
  const items=boxes.map(withRule);
  const left=[],ok=[];
  for(const b of items){if(!(b.L>0&&b.W>0&&b.H>0))left.push({b,why:'no size on the list'});else if(types.some(V=>fits(b,V)))ok.push(b);else left.push({b,why:whyNot(b,types.concat(pool.filter(V=>!types.includes(V))))})}
  const runs=[];
  // the lower bound: no plan can do with fewer lorries — reaching it ends the search
  const b0=boundAll(ok,types),floor0=leastOf(b0);
  // restarts with a fixed seed: the same list always gives the same plan; more restarts for smaller lists
  let seed=Math.max(1,Math.round(num(opt.seed))||12345)%2147483647;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
  const tries=num(opt.tries)||Math.max(6,Math.min(40,Math.round(6000/Math.max(1,ok.length))));
  // what a trip costs to compare: its rate (or index) and a quarter of a 40ft trip for every lorry (a lorry more is a
  // driver, a loading bay and a lashing more) — so two 5-ton lorries do not beat one 40ft trailer, and three heavy-haul
  // trailers do not beat five ordinary ones. 1C85: the lorries are chosen by this too, not only the best plan
  const unitCost=rated?Math.min(...types.map(V=>V.rate)):1e3,over=.25*unitCost;
  // each pass picks the next lorry either by what it carries for its price (small lorries for small loads) or by what it
  // carries alone (the big ones first) — the best of both is kept
  const plan=[['balance',null,1],['area',null,1],['kg',null,1],['balance',null,0],['area',null,0],['kg',null,0]];for(let k=0;k<tries;k++)plan.push([['balance','area','kg'][k%3],rnd,k%2]);
  // every other pass leaves the special trailers out where an ordinary lorry carries the package — a dear trailer only
  // for what needs it (the passes are compared on cost, so the cheaper of both is kept)
  const plainT=types.filter(V=>!V.special),needSp=types.filter(V=>V.special&&ok.some(b=>fits(b,V)&&!plainT.some(Q=>fits(b,Q)))),typesB=plainT.concat(needSp);
  const alt=typesB.length<types.length&&plainT.length>0;
  // 1C85: a part of the work for the passes; the rest to make the best plan better still (rebuild below). The
  // work is counted, not timed (about 1,000 units a millisecond on a PC), so a list gives the same plan every time; the
  // clock only stops a very slow device at four times the time
  const w0=WORK.n,workAll=num(opt.work)||budget*1000,guard=budget*4;
  for(const [pi,[mode,rr,flat]] of plan.entries()){
    if(runs.length&&(WORK.n-w0>Math.min(3e5,workAll*.3)||Date.now()-t0>guard||(pi>=6&&runs.some(r=>r.lorries.length<=floor0&&!r.left))))break;   // the six fixed passes always run
    const TT=alt&&pi%2===1?typesB:types;
    const avail=new Map(TT.map(V=>[V.id,V.count==null?Infinity:V.count]));
    const {lorries,rest}=build(ok,TT,avail,mode,rr,flat,rated,over);
    for(const b of rest)left.push({b,why:types.some(V=>fits(b,V))?'no more lorries of the types that carry it':'no lorry type takes it'});
    improve(lorries,TT,avail,rated,Date.now(),budget);   // its own time for each run
    runs.push({lorries,left:rest.length,cost:lorries.reduce((s,l)=>s+costOf(l.V,rated),0),TT})}
  const left2=[];const seen=new Set();for(const x of left)if(!seen.has(x.b)){seen.add(x.b);left2.push(x)}
  // the best run: every package loaded first; then what the trips cost (each lorry with its quarter of a 40ft trip)
  for(const r of runs)r.score=r.cost+over*r.lorries.length;
  runs.sort((a,b)=>a.left-b.left||a.score-b.score||a.lorries.length-b.lorries.length);
  const R=runs[0]||{lorries:[],cost:0};
  // 1D66: a plan there is already (opt.from: a saved plan that is looked at again): the search goes on from it when it is the better one, so the answer is never worse
  if(opt.from&&!R.left){const V0=revive(opt.from,items,all),sc0=ls=>ls.reduce((q,l)=>q+costOf(l.V,rated)+over,0);
    if(V0&&V0.reduce((q,l)=>q+l.boxes.length,0)===ok.length&&sc0(V0)<=sc0(R.lorries)+1e-6)R.lorries=V0}
  // 1D82: beside it plans from the floor search, twelve of them; the best of all is rebuilt a few lorries at a time
  if(R.lorries&&R.lorries.length>1&&!R.left&&opt.repack!==false){
    const sc=ls=>ls.reduce((q,l)=>q+costOf(l.V,rated)+over,0),plain=types.filter(V=>!V.special),mix=mixOf(ok,(plain.length?plain:types).reduce((m,V)=>V.deckL*V.deckW>m.deckL*m.deckW?V:m)),wEnd=w0+workAll;
    let cur=R.lorries.map(l=>measure(l,mix)),s=sc(cur),c=together(cur);
    for(let k=0;k<12&&WORK.n<w0+Math.min(1.2e6,workAll*.5)&&Date.now()-t0<guard;k++){const X=buildWell(ok,types,new Map(types.map(V=>[V.id,V.count==null?Infinity:V.count])),{beam:8,heavy:[0,.3,.6,1][k%4],rnd:k>7||opt.seed&&opt.seed!==12345?rnd:null,order:[0,1,-1][k%3],way:k%8},rated,over,s,mix);
      if(X){const q=sc(X),d=together(X);if(q<s-1e-6||q<s+1e-6&&d>c){cur=X;s=q;c=d}}}
    R.lorries=rebuild(cur,types,rated,over,rnd,wEnd,()=>Date.now()-t0>guard,mix)}
  if(R.lorries&&!R.left)cheapen(R.lorries,types,rated);
  for(const l of R.lorries)settle(l);   // stacked only where the deck is full
  spread(R.lorries);
  const lorries=R.lorries.map((l,k)=>describe(l,k+1));
  // a special trailer that was brought in: for which packages, and why no chosen type takes them
  const base=types.filter(V=>!V.auto);
  for(const l of lorries)if(l.V.auto){l.auto=true;l.needs=l.boxes.filter(b=>!base.some(V=>fits(b,V))).map(b=>({id:b.label||b.id,why:whyNot(b,base)}))}
  lorries.sort((a,b)=>b.fill-a.fill).forEach((l,k)=>l.no=k+1);
  const bound=b0;
  return {lorries,left:left2.filter(x=>!lorries.some(l=>l.boxes.includes(x.b))),types:all,rated,cost:rated?lorries.reduce((s,l)=>s+l.V.rate,0):null,
    bound,boxes:items.length,kg:ok.reduce((s,b)=>s+b.kg,0),ms:Date.now()-t0}}

/** 1C83 · a plan given lorry by lorry — the AI's moves applied to the plan, checked here exactly as the planner checks
    its own: every group on its type, the packages placed on the deck and stacked by their rules, the axles and the gross
    weight worked out. groups: [{type: type id, keys: [box key]}] (key = i:k:label of a box). {ok:false, why, lorry}
    names the first lorry that does not hold; {ok:true, …} has the same form as optimize(). Nothing else is moved. */
/** a lorry of a plan as a group for fixed(): its type, its packages, which one each stands on (-1: the deck) and where the stacks stand. gone (1D82): the packages that are taken
    out — what stood on one of them stands on what is under it, or on the deck in its place */
function groupOf(l,gone){if(typeof gone!=='function')gone=null;const keys=[],on=[],pos=[],mmOf=v=>Math.round(v*1000);
  for(const st of l.stacks){const now=new Map();st.boxes.forEach((b,k)=>{if(gone&&gone(b))return;let u=st.at[k].on;while(u>=0&&!now.has(u))u=st.at[u].on;now.set(k,keys.length);keys.push(boxKey(b));on.push(u<0?-1:now.get(u));
      if(u<0)pos.push(k===0?[mmOf(st.x),mmOf(st.y),(st.rot?1:0)+(st.mx?2:0)+(st.my?4:0)]:[mmOf(st.x+st.at[k].x),mmOf(st.y+st.at[k].y),Math.abs(st.at[k].l-b.L)>1e-6?1:0])})}
  return {type:l.type,keys,on,pos}}
/** the same of a lorry as the planner holds it */
function groupFrom(l){const keys=[],on=[],pos=[];for(const p of l.res.placed){const at0=keys.length;p.s.boxes.forEach((b,k)=>{keys.push(boxKey(b));const u=p.s.at[k].on;on.push(u<0?-1:at0+u)});pos.push([Math.round(p.x*1000),Math.round(p.y*1000),(p.rot?1:0)+(p.mx?2:0)+(p.my?4:0)])}
  return {type:l.V.id,keys,on,pos}}
/** 1D82 · the stacks where such a group says they stand (mm from the corner, turned, mirrored): inside, none in the place of another, the axles and the middle of the weight right — or null */
function asPlaced(V,stacks,pos){if(!Array.isArray(pos)||pos.length!==stacks.length)return null;const W0=floorW(V,stacks),E=.003,pl=[];
  for(let k=0;k<pos.length;k++){const q=pos[k],s=stacks[k];if(!Array.isArray(q)||!q.every(v=>isFinite(v)))return null;const rot=!!(q[2]&1),p={s,x:q[0]/1000,y:q[1]/1000,l:rot?s.W:s.L,w:rot?s.L:s.W,rot,mx:!!(q[2]&2),my:!!(q[2]&4)};
    if(p.x<-E||p.y<-E||p.x+p.l>V.deckL+E||p.y+p.w>W0+E||s.h>V.maxH+EPS)return null;if(pl.some(o=>p.x<o.x+o.l+GAP-E&&o.x<p.x+p.l+GAP-E&&p.y<o.y+o.w+GAP-E&&o.y<p.y+p.w+GAP-E))return null;pl.push(p)}
  const W=pl.reduce((a,p)=>a+p.s.kg,0);if(W>V.payMax+EPS)return null;const win=W>0?cogWindow(V,W):[0,V.deckL];if(!win)return null;
  const cog=W>0?pl.reduce((a,p)=>a+p.s.kg*(p.x+alongOf(p)),0)/W:0,side=W>0?Math.abs(pl.reduce((a,p)=>a+p.s.kg*(p.y+acrossOf(p)),0)/W-W0/2):0;
  if(W>0&&(cog<win[0]-E||cog>win[1]+E||W>.25*V.payMax&&side>SIDE*V.deckW+E))return null;const loads=axleLoads(V,pl.map(p=>({x:p.x+alongOf(p),kg:p.s.kg})));
  if(!loads.axles.every(a=>a.kg<=a.limit+1)||!loads.gross.every(g=>g.kg<=g.limit+1))return null;
  return {ok:true,why:'',placed:pl,W,cog,win,loads,maxX:pl.reduce((m,p)=>Math.max(m,p.x+p.l),0),side,kept:true}}
/** the stacks as such a group says, every rule checked again — or null when it does not say, or one no longer holds */
function asGiven(V,bx,on,pos){if(!Array.isArray(on)||on.length!==bx.length)return null;
  const maxH=stackH(V),st=[],where=[];
  for(let k=0;k<bx.length;k++){const o=on[k];if(o===-1){st.push(newStack(bx[k]));where.push([st.length-1,0]);continue}
    if(!(Number.isInteger(o)&&o>=0&&o<k)||bx[k].rule==='alone')return null;const [i,j]=where[o],r=onto(st[i],j,bx[k],maxH,capOf(V));if(!r)return null;st[i]=r.next;where.push([i,r.next.boxes.length-1])}
  const kept=asPlaced(V,st,pos);if(kept)return kept;const r=arrange(V,st,BEAMS);if(r.ok||pos)return r;
  // a plan saved before 1D82 was placed with rows that could come closer than the gap: it is still the plan
  apart=-EPS;try{const q=arrange(V,st);return q.ok?q:r}finally{apart=GAP-1e-4}}
const boxKey=b=>`${b.i}:${b.k}:${b.label||b.id}`;
function fixed(boxes,fleet,groups,opt){
  opt=opt||{};const t0=Date.now();
  const all=(fleet||FLEET).map(vehicle);
  const pool=all.concat(FLEET.filter(t=>SPECIAL.includes(t.id)&&!all.some(V=>V.id===t.id)).map(vehicle));
  const byId=new Map(pool.map(V=>[V.id,V]));
  const on=all.filter(V=>V.on&&!V.problem&&V.payMax>0&&(V.count==null||V.count>0));
  const rated=on.length>0&&on.every(V=>V.rate>0);
  const items=boxes.map(withRule);
  if(on.length&&on.every(V=>V.kind==='container'))markOog(items,on);
  const byKey=new Map(items.map(b=>[boxKey(b),b]));
  const used=new Set(),lorries=[],count=new Map();
  for(const [gi,g] of (Array.isArray(groups)?groups:[]).entries()){
    const V=byId.get(g&&g.type);if(!V||V.problem||!(V.payMax>0))return {ok:false,lorry:gi+1,why:`lorry ${gi+1}: no lorry type “${(g&&g.type)||'?'}”`};
    const bx=[];for(const k of (g.keys||[])){const b=byKey.get(k);if(!b)return {ok:false,lorry:gi+1,why:`lorry ${gi+1}: a package of the plan is not on the list any more`};
      if(used.has(b))return {ok:false,lorry:gi+1,why:`${b.label||b.id} is on two lorries`};used.add(b);bx.push(b)}
    if(!bx.length)continue;
    count.set(V.id,(count.get(V.id)||0)+1);if(V.count!=null&&!V.open&&on.includes(V)&&count.get(V.id)>V.count)return {ok:false,lorry:gi+1,why:`only ${V.count} ${V.name} available`};
    const bad=bx.find(b=>!fits(b,V));
    if(bad)return {ok:false,lorry:gi+1,why:`lorry ${gi+1}: ${bad.label||bad.id} (${bad.L.toFixed(2)} × ${bad.W.toFixed(2)} × ${bad.H.toFixed(2)} m, ${Math.round(bad.kg).toLocaleString('en-MY')} kg) does not go on a ${V.name}`};
    const kept=asGiven(V,bx,g.on,g.pos),r=kept&&kept.ok?kept:load(V,bx);
    if(!r.ok){const t=Math.round(bx.reduce((s,b)=>s+b.kg,0)/100)/10;
      return {ok:false,lorry:gi+1,why:r.why==='weight'?`lorry ${gi+1}: ${t} t — more than a ${V.name} carries (${Math.round(V.payMax/100)/10} t)`:r.why==='height'?`lorry ${gi+1}: a stack higher than a ${V.name} may load`
        :r.why==='room'?`lorry ${gi+1}: the packages do not all fit on the deck of a ${V.name}`:r.why==='side'?`lorry ${gi+1}: the weight would stand on one side of the ${V.name}`:`lorry ${gi+1}: an axle of the ${V.name} would be over its limit wherever the load stands`}}
    lorries.push({V,boxes:bx,res:r})}
  const ok=items.filter(b=>b.L>0&&b.W>0&&b.H>0);
  // 1C85: a package no lorry type takes at all (too wide, too high for every one) is on no lorry in any plan — not missing
  // 1D82: opt.left: the packages that were left out when the plan was kept (not enough lorries of a type) are no fault of it now
  const missing=ok.filter(b=>!used.has(b)&&!(opt.left&&opt.left.has(boxKey(b)))&&(opt.must?opt.must.has(boxKey(b)):pool.some(V=>!V.problem&&V.payMax>0&&fits(b,V))));
  if(missing.length)return {ok:false,why:`${missing.length} package${missing.length>1?'s are':' is'} on no lorry (${missing.slice(0,4).map(b=>b.label||b.id).join(', ')})`};
  if(lorries.some(l=>!l.res.kept)){for(const l of lorries)settle(l);spread(lorries)}   // 1D82: a plan that stands as it was kept stays as it is
  const out=lorries.map((l,k)=>describe(l,k+1));
  for(const l of out)if(l.V.special&&!on.includes(l.V)){l.auto=true;l.needs=l.boxes.filter(b=>!on.some(V=>fits(b,V))).map(b=>({id:b.label||b.id,why:whyNot(b,on)}))}
  out.sort((a,b)=>b.fill-a.fill).forEach((l,k)=>l.no=k+1);
  const left=items.filter(b=>!used.has(b)).map(b=>({b,why:!(b.L>0&&b.W>0&&b.H>0)?'no size on the list':on.some(V=>fits(b,V))?'not in this plan':whyNot(b,on)}));
  const types=all.slice();for(const l of out)if(!types.includes(l.V))types.push(l.V);
  return {ok:true,lorries:out,left,types,rated,cost:rated?out.reduce((s,l)=>s+(l.V.rate||0),0):null,bound:boundAll(ok,on.concat(out.map(l=>l.V).filter((V,i,a)=>V.open&&a.indexOf(V)===i&&!on.includes(V)))),boxes:items.length,kg:ok.reduce((s,b)=>s+b.kg,0),ms:Date.now()-t0,fixed:true}}
/** 1C89 · the AI's changes made the most of, when the whole set does not hold: each change on its own, in the AI's
    order, kept when every lorry it touches still holds (worked out again as the planner works them: the deck, the
    stacking rules, each axle, the gross weight); then a lorry the AI meant to empty (every package of it moved away)
    that still carries packages is emptied by the planner onto the other lorries of the plan where they fit — stack by
    stack, the heaviest first, as improve() does. Nothing else is moved.
    groups [{type, keys}] is the plan; changes {moves:[{keys:[…], to: group index}], retype:[{at: group index, type: id}],
    empty:[group index]}. Returns {groups (the plan after the changes that hold), kept:[change], dropped:[{change, why}],
    emptied:[group index]} — or null when the plan given does not hold to begin with */
function salvage(boxes,fleet,groups,changes){
  changes=changes||{};const all=(fleet||FLEET).map(vehicle);
  const pool=all.concat(FLEET.filter(t=>SPECIAL.includes(t.id)&&!all.some(V=>V.id===t.id)).map(vehicle));
  const byId=new Map(pool.map(V=>[V.id,V])),items=boxes.map(withRule),byKey=new Map(items.map(b=>[boxKey(b),b]));
  const check=(V,bx)=>{if(!bx.length)return {ok:true,placed:[]};if(!bx.every(b=>fits(b,V)))return {ok:false,why:'size'};return load(V,bx)};
  const L=[];for(const g of (Array.isArray(groups)?groups:[])){const V=byId.get(g&&g.type);if(!V)return null;
    const bx=(g.keys||[]).map(k=>byKey.get(k)).filter(Boolean),kept=bx.length===(g.keys||[]).length&&bx.every(b=>fits(b,V))?asGiven(V,bx,g.on,g.pos):null,r=kept&&kept.ok?kept:check(V,bx);if(!r.ok)return null;L.push({V,boxes:bx,res:r})}
  const count=V=>L.filter(l=>l.V===V&&l.boxes.length).length,why=r=>r.why==='weight'?'too heavy for it':r.why==='height'?'a stack too high':r.why==='room'?'no room on the deck':r.why==='size'?'it does not go on that lorry':r.why==='side'?'the weight on one side':'an axle over its limit';
  const kept=[],dropped=[],emptied=[];
  for(const mv of (changes.moves||[])){const to=L[mv&&mv.to];if(!to){dropped.push({change:mv,why:'no such lorry'});continue}
    const keys=new Set(mv.keys||[]),from=L.filter(l=>l!==to&&l.boxes.some(b=>keys.has(boxKey(b))));if(!from.length){dropped.push({change:mv,why:'already there'});continue}
    const moved=[],next=new Map();for(const l of from){next.set(l,l.boxes.filter(b=>{if(keys.has(boxKey(b))){moved.push(b);return false}return true}))}
    const tb=to.boxes.concat(moved),rt=check(to.V,tb);if(!rt.ok){dropped.push({change:mv,why:why(rt)});continue}
    let bad=null;const rs=new Map();for(const [l,bx] of next){const r=check(l.V,bx);if(!r.ok){bad=r;break}rs.set(l,r)}
    if(bad){dropped.push({change:mv,why:why(bad)});continue}
    to.boxes=tb;to.res=rt;for(const [l,bx] of next){l.boxes=bx;l.res=rs.get(l)}kept.push(mv)}
  for(const rt of (changes.retype||[])){const l=L[rt&&rt.at],V=byId.get(rt&&rt.type);if(!l||!V||V.problem||!(V.payMax>0)||l.V===V){dropped.push({change:rt,why:'no such lorry type'});continue}
    if(V.count!=null&&count(V)>=V.count){dropped.push({change:rt,why:`only ${V.count} ${V.name} available`});continue}
    const r=check(V,l.boxes);if(!r.ok){dropped.push({change:rt,why:why(r)});continue}l.V=V;l.res=r;kept.push(rt)}
  const util=l=>Math.max(l.res.W/l.V.payMax||0,(l.res.placed||[]).reduce((s,p)=>s+p.l*p.w,0)/(l.V.deckL*l.V.deckW));
  for(const at of (changes.empty||[])){const vic=L[at];if(!vic||!vic.boxes.length)continue;
    const others=L.filter(l=>l!==vic&&l.boxes.length).sort((a,b)=>util(a)-util(b)),trial=new Map(others.map(o=>[o,o.boxes.slice()])),res=new Map();let ok=true;
    for(const st of stacksFor(vic.boxes,vic.V).sort((a,b)=>b.kg-a.kg)){let put=false;
      for(const o of others){const bx=trial.get(o).concat(st.boxes),r=check(o.V,bx);if(r.ok){trial.set(o,bx);res.set(o,r);put=true;break}}
      if(!put){ok=false;break}}
    if(ok){for(const o of others)if(res.has(o)){o.boxes=trial.get(o);o.res=res.get(o)}vic.boxes=[];emptied.push(at)}}
  return {groups:L.filter(l=>l.boxes.length).map(groupFrom),kept,dropped,emptied}}
/** what a plan costs to compare two of them, as optimize() chooses: the trips (their rate, or an index by size) and a
    quarter of a 40ft trip for every lorry (a driver, a loading bay, a lashing more) */
function scoreOf(R){if(!R||!R.lorries)return Infinity;const on=(R.types||[]).filter(V=>V.on&&!V.problem&&V.payMax>0);
  const rated=!!R.rated,unit=rated&&on.length?Math.min(...on.map(V=>V.rate)):1e3;
  return R.lorries.reduce((s,l)=>s+costOf(l.V,rated),0)+.25*unit*R.lorries.length}

/* empty the emptiest lorry into the others; then put every lorry on the cheapest type that still carries its load */
const tooHeavy=(bx,V)=>{let w=0;for(const b of bx)w+=b.kg;return w>V.payMax+EPS};
function improve(lorries,types,avail,rated,t0,budget,wEnd){
  const util=l=>Math.max(l.res.W/l.V.payMax,l.res.placed.reduce((s,p)=>s+p.l*p.w,0)/(l.V.deckL*l.V.deckW));
  let changed=true;wEnd=wEnd||Infinity;
  while(changed&&lorries.length>1&&Date.now()-t0<budget&&WORK.n<wEnd){changed=false;
    const order=lorries.slice().sort((a,b)=>util(a)-util(b));
    for(const vic of order.slice(0,3)){
      const others=lorries.filter(l=>l!==vic).sort((a,b)=>util(a)-util(b));
      // all of it on one other lorry (stacked again with what is there)
      let done=false;
      for(const o of others){const bx=o.boxes.concat(vic.boxes);if(tooHeavy(bx,o.V)||!bx.every(b=>fits(b,o.V)))continue;const r=arrange(o.V,stacksFor(bx,o.V));if(r.ok){o.boxes=bx;o.res=r;done=true;break}}
      if(!done){// stack by stack over the others
        const moves=[],trial=new Map(others.map(o=>[o,o.boxes.slice()]));let all=true;
        for(const s of stacksFor(vic.boxes,vic.V).sort((a,b)=>b.kg-a.kg)){let put=false;
          for(const o of others){const bx=trial.get(o).concat(s.boxes);if(tooHeavy(bx,o.V)||!s.boxes.every(b=>fits(b,o.V)))continue;const r=arrange(o.V,stacksFor(bx,o.V));if(r.ok){trial.set(o,bx);moves.push([o,r]);put=true;break}}
          if(!put){all=false;break}}
        if(all){for(const o of others){const bx=trial.get(o);if(bx.length!==o.boxes.length){o.boxes=bx;o.res=arrange(o.V,stacksFor(bx,o.V))}}done=true}}
      if(done){avail.set(vic.V.id,(avail.get(vic.V.id)||0)+1);lorries.splice(lorries.indexOf(vic),1);changed=true;break}}}
  // every lorry on the cheapest type (or, without rates, the smallest) that carries all of its load
  for(const l of lorries){
    for(const V of types.slice().sort((a,b)=>costOf(a,rated)-costOf(b,rated))){
      if(V===l.V)break;if(!(costOf(V,rated)<costOf(l.V,rated)))continue;if(!(avail.get(V.id)>0))continue;
      if(tooHeavy(l.boxes,V)||!l.boxes.every(b=>fits(b,V)))continue;const r=arrange(V,stacksFor(l.boxes,V));
      if(r.ok){avail.set(V.id,avail.get(V.id)-1);avail.set(l.V.id,(avail.get(l.V.id)||0)+1);l.V=V;l.res=r;break}}}}

/** the least number of lorries of the biggest type: by weight, and by floor (the stacks laid side by side) */
function boundFor(boxes,V){
  const kg=boxes.reduce((s,b)=>s+b.kg,0),area=stacksFor(boxes,V).reduce((s,x)=>s+x.area,0);
  return {type:V.name,byKg:Math.ceil(kg/V.payMax-1e-9),byFloor:Math.ceil(area/(V.deckL*V.deckW)-1e-9),kg,area,payMax:V.payMax,deckA:V.deckL*V.deckW}}
/** the least number for a mix of types: no lorry (or container) carries more than the most any type carries, on more
    floor than the biggest deck — stacked as high as the tallest type allows */
function boundAll(boxes,types){
  if(!types.length)return null;
  // 1D66: sea containers — what needs an open top or a flat rack is counted on its own, and added
  if(types.some(V=>V.open)){const closed=types.filter(V=>!V.open),open=types.filter(V=>V.open),big=boxes.filter(b=>b.oog),b=closed.length?boundAll(boxes.filter(x=>!x.oog),closed):null;
    if(!big.length)return b;const q=boundAll2(big,open),least=q?Math.max(1,q.byKg,q.byFloor,q.byLength||0):0;
    return b?Object.assign(b,{open:least}):Object.assign(q,{open:0})}
  return boundAll2(boxes,types)}
function boundAll2(boxes,types){
  const wide=V=>V.special&&V.permitW>V.deckW?V.permitW:V.deckW,big=types.reduce((m,V)=>V.deckL*wide(V)>m.deckL*wide(m)?V:m,types[0]),tall=types.reduce((m,V)=>V.maxH>m.maxH?V:m,types[0]);
  const payMax=Math.max(...types.map(V=>V.payMax)),deckA=big.deckL*wide(big);
  const st=stacksFor(boxes,tall);const kg=boxes.reduce((s,b)=>s+b.kg,0),area=st.reduce((s,x)=>s+x.area,0);
  // 1C89: the wide packages — wider than half of every deck, so no two stand side by side on any lorry — go one behind the
  // other: the decks must be long enough for all of them together (each the short way along when it can). Counted are only
  // those that surely stand on the deck: a package loaded alone, or one that can ride on no other package of the list
  const maxW=Math.max(...types.map(V=>V.special&&V.permitW>V.deckW?V.permitW:V.deckW)),maxL=Math.max(...types.map(V=>V.deckL));
  const hMax=Math.max(...types.map(V=>Math.min(V.maxH,V.fenceH>0?V.fenceH:99)))-.02;
  const rides=(b,j)=>b!==j&&b.rule!=='alone'&&(b.rule==='like'?j.rule==='like'&&j.like===b.like:j.rule==='stack')&&b.kg<=j.kg+EPS&&b.L<=j.L+.03&&b.W<=j.W+.03&&b.H+j.H<=hMax+EPS&&b.H<=1.5*Math.min(b.L,b.W)+EPS;
  const wideL=boxes.reduce((s,x)=>{const a=Math.min(x.L,x.W),b=Math.max(x.L,x.W);if(a<=maxW/2-GAP/2+EPS||boxes.some(j=>rides(x,j)))return s;return s+(b<=maxW+EPS?a:b)+GAP},0);
  const byLength=wideL>0?Math.ceil(wideL/(maxL+GAP)-1e-9):0;
  return {type:big.name,byKg:Math.ceil(kg/payMax-1e-9),byFloor:Math.ceil(area/deckA-1e-9),byLength,kg,area,payMax,deckA}}
/** 1C89 · the least number of lorries no plan can go below (by weight, by floor, by the length the wide packages need) */
const leastOf=b=>b?Math.max(b.byKg||0,b.byFloor||0,b.byLength||0)+(b.open||0):0;

function describe(l,no){
  const V=l.V,r=l.res,placed=r.placed||[];
  const vol=l.boxes.reduce((s,b)=>s+b.L*b.W*b.H,0);
  const axles=(r.loads||axleLoads(V,[])).axles.map(a=>({unit:a.unit,name:a.name,kg:Math.round(a.kg),limit:a.limit,pct:a.kg/a.limit}));
  const gross=(r.loads||axleLoads(V,[])).gross.map(g=>({unit:g.unit,name:g.name,kg:Math.round(g.kg),limit:g.limit,pct:g.kg/g.limit}));
  // 1C85: a load wider than the deck (a permit) is measured against the width it takes, so the floor is never over 100 %
  const floor=Math.min(1,placed.reduce((s,p)=>s+p.l*p.w,0)/(V.deckL*floorW(V,placed.map(p=>p.s)))),len=(r.maxX||0)/V.deckL,kgPct=r.W/V.payMax;
  const worst=axles.concat(gross).reduce((m,a)=>a.pct>m.pct?a:m,{pct:0});
  return {no,V,type:V.id,name:V.name,boxes:l.boxes,n:l.boxes.length,kg:Math.round(r.W),payMax:V.payMax,kgPct,floor,len,vol:vol/(V.deckL*V.deckW*V.maxH),
    stacks:placed.map(p=>({x:p.x,y:p.y,l:p.l,w:p.w,rot:!!p.rot,mx:!!p.mx,my:!!p.my,h:p.s.h,kg:p.s.kg,boxes:p.s.boxes,levels:levels(p.s),
      // where each package is in the stack as it stands on the deck (turned with it)
      at:p.s.at.map(a=>{const q=p.rot?{on:a.on,z:a.z,lev:a.lev,x:a.y,y:a.x,l:a.w,w:a.l}:{on:a.on,z:a.z,lev:a.lev,x:a.x,y:a.y,l:a.l,w:a.w};
        if(p.mx)q.x=p.l-q.x-q.l;if(p.my)q.y=p.w-q.y-q.w;return q})})),axles,gross,worst,cog:r.cog,win:r.win,side:r.side||0,ok:r.ok,
    fill:Math.max(kgPct,floor),freeL:Math.max(0,V.deckL-(r.maxX||0)),freeKg:Math.max(0,V.payMax-r.W),cost:V.rate||null,
    decides:kgPct>=floor+.12?'weight':floor>=kgPct+.12?'floor':'both',
    // a load wider than the deck (a permit and an escort), a load higher than an ordinary trailer takes (a low loader)
    wide:l.boxes.filter(b=>Math.min(b.L,b.W)>V.deckW+EPS).map(b=>b.label||b.id),
    // 1D09: a container's floor takes about 4.5 t on a metre of its length (20ft), 3 t (40ft): a heavy, short piece needs beams under it
    beams:V.kind==='container'?placed.filter(p=>p.s.kg/p.l>(V.deckL>8?3000:4500)).map(p=>({id:p.s.boxes[0].label||p.s.boxes[0].id,tm:p.s.kg/p.l/1000})):[]}}

/** 1C89 · the order to load a lorry of the plan (as the load-planning tools give it): from the front of the deck (the
    headboard — the front wall of a container) to the back, a row across the deck at a time, each stack from the bottom
    up — so nothing is lifted over what stands in front and the weight goes on as the axles were checked. Stacks that
    start within 0.3 m of each other along the deck are one row.
    [{step, b (the package), stack (its index), level (0 on the deck), on (the package it stands on)}] */
function loadOrder(l){const st=((l&&l.stacks)||[]).map((s,i)=>({s,i})).sort((a,b)=>a.s.x-b.s.x),rows=[];
  for(const x of st){const r=rows[rows.length-1];if(r&&x.s.x<r.x0+.3)r.items.push(x);else rows.push({x0:x.s.x,items:[x]})}
  let k=0;const out=[];
  for(const r of rows)for(const {s,i} of r.items.sort((a,b)=>a.s.y-b.s.y)){const B=s.boxes||[],A=s.at||B.map((b,q)=>({on:q-1,z:q,x:0,y:0,lev:q+1}));
    B.map((b,q)=>q).sort((p,q)=>A[p].lev-A[q].lev||A[p].x-A[q].x||A[p].y-A[q].y).forEach(q=>out.push({step:++k,b:B[q],stack:i,level:A[q].lev-1,on:A[q].on>=0?B[A[q].on]:null}))}
  return out}
/** a lorry of the plan in the form lorry_3d.js draws (BMLorry3D.show({vehicle, plan})) */
function plan3d(l){
  const V=l.V,placed=[];
  for(const st of l.stacks)st.boxes.forEach((b,k)=>{const a=st.at[k];
    placed.push({key:b.label,u:{key:b.label,id:b.id,desc:b.desc,kg:b.kg,ptype:b.ptype,group:b.sec||'—',items:b.pkgItems||null,n:b.pkgN||1},x:st.x+a.x,z:st.y+a.y,y:a.z,l:a.l,w:a.w,h:b.H,order:placed.length})});
  // 1D66: a flat rack is drawn as a flat deck, an open top as a deck with its walls and no roof
  if(V.open)return {vehicle:{body:V.open==='rack'?'flat':'fence',kind:'flatbed',label:V.name,artic:true,feet:V.contL>8?40:20,tonnes:r2(V.payMax/1000),deckL:V.deckL,deckW:V.deckW,deckY:1.6,maxH:V.maxH,
      wallH:V.open==='rack'?0:V.innerH,contL:V.contL,closed:false,wheelR:.52,payloadKg:V.payMax,bodyLabel:V.name},
    plan:{placed,left:[],unknown:[],kg:l.kg,count:placed.length,total:placed.length},axles:[]};
  if(V.kind==='container')return {vehicle:{body:'container',kind:'container',label:V.name,artic:true,feet:V.contL>8?40:20,hc:V.innerH>2.5,tonnes:r2(V.payMax/1000),
      deckL:V.deckL,deckW:V.deckW,deckY:1.6,maxH:V.innerH,wallH:V.innerH,contL:V.contL,closed:true,wheelR:.52,payloadKg:V.payMax,bodyLabel:V.name},
    plan:{placed,left:[],unknown:[],kg:l.kg,count:placed.length,total:placed.length},axles:[]};
  const body=V.fenceH>0?'fence':V.kind==='semi'?(V.low?'low':'flat'):'open';
  const vehicleOut={body,kind:V.kind==='semi'?'flatbed':'lorry',label:V.name,artic:V.kind==='semi',feet:Math.round(V.deckL/.3048),tonnes:r2(V.payMax/1000),
    deckL:V.deckL,deckW:V.deckW,deckY:V.deckY,maxH:V.maxH,wallH:V.fenceH>0?V.fenceH:V.kind==='semi'?0:.6,closed:false,wheelR:V.kind==='semi'?.52:V.payMax<6000?.42:.5,
    payloadKg:V.payMax,bodyLabel:V.name,axleAt:V.kind==='rigid'?V.axles.filter(a=>a.x>0).map(a=>a.x):V.axles.map(a=>a.x)};
  return {vehicle:vehicleOut,plan:{placed,left:[],unknown:[],kg:l.kg,count:placed.length,total:placed.length},
    axles:l.axles.map(a=>({label:`${a.unit==='prime mover'?'PM ':''}${a.name} ${(a.kg/1000).toFixed(1)} / ${(a.limit/1000).toFixed(1)} t`,pct:a.pct,unit:a.unit,name:a.name}))}}

const api={FLEET,CONTAINERS,RULES,vehicle,axleLoads,cogWindow,maxPayload,classify,stacksFor,arrange,load,optimize,plan3d,fixed,salvage,scoreOf,boxKey,groupOf,leastOf,loadOrder,
  _test:{bear,lid,onto,cut,newStack,sideways,reorder,levels,settle,spread,floorW,costIdx,SPECIAL,GAP,groups,Floor,fill,boundFor,boundAll,fits,whyNot,FRAGILE,SOFT,searchFloor,pickFloor,fillWell,buildWell,asPlaced}};
root.BMPackLorry=api;
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
