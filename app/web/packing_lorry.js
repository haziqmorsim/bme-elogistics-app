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
       'alone' (neither) — from what it is (fragile: tubes, glass, instruments, panels … → alone; insulation and soft
       goods → top; crates, cases, pallets → stack; dangerous goods → alone), changed by the AI or by hand
     · the upper one is no heavier and stands fully on the lower one, at most 3 high, within the load height
   The lorries are filled one by one so that each carries as much as it can of BOTH what decides it — floor and weight:
   a lorry full of light, long packages takes the heavy short ones too. Then the emptiest lorry is emptied into the
   others when it can be, and every lorry is put on the cheapest (or smallest) type that still carries its load.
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
 {id:'t40f',name:"40ft trailer high fence",kind:'semi',on:true,count:null,rate:null,deckL:12.19,deckW:2.44,maxH:2.6,deckY:1.45,fenceH:2.0,overFence:.5,
  gross:41000,tare:7800,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:7000,x:8.58},{name:'BG2',limit:7000,x:9.89},{name:'BG3',limit:7000,x:11.2}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'t20',name:"20ft trailer",kind:'semi',on:true,count:null,rate:null,deckL:6.1,deckW:2.44,maxH:2.6,deckY:1.45,
  gross:24000,tare:4200,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:9000,x:3.65},{name:'BG2',limit:9000,x:4.95}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'t40',name:"40ft trailer",kind:'semi',on:false,count:null,rate:null,deckL:12.19,deckW:2.44,maxH:2.6,deckY:1.45,
  gross:41000,tare:7200,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:7000,x:8.58},{name:'BG2',limit:7000,x:9.89},{name:'BG3',limit:7000,x:11.2}],
  tractor:{gross:39000,tare:7200,tareFront:.6,wb:3.8,fifth:3.35,front:{name:'BG1',limit:6000},drive:[{name:'BG2',limit:12000}]}},
 {id:'r24',name:"10-wheel lorry 24ft",kind:'rigid',on:true,count:null,rate:null,deckL:7.3,deckW:2.4,maxH:2.7,deckY:1.25,fenceH:2.3,overFence:.3,
  gross:21000,tare:9000,tareFront:.45,axles:[{name:'BG1',limit:6000,x:-1.1},{name:'BG2',limit:8000,x:4.6},{name:'BG3',limit:8000,x:5.9}]},
 {id:'r17',name:"5-ton lorry 17ft",kind:'rigid',on:true,count:null,rate:null,deckL:5.2,deckW:2.3,maxH:2.5,deckY:1.05,fenceH:2.1,overFence:.3,
  gross:11000,tare:4800,tareFront:.5,axles:[{name:'BG1',limit:4000,x:-1.0},{name:'BG2',limit:8000,x:3.4}]},
 {id:'ll40',name:"Low loader 40ft",kind:'semi',low:true,on:false,count:null,rate:null,deckL:12,deckW:2.5,maxH:3.3,deckY:.95,
  gross:50000,tare:11000,kingpin:.9,tareAt:.5,axles:[{name:'BG1',limit:10000,x:8.3},{name:'BG2',limit:10000,x:9.6},{name:'BG3',limit:10000,x:10.9}],
  tractor:{gross:55000,tare:9000,tareFront:.55,wb:4.3,fifth:3.9,front:{name:'BG1',limit:7000},drive:[{name:'BG2',limit:10500},{name:'BG3',limit:10500}]}}];

/* ── sea containers: inside size, door opening and payload (ISO 668 typical; the carrier's figures may differ a little).
   A stack is never higher than the door — the forklift lifts the top crate in through it. `cost` compares the types
   when no rate is given (a 20ft costs less than a 40ft, a 40ft less than two 20ft). ── */
const CONTAINERS=[
 {id:'c20',name:"20' GP",kind:'container',on:true,rate:null,cost:1,contL:6.058,deckL:5.898,deckW:2.352,innerH:2.393,doorW:2.340,doorH:2.280,payload:28200,tare:2230},
 {id:'c40',name:"40' GP",kind:'container',on:true,rate:null,cost:1.35,contL:12.192,deckL:12.032,deckW:2.352,innerH:2.393,doorW:2.340,doorH:2.280,payload:26700,tare:3750},
 {id:'c40h',name:"40' HC",kind:'container',on:true,rate:null,cost:1.4,contL:12.192,deckL:12.032,deckW:2.352,innerH:2.698,doorW:2.340,doorH:2.585,payload:26460,tare:3940}];

