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
 driver:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="2.5" width="12" height="19" rx="2.5"/><path d="M10.5 18.5h3"/><circle cx="12" cy="10" r="2.6"/><path d="M8.6 14.8c.8-1.3 2-2 3.4-2s2.6.7 3.4 2"/></svg>',
 share:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.2 10.8 7.6-4.4M8.2 13.2l7.6 4.4"/></svg>',
 more:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/></svg>',
 map:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4 3 6.5v13L9 17l6 2.5 6-2.5v-13L15 6.5z"/><path d="M9 4v13M15 6.5v13"/></svg>',
 call:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>',
 chat:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20l1.3-3.9A8 8 0 1 1 8 19.1z"/><path d="M9 10h.01M12 10h.01M15 10h.01"/></svg>',
 link:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
 left:'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>',
 right:'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>',
 cal:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>',
 clipx:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.3 3.3 0 0 1 4.7 4.7L9.3 17a1.7 1.7 0 0 1-2.4-2.4L14.5 7"/></svg>',
 up:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 15 6-6 6 6"/></svg>',
 down2:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
 plus:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
 list:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/></svg>',
 note:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h10l4 4v12H5z"/><path d="M15 4v4h4M8.5 12h7M8.5 15.5h5"/></svg>',
 edit:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 copy:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg>',
 trash:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/></svg>',
 down:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
 cloud:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 18a4 4 0 0 1-.6-8 6 6 0 0 1 11.3 1.5A3.3 3.3 0 0 1 17.5 18z"/><path d="M12 11v5M9.5 13.5 12 11l2.5 2.5"/></svg>'
};
const TIME_LABELS=[['arrived','Arrived at factory'],['loaded','Loaded & secured'],['departed','Left the factory'],['siteArrived','Arrived at site'],['delivered','Unloaded / delivered']];
let app=null,state={list:[],options:null,cur:null,dirty:false,filter:'',group:'all',sort:'new',when:'any',tab:'',noteDraft:{},noteOpen:{},listEdit:null,trips:[],orders:[],pending:0,busy:false};

// ── the server ──────────────────────────────────────────────────────────────────────────────────────────────────
async function api(path,opts){
 const r=await fetch(path,Object.assign({credentials:'same-origin'},opts||{}));
 const j=await r.json().catch(()=>({}));
 if(!r.ok){const e=new Error(j.error||('HTTP '+r.status));e.status=r.status;throw e}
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
    if(state.cur&&state.cur.id===it.dlId&&j.delivery)applyLive(j.delivery,false);
    if(j.photo&&(it.step==='arrival'||it.step==='pod')&&it.autoRead)aiRead(it.dlId,j.photo.id,true);
   }catch(_){break}
  }
 }finally{sending=false;const left=await Q.all();state.pending=left.length;paintPending();if(!state.cur)loadList()}
}
addEventListener('online',()=>sendQueue());
setInterval(()=>{if(state.pending)sendQueue()},30000);

