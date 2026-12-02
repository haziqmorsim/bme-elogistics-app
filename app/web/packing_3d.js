/* BoilerMech V1C·5 — packing_3d.js: one package drawn to scale, with what is inside it.

   Everything on screen uses the same scale (1 unit = 1 metre): the package is exactly the L × W × H of the packing
   list, a tube is a cylinder of its real diameter, a brick is a block of its real size, and the figure standing next
   to the package is 1.75 m tall so the size can be judged at a glance. The floor grid is 1 m squares.

   BMPack3D.create(host, {onPick, theme}) -> viewer
     viewer.show({box:{L,W,H}, layout, lines:[{name, color, est}], guests:[{id, at:[x,y,z], size:[dx,dy,dz]}], sel})
     viewer.select(line | null)   viewer.view('iso' | 'top' | 'side' | 'front')   viewer.toggle('free' | 'person', on)
     viewer.theme('light' | 'dark')   viewer.active(bool)   viewer.dispose()
   layout is the result of BMPackFit.layout (packing_fit.js). Needs bm3d.js.
   V1C·12: every item is drawn as what it is (packing_shapes.js — a fan with its scroll and motor, a drum with heads and
   nozzles, a tube you can look into, a bag, a pail …) inside the room the fit engine gives it; the package itself is drawn
   as its packaging (a timber crate with slats, a plywood case, a pallet) and lit like a product shot with soft shadows. */
