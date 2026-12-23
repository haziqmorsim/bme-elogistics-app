/* BoilerMech V1C·12 — packing_shapes.js: every item in the 3D packing view drawn as what it is.

   The packing list says what an item is ("STEAM DRUM", "ID FAN … (BELT-DRIVEN)", "BOILER CONTROL PANEL", "2'' BOILER TUBE",
   "REFCAST 1500M X 25KGS") and, for most items, how big it is. This file turns the name into a shape:

     equipment crated on its own   steam / water drum · tank · chimney section · chimney platform · chimney base ring ·
                                   centrifugal fan (direct or belt drive) · axial fan · control panel · air dryer ·
                                   air compressor · pump · motor · hopper · chute · duct (square or round) · transition ·
                                   3-way duct · round duct elbow · expansion joint · damper · flap valve · valve ·
                                   vibrating grate · steel structure · screw conveyor · trough conveyor · cyclone · door ·
                                   ladder · header · casing panel · pipe bundle · machine
     items with a size             tube / pipe (hollow) · rolled shell · I / C / L section · plate · brick · insulation slab
                                   and bale · bag · tin · pail · loose small parts (bolts, flanges, fittings … on a heap)

   The size never changes with the shape: every shape is built inside the box the fit engine gives the piece
   (packing_fit.js), so what is drawn still takes exactly the room it takes in the package.

   BMPackShapes.form(desc, g)                      -> the shape for an item line ('fan', 'drum', 'pipe' …)
   BMPackShapes.label(form)                        -> the words for it ("centrifugal fan")
   BMPackShapes.draw(builder, blk, centre, colour, {form, desc, n})   one piece of a layout block
   BMPackShapes.crate(frame, skin, L, W, H, kind)  the packaging around a package: 'CRATE' / 'CASE' / 'PALLET' / other
   Needs bm3d.js (BM3D.geo, BM3D.Builder). */
(function(){
'use strict';
const PI=Math.PI,TAU=PI*2;
let G=null;const cache=new Map();
const geo=()=>{if(!G)G=window.BM3D.geo;return G};
function memo(k,make){let g=cache.get(k);if(!g){g=make();cache.set(k,g);if(cache.size>900)cache.delete(cache.keys().next().value)}return g}
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));

/* ───── colours ───── */
function rgb(c){c=String(c||'#8899aa').replace('#','');if(c.length===3)c=c.split('').map(x=>x+x).join('');const n=parseInt(c,16)||0;return [(n>>16)&255,(n>>8)&255,n&255]}
function hex(a){return '#'+a.map(v=>clamp(Math.round(v),0,255).toString(16).padStart(2,'0')).join('')}
function mix(a,b,t){const x=rgb(a),y=rgb(b);return hex(x.map((v,i)=>v+(y[i]-v)*t))}
const shade=(c,k)=>k<0?mix(c,'#000000',-k):mix(c,'#ffffff',k);
const C={steel:'#8e979f',dark:'#30363d',black:'#1d2126',galv:'#b8c0c8',wood:'#b78b57',woodD:'#8f6a3f',glass:'#14212e',red:'#e0402e',green:'#35d07f',amber:'#ffb11f',white:'#eef2f6',yellow:'#f1c232',rust:'#8a4b2a',copper:'#b8733f'};

/* ───── custom geometry ───── */
// rectangular frustum along y, bottom w0×d0, top w1×d1, centred; caps optional
function frustum(w0,d0,w1,d1,h,caps){const P=[],N=[],I=[],y0=-h/2,y1=h/2;
  const B=[[-w0/2,y0,-d0/2],[w0/2,y0,-d0/2],[w0/2,y0,d0/2],[-w0/2,y0,d0/2]],T=[[-w1/2,y1,-d1/2],[w1/2,y1,-d1/2],[w1/2,y1,d1/2],[-w1/2,y1,d1/2]];
  const quad=(a,b,c,d)=>{const u=[b[0]-a[0],b[1]-a[1],b[2]-a[2]],v=[d[0]-a[0],d[1]-a[1],d[2]-a[2]];let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];const l=Math.hypot(...n)||1;n=n.map(x=>x/l);
    const s=P.length/3;for(const p of [a,b,c,d]){P.push(p[0],p[1],p[2]);N.push(n[0],n[1],n[2])}I.push(s,s+1,s+2,s,s+2,s+3)};
  for(let i=0;i<4;i++){const j=(i+1)%4;quad(B[j],B[i],T[i],T[j])}
  if(caps){quad(T[0],T[3],T[2],T[1]);quad(B[0],B[1],B[2],B[3])}
  return geo().raw(P,N,I)}
// rounded box (superellipsoid) with semi-axes a, b, c — a filled sack, a cushion
function rbox(a,b,c,e,nu,nv){nu=nu||8;nv=nv||16;const P=[],N=[],I=[];const f=(w,m)=>Math.sign(w)*Math.pow(Math.abs(w),m);
  for(let i=0;i<=nu;i++){const u=-PI/2+PI*i/nu,cu=Math.cos(u),su=Math.sin(u);
    for(let j=0;j<=nv;j++){const v=-PI+TAU*j/nv,cv=Math.cos(v),sv=Math.sin(v);
      P.push(a*f(cu,e)*f(cv,e),b*f(su,e),c*f(cu,e)*f(sv,e));
      let nx=f(cu,2-e)*f(cv,2-e)/a,ny=f(su,2-e)/b,nz=f(cu,2-e)*f(sv,2-e)/c;const l=Math.hypot(nx,ny,nz)||1;N.push(nx/l,ny/l,nz/l)}}
  for(let i=0;i<nu;i++)for(let j=0;j<nv;j++){const a0=i*(nv+1)+j,b0=a0+nv+1;I.push(a0,b0,a0+1,b0,b0+1,a0+1)}
  return geo().raw(P,N,I)}
// the upper half of it on a flat bottom — a heap
function rdome(e,nu,nv){nu=nu||6;nv=nv||16;const P=[],N=[],I=[];const f=(w,m)=>Math.sign(w)*Math.pow(Math.abs(w),m);
  for(let i=0;i<=nu;i++){const u=PI/2*i/nu,cu=Math.cos(u),su=Math.sin(u);
    for(let j=0;j<=nv;j++){const v=-PI+TAU*j/nv,cv=Math.cos(v),sv=Math.sin(v);P.push(f(cu,e)*f(cv,e),f(su,e),f(cu,e)*f(sv,e));
      let nx=f(cu,2-e)*f(cv,2-e),ny=f(su,2-e),nz=f(cu,2-e)*f(sv,2-e);const l=Math.hypot(nx,ny,nz)||1;N.push(nx/l,ny/l,nz/l)}}
  for(let i=0;i<nu;i++)for(let j=0;j<nv;j++){const a0=i*(nv+1)+j,b0=a0+nv+1;I.push(a0,b0,a0+1,b0,b0+1,a0+1)}
  const c0=P.length/3;P.push(0,0,0);N.push(0,-1,0);for(let j=0;j<nv;j++)I.push(c0,j,j+1);
  return geo().raw(P,N,I)}
// flat-shaded triangles from a list of [a,b,c] points (normals follow the winding)
function tris(list){const P=[],N=[];for(const [a,b,c] of list){const u=[b[0]-a[0],b[1]-a[1],b[2]-a[2]],v=[c[0]-a[0],c[1]-a[1],c[2]-a[2]];
    let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];const l=Math.hypot(...n)||1;n=n.map(x=>x/l);for(const p of [a,b,c]){P.push(p[0],p[1],p[2]);N.push(n[0],n[1],n[2])}}
  return geo().raw(P,N,null)}
// screw flight: a helicoid along x from -len/2 to len/2
function helicoid(ri,ro,len,turns,seg){const T=[];const n=Math.max(8,Math.round(turns*seg));const pt=(k,r)=>{const t=k/n,a=t*turns*TAU;return [-len/2+t*len,Math.cos(a)*r,Math.sin(a)*r]};
  for(let k=0;k<n;k++){const a=pt(k,ri),b=pt(k,ro),c=pt(k+1,ro),d=pt(k+1,ri);T.push([a,b,c],[a,c,d])}return tris(T)}

/* ───── a piece in its own frame: x along its length, y up from its bottom, z across ───── */
function Fr(b,c,ext,axis){const flip=axis==='z'||(axis!=='x'&&ext[2]>ext[0]*1.0001);
  this.b=b;this.flip=flip;this.L=flip?ext[2]:ext[0];this.W=flip?ext[0]:ext[2];this.H=ext[1];
  this.ox=c[0];this.oy=c[1]-ext[1]/2;this.oz=c[2];this.th=flip?-PI/2:0}
Fr.prototype={
  w(x,y,z){return this.flip?[this.ox-z,this.oy+y,this.oz+x]:[this.ox+x,this.oy+y,this.oz+z]},
  put(g,x,y,z,col,o){o=o||{};const p=this.w(x,y,z);this.b.part(g,{x:p[0],y:p[1],z:p[2],rx:o.rx||0,ry:(o.ry||0)+this.th,rz:o.rz||0,sx:o.sx||1,sy:o.sy||1,sz:o.sz||1,c:col,e:o.e||0});return this},
  // a box centred at x,y,z
  box(x,y,z,sx,sy,sz,col,o){if(!(sx>1e-5&&sy>1e-5&&sz>1e-5))return this;return this.put(memo('ub',()=>geo().box(1,1,1)),x,y,z,col,Object.assign({},o,{sx,sy,sz}))},
  // a box standing on y
  boxB(x,y,z,sx,sy,sz,col,o){return this.box(x,y+sy/2,z,sx,sy,sz,col,o)},
  // a cylinder along 'x' | 'y' | 'z' (o.r2 = radius at the +end, o.top/o.bottom false = open, o.seg)
  cyl(ax,x,y,z,r,len,col,o){o=o||{};if(!(r>1e-5&&len>1e-5))return this;const seg=o.seg||18,k=o.r2==null?1:o.r2/r;
    const g=memo('c'+seg+(o.top===false?'t':'')+(o.bottom===false?'b':'')+(o.flat?'f':'')+k.toFixed(3),()=>geo().cyl(k,1,1,seg,{center:true,top:o.top,bottom:o.bottom,flat:o.flat}));
    const q=Object.assign({},o,{sx:r,sy:len,sz:r});if(ax==='x')q.rz=-PI/2;else if(ax==='z')q.rx=PI/2;return this.put(g,x,y,z,col,q)},
  // a flat ring facing along the axis
  ring(ax,x,y,z,ri,ro,col,o){o=o||{};const seg=o.seg||28;const g=memo('r'+seg+(ri/ro).toFixed(3),()=>geo().ring(ri/ro,1,seg));
    const q=Object.assign({},o,{sx:ro,sy:1,sz:ro});if(ax==='x')q.rz=-PI/2;else if(ax==='z')q.rx=PI/2;return this.put(g,x,y,z,col,q)},
  // a flange: a ring with thickness t
  flange(ax,x,y,z,ri,ro,t,col,o){o=o||{};const d=ax==='x'?[1,0,0]:ax==='z'?[0,0,1]:[0,1,0],s=o.seg||28;
    this.cyl(ax,x,y,z,ro,t,col,{seg:s,top:false,bottom:false});this.cyl(ax,x,y,z,ri,t,col,{seg:s,top:false,bottom:false});
    this.ring(ax,x+d[0]*t/2,y+d[1]*t/2,z+d[2]*t/2,ri,ro,col,{seg:s});return this.ring(ax,x-d[0]*t/2,y-d[1]*t/2,z-d[2]*t/2,ri,ro,col,{seg:s})},
  ell(x,y,z,a,b,c,col,o){return this.put(memo('sp',()=>geo().sphere(1,20,14)),x,y,z,col,Object.assign({},o,{sx:a,sy:b,sz:c}))},
  // a round bar along a path of local points
  path(pts,r,col,radial,e){const w=pts.map(p=>this.w(p[0],p[1],p[2]));this.b.add(geo().tube(w,r,radial||8),null,col,e||0);return this},
  // a flat four-corner plate from local points
  quad(a,b,c,d,col,e){const W=[a,b,c,d].map(p=>this.w(p[0],p[1],p[2]));this.b.add(tris([[W[0],W[1],W[2]],[W[0],W[2],W[3]]]),null,col,e||0);return this},
  // a member between two local points (square section s)
  bar(p,q,s,col){const dx=q[0]-p[0],dy=q[1]-p[1],dz=q[2]-p[2],l=Math.hypot(dx,dy,dz);if(l<1e-4)return this;
    // rotate a box whose length is along y: tilt about z (towards x), then turn about y
    const h=Math.hypot(dx,dz);const rz=-Math.atan2(h,dy),ry=Math.atan2(-dz,dx);
    return this.put(memo('ub',()=>geo().box(1,1,1)),(p[0]+q[0])/2,(p[1]+q[1])/2,(p[2]+q[2])/2,col,{sx:s,sy:l,sz:s,rz,ry})}};