// a photo made small enough to send quickly: longest side 1600 px, JPEG — a few hundred KB
async function shrink(file,stamp){
 // 1C63: any proof — a photo (JPG, PNG, WebP, HEIC…) or a PDF; some phones and PCs give no file type, the name tells
 const nm=String(file.name||'').toLowerCase();
 if(file.type==='application/pdf'||(!file.type&&nm.endsWith('.pdf')))return file.type?file:new File([file],file.name||'file.pdf',{type:'application/pdf'});
 if(!/^image\//.test(file.type)&&!/\.(heic|heif|png|jpe?g|webp|gif|bmp|tiff?)$/.test(nm))throw new Error('Choose a photo (JPG, PNG…) or a PDF');
 let bmp;
 try{bmp=await createImageBitmap(file,{imageOrientation:'from-image'})}catch(_){
  bmp=await new Promise((ok,bad)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=()=>bad(new Error('This photo could not be opened here — send it as a JPG, PNG or PDF'));im.src=URL.createObjectURL(file)})}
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
 const d=state.cur;if(!d)return;if(!canEdit()){roSay();return}
 if(!d.id){await save(true);if(!state.cur.id)return}
 for(const f of files){
  try{
   if(f.size>40*1024*1024)throw new Error('That file is too large');
   const when=new Date(f.lastModified||Date.now()),stepName=stepLabel(state.cur,step);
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
 try{const j=await api('/api/deliveries');state.list=j.deliveries||[];state.options=j.options;if(j.stamp)state.listStamp=j.stamp;if(!state.cur)paintList()}
 catch(e){if(!state.cur)app.innerHTML=top()+'<p class="dl-empty">'+esc(e.message)+'</p>'}
}
const OPEN=x=>!['Delivered','Closed','Cancelled'].includes(x.status);
const GROUPS=[['all','All'],['open','Not delivered'],['done','Delivered'],['closed','Closed']];
const inGroup=(x,g)=>g==='all'||(g==='open'&&OPEN(x))||(g==='done'&&x.status==='Delivered')||(g==='closed'&&['Closed','Cancelled'].includes(x.status));
function top(){
 return `<header class="dl-top"><div class="dl-top-title"><span class="dl-eyebrow">${I.truck}Delivery log</span><h1>Deliveries</h1>
  <p>The lorry that came, its times and its photos — one record for every trip.</p></div>
  <div class="dl-top-act"><span class="dl-pending" id="dlPending" hidden>${I.cloud}<span></span></span>
  ${canStandard()?`<button type="button" class="dl-btn" data-act="numbering" title="How new deliveries are numbered — next: ${esc((state.options||{}).nextNumber||'')}">${I.list}<span>Numbering</span></button>`:''}
  <button type="button" class="dl-btn" data-act="planner">${I.cube}<span>Load planner</span></button>
  <button type="button" class="dl-btn dl-primary" data-act="new">${I.plus}<span>New delivery</span></button></div></header>`}
function stats(){
 const L=state.list,month=Date.now()-30*864e5;
 const open=L.filter(OPEN).length,done=L.filter(x=>x.status==='Delivered'&&Date.parse(x.date||'')>=month).length;
 const missing=L.filter(x=>!OPEN(x)&&x.status!=='Cancelled'&&x.checklist&&x.checklist.done<x.checklist.total).length,mism=L.filter(x=>x.mismatch).length;
 const tile=(n,label,icon,cls)=>`<div class="dl-stat ${cls||''}"><i>${icon}</i><div><b>${n}</b><span>${label}</span></div></div>`;
 return `<div class="dl-stats">${tile(open,'Not delivered yet',I.truck,'')}${tile(done,'Delivered · 30 days',I.ok,'good')}${tile(missing,'Photos missing',I.cam,missing?'warn':'')}${tile(mism,'Not as ordered',I.warn,mism?'bad':'')}</div>`}
const SORTS=[['new','Newest'],['old','Oldest'],['status','Status'],['photos','Missing photos']];
const ST_ORDER=['At site','On the way','Loaded','At factory','Planned','Delivered','Closed','Cancelled'];
function sorted(rows){const k=state.sort||'new',d=x=>String(x.date||'')+String(x.no||'');
 const by={new:(a,b)=>d(b).localeCompare(d(a)),old:(a,b)=>d(a).localeCompare(d(b)),
  status:(a,b)=>ST_ORDER.indexOf(a.status)-ST_ORDER.indexOf(b.status)||d(b).localeCompare(d(a)),
  photos:(a,b)=>((b.checklist||{}).total-(b.checklist||{}).done)-((a.checklist||{}).total-(a.checklist||{}).done)||d(b).localeCompare(d(a))}[k];
 return rows.slice().sort(by)}
const WHENS=[['any','Any date'],['today','Today'],['week','This week'],['month','This month'],['30','Last 30 days']];
function inWhen(x){const k=state.when||'any';if(k==='any')return true;const d=String(x.date||'').slice(0,10);if(!d)return false;
 const now=new Date(),iso=t=>`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`,today=iso(now);
 if(k==='today')return d===today;
 if(k==='week'){const m=new Date(now);m.setDate(now.getDate()-((now.getDay()+6)%7));const e=new Date(m);e.setDate(m.getDate()+6);return d>=iso(m)&&d<=iso(e)}   // 1D21: Monday to Sunday — what is planned for tomorrow is this week too
 if(k==='month')return d.slice(0,7)===today.slice(0,7);
 if(k==='30'){const m=new Date(now);m.setDate(now.getDate()-30);return d>=iso(m)}
 return true}
// 1C69: the search reads routes and dates like the Jobs page — "from subang to sibu", "jan to dec", "last week" …
const dlRec=x=>({origin:x.from||'',destination:x.to||'',date:localDay(x.date||x.createdAt),
  text:[x.no,x.projectNo,projOfLinks(x).join(' '),x.doNo,x.woNo,x.tripLabel,x.from,x.to,x.plate,x.haulier,x.type,x.status]});
let SSD={P:null,back:0};
function visibleRows(){const q=state.filter.toLowerCase().trim(),g=state.group||'all',words=q?q.split(/\s+/):[];
 const base=state.list.filter(x=>inGroup(x,g)&&inWhen(x));SSD={P:null,back:0};
 if(q&&window.BMSmartSearch){const r=window.BMSmartSearch.filter(base,state.filter,dlRec,{own:'delivery'});SSD={P:r.P,back:r.back};return sorted(r.rows)}
 return sorted(base.filter(x=>(!words.length||(t=>words.every(w=>t.includes(w)))([x.no,x.projectNo,projOfLinks(x).join(' '),x.doNo,x.woNo,x.tripLabel,x.from,x.to,x.plate,x.haulier,x.type,x.status].join(' ').toLowerCase()))))}
function paintList(){
 const g=state.group||'all';
 const rows=visibleRows();
 const count=k=>state.list.filter(x=>inGroup(x,k)&&inWhen(x)).length;
 app.innerHTML=top()+stats()+`<section class="dl-panel dl-listpanel"><div class="dl-tools">
  <label class="dl-search">${I.search}<span class="sr">Search</span><input type="search" id="dlSearch" value="${esc(state.filter)}" placeholder="DL no., DO, plate, haulier, or “subang to sibu”…" autocomplete="off"></label>
  <div class="dl-seg" role="tablist" aria-label="Show">${GROUPS.map(([k,l])=>`<button type="button" role="tab" aria-selected="${g===k}" data-group="${k}">${l}<em>${count(k)}</em></button>`).join('')}</div>
  <div class="dl-tools-end"><label class="dl-sort dl-when"><span class="sr">Date</span><select id="dlWhen">${WHENS.map(([k,l])=>`<option value="${k}"${(state.when||'any')===k?' selected':''}>${l}</option>`).join('')}</select></label><label class="dl-sort"><span class="sr">Sort</span><select id="dlSort">${SORTS.map(([k,l])=>`<option value="${k}"${(state.sort||'new')===k?' selected':''}>${l}</option>`).join('')}</select></label>
  <button type="button" class="dl-icon-btn" data-act="csv" title="Download this list (CSV, opens in Excel)" aria-label="Download this list as CSV"${rows.length?'':' disabled'}>${I.down}</button></div></div>
  ${window.BMSmartSearch&&SSD.P?window.BMSmartSearch.chips(SSD.P,SSD.back):''}
  ${rows.length?`<div class="dl-table" role="table" aria-label="Deliveries"><div class="dl-row dl-row-head" role="row"><span role="columnheader">Delivery</span><span role="columnheader">Route</span><span role="columnheader">Vehicle</span><span role="columnheader">References</span><span role="columnheader">Photos</span><span role="columnheader">Status</span><span role="columnheader">Last change</span><span role="columnheader" class="c-act-h">Actions</span></div>${rows.map(card).join('')}</div>
   <p class="dl-foot">${rows.length} of ${state.list.length} deliver${state.list.length===1?'y':'ies'}${state.filter?` · matching “${esc(state.filter)}”`:''}${(state.when||'any')!=='any'?` · ${esc((WHENS.find(w=>w[0]===state.when)||[])[1]||'')}`:''}</p>`
   :`<div class="dl-emptybox">${I.truck}<b>${state.list.length?'No delivery matches':'No deliveries yet'}</b><span>${state.list.length?'Try another word, another date, or show all.':'Start one when a lorry is booked — here, or with “Plan the delivery” on a work order.'}</span>${state.list.length?'':`<button type="button" class="dl-btn dl-primary" data-act="new">${I.plus}New delivery</button>`}</div>`}</section>`;
 paintPending();
}
function chip(status){const k={'Planned':'plan','At factory':'go','Loaded':'go','On the way':'go','At site':'go','Delivered':'done','Closed':'done','Cancelled':'off'}[status]||'plan';return `<span class="dl-chip dl-chip-${k}"><i></i>${esc(status)}</span>`}
function ring(done,total){const c=2*Math.PI*9,k=total?done/total:0;return `<svg class="dl-ring${done===total&&total?' ok':''}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="9" class="fg" stroke-dasharray="${(c*k).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 12 12)"/></svg>`}
const hh=h=>{h=+h||0;return h>=10?Math.round(h):Math.round(h*10)/10};   // 1C61: 139.52 h → 140 h, 2.25 h → 2.3 h
const doLabel=v=>!v?'':/^D\/?O\b/i.test(String(v))?String(v):'DO '+v;
function fmtDate(d){if(!d)return '';const t=new Date(d+'T00:00:00');return isNaN(t)?d:t.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'})}
/* 1C79: no project no. written on the delivery — the one of its work order (its projects), else of its request */
function projOfLinks(x){const w=x.woNo?state.orders.find(o=>o.woNo===x.woNo):null;if(w&&(w.projects||[]).length)return w.projects;
 const t=x.tripId?state.trips.find(o=>o.id===x.tripId||o.tripNo===x.tripId):null;return t&&t.project?[t.project]:[]}
function card(x){
 const ck=x.checklist||{done:0,total:0};
 const J=x.jobs&&x.jobs.count>1?x.jobs:null;
 const refs=J?J.jobs.map(j=>[j.project||j.wo||j.doNo||'Job',j.share!=null?j.share+' %':''].filter(Boolean).join(' · ')):[doLabel(x.doNo),x.woNo].filter(Boolean);   // 1C79: the project no. stands under the DL no. now
 // 1C60: a row (not one big button) so it can hold its own actions; the number is the keyboard way in
 return `<div class="dl-row dl-card" role="row" data-open="${esc(x.id)}">
  <span class="c-no" role="cell"><button type="button" class="dl-open" data-open="${esc(x.id)}" aria-label="Open ${esc(x.no)}">${esc(x.no)}</button>${(()=>{const pj=[...new Set((J?J.jobs.map(j=>j.project):[x.projectNo]).concat(J||x.projectNo?[]:projOfLinks(x)).map(v=>String(v||'').trim()).filter(Boolean))];   // 1C79: the project no. under the DL no. (the date is in the tooltip)
   return pj.length?`<small class="c-proj" title="Project ${esc(pj.join(', '))}${x.date?' · '+esc(fmtDate(x.date)):''}">${esc(pj.slice(0,2).join(', '))}${pj.length>2?` +${pj.length-2}`:''}</small>`:`<small class="c-proj none" title="No project no. yet${x.date?' · '+esc(fmtDate(x.date)):''}">No project no.</small>`})()}</span>
  <span class="c-route"><b>${esc(x.from||'—')}</b><small>${I.arrow}<span class="dl-ell">${esc(x.to||'—')}</span>${x.km!=null?`<em class="dl-km">· ${Math.round(x.km).toLocaleString('en-GB')} km</em>`:''}</small></span>
  <span class="c-veh">${x.plate?`<b class="dl-plate">${esc(x.plate)}</b>`:''}<small>${esc([x.type,x.haulier].filter(Boolean).join(' · ')||'Not recorded yet')}</small></span>
  <span class="c-ref">${J?`<em class="dl-mini jobs" title="${esc(J.count+' jobs on this lorry, shared '+J.label+(x.drops>1?' · '+x.drops+' drops':''))}">${I.box}${J.count} jobs${x.drops>1?' · '+x.drops+' drops':''}</em>`:''}${refs.length?refs.map(r=>`<small>${esc(r)}</small>`).join(''):'<small class="dl-faint">—</small>'}</span>
  <span class="c-ph">${ring(ck.done,ck.total)}<small>${ck.done}/${ck.total}</small>${x.notes?`<em class="dl-mini note" title="${x.notes} note${x.notes>1?'s':''} on the photos">${I.note}${x.notes}</em>`:''}${x.driverNotes?`<em class="dl-mini note drv" title="${x.driverNotes} note${x.driverNotes>1?'s':''} from the driver">${I.truck}${x.driverNotes}</em>`:''}${x.pod?`<em class="dl-mini ok" title="Signed DO / POD kept">POD</em>`:''}</span>
  <span class="c-st">${chip(x.status)}${x.driverLink?`<em class="dl-mini drv" title="A driver link is on — the driver can send photos and times">${I.driver}</em>`:''}${x.mismatch?`<em class="dl-mini bad" title="${esc(x.mismatch)}">${I.warn}</em>`:''}${x.chargeableHours?`<em class="dl-mini warn" title="${x.chargeableHours} h of waiting over the free hours">${hh(x.chargeableHours)} h</em>`:''}</span>
  <span class="c-who" role="cell">${x.createdBy||x.updatedBy?`<small class="dl-who" title="${esc(whoTitle(x))}">${whoShort(x).map(t=>`<span>${esc(t)}</span>`).join('')}</small>`:'<small class="dl-faint">—</small>'}</span>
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
// 1C63: a link for the driver — only this delivery's photos and times, no account, nothing else of the system; the
// office stops it (or it stops by itself), and hears by e-mail and the bell what the driver sends
function driverLinkDialog(made){
 const d=state.cur;if(!d||!d.id)return;const L=d.driverLink&&d.driverLink.active?d.driverLink:null,v=d.vehicle||{};
 const m=document.createElement('div');m.className='dl-ask';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-labelledby','dlDrT');
 const fmt=x=>x?new Date(x).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 const sees=`<ul class="dl-dr-list"><li><b>The driver sees</b> only this delivery: its number, date, route and plate, the photo list and the times.</li>
  <li><b>The driver can</b> take or attach photos and press <i>Now</i> for each time (with the place). Not what the office filled in, not the photos of others.</li>
  <li><b>Never shown:</b> prices, DO, project, work order, haulier, phone numbers, notes, other deliveries, any menu.</li>
  <li><b>Only the driver:</b> the first time, the driver types their name and this phone number. Then only that phone opens it — forwarded to anyone else, it shows nothing.</li>
  <li><b>You hear</b> what the driver sends — in the bell and by e-mail.</li></ul>`;
 let body;
 if(made){const url=made.url||location.origin+made.path,wa=waNumber(v.phone);
  body=`<h3 id="dlDrT">Send this link to the driver</h3><p>Only this delivery's photos and times open with it. Keep it to the driver — anyone with the link can add photos to this delivery.</p>
   <div class="dl-dr-url"><input readonly value="${esc(url)}" aria-label="Driver link" id="dlDrUrl"><button type="button" class="dl-btn" data-dr="copy" disabled>${I.copy}<span>Copy</span></button></div>
   <p class="dl-dr-check wait" id="dlDrCheck">${I.cloud||''}<span>Checking that the link opens…</span></p>
   <div class="dl-dr-go"><a class="dl-btn dl-primary is-off" data-dr-wa href="#" target="_blank" rel="noopener noreferrer" aria-disabled="true">${I.share}<span>WhatsApp ${esc(wa?(v.driver||'the driver'):'')}</span></a>
    <a class="dl-btn is-off" data-dr-see href="#" target="_blank" rel="noopener noreferrer" aria-disabled="true">${I.driver}<span>See what the driver sees</span></a></div>
   <div id="dlDrWarn"></div>
   <p class="dl-faint"><b>Only the driver:</b> the first time, the driver types their name and ${made.link&&made.link.checkPhone?'the phone number '+esc(made.link.checkPhone):'their phone number'}; then it opens only on that phone. Whoever opens the link — also here, signed in to BoilerMech — is asked the name and phone number first; the device that signs in keeps it. To look without signing in, use <b>See what the driver sees</b>. Works until ${esc(fmt(made.link&&made.link.expiresAt))}${made.link&&made.link.autoStop?', and stops 2 hours after the delivery is Delivered':''}. The link is shown only now; if it is lost, make a new one (the old one stops).</p>
   <div class="dl-ask-btns"><button type="button" class="dl-btn" data-dr="close">Done</button></div>`}
 else if(L){body=`<h3 id="dlDrT">A driver link is on</h3>
   <dl class="dl-dr-info"><dt>Made</dt><dd>${esc(fmt(L.at))} by ${esc(L.by||'')}${L.label?' · for '+esc(L.label):''}</dd><dt>Works until</dt><dd>${esc(fmt(L.expiresAt))}${L.autoStop?' · or 2 hours after Delivered':''}</dd>
    <dt>Last opened</dt><dd>${L.lastUsedAt?esc(fmt(L.lastUsedAt)):'Not yet'}${L.sent?' · '+L.sent+' photo'+(L.sent===1?'':'s')+' or time'+(L.sent===1?'':'s')+' sent':''}</dd>
    <dt>Phone</dt><dd>${L.phone?`${esc(L.phone.name)} · since ${esc(fmt(L.phone.since))} <button type="button" class="dl-linkbtn" data-dr="release" title="The driver changed phone or browser">Let another phone open it</button>`:'Not opened yet — the driver types their name and phone number the first time'+(L.checkPhone?' (it must be '+esc(L.checkPhone)+')':'')}</dd></dl>${sees}
   <div class="dl-ask-btns"><button type="button" class="dl-btn" data-dr="close">Close</button><button type="button" class="dl-btn" data-dr="new" title="The link the driver has now stops">Make a new link</button><button type="button" class="dl-btn dl-danger-btn" data-dr="stop">Stop the link</button></div>`}
 else{body=`<h3 id="dlDrT">A link for the driver</h3><p>The driver opens it on the phone — no account needed — to take the photos and send the times of this delivery.</p>${sees}
   <div class="dl-dr-form"><label class="dl-f"><span>Driver</span><input id="dlDrName" value="${esc(v.driver||'')}" maxlength="60" placeholder="Name (shown in your notices)"></label>
    <label class="dl-f"><span>Driver's phone</span><input id="dlDrPhone" type="tel" value="${esc(v.phone||'')}" maxlength="30" placeholder="012-345 6789"></label>
    <label class="dl-f"><span>Works for</span><select id="dlDrDays">${[[1,'1 day'],[3,'3 days'],[7,'7 days'],[14,'14 days'],[30,'30 days'],[60,'60 days'],[90,'90 days']].map(([n,l])=>`<option value="${n}"${n===30?' selected':''}>${l}</option>`).join('')}</select></label></div>
   <p class="dl-faint">The driver types this phone number the first time they open the link — then it works on their phone only.</p>
   <label class="dl-dr-auto"><input type="checkbox" id="dlDrAuto" checked><span>Stop it by itself 2 hours after the delivery is <b>Delivered</b></span></label>
   <div class="dl-ask-btns"><button type="button" class="dl-btn" data-dr="close">Cancel</button><button type="button" class="dl-btn dl-primary" data-dr="make">${I.driver}<span>Make the link</span></button></div>`}
 m.innerHTML=`<div class="dl-ask-box dl-dr-box"><div class="dl-ask-ico">${I.driver}</div>${body}</div>`;
 const was=document.activeElement,close=()=>{m.remove();document.removeEventListener('keydown',key,true);try{was&&was.focus()}catch(_){}};
 const key=e=>{if(e.key==='Escape'){e.preventDefault();close()}};
 const make=async()=>{const b=m.querySelector('[data-dr="make"],[data-dr="new"]');if(b)b.disabled=true;
  const ph=$('#dlDrPhone',m)?$('#dlDrPhone',m).value.trim():((L&&L.checkPhone)||v.phone||'');
  if($('#dlDrPhone',m)&&ph.replace(/\D/g,'').length<7){toast("Type the driver's phone number — the driver types it to open the link",true);$('#dlDrPhone',m).focus();if(b)b.disabled=false;return}
  const form={label:($('#dlDrName',m)||{}).value||(L&&L.label)||v.driver||'',days:+(($('#dlDrDays',m)||{}).value||(L&&L.days)||30),autoStop:$('#dlDrAuto',m)?$('#dlDrAuto',m).checked:(L?L.autoStop!==false:true)};
  try{if(state.dirty){await save(true);if(state.dirty)throw new Error('Save the delivery first')}
   const j=await post('/api/deliveries/'+d.id+'/driver-link',Object.assign(form,{phone:ph}));
   state.cur=merge(j.delivery);close();paintEditor();driverLinkDialog(j)}
  catch(e){toast(e.message,true);if(b)b.disabled=false;if(!m.isConnected)driverLinkDialog()}};
 m.addEventListener('click',async e=>{const b=e.target.closest('[data-dr]');if(!b){if(e.target===m)close();return}const a=b.dataset.dr;
  if(a==='close')return close();
  if(a==='copy'){const i=$('#dlDrUrl',m);try{await navigator.clipboard.writeText(i.value);toast('Link copied')}catch(_){i.select();document.execCommand&&document.execCommand('copy');toast('Link copied')}return}
  if(a==='make')return make();
  if(a==='new'){if(!(await ask({title:'Make a new link?',body:'The link the driver has now stops working. Send the new one to the driver.',ok:'Make a new link'})))return;return make()}
  if(a==='release'){if(!(await ask({title:'Let another phone open it?',body:'The phone that has the link now can no longer use it. The driver opens the link on the new phone and types their name and phone number again.',ok:'Let another phone open it'})))return;
   try{const j=await post('/api/deliveries/'+d.id+'/driver-link/release',{});state.cur=merge(j.delivery);close();paintEditor();toast('The driver can now sign in on the new phone')}catch(err){toast(err.message,true)}return}
  if(a==='stop'){if(!(await ask({title:'Stop the driver link?',body:'The driver can no longer open this delivery. You can make a new link later.',ok:'Stop the link',okClass:'dl-danger-btn',tone:'bad'})))return;
   try{const j=await post('/api/deliveries/'+d.id+'/driver-link/stop',{});state.cur=merge(j.delivery);close();paintEditor();toast('The driver link is stopped')}catch(err){toast(err.message,true)}}});
 document.addEventListener('keydown',key,true);app.append(m);(m.querySelector('[data-dr="make"],[data-dr="close"]')).focus();
 if(made)checkLink(m,made,v)}
// 1C63: before a link goes to a driver, check that its address opens it (the right version of BoilerMech, the same
// records). A link that would not open is not offered for sending.
function linkProbe(url){return new Promise(res=>{const u=url.replace(/\/driver\/([A-Za-z0-9_-]+).*$/,'/api/driver/$1/probe.css')+'?t='+Date.now();
 const l=document.createElement('link');l.rel='stylesheet';l.media='print and (max-width:1px)';l.href=u;let done=false;const fin=v=>{if(done)return;done=true;l.remove();res(v)};
 l.onload=()=>fin(true);l.onerror=()=>fin(false);setTimeout(()=>fin(false),9000);document.head.append(l)})}
async function checkLink(m,made,v){
 const box=$('#dlDrCheck',m);if(!box)return;const inp=$('#dlDrUrl',m);
 const setUrl=u=>{inp.value=u;const msg=`Hello${v.driver?' '+v.driver:''}, this is BoilerMech. For delivery ${state.cur.no}${state.cur.from||state.cur.to?' ('+[state.cur.from,state.cur.to].filter(Boolean).join(' → ')+')':''}, please take the photos and press Now at each step here: ${u}`;
  const wa=waNumber(v.phone);$('[data-dr-wa]',m).href='https://wa.me/'+(wa||'')+'?text='+encodeURIComponent(msg);$('[data-dr-see]',m).href=u+(u.includes('?')?'&':'?')+'preview=1';
  // where a phone can open it: this computer only, the office network only, or anywhere
  const local=/^https?:\/\/(127\.|localhost|\[::1\]|0\.0\.0\.0)/i.test(u),lan=!local&&/^https?:\/\/(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/i.test(u);
  $('#dlDrWarn',m).innerHTML=local?`<p class="dl-dr-warn">${I.warn}<span>This address works only on this computer — a phone cannot open it. Make the link from the online BoilerMech, or set the public address (Users → E-mail notifications → link address).</span></p>`
   :lan?`<p class="dl-dr-warn">${I.warn}<span>This address opens only on the office network (its Wi-Fi). For a driver on the road, make the link from the online BoilerMech, or set the public address (Users → E-mail notifications → link address).</span></p>`:''};
 const onOff=on=>{$('[data-dr="copy"]',m).disabled=!on;m.querySelectorAll('[data-dr-wa],[data-dr-see]').forEach(a=>{a.classList.toggle('is-off',!on);a.setAttribute('aria-disabled',String(!on))})};
 const run=async u=>{setUrl(u);onOff(false);box.className='dl-dr-check wait';box.innerHTML=`${I.cloud||''}<span>Checking that the link opens…</span>`;
  const host=(()=>{try{return new URL(u).host}catch(_){return u}})();
  if(await linkProbe(u)){box.className='dl-dr-check ok';box.innerHTML=`${I.ok}<span>Checked — the link opens on ${esc(host)}.</span>`;onOff(true);return}
  const here=location.origin+made.path,other=u.indexOf(location.origin+'/')!==0;
  box.className='dl-dr-check bad';
  box.innerHTML=`${I.warn}<span>${other?`${esc(host)} cannot open this link — that BoilerMech is not updated to this version yet (or keeps other records). Update it first, or use this computer's address.`:'The link could not be opened here. Make a new link, or try again.'}</span>${other?'<button type="button" class="dl-btn dl-small" data-dr="here">Use this computer\'s address</button>':'<button type="button" class="dl-btn dl-small" data-dr="again">Try again</button>'}`;
  const b=box.querySelector('[data-dr="here"]');if(b)b.onclick=()=>run(here);const a=box.querySelector('[data-dr="again"]');if(a)a.onclick=()=>run(u)};
 m.addEventListener('click',e=>{const a=e.target.closest('[data-dr-wa],[data-dr-see]');if(a&&a.classList.contains('is-off'))e.preventDefault()},true);
 run(inp.value)}
// 1C63: the part of the number before the dash is yours to choose; the number after it runs on by itself
const resolvePrefix=v=>{const t=new Date(),p=x=>String(x).padStart(2,'0');return String(v||'').toUpperCase().replace(/\s+/g,'').replace(/\{YYYY\}/g,t.getFullYear()).replace(/\{YY\}/g,p(t.getFullYear()%100)).replace(/\{MM\}/g,p(t.getMonth()+1))};
function numberDialog(){
 const o=state.options||{},cur=o.numberPrefix||'DL{YY}{MM}',def=o.defaultPrefix||'DL{YY}{MM}';
 const m=document.createElement('div');m.className='dl-ask';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-labelledby','dlNumT');
 m.innerHTML=`<div class="dl-ask-box dl-num-box"><div class="dl-ask-ico">${I.list}</div><h3 id="dlNumT">Delivery numbers</h3>
  <p>Choose the part before the dash. The number after it runs on by itself — 001, 002, 003 … — and starts again at 001 when the part before the dash changes (with {YY}{MM} that is every month).</p>
  <label class="dl-f"><span>Prefix</span><input id="dlNumIn" value="${esc(cur)}" maxlength="30" autocomplete="off" spellcheck="false"></label>
  <div class="dl-num-chips"><button type="button" data-tok="{YY}">{YY} year</button><button type="button" data-tok="{MM}">{MM} month</button><button type="button" data-tok="{YYYY}">{YYYY}</button></div>
  <div class="dl-num-prev">The next delivery: <b id="dlNumPrev"></b></div><p class="dl-num-err" id="dlNumErr" hidden></p>
  <div class="dl-ask-btns"><button type="button" class="dl-btn" data-a="no">Cancel</button>${cur!==def?`<button type="button" class="dl-btn" data-a="reset" title="Back to ${esc(def)}">Use ${esc(def)}</button>`:''}<button type="button" class="dl-btn dl-primary" data-a="ok">${I.check}<span>Save</span></button></div></div>`;
 const inp=m.querySelector('#dlNumIn'),prev=m.querySelector('#dlNumPrev'),err=m.querySelector('#dlNumErr');
 const paint=()=>{const v=inp.value.trim();prev.textContent=v.toUpperCase().replace(/\s+/g,'')===cur?(o.nextNumber||resolvePrefix(cur)+'-001'):(v?resolvePrefix(v)+'-001 (or the next free number)':'—')};
 const was=document.activeElement,close=()=>{m.remove();document.removeEventListener('keydown',key,true);try{was&&was.focus()}catch(_){}};
 const key=e=>{if(e.key==='Escape'){e.preventDefault();close()}else if(e.key==='Enter'&&e.target===inp){e.preventDefault();go(false)}};
 const go=async reset=>{err.hidden=true;const btn=m.querySelector('[data-a="ok"]');btn.disabled=true;
  try{const j=await post('/api/deliveries/numbering',reset?{reset:true}:{prefix:inp.value});state.options={...(state.options||{}),numberPrefix:j.prefix,nextNumber:j.nextNumber};close();
   toast(`New deliveries are numbered ${j.nextNumber}, then on`,'good');if(state.cur)paintEditor();else paintList()}
  catch(e){err.textContent=e.message||String(e);err.hidden=false;btn.disabled=false}};
 m.addEventListener('click',e=>{const t=e.target.closest('[data-tok],[data-a]');if(!t){if(e.target===m)close();return}
  if(t.dataset.tok){const a=inp.selectionStart??inp.value.length,b=inp.selectionEnd??a;inp.value=inp.value.slice(0,a)+t.dataset.tok+inp.value.slice(b);inp.focus();inp.setSelectionRange(a+t.dataset.tok.length,a+t.dataset.tok.length);paint();return}
  if(t.dataset.a==='no')close();else if(t.dataset.a==='reset')go(true);else if(t.dataset.a==='ok')go(false)});
 inp.addEventListener('input',paint);document.addEventListener('keydown',key,true);app.append(m);paint();inp.focus();inp.select()}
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
 const rows=visibleRows(),cols=[['DL no.','no'],['Date','date'],['Status','status'],['From','from'],['To','to'],['km','km'],['Vehicle type','type'],['Plate','plate'],['Haulier','haulier'],['DO','doNo'],['Work order','woNo'],['Project','projectNo'],['Request','tripLabel'],['Photo steps done','ck'],['Waiting over free hours (h)','chargeableHours'],['Not as ordered','mismatch'],['Notes on photos','notes'],['Created by','createdBy'],['Created','createdAt'],['Last change by','updatedBy'],['Last change','updatedAt']];
 const cell=v=>{v=v==null?'':String(v);if(/^[=+\-@]/.test(v))v="'"+v;return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
 const out=[cols.map(c=>c[0]).join(',')].concat(rows.map(x=>cols.map(([,k])=>cell(k==='ck'?`${(x.checklist||{}).done||0}/${(x.checklist||{}).total||0}`:k==='km'&&x.km!=null?Math.round(x.km):(k==='createdAt'||k==='updatedAt')&&x[k]?new Date(x[k]).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):x[k])).join(',')));
 const blob=new Blob(['\ufeff'+out.join('\r\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');
 a.href=URL.createObjectURL(blob);a.download='deliveries-'+localDay(new Date().toISOString())+'.csv';document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500);
 toast(rows.length+' deliver'+(rows.length===1?'y':'ies')+' downloaded')}
function paintPending(){const el=$('#dlPending',app);if(!el)return;el.hidden=!state.pending;
 if(state.pending)el.querySelector('span').textContent=state.pending+' photo'+(state.pending>1?'s':'')+(navigator.onLine===false?' waiting for signal':' sending…')}

// ── one delivery ────────────────────────────────────────────────────────────────────────────────────────────────
function merge(d){if(d&&d.id&&d.updatedAt)state.server=formOf(d);return Object.assign({links:{},vehicle:{},times:{},photos:[]},d)}
// 1C63: the form's fields as the server has them — to tell what this person typed from what came from the server
const FORM=[['dlDate',d=>d.date],['dlFrom',d=>d.from],['dlTo',d=>d.to],['dlCargo',d=>d.cargo],['dlOrdered',d=>d.ordered],['dlNotes',d=>d.notes],
 ['dlTrip',d=>(d.links||{}).tripLabel],['dlWo',d=>(d.links||{}).woNo],['dlProject',d=>(d.links||{}).projectNo],['dlDo',d=>(d.links||{}).doNo],
 ['dlType',d=>(d.vehicle||{}).type],['dlFeet',d=>(d.vehicle||{}).feet],['dlTonnes',d=>(d.vehicle||{}).tonnes],['dlFence',d=>(d.vehicle||{}).fenceFt],
 ['dlPlate',d=>(d.vehicle||{}).plate],['dlHaulier',d=>(d.vehicle||{}).haulier],['dlDriver',d=>(d.vehicle||{}).driver],['dlPhone',d=>(d.vehicle||{}).phone],
 ['dlT_arrived',d=>(d.times||{}).arrived],['dlT_loaded',d=>(d.times||{}).loaded],['dlT_departed',d=>(d.times||{}).departed],
 ['dlT_siteArrived',d=>(d.times||{}).siteArrived],['dlT_delivered',d=>(d.times||{}).delivered],['dlFree',d=>d.freeHours]];
function formOf(d){const o={};for(const [id,f] of FORM){const v=f(d);o[id]=v==null?'':String(v)}return o}

// ── 1C63: live — what the driver sends (photos, times) and what a colleague saves shows here by itself, every few
// seconds, without a reload. What this person is typing is never overwritten: only the fields they have not touched
// take the new values, and the save that follows carries both.
const LIVE_MS=5000,LIST_MS=15000;let liveBusy=false,lastList=0,listFlash=null;
const onScreen=()=>!!(app&&app.isConnected&&document.visibilityState!=='hidden'&&app.getClientRects().length);
const typing=()=>{const a=document.activeElement;return !!(a&&app&&app.contains(a)&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))};
const modalOpen=()=>!!document.querySelector('.dl-ask,.dl-viewer');
async function liveTick(force){
 if(liveBusy||!onScreen())return;liveBusy=true;
 try{
  const c=state.cur;
  if(c&&c.id){
   if(state.busy||sending)return;
   const j=await api('/api/deliveries/stamp?id='+encodeURIComponent(c.id));
   if(!j.stamp||!state.cur||state.cur.id!==c.id||j.stamp===state.cur.updatedAt)return;
   const k=await api('/api/deliveries/'+c.id);
   if(state.busy||!state.cur||state.cur.id!==c.id||!k.delivery)return;
   applyLive(k.delivery,true);
  }else if(!c){
   if(!force&&Date.now()-lastList<LIST_MS)return;lastList=Date.now();
   const j=await api('/api/deliveries/stamp');
   if(!state.listStamp||j.stamp===state.listStamp)return;
   if(typing()||$('.dl-menu:not([hidden])',app)||modalOpen())return;     // the next check paints it
   const before={};for(const x of state.list)before[x.id]=x.updatedAt;
   await loadList();
   if(state.cur)return;
   const fresh=state.list.filter(x=>before[x.id]!==x.updatedAt).map(x=>x.id);
   for(const id of fresh)$(`.dl-row[data-open="${CSS.escape(id)}"]`,app)?.classList.add('dl-live-new');
   if(fresh.length===1){const x=state.list.find(y=>y.id===fresh[0]);if(x&&x.updatedBy&&x.updatedBy!==meName())toast(`${x.no} updated by ${x.updatedBy}`)}
  }
 }catch(_){}finally{liveBusy=false}
}
const meName=()=>(window.BM_CURRENT_USER||{}).displayName||'';
function applyLive(nd,announce){
 const d=state.cur;if(!d||!nd||d.id!==nd.id)return;
 const base=state.server||formOf(d),mine={};
 for(const [id] of FORM){const el=$('#'+id,app);if(!el)continue;
  if(el===document.activeElement||el.value!==(base[id]||'')||(id.startsWith('dlT_')&&(state.timesLoc||{})[id.slice(4)]))mine[id]=el.value}
 const hist=nd.history||[],last=hist[hist.length-1]||{};
 const keepGeo={fromGeo:d.fromGeo,toGeo:d.toGeo,route:d.route};
 const quiet=!state.dirty&&!Object.keys(mine).length&&!Object.keys(state.noteDraft||{}).length&&!state.statusTouched&&!state.listEdit&&!modalOpen()&&!typing();
 if(quiet){
  const y=scrollY;state.cur=merge(nd);state.full=null;paintEditor();try{scrollTo(0,y)}catch(_){}
 }else{
  // this person is in the middle of something: refresh what the driver / a colleague changed, leave their typing
  state.cur=merge(nd);
  if('dlFrom' in mine){state.cur.fromGeo=keepGeo.fromGeo;state.cur.route=keepGeo.route}
  if('dlTo' in mine){state.cur.toGeo=keepGeo.toGeo;state.cur.route=keepGeo.route}
  for(const [id] of FORM){const el=$('#'+id,app);if(!el||id in mine)continue;if(el.value!==state.server[id])el.value=state.server[id]}
  paintPhotos();paintTimes();paintChecks();refreshHead();
  for(const [id,v] of Object.entries(mine)){const el=$('#'+id,app);if(el&&el!==document.activeElement&&el.value!==v)el.value=v}
  for(const [k] of TIME_LABELS){if(('dlT_'+k) in mine)continue;const lab=$('#dlT_'+k,app)?.closest('.dl-f')?.querySelector('span');
   if(lab){lab.querySelector('.dl-tby')?.remove();const t=document.createElement('div');t.innerHTML=whoTime(state.cur,k);if(t.firstElementChild)lab.append(t.firstElementChild)}}
  paintEta();paintTimeChecks();
  const w=$('.dl-head-who',app);if(w){const t=document.createElement('div');t.innerHTML=whoLine(state.cur);if(t.firstElementChild)w.replaceWith(t.firstElementChild)}
 }
 if(announce&&nd.updatedBy&&nd.updatedBy!==meName()){const w=String(last.what||''),v=/^Time from the driver/.test(w)?'sent a time':/^Time taken off/.test(w)?'took a time off again':/^Photo added/.test(w)?'added a photo':/^Photo removed/.test(w)?'removed a photo':/^Saved$/.test(w)?'saved changes':/^Driver note removed/.test(w)?'took back a note':/^Driver note/.test(w)?'wrote a note':/^Driver link opened by/.test(w)?'opened the driver link'+w.replace(/^Driver link opened by [^(]*/,' '):'changed this delivery'+(w?' ('+w+')':'');toast(`${nd.updatedBy} ${v}`)}
}
setInterval(()=>liveTick(),LIVE_MS);
// a photo removed a moment ago on the driver's phone: no broken picture — it leaves and the page catches up now
document.addEventListener('error',e=>{const im=e.target;if(!(im&&im.tagName==='IMG'&&app&&app.contains(im)&&/\/api\/deliveries\/.+\/photo\//.test(im.src)))return;
 const f=im.closest('.dl-thumb');if(f)f.hidden=true;liveTick(true)},true);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'){lastList=0;liveTick(true)}});
addEventListener('focus',()=>{lastList=0;liveTick(true)});
function blank(from){
 return merge({id:'',no:'',status:'Planned',date:localDay(new Date().toISOString()),freeHours:3,links:Object.assign({},from&&from.links||{}),
  from:from&&from.from||'',to:from&&from.to||'',ordered:from&&from.ordered||'',cargo:from&&from.cargo||''});
}
async function open(id){
 try{await flushNotes();state.noteDraft={};state.noteOpen={};state.listEdit=null;state.timesLoc={};const j=await api('/api/deliveries/'+id);state.options=j.options||state.options;state.cur=merge(j.delivery);state.full=null;state.dirty=false;state.tab='photos';paintEditor();loadLinks();
  try{history.replaceState(null,'','#delivery/'+id)}catch(_){}}
 catch(e){toast(e.message,true)}
}
async function loadLinks(force){
 if(!force&&state.trips.length&&state.orders.length)return;
 try{const [t,o]=await Promise.all([api('/api/quotation-trips').catch(()=>({trips:[]})),api('/api/quotation-workorders').catch(()=>({orders:[]}))]);
  state.trips=t.trips||[];state.orders=o.orders||[];fillLists();if(state.cur)paintBanners();if(jobsEd&&state.cur){const wt=woTotal(state.cur);jobsEd.set({amount:wt?wt.amount:null})}}catch(_){}
}
function fillLists(){const dl=$('#dlTripList',app),wl=$('#dlWoList',app);
 {const t=$('#dlTrip',app),box=t&&t.closest('.dl-field,label');if(box)box.hidden=!state.trips.length&&!t.value}   // 1D21: asked for only where there are requests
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
 if((d.stops||[]).length){const stt={};app.querySelectorAll('[data-stoptime]').forEach(el=>{const [sid,kind]=el.dataset.stoptime.split(':');(stt[sid]=stt[sid]||{})[kind]=el.value});
  if(Object.keys(stt).length)d.stopTimes=Object.assign({},d.stopTimes||{},stt)}
 return d;
}
/* 1D21 · a slow line. The page also saves by itself (a time pressed with Now, the road distance), and people go on typing meanwhile: the page was
   drawn again from what had been sent, so those words were gone and the cursor with them. What was typed since now stays in its box, not saved yet. */
const boxes=()=>{const o={},d=state.cur||{},st=$('#dlStatusSel',app);for(const [id] of FORM){const el=$('#'+id,app);if(el)o['#'+id]=el.value}if(st)o['#dlStatusSel']=st.value;
 $$('[data-stoptime]',app).forEach(el=>{o[`[data-stoptime="${el.dataset.stoptime}"]`]=el.value});o.stops=JSON.stringify(d.stops||[]);o.jobs=JSON.stringify([d.jobs||[],d.split]);o.geo=JSON.stringify([d.fromGeo&&d.fromGeo.name,d.toGeo&&d.toGeo.name]);return o};
function takeSaved(nd,d,sent,after){
 const now=boxes(),typed=Object.keys(now).filter(k=>now[k]!==sent[k]),a=document.activeElement,at=a&&app.contains(a)?(a.id?'#'+a.id:a.dataset&&a.dataset.stoptime?`[data-stoptime="${a.dataset.stoptime}"]`:''):'';let pos=null;try{pos=[a.selectionStart,a.selectionEnd]}catch(_){}
 state.cur=merge(nd);
 if(typed.includes('stops'))state.cur.stops=d.stops;if(typed.includes('jobs')){state.cur.jobs=d.jobs;state.cur.split=d.split}
 if(typed.some(k=>k==='geo'||k==='#dlFrom'||k==='#dlTo')){state.cur.fromGeo=d.fromGeo;state.cur.toGeo=d.toGeo;state.cur.route=d.route}
 after(typed);const y=scrollY;paintEditor();
 for(const k of typed){const el=/^[#[]/.test(k)&&$(k,app);if(el)el.value=now[k]}
 const back=at&&$(at,app);if(back&&back.getClientRects().length){back.focus({preventScroll:true});try{if(pos&&pos[0]!=null)back.setSelectionRange(pos[0],pos[1])}catch(_){}}
 if(typed.length){try{scrollTo(0,y)}catch(_){}paintTimeChecks()}
 state.dirty=typed.length>0;return typed.length>0}
let saving=null;   // the save on its way
function save(quiet){const p=save0(quiet);saving=p;p.finally(()=>{if(saving===p)saving=null}).catch(()=>{});return p}
async function save0(quiet){
 if(!canEdit()){if(!quiet)roSay();return}
 if(state.busy&&!quiet&&saving){await saving.catch(()=>{});if(!state.cur||!state.dirty)return}   // Save pressed while the page was saving by itself: what is left is saved after it
 if(state.busy)return;await flushNotes();if(state.busy)return;state.busy=true;const d=readForm();const sent=boxes();
 if(!d.id&&!d.newId&&window.BMSession)d.newId=BMSession.id();   // sent again after a lost answer it is the same delivery
 const body={id:d.id||undefined,newId:d.id?undefined:d.newId,updatedAt:d.updatedAt,date:d.date,from:d.from,to:d.to,cargo:d.cargo,ordered:d.ordered,notes:d.notes,links:d.links,vehicle:d.vehicle,times:d.times,freeHours:d.freeHours,fromGeo:d.fromGeo||null,toGeo:d.toGeo||null,route:d.route?slimRoute(d.route):null};
 if(d.steps&&d.steps.length)body.steps=d.steps;
 body.stops=(d.stops||[]).filter(x=>String(x.name||'').trim()).map(x=>({id:x.id,name:x.name,geo:x.geo||null,km:x.km??null}));
 body.jobs=(d.jobs||[]).length>1?d.jobs:((d.jobs||[]).length===1?d.jobs:[]);body.split=d.split||'auto';
 if(d.stopTimes)body.stopTimes=d.stopTimes;
 const tl={};for(const [k,v] of Object.entries(state.timesLoc||{}))if(v&&!v.wait)tl[k]=v;if(Object.keys(tl).length)body.timesLoc=tl;
 const drafts=Object.keys(state.noteDraft);if(d.id&&drafts.length){body.stepNotes={};for(const k of drafts)body.stepNotes[k]=state.noteDraft[k]}
 if(['Closed','Cancelled'].includes(d.status)||state.statusTouched)body.status=d.status;
 const first=!d.id;
 try{const j=await post('/api/deliveries',body);if(!state.cur||(state.cur!==d&&state.cur.id!==d.id)){if(!quiet)toast(j.delivery.no+' saved');return}   // left meanwhile: it does not come back by itself
  if(body.timesLoc&&state.timesLoc)for(const k in body.timesLoc)delete state.timesLoc[k];if(body.stepNotes)for(const k of Object.keys(body.stepNotes))if(state.noteDraft[k]===body.stepNotes[k])delete state.noteDraft[k];
  const more=takeSaved(j.delivery,d,sent,typed=>{if(first&&!quiet&&!typed.length)state.tab='photos';state.statusTouched=typed.includes('#dlStatusSel')});
  try{if(location.hash!=='#delivery/'+state.cur.id)history.replaceState(null,'','#delivery/'+state.cur.id)}catch(_){}
  if(!quiet)toast((first?'Delivery '+state.cur.no+' created':'Saved')+(more?'. What you typed since is not saved yet: press Save again':''))}
 catch(e){
  // 1D21: a colleague saved a second before: their change is taken in, what this person typed stays, and Save works again
  if(e.status===409&&d.id&&state.cur&&state.cur.id===d.id){try{const j=await api('/api/deliveries/'+d.id),h=(j.delivery.history||[]).slice(-1)[0]||{};
    if(state.cur&&state.cur.id===d.id){applyLive(j.delivery,false);state.dirty=true;toast((h.by||'Someone else')+' changed this delivery a moment ago. What you typed is still here — check it, then press Save again.',true);return}}catch(_){}}
  toast(e.message,true)}finally{state.busy=false}
}
function field(id,label,value,attrs,wide){return `<label class="dl-f${wide?' dl-wide':''}"><span>${label}</span><input id="${id}" value="${esc(value==null?'':value)}" ${attrs||''}></label>`}
const STAGES=[['Planned','',I.clip],['At factory','arrived',I.truck],['Loaded','loaded',I.box],['On the way','departed',I.road],['At site','siteArrived',I.pin],['Delivered','delivered',I.ok]];
function stepper(d){
 const order=STAGES.map(x=>x[0]),cur=Math.max(0,order.indexOf(d.status==='Closed'?'Delivered':d.status));const off=d.status==='Cancelled';
 const hm=v=>v?new Date(v).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 return `<ol class="dl-stepper${off?' off':''}" aria-label="Progress">${STAGES.map(([name,k,icon],i)=>{const st=off?'':i<cur?'done':i===cur?'now':'';const t=k&&(d.times||{})[k];
  const eta=k==='siteArrived'&&!t?etaOf(d):null;
  return `<li class="${st}" data-stage-go="${esc(name)}" role="button" tabindex="0" title="Photos and files — ${esc(name)}${t&&(d.timesBy||{})[k]?' · time by '+esc(d.timesBy[k].by):''}"><i>${i<cur&&!off?I.ok:icon}</i><b>${name}</b><small>${t?esc(hm(t)):eta?'ETA '+esc(hm(eta)):(i===0&&d.date?esc(fmtDate(d.date)):'')}</small></li>`}).join('')}</ol>`}
function tabs(d){const ck=d.checklist||{done:0,total:8};const t=state.tab||(d.id?'photos':'details');
 const T=[['photos','Photos','Photos',I.cam,`<em class="${ck.done===ck.total&&ck.total?'ok':''}">${ck.done}/${ck.total}</em>`],['details','Trip & vehicle','Trip',I.truck,d.mismatch?`<em class="bad">!</em>`:''],
  ['times','Times','Times',I.clock,d.waiting&&d.waiting.chargeableHours?`<em class="warn" title="${d.waiting.chargeableHours} h of waiting a haulier may charge">${hh(d.waiting.chargeableHours)} h</em>`:''],['load','Load','Load',I.cube,d.load&&d.load.summary&&d.load.summary.label?`<em>3D</em>`:''],['notes','Notes','Notes',I.file,(d.driverNotes||[]).length?`<em class="note" title="${d.driverNotes.length} note${d.driverNotes.length>1?'s':''} from the driver">${d.driverNotes.length}</em>`:'']];
 // 1C61: a short name and an icon for the phone, where the five tabs share the width
 return `<nav class="dl-tabs" role="tablist" aria-label="Delivery">${T.map(([k,l,sh,ic,b])=>`<button type="button" role="tab" id="dlTab_${k}" aria-controls="dlPanel_${k}" aria-selected="${t===k}" data-tab="${k}"><span class="dl-tab-ico">${ic}</span><span class="dl-tab-l">${l}</span><span class="dl-tab-s">${sh}</span>${b}</button>`).join('')}</nav>`}
function panel(k,html){const t=state.tab||(state.cur.id?'photos':'details');
 // 1C63: a Save under the forms too (the one at the top is far away on a long page)
 const sv={details:'Save details',times:'Save the times',notes:'Save the notes'}[k];
 const bar=sv?`<div class="dl-savebar"><span>${state.cur.id?'Changes on this page are kept when you save.':'Fill in the trip, then create the delivery.'}</span><button type="button" class="dl-btn dl-primary" data-act="save">${I.ok}<span>${state.cur.id?sv:'Create delivery'}</span></button></div>`:'';
 return `<section class="dl-tabpanel" role="tabpanel" id="dlPanel_${k}" aria-labelledby="dlTab_${k}" ${t===k?'':'hidden'}>${html}${bar}</section>`}
function paintEditor(){
 const d=state.cur,v=d.vehicle||{},L=d.links||{},o=state.options||{steps:[],vehicleTypes:[],statuses:[]};
 if(!d.id&&!state.tab)state.tab='details';
 const route=[d.from,d.to].filter(Boolean).join(' → ');
 app.innerHTML=`<header class="dl-head"><button type="button" class="dl-icon-btn" data-act="back" aria-label="Back to all deliveries" title="All deliveries">${I.back}</button>
  <div class="dl-head-title"><div class="dl-head-line"><h2>${esc(d.no||'New delivery')}</h2>${d.no?chip(d.status):''}</div>${!d.id&&o.nextNumber?`<small class="dl-next-no">Number when saved: <b>${esc(o.nextNumber)}</b>${canStandard()?` · <button type="button" class="dl-linkbtn" data-act="numbering">change the prefix</button>`:''}</small>`:''}<p>${esc(route||'Fill in the trip, then take the photos')}</p>${whoLine(d)}</div>
  <div class="dl-head-act"><span class="dl-pending" id="dlPending" hidden>${I.cloud}<span></span></span>
   ${d.id?`<button type="button" class="dl-btn dl-share ${d.driverLink&&d.driverLink.active?'on':''}" data-act="driverlink" title="A link for the driver: only this delivery's photos and times">${I.driver}<span>${d.driverLink&&d.driverLink.active?'Driver link on':'Driver link'}</span></button>
   <span class="dl-menu-wrap"><button type="button" class="dl-icon-btn" data-act="menu" aria-haspopup="menu" aria-expanded="false" aria-label="More actions" title="More">${I.more}</button>
    <div class="dl-menu" role="menu" hidden>
     <button type="button" role="menuitem" data-act="driverlink" class="dl-only-sm">${I.driver}<span>Driver link<small>Only this delivery's photos and times, for the driver</small></span></button>
     <button type="button" role="menuitem" data-act="share">${I.share}<span>Share a summary<small>For colleagues — WhatsApp, Teams or e-mail</small></span></button>
     <button type="button" role="menuitem" data-act="print">${I.print}<span>Report<small>Print or save as PDF, with the photos</small></span></button>
     <button type="button" role="menuitem" data-act="dup">${I.copy}<span>Duplicate<small>Same route, vehicle and links — new date</small></span></button>
     <button type="button" role="menuitem" data-act="maps">${I.map}<span>Directions<small>Open the route in Google Maps</small></span></button>
     <button type="button" role="menuitem" data-act="copylink">${I.link}<span>Copy link<small>Opens this delivery for a colleague</small></span></button>
    </div></span>`:''}
   <button type="button" class="dl-btn dl-primary" data-act="save" title="Save (Ctrl S)">${I.ok}<span>${d.id?'Save':'Create delivery'}</span></button></div></header>
 ${d.id?stepper(d):''}
 <div class="dl-banners" id="dlBanners"></div>
 ${canEdit()?'':`<p class="dl-ro-note" role="note">${I.shield}<span><b>View only.</b> Your account can open deliveries but not change them.</span></p>`}
 ${tabs(d)}
 ${panel('photos',`<div class="dl-panel"><div class="dl-panel-head"><div><h3>Photos</h3><p>Take each one with the phone. They are made small, stamped with the time and kept with this trip — with no signal they wait on the phone.</p></div><span id="dlChecks" class="dl-checks"></span></div>
   <div class="dl-steps" id="dlSteps"></div></div>`)}
 ${panel('details',`<div class="dl-panel dl-routepanel"><div class="dl-panel-head"><div><h3>Route</h3><p>Pick the places from the suggestions — the road distance and the driving time are worked out for you.</p></div></div>
  <div class="dl-fields">${field('dlFrom','From',d.from,'placeholder="Factory / pick-up — town, estate, port, postcode" data-place="from"')}${field('dlTo','To',d.to,'placeholder="Site / delivery address" data-place="to"')}</div>
  <div id="dlStops"></div>
  <div class="dl-routebox" data-routebox></div><div class="dl-legs" id="dlLegs"></div><div class="dl-eta" id="dlEta"></div>
  <a class="dl-link-btn" id="dlMaps" href="#" target="_blank" rel="noopener" hidden>${I.map}<span>Open in Google Maps</span></a></div>
 <div class="dl-two">
  <div class="dl-panel"><div class="dl-panel-head"><h3>Trip</h3></div><div class="dl-fields">
   ${field('dlDate','Date',d.date,'type="date"')}
   <label class="dl-f"><span>Status</span><select id="dlStatusSel">${(o.statuses||[]).map(s=>`<option${s===d.status?' selected':''}>${esc(s)}</option>`).join('')}</select></label>
   <div class="dl-one-job" ${(d.jobs||[]).length>1?'hidden':''}>${field('dlDo','DO no.',L.doNo,'placeholder="Delivery order number"')}
   ${field('dlProject','Project no.',L.projectNo,'placeholder="e.g. PB1234"')}
   ${field('dlWo','Work order',L.woNo,'list="dlWoList" placeholder="WO26-0001"')}</div><datalist id="dlWoList"></datalist>
   <p class="dl-per-job" ${(d.jobs||[]).length>1?'':'hidden'}>${I.box}<span>Project, work order and DO are per job — see <b>Jobs on this lorry</b> below.</span></p>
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
   <div class="dl-contact" id="dlContact" hidden><a class="dl-link-btn" data-c="tel" href="#">${I.call}<span>Call</span></a><a class="dl-link-btn wa" data-c="wa" href="#" target="_blank" rel="noopener">${I.chat}<span>WhatsApp</span></a></div>
  </div>${d.id?`<div class="dl-dr-cta"><div><b>${d.driverLink&&d.driverLink.active?'The driver has a link':'Let the driver send the photos and times'}</b><span>${d.driverLink&&d.driverLink.active?'Only this delivery\'s photos and times — stop it any time.':'A link for the phone: only this delivery\'s photos and times, nothing else.'}</span></div><button type="button" class="dl-btn" data-act="driverlink">${I.driver}<span>${d.driverLink&&d.driverLink.active?'Driver link':'Send the driver a link'}</span></button></div>`:''}<p class="dl-note">${I.shield}No identity-card numbers — the plate, the haulier and the driver's name and phone are enough.</p></div></div>
 <div class="dl-panel dl-jobspanel"><div id="dlJobs"></div></div>`)}
 ${panel('times',`<div class="dl-two dl-two-times"><div class="dl-panel"><div class="dl-panel-head"><div><h3>Times</h3><p>Filled from the photos when empty — or press Now.</p></div></div>
   <ol class="dl-timeline">${timeline(d).map((r,i)=>r.stop?`<li class="dl-stoptime"><i>${i+1}</i><label class="dl-f"><span>${esc(r.label)}${whoStop(d,r.stop,r.kind)}</span><span class="dl-time-row"><input id="dlST_${r.stop}_${r.kind}" data-stoptime="${r.stop}:${r.kind}" type="datetime-local" value="${esc(((d.stopTimes||{})[r.stop]||{})[r.kind]||'')}"><button type="button" class="dl-btn dl-small" data-now-stop="${r.stop}:${r.kind}">Now</button></span></label></li>`
     :`<li><i>${i+1}</i><label class="dl-f"><span>${esc(r.label)}${whoTime(d,r.k)}</span><span class="dl-time-row"><input id="dlT_${r.k}" type="datetime-local" value="${esc((d.times||{})[r.k]||'')}"><button type="button" class="dl-btn dl-small" data-now="${r.k}">Now</button></span></label></li>`).join('')}</ol><div id="dlTimeWarn" class="dl-time-warn" role="status"></div></div>
  <div class="dl-panel"><div class="dl-panel-head"><div><h3>Waiting</h3><p>Worked out from the times, not from the haulier's claim.</p></div></div>
   <div id="dlWaiting" class="dl-waiting"></div>${field('dlFree','Free hours at each place',d.freeHours==null?3:d.freeHours,'inputmode="decimal"')}
   <h4 class="dl-sub">The trip in hours</h4><div id="dlSpans" class="dl-spans"></div></div></div>`)}
 ${panel('load',loadPanel(d))}
 ${panel('notes',`<div class="dl-panel"><div class="dl-panel-head"><h3>Notes</h3></div><div id="dlDrvNotes"></div><textarea id="dlNotes" rows="4" placeholder="Anything to remember about this trip">${esc(d.notes||'')}</textarea>
  ${d.history&&d.history.length?`<h4 class="dl-sub">History</h4><ul class="dl-hist">${d.history.slice().reverse().slice(0,30).map(h=>`<li><time>${esc(fmtAtY(h.at))}</time><span>${esc(h.what)}</span><small>${esc(h.by)}</small></li>`).join('')}</ul>`:''}
  ${d.id?`<div class="dl-danger-zone">${d.status==='Cancelled'?`<span>This delivery is cancelled. Choose another status above to bring it back.</span>`:(d.photos||[]).length?`<span>It has photos, so it is kept — cancelling marks it Cancelled.</span><button type="button" class="dl-btn dl-danger" data-act="delete">${I.trash}Cancel this delivery</button>`:`<button type="button" class="dl-btn dl-danger" data-act="delete">${I.trash}Delete this delivery</button>`}</div>`:''}</div>`)}`;
 paintPhotos();paintTimes();paintChecks();paintBanners();paintPending();fillLists();attachPlaces();attachJobs();paintMaps();paintContact();
}
// ── 1C61: share, directions, the driver, the photo viewer, the ⋯ menu ─────────────────────────────────────────────
function mapsUrl(){const d=state.cur;if(!d)return '';const from=val('#dlFrom')||d.from,to=val('#dlTo')||d.to;
 const pt=(g,n)=>g&&g.lat!=null&&g.lon!=null&&(!n||n===g.name)?g.lat+','+g.lon:n;const o=pt(d.fromGeo,from),t=pt(d.toGeo,to);if(!o||!t)return '';
 return 'https://www.google.com/maps/dir/?api=1&origin='+encodeURIComponent(o)+'&destination='+encodeURIComponent(t)+'&travelmode=driving'}
function paintMaps(){const a=$('#dlMaps',app);if(!a)return;const u=mapsUrl();a.hidden=!u;if(u)a.href=u}
function waNumber(p){let d=String(p||'').replace(/[^\d+]/g,'');if(!d)return '';if(d.startsWith('+'))d=d.slice(1);else if(d.startsWith('00'))d=d.slice(2);else if(d.startsWith('0'))d='6'+d;return /^\d{9,15}$/.test(d)?d:''}
function paintContact(){const box=$('#dlContact',app);if(!box)return;const n=waNumber(val('#dlPhone'));box.hidden=!n;if(!n)return;
 const d=state.cur,who=val('#dlDriver'),route=[val('#dlFrom'),val('#dlTo')].filter(Boolean).join(' → ');
 box.querySelector('[data-c="tel"]').href='tel:+'+n;
 box.querySelector('[data-c="wa"]').href='https://wa.me/'+n+'?text='+encodeURIComponent(`Hello${who?' '+who:''}, about ${d.no?'delivery '+d.no:'the delivery'}${route?' ('+route+')':''}: `)}
const deepLink=id=>location.origin+location.pathname+'#delivery/'+id;
const when=v=>new Date(v).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});
function summaryText(){
 const d=state.cur,v=d.vehicle||{},L=d.links||{},g=(sel,old)=>$(sel,app)?val(sel):(old||''),out=[];
 out.push(`Delivery ${d.no} · ${d.status}`);
 const from=g('#dlFrom',d.from),to=g('#dlTo',d.to),r=d.route||state.full;
 if(from||to)out.push(`${from||'?'} → ${to||'?'}${r&&r.km!=null?` (${Math.round(r.km)} km${r.lorryMin?', about '+dur(r.lorryMin)+' by lorry':''})`:''}`);
 const date=g('#dlDate',d.date);if(date)out.push('Date: '+fmtDate(date));
 const ft=g('#dlFeet',v.feet),tn=g('#dlTonnes',v.tonnes);
 const veh=[[g('#dlType',v.type),ft?ft+'ft':'',tn?tn+'T':''].filter(Boolean).join(' '),g('#dlPlate',v.plate),g('#dlHaulier',v.haulier)].filter(Boolean).join(' · ');if(veh)out.push('Vehicle: '+veh);
 const drv=[g('#dlDriver',v.driver),g('#dlPhone',v.phone)].filter(Boolean).join(' · ');if(drv)out.push('Driver: '+drv);
 const dn=g('#dlDo',L.doNo);const refs=[dn?doLabel(dn):'',g('#dlProject',L.projectNo),g('#dlWo',L.woNo)].filter(Boolean).join(' · ');
 if((d.jobs||[]).length>1&&window.BMJobs){const sh=BMJobs.shares(d.jobs,d.stops||[],d.split,(d.route||{}).km);out.push('Jobs on this lorry ('+sh.label+'):');
  for(const j of d.jobs)out.push('• '+[j.project,j.wo,j.doNo?doLabel(j.doNo):'',j.customer,j.cargo,BMJobs.size?BMJobs.size(j):''].filter(Boolean).join(' · ')+' — '+(sh.shares[j.id]??'—')+' %'+(j.drop?' · '+((d.stops||[]).find(x=>x.id===j.drop)||{}).name:''))}
 else if(refs)out.push(refs);
 if((d.stops||[]).length)out.push('Drops: '+[...d.stops.map(x=>x.name),d.to].filter(Boolean).map((n,i)=>(i+1)+'. '+n).join(' → '));
 const t=liveTimes(),tl=TIME_LABELS.filter(([k])=>t[k]).map(([k,l])=>l+' '+when(t[k]));if(tl.length)out.push('Times: '+tl.join(' · '));
 const eta=!t.siteArrived&&etaOf(Object.assign({},d,{times:t}));if(eta)out.push('Expected at site: '+when(eta));
 const ck=d.checklist;if(ck&&ck.total)out.push(`Photos: ${ck.done} of ${ck.total} required`);
 if(d.mismatch)out.push('Note: '+d.mismatch);
 const steps=stepsOf(d),sn=steps.map(s=>[s.label,noteText(d,s.key)]).filter(x=>x[1]&&x[1].trim());
 if(sn.length){out.push('Notes:');for(const [l,t] of sn)out.push('• '+l+': '+t.replace(/\s*\n+\s*/g,' / ').slice(0,200))}
 out.push(deepLink(d.id));return out.join('\n')}
async function copyText(t){try{await navigator.clipboard.writeText(t);return true}catch(_){}
 try{const ta=document.createElement('textarea');ta.value=t;ta.setAttribute('readonly','');ta.style.cssText='position:fixed;top:0;left:0;opacity:0';document.body.append(ta);ta.select();const ok=document.execCommand('copy');ta.remove();return ok}catch(_){return false}}
function showText(title,t){const m=document.createElement('div');m.className='dl-ask';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-label',title);
 m.innerHTML=`<div class="dl-ask-box"><h3>${esc(title)}</h3><p>Copy it from here:</p><textarea class="dl-copybox" rows="9" readonly>${esc(t)}</textarea><div class="dl-ask-btns"><button type="button" class="dl-btn dl-primary" data-a="ok">Done</button></div></div>`;
 const done=()=>{m.remove();document.removeEventListener('keydown',k,true)},k=e=>{if(e.key==='Escape'){e.preventDefault();done()}};
 m.addEventListener('click',e=>{if(e.target===m||e.target.closest('[data-a]'))done()});document.addEventListener('keydown',k,true);app.append(m);const ta=m.querySelector('textarea');ta.focus();ta.select()}
async function share(){const text=summaryText(),title='Delivery '+state.cur.no;
 if(navigator.share&&matchMedia('(pointer:coarse)').matches){try{await navigator.share({title,text});return}catch(e){if(e&&e.name==='AbortError')return}}
 if(await copyText(text))toast('Summary copied — paste it in WhatsApp, Teams or an e-mail');else showText(title,text)}
let menuOff=null;
function closeMenu(){const m=$('.dl-menu:not([hidden])',app);if(m){m.hidden=true;m.parentElement.querySelector('[data-act="menu"]')?.setAttribute('aria-expanded','false')}if(menuOff){document.removeEventListener('pointerdown',menuOff,true);document.removeEventListener('keydown',menuKey,true);menuOff=null}}
const menuItems=m=>[...m.querySelectorAll('[role=menuitem]')].filter(x=>x.offsetParent!==null);
function menuKey(e){const m=$('.dl-menu:not([hidden])',app);if(!m)return;const items=menuItems(m),i=items.indexOf(document.activeElement);
 if(e.key==='Escape'){e.preventDefault();const b=m.parentElement.querySelector('[data-act="menu"]');closeMenu();b&&b.focus()}
 else if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();items[(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length].focus()}
 else if(e.key==='Tab')closeMenu()}
function openMenu(btn){const m=btn.parentElement.querySelector('.dl-menu');if(!m)return;if(!m.hidden)return closeMenu();closeMenu();m.hidden=false;btn.setAttribute('aria-expanded','true');
 menuOff=e=>{if(!m.contains(e.target)&&!btn.contains(e.target))closeMenu()};document.addEventListener('pointerdown',menuOff,true);document.addEventListener('keydown',menuKey,true);
 menuItems(m)[0]?.focus()}
function viewer(photoId){
 const d=state.cur,steps=stepsOf(d),order=steps.map(s=>s.key),label=k=>(steps.find(s=>s.key===k)||{}).label||k;
 const all=(d.photos||[]).slice().sort((a,b)=>(order.indexOf(a.step)-order.indexOf(b.step))||String(a.takenAt||'').localeCompare(String(b.takenAt||'')));
 let i=all.findIndex(p=>p.id===photoId);if(i<0)return;const was=document.activeElement;
 const m=document.createElement('div');m.className='dl-viewer';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-label','Photos of '+(d.no||'the delivery'));
 const draw=()=>{const p=all[i],src='/api/deliveries/'+d.id+'/photo/'+p.id,pdf=p.type==='application/pdf';
  const ai=p.ai&&(p.ai.plate||p.ai.doNumber)?' · AI read '+[p.ai.plate,p.ai.doNumber?'DO '+p.ai.doNumber:''].filter(Boolean).join(' · '):'';
  m.innerHTML=`<div class="dl-v-top"><span><b>${esc(label(p.step))}</b><small>${esc(p.takenAt?when(p.takenAt):'')}${p.by?' · added by '+esc(p.by):''}${esc(ai)} · ${i+1} of ${all.length}</small></span>
   <a class="dl-v-btn" href="${src}" target="_blank" rel="noopener" title="Open the original" aria-label="Open the original">${I.link}</a><button type="button" class="dl-v-btn" data-v="x" aria-label="Close" title="Close (Esc)">${I.x}</button></div>
   <div class="dl-v-stage">${pdf?`<a class="dl-v-pdf" href="${src}" target="_blank" rel="noopener">${I.file}<b>Open the PDF</b></a>`:`<img src="${src}" alt="${esc(label(p.step))}">`}</div>
   ${noteText(d,p.step)?`<p class="dl-v-note">${I.note}<span><b>Note</b> ${esc(noteText(d,p.step))}</span></p>`:''}
   ${all.length>1?`<button type="button" class="dl-v-nav prev" data-v="p" aria-label="Previous photo">${I.left}</button><button type="button" class="dl-v-nav next" data-v="n" aria-label="Next photo">${I.right}</button>
   <div class="dl-v-strip">${all.map((q,j)=>`<button type="button" data-vi="${j}" class="${j===i?'on':''}" aria-label="Photo ${j+1}: ${esc(label(q.step))}"><img src="/api/deliveries/${d.id}/photo/${q.id}?thumb=1" alt=""></button>`).join('')}</div>`:''}`;
  m.querySelector('.dl-v-strip .on')?.scrollIntoView({inline:'center',block:'nearest'})};
 const go=n=>{i=(i+n+all.length)%all.length;draw()};
 const close=()=>{m.remove();document.removeEventListener('keydown',key,true);document.body.classList.remove('dl-v-open');try{was&&was.focus()}catch(_){}};
 const key=e=>{if(e.key==='Escape'){e.preventDefault();close()}else if(e.key==='ArrowLeft'){e.preventDefault();go(-1)}else if(e.key==='ArrowRight'){e.preventDefault();go(1)}};
 m.addEventListener('click',e=>{const b=e.target.closest('[data-v],[data-vi]');if(b){if(b.dataset.vi!=null){i=+b.dataset.vi;draw();return}const v=b.dataset.v;if(v==='x')close();else go(v==='n'?1:-1);return}
  if(e.target===m||e.target.classList.contains('dl-v-stage'))close()});
 let x0=null;m.addEventListener('pointerdown',e=>{if(e.target.closest('.dl-v-stage'))x0=e.clientX});m.addEventListener('pointerup',e=>{if(x0==null)return;const dx=e.clientX-x0;x0=null;if(Math.abs(dx)>50)go(dx<0?1:-1)});
 document.addEventListener('keydown',key,true);document.body.classList.add('dl-v-open');document.body.append(m);draw();m.querySelector('[data-v="x"]').focus()}
async function leaveEditor(){const c=state.cur;if(!c)return true;if(saving)await saving.catch(()=>{});await flushNotes();
 if(state.listEdit){if((await ask({title:'Leave without saving the list?',body:'The changes to the list of photos are not saved yet.',ok:'Leave',no:'Stay',icon:I.list}))!=='ok')return false;state.listEdit=null}
 if(Object.keys(state.noteDraft).length&&c.id){await save(true);if(Object.keys(state.noteDraft).length)return (await ask({title:'A note was not saved',body:'Stay and try again, or leave without it.',ok:'Leave',no:'Stay',icon:I.note}))==='ok'}
 if(c.id){if(state.dirty)await save(true);return !state.dirty}
 if(!state.dirty)return true;
 const v=await ask({title:'Create this delivery?',body:'It has not been saved yet. Create it now, or leave without it.',ok:'Create it',alt:'Discard',no:'Keep editing',icon:I.ok});
 if(v==='ok'){await save(true);return !!(state.cur&&state.cur.id)}
 return v==='alt'}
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
// 1C64: drops on the way and jobs on the lorry (bm_jobs.js)
let stopsEd=null,jobsEd=null;
const woTotal=d=>{const nos=[...new Set([(d.links||{}).woNo,...(d.jobs||[]).map(j=>j.wo)].filter(Boolean))];if(nos.length!==1)return null;
 const w=state.orders.find(x=>x.woNo===nos[0]);return w&&w.subtotal!=null?{amount:+w.subtotal,no:w.woNo}:null};
function attachJobs(){
 const J=window.BMJobs,d=state.cur;stopsEd=jobsEd=null;if(!J||!d)return;
 const sb=$('#dlStops',app),jb=$('#dlJobs',app);
 const sig=l=>(l||[]).map(x=>x.geo?x.geo.lat+','+x.geo.lon:'-').join('|');let last=sig(d.stops);
 if(sb)stopsEd=J.stopsEditor(sb,{stops:d.stops||[],toName:d.to||'',onChange:list=>{d.stops=list;state.dirty=true;jobsEd&&jobsEd.set({stops:list.filter(x=>String(x.name||'').trim())});
  const now=sig(list);if(now!==last){last=now;updateRoute()}}});
 if(jb){const wt=woTotal(d);
  jobsEd=J.editor(jb,{jobs:d.jobs||[],stops:(d.stops||[]).filter(x=>String(x.name||'').trim()),split:d.split||'auto',totalKm:(d.route||{}).km,toName:d.to||'',amount:wt?wt.amount:null,
   hint:'Two projects on one lorry, or a lorry that unloads at more than one place: list each job with its weight — the cost is shared between them'+(wt?` (from ${wt.no}, before SST)`:'')+'.',
   firstJob:()=>({project:val('#dlProject')||(d.links||{}).projectNo||'',wo:val('#dlWo')||(d.links||{}).woNo||'',doNo:val('#dlDo')||(d.links||{}).doNo||'',cargo:val('#dlCargo')||d.cargo||''}),
   onChange:({jobs,split})=>{d.jobs=jobs;d.split=split;state.dirty=true;const many=jobs.length>1;
    $('.dl-one-job',app)?.toggleAttribute('hidden',many);$('.dl-per-job',app)?.toggleAttribute('hidden',!many);
    if(jobs.length===1){const j=jobs[0];for(const [id,v] of [['#dlProject',j.project],['#dlWo',j.wo],['#dlDo',j.doNo]]){const el=$(id,app);if(el&&v)el.value=v}}}})}}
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
 let r;try{r=window.BMJobs?await tripRoute(P,d):await P.route(a,b)}catch(_){return}
 if(turn!==routeTurn||state.cur!==d||d.fromGeo!==a||d.toGeo!==b)return;
 state.full=Object.assign({},r,{_for:d.id});const old=JSON.stringify(slimRoute(d.route)||{});d.route=slimRoute(r);paintRoute();paintEta();
 if(d.id&&!keep&&JSON.stringify(d.route)!==old&&!r.estimated)save(true);       // keep the distance with the delivery
}
// 1C64: with drops on the way the road goes through them, leg by leg; each drop keeps its km from the start
async function tripRoute(P,d){
 const r=await BMJobs.routeThrough(P,d.fromGeo,d.stops||[],d.toGeo,{from:d.from,to:d.to});
 if(stopsEd&&(d.stops||[]).length)stopsEd.setKm(Object.fromEntries((d.stops||[]).map(x=>[x.id,x.km])));
 return r}
function paintLegs(){const el=$('#dlLegs',app),d=state.cur;if(!el||!d)return;const r=state.full;
 if(!r||!r.via||r.via.length<2){el.innerHTML='';return}
 el.innerHTML=`<ol class="dl-leglist">${r.via.map((l,i)=>`<li><i>${i+1}</i><span>${esc(l.from)} → ${esc(l.to)}</span><b>${Math.round(l.km).toLocaleString('en-GB')} km</b><small>≈ ${dur(l.lorryMin)}</small></li>`).join('')}</ol>`;
 if(jobsEd)jobsEd.set({stops:(d.stops||[]).filter(x=>String(x.name||'').trim()),totalKm:r.km})}
function paintRoute(){
 paintMaps();
 const P=PL(),box=$('[data-routebox]',app),d=state.cur;if(!box||!P||!d)return;
 paintLegs();
 if(d.fromGeo&&d.toGeo){const r=state.full||(d.route?Object.assign({},d.route):null);box.innerHTML=P.routeCard(r,d.fromGeo,d.toGeo,{w:900,h:360,dark:P.isDark(box)});const c=box.querySelector('.bmp-card');if(c&&P.isDark(box))c.classList.add('dark');P.fit(box)}
 else{const miss=[!d.fromGeo&&'From',!d.toGeo&&'To'].filter(Boolean).join(' and ');
  box.innerHTML=`<div class="dl-route-hint">${I.pin}<div><b>Distance and driving time</b><span>Pick ${miss} from the suggestions (town, port, industrial area, estate or postcode) and the map shows the road, the kilometres and how long the lorry takes.</span></div></div>`}
 paintEta();
}
const dur=m=>{m=Math.round(m||0);const h=Math.floor(m/60),mm=m%60;return h?h+' h'+(mm?' '+mm+' min':''):mm+' min'};
function etaOf(d){const r=d.route||state.full;if(!r||r.lorryMin==null||(r.mode&&r.mode!=='road'))return null;   // 1C64: a sea trip has no lorry ETA
const t=d.times||{};const from=t.departed||t.loaded;if(!from)return null;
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
  const files=[...(window.BM3D?[]:['bm3d.js']),...(window.BMLorry?[]:['bm_lorry.js?v=1C83']),'lorry_3d.js?v=1C82','lorry_studio.js?v=1C59'];let i=0;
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
  onSave:!canEdit()?null:async load=>{if(!state.cur.id)await save(true);if(!state.cur.id)throw new Error('Save the delivery first');
   const j=await post('/api/deliveries',{id:state.cur.id,updatedAt:state.cur.updatedAt,load});state.cur=merge(j.delivery);paintEditor()}})}
// the progress, the tab counters and the warnings follow a new photo without touching what is being typed
function refreshHead(){const d=state.cur;if(!d||!app.querySelector('.dl-head'))return;
 const st=$('.dl-stepper',app);if(st&&d.id)st.outerHTML=stepper(d);
 const tb=$('.dl-tabs',app);if(tb)tb.outerHTML=tabs(d);
 const h=$('.dl-head-line',app);if(h&&d.no)h.innerHTML=`<h2>${esc(d.no)}</h2>${chip(d.status)}`;
 paintBanners()}
function paintBanners(){
 const d=state.cur,el=$('#dlBanners',app);if(!el)return;const out=[];
 // 1C61: on a phone a banner is one line; a tap shows the rest
 const b=(cls,icon,title,body,go)=>`<div class="dl-banner ${cls}" data-banner tabindex="0" role="button" aria-expanded="false">${icon}<div><b>${title}</b><span>${body}</span></div>${go?`<button type="button" class="dl-banner-go" data-tab="${go}">Open</button>`:''}<i class="dl-banner-more" aria-hidden="true">${I.right}</i></div>`;
 if(d.mismatch)out.push(b('bad',I.warn,'Not the vehicle ordered',`${esc(d.mismatch)}. Check it before the haulier's invoice is paid at the ordered rate.`,'details'));
 const ck=d.checklist;if(['Delivered','Closed'].includes(d.status)&&ck&&ck.missing&&ck.missing.length)out.push(b('warn',I.cam,`Delivered, ${ck.missing.length} photo${ck.missing.length>1?'s':''} missing`,esc(ck.missing.join(' · ')),'photos'));
 // 1C64: the driver's latest note, until the trip is closed
 const dn=(d.driverNotes||[]).filter(x=>x&&x.text),ln=dn[dn.length-1];
 if(ln&&!['Closed','Cancelled'].includes(d.status))out.push(b('note',I.note,`Note from ${esc(ln.by||'the driver')} · ${esc(fmtAt(ln.at))}${dn.length>1?` <em>(${dn.length} notes)</em>`:''}`,esc(ln.text).replace(/\n/g,'<br>'),'notes'));
 el.innerHTML=out.join('');
 paintDriverNotes();
}
const localDay=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here — the kept time is UTC, so before 8 am it was yesterday (a new delivery too)
const fmtAtY=v=>{const t=new Date(v||'');return !v||isNaN(t)?String(v||''):t.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};   // 1D21: the history in our own time, not UTC
function fmtAt(v){const t=new Date(v);return isNaN(t)?String(v||''):t.toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})}
/** 1C64: what the driver wrote from the link (newest first) — kept with the delivery, only the driver can take one back */
function paintDriverNotes(){const el=$('#dlDrvNotes',app),d=state.cur;if(!el||!d)return;const dn=(d.driverNotes||[]).filter(x=>x&&x.text);
 el.innerHTML=dn.length?`<h4 class="dl-sub">From the driver</h4><ul class="dl-drvnotes">${dn.slice().reverse().map(x=>`<li><div><b>${esc(x.by||'Driver')}</b><time>${esc(fmtAt(x.at))}</time></div><p>${esc(x.text).replace(/\n/g,'<br>')}</p></li>`).join('')}</ul><h4 class="dl-sub">Office notes</h4>`:''}
function paintChecks(){const el=$('#dlChecks',app);if(!el)return;const ck=state.cur.checklist||{done:0,total:8};
 el.innerHTML=`${ring(ck.done,ck.total)}<span><b>${ck.done} of ${ck.total}</b> required</span>`}
function paintTimes(){
 const d=state.cur;for(const [k] of TIME_LABELS){const el=$('#dlT_'+k,app);if(el&&document.activeElement!==el)el.value=(d.times||{})[k]||''}
 paintEta();paintTimeChecks();
 const w=d.waiting,el=$('#dlWaiting',app);if(!el)return;
 if(!w||(w.factoryHours==null&&w.siteHours==null)){el.innerHTML=`<div class="dl-emptybox small">${I.clock}<span>Shown when the arrival and leaving times are in.</span></div>`;return}
 const part=(label,h,over)=>h==null?'':`<div class="dl-wait${over?' over':''}"><span>${label}</span><b>${h} h</b><em>${over?over+' h over':'within the free hours'}</em></div>`;
 el.innerHTML=part('At the factory',w.factoryHours,w.factoryOver)+part('At the site',w.siteHours,w.siteOver)+(w.chargeableHours?`<div class="dl-wait total"><span>Waiting a haulier may charge</span><b>${w.chargeableHours} h</b></div>`:'');
}
// 1C61: the times in order, and how long each part of the trip took (worked out as you type)
function liveTimes(){const t={};for(const [k] of TIME_LABELS){const el=$('#dlT_'+k,app);t[k]=el?el.value:((state.cur.times||{})[k]||'')}return t}
const hrs=ms=>Math.round(ms/36e5*10)/10;
function fmtH(h){if(h==null)return '—';if(h<1)return Math.round(h*60)+' min';return (Math.round(h*10)/10)+' h'}
function paintTimeChecks(){
 const t=liveTimes(),warn=$('#dlTimeWarn',app),spans=$('#dlSpans',app);
 const msgs=[];let prev=null;
 for(const [k,l] of TIME_LABELS){const v=t[k];if(!v)continue;const ms=Date.parse(v);if(isNaN(ms))continue;
  if(prev&&ms<prev.ms)msgs.push(`<b>${esc(l)}</b> is before <b>${esc(prev.l)}</b>`);
  if(ms>Date.now()+3600e3)msgs.push(`<b>${esc(l)}</b> is in the future`);
  prev={ms,l}}
 if(warn)warn.innerHTML=msgs.length?`${I.warn}<span>Check the times: ${msgs.join(' · ')}.</span>`:'';
 if(!spans)return;
 const at=k=>t[k]?Date.parse(t[k]):NaN,gap=(a,b)=>{const x=at(a),y=at(b);return isNaN(x)||isNaN(y)||y<x?null:hrs(y-x)};
 const r=state.cur.route||state.full,plan=r&&r.lorryMin!=null?Math.round(r.lorryMin/6)/10:null;
 const parts=[['At the factory',gap('arrived','departed'),'f'],['On the road',gap('departed','siteArrived'),'r'],['At the site',gap('siteArrived','delivered'),'s']];
 const total=gap('arrived','delivered');const sum=parts.reduce((a,p)=>a+(p[1]||0),0);
 if(!parts.some(p=>p[1]!=null)){spans.innerHTML=`<p class="dl-faint">Shown when two times in a row are in — e.g. arrived and left the factory.</p>`;return}
 const road=parts[1][1];
 spans.innerHTML=`<div class="dl-span-bar" aria-hidden="true">${parts.filter(p=>p[1]).map(p=>`<i class="${p[2]}" style="flex:${Math.max(p[1],sum*0.04)}"></i>`).join('')}</div>
  <ul class="dl-span-list">${parts.map(p=>`<li class="${p[2]}"><i></i><span>${p[0]}</span><b>${fmtH(p[1])}</b>${p[2]==='r'&&road!=null&&plan!=null?`<em class="${road>plan*1.5?'slow':''}">planned ~${fmtH(plan)}</em>`:''}</li>`).join('')}
  ${total!=null?`<li class="t"><i></i><span>Arrived → delivered</span><b>${fmtH(total)}</b></li>`:''}</ul>`;
}
// 1C62: each photo step can carry a note for the others — what happened, what to look at. It saves itself.
const NOTE_HINT={arrival:'e.g. arrived 40 min early, waited at gate 2',front:'e.g. two crates re-strapped before leaving',back:'e.g. tail lift used',left:'e.g. tarpaulin torn on the left, taped',right:'',
 marks:'e.g. case 7 label missing — written by hand',unload:'e.g. unloaded with the site crane, 2 h',pod:'e.g. signed by the site clerk, stamp unclear',damage:'What is damaged, how it happened, who was told',deck:'e.g. deck wet, cleaned first',other:'e.g. weighbridge 18.2 t'};
function noteText(d,k){return state.noteDraft[k]!=null?state.noteDraft[k]:(((d.stepNotes||{})[k]||{}).text||'')}
function noteMeta(d,k){const n=(d.stepNotes||{})[k];return n&&n.text&&n.at?`${esc(n.by||'')} · ${esc(when(n.at))}`:''}
function noteHtml(d,s){const k=s.key,t=noteText(d,k);
 if(!t&&!state.noteOpen[k])return `<button type="button" class="dl-note-add" data-note-add="${k}">${I.note}<span>Add a note</span></button>`;
 return `<div class="dl-step-note"><label class="sr" for="dlNote_${k}">Note — ${esc(s.label)}</label>
  <textarea id="dlNote_${k}" data-note="${k}" rows="${Math.min(6,Math.max(2,t.split('\n').length))}" maxlength="1000" placeholder="${esc(NOTE_HINT[k]?NOTE_HINT[k]:'What should the others know about this part?')}">${esc(t)}</textarea>
  <small class="dl-note-st" data-note-st="${k}" aria-live="polite">${noteMeta(d,k)}</small></div>`}
let noteChain=Promise.resolve();const noteTimers={};
const sleepMs=ms=>new Promise(r=>setTimeout(r,ms));
function noteStatus(k,st,msg){const el=$(`[data-note-st="${k}"]`,app);if(!el)return;el.classList.toggle('bad',st==='error');
 el.innerHTML=st==='saving'?'Saving…':st==='typing'?'':st==='error'?esc('Not saved — '+(msg||'try again'))+' · it is kept here and saved with the next Save':(state.cur?noteMeta(state.cur,k)||'Saved':'')}
function queueNote(k,delay){clearTimeout(noteTimers[k]);noteTimers[k]=setTimeout(()=>{delete noteTimers[k];noteChain=noteChain.then(()=>saveNote(k)).catch(()=>{})},delay)}
function flushNotes(){for(const k of Object.keys(noteTimers)){clearTimeout(noteTimers[k]);delete noteTimers[k];noteChain=noteChain.then(()=>saveNote(k)).catch(()=>{})}return noteChain}
async function saveNote(k,again){
 const d=state.cur;if(!d||!d.id)return;const text=state.noteDraft[k];if(text==null)return;
 const id=d.id;for(let i=0;state.busy&&i<80;i++)await sleepMs(150);
 const cur=state.cur&&state.cur.id===id?state.cur:null;if(!cur)return;
 if(text.trim()===(((cur.stepNotes||{})[k]||{}).text||'').trim()){if(state.noteDraft[k]===text)delete state.noteDraft[k];noteStatus(k,'saved');return}
 noteStatus(k,'saving');
 try{const j=await post('/api/deliveries',{id,updatedAt:cur.updatedAt,stepNotes:{[k]:text}});const c=state.cur;
  if(c&&c.id===id){c.updatedAt=j.delivery.updatedAt;c.stepNotes=j.delivery.stepNotes||{};c.history=j.delivery.history;c.status=j.delivery.status}
  if(state.noteDraft[k]===text)delete state.noteDraft[k];noteStatus(k,'saved')}
 catch(e){
  // a photo arrived (or a colleague saved) a moment ago: take the new version and try once more
  if(!again&&/changed this delivery/i.test(e.message||'')){try{const f=await api('/api/deliveries/'+id);const c=state.cur;if(c&&c.id===id){c.updatedAt=f.delivery.updatedAt;c.stepNotes=f.delivery.stepNotes||{}}return saveNote(k,true)}catch(_){}}
  noteStatus(k,'error',e.message)}
}
// 1C63: the photo / document list of this delivery (its own, the team's standard one, or the built-in one)
const STAGE_NAMES=['Planned','At factory','Loaded','On the way','At site','Delivered','Any time'];
function baseSteps(d){return (d&&d.steps&&d.steps.length)?d.steps:((state.options&&state.options.steps)||[])}
// 1C64: the signed DO / POD of every drop on the way (the same keys as the server: sp_ + the drop's id)
const stopKey=id=>'sp_'+String(id).replace(/[^a-z0-9]/g,'').slice(0,12);
function stepsOf(d){const base=baseSteps(d),st=(d&&d.stops)||[];if(!st.length)return base;
 return base.concat(st.map((x,i)=>({key:stopKey(x.id),label:`Signed DO / POD — drop ${i+1} · ${x.name||''}`,hint:'The DO signed at this drop, or a photo of the goods unloaded there',required:true,stage:'At site',stop:x.id})))}
const stepLabel=(d,k)=>(stepsOf(d).find(s=>s.key===k)||{}).label||k;
const canStandard=()=>['admin','manager','coo'].includes(String((window.BM_CURRENT_USER||{}).role||'').toLowerCase());
const slug=t=>String(t).toLowerCase().replace(/[^a-z]+/g,'-');
// who did what
function ago(iso){if(!iso)return '';const t=new Date(iso),n=new Date();if(isNaN(t))return '';const same=t.toDateString()===n.toDateString();
 const y=new Date(n);y.setDate(n.getDate()-1);if(same)return t.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});if(t.toDateString()===y.toDateString())return 'yesterday';
 return t.toLocaleDateString('en-GB',{day:'2-digit',month:'short'})}
