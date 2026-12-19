/* BoilerMech BM3D world (V164A) — procedural low-poly logistics models.
   Factory (boiler drum), haulage truck, warehouse, port terminal with STS cranes,
   container ship, customs post, site with mobile crane, plane, train and a generic hub
   so that stages added later always get a scene. Presentation only. */
(function(){
'use strict';
const BM3D=window.BM3D;if(!BM3D)return;
const G=BM3D.geo,M4=BM3D.M4,V3=BM3D.V3;
const W=BM3D.world={};
const PI=Math.PI;

const PAL={
  concrete:'#6c7279',concrete2:'#555b62',asphalt:'#25292e',wall:'#8d949b',wall2:'#a9afb5',roof:'#3a4047',steel:'#b8bfc6',steelD:'#727a83',
  glass:'#6f9fb8',glassD:'#24323d',teal:'#1f8f84',cyan:'#3fb6c9',amber:'#d99a2b',orange:'#c8662a',red:'#a8343c',navy:'#26344a',white:'#dfe3e7',
  wood:'#8f6a45',tree:'#2b5a40',tree2:'#376b4c',trunk:'#5a4330',water:'#123c4f',tire:'#15181c',crane:'#d9a12e',hull:'#22282f',boot:'#7a2a34',
  containers:['#8a3b2a','#2f4f5f','#34507a','#7a2e2e','#a3792a','#4b5560','#5b4a6e','#2e6670','#3d5a3a','#7a3550']
};
W.PAL=PAL;
let SEED=1;const rnd=()=>{SEED=(SEED*16807)%2147483647;return(SEED-1)/2147483646};
W.seed=s=>{SEED=Math.max(1,Math.floor(s)||1)};

/* themes for the HUD-style scenes (Journey / Insights). */
W.themes={
  dark:{bg:'#050b14',fog:'#050b14',fogNear:70,fogFar:260,sky:'#486a88',gnd:'#0a1320',light:[-.5,.85,.35],lightC:'#fff1de',lightK:1.0,rim:.5,rimC:'#3fd6ff',spec:.22,bloom:.95,emisBoost:1.55,
    ground:'#07111c',grid:'#13405a',grid2:'#1d7da0',platform:'#132131',platform2:'#1a2b3d',label:'dark'},
  cine:{bg:'#141c2b',fog:'#26324a',fogSun:'#d08f5c',hor:'#a07257',fogNear:95,fogFar:380,sky:'#5d7290',gnd:'#1c222a',
    sea:{deep:'#04162a',shallow:'#0c3552',sky:'#c98a5e'},light:[-.55,.52,.66],lightC:'#ffd8b0',lightK:1.6,rim:.18,rimC:'#ffb27a',spec:.75,bloom:.72,emisBoost:1.35,
    pbr:true,metal:.32,rough:.55,detail:.6,panel:1.1,grade:{exposure:1.36,contrast:1.13,sat:1.02,lift:[.016,.02,.032],gain:[1.04,1,.96]},vignette:.24,grain:.03,
    ground:'#1e242c',grid:'#2b333d',grid2:'#3b4755',platform:'#424b5b',platform2:'#4f596b',label:'dark'},
  /* V1C·16: the same islands on a bright day — the Journey stage in the light app theme */
  cineDay:{bg:'#d6eafb',fog:'#d4e8f8',fogSun:'#fff1d6',hor:'#eef7ff',fogNear:170,fogFar:640,sky:'#a9d2f5',gnd:'#d3dde8',
    sea:{deep:'#063f78',shallow:'#1789bf',sky:'#cfe8ff'},light:[-.45,.78,.42],lightC:'#fff7ea',lightK:1.7,rim:.18,rimC:'#cfeaff',spec:.6,bloom:.3,emisBoost:1.0,
    pbr:true,metal:.26,rough:.55,detail:.6,panel:1.1,grade:{exposure:1.17,contrast:1.15,sat:1.08,lift:[.01,.012,.018],gain:[1,1.01,1.03]},vignette:.1,grain:.01,
    ground:'#d9e4ee',grid:'#b9cbdc',grid2:'#93b3cf',platform:'#c9d6e4',platform2:'#dbe5ef',label:'light',day:true},
  /* 1C88: the Journey as an engineering model — matte clay plinths on a calm water table, lit softly, nothing glowing.
     model = the light app theme (steel morning), modelNight = the dark one (blueprint night). calm: no sparks, beacons or
     glows; clay: every model part mixed toward one material, so the scene reads as one object */
  model:{bg:'#eef1f5',fog:'#eef1f5',fogSun:'#ffffff',hor:'#f3f5f8',fogNear:340,fogFar:1250,sky:'#d3dbe7',gnd:'#97a3b7',
    sea:{deep:'#8eaad6',shallow:'#bfd2ef',sky:'#eef4fc'},light:[-.52,.8,.36],lightC:'#ffffff',lightK:.78,rim:.06,rimC:'#ffffff',spec:.32,bloom:0,emisBoost:.75,
    pbr:true,metal:.1,rough:.64,detail:.1,panel:1.2,grade:{exposure:.96,contrast:1.04,sat:1,knee:true,lift:[0,0,0],gain:[1,1,1]},vignette:.03,grain:0,
    ground:'#e3e8ef',grid:'#cfd6e0',grid2:'#b9c3d1',platform:'#d5dce6',platform2:'#f7f8fa',label:'light',day:true,calm:true,clay:{tint:'#f4f2ee',k:.5},accent:'#1d4fb8',quoted:'#9aa6bb'},
  modelNight:{bg:'#0a1222',fog:'#0b1426',fogSun:'#1b2a48',hor:'#15223b',fogNear:220,fogFar:900,sky:'#34486f',gnd:'#0d1526',
    sea:{deep:'#070f1d',shallow:'#12213a',sky:'#2c4068'},light:[-.45,.8,.4],lightC:'#dfe8ff',lightK:1.15,rim:.18,rimC:'#7aa2ff',spec:.42,bloom:0,emisBoost:1.1,
    pbr:true,metal:.16,rough:.58,detail:.1,panel:1.2,grade:{exposure:1.08,contrast:1.05,sat:.95,knee:true,lift:[0,0,0],gain:[1,1,1]},vignette:.1,grain:0,
    ground:'#0e182b',grid:'#1b2943',grid2:'#26375a',platform:'#1c2943',platform2:'#2c3b5a',label:'dark',calm:true,clay:{tint:'#a3b1cb',k:.5},accent:'#7aa2ff',quoted:'#55658a'},
  light:{bg:'#e9f0f6',fog:'#e9f0f6',fogNear:90,fogFar:300,sky:'#ffffff',gnd:'#8fa1b3',light:[-.5,.85,.35],lightC:'#ffffff',lightK:.92,rim:.32,rimC:'#0ea5c6',spec:.18,bloom:.42,emisBoost:1.05,
    ground:'#dfe8f0',grid:'#b5c7d6',grid2:'#7fa6c2',platform:'#c8d5e1',platform2:'#dbe5ee',label:'light'}
};

/* ───── helpers ───── */
function hcyl(B,r,len,o){const g=G.cyl(r,r,len,o.seg||18,{center:true,flat:o.flat});return B.part(g,Object.assign({},o,o.axis==='z'?{rx:PI/2}:{rz:PI/2}))}
function cone(B,r,h,o){return B.part(G.cyl(0.001,r,h,o.seg||7,{flat:true,top:false}),o)}
function tree(B,x,z,s,c){s=s||1;B.cyl(.09*s,.5*s,{x,z,c:PAL.trunk,seg:6});cone(B,.62*s,1.15*s,{x,y:.38*s,z,c:c||PAL.tree,seg:7});cone(B,.46*s,.9*s,{x,y:.95*s,z,c:PAL.tree2,seg:7})}
function palm(B,x,z,s){s=s||1;B.cyl(.08*s,1.7*s,{x,z,c:PAL.trunk,seg:6,rt:.06*s});for(let i=0;i<6;i++){const a=i/6*PI*2;B.box(1.05*s,.05*s,.26*s,{x:x+Math.cos(a)*.45*s,y:1.62*s,z:z+Math.sin(a)*.45*s,ry:-a,rz:-.35,c:PAL.tree2})}}
function container(B,x,y,z,len,c,o){o=o||{};B.box(len,.52,.48,{x,y,z,ry:o.ry||0,c});B.box(len*1.003,.04,.49,{x,y:y+.5,z,ry:o.ry||0,c:'#0b1320'})}
/* the BoilerMech signature cargo: a horizontal boiler drum on two saddles */
function boilerGeo(o){o=o||{};const r=o.r||.8,L=o.len||3.2;const B=new BM3D.Builder();
  hcyl(B,r,L,{y:r+.32,c:PAL.steel,seg:20});
  for(const s of[-1,1]){B.sphere(r,{x:s*L/2,y:r+.32,sx:.32,c:PAL.steel,ws:16,hs:10});B.box(.42,r+.34,r*1.9,{x:s*L*.3,c:PAL.steelD})}
  for(const k of[-.18,.18])hcyl(B,r*1.03,.12,{x:k*L,y:r+.32,c:PAL.teal,seg:20,e:.55});
  B.cyl(.13,.45,{x:-L*.18,y:2*r+.22,c:PAL.steelD,seg:8});B.cyl(.1,.35,{x:L*.22,y:2*r+.24,c:PAL.steelD,seg:8});
  return B.build()}
W.boilerGeo=boilerGeo;

/* hexagonal platform island every station stands on */
function platformGeo(theme,r){r=r||5.6;const B=new BM3D.Builder();
  B.part(G.cyl(r*1.03,r*1.08,.42,6,{flat:true}),{c:theme.platform});
  B.part(G.cyl(r,r*1.03,.3,6,{flat:true}),{y:.42,c:theme.platform2});
  return B.build()}
function platformRimGeo(r){r=r||5.6;const B=new BM3D.Builder();
  B.part(G.cyl(r*1.035,r*1.035,.07,6,{flat:true,top:false,bottom:false}),{y:.66,c:'#ffffff'});
  for(let i=0;i<6;i++){const a=i/6*PI*2;B.box(.16,.1,.16,{x:Math.cos(a)*r*1.035,y:.62,z:Math.sin(a)*r*1.035,c:'#ffffff'})}
  return B.build()}

/* ───── V164B detail kit: people, vehicles, street furniture ───── */
function rotp(x,z,ry,dx,dz){const c=Math.cos(ry),s=Math.sin(ry);return[x+dx*c+dz*s,z-dx*s+dz*c]}
const VESTS=['#f97316','#facc15','#84cc16','#fb923c'],HELMS=['#facc15','#ffffff','#f97316','#38bdf8'];
/* a worker: hi-vis vest, helmet; o.s scale (1 ≈ factory scale), o.pose 'wave' | 'clip' | 'point' */
function personInto(B,x,z,o){o=o||{};const s=o.s||1,y=o.y||0,ry=o.ry||0,v=o.vest||VESTS[0],h=o.helm||HELMS[0],pants=o.pants||'#1e293b',sleeve=o.sleeve||'#334155';
  const P=(dx,dz)=>rotp(x,z,ry,dx*s,dz*s);let q;
  for(const d of[-.065,.065]){q=P(d,0);B.box(.1*s,.4*s,.11*s,{x:q[0],y,z:q[1],ry,c:pants});q=P(d,.02);B.box(.11*s,.06*s,.16*s,{x:q[0],y,z:q[1],ry,c:'#111827'})}
  q=P(0,0);B.box(.28*s,.34*s,.17*s,{x:q[0],y:y+.4*s,z:q[1],ry,c:v,e:.18});B.box(.285*s,.035*s,.175*s,{x:q[0],y:y+.53*s,z:q[1],ry,c:'#e5e7eb',e:.55});B.box(.285*s,.035*s,.175*s,{x:q[0],y:y+.62*s,z:q[1],ry,c:'#e5e7eb',e:.55});
  for(const d of[-1,1]){q=P(d*.175,0);const up=(o.pose==='wave'&&d>0)||(o.pose==='point'&&d>0);
    if(up)B.box(.075*s,.34*s,.085*s,{x:q[0],y:y+.68*s,z:q[1],ry,rz:o.pose==='point'?-d*1.2:-d*.25,c:sleeve});else B.box(.075*s,.32*s,.085*s,{x:q[0],y:y+.42*s,z:q[1],ry,c:sleeve})}
  if(o.pose==='clip'){q=P(0,.13);B.box(.16*s,.2*s,.02*s,{x:q[0],y:y+.47*s,z:q[1],ry,rx:-.5,c:'#f8fafc'})}
  q=P(0,0);B.sphere(.08*s,{x:q[0],y:y+.84*s,z:q[1],c:'#d6a57a',ws:10,hs:8});B.sphere(.092*s,{x:q[0],y:y+.885*s,z:q[1],sy:.62,c:h,ws:12,hs:6});
  q=P(0,.05);B.box(.2*s,.02*s,.22*s,{x:q[0],y:y+.865*s,z:q[1],ry,c:h})}
function personGeo(o){const B=new BM3D.Builder();personInto(B,0,0,o);return B.build()}
function lamp(B,x,z,h,ry){h=h||3;B.cyl(.05,h,{x,z,c:PAL.steelD,seg:6});const q=rotp(x,z,ry||0,.35,0);B.box(.75,.06,.06,{x:(x+q[0])/2,y:h-.05,z:(z+q[1])/2,ry:ry||0,c:PAL.steelD});B.box(.32,.08,.18,{x:q[0],y:h-.14,z:q[1],ry:ry||0,c:'#fff7d6',e:1.5})}
function carInto(B,x,z,o){o=o||{};const ry=o.ry||0,c=o.c||'#e2e8f0',s=o.s||1,P=(dx,dz)=>rotp(x,z,ry,dx*s,dz*s);let q=P(0,0);
  B.box(1.25*s,.32*s,.6*s,{x:q[0],y:.12*s,z:q[1],ry,c});q=P(-.08,0);B.box(.72*s,.26*s,.54*s,{x:q[0],y:.44*s,z:q[1],ry,c:PAL.glassD,e:.25});
  for(const dx of[-.4,.4])for(const dz of[-.3,.3]){q=P(dx,dz);B.box(.24*s,.24*s,.08*s,{x:q[0],y:0,z:q[1],ry,c:PAL.tire})}
  if(o.bar){q=P(-.08,0);B.box(.5*s,.06*s,.5*s,{x:q[0],y:.7*s,z:q[1],ry,c:'#f59e0b',e:1.4})}
  q=P(.63,0);B.box(.03*s,.06*s,.5*s,{x:q[0],y:.26*s,z:q[1],ry,c:'#fff7d6',e:1.3})}
function forkliftInto(B,x,z,o){o=o||{};const ry=o.ry||0,P=(dx,dz)=>rotp(x,z,ry,dx,dz);let q=P(0,0);const y=o.y||0;
  B.box(.9,.5,.6,{x:q[0],y:y+.15,z:q[1],ry,c:PAL.amber});q=P(-.2,0);B.box(.42,.5,.56,{x:q[0],y:y+.65,z:q[1],ry,c:PAL.glassD,e:.3});B.box(.46,.04,.6,{x:q[0],y:y+1.15,z:q[1],ry,c:'#1f2937'});
  q=P(.5,0);B.box(.06,1.15,.5,{x:q[0],y:y+.1,z:q[1],ry,c:'#374151'});q=P(.78,0);B.box(.55,.05,.42,{x:q[0],y:y+.3,z:q[1],ry,c:'#374151'});
  if(o.load!==false){q=P(.8,0);B.box(.58,.45,.55,{x:q[0],y:y+.35,z:q[1],ry,c:PAL.wood})}
  for(const dx of[-.3,.3])for(const dz of[-.3,.3]){q=P(dx,dz);B.box(.26,.26,.08,{x:q[0],y,z:q[1],ry,c:PAL.tire})}}
function crate(B,x,y,z,s,c){s=s||.7;B.box(s,s*.8,s,{x,y,z,c:c||PAL.wood});for(const k of[-1,1])B.box(s*1.02,.05,s*1.02,{x,y:y+(k<0?.05:s*.75),z,c:'#8a5a2b'});B.box(s*.28,s*.2,.01,{x,y:y+s*.3,z:z+s/2+.006,c:'#111827'})}
function barrier(B,x0,z0,x1,z1,n){const L=Math.hypot(x1-x0,z1-z0),ry=-Math.atan2(z1-z0,x1-x0);for(let i=0;i<=n;i++){const t=i/n;B.box(.08,.55,.08,{x:x0+(x1-x0)*t,z:z0+(z1-z0)*t,c:i%2?'#f8fafc':'#ef4444'})}
  for(const y of[.32,.48])for(let i=0;i<n;i++){const t=(i+.5)/n;B.box(L/n,.05,.03,{x:x0+(x1-x0)*t,y,z:z0+(z1-z0)*t,ry,c:i%2?'#f8fafc':'#ef4444',e:.15})}}
function tractorGeo(c){const B=new BM3D.Builder();B.box(.7,.48,.5,{x:.55,y:.1,c:c||'#f59e0b'});B.box(.4,.3,.48,{x:.6,y:.58,c:PAL.glassD,e:.3});B.box(1.5,.1,.48,{x:-.4,y:.18,c:'#334155'});
  container(B,-.45,.28,0,1.35,PAL.containers[2]);for(const x of[.6,-.2,-.9])for(const z of[-.22,.22])B.box(.2,.2,.07,{x,y:0,z,c:PAL.tire});return B.build()}
function tugGeo(){const B=new BM3D.Builder();B.part(G.extrude([[-.9,-.32],[.6,-.32],[.95,0],[.6,.32],[-.9,.32]],.32,{axis:'y'}),{y:-.1,c:'#b91c1c'});B.box(.7,.32,.46,{x:-.1,y:.22,c:PAL.white});B.box(.72,.1,.48,{x:-.1,y:.42,c:PAL.glass,e:.8});
  B.cyl(.07,.3,{x:-.3,y:.54,c:'#111827',seg:8});return B.build()}
function personWalkers(list,s){return list.map((w,i)=>Object.assign({s,vest:VESTS[i%4],helm:HELMS[i%4],speed:.35},w))}
W.personGeo=personGeo;

const DETAIL={
 factory(B){crate(B,-2.55,0,2.35,.72);crate(B,-1.75,0,2.35,.72,'#a8743f');crate(B,-2.15,.6,2.35,.66);crate(B,-3.2,0,1.95,.5);
   for(let i=0;i<4;i++)B.box(1.3,.05,.55,{x:-.6,y:.05+i*.055,z:-3.05,c:i%2?'#94a3b8':'#64748b'});
   for(const z of[1.75,2.0])hcyl(B,.07,1.5,{x:-.2,y:.08+(z-1.75)*.4,z:z+.95,axis:'x',c:PAL.steel,seg:8});
   personInto(B,2.95,2.75,{ry:-1.2,vest:'#f97316',helm:'#ffffff'});personInto(B,.0,3.0,{ry:-.4,pose:'wave',vest:'#facc15'});personInto(B,3.7,.0,{ry:-.6,pose:'clip',vest:'#84cc16',helm:'#38bdf8'});
   lamp(B,-4.0,-.2,3.2,0);lamp(B,4.0,2.9,3.2,PI);carInto(B,3.3,-2.9,{c:'#94a3b8'});carInto(B,1.9,-2.95,{c:'#e2e8f0'})},
 truck(B){for(const s of[-1,1]){for(let i=0;i<11;i++)B.box(.06,.4,.06,{x:-5+i,z:s*1.5,c:'#94a3b8'});B.box(10.2,.07,.05,{y:.3,z:s*1.5,c:'#cbd5e1',e:.1})}
   for(const s of[-1,1])B.box(.14,2.4,.14,{x:-3.8,z:s*1.62,c:PAL.steelD});B.box(.12,.12,3.4,{x:-3.8,y:2.35,c:PAL.steelD});B.box(.06,.55,1.6,{x:-3.8,y:2.45,z:.6,c:'#15803d',e:.25});B.box(.065,.06,1.4,{x:-3.8,y:2.75,z:.6,c:'#f8fafc',e:.6});
   B.box(.08,1.0,.08,{x:3.5,z:-2.0,c:PAL.steelD});B.box(.08,1.0,.08,{x:4.3,z:-2.0,c:PAL.steelD});B.box(1.1,.7,.06,{x:3.9,y:1.0,z:-2.0,c:'#facc15',e:.15});B.box(.8,.08,.07,{x:3.9,y:1.4,z:-2.0,c:'#111827'});
   lamp(B,-1.6,-1.8,2.8,PI/2);lamp(B,2.2,1.8,2.8,-PI/2);personInto(B,4.4,1.95,{ry:-1.6,pose:'wave',vest:'#f97316',s:.95})},
 warehouse(B){for(const x of[-3.6,3.6])B.box(.1,2.15,.1,{x,y:.55,z:2.6,c:PAL.steelD});B.box(7.6,.08,1.5,{y:2.7,z:2.0,c:PAL.roof});B.box(7.6,.05,.04,{y:2.66,z:2.74,c:PAL.cyan,e:1});
   container(B,3.85,.08,-.2,2.4,PAL.containers[5],{ry:PI/2});B.box(.62,.66,2.55,{x:3.85,y:.06,z:-.2,c:'#ea580c',e:.12});for(const z of[-1.2,-.2,.8])B.box(.64,.06,.08,{x:3.85,y:.45,z,c:'#fde047',e:.6});
   personInto(B,-1.9,2.15,{y:.55,ry:-.3,pose:'clip',vest:'#facc15'});personInto(B,-.6,2.25,{y:.55,ry:.5,vest:'#f97316'});lamp(B,-4.1,1.0,3.2,0)},
 port(B){B.box(1.5,.04,.8,{x:3.25,y:.06,z:.45,c:'#374151'});for(const z of[.05,.85])B.box(1.5,.06,.06,{x:3.25,y:.07,z,c:'#facc15',e:.6});
   B.box(.5,.6,.45,{x:3.95,y:.06,z:-.55,c:PAL.white});B.box(.52,.16,.47,{x:3.95,y:.4,z:-.55,c:PAL.glass,e:.7});
   B.box(1.1,.5,.55,{x:1.95,y:.08,z:-1.35,c:'#ca8a04'});B.box(.4,.35,.5,{x:1.7,y:.58,z:-1.35,c:PAL.glassD,e:.3});B.box(1.5,.12,.12,{x:2.4,y:.75,z:-1.35,rz:.35,c:'#a16207'});container(B,3.0,.95,-1.35,1.1,PAL.containers[4]);
   personInto(B,-3.0,2.25,{s:.5,ry:.3,vest:'#f97316'});personInto(B,.45,2.25,{s:.5,ry:-.5,pose:'wave',vest:'#facc15'});personInto(B,3.35,1.1,{s:.5,ry:-1.6,pose:'clip',vest:'#84cc16',helm:'#ffffff'})},
 site(B){barrier(B,-.6,3.35,3.4,3.35,8);barrier(B,3.4,3.35,3.4,1.0,5);
   B.box(1.7,.75,.8,{x:.6,z:-2.25,c:PAL.white});for(const dx of[-.45,.15])B.box(.38,.26,.02,{x:.6+dx,y:.36,z:-1.84,c:PAL.glass,e:.7});B.box(.3,.55,.02,{x:1.2,y:.04,z:-1.84,c:'#334155'});
   for(let i=0;i<5;i++)B.box(.04,3.6,.04,{x:-.6,z:-2.9+i*.65,c:'#94a3b8'});for(let k=1;k<5;k++)B.box(.04,.04,2.7,{x:-.6,y:k*.85,z:-1.6,c:'#94a3b8'});for(let k=1;k<5;k++)B.box(.25,.03,2.7,{x:-.48,y:k*.85,z:-1.6,c:'#a16207'});
   personInto(B,.2,1.25,{ry:-.8,pose:'clip',vest:'#38bdf8',helm:'#ffffff'});personInto(B,3.1,1.35,{ry:-2.2,pose:'wave',vest:'#f97316'});personInto(B,.05,3.0,{ry:-.2,vest:'#facc15'});personInto(B,2.6,3.0,{ry:-2.8,vest:'#84cc16'});
   forkliftInto(B,1.9,.2,{ry:-2.6});lamp(B,-4.0,3.0,3.2,0)},
 customs(B){for(let i=0;i<2;i++){const tx=-3.6+i*2.2;B.box(1.6,.6,.7,{x:tx,y:.06,z:2.2,c:PAL.containers[i+2]});B.box(.55,.7,.72,{x:tx+1.1,y:.06,z:2.2,c:PAL.white});B.box(.06,.3,.6,{x:tx+1.38,y:.45,z:2.2,c:PAL.glassD,e:.3})}
   personInto(B,1.2,.9,{ry:-1.2,pose:'point',vest:'#1d4ed8',helm:'#1e3a8a'});personInto(B,.5,.6,{ry:-.6,pose:'clip',vest:'#1d4ed8',helm:'#1e3a8a'});carInto(B,3.4,-.8,{c:'#1d4ed8',bar:true})},
 train(B){B.box(10,.3,1.2,{y:.0,z:-1.6,c:PAL.concrete});for(const x of[-3.5,1.5])for(const z of[-1.25,1.25]){B.box(.18,2.8,.18,{x,z,c:PAL.crane})}
   for(const x of[-3.5,1.5])B.box(.24,.24,2.8,{x,y:2.8,c:PAL.crane});B.box(5.2,.28,.3,{x:-1,y:2.8,z:-1.25,c:PAL.crane});B.box(5.2,.28,.3,{x:-1,y:2.8,z:1.25,c:PAL.crane});
   for(const x of[-4.6,4.6]){B.cyl(.05,1.6,{x,z:.9,c:'#334155',seg:6});B.box(.2,.35,.12,{x,y:1.5,z:.9,c:'#111827'});B.box(.1,.1,.02,{x,y:1.7,z:.97,c:'#22c55e',e:1.6})}
   personInto(B,-1.2,-1.6,{y:.3,s:.8,pose:'clip',vest:'#facc15'});personInto(B,2.6,-1.5,{y:.3,s:.8,vest:'#f97316'});lamp(B,0,-2.3,3,PI/2)},
 plane(B){for(let i=0;i<3;i++)B.box(.6,.5,.6,{x:-.8+i*.75,z:1.6,c:i%2?'#cbd5e1':'#94a3b8'});B.box(1.0,.3,.55,{x:-2.4,y:0,z:1.5,c:'#f59e0b'});personInto(B,.9,1.7,{s:.8,pose:'wave',vest:'#f97316'});personInto(B,-1.6,1.9,{s:.8,pose:'clip',vest:'#facc15'})},
 ship(B){},generic(B){}};
W.DETAIL=DETAIL;

/* ───── models (origin = platform top centre, +x = flow direction) ───── */
const M={};
M.factory=function(){const B=new BM3D.Builder();
  B.box(8.4,.08,6.6,{y:0,c:PAL.concrete2});
  // main hall + sawtooth roof with north-light glazing
  B.box(6.2,3.0,4.0,{x:-.8,z:-.6,c:PAL.wall});
  B.box(6.26,.18,4.06,{x:-.8,y:2.94,z:-.6,c:PAL.roof});
  for(let i=0;i<4;i++){const x0=-3.9+i*1.55;B.prism([[0,0],[1.55,0],[1.55,.95]],4.0,{x:x0,y:3.1,z:-2.6,c:PAL.roof});B.box(.06,.78,3.9,{x:x0+1.53,y:3.18,z:-.6,c:PAL.glass,e:.85})}
  // facade details: brand light strip, roller doors
  B.box(6.24,.16,.05,{x:-.8,y:2.35,z:1.42,c:PAL.cyan,e:1});
  for(const dx of[-2.8,-1.2])B.box(1.15,1.75,.06,{x:dx,y:0,z:1.42,c:'#1d2733'});
  // office block with glazing bands
  B.box(2.3,2.5,2.4,{x:3.35,z:1.3,c:PAL.wall2});B.box(2.36,.12,2.46,{x:3.35,y:2.5,z:1.3,c:PAL.roof});
  for(const y of[.75,1.55])B.box(2.34,.32,2.44,{x:3.35,y,z:1.3,c:PAL.glass,e:.8});
  // chimneys with warning bands
  for(const [x,z,r,h] of[[-3.3,-2.35,.3,5.6],[-2.4,-2.45,.24,4.7]]){B.cyl(r,h,{x,z,c:PAL.steel,seg:12,rt:r*.86});B.cyl(r*.92,.28,{x,y:h-.75,z,c:PAL.red,seg:12,e:.25});B.cyl(r*.88,.12,{x,y:h-.05,z,c:'#2b3440',seg:12})}
  // finished boiler on saddles in the yard + yard gantry crane
  B.add(boilerGeo({r:.72,len:3.0}),M4.trs([1.05,0,2.15],[0,0,0],[1,1,1]));
  for(const [x,z] of[[-1.05,1.15],[3.15,1.15],[-1.05,3.15],[3.15,3.15]])B.box(.2,3.3,.2,{x,z,c:PAL.crane,e:.08});
  for(const z of[1.15,3.15])B.box(4.4,.3,.24,{x:1.05,y:3.3,z,c:PAL.crane,e:.1});
  B.box(.5,.32,2.2,{x:1.05,y:3.3,z:2.15,c:'#d9480f'});
  // fence posts + trees
  for(let i=0;i<9;i++)B.box(.06,.45,.06,{x:-4.1+i*1.02,z:3.25,c:PAL.steelD});
  tree(B,4.0,-2.6,1);tree(B,3.1,-2.9,.75);DETAIL.factory(B);
  return{geo:B.build(),walkers:personWalkers([{path:[[-2.8,1.8],[-2.2,1.7],[-1.3,1.9]]},{path:[[1.6,-.2],[1.6,.5]],speed:.25}],1),fx:[{t:'weld',p:[-2.8,.5,1.48]},{t:'smoke',p:[-3.3,5.7,-2.35]},{t:'smoke',p:[-2.4,4.8,-2.45]},{t:'beacon',p:[1.05,3.55,2.15],c:'#ff6b3d'}]}};
M.truck=function(o){o=o||{};const B=new BM3D.Builder();
  // road strip across the platform
  B.box(10.4,.05,2.3,{y:0,c:PAL.asphalt});for(let i=0;i<7;i++)B.box(.7,.02,.09,{x:-4.5+i*1.5,y:.05,z:0,c:'#e2e8f0',e:.35});
  for(const s of[-1,1])B.box(10.4,.06,.1,{y:.03,z:s*1.12,c:PAL.amber,e:.45});
  tree(B,-3.4,-2.7,.9);tree(B,-1.2,-3.0,.75);tree(B,2.8,2.9,.95);tree(B,3.9,-3.0,.8);tree(B,-3.8,2.6,.7);DETAIL.truck(B);
  return{geo:B.build(),fx:[],moving:'truck',cargo:o.cargo||'boiler'}};
function truckGeo(cargo,cabC){const B=new BM3D.Builder();
  B.box(6.6,.3,1.25,{x:-.4,y:.42,c:'#1f2933'});
  // cab
  B.box(1.55,1.45,1.75,{x:2.35,y:.55,c:cabC||PAL.white});B.box(.06,.62,1.55,{x:3.14,y:1.18,c:PAL.glassD,e:.35});B.box(1.2,.42,1.6,{x:2.25,y:2.0,c:cabC||PAL.white});
  B.box(.05,.14,1.5,{x:3.16,y:.78,c:PAL.amber,e:1.2});for(const z of[-.62,.62])B.box(.1,.12,.12,{x:2.25,y:2.48,z,c:PAL.amber,e:1.4});
  B.box(1.6,.12,1.78,{x:2.35,y:1.45,c:PAL.teal,e:.45});
  // lowbed trailer
  B.box(4.7,.22,2.0,{x:-1.25,y:.62,c:'#46525e'});B.box(.4,.5,1.4,{x:1.05,y:.62,c:'#3a4652'});
  for(const x of[2.55,1.15,-1.9,-2.7,-3.5])for(const z of[-.7,.7]){hcyl(B,.4,.3,{x,y:.4,z,axis:'z',c:PAL.tire,seg:14});hcyl(B,.18,.32,{x,y:.4,z,axis:'z',c:'#8a96a3',seg:10})}
  if(cargo==='container'){container(B,-1.25,.84,0,3.9,PAL.containers[1]);B.box(3.92,.02,.5,{x:-1.25,y:1.12,z:0,c:'#ffffff',e:.2})}
  else{B.add(boilerGeo({r:.72,len:3.3}),M4.trs([-1.25,.66,0],[0,0,0],[1,1,1]));for(const x of[-2.6,.1])B.box(.06,1.7,2.05,{x,y:.7,c:'#fbbf24',e:.3})}
  return B.build()}
W.truckGeo=truckGeo;
M.warehouse=function(){const B=new BM3D.Builder();
  B.box(8.6,.08,6.8,{c:PAL.concrete2});
  B.box(7.0,2.9,4.4,{z:-.9,c:PAL.wall});
  B.prism([[-3.65,0],[3.65,0],[3.65,.15],[0,1.35],[-3.65,.15]],4.7,{y:2.9,z:-3.25,c:PAL.roof});
  B.box(7.05,.12,.05,{y:2.55,z:1.33,c:PAL.cyan,e:1});
  for(const x of[-2.2,0,2.2]){B.box(1.5,2.0,.06,{x,z:1.33,c:'#1b2430'});for(let k=0;k<5;k++)B.box(1.48,.03,.07,{x,y:.25+k*.38,z:1.34,c:'#2c3947'})}
  B.box(7.4,.55,1.4,{y:0,z:2.0,c:PAL.concrete});
  // pallets and crates
  for(let i=0;i<4;i++)for(let j=0;j<2;j++){B.box(.85,.12,.85,{x:-3.4+i*1.05,y:.55,z:2.15+j*.2-.1,c:'#8a5a2b'});B.box(.75,.55,.75,{x:-3.4+i*1.05,y:.67,z:2.1,c:PAL.wood})}
  // two parked containers
  container(B,2.4,.08,3.05,2.6,PAL.containers[2]);container(B,2.4,.6,3.05,2.6,PAL.containers[0]);
  tree(B,4.0,-2.8,.9);tree(B,-4.1,-2.7,.8);DETAIL.warehouse(B);
  return{geo:B.build(),walkers:personWalkers([{path:[[-3.3,2.1],[-1.2,2.1]],y:.55}],1),fx:[{t:'beacon',p:[0,4.4,-.9],c:'#22d3ee'}],moving:'forklift'}};
M.port=function(o){o=o||{};const B=new BM3D.Builder();
  // quay apron (water side is +z)
  B.box(9.4,.06,5.6,{z:-.3,c:PAL.concrete});B.box(9.8,.16,.25,{y:0,z:2.55,c:'#e2e8f0',e:.15});
  for(let i=0;i<8;i++)B.cyl(.1,.22,{x:-4.4+i*1.25,y:.1,z:2.35,c:'#111827',seg:8});
  // container yard blocks
  for(let bx=0;bx<3;bx++)for(let row=0;row<3;row++){const tiers=1+Math.floor(rnd()*3);for(let t=0;t<tiers;t++)container(B,-3.6+bx*2.15,.1+t*.53,-3.0+row*.62,1.95,PAL.containers[Math.floor(rnd()*PAL.containers.length)])}
  // RTG over the yard
  for(const [x,z] of[[-4.75,-3.45],[-4.75,-1.4],[-2.45,-3.45],[-2.45,-1.4]])B.box(.16,2.4,.16,{x,z,c:PAL.white});for(const x of[-4.75,-2.45])B.box(.24,.26,2.3,{x,y:2.4,z:-2.42,c:PAL.white});B.box(2.5,.26,.3,{x:-3.6,y:2.4,z:-2.42,c:'#e11d48'});
  // two ship-to-shore cranes (boom out over the water)
  for(const cx of[-1.4,2.4]){for(const [dx,dz] of[[-.8,.6],[.8,.6],[-.8,2.3],[.8,2.3]])B.box(.2,4.0,.2,{x:cx+dx,y:.1,z:dz,c:PAL.crane,e:.06});
    B.box(1.8,.24,.24,{x:cx,y:4.1,z:.6,c:PAL.crane});B.box(1.8,.24,.24,{x:cx,y:4.1,z:2.3,c:PAL.crane});
    for(const dx of[-.55,.55])B.box(.24,.24,8.4,{x:cx+dx,y:4.35,z:2.5,c:PAL.crane,e:.06});
    B.box(1.35,.75,1.3,{x:cx,y:4.55,z:.4,c:PAL.white});B.box(1.37,.16,.06,{x:cx,y:4.95,z:1.06,c:PAL.cyan,e:1});
    for(const dx of[-.55,.55]){B.box(.16,2.4,.16,{x:cx+dx,y:4.55,z:1.4,rx:.18,c:PAL.crane});}
    B.box(.07,.07,5.6,{x:cx,y:6.05,z:3.4,rx:-.37,c:'#6b7280'});B.box(.07,.07,3.0,{x:cx,y:6.3,z:.2,rx:.6,c:'#6b7280'});
    B.box(.18,.18,.18,{x:cx,y:4.52,z:6.6,c:PAL.red,e:1.4})}
  // terminal building + control tower, gate
  B.box(2.0,1.4,1.4,{x:3.0,z:-2.2,c:PAL.wall2});B.box(2.04,.3,1.44,{x:3.0,y:.85,z:-2.2,c:PAL.glass,e:.8});
  B.cyl(.32,3.2,{x:4.4,z:-1.9,c:PAL.wall2,seg:10});B.cyl(.62,.55,{x:4.4,y:3.2,z:-1.9,c:PAL.glass,seg:10,e:.9});B.cyl(.68,.1,{x:4.4,y:3.75,z:-1.9,c:PAL.roof,seg:10});
  for(const z of[-.1,.9])B.box(.12,.9,.12,{x:4.6,z,c:PAL.steelD});B.box(.08,.08,1.5,{x:4.6,y:.75,z:.4,c:'#ef4444',e:.6});
  // light masts
  for(const [x,z] of[[-4.6,-.2],[.5,-3.5],[4.6,1.6]]){B.cyl(.06,3.6,{x,z,c:PAL.steelD,seg:6});B.box(.5,.12,.3,{x,y:3.6,z,c:'#fff7d6',e:1.6})}
  DETAIL.port(B);
  return{walkers:personWalkers([{path:[[-2.0,2.2],[-.6,2.2]],speed:.2},{path:[[4.2,.1],[4.2,.9]],speed:.18}],.5),tractors:true,geo:B.build(),fx:[{t:'glow',p:[-4.6,3.75,-.2],c:'#ffe7b0',s:.55},{t:'glow',p:[.5,3.75,-3.5],c:'#ffe7b0',s:.55},{t:'glow',p:[4.6,3.75,1.6],c:'#ffe7b0',s:.55}],moving:'sts',import:!!o.import}};
function shipGeo(o){o=o||{};const L=o.len||9.4,Bm=o.beam||2.3;const B=new BM3D.Builder();const h=L/2;
  const outline=[[-h,-Bm/2],[h*.62,-Bm/2],[h*.9,-Bm*.3],[h,0],[h*.9,Bm*.3],[h*.62,Bm/2],[-h,Bm/2],[-h-.25,Bm*.3],[-h-.25,-Bm*.3]];
  B.part(G.extrude(outline,.36,{axis:'y'}),{y:-.2,c:PAL.boot});
  B.part(G.extrude(outline,1.0,{axis:'y'}),{y:.16,c:o.hull||PAL.hull});
  B.part(G.extrude(outline.map(p=>[p[0]*.985,p[1]*.94]),.06,{axis:'y'}),{y:1.16,c:'#2b3a52'});
  B.box(L*.98,.05,.03,{x:-.1,y:.9,z:Bm/2+.01,c:'#e2e8f0',e:.15});B.box(L*.98,.05,.03,{x:-.1,y:.9,z:-Bm/2-.01,c:'#e2e8f0',e:.15});
  // superstructure (bridge) aft
  B.box(1.25,1.9,Bm*.84,{x:-h+.95,y:1.2,c:PAL.white});B.box(1.27,.22,Bm*.86,{x:-h+.95,y:2.55,c:PAL.glass,e:.9});B.box(1.6,.1,Bm*.98,{x:-h+.95,y:2.86,c:PAL.white});
  B.box(.55,.9,.6,{x:-h+.45,y:3.0,c:'#d9480f'});B.box(.57,.12,.62,{x:-h+.45,y:3.75,c:'#111827'});
  // containers on deck
  if(o.containers!==false){const bays=Math.floor((L*.68)/1.02);for(let b=0;b<bays;b++)for(let r=0;r<3;r++){const tiers=1+Math.floor(rnd()*3);for(let t=0;t<tiers;t++)container(B,-h+2.2+b*1.02,1.2+t*.53,(r-1)*.66,.96,PAL.containers[Math.floor(rnd()*PAL.containers.length)])}}
  B.cyl(.05,1.5,{x:h-.6,y:1.2,c:PAL.steelD,seg:6});B.box(.12,.12,.12,{x:h-.6,y:2.7,c:'#22c55e',e:1.6});
  return B.build()}
W.shipGeo=shipGeo;
M.ship=function(){return{geo:null,fx:[],water:true,moving:'ship'}};
M.customs=function(){const B=new BM3D.Builder();
  B.box(9.0,.08,6.6,{c:PAL.concrete2});B.box(9.0,.05,1.9,{z:1.8,c:PAL.asphalt});
  B.box(4.2,2.1,2.4,{x:-1.6,z:-1.6,c:PAL.wall2});B.box(4.3,.22,2.5,{x:-1.6,y:2.1,z:-1.6,c:PAL.roof});
  for(let i=0;i<5;i++)B.cyl(.13,1.9,{x:-3.4+i*.9,z:-.25,c:'#e5e7eb',seg:8});B.box(4.4,.2,.9,{x:-1.6,y:1.9,z:-.45,c:'#e5e7eb'});
  B.box(4.25,.26,2.45,{x:-1.6,y:1.2,z:-1.6,c:PAL.glass,e:.75});
  // flag
  B.cyl(.05,3.6,{x:2.8,z:-2.4,c:PAL.steel,seg:6});B.box(1.0,.6,.03,{x:3.3,y:3.0,z:-2.4,c:'#1d4ed8',e:.25});
  // scanner arch + barrier
  for(const x of[1.0,3.2])B.box(.3,2.6,.3,{x,z:1.8,c:PAL.white});B.box(2.5,.4,.36,{x:2.1,y:2.6,z:1.8,c:PAL.white});B.box(2.2,.08,.08,{x:2.1,y:2.5,z:1.6,c:PAL.cyan,e:1.4});
  B.box(.2,.8,.2,{x:-.4,z:1.0,c:'#334155'});B.box(1.9,.08,.08,{x:.5,y:.75,z:1.0,c:'#ef4444',e:.8});
  tree(B,4.0,-2.5,.8);tree(B,-4.0,2.6,.8);DETAIL.customs(B);
  return{geo:B.build(),fx:[{t:'beacon',p:[2.1,2.75,1.8],c:'#22d3ee'}],moving:'scanner'}};
M.site=function(){const B=new BM3D.Builder();
  B.box(8.8,.08,6.8,{c:'#536150'});
  // boiler house + chimney + conveyor
  B.box(3.0,4.0,3.0,{x:-2.2,z:-1.5,c:PAL.wall});B.box(3.1,.22,3.1,{x:-2.2,y:4.0,z:-1.5,c:PAL.roof});
  for(const y of[1.2,2.6])B.box(3.04,.22,3.04,{x:-2.2,y,z:-1.5,c:PAL.glass,e:.7});
  B.cyl(.42,7.0,{x:-3.9,z:-2.9,c:PAL.steel,seg:12,rt:.36});B.cyl(.4,.3,{x:-3.9,y:6.1,z:-2.9,c:PAL.red,seg:12,e:.3});
  B.box(3.6,.18,.5,{x:-.2,y:3.4,z:-2.6,rz:-.42,c:PAL.steelD});
  // palm oil storage tanks
  for(const [x,z] of[[2.9,-2.6],[2.9,-.3]]){B.cyl(1.0,2.0,{x,z,c:'#b6c1cb',seg:20});B.sphere(1.0,{x,y:2.0,z,sy:.28,c:'#c9d2da',ws:18,hs:8});B.cyl(1.02,.1,{x,y:1.4,z,c:PAL.teal,seg:20,e:.4})}
  // foundation plinth for the new boiler
  B.box(3.8,.42,2.2,{x:1.0,z:2.2,c:PAL.concrete});for(const x of[-.4,2.4])B.box(.22,.06,2.0,{x,y:.42,z:2.2,c:PAL.amber,e:.6});
  // mobile crane (carrier + outriggers + slewing deck); boom and load are animated
  B.box(3.6,.9,1.5,{x:-2.3,y:.35,z:2.4,c:PAL.amber,e:.06});B.box(1.0,1.0,1.5,{x:-.2,y:.35,z:2.4,c:PAL.white});
  for(const x of[-3.6,-1.0])for(const s of[-1,1])B.box(.18,.18,1.6,{x,y:.4,z:2.4+s*1.2,c:'#334155'});
  for(const x of[-3.6,-2.9,-1.6,-.6])for(const s of[-1,1])hcyl(B,.36,.28,{x,y:.36,z:2.4+s*.72,axis:'z',c:PAL.tire,seg:12});
  B.box(1.6,.7,1.3,{x:-2.6,y:1.25,z:2.4,c:PAL.amber});
  palm(B,4.2,2.6,1);palm(B,-4.3,.6,.9);palm(B,4.1,1.3,.8);DETAIL.site(B);
  return{geo:B.build(),walkers:personWalkers([{path:[[1.6,-1.6],[2.2,-1.0],[1.0,-.9]],speed:.22}],1),fx:[{t:'steam',p:[-3.9,7.05,-2.9]}],moving:'sitecrane'}};
function planeGeo(){const B=new BM3D.Builder();hcyl(B,.55,6.4,{y:1.2,c:PAL.white,seg:16});B.sphere(.55,{x:3.2,y:1.2,sx:1.4,c:PAL.white});B.sphere(.55,{x:-3.2,y:1.25,sx:1.2,c:PAL.white});
  B.box(1.4,.1,7.2,{x:.2,y:1.05,c:'#cbd5e1'});B.box(.9,.08,2.6,{x:-2.8,y:1.3,c:'#cbd5e1'});B.box(1.1,1.3,.08,{x:-2.9,y:1.4,c:PAL.teal,e:.3});
  for(const z of[-1.6,1.6])hcyl(B,.26,.9,{x:.5,y:.75,z,c:'#94a3b8',seg:12});B.box(2.2,.16,.6,{x:2.2,y:1.45,c:PAL.glassD,e:.4});return B.build()}
M.plane=function(){const B=new BM3D.Builder();B.box(10,.06,3,{c:PAL.asphalt});for(let i=0;i<6;i++)B.box(.8,.02,.12,{x:-4+i*1.6,y:.06,c:'#f8fafc',e:.5});
  B.box(3.4,1.8,2.2,{x:-2.4,z:-2.6,c:PAL.wall2});B.box(3.44,.3,2.24,{x:-2.4,y:1.3,z:-2.6,c:PAL.glass,e:.8});
  B.add(planeGeo(),M4.trs([1,0,0],[0,0,0],[1,1,1]));tree(B,4,-2.8,.8);DETAIL.plane(B);return{geo:B.build(),fx:[]}};
M.train=function(){const B=new BM3D.Builder();B.box(10,.08,4,{c:PAL.concrete2});for(const z of[-.45,.45])B.box(10,.08,.08,{y:.1,z,c:'#9ca3af'});for(let i=0;i<14;i++)B.box(.18,.06,1.3,{x:-4.8+i*.74,y:.06,c:'#5b4636'});
  B.box(2.4,1.5,1.2,{x:3.2,y:.3,c:PAL.amber});B.box(1.0,.5,1.22,{x:3.7,y:1.6,c:PAL.glassD,e:.4});
  for(const x of[.6,-2.0,-4.4]){B.box(2.4,.18,1.1,{x,y:.32,c:'#334155'});container(B,x,.5,0,2.2,PAL.containers[Math.floor(rnd()*10)])}DETAIL.train(B);return{geo:B.build(),fx:[{t:'beacon',p:[-1,3.2,-1.25],c:'#f59e0b'}]}};
M.generic=function(){const B=new BM3D.Builder();B.part(G.cyl(2.2,2.6,.5,6,{flat:true}),{c:'#22303f',ry:PI/6});B.part(G.cyl(1.6,2.0,.4,6,{flat:true}),{y:.5,c:'#2c3d50',ry:PI/6});
  for(let i=0;i<6;i++){const a=i/6*PI*2;B.box(.5,.35+rnd()*.8,.5,{x:Math.cos(a)*3.6,z:Math.sin(a)*3.6,c:PAL.containers[i%10]})}
  return{geo:B.build(),fx:[],moving:'holo'}};
W.models=M;

/* scene type inference for stages (built-in and added later) */
W.SCENES=['factory','truck','warehouse','port','ship','customs','site','plane','train','generic'];
W.sceneFor=function(name,code){const n=String(name||'').toLowerCase();
  const def={'01':'factory','02':'truck','03':'warehouse','04':'port','05':'ship','06':'port','07':'truck','08':'site'};
  if(/\bair|flight|airport|awb/.test(n))return'plane';
  if(/\brail|train|railway/.test(n))return'train';
  if(/sea|ocean|vessel|ship|marine|coastal|barge|freight/.test(n)&&!/inland|truck|road/.test(n))return'ship';
  if(/port|terminal|wharf|jetty|harbou?r/.test(n))return'port';
  if(/custom|clearance|permit|inspection|border/.test(n))return'customs';
  if(/store|storage|warehouse|depot|yard|consolidat|cfs/.test(n))return'warehouse';
  if(/site|install|erect|commission|operation/.test(n))return'site';
  if(/factory|pack|crat|plant|manufactur|origin/.test(n))return'factory';
  if(/deliver|inland|transport|truck|haul|road|lorry|trucking/.test(n))return'truck';
  return def[code]||'generic'};

/* particle helpers */
function smokeSprites(p,n,o){o=o||{};const list=[];for(let i=0;i<n;i++)list.push({pos:p,vel:[(rnd()-.5)*.25+(o.wind||.25),.75+rnd()*.35,(rnd()-.5)*.25],size:o.size||.35,grow:o.grow||1.5,seed:i/n,life:o.life||4.2,color:o.color||'#9fb2c4',alpha:o.alpha||.55});return list}
W.smokeSprites=smokeSprites;

/* Build one station: platform + model + live parts. Returns a controller. */
W.station=function(eng,type,o){o=o||{};const theme=o.theme||W.themes.dark;W.seed(o.seed||7);const grp=eng.group();const accent=o.color||'#22d3ee';const calm=!!theme.calm;
  const plat=eng.mesh(platformGeo(theme),{type:'std',color:'#ffffff',rim:calm?.05:.25,noClay:calm});plat.pickable=true;grp.add(plat);
  const rim=eng.mesh(platformRimGeo(),{type:'std',color:accent,emissive:accent,emissiveK:calm?.22:.9,rim:0,noClay:true});grp.add(rim);
  const lift=eng.group();lift.position=[0,.72,0];grp.add(lift);
  const def=(M[type]||M.generic)(o);const parts={grp,plat,rim,lift,anims:[],accent};
  if(def.geo){const mm=eng.mesh(def.geo,{type:'std',color:'#ffffff'});lift.add(mm);parts.model=mm}
  // effects
  const sprites=[];
  for(const f of def.fx||[]){if(f.t==='smoke')sprites.push(...smokeSprites(f.p,14,{color:theme.label==='light'?'#cfd8e0':'#9fb2c4',alpha:theme.label==='light'?.6:.42}));
    else if(f.t==='steam')sprites.push(...smokeSprites(f.p,16,{color:'#e6edf3',alpha:.5,size:.4,grow:1.8,wind:.18}));
    else if(calm)continue;   // 1C88: the calm model has no sparks, glows or beacons
    else if(f.t==='weld'){const g=eng.mesh(G.sprites([{pos:f.p,size:.7,color:'#ffb347'}]),{type:'sprite',blend:'add',depthWrite:false,soft:2.6,core:.4,bloomK:1.2,opacity:.8});lift.add(g);parts.anims.push(t=>{const k=Math.sin(t*37)*Math.sin(t*23.7)+Math.sin(t*5.1);g.mat.opacity=k>.35?.95:k>-.2?.35:.05})}
    else if(f.t==='glow'||f.t==='beacon'){const g=eng.mesh(G.sprites([{pos:f.p,size:f.s||.6,color:f.c||accent}]),{type:'sprite',blend:'add',depthWrite:false,soft:2.4,core:.35,bloomK:.7,opacity:.8});lift.add(g);if(f.t==='beacon')parts.anims.push(t=>{g.mat.opacity=.35+.65*Math.max(0,Math.sin(t*3.2))})}}
  if(sprites.length){const s=eng.mesh(G.sprites(sprites),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.6,grav:[0,.05,0]});lift.add(s);s.order=5}
  // moving parts
  const SEA=calm&&theme.sea?{deep:theme.sea.deep,shallow:theme.sea.shallow,skyC:theme.sea.sky}:{deep:theme.label==='light'?'#2a6f8f':'#04263a',shallow:theme.label==='light'?'#4aa3c4':'#0b5675',skyC:theme.label==='light'?'#bfe3f2':'#2f7fa3'};
  if(def.water){const water=eng.mesh(G.disc(5.35,18,60,6),{type:'water',deep:SEA.deep,shallow:SEA.shallow,skyC:SEA.skyC,amp:calm?.05:.12,glitter:0});water.position=[0,.745,0];grp.add(water);
    const ship=eng.mesh(shipGeo({len:6.6,beam:1.8}),{type:'std'});ship.position=[0,.42,0];grp.add(ship);parts.ship=ship;
    const wake=eng.mesh(G.sprites(Array.from({length:22},(_,i)=>({pos:[-3.6,.15,(i%2?.5:-.5)],vel:[-.9,0,(i%2?1:-1)*.25],size:.22,grow:1.4,seed:i/22,life:3.2,color:'#cfeefc',alpha:.5}))),{type:'sprite',blend:calm?'alpha':'add',depthWrite:false,soft:1.4,bloomK:.4,opacity:calm?.3:1});ship.add(wake);
    let sk=1;parts.anims.push((t,dt)=>{sk+=((parts.inspect?0:1)-sk)*Math.min(1,(dt||.016)*1.5);const a=t*.32;ship.position=[Math.sin(a)*1.0*sk,.42+Math.sin(t*1.6)*.045,Math.cos(a*.7)*.5*sk];ship.rotation=[Math.sin(t*1.3)*.025,Math.sin(a)*.18*sk,Math.sin(t*1.1)*.03];ship.dirty=true});
    {const B=new BM3D.Builder();B.cyl(.9,.5,{x:-3.9,y:.55,z:-2.6,c:'#57534e',seg:9,rt:.6});B.cyl(.26,2.4,{x:-3.9,y:1.0,z:-2.6,c:'#f8fafc',seg:10,rt:.2});for(const y of[1.5,2.3])B.cyl(.25,.22,{x:-3.9,y,z:-2.6,c:'#dc2626',seg:10});B.cyl(.24,.3,{x:-3.9,y:3.35,z:-2.6,c:PAL.glass,seg:10,e:1.2});
     for(const [x,z,c] of[[3.6,-2.2,'#dc2626'],[3.9,2.4,'#16a34a'],[-3.2,2.9,'#dc2626']]){B.cyl(.12,.35,{x,y:.6,z,c,seg:8,rt:.06});B.box(.06,.08,.06,{x,y:.95,z,c:'#fde047',e:1.4})}
     const deco=eng.mesh(B.build(),{type:'std'});grp.add(deco);
     const beam=eng.mesh(G.sprites([{pos:[-3.9,3.5,-2.6],size:1.4,color:'#fff4c2'}]),{type:'sprite',blend:'add',depthWrite:false,soft:2.6,core:.3,bloomK:1.3,opacity:.8});grp.add(beam);beam.visible=!calm;parts.anims.push(t=>{beam.mat.opacity=.35+.6*Math.max(0,Math.sin(t*2.2))});
     const tug=eng.mesh(tugGeo(),{type:'std'});tug.position=[0,.78,0];grp.add(tug);parts.anims.push(t=>{const a=-t*.22+1.5;tug.position=[Math.cos(a)*4.2,.78+Math.sin(t*2)*.03,Math.sin(a)*3.1];tug.rotation=[0,-a-PI/2,0];tug.dirty=true})}}
  if(def.moving==='truck'){const tr=eng.mesh(truckGeo(def.cargo,o.cabColor),{type:'std'});tr.scale=[.72,.72,.72];lift.add(tr);parts.truck=tr;
    {const B=new BM3D.Builder();carInto(B,5.3,0,{c:'#f8fafc',bar:true,s:1.25});B.box(.06,.5,1.9,{x:-3.66,y:.35,c:'#facc15',e:.35});B.box(.07,.12,1.7,{x:-3.67,y:.55,c:'#111827'});const esc=eng.mesh(B.build(),{type:'std'});tr.add(esc);
     const bea=eng.mesh(G.sprites([{pos:[5.2,1.02,0],size:.9,color:'#fbbf24'}]),{type:'sprite',blend:'add',depthWrite:false,soft:2.4,core:.35,bloomK:1,opacity:.9});tr.add(bea);bea.visible=!calm;parts.anims.push(t=>{bea.mat.opacity=Math.sin(t*9)>0?.95:.1})}
    const dust=eng.mesh(G.sprites(Array.from({length:12},(_,i)=>({pos:[-2.7,.1,0],vel:[-.6,.25,(Math.random()-.5)*.5],size:.25,grow:1.2,seed:i/12,life:1.6,color:'#a89a86',alpha:.35}))),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.5});tr.add(dust);
    let tx=-6;parts.anims.push((t,dt)=>{if(parts.inspect){tx+=(-.9-tx)*Math.min(1,(dt||.016)*2.2);}else{tx+=(dt||.016)*1.3;if(tx>6)tx=-6}tr.position=[tx,.06,0];tr.dirty=true;tr.visible=Math.abs(tx)<5.4||parts.inspect;})}
  if(def.moving==='forklift'){const B=new BM3D.Builder();B.box(.9,.5,.6,{y:.15,c:PAL.amber});B.box(.4,.45,.55,{x:-.2,y:.65,c:PAL.glassD,e:.3});B.box(.06,1.1,.5,{x:.5,y:.1,c:'#374151'});B.box(.5,.06,.4,{x:.75,y:.3,c:'#374151'});B.box(.6,.45,.6,{x:.8,y:.36,c:PAL.wood});
    const fk=eng.mesh(B.build(),{type:'std'});lift.add(fk);parts.forklift=fk;parts.anims.push(t=>{const k=(Math.sin(t*.5)+1)/2;fk.position=[-3.2+k*4.6,.05,3.6];fk.rotation=[0,Math.cos(t*.5)>0?0:PI,0];fk.dirty=true})}
  if(def.moving==='sts'){// a container hoisted between the quay and the ship alongside
    const box=eng.mesh((()=>{const B=new BM3D.Builder();container(B,0,0,0,.95,PAL.containers[3]);B.box(.04,4,.04,{x:0,y:.5,c:'#9ca3af'});return B.build()})(),{type:'std'});lift.add(box);
    const wg=G.disc(5.5,22,72,6);const wp=wg.pos;for(let i=2;i<wp.length;i+=3)if(wp[i]<2.25)wp[i]=2.25;// clip: water only in front of the quay
    const water=eng.mesh(wg,{type:'water',deep:SEA.deep,shallow:SEA.shallow,skyC:SEA.skyC,amp:.05,glitter:0});water.position=[0,.735,0];grp.add(water);
    const ship=eng.mesh(shipGeo({len:6.3,beam:1.75}),{type:'std'});grp.add(ship);parts.ship=ship;
    parts.anims.push(t=>{const c=(t*.16)%1;const ph=c<.5?c*2:2-c*2;const k=def.import?1-ph:ph;const z=-.6+k*4.55;const up=Math.sin(ph*PI)*2.4;box.position=[2.4,.06+up,z];box.dirty=true;
      ship.position=[.1,.5+Math.sin(t*1.4)*.035,3.62];ship.rotation=[0,0,Math.sin(t*1.2)*.012];ship.dirty=true})}
  if(def.moving==='sitecrane'){const boom=eng.mesh((()=>{const B=new BM3D.Builder();B.box(5.2,.32,.32,{x:2.6,y:-.16,c:PAL.amber,e:.06});B.box(4.2,.24,.24,{x:2.1,y:-.12,c:'#fbbf24'});return B.build()})(),{type:'std'});
    boom.position=[-2.2,1.85,2.4];lift.add(boom);const load=eng.mesh(boilerGeo({r:.62,len:2.8}),{type:'std'});lift.add(load);const line=eng.mesh(G.box(.04,1,.04),{type:'std',color:'#9ca3af'});lift.add(line);
    parts.anims.push(t=>{const k=(Math.sin(t*.45)+1)/2;const ang=.5+k*.16;boom.rotation=[0,0,ang];boom.dirty=true;const tipX=-2.2+Math.cos(ang)*5.2,tipY=1.85+Math.sin(ang)*5.2;const ly=.42+k*2.2;load.position=[tipX,ly,2.2];load.dirty=true;const len=Math.max(.2,tipY-(ly+1.7));line.position=[tipX,ly+1.7+len/2,2.2];line.scale=[1,len,1];line.dirty=true})}
  if(def.moving==='holo'){const r1=eng.mesh(G.ring(2.4,2.55,64),{type:'unlit',color:accent,blend:'add',depthWrite:false,bloomK:1.3});r1.position=[0,2.2,0];lift.add(r1);
    const r2=eng.mesh(G.ring(1.7,1.8,64),{type:'unlit',color:accent,blend:'add',depthWrite:false,bloomK:1.3});r2.position=[0,2.9,0];lift.add(r2);
    const gem=eng.mesh(G.sphere(.7,4,2),{type:'std',color:accent,emissive:accent,emissiveK:.6});gem.position=[0,2.6,0];lift.add(gem);
    parts.anims.push(t=>{r1.rotation=[Math.sin(t*.7)*.3,t*.6,0];r1.dirty=true;r2.rotation=[0,-t*.9,Math.cos(t*.6)*.35];r2.dirty=true;gem.rotation=[0,t*.8,0];gem.position=[0,2.6+Math.sin(t*1.4)*.18,0];gem.dirty=true})}
  if(def.moving==='scanner'){const bar=eng.mesh(G.box(2.1,.06,.06),{type:'unlit',color:'#22d3ee',blend:'add',depthWrite:false,bloomK:1.4});lift.add(bar);parts.anims.push(t=>{bar.position=[2.1,.3+((Math.sin(t*1.4)+1)/2)*2.0,1.8];bar.dirty=true})}
  if(def.tractors){const trs=[0,1].map(i=>{const m=eng.mesh(tractorGeo(i?'#0ea5e9':'#f59e0b'),{type:'std'});lift.add(m);return m});
    parts.anims.push(t=>{trs.forEach((m,i)=>{const k=((t*.07+i*.5)%1);const x=(i?4.3-k*8.6:-4.3+k*8.6);m.position=[x,.07,i?1.15:1.75];m.rotation=[0,i?PI:0,0];m.visible=Math.abs(x)<4.4;m.dirty=true})})}
  if(def.walkers){for(const w of def.walkers){const m=eng.mesh(personGeo({s:w.s,vest:w.vest,helm:w.helm}),{type:'std'});lift.add(m);const P=w.path,segs=[];let tot=0;for(let i=0;i<P.length-1;i++){const l=Math.hypot(P[i+1][0]-P[i][0],P[i+1][1]-P[i][1]);segs.push(l);tot+=l}
    const ph=rnd()*tot*2;parts.anims.push(t=>{let d=(t*w.speed+ph)%(tot*2);const back=d>tot;if(back)d=tot*2-d;let i=0;while(i<segs.length-1&&d>segs[i]){d-=segs[i];i++}const a=P[i],b=P[i+1],k=segs[i]?Math.min(1,d/segs[i]):0;
      const dx=(b[0]-a[0])*(back?-1:1),dz=(b[1]-a[1])*(back?-1:1);m.position=[a[0]+(b[0]-a[0])*k,(w.y||0)+Math.abs(Math.sin(t*6.5))*.025*w.s,a[1]+(b[1]-a[1])*k];m.rotation=[0,Math.atan2(dx,dz),0];m.dirty=true})}}
  const sc=o.scale||.86;lift.scale=[sc,sc,sc];lift.dirty=true;
  let lastT=0;parts.update=t=>{const dt=lastT?Math.min(.1,Math.max(0,t-lastT)):.016;lastT=t;for(const a of parts.anims)a(t,dt)};
  parts.setInspect=on=>{parts.inspect=!!on};
  parts.highlight=k=>{plat.hi=k*.6;rim.mat.emissiveK=.9+k*1.6;if(parts.model)parts.model.hi=k*.35};
  return parts};

