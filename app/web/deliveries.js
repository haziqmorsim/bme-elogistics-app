/* BoilerMech 1C59 — Deliveries: the lorry that came, its times and its photos, one record per trip.
   · The vehicle that really came (plate, type, size, haulier, driver) against the one ordered on the Request / Work Order.
   · The times at the factory and at the site, with the waiting beyond the free hours worked out.
   · The photos of each step, taken with the phone: compressed here to a few hundred KB before they are sent, kept on the
     phone while there is no signal and sent by themselves when it comes back.
   · The AI reads the number plate and the DO number from a photo and fills them in where they are empty.
   · A one-page report to print or save as PDF. */
(function(root){'use strict';
const $=(s,el=document)=>el.querySelector(s),$$=(s,el=document)=>[...el.querySelectorAll(s)];
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const I={
 cam:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l1.6-2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.5" r="3.4"/></svg>',
 file:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M12 11v6M9 14l3 3 3-3"/></svg>',
 plus:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
 back:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>',
 print:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 9V3h10v6M7 17H4v-6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v6h-3"/><path d="M7 14h10v7H7z"/></svg>',
 ai:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7z"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
 warn:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/></svg>',
 ok:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
 clock:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>',
 truck:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 16V7c0-.6.4-1 1-1h9.5c.6 0 1 .4 1 1v9"/><path d="M14 10h3.6l2.9 3.4V16"/><circle cx="7" cy="17.2" r="1.8"/><circle cx="17" cy="17.2" r="1.8"/><path d="M9 17h6"/></svg>',
 search:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/></svg>',
 arrow:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h13M13 7l5 5-5 5"/></svg>',
 gallery:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.6"/><path d="m20.5 16-5-5-8 8.5"/></svg>',
 clip:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 10h6M9 14h6M9 18h3"/></svg>',
 box:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9"/></svg>',
 road:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 21 10 3M18 21 14 3M12 6v2M12 11v2M12 16v2"/></svg>',
 pin:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>',
 shield:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z"/></svg>',
 cube:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/></svg>',
 edit:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 copy:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg>',
 trash:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/></svg>',
 down:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
 cloud:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 18a4 4 0 0 1-.6-8 6 6 0 0 1 11.3 1.5A3.3 3.3 0 0 1 17.5 18z"/><path d="M12 11v5M9.5 13.5 12 11l2.5 2.5"/></svg>'
};
const TIME_LABELS=[['arrived','Arrived at factory'],['loaded','Loaded & secured'],['departed','Left the factory'],['siteArrived','Arrived at site'],['delivered','Unloaded / delivered']];
let app=null,state={list:[],options:null,cur:null,dirty:false,filter:'',group:'all',sort:'new',tab:'',trips:[],orders:[],pending:0,busy:false};

// ── the server ──────────────────────────────────────────────────────────────────────────────────────────────────
async function api(path,opts){
 const r=await fetch(path,Object.assign({credentials:'same-origin'},opts||{}));
 const j=await r.json().catch(()=>({}));
 if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
 return j;
}
const post=(path,body)=>api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});

// ── photos kept on the phone until they are sent (IndexedDB) ─────────────────────────────────────────────────────
const Q={db:null,
 open(){if(this.db)return Promise.resolve(this.db);return new Promise((ok,bad)=>{let r;try{r=indexedDB.open('bm-deliveries',1)}catch(e){bad(e);return}
  r.onupgradeneeded=()=>{r.result.createObjectStore('queue',{keyPath:'qid'})};r.onsuccess=()=>{this.db=r.result;ok(this.db)};r.onerror=()=>bad(r.error)})},
 async all(){try{const db=await this.open();return await new Promise(ok=>{const out=[];const t=db.transaction('queue').objectStore('queue').openCursor();
  t.onsuccess=e=>{const c=e.target.result;if(c){out.push(c.value);c.continue()}else ok(out)};t.onerror=()=>ok(out)})}catch(_){return []}},
 async put(item){const db=await this.open();return new Promise((ok,bad)=>{const t=db.transaction('queue','readwrite');t.objectStore('queue').put(item);t.oncomplete=ok;t.onerror=()=>bad(t.error)})},
 async del(qid){try{const db=await this.open();await new Promise(ok=>{const t=db.transaction('queue','readwrite');t.objectStore('queue').delete(qid);t.oncomplete=ok;t.onerror=ok})}catch(_){}}
};
let sending=false;
async function sendQueue(){
 if(sending)return;sending=true;
 try{
  const items=await Q.all();state.pending=items.length;paintPending();
  for(const it of items){
   if(navigator.onLine===false)break;
   try{
    const r=await fetch('/api/deliveries/'+it.dlId+'/photo',{method:'POST',credentials:'same-origin',body:it.blob,headers:{
      'Content-Type':it.blob.type||'application/octet-stream','X-Step':it.step,'X-Original-Filename':encodeURIComponent(it.name||''),
      'X-Taken-At':it.takenAt||'','X-Note':encodeURIComponent(it.note||'')}});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){if(r.status>=400&&r.status<500&&r.status!==408&&r.status!==429){await Q.del(it.qid);toast('Photo not kept: '+(j.error||r.status),true)}else break;continue}
    await Q.del(it.qid);
    if(state.cur&&state.cur.id===it.dlId&&j.delivery){const keep=readForm(),tm=Object.assign({},keep.times);for(const [k,v] of Object.entries(j.delivery.times||{}))if(v)tm[k]=v;state.cur=merge(Object.assign({},j.delivery,{times:tm}));paintPhotos();paintTimes();paintChecks();refreshHead()}
    if(j.photo&&(it.step==='arrival'||it.step==='pod')&&it.autoRead)aiRead(it.dlId,j.photo.id,true);
   }catch(_){break}
  }
 }finally{sending=false;const left=await Q.all();state.pending=left.length;paintPending();if(!state.cur)loadList()}
}
addEventListener('online',()=>sendQueue());
setInterval(()=>{if(state.pending)sendQueue()},30000);

// a photo made small enough to send quickly: longest side 1600 px, JPEG — a few hundred KB
async function shrink(file,stamp){
 if(file.type==='application/pdf')return file;
 if(!/^image\//.test(file.type))throw new Error('Choose a photo or a PDF');
 let bmp;
 try{bmp=await createImageBitmap(file,{imageOrientation:'from-image'})}catch(_){
  bmp=await new Promise((ok,bad)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=()=>bad(new Error('The photo could not be opened'));im.src=URL.createObjectURL(file)})}
 const w=bmp.width,h=bmp.height,k=Math.min(1,1600/Math.max(w,h));
 const cv=document.createElement('canvas');cv.width=Math.round(w*k);cv.height=Math.round(h*k);
 const g=cv.getContext('2d');g.drawImage(bmp,0,0,cv.width,cv.height);
 // the time, the delivery and the step printed on the photo itself, so a copy sent on still says when and what it is
 if(stamp){const bh=Math.max(26,Math.round(cv.height*.045)),fs=Math.round(bh*.5);g.fillStyle='rgba(8,14,24,.62)';g.fillRect(0,cv.height-bh,cv.width,bh);
  g.fillStyle='#ffffff';g.font=`600 ${fs}px Inter,'Segoe UI',Arial,sans-serif`;g.textBaseline='middle';
  let t=stamp;while(g.measureText(t).width>cv.width-bh&&t.length>12)t=t.slice(0,-2);if(t!==stamp)t=t.slice(0,-1)+'…';g.fillText(t,Math.round(bh*.4),cv.height-bh/2)}
 const blob=await new Promise(ok=>cv.toBlob(ok,'image/jpeg',.72));
 return blob&&(stamp||blob.size<file.size)?blob:file;
}
async function addFiles(step,files){
 const d=state.cur;if(!d)return;
 if(!d.id){await save(true);if(!state.cur.id)return}
 for(const f of files){
  try{
   if(f.size>40*1024*1024)throw new Error('That file is too large');
   const when=new Date(f.lastModified||Date.now()),stepName=(((state.options&&state.options.steps)||[]).find(x=>x.key===step)||{}).label||step;
   const blob=await shrink(f,[when.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}),state.cur.no,stepName,
     state.cur.links&&state.cur.links.doNo?'DO '+state.cur.links.doNo:'',state.cur.links&&state.cur.links.projectNo||''].filter(Boolean).join('  ·  '));
   if(blob.size>8*1024*1024)throw new Error('A PDF must be under 8 MB');
   const taken=new Date(f.lastModified||Date.now()).toISOString();
   await Q.put({qid:Date.now()+'-'+Math.random().toString(36).slice(2),dlId:state.cur.id,step,blob,name:f.name||(step+'.jpg'),takenAt:taken,note:'',autoRead:true});
  }catch(e){toast(e.message||String(e),true)}
 }
 state.pending=(await Q.all()).length;paintPending();
 sendQueue();
}

