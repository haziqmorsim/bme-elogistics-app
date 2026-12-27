/* BoilerMech V1C·5 — packing_board.js: the "3D packing" page of the Packing List module.

   Left    every package of the list, section by section in the order of the sheet (search, filter, drag).
   Middle  the selected package drawn to scale with what is inside it (packing_3d.js), and the room that is left.
   Right   its size (editable), how earlier shipments packed the same thing, every item with its size and where that
           size comes from, and short advice for this package.
   Top     AI suggestions for the whole list — one line each, biggest saving first, one click to apply — and the plan
           total: m³ and packages as on the sheet → as planned.

   A plan never changes the packing list. It is a list of decisions kept next to it:
       dims   a package packed in another outer size        nest   a whole case put inside another package
       moves  an item line moved to another package         added  an extra item tried in a package
       ticks  advice counted in the total
   and it can be saved (per packing list), reopened, undone step by step and exported for the packer.

   window.BMPackBoard.sync(host, {list, insight, api, toast, theme}) — called by packing_page.js. */
(function(){
'use strict';

/* 1C89: a comma is the next thing looked for — the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
const PAL=['#2f7fd1','#e07a3f','#2aa876','#b05cc6','#d1a52f','#d9547a','#3db4c9','#8a7f6a','#5b6ee1','#c2552d','#1f9d8b','#9a6b3f'];
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* 1C79 · the list was saved again (a new draft) after its plan: what the plan did with it (the server matched every package) */
const planNoteHtml=(n,here)=>{if(!n||typeof n!=='object')return '';const k=+n.kept||0,d=+n.dropped||0,ids=Array.isArray(n.changed)?n.changed.map(String):[],more=+n.more||0,nw=+n.added||0;
  const pl=(v,a,b)=>v===1?a:b;let t='<b>This list changed since its packing plan was saved.</b> ';
  if(d)t+=`${k?`${k} ${pl(k,'step follows its packages','steps follow their packages')}${n.moved?' to their new place':''}; `:''}${d} ${pl(d,'step was','steps were')} left out — ${ids.map(esc).join(', ')||'its packages'}${more?` and ${more} more`:''} changed (size, count or items) or ${pl(ids.length+more,'is','are')} no longer on the list. Plan ${pl(ids.length+more,'it','them')} again.`;
  else t+=`The plan follows each package${n.moved?' to its new place':''}.`;
  if(nw)t+=` ${nw} ${pl(nw,'package is','packages are')} new or changed — ${here==='combine'?'the steps below are worked out on the list as it is now':'see Combine for what can go together now'}.`;
  return t};
window.BMPlanNote=planNoteHtml;
const num=v=>Number(v)||0;
const fx=(v,d)=>num(v).toLocaleString('en-MY',{minimumFractionDigits:d,maximumFractionDigits:d});
const n1=v=>fx(v,1),n2=v=>fx(v,2);
const sg=(v,d=1)=>(num(v)>0.0005?'+':num(v)<-0.0005?'−':'±')+fx(Math.abs(num(v)),d);
const mm=v=>Math.round(num(v)*1000).toLocaleString('en-MY');
const sum=a=>a.reduce((s,v)=>s+num(v),0);
const clone=o=>JSON.parse(JSON.stringify(o));
// V1C·12: a unit crated on its own is drawn in the paint it usually ships in; item lines keep a colour each to tell them apart
const lineColor=(l,k)=>{const g=l&&l.it&&l.it.g,SH=window.BMPackShapes;if(g&&g.main&&SH&&SH.paint){const c=SH.paint(SH.form(l.it.desc,g));if(c)return c}return PAL[k%PAL.length]};
const SRC={desc:['on the sheet','ok'],sheet:['on the sheet','ok'],nominal:['standard size','ok'],lib:['saved size','ok'],est:['estimated','est'],unknown:['no size','no']};
let el=null,ctx=null,S=null,viewer=null,dragging=null;
const F=()=>window.BMPackFit;
const $=s=>el.querySelector(s);

/* ───────── plan model ───────── */
const emptyPlan=()=>({dims:{},moves:[],nest:[],added:[],ticks:[],note:''});
function normalize(p){const e=emptyPlan();if(!p||typeof p!=='object')return e;
  for(const [k,v] of Object.entries(p.dims||{}))if(Array.isArray(v)&&v.length===3)e.dims[+k]=v.map(Number);
  e.moves=(p.moves||[]).filter(m=>S.pk[m.from]&&S.pk[m.to]&&S.pk[m.from].items[m.item]).map(m=>({from:+m.from,item:+m.item,to:+m.to,qty:m.qty==null?null:+m.qty}));
  e.nest=(p.nest||[]).filter(m=>S.pk[m.g]&&S.pk[m.h]&&m.g!==m.h).map(m=>({g:+m.g,h:+m.h}));
  e.added=(p.added||[]).filter(a=>S.pk[a.to]).map(a=>({to:+a.to,desc:String(a.desc||''),qty:+a.qty||1,uom:a.uom||'PCS',g:a.g||null}));
  e.ticks=(p.ticks||[]).map(String);e.note=String(p.note||'');return e}
const base=i=>S.pk[i];
const changed=()=>{const p=S.plan;return Object.keys(p.dims).length+p.moves.length+p.nest.length+p.added.length+p.ticks.length>0};
function dimsOf(i){const d=S.plan.dims[i],p=base(i);return d?{L:d[0],W:d[1],H:d[2]}:{L:p.L,W:p.W,H:p.H}}
const volOf=i=>{const d=dimsOf(i);return d.L*d.W*d.H};
const hostOf=i=>{const n=S.plan.nest.find(x=>x.g===i);return n?n.h:null};
const guestsOf=i=>S.plan.nest.filter(x=>x.h===i).map(x=>x.g);
function linesOf(i){
  const p=base(i),out=[];
  p.items.forEach((it,k)=>{const each=it.each==null?null:num(it.each),mv=S.plan.moves.filter(m=>m.from===i&&m.item===k);
    const moved=sum(mv.map(m=>m.qty==null?(each==null?1e9:each):m.qty));
    if(each==null){if(!mv.length)out.push({key:i+':'+k,src:i,k,it,n:null,own:true});return}
    const left=each-moved;if(left>1e-9)out.push({key:i+':'+k,src:i,k,it,n:left,own:true})});
  S.plan.moves.forEach((m,mi)=>{if(m.to!==i)return;const it=base(m.from).items[m.item];out.push({key:'m'+mi,src:m.from,k:m.item,it,n:m.qty==null?it.each:m.qty,moved:true,mi})});
  S.plan.added.forEach((a,ai)=>{if(a.to!==i)return;out.push({key:'a'+ai,it:{desc:a.desc,qty:a.qty,uom:a.uom,g:a.g||{k:'unknown'},gk:null,each:a.qty},n:a.qty,added:true,ai})});
  guestsOf(i).forEach(gi=>{const q=base(gi),d=dimsOf(gi);out.push({key:'g'+gi,guest:gi,n:1,
    it:{desc:q.id+' — the whole '+((q.ptype||'case').toLowerCase())+' ('+q.desc+')',qty:1,uom:'CASE',each:1,g:{k:'case',a:d.L,b:d.W,c:d.H,src:'sheet'}}})});
  return out}
function isGone(i){if(hostOf(i)!=null)return true;const p=base(i);if(!p.items.length)return false;
  return S.plan.moves.some(m=>m.from===i)&&linesOf(i).length===0}
function layoutOf(i){
  if(S.lay.has(i))return S.lay.get(i);
  const d=dimsOf(i),L=linesOf(i),fit=L.map((l,k)=>({line:k,g:F().shapeOf((l.it&&l.it.g)||{k:'unknown'},l.it&&l.it.desc),n:l.n==null?0:l.n}));
  let r;try{r=F().layout(d,fit)}catch(e){try{console.error('3D packing · layout of '+base(i).id,e)}catch(_){}
    // a package the engine cannot lay out is shown at its outer size with nothing measured, never as an error page
    r={box:{L:d.L,W:d.W,H:d.H,vol:d.L*d.W*d.H},blocks:[],bent:null,unplaced:[],unknown:fit.map(f=>f.line),loose:[],used:0,free:null,fill:null,spaces:[],room:[],complete:false,reliable:false,failed:true}}
  r.lines=L;S.lay.set(i,r);return r}
function fillOf(i){
  const r=layoutOf(i),v=r.box.vol,unk=r.unknown.length;
  if(r.bent)return {k:'bent',label:'bent tubes',tip:'Bent tubes: the frame is their envelope — compare with earlier shipments instead of counting free space'};
  const room=(r.room||[])[0],ab=r.reliable?'':'≈ ';
  if(r.asCrated)return {k:'crated',label:'one unit',tip:'One piece of equipment at the size of its crate — nothing is packed inside it or on it'};
  if(!r.blocks.length)return unk?{k:'none',label:'no sizes',tip:'The packing list gives no size for the items in this package'}
    :S.bare?{k:'none',label:'contents not saved',tip:'This list was saved without its item lines — upload the Excel file again to see what is inside'}
    :{k:'none',label:'no items listed',tip:'The sheet lists no items for this package'};
  if(r.unplaced.length&&r.tight)return {k:'full',label:'full · tight',pct:1,tight:true,tip:'Everything fits by volume; the pieces sit closer together than the drawing can show, so this package is full'};
  if(r.unplaced.length)return {k:'over',label:'does not fit',pct:r.fill,tip:'The items with a known size do not all fit in this outer size'};
  if(unk)return {k:'part',label:Math.round(r.fill*100)+'% + '+unk+' unsized',pct:r.fill,tip:unk+' item line'+(unk>1?'s have':' has')+' no size; the rest takes '+Math.round(r.fill*100)+'% of the package'};
  return {k:r.fill>=.85?'full':'ok',label:ab+Math.round(r.fill*100)+'% full',pct:r.fill,free:v-r.used,room,approx:!r.reliable,
    tip:(r.reliable?'Every item has a size: ':'Every item has a size, some of them estimated: about ')+n2(r.used)+' m³ of '+n2(v)+' m³'}}
function totals(){
  let cb=0,ca=0,nb=0,na=0;
  S.pk.forEach((p,i)=>{cb+=p.cbm;nb+=p.n;if(!isGone(i)){ca+=volOf(i)*p.n;na+=p.n}});
  const tick=sum(suggestions().filter(s=>s.type==='advice'&&S.plan.ticks.includes(s.id)).map(s=>s.save));
  return {cb,ca:ca-tick,nb,na,tick}}
function push(){S.undo.push(JSON.stringify(S.plan));if(S.undo.length>60)S.undo.shift();S.dirty=true}
function touch(...idx){for(const i of idx)S.lay.delete(i);S.sugg=null}

/* ───────── operations ───────── */
function setDims(i,d){push();const p=base(i);const same=Math.abs(d[0]-p.L)<1e-6&&Math.abs(d[1]-p.W)<1e-6&&Math.abs(d[2]-p.H)<1e-6;
  if(same)delete S.plan.dims[i];else S.plan.dims[i]=d.map(v=>Math.round(v*1000)/1000);touch(i,...guestsOf(i));const h=hostOf(i);if(h!=null)touch(h)}
function canNest(g,h){
  if(g===h)return 'Choose another package';
  const a=base(g),b=base(h);
  if(a.n>1)return a.id+' is '+a.n+' identical packages — move one of them only after splitting the range on the sheet';
  if(b.n>1)return b.id+' is '+b.n+' identical packages — it cannot take another case';
  if(hostOf(h)===g||isGone(h))return b.id+' is itself inside another package';
  if(guestsOf(g).length)return 'Take the cases out of '+a.id+' first';
  // common sense first: nothing goes inside or on a piece of equipment, into a frame of bent tubes or into a bare bundle
  return F().hostBar(b,layoutOf(h))}
function tryNest(g,h){
  const why=canNest(g,h);if(why){ctx.toast(why);return false}
  const save=clone(S.plan);S.plan.nest=S.plan.nest.filter(x=>x.g!==g);S.plan.nest.push({g,h});S.lay.delete(h);
  const r=layoutOf(h),k=r.lines.findIndex(l=>l.guest===g);
  if(r.unplaced.length){                                    // a whole case needs real room: nothing may be squeezed out for it
    S.plan=save;S.lay.delete(h);const d=dimsOf(g),room=(layoutOf(h).room||[])[0];
    ctx.toast(`${base(g).id} (${n2(d.L)} × ${n2(d.W)} × ${n2(d.H)} m) has nowhere to stand in ${base(h).id}`+(room?` — the biggest free ${room.floor?'floor':'flat top'} is ${n2(room.sx)} × ${n2(room.sz)} m, ${n2(room.sy)} m high`:' — no free floor or flat top is left'));return false}
  const A=base(g),B=base(h),notes=[];
  if(r.unknown.length)notes.push(`${B.id} has ${r.unknown.length} line${r.unknown.length>1?'s':''} without a size, so the room is not checked — confirm with the packer`);
  else if(!r.reliable)notes.push(`some sizes in ${B.id} are estimates — confirm the room with the packer`);
  if((A.sec||'')!==(B.sec||''))notes.push(`different goods (${A.sec||'?'} into ${B.sec||'?'}) — check they may travel together`);
  if(num(A.kg)>1000||num(A.kg)>num(B.kg))notes.push(`${A.id} weighs ${fx(A.kg,0)} kg — check the case can carry it`);
  S.note=notes.length?' '+notes.join('; ')+'.':'';
  const after=S.plan;S.plan=save;push();S.plan=after;touch(g,h);return true}
function unNest(g){push();const h=hostOf(g);S.plan.nest=S.plan.nest.filter(x=>x.g!==g);touch(g,h)}
function moveLine(from,k,to,qty){
  if(from===to)return false;
  const a=base(from),b=base(to),it=a.items[k];
  if(a.n>1||b.n>1){ctx.toast('Items can only be moved between single packages (a range of identical crates stays as it is)');return false}
  if(isGone(to)){ctx.toast(b.id+' is no longer a package in this plan');return false}
  {const why=F().hostBar(b,layoutOf(to),true);if(why){ctx.toast(why);return false}}
  const each=it.each==null?null:num(it.each),already=sum(S.plan.moves.filter(m=>m.from===from&&m.item===k).map(m=>m.qty==null?each:m.qty)),left=each==null?null:each-already;
  let q=qty==null?left:Math.min(num(qty),left==null?num(qty):left);
  if(left!=null&&!(q>0)){ctx.toast('Nothing left of this item to move');return false}
  push();S.plan.moves.push({from,item:k,to,qty:left==null?null:Math.round(q*1000)/1000});touch(from,to);
  const r=layoutOf(to),idx=r.lines.findIndex(l=>l.moved&&l.mi===S.plan.moves.length-1);
  if(r.unplaced.some(u=>u.line===idx))ctx.toast(`Moved — but ${b.id} has no room left for it at its known size. Make ${b.id} bigger or undo.`);
  else if(r.unknown.includes(idx))ctx.toast('Moved. This item has no size on the packing list, so the room it takes is not checked.');
  return true}

/* ───────── suggestions ───────── */
function parseDims(t){const m=String(t||'').match(/(\d+(?:\.\d+)?)\s*×\s*(\d+(?:\.\d+)?)\s*×\s*(\d+(?:\.\d+)?)/);return m?[+m[1],+m[2],+m[3]]:null}
const idxOf=id=>S.pk.findIndex(p=>p.id===id);
const short=(t,n)=>{t=String(t||'');return t.length>n?t.slice(0,n-1).trimEnd()+'…':t};
function suggestions(){
  if(S.sugg)return S.sugg;
  const out=[],ins=S.insight||{},diff=ins.diff||{};
  for(const u of S.um){const m=(diff.missing||[]).find(x=>x.id===u.id);
    out.push({id:'um:'+u.id,type:'missing',save:0,idx:-1,title:`${u.id} — no size on the sheet`,
      text:`${short(u.desc,44)}: not in the total.`+(m&&m.expect?` ${diff.ref.label} shipped it as ${n1(m.expect)} m³ (${m.like}).`:'')})}
  // room: the contents of a small case go onto the free floor of another case — only where it is safe to say so
  // (a real case, every size in it known for certain, same supplier, same goods, sensible weight: see nestPlan)
  const pk=[];S.pk.forEach((p,i)=>{if(isGone(i))return;const d=dimsOf(i);pk.push({idx:i,id:p.id,L:d.L,W:d.W,H:d.H,n:p.n,kg:p.kg,cbm:d.L*d.W*d.H*p.n,pickup:p.pickup||'',sec:p.sec,ptype:p.ptype,layout:layoutOf(i)})});
  for(const s of F().nestPlan(pk,{maxGuest:2.6,keep:g=>guestsOf(g.idx).length>0})){
    const h=base(s.host),ids=s.guests.map(g=>base(g).id);
    out.push({id:'nest:'+s.host+':'+s.guests.join(','),type:'nest',host:s.host,guests:s.guests,save:s.save,pkgs:s.pkgs,idx:s.host,
      title:`${ids.length>3?ids.slice(0,3).join(', ')+' +'+(ids.length-3):ids.join(', ')} → into ${h.id}`,
      text:`Free floor in ${h.id} (${short(h.desc,26)}): ${n2(s.space.sx)} × ${n2(s.space.sz)} m, ${n2(s.space.sy)} m high. Same supplier, same goods — pack the contents there.`})}
  // 1C79: half-full packages that can go together — counted against the same goods on this list (packing_combine.js)
  if(window.BMPackCombine&&!S.bare)for(const c of window.BMPackCombine.find(S.src,S.plan))
    out.push({id:c.id,type:'combine',host:c.host,guests:c.guests,idx:c.host,save:c.save,pkgs:c.pkgs,title:c.title,text:c.text});
  // nests already in the plan stay listed as applied
  const byHost={};for(const n of S.plan.nest)(byHost[n.h]=byHost[n.h]||[]).push(n.g);
  for(const [h,gs] of Object.entries(byHost))out.push({id:'nested:'+h,type:'nest',host:+h,guests:gs,applied:true,idx:+h,save:sum(gs.map(g=>base(g).cbm)),pkgs:gs.length,
      title:`${gs.map(g=>base(g).id).join(', ')} → into ${base(+h).id}`,text:'In the plan: packed into '+base(+h).id+'.'});
  // proven: the same component was packed smaller on an earlier shipment
  for(const a of ins.actions||[]){
    if(!(a.save>0))continue;
    const to=a.type==='resize'&&a.pkg?parseDims(a.to):null,i=a.pkg?idxOf(a.pkg):S.pk.findIndex(p=>a.item&&String(p.desc||'').startsWith(a.item));
    if(to&&i>=0){const cur=dimsOf(i),done=Math.abs(cur.L-to[0])<1e-6&&Math.abs(cur.W-to[1])<1e-6&&Math.abs(cur.H-to[2])<1e-6;
      out.push({id:'rz:'+a.pkg,type:'resize',idx:i,to,save:a.save,applied:done,title:`${a.pkg} · ${short(a.item,34)}`,
        text:`${a.from} → ${a.to} m. ${a.refList} ${a.refPkg} held the same in that size.`})}
    else if(a.type==='regroup')out.push({id:'ad:'+a.type+':'+a.key,type:'advice',idx:i,save:a.save,applied:S.plan.ticks.includes('ad:'+a.type+':'+a.key),
        title:short(a.item,44),text:a.what+'.'})}
  const rank={missing:0,nest:1,combine:1,resize:1,advice:2};
  out.sort((x,y)=>(rank[x.type]-rank[y.type])||(y.save-x.save));
  S.sugg=out;return out}
// every proven step at once: the sizes an earlier shipment managed, and the cases that fit into free room
function applyAll(){
  if(!S)return 0;let n=0;
  for(const s of suggestions().filter(s=>!s.applied&&(s.type==='resize'||s.type==='nest'||s.type==='combine'))){if(s.type==='resize'){setDims(s.idx,s.to);n++}else if(s.type==='combine'){combineInto(s.host,s.guests);n++}else for(const g of s.guests)if(tryNest(g,s.host))n++}
  ctx.toast(n?`${n} step${n>1?'s':''} applied — see the plan total`:'Nothing to apply');paint();return n}
/* V1C·8 — the same suggestions without the page: the Analysis tab asks what can be gained before 3D packing is opened.
   Works on a state of its own and puts the mounted one back, so an open board is not disturbed. */
function propose(list,insight){
  if(!F()||!list)return [];
  const keep=S;
  try{
    for(const p of list.packages||[])if(!Array.isArray(p.items))p.items=[];
    for(const u of list.unmeasured||[])if(!Array.isArray(u.items))u.items=[];
    S={label:list.label,src:list,bare:!(list.packages||[]).some(p=>p.items.length),pk:list.packages||[],um:list.unmeasured||[],insight:insight||{},plan:null,undo:[],sel:null,line:null,
       q:'',sec:'',room:false,lay:new Map(),ai:false,aiAll:false,edit:null,move:null,adding:false,dirty:false,saved:!!list.plan,sugg:null,keepView:null};
    S.plan=normalize(list.plan);                       // a saved plan is read against THIS list's packages, so only after S is set
    return suggestions().map(s=>({id:s.id,type:s.type,save:s.save||0,pkgs:s.pkgs||0,applied:!!s.applied,title:s.title,text:s.text,
      pkg:s.idx>=0&&S.pk[s.idx]?S.pk[s.idx].id:'',sec:s.idx>=0&&S.pk[s.idx]?S.pk[s.idx].sec||'':'',vendor:s.idx>=0&&S.pk[s.idx]?S.pk[s.idx].pickup||'':'',
      guests:(s.guests||[]).map(g=>S.pk[g]?S.pk[g].id:'').filter(Boolean)}))
  }catch(e){try{console.error('3D packing · propose',e)}catch(_){}return []}
  finally{S=keep}}
/* 1C79: every item line of the guests packed into the host — the guests are no longer packages */
function combineInto(h,guests){push();for(const g of guests)base(g).items.forEach((it,k)=>{if(!S.plan.moves.some(m=>m.from===g&&m.item===k))S.plan.moves.push({from:g,item:k,to:h,qty:null})});touch(h,...guests)}
function apply(id){
  const s=suggestions().find(x=>x.id===id);if(!s)return;
  if(s.type==='combine'){combineInto(s.host,s.guests);ctx.toast(`${s.guests.map(g=>base(g).id).join(', ')} packed into ${base(s.host).id} — ${s.pkgs} package${s.pkgs>1?'s':''} fewer. Save the plan to keep it.`);select(s.host);paint();return}
  if(s.type==='resize'){if(s.applied){setDims(s.idx,[base(s.idx).L,base(s.idx).W,base(s.idx).H])}else setDims(s.idx,s.to);select(s.idx)}
  else if(s.type==='nest'){if(s.applied){for(const g of s.guests.slice())unNest(g)}else{let ok=0;for(const g of s.guests)if(tryNest(g,s.host))ok++;if(ok)ctx.toast(`${ok} case${ok>1?'s':''} moved inside ${base(s.host).id} — ${ok} package${ok>1?'s':''} fewer.`+(S.note||''))}select(s.host)}
  else if(s.type==='advice'){push();const k=S.plan.ticks.indexOf(s.id);if(k>=0)S.plan.ticks.splice(k,1);else S.plan.ticks.push(s.id);S.sugg=null;if(s.idx>=0)select(s.idx,true)}
  else if(s.type==='missing'){ctx.toast('Ask for the weight and size of this package, then upload the list again')}
  paint()}

/* ───────── text helpers ───────── */
function sizeText(g){
  if(!g||!g.k||g.k==='unknown')return '';
  const est=g.lsrc==='est'||g.hsrc==='est'?' ≈':'';
  if(g.k==='tube')return `Ø ${mm(g.d)} × ${g.l?mm(g.l):'?'} mm${est}`;
  if(g.k==='shell')return `Ø ${mm(g.d)} × ${mm(g.l)} mm · hollow`;
  if(g.k==='beam')return `${mm(g.h)} × ${mm(g.b)} ${g.sec||'I'} × ${g.l?mm(g.l):'?'} mm${est}`;
  if(g.k==='case')return `${n2(g.a)} × ${n2(g.b)} × ${n2(g.c)} m`;
  if(g.k==='bulk')return `≈ ${volText(g.v)} each, packed loose`;
  return `${mm(g.a)} × ${mm(g.b)} × ${mm(g.c)} mm${est}`}
const pieceVol=g=>{const v=F().pieceVolume(g);return v==null?null:v};
// small volumes read better in litres
const volText=v=>v>=.1?n2(v)+' m³':v>=.001?fx(v*1000,v>=.01?0:1)+' L':v>=1e-6?fx(v*1e6,v>=1e-5?0:1)+' cm³':'< 1 cm³';
function srcOf(g){if(!g||!g.k||g.k==='unknown')return SRC.unknown;if(g.main)return ['as crated','est'];return SRC[g.src]||SRC.est}
const qtyText=l=>l.n==null?'—':(Math.abs(l.n-Math.round(l.n))<1e-6?Math.round(l.n):n2(l.n))+' '+String(l.it.uom||'').toLowerCase();

/* ───────── render ───────── */
function bar(){
  const t=totals(),d=t.ca-t.cb,dn=t.na-t.nb,ch=changed();
  $('.pkb-bar').innerHTML=`<div class="pkb-tot">
     <div><span>As on the sheet</span><b>${n1(t.cb)} m³</b><small>${t.nb} packages</small></div>
     <i class="pkb-arrow" aria-hidden="true">→</i>
     <div class="${ch?'on':''}"><span>This plan</span><b>${n1(t.ca)} m³</b><small>${t.na} packages</small></div>
     <div class="pkb-delta ${d<-0.05?'good':d>0.05?'bad':''}"><span>Difference</span><b>${sg(d)} m³</b><small>${dn?sg(dn,0)+' packages':'same packages'}</small></div></div>
   <div class="pkb-acts">
     <button type="button" class="pk-btn pk-ghost" data-b="ai" aria-expanded="${S.ai}">AI suggestions <span class="pk-chip">${suggestions().filter(s=>!s.applied&&s.type!=='missing').length}</span></button>
     <button type="button" class="pk-btn pk-ghost" data-b="undo" ${S.undo.length?'':'disabled'}>Undo</button>
     <button type="button" class="pk-btn pk-ghost" data-b="reset" ${ch?'':'disabled'}>Start again</button>
     <button type="button" class="pk-btn pk-ghost" data-b="csv" ${ch?'':'disabled'}>Export plan</button>
     <button type="button" class="pk-btn pk-primary" data-b="save" ${S.dirty?'':'disabled'}>${S.saved&&!S.dirty?'Plan saved':'Save plan'}</button></div>`}
function aiPanel(){
  const p=$('.pkb-ai');p.hidden=!S.ai;if(!S.ai)return;
  const L=suggestions(),open=L.filter(s=>!s.applied&&s.type!=='missing'),pot=sum(open.map(s=>s.save)),done=L.filter(s=>s.applied).length,bareRefs=(S.insight&&S.insight.bareRefs)||[];
  const lab={missing:'No size yet',nest:'Use the room',combine:'Half-full — go together',resize:'Pack like before',advice:'Fewer crates, like before'};
  const card=s=>`<li class="pkb-s ${s.type}${s.applied?' done':''}" data-sid="${esc(s.id)}">
     <div class="pkb-s1"><em>${s.applied?'In the plan':lab[s.type]}</em><span>${s.save>0?'−'+n1(s.save)+' m³':''}${s.pkgs?` · −${s.pkgs} pkg`:''}</span></div>
     <b>${esc(s.title)}</b><p>${esc(s.text)}</p>
     <div class="pkb-sb">${s.idx>=0?`<button type="button" class="pk-btn pk-ghost pk-sm" data-show="${s.idx}">Show</button>`:''}${s.type==='missing'?'':`<button type="button" class="pk-btn ${s.applied?'pk-ghost':'pk-primary'} pk-sm" data-apply="${esc(s.id)}">${s.applied?'Undo':s.type==='advice'?'Count it':'Apply'}</button>`}</div></li>`;
  p.innerHTML=`<div class="pkb-aih"><div><span class="pk-eyebrow">AI suggestions</span>
      <h3>${open.length?`${open.length} step${open.length>1?'s':''} can take ${n1(pot)} m³ off ${esc(S.label)}`:L.length?'Every step is in the plan':`Nothing proven to gain on ${esc(S.label)}`}${done?` <small>${done} in the plan</small>`:''}</h3></div>
      <div class="pkb-aib">${open.some(s=>s.type!=='advice')?'<button type="button" class="pk-btn pk-primary pk-sm" data-b="applyall">Apply all proven steps</button>':''}
       ${L.length>3?`<button type="button" class="pk-btn pk-ghost pk-sm" data-b="aiall" aria-expanded="${S.aiAll}">${S.aiAll?'Show one row':'Show all '+L.length}</button>`:''}</div></div>
    <ul class="pkb-sl${S.aiAll?' all':''}">${(S.aiAll?L:L.slice(0,24)).map(card).join('')||`<li class="pkb-none">${S.bare?'The item lines of this list were not saved, so nothing can be proven on it. Upload the Excel file again — the steps then appear here.'
      :'A step is suggested only when an earlier shipment packed the same contents smaller, or a case with known contents has free floor for goods of the same kind.'+(bareRefs.length?` ${bareRefs.length} saved list${bareRefs.length>1?'s have':' has'} no item lines (${esc(bareRefs.slice(0,4).join(', '))}) — upload ${bareRefs.length>1?'them':'it'} again, nothing can be proven against ${bareRefs.length>1?'them':'it'}.`:' Save more packing lists to compare with.')}</li>`}</ul>`}
// 1C79: a half-full package says which package it can go into (or which can join it) — the Combine steps
function cbOf(i){if(isGone(i))return '';const c=suggestions().find(s=>s.type==='combine'&&(s.host===i||s.guests.includes(i)));if(!c)return '';
  return c.host===i?`<div class="pkb-cb" title="${esc(c.text)}">← ${esc(c.guests.map(g=>base(g).id).join(', '))} can go into it</div>`
    :`<div class="pkb-cb" title="${esc(c.text)}">→ can go into ${esc(base(c.host).id)}</div>`}
function list(){
  const q=S.q.trim().toUpperCase(),secs=S.src.sections&&S.src.sections.length?S.src.sections.map(s=>s.sec):[...new Set(S.pk.map(p=>p.sec))];
  let html='',shown=0;
  if(S.um.length&&!S.sec&&!S.room){const U=S.um.filter(u=>tm([u.id,u.desc],q));
    if(U.length)html+=`<div class="pkb-sec"><header><b>No size yet</b><span>${U.length} pkg · not in the total</span></header>${U.map(u=>`<div class="pkb-card um" title="This package is on the sheet without weight and size"><div class="pkb-c1"><b>${esc(u.id)}</b><em>${esc(short(u.desc,44))}</em></div><div class="pkb-c2">${(u.items||[]).length} item line${(u.items||[]).length===1?'':'s'} listed<span class="pkb-fill over">no size</span></div></div>`).join('')}</div>`}
  for(const sec of secs){
    if(S.sec&&S.sec!==sec)continue;
    const rows=[];let cbm=0,n=0;
    S.pk.forEach((p,i)=>{if(p.sec!==sec)return;
      const gone=isGone(i),f=fillOf(i),v=volOf(i)*p.n;
      if(!gone){cbm+=v;n+=p.n}
      if(q&&!tm([p.id,p.desc,...(p.items||[]).map(x=>x.desc)],q))return;
      if(S.room&&!(f.room&&f.room.vol>=.15&&!gone))return;
      const chg=S.plan.dims[i]||guestsOf(i).length||S.plan.moves.some(m=>m.from===i||m.to===i)||S.plan.added.some(a=>a.to===i);
      const h=hostOf(i);
      rows.push(`<div class="pkb-card${S.sel===i?' sel':''}${gone?' gone':''}${chg?' chg':''}" data-pkg="${i}" draggable="${p.n===1&&!gone}" tabindex="0" role="option" aria-selected="${S.sel===i}">
        <div class="pkb-c1"><b>${esc(p.id)}</b>${p.n>1?`<span class="pkb-n">× ${p.n}</span>`:''}<em>${esc(short(p.desc,44))}</em></div>
        <div class="pkb-c2">${gone?(h!=null?`inside ${esc(base(h).id)}`:'emptied'):`${n2(dimsOf(i).L)} × ${n2(dimsOf(i).W)} × ${n2(dimsOf(i).H)} m · <b>${n1(v)} m³</b>`}
          <span class="pkb-fill ${f.k}" title="${esc(f.tip)}">${esc(f.label)}</span></div>${cbOf(i)}</div>`)});
    if(!rows.length)continue;shown+=rows.length;
    const raw=(S.src.sections||[]).find(s=>s.sec===sec);
    html+=`<div class="pkb-sec"><header><b>${esc(raw&&raw.raw?raw.raw:sec)}</b><span>${n1(cbm)} m³ · ${n} pkg</span></header>${rows.join('')}</div>`}
  $('.pkb-items').innerHTML=html||'<p class="pkb-none">No package matches.</p>';
  $('.pkb-count').textContent=shown+' of '+S.pk.length+' rows'}
function side(){
  const i=S.sel,box=$('.pkb-side');
  if(i==null){box.innerHTML='<p class="pkb-none">Choose a package on the left.</p>';return}
  const p=base(i),d=dimsOf(i),r=layoutOf(i),f=fillOf(i),L=r.lines,gone=isGone(i),h=hostOf(i),v=d.L*d.W*d.H;
  const m=(S.src.methods||{})[p.lk],sizeChanged=!!S.plan.dims[i];
  const before=m?m.lists.map(e=>e.packages.map(q=>`<li><div><b>${esc(e.list)}</b> ${esc(q.id)}${q.n>1?' × '+q.n:''} <span>${esc(q.ptype||'')}</span><br><em>${esc(q.dims)} m · ${n2(q.cbmEach)} m³ · ${fx(q.kgEach,0)} kg</em>
        ${q.items&&q.items.length?`<small>${esc(q.items.map(x=>(x.qty!=null?fx(x.qty,0)+' ':'')+short(x.desc,30)).join(' · '))}${q.moreItems?' +'+q.moreItems:''}</small>`:''}</div>
        <button type="button" class="pk-btn pk-ghost pk-sm" data-use="${q.L},${q.W},${q.H}" ${p.n>1&&q.n===1?'':''}>Use this size</button></li>`).join('')).join(''):'';
  const adv=suggestions().filter(s=>s.idx===i||(s.guests||[]).includes(i));
  const fillBox=f.k==='bent'?`<div class="pkb-meter bent"><b>Bent tubes</b><p>The bend shape is not on the packing list, so the tubes are drawn across the frame and no free space is counted. The frame size is real — compare it with how earlier shipments packed the same tubes.</p></div>`
    :f.k==='crated'?`<div class="pkb-meter"><b>One unit at the size of its crate</b><p>Its own size is not on the sheet, so it is drawn to the crate${(()=>{const SH=window.BMPackShapes,b=r.blocks.find(q=>q.g.main);return SH&&b?' as a '+esc(SH.label(SH.form((L[b.line]||{it:{}}).it.desc,b.g))):''})()}. Nothing is packed in or on it${(r.loose||[]).length?`; ${r.loose.length} more line${r.loose.length>1?'s':''} travel with it, not drawn`:''}.</p></div>`
    :f.k==='none'?`<div class="pkb-meter none"><b>${L.length?'No item sizes — room unknown':S.bare?'Contents not saved':'Nothing listed inside'}</b><p>${L.length?'The packing list gives no size for what is inside, so the room left cannot be measured. Enter the real size of an item once (Enter size) — it is remembered for every list.':S.bare?'This list was saved without its item lines. Upload the Excel file again to see what is inside and how much room is left.':'The sheet lists no items for this package.'}</p></div>`
    :`<div class="pkb-meter ${f.k}"><div class="pkb-track"><i style="width:${Math.min(100,Math.round((f.pct||0)*100))}%"></i></div>
        <b>${f.k==='over'?'Does not fit':f.tight?'Full — tightly packed':(f.approx?'About ':'')+Math.round((f.pct||0)*100)+'% taken by the items'}</b>
        <p>${n2(r.used)} m³ of items in ${n2(v)} m³${f.approx?' (some sizes are estimates)':''}${r.unknown.length?` · ${r.unknown.length} line${r.unknown.length>1?'s':''} without a size not counted`:''}${f.room?` · free ${f.room.floor?'floor':'flat top'} ${n2(f.room.sx)} × ${n2(f.room.sz)} m, ${n2(f.room.sy)} m high`:''}${r.snug?' · tightly stacked: some pieces sit on others':''}${(r.settled||[]).length?` · ${sum(r.settled.map(u=>u.n))} soft piece${sum(r.settled.map(u=>u.n))>1?'s':''} fill the gaps and are not drawn`:''}${r.unplaced.length?(f.tight?' · the pieces sit closer together than box stacking shows, so a few are not drawn':' · the items are bigger than this outer size'):''}.${f.k==='ok'||f.k==='full'||f.k==='part'?' Frame, pallet and packing timber are not counted.':''}</p></div>`;
  const rows=L.map((l,k)=>{const g=l.it.g||{},src=srcOf(g),pv=pieceVol(g),tot=pv!=null&&l.n!=null?pv*l.n:null,un=r.unplaced.find(u=>u.line===k),with_=(r.loose||[]).includes(k)&&!r.bent,gap=(r.settled||[]).find(u=>u.line===k);
    const open=S.edit===l.key,mv=S.move===l.key,known=g.k&&g.k!=='unknown';
    const acts=l.guest!=null?`<button type="button" class="pkb-link" data-out="${l.guest}">Take out</button>`
          :l.moved?`<button type="button" class="pkb-link" data-back="${l.mi}">Send back</button>`
          :l.added?`<button type="button" class="pkb-link" data-deladd="${l.ai}">Remove</button>`
          :`<button type="button" class="pkb-link" data-edit="${esc(l.key)}">${known?'Edit size':'Enter size'}</button>${p.n===1&&!gone?`<button type="button" class="pkb-link" data-mv="${esc(l.key)}">Move…</button>`:''}`;
    return `<tr class="${S.line===k?'sel':''}${un&&!r.tight?' over':''}" data-line="${k}" draggable="${!!(l.own&&p.n===1&&!gone)}">
      <td><i class="pkb-dot${known?'':' no'}" style="${known?'background:'+lineColor(l,k):''}"></i></td>
      <td><b>${esc(l.it.desc)}</b>${l.it.more?`<small>${esc(l.it.more)}</small>`:''}${l.moved?`<small class="pkb-from">moved from ${esc(base(l.src).id)}</small>`:''}${l.added?'<small class="pkb-from">added in this plan</small>':''}
        <span class="pkb-size">${known?esc(sizeText(g)):'no size on the packing list'}<em class="s-${src[1]}">${src[0]}</em>${g.main&&window.BMPackShapes?`<em class="s-shape">drawn as ${esc(window.BMPackShapes.label(window.BMPackShapes.form(l.it.desc,g)))}</em>`:''}${un?(r.tight?`<em class="s-no">${un.n} not drawn (tight)</em>`:`<em class="s-bad">${un.n} do not fit</em>`):''}${with_?'<em class="s-no">with the unit · not drawn</em>':''}${gap?`<em class="s-no">${gap.n} in the gaps · not drawn</em>`:''}</span>
        <span class="pkb-acts2">${acts}</span></td>
      <td class="r">${qtyText(l)}${tot!=null?`<small>${volText(tot)}</small>`:''}</td></tr>
      ${open?`<tr class="pkb-form"><td></td><td colspan="2">${sizeForm(l)}</td></tr>`:''}${mv?`<tr class="pkb-form"><td></td><td colspan="2">${moveForm(l)}</td></tr>`:''}`}).join('');
  box.innerHTML=`<header class="pkb-sh"><div><span class="pk-eyebrow">${esc(p.secRaw||p.sec||'')}</span><h3>${esc(p.id)}${p.n>1?` <span class="pkb-n">× ${p.n} identical</span>`:''}</h3><p>${esc(p.desc)}</p></div>
      <div class="pkb-meta"><span>${esc(p.ptype||'package')}</span>${p.pickup?`<span>${esc(p.pickup)}</span>`:''}<span>${fx(p.kgEach,0)} kg${p.n>1?' each':''}</span></div></header>
    ${gone?`<div class="pkb-note warn">${h!=null?`In this plan ${esc(p.id)} travels inside <b>${esc(base(h).id)}</b>. <button type="button" class="pk-btn pk-ghost pk-sm" data-out="${i}">Take it out again</button>`:`Everything in ${esc(p.id)} was moved to other packages — it no longer ships as a package.`}</div>`:''}
    <div class="pkb-dims"><label>L<input type="number" step="0.01" min="0.02" max="40" data-dim="0" value="${d.L}" aria-label="Length in metres"></label><label>W<input type="number" step="0.01" min="0.02" max="40" data-dim="1" value="${d.W}" aria-label="Width in metres"></label><label>H<input type="number" step="0.01" min="0.02" max="40" data-dim="2" value="${d.H}" aria-label="Height in metres"></label>
      <div class="pkb-vol"><b>${n2(v*p.n)} m³</b><small>${sizeChanged?`sheet: ${n2(p.cbm)} m³ (${sg(v*p.n-p.cbm,2)})`:'as on the sheet'}</small></div>
      ${sizeChanged?'<button type="button" class="pk-btn pk-ghost pk-sm" data-b="dimreset">Sheet size</button>':''}</div>
    ${fillBox}
    ${adv.length?`<div class="pkb-adv"><span class="pk-eyebrow">AI · this package</span>${adv.map(s=>`<div class="pkb-a ${s.applied?'done':''}"><p><b>${esc(s.title)}</b> ${esc(s.text)}</p><span>${s.save>0?'−'+n1(s.save)+' m³':''}</span>${s.type==='missing'?'':`<button type="button" class="pk-btn ${s.applied?'pk-ghost':'pk-primary'} pk-sm" data-apply="${esc(s.id)}">${s.applied?'Undo':s.type==='advice'?'Count it':'Apply'}</button>`}</div>`).join('')}</div>`:''}
    <div class="pkb-inside"><div class="pkb-ih"><span class="pk-eyebrow">Inside · ${L.length} line${L.length===1?'':'s'}</span>${p.n===1&&!gone&&L.length?'<button type="button" class="pk-btn pk-ghost pk-sm" data-b="additem">+ Try an item</button>':''}</div>
      ${S.adding?`<div class="pkb-formbox">${addForm()}</div>`:''}
      <table class="pkb-tbl"><tbody>${rows||`<tr><td colspan="3" class="pkb-none">${S.bare?'The item lines of this list were not saved.':'Nothing listed inside this package.'}</td></tr>`}</tbody></table>
      ${p.n===1&&!gone&&!guestsOf(i).length&&!S.bare?`<div class="pkb-nest"><label for="pkbHost">Put this whole ${esc((p.ptype||'case').toLowerCase())} inside</label><input id="pkbHost" list="pkbTargets" placeholder="package no." autocomplete="off"><button type="button" class="pk-btn pk-ghost pk-sm" data-b="nest">Check and move</button></div>`:''}</div>
    ${before?`<div class="pkb-before"><span class="pk-eyebrow">Packed before — the same thing on earlier shipments</span><ul>${before}</ul>${m.standard?`<p class="pkb-std">Standard for this component: <b>${esc(m.standard)}</b></p>`:''}</div>`:''}`}
function shapeFields(g,pre){
  const k=(g&&g.k&&g.k!=='unknown'&&g.k!=='case')?g.k:'box',v=x=>x?Math.round(x*1000):'';
  const f=(n,l,val)=>`<label>${l}<input type="number" min="1" max="30000" step="1" data-f="${n}" value="${val}" placeholder="mm"></label>`;
  return `<label>Shape<select data-f="k"><option value="box"${k==='box'?' selected':''}>Box / block</option><option value="tube"${k==='tube'?' selected':''}>Tube / pipe / round</option><option value="beam"${k==='beam'?' selected':''}>Steel section</option><option value="shell"${k==='shell'?' selected':''}>Hollow shell</option></select></label>
   <span class="pkb-ff" data-for="box"${k==='box'?'':' hidden'}>${f('a','Length',v(g&&g.a))}${f('b','Width',v(g&&g.b))}${f('c','Height',v(g&&g.c))}</span>
   <span class="pkb-ff" data-for="tube"${k==='tube'?'':' hidden'}>${f('d','Diameter',v(g&&g.d))}${f('l','Length',v(g&&g.l))}</span>
   <span class="pkb-ff" data-for="beam"${k==='beam'?'':' hidden'}>${f('h','Depth',v(g&&g.h))}${f('b2','Flange',v(g&&g.k==='beam'&&g.b))}${f('l2','Length',v(g&&g.k==='beam'&&g.l))}</span>
   <span class="pkb-ff" data-for="shell"${k==='shell'?'':' hidden'}>${f('d3','Diameter',v(g&&g.k==='shell'&&g.d))}${f('l3','Length',v(g&&g.k==='shell'&&g.l))}${f('t','Wall',v(g&&g.t)||8)}</span>`}
function readShape(scope){
  const q=n=>{const e=scope.querySelector(`[data-f="${n}"]`);return e?num(e.value)/1000:0},k=scope.querySelector('[data-f="k"]').value;
  const g=k==='tube'?{k,d:q('d'),l:q('l')}:k==='beam'?{k,sec:'I',h:q('h'),b:q('b2'),l:q('l2')}:k==='shell'?{k,d:q('d3'),l:q('l3'),t:q('t')||.008}:{k:'box',a:q('a'),b:q('b'),c:q('c')};
  const vals=Object.entries(g).filter(([n])=>n!=='k'&&n!=='sec').map(([,x])=>x);
  return vals.every(x=>x>0)?g:null}
function sizeForm(l){return `<div class="pkb-sf" data-form="size" data-key="${esc(l.key)}"><p>Real size of one piece (mm). It is saved for this item and used on every packing list.</p><div class="pkb-fr">${shapeFields(l.it.g)}</div>
   <div class="pkb-fb"><button type="button" class="pk-btn pk-primary pk-sm" data-b="savesize">Save size</button>${l.it.g&&l.it.g.src==='lib'?'<button type="button" class="pk-btn pk-ghost pk-sm" data-b="forgetsize">Forget saved size</button>':''}<button type="button" class="pk-btn pk-ghost pk-sm" data-b="cancel">Cancel</button></div></div>`}
function moveForm(l){const each=l.n==null?'':l.n;return `<div class="pkb-sf" data-form="move" data-key="${esc(l.key)}"><div class="pkb-fr"><label>Quantity<input type="number" min="0" step="any" data-f="qty" value="${each}" ${l.n==null?'disabled':''}></label>
   <label>To package<input list="pkbTargets" data-f="to" placeholder="package no." autocomplete="off"></label></div>
   <div class="pkb-fb"><button type="button" class="pk-btn pk-primary pk-sm" data-b="domove">Move</button><button type="button" class="pk-btn pk-ghost pk-sm" data-b="cancel">Cancel</button></div><p>Or drag the line onto a package in the list.</p></div>`}
function addForm(){return `<div class="pkb-sf" data-form="add"><p>Try an extra item in this package — see at once whether it fits.</p><div class="pkb-fr"><label class="wide">Item<input type="text" data-f="desc" maxlength="100" placeholder="description"></label><label>Quantity<input type="number" min="1" step="1" data-f="qty" value="1"></label>${shapeFields(null)}</div>
   <div class="pkb-fb"><button type="button" class="pk-btn pk-primary pk-sm" data-b="doadd">Add to the plan</button><button type="button" class="pk-btn pk-ghost pk-sm" data-b="cancel">Cancel</button></div></div>`}
function stage(){
  const i=S.sel,cap=$('.pkb-cap'),head=$('.pkb-stagehead');
  if(i==null){head.innerHTML='';cap.textContent='';if(viewer)viewer.show(null);return}
  const p=base(i),d=dimsOf(i),r=layoutOf(i),f=fillOf(i);
  head.innerHTML=`<div class="pkb-ttl" title="${esc(p.id+' — '+(p.desc||''))}"><b>${esc(p.id)}</b><span>${esc(short(p.desc,120))}</span></div><div class="pkb-chips"><span>L ${n2(d.L)} m</span><span>W ${n2(d.W)} m</span><span>H ${n2(d.H)} m</span><span><b>${n2(d.L*d.W*d.H)} m³</b></span></div>`;
  const rigid=r.blocks.filter(b=>b.kind!=='bulk'&&!b.g.main),pcs=rigid.reduce((s,b)=>s+b.n,0),lots=new Set(r.blocks.filter(b=>b.kind==='bulk').map(b=>b.line)).size,main=r.blocks.some(b=>b.g.main);
  const SHp=window.BMPackShapes,mb=r.blocks.find(b=>b.g.main),shape=mb&&SHp?SHp.label(SHp.form((r.lines[mb.line]||{it:{}}).it.desc,mb.g)):'';
  const est=r.lines.some(l=>l.it.g&&l.it.g.src==='est'&&!l.it.g.main&&l.it.g.k!=='bulk');
  const parts=[main?`${shape?shape.charAt(0).toUpperCase()+shape.slice(1):'The unit'} at the size of its crate (its own size is not on the sheet)`:'',pcs?`${pcs.toLocaleString('en-MY')} piece${pcs>1?'s':''} at ${rigid.every(b=>b.g.src==='desc')?'the size on the packing list':'their listed or standard size'}`:'',lots?`${lots} lot${lots>1?'s':''} of small parts as a heap of their volume`:''].filter(Boolean);
  const unk=r.unknown.length;
  cap.textContent=r.bent?`To scale: ${r.bent.tubes.length} tubes at their real diameter in a ${n2(d.L)} × ${n2(d.W)} × ${n2(d.H)} m frame — the bend shape is not on the sheet, so they are drawn straight across it.`
    :parts.length?`To scale · ${parts.join(' · ')}${est?' · see-through = estimated size':''}${unk?` · ${unk} line${unk>1?'s':''} without a size not drawn`:''}. Heavy below, light on top.`
    :`To scale: ${n2(d.L)} × ${n2(d.W)} × ${n2(d.H)} m. ${r.lines.length?'The items inside have no size on the packing list — enter one to see them.':S.bare?'This list was saved without its item lines — upload the Excel file again to see inside.':'Nothing listed inside.'}`;
  if(!viewer)return;
  // see-through = a size that is estimated; equipment at the size of its crate and loose parts on a heap are drawn solid (the caption says so)
  const lines=r.lines.map((l,k)=>({name:l.it.desc,color:lineColor(l,k),est:!!(l.it.g&&l.it.g.src==='est'&&!l.it.g.main&&l.it.g.k!=='bulk')}));
  // whole cases inside are drawn as cases (their own colour and their package number)
  const guests=[];r.blocks.forEach(b=>{const l=r.lines[b.line];if(l&&l.guest!=null)guests.push({id:base(l.guest).id,at:b.at,size:b.size})});
  const lay=Object.assign({},r,{blocks:r.blocks.filter(b=>!(r.lines[b.line]&&r.lines[b.line].guest!=null))});
  viewer.show({box:d,layout:lay,lines,guests,ptype:p.ptype,keepView:S.keepView===i});S.keepView=i;viewer.select(S.line)}
// one part that cannot be drawn never blanks the others: it says so in its own place
function part(name,fn,sel){try{fn()}catch(e){try{console.error('3D packing · '+name,e)}catch(_){}
  const msg='This part could not be drawn ('+String(e&&e.message||e).slice(0,120)+'). The rest of the page still works.';
  try{const box=sel&&$(sel);if(box){if(box.tagName==='P')box.textContent=msg;else box.innerHTML='<p class="pkb-none pkb-err">'+esc(msg)+'</p>'}}catch(_){}}}
function paint(){part('totals',bar,'.pkb-bar');part('suggestions',aiPanel,'.pkb-ai');part('packages',list,'.pkb-items');part('package',side,'.pkb-side');part('drawing',stage,'.pkb-cap')}
function select(i,keep){if(i==null||!S.pk[i])return;if(S.sel!==i){S.line=null;S.edit=null;S.move=null;S.adding=false}S.sel=i;if(!keep)paint();
  const c=el.querySelector(`.pkb-card[data-pkg="${i}"]`);if(c&&c.scrollIntoView)try{c.scrollIntoView({block:'nearest'})}catch(e){}}

/* ───────── save / export ───────── */
async function save(){
  const t=totals(),value=Object.assign(clone(S.plan),{totals:{cbmBefore:t.cb,cbmAfter:t.ca,pkgBefore:t.nb,pkgAfter:t.na}});
  if(S.pk.length&&S.pk.every(p=>/^[0-9a-f]{12}$/.test(p.sig||'')))value.ref=S.pk.map(p=>[String(p.id||'').replace(/\s+/g,' ').trim().slice(0,80),p.sig]);   // 1C79: the packages this plan was made for
  const at=S,mark=JSON.stringify(S.plan),had=changed();
  try{await ctx.api('/plan',{method:'POST',body:{label:at.label,value:had?value:null}});at.src.plan=had?value:null;at.src.planNote=null;at.saved=had;
    const more=JSON.stringify(at.plan)!==mark;at.dirty=more;ctx.toast((had?'Packing plan saved for '+at.label:'Plan cleared')+(more?'. What you changed since is not saved yet: press Save plan again':''));   // 1D21: changed while it was being saved: that part is still to be saved
    if(S!==at)return;const fn=el&&el.querySelector('.pkb-follow');if(fn)fn.remove();bar()}catch(e){ctx.toast(e.message)}}
function exportCsv(){
  const n2=v=>(Math.round(num(v)*100)/100).toFixed(2);          // a file for Excel: plain numbers, no thousands separator
  const t=totals(),rows=[['Packing plan',S.label],['As on the sheet (m3)',n2(t.cb),'Packages',t.nb],['This plan (m3)',n2(t.ca),'Packages',t.na],['Difference (m3)',n2(t.ca-t.cb)],[],
    ['Step','Package','What to do','From','To','m3 saved','Pick-up point']];
  for(const [k,d] of Object.entries(S.plan.dims)){const p=base(+k);rows.push(['Pack in another size',p.id,p.desc,`${p.L} x ${p.W} x ${p.H} m`,`${d[0]} x ${d[1]} x ${d[2]} m`,n2(p.cbm-d[0]*d[1]*d[2]*p.n),p.pickup||''])}
  for(const n of S.plan.nest){const g=base(n.g),h=base(n.h);rows.push(['Put the whole case inside',g.id,g.desc,'own package','inside '+h.id+' ('+h.desc+')',n2(volOf(n.g)),g.pickup||''])}
  for(const m of S.plan.moves){const a=base(m.from),b=base(m.to),it=a.items[m.item];rows.push(['Move item',a.id,(m.qty==null?'':m.qty+' ')+(it.uom||'')+' '+it.desc,a.id,b.id,isGone(m.from)?n2(volOf(m.from)):'',a.pickup||''])}
  for(const a of S.plan.added){rows.push(['Extra item tried',base(a.to).id,a.qty+' x '+a.desc,'','','',''])}
  for(const s of suggestions().filter(s=>s.type==='advice'&&S.plan.ticks.includes(s.id)))rows.push(['Ask the packer',s.idx>=0?base(s.idx).id:'',s.title+' — '+s.text,'','',n2(s.save),s.idx>=0?(base(s.idx).pickup||''):'']);
  rows.push([],['Package','Section','Description','Packages','L (m)','W (m)','H (m)','m3 planned','m3 on the sheet','Status']);
  S.pk.forEach((p,i)=>{const d=dimsOf(i),g=isGone(i);rows.push([p.id,p.sec,p.desc,p.n,d.L,d.W,d.H,g?0:n2(d.L*d.W*d.H*p.n),n2(p.cbm),g?(hostOf(i)!=null?'inside '+base(hostOf(i)).id:'emptied'):S.plan.dims[i]?'resized':''])});
  const text=rows.map(r=>r.map(v=>{v=v==null?'':String(v);v=/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v;return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v}).join(',')).join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+text],{type:'text/csv'}));a.download=('Packing plan '+S.label+'.csv').replace(/[^\w.() -]+/g,'_');document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}