function whoShort(x){const c=x.createdBy||'',u=x.updatedBy||'',ed=x.updatedAt&&x.updatedAt!==x.createdAt;
 return [c?'By '+c:'',ed?(u&&u!==c?'Edited by '+u:'Edited')+' · '+ago(x.updatedAt):''].filter(Boolean)}
function whoTitle(x){return [x.createdBy?'Created by '+x.createdBy+(x.createdAt?' · '+new Date(x.createdAt).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):''):'',x.updatedBy?'Last change by '+x.updatedBy+(x.updatedAt?' · '+new Date(x.updatedAt).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):'')+(x.lastChange?' ('+x.lastChange+')':''):''].filter(Boolean).join('\n')}
function whoLine(d){if(!d.id)return '';const h=d.history||[],last=h[h.length-1]||{};
 return `<small class="dl-head-who">${d.createdBy?'Created by <b>'+esc(d.createdBy)+'</b>'+(d.createdAt?' · '+esc(ago(d.createdAt)):''):''}${d.updatedBy&&d.updatedAt!==d.createdAt?' · last change by <b>'+esc(d.updatedBy)+'</b> · '+esc(ago(d.updatedAt))+(last.what&&last.what!=='Saved'?' ('+esc(last.what)+')':''):''}</small>`}
// 1C64: the times in order — the drops on the way come after leaving the factory, before the last drop
function timeline(d){const st=d.stops||[],out=[];const last=st.length?(' — last drop'+(d.to?' · '+d.to:'')):'';
 for(const [k,l] of TIME_LABELS){if(k==='siteArrived')st.forEach((x,i)=>{out.push({stop:x.id,kind:'arrived',label:`Arrived at drop ${i+1} · ${x.name||''}`},{stop:x.id,kind:'delivered',label:`Unloaded at drop ${i+1} · ${x.name||''}`})});
  out.push({k,label:(k==='siteArrived'||k==='delivered')&&last?l+last:l})}return out}
