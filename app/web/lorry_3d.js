/* BoilerMech 1C59 — lorry_3d.js: the lorry drawn to scale in 3D, and how the packages sit on it.

   BMLoadPlan (pure, no DOM — node-tested):
     vehicle({type|kind|text, feet, tonnes, fenceFt}) → the vehicle's real loading space
       {body, kind, label, artic, feet, tonnes, deckL, deckW, deckY, maxH, wallH, payloadKg, contL …} (metres, kg)
     plan(vehicle, packages) → where each package sits on the deck (front first, heavy and big first, a lighter
       package may sit on a heavier one when its footprint is inside it) and what does not fit, with the load figures:
       weight against the payload, floor and space used, the load's centre along the deck, the height above the road.
     The arrangement is one sensible way to load those sizes — it shows whether they fit and where room is left.

   BMLorry3D.create(host, {onPick, onMode, theme}) → viewer
     viewer.show({vehicle, plan, title})   viewer.mode('outside' | 'load')   viewer.view('hero' | 'side' | 'top' | 'back' | 'inside')
     viewer.select(key | null)   viewer.theme('light' | 'dark')   viewer.resize()   viewer.dispose()
   Uses bm3d.js (the app's own WebGL renderer — no outside library). Studio look: soft sky, contact shadows, a white
   glossy cab, a cut-away body so the load shows, packages dropping onto the deck in the order they are loaded. */
