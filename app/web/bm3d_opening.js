/* BoilerMech 1C90 — the opening film, made new: BM3D.cine.opening(eng,{theme:'light'|'dark'}).
   One continuous shot, the way a logistics site tells its story while you scroll:
   1 Load   the overhead crane in the BoilerMech bay carries a packaged boiler along the hall and sets it on a
            low-loader (side view on a clean stage, a long lens);
   2 Road   the truck rolls out, the ground rises into a dark band and the words of the stage pass behind it;
   3 Route  the camera turns to look straight down while the road bends towards the port;
   4 Sea    the truck drives up the stern ramp onto an open-deck ship, which sails off with its wake;
   5 Twin   the scene becomes its digital twin (cobalt blueprint lines) and the camera flies into a corridor of light;
   6 Site   1C95: the corridor opens on the site, still in blueprint; it turns real from the low-loader outwards, and a
            mobile crane lifts the same boiler off it onto its plinth beside the boiler house;
   7 Handover  the hook lets go, the lorry leaves, the stack gives its first steam; then the site is a blueprint again
            and the corridor carries on to the workspace.
   Everything is a pure function of the film time T (seconds), so the film can be scrubbed back and forth. All the
   models are drawn here (no outside assets). Presentation only. */
(()=>{'use strict';
const B=window.BM3D;if(!B||!B.geo||!B.Builder)return;
const G=B.geo,V3=B.V3,M4=B.M4,BL=B.Builder;
const PI=Math.PI,TAU=PI*2,D2R=PI/180;
const sat=t=>t<0?0:t>1?1:t;
const sm=t=>{t=sat(t);return t*t*(3-2*t)};
const io=t=>{t=sat(t);return t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2};
const seg=(T,a,b)=>sat((T-a)/(b-a));
const lerp=(a,b,t)=>a+(b-a)*t;
const L3=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t];

/* ── the film: chapters (seconds) ─────────────────────────────────────────────────────────────────────────── */
const CH=[{id:'load',t0:0,t1:8},{id:'road',t0:8,t1:13.4},{id:'route',t0:13.4,t1:20.6},{id:'sea',t0:20.6,t1:27.4},{id:'twin',t0:27.4,t1:34.4},{id:'site',t0:34.4,t1:42.4},{id:'handover',t0:42.4,t1:49}];
const END=49;
const T_COR=34;                    // the first corridor: from here on it stays where it is

/* ── colours ──────────────────────────────────────────────────────────────────────────────────────────────── */
const PAL={
 light:{theme:{bg:'#eef1f5',fog:'#eef1f5',fogSun:'#eef1f5',hor:'#e4e9f1',fogNear:200,fogFar:900,sky:'#edf1f7',gnd:'#aab4c3',
   light:[-.42,.78,.46],lightC:'#fffaf2',lightK:.9,rim:0,rimC:'#ffffff',spec:.32,bloom:0,emisBoost:1,pbr:true,metal:.04,rough:.5,detail:0,panel:4,ao:.3,
   grade:{exposure:1.0,contrast:1.04,sat:1,lift:[0,0,0],gain:[1,1,1],knee:true},vignette:0,grain:0,
   shadow:{center:null,radius:30,size:2048,bias:.001,strength:.5},cine:{ca:0,flare:0,letter:0,rays:0,tilt:0,tiltC:.5,tiltW:.34}},
  bg:'#eef1f5',floor:'#d6dce5',band:'#141c2d',asphalt:'#1b2231',land:'#e2e6ed',apron:'#cdd3dc',quay:'#b9c1cd',mark:'#ffffff',edge:'#1d4fb8',
  cab:'#1d4fb8',cabLow:'#173f93',stripe:'#ffffff',chassis:'#2b3343',tank:'#c7ced8',tyre:'#1c212b',tyre2:'#262c37',rim:'#ccd3dd',hub:'#3a4252',glass:'#17253d',
  clad:'#e7ebf0',seam:'#c2c9d4',band2:'#1d4fb8',skid:'#2e3646',burner:'#1d4fb8',brand:'#1d4fb8',
  crane:'#e6eaf0',crane2:'#d2d9e3',trolley:'#2e3646',hook:'#eef1f5',rope:'#3a4252',col:'#d9dfe7',col2:'#c9d0db',wall:'#e2e7ee',
  trBeam:'#2e3646',trDeck:'#4a5466',hull:'#1b2c5a',boot:'#6b2a2a',sheer:'#f2f4f8',deck:'#8f9aab',sup:'#f1f3f7',sup2:'#d9dee6',funnel:'#2b3343',
  cont:['#1d4fb8','#f1f3f6','#5a6478','#182a5c','#9db1d8','#c7ced8','#3b6dd4','#2b3343','#e2e6ec'],
  foam:'#ffffff',sea:{deep:'#0a2f78',shallow:'#1d58c2',skyC:'#cddbf3',amp:.38,spec:.5,glitter:.1,micro:.36,microS:.5},
  twin:'#1d4fb8',type:'#dbe2ec',grid:'#1d4fb8',gridA:.11,route:'#1d4fb8',route2:'#5d8be6',
  headE:.25,indE:.2,markE:.25,tailE:.3,navE:.6,winE:0,lampE:.1},
 dark:{theme:{bg:'#0a1222',fog:'#0a1222',fogSun:'#0a1222',hor:'#16223b',fogNear:200,fogFar:900,sky:'#18233d',gnd:'#04070e',
   light:[-.45,.72,.5],lightC:'#dbe5ff',lightK:.92,rim:.32,rimC:'#7aa2ff',spec:.45,bloom:.5,emisBoost:2.2,pbr:true,metal:.05,rough:.5,detail:0,panel:4,ao:.32,
   grade:{exposure:1.06,contrast:1.05,sat:1,lift:[.004,.008,.016],gain:[1,1,1.02],knee:true},vignette:0,grain:0,
   shadow:{center:null,radius:30,size:2048,bias:.001,strength:.6},cine:{ca:0,flare:0,letter:0,rays:0,tilt:0,tiltC:.5,tiltW:.34}},
  bg:'#0a1222',floor:'#0b1323',band:'#04080f',asphalt:'#080d18',land:'#141d31',apron:'#18233b',quay:'#26344f',mark:'#c9d6f0',edge:'#7aa2ff',
  cab:'#2f62d9',cabLow:'#244fb3',stripe:'#e8eefb',chassis:'#202838',tank:'#aab4c4',tyre:'#141922',tyre2:'#1b212c',rim:'#b9c3d2',hub:'#2e3646',glass:'#0f1a2e',
  clad:'#dfe5ee',seam:'#b4bdcb',band2:'#2f62d9',skid:'#262e3d',burner:'#2f62d9',brand:'#2f62d9',
  crane:'#26344f',crane2:'#1f2b42',trolley:'#262e3d',hook:'#dfe5ee',rope:'#3a4252',col:'#1c2840',col2:'#17223a',wall:'#0f182b',
  trBeam:'#262e3d',trDeck:'#3a4456',hull:'#1b2c5a',boot:'#5a2626',sheer:'#dfe5ee',deck:'#59647a',sup:'#e3e8f0',sup2:'#b9c2d0',funnel:'#202838',
  cont:['#2f62d9','#dfe5ee','#4d5870','#203466','#8ea6d6','#b2bccb','#3b6fe6','#262e3d','#c9d0db'],
  foam:'#dfe8ff',sea:{deep:'#05112a',shallow:'#102a62',skyC:'#22396a',amp:.38,spec:.8,glitter:.22,micro:.36,microS:.5},
  twin:'#7aa2ff',type:'#2c4a8c',grid:'#7aa2ff',gridA:.16,route:'#7aa2ff',route2:'#b4caff',
  headE:1.3,indE:.8,markE:1.1,tailE:1.2,navE:1.6,winE:.55,lampE:1.0}};

/* ── building blocks ──────────────────────────────────────────────────────────────────────────────────────── */
const MAT={paint:{rough:.46,spec:.42},metal:{metal:.72,rough:.3,spec:.7},rubber:{rough:.92,spec:.06},glass:{rough:.05,spec:1.4,metal:.3},lamp:{rough:.35,spec:.5},cont:{rough:.55,spec:.3,corr:22}};
function kit(){return{paint:new BL(),metal:new BL(),rubber:new BL(),glass:new BL(),lamp:new BL()}}
function emit(eng,K,parent,extra){const out=[];for(const k in K){const b=K[k];if(!b||!b.n)continue;const m=eng.mesh(b.build(),Object.assign({type:'std'},MAT[k],extra&&extra[k]));parent.add(m);out.push(m)}return out}
const cylG=(r,len,o)=>G.cyl(o&&o.rt!=null?o.rt:r,r,len,(o&&o.seg)||28,{center:true,top:o&&o.top,bottom:o&&o.bottom});
function cylX(b,r,len,p,o){o=o||{};b.part(cylG(r,len,o),{x:p[0],y:p[1],z:p[2],rz:-PI/2,c:o.c,e:o.e})}
function cylZ(b,r,len,p,o){o=o||{};b.part(cylG(r,len,o),{x:p[0],y:p[1],z:p[2],rx:PI/2,c:o.c,e:o.e})}
function cylY(b,r,len,p,o){o=o||{};b.part(cylG(r,len,o),{x:p[0],y:p[1]+len/2,z:p[2],c:o.c,e:o.e})}
// a thin bar between two points (ropes, slings, bracing)
function bar(b,a,c,t,col){const d=V3.sub(c,a),l=V3.len(d)||1e-3,m=L3(a,c,.5);const ry=Math.atan2(-d[2],d[0]),h=Math.hypot(d[0],d[2]);const rz=-Math.atan2(h,d[1]);
  b.part(G.box(t,l,t),{x:m[0],y:m[1],z:m[2],ry,rz,c:col})}
function arcPts(cx,cz,r,a0,a1,n){const o=[];for(let i=0;i<=n;i++){const a=(a0+(a1-a0)*i/n)*D2R;o.push([cx+r*Math.cos(a),cz+r*Math.sin(a)])}return o}
// a rectangle-ish outline with rounded corners: corners [[x,z,r],...] in order
function rounded(corners,n){const o=[];const N=corners.length;for(let i=0;i<N;i++){const [x,z,r]=corners[i];if(!r){o.push([x,z]);continue}
  const p=corners[(i+N-1)%N],q=corners[(i+1)%N];const a=V3.norm([p[0]-x,0,p[1]-z]),c=V3.norm([q[0]-x,0,q[1]-z]);const p0=[x+a[0]*r,z+a[2]*r],p1=[x+c[0]*r,z+c[2]*r];
  for(let k=0;k<=(n||6);k++){const t=k/(n||6),u=1-t;o.push([u*u*p0[0]+2*u*t*x+t*t*p1[0],u*u*p0[1]+2*u*t*z+t*t*p1[1]])}}return o}
/* the colour that, after the scene's tone curve (bm3d.js grade(), knee mode), comes out as the page background —
   so whatever the fog swallows melts into the background instead of turning grey */
function gradeCh(c,G,i){c*=G.exposure||1;if(G.knee){const k=Math.max(c-.78,0);c=Math.min(c,.78)+k/(1+k/.22)}else c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
  c=Math.min(1,Math.max(0,c));c=(c-.5)*(G.contrast||1)+.5;const g=G.gain?G.gain[i]:1,l=G.lift?G.lift[i]:0;c=c*g+l*(1-c);return Math.min(1,Math.max(0,c))}
function preGrade(hex,G){const c=B.color(hex);return c.map((v,i)=>{let lo=0,hi=8;for(let n=0;n<40;n++){const m=(lo+hi)/2;if(gradeCh(m,G,i)<v)lo=m;else hi=m}return(lo+hi)/2})}
function canvasOf(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c}
const FONT='"Barlow","Segoe UI","Helvetica Neue",Arial,sans-serif';

/* ── the truck: a cab-over prime mover (origin under the rear tandem, +x forward) ────────────────────────── */
function axleKit(r,w,zs,P,rimOn){const K=kit();for(const z of zs){const outer=rimOn(z);
  cylZ(K.rubber,r,w,[0,0,z],{seg:30,c:P.tyre});cylZ(K.rubber,r*.92,w+.035,[0,0,z],{seg:30,c:P.tyre2});
  if(outer){cylZ(K.metal,r*.6,w+.05,[0,0,z],{seg:26,c:P.rim});cylZ(K.paint,r*.23,w+.09,[0,0,z],{seg:14,c:P.hub});
    for(let i=0;i<6;i++){const a=i/6*TAU;cylZ(K.paint,r*.065,w+.07,[Math.cos(a)*r*.41,Math.sin(a)*r*.41,z],{seg:8,c:P.hub})}}}return K}
function axles(eng,K,parent,list){const geos={};for(const k in K){if(K[k].n)geos[k]=K[k].build()}
  return list.map(([x,y])=>{const g=eng.group();g.position=[x,y,0];for(const k in geos)g.add(eng.mesh(geos[k],Object.assign({type:'std'},MAT[k])));parent.add(g);g.userData.r=y;return g})}
function tractor(eng,P){const g=eng.group(),K=kit(),{paint,metal,rubber,glass,lamp}=K;
  for(const z of [-.44,.44])paint.box(6.7,.28,.1,{x:1.85,y:.8,z,c:P.chassis});
  for(const x of [-1.25,.9,2.6,4.6])paint.box(.12,.2,.8,{x,y:.84,c:P.chassis});
  const prof=[[2.95,1.08],[5.2,1.08],[5.29,1.24],[5.32,1.96],[5.23,2.08],[5.13,3.02],[5.03,3.24],[4.8,3.6],[4.47,3.78],[3.12,3.78],[2.97,3.64]];
  paint.part(G.extrude(prof,2.5,{axis:'z'}),{z:-1.25,c:P.cab});
  paint.box(.32,.6,2.5,{x:5.26,y:.46,c:P.chassis});                                   // bumper
  paint.box(.06,.16,2.3,{x:5.42,y:.62,c:P.cabLow});
  for(const z of [-1.2,1.2])paint.box(.78,.5,.1,{x:4.56,y:.56,z,c:P.chassis});        // steps
  paint.box(.03,.6,1.6,{x:5.33,y:1.3,c:P.chassis});                                   // grille
  for(let i=0;i<4;i++)metal.box(.035,.045,1.5,{x:5.345,y:1.38+i*.14,c:P.rim});
  paint.box(.02,.1,2.36,{x:5.335,y:1.93,c:P.stripe});
  for(const z of [-1.262,1.262]){paint.box(2.26,.1,.02,{x:4.1,y:1.6,z,c:P.stripe});glass.box(.95,.72,.02,{x:4.62,y:2.25,z,c:P.glass,e:P.winE*.3});glass.box(.38,.48,.02,{x:3.58,y:2.5,z,c:P.glass})}
  glass.box(.04,.95,2.24,{x:5.18,y:2.55,rz:.104,center:true,c:P.glass,e:P.winE*.3});   // windscreen
  paint.box(.38,.08,2.42,{x:5.13,y:3.12,c:P.chassis});                                 // sun visor
  for(const z of [-1,1]){metal.box(.05,.05,.3,{x:5.14,y:2.84,z:z*1.38,c:P.chassis});paint.box(.1,.5,.2,{x:5.14,y:2.38,z:z*1.6,c:P.chassis})}
  for(const z of [-.95,.95])lamp.box(.05,.14,.36,{x:5.33,y:1.1,z,c:'#f4f6ff',e:P.headE});
  for(const z of [-1.17,1.17])lamp.box(.05,.1,.12,{x:5.33,y:1.12,z,c:'#ffb347',e:P.indE});
  for(const z of [-.9,-.45,0,.45,.9])lamp.box(.1,.06,.12,{x:4.62,y:3.78,z,c:'#ffc069',e:P.markE});
  cylX(metal,.33,1.5,[1.95,.78,1.0],{c:P.tank});for(const x of [1.45,2.45])cylX(paint,.336,.06,[x,.78,1.0],{c:P.chassis});
  paint.box(1.0,.5,.55,{x:1.95,y:.5,z:-1.0,c:P.chassis});
  cylY(metal,.085,2.7,[2.82,1.3,1.02],{c:P.rim});cylY(paint,.11,1.0,[2.82,2.5,1.02],{c:P.chassis});
  cylY(paint,.12,1.9,[2.86,1.95,-1.0],{c:P.cab});
  metal.box(1.3,.04,1.1,{x:2.1,y:1.12,c:P.tank});metal.box(.95,.16,1.0,{x:.15,y:1.12,c:P.chassis});
  for(const z of [-1.06,1.06]){paint.box(2.6,.05,.62,{x:0,y:1.17,z,c:P.chassis});rubber.box(.04,.6,.62,{x:-1.32,y:.57,z,c:P.tyre})}
  emit(eng,K,g);
  const front=axleKit(.53,.32,[-1.05,1.05],P,()=>true),rear=axleKit(.53,.3,[-1.18,-.86,.86,1.18],P,z=>Math.abs(z)>1);
  g.userData.wheels=[...axles(eng,front,g,[[3.95,.53]]),...axles(eng,rear,g,[[-.68,.53],[.68,.53]])];return g}
/* the low-loader (origin under the king pin, the trailer runs towards −x) */
function trailer(eng,P){const g=eng.group(),K=kit(),{paint,metal,lamp}=K;
  paint.box(3.2,.3,2.55,{x:-.25,y:1.32,c:P.trBeam});metal.box(3.2,.03,2.5,{x:-.25,y:1.62,c:P.trDeck});
  paint.part(G.extrude([[-1.85,1.62],[-2.75,.95],[-2.75,.55],[-1.85,1.32]],2.5,{axis:'z'}),{z:-1.25,c:P.trBeam});
  for(const z of [-1.18,1.18])paint.box(8.65,.4,.14,{x:-7.08,y:.55,z,c:P.trBeam});
  metal.box(8.65,.05,2.5,{x:-7.08,y:.9,c:P.trDeck});
  for(let x=-3.2;x>-11.2;x-=1.1)paint.box(.12,.04,2.62,{x,y:.92,c:P.trBeam});
  paint.part(G.extrude([[-11.4,.95],[-11.9,1.25],[-16.1,1.25],[-16.1,.8],[-11.4,.55]],2.5,{axis:'z'}),{z:-1.25,c:P.trBeam});
  metal.box(4.2,.03,2.5,{x:-14.0,y:1.25,c:P.trDeck});
  paint.box(.18,.32,2.5,{x:-16.05,y:.9,c:P.trBeam});
  for(const z of [-1.05,1.05])lamp.box(.04,.1,.25,{x:-16.12,y:.85,z,c:'#ff5a4d',e:P.tailE});
  for(let x=-3.5;x>-11;x-=2.5)for(const z of [-1.26,1.26])lamp.box(.12,.06,.03,{x,y:.68,z,c:'#ffb347',e:P.indE*.8});
  emit(eng,K,g);const ax=axleKit(.43,.26,[-1.02,-.72,.72,1.02],P,z=>Math.abs(z)>.9);
  g.userData.wheels=axles(eng,ax,g,[[-12.6,.43],[-13.95,.43],[-15.3,.43]]);return g}

/* ── the boiler: a packaged fire-tube boiler on its skid (origin under the middle of the skid) ────────────── */
const YC=1.75,RB=1.3;
function boiler(eng,P){const g=eng.group(),K=kit(),{paint,metal,glass,lamp}=K;
  for(const z of [-1.0,1.0])paint.box(7.6,.3,.16,{y:0,z,c:P.skid});
  for(const x of [-3.6,-1.8,0,1.8,3.6])paint.box(.16,.24,2.0,{x,y:.03,c:P.skid});
  for(const x of [-2.3,2.3])paint.box(.36,.7,2.3,{x,y:.3,c:P.skid});
  cylX(paint,RB,6.0,[0,YC,0],{seg:64,c:P.clad});
  for(const x of [-3,3])paint.part(G.sphere(RB,48,24),{x,y:YC,sx:.34,c:P.clad});
  for(const x of [-2.25,-1.25,-.25,.75,1.75])cylX(metal,RB+.012,.035,[x,YC,0],{seg:64,c:P.seam});
  cylX(paint,RB+.016,.42,[2.45,YC,0],{seg:64,c:P.band2});
  // burner on the front head
  cylX(paint,.62,.55,[3.6,YC,0],{seg:36,c:P.burner});paint.box(.6,1.0,1.0,{x:4.08,y:YC-.5,c:P.burner});
  cylZ(paint,.26,.6,[4.1,YC+.72,0],{seg:20,c:P.skid});cylX(metal,.07,1.1,[4.2,YC-.85,.45],{c:P.rim});
  for(const z of [-.72,.72])cylY(glass,.035,.8,[3.32,YC-.3,z],{seg:10,c:'#9fb6d8'});
  // fittings on top
  const top=YC+RB;cylY(metal,.13,.5,[.9,top-.05,0],{c:P.rim});cylY(paint,.24,.07,[.9,top+.45,0],{c:P.skid});
  paint.part(G.ring(.18,.26,24),{x:.9,y:top+.75,c:P.skid});cylY(metal,.03,.25,[.9,top+.5,0],{c:P.rim});
  for(const x of [1.65,2.05])cylY(metal,.08,.5,[x,top-.05,.25],{c:P.rim});
  cylY(paint,.34,.12,[-.7,top-.08,0],{c:P.clad});cylY(metal,.36,.05,[-.7,top+.04,0],{c:P.seam});
  for(const x of [-2.55,2.55])for(const z of [-.55,.55])paint.box(.06,.34,.28,{x,y:top-.1,z,c:P.skid});
  cylY(paint,.46,.7,[-2.55,top-.12,0],{c:P.skid});cylY(metal,.58,.06,[-2.55,top+.55,0],{c:P.rim});
  // pipework and the control panel on the near side
  cylX(metal,.06,4.8,[.2,.95,1.25],{c:P.rim});cylY(metal,.06,.6,[2.6,.95,1.2],{c:P.rim});
  cylX(paint,.18,.55,[-1.8,.55,1.12],{c:P.burner});paint.box(.7,.9,.22,{x:2.75,y:.3,z:1.28,c:P.skid});
  lamp.box(.08,.08,.02,{x:2.6,y:1.05,z:1.4,c:'#4cc38a',e:.9});lamp.box(.08,.08,.02,{x:2.85,y:1.05,z:1.4,c:'#7aa2ff',e:.7});
  emit(eng,K,g);
  // the name on the cladding (lit like the cladding around it)
  const cv=canvasOf(2048,512);const deco=eng.mesh(cylPatch(RB+.02,-2.15,1.95,-.26,.4,40,10),{type:'decal',tex:cv,mip:true,blend:'alpha',color:'#ffffff',depthWrite:false});
  deco.position=[0,YC,0];deco.userData.draw=()=>{const x=cv.getContext('2d');x.clearRect(0,0,2048,512);x.fillStyle=P.brand;x.textBaseline='middle';x.font=`700 250px ${FONT}`;
    if('letterSpacing' in x)x.letterSpacing='18px';x.fillText('BOILERMECH',40,238);x.font=`600 92px ${FONT}`;if('letterSpacing' in x)x.letterSpacing='4px';x.globalAlpha=.78;x.fillText('Packaged steam boiler',48,430);x.globalAlpha=1;deco.mat.texDirty=true};
  deco.userData.draw();g.add(deco);g.userData.deco=deco;return g}
function cylPatch(R,x0,x1,a0,a1,nx,na){const P=[],N=[],U=[],I=[];for(let j=0;j<=na;j++){const a=a0+(a1-a0)*j/na,s=Math.sin(a),c=Math.cos(a);
    for(let i=0;i<=nx;i++){P.push(x0+(x1-x0)*i/nx,R*s,R*c);N.push(0,s,c);U.push(i/nx,1-j/na)}}
  for(let j=0;j<na;j++)for(let i=0;i<nx;i++){const a=j*(nx+1)+i,b=a+nx+1;I.push(a,a+1,b,a+1,b+1,b)}return G.raw(P,N,I,{uv:new Float32Array(U)})}

/* ── the yard: the BoilerMech hall behind, and a gantry crane whose girder reaches out over the loading bay ───── */
const LANE=-2.5,GY=12,DRUM=GY-1.0,GX0=-46,GX1=6;   // the girder: underside, ends; the hoist hangs under it
function yard(eng,P,root){const K=kit(),{paint,lamp}=K;const zW=-19;
  for(let x=-52;x<=30;x+=10.5){paint.box(.55,13,.45,{x,y:0,z:zW,c:P.col});lamp.box(.7,.18,.2,{x,y:10.6,z:zW+.34,c:'#eef3ff',e:P.lampE})}
  emit(eng,K,root)}
/* the hook block with its spreader beam and slings, as it hangs over the boiler (its lugs are 7 m below the block) */
function hookBlock(eng,P,hang){const block=eng.group();hang.add(block);const KB=kit();
  KB.paint.box(.62,.95,.5,{y:-.95,c:P.hook});cylZ(KB.metal,.26,.56,[0,-.35,0],{c:P.rope});KB.paint.box(.16,.42,.16,{y:-1.32,c:P.skid});
  KB.paint.box(5.6,.32,.24,{y:-2.51,c:P.band2});for(const s of [-1,1]){bar(KB.metal,[0,-1.3,0],[s*2.6,-2.2,0],.05,P.rope);for(const z of [-.55,.55])bar(KB.metal,[s*2.6,-2.51,z*.4],[s*2.55,-3.71,z],.04,P.rope)}
  emit(eng,KB,block);return block}
function crane(eng,P,root){const K=kit(),{paint,metal,glass,lamp}=K;const L=GX1-GX0,cx=(GX0+GX1)/2;
  paint.box(L,1.6,1.4,{x:cx,y:GY,z:LANE,c:P.crane});paint.box(L,.1,1.7,{x:cx,y:GY+1.6,z:LANE,c:P.crane2});paint.box(L,.1,1.7,{x:cx,y:GY-.1,z:LANE,c:P.crane2});paint.box(L,.3,.03,{x:cx,y:GY+.62,z:LANE+.71,c:P.band2});
  for(let x=GX0+1;x<GX1;x+=2.6)for(const s of [-1,1])paint.box(.07,1.4,.03,{x,y:GY+.1,z:LANE+s*.71,c:P.crane2});
  metal.box(L,.05,.05,{x:cx,y:GY+2.55,z:LANE+.78,c:P.rope});for(let x=GX0+.5;x<=GX1;x+=2.6)metal.box(.05,.95,.05,{x,y:GY+1.7,z:LANE+.78,c:P.rope});
  paint.box(.5,1.6,1.5,{x:GX1-.25,y:GY,z:LANE,c:P.crane2});lamp.box(.3,.2,.3,{x:GX1-.3,y:GY+1.7,z:LANE,c:'#ffb347',e:P.indE});
  for(const x of [GX0+4,GX0+18]){for(const s of [-1,1])bar(paint,[x,.95,LANE+s*7.2],[x,GY,LANE+s*.5],.62,P.crane);paint.box(1.0,.8,15.6,{x,y:.15,z:LANE,c:P.crane2});
    for(const s of [-1,1])paint.box(1.8,.62,1.1,{x,y:0,z:LANE+s*7.3,c:P.trolley});metal.box(.22,.06,60,{x,y:0,z:LANE,c:P.rope})}
  paint.box(2.4,2.2,2.0,{x:GX0+18+1.9,y:GY-2.5,z:LANE+1.4,c:P.sup});glass.box(.02,1.1,1.6,{x:GX0+18+3.11,y:GY-1.5,z:LANE+1.4,c:P.glass,e:P.winE});
  emit(eng,K,root);
  // the hoist runs along the underside of the girder; its ropes, hook block, spreader beam and slings hang from it
  const hoist=eng.group();root.add(hoist);const KH=kit();
  KH.paint.box(2.4,.9,1.6,{y:-.95,c:P.trolley});cylX(KH.metal,.34,1.9,[0,-.5,0],{c:P.rope});KH.paint.box(.8,.5,.5,{x:1.45,y:-.8,z:.35,c:P.trolley});
  for(const x of [-.9,.9])KH.metal.box(.35,.1,1.9,{x,y:-.06,c:P.rope});KH.lamp.box(.25,.1,.25,{x:-1.0,y:-1.0,z:.7,c:'#ffb347',e:P.indE});
  emit(eng,KH,hoist);
  const hang=eng.group();root.add(hang);const ropeG=G.cyl(.028,.028,1,6,{center:false});const ropes=[];
  for(const [dx,dz] of [[-.22,-.28],[.22,-.28],[-.22,.28],[.22,.28]]){const r=eng.mesh(ropeG,Object.assign({type:'std',color:P.rope},MAT.metal));r.position=[dx,0,dz];r.userData.dx=dx;r.userData.dz=dz;hang.add(r);ropes.push(r)}
  const block=hookBlock(eng,P,hang);
  return{hoist,hang,ropes,block}}

/* ── the ship: an open-deck vessel with the bridge forward and a stern ramp (origin: stern, waterline) ─────── */
const SHIP_L=92,SHIP_B=10.5,DECK=3.2;
function hullOutline(){const half=x=>x<1.2?SHIP_B-1.2+Math.sqrt(Math.max(0,1.44-(1.2-x)*(1.2-x))):x<60?SHIP_B:SHIP_B*Math.pow(Math.max(0,1-Math.pow((x-60)/32,2.2)),.62);
  const xs=[0,.15,.4,.75,1.2];for(let x=3;x<60;x+=3)xs.push(x);for(let x=60;x<92;x+=1.6)xs.push(x);xs.push(92);
  const a=xs.map(x=>[x,-half(x)]),b=xs.slice(0,-1).reverse().map(x=>[x,half(x)]);return a.concat(b)}
function ship(eng,P){const g=eng.group(),K=kit(),{paint,metal,glass,lamp}=K;const out=hullOutline();
  const grow=(k,dy)=>out.map(([x,z])=>[46+(x-46)*k,z*k]);
  paint.part(G.extrude(out,DECK+4,{axis:'y',top:false,bottom:false}),{y:-4,c:P.hull});
  paint.part(G.extrude(grow(1.004),.9,{axis:'y',top:false,bottom:false}),{y:-.55,c:P.boot});
  paint.part(G.extrude(grow(1.004),.3,{axis:'y',top:false,bottom:false}),{y:DECK-.5,c:P.sheer});
  paint.part(G.extrude(out,.04,{axis:'y',bottom:false,sides:false}),{y:DECK-.04,c:P.deck});
  // bulwark round the deck (open at the stern for the ramp), a white rail on top
  for(let i=0;i<out.length-1;i++){const a=out[i],c=out[i+1];if(a[0]<1.3&&c[0]<1.3&&Math.sign(a[1])!==Math.sign(c[1]))continue;if(a[0]<.05&&c[0]<.05)continue;
    const dx=c[0]-a[0],dz=c[1]-a[1],l=Math.hypot(dx,dz);if(l<.01)continue;const ry=Math.atan2(-dz,dx),mx=(a[0]+c[0])/2,mz=(a[1]+c[1])/2;
    paint.part(G.box(l+.06,1.05,.2),{x:mx,y:DECK+.52,z:mz,ry,c:P.hull});paint.part(G.box(l+.08,.07,.3),{x:mx,y:DECK+1.08,z:mz,ry,c:P.sheer})}
  // walkway lines on the deck
  for(const z of [-9.2,9.2])paint.box(56,.012,.22,{x:32,y:DECK,z,c:P.sup2});for(const z of [-5.2,5.2])paint.box(52,.012,.12,{x:36,y:DECK,z,c:P.sup2});
  // superstructure (forward)
  paint.box(16,2.8,17.2,{x:72,y:DECK,c:P.sup});paint.box(13,2.8,15.4,{x:72.5,y:DECK+2.8,c:P.sup});paint.box(9.5,2.6,13,{x:73,y:DECK+5.6,c:P.sup});
  paint.box(3.2,.3,21,{x:76,y:DECK+5.6,c:P.sup});glass.box(9.62,1.0,13.12,{x:73,y:DECK+6.6,c:P.glass,e:P.winE});
  paint.box(9.9,.2,13.4,{x:73,y:DECK+8.2,c:P.sup2});
  for(const [x0,x1,y,z] of [[65,79,DECK+1.1,8.61],[66.5,78,DECK+3.9,7.71]])for(let x=x0;x<=x1;x+=1.75)for(const s of [-1,1])glass.box(.8,.55,.02,{x,y,z:s*z,c:P.glass,e:P.winE});
  for(let z=-6.5;z<=6.5;z+=1.6)glass.box(.02,.55,.8,{x:63.99,y:DECK+1.1,z,c:P.glass,e:P.winE});
  for(const z of [-5.2,5.2]){paint.box(1.8,3.6,1.8,{x:66,y:DECK+5.6,z,c:P.sup});paint.box(1.95,.5,1.95,{x:66,y:DECK+9.2,z,c:P.funnel})}
  paint.box(.6,4.6,.6,{x:74.5,y:DECK+8.4,c:P.sup});paint.box(.25,.25,6,{x:74.5,y:DECK+11.6,c:P.sup});
  paint.box(3.8,1.1,1.7,{x:69,y:DECK+2.8,z:-8.0,c:P.sup2});
  for(const [x,z] of [[86,-2.5],[86,2.5],[83,0]])paint.box(1.6,.9,1.4,{x,y:DECK,z,c:P.funnel});
  for(const [x,z] of [[6,8.9],[20,9.2],[40,9.2],[58,9.2],[84,5.2]])for(const s of [-1,1])cylY(metal,.25,.6,[x,DECK,s*z],{seg:12,c:P.funnel});
  lamp.box(.5,.3,.3,{x:76,y:DECK+5.95,z:10.4,c:'#47d18c',e:P.navE});lamp.box(.5,.3,.3,{x:76,y:DECK+5.95,z:-10.4,c:'#ff5a4d',e:P.navE});
  lamp.box(.3,.3,.3,{x:74.5,y:DECK+13.1,c:'#ffffff',e:P.navE});lamp.box(.3,.3,.3,{x:.4,y:DECK+1.4,z:0,c:'#ffffff',e:P.navE*.7});
  for(const z of [-4,0,4])lamp.box(.6,.25,.2,{x:63.9,y:DECK+2.55,z,c:'#fff1d6',e:P.lampE*.8});
  emit(eng,K,g);
  // deck cargo: containers along both sides, the lane in the middle kept for the truck
  const C=new BL();let k=0;const pick=i=>P.cont[(i*7+3)%P.cont.length];
  for(let bay=0;bay<7;bay++){const x=14+bay*6.41+3.03;for(const z of [-8.7,-6.2,6.2,8.7]){const tiers=((bay*5+Math.abs(z|0)*3)%7)<2?1:2;if(bay===6&&Math.abs(z)<7)continue;
      for(let t=0;t<tiers;t++){C.box(6.06,2.59,2.44,{x,y:DECK+t*2.6,z,c:pick(k++)})}}}
  const cm=eng.mesh(C.build(),Object.assign({type:'std'},MAT.cont));g.add(cm);
  // the radar turns
  const RK=new BL();RK.box(3.6,.18,.4,{y:0,c:P.sup2});const radar=eng.mesh(RK.build(),Object.assign({type:'std'},MAT.paint));radar.position=[74.5,DECK+12.95,0];g.add(radar);
  // the stern ramp (pivot on the deck edge at the stern)
  const ramp=eng.group();ramp.position=[0,DECK,0];g.add(ramp);const RP=kit();RP.metal.box(12,.32,9,{x:-6,y:-.32,c:P.trDeck});
  for(let x=-11;x<0;x+=1.1)RP.paint.box(.12,.03,8.6,{x,y:0,c:P.sup2});for(const z of [-4.45,4.45])RP.paint.box(12,.35,.12,{x:-6,y:0,z,c:P.funnel});
  emit(eng,RP,ramp);
  g.userData={radar,ramp};return g}
/* the wake: soft foam that rides with the ship and drifts back at its cruising speed, so it stays on the water */
const V_SHIP=9.5;
function wake(eng,P){const L=[];const rnd=(()=>{let s=7;return()=>(s=(s*16807)%2147483647)/2147483647})();
  const half=x=>x<60?SHIP_B:SHIP_B*Math.pow(Math.max(0,1-Math.pow((x-60)/32,2.2)),.62);
  for(let i=0;i<620;i++){const z=(rnd()-.5)*12,c=1-Math.abs(z)/6;L.push({pos:[-.3,.45,z],vel:[-V_SHIP*(.95+rnd()*.06),0,z*.09+(rnd()-.5)*.5],size:.7+rnd()*.9,grow:2.6+rnd()*3.2*(.6+c),seed:rnd(),life:5.2+rnd()*2.6,color:P.foam,alpha:.42+.3*c})}
  for(let i=0;i<460;i++){const s=i%2?1:-1,x=72+rnd()*18;L.push({pos:[x,.45,s*(half(x)+.2)],vel:[-V_SHIP*(.99+rnd()*.02),0,s*V_SHIP*.33*(.85+rnd()*.3)],size:.45+rnd()*.6,grow:1.6+rnd()*1.4,seed:rnd(),life:3.6+rnd()*2.4,color:P.foam,alpha:.55})}
  for(let i=0;i<220;i++){const s=i%2?1:-1,x=6+rnd()*64;L.push({pos:[x,.45,s*(SHIP_B+.25)],vel:[-V_SHIP,0,s*(.3+rnd()*.6)],size:.35+rnd()*.5,grow:1.2,seed:rnd(),life:1.4+rnd()*1.2,color:P.foam,alpha:.4})}
  return eng.mesh(G.sprites(L),{type:'sprite',blend:'alpha',soft:1.25,core:.15,opacity:0,depthWrite:false})}

/* ── the road to the port (world coordinates; north is −z) ─────────────────────────────────────────────────── */
const CX=132,CZ=-30,RC=30;         // the left turn: centre and radius of the road's middle line
const XN=CX+RC;                    // the road north (middle line x)
const ZP1=-107,ZQ=-125.5;          // the apron's edge (the road ends there), the quay edge
const SX=XN-2.5,SZ=ZQ-1.5;         // the ship's middle line and its stern (berthed)
function roadWorld(eng,P,root){const o={};
  // the ground slab: dark faces on the land side (the band that rises in the second chapter), concrete at the quay. The
  // factory floor also reaches towards the camera (a phone's tall view sees that far down in the first shot); once the
  // ground starts to rise that near part darkens into the band and gives way to a band face at the road's edge, so
  // the band runs unbroken across the whole width.
  const quad=(a,c)=>G.raw([a[0],0,a[1],c[0],0,c[1],c[0],-40,c[1],a[0],-40,a[1]],null,[0,2,1,0,3,2]);
  const faces=list=>{const b=new BL();for(const [a,c] of list)b.add(quad(a,c),null,'#ffffff');const m=eng.mesh(b.build(),{type:'unlit',color:P.band,cull:false});root.add(m);return m};
  o.band=faces([[[16,12],[330,12]],[[330,12],[330,ZQ]],[[-80,ZQ],[-80,12]]]);
  o.bandNear=faces([[[-80,12],[-80,400]],[[-80,400],[16,400]],[[16,400],[16,12]]]);
  o.bandCut=faces([[[-80,12],[16,12]]]);o.bandCut.visible=false;
  const quayK=kit();quayK.paint.box(330+80,6,.6,{x:(330-80)/2,y:-6,z:ZQ+.3,c:P.quay});for(let x=20;x<330;x+=10)quayK.rubber.box(.8,1.5,.35,{x,y:-2.2,z:ZQ-.1,c:P.tyre});emit(eng,quayK,root);
  const top=new BL();top.add(G.extrude([[16,12],[330,12],[330,ZQ],[16,ZQ]],.001,{axis:'y',sides:false,bottom:false}),null,P.asphalt);
  root.add(eng.mesh(top.build(),{type:'std',rough:.86,spec:.12}));
  const fl=new BL();fl.add(G.extrude([[-80,12],[16,12],[16,ZQ],[-80,ZQ]],.004,{axis:'y',sides:false,bottom:false}),null,P.floor);root.add(eng.mesh(fl.build(),{type:'std',rough:.7,spec:.18}));
  const fn=new BL();fn.add(G.extrude([[-80,400],[16,400],[16,12],[-80,12]],.004,{axis:'y',sides:false,bottom:false}),null,'#ffffff');
  o.floorNear=eng.mesh(fn.build(),{type:'std',color:P.floor,rough:.7,spec:.18});root.add(o.floorNear);
  // the land: raised blocks with rounded corners (the road is everything between them)
  const LK=new BL(),H=.15;const blk=(pts,col)=>LK.add(G.extrude(pts,H,{axis:'y'}),null,col||P.land);
  blk([[16,5],[CX,5],...arcPts(CX,CZ,RC+5,90,0,18).slice(1),[XN+5,ZP1],[330,ZP1],[330,12],[16,12]]);
  blk([[16,-5],[CX,-5],...arcPts(CX,CZ,RC-5,90,0,14).slice(1),[XN-5,ZP1],[16,ZP1]]);
  blk([[16,ZQ],[330,ZQ],[330,ZP1],[16,ZP1]],P.apron);
  root.add(eng.mesh(LK.build(),{type:'std',rough:.8,spec:.16}));
  // paint on the road
  const M=new BL(),Y=.012;const dash=(pts,len,gap,w)=>{const Lp=B.pathLengths(pts),tot=Lp[Lp.length-1];for(let s=2;s<tot-len;s+=len+gap){const a=B.pointAt(pts,Lp,s).p,c=B.pointAt(pts,Lp,s+len).p;M.add(G.ribbon([a,c],w),null,P.mark)}};
  const line=(pts,w)=>M.add(G.ribbon(pts,w),null,P.mark);
  const p3=(a)=>a.map(([x,z])=>[x,Y,z]);
  const mid=p3([[17,0],[CX,0],...arcPts(CX,CZ,RC,90,0,24).slice(1),[XN,ZP1+9]]);dash(mid,3,5,.15);
  for(const s of [-1,1]){const r=RC+s*4.55;line(p3([[17,s*4.55],[CX,s*4.55],...arcPts(CX,CZ,r,90,0,24).slice(1),[XN+s*4.55,ZP1+.3]]),.15)}
  for(let x=XN-4.2;x<=XN+4.2;x+=1.05)M.add(G.ribbon(p3([[x,ZP1+3.2],[x,ZP1+6.6]]),.5),null,P.mark);
  line(p3([[XN-4.6,ZP1+1.4],[XN+4.6,ZP1+1.4]]),.35);
  // the apron: bays, the way to the ramp
  const AY=H+.01;const ap=(pts,w,c)=>M.add(G.ribbon(pts.map(([x,z])=>[x,AY,z]),w),null,c||P.mark);
  for(let s=ZP1-2;s>ZQ+4;s-=4.5)ap([[SX,s],[SX,s-2.4]],.3,P.edge);
  for(const x0 of [SX-112,SX-90,SX+16,SX+38])for(const [a,b] of [[[x0,ZP1-3],[x0+20,ZP1-3]],[[x0,ZQ+3],[x0+20,ZQ+3]],[[x0,ZP1-3],[x0,ZQ+3]],[[x0+20,ZP1-3],[x0+20,ZQ+3]]])ap([a,b],.14);
  ap([[17,ZQ+.6],[329,ZQ+.6]],.35,P.edge);
  root.add(eng.mesh(M.build(),{type:'std',rough:.7,spec:.2}));
  // things on the land: street lights (behind the truck in the side view), the port gate, stacks on the apron, bollards
  const T=kit();
  for(let x=24;x<CX;x+=26){cylY(T.metal,.09,8,[x,H,-7.5],{seg:8,c:P.rim});T.paint.box(.12,.12,2.2,{x,y:H+7.85,z:-6.5,c:P.rim});T.lamp.box(.5,.12,.3,{x,y:H+7.75,z:-5.5,c:'#f4f6ff',e:P.lampE})}
  for(let z=-40;z>ZP1+8;z-=24){cylY(T.metal,.09,8,[XN+7.5,H,z],{seg:8,c:P.rim});T.paint.box(2.2,.12,.12,{x:XN+6.5,y:H+7.85,z,c:P.rim});T.lamp.box(.3,.12,.5,{x:XN+5.5,y:H+7.75,z,c:'#f4f6ff',e:P.lampE})}
  for(const x of [XN-8,XN+8]){T.paint.box(2.4,2.6,2.4,{x,y:H,z:ZP1+3,c:P.sup});T.paint.box(2.8,.2,2.8,{x,y:H+2.6,z:ZP1+3,c:P.band2})}
  for(const s of [-1,1]){T.paint.box(.32,1.1,.32,{x:XN+s*5.6,y:H,z:ZP1+1.4,c:P.funnel});T.paint.box(.12,4.2,.12,{x:XN+s*5.6,y:H+1.1,z:ZP1+1.4,c:P.stripe})}
  const CK=new BL();let ci=0;for(const x0 of [SX-112,SX-90,SX+16,SX+38])for(let r=0;r<2;r++)for(let c=0;c<3;c++){const tiers=1+((ci*3+r)%3);for(let t=0;t<tiers;t++)CK.box(6.06,2.59,2.44,{x:x0+3.4+c*6.6,y:H+t*2.6,z:ZP1-6-r*2.9,c:P.cont[(ci*5+t)%P.cont.length]});ci++}
  root.add(eng.mesh(CK.build(),Object.assign({type:'std'},MAT.cont)));
  for(let x=20;x<330;x+=12){cylY(T.metal,.2,.55,[x,H,ZQ+.7],{seg:10,c:P.funnel});cylY(T.metal,.28,.08,[x,H+.55,ZQ+.7],{seg:10,c:P.funnel})}
  emit(eng,T,root);
  // a faint survey grid on the land, seen only from above
  const gl=[];const grid=(x0,x1,z0,z1)=>{for(let x=Math.ceil(x0/10)*10;x<=x1;x+=10)gl.push([[x,H+.02,z0],[x,H+.02,z1]]);for(let z=Math.ceil(z0/10)*10;z<=z1;z+=10)gl.push([[x0,H+.02,z],[x1,H+.02,z]])};
  grid(20,XN-12,ZP1+3,-9);grid(XN+12,326,ZP1+3,8);
  o.grid=eng.mesh(G.lines(gl),{type:'unlit',color:P.grid,blend:'alpha',opacity:0,depthWrite:false});root.add(o.grid);
  // the big word behind the truck in the second chapter
  o.word=wordPlane(eng,P,'Lorry quotes',10,[76,H,-40]);root.add(o.word);
  return o}
function wordPlane(eng,P,text,h,pos){const W=4096,Hc=512,cv=canvasOf(W,Hc);const draw=()=>{const x=cv.getContext('2d');x.clearRect(0,0,W,Hc);x.font=`700 430px ${FONT}`;x.textBaseline='alphabetic';
    if('letterSpacing' in x)x.letterSpacing='-6px';const w=x.measureText(text).width;const x0=(W-w)/2;
    if(P===PAL.dark){x.strokeStyle=P.type;x.lineWidth=5;x.strokeText(text,x0,420)}else{x.fillStyle=P.type;x.fillText(text,x0,420)}m.mat.texDirty=true};
  const m=eng.mesh(G.plane(h*W/Hc,h,1,1),{type:'tex',tex:cv,mip:true,blend:'premul',color:'#ffffff',depthWrite:false,opacity:0});m.rotation=[PI/2,0,0];m.position=[pos[0],pos[1]+h/2-h*.04,pos[2]];
  m.userData.draw=draw;draw();return m}
/* ══ 1C95 · the site: where the boiler goes (its own coordinates: the middle of the lifting area is 0,0; north is −z) ══ */
const OX=SX,OZ=-740;                                  // where it lies in the world: across the water, north of the port
const KX=-7,KZ=-5.5,LR=17.5,TIP=25;                   // the mobile crane: its slewing centre, working radius, height of the boom's head
const PLX=KX+LR,PLZ=KZ,PLH=.62;                       // the boiler's plinth, a quarter turn from where the lorry stops
const LAY=KZ+LR;                                      // the line the lorry stops on
const STACK=[31,-24,36];                              // the chimney: x, z, height
const BOOM0=[-1.4,3.1],BOOM_L=Math.hypot(LR-BOOM0[0],TIP-BOOM0[1]),BOOM_A=Math.atan2(TIP-BOOM0[1],LR-BOOM0[0]);
function siteWorld(eng,P,root){const g=eng.group();g.position=[OX,0,OZ];root.add(g);const H=.15;
  // the ground: a slab in the water with a quay, the lifting area, the lorry's way in and out
  const Gd=new BL();const slab=[[-420,150],[420,150],[420,-420],[-420,-420]];
  Gd.add(G.extrude(slab,.004,{axis:'y',sides:false,bottom:false}),null,P.floor);g.add(eng.mesh(Gd.build(),{type:'std',rough:.7,spec:.18}));
  const Q=kit();Q.paint.box(840,6,.6,{y:-6,z:149.7,c:P.quay});for(let x=-410;x<=410;x+=10)Q.rubber.box(.8,1.5,.35,{x,y:-2.2,z:150.1,c:P.tyre});
  const Pd=new BL();Pd.add(G.extrude(rounded([[-22,LAY-5.6,2],[27,LAY-5.6,2],[27,-13,2],[-22,-13,2]],6),.03,{axis:'y'}),null,P.apron);
  Pd.add(G.ribbon([[-240,.012,LAY],[240,.012,LAY]],9.4),null,P.asphalt);g.add(eng.mesh(Pd.build(),{type:'std',rough:.84,spec:.14}));
  const M=new BL();for(const s of [-1,1])M.add(G.ribbon([[-240,.024,LAY+s*4.3],[240,.024,LAY+s*4.3]],.14),null,P.mark);
  for(let x=-236;x<236;x+=8)if(x<-24||x>18)M.add(G.ribbon([[x,.024,LAY],[x+3,.024,LAY]],.14),null,P.mark);
  M.add(G.ribbon([[-17,.024,LAY-3.4],[9,.024,LAY-3.4]],.2),null,P.edge);M.add(G.ribbon([[-17,.024,LAY+3.4],[9,.024,LAY+3.4]],.2),null,P.edge);
  const ringPts=arcPts(KX,KZ,LR,0,360,96).map(([x,z])=>[x,.045,z]);const Lr=B.pathLengths(ringPts);   // the crane's working radius, dashed on the ground
  for(let s=0;s<Lr[Lr.length-1]-1.4;s+=2.6){const a=B.pointAt(ringPts,Lr,s).p,c=B.pointAt(ringPts,Lr,s+1.4).p;if(Math.abs(a[2]-LAY)>5)M.add(G.ribbon([a,c],.14),null,P.edge)}
  g.add(eng.mesh(M.build(),{type:'std',rough:.7,spec:.2}));
  // the plinth, its anchor plates and the pipe stubs that wait for the boiler
  Q.paint.box(9.6,PLH-.08,4.2,{x:PLX,y:0,z:PLZ,c:P.quay});Q.paint.box(9.2,.08,3.8,{x:PLX,y:PLH-.08,z:PLZ,c:P.sup2});
  for(const x of [-3.4,-1.2,1.2,3.4])for(const z of [-1.55,1.55])Q.metal.box(.5,.05,.34,{x:PLX+x,y:PLH,z:PLZ+z,c:P.trolley});
  // the boiler house behind: clad walls on a steel frame, a high louvre band, a roller door, a roof with vents
  const hx=22.5,hz=-26,hw=34,hd=20,hh=15;
  Q.paint.box(hw,hh,hd,{x:hx,y:0,z:hz,c:P.sup});Q.paint.box(hw+.5,.6,hd+.5,{x:hx,y:hh,z:hz,c:P.sup2});Q.paint.box(hw+.06,1.5,hd+.06,{x:hx,y:hh-2.3,z:hz,c:P.band2});
  Q.paint.box(hw+.08,.9,hd+.08,{x:hx,y:0,z:hz,c:P.quay});
  for(let x=hx-hw/2+2;x<hx+hw/2;x+=2)Q.paint.box(.07,hh-3.4,.05,{x,y:.95,z:hz+hd/2+.02,c:P.sup2});
  for(let z=hz-hd/2+2;z<hz+hd/2;z+=2)Q.paint.box(.05,hh-3.4,.07,{x:hx-hw/2-.02,y:.95,z,c:P.sup2});
  for(const x of [hx-hw/2,hx-hw/6,hx+hw/6,hx+hw/2])Q.paint.box(.5,hh,.5,{x,y:0,z:hz+hd/2+.1,c:P.crane2});
  for(let i=0;i<4;i++)Q.metal.box(hw-3,.09,.14,{x:hx,y:hh-5.4+i*.42,z:hz+hd/2+.08,c:P.trolley});
  Q.paint.box(7.2,7.6,.12,{x:PLX+.4,y:.1,z:hz+hd/2+.1,c:P.trolley});for(let i=0;i<11;i++)Q.paint.box(6.6,.04,.05,{x:PLX+.4,y:.7+i*.62,z:hz+hd/2+.18,c:P.rope});
  for(let x=hx+8;x<hx+18;x+=3.2)Q.glass.box(2.1,1.5,.05,{x,y:3.4,z:hz+hd/2+.06,c:P.glass,e:P.winE});
  for(const x of [hx-12,hx-2,hx+8]){cylY(Q.paint,.95,1.3,[x,hh+.6,hz-2],{seg:22,c:P.sup2});cylY(Q.paint,1.25,.18,[x,hh+1.9,hz-2],{seg:22,c:P.trolley})}
  // the chimney with its bands, ladder and platform; the duct that feeds it
  const [cx,cz,ch]=STACK;cylY(Q.paint,1.5,ch,[cx,0,cz],{seg:36,rt:1.05,c:P.clad});cylY(Q.paint,2.3,1.2,[cx,0,cz],{seg:36,c:P.quay});
  for(const [y,h,r] of [[ch-3.4,1.5,1.16],[ch-6.6,1.5,1.19]])cylY(Q.paint,r,h,[cx,y,cz],{seg:36,c:P.band2});
  cylY(Q.metal,1.2,.25,[cx,ch-.1,cz],{seg:36,c:P.trolley});cylY(Q.metal,1.95,.12,[cx,ch-9.5,cz],{seg:28,c:P.trolley});
  for(let i=0;i<14;i++){const a=i/14*TAU;Q.metal.box(.05,1.1,.05,{x:cx+Math.cos(a)*1.88,y:ch-9.4,z:cz+Math.sin(a)*1.88,c:P.rope})}cylY(Q.metal,1.92,.05,[cx,ch-8.35,cz],{seg:28,c:P.rope});
  for(const dx of [-.22,.22])Q.metal.box(.05,ch-11,.05,{x:cx+dx,y:1.2,z:cz+1.62,c:P.rope});
  Q.lamp.box(.3,.3,.3,{x:cx,y:ch+.2,z:cz+1.05,c:'#ff5a4d',e:P.navE*.7});
  // the pipe bridge along the front, two feed tanks on the left, and the mill behind
  for(const x of [18,26,34]){for(const z of [-13.6,-11.2])Q.paint.box(.24,5.2,.24,{x,y:0,z,c:P.crane2});Q.paint.box(.3,.22,2.9,{x,y:5.1,z:-12.4,c:P.crane2})}
  for(const [z,r,c] of [[-13.2,.24,P.rim],[-12.5,.32,P.clad],[-11.7,.2,P.band2]])cylX(Q.metal,r,20,[27,5.34+r,z],{c});
  cylY(Q.metal,.32,1.8,[17.2,3.9,-12.5],{c:P.clad});cylZ(Q.metal,.32,5.2,[17.2,3.95,-9.9],{c:P.clad});
  for(const x of [-34,-44.5]){cylY(Q.paint,4.4,12,[x,.6,-27],{seg:48,c:P.clad});cylY(Q.paint,4.7,.6,[x,0,-27],{seg:40,c:P.quay});Q.paint.part(G.sphere(4.4,40,20),{x,y:12.6,z:-27,sy:.32,c:P.sup2});
    for(const y of [3.4,6.4,9.4])cylY(Q.metal,4.42,.06,[x,y,-27],{seg:48,c:P.seam});cylY(Q.paint,4.43,.9,[x,10.9,-27],{seg:48,c:P.band2});for(const dx of [-.22,.22])Q.metal.box(.05,12,.05,{x:x+dx,y:.6,z:-22.5,c:P.rope})}
  cylX(Q.metal,.18,24,[-22,2.2,-21.4],{c:P.rim});for(const x of [-31,-23,-15])Q.paint.box(.16,2.1,.16,{x,y:0,z:-21.4,c:P.crane2});
  Q.paint.box(62,19,30,{x:-22,y:0,z:-72,c:P.wall});Q.paint.box(62.4,.7,30.4,{x:-22,y:19,z:-72,c:P.col2});for(let x=-50;x<=8;x+=7)Q.paint.part(G.extrude([[0,0],[7,0],[0,3.4]],30,{axis:'z'}),{x:x-2.9,y:19.6,z:-87,c:P.col});
  // site things: containers used as the site office, cones, lights, the gate on the left
  const C=new BL();[[-58,8],[-58,11],[-51.4,8]].forEach(([x,z],i)=>C.box(6.06,2.59,2.44,{x,y:H,z:z-24,c:P.cont[(i*3+1)%P.cont.length]}));C.box(6.06,2.59,2.44,{x:-58,y:H+2.6,z:-14.5,c:P.cont[0]});g.add(eng.mesh(C.build(),Object.assign({type:'std'},MAT.cont)));
  for(const x of [-62,-28,40,74]){cylY(Q.metal,.09,8,[x,0,LAY-7.5],{seg:8,c:P.rim});Q.paint.box(.12,.12,2.2,{x,y:7.85,z:LAY-6.5,c:P.rim});Q.lamp.box(.5,.12,.3,{x,y:7.75,z:LAY-5.5,c:'#f4f6ff',e:P.lampE})}
  for(const z of [LAY-7.4,LAY+7.4]){Q.paint.box(2.2,2.6,2.2,{x:-78,y:0,z,c:P.sup});Q.paint.box(2.6,.2,2.6,{x:-78,y:2.6,z,c:P.band2})}
  emit(eng,Q,g);
  // the mobile crane: the carrier stands on its outriggers, the upper part slews
  const K=kit(),{paint,metal,rubber,glass,lamp}=K;
  paint.box(13.6,.7,2.6,{x:KX-.6,y:1.0,z:KZ,c:P.chassis});paint.box(12.6,.34,2.8,{x:KX-.9,y:1.7,z:KZ,c:P.sup});paint.box(12.6,.1,2.84,{x:KX-.9,y:1.62,z:KZ,c:P.band2});
  paint.part(G.extrude([[0,.62],[1.9,.62],[2.05,1.5],[1.75,2.75],[0,2.75]],2.6,{axis:'z'}),{x:KX+5.4,z:KZ-1.3,c:P.cab});glass.box(.05,.85,2.2,{x:KX+7.3,y:1.75,z:KZ,rz:.24,c:P.glass,e:P.winE*.3});glass.box(1.1,.75,.03,{x:KX+6.4,y:1.8,z:KZ+1.31,c:P.glass});
  for(const z of [-.85,.85])lamp.box(.05,.14,.34,{x:KX+7.47,y:.95,z:KZ+z,c:'#f4f6ff',e:P.headE*.6});
  for(const x of [-5.6,-4.1,1.9,3.4])for(const z of [-1.12,1.12]){cylZ(rubber,.62,.42,[KX+x,.62,KZ+z],{seg:28,c:P.tyre});cylZ(metal,.36,.46,[KX+x,.62,KZ+z],{seg:20,c:P.rim});cylZ(paint,.14,.5,[KX+x,.62,KZ+z],{seg:12,c:P.hub})}
  for(const x of [-2.4,4.7])for(const s of [-1,1]){paint.box(.42,.34,3.1,{x:KX+x,y:1.02,z:KZ+s*2.5,c:P.band2});cylY(metal,.12,1.0,[KX+x,.12,KZ+s*4],{seg:14,c:P.rim});paint.box(1.1,.12,1.1,{x:KX+x,y:.03,z:KZ+s*4,c:P.trolley})}
  cylY(paint,1.15,.4,[KX,2.02,KZ],{seg:32,c:P.trolley});emit(eng,K,g);
  const up=eng.group();up.position=[KX,2.4,KZ];g.add(up);const U=kit();
  U.paint.box(5.4,.5,2.4,{x:-1.2,y:0,c:P.chassis});U.paint.box(1.5,1.7,2.7,{x:-3.7,y:.2,c:P.trolley});U.paint.box(1.52,.35,2.72,{x:-3.7,y:1.1,c:P.band2});
  U.paint.box(1.8,1.75,.95,{x:.7,y:.4,z:1.25,c:P.sup});U.glass.box(1.3,.95,.03,{x:.8,y:1.0,z:1.74,c:P.glass,e:P.winE*.5});U.glass.box(.03,1.1,.8,{x:1.62,y:.9,z:1.25,c:P.glass,e:P.winE*.5});
  U.paint.box(1.5,1.1,1.0,{x:-1.5,y:.5,z:-.7,c:P.sup2});emit(eng,U,up);
  const bm=eng.group();bm.position=[BOOM0[0],BOOM0[1]-2.4,0];bm.rotation=[0,0,BOOM_A];up.add(bm);const V=kit();
  V.paint.box(BOOM_L*.44,1.0,.92,{x:BOOM_L*.21,y:-.5,c:P.band2});V.paint.box(BOOM_L*.36,.8,.74,{x:BOOM_L*.56,y:-.4,c:P.sup});V.paint.box(BOOM_L*.3,.62,.56,{x:BOOM_L*.83,y:-.31,c:P.band2});
  for(const [x,h,w] of [[.43,1.14,1.06],[.735,.94,.88]])V.paint.box(.35,h,w,{x:BOOM_L*x,y:-h/2,c:P.trolley});V.paint.box(1.1,.95,.8,{x:BOOM_L-.35,y:-.6,c:P.trolley});cylZ(V.metal,.42,.5,[BOOM_L,0,0],{seg:22,c:P.rim});
  V.lamp.box(.25,.25,.25,{x:BOOM_L-.3,y:.4,c:'#ff5a4d',e:P.navE*.6});emit(eng,V,bm);
  const ram=kit();bar(ram.metal,[1.0,.35,0],[BOOM0[0]+Math.cos(BOOM_A)*9.4,BOOM0[1]-2.4+Math.sin(BOOM_A)*9.4-.5,0],.34,P.rim);bar(ram.paint,[1.0,.35,0],[BOOM0[0]+Math.cos(BOOM_A)*5.4,BOOM0[1]-2.4+Math.sin(BOOM_A)*5.4-.55,0],.52,P.trolley);emit(eng,ram,up);
  // rope and hook, straight below the boom's head
  const hang=eng.group();g.add(hang);const ropeG=G.cyl(.028,.028,1,6,{center:false}),ropes=[];
  for(const [dx,dz] of [[-.2,-.16],[.2,-.16],[-.2,.16],[.2,.16]]){const r=eng.mesh(ropeG,Object.assign({type:'std',color:P.rope},MAT.metal));r.position=[dx,0,dz];r.userData.dx=dx;r.userData.dz=dz;hang.add(r);ropes.push(r)}
  const block=hookBlock(eng,P,hang);
  // the first steam
  const S=[];const rnd=(()=>{let k=11;return()=>(k=(k*16807)%2147483647)/2147483647})();
  for(let i=0;i<190;i++){const a=rnd()*TAU,r=rnd()*.7;S.push({pos:[cx+Math.cos(a)*r,ch+.3,cz+Math.sin(a)*r],vel:[2.0+rnd()*1.3,2.5+rnd()*1.0,-.5+(rnd()-.5)*.7],size:1.0+rnd()*.7,grow:4.4+rnd()*3.4,seed:rnd(),life:5+rnd()*3,color:P===PAL.dark?P.foam:'#b9c5d6',alpha:.3+rnd()*.2})}
  const steam=eng.mesh(G.sprites(S),{type:'sprite',blend:'alpha',soft:1.25,core:.1,opacity:0,depthWrite:false});g.add(steam);
  return{g,up,hang,ropes,block,steam}}
/* the corridor of light at the end */
/* the frames are spaced unevenly inside a block that repeats every TUN_B metres: fast through it, nothing strobes (an even
   spacing seen at speed seems to stand still or slide back); the glide after the film wraps on that block */
const TUN_GAPS=[7,11,8.5,13,9.5,6.5,12,10.5],TUN_B=TUN_GAPS.reduce((a,b)=>a+b,0);
function tunnel(eng,P,dark){const W=36,H=22,polys=[];let x=0,i=0;
  while(x<900){polys.push([[x,-H/2,-W/2],[x,H/2,-W/2],[x,H/2,W/2],[x,-H/2,W/2],[x,-H/2,-W/2]]);x+=TUN_GAPS[i++%TUN_GAPS.length]}
  const E=x;for(let k=0;k<=6;k++){const z=-W/2+k*W/6;polys.push([[0,-H/2,z],[E,-H/2,z]]);polys.push([[0,H/2,z],[E,H/2,z]])}
  for(let k=1;k<4;k++){const y=-H/2+k*H/4;polys.push([[0,y,-W/2],[E,y,-W/2]]);polys.push([[0,y,W/2],[E,y,W/2]])}
  const m=eng.mesh(G.lines(polys),{type:'unlit',color:P.twin,blend:dark?'add':'alpha',opacity:0,depthWrite:false,noScan:true});m.userData.len=E;return m}

/* ── the truck's way: factory floor → road → turn → north → apron → ramp → deck (reference: the rear tandem) ── */
function truckPath(){const pts=[];const add=(x,y,z)=>pts.push([x,y,z]);
  for(let x=6.92;x<CX;x+=1)add(x,0,LANE);
  for(let i=0;i<=60;i++){const a=(90-90*i/60)*D2R;add(CX+(RC-2.5)*Math.cos(a),0,CZ+(RC-2.5)*Math.sin(a))}
  for(let z=CZ-1;z>ZP1+2;z-=1)add(SX,0,z);
  for(let z=ZP1+2;z>=ZP1-3;z-=.5)add(SX,.15*sm((ZP1+2-z)/5),z);
  for(let z=ZP1-3.5;z>SZ+12;z-=1)add(SX,.15,z);
  for(let i=0;i<=24;i++){const z=SZ+12-12*i/24;add(SX,.15+(DECK-2.5-.15)*i/24,z)}
  for(let z=SZ-1;z>=SZ-30;z-=1)add(SX,DECK-2.5,z);
  return pts}
/* speed: a smooth shape scaled so the truck stops on the deck exactly at the end of its drive */
const T_GO=6.9,T_CRUISE=10.2,T_SLOW=18.4,T_STOP=23.2;
function speedShape(T){if(T<T_GO||T>T_STOP)return 0;if(T<T_CRUISE)return sm((T-T_GO)/(T_CRUISE-T_GO));if(T<T_SLOW)return 1;const u=(T-T_SLOW)/(T_STOP-T_SLOW);return .5+.5*Math.cos(PI*u)}

/* ══ the film ══════════════════════════════════════════════════════════════════════════════════════════════ */
const mv=(o,p,r,sc)=>{if(p)o.position=p;if(r)o.rotation=r;if(sc)o.scale=sc;o.dirty=true};
function opening(eng,opt){opt=opt||{};const dark=opt.theme==='dark'||opt.theme==='dusk';const P=dark?PAL.dark:PAL.light;
  let shadowC=[0,0,0];
  eng.theme=Object.assign({},eng.theme,P.theme,{shadow:Object.assign({},P.theme.shadow,{center:()=>shadowC})});
  const FOG=preGrade(P.bg,P.theme.grade),BG3=B.color(P.bg);const mixFog=k=>k>=1?FOG:L3(BG3,FOG,k);eng.theme.fog=FOG;eng.theme.fogSun=FOG;   // the twin is drawn without the tone curve: there the fog is the background itself
  eng.cam.near=.5;eng.cam.far=4000;
  const root=eng.group();eng.add(root);
  const home=eng.group();root.add(home);              // the factory, the road, the port and the ship
  yard(eng,P,home);const CR=crane(eng,P,home);
  const RW=roadWorld(eng,P,home);const ST2=siteWorld(eng,P,root);
  const truck=tractor(eng,P),trl=trailer(eng,P),boil=boiler(eng,P);root.add(truck);root.add(trl);root.add(boil);
  const sh=ship(eng,P);home.add(sh);const wk=wake(eng,P);sh.add(wk);
  const sea=eng.mesh(G.plane(2600,2400,170,160),Object.assign({type:'water',opacity:1},P.sea));sea.position=[SX,-2.5,ZQ-1200];root.add(sea);
  const tun=tunnel(eng,P,dark);root.add(tun);
  // mooring lines while berthed
  const moor=new BL();for(const [lx,lz,qx] of [[1.5,-8,-14],[1.5,8,14],[20,-10.4,-26],[20,10.4,26]]){const a=[SX+lz,DECK-2.5+.9,SZ-lx],c=[SX+qx,.7,ZQ+.7];bar(moor,a,c,.07,P.rope)}
  const moorM=eng.mesh(moor.build(),Object.assign({type:'std'},MAT.rubber));home.add(moorM);
  // the route line: from the deck back to the factory, cut so only the part ahead of the truck shows
  const path=truckPath(),PL=B.pathLengths(path),LT=PL[PL.length-1];
  const rev=path.slice().reverse().map(p=>[p[0],p[1]+.05,p[2]]);
  const route=eng.mesh(G.ribbon(rev,1.1),{type:'flow',color:P.route,color2:P.route2,speed:-7,dash:4.5,duty:.42,base:.22,edge:1,blend:dark?'add':'premul',opacity:0,depthWrite:false,cut:0});home.add(route);
  // speed → distance table (the truck stops on the deck exactly at T_STOP)
  const DT=1/60,ST=[];let acc=0;for(let t=0;t<=END+1;t+=DT)acc+=speedShape(t)*DT;const scale=LT/acc;acc=0;for(let t=0;t<=END+1+DT;t+=DT){ST.push(acc*scale);acc+=speedShape(t)*DT}
  const sAt=T=>{const f=Math.max(0,T)/DT,i=Math.min(ST.length-2,Math.floor(f));return Math.min(LT,ST[i]+(ST[i+1]-ST[i])*(f-i))};
  const vAt=T=>speedShape(T)*scale;
  const poseAt=s=>{const a=B.pointAt(path,PL,Math.max(0,s-1.6)).p,b=B.pointAt(path,PL,Math.min(LT,s+1.6)).p,p=B.pointAt(path,PL,s).p;return{p,d:V3.norm(V3.sub(b,a))}};
  // the ship: berthed until the truck is on board, then away north
  const T_SAIL=23.6;
  const shipS=T=>{const t=Math.max(0,T-T_SAIL);return V_SHIP*(t-2.4*(1-Math.exp(-t/2.4)))};
  const shipPose=T=>{const s=shipS(T),k=sm(seg(T,T_SAIL,T_SAIL+3));return{p:[SX,-2.5+.06*Math.sin(T*1.3)*k,SZ-s],roll:.006*Math.sin(T*.9)*k,pitch:.003*Math.sin(T*1.1+.7)*k}};
  const shipLocal=(T,p)=>{const S=shipPose(T);return[S.p[0]+p[2],S.p[1]+p[1],S.p[2]-p[0]]};
  // the crane: carries the boiler along the hall, lowers it, lets go
  const T_LAND=5.0;
  const bridgeX=T=>-15+15*io(seg(T,0,2.8));const L_UP=DRUM-7.0-2.9,L_DN=DRUM-7.0-.95;
  const ropeL=T=>T<2.5?L_UP:T<T_LAND?lerp(L_UP,L_DN,io(seg(T,2.5,T_LAND))):T<5.7?L_DN:lerp(L_DN,L_UP+.2,io(seg(T,5.7,7.6)));
  const sway=T=>{const travel=-.022*Math.sin(PI*seg(T,0,2.8));const t=T-2.8;const after=t>0?.032*Math.exp(-t*1.1)*Math.sin(t*TAU/2.1):0;return(travel+after)*(1-sm(seg(T,4.1,4.95)))};
  // the rig (prime mover + low-loader) for film time T: on the road, or riding on the ship once it sails
  const rig={};
  // 1C95 · on the site: the lorry rolls in from the left, stops beside the crane, and leaves once it is unloaded
  const T_SITE=34.6,T_ARR=38.9,T_HOOK=39.8,T_UP=41.0,T_TURN=42.7,T_DOWN=44.2,T_FREE=45.3,T_GO2=41.1;
  const siteX=T=>{const u=1-seg(T,T_SITE,T_ARR);const out=Math.max(0,T-T_GO2);return -.08-78*u*u*(1.6-.6*u)+1.5*out*out};
  const slew=T=>-PI/2*(1-sm(seg(T,T_UP-.35,T_TURN)));
  const liftY=T=>{const lo=.95,hi=5.4;return T<T_TURN-.4?lerp(lo,hi,io(seg(T,T_HOOK,T_UP))):lerp(hi,PLH,io(seg(T,T_TURN-.4,T_DOWN)))};
  const hookAt=T=>{const a=slew(T);return[OX+KX+LR*Math.cos(a),OZ+KZ-LR*Math.sin(a)]};
  function placeSiteRig(T){const x=siteX(T),tp=[OX+x,0,OZ+LAY],w=x+400;mv(truck,tp,[0,0,0]);mv(trl,[tp[0]+.15,0,tp[2]],[0,0,0]);
    for(const q of truck.userData.wheels)mv(q,null,[0,0,-w/q.userData.r]);for(const q of trl.userData.wheels)mv(q,null,[0,0,-w/q.userData.r]);
    rig.s=LT;rig.tp=tp;rig.td=[1,0,0];return rig}
  function placeLift(T){const a=slew(T),[hx,hz]=hookAt(T);mv(ST2.up,null,[0,a,0]);mv(ST2.hang,[hx-OX,TIP,hz-OZ]);
    // the block waits above, comes down to the lugs, lifts, and goes up again once the boiler stands
    const y=T<T_HOOK?liftY(T_HOOK)+3.2*(1-io(seg(T,T_ARR-.5,T_HOOK-.1))):T<T_DOWN+.15?liftY(T):PLH+8.5*io(seg(T,T_DOWN+.15,T_FREE+.7));
    const L=TIP-(y+7);for(const r of ST2.ropes)mv(r,[r.userData.dx,-L,r.userData.dz],null,[1,L,1]);mv(ST2.block,[0,-L,0]);
    const st=sm(seg(T,T_DOWN+.4,T_DOWN+2));ST2.steam.mat.opacity=st*(1-sm(seg(T,46.9,48)));
    if(T<T_HOOK)mv(boil,[trl.position[0]-7.07,.95,trl.position[2]],[0,0,0]);else mv(boil,[hx,liftY(T),hz],[0,0,0])}
  function placeRig(T){if(T>=T_SITE)return placeSiteRig(T);const s=sAt(T);let tp,td,kp,bk;
    if(T<T_SAIL||T<T_STOP){const P0=poseAt(s);tp=P0.p;td=P0.d;kp=V3.add(tp,V3.scale(td,.15));bk=B.pointAt(path,PL,Math.max(0,s+.15-13.95)).p}
    else{const S=shipPose(T);tp=[SX,DECK-2.5+(S.p[1]+2.5),SZ-30+(S.p[2]-SZ)];td=[0,0,-1];kp=V3.add(tp,V3.scale(td,.15));bk=V3.add(kp,[0,0,13.95])}
    const yaw=Math.atan2(-td[2],td[0]),pitch=Math.asin(Math.max(-1,Math.min(1,td[1])));mv(truck,tp.slice(),[0,yaw,pitch]);
    const tdir=V3.norm(V3.sub(kp,bk));mv(trl,kp.slice(),[0,Math.atan2(-tdir[2],tdir[0]),Math.asin(Math.max(-1,Math.min(1,tdir[1])))]);
    for(const w of truck.userData.wheels)mv(w,null,[0,0,-s/w.userData.r]);for(const w of trl.userData.wheels)mv(w,null,[0,0,-s/w.userData.r]);
    rig.s=s;rig.tp=tp;rig.td=td;return rig}
  function placeBoiler(T){if(T>=T_SITE)return;if(T<T_LAND){const X=bridgeX(T),L=ropeL(T),th=sway(T),d=L+7.0;mv(boil,[X+d*Math.sin(th),DRUM-d*Math.cos(th),LANE],[0,0,th])}
    else{const m=M4.trs(trl.position,trl.rotation,[1,1,1]);mv(boil,M4.point(m,[-7.07,.95,0]),trl.rotation.slice())}}
  function placeCrane(T){const X=bridgeX(T),L=ropeL(T),th=sway(T);mv(CR.hoist,[X,GY,LANE]);mv(CR.hang,[X,DRUM,LANE],[0,0,th]);
    for(const r of CR.ropes)mv(r,[r.userData.dx,-L,r.userData.dz],null,[1,L,1]);mv(CR.block,[0,-L,0])}
  function placeShip(T){const S=shipPose(T);mv(sh,S.p,[S.roll,PI/2,S.pitch]);const u=sh.userData;mv(u.radar,null,[0,T*1.6,0]);
    const lift=io(seg(T,T_STOP+.1,T_SAIL+1.2));mv(u.ramp,null,[0,0,lerp(.0458,-1.35,lift)]);moorM.visible=T<T_SAIL+.2;
    const v=T>T_SAIL?V_SHIP*(1-Math.exp(-(T-T_SAIL)/2.4)):0;wk.mat.opacity=sat(v/V_SHIP)*(1-sm(seg(T,27.6,29.2)))}
  // ── the camera: a smooth function of T (reads the poses placed above, moves nothing) ─────────────────────
  const T_FLY=31.8;
  function camAt(T,aspect){aspect=aspect||1.6;
    const boilerC=[boil.position[0],boil.position[1]+YC,boil.position[2]];
    const rigC=V3.add(V3.add(rig.tp,V3.scale(rig.td,-4.5)),[0,2,0]);
    const shipC=shipLocal(T,[46,4,0]);
    let tgt=L3(boilerC,rigC,sm(seg(T,3.6,6.2)));
    tgt=V3.add(tgt,V3.scale(rig.td,Math.min(4,vAt(T)*.18)*sm(seg(T,7,9.5))));
    tgt=L3(tgt,shipC,sm(seg(T,21,24.2)));
    // how much to see (metres at the subject) and from where
    let fh=lerp(10.2,15.6,io(seg(T,.4,5.6)));fh=lerp(fh,17.5,sm(seg(T,6.2,8.5)));fh=lerp(fh,52,io(seg(T,12,15)));fh=lerp(fh,150,io(seg(T,20.6,24.6)));fh=lerp(fh,190,sm(seg(T,24.6,27.6)));
    let fw=lerp(14,27,io(seg(T,.4,5.6)));fw=lerp(fw,30,sm(seg(T,6.2,8.5)));fw=lerp(fw,40,io(seg(T,12,15)));fw=lerp(fw,72,io(seg(T,20.6,24.6)));
    let pitch=lerp(4.6,.45,io(seg(T,6.8,9)));pitch=lerp(pitch,90,io(seg(T,12,14.9)));
    let yaw=lerp(-.06,.05,sm(seg(T,0,6.6)))*(1-sm(seg(T,6.6,9)));
    let fov=lerp(16,24,io(seg(T,12,15)));
    // composition: the subject a little right and low in the side views; ahead of the truck from above
    let offR=lerp(-.17,-.05,sm(seg(T,3.5,8)))*(1-sm(seg(T,12,14))),offU=lerp(.12,-.03,sm(seg(T,5,9.5)));offU=lerp(offU,.14,sm(seg(T,12.5,15)));offU=lerp(offU,0,sm(seg(T,20.6,24)));
    // a phone held upright: the words take the top of the screen, so the subject sits centred and lower
    const port=sat((1.05-aspect)/.3);offR*=1-port;
    offU+=port*(.1-.1*sm(seg(T,6.2,7.6))+.08*sm(seg(T,12.4,14.2))+.09*sm(seg(T,20.6,22.8))-.07*sm(seg(T,28,29.8)));
    // the twin: down from above into a low three-quarter view of the ship, then along the deck towards the corridor
    const tw=seg(T,28.1,30.4),tw2=seg(T,30.4,T_FLY),fly=io(seg(T,T_FLY,T_COR));
    if(T>28.1){tgt=L3(tgt,shipLocal(T,[46,3,0]),io(tw));pitch=lerp(pitch,15,io(tw));yaw=lerp(yaw,-.85,io(tw));fh=lerp(fh,62,io(tw));fw=lerp(fw,104,io(tw));fov=lerp(fov,30,io(tw));offU=lerp(offU,-.02,io(tw))}
    if(T>30.4){tgt=L3(tgt,shipLocal(T,[SHIP_L+18,11,0]),io(tw2));pitch=lerp(pitch,10,io(tw2));yaw=lerp(yaw,0,io(tw2));fh=lerp(fh,40,io(tw2));fw=lerp(fw,56,io(tw2));fov=lerp(fov,40,io(tw2));offU=lerp(offU,0,io(tw2))}
    // distance that fits both the height and the width of the view
    const vf=fov*D2R,hf=2*Math.atan(Math.tan(vf/2)*aspect);const dist=Math.max(fh/2/Math.tan(vf/2),fw/2/Math.tan(hf/2));
    const p=pitch*D2R,cy=Math.cos(yaw),syw=Math.sin(yaw);const back=[syw*Math.cos(p),Math.sin(p),cy*Math.cos(p)],up=[-syw*Math.sin(p),Math.cos(p),-cy*Math.sin(p)];
    const right=V3.norm(V3.cross(up,back));const fhEff=2*dist*Math.tan(vf/2),fwEff=fhEff*aspect;
    let target=V3.add(tgt,V3.add(V3.scale(right,offR*fwEff),V3.scale(up,offU*fhEff)));let eye=V3.add(target,V3.scale(back,dist));let upv=up;
    if(fly>0){// into the corridor: forward along the ship's heading, faster then easing to a glide, the view widening
      const pos=flyPos(T,fly);const k=sm(fly*1.7);eye=L3(eye,V3.add(pos,[0,1.2,0]),k);target=L3(target,V3.add(pos,[0,.6,-60]),k);upv=V3.norm(L3(up,[0,1,0],k));fov=lerp(fov,58,sm(fly))}
    if(T>T_FLY){// 1C95: one glide through the corridor and out onto the site (it does not stop where the corridor used to end)
      const z0=shipLocal(T_FLY,[SHIP_L-30,16,0]),S=siteCam(T,aspect),k=sm(seg(T,T_FLY,T_OPEN)),j=sm(seg(T,T_COR-.4,T_OPEN));
      const pos=[lerp(z0[0],S.eye[0],j),lerp(lerp(z0[1]+1.2,12.2,sm(seg(T,T_FLY,T_COR))),S.eye[1],j),lerp(z0[2],S.eye[2],k)];
      const a=sm(seg(T,T_FLY,T_FLY+.9));const ahead=[pos[0],pos[1]-.6,pos[2]-60];eye=L3(eye,pos,a);
      const d1=V3.norm(V3.sub(L3(target,ahead,a),eye)),d2=V3.norm(V3.sub(S.target,S.eye)),dd=V3.norm(L3(d1,d2,j));const reach=lerp(60,S.dist,j);
      target=V3.add(eye,V3.scale(dd,reach));fov=lerp(fov,S.fov,j);
      if(T>=T_OPEN)return S;return{eye,target,up:upv,fov,dist:lerp(dist,S.dist,j),fh:lerp(fhEff,S.fh,j),fw:lerp(fwEff,S.fw,j),pitch:lerp(pitch,S.pitch,j)}}
    return{eye,target,up:upv,fov,dist,fh:fhEff,fw:fwEff,pitch}}
  // 1C95 · the site: a three-quarter view with a long lens, following the boiler from the lorry to its plinth, then the whole
  // of it, then up into the corridor again
  const T_OPEN=37.2,T_OUT=46.8;
  function siteCam(T,aspect){aspect=aspect||1.6;const w1=io(seg(T,38.6,41.4)),w2=io(seg(T,43.4,46.2));
    const port=sat((1.05-aspect)/.3);
    let tgt=L3([OX-8,3.1,OZ+LAY-2],[OX+2.5,6.2,OZ+2],w1);tgt=L3(tgt,[OX+9,13,OZ-14],w2);
    let fh=lerp(lerp(19,27,w1),52,w2),fw=lerp(lerp(33,40,w1),lerp(84,60,port),w2);const pitch=lerp(lerp(5,8,w1),9,w2),yaw=lerp(lerp(-.3,-.46,sm(seg(T,37,43))),-.34,w2),fov=24;
    const offR=lerp(lerp(-.13,-.2,w1),-.17,w2)*(1-port),offU=lerp(lerp(.13,-.02,w1),.04,w2)+port*lerp(.09,.12,w1);
    const vf=fov*D2R,hf=2*Math.atan(Math.tan(vf/2)*aspect);const dist=Math.max(fh/2/Math.tan(vf/2),fw/2/Math.tan(hf/2));
    const p=pitch*D2R,cy=Math.cos(yaw),sy=Math.sin(yaw);const back=[sy*Math.cos(p),Math.sin(p),cy*Math.cos(p)],up=[-sy*Math.sin(p),Math.cos(p),-cy*Math.sin(p)],right=V3.norm(V3.cross(up,back));
    const fhE=2*dist*Math.tan(vf/2),fwE=fhE*aspect;let target=V3.add(tgt,V3.add(V3.scale(right,offR*fwE),V3.scale(up,offU*fhE)));let eye=V3.add(target,V3.scale(back,dist)),f=fov,u=up;
    const q=io(seg(T,T_OUT,END));if(q>0){const e=tunB(),pos=[e[0],e[1]+1.2,lerp(eye[2],e[2]-FLY_D,q)],k=sm(q*1.7);
      eye=[lerp(eye[0],pos[0],k),lerp(eye[1],pos[1],k),pos[2]];const d1=V3.norm(V3.scale(back,-1)),d2=V3.norm([0,-.6,-60]);target=V3.add(eye,V3.scale(V3.norm(L3(d1,d2,k)),lerp(dist,60,k)));u=V3.norm(L3(up,[0,1,0],k));f=lerp(fov,58,sm(q))}
    return{eye,target,up:u,fov:f,dist,fh:fhE,fw:fwE,pitch}}
  const tunB=()=>[OX+6,62,OZ-10];                     // the second corridor starts above the site, over the chimney
  // the flight runs from above the deck to FLY_D metres into the corridor; after the film it keeps gliding there
  const FLY_D=TUN_B*2;
  const tunAt=T=>shipLocal(T,[SHIP_L+18,11,0]);
  function flyPos(T,fly){const a=shipLocal(T,[SHIP_L-30,16,0]),e=tunAt(T_COR);const end=[e[0],e[1],e[2]-FLY_D];return L3(a,end,fly)}
  // ── per frame ────────────────────────────────────────────────────────────────────────────────────────────
  const world={chapters:CH,duration:END,day:!dark,dusk:dark,film:'opening',T:0};
  world.update=(T,now,aspect)=>{T=Math.max(0,T);world.T=T;const idle=T>=END;const Tc=Math.min(T,END);
    placeCrane(Tc);placeRig(Tc);placeBoiler(Tc);placeShip(Tc);
    const onSite=Tc>=T_SITE;if(onSite)placeLift(Tc);else if(Tc>31)placeLift(T_SITE);
    home.visible=Tc<T_OPEN;ST2.g.visible=Tc>31;
    const C=camAt(Tc,aspect);
    // the band (the land's dark edge) fades into the background as the camera turns to look down
    const bc=B.mix(P.band,P.bg,sm((C.pitch-5)/30));RW.band._col=bc;RW.bandNear._col=bc;RW.bandCut._col=bc;
    const near=Tc<7.6;RW.floorNear.visible=RW.bandNear.visible=near;RW.bandCut.visible=!near;RW.floorNear._col=B.mix(P.floor,P.band,sm(seg(Tc,6.9,7.6)));
    RW.grid.mat.opacity=P.gridA*sat((C.pitch-40)/40)*(1-sm(seg(Tc,27.6,28.6)));
    RW.word.mat.opacity=sm(seg(Tc,7.2,8.6))*(1-sm(seg(Tc,11.4,12.6)));
    route.mat.opacity=sm(seg(Tc,13.6,15))*(1-sm(seg(Tc,21.5,22.6)))*(dark?.9:.85);route.mat.cut=Math.max(.01,LT-rig.s-6);
    // the twin: the solid world gives way to its blueprint, from the edges in towards the ship
    const sc=seg(Tc,27.7,29.7),SC=3000;
    // 1C95: on the site the blueprint turns real from the low-loader outwards; at the end it is a blueprint again
    const real=seg(Tc,36.5,38.4),again=seg(Tc,46.7,47.9),solid=Tc>=38.4&&again<=0&&!idle,from=[OX-7,2,OZ+LAY-4];
    {const f=solid?mixFog(sm(seg(Tc,38.4,39.2))):sc>0||idle?P.bg:FOG;eng.theme.fog=f;eng.theme.fogSun=f}
    eng.scan=sc<=0||solid?null:real>0&&!idle&&again<=0?{on:true,c:from,r:Math.max(.01,lerp(0,420,real*real)),rim:14,holo:1,glow:dark?1.1:1,color:P.twin,bg:P.bg}
      :again>0&&!idle?{on:true,c:from,r:again>=1?-1:lerp(420,0,sm(again)),rim:14,holo:1,glow:dark?1.1:1,color:P.twin,bg:P.bg}
      :{on:true,c:shipLocal(Math.min(Tc,T_COR),[46+SC,4,0]),r:sc>=1?-1:SC+lerp(230,-260,io(sc)),rim:14,holo:1,glow:dark?1.1:1,color:P.twin,bg:P.bg};
    const late=Tc>40,tp=late?tunB():tunAt(Math.min(Tc,T_COR));mv(tun,tp,[0,PI/2,0]);tun.mat.opacity=(dark?.85:.6)*(late?sm(seg(Tc,47.0,48.1)):sm(seg(Tc,30.8,31.9))*(1-sm(seg(Tc,34.6,36))));
    let cam=C;
    if(idle){const e=tunB(),z=((now||0)*2.2)%TUN_B,pos=[e[0],e[1],e[2]-FLY_D-z];cam={eye:V3.add(pos,[0,1.2,0]),target:V3.add(pos,[0,.6,-60]),up:[0,1,0],fov:58,dist:40,fh:40,fw:64,pitch:0};mv(tun,e,[0,PI/2,0]);tun.mat.opacity=dark?.85:.6}
    eng.cam.eye=cam.eye;eng.cam.target=cam.target;eng.cam.up=cam.up;eng.cam.fov=cam.fov;
    eng.cam.near=Math.max(.3,Math.min(8,cam.dist*.02));eng.cam.far=Math.max(900,cam.dist*12);
    // fog: the floor runs out into the background just behind the subject; in the corridor the far frames fade
    const th=eng.theme;if(Tc>=T_OPEN&&Tc<T_OUT&&!idle){const k=sm(seg(Tc,T_OPEN,38.6));th.fogNear=lerp(cam.dist+120,cam.dist+Math.min(110,cam.fh*1.5),k);th.fogFar=lerp(cam.dist+900,cam.dist+Math.min(380,cam.fh*7),k)}
    else if(Tc>=T_OUT&&!idle){const k=sm(seg(Tc,T_OUT,48));th.fogNear=lerp(cam.dist+Math.min(110,cam.fh*1.5),30,k);th.fogFar=lerp(cam.dist+Math.min(380,cam.fh*7),380,k)}
    else if(Tc<27.6&&!idle){th.fogNear=cam.dist+cam.fh*lerp(1.1,1.4,sat((C.pitch-4)/30));th.fogFar=cam.dist+cam.fh*(C.pitch>40?14:lerp(4.2,14,sat((C.pitch-4)/30)))}
    else{const k=idle?1:sm(seg(Tc,31,32.8))*(1-sm(seg(Tc,34.4,T_OPEN)));th.fogNear=lerp(cam.dist+(Tc>34.4?120:200),30,k);th.fogFar=lerp(cam.dist+(Tc>34.4?900:1400),380,k)}
    shadowC=[cam.target[0],0,cam.target[2]];th.shadow.radius=Math.max(16,Math.min(110,Math.max(cam.fh,cam.fw)*.6))};
  world.anchors={cab:()=>M4.point(M4.trs(truck.position,truck.rotation,[1,1,1]),[4.2,4.1,0]),
    trailer:()=>M4.point(M4.trs(trl.position,trl.rotation,[1,1,1]),[-12.5,1.6,0]),
    boiler:()=>[boil.position[0],boil.position[1]+YC+RB+.6,boil.position[2]],
    ship:(lx,ly,lz)=>shipLocal(world.T,[lx,ly,lz]),gate:()=>[XN,4,ZP1+3],port:()=>[SX,.2,ZQ],
    crane:()=>[OX+KX,5.4,OZ+KZ+1.6],plinth:()=>[OX+PLX+3.6,PLH+.2,OZ+PLZ+2],stack:()=>[OX+STACK[0],STACK[2]+.6,OZ+STACK[1]]};
  world.redraw=()=>{boil.userData.deco.userData.draw();RW.word.userData.draw()};
  world.dispose=()=>{eng.scan=null;eng.remove(root)};
  world.update(0,0,1.6);
  return world}
B.cine=B.cine||{};B.cine.opening=opening;B.cine.openingChapters=CH;B.cine.openingEnd=END;
})();