function whoStop(d,sid,kind){const b=((d.stopTimesBy||{})[sid]||{})[kind];if(!b||!b.by||!(((d.stopTimes||{})[sid]||{})[kind]))return '';
 return `<small class="dl-tby">${b.how==='now'?'Now · ':''}by ${esc(b.by)}${b.at?' · '+esc(ago(b.at)):''}${b.loc&&b.loc.lat!=null?` · <a class="dl-loc" href="https://www.google.com/maps?q=${encodeURIComponent(b.loc.lat+','+b.loc.lon)}" target="_blank" rel="noopener">${I.pin||''}<span>${esc(placeOf(d,b.loc))}</span></a>`:''}</small>`}
function whoTime(d,k){const b=(d.timesBy||{})[k];const pend=(state.timesLoc||{})[k];
 if(pend&&pend.wait)return `<small class="dl-tby"><span class="dl-loc-wait">Finding where you are…</span></small>`;
 if(!(b&&b.by&&(d.times||{})[k]))return '';
 return `<small class="dl-tby">${b.from==='photo'?'from the photo · ':b.how==='now'?'Now · ':''}by ${esc(b.by)}${b.at?' · '+esc(ago(b.at)):''}${locHtml(d,b,k)}</small>`}
// 1C63: Now keeps where it was pressed — near the factory / the site (from the places chosen on Trip), with a map link
const kmBetween=(a,b)=>{const R=6371,r=x=>x*Math.PI/180,dl=r(b.lat-a.lat),dn=r(b.lon-a.lon);const h=Math.sin(dl/2)**2+Math.cos(r(a.lat))*Math.cos(r(b.lat))*Math.sin(dn/2)**2;return 2*R*Math.asin(Math.sqrt(h))};
function placeOf(d,l){const near=[['from',d.fromGeo],['to',d.toGeo]].filter(([,g])=>g&&g.lat!=null&&g.lon!=null).map(([k,g])=>({k,name:g.name||(k==='from'?d.from:d.to)||(k==='from'?'the factory':'the site'),km:kmBetween(l,g)})).sort((a,b)=>a.km-b.km)[0];
 const ll=`${(+l.lat).toFixed(5)}, ${(+l.lon).toFixed(5)}`;if(!near)return ll;
 return near.km<1?`at ${near.name}`:`${near.km<10?near.km.toFixed(1):Math.round(near.km)} km from ${near.name}`}