// a frame of four bars around a rectangle (w along x, d along z) at height y, bar section s
function frameXZ(f,x,y,z,w,d,s,t,col){f.box(x,y,z-d/2,w+s,t,s,col);f.box(x,y,z+d/2,w+s,t,s,col);f.box(x-w/2,y,z,s,t,d,col);f.box(x+w/2,y,z,s,t,d,col)}
// a frame of four bars around a rectangle in the y-z plane at x (h up, d across), section s, thickness t along x
function frameYZ(f,x,y,z,h,d,s,t,col){f.box(x,y-h/2,z,t,s,d+s,col);f.box(x,y+h/2,z,t,s,d+s,col);f.box(x,y,z-d/2,t,h,s,col);f.box(x,y,z+d/2,t,h,s,col)}
// small pseudo-random numbers that are the same every time for the same item
function rng(seed){let s=(seed>>>0)||1;return ()=>{s^=s<<13;s>>>=0;s^=s>>17;s^=s<<5;s>>>=0;return s/4294967296}}
const hash=t=>{let h=2166136261;for(const ch of String(t))h=Math.imul(h^ch.charCodeAt(0),16777619);return h>>>0};

/* ───── what an item is, from its name ───── */
const RULES=[
  ['platform',/PLATFORM/],
  ['basering',/BASE\s*RING/],
  ['ladder',/\bLADDER\b/],
  ['cabinet',/CONTROL\s*PANEL|PANEL\s*BOARD|\bMCC\b|SWITCH\s*BOARD|DISTRIBUTION\s*BOARD|\bDB\s*BOX|STARTER|\bVSD\b|INVERTER|ELECTRIC(?:AL)?\s*PANEL|CONTROL\s*BOX|\bPLC\b/],
  ['dryer',/\bDRYER\b/],
  ['compressor',/COMPRESSOR/],
  ['fanAxial',/\bFAN\b.*\b(?:AXV|AXIAL)|\b(?:AXV|AXIAL)\b.*\bFAN\b/],
  ['fan',/\bFANS?\b|\bBLOWER\b/],
  ['drum',/\b(?:STEAM|WATER|MUD|UPPER|LOWER|BOILER)\s+DRUM\b/],
  ['tank',/\bTANK\b|DEAERATOR|RECEIVER|\bVESSEL\b|SILENCER|ACCUMULATOR/],
  ['chimney',/CHIMNEY|\bSTACK\b/],
  ['pump',/\bPUMPS?\b/],
  ['motor',/^\s*(?:ELECTRIC\s+)?MOTORS?\b|GEAR\s*BOX|GEARED\s*MOTOR|GEAR\s*MOTOR/],
  ['hopper',/HOPPER(?!.*CONVEYOR)/],
  ['chute',/\bCHUTE\b/],
  ['bellows',/EXPANSION\s*JOINT|BELLOWS|COMPENSATOR/],
  ['elbow',/\bDUCT\b.*\b(?:ELBOW|BEND)\b|\b(?:ELBOW|BEND)\b.*\bDIA\b/],
  ['duct3',/\bDUCT\b.*(?:3-WAY|3 WAY|THREE\s*WAY|\bTEE\b|Y-PIECE|BIFURCAT)/],
  ['transition',/TRANSITION|(?:DUCT|GAS|AIR)\s*ADAPT[OE]R|ADAPT[OE]R|\bREDUCER\b.*\bDUCT\b/],
  ['damper',/\bDAMPER\b|\bLOUV(?:RE|ER)\b/],
  ['flapValve',/FLAP\s*VALVE|\bDFV\d|ROTARY\s*VALVE|AIR\s*LOCK|AIRLOCK/],
  ['screw',/SCREW\s*CONVEYOR|\bAUGER\b/],
  ['trough',/CONVEYOR|\bTROUGH\b/],
  ['grate',/VIBRATING\s*GRATE|\bGRATE\b(?!\s*ASH)|\bVG\b(?!\s*STRUCTURE)/],
  ['door',/\bDOOR\b/],
  ['structure',/STRUCTURE|\bFRAME\b|STEEL\s*WORK|STEELWORK|BRACING|\bSUPPORT\b|\bGANTRY\b|\bSKID\b/],
  ['cyclone',/CYCLONE|DUST\s*COLLECTOR(?!\s*CONE)|SEPARATOR|VORSEP|SCRUBBER/],
  ['duct',/\bDUCT/],
  ['header',/\bHEADERS?\b|MANIFOLD/],
  ['valve',/\bVALVES?\b/],
  ['burner',/\bBURNER\b/],
  ['panel',/\bPANEL\b|\bCASING\b|\bWALL\b/],
  ['pipes',/\bPIPES?\b|\bTUBES?\b/]];
// shapes for one piece with a size (anything that is not a unit crated on its own)
function form(desc,g){
  const u=String(desc||'').toUpperCase();g=g||{};const k=g.k;
  if(k==='beam')return 'beam';
  if(k==='bulk')return 'bulk';
  if(k==='case')return 'case';
  if(g.main){for(const [f,re] of RULES)if(re.test(u)){if(f==='trough'&&/HOPPER/.test(u)&&!/CONVEYOR/.test(u))continue;return f}
    if(k==='shell')return 'chimney';if(k==='tube')return /\bTANK\b/.test(u)?'tank':'drum';return 'machine'}
  if(k==='shell')return 'shell';
  if(k==='tube'){const w=String(g.what||'');if(/pail/.test(w))return 'pail';if(/tin/.test(w))return 'tin';if(g.stand)return 'tin';return 'pipe'}
  if(k==='box'){const w=String(g.what||'');
    if(g.soft||/bag/.test(w))return 'bag';
    if(/bale/.test(w))return 'bale';
    if(/slab|insulation/.test(w))return 'slab';
    if(/block/.test(w)||/BRICK|\bTILE\b|\bBLOCK\b/.test(u))return 'brick';
    const t=Math.min(g.a||1,g.b||1,g.c||1);if(t<=.03||/\bPLATE\b|\bSHEET\b|CHEQUER|EXPANDED\s*METAL/.test(u))return 'plate';
    if(/CARTON|\bBOX\b/.test(u))return 'carton';
    return 'block'}
  return 'block'}
const LABEL={drum:'pressure drum',tank:'tank',chimney:'chimney section',platform:'chimney platform',basering:'chimney base ring',fan:'centrifugal fan',fanAxial:'axial fan',
  cabinet:'control panel',dryer:'air dryer',compressor:'air compressor',pump:'pump set',motor:'motor / gearbox',hopper:'hopper',chute:'chute',duct:'duct',transition:'duct transition',
  duct3:'3-way duct',elbow:'duct elbow',bellows:'duct with expansion joint',damper:'damper',flapValve:'flap valve',valve:'valve',grate:'vibrating grate',structure:'steel structure',
  screw:'screw conveyor',trough:'trough conveyor',cyclone:'cyclone',door:'door with frame',ladder:'ladder',header:'header',burner:'burner',panel:'casing panel',pipes:'pipe bundle',
  machine:'equipment',pipe:'tube / pipe',shell:'rolled shell',beam:'steel section',plate:'plate',brick:'brick',slab:'insulation slab',bale:'bale of slabs',bag:'bag',tin:'tin',pail:'pail',
  bulk:'loose small parts',case:'whole case',carton:'carton',block:'piece'};

/* ───── equipment ───── */
function vessel(f,P,legs){const c=P.col,dk=shade(c,-.32),dk2=shade(c,-.55),lt=shade(c,.2),L=f.L,H=f.H,W=f.W;
  const nz=Math.min(.24,Math.min(H,W)*.12),R=Math.min((H-nz)/2*.94,W/2*.86),yc=H-R-nz-.01,h=R*.5,Ls=Math.max(.1,L-2*h-.05);
  f.cyl('x',0,yc,0,R,Ls,c,{seg:44});f.ell(Ls/2,yc,0,h,R,R,c);f.ell(-Ls/2,yc,0,h,R,R,c);
  for(const x of [-Ls/2,Ls/2])f.cyl('x',x,yc,0,R*1.005,.025,dk,{seg:44,top:false,bottom:false});
  const ns=Math.max(0,Math.floor(Ls/2.2));for(let i=1;i<=ns;i++)f.cyl('x',-Ls/2+Ls*i/(ns+1),yc,0,R*1.004,.016,dk,{seg:44,top:false,bottom:false});
  // manhole and its davit on one head
  f.cyl('x',Ls/2+h*.72,yc,0,R*.2,h*.5,dk,{seg:20});f.cyl('x',Ls/2+h*.98,yc,0,R*.24,.05,dk2,{seg:20});f.box(Ls/2+h*.86,yc+R*.36,0,.04,R*.42,.04,dk2);
  // nozzles with flanges along the top, a level gauge connection on the side
  const nn=clamp(Math.round(Ls/1.1),2,7);for(let i=0;i<nn;i++){const x=-Ls/2+Ls*(i+.5)/nn,rn=R*(i%3===1?.11:.075);
    f.cyl('y',x,yc+R*.96+nz*.45,0,rn,nz*.9,lt,{seg:14});f.cyl('y',x,yc+R*.96+nz*.92,0,rn*1.9,nz*.12,dk,{seg:18})}
  const sz=Math.min(.14,W/2-R*.96-.02);if(sz>.04){f.cyl('z',-Ls*.2,yc,R*.96+sz*.45,R*.06,sz*.9,lt,{seg:12});f.cyl('z',-Ls*.2,yc,R*.96+sz*.9,R*.12,sz*.15,dk,{seg:14})}
  for(const x of [-Ls*.38,Ls*.38])f.box(x,yc+R+nz*.35,0,.22,nz*.7,.045,dk);
  const sh=yc-R*.55;if(sh>.04)for(const x of [-Ls*.3,Ls*.3]){
    if(legs){for(const s of [-1,1])f.boxB(x,0,s*R*.55,.12,yc-R*.7,.12,dk2)}
    else{f.boxB(x,0,0,.26,.045,R*1.72,dk2);f.boxB(x,0,0,.028,sh,R*1.5,dk);f.boxB(x,0,0,.13,sh*.94,.028,dk)}}}
function drum(f,P){vessel(f,P,false)}
function tank(f,P){vessel(f,P,true)}

function chimney(f,P){const c=P.col,dk=shade(c,-.38),inn=shade(c,-.55),L=f.L,H=f.H,W=f.W;
  const fl=Math.min(.09,Math.min(H,W)*.05),R=Math.min(H,W)/2-fl-.005,yc=H/2,t=clamp((P.g&&P.g.t)||.008,.006,.03),ft=.03,len=Math.max(.05,L-ft*2);
  f.cyl('x',0,yc,0,R,len,c,{seg:48,top:false,bottom:false});f.cyl('x',0,yc,0,R-t*1.6,len,inn,{seg:48,top:false,bottom:false});
  for(const s of [-1,1])f.flange('x',s*(len/2+ft/2),yc,0,R-t*1.6,R+fl,ft,dk,{seg:48});
  const nr=Math.max(0,Math.floor(len/1.6));for(let i=1;i<=nr;i++)f.flange('x',-len/2+len*i/(nr+1),yc,0,R,R+fl*.5,.05,dk,{seg:48});
  f.box(0,yc+R*Math.cos(.55),R*Math.sin(.55),len,.014,.014,dk);
  for(const x of [-len*.32,len*.32])f.box(x,yc+R+.04,0,.2,.1,.045,dk)}

function platform(f,P){const c=P.col,dk=shade(c,-.35),rail=shade(c,.12),L=f.L,W=f.W,H=f.H,d=String(P.desc||'');
  const m=/(\d{2,3})\s*(?:⁰|°|º|O\b|DEG)/.exec(d);let A=m?Math.min(360,+m[1]):360;if(A<30)A=360;
  // a full ring in a long, low crate ships as two halves on top of each other
  let seg=A,layers=1;if(A>=359&&Math.max(L,W)/Math.min(L,W)>1.3){seg=180;layers=2}
  for(let k=0;k<layers;k++)sector(f,seg,k*H/layers,H/layers,L,W,c,dk,rail)}
