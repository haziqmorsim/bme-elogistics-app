/* BoilerMech V1C·6 — packing_fit.js: where the items sit inside a package, and how much room is left.

   Pure functions (no DOM, no network) — used by the 3D packing view and by the node tests.
   Units: metres.  Axes: x = length (L), y = height (H, up), z = width (W).  A package is the box
   [0..L] × [0..H] × [0..W]; every item is placed inside it at its real size.

   What is real and what is not:
     · the package size is the size on the packing list;
     · an item is placed only when its size is known (typed in its description, a standard size, a size somebody
       saved, or — for one unit crated alone — the crate itself). Items without a size are listed, never drawn;
     · the ARRANGEMENT is one sensible way of stacking those sizes. It shows whether the sizes fit and where room is
       left — it is not a photo of the real crate.

   The arrangement follows what a packer would do (V1C·6):
     · nothing is put INSIDE or ON a piece of equipment: a drum, a fan, a chimney section or any other hollow shell is
       not a container, and one unit crated to its own size fills its crate;
     · everything rests on the floor or on the flat, complete top of something that can carry it — nothing floats and
       nothing sits on a half-finished layer;
     · heavy and rigid below, light above: steel and masonry (3) carry boxed goods (2) and soft or loose goods (1),
       never the other way round; bags and wool carry only bags and wool;
     · round pipes lying down carry only pipes laid the same way, or light things — not boxes;
     · long pieces lie along the package, plates lie flat; a piece stands on a narrow face only when it fits no
       other way;
     · when the strict rules leave pieces over although the sizes fit by volume, those pieces are stacked the way a
       tight crate is (boxes on pipes with battens) and the package is marked "snug";
     · bent boiler tubes (a bundle in a frame) cannot be stacked like straight pipe: the frame IS their envelope, so
       they are drawn spread over the frame and no free space is claimed for them.

   layout(box, lines, opt) -> {
     box        {L, W, H, vol}
     blocks     [{line, kind, o:[dx,dy,dz], axis, at:[x,y,z], nx, nz, rows, cols, layers, n, size:[ux,uy,uz], g}]
                every block is a full rectangle of pieces (rows × cols × layers), so its top is flat
     bent       null | {tubes:[{line, d, path:[[x,y,z]…]}], lines:[…]}
     unplaced   [{line, n}]     sized items that do not fit in what is left
     unknown    [line …]        items with no size
     loose      [line …]        lines that travel with a crated unit or a bent bundle: listed, not drawn
     settled    [{line, n}]     soft goods that fit by volume but are not drawn (they fill the gaps)
     used       m³ taken by the placed pieces (a tube takes d × d × l; a hollow shell takes its whole envelope)
     free       vol − used      (null for a bent bundle or when nothing is sized)
     fill       used ÷ vol      (null as above)
     spaces     the empty boxes left [{x,y,z,sx,sy,sz,vol,floor}] — biggest first
     room       the part of `spaces` something more could really stand in: on the floor, or on a flat rigid top —
                and only when every line has a size and everything is placed. A package with items of unknown size
                is never called "empty"; equipment and bundles never have room.
     complete   every line has a size and everything fits
     reliable   complete, and no size in it is an estimate (as crated, length taken from the package, volume of
                small parts) — only then is the room good enough to plan with
     bundle     true when the package was built as a bundle of long pieces, row by row
     snug       some pieces could only be placed with the tight-crate rules
     tight      some pieces are left over although everything fits by volume: the package is simply full
                (impossible = it cannot fit at all)
   }                                                                                                                 */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.BMPackFit=factory()})(typeof self!=='undefined'?self:this,function(){
'use strict';
const EPS=1e-6,MIN=0.015,GAP=0.0;
const vol=s=>s.sx*s.sy*s.sz;
const uniq=a=>{const seen=new Set(),out=[];for(const o of a){const k=o.d.map(v=>v.toFixed(4)).join('|');if(!seen.has(k)){seen.add(k);out.push(o)}}return out};

/* every way one piece may lie: d = [along x, up, along z]; axis = which axis its length runs along;
   stable = it stands like that on its own (not on a narrow face, not a long pipe on end) */
function orientations(g){
  if(!g)return [];
  const k=g.k,st=(d,keep)=>keep||d[1]<=2.5*Math.min(d[0],d[2])+EPS;
  const mk=(d,axis,extra)=>Object.assign({d,axis,stable:st(d)},extra||{});
  if(k==='tube'){const d=+g.d,l=+g.l;if(!(d>0&&l>0))return [];
    const lie=[mk([l,d,d],'x'),mk([d,d,l],'z')],up=Object.assign(mk([d,l,d],'y'),{stable:!!g.stand||l<=1.5*d});
    // tins, pails and flanges stand (or lie flat) on their round face; on their side only when nothing else fits
    if(g.stand){for(const o of lie)o.stable=false;return uniq([up].concat(lie))}
    return uniq(lie.concat([up]))}
  if(k==='shell'){const d=+g.d,l=+g.l;if(!(d>0&&l>0))return [];return uniq([mk([l,d,d],'x'),mk([d,l,d],'y'),mk([d,d,l],'z')])}
  if(k==='beam'){const h=+g.h,b=+g.b,l=+g.l;if(!(h>0&&b>0&&l>0))return [];
    return uniq([mk([l,h,b],'x'),mk([l,b,h],'x',{turn:1}),mk([b,h,l],'z'),mk([h,b,l],'z',{turn:1})])}
  if(k==='case'){const a=+g.a,b=+g.b,c=+g.c;if(!(a>0&&b>0&&c>0))return [];
    return uniq([Object.assign(mk([a,c,b],'x'),{stable:true}),Object.assign(mk([b,c,a],'z'),{stable:true})])}   // a whole case: upright, may be turned round
  if(k==='box'){const a=+g.a,b=+g.b,c=+g.c;if(!(a>0&&b>0&&c>0))return [];
    if(g.keep)return [Object.assign(mk([a,c,b],'x'),{stable:true})];   // one unit as crated: length, height, width stay where they are
    const flat=[mk([a,c,b],'x'),mk([b,c,a],'z')];
    if(g.soft)return uniq(flat);                                    // bags lie flat
    return uniq(flat.concat([mk([a,b,c],'x'),mk([c,b,a],'z'),mk([b,a,c],'y'),mk([c,a,b],'y')]))}
  return []}

/* how heavy and rigid one piece is — decides what may rest on what:
   3 steel and masonry (tubes, sections, plates, bricks, flanges)   2 boxed and crated goods   1 soft, light or loose */
/* 1D09 · glass, gauges, instruments, lamps: whatever the packing, nothing is put on them and they go on top of the rest */
const FRAG=/\bGLASS(?!\s*(?:WOOL|FIB))(?:ES)?\b|\bGAUGES?\b(?!\s*(?:PLATE|SHEET))|\bINSTRUMENTS?\b(?!\s*(?:AIR|TUB|CABLE|VALVE|TRAY))|TRANSMITTER|\bSENSORS?\b|ANALY[SZ]ER|THERMOCOUPLE|THERMOMETER|ELECTRONIC|\bPLC\b|\bVFD\b|\bHMI\b|\bLAMPS?\b|\bLED\b|FRAGILE|PORCELAIN/i;
const fragile=d=>FRAG.test(String(d||''));
/** the shape of an item with what its description says about how it may be stacked */
const shapeOf=(g,d)=>g&&!g.main&&g.k!=='unknown'&&fragile(d)?Object.assign({},g,{frag:true}):g;
function load(g){
  if(!g)return 2;
  if(g.frag)return 1;
  const w=String(g.what||'');
  if(g.k==='bulk'||g.soft||g.bale||/insulation|wool|bag\b/i.test(w))return 1;
  if(/\btin\b|pail/i.test(w))return 2;
  if(g.k==='tube'||g.k==='beam'||g.k==='shell')return 3;
  if(g.k==='box'&&/plate|block|brick|tile|expanded metal|trunking/i.test(w))return 3;
  return 2}
/* what the top of a finished block is for whatever comes next (null = nothing may be put on it) */
const FLOOR={k:'floor',cls:9};
function topOf(blk){
  const g=blk.g||{};
  if(g.main||g.frag||g.k==='shell'||g.k==='bulk')return null;                 // equipment, hollow pieces and loose parts carry nothing
  if(g.k==='tube'&&blk.axis!=='y')return {k:'round',cls:load(g),axis:blk.axis};
  return {k:'flat',cls:load(g)}}
/* may a piece (g, lying as o) rest on this base? strict = how a packer builds a crate; relaxed = how a tight crate
   ends up (boxes on pipes with battens, steel on boxed goods) — never anything rigid on soft goods */
function mayRest(g,o,base,relaxed){
  if(!base)return false;
  if(base.k==='floor')return true;
  const c=load(g);
  if(base.k==='round'){
    if((g.k==='tube'||g.k==='beam')&&o.axis===base.axis&&o.stable!==false&&(g.k==='tube'||relaxed))return true;
    return c<=1||(!!relaxed&&c<=2)}
  if(base.cls<=1)return c<=1;
  return c<=base.cls||!!relaxed}

/* m³ one piece takes when stacked */
function pieceVolume(g){
  if(!g)return null;
  if(g.k==='tube')return g.d>0&&g.l>0?g.d*g.d*g.l:null;
  if(g.k==='shell')return g.d>0&&g.l>0?g.d*g.d*g.l:null;            // hollow, but nothing goes inside: it takes its whole envelope
  if(g.k==='beam')return g.h>0&&g.b>0&&g.l>0?g.h*g.b*g.l:null;
  if(g.k==='box'||g.k==='case')return g.a>0&&g.b>0&&g.c>0?g.a*g.b*g.c:null;
  if(g.k==='bulk')return g.v>0?+g.v:null;                          // small parts packed loose: a volume, no shape of their own
  return null}
/* the square opening inside a rolled shell (walls of the nested plates taken off) — for drawing only; it is not room */
function cavitySide(g){const t=Math.max(0.004,+g.t||0.008)*(g.nest||1);return Math.max(0,(g.d-2*t)/Math.SQRT2*0.98)}

function intersects(s,b){return s.x<b.x+b.sx-EPS&&s.x+s.sx>b.x+EPS&&s.y<b.y+b.sy-EPS&&s.y+s.sy>b.y+EPS&&s.z<b.z+b.sz-EPS&&s.z+s.sz>b.z+EPS}
function contains(a,b){return b.x>=a.x-EPS&&b.y>=a.y-EPS&&b.z>=a.z-EPS&&b.x+b.sx<=a.x+a.sx+EPS&&b.y+b.sy<=a.y+a.sy+EPS&&b.z+b.sz<=a.z+a.sz+EPS}
/* cut the box b out of every empty space; what is left are the biggest empty boxes around it. Every space remembers
   what it rests on (`base`): the pieces beside b keep the base of the space they are cut from; "above" is only the top
   of b itself — and only when b can carry something (`top`), so nothing is ever placed over thin air or on equipment. */
function carve(spaces,b,top){
  const out=[];
  for(const s of spaces){
    if(!intersects(s,b)){out.push(s);continue}
    const sx1=s.x+s.sx,sy1=s.y+s.sy,sz1=s.z+s.sz,bx1=b.x+b.sx,by1=b.y+b.sy,bz1=b.z+b.sz,base=s.base||FLOOR;
    if(b.x-s.x>MIN)out.push({x:s.x,y:s.y,z:s.z,sx:b.x-s.x,sy:s.sy,sz:s.sz,base});
    if(sx1-bx1>MIN)out.push({x:bx1,y:s.y,z:s.z,sx:sx1-bx1,sy:s.sy,sz:s.sz,base});
    if(b.z-s.z>MIN)out.push({x:s.x,y:s.y,z:s.z,sx:s.sx,sy:s.sy,sz:b.z-s.z,base});
    if(sz1-bz1>MIN)out.push({x:s.x,y:s.y,z:bz1,sx:s.sx,sy:s.sy,sz:sz1-bz1,base});
    if(top&&sy1-by1>MIN){const x0=Math.max(s.x,b.x),x1=Math.min(sx1,bx1),z0=Math.max(s.z,b.z),z1=Math.min(sz1,bz1);
      if(x1-x0>MIN&&z1-z0>MIN)out.push({x:x0,y:by1,z:z0,sx:x1-x0,sy:sy1-by1,sz:z1-z0,base:top})}}
  const keep=[];
  for(let i=0;i<out.length;i++){const a=out[i];if(a.sx<MIN||a.sy<MIN||a.sz<MIN)continue;let inside=false;
    for(let j=0;j<out.length&&!inside;j++){if(i===j)continue;const c=out[j];if(c.base===a.base&&contains(c,a)&&(!contains(a,c)||j<i))inside=true}
    if(!inside)keep.push(a)}
  return keep}

/* the stack one lot of m identical pieces makes in a space that holds nx × ny × nz of them: as tall as it stays
   stable (no higher than 2.5 × its shorter side), on a footprint as near square as the space allows — the way bricks,
   flanges or tins are piled, instead of one thin layer spread over the whole floor. -> {rows, cols, layers} */
function stack(m,nx,ny,nz,d){
  let flat=null;
  for(let l=Math.min(ny,m);l>=1;l--){
    const cells=Math.ceil(m/l);
    let cols=Math.max(1,Math.min(nz,Math.round(Math.sqrt(cells*d[0]/d[2])))),rows=Math.ceil(cells/cols);
    if(rows>nx){rows=nx;cols=Math.ceil(cells/rows);if(cols>nz)continue}
    else cols=Math.ceil(cells/rows);
    flat={rows,cols,layers:l};
    if(l===1||l*d[1]<=2.5*Math.min(rows*d[0],cols*d[2])+EPS)return flat}
  return flat||{rows:Math.min(nx,m),cols:1,layers:1}}

/* best place for n identical pieces: {space, orientation, how many, stack}. The floor before any top; a place that
   takes all pieces wins, then the smallest footprint; long pieces stay along the length of the package; a piece
   stands on a narrow face only when no stable way fits anywhere. `g` and `relaxed` decide which spaces may carry it. */
function choose(spaces,ors,n,g,relaxed){
  for(const wantStable of [true,false]){
    let best=null;
    for(let si=0;si<spaces.length;si++){const s=spaces[si],base=s.base||FLOOR;
      for(let oi=0;oi<ors.length;oi++){const o=ors[oi],d=o.d;
        if(wantStable&&o.stable===false)continue;
        if(g&&!mayRest(g,o,base,relaxed))continue;
        const nx=Math.floor((s.sx+EPS)/(d[0]+GAP)),ny=Math.floor((s.sy+EPS)/(d[1]+GAP)),nz=Math.floor((s.sz+EPS)/(d[2]+GAP));
        const cap=nx*ny*nz;if(cap<1)continue;
        const m=Math.min(n,cap),k=stack(m,nx,ny,nz,d),area=k.rows*d[0]*k.cols*d[2];
        const score=[m===n?0:1,+s.y.toFixed(4),m===n?+area.toFixed(4):-m,oi,+s.x.toFixed(4),+s.z.toFixed(4)];
        if(!best||less(score,best.score))best={score,si,oi,m,nx,ny,nz,k}}}
    if(best)return best}
  return null}
function less(a,b){for(let i=0;i<a.length;i++){if(a[i]<b[i]-1e-9)return true;if(a[i]>b[i]+1e-9)return false}return false}

/* ── bent boiler tubes: drawn spread over the frame, layer by layer ── */
function bentBundle(L,W,H,lines){
  const tubes=[];let total=0,dmax=0;
  for(const ln of lines){total+=ln.n;dmax=Math.max(dmax,ln.g.d)}
  if(!total)return null;
  const m=Math.min(0.06,L*0.01),wide=W/L>=0.14&&W>=6*dmax;
  const py=Math.max(dmax*1.25,dmax+0.02);
  const layers=Math.max(1,Math.min(total,Math.floor((H-0.02)/py)||1));
  const per=Math.ceil(total/layers);
  let i=0;
  for(const ln of lines){const d=ln.g.d;
    for(let q=0;q<ln.n;q++,i++){
      const ly=Math.floor(i/per),j=i%per,y=layers>1?d/2+0.01+ly*(H-d-0.02)/(layers-1):Math.max(d/2+0.01,H/2);
      let path;
      if(wide){
        // a wall tube: a long run and a leg across the frame, the next tube nested inside the first
        const p=Math.min((Math.min(W,L)*0.55)/Math.max(1,per),Math.max(d*1.6,0.12)),z=m+d/2+j*p,x1=L-m-d/2-j*p;
        path=[[m+d/2,y,z],[x1,y,z],[x1,y,W-m-d/2]]}
      else{
        // a boiler-bank tube: nearly straight, ends turned; spread evenly across the frame
        const z=per>1?m+d/2+j*((W-2*m-d)/(per-1)):W/2,rise=Math.min(0.12,H*0.12);
        path=[[m+d/2,Math.min(H-d/2,y+rise),z],[L*0.07,y,z],[L*0.93,y,z],[L-m-d/2,Math.min(H-d/2,y+rise),z]]}
      tubes.push({line:ln.line,d,path})}}
  return {tubes,lines:lines.map(l=>l.line),layers,per,wide}}

/* ── a bundle of long pieces (pipes, steel sections, flat bars lying along the package) ─────────────
   Packed across the end face in rows, the way a bundle is built: a row is as high as its tallest piece, shorter pieces
   are stacked in columns inside the row, and the next row lies on top (battens between the rows). Short pieces go end
   to end along the length. -> {blocks, top (height used), unplaced} */
function prism(g){
  if(!g||g.main||g.bent)return null;
  let l,w,h,turn=0;
  if(g.k==='tube'){l=+g.l;w=h=+g.d}
  else if(g.k==='beam'){l=+g.l;h=Math.min(+g.h,+g.b);w=Math.max(+g.h,+g.b);turn=+g.h>+g.b?1:0}      // lying on its wider face
  else if(g.k==='box'&&!g.soft&&!g.keep){const d=[+g.a,+g.b,+g.c].sort((a,b)=>b-a);l=d[0];w=d[1];h=d[2]}
  else return null;
  return l>0&&w>0&&h>0&&l>=4*Math.max(w,h)?{l,w,h,turn}:null}
function bundle(L,W,H,recs){
  const items=recs.map(r=>{const p=prism(r.g);return {r,l:p.l,w:p.w,h:p.h,turn:p.turn,left:r.n,nx:Math.max(1,Math.floor((L+EPS)/p.l))}});
  items.sort((a,b)=>(b.h-a.h)||(b.w-a.w)||(b.l-a.l));
  const blocks=[];let y=0,guard=0;
  while(items.some(i=>i.left>0)&&guard++<400){
    const first=items.find(i=>i.left>0&&i.w<=W+EPS);
    if(!first||y+first.h>H+EPS)break;
    const Hs=first.h;let z=0;
    for(const it of items){
      if(it.left<=0||it.h>Hs+EPS)continue;
      const k=Math.max(1,Math.floor((Hs+EPS)/it.h)),perCol=k*it.nx,maxCols=Math.floor((W-z+EPS)/it.w);
      if(maxCols<1)continue;
      const cols=Math.min(maxCols,Math.ceil(it.left/perCol)),n=Math.min(it.left,cols*perCol);
      blocks.push({line:it.r.line,also:it.r.also||[],kind:it.r.g.k,g:it.r.g,o:[it.l,it.h,it.w],axis:'x',turn:it.turn,at:[0,y,z],nx:it.nx,nz:cols,rows:it.nx,cols,
                   layers:Math.min(k,Math.ceil(n/(cols*it.nx))),n,size:[it.nx*it.l,Math.min(k,Math.ceil(n/(cols*it.nx)))*it.h,cols*it.w],on:y>0?'round':'floor'});
      it.left-=n;z+=cols*it.w;
      if(W-z<MIN)break}
    y+=Hs}
  return {blocks,top:y,unplaced:items.filter(i=>i.left>0).map(i=>({line:i.r.line,n:i.left}))}}

function layout(box,lines,opt){
  opt=opt||{};
  const L=+box.L||0,W=+box.W||0,H=+box.H||0;
  const res={box:{L,W,H,vol:L*W*H},blocks:[],bent:null,unplaced:[],unknown:[],loose:[],used:0,free:null,fill:null,spaces:[],room:[],complete:false,reliable:false};
  if(!(L>0&&W>0&&H>0))return res;
  let spaces=[{x:0,y:0,z:0,sx:L,sy:H,sz:W,base:FLOOR}];
  const sized=[],bent=[],bulk=[];
  (lines||[]).forEach((ln,idx)=>{
    const g=ln.g||{},n=Math.max(0,Math.ceil((+ln.n||0)-1e-9));
    const rec={line:ln.line==null?idx:ln.line,g,n,ors:orientations(g)};
    if(g.k==='bulk'){if(!(g.v>0))res.unknown.push(rec.line);else if(n)bulk.push(rec);return}
    if(!rec.ors.length||pieceVolume(g)==null){res.unknown.push(rec.line);return}
    if(!n)return;
    if(g.k==='tube'&&g.bent)bent.push(rec);else sized.push(rec)});
  if(bent.length){
    // the frame is the tubes' envelope: nothing else is stacked into it and no free space is claimed
    res.bent=bentBundle(L,W,H,bent);
    for(const r of sized.concat(bulk))res.loose.push(r.line);
    res.used=null;res.complete=!res.unknown.length&&!sized.length&&!bulk.length;
    return res}
  // rolled shells of one size nest inside each other: one envelope, walls added up
  const shells=new Map(),rest=[];
  for(const r of sized){if(r.g.k==='shell'){const k=r.g.d.toFixed(3)+'|'+r.g.l.toFixed(3);const s=shells.get(k);
      if(s){s.nest+=r.n;s.t+=r.n*(+r.g.t||0.008);s.also.push(r.line)}else shells.set(k,{rec:r,nest:r.n,t:r.n*(+r.g.t||0.008),also:[]})}
    else rest.push(r)}
  const order=[];
  for(const s of shells.values())order.push({line:s.rec.line,also:s.also,g:Object.assign({},s.rec.g,{nest:s.nest,t:s.t/s.nest}),n:1,ors:s.rec.ors,first:1});
  for(const r of rest)order.push(r);
  const longest=r=>Math.max.apply(null,r.ors[0].d),total=r=>pieceVolume(r.g)*r.n;
  const rank=r=>r.g.main?3:r.first?2:r.g.k==='case'?0:1;      // the crated unit, then shells, then loose items, whole cases last (into the room left)
  // heavy and rigid first (they take the floor), then the long pieces, then the big lots
  order.sort((a,b)=>(rank(b)-rank(a))||(load(b.g)-load(a.g))||(longest(b)-longest(a))||(total(b)-total(a)));
  let used=0;
  // mostly long pieces lying along the package: build it as a bundle, row by row; whatever else is in it goes on top
  const longs=order.filter(r=>{const p=prism(r.g);return p&&p.l<=L+EPS&&p.w<=W+EPS&&p.h<=H+EPS});
  const volAll=order.reduce((t,r)=>t+total(r),0),volLong=longs.reduce((t,r)=>t+total(r),0);
  let todo=order;
  if(longs.length>=2&&volLong>=0.7*volAll){
    const bd=bundle(L,W,H,longs);
    // every row block is cut out of the empty space like any other block: what is left above a row of flat steel is a
    // flat top, above a row of pipes a round one (pipes laid the same way, or light things, nothing else)
    for(const b of bd.blocks){res.blocks.push(b);used+=pieceVolume(b.g)*b.n;
      spaces=carve(spaces,{x:b.at[0],y:b.at[1],z:b.at[2],sx:b.size[0],sy:b.size[1],sz:b.size[2]},topOf(b))}
    for(const u of bd.unplaced)res.unplaced.push(u);
    res.bundle=true;
    todo=order.filter(r=>!longs.includes(r))}
  /* put n pieces of one line; every block is a full rectangle (complete layers, then complete rows, then one row), so
     whatever comes on top always stands on a flat, finished surface. -> how many are left */
  const place=(r,n,relaxed)=>{
    let left=n,guard=0;
    while(left>0&&guard++<240){
      const c=choose(spaces,r.ors,left,r.g,relaxed);if(!c)break;
      const s=spaces[c.si],o=r.ors[c.oi],d=o.d,k=c.k;
      // the stack is built layer by layer: the complete layers first, then (next time round) complete rows of the top
      // layer, then what is left of one row — every block a full rectangle, the widest at the bottom
      let rows,cols,layers,m=c.m;const per=k.rows*k.cols;
      if(m>=per){layers=Math.floor(m/per);rows=k.rows;cols=k.cols}
      else if(m>=k.cols){rows=Math.floor(m/k.cols);cols=k.cols;layers=1}
      else{rows=1;cols=m;layers=1}
      m=rows*cols*layers;
      const size=[rows*d[0],layers*d[1],cols*d[2]];
      let at=[s.x,s.y,s.z];
      if(r.g.main)at=[s.x+(s.sx-size[0])/2,s.y,s.z+(s.sz-size[2])/2];        // one crated unit sits in the middle of its crate
      const blk={line:r.line,also:r.also||[],kind:r.g.k,g:r.g,o:d.slice(),axis:o.axis,turn:o.turn||0,at,nx:rows,nz:cols,rows,cols,layers,n:m,size,
                 on:(s.base||FLOOR).k,relaxed:!!relaxed,upright:o.stable===false};
      res.blocks.push(blk);
      const b={x:at[0],y:at[1],z:at[2],sx:size[0],sy:size[1],sz:size[2]};
      // one unit crated to its size takes the whole floor of its crate — nothing stands beside it or on it
      spaces=r.g.main?carve(spaces,{x:0,y:0,z:0,sx:L,sy:H,sz:W},null):carve(spaces,b,topOf(blk));
      used+=pieceVolume(r.g)*m;left-=m;if(relaxed)res.snug=true}
    return left};
  const over=new Map();
  // one unit crated to its size: whatever else is on its lines (its bolts, gaskets, a base) travels with the unit —
  // listed, not drawn, and never counted as "does not fit"
  const unit=todo.find(r=>r.g.main);
  if(unit){for(const r of todo)if(r!==unit)res.loose.push(r.line);for(const r of bulk)res.loose.push(r.line);todo=[unit];bulk.length=0}
  for(const r of todo)over.set(r,place(r,r.n,false));
  // what the strict rules left over is stacked the way a tight crate is — a whole case never is: it needs real room
  for(const r of todo){let k=over.get(r);if(k>0&&r.g.k!=='case'&&!r.g.main)k=place(r,k,true);if(k>0)res.unplaced.push({line:r.line,n:k})}
  // small parts packed loose (bolts, fittings, cable): boxes and bags of them, drawn as one level bed over the lowest
  // free floor (or a flat top). Each lot is a strip of the bed, as wide as its share. Nothing is put on top of them.
  bulk.sort((a,b)=>b.g.v*b.n-a.g.v*a.n);
  let lots=bulk.map(r=>({r,v:r.g.v*r.n})),guard=0;
  while(lots.length&&guard++<12){
    let bi=-1,bk=null;
    for(let i=0;i<spaces.length;i++){const s=spaces[i];if(vol(s)<1e-6)continue;
      const k=[Math.min(s.sx,s.sy,s.sz)>=0.12?0:1,+s.y.toFixed(3),-vol(s)];
      if(!bk||less(k,bk)){bk=k;bi=i}}
    if(bi<0)break;
    const s=spaces[bi],cap=vol(s),V=lots.reduce((t,l)=>t+l.v,0),take=Math.min(V,cap);
    // cartons and bags of small parts stand together in a corner: about as high as they are wide, never a film over the floor
    let h=Math.min(s.sy,Math.max(take/(s.sx*s.sz),Math.min(0.6,Math.max(0.05,Math.cbrt(take)))));
    let c=Math.min(s.sz,Math.sqrt(take/h)),a=take/(h*c);
    if(a>s.sx){a=s.sx;c=Math.min(s.sz,take/(h*a))}
    let x=s.x,left=take;const rest2=[];
    for(const l of lots){
      const part=Math.min(l.v,left);
      if(part>1e-9){const w=a*part/take;
        res.blocks.push({line:l.r.line,also:[],kind:'bulk',g:l.r.g,o:[w,h,c],axis:'x',turn:0,at:[x,s.y,s.z],nx:1,nz:1,rows:1,cols:1,layers:1,n:1,size:[w,h,c],on:(s.base||FLOOR).k,lot:part});
        x+=w;left-=part;used+=part}
      if(l.v-part>1e-9)rest2.push({r:l.r,v:l.v-part})}
    spaces=carve(spaces,{x:s.x,y:s.y,z:s.z,sx:a,sy:h,sz:c},null);
    lots=rest2}
  for(const l of lots)res.unplaced.push({line:l.r.line,n:Math.max(1,Math.round(l.v/l.r.g.v))});
  // soft goods (bags, bales of wool, pipe insulation) settle into the gaps a box-by-box stacking leaves: when everything
  // fits by volume, the ones left over are in the package all the same — counted, not drawn
  {const soft=new Map();for(const r of order)if(load(r.g)<=1)soft.set(r.line,r);
   const all=order.concat(bulk).reduce((t,r)=>t+pieceVolume(r.g)*r.n,0);
   if(res.unplaced.length&&all<=res.box.vol*1.0+EPS){
     res.settled=res.unplaced.filter(u=>soft.has(u.line));
     for(const u of res.settled)used+=pieceVolume(soft.get(u.line).g)*u.n;
     res.unplaced=res.unplaced.filter(u=>!soft.has(u.line));
     if(!res.settled.length)delete res.settled}}
  res.used=used;res.free=Math.max(0,res.box.vol-used);res.fill=res.box.vol?used/res.box.vol:null;
  const usable=s=>{const b=s.base||FLOOR;return b.k==='floor'||(b.k==='flat'&&b.cls>=2)};
  res.spaces=spaces.map(s=>({x:s.x,y:s.y,z:s.z,sx:s.sx,sy:s.sy,sz:s.sz,vol:vol(s),floor:(s.base||FLOOR).k==='floor',usable:usable(s)}))
    .filter(s=>s.vol>0.001).sort((a,b)=>b.vol-a.vol).slice(0,12);
  res.complete=!res.unknown.length&&!res.unplaced.length;
  // nothing of a known size inside (no item lines at all, or none with a size): the package is not "empty" — what it
  // holds is simply not known, so no fill figure and no room
  const nothing=!res.blocks.length;
  if(nothing){res.free=null;res.fill=null}
  // one unit crated to its own size: the crate is full by definition
  if(res.blocks.some(b=>b.g.main&&b.g.src==='est')){res.asCrated=true;res.spaces=[];res.free=null;res.fill=null}
  const equip=res.blocks.some(b=>b.g.main||b.g.k==='shell');
  // room = where something more could really stand: on the floor first, then on a flat rigid top. Never in or on
  // equipment, never in a bundle (the air above it is just air), never when a line has no size. A slot under 25 cm
  // wide or 20 cm high is not room.
  res.room=(res.complete&&!nothing&&!equip&&!res.bundle?res.spaces.filter(s=>s.usable&&Math.min(s.sx,s.sz)>=0.25&&s.sy>=0.2&&s.vol>=0.05):[])
    .sort((a,b)=>(b.floor-a.floor)||(b.vol-a.vol));
  const guess=g=>g.k==='bulk'||g.src==='est'||g.lsrc==='est'||g.hsrc==='est'||g.tsrc==='nominal';
  res.reliable=res.complete&&!nothing&&!res.snug&&!res.blocks.some(b=>b.kind!=='case'&&guess(b.g));
  // Left-over pipes and steel sections are only a real misfit when they cannot fit by volume, or one piece is bigger
  // than the package. Otherwise the bundle is simply tight: round pipes sit in the gaps between pipes and steel
  // sections sit inside each other, which a box-by-box stacking cannot show. (Sections count at 60 % of their box,
  // round pieces at 91 %.) Rigid boxes that are left over are a misfit and are called one.
  let need=0,tooBig=false;
  for(const r of order.concat(bulk)){const k=r.g.k==='beam'?0.6:r.g.k==='tube'?0.91:1;need+=pieceVolume(r.g)*r.n*k;
    if(r.g.k!=='bulk'&&!r.ors.some(o=>o.d[0]<=L+EPS&&o.d[1]<=H+EPS&&o.d[2]<=W+EPS))tooBig=true}
  res.need=need;res.impossible=tooBig||need>res.box.vol*1.02;
  const kinds=new Map();for(const r of order)kinds.set(r.line,r.g.k);
  res.tight=res.unplaced.length>0&&!res.impossible&&res.unplaced.every(u=>res.bundle||kinds.get(u.line)==='tube'||kinds.get(u.line)==='beam');
  return res}

/* centre of every piece of a block, for drawing: [[x,y,z]…] (capped) */
function pieces(blk,cap){
  const out=[],d=blk.o,max=cap||4000;
  for(let i=0;i<blk.n&&i<max;i++){const iz=i%blk.nz,ix=Math.floor(i/blk.nz)%blk.nx,iy=Math.floor(i/(blk.nz*blk.nx));
    out.push([blk.at[0]+(ix+.5)*d[0],blk.at[1]+(iy+.5)*d[1],blk.at[2]+(iz+.5)*d[2]])}
  return out}

/* how many identical pieces a box can hold at most (grid stacking, best single orientation) */
function capacity(box,g){
  let best=0;
  for(const o of orientations(g)){const d=o.d;const n=Math.floor((box.L+EPS)/d[0])*Math.floor((box.H+EPS)/d[1])*Math.floor((box.W+EPS)/d[2]);if(n>best)best=n}
  return best}

/* does a rigid case (l × w × h, kept upright; it may be turned round) fit into one of the empty boxes? -> space or null */
function roomFor(spaces,l,w,h){
  let best=null;
  for(const s of spaces||[]){
    if(h>s.sy+EPS)continue;
    if((l<=s.sx+EPS&&w<=s.sz+EPS)||(w<=s.sx+EPS&&l<=s.sz+EPS)){if(!best||vol(s)<vol(best))best=s}}
  return best}

/* put several rigid cases side by side on the floor of one empty box (upright, may be turned round; never one on
   another) -> indexes of the cases that fit */
function stow(space,cases){
  let spaces=[{x:0,y:0,z:0,sx:space.sx,sy:space.sy,sz:space.sz,base:FLOOR}];
  const order=cases.map((c,i)=>({i,c})).sort((a,b)=>b.c.L*b.c.W*b.c.H-a.c.L*a.c.W*a.c.H),inIdx=[],at=[];
  for(const {i,c} of order){
    const c1=choose(spaces,[{d:[c.L,c.H,c.W],axis:'x',stable:true},{d:[c.W,c.H,c.L],axis:'z',stable:true}],1,null,false);
    if(!c1)continue;
    const s=spaces[c1.si],d=c1.oi===0?[c.L,c.H,c.W]:[c.W,c.H,c.L];
    spaces=carve(spaces,{x:s.x,y:s.y,z:s.z,sx:d[0],sy:space.sy,sz:d[2]},null);
    inIdx.push(i);at.push({i,at:[space.x+s.x,space.y+s.y,space.z+s.z],size:d})}
  return {fit:inIdx,at}}

/* ── suggestions that come from room, not from history ────────────────────────────────────────────
   pkgs: [{idx, id, L, W, H, n, kg, cbm, pickup, sec, ptype, layout}]   (layout = layout() of its own contents)
   -> [{host, guests:[idx…], save (m³), pkgs, space, at:[…]}]
   "The contents of a small case go into the room left in another case." Suggested only when it is safe to say so:
     · the host is a real case or crate (not a bare unit, a bundle or a pallet) and every size in it is known for
       certain — typed on the sheet, a standard size or a saved size, nothing estimated (layout.reliable);
     · the room is on the FLOOR of the host — the guest stands on the floor, upright, beside what is there;
     · guest and host come from the same pick-up point and are the same category of goods (paint is not packed
       with pumps, instruments are not packed with steel);
     · weight stays sensible: no guest over a tonne, all guests together at most half the host's own weight
       (or 300 kg for a light host). */
const CONTAINER=/^(CASE|CRATE|BOX)S?$/i;
function nestPlan(pkgs,opt){
  opt=opt||{};const maxGuest=opt.maxGuest||2.6,maxKg=opt.maxKg||1000,out=[],taken=new Set();
  const floorRoom=p=>((p.layout&&p.layout.room)||[]).filter(s=>s.floor&&s.vol>=0.15);
  const hosts=pkgs.filter(p=>p.n===1&&CONTAINER.test(p.ptype||'')&&p.layout&&p.layout.reliable&&!p.layout.bent&&!p.layout.asCrated&&floorRoom(p).length);
  hosts.sort((a,b)=>b.cbm-a.cbm);
  const hostSet=new Set(hosts.map(h=>h.idx));
  for(const h of hosts){
    if(taken.has(h.idx))continue;
    let budget=Math.max(300,0.5*(+h.kg||0));
    for(const s of floorRoom(h).slice(0,4)){
      const cand=pkgs.filter(g=>g.idx!==h.idx&&g.n===1&&CONTAINER.test(g.ptype||'')&&!taken.has(g.idx)&&!hostSet.has(g.idx)&&g.cbm<=maxGuest&&g.cbm<h.cbm
        &&(g.pickup||'')===(h.pickup||'')&&(g.sec||'')!==''&&(g.sec||'')===(h.sec||'')&&!(opt.keep&&opt.keep(g))
        &&(+g.kg||0)<=Math.min(maxKg,budget)
        &&g.H<=s.sy+EPS&&Math.min(g.L,g.W)<=Math.min(s.sx,s.sz)+EPS&&Math.max(g.L,g.W)<=Math.max(s.sx,s.sz)+EPS);
      if(!cand.length)continue;
      const r=stow(s,cand);if(!r.fit.length)continue;
      const guests=[];for(const i of r.fit){const g=cand[i];if((+g.kg||0)<=budget){guests.push(g);budget-=(+g.kg||0)}}
      if(!guests.length)continue;
      r.at=r.at.filter(a=>guests.includes(cand[a.i]));
      guests.forEach(g=>taken.add(g.idx));
      out.push({host:h.idx,guests:guests.map(g=>g.idx),save:guests.reduce((a,g)=>a+g.cbm,0),pkgs:guests.length,where:'on the floor',
                space:{sx:s.sx,sy:s.sy,sz:s.sz},at:r.at.map(a=>({idx:cand[a.i].idx,at:a.at,size:a.size}))})}}
  out.sort((a,b)=>b.save-a.save);
  return out}

/* may a whole case (or, with `loose`, loose items) be packed into this package? '' = yes, otherwise the reason in plain
   words. p: {id, ptype, desc}, lay = layout() of its contents */
function hostBar(p,lay,loose){
  const what=String((p&&p.desc)||'').trim().slice(0,40);
  if(lay&&lay.bent)return (p.id||'It')+' is a frame of bent tubes — nothing else is packed into it';
  if(lay&&(lay.asCrated||lay.blocks.some(b=>b.g&&b.g.main)))return (p.id||'It')+' is one piece of equipment'+(what?' ('+what+')':'')+' — nothing is packed inside it or on it';
  if(lay&&lay.blocks.some(b=>b.g&&b.g.k==='shell'))return (p.id||'It')+' is a hollow shell'+(what?' ('+what+')':'')+' — a case inside would rest on the shell and damage it';
  // nothing listed inside (or the item lines were not saved): the room in it is not known, for a case or for loose items
  if(lay&&!lay.blocks.length&&!(lay.unknown||[]).length&&!lay.bent)return (p.id||'It')+': the list does not say what is inside it, so the room in it is not known';
  if(loose)return '';                                              // loose items may join a bundle or a bare package
  if(lay&&lay.bundle)return (p.id||'It')+' is a bundle of long pieces, not a case — nothing can be put into it';
  if(!String((p&&p.ptype)||'').trim())return (p.id||'It')+': this list does not say whether it is a case, a crate or a bundle — nothing is put into it here';
  if(!CONTAINER.test(String((p&&p.ptype)||''))&&String((p&&p.ptype)||'').toUpperCase()!=='PALLET')
    return (p.id||'It')+' is shipped bare ('+String((p&&p.ptype)||'package').toLowerCase()+'), not in a case — there is nothing to put things into';
  return ''}

return {fragile,shapeOf,layout,orientations,pieceVolume,pieces,capacity,roomFor,stow,nestPlan,hostBar,load,topOf,mayRest,carve,cavitySide,bentBundle};
});