/* ── a lorry type as the engine uses it ── */
function vehicle(spec){
  const s=spec&&typeof spec==='object'?spec:{};
  if(s.kind==='container'){
    const C={id:String(s.id||''),name:String(s.name||'Container').slice(0,40),kind:'container',on:s.on!==false,count:s.count==null||s.count===''?null:Math.max(0,Math.round(num(s.count))),
      rate:s.rate==null||s.rate===''?null:pos(s.rate)||null,cost:pos(s.cost)||1,contL:pos(s.contL)||pos(s.deckL)+.16,deckL:pos(s.deckL)||5.898,deckW:pos(s.deckW)||2.352,
      innerH:pos(s.innerH)||2.393,doorW:pos(s.doorW)||2.34,doorH:pos(s.doorH)||2.28,tare:pos(s.tare),gross:pos(s.payload)+pos(s.tare),axles:[],fenceH:0,overFence:0,deckY:1.6};
    C.maxH=Math.min(C.innerH,C.doorH);C.payMax=pos(s.payload);C.problem=C.payMax>0?'':'the payload is missing';return C}
  const kind=s.kind==='semi'?'semi':'rigid';
  const axles=(Array.isArray(s.axles)?s.axles:[]).filter(a=>a&&pos(a.limit)>0&&isFinite(Number(a.x))).map((a,k)=>({name:String(a.name||'BG'+(k+1)).slice(0,12),limit:pos(a.limit),x:num(a.x)})).sort((a,b)=>a.x-b.x);
  const V={fenceH:Math.min(3.5,Math.max(0,num(s.fenceH))),overFence:s.overFence==null||s.overFence===''?.5:Math.max(0,num(s.overFence)),id:String(s.id||''),name:String(s.name||'Lorry').slice(0,60),kind,on:s.on!==false,count:s.count==null||s.count===''?null:Math.max(0,Math.round(num(s.count))),
    rate:s.rate==null||s.rate===''?null:pos(s.rate)||null,deckL:pos(s.deckL)||7.3,deckW:pos(s.deckW)||2.4,maxH:pos(s.maxH)||2.4,deckY:pos(s.deckY)||(kind==='semi'?1.45:1.2),
    gross:pos(s.gross),tare:pos(s.tare),low:!!s.low,axles,tareFront:Math.min(.95,Math.max(.05,num(s.tareFront)||.45)),kingpin:num(s.kingpin)||.9,tareAt:Math.min(1,Math.max(0,s.tareAt==null?.5:num(s.tareAt)))};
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
  // a container: the load's centre in the middle half of its length (it is lifted by its corners and carried on a chassis)
  if(V.kind==='container')return W>V.payMax+EPS?null:[V.deckL*.25,V.deckL*.75];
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
/** the rule a package gets from what it is: {rule:'stack'|'top'|'alone', why} */
function classify(b){
  const txt=(b.sec||'')+' '+(b.desc||'')+' '+(b.items||'');
  if(b.haz)return {rule:'alone',why:'dangerous goods — nothing on it, not on others',src:'rule'};
  if(FRAGILE.test(txt)&&!/\bTUBE\s*PLATE|TUBE\s*SHEET/i.test(txt))return {rule:'alone',why:'fragile ('+(txt.match(FRAGILE)||[''])[0].trim().toLowerCase()+') — nothing on it, not on others',src:'rule'};
  // a heavy piece that is not a crate (a drum, a vessel, a skid of steel) carries nothing and rides on nothing
  if(b.kg>=2500&&!BASE.test(String(b.ptype||'')))return {rule:'alone',why:`heavy piece (${(b.kg/1000).toFixed(1)} t), not a crate — stands on the deck on its own`,src:'rule'};
  if(SOFT.test(txt))return {rule:'top',why:'soft goods ('+(txt.match(SOFT)||[''])[0].trim().toLowerCase()+') — may go on top, carries nothing',src:'rule'};
  if(b.unit||(b.base===false&&BASE.test(String(b.ptype||''))))return {rule:'top',why:'one machine crated on its own — carries nothing',src:'rule'};
  if(BASE.test(String(b.ptype||'')))return {rule:'stack',why:(String(b.ptype||'').toLowerCase()||'crate')+' — may carry and ride',src:'rule'};
  return {rule:'top',why:(b.ptype?String(b.ptype).toLowerCase():'no packing type')+' — not a crate, carries nothing',src:'rule'}}
const RULES=['stack','top','alone'];
/** what a package can carry on its lid without being crushed: never more than its own weight, and no more than its
    top takes — a timber crate, pallet or skid 1,500 kg/m², a plywood case, box or carton 600 kg/m² */
function bear(j){const pt=String(j.ptype||'').toUpperCase(),per=/CASE|\bBOX|CARTON/.test(pt)&&!/CRATE/.test(pt)?600:1500;return Math.min(j.kg,per*j.L*j.W)}
/** a package riding on top on one lorry while another of the plan has floor for it: it goes there, on the deck (the
    same number of lorries, fewer packages on top) */
function spread(lorries){
  const stacksOf=l=>l.res.placed.map(p=>({L:p.s.L,W:p.s.W,h:p.s.h,kg:p.s.kg,area:p.s.area,boxes:p.s.boxes.slice()}));
  for(let guard=0;guard<80;guard++){let moved=false;
    for(const l of lorries){if(!l.res||!l.res.ok)continue;const st=stacksOf(l);
      const tops=st.filter(s=>s.boxes.length>1).map(s=>({s,b:s.boxes[s.boxes.length-1]})).sort((a,b)=>b.b.kg-a.b.kg);
      for(const {s,b} of tops){
        for(const o of lorries){if(o===l||!o.res||!o.res.ok||!fits(b,o.V))continue;
          const r=arrange(o.V,stacksOf(o).concat([{L:b.L,W:b.W,h:b.H,kg:b.kg,area:b.L*b.W,boxes:[b]}]));if(!r.ok)continue;
          const rest=st.map(x=>x===s?{L:s.L,W:s.W,h:s.h-b.H,kg:s.kg-b.kg,area:s.area,boxes:s.boxes.slice(0,-1)}:x),r2=arrange(l.V,rest);if(!r2.ok)continue;
          o.res=r;o.boxes=o.boxes.concat([b]);l.res=r2;l.boxes=l.boxes.filter(x=>x!==b);moved=true;break}
        if(moved)break}
      if(moved)break}
    if(!moved)break}}
/** stack only what the floor needs: take the top packages off onto the deck, one by one, as long as the lorry still
    takes it all within its axles — the heaviest first. What stays stacked is what saves a lorry. */
function settle(l){if(!l||!l.res||!l.res.ok)return;
  let stacks=l.res.placed.map(p=>({L:p.s.L,W:p.s.W,h:p.s.h,kg:p.s.kg,area:p.s.area,boxes:p.s.boxes.slice()}));
  for(let guard=0;guard<60;guard++){
    const tops=stacks.filter(s=>s.boxes.length>1).map(s=>({s,b:s.boxes[s.boxes.length-1]})).sort((a,b)=>b.b.kg-a.b.kg||b.s.h-a.s.h);let moved=false;
    for(const {s,b} of tops){const rest={L:s.L,W:s.W,h:s.h-b.H,kg:s.kg-b.kg,area:s.area,boxes:s.boxes.slice(0,-1)};
      const solo={L:b.L,W:b.W,h:b.H,kg:b.kg,area:b.L*b.W,boxes:[b]};
      const next=stacks.map(x=>x===s?rest:x).concat([solo]),r=arrange(l.V,next);
      if(r.ok){stacks=next;l.res=r;moved=true;break}}
    if(!moved)break}}

/** stacks for a lorry of load height maxH: the biggest, heaviest first; a box goes on the stack it fits best */
function stacksFor(boxes,V){
  // with a fence, a stack rises at most overFence above it (one package taller than that still stands on its own)
  const maxH=Math.min(V.maxH,V.fenceH>0?V.fenceH+V.overFence:99)-.02,st=[];
  const order=boxes.slice().sort((a,b)=>b.L*b.W-a.L*a.W||b.kg-a.kg||b.H-a.H);
  for(const b of order){let best=null;
    if(b.rule!=='alone')for(const s of st){const top=s.boxes[s.boxes.length-1];
      if(top.rule!=='stack'||s.boxes.length>=3||s.h+b.H>maxH+EPS||b.kg>top.kg+EPS)continue;
      if(!(b.L<=top.L+.03&&b.W<=top.W+.03))continue;
      // 1C82: nothing crushed — every package below carries what is above it (at most its own weight, and what its lid
      // takes: a timber crate or pallet 1,500 kg/m², a plywood case or box 600 kg/m²); and no stack taller than about
      // twice its base is narrow, so it cannot topple when the lorry brakes or turns
      if(!s.boxes.every((j,k)=>s.boxes.slice(k+1).reduce((a,x)=>a+x.kg,0)+b.kg<=bear(j)+EPS))continue;
      if(s.h+b.H>2.2*Math.min(s.L,s.W)+EPS)continue;
      const left=maxH-(s.h+b.H);if(!best||left<best.left)best={s,left}}
    if(best){best.s.boxes.push(b);best.s.h+=b.H;best.s.kg+=b.kg}
    else st.push({L:b.L,W:b.W,h:b.H,kg:b.kg,boxes:[b]})}
  for(const s of st)s.area=s.L*s.W;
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

/** do these stacks go on one lorry — and where, so every axle is within its limit? */
const HOWS=['front','fit'];
const ORDERS=[(a,b)=>b.area-a.area||b.kg-a.kg,(a,b)=>b.L-a.L||b.area-a.area,(a,b)=>b.kg-a.kg||b.area-a.area,(a,b)=>b.kg/b.area-a.kg/a.area||b.area-a.area];
function arrange(V,stacks){
  const W=stacks.reduce((s,x)=>s+x.kg,0);
  if(stacks.some(s=>s.h>V.maxH+EPS))return {ok:false,why:'height'};
  if(W>V.payMax+EPS)return {ok:false,why:'weight',W};
  const win=W>0?cogWindow(V,W):[0,V.deckL];if(!win)return {ok:false,why:'weight',W};
  let best=null,room=false;
  for(const how of HOWS)for(const cmp of ORDERS){
    const F=new Floor(V.deckL+GAP,V.deckW+GAP),pl=[];let fail=false;
    for(const s of stacks.slice().sort(cmp)){const r=F.find(s.L+GAP,s.W+GAP,how);if(!r){fail=true;break}F.place(r);pl.push({s,x:r.x,y:r.y,l:r.w-GAP,w:r.h-GAP})}
    if(fail)continue;room=true;
    const maxX=pl.reduce((m,p)=>Math.max(m,p.x+p.l),0),slack=V.deckL-maxX;
    const c0=W>0?pl.reduce((s,p)=>s+p.s.kg*(p.x+p.l/2),0)/W:0;
    // the load as far forward as the axles allow (against the headboard, as it is loaded), keeping its centre a little
    // inside the window where every axle holds; among those, the shortest move back, then the shortest load
    const mg=Math.min(.5,.25*Math.max(0,win[1]-win[0]));
    for(const mirror of [false,true]){
      const c=mirror?maxX-c0:c0;
      const want=c>=win[0]+mg?c:Math.min(c+slack,win[0]+mg),inside=want>=win[0]-EPS&&want<=win[1]+EPS;
      const margin=inside?Math.min(want-win[0],win[1]-want):-Math.min(Math.abs(want-win[0]),Math.abs(want-win[1]));
      const safe=inside&&margin>=mg-1e-6;
      const better=!best?true:safe!==best.safe?safe:safe?(want-c<best.shift-1e-6||(Math.abs(want-c-best.shift)<1e-6&&maxX<best.maxX)):margin>best.margin+1e-9;
      if(better)best={pl,mirror,shift:want-c,cog:want,margin,inside,maxX,safe}}}
  if(!best)return {ok:false,why:room?'axle':'room',W};
  const placed=best.pl.map(p=>({s:p.s,x:(best.mirror?best.maxX-p.x-p.l:p.x)+best.shift,y:p.y,l:p.l,w:p.w}));
  const loads=axleLoads(V,placed.map(p=>({x:p.x+p.l/2,kg:p.s.kg})));
  const ok=best.inside&&loads.axles.every(a=>a.kg<=a.limit+1)&&loads.gross.every(g=>g.kg<=g.limit+1);
  return {ok,why:ok?'':'axle',placed,W,cog:best.cog,win,loads,maxX:best.maxX}}

/* ── one lorry filled: floor and weight both used, the heavy-short and the light-long together ── */
function fill(V,pool,mode,rnd){
  const pay=V.payMax;if(!(pay>0))return null;
  const how=rnd&&rnd()<.5?'fit':'front',noise=new Map();   // a restart: a slightly different choice each time
  const A=V.deckL*V.deckW,F=new Floor(V.deckL+GAP,V.deckW+GAP),chosen=[],free=new Set(pool);let kg=0,area=0;
  const score=s=>{const a=s.area/A,k=s.kg/pay,fa=area/A,fk=kg/pay;
    if(mode==='area')return a+.15*k+.02*s.L/V.deckL;
    if(mode==='kg')return k+.15*a+.02*s.L/V.deckL;
    return a*(1+3*Math.max(0,fk-fa))+k*(1+3*Math.max(0,fa-fk))+.02*s.L/V.deckL};
  const sc=rnd?s=>{if(!noise.has(s))noise.set(s,.75+rnd()*.5);return score(s)*noise.get(s)}:score;
  for(;;){
    const cand=[...free].filter(s=>kg+s.kg<=pay+EPS&&s.h<=V.maxH+EPS).sort((a,b)=>sc(b)-sc(a));let put=null;
    for(const s of cand){const r=F.find(s.L+GAP,s.W+GAP,how);if(r){put={s,r};break}}
    if(!put)break;F.place(put.r);free.delete(put.s);chosen.push(put.s);kg+=put.s.kg;area+=put.s.area}
  let res=arrange(V,chosen);
  // the load cannot be placed so the axles hold: take off the package that helps most, until it can
  while(!res.ok&&chosen.length){let pick=null;
    for(const s of chosen.slice(-12)){const t=arrange(V,chosen.filter(x=>x!==s));if(t.ok&&(!pick||s.kg<pick.s.kg))pick={s,t}}
    if(!pick){const s=chosen.reduce((m,x)=>x.kg>m.kg?x:m,chosen[0]);chosen.splice(chosen.indexOf(s),1);res=arrange(V,chosen);continue}
    chosen.splice(chosen.indexOf(pick.s),1);res=pick.t}
  return chosen.length?{chosen,res}:null}

/* ── the whole list ── */
const fits=(b,V)=>b.L<=V.deckL+EPS&&b.W<=V.deckW+EPS&&b.H<=V.maxH+EPS&&b.kg<=V.payMax+EPS&&(V.kind!=='container'||Math.min(b.L,b.W)<=V.doorW+EPS);   // a container: through its door
function whyNot(b,types){
  if(!types.length)return 'no lorry type is chosen';
  const longest=Math.max(...types.map(V=>V.deckL)),widest=Math.max(...types.map(V=>V.deckW)),tallest=Math.max(...types.map(V=>V.maxH)),heaviest=Math.max(...types.map(V=>V.payMax));
  if(b.L>longest+EPS)return `${b.L.toFixed(2)} m long — longer than any deck (${longest.toFixed(2)} m): an extendable trailer`;
  const box=types.every(V=>V.kind==='container');
  if(box&&b.L>longest+EPS)return `${b.L.toFixed(2)} m long — longer than a 40ft container inside (${longest.toFixed(2)} m): a flat rack or break bulk`;
  if(box&&(b.W>widest+EPS||Math.min(b.L,b.W)>Math.max(...types.map(V=>V.doorW))+EPS))return `${b.W.toFixed(2)} m wide — wider than a container door (${Math.max(...types.map(V=>V.doorW)).toFixed(2)} m): a flat rack or open top`;
  if(b.W>widest+EPS)return `${b.W.toFixed(2)} m wide — wider than any deck (${widest.toFixed(2)} m): a wide-load permit and escort`;
  if(b.H>tallest+EPS)return `${b.H.toFixed(2)} m high — higher than any lorry may load (${tallest.toFixed(2)} m): a low loader`;
  if(types.every(V=>V.kind==='container')&&b.H>Math.max(...types.map(V=>V.doorH))+EPS)return `${b.H.toFixed(2)} m high — higher than the container doors (${Math.max(...types.map(V=>V.doorH)).toFixed(2)} m): an open top or flat rack`;
  if(b.kg>heaviest+EPS)return `${Math.round(b.kg).toLocaleString('en-MY')} kg — more than any lorry carries within its axle limits (${Math.round(heaviest).toLocaleString('en-MY')} kg)`;
  return 'no single lorry type takes its length, width, height and weight together'}
const costOf=(V,rated)=>rated?V.rate:V.kind==='container'?1e3*V.cost:1e3+V.payMax/1e3;

function optimize(boxes,fleet,opt){
  opt=opt||{};const t0=Date.now(),budget=num(opt.ms)||2500;
  const all=(fleet||FLEET).map(vehicle);
  const types=all.filter(V=>V.on&&!V.problem&&V.payMax>0&&(V.count==null||V.count>0));
  const rated=types.length>0&&types.every(V=>V.rate>0);
  const items=boxes.map(b=>Object.assign({},b,{rule:RULES.includes(b.rule)?b.rule:classify(b).rule}));
  const left=[],ok=[];
  for(const b of items){if(!(b.L>0&&b.W>0&&b.H>0))left.push({b,why:'no size on the list'});else if(types.some(V=>fits(b,V)))ok.push(b);else left.push({b,why:whyNot(b,types)})}
  const runs=[];
  // the lower bound: no plan can do with fewer lorries — reaching it ends the search
  const b0=boundAll(ok,types),floor0=b0?Math.max(b0.byKg,b0.byFloor):0;
  // restarts with a fixed seed: the same list always gives the same plan; more restarts for smaller lists
  let seed=12345;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
  const tries=num(opt.tries)||Math.max(6,Math.min(40,Math.round(6000/Math.max(1,ok.length))));
  const plan=[['balance',null],['area',null],['kg',null]];for(let k=0;k<tries;k++)plan.push([['balance','area','kg'][k%3],rnd]);
  for(const [mode,rr] of plan){
    if(runs.length&&(Date.now()-t0>budget||runs.some(r=>r.lorries.length<=floor0&&!r.left)))break;
    const avail=new Map(types.map(V=>[V.id,V.count==null?Infinity:V.count]));
    let rest=ok.slice(),runLeft=0;const lorries=[];
    while(rest.length){
      let best=null;const totKg=rest.reduce((s,b)=>s+b.kg,0)||1,totA=rest.reduce((s,b)=>s+b.L*b.W,0)||1;
      for(const V of types){if(!(avail.get(V.id)>0))continue;
        const mine=rest.filter(b=>fits(b,V));if(!mine.length)continue;
        const f=fill(V,stacksFor(mine,V),mode,rr);if(!f)continue;
        const bx=f.chosen.flatMap(s=>s.boxes),all=bx.length===rest.length;
        const share=Math.max(bx.reduce((s,b)=>s+b.kg,0)/totKg,bx.reduce((s,b)=>s+b.L*b.W,0)/totA);
        const val=all?1e6-costOf(V,rated):share/costOf(V,rated);
        if(!best||val>best.val)best={V,f,bx,val}}
      if(!best){for(const b of rest)left.push({b,why:types.some(V=>fits(b,V))?'no more lorries of the types that carry it':'no lorry type takes it'});runLeft=rest.length;break}
      avail.set(best.V.id,avail.get(best.V.id)-1);
      lorries.push({V:best.V,boxes:best.bx,res:best.f.res});const used=new Set(best.bx);rest=rest.filter(b=>!used.has(b))}
    improve(lorries,types,avail,rated,Date.now(),budget);   // its own time for each run
    runs.push({lorries,left:runLeft,cost:lorries.reduce((s,l)=>s+costOf(l.V,rated),0)})}
  // the best run: fewest lorries, then the cheapest, then the one with the most room left on its axles
  const left2=[];const seen=new Set();for(const x of left)if(!seen.has(x.b)){seen.add(x.b);left2.push(x)}
  runs.sort((a,b)=>a.left-b.left||a.lorries.length-b.lorries.length||a.cost-b.cost);   // most loaded, then fewest lorries, then the cheapest
  const R=runs[0]||{lorries:[],cost:0};
  for(const l of R.lorries)settle(l);   // stacked only where the deck is full
  spread(R.lorries);
  const lorries=R.lorries.map((l,k)=>describe(l,k+1));
  lorries.sort((a,b)=>b.fill-a.fill).forEach((l,k)=>l.no=k+1);
  const bound=b0;
  return {lorries,left:left2.filter(x=>!lorries.some(l=>l.boxes.includes(x.b))),types:all,rated,cost:rated?lorries.reduce((s,l)=>s+l.V.rate,0):null,
    bound,boxes:items.length,kg:ok.reduce((s,b)=>s+b.kg,0),ms:Date.now()-t0}}

/* empty the emptiest lorry into the others; then put every lorry on the cheapest type that still carries its load */
function improve(lorries,types,avail,rated,t0,budget){
  const util=l=>Math.max(l.res.W/l.V.payMax,l.res.placed.reduce((s,p)=>s+p.l*p.w,0)/(l.V.deckL*l.V.deckW));
  let changed=true;
  while(changed&&lorries.length>1&&Date.now()-t0<budget){changed=false;
    const order=lorries.slice().sort((a,b)=>util(a)-util(b));
    for(const vic of order.slice(0,3)){
      const others=lorries.filter(l=>l!==vic).sort((a,b)=>util(a)-util(b));
      // all of it on one other lorry (stacked again with what is there)
      let done=false;
      for(const o of others){const bx=o.boxes.concat(vic.boxes);if(!bx.every(b=>fits(b,o.V)))continue;const r=arrange(o.V,stacksFor(bx,o.V));if(r.ok){o.boxes=bx;o.res=r;done=true;break}}
      if(!done){// stack by stack over the others
        const moves=[],trial=new Map(others.map(o=>[o,o.boxes.slice()]));let all=true;
        for(const s of stacksFor(vic.boxes,vic.V).sort((a,b)=>b.kg-a.kg)){let put=false;
          for(const o of others){const bx=trial.get(o).concat(s.boxes);if(!s.boxes.every(b=>fits(b,o.V)))continue;const r=arrange(o.V,stacksFor(bx,o.V));if(r.ok){trial.set(o,bx);moves.push([o,r]);put=true;break}}
          if(!put){all=false;break}}
        if(all){for(const o of others){const bx=trial.get(o);if(bx.length!==o.boxes.length){o.boxes=bx;o.res=arrange(o.V,stacksFor(bx,o.V))}}done=true}}
      if(done){avail.set(vic.V.id,(avail.get(vic.V.id)||0)+1);lorries.splice(lorries.indexOf(vic),1);changed=true;break}}}
  // every lorry on the cheapest type (or, without rates, the smallest) that carries all of its load
  for(const l of lorries){
    for(const V of types.slice().sort((a,b)=>costOf(a,rated)-costOf(b,rated))){
      if(V===l.V)break;if(!(costOf(V,rated)<costOf(l.V,rated)))continue;if(!(avail.get(V.id)>0))continue;
      if(!l.boxes.every(b=>fits(b,V)))continue;const r=arrange(V,stacksFor(l.boxes,V));
      if(r.ok){avail.set(V.id,avail.get(V.id)-1);avail.set(l.V.id,(avail.get(l.V.id)||0)+1);l.V=V;l.res=r;break}}}}

/** the least number of lorries of the biggest type: by weight, and by floor (the stacks laid side by side) */
function boundFor(boxes,V){
  const kg=boxes.reduce((s,b)=>s+b.kg,0),area=stacksFor(boxes,V).reduce((s,x)=>s+x.area,0);
  return {type:V.name,byKg:Math.ceil(kg/V.payMax-1e-9),byFloor:Math.ceil(area/(V.deckL*V.deckW)-1e-9),kg,area,payMax:V.payMax,deckA:V.deckL*V.deckW}}
/** the least number for a mix of types: no lorry (or container) carries more than the most any type carries, on more
    floor than the biggest deck — stacked as high as the tallest type allows */
function boundAll(boxes,types){
  if(!types.length)return null;
  const big=types.reduce((m,V)=>V.deckL*V.deckW>m.deckL*m.deckW?V:m,types[0]),tall=types.reduce((m,V)=>V.maxH>m.maxH?V:m,types[0]);
  const payMax=Math.max(...types.map(V=>V.payMax)),deckA=big.deckL*big.deckW;
  const kg=boxes.reduce((s,b)=>s+b.kg,0),area=stacksFor(boxes,tall).reduce((s,x)=>s+x.area,0);
  return {type:big.name,byKg:Math.ceil(kg/payMax-1e-9),byFloor:Math.ceil(area/deckA-1e-9),kg,area,payMax,deckA}}

function describe(l,no){
  const V=l.V,r=l.res,placed=r.placed||[];
  const vol=l.boxes.reduce((s,b)=>s+b.L*b.W*b.H,0);
  const axles=(r.loads||axleLoads(V,[])).axles.map(a=>({unit:a.unit,name:a.name,kg:Math.round(a.kg),limit:a.limit,pct:a.kg/a.limit}));
  const gross=(r.loads||axleLoads(V,[])).gross.map(g=>({unit:g.unit,name:g.name,kg:Math.round(g.kg),limit:g.limit,pct:g.kg/g.limit}));
  const floor=placed.reduce((s,p)=>s+p.l*p.w,0)/(V.deckL*V.deckW),len=(r.maxX||0)/V.deckL,kgPct=r.W/V.payMax;
  const worst=axles.concat(gross).reduce((m,a)=>a.pct>m.pct?a:m,{pct:0});
  return {no,V,type:V.id,name:V.name,boxes:l.boxes,n:l.boxes.length,kg:Math.round(r.W),payMax:V.payMax,kgPct,floor,len,vol:vol/(V.deckL*V.deckW*V.maxH),
    stacks:placed.map(p=>({x:p.x,y:p.y,l:p.l,w:p.w,h:p.s.h,kg:p.s.kg,boxes:p.s.boxes})),axles,gross,worst,cog:r.cog,win:r.win,ok:r.ok,
    fill:Math.max(kgPct,floor),freeL:Math.max(0,V.deckL-(r.maxX||0)),freeKg:Math.max(0,V.payMax-r.W),cost:V.rate||null,
    decides:kgPct>=floor+.12?'weight':floor>=kgPct+.12?'floor':'both'}}

/** a lorry of the plan in the form lorry_3d.js draws (BMLorry3D.show({vehicle, plan})) */
function plan3d(l){
  const V=l.V,placed=[];
  for(const st of l.stacks){let y=0;for(const b of st.boxes){
    const rot=Math.abs(st.l-b.L)>.02&&Math.abs(st.l-b.W)<.02;const bl=rot?b.W:b.L,bw=rot?b.L:b.W;
    placed.push({key:b.label,u:{key:b.label,id:b.id,desc:b.desc,kg:b.kg,ptype:b.ptype,group:b.sec||'—',items:b.pkgItems||null,n:b.pkgN||1},x:st.x+(st.l-bl)/2,z:st.y+(st.w-bw)/2,y,l:bl,w:bw,h:b.H,order:placed.length});y+=b.H}}
  if(V.kind==='container')return {vehicle:{body:'container',kind:'container',label:V.name,artic:true,feet:V.contL>8?40:20,hc:V.innerH>2.5,tonnes:r2(V.payMax/1000),
      deckL:V.deckL,deckW:V.deckW,deckY:1.6,maxH:V.innerH,wallH:V.innerH,contL:V.contL,closed:true,wheelR:.52,payloadKg:V.payMax,bodyLabel:V.name},
    plan:{placed,left:[],unknown:[],kg:l.kg,count:placed.length,total:placed.length},axles:[]};
  const body=V.fenceH>0?'fence':V.kind==='semi'?(V.low?'low':'flat'):'open';
  const vehicleOut={body,kind:V.kind==='semi'?'flatbed':'lorry',label:V.name,artic:V.kind==='semi',feet:Math.round(V.deckL/.3048),tonnes:r2(V.payMax/1000),
    deckL:V.deckL,deckW:V.deckW,deckY:V.deckY,maxH:V.maxH,wallH:V.fenceH>0?V.fenceH:V.kind==='semi'?0:.6,closed:false,wheelR:V.kind==='semi'?.52:V.payMax<6000?.42:.5,
    payloadKg:V.payMax,bodyLabel:V.name,axleAt:V.kind==='rigid'?V.axles.filter(a=>a.x>0).map(a=>a.x):V.axles.map(a=>a.x)};
  return {vehicle:vehicleOut,plan:{placed,left:[],unknown:[],kg:l.kg,count:placed.length,total:placed.length},
    axles:l.axles.map(a=>({label:`${a.unit==='prime mover'?'PM ':''}${a.name} ${(a.kg/1000).toFixed(1)} / ${(a.limit/1000).toFixed(1)} t`,pct:a.pct,unit:a.unit,name:a.name}))}}

const api={FLEET,CONTAINERS,RULES,vehicle,axleLoads,cogWindow,maxPayload,classify,stacksFor,arrange,optimize,plan3d,
  _test:{bear,settle,spread,GAP,groups,Floor,fill,boundFor,boundAll,fits,whyNot,FRAGILE,SOFT}};
root.BMPackLorry=api;
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