function sector(f,A,y0,Hl,L,W,c,dk,rail){const full=A>=359,a0=-A/2*PI/180,a1=A/2*PI/180,k=.52,steps=Math.max(8,Math.round(A/7));
  // the sector of outer radius 1 and inner radius k, its bounds, then scaled into L × W
  const pts=[];for(let i=0;i<=steps;i++){const a=a0+(a1-a0)*i/steps;pts.push([Math.sin(a),Math.cos(a)])}
  const inner=[];for(let i=steps;i>=0;i--){const a=a0+(a1-a0)*i/steps;inner.push([Math.sin(a)*k,Math.cos(a)*k])}
  const all=full?pts:pts.concat(inner);let x0=Infinity,x1=-Infinity,z0=Infinity,z1=-Infinity;for(const p of all){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);z0=Math.min(z0,p[1]);z1=Math.max(z1,p[1])}
  if(full){x0=z0=-1;x1=z1=1}
  const s=Math.min(L*.98/(x1-x0),W*.98/(z1-z0)),cx=-(x0+x1)/2*s,cz=-(z0+z1)/2*s,Ro=s,Ri=s*k;
  const at=(a,r)=>[cx+Math.sin(a)*r,cz+Math.cos(a)*r];
  const deckY=y0+Math.min(.18,Hl*.32),dt=Math.min(.05,Hl*.12);
  if(full){f.cyl('y',cx,deckY+dt/2,cz,Ro,dt,c,{seg:56,top:false,bottom:false});f.cyl('y',cx,deckY+dt/2,cz,Ri,dt,c,{seg:56,top:false,bottom:false});
    f.ring('y',cx,deckY+dt,cz,Ri,Ro,c,{seg:56});f.ring('y',cx,deckY,cz,Ri,Ro,c,{seg:56})}
  else{const poly=pts.concat(inner).map(p=>[p[0]*s+cx,p[1]*s+cz]);f.put(geo().extrude(poly,dt,{axis:'y'}),0,deckY,0,c)}
  // grating bars, toe plate, posts and rails (left off when the halves are stacked low), brackets underneath
  const nb=Math.max(6,Math.round((a1-a0)*(Ro+Ri)/2/.16));for(let i=0;i<=nb;i++){const a=a0+(a1-a0)*i/nb;if(full&&i===nb)break;const p=at(a,(Ro+Ri)/2);
    f.box(p[0],deckY+dt+.006,p[1],.016,.012,(Ro-Ri)*.96,dk,{ry:a})}
  const toe=[];for(let i=0;i<=steps;i++){const a=a0+(a1-a0)*i/steps,p=at(a,Ro*.99);toe.push([p[0],deckY+dt+.04,p[1]])}
  f.path(toe,Math.min(.04,Hl*.1),dk,4);
  const room=Hl-(deckY-y0)-dt-.04,hp=Math.min(1.0,room),np=Math.max(2,Math.round((a1-a0)*Ro/.9));
  if(hp>.45){const top=[],mid=[];for(let i=0;i<=steps;i++){const a=a0+(a1-a0)*i/steps,p=at(a,Ro*.97);top.push([p[0],deckY+dt+hp,p[1]]);mid.push([p[0],deckY+dt+hp*.5,p[1]])}
    f.path(top,.024,rail,8);f.path(mid,.018,rail,6)}
  for(let i=0;i<=np;i++){if(full&&i===np)break;const a=a0+(a1-a0)*i/np,p=at(a,Ro*.97),ph=hp>.45?hp:Math.min(.08,Math.max(.02,room));f.cyl('y',p[0],deckY+dt+ph/2,p[1],.022,ph,rail,{seg:8});
    const q=at(a,(Ro+Ri)/2);f.box(q[0],(y0+deckY)/2,q[1],.06,deckY-y0,(Ro-Ri)*.8,dk,{ry:a})}}

function basering(f,P){const c=P.col,dk=shade(c,-.35),hole=C.black,L=f.L,W=f.W,H=f.H;
  const R=Math.min(L,W)/2*.98,Ri=R*.76,pt=.04,hs=Math.min(.55,Math.max(.1,H*.85-pt));
  f.flange('y',0,pt/2,0,Ri,R,pt,c,{seg:56});
  f.cyl('y',0,pt+hs/2,0,Ri,hs,c,{seg:56,top:false,bottom:false});f.cyl('y',0,pt+hs/2,0,Ri-.012,hs,shade(c,-.5),{seg:56,top:false,bottom:false});
  f.flange('y',0,pt+hs-.015,0,Ri-.012,Ri+.05,.03,dk,{seg:56});
  const ng=12,hg=Math.min(hs*.85,(R-Ri)*1.6);for(let i=0;i<ng;i++){const a=i/ng*TAU;
    f.put(geo().extrude([[Ri,0],[R*.97,0],[Ri,hg]],.02,{axis:'z'}),0,pt,0,dk,{ry:a});
    const b=a+PI/ng,r=(Ri+R)/2;f.cyl('y',Math.cos(b)*r,pt+.004,-Math.sin(b)*r,.028,.01,hole,{seg:10})}}

function fan(f,P){const c=P.col,dk=shade(c,-.35),dk2=shade(c,-.58),lt=shade(c,.16),L=f.L,W=f.W,H=f.H,belt=/BELT/.test(P.desc||'');
  const hb=clamp(H*.06,.08,.2),R=Math.min(W*.96/1.79,(H-hb-.03)/1.62),zc=-.105*R,yc=hb+.03+.894*R,ytop=Math.min(H,yc+R*1.35);
  const ps=.2*PI,span=TAU-ps,rr=a=>R*(.62+.38*(a-ps)/span);
  const out=[];for(let i=0;i<=44;i++){const a=ps+span*i/44,r=rr(a);out.push([zc+Math.cos(a)*r,yc+Math.sin(a)*r])}
  const sx=zc+Math.cos(ps)*rr(ps);out.push([zc+R,ytop],[sx,ytop]);
  const Wd=Math.min(R*.92,L*.34),inl=Math.min(R*.42,L*.12),xh0=-L/2+inl;
  // the scroll: the outline turned so the shaft runs along x
  f.put(geo().extrude(out.map(p=>[-p[0],p[1]]),Wd,{axis:'z'}),xh0,0,0,c,{ry:PI/2});
  // rim flanges on both side plates
  const rim=out.concat([out[0]]).map(p=>[0,p[1],p[0]]);for(const x of [xh0-.012,xh0+Wd+.012])f.path(rim.map(p=>[x,p[1],p[2]]),.018,dk,5);
  // outlet flange
  frameXZ(f,xh0+Wd/2,ytop-.025,(sx+zc+R)/2,Wd+.06,zc+R-sx+.06,.07,.05,dk);
  // inlet bell and the impeller behind it
  f.cyl('x',xh0-inl/2,yc,zc,R*.56,inl,lt,{r2:R*.43,top:false,bottom:false,seg:28});f.flange('x',xh0-inl+.015,yc,zc,R*.5,R*.63,.03,dk,{seg:28});
  f.cyl('x',xh0+.02,yc,zc,R*.42,.03,dk2,{seg:24});f.cyl('x',xh0+.04,yc,zc,R*.12,.06,C.galv,{seg:14});
  for(let i=0;i<10;i++){const a=i/10*TAU;f.box(xh0+.05,yc+Math.sin(a)*R*.3,zc+Math.cos(a)*R*.3,.05,R*.2,.012,shade(c,-.15),{rx:PI/2-a})}
  // access door, drain and name plate
  const ad=PI*1.12;f.box(xh0+Wd/2,yc+Math.sin(ad)*rr(ad)*1.01,zc+Math.cos(ad)*rr(ad)*1.01,Wd*.42,R*.24,.04,dk);
  f.box(xh0+Wd+.006,yc-R*.25,zc-R*.35,.01,R*.12,R*.2,C.galv);
  // shaft, bearings, drive
  const rs=Math.max(.035,R*.055),x1=xh0+Wd,room=L/2-x1;
  const xb1=x1+room*.14,xb2=x1+room*(belt?.62:.4);
  f.cyl('x',(x1+(belt?L/2-.05:xb2+.2))/2,yc,zc,rs,(belt?L/2-.05:xb2+.2)-x1,C.galv,{seg:12});
  for(const xb of [xb1,xb2]){f.boxB(xb,hb,zc,.2,Math.max(.05,yc-hb-rs*2.2),R*.5,dk2);f.box(xb,yc-rs*.3,zc,.16,rs*3,rs*4.2,C.dark);f.cyl('x',xb,yc,zc,rs*1.9,.18,C.dark,{seg:14})}
  const Rm=Math.min(R*.4,Math.max(.12,(yc-hb)*.9),W*.28);
  if(!belt){const xm0=xb2+.32,Lm=Math.max(.3,Math.min(L/2-.04-xm0,Rm*3.1));motor(f,xm0+Lm/2,hb,zc,Lm,Rm,yc-hb,c);
    f.box((xb2+xm0)/2+.06,yc,zc,.18,rs*4,rs*4,C.yellow)}
  else{const zm=zc+R*.95>W/2-Rm?-W/2+Rm+.02:zc+R*.95,zm2=Math.min(W/2-Rm-.02,Math.max(-W/2+Rm+.02,zm)),ym=hb+Rm+.02,xm=(x1+L/2)/2+.05,Lm=Math.min(room*.62,Rm*2.8);
    motor(f,xm,hb,zm2,Lm,Rm,Rm+.02,c);
    const xp=L/2-.09;
    f.cyl('x',xp,yc,zc,R*.22,.08,C.steel,{seg:20});f.cyl('x',xp,ym,zm2,Rm*.55,.08,C.steel,{seg:16});
    guard(f,xp-.07,.14,[[zc,yc,R*.22+.07],[zm2,ym,Rm*.55+.07]],C.yellow)}
  // base frame
  for(const z of [-W*.36,W*.36])f.boxB(0,0,z,L*.98,hb,.09,dk2);for(const x of [-L*.47,0,L*.47])f.boxB(x,0,0,.09,hb*.85,W*.72,dk2);
  f.box(xh0+Wd*.3,ytop-.14,zc+R*.75,.12,.12,.04,dk)}

// a belt guard: the outline round two pulleys (z, y, r) in the y-z plane, depth t along x from x0
function hull(pts){pts=pts.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]);const cr=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]);const lo=[],up=[];
  for(const p of pts){while(lo.length>=2&&cr(lo[lo.length-2],lo[lo.length-1],p)<=0)lo.pop();lo.push(p)}
  for(let i=pts.length-1;i>=0;i--){const p=pts[i];while(up.length>=2&&cr(up[up.length-2],up[up.length-1],p)<=0)up.pop();up.push(p)}
  return lo.slice(0,-1).concat(up.slice(0,-1))}
function guard(f,x0,t,circles,col){const pts=[];for(const [z,y,r] of circles)for(let i=0;i<20;i++){const a=i/20*TAU;pts.push([z+Math.cos(a)*r,y+Math.sin(a)*r])}
  f.put(geo().extrude(hull(pts).map(p=>[-p[0],p[1]]),t,{axis:'z'}),x0,0,0,col,{ry:PI/2})}
// a motor along 'x' (or 'z'), feet on y0, centred at x / z, length Lm, radius Rm, shaft height ya above y0; the shaft end is at -axis
function motor(f,x,y0,z,Lm,Rm,ya,c,ax){ax=ax||'x';const body=c&&/^#/.test(c)?mix(c,C.steel,.55):C.steel,dk=shade(body,-.45);
  const P=(u,w)=>ax==='x'?[x+u,z+w]:[x+w,z+u];
  const cy=(u,v,w,r,len,col,o)=>{const p=P(u,w);f.cyl(ax,p[0],v,p[1],r,len,col,o)};
  const bx=(u,v,w,su,sv,sw,col)=>{const p=P(u,w);if(ax==='x')f.boxB(p[0],v,p[1],su,sv,sw,col);else f.boxB(p[0],v,p[1],sw,sv,su,col)};
  const yc=y0+ya;cy(0,yc,0,Rm,Lm*.78,body,{seg:24});
  for(let i=0;i<7;i++)cy(-Lm*.33+Lm*.11*i,yc,0,Rm*1.06,.02,shade(body,-.15),{seg:24,top:false,bottom:false});
  cy(Lm*.43,yc,0,Rm*.94,Lm*.12,dk,{seg:24});cy(-Lm*.43,yc,0,Rm*.98,Lm*.06,shade(body,-.2),{seg:24});
  cy(-Lm*.5-.05,yc,0,Rm*.18,.12,C.galv,{seg:10});
  bx(0,yc+Rm*.82,0,Lm*.22,Rm*.42,Rm*.5,dk);
  for(const s of [-1,1])bx(s*Lm*.24,y0,0,Lm*.16,Math.max(.03,ya-Rm*.6),Rm*1.5,dk)}

function fanAxial(f,P){const c=P.col,dk=shade(c,-.35),dk2=shade(c,-.58),L=f.L,W=f.W,H=f.H;
  const hb=clamp(H*.05,.06,.15),R=Math.min(W,H-hb)/2*.9,yc=hb+R+.02,Lc=Math.min(L*.84,R*2.6);
  f.cyl('x',0,yc,0,R,Lc,c,{seg:40,top:false,bottom:false});f.cyl('x',0,yc,0,R*.985,Lc,dk2,{seg:40,top:false,bottom:false});
  for(const s of [-1,1])f.flange('x',s*Lc/2,yc,0,R*.98,R*1.12,.045,dk,{seg:40});
  f.cyl('x',-Lc*.08,yc,0,R*.36,Lc*.55,C.steel,{seg:22});f.ell(Lc*.2,yc,0,R*.2,R*.36,R*.36,C.steel);
  for(let i=0;i<4;i++){const a=i/4*TAU+PI/4;f.box(-Lc*.08,yc+Math.cos(a)*R*.68,Math.sin(a)*R*.68,.05,R*.62,.03,dk,{rx:a})}
  const xb=Lc*.3,rm=R*.66,hl=R*.27,hc=R*.17;f.cyl('x',xb,yc,0,R*.3,.12,dk,{seg:20});
  for(let i=0;i<9;i++){const a=i/9*TAU,er=[0,Math.cos(a),Math.sin(a)],et=[0,-Math.sin(a),Math.cos(a)],p=.6,ec=[Math.sin(p),et[1]*Math.cos(p),et[2]*Math.cos(p)];
    const cpt=[xb,yc+er[1]*rm,er[2]*rm],q=(sr,sc)=>[cpt[0]+ec[0]*hc*sc,cpt[1]+er[1]*hl*sr+ec[1]*hc*sc,cpt[2]+er[2]*hl*sr+ec[2]*hc*sc];
    f.quad(q(-1,-1),q(1,-1),q(1,1),q(-1,1),shade(c,.25))}
  for(const s of [-1,1])f.boxB(s*Lc*.3,0,0,.1,yc-R*.75,R*1.4,dk2);
  f.boxB(-Lc*.1,yc+R*.98,0,R*.3,R*.22,R*.3,C.dark)}