/* ───────── events ───────── */
const targetIdx=v=>{v=String(v||'').trim().toUpperCase();if(!v)return -1;let i=S.pk.findIndex(p=>p.id.toUpperCase()===v);if(i<0)i=S.pk.findIndex(p=>p.id.toUpperCase().split(' ')[0]===v);return i};
async function saveSize(form,forget){
  const key=form.dataset.key,l=layoutOf(S.sel).lines.find(x=>x.key===key);if(!l||!l.it.gk)return;
  const g=forget?null:readShape(form);if(!forget&&!g){ctx.toast('Enter every size in millimetres');return}
  try{const d=await ctx.api('/size',{method:'POST',body:{key:l.it.gk,value:g}});
    // the same item on every package of this list takes the size at once
    let n=0;for(const p of S.pk)for(const it of p.items)if(it.gk===l.it.gk){it.g=forget?{k:'unknown'}:Object.assign({},d.value,{src:'lib'});n++}
    S.lay.clear();S.sugg=null;S.edit=null;ctx.toast(forget?'Saved size removed':`Size saved — used on ${n} line${n>1?'s':''} of this list and on later lists`);paint()}catch(e){ctx.toast(e.message)}}
function onClick(e){
  const t=e.target.closest('button,[data-pkg],tr[data-line],[data-view]');if(!t||!el.contains(t))return;
  if(t.dataset.view){$('.pkb-views [aria-pressed="true"]')?.setAttribute('aria-pressed','false');t.setAttribute('aria-pressed','true');if(viewer)viewer.view(t.dataset.view);return}
  if(t.dataset.fs!==undefined){fullscreen();return}
  if(t.dataset.tog){const on=t.getAttribute('aria-pressed')!=='true';t.setAttribute('aria-pressed',String(on));if(viewer)viewer.toggle(t.dataset.tog,on);return}
  if(t.dataset.apply)return apply(t.dataset.apply);
  if(t.dataset.show!==undefined)return select(+t.dataset.show);
  if(t.dataset.use){const d=t.dataset.use.split(',').map(Number);setDims(S.sel,d);return paint()}
  if(t.dataset.out!==undefined){const g=+t.dataset.out;unNest(g);return paint()}
  if(t.dataset.back!==undefined){push();const m=S.plan.moves.splice(+t.dataset.back,1)[0];touch(m.from,m.to);return paint()}
  if(t.dataset.deladd!==undefined){push();const a=S.plan.added.splice(+t.dataset.deladd,1)[0];touch(a.to);return paint()}
  if(t.dataset.edit){S.edit=S.edit===t.dataset.edit?null:t.dataset.edit;S.move=null;return side()}
  if(t.dataset.mv){S.move=S.move===t.dataset.mv?null:t.dataset.mv;S.edit=null;return side()}
  const b=t.dataset.b;
  if(b==='ai'){S.ai=!S.ai;return paint()}
  if(b==='aiall'){S.aiAll=!S.aiAll;return aiPanel()}
  if(b==='undo'){if(!S.undo.length)return;S.plan=JSON.parse(S.undo.pop());S.lay.clear();S.sugg=null;S.dirty=true;return paint()}
  if(b==='reset'){push();S.plan=emptyPlan();S.lay.clear();S.sugg=null;return paint()}
  if(b==='save')return save();
  if(b==='csv')return exportCsv();
  if(b==='applyall')return applyAll();
  if(b==='dimreset'){const p=base(S.sel);setDims(S.sel,[p.L,p.W,p.H]);return paint()}
  if(b==='additem'){S.adding=!S.adding;return side()}
  if(b==='cancel'){S.edit=null;S.move=null;S.adding=false;return side()}
  if(b==='savesize')return saveSize(t.closest('[data-form]'),false);
  if(b==='forgetsize')return saveSize(t.closest('[data-form]'),true);
  if(b==='domove'){const f=t.closest('[data-form]'),l=layoutOf(S.sel).lines.find(x=>x.key===f.dataset.key),to=targetIdx(f.querySelector('[data-f="to"]').value);
    if(to<0){ctx.toast('Type the package number to move it to');return}
    const q=f.querySelector('[data-f="qty"]');if(l&&moveLine(l.src,l.k,to,q.disabled?null:q.value)){S.move=null;paint()}return}
  if(b==='doadd'){const f=t.closest('[data-form]'),desc=f.querySelector('[data-f="desc"]').value.trim(),g=readShape(f);
    if(!desc||!g){ctx.toast('Give the item a name and every size in millimetres');return}
    push();S.plan.added.push({to:S.sel,desc,qty:Math.max(1,Math.round(num(f.querySelector('[data-f="qty"]').value))),uom:'PCS',g});touch(S.sel);S.adding=false;
    const r=layoutOf(S.sel);ctx.toast(r.unplaced.length&&!r.tight?'It does not fit in the room that is left — see the 3D view':r.unknown.length?`Added. ${r.unknown.length} line${r.unknown.length>1?'s':''} here ${r.unknown.length>1?'have':'has'} no size, so the room is not checked.`:'Added — it fits in the room that is left');return paint()}
  if(b==='nest'){const h=targetIdx($('#pkbHost').value);if(h<0){ctx.toast('Type the package number to put it inside');return}
    if(tryNest(S.sel,h)){ctx.toast(`${base(S.sel).id} now travels inside ${base(h).id} — one package fewer.`+(S.note||''));select(h)}return}
  if(t.matches('tr[data-line]')){if(e.target.closest('button,input,select'))return;const k=+t.dataset.line;S.line=S.line===k?null:k;if(viewer)viewer.select(S.line);
    el.querySelectorAll('tr[data-line]').forEach(r=>r.classList.toggle('sel',+r.dataset.line===S.line));return}
  if(t.dataset.pkg!==undefined)return select(+t.dataset.pkg)}