// ── list ────────────────────────────────────────────────────────────────────────────────────────────────────────
async function loadList(){
 try{const j=await api('/api/deliveries');state.list=j.deliveries||[];state.options=j.options;if(!state.cur)paintList()}
 catch(e){if(!state.cur)app.innerHTML=top()+'<p class="dl-empty">'+esc(e.message)+'</p>'}
}
const OPEN=x=>!['Delivered','Closed','Cancelled'].includes(x.status);
const GROUPS=[['all','All'],['open','On the way'],['done','Delivered'],['closed','Closed']];
const inGroup=(x,g)=>g==='all'||(g==='open'&&OPEN(x))||(g==='done'&&x.status==='Delivered')||(g==='closed'&&['Closed','Cancelled'].includes(x.status));
function top(){
 return `<header class="dl-top"><div class="dl-top-title"><span class="dl-eyebrow">${I.truck}Delivery log</span><h1>Deliveries</h1>
  <p>The lorry that came, its times and its photos — one record for every trip.</p></div>
  <div class="dl-top-act"><span class="dl-pending" id="dlPending" hidden>${I.cloud}<span></span></span>
  <button type="button" class="dl-btn" data-act="planner">${I.cube}<span>Load planner</span></button>
  <button type="button" class="dl-btn dl-primary" data-act="new">${I.plus}<span>New delivery</span></button></div></header>`}
function stats(){
 const L=state.list,month=Date.now()-30*864e5;
 const open=L.filter(OPEN).length,done=L.filter(x=>x.status==='Delivered'&&Date.parse(x.date||'')>=month).length;
 const missing=L.filter(x=>!OPEN(x)&&x.status!=='Cancelled'&&x.checklist&&x.checklist.done<x.checklist.total).length,mism=L.filter(x=>x.mismatch).length;
 const tile=(n,label,icon,cls)=>`<div class="dl-stat ${cls||''}"><i>${icon}</i><div><b>${n}</b><span>${label}</span></div></div>`;
 return `<div class="dl-stats">${tile(open,'On the way',I.truck,'')}${tile(done,'Delivered · 30 days',I.ok,'good')}${tile(missing,'Photos missing',I.cam,missing?'warn':'')}${tile(mism,'Not as ordered',I.warn,mism?'bad':'')}</div>`}
const SORTS=[['new','Newest first'],['old','Oldest first'],['status','By status'],['photos','Photos missing first']];
const ST_ORDER=['At site','On the way','Loaded','At factory','Planned','Delivered','Closed','Cancelled'];
function sorted(rows){const k=state.sort||'new',d=x=>String(x.date||'')+String(x.no||'');
 const by={new:(a,b)=>d(b).localeCompare(d(a)),old:(a,b)=>d(a).localeCompare(d(b)),
  status:(a,b)=>ST_ORDER.indexOf(a.status)-ST_ORDER.indexOf(b.status)||d(b).localeCompare(d(a)),
  photos:(a,b)=>((b.checklist||{}).total-(b.checklist||{}).done)-((a.checklist||{}).total-(a.checklist||{}).done)||d(b).localeCompare(d(a))}[k];
 return rows.slice().sort(by)}
function visibleRows(){const q=state.filter.toLowerCase().trim(),g=state.group||'all',words=q?q.split(/\s+/):[];
 return sorted(state.list.filter(x=>inGroup(x,g)&&(!words.length||(t=>words.every(w=>t.includes(w)))([x.no,x.projectNo,x.doNo,x.woNo,x.tripLabel,x.from,x.to,x.plate,x.haulier,x.type,x.status].join(' ').toLowerCase()))))}
