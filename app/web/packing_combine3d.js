/* BoilerMech 1C82 — packing_combine3d.js: the Combine steps in 3D (all the ticked ones at once).

   The receiving package drawn to its real size as an open crate you can see into: what it holds now at the bottom
   (its fill), and the contents of the packages that go into it as layers on top — each in its own colour, with its
   share. Beside it the packages that go in, with their own contents. "Before" shows them apart; "After" moves the
   contents into the receiving package and leaves the emptied ones as outlines (they are not shipped).

   window.BMCombine3D.create(host, {theme}) → {show(steps, phase), phase('before'|'after'), view(name), active(on), theme(t), dispose()} */
(function(root){
'use strict';
const COL={host:'#5f7d95',guest:['#e0814a','#2fa37c','#b764c9','#d6a533'],wood:'#c9a978',woodDark:'#a88b5d'};
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pc=v=>Math.round(v*100)+'%';
const dims=d=>{const L=+d.L||+d.l||1,W=+d.W||+d.w||1,H=+d.H||+d.h||1;return {L,W,H}};

function create(host,opt){
  opt=opt||{};const B3=root.BM3D,LT=root.BMLorry3D&&root.BMLorry3D.TH;
  if(!B3||!B3.supported||!B3.supported()||!LT)return null;
  host.classList.add('lz3');
  host.innerHTML='<canvas class="lz3-canvas" aria-label="The step in 3D"></canvas><div class="lz3-labels" aria-hidden="true"></div>';
  const canvas=host.querySelector('canvas'),layer=host.querySelector('.lz3-labels');
  let T=LT[opt.theme==='dark'?'dark':'light'];
  const eng=B3.create(canvas,{theme:T,labelLayer:layer,dprMax:opt.dpr||2,fov:30,near:.05,far:200,bloom:true,sky:T.skyBox,preserve:!!opt.preserve});
  if(!eng){host.innerHTML='';return null}
  const G=B3.geo;
  const orbit=new B3.Orbit(eng,{target:[0,.6,0],distance:6,theta:-.7,phi:1.12,minDist:1,maxDist:40,minPhi:.05,maxPhi:1.5,damping:.12,zoomNeedsFocus:false,autoRotate:0});
  let grp=null,steps=[],phase='before',moving=[],off=null,labels=[],R=2,ghost=[],checks=[],kept=false;
  const lab=(html,cls)=>{const e=document.createElement('div');e.className='lz3-lab'+(cls?' '+cls:'');const i=document.createElement('span');i.innerHTML=html;e.append(i);return e};
  const solid=(l,h,w,c,o)=>{const m=eng.mesh(G.box(l,h,w),Object.assign({type:'std',color:c,spec:.25,rough:.6,metal:0},o||{}));grp.add(m);return m};
  // an open crate: base, four posts, rails and see-through walls
  function crate(L,W,H,x,o){o=o||{};const b=new B3.Builder(),t=.045,c=o.c||COL.wood;
    b.box(L,t,W,{x:0,y:0,z:0,c});
    for(const sx of [-1,1])for(const sz of [-1,1])b.box(t,H,t,{x:sx*(L/2-t/2),y:0,z:sz*(W/2-t/2),c:COL.woodDark});
    for(const y of [H-t,H*.5])for(const sz of [-1,1])b.box(L,t,t,{x:0,y,z:sz*(W/2-t/2),c});
    for(const y of [H-t,H*.5])for(const sx of [-1,1])b.box(t,t,W,{x:sx*(L/2-t/2),y,z:0,c});
    const m=eng.mesh(b.build(),{type:'std',color:'#ffffff',spec:.12,rough:.8,metal:0,opacity:o.fade?.35:1,blend:o.fade?'alpha':undefined,depthWrite:!o.fade});m.set([x,0,0]);grp.add(m);
    const wall=eng.mesh(G.box(L-.02,H-.02,W-.02),{type:'std',color:c,opacity:o.fade?.05:.1,blend:'alpha',depthWrite:false,cull:false,spec:.1});wall.set([x,H/2,0]);wall.order=8;grp.add(wall);
    return [m,wall]}
  // a crate placed at (x, z)
  function crateAt(L,W,H,x,z,o){const [m,w]=crate(L,W,H,0,o);m.set([x,0,z]);w.set([x,H/2,z]);return [m,w]}
  /* 1C82: every step at once — each receiving package with the packages that go into it beside it, the groups in rows.
     Every package is drawn as it is: its crate or case and the items inside it in their own shapes, laid out by the fit
     engine at their real size (BMPackShapes.packageInto) — "After" lays the guests' items into the receiving package the
     same way, so what is drawn is what really fits; the emptied packages stay as bare packaging. */
  const SH=()=>root.BMPackShapes;
  const raw=q=>(q&&q.p)||{};
  // one package's items, each with how many are in ONE package of its row (a row of n packages lists the total)
  const itemsOf=q=>{const n=Math.max(1,+(q&&q.n)||1);return (Array.isArray(raw(q).items)?raw(q).items:[]).filter(it=>it&&typeof it==='object')
    .map(it=>({desc:it.desc||'',g:it.g,each:it.each!=null?+it.each:it.qty!=null?(+it.qty)/n:0}))};
  const HOSTC=['#5f7d95','#7d93a6','#4f6b83','#8ca0b3'];
  function pkgMesh(q,d,items,colorOf,o){o=o||{};const b=new B3.Builder();let r={drew:'none',over:0,unknown:0,fill:null};
    try{r=SH().packageInto(b,{ptype:raw(q).ptype||q.type||'',desc:q.desc||raw(q).desc||'',items,n:1},{L:d.L,W:d.W,H:d.H},o.col||'#7d93a6',{oy:0,colorOf,noContents:o.empty,budget:1400,open:!o.empty,fill:o.fill})}catch(e){}
    if(!b.n)return {m:null,r};const m=eng.mesh(b.build(),{type:'std',color:'#ffffff',spec:.25,rough:.65,metal:.08,opacity:o.fade?.38:1,blend:o.fade?'alpha':undefined,depthWrite:!o.fade});grp.add(m);return {m,r}}
  function build(){
    if(grp){eng.remove(grp)}grp=eng.group();eng.add(grp);eng.labels=eng.labels.filter(L=>!labels.includes(L));labels.forEach(L=>L.el.remove());labels=[];moving=[];ghost=[];checks=[];
    const list=(steps||[]).filter(Boolean);if(!list.length||!SH()||!SH().packageInto){eng.renderOnce();return}
    const gap=.45,rowGap=1.4,G2=list.map(st=>{const h=dims(st.h.d),gs=st.parts.map(x=>({x,d:dims(x.q.d)}));let gx=h.L/2+gap;for(const g of gs){g.cx=gx+g.d.L/2;gx+=g.d.L+gap}
      return {st,h,gs,w:gx-gap+h.L/2,d:Math.max(h.W,...gs.map(g=>g.d.W))}});
    const total=G2.reduce((a,g)=>a+g.w+1.2,0),rowW=Math.max(Math.max(...G2.map(g=>g.w)),Math.sqrt(total*3.2));
    const rows=[];let cur=null;for(const g of G2){if(!cur||cur.w+g.w>rowW){cur={items:[],w:0,d:0};rows.push(cur)}g.ox=cur.w;cur.items.push(g);cur.w+=g.w+1.2;cur.d=Math.max(cur.d,g.d)}
    let z=0;for(const r of rows){r.z=z+r.d/2;z+=r.d+rowGap}
    const W0=Math.max(...rows.map(r=>r.w-1.2)),D0=z-rowGap;
    const floor=eng.mesh(G.box(W0+1.6,.02,D0+1.6),{type:'std',color:T.stage||'#f4f6f9',spec:.05,rough:.9,metal:0});floor.position=[0,-.011,0];floor.order=-5;grp.add(floor);
    const after=phase==='after';
    for(const r of rows)for(const g of r.items){const st=g.st,h=g.h,X=x=>x-W0/2+g.ox+h.L/2,Z=r.z-D0/2;
      // the receiving package: its own items, and in "After" the guests' items laid in with them (each guest its colour)
      const own=itemsOf(st.h),guestItems=g.gs.map((gg,k)=>itemsOf(gg.x.q).map(it=>({it,k})));
      const all=after?own.concat(...guestItems.map(a=>a.map(x=>x.it))):own;
      const guestOf=[];if(after){let at=own.length;guestItems.forEach((a,k)=>{for(let j=0;j<a.length;j++)guestOf[at++]=k})}
      const colorOf=(it,line)=>guestOf[line]!=null?COL.guest[guestOf[line]%4]:HOSTC[line%4];
      const hm=pkgMesh(st.h,h,all,colorOf,{fill:after?Math.min(1,st.after):st.before});if(hm.m)hm.m.set([X(0),0,Z]);
      const ok=!(hm.r.over>0&&!hm.r.tight);checks.push({id:st.id,phase,over:hm.r.over,unknown:hm.r.unknown,fill:hm.r.fill});
      const fillTxt=pc(after?Math.min(1,st.after):st.before);   // the same figure as the list below
      labels.push(eng.label(lab(`<b>${esc(st.hostId)}</b> ${after?'→ ':''}${fillTxt}${after&&!ok?` · ${hm.r.over} do not fit`:''}`+(st.tag?` <em class="${st.ai?'ai':''}">${esc(st.tag)}</em>`:''),after?(ok?'ok':'bad'):'dim'),()=>[X(0),h.H+.12,Z],{ax:.5,ay:1,collide:true,prio:5}));
      // the packages that go in: with their items before, bare packaging after (not shipped)
      g.gs.forEach((gg,k)=>{const gm=pkgMesh(gg.x.q,gg.d,after?[]:itemsOf(gg.x.q),()=>COL.guest[k%4],{col:COL.guest[k%4],empty:after,fade:after,fill:Math.min(1,gg.x.fg.f*(h.L*h.W*h.H)/Math.max(.01,gg.d.L*gg.d.W*gg.d.H))});if(gm.m)gm.m.set([X(gg.cx),0,Z]);
        labels.push(eng.label(lab(`<b>${esc(gg.x.q.id)}</b>${after?' emptied':` +${pc(Math.max(.01,gg.x.fg.f))}`}`,'dim'),()=>[X(gg.cx),gg.d.H+.12,Z],{ax:.5,ay:1,collide:true,prio:2}))})}
    R=Math.max(1.2,Math.hypot(W0,2.2,D0)/2+.3);
    eng.theme.shadow=Object.assign({},T.shadow,{center:[0,.5,0],radius:Math.max(3,R*1.4)});
    if(opt.onCheck)try{opt.onCheck(checks.slice())}catch(e){}
    if(!kept)home();kept=false;eng.renderOnce()}
  function home(){const asp=Math.max(.6,(canvas.clientWidth||1)/Math.max(1,canvas.clientHeight||1)),hf=eng.cam.fov*Math.PI/360;
    const d=R/Math.sin(Math.min(hf,Math.atan(Math.tan(hf)*asp)))*(asp<1.2?.95:steps.length>1?.8:.62);orbit.target=[0,Math.max(.25,R*.18),0];orbit.dist=d;orbit.theta=-.7;orbit.phi=1.02;orbit.tween=null;orbit.apply();eng.renderOnce()}
  const lerp=(a,b,k)=>a.map((v,i)=>v+(b[i]-v)*k);
  function place(k){for(const mv of moving){mv.m.set(lerp(mv.from.p,mv.to.p,k).map((v,i)=>i===1?v+Math.sin(k*Math.PI)*.6:v),null,lerp(mv.from.s,mv.to.s,k))}}   // (drawn by the loop — never render from inside a frame)
  function set(p){const np=p==='after'?'after':'before';if(np===phase)return;phase=np;kept=true;build()}   // the camera stays where it is
  eng.start();
  return {
    show(s,p,keep){steps=Array.isArray(s)?s:s?[s]:[];if(p)phase=p;kept=!!keep;build()},
    get checks(){return checks.slice()},
    /* a still picture of these steps (one package card): drawn now, returned as an image — one viewer draws them all */
    snapshot(s,p){steps=Array.isArray(s)?s:s?[s]:[];phase=p==='before'?'before':'after';kept=false;build();try{return canvas.toDataURL('image/jpeg',.86)}catch(e){return ''}},
    phase(p){set(p)},
    get phaseName(){return phase},
    view(v){if(v==='home')home();if(v==='top'){orbit.flyTo?orbit.flyTo({phi:.08,theta:0},600):0}},
    active(on){eng.setActive(!!on);if(on)eng.renderOnce()},
    theme(t){T=LT[t==='dark'?'dark':'light'];Object.assign(eng.theme,T);eng.sky=T.skyBox;build()},
    dispose(){if(off)off();try{orbit.detach()}catch(_){}try{eng.dispose()}catch(_){}host.innerHTML=''},
    engine:eng};
}
root.BMCombine3D={create};
})(typeof window!=='undefined'?window:globalThis);