function locHtml(d,b,k){
 if(b.loc&&b.loc.lat!=null)return ` · <a class="dl-loc" href="https://www.google.com/maps?q=${encodeURIComponent(b.loc.lat+','+b.loc.lon)}" target="_blank" rel="noopener" title="${b.loc.chosen?'Place picked by '+esc(b.locBy||b.by||'')+' (no location on the device)':'Where Now was pressed'+(b.loc.acc?' (± '+b.loc.acc+' m)':'')} — open the map">${I.pin||''}<span>${esc(placeOf(d,b.loc))}${b.loc.chosen?' (picked)':''}</span></a>`;
 if(b.locNote)return ` · <span class="dl-loc off" title="No location was recorded">${esc(b.locNote)}</span>${k&&state.cur&&state.cur.id===d.id?` <button type="button" class="dl-linkbtn dl-setplace" data-setplace="${esc(k)}">Set the place</button>`:''}`;return ''}
// 1C63: the GPS first; a computer without one (or a slow fix) is asked again the ordinary way (Wi-Fi / network)
function whereNow(){return new Promise(res=>{
 if(!navigator.geolocation)return res({note:'No location on this device'});
 if(window.isSecureContext===false)return res({note:'No location (the page needs https)'});
 let done=false;const fin=v=>{if(!done){done=true;res(v)}};const t=setTimeout(()=>fin({note:'No location (took too long)'}),20000);
 const ok=p=>{clearTimeout(t);fin({lat:+p.coords.latitude.toFixed(6),lon:+p.coords.longitude.toFixed(6),acc:Math.round(p.coords.accuracy||0)})};
 const why=e=>e&&e.code===1?'Location blocked in the browser':e&&e.code===3?'No location (took too long)':'This device could not find its location';
 navigator.geolocation.getCurrentPosition(ok,e=>{if(e&&e.code===1){clearTimeout(t);return fin({note:why(e)})}
  navigator.geolocation.getCurrentPosition(ok,e2=>{clearTimeout(t);fin({note:why(e2)})},{enableHighAccuracy:false,timeout:11000,maximumAge:600000})},
  {enableHighAccuracy:true,timeout:7000,maximumAge:60000})})}
