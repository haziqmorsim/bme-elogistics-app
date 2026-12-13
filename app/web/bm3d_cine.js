/* BoilerMech V1C — cinematic logistics film for the BM3D engine (sign-in background and the post-login intro).
   BM3D.cine.logistics(eng,{theme}) builds six real-world sets at golden hour and films them like a
   documentary: the boiler factory in Subang (a steam drum lifted onto a low-loader), the night convoy on the
   highway, the container terminal at Port Klang, the vessel at sea, discharge at the destination port and the
   palm-oil mill site where the boiler is set down. Returns {update(t), camera(k), overview(t), chapters, cuts}.
   Presentation only. */
(()=>{'use strict';
const BM3D=window.BM3D;if(!BM3D)return;
const G=BM3D.geo;
function rng(seed){let a=seed>>>0;return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const lerp=(a,b,k)=>a+(b-a)*k,L3=(a,b,k)=>[lerp(a[0],b[0],k),lerp(a[1],b[1],k),lerp(a[2],b[2],k)],add3=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const ease=x=>x<0?0:x>1?1:x*x*(3-2*x),easeIO=x=>x<0?0:x>1?1:x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
// a beam (box) from p to q
function beam(B,p,q,w,c,e){const dx=q[0]-p[0],dy=q[1]-p[1],dz=q[2]-p[2],Ln=Math.hypot(dx,dy,dz)||1;const ux=dx/Ln,uy=dy/Ln,uz=dz/Ln;
  B.part(G.box(w,Ln,w),{x:(p[0]+q[0])/2,y:(p[1]+q[1])/2,z:(p[2]+q[2])/2,rz:-Math.asin(Math.max(-1,Math.min(1,ux))),rx:Math.atan2(uz,uy),c,e})}
// boiler drum along x, centred at (x,y,z)
function drum(B,x,y,z,len,r,c){B.cyl(r,len,{seg:28,x:x+len/2,y,z,rz:Math.PI/2,c});B.sphere(r,{ws:22,hs:12,x:x-len/2,y,z,sx:.42,c});B.sphere(r,{ws:22,hs:12,x:x+len/2,y,z,sx:.42,c});
  for(const k of[-.32,0,.32])B.cyl(r*1.02,.18,{seg:28,x:x+k*len+.09,y,z,rz:Math.PI/2,c:'#6f777f'})}
function wheel(B,x,y,z,r,w){B.cyl(r,w,{seg:16,x,y,z:z-w/2,rx:Math.PI/2,c:'#16191d'});B.cyl(r*.55,w+.04,{seg:12,x,y,z:z-w/2-.02,rx:Math.PI/2,c:'#7b838b'})}
const MUTED=['#8b3a2c','#2f5878','#5e6a74','#c5c9cd','#a8612c','#3e5e48','#2f6a74','#7a4f33','#9b2f2b','#41566e','#b8a07a','#6d7378'];

const THEMES={
 dark:{theme:{bg:'#0a0d12',fog:'#3d4456',fogSun:'#d6935e',hor:'#d39463',fogNear:140,fogFar:1500,sky:'#3f5878',gnd:'#15191e',light:[-.64,.27,-.72],lightC:'#ffcf9e',lightK:1.55,
   rim:.1,rimC:'#ffb27a',spec:.8,bloom:.72,emisBoost:1.3,pbr:true,metal:.4,rough:.5,detail:.85,panel:1.6,
   grade:{exposure:1.36,contrast:1.1,sat:.95,lift:[.018,.026,.042],gain:[1.07,1,.92]},vignette:.5,grain:.05,shadow:{center:null,radius:90,size:2048,bias:.0015,strength:.82},
   cine:{ca:.55,flare:.38,letter:0,rays:.6}},
  sky:{top:'#0f1f36',horizon:'#e0a06c',bottom:'#1a2027',sunC:'#ffb978',stars:.25,clouds:.7},water:{deep:'#06121b',shallow:'#13303f',skyC:'#c99872'},
  cloudTop:'#ffdcb8',cloudBase:'#b08a78',land:'#1b1f24',grass:'#1d261f',concrete:'#555a60',asphalt:'#23272c',lamp:'#ffb35c',city:'#ffcf8a'},
 light:{theme:{bg:'#a9bccd',fog:'#c3ced8',fogSun:'#fff2dc',hor:'#e3eaf0',fogNear:170,fogFar:1900,sky:'#93b5d8',gnd:'#3b4550',light:[-.46,.62,-.64],lightC:'#fff4e2',lightK:1.35,
   rim:.06,rimC:'#ffffff',spec:.7,bloom:.42,emisBoost:1.0,pbr:true,metal:.4,rough:.5,detail:.85,panel:1.6,
   grade:{exposure:1.08,contrast:1.05,sat:1,lift:[.01,.012,.02],gain:[1.01,1,.98]},vignette:.3,grain:.03,shadow:{center:null,radius:90,size:2048,bias:.0015,strength:.74},
   cine:{ca:.6,flare:.3,letter:0,rays:.32}},
  sky:{top:'#2f6db3',horizon:'#e3ebf2',bottom:'#a3b5c5',sunC:'#fff4d6',stars:0,clouds:.62},water:{deep:'#0b3550',shallow:'#1d5f7a',skyC:'#a9c6dc'},
  cloudTop:'#ffffff',cloudBase:'#aab6c2',land:'#59615f',grass:'#4a5d45',concrete:'#9aa0a6',asphalt:'#4a4f55',lamp:'#ffd9a0',city:'#fff0c8'}};

/* ── reusable models ─────────────────────────────────────────────────────── */
function truckGeo(cab,load){const B=new BM3D.Builder();
  B.box(7.6,.9,2.5,{x:18.1,y:.75,c:'#262b31'});B.box(2.7,3.2,2.56,{x:20.9,y:1.25,c:cab});B.box(2.72,.5,2.6,{x:20.9,y:4.45,c:'#3a4149'});
  B.box(.06,1.25,2.2,{x:22.27,y:2.85,c:'#16232e',e:.12});B.box(1.8,.06,.06,{x:20.9,y:2.85,z:1.3,c:'#16232e'});B.box(.5,.5,2.6,{x:22.4,y:.9,c:'#1e2227'});
  B.cyl(.12,2.4,{seg:8,x:19.4,y:2.2,z:-1.2,c:'#9aa1a8'});B.cyl(.12,2.4,{seg:8,x:19.4,y:2.2,z:1.2,c:'#9aa1a8'});B.box(1.2,.9,.7,{x:17.4,y:.9,z:1.3,c:'#3b4148'});
  for(const x of[15.6,17.1,21.3])for(const z of[-1.02,1.02])wheel(B,x,.55,z,.55,.48);
  B.box(3.2,1.1,2.6,{x:14.2,y:1.1,c:'#3a3f46'});B.box(14.5,.7,3,{x:6,y:.85,c:'#41474f'});B.box(14.5,.2,3.06,{x:6,y:1.55,c:'#c79a2c'});
  for(const x of[-.6,.6,1.8,3])for(const z of[-1.15,1.15])wheel(B,x,.45,z,.45,.42);
  if(load==='drum'){B.box(1.2,.9,2.4,{x:2.5,y:1.6,c:'#5b4330'});B.box(1.2,.9,2.4,{x:9.5,y:1.6,c:'#5b4330'});drum(B,6,3.55,0,9.2,1.3,'#a9b0b6');
    for(const x of[3.5,8.5])B.part(G.ring(1.33,1.4,24),{x,y:3.55,z:0,rz:Math.PI/2,c:'#e0b43a'})}
  else if(load==='box'){B.box(11,3.2,2.9,{x:6,y:1.6,c:'#6b5a46'});for(let k=0;k<4;k++)B.box(.12,3.25,2.95,{x:1+k*3.3,y:1.6,c:'#4b3d2f'})}
  return B.build()}
function pickupGeo(){const B=new BM3D.Builder();B.box(5.2,1,2,{x:0,y:.7,c:'#d7dbdf'});B.box(2.3,1.1,1.95,{x:.6,y:1.7,c:'#d7dbdf'});B.box(.05,.8,1.7,{x:1.76,y:2,c:'#16232e',e:.1});
  for(const x of[-1.6,1.7])for(const z of[-.9,.9])wheel(B,x,.4,z,.4,.3);B.box(1.2,.2,.3,{x:.6,y:2.8,c:'#c98a1a'});return B.build()}
function stsGeo(){const B=new BM3D.Builder();const C='#d5dae0',D='#8d959e';
  for(const x of[-9,9])for(const z of[-30,-3]){B.box(1.8,44,1.8,{x,z,y:3,c:C});B.box(3.4,1.6,3.4,{x,z,y:3,c:'#59606a'})}
  for(const z of[-30,-3])beam(B,[-9,14,z],[9,14,z],1.4,C);for(const x of[-9,9]){beam(B,[x,46,-30],[x,46,-3],1.6,C);beam(B,[x,14,-30],[x,14,-3],1.2,C);beam(B,[x,16,-30],[x,44,-3],.9,D)}
  for(const x of[-5.2,5.2])B.box(1.5,2.6,118,{x,y:46.4,z:3,c:C});for(let z=-52;z<=58;z+=6)beam(B,[-5.2,46.6,z],[5.2,46.6,z],.5,D);
  for(const x of[-5.2,5.2]){beam(B,[x,49,-14],[0,80,-14],1.4,C);beam(B,[x,49,-2],[0,80,-14],1.2,C);beam(B,[0,80,-14],[x,48.8,60],.7,D);beam(B,[0,80,-14],[x,48.8,-55],.7,D)}
  B.box(12,7,16,{y:49,z:-40,c:'#c4cbd2'});B.box(3.2,3.2,3.6,{y:42.5,z:-2,x:6.8,c:'#4a525b'});B.box(.2,1.2,2.6,{y:43.4,z:-2,x:8.45,c:'#9fe8ff',e:.6});
  for(let k=0;k<8;k++)B.box(1.2,.1,.4,{x:k%2?4.8:-4.8,y:45.1,z:-46+k*13,c:'#fff3dc',e:1});
  // V1C·12 — hazard bands at the foot of each leg, the machinery house with lit windows and a door, a stair tower up one
  // leg, rust runs under the sill beams, floodlights under the girder and on the sill
  for(const x of[-9,9])for(const z of[-30,-3]){for(let k=0;k<5;k++)B.box(1.86,.62,1.86,{x,z,y:3.4+k*.62,c:k%2?'#16191d':'#e2b322'})}
  for(const s of[-1,1]){B.box(.12,1.1,12.4,{x:s*6.04,y:52.4,z:-40,c:'#ffdca6',e:.75});for(let k=-5;k<=5;k+=2.5)B.box(.16,1.2,.18,{x:s*6.06,y:52.4,z:-40+k,c:'#2b3036'})}
  B.box(2.2,3.2,.12,{x:2,y:49,z:-31.95,c:'#3a4048'});B.box(.5,.3,.3,{x:2,y:52.6,z:-31.8,c:'#fff1cf',e:1});
  for(let k=0;k<12;k++){const y=4+k*3.6,dir=k%2?1:-1;beam(B,[11.2,y,-3-dir*4],[11.2,y+3.6,-3+dir*4],.22,'#c9a332');B.box(1.8,.12,2,{x:11.2,y:y+3.6,z:-3+dir*4,c:'#9aa1a8'})}
  beam(B,[10.3,4,-7],[10.3,47,-7],.12,'#c9a332');beam(B,[12.1,4,-7],[12.1,47,-7],.12,'#c9a332');
  for(const z of[-30,-3])for(let k=0;k<4;k++)B.box(.35,1.6+k*.4,.06,{x:-6+k*4,y:12.2-k*.2,z:z+.75,c:k%2?'#6f3f24':'#7c4a2b'});
  for(let z=-48;z<=52;z+=10)B.box(1.4,.18,.9,{x:0,y:45.9,z,c:'#fff6e2',e:1});for(const x of[-5,5])B.box(.9,.2,.5,{x,y:13.2,z:-16.5,c:'#fff3dc',e:1});
  return B.build()}
/* container vessel: a lofted hull (boot-top, topsides, sheer stripe, flared raked bow), hatch covers, lashing bridges,
   ribbed containers, accommodation block with bridge wings, funnel, masts, lifeboats and railings */
const hullSect=t=>{const bw=16*Math.min(1,t<.1?.55+.45*Math.sin(t/.1*Math.PI/2):t>.66?Math.pow(Math.max(0,1-(t-.66)/.34),.62):1);
  const bd=16*Math.min(1,t<.06?.8+.2*(t/.06):t>.8?Math.pow(Math.max(0,1-(t-.8)/.2),.5):1);
  const sheer=12+(t>.8?3.6*Math.pow((t-.8)/.2,1.6):0)+(t<.08?1.1*(1-t/.08):0);return{bw,bd,sheer}};
const hullX=t=>-114+t*224;
function hullPoint(t,j){const s=hullSect(t);let y,z,c;const RED=[.40,.115,.10],NAVY=[.075,.105,.15],WHT=[.80,.81,.82];
  if(j<=6){const a=j/6*Math.PI/2;z=s.bw*Math.pow(Math.sin(a),.45);y=-8+8*(1-Math.pow(Math.cos(a),.45));c=RED}
  else{const top=s.sheer,ys=[1.3,1.3,top*.34,top*.6,top-1,top-1,top][j-7];y=ys;z=lerp(s.bw,s.bd,Math.pow(Math.max(0,y)/top,1.3));c=j===7?RED:j>=12?WHT:NAVY}
  let x=hullX(t);if(t>.86)x+=(y+8)/20*10*Math.pow((t-.86)/.14,1.5);if(t<.06&&y>0)x-=y/12*5*(1-t/.06);return{x,y,z,c}}
function hullLoft(){const P=[],N=[],C=[],I=[];const NS=52,M=13;
  for(const sg of[1,-1])for(let i=0;i<=NS;i++)for(let j=0;j<=M;j++){const p=hullPoint(i/NS,j);P.push(p.x,p.y,p.z*sg);N.push(0,0,0);C.push(p.c[0],p.c[1],p.c[2],0)}
  const tri=(a,b,c,ref)=>{const A=[P[a*3],P[a*3+1],P[a*3+2]],Bq=[P[b*3],P[b*3+1],P[b*3+2]],Cq=[P[c*3],P[c*3+1],P[c*3+2]];
    const u=[Bq[0]-A[0],Bq[1]-A[1],Bq[2]-A[2]],v=[Cq[0]-A[0],Cq[1]-A[1],Cq[2]-A[2]];let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
    const r=ref([(A[0]+Bq[0]+Cq[0])/3,(A[1]+Bq[1]+Cq[1])/3,(A[2]+Bq[2]+Cq[2])/3]);if(n[0]*r[0]+n[1]*r[1]+n[2]*r[2]<0){const t=b;b=c;c=t;n=[-n[0],-n[1],-n[2]]}
    I.push(a,b,c);for(const k of[a,b,c]){N[k*3]+=n[0];N[k*3+1]+=n[1];N[k*3+2]+=n[2]}};
  const side=c=>[c[0]>96?6:0,c[1]<-6.5?-8:(c[1]-3)*.15,c[2]*3];
  for(let sd=0;sd<2;sd++){const o=sd*(NS+1)*(M+1);for(let i=0;i<NS;i++)for(let j=0;j<M;j++){const a=o+i*(M+1)+j,b=a+M+1;tri(a,b,a+1,side);tri(b,b+1,a+1,side)}}
  // transom
  const c0=P.length/3;P.push(hullX(0)-1.5,3,0);N.push(0,0,0);C.push(.075,.105,.15,0);
  for(let sd=0;sd<2;sd++){const o=sd*(NS+1)*(M+1);for(let j=0;j<M;j++)tri(c0,o+j,o+j+1,()=>[-1,0,0])}
  for(let k=0;k<N.length;k+=3){const l=Math.hypot(N[k],N[k+1],N[k+2])||1;N[k]/=l;N[k+1]/=l;N[k+2]/=l}
  return G.raw(P,N,I,{col:new Float32Array(C)})}
const BOXC=['#6b2824','#6b2824','#6b2824','#1b3f61','#1b3f61','#1b3f61','#22506a','#8f9396','#7d3d1e','#7d3d1e','#2a4d3d','#8f6f28','#333d49','#741c1c','#a9a496','#154b52','#4b2540'];
function shipParts(seed){const R=rng(seed||3);const H=new BM3D.Builder(),Cn=new BM3D.Builder();const W='#d9dcdd',DK='#2a3037';
  H.add(hullLoft(),null,null);
  const tx=x=>(x+114)/224,half=x=>hullSect(tx(x)).bd;
  const out=[];for(let i=0;i<=40;i++){const t=i/40;out.push([hullX(t)+(t>.86?10*Math.pow((t-.86)/.14,1.5):0)-(t<.06?5*(1-t/.06):0),hullSect(t).bd*.97])}
  for(let i=40;i>=0;i--)out.push([out[i][0],-out[i][1]]);
  H.prism(out,.35,{axis:'y',y:11.75,c:'#4d3a33'});
  // cargo: hatch covers, lashing bridges, 40' and 20' boxes
  const bays=[];for(let bx=-52;bx<=90;bx+=13.7)bays.push(bx);bays.push(-103);
  for(const bx of bays){const hw=Math.max(4,Math.min(half(bx-6.5),half(bx+6.5))-1.5);const rows=Math.floor(hw*2/2.56);const z0=-(rows-1)*2.56/2;
    H.box(12.9,1.0,rows*2.56+.5,{x:bx,y:12,c:'#59423a'});
    if(bx>-60&&bx<84)H.box(.7,2.62*3.2,rows*2.56+1.6,{x:bx+6.85,y:12,c:DK});
    const base=bx<-90?4:Math.round(8-3.2*Math.max(0,(bx-30)/60));
    for(let r=0;r<rows;r++){let tiers=base-(R()<.2?1:0)-(R()<.07?1:0);if(r===0||r===rows-1)tiers-=R()<.5?1:0;
      for(let t=0;t<tiers;t++){const y=13.02+t*2.62,z=z0+r*2.56;
        if(R()<.22){Cn.box(6.02,2.59,2.44,{x:bx-3.06,y,z,c:BOXC[Math.floor(R()*BOXC.length)]});Cn.box(6.02,2.59,2.44,{x:bx+3.06,y,z,c:BOXC[Math.floor(R()*BOXC.length)]})}
        else Cn.box(12.19,2.59,2.44,{x:bx,y,z,c:BOXC[Math.floor(R()*BOXC.length)]})}}}
  // accommodation block, bridge and wings
  const ax=-73;for(let k=0;k<7;k++){const w=30-k*.5,l=14-(k>4?1.2:0);H.box(l,3,w,{x:ax,y:12+k*3,c:W});
    H.box(.14,1.05,w-2.4,{x:ax+l/2+.02,y:13.35+k*3,c:'#0d151d'});for(const s of[-1,1])H.box(l-2,1.0,.14,{x:ax,y:13.35+k*3,z:s*(w/2+.02),c:'#0d151d'});
    for(let n=0;n<7;n++){if(R()<.45)H.box(.18,.8,1.1,{x:ax+l/2+.05,y:13.45+k*3,z:(R()-.5)*(w-5),c:'#ffd9a0',e:1.1});if(R()<.3)H.box(1.1,.8,.18,{x:ax+(R()-.5)*(l-4),y:13.45+k*3,z:(R()<.5?-1:1)*(w/2+.05),c:'#ffd9a0',e:1.1})}
    H.box(l+1.2,.16,w+1.2,{x:ax,y:15-.08+k*3,c:'#b9bdc0'})}
  H.box(11.5,3.3,41,{x:ax+.4,y:33,c:'#e3e5e6'});H.box(.16,1.5,39.4,{x:ax+6.2,y:34.25,c:'#0a121a',e:.08});for(const s of[-1,1])H.box(10,1.5,.16,{x:ax+.4,y:34.25,z:s*20.55,c:'#0a121a'});
  H.box(12.6,.3,42,{x:ax+.4,y:36.3,c:'#c3c7ca'});
  H.box(.7,10,.7,{x:ax-1,y:36.6,c:W});H.box(.3,.3,7,{x:ax-1,y:43.6,c:W});H.box(.3,.3,4.4,{x:ax-1,y:45.4,c:W});H.box(.5,.35,5.4,{x:ax+1.6,y:38.2,c:'#d5d8da'});
  for(const s of[-1,1])H.sphere(1.25,{ws:12,hs:8,x:ax-3.4,y:38,z:s*6.5,c:'#eef0f1'});
  // engine casing and funnel
  H.box(13,17,22,{x:-88,y:12,c:'#d0d3d5'});H.box(7.4,10.5,8.6,{x:-89,y:29,c:'#173550'});H.box(7.5,2.1,8.7,{x:-89,y:34.4,c:'#e6e7e8'});H.box(7.5,1.1,8.7,{x:-89,y:38.6,c:'#14171a'});
  for(const z of[-2,0,2])H.cyl(.5,2.4,{seg:10,x:-89.6,y:39.6,z,c:'#1c2024'});
  for(const s of[-1,1]){H.part(G.box(8.2,2.5,2.7),{x:-88,y:22.6,z:s*13.6,c:'#e2571c'});H.box(9,.3,.3,{x:-88,y:24.6,z:s*13.6,c:'#8d949b'});for(const dx of[-4,4])H.box(.3,5,.3,{x:-88+dx,y:19.6,z:s*12.2,c:'#8d949b'})}
  // deck gear: railings, breakwater, foremast, windlasses, stern
  for(const s of[-1,1]){H.box(150,.1,.1,{x:16,y:13.25,z:s*15.45,c:'#c9cdd0'});H.box(150,.1,.1,{x:16,y:12.75,z:s*15.45,c:'#c9cdd0'});for(let x=-58;x<=90;x+=4.5)H.box(.1,1.3,.1,{x,y:12,z:s*15.45,c:'#c9cdd0'})}
  H.box(.4,3.4,17,{x:96.5,y:12,c:'#3a4149'});H.box(.8,13,.8,{x:103,y:12.6,c:W});H.box(.3,.3,4,{x:103,y:23,c:W});
  for(const s of[-1,1]){H.cyl(1,2.4,{seg:12,x:106,y:13.6,z:s*2.6-1.2,rx:Math.PI/2,c:'#2f353c'});H.box(1.4,1.2,1.4,{x:110,y:12.4,z:s*3.4,c:'#2f353c'})}
  for(const s of[-1,1])for(const x of[-110,-106])H.cyl(.8,1.8,{seg:10,x,y:13.2,z:s*6-.9,rx:Math.PI/2,c:'#2f353c'});H.box(.25,5,.25,{x:-113,y:12.2,c:W});
  // V1C·12 — weathering and small lights: rust runs under the scuppers and the hawse pipes, the midship draft marks and
  // load line, portholes along the crew decks, floodlights on the lashing bridges
  const RU=['#6b3a22','#7a4428','#5c3320'];
  for(const s of[-1,1]){for(let x=-60;x<=84;x+=7+R()*9){const z=s*(hullSect(tx(x)).bd+.04),ln=1.2+R()*3.2;H.box(.22+R()*.3,ln,.05,{x,y:11.7-ln,z,c:RU[Math.floor(R()*3)]})}
    const hz=s*(hullSect(tx(99)).bd*.92+.05);H.box(.5,4.2,.05,{x:99,y:7.4,z:hz,c:RU[0]});H.box(.28,2.6,.05,{x:100.2,y:8.9,z:hz,c:RU[1]});H.cyl(.55,.3,{seg:12,x:99,y:11.4,z:hz,rx:Math.PI/2,c:'#2a2f35'});
    const zm=s*(hullSect(tx(0)).bd+.05);for(let k=0;k<8;k++)H.box(.12,.12,.05,{x:1.2,y:3+k,z:zm,c:'#f1f1ee'});for(let k=0;k<8;k++)H.box(.5,.08,.05,{x:1.5,y:3.05+k,z:zm,c:'#f1f1ee'});
    H.part(G.ring(.62,.72,24),{x:-4,y:7.6,z:zm,rx:Math.PI/2,c:'#f1f1ee'});H.box(2,.1,.05,{x:-4,y:7.6,z:zm,c:'#f1f1ee'});
    for(let x=-104;x<=-66;x+=2.6)H.part(G.ring(.18,.26,12),{x,y:10.4,z:s*(hullSect(tx(x)).bd+.04),rx:Math.PI/2,c:'#20252b'})}
  for(let bx=-45;bx<=84;bx+=27.4)for(const s of[-1,1])H.box(.5,.3,.3,{x:bx+6.85,y:20.6,z:s*11,c:'#fff2d6',e:1});
  return{hull:H.build(),boxes:Cn.build()}}
function palm(B,x,z,s,R){const h=(7+R()*5)*s,lean=(R()-.5)*.25;B.cyl(.22*s,h,{seg:7,x,z,rz:lean,c:'#4a3c2c'});const tx=x-Math.sin(lean)*h,ty=h;
  for(let k=0;k<9;k++){const a=k/9*Math.PI*2+R();B.part(G.box(4.4*s,.08,.7*s),{x:tx+Math.cos(a)*1.9*s,y:ty-.6*s,z:z+Math.sin(a)*1.9*s,ry:-a,rz:-.42,c:k%2?'#26402a':'#2f4d30'})}}
function cloudSprites(cx,cz,cy,n,R,P,spread,size){const L=[];for(let c=0;c<n;c++){const a=R()*Math.PI*2,r=Math.pow(R(),.6)*spread;const x0=cx+Math.cos(a)*r,z0=cz+Math.sin(a)*r,y0=cy+R()*60;const k=8+Math.floor(R()*12),w=(30+R()*80)*size;
    for(let j=0;j<k;j++){const oy=(R()-.25)*w*.35;const up=Math.max(0,Math.min(1,.5+oy/(w*.5)));L.push({pos:[x0+(R()-.5)*w*2.2,y0+oy,z0+(R()-.5)*w*1.3],size:w*(.4+R()*.5),color:mix(P.cloudBase,P.cloudTop,.3+.7*up),alpha:.62+R()*.32})}}return L}
const hex=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255),toHex=v=>'#'+v.map(x=>Math.round(Math.max(0,Math.min(1,x))*255).toString(16).padStart(2,'0')).join('');
const mix=(a,b,k)=>toHex(L3(hex(a),hex(b),k));

// long, sun-lit cloud banks low over the horizon (the sea chapter)
function cloudBank(cx,cz,R,P){const L=[];for(let c=0;c<34;c++){const a=R()*Math.PI*2,r=900+R()*1500;const x0=cx+Math.cos(a)*r,z0=cz+Math.sin(a)*r,y0=150+R()*260;const len=220+R()*420,n=16+Math.floor(R()*14);const dirx=-Math.sin(a),dirz=Math.cos(a);
    for(let j=0;j<n;j++){const u=(j/(n-1)-.5),bulge=1-Math.abs(u)*1.5;const w=(46+R()*60)*(.55+.6*Math.max(0,bulge));const oy=R()*w*.5*Math.max(.2,bulge);
      L.push({pos:[x0+dirx*u*len+(R()-.5)*30,y0+oy,z0+dirz*u*len+(R()-.5)*30],size:w,color:mix(P.cloudBase,P.cloudTop,Math.min(1,.25+oy/(w*.5)*.8)),alpha:.5+R()*.3})}}return L}
// oil palm: short trunk, arching fronds
function oilPalm(B,x,z,s,R){const h=(4.5+R()*3.5)*s;B.cyl(.34*s,h,{seg:6,x,z,c:'#4b3b2b'});const G1=['#3d6b2e','#33602a','#477a33','#2f5827'];B.sphere(1.1*s,{ws:6,hs:4,x,y:h,z,c:'#2c4a24'});
  const n=10,a0=R()*6.28;for(let k=0;k<n;k++){const a=a0+k/n*Math.PI*2+(R()-.5)*.3,ca=Math.cos(a),sa=Math.sin(a),c=G1[Math.floor(R()*4)];
    B.part(G.box(3.3*s,.09,.95*s),{x:x+ca*1.45*s,y:h+.75*s,z:z+sa*1.45*s,ry:-a,rz:.42,c});B.part(G.box(3.1*s,.09,.8*s),{x:x+ca*4.1*s,y:h+.72*s,z:z+sa*4.1*s,ry:-a,rz:-.5,c})}}
// V1C·13 — a broad tropical tree (rain tree / angsana): a forked trunk and a crown of overlapping, slightly flattened
// leaf clusters in several greens, lighter on top; replaces the single ball on a stick
const LEAF=['#22301f','#2a3a26','#1f2b1d','#2d3f27','#263620','#31452a'];
function tree(B,x,z,h,r,RT){const th=h*.46,lean=(RT()-.5)*.12;B.cyl(.24+RT()*.12,th+r*.5,{seg:6,x,z,rz:lean,c:'#3a2f25'});
  for(const s of[-1,1])B.cyl(.13,r*.9,{seg:5,x:x+s*r*.12,y:th,z,rz:s*.55,c:'#3a2f25'});
  const cy=th+r*.62,wide=RT()<.5?1.35:1,n=5+Math.floor(RT()*3);
  for(let k=0;k<n;k++){const a=k/n*6.283+RT()*.6,d=r*wide*(.45+RT()*.45);B.sphere(r*(.5+RT()*.3),{ws:7,hs:5,x:x+Math.cos(a)*d,y:cy+(RT()-.4)*r*.5,z:z+Math.sin(a)*d,sy:.62+RT()*.22,c:LEAF[Math.floor(RT()*4)]})}
  B.sphere(r*.82,{ws:8,hs:5,x,y:cy+r*.42,z,sx:wide,sz:wide,sy:.6,c:LEAF[4+Math.floor(RT()*2)]})}
// a few floors of lit office windows on the face that looks at the camera
function facade(B,x,z,w,h,face,RB,col){const fl=3.6;for(let y=4;y<h-3;y+=fl){if(RB()<.55)continue;const n=2+Math.floor(RB()*4),seg=w*.8/n;for(let k=0;k<n;k++){if(RB()<.3)continue;
  B.box(seg*.72,1.25,.05,{x:x-w*.4+seg*(k+.5),y,z:z+face,c:col,e:.8+RB()*.35})}}}
// a worker in hi-vis with a helmet
function worker(B,x,z,c,R,y0){const y=y0||0;B.box(.42,.85,.3,{x,y,z,c:'#2b3440'});B.box(.5,.75,.34,{x,y:y+.85,z,c});B.box(.52,.12,.36,{x,y:y+1.15,z,c:'#e9edf0',e:.25});B.sphere(.16,{ws:8,hs:6,x,y:y+1.76,z,c:'#c99a78'});B.sphere(.2,{ws:8,hs:6,x,y:y+1.86,z,sy:.6,c:R()<.6?'#f2f2ee':'#f0c23a'})}
/* ── the film ─────────────────────────────────────────────────────────────── */
function logistics(eng,o){o=o||{};const day=o.theme==='light';const P=THEMES[day?'light':'dark'];const R=rng(11),RT=rng(57),RB=rng(91);
  eng.theme=Object.assign({},eng.theme,P.theme,{shadow:Object.assign({},P.theme.shadow,{center:()=>eng.cam.target})});eng.cam.near=.5;eng.cam.far=4200;eng.cam.fov=38;
  eng.sky=Object.assign({sun:V(P.theme.light)},P.sky);
  function V(v){const l=Math.hypot(v[0],v[1],v[2]);return[v[0]/l,Math.max(.06,v[1]/l*.55),v[2]/l]}
  const grp=eng.group();eng.add(grp);let curSet=null;const add=m=>{grp.add(m);m.set=curSet;return m};const anims=[];
  const S={factory:[0,0,0],road:[4200,0,0],port:[-4200,0,0],sea:[0,0,-5200],site:[0,0,5200]};
  const std=(g,m)=>add(eng.mesh(g,Object.assign({type:'std',color:'#ffffff'},m||{})));
  const glow=(list,m)=>add(eng.mesh(G.sprites(list),Object.assign({type:'sprite',blend:'add',depthWrite:false,soft:1.8,core:.7,bloomK:1.3,opacity:.95},m||{})));
  const mountShip=(seed,pos)=>{const g=eng.group();add(g);const p=shipParts(seed);g.add(eng.mesh(p.hull,{type:'std',color:'#ffffff',metal:.35,rough:.5,detail:.35,panel:80,cull:false}));
    g.add(eng.mesh(p.boxes,{type:'std',color:'#ffffff',metal:.3,rough:.58,detail:.3,panel:80,corr:10.5}));g.position=pos.slice();g.dirty=true;return g};

  // water: a detailed patch that follows the camera, and a coarse sheet to the horizon
  const near=add(eng.mesh(G.plane(1600,1600,160,160),{type:'water',deep:P.water.deep,shallow:P.water.shallow,skyC:P.water.skyC,amp:.55,spec:.42,glitter:1,micro:1}));near.order=-6;
  const far=add(eng.mesh(G.plane(12000,12000,40,40),{type:'water',deep:P.water.deep,shallow:P.water.shallow,skyC:P.water.skyC,amp:0,spec:.3,glitter:.7,micro:.8}));far.position=[0,-.35,0];far.order=-7;
  anims.push(()=>{const e=eng.cam.eye;near.position=[Math.round(e[0]/20)*20,0,Math.round(e[2]/20)*20];near.dirty=true});

  /* 1 · factory ------------------------------------------------------------ */
  curSet='factory';const F=S.factory;const HL=64,HW=30,HH=16;let bridge,hook,lowloader;
  {const B=new BM3D.Builder();const [X,,Z]=F;
   B.box(900,.6,700,{x:X,y:-.6,z:Z,c:P.land});B.box(260,.32,190,{x:X,y:-.3,z:Z+20,c:P.concrete});B.box(15,.34,700,{x:X+74,y:-.3,z:Z,c:P.asphalt});
   for(let i=-340;i<350;i+=12)B.box(.25,.02,4,{x:X+74,y:.05,z:Z+i,c:'#d9d3c4',e:.12});
   B.box(HL,.12,HW,{x:X,y:0,z:Z,c:'#6a6f74'});
   for(let x=-HL/2;x<=HL/2;x+=8){for(const z of[-HW/2,HW/2])B.box(.7,HH,.7,{x:X+x,z:Z+z,c:'#69717a'});
     beam(B,[X+x,HH,Z-HW/2],[X+x,HH,Z+HW/2],.35,'#5e666f');beam(B,[X+x,HH,Z-HW/2],[X+x,HH+4,Z],.45,'#5e666f');beam(B,[X+x,HH+4,Z],[X+x,HH,Z+HW/2],.45,'#5e666f');
     for(let k=1;k<6;k++){const zz=-HW/2+k*HW/6;beam(B,[X+x,HH,Z+zz],[X+x,HH+4*(1-Math.abs(zz)/(HW/2)),Z+zz],.18,'#5e666f')}}
   for(let k=0;k<=8;k++){const zz=-HW/2+k*HW/8;const yy=HH+4*(1-Math.abs(zz)/(HW/2));beam(B,[X-HL/2,yy+.35,Z+zz],[X+HL/2,yy+.35,Z+zz],.22,'#5a6169')}
   const sl=Math.atan2(4,HW/2),rl=Math.hypot(4,HW/2);B.part(G.box(HL+1.2,.16,rl),{x:X,y:HH+2.55,z:Z-HW/4,rx:-sl,c:'#4b5158'});B.part(G.box(HL+1.2,.16,rl),{x:X,y:HH+2.55,z:Z+HW/4,rx:sl,c:'#4b5158'});
   for(let x=-HL/2+6;x<HL/2;x+=12)B.part(G.box(4,.18,rl*.9),{x:X+x,y:HH+2.62,z:Z-HW/4,rx:-sl,c:'#cfe6ef',e:.25});
   B.box(HL,HH,.25,{x:X,z:Z-HW/2,c:'#5a626b'});for(const s of[-1,1])B.box(.25,HH,HW,{x:X+s*HL/2,z:Z,c:'#5a626b'});B.box(HL,3,.25,{x:X,y:HH-3,z:Z+HW/2,c:'#4d545c'});
   B.box(14,1.2,.3,{x:X-18,y:HH-2.4,z:Z+HW/2+.2,c:'#e9edf0',e:.2});
   // V1C·12 — clerestory windows lit from inside, a roller door, rust runs under the sills and the column feet
   for(let x=-HL/2+3;x<=HL/2-3;x+=4){B.box(3.6,1.6,.42,{x:X+x,y:HH-5.4,z:Z-HW/2,c:'#ffd6a0',e:.62});B.box(.22,1.8,.5,{x:X+x+1.9,y:HH-5.5,z:Z-HW/2,c:'#2b3138'})}
   for(const sx of[-1,1])for(let z=-HW/2+3;z<=HW/2-3;z+=4){B.box(.42,1.6,3.6,{x:X+sx*HL/2,y:HH-5.4,z:Z+z,c:'#ffd6a0',e:.62});B.box(.5,1.8,.22,{x:X+sx*HL/2,y:HH-5.5,z:Z+z+1.9,c:'#2b3138'})}
   B.box(.4,8.4,9,{x:X+HL/2+.12,y:0,z:Z+4,c:'#7a838c'});for(let k=0;k<16;k++)B.box(.46,.06,9,{x:X+HL/2+.14,y:.3+k*.52,z:Z+4,c:'#59616a'});B.box(.5,.5,9.6,{x:X+HL/2+.15,y:8.4,z:Z+4,c:'#3a4047'});
   B.box(.5,.4,.8,{x:X+HL/2+.4,y:9.4,z:Z+4,c:'#fff0d2',e:1});
   for(let i=0;i<26;i++){const onSide=i%2,ln=1.4+R()*4.2,w=.25+R()*.4;if(onSide){const sx=R()<.5?-1:1;B.box(.06,ln,w,{x:X+sx*(HL/2+.16),y:HH-6.4-ln,z:Z-HW/2+2+R()*(HW-4),c:R()<.5?'#6e4127':'#7d4b2c'})}
     else B.box(w,ln,.06,{x:X-HL/2+2+R()*(HL-4),y:HH-6.4-ln,z:Z-HW/2-.16,c:R()<.5?'#6e4127':'#7d4b2c'})}
   for(let x=-HL/2;x<=HL/2;x+=8)B.box(.9,.9,.9,{x:X+x,y:0,z:Z-HW/2,c:'#6a4630'});
   for(const z of[-HW/2+1.2,HW/2-1.2])beam(B,[X-HL/2,13,Z+z],[X+HL/2,13,Z+z],.6,'#c79a2c');
   for(let x=-28;x<=28;x+=8)for(const z of[-8,0,8])B.box(1.8,.14,.5,{x:X+x,y:HH-.3,z:Z+z,c:'#ffe3b0',e:1});
   drum(B,X-16,1.6,Z-6,9,1.15,'#8f989f');for(const x of[-19,-13])B.box(1,1,2.2,{x:X+x,y:0,z:Z-6,c:'#5b4330'});
   drum(B,X+2,1.4,Z-9,6,1.05,'#3b4148');B.box(1.2,2.4,1.2,{x:X-2,y:0,z:Z-11,c:'#2f6b8f'});
   for(let i=0;i<10;i++)B.box(2.4,1.4+R()*1.2,1.6,{x:X-28+i*2.8,y:0,z:Z+11,c:i%3?'#6b5a46':'#4f5d67'});
   // boiler house and stack beside the hall, floodlights, containers and trees
   B.box(18,22,20,{x:X-52,z:Z-6,c:'#5c636b'});for(let k=0;k<4;k++)B.box(18.2,.6,20.2,{x:X-52,y:4+k*5,z:Z-6,c:'#454c54'});B.cyl(1.4,40,{seg:20,x:X-58,z:Z-12,c:'#727980'});B.cyl(1.55,1,{seg:20,x:X-58,y:38,z:Z-12,c:'#9a3a2e'});
   for(let k=0;k<4;k++)B.cyl(1.43,1.6,{seg:20,x:X-58,y:30.4+k*1.6,z:Z-12,c:k%2?'#eceae6':'#b8352a'});
   for(const dz of[-.35,.35])B.box(.08,36,.08,{x:X-56.45,y:2,z:Z-12+dz,c:'#3b4148'});for(let k=0;k<44;k++)B.box(.06,.06,.7,{x:X-56.45,y:2.4+k*.8,z:Z-12,c:'#3b4148'});
   B.cyl(2.3,.12,{seg:20,x:X-58,y:26,z:Z-12,c:'#4a5058'});B.box(.2,.4,.2,{x:X-58,y:40.4,z:Z-12,c:'#ff3b2f',e:1.4});
   for(const x of[-24,0,24])B.box(.8,.35,.5,{x:X+x,y:HH-3.6,z:Z+HW/2+.4,c:'#fff1d6',e:1});
   for(let k=0;k<6;k++)B.box(.15,.9,.14,{x:X-52+(k%3-1)*4,y:6+Math.floor(k/3)*6,z:Z+4.05,c:'#ffd9a6',e:.7});
   // 1C75: the front-left mast stood in the opening shot's path (a pole across the middle of the sign-in film) — moved to the yard's corner
   const FLOOD=[[-66,10],[40,40],[-40,-30],[48,-24]];
   for(const [x,z] of FLOOD){B.box(.5,18,.5,{x:X+x,z:Z+z,c:'#59606a'});B.box(2.6,.8,1,{x:X+x,y:17.6,z:Z+z,c:'#2b3036'})}
   for(let i=0;i<14;i++){const x=X+30+(i%4)*3,z=Z-40+Math.floor(i/4)*13;B.box(2.44,2.6,12.2,{x,z,c:MUTED[i%MUTED.length]});if(i%3===0)B.box(2.44,2.6,12.2,{x,z,y:2.62,c:MUTED[(i+5)%MUTED.length]})}
   for(let i=0;i<140;i++){const a=R()*Math.PI*2,r=140+R()*260;const x=X+Math.cos(a)*r,z=Z+Math.sin(a)*r*.8;if(Math.abs(x-X-74)<14)continue;const h=6+R()*9,rr=2.4+R()*2.2;R();tree(B,x,z,h,rr,RT)}
   std(B.build(),{metal:.32,rough:.6,detail:.9,panel:1.3});
   glow(FLOOD.map(([x,z])=>({pos:[F[0]+x,17.4,F[2]+z+.6],size:2.4,color:P.lamp})),{bloomK:1.1});
   glow([{pos:[F[0]-58,40.6,F[2]-12],size:1.6,color:'#ff3b2f'},{pos:[F[0]+HL/2+.9,9.4,F[2]+4],size:2,color:P.lamp},...[-24,0,24].map(x=>({pos:[F[0]+x,HH-3.8,F[2]+HW/2+.9],size:1.8,color:P.lamp}))],{bloomK:1.3});
   glow(Array.from({length:21},(_,i)=>({pos:[F[0]-28+(i%7)*8+((i%7)*8>56?0:0),HH-.6,F[2]+[-8,0,8][Math.floor(i/7)]],size:2.6,color:'#ffd9a2'})),{opacity:.55,bloomK:.9});
   // welding sparks and steam
   const sp=[];for(let i=0;i<60;i++)sp.push({pos:[F[0]+2,1.6,F[2]-7.9],vel:[(R()-.5)*3,2+R()*3,(R()-.2)*3],size:.12,grow:-.08,life:.6+R()*.5,seed:R(),color:i%3?'#ffb347':'#fff1c2'});
   add(eng.mesh(G.sprites(sp),{type:'sprite',blend:'add',depthWrite:false,soft:1.4,core:1,bloomK:1.8,opacity:.95,grav:[0,-9,0]}));
   const st=[];for(let i=0;i<40;i++)st.push({pos:[F[0]-58,40,F[2]-12],vel:[1.2+R()*.8,2.2+R()*1.5,(R()-.5)*.8],size:2.2,grow:7,life:7+R()*3,seed:R(),color:'#e7e2dc',alpha:.55});
   const steam=add(eng.mesh(G.sprites(st),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.5,opacity:.65,noBloom:true}));steam.order=6;
   // overhead crane, the drum on its hook and the waiting low-loader
   const bb=new BM3D.Builder();for(const z of[-1.2,1.2])bb.box(1,1.4,HW-1.4,{z,y:13.3,c:'#d3a32e',x:0});bb.box(3,1.4,3,{y:14.7,c:'#2f353c'});bb.box(.12,1.1,HW-1.4,{x:.6,y:13.3,c:'#1d2227'});for(const x of[-.4,.4])bb.box(.06,4.6,.06,{x,y:8.8,z:4,c:'#1a1d21'});
   bridge=std(bb.build(),{metal:.5,rough:.45,detail:.6});
   const hb=new BM3D.Builder();for(const z of[-1.6,1.6])for(const x of[-2.6,2.6])beam(hb,[x*.15,5.2,z*.15],[x,1.2,z*.8],.07,'#1a1d21');hb.box(1.4,1,1,{y:5.2,c:'#e0b43a'});
   drum(hb,0,0,0,9.2,1.3,'#a9b0b6');for(const x of[-2.6,2.6])hb.part(G.ring(1.33,1.42,24),{x,y:0,z:0,rz:Math.PI/2,c:'#e0b43a'});
   hook=std(hb.build(),{metal:.55,rough:.38,detail:.5,panel:1});
   lowloader=std(truckGeo('#b8c0c8','none'),{metal:.45,rough:.5,detail:.6,panel:1});lowloader.position=[F[0]+18,0,F[2]+4];lowloader.rotation=[0,Math.PI,0]}

  /* 2 · highway convoy at dusk ------------------------------------------------ */
  curSet='road';const Rd=S.road;const convoy=[];
  {const B=new BM3D.Builder();const [X,,Z]=Rd;
   B.box(2200,.6,2200,{x:X,y:-.6,z:Z,c:P.land});
   B.box(1500,1.2,17,{x:X,y:7,z:Z,c:'#3a3f45'});B.box(1500,.06,16.4,{x:X,y:8.2,z:Z,c:P.asphalt});
   for(const z of[-8.3,8.3])B.box(1500,1.1,.45,{x:X,y:8.2,z:Z+z,c:'#8c9298'});B.box(1500,.9,.6,{x:X,y:8.2,z:Z,c:'#7d838a'});
   for(let x=-740;x<=740;x+=40){B.box(2.4,7,7,{x:X+x,y:0,z:Z,c:'#4a5057'})}
   for(let x=-748;x<=748;x+=9)for(const z of[-4.1,4.1])B.box(4,.02,.18,{x:X+x,y:8.27,z:Z+z,c:'#e8e2d4',e:.25});
   for(let x=-740;x<=740;x+=45)for(const s of[-1,1]){B.box(.3,10,.3,{x:X+x,y:8.2,z:Z+s*8.6,c:'#5d646c'});beam(B,[X+x,18,Z+s*8.6],[X+x,18.4,Z+s*5.5],.22,'#5d646c');B.box(1.2,.3,.6,{x:X+x,y:18.2,z:Z+s*5.4,c:'#2b3036'})}
   // city at the horizon (lit windows)
   const TOPS=[];for(let i=0;i<150;i++){const side=R()<.55?-1:1;const x=X+(R()-.5)*1700,z=Z+side*(320+R()*620),w=18+R()*42,d=18+R()*36,h=14+Math.pow(R(),2)*110,bc=R()<.5?'#1f252c':'#262c33';B.box(w,h,d,{x,z,c:bc});
     const nw=4+Math.floor(R()*10);for(let k=0;k<nw;k++){R();R()}
     facade(B,x,z,w,h,-side*(d/2+.05),RB,P.city);
     if(h>46){const sh=h*(.12+RB()*.16);B.box(w*.72,sh,d*.72,{x,y:h,z,c:bc});facade(B,x,z,w*.72,sh,-side*(d*.36+.05),RB,P.city);
       if(RB()<.6){B.box(.5,9+RB()*14,.5,{x:x+w*.2,y:h+sh,z,c:'#3a4048'});TOPS.push({pos:[x+w*.2,h+sh+9.5+RB()*12,z],size:2.4,color:'#ff3b2f'})}}
     else B.box(w*.3,2.2,d*.3,{x:x+w*(RB()-.5)*.4,y:h,z,c:'#3b4148'})}
   for(let i=0;i<120;i++){const x=X+(R()-.5)*1400,z=Z+(R()<.5?-1:1)*(30+R()*240);const h=6+R()*8,rr=2.4+R()*2;if(RT()<.42)oilPalm(B,x,z,.85+RT()*.45,RT);else tree(B,x,z,h,rr,RT)}
   // oil-palm estate rows beyond the verges (the Malaysian highway view)
   for(const side of[-1,1])for(let row=0;row<5;row++)for(let k=0;k<34;k++){const x=X-620+k*37+(row%2)*18+(RT()-.5)*5,z=Z+side*(70+row*16+(RT()-.5)*4);if(RT()<.12)continue;oilPalm(B,x,z,.8+RT()*.35,RT)}
   std(B.build(),{metal:.3,rough:.62,detail:.7,panel:2});glow(TOPS,{bloomK:1.2,opacity:.85});
   const LL=[];for(let x=-740;x<=740;x+=45)for(const s of[-1,1])LL.push({pos:[X+x,18,Z+s*5.4],size:1.7,color:P.lamp});glow(LL,{bloomK:.75,opacity:.75});   // street lamps at dusk: lit, not blinding
   const mk=(geo,lights)=>{const m=std(geo,{metal:.5,rough:.42,detail:.55,panel:1});const g=add(eng.mesh(G.sprites(lights),{type:'sprite',blend:'add',depthWrite:false,soft:1.6,core:1,bloomK:2,opacity:.95}));return{m,g}};
   const head=(x,z)=>[{pos:[x,1.4,z-.95],size:.9,color:'#fff4dc'},{pos:[x,1.4,z+.95],size:.9,color:'#fff4dc'}];
   const tail=(x,z)=>[{pos:[x,1.3,z-1.25],size:.55,color:'#ff3b2f'},{pos:[x,1.3,z+1.25],size:.55,color:'#ff3b2f'}];
   convoy.push(Object.assign(mk(truckGeo('#c9ced3','drum'),[...head(22.5,0),...tail(-1.2,0)]),{gap:0}));
   convoy.push(Object.assign(mk(truckGeo('#8c2f2a','drum'),[...head(22.5,0),...tail(-1.2,0)]),{gap:-34}));
   convoy.push(Object.assign(mk(pickupGeo(),[...head(2.6,0).map(l=>Object.assign(l,{size:.7})),{pos:[.6,3.05,0],size:1.3,color:'#ffb000'}]),{gap:30}));
   anims.push(t=>{const b=convoy[2].g;b.mat.opacity=.55+.45*(Math.sin(t*9)>0?1:0)})}

  /* 3 · container terminal (loading) and 5 · discharge ------------------------ */
  curSet='port';const Pt=S.port;const cranes=[];let berthShip;
  {const B=new BM3D.Builder();const [X,,Z]=Pt;
   B.box(1200,3,110,{x:X,y:0,z:Z-55,c:P.concrete});B.box(1200,3.4,600,{x:X,y:-.4,z:Z-410,c:P.land});B.box(1200,2.6,.6,{x:X,y:.2,z:Z-.3,c:'#3c4146'});
   for(const z of[-3,-30])B.box(1200,.12,.35,{x:X,y:3,z:Z+z,c:'#8d949b'});
   for(let x=-560;x<=560;x+=18)B.cyl(.35,.7,{seg:8,x:X+x,y:3,z:Z-1.2,c:'#d1a62f'});
   for(let r=0;r<6;r++)for(let b=0;b<22;b++){const x=X-280+b*13.5,z=Z-52-r*3.1;const h=1+Math.floor(R()*4);if(R()<.12)continue;for(let t=0;t<h;t++)B.box(12.2,2.55,2.44,{x,z,y:3+t*2.6,c:MUTED[Math.floor(R()*MUTED.length)]})}
   for(const x of[-300,-120,60,240]){for(const s of[-1,1])B.box(1,20,1,{x:X+x+s*12,y:3,z:Z-60,c:'#c9a332'});beam(B,[X+x-12,23,Z-60],[X+x+12,23,Z-60],1.4,'#c9a332')}
   for(const x of[-420,-200,0,200,420]){B.box(1.2,34,1.2,{x:X+x,y:3,z:Z-92,c:'#8d949b'});B.box(5,1.4,2,{x:X+x,y:36.4,z:Z-92,c:'#2b3036'})}
   B.box(60,14,30,{x:X+430,y:3,z:Z-70,c:'#59616a'});B.box(60.2,1.2,30.2,{x:X+430,y:12,z:Z-70,c:'#2f6b8f'});
   std(B.build(),{metal:.35,rough:.58,detail:.6,panel:13.6});
   glow([-420,-200,0,200,420].map(x=>({pos:[X+x,36.6,Z-90.6],size:5.5,color:P.lamp})),{bloomK:1.6});
   const sg=stsGeo();for(const x of[-140,0,140]){const m=std(sg,{metal:.55,rough:.42,detail:.45,panel:14});m.position=[X+x,0,Z];
     const tg=new BM3D.Builder();tg.box(7,3,9,{y:-1.5,c:'#4a525b'});for(const z of[-1.6,1.6])for(const xx of[-1.8,1.8])beam(tg,[xx*.6,-1.5,z*.8],[xx,-14,z],.08,'#16191d');tg.box(6,.7,12.6,{y:-14.6,c:'#d1a62f'});tg.box(2.44,2.6,12.2,{y:-17.3,c:MUTED[(x/140+3)%MUTED.length|0]});
     const tr=std(tg.build(),{metal:.5,rough:.45,detail:.6});cranes.push({m,tr,x:X+x});
     glow([{pos:[X+x,80.6,Z-14],size:2.4,color:'#ff3b2f'}],{bloomK:2})}
   berthShip=mountShip(5,[X+10,0,Z+24]);
   glow([{pos:[X+10-72.6,34.6,Z+24-20.8],size:1.6,color:'#ff3b2f'},{pos:[X+10-72.6,34.6,Z+24+20.8],size:1.6,color:'#2ee66a'},{pos:[X+10-74,46.8,Z+24],size:1.8,color:'#ffffff'}],{bloomK:2})}

  /* 4 · at sea -------------------------------------------------------------- */
  curSet='sea';const Sea=S.sea;let seaShip,wake;
  {seaShip=mountShip(9,[Sea[0],0,Sea[2]]);
   const W=[];
   for(let i=0;i<300;i++){const side=R()<.5?-1:1;W.push({pos:[-116+R()*5,.35,side*(1+R()*9)],vel:[-10-R()*4,0,side*(.5+R()*1.9)],size:2.2,grow:2.4,life:13+R()*7,seed:R(),color:'#e3ecee',alpha:.5})}
   for(let i=0;i<120;i++){const side=R()<.5?-1:1;W.push({pos:[104+R()*6,.15,side*(1.5+R()*3)],vel:[-11-R()*3,.25+R()*.3,side*(3+R()*3.5)],size:.9,grow:2.2,life:2.4+R()*1.6,seed:R(),color:'#f6f9fa',alpha:.6})}
   for(let i=0;i<220;i++){const side=R()<.5?-1:1;const x=-108+R()*206;W.push({pos:[x,.3,side*(hullSect((x+114)/224).bw+.5)],vel:[-10-R()*3,.1,side*(.5+R()*1.2)],size:1.1,grow:1.5,life:3+R()*3,seed:R(),color:'#eef4f5',alpha:.5})}
   wake=eng.mesh(G.sprites(W),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.6,opacity:.82,noBloom:true});wake.order=4;seaShip.add(wake);
   const ex=[];for(let i=0;i<26;i++)ex.push({pos:[-89.6,42,(i%3-1)*2],vel:[-5-R()*2,1.6+R()*1.2,(R()-.5)*.8],size:1.6,grow:3.4,life:6+R()*3,seed:R(),color:'#6d6660',alpha:.3});
   const exh=eng.mesh(G.sprites(ex),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.5,opacity:.5,noBloom:true});exh.order=5;seaShip.add(exh);
   const nav=eng.mesh(G.sprites([{pos:[-72.6,34.6,-20.8],size:1.5,color:'#ff3b2f'},{pos:[-72.6,34.6,20.8],size:1.5,color:'#2ee66a'},{pos:[-74,46.8,0],size:1.7,color:'#ffffff'},{pos:[103,25.8,0],size:1.5,color:'#ffffff'},{pos:[-113,17.4,0],size:1.3,color:'#ffffff'}]),{type:'sprite',blend:'add',depthWrite:false,soft:1.8,core:.7,bloomK:1.6,opacity:.95});seaShip.add(nav);
   // islands on the horizon and a second vessel far off
   const IB=new BM3D.Builder();
   for(const [a,r,w,h] of[[.35,1150,300,70],[.62,1300,420,110],[1.2,1050,200,46],[2.5,1250,380,80],[3.4,1100,260,60],[4.3,1300,460,120],[5.2,1180,240,52]]){const x=Sea[0]+Math.cos(a)*r,z=Sea[2]+Math.sin(a)*r;
     for(let k=0;k<4;k++)IB.sphere(1,{ws:14,hs:8,x:x+(R()-.5)*w,y:-4,z:z+(R()-.5)*w*.5,sx:w*(.3+R()*.3),sy:h*(.45+R()*.55),sz:w*(.22+R()*.2),c:day?'#3f5348':'#252f33'})}
   IB.box(150,7,20,{x:Sea[0]+520,y:0,z:Sea[2]+760,c:'#1a2029'});IB.box(96,9,17,{x:Sea[0]+512,y:7,z:Sea[2]+760,c:'#4a3a36'});IB.box(10,20,18,{x:Sea[0]+455,y:7,z:Sea[2]+760,c:'#c9cdd0'});
   std(IB.build(),{metal:.1,rough:.9,detail:.3,panel:400});
   glow([{pos:[Sea[0]+455,29,Sea[2]+760],size:5,color:'#fff0d0'}],{bloomK:1.2,opacity:.8});
   const cl=add(eng.mesh(G.sprites(cloudBank(Sea[0],Sea[2],R,P)),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.25,opacity:.8,noBloom:true,noFog:true}));cl.order=5;
   const cl2=add(eng.mesh(G.sprites(cloudSprites(Pt[0],Pt[2]+700,230,22,R,P,900,1.2)),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.3,opacity:.75,noBloom:true,noFog:true}));cl2.order=5;cl2.set='port';
   anims.push(t=>{cl.position=[t*1.2%300,0,0];cl.dirty=true})}

  /* 6 · palm-oil mill site --------------------------------------------------- */
  curSet='site';const St=S.site;let siteLoad,siteLine;const TIPY=57;
  {const B=new BM3D.Builder(),K=new BM3D.Builder();const [X,,Z]=St;
   const b=(w,h,d,x,y,z,c,e)=>B.box(w,h,d,{x:X+x,y,z:Z+z,c,e}),k=(w,h,d,x,y,z,c)=>K.box(w,h,d,{x:X+x,y,z:Z+z,c});
   const bm=(p,q,w,c)=>beam(B,[X+p[0],p[1],Z+p[2]],[X+q[0],q[1],Z+q[2]],w,c);
   const EARTH=day?'#a07a55':'#7a5a40',GREEN=day?'#4a6b3a':'#2d4124',STEEL='#9c4a35',GAL='#8d949b';
   // ground: plantation floor, laterite yard, concrete apron, estate roads
   b(2600,.6,2600,0,-.6,0,day?'#3f5c33':'#27391f');b(304,.3,214,-24,-.27,-6,EARTH);b(196,.3,128,-14,-.2,-10,P.concrete);
   b(12,.34,1400,112,-.3,0,P.asphalt);for(let z=-690;z<690;z+=12)b(.25,.02,4,112,.05,z,'#d9d3c4',.12);b(20,.3,10,98,-.24,44,P.asphalt);
   for(const z of[-262,262])b(1400,.3,7,0,-.27,z,EARTH);for(const x of[-240,300])b(7,.3,1400,x,-.27,0,EARTH);
   // a ribbed-cladding shed with a pitched roof and roof lights
   const shed=(cx,cz,L,Wd,eave,rise,wall,roof)=>{k(L,eave,Wd,cx,0,cz,wall);const sl=Math.atan2(rise,Wd/2),rl=Math.hypot(rise,Wd/2)+.9;
     for(const s of[-1,1])B.part(G.box(L+2,.28,rl),{x:X+cx,y:eave+rise/2+.12,z:Z+cz+s*Wd/4,rx:s*sl,c:roof});
     for(let i=0;i<6;i++)k(L-.1,rise/6,Wd*(1-(i+1)/6),cx,eave+i*rise/6,cz,wall);b(L+2.2,.5,1,cx,eave+rise+.05,cz,GAL);
     for(let x=-L/2+8;x<L/2-2;x+=14)for(const s of[-1,1])B.part(G.box(3,.3,rl*.62),{x:X+cx+x,y:eave+rise/2+.2,z:Z+cz+s*Wd/4,rx:s*sl,c:'#f1e2bd',e:.55})};
   // the existing mill: process building, old boiler house, chimney
   shed(-12,-56,96,30,13,6,'#cdc6b3','#7b8891');
   for(const x of[-46,-22,2,26]){b(9.4,7.4,.3,x,0,-40.95,'#12181e');b(8.6,6.6,.2,x,.2,-40.82,'#ffc778',.6)}
   for(let x=-54;x<=30;x+=6)b(2.2,1.2,.2,x,9.6,-40.9,'#ffd9a0',.45);
   shed(-76,-54,24,24,25,5,'#8c9eaa','#69747c');b(8,3,3,-88,13,-46,'#6b737b');
   const cr=y=>2.5-1*y/60;B.cyl(cr(0),60,{rt:cr(60),seg:26,x:X-96,z:Z-44,c:'#c9c5bb'});
   for(let i=0;i<4;i++){const y0=45+i*3.75;B.cyl(cr(y0)+.05,3.75,{rt:cr(y0+3.75)+.05,seg:26,x:X-96,y:y0,z:Z-44,c:i%2?'#e9e6df':'#b3352a'})}
   for(const y of[30,44]){B.cyl(cr(y)+1.3,.25,{seg:22,x:X-96,y,z:Z-44,c:'#3a4149'});B.part(G.ring(cr(y)+1.25,cr(y)+1.35,22),{x:X-96,y:y+1.1,z:Z-44,c:GAL})}
   b(.5,45,.16,-93.4,0,-44,'#6b737b');
   // the new boiler island: plinth, primer-red steel frame, stair tower, dust collector and duct to the chimney
   b(28,1.2,21,0,0,0,'#a3a6a8');b(31,.5,24,0,0,0,'#8a8d8f');
   for(const x of[-12,0,12])for(const z of[-8.5,8.5]){b(.85,31,.85,x,1.2,z,STEEL);b(1.6,.4,1.6,x,1.2,z,'#5a5f64')}
   for(const y of[11.5,21.5,31.6]){for(const z of[-8.5,8.5])bm([-12,y,z],[12,y,z],.6,STEEL);for(const x of[-12,12])bm([x,y,-8.5],[x,y,8.5],.6,STEEL)}
   for(const [x0,x1] of[[-12,0],[0,12]]){bm([x0,1.4,-8.5],[x1,11.5,-8.5],.3,STEEL);bm([x1,11.5,-8.5],[x0,21.5,-8.5],.3,STEEL);bm([x0,21.5,-8.5],[x1,31.6,-8.5],.3,STEEL)}
   for(const x of[-12,12]){bm([x,1.4,-8.5],[x,11.5,8.5],.3,STEEL);bm([x,11.5,8.5],[x,21.5,-8.5],.3,STEEL)}
   for(const y of[11.9,21.9]){b(24,.16,2.2,0,y,-9.8,'#6b737b');b(24,.08,.08,0,y+1.1,-10.85,'#e0b43a');for(let x=-12;x<=12;x+=3)b(.08,1.1,.08,x,y,-10.85,'#e0b43a')}
   for(let f=0;f<6;f++){const y0=1.2+f*5,dir=f%2?-1:1;bm([-14.6-dir*2.4,y0,-11.5],[-14.6+dir*2.4,y0+5,-11.5],.7,'#6b737b')}
   for(const x of[-17.4,-11.8])for(const z of[-12.2,-10.8])b(.3,31,.3,x,1.2,z,'#e0b43a');
   b(11,9,9,-27,9,3,'#8b949b');for(const z of[.6,5.4])B.cyl(.7,5,{rt:3.2,seg:4,x:X-27,y:4,z:Z+z,ry:Math.PI/4,c:'#7b848b'});for(const x of[-31.6,-22.4])for(const z of[-1,7])b(.5,9,.5,x,0,z,'#5e666f');
   bm([-12.5,16,3],[-21.5,14,3],2.2,'#7b848b');bm([-32,14,3],[-84,14,3],2.6,'#7b848b');bm([-84,14,3],[-84,14,-42],2.6,'#7b848b');bm([-84,14,-43],[-94,14,-44],2.6,'#7b848b');
   for(const x of[-46,-62,-78]){b(.5,12.7,.5,x,0,2,'#5e666f');b(.5,12.7,.5,x,0,4,'#5e666f')}for(const z of[-12,-28]){b(.5,12.7,.5,-85,0,z,'#5e666f');b(.5,12.7,.5,-83,0,z,'#5e666f')}
   // crude-oil tank farm with bund, stairs and rails
   for(let i=0;i<3;i++){const tx=-100+i*21,tz=38;B.cyl(8,15,{seg:30,x:X+tx,z:Z+tz,c:'#d8d5ca'});B.cyl(8.12,2.2,{rt:.5,seg:30,x:X+tx,y:15,z:Z+tz,c:'#bdbab0'});B.cyl(8.05,1.3,{seg:30,x:X+tx,y:9.5,z:Z+tz,c:'#2f6f8f'});
     B.part(G.ring(8.05,8.2,30),{x:X+tx,y:16.1,z:Z+tz,c:GAL});for(let s=0;s<22;s++){const a=-1.2+s/22*2.3;B.part(G.box(1.6,.14,.9),{x:X+tx+Math.cos(a)*8.8,y:.68*s+.4,z:Z+tz+Math.sin(a)*8.8,ry:-a,c:GAL})}}
   for(const z of[26.5,49.5])b(68,1.1,.5,-79,0,z,'#9a9d9f');for(const x of[-113,-45])b(.5,1.1,23,x,0,38,'#9a9d9f');
   // kernel silos and gallery
   for(let i=0;i<4;i++){const sx=44+i*8.4,sz=-24;B.cyl(3.2,12,{seg:18,x:X+sx,y:6,z:Z+sz,c:'#c5c9cc'});B.cyl(.6,4,{rt:3.2,seg:18,x:X+sx,y:2,z:Z+sz,c:'#aab0b5'});B.cyl(3.2,1.6,{rt:.4,seg:18,x:X+sx,y:18,z:Z+sz,c:'#aab0b5'});
     for(const dx of[-2.4,2.4])for(const dz of[-2.4,2.4])b(.3,6.4,.3,sx+dx,0,sz+dz,'#5e666f')}
   b(30,1.5,1.8,56.6,19.8,-24,'#5f6d76');bm([41,20.5,-24],[36,17,-40],1.4,'#5f6d76');
   // fruit reception: ramp, bunch pile, inclined conveyor into the mill
   b(18,3,16,70,0,-58,'#8f9294');B.part(G.box(14,.4,16),{x:X+85.6,y:1.4,z:Z-58,rz:-.21,c:'#8f9294'});
   for(let i=0;i<70;i++)B.sphere(.55+R()*.35,{ws:6,hs:5,x:X+64+R()*11,y:3.2+R()*1.6*(1-Math.abs(R()-.5)),z:Z-63+R()*10,c:R()<.5?'#8a3a1c':'#5e2616'});
   bm([62,4,-58],[37,14.5,-58],2.6,'#5f6d76');for(const [x,h] of[[55,6],[47,9.4]]){b(.4,h,.4,x,0,-59.2,'#5e666f');b(.4,h,.4,x,0,-56.8,'#5e666f')}
   // office, guard house and gate
   b(28,7.4,10.4,66,0,34,'#e4e2db');b(29.6,.5,12,66,7.4,34,'#59616a');
   for(const y of[1.5,4.9])for(const s of[-1,1]){b(26,1.35,.14,66,y,34+s*5.24,'#0f1922');for(let n=0;n<9;n++)if(R()<.6)b(2.2,1.1,.2,54.6+n*2.86,y+.12,34+s*5.3,'#ffd9a0',.9)}
   b(4.4,3,4.4,103,0,52,'#e4e2db');b(5.4,.3,5.4,103,3,52,'#59616a');b(2,1,.14,103,1.4,49.75,'#ffd9a0',.9);b(.3,1.3,.3,105.6,0,46,'#5e666f');for(let n=0;n<5;n++)b(1.7,.16,.16,106.4+n*1.7,1.25,46,n%2?'#e9e6df':'#b3352a');
   // perimeter fence and floodlight masts
   for(const z of[-104,92]){for(const y of[1,2.1])b(264,.07,.07,-30,y,z,GAL);for(let x=-162;x<=102;x+=6)b(.14,2.2,.14,x,0,z,GAL)}
   for(const x of[-162,102]){for(const y of[1,2.1])b(.07,.07,x>0?132:196,x,y,x>0?-38:-6,GAL);for(let z=-104;z<=(x>0?28:92);z+=6)b(.14,2.2,.14,x,0,z,GAL)}
   const MAST=[[30,-30],[-40,26],[40,62],[-128,-20],[-128,70],[84,-84]];for(const [x,z] of MAST){b(.55,22,.55,x,0,z,'#59606a');b(3.2,.7,1.2,x,21.6,z,'#2b3036')}
   // laydown: crates, tube bundles, site cabins, drums of cable
   for(let i=0;i<9;i++)b(2.6+R()*1.6,1.3+R()*1.4,2.2,18+i*4.6,0,-22,i%3?'#8a6a45':'#5b6873');
   for(let r=0;r<3;r++)for(let c=0;c<6-r;c++)B.cyl(.42,13,{seg:8,x:X+31,y:.42+r*.74,z:Z+18+(c+r*.5)*.86,rz:Math.PI/2,c:'#7d858c'});
   for(const [x,z,c] of[[-38,-18,'#2f5878'],[-38,-14.6,'#d8dadb']]){b(12.2,2.6,2.44,x,0,z,c);b(.1,1.9,.9,x+6.12,.2,z,'#1a2028')}
   for(const [x,z] of[[46,10],[49.5,12]]){B.cyl(1.2,1.1,{seg:14,x:X+x,y:1.2,z:Z+z-.55,rx:Math.PI/2,c:'#6b4a2e'})}
   // effluent ponds beyond the fence
   for(let i=0;i<3;i++){const px=-140+i*44;b(40,.9,66,px,-.1,150,EARTH);b(35,.2,61,px,.72,150,day?'#3f6a63':'#27423f')}
   // people
   const WK=new BM3D.Builder();for(const [x,z] of[[15.5,11.5],[16.6,10.2],[-15.6,11],[14.8,-12.5],[17,3],[19,13],[24,6],[25.4,7.2],[8,14],[-4,14.6],[-17,-3],[30,-8],[33,14],[42,-9],[58,27],[60,27.8],[-30,-14],[98,49],[20,20],[21.2,21]])
     worker(WK,X+x,Z+z,R()<.5?'#f26a1b':'#d7e021',R);
   worker(WK,X+4,Z-9.6,'#f26a1b',R,12.06);worker(WK,X-6,Z-9.6,'#d7e021',R,22.06);
   std(WK.build(),{metal:.05,rough:.8,detail:0});
   // plantation: detailed palms near the mill, canopy further out
   const PB=new BM3D.Builder();const FAR=day?['#476b37','#3f6232','#52783d']:['#2b4425','#263d21','#31502a'];
   const keep=(x,z)=>!(x>-172&&x<122&&z>-114&&z<102)&&Math.abs(x-112)>9&&Math.abs(Math.abs(z)-262)>6&&Math.abs(x+240)>6&&Math.abs(x-300)>6&&!(x>-166&&x<-70+26&&z>110&&z<190);
   for(let iz=-72;iz<=72;iz++)for(let ix=-62;ix<=62;ix++){const x=ix*10.4+(iz&1?5.2:0)+(R()-.5)*1.6,z=iz*9+(R()-.5)*1.6;const d=Math.hypot(x,z);if(d>600||!keep(x,z)||(d>400&&R()<(d-400)/200))continue;
     if(d<178)oilPalm(PB,X+x,Z+z,.95+R()*.35,R);else PB.sphere(1,{ws:6,hs:4,x:X+x,y:5+R()*1.8,z:Z+z,sx:5.6,sy:2.7,sz:5.6,c:FAR[Math.floor(R()*3)]})}
   std(PB.build(),{metal:0,rough:.95,detail:.25,panel:300});
   std(B.build(),{metal:.35,rough:.58,detail:.55,panel:6});std(K.build(),{metal:.4,rough:.5,detail:.4,panel:90,corr:5.2});
   // steam, lamps, warm light at the doors
   const st2=[];for(let i=0;i<54;i++)st2.push({pos:[X-96,60.5,Z-44],vel:[1.5+R(),2.6+R()*1.6,(R()-.5)],size:2.8,grow:8.5,life:9+R()*3,seed:R(),color:'#f1ece4',alpha:.55});
   for(let i=0;i<16;i++)st2.push({pos:[X-30+i%4*14,19.4,Z-56],vel:[.8+R()*.6,1.4+R(),(R()-.5)*.6],size:1.2,grow:3.4,life:4+R()*2,seed:R(),color:'#ece8e2',alpha:.32});
   const stm=add(eng.mesh(G.sprites(st2),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.5,opacity:.66,noBloom:true}));stm.order=6;
   glow([{pos:[X-96,61.4,Z-44],size:1.9,color:'#ff3b2f'},{pos:[X+1,TIPY+1.2,Z],size:1.6,color:'#ff3b2f'},...MAST.map(([x,z])=>({pos:[X+x,21.4,Z+z],size:4.2,color:P.lamp})),
     ...[-46,-22,2,26].map(x=>({pos:[X+x,3.6,Z-40.2],size:5,color:'#ffb866'}))],{bloomK:1.4,opacity:.8});
   // vehicles
   const tk=std(truckGeo('#c9ced3','none'),{metal:.45,rough:.5,detail:.6});tk.position=[X+34,0,Z+24];tk.rotation=[0,Math.PI,0];
   const tk2=std(truckGeo('#8c2f2a','box'),{metal:.45,rough:.5,detail:.6});tk2.position=[X+112-2.9,0,Z+150];tk2.rotation=[0,Math.PI/2,0];
   for(const [x,z,r] of[[56,24,0],[62,24,0],[-46,22,Math.PI/2]]){const pk=std(pickupGeo(),{metal:.5,rough:.45,detail:.4});pk.position=[X+x,0,Z+z];pk.rotation=[0,r,0]}
   // crawler crane: tracks, house, counterweight, lattice boom and pendants
   const cb=new BM3D.Builder();const CX=40,foot=[CX-5,5,0],tip=[1,TIPY,0];const Y='#e0b43a';
   for(const z of[-3.3,3.3]){cb.box(12,1.7,1.7,{x:CX,y:0,z,c:'#23272c'});for(let x=-5;x<=5;x+=2)cb.cyl(.62,1.74,{seg:10,x:CX+x,y:.85,z:z-.87,rx:Math.PI/2,c:'#3a4047'})}
   cb.box(7.4,1.2,5,{x:CX,y:1.7,c:'#2f353c'});cb.box(11,3.2,5.6,{x:CX+1.6,y:2.9,c:Y});cb.box(2.8,2.8,2.1,{x:CX-3,y:3.1,z:-3.1,c:'#e9bd3a'});cb.box(.1,1.5,1.7,{x:CX-4.42,y:4,z:-3.1,c:'#16232e',e:.12});
   cb.box(3.2,4,6.4,{x:CX+8.2,y:2.6,c:'#33383e'});cb.box(11.2,.5,5.7,{x:CX+1.6,y:6.1,c:'#c79a2c'});
   const dx=tip[0]-foot[0],dy=tip[1]-foot[1],bl=Math.hypot(dx,dy),nx=-dy/bl*1.05,ny=dx/bl*1.05;const pt=(u,s,z)=>[foot[0]+dx*u+nx*s,foot[1]+dy*u+ny*s,z];
   for(const s of[-1,1])for(const z of[-1.05,1.05])beam(cb,pt(.03,s,z),pt(.985,s*.55,z*.6),.3,Y);
   const NL=18;for(let i=0;i<NL;i++){const u0=.03+i/NL*.955,u1=.03+(i+1)/NL*.955,sc=u=>1-.45*u;const s=i%2?1:-1;
     for(const z of[-1.05,1.05]){beam(cb,pt(u0,s*sc(u0),z*(1-.4*u0)),pt(u1,-s*sc(u1),z*(1-.4*u1)),.14,Y)}
     for(const q of[-1,1])beam(cb,pt(u0,q*sc(u0),s*1.05*(1-.4*u0)),pt(u1,q*sc(u1),-s*1.05*(1-.4*u1)),.14,Y)}
   beam(cb,[CX+5,6.2,0],[CX+8,17,0],.5,Y);beam(cb,[CX+1,6.2,0],[CX+8,17,0],.4,Y);for(const z of[-.5,.5]){beam(cb,[CX+8,17,z],[tip[0]+.6,tip[1]+.5,z],.1,'#1a1d21');beam(cb,[CX+8,17,z],[CX+8.6,6.4,z],.1,'#1a1d21')}
   cb.box(1.6,1.2,1.4,{x:tip[0],y:tip[1]-.6,c:'#2f353c'});
   const crane=std(cb.build(),{metal:.5,rough:.45,detail:.35,panel:20,cull:false});crane.position=[X,0,Z];
   // the load: the boiler pressure part (steam drum on top) on a spreader, and the hoist line
   const lb=new BM3D.Builder();lb.box(14,7.6,10,{y:0,c:'#a9b1b7'});for(const y of[1.2,3.6,6])lb.box(14.2,.34,10.2,{y,c:'#6f777f'});for(let x=-6;x<=6;x+=2)lb.box(.12,7.5,10.24,{x,y:.05,c:'#8e969d'});
   drum(lb,0,9.1,0,12.4,1.3,'#b7bec3');for(const x of[-4.6,0,4.6])for(const z of[-3.4,3.4]){beam(lb,[x,7.6,z],[x,9,z*.3],.34,'#8e969d')}
   for(const z of[-4.4,4.4])lb.cyl(.5,13.6,{seg:10,x:6.8,y:.6,z,rz:Math.PI/2,c:'#8e969d'});
   lb.box(11,.6,.6,{y:14.6,c:Y});for(const x of[-5.2,5.2]){beam(lb,[x,14.7,0],[x,10.2,0],.1,'#1a1d21');beam(lb,[x,15,0],[0,17.6,0],.1,'#1a1d21')}lb.box(1.3,1.6,1,{y:17.4,c:Y});
   siteLoad=std(lb.build(),{metal:.55,rough:.4,detail:.35,panel:30});siteLoad.position=[X,34,Z];
   const ln=new BM3D.Builder();for(const z of[-.25,.25])ln.box(.09,1,.09,{z,c:'#1a1d21'});siteLine=std(ln.build(),{metal:.2,rough:.7,detail:0});siteLine.position=[X,53,Z]}

  /* animation + camera ---------------------------------------------------- */
  curSet=null;const SETS=['factory','road','port','sea','port','site'];const showSet=n=>{for(const m of grp.children)if(m.set)m.visible=m.set===n};
  const cuts=[.18,.34,.52,.70,.84];
  const chapters=[{t:0,k:'01',title:'Factory · Subang',sub:'Fabricated, crated and lifted onto the low-loader'},{t:.18,k:'02',title:'Inland haulage',sub:'Prime movers and escorts to the port'},
    {t:.34,k:'03',title:'Port Klang',sub:'Customs, VGM and loading at the terminal'},{t:.52,k:'04',title:'Ocean freight',sub:'Across the sea, every surcharge checked'},
    {t:.70,k:'05',title:'Destination port',sub:'D/O, clearance and discharge'},{t:.84,k:'06',title:'Site installation',sub:'Set down on its foundation — one clear view'}];
  const bounds=[0,...cuts,1];
  // 1C29: the convoy drives at a heavy-haul pace (~100 units in the 14 s shot; it used to cover 240 and looked like a race car)
  const CONVOY_RUN=100;
  const shots=[
   u=>{const [X,,Z]=F;const ex=lerp(-62,-14,easeIO(u)),ez=lerp(66,26,easeIO(u));return{eye:[X+ex,lerp(7,9.5,u),Z+ez],target:[X+lerp(-2,8,u),lerp(7.5,5,u),Z+lerp(0,3,u)],r:60}},
   u=>{const x=Rd[0]-120+u*CONVOY_RUN,lead=[x,8.3,Rd[2]-4.1];const a=easeIO(u);return{eye:add3(lead,[lerp(-34,26,a),lerp(9,4.2,a),lerp(24,17,a)]),target:add3(lead,[lerp(4,12,a),2.4,0]),r:60}},
   u=>{const [X,,Z]=Pt;const a=easeIO(u);return{eye:[X+lerp(-70,-110,a),lerp(19,58,a),Z+lerp(-78,-30,a)],target:[X+lerp(0,10,a),lerp(30,16,a),Z+lerp(-4,24,a)],r:150}},
   u=>{const a=easeIO(u);return{eye:[Sea[0]+lerp(196,40,a),lerp(5,48,a),Sea[2]+lerp(-64,-190,a)],target:[Sea[0]+lerp(80,-5,a),lerp(15,12,a),Sea[2]],r:190}},
   u=>{const [X,,Z]=Pt;return{eye:[X+lerp(230,150,u),lerp(18,36,u),Z+lerp(170,118,u)],target:[X+lerp(10,0,u),lerp(22,26,u),Z+lerp(0,-6,u)],r:170}},
   u=>{const [X,,Z]=St;const a=easeIO(u);return{eye:[X+lerp(34,150,a),lerp(3.2,58,a),Z+lerp(40,150,a)],target:[X+lerp(0,-20,a),lerp(24,10,a),Z+lerp(0,-20,a)],r:lerp(80,200,a)}}];
  const setMoving=(i,u)=>{
    // factory: the drum travels on the crane to the low-loader and is set down
    const [X,,Z]=F;const a=ease((u-.15)/.75);const bx=X+lerp(-14,12,a);bridge.position=[bx,0,Z];bridge.dirty=true;hook.position=[bx,lerp(7.4,3.7,ease((u-.72)/.25)),Z+4];hook.dirty=true;
    // convoy
    const cx=Rd[0]-120+(i===1?u:0)*CONVOY_RUN;for(const c of convoy){const p=[cx+c.gap,8.3,Rd[2]-4.1];c.m.position=p;c.g.position=p;c.m.dirty=c.g.dirty=true}
    // terminal: trolleys run between quay and ship (loading, then discharge)
    cranes.forEach((c,n)=>{const ph=(i===2?u:i===4?1-u:.5)+n*.27;const zz=-8+(Math.sin(ph*Math.PI*2)*.5+.5)*44;const lift=Math.abs(Math.cos(ph*Math.PI*2));c.tr.position=[c.x,45.2,Pt[2]+zz];c.tr.scale=[1,1,1];c.tr.dirty=true;void lift});
    // the vessel at sea
    // site: the crane lowers the boiler pressure part onto its plinth
    const ly=lerp(34,1.25,i===5?ease((u-.06)/.8):0);siteLoad.position=[St[0],ly,St[2]];siteLoad.dirty=true;siteLine.position=[St[0]+1,ly+18.9,St[2]];siteLine.scale=[1,Math.max(.1,TIPY-.6-(ly+18.9)),1];siteLine.dirty=true};
  let lastI=-1;
  function camera(k){k=Math.max(0,Math.min(.9999,k));let i=0;while(i<5&&k>=bounds[i+1])i++;const u=(k-bounds[i])/(bounds[i+1]-bounds[i]);setMoving(i,u);const c=shots[i](u);
    if(i!==lastI)showSet(SETS[i]);near.visible=i===2||i===3||i===4;if(eng.theme.shadow)eng.theme.shadow.radius=c.r;lastI=i;
    // V1C·11: the film's close shots are focused like a lens would be — the subject sharp, the far and near edges soft
    const cf=eng.theme.cine;if(cf&&cf.shots){cf.tilt=[0,.45,.22,.45,.35,.3][i]||0;cf.tiltC=.47;cf.tiltW=.25}
    // V1C·9: a camera operator's hand — a slow drift of a few centimetres per ten metres, never a shake
    const T=(typeof performance!=='undefined'?performance.now():Date.now())/1000,d=Math.hypot(c.eye[0]-c.target[0],c.eye[1]-c.target[1],c.eye[2]-c.target[2]),a=d*.0032;
    return{eye:[c.eye[0]+Math.sin(T*.61)*a,c.eye[1]+Math.sin(T*.93+1.3)*a*.55,c.eye[2]+Math.cos(T*.74)*a],target:[c.target[0]+Math.sin(T*.47+.6)*a*.4,c.target[1],c.target[2]+Math.cos(T*.52)*a*.4]}}
  function overview(t){if(lastI!==-2){showSet('port');near.visible=true;lastI=-2}const [X,,Z]=Pt;const a=t*.05;return{eye:[X+Math.sin(a)*260,150,Z+120+Math.cos(a)*200],target:[X,10,Z-10]}}
  const update=t=>{for(const a of anims)a(t)};
  return{grp,chapters,cuts,update,camera,overview,loop:78,shot:()=>lastI}}

BM3D.cine={logistics,THEMES};
})();