function cabinet(f,P){const c=P.col,dk=shade(c,-.4),L=f.L,W=f.W,H=f.H;
  const m=/\(\s*(\d)\s*UNITS?\s*\)|\b(\d)\s*UNITS?\b/.exec(P.desc||'');const n=clamp(m?+(m[1]||m[2]):1,1,4);
  const uw=L/n,dd=Math.max(W*.7,W-.16),hh=Math.max(H*.85,H-.1),zf=dd/2;
  for(let u=0;u<n;u++){const x=-L/2+uw*(u+.5),bw=uw*.98;
    f.boxB(x,0,0,bw*.98,.1,dd*.96,C.black);f.boxB(x,.1,0,bw,hh-.15,dd,c);f.boxB(x,hh-.05,0,bw*1.015,.05,dd*1.03,dk);
    const nd=bw>1.05?2:1,dw=bw/nd;
    for(let i=0;i<nd;i++){const dx=x-bw/2+dw*(i+.5);
      // door edges, handle, hinges, louvres
      f.box(dx-dw/2+.004,.1+(hh-.15)/2,zf+.004,.008,hh-.2,.006,dk);f.box(dx+dw/2-.004,.1+(hh-.15)/2,zf+.004,.008,hh-.2,.006,dk);
      const hx=i===0&&nd>1?dx+dw/2-.07:dx+dw/2-.07;f.box(hx,.1+(hh-.15)*.5,zf+.02,.03,.2,.035,C.galv);
      for(const hy of [.25,.75])f.cyl('y',dx-dw/2+.02,.1+(hh-.15)*hy,zf+.012,.012,.08,C.galv,{seg:8});
      for(let k=0;k<5;k++)f.box(dx,.14+k*.035,zf+.006,dw*.45,.012,.012,C.black)}
    // indicators and the operator screen on the first door
    const fx=x-bw/2+dw*.5,top=.1+(hh-.15),dh=hh-.15,sc=Math.min(1,dh/1.6);
    f.box(fx,top-dh*.18,zf+.008,Math.min(.32,dw*.55),.22*sc,.012,C.glass,{e:.35});f.box(fx,top-dh*.18,zf+.015,Math.min(.29,dw*.5),.19*sc,.002,'#2c6e8a',{e:.9});
    const lamps=[C.green,C.red,C.amber,C.white];for(let k=0;k<4;k++)f.cyl('z',fx-dw*.3+k*dw*.2,top-dh*.36,zf+.02,.024*sc,.03,lamps[k],{seg:12,e:1});
    for(let k=0;k<2;k++){f.cyl('z',fx-dw*.2+k*dw*.4,top-dh*.48,zf+.02,.03*sc,.035,C.black,{seg:12});f.box(fx-dw*.2+k*dw*.4,top-dh*.48,zf+.04,.012,.04*sc,.006,C.white)}
    f.cyl('z',fx+dw*.32,top-dh*.48,zf+.012,.05*sc,.012,C.yellow,{seg:16});f.cyl('z',fx+dw*.32,top-dh*.48,zf+.04,.035*sc,.05,C.red,{seg:16,e:.25});
    const eh=Math.min(.07,H-hh-.02);if(eh>.02)for(const s of [-1,1])f.path([[x+s*bw*.3-.05,hh,0],[x+s*bw*.3-.05,hh+eh,0],[x+s*bw*.3+.05,hh+eh,0],[x+s*bw*.3+.05,hh,0]],.012,C.galv,6)}}

function dryer(f,P){const c=P.col,dk=shade(c,-.4),L=f.L,W=f.W,H=f.H,bw=Math.min(L*.92,L-.12),bd=W*.86,bh=H*.82,zf=bd/2;
  for(const s of [-1,1])for(const t of [-1,1])f.boxB(s*bw*.42,0,t*bd*.4,.08,.05,.08,C.black);
  f.boxB(0,.05,0,bw,bh,bd,c);f.boxB(0,.05+bh-.03,0,bw*1.01,.03,bd*1.01,dk);
  for(let k=0;k<9;k++)f.box(-bw*.18,.05+bh*.35+k*bh*.055,zf+.006,bw*.5,.016,.012,C.black);
  f.box(bw*.27,.05+bh*.72,zf+.01,bw*.28,bh*.2,.014,C.glass);f.box(bw*.27,.05+bh*.75,zf+.019,bw*.16,bh*.05,.003,C.green,{e:1});
  for(let k=0;k<3;k++)f.cyl('z',bw*.18+k*bw*.09,.05+bh*.64,zf+.02,.018,.02,[C.green,C.amber,C.red][k],{seg:10,e:1});
  f.box(bw*.27,.05+bh*.45,zf+.01,.05,.08,.02,C.black);
  const ph=H-(.05+bh);for(const s of [-1,1]){const x=s*bw*.28,r=Math.min(.06,bd*.08);f.cyl('y',x,.05+bh+ph*.45,-bd*.2,r,ph*.9,C.galv,{seg:14});
    f.ell(x,.05+bh+ph*.55,-bd*.2,r*1.5,r*1.5,r*1.5,C.galv);f.box(x+r*1.4,.05+bh+ph*.65,-bd*.2,r*2.4,.02,.03,C.red)}
  f.cyl('x',bw/2+.025,.12,bd*.2,.015,.05,C.galv,{seg:8})}

function compressor(f,P){const c=P.col,dk=shade(c,-.4),L=f.L,W=f.W,H=f.H;
  const Rt=Math.min(W*.3,H*.24),Lt=L*.84,yt=.09+Rt,h=Rt*.5,Ls=Lt-2*h;
  f.cyl('x',0,yt,0,Rt,Ls,c,{seg:32});f.ell(Ls/2,yt,0,h,Rt,Rt,c);f.ell(-Ls/2,yt,0,h,Rt,Rt,c);
  for(const x of [-Ls*.36,Ls*.36])for(const s of [-1,1])f.boxB(x,0,s*Rt*.6,.09,.1+Rt*.3,.09,dk);
  const ydk=yt+Rt+.02;for(const x of [-Ls*.25,Ls*.25])f.boxB(x,yt+Rt*.6,0,.08,Rt*.42+.02,W*.5,dk);
  f.boxB(0,ydk,0,Lt*.72,.03,W*.66,dk);
  const y1=ydk+.03,hu=H-y1,ch=Math.min(hu*.4,.45),bx=-Lt*.15;
  f.boxB(bx,y1,0,Lt*.2,ch,W*.34,C.steel);
  for(const s of [-1,1]){const a=s*.5,cl=Math.min(hu*.5,.42),cx=bx+s*Lt*.05,cy=y1+ch+Math.cos(a)*cl/2,cz=0;
    for(let k=0;k<7;k++){const t=(k+.5)/7;f.cyl('y',cx-Math.sin(a)*cl*(t-.5),y1+ch+Math.cos(a)*cl*t,cz,Math.min(.12,W*.1),.018,C.steel,{seg:16,rz:a})}
    f.cyl('y',cx,cy,cz,Math.min(.08,W*.07),cl,shade(C.steel,-.2),{seg:14,rz:a});f.box(cx-Math.sin(a)*cl*.5,y1+ch+Math.cos(a)*cl+.03,cz,.18,.06,Math.min(.22,W*.2),C.dark,{rz:a})}
  const fw=Math.min(hu*.42,.34);f.cyl('z',bx,y1+ch*.6,-W*.3,fw,.05,C.dark,{seg:24});
  for(let k=0;k<4;k++){const a=k/4*PI;f.box(bx,y1+ch*.6,-W*.3-.01,.03,fw*1.9,.02,C.steel,{rz:a})}
  const Rm=Math.min(hu*.3,W*.2,.26),xm=Lt*.22,ym=y1+Rm+.02;motor(f,xm,y1,0,Rm*3,Rm,Rm+.02,c,'z');
  { const pts=[];for(const [x,y,r] of [[bx,y1+ch*.6,fw+.04],[xm,ym,Rm*.6+.04]])for(let i=0;i<20;i++){const a=i/20*TAU;pts.push([x+Math.cos(a)*r,y+Math.sin(a)*r])}
    f.put(geo().extrude(hull(pts),.06,{axis:'z'}),0,0,-W*.36,C.yellow)}
  f.boxB(Lt*.33,ydk,W*.22,.1,.12,.08,C.black);f.cyl('z',Lt*.33,ydk+.2,W*.24,.05,.02,C.white,{seg:16});f.cyl('y',-Lt*.32,ydk+.08,-W*.2,.02,.16,C.brass,{seg:8})}

function pump(f,P){const c=P.col,dk=shade(c,-.4),L=f.L,W=f.W,H=f.H,hb=clamp(H*.08,.06,.14);
  f.boxB(0,0,0,L*.96,hb,W*.6,dk);
  const Rp=Math.min(H*.32,W*.32),xp=-L*.28,yp=hb+Rp+.04;
  f.cyl('x',xp,yp,0,Rp,Rp*.7,c,{seg:28});f.cyl('x',xp-Rp*.5,yp,0,Rp*.32,Rp*.5,c,{seg:18});f.flange('x',xp-Rp*.78,yp,0,Rp*.22,Rp*.42,.04,dk,{seg:18});
  const nh=Math.max(.04,Math.min(.2,H-(yp+Rp)-.04));f.cyl('y',xp,yp+Rp+nh*.4,0,Rp*.26,nh,c,{seg:16});f.flange('y',xp,yp+Rp+nh*.9+.02,0,Rp*.18,Rp*.38,.04,dk,{seg:18});
  f.boxB(xp,hb,0,Rp*.5,yp-hb-Rp*.7,Rp*1.2,dk);
  f.box(xp+Rp*.75,yp,0,Rp*.6,Rp*.7,Rp*.7,C.yellow);
  const Rm=Math.min(Rp*1.05,W*.3),Lm=Math.max(.3,L/2-(xp+Rp*1.1)-.05);motor(f,L/2-Lm/2-.04,hb,0,Lm,Rm,yp-hb,c)}

function motorUnit(f,P){const L=f.L,W=f.W,H=f.H,Rm=Math.min(W*.42,H*.4);motor(f,.06,0,0,Math.max(.3,L-.3),Rm,Math.min(H-Rm*1.3,Rm*1.15),P.col)}

function hopper(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H;
  const tw=L*.97,td=W*.97,ow=Math.max(.2,L*.3),od=Math.max(.2,W*.3),hs=Math.min(.35,H*.14),ft=.05,Hf=H-hs-ft;
  f.put(frustum(ow,od,tw,td,Hf,false),0,hs+Hf/2,0,c);f.put(frustum(ow*.98,od*.98,tw*.985,td*.985,Hf,false),0,hs+Hf/2+.004,0,shade(c,-.5));
  f.put(frustum(ow,od,ow,od,hs,false),0,hs/2,0,c);
  frameXZ(f,0,H-ft/2,0,tw,td,.08,ft,dk);frameXZ(f,0,.025,0,ow,od,.07,.05,dk);
  for(const t of [.33,.66]){const w=ow+(tw-ow)*t,d=od+(td-od)*t;frameXZ(f,0,hs+Hf*t,0,w+.02,d+.02,.04,.05,dk)}
  f.box(0,hs+.01,0,ow*.95,.01,od*.95,C.black);
  for(const s of [-1,1])for(const t of [-1,1])f.boxB(s*(tw/2-.07),0,t*(td/2-.07),.1,H-ft,.1,C.wood)}

function chute(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H;
  const a=clamp(Math.max(.3,H*.45),.2,L*.42),yb=.04,Ht=H-.03,dw=W*.86,poly=[[-L/2,Ht],[-L/2+a,Ht],[L/2,yb],[L/2-a,yb]];
  f.put(geo().extrude(poly,dw,{axis:'z'}),0,0,-dw/2,c);
  f.box(-L/2+a/2,Ht+.003,0,a*.9,.004,dw*.88,C.black);
  frameXZ(f,-L/2+a/2+.035,Ht,0,a-.07,dw,.07,.04,dk);frameXZ(f,L/2-a/2-.035,yb,0,a-.07,dw,.07,.04,dk);
  // stiffener bands round the chute, square to the slope, and an inspection door
  const sl=Math.atan2(Ht-yb,L-a),hh=a*Math.sin(sl),px=Math.sin(sl),py=Math.cos(sl);
  for(const t of [.22,.5,.78]){const cx=-L/2+a/2+(L-a)*t,cy=Ht-(Ht-yb)*t;
    for(const s of [-1,1])f.box(cx,cy,s*(dw/2+.012),.05,hh+.05,.024,dk,{rz:-sl});
    for(const s of [-1,1])f.box(cx+s*px*hh/2,cy+s*py*hh/2,0,.05,.024,dw+.05,dk,{rz:-sl})}
  const tx=-L/2+a/2+(L-a)*.36,ty=Ht-(Ht-yb)*.36;f.box(tx,ty,dw/2+.026,a*.38,hh*.42,.02,dk,{rz:-sl});f.box(tx,ty,dw/2+.042,.03,.08,.02,C.galv,{rz:-sl})}