// the place of a time without one: picked (at the factory / at the site) or asked again
function placeDialog(k){const d=state.cur;const ops=[['from',d.fromGeo,d.from],['to',d.toGeo,d.to]].filter(([,g])=>g&&g.lat!=null);
 const m=document.createElement('div');m.className='dl-ask';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-labelledby','dlPlT');
 const lab=(TIME_LABELS.find(x=>x[0]===k)||[k,k])[1];
 m.innerHTML=`<div class="dl-ask-box dl-place-box"><div class="dl-ask-ico">${I.pin||''}</div><h3 id="dlPlT">Where was “${esc(lab)}”?</h3>
  <p>This device did not give its location. Pick the place, or try again${/blocked/i.test(((d.timesBy||{})[k]||{}).locNote||'')?' after allowing Location for this site in the browser (the icon left of the address)':' — on a computer, turn on Location in Windows Settings → Privacy & security'}.</p>
  <div class="dl-place-ops">${ops.map(([w,g,n])=>`<button type="button" class="dl-btn" data-pl="${w}">${I.pin||''}<span>At ${esc(g.name||n||(w==='from'?'the factory':'the site'))}</span></button>`).join('')}
  <button type="button" class="dl-btn" data-pl="again">${I.cloud||''}<span>Try my location again</span></button></div>
  ${ops.length?'':'<p class="dl-faint">Pick From and To on Trip &amp; vehicle to choose the factory or the site here.</p>'}
  <div class="dl-ask-btns"><button type="button" class="dl-btn" data-pl="no">Cancel</button></div></div>`;
 const was=document.activeElement,close=()=>{m.remove();document.removeEventListener('keydown',key,true);try{was&&was.focus()}catch(_){}};
 const key=e=>{if(e.key==='Escape'){e.preventDefault();close()}};
 m.addEventListener('click',async e=>{const b=e.target.closest('[data-pl]');if(!b){if(e.target===m)close();return}const w=b.dataset.pl;if(w==='no')return close();
  state.timesLoc=state.timesLoc||{};
  if(w==='again'){b.disabled=true;b.querySelector('span').textContent='Finding where you are…';const r=await whereNow();if(r.note){b.disabled=false;b.querySelector('span').textContent='Try my location again';toast(r.note,true);return}state.timesLoc[k]=r}
  else{const g=w==='from'?d.fromGeo:d.toGeo;state.timesLoc[k]={lat:g.lat,lon:g.lon,acc:null,chosen:w}}
  close();state.dirty=true;await save(true);paintEditor()});
 document.addEventListener('keydown',key,true);app.append(m);(m.querySelector('[data-pl]')||m.querySelector('button')).focus()}
// ── 1C63: the list of photos / documents can be changed for this delivery (and, by a manager, for all new ones) ──
function goStage(st){
 state.tab='photos';$$('.dl-tabs [data-tab]',app).forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab==='photos')));$$('.dl-tabpanel',app).forEach(p=>p.hidden=p.id!=='dlPanel_photos');
 const sec=$('#dlStage_'+slug(st),app);
 if(sec){sec.scrollIntoView({block:'start',behavior:'smooth'});sec.classList.add('flash');setTimeout(()=>sec.classList.remove('flash'),1200)}
 else{$('.dl-list-bar',app)?.scrollIntoView({block:'start',behavior:'smooth'});toast(`Nothing to attach at “${st}” yet — Customise the list to add an item`)}}
function startListEdit(){state.listEdit=baseSteps(state.cur).map(s=>Object.assign({stage:'Any time',hint:''},s));state.listStd=false;paintPhotos();setTimeout(()=>$('.dl-le-name',app)?.focus(),30)}
function leMove(i,dir){const L=state.listEdit,st=L[i].stage;let j=i+dir;while(j>=0&&j<L.length&&L[j].stage!==st)j+=dir;if(j<0||j>=L.length)return;[L[i],L[j]]=[L[j],L[i]];paintPhotos();$(`[data-le-${dir<0?'up':'down'}="${j}"]`,app)?.focus()}
function paintListEdit(){
 const d=state.cur,el=$('#dlSteps',app),L=state.listEdit;if(!el||!L)return;
 L.sort((a,b)=>STAGE_NAMES.indexOf(a.stage)-STAGE_NAMES.indexOf(b.stage));
 const count=k=>(d.photos||[]).filter(p=>p.step===k).length;
 const first=i=>!L.slice(0,i).some(x=>x.stage===L[i].stage),last=i=>!L.slice(i+1).some(x=>x.stage===L[i].stage);
 const row=i=>{const s=L[i],c=count(s.key);return `<div class="dl-le-row" data-le="${i}">
  <div class="dl-le-move"><button type="button" class="dl-icon" data-le-up="${i}" aria-label="Move up"${first(i)?' disabled':''}>${I.up}</button><button type="button" class="dl-icon" data-le-down="${i}" aria-label="Move down"${last(i)?' disabled':''}>${I.down2}</button></div>
  <div class="dl-le-fields"><input class="dl-le-name" data-le-f="label" data-i="${i}" value="${esc(s.label)}" maxlength="60" placeholder="Name — e.g. Cargo on the lorry" aria-label="Name">
   <input class="dl-le-hint" data-le-f="hint" data-i="${i}" value="${esc(s.hint||'')}" maxlength="160" placeholder="What to take (optional)" aria-label="What to take"></div>
  <div class="dl-le-opts"><select class="dl-le-stage" data-le-f="stage" data-i="${i}" aria-label="Stage">${STAGE_NAMES.map(st=>`<option${st===s.stage?' selected':''}>${st}</option>`).join('')}</select>
   <label class="dl-le-req" title="Needed for the photo count"><input type="checkbox" data-le-f="required" data-i="${i}"${s.required?' checked':''}><span>Needed</span></label>
   ${c?`<em class="dl-le-n" title="${c} file${c>1?'s':''} in this item">${I.cam}${c}</em>`:''}
   <button type="button" class="dl-icon dl-le-del" data-le-del="${i}" aria-label="Delete ${esc(s.label||'this item')}" title="Delete this item">${I.trash}</button></div></div>`};
 el.innerHTML=`<div class="dl-listedit" role="group" aria-label="Customise the list"><div class="dl-le-head"><b>${I.list}Customise the list${d.no?' of '+esc(d.no):''}</b>
   <span>Delete what you do not need, add your own (for example the cargo on the lorry), rename, or move an item to another stage. Nothing is lost — the files and note of a deleted item move to “Other”.</span></div>
  ${STAGE_NAMES.map(st=>{const idx=L.map((s,i)=>i).filter(i=>L[i].stage===st);
   return `<section class="dl-le-group${idx.length?'':' is-blank'}" data-le-group="${esc(st)}"><h4>${esc(st)}</h4>${idx.map(row).join('')}<button type="button" class="dl-note-add" data-le-add="${esc(st)}">${I.plus}<span>Add an item${idx.length?'':' at '+esc(st)}</span></button></section>`}).join('')}
  <div class="dl-le-extra">${canStandard()?`<label class="dl-le-std"><input type="checkbox" id="dlLeStd"${state.listStd?' checked':''}><span>Also make this the standard list for new deliveries</span></label>`:''}
   <button type="button" class="dl-btn dl-small" data-act="list-reset" title="Load the standard list (then Save)">Load the standard list</button></div>
  <div class="dl-le-foot"><span class="dl-le-sp"></span><button type="button" class="dl-btn" data-act="list-cancel">Cancel</button><button type="button" class="dl-btn dl-primary" data-act="list-save">${I.ok}<span>Save the list</span></button></div></div>`}