(function(root){
'use strict';
const FT=.3048;
const num=v=>{const x=Number(String(v==null?'':v).replace(/,/g,''));return Number.isFinite(x)&&x>0?x:null};
const r2=v=>Math.round(v*100)/100;

// ── the vehicle ───────────────────────────────────────────────────────────────────────────────────────────────────
const TYPE_KIND={'open lorry':'lorry','high fence lorry':'highfence','box van':'boxvan','curtain sider':'curtain','refrigerated truck':'reefer',
  'tipper':'tipper','flatbed / trailer':'flatbed','extendable trailer':'trailer','low loader':'lowloader','lorry crane (hiab)':'hiab',
  'prime mover + trailer':'primemover','container':'container','van':'van','other':'lorry'};
const BODY={highfence:'fence',boxvan:'box',van:'van',reefer:'reefer',curtain:'curtain',tipper:'tipper',flatbed:'flat',trailer:'flat',primemover:'flat',
  lowloader:'low',hiab:'hiab',crane:'hiab',container:'container'};
const BODY_LABEL={open:'Open lorry',fence:'High fence lorry',box:'Box van',curtain:'Curtain sider',reefer:'Refrigerated truck',van:'Van',tipper:'Tipper',
  flat:'Flatbed trailer',low:'Low loader',hiab:'Lorry crane (HIAB)',container:'Container'};
const CLOSED=new Set(['box','curtain','reefer','van','container']);          // the load is inside: cut away to see it
const ROAD_LIMIT=4.0;     // metres above the road a load may reach without checking the route

function feetFor(t){return t<=1.5?9:t<=3?14:t<=5?17:t<=10?24:t<=16?28:t<=22?33:40}
function tonnesFor(f){return f<=10?1:f<=14?3:f<=17?5:f<=22?8:f<=26?10:f<=30?16:f<=34?20:25}

function vehicle(input){
  input=input||{};
  let kind=String(input.kind||'').toLowerCase(),feet=num(input.feet),tonnes=num(input.tonnes),cont='';
  const P=root.BMLorry&&root.BMLorry.parse;
  if(input.text&&P){try{const s=P(input.text);if(!kind)kind=s.kind||'';if(feet==null)feet=s.feet;if(tonnes==null)tonnes=s.tonnes;cont=s.container||''}catch(_){}}
  const t=TYPE_KIND[String(input.type||'').toLowerCase()];if(t)kind=t;
  const body=BODY[kind]||'open',ext=kind==='trailer'||/extendable/i.test(String(input.type||'')+' '+String(input.text||''));
  if(body==='container'){
    if(!feet)feet=cont&&/^4/.test(cont)?40:20;feet=feet>30?40:20;if(!tonnes)tonnes=feet===40?26:22;
  }else{
    const dF={low:30,flat:ext?45:40,van:9},dT={low:35,flat:ext?30:25,van:1};
    if(!feet&&tonnes)feet=dF[body]||feetFor(tonnes);
    if(!tonnes&&feet)tonnes=dT[body]||tonnesFor(feet);
    if(!feet&&!tonnes){feet=dF[body]||24;tonnes=dT[body]||10}
  }
  feet=Math.min(Math.max(feet,8),ext?80:60);tonnes=Math.min(Math.max(tonnes,.5),200);
  const artic=['flat','low','container'].includes(body)||feet>34;
  const hc=/HC/i.test(cont)||/\b(hc|hq|high\s*cube)\b/i.test(String(input.text||''));
  let deckL=feet*FT,deckW=2.44,deckY=artic?1.45:tonnes<=1.5?.7:tonnes<=5?.95:tonnes<=12?1.1:1.25,wallH=0,maxH=ROAD_LIMIT-deckY,contL=0;
  if(body==='open'||body==='hiab')wallH=.6;
  if(body==='fence')wallH=Math.min(3,Math.max(1,(num(input.fenceFt)||6)*FT));
  if(body==='tipper'){deckW=2.3;wallH=tonnes<=10?.9:1.2}
  if(body==='box'||body==='curtain'){deckW=body==='curtain'?2.44:2.3;wallH=tonnes<=3?1.9:tonnes<=8?2.2:2.45;maxH=wallH;deckL=Math.max(2.5,deckL-.1)}
  if(body==='reefer'){deckW=2.2;wallH=tonnes<=3?1.8:tonnes<=8?2.1:2.3;maxH=wallH;deckL=Math.max(2.4,deckL-.35)}   // insulated walls, the fridge unit in front
  if(body==='van'){deckW=1.7;wallH=1.35;maxH=wallH;deckL=Math.max(2,deckL-.2)}
  if(body==='low'){deckY=.95;deckW=2.9;maxH=4.4-deckY}
  if(body==='container'){contL=feet===40?12.19:6.06;deckL=feet===40?12.03:5.9;deckW=2.35;wallH=hc?2.69:2.39;maxH=wallH;deckY=1.6}
  const wheelR=artic?.52:tonnes<=1.5?.33:tonnes<=5?.38:tonnes<=12?.46:.52;
  const name=ext&&body==='flat'?'extendable trailer':BODY_LABEL[body].toLowerCase();
  const label=body==='container'?`${feet}ft${hc?' HC':''} container`:`${r2(tonnes)}T ${Math.round(feet)}ft ${name}`;
  return {body,kind:kind||'lorry',label,artic,feet,tonnes,hc,ext,closed:CLOSED.has(body),deckL:r2(deckL),deckW,deckY,maxH:r2(maxH),wallH:r2(wallH),contL,wheelR,
    payloadKg:Math.round(tonnes*1000),bodyLabel:ext&&body==='flat'?'Extendable trailer':BODY_LABEL[body]};
}

// ── where the packages go ─────────────────────────────────────────────────────────────────────────────────────────
const MAX_UNITS=300;
function units(packages){
  const out=[],unknown=[];
  for(const p of packages||[]){
    const n=Math.max(1,Math.min(999,Math.round(num(p.n)||1)));
    const L=num(p.L),W=num(p.W),H=num(p.H),kg=num(p.kgEach)||(num(p.kg)&&num(p.kg)/n)||0;
    for(let k=0;k<n;k++){
      const key=String(p.id||'PKG')+(n>1?' · '+(k+1):'');
      const u={key,id:String(p.id||''),desc:String(p.desc||''),kg,ptype:String(p.ptype||''),group:String(p.group||p.doNo||p.cat||''),doNo:String(p.doNo||'')};
      if(!L||!W||!H){unknown.push(u);continue}
      u.l=Math.max(L,W);u.w=Math.min(L,W);u.h=H;
      if(out.length>=MAX_UNITS){unknown.push(Object.assign(u,{over:true}));continue}
      out.push(u);
    }
  }
  return {units:out,unknown};
}
function overlaps(items,x,z,a,b){for(const it of items)if(x<it.x1-1e-6&&x+a>it.x0+1e-6&&z<it.z1-1e-6&&z+b>it.z0+1e-6)return true;return false}

function plan(V,packages){
  const {units:list,unknown}=units(packages);
  const Ld=V.deckL,Wd=V.deckW,maxH=V.maxH;
  list.sort((a,b)=>(b.l*b.w-a.l*a.w)||(b.kg-a.kg)||(b.h-a.h));
  const surfaces=[{x0:0,z0:0,x1:Ld,z1:Wd,y:0,cap:Infinity,items:[]}];
  const placed=[],left=[];
  for(const u of list){
    let best=null;
    const e=1e-6,flat=(u.l<=Ld+e&&u.w<=Wd+e)||(u.l<=Wd+e&&u.w<=Ld+e);
    if(!flat){left.push(Object.assign(u,{why:u.w>Wd+e?'wider than the deck':'longer than the deck'}));continue}
    if(u.h>maxH+e){left.push(Object.assign(u,{why:'taller than the space'}));continue}
    for(const s of surfaces){
      if(s.y+u.h>maxH+1e-6||u.kg>s.cap+1e-6)continue;
      const cands=[[s.x0,s.z0]];for(const it of s.items)cands.push([it.x1,it.z0],[it.x0,it.z1]);
      for(const [x,z] of cands)for(const [a,b] of [[u.l,u.w],[u.w,u.l]]){
        if(x+a>s.x1+1e-6||z+b>s.z1+1e-6||overlaps(s.items,x,z,a,b))continue;
        const score=s.y*50+x+z*.02;
        if(!best||score<best.score)best={score,s,x,z,a,b};
      }
    }
    if(!best){left.push(Object.assign(u,{why:'no room left'}));continue}
    const it={x0:best.x,z0:best.z,x1:best.x+best.a,z1:best.z+best.b};best.s.items.push(it);
    surfaces.push({x0:it.x0,z0:it.z0,x1:it.x1,z1:it.z1,y:best.s.y+u.h,cap:u.kg||0,items:[]});
    placed.push({key:u.key,u,x:best.x,z:best.z,y:best.s.y,l:best.a,w:best.b,h:u.h,order:placed.length});
  }
  const kg=placed.reduce((s,p)=>s+p.u.kg,0),allKg=kg+left.reduce((s,u)=>s+u.kg,0)+unknown.reduce((s,u)=>s+u.kg,0);
  const floor=surfaces[0].items.reduce((s,it)=>s+(it.x1-it.x0)*(it.z1-it.z0),0);
  const vol=placed.reduce((s,p)=>s+p.l*p.w*p.h,0),room=Ld*Wd*(V.wallH&&['box','container','fence'].includes(V.body)?V.wallH:Math.min(maxH,2.4));
  const cog=kg?placed.reduce((s,p)=>s+p.u.kg*(p.x+p.l/2),0)/kg:null;
  const top=placed.reduce((m,p)=>Math.max(m,p.y+p.h),0);
  const usedL=placed.reduce((m,p)=>Math.max(m,p.x+p.l),0);
  const warn=[];
  if(kg>V.payloadKg)warn.push({level:'bad',text:`Over the payload: ${fmtKg(kg)} on a ${r2(V.tonnes)} t vehicle`});
  if(left.length)warn.push({level:'bad',text:`${left.length} package${left.length>1?'s do':' does'} not fit`});
  if(unknown.filter(u=>!u.over).length)warn.push({level:'warn',text:`${unknown.filter(u=>!u.over).length} package${unknown.length>1?'s have':' has'} no size — not drawn`});
  if(cog!=null&&Ld>0){const k=cog/Ld;if(k>.62)warn.push({level:'warn',text:'The load sits towards the back — move heavy packages forward'});
    else if(k<.22&&!V.artic&&kg>V.payloadKg*.4)warn.push({level:'warn',text:'The load sits hard against the cab — spread it over the deck'})}
  if(V.deckY+top>ROAD_LIMIT&&V.body!=='low')warn.push({level:'warn',text:`Top of the load ${r2(V.deckY+top)} m above the road — check the route for bridges`});
  if(V.body==='fence'&&top>V.wallH+.05)warn.push({level:'warn',text:'Packages stand above the fence — strap them down'});
  if(V.body==='tipper'&&top>V.wallH+.05)warn.push({level:'warn',text:'Packages stand above the sides — strap them down'});
  return {placed,left,unknown,kg:Math.round(kg),allKg:Math.round(allKg),count:placed.length,total:placed.length+left.length+unknown.length,
    weightPct:V.payloadKg?kg/V.payloadKg:0,floorPct:Ld*Wd?floor/(Ld*Wd):0,spacePct:room?Math.min(1,vol/room):0,vol:r2(vol),
    cog:cog==null?null:r2(cog),cogPct:cog==null?null:cog/Ld,top:r2(top),usedL:r2(usedL),freeL:r2(Math.max(0,Ld-usedL)),warn};
}
function fmtKg(v){return v>=1000?(Math.round(v/100)/10)+' t':Math.round(v)+' kg'}
root.BMLoadPlan={vehicle,plan,units,fmtKg,ROAD_LIMIT,TYPES:Object.keys(TYPE_KIND),BODY_LABEL,CLOSED};
if(typeof module!=='undefined'&&module.exports)module.exports=root.BMLoadPlan;

// ── the 3D view ───────────────────────────────────────────────────────────────────────────────────────────────────
if(typeof document==='undefined')return;
const PALETTE=['#8b7cf6','#f5a04a','#3cc49a','#5aa0f6','#f2709a','#c7d84f','#2ec8dc','#f7c948','#a98dfb','#ff8a65'];
const TH={
  light:{bg:'#e3e8ef',fog:'#e3e8ef',fogNear:40,fogFar:200,sky:'#ffffff',gnd:'#a9b2bf',hor:'#e4e9f0',light:[-.38,.86,.34],lightC:'#ffffff',lightK:1.08,rim:.14,rimC:'#ffffff',spec:.55,
    bloom:.28,emisBoost:1.6,pbr:true,metal:.15,rough:.42,detail:.1,panel:1.4,grade:{exposure:1.08,contrast:1.05,sat:1.04,lift:[0,0,0],gain:[1,1,1]},vignette:.14,grain:.006,
    shadow:{strength:.42,bias:.0012,size:2048},cine:{ca:0,flare:0,letter:0},
    skyBox:{top:'#f8fafc',horizon:'#e4e9f0',bottom:'#dfe5ec'},floor:'#e1e6ed',stage:'#fbfcfd',ring:'#d6dce4',
    cab:'#f4f6f9',stripe:'#0b9e86',curtain:'#cfd9e6',curtainFold:'#b9c6d6',tipper:'#9aa8b8',trim:'#2b313a',chassis:'#2a2f37',deck:'#d9cfbf',panel:'#f1f3f6',rib:'#d8dee6',frame:'#8d98a6',crane:'#f2a93b',ctn:'#e8ecf1',ghost:'#ef6b6b'},
  dark:{bg:'#1d2739',fog:'#1d2739',fogNear:40,fogFar:200,sky:'#8ea2bb',gnd:'#141b27',hor:'#2a3448',light:[-.38,.86,.34],lightC:'#fff1e0',lightK:1.2,rim:.32,rimC:'#9fc8ff',spec:.6,
    bloom:.55,emisBoost:1.8,pbr:true,metal:.2,rough:.4,detail:.12,panel:1.4,grade:{exposure:1.2,contrast:1.06,sat:1.03,lift:[.01,.012,.02],gain:[1.02,1,.98]},vignette:.24,grain:.012,
    shadow:{strength:.6,bias:.0012,size:2048},cine:{ca:0,flare:0,letter:0},
    skyBox:{top:'#111a2a',horizon:'#1d2739',bottom:'#182132'},floor:'#1b2434',stage:'#2b3850',ring:'#2f3b50',
    cab:'#e9edf2',stripe:'#2ee6c5',curtain:'#b8c6d8',curtainFold:'#a2b2c6',tipper:'#8a98a9',trim:'#232930',chassis:'#1c2128',deck:'#a8937a',panel:'#dfe4ea',rib:'#c3cad3',frame:'#9aa6b5',crane:'#f2a93b',ctn:'#d9dfe7',ghost:'#ff6b6b'}};

function create(host,opt){
  opt=opt||{};
  const B3=root.BM3D;if(!B3||!B3.supported||!B3.supported())return null;
  host.classList.add('lz3');
  host.innerHTML='<canvas class="lz3-canvas" aria-label="The lorry and its load in 3D"></canvas><div class="lz3-labels" aria-hidden="true"></div>';
  const canvas=host.querySelector('canvas'),layer=host.querySelector('.lz3-labels');
  let themeName=opt.theme==='dark'?'dark':'light',T=TH[themeName];
  const eng=B3.create(canvas,{theme:T,labelLayer:layer,dprMax:2,fov:30,near:.1,far:400,bloom:true,sky:T.skyBox});
  if(!eng){host.innerHTML='';return null}
  const G=B3.geo;
  const orbit=new B3.Orbit(eng,{target:[0,1.4,0],distance:18,theta:-.62,phi:1.18,minDist:2,maxDist:90,minPhi:.04,maxPhi:1.52,damping:.12,zoomNeedsFocus:false,autoRotate:.1});
  let outer=null,dropped=false,grp=null,cur=null,mode='outside',sel=null,cargo=[],cutMeshes=[],fenceMeshes=[],hitLorry=null,dropAt=-1,frameOff=null,world=null,selLabel=null,dimLabels=[],stop=null;

  const lab=(html,cls)=>{const e=document.createElement('div');e.className='lz3-lab'+(cls?' '+cls:'');const i=document.createElement('span');i.innerHTML=html;e.append(i);return e};
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const mesh=(b,mat,order)=>{if(!b.n)return null;const m=eng.mesh(b.build(),Object.assign({type:'std',color:'#ffffff'},mat));if(order!=null)m.order=order;grp.add(m);return m};
  const bx=(b,w,h,d,x,y,z,c,e)=>b.part(G.box(w,h,d),{x,y,z,c,e});

  /* a wheel at (x, z): tyre, rim, hub — dual wheels on drive / trailer axles */
  function wheel(S,x,z,r,dual){
    const side=z>0?1:-1,tw=.3,rot={rx:Math.PI/2};
    const one=zz=>{S.rubber.part(G.cyl(r,r,tw,28,{center:true}),Object.assign({x,y:r,z:zz,c:'#1d2026'},rot));
      S.metal.part(G.cyl(r*.6,r*.6,tw+.012,24,{center:true}),Object.assign({x,y:r,z:zz,c:'#c9cfd7'},rot));
      S.trim.part(G.cyl(r*.22,r*.22,tw+.03,14,{center:true}),Object.assign({x,y:r,z:zz,c:'#5b636e'},rot));
      for(let k=0;k<8;k++){const a=k/8*Math.PI*2;S.metal.part(G.cyl(.022,.022,tw+.02,6,{center:true}),Object.assign({x:x+Math.cos(a)*r*.38,y:r+Math.sin(a)*r*.38,z:zz,c:'#eef1f4'},rot))}};
    if(dual){one(z-side*.16);one(z+side*.16)}else one(z)}
  function axle(S,x,r,halfW,dual){S.trim.part(G.cyl(.07,.07,halfW*2-.2,10,{center:true}),{x,y:r,z:0,rx:Math.PI/2,c:'#30353d'});wheel(S,x,halfW-.22,r,dual);wheel(S,x,-(halfW-.22),r,dual)}

  /* the cab, front facing +x; xr = its back, length cl, width cw, floor y0, roof yt */
  function cab(S,xr,cl,cw,y0,yt,o){
    o=o||{};const z0=-cw/2,ws=yt-y0;
    const prof=[[0,0],[cl,0],[cl,.72],[cl-.1,ws*.5],[cl-.33,ws-.07],[cl-.48,ws],[.06,ws],[0,ws-.06]];
    S.paint.prism(prof,cw,{x:xr,y:y0,z:z0,c:T.cab});
    // windscreen and side windows
    const g=[[cl-.098,ws*.52],[cl-.075,ws*.52],[cl-.315,ws-.1],[cl-.338,ws-.1]];
    S.glass.prism(g,cw-.2,{x:xr,y:y0,z:-(cw-.2)/2,c:'#1a2430'});
    for(const sz of [-1,1]){S.glass.part(G.box(Math.min(1.05,cl*.55),ws*.36,.02),{x:xr+cl-.36-Math.min(1.05,cl*.55)/2,y:y0+ws*.7,z:sz*(cw/2+.004),c:'#1a2430'});
      // door seam, handle, step, mirror
      S.trim.part(G.box(.012,ws*.78,.006),{x:xr+cl-1.25,y:y0+ws*.45,z:sz*(cw/2+.004),c:'#c4cad2'});
      S.metal.part(G.box(.16,.03,.03),{x:xr+cl-1.15,y:y0+ws*.5,z:sz*(cw/2+.018),c:'#dfe3e8'});
      S.trim.part(G.box(.42,.05,.24),{x:xr+cl-.75,y:y0-.18,z:sz*(cw/2-.05),c:'#2b3038'});
      S.trim.part(G.box(.04,.04,.3),{x:xr+cl-.12,y:y0+ws*.62,z:sz*(cw/2+.12),c:'#2b3038'});
      S.trim.part(G.box(.06,.36,.16),{x:xr+cl-.12,y:y0+ws*.6,z:sz*(cw/2+.3),c:'#2b3038'});
      S.glass.part(G.box(.012,.3,.12),{x:xr+cl-.085,y:y0+ws*.6,z:sz*(cw/2+.3),c:'#7d8fa3'})}
    // the BoilerMech stripe
    S.paint.part(G.box(cl*.8,.07,cw+.012),{x:xr+cl*.42,y:y0+.5,z:0,c:T.stripe});
    // front: grille, bumper, lamps
    S.trim.part(G.box(.05,.5,cw*.58),{x:xr+cl+.005,y:y0+.38,z:0,c:'#353b44'});
    for(let k=0;k<4;k++)S.metal.part(G.box(.02,.03,cw*.56),{x:xr+cl+.03,y:y0+.2+k*.12,z:0,c:'#d5dae0'});
    S.trim.part(G.box(.3,.3,cw+.06),{x:xr+cl+.02,y:y0-.05,z:0,c:'#2c3239'});
    for(const sz of [-1,1]){S.lamp.part(G.box(.05,.13,.34),{x:xr+cl+.012,y:y0+.36,z:sz*(cw/2-.28),c:'#fff7df',e:1});
      S.lamp.part(G.box(.05,.035,.3),{x:xr+cl+.014,y:y0+.47,z:sz*(cw/2-.28),c:'#e8f6ff',e:1});
      S.lamp.part(G.box(.06,.06,.08),{x:xr+cl-.02,y:y0+ws-.03,z:sz*(cw/2-.18),c:'#ffb340',e:1})}
    // roof: sun visor / sleeper fairing
    S.paint.part(G.box(.18,.05,cw-.05),{x:xr+cl-.5,y:y0+ws+.01,z:0,c:T.cab});
    if(o.sleeper){S.paint.prism([[0,0],[cl*.75,0],[cl*.75-.05,.08],[.05,.55],[0,.55]],cw-.12,{x:xr+.05,y:y0+ws,z:-(cw-.12)/2,c:T.cab})}
    if(o.stack){S.metal.part(G.cyl(.08,.08,ws+.9,16),{x:xr-.12,y:y0-.2,z:-(cw/2-.12),c:'#dfe3e8'});S.metal.part(G.cyl(.09,.09,.06,16),{x:xr-.12,y:y0+ws+.68,z:-(cw/2-.12),c:'#b8bec6'})}
  }

  /* the vehicle in its own frame: deck from x=0 (back) to x=deckL (front), front of the vehicle at +x */
  function vehicleModel(V){
    const S={paint:new B3.Builder(),metal:new B3.Builder(),rubber:new B3.Builder(),trim:new B3.Builder(),glass:new B3.Builder(),lamp:new B3.Builder(),
      body:new B3.Builder(),cut:new B3.Builder(),fence:new B3.Builder()};
    const fenceLines=[];const r=V.wheelR,L=V.deckL,W=V.deckW,Y=V.deckY,small=V.tonnes<=1.5&&!V.artic,hw=Math.max(W,small?1.8:2.44)/2;
    let front=L,minX=-.1,steerX=null,driveX=null;   // 1C82: where the steering and drive axles are (for their load labels)
    const chassis=(x0,x1,y)=>{for(const z of [-.45,.45])S.trim.part(G.box(x1-x0,.26,.12),{x:(x0+x1)/2,y,z,c:T.chassis})};
    const tail=(x,y)=>{for(const z of [-1,1]){S.lamp.part(G.box(.05,.12,.26),{x:x-.02,y,z:z*(hw-.25),c:'#ff3b3b',e:1});S.lamp.part(G.box(.05,.08,.08),{x:x-.02,y,z:z*(hw-.45),c:'#ffb340',e:1})}
      S.trim.part(G.box(.08,.12,W-.2),{x:x+.02,y:y-.32,z:0,c:'#3a4049'})};
    const guard=(x,len,y)=>{for(const z of [-1,1])S.trim.part(G.box(len,.04,.62),{x,y,z:z*(hw-.2),c:'#30353d'})};
    if(!V.artic){
      const gap=V.body==='hiab'?1.05:V.body==='reefer'?.2:.14,cl=small?1.55:V.tonnes<=5?1.75:V.tonnes<=12?2.05:2.25,cw=small?1.85:V.tonnes<=5?2.05:2.35,y0=r*1.55,yt=y0+(small?1.5:V.tonnes<=5?1.72:2.02);
      const xr=L+gap;cab(S,xr,cl,cw,y0,yt);front=xr+cl+.2;
      chassis(-.05,xr+cl-.25,r+.12);
      const fx=xr+cl-.82;axle(S,fx,r,cw/2+.05,false);if(V.tonnes>22)axle(S,fx-1.45,r,cw/2+.05,false);steerX=V.tonnes>22?fx-.725:fx;
      const rc=L*.3,dual=V.tonnes>3.5;
      // 1C82: the rear axles where the lorry's plate puts them (metres from the front of the deck), when they are given
      if(Array.isArray(V.axleAt)&&V.axleAt.length){const xs=V.axleAt.map(a=>L-a);for(const x of xs)axle(S,x,r,hw,dual);guard((Math.min(...xs)+Math.max(...xs))/2,Math.max(...xs)-Math.min(...xs)+1.3,2*r+.1)}
      else if(V.tonnes>14){axle(S,rc-.67,r,hw,dual);axle(S,rc+.67,r,hw,dual);guard(rc,2.6,2*r+.1)}else{axle(S,rc,r,hw,dual);guard(rc,1.3,2*r+.1)}
      // fuel tank and battery box
      S.metal.part(G.cyl(.27,.27,1.05,20,{center:true}),{x:xr-.2,y:r+.18,z:-(.45+.38),rz:Math.PI/2,c:'#d4d9df'});
      S.trim.part(G.box(.7,.45,.4),{x:xr-.2,y:r+.15,z:.45+.35,c:'#30353d'});
      tail(0,Y-.25);
    }else{
      const low=V.body==='low',neckL=low?2.8:0,kx=L+neckL-.9;
      // trailer frame and axles
      const tr=low?.42:r,n=low?4:3,c=low?2.2:2.5;
      if(Array.isArray(V.axleAt)&&V.axleAt.length){const xs=V.axleAt.map(a=>L-a);for(const x of xs)axle(S,x,tr,hw,true);   // 1C82: as on the plate
        if(!low)guard((Math.min(...xs)+Math.max(...xs))/2,Math.max(...xs)-Math.min(...xs)+1.6,2*tr+.12)}
      else{for(let i=0;i<n;i++)axle(S,c+(i-(n-1)/2)*1.31,tr,hw,true);
      if(!low)guard(c,1.31*n+.3,2*tr+.12)}
      if(V.body==='container'){for(const z of [-.5,.5])S.trim.part(G.box(L+.3,.32,.16),{x:L/2,y:Y-.32,z,c:T.chassis});for(let x=.3;x<L;x+=1.6)S.trim.part(G.box(.12,.12,W),{x,y:Y-.2,z:0,c:T.chassis})}
      else chassis(0,L+neckL,Y-.33);
      if(low){S.body.part(G.box(neckL,.16,W),{x:L+neckL/2,y:1.45-.08,z:0,c:T.frame});S.body.part(G.box(.16,1.45-Y,W),{x:L+.08,y:(1.45+Y)/2,z:0,c:T.frame});
        for(const z of [-1,1])S.body.part(G.box(.08,1.3,.5),{x:-.4,y:Y+.55,z:z*.75,rz:-.5,c:T.frame})}
      for(const z of [-.7,.7])S.trim.part(G.box(.12,Y-.3,.12),{x:kx-2.2,y:(Y-.3)/2,z,c:'#3a4049'});
      // the tractor
      const cl=2.3,cw=2.45,y0=.95,yt=y0+2.1,xr=kx+.95;cab(S,xr,cl,cw,y0,yt,{sleeper:true,stack:true});front=xr+cl+.2;
      chassis(kx-1.3,xr+cl-.25,.64);S.trim.part(G.box(1.1,.12,1.2),{x:kx,y:.98,z:0,c:'#3a4049'});
      axle(S,xr+cl-1.0,.52,cw/2+.05,false);axle(S,kx-.62,.52,hw,true);axle(S,kx+.72,.52,hw,true);steerX=xr+cl-1.0;driveX=kx+.05;
      S.metal.part(G.cyl(.3,.3,1.1,20,{center:true}),{x:xr-.4,y:.72,z:-(.45+.42),rz:Math.PI/2,c:'#d4d9df'});
      tail(low?-1.6:0,Y-.25);minX=low?-1.7:-.1;
    }
    // the deck and the body
    const deck=V.body!=='container';
    if(deck){S.body.part(G.box(L,.12,W),{x:L/2,y:Y-.06,z:0,c:T.deck});for(const z of [-1,1])S.trim.part(G.box(L,.1,.05),{x:L/2,y:Y-.1,z:z*(W/2+.02),c:'#3a4049'})}
    const near=-1;                 // the side towards the camera (the lorry is turned round in the scene)
    const wall=(b,len,h,x,z,c)=>b.part(G.box(len,h,.04),{x,y:Y+h/2,z,c});
    if(['open','fence','hiab'].includes(V.body)&&V.body!=='fence'){
      const bh=.6;wall(S.body,L,bh,L/2,-near*(W/2+.02),T.panel);wall(S.cut,L,bh,L/2,near*(W/2+.02),T.panel);
      for(let x=.6;x<L;x+=.9)for(const z of [-1,1])(z===near?S.cut:S.body).part(G.box(.05,bh,.05),{x,y:Y+bh/2,z:z*(W/2+.045),c:T.rib});
      S.body.part(G.box(.04,bh,W),{x:.0,y:Y+bh/2,z:0,c:T.panel});
      S.body.part(G.box(.06,1.2,W),{x:L-.03,y:Y+.6,z:0,c:T.panel});
      for(let k=1;k<4;k++)S.body.part(G.box(.07,.04,W),{x:L-.03,y:Y+1.2*k/4,z:0,c:T.rib});
    }
    if(V.body==='fence'){
      /* 1C82: the high fence as Malaysian lorries and trailers have it — solid boards below, open horizontal rails above,
         steel stakes along the whole length, a full-height headboard at the front and a gate of the same at the back */
      const fh=V.wallH,lb=Math.min(1.2,fh*.5),paint=T.fence||'#3d78ad',dark=T.fenceDark||'#2f5f8a',sp=L/Math.max(2,Math.round(L/1.25));
      for(const z of [-1,1]){const b=z===near?S.cut:S.body,zz=z*(W/2+.03);
        b.part(G.box(L,lb,.05),{x:L/2,y:Y+lb/2,z:zz,c:paint});                                        // the boards
        for(let yy=.2;yy<lb-.05;yy+=.2)b.part(G.box(L,.018,.06),{x:L/2,y:Y+yy,z:zz,c:dark});           // their seams
        const n=4;for(let k=1;k<=n;k++){const y=lb+(fh-lb)*k/n;b.part(G.box(L,.09,.06),{x:L/2,y:Y+y-.045,z:zz,c:paint})}   // the rails
        for(let x=0;x<=L+1e-6;x+=sp)b.part(G.box(.09,fh+.06,.09),{x:Math.min(L-.045,Math.max(.045,x)),y:Y+(fh+.06)/2,z:z*(W/2+.045),c:dark})}   // the stakes
      // the headboard (front): solid, a little higher than the sides, with ribs
      S.body.part(G.box(.08,fh+.12,W+.1),{x:L-.04,y:Y+(fh+.12)/2,z:0,c:paint});
      for(let k=1;k<6;k++)S.body.part(G.box(.1,.035,W+.1),{x:L-.04,y:Y+(fh+.12)*k/6,z:0,c:dark});
      for(const z of [-1,0,1])S.body.part(G.box(.1,fh+.12,.08),{x:L-.04,y:Y+(fh+.12)/2,z:z*(W/2),c:dark});
      // the gate (back): boards and rails across, on its two posts
      S.cut.part(G.box(.05,lb,W),{x:.02,y:Y+lb/2,z:0,c:paint});
      for(let k=1;k<=4;k++){const y=lb+(fh-lb)*k/4;S.cut.part(G.box(.06,.09,W),{x:.02,y:Y+y-.045,z:0,c:paint})}
      for(const z of [-1,1])S.body.part(G.box(.09,fh+.06,.09),{x:.045,y:Y+(fh+.06)/2,z:z*(W/2+.045),c:dark});
    }
      if(V.body==='hiab'){const cx=L+.52,cc=T.crane;
        S.paint.part(G.box(.9,.5,W+.3),{x:cx,y:r+.45,z:0,c:'#3a4049'});
        for(const z of [-1,1]){S.paint.part(G.box(.22,.16,.5),{x:cx,y:r+.42,z:z*(W/2+.1),c:cc});S.trim.part(G.box(.16,.5,.16),{x:cx,y:r+.12,z:z*(W/2+.28),c:'#30353d'})}
        S.paint.part(G.cyl(.26,.3,1.6,20),{x:cx,y:r+.7,z:.3,c:cc});
        S.paint.part(G.box(.36,.36,2.4),{x:cx,y:r+2.4,z:-.3,c:cc});S.paint.part(G.box(.3,.3,2.0),{x:cx,y:r+2.0,z:-.1,c:cc});
        S.metal.part(G.cyl(.06,.06,1.2,10,{center:true}),{x:cx+.2,y:r+1.8,z:.4,rx:-.45,c:'#e8ebee'});
        S.trim.part(G.box(.14,.3,.14),{x:cx,y:r+2.12,z:-1.45,c:'#30353d'})}
    if(V.body==='flat'||V.body==='low'){S.body.part(G.box(.08,1.1,W),{x:L-.04,y:Y+.55,z:0,c:T.frame});
      for(let x=.5;x<L;x+=1.0)for(const z of [-1,1])S.trim.part(G.box(.06,.16,.06),{x,y:Y+.02,z:z*(W/2+.04),c:'#3a4049'})}
    if(V.closed){
      const ctn=V.body==='container',cur_=V.body==='curtain',H=V.wallH,x0=ctn?-.06:0,len=ctn?V.contL:L,X=x0+len/2,top=Y+H,col=ctn?T.ctn:cur_?T.curtain:T.panel;
      if(ctn){S.body.part(G.box(len,.16,W+.1),{x:X,y:Y-.08,z:0,c:'#6f7a88'});S.body.part(G.box(V.deckL,.02,W),{x:V.deckL/2,y:Y+.005,z:0,c:'#b49a77'})}
      // far wall and front: solid; near wall and roof: cut away when the load is shown
      S.body.part(G.box(len,H,.05),{x:X,y:Y+H/2,z:-near*(W/2+.03),c:col});
      S.cut.part(G.box(len,H,.05),{x:X,y:Y+H/2,z:near*(W/2+.03),c:col});
      S.cut.part(G.box(len+.06,.07,W+.12),{x:X,y:top+.035,z:0,c:col});
      S.body.part(G.box(.07,H+.07,W+.1),{x:x0+len,y:Y+(H+.07)/2,z:0,c:col});
      const step=ctn?.28:cur_?.3:.62,ribC=ctn?'#c9d1db':cur_?T.curtainFold:T.rib;
      for(let x=x0+step;x<x0+len-.05;x+=step){S.body.part(G.box(ctn?.08:.05,H*(cur_?.94:1),.03),{x,y:Y+H/2,z:-near*(W/2+.06),c:ribC});
        S.cut.part(G.box(ctn?.08:.05,H*(cur_?.94:1),.03),{x,y:Y+H/2,z:near*(W/2+.06),c:ribC})}
      if(cur_)for(const z of [-1,1])(z===near?S.cut:S.body).part(G.box(len,.08,.07),{x:X,y:top-.04,z:z*(W/2+.06),c:T.frame});   // the curtain rail
      if(V.body==='reefer'){const ux=x0+len+.02;S.paint.part(G.box(.36,.8,W*.78),{x:ux+.18,y:top-.48,z:0,c:'#e9edf2'});
        for(let k=0;k<6;k++)S.trim.part(G.box(.012,.035,W*.6),{x:ux+.365,y:top-.72+k*.1,z:0,c:'#5a6370'});
        S.trim.part(G.box(.012,.06,W*.62),{x:ux+.37,y:top-.2,z:0,c:'#3a4049'});S.lamp.part(G.box(.012,.05,.2),{x:ux+.372,y:top-.78,z:W*.25,c:'#37d0ff',e:1})}
      // doors at the back
      S.body.part(G.box(.05,H,.02),{x:x0-.02,y:Y+H/2,z:0,c:'#b9c1cb'});
      for(const z of [-1,1]){S.body.part(G.box(.06,H,W/2-.02),{x:x0-.01,y:Y+H/2,z:z*W/4,c:col});
        for(const k of [.3,.7])S.metal.part(G.cyl(.022,.022,H-.1,8,{center:true}),{x:x0-.05,y:Y+H/2,z:z*W*k/2,c:'#dfe3e8'})}
      if(ctn)for(const x of [x0+.08,x0+len-.08])for(const z of [-1,1])for(const y of [Y+.06,top-.02])S.trim.part(G.box(.18,.14,.18),{x,y,z:z*(W/2+.02),c:'#5a6370'});
      // the BoilerMech band on the far side
      S.paint.part(G.box(len*.7,.06,.006),{x:X,y:Y+H*.18,z:-near*(W/2+.065),c:T.stripe});
    }
    const meshes={
      paint:mesh(S.paint,{spec:.85,rough:.22,metal:.04},1),metal:mesh(S.metal,{spec:1,rough:.18,metal:.92},1),rubber:mesh(S.rubber,{spec:.08,rough:.92,metal:0},1),
      trim:mesh(S.trim,{spec:.3,rough:.62,metal:.1},1),glass:mesh(S.glass,{spec:1,rough:.05,metal:.35},1),lamp:mesh(S.lamp,{spec:.4,rough:.3},1),
      body:mesh(S.body,{spec:.45,rough:.4,metal:.06},1),
      cut:mesh(S.cut,{spec:.45,rough:.4,metal:.06,blend:'alpha',opacity:1,depthWrite:true,cull:false,castShadow:true},7),
      fence:mesh(S.fence,{spec:.1,rough:.8,blend:'alpha',opacity:.16,depthWrite:false,cull:false,castShadow:false},8)};
    if(fenceLines.length){const fl=eng.mesh(G.lines(fenceLines),{type:'unlit',color:T.frame,opacity:.55,blend:'alpha',depthWrite:false});fl.order=8;grp.add(fl);meshes.lines=fl}
    if(V.body==='tipper'){const H=V.wallH,steel=T.tipper;
      S.body.part(G.box(L,H,.06),{x:L/2,y:Y+H/2,z:-near*(W/2+.03),c:steel});S.cut.part(G.box(L,H,.06),{x:L/2,y:Y+H/2,z:near*(W/2+.03),c:steel});
      for(let x=.5;x<L;x+=1.1)for(const z of [-1,1])(z===near?S.cut:S.body).part(G.box(.07,H,.05),{x,y:Y+H/2,z:z*(W/2+.07),c:T.frame});
      S.body.part(G.box(.08,H,W+.12),{x:.0,y:Y+H/2,z:0,c:steel});S.body.part(G.box(.1,H+.35,W+.12),{x:L-.05,y:Y+(H+.35)/2,z:0,c:steel});
      S.body.part(G.box(.9,.06,W+.1),{x:L+.35,y:Y+H+.32,z:0,c:steel});            // the cab shield
      S.trim.part(G.cyl(.09,.09,1.1,12),{x:L*.72,y:r+.25,z:0,rz:-.35,c:'#3a4049'})}   // the tipping ram
    const maxY=Math.max(V.artic?3.05+.6:(small?.5+1.5:V.tonnes<=5?.59+1.72:.71+2.02),Y+(V.wallH||1.2)+.1+(V.body==='reefer'?.1:0));
    return {meshes,minX,maxX:front,maxY,steerX,driveX};
  }

  /* one package: its box with lighter edges (a crate gets timber battens) */
  const shapeCache=new Map();
  function packageMesh(p,col){
    // 1C82: a package drawn as what it is — its crate or case and the items inside it in their own shapes (a tube a tube,
    // a brick a brick, a drum a drum), or a bare package (a drum, a bundle of tubes) in its own shape (packing_shapes.js)
    const SH=root.BMPackShapes;
    if(SH&&SH.packageInto&&cur&&cur.shapes&&p.u&&(p.u.items||p.u.ptype)){
      const key=[p.u.key,p.l,p.w,p.h,col].join('|');let geo=shapeCache.get(key);
      if(!geo){const b=new B3.Builder();try{SH.packageInto(b,{ptype:p.u.ptype,desc:p.u.desc,items:p.u.items,n:p.u.n},{L:p.l*.99,W:p.w*.99,H:p.h*.99},col,{budget:900})}catch(e){}
        if(b.n){geo=b.build();shapeCache.set(key,geo);if(shapeCache.size>400)shapeCache.delete(shapeCache.keys().next().value)}}
      if(geo){const m=eng.mesh(geo,{type:'std',color:'#ffffff',spec:.3,rough:.6,metal:.1});m.order=2;m.pickable=true;
        m.hitBox={min:[-p.l/2,-p.h/2,-p.w/2],max:[p.l/2,p.h/2,p.w/2]};return m}}
    const b=new B3.Builder(),l=p.l*.985,h=p.h*.985,w=p.w*.985,crate=/CRATE|CASE|WOOD|PALLET|SKID/i.test(p.u.ptype);
    const body=crate?'#c89a62':col,edge=crate?'#8d6236':B3.hex(B3.mix(col,'#ffffff',.55));
    b.part(G.box(l,h,w),{c:body});
    const t=Math.max(.012,Math.min(.035,Math.min(l,w,h)*.06));
    for(const sy of [-1,1])for(const sz of [-1,1])b.part(G.box(l+.004,t,t),{y:sy*(h/2-t/2),z:sz*(w/2-t/2),c:edge});
    for(const sx of [-1,1])for(const sz of [-1,1])b.part(G.box(t,h+.004,t),{x:sx*(l/2-t/2),z:sz*(w/2-t/2),c:edge});
    for(const sx of [-1,1])for(const sy of [-1,1])b.part(G.box(t,t,w+.004),{x:sx*(l/2-t/2),y:sy*(h/2-t/2),c:edge});
    if(crate){for(const sz of [-1,1])b.part(G.box(l*.96,t*1.2,.006),{y:0,z:sz*(w/2+.002),c:edge})}
    else if(Math.min(l,w)>.25)b.part(G.box(Math.min(.3,l*.3),.004,Math.min(.22,w*.3)),{x:l*.2,y:h/2+.002,z:0,c:'#ffffff'});
    const m=eng.mesh(b.build(),{type:'std',color:'#ffffff',spec:crate?.15:.55,rough:crate?.8:.38,metal:0});m.order=2;m.pickable=true;return m}

  function toWorld(p){return [world.cx-p[0],p[1],-p[2]]}

  function build(data){
    if(outer)eng.remove(outer);eng.clearLabels();cargo=[];selLabel=null;dimLabels=[];
    outer=eng.group();eng.add(outer);grp=eng.group();outer.add(grp);cur=data;if(!data||!data.keepView)dropped=false;if(frameOff){frameOff();frameOff=null}
    if(!data||!data.vehicle){eng.renderOnce();return}
    const V=data.vehicle,P=data.plan||{placed:[],left:[]};
    const model=vehicleModel(V);
    const cx=(model.minX+model.maxX)/2;world={cx,len:model.maxX-model.minX,maxY:model.maxY,V};
    grp.set([cx,0,0],[0,Math.PI,0]);
    // the stage: floor, a soft platform under the vehicle
    const floor=eng.mesh(G.box(400,.02,400),{type:'std',color:T.floor,spec:.05,rough:.9,metal:0});floor.position=[0,-.011,0];floor.order=-5;outer.add(floor);
    // a soft pool of light under the vehicle, fading into the floor (no hard edge)
    const R0=world.len*.78+2.5,disc=G.disc(R0,28,120),nv=disc.pos.length/3,col=new Float32Array(nv*4),c0=B3.color(T.stage),c1=B3.color(T.floor);
    for(let k=0;k<nv;k++){const d=Math.hypot(disc.pos[k*3],disc.pos[k*3+2]/.62)/R0,t=Math.max(0,Math.min(1,(d-.3)/.7)),e=t*t*(3-2*t);
      for(let c=0;c<3;c++)col[k*4+c]=c0[c]+(c1[c]-c0[c])*e;col[k*4+3]=0}
    for(let k=0;k<nv;k++)disc.pos[k*3+2]*=.62;disc.col=col;
    const stage=eng.mesh(disc,{type:'std',color:'#ffffff',spec:.12,rough:.75,metal:0});stage.position=[0,.004,0];stage.order=-4;outer.add(stage);
    cutMeshes=[model.meshes.cut].filter(Boolean);fenceMeshes=[model.meshes.fence,model.meshes.lines].filter(Boolean);
    // the packages, in their groups' colours
    const groups=[...new Set(P.placed.map(p=>p.u.group||'—'))];
    for(const p of P.placed){
      const col=(data.colors&&data.colors[p.u.group||'—'])||PALETTE[groups.indexOf(p.u.group||'—')%PALETTE.length];   // 1C82: the page's own colours, when it gives them
      const m=packageMesh(p,col);
      const lx=V.deckL-(p.x+p.l/2),ly=V.deckY+p.y+p.h/2,lz=-V.deckW/2+p.z+p.w/2;
      m.userData={key:p.key};m._y=ly;m.set([lx,ly,lz]);grp.add(m);cargo.push({m,p,col,pos:[lx,ly,lz]});
      // 1C82: lashing — a package riding on another, or standing higher than the fence, is strapped down to the deck:
      // ratchet straps over its top and down both sides (orange), so nothing on top can slide or blow off
      const onTop=p.y>.01&&!V.closed,above=!V.closed&&V.wallH>0&&p.y+p.h>V.wallH-.05;
      if(onTop||above){const sb=new B3.Builder(),down=p.y+p.h,top=p.h/2,n=p.l>1.6?2:1,c='#e8892b',w=p.w;
        for(let k=0;k<n;k++){const x=n===1?0:(k?1:-1)*p.l/4;
          sb.box(.05,.014,w+.03,{x,y:top+.007,z:0,c,center:true});
          for(const sz of [-1,1])sb.box(.05,down,.012,{x,y:top-down/2,z:sz*(w/2+.009),c,center:true})}
        const sm=eng.mesh(sb.build(),{type:'std',color:'#ffffff',spec:.2,rough:.6,metal:0});sm.order=3;m.add(sm)}}
    // what does not fit stands on the ground beside the lorry
    let gx=V.deckL;
    for(const u of (P.left||[]).slice(0,24)){if(!u.l)continue;const l=Math.min(u.l,6),w=Math.min(u.w,3),h=Math.min(u.h,3.5);
      const m=eng.mesh(G.box(l,h,w),{type:'std',color:T.ghost,opacity:.5,blend:'alpha',depthWrite:false,spec:.2});m.order=6;
      gx-=l/2;m.set([gx,h/2,-(V.deckW/2+1.3+w/2)]);gx-=l/2+.35;m.pickable=true;m.userData={key:u.key,left:true};grp.add(m)}
    if((P.left||[]).some(u=>u.l)){const el=lab(`${P.left.length} not on board`,'bad');eng.label(el,()=>toWorld([V.deckL-.8,1.2,-(V.deckW/2+1.6)]),{ax:.5,ay:1})}
    // the lorry itself can be clicked to look inside
    hitLorry=new B3.Obj(null,null);hitLorry.pickable=true;hitLorry.hitBox={min:[model.minX,0,-1.3],max:[model.maxX,model.maxY,1.3]};hitLorry.userData={lorry:true};grp.add(hitLorry);
    // labels: the deck's size, shown with the load
    const dl=lab(`Deck ${V.deckL.toFixed(2)} × ${V.deckW.toFixed(2)} m`,'dim');if(!Array.isArray(data.tags))dimLabels.push(eng.label(dl,()=>toWorld([V.deckL/2,V.deckY+.02,Array.isArray(data.axles)?V.deckW/2+.2:-V.deckW/2-.2]),{ax:.5,ay:0,when:()=>mode==='load'}));
    const hh=V.closed||['fence','tipper'].includes(V.body)?V.wallH:null;
    if(hh){const hl=lab(V.body==='fence'?`Fence ${hh.toFixed(2)} m`:`${V.closed?'Inside':'Body'} height ${hh.toFixed(2)} m`,'dim');if(!Array.isArray(data.tags))dimLabels.push(eng.label(hl,()=>toWorld([0,V.deckY+hh,V.deckW/2]),{ax:0,ay:.5,when:()=>mode==='load'}))}   // 1C82: with names on the stacks, the side panel says the height
    // 1C82: the weight on each axle against its limit, under the wheels (from the load plan)
    if(Array.isArray(data.axles)&&Array.isArray(V.axleAt)){const tr=data.axles.filter(a=>a.unit!=='prime mover'),rear=V.artic?tr:tr.filter((a,k)=>k>=tr.length-V.axleAt.length);
      // axles closer than 1.85 m share their load: one label for the group, under its middle
      const grpA=[];rear.forEach((a,k)=>{const x=V.axleAt[k];if(x==null)return;const g=grpA[grpA.length-1];if(g&&x-g.x1<=1.85){g.list.push(a);g.x1=x}else grpA.push({x0:x,x1:x,list:[a]})});
      // the steering axle (and the prime mover's drive axles): under the cab, where the model has them
      const fr=V.artic?data.axles.filter(a=>a.unit==='prime mover'):tr.filter((a,k)=>k<tr.length-V.axleAt.length);
      const put=(list,x)=>{if(!list.length||x==null)return;const worst=Math.max(...list.map(a=>a.pct));const el=lab(list.map(a=>esc(a.label)).join('<br>'),worst>1?'bad':worst>.95?'warn':'ok');
        dimLabels.push(eng.label(el,()=>toWorld([x,0,-V.deckW/2-.5]),{ax:.5,ay:0,when:()=>mode==='load',collide:true,prio:1e6}))};
      if(V.artic)put(fr,model.steerX!=null&&model.driveX!=null?(model.steerX+model.driveX)/2:model.steerX);else put(fr,model.steerX);   // the prime mover's axles in one label, under it
      for(const g of grpA){const worst=Math.max(...g.list.map(a=>a.pct)),txt=g.list.map(a=>esc(a.label)).join('<br>');
        const el=lab(txt,worst>1?'bad':worst>.95?'warn':'ok'),x=(g.x0+g.x1)/2;
        dimLabels.push(eng.label(el,()=>toWorld([V.deckL-x,0,-V.deckW/2-.5]),{ax:.5,ay:0,when:()=>mode==='load',collide:true,prio:1e6}))}}
    // 1C82: a short name on each stack of the load (the page gives them), shown with the load
    if(Array.isArray(data.tags))for(const t of data.tags.slice(0,40)){const el=lab(esc(t.text),'lz3-ptag'+(t.cls?' lz3-p'+t.cls:''));
      dimLabels.push(eng.label(el,()=>toWorld([V.deckL-t.x,V.deckY+t.y,-V.deckW/2+t.z]),{ax:.5,ay:1,when:()=>mode==='load'&&!sel,inside:true,collide:true,prio:t.prio||0}))}
    // shadows and framing
    const R=.5*Math.hypot(world.len,world.maxY,3)+.4;world.R=R;
    eng.theme.shadow=Object.assign({},T.shadow,{center:[0,1.2,0],radius:Math.max(6,R*1.15)});
    orbit.minDist=Math.max(2,R*.3);orbit.maxDist=R*7;eng.cam.near=Math.max(.05,R/120);eng.cam.far=R*60;eng.theme.fogNear=R*2.6;eng.theme.fogFar=R*9;
    const closed=V.closed;
    for(const c of cargo)c.m.visible=!closed||mode==='load';
    setCut(mode==='load'?1:0,true);
    if(!data.keepView){const v=views().hero;orbit.target=v.target;orbit.dist=v.distance;orbit.theta=v.theta;orbit.phi=v.phi;orbit.tween=null}
    orbit.home=Object.assign({},views().hero,{dist:views().hero.distance});orbit.auto=mode==='outside'?.1:0;orbit.apply();
    if(!closed&&!data.keepView)drop();else if(mode==='load'&&!data.keepView)drop();
    applySel();eng.renderOnce()}

  function views(){if(!world)return {};const R=world.R,V=world.V,dc=toWorld([V.deckL/2,V.deckY+.8,0]),mid=[0,world.maxY*.45,0];
    const z=(cur&&cur.zoom>0)?cur.zoom:1;   // 1C82: a page may frame the lorry tighter
    const fit=k=>z*_fit(k),_fit=k=>{const asp=Math.max(.5,(canvas.clientWidth||1)/Math.max(1,canvas.clientHeight||1)),hf=eng.cam.fov*Math.PI/360;return R/Math.sin(Math.min(hf,Math.atan(Math.tan(hf)*asp)))*k*(asp<.9?1.12:1)};
    const up=[0,world.maxY*.5,0];
    return {hero:{target:up,distance:fit(.92),theta:-.55,phi:1.25},side:{target:up,distance:fit(.9),theta:0,phi:1.5},top:{target:[0,0,0],distance:fit(.95),theta:0,phi:.05},
      back:{target:[mid[0],mid[1],0],distance:fit(.8),theta:Math.PI/2,phi:1.38},inside:{target:[dc[0],dc[1]+.3,dc[2]],distance:fit(.78),theta:.42,phi:.95}}}

  /* the packages drop onto the deck in the order they are loaded */
  function drop(){if(!cargo.length)return;dropped=true;const n=cargo.length,gap=Math.min(.07,2.4/n);dropAt=eng.time;
    for(const c of cargo){c.m.visible=true;c.m.set([c.pos[0],c.pos[1]+3.2,c.pos[2]])}
    if(frameOff)frameOff();
    frameOff=eng.onFrame(t=>{let done=true;for(const c of cargo){const k=Math.max(0,Math.min(1,(t-dropAt-c.p.order*gap)/.62));if(k<1)done=false;
        const e=k<1?1-Math.pow(1-k,3)+Math.sin(k*Math.PI)*.04:1;c.m.set([c.pos[0],c.pos[1]+(1-e)*3.2,c.pos[2]])}
      if(done&&frameOff){const f=frameOff;frameOff=null;setTimeout(f,0)}});
    if(matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)dropAt=-99}

  let cutK=0,cutTo=0,cutOff=null;
  function setCut(k,now){cutTo=k;if(now){cutK=k;paintCut();return}
    if(cutOff)return;cutOff=eng.onFrame((t,dt)=>{cutK+=(cutTo-cutK)*Math.min(1,dt*7);if(Math.abs(cutTo-cutK)<.01){cutK=cutTo;const f=cutOff;cutOff=null;setTimeout(f,0)}paintCut()})}
  function paintCut(){for(const m of cutMeshes){m.mat.opacity=1-cutK*.93;m.mat.depthWrite=cutK<.5;m.mat.castShadow=cutK<.5}
    for(const m of fenceMeshes)m.mat.opacity=(m.mat.type==='unlit'?.55:.16)*(1-cutK*.6)}

  function setMode(m,fly){
    if(!cur)return;mode=m==='load'?'load':'outside';
    const closed=cur.vehicle.closed;
    if(mode==='load'){for(const c of cargo)c.m.visible=true;if(closed&&!dropped)drop();setCut(1);orbit.auto=0;if(fly!==false)go('inside')}
    else{setCut(0);if(closed)setTimeout(()=>{if(mode==='outside')for(const c of cargo)c.m.visible=false},350);orbit.auto=.1;if(fly!==false)go('hero')}
    if(opt.onMode)opt.onMode(mode)}
  function go(v){const p=views()[v]||views().hero;orbit.flyTo(p,900)}

  function applySel(){for(const c of cargo){c.m.hi=sel&&c.p.key===sel?.9:0;c.m.mat.opacity=1}
    if(selLabel){selLabel.el.remove();eng.labels.splice(eng.labels.indexOf(selLabel),1);selLabel=null}
    const c=cargo.find(x=>x.p.key===sel);if(!c)return;const p=c.p,u=p.u;
    const el=lab(`<b>${esc(u.key)}</b><em>${r2(p.l)} × ${r2(p.w)} × ${r2(p.h)} m${u.kg?' · '+esc(fmtKg(u.kg)):''}</em>`,'sel');
    selLabel=eng.label(el,()=>{const q=c.m.position;return [world.cx-q[0],q[1]+p.h/2+.05,-q[2]]},{ax:.5,ay:1,when:()=>c.m.visible})}

  let downAt=null;
  canvas.addEventListener('pointerdown',e=>{downAt=[e.clientX,e.clientY]});
  canvas.addEventListener('pointerup',e=>{if(!downAt||Math.hypot(e.clientX-downAt[0],e.clientY-downAt[1])>5)return;downAt=null;
    const h=eng.pick(e.clientX,e.clientY,o=>o.visible&&!(mode==='load'&&o.userData&&o.userData.lorry));   // 1C82: with the load shown, the lorry's own hit box does not hide the packages
    if(h&&h.obj.userData.key){sel=h.obj.userData.key;applySel();if(opt.onPick)opt.onPick(sel);return}
    if(h&&h.obj.userData.lorry&&mode!=='load'){setMode('load');return}
    if(sel){sel=null;applySel();if(opt.onPick)opt.onPick(null)}});
  canvas.addEventListener('dblclick',()=>setMode(mode==='load'?'outside':'load'));
  eng.start();
  const api={
    show(data){build(data)},
    update(data){build(Object.assign({},data,{keepView:true}))},
    mode(m,fly){setMode(m,fly)},   // 1C82: fly=false keeps the camera where it is
    view(v){if(v==='inside'&&mode!=='load'){setMode('load');return}go(v)},
    select(key){sel=key||null;applySel();const c=cargo.find(x=>x.p.key===sel);if(c&&mode==='load'){const q=c.m.position;orbit.flyTo({target:[world.cx-q[0],q[1],-q[2]],distance:Math.max(3.2,world.R*.75)},700)}},
    replay(){if(mode!=='load')setMode('load',false);drop()},
    theme(t){themeName=t==='dark'?'dark':'light';T=TH[themeName];Object.assign(eng.theme,T);eng.sky=T.skyBox;if(cur)build(Object.assign({},cur,{keepView:true}))},
    active(on){eng.setActive(!!on);if(on)eng.renderOnce()},
    resize(){eng.resize(true);eng.renderOnce()},
    snapshot(){try{eng.renderOnce();return canvas.toDataURL('image/png')}catch(_){return ''}},
    dispose(){if(frameOff)frameOff();if(cutOff)cutOff();try{orbit.detach()}catch(_){}try{eng.dispose()}catch(_){}host.innerHTML=''},
    get modeName(){return mode},engine:eng,orbit};
  return api}

root.BMLorry3D={create,TH};   // 1C82: the scene colours, shared with the Combine view
})(typeof window!=='undefined'?window:globalThis);
