/* BoilerMech 1C79 — packing_combine.js: the "Combine" page of the Packing List.

   A draft packing list often ends with crates and cases that are only partly filled — the last crate of bricks, a case of
   bolts with room to spare, a small case of gaskets on its own. This page says which can go together, package by
   package ("put G-21 into G-04"), and why, with the numbers:

     how full a package is   counted: the same goods in a package of the same size elsewhere on this list
                             (R-1 TO R-4 hold 336 bricks a crate, R-5 holds 120 → 36 % full)
                             estimate: its weight against a package of the same size and goods, or — for a small case —
                             at most its own case
     who may share           the same packer (they crate it at their place), the same goods or the same kind of goods,
                             never dangerous goods with anything else, never a single machine crated on its own
     how much                together at most 95 % full when counted, 85 % when estimated, and no heavier than a package
                             of the same size on this list carries

   One step = unpack the guest and pack its contents into the host. "Add to plan" writes it into the packing plan (the
   same plan as 3D packing: item lines moved), so 3D packing, Analysis and Plan shipment follow. "Ask AI" sends the
   steps and the packages to Claude (packing_combine_ai.py): a verdict per step and ideas the arithmetic cannot prove.

   window.BMPackCombine.find(list, plan)   the steps, without the page (3D packing and Analysis use it)
   window.BMPackCombine.render(host, ctx)  ctx: {list, api, toast, board, open3d} — called by packing_page.js */