(function(){
'use strict';
const TH={
  light:{bg:'#e9eef4',fog:'#e9eef4',fogNear:60,fogFar:400,sky:'#ffffff',gnd:'#97a3b2',hor:'#dce4ed',light:[-.45,.82,.4],lightC:'#ffffff',lightK:1.12,rim:.1,rimC:'#ffffff',spec:.5,bloom:0,emisBoost:1.2,
         pbr:true,metal:.3,rough:.5,detail:.24,panel:1.4,grade:{exposure:1.1,contrast:1.04,sat:1.02,lift:[0,0,0],gain:[1,1,1]},vignette:.12,grain:.008,shadow:{strength:.5,bias:.0012,size:2048},cine:{ca:0,flare:0,letter:0},
         floor:'#dde3ea',grid:'#c4ccd6',grid2:'#a7b1be',edge:'#1d2733',face:'#5b7aa8',wood:'#b78b57',free:'#16a36b',person:'#5d6b7c',guest:'#7a5cd0'},
  dark:{bg:'#172030',fog:'#172030',fogNear:60,fogFar:400,sky:'#8ea2bb',gnd:'#1a212c',hor:'#3a475b',light:[-.45,.82,.4],lightC:'#fff1e0',lightK:1.22,rim:.2,rimC:'#9fc8ff',spec:.55,bloom:0,emisBoost:1.45,
        pbr:true,metal:.34,rough:.48,detail:.28,panel:1.4,grade:{exposure:1.22,contrast:1.05,sat:1,lift:[.01,.012,.02],gain:[1.02,1,.98]},vignette:.2,grain:.016,shadow:{strength:.62,bias:.0012,size:2048},cine:{ca:0,flare:0,letter:0},
        floor:'#212a37',grid:'#303b4a',grid2:'#435064',edge:'#e6ebf2',face:'#7fa2d8',wood:'#c29a68',free:'#3ddc97',person:'#9aa7b8',guest:'#b79cff'}};
const fmt=v=>(Math.round(v*100)/100).toString();

function create(host,opt){
  opt=opt||{};
  const B3=window.BM3D;if(!B3||!B3.supported||!B3.supported())return null;
  host.classList.add('pk3');
  host.innerHTML='<canvas class="pk3-canvas" aria-label="Package drawn to scale"></canvas><div class="pk3-labels" aria-hidden="true"></div>';
  const canvas=host.querySelector('canvas'),layer=host.querySelector('.pk3-labels');
  let theme=opt.theme==='dark'?'dark':'light',T=TH[theme];
  const eng=B3.create(canvas,{theme:T,labelLayer:layer,dprMax:2,fov:32,near:.05,far:400,bloom:false});
  if(!eng){host.innerHTML='';return null}
  const G=B3.geo,M4=B3.M4;
  const orbit=new B3.Orbit(eng,{target:[0,.5,0],distance:8,theta:.72,phi:1.05,minDist:.6,maxDist:120,minPhi:.05,maxPhi:1.5,damping:.14,zoomNeedsFocus:false});
  let grp=null,cur=null,show={free:true,person:true,crate:true},sel=null,meshes=new Map(),hits=[];
  const lab=(text,cls)=>{const e=document.createElement('div');e.className='pk3-lab'+(cls?' '+cls:'');const i=document.createElement('span');i.textContent=text;e.append(i);return e};
  const add=(m,order)=>{if(order!=null)m.order=order;grp.add(m);return m};

  /* one piece of an item, centred at c, lying as the block says */
  function piece(b,blk,c,shade){
    const SH=window.BMPackShapes,info=(cur&&cur.lines&&cur.lines[blk.line])||{};
    if(SH){try{SH.draw(b,blk,c,shade,{form:info.form,desc:info.name,n:blk.n});return}catch(e){try{console.error('3D packing · shape of '+(info.name||''),e)}catch(_){}}}
    const d=blk.o,g=blk.g,col=shade;
    if(blk.kind==='tube'||blk.kind==='shell'){
      const len=blk.axis==='x'?d[0]:blk.axis==='y'?d[1]:d[2],r=g.d/2,seg=blk.kind==='shell'?40:(blk.n>220?8:blk.n>60?10:16);
      const rot=blk.axis==='x'?{rz:Math.PI/2}:blk.axis==='z'?{rx:Math.PI/2}:{};
      if(blk.kind==='shell'){
        const n=Math.max(1,Math.min(6,g.nest||1));
        for(let k=0;k<n;k++){const rr=r-k*Math.max(.012,(g.t||.008)*1.6);b.part(G.cyl(rr,rr,len,seg,{center:true,top:false,bottom:false}),Object.assign({x:c[0],y:c[1],z:c[2],c:col},rot))}
        return}
      b.part(G.cyl(r*.985,r*.985,len*.998,seg,{center:true}),Object.assign({x:c[0],y:c[1],z:c[2],c:col},rot));return}
    if(blk.kind==='beam'){
      // an I / C / L section built from its web and flanges, to its real depth and width
      const along=blk.axis==='x'?0:2,len=d[along]*.998;const h=blk.turn?g.b:g.h,w=blk.turn?g.h:g.b;      // h = up, w = across
      const t=Math.max(.006,Math.min(h,w)*.09),sec=g.sec||'I';
      const put=(sx,sy,sz,ox,oy,oz)=>b.part(G.box(sx,sy,sz),{x:c[0]+ox,y:c[1]+oy,z:c[2]+oz,c:col});
      const bar=(up,across,oy,oa)=>along===0?put(len,up,across,0,oy,oa):put(across,up,len,oa,oy,0);
      const H=blk.turn?w:h,W=blk.turn?h:w;                                                                  // drawn box: H up, W across (= d[1], d[other])
      if(sec==='I'){if(!blk.turn){bar(t,W,H/2-t/2,0);bar(t,W,-H/2+t/2,0);bar(H-2*t,t,0,0)}else{bar(H,t,0,W/2-t/2);bar(H,t,0,-W/2+t/2);bar(t,W-2*t,0,0)}}
      else if(sec==='C'){if(!blk.turn){bar(t,W,H/2-t/2,0);bar(t,W,-H/2+t/2,0);bar(H-2*t,t,0,-W/2+t/2)}else{bar(H,t,0,W/2-t/2);bar(H,t,0,-W/2+t/2);bar(t,W-2*t,-H/2+t/2,0)}}
      else{bar(t,W,-H/2+t/2,0);bar(H,t,0,-W/2+t/2)}
      return}
    if(blk.kind==='bulk'){                                          // a lot of loose small parts: a low heap the size of its volume
      b.part(G.box(d[0]*.97,d[1]*.97,d[2]*.97),{x:c[0],y:c[1]-d[1]*.015,z:c[2],c:col});return}
    const s=g.soft?.94:.985;
    b.part(G.box(d[0]*s,d[1]*(g.soft?.9:s),d[2]*s),{x:c[0],y:c[1],z:c[2],c:col})}

  function person(b,x,z){
    const c=T.person,vest='#f07c2a',hat='#f2c230',skin=theme==='dark'?'#c9a58a':'#b98e72',pants=theme==='dark'?'#4a5a72':'#3d4d66';   // 1.75 m
    b.part(G.box(.13,.82,.15),{x:x-.09,y:.43,z,c:pants});b.part(G.box(.13,.82,.15),{x:x+.09,y:.43,z,c:pants});
    b.part(G.box(.15,.06,.22),{x:x-.09,y:.03,z:z+.03,c:'#2b2f35'});b.part(G.box(.15,.06,.22),{x:x+.09,y:.03,z:z+.03,c:'#2b2f35'});
    b.part(G.box(.4,.6,.22),{x,y:1.15,z,c:vest});b.part(G.box(.41,.04,.23),{x,y:1.0,z,c:'#e8edf2'});b.part(G.box(.41,.04,.23),{x,y:1.2,z,c:'#e8edf2'});
    b.part(G.box(.1,.56,.12),{x:x-.26,y:1.16,z,c:vest});b.part(G.box(.1,.56,.12),{x:x+.26,y:1.16,z,c:vest});
    b.part(G.box(.09,.08,.1),{x:x-.26,y:.84,z,c:skin});b.part(G.box(.09,.08,.1),{x:x+.26,y:.84,z,c:skin});
    b.part(G.cyl(.05,.05,.06,10,{center:true}),{x,y:1.48,z,c:skin});b.part(G.sphere(.115,14,10),{x,y:1.6,z,c:skin});
    b.part(G.sphere(.13,14,8),{x,y:1.66,z,sy:.75,c:hat});b.part(G.cyl(.16,.16,.015,16,{center:true}),{x,y:1.635,z,c:hat})}

  function build(data){
    if(grp)eng.remove(grp);eng.clearLabels();meshes=new Map();hits=[];
    grp=eng.group();eng.add(grp);cur=data;
    if(!data)return;
    const L=data.box.L,W=data.box.W,H=data.box.H,ox=-L/2,oz=-W/2,lay=data.layout||{};
    const span=Math.max(L,W)+6,half=Math.ceil(span/2);
    // floor and the 1 m grid
    add(eng.mesh(G.box(half*2,.02,half*2),{type:'std',color:T.floor,spec:.05}),-5).position=[0,-.012,0];
    const g1=[],g5=[];for(let i=-half;i<=half;i++){(i%5===0?g5:g1).push([[i,0,-half],[i,0,half]],[[-half,0,i],[half,0,i]])}
    add(eng.mesh(G.lines(g1),{type:'unlit',color:T.grid}),-4);add(eng.mesh(G.lines(g5),{type:'unlit',color:T.grid2}),-4);
    // the package as its packaging (timber crate, plywood case, pallet) — or, for steel shipped as it is, its outline
    const SH=window.BMPackShapes,kind=String(data.ptype||'').toUpperCase();let packed=null;
    if(SH&&show.crate&&/CRATE|CASE|BOX|PALLET|SKID/.test(kind)){const fb=new B3.Builder(),sb=new B3.Builder();
      try{packed=SH.crate(fb,sb,L,W,H,kind,T.wood)}catch(e){packed=null}
      if(packed){add(eng.mesh(fb.build(),{type:'std',color:'#ffffff',spec:.12,rough:.85,metal:0,detail:.5,panel:.16}),2);
        if(sb.n)add(eng.mesh(sb.build(),{type:'std',color:'#ffffff',opacity:packed==='case'?.14:.3,blend:'alpha',depthWrite:false,cull:false,spec:.05,rough:.9,metal:0}),9)}}
    if(!packed){
    const c8=[[0,0,0],[L,0,0],[L,0,W],[0,0,W],[0,H,0],[L,H,0],[L,H,W],[0,H,W]].map(p=>[p[0]+ox,p[1],p[2]+oz]);
    const E=[[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]].map(([a,b])=>[c8[a],c8[b]]);
    const tb=new B3.Builder(),tw=Math.max(.006,Math.min(L,W,H)*.007);
    for(const [a,b] of E){const dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2];tb.part(G.box(Math.abs(dx)||tw,Math.abs(dy)||tw,Math.abs(dz)||tw),{x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,z:(a[2]+b[2])/2,c:T.edge})}
    add(eng.mesh(tb.build(),{type:'std',color:'#ffffff',spec:.1}),2);
    const face=add(eng.mesh(G.box(L,H,W),{type:'std',color:T.face,opacity:.07,blend:'alpha',depthWrite:false,cull:false,spec:0}),9);face.position=[0,H/2,0]}
    // size labels on three edges
    eng.label(lab('L '+fmt(L)+' m','dim'),[0,0,W/2+Math.max(.12,W*.04)],{ax:.5,ay:0});
    eng.label(lab('W '+fmt(W)+' m','dim'),[L/2+Math.max(.12,L*.02),0,0],{ax:0,ay:.5});
    eng.label(lab('H '+fmt(H)+' m','dim'),[L/2+Math.max(.1,L*.015),H/2,W/2],{ax:0,ay:.5});   // V1C·13: on the far edge — the 1.75 m figure stands at the near one
    // items
    const lines=data.lines||[];
    const perLine=new Map();
    const bucket=k=>{if(!perLine.has(k))perLine.set(k,new B3.Builder());return perLine.get(k)};
    for(const blk of lay.blocks||[]){
      const info=lines[blk.line]||{},col=info.color||'#8899aa',b=bucket(blk.line);
      if(info.form==null&&SH)try{info.form=SH.form(info.name,blk.g)}catch(e){info.form=''}
      const P=window.BMPackFit.pieces(blk,2500);
      for(const p of P)piece(b,blk,[p[0]+ox,p[1],p[2]+oz],col);
      const hit=new B3.Obj(null,null);hit.pickable=true;hit.hitBox={min:[blk.at[0]+ox,blk.at[1],blk.at[2]+oz],max:[blk.at[0]+blk.size[0]+ox,blk.at[1]+blk.size[1],blk.at[2]+blk.size[2]+oz]};hit.userData={line:blk.line};grp.add(hit);hits.push(hit)}
    if(lay.bent){for(const t of lay.bent.tubes){const info=lines[t.line]||{},b=bucket(t.line);
        b.add(G.tube(t.path.map(p=>[p[0]+ox,p[1],p[2]+oz]),t.d/2,lay.bent.tubes.length>90?6:8),null,info.color||'#8899aa')}
      for(const k of new Set(lay.bent.lines)){const hit=new B3.Obj(null,null);hit.pickable=true;hit.hitBox={min:[ox,0,oz],max:[ox+L,H,oz+W]};hit.userData={line:k};grp.add(hit);hits.push(hit)}}
    for(const [k,b] of perLine){const info=lines[k]||{};
      const m=add(eng.mesh(b.build(),info.est?{type:'std',color:'#ffffff',opacity:.62,blend:'alpha',spec:.12,cull:false}:{type:'std',color:'#ffffff',spec:.5,cull:false}),info.est?6:1);meshes.set(k,m)}
    // whole cases moved into this package
    if(data.guests&&data.guests.length){const gb=new B3.Builder();
      for(const q of data.guests){gb.part(G.box(q.size[0]*.985,q.size[1]*.985,q.size[2]*.985),{x:q.at[0]+q.size[0]/2+ox,y:q.at[1]+q.size[1]/2,z:q.at[2]+q.size[2]/2+oz,c:T.guest});
        if(SH)try{const cx=q.at[0]+q.size[0]/2+ox,cz=q.at[2]+q.size[2]/2+oz,fb=new B3.Builder(),sb=new B3.Builder();SH.crate(fb,sb,q.size[0]*.99,q.size[1]*.99,q.size[2]*.99,'CASE',T.wood);
          const fm=add(eng.mesh(fb.build(),{type:'std',color:'#ffffff',spec:.1,rough:.85,metal:0}),2);fm.position=[cx,q.at[1],cz]}catch(e){}
        eng.label(lab(q.id,'guest'),[q.at[0]+q.size[0]/2+ox,q.at[1]+q.size[1],q.at[2]+q.size[2]/2+oz],{ax:.5,ay:1})}
      add(eng.mesh(gb.build(),{type:'std',color:'#ffffff',spec:.25}),1)}
    // the biggest room left
    const sp=(lay.room||[])[0];
    if(sp&&sp.vol>=.03&&show.free&&!lay.bent){
      const f=add(eng.mesh(G.box(sp.sx*.99,sp.sy*.99,sp.sz*.99),{type:'std',color:T.free,opacity:.2,blend:'alpha',depthWrite:false,cull:false,spec:0}),8);
      f.position=[sp.x+sp.sx/2+ox,sp.y+sp.sy/2,sp.z+sp.sz/2+oz];
      const q=[[0,0,0],[1,0,0],[1,0,1],[0,0,1],[0,1,0],[1,1,0],[1,1,1],[0,1,1]].map(p=>[sp.x+p[0]*sp.sx+ox,sp.y+p[1]*sp.sy,sp.z+p[2]*sp.sz+oz]);
      add(eng.mesh(G.lines([[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]].map(([a,b])=>[q[a],q[b]])),{type:'unlit',color:T.free}),8);
      eng.label(lab((lay.reliable?'':'≈ ')+(sp.floor===false?'free on top ':'free floor ')+fmt(sp.sx)+' × '+fmt(sp.sz)+' × '+fmt(sp.sy)+' m','free'),[sp.x+sp.sx/2+ox,sp.y+sp.sy,sp.z+sp.sz/2+oz],{ax:.5,ay:1})}
    // the 1.75 m figure
    if(show.person){const pb=new B3.Builder();const px=-L/2-.55,pz=W/2+.35;person(pb,px,pz);add(eng.mesh(pb.build(),{type:'std',color:'#ffffff',spec:.1}),1);
      eng.label(lab('1.75 m','person'),[px,1.78,pz],{ax:.5,ay:1})}
    applySel();
    // V1C·16: the figure stands beside the package — keep it in the picture, and fit the narrower side of the stage
    // (a tall, narrow stage cut the figure and the crate at the sides)
    const R=.5*Math.hypot(L+(show.person?1.3:0),W,Math.max(H,1.8))+.6;
    const asp=Math.max(.35,(canvas.clientWidth||1)/Math.max(1,canvas.clientHeight||1)),hf=eng.cam.fov*Math.PI/360;
    const dist=R/Math.sin(Math.min(hf,Math.atan(Math.tan(hf)*asp)))*.94;
    orbit.minDist=Math.max(.4,R*.25);orbit.maxDist=dist*5;eng.cam.near=Math.max(.02,dist/300);eng.cam.far=dist*30;
    eng.theme.fogNear=dist*4;eng.theme.fogFar=dist*14;
    if(T.shadow)eng.theme.shadow=Object.assign({},T.shadow,{center:[0,Math.min(H,2.4)/2,0],radius:Math.max(2.2,R*1.35)});
    if(!data.keepView){orbit.target=[0,Math.min(H,2.4)/2,0];orbit.dist=dist;orbit.theta=.72;orbit.phi=1.05;orbit.tween=null}
    orbit.home={target:[0,Math.min(H,2.4)/2,0],dist,theta:.72,phi:1.05};orbit.apply();
    eng.renderOnce()}

  function applySel(){for(const [k,m] of meshes){m.hi=sel!=null&&k===sel?.85:0;m.mat.opacity=sel!=null&&k!==sel?(m.mat.blend==='alpha'?.28:1):(m.mat.blend==='alpha'?.62:1)}}

  let downAt=null;
  canvas.addEventListener('pointerdown',e=>{downAt=[e.clientX,e.clientY]});
  canvas.addEventListener('pointerup',e=>{if(!downAt||Math.hypot(e.clientX-downAt[0],e.clientY-downAt[1])>5)return;
    const h=eng.pick(e.clientX,e.clientY);const line=h?h.obj.userData.line:null;if(opt.onPick)opt.onPick(line)});
  eng.start();
  const api={
    show(data){build(data)},
    select(line){sel=line;applySel()},
    view(v){if(!cur)return;const h=orbit.home;const p={iso:{theta:.72,phi:1.05},top:{theta:0,phi:.06},side:{theta:0,phi:1.5},front:{theta:Math.PI/2,phi:1.5}}[v]||{theta:.72,phi:1.05};
      orbit.flyTo({target:h.target,dist:h.dist,theta:p.theta,phi:p.phi},520)},
    toggle(k,on){show[k]=!!on;if(cur)build(Object.assign({},cur,{keepView:true}))},
    theme(t){theme=t==='dark'?'dark':'light';T=TH[theme];Object.assign(eng.theme,T);if(cur)build(Object.assign({},cur,{keepView:true}))},
    active(on){eng.setActive(!!on);if(on)eng.renderOnce()},
    resize(){eng.resize(true);eng.renderOnce()},
    refit(){eng.resize(true);if(cur)build(Object.assign({},cur,{keepView:false}));else eng.renderOnce()},
    dispose(){try{eng.dispose()}catch(e){}host.innerHTML=''},
    engine:eng,orbit};
  return api}

window.BMPack3D={create};
})();