function rectDuct(f,x0,x1,yc,zc,dh,dw,c,dk,inn){const len=x1-x0,xm=(x0+x1)/2,t=.01;
  f.box(xm,yc+dh/2,zc,len,t,dw,c);f.box(xm,yc-dh/2,zc,len,t,dw,c);f.box(xm,yc,zc+dw/2,len,dh,t,c);f.box(xm,yc,zc-dw/2,len,dh,t,c);
  f.box(xm,yc+dh/2-t,zc,len,.002,dw-t*2,inn);f.box(xm,yc-dh/2+t,zc,len,.002,dw-t*2,inn);f.box(xm,yc,zc+dw/2-t,len,dh-t*2,.002,inn);f.box(xm,yc,zc-dw/2+t,len,dh-t*2,.002,inn)}
function duct(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  if(/DIA\b|Ø|\bROUND\b|GAS\s*DUCT/.test(u))return roundDuct(f,P);
  const dw=Math.min(W*.88,W-.22),dh=Math.min(H*.84,H-.24),yc=H/2+.02,ft=.04,len=L-ft*2;
  rectDuct(f,-len/2,len/2,yc,0,dh,dw,c,dk,inn);
  for(const s of [-1,1])frameYZ(f,s*(len/2+ft/2),yc,0,dh+.1,dw+.1,.08,ft,dk);
  const ns=Math.max(1,Math.floor(len/1.2));for(let i=1;i<ns;i++)frameYZ(f,-len/2+len*i/ns,yc,0,dh+.05,dw+.05,.045,.05,dk);
  for(const x of [-len*.3,len*.3])f.boxB(x,0,0,.1,yc-dh/2,W*.92,C.wood)}
function roundDuct(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H;
  const R=Math.min(W,H)/2-.08,yc=H-R-.075,ft=.035,len=L-ft*2;
  f.cyl('x',0,yc,0,R,len,c,{seg:44,top:false,bottom:false});f.cyl('x',0,yc,0,R*.985,len,inn,{seg:44,top:false,bottom:false});
  for(const s of [-1,1])f.flange('x',s*(len/2+ft/2),yc,0,R*.985,R+.07,ft,dk,{seg:44});
  const ns=Math.max(1,Math.floor(len/1.3));for(let i=1;i<ns;i++)f.flange('x',-len/2+len*i/ns,yc,0,R,R+.035,.05,dk,{seg:44});
  if(yc-R>.03)for(const x of [-len*.3,len*.3])f.boxB(x,0,0,.12,yc-R*.6,R*1.4,C.wood)}

function transition(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  const ft=.04,len=L-ft*2,dh0=Math.max(H*.6,H-.2),dw0=Math.max(W*.6,W-.2),dh1=dh0*.58,dw1=dw0*.58,yc=H/2;
  const round=/ROUND|DIA\b|Ø|CIRC/.test(u);
  f.put(frustum(dh0,dw0,dh1,dw1,round?len*.75:len,false),round?-len*.125:0,yc,0,c,{rz:-PI/2});
  f.put(frustum(dh0*.98,dw0*.98,dh1*.98,dw1*.98,round?len*.75:len,false),round?-len*.125:0,yc,0,inn,{rz:-PI/2});
  frameYZ(f,-len/2-ft/2,yc,0,dh0+.1,dw0+.1,.08,ft,dk);
  if(round){const R=Math.min(dh1,dw1)/2;f.cyl('x',len*.375,yc,0,R,len*.25,c,{seg:36,top:false,bottom:false});f.flange('x',len/2+ft/2,yc,0,R*.98,R+.07,ft,dk,{seg:36})}
  else frameYZ(f,len/2+ft/2,yc,0,dh1+.1,dw1+.1,.08,ft,dk);
  for(const t of [.35,.7]){const x=-len/2+len*t*(round?.75:1);frameYZ(f,x,yc,0,dh0+(dh1-dh0)*t*(round?1:1)+.03,dw0+(dw1-dw0)*t+.03,.04,.05,dk)}}

function duct3(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H,ft=.04;
  const dh=Math.min(H*.82,H-.2),dw=Math.min(W*.46,L*.4),yc=H/2,zc=-W/2+dw/2+.1,len=L-ft*2;
  rectDuct(f,-len/2,len/2,yc,zc,dh,dw,c,dk,inn);
  for(const s of [-1,1])frameYZ(f,s*(len/2+ft/2),yc,zc,dh+.1,dw+.1,.08,ft,dk);
  const bw=Math.min(L*.42,dw*1.1),z0=zc+dw/2,z1=W/2-ft,bl=z1-z0;
  if(bl>.05){f.box(0,yc+dh/2,(z0+z1)/2,bw,.01,bl,c);f.box(0,yc-dh/2,(z0+z1)/2,bw,.01,bl,c);f.box(-bw/2,yc,(z0+z1)/2,.01,dh,bl,c);f.box(bw/2,yc,(z0+z1)/2,.01,dh,bl,c);
    f.box(0,yc,z1+ft/2,bw+.1,.08,ft,dk);f.box(0,yc+dh/2+.04,z1+ft/2,bw+.1,.08,ft,dk);f.box(0,yc-dh/2-.04,z1+ft/2,bw+.1,.08,ft,dk);
    for(const s of [-1,1])f.box(s*(bw/2+.04),yc,z1+ft/2,.08,dh+.16,ft,dk);f.box(0,yc,z0+.01,bw*.96,dh*.96,.004,inn)}}

function elbow(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  const m=/(\d+(?:\.\d+)?)\s*(?:DEG|°|⁰|º)/.exec(u);const A=clamp(m?+m[1]:90,3,180)*PI/180;
  // short bends lie flat with their axis up: a ring cut at an angle
  if(A<PI/4&&H<Math.min(L,W)*.7){const R=Math.min(L,W)/2*.9,h=H*.86;f.cyl('y',0,h/2+.02,0,R,h,c,{seg:44,top:false,bottom:false});f.cyl('y',0,h/2+.02,0,R*.985,h,inn,{seg:44,top:false,bottom:false});
    f.flange('y',0,.035,0,R*.985,R+.07,.035,dk,{seg:44});f.flange('y',0,h+.005,0,R*.985,R+.07,.035,dk,{seg:44,rz:A});
    f.cyl('y',0,h*.55,0,R*1.006,.02,dk,{seg:44,top:false,bottom:false,rz:A/2});return}
  let r=Math.min(H-.16,W*.94)/2;const fit=(Rc)=>{let x0=Infinity,x1=-Infinity,z0=Infinity,z1=-Infinity;for(let i=0;i<=16;i++){const t=A*i/16,x=Rc*Math.sin(t),z=Rc*(1-Math.cos(t));
      for(const s of [-1,1]){const px=x+s*r*Math.sin(t),pz=z-s*r*Math.cos(t);x0=Math.min(x0,px);x1=Math.max(x1,px);z0=Math.min(z0,pz);z1=Math.max(z1,pz)}}return [x1-x0+.14,z1-z0+.14,(x0+x1)/2,(z0+z1)/2]};
  let lo=r*.9,hi=60;if(fit(lo)[0]>L||fit(lo)[1]>W){r*=.75;lo=r*.9}for(let i=0;i<24;i++){const mid=(lo+hi)/2,q=fit(mid);if(q[0]<=L&&q[1]<=W)lo=mid;else hi=mid}
  const Rc=lo,q=fit(Rc),yc=r+.08,seg=Math.max(6,Math.round(A/(PI/24))),path=[],pin=[];
  for(let i=0;i<=seg;i++){const t=A*i/seg;path.push([Rc*Math.sin(t)-q[2],yc,Rc*(1-Math.cos(t))-q[3]])}
  f.path(path,r,c,30);f.path(path,r*.985,inn,30);
  const gores=Math.max(2,Math.round(A/(PI/8)));for(let i=1;i<gores;i++){const t=A*i/gores,x=Rc*Math.sin(t)-q[2],z=Rc*(1-Math.cos(t))-q[3];f.cyl('x',x,yc,z,r*1.006,.02,dk,{seg:30,top:false,bottom:false,ry:-t})}
  for(const t of [0,A]){const x=Rc*Math.sin(t)-q[2],z=Rc*(1-Math.cos(t))-q[3];f.cyl('x',x,yc,z,r+.07,.04,dk,{seg:30,top:false,bottom:false,ry:-t});f.ring('x',x,yc,z,r*.985,r+.07,dk,{seg:30,ry:-t})}
  for(const t of [A*.25,A*.75]){const x=Rc*Math.sin(t)-q[2],z=Rc*(1-Math.cos(t))-q[3];f.boxB(x,0,z,.12,Math.max(.02,yc-r*.7),r*1.3,C.wood,{ry:-t})}}

function bellows(f,P){const c=P.col,dk=shade(c,-.35),inn=shade(c,-.55),L=f.L,W=f.W,H=f.H;
  const R=Math.min(W,H)/2*.86,yc=H/2,ft=.035,len=L-ft*2,bl=Math.min(len*.34,R*1.2),sl=(len-bl)/2;
  for(const s of [-1,1]){f.cyl('x',s*(bl/2+sl/2),yc,0,R,sl,c,{seg:40,top:false,bottom:false});f.cyl('x',s*(bl/2+sl/2),yc,0,R*.985,sl,inn,{seg:40,top:false,bottom:false});
    f.flange('x',s*(len/2+ft/2),yc,0,R*.985,R+.07,ft,dk,{seg:40});f.flange('x',s*bl/2,yc,0,R*.985,R+.06,.03,dk,{seg:40})}
  const nc=5;for(let i=0;i<nc;i++){const x=-bl/2+bl*(i+.5)/nc,ring=[];for(let k=0;k<=36;k++){const a=k/36*TAU;ring.push([x,yc+Math.cos(a)*R*1.03,Math.sin(a)*R*1.03])}f.path(ring,bl/nc*.42,C.galv,8)}
  f.cyl('x',0,yc,0,R*1.0,bl,C.galv,{seg:40,top:false,bottom:false});
  for(let i=0;i<4;i++){const a=i/4*TAU+PI/4,y=yc+Math.cos(a)*(R+.12),z=Math.sin(a)*(R+.12);f.cyl('x',0,y,z,.018,bl+.3,C.galv,{seg:8});for(const s of [-1,1])f.box(s*(bl/2+.12),y,z,.05,.1,.08,dk,{rx:-a})}}

function damper(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,len=Math.min(L*.6,.5),dw=Math.max(W*.45,W-.6),dh=H*.84,yc=H/2;
  rectDuct(f,-len/2,len/2,yc,0,dh,dw,c,dk,shade(c,-.55));for(const s of [-1,1])frameYZ(f,s*len/2,yc,0,dh+.1,dw+.1,.08,.04,dk);
  const nb=clamp(Math.round(dh/.25),2,8);for(let i=0;i<nb;i++){const y=yc-dh/2+dh*(i+.5)/nb;f.box(0,y,0,dh/nb*.95,.012,dw*.96,C.galv,{rz:.7});f.cyl('z',0,y,dw/2+.08,.02,.18,C.galv,{seg:8});f.box(.06,y,dw/2+.16,.14,.03,.02,dk)}
  f.box(.12,yc,dw/2+.17,.025,dh*.9,.02,C.dark);f.boxB(-L*.2,yc-dh*.2,dw/2+.1,.25,.22,.16,C.yellow);f.cyl('x',L*.05,yc,dw/2+.16,.04,Math.min(.3,L*.4),C.galv,{seg:10})}

function flapValve(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,bw=Math.max(Math.min(L,W)*.4,Math.min(L*.62,W-.52)),bh=H*.9;
  f.boxB(0,0,0,bw,bh,bw,c);for(const y of [.03,bh-.02])frameXZ(f,0,y,0,bw+.04,bw+.04,.09,.05,dk);
  f.box(0,bh+.001,0,bw*.8,.004,bw*.8,C.black);
  const zo=Math.max(.06,Math.min(.2,(W-bw)/2-.06));for(const t of [.33,.68]){const y=bh*t;f.cyl('z',0,y,bw/2+zo*.55,.035,zo*1.1,C.galv,{seg:10});const cw=Math.min(.14,bh*.12),arm=Math.max(.1,Math.min(L/2-cw-.02,bw*.9));f.box(arm/2,y,bw/2+zo,arm,.05,.04,dk);
    f.cyl('z',arm,y,bw/2+zo,cw,Math.min(.1,zo),C.dark,{seg:18});f.box(-bw*.2,y,bw/2+.01,bw*.4,bh*.14,.02,dk);f.box(-bw*.2,y,bw/2+.03,.04,.06,.02,C.galv)}}

