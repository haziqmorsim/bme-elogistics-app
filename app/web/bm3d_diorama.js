/* BoilerMech V1C·14 — the intro as one bright miniature world, filmed from above like a logistics company's 3D website.
   BM3D.cine.diorama(eng,{theme}) builds a single continuous map — the BoilerMech factory in Subang, the highway over the
   hills, Port Klang, the open sea, the port of discharge and the palm-oil mill — on a white "clay" ground with one brand
   colour (BoilerMech blue), teal faceted trees, a bright toy sea and soft shadows. One boiler travels through all of it:
   lowered onto a low-loader, driven over the hills, lifted on board, shipped, discharged and set on its foundation.
   The camera never cuts: it glides from place to place. Same interface as BM3D.cine.logistics:
   {grp, chapters, cuts, update(t), camera(k), overview(t), loop, shot}, plus day:true and glide:true.
   Presentation only. */
(()=>{'use strict';
const BM3D=window.BM3D;if(!BM3D||!BM3D.geo)return;
const G=BM3D.geo;
function rng(seed){let a=seed>>>0;return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const lerp=(a,b,k)=>a+(b-a)*k,c01=x=>x<0?0:x>1?1:x,ease=x=>{x=c01(x);return x*x*(3-2*x)},easeIO=x=>{x=c01(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const seg=(p,a,b)=>c01((p-a)/(b-a)),L3=(a,b,k)=>[lerp(a[0],b[0],k),lerp(a[1],b[1],k),lerp(a[2],b[2],k)];

/* one brand colour on a white world */
/* 1C80: the ground is a soft green land (it was white paper), the roads and yards read against it, the greens are fuller */
const C={blue:'#1d4fb8',blue2:'#2f62d9',navy:'#182a5c',white:'#f7f8fa',paper:'#dde5d6',light:'#e3e8ec',concrete:'#d9dde2',gray:'#b4bdc6',mid:'#8a949f',
  dark:'#474e57',ink:'#2b3037',glass:'#2b3440',road:'#bcc4cc',warm:'#ffcf73',wood:'#cf9a58',steel:'#d0d7de',
  grass:['#b4cba2','#a5bf92','#c0d5b0','#9bb689'],teal:['#5b9667','#4c8659','#66a272','#578f62'],palm:['#4a8c59','#56996a','#427c50'],sand:'#ebe1c6'};
/* 1C80 · the film was a white model under a white sky — pale, and the foreground faded out. Now: a clear morning.
   Sky-blue haze far away only, warm low sun, deeper shadows, fuller colour; the lens keeps more of the picture sharp. */
const THEMES={day:{theme:{bg:'#dfe7f1',fog:'#e1e8f2',fogSun:'#f6efe3',hor:'#eaf0f7',fogNear:1500,fogFar:5200,sky:'#eef3f9',gnd:'#9fb0bf',
   light:[-.5,.74,-.4],lightC:'#fff6e8',lightK:.86,rim:0,rimC:'#ffffff',spec:.26,bloom:.2,emisBoost:1,pbr:true,metal:.04,rough:.7,detail:0,panel:4,ao:.42,
   grade:{exposure:1.03,contrast:1.12,sat:1.02,lift:[.002,.004,.008],gain:[1,1,1]},vignette:.08,grain:0,
   shadow:{center:null,radius:170,size:2048,bias:.0011,strength:.74},cine:{ca:0,flare:0,letter:0,rays:0,tilt:0,tiltC:.5,tiltW:.34}},sea:{deep:'#1f4f9e',shallow:'#3f78d6',skyC:'#d9e5f6',spec:.5,glitter:.25}},
  /* 1C88 · the dark theme films the same world at dusk: a deep blue sky, a warm low sun, the windows lit */
  dusk:{theme:{bg:'#111b2f',fog:'#18243d',fogSun:'#4a4560',hor:'#2a3b5e',fogNear:1400,fogFar:4800,sky:'#1a2742',gnd:'#2b3445',
   light:[-.45,.62,-.35],lightC:'#ffe2bf',lightK:.9,rim:.14,rimC:'#9dbbff',spec:.32,bloom:.3,emisBoost:2.4,pbr:true,metal:.04,rough:.7,detail:0,panel:4,ao:.42,
   grade:{exposure:1.05,contrast:1.05,sat:1,lift:[.006,.01,.02],gain:[1,1,1.02]},vignette:.12,grain:0,
   shadow:{center:null,radius:170,size:2048,bias:.0011,strength:.62},cine:{ca:0,flare:0,letter:0,rays:0,tilt:0,tiltC:.5,tiltW:.34}},sea:{deep:'#0f2a5c',shallow:'#2a56a8',skyC:'#4a5f8c',spec:.55,glitter:.3}}};

/* ── shapes ───────────────────────────────────────────────────────────────────────────────────────────────────── */
// a faceted blob (icosphere with flat faces): tree crowns, hills of the islands, bushes
function facetGeo(R,sub){const t=(1+Math.sqrt(5))/2;let V=[[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],[0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]].map(v=>{const l=Math.hypot(v[0],v[1],v[2]);return[v[0]/l,v[1]/l,v[2]/l]});
  let F=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
  for(let s=0;s<(sub||0);s++){const cache={};const mid=(a,b)=>{const k=a<b?a+'_'+b:b+'_'+a;if(cache[k]!=null)return cache[k];const m=[(V[a][0]+V[b][0])/2,(V[a][1]+V[b][1])/2,(V[a][2]+V[b][2])/2];const l=Math.hypot(m[0],m[1],m[2]);V.push([m[0]/l,m[1]/l,m[2]/l]);return cache[k]=V.length-1};
    const NF=[];for(const [a,b,c] of F){const ab=mid(a,b),bc=mid(b,c),ca=mid(c,a);NF.push([a,ab,ca],[b,bc,ab],[c,ca,bc],[ab,bc,ca])}F=NF}
  V=V.map(v=>{const k=.84+R()*.26;return[v[0]*k,v[1]*k,v[2]*k]});
  const P=[],N=[],I=[];for(const f of F){let a=V[f[0]],b=V[f[1]],c=V[f[2]];const u=[b[0]-a[0],b[1]-a[1],b[2]-a[2]],w=[c[0]-a[0],c[1]-a[1],c[2]-a[2]];let n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]];
    const l=Math.hypot(n[0],n[1],n[2])||1;n=[n[0]/l,n[1]/l,n[2]/l];if(n[0]*(a[0]+b[0]+c[0])+n[1]*(a[1]+b[1]+c[1])+n[2]*(a[2]+b[2]+c[2])<0){n=[-n[0],-n[1],-n[2]];const tmp=b;b=c;c=tmp}
    for(const p of[a,b,c]){P.push(p[0],p[1],p[2]);N.push(n[0],n[1],n[2]);I.push(I.length)}}
  return G.raw(P,N,I)}
// a flat strip along a path (roads, lane marks, foam), always facing up
function stripGeo(pts,w,y,dash){const P=[],N=[],I=[];const L=pts.length;
  const side=i=>{const a=pts[Math.max(0,i-1)],b=pts[Math.min(L-1,i+1)];let dx=b[0]-a[0],dz=b[1]-a[1];const l=Math.hypot(dx,dz)||1;return[-dz/l,dx/l]};
  let acc=0;for(let i=0;i<L-1;i++){const p=pts[i],q=pts[i+1],d=Math.hypot(q[0]-p[0],q[1]-p[1]);acc+=d;if(dash&&Math.floor(acc/dash)%2)continue;
    const s0=side(i),s1=side(i+1),h=w/2;const v=[[p[0]+s0[0]*h,p[1]+s0[1]*h],[p[0]-s0[0]*h,p[1]-s0[1]*h],[q[0]-s1[0]*h,q[1]-s1[1]*h],[q[0]+s1[0]*h,q[1]+s1[1]*h]];
    const b=P.length/3;for(const [x,z] of v){P.push(x,y,z);N.push(0,1,0)}
    // winding: counter-clockwise seen from above
    const cr=(v[1][0]-v[0][0])*(v[2][1]-v[0][1])-(v[1][1]-v[0][1])*(v[2][0]-v[0][0]);if(cr<0)I.push(b,b+1,b+2,b,b+2,b+3);else I.push(b,b+2,b+1,b,b+3,b+2)}
  return G.raw(P,N,I)}
function catmull(pts,n){const out=[];for(let i=0;i<pts.length-1;i++){const p0=pts[Math.max(0,i-1)],p1=pts[i],p2=pts[i+1],p3=pts[Math.min(pts.length-1,i+2)];
    for(let k=0;k<n;k++){const t=k/n,t2=t*t,t3=t2*t;out.push([0,1].map(d=>.5*((2*p1[d])+(-p0[d]+p2[d])*t+(2*p0[d]-5*p1[d]+4*p2[d]-p3[d])*t2+(-p0[d]+3*p1[d]-3*p2[d]+p3[d])*t3)))}}
  out.push(pts[pts.length-1].slice());return out}
function pathLen(pts){const acc=[0];for(let i=1;i<pts.length;i++)acc.push(acc[i-1]+Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]));return acc}
function pathAt(pts,acc,u){const d=c01(u)*acc[acc.length-1];let i=1;while(i<acc.length-1&&acc[i]<d)i++;const k=(d-acc[i-1])/((acc[i]-acc[i-1])||1);const a=pts[i-1],b=pts[i];
  return{x:lerp(a[0],b[0],k),z:lerp(a[1],b[1],k),yaw:Math.atan2(-(b[1]-a[1]),b[0]-a[0])}}
function signCanvas(text,sub,w,h,bg,fg,up){try{const c=document.createElement('canvas');if(!c||!c.getContext)return null;c.width=w;c.height=h;const x=c.getContext('2d');if(!x)return null;
  if(bg){x.fillStyle=bg;x.fillRect(0,0,w,h)}x.fillStyle=fg;x.textBaseline='middle';x.textAlign='center';
  if(up){x.translate(w/2,h/2);x.rotate(-Math.PI/2);x.font=`800 ${Math.round(w*.56)}px "Inter","Segoe UI",Arial,sans-serif`;x.fillText(text,0,w*.04);return c}
  x.font=`800 ${Math.round(h*.6)}px "Inter","Segoe UI",Arial,sans-serif`;
  x.fillText(text,w/2,h*(sub?.42:.55));if(sub){x.font=`600 ${Math.round(h*.18)}px "Inter","Segoe UI",Arial,sans-serif`;x.fillText(sub,w/2,h*.82)}return c}catch(e){return null}}

function wheel(B,x,y,z,r,w){B.cyl(r,w,{seg:9,x,y,z:z-w/2,rx:Math.PI/2,c:'#24282d'});B.cyl(r*.5,w+.04,{seg:6,x,y,z:z-w/2-.02,rx:Math.PI/2,c:'#9aa2aa'})}
// a prime mover and its trailer, front at +x, centred on the middle of the rig
function truckGeo(kind,cab){const B=new BM3D.Builder();cab=cab||C.blue;
  B.box(3.2,.6,2.4,{x:6.3,y:.5,c:C.ink});B.box(2.7,2.8,2.5,{x:6.6,y:1.05,c:cab});B.box(.06,1.15,2.2,{x:7.97,y:2.35,c:C.glass});B.box(2.7,.55,2.5,{x:6.6,y:3.85,c:C.white});
  B.box(.1,.5,2.3,{x:8.0,y:1.2,c:'#e8ecef'});for(const z of[-1.3,1.3])B.box(.5,.7,.12,{x:7.5,y:2.6,z,c:C.ink});
  for(const x of[7.3,5.1])for(const z of[-1.05,1.05])wheel(B,x,.55,z,.55,.45);
  if(kind==='box'){B.box(13.4,3.7,2.55,{x:-2.2,y:1.0,c:cab});B.box(13.42,.35,2.57,{x:-2.2,y:3.95,c:C.white});B.box(13.6,.35,2.3,{x:-2.2,y:.65,c:C.ink});
    for(const x of[-6.4,-7.7,-9.0])for(const z of[-1.05,1.05])wheel(B,x,.55,z,.55,.45)}
  else if(kind==='low'){B.box(14,.5,2.6,{x:-2.4,y:1.05,c:C.dark});B.box(14,.18,2.66,{x:-2.4,y:1.55,c:cab});B.box(2.4,1.2,2.5,{x:4.3,y:.6,c:C.dark});
    for(const x of[-4,-5.3,-6.6,-7.9])for(const z of[-1.05,1.05])wheel(B,x,.5,z,.5,.42);
    for(const x of[-5.6,1.0])B.box(1.1,.7,2.3,{x,y:1.73,c:C.wood})}
  else if(kind==='flat'){B.box(13,.5,2.5,{x:-2.2,y:1.0,c:C.dark});for(let k=0;k<3;k++)B.box(3.4,1.4,2.2,{x:-6.2+k*4,y:1.5,c:[C.wood,C.gray,C.wood][k]});for(const x of[-6.6,-7.9])for(const z of[-1.05,1.05])wheel(B,x,.55,z,.55,.45)}
  else if(kind==='ffb'){B.box(8,.4,2.5,{x:1.6,y:.9,c:C.dark});B.box(7.6,1.6,2.4,{x:1.6,y:1.3,c:'#7a8590'});B.box(7.2,.9,2.1,{x:1.6,y:2.5,c:'#b8552f'});
    for(const x of[-1.2])for(const z of[-1.05,1.05])wheel(B,x,.55,z,.55,.45)}
  return B.build()}
function carGeo(col){const B=new BM3D.Builder();B.box(4.4,.9,1.9,{y:.35,c:col});B.box(2.4,.75,1.75,{x:-.3,y:1.25,c:col});B.box(2.42,.5,1.6,{x:-.3,y:1.35,c:C.glass});
  for(const x of[-1.4,1.4])for(const z of[-.85,.85])wheel(B,x,.36,z,.36,.3);return B.build()}
function personGeo(vest){const B=new BM3D.Builder();B.box(.5,.85,.32,{y:0,c:'#2f3a4c'});B.box(.56,.8,.36,{y:.85,c:vest||'#f08a24'});B.sphere(.17,{ws:6,hs:5,y:1.82,c:'#d4a986'});B.sphere(.2,{ws:6,hs:4,y:1.93,sy:.6,c:C.white});return B.build()}
// the boiler: a steam drum with dished ends, nozzles and the BoilerMech blue bands, along x, centred
function boilerGeo(){const B=new BM3D.Builder();const r=1.55,len=9;
  B.cyl(r,len,{seg:28,x:len/2,rz:Math.PI/2,c:'#dde2e7'});for(const s of[-1,1])B.sphere(r,{ws:24,hs:12,x:s*len/2,sx:.42,c:'#dde2e7'});
  for(const x of[-2.6,2.6])B.cyl(r*1.03,.55,{seg:28,x:x+.27,rz:Math.PI/2,c:C.blue});
  for(const x of[-3,-1,1,3])B.cyl(.18,.6,{seg:8,x,y:r-.1,c:'#9aa3ab'});B.cyl(.42,.35,{seg:12,x:0,y:r-.05,c:'#9aa3ab'});
  return B.build()}

/* ── the world ────────────────────────────────────────────────────────────────────────────────────────────────── */
function diorama(eng,o){o=o||{};const P=THEMES[o.theme]||THEMES.day;const R=rng(23),RT=rng(71);
  eng.theme=Object.assign({},eng.theme,P.theme,{shadow:Object.assign({},P.theme.shadow,{center:()=>eng.cam.target})});
  eng.cam.near=1;eng.cam.far=6000;eng.cam.fov=24;eng.sky=null;
  const grp=eng.group();eng.add(grp);const add=m=>{grp.add(m);return m};
  const std=(g,m)=>add(eng.mesh(g,Object.assign({type:'std',color:'#ffffff'},m||{})));
  /* 1C81: tree crowns are one icosahedron (20 faces, was 80) and palms have six fronds (was eight): the model looks the same
     from the camera, the film builds about twice as fast and draws far fewer triangles (it was slow to start and stuttered) */
  const FAC=[0,1,2,3,4,5].map(()=>facetGeo(RT,0));
  const tree=(B,x,z,s,y)=>{s=(s||1)*1.7;y=y||0;B.cyl(.2*s,2.4*s,{seg:4,x,y,z,c:'#8b8178'});B.part(FAC[Math.floor(RT()*FAC.length)],{x,y:y+3.55*s,z,sx:1.72*s,sy:2.3*s,sz:1.72*s,ry:RT()*6.283,c:C.teal[Math.floor(RT()*4)]})};
  const bush=(B,x,z,s)=>{s=(s||1)*1.5;B.part(FAC[Math.floor(RT()*FAC.length)],{x,y:.55*s,z,sx:1.44*s,sy:.83*s,sz:1.44*s,ry:RT()*6.283,c:C.teal[Math.floor(RT()*4)]})};
  const palm=(B,x,z,s)=>{s=s||1;const h=(4.6+RT()*2.2)*s,lean=(RT()-.5)*.16;B.cyl(.34*s,h,{seg:5,rt:.24*s,x,z,rz:lean,c:'#8a7a68'});const tx=x-Math.sin(lean)*h;
    const n=6,a0=RT()*6.28;for(let k=0;k<n;k++){const a=a0+k/n*Math.PI*2+(RT()-.5)*.25;B.part(G.box(4.5*s,.13,1.1*s),{x:tx+Math.cos(a)*1.95*s,y:h+.15,z:z+Math.sin(a)*1.95*s,ry:-a,rz:-.36-RT()*.12,c:C.palm[Math.floor(RT()*3)]})}
    B.sphere(.6*s,{ws:5,hs:3,x:tx,y:h,z,c:'#4b6b3a'})};
  const person=(x,z,yaw,vest,y)=>{const m=std(personGeo(vest),{rough:.8});m.set([x,y||0,z],[0,yaw||0,0]);return m};
  const shipsAndCranes=[];

  /* ground: four pieces of land on a bright sea; the edges are the sides of a model */
  {const B=new BM3D.Builder();
   const land=(x0,x1,z0,z1)=>{B.box(x1-x0,3.4,z1-z0,{x:(x0+x1)/2,y:-3.4,z:(z0+z1)/2,c:'#d8c9a3'});B.box(x1-x0,.02,z1-z0,{x:(x0+x1)/2,y:-.02,z:(z0+z1)/2,c:C.paper})};
   land(-330,470,-420,210);land(470,705,-420,40);land(1140,1395,-420,40);land(1395,2050,-420,210);
   // quay walls with fenders and bollards
   for(const [x0,x1] of[[480,700],[1145,1390]]){B.box(x1-x0,3.0,.8,{x:(x0+x1)/2,y:-3.0,z:40.2,c:'#9ba4ad'});for(let x=x0+6;x<x1;x+=12){B.box(.9,1.6,.5,{x,y:-2.2,z:40.75,c:C.ink});B.cyl(.35,.6,{seg:8,x:x+6,y:0,z:38.8,c:C.dark})}}
   std(B.build(),{rough:.85});}
  // the sea: bright, rippled, light cells drifting
  {const sea=add(eng.mesh(G.plane(9000,9000,60,60),{type:'water',deep:P.sea.deep,shallow:P.sea.shallow,skyC:P.sea.skyC,amp:0,spec:P.sea.spec,glitter:P.sea.glitter,micro:.75,microS:.8,cells:.55,cellS:.055}));sea.position=[800,-1.1,0];sea.order=-8;
   // white foam along the quays and the beaches
   const F=new BM3D.Builder();for(const [x0,x1] of[[480,700],[1145,1390]])F.box(x1-x0,.06,2.2,{x:(x0+x1)/2,y:-.98,z:42,c:'#ffffff',e:.75});
   for(const [x0,x1,z] of[[-330,470,210],[1395,2050,210]])F.box(x1-x0,.06,3,{x:(x0+x1)/2,y:-.98,z:z+2,c:'#ffffff',e:.6});
   F.box(3,.06,250,{x:706.5,y:-.98,z:-85,c:'#ffffff',e:.6});F.box(3,.06,250,{x:1138.5,y:-.98,z:-85,c:'#ffffff',e:.6});F.box(3,.06,172,{x:471.5,y:-.98,z:125,c:'#ffffff',e:.6});F.box(3,.06,172,{x:1393.5,y:-.98,z:125,c:'#ffffff',e:.6});
   add(eng.mesh(F.build(),{type:'unlit',blend:'alpha',depthWrite:false,opacity:.85,cull:false})).order=-7}

  /* 1 · the BoilerMech factory, Subang ───────────────────────────────────────────────────────────── */
  const GANTRY={x:14,z:4};let gantryHook,gantryTrolley;
  {const B=new BM3D.Builder();const HX=-40,HZ=-46,HL=120,HD=52,HH=18;const front=HZ+HD/2;
   // forecourt, parking, gate road
   B.box(238,.05,60,{x:-41,y:0,z:8,c:C.concrete});for(const r of[0,1])for(let k=0;k<13;k++)B.box(.25,.06,7,{x:-159.4+k*4.8,y:.01,z:24+r*9,c:'#ffffff'});
   for(let k=0;k<6;k++)B.box(.3,.06,16,{x:-96+k*9,y:.01,z:-8,c:'#ffffff'});
   // the hall: closed on the left, cut open on the right so the shop floor shows
   const OX=HX+HL*.2;   // the cut
   B.box(HL,HH,1,{x:HX,z:HZ-HD/2+.5,c:C.white});B.box(1,HH,HD,{x:HX-HL/2+.5,z:HZ,c:C.white});B.box(1,6,HD,{x:HX+HL/2-.5,z:HZ,c:C.white});
   B.box(OX-(HX-HL/2),HH,1,{x:(HX-HL/2+OX)/2,z:front-.5,c:C.white});B.box(HX+HL/2-OX,2.2,1,{x:(OX+HX+HL/2)/2,z:front-.5,c:C.white});
   B.box(OX-(HX-HL/2)+.4,1.2,HD+.4,{x:(HX-HL/2+OX)/2,y:HH,z:HZ,c:'#5d636a'});
   for(let k=0;k<4;k++)B.box(OX-(HX-HL/2)-10,.25,2.2,{x:(HX-HL/2+OX)/2,y:HH+1.2,z:HZ-18+k*12,c:'#e8eef3'});
   for(const [x,z] of[[-88,-60],[-70,-35],[-52,-58]]){B.box(5,2.2,4,{x,y:HH+1.2,z,c:'#c9d0d6'});B.box(4.6,.3,3.6,{x,y:HH+3.4,z,c:C.mid})}
   // the brand band and the dock doors on the closed part
   B.box(OX-(HX-HL/2)-.2,6,.25,{x:(HX-HL/2+OX)/2,y:HH-6.4,z:front+.1,c:C.blue});
   for(let k=0;k<7;k++){const x=HX-HL/2+8+k*9.4;B.box(4.4,5.2,.2,{x,z:front+.12,c:'#3b424a'});B.box(5,.5,1.6,{x,y:5.6,z:front+.8,c:C.mid});B.box(4.4,.08,3.2,{x,y:.02,z:front+2,c:'#e9c547'})}
   // shop floor: the overhead crane on its runway, drums on saddles, plates, crates, a welding bay
   B.box(HX+HL/2-OX,.08,HD-1,{x:(OX+HX+HL/2)/2,y:.02,z:HZ,c:'#c9cfd5'});
   for(const z of[HZ-HD/2+2,front-2])B.box(HX+HL/2-OX,1,.8,{x:(OX+HX+HL/2)/2,y:13,z,c:C.mid});
   for(let x=OX+4;x<HX+HL/2;x+=11)for(const z of[HZ-HD/2+1.6,front-1.6]){B.box(.9,13,.9,{x,z,c:'#9aa3ac'})}
   B.box(2.2,1.6,HD-4,{x:OX+18,y:14,z:HZ,c:C.blue});B.box(3,1.8,3,{x:OX+18,y:12.2,z:HZ+6,c:C.ink});
   for(const [x,z] of[[OX+10,HZ-10],[OX+28,HZ-12]]){B.box(1.2,1.2,3.4,{x:x-3,z,c:C.dark});B.box(1.2,1.2,3.4,{x:x+3,z,c:C.dark});B.part(boilerGeo(),{x,y:2.75,z})}
   for(let k=0;k<4;k++)B.box(6,.25,2.5,{x:OX+8+k*.2,y:k*.26,z:HZ+14,c:'#7f8a95'});
   for(let k=0;k<6;k++)B.box(2.4,1.8,2,{x:OX+30+(k%3)*2.8,y:Math.floor(k/3)*1.8,z:HZ+12,c:C.wood});
   // the yard gantry (Goliath crane) that loads the low-loader
   const gx=GANTRY.x,gz=GANTRY.z;for(const z of[gz-14,gz+14])for(const x of[gx-9,gx+9])B.box(1.1,15,1.1,{x,z,c:C.blue});
   for(const z of[gz-14,gz+14])B.box(20,1.6,1.5,{x:gx,y:15,z,c:C.blue});for(const x of[gx-9,gx+9])B.box(1.4,1.4,30,{x,y:15.2,z:gz,c:C.blue});
   for(const x of[gx-9,gx+9])for(const z of[gz-14,gz+14])B.box(2.2,.8,2.2,{x,y:0,z,c:C.ink});
   // the office: dark glass, warm windows, a blue entrance canopy
   const ox=-132,oz=-6;B.box(36,13,22,{x:ox,z:oz,c:C.glass});B.box(36.6,.8,22.6,{x:ox,y:13,z:oz,c:C.white});
   for(let f=0;f<3;f++){B.box(36.4,.55,22.4,{x:ox,y:f*4.3+.2,z:oz,c:C.white});for(let k=0;k<9;k++){if(R()<.3)continue;B.box(2.9,2.2,.1,{x:ox-15.5+k*3.9,y:f*4.3+1.3,z:oz+11.06,c:C.warm,e:.55})}
     for(let k=0;k<5;k++){if(R()<.35)continue;B.box(.1,2.2,2.9,{x:ox-18.06,y:f*4.3+1.3,z:oz-8+k*4,c:C.warm,e:.55})}}
   B.box(8,.5,4,{x:ox+6,y:4.2,z:oz+13,c:C.blue});for(const x of[ox+2.6,ox+9.4])B.box(.3,4.2,.3,{x,z:oz+14.6,c:C.gray});
   // trees and bushes around the site, planters in the car park
   // the main road along the front of the site, joining the hill road; the gate pylon with the name
   std(stripGeo([[-330,52],[-120,52],[20,52],[40,40],[44,14],[44,6]],10,.11),{color:'#c3cad1',rough:.9});std(stripGeo([[-330,52],[-120,52],[20,52],[40,40],[44,14]],.3,.14,4),{color:'#ffffff'});
   B.box(1.6,16,5,{x:58,y:0,z:28,c:C.blue});B.box(1.8,1.2,5.2,{x:58,y:16,z:28,c:C.white});
   // trailers parked in the front yard, ready for the next loads
   for(let k=0;k<4;k++){const m=std(truckGeo(k===2?'flat':'box'),{rough:.45,metal:.15});m.set([-70+k*13,0,22],[0,-Math.PI/2+.35,0])}
   // crates waiting for the next truck, a forklift
   for(let k=0;k<8;k++)B.box(3.2,2.2-(k%3)*.3,2.4,{x:-12+(k%4)*3.6,y:Math.floor(k/4)*2.2,z:-8,c:k%3?C.wood:'#b88a55'});
   B.box(2.2,1.6,1.4,{x:-2,y:.3,z:4,c:C.blue});B.box(.2,3.6,1.2,{x:-.8,y:.3,z:4,c:C.dark});B.box(1.6,.15,1.1,{x:.2,y:.5,z:4,c:C.dark});B.box(1.4,.2,1.3,{x:-2.4,y:2.6,z:4,c:C.dark});
   // steel stock beside the gantry: plates, beams, a pipe rack
   for(let k=0;k<5;k++)B.box(9,.4,3,{x:40,y:k*.42,z:-14,c:k%2?'#8b96a1':'#a3adb6'});for(let k=0;k<4;k++)B.box(10,.6,.6,{x:40,y:k*.62,z:-8-k*.1,c:C.blue});
   for(let k=0;k<6;k++)B.cyl(.5,9,{seg:10,x:36,y:.5+Math.floor(k/3)*1,z:-24+(k%3)*1.1,rz:-Math.PI/2,c:'#9aa3ab'});
   // a dense wood between the road and the shore, groves around the office and the hall
   for(let i=0;i<120;i++){const x=-320+R()*390,z=64+R()*140;tree(B,x,z,.85+R()*.5)}
   for(let i=0;i<18;i++)tree(B,-175+R()*30,-60+R()*80,.9+R()*.4);
   for(let i=0;i<26;i++){const x=-320+R()*60,z=-190+R()*240;tree(B,x,z,.9+R()*.5)}
   for(let k=0;k<12;k++){tree(B,-160+k*9.5,42,.85);bush(B,-156+k*9.5,44.5,.7)}
   for(let k=0;k<6;k++)tree(B,62+k*4,-30+k*9,.8+R()*.3);
   for(let i=0;i<60;i++){const x=-300+R()*370,z=-90-R()*150;tree(B,x,z,.85+R()*.5)}
   std(B.build(),{rough:.78,metal:.03});
   // parked cars
   const CC=[C.white,'#c9cfd5','#2f3640','#e8ebee','#8d97a1',C.blue];for(let r=0;r<2;r++)for(let k=0;k<12;k++){if(R()<.22)continue;const m=std(carGeo(CC[Math.floor(R()*6)]),{rough:.5,metal:.2});m.set([-157+k*4.8,0,24+r*9],[0,Math.PI/2+(r?Math.PI:0),0])}
   // trucks at the docks, BoilerMech on the side
   const tex=signCanvas('BoilerMech','ENERGY',1024,256,null,'#ffffff'),texT=signCanvas('BoilerMech','',1024,256,null,'#ffffff');const SIGN={type:'tex',color:'#ffffff',mip:true,blend:'alpha',depthWrite:false};
   if(tex){const sg=add(eng.mesh(G.plane(24,6),Object.assign({tex},SIGN)));sg.order=4;sg.set([(HX-HL/2+OX)/2,HH-3.4,front+.3],[Math.PI/2,0,0])}
   for(let k=0;k<5;k++){if(k===2)continue;const x=HX-HL/2+8+k*9.4;const m=std(truckGeo('box'),{rough:.45,metal:.15});m.set([x,0,front+10.3],[0,-Math.PI/2,0]);
     if(texT){const s=add(eng.mesh(G.plane(9,2.25),Object.assign({tex:texT},SIGN)));s.order=4;s.set([x-1.33,2.7,front+10.3-2.2],[Math.PI/2,-Math.PI/2,0])}}
   {const pt=signCanvas('BoilerMech','',128,512,null,'#ffffff',true);if(pt){const sg=add(eng.mesh(G.plane(2.6,10.4),{type:'tex',tex:pt,color:'#ffffff',mip:true,blend:'alpha',depthWrite:false}));sg.order=4;sg.set([57.15,9.4,28],[Math.PI/2,-Math.PI/2,0])}}
   {const B2=new BM3D.Builder();B2.box(19,1.4,2.2,{y:0,c:C.blue});std(B2.build(),{rough:.5}).set([gx,16.4,gz]);const B3=new BM3D.Builder();B3.box(3,1.8,3,{y:-1,c:C.ink});gantryTrolley=std(B3.build(),{rough:.5});gantryTrolley.set([gx,16.4,gz])}
   for(const [x,z,y] of[[-60,-4],[-55,6],[8,-12],[22,16],[-130,10],[-20,20],[OX+12,HZ-4],[OX+24,HZ+3]])person(x,z,R()*6.28,R()<.5?'#f08a24':'#e9d84a',y)}

  /* 2 · over the hills to the port ──────────────────────────────────────────────────────────────────────── */
  const ROADK=[[16,4],[44,6],[76,12],[115,30],[160,22],[200,-12],[240,-48],[290,-58],[335,-30],[370,10],[410,28],[450,12],[490,-14],[530,-16],[560,-14]];
  const road=catmull(ROADK,10),roadAcc=pathLen(road);
  {const B=new BM3D.Builder();
   // the hills: a faceted green landscape that leaves the road in its valley
   const X0=80,X1=470,Z0=-410,Z1=205,S=5;const nx=Math.round((X1-X0)/S),nz=Math.round((Z1-Z0)/S);
   const dRoad=(x,z)=>{let m=1e9;for(let i=0;i<road.length-1;i+=1){const a=road[i],b=road[i+1];const vx=b[0]-a[0],vz=b[1]-a[1],l2=vx*vx+vz*vz||1;let t=((x-a[0])*vx+(z-a[1])*vz)/l2;t=c01(t);const dx=a[0]+vx*t-x,dz=a[1]+vz*t-z;const d=dx*dx+dz*dz;if(d<m)m=d}return Math.sqrt(m)};
   const bumps=[];for(let i=0;i<26;i++)bumps.push([X0+R()*(X1-X0),Z0+R()*(Z1-Z0),18+R()*42,8+R()*22]);
   const H=[];for(let j=0;j<=nz;j++){H.push([]);for(let i=0;i<=nx;i++){const x=X0+i*S,z=Z0+j*S;let h=0;for(const [bx,bz,r,a] of bumps){const d2=((x-bx)**2+(z-bz)**2)/(r*r);h+=a*Math.exp(-d2)}
     const edge=Math.min(c01((x-X0)/40),c01((X1-x)/40),c01((z-Z0)/30),c01((Z1-z)/26));const rd=c01((dRoad(x,z)-9)/26);h*=ease(rd)*ease(edge);h+=(R()-.5)*.8*ease(rd)*edge;H[j].push(Math.max(0,h))}}
   const Pp=[],Nn=[],Ii=[],Cc=[];const GL=BM3D.color('#bfe2ac'),GM=BM3D.color('#9ed38b'),GH=BM3D.color('#7fbf70'),PA=BM3D.color(C.paper);
   for(let j=0;j<=nz;j++)for(let i2=0;i2<=nx;i2++){const x=X0+i2*S,z=Z0+j*S,h=H[j][i2]*1.35;const hx=(H[j][Math.min(nx,i2+1)]-H[j][Math.max(0,i2-1)])*1.35/(2*S),hz=(H[Math.min(nz,j+1)][i2]-H[Math.max(0,j-1)][i2])*1.35/(2*S);
     const l=Math.hypot(hx,1,hz);Pp.push(x,h+.04,z);Nn.push(-hx/l,1/l,-hz/l);
     const k1=c01(h/12),k2=c01((h-12)/16),g=[0,1,2].map(d=>lerp(lerp(GL[d],GM[d],k1),GH[d],k2)*(1+(R()-.5)*.04));
     const e=Math.min(c01((x-X0)/46),c01((X1-x)/46),c01((z-Z0)/30),c01((Z1-z)/22));const m=ease(e);Cc.push(lerp(PA[0],g[0],m),lerp(PA[1],g[1],m),lerp(PA[2],g[2],m),0)}
   for(let j=0;j<nz;j++)for(let i2=0;i2<nx;i2++){const a=j*(nx+1)+i2,b=a+1,c=a+nx+2,d=a+nx+1;Ii.push(a,d,c,a,c,b)}
   const hg=G.raw(Pp,Nn,Ii);hg.col=new Float32Array(Cc);std(hg,{rough:.95,spec:.05});
   // trees on the slopes, oil-palm blocks on the flats, a village
   const hAt=(x,z)=>{const i=Math.max(0,Math.min(nx,Math.round((x-X0)/S))),j=Math.max(0,Math.min(nz,Math.round((z-Z0)/S)));return H[j][i]};
   for(let i=0;i<260;i++){const x=X0+20+R()*(X1-X0-40),z=Z0+20+R()*(Z1-Z0-40);if(dRoad(x,z)<11)continue;const h=hAt(x,z);if(h<3&&R()<.6)continue;
     tree(B,x,z,.8+R()*.5,h*1.35-.2)}
   for(let c=0;c<30;c++){const cx=X0+40+R()*(X1-X0-80),cz=Z0+40+R()*(Z1-Z0-80);if(dRoad(cx,cz)<28)continue;const n=16+Math.floor(R()*18);
     for(let k=0;k<n;k++){const a=R()*6.283,d=Math.sqrt(R())*22,x=cx+Math.cos(a)*d,z=cz+Math.sin(a)*d;if(dRoad(x,z)<11)continue;tree(B,x,z,.75+R()*.45,hAt(x,z)*1.35-.2)}}
   for(const [cx,cz,nx2,nz2] of[[150,120,7,5],[300,110,8,4],[420,-150,6,6]])for(let a=0;a<nx2;a++)for(let b=0;b<nz2;b++){const x=cx+a*9+(b%2)*4.5,z=cz+b*9;if(dRoad(x,z)<11)continue;palm(B,x,z,.85)}
   for(let k=0;k<6;k++){const x=118+k*13,z=70+(k%2)*9;B.box(8,4,7,{x,z,c:C.white});B.box(8.6,.4,7.6,{x,y:4,z,c:k%3?'#b6553a':C.blue})}
   std(B.build(),{rough:.82});
   // the road, its white edges and the dashed centre line
   std(stripGeo(road,9.5,.16),{rough:.9,color:'#c3cad1'});std(stripGeo(road,.3,.2,4),{color:'#ffffff',rough:.9});
   const off=(pts,d)=>pts.map((p,i)=>{const a=pts[Math.max(0,i-1)],b=pts[Math.min(pts.length-1,i+1)];const dx=b[0]-a[0],dz=b[1]-a[1],l=Math.hypot(dx,dz)||1;return[p[0]-dz/l*d,p[1]+dx/l*d]});
   std(stripGeo(off(road,4.25),.28,.2),{color:'#ffffff'});std(stripGeo(off(road,-4.25),.28,.2),{color:'#ffffff'})}

  /* 3 · Port Klang ──────────────────────────────────────────────────────────────────────────────────── */
  const STS=[540,590,640],QZ=40,SHIPZ=63;const stsTrolley=[],stsHook=[];
  {const B=new BM3D.Builder();
   B.box(220,.05,36,{x:590,y:0,z:22,c:C.concrete});for(const z of[14,36])B.box(220,.08,.5,{x:590,y:.02,z,c:C.mid});
   B.box(220,.05,130,{x:590,y:-.012,z:-60,c:'#e3e7eb'});
   // container blocks with their rubber-tyred gantries
   const BOXES=[C.white,C.white,'#e6eaee',C.light,C.gray,C.blue,C.blue,'#9aa3ad',C.white,'#2a5fcf'];
   for(const [bx,bz] of[[515,-38],[575,-38],[635,-38],[515,-92],[575,-92],[635,-92]]){for(let r=0;r<6;r++)for(let b=0;b<4;b++){const h=1+Math.floor(R()*4);if(R()<.1)continue;
       for(let t=0;t<h;t++)B.box(12.2,2.55,2.44,{x:bx-19+b*12.7,y:t*2.6,z:bz-7+r*2.75,c:BOXES[Math.floor(R()*BOXES.length)]})}
     if(bx!==575){for(const x of[bx-26,bx+26])for(const z of[bz-10,bz+10])B.box(.9,13,.9,{x,z,c:C.blue});for(const x of[bx-26,bx+26])B.box(1.2,1.3,22,{x,y:13,z:bz,c:C.blue});B.box(54,1.2,1.4,{x:bx,y:13.2,z:bz+3,c:C.blue})}}
   // terminal office and the gate
   B.box(30,10,16,{x:680,z:-150,c:C.white});B.box(30.4,1.6,.3,{x:680,y:7.4,z:-141.9,c:C.blue});for(let k=0;k<6;k++)B.box(3.2,2.2,.1,{x:668+k*4.6,y:3,z:-141.9,c:C.glass});
   for(const z of[-24,-4])B.box(3,4,3,{x:500,y:0,z,c:C.white});B.box(6,.5,26,{x:500,y:5.4,z:-14,c:C.blue});for(const z of[-24,-4])B.box(.5,5.4,.5,{x:500,y:0,z:z+(z<-10?-2:2),c:C.gray});
   // the ship-to-shore cranes: white steel, blue machinery house, the boom over the berth
   for(const x of STS){for(const z of[14,36])for(const s of[-1,1]){B.box(1,44,1,{x:x+s*8,z,c:'#f3f5f7'});B.box(2.4,1.2,2.4,{x:x+s*8,y:0,z,c:C.ink})}
     for(const s of[-1,1]){B.box(1,1.1,24,{x:x+s*8,y:14,z:25,c:'#f3f5f7'});B.box(.9,1.7,118,{x:x+s*3,y:44,z:36,c:'#f3f5f7'})}
     for(const z of[14,36])B.box(17,1.1,1.1,{x,y:43,z,c:'#f3f5f7'});
     B.box(8,5,9,{x,y:46.2,z:2,c:C.blue});B.box(3,3,3,{x:x+5,y:40,z:30,c:C.ink});
     {const pts=[[x,46,-16],[x,62,12],[x,46,90]];for(let k=0;k<2;k++){const a=pts[k],b=pts[k+1],dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2],Ln=Math.hypot(dx,dy,dz);
       B.part(G.box(.35,Ln,.35),{x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,z:(a[2]+b[2])/2,rx:Math.atan2(dz,dy),c:'#dfe4e9'})}}
     B.box(1.1,18,1.1,{x,y:44,z:12,c:'#f3f5f7'})}
   for(let i=0;i<30;i++)tree(B,480+R()*220,-200-R()*150,.9+R()*.5);
   std(B.build(),{rough:.7,metal:.08});
   for(const x of STS){const tb=new BM3D.Builder();tb.box(6,2.6,5,{y:-2.6,c:C.ink});const tr=std(tb.build(),{rough:.5});tr.set([x,46,70]);stsTrolley.push(tr);
     const hb=new BM3D.Builder();hb.box(5,.6,12.4,{y:0,c:'#f0b72e'});const hk=std(hb.build(),{rough:.5});hk.set([x,30,70]);stsHook.push(hk)}
   }

  /* the vessel ─────────────────────────────────────────────────────────────────────────────────────────── */
  // hull, boot-top in BoilerMech blue, white sheer line, the house aft, containers — and a clear hatch with two saddles
  // amidships where the boiler travels
  function shipGeo(seed,len,gap){const Rs=rng(seed);const B=new BM3D.Builder();const L=len||150,W=24;const out=[];
    for(let i=0;i<=24;i++){const t=i/24;const x=-L/2+t*L;const w=t<.08?W/2*(.7+.3*t/.08):t>.78?W/2*Math.pow(1-(t-.78)/.22,.65):W/2;out.push([x,w])}
    const pts=out.map(p=>[p[0],p[1]]).concat(out.slice().reverse().map(p=>[p[0],-p[1]]));
    B.prism(pts.map(p=>[p[0]*.985,p[1]*.96]),3.4,{axis:'y',y:-2.4,c:C.blue});B.prism(pts,9.4,{axis:'y',y:1,c:C.navy});B.prism(pts.map(p=>[p[0]*.99,p[1]*.97]),.4,{axis:'y',y:10.4,c:'#5a4038'});
    B.prism(pts.map(p=>[p[0],p[1]*1.002]),.5,{axis:'y',y:9.9,c:C.white});
    const ax=-L/2+16;for(let k=0;k<5;k++){B.box(12,3,W-4-(k>3?2:0),{x:ax,y:10.8+k*3,c:C.white});B.box(.12,1,W-6,{x:ax+6.02,y:12+k*3,c:C.glass})}
    B.box(10,2.6,W+3,{x:ax+.5,y:25.8,c:'#eef1f3'});B.box(.12,1.2,W+1,{x:ax+5.52,y:26.7,c:C.glass});B.box(6,8,6,{x:ax-7,y:16,c:C.blue});B.box(6.1,1,6.1,{x:ax-7,y:23.6,c:C.ink});
    B.box(.5,8,.5,{x:ax+2,y:28.4,c:C.white});
    const CB=[C.white,C.white,'#e6eaee',C.light,C.gray,C.blue,'#2a5fcf','#9aa3ad'];
    for(let b=0;b<8;b++){const bx=ax+14+b*13;if(bx>L/2-14)break;if(gap&&Math.abs(bx)<13)continue;
      const rows=Math.round((W-6)/2.5);for(let r=0;r<rows;r++){const h=1+Math.floor(Rs()*4)-(r===0||r===rows-1?1:0);for(let t=0;t<h;t++)B.box(12.2,2.55,2.44,{x:bx,y:10.9+t*2.6,z:-(rows-1)*1.25+r*2.5,c:CB[Math.floor(Rs()*CB.length)]})}}
    if(gap){B.box(24,.3,18,{x:0,y:10.8,c:'#6b5246'});for(const x of[-3,3])B.box(1.4,1.2,3.4,{x,y:10.9,c:C.dark})}
    B.box(.6,6,.6,{x:L/2-6,y:10.8,c:C.white});return B.build()}
  const ship=std(shipGeo(5,150,true),{rough:.55,metal:.12});ship.order=1;
  const ship2=std(shipGeo(9,110,false),{rough:.55,metal:.12});ship2.order=1;
  const wakeMat={type:'unlit',blend:'alpha',depthWrite:false,opacity:.9,cull:false};
  const wake=add(eng.mesh((()=>{const W=new BM3D.Builder();for(let k=0;k<9;k++)W.box(10,.05,1.2+k*.9,{x:-80-k*10,y:0,z:0,c:'#ffffff',e:(1-k/9)*.8});for(const s of[-1,1])for(let k=0;k<10;k++)W.box(9,.05,.8,{x:-76-k*9,y:0,z:s*(12.5+k*1.6),c:'#ffffff',e:(1-k/10)*.7});for(const s of[-1,1])W.box(30,.05,.9,{x:62,y:0,z:s*8.2,c:'#ffffff',e:.65});return W.build()})(),wakeMat));wake.order=2;
  const wake2=add(eng.mesh((()=>{const W=new BM3D.Builder();for(let k=0;k<7;k++)W.box(9,.05,1+k*.8,{x:-60-k*9,y:0,z:0,c:'#ffffff',e:(1-k/7)*.7});return W.build()})(),Object.assign({},wakeMat,{opacity:.85})));wake2.order=2;

  /* 4 · the open sea: islands, a lighthouse, buoys ────────────────────────────────────────────────────────── */
  {const B=new BM3D.Builder();const isl=(x,z,r)=>{B.part(G.cyl(r*1.08,r*1.12,1.2,24),{x,y:-1.15,z,c:C.sand});B.part(FAC[0],{x,y:-1,z,sx:r,sy:r*.32,sz:r*.85,c:C.grass[1]});
      for(let k=0;k<Math.round(r/3);k++){const a=R()*6.28,d=R()*r*.55;palm(B,x+Math.cos(a)*d,z+Math.sin(a)*d*.8,.8)}};
   isl(860,-150,34);isl(930,-215,18);isl(1015,165,24);
   B.cyl(2.2,16,{seg:14,rt:1.6,x:1022,y:4,z:158,c:C.white});for(const y of[8,13])B.cyl(2.05,1.4,{seg:14,x:1022,y,z:158,rt:1.9,c:C.blue});B.cyl(1.9,2.2,{seg:10,x:1022,y:20,z:158,c:C.glass});B.cyl(2.3,.6,{seg:10,x:1022,y:22.2,z:158,rt:.4,c:C.ink});
   for(const [x,z] of[[760,30],[820,100],[1080,100],[1110,25]]){B.cyl(.7,2.2,{seg:8,x,y:-1.2,z,c:'#f0b72e'});B.cyl(.18,1.4,{seg:6,x,y:1,z,c:C.ink})}
   std(B.build(),{rough:.8});
   const foam={type:'unlit',color:'#ffffff',blend:'alpha',depthWrite:false,opacity:.75,cull:false};
   add(eng.mesh(G.ring(36,40,48),foam)).set([860,-.97,-150]);add(eng.mesh(G.ring(19,22,40),foam)).set([930,-.97,-215]);add(eng.mesh(G.ring(26,30,40),foam)).set([1015,-.97,165])}

  /* 5 · the port of discharge ──────────────────────────────────────────────────────────────────────────────── */
  const MHC={x:1290,z:8,bl:66};let mhcTop,mhcBoom,mhcHook;
  {const B=new BM3D.Builder();B.box(245,.05,36,{x:1267,y:0,z:22,c:C.concrete});B.box(245,.05,130,{x:1267,y:-.012,z:-60,c:'#e3e7eb'});
   B.box(60,12,34,{x:1205,z:-70,c:C.white});B.box(60.4,2,.3,{x:1205,y:9,z:-52.9,c:C.blue});for(let k=0;k<5;k++)B.box(6,7,.2,{x:1182+k*11.5,z:-52.9,c:'#3b424a'});B.box(61,.8,35,{x:1205,y:12,z:-70,c:'#c9d0d6'});
   B.box(16,7,12,{x:1355,z:-46,c:C.white});B.box(16.4,.6,12.4,{x:1355,y:7,z:-46,c:C.blue});for(let k=0;k<3;k++)B.box(3,2,.1,{x:1350+k*5,y:3.5,z:-39.95,c:C.warm,e:.4});
   const BOXES=[C.white,C.light,C.gray,C.blue,'#9aa3ad'];for(let r=0;r<5;r++)for(let b=0;b<3;b++){const h=1+Math.floor(R()*3);for(let t=0;t<h;t++)B.box(12.2,2.55,2.44,{x:1300+b*12.7,y:t*2.6,z:-48-r*2.75,c:BOXES[Math.floor(R()*5)]})}
   // the mobile harbour crane: an undercarriage on outriggers, a blue tower
   B.box(14,2.4,10,{x:MHC.x,y:0,z:MHC.z,c:C.ink});for(const sx of[-1,1])for(const sz of[-1,1])B.box(4,.8,4,{x:MHC.x+sx*9,y:0,z:MHC.z+sz*7,c:C.dark});
   B.cyl(2.4,22,{seg:16,x:MHC.x,y:2.4,z:MHC.z,c:C.blue});
   for(let i=0;i<24;i++)tree(B,1150+R()*240,-200-R()*160,.9+R()*.5);
   std(B.build(),{rough:.7,metal:.08});
   const tb=new BM3D.Builder();tb.box(9,6,8,{x:-1,y:0,c:C.blue});tb.box(.1,2,5,{x:3.52,y:3,c:C.glass});tb.box(4,3,6,{x:-6.5,y:0,c:C.mid});
   mhcTop=std(tb.build(),{rough:.55,metal:.1});
   const bb=new BM3D.Builder();bb.part(G.box(MHC.bl,1.6,1.8),{x:MHC.bl/2,c:C.blue});for(let k=1;k<MHC.bl/4;k++)bb.part(G.box(.22,2.2,1.9),{x:k*4,rz:.7,c:'#2c5fd0'});
   mhcBoom=std(bb.build(),{rough:.5,metal:.1});
   const hb=new BM3D.Builder();hb.box(1.4,1,1.4,{y:0,c:'#f0b72e'});mhcHook=std(hb.build(),{rough:.5})}

  /* 6 · the palm-oil mill: boiler house, chimney, tanks, the crawler crane, the estate ──────────────────────── */
  const FOUND={x:1575,z:-34},CRANE={x:1598,z:-22,y:5,bl:46};let crBody,crBoom,crHook;
  const SITE=[[1200,-20],[1300,-20],[1420,-20],[1520,-18],[1600,-16]];
  {const B=new BM3D.Builder();B.box(330,.05,190,{x:1575,y:0,z:-40,c:'#e3e7eb'});
   std(stripGeo(SITE,9,.12),{color:'#c3cad1',rough:.9});std(stripGeo(SITE,.28,.15,4),{color:'#ffffff'});
   const bx=1540,bz=-62;for(let i=0;i<4;i++)for(let j=0;j<3;j++)B.box(.9,30,.9,{x:bx-15+i*10,z:bz-11+j*11,c:'#8995a2'});
   for(const y of[10,20,30])for(let j=0;j<3;j++)B.box(31,.8,.8,{x:bx,y,z:bz-11+j*11,c:'#8995a2'});for(const y of[10,20,30])for(let i=0;i<4;i++)B.box(.8,.8,23,{x:bx-15+i*10,y,z:bz,c:'#8995a2'});
   for(const y of[10,20])B.box(31,.25,23,{x:bx,y:y+.8,z:bz,c:'#c9cfd5'});B.box(20,17,15,{x:bx,y:.2,z:bz,c:C.white});B.box(20.2,1.4,15.2,{x:bx,y:13,z:bz,c:C.blue});
   B.box(14,1.2,6,{x:FOUND.x,y:0,z:FOUND.z,c:'#c2c8ce'});for(const x of[-3,3])B.box(1.4,1.2,3.6,{x:FOUND.x+x,y:1.2,z:FOUND.z,c:C.dark});
   B.cyl(2.6,52,{seg:18,rt:1.9,x:1522,z:-82,c:C.white});B.cyl(2.08,3,{seg:18,x:1522,y:44,z:-82,rt:2.0,c:C.blue});B.cyl(2.0,1,{seg:18,x:1522,y:51.5,z:-82,c:C.ink});
   for(let k=0;k<3;k++)B.box(2.2,2.2,26-k*2,{x:1531+k*0,y:20+k*.01,z:-69+k*0,c:'#9aa4ae'});
   B.box(64,14,30,{x:1640,z:-82,c:C.white});B.part(G.box(64.6,1,17.2),{x:1640,y:16.6,z:-89.4,rx:.5,c:'#c4cbd2'});B.part(G.box(64.6,1,17.2),{x:1640,y:16.6,z:-74.6,rx:-.5,c:'#c4cbd2'});
   B.box(64.2,2,.2,{x:1640,y:10,z:-66.9,c:C.blue});for(let k=0;k<6;k++)B.box(6,8,.2,{x:1616+k*10,z:-66.85,c:'#3b424a'});
   for(let k=0;k<3;k++){const x=1462+k*21,z=-48;B.cyl(9,12,{seg:28,x,z,c:C.white});B.cyl(9.05,.6,{seg:28,x,y:12,z,rt:2,c:'#d7dce1'});B.cyl(9.06,.8,{seg:28,x,y:4,z,c:C.blue})}
   B.box(22,8,14,{x:1452,z:14,c:C.glass});B.box(22.4,.6,14.4,{x:1452,y:8,z:14,c:C.white});for(let k=0;k<5;k++)B.box(3,2.4,.1,{x:1443+k*4.4,y:3.6,z:21.06,c:C.warm,e:.5});
   for(let k=0;k<5;k++)B.part(FAC[k%6],{x:1690+k*8,y:.8,z:-30,sx:4.2,sy:1.7,sz:3.6,c:k%2?'#b4512e':'#9e4529'});
   // the lay-down area by the foundation: crates, steel, the site office, the riggers
   for(let k=0;k<6;k++)B.box(3.4,2,2.6,{x:1606+(k%3)*3.8,y:Math.floor(k/3)*2,z:-44,c:k%2?C.wood:'#b88a55'});for(let k=0;k<4;k++)B.box(11,.6,.6,{x:1612,y:k*.62,z:-52-k*.05,c:C.blue});
   B.box(12,3,4,{x:1612,z:-30,c:C.blue});for(let k=0;k<3;k++)B.box(1.6,1.2,.1,{x:1608+k*4,y:1.6,z:-27.95,c:C.glass});
   for(const [x,z,w,d] of[[1470,-118,40,26],[1520,-118,40,26]]){B.box(w+3,.3,d+3,{x,y:0,z,c:'#c9d0d6'});const pd=add(eng.mesh(G.plane(w,d),{type:'water',deep:'#5a9a8c',shallow:'#7fb6a2',skyC:'#d8ece6',amp:0,spec:.4,glitter:.1,micro:.5,microS:1.2}));pd.position=[x,.35,z]}
   B.box(46,1.2,1.4,{x:1585,y:16,z:-66,c:'#9aa4ae'});for(const x of[1566,1585,1604])B.box(.8,16,.8,{x,z:-66,c:'#9aa4ae'});
   for(let a=0;a<22;a++)for(let b=0;b<9;b++){const x=1735+a*9.5+(b%2)*4.7,z=60-b*9.5;if(R()<.06)continue;palm(B,x,z,.95)}
   for(let a=0;a<30;a++)for(let b=0;b<10;b++){const x=1478+a*9.5+(b%2)*4.7,z=22+b*9.5;if(R()<.06)continue;palm(B,x,z,.95)}
   for(let a=0;a<14;a++)for(let b=0;b<12;b++){const x=1735+a*9.5+(b%2)*4.7,z=-110-b*9.5;if(R()<.06)continue;palm(B,x,z,.95)}
   std(B.build(),{rough:.78,metal:.04});
   const cb=new BM3D.Builder();cb.box(12,1.6,3,{z:-3.4,c:C.ink});cb.box(12,1.6,3,{z:3.4,c:C.ink});cb.box(9,3.2,7,{y:1.6,c:C.blue});cb.box(4,2.6,3,{x:3,y:4.8,z:2,c:C.blue});cb.box(.1,1.6,2.6,{x:5.02,y:5.6,z:2,c:C.glass});cb.box(5,2.5,5,{x:-4,y:4.8,c:C.dark});
   crBody=std(cb.build(),{rough:.55,metal:.1});
   const bb=new BM3D.Builder();bb.part(G.box(CRANE.bl,1.2,1.2),{x:CRANE.bl/2,c:C.blue});for(let k=1;k<CRANE.bl/3;k++)bb.part(G.box(.25,1.6,1.2),{x:k*3,rz:.6,c:C.blue});
   crBoom=std(bb.build(),{rough:.5,metal:.1});
   const hb=new BM3D.Builder();hb.box(1.2,1,1.2,{c:'#f0b72e'});crHook=std(hb.build(),{rough:.5});
   for(const [x,z] of[[1566,-41],[1584,-41],[1592,-27],[1559,-27],[1600,-38]])person(x,z,R()*6.28,'#f08a24')}

  /* the boiler, its rigs, escorts and the cables; traffic that keeps the map alive ─────────────────────────── */
  const boiler=std(boilerGeo(),{rough:.32,metal:.55});boiler.order=2;
  const truckA=std(truckGeo('low'),{rough:.45,metal:.15}),truckB=std(truckGeo('low'),{rough:.45,metal:.15});
  const escort=[std(carGeo('#ffffff'),{rough:.5,metal:.2}),std(carGeo('#ffffff'),{rough:.5,metal:.2})];
  const bc=()=>add(eng.mesh(G.sprites([{pos:[0,2.2,0],size:1.1,color:'#ffb020'}]),{type:'sprite',blend:'add',depthWrite:false,soft:1.6,core:1,bloomK:1.4,opacity:.9}));const beacons=[bc(),bc()];
  const cable=std(G.box(.14,1,.14),{color:C.ink,rough:.6});cable.visible=false;
  const traffic=[];for(let k=0;k<3;k++)traffic.push({m:std(truckGeo(k%2?'box':'flat'),{rough:.45,metal:.15}),u0:k*.33,sp:.009+k*.002,back:k!==1});
  for(let k=0;k<4;k++)traffic.push({m:std(carGeo([C.white,'#c9cfd5','#2f3640',C.blue][k]),{rough:.5,metal:.2}),u0:.15+k*.24,sp:.015+k*.003,back:k%2===0});
  const yardTrucks=[0,1,2].map(k=>({m:std(truckGeo('box'),{rough:.45,metal:.15}),ph:k/3}));
  const ffb=std(truckGeo('ffb','#2a5fcf'),{rough:.5,metal:.1});

  /* where the boiler is, chapter by chapter (k = the film position 0…1, six chapters) ──────────────────── */
  const N=6,CH=i=>[i/N,(i+1)/N];
  const yardRoad=[[560,-14],[575,-6],[587,6],[590,24]],yrAcc=pathLen(yardRoad);
  const siteRoad=[[1265,27],[1318,27],[1338,12],[1350,-18],[1420,-20],[1520,-18],[1560,-13],[1579,-12]],srAcc=pathLen(siteRoad);
  const DECKY=-1.1+10.8+1.2+1.55,TRAILY=2.43+1.55;   // boiler centre on the ship's saddles / on the low-loader's
  const onRig=t=>[t[0]-Math.cos(t[3])*2.3,TRAILY,t[2]+Math.sin(t[3])*2.3,t[3]];
  let K=0,shot=0;
  const shipX=k=>lerp(590,1290,easeIO(seg(k,CH(3)[0]+.02/N,CH(3)[1]-.06/N)));
  function lift(from,to,u,hy){const up=ease(seg(u,0,.32)),mv=easeIO(seg(u,.26,.74)),dn=ease(seg(u,.7,1));const x=lerp(from[0],to[0],mv),z=lerp(from[2],to[2],mv),y=u<.7?lerp(from[1],hy,up):lerp(hy,to[1],dn);return[x,y,z,lerp(from[3],to[3],mv)]}
  function story(k){const s={},sx=shipX(k);s.ship=[sx,-1.1,SHIPZ];
    const pA=seg(k,CH(0)[0],CH(0)[1]),pB=seg(k,CH(1)[0],CH(1)[1]),pC=seg(k,CH(2)[0],CH(2)[1]),pE=seg(k,CH(4)[0],CH(4)[1]),pF=seg(k,CH(5)[0],CH(5)[1]);
    let q;if(k<CH(1)[0])q=pathAt(road,roadAcc,easeIO(seg(pA,.62,1))*.05);else if(k<CH(2)[0])q=pathAt(road,roadAcc,.05+.95*easeIO(pB));else q=pathAt(yardRoad,yrAcc,easeIO(seg(pC,0,.28)));
    s.tA=[q.x,0,q.z,q.yaw];
    {const q0=pathAt(siteRoad,srAcc,0);s.tB0=[q0.x,0,q0.z,q0.yaw]}
    q=k<CH(4)[0]+.62/N?pathAt(siteRoad,srAcc,0):pathAt(siteRoad,srAcc,easeIO(seg(pE,.62,1))*.55+easeIO(seg(pF,0,.36))*.45);s.tB=[q.x,0,q.z,q.yaw];
    const onA=onRig(s.tA),onB=onRig(s.tB),onShip=[sx,DECKY,SHIPZ,0];
    if(k<CH(0)[1]){const d=easeIO(seg(pA,.05,.55));s.boiler=[onA[0],lerp(onA[1]+10,onA[1],d),onA[2],onA[3]];if(pA<.6)s.hook={x:onA[0],z:onA[2],top:15.4,y:s.boiler[1]+1.55}}
    else if(k<CH(2)[0]+.3/N)s.boiler=onA;
    else if(k<CH(3)[0]){s.boiler=lift(onA,onShip,seg(pC,.3,.94),onShip[1]+20);s.sts={x:STS[1],z:s.boiler[2],y:s.boiler[1]+1.55}}
    else if(k<CH(4)[0])s.boiler=onShip;
    else if(k<CH(4)[0]+.62/N){s.boiler=lift(onShip,onB,seg(pE,0,.62),onShip[1]+18);s.mhc={x:s.boiler[0],z:s.boiler[2],y:s.boiler[1]+1.55}}
    else if(k<CH(5)[0]+.4/N)s.boiler=onB;
    else{const fd=[FOUND.x,1.2+1.2+1.55,FOUND.z,0];s.boiler=lift(onB,fd,seg(pF,.4,.95),14);s.cr={x:s.boiler[0],z:s.boiler[2],y:s.boiler[1]+1.55}}
    return s}
  const place=(m,x,y,z,yaw)=>m.set([x,y,z],[0,yaw||0,0]);
  const setCable=(x,z,top,y)=>{cable.visible=true;cable.set([x,(top+y)/2,z],[0,0,0],[1,Math.max(.05,top-y),1])};
  function update(t){const s=story(K);
    place(ship,s.ship[0],s.ship[1],s.ship[2],0);place(wake,s.ship[0],-.95,s.ship[2],0);wake.visible=K>CH(3)[0]+.03/N&&K<CH(3)[1]-.07/N;
    // 1C81: the ship in the background sails slower
    const z2=300-((t*4)%760);place(ship2,1100,-1.1,z2,Math.PI/2);place(wake2,1100,-.95,z2,Math.PI/2);
    place(truckA,s.tA[0],0,s.tA[2],s.tA[3]);place(truckB,s.tB[0],0,s.tB[2],s.tB[3]);place(boiler,s.boiler[0],s.boiler[1],s.boiler[2],s.boiler[3]);
    // the escorts drive with the rig, beacons flashing
    const onRoad=K>=CH(1)[0]&&K<CH(2)[0],u0=.05+.95*easeIO(seg(K,CH(1)[0],CH(1)[1]));
    escort.forEach((e,i)=>{e.visible=onRoad;if(!onRoad)return;const q=pathAt(road,roadAcc,c01(u0+(i?.045:-.045)));place(e,q.x,0,q.z,q.yaw);const b=beacons[i];b.visible=Math.sin(t*9+i*3)>0;b.set([q.x,0,q.z])});
    if(!onRoad)beacons.forEach(b=>b.visible=false);
    // the cranes follow the lift
    // after its lift a crane stays where it put the boiler (it does not snap back to its idle swing)
    const stsDone=K>=CH(2)[0]+.94/N,mhcDone=K>=CH(4)[0]+.62/N;
    stsTrolley.forEach((tr,i)=>{const hero=i===1&&(s.sts||stsDone);const z=s.sts&&i===1?s.sts.z:hero?SHIPZ:60+Math.sin(t*.4+i*2)*14,y=s.sts&&i===1?s.sts.y:hero?DECKY+6:30+Math.sin(t*.5+i)*6;tr.set([STS[i],46,z]);stsHook[i].set([STS[i],y,z])});
    gantryTrolley.set([s.hook?s.hook.x:GANTRY.x,16.4,GANTRY.z]);
    cable.visible=false;if(s.hook)setCable(s.hook.x,s.hook.z,s.hook.top,s.hook.y);if(s.sts)setCable(s.sts.x,s.sts.z,43.4,s.sts.y);
    // the harbour crane slews and luffs its boom over the load
    {const ob=onRig(s.tB0||[1265,0,27,0]);const tg=s.mhc||(mhcDone?{x:ob[0],z:ob[2],y:TRAILY+7}:{x:MHC.x+6,z:MHC.z+40,y:22});const yaw=Math.atan2(-(tg.z-MHC.z),tg.x-MHC.x),reach=Math.max(6,Math.hypot(tg.x-MHC.x,tg.z-MHC.z)),pv=[MHC.x,28.4,MHC.z];
     const pitch=Math.acos(Math.min(.98,reach/MHC.bl));mhcTop.set([MHC.x,24.4,MHC.z],[0,yaw,0]);mhcBoom.set(pv,[0,yaw,pitch]);
     const tipY=pv[1]+Math.sin(pitch)*MHC.bl,tx=MHC.x+Math.cos(yaw)*Math.cos(pitch)*MHC.bl,tz=MHC.z-Math.sin(yaw)*Math.cos(pitch)*MHC.bl;mhcHook.set([tx,tg.y,tz]);if(s.mhc)setCable(tx,tz,tipY,tg.y)}
    // the crawler crane turns and luffs to stand over the hook
    {const tg=s.cr||{x:FOUND.x,z:FOUND.z,y:14};const yaw=Math.atan2(-(tg.z-CRANE.z),tg.x-CRANE.x),hor=Math.max(6,Math.hypot(tg.x-CRANE.x,tg.z-CRANE.z)),pitch=Math.acos(Math.min(.98,hor/CRANE.bl));
     crBody.set([CRANE.x,0,CRANE.z],[0,yaw,0]);crBoom.set([CRANE.x,CRANE.y,CRANE.z],[0,yaw,pitch]);const tipY=CRANE.y+Math.sin(pitch)*CRANE.bl,tx=CRANE.x+Math.cos(yaw)*Math.cos(pitch)*CRANE.bl,tz=CRANE.z-Math.sin(yaw)*Math.cos(pitch)*CRANE.bl;
     crHook.set([tx,tg.y,tz]);if(s.cr)setCable(tx,tz,tipY,tg.y)}
    // traffic on the hill road (on the left, as in Malaysia), the yard tractors, a fruit truck at the mill
    for(const v of traffic){const u=(v.u0+t*v.sp)%1,back=v.back;const uu=back?1-u:u;v.m.visible=uu>.07&&uu<.93;if(!v.m.visible)continue;
      const q=pathAt(road,roadAcc,uu),yaw=q.yaw+(back?Math.PI:0),off=back?2.2:-2.2;place(v.m,q.x+Math.sin(q.yaw)*off,0,q.z+Math.cos(q.yaw)*off,yaw)}
    yardTrucks.forEach((y,i)=>{const u=(t*.02+y.ph)%1;place(y.m,lerp(495,690,u),0,[30,-60,-115][i],0)});
    {const q=pathAt(SITE,pathLen(SITE),1-(t*.018)%1);place(ffb,q.x,0,q.z-2.2,q.yaw+Math.PI)}
    // shadows follow the shot: tighter close up, wider from high up
    if(eng.theme.shadow){const e=eng.cam.eye,tg=eng.cam.target;eng.theme.shadow.radius=Math.max(130,Math.min(600,Math.hypot(e[0]-tg[0],e[1]-tg[1],e[2]-tg[2])*.62))}
    // 1C89: the route drawn as far as the drum has come (all of it at the end)
    {const b=boiler.position,d=routeAt(b[0],b[2]);route.mat.cut=Math.max(.01,d);route.mat.head=d;route.visible=d>2&&scanK>=1}}

  /* place pins, as on a company's map site: a white pill with a blue dot over each place, and one over the boiler ──── */
  let inOverview=true;
  const pin=(text,pos,when,cls)=>{if(!eng.labelLayer||typeof document==='undefined'||!document.createElement)return;const el=document.createElement('div');el.className='bm3d-pin'+(cls?' '+cls:'');
    el.innerHTML='<div><span></span><i></i><b></b></div>';el.querySelector('span').textContent=text;eng.label(el,pos,{when,inside:true})};
  // one place pin at a time — the place the chapter is about — so the map never fills up with labels
  const at_=i=>()=>!inOverview&&shot===i;
  pin('BoilerMech · Subang',[-58,24,-20],at_(0));pin('Port Klang',[590,52,24],at_(2));pin('Port of discharge',[1205,16,-70],at_(4));pin('Palm-oil mill',[1640,22,-82],at_(5));
  pin('Steam drum',()=>{const b=boiler.position;return[b[0],b[1]+4.2,b[2]]},()=>!inOverview,'hero');

  /* 1C89 · the digital twin ──────────────────────────────────────────────────────────────────────────────────
     The world is drawn first as its blueprint (eng.scan: contour slices, a plan grid, outlines in BoilerMech blue on the
     paper of the theme); a scan that starts at the factory builds it, the edge a band of light. Each chapter sends a ring
     of light over its place (eng.ping). The route of the steam drum is drawn as far as it has come; out at sea the four
     parts of the workspace are pointed out around the ship. scanTo(k): 0 = all blueprint, 1 = all built (no scan). */
  const DUSK=P===THEMES.dusk,SCAN=DUSK?{color:'#7ea6ff',bg:'#0a1430',holo:1,glow:1.5}:{color:'#1f55c8',bg:'#f1f5fb',holo:.92,glow:.3};
  const SC0=[-30,0,-10],SCMAX=2350;let scanK=1;
  function scanTo(k){k=c01(k);scanK=k;if(k>=1){eng.scan=null;return}const r=SCMAX*Math.pow(k,1.6);
    eng.scan={on:true,c:SC0,r,rim:18+r*.06,color:SCAN.color,bg:SCAN.bg,holo:SCAN.holo,glow:SCAN.glow}}
  function pingAt(c,u){if(!c||!(u>=0)||u>=1){eng.ping=null;return}eng.ping={c,r:4+150*Math.pow(u,.8),k:Math.pow(1-u,.85),w:6+u*12,color:SCAN.color}}
  const RP=[];
  const via=(pts,y)=>{for(const p of pts){const L=RP[RP.length-1];if(!L||Math.hypot(L[0]-p[0],L[2]-p[1])>.4)RP.push([p[0],y,p[1]])}};
  const toward=(x,z,y,n)=>{const L=RP[RP.length-1];for(let i=1;i<=n;i++){const k=i/n;RP.push([lerp(L[0],x,k),lerp(L[1],y,k),lerp(L[2],z,k)])}};
  via(road,.34);via(yardRoad,.34);toward(590,SHIPZ,-.5,8);toward(1290,SHIPZ,-.5,70);toward(siteRoad[0][0],siteRoad[0][1],.34,8);via(siteRoad,.34);toward(FOUND.x,FOUND.z,.34,6);
  const RPL=BM3D.pathLengths(RP);
  function routeAt(x,z){let best=1e18,bd=0;for(let i=0;i<RP.length-1;i++){const a=RP[i],b=RP[i+1],vx=b[0]-a[0],vz=b[2]-a[2],l2=vx*vx+vz*vz||1;const t=c01(((x-a[0])*vx+(z-a[2])*vz)/l2);
    const dx=a[0]+vx*t-x,dz=a[2]+vz*t-z,d=dx*dx+dz*dz;if(d<best){best=d;bd=RPL[i]+t*(RPL[i+1]-RPL[i])}}return bd}
  const route=add(eng.mesh(G.ribbon(RP,DUSK?2.2:2.5),{type:'flow',color:SCAN.color,color2:DUSK?'#b8cdff':'#3b74e8',blend:DUSK?'add':'premul',depthWrite:false,speed:9,dash:10,duty:.56,base:DUSK?.4:.62,bloomK:DUSK?.9:0,edge:.55}));
  route.order=6;route.visible=false;
  // around the ship at sea: what the workspace does for this shipment — a dot on the ship, a line, a short label
  const call=(title,sub,pos,dir)=>{if(!eng.labelLayer||typeof document==='undefined'||!document.createElement)return;const el=document.createElement('div');el.className='bm3d-call '+dir;
    el.innerHTML='<div><i class="d"></i><i class="l"></i><p><b></b><span></span></p></div>';el.querySelector('b').textContent=title;el.querySelector('span').textContent=sub;
    eng.label(el,pos,{when:()=>!inOverview&&shot===3&&K>CH(3)[0]+.1/N&&K<CH(3)[1]-.05/N})};
  const onShip=(dx,dy,dz)=>()=>[shipX(K)+dx,dy,SHIPZ+dz];
  call('Quote records','every rate, valid when used',onShip(68,9,-3),'dr');call('Invoice checks','each fee against its quote',onShip(14,10,12),'dr');
  call('Packing lists','loaded within every axle',onShip(-4,16,-8),'ul');call('Work orders','one for each supplier',onShip(-58,30,6),'dl');

  /* the camera: one direction for the whole film (a map seen from above), it glides from place to place ─────── */
  const DIR=(()=>{const v=[-.52,.86,.84],l=Math.hypot(v[0],v[1],v[2]);return v.map(x=>x/l)})();
  const at=(tg,dist,az)=>{az=az||0;const c=Math.cos(az),sn=Math.sin(az);const d=[DIR[0]*c-DIR[2]*sn,DIR[1],DIR[0]*sn+DIR[2]*c];return{eye:[tg[0]+d[0]*dist,tg[1]+d[1]*dist,tg[2]+d[2]*dist],target:tg.slice()}};
  const chapters=[{t:0,k:'01',title:'Factory · Subang',sub:'Lowered onto the low-loader'},{t:1/6,k:'02',title:'Over the hills',sub:'Low-loader and escorts to the port'},
    {t:2/6,k:'03',title:'Port Klang',sub:'Lifted on board'},{t:3/6,k:'04',title:'Ocean',sub:'Across the sea'},{t:4/6,k:'05',title:'Arrival',sub:'Discharged onto the trailer'},{t:5/6,k:'06',title:'Site',sub:'Set down on its foundation'}];
  function camera(k){K=c01(k);inOverview=false;const i=Math.min(5,Math.floor(K*N+1e-9)),p=K*N-i;shot=i;const s=story(K);
    if(i===0)return at([-42+p*14,0,-24],236,-.04);
    if(i===1){const tg=[lerp(270,s.tA[0],.82),0,lerp(-6,s.tA[2],.82)];return at(tg,240,.03)}
    if(i===2)return at([590+p*6,6,10],300,-.05);
    if(i===3)return at([s.ship[0]-26,0,s.ship[2]+4],300,.05);   // 1C89: the ship a little right of the middle — room for the callouts
    if(i===4)return at([1275+p*6,4,10],250,-.04);
    return at([1572+p*8,0,-24],215,.06)}
  // 1C50: the opening shot looks over the hills to Port Klang and the sea (the title sits over the quiet hills, bottom left)
  function overview(t){K=K>.9?1:0;inOverview=true;return at([420+Math.sin(t*.05)*30,0,-30],760,Math.sin(t*.04)*.06)}
  return{grp,chapters,cuts:[],update,camera,overview,loop:60,shot:()=>shot,day:true,dusk:P===THEMES.dusk,glide:true,_story:story,
    scanTo,pingAt,hero:()=>boiler.position.slice(),scanK:()=>scanK,route:()=>({cut:route.mat.cut,len:RPL[RPL.length-1],visible:route.visible})}}

BM3D.cine=Object.assign(BM3D.cine||{},{diorama,DIORAMA:THEMES});
})();