(function(){
'use strict';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>{const n=Number(v);return isFinite(n)?n:0};
const fx=(v,d)=>num(v).toLocaleString('en-MY',{minimumFractionDigits:d,maximumFractionDigits:d});
const n0=v=>fx(v,0),n1=v=>fx(v,1),n2=v=>fx(v,2);
const pc=v=>Math.round(num(v)*100)+'%';
const qt=v=>{const r=Math.round(num(v)*100)/100;return r.toLocaleString('en-MY',{maximumFractionDigits:2})};
const clone=o=>JSON.parse(JSON.stringify(o||null));
const norm=s=>String(s||'').toUpperCase().replace(/\s+/g,' ').trim();
const BOX=/CRATE|CASE|BOX|PALLET|CARTON|SKID/i;
const NOTBOX=/BUNDLE|BARE|LOOSE|PACKAGE|UNIT|COIL|ROLL\b/i;
// goods that never share a package with other goods (dangerous goods, things that spoil others)
// (a gas duct, an oil-filled gauge or a tin of grease is not: only gases in cylinders, fuels and named oils count)
const HAZ=/PAINT(?!ED)|CHEMICAL|THINNER|SOLVENT|\bACID|ALKALI|CAUSTIC|\b(LPG|ACETYLENE|OXYGEN|PROPANE|ARGON)\b|GAS\s+(CYLINDER|BOTTLE|TANK)|DIESEL|PETROL|KEROSENE|(FUEL|THERMAL|HYDRAULIC|LUBE|ENGINE)\s+OIL|BATTER(Y|IES)|EXPLOS|FLAMMABLE|AEROSOL|ADHESIVE|\bGLUE|RESIN|HAZARD|DANGEROUS|\bDG\b/i;
const UNITUOM=/^(UNIT|UNITS|SET|SETS|NOS|NO|EA|LOT)$/i;
const STOP=new Set(['C/W','CW','WITH','AND','&','THE','OF','FOR','X','@','TO','IN','ON','-']);
const LIM={counted:.95,scaled:.9,estimate:.85};   // scaled: counted against the same goods in a package of another size
const LV={counted:0,scaled:1,estimate:2},worst=(a,b)=>LV[a]>=LV[b]?a:b;

/** the goods of an item line, for counting: its first three words ("SK 34 FIREBRICKS", "BOLT NUT M16") */
function ikey(d){
  const w=String(d||'').toUpperCase().replace(/\([^)]*\)/g,' ').replace(/[^A-Z0-9."/-]+/g,' ').trim().split(/\s+/).filter(x=>x&&!STOP.has(x));
  return w.slice(0,3).join(' ')}
const fp=d=>{const a=[d.L,d.W].sort((x,y)=>y-x);return [a[0],a[1],d.H]};
const same=(a,b)=>{const x=fp(a),y=fp(b);return Math.abs(x[0]-y[0])<=.031&&Math.abs(x[1]-y[1])<=.031&&Math.abs(x[2]-y[2])<=.031};
const vol=d=>d.L*d.W*d.H;
const fitsIn=(g,h)=>{const a=[g.L,g.W,g.H].sort((x,y)=>y-x),b=[h.L,h.W,h.H].sort((x,y)=>y-x);return a.every((v,k)=>v<=b[k]+.021)};
const dimTxt=d=>`${n2(d.L)} × ${n2(d.W)} × ${n2(d.H)} m`;
const typeOf=q=>(q.type||'package').toLowerCase();

/* ───────── the arithmetic ───────── */
function mix(g,h){   // '' = may share a package, otherwise why not
  if(g.packer!==h.packer)return 'packed by '+(g.packer||'?')+', not '+(h.packer||'?');
  // 1D09: glass, gauges and instruments never go into one package with heavy goods (steel, valves, bricks), whatever the section
  if(!g.frag!==!h.frag&&(g.frag?h:g).dense)return 'fragile goods are not put in with heavy ones';
  if(g.sec===h.sec&&g.sec)return '';
  if(g.haz||h.haz)return 'dangerous goods are kept apart';
  if(g.cat&&g.cat===h.cat&&g.cat!=='OTHER')return '';
  return 'different goods ('+(g.sec||'?')+' and '+(h.sec||'?')+')'}
// whatever a saved list or plan holds (an old version, a hand edit), it is read defensively: lists that are not lists are
// empty, numbers that are not numbers are 0, a size or a weight below zero is no size
const arr=v=>Array.isArray(v)?v:[];
const pos=v=>{const n=num(v);return n>0&&n<1e7?n:0};
function involved(plan){const s=new Set();if(!plan||typeof plan!=='object')return s;
  for(const m of arr(plan.moves))if(m&&typeof m==='object'){s.add(+m.from);s.add(+m.to)}for(const m of arr(plan.nest))if(m&&typeof m==='object'){s.add(+m.g);s.add(+m.h)}
  for(const a of arr(plan.added))if(a&&typeof a==='object')s.add(+a.to);return s}
function prep(list,plan){
  const pk=arr(list&&list.packages);plan=plan&&typeof plan==='object'?plan:null;
  return pk.map((p,i)=>{p=p&&typeof p==='object'?p:{};const n=Math.max(1,Math.min(1000,Math.round(pos(p.n))||1)),dd=plan&&plan.dims&&typeof plan.dims==='object'?plan.dims[i]:null;
    const d=Array.isArray(dd)&&dd.length===3?{L:pos(dd[0]),W:pos(dd[1]),H:pos(dd[2])}:{L:pos(p.L),W:pos(p.W),H:pos(p.H)};
    const items=arr(p.items).map((it,k)=>it&&typeof it==='object'?{k,key:ikey(it.desc),desc:String(it.desc||''),per:pos(it.qty)/n,uom:String(it.uom||'').toUpperCase()}:{k,key:''}).filter(x=>x.key);
    const kg=pos(p.kgEach)||pos(p.kg)/n;
    const unit=items.length===1&&items[0].per<=2&&(UNITUOM.test(items[0].uom)||!items[0].uom);
    const F=window.BMPackFit,frag=!!(F&&F.fragile)&&items.some(x=>F.fragile(x.desc)),v=d.L*d.W*d.H,dense=v>0&&kg/v>350;
    return {frag,dense,i,p,id:String(p.id||'#'+(i+1)),n,kg,d,sec:norm(p.sec),cat:norm(p.cat),packer:norm(p.pickup),type:norm(p.ptype),desc:String(p.desc||''),items,unit,
      haz:HAZ.test((p.sec||'')+' '+(p.desc||'')+' '+items.map(x=>x.desc).join(' '))}})}

function engine(list,plan){
  const P=prep(list,plan),busy=involved(plan);
  // how much of each goods a package of a given size holds: every line of the list, a range counted per package
  const refs=new Map();
  for(const q of P){if(!(q.d.L>0&&q.d.W>0&&q.d.H>0))continue;const pure=q.items.length===1;
    for(const it of q.items)if(it.per>0){if(!refs.has(it.key))refs.set(it.key,[]);refs.get(it.key).push({q,per:it.per,pure})}}
  function capAt(key,d,ex){
    const R=(refs.get(key)||[]).filter(r=>!ex.includes(r.q.i));if(!R.length)return null;
    const ss=R.filter(r=>same(r.q.d,d));
    if(ss.length){const pool=ss.some(r=>r.pure)?ss.filter(r=>r.pure):ss;const b=pool.reduce((a,r)=>r.per>a.per?r:a);return {cap:b.per,ref:b.q,how:'same'}}
    const pure=R.filter(r=>r.pure&&r.q.n>1);   // another size: only from a range of identical crates (they are full)
    if(pure.length){const b=pure.reduce((a,r)=>r.per/vol(r.q.d)>a.per/vol(a.q.d)?r:a);return {cap:b.per*vol(d)/vol(b.q.d),ref:b.q,how:'scaled'}}
    return null}
  function kgRefAt(d,sec,ex){let b=null;for(const q of P)if(!ex.includes(q.i)&&q.sec===sec&&same(q.d,d)&&q.kg>0&&(!b||q.kg>b.kg))b=q;return b}
  /* how much of a package of size d the contents of q take — null when it cannot be said */
  function fillAt(q,d,ex){
    ex=ex||[q.i];
    if(q.items.length){const parts=[];let f=0,ok=true,how='counted';
      for(const it of q.items){const c=capAt(it.key,d,ex);if(!c){ok=false;break}f+=it.per/c.cap;if(c.how!=='same')how='scaled';parts.push({it,c})}
      if(ok)return {f,how,src:'qty',parts}}
    if(q.unit)return null;                                   // a machine crated on its own: its weight says nothing about room
    const kr=kgRefAt(d,q.sec,ex);
    if(same(q.d,d)){if(kr&&kr.kg>q.kg*1.02)return {f:q.kg/kr.kg,how:'estimate',src:'kg',ref:kr};return null}
    if(fitsIn(q.d,d)){const fv=vol(q.d)/vol(d),fk=kr?q.kg/kr.kg:0;return {f:Math.max(fv,fk),how:'estimate',src:fk>fv?'kg':'size',ref:kr}}
    return null}
  const eligible=q=>q.n===1&&BOX.test(q.type)&&!NOTBOX.test(q.type)&&q.items.length>0&&!busy.has(q.i)&&q.d.L>0&&q.d.W>0&&q.d.H>0;
  const E=P.filter(eligible),F=new Map();
  for(const q of E){const f=fillAt(q,q.d);if(f)F.set(q.i,f)}
  // the emptiest packages are offered first; each goes to the host it fills best (best fit), the host keeps taking guests
  // a host must have a known fill; a guest may also be a small case whose fill is not known (its contents take at most
  // its own case). Counted guests first — a step that is counted is worth more than one that is estimated.
  const rk=q=>F.has(q.i)?LV[F.get(q.i).how]:3;
  const order=E.filter(q=>(F.has(q.i)&&F.get(q.i).f<.9)||(!F.has(q.i)&&!q.unit)).sort((a,b)=>rk(a)-rk(b)||(F.has(a.i)&&F.has(b.i)?F.get(a.i).f-F.get(b.i).f:0)||vol(a.d)-vol(b.d));
  /* 1D82 (asked: the best plan) · which goes where depends on who is asked first: the same rules in some sixty orders, and the one that saves the most room is kept (a step that is
     counted weighs more than one that is estimated). Same list, same answer */
  const assign=(order,roomy)=>{
  const st=new Map();for(const q of E)st.set(q.i,{f:F.has(q.i)?F.get(q.i).f:null,kg:q.kg,how:F.has(q.i)?F.get(q.i).how:'',role:'',guests:[]});
  const tried=new Map();
  for(const g of order){
    if(st.get(g.i).role)continue;let best=null;
    for(const h of E){
      if(h.i===g.i||!st.has(h.i)||st.get(h.i).role==='guest'||mix(g,h))continue;
      const H=st.get(h.i);if(H.f==null||H.f>=.93)continue;
      const ex=[g.i,h.i,...H.guests.map(x=>x.q.i)];
      const fg=fillAt(g,h.d,ex);if(!fg)continue;
      const how=worst(H.how,fg.how),after=H.f+fg.f,kgAfter=H.kg+g.kg;
      const kr=kgRefAt(h.d,h.sec,ex);
      const kgOk=kr?kgAfter<=kr.kg*1.05:kgAfter<=Math.min(2500,1400*vol(h.d));
      const t={h,fg,how,after,kgAfter,kr,kgOk};
      if(!tried.has(g.i)||after<tried.get(g.i).after)tried.set(g.i,t);  // the nearest miss, to say why nothing was done
      if(after>LIM[how]||!kgOk)continue;
      if(!best||(roomy?after<best.after-1e-9:after>best.after+1e-9)||(Math.abs(after-best.after)<1e-9&&vol(h.d)>vol(best.h.d)))best=t}
    if(!best)continue;
    const H=st.get(best.h.i);
    H.guests.push({q:g,fg:best.fg});H.role='host';H.f=best.after;H.kg=best.kgAfter;H.how=best.how;H.kr=best.kr;H.kgOk=best.kgOk;st.get(g.i).role='guest'}
  let worth=0;for(const H of st.values())if(H.role==='host')for(const x of H.guests)worth+=(vol(x.q.d)+.02)*[1,.95,.85][LV[x.fg.how]];
  return {st,tried,worth}};
  let won=assign(order,false);
  if(order.length>1&&order.length<=400){let s=7;const rnd=()=>(s=s*16807%2147483647)/2147483647,by=k=>order.slice().sort((a,b)=>k(b)-k(a)),base=[by(q=>vol(q.d)),by(q=>-vol(q.d)),by(q=>q.kg),by(q=>F.has(q.i)?-F.get(q.i).f:-1),order];
    for(let t=0;t<(order.length>120?16:60);t++){const o=t<base.length?base[t]:base[t%base.length].map((q,i)=>({q,k:i+rnd()*(2+t%7)*1.5})).sort((a,b)=>a.k-b.k).map(x=>x.q),x=assign(o,t%3===2);if(x.worth>won.worth+1e-6)won=x}}
  const {st,tried}=won;
  const steps=[];
  for(const [i,H] of st){if(H.role!=='host')continue;const h=P[i],f0=F.get(i);
    steps.push({id:'cb:'+h.id+'<'+H.guests.map(x=>x.q.id).join('+'),host:i,hostId:h.id,guests:H.guests.map(x=>x.q.i),guestIds:H.guests.map(x=>x.q.id),
      before:f0.f,hostFill:f0,parts:H.guests.map(x=>({q:x.q,fg:x.fg})),after:H.f,kgBefore:h.kg,kgAfter:H.kg,kgRef:H.kr||null,how:H.how,
      save:H.guests.reduce((a,x)=>a+vol(x.q.d),0),pkgs:H.guests.length,h})}
  steps.sort((a,b)=>b.save-a.save||a.hostId.localeCompare(b.hostId));
  // the partly filled packages left as they are, and why
  const alone=[];
  for(const q of E){const f=F.get(q.i),s=st.get(q.i);if(!f||f.f>=.75||(s&&s.role))continue;
    const t=tried.get(q.i);let why;
    if(t){why=!t.kgOk?`with ${t.h.id} it would weigh ${n0(t.kgAfter)} kg${t.kr?` — ${t.kr.id}, the same size, carries ${n0(t.kr.kg)} kg`:''}`
      :`with ${t.h.id} it would be ${pc(t.after)} full — more than ${Math.round(LIM[t.how]*100)}% does not close well`}
    else{const others=E.filter(h=>h.i!==q.i),ok=others.filter(h=>!mix(q,h)),haz=others.some(h=>/dangerous/.test(mix(q,h)));
      why=!others.length?'no other single package to share with'
        :!ok.length?(haz&&q.haz?'dangerous goods are kept apart':'no other package of the same packer and goods')
        :ok.every(h=>F.has(h.i)&&F.get(h.i).f>=.9)?`the other packages of the same goods (${ok.slice(0,3).map(h=>h.id).join(', ')}) are full`
        :ok.every(h=>!F.has(h.i))?`the fill of ${ok.slice(0,3).map(h=>h.id).join(', ')} is not known — ask the AI or the packer`
        :'its goods are not counted in a package of the other size'}
    alone.push({q,f,why})}
  alone.sort((a,b)=>a.f.f-b.f.f);
  const unknown=E.filter(q=>!F.has(q.i)&&st.get(q.i).role!=='guest').map(q=>({q,why:q.unit?'one machine crated on its own':'no package of the same size and goods on the list to compare with'}));
  return {P,steps,alone,unknown,applied:appliedSteps(P,plan),busy,fill:F,fillOf:(q,d,ex)=>fillAt(q,d,ex),kgRefOf:(d,sec,ex)=>kgRefAt(d,sec,ex)}}

/* steps already in the plan: every line of a guest moved into the same host */
function appliedSteps(P,plan){
  const by=new Map();
  for(const m of arr(plan&&plan.moves)){if(!m||typeof m!=='object')continue;const g=P[+m.from],h=P[+m.to];if(!g||!h||g===h)continue;if(!by.has(g.i))by.set(g.i,new Set());by.get(g.i).add(h.i)}
  const out=new Map();
  for(const [gi,hs] of by){if(hs.size!==1)continue;const hi=[...hs][0],g=P[gi];
    const moved=new Set(arr(plan.moves).filter(m=>m&&+m.from===gi&&m.qty==null).map(m=>+m.item));
    if(g.items.length&&g.items.every(it=>moved.has(it.k))){if(!out.has(hi))out.set(hi,[]);out.get(hi).push(gi)}}
  return [...out].map(([h,gs])=>({host:h,hostId:P[h].id,guests:gs,guestIds:gs.map(g=>P[g].id),save:gs.reduce((a,g)=>a+vol(P[g].d),0),pkgs:gs.length}))}

/* the same steps for 3D packing and Analysis: plain words, one line each */
function find(list,plan){
  try{const r=engine(list,plan);
    return r.steps.map(s=>({id:s.id,host:s.host,guests:s.guests,hostId:s.hostId,guestIds:s.guestIds,save:s.save,pkgs:s.pkgs,how:s.how,before:s.before,after:s.after,kgAfter:s.kgAfter,
      title:`${s.guestIds.join(', ')} → into ${s.hostId}`,
      text:`${s.hostId} is ${pc(s.before)} full; with ${s.guestIds.join(' and ')} ${pc(s.after)}, ${n0(s.kgAfter)} kg. Same packer, same goods${s.how==='counted'?'':' — estimated, confirm with the packer'}.`}))}
  catch(e){try{console.error('Combine',e)}catch(_){}return []}}

/* ───────── words ───────── */
function fillWords(q,f,d){
  if(!f)return '';
  if(f.src==='qty'){const p=f.parts.slice().sort((a,b)=>b.it.per/b.c.cap-a.it.per/a.c.cap)[0];if(!p)return '';
    const more=f.parts.length>1?` (+ ${f.parts.length-1} more line${f.parts.length>2?'s':''})`:'';
    return `${qt(p.it.per)} ${p.it.uom||'pcs'} ${esc(p.it.key.toLowerCase())}${more} — ${p.c.how==='same'?`${esc(p.c.ref.id)}, the same size, holds ${qt(p.c.cap)}`:`about ${qt(p.c.cap)} by the size of ${esc(p.c.ref.id)}`}`}
  if(f.src==='kg')return `${n0(q.kg)} kg — ${esc(f.ref.id)}, ${same(f.ref.d,d)?'the same size':'that size'}, carries ${n0(f.ref.kg)} kg`;
  return `at most its own ${esc(typeOf(q))}, ${n2(vol(q.d))} m³ of ${n2(vol(d))} m³`}

/* ───────── how it loads into containers (packing_load.js) ───────── */
const SECPAL=['#2f7fd1','#e07a3f','#2aa876','#b05cc6','#d1a52f','#d9547a','#3db4c9','#8a7f6a'];
const CT_KEY='bm.combine.ct';
function ctType(){try{const t=localStorage.getItem(CT_KEY);if(t&&window.BMPackLoad&&window.BMPackLoad.TYPES[t])return t}catch(e){}return '40HC'}
const LOADC=new Map();   // the last plans worked out, by what they were worked out from
function loadPlans(x,plan,steps,type,later){
  const L=window.BMPackLoad;if(!L)return null;
  const hold=later instanceof Set?later:new Set();            // 1C80: packages that ship later are in no container of this shipment
  const without=new Set([...steps.flatMap(s=>s.guests),...hold]);
  const key=JSON.stringify([x.label,type,plan&&plan.moves,plan&&plan.dims,plan&&plan.nest,[...without].sort(),[...hold].sort(),(x.packages||[]).length]);
  if(LOADC.has(key))return LOADC.get(key);
  const now=L.plan(L.boxesOf(x,plan,hold.size?{without:hold}:undefined),type),after=steps.length?L.plan(L.boxesOf(x,plan,{without}),type):now;
  const r={now,after};LOADC.clear();LOADC.set(key,r);return r}
function contSvg(c,T,col){
  const W=600,H=Math.round(W*T.W/T.L),k=W/T.L;
  const r=c.stacks.map(st=>{const b=st.boxes[0],f=col(b.sec),x=st.x*k,y=st.y*k,w=st.w*k,h=st.l*k,ids=[...new Set(st.boxes.map(q=>q.short||q.id))];
    const lab=ids.length===1?ids[0]+(st.boxes.length>1?' ×'+st.boxes.length:''):ids.length===2&&st.boxes.length===2?ids.join(' / '):ids[0]+' +'+(st.boxes.length-1);
    const tip=st.boxes.map(q=>`${q.label} · ${q.desc} · ${q.L.toFixed(2)} × ${q.W.toFixed(2)} × ${q.H.toFixed(2)} m · ${Math.round(q.kg).toLocaleString('en-MY')} kg`).join('\n')+(st.boxes.length>1?`\nstacked ${st.boxes.length} high · ${st.h.toFixed(2)} m`:'');
    // the longest label that fits across; else turned along a narrow, long stack; else none (the tooltip has it all)
    const cand=[...new Set([lab,ids[0]+(st.boxes.length>1?' +'+(st.boxes.length-1):''),ids[0]])],fit=(t,room,f)=>room>=t.length*f*.62+6;
    let fs=Math.min(11,h*.42),txt=h>=12?cand.find(t=>fit(t,w,fs)):null,rot=false;
    if(!txt&&w>=12){const f2=Math.min(11,w*.42);const t2=cand.find(t=>fit(t,h,f2));if(t2){txt=t2;fs=f2;rot=true}}
    const show=!!txt;
    return `<g class="pkl-st${st.boxes.length>1?' tall':''}"><title>${esc(tip)}</title><rect x="${(x+.75).toFixed(1)}" y="${(y+.75).toFixed(1)}" width="${Math.max(1,w-1.5).toFixed(1)}" height="${Math.max(1,h-1.5).toFixed(1)}" rx="3" fill="${f}" fill-opacity="${st.boxes.length>1?.95:.72}"/>${st.boxes.length>1?`<rect x="${(x+3).toFixed(1)}" y="${(y+3).toFixed(1)}" width="${Math.max(1,w-6).toFixed(1)}" height="${Math.max(1,h-6).toFixed(1)}" rx="2" fill="none" class="pkl-in"/>`:''}${show?`<text x="${(x+w/2).toFixed(1)}" y="${(y+h/2+fs*.36).toFixed(1)}" font-size="${fs.toFixed(1)}" text-anchor="middle"${rot?` transform="rotate(-90 ${(x+w/2).toFixed(1)} ${(y+h/2).toFixed(1)})"`:''}>${esc(txt)}</text>`:''}</g>`}).join('');
  return `<svg class="pkl-svg" viewBox="-2 -2 ${W+16} ${H+4}" preserveAspectRatio="xMinYMid meet" role="img" aria-label="Floor of container ${c.no}: ${c.n} packages, ${Math.round(c.floor*100)}% of the floor">
   <rect x="0" y="0" width="${W}" height="${H}" rx="4" class="pkl-box"/>${r}<path d="M${W+3} 6 v${H-12}" class="pkl-door"/><text x="${W+9}" y="${H/2+3}" class="pkl-doort" font-size="9" text-anchor="middle" transform="rotate(90 ${W+9} ${H/2})">door</text></svg>`}
function loadHtml(x,plan,R,open,S,opt){
  opt=opt||{};const L=window.BMPackLoad;if(!L)return '';const type=ctType(),T=L.TYPES[type];
  const P=loadPlans(x,plan,open,type,opt.later);if(!P)return '';
  if(!P.now.boxes)return `<section class="pk-card pkl"><div class="pkl-head"><div><h2>Containers</h2><p>No package of this list has a size yet — the containers cannot be estimated.</p></div></div></section>`;
  const view=S.loadView==='after'&&open.length?'after':'now',V=P[view];
  const secs=[...new Set(R.P.map(q=>q.p.sec||q.p.cat||''))].sort(),col=sec=>SECPAL[Math.max(0,secs.indexOf(sec))%SECPAL.length];
  const nN=P.now.containers.length,nA=P.after.containers.length,list=V.containers,last=list[list.length-1];
  const showAll=S.loadAll||list.length<=6,shown=showAll?list:list.slice(0,3).concat(list.slice(-2));
  const heavy=list.filter(c=>c.kg>=V.maxKg*.92&&c.floor<.7);
  const light=last&&list.length>1&&last.floor<.35?last:null;
  const small=light&&type!=='20GP'&&L.smaller(light,'20GP');
  const laterN=opt.later instanceof Set?opt.later.size:0;
  const lines=[];
  if(open.length&&nA<nN)lines.push(`<b class="good">Combining the ${open.length} half-full package${open.length>1?'s':''} saves ${nN-nA} container${nN-nA>1?'s':''}: ${nA} × ${esc(T.name)}.</b> <button type="button" class="pkc-link" data-pkl-go="combine">Open Combine</button>`);
  else if(open.length)lines.push(`Combining the ${open.length} half-full package${open.length>1?'s':''} saves packages and m³, but not a whole ${esc(T.name)}${light?` — the last one still carries ${light.n} package${light.n>1?'s':''}`:''}. <button type="button" class="pkc-link" data-pkl-go="combine">Open Combine</button>`);
  if(light)lines.push(`Container ${light.no} is light: ${Math.round(light.floor*100)}% of the floor, ${t1(light.kg)} t — ${light.stacks.flatMap(st=>st.boxes).slice(0,6).map(b=>esc(b.label)).join(', ')}${light.n>6?' …':''}.${small?` It fits in a 20' GP.`:' Combine or hold these back and one container less is needed.'}`);
  if(heavy.length)lines.push(`${heavy.length} container${heavy.length>1?'s are':' is'} full by weight (${t1(V.maxKg)} t) before the floor is — heavy crates decide the count there, not the room.`);
  if(V.oversize.length)lines.push(`${V.oversize.length} package${V.oversize.length>1?'s do':' does'} not go in a ${esc(T.name)}: flat rack, open top or break bulk.`);
  if(laterN)lines.push(`Without the ${laterN} package line${laterN>1?'s':''} marked to ship later (below).`);
  return `<section class="pk-card pkl">
   <div class="pkl-head"><div><h2>Containers <small class="pkl-est">estimate</small></h2>
     <p>How many containers this draft needs, worked out from the outer size and weight of every package.</p></div>
    <div class="pkl-kpi"><b>${nN}</b><span>× ${esc(T.name)} now</span>${open.length?`<b class="${nA<nN?'good':''}">${nA}</b><span>after combining</span>`:''}${V.oversize.length?`<b class="warn">${V.oversize.length}</b><span>do not go in</span>`:''}</div></div>
   <div class="pkl-bar"><span class="pkl-seg" role="group" aria-label="Container">${Object.keys(L.TYPES).map(t=>`<button type="button" data-pkl-type="${t}" aria-pressed="${t===type}">${esc(L.TYPES[t].name)}</button>`).join('')}</span>
    ${open.length?`<span class="pkl-seg" role="group" aria-label="Which list"><button type="button" data-pkl-view="now" aria-pressed="${view==='now'}">As it is</button><button type="button" data-pkl-view="after" aria-pressed="${view==='after'}">After combining</button></span>`:''}
    <span class="pkl-keys">${secs.filter(sc=>V.containers.some(c=>c.stacks.some(st=>st.boxes.some(b=>b.sec===sc)))).slice(0,8).map(sc=>`<span><i style="background:${col(sc)}"></i>${esc(sc||'Other')}</span>`).join('')}<span><i class="tall"></i>stacked</span></span></div>
   ${lines.length?`<ul class="pkl-say">${lines.map(l=>`<li>${l}</li>`).join('')}</ul>`:''}
   <ol class="pkl-list">${shown.map((c,k)=>`${!showAll&&k===3?`<li class="pkl-gap"><button type="button" class="pkc-link" data-pkl-all>Show all ${list.length} containers</button></li>`:''}<li class="pkl-c${c===light?' light':''}">
     <div class="pkl-ct"><b>${esc(T.name)} · ${c.no}</b><span>${c.n} package${c.n>1?'s':''} · ${t1(c.kg)} t</span>
      <span class="pkl-m"><span class="pkl-mt" title="Floor used"><i style="width:${Math.min(100,c.floor*100).toFixed(0)}%"></i></span><small>floor ${Math.round(c.floor*100)}%</small></span>
      <span class="pkl-m"><span class="pkl-mt v" title="Room used (volume)"><i style="width:${Math.min(100,c.vol*100).toFixed(0)}%"></i></span><small>room ${Math.round(c.vol*100)}%</small></span>
      <span class="pkl-m"><span class="pkl-mt w" title="Payload used"><i style="width:${Math.min(100,c.kg/V.maxKg*100).toFixed(0)}%"></i></span><small>weight ${Math.round(c.kg/V.maxKg*100)}%</small></span></div>
     ${contSvg(c,T,col)}</li>`).join('')}${showAll&&list.length>6?`<li class="pkl-gap"><button type="button" class="pkc-link" data-pkl-all>Show fewer</button></li>`:''}</ol>
   ${V.oversize.length?`<details class="pkl-over"><summary>Not in a ${esc(T.name)} <span class="pk-chip">${V.oversize.length}</span></summary><ul>${V.oversize.slice(0,60).map(o=>`<li><b>${esc(o.b.label)}</b><span>${esc(o.b.desc)} — ${esc(o.why)}</span></li>`).join('')}</ul></details>`:''}
   <details class="pkl-rules"><summary>How this is estimated</summary><p>Every package stands upright and is turned on the floor only. It must pass the door. The heavier goes below, at most 3 high, and only a crate, case or pallet carries another (never a single machine; paint and chemicals are neither stacked on nor under). A container carries up to ${t1(V.maxKg)} t. It is an estimate — the forwarder's load plan decides.</p></details>
  </section>`}
const t1=kg=>(Math.round(num(kg)/100)/10).toLocaleString('en-MY',{minimumFractionDigits:1,maximumFractionDigits:1});

/* ───────── the page ───────── */
let el=null,ctx=null;
const ST=new Map();   // per list label: {ai, aiBusy, aiErr, skip:Set, showAlone}
const lsKey=l=>'bm.combine.skip.'+l;
function state(){const l=ctx.list.label;if(!ST.has(l)){let skip=[];try{skip=JSON.parse(localStorage.getItem(lsKey(l))||'[]')}catch(e){}ST.set(l,{ai:null,aiBusy:false,aiErr:'',skip:new Set(skip),showAlone:false,showSkip:false})}return ST.get(l)}
function saveSkip(s){try{localStorage.setItem(lsKey(ctx.list.label),JSON.stringify([...s.skip].slice(-200)))}catch(e){}}
let aiOn=null;
async function aiStatus(){if(aiOn!==null)return aiOn;try{const r=await ctx.api('/combine-ai');aiOn=!!r.on}catch(e){aiOn=false}return aiOn}
function boardPlan(){const B=ctx.board&&ctx.board();try{if(B&&B.planOf){const p=B.planOf(ctx.list);if(p)return p}}catch(e){}return clone(ctx.list.plan)||null}

function bar(s){
  const segs=[`<i class="h" style="width:${(Math.min(1,s.before)*100).toFixed(1)}%" title="${esc(s.hostId)} now: ${pc(s.before)}"></i>`];
  let at=s.before;
  s.parts.forEach((x,k)=>{const w=Math.max(0,Math.min(1-at,x.fg.f));segs.push(`<i class="g g${k%4}" style="width:${(w*100).toFixed(1)}%" title="${esc(x.q.id)}: ${pc(x.fg.f)}"></i>`);at+=x.fg.f});
  return `<div class="pkc-bar" role="img" aria-label="${esc(s.hostId)} ${pc(s.before)} full now, ${pc(s.after)} with ${esc(s.guestIds.join(' and '))}">${segs.join('')}<b class="lim" style="left:${Math.round(LIM[s.how]*100)}%" title="The most a package is filled to"></b></div>
   <div class="pkc-barkey"><span><i class="h"></i>${esc(s.hostId)} now ${pc(s.before)}</span>${s.parts.map((x,k)=>`<span><i class="g g${k%4}"></i>${esc(x.q.id)} +${pc(x.fg.f)}</span>`).join('')}<span class="pkc-after">= ${pc(s.after)} full</span></div>`}

function aiFor(s,A){if(!A)return '';const ids=s.guestIds.map(g=>g+'>'+s.hostId);const rs=(A.review||[]).filter(r=>ids.includes(r.step));if(!rs.length)return '';
  const worst=rs.find(r=>r.verdict==='skip')||rs.find(r=>r.verdict==='check')||rs[0];
  const L={do:'AI: do it',check:'AI: check first',skip:'AI: skip'};
  return `<p class="pkc-ai ${worst.verdict}"><b>${L[worst.verdict]}</b> ${rs.map(r=>esc(r.why)).join(' ')}</p>`}

function stepHtml(s,k,A,edit){
  const h=s.h,sameSec=s.parts.every(x=>x.q.sec===h.sec);
  const title=`Put ${s.guestIds.map(esc).map(x=>`<b>${x}</b>`).join(s.guestIds.length>2?', ':' and ')} into <b>${esc(s.hostId)}</b>`;
  const kgLine=s.kgRef?`${n0(s.kgAfter)} kg — ${esc(s.kgRef.id)}, the same size, carries ${n0(s.kgRef.kg)} kg`:`${n0(s.kgAfter)} kg — no package of this size on the list to compare the weight with: confirm the ${esc(typeOf(h))} carries it`;
  // 1C80: the card says the step in one line; how it was worked out opens on demand
  return `<li class="pkc-step" data-pkc-step="${esc(s.id)}">
   <div class="pkc-n">${k+1}</div>
   <div class="pkc-main">
    <div class="pkc-t"><h3>${title}</h3><span class="pkc-how ${s.how==='counted'?'counted':'estimate'}" title="${s.how==='counted'?'Counted from the same goods in a package of the same size on this list':'Estimated from weight or size — confirm with the packer'}">${s.how==='counted'?'Counted':'Estimate'}</span></div>
    <p class="pkc-line">${esc(s.hostId)} is <b>${pc(s.before)}</b> full → <b>${pc(s.after)}</b> with ${esc(s.guestIds.join(', '))} · ${n0(s.kgAfter)} kg · same packer${sameSec?', same goods':''}</p>
    ${bar(s)}
    ${aiFor(s,A)}
    <details class="pkc-work"><summary>How it was worked out</summary>
    <ul class="pkc-why">
     <li><span class="k">${esc(s.hostId)}</span><span>${esc(h.desc)} · ${dimTxt(h.d)} · ${pc(s.before)} full: ${fillWords(h,s.hostFill,h.d)}</span></li>
     ${s.parts.map(x=>`<li><span class="k g">${esc(x.q.id)}</span><span>${esc(x.q.desc)} · ${dimTxt(x.q.d)} · ${n0(x.q.kg)} kg → ${pc(x.fg.f)} of ${esc(s.hostId)}: ${fillWords(x.q,x.fg,h.d)}</span></li>`).join('')}
     <li><span class="k">After</span><span>${esc(s.hostId)} ${pc(s.after)} full · ${kgLine}</span></li>
     <li><span class="k">Why</span><span>same packer (${esc(h.p.pickup||'—')}) · ${sameSec?`same goods (${esc(h.p.sec||h.p.cat||'—')})`:`the same kind of goods (${esc(h.p.cat)})`}</span></li>
    </ul></details>
   </div>
   <div class="pkc-side">
    <div class="pkc-save"><b>−${s.pkgs}</b><span>package${s.pkgs>1?'s':''}</span><b>−${n2(s.save)}</b><span>m³</span></div>
    ${edit?`<button type="button" class="pk-btn pk-primary pk-sm" data-pkc-apply="${esc(s.id)}">Add to plan</button>`:''}
    <span class="pkc-sidelinks"><button type="button" class="pkc-link" data-pkc-3d="${esc(s.hostId)}">See in 3D</button>${edit?`<button type="button" class="pkc-link" data-pkc-skip="${esc(s.id)}">Not this one</button>`:''}</span>
   </div></li>`}

function draw(){drawPage();try{mount3d(lastItems)}catch(e){}}
let lastItems=[];
function drawPage(){
  if(!el||!ctx||!ctx.list)return;
  const x=ctx.list,S=state(),plan=boardPlan(),R=engine(x,plan),A=S.ai,edit=ctx.canEdit?ctx.canEdit():true;
  const open=R.steps.filter(s=>!S.skip.has(s.id)),skipped=R.steps.filter(s=>S.skip.has(s.id));
  const nowCbm=R.P.reduce((a,q)=>a+(R.applied.some(ap=>ap.guests.includes(q.i))?0:vol(q.d)*q.n),0),nowN=R.P.reduce((a,q)=>a+(R.applied.some(ap=>ap.guests.includes(q.i))?0:q.n),0);
  let cut=0,dn=0;
  // 1C83: an idea may put several packages into one (three small cartons into a crate) — each of them checked
  const ideas=A?(A.ideas||[]).map(d=>{const ids=(Array.isArray(d.guests)&&d.guests.length?d.guests:[d.guest]).filter(Boolean),gs=ids.map(id=>R.P.find(q=>q.id===id));
      return {...d,ids,gs,g:gs[0],h:R.P.find(q=>q.id===d.host),label:ids.join(', ')}})
    .filter(d=>d.h&&d.gs.length&&d.gs.every(g=>g&&g.i!==d.h.i&&!R.busy.has(g.i)&&!/dangerous|packed by/.test(mix(g,d.h)))&&!/dangerous|packed by/.test(d.gs.length>1?d.gs.slice(1).map(g=>mix(d.gs[0],g)).join(' '):'')
      &&!d.gs.every(g=>R.steps.some(s=>s.guests.includes(g.i)&&s.host===d.h.i))):[];   // the AI never overrides these rules
  // 1C82: every AI idea is checked like a step — the host's fill and the guests' contents in it, the weight against a
  // package of the same size — and only what fits is drawn and offered; the rest is named with the reason
  const aiOk=[],aiNo=[],aiUsed=new Set();
  for(const d of ideas){if(d.gs.some(g=>aiUsed.has(g.i)))continue;
    const H=R.fill.get(d.h.i),ex=[...d.gs.map(g=>g.i),d.h.i],fgs=d.gs.map(g=>R.fillOf(g,d.h.d,ex));
    const id='ai:'+d.ids.join(',')+'>'+d.host;
    // 1C82: the list cannot say how full (no package of the same size and goods to compare with) — then the items
    // themselves are laid out at their real size: everything of all of them in the receiving package, or the idea is not drawn
    if(!H||fgs.some(f=>!f)){const L=laidOut(d.h,d.gs,R,open);if(L.ok){aiOk.push(Object.assign(L.step,{id,ai:true,why:d.why,check:d.check}));d.gs.forEach(g=>aiUsed.add(g.i));continue}
      aiNo.push({d,why:/no size or count/.test(L.why||'')?(!H?`how full ${d.host} is cannot be told — no package of its size and goods to compare with, and its items have no size: give the item sizes in 3D packing, or ask the packer`:`the room the contents of ${d.label} take cannot be told — the items have no size: give them in 3D packing`):(L.why||`how full ${d.host} is is not known`)});continue}
    // a host that already takes a step: the idea comes on top of it
    const base=open.find(st=>st.host===d.h.i),before=base?base.after:H.f,kg0=base?base.kgAfter:d.h.kg;
    const after=before+fgs.reduce((a,f)=>a+f.f,0),kgAfter=kg0+d.gs.reduce((a,g)=>a+g.kg,0),kr=R.kgRefOf(d.h.d,d.h.sec,ex),kgMax=kr?kr.kg*1.05:Math.min(2500,1400*vol(d.h.d));
    if(after>1.001){aiNo.push({d,why:`${d.host} would be ${pc(after)} full`});continue}
    if(kgAfter>kgMax){aiNo.push({d,why:`${n0(kgAfter)} kg — more than ${d.host}'s size carries`});continue}
    const fc=fitCheck({h:d.h,parts:d.gs.map(q=>({q}))});if(fc&&fc.over>0&&!fc.tight){aiNo.push({d,why:`laid in item by item, ${fc.over} piece${fc.over>1?'s':''} do not fit`});continue}
    d.gs.forEach(g=>aiUsed.add(g.i));
    aiOk.push({id,ai:true,hostId:d.host,guestIds:d.ids.slice(),guests:d.gs.map(g=>g.i),host:d.h.i,h:d.h,before,parts:d.gs.map((q,j)=>({q,fg:fgs[j]})),after,kgAfter,how:fgs.every(f=>f.how==='counted')?'counted':fgs[0].how,why:d.why,check:d.check,on:base?base.id:'',alone:H.f})}
  // 1C82: the packages the numbers cannot judge: each tried, by laying its items out at their real size, in a package of
  // the same packer and goods — only what really fits (every piece placed, weight within) becomes a step
  {const taken=new Set([...open.flatMap(s=>[s.host,...s.guests]),...aiOk.flatMap(s=>[s.host,...s.guests]),...R.busy]);
   const cand=R.unknown.map(u=>u.q).filter(q=>!taken.has(q.i)&&!q.haz).sort((a,b)=>vol(a.d)-vol(b.d)).slice(0,60);
   for(const g of cand){if(taken.has(g.i))continue;let best=null;
     for(const h of R.P){if(h.i===g.i||taken.has(h.i)||h.n>1&&false||mix(g,h)||vol(h.d)<vol(g.d))continue;
       const L=laidOut(h,[g],R,open);if(L.ok&&(!best||L.step.after>best.step.after))best=L}
     if(best){const id='lo:'+g.id+'>'+best.step.hostId;if(S.skip.has(id))continue;open.push(Object.assign(best.step,{id}));taken.add(g.i);taken.add(best.step.host)}}}
  cut=open.reduce((a,s)=>a+s.save,0);dn=open.reduce((a,s)=>a+s.pkgs,0);
  // 1C80: the containers have their own page; here one line says what the steps do to them
  // 1D66: what packing it better saves, line by line: as the list stands, and after these steps. Containers and lorries placed one by one (the same answers as AI advice and Load plan)
  let gain=null;try{const LP=window.BMLoadPlanPage;if(LP&&LP.quickC){
    const later=ctx.later instanceof Set?ctx.later:new Set(),g=open.flatMap(s=>s.guests),out=new Set([...later,...g]),two=k=>R.applied.length||g.length?LP.pair(x,{plan:null,out:later},{plan,out},k):(v=>({a:v,b:v}))(LP.quick(x,plan,out,null,k,{plain:true}));
    gain={con:two('container'),lor:two('lorry')}}}catch(e){gain=null}
  const aN=R.applied.reduce((a,v)=>a+v.pkgs,0),aC=R.applied.reduce((a,v)=>a+v.save,0),tN=aN+dn,tC=aC+cut,N0=nowN+aN,C0=nowCbm+aC;
  el.innerHTML=`<div class="pkc">
  <section class="pk-card pkc-top">
   <div class="pkc-head"><div><h2>Combine</h2>
     <p>The better way to pack it: half-full packages that can go together. Same packer, same goods, room and weight checked. What you add goes into the packing plan, and everybody sees it.</p></div>
   </div>
   <div class="pkc-actions">
    <button type="button" class="pk-btn${open.length?'':' pk-primary'}" data-pkc-ai ${S.aiBusy?'disabled':''} title="Claude checks every step and looks for more (the list is sent, nothing is saved)">${S.aiBusy?'<span class="pkc-spin" aria-hidden="true"></span>AI is checking…':A?'Ask AI again':'Ask AI to check'}</button>
    ${R.applied.length||open.length?`<button type="button" class="pk-btn" data-pkc-print title="One page for the packer: what goes into what, item by item, with a box to tick — the steps in the plan, and the ones still to decide">Print for the packer</button>`:''}
    ${R.applied.length?`<span class="pkc-done">${R.applied.length} step${R.applied.length>1?'s':''} in the plan</span>`:''}
   </div>
   ${gainHtml(gain,N0,tN,C0,tC)}
   ${x.planNote&&window.BMPlanNote?`<p class="pkc-note warn pkc-follow" role="note">${window.BMPlanNote(x.planNote,'combine')}</p>`:''}
   ${S.aiErr?`<p class="pkc-note bad" role="alert">${esc(S.aiErr)}</p>`:''}
   ${A&&A.summary?`<p class="pkc-aisum"><b>AI</b> ${esc(A.summary)}<small>${esc(A.model||'')}${A.seconds?` · ${A.seconds} s`:''}</small></p>`:''}
  </section>
  ${(lastItems=open.concat(aiOk).map((t,i,all)=>Object.assign(t,{tag:t.ai?'AI':''}))).length?c3Html(lastItems,A,edit,aiNo)
   :`<section class="pk-card pkc-empty"><h3>${R.applied.length?'Every step found is in the plan':'Nothing to combine by the numbers'}</h3><p>${R.applied.length?'See 3D packing for the plan, or ask the AI for further ideas.':'No partly filled package has a partner of the same packer and goods with room for it. The AI can still look for combinations the arithmetic cannot prove.'}</p>${aiNo.length?`<p class="pkc-aino">AI ideas that do not check out: ${aiNo.map(t=>`<b>${esc(t.d.label||t.d.guest)} → ${esc(t.d.host)}</b> (${esc(t.why)})`).join(' · ')}</p>`:''}</section>`}
  ${R.applied.length?`<section class="pk-card pkc-applied"><h3>In the plan</h3><ul>${R.applied.map(a=>`<li><span><b>${a.guestIds.map(esc).join(', ')}</b> → into <b>${esc(a.hostId)}</b> · −${a.pkgs} package${a.pkgs>1?'s':''} · −${n2(a.save)} m³</span>${edit?`<button type="button" class="pkc-link" data-pkc-undo="${a.host}:${a.guests.join(',')}">Take out of the plan</button>`:''}</li>`).join('')}</ul></section>`:''}
  ${R.alone.length||R.unknown.length||skipped.length?`<details class="pk-card pkc-rest"${S.showAlone?' open':''}><summary>Left as they are, and why <span class="pk-chip">${R.alone.length+R.unknown.length+skipped.length}</span></summary>
   <ul>${skipped.map(s=>`<li><b>${s.guestIds.map(esc).join(', ')} → ${esc(s.hostId)}</b><span>you said not this one</span>${edit?`<button type="button" class="pkc-link" data-pkc-unskip="${esc(s.id)}">Show again</button>`:''}</li>`).join('')}
   ${R.alone.map(a=>`<li><b>${esc(a.q.id)}</b><span>${esc(a.q.desc)} · ${pc(a.f.f)} full (${a.f.how==='counted'?'counted':'estimate'}) — ${esc(a.why)}</span></li>`).join('')}
   ${R.unknown.slice(0,40).map(a=>`<li><b>${esc(a.q.id)}</b><span>${esc(a.q.desc)} — fill not known: ${esc(a.why)}</span></li>`).join('')}</ul></details>`:''}
 </div>`}

async function savePlan(plan,msg){
  const x=ctx.list,empty=!plan||!((plan.moves||[]).length||(plan.nest||[]).length||Object.keys(plan.dims||{}).length||(plan.added||[]).length||(plan.ticks||[]).length);
  if(plan&&!empty){const P=prep(x,plan),gone=new Set(appliedSteps(P,plan).flatMap(a=>a.guests));for(const n of plan.nest||[])gone.add(+n.g);
    plan.totals={cbmBefore:P.reduce((a,q)=>a+num(q.p.L)*num(q.p.W)*num(q.p.H)*q.n,0),cbmAfter:P.reduce((a,q)=>a+(gone.has(q.i)?0:vol(q.d)*q.n),0),pkgBefore:P.reduce((a,q)=>a+q.n,0),pkgAfter:P.reduce((a,q)=>a+(gone.has(q.i)?0:q.n),0)}}
  const pk=x.packages||[];if(plan&&!empty&&pk.length&&pk.every(p=>/^[0-9a-f]{12}$/.test(p.sig||'')))plan.ref=pk.map(p=>[String(p.id||'').replace(/\s+/g,' ').trim().slice(0,80),p.sig]);   // 1C79: the packages this plan was made for
  await ctx.api('/plan',{method:'POST',body:{label:x.label,value:empty?null:plan}});
  x.plan=empty?null:plan;x.planNote=null;
  const B=ctx.board&&ctx.board();try{if(B&&B.replan)B.replan(x)}catch(e){}
  if(ctx.planChanged)try{ctx.planChanged()}catch(e){}
  ctx.toast(msg);draw()}
function withMoves(plan,host,guests){
  plan=plan||{dims:{},moves:[],nest:[],added:[],ticks:[],note:''};plan.moves=plan.moves||[];
  const pk=ctx.list.packages||[];
  for(const g of guests)(pk[g].items||[]).forEach((it,k)=>{if(!plan.moves.some(m=>+m.from===g&&+m.item===k))plan.moves.push({from:g,item:k,to:host,qty:null})});
  return plan}
async function apply(ids){
  const R=engine(ctx.list,boardPlan()),list=R.steps.filter(s=>ids.includes(s.id));if(!list.length){ctx.toast('This step is no longer possible — the plan has changed');return draw()}
  let plan=clone(boardPlan());for(const s of list)plan=withMoves(plan,s.host,s.guests);
  const n=list.reduce((a,s)=>a+s.pkgs,0),c=list.reduce((a,s)=>a+s.save,0);
  try{await savePlan(plan,`${list.length===1?list[0].guestIds.join(', ')+' → into '+list[0].hostId:list.length+' steps'} — ${n} package${n>1?'s':''} fewer, −${n2(c)} m³. Saved in the packing plan.`)}catch(e){ctx.toast(e.message)}}
async function applyIdea(pair){
  // "G-02>G-01", or several into one (1C83): "G-21,G-22>G-04"
  const [gl,h]=pair.split('>'),ids=gl.split(',').map(x=>x.trim()).filter(Boolean),P=prep(ctx.list,boardPlan()),H=P.find(q=>q.id===h);if(!H||!ids.length)return;
  const busy=involved(boardPlan()),G=[];
  for(const g of ids){const q=P.find(x=>x.id===g);if(!q)return;if(busy.has(q.i)){ctx.toast(g+' is already moved in the plan');return}if(!q.items.length){ctx.toast(g+' lists no items — nothing to move');return}G.push(q)}
  try{await savePlan(withMoves(clone(boardPlan()),H.i,G.map(q=>q.i)),`${ids.join(', ')} → into ${h}: in the packing plan. Open 3D packing to see whether it has room.`)}catch(e){ctx.toast(e.message)}}
async function undo(spec){
  const [h,gs]=spec.split(':'),guests=gs.split(',').map(Number),plan=clone(boardPlan());if(!plan)return;
  plan.moves=(plan.moves||[]).filter(m=>!(guests.includes(+m.from)&&+m.to===+h));
  try{await savePlan(plan,'Taken out of the packing plan.')}catch(e){ctx.toast(e.message)}}
/* 1C83 · an item's own size for the AI, when the list or 3D packing gives it (in mm, like a packer reads it) */
function aiSize(g){if(!g||typeof g!=='object'||!g.k||g.k==='unknown')return '';const mm=v=>Math.round((+v||0)*1000);
  if(g.k==='tube')return +g.d>0?` (Ø${mm(g.d)} × ${+g.l>0?mm(g.l):'?'} mm)`:'';
  if(g.k==='shell')return +g.d>0?` (Ø${mm(g.d)} × ${mm(g.l)} mm, hollow)`:'';
  if(g.k==='beam')return +g.h>0?` (${mm(g.h)} × ${mm(g.b)} × ${+g.l>0?mm(g.l):'?'} mm beam)`:'';
  if(g.k==='bulk')return +g.v>0?` (about ${(+g.v).toFixed(3)} m³ each, loose)`:'';
  return +g.a>0&&+g.b>0&&+g.c>0?` (${mm(g.a)} × ${mm(g.b)} × ${mm(g.c)} mm)`:''}
async function askAI(){
  const S=state(),x=ctx.list;if(S.aiBusy)return;
  if(!(await aiStatus())){S.aiErr='Claude is not connected, so there is no AI check. The steps on this page were worked out by the system and can be used as they are.';return draw()}
  const R=engine(x,boardPlan());
  const single=R.P.filter(q=>q.n===1&&!R.busy.has(q.i)).slice(0,160);
  const body={label:x.label,
    packages:single.map(q=>{const f=R.fill.get(q.i);return {id:q.id,type:q.p.ptype||'',sec:q.p.sec||q.p.cat||'',packer:q.p.pickup||'',dims:[q.d.L,q.d.W,q.d.H],kg:q.kg,
      fill:f?pc(f.f)+(f.how==='counted'?' counted':' estimate'):q.unit?'one machine':'not known',items:q.items.slice(0,6).map(it=>`${qt(it.per)} ${it.uom} ${it.desc}${aiSize(((q.p.items||[])[it.k]||{}).g)}`)}}),
    steps:R.steps.flatMap(s=>s.parts.map(p=>({guest:p.q.id,host:s.hostId,fill:`${pc(s.before)} + ${pc(p.fg.f)} = ${pc(s.after)}`,kg:`${n0(s.kgAfter)} kg${s.kgRef?' (same size carries '+n0(s.kgRef.kg)+')':''}`,how:s.how})))};
  // 1C82: how it loads into containers (placed one by one, 20' and 40' mixed), so the AI can say what frees a container
  try{const LP=window.BMLoadPlanPage;if(LP&&LP.quickC){const later=ctx.later instanceof Set?ctx.later:new Set(),a=LP.quickC(x,boardPlan(),later),g=R.steps.filter(st=>!S.skip.has(st.id)).flatMap(st=>st.guests),b=g.length?LP.quickC(x,boardPlan(),new Set([...later,...g])):null;
    if(a)body.load=`${a.types}${b&&b.n!==a.n?`; ${b.types} after the steps`:''}`}}catch(e){}
  S.aiBusy=true;S.aiErr='';draw();
  try{const r=await ctx.api('/combine-ai',{method:'POST',body});if(r.off||r.error&&!r.review)throw new Error(r.error||'The AI check is off');S.ai=r;
    ctx.toast(`AI checked ${r.review.length} step${r.review.length===1?'':'s'}${r.ideas.length?` and has ${r.ideas.length} idea${r.ideas.length>1?'s':''}`:''} — shown in 3D.`);S.showAI=true}
  catch(e){S.aiErr=e.message||'The AI check did not answer'}
  finally{S.aiBusy=false;draw();
    if(S.showAI){S.showAI=false;if(lastItems.length){c3phase='after';c3id=null;const fa=lastItems.find(t=>t.ai);if(fa)c3sel=fa.hostId;draw();const p=el.querySelector(fa?`[data-pkc-card="${CSS.escape(fa.hostId)}"]`:'.pkc-3d');if(p&&p.scrollIntoView)p.scrollIntoView({behavior:'smooth',block:'start'})}}}}
/* 1C79 · the sheet for the packer: the steps in the plan (to do) and the ones still to decide (to confirm), item line by item line,
   with the fill and the weight after, and boxes to tick — the packer's answer comes back on paper */
function printSheet(){
  const x=ctx.list,S=state(),plan=boardPlan(),R=engine(x,plan),open=R.steps.filter(s=>!S.skip.has(s.id));
  const lines=q=>q.items.map(it=>`${esc(it.desc)} — ${n0(it.per*q.n)} ${esc(it.uom||'')}`.trim()).join('<br>')||'(no item lines on the list)';
  const row=(no,guests,host,extra,tag)=>`<tr><td class="n">${no}</td><td><b>Put ${guests.map(g=>esc(g.id)).join(', ')} into ${esc(host.id)}</b> <span class="tag">${tag}</span>
    <div class="mv">${guests.map(g=>`<div><b>${esc(g.id)}</b> · ${esc(g.desc)} · ${dimTxt(g.d)}${g.kg?' · '+n0(g.kg)+' kg':''}<div class="it">${lines(g)}</div></div>`).join('')}</div>
    <div class="host">Into <b>${esc(host.id)}</b> · ${esc(host.desc)} · ${dimTxt(host.d)}${extra?' · '+extra:''}</div></td>
    <td class="box"><span>&#9744; Done</span><span>&#9744; Not possible — why:</span><i></i><i></i></td></tr>`;
  const done=R.applied.map((a,k)=>row(k+1,a.guests.map(i=>R.P[i]),R.P[a.host],'','in the plan'));
  const todo=open.map((s,k)=>row(R.applied.length+k+1,s.parts.map(p=>p.q),s.h,`now ${pc(s.before)} full → ${pc(s.after)} · ${n0(s.kgAfter)} kg${s.how==='counted'?'':' (estimate — check)'}`,'to confirm'));
  let cont='';try{const L=window.BMPackLoad;if(L){let T='40HC';try{const v=localStorage.getItem('bm.combine.ct');if(v&&L.TYPES[v])T=v}catch(_){}
    const a=L.plan(L.boxesOf(x,plan),T).containers.length,b=L.plan(L.boxesOf(x,plan,{without:new Set(open.flatMap(s=>s.guests))}),T).containers.length;
    cont=`<p class="cn">Containers (estimate, ${esc(L.TYPES[T].name)}): ${a} with the plan as it is${b!==a?`, ${b} after the steps to confirm`:''}.</p>`}}catch(_){}
  const when=new Date().toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const html=`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Packing steps — ${esc(x.label)}</title><style>
   @page{size:A4;margin:12mm}
   body{font:12.5px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0d1726;margin:24px}h1{font-size:19px;margin:0 0 2px}p{margin:2px 0 10px;color:#2a3a52}
   table{width:100%;border-collapse:collapse;margin-top:8px}td{border:1px solid #9aabb6;padding:9px 8px;vertical-align:top}td.n{width:24px;font-weight:800;font-size:15px}
   .tag{font-size:10px;text-transform:uppercase;letter-spacing:.05em;border:1px solid #9fb0c6;border-radius:99px;padding:0 6px;color:#2a3a52}
   .mv>div{margin:5px 0}.it{color:#2a3a52;padding-left:12px;border-left:2px solid #d6dee9;margin-top:2px}.host{margin-top:4px}
   td.box{width:190px}td.box span{display:block;margin-bottom:6px}td.box i{display:block;border-bottom:1px solid #9fb0c6;height:18px}
   .cn{font-weight:600}.sig{margin-top:26px;display:flex;gap:40px}.sig div{flex:1;border-top:1px solid #9fb0c6;padding-top:4px;color:#2a3a52}
   @media print{body{margin:10mm}tr{break-inside:avoid}}</style></head><body>
   <div class="bm-brand" style="display:flex;align-items:center;gap:5mm;margin:0 0 4mm;padding-bottom:2.5mm;border-bottom:.4mm solid #1d4e89"><img data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy" style="height:13mm;width:auto;display:block"><b style="font:700 9pt/1.2 Arial,sans-serif;letter-spacing:.12em;color:#0f2a4a">BOILERMECH · PACKING STEPS</b></div><h1>Packing steps — ${esc(x.label)}</h1><p>Packages that go together, item by item. Tick each one, or write why it cannot be done, and send the sheet back. Printed ${esc(when)}.</p>${cont}
   <table><tbody>${done.join('')}${todo.join('')}</tbody></table>
   <div class="sig"><div>Packed by</div><div>Checked by</div><div>Date</div></div></body></html>`;
  const w=window.open('','_blank');if(!w){ctx.toast('Allow pop-ups for this page to print the sheet');return}
  w.document.open();w.document.write(html);w.document.close();setTimeout(()=>{try{w.focus();w.print()}catch(_){}},350)}
/* 1D66 · before and after, in one small table */
function gainHtml(g,N0,tN,C0,tC){if(!tN)return '';
  const wait='<i class="la-spin sm" aria-hidden="true"></i>',cell=v=>!v?'—':v.pending?wait:`<b>${v.n}</b><small>${esc(v.types)}${v.left?` · ${v.left} left out`:''}</small>`;
  const less=(a,b)=>!a||!b||a.pending||b.pending?'':a.n>b.n?`<b class="good">${a.n-b.n} fewer</b>`:a.types!==b.types&&a.n===b.n?'another mix':'the same';
  const row=(t,a,b,d)=>`<tr><th scope="row">${t}</th><td>${a}</td><td>${b}</td><td>${d}</td></tr>`;
  return `<div class="pkc-gain"><table class="pk-table"><thead><tr><th></th><th>As it is</th><th>Packed better</th><th>Saves</th></tr></thead><tbody>
   ${row('Packages',`<b>${n0(N0)}</b>`,`<b>${n0(N0-tN)}</b>`,tN?`<b class="good">${n0(tN)} fewer</b>`:'the same')}
   ${row('Volume',`<b>${n1(C0)}</b> m³`,`<b>${n1(C0-tC)}</b> m³`,tC>.04?`<b class="good">${n1(tC)} m³</b>`:'the same')}
   ${g?row('Containers',cell(g.con.a),cell(g.con.b),less(g.con.a,g.con.b))+row('Lorries',cell(g.lor.a),cell(g.lor.b),less(g.lor.a,g.lor.b)):''}</tbody></table>
   ${tN?'<p><button type="button" class="pkc-link" data-pkc-go="advice" data-pkc-after>See the containers after combining</button> <button type="button" class="pkc-link" data-pkc-go="load" data-pkc-after>See the lorries after combining</button></p>':''}</div>`}
/* 1C82: what is ticked in the 3D goes into the plan — the steps, then the AI ideas that check out */
async function addTicked(){const S=state();S.off=S.off||new Set();const on=lastItems.filter(t=>!S.off.has(t.id));if(!on.length)return;
  const st=on.filter(t=>!t.ai&&!t.laid).map(t=>t.id),ai=on.filter(t=>t.ai||t.laid);   // a step proven by layout goes in like an idea
  if(st.length)await apply(st);
  for(const t of ai)await applyIdea(t.guestIds.join(',')+'>'+t.hostId)}
function onTick(e){const t=e.target;if(!t||!t.dataset||t.dataset.pkcTick==null)return;const S=state();S.off=S.off||new Set();if(t.checked)S.off.delete(t.dataset.pkcTick);else S.off.add(t.dataset.pkcTick);draw()}
function onClick(e){
  const li=e.target.closest('.pkc-step,.pkc-idea');
  if(li&&!e.target.closest('button,summary,a,details')){const S=state();if(S.c3!==li.dataset.pkcStep){S.c3=li.dataset.pkcStep;draw();const p=el.querySelector('.pkc-3d');if(p&&p.scrollIntoView)p.scrollIntoView({behavior:'smooth',block:'nearest'})}return}
  {const pv=e.target.closest('[data-pkc-pv]');if(pv&&!pv.classList.contains('live')){c3sel=pv.dataset.pkcPv;c3id=null;return draw()}}   // a picture: the live 3D moves there
  const t=e.target.closest('button,summary');if(!t||!el.contains(t))return;const S=state(),d=t.dataset;
  if(d.pkcTickall!==undefined){state().off=new Set();return draw()}
  if(d.pkcTicknone!==undefined){state().off=new Set(lastItems.map(t=>t.id));return draw()}
  if(d.pkcAddticked!==undefined){addTicked();return}
  if(d.pkcShow){S.c3=d.pkcShow;draw();const p=el.querySelector('.pkc-3d');if(p&&p.scrollIntoView)p.scrollIntoView({behavior:'smooth',block:'nearest'});return}
  if(d.pkcPh){c3phase=d.pkcPh;c3id=null;return draw()}
  if(d.pkcApply){apply([d.pkcApply]);return}
  if(d.pkcPrint!==undefined){printSheet();return}
  if(d.pkcAll!==undefined){const R=engine(ctx.list,boardPlan());apply(R.steps.filter(s=>!S.skip.has(s.id)).map(s=>s.id));return}
  if(d.pkcSkip){S.skip.add(d.pkcSkip);saveSkip(S);ctx.toast('Left out — it is under "Left as they are"');return draw()}
  if(d.pkcUnskip){S.skip.delete(d.pkcUnskip);saveSkip(S);return draw()}
  if(d.pkcUndo){undo(d.pkcUndo);return}
  if(d.pkcIdea){applyIdea(d.pkcIdea);return}
  if(d.pkc3d){if(ctx.open3d)ctx.open3d(d.pkc3d);return}
  if(d.pkcAi!==undefined){askAI();return}
  if(d.pkcGo){if(d.pkcAfter!==undefined)try{localStorage.setItem('bm.lp.view','after')}catch(_){}if(ctx.goTab)ctx.goTab(d.pkcGo);return}
  if(t.tagName==='SUMMARY'&&t.parentElement.classList.contains('pkc-rest')){S.showAlone=!t.parentElement.open}}
/* 1C80 · the Containers page: the estimate on its own (how the draft loads, as it is and after combining), without
   what ships later (ctx.later: a Set of package places held back) */
let lel=null,lctx=null;
function drawLoad(){if(!lel||!lctx||!lctx.list)return;const keep=ctx;ctx=lctx;
  try{const x=lctx.list,S=state(),plan=boardPlan(),R=engine(x,plan),open=R.steps.filter(s=>!S.skip.has(s.id));
    lel.innerHTML=`<div class="pkc pkc-loadpage">${loadHtml(x,plan,R,open,S,{later:lctx.later})||'<section class="pk-card"><p class="pk-muted">The container estimate could not load — reload the page.</p></section>'}</div>`}
  finally{ctx=keep}}
function renderLoad(host,c){lel=host;lctx=c;
  if(!host._pkl){host._pkl=true;host.addEventListener('click',e=>{const t=e.target.closest('button');if(!t||!lel||!lel.contains(t))return;const d=t.dataset;
    const keep=ctx;ctx=lctx;let S;try{S=state()}finally{ctx=keep}
    if(d.pklType){try{localStorage.setItem(CT_KEY,d.pklType)}catch(_){}drawLoad();if(lctx.changed)lctx.changed();return}
    if(d.pklView){S.loadView=d.pklView;return drawLoad()}
    if(d.pklAll!==undefined){S.loadAll=!S.loadAll;return drawLoad()}
    if(d.pklGo){if(lctx.goTab)lctx.goTab(d.pklGo);return}})}
  drawLoad()}
/* 1C82 · a step in 3D (packing_combine3d.js): the receiving package with what it holds and what goes in, before → after.
   One viewer for the page; it keeps its element across redraws. */
let c3=null,c3el=null,c3id=null,c3phase='after';
/* 1C82 · one card per receiving package, like the lorries on the Load plan: on the left what goes into it, how full and
   how heavy it gets, the steps ticked one by one; on the right that package in 3D with its items in their own shapes.
   One live viewer (turn it, labels) sits in the card you click; the other cards show a picture drawn by a second viewer. */
let c3s=null,c3sel='';const SNAP=new Map();
function groupsOf(items){const S=state();S.off=S.off||new Set();const G=new Map();
  for(const t of items){let g=G.get(t.hostId);if(!g){g={hostId:t.hostId,h:t.h,steps:[]};G.set(t.hostId,g)}g.steps.push(t)}
  const ids=new Set(items.filter(t=>!S.off.has(t.id)).map(t=>t.id));
  for(const g of G.values()){const on=g.steps.filter(t=>ids.has(t.id));g.on=on;
    // the ticked steps of this package as one: from the package as it is when a step it follows is not ticked
    const base=on.length?Math.min(...on.map(t=>t.on&&!ids.has(t.on)?t.alone:t.before)):(g.steps[0].before);
    const parts=on.flatMap(t=>t.parts);g.before=base;g.after=base+parts.reduce((a,x)=>a+x.fg.f,0);
    const kg0=on.length?Math.min(...on.map(t=>t.kgAfter-t.parts.reduce((a,x)=>a+x.q.kg,0))):g.h.kg;g.kgAfter=kg0+parts.reduce((a,x)=>a+x.q.kg,0);
    const kr=g.steps.find(t=>t.kgRef)?.kgRef;g.kgMax=kr?kr.kg*1.05:Math.min(2500,1400*vol(g.h.d));
    g.save=parts.reduce((a,x)=>a+vol(x.q.d),0);g.draw=on.length?[Object.assign({},on[0],{id:'g:'+g.hostId,parts,guestIds:on.flatMap(t=>t.guestIds),before:base,after:g.after,tag:on.some(t=>t.ai)?'AI':''})]:[Object.assign({},g.steps[0],{id:'g:'+g.hostId,parts:[],guestIds:[],after:base,tag:''})];
    g.key=g.hostId+'|'+on.map(t=>t.id).join(',')}
  return [...G.values()]}
function c3Html(items,A,edit,aiNo){const S=state();S.off=S.off||new Set();const on=items.filter(t=>!S.off.has(t.id)),nS=items.filter(t=>!t.ai).length;
  const verdict=t=>{if(!A||t.ai)return '';const ids=t.guestIds.map(g=>g+'>'+t.hostId),rs=(A.review||[]).filter(r=>ids.includes(r.step));if(!rs.length)return '';
    const w=rs.find(r=>r.verdict==='skip')||rs.find(r=>r.verdict==='check')||rs[0];return `<em class="pkc-v ${w.verdict}" title="${esc(rs.map(r=>r.why).join(' '))}">${{do:'AI: do it',check:'AI: check',skip:'AI: skip'}[w.verdict]}</em>`};
  const G=groupsOf(items);if(!G.some(g=>g.hostId===c3sel))c3sel=(G.find(g=>g.on.length)||G[0]||{}).hostId||'';
  const bar=(cls,v,lab,txt)=>`<div class="pkc-bar ${cls}"><i><b style="width:${Math.max(0,Math.min(100,v*100)).toFixed(1)}%"></b></i><span>${lab}</span><em>${txt}</em></div>`;
  const card=(g,k)=>{const d=g.h.d,full=Math.min(1,g.after),kgp=g.kgMax?g.kgAfter/g.kgMax:0;
    return `<article class="pkc-pc${g.on.length?'':' off'}${g.hostId===c3sel?' sel':''}" data-pkc-card="${esc(g.hostId)}">
     <div class="pkc-pci"><h3><span class="no">${k+1}</span>${esc(g.hostId)}<small>${esc((g.h.type||'package').toLowerCase())} · ${n2(d.L)} × ${n2(d.W)} × ${n2(d.H)} m</small></h3>
      <p class="pkc-pcs">${g.on.length?`takes <b>${g.on.flatMap(t=>t.guestIds).map(esc).join(', ')}</b> · −${g.on.reduce((a,t)=>a+t.parts.length,0)} package${g.on.reduce((a,t)=>a+t.parts.length,0)>1?'s':''} · −${n2(g.save)} m³`:'nothing ticked — as it is'}</p>
      ${bar('room',full,'room',`${pc(g.before)} → ${pc(full)}`)}${bar('kg'+(kgp>.95?' hi':''),kgp,'weight',`${n0(g.kgAfter)} kg · ${pc(kgp)}`)}
      <ul class="pkc-ticks">${g.steps.map(t=>{const i=items.indexOf(t);return `<li class="${t.ai?'ai':''}${S.off.has(t.id)?' off':''}"><label><input type="checkbox" data-pkc-tick="${esc(t.id)}"${S.off.has(t.id)?'':' checked'}><span class="n">${t.ai?'AI '+(i-nS+1):i+1}</span><b>${t.guestIds.map(esc).join(', ')}</b><span class="f">+${pc(t.after-t.before)}${t.on?` · after step ${items.findIndex(x=>x.id===t.on)+1}`:''}</span>${verdict(t)}${t.ai&&t.check?`<em class="pkc-v check" title="${esc(t.why)}">confirm: ${esc(t.check)}</em>`:''}</label></li>`}).join('')}</ul></div>
     <div class="pkc-pv" data-pkc-pv="${esc(g.hostId)}" title="Click to turn it">${SNAP.get(g.key+'|'+c3phase+'|'+themeNow())?`<img alt="${esc(g.hostId)} in 3D" src="${SNAP.get(g.key+'|'+c3phase+'|'+themeNow())}">`:'<span class="pkc-pvwait">Drawing…</span>'}</div></article>`};
  return `<section class="pk-card pkc-3d"><div class="pkc-3dhead"><div><h3>Package by package</h3><p>Each receiving package with what goes into it, its items in their own shapes. Tick a step to take it in or out; click a picture to turn it.</p></div>
    <span class="pkl-seg" role="group" aria-label="Before or after"><button type="button" data-pkc-ph="before" aria-pressed="${c3phase==='before'}">Before</button><button type="button" data-pkc-ph="after" aria-pressed="${c3phase==='after'}">After</button></span></div>
   <div class="pkc-pcs-list">${G.map(card).join('')}</div>
   <div class="pkc-3dacts"><button type="button" class="pkc-link" data-pkc-tickall>Tick all</button><button type="button" class="pkc-link" data-pkc-ticknone>None</button>${aiNo&&aiNo.length?`<span class="pkc-aino">AI ideas that do not check out: ${aiNo.map(t=>`<b>${esc(t.d.label||t.d.guest)} → ${esc(t.d.host)}</b> (${esc(t.why)})`).join(' · ')}</span>`:''}<span class="sp"></span>
    ${edit?`<button type="button" class="pk-btn pk-primary" data-pkc-addticked ${on.length?'':'disabled'}>Add the ${on.length} ticked to the plan</button>`:''}</div></section>`}
const themeNow=()=>document.documentElement.dataset.theme==='dark'?'dark':'light';
let snapJob=0;
function mount3d(items){if(!el)return;const G=groupsOf(items),theme=themeNow();
  // the live viewer, in the chosen card
  const g=G.find(x=>x.hostId===c3sel),slot=g&&el.querySelector(`[data-pkc-pv="${CSS.escape(g.hostId)}"]`);
  if(!c3el){c3el=document.createElement('div');c3el.className='pkc-3dhost'}
  if(slot){slot.innerHTML='';slot.append(c3el);slot.classList.add('live')}
  if(!c3&&window.BMCombine3D){try{c3=window.BMCombine3D.create(c3el,{theme})}catch(e){c3=null}}
  if(!c3){c3el.innerHTML='<p class="pk-muted" style="padding:20px">3D is not available in this browser.</p>';markChecks();return}
  c3.active(true);
  if(g){const key=g.key+'|'+c3phase;if(c3id!==key){c3id=key;c3.show(g.draw,c3phase)}}
  markChecks();
  // the pictures for the other cards, a few at a time so the page stays quick
  const job=++snapJob,todo=G.filter(x=>x!==g&&!SNAP.has(x.key+'|'+c3phase+'|'+theme));if(!todo.length)return;
  if(!c3s&&window.BMCombine3D){const h=document.createElement('div');h.className='pkc-snaphost';h.setAttribute('aria-hidden','true');(el.querySelector('.pkc')||el).append(h);
    try{c3s=window.BMCombine3D.create(h,{theme,preserve:true,dpr:1.5})}catch(e){c3s=null}}
  if(!c3s)return;
  if(!document.body.contains(c3s.engine.canvas)){const h=c3s.engine.canvas.closest('.pkc-snaphost');if(h)(el.querySelector('.pkc')||el).append(h)}
  // the pictures at the size of the cards' 3D panes
  {const pv=el.querySelector('.pkc-pv:not(.live)')||el.querySelector('.pkc-pv'),hs=c3s.engine.canvas.closest('.pkc-snaphost');if(pv&&hs){const r=pv.getBoundingClientRect();if(r.width>50){hs.style.width=Math.round(r.width)+'px';hs.style.height=Math.round(r.height)+'px'}}}
  const step=()=>{if(job!==snapJob||!todo.length)return;const x=todo.shift(),k=x.key+'|'+c3phase+'|'+theme;
    try{c3s.theme(theme)}catch(_){}const url=c3s.snapshot(x.draw,c3phase);if(url){SNAP.set(k,url);if(SNAP.size>160)SNAP.delete(SNAP.keys().next().value)}
    const pv=el.querySelector(`[data-pkc-pv="${CSS.escape(x.hostId)}"]`);if(pv&&!pv.classList.contains('live')&&url)pv.innerHTML=`<img alt="${esc(x.hostId)} in 3D" src="${url}">`;
    if(todo.length)setTimeout(step,30)};
  setTimeout(step,60)}
/* a step proven by laying the items out: every item of the receiving package and of the guests placed in it at its real
   size (nothing left over, every item with a size), the weight within what a package of that size carries */
function laidOut(h,gs,R,open){const t={h,parts:gs.map(q=>({q,fg:{f:0}}))};
  // every item of both with a size and a count — otherwise nothing is proven
  const ok=q=>{const n=Math.max(1,+(q&&q.n)||1),its=(Array.isArray(q&&q.p&&q.p.items)?q.p.items:[]).filter(it=>it&&typeof it==='object');
    return its.length>0&&its.every(it=>it.g&&it.g.k&&it.g.k!=='unknown'&&((it.each!=null?+it.each:(+it.qty||0)/n)>0))};
  if(!ok(h)||!gs.every(ok))return {ok:false,why:'some of the items have no size or count to lay out'};
  const fc=fitCheck(t);
  if(!fc)return {ok:false,why:''};if(fc.unknown)return {ok:false,why:'some of the items have no size to lay out'};
  if(fc.over>0)return {ok:false,why:`laid in item by item, ${fc.over} piece${fc.over>1?'s':''} do not fit`};
  const kg=h.kg+gs.reduce((a,q)=>a+q.kg,0),kr=R.kgRefOf(h.d,h.sec,[h.i,...gs.map(q=>q.i)]),kgMax=kr?kr.kg*1.05:Math.min(2500,1400*vol(h.d));
  if(kg>kgMax)return {ok:false,why:`${n0(kg)} kg — more than ${h.id}'s size carries`};
  if(fc.fill==null||fc.fill0==null||!(fc.fill>fc.fill0+.005))return {ok:false,why:'how full it would be cannot be laid out'};
  const f0=fc.fill0,f1=fc.fill;
  const parts=gs.map(q=>({q,fg:{f:Math.max(.01,(f1-f0)/gs.length),how:'laid out'}}));
  return {ok:true,step:{host:h.i,hostId:h.id,guests:gs.map(q=>q.i),guestIds:gs.map(q=>q.id),h,before:f0,alone:f0,parts,after:f1,kgAfter:kg,kgRef:kr||null,how:'laid out',
    save:gs.reduce((a,q)=>a+vol(q.d),0),pkgs:gs.length,laid:true}}}
/* what the 3D found when it laid the items in: a step whose items do not all fit is marked on its row */
/* item by item, before anything is drawn: the receiving package's own items and the guests' laid out together by the fit
   engine (packing_fit.js) at their real size — a step where pieces are left over does not really fit */
function fitCheck(t){const F=window.BMPackFit;if(!F||!t||!t.h)return null;
  const its=q=>{const n=Math.max(1,+(q&&q.n)||1);return (Array.isArray(q&&q.p&&q.p.items)?q.p.items:[]).filter(it=>it&&typeof it==='object')
    .map(it=>({g:F.shapeOf?F.shapeOf(it.g||{k:'unknown'},it.desc):it.g||{k:'unknown'},n:it.each!=null?+it.each:it.qty!=null?(+it.qty)/n:0}))};
  const lines=its(t.h).concat(...t.parts.map(x=>its(x.q))).map((l,k)=>({line:k,g:l.g,n:isFinite(l.n)&&l.n>0?l.n:0}));
  if(!lines.some(l=>l.g&&l.g.k!=='unknown'))return null;
  try{const d=t.h.d,box={L:d.L,W:d.W,H:d.H},lay=F.layout(box,lines);let f0=null;
    if(lay.fill!=null){const own=its(t.h).length;try{const l0=F.layout(box,lines.slice(0,own));f0=l0.fill}catch(_){}}
    return {over:(lay.unplaced||[]).reduce((a,u)=>a+(+u.n||0),0),unknown:(lay.unknown||[]).length,tight:!!lay.tight,fill:lay.fill,fill0:f0}}catch(e){return null}}
function markChecks(){if(!el)return;for(const t of lastItems||[]){const li=el.querySelector(`.pkc-ticks [data-pkc-tick="${CSS.escape(t.id)}"]`);const row=li&&li.closest('li');if(!row)continue;
  if(!t._fit)t._fit=fitCheck(t)||{none:true};const ck=t._fit,bad=!ck.none&&ck.over>0&&!ck.tight;
  row.classList.toggle('bad',bad);let n=row.querySelector('.pkc-fitck');if(!n){n=document.createElement('em');row.querySelector('label').append(n)}
  n.textContent=ck.none?'sizes of the items not known':bad?`${ck.over} piece${ck.over>1?'s':''} do not fit`:ck.unknown?'fits (some items without a size)':'fits item by item';n.className='pkc-fitck '+(ck.none?'':bad?'bad':'ok')}}
function render(host,c){
  ctx=c;if(!c||!c.list){host.innerHTML='';return}
  if(el!==host){el=host;el.addEventListener('click',onClick);el.addEventListener('change',onTick)}
  draw();aiStatus()}
function active(on){if(c3)try{c3.active(!!on)}catch(_){}}

window.BMPackCombine={find,render,renderLoad,active,_test:{printSheet,ikey,engine,prep,same,fitsIn,mix,laidOut,fitCheck}};
})();