function valve(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,R=Math.min(W,H)*.3,yc=R+.04;
  f.ell(0,yc,0,L*.22,R,R*.9,c);f.cyl('x',0,yc,0,R*.6,L*.8,c,{seg:20});for(const s of [-1,1])f.flange('x',s*L*.4,yc,0,R*.4,R*1.1,.05,dk,{seg:22});
  const bh=Math.max(.05,H-yc-R*.9-.06);f.cyl('y',0,yc+R*.8+bh*.35,0,R*.45,bh*.7,c,{seg:16});f.cyl('y',0,yc+R*.8+bh*.8,0,.02,bh*.4,C.galv,{seg:8});
  const hw=[],rw=Math.min(R*1.2,W*.4);for(let k=0;k<=28;k++){const a=k/28*TAU;hw.push([Math.cos(a)*rw,H-.04,Math.sin(a)*rw])}f.path(hw,.02,C.red,6);
  for(let k=0;k<3;k++){const a=k/3*TAU;f.box(Math.cos(a)*rw/2,H-.04,Math.sin(a)*rw/2,rw,.02,.02,C.red,{ry:-a})}}

function grate(f,P){const c=P.col,dk=shade(c,-.38),L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  if(/STRUCTURE/.test(u)&&!/GRATE\s*C\/W|CAST/.test(u))return structure(f,P);
  const hs=Math.max(.15,H*.45),bh=Math.min(.08,H*.1);
  for(const s of [-1,1]){f.boxB(0,hs*.35,s*W*.45,L*.96,hs*.3,.1,dk);f.boxB(0,hs+bh,s*W*.47,L*.96,Math.min(.35,H-hs-bh),.012,c)}
  for(const x of [-L*.44,-L*.15,L*.15,L*.44]){for(const s of [-1,1]){f.boxB(x,0,s*W*.45,.12,hs*.35,.12,dk);f.boxB(x,hs*.35,s*W*.25,.012,hs*.3,.18,C.galv)}f.boxB(x,hs*.65,0,.08,.08,W*.9,dk)}
  f.boxB(0,hs-.02,0,L*.96,.02,W*.9,dk);
  const nb=clamp(Math.floor(W*.9/.05),6,60),bw=W*.9/nb;for(let i=0;i<nb;i++){const z=-W*.45+bw*(i+.5);f.boxB(0,hs,z,L*.94,bh,bw*.72,i%2?c:shade(c,-.12))}
  f.cyl('z',-L*.47,hs*.65,0,Math.min(.16,hs*.4),W*.5,C.steel,{seg:16});f.boxB(-L*.47,hs*.65+.1,W*.3,.18,.12,.12,C.dark)}

function structure(f,P){const c=P.col,dk=shade(c,-.3),L=f.L,W=f.W,H=f.H,s=clamp(Math.min(L,W,H)*.08,.05,.18);
  const xs=[-L/2+s/2,L/2-s/2],zs=[-W/2+s/2,W/2-s/2];
  for(const x of xs)for(const z of zs)f.boxB(x,0,z,s,H,s,c);
  for(const y of [s/2,H-s/2]){for(const z of zs)f.box(0,y,z,L,s,s*.8,c);for(const x of xs)f.box(x,y,0,s*.8,s,W,c)}
  const nb=Math.max(1,Math.round(L/2.2));for(let i=0;i<nb;i++){const xa=-L/2+L*i/nb,xb=-L/2+L*(i+1)/nb;for(const z of zs){f.bar([xa,s,z],[xb,H-s,z],s*.5,dk)}
    if(i>0)for(const z of zs)f.boxB(xa,0,z,s*.8,H,s*.8,c)}
  for(const x of xs)f.bar([x,s,zs[0]],[x,H-s,zs[1]],s*.5,dk);
  for(const x of xs)for(const z of zs)f.boxB(x+(x<0?s*.3:-s*.3),0,z+(z<0?s*.3:-s*.3),s*1.6,.02,s*1.6,dk)}

function screw(f,P){const c=P.col,dk=shade(c,-.38),L=f.L,W=f.W,H=f.H;
  const r=Math.min(W*.42,(H-.34)/2.05),yb=.12,len=L*.92,t=.012,hs=r;
  const prof=[];const N=16;prof.push([-r,yb+r+hs]);for(let i=0;i<=N;i++){const a=PI+PI*i/N;prof.push([Math.cos(a)*r,yb+r+Math.sin(a)*r])}prof.push([r,yb+r+hs],[r-t,yb+r+hs]);
  for(let i=N;i>=0;i--){const a=PI+PI*i/N;prof.push([Math.cos(a)*(r-t),yb+r+Math.sin(a)*(r-t)])}prof.push([-r+t,yb+r+hs]);
  f.put(geo().extrude(prof.map(p=>[-p[0],p[1]]),len,{axis:'z'}),-len/2,0,0,c,{ry:PI/2});
  for(const s of [-1,1])f.box(0,yb+r+hs,s*(r+.03),len,.012,.07,dk);
  const yc=yb+r;f.put(helicoid(r*.17,r*.9,len*.96,len*.96/(r*1.5),18),0,yc,0,C.galv);f.cyl('x',0,yc,0,r*.17,len*.98,shade(C.galv,-.25),{seg:12});
  for(const s of [-1,1])f.box(s*(len/2+.01),yb+r+.01,0,.02,2*r+.02,2*r+.1,dk);
  const nh=Math.max(0,Math.floor(len/2.4));for(let i=1;i<=nh;i++)f.box(-len/2+len*i/(nh+1),yc+hs*.45,0,.06,hs*.9,.05,dk);
  f.box(-len*.38,yb+r+hs+.08,0,r*1.2,.16,r*1.2,c);f.box(len*.38,yb*.5,0,r*1.1,yb,r*1.1,c);
  const Rm=Math.min(r*.55,(H-yc)/2.2,.2,(W/2-.03)/3.2,(L-len)/2*1.1+.05);f.boxB(L/2-Rm*1.6,yc-Rm*.8,0,Rm*1.4,Rm*1.6,Rm*1.4,C.dark);motor(f,L/2-Rm*1.6,yc+Rm*.8,-Rm*1.9,Rm*2.4,Rm*.72,Rm*.75,c);
  for(const x of [-len*.4,0,len*.4])f.boxB(x,0,0,.1,yb,2*r*.9,dk)}

function trough(f,P){const c=P.col,dk=shade(c,-.38),L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  const tw=W*.86,th=H*.8,len=L*.96,t=.012;
  f.boxB(0,0,0,len,t,tw,c);for(const s of [-1,1]){f.boxB(0,0,s*(tw/2-t/2),len,th,t,c);f.box(0,th,s*(tw/2+.03),len,.012,.07,dk)}
  const nf=Math.max(4,Math.floor(len/.4));for(let i=0;i<nf;i++){const x=-len/2+len*(i+.5)/nf;f.boxB(x,t,0,.05,.06,tw*.82,C.dark)}
  for(const s of [-1,1])f.boxB(0,t,s*tw*.36,len*.98,.04,.035,C.black);
  if(/SPROCKET|HEAD|C\/W\s*MOTOR|DRIVE/.test(u))for(const x of [-len/2+.25,len/2-.25])f.cyl('z',x,Math.min(th*.5,.3),0,Math.min(th*.45,.28),tw*.6,C.steel,{seg:18});
  const ns=Math.max(1,Math.floor(len/1.2));for(let i=1;i<ns;i++)frameYZ(f,-len/2+len*i/ns,th/2,0,th,tw+.02,.04,.05,dk)}

function cyclone(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,R=Math.min(W,H)/2*.86,yc=H/2,lc=L*.45,lk=L*.4;
  f.cyl('x',-L/2+lc/2+.05,yc,0,R,lc,c,{seg:36});f.cyl('x',-L/2+lc+.05+lk/2,yc,0,R,lk,c,{r2:R*.25,seg:36,top:false});
  f.cyl('x',-L/2+.14,yc,0,R*.45,.25,C.galv,{seg:20});f.box(-L/2+lc*.55,yc+R*.6,R*.6,lc*.5,R*.5,R*.5,c);f.flange('x',L/2-L*.12,yc,0,R*.2,R*.36,.04,dk,{seg:18})}

function door(f,P){const c=P.col,dk=shade(c,-.4),L=f.L,W=f.W,H=f.H,fw=Math.min(L,W)*.12;
  const yt=Math.min(H*.55,.12),lt=Math.min(.03,H*.12),hr=Math.min(.025,(H-yt-lt)/2.2);frameXZ(f,0,yt/2,0,L-fw,W-fw,fw,yt,c);f.boxB(L*.03,yt,0,L*.72,lt,W*.72,shade(c,.1));
  if(hr>.004)for(const s of [-1,1])f.cyl('z',-L*.36,yt+lt+hr,s*W*.25,hr,.12,C.galv,{seg:10});
  const hh=Math.min(.04,H-yt-lt-.004);if(hh>.004)f.box(L*.3,yt+lt+hh/2,0,.04,hh,W*.3,C.galv);f.cyl('y',0,yt+lt+.004,0,.05,.008,C.glass,{seg:14})}

function ladder(f,P){const c=P.col,L=f.L,W=f.W,H=f.H,rw=Math.min(W*.9,.5),y=Math.min(H*.5,.04);
  for(const s of [-1,1])f.boxB(0,0,s*rw/2,L*.98,Math.min(.07,H),.012,c);
  const nr=Math.max(2,Math.floor(L/.3));for(let i=0;i<nr;i++)f.cyl('z',-L*.47+L*.94*i/(nr-1),y,0,.012,rw,shade(c,.1),{seg:8})}

function header(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,R=Math.min(W,H)*.32,yc=R+.06,len=L*.9;
  f.cyl('x',0,yc,0,R,len,c,{seg:28});for(const s of [-1,1])f.ell(s*len/2,yc,0,R*.4,R,R,c);
  const sh=Math.max(.02,Math.min(.12,H-(yc+R)-.03)),ns=Math.max(4,Math.floor(len/.12));for(let i=0;i<ns;i++){const x=-len*.46+len*.92*i/(ns-1);f.cyl('y',x,yc+R+sh/2,0,R*.16,sh,shade(c,.15),{seg:10});if(W>R*3)f.cyl('z',x,yc,R+.05,R*.13,.1,shade(c,.15),{seg:10})}
  const nh=Math.min(.16,H-(yc+R)-.05);if(nh>.03)for(const x of [-len*.3,len*.3]){f.cyl('y',x,yc+R+nh/2,-R*.5,R*.3,nh,c,{seg:16});f.flange('y',x,yc+R+nh+.0175,-R*.5,R*.2,R*.5,.035,dk,{seg:18})}
  for(const x of [-len*.35,len*.35])f.boxB(x,0,0,.08,yc-R*.7,R*1.6,C.wood)}

function burner(f,P){const c=P.col,dk=shade(c,-.35),L=f.L,W=f.W,H=f.H,wb=H*.62,R=Math.min(W*.3,wb*.45),yc=wb*.5;
  f.boxB(-L*.15,0,0,L*.5,wb,Math.min(W*.9,R*2.4),c);f.cyl('x',L*.22,yc,0,R*.7,L*.4,c,{seg:24});f.cyl('x',L*.415,yc,0,R*.55,L*.07,dk,{seg:22});
  f.flange('x',L*.04,yc,0,R*.7,R*1.2,.05,dk,{seg:24});const rm=Math.min(R*.5,(H-wb)/2.6,W*.25);if(rm>.03)motor(f,-L*.15,wb,0,Math.min(L*.4,rm*3.4),rm,rm*1.15,c)}

function panel(f,P){const c=P.col,dk=shade(c,-.3),L=f.L,W=f.W,H=f.H;
  // lies flat: the plate with its stiffeners on top and an edge angle all round
  const pt=Math.min(.012,H*.2),sh=Math.max(.02,Math.min(H-pt-.02,.1));
  f.boxB(0,0,0,L*.99,pt,W*.99,c);
  const nl=Math.max(1,Math.round(W/.6));for(let i=1;i<nl;i++){const z=-W*.495+W*.99*i/nl;f.boxB(0,pt,z,L*.97,sh,.014,dk)}
  const nc=Math.max(1,Math.round(L/1.0));for(let i=1;i<nc;i++){const x=-L*.495+L*.99*i/nc;f.boxB(x,pt,0,.014,sh*.8,W*.97,dk)}
  for(const s of [-1,1]){f.boxB(0,pt,s*(W*.495-.03),L*.99,sh,.06,dk);f.boxB(s*(L*.495-.03),pt,0,.06,sh,W*.99,dk)}}

