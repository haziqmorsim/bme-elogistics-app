/* BoilerMech 1C59 — Load planner: a lorry in 3D and how the packages of a packing list (or typed by hand) sit on it.
   BMLorryStudio.open({title, subtitle, vehicle:{type, feet, tonnes, fenceFt, text, plate, haulier}, doNo, load, onSave})
     · the vehicle: any of the app's vehicle types, its length and tonnes — or one of the presets;
     · the cargo: a saved packing list (only the packages of one DO, when the delivery has one) plus packages typed here;
     · the figures: space and floor used, weight against the payload, the load's centre, what does not fit;
     · onSave({listId, doNo, packages, vehicle}) keeps the choice with the delivery.
   Needs bm3d.js, bm_lorry.js and lorry_3d.js (loaded by the page that opens it). Everything on screen is English. */
(function(root){
'use strict';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PALETTE=['#8b7cf6','#f5a04a','#3cc49a','#5aa0f6','#f2709a','#c7d84f','#2ec8dc','#f7c948','#a98dfb','#ff8a65'];
const TYPES=['Open lorry','High fence lorry','Box van','Curtain sider','Refrigerated truck','Tipper','Van','Lorry crane (HIAB)','Flatbed / trailer','Extendable trailer','Low loader','Prime mover + trailer','Container','Other'];
const PRESETS=[
 {name:'1T van',v:{type:'Van',tonnes:1,feet:9}},
 {name:'3T box van',v:{type:'Box van',tonnes:3,feet:14}},
 {name:'5T open lorry',v:{type:'Open lorry',tonnes:5,feet:17}},
 {name:'5T reefer',v:{type:'Refrigerated truck',tonnes:5,feet:17}},
 {name:'10T 24ft lorry',v:{type:'Open lorry',tonnes:10,feet:24}},
 {name:'10T high fence',v:{type:'High fence lorry',tonnes:10,feet:24,fenceFt:6}},
 {name:'10T curtain sider',v:{type:'Curtain sider',tonnes:10,feet:24}},
 {name:'10T HIAB',v:{type:'Lorry crane (HIAB)',tonnes:10,feet:24}},
 {name:'20T tipper',v:{type:'Tipper',tonnes:20,feet:22}},
 {name:'20T 33ft lorry',v:{type:'Open lorry',tonnes:20,feet:33}},
 {name:'40ft trailer',v:{type:'Flatbed / trailer',tonnes:25,feet:40}},
 {name:'Extendable trailer',v:{type:'Extendable trailer',tonnes:30,feet:45}},
 {name:'35T low loader',v:{type:'Low loader',tonnes:35,feet:30}},
 {name:'20ft container',v:{type:'Container',feet:20}},
 {name:'40ft container',v:{type:'Container',feet:40}}];
const I={
 edit:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 copy:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>',
 cube:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
 play:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4"/></svg>',
 warn:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/></svg>',
 ok:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
 cam:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l1.6-2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.5" r="3.2"/></svg>',
 plus:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>'};

/* a small side view of each kind of vehicle, for the preset chips */
function thumb(body){
 const w='<circle cx="15" cy="27" r="3.6"/><circle cx="%A" cy="27" r="3.6"/>';
 const cab='<path d="M4 25V15.5l3.5-4.5H13v14z" class="t-cab"/><path d="M6 15.5l2.5-3H11v3z" class="t-win"/>';
 const art='<path d="M3 25V15l3-4h6v14z" class="t-cab"/><path d="M5 15l2-2.6h3V15z" class="t-win"/>';
 const s={
  open:cab+'<rect x="14" y="19" width="40" height="6" class="t-body"/>'+w.replace('%A','44'),
  fence:cab+'<rect x="14" y="12" width="40" height="13" class="t-fence"/><path d="M14 16h40M14 20h40M22 12v13M30 12v13M38 12v13M46 12v13" class="t-line"/>'+w.replace('%A','44'),
  box:cab+'<rect x="14" y="9" width="40" height="16" rx="1" class="t-body"/>'+w.replace('%A','44'),
  hiab:cab+'<path d="M15 25v-12h3l6-4 2 2-6 4v10z" class="t-crane"/><rect x="20" y="19" width="34" height="6" class="t-body"/>'+w.replace('%A','46'),
  flat:art+'<rect x="13" y="20" width="46" height="3" class="t-body"/><circle cx="10" cy="27" r="3.4"/><circle cx="49" cy="27" r="3.4"/><circle cx="56" cy="27" r="3.4"/>',
  low:art+'<path d="M13 18h8v4h38v3H13z" class="t-body"/><circle cx="10" cy="27" r="3.4"/><circle cx="48" cy="27.6" r="2.8"/><circle cx="54" cy="27.6" r="2.8"/>',
  curtain:cab+'<rect x="14" y="9" width="40" height="16" rx="1" class="t-curtain"/><path d="M19 10v14M24 10v14M29 10v14M34 10v14M39 10v14M44 10v14M49 10v14" class="t-line"/>'+w.replace('%A','44'),
  reefer:cab+'<rect x="14" y="9" width="40" height="16" rx="1" class="t-body"/><rect x="11" y="9" width="4" height="7" class="t-unit"/>'+w.replace('%A','44'),
  tipper:cab+'<path d="M14 15h40l-2 10H14z" class="t-tip"/>'+w.replace('%A','44'),
  van:'<path d="M6 25V14c0-2 1-4 4-5l6-1h24v17z" class="t-body"/><path d="M10 14l2-4h4v4z" class="t-win"/><circle cx="13" cy="27" r="3.4"/><circle cx="34" cy="27" r="3.4"/>',
  container:art+'<rect x="14" y="8" width="45" height="13" rx="1" class="t-ctn"/><path d="M20 8v13M26 8v13M32 8v13M38 8v13M44 8v13M50 8v13" class="t-line"/><circle cx="10" cy="27" r="3.4"/><circle cx="49" cy="27" r="3.4"/><circle cx="56" cy="27" r="3.4"/>'};
 return `<svg viewBox="0 0 62 32" class="lzs-thumb" aria-hidden="true">${s[body]||s.open}</svg>`}
const bodyOf=v=>root.BMLoadPlan?root.BMLoadPlan.vehicle(v).body:'open';

function ring(p){const r=34,c=2*Math.PI*r,k=Math.max(0,Math.min(1,p||0));
 return `<svg viewBox="0 0 84 84" class="lzs-ring" aria-hidden="true"><circle cx="42" cy="42" r="${r}" class="lzs-ring-bg"/><circle cx="42" cy="42" r="${r}" class="lzs-ring-fg" stroke-dasharray="${(c*k).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 42 42)"/></svg>`}

let S=null;
function open(o){
 o=o||{};close();
 const P=root.BMLoadPlan;if(!P){alert('The 3D planner could not load');return}
 const theme=document.documentElement.dataset.theme==='dark'?'dark':'light';
 const el=document.createElement('div');el.className='lzs'+(theme==='dark'?' lzs-dark':'');el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label','Load planner');
 S={el,o,veh:Object.assign({type:'Open lorry'},o.vehicle||{}),lists:[],listId:(o.load&&o.load.listId)||'',doNo:(o.load&&o.load.doNo!=null?o.load.doNo:o.doNo)||'',
  listPk:[],manual:((o.load&&o.load.packages)||[]).slice(0,60),sel:null,plan:null,V:null,viewer:null,mode:'outside',dirty:false};
 if(S.veh.text&&!(o.vehicle||{}).type)S.veh.type='';
 if(S.veh.type==='Other')S.veh.type='';
 el.innerHTML=`<div class="lzs-shell">
  <header class="lzs-head"><span class="lzs-mark" aria-hidden="true">${I.cube}</span><div class="lzs-title"><span class="lzs-eyebrow">Load planner</span><h2>${esc(o.title||'Lorry and load')}</h2>${o.subtitle?`<p>${esc(o.subtitle)}</p>`:''}</div>
   <div class="lzs-head-act">${o.onSave?`<button type="button" class="lzs-btn lzs-primary" data-a="save">${I.ok}<span>Save with delivery</span></button>`:''}<button type="button" class="lzs-icon" data-a="close" aria-label="Close" title="Close (Esc)">${I.x}</button></div></header>
  <div class="lzs-main">
   <div class="lzs-stage"><div class="lzs-canvas" id="lzsCanvas"></div>
    <div class="lzs-tag" id="lzsVeh"></div>
    <div class="lzs-hint" id="lzsHint">Drag to turn · scroll to zoom · click the lorry to look inside</div>
    <div class="lzs-warns" id="lzsWarn"></div>
    <nav class="lzs-views" aria-label="Views">
     <div class="lzs-seg"><button type="button" data-v="outside" class="on">Outside</button><button type="button" data-v="load">Inside</button></div>
     <div class="lzs-seg lzs-seg-plain"><button type="button" data-v="side" title="Side view">Side</button><button type="button" data-v="top" title="From above">Top</button><button type="button" data-v="back" title="From the back">Back</button></div>
     <div class="lzs-seg lzs-seg-plain"><button type="button" data-v="replay" title="Load the packages again">${I.play}<span class="lzs-hide-sm">Replay</span></button><button type="button" data-v="photo" title="Save a picture" aria-label="Save a picture">${I.cam}</button></div></nav>
   </div>
   <aside class="lzs-side">
    <section class="lzs-sum" id="lzsKpi" aria-label="Load figures"></section>
    <section><div class="lzs-sec-head"><h3>Vehicle</h3><span class="lzs-muted" id="lzsVehDims"></span></div>
     <div class="lzs-presets" id="lzsPresets" role="list">${PRESETS.map((p,i)=>`<button type="button" class="lzs-preset" role="listitem" data-p="${i}" title="${esc(p.name)}">${thumb(bodyOf(p.v))}<span>${esc(p.name)}</span></button>`).join('')}</div>
     <div class="lzs-grid">
      <label class="lzs-f lzs-wide"><span>Type</span><select id="lzsType"><option value="">From the text</option>${TYPES.map(t=>`<option>${t}</option>`).join('')}</select></label>
      <label class="lzs-f"><span>Length (ft)</span><input id="lzsFeet" inputmode="decimal"></label>
      <label class="lzs-f"><span>Tonnes</span><input id="lzsTonnes" inputmode="decimal"></label>
      <label class="lzs-f" id="lzsFenceF"><span>Fence (ft)</span><input id="lzsFence" inputmode="decimal" placeholder="6"></label>
     </div></section>
    <section><div class="lzs-sec-head"><h3>Cargo</h3><span class="lzs-muted" id="lzsCargoN"></span></div>
     <div class="lzs-grid"><label class="lzs-f lzs-wide"><span>Packing list</span><select id="lzsList"><option value="">None — packages typed below</option></select></label>
      <label class="lzs-f lzs-wide" id="lzsDoF"><span>DO</span><select id="lzsDo"><option value="">All packages of the list</option></select></label></div>
     <details class="lzs-add"${S.manual.length?' open':''}><summary>${I.plus}<span>Add a package by hand</span></summary><div class="lzs-typed" id="lzsTyped"></div>
      <div class="lzs-grid lzs-grid6"><label class="lzs-f lzs-wide"><span>Name</span><input id="lzsAId" placeholder="e.g. Crate 1"></label>
       <label class="lzs-f"><span>L (m)</span><input id="lzsAL" inputmode="decimal"></label><label class="lzs-f"><span>W (m)</span><input id="lzsAW" inputmode="decimal"></label>
       <label class="lzs-f"><span>H (m)</span><input id="lzsAH" inputmode="decimal"></label><label class="lzs-f"><span>kg each</span><input id="lzsAK" inputmode="decimal"></label>
       <label class="lzs-f"><span>How many</span><input id="lzsAN" inputmode="numeric" value="1"></label></div>
      <div class="lzs-add-act"><button type="button" class="lzs-btn lzs-add-btn" data-a="add">${I.plus}Add to the lorry</button><button type="button" class="lzs-btn" data-a="cancel-edit" hidden>Cancel</button></div></details>
     <div class="lzs-list" id="lzsPk"></div></section>
   </aside></div></div>`;
 document.body.append(el);document.body.classList.add('lzs-open');
 S.prevFocus=document.activeElement;
 const host=el.querySelector('#lzsCanvas');
 S.viewer=root.BMLorry3D&&root.BMLorry3D.create(host,{theme,onPick:k=>{S.sel=k;paintList();scrollToSel()},onMode:m=>{S.mode=m;paintViews()}});
 if(!S.viewer)host.innerHTML='<p class="lzs-nogl">3D needs WebGL, which this browser has turned off. The figures on the right still work.</p>';
 S.edit=null;fillVehicle();bind();recompute(true);paintTyped();loadLists();
 setTimeout(()=>{el.classList.add('on');el.querySelector('[data-a="close"]').focus()},20);
 setTimeout(()=>{const h=el.querySelector('#lzsHint');if(h)h.classList.add('gone')},6000);
}
function fillVehicle(){const v=S.veh,$=id=>S.el.querySelector(id);
 $('#lzsType').value=TYPES.includes(v.type)?v.type:'';$('#lzsFeet').value=v.feet||'';$('#lzsTonnes').value=v.tonnes||'';$('#lzsFence').value=v.fenceFt||'';
 $('#lzsFenceF').hidden=(v.type||'')!=='High fence lorry'}
function readVehicle(){const $=id=>S.el.querySelector(id);
 S.veh=Object.assign({},S.veh,{type:$('#lzsType').value,feet:$('#lzsFeet').value,tonnes:$('#lzsTonnes').value,fenceFt:$('#lzsFence').value});$('#lzsFenceF').hidden=S.veh.type!=='High fence lorry'}

function packages(){
 const fromList=S.listPk.filter(p=>!S.doNo||String(p.doNo||'').trim()===S.doNo).map(p=>Object.assign({},p,{group:S.doNo?(p.cat||p.desc||''):(p.doNo||p.cat||'')}));
 return fromList.concat(S.manual.map(p=>Object.assign({group:'Typed · '+(p.id||'')},p)))}
function recompute(first){
 const P=root.BMLoadPlan;S.V=P.vehicle(S.veh);S.plan=P.plan(S.V,packages());
 if(S.viewer){if(first)S.viewer.show({vehicle:S.V,plan:S.plan});else S.viewer.update({vehicle:S.V,plan:S.plan})}
 paintVeh();paintKpi();paintList();paintPresets()}
function paintVeh(){const V=S.V,v=S.veh;
 S.el.querySelector('#lzsVeh').innerHTML=`${thumb(V.body)}<div><b>${esc(V.label)}</b><span>${esc([v.plate,v.haulier].filter(Boolean).join(' · ')||('Deck '+V.deckL.toFixed(2)+' × '+V.deckW.toFixed(2)+' m'))}</span></div>`;
 S.el.querySelector('#lzsVehDims').textContent=`Deck ${V.deckL.toFixed(2)} × ${V.deckW.toFixed(2)} m · ${V.closed?'inside':'load up to'} ${V.maxH.toFixed(2)} m`}
function bar(p,cls){return `<span class="lzs-bar ${cls||''}"><i style="width:${Math.round(Math.min(1,p)*100)}%"></i></span>`}
function paintKpi(){const p=S.plan,V=S.V,F=root.BMLoadPlan.fmtKg;
 const cn=S.el.querySelector('#lzsCargoN');if(cn)cn.textContent=p.total?`${p.total} package${p.total===1?'':'s'} · ${F(p.allKg)}`:'';
 const over=p.kg>V.payloadKg;
 S.el.querySelector('#lzsKpi').innerHTML=`<div class="lzs-kpi-top">${ring(p.spacePct)}<div class="lzs-kpi-big"><b>${Math.round(p.spacePct*100)}%</b><span>of the space used</span></div></div>
  <div class="lzs-kpi-row"><span>Weight</span><b class="${over?'bad':''}">${esc(F(p.kg))} <em>/ ${esc(F(V.payloadKg))}</em></b>${bar(p.weightPct,over?'bad':'')}</div>
  <div class="lzs-kpi-row"><span>Floor</span><b>${Math.round(p.floorPct*100)}%</b>${bar(p.floorPct)}</div>
  <div class="lzs-kpi-grid"><div><span>Packages</span><b>${p.count}<em>/${p.total}</em></b></div><div><span>Free length</span><b>${p.freeL.toFixed(1)} m</b></div>
  <div><span>Load centre</span><b>${p.cog==null?'—':p.cog.toFixed(1)+' m'}</b></div><div><span>Top of load</span><b>${p.count?(V.deckY+p.top).toFixed(2)+' m':'—'}</b></div></div>`;
 S.el.querySelector('#lzsWarn').innerHTML=p.warn.map(w=>`<span class="lzs-chip lzs-chip-${w.level}">${I.warn}${esc(w.text)}</span>`).join('')+
  (!p.warn.length&&p.count?`<span class="lzs-chip lzs-chip-ok">${I.ok}Everything fits</span>`:'')}
function paintPresets(){const v=S.veh;S.el.querySelectorAll('.lzs-preset').forEach(b=>{const p=PRESETS[+b.dataset.p].v;
 b.classList.toggle('on',p.type===v.type&&Number(p.feet||0)===Number(v.feet||0)&&(p.tonnes==null||Number(p.tonnes)===Number(v.tonnes)))})}
function paintList(){
 const p=S.plan,el=S.el.querySelector('#lzsPk');if(!p)return;
 const groups=[...new Set(p.placed.map(x=>x.u.group||'—'))];
 const row=(key,u,dims,state,col)=>`<button type="button" class="lzs-pk${S.sel===key?' on':''}${state!=='ok'?' lzs-pk-'+state:''}" data-k="${esc(key)}">
   <i style="background:${col}"></i><span class="lzs-pk-id">${esc(key)}</span><span class="lzs-pk-dim">${esc(dims)}</span><span class="lzs-pk-kg">${u.kg?esc(root.BMLoadPlan.fmtKg(u.kg)):''}</span>
   ${state==='ok'?'':`<span class="lzs-pk-why">${esc(state==='left'?u.why:'no size')}</span>`}</button>`;
 const d=(a,b,c)=>`${(+a).toFixed(2)} × ${(+b).toFixed(2)} × ${(+c).toFixed(2)} m`;
 const rows=p.placed.slice().sort((a,b)=>a.order-b.order).map(x=>row(x.key,x.u,d(x.l,x.w,x.h),'ok',PALETTE[groups.indexOf(x.u.group||'—')%PALETTE.length]))
  .concat(p.left.map(u=>row(u.key,u,d(u.l,u.w,u.h),'left','#ef6b6b'))).concat(p.unknown.map(u=>row(u.key,u,'size not known','none','#9aa5b4')));
 const manual='';
 el.innerHTML=(rows.length?`<div class="lzs-pk-head"><span>${p.total} package${p.total===1?'':'s'} · ${esc(root.BMLoadPlan.fmtKg(p.allKg))}</span><span>Loading order</span></div>`+rows.join(''):
  `<p class="lzs-empty">No cargo yet. Choose a packing list, or add packages by hand — or try a preset lorry to see its space.</p>`)+manual}
function clearForm(){const el=S.el;['#lzsAId','#lzsAL','#lzsAW','#lzsAH','#lzsAK'].forEach(id=>el.querySelector(id).value='');el.querySelector('#lzsAN').value='1'}
/* the packages typed here: change, copy or remove one */
function paintTyped(){const box=S.el.querySelector('#lzsTyped'),btn=S.el.querySelector('[data-a="add"]'),cancel=S.el.querySelector('[data-a="cancel-edit"]');if(!box)return;
 const F=root.BMLoadPlan.fmtKg,d=v=>(+v).toLocaleString('en-GB',{maximumFractionDigits:2});
 box.innerHTML=S.manual.length?S.manual.map((r,i)=>`<div class="lzs-typed-row${S.edit===i?' on':''}"><div><b>${esc(r.id)}</b><span>${d(r.L)} × ${d(r.W)} × ${d(r.H)} m${r.kgEach?' · '+esc(F(r.kgEach)):''}${r.n>1?' · ×'+r.n:''}</span></div>
  <button type="button" class="lzs-mini" data-a="edit" data-i="${i}" title="Change" aria-label="Change ${esc(r.id)}">${I.edit}</button><button type="button" class="lzs-mini" data-a="dup" data-i="${i}" title="Copy" aria-label="Copy ${esc(r.id)}">${I.copy}</button><button type="button" class="lzs-mini bad" data-a="del" data-i="${i}" title="Remove" aria-label="Remove ${esc(r.id)}">${I.x}</button></div>`).join('')
  +`<button type="button" class="lzs-link" data-a="clear">Remove all typed packages</button>`:'';
 if(btn)btn.innerHTML=S.edit!=null?`${I.ok}Save the change`:`${I.plus}Add to the lorry`;if(cancel)cancel.hidden=S.edit==null;
 const sum=S.el.querySelector('.lzs-add summary span');if(sum)sum.textContent=S.manual.length?`Packages typed here (${S.manual.length})`:'Add a package by hand'}
function scrollToSel(){const b=S.el.querySelector('.lzs-pk.on');if(b)b.scrollIntoView({block:'nearest',behavior:'smooth'})}
function paintViews(){S.el.querySelectorAll('.lzs-views [data-v]').forEach(b=>b.classList.toggle('on',b.dataset.v===S.mode))}

async function loadLists(){const me=S;   // 1D19: the planner closed (or opened again) while the lists were on their way: nothing left to fill
 try{const r=await fetch('/api/deliveries/packing-lists',{credentials:'same-origin'});const j=await r.json().catch(()=>({}));if(S!==me)return;if(!r.ok)throw new Error(j.error||r.status);
  S.lists=j.lists||[];
  if(!S.listId&&S.doNo){const hit=S.lists.find(l=>(l.dos||[]).includes(S.doNo));if(hit)S.listId=hit.id}
  const sel=S.el.querySelector('#lzsList');sel.innerHTML='<option value="">None — packages typed below</option>'+S.lists.map(l=>`<option value="${esc(l.id)}"${l.id===S.listId?' selected':''}>${esc(l.label)} · ${l.packages} pkgs</option>`).join('');
  if(S.listId)await pickList(S.listId,true);else paintDo()}
 catch(e){if(S!==me)return;const sel=S.el.querySelector('#lzsList');sel.innerHTML='<option value="">Packing lists could not be loaded</option>'}}
async function pickList(id,keepDo){const me=S;
 S.listId=id;S.listPk=[];if(!keepDo)S.doNo='';
 if(id){try{const r=await fetch('/api/deliveries/packing-lists/'+encodeURIComponent(id),{credentials:'same-origin'});const j=await r.json().catch(()=>({}));if(S!==me||S.listId!==id)return;if(!r.ok)throw new Error(j.error||r.status);S.listPk=j.packages||[]}
  catch(e){if(S!==me)return;toast('The packing list could not be opened: '+e.message)}}
 if(S.doNo&&!S.listPk.some(p=>String(p.doNo||'').trim()===S.doNo))S.doNo='';
 paintDo();S.dirty=true;recompute(false);if(S.viewer&&S.plan.count)S.viewer.replay()}
function paintDo(){const dos=[...new Set(S.listPk.map(p=>String(p.doNo||'').trim()).filter(Boolean))].sort();
 const sel=S.el.querySelector('#lzsDo');S.el.querySelector('#lzsDoF').hidden=!dos.length;
 sel.innerHTML='<option value="">All packages of the list</option>'+dos.map(d=>`<option${d===S.doNo?' selected':''}>${esc(d)}</option>`).join('')}
function toast(t){let e=S.el.querySelector('.lzs-toast');if(!e){e=document.createElement('div');e.className='lzs-toast';e.setAttribute('role','status');S.el.append(e)}e.textContent=t;e.classList.add('on');clearTimeout(e._h);e._h=setTimeout(()=>e.classList.remove('on'),3200)}

function bind(){
 const el=S.el;
 el.addEventListener('click',async e=>{
  const a=e.target.closest('[data-a],[data-v],[data-p],[data-k]');if(!a)return;
  if(a.dataset.p!=null){S.veh=Object.assign({plate:S.veh.plate,haulier:S.veh.haulier},PRESETS[+a.dataset.p].v);fillVehicle();S.dirty=true;recompute(false);if(S.viewer)S.viewer.view(S.mode==='load'?'inside':'hero');return}
  if(a.dataset.k){S.sel=a.dataset.k;paintList();if(S.viewer){if(S.mode!=='load')S.viewer.mode('load');setTimeout(()=>S.viewer.select(S.sel),S.mode==='load'?0:500)}return}
  const v=a.dataset.v;
  if(v){if(!S.viewer)return;if(v==='outside'||v==='load')S.viewer.mode(v);else if(v==='replay')S.viewer.replay();else if(v==='photo')photo();else S.viewer.view(v);return}
  const act=a.dataset.a;
  if(act==='close')close();
  if(act==='add'){const g=id=>el.querySelector(id).value.trim(),n=x=>{const t=String(x).trim().replace(/\s+/g,'');return t===''?NaN:Number(/^\d+,\d{1,3}$/.test(t)&&!/,\d{3}$/.test(t)?t.replace(',','.'):t.replace(/,/g,''))};
   const L=n(g('#lzsAL')),W=n(g('#lzsAW')),H=n(g('#lzsAH')),K=g('#lzsAK')?n(g('#lzsAK')):0,N=g('#lzsAN')?Math.round(n(g('#lzsAN'))):1;
   const bad=[['L','#lzsAL',L,60],['W','#lzsAW',W,20],['H','#lzsAH',H,20]].find(([,,v,hi])=>!(v>0&&v<=hi));
   if(bad){const [k,id,v,hi]=bad;el.querySelector(id).focus();toast(isNaN(v)||!(v>0)?`Type ${k} in metres, e.g. 1.2`:`${k} ${v} m is more than ${hi} m — check the size (metres, not cm)`);return}
   if(isNaN(K)||K<0||K>200000){el.querySelector('#lzsAK').focus();toast('kg each: a number, e.g. 650');return}
   if(!(N>=1&&N<=200)){el.querySelector('#lzsAN').focus();toast('How many: 1 to 200');return}
   const row={id:g('#lzsAId').slice(0,40)||('Package '+(S.manual.length+1)),L,W,H,kgEach:K,n:N};
   if(S.edit!=null&&S.manual[S.edit]){S.manual[S.edit]=row;toast('Package changed')}
   else{if(S.manual.length>=60){toast('Up to 60 typed packages');return}S.manual.push(row)}
   S.edit=null;clearForm();S.dirty=true;recompute(false);paintTyped();if(S.viewer)S.viewer.replay()}
  if(act==='cancel-edit'){S.edit=null;clearForm();paintTyped()}
  if(act==='edit'){const k=+a.dataset.i,r=S.manual[k];if(!r)return;S.edit=k;const set=(id,v)=>el.querySelector(id).value=v==null?'':v;
   set('#lzsAId',r.id);set('#lzsAL',r.L);set('#lzsAW',r.W);set('#lzsAH',r.H);set('#lzsAK',r.kgEach||'');set('#lzsAN',r.n||1);el.querySelector('.lzs-add').open=true;paintTyped();el.querySelector('#lzsAL').focus()}
  if(act==='dup'){const k=+a.dataset.i,r=S.manual[k];if(!r)return;if(S.manual.length>=60){toast('Up to 60 typed packages');return}S.manual.splice(k+1,0,Object.assign({},r,{id:(r.id+' (copy)').slice(0,40)}));S.dirty=true;recompute(false);paintTyped()}
  if(act==='del'){const k=+a.dataset.i;if(!S.manual[k])return;S.manual.splice(k,1);if(S.edit===k)S.edit=null;else if(S.edit>k)S.edit--;S.dirty=true;recompute(false);paintTyped()}
  if(act==='clear'){if(!confirm('Remove all '+S.manual.length+' packages typed here?'))return;S.manual=[];S.edit=null;clearForm();S.dirty=true;recompute(false);paintTyped()}
  if(act==='save'&&S.o.onSave){a.disabled=true;try{await S.o.onSave({listId:S.listId,doNo:S.doNo,packages:S.manual,vehicle:S.veh,summary:{
     label:S.V.label,count:S.plan.count,total:S.plan.total,kg:S.plan.kg,spacePct:Math.round(S.plan.spacePct*100),warn:S.plan.warn.map(w=>w.text)}});S.dirty=false;toast('Saved with the delivery')}
   catch(err){toast('Not saved: '+(err.message||err))}finally{a.disabled=false}}
 });
 el.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.closest&&e.target.closest('.lzs-add')&&e.target.tagName==='INPUT'){e.preventDefault();el.querySelector('[data-a="add"]').click()}});
 el.addEventListener('change',e=>{const id=e.target.id;
  if(['lzsType','lzsFeet','lzsTonnes','lzsFence'].includes(id)){readVehicle();S.dirty=true;recompute(false)}
  if(id==='lzsList')pickList(e.target.value,false);
  if(id==='lzsDo'){S.doNo=e.target.value;S.dirty=true;recompute(false);if(S.viewer)S.viewer.replay()}});
 S.key=e=>{if(e.key==='Escape'&&!e.defaultPrevented){e.preventDefault();close()}};document.addEventListener('keydown',S.key);
 S.onResize=()=>{if(S&&S.viewer)S.viewer.resize()};addEventListener('resize',S.onResize);
}
function photo(){const url=S.viewer&&S.viewer.snapshot();if(!url){toast('The picture could not be made');return}
 const a=document.createElement('a');a.href=url;a.download=(S.o.title||'load-plan').replace(/[^A-Za-z0-9-]+/g,'_')+'.png';document.body.append(a);a.click();a.remove()}
function close(){if(!S)return;const s=S;S=null;
 if(s.dirty&&s.o.onSave&&!confirm('Close without saving the load plan with the delivery?')){S=s;return}
 document.removeEventListener('keydown',s.key);removeEventListener('resize',s.onResize);
 try{s.viewer&&s.viewer.dispose()}catch(_){}s.el.remove();document.body.classList.remove('lzs-open');try{s.prevFocus&&s.prevFocus.focus()}catch(_){}}
root.BMLorryStudio={open,close,thumb};
})(window);