/* ───── cinematic landscape (login background + post-login intro) ─────
   Factory → road → warehouse → Port A → open sea → Port B → road → site, with a sky,
   moving trucks, a sailing ship, clouds and a camera spline. */
W.cinematic=function(eng,o){o=o||{};const light=o.theme==='light';W.seed(11);
  const T=light?{bg:'#cfe4f5',fog:'#d8e9f6',fogNear:80,fogFar:300,sky:'#ffffff',gnd:'#8aa4b8',light:[-.35,.75,.55],lightC:'#fff4e4',lightK:1.05,rim:.18,rimC:'#ffffff',spec:.25,bloom:.35,emisBoost:.9}
               :{bg:'#061021',fog:'#0d1d33',fogNear:50,fogFar:210,sky:'#5a7ea3',gnd:'#0c1626',light:[-.2,.55,-.8],lightC:'#ffc79a',lightK:1.0,rim:.45,rimC:'#ff9f6b',spec:.35,bloom:.95,emisBoost:1.7};
  Object.assign(T,{bg:'#07090d',fog:'#252a31',fogSun:'#d08a5c',hor:'#9a7055',fogNear:60,fogFar:250,sky:'#56677b',gnd:'#11161c',light:[-.35,.42,-.84],lightC:'#ffcf9f',lightK:1.55,rim:.16,rimC:'#ff9f6b',spec:.7,bloom:.75,emisBoost:1.4,
    pbr:true,metal:.3,rough:.55,detail:.55,panel:1.1,grade:{exposure:1.32,contrast:1.07,sat:.92,lift:[.015,.02,.032],gain:[1.05,1,.94]},vignette:.45,grain:.04,
    shadow:{center:()=>eng.cam.target,radius:46,size:2048,bias:.0018,strength:.8}});
  eng.theme=Object.assign({},eng.theme,T);
  eng.sky={top:'#0c1828',horizon:'#c98a5e',bottom:'#141a21',sun:[-.35,.1,-.93],sunC:'#ffb67a',stars:.6};
  const grp=eng.group();eng.add(grp);const anims=[];
  const water=eng.mesh(G.plane(700,420,140,84),{type:'water',deep:light?'#2f7fa6':'#071a2c',shallow:light?'#5fb3d6':'#123a57',skyC:light?'#cfe9f7':'#6b4f62',amp:.28});water.position=[10,0,0];grp.add(water);
  const landC=light?'#8fae86':'#1a2a38',landC2=light?'#a9c49b':'#22374a',sand=light?'#d9cfa8':'#3a4a55';
  const landA=[[-150,-90],[-14,-90],[-10,-50],[-15,-22],[-9,-6],[-13,8],[-8,30],[-12,60],[-10,90],[-150,90]];
  const landB=[[36,-90],[40,-48],[34,-20],[38,-4],[33,10],[39,32],[35,64],[38,90],[170,90],[170,-90]];
  for(const [poly,c] of [[landA,landC],[landB,landC]]){const g=G.extrude(poly,1.4,{axis:'y',bottom:false});const m=eng.mesh(g,{type:'std',color:c,rim:light?.1:.25,spec:.05});m.position=[0,-.8,0];grp.add(m)}
  // beaches along the coasts
  const beach=(pts,dx)=>{const B=new BM3D.Builder();for(let i=0;i<pts.length-1;i++){const a=pts[i],b=pts[i+1];if(Math.abs(a[1])>80||Math.abs(b[1])>80)continue;const mx=(a[0]+b[0])/2,mz=(a[1]+b[1])/2,len=Math.hypot(b[0]-a[0],b[1]-a[1]);B.box(2.2,.3,len+1,{x:mx+dx,y:.32,z:mz,ry:Math.atan2(b[0]-a[0],b[1]-a[1]),c:sand})}return B.build()};
  grp.add(eng.mesh(beach(landA.slice(1,9),.6),{type:'std',color:'#ffffff'}));grp.add(eng.mesh(beach(landB.slice(0,8),-.6),{type:'std',color:'#ffffff'}));
  // hills in the distance
  const H=new BM3D.Builder();for(let i=0;i<46;i++){const x=-140+rnd()*300,z=-70-rnd()*60;if(x>-8&&x<36)continue;const r=6+rnd()*12,h=5+rnd()*14;H.part(G.cyl(.01,r,h,6+Math.floor(rnd()*3),{flat:true}),{x,y:-.3,z,c:BM3D.hex(BM3D.mix(landC2,light?'#6f8f6c':'#2b4256',rnd()))})}
  grp.add(eng.mesh(H.build(),{type:'std',color:'#ffffff',rim:.2}));
  // trees
  const eye=[[-112,20,40],[-92,11,24],[-70,8.5,19],[-40,11,24],[-12,8,17],[8,13,27],[28,9,21],[52,8.5,19],[70,10,24],[98,21,40]];
  const look=[[-78,2,0],[-76,2,0],[-50,1,-4],[-18,3,0],[2,2,0],[18,1,0],[40,3,0],[66,1,2],[82,3,4],[82,2,4]];
  const camPts=[];for(let i=0;i<=120;i++){const p=BM3D.catmull(eye,i/120);camPts.push([p[0],p[2]])}
  const nearCam=(x,z,r)=>camPts.some(p=>Math.hypot(p[0]-x,p[1]-z)<r);
  const TR=new BM3D.Builder();const avoid=[[-78,0,13],[-48,-14,9],[-16,0,11],[40,0,11],[82,4,12]];
  for(let i=0;i<420;i++){const left=rnd()<.5;const x=left?-140+rnd()*126:40+rnd()*125,z=-62+rnd()*124;if(avoid.some(a=>Math.hypot(a[0]-x,a[1]-z)<a[2]))continue;if(Math.abs(z-roadZ(x))<4)continue;if(nearCam(x,z,19))continue;const sc=.9+rnd()*1.1;
    if(left||rnd()<.45)tree(TR,x,z,sc,rnd()<.5?PAL.tree:'#1d7a52');else palm(TR,x,z,sc)}
  const trees=eng.mesh(TR.build(),{type:'std',color:light?'#ffffff':'#9fb3a8',rim:.15});trees.position=[0,.6,0];grp.add(trees);
  function roadZ(x){return x<0?Math.sin((x+78)*.06)*5:Math.sin((x-40)*.07)*5+2}
  // roads
  const roadPts=(x0,x1)=>{const p=[];for(let x=x0;x<=x1;x+=1.5)p.push([x,.66,roadZ(x)]);return p};
  for(const [a,b] of [[-74,-24],[44,78]]){const pts=roadPts(a,b);grp.add(eng.mesh(G.ribbon(pts,3.4),{type:'std',color:light?'#5b6772':'#1d2733',rim:0,spec:.1}));
    const line=eng.mesh(G.ribbon(pts.map(p=>[p[0],p[1]+.02,p[2]]),.14),{type:'flow',color:light?'#fde68a':'#fbbf24',blend:'add',depthWrite:false,speed:0,dash:2.4,duty:.5,base:0,edge:0,bloomK:.4});grp.add(line)}
  // stations
  const put=(type,x,z,ry,sc,extra)=>{const st=W.station(eng,type,Object.assign({theme:light?W.themes.light:W.themes.dark,color:'#38bdf8',seed:Math.abs(x)+3},extra||{}));st.grp.position=[x,.6-.72*sc,z];st.grp.rotation=[0,ry||0,0];st.grp.scale=[sc,sc,sc];st.grp.dirty=true;st.plat.visible=false;st.rim.visible=false;grp.add(st.grp);anims.push(t=>st.update(t));return st};
  put('factory',-78,0,0,1.45);put('warehouse',-48,-14,.3,1.25);put('port',-16,0,Math.PI/2,1.4);put('port',40,0,-Math.PI/2,1.4,{import:true});put('site',82,4,-.25,1.45);
  // trucks on the roads
  const mkTruck=(cargo,x0,x1,speed,phase)=>{const tr=eng.mesh(truckGeo(cargo,cargo==='boiler'?PAL.white:'#f59e0b'),{type:'std'});tr.scale=[1.05,1.05,1.05];grp.add(tr);
    anims.push(t=>{const k=((t*speed+phase)%1);const x=x0+(x1-x0)*k;const z=roadZ(x);const dz=roadZ(x+.5)-z;tr.position=[x,.62,z+(x1>x0?-.9:.9)];tr.rotation=[0,-Math.atan2(dz,.5)+(x1>x0?0:Math.PI),0];tr.dirty=true})};
  mkTruck('boiler',-72,-26,.022,0);mkTruck('container',-26,-72,.026,.5);mkTruck('container',46,76,.03,.2);mkTruck('boiler',76,46,.024,.7);
  // the ship crossing the sea
  const ship=eng.mesh(shipGeo({len:16,beam:3.6}),{type:'std'});grp.add(ship);
  const wake=eng.mesh(G.sprites(Array.from({length:40},(_,i)=>({pos:[-8.5,.25,(i%2?.9:-.9)],vel:[-2.2,0,(i%2?1:-1)*.8],size:.32,grow:1.25,seed:i/40,life:3.6,color:light?'#ffffff':'#bfe8ff',alpha:light?.5:.3}))),{type:'sprite',blend:light?'alpha':'add',depthWrite:false,soft:1.6,bloomK:0});ship.add(wake);
  anims.push(t=>{const k=(t*.028)%1;const x=-4+k*36;ship.position=[x,-.05+Math.sin(t*1.2)*.08,Math.sin(k*Math.PI*2)*6];ship.rotation=[Math.sin(t*.9)*.015,-Math.cos(k*Math.PI*2)*.42*.6,Math.sin(t*1.1)*.025];ship.dirty=true});
  // clouds
  const clouds=[];for(let i=0;i<34;i++)clouds.push({pos:[-150+rnd()*300,22+rnd()*16,-90+rnd()*120],vel:[0,0,0],size:9+rnd()*14,color:light?'#ffffff':'#7d8fb3',alpha:light?.55:.22});
  const cl=eng.mesh(G.sprites(clouds),{type:'sprite',blend:'alpha',depthWrite:false,soft:1.25});cl.order=8;grp.add(cl);anims.push(t=>{cl.position=[Math.sin(t*.02)*12,0,0];cl.dirty=true});
  // night lights: little glows along the coasts and harbours (dark theme)
  if(!light){const L=[];for(let i=0;i<60;i++){const side=rnd()<.5;L.push({pos:[side?-16+rnd()*6:34+rnd()*6,.9,-40+rnd()*80],size:.35+rnd()*.4,color:rnd()<.5?'#ffd27a':'#7dd3fc',alpha:.9})}grp.add(eng.mesh(G.sprites(L),{type:'sprite',blend:'add',depthWrite:false,soft:2,core:.5,bloomK:1.2}))}
  // camera path (eye / look-at) and chapters
  const chapters=[{t:0,k:'01',title:'Factory · Subang',sub:'Packed, crated and lifted onto the trailer'},{t:.2,k:'02',title:'Inland haulage',sub:'Prime mover and low-loader to the port'},{t:.31,k:'03',title:'Port Klang',sub:'Customs K2, VGM and loading at the terminal'},
    {t:.47,k:'04',title:'Ocean freight',sub:'Across the sea to the port of discharge'},{t:.66,k:'05',title:'Destination port',sub:'D/O, clearance and discharge'},{t:.8,k:'06',title:'Site installation',sub:'Crane, riggers and the boiler on its foundation'}];
  return{grp,chapters,update:t=>{for(const a of anims)a(t)},camera:k=>({eye:BM3D.catmull(eye,k),target:BM3D.catmull(look,k)}),eye,look}};
})();