function pipes(f,P){const c=P.col,L=f.L,W=f.W,H=f.H,u=String(P.desc||'');
  let d=.06;const m=/(\d+\/\d+|\d+(?:\.\d+)?)\s*(?:''|"|”|″|INCH)/i.exec(u);if(m){const q=m[1].split('/'),v=q.length>1?(+q[0])/(+q[1]||1):+q[0];d=clamp(v*.0254*1.18,.015,.4)}
  const nz=Math.max(1,Math.min(40,Math.floor(W*.96/d))),ny=Math.max(1,Math.min(30,Math.floor(H*.96/d)));const r=d/2*.97;
  for(let i=0;i<nz;i++)for(let j=0;j<ny;j++)tubeP(f,0,d/2+j*d,-W*.48+d/2+i*d,r,L*.97,c,nz*ny>400?0:1);
  for(const x of [-L*.3,0,L*.3])frameYZ(f,x,ny*d/2,-W*.48+nz*d/2,ny*d+.02,nz*d+.02,.03,.04,C.black)}

function machine(f,P){const c=P.col,dk=shade(c,-.38),L=f.L,W=f.W,H=f.H,hb=clamp(H*.07,.06,.16),bw=L*.94,bd=W*.9,lug=Math.min(.12,H*.08),bh=H-hb-.03-lug-.02;
  for(const s of [-1,1])f.boxB(0,0,s*bd*.38,L*.98,hb,.1,dk);for(const x of [-L*.45,L*.45])f.boxB(x,0,0,.1,hb*.9,bd*.82,dk);
  f.boxB(0,hb,0,bw,bh,bd,c);f.boxB(0,hb+bh,0,bw*.98,.03,bd*.98,dk);
  const np=Math.max(1,Math.round(bw/1.1));for(let i=1;i<np;i++){const x=-bw/2+bw*i/np;f.box(x,hb+bh/2,bd/2+.003,.012,bh*.94,.006,dk);f.box(x,hb+bh/2,-bd/2-.003,.012,bh*.94,.006,dk)}
  f.box(-bw*.3,hb+bh*.7,bd/2+.006,Math.min(.3,bw*.2),.14,.006,C.galv);
  for(const x of [-bw*.38,bw*.38])f.path([[x-.06,hb+bh+.03,0],[x-.06,hb+bh+.03+lug,0],[x+.06,hb+bh+.03+lug,0],[x+.06,hb+bh+.03,0]],.016,C.galv,6)}

/* ───── items with a size ───── */
// a tube: open steel ends you can look into (lod 0 = plain)
function tubeP(f,x,y,z,r,len,col,lod){if(!lod){f.cyl('x',x,y,z,r,len,col,{seg:8});return}
  const ri=r*.8;f.cyl('x',x,y,z,r,len,col,{seg:lod>1?16:10,top:false,bottom:false});f.cyl('x',x,y,z,ri,len*.985,shade(col,-.62),{seg:lod>1?14:8});
  for(const s of [-1,1])f.ring('x',x+s*len/2,y,z,ri,r,shade(col,.18),{seg:lod>1?16:10})}
function drawItem(f,form,P,blk){const c=P.col,g=blk.g||{},lod=P.n>900?0:P.n>140?1:2;
  if(form==='pipe'){tubeP(f,0,f.H/2,0,Math.min(f.H,f.W)/2*.985,f.L*.998,c,lod);return}
  if(form==='tin'||form==='pail'){const H=f.H,R=Math.min(f.L,f.W)/2*.97,dk=shade(c,-.3),pail=form==='pail',bh=H*.88;
    f.cyl('y',0,bh/2,0,pail?R*.86:R,bh,c,{seg:lod?20:10,r2:R});
    if(lod){f.cyl('y',0,bh-H*.02,0,R*1.02,H*.04,dk,{seg:20});f.cyl('y',0,H*.02,0,(pail?R*.86:R)*1.01,H*.04,dk,{seg:20});if(pail)for(const t of [.35,.65])f.cyl('y',0,bh*t,0,R*(.86+.14*t)*1.01,.012,dk,{seg:20,top:false,bottom:false});
      if(lod>1){const hp=[];for(let k=0;k<=12;k++){const a=PI*k/12;hp.push([Math.cos(a)*R*.95,bh+Math.sin(a)*(H-bh)*.85,0])}f.path(hp,Math.min(.006,(H-bh)*.12),C.galv,5)}}
    return}
  if(form==='shell'){const n=clamp(g.nest||1,1,6),len=f.L*.998,yc=f.H/2,t=clamp(g.t||.008,.004,.03);let r=Math.min(f.H,f.W)/2;
    for(let k=0;k<n;k++){const rr=r-k*Math.max(.012,t*1.6);f.cyl('x',0,yc,0,rr,len,c,{seg:40,top:false,bottom:false});f.cyl('x',0,yc,0,rr-t,len,shade(c,-.5),{seg:40,top:false,bottom:false});
      for(const s of [-1,1])f.ring('x',s*len/2,yc,0,rr-t,rr,shade(c,.15),{seg:40})}
    return}
  if(form==='bag'){const s=lod?.9:.96;f.put(memo('bag'+(lod?1:0),()=>rbox(1,1,1,.32,lod?8:5,lod?14:8)),0,f.H/2,0,c,{sx:f.L/2*s,sy:f.H/2*.94,sz:f.W/2*s});
    if(lod>1)f.box(f.L*.42,f.H*.55,0,.02,f.H*.35,f.W*.25,shade(c,-.25));return}
  if(form==='bale'){const L=f.L,W=f.W,H=f.H,dk=shade(c,-.28);f.box(0,H/2,0,L*.99,H*.99,W*.99,c);
    const sl=g.slab||0;if(lod&&sl>0){const n=Math.min(30,Math.floor(H/sl));for(let i=1;i<n;i++){const y=sl*i;f.box(0,y,W*.495,L*.99,.006,.004,dk);f.box(L*.495,y,0,.004,.006,W*.99,dk)}}
    for(const x of [-L*.3,L*.3]){f.box(x,H/2,0,.03,H*1.005,W*1.005,C.black);}return}
  if(form==='brick'){f.box(0,f.H/2,0,f.L*.955,f.H*.95,f.W*.955,c);return}
  if(form==='plate'){f.box(0,f.H/2,0,f.L*.995,f.H*.96,f.W*.995,c);if(lod>1&&f.H>.004)f.box(0,f.H*.98,0,f.L*.97,.0015,f.W*.97,shade(c,.12));return}
  if(form==='slab'){f.box(0,f.H/2,0,f.L*.985,f.H*.96,f.W*.985,c);return}
  if(form==='carton'){f.box(0,f.H/2,0,f.L*.975,f.H*.97,f.W*.975,c);f.box(0,f.H*.985,0,f.L*.98,.004,Math.min(.06,f.W*.2),shade(c,.35));return}
  f.box(0,f.H/2,0,f.L*.985,f.H*.985,f.W*.985,c)}

// loose small parts as their volume: a heap, and the parts it is made of on top of it
function heap(f,P,blk){const c=P.col,L=f.L,W=f.W,H=f.H,u=String(P.desc||'').toUpperCase();
  if(/coil/i.test(String(P.g.what||''))||/\bCOILS?\b|STUC?KO|STUCCO/.test(u)){// sheet in coils: a roll with a hollow core and a band round it
    const r=Math.min(W,H)/2*.97;f.cyl('x',0,r+.005,0,r,L*.96,c,{seg:36,top:false,bottom:false});f.flange('x',0,r+.005,0,r*.36,r,L*.96,shade(c,.08),{seg:36});
    for(const s of [-1,1])f.ring('x',s*L*.48,r+.005,0,r*.36,r,shade(c,.18),{seg:36});f.cyl('x',0,r+.005,0,r*.355,L*.97,C.black,{seg:20,top:false,bottom:false});
    f.cyl('x',0,r+.005,0,r*1.006,.03,C.black,{seg:36,top:false,bottom:false});return}
  f.put(memo('heap',()=>rdome(.55,6,18)),0,0,0,shade(c,-.12),{sx:L*.49,sy:H*.98,sz:W*.49});
  const R=rng(hash(u)+(blk.line||0)*977),n=clamp(Math.round(L*W/.025),5,36),s=clamp(Math.cbrt(L*W*H)*.16,.025,.11);
  const kind=/FLANGE/.test(u)?'flange':/ELBOW|\bTEE\b|SOCKET|NIPPLE|COUPLING|UNION|REDUCER|FITTING|BEND/.test(u)?'fit':/GASKET|\bRING\b|SEAL|O-RING/.test(u)?'ring':
    /VALVE|GAUGE|TRAP|STRAINER/.test(u)?'valve':/CABLE|ROPE|TAPE|WIRE|CHAIN|HOSE/.test(u)?'coil':/BOLT|NUT|WASHER|SCREW|STUD|ANCHOR|RIVET|PIN\b/.test(u)?'bolt':'part';
  for(let i=0;i<n;i++){const a=R()*TAU,rr=Math.sqrt(R())*.8,x=Math.cos(a)*rr*L*.45,z=Math.sin(a)*rr*W*.45,dd=Math.pow(1-Math.min(1,rr*rr),1/.55*.5),y=H*.98*Math.max(.05,dd)+s*.15,ry=R()*TAU,k=.7+R()*.6,ss=s*k;
    if(kind==='bolt'){if(i%2){f.cyl('y',x,y,z,ss*.32,ss*.22,C.galv,{seg:6,ry});f.cyl('y',x,y,z,ss*.16,ss*.24,C.dark,{seg:8})}
      else{f.cyl('x',x,y,z,ss*.12,ss*1.1,C.galv,{seg:8,ry});f.cyl('x',x-Math.cos(ry)*ss*.55,y,z+Math.sin(ry)*ss*.55,ss*.24,ss*.16,C.galv,{seg:6,ry})}}
    else if(kind==='flange')f.flange('y',x,y,z,ss*.3,ss*.75,ss*.12,shade(c,.1),{seg:14});
    else if(kind==='ring')f.flange('y',x,y,z,ss*.55,ss*.75,ss*.05,C.black,{seg:16});
    else if(kind==='fit'){const pts=[];for(let k2=0;k2<=6;k2++){const t=k2/6*PI/2;pts.push([x+Math.sin(t)*ss*.6*Math.cos(ry),y+ss*.2,z+(1-Math.cos(t))*ss*.6])}f.path(pts,ss*.2,shade(c,.12),8)}
    else if(kind==='valve'){f.ell(x,y,z,ss*.45,ss*.35,ss*.35,C.brass);f.cyl('y',x,y+ss*.4,z,ss*.06,ss*.4,C.galv,{seg:6});f.cyl('y',x,y+ss*.62,z,ss*.3,ss*.05,C.red,{seg:12})}
    else if(kind==='coil')f.flange('y',x,y,z,ss*.45,ss*.8,ss*.25,C.black,{seg:16});
    else f.box(x,y,z,ss*.9,ss*.6,ss*.7,shade(c,.1),{ry})}}

// a beam: an I / C / L section from its web and flanges, to its real depth and width
function beam(b,blk,c,col){const d=blk.o,g=blk.g||{};const along=blk.axis==='x'?0:2,len=d[along]*.998;const h=blk.turn?g.b:g.h,w=blk.turn?g.h:g.b;
  const t=Math.max(.006,Math.min(h,w)*.09),sec=g.sec||'I',G0=geo();
  const put=(sx,sy,sz,ox,oy,oz)=>b.part(memo('ub',()=>G0.box(1,1,1)),{x:c[0]+ox,y:c[1]+oy,z:c[2]+oz,sx,sy,sz,c:col});
  const bar=(up,across,oy,oa)=>along===0?put(len,up,across,0,oy,oa):put(across,up,len,oa,oy,0);
  const H=blk.turn?w:h,W=blk.turn?h:w;
  if(sec==='I'){if(!blk.turn){bar(t,W,H/2-t/2,0);bar(t,W,-H/2+t/2,0);bar(H-2*t,t,0,0)}else{bar(H,t,0,W/2-t/2);bar(H,t,0,-W/2+t/2);bar(t,W-2*t,0,0)}}
  else if(sec==='C'){if(!blk.turn){bar(t,W,H/2-t/2,0);bar(t,W,-H/2+t/2,0);bar(H-2*t,t,0,-W/2+t/2)}else{bar(H,t,0,W/2-t/2);bar(H,t,0,-W/2+t/2);bar(t,W-2*t,-H/2+t/2,0)}}
  else{bar(t,W,-H/2+t/2,0);bar(H,t,0,-W/2+t/2)}}

const EQUIP={drum,tank,chimney,platform,basering,fan,fanAxial,cabinet,dryer,compressor,pump,motor:motorUnit,hopper,chute,duct,transition,duct3,elbow,bellows,damper,
  flapValve,valve,grate,structure,screw,trough,cyclone,door,ladder,header,burner,panel,pipes,machine};

/* one piece of a block, centred at c, in the colour of its line */
function draw(b,blk,c,col,opt){opt=opt||{};const fm=opt.form||form(opt.desc,blk.g);const P={col,g:blk.g||{},desc:opt.desc||'',n:opt.n||blk.n||1};
  if(fm==='beam')return beam(b,blk,c,col);
  if(fm==='bulk'){const f=new Fr(b,c,blk.o,null);return heap(f,P,blk)}
  if(EQUIP[fm]){const f=new Fr(b,c,blk.o,(blk.kind==='tube'||blk.kind==='shell')&&blk.axis!=='y'?blk.axis:null);return EQUIP[fm](f,P)}
  const axis=(blk.kind==='tube'||blk.kind==='shell')?blk.axis:null;
  if(axis==='y'&&(fm==='pipe'||fm==='shell')){// a tube standing up: draw it in a frame turned on its side
    const f=new Fr(b,c,[blk.o[1],blk.o[0],blk.o[2]],'x');f.th=0;const ox=c[0],oy=c[1],oz=c[2];
    f.w=(x,y,z)=>[ox-(y-f.H/2),oy+x,oz+z];f.put=function(g,x,y,z,cc,o){o=o||{};const p=this.w(x,y,z);this.b.part(g,{x:p[0],y:p[1],z:p[2],rx:o.rx||0,ry:o.ry||0,rz:(o.rz||0)+PI/2,sx:o.sx||1,sy:o.sy||1,sz:o.sz||1,c:cc,e:o.e||0});return this};
    return drawItem(f,fm,P,blk)}
  const f=new Fr(b,c,blk.o,axis==='y'?null:axis);return drawItem(f,fm,P,blk)}

/* ───── packaging ───── */
// frame: opaque timber (battens, braces, skids)   skin: see-through boards (slats on a crate, plywood on a case)
function crate(fb,sb,L,W,H,kind,wood){kind=String(kind||'').toUpperCase();const w=wood||C.wood,wd=shade(w,-.25);
  const t=clamp(Math.min(L,W,H)*.035,.025,.075),B=(x,y,z,sx,sy,sz,col)=>fb.part(memo('ub',()=>geo().box(1,1,1)),{x,y,z,sx,sy,sz,c:col||w});
  const S=(x,y,z,sx,sy,sz)=>sb.part(memo('ub',()=>geo().box(1,1,1)),{x,y,z,sx,sy,sz,c:w});
  if(/PALLET|SKID/.test(kind)){const ph=Math.min(.12,H*.1);for(const z of [-W/2+t,0,W/2-t])B(0,ph/2,z,L,ph*.55,t*1.6,wd);for(let i=0;i<7;i++)B(-L/2+L*(i+.5)/7,ph*.85,0,L/7*.7,ph*.3,W);return 'pallet'}
  if(!/CRATE|CASE|BOX/.test(kind))return null;
  const X=[-L/2,L/2],Y=[0,H],Z=[-W/2,W/2];
  for(const y of Y)for(const z of Z)B(0,y+(y?-t/2:t/2),z+(z<0?t/2:-t/2),L,t,t);
  for(const x of X)for(const z of Z)B(x+(x<0?t/2:-t/2),H/2,z+(z<0?t/2:-t/2),t,H,t);
  for(const x of X)for(const y of Y)B(x+(x<0?t/2:-t/2),y+(y?-t/2:t/2),0,t,t,W);
  // posts and braces on the long sides, bearers under the floor
  const np=Math.max(1,Math.round(L/1.3));for(let i=1;i<np;i++){const x=-L/2+L*i/np;for(const z of Z)B(x,H/2,z+(z<0?t/2:-t/2),t*1.2,H,t,wd);B(x,t*.6,0,t*1.4,t*1.2,W,wd)}
  for(let i=0;i<np;i++){const xa=-L/2+L*i/np,xb=-L/2+L*(i+1)/np,dx=xb-xa,dy=H-t*2,l=Math.hypot(dx,dy),a=Math.atan2(dy,dx);
    for(const z of Z)fb.part(memo('ub',()=>geo().box(1,1,1)),{x:(xa+xb)/2,y:H/2,z:z+(z<0?t/2:-t/2),sx:l,sy:t*.9,sz:t*.8,rz:(i%2?-a:a),c:wd})}
  if(/CRATE/.test(kind)){const nb=Math.max(2,Math.round(H/.32));for(let i=0;i<nb;i++){const y=H*(i+.5)/nb,bh=H/nb*.55;for(const z of Z)S(0,y,z,L,bh,.012);for(const x of X)S(x,y,0,.012,bh,W)}
    const nt=Math.max(2,Math.round(L/.4));for(let i=0;i<nt;i++)S(-L/2+L*(i+.5)/nt,H,0,L/nt*.55,.012,W);return 'crate'}
  for(const z of Z)S(0,H/2,z,L,H,.01);for(const x of X)S(x,H/2,0,.01,H,W);S(0,H,0,L,.01,W);return 'case'}

// the paint a unit of that kind usually ships in (used for equipment crated on its own: one line, no colour to tell apart)
const PAINT={drum:'#96a1ab',tank:'#96a1ab',chimney:'#7f8992',platform:'#9a4b3c',basering:'#9a4b3c',fan:'#3d6f9e',fanAxial:'#3d6f9e',cabinet:'#c4c9ce',dryer:'#d3d8dc',
  compressor:'#2f7c9a',pump:'#2f5f9e',motor:'#3a6e8f',hopper:'#9a4b3c',chute:'#9a4b3c',duct:'#8a959e',transition:'#8a959e',duct3:'#8a959e',elbow:'#8a959e',bellows:'#8a959e',
  damper:'#8a959e',flapValve:'#4f6070',valve:'#4f6070',grate:'#5d6770',structure:'#9a4b3c',screw:'#9a4b3c',trough:'#9a4b3c',cyclone:'#8a959e',door:'#5d6770',ladder:'#c9a332',
  header:'#5c6670',burner:'#b8432f',panel:'#9a4b3c',pipes:'#7d8790',machine:'#6f8090'};
/* 1C82 · a whole package drawn as it is: its packaging (crate, case, pallet) and what is inside it, each item in its own
   shape and laid out by the fit engine at its real size (packing_fit.js) — used by the lorry / container view and Combine.
   b: a BM3D.Builder · p: the package {ptype, desc, items:[{desc, qty, each, g}], n} · d: {L, W, H} (x along L, z across W)
   The package is centred on x and z; y runs from oy (default -H/2) to oy + H. Returns what was drawn: 'items' | 'shape' | 'block'. */
function packageInto(b,p,d,col,o){o=o||{};const L=+d.L||1,W=+d.W||1,H=+d.H||1,oy=o.oy==null?-H/2:o.oy,F=window.BMPackFit;
  const kind=String((p&&p.ptype)||'').toUpperCase(),boxed=/CRATE|CASE|\bBOX|PALLET|SKID|CARTON/.test(kind),n=Math.max(1,+(p&&p.n)||1);
  const items=Array.isArray(p&&p.items)?p.items:[];let drew='',lay=null;
  const budget=o.budget||1600;
  // bare steel (a bundle of tubes or pipes, not in a crate) is drawn in steel, not in the colour of its group
  const bareSteel=!boxed&&(/BUNDLE/.test(kind)||/\bTUBES?\b|\bPIPES?\b/i.test(String((p&&p.desc)||'')+' '+items.map(it=>it&&it.desc||'').join(' ')))&&!/DRUM|TANK|VESSEL/i.test(String((p&&p.desc)||''));
  if(!o.noContents&&F&&items.some(it=>it&&it.g)){
    const lines=items.map((it,k)=>{const each=it&&it.each!=null?+it.each:it&&it.qty!=null?(+it.qty)/n:0;return {line:k,g:F.shapeOf?F.shapeOf((it&&it.g)||{k:'unknown'},it&&it.desc):(it&&it.g)||{k:'unknown'},n:isFinite(each)&&each>0?each:0}});
    try{lay=F.layout({L,W,H},lines)}catch(e){lay=null}
    // nothing is drawn sticking out of its package: a layout that would reach past the package's own size (an item
    // given bigger than the package on the sheet) is not drawn piece by piece — the package is drawn whole instead
    if(lay&&(lay.blocks||[]).some(k=>{const d=k.o||[0,0,0],nx=Math.max(1,k.nx||1),nz=Math.max(1,k.nz||1),ny=Math.ceil((k.n||1)/(nx*nz));
      return k.at[0]+nx*d[0]>L+.03||k.at[1]+ny*d[1]>H+.03||k.at[2]+nz*d[2]>W+.03||k.at[0]<-.03||k.at[2]<-.03}))lay=Object.assign({},lay,{blocks:[],bent:null,overflow:true});
    if(lay&&(lay.blocks||[]).length){let left=budget;
      for(const blk of lay.blocks){const it=items[blk.line]||{},P=F.pieces(blk,Math.max(1,Math.min(left,blk.n)));left-=P.length;
        const c=o.colorOf?o.colorOf(it,blk.line):bareSteel?'#9aa5ae':col;
        for(const q of P)try{draw(b,blk,[q[0]-L/2,q[1]+oy,q[2]-W/2],c,{desc:it.desc||'',n:blk.n})}catch(e){}
        if(left<=0)break}
      if(lay.bent)for(const t of lay.bent.tubes)try{b.add(geo().tube(t.path.map(q=>[q[0]-L/2,q[1]+oy,q[2]-W/2]),t.d/2,6),null,col)}catch(e){}
      drew='items'}}
  if(!drew&&o.noContents)drew='none';
  if(!drew&&!boxed){// a bare package (a drum, a bundle, a skid): its own shape over the whole package
    const desc=String((p&&p.desc)||'')+' '+items.map(it=>it&&it.desc||'').join(' ');
    let fm=form(desc,{main:true,k:'box'});if(fm==='machine'&&/\bTUBES?\b|\bPIPES?\b/i.test(desc))fm='pipes';
    try{draw(b,{o:[L,H,W],kind:'box',g:{main:true},n:1,line:0},[0,oy+H/2,0],fm==='pipes'||bareSteel?'#9aa5ae':col,{form:fm,desc});drew='shape'}catch(e){}}
  // nothing with a size to lay out: a block — as high as the package is known to be full (o.fill), else the whole of it
  if(!drew){const k=boxed?.9:1,f=o.fill>0&&o.fill<1?o.fill:1;b.part(memo('ub',()=>geo().box(1,1,1)),{x:0,y:oy+H*k*f/2+(boxed?.03:0),z:0,sx:L*k,sy:H*k*f,sz:W*k,c:col});drew='block'}
  // o.open: the frame without its boards and plywood, so what is inside shows (Combine)
  if(boxed){const pb={part:(g,q)=>b.part(g,Object.assign({},q,{y:(q.y||0)+oy})),add:(...a)=>b.add(...a)},sb=o.open?{part(){},add(){}}:pb;try{crate(pb,sb,L,W,H,kind,o.wood)}catch(e){}}
  // how a bare piece really travels: a tube bundle on timber bearers with steel bands round it; a drum, tank or shell
  // section in timber saddles so it cannot roll
  if(!boxed&&!o.noContents){const desc=String((p&&p.desc)||'')+' '+items.map(it=>it&&it.desc||'').join(' ');let fm='';try{fm=form(desc,{main:true,k:'box'})}catch(e){}
    if(fm==='machine'&&/\bTUBES?\b|\bPIPES?\b/i.test(desc))fm='pipes';
    const B=(x,y,z,sx,sy,sz,c)=>b.part(memo('ub',()=>geo().box(1,1,1)),{x,y:y+oy,z,sx,sy,sz,c});
    if(/BUNDLE/.test(kind)||fm==='pipes'){const nb=Math.max(2,Math.round(L/1.6)),wd=shade(o.wood||C.wood,-.15),st='#59626b';
      for(let i=0;i<nb;i++){const x=-L/2+L*(i+.5)/nb;
        B(x,.04,0,.1,.08,W+.04,wd);B(x,H-.03,0,.09,.06,W+.02,wd);                       // bearers under and spacers on top
        for(const z of [-W/2-.012,W/2+.012])B(x+.07,H/2,z,.035,H,.006,st);B(x+.07,H+.003,0,.035,.006,W+.03,st);B(x+.07,.003,0,.035,.006,W+.03,st)}   // the band
      drew=drew||'bundle'}
    else if(/^(drum|tank|chimney)$/.test(fm)&&L>=W){const sh=Math.min(.45,H*.3),wd=shade(o.wood||C.wood,-.2);
      for(const x of [-L*.32,L*.32])for(const z of [-W*.36,W*.36])B(x,sh/2,z,.22,sh,W*.28,wd);
      for(const x of [-L*.32,L*.32])B(x,.04,0,.26,.08,W,wd)}}
  // what the fit engine found: pieces that do not fit, item lines without a size, how full
  return {drew,over:lay?(lay.unplaced||[]).reduce((a,u)=>a+(+u.n||0),0):0,unknown:lay?(lay.unknown||[]).length:0,fill:lay&&lay.fill!=null?lay.fill:null,tight:!!(lay&&lay.tight)}}

window.BMPackShapes={form,label:f=>LABEL[f]||'piece',paint:f=>PAINT[f]||null,draw,crate,shade,mix,packageInto,_test:{frustum,rbox,rdome,helicoid,tris,RULES,EQUIP}};
})();