function paintList(){
 const g=state.group||'all';
 const rows=visibleRows();
 const count=k=>state.list.filter(x=>inGroup(x,k)).length;
 app.innerHTML=top()+stats()+`<section class="dl-panel dl-listpanel"><div class="dl-tools">
  <label class="dl-search">${I.search}<span class="sr">Search</span><input type="search" id="dlSearch" value="${esc(state.filter)}" placeholder="Search DL no., DO, project, plate, haulier, place" autocomplete="off"></label>
  <div class="dl-seg" role="tablist" aria-label="Show">${GROUPS.map(([k,l])=>`<button type="button" role="tab" aria-selected="${g===k}" data-group="${k}">${l}<em>${count(k)}</em></button>`).join('')}</div>
  <div class="dl-tools-end"><label class="dl-sort"><span class="sr">Sort</span><select id="dlSort">${SORTS.map(([k,l])=>`<option value="${k}"${(state.sort||'new')===k?' selected':''}>${l}</option>`).join('')}</select></label>
  <button type="button" class="dl-icon-btn" data-act="csv" title="Download this list (CSV, opens in Excel)" aria-label="Download this list as CSV"${rows.length?'':' disabled'}>${I.down}</button></div></div>
  ${rows.length?`<div class="dl-table" role="table" aria-label="Deliveries"><div class="dl-row dl-row-head" role="row"><span role="columnheader">Delivery</span><span role="columnheader">Route</span><span role="columnheader">Vehicle</span><span role="columnheader">References</span><span role="columnheader">Photos</span><span role="columnheader">Status</span><span role="columnheader" class="c-act-h">Actions</span></div>${rows.map(card).join('')}</div>
   <p class="dl-foot">${rows.length} of ${state.list.length} deliver${state.list.length===1?'y':'ies'}${state.filter?` · matching “${esc(state.filter)}”`:''}</p>`
   :`<div class="dl-emptybox">${I.truck}<b>${state.list.length?'No delivery matches':'No deliveries yet'}</b><span>${state.list.length?'Try another word or show all.':'Start one when a lorry is booked — here, or with “Delivery & photos” on a Work Order or a Request.'}</span>${state.list.length?'':`<button type="button" class="dl-btn dl-primary" data-act="new">${I.plus}New delivery</button>`}</div>`}</section>`;
 paintPending();
}
function chip(status){const k={'Planned':'plan','At factory':'go','Loaded':'go','On the way':'go','At site':'go','Delivered':'done','Closed':'done','Cancelled':'off'}[status]||'plan';return `<span class="dl-chip dl-chip-${k}"><i></i>${esc(status)}</span>`}
function ring(done,total){const c=2*Math.PI*9,k=total?done/total:0;return `<svg class="dl-ring${done===total&&total?' ok':''}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="9" class="fg" stroke-dasharray="${(c*k).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 12 12)"/></svg>`}
const doLabel=v=>!v?'':/^D\/?O\b/i.test(String(v))?String(v):'DO '+v;
function fmtDate(d){if(!d)return '';const t=new Date(d+'T00:00:00');return isNaN(t)?d:t.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'})}
function card(x){
 const ck=x.checklist||{done:0,total:0};
 const refs=[doLabel(x.doNo),x.woNo,x.projectNo].filter(Boolean);
 // 1C60: a row (not one big button) so it can hold its own actions; the number is the keyboard way in
 return `<div class="dl-row dl-card" role="row" data-open="${esc(x.id)}">
  <span class="c-no" role="cell"><button type="button" class="dl-open" data-open="${esc(x.id)}" aria-label="Open ${esc(x.no)}">${esc(x.no)}</button><small>${esc(fmtDate(x.date))}</small></span>
  <span class="c-route"><b>${esc(x.from||'—')}</b><small>${I.arrow}<span class="dl-ell">${esc(x.to||'—')}</span>${x.km!=null?`<em class="dl-km">· ${Math.round(x.km).toLocaleString('en-GB')} km</em>`:''}</small></span>
  <span class="c-veh">${x.plate?`<b class="dl-plate">${esc(x.plate)}</b>`:''}<small>${esc([x.type,x.haulier].filter(Boolean).join(' · ')||'Not recorded yet')}</small></span>
  <span class="c-ref">${refs.length?refs.map(r=>`<small>${esc(r)}</small>`).join(''):'<small class="dl-faint">—</small>'}</span>
  <span class="c-ph">${ring(ck.done,ck.total)}<small>${ck.done}/${ck.total}</small>${x.pod?`<em class="dl-mini ok" title="Signed DO / POD kept">POD</em>`:''}</span>
  <span class="c-st">${chip(x.status)}${x.mismatch?`<em class="dl-mini bad" title="${esc(x.mismatch)}">${I.warn}</em>`:''}${x.chargeableHours?`<em class="dl-mini warn" title="Waiting over the free hours">${x.chargeableHours} h</em>`:''}</span>
  <span class="c-act" role="cell"><button type="button" class="dl-icon-btn" data-row="edit" data-id="${esc(x.id)}" title="Edit ${esc(x.no)}" aria-label="Edit ${esc(x.no)}">${I.edit}</button><button type="button" class="dl-icon-btn" data-row="dup" data-id="${esc(x.id)}" title="Duplicate — a new delivery with the same route, vehicle and links" aria-label="Duplicate ${esc(x.no)}">${I.copy}</button><button type="button" class="dl-icon-btn dl-danger" data-row="del" data-id="${esc(x.id)}" title="${x.photos?'Has photos — it can be cancelled, not deleted':'Delete '+esc(x.no)}" aria-label="Delete ${esc(x.no)}">${I.trash}</button></span></div>`;
}
// ── 1C60: actions from the list ─────────────────────────────────────────────────────────────────────────────────
function ask(o){return new Promise(res=>{const m=document.createElement('div');m.className='dl-ask';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-labelledby','dlAskT');
  m.innerHTML=`<div class="dl-ask-box"><div class="dl-ask-ico ${o.tone||''}">${o.icon||I.warn}</div><h3 id="dlAskT">${esc(o.title)}</h3><p>${esc(o.body||'')}</p>
   <div class="dl-ask-btns"><button type="button" class="dl-btn" data-a="no">${esc(o.no||'Keep it')}</button>${o.alt?`<button type="button" class="dl-btn" data-a="alt">${esc(o.alt)}</button>`:''}<button type="button" class="dl-btn ${o.okClass||'dl-primary'}" data-a="ok">${esc(o.ok||'OK')}</button></div></div>`;
  const was=document.activeElement,done=v=>{m.remove();document.removeEventListener('keydown',key,true);try{was&&was.focus()}catch(_){}res(v)};
  const key=e=>{if(e.key==='Escape'){e.preventDefault();done(null)}else if(e.key==='Tab'){const b=[...m.querySelectorAll('button')],i=b.indexOf(document.activeElement);e.preventDefault();b[(i+(e.shiftKey?-1:1)+b.length)%b.length].focus()}};
  m.addEventListener('click',e=>{const b=e.target.closest('[data-a]');if(b)done(b.dataset.a==='no'?null:b.dataset.a);else if(e.target===m)done(null)});
  document.addEventListener('keydown',key,true);app.append(m);(m.querySelector('[data-a="ok"]')||m.querySelector('button')).focus()})}
async function removeDelivery(x){
 if(!x)return false;
 if(x.photos){
  const v=await ask({title:`Cancel ${x.no}?`,body:`It has ${x.photos} photo${x.photos>1?'s':''} — proof is never thrown away, so it is kept and marked Cancelled. You can open it again later.`,ok:'Mark as Cancelled',okClass:'dl-danger-btn',icon:I.trash,tone:'bad'});
  if(v!=='ok')return false;
  try{await post('/api/deliveries',{id:x.id,updatedAt:x.updatedAt,status:'Cancelled'});toast(x.no+' marked Cancelled');return true}catch(e){toast(e.message,true);return false}}
 const v=await ask({title:`Delete ${x.no}?`,body:'It has no photos yet. It is removed from the list (the change is kept in the audit log).',ok:'Delete',okClass:'dl-danger-btn',icon:I.trash,tone:'bad'});
 if(v!=='ok')return false;
 try{await post('/api/deliveries/'+x.id+'/delete');toast(x.no+' deleted');return true}catch(e){toast(e.message,true);return false}
}
async function duplicate(id){
 try{const j=await api('/api/deliveries/'+id);const d=j.delivery||{},v=d.vehicle||{},L=d.links||{};
  const b=blank({links:{tripId:L.tripId||'',tripLabel:L.tripLabel||'',woId:L.woId||'',woNo:L.woNo||'',projectNo:L.projectNo||''},from:d.from,to:d.to,ordered:d.ordered,cargo:d.cargo});
  b.vehicle={type:v.type||'',feet:v.feet||'',tonnes:v.tonnes||'',fenceFt:v.fenceFt||'',haulier:v.haulier||''};
  if(d.fromGeo&&d.toGeo){b.fromGeo=d.fromGeo;b.toGeo=d.toGeo;b.route=d.route||null}
  if(d.freeHours!=null)b.freeHours=d.freeHours;if(d.load)b.load=d.load;
  state.options=j.options||state.options;state.cur=b;state.full=null;state.dirty=true;state.tab='details';paintEditor();loadLinks();
  toast('Copy of '+(d.no||'the delivery')+' — new date, no photos or times. Check it and Save.')}
 catch(e){toast(e.message,true)}
}
function downloadCsv(){
 const rows=visibleRows(),cols=[['DL no.','no'],['Date','date'],['Status','status'],['From','from'],['To','to'],['km','km'],['Vehicle type','type'],['Plate','plate'],['Haulier','haulier'],['DO','doNo'],['Work order','woNo'],['Project','projectNo'],['Request','tripLabel'],['Photo steps done','ck'],['Waiting over free hours (h)','chargeableHours'],['Not as ordered','mismatch']];
 const cell=v=>{v=v==null?'':String(v);if(/^[=+\-@]/.test(v))v="'"+v;return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
 const out=[cols.map(c=>c[0]).join(',')].concat(rows.map(x=>cols.map(([,k])=>cell(k==='ck'?`${(x.checklist||{}).done||0}/${(x.checklist||{}).total||0}`:k==='km'&&x.km!=null?Math.round(x.km):x[k])).join(',')));
 const blob=new Blob(['\ufeff'+out.join('\r\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');
 a.href=URL.createObjectURL(blob);a.download='deliveries-'+new Date().toISOString().slice(0,10)+'.csv';document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500);
 toast(rows.length+' deliver'+(rows.length===1?'y':'ies')+' downloaded')}
function paintPending(){const el=$('#dlPending',app);if(!el)return;el.hidden=!state.pending;
 if(state.pending)el.querySelector('span').textContent=state.pending+' photo'+(state.pending>1?'s':'')+(navigator.onLine===false?' waiting for signal':' sending…')}

// ── one delivery ────────────────────────────────────────────────────────────────────────────────────────────────
function merge(d){return Object.assign({links:{},vehicle:{},times:{},photos:[]},d)}
function blank(from){
 return merge({id:'',no:'',status:'Planned',date:new Date().toISOString().slice(0,10),freeHours:3,links:Object.assign({},from&&from.links||{}),
  from:from&&from.from||'',to:from&&from.to||'',ordered:from&&from.ordered||'',cargo:from&&from.cargo||''});
}
async function open(id){
 try{const j=await api('/api/deliveries/'+id);state.options=j.options||state.options;state.cur=merge(j.delivery);state.full=null;state.dirty=false;state.tab='photos';paintEditor();loadLinks()}
 catch(e){toast(e.message,true)}
}
async function loadLinks(){
 if(state.trips.length&&state.orders.length)return;
 try{const [t,o]=await Promise.all([api('/api/quotation-trips').catch(()=>({trips:[]})),api('/api/quotation-workorders').catch(()=>({orders:[]}))]);
  state.trips=t.trips||[];state.orders=o.orders||[];fillLists()}catch(_){}
}
function fillLists(){const dl=$('#dlTripList',app),wl=$('#dlWoList',app);
 if(dl&&state.trips.length)dl.innerHTML=state.trips.slice(0,300).map(x=>`<option value="${esc(tripLabel(x))}">`).join('');
 if(wl&&state.orders.length)wl.innerHTML=state.orders.slice(0,300).map(x=>`<option value="${esc(x.woNo)}">${esc([x.supplier,(x.projects||[]).join(', ')].filter(Boolean).join(' · '))}</option>`).join('')}
const tripLabel=x=>[x.tripNo||'',x.customer||'',(x.origin||'')+' → '+(x.destination||'')].filter(Boolean).join(' · ');
function tripOrdered(x){return (x.lorries||[]).map(l=>(l.qty>1?l.qty+' × ':'')+(l.type||'')).join(', ')}
function val(sel){const el=$(sel,app);return el?el.value:''}
function readForm(){
 const d=state.cur;
 d.date=val('#dlDate');d.from=val('#dlFrom');d.to=val('#dlTo');
 if(d.fromGeo&&$('#dlFrom',app)&&d.from!==d.fromGeo.name){d.fromGeo=null;d.route=null}if(d.toGeo&&$('#dlTo',app)&&d.to!==d.toGeo.name){d.toGeo=null;d.route=null}d.cargo=val('#dlCargo');d.ordered=val('#dlOrdered');d.notes=val('#dlNotes');
 d.links=Object.assign({},d.links,{tripLabel:val('#dlTrip'),woNo:val('#dlWo'),projectNo:val('#dlProject'),doNo:val('#dlDo')});
 d.vehicle=Object.assign({},d.vehicle,{type:val('#dlType'),feet:val('#dlFeet'),tonnes:val('#dlTonnes'),fenceFt:val('#dlFence'),plate:val('#dlPlate'),haulier:val('#dlHaulier'),driver:val('#dlDriver'),phone:val('#dlPhone')});
 const t={};for(const [k] of TIME_LABELS)t[k]=val('#dlT_'+k);d.times=t;
 d.freeHours=val('#dlFree');
 const st=val('#dlStatusSel');if(st)d.status=st;
 return d;
}
async function save(quiet){
 if(state.busy)return;state.busy=true;const d=readForm();
 const body={id:d.id||undefined,updatedAt:d.updatedAt,date:d.date,from:d.from,to:d.to,cargo:d.cargo,ordered:d.ordered,notes:d.notes,links:d.links,vehicle:d.vehicle,times:d.times,freeHours:d.freeHours,fromGeo:d.fromGeo||null,toGeo:d.toGeo||null,route:d.route?slimRoute(d.route):null};
 if(['Closed','Cancelled'].includes(d.status)||state.statusTouched)body.status=d.status;
 const first=!d.id;
 try{const j=await post('/api/deliveries',body);state.cur=merge(j.delivery);state.dirty=false;state.statusTouched=false;
  if(!quiet)toast(first?'Delivery '+state.cur.no+' created':'Saved');if(first&&!quiet)state.tab='photos';paintEditor()}
 catch(e){toast(e.message,true)}finally{state.busy=false}
}
function field(id,label,value,attrs,wide){return `<label class="dl-f${wide?' dl-wide':''}"><span>${label}</span><input id="${id}" value="${esc(value==null?'':value)}" ${attrs||''}></label>`}
const STAGES=[['Planned','',I.clip],['At factory','arrived',I.truck],['Loaded','loaded',I.box],['On the way','departed',I.road],['At site','siteArrived',I.pin],['Delivered','delivered',I.ok]];
function stepper(d){
 const order=STAGES.map(x=>x[0]),cur=Math.max(0,order.indexOf(d.status==='Closed'?'Delivered':d.status));const off=d.status==='Cancelled';
 const hm=v=>v?new Date(v).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 return `<ol class="dl-stepper${off?' off':''}" aria-label="Progress">${STAGES.map(([name,k,icon],i)=>{const st=off?'':i<cur?'done':i===cur?'now':'';const t=k&&(d.times||{})[k];
  const eta=k==='siteArrived'&&!t?etaOf(d):null;
  return `<li class="${st}"><i>${i<cur&&!off?I.ok:icon}</i><b>${name}</b><small>${t?esc(hm(t)):eta?'ETA '+esc(hm(eta)):(i===0&&d.date?esc(fmtDate(d.date)):'')}</small></li>`}).join('')}</ol>`}
function tabs(d){const ck=d.checklist||{done:0,total:8};const t=state.tab||(d.id?'photos':'details');
 const T=[['photos','Photos',`<em class="${ck.done===ck.total&&ck.total?'ok':''}">${ck.done}/${ck.total}</em>`],['details','Trip & vehicle',d.mismatch?`<em class="bad">!</em>`:''],
  ['times','Times',d.waiting&&d.waiting.chargeableHours?`<em class="warn">${d.waiting.chargeableHours} h</em>`:''],['load','Load',d.load&&d.load.summary&&d.load.summary.label?`<em>3D</em>`:''],['notes','Notes','']];
 return `<nav class="dl-tabs" role="tablist" aria-label="Delivery">${T.map(([k,l,b])=>`<button type="button" role="tab" id="dlTab_${k}" aria-controls="dlPanel_${k}" aria-selected="${t===k}" data-tab="${k}">${l}${b}</button>`).join('')}</nav>`}
function panel(k,html){const t=state.tab||(state.cur.id?'photos':'details');return `<section class="dl-tabpanel" role="tabpanel" id="dlPanel_${k}" aria-labelledby="dlTab_${k}" ${t===k?'':'hidden'}>${html}</section>`}
function paintEditor(){
 const d=state.cur,v=d.vehicle||{},L=d.links||{},o=state.options||{steps:[],vehicleTypes:[],statuses:[]};
 if(!d.id&&!state.tab)state.tab='details';
 const route=[d.from,d.to].filter(Boolean).join(' → ');
 app.innerHTML=`<header class="dl-head"><button type="button" class="dl-icon-btn" data-act="back" aria-label="Back to all deliveries" title="All deliveries">${I.back}</button>
  <div class="dl-head-title"><div class="dl-head-line"><h2>${esc(d.no||'New delivery')}</h2>${d.no?chip(d.status):''}</div><p>${esc(route||'Fill in the trip, then take the photos')}</p></div>
  <div class="dl-head-act"><span class="dl-pending" id="dlPending" hidden>${I.cloud}<span></span></span>
   ${d.id?`<button type="button" class="dl-btn dl-hide-sm" data-act="print">${I.print}<span>Report</span></button>`:''}
   <button type="button" class="dl-btn dl-primary" data-act="save">${I.ok}<span>${d.id?'Save':'Create delivery'}</span></button></div></header>
 ${d.id?stepper(d):''}
 <div class="dl-banners" id="dlBanners"></div>
 ${tabs(d)}
 ${panel('photos',`<div class="dl-panel"><div class="dl-panel-head"><div><h3>Photos</h3><p>Take each one with the phone. They are made small, stamped with the time and kept with this trip — with no signal they wait on the phone.</p></div><span id="dlChecks" class="dl-checks"></span></div>
   <div class="dl-steps" id="dlSteps"></div></div>`)}
 ${panel('details',`<div class="dl-panel dl-routepanel"><div class="dl-panel-head"><div><h3>Route</h3><p>Pick the places from the suggestions — the road distance and the driving time are worked out for you.</p></div></div>
  <div class="dl-fields">${field('dlFrom','From',d.from,'placeholder="Factory / pick-up — town, estate, port, postcode" data-place="from"')}${field('dlTo','To',d.to,'placeholder="Site / delivery address" data-place="to"')}</div>
  <div class="dl-routebox" data-routebox></div><div class="dl-eta" id="dlEta"></div></div>
 <div class="dl-two">
  <div class="dl-panel"><div class="dl-panel-head"><h3>Trip</h3></div><div class="dl-fields">
   ${field('dlDate','Date',d.date,'type="date"')}
   <label class="dl-f"><span>Status</span><select id="dlStatusSel">${(o.statuses||[]).map(s=>`<option${s===d.status?' selected':''}>${esc(s)}</option>`).join('')}</select></label>
   ${field('dlDo','DO no.',L.doNo,'placeholder="Delivery order number"')}
   ${field('dlProject','Project no.',L.projectNo,'placeholder="e.g. PB1234"')}
   ${field('dlWo','Work order',L.woNo,'list="dlWoList" placeholder="WO26-0001"')}<datalist id="dlWoList"></datalist>
   ${field('dlTrip','Request (trip)',L.tripLabel,'list="dlTripList" placeholder="Choose the request"')}<datalist id="dlTripList"></datalist>
   ${field('dlCargo','Cargo',d.cargo,'placeholder="What is carried"',true)}
  </div></div>
  <div class="dl-panel"><div class="dl-panel-head"><h3>Vehicle</h3></div><div class="dl-fields">
   ${field('dlOrdered','Ordered',d.ordered,'placeholder="e.g. High fence lorry 10T 24ft"',true)}
   <label class="dl-f"><span>Type that came</span><select id="dlType"><option value="">—</option>${(o.vehicleTypes||[]).map(t=>`<option${t===v.type?' selected':''}>${esc(t)}</option>`).join('')}</select></label>
   ${field('dlPlate','Number plate',v.plate,'placeholder="WXY 1234" autocapitalize="characters"')}
   ${field('dlFeet','Length (ft)',v.feet,'inputmode="decimal" placeholder="24"')}
   ${field('dlTonnes','Tonnes',v.tonnes,'inputmode="decimal" placeholder="10"')}
   <label class="dl-f" id="dlFenceF" ${v.type==='High fence lorry'?'':'hidden'}><span>Fence height (ft)</span><input id="dlFence" value="${esc(v.fenceFt==null?'':v.fenceFt)}" inputmode="decimal" placeholder="6"></label>
   ${field('dlHaulier','Haulier',v.haulier,'placeholder="Transport company"')}
   ${field('dlDriver','Driver',v.driver,'placeholder="Name"')}
   ${field('dlPhone','Driver phone',v.phone,'type="tel" inputmode="tel" placeholder="012-345 6789"')}
  </div><p class="dl-note">${I.shield}No identity-card numbers — the plate, the haulier and the driver's name and phone are enough.</p></div></div>`)}
 ${panel('times',`<div class="dl-two dl-two-times"><div class="dl-panel"><div class="dl-panel-head"><div><h3>Times</h3><p>Filled from the photos when empty — or press Now.</p></div></div>
   <ol class="dl-timeline">${TIME_LABELS.map(([k,l],i)=>`<li><i>${i+1}</i><label class="dl-f"><span>${l}</span><span class="dl-time-row"><input id="dlT_${k}" type="datetime-local" value="${esc((d.times||{})[k]||'')}"><button type="button" class="dl-btn dl-small" data-now="${k}">Now</button></span></label></li>`).join('')}</ol></div>
  <div class="dl-panel"><div class="dl-panel-head"><div><h3>Waiting</h3><p>Worked out from the times, not from the haulier's claim.</p></div></div>
   <div id="dlWaiting" class="dl-waiting"></div>${field('dlFree','Free hours at each place',d.freeHours==null?3:d.freeHours,'inputmode="decimal"')}</div></div>`)}
 ${panel('load',loadPanel(d))}
 ${panel('notes',`<div class="dl-panel"><div class="dl-panel-head"><h3>Notes</h3></div><textarea id="dlNotes" rows="4" placeholder="Anything to remember about this trip">${esc(d.notes||'')}</textarea>
  ${d.history&&d.history.length?`<h4 class="dl-sub">History</h4><ul class="dl-hist">${d.history.slice().reverse().slice(0,30).map(h=>`<li><time>${esc(String(h.at||'').replace('T',' ').slice(0,16))}</time><span>${esc(h.what)}</span><small>${esc(h.by)}</small></li>`).join('')}</ul>`:''}
  ${d.id?`<div class="dl-danger-zone">${d.status==='Cancelled'?`<span>This delivery is cancelled. Choose another status above to bring it back.</span>`:(d.photos||[]).length?`<span>It has photos, so it is kept — cancelling marks it Cancelled.</span><button type="button" class="dl-btn dl-danger" data-act="delete">${I.trash}Cancel this delivery</button>`:`<button type="button" class="dl-btn dl-danger" data-act="delete">${I.trash}Delete this delivery</button>`}</div>`:''}</div>`)}`;
 paintPhotos();paintTimes();paintChecks();paintBanners();paintPending();fillLists();attachPlaces();
}
// ── the route: places like a map app, the road distance and the driving time (bm_places.js, the same as Request) ──
const PL=()=>window.BMPlaces||null;
function slimRoute(r){return r?Object.assign({},r,{line:undefined,legs:r.legs?r.legs.map(l=>({mode:l.mode,km:l.km})):undefined}):null}
function attachPlaces(){
 const P=PL();if(!P)return;const d=state.cur;
 for(const [id,k,gk] of [['#dlFrom','from','fromGeo'],['#dlTo','to','toGeo']]){const input=$(id,app);if(!input)continue;
  P.attach(input,{place:d[gk]||null,onPick:p=>{state.cur[k]=p.name;state.cur[gk]=p;state.cur.route=null;state.dirty=true;updateRoute()},
   onClear:()=>{state.cur[gk]=null;state.cur.route=null;state.full=null;paintRoute()}})}
 ensureGeo();
}
let geoTurn=0,routeTurn=0;
async function ensureGeo(){
 const P=PL(),d=state.cur;if(!P||!d)return;const turn=++geoTurn;let changed=false;
 for(const [k,gk,id] of [['from','fromGeo','#dlFrom'],['to','toGeo','#dlTo']]){
  if(d[gk]||!String(d[k]||'').trim())continue;
  const g=await P.resolve(d[k]);if(turn!==geoTurn||state.cur!==d)return;
  if(g){d[gk]=g;changed=true;const i=$(id,app);if(i&&i.value===d[k]){i._bmPlace=g;i._bmPicked=i.value;i.classList.add('bmp-picked')}}}
 if(d.fromGeo&&d.toGeo&&(changed||!state.full||state.full._for!==d.id))updateRoute(!changed&&d.route);else paintRoute();
}
async function updateRoute(keep){
 const P=PL(),d=state.cur;if(!P||!d)return;const a=d.fromGeo,b=d.toGeo,turn=++routeTurn;
 if(!a||!b){paintRoute();return}
 if(!keep){state.full=null;paintRoute()}
 let r;try{r=await P.route(a,b)}catch(_){return}
 if(turn!==routeTurn||state.cur!==d||d.fromGeo!==a||d.toGeo!==b)return;
 state.full=Object.assign({},r,{_for:d.id});const old=JSON.stringify(slimRoute(d.route)||{});d.route=slimRoute(r);paintRoute();paintEta();
 if(d.id&&!keep&&JSON.stringify(d.route)!==old&&!r.estimated)save(true);       // keep the distance with the delivery
}
function paintRoute(){
 const P=PL(),box=$('[data-routebox]',app),d=state.cur;if(!box||!P||!d)return;
 if(d.fromGeo&&d.toGeo){const r=state.full||(d.route?Object.assign({},d.route):null);box.innerHTML=P.routeCard(r,d.fromGeo,d.toGeo,{w:900,h:360,dark:P.isDark(box)});const c=box.querySelector('.bmp-card');if(c&&P.isDark(box))c.classList.add('dark');P.fit(box)}
 else{const miss=[!d.fromGeo&&'From',!d.toGeo&&'To'].filter(Boolean).join(' and ');
  box.innerHTML=`<div class="dl-route-hint">${I.pin}<div><b>Distance and driving time</b><span>Pick ${miss} from the suggestions (town, port, industrial area, estate or postcode) and the map shows the road, the kilometres and how long the lorry takes.</span></div></div>`}
 paintEta();
}
const dur=m=>{m=Math.round(m||0);const h=Math.floor(m/60),mm=m%60;return h?h+' h'+(mm?' '+mm+' min':''):mm+' min'};
function etaOf(d){const r=d.route||state.full;if(!r||r.lorryMin==null)return null;const t=d.times||{};const from=t.departed||t.loaded;if(!from)return null;
 const at=new Date(new Date(from).getTime()+(r.lorryMin||0)*60000);return isNaN(at)?null:at}
function paintEta(){const el=$('#dlEta',app),d=state.cur;if(!el||!d)return;const r=d.route||state.full;
 if(!r||r.km==null){el.innerHTML='';return}
 const eta=etaOf(d),t=d.times||{},f=x=>x.toLocaleString('en-GB',{weekday:'short',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});
 const parts=[`<span>${I.road}<b>${Math.round(r.km).toLocaleString('en-GB')} km</b> by road${r.estimated?' (estimated)':''}</span>`,`<span>${I.clock}<b>≈ ${dur(r.lorryMin)}</b> by lorry, without stops</span>`];
 if(t.siteArrived)parts.push(`<span class="ok">${I.ok}Arrived ${esc(f(new Date(t.siteArrived)))}</span>`);
 else if(eta)parts.push(`<span class="eta">${I.pin}Expected at site <b>${esc(f(eta))}</b></span>`);
 else parts.push(`<span class="dl-faint">${I.pin}The expected arrival shows once the lorry has left the factory</span>`);
 el.innerHTML=parts.join('')}
function loadPanel(d){const s=d.load&&d.load.summary;
 const body=s&&s.label?`<div class="dl-load-card"><div class="dl-load-top">${I.cube}<div><b>${esc(s.label)}</b><span>${s.count} of ${s.total} packages · ${esc(String(s.kg>=1000?Math.round(s.kg/100)/10+' t':Math.round(s.kg)+' kg'))}</span></div><strong>${Math.round(s.spacePct)}%<small>space</small></strong></div>
   <span class="dl-bar"><i style="width:${Math.min(100,Math.round(s.spacePct))}%"></i></span>${(s.warn||[]).map(w=>`<p class="dl-load-warn">${I.warn}${esc(w)}</p>`).join('')}</div>`
  :`<div class="dl-emptybox small">${I.cube}<b>No load plan yet</b><span>See the lorry in 3D and how the packages of the packing list (or typed by hand) sit on it.</span></div>`;
 return `<div class="dl-panel"><div class="dl-panel-head"><div><h3>Load plan</h3><p>The lorry of this trip in 3D, with its packing list.</p></div></div>${body}${loadLine(d)}
  <button type="button" class="dl-btn dl-primary dl-wide-btn" data-act="planner3d">${I.cube}View the lorry and load in 3D</button></div>`}
function loadLine(d){return ''}
// the 3D load planner (bm3d.js + lorry_3d.js + lorry_studio.js), loaded the first time it is opened
let studio=null;
function loadStudio(){if(studio)return studio;
 studio=new Promise((ok,bad)=>{const l=document.createElement('link');l.rel='stylesheet';l.href='lorry_studio.css?v=1C59';document.head.append(l);
  const files=[...(window.BM3D?[]:['bm3d.js']),...(window.BMLorry?[]:['bm_lorry.js?v=1C59']),'lorry_3d.js?v=1C59','lorry_studio.js?v=1C59'];let i=0;
  const next=()=>{if(i>=files.length){ok(window.BMLorryStudio);return}const s=document.createElement('script');s.src=files[i++];s.async=false;s.onload=next;
   s.onerror=()=>{studio=null;bad(new Error('The 3D planner could not load — check the connection'))};document.body.append(s)};next()});
 return studio}
async function openPlanner(fromDelivery){
 try{await loadStudio()}catch(e){toast(e.message,true);return}
 if(!fromDelivery){BMLorryStudio.open({title:'Load planner',subtitle:'Choose a lorry and a packing list to see how it loads',vehicle:{type:'Open lorry',tonnes:10,feet:24}});return}
 const d=readForm(),v=d.vehicle||{},ld=d.load||{},lv=ld.vehicle||{};
 const has=v.type||v.feet||v.tonnes;
 const veh=has?{type:v.type==='Other'?'':v.type,feet:v.feet,tonnes:v.tonnes,fenceFt:v.fenceFt,text:d.ordered}:(lv.type||lv.feet?lv:{text:d.ordered||'10T 24ft'});
 BMLorryStudio.open({title:(d.no||'New delivery')+(d.links&&d.links.doNo?' · '+doLabel(d.links.doNo):''),subtitle:[d.from,d.to].filter(Boolean).join(' → '),
  vehicle:Object.assign({},veh,{plate:v.plate,haulier:v.haulier}),doNo:(d.links&&d.links.doNo)||'',load:ld,
  onSave:async load=>{if(!state.cur.id)await save(true);if(!state.cur.id)throw new Error('Save the delivery first');
   const j=await post('/api/deliveries',{id:state.cur.id,updatedAt:state.cur.updatedAt,load});state.cur=merge(j.delivery);paintEditor()}})}
// the progress, the tab counters and the warnings follow a new photo without touching what is being typed
function refreshHead(){const d=state.cur;if(!d||!app.querySelector('.dl-head'))return;
 const st=$('.dl-stepper',app);if(st&&d.id)st.outerHTML=stepper(d);
 const tb=$('.dl-tabs',app);if(tb)tb.outerHTML=tabs(d);
 const h=$('.dl-head-line',app);if(h&&d.no)h.innerHTML=`<h2>${esc(d.no)}</h2>${chip(d.status)}`;
 paintBanners()}
function paintBanners(){
 const d=state.cur,el=$('#dlBanners',app);if(!el)return;const out=[];
 if(d.mismatch)out.push(`<div class="dl-banner bad">${I.warn}<div><b>Not the vehicle ordered</b><span>${esc(d.mismatch)}. Check it before the haulier's invoice is paid at the ordered rate.</span></div></div>`);
 const ck=d.checklist;if(['Delivered','Closed'].includes(d.status)&&ck&&ck.missing&&ck.missing.length)out.push(`<div class="dl-banner warn">${I.cam}<div><b>Delivered, ${ck.missing.length} photo${ck.missing.length>1?'s':''} missing</b><span>${esc(ck.missing.join(' · '))}</span></div></div>`);
 el.innerHTML=out.join('');
}
function paintChecks(){const el=$('#dlChecks',app);if(!el)return;const ck=state.cur.checklist||{done:0,total:8};
 el.innerHTML=`${ring(ck.done,ck.total)}<span><b>${ck.done} of ${ck.total}</b> required</span>`}
function paintTimes(){
 const d=state.cur;for(const [k] of TIME_LABELS){const el=$('#dlT_'+k,app);if(el&&document.activeElement!==el)el.value=(d.times||{})[k]||''}
 paintEta();
 const w=d.waiting,el=$('#dlWaiting',app);if(!el)return;
 if(!w||(w.factoryHours==null&&w.siteHours==null)){el.innerHTML=`<div class="dl-emptybox small">${I.clock}<span>Shown when the arrival and leaving times are in.</span></div>`;return}
 const part=(label,h,over)=>h==null?'':`<div class="dl-wait${over?' over':''}"><span>${label}</span><b>${h} h</b><em>${over?over+' h over':'within the free hours'}</em></div>`;
 el.innerHTML=part('At the factory',w.factoryHours,w.factoryOver)+part('At the site',w.siteHours,w.siteOver)+(w.chargeableHours?`<div class="dl-wait total"><span>Waiting a haulier may charge</span><b>${w.chargeableHours} h</b></div>`:'');
}
function paintPhotos(){
 const d=state.cur,el=$('#dlSteps',app);if(!el)return;const steps=(state.options&&state.options.steps)||[];
 const row=(s,n)=>{
  const ps=(d.photos||[]).filter(p=>p.step===s.key),canPdf=['pod','other','damage'].includes(s.key),done=ps.length>0;
  return `<div class="dl-step${done?' done':''}${s.required?'':' opt'}"><div class="dl-step-main"><i class="dl-step-n">${done?I.ok:(s.required?n:'+')}</i>
   <div class="dl-step-text"><b>${esc(s.label)}</b><span>${esc(s.hint)}</span></div>
   <div class="dl-step-act"><label class="dl-btn dl-cam" title="Take a photo">${I.cam}<span>${done?'Add':'Take photo'}</span><input type="file" accept="image/*" capture="environment" data-step="${s.key}" hidden></label>
   <label class="dl-icon-btn" title="${canPdf?'Choose a photo or a PDF':'Choose from the gallery'}" aria-label="${canPdf?'Choose a photo or a PDF':'Choose from the gallery'}">${canPdf?I.file:I.gallery}<input type="file" accept="${canPdf?'image/*,application/pdf':'image/*'}" multiple data-step="${s.key}" hidden></label></div></div>
   ${ps.length?`<div class="dl-thumbs">${ps.map(p=>thumb(d,p,s.key)).join('')}</div>`:''}</div>`};
 const req=steps.filter(s=>s.required),opt=steps.filter(s=>!s.required);
 el.innerHTML=req.map((s,i)=>row(s,i+1)).join('')+(opt.length?`<h4 class="dl-sub">If needed</h4>`+opt.map(s=>row(s,0)).join(''):'');
}
function thumb(d,p,step){
 const src='/api/deliveries/'+d.id+'/photo/'+p.id;
 const ai=p.ai&&(p.ai.plate||p.ai.doNumber)?`<span class="dl-ai">${I.ai}${esc([p.ai.plate,p.ai.doNumber?'DO '+p.ai.doNumber:''].filter(Boolean).join(' · '))}</span>`:'';
 const when=p.takenAt?new Date(p.takenAt).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 return `<figure class="dl-thumb"><a href="${src}" target="_blank" rel="noopener" title="Open">${`<img src="${src}?thumb=1" alt="${esc(step)} ${p.type==='application/pdf'?'PDF':'photo'}" loading="lazy">`}${p.type==='application/pdf'?'<span class="dl-pdf">PDF</span>':''}</a>
  <figcaption>${esc(when)}${ai}</figcaption>
  <div class="dl-thumb-act">${['arrival','pod'].includes(step)?`<button type="button" class="dl-icon" data-read="${p.id}" title="Read the ${step==='pod'?'DO number':'number plate'} with AI" aria-label="Read with AI">${I.ai}</button>`:''}
  <button type="button" class="dl-icon" data-del="${p.id}" title="Remove this photo" aria-label="Remove">${I.x}</button></div></figure>`;
}
async function aiRead(dlId,photoId,quiet){
 try{const j=await post('/api/deliveries/'+dlId+'/photo/'+photoId+'/read',quiet?{auto:1}:{});if(!j.read)return;
  if(state.cur&&state.cur.id===dlId){state.cur=merge(j.delivery);paintEditor()}
  if(!quiet||j.filled&&j.filled.length)toast(j.filled&&j.filled.length?'AI filled in: '+j.filled.join(', ')+' — check it':'AI read: '+([j.read.plate,j.read.doNumber].filter(Boolean).join(' · ')||'nothing clear'))}
 catch(e){if(!quiet)toast(e.message,true)}
}
function printReport(){
 const d=state.cur;if(!d||!d.id)return;const v=d.vehicle||{},L=d.links||{},w=d.waiting||{};const steps=(state.options&&state.options.steps)||[];
 const rows=[['Date',d.date],['Request',L.tripLabel],['Work order',L.woNo],['Project',L.projectNo],['DO no.',L.doNo],['From',d.from],['To',d.to],['Cargo',d.cargo],['Vehicle ordered',d.ordered],
  ['Vehicle that came',[v.type,v.feet?v.feet+'ft':'',v.tonnes?v.tonnes+'T':'',v.fenceFt?'fence '+v.fenceFt+'ft':''].filter(Boolean).join(' · ')],['Plate',v.plate],['Haulier',v.haulier],['Driver',[v.driver,v.phone].filter(Boolean).join(' · ')]];
 const times=TIME_LABELS.map(([k,l])=>[l,String((d.times||{})[k]||'').replace('T',' ')]);
 const win=window.open('','_blank');if(!win){toast('Allow pop-ups to print the report',true);return}
 const photos=steps.map(s=>(d.photos||[]).filter(p=>p.step===s.key).map(p=>`<figure><img src="/api/deliveries/${d.id}/photo/${p.id}${p.type==='application/pdf'?'?thumb=1':''}"><figcaption>${esc(s.label)} · ${esc(String(p.takenAt||'').replace('T',' ').slice(0,16))}</figcaption></figure>`).join('')).join('');
 win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(d.no)} delivery report</title><style>
  body{font:12px/1.45 Inter,'Segoe UI',Arial,sans-serif;color:#111;margin:18mm}h1{font-size:20px;margin:0 0 2px}.sub{color:#555;margin:0 0 12px}
  table{border-collapse:collapse;width:100%;margin:8px 0 12px}td{border:1px solid #ccc;padding:4px 7px;vertical-align:top}td:first-child{width:34%;color:#444;background:#f6f6f6}
  .warn{border:1px solid #c33;background:#fdecec;padding:6px 9px;margin:8px 0}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
  figure{margin:0;break-inside:avoid}img{width:100%;height:150px;object-fit:cover;border:1px solid #ddd}figcaption{font-size:10.5px;color:#444}
  @media print{body{margin:10mm}}</style></head><body><h1>Delivery ${esc(d.no)}</h1><p class="sub">${esc(d.status)} · printed ${esc(new Date().toLocaleString())}</p>
  ${d.mismatch?`<div class="warn">Vehicle not as ordered — ${esc(d.mismatch)}</div>`:''}
  <table>${rows.filter(r=>r[1]).map(r=>`<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td></tr>`).join('')}</table>
  <table>${times.map(r=>`<tr><td>${esc(r[0])}</td><td>${esc(r[1]||'—')}</td></tr>`).join('')}${w.chargeableHours?`<tr><td>Waiting over the free hours</td><td>${esc(w.chargeableHours)} h (free ${esc(w.freeHours)} h at each place)</td></tr>`:''}</table>
  <div class="grid">${photos}</div><script>window.onload=()=>setTimeout(()=>print(),400)<\/script></body></html>`);
 win.document.close();
}
function toast(msg,bad){let t=$('.dl-toast',app);if(!t){t=document.createElement('div');t.className='dl-toast';t.setAttribute('role','status');app.append(t)}
 t.textContent=msg;t.classList.toggle('dl-toast-bad',!!bad);t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),bad?6000:3000)}

// ── events ──────────────────────────────────────────────────────────────────────────────────────────────────────
function bind(){
 app.addEventListener('click',async e=>{
  const tb=e.target.closest('[data-tab]');if(tb){state.tab=tb.dataset.tab;$$('.dl-tabs [data-tab]',app).forEach(b=>b.setAttribute('aria-selected',String(b===tb)));$$('.dl-tabpanel',app).forEach(p=>p.hidden=p.id!=='dlPanel_'+state.tab);return}
  const gb=e.target.closest('[data-group]');if(gb&&!state.cur){state.group=gb.dataset.group;paintList();return}
  const ra=e.target.closest('[data-row]');
  if(ra&&!state.cur){const id=ra.dataset.id,x=state.list.find(r=>r.id===id);
   if(ra.dataset.row==='edit'){await open(id);state.tab='details';$$('.dl-tabs [data-tab]',app).forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab==='details')));$$('.dl-tabpanel',app).forEach(p=>p.hidden=p.id!=='dlPanel_details');return}
   if(ra.dataset.row==='dup'){duplicate(id);return}
   if(ra.dataset.row==='del'){if(await removeDelivery(x))loadList();return}
   return}
  const a=e.target.closest('[data-act],[data-open],[data-now],[data-read],[data-del]');if(!a)return;
  if(a.dataset.open){open(a.dataset.open);return}
  if(a.dataset.now){const el=$('#dlT_'+a.dataset.now,app);const n=new Date(),p=x=>String(x).padStart(2,'0');
   el.value=`${n.getFullYear()}-${p(n.getMonth()+1)}-${p(n.getDate())}T${p(n.getHours())}:${p(n.getMinutes())}`;state.dirty=true;if(state.cur.id)save(true);return}
  if(a.dataset.read){aiRead(state.cur.id,a.dataset.read,false);return}
  if(a.dataset.del){if(!(await confirmRemove()))return;try{const j=await post('/api/deliveries/'+state.cur.id+'/photo/'+a.dataset.del+'/delete');state.cur=merge(j.delivery);paintEditor()}catch(err){toast(err.message,true)}return}
  const act=a.dataset.act;
  if(act==='new'){state.cur=blank();state.full=null;state.dirty=false;state.tab='details';paintEditor();loadLinks();return}
  if(act==='back'){if(state.dirty&&state.cur.id)await save(true);state.cur=null;state.tab='';paintList();loadList();try{app.scrollIntoView({block:'start'})}catch(_){}return}
  if(act==='save'){save();return}
  if(act==='print'){printReport();return}
  if(act==='planner'){openPlanner(false);return}
  if(act==='planner3d'){openPlanner(true);return}
  if(act==='csv'){downloadCsv();return}
  if(act==='delete'){if(state.dirty)await save(true);const c=state.cur,x={id:c.id,no:c.no,photos:(c.photos||[]).length,updatedAt:c.updatedAt};
   if(await removeDelivery(x)){if(x.photos){open(c.id)}else{state.cur=null;state.tab='';paintList();loadList()}}}
 });
 app.addEventListener('change',e=>{
  const f=e.target.closest('input[type=file][data-step]');
  if(f){const files=[...(f.files||[])];f.value='';if(files.length)addFiles(f.dataset.step,files);return}
  if(e.target.id==='dlType'){const f=$('#dlFenceF',app);if(f)f.hidden=e.target.value!=='High fence lorry'}
  if(e.target.id==='dlSort'){state.sort=e.target.value;try{localStorage.setItem('bm_dl_sort',state.sort)}catch(_){}paintList();$('#dlSort',app)?.focus();return}
  if(e.target.id==='dlStatusSel')state.statusTouched=true;
  if(e.target.id==='dlTrip'){const t=state.trips.find(x=>tripLabel(x)===e.target.value);if(t){
    if(!val('#dlFrom'))$('#dlFrom',app).value=t.origin||'';if(!val('#dlTo'))$('#dlTo',app).value=t.destination||'';
    if(!val('#dlOrdered'))$('#dlOrdered',app).value=tripOrdered(t);if(!val('#dlProject')&&t.project)$('#dlProject',app).value=t.project;
    state.cur.links=Object.assign({},state.cur.links,{tripId:t.id});
    if(t.originGeo&&t.destinationGeo&&!state.cur.fromGeo&&!state.cur.toGeo){state.cur.from=t.origin;state.cur.to=t.destination;state.cur.fromGeo=t.originGeo;state.cur.toGeo=t.destinationGeo;$('#dlFrom',app).value=t.origin||'';$('#dlTo',app).value=t.destination||'';attachPlaces();updateRoute()}}}
  if(e.target.id==='dlWo'){const w=state.orders.find(x=>x.woNo===e.target.value);if(w){state.cur.links=Object.assign({},state.cur.links,{woId:w.id});
    if(!val('#dlProject')&&(w.projects||[]).length)$('#dlProject',app).value=w.projects[0];if(!val('#dlHaulier')&&w.supplier)$('#dlHaulier',app).value=w.supplier}}
  if(app.querySelector('.dl-head'))state.dirty=true;
 });
 app.addEventListener('input',e=>{if(e.target.id==='dlSearch'){state.filter=e.target.value;const pos=e.target.selectionStart;paintList();const s=$('#dlSearch',app);s.focus();try{s.setSelectionRange(pos,pos)}catch(_){}}
  else if(app.querySelector('.dl-head'))state.dirty=true});
}
function confirmRemove(){return ask({title:'Remove this photo?',body:'It leaves the photo steps; the delivery history still records it.',ok:'Remove',okClass:'dl-danger-btn',icon:I.trash,tone:'bad'}).then(v=>v==='ok')}

function mount(el){
 app=el;app.className='dl-app';bind();try{const s=localStorage.getItem('bm_dl_sort');if(SORTS.some(x=>x[0]===s))state.sort=s}catch(_){}
 app.innerHTML=top()+'<p class="dl-empty">Loading…</p>';
 loadList();Q.all().then(x=>{state.pending=x.length;paintPending();if(x.length)sendQueue()});
}
async function go(msg){
 // 1C60: Search (Ctrl K) opens one delivery by its id
 if(msg&&msg.id){if(state.cur&&state.dirty&&state.cur.id)await save(true);return open(msg.id)}
 if(msg&&msg.create){state.cur=blank();state.full=null;state.dirty=false;state.tab='details';paintEditor();loadLinks();return}
 // from a Work Order or a Request: open its delivery, or start one filled in from it
 await Promise.all([loadLinks(),state.list.length?null:loadList()]);
 const match=state.list.find(x=>(msg.tripId&&x.tripId===msg.tripId)||(msg.woNo&&x.woNo===msg.woNo));
 if(match){open(match.id);return}
 const b=blank();
 if(msg.woNo){const w=state.orders.find(x=>x.woNo===msg.woNo)||{};b.links={woNo:msg.woNo,woId:w.id||'',projectNo:(w.projects||[])[0]||''};b.vehicle={haulier:w.supplier||''}}
 if(msg.tripId){const t=state.trips.find(x=>x.id===msg.tripId);if(t){b.links=Object.assign(b.links,{tripId:t.id,tripLabel:tripLabel(t),projectNo:t.project||''});b.from=t.origin||'';b.to=t.destination||'';b.ordered=tripOrdered(t);if(t.originGeo&&t.destinationGeo){b.fromGeo=t.originGeo;b.toGeo=t.destinationGeo;b.route=t.route||null}}}
 state.cur=b;state.tab='details';paintEditor();
}
root.BMDeliveries={mount,go,refresh(){if(!state.cur)loadList()},exportCsv(){if(!state.list.length){toast('No delivery to export',true);return}downloadCsv()},_shrink:shrink};
})(window);