function onChange(e){
  const t=e.target;
  if(t.dataset.dim!==undefined){const d=dimsOf(S.sel),a=[d.L,d.W,d.H];const v=num(t.value);if(!(v>=.02&&v<=40)){ctx.toast('Size between 0.02 and 40 m');return side()}a[+t.dataset.dim]=v;setDims(S.sel,a);return paint()}
  if(t.id==='pkbSec'){S.sec=t.value;return list()}
  if(t.id==='pkbRoom'){S.room=t.checked;return list()}
  if(t.dataset.f==='k'){const sc=t.closest('.pkb-fr');sc.querySelectorAll('.pkb-ff').forEach(x=>x.hidden=x.dataset.for!==t.value)}}
function onInput(e){if(e.target.id==='pkbQ'){S.q=e.target.value;list()}}
function onKey(e){const c=e.target.closest&&e.target.closest('.pkb-card[data-pkg]');if(c&&(e.key==='Enter'||e.key===' ')){e.preventDefault();select(+c.dataset.pkg)}}
function onDrag(e){
  const c=e.target.closest&&e.target.closest('.pkb-card[draggable="true"],tr[data-line][draggable="true"]');if(!c)return;
  dragging=c.matches('.pkb-card')?{pkg:+c.dataset.pkg}:{pkg:S.sel,line:+c.dataset.line};
  try{e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',dragging.line!=null?'item':'package')}catch(_){}
  el.classList.add('pkb-dragging')}
function overTarget(e){const c=e.target.closest&&e.target.closest('.pkb-card[data-pkg]');if(c&&dragging&&+c.dataset.pkg!==dragging.pkg)return c;if(dragging&&e.target.closest&&e.target.closest('.pkb-stage')&&S.sel!==dragging.pkg)return $('.pkb-stage');return null}
function onOver(e){const c=overTarget(e);el.querySelectorAll('.pkb-drop').forEach(x=>x!==c&&x.classList.remove('pkb-drop'));if(c){e.preventDefault();c.classList.add('pkb-drop')}}
function onDrop(e){
  const c=overTarget(e);el.querySelectorAll('.pkb-drop').forEach(x=>x.classList.remove('pkb-drop'));el.classList.remove('pkb-dragging');
  if(!c||!dragging)return;e.preventDefault();e.stopPropagation();
  const to=c.matches('.pkb-card')?+c.dataset.pkg:S.sel,d=dragging;dragging=null;
  if(d.line!=null){const l=layoutOf(d.pkg).lines[d.line];if(l&&l.own&&moveLine(l.src,l.k,to,null)){ctx.toast(`Moved to ${base(to).id}`);select(to)}}
  else if(tryNest(d.pkg,to)){ctx.toast(`${base(d.pkg).id} now travels inside ${base(to).id} — one package fewer.`+(S.note||''));select(to)}}

/* ───────── mount ───────── */
function mount(host){
  if(viewer){try{viewer.dispose()}catch(e){}viewer=null}
  el=host;const x=ctx.list;
  // a list saved by an early version has package rows without item lines: the board still opens (sizes, totals, plan)
  for(const p of x.packages||[])if(!Array.isArray(p.items))p.items=[];
  for(const u of x.unmeasured||[])if(!Array.isArray(u.items))u.items=[];
  const bare=!(x.packages||[]).some(p=>p.items.length);
  S={label:x.label,src:x,bare,pk:x.packages||[],um:x.unmeasured||[],insight:ctx.insight,plan:null,undo:[],sel:null,line:null,q:'',sec:'',room:false,lay:new Map(),ai:false,aiAll:false,edit:null,move:null,adding:false,dirty:false,saved:!!x.plan,sugg:null,keepView:null};
  S.plan=normalize(x.plan);
  const secs=(x.sections||[]).map(s=>s.sec);
  el.innerHTML=`<div class="pkb">
   <div class="pkb-head"><div><h2>3D view</h2>
     <p>Every package to scale. Choose one on the left; drag an item line or a whole case onto another package to try it — the total follows.</p></div></div>
   ${x.planNote?`<div class="pkb-note warn pkb-follow" role="note">${planNoteHtml(x.planNote)}</div>`:''}
   ${bare?`<div class="pkb-note warn pkb-bare" role="note"><b>This list was saved without its item lines.</b> An earlier version kept only the package rows, so the packages are drawn at their real outer size but what is inside them is not known here. Upload the Excel file again and press “Save to library” — the contents, the room left and the suggestions then appear.</div>`:''}
   <div class="pkb-bar"></div>
   <div class="pkb-ai"></div>
   <div class="pkb-grid">
    <aside class="pkb-list" aria-label="Packages">
      <div class="pkb-tools"><input type="search" id="pkbQ" class="pk-input" placeholder="Search package or item" aria-label="Search package or item">
        <select id="pkbSec" class="pk-input" aria-label="Category"><option value="">All categories</option>${secs.map(s=>`<option>${esc(s)}</option>`).join('')}</select>
        <label class="pkb-chk"><input type="checkbox" id="pkbRoom"> only packages with room</label><span class="pkb-count"></span></div>
      <div class="pkb-items" role="listbox" aria-label="Packages by category"></div></aside>
    <section class="pkb-stage" aria-label="Package in 3D">
      <div class="pkb-stagehead"></div>
      <div class="pkb-3d"><div class="pkb-host"></div>
        <div class="pkb-views" role="group" aria-label="View"><button type="button" data-view="iso" aria-pressed="true">3D</button><button type="button" data-view="top" aria-pressed="false">Top</button><button type="button" data-view="side" aria-pressed="false">Side</button><button type="button" data-view="front" aria-pressed="false">End</button>
          <span></span><button type="button" data-tog="free" aria-pressed="true" title="Show the biggest room left">Room</button><button type="button" data-tog="person" aria-pressed="true" title="Show the 1.75 m figure">Figure</button><button type="button" data-tog="crate" aria-pressed="true" title="Show the crate or case around the items">Crate</button><span></span><button type="button" class="pkb-fs" data-fs aria-pressed="false" title="Full screen (Esc to close)" aria-label="Full screen"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg><span class="pkb-fsl">Full screen</span></button></div>
        <p class="pkb-hint">Drag to turn · scroll to zoom · right-drag to move · click an item</p></div>
      <p class="pkb-cap"></p></section>
    <aside class="pkb-side" aria-label="Selected package"></aside>
   </div>
   <datalist id="pkbTargets">${x.packages.map(p=>p.n===1?`<option value="${esc(p.id)}">${esc(short(p.desc,50))}</option>`:'').join('')}</datalist></div>`;
  const hostEl=$('.pkb-host');
  viewer=window.BMPack3D&&F()?window.BMPack3D.create(hostEl,{theme:ctx.theme(),onPick:line=>{S.line=line;if(viewer)viewer.select(line);el.querySelectorAll('tr[data-line]').forEach(r=>r.classList.toggle('sel',+r.dataset.line===line))}}):null;
  if(!viewer)hostEl.innerHTML='<p class="pkb-none pkb-no3d">The 3D view needs WebGL, which this browser has switched off. Sizes, room and the plan on the right still work.</p>';
  el.onclick=onClick;el.onchange=onChange;el.oninput=onInput;el.onkeydown=onKey;
  el.ondragstart=onDrag;el.ondragover=onOver;el.ondrop=onDrop;el.ondragend=()=>{dragging=null;el.classList.remove('pkb-dragging');el.querySelectorAll('.pkb-drop').forEach(x=>x.classList.remove('pkb-drop'))};
  // open on the package where the most can be gained
  let first=null;try{first=suggestions().find(s=>s.idx>=0&&!s.applied&&s.type!=='missing')}catch(e){try{console.error('3D packing · suggestions',e)}catch(_){}S.sugg=[]}
  let i=first?first.idx:0;if(!(i>=0))i=0;
  S.sel=S.pk.length?i:null;paint()}
/* V1C·16: the package view full screen — the browser's full screen when it allows it, otherwise the whole window */
function fullscreen(on){
  const st=$('.pkb-stage');if(!st)return;const now=st.classList.contains('pkb-full');on=on==null?!now:on;
  const done=()=>{st.classList.toggle('pkb-full',on);document.body.classList.toggle('pkb-full-on',on);
    const b=$('[data-fs]');if(b){b.setAttribute('aria-pressed',String(on));b.title=on?'Leave full screen (Esc)':'Full screen (Esc to close)';const l=b.querySelector('.pkb-fsl');if(l)l.textContent=on?'Exit':'Full screen'}
    setTimeout(()=>{if(viewer)viewer.refit()},60)};
  try{if(on&&st.requestFullscreen&&!document.fullscreenElement){st.requestFullscreen().catch(()=>{}).finally(done);return}
    if(!on&&document.fullscreenElement){document.exitFullscreen().catch(()=>{}).finally(done);return}}catch(e){}
  done()}
if(document.addEventListener)document.addEventListener('fullscreenchange',()=>{const st=el&&el.querySelector('.pkb-stage');if(st&&st.classList.contains('pkb-full')&&!document.fullscreenElement)fullscreen(false)});
if(document.addEventListener)document.addEventListener('keydown',e=>{if(e.key==='Escape'&&el&&el.querySelector('.pkb-stage.pkb-full')&&!document.fullscreenElement)fullscreen(false)});
function sync(host,c){
  ctx=c;if(!c||!c.list)return;
  if(!F()){host.innerHTML='<p class="pk-muted">The 3D packing page could not load. Reload the page.</p>';return}
  if(!S||el!==host||S.src!==c.list||!host.querySelector('.pkb')){mount(host);return}
  if(S.insight!==c.insight){S.insight=c.insight;S.sugg=null;paint()}
  if(viewer){viewer.theme(c.theme());viewer.active(true);viewer.resize()}}
function pause(){if(viewer)viewer.active(false)}
/* 1C79: the Combine page reads the plan as it is on this page (saved or not) and hands a saved one back */
function planOf(list){return S&&S.src===list?clone(S.plan):null}
function replan(list){if(!S||S.src!==list)return;S.plan=normalize(list.plan);S.saved=!!list.plan;S.dirty=false;S.undo=[];S.lay=new Map();S.sugg=null;if(el&&el.isConnected&&el.querySelector('.pkb'))try{paint()}catch(e){}}
// open on one package (from the AI difference check: a package number is a link to its 3D view)
function focus(id){if(!S)return false;const i=targetIdx(id);if(i<0)return false;S.q='';S.sec='';S.room=false;const q=$('#pkbQ');if(q)q.value='';const c=$('#pkbSec');if(c)c.value='';const r=$('#pkbRoom');if(r)r.checked=false;select(i);return true}
window.BMPackBoard={sync,pause,focus,propose,applyAll,planOf,replan,state:()=>S?{label:S.label,sel:S.sel,plan:clone(S.plan),totals:totals(),suggestions:suggestions().map(s=>({id:s.id,type:s.type,save:s.save,applied:!!s.applied,title:s.title})),fill:S.sel==null?null:fillOf(S.sel)}:null,
  _test:{select:i=>select(i),apply,tryNest:(g,h)=>{const ok=tryNest(g,h);paint();return ok},moveLine:(a,k,b,q)=>{const ok=moveLine(a,k,b,q);paint();return ok},setDims:(i,d)=>{setDims(i,d);paint()},layoutOf:i=>layoutOf(i)}};
})();