async function saveListEdit(){
 const d=state.cur,L=state.listEdit.map(s=>({key:s.key,label:String(s.label||'').trim(),hint:String(s.hint||'').trim(),required:!!s.required,stage:s.stage||'Any time'}));
 const blank=L.findIndex(s=>!s.label);if(blank>=0){toast('Every item needs a name',true);$(`.dl-le-name[data-i="${blank}"]`,app)?.focus();return}
 if(!L.length){toast('Keep at least one item',true);return}
 const std=!!$('#dlLeStd',app)?.checked;
 try{
  // saved with the rest of the form (anything typed and not saved yet goes along, nothing is overwritten)
  const before=d.steps;d.steps=L;
  if(d.id){state.dirty=true;await save(true);if(state.dirty){d.steps=before;return}}
  else state.dirty=true;
  if(std){const r=await post('/api/deliveries/steps',{steps:L});state.options.teamSteps=r.teamSteps;state.options.steps=r.teamSteps||state.options.builtInSteps;toast('Saved — and it is now the standard list for new deliveries')}
  else toast(d.id?'List saved':'List set — it is kept when the delivery is created');
  state.listEdit=null;state.tab='photos';paintEditor()}
 catch(e){toast(e.message,true)}
}
function paintPhotos(){
 const d=state.cur,el=$('#dlSteps',app);if(!el)return;
 const ae=document.activeElement,focusNote=ae&&ae.dataset&&ae.dataset.note,sel=focusNote?[ae.selectionStart,ae.selectionEnd]:null;const steps=stepsOf(d);
 if(state.listEdit){paintListEdit();return}
 const row=(s,n)=>{
  const ps=(d.photos||[]).filter(p=>p.step===s.key),done=ps.length>0;
  return `<div class="dl-step${done?' done':''}${s.required?'':' opt'}" data-step-row="${esc(s.key)}"><div class="dl-step-main"><i class="dl-step-n">${done?I.ok:(s.required?n:'+')}</i>
   <div class="dl-step-text"><b>${esc(s.label)}${s.required?'':'<em class="dl-opt">if needed</em>'}</b>${s.hint?`<span>${esc(s.hint)}</span>`:''}</div>
   <div class="dl-step-act"><label class="dl-btn dl-cam" title="Take a photo">${I.cam}<span>${done?'Add':'Take photo'}</span><input type="file" accept="image/*" capture="environment" data-step="${esc(s.key)}" hidden></label>
   <label class="dl-icon-btn" title="Attach proof — a photo (JPG, PNG…) or a PDF" aria-label="Attach a photo or a PDF — ${esc(s.label)}">${I.clipx}<input type="file" accept="image/*,application/pdf,.pdf,.png,.jpg,.jpeg,.webp,.heic,.heif" multiple data-step="${esc(s.key)}" hidden></label></div></div>
   ${ps.length?`<div class="dl-thumbs">${ps.map(p=>thumb(d,p,s.key)).join('')}</div>`:''}${d.id?noteHtml(d,s):''}</div>`};
 // grouped by the stage of the delivery — the stage it is in now is marked
 const curStage=d.status==='Closed'?'Delivered':d.status;let n=0;
 const head=`<div class="dl-list-bar"><span>${I.list}<b>${steps.length} item${steps.length===1?'':'s'}</b>${d.steps&&d.steps.length?'<em>own list</em>':(state.options&&state.options.teamSteps?'<em>standard list</em>':'')}</span>
  <button type="button" class="dl-btn dl-small" data-act="list-edit">${I.edit}<span>Customise the list</span></button></div>`;
 el.innerHTML=head+STAGE_NAMES.map(st=>{const items=steps.filter(s=>(s.stage||'Any time')===st);if(!items.length)return '';
  const got=items.reduce((a,s)=>a+(d.photos||[]).filter(p=>p.step===s.key).length,0);
  return `<section class="dl-stage${st===curStage?' now':''}" id="dlStage_${slug(st)}" data-stage="${esc(st)}"><h4 class="dl-stage-h"><i aria-hidden="true"></i>${esc(st)}${st===curStage?'<em>now</em>':''}<small>${got?got+' file'+(got===1?'':'s'):''}</small></h4>
   ${items.map(s=>row(s,s.required?++n:0)).join('')}</section>`}).join('');
 if(focusNote){const t=$(`[data-note="${focusNote}"]`,app);if(t){t.focus({preventScroll:true});try{t.setSelectionRange(sel[0],sel[1])}catch(_){}}}
}
function thumb(d,p,step){
 const src='/api/deliveries/'+d.id+'/photo/'+p.id;
 const ai=p.ai&&(p.ai.plate||p.ai.doNumber)?`<span class="dl-ai">${I.ai}${esc([p.ai.plate,p.ai.doNumber?'DO '+p.ai.doNumber:''].filter(Boolean).join(' · '))}</span>`:'';
 const when=p.takenAt?new Date(p.takenAt).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 return `<figure class="dl-thumb"><a href="${src}" target="_blank" rel="noopener" title="Open" data-photo="${esc(p.id)}">${`<img src="${src}?thumb=1" alt="${esc(step)} ${p.type==='application/pdf'?'PDF':'photo'}" loading="lazy">`}${p.type==='application/pdf'?'<span class="dl-pdf">PDF</span>':''}</a>
  <figcaption>${esc(when)}${p.by?`<span class="dl-by" title="Added by ${esc(p.by)}${p.at?' · '+esc(new Date(p.at).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})):''}">${esc(p.by)}</span>`:''}${ai}</figcaption>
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
 const d=state.cur;if(!d||!d.id)return;const v=d.vehicle||{},L=d.links||{},w=d.waiting||{};const steps=stepsOf(d);
 const rows=[['Date',d.date],['Request',L.tripLabel],['Work order',L.woNo],['Project',L.projectNo],['DO no.',L.doNo],['From',d.from],['To',d.to],['Cargo',d.cargo],['Vehicle ordered',d.ordered],
  ['Vehicle that came',[v.type,v.feet?v.feet+'ft':'',v.tonnes?v.tonnes+'T':'',v.fenceFt?'fence '+v.fenceFt+'ft':''].filter(Boolean).join(' · ')],['Plate',v.plate],['Haulier',v.haulier],['Driver',[v.driver,v.phone].filter(Boolean).join(' · ')]];
 const times=TIME_LABELS.map(([k,l])=>[l,String((d.times||{})[k]||'').replace('T',' ')]);
 const win=window.open('','_blank');if(!win){toast('Allow pop-ups to print the report',true);return}
 const sn=d.stepNotes||{};
 const photos=steps.map(s=>{const ps=(d.photos||[]).filter(p=>p.step===s.key),note=(sn[s.key]||{}).text;if(!ps.length&&!note)return '';
  return `<section class="st"><h3>${esc(s.label)}</h3>${note?`<p class="note">${esc(note).replace(/\n/g,'<br>')}<small> — ${esc((sn[s.key]||{}).by||'')}${(sn[s.key]||{}).at?', '+esc(when(sn[s.key].at)):''}</small></p>`:''}<div class="grid">${ps.map(p=>`<figure><img class="ph" src="/api/deliveries/${d.id}/photo/${p.id}${p.type==='application/pdf'?'?thumb=1':''}"><figcaption>${p.takenAt?esc(when(p.takenAt)):''}${p.by?' · '+esc(p.by):''}</figcaption></figure>`).join('')}</div></section>`}).join('');
 // 1C63: the report on BoilerMech paper — the logo, the route, two blocks, the times as a timeline (who, where), the
 // photos by stage and the signatures; no browser header / footer (the page has no margin, the body has)
 const tb=d.timesBy||{},me=(window.BM_CURRENT_USER||{}).displayName||'';
 const fmtT=v=>{if(!v)return '';const t=new Date(v);return isNaN(t)?String(v).replace('T',' '):t.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
 const tlRows=timeline(d);
 const tl=tlRows.map((r,i)=>{const k=r.k,l=r.label;const v=r.stop?((d.stopTimes||{})[r.stop]||{})[r.kind]:(d.times||{})[k],b=(r.stop?((d.stopTimesBy||{})[r.stop]||{})[r.kind]:tb[k])||{};const where=b.loc&&b.loc.lat!=null?placeOf(d,b.loc):b.locNote||'';
  return `<li class="${v?'on':''}"><i>${i+1}</i><b>${esc(l)}</b><span>${v?esc(fmtT(v)):'—'}</span>${v&&b.by?`<small>${b.from==='photo'?'from the photo · ':b.how==='now'?'Now · ':''}${esc(b.by)}</small>`:''}${v&&where?`<small class="loc">${esc(where)}</small>`:''}</li>`}).join('');
 const blk=(t,rs)=>{rs=rs.filter(r=>r[1]);return rs.length?`<div class="blk"><h4>${t}</h4><dl>${rs.map(r=>`<dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd>`).join('')}</dl></div>`:''};
 const many=(d.jobs||[]).length>1;
 const trip=blk('Trip',[['Date',d.date?fmtDate(d.date):''],['Request',L.tripLabel],...(many?[['Jobs',d.jobs.length+' on this lorry — see below']]:[['Work order',L.woNo],['Project',L.projectNo],['DO no.',L.doNo]]),['Cargo',d.cargo]]);
 // 1C64: the jobs on the lorry and how the cost is shared
 let jobsHtml='';
 if(many&&window.BMJobs){const sh=BMJobs.shares(d.jobs,d.stops||[],d.split,(d.route||{}).km),wt=woTotal(d),rm=wt?BMJobs.splitAmount(wt.amount,sh.shares):{};
  const dn=id=>{if(!id)return d.to||'Last drop';const i=(d.stops||[]).findIndex(x=>x.id===id);return i<0?(d.to||'Last drop'):'Drop '+(i+1)+' · '+d.stops[i].name};
  jobsHtml=`<div class="sec">Jobs on this lorry · shared ${esc(sh.label)}${wt?' · '+esc(wt.no)+' RM '+wt.amount.toLocaleString('en-MY',{minimumFractionDigits:2})+' before SST':''}</div>
   <table class="jobs"><thead><tr><th>#</th><th>Project</th><th>Work order</th><th>DO no.</th><th>Customer</th><th>Cargo</th><th>Size</th><th>Unloaded at</th><th>Share</th>${wt?'<th>RM</th>':''}</tr></thead><tbody>
   ${d.jobs.map((j,i)=>`<tr><td>${i+1}</td><td>${esc(j.project||'')}</td><td>${esc(j.wo||'')}</td><td>${esc(j.doNo||'')}</td><td>${esc(j.customer||'')}</td><td>${esc(j.cargo||'')}</td><td>${esc(BMJobs.size(j))}</td><td>${esc(dn(j.drop))}</td><td><b>${sh.shares[j.id]??'—'} %</b></td>${wt?`<td>${rm[j.id]!=null?rm[j.id].toLocaleString('en-MY',{minimumFractionDigits:2}):''}</td>`:''}</tr>`).join('')}</tbody></table>`}
 const veh=blk('Vehicle',[['Ordered',d.ordered],['Came',rows[9][1]],['Plate',v.plate],['Haulier',v.haulier],['Driver',[v.driver,v.phone].filter(Boolean).join(' · ')]]);
 const rt=d.route||{},km=rt.km!=null?Math.round(rt.km)+' km':'';
 const st=String(d.status||'');const stc={Delivered:'#11915a',Closed:'#64748b',Cancelled:'#dc2626','On the way':'#d97706',Loaded:'#4f46e5',Planned:'#475569'}[st]||'#475569';
 win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(d.no)} delivery report</title><style>
  @page{size:A4;margin:0}*{box-sizing:border-box}
  /* 1C87: tables printed with lines */ @media print{table{border-collapse:collapse!important}th,td{border:1px solid #9aabb6!important}}
  /* 1C87: printed in black and white — no coloured bands, pills or fills (the photos keep their colour) */
  @media print{.pill{background:#fff!important;color:#0f172a!important;border:1px solid #0f172a}.route{background:none!important;border:1px solid #cbd5e1}.warn,.wait{background:#fff!important;color:#0f172a!important;border-color:#64748b!important}.tl li.on::before{background:#0f172a!important}.tl li.on i{background:#0f172a!important;border-color:#0f172a!important;color:#fff!important}.note{border-left-color:#0f172a!important;background:#fff!important}}
  body{font:11.5px/1.45 Inter,'Segoe UI',Arial,sans-serif;color:#0f172a;margin:0;padding:0 14mm;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .hd{display:flex;align-items:center;gap:16px;padding-bottom:12px;border-bottom:3px solid #1c4fb8}
  .hd img{height:52px}.hd .t{flex:1}.hd .k{font-size:10px;font-weight:800;letter-spacing:.16em;color:#1c4fb8;text-transform:uppercase}
  .hd h1{font-size:24px;margin:2px 0 0;letter-spacing:-.01em}.hd .r{text-align:right;font-size:10.5px;color:#475569}
  .pill{display:inline-block;margin-top:4px;padding:2px 10px;border-radius:99px;font-size:11px;font-weight:700;color:#fff;background:${stc}}
  .route{display:flex;align-items:center;gap:12px;margin:14px 0 10px;padding:12px 14px;border-radius:10px;background:#f5f7fa;border:1px solid #dbe2ea}
  .route .p{flex:1;min-width:0}.route small{display:block;font-size:9.5px;font-weight:700;letter-spacing:.1em;color:#64748b;text-transform:uppercase}
  .route b{font-size:13.5px}.route .ar{color:#1c4fb8;font-size:20px;font-weight:300}.route .km{font-size:11px;color:#475569;text-align:center}
  .warn{border:1px solid #fca5a5;background:#fef2f2;color:#991b1b;padding:7px 10px;border-radius:8px;margin:8px 0;font-weight:600}
  .two{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:10px 0}
  .blk{border:1px solid #e2e8f0;border-radius:10px;padding:10px 12px;break-inside:avoid}
  h4{margin:0 0 6px;font-size:10px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#1c4fb8}
  dl{display:grid;grid-template-columns:34% 1fr;gap:3px 10px;margin:0}dt{color:#64748b}dd{margin:0;font-weight:600}
  .tl{list-style:none;display:grid;grid-template-columns:repeat(5,1fr);gap:0;margin:4px 0 0;padding:0;counter-reset:x}
  .tl li{position:relative;padding:22px 6px 0;text-align:center;font-size:10.5px;color:#64748b}
  .tl li::before{content:"";position:absolute;top:9px;left:0;right:0;height:2px;background:#e2e8f0}.tl li:first-child::before{left:50%}.tl li:last-child::before{right:50%}
  .tl li.on::before{background:#1c4fb8}.tl i{position:absolute;top:0;left:50%;transform:translateX(-50%);width:20px;height:20px;border-radius:50%;background:#fff;border:2px solid #cbd5e1;font:700 10px/16px Inter,Arial;color:#64748b}
  .tl li.on i{background:#1c4fb8;border-color:#1c4fb8;color:#fff}.tl b{display:block;color:#0f172a;font-size:10.5px;margin:2px 0 1px}.tl span{display:block;font-weight:600;color:#0f172a}
  .tl small{display:block;font-size:9.5px}.tl small.loc{color:#1c4fb8}
  table.jobs{width:100%;border-collapse:collapse;margin:4px 0 10px;font-size:10.5px;break-inside:avoid}table.jobs th{text-align:left;font-size:9.5px;letter-spacing:.06em;text-transform:uppercase;color:#64748b;border-bottom:1.5px solid #cbd5e1;padding:4px 5px}
  table.jobs td{padding:5px;border-bottom:1px solid #e2e8f0}table.jobs td b{color:#1c4fb8}
  .wait{margin:8px 0 0;font-size:11px;color:#92400e;background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:6px 10px}
  .sec{margin:16px 0 6px;font-size:10px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#1c4fb8;border-bottom:1px solid #e2e8f0;padding-bottom:4px}
  .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
  .st{margin:10px 0 4px;break-inside:avoid}.st h3{font-size:12px;margin:0 0 5px}.note{margin:0 0 6px;padding:6px 9px;border-left:3px solid #1c4fb8;background:#f5f7fa;font-size:11px}.note small{color:#64748b}
  figure{margin:0;break-inside:avoid}img.ph{width:100%;height:140px;object-fit:cover;border-radius:6px;border:1px solid #e2e8f0}figcaption{font-size:9.5px;color:#64748b;margin-top:2px}
  .sign{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:26px;break-inside:avoid}.sign div{border-top:1px solid #94a3b8;padding-top:5px;font-size:10px;color:#64748b;height:52px}
  .sign b{display:block;color:#0f172a;font-size:10.5px}
  .ft{position:fixed;left:14mm;right:14mm;bottom:7mm;display:flex;justify-content:space-between;font-size:9px;color:#94a3b8;border-top:1px solid #e2e8f0;padding-top:4px}
  /* 1D21: every page keeps its own space above and below (the second page began at the edge of the paper) */
  table.pg{width:100%;border-collapse:collapse}table.pg>thead>tr>td,table.pg>tbody>tr>td,table.pg>tfoot>tr>td{border:0!important;padding:0!important;vertical-align:top}
  table.pg>thead>tr>td{height:14mm}table.pg>tfoot>tr>td{height:18mm}
  @media screen{body{max-width:210mm;margin:0 auto;box-shadow:0 0 0 1px #e2e8f0}.ft{position:static;margin-top:26px}}
 </style></head><body><table class="pg"><thead><tr><td></td></tr></thead><tbody><tr><td>
  <header class="hd"><img data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy"><div class="t"><div class="k">Delivery report</div><h1>${esc(d.no)}</h1><span class="pill">${esc(st)}</span></div>
   <div class="r">${d.date?'Delivery date <b>'+esc(fmtDate(d.date))+'</b><br>':''}Printed ${esc(new Date().toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}))}${me?'<br>by '+esc(me):''}</div></header>
  <div class="route"><div class="p"><small>From</small><b>${esc(d.from||'—')}</b></div><div><div class="ar">→</div>${km?`<div class="km">${esc(km)}</div>`:''}</div><div class="p" style="text-align:right"><small>To</small><b>${esc(d.to||'—')}</b></div></div>
  ${d.mismatch?`<div class="warn">Vehicle not as ordered — ${esc(d.mismatch)}</div>`:''}
  <div class="two">${trip}${veh}</div>${jobsHtml}
  <div class="sec">Times</div><ol class="tl" style="grid-template-columns:repeat(${Math.min(tlRows.length,7)},1fr)">${tl}</ol>
  ${w.chargeableHours?`<div class="wait">Waiting over the free hours: <b>${esc(w.chargeableHours)} h</b> (free ${esc(w.freeHours)} h at each place)</div>`:''}
  ${photos?`<div class="sec">Photos and documents</div>${photos}`:''}
  ${(d.driverNotes||[]).length?`<div class="sec">Notes from the driver</div>${d.driverNotes.map(x=>`<p><b>${esc(x.by||'Driver')}</b> · ${esc(fmtAt(x.at))}<br>${esc(x.text).replace(/\n/g,'<br>')}</p>`).join('')}`:''}
  ${d.notes?`<div class="sec">Notes</div><p>${esc(d.notes).replace(/\n/g,'<br>')}</p>`:''}
  <div class="sign"><div><b>Driver</b>${esc(v.driver||'')}</div><div><b>Received at site</b>Name, signature and stamp</div><div><b>BoilerMech</b>Name and signature</div></div>
  </td></tr></tbody><tfoot><tr><td></td></tr></tfoot></table>
  <div class="ft"><span>BoilerMech · Delivery ${esc(d.no)}</span><span>${esc([d.from,d.to].filter(Boolean).join(' → '))}</span></div>
  <script>window.onload=()=>setTimeout(()=>print(),500)<\/script></body></html>`);
 win.document.close();
}
// 1D21: the message stands outside the page that is painted again — "Saved" was wiped away before anyone could see it
let toastHost=null;
function toast(msg,bad){if(!toastHost||!toastHost.isConnected){toastHost=document.createElement('div');toastHost.className='dl-app';toastHost.style.display='contents';document.body.append(toastHost)}
 let t=toastHost.querySelector('.dl-toast');if(!t){t=document.createElement('div');t.className='dl-toast';t.setAttribute('role','status');toastHost.append(t);void t.offsetWidth}
 t.textContent=msg;t.classList.toggle('dl-toast-bad',!!bad);t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),bad?6000:3000)}

