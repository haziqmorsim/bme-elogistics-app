/* BoilerMech 1C77 — Packing List › Photos.
   Photos of a saved packing list, put where they belong:
     · Containers & lorries  — named for this list ("Container 1 — 40HC", "Lorry WXY 1234"): what the inside looks like
                               once it is loaded, the doors, the seal …
     · The shipment          — anything about the whole list
     · Packages              — one card a package (its number, what is in it, its size and weight), with its photos
   Every photo can be added later (several at once, or dropped on a card), given a caption, moved to another package or
   container, put first / moved left or right, opened large and removed — a list can still be re-packed.
   The picture is made smaller in the browser (longest side 2000 px, JPEG) before it is sent; the server keeps it in the
   storage bucket (R2) with a small preview (backend/packing_photos.py). Same access as the Packing List: reading needs
   Quotation view, changing needs Quotation edit. */
(function(){'use strict';

/* 1C89: a comma is the next thing looked for — the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
const API='/api/quotation-packing-photos';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>Number(v)||0;
const fmt=(v,d)=>num(v).toLocaleString('en-MY',{minimumFractionDigits:d,maximumFractionDigits:d});
const when=s=>{const d=new Date(s);return isNaN(d)?'':d.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const pkgKey=(p,i)=>String(p&&p.id||'').trim().replace(/\s+/g,' ').slice(0,60)||'#'+(i+1);
const KINDS=['Container','Lorry','Other'];
const ICON={cam:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-2.5h6L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.6"/></svg>',
 box:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 7.5h19v11h-19z"/><path d="M6.5 7.5v11M10.5 7.5v11M14.5 7.5v11M18.5 7.5v11"/></svg>',
 lorry:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 15.5V7.5c0-.6.4-1 1-1h9c.6 0 1 .4 1 1v8"/><path d="M13.5 10h3.4l2.6 3v2.5"/><circle cx="6.5" cy="17" r="1.6"/><circle cx="16.5" cy="17" r="1.6"/></svg>',
 ship:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5 12 12l9-4.5M12 12v9"/></svg>',
 pen:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 bin:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13"/></svg>'};

const S={more:new Set(),host:null,ctx:null,listId:'',set:null,busy:false,err:'',q:'',show:'all',lb:null,albumEdit:null,queue:0,sent:0,loadedFor:''};
const canEdit=()=>{const u=window.BM_CURRENT_USER;if(!u)return true;return u.role==='admin'||u.permissions?.packing==='edit'};

async function call(url,opt={}){const o={credentials:'same-origin',...opt};
 if(o.json!==undefined){o.method=o.method||'POST';o.body=JSON.stringify(o.json);o.headers={'Content-Type':'application/json',...(o.headers||{})};delete o.json}
 const r=await fetch(API+url,o);let d={};try{d=await r.json()}catch(_){}
 if(!r.ok)throw new Error(d.error||(r.status===403?'Changing photos needs Quotation Edit access':'Request failed ('+r.status+')'));return d}

/* a photo made small enough to send quickly, sharp enough to read a label: longest side 2000 px, JPEG */
async function shrink(file){
 const nm=String(file.name||'').toLowerCase();
 if(!/^image\//.test(file.type)&&!/\.(heic|heif|png|jpe?g|webp|gif|bmp|tiff?)$/.test(nm))throw new Error(`${file.name||'That file'} is not a photo`);
 let bmp;try{bmp=await createImageBitmap(file,{imageOrientation:'from-image'})}catch(_){
  bmp=await new Promise((ok,bad)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=()=>bad(new Error(`${file.name||'This photo'} could not be opened here — send it as a JPG or PNG`));im.src=URL.createObjectURL(file)})}
 const w=bmp.width,h=bmp.height,k=Math.min(1,2000/Math.max(w,h));
 const cv=document.createElement('canvas');cv.width=Math.max(1,Math.round(w*k));cv.height=Math.max(1,Math.round(h*k));
 cv.getContext('2d').drawImage(bmp,0,0,cv.width,cv.height);
 const blob=await new Promise(ok=>cv.toBlob(ok,'image/jpeg',.82));
 return blob&&(blob.size<file.size||!/^image\/(jpeg|png|webp)$/.test(file.type))?blob:file}

/* ───────── what is shown ───────── */
/** a photo named after its package — "G-01.jpg", "G01 (2).jpeg", "PB1234_G-1_door.jpg" — goes to that package.
    The package number is found as a word of its own: "G-1" never takes "G-10"'s photos; the longest number wins. */
function pkgOfName(name,list){const base=String(name||'').replace(/\.[a-z0-9]{2,5}$/i,'').toUpperCase();let best=null,bl=0;
 for(const x of list){const id=String(x.key||'').toUpperCase().trim();if(!id||id.startsWith('#'))continue;
  const m=/^([A-Z]*)[\s_.-]*0*(\d+)([A-Z]?)$/.exec(id);
  const re=m?new RegExp(`(?:^|[^A-Z0-9])${m[1]}[\\s_.-]*0*${m[2]}${m[3]}(?![0-9])${m[3]?'':'(?![A-Z][^A-Z])'}`):new RegExp(`(?:^|[^A-Z0-9])${id.replace(/[^A-Z0-9]+/g,'[\\s_.-]*')}(?![A-Z0-9])`);
  if(re.test(base)&&id.length>bl){best=x;bl=id.length}}
 return best}
async function uploadByName(files){if(!canEdit())return;const list=packages();const by=new Map(),miss=[];
 for(const f of [...files].slice(0,200)){const x=pkgOfName(f.name,list);if(!x){miss.push(f.name);continue}const t='pkg:'+x.key;if(!by.has(t))by.set(t,[]);by.get(t).push(f)}
 if(!by.size){S.ctx&&S.ctx.toast&&S.ctx.toast(`No package number found in ${miss.length===1?'the file name':'the file names'} — name them like ${list[0]?list[0].key:'C-1'}.jpg`);return}
 let n=0;for(const [t,fs] of by){await upload(t,fs,true);n+=fs.length}
 S.ctx&&S.ctx.toast&&S.ctx.toast(`${n} photo${n===1?'':'s'} added to ${by.size} package${by.size===1?'':'s'}${miss.length?` · ${miss.length} not matched (${miss.slice(0,3).join(', ')}${miss.length>3?' …':''})`:''}`)}
function packages(){const l=S.ctx&&S.ctx.list;return ((l&&l.packages)||[]).map((p,i)=>({key:pkgKey(p,i),p,i}))}
const photosOf=t=>(S.set?S.set.photos:[]).filter(p=>p.target===t).sort((a,b)=>(a.sort||0)-(b.sort||0));
function targetName(t){if(t==='list')return 'The shipment';if(t.startsWith('box:')){const a=(S.set.albums||[]).find(x=>x.id===t.slice(4));return a?a.name:'A container'}
 if(t.startsWith('pkg:'))return 'Package '+t.slice(4);return t}
function targetsAll(){return [{v:'list',l:'The shipment (whole)'},...(S.set.albums||[]).map(a=>({v:'box:'+a.id,l:`${a.kind}: ${a.name}`})),...packages().map(x=>({v:'pkg:'+x.key,l:`Package ${x.key}${x.p.desc?' — '+x.p.desc:''}`}))]}

function tile(p,edit){const cap=p.caption||'';
 return `<figure class="pkp-ph" data-ph="${esc(p.id)}">
  <button type="button" class="pkp-img" data-pkp-open="${esc(p.id)}" title="Open large${cap?' — '+esc(cap):''}"><img src="${esc(p.thumbUrl)}" alt="${esc(cap||targetName(p.target))}" loading="lazy" decoding="async" width="${p.w&&p.h?Math.round(160*p.w/Math.max(p.w,p.h)):160}" height="${p.w&&p.h?Math.round(160*p.h/Math.max(p.w,p.h)):120}"></button>
  <figcaption>${edit?`<input class="pkp-cap" data-pkp-cap="${esc(p.id)}" value="${esc(cap)}" maxlength="200" placeholder="Add a caption" aria-label="Caption">`:''}<span class="pkp-captxt${edit?' ed':''}" title="${esc(cap)}">${esc(cap)||'<i>No caption</i>'}</span></figcaption>
  ${edit?`<span class="pkp-acts"><button type="button" data-pkp-move="left" data-id="${esc(p.id)}" title="Move left" aria-label="Move left">‹</button><button type="button" data-pkp-move="right" data-id="${esc(p.id)}" title="Move right" aria-label="Move right">›</button><button type="button" class="pkp-del" data-pkp-del="${esc(p.id)}" title="Remove this photo" aria-label="Remove this photo">×</button></span>`:''}
 </figure>`}
function addTile(t,edit){if(!edit)return '';
 return `<label class="pkp-add" title="Add photos — or drop them on this card"><input type="file" accept="image/*" multiple data-pkp-file="${esc(t)}">${ICON.cam}<span>Add photos</span></label>`}
function strip(t,edit){const ph=photosOf(t);return `<div class="pkp-strip" data-pkp-drop="${esc(t)}">${ph.map(p=>tile(p,edit)).join('')}${addTile(t,edit)}${!ph.length&&!edit?'<p class="pkp-none">No photos yet.</p>':''}</div>`}

function albumCard(a,edit){const t='box:'+a.id;const n=photosOf(t).length;const ed=S.albumEdit===a.id&&edit;
 return `<section class="pkp-card pkp-album" data-album="${esc(a.id)}">
  <header>${ed?`<form class="pkp-aform" data-pkp-albumform="${esc(a.id)}"><select name="kind" aria-label="Kind">${KINDS.map(k=>`<option${k===a.kind?' selected':''}>${k}</option>`).join('')}</select><input name="name" value="${esc(a.name)}" maxlength="60" required aria-label="Name" placeholder="Container 1 — 40HC"><input name="note" value="${esc(a.note||'')}" maxlength="200" aria-label="Note" placeholder="Seal no., container no. … (optional)"><button type="submit" class="pk-btn pk-primary pk-sm">Save</button><button type="button" class="pk-btn pk-ghost pk-sm" data-pkp-albumcancel>Cancel</button></form>`
   :`<span class="pkp-ic ${a.kind==='Lorry'?'lorry':'box'}">${a.kind==='Lorry'?ICON.lorry:ICON.box}</span><div><b>${esc(a.name)}</b><small>${esc(a.kind)}${a.note?' · '+esc(a.note):''} · ${n} photo${n===1?'':'s'}</small></div>
   ${edit?`<span class="pkp-hacts"><button type="button" class="pkp-ibtn" data-pkp-albumedit="${esc(a.id)}" title="Rename — or add the container no. / seal no." aria-label="Rename ${esc(a.name)}">${ICON.pen}</button><button type="button" class="pkp-ibtn pkp-idel" data-pkp-albumdel="${esc(a.id)}" title="Take this ${esc(a.kind.toLowerCase())} off the list — its photos stay, under The shipment" aria-label="Remove ${esc(a.name)}">${ICON.bin}</button></span>`:''}`}</header>
  ${strip(t,edit)}</section>`}

const marksOf=x=>{const m=S.ctx&&S.ctx.marks;return (m&&m[x.i])||[]};
function pkgRow(x,edit){const t='pkg:'+x.key;const p=x.p;const ph=photosOf(t);const open=S.more.has(x.key);
 const items=(p.items||[]).filter(i=>String(i.desc||'').trim());const shown=open?items:items.slice(0,3);
 const dims=p.L?`${fmt(p.L,2)} × ${fmt(p.W,2)} × ${fmt(p.H,2)} m`:'';const kg=num(p.kg||p.kgEach*(p.n||1));
 const mk=marksOf(x);
 return `<div class="pkp-row${ph.length?' has':''}${mk.some(m=>m.k==='new')?' isnew':''}" data-pkg="${esc(x.key)}" role="row">
  <div class="pkp-r-no" role="cell"><b>${esc(x.key)}</b>${p.n>1?`<small>× ${p.n} packages</small>`:''}</div>
  <div class="pkp-r-what" role="cell"><b title="${esc(p.desc||'')}">${esc(p.desc||'Package')}</b>
   ${mk.length?`<span class="pkp-marks">${mk.map(m=>`<em class="pkp-mark ${m.k}" title="${esc(m.tip||m.t)}">${esc(m.t)}</em>`).join('')}</span>`:''}
   ${items.length?`<ul>${shown.map(i=>`<li><span>${esc(i.desc)}</span><em>${i.qty!=null&&i.qty!==''?`${fmt(i.qty,Number(i.qty)%1?2:0)} ${esc(i.uom||'')}`:''}</em></li>`).join('')}</ul>${items.length>3?`<button type="button" class="pkp-more" data-pkp-more="${esc(x.key)}">${open?'Show less':`+ ${items.length-3} more line${items.length-3===1?'':'s'}`}</button>`:''}`:''}</div>
  <div class="pkp-r-meta" role="cell">${[dims,kg?fmt(kg,0)+' kg':'',p.pickup?esc(p.pickup):'',p.doNo?'DO '+esc(p.doNo):'',p.lorry?esc(p.lorry):''].filter(Boolean).map(v=>`<span>${v}</span>`).join('')}
   ${S.ctx&&S.ctx.open3d&&p.L?`<button type="button" class="pkp-more" data-pkp-3d="${esc(p.id||'')}" title="See ${esc(x.key)} to scale">See in 3D</button>`:''}</div>
  <div class="pkp-r-ph" role="cell">${S.listId?`<div class="pkp-strip sm" data-pkp-drop="${esc(t)}">${ph.map(q=>tile(q,edit)).join('')}${addTile(t,edit)}${!ph.length&&!edit?'<span class="pkp-none">—</span>':''}</div>`:'<span class="pkp-none" title="Photos are kept once the list is saved">—</span>'}</div>
 </div>`}
function pkgCard(x,edit){const t='pkg:'+x.key;const p=x.p;const n=photosOf(t).length;
 const dims=p.L?`${fmt(p.L,2)} × ${fmt(p.W,2)} × ${fmt(p.H,2)} m`:'';
 return `<section class="pkp-card pkp-pkg${n?' has':''}" data-pkg="${esc(x.key)}">
  <header><span class="pkp-no">${esc(x.key)}</span><div><b title="${esc(p.desc||'')}">${esc(p.desc||'Package')}</b><small>${[p.n>1?`${p.n} pcs`:'',dims,p.kg?fmt(num(p.kg),0)+' kg':'',p.pickup?esc(p.pickup):'',esc(p.cat||'')].filter(Boolean).join(' · ')}</small></div>${n?`<span class="pkp-count" title="${n} photo${n===1?'':'s'}">${ICON.cam}${n}</span>`:''}</header>
  ${strip(t,edit)}</section>`}

function body(){
 const ctx=S.ctx||{};const l=ctx.list;
 if(!l)return `<section class="pk-card"><p class="pk-muted">Open a packing list first (Shipments).</p></section>`;
 if(S.listId&&S.err&&!S.set)return `<section class="pk-card"><p class="pk-bad">${esc(S.err)}</p><button type="button" class="pk-btn pk-sm" data-pkp-reload>Try again</button></section>`;
 if(S.listId&&!S.set)return `<section class="pk-card"><p class="pk-muted">Loading the packages…</p></section>`;
 const saved=!!S.listId;if(!saved)S.set={photos:[],albums:[]};
 const edit=saved&&canEdit();const all=packages();const q=S.q.trim().toLowerCase();
 const has=(x,ks)=>marksOf(x).some(m=>ks.includes(m.k));
 const nChg=all.filter(x=>has(x,['new','chg'])).length,nCmb=all.filter(x=>has(x,['cmb','host'])).length;
 if((S.show==='chg'&&!nChg)||(S.show==='cmb'&&!nCmb)||(!saved&&(S.show==='with'||S.show==='without')))S.show='all';
 const pass=x=>S.show==='all'||(S.show==='chg'?has(x,['new','chg']):S.show==='cmb'?has(x,['cmb','host']):(S.show==='with')===(photosOf('pkg:'+x.key).length>0));
 const want=all.filter(x=>tm([x.key,String(x.p.desc||''),String(x.p.pickup||''),...(x.p.items||[]).map(i=>String(i.desc||''))],q)&&pass(x));
 const total=S.set.photos.length,withP=all.filter(x=>photosOf('pkg:'+x.key).length).length;
 const lost=[...new Set(S.set.photos.map(p=>p.target).filter(t=>t.startsWith('pkg:')&&!all.some(x=>'pkg:'+x.key===t)))];
 const progress=S.queue?`<div class="pkp-progress" role="status"><span>Sending photos — ${S.sent} of ${S.queue}</span><i style="width:${Math.round(S.sent/S.queue*100)}%"></i></div>`:'';
 const share=all.length?Math.round(withP/all.length*100):0;
 const albums=S.set.albums||[];const boxN=albums.reduce((a,x)=>a+photosOf('box:'+x.id).length,0)+photosOf('list').length;
 const seg=[['all',`All ${all.length}`],...(nChg?[['chg',`New or changed ${nChg}`]]:[]),...(nCmb?[['cmb',`Can combine ${nCmb}`]]:[]),...(saved?[['without',`No photo ${all.length-withP}`],['with',`With photos ${withP}`]]:[])];
 return `<section class="pk-card pkp-top">
  <div class="pkp-tophead"><div><h2>Packages</h2><p class="pk-muted">The list as it is on the sheet — every package, what is inside it, its photos.</p></div>
   ${saved?`<div class="pkp-meter" title="${withP} of ${all.length} packages have a photo"><b>${withP}<small> / ${all.length}</small></b><span>photographed · ${total} photo${total===1?'':'s'}</span><i><em style="width:${share}%"></em></i></div>`
    :`<div class="pkp-unsaved"><span>Photos are kept once the list is saved.</span><button type="button" class="pk-btn pk-sm pk-primary" data-pkp-savelist>Save the list</button></div>`}</div>
  <div class="pkp-pkhead"><span class="pkp-filters"><input type="search" class="pkp-q" data-pkp-q value="${esc(S.q)}" placeholder="Package no. or an item inside" aria-label="Find a package">
   <span class="pkp-seg" role="group" aria-label="Show">${seg.map(([k,t])=>`<button type="button" data-pkp-show="${k}" aria-pressed="${S.show===k}">${t}</button>`).join('')}</span></span>
   <span class="pkp-count">${want.length===all.length?'':`${want.length} of ${all.length} shown`}</span>
   ${edit&&all.length?`<label class="pkp-bulk" title="Choose many photos at once: each goes to the package in its file name — e.g. ${esc(all[0].key)}.jpg, ${esc(all[0].key)} (2).jpg"><input type="file" accept="image/*" multiple data-pkp-bulk>${ICON.cam}<span>Add photos by package no.</span></label>`:''}</div>
  ${progress}</section>
 ${want.length?`<div class="pkp-table${saved?'':' nophoto'}" role="table" aria-label="Packages and their photos">
  <div class="pkp-row pkp-th" role="row"><span role="columnheader">Package</span><span role="columnheader">What is inside</span><span role="columnheader">Size · weight · packed by</span><span role="columnheader">Photos</span></div>
  ${(()=>{let html='',last=null;for(const x of want){const sec=x.p.sec||x.p.cat||'';if(sec!==last){const n=want.filter(y=>(y.p.sec||y.p.cat||'')===sec).length;html+=`<div class="pkp-sec" role="row"><span role="cell">${esc(sec||'Packages')}</span><small>${n} package${n===1?'':'s'}</small></div>`;last=sec}html+=pkgRow(x,edit)}return html})()}
 </div>`:'<section class="pk-card"><p class="pk-muted pkp-hint">No package matches.</p></section>'}
 ${lost.length?`<h3 class="pkp-h">No longer on the list <small>the package was renumbered or taken off — move these photos to the right package</small></h3><div class="pkp-grid">${lost.map(t=>`<section class="pkp-card pkp-pkg lost"><header><span class="pkp-no">${esc(t.slice(4))}</span><div><b>Package ${esc(t.slice(4))}</b><small>not on the list now</small></div></header>${strip(t,edit)}</section>`).join('')}</div>`:''}
 ${saved?`<details class="pkp-boxes"${albums.length||photosOf('list').length?' open':''}><summary><span><b>Containers, lorries and the shipment</b><small>how each container or lorry was loaded — the inside, the doors, the seal · ${albums.length} container${albums.length===1?'':'s'} / lorr${albums.length===1?'y':'ies'} · ${boxN} photo${boxN===1?'':'s'}</small></span>
   ${edit?`<span class="pk-tools"><button type="button" class="pk-btn pk-sm" data-pkp-addalbum="Container">+ Container</button><button type="button" class="pk-btn pk-sm" data-pkp-addalbum="Lorry">+ Lorry</button></span>`:''}</summary>
  <div class="pkp-grid pkp-albums">${albums.map(a=>albumCard(a,edit)).join('')}
   <section class="pkp-card pkp-album pkp-whole" data-album="list"><header><span class="pkp-ic ship">${ICON.ship}</span><div><b>The shipment</b><small>Anything about the whole list · ${photosOf('list').length} photo${photosOf('list').length===1?'':'s'}</small></div></header>${strip('list',edit)}</section></div></details>`:''}
 ${lightbox()}`}

function lightbox(){const L=S.lb;if(!L)return '';const p=S.set.photos.find(x=>x.id===L.id);if(!p)return '';
 const sib=photosOf(p.target);const i=sib.indexOf(p);const edit=canEdit();
 return `<div class="pkp-lb" role="dialog" aria-modal="true" aria-label="Photo"><div class="pkp-lbin">
  <header><b>${esc(targetName(p.target))}</b><span>${i+1} of ${sib.length}</span><span class="pk-muted">${esc(when(p.at))}${p.by?' · '+esc(p.by):''}</span><a class="pk-btn pk-ghost pk-sm" href="${esc(p.url)}" target="_blank" rel="noopener">Full size ↗</a><button type="button" class="pkp-x" data-pkp-lbclose aria-label="Close">×</button></header>
  <div class="pkp-lbimg">${sib.length>1?`<button type="button" class="pkp-nav prev" data-pkp-lbgo="-1" aria-label="Previous photo">‹</button>`:''}<img src="${esc(p.url)}" alt="${esc(p.caption||targetName(p.target))}">${sib.length>1?`<button type="button" class="pkp-nav next" data-pkp-lbgo="1" aria-label="Next photo">›</button>`:''}</div>
  <footer>${edit?`<input class="pkp-cap" data-pkp-cap="${esc(p.id)}" value="${esc(p.caption||'')}" maxlength="200" placeholder="Add a caption — what it shows" aria-label="Caption">
   <label class="pkp-mv">Move to <select data-pkp-target="${esc(p.id)}">${targetsAll().map(o=>`<option value="${esc(o.v)}"${o.v===p.target?' selected':''}>${esc(o.l)}</option>`).join('')}</select></label>
   <button type="button" class="pk-btn pk-ghost pk-sm" data-pkp-move="first" data-id="${esc(p.id)}" ${i===0?'disabled':''}>Make it the first</button>
   <button type="button" class="pk-btn pk-ghost pk-sm pk-danger" data-pkp-del="${esc(p.id)}">Remove</button>`:`<span>${esc(p.caption||'')}</span>`}</footer></div></div>`}

/* ───────── drawing and events ───────── */
function draw(){if(!S.host)return;const a=document.activeElement;
 // what had the focus gets it back after the redraw (the search, a caption, the "Move to" list in the large view)
 const keep=a&&S.host.contains(a)?{sel:a.matches('[data-pkp-q]')?'[data-pkp-q]':a.dataset&&a.dataset.pkpCap?`[data-pkp-cap="${a.dataset.pkpCap}"]`:a.dataset&&a.dataset.pkpTarget&&S.lb?'.pkp-lb [data-pkp-target]':'',p:a.selectionStart}:null;
 S.host.innerHTML=`<div class="pkp">${body()}</div>`;
 if(keep&&keep.sel){const n=S.host.querySelector(keep.sel);if(n){n.focus({preventScroll:true});try{n.setSelectionRange(keep.p,keep.p)}catch(_){}}}
 if(S.lb){const now=document.activeElement;const x=S.host.querySelector('.pkp-lb .pkp-x');if(x&&!(now&&now.closest&&now.closest('.pkp-lb')))x.focus({preventScroll:true})}}
// Esc closes the large view wherever the focus is (a redraw can leave it on the page)
document.addEventListener('keydown',e=>{if(e.key!=='Escape'||!S.lb||!S.host||!S.host.isConnected)return;if(S.host.contains(e.target))return;e.preventDefault();S.host.querySelector('[data-pkp-lbclose]')?.click()});
async function load(){if(!S.listId){S.set=null;return draw()}const id=S.listId;S.err='';
 try{const d=await call('/'+id);if(S.listId===id){S.set=d;S.loadedFor=id}}catch(e){S.err=e.message;if(S.set&&S.ctx&&S.ctx.toast)S.ctx.toast(e.message)}draw()}
async function upload(t,files,quiet){if(!canEdit())return;files=[...files].slice(0,40);if(!files.length)return;
 S.queue+=files.length;draw();
 for(const f of files){try{const blob=await shrink(f);
   const r=await fetch(`${API}/${S.listId}/photo`,{method:'POST',credentials:'same-origin',body:blob,headers:{'Content-Type':blob.type||'image/jpeg','X-Target':encodeURIComponent(t),'X-Original-Filename':encodeURIComponent(f.name||'photo.jpg'),'X-Caption':''}});
   const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('Photo not sent ('+r.status+')'));S.set=j.set}
  catch(e){S.ctx&&S.ctx.toast&&S.ctx.toast(e.message)}
  S.sent++;draw()}
 if(!quiet)S.ctx&&S.ctx.toast&&S.ctx.toast(`${S.sent} photo${S.sent===1?'':'s'} added to ${targetName(t)}`);S.queue=0;S.sent=0;draw()}
async function edit(id,fields){try{S.set=await call(`/${S.listId}/${id}/edit`,{json:fields});draw()}catch(e){S.ctx.toast(e.message);load()}}
async function remove(id){try{S.set=await call(`/${S.listId}/${id}/delete`,{json:{}});if(S.lb&&S.lb.id===id){const p=null;S.lb=p}draw();S.ctx.toast('Photo removed')}catch(e){S.ctx.toast(e.message)}}
async function albums(list){try{S.set=await call(`/${S.listId}/albums`,{json:{albums:list}});S.albumEdit=null;draw()}catch(e){S.ctx.toast(e.message)}}

let capT=0;
function wire(host){if(host._pkp)return;host._pkp=true;
 host.addEventListener('click',e=>{const t=e.target.closest('button,[data-pkp-open]');if(!t||!host.contains(t)||t.disabled)return;
  if(t.tagName==='BUTTON'&&t.closest('summary'))e.preventDefault();   // + Container in the heading does not fold the part
  if(t.dataset.pkpOpen){S.lb={id:t.dataset.pkpOpen};return draw()}
  if(t.hasAttribute('data-pkp-lbclose')){const id=S.lb&&S.lb.id;S.lb=null;draw();const back=id&&host.querySelector(`[data-pkp-open="${CSS.escape(id)}"]`);back&&back.focus({preventScroll:true});return}
  if(t.dataset.pkpLbgo){const p=S.set.photos.find(x=>x.id===S.lb.id);const sib=photosOf(p.target);const i=(sib.indexOf(p)+(+t.dataset.pkpLbgo)+sib.length)%sib.length;S.lb={id:sib[i].id};return draw()}
  if(t.dataset.pkpMove)return edit(t.dataset.id,{move:t.dataset.pkpMove});
  if(t.dataset.pkpDel){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.dataset.armAt=Date.now();t.classList.add('armed');t.textContent=t.closest('.pkp-lb')?'Remove — sure?':'Sure?';setTimeout(()=>{if(t.isConnected){t.dataset.arm='';t.classList.remove('armed');t.textContent=t.closest('.pkp-lb')?'Remove':'×'}},3500);return}if(Date.now()-Number(t.dataset.armAt||0)<600)return;return remove(t.dataset.pkpDel)}
  if(t.dataset.pkpShow){S.show=t.dataset.pkpShow;return draw()}
  if(t.dataset.pkp3d!==undefined){if(S.ctx&&S.ctx.open3d)S.ctx.open3d(t.dataset.pkp3d);return}
  if(t.dataset.pkpMore){const k=t.dataset.pkpMore;S.more.has(k)?S.more.delete(k):S.more.add(k);return draw()}
  if(t.dataset.pkpAddalbum){const kind=t.dataset.pkpAddalbum;const have=(S.set.albums||[]).filter(a=>a.kind===kind).length;
   const name=`${kind} ${have+1}`;return albums([...(S.set.albums||[]),{name,kind,note:''}]).then(()=>{const a=(S.set.albums||[]).find(x=>x.name===name);if(a){S.albumEdit=a.id;draw();const i=host.querySelector('.pkp-aform input[name=name]');if(i){i.focus();i.select()}}})}
  if(t.dataset.pkpAlbumedit){S.albumEdit=t.dataset.pkpAlbumedit;draw();const i=host.querySelector('.pkp-aform input[name=name]');if(i){i.focus();i.select()}return}
  if(t.hasAttribute('data-pkp-albumcancel')){S.albumEdit=null;return draw()}
  if(t.dataset.pkpAlbumdel){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.dataset.armAt=Date.now();t.classList.add('armed');t.textContent='Remove — sure?';setTimeout(()=>{if(t.isConnected&&t.dataset.arm==='1')draw()},3500);return}if(Date.now()-Number(t.dataset.armAt||0)<600)return;return albums((S.set.albums||[]).filter(a=>a.id!==t.dataset.pkpAlbumdel))}
  if(t.hasAttribute('data-pkp-savelist')){S.ctx&&S.ctx.saveList&&S.ctx.saveList();return}
  if(t.hasAttribute('data-pkp-reload'))return load()});
 host.addEventListener('submit',e=>{const f=e.target.closest('[data-pkp-albumform]');if(!f)return;e.preventDefault();const id=f.dataset.pkpAlbumform;
  const v={name:f.name.value,kind:f.kind.value,note:f.note.value};albums((S.set.albums||[]).map(a=>a.id===id?{...a,...v}:a))});
 host.addEventListener('change',e=>{const t=e.target;
  if(t.dataset.pkpFile){upload(t.dataset.pkpFile,t.files);t.value='';return}
  if(t.matches('[data-pkp-bulk]')){const f=[...t.files];t.value='';uploadByName(f);return}
  if(t.dataset.pkpTarget){edit(t.dataset.pkpTarget,{target:t.value});return}
  if(t.dataset.pkpCap){clearTimeout(capT);const p=S.set.photos.find(x=>x.id===t.dataset.pkpCap);if(p&&p.caption!==t.value.trim())edit(t.dataset.pkpCap,{caption:t.value})}});
 host.addEventListener('input',e=>{const t=e.target;if(t.matches('[data-pkp-q]')){S.q=t.value;clearTimeout(capT);capT=setTimeout(draw,180)}});
 host.addEventListener('keydown',e=>{if(!S.lb)return;if(e.key==='Escape'){e.preventDefault();e.stopPropagation();host.querySelector('[data-pkp-lbclose]')?.click();return}
  if(e.target.matches('input,select'))return;if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();host.querySelector(`[data-pkp-lbgo="${e.key==='ArrowLeft'?-1:1}"]`)?.click()}});
 // drop photos on a card
 host.addEventListener('dragover',e=>{const z=e.target.closest&&e.target.closest('.pkp-card,.pkp-row[data-pkg]');if(!z||!canEdit()||![...(e.dataTransfer?.types||[])].includes('Files'))return;e.preventDefault();e.stopPropagation();z.classList.add('drop')});
 host.addEventListener('dragleave',e=>{const z=e.target.closest&&e.target.closest('.pkp-card,.pkp-row[data-pkg]');if(z&&!z.contains(e.relatedTarget))z.classList.remove('drop')});
 host.addEventListener('drop',e=>{const z=e.target.closest&&e.target.closest('.pkp-card,.pkp-row[data-pkg]');if(!z||!canEdit())return;e.preventDefault();e.stopPropagation();z.classList.remove('drop');
  const s=z.querySelector('[data-pkp-drop]');if(s&&e.dataTransfer.files.length)upload(s.dataset.pkpDrop,e.dataTransfer.files)})}

/** ctx: {list (the open packing list), savedId (its id in the library, or ''), toast, saveList} */
function render(host,ctx){S.host=host;S.ctx=ctx||{};wire(host);
 const id=String(ctx&&ctx.savedId||'');if(id!==S.listId||ctx.list!==S.lastList){S.q=id!==S.listId?'':S.q;if(id!==S.listId){S.listId=id;S.set=null;S.lb=null;S.albumEdit=null;S.show='all'}S.lastList=ctx.list}
 if(S.listId&&S.loadedFor!==S.listId){S.loadedFor=S.listId;draw();load()}else draw()}
window.BMPackingPhotos={render,count:()=>S.set?S.set.photos.length:null,_test:{pkgKey,pkgOfName}};
})();
