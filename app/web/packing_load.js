/* BoilerMech 1C79 — packing_load.js: how a packing list loads into containers (an estimate from the outer sizes).

   Every package (a range "R-1 TO R-4" counts as 4) is a box of its outer size and weight:
     · it stands upright and may only be turned on the floor (length ↔ width)
     · it must pass the door (width and height) — otherwise it goes on a flat rack / as break bulk
     · boxes are stacked when it is safe: the lower one a crate, case, pallet or bundle (never a single machine crated on
       its own), the upper one no heavier and standing fully on it, at most 3 high, the stack no higher than the door
     · the stacks are laid on the container floor (maximal rectangles, best fit), the heaviest and biggest first, a new
       container when nothing fits any more or the payload is reached
   It answers: how many containers, how full each is (floor and volume), what is in each, and what does not fit.
   It is an estimate for planning — the forwarder's load plan decides.

   window.BMPackLoad.plan(boxes, type, opt) → {type, boxes, containers:[{no, stacks, floor, vol, kg, n}], oversize:[…]}
   window.BMPackLoad.boxesOf(list, plan, {without:Set of package index}) → the boxes of a packing list (and its plan)
   window.BMPackLoad.TYPES */
(function(){
'use strict';
const TYPES={
  '20GP':{id:'20GP',name:"20' GP",L:5.898,W:2.352,H:2.393,doorW:2.343,doorH:2.280,kg:28000},
  '40GP':{id:'40GP',name:"40' GP",L:12.032,W:2.352,H:2.393,doorW:2.343,doorH:2.280,kg:26700},
  '40HC':{id:'40HC',name:"40' HC",L:12.032,W:2.352,H:2.698,doorW:2.343,doorH:2.585,kg:26500}};
const EPS=1e-6;
const num=v=>{const n=Number(v);return isFinite(n)?n:0};
const BASE=/CRATE|CASE|PALLET|BOX|SKID|BUNDLE|CARTON/i;
const UNITUOM=/^(UNIT|UNITS|SET|SETS|NOS|NO|EA|LOT)?$/i;
// dangerous goods (the same words as packing_combine.js): never under or on other goods
const HAZ=/PAINT(?!ED)|CHEMICAL|THINNER|SOLVENT|\bACID|ALKALI|CAUSTIC|\b(LPG|ACETYLENE|OXYGEN|PROPANE|ARGON)\b|GAS\s+(CYLINDER|BOTTLE|TANK)|DIESEL|PETROL|KEROSENE|(FUEL|THERMAL|HYDRAULIC|LUBE|ENGINE)\s+OIL|BATTER(Y|IES)|EXPLOS|FLAMMABLE|AEROSOL|ADHESIVE|\bGLUE|RESIN|HAZARD|DANGEROUS|\bDG\b/i;
/** "R-1 TO R-4" → "R-1…4" (short enough to print on the floor drawing) */
const shortId=id=>{const m=/^([A-Z]{1,3})\s*-\s*(\d+[A-Z]?)\s*(?:TO|-|~|–)\s*(?:\1\s*-\s*)?(\d+[A-Z]?)$/i.exec(String(id).replace(/\s*\([^)]*\)\s*$/,'').trim());return m?`${m[1]}-${m[2]}…${m[3]}`:String(id)};

/** the boxes of a packing list as the plan leaves it: moved-out packages gone, resized ones at their new size */
const arr=v=>Array.isArray(v)?v:[];
const pos=v=>{const n=num(v);return n>0&&n<1e7?n:0};
function boxesOf(list,plan,opt){
  opt=opt||{};const pk=arr(list&&list.packages),without=opt.without instanceof Set?opt.without:new Set(),out=[];plan=plan&&typeof plan==='object'?plan:null;
  const moved=new Map();for(const m of arr(plan&&plan.moves)){if(!m||typeof m!=='object')continue;if(!moved.has(+m.from))moved.set(+m.from,new Set());if(m.qty==null)moved.get(+m.from).add(+m.item)}
  const nested=new Set(arr(plan&&plan.nest).filter(x=>x&&typeof x==='object').map(x=>+x.g));
  pk.forEach((p,i)=>{
    if(without.has(i)||nested.has(i))return;p=p&&typeof p==='object'?p:{};
    const items=arr(p.items).filter(x=>x&&typeof x==='object');if(items.length&&moved.has(i)&&items.every((_,k)=>moved.get(i).has(k)))return;   // emptied into another
    const dd=plan&&plan.dims&&typeof plan.dims==='object'?plan.dims[i]:null,d=Array.isArray(dd)&&dd.length===3?dd.map(pos):[pos(p.L),pos(p.W),pos(p.H)];
    const n=Math.max(1,Math.min(500,Math.round(pos(p.n))||1)),kg=pos(p.kgEach)||pos(p.kg)/n;
    const unit=items.length===1&&pos(items[0].qty)/n<=2&&UNITUOM.test(String(items[0].uom||'').trim());
    const haz=HAZ.test((p.sec||'')+' '+(p.desc||'')+' '+items.map(x=>x.desc||'').join(' '));
    const base=BASE.test(String(p.ptype||''))&&!unit&&!haz;
    for(let k=0;k<n;k++)out.push({i,k,n,haz,id:String(p.id||'#'+(i+1)),short:shortId(p.id||'#'+(i+1)),label:n>1?`${String(p.id||'')} (${k+1}/${n})`:String(p.id||'#'+(i+1)),
      L:Math.max(d[0],d[1]),W:Math.min(d[0],d[1]),H:d[2],kg,base,sec:String(p.sec||p.cat||''),desc:String(p.desc||''),ptype:String(p.ptype||'')})});
  return out}

/* ── maximal rectangles on the floor: x along the length, y across ── */
function Floor(L,W){this.L=L;this.W=W;this.free=[{x:0,y:0,w:L,h:W}];this.used=[]}
Floor.prototype.find=function(a,b){let best=null;
  for(const f of this.free)for(const [w,h,rot] of [[a,b,false],[b,a,true]]){
    if(w<=f.w+EPS&&h<=f.h+EPS){const ss=Math.min(f.w-w,f.h-h),ls=Math.max(f.w-w,f.h-h);
      if(!best||ss<best.ss-1e-9||(Math.abs(ss-best.ss)<1e-9&&(f.x<best.x-1e-9||(Math.abs(f.x-best.x)<1e-9&&ls<best.ls))))best={x:f.x,y:f.y,w,h,rot,ss,ls}}}
  return best};
Floor.prototype.place=function(r){
  const next=[];
  for(const f of this.free){
    if(r.x>=f.x+f.w-EPS||r.x+r.w<=f.x+EPS||r.y>=f.y+f.h-EPS||r.y+r.h<=f.y+EPS){next.push(f);continue}
    if(r.x>f.x+EPS)next.push({x:f.x,y:f.y,w:r.x-f.x,h:f.h});
    if(r.x+r.w<f.x+f.w-EPS)next.push({x:r.x+r.w,y:f.y,w:f.x+f.w-r.x-r.w,h:f.h});
    if(r.y>f.y+EPS)next.push({x:f.x,y:f.y,w:f.w,h:r.y-f.y});
    if(r.y+r.h<f.y+f.h-EPS)next.push({x:f.x,y:r.y+r.h,w:f.w,h:f.y+f.h-r.y-r.h})}
  this.free=next.filter((a,i)=>!next.some((b,j)=>j!==i&&a.x>=b.x-EPS&&a.y>=b.y-EPS&&a.x+a.w<=b.x+b.w+EPS&&a.y+a.h<=b.y+b.h+EPS&&(j<i||a.w*a.h<b.w*b.h-EPS)));
  this.used.push(r)};

/** does a box pass the door and fit inside (turned on the floor if needed) */
function fits(b,T){return b.L<=T.L+EPS&&b.W<=Math.min(T.W,T.doorW)+EPS&&b.H<=Math.min(T.H,T.doorH)+EPS}
function why(b,T){
  if(b.L>T.L+EPS)return `${b.L.toFixed(2)} m long — longer than the ${T.name} (${T.L.toFixed(2)} m)`;
  if(b.W>Math.min(T.W,T.doorW)+EPS)return `${b.W.toFixed(2)} m wide — wider than the ${T.name} door (${T.doorW.toFixed(2)} m)`;
  return `${b.H.toFixed(2)} m high — higher than the ${T.name} door (${T.doorH.toFixed(2)} m)`}

/** stacks: the biggest, heaviest first; a box goes on the stack it fits best (least height left), otherwise a new stack */
function stacksOf(boxes,T){
  const maxH=Math.min(T.H,T.doorH)-0.02,st=[];
  const order=boxes.slice().sort((a,b)=>b.L*b.W-a.L*a.W||b.kg-a.kg||b.H-a.H);
  for(const b of order){let best=null;
    for(const s of st){const top=s.boxes[s.boxes.length-1];
      if(!top.base||b.haz||s.boxes.length>=3||s.h+b.H>maxH+EPS||b.kg>top.kg+EPS)continue;
      if(!(b.L<=top.L+0.03&&b.W<=top.W+0.03))continue;            // stands fully on the one below
      const left=maxH-(s.h+b.H);if(!best||left<best.left)best={s,left}}
    if(best){best.s.boxes.push(b);best.s.h+=b.H;best.s.kg+=b.kg}
    else st.push({L:b.L,W:b.W,h:b.H,kg:b.kg,boxes:[b]})}
  return st}

function plan(boxes,typeId,opt){
  opt=opt||{};const T=TYPES[typeId]||TYPES['40HC'];const maxKg=num(opt.maxKg)>0?num(opt.maxKg):T.kg;
  const ok=[],oversize=[];for(const b of boxes){if(!(b.L>0&&b.W>0&&b.H>0))oversize.push({b,why:'no size on the list'});else if(fits(b,T))ok.push(b);else oversize.push({b,why:why(b,T)})}
  const heavy=ok.filter(b=>b.kg>maxKg);for(const b of heavy)oversize.push({b,why:`${Math.round(b.kg).toLocaleString('en-MY')} kg — more than a ${T.name} carries (${Math.round(maxKg).toLocaleString('en-MY')} kg)`});
  const st=stacksOf(ok.filter(b=>b.kg<=maxKg),T);
  // several orders are tried — the floor and the payload pull different ways (bricks fill the payload, insulation the
  // floor) — and the one with the fewest containers is kept
  const area=s=>s.L*s.W;
  const ORDERS=[(a,b)=>area(b)-area(a)||b.kg-a.kg,(a,b)=>b.L-a.L||area(b)-area(a),(a,b)=>b.kg-a.kg||area(b)-area(a),(a,b)=>b.kg/area(b)-a.kg/area(a)||area(b)-area(a)];
  let C=null,lost=null;
  for(const cmp of ORDERS)for(const fit of ['first','balance','best']){
    const cs=[],ls=[];
    for(const s of st.slice().sort(cmp)){let pick=null;
      for(const c of cs){if(c.kg+s.kg>maxKg+EPS)continue;const r=c.floor.find(s.L,s.W);if(!r)continue;
        if(fit==='first'){pick={c,r};break}
        if(fit==='best'){if(!pick||r.ss<pick.sc-1e-9)pick={c,r,sc:r.ss};continue}   // the tightest gap in any container
        // balance: the container whose weight share and floor share stay closest (heavy goods spread over the floor)
        const fl=(c.area+s.L*s.W)/(T.L*T.W),wt=(c.kg+s.kg)/maxKg,sc=Math.abs(fl-wt);if(!pick||sc<pick.sc)pick={c,r,sc}}
      if(!pick){const c={floor:new Floor(T.L,T.W),stacks:[],kg:0,area:0};const r=c.floor.find(s.L,s.W);if(!r){ls.push(...s.boxes.map(b=>({b,why:'does not fit'})));continue}cs.push(c);pick={c,r}}
      pick.c.floor.place(pick.r);pick.c.stacks.push({s,x:pick.r.x,y:pick.r.y,w:pick.r.w,h:pick.r.h});pick.c.kg+=s.kg;pick.c.area+=s.L*s.W}
    if(!C||cs.length<C.length){C=cs;lost=ls}}
  oversize.push(...(lost||[]));C=C||[];
  const cap=T.L*T.W*T.H,flo=T.L*T.W;
  const containers=C.map((c,k)=>{const boxesIn=c.stacks.flatMap(x=>x.s.boxes);
    return {no:k+1,stacks:c.stacks.map(x=>({x:x.x,y:x.y,w:x.w,l:x.h,h:x.s.h,kg:x.s.kg,boxes:x.s.boxes})),n:boxesIn.length,kg:c.kg,
      floor:c.stacks.reduce((a,x)=>a+x.w*x.h,0)/flo,vol:boxesIn.reduce((a,b)=>a+b.L*b.W*b.H,0)/cap,cbm:boxesIn.reduce((a,b)=>a+b.L*b.W*b.H,0)}});
  // the lightest container last: the one to empty by combining
  containers.sort((a,b)=>b.floor-a.floor||b.kg-a.kg).forEach((c,k)=>c.no=k+1);
  return {type:T,maxKg,boxes:boxes.length,containers,oversize}}

/** would the boxes of one container fit in a smaller container (a 20' for the last, light 40')? */
function smaller(c,typeId){const T=TYPES[typeId];if(!T)return false;const boxes=c.stacks.flatMap(s=>s.boxes);
  const r=plan(boxes,typeId,{});return r.containers.length===1&&!r.oversize.length}

window.BMPackLoad={TYPES,HAZ,boxesOf,plan,smaller,_test:{Floor,stacksOf,fits,shortId}};
})();