// ── events ──────────────────────────────────────────────────────────────────────────────────────────────────────
function bind(){
 app.addEventListener('click',async e=>{
  const bn=e.target.closest('[data-banner]');if(bn&&!e.target.closest('[data-tab]')){const o=bn.classList.toggle('open');bn.setAttribute('aria-expanded',String(o));return}
  const tb=e.target.closest('[data-tab]');if(tb){state.tab=tb.dataset.tab;$$('.dl-tabs [data-tab]',app).forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab===state.tab)));$$('.dl-tabpanel',app).forEach(p=>p.hidden=p.id!=='dlPanel_'+state.tab);
   if(!tb.closest('.dl-tabs'))try{$('.dl-tabs',app).scrollIntoView({block:'start',behavior:'smooth'})}catch(_){}return}
  const gb=e.target.closest('[data-group]');if(gb&&!state.cur){state.group=gb.dataset.group;paintList();return}
  const a0=e.target.closest('[data-act]');
  const ra=e.target.closest('[data-row]');
  if(ra&&!state.cur){const id=ra.dataset.id,x=state.list.find(r=>r.id===id);
   if(ra.dataset.row==='edit'){await open(id);state.tab='details';$$('.dl-tabs [data-tab]',app).forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab==='details')));$$('.dl-tabpanel',app).forEach(p=>p.hidden=p.id!=='dlPanel_details');return}
   if(ra.dataset.row==='dup'){duplicate(id);return}
   if(ra.dataset.row==='del'){if(await removeDelivery(x))loadList();return}
   return}
  const sg=e.target.closest('[data-stage-go]');if(sg){goStage(sg.dataset.stageGo);return}
  const le=e.target.closest('[data-le-up],[data-le-down],[data-le-del],[data-le-add]');
  if(le&&state.listEdit){const L=state.listEdit,ds=le.dataset;
   if(ds.leUp!=null)return leMove(+ds.leUp,-1);if(ds.leDown!=null)return leMove(+ds.leDown,1);
   if(ds.leAdd!=null){const k='c_'+Math.random().toString(36).slice(2,8);L.push({key:k,label:'',hint:'',required:false,stage:ds.leAdd});paintPhotos();const i=L.findIndex(x=>x.key===k);$(`.dl-le-name[data-i="${i}"]`,app)?.focus();return}
   if(ds.leDel!=null){const i=+ds.leDel,s=L[i],c=(state.cur.photos||[]).filter(p=>p.step===s.key).length,nt=noteText(state.cur,s.key);
    if(L.length===1){toast('Keep at least one item',true);return}
    if(c||nt){const v=await ask({title:`Delete “${s.label||'this item'}”?`,body:`${c?c+' file'+(c>1?'s':''):''}${c&&nt?' and ':''}${nt?'its note':''} will move to “Other” — nothing is thrown away. The list changes when you press Save the list.`,ok:'Delete',okClass:'dl-danger-btn',icon:I.trash,tone:'bad'});if(v!=='ok')return}
    L.splice(i,1);paintPhotos();return}}
  if(a0&&a0.dataset.act==='list-edit'){startListEdit();return}
  if(a0&&a0.dataset.act==='list-cancel'){state.listEdit=null;paintPhotos();return}
  if(a0&&a0.dataset.act==='list-save'){saveListEdit();return}
  if(a0&&a0.dataset.act==='list-reset'){const src=(state.options&&(state.options.teamSteps||state.options.builtInSteps))||[];state.listEdit=src.map(s=>Object.assign({},s));paintPhotos();toast('The standard list is loaded — press Save the list to use it');return}
  const na=e.target.closest('[data-note-add]');if(na){const k=na.dataset.noteAdd;state.noteOpen[k]=true;paintPhotos();$(`[data-note="${k}"]`,app)?.focus();return}
  const ph=e.target.closest('[data-photo]');if(ph&&state.cur&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&e.button===0){e.preventDefault();viewer(ph.dataset.photo);return}
  const a=e.target.closest('[data-act],[data-open],[data-now],[data-now-stop],[data-read],[data-del],[data-setplace]');if(!a)return;
  if(a.dataset.nowStop){const el=$('#dlST_'+a.dataset.nowStop.replace(':','_'),app);if(!el)return;const n=new Date(),p=x=>String(x).padStart(2,'0');
   el.value=`${n.getFullYear()}-${p(n.getMonth()+1)}-${p(n.getDate())}T${p(n.getHours())}:${p(n.getMinutes())}`;state.dirty=true;if(state.cur.id)save(true);return}
  if(a.dataset.open){open(a.dataset.open);return}
  if(a.dataset.now){const k=a.dataset.now;const el=$('#dlT_'+k,app);const n=new Date(),p=x=>String(x).padStart(2,'0');
   el.value=`${n.getFullYear()}-${p(n.getMonth()+1)}-${p(n.getDate())}T${p(n.getHours())}:${p(n.getMinutes())}`;state.dirty=true;paintTimeChecks();
   // 1C63: where it was pressed (the phone asks once); the time is kept even without a location
   state.timesLoc=state.timesLoc||{};state.timesLoc[k]={wait:true};const lab=el.closest('.dl-f')?.querySelector('span');
   const paintLab=()=>{if(lab){lab.querySelector('.dl-tby')?.remove();const tmp=document.createElement('div');tmp.innerHTML=whoTime({...state.cur,times:{...(state.cur.times||{}),[k]:el.value},timesBy:{...(state.cur.timesBy||{}),[k]:{by:(window.BM_CURRENT_USER||{}).displayName||'you',how:'now',...(state.timesLoc[k].lat!=null?{loc:state.timesLoc[k]}:state.timesLoc[k].note?{locNote:state.timesLoc[k].note}:{})}}},k);if(tmp.firstElementChild)lab.append(tmp.firstElementChild)}};
   paintLab();a.disabled=true;
   const where=await whereNow();a.disabled=false;state.timesLoc[k]=where;paintLab();
   if(state.cur.id)save(true);return}
  if(a.dataset.setplace){placeDialog(a.dataset.setplace);return}
  if(a.dataset.read){aiRead(state.cur.id,a.dataset.read,false);return}
  if(a.dataset.del){if(!(await confirmRemove()))return;try{const j=await post('/api/deliveries/'+state.cur.id+'/photo/'+a.dataset.del+'/delete');state.cur=merge(j.delivery);paintEditor()}catch(err){toast(err.message,true)}return}
  const act=a.dataset.act;
  if(act==='numbering'){numberDialog();return}
  if(act==='driverlink'){const c=state.cur;if(c&&c.id&&c.driverLink&&c.driverLink.active){try{const j=await api('/api/deliveries/'+c.id);if(state.cur===c||state.cur.id===c.id)applyLive(j.delivery,false)}catch(_){}}driverLinkDialog();return}
  if(act==='new'){state.cur=blank();state.full=null;state.dirty=false;state.tab='details';paintEditor();loadLinks();return}
  if(act==='back'){if(!(await leaveEditor()))return;state.cur=null;state.dirty=false;state.tab='';paintList();loadList();try{history.replaceState(null,'','#delivery')}catch(_){}try{app.scrollIntoView({block:'start'})}catch(_){}return}
  if(act==='menu'){openMenu(a);return}
  if(a.closest('.dl-menu'))closeMenu();
  if(act==='share'){share();return}
  if(act==='dup'){if(state.dirty)await save(true);duplicate(state.cur.id);return}
  if(act==='maps'){const u=mapsUrl();if(u)window.open(u,'_blank','noopener');else toast('Pick From and To from the suggestions first (Trip & vehicle)',true);return}
  if(act==='copylink'){if(await copyText(deepLink(state.cur.id)))toast('Link copied');else showText('Link to '+state.cur.no,deepLink(state.cur.id));return}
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
  if(e.target.id==='dlWhen'){state.when=e.target.value;try{localStorage.setItem('bm_dl_when',state.when)}catch(_){}paintList();$('#dlWhen',app)?.focus();return}
  if(e.target.id==='dlSort'){state.sort=e.target.value;try{localStorage.setItem('bm_dl_sort',state.sort)}catch(_){}paintList();$('#dlSort',app)?.focus();return}
  if(e.target.id==='dlStatusSel')state.statusTouched=true;
  if(e.target.id==='dlTrip'){const t=state.trips.find(x=>tripLabel(x)===e.target.value);if(t){
    if(!val('#dlFrom'))$('#dlFrom',app).value=t.origin||'';if(!val('#dlTo'))$('#dlTo',app).value=t.destination||'';
    if(!val('#dlOrdered'))$('#dlOrdered',app).value=tripOrdered(t);if(!val('#dlProject')&&t.project)$('#dlProject',app).value=t.project;
    state.cur.links=Object.assign({},state.cur.links,{tripId:t.id});
    if(t.originGeo&&t.destinationGeo&&!state.cur.fromGeo&&!state.cur.toGeo){state.cur.from=t.origin;state.cur.to=t.destination;state.cur.fromGeo=t.originGeo;state.cur.toGeo=t.destinationGeo;$('#dlFrom',app).value=t.origin||'';$('#dlTo',app).value=t.destination||'';attachPlaces();updateRoute()}}}
  if(e.target.id==='dlWo'){const w=state.orders.find(x=>x.woNo===e.target.value);if(w){state.cur.links=Object.assign({},state.cur.links,{woId:w.id});
    if(!val('#dlProject')&&(w.projects||[]).length)$('#dlProject',app).value=w.projects[0];if(!val('#dlHaulier')&&w.supplier)$('#dlHaulier',app).value=w.supplier}}
  if(e.target.dataset&&e.target.dataset.leF&&state.listEdit){const i=+e.target.dataset.i,f=e.target.dataset.leF,L=state.listEdit;if(!L[i])return;
   if(f==='required')L[i].required=e.target.checked;else if(f==='stage'){const k=L[i].key;L[i].stage=e.target.value;const it=L.splice(i,1)[0];L.push(it);paintPhotos();$(`.dl-le-stage[data-i="${L.findIndex(x=>x.key===k)}"]`,app)?.focus()}else L[i][f]=e.target.value;return}
  if(e.target.id==='dlLeStd'){state.listStd=e.target.checked;return}
  if(app.querySelector('.dl-head')&&!(e.target.dataset&&e.target.dataset.note))state.dirty=true;
 });
 app.addEventListener('input',e=>{if(e.target.id==='dlSearch'){state.filter=e.target.value;const pos=e.target.selectionStart;paintList();const s=$('#dlSearch',app);s.focus();try{s.setSelectionRange(pos,pos)}catch(_){}}
  else if(e.target.dataset&&e.target.dataset.leF&&state.listEdit){const i=+e.target.dataset.i,f=e.target.dataset.leF;if(state.listEdit[i]&&f!=='stage'&&f!=='required')state.listEdit[i][f]=e.target.value}
  else if(e.target.dataset&&e.target.dataset.note){const k=e.target.dataset.note;state.noteDraft[k]=e.target.value;noteStatus(k,'typing');queueNote(k,1200);
   const lines=e.target.value.split('\n').length;e.target.rows=Math.min(8,Math.max(2,lines))}
  else if(app.querySelector('.dl-head')){state.dirty=true;const id=e.target.id||'';
   if(id.startsWith('dlT_'))paintTimeChecks();else if(id==='dlPhone'||id==='dlDriver')paintContact();else if(id==='dlFrom'||id==='dlTo'){paintMaps();if(id==='dlTo'){stopsEd&&stopsEd.set({toName:e.target.value});jobsEd&&jobsEd.set({toName:e.target.value})}}}});
 app.addEventListener('keydown',e=>{const sg=e.target.closest&&e.target.closest('[data-stage-go]');if(sg&&e.target===sg&&(e.key==='Enter'||e.key===' ')){e.preventDefault();goStage(sg.dataset.stageGo);return}
  const bn=e.target.closest&&e.target.closest('[data-banner]');if(bn&&e.target===bn&&(e.key==='Enter'||e.key===' ')){e.preventDefault();bn.click()}});
 app.addEventListener('focusout',e=>{const k=e.target.dataset&&e.target.dataset.note;if(k&&noteTimers[k])queueNote(k,0)});
 // 1C61: Ctrl S saves; closing the tab with unsaved changes asks first
 document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.altKey&&String(e.key).toLowerCase()==='s'&&state.cur&&app.offsetParent!==null&&app.querySelector('.dl-head')){e.preventDefault();save()}});
 window.addEventListener('beforeunload',e=>{if(state.cur&&(state.dirty||Object.keys(state.noteDraft).length)&&app.isConnected){flushNotes();e.preventDefault();e.returnValue=''}});
}
function confirmRemove(){return ask({title:'Remove this photo?',body:'It leaves the photo steps; the delivery history still records it.',ok:'Remove',okClass:'dl-danger-btn',icon:I.trash,tone:'bad'}).then(v=>v==='ok')}

// 1D21: an account that may only look does not see the buttons that change something (the server refuses them anyway,
// but only after the work was typed)
const canEdit=()=>{const u=window.BM_CURRENT_USER;return !u||u.role==='admin'||!u.permissions||u.permissions.delivery==='edit'};
const RO_KEEP='#dlSearch,#dlWhen,#dlSort';let roWatch=null;
function lookOnly(){
 if(!app)return;const ro=!canEdit();app.classList.toggle('dl-ro',ro);
 if(!ro){if(roWatch){roWatch.disconnect();roWatch=null}return}
 const lock=()=>app.querySelectorAll('input:not([disabled]),select:not([disabled]),textarea:not([disabled])').forEach(e=>{if(!e.matches(RO_KEEP))e.disabled=true});
 lock();if(!roWatch){roWatch=new MutationObserver(lock);roWatch.observe(app,{childList:true,subtree:true})}}
document.addEventListener('bm:v84:nav-ready',lookOnly);
const roSay=()=>toast('Your account can open Deliveries but not change them',true);
function mount(el){
 app=el;app.className='dl-app';lookOnly();bind();try{const s=localStorage.getItem('bm_dl_sort');if(SORTS.some(x=>x[0]===s))state.sort=s;const w=localStorage.getItem('bm_dl_when');if(WHENS.some(x=>x[0]===w))state.when=w}catch(_){}
 app.innerHTML=top()+'<p class="dl-empty">Loading…</p>';
 loadList();loadLinks().then(()=>{if(!state.cur&&state.list.length)paintList()});   // 1C79: the work orders and requests give the project no. of a delivery that has none written
 Q.all().then(x=>{state.pending=x.length;paintPending();if(x.length)sendQueue()});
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
 if(msg.tripId){const t=state.trips.find(x=>x.id===msg.tripId);if(t)applyTrip(b,t)}
 state.cur=b;state.tab='details';paintEditor();
 if(msg.woNo&&!msg.tripId)fillFromWo(b,msg.woNo).catch(()=>{});
}
function applyTrip(b,t){b.links=Object.assign(b.links||{},{tripId:t.id,tripLabel:tripLabel(t),projectNo:(b.links||{}).projectNo||t.project||''});b.from=t.origin||'';b.to=t.destination||'';b.ordered=tripOrdered(t);if((t.stops||[]).length)b.stops=t.stops.map(x=>Object.assign({},x));if((t.jobs||[]).length>1){b.jobs=t.jobs.map(x=>Object.assign({},x));b.split=t.split||'auto'}if(t.originGeo&&t.destinationGeo){b.fromGeo=t.originGeo;b.toGeo=t.destinationGeo;b.route=t.route||null}}
// 1C66: a delivery planned from a work order takes the route, cargo and request of the quotation the work order was made
// from (and its delivery date when it is a date) — only into what is still empty, and only while nothing was typed
async function fillFromWo(b,woNo){
 let w=state.orders.find(x=>x.woNo===woNo);
 if(!w){await loadLinks(true);w=state.orders.find(x=>x.woNo===woNo);      // a work order made after this page read the list
  if(w&&state.cur===b){b.links=Object.assign({},b.links,{woId:w.id,projectNo:b.links.projectNo||(w.projects||[])[0]||''});b.vehicle=Object.assign({},b.vehicle,{haulier:(b.vehicle||{}).haulier||w.supplier||''})}}
 if(!w||!w.id)return;
 const full=(await api('/api/quotation-workorders/'+encodeURIComponent(w.id))).order||{};
 const src=full.source||{},h=full.header||{},got=[];
 let q=null;if(src.kind==='quotation'&&src.id){try{q=(await api('/api/quotation-board/'+encodeURIComponent(src.id))).quotation}catch(_){q=null}}
 if(state.cur!==b||state.dirty)return;
 const m=(q&&q.meta)||{};
 const t=m.tripId&&state.trips.find(x=>x.id===m.tripId);
 if(t){applyTrip(b,t);got.push('the request '+tripLabel(t))}
 else if(q){if(!b.from&&m.origin){b.from=m.origin;if(m.originGeo)b.fromGeo=m.originGeo}if(!b.to&&m.destination){b.to=m.destination;if(m.destinationGeo)b.toGeo=m.destinationGeo}
  if(b.fromGeo&&b.toGeo&&m.route&&m.route.km)b.route=m.route;if(!(b.stops||[]).length&&(m.stops||[]).length)b.stops=m.stops.map(x=>Object.assign({},x));if(b.from||b.to)got.push('the route')}
 if(q&&!b.cargo&&(m.cargo||Number(m.weight)>0)){b.cargo=String(m.cargo||Number(m.weight).toLocaleString('en-MY')+' kg').slice(0,300);got.push('the cargo')}
 if(q&&!b.ordered&&m.lorry){b.ordered=String(m.lorry).slice(0,120);got.push('the lorry ordered')}   // 1D21: the job says which lorry it is
 const dd=String(h.deliveryDate||'').trim().replace(/^(\d{1,2})[ -]([A-Za-z]{3})[a-z]*[ -](\d{4})$/,(m,a,b,c)=>{const i='janfebmaraprmayjunjulaugsepoctnovdec'.indexOf(b.toLowerCase());return i<0||i%3?m:`${c}-${String(i/3+1).padStart(2,'0')}-${a.padStart(2,'0')}`}),iso=/^\d{4}-\d{2}-\d{2}$/.test(dd)?dd:(x=>x?`${x[3]}-${x[2].padStart(2,'0')}-${x[1].padStart(2,'0')}`:'')(/^(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{4})$/.exec(dd));
 if(iso&&!isNaN(new Date(iso+'T00:00:00'))){b.date=iso;got.push('the delivery date')}
 if(!b.links.projectNo&&(m.projectNo||m.project))b.links.projectNo=m.projectNo||m.project;
 if(!got.length)return;
 paintEditor();if(b.fromGeo&&b.toGeo&&!b.route)try{updateRoute()}catch(_){}
 toast(`Filled from ${esc(w.woNo)}${q?' / '+esc(q.quotationNumber||''):''}: ${got.join(', ')}. Check and save.`)}
// 1C63: what this page shows, for the chat (Ollie) — the delivery that is open, or the list as filtered
function context(){
 const d=state.cur;
 if(d){const v=d.vehicle||{},L=d.links||{},ck=d.checklist||{},w=d.waiting||{},tb=d.timesBy||{},names={};for(const x of stepsOf(d))names[x.key]=x.label;
  const photos={};for(const p of d.photos||[]){const k=names[p.step]||p.step;photos[k]=(photos[k]||0)+1}
  const notes={};for(const [k,x] of Object.entries(d.stepNotes||{}))if(x&&x.text)notes[names[k]||k]=String(x.text).slice(0,300);
  return {label:'Delivery '+(d.no||'(new)')+(d.status?' · '+d.status:''),facts:{page:'Deliveries',openDelivery:{
   no:d.no||null,unsaved:!d.id||!!state.dirty,status:d.status,date:d.date||'',from:d.from||'',to:d.to||'',roadKm:(d.route||{}).km??null,lorryMinutes:(d.route||{}).lorryMin??null,
   cargo:d.cargo||'',vehicleOrdered:d.ordered||'',vehicleThatCame:{type:v.type||'',feet:v.feet||null,tonnes:v.tonnes||null,plate:v.plate||'',haulier:v.haulier||'',driver:v.driver||''},
   notAsOrdered:d.mismatch||null,doNo:L.doNo||'',projectNo:L.projectNo||'',workOrder:L.woNo||'',request:L.tripLabel||'',
   times:Object.fromEntries(TIME_LABELS.map(([k,l])=>[l,(d.times||{})[k]?{at:String(d.times[k]).replace('T',' '),by:(tb[k]||{}).by||'',how:(tb[k]||{}).from==='photo'?'from the photo':(tb[k]||{}).how||'',place:(tb[k]||{}).loc&&(tb[k]||{}).loc.lat!=null?placeOf(d,tb[k].loc):((tb[k]||{}).locNote||'')}:null])),
   waitingOverFreeHours:w.chargeableHours||0,freeHours:w.freeHours??d.freeHours??null,
   photos:{needed:ck.total||0,done:ck.done||0,missing:ck.missing||[],byItem:photos},notesOnPhotos:notes,notes:String(d.notes||'').slice(0,600),driverNotes:(d.driverNotes||[]).slice(-10).map(x=>({by:x.by,at:x.at,text:String(x.text||'').slice(0,400)})),
   driverLink:d.driverLink&&d.driverLink.active?{on:true,madeBy:d.driverLink.by,until:d.driverLink.expiresAt,lastOpened:d.driverLink.lastUsedAt||null}:{on:false},
   createdBy:d.createdBy||'',lastChangeBy:d.updatedBy||'',history:(d.history||[]).slice(-8).map(h=>({at:fmtAtY(h.at),by:h.by,what:h.what}))}}}}
 const rows=visibleRows();const n=k=>state.list.filter(x=>x.status===k).length;
 return {label:'Deliveries · list',facts:{page:'Deliveries',list:{shown:rows.length,all:state.list.length,search:state.filter||'',show:state.group,period:state.when,sort:state.sort,
  counts:{planned:n('Planned'),atFactory:n('At factory'),loaded:n('Loaded'),onTheWay:n('On the way'),atSite:n('At site'),delivered:n('Delivered'),closed:n('Closed'),cancelled:n('Cancelled')},
  deliveries:rows.slice(0,30).map(x=>({no:x.no,status:x.status,date:x.date,from:x.from,to:x.to,km:x.km==null?null:Math.round(x.km),plate:x.plate,haulier:x.haulier,doNo:x.doNo,projectNo:x.projectNo,workOrder:x.woNo,
   photos:((x.checklist||{}).done||0)+' of '+((x.checklist||{}).total||0),signedPOD:!!x.pod,notAsOrdered:x.mismatch||null,waitingHoursCharged:x.chargeableHours||0,lastChange:x.lastChange,by:x.updatedBy}))}}}}
root.BMDeliveries={mount,go,context:()=>app?context():null,refresh(){if(!state.cur)loadList()},exportCsv(){if(!state.list.length){toast('No delivery to export',true);return}downloadCsv()},_shrink:shrink};
})(window);
