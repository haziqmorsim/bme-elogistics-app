/* BoilerMech V1C — Packing List (left navigation › Workspace › Packing List, or quotation_packing_list.html on its own).
   Shipments  saved packing lists (package rows only, never the Excel file), upload, open, select to compare, delete.
   Analysis   one list against the closest earlier shipment (same boiler model first). One card with the key points
              (how big, why, where, what to do); under it, one line each that opens: the AI difference check category
              by category (in the order of the sheet), the proven repacks, step by step and by supplier, the AI
              review, container fit, every package with its contents.
   3D packing every package drawn to scale with what is inside it, the room that is left, AI suggestions, and a packing
              plan made by dragging cases and items (packing_board.js, packing_3d.js, packing_fit.js).
   Plan       limits for this shipment (m³ / packages / tonnes) and what can go on a later shipment.
   Compare    several shipments side by side: who packed what, the same item packed at different sizes, and why.
   Standards  what each supplier usually sends, how every component was packed on every saved shipment, the packing
              chosen as its standard, and the smallest packing already used. */
(function(){
'use strict';
let root=null;
const $=s=>root.querySelector(s);
/* 1C89: the searches read a comma as the next thing looked for ("tube, 50mm") — the same search as every list */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>Number(v)||0;
const fmt=(v,d)=>num(v).toLocaleString('en-MY',{minimumFractionDigits:d,maximumFractionDigits:d});
const n0=v=>fmt(v,0),n1=v=>fmt(v,1),n2=v=>fmt(v,2);
const sg=(v,d=1)=>(num(v)>0?'+':num(v)<0?'−':'±')+fmt(Math.abs(num(v)),d);
const t1=kg=>n1(num(kg)/1000);
const m3t=t=>t&&t.kg?num(t.cbm)/(num(t.kg)/1000):null;
const dims=p=>p&&p.L?`${num(p.L)} × ${num(p.W)} × ${num(p.H)}`:'—';
const fmtDate=s=>{const d=new Date(s);return isNaN(d)?'':d.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'})};
const API='/api/quotation-board/packing-list';
const AIR=150;
const KIND={added:['Added scope','not on the benchmark list','k-added'],removed:['Not shipped this time','on the benchmark only','k-removed'],
 bigger:['Packed bigger','same component, more m³','k-bigger'],smaller:['Packed smaller','same component, less m³','k-smaller'],
 split:['Split into more packages','same component, more packages','k-split'],combined:['Combined into fewer','same component, fewer packages','k-combined']};
const ORDER=['added','removed','bigger','smaller','split','combined'];
// supplier colours: the validated 8-slot categorical palette (--s1…--s8, light and dark steps in the CSS).
// A colour follows the supplier, never its rank in a view: slots are given once per session, biggest supplier
// across the saved shipments first, so stacked bars (drawn in the same order) always sit on adjacent slots.
const vreg=new Map();
function seedColours(lists){const tot={};for(const h of lists)for(const v of (h.vendors||[]))tot[v.vendor]=(tot[v.vendor]||0)+num(v.cbm);
 Object.entries(tot).sort((a,b)=>b[1]-a[1]).forEach(([v])=>{if(!vreg.has(v))vreg.set(v,vreg.size)})}
const vcol=v=>{if(!vreg.has(v))vreg.set(v,vreg.size);const i=vreg.get(v);return i<8?`var(--s${i+1})`:'var(--sOther)'};
const store={get(k,d){try{const v=localStorage.getItem('bm_packing_'+k);return v==null?d:v}catch(e){return d}},set(k,v){try{localStorage.setItem('bm_packing_'+k,v)}catch(e){}}};
/* 1C80 · two levels. All shipments: Shipments · Compare · Standards. One list open: its own bar (name, draft, totals)
   and its own pages — Draft (packing_draft.js) · Analysis · Packages (packing_photos.js) · Combine (packing_combine.js) ·
   Containers (the load estimate, and what ships later) · 3D view (packing_board.js). */
const LIB=['shipments','compare','standards'],LIST=['draft','analysis','advice','combine','load','pack','photos'];   // 1D66: AI advice in the place of Packages; the packages with their photos open from it
const TABS=[...LIB,...LIST];

let shipQ='',history=[],R=null,active=0,tab='shipments',pick=new Set(),cmp=null,stds=null,stdQ='',dimQ='',dimAll=false;
let dxOpen=new Set(),dxSeed='',dxMore=new Set(),dxFilter='changed',dxDir='any',dxMin=0,dxSort='sheet',mth=null,mthQ='',mthOpen=new Set(),mthOnly=false;
let vOpen=new Set(),showIss=false,showLight=false,showPlanAll=false,showPkAll=false,showDiffAll=false,deferred=new Set(),planQ='',showAll=false,off=new Set(),diffKind='all',diffQ='',pkgQ='',pkgView='pkg',pkgSort={k:'cbm',d:-1},delArm=null,delAt=0,busy=false,openPkg=null,editPkg=null,addPkg=false,scanAll=false,fixAll=false;

function toast(msg){const t=$('#pkToast');t.textContent=msg;t.classList.add('on');clearTimeout(toast.t);toast.t=setTimeout(()=>t.classList.remove('on'),3600)}
function status(msg,kind){const s=$('#pkStatus');s.textContent=msg||'';s.className='pk-status'+(kind?' '+kind:'')}
async function api(url,opt={}){
 const o={credentials:'same-origin',...opt};if(o.body&&typeof o.body!=='string'){o.body=JSON.stringify(o.body);o.headers={'Content-Type':'application/json',...(o.headers||{})}}
 const r=await fetch(API+url,o);let d={};try{d=await r.json()}catch(e){}
 if(!r.ok)throw new Error(d.error||('Request failed ('+r.status+')'));return d}
function csv(name,rows){
 const s=rows.map(r=>r.map(v=>{v=v==null?'':String(v);v=/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v;/* never an Excel formula */return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v}).join(',')).join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+s],{type:'text/csv'}));a.download=name.replace(/[^\w.() -]+/g,'_');document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}
const rate=()=>{const v=Number(store.get('rate',''));return v>0?v:null};
const cur=()=>R&&R.lists[active];
const goal=k=>{const v=Number(store.get(k+':'+(cur()||{}).label,''));return v>0?v:null};
const target=()=>goal('target');
const rm=m3=>rate()?`RM ${n0(m3*rate())}`:'';
// what goes back to the server: the rows as read, without the geometry worked out for the 3D page
const slimPk=p=>{const q={...p};delete q.fill;delete q.lk;if(p.items)q.items=p.items.map(({g,gk,each,...r})=>r);return q};
const slimRd=r=>({rows:r.rows,items:r.items,packages:r.packages,readOk:r.readOk,sheetOk:r.sheetOk,source:r.source});
const slim=x=>({label:x.label,file:x.file,info:x.info,totals:x.totals,packages:(x.packages||[]).map(slimPk),unmeasured:(x.unmeasured||[]).map(slimPk),...((x.reading||[]).length?{reading:x.reading.map(slimRd)}:{})});
const theme=()=>document.documentElement.dataset.theme==='dark'?'dark':'light';
const board=()=>window.BMPackBoard;
const ins=()=>{const x=cur();return x&&R.insight?R.insight[x.label]:null};
const plan=()=>{const x=cur();return x&&R.plans?R.plans[x.label]:null};
const modelOf=x=>(x&&(x.model||(x.info&&(x.info.model||x.info.capacity))))||'';
const chip=m=>m?`<span class="pk-model" title="Boiler model">${esc(m)}</span>`:'';

/* ───────── tabs ───────── */
function setTab(t){
 if(LIST.includes(t)&&!cur())t='shipments';
 if(tab==='photos'&&t!=='photos')loadPhotoCounts();
 if(tab==='pack'&&t!=='pack'&&board())board().pause();
 if((tab==='load'||tab==='advice')&&t!==tab&&window.BMLoadPlanPage)window.BMLoadPlanPage.active(false);
 if(tab==='combine'&&t!=='combine'&&window.BMPackCombine&&window.BMPackCombine.active)window.BMPackCombine.active(false);   // 1C82: the 3D views rest while hidden
 tab=t;if(LIST.includes(t))lastListTab=t;root.querySelectorAll('.pk-tabs [data-tab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab===(t==='photos'?'advice':t))));
 for(const k of TABS)$('#tab-'+k).hidden=k!==t;
 const inList=LIST.includes(t);root.classList.toggle('pk-inlist',inList);
 for(const [id,on] of [['#pkHero',!inList],['#pkRibbon',!inList],['#pkLibTabs',!inList],['#pkListBar',inList],['#pkListTabs',inList]])$(id).hidden=!on;
 listBar();
 if(t==='standards'&&!stds)loadStandards();
 if(t==='standards'&&!mth)loadMethods();
 render();try{const top=root.getBoundingClientRect().top+window.scrollY-12;if(window.scrollY>top)window.scrollTo({top})}catch(e){}}
function tabState(){
 root.querySelectorAll('#pkListTabs [data-tab]').forEach(b=>b.disabled=!cur());
 combineChip();
 /* 1C80: ticking two shipments opens the Compare page too (it stayed grey until the button in the bar was pressed) */
 const c=compareData(),np=pickedIds().length;const ct=$('[data-tab="compare"]');ct.disabled=!c&&np<2;ct.title=ct.disabled?'Tick two or more shipments to compare them':'';$('#pkCmpChip').textContent=np>=2?np:c?c.labels.length:'';
 $('#pkCountChip').textContent=history.length||'';ribbon();listBar()}
/* 1C80 · the open list, in one line above its pages: its name, which draft it is, final or not, its totals */
let DST={},PLN={},lastListTab='draft';   // {saved list id: {no, status, reopened}} — from /history
const savedOf=x=>x?history.find(h=>h.label===x.label)||null:null;
const draftOf=x=>{const h=savedOf(x);if(!h)return null;const d=DST[h.id]||DST[String(h.id).toLowerCase()]||{no:1,status:'draft'};return {...d,id:h.id,saved:h}};
function draftChip(x,small){const d=draftOf(x);const up=R&&R.source==='upload'&&x&&(x.changed||!d||!R.sameAsSaved);
 if(!d)return `<span class="pk-dchip new" title="Read from a file — not in the library yet">Not saved</span>`;
 return `<span class="pk-dchip ${d.status==='final'?'final':'draft'}" title="${d.status==='final'?'Marked final':'A draft: it can still change'}">${d.status==='final'?(small?'Final':`Final · draft ${d.no}`):`Draft ${d.no}`}</span>${up&&R.source==='upload'?'<span class="pk-dchip new" title="What is on the page was read from a file and is not saved yet">new file, not saved</span>':''}`}
function containersOf(x){try{const L=window.BMPackLoad;if(!L||!x)return null;const B=board(),p=B&&B.planOf?B.planOf(x):x.plan;let t='40HC';try{const v=localStorage.getItem('bm.combine.ct');if(v&&L.TYPES[v])t=v}catch(e){}
  // 1D21: the same answer as the Load plan page (20' and 40' placed one by one) — the line said 4 × 40' HC, the page under it 4 × 40' GP
  const LP=window.BMLoadPlanPage,a=LP&&LP.quickC?LP.quickC(x,p||null,x===cur()?laterIdx():null):null;
  if(a&&a.pending)return {pending:true};
  if(a&&a.n)return {n:a.n,type:a.types.includes(' + ')?'':a.types.replace(/^\d+ × /,''),mix:a.types,over:a.left};
  const r=L.plan(L.boxesOf(x,p||null),t);return {n:r.containers.length,type:L.TYPES[t].name,over:r.oversize.length}}catch(e){return null}}
function listBar(){const el=$('#pkListBar');if(!el)return;const x=cur();
 const res=$('#pkResume');if(res){res.hidden=!x;if(x)res.innerHTML=`<span>Open list</span><b>${esc(x.label)}</b>${draftChip(x,true)}<i aria-hidden="true">→</i>`}
 if(!x){el.innerHTML='';return}
 const t=x.totals||{},c=containersOf(x),d=draftOf(x),many=R.lists.length>1;
 const needSave=R.source==='saved'?!!x.changed:(!x.savedNow||!!x.changed);
 el.innerHTML=`<button type="button" class="pk-back" data-tab="shipments" title="Back to all shipments — it stays open">${BACK}<span>All shipments</span></button>
  <div class="pk-lb-name"><span class="pk-eyebrow">${R.source==='upload'?'Read from '+esc(x.file||'a file'):'Packing list'}</span><h2 title="${esc(x.label)}">${esc(x.label)}</h2></div>
  <div class="pk-lb-state">${draftChip(x)}</div>
  <dl class="pk-lb-nums"><div><dt>Packages</dt><dd>${n0(t.packages)}</dd></div><div><dt>Volume</dt><dd>${n1(t.cbm)}<small> m³</small></dd></div><div><dt>Weight</dt><dd>${t1(t.kg)}<small> t</small></dd></div>
   ${c&&c.pending?'<div title="The containers are being worked out"><dt>Containers</dt><dd>…</dd></div>':c?`<div title="${c.mix?esc(c.mix)+' — worked out':'An estimate'} from the outer sizes. See AI advice"><dt>Containers</dt><dd>${c.n}<small class="mx">${c.type?' × '+esc(c.type):' of '+(c.mix||'').split(' + ').length+' types'}${c.over?` · ${c.over} too big`:''}</small></dd></div>`:''}</dl>
  <div class="pk-lb-acts">${many?`<label class="pk-lb-switch"><span>Uploaded</span><select data-listsel aria-label="Which uploaded packing list">${R.lists.map((l,i)=>`<option value="${i}"${i===active?' selected':''}>${esc(l.label)}</option>`).join('')}</select></label>`:''}
   ${needSave?(()=>{const h=R.source==='upload'?continues(x):savedOf(x),no=h?((DST[h.id]||{no:1}).no+1):0;
     return `<button type="button" class="pk-btn pk-primary" data-save title="${h?`Keep what is on the page as Draft ${no} of ${esc(h.label)} — Draft ${no-1} stays in its history`:'Keep '+esc(x.label)+' in Shipments (your library)'}">${h?`Save as Draft ${no}`:'Save to library'}</button>`})():''}</div>`}
const BACK='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>';

// 1C79: how many combine steps the open list has (the tab says it before it is opened)
function combineChip(){const c=$('#pkCombChip');if(!c)return;let n=0;try{const x=cur();if(x&&window.BMPackCombine){const B=board(),p=B&&B.planOf?B.planOf(x):null;n=window.BMPackCombine.find(x,p||x.plan).length}}catch(e){}c.textContent=n||''}

/* 1C80 · drafts. A saved list: its drafts and what changed since the one before (DOV). A list just read from a file:
   what changed against the saved list it is the next draft of (UPD) — the same name, else the saved list of the same
   project, else the one the person chooses on Overview. */
let DOV=null,UPD=null,nextOf={},against=null;
const projOf=l=>{const m=/\b([A-Z]{1,4}\s?-?\d{3,6}[A-Z]?)\b/.exec(String(l||'').toUpperCase());return m?m[1].replace(/[\s-]/g,''):''};
function continues(x){   // the saved list an uploaded one is the next draft of (null: a new list)
 if(!x||R.source!=='upload')return null;
 if(x.label in nextOf)return nextOf[x.label]?history.find(h=>h.id===nextOf[x.label])||null:null;
 const same=history.find(h=>h.label===x.label);if(same)return same;
 const pj=projOf(x.label)||projOf((x.info||{}).serial)||projOf(x.file);if(!pj)return null;
 const c=history.filter(h=>projOf(h.label)===pj||projOf((h.info||{}).serial)===pj);return c.length===1?c[0]:null}
async function loadOverview(force){
 const x=cur();if(!x)return;
 if(R.source==='saved'){const h=savedOf(x);if(!h)return;const key=h.id+'|'+(against||'');
  if(!force&&DOV&&DOV.key===key)return;DOV={key,id:h.id,loading:true,data:DOV&&DOV.id===h.id?DOV.data:null};
  try{const d=await api('/drafts?id='+encodeURIComponent(h.id)+(against?'&against='+encodeURIComponent(against):''));if(DOV&&DOV.key===key)DOV={key,id:h.id,data:d}}
  catch(e){if(DOV&&DOV.key===key)DOV={key,id:h.id,error:e.message}}}
 else{const h=continues(x);if(!h){UPD=null;return}const key=x.label+'|'+h.id+'|'+(x.rev||0);
  if(!force&&UPD&&UPD.key===key)return;UPD={key,id:h.id,loading:true};
  try{const d=await api('/drafts/diff',{method:'POST',body:{id:h.id,list:slim(x)}});if(UPD&&UPD.key===key)UPD={key,id:h.id,data:d}}
  catch(e){if(UPD&&UPD.key===key)UPD={key,id:h.id,error:e.message}}}
 if(cur()===x&&(tab==='draft'||tab==='photos'))render()}
const changesOf=x=>{if(!x||!R)return null;if(R.source==='saved'){const h=savedOf(x);return h&&DOV&&DOV.id===h.id&&DOV.data?DOV.data.changes:null}
 const h=continues(x);return h&&UPD&&UPD.id===h.id&&UPD.data?UPD.data.changes:null};
/* what to say beside a package on the Packages page: new or changed on this draft, can go into another, emptied by the plan */
function pkgMarks(x){const out={};if(!x)return out;const add=(i,k,t,tip)=>{(out[i]=out[i]||[]).push({k,t,tip:tip||''})};
 const ch=changesOf(x);
 if(ch)for(const r of ch.rows||[]){if(r.at==null)continue;
  if(r.kind==='added')add(r.at,'new','New on this draft');
  else if(r.kind==='changed')add(r.at,'chg','Changed',(r.what||[]).join(' · '));
  else if(r.kind==='renumbered')add(r.at,'ren','Was '+(r.was||'—'),'Only the number changed')}
 try{const B=board(),p=B&&B.planOf?B.planOf(x):x.plan;
  if(window.BMPackCombine){for(const st of window.BMPackCombine.find(x,p||null)){for(let k=0;k<st.guests.length;k++)add(st.guests[k],'cmb','Can go into '+st.hostId,st.text);add(st.host,'host',st.guestIds.join(', ')+' can go into it',st.text)}}
  const pk=x.packages||[],moved=new Map();for(const m of (p&&p.moves)||[]){if(m&&m.qty==null&&pk[m.from]&&pk[m.to]){const a=moved.get(m.from)||new Set();a.add(m.to);moved.set(m.from,a)}}
  for(const [g,hs] of moved)if(hs.size===1)add(g,'plan','Plan: into '+pk[[...hs][0]].id,'The packing plan empties this package into '+pk[[...hs][0]].id);
  for(const n of (p&&p.nest)||[])if(pk[n.g]&&pk[n.h])add(n.g,'plan','Plan: inside '+pk[n.h].id,'The packing plan puts this case inside '+pk[n.h].id)}catch(e){}
 return out}
/* the places (on the list) of the packages of the components marked "ships later" */
function laterIdx(){const x=cur(),I=ins()||{},out=new Set();if(!x||!deferred.size)return out;
 const ids=new Set();for(const c of I.components||[])if(deferred.has(c.key))for(const id of c.ids||[])ids.add(String(id));
 (x.packages||[]).forEach((p,i)=>{if(ids.has(String(p.id)))out.add(i)});return out}
/* what the Overview page needs to know and may do */
function factsOf(x){const F={};
 try{const B=board(),p=B&&B.planOf?B.planOf(x):x.plan;const steps=window.BMPackCombine?window.BMPackCombine.find(x,p||null):[];
  F.combine={n:steps.length,pkgs:steps.reduce((a,v)=>a+v.pkgs,0),cbm:steps.reduce((a,v)=>a+v.save,0),first:steps[0]?steps[0].title:''};
  const L=window.BMPackLoad;if(L){let t='40HC';try{const v=localStorage.getItem('bm.combine.ct');if(v&&L.TYPES[v])t=v}catch(e){}
   const now=L.plan(L.boxesOf(x,p||null),t),after=steps.length?L.plan(L.boxesOf(x,p||null,{without:new Set(steps.flatMap(v=>v.guests))}),t):now;
   F.load={type:L.TYPES[t].name,now:now.containers.length,after:after.containers.length,over:now.oversize.length,boxes:now.boxes}
   // 1C82: the containers placed one by one (packing_lorry.js), 20' and 40' mixed — the same answer as the Load plan page
   const LP=window.BMLoadPlanPage;if(LP&&LP.quickC&&now.boxes){const later=laterIdx(),a=LP.quickC(x,p||null,later),g=steps.flatMap(v=>v.guests),pr=g.length&&!(a&&a.saved)?LP.pair(x,{plan:p||null,out:later},{plan:p||null,out:new Set([...later,...g])},'container'):null,b=pr?pr.b:a;
    if(a&&(a.pending||b&&b.pending))F.load={pending:true,boxes:now.boxes};
    else if(a)F.load={saved:a.saved,mix:a.types,now:a.n,after:b?b.n:a.n,afterMix:b?b.types:a.types,over:a.left,boxes:now.boxes}}}
  try{if(window.BMLoadPlanPage&&window.BMLoadPlanPage.quick)F.lorry=window.BMLoadPlanPage.quick(x,p||null,laterIdx(),()=>{if(tab==='draft')render()})}catch(e){}   // 1C82: the lorries too
  const mv=new Set();for(const m of (p&&p.moves)||[])if(m&&m.qty==null)mv.add(m.from+'>'+m.to);F.plan={steps:mv.size+((p&&p.nest)||[]).length+Object.keys((p&&p.dims)||{}).length,note:x.planNote||null}}catch(e){}
 const pk=x.packages||[];F.noSize=(x.unmeasured||[]).length+pk.filter(q=>!(num(q.L)>0&&num(q.W)>0&&num(q.H)>0)).length;F.noKg=pk.filter(q=>!(num(q.kgEach)>0||num(q.kg)>0)).length;
 F.noItems=pk.filter(q=>!(q.items||[]).length).length;F.read=readData(x);
 const h=savedOf(x);F.photos=h?(photoN[String(h.id).toLowerCase()]||0):null;return F}
function draftCtx(){const x=cur(),h=savedOf(x),cont=continues(x);
 return {list:x,source:R.source,saved:h,draft:draftOf(x),history,overview:R.source==='saved'?DOV:null,upload:R.source==='upload'?{continues:cont,diff:UPD,savedNow:!!x.savedNow,candidates:history.map(k=>({id:k.id,label:k.label,no:(DST[k.id]||{no:1}).no}))}:null,
  facts:factsOf(x),api,toast,goTab:t=>setTab(t),against,
  pickAgainst:no=>{against=no||null;loadOverview(true)},
  pickNext:id=>{nextOf[x.label]=id||'';UPD=null;render();loadOverview(true)},
  save:()=>save(),saveNew:()=>save(null,{asNew:true}),
  setStatus:async st=>{try{await api('/drafts/status',{method:'POST',body:{id:h.id,status:st}});toast(st==='final'?`${x.label} marked final`:`${x.label} is a draft again`);await loadHistory();loadOverview(true)}catch(e){toast(e.message)}},
  restore:async no=>{try{const d=await api('/drafts/restore',{method:'POST',body:{id:h.id,no}});toast(`Draft ${no} brought back as Draft ${d.no||''} — the one before is kept`);stds=null;mth=null;against=null;DOV=null;await loadHistory();await openSaved(h.id,'draft')}catch(e){toast(e.message)}},
  pickFile:()=>{const i=$('#pkFiles');if(i)i.click()}}}

/* ───────── data ───────── */
let photoN={};   // 1C77: how many photos each saved list has (Shipments shows it)
async function loadPhotoCounts(){try{const r=await fetch('/api/quotation-packing-photos/counts',{credentials:'same-origin'});if(r.ok){photoN=(await r.json()).counts||{};if(tab==='shipments')render()}}catch(e){}}
let ready=false,asking=null;   // 1D70: until the first answer it says that they are loading
function loadHistory(){const p=readHistory().finally(()=>{if(asking===p)asking=null});return asking=p}
async function readHistory(){
 try{const d=await api('/history');history=d.lists||[];DST=d.drafts||{};PLN=d.plans||{}}catch(e){history=[];status(e.message,'bad')}ready=true;
 loadPhotoCounts();
 seedColours(history);
 for(const id of [...pick])if(!history.some(h=>h.id===id))pick.delete(id);
 tabState();render()}
async function loadStandards(){
 stds={loading:true};render();
 try{const d=await api('/standards');stds={rows:d.standards||[],suppliers:d.suppliers||[]}}catch(e){stds={error:e.message}}render()}
async function loadMethods(){
 mth={loading:true};
 try{const d=await api('/methods');mth={rows:d.components||[],lists:d.lists||[],pinned:d.pinned||0}}catch(e){mth={error:e.message}}render()}
async function pin(key,list){
 try{await api('/standard',{method:'POST',body:{key,value:list?{list}:null}});
  const r=mth&&mth.rows&&mth.rows.find(c=>c.key===key);if(r)r.standard=list||'';
  toast(list?`Standard set: pack it like ${list}`:'Standard cleared — the tightest earlier packing is used');render()}catch(e){toast(e.message)}}
async function readFiles(list){
 list=[...list].filter(f=>/\.(xlsx?|xlsm|pdf|png|jpe?g|tiff?|bmp|webp)$/i.test(f.name)&&!f.name.startsWith('~$')).slice(0,10);
 if(!list.length){status('Choose packing lists: Excel (.xls / .xlsx), PDF, or a scan (PDF, JPG, PNG, TIFF).','bad');return}
 if(busy)return;busy=true;status(`Reading ${list.length} packing list${list.length>1?'s':''}…`,'busy');
 // a scanned list is read page by page, every number more than once: the server says which page it is on
 const job='j'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
 const tick=setInterval(async()=>{try{const g=await api('/progress?job='+job);if(g&&g.pages&&busy)status(`Reading the scan “${g.file}” — page ${g.page} of ${g.pages}. Every number is read more than once and checked against the sheet’s own sums; a page takes about 10 seconds.`,'busy')}catch(e){}},2500);
 try{
  const enc=async f=>{const b=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<b.length;i+=0x8000)s+=String.fromCharCode.apply(null,b.subarray(i,i+0x8000));return {name:f.name,data:btoa(s)}};
  const d=await api('/analyze',{method:'POST',body:{job,files:await Promise.all(list.map(enc))}});
  load(d,'upload');
  status(`${d.lists.length} packing list${d.lists.length>1?'s':''} read`+(d.errors.length?` · could not read: ${d.errors.map(e=>e.file+' ('+e.error+')').join('; ')}`:'')+(d.historyWarning?' · '+d.historyWarning:''),d.errors.length?'bad':'');
 }catch(e){status(e.message,'bad')}finally{clearInterval(tick);busy=false;root.querySelectorAll('input[type=file]').forEach(i=>i.value='')}}
function load(d,source,keep){
 seedColours((d.lists||[]).map(l=>({vendors:(l.summary||{}).vendors||[]})));
 R=d;R.source=source;active=0;if(window.BMLoadPlanPage&&window.BMLoadPlanPage.setSaved)window.BMLoadPlanPage.setSaved(d.advice||Object.fromEntries((d.lists||[]).map(l=>[l.label,null])));DOV=null;UPD=null;against=null;laterOpen=null;off=new Set();diffKind='all';diffQ='';pkgQ='';showAll=false;editPkg=null;addPkg=false;scanAll=false;deferred=loadDeferred();
 // something to correct on the sheet (a package without a size, a sum that does not add up): the reading check opens by itself
 if(source==='upload'&&(d.lists||[]).some(l=>readData(l).todo))folds.add('read');
 tabState();setTab(keep&&LIST.includes(keep)?keep:'draft');loadOverview()}
async function openSaved(id,keep){
 if(busy)return;busy=true;status('Opening the saved packing list…','busy');
 try{load(await api('/open',{method:'POST',body:{id}}),'saved',keep);status('')}catch(e){status(e.message,'bad')}finally{busy=false}}
async function setRef(label){
 const x=cur();if(!x)return;status(`Comparing with ${label}…`,'busy');
 try{
  if(R.source==='saved'){const h=history.find(h=>h.label===x.label);const d=await api('/open',{method:'POST',body:{id:h.id,ref:label}});R.insight[x.label]=d.insight[x.label]}
  else R.insight[x.label]=await api('/insight',{method:'POST',body:{list:slim(x),issues:x.issues||[],ref:label,extra:R.lists.filter(y=>y!==x).map(slim)}});
  off=new Set();status('');render()}catch(e){status(e.message,'bad')}}
async function save(i,opt){
 const x=i==null?cur():R&&R.lists[i];if(!x)return;
 const h=R.source==='upload'&&!(opt&&opt.asNew)?continues(x):null,as=h&&h.label!==x.label?h.label:null;
 if(opt&&opt.asNew&&history.some(k=>k.label===x.label)){toast(`“${x.label}” is already a saved list — it would become its next draft. Rename one of them first.`);return}
 try{const d=await api('/history',{method:'POST',body:as?{list:slim(x),as}:{list:slim(x)}});x.changed=false;x.savedNow=true;
  toast(d.draft?`Saved as Draft ${d.draft} of ${d.label} — Draft ${d.draft-1} is kept in its history`:d.replaced?`${d.label}: saved (nothing changed in the packages)`:`${d.label} saved to the library as Draft 1`);
  stds=null;mth=null;DOV=null;UPD=null;await loadHistory();
  if(R&&R.lists.length===1&&x===cur())await openSaved(d.id,tab);else render()}catch(e){toast(e.message)}}
async function saveAll(){
 if(!R||busy)return;busy=true;let n=0;
 try{for(const x of R.lists){if(history.some(h=>h.label===x.label))continue;await api('/history',{method:'POST',body:{list:slim(x)}});x.changed=false;n++}
  toast(`${n} packing list${n===1?'':'s'} saved to the library`);stds=null;mth=null}catch(e){toast(e.message)}finally{busy=false}
 await loadHistory()}
// take an uploaded list off the page (nothing in the library changes)
function dropUploaded(i){
 if(!R||R.source!=='upload')return;
 if(i==null)R.lists=[];else{const x=R.lists[i];R.lists.splice(i,1);if(x){if(R.insight)delete R.insight[x.label];if(R.plans)delete R.plans[x.label]}}
 if(!R.lists.length){R=null;active=0;toast('Cleared. Saved shipments are untouched.')}else{active=Math.min(active,R.lists.length-1);toast('Removed from this page. Saved shipments are untouched.')}
 if(R&&R.compare&&R.compare.deep)R.compare=null;
 tabState();if(!R&&tab!=='shipments'&&tab!=='standards'&&tab!=='compare')return setTab('shipments');render()}
/* a package that is on the sheet without weight and size: the figures are typed in, the list is read again as a whole */
async function completeSize(form){
 const x=cur();if(!x||busy)return;const id=form.dataset.umform,v={};
 for(const k of ['L','W','H','kg']){const n=Number(form.elements[k].value);if(!(n>0)){form.elements[k].focus();return toast(`${id}: fill in length, width and height in metres and the weight in kg`)}v[k]=n}
 if(v.L>40||v.W>40||v.H>40)return toast(`${id}: the size is in metres (a 6.7 m drum is 6.7, not 6700)`);
 busy=true;status(`Adding ${id} to the list…`,'busy');
 try{
  const ref=((ins()||{}).diff||{}).ref;
  const d=await api('/complete',{method:'POST',body:{list:slim(x),sizes:{[id]:v},ref:ref?ref.label:'',extra:R.source==='upload'?R.lists.filter(y=>y!==x).map(slim):[]}});
  const nx=d.lists[0];nx.issues=(x.issues||[]).filter(i=>!(i.kind==='nosize'&&i.pkg===id));nx.sheets=x.sheets||[];if(x.reading)nx.reading=x.reading;nx.changed=true;if(R.source!=='saved')nx.fromHistory=false;
  R.lists[active]=nx;R.insight[nx.label]=d.insight[nx.label];if(d.plans&&d.plans[nx.label]){R.plans=R.plans||{};R.plans[nx.label]=d.plans[nx.label]}
  status('');toast(`${id} added: ${v.L} × ${v.W} × ${v.H} m, ${n0(v.kg)} kg. Press “${history.some(h=>h.label===nx.label)?'Update saved copy':'Save to library'}” to keep it.`);tabState();render()
 }catch(e){status(e.message,'bad')}finally{busy=false}}
/* V1C·9 — the list corrected by hand: a value the scan could not prove, a typing slip, a package that is missing.
   edits = [{op:'set'|'qty'|'remove'|'add', …}] (packing_history.correct); the server works the whole list out again. */
const scanLeft=x=>((x&&x.scan&&x.scan.review)||[]).filter(e=>!e.done);
async function correct(edits,msg){
 const x=cur();if(!x||busy)return false;busy=true;status('Working the list out again…','busy');
 try{
  const ref=((ins()||{}).diff||{}).ref;
  const d=await api('/correct',{method:'POST',body:{list:slim(x),edits,ref:ref?ref.label:'',extra:R.source==='upload'?R.lists.filter(y=>y!==x).map(slim):[]}});
  const nx=d.lists[0],rv=((x.scan||{}).review||[]);
  // what was looked at is off the list of things to check; packages after an added / removed one move by one
  for(const e of edits){
   if(e.op==='qty')rv.forEach(r=>{if(r.pkg===e.at&&r.item===e.item)r.done=true});
   if(e.op==='set')rv.forEach(r=>{if(r.pkg===e.at)r.done=true});
   if(e.op==='remove')rv.forEach(r=>{if(r.pkg===e.at){r.done=true;r.pkg=null}else if(r.pkg>e.at)r.pkg--});
   if(e.op==='add')rv.forEach(r=>{if(r.pkg!=null&&r.pkg>e.after)r.pkg++})}
  const touched=new Set(edits.filter(e=>e.op!=='add').map(e=>e.id));
  nx.issues=(x.issues||[]).filter(i=>!touched.has(i.pkg));nx.sheets=x.sheets||[];if(x.reading)nx.reading=x.reading;
  if(x.scan){nx.scan=x.scan;nx.info=nx.info||{};nx.info.scan={...((x.info||{}).scan||{}),open:scanLeft(x).length}}
  nx.changed=true;nx.rev=(x.rev||0)+1;if(R.source!=='saved')nx.fromHistory=false;
  R.lists[active]=nx;R.insight[nx.label]=d.insight[nx.label];if(d.plans&&d.plans[nx.label]){R.plans=R.plans||{};R.plans[nx.label]=d.plans[nx.label]}
  editPkg=null;addPkg=false;status('');
  toast(`${msg} Press “${history.some(h=>h.label===nx.label)?'Update saved copy':'Save to library'}” to keep it.`);tabState();render();return true
 }catch(e){status(e.message,'bad');toast(e.message);return false}finally{busy=false}}
function pkgForm(form){
 const x=cur();if(!x)return;const at=form.dataset.pkgform===''?null:+form.dataset.pkgform,g=k=>String(form.elements[k].value||'').trim(),f={id:g('id'),desc:g('desc'),pickup:g('pickup')};
 for(const k of ['n','kgEach','L','W','H']){const v=Number(g(k));if(!(v>0)){form.elements[k].focus();return toast('Fill in the number of packages, the weight of one package in kg and its length, width and height in metres')}f[k]=v}
 if(!f.id){form.elements.id.focus();return toast('The package needs a number (for example L-12)')}
 if(f.L>40||f.W>40||f.H>40)return toast('The size is in metres (a 6.7 m drum is 6.7, not 6700)');
 const items=[...form.querySelectorAll('[data-itrow]')].map(r=>({desc:r.querySelector('[name=idesc]').value.trim(),qty:r.querySelector('[name=iqty]').value.trim(),uom:r.querySelector('[name=iuom]').value.trim(),from:r.dataset.from===''?null:+r.dataset.from})).filter(i=>i.desc);
 if(at==null)return correct([{op:'add',after:(x.packages||[]).length-1,fields:f,items}],`${f.id} added to the list.`);
 return correct([{op:'set',at,id:x.packages[at].id,fields:f,items}],`${f.id} corrected.`)}
/* a saved list corrected by hand: its name and the heading of the sheet (customer, serial no., date, boiler model) */
async function saveEdit(form){
 const id=form.dataset.editform,h=history.find(k=>k.id===id);if(!h||busy)return;
 const f={};for(const k of ['label','endUser','serial','date','capacity'])f[k]=String(form.elements[k].value||'').trim();
 if(f.label.length<2){form.elements.label.focus();return toast('The list needs a name (at least 2 characters)')}
 busy=true;
 try{const d=await api('/history/'+id+'/edit',{method:'POST',body:{fields:f}});
  if(d.changed&&d.was&&d.was!==d.label&&R){for(const x of R.lists)if(x.label===d.was&&R.source==='saved'){x.label=d.label;if(R.insight&&R.insight[d.was]){R.insight[d.label]=R.insight[d.was];delete R.insight[d.was]}if(R.plans&&R.plans[d.was]){R.plans[d.label]=R.plans[d.was];delete R.plans[d.was]}}}
  editId=null;cmp=null;stds=null;mth=null;toast(d.changed?`${d.label} updated`:'Nothing changed');await loadHistory();tabState()}
 catch(e){toast(e.message)}finally{busy=false}}
async function del(id,btn){
 if(delArm!==id){delArm=id;delAt=Date.now();{const h=history.find(x=>x.id===id),n=((DST[id]||DST[String(id).toLowerCase()]||{}).no||1)-1;if(h)toast(`Press again to delete ${h.label}${n>0?` with its ${n} earlier draft${n>1?'s':''}`:''} — it cannot be brought back`)}render();setTimeout(()=>{if(delArm===id){delArm=null;render()}},4000);return}
 if(Date.now()-delAt<600)return;   // 1D21: the second half of a double click is not a yes
 delArm=null;try{const d=await api('/history/'+id,{method:'DELETE'});toast(`${d.label} deleted`);pick.delete(id);cmp=null;stds=null;mth=null;await loadHistory()}catch(e){toast(e.message)}}
function pickedIds(){return history.filter(h=>pick.has(h.id)).map(h=>h.id)}
var cmpFor='';
async function compare(){
 const ids=pickedIds();if(ids.length<2)return;
 cmp={loading:true};cmpFor=ids.join(',');tabState();setTab('compare');
 try{cmp=await api('/compare',{method:'POST',body:{ids}})}catch(e){cmp={error:e.message}}tabState();render()}
function compareData(){
 if(cmp&&(cmp.loading||cmp.error))return {labels:[],state:cmp};
 if(cmp&&cmp.deep)return cmp.deep;
 if(R&&R.compare&&R.compare.deep&&R.compare.deep.labels.length>=2)return R.compare.deep;
 return null}

/* ───────── render ───────── */
function ribbon(){
 const el=$('#pkRibbon');if(!el)return;
 const models=new Set(history.map(h=>h.model).filter(Boolean));
 const avg=k=>history.length?history.reduce((s,h)=>s+num((h.totals||{})[k]),0)/history.length:0;
 const last=history[0];
 el.innerHTML=[[ready?history.length:'—','saved shipments'],[models.size||'—','boiler models'],[history.length?n0(avg('cbm'))+' m³':'—','average volume'],[history.length?n0(avg('packages')):'—','average packages'],[last?esc(last.label):'—','last saved']]
  .map(([v,l])=>`<div><b>${v}</b><span>${l}</span></div>`).join('')}
/* what the AI advice and the Load plan need: the open list, its id in the library (a plan is saved for a saved list), and how the packing plan is kept with it */
function loadCtx(mode){const x=cur(),h=savedOf(x);return {mode,list:x,api,toast,board,later:laterIdx(),goTab:t=>setTab(t),changed:()=>listBar(),planKept:(k,types)=>{if(h)PLN[h.id]={...(PLN[h.id]||{}),[k]:types||''}},savedId:h&&R.source==='saved'&&!x.changed?h.id:'',
 keepPlan:async(l,plan)=>{await api('/plan',{method:'POST',body:{label:l.label,value:plan}});l.plan=plan;l.planNote=null;if(board()&&board().replan)board().replan(l)}}}
function render(){
 if(!root)return;
 if(tab==='shipments')$('#tab-shipments').innerHTML=shipmentsHtml();
 if(tab==='analysis')$('#tab-analysis').innerHTML=cur()?analysisHtml():'';
 if(tab==='pack'){const host=$('#tab-pack');
  if(cur()&&board())board().sync(host,{list:cur(),insight:ins(),api,toast,theme});
  else host.innerHTML=cur()?'<section class="pk-card"><p class="pk-muted">The 3D packing page could not load — reload the page.</p></section>':''}
 if(tab==='combine'){const host=$('#tab-combine');   // 1C79: half-full packages that can go together (packing_combine.js)
  if(cur()&&window.BMPackCombine)window.BMPackCombine.render(host,{list:cur(),api,toast,board,open3d,later:laterIdx(),goTab:t=>setTab(t),planChanged:()=>{try{PROP.delete(ins()||cur())}catch(e){}combineChip();listBar()}});
  else host.innerHTML=cur()?'<section class="pk-card"><p class="pk-muted">This page could not load — reload the page.</p></section>':''}
 if(tab==='draft'){const host=$('#tab-draft');   // 1C80: the drafts of the open list, what changed, what to check (packing_draft.js)
  if(cur()&&window.BMPackDraft)window.BMPackDraft.render(host,draftCtx());
  else host.innerHTML=cur()?'<section class="pk-card"><p class="pk-muted">This page could not load — reload the page.</p></section>':''}
 if(tab==='advice'){const host=$('#tab-advice');   // 1D66: how many containers, how many high cubes, open tops, flat racks (packing_loadplan.js)
  if(!cur())host.innerHTML='';
  else{if(!host.querySelector('#pkAdviceHost'))host.innerHTML='<div id="pkAdviceHost"></div><section class="pk-card pk-topack"><div><h3>Packages and photos</h3><p class="pk-muted">Every package as on the sheet, what is inside it, and its photos.</p></div><button type="button" class="pk-btn" data-tab="photos">Open the packages</button></section>';
   if(window.BMLoadPlanPage){window.BMLoadPlanPage.render($('#pkAdviceHost'),loadCtx('container'));window.BMLoadPlanPage.active(true)}
   else $('#pkAdviceHost').innerHTML='<section class="pk-card"><p class="pk-muted">This page could not load. Reload the page.</p></section>'}}
 if(tab==='load'){const host=$('#tab-load');   // 1C80: the containers of the open list (packing_load.js), and what ships later
  if(!cur())host.innerHTML='';
  else{if(!host.querySelector('#pkLoadHost'))host.innerHTML='<div id="pkLoadHost"></div><div id="pkLaterHost"></div>';
   const lc=loadCtx('lorry');
   // 1C82: the Load plan — the lorries (packing_loadplan.js, packing_lorry.js), or the containers for sea freight
   if(window.BMLoadPlanPage){window.BMLoadPlanPage.render($('#pkLoadHost'),lc);window.BMLoadPlanPage.active(true)}
   else if(window.BMPackCombine&&window.BMPackCombine.renderLoad)window.BMPackCombine.renderLoad($('#pkLoadHost'),lc);
   else $('#pkLoadHost').innerHTML='<section class="pk-card"><p class="pk-muted">The load plan could not load — reload the page.</p></section>';
   $('#pkLaterHost').innerHTML=laterHtml()}}
 if(tab==='compare')$('#tab-compare').innerHTML=compareTabHtml();
 if(tab==='photos'){const host=$('#tab-photos');const x=cur();   // 1C77: the photos of the open list (it must be in the library)
  if(window.BMPackingPhotos)window.BMPackingPhotos.render(host,{list:x,savedId:x?((history.find(h=>h.label===x.label)||{}).id||''):'',toast,saveList:()=>save(),marks:pkgMarks(x),open3d,goTab:t=>setTab(t)});
  else host.innerHTML='<section class="pk-card"><p class="pk-muted">The photos could not load — reload the page.</p></section>'}
 if(tab==='standards')$('#tab-standards').innerHTML=standardsHtml()}

function densBar(v,max){if(v==null)return '—';return `<span class="pk-dens"><b>${n2(v)}</b><span class="track"><i style="width:${Math.min(100,v/max*100).toFixed(1)}%"></i></span></span>`}
function vendorStrip(vs,total){
 if(!vs||!vs.length)return '<span class="pk-muted">—</span>';
 const sum=total||vs.reduce((s,v)=>s+num(v.cbm),0)||1;
 return `<span class="pk-vstrip" title="${esc(vs.map(v=>`${v.vendor}: ${n0(v.cbm)} m³ · ${v.packages} pkg`).join('\n'))}">${vs.map(v=>`<i style="width:${(num(v.cbm)/sum*100).toFixed(1)}%;background:${vcol(v.vendor)}"></i>`).join('')}</span>
  <small class="pk-vnames">${vs.slice(0,3).map(v=>`<em style="--c:${vcol(v.vendor)}">${esc(v.vendor)}</em>`).join('')}${vs.length>3?` +${vs.length-3}`:''}</small>`}
function shipmentsHtml(){
 const unsaved=R&&R.source==='upload'?R.lists.filter(l=>!history.some(h=>h.label===l.label)).length:0;
 const up=R&&R.source==='upload'&&R.lists.length?`<section class="pk-card pk-fresh"><div class="pk-head"><div><span class="pk-eyebrow">Just uploaded</span><h2>Read from the file</h2><p>Open one to see the analysis. <b>Save to library</b> keeps it in Saved shipments below, so later packing lists are compared with it. <b>Remove</b> only takes it off this page — a saved copy stays in the library until you delete it there.</p></div>
   <div class="pk-tools">${unsaved>1?`<button type="button" class="pk-btn pk-primary" data-saveall>Save all ${unsaved} to library</button>`:''}<button type="button" class="pk-btn pk-ghost" data-upclear>Clear this section</button></div></div>
  <div class="pk-uploaded">${R.lists.map((l,i)=>{const sv=history.some(h=>h.label===l.label);return `<div class="pk-upcard"><button type="button" class="pk-upopen" data-goto="${i}" title="Open the analysis of ${esc(l.label)}"><b>${esc(l.label)}</b>${chip(modelOf(l))}<small>${n0(l.totals.packages)} packages · ${n1(l.totals.cbm)} m³ · ${t1(l.totals.kg)} t${(l.unmeasured||[]).length?` · ${l.unmeasured.length} without size`:''}</small>${(r=>r.readOk===false?'<em class="pk-uprd bad">reading differs — open it</em>':r.todo?`<em class="pk-uprd warn">read in full · ${r.todo} to correct on the sheet</em>`:r.readOk?'<em class="pk-uprd ok">✓ read in full, the sheet adds up</em>':'')(readData(l))}</button>
    <div class="pk-upacts"><span class="pk-tag ${sv?'k-proven':'k-ref'}">${sv?'in the library':'not saved'}</span><button type="button" class="pk-btn pk-sm ${sv?'':'pk-primary'}" data-saveidx="${i}">${sv?'Update saved copy':'Save to library'}</button><button type="button" class="pk-btn pk-sm pk-ghost" data-updrop="${i}" title="Take ${esc(l.label)} off this page (a saved copy stays in the library)" aria-label="Remove ${esc(l.label)} from this page">Remove</button></div></div>`}).join('')}</div></section>`:'';
 const mx=Math.max(1,...history.map(h=>m3t(h.totals)||0));
 // V1C·15: type anything — name, customer, model, date, packer, or an item inside (steam drum, valve, tube)
 const shipHay=h=>{const i=h.info||{};return [h.label,h.file,h.model,i.endUser,i.serial,i.date,i.capacity,i.model,...(h.vendors||[]).map(v=>v.vendor),...Object.keys(h.byCategory||{}),h.find].filter(Boolean).join(' | ')};
 const qWords=shipQ.trim().toLowerCase().split(/[\s,\uff0c;\uff1b\u3001]+/).filter(Boolean);
 const shown=qWords.length?history.filter(h=>tm(shipHay(h),shipQ)):history;
 const hit=h=>{if(!qWords.length)return '';const t=(h.find||'').split(' | ');const m=t.filter(x=>qWords.some(w=>x.toLowerCase().includes(w))).slice(0,2);
   const inName=qWords.every(w=>[h.label,(h.info||{}).endUser,h.model,(h.info||{}).date].join(' ').toLowerCase().includes(w));return !inName&&m.length?`<span class="pk-hit">contains ${m.map(x=>`<mark>${esc(x.length>30?x.slice(0,29)+"…":x)}</mark>`).join(', ')}</span>`:''};
 const rows=shown.map(h=>{const t=h.totals||{},i=h.info||{};return `<tr class="${pick.has(h.id)?'sel':''}" data-ship="${esc(h.id)}">
   <td class="pk-check-cell"><input type="checkbox" data-pick="${esc(h.id)}" ${pick.has(h.id)?'checked':''} aria-label="Select ${esc(h.label)} to compare"></td>
   <td><b class="pk-lab">${esc(h.label)}</b><small>${esc(i.endUser||h.file||'')}</small>${(q=>q?`<small class="pk-planned">Saved plan: ${esc([q.container,q.lorry].filter(Boolean).join('; '))}</small>`:'')(PLN[h.id])}${hit(h)}${h.itemLines===0?((h.copyOf||[]).length?`<span class="pk-bare" title="An earlier copy of ${esc(h.copyOf.join(', '))}, saved without item lines. The newer list replaces it — this one can be deleted.">earlier copy of ${esc(h.copyOf[0])}${h.copyOf.length>1?' +'+(h.copyOf.length-1):''} · can be deleted</span>`
     :'<span class="pk-bare" title="Saved by an earlier version: package rows only, no item lines. Upload the Excel file again to get the contents, the 3D packing and the proven repacks.">no item lines · upload again</span>'):''}</td>
   <td>${chip(h.model)}</td><td class="pk-nowrap">${esc(i.date||'—')}</td><td class="r"><b>${n0(t.packages)}</b></td><td class="r">${t1(t.kg)} t</td><td class="r"><b>${n1(t.cbm)}</b> m³</td>
   <td class="r">${densBar(m3t(t),mx)}</td><td class="pk-vcell">${vendorStrip(h.vendors,num(t.cbm))}</td>
   <td><div class="pk-acts"><button type="button" class="pk-btn pk-sm" data-open="${esc(h.id)}">Open</button><button type="button" class="pk-btn pk-sm" data-edit="${esc(h.id)}" aria-expanded="${editId===h.id}" title="Change the name, customer, serial no., date or boiler model of ${esc(h.label)}">Edit</button><button type="button" class="pk-btn pk-sm pk-danger ${delArm===h.id?'armed':''}" data-del="${esc(h.id)}">${delArm===h.id?'Delete it?':'Delete'}</button></div></td></tr>
   ${editId===h.id?`<tr class="pk-editrow"><td colspan="10"><form class="pk-editform" data-editform="${esc(h.id)}" novalidate>
     <div class="pk-edith"><b>Edit ${esc(h.label)}</b><span>Only the name and the heading of the list change. Packages, sizes and weights stay as they were read from the file.</span></div>
     <label class="w2">Name of the list (project · shipment)<input name="label" maxlength="80" required value="${esc(h.label)}" autocomplete="off"></label>
     <label>Customer / end user<input name="endUser" maxlength="80" value="${esc(i.endUser||'')}" autocomplete="off"></label>
     <label>Serial no.<input name="serial" maxlength="40" value="${esc(i.serial||'')}" autocomplete="off"></label>
     <label>Date on the list<input name="date" maxlength="20" value="${esc(i.date||'')}" placeholder="e.g. 14/02/2025" autocomplete="off"></label>
     <label>Boiler model / capacity<input name="capacity" maxlength="30" value="${esc(i.capacity||'')}" placeholder="e.g. 35 MTON or 3535SAT VG" autocomplete="off" list="pkModels"></label>
     <datalist id="pkModels">${[...new Set(history.map(k=>(k.info||{}).capacity).filter(Boolean))].map(c=>`<option value="${esc(c)}"></option>`).join('')}</datalist>
     <div class="pk-editacts"><button type="submit" class="pk-btn pk-primary pk-sm">Save changes</button><button type="button" class="pk-btn pk-ghost pk-sm" data-editcancel>Cancel</button><small>The model decides which shipments a new list is compared with first (same model, then same steam class).</small></div></form></td></tr>`:''}`}).join('');
 const n=pick.size,bareN=history.filter(h=>h.itemLines===0).length;
 return `${up}<section class="pk-card">
  <div class="pk-head"><div><h2>Saved shipments</h2><p>Open a list to work on it. Tick two or more to compare them.</p></div>
   <div class="pk-tools">${history.length?`<label class="pk-shipsearch"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg><input id="pkShipQ" type="search" value="${esc(shipQ)}" placeholder="Search shipment, customer, model, item…" autocomplete="off" aria-label="Search saved shipments"></label>`:''}<label class="pk-btn pk-ghost pk-upmini"><input type="file" id="pkFiles2" accept=".xls,.xlsx,.xlsm,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp" multiple><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg><span>Add files</span></label></div></div>
  ${bareN?`<div class="pk-verdict gap pk-barenote"><b>${bareN} saved list${bareN>1?'s come':' comes'} from an earlier version and ${bareN>1?'have':'has'} no item lines</b> (${esc(history.filter(h=>h.itemLines===0).slice(0,5).map(h=>h.label).join(', '))}${bareN>5?' …':''}). Sizes, weights and categories are there, but not what is inside each package — so 3D packing draws ${bareN>1?'them':'it'} without contents and no repack can be proven. Upload the Excel file${bareN>1?'s':''} again (Add files) and press “Save to library”.</div>`:''}
  ${history.length?`<div class="pk-tablewrap"><table class="pk-table pk-ship"><thead><tr><th></th><th>Shipment</th><th>Model</th><th>Date</th><th class="r">Packages</th><th class="r">Weight</th><th class="r">Volume</th><th class="r">m³ / t</th><th>Packed by (m³)</th><th></th></tr></thead><tbody>${rows||`<tr><td colspan="10" class="pk-muted pk-noship">No saved shipment matches “${esc(shipQ)}”.</td></tr>`}</tbody></table></div>${qWords.length?`<p class="pk-shipcount">${shown.length} of ${history.length} shipments match “${esc(shipQ)}”.</p>`:''}`
   :!ready?'<p class="pk-status busy">Loading the saved shipments…</p>':`<label class="pk-drop"><input type="file" id="pkFiles3" accept=".xls,.xlsx,.xlsm,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp" multiple><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg><div><b>No saved shipments yet — drop packing lists here</b><small>Each file is read and checked; press “Save to library” on each to build the library.</small></div></label>`}
 </section>
 <div class="pk-selbar ${n>=1?'on':''}" role="region" aria-label="Selection"><span>${n} selected</span><button type="button" class="pk-btn pk-ghost pk-sm" data-clearpick>Clear</button><button type="button" class="pk-btn pk-primary" id="pkCompareBtn" ${n>=2?'':'disabled'}>Compare ${n>=2?n+' shipments':'(select 2+)'}</button></div>`}

/* ───────── analysis ─────────
   V1C·7 — the answer first. One card says how big the list is, why it differs from the benchmark and what can be
   done about it. Every other block (category by category, the repacks, step by step and by supplier, the notes, the
   containers, every package) is one line that opens on a click and stays open while you work in it. */
let folds=new Set((()=>{try{const v=JSON.parse(store.get('folds2','["chart"]'));return Array.isArray(v)?v.filter(f=>f!=='opt'):[]}catch(e){return ['chart']}})());
const FOLDS=['read','chart','dx','sup','fit','pkgs'];
const saveFolds=()=>store.set('folds2',JSON.stringify([...folds]));
let chartMetric=store.get('chartMetric','cbm'),chartLevel=store.get('chartLevel','prod'),chartAll=false,editId=null;
const PROP=new WeakMap();
const SECI={sum:'<path d="M4 19V5M4 19h16M8 16v-5M12 16V8M16 16v-7"/>',read:'<path d="M9 12.5l2 2 4-4.5"/><path d="M6 3h9l4 4v14H6z"/>',chart:'<path d="M4 6h9M4 12h16M4 18h6"/>',
 opt:'<path d="M12 3l2.1 5.4L20 10.5l-5.9 2.1L12 18l-2.1-5.4L4 10.5l5.9-2.1z"/><path d="M19 16.5l.8 2 .2.2 2 .8-2 .8-.2.2-.8 2-.8-2-.2-.2-2-.8 2-.8.2-.2z"/>',
 dx:'<path d="M4 5h16v14H4zM4 10h16M4 15h16M10 5v14"/>',sup:'<path d="M3 17V7h11v10M14 10h4l3 3v4h-7"/><circle cx="7.5" cy="17.5" r="1.8"/><circle cx="17.5" cy="17.5" r="1.8"/>',
 fit:'<path d="M3 7h18v10H3zM7.5 7v10M12 7v10M16.5 7v10"/>',pkgs:'<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>'};
const secIc=id=>`<span class="pk-secic" aria-hidden="true"><svg viewBox="0 0 24 24">${SECI[id]||''}</svg></span>`;
/* one titled, numbered part of the Analysis page: the title is always visible, the body opens on a click and stays open */
function sect(no,id,title,sum,body,flag){
 if(!body)return '';
 return `<details class="pk-card pk-fold pk-sec sec-${id}" data-fold="${id}" id="pkSec-${id}"${folds.has(id)?' open':''}>
  <summary><span class="pk-secno" aria-hidden="true">${no}</span>${secIc(id)}<span class="pk-foldt"><b>${title}</b><span class="pk-folds">${sum||''}</span></span>${flag||''}<i class="pk-foldc" aria-hidden="true"></i></summary>
  <div class="pk-foldb">${body}</div></details>`}
function analysisHtml(){
 const x=cur(),I=ins()||{},D=I.diff&&(I.diff.rows||[]).length?I.diff:null,B=I.bridge;
 const switcher=R.lists.length>1?`<div class="pk-chips pk-switch" role="group" aria-label="Uploaded packing lists">${R.lists.map((l,i)=>`<button type="button" data-list="${i}" aria-pressed="${i===active}">${esc(l.label)}<span>${n0(l.totals.cbm)} m³</span></button>`).join('')}</div>`:'';
 const nSec=(x.sections||[]).length,fit=I.fit||[],odd=fit.filter(f=>/OPEN|FLAT|BREAK/.test(f.kind)).reduce((s,f)=>s+f.packages,0);
 const V=(B&&B.vendors)||[],RD=readData(x);
 const parts=[
  ['read','Reading check',RD.sum,readHtml(x,I,RD),RD.flag],
  ['chart','Product comparison',D?`${esc(D.ref.label)} against ${esc(x.label)} — volume, quantity, packages, weight`:`the biggest categories of ${esc(x.label)}`,chartHtml(x,I),''],
  /* 1C81: the optimiser part is gone — the Combine page does that job now, step by step */
  ['dx','Category comparison',D?`${D.rows.filter(dxMoved).length} of ${D.rows.length} categories differ from ${esc(D.ref.label)}`:`${nSec} categor${nSec===1?'y':'ies'}, in the order of the sheet`,
    D?aiDiffHtml(x,I):sectionsOnlyHtml(x)+(B&&(B.rows||[]).length?`<h3 class="pk-sub">Component by component, against ${esc(B.ref)}</h3>${diffHtml(B)}`:''),''],
  ['sup','Supplier comparison',V.length?`${V.length} supplier${V.length===1?'':'s'} (pick-up points) against ${esc(B.ref)}`:'',whyHtml(x,I),''],
  ['fit','Container fit',odd?`${n0(odd)} package${odd===1?'':'s'} need flat rack, open top or breakbulk`:'every package fits a standard container',fitHtml(I),odd?`<span class="pk-secflag warn">${n0(odd)} oversize</span>`:''],
  ['pkgs','All packages',`${(x.packages||[]).length} lines${x.noItems?'':' · what is inside each one'}`,packagesHtml(x),'']].filter(p=>p[3]);
 const nav=`<nav class="pk-secnav" aria-label="Parts of this page"><span class="pk-secnavt">On this page</span>
   <button type="button" data-secgo="sum"><i>1</i>Summary</button>${parts.map((p,i)=>`<button type="button" data-secgo="${p[0]}"><i>${i+2}</i>${p[1]}${/warn/.test(p[4]||'')?'<em class="dot" title="Needs attention"></em>':''}</button>`).join('')}
   <button type="button" class="pk-secall" data-foldall>${FOLDS.every(f=>folds.has(f)||!parts.some(p=>p[0]===f))?'Close all':'Open all'}</button></nav>`;
 return `${switcher}${nav}${keyHtml(x,I,RD)}
 <div class="pk-foldlist">${parts.map((p,i)=>sect(i+2,p[0],p[1],p[2],p[3],p[4])).join('')}</div>`}
/* 1 · Summary — the list, its size, the verdict against the benchmark in one line and four figures. Nothing else:
   the proof of the reading, the chart and the tables each have their own titled part below. */
function keyHtml(x,I,RD){
 const t=x.totals||{},B=I.bridge,D=I.diff&&(I.diff.rows||[]).length?I.diff:null,F=bossFacts(x,I),saved=history.some(h=>h.label===x.label);
 const entered=(x.packages||[]).filter(p=>p.entered);
 const refs=I.refs||[],models=I.refModels||{},A=I.actions||[],ref=D?D.ref.label:'';
 const d=(v,dd,u='')=>B?`<span class="d ${v>0?'up':v<0?'down':''}">${sg(v,dd)}${u} vs ${esc(B.ref)}</span>`:'';
 const ratio=m3t(t),rr=B?B.refTotals.m3PerTonne:null;
 const meta=[x.info&&x.info.endUser,x.info&&x.info.date&&('dated '+x.info.date),x.file,R.source==='saved'?'from saved shipments':''].filter(Boolean);
 const cls=v=>v>.05?'up':v<-.05?'down':'';
 const tile=(lab,v,sub,c)=>`<div class="pk-dxtile ${c||''}"><span>${lab}</span><b>${v}</b><small>${sub}</small></div>`;
 const proven=A.filter(a=>a.proven&&a.save>0),cut=proven.reduce((s,a)=>s+a.save,0),total=num(t.cbm);
 const miss=(D&&D.missing)||[],bare=!!(x.noItems||I.bare),bareRef=!!(ref&&(I.bareRefs||[]).includes(ref)),copies=I.copies||[];
 const check=RD.todo?`<button type="button" class="pk-keychk bad" data-secgo="read">${RD.todo} thing${RD.todo>1?'s':''} to correct on the sheet — Reading check</button>`
   :RD.readOk?'<button type="button" class="pk-keychk ok" data-secgo="read">✓ read in full, every row adds up</button>':'';
 const verdict=F?`<p class="pk-keyv"><b class="${F.d>.05?'up':F.d<-.05?'down':''}">${sg(F.d)} m³</b> <span>(${sg(F.pct,0)}%) against ${esc(F.S.ref)}</span> — ${esc(bossLead(F))}.</p>`
  :D?`<p class="pk-keyv">${esc(D.headline)}</p>`
  :`<p class="pk-keyv none">${(t.packages||0)<40&&refs.length?'This looks like a part-shipment (a few packages), so it is not compared with a whole boiler. Choose a list under “Compare with”, or compare it together with the other shipment of this project in Compare.':refs.length?'No saved shipment is close enough to compare with. Choose one under “Compare with”.':'There is no earlier packing list to compare with yet. Save this one (and earlier shipments): every new list is then explained against the closest one.'}</p>`;
 const tiles=D?`<div class="pk-dxtiles">
   ${tile('What is shipped',sg(D.scope)+' m³','parts on one list only, and more or less of the same goods',cls(D.scope))}
   ${tile('How it is packed',sg(D.packing)+' m³',D.rowsOnly?'the same components, bigger or smaller — without item lines this includes more or less of the same goods':'the same goods in the same amount, packed bigger or smaller',cls(D.packing))}
   ${miss.length?tile('No size on the sheet yet',(Math.abs(num(D.pending))>=.05?sg(D.pending)+' m³':esc(miss.map(m=>m.id).slice(0,3).join(', '))),`${esc(miss.map(m=>m.id).slice(0,3).join(', '))}${miss.length>3?' …':''} — ${D.expected?`expect about ${n0(D.expected)} m³ once measured`:'not in the total yet'}`,'warn'):''}
   ${tile('Proven repacks',proven.length?'−'+n1(cut)+' m³':'none',proven.length?`${proven.length} step${proven.length===1?'':'s'} already done on an earlier shipment → ${n1(total-cut)} m³`:bare||bareRef?'the contents are not saved, so nothing can be proven':'nothing is packed bigger than an earlier shipment managed',proven.length?'down':'')}</div>`:'';
 const notes=[
  bare?`<div class="pk-verdict gap"><b>${esc(x.label)} was saved without its item lines.</b> An earlier version kept only the package rows: sizes, weights and categories are right, but what is inside each package is not known here. So the lists are compared by package rows only, no repack can be proven, and 3D packing draws the packages without contents. Upload the Excel file again and save it${copies.length?'':' (under the same name it replaces this copy)'}.</div>`:'',
  !bare&&bareRef?`<div class="pk-verdict gap"><b>${esc(ref)} was saved without its item lines</b> (by an earlier version). The two lists are therefore compared by package rows only, and no repack is proposed from it — the contents cannot be checked. Upload its Excel file again and save it.</div>`:'',
  copies.length?`<div class="pk-verdict gap"><b>${esc(copies.join(', '))} in Shipments ${copies.length>1?'hold':'holds'} the same packages as ${esc(x.label)}</b> — an earlier copy of this shipment. It is never used as the benchmark; delete it in Shipments to keep the library clean.</div>`:'',
  entered.length?`<p class="pk-pdfnote pk-entered"><span aria-hidden="true">✎</span> ${entered.map(p=>`<b>${esc(p.id)}</b> ${p.L} × ${p.W} × ${p.H} m · ${n0(p.kg)} kg`).join('; ')} — weight and size typed in by hand (the sheet had none). ${R.source==='saved'&&!x.changed?'':`Press “${saved?'Update saved copy':'Save to library'}” to keep ${entered.length>1?'them':'it'}.`}</p>`:''].join('');
 return `<section class="pk-card pk-summary pk-boss pk-key" id="pkSec-sum" aria-labelledby="pkKeyH">
  <div class="pk-head"><div><span class="pk-sectitle"><span class="pk-secno" aria-hidden="true">1</span>${secIc('sum')}<span>Summary</span></span><h2 class="pk-big" id="pkKeyH">${esc(x.label)} ${chip(I.model||modelOf(x))}</h2><p>${esc(meta.join(' · '))}${check?(meta.length?' · ':'')+check:''}</p></div>
   <div class="pk-tools">${refs.length?`<label class="pk-field">Compare with<select id="pkRef">${D?'':'<option value="">— choose a shipment —</option>'}${refs.map(r=>`<option value="${esc(r)}" ${r===ref?'selected':''}>${esc(r)}${models[r]?' · '+esc(models[r]):''}${models[r]&&models[r]===I.model?' ✓':''}</option>`).join('')}</select></label>`:''}
    ${R.source==='saved'&&!x.changed?'':`<button type="button" class="pk-btn pk-primary" data-save title="${saved?'Replace the copy in Shipments with this one':'Keep '+esc(x.label)+' in Shipments (your library): later lists are compared with it'}">${saved?'Update saved copy':'Save to library'}</button>`}
    ${F?`<button type="button" class="pk-btn" data-boss="print"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 9V3h10v6M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2M7 14h10v7H7z"/></svg><span>Print report</span></button>`:''}</div></div>
  <dl class="pk-kpis pk-kpis4">
   <div class="pk-kpi k1"><dt>Volume</dt><dd>${n1(t.cbm)}<small>m³</small></dd>${d(B&&B.dCbm,1,' m³')}</div>
   <div class="pk-kpi k2"><dt>Packages</dt><dd>${n0(t.packages)}</dd>${d(B&&B.dN,0)}</div>
   <div class="pk-kpi k3"><dt>Gross weight</dt><dd>${t1(t.kg)}<small>t</small></dd>${B?`<span class="d">${sg(B.dKg/1000,1)} t vs ${esc(B.ref)}</span>`:''}</div>
   <div class="pk-kpi k4"><dt>m³ per tonne</dt><dd>${ratio?n2(ratio):'—'}</dd>${B&&rr&&ratio?`<span class="d ${ratio>rr*1.02?'up':ratio<rr*.98?'down':''}">${esc(B.ref)}: ${n2(rr)}</span>`:''}</div>
  </dl>
  ${verdict}${tiles}${notes}
 </section>`}

/* 2 · Reading check — the proof that the file was read completely, and what is wrong on the sheet itself.
   The server counts every sheet twice (the reader, and a second walk row by row); the two counts are laid side by side
   here. A typing slip on the sheet (a total that does not add up, a package without a size) is listed apart: it is
   not a reading problem, and the list already uses the corrected figure. */
function readData(x){
 const S=x.reading||[],um=x.unmeasured||[],kept=(x.info||{}).reading||null,SC=x.scan||null,left=scanLeft(x);
 // a scanned list: what does not add up is a reading to look at (listed with the line of the scan), not a slip on the sheet
 const ISS=SC?left.filter(e=>e.kind!=='nosize'):(x.issues||[]).filter(i=>!(i.kind==='nosize'&&um.some(u=>u.id===i.pkg)));
 const tot=k=>S.reduce((a,s)=>a+num(s[k]),0);
 const readOk=S.length?S.every(s=>s.readOk):kept?!!kept.readOk:null,todo=ISS.length+um.length;
 const counts=S.length?`${n0(tot('rows'))} rows · ${n0(tot('packages'))} packages · ${n0(tot('items'))} item lines`:kept?`${n0(kept.rows)} rows · ${n0(kept.packages)} packages · ${n0(kept.items)} item lines when it was uploaded`:'';
 const sum=[SC?`scan · ${n0(SC.pages)} page${SC.pages===1?'':'s'}`:'',counts,readOk===false?'the two counts differ — see inside':readOk?'read in full':'',todo?(SC?`${todo} to look at`:`${todo} thing${todo>1?'s':''} to correct on the sheet`):(S.length||kept)?'the sheet adds up':''].filter(Boolean).join(' · ')||'the file is not stored — upload it again to run the check';
 const flag=readOk===false?'<span class="pk-secflag bad">reading differs</span>':todo?`<span class="pk-secflag warn">${todo} to ${SC?'look at':'correct'}</span>`:readOk?'<span class="pk-secflag ok">✓ read in full</span>':'';
 return {S,um,ISS,kept,readOk,todo,sum,flag,SC}}
/* A scanned list. The numbers on it prove each other (L × W × H × packages = volume, weight × packages = total weight, the
   rows = the total row); a quantity has nothing to prove it, so it is read several times and must come out the same.
   What is left is short and shown with the line of the scan it came from — to confirm or to correct, never guessed. */
function scanHtml(x){
 const SC=x.scan;if(!SC)return '';
 const left=scanLeft(x),fx=SC.fixes||[],eng=SC.engine==='windows'?'Windows OCR':'Tesseract';
 const item=(e,i)=>{const k=(x.scan.review||[]).indexOf(e),p=e.pkg!=null?(x.packages||[])[e.pkg]:null;
  const act=e.kind==='qty'&&p&&e.item!=null?`<form class="pk-scanfix" data-scanqty="${k}" novalidate><label>Quantity<input type="number" name="qty" min="0" step="any" inputmode="decimal" value="${esc(e.value===''||e.value==null?'':e.value)}" aria-label="Quantity of ${esc(e.desc||'')}"></label><button type="submit" class="pk-btn pk-primary pk-sm">${e.value===''?'Save':'Confirm'}</button></form>`
   :p?`<div class="pk-scanfix"><button type="button" class="pk-btn pk-primary pk-sm" data-pkgedit="${e.pkg}">Check ${esc(p.id)}</button><button type="button" class="pk-btn pk-ghost pk-sm" data-scanok="${k}">It is right</button></div>`
   :`<div class="pk-scanfix"><button type="button" class="pk-btn pk-ghost pk-sm" data-scanok="${k}">Seen</button></div>`;
  return `<li class="pk-scanrow"><div class="pk-scantxt"><b>${esc(e.text)}</b><small>${e.page?`page ${n0(e.page)}`:''}${(e.reads||[]).length>1?` · read as ${e.reads.map(esc).join(' / ')}`:''}</small></div>${act}${e.img?`<img src="${e.img}" alt="The line of the scan: ${esc(e.text)}" loading="lazy">`:''}</li>`};
 const shown=scanAll?left:left.slice(0,6);
 const head=`<div class="pk-scanhead ${left.length?'todo':'ok'}"><span class="pk-scanic" aria-hidden="true">${left.length?'!':'✓'}</span><div><b>${left.length?`${left.length} value${left.length>1?'s':''} to look at`:'Every value is confirmed'}</b>
   <span>Read from a scan with ${eng}: ${n0(SC.pages)} page${SC.pages===1?'':'s'}, ${n0(SC.numbers)} numbers. ${n0(SC.proved)} are proved by the sheet’s own sums, ${n0(SC.agreed)} came out the same on every reading${SC.voted?`, ${n0(SC.voted)} on most readings`:''}.${SC.totalOk===true?' The packages add up to the total row.':SC.totalOk===false?' The packages do not add up to the total row.':''}</span></div></div>`;
 const skipped=(SC.turned||[]).length?`<p class="pk-note">Page${SC.turned.length>1?'s':''} ${SC.turned.join(', ')} ${SC.turned.length>1?'were':'was'} fed in turned and read the right way up.</p>`:'';
 const fixes=fx.length?`<details class="pk-scanfixes"${fixAll?' open':''}><summary>${fx.length} reading${fx.length>1?'s':''} put right by the sums</summary><ul>${fx.map(f=>`<li>${esc(f.text)}${f.page?` <small>page ${n0(f.page)}</small>`:''}</li>`).join('')}</ul></details>`:'';
 return `<div class="pk-scan">${head}${left.length?`<ul class="pk-scanlist">${shown.map(item).join('')}</ul>${left.length>6?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-scanall>${scanAll?'Show the first 6 only':`Show all ${left.length}`}</button></div>`:''}`:''}${skipped}${fixes}</div>`}
function readHtml(x,I,RD){
 const {S,um,ISS,kept,readOk}=RD,t=x.totals||{},D=I.diff&&(I.diff.rows||[]).length?I.diff:null,miss=(D&&D.missing)||[],ref=D?D.ref.label:'',saved=history.some(h=>h.label===x.label);
 const tick=ok=>`<span class="pk-rdic ${ok?'ok':'bad'}" aria-hidden="true">${ok?'✓':'!'}</span>`;
 const sheets=S.map(s=>`<div class="pk-rdsheet"><div class="pk-rdh"><b>${s.source==='scan'?'Scan':s.source==='pdf'?'PDF':'Sheet'} “${esc(s.sheet||'')}”</b><span>${s.source==='scan'?'lines':'rows'} ${n0(s.firstRow)} – ${n0(s.lastRow)}</span></div>
   <dl class="pk-rdnums"><div><dt>Rows typed</dt><dd>${n0(s.rows)}</dd></div><div><dt>Package rows</dt><dd>${n0(s.lines)}</dd></div><div><dt>Packages</dt><dd>${n0(s.packages)}</dd></div><div><dt>Item lines</dt><dd>${n0(s.items)}</dd></div>${s.unmeasured?`<div class="warn"><dt>Without size</dt><dd>${n0(s.unmeasured)}</dd></div>`:''}</dl>
   <ul class="pk-rdchecks">${(s.checks||[]).map(c=>`<li class="${c.ok?'is-ok':c.kind==='reading'?'is-bad':'is-warn'}">${tick(c.ok)}<div><b>${esc(c.text)}</b>${c.note?`<small>${esc(c.note)}</small>`:''}</div><em>${c.kind==='reading'?'reading':'the sheet'}</em></li>`).join('')}</ul>
   ${(s.skipped||[]).length?`<p class="pk-note">Rows with a weight and a size that are not in the list: ${s.skipped.map(k=>`row ${k.row} (${esc(k.text)})`).join('; ')}.</p>`:''}
   ${(s.partial||[]).length?`<p class="pk-note">Rows with only part of the figures typed in: ${s.partial.map(k=>`row ${k.row} — ${esc(k.text)} (has ${esc(k.has)})`).join('; ')}.</p>`:''}
   <p class="pk-rdcols">Columns found: ${esc((s.columns||[]).join(' · '))}${(s.absent||[]).length?` <span>Not on this sheet: ${esc(s.absent.join(' · '))}</span>`:''}</p></div>`).join('');
 const intro=S.length?`<p class="pk-foldp">Counted twice — by package and row by row. <b>Reading</b>: was anything missed. <b>The sheet</b>: does it add up.</p>`
   :kept?`<p class="pk-foldp">From the library: ${n0(kept.packages)} packages, ${n0(kept.items)} item lines — ${kept.readOk?'both counts agreed':'the counts differed'} at upload. Upload the file again to see it row by row.</p>`
   :`<p class="pk-foldp">Saved before the reading check existed. Upload the file again and press “Update saved copy” to check it.</p>`;
 const umBlock=um.length?`<div class="pk-verdict gap pk-um"><b>${um.length} package${um.length>1?'s':''} on the sheet without weight and size</b> — ${um.length>1?'they are':'it is'} not in the ${n1(t.cbm)} m³ of ${esc(x.label)}. Ask for the figures and type them in here (or correct the Excel file and upload it again): the list is then complete and can be saved.
    <div class="pk-umlist">${um.slice(0,12).map(u=>{const m=miss.find(k=>k.id===u.id)||{},ls=m.likeSize;return `<form class="pk-umrow" data-umform="${esc(u.id)}" novalidate>
      <div class="pk-umid"><b>${esc(u.id)}</b><span>${esc(u.desc||'')}</span>${m.like?`<small>${esc(ref)} shipped it as ${esc(m.like)}${m.expect?` · ${n1(m.expect)} m³`:''}${ls?` · ${n0(ls.kg)} kg`:''}</small>`:''}</div>
      <label>L (m)<input type="number" name="L" min="0.02" max="40" step="0.01" inputmode="decimal" required aria-label="Length of ${esc(u.id)} in metres"></label>
      <label>W (m)<input type="number" name="W" min="0.02" max="40" step="0.01" inputmode="decimal" required aria-label="Width of ${esc(u.id)} in metres"></label>
      <label>H (m)<input type="number" name="H" min="0.02" max="40" step="0.01" inputmode="decimal" required aria-label="Height of ${esc(u.id)} in metres"></label>
      <label>Weight (kg)<input type="number" name="kg" min="0.1" max="500000" step="1" inputmode="decimal" required aria-label="Gross weight of ${esc(u.id)} in kg"></label>
      <div class="pk-umact">${ls?`<button type="button" class="pk-btn pk-ghost pk-sm" data-umlike="${esc(u.id)}" data-v="${ls.L},${ls.W},${ls.H},${ls.kg}" title="Fill in the size and weight ${esc(ref)} shipped — change them if this one differs">Same as ${esc(ref)}</button>`:''}<button type="submit" class="pk-btn pk-primary pk-sm">Add to the list</button></div></form>`}).join('')}${um.length>12?`<p class="pk-note">…and ${um.length-12} more.</p>`:''}</div></div>`:'';
 const where=i=>/PDF/.test(i.sheet||'')?'PDF':[i.sheet?`sheet “${esc(i.sheet)}”`:'',i.cell?`cell <b>${esc(i.cell)}</b>`:i.row?`row ${esc(i.row)}`:''].filter(Boolean).join(', ');
 const issBlock=RD.SC?'':ISS.length?`<div class="pk-isshead"><b>${ISS.length} thing${ISS.length>1?'s':''} on the sheet itself ${ISS.length>1?'do':'does'} not add up</b> — typing slips in the file, not reading mistakes. ${esc(x.label)} already counts the corrected figure; fix the cell${ISS.length>1?'s':''} in Excel so the file agrees.</div>
   <ul class="pk-issues">${ISS.slice(0,ISS.length>6&&!showIss?5:60).map(i=>`<li>${esc(i.text)}.${i.kind==='weight'&&i.cell&&i.fix?` <span class="pk-fixit">In Excel: type <b>${esc(i.fix)}</b> in ${esc(i.cell)}.</span>`:''} <small>${where(i)}</small></li>`).join('')}${ISS.length>6?`<li class="pk-issmore"><button type="button" class="pk-keymore" data-issall>${showIss?'Show the first 5 only':`Show all ${ISS.length}`}</button></li>`:''}</ul>`:'';
 const good=S.length&&readOk&&!ISS.length&&!um.length&&!RD.SC?`<div class="pk-verdict good"><b>Read in full, and the sheet adds up.</b> Nothing to correct.</div>`:'';
 const pdf=x.info&&x.info.pdf&&x.info.pdf.note?`<p class="pk-pdfnote"><span aria-hidden="true">✓</span> ${esc(x.info.pdf.note)}</p>`:'';
 return `${RD.SC?'':intro}${scanHtml(x)}${good}${sheets?`<div class="pk-rdgrid">${sheets}</div>`:''}${umBlock}${issBlock}${pdf}`}

/* 3 · Product comparison — a horizontal bar chart: one row per product (or per category), the benchmark above, this
   list below, both on one axis. Volume first (freight is paid on it); quantity, packages and weight on a click.
   Quantity bars share a row, not an axis: every product is counted in its own unit. */
const CHM={cbm:['Volume','m³',1],qty:['Quantity','',0],n:['Packages','pkg',0],kg:['Weight','t',1]};
function chartRows(x,I){
 const D=I.diff&&(I.diff.rows||[]).length?I.diff:null,m=chartMetric,val=(s,k)=>!s?0:k==='kg'?num(s.kg)/1000:num(s[k]);
 if(!D)return {single:true,rows:(x.sections||[]).map(c=>({label:c.sec,sec:c.sec,cur:m==='kg'?num(c.kg)/1000:m==='n'?num(c.packages):num(c.cbm),ref:null,unit:CHM[m==='qty'?'cbm':m][1],dCbm:num(c.cbm)})).sort((a,b)=>b.cur-a.cur)};
 let rows;
 if(m==='qty'||chartLevel==='prod'){
  rows=[];for(const r of D.rows)for(const p of r.parts||[]){
   if(m==='qty'){const q=p.qty;if(!q||(q.ref==null&&q.cur==null))continue;rows.push({label:p.label,sub:r.sec,sec:r.sec,ref:q.ref==null?null:num(q.ref),cur:q.cur==null?null:num(q.cur),unit:uomTxt(q.uom),dCbm:num(p.dCbm),kind:p.kind,own:true})}
   else rows.push({label:p.label,sub:r.sec,sec:r.sec,ref:p.ref?val(p.ref,m):null,cur:p.cur?val(p.cur,m):null,unit:CHM[m][1],dCbm:num(p.dCbm),kind:p.kind})}}
 else rows=D.rows.map(r=>({label:r.sec,sec:r.sec,ref:r.ref&&r.ref.n?val(r.ref,m):null,cur:r.cur&&r.cur.n?val(r.cur,m):null,unit:CHM[m][1],dCbm:num(r.dCbm),kind:r.kind}));
 const dv=r=>Math.abs(num(r.cur)-num(r.ref));
 // quantity: first the products both lists carry in a different amount, then those on one list only, then the unchanged
 const grp=r=>r.ref!=null&&r.cur!=null?(dv(r)>1e-9?0:2):1;
 rows.sort(m==='qty'?(a,b)=>grp(a)-grp(b)||Math.abs(b.dCbm)-Math.abs(a.dCbm)||dv(b)-dv(a):(a,b)=>dv(b)-dv(a)||Math.abs(b.dCbm)-Math.abs(a.dCbm));
 return {single:false,rows,D}}
function chartHtml(x,I){
 const C=chartRows(x,I),m=chartMetric,M=CHM[m],dd=M[2],all=C.rows,N=6,rows=chartAll?all:all.slice(0,N);
 if(!all.length&&m!=='qty')return '';
 const D=C.D,refL=D?D.ref.label:'',curL=x.label;
 const fmtv=(v,r)=>v==null?'—':(m==='qty'?qn(v):fmt(v,dd))+(r.unit?' '+esc(r.unit):'');
 const mx=Math.max(1e-9,...all.map(r=>Math.max(num(r.ref),num(r.cur))));
 const chips=(set,curV,attr)=>set.map(([k,l,dis])=>`<button type="button" ${attr}="${k}" aria-pressed="${curV===k}" ${dis?'disabled title="'+dis+'"':''}>${l}</button>`).join('');
 const metricSet=C.single?[['cbm','Volume (m³)'],['n','Packages'],['kg','Weight (t)']]:[['cbm','Volume (m³)'],['qty','Quantity'],['n','Packages'],['kg','Weight (t)']];
 const levelSet=[['prod','By product'],['cat','By category',m==='qty'?'Quantities are counted per product':'']];
 const bar=(v,cls,own,r)=>{const w=v==null?0:Math.max(v>0?.6:0,num(v)/(own?Math.max(1e-9,num(r.ref),num(r.cur)):mx)*100);
  return `<span class="pk-hbar ${cls}${v==null?' none':''}"><span class="trk"><i style="width:${w.toFixed(2)}%"></i></span><em>${v==null?(cls==='cur'&&r.kind==='missing'?'no size yet':r.kind==='inside'||r.kind==='own'?'inside another package':'not on it'):fmtv(v,r)}</em></span>`};
 const body=rows.map(r=>{const d=num(r.cur)-num(r.ref),both=r.ref!=null&&r.cur!=null,pct=both&&r.ref?d/r.ref*100:null,c=C.single?'':d>1e-9?'up':d<-1e-9?'down':'';
  const tip=C.single?`${r.label}: ${fmtv(r.cur,r)}`:`${r.label} — ${refL}: ${r.ref==null?'not on it':fmtv(r.ref,r).replace(/&[^;]+;/g,'')} · ${curL}: ${r.cur==null?'not on it':fmtv(r.cur,r).replace(/&[^;]+;/g,'')}`;
  return `<li><button type="button" class="pk-hbrow" data-dxgo="${esc(r.sec)}" title="${esc(tip)} — click for the packages"><span class="lab"><b>${esc(r.label)}</b>${r.sub?`<small>${esc(r.sub)}</small>`:''}</span>
   <span class="bars">${C.single?'':bar(r.ref,'ref',r.own,r)}${bar(r.cur,'cur',r.own,r)}</span>
   ${C.single?'':`<span class="dv ${r.kind==='missing'&&r.cur==null?'warn':c}">${!both?(r.kind==='inside'?'packed inside':r.kind==='own'?'own package':r.cur!=null?'new':r.kind==='missing'?'no size yet':'not shipped'):Math.abs(d)<1e-9?'same':`${d>0?'+':'−'}${m==='qty'?qn(Math.abs(d)):fmt(Math.abs(d),dd)}${r.unit?' '+esc(r.unit):''}`}${both&&pct!=null&&Math.abs(d)>1e-9?`<small>${sg(pct,0)}%</small>`:''}</span>`}</button></li>`}).join('');
 const none=m==='qty'&&!all.length?`<p class="pk-muted">No product on these two lists carries a quantity that can be compared${I.bare||x.noItems||(I.bareRefs||[]).includes(refL)?' — one of the lists was saved without its item lines':''}.</p>`:'';
 return `<div class="pk-chtools"><div class="pk-chips" role="group" aria-label="What the bars measure">${chips(metricSet,m,'data-chm')}</div>
   ${C.single?'':`<div class="pk-chips" role="group" aria-label="Rows of the chart">${chips(levelSet,m==='qty'?'prod':chartLevel,'data-chl')}</div>`}</div>
  ${C.single?'':`<div class="pk-hleg" aria-label="Legend"><span><i class="ref"></i>${esc(refL)} <small>benchmark</small></span><span><i class="cur"></i>${esc(curL)}</span><span class="note">${m==='qty'?'each product in its own unit — the two bars of a row compare with each other':'biggest difference first · one axis for every row'}</span></div>`}
  ${none}${body?`<ul class="pk-hb${C.single?' single':''}${m==='qty'?' own':''}">${body}</ul>`:''}
  ${all.length>N?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-chall>${chartAll?`Show the ${N} biggest only`:`Show all ${all.length} ${m==='qty'||chartLevel==='prod'&&!C.single?'products':'categories'}`}</button></div>`:''}
  <p class="pk-note">${C.single?'Save earlier shipments to see every bar against the same product on them.':m==='cbm'?'Freight is paid on volume. Quantity tells more goods (300 → 256 pcs) from bigger packing.':m==='qty'?'As typed on the sheets. A product counted in different units is compared by weight instead.':'Click a row to open that category with its packages in Category comparison.'}</p>`}

/* 4 · AI optimiser — where the problem is and what to do about it.
   The difference is split first (more goods is not a packing problem). Then every step that is PROVEN is listed with its
   saving: a size an earlier shipment already managed for the same contents, and small cases that fit into free room of a
   case of the same supplier and goods (worked out by the 3D packing engine). Nothing is estimated. */
function optData(x,I){
 const A=I.actions||[],D=I.diff&&(I.diff.rows||[]).length?I.diff:null,total=num((x.totals||{}).cbm);
 let P=[];if(board()&&board().propose&&!(x.noItems||I.bare)){const key=ins()||x;P=PROP.get(key);if(!P){try{P=board().propose(x,ins())||[]}catch(e){P=[]}PROP.set(key,P)}}
 const steps=[];
 for(const a of A)if(a.proven&&a.save>0)steps.push({id:a.id,kind:a.type==='regroup'?'crates':'bigger',pkg:a.pkg||'',item:a.item,sec:a.cat||'',vendor:a.vendor||'',save:num(a.save),dN:num(a.dN),
   problem:a.type==='regroup'?`${a.nowN} packages here; ${a.refList} shipped the same in ${a.refN}`:a.pkg?`packed ${dimTxt(a.from)} — ${a.refList} ${a.refPkg||''} held the same contents in ${dimTxt(a.to)}`:`${dimTxt(a.from)} here against ${dimTxt(a.to)} on ${a.refList}`,
   fix:a.type==='regroup'?`Pack as ${a.refN} package${a.refN===1?'':'s'}, like ${a.refList}`:`Pack ${a.pkg||'it'} in ${dimTxt(a.to)}`});
 for(const s of P)if(s.type==='combine'&&!s.applied&&s.save>0)steps.push({id:s.id,kind:'combine',pkg:s.pkg,item:s.title,sec:s.sec||'',vendor:s.vendor||'',save:num(s.save),dN:-num(s.pkgs),problem:s.text,fix:`Pack ${s.guests.join(', ')} into ${s.pkg}`});
 for(const s of P)if(s.type==='nest'&&!s.applied&&s.save>0)steps.push({id:s.id,kind:'room',pkg:s.pkg,item:s.title,sec:s.sec||'',vendor:s.vendor||'',save:num(s.save),dN:-num(s.pkgs),problem:s.text,fix:`Pack ${s.guests.join(', ')} inside ${s.pkg}`});
 steps.sort((a,b)=>b.save-a.save);
 const on=steps.filter(s=>!off.has(s.id)),cut=on.reduce((a,s)=>a+s.save,0),dn=on.reduce((a,s)=>a+s.dN,0);
 // where the packing itself is bigger, category by category (the part of the difference that is not more or less goods)
 const cats=D?D.rows.map(r=>({sec:r.sec,pack:(r.parts||[]).reduce((a,p)=>a+(p.ref&&p.cur?num(p.pack):0),0),scope:(r.parts||[]).reduce((a,p)=>a+(p.ref&&p.cur?num(p.amount):num(p.dCbm)),0),dCbm:num(r.dCbm)})):[];
 const proved=new Set(steps.map(s=>String(s.item||'').toUpperCase()));
 const ask=[];if(D)for(const r of D.rows)for(const p of r.parts||[])if(p.ref&&p.cur&&num(p.pack)>=.5&&!proved.has(String(p.label).toUpperCase())&&!steps.some(s=>s.pkg&&(p.cur.packages||[]).some(k=>k.id===s.pkg)))ask.push({sec:r.sec,label:p.label,pack:num(p.pack),why:p.why,ids:(p.cur.packages||[]).slice(0,3).map(k=>k.id)});
 ask.sort((a,b)=>b.pack-a.pack);
 const light=A.filter(a=>a.type==='review');
 const sum=steps.length?`${steps.length} proven step${steps.length===1?'':'s'} · −${n1(steps.reduce((a,s)=>a+s.save,0))} m³ → ${n1(total-steps.reduce((a,s)=>a+s.save,0))} m³`:D?'nothing proven to gain — see where the difference comes from':'needs an earlier shipment to compare with';
 return {A,D,P,steps,on,cut,dn,cats,ask,light,total,sum,flag:steps.length?`<span class="pk-secflag good">−${n1(steps.reduce((a,s)=>a+s.save,0))} m³</span>`:''}}
function optHtml(x,I,O){
 const {D,steps,on,cut,dn,cats,ask,light,total}=O,T=target(),after=total-cut,bare=!!(x.noItems||I.bare),ref=D?D.ref.label:'';
 const KT={bigger:['Packed bigger than before','k-bigger'],crates:['More crates than before','k-bigger'],room:['Free room not used','k-review'],combine:['Half-full packages','k-review']};
 // (a) the diagnosis: what is shipped against how it is packed
 let diag='';
 if(D){const sc=num(D.scope),pk=num(D.packing),pe=num(D.pending),mx=Math.max(Math.abs(sc),Math.abs(pk),Math.abs(pe),1e-9);
  const row=(lab,sub,v,act)=>`<div class="pk-dgrow${act?' act':''}"><span class="lab"><b>${lab}</b><small>${sub}</small></span><span class="pk-div"><i class="${v>0?'plus':'minus'}" style="width:${(Math.abs(v)/mx*50).toFixed(1)}%"></i></span><span class="v ${v>.05?'up':v<-.05?'down':''}">${sg(v)} m³</span></div>`;
  const worst=cats.filter(c=>c.pack>=.3).sort((a,b)=>b.pack-a.pack).slice(0,5),best=cats.filter(c=>c.pack<=-.3).sort((a,b)=>a.pack-b.pack).slice(0,3);
  const shipped=D.rows.map(r=>({sec:r.sec,scope:num(r.scope),why:r.why})).filter(c=>Math.abs(c.scope)>=.5).sort((a,b)=>Math.abs(b.scope)-Math.abs(a.scope)).slice(0,4);
  const lead=Math.abs(num(D.dCbm))<.5?`${esc(x.label)} and ${esc(ref)} ship the same volume.`
   :pk>.5&&pk>=Math.abs(sc)?`The problem is the packing: the same goods take ${n1(pk)} m³ more room than on ${esc(ref)}.`
   :pk>.5?`Most of the difference is what is shipped — but ${n1(pk)} m³ of it is packing: the same goods take more room than on ${esc(ref)}. That part can be acted on.`
   :pk<-.5&&sc>.5?`Not a packing problem: ${esc(x.label)} ships more goods (${sg(sc)} m³). The same goods are in fact packed ${n1(-pk)} m³ tighter than on ${esc(ref)}.`
   :sc<-.5&&pk<=.5?`${esc(x.label)} ships less than ${esc(ref)} (${sg(sc)} m³), and the same goods are packed ${pk<-.5?n1(-pk)+' m³ tighter':'about the same'}.`
   :`The difference to ${esc(ref)} is what is shipped (${sg(sc)} m³); the packing of the same goods is about the same.`;
  diag=`<div class="pk-diag"><div class="pk-diagl"><h3 class="pk-sub">Where the problem is</h3><p class="pk-dglead">${lead}</p>
    <div class="pk-dg">${row('What is shipped','more, fewer or other goods — not a packing matter',sc,false)}${row('How it is packed',D.rowsOnly?'the same components, bigger or smaller':'the same goods in the same amount, bigger or smaller',pk,true)}${Math.abs(pe)>=.05?row('No size on the sheet yet','packages still to be measured',pe,false):''}
     <div class="pk-dgrow tot"><span class="lab"><b>${esc(x.label)} against ${esc(ref)}</b></span><span></span><span class="v ${D.dCbm>.05?'up':D.dCbm<-.05?'down':''}">${sg(D.dCbm)} m³</span></div></div></div>
   <div class="pk-diagr">${shipped.length?`<h3 class="pk-sub">What is shipped — the categories</h3>
    <ul class="pk-keycats pk-diagcats">${shipped.map(c=>`<li><button type="button" data-dxgo="${esc(c.sec)}" title="${esc(c.why||'')} — open ${esc(c.sec)} in Category comparison"><b>${esc(c.sec)}</b><span class="pk-div"><i class="${c.scope>0?'plus':'minus'}" style="width:${(Math.abs(c.scope)/Math.abs(shipped[0].scope)*50).toFixed(1)}%"></i></span><em class="${c.scope>0?'up':'down'}">${sg(c.scope)} m³</em></button></li>`).join('')}</ul>`:''}
    <h3 class="pk-sub">${worst.length?'Packed bigger — the categories':'Packing, category by category'}</h3>
    ${worst.length?`<ul class="pk-keycats">${worst.map(c=>`<li><button type="button" data-dxgo="${esc(c.sec)}" title="Open ${esc(c.sec)} in Category comparison"><b>${esc(c.sec)}</b><span class="pk-div"><i class="plus" style="width:${(c.pack/worst[0].pack*50).toFixed(1)}%"></i></span><em class="up">${sg(c.pack)} m³</em></button></li>`).join('')}</ul>`:`<p class="pk-muted">No category is packed bigger than on ${esc(ref)}.</p>`}
    ${best.length?`<p class="pk-note">Packed tighter than ${esc(ref)}: ${best.map(c=>`${esc(c.sec)} (${sg(c.pack)} m³)`).join(', ')}.</p>`:''}</div></div>`}
 // (b) the steps
 const scale=Math.max(total,T||0)*1.04||1;
 const bar=(v,cls)=>`<div class="pk-mbar"><i class="${cls||''}" style="width:${Math.max(0,Math.min(100,v/scale*100)).toFixed(2)}%"></i>${T?`<span class="tl" style="left:${(T/scale*100).toFixed(2)}%" title="Target ${n0(T)} m³"></span>`:''}</div>`;
 const TOP=4,list=showAll?steps:steps.slice(0,TOP);
 const stepRow=(s,i)=>`<li class="pk-optstep ${off.has(s.id)?'off':''}"><input type="checkbox" data-opt="${esc(s.id)}" ${off.has(s.id)?'':'checked'} aria-label="Count step ${i+1}"><span class="no">${i+1}</span>
   <div class="what"><div class="meta"><span class="pk-tag ${KT[s.kind][1]}">${KT[s.kind][0]}</span>${s.pkg?`<button type="button" class="pk-dxid" data-pack3d="${esc(s.pkg)}" title="Show ${esc(s.pkg)} in 3D packing">${esc(s.pkg)}</button>`:''}<b>${esc(s.item)}</b>${s.vendor?`<small><span class="pk-dot" style="--c:${vcol(s.vendor)}"></span>${esc(s.vendor)}</small>`:''}</div>
    <p><span class="pb">Problem</span>${esc(s.problem)}</p><p><span class="fx">Fix</span><b>${esc(s.fix)}</b>${s.kind==='combine'?` <button type="button" class="pk-link" data-gotab="combine" title="Every step with its numbers, how it loads into containers, and the AI check">See it in Combine</button>`:''}</p></div>
   <div class="save">−${n1(s.save)} m³${s.dN?`<small>${sg(s.dN,0)} pkg</small>`:''}${rate()?`<small>${rm(s.save)}</small>`:''}</div></li>`;
 let verdict='';
 if(T){const gap=after-T;verdict=gap<=0?`<div class="pk-verdict good"><b>Target ${n0(T)} m³ is reachable</b> with the ticked steps (${n1(after)} m³).</div>`
   :`<div class="pk-verdict gap"><b>Still ${n0(gap)} m³ above the target of ${n0(T)} m³</b> after the ticked steps (${n1(after)} m³). Nothing else is proven: the rest can only come from moving items to a later shipment (Plan shipment).</div>`}
 const result=`<div class="pk-optres"><div class="pk-meter">
    <div class="pk-mrow"><span class="lab">${esc(x.label)} as uploaded<small>${n0(x.totals.packages)} packages</small></span>${bar(total,'b')}<span class="v">${n1(total)} m³</span></div>
    <div class="pk-mrow"><span class="lab">After the ticked steps<small>${on.length} of ${steps.length} · −${n1(cut)} m³${dn?` · ${sg(dn,0)} pkg`:''}${rate()?' · '+rm(cut):''}</small></span>${bar(after,'a')}<span class="v ${cut>0?'down':''}">${n1(after)} m³</span></div></div>
   <div class="pk-tools"><label class="pk-field">Target<span class="pk-unit"><input id="pkTarget" type="number" min="0" step="10" inputmode="decimal" value="${T||''}" placeholder="e.g. 900"><span>m³</span></span></label>
    <label class="pk-field">Freight rate<span class="pk-unit"><input id="pkRate" type="number" min="0" step="1" inputmode="decimal" value="${rate()||''}" placeholder="optional"><span>RM/m³</span></span></label></div></div>`;
 const stepsBlock=steps.length?`<h3 class="pk-sub pk-opth"><span>What to change — ${steps.length} proven step${steps.length===1?'':'s'}</span><span>−${n1(steps.reduce((a,s)=>a+s.save,0))} m³ possible</span></h3>
   <ol class="pk-optlist">${list.map(stepRow).join('')}</ol>
   ${steps.length>TOP?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-more>${showAll?`Show the ${TOP} biggest only`:`Show all ${steps.length} steps (${steps.length-TOP} smaller, −${n1(steps.slice(TOP).reduce((a,s)=>a+s.save,0))} m³)`}</button></div>`:''}
   ${result}${verdict}
   <div class="pk-keybtns"><button type="button" class="pk-btn pk-primary" data-optapply title="Opens 3D packing and applies every proven step there — each one can be undone">Apply the steps in 3D packing</button><button type="button" class="pk-btn" data-csv="suppliers">Repack requests by supplier</button><button type="button" class="pk-btn" data-csv="actions">Export the steps</button></div>`
  :`<div class="pk-verdict ${bare?'gap':'good'}"><b>${bare?'Nothing can be proven on '+esc(x.label)+'.':D?'No proven step to gain.':'Nothing to compare with yet.'}</b> ${bare?`${esc(x.label)} was saved without its item lines — upload the Excel file again.`:D?`No earlier shipment packed the same contents smaller, and no case of ${esc(x.label)} has free room for goods of the same kind and supplier.`:'Save earlier shipments first: the proven steps come from them.'}</div>${result}`;
 // (c) what needs a decision: no figure is claimed here
 const more=[
  ask.length?`<div class="pk-optnote"><h4>Packed bigger than on ${esc(ref)} — but no proof it can be smaller</h4><p>The same goods in the same amount take more room, yet the contents are not identical to an earlier package, so no saving is claimed. Worth asking the supplier why.</p>
    <ul>${ask.slice(0,5).map(a=>`<li><button type="button" class="pk-keymore" data-dxgo="${esc(a.sec)}">${esc(a.label)}</button> <em class="up">${sg(a.pack)} m³</em> <span>${esc(a.why||'')}</span>${a.ids.length?` <small>${a.ids.map(esc).join(', ')}</small>`:''}</li>`).join('')}${ask.length>5?`<li class="rest">and ${ask.length-5} smaller ones — see Category comparison.</li>`:''}</ul></div>`:'',
  light.length?`<div class="pk-optnote"><h4>Big and light — ${light.length} package${light.length===1?'':'s'}, ${n0(light.reduce((a,l)=>a+num(l.cbm),0))} m³ under ${AIR} kg per m³</h4><p>Listed for information: nothing earlier proves a smaller size, so no saving is claimed.</p>
    <ul>${(showLight?light:light.slice(0,3)).map(a=>`<li><b>${esc(a.item)}</b> <span>${esc(a.what)}</span> <small>${esc(a.why)}</small></li>`).join('')}</ul>${light.length>3?`<button type="button" class="pk-keymore" data-light>${showLight?'Show the 3 biggest only':`Show all ${light.length}`}</button>`:''}</div>`:''].join('');
 return `<p class="pk-foldp">The difference split into <b>what is shipped</b> and <b>how it is packed</b>, then only steps that can be proved. Nothing is estimated.</p>
  ${diag}${stepsBlock}${more?`<details class="pk-optmore2"><summary>More findings, no saving claimed${ask.length?` · ${ask.length} packed bigger without proof`:''}${light.length?` · ${light.length} big and light`:''}</summary><div class="pk-optmore">${more}</div></details>`:''}`}

/* ───────── for management ─────────
   The question a manager asks — "why is this shipment bigger than the last one?" — answered in three numbers:
   the components both lists share (like for like), the scope only one list has, and the proven repacks. */
const dimTxt=v=>!v?'':/m³/.test(v)?String(v):String(v).split(', ').map(t=>t.replace(/^(.+?)(?: ×(\d+))?$/,(m,a,n)=>a+' m'+(n?` (${n} pkg)`:''))).join(', ');
function bossFacts(x,I){
 const S=I&&I.summary;if(!S||!S.refTotals)return null;
 const L=S.likeForLike||{},now=num(S.now.cbm),ref=num(S.refTotals.cbm),d=now-ref;
 const scope=num(S.added.cbm)-num(S.removed.cbm)+num((S.amount||{}).cbm),pend=-num((S.pending||{}).cbm),pct=ref?d/ref*100:0;
 const scopeLed=Math.abs(scope)>=Math.abs(num(L.diff));
 const proven=((I.actions||[]).filter(a=>a.proven&&a.save>0)).slice().sort((a,b)=>b.save-a.save);
 // without item lines on one of the lists the amounts are not known: say "the same components", not "the same amount"
 const same=I.diff&&I.diff.rowsOnly?'the same components':'the same goods in the same amount';
 return {S,L,now,ref,d,pct,scope,pend,scopeLed,proven,same,cur:x.label}}
function bossLead(F){
 const {L,scopeLed,same}=F,p=num(L.pct);
 if(Math.abs(F.d)<.5&&Math.abs(num(L.diff))<.5)return 'the same volume, and the same goods are packed the same';
 if(scopeLed)return p<=-1?`the difference is what is shipped, not the packing: ${same} take ${n1(-p)}% less room`:p>=1?`mostly what is shipped; ${same} also take ${n1(p)}% more room`:'the difference is what is shipped: the same goods are packed about the same';
 return num(L.diff)>0?`mostly packing: ${same} take ${n1(p)}% more room`:`mostly packing: ${same} take ${n1(-p)}% less room`}
function bossPoints(F,brief){
 const {S,L,same}=F,R=S.repack||{},A=S.added||{},Rm=S.removed||{},p=num(L.pct),Same=same[0].toUpperCase()+same.slice(1);
 const items=(t,n=3)=>(t||[]).slice(0,n).map(i=>`${i.item} ${n1(i.cbm)} m³`).join(', ');
 const out=[];
 out.push({k:'Packing',c:p>=1?'k-bigger':'k-proven',t:`${Same}: ${n1(L.now)} m³ here, ${n1(L.ref)} m³ on ${S.ref} — ${p<=-1?`${n1(-p)}% less room. The packing is not worse.`:p>=1?`${n1(p)}% more room. These are the ones to repack.`:'about the same.'}`});
 const newSup=(S.onlyNow||[]).filter(v=>v.scope>=Math.max(1,v.cbm*.5));
 if(num(A.cbm)>=.05)out.push({k:'New scope',c:'k-added',t:`${sg(A.cbm)} m³: ${n0(A.items)} component${A.items===1?'':'s'} (${n0(A.n)} package${A.n===1?'':'s'}) that ${S.ref} did not have.${newSup.length?` ${newSup.map(v=>`${v.vendor} ${n1(v.scope)} m³`).join(' and ')} — ${newSup.length===1?'a supplier':'suppliers'} not on ${S.ref}.`:''}${A.top&&A.top.length?` Biggest: ${items(A.top)}.`:''}`});
 if(num(Rm.cbm)>=.05)out.push({k:'Not shipped',c:'k-removed',t:`−${n1(Rm.cbm)} m³: ${n0(Rm.items)} component${Rm.items===1?'':'s'} on ${S.ref} that ${Rm.items===1?'is':'are'} not on ${F.cur}.${Rm.top&&Rm.top.length?` Biggest: ${items(Rm.top,2)}.`:''}`});
 const Am=S.amount||{};
 if(Math.abs(num(Am.cbm))>=.05)out.push({k:num(Am.cbm)>0?'More shipped':'Less shipped',c:num(Am.cbm)>0?'k-added':'k-removed',t:`${sg(Am.cbm)} m³: the same goods in a different amount (${n0(Am.items)} component${Am.items===1?'':'s'}) — not a packing matter.${Am.top&&Am.top.length?` Biggest: ${Am.top.slice(0,3).map(i=>`${i.item} ${sg(i.cbm)} m³${i.how?` (${i.how})`:''}`).join(', ')}.`:''}`});
 const W=S.pending||{};
 if(num(W.cbm)>=.05)out.push({k:'No size yet',c:'k-review',t:`${(W.ids||[]).join(', ')} ${(W.ids||[]).length===1?'is':'are'} on this sheet without weight and size — ${n1(W.cbm)} m³ on ${S.ref}, not counted here yet.${W.expected?` Expect about ${n0(W.expected)} m³ once measured.`:''}`});
 const movedNow=(S.onlyNow||[]).filter(v=>v.common>=Math.max(1,v.cbm*.5)),movedRef=(S.onlyRef||[]).filter(v=>v.common>=Math.max(1,v.cbm*.5));
 if(movedNow.length||movedRef.length)out.push({k:'Suppliers',c:'k-ref',t:[movedNow.length?`${movedNow.map(v=>`${v.vendor} (${n1(v.cbm)} m³)`).join(' and ')} pack${movedNow.length===1?'s':''} components that ${S.ref} had from another supplier.`:'',movedRef.length?`${movedRef.map(v=>v.vendor).join(' and ')} ${movedRef.length===1?'is':'are'} only on ${S.ref}, but ${movedRef.length===1?'its':'their'} components are here, from other suppliers.`:'','A change of supplier, not extra volume.'].filter(Boolean).join(' ')});
 out.push({k:'Repack',c:'k-plan',t:R.steps?`${R.steps} step${R.steps===1?'':'s'} already achieved on an earlier shipment take off ${n1(R.cbm)} m³ → ${n1(R.after)} m³.${(R.byVendor||[]).length?` ${R.byVendor.slice(0,4).map(v=>`${v.vendor==='—'?'no pick-up point':v.vendor} −${n1(v.save)}`).join(', ')} m³.`:''} New scope has no earlier size, so it is never counted.`:`No component is packed bigger than an earlier shipment already managed.`});
 if(!brief)return out;
 // the key card: the same facts, shortest form, biggest first — what is shipped and how it is packed, then what is open
 const A2=S.amount||{},W2=S.pending||{},it=(t,n=2)=>(t||[]).slice(0,n).map(i=>`${i.item} ${n1(Math.abs(i.cbm))} m³`).join(', ');
 const B=[];
 if(num(A.cbm)>=.05)B.push({k:'New scope',c:'k-added',v:num(A.cbm),t:`${sg(A.cbm)} m³ — ${n0(A.items)} component${A.items===1?'':'s'} that ${S.ref} did not have${A.top&&A.top.length?`. Biggest: ${it(A.top)}`:''}.`});
 if(num(Rm.cbm)>=.05)B.push({k:'Not shipped',c:'k-removed',v:num(Rm.cbm),t:`−${n1(Rm.cbm)} m³ — ${n0(Rm.items)} component${Rm.items===1?'':'s'} of ${S.ref} not on ${F.cur}${Rm.top&&Rm.top.length?`. Biggest: ${it(Rm.top)}`:''}.`});
 if(Math.abs(num(A2.cbm))>=.05)B.push({k:num(A2.cbm)>0?'More shipped':'Less shipped',c:num(A2.cbm)>0?'k-added':'k-removed',v:Math.abs(num(A2.cbm)),t:`${sg(A2.cbm)} m³ — ${num(A2.cbm)>0?'more':'less'} of the same goods (${n0(A2.items)} component${A2.items===1?'':'s'}); not a packing matter${A2.top&&A2.top.length?`. Biggest: ${A2.top.slice(0,2).map(i=>`${i.item} ${sg(i.cbm)} m³${i.how?` (${i.how})`:''}`).join(', ')}`:''}.`});
 B.push({k:'Packing',c:p>=1?'k-bigger':'k-proven',v:Math.abs(num(L.diff)),t:`${sg(L.diff)} m³ — ${same} take ${n1(L.now)} m³ here and ${n1(L.ref)} m³ on ${S.ref}: ${p<=-1?`${n1(-p)}% less room, the packing is not worse`:p>=1?`${n1(p)}% more room, these are the ones to repack`:'about the same'}.`});
 B.sort((a,b)=>b.v-a.v);
 if(num(W2.cbm)>=.05||(W2.ids||[]).length)B.push({k:'No size yet',c:'k-review',t:`${(W2.ids||[]).join(', ')} ${(W2.ids||[]).length===1?'has':'have'} no weight and size on this sheet${num(W2.cbm)>=.05?` — ${n1(W2.cbm)} m³ on ${S.ref}, not counted here yet`:''}.`});
 return B}

function bossReport(x,I){
 const F=bossFacts(x,I);if(!F)return '';
 const {S,L,now,ref,d,pct}=F,R=S.repack||{},A=S.added||{},Rm=S.removed||{};
 const after=num(R.after||now),max=Math.max(now,ref,ref+num(A.cbm))*1.03||1;
 let run=ref;const W=(a,b)=>`left:${(Math.min(a,b)/max*100).toFixed(2)}%;width:${Math.max(.4,Math.abs(b-a)/max*100).toFixed(2)}%`;
 const row=(lab,sub,a,b,cls,v)=>`<tr><td>${esc(lab)}<small>${esc(sub)}</small></td><td class="bar"><div><i class="${cls}" style="${W(a,b)}"></i></div></td><td class="r ${cls==='plus'?'up':cls==='minus'||cls==='after'?'down':''}">${v}</td></tr>`;
 const st=(lab,sub,v)=>{const a=run;run+=v;if(Math.abs(v)<.05)return '';return row(lab,sub,a,run,v>0?'plus':'minus',sg(v)+' m³')};
 const V=(I.bridge&&I.bridge.vendors)||[];
 const groups={};for(const a of F.proven){(groups[a.vendor||'—']=groups[a.vendor||'—']||[]).push(a)}
 const review=(I.actions||[]).filter(a=>a.type==='review').slice(0,12);
 const P=bossPoints(F);
 const css=`*{box-sizing:border-box}body{margin:0;background:#eef0f3;font:13px/1.5 Inter,'Segoe UI',system-ui,Arial,sans-serif;color:#0b1320;-webkit-print-color-adjust:exact;print-color-adjust:exact}
 .bar-top{position:sticky;top:0;display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 18px;background:#0b1320;color:#fff;font-size:13px;z-index:2}
 .bar-top button{font:600 13px/1 inherit;padding:9px 16px;border-radius:9px;border:0;background:#2ee6c5;color:#03231d;cursor:pointer}
 .page{width:210mm;min-height:297mm;margin:18px auto;background:#fff;padding:16mm 15mm;box-shadow:0 10px 40px -20px rgba(0,0,0,.35)}
 h1{font-size:22px;letter-spacing:-.02em;margin:2px 0 4px}h2{font-size:14.5px;margin:20px 0 8px;letter-spacing:-.01em}.eyebrow{font:600 10px/1.2 Consolas,monospace;letter-spacing:.14em;text-transform:uppercase;color:#1c4fb8}
 .meta{color:#5d6878;font-size:12px}.lead{font-size:14.5px;line-height:1.55;margin:12px 0 4px;padding:12px 14px;border-left:3px solid #1c4fb8;background:#f4f7f8;border-radius:0 8px 8px 0}
 table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:6px 8px;border:1px solid #9aabb6;vertical-align:top}th{font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;color:#5d6878;font-weight:600}
 td small{display:block;color:#5d6878;font-size:10.5px}.r{text-align:right;white-space:nowrap}.up{color:#c2410c}.down{color:#0f7a4c}
 .kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:0;border:1px solid #e3e6eb;border-radius:10px;overflow:hidden;margin-top:12px}.kpis div{padding:10px 12px;border-right:1px solid #e3e6eb}.kpis div:last-child{border:0}.kpis b{display:block;font-size:18px}.kpis span{font-size:10.5px;color:#5d6878;text-transform:uppercase;letter-spacing:.06em}
 td.bar{width:46%}td.bar div{position:relative;height:14px;background:#f1f3f6;border-radius:4px}td.bar i{position:absolute;top:2px;bottom:2px;border-radius:3px}
 i.total{background:#7d8a9c}i.cur{background:#1c4fb8}i.plus{background:#e2522c}i.minus{background:#10935a}i.after{background:repeating-linear-gradient(135deg,#10935a 0 5px,#5fc69a 5px 9px)}
 ol{margin:6px 0 0;padding-left:18px}ol li{margin:0 0 8px}ol b{display:inline-block;min-width:92px}.vend{margin:16px 0 4px;font-weight:650;break-after:avoid}
 table.reps{table-layout:fixed}table.reps td{font-size:12px}table.reps td.c{overflow-wrap:anywhere}.more td{color:#5d6878;font-style:italic}.sup{font-size:10.5px;color:#5d6878}.note{color:#5d6878;font-size:11px;margin-top:16px;border-top:1px solid #e3e6eb;padding-top:8px}
 tr,li{break-inside:avoid}h2{break-after:avoid}
 @media print{body{background:#fff}.bar-top{display:none}.page{margin:0;width:auto;min-height:0;box-shadow:none;padding:0}@page{size:A4;margin:14mm 12mm}}
 /* 1C87: printed in black and white — the bars in greys and hatching, no coloured fills or lettering */
 @media print{.lead{background:none!important;border-left-color:#0b1320!important}td.bar div{background:#f3f3f3!important}i.total{background:#9a9a9a!important}i.cur{background:#3a3a3a!important}i.plus{background:repeating-linear-gradient(45deg,#3a3a3a 0 2px,#fff 2px 5px)!important;outline:1px solid #3a3a3a}i.minus{background:#c8c8c8!important}i.after{background:repeating-linear-gradient(135deg,#6a6a6a 0 4px,#d0d0d0 4px 8px)!important}.up,.down{color:#0b1320!important}}`;
 const why=v=>{const o=(v.only==='now'?S.onlyNow:S.onlyRef)||[],f=o.find(z=>z.vendor===v.vendor);if(!f)return '';return f.scope>=f.cbm*.5?(v.only==='now'?' · new scope':' · not shipped this time'):(v.only==='now'?` · components ${esc(S.ref)} had from another supplier`:' · its components are on '+esc(x.label)+' from other suppliers')};
 const vrows=V.map(v=>`<tr><td><b>${esc(v.vendor)}</b>${v.only?`<small>${v.only==='now'?'only on '+esc(x.label):'only on '+esc(S.ref)}${why(v)}</small>`:''}</td><td class="r">${v.ref.n?`${n1(v.ref.cbm)} m³<small>${v.ref.n} pkg</small>`:'—'}</td><td class="r">${v.now.n?`${n1(v.now.cbm)} m³<small>${v.now.n} pkg</small>`:'—'}</td><td class="r ${v.dCbm>0?'up':'down'}">${sg(v.dCbm)} m³</td></tr>`).join('');
 const MAXR=8;
 const reps=Object.entries(groups).sort((a,b)=>b[1].reduce((s,x)=>s+x.save,0)-a[1].reduce((s,x)=>s+x.save,0)).map(([v,list])=>{const rest=list.slice(MAXR);return `<div class="vend">${esc(v==='—'?'No pick-up point on the sheet':v)} — ${list.length} step${list.length===1?'':'s'}, −${n1(list.reduce((s,a)=>s+a.save,0))} m³</div>
  <table class="reps"><colgroup><col style="width:14%"><col style="width:33%"><col style="width:21%"><col style="width:21%"><col style="width:11%"></colgroup><thead><tr><th>Package</th><th>Component</th><th>Now</th><th>Achieved before</th><th class="r">Saves</th></tr></thead><tbody>${list.slice(0,MAXR).map(a=>`<tr><td>${esc(a.pkg||(a.nowN?a.nowN+' pkg':'—'))}</td><td class="c">${esc(a.item)}</td><td>${esc(dimTxt(a.from))}${a.pkgCbm?`<small>${n1(a.pkgCbm)} m³</small>`:''}</td><td>${esc(dimTxt(a.to))}<small>${esc([a.refList,a.refPkg].filter(Boolean).join(' · '))}</small></td><td class="r down">−${n1(a.save)} m³</td></tr>`).join('')}
  ${rest.length?`<tr class="more"><td colspan="4">${rest.length} smaller step${rest.length===1?'':'s'} — listed in the supplier sheet (Repack requests by supplier)</td><td class="r down">−${n1(rest.reduce((s,a)=>s+a.save,0))} m³</td></tr>`:''}</tbody></table>`}).join('');
 const today=new Date().toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'});
 return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(x.label)} — packing volume for management</title><style>${css}</style></head><body>
 <div class="bar-top"><span>${esc(x.label)} · report for management</span><button type="button" onclick="window.print()">Print / save as PDF</button></div>
 <main class="page"><div class="bm-brand" style="display:flex;align-items:center;gap:5mm;margin:0 0 4mm;padding-bottom:2.5mm;border-bottom:.4mm solid #1d4e89"><img data-bm-own-logo src="${window.BM_LOGO||location.origin+'/boilermech_energy_logo.png'}" alt="BoilerMech Energy" style="height:13mm;width:auto;display:block"><b style="font:700 9pt/1.2 Arial,sans-serif;letter-spacing:.12em;color:#0f2a4a">BOILERMECH · PACKING LIST VOLUME</b></div><div class="eyebrow">Packing list volume · for management</div>
 <h1>${esc(x.label)}: ${n1(now)} m³ against ${n1(ref)} m³ on ${esc(S.ref)}</h1>
 <div class="meta">${esc([x.info&&x.info.endUser,(I.model||'')&&('Boiler model '+I.model),S.sameModel?'same model as '+S.ref:'',x.info&&x.info.date&&('dated '+x.info.date),'prepared '+today].filter(Boolean).join(' · '))}</div>
 <div class="kpis"><div><span>Volume</span><b>${n1(now)} m³</b><small class="${d>0?'up':'down'}">${sg(d)} m³ (${sg(pct,0)}%)</small></div><div><span>Packages</span><b>${n0(S.now.packages)}</b><small>${sg(num(S.now.packages)-num(S.refTotals.packages),0)} vs ${esc(S.ref)}</small></div><div><span>Weight</span><b>${t1(S.now.kg)} t</b><small>${sg((num(S.now.kg)-num(S.refTotals.kg))/1000,1)} t</small></div><div><span>After proven repacks</span><b class="down">${n1(after)} m³</b><small>−${n1(R.cbm||0)} m³ · ${R.steps||0} steps</small></div></div>
 <p class="lead">${F.same[0].toUpperCase()+F.same.slice(1)} take <b>${n1(L.now)} m³</b> here and <b>${n1(L.ref)} m³</b> on ${esc(S.ref)} (${sg(L.pct,1)}%). ${F.scopeLed?`So the difference comes mainly from <b>what is shipped</b> (${sg(F.scope)} m³), not from how it is packed (${sg(L.diff)} m³).`:`So most of the difference is <b>how the same goods were packed</b> (${sg(L.diff)} m³); what is shipped adds ${sg(F.scope)} m³.`}${Math.abs(F.pend)>=.05?` ${esc(((S.pending||{}).ids||[]).join(', '))} ${((S.pending||{}).ids||[]).length===1?'is':'are'} not measured yet (${sg(F.pend)} m³).`:''}</p>
 <h2>Where the ${sg(d)} m³ comes from</h2>
 <table><tbody>${row(S.ref,n0(S.refTotals.packages)+' packages · benchmark',0,ref,'total',n1(ref)+' m³')}${st('New scope on '+esc(x.label),`${n0(A.items)} components · ${n0(A.n)} packages`,num(A.cbm))}${st('Not shipped this time',`${n0(Rm.items)} components · ${n0(Rm.n)} packages`,-num(Rm.cbm))}${st('More or less of the same goods',`${n0((S.amount||{}).items)} components · counted or weighed`,num((S.amount||{}).cbm))}${st('No size on the sheet yet',((S.pending||{}).ids||[]).join(', '),-num((S.pending||{}).cbm))}${st(F.same==='the same components'?'Same components, packed differently':'Same goods, same amount, packed differently',`${n1(L.now)} vs ${n1(L.ref)} m³`,num(L.diff))}${row(x.label,n0(S.now.packages)+' packages',0,now,'cur',n1(now)+' m³')}${R.steps?row('After the proven repacks',`${R.steps} steps · −${n1(R.cbm)} m³`,0,after,'after',n1(after)+' m³'):''}</tbody></table>
 <h2>In short</h2><ol>${P.map(p=>`<li><b>${esc(p.k)}</b> ${esc(p.t)}</li>`).join('')}</ol>
 ${vrows?`<h2>By supplier (pick-up point)</h2><table><thead><tr><th>Supplier</th><th class="r">${esc(S.ref)}</th><th class="r">${esc(x.label)}</th><th class="r">Difference</th></tr></thead><tbody>${vrows}</tbody></table>`:''}
 ${reps?`<h2>Repack requests — each one already achieved on an earlier shipment</h2>${reps}`:''}
 ${review.length?`<h2>Big, light packages — listed, no saving claimed</h2><table><thead><tr><th>Package</th><th>Component</th><th>Packed by</th><th>Size</th><th class="r">Volume</th></tr></thead><tbody>${review.map(a=>`<tr><td>${esc(a.pkg||'')}</td><td>${esc(a.item)}</td><td>${esc(a.vendor||'—')}</td><td>${esc(dimTxt(a.from))}</td><td class="r">${n1(a.cbm)} m³</td></tr>`).join('')}</tbody></table>`:''}
 <p class="note">How to read this: both packing lists are read package by package; each component is matched with the same component on ${esc(S.ref)}. “Achieved before” means an earlier shipment packed the same contents, at the same weight or more, in that smaller size — new parts have no earlier size, so they are never counted as a saving. Figures in m³ are the sums of the package rows on the sheets.</p>
 </main></body></html>`}
function openReport(){
 const x=cur(),html=bossReport(x,ins());if(!html)return toast('Choose a benchmark list first');
 const w=window.open('','_blank');
 if(w&&w.document){w.document.open();w.document.write(html);w.document.close();try{w.focus()}catch(e){}return}
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([html],{type:'text/html'}));a.download=`${x.label} - for management.html`.replace(/[^\w.() -]+/g,'_');document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},800);
 toast('The report was downloaded — open it and print or save as PDF')}


/* ───────── AI difference check ─────────
   "How did 860 m³ become 1,160 m³?" — answered category by category, in the order of the packing list sheet
   (steam drum, water drum, 2" tubes, 3" tubes …). A category opens to its components: which packages, at which
   size, on both lists. Package numbers open the package in the 3D page. */
const DXK={new:['New','k-added'],gone:['Not shipped','k-removed'],scope:['Scope','k-ref'],packing:['Packing','k-ref'],same:['Same','k-ref'],missing:['No size yet','k-review'],
 more:['More packages','k-bigger'],fewer:['Fewer packages','k-smaller'],bigger:['Packed bigger','k-bigger'],smaller:['Packed smaller','k-smaller'],
 moreOf:['More of it shipped','k-added'],lessOf:['Less of it shipped','k-removed'],inside:['Packed inside another package','k-smaller'],own:['A package of its own','k-bigger']};
const dxTag=(k,d)=>{const m=DXK[k]||DXK.same,c=k==='scope'?(d>0?'k-added':'k-removed'):k==='packing'?(d>0?'k-bigger':'k-smaller'):m[1];return `<span class="pk-tag ${c}">${m[0]}</span>`};
const dxMoved=r=>r.kind!=='same';
const DXF={changed:dxMoved,all:()=>true,scope:r=>['new','gone','scope'].includes(r.kind),packing:r=>r.kind==='packing'};
// quantities: whole numbers as they are, others with up to two decimals; units in lower case
const qn=v=>{const x=num(v);return Math.abs(x-Math.round(x))<1e-6?n0(x):fmt(x,x<10?2:1)};
const uomTxt=u=>String(u||'').toLowerCase();
/* the quantity of a component on both lists ("300 → 256 pcs, −44"), and — on a click — the item lines that differ */
function dxQty(p,key){
 const q=p.qty,L=p.lines||[],open=dxMore.has(key);
 if(!q&&!L.length)return '<span class="pk-muted">—</span>';
 const both=q&&q.ref!=null&&q.cur!=null,d=both?num(q.cur)-num(q.ref):0;
 const head=!q?'':both?`<b class="${d>1e-6?'up':d<-1e-6?'down':''}">${qn(q.ref)} → ${qn(q.cur)}</b> <span>${esc(uomTxt(q.uom))}</span>${Math.abs(d)>1e-6?`<small class="${d>0?'up':'down'}">${d>0?'+':'−'}${qn(Math.abs(d))} ${esc(uomTxt(q.uom))} (${sg(num(q.ref)?d/num(q.ref)*100:0,0)}%)</small>`:'<small>same quantity</small>'}`
   :`<b>${qn(q.cur!=null?q.cur:q.ref)}</b> <span>${esc(uomTxt(q.uom))}</span><small>${q.cur!=null?'only on '+esc((cur()||{}).label||''):'only on '+esc((((ins()||{}).diff||{}).ref||{}).label||'the benchmark')}</small>`;
 const one=v=>v==null?'—':qn(v);
 return `<div class="pk-dxqty">${head}${L.length?`<button type="button" class="pk-dxmore" data-dxmore="${esc(key)}" aria-expanded="${open}">${open?'Hide the item lines':`${L.length+num(p.moreLines)} item line${L.length+num(p.moreLines)===1?'':'s'} differ`}</button>`:''}
  ${open&&L.length?`<ul class="pk-dxlines">${L.map(l=>`<li><span>${esc(l.item)}</span><em class="${l.d>0?'up':l.d<0?'down':''}">${one(l.ref)} → ${one(l.cur)} ${esc(uomTxt(l.uom))}</em></li>`).join('')}${p.moreLines?`<li class="rest">and ${p.moreLines} more</li>`:''}</ul>`:''}</div>`}
function dxSide(sd,link,key){
 if(!sd)return '<span class="pk-muted">—</span>';
 const P=sd.packages||[],all=dxMore.has(key),hid=Math.max(0,P.length-6),lost=num(sd.more);
 return `<b>${n2(sd.cbm)} m³</b><small>${n0(sd.n)} pkg · ${t1(sd.kg)} t</small>${(sd.units||[]).length?`<small class="pk-dxq">${sd.units.slice(0,2).map(u=>`${qn(u.qty)} ${esc(uomTxt(u.uom))}`).join(' · ')}</small>`:''}
  <ul class="pk-dxp">${(all?P:P.slice(0,6)).map(p=>`<li>${link?`<button type="button" class="pk-dxid" data-pack3d="${esc(p.id)}" title="Show ${esc(p.id)} in 3D">${esc(p.id)}</button>`:`<i>${esc(p.id)}</i>`}${p.n>1?` ×${p.n}`:''}<span>${esc(p.dims)} m</span><em>${n2(p.cbm)} m³</em></li>`).join('')}
   ${hid?`<li><button type="button" class="pk-dxmore" data-dxmore="${esc(key)}" aria-expanded="${all}">${all?'Show fewer':`+${hid} more`}</button></li>`:''}${lost&&(all||!hid)?`<li class="rest">and ${lost} more packages</li>`:''}</ul>`}
function sectionsOnlyHtml(x){
 const S=x.sections||[];if(!S.length)return '';
 const tot=num((x.totals||{}).cbm)||1,mx=Math.max(1,...S.map(c=>c.cbm));
 return `<p class="pk-foldp">In the order of the packing list sheet. Save earlier shipments to have every category compared with them.</p>
  <div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Category</th><th class="r">Packages</th><th class="r">Weight</th><th class="r">Volume</th><th class="r">Share</th><th class="pk-barcol"></th></tr></thead><tbody>
  ${S.map(c=>`<tr><td><b>${esc(c.sec)}</b>${c.raw&&c.raw.toUpperCase()!==c.sec?`<small>${esc(c.raw)}</small>`:''}</td><td class="r">${n0(c.packages)}</td><td class="r">${t1(c.kg)} t</td><td class="r"><b>${n1(c.cbm)} m³</b></td><td class="r">${n1(c.cbm/tot*100)}%</td>
   <td class="pk-barcol"><div class="pk-mbar"><i class="a" style="width:${(c.cbm/mx*100).toFixed(1)}%"></i></div></td></tr>`).join('')}</tbody></table></div>`}

function aiDiffHtml(x,I){
 const D=I&&I.diff;if(!D||!(D.rows||[]).length)return '';
 const ref=D.ref.label;
 // V1C·15: narrow the list to what grew (+) or shrank (−), above a size, biggest first if wanted
 const base=D.rows.filter(DXF[dxFilter]||DXF.changed),DIR={any:()=>true,up:r=>r.dCbm>.05,down:r=>r.dCbm<-.05};
 let rows=base.filter(DIR[dxDir]||DIR.any).filter(r=>Math.abs(r.dCbm)>=dxMin);if(dxSort==='size')rows=rows.slice().sort((a,b)=>Math.abs(b.dCbm)-Math.abs(a.dCbm));
 const cnt=k=>D.rows.filter(DXF[k]).length,dcnt=k=>base.filter(DIR[k]).filter(r=>Math.abs(r.dCbm)>=dxMin).length;
 const sumUp=rows.filter(r=>r.dCbm>0).reduce((a,r)=>a+r.dCbm,0),sumDn=rows.filter(r=>r.dCbm<0).reduce((a,r)=>a+r.dCbm,0);
 const mx=Math.max(1,...D.rows.map(r=>Math.abs(r.dCbm))),miss=D.missing||[];
 const cls=v=>v>.05?'up':v<-.05?'down':'';
 // V1C·9: the categories that differ most are broken down by themselves (component by component), once per pair of lists
 const big=D.rows.filter(r=>(r.parts||[]).length&&Math.abs(r.dCbm)>=Math.max(1,.04*Math.max(D.ref.cbm,D.cur.cbm))).sort((a,b)=>Math.abs(b.dCbm)-Math.abs(a.dCbm)).slice(0,3);
 if(dxSeed!==x.label+'|'+ref){dxSeed=x.label+'|'+ref;for(const r of big)dxOpen.add(r.sec)}
 const lead=big.length?`<div class="pk-dxtop"><span>Biggest differences</span>${big.map(r=>`<button type="button" data-dxgo="${esc(r.sec)}" class="${cls(r.dCbm)}"><b>${esc(r.sec)}</b>${sg(r.dCbm)} m³</button>`).join('')}</div>`:'';
 const body=rows.map(r=>{const o=dxOpen.has(r.sec),parts=r.parts||[];
  return `<tr class="pk-dxrow ${o?'open':''}" data-dx="${esc(r.sec)}">
    <td><button type="button" class="pk-dxcar" data-dxt="${esc(r.sec)}" aria-expanded="${o}" aria-label="${o?'Close':'Open'} ${esc(r.sec)}">${o?'▾':'▸'}</button><b>${esc(r.sec)}</b>${r.raw&&r.raw.toUpperCase()!==r.sec?`<small>${esc(r.raw)}</small>`:''}</td>
    <td class="r">${r.ref.n?`${n1(r.ref.cbm)} m³<small>${n0(r.ref.n)} pkg</small>`:'<span class="pk-muted">—</span>'}</td>
    <td class="r">${r.cur.n?`${n1(r.cur.cbm)} m³<small>${n0(r.cur.n)} pkg</small>`:'<span class="pk-muted">—</span>'}</td>
    <td class="r ${cls(r.dCbm)}"><b>${sg(r.dCbm)} m³</b><small>${r.dN?sg(r.dN,0)+' pkg':''}</small></td>
    <td class="pk-barcol"><div class="pk-div"><i class="${r.dCbm>0?'plus':'minus'}" style="width:${(Math.abs(r.dCbm)/mx*50).toFixed(1)}%"></i></div></td>
    <td class="pk-dxwhy">${dxTag(r.kind,r.dCbm)}<span>${esc(r.why)}</span></td></tr>
   ${o?`<tr class="pk-dxparts"><td colspan="6"><table><thead><tr><th>Component</th><th>${esc(ref)}</th><th>${esc(x.label)}</th><th>Quantity <small>${esc(ref)} → ${esc(x.label)}</small></th><th class="r">Δ m³</th><th>What changed</th></tr></thead><tbody>
    ${parts.map(p=>`<tr><td><b>${esc(p.label)}</b></td><td>${dxSide(p.ref,false,r.sec+'|'+p.label+'|ref')}</td><td>${dxSide(p.cur,true,r.sec+'|'+p.label+'|cur')}</td><td>${dxQty(p,r.sec+'|'+p.label+'|qty')}</td><td class="r ${cls(p.dCbm)}"><b>${sg(p.dCbm,2)}</b>${p.dN?`<small>${sg(p.dN,0)} pkg</small>`:''}</td><td>${dxTag(p.kind,p.dCbm)}<small>${esc(p.why)}</small></td></tr>`).join('')}
    ${r.moreParts?`<tr><td colspan="6" class="pk-muted">${r.moreParts} more small components</td></tr>`:''}</tbody></table></td></tr>`:''}`}).join('');
 return `<p class="pk-foldp">Same categories, same components matched. The biggest differences open by themselves; click any other category for its breakdown.</p>${lead}
  <div class="pk-dxbar"><div class="pk-chips" role="group" aria-label="Categories shown">${[['changed','Changed'],['all','All categories'],['scope','Scope'],['packing','Packing']].map(([k,l])=>`<button type="button" data-dxf="${k}" aria-pressed="${dxFilter===k}">${l}<span>${cnt(k)}</span></button>`).join('')}</div>
   <div class="pk-tools"><button type="button" class="pk-btn pk-sm" data-dxall>${dxOpen.size?'Close all':'Open all'}</button><button type="button" class="pk-btn pk-sm" data-csv="dx">Export</button></div></div>
  <div class="pk-dxbar pk-dxbar2"><div class="pk-chips pk-dirchips" role="group" aria-label="Direction">${[['any','+ and −'],['up','Only +  bigger'],['down','Only −  smaller']].map(([k,l])=>`<button type="button" data-dxdir="${k}" class="${k}" aria-pressed="${dxDir===k}">${l}<span>${dcnt(k)}</span></button>`).join('')}</div>
   <label class="pk-dxsel">At least <select data-dxmin>${[0,.5,1,5,10].map(v=>`<option value="${v}"${dxMin===v?' selected':''}>${v?v+' m³':'any size'}</option>`).join('')}</select></label>
   <label class="pk-dxsel">Order <select data-dxsort><option value="sheet"${dxSort==='sheet'?' selected':''}>sheet order</option><option value="size"${dxSort==='size'?' selected':''}>biggest first</option></select></label>
   <span class="pk-dxsum">${rows.length} shown${sumUp>.05?` · <b class="up">+${n1(sumUp)} m³</b>`:''}${sumDn<-.05?` · <b class="down">${n1(sumDn)} m³</b>`:''}</span></div>
  <div class="pk-tablewrap"><table class="pk-table pk-dxt"><thead><tr><th>Category (sheet order)</th><th class="r">${esc(ref)}</th><th class="r">${esc(x.label)}</th><th class="r">Difference</th><th class="pk-barcol"></th><th>Why</th></tr></thead><tbody>
  ${body||'<tr><td colspan="6" class="pk-muted">No category in this view.</td></tr>'}</tbody>
  <tfoot><tr><td>Total</td><td class="r">${n1(D.ref.cbm)} m³<small>${n0(D.ref.n)} pkg</small></td><td class="r">${n1(D.cur.cbm)} m³<small>${n0(D.cur.n)} pkg</small></td><td class="r ${cls(D.dCbm)}">${sg(D.dCbm)} m³<small>${sg(D.dN,0)} pkg</small></td><td></td><td></td></tr></tfoot></table></div>
`}
// bring an opened block (and, in it, one category) into view — below the sticky tab bar
function showFold(id,sec){
 const f=root.querySelector(`details[data-fold="${id}"]`)||root.querySelector('#pkSec-'+id);if(!f)return;
 const row=sec!=null?[...f.querySelectorAll('tr[data-dx]')].find(r=>r.dataset.dx===sec):null;
 try{(row||f).scrollIntoView({block:row?'center':'start',behavior:'smooth'})}catch(e){}}
function open3d(id){
 const x=cur();if(!x||!board())return;
 setTab('pack');if(id!=null&&board().focus)board().focus(String(id))}

function findingsHtml(F,title,sub){
 if(!F||!F.length)return '';
 const ic={high:'!',medium:'•',info:'i'};
 const cards=`<div class="pk-findings">${F.map(f=>`<article class="pk-find lv-${f.level}"><span class="pk-find-ic" aria-hidden="true">${ic[f.level]||'•'}</span><div><b>${esc(f.title)}</b><p>${esc(f.detail)}</p></div></article>`).join('')}</div>`;
 if(!title)return cards;
 return `<section class="pk-card pk-ai">
  <div class="pk-head"><div><span class="pk-eyebrow">Differences</span><h2>${esc(title)}</h2><p>${esc(sub)}</p></div></div>
  ${cards}
 </section>`}

function top(rows,kind,n=3,sign=0){return rows.filter(r=>r.kind===kind&&(!sign||Math.sign(r.dCbm)===sign)).slice(0,n).map(r=>`${esc(r.item)} (${sg(r.dCbm,1)} m³${r.dN?`, ${sg(r.dN,0)} pkg`:''})`).join(', ')}
function vendorBridgeHtml(B){
 const V=B.vendors||[];if(!V.length)return '';const cl=(cur()||{}).label||'';
 const mx=Math.max(1,...V.map(v=>Math.max(num(v.now.cbm),num(v.ref.cbm))));
 const pkgs=g=>!g?'<span class="pk-muted">—</span>':`<b>${n2(g.cbm)} m³</b><small>${n0(g.n)} pkg · ${t1(g.kg)} t</small><ul class="pk-dxp">${(g.packages||[]).map(p=>`<li><i>${esc(p.id)}</i>${p.n>1?` ×${p.n}`:''}<span>${esc(p.dims)}</span><em>${n2(p.cbm)} m³</em></li>`).join('')}${g.more?`<li class="rest">and ${g.more} more packages</li>`:''}</ul>`;
 // the breakdown of one supplier: every component and package behind its two figures, with the sums to check them by
 const detail=v=>{const P=v.parts||[],sr=P.reduce((a,p)=>a+(p.ref?p.ref.cbm:0),0),sn=P.reduce((a,p)=>a+(p.now?p.now.cbm:0),0);
  return `<tr class="pk-dxparts pk-vparts"><td colspan="6"><table><thead><tr><th>Component packed by ${esc(v.vendor)}</th><th>${esc(B.ref)}</th><th>${esc(cl)}</th><th class="r">Δ m³</th></tr></thead><tbody>
   ${P.map(p=>`<tr><td><b>${esc(p.item)}</b>${!p.ref?`<span class="pk-tag k-added">only ${esc(cl)}</span>`:!p.now?`<span class="pk-tag k-removed">only ${esc(B.ref)}</span>`:''}</td><td>${pkgs(p.ref)}</td><td>${pkgs(p.now)}</td><td class="r ${p.dCbm>.005?'up':p.dCbm<-.005?'down':''}"><b>${sg(p.dCbm,2)}</b></td></tr>`).join('')}
   <tr class="pk-vsum"><td>Sum of the ${P.length} component${P.length===1?'':'s'} above</td><td><b>${n2(sr)} m³</b></td><td><b>${n2(sn)} m³</b></td><td class="r"><b>${sg(sn-sr,2)}</b></td></tr></tbody></table></td></tr>`};
 return `<h3 class="pk-sub">By supplier (pick-up point)</h3><p class="pk-note">A supplier on only one list is a different scope — something supplied on one shipment and not on the other — not looser packing.</p>
 <div class="pk-tablewrap"><table class="pk-table pk-vtable"><thead><tr><th>Supplier</th><th class="r">${esc(B.ref)}</th><th class="r">${esc(cl)}</th><th class="r">Difference</th><th class="pk-barcol"></th><th class="r">Check</th></tr></thead><tbody>
 ${V.map(v=>{const o=vOpen.has(v.vendor);return `<tr class="${o?'open':''}"><td><span class="pk-dot" style="--c:${vcol(v.vendor)}"></span><b>${esc(v.vendor)}</b>${v.only?`<span class="pk-tag ${v.only==='now'?'k-added':'k-removed'}">${v.only==='now'?'only '+esc(cl):'only '+esc(B.ref)}</span>`:''}</td>
  <td class="r">${v.ref.n?`${n1(v.ref.cbm)} m³<small>${v.ref.n} pkg</small>`:'—'}</td><td class="r">${v.now.n?`${n1(v.now.cbm)} m³<small>${v.now.n} pkg</small>`:'—'}</td>
  <td class="r ${v.dCbm>0?'up':'down'}"><b>${sg(v.dCbm)} m³</b><small>${v.dN?sg(v.dN,0)+' pkg':''}</small></td>
  <td class="pk-barcol"><div class="pk-pair"><i class="ref" style="width:${(num(v.ref.cbm)/mx*100).toFixed(1)}%"></i><i class="now" style="width:${(num(v.now.cbm)/mx*100).toFixed(1)}%;background:${vcol(v.vendor)}"></i></div></td>
  <td class="r">${(v.parts||[]).length?`<button type="button" class="pk-btn pk-sm" data-vdet="${esc(v.vendor)}" aria-expanded="${o}">${o?'Hide ▴':'Details ▾'}</button>`:''}</td></tr>${o?detail(v):''}`}).join('')}
 </tbody></table></div>`}
function whyHtml(x,I){
 // 6 · Supplier comparison: the same difference, pick-up point by pick-up point, each with its breakdown
 const B=I.bridge;if(!B||!(B.vendors||[]).length)return '';
 const rr=B.refTotals.m3PerTonne,cr=B.totals.m3PerTonne;
 return `<p class="pk-foldp">${B.sameModel?'Same boiler model as '+esc(B.ref)+'.':B.sameClass?'Same steam class as '+esc(B.ref)+', different model.':'Different model from '+esc(B.ref)+' — compare with care.'}${cr&&rr?` ${n2(cr)} m³ per tonne against ${n2(rr)}.`:''} A supplier on one list only is different scope, not looser packing.</p>
  ${vendorBridgeHtml(B).replace('<h3 class="pk-sub">By supplier (pick-up point)</h3>','').replace(/<p class="pk-note">A supplier on only one list[^<]*<\/p>/,'')}`}

function diffHtml(B){
 if(!B||!(B.rows||[]).length)return '';
 const q=diffQ.trim().toLowerCase(),counts={};for(const r of B.rows)counts[r.kind]=(counts[r.kind]||0)+1;
 const rows=B.rows.filter(r=>(diffKind==='all'||r.kind===diffKind)&&tm([r.item,r.cat],q));
 const side=s=>s?`<b>${n2(s.cbm)} m³</b><small>${s.n} pkg · ${t1(s.kg)} t</small><small>${esc((s.dims||[]).slice(0,2).join(' · '))}</small>`:'<span class="pk-muted">—</span>';
 return `<div class="pk-foldtools"><p class="pk-foldp">Biggest differences first. Packed bigger / split are the repack candidates; added scope has no earlier size to compare with.</p>
   <div class="pk-tools"><input class="pk-input" id="pkDiffQ" type="search" placeholder="Search component" value="${esc(diffQ)}"><button type="button" class="pk-btn" data-csv="diff">Export</button></div></div>
  <div class="pk-chips" style="margin-bottom:12px"><button type="button" data-kind="all" aria-pressed="${diffKind==='all'}">All<span>${B.rows.length}</span></button>${ORDER.filter(k=>counts[k]).map(k=>`<button type="button" data-kind="${k}" aria-pressed="${diffKind===k}">${KIND[k][0]}<span>${counts[k]}</span></button>`).join('')}</div>
  <div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Change</th><th>Component</th><th class="r">${esc((cur()||{}).label||'')}</th><th class="r">${esc(B.ref)}</th><th class="r">Δ m³</th><th class="r">Δ pkg</th></tr></thead><tbody>
  ${rows.length?(showDiffAll?rows:rows.slice(0,20)).map(r=>`<tr><td><span class="pk-tag ${KIND[r.kind][2]}">${KIND[r.kind][0]}</span></td><td><b>${esc(r.item)}</b><small>${esc(r.cat)}${r.now?' · '+esc((r.now.ids||[]).slice(0,5).join(', ')):''}</small></td>
   <td class="r">${side(r.now)}</td><td class="r">${side(r.ref)}</td><td class="r ${r.dCbm>0?'up':'down'}"><b>${sg(r.dCbm,2)}</b></td><td class="r">${r.dN?sg(r.dN,0):'—'}</td></tr>`).join('')
   :'<tr><td colspan="6" class="pk-muted">Nothing matches.</td></tr>'}</tbody></table></div>${rows.length>20?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-showall="diff">${showDiffAll?'Show the 20 biggest only':`Show all ${rows.length} rows`}</button></div>`:''}`}

function fitHtml(I){
 const F=I.fit||[];if(!F.length)return '';
 const tot=F.reduce((a,f)=>a+f.packages,0),mx=Math.max(1,...F.map(f=>f.cbm));
 const note={'20GP':'fits a 20 ft container','40GP':'needs a 40 ft (longer than 5.9 m)','40HC':'needs a 40 ft high cube (taller than 2.28 m)','OPEN TOP':'too tall for a closed container','FLAT RACK':'wider than 2.33 m — flat rack','BREAKBULK':'longer than 12 m — breakbulk / vessel'};
 const odd=k=>/OPEN|FLAT|BREAK/.test(k);
 return `<p class="pk-foldp">Smallest container per package (turned, never tipped). What fits nothing closed needs flat rack, open top or breakbulk.</p>
  <div class="pk-fit">${F.map(f=>`<div class="pk-fitrow ${odd(f.kind)?'odd':''}"><span class="lab"><b>${esc(f.kind)}</b><small>${esc(note[f.kind]||'')}</small></span>
   <div class="pk-mbar"><i class="${odd(f.kind)?'w':'a'}" style="width:${(f.cbm/mx*100).toFixed(1)}%"></i></div>
   <span class="v">${n0(f.packages)} pkg<small>${n1(f.cbm)} m³ · ${t1(f.kg)} t</small></span>
   ${odd(f.kind)?`<small class="ids">${esc(f.ids.join(', '))}${f.packages>f.ids.length?' …':''}</small>`:''}</div>`).join('')}</div>
  <p class="pk-note">${n0(tot)} packages in total. Sizes from the sheet (L × W × H).</p>`}

// what a package holds, counted: one item line → its quantity; several → the total per unit and how many lines
function qtyParts(p){
 const it=(p.items||[]).filter(i=>num(i.qty)>0);if(!it.length)return null;
 const by={};for(const i of it){const u=uomTxt(i.uom)||'pcs';by[u]=(by[u]||0)+num(i.qty)}
 return {lines:(p.items||[]).length,units:Object.entries(by).sort((a,b)=>b[1]-a[1])}}
function contentsTxt(p){
 const Q=qtyParts(p),hand=p.entered?'<small>size typed in by hand</small>':'';
 if(!Q)return ((p.items||[]).length?`<span class="pk-qty none">${p.items.length} line${p.items.length===1?'':'s'}</span><small>no quantity on the sheet</small>`:'<span class="pk-muted">—</span>')+hand;
 const [u0,q0]=Q.units[0],more=Q.units.length-1;
 const sub=Q.lines===1?(p.per&&p.per.qty?`${qn(p.per.qty)} ${esc(uomTxt(p.per.uom))} per ${esc(uomTxt(p.per.pack||'package'))}`:''):`${Q.lines} item lines${more?` · +${more} other unit${more>1?'s':''}`:''}`;
 return `<span class="pk-qty"><b>${qn(q0)}</b><u>${esc(u0)}</u></span>${sub?`<small>${sub}</small>`:''}${hand}`}
/* the item lines of one package as a small table: what, how many, unit — the quantities line up on the right */
function itemsTable(p,q){
 const it=p.items||[],m=i=>q&&tm(String(i.desc||''),q);
 return `<table class="pk-items"><thead><tr><th class="r">#</th><th>Item</th><th class="r">Qty</th><th>Unit</th></tr></thead><tbody>${it.map((i,k)=>`<tr class="${m(i)?'hit':''}"><td class="r pk-muted">${k+1}</td><td>${esc(i.desc||'')}${i.code?` <small>${esc(i.code)}</small>`:''}</td><td class="r"><b>${i.qty!=null&&i.qty!==''?qn(i.qty):'—'}</b></td><td>${esc(uomTxt(i.uom))}</td></tr>`).join('')}</tbody></table>${p.packNote?`<small class="pk-packnote">Packing note: ${esc(p.packNote)}</small>`:''}`}
/* every item on the list, added up over the packages it sits in — "how many of X are we sending?" */
function itemsViewHtml(x,q){
 const G=new Map();
 for(const p of x.packages||[])for(const i of p.items||[]){const d=String(i.desc||'').trim();if(!d)continue;const u=uomTxt(i.uom)||'pcs',k=d.toLowerCase().replace(/\s+/g,' ')+'|'+u;
  const g=G.get(k)||{desc:d,uom:u,qty:0,has:false,pk:[],sup:new Set()};if(num(i.qty)>0){g.qty+=num(i.qty);g.has=true}g.pk.push(p.id);if(p.pickup)g.sup.add(p.pickup);G.set(k,g)}
 let L=[...G.values()];const all=L.length;
 if(q)L=L.filter(g=>tm([g.desc,g.uom,...g.pk,...g.sup],q));
 L.sort(pkgSort.k==='desc'||pkgSort.k==='id'?(a,b)=>a.desc.localeCompare(b.desc)*pkgSort.d:(a,b)=>b.qty-a.qty||a.desc.localeCompare(b.desc));
 const lim=showPkAll?L:L.slice(0,40),pk=a=>{const u=[...new Set(a)];return esc(u.slice(0,4).join(', '))+(u.length>4?` <small>+${u.length-4} more</small>`:'')};
 return `<div class="pk-tablewrap"><table class="pk-table pk-itemsum"><thead><tr><th>Item</th><th class="r">Total qty</th><th>Unit</th><th class="r">Pkgs</th><th>In package</th><th>Packed by</th></tr></thead><tbody>
  ${lim.length?lim.map(g=>`<tr><td>${esc(g.desc)}</td><td class="r"><span class="pk-qty"><b>${g.has?qn(g.qty):'—'}</b></span></td><td>${esc(g.uom)}</td><td class="r">${new Set(g.pk).size}</td><td class="pk-pkids">${pk(g.pk)}</td><td class="pk-nowrap">${[...g.sup].map(v=>`<span class="pk-dot" style="--c:${vcol(v)}"></span>${esc(v)}`).join('<br>')||'—'}</td></tr>`).join('')
  :`<tr><td colspan="6" class="pk-muted">${all?'No item matches.':`${esc(x.label||'')} has no item lines — only package rows.`}</td></tr>`}</tbody>
  <tfoot><tr><td colspan="6">${L.length} of ${all} item${all===1?'':'s'} · the same item in the same unit is added up over every package it is in</td></tr></tfoot></table></div>${L.length>40?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-showall="pk">${showPkAll?'Show the first 40 only':`Show all ${L.length} items`}</button></div>`:''}`}
/* the form that corrects one package (or adds one): everything the sheet says about it, and — on a scanned list — the
   line of the scan beside it */
function pkgEditor(x,p,at){
 const v=k=>p&&p[k]!=null?esc(p[k]):'',rv=p?scanLeft(x).filter(e=>e.pkg===at&&e.img):[],its=p&&(p.items||[]).length?p.items:[{}];
 const row=(i,k)=>`<div class="pk-itrow" data-itrow data-from="${i.desc!=null?k:''}"><input name="idesc" value="${esc(i.desc||'')}" placeholder="Item" aria-label="Item" maxlength="120"><input name="iqty" type="number" min="0" step="any" inputmode="decimal" value="${i.qty!=null?esc(i.qty):''}" placeholder="Qty" aria-label="Quantity"><input name="iuom" value="${esc(i.uom||'')}" placeholder="Unit" aria-label="Unit" maxlength="8"><button type="button" class="pk-ic" data-itdel title="Remove this line" aria-label="Remove this item line">×</button></div>`;
 return `<form class="pk-pkgform" data-pkgform="${at==null?'':at}" novalidate>
  <div class="pk-pkgformh"><b>${p?`Correct ${esc(p.id)}`:'Add a package'}</b><span>${p?'Change what is wrong; the list is worked out again.':'For a package that is on the paper but missing here.'}</span></div>
  ${rv.map(e=>`<figure class="pk-scanline"><img src="${e.img}" alt="The line of the scan"><figcaption>${esc(e.text)}</figcaption></figure>`).join('')}
  <div class="pk-pkgfields">
   <label class="w2">Package no.<input name="id" value="${v('id')}" maxlength="30" required placeholder="L-12"></label>
   <label class="w4">Description<input name="desc" value="${v('desc')}" maxlength="90"></label>
   <label>Packages<input name="n" type="number" min="1" step="1" inputmode="numeric" value="${p?esc(p.n||1):1}" required></label>
   <label>Weight each (kg)<input name="kgEach" type="number" min="0.1" step="any" inputmode="decimal" value="${v('kgEach')}" required></label>
   <label>L (m)<input name="L" type="number" min="0.02" max="40" step="0.01" inputmode="decimal" value="${v('L')}" required></label>
   <label>W (m)<input name="W" type="number" min="0.02" max="40" step="0.01" inputmode="decimal" value="${v('W')}" required></label>
   <label>H (m)<input name="H" type="number" min="0.02" max="40" step="0.01" inputmode="decimal" value="${v('H')}" required></label>
   <label class="w2">Packed by<input name="pickup" value="${v('pickup')}" maxlength="30"></label>
  </div>
  <div class="pk-itlist"><div class="pk-ith"><span>What is inside</span><span>Qty</span><span>Unit</span><span></span></div>${its.map(row).join('')}</div>
  <div class="pk-pkgact"><button type="button" class="pk-btn pk-ghost pk-sm" data-itadd>+ Item line</button><span class="pk-grow"></span>${p&&(x.packages||[]).length>1?`<button type="button" class="pk-btn pk-ghost pk-sm pk-danger" data-pkgdel="${at}">Remove package</button>`:''}<button type="button" class="pk-btn pk-ghost pk-sm" data-pkgcancel>Cancel</button><button type="submit" class="pk-btn pk-primary pk-sm">${p?'Save changes':'Add to the list'}</button></div></form>`}
function packagesHtml(x){
 const q=pkgQ.trim().toLowerCase(),k=pkgSort.k,dd=pkgSort.d,byItem=pkgView==='item';
 const val=(p,k)=>k==='dens'?(p.cbm?p.kg/p.cbm:0):k==='qty'?((qtyParts(p)||{units:[['',0]]}).units[0][1]):['id','desc','cat','pickup'].includes(k)?String(p[k]||''):num(p[k]);
 const itemHit=p=>q&&(p.items||[]).some(i=>tm(String(i.desc||''),q));
 const rows=(x.packages||[]).filter(p=>tm([p.id,p.desc,p.cat,p.pickup,...(p.items||[]).map(i=>i.desc)],q)).sort((a,b)=>{const A=val(a,k),B=val(b,k);return (A>B?1:A<B?-1:0)*dd});
 const th=(key,label,r,c)=>`<th class="${r?'r':''}${c?' '+c:''}"><button type="button" data-sort="${key}">${label}${pkgSort.k===key?(dd<0?' ↓':' ↑'):''}</button></th>`;
 const sum=rows.reduce((s,p)=>({n:s.n+num(p.n||1),kg:s.kg+num(p.kg),cbm:s.cbm+num(p.cbm)}),{n:0,kg:0,cbm:0});
 const multi=x.sheets&&x.sheets.length>1;
 const ix=new Map((x.packages||[]).map((p,i)=>[p,i]));
 const tools=`<div class="pk-foldtools pk-pktools">
   <div class="pk-seg" role="group" aria-label="Show"><button type="button" data-pkgview="pkg" aria-pressed="${!byItem}">By package</button><button type="button" data-pkgview="item" aria-pressed="${byItem}">By item · quantities</button></div>
   <input class="pk-input" id="pkPkgQ" type="search" placeholder="${byItem?'Search an item, e.g. tube, brick, valve':'Search package, item or supplier'}" value="${esc(pkgQ)}">
   <span class="pk-grow"></span><button type="button" class="pk-btn pk-sm" data-pkgadd title="A package that is on the paper but missing here">+ Add a package</button><button type="button" class="pk-btn pk-sm" data-csv="${byItem?'items':'packages'}">Export</button></div>
  <p class="pk-foldp pk-pkhint">${byItem?'Each item once, with its total quantity over every package it is in.':`Click a package to see each item and its quantity; ✎ corrects it. Under ${AIR} kg per m³ is low density.`}</p>`;
 if(byItem)return tools+itemsViewHtml(x,q);
 return `${tools}
  ${addPkg?`<div class="pk-pkgedit new">${pkgEditor(x,null,null)}</div>`:''}
  <div class="pk-tablewrap"><table class="pk-table pk-pkgs"><thead><tr>${th('id','Package')}${th('desc','Description')}${th('qty','Quantity',1,'pk-qh')}${th('n','Pkgs',1)}${th('pickup','Packed by')}<th class="r">L × W × H (m)</th>${th('kg','Weight kg',1)}${th('cbm','m³',1)}${th('dens','kg / m³',1)}<th class="pk-edc"><span class="pk-sr">Correct</span></th></tr></thead><tbody>
  ${rows.length?(showPkAll?rows:rows.slice(0,25)).map(p=>{const dn=p.cbm?p.kg/p.cbm:null,o=openPkg===p.id,h=!o&&itemHit(p);const at=ix.get(p),ed=editPkg===at,ni=(p.items||[]).length;return `<tr class="pk-prow ${o?'open':''}${ed?' editing':''}" data-pkg="${esc(p.id)}"><td class="pk-nowrap"><b>${esc(p.id)}</b>${multi?`<small>${esc(p.sheet||'')}</small>`:''}${p.edited?'<small class="pk-edited">corrected by hand</small>':''}</td><td class="pk-desc">${esc(p.desc)}${ni>1?`<small class="pk-inn">${ni} items inside ${o?'▴':'▾'}</small>`:''}</td><td class="r pk-qc">${contentsTxt(p)}</td><td class="r">${n0(p.n||1)}</td><td class="pk-nowrap">${p.pickup?`<span class="pk-dot" style="--c:${vcol(p.pickup)}"></span>${esc(p.pickup)}`:'—'}${p.doNo?`<small>DO ${esc(p.doNo)}</small>`:''}</td>
   <td class="r pk-nowrap">${p.L?`${p.L} × ${p.W} × ${p.H}`:'—'}</td><td class="r">${n0(p.kg)}</td><td class="r"><b>${n2(p.cbm)}</b></td><td class="r ${dn!=null&&dn<AIR&&p.cbm>=1?'pk-air':''}">${dn!=null?n0(dn):'—'}</td><td class="pk-edc"><button type="button" class="pk-ic" data-pkgedit="${at}" title="Correct ${esc(p.id)}: number, size, weight, what is inside" aria-label="Correct package ${esc(p.id)}">✎</button></td></tr>
   ${ed?`<tr class="pk-pkgedit"><td colspan="10">${pkgEditor(x,p,at)}</td></tr>`:''}
   ${(o||h)&&!ed&&ni?`<tr class="pk-inside"><td></td><td colspan="9">${h?`<small class="pk-hitnote">Items matching “${esc(pkgQ.trim())}” in ${esc(p.id)}</small>`:''}${itemsTable(h?{...p,items:p.items.filter(i=>tm(String(i.desc||''),q)),packNote:''}:p,q)}</td></tr>`:''}`}).join('')
   :'<tr><td colspan="10" class="pk-muted">Nothing matches.</td></tr>'}</tbody>
  <tfoot><tr><td colspan="3">${rows.length} line${rows.length===1?'':'s'}</td><td class="r">${n0(sum.n)}</td><td></td><td></td><td class="r">${n0(sum.kg)}</td><td class="r">${n2(sum.cbm)}</td><td class="r">${sum.cbm?n0(sum.kg/sum.cbm):''}</td><td></td></tr></tfoot></table></div>${rows.length>25?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-showall="pk">${showPkAll?'Show the first 25 only':`Show all ${rows.length} lines`}</button></div>`:''}`}


/* ───────── plan this shipment ───────── */
function loadDeferred(){try{return new Set(JSON.parse(store.get('later:'+(cur()||{}).label,'[]')))}catch(e){return new Set()}}
function saveDeferred(){store.set('later:'+(cur()||{}).label,JSON.stringify([...deferred]))}
function planNumbers(){
 const x=cur(),I=ins()||{},C=I.components||[],t=x.totals||{};
 const useRep=store.get('planRepacks','1')==='1';
 const reps=(I.actions||[]).filter(a=>a.proven&&a.save>0&&!off.has(a.id)&&!deferred.has(a.key));
 const later=C.filter(c=>deferred.has(c.key));
 const cut=useRep?reps.reduce((s,a)=>s+a.save,0):0,dn=useRep?reps.reduce((s,a)=>s+(a.dN||0),0):0;
 const L={cbm:later.reduce((s,c)=>s+c.cbm,0),n:later.reduce((s,c)=>s+c.n,0),kg:later.reduce((s,c)=>s+c.kg,0)};
 return {useRep,reps,later,cut,dn,L,now:{cbm:num(t.cbm)-cut-L.cbm,n:num(t.packages)+dn-L.n,kg:num(t.kg)-L.kg},base:{cbm:num(t.cbm),n:num(t.packages),kg:num(t.kg)}}}
function suggestPlan(){
 const I=ins()||{},C=(I.components||[]).filter(c=>!c.key.startsWith('#'));
 const G={cbm:goal('target'),n:goal('pkgs'),kg:goal('tonnes')?goal('tonnes')*1000:null};
 if(!G.cbm&&!G.n&&!G.kg){toast('Set at least one target first (m³, packages or tonnes)');return}
 deferred=new Set();
 const over=()=>{const P=planNumbers().now;return {cbm:G.cbm?Math.max(0,P.cbm-G.cbm):0,n:G.n?Math.max(0,P.n-G.n):0,kg:G.kg?Math.max(0,P.kg-G.kg):0}};
 for(let guard=0;guard<200;guard++){
  const E=over();if(!E.cbm&&!E.n&&!E.kg)break;
  let best=null,bs=0;
  for(const c of C){if(deferred.has(c.key))continue;
   const sc=(E.cbm?Math.min(c.cbm,E.cbm)/E.cbm:0)+(E.n?Math.min(c.n,E.n)/E.n:0)+(E.kg?Math.min(c.kg,E.kg)/E.kg:0);
   const waste=(E.cbm?Math.max(0,c.cbm-E.cbm)/Math.max(1,G.cbm):0)+(E.kg?Math.max(0,c.kg-E.kg)/Math.max(1,G.kg):0);
   const v=sc-waste*.5;if(v>bs){bs=v;best=c}}
  if(!best)break;deferred.add(best.key)}
 for(const k of [...deferred]){deferred.delete(k);const E=over();if(E.cbm||E.n||E.kg)deferred.add(k)}
 saveDeferred();const E=over();
 toast(E.cbm||E.n||E.kg?'Even sending everything later would not meet every target — see the bars':`${deferred.size} component${deferred.size===1?'':'s'} marked “Later” to meet the targets`);render()}
/* 1C80 · "Plan shipment" is now the second half of Containers: what ships later. One line says where it stands; the
   limits and the list of components open on demand (they were a page of their own, always all on show). */
let laterOpen=null;   // null: open by itself when something is held back or a limit is set
function laterHtml(){
 const x=cur(),I=ins()||{},C=I.components||[],P=planNumbers();
 const G={cbm:goal('target'),n:goal('pkgs'),t:goal('tonnes')},anyG=!!(G.cbm||G.n||G.t),open=laterOpen==null?(deferred.size>0||anyG):laterOpen;
 const meter=(lab,base,now,g,unit,d)=>{const mx=Math.max(base,g||0)*1.04||1;const ok=g?now<=g+1e-9:null;
  return `<div class="pk-mrow pk-goalrow"><span class="lab">${lab}<small>${g?`limit ${d?n1(g):n0(g)} ${unit}`:'no limit set'}</small></span>
   <div class="pk-mbar"><i style="width:${(base/mx*100).toFixed(2)}%"></i><i class="a" style="width:${(now/mx*100).toFixed(2)}%"></i>${g?`<span class="tl" style="left:${(g/mx*100).toFixed(2)}%"></span>`:''}</div>
   <span class="v ${ok===false?'up':ok?'down':''}">${d?n1(now):n0(now)} ${unit}<small>${ok===null?'':ok?'✓ within the limit':'over by '+(d?n1(now-g):n0(now-g))}</small></span></div>`};
 const q=planQ.trim().toLowerCase(),rows=C.filter(c=>tm([c.item,c.cat],q));
 const cats=[...new Set(C.map(c=>c.cat))].map(cat=>{const items=C.filter(c=>c.cat===cat),all=items.every(c=>deferred.has(c.key)),some=items.some(c=>deferred.has(c.key));return {cat,all,some,cbm:items.reduce((s,c)=>s+c.cbm,0)}}).sort((a,b)=>b.cbm-a.cbm);
 if(!C.length)return '';
 return `<section class="pk-card pk-later">
  <div class="pk-head"><div><h2>What ships later</h2><p>When the vessel or the budget has a limit, hold whole components back — the containers above are counted without them.</p></div>
   <div class="pk-tools">${deferred.size?`<button type="button" class="pk-btn" data-plan="clear">Ship everything</button>`:''}<button type="button" class="pk-btn" data-latertoggle aria-expanded="${open}">${open?'Close':'Choose what ships later'}</button></div></div>
  <div class="pk-laterline ${P.later.length?'on':''}">${P.later.length?`<b>${P.later.length} component${P.later.length===1?'':'s'} later</b> — ${n1(P.L.cbm)} m³ · ${n0(P.L.n)} packages · ${t1(P.L.kg)} t <span>This shipment: ${n1(P.now.cbm)} m³ · ${n0(P.now.n)} packages · ${t1(P.now.kg)} t</span>`
    :`<b>Everything ships now</b> — ${n1(P.now.cbm)} m³ · ${n0(P.now.n)} packages · ${t1(P.now.kg)} t`}</div>
  ${open?`<div class="pk-goals">
   <label class="pk-field">Volume limit<span class="pk-unit"><input data-goal="target" type="number" min="0" step="10" inputmode="decimal" value="${G.cbm||''}" placeholder="e.g. 900"><span>m³</span></span></label>
   <label class="pk-field">Packages limit<span class="pk-unit"><input data-goal="pkgs" type="number" min="0" step="1" inputmode="numeric" value="${G.n||''}" placeholder="e.g. 180"><span>pkg</span></span></label>
   <label class="pk-field">Weight limit<span class="pk-unit"><input data-goal="tonnes" type="number" min="0" step="1" inputmode="decimal" value="${G.t||''}" placeholder="e.g. 300"><span>t</span></span></label>
   <div class="pk-tools pk-push"><button type="button" class="pk-btn pk-primary" data-plan="suggest" title="Marks the fewest components as later so that every limit is met">Suggest</button><button type="button" class="pk-btn" data-csv="plan">Export</button></div>
  </div>
  ${anyG?`<div class="pk-meter">${meter('Volume',P.base.cbm,P.now.cbm,G.cbm,'m³',1)}${meter('Packages',P.base.n,P.now.n,G.n,'pkg',0)}${meter('Weight',P.base.kg/1000,P.now.kg/1000,G.t,'t',1)}</div>`:''}
  ${P.reps.length?`<label class="pk-check pk-repcheck"><input type="checkbox" id="pkPlanRep" ${P.useRep?'checked':''}> Count the ${P.reps.length} proven repack${P.reps.length>1?'s':''} of the Analysis (−${n1(P.reps.reduce((s,a)=>s+a.save,0))} m³)</label>`:''}
  <div class="pk-laterpick"><div class="pk-chips">${cats.map(c=>`<button type="button" data-plancat="${esc(c.cat)}" aria-pressed="${c.all}" class="${c.some&&!c.all?'part':''}" title="Hold back every component of ${esc(c.cat)}">${esc(c.cat)}<span>${n0(c.cbm)} m³</span></button>`).join('')}</div>
   <input class="pk-input" id="pkPlanQ" type="search" placeholder="Search component" value="${esc(planQ)}" aria-label="Search component"></div>
  <div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Later</th><th>Component</th><th class="r">Packages</th><th class="r">Weight</th><th class="r">Volume</th></tr></thead><tbody>
  ${rows.length?(showPlanAll||q?rows:rows.filter((c,i)=>i<12||deferred.has(c.key))).map(c=>`<tr class="${deferred.has(c.key)?'sel':''}"><td class="pk-check-cell"><input type="checkbox" data-later="${esc(c.key)}" ${deferred.has(c.key)?'checked':''} aria-label="Send ${esc(c.item)} later"></td>
   <td><b>${esc(c.item)}</b><small>${esc(c.cat)} · ${esc(c.ids.slice(0,6).join(', '))}${c.ids.length>6?' …':''}</small></td><td class="r">${n0(c.n)}</td><td class="r">${t1(c.kg)} t</td><td class="r"><b>${n1(c.cbm)} m³</b></td></tr>`).join('')
   :'<tr><td colspan="5" class="pk-muted">Nothing matches.</td></tr>'}</tbody></table></div>
  ${rows.length>12&&!q?`<div class="pk-more"><button type="button" class="pk-btn pk-sm" data-showall="plan">${showPlanAll?'Show the 12 biggest only':`Show all ${rows.length} components`}</button></div>`:''}`:''}
 </section>`}
/* ───────── compare shipments ───────── */
function compareTabHtml(){
 const D=compareData();
 if(!D)return `<section class="pk-card"><div class="pk-empty"><b>Nothing to compare yet</b>Select two or more saved shipments in Shipments, or upload two or more packing lists together.</div></section>`;
 if(D.state&&D.state.loading)return '<section class="pk-card"><p class="pk-status busy">Comparing…</p></section>';
 if(D.state&&D.state.error)return `<section class="pk-card"><p class="pk-status bad">${esc(D.state.error)}</p></section>`;
 const L=D.labels,O=D.overview||[],mx=Math.max(1,...O.map(o=>o.cbm));
 const cards=O.map(o=>`<article class="pk-ocard"><header><b>${esc(o.label)}</b>${chip(o.model)}</header><small>${esc([o.endUser,o.date].filter(Boolean).join(' · ')||'—')}</small>
   <div class="pk-onums"><div><b>${n0(o.cbm)}</b><span>m³</span></div><div><b>${n0(o.packages)}</b><span>packages</span></div><div><b>${t1(o.kg)}</b><span>t</span></div><div><b>${o.m3PerTonne?n2(o.m3PerTonne):'—'}</b><span>m³ / t</span></div></div>
   <div class="pk-obar"><i style="width:${(o.cbm/mx*100).toFixed(1)}%"></i></div>
   <small>${o.vendors.length} supplier${o.vendors.length===1?'':'s'}${o.deliveries?` · ${o.deliveries} delivery orders`:''}${o.small?` · ${o.small} packages under 1 m³`:''}</small></article>`).join('');
 // who packed what: one stacked bar per shipment. "Missing" only counts against whole shipments —
 // a part-shipment of a few packages naturally has one or two suppliers.
 const V=D.vendors||[];const maxN=Math.max(1,...O.map(o=>o.packages));const full=O.filter(o=>o.packages>=maxN*.4).map(o=>o.label);
 const missing=v=>full.filter(l=>!v.lists[l]);
 const vmatrix=`<div class="pk-vmatrix">${L.map(l=>{const tot=V.reduce((s,v)=>s+num((v.lists[l]||{}).cbm),0)||1;return `<div class="pk-vrow"><span class="lab">${esc(l)}<small>${n0(tot)} m³</small></span><div class="pk-vstack">${V.filter(v=>v.lists[l]).map(v=>`<i style="width:${(num(v.lists[l].cbm)/mx*100).toFixed(2)}%;background:${vcol(v.vendor)}" title="${esc(v.vendor)}: ${n0(v.lists[l].cbm)} m³ · ${v.lists[l].n} pkg"></i>`).join('')}</div></div>`}).join('')}
   <div class="pk-legend">${V.map(v=>`<span><i style="background:${vcol(v.vendor)}"></i>${esc(v.vendor)}${missing(v).length?`<em>not on ${esc(missing(v).join(', '))}</em>`:''}</span>`).join('')}</div></div>`;
 const vtable=`<div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Supplier (pick-up point)</th>${L.map(l=>`<th class="r">${esc(l)}</th>`).join('')}</tr></thead><tbody>
   ${V.map(v=>{const vals=L.map(l=>v.lists[l]?v.lists[l].cbm:null).filter(x=>x!=null),hi=Math.max(...vals),lo=Math.min(...vals);return `<tr><td><span class="pk-dot" style="--c:${vcol(v.vendor)}"></span><b>${esc(v.vendor)}</b>${missing(v).length?`<span class="pk-tag k-review">not on ${missing(v).length===1?esc(missing(v)[0]):missing(v).length+' shipments'}</span>`:''}</td>${L.map(l=>{const x=v.lists[l];return x?`<td class="r"><b class="${vals.length>1&&hi-lo>=5?(x.cbm===hi?'pk-hi':x.cbm===lo?'pk-lo':''):''}">${n1(x.cbm)} m³</b><small>${x.n} pkg · ${t1(x.kg)} t</small></td>`:'<td class="r pk-muted">—</td>'}).join('')}</tr>`}).join('')}
   </tbody></table></div>`;
 // the same item at different sizes
 const q=dimQ.trim().toLowerCase();
 const rows=(D.dims||[]).filter(d=>(dimAll||!d.sameSize)&&tm([d.item,d.cat],q));
 const dimRows=rows.slice(0,dimAll?200:40).map(d=>`<tr><td><b>${esc(d.item)}</b><small>${esc(d.cat)}${d.similarWeight?'':' · weights differ'}</small></td>${L.map(l=>{const v=d.lists[l];if(!v)return '<td class="r pk-muted">—</td>';const best=d.best===l;return `<td class="r ${best?'pk-bestcell':''}"><b>${esc(dims(v.typical))}</b><small>${n2(v.typical.cbmEach)} m³ · ${t1(v.typical.kgEach)} t${v.n>1?` · ${v.n} pkg`:''}</small></td>`}).join('')}<td class="r"><b>${n1(d.spreadEach)}</b><small>m³ per pkg</small></td></tr>`).join('');
 const SEC=D.sections||[];
 const secTable=SEC.length?`<section class="pk-card"><div class="pk-head"><div><h2>Where the volume sits on each shipment</h2><p>Every list sorted into the same categories. The biggest and the smallest of a category are marked; a dash means it is not on that shipment.</p></div>
   <div class="pk-tools"><button type="button" class="pk-btn" data-csv="cmpsec">Export</button></div></div>
  <div class="pk-tablewrap"><table class="pk-table pk-dims"><thead><tr><th>Category (sheet order)</th>${L.map(l=>`<th class="r">${esc(l)}</th>`).join('')}<th class="r">Spread</th></tr></thead><tbody>
  ${SEC.map(c=>{const vals=L.map(l=>c.lists[l]?c.lists[l].cbm:null).filter(v=>v!=null),hi=Math.max(...vals),lo=Math.min(...vals);
   return `<tr><td><b>${esc(c.sec)}</b></td>${L.map(l=>{const v=c.lists[l];return v?`<td class="r"><b class="${vals.length>1&&hi-lo>=3?(v.cbm===hi?'pk-hi':v.cbm===lo?'pk-lo':''):''}">${n1(v.cbm)} m³</b><small>${v.n} pkg · ${t1(v.kg)} t</small></td>`:'<td class="r pk-muted">—</td>'}).join('')}<td class="r"><b>${n1(c.spread)}</b><small>m³</small></td></tr>`}).join('')}</tbody>
  <tfoot><tr><td>Total</td>${L.map(l=>{const o=O.find(o=>o.label===l)||{};return `<td class="r">${n1(o.cbm)} m³<small>${n0(o.packages)} pkg</small></td>`}).join('')}<td></td></tr></tfoot></table></div></section>`:'';
 const p0=`<section class="pk-card"><div class="pk-head"><div><h2>${L.length} shipments side by side</h2><p>Lists of the same boiler model are the fair comparison.</p></div><div class="pk-tools">${cmp?'<button type="button" class="pk-btn" data-closecmp>Clear</button>':''}</div></div>
  <div class="pk-ocards">${cards}</div></section>`;
 const p1=`${findingsHtml(D.findings,'Why they differ','Read from the lists: who packed what (pick-up point), what is only on some shipments, and the same item packed at different sizes.')}`;
 const p2=`<section class="pk-card"><div class="pk-head"><div><h2>Who packed what</h2><p>Each colour is a supplier (pick-up point). A supplier missing from a list usually means another scope.</p></div></div>${vmatrix}${vtable}</section>`;
 const p3=`<section class="pk-card"><div class="pk-head"><div><h2>Crate sizes, item by item</h2><p>The typical package of each item on every list (L × W × H, m). Green is the tightest packing already used.</p></div>
  <div class="pk-tools"><input class="pk-input" id="pkDimQ" type="search" placeholder="Search item" value="${esc(dimQ)}"><label class="pk-check"><input type="checkbox" id="pkDimAll" ${dimAll?'checked':''}> include same sizes</label><button type="button" class="pk-btn" data-csv="dims">Export</button></div></div>
  <div class="pk-tablewrap"><table class="pk-table pk-dims"><thead><tr><th>Item</th>${L.map(l=>`<th class="r">${esc(l)}</th>`).join('')}<th class="r">Spread</th></tr></thead><tbody>${dimRows||`<tr><td colspan="${L.length+2}" class="pk-muted">Nothing matches.</td></tr>`}</tbody></table></div>
  ${rows.length>40&&!dimAll?`<p class="pk-note">Showing 40 of ${rows.length}. Tick “include same sizes” or search to see more.</p>`:''}</section>`;
 // 1C80: one part at a time (they were five cards one under the other)
 const CV=[['overview','Overview'],...(SEC.length?[['cats','By category']]:[]),['who','By supplier'],['sizes','Crate sizes']];if(!CV.some(v=>v[0]===cmpView))cmpView='overview';
 const nav=`<div class="pk-subnav" role="group" aria-label="Compare — which view">${CV.map(([k,t])=>`<button type="button" data-cmpview="${k}" aria-pressed="${cmpView===k}">${t}</button>`).join('')}</div>`;
 return nav+(cmpView==='cats'?secTable:cmpView==='who'?p2:cmpView==='sizes'?p3:p0+p1)}
let cmpView='overview';

/* ───────── standards ───────── */
// How every component was packed on every saved shipment, and the shipment whose packing is the standard for it.
function methodsHtml(){
 if(!mth||mth.loading)return '<section class="pk-card"><p class="pk-status busy">Reading how each component was packed…</p></section>';
 if(mth.error)return `<section class="pk-card"><p class="pk-status bad">${esc(mth.error)}</p></section>`;
 const L=mth.lists||[],q=mthQ.trim().toLowerCase();
 const rows=mth.rows.filter(c=>tm([c.item,c.sec],q)&&(!mthOnly||c.standard));
 const pins=mth.rows.filter(c=>c.standard).length;
 let last=null;
 const body=rows.map(c=>{const by={};for(const e of c.lists)by[e.list]=e;const o=mthOpen.has(c.key),std=c.standard||'';
  const head=c.sec!==last?`<tr class="pk-secrow"><td colspan="${L.length+2}">${esc(c.sec||'OTHER')}</td></tr>`:'';last=c.sec;
  return head+`<tr class="pk-mthrow ${o?'open':''}" data-mth="${esc(c.key)}"><td><button type="button" class="pk-dxcar" data-mtht="${esc(c.key)}" aria-expanded="${o}" aria-label="${o?'Close':'Open'} ${esc(c.item)}">${o?'▾':'▸'}</button><b>${esc(c.item)}</b><small>${c.spread>=.05?`differs by ${n1(c.spread)} m³`:'always the same'}</small></td>
   ${L.map(l=>{const e=by[l];if(!e)return '<td class="r pk-muted">—</td>';const mark=std?std===l:c.tightest===l;
    return `<td class="r ${mark?'pk-bestcell':''}"><b>${n1(e.cbm)} m³</b><small>${e.n} pkg · ${t1(e.kg)} t${e.m3PerTonne?` · ${n2(e.m3PerTonne)} m³/t`:''}</small>${mark?`<span class="pk-tag ${std?'k-proven':'k-ref'}">${std?'standard':'tightest'}</span>`:''}
     ${o?`<small class="pk-mdims">${e.ptype?esc(e.ptype.toLowerCase())+'<br>':''}${e.dims.map((d,i)=>`${esc(e.ids[i]||'')} · ${esc(d)}`).join('<br>')}${e.n>e.dims.length?'<br>…':''}</small>`:''}</td>`}).join('')}
   <td><select class="pk-pin" data-pin="${esc(c.key)}" aria-label="Standard packing for ${esc(c.item)}"><option value="">Tightest · ${esc(c.tightest)}</option>${c.lists.map(e=>`<option value="${esc(e.list)}" ${std===e.list?'selected':''}>${esc(e.list)}</option>`).join('')}</select></td></tr>`}).join('');
 return `<section class="pk-card">
  <div class="pk-head"><div><h2>How each component was packed</h2><p>One row a component, one column a saved shipment. “Tightest” is the least m³ per tonne. The last column sets which shipment's packing is the standard for that component — new lists are measured against it. Click a row for the package sizes.</p></div>
   <div class="pk-tools"><input class="pk-input" id="pkMthQ" type="search" placeholder="Search component" value="${esc(mthQ)}"><label class="pk-check"><input type="checkbox" id="pkMthOnly" ${mthOnly?'checked':''}> only chosen standards (${pins})</label><button type="button" class="pk-btn" data-csv="methods" ${mth.rows.length?'':'disabled'}>Export</button></div></div>
  ${mth.rows.length?`<div class="pk-tablewrap"><table class="pk-table pk-mth"><thead><tr><th>Component (sheet order)</th>${L.map(l=>`<th class="r">${esc(l)}</th>`).join('')}<th>Standard</th></tr></thead><tbody>${body||`<tr><td colspan="${L.length+2}" class="pk-muted">Nothing matches.</td></tr>`}</tbody></table></div>`
   :'<div class="pk-empty"><b>Not enough saved shipments yet</b>The record starts when a component is on two or more saved packing lists.</div>'}
 </section>`}
/* 1C80: one section at a time (they were three long cards one under the other) */
let stdView='methods';
const STDV=[['methods','By component'],['sizes','Standard sizes'],['suppliers','By supplier']];
function standardsHtml(){
 const nav=`<div class="pk-subnav" role="group" aria-label="Standards — which view">${STDV.map(([k,t])=>`<button type="button" data-stdview="${k}" aria-pressed="${stdView===k}">${t}</button>`).join('')}</div>`;
 if(stdView==='methods')return nav+methodsHtml();
 if(!stds||stds.loading)return nav+'<section class="pk-card"><p class="pk-status busy">Loading the saved shipments…</p></section>';
 if(stds.error)return `${nav}<section class="pk-card"><p class="pk-status bad">${esc(stds.error)}</p></section>`;
 const q=stdQ.trim().toLowerCase(),rows=stds.rows.filter(s=>tm([s.item,s.cat],q));
 const mx=Math.max(1,...rows.map(s=>s.range[1]));
 const S=stds.suppliers||[],smx=Math.max(1,...S.map(s=>s.maxCbm));
 return nav+(stdView==='suppliers'?`<section class="pk-card">
  <div class="pk-head"><div><h2>What each supplier usually sends</h2><p>To forecast the space before a packing list exists: a shipment's volume is mostly the sum of the suppliers in its scope.</p></div>
   <div class="pk-tools"><button type="button" class="pk-btn" data-csv="stdsuppliers" ${stds.rows.length?'':'disabled'}>Export</button></div></div>
  ${S.length?`<div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Supplier (pick-up point)</th><th>What it is</th><th class="r">Shipments</th><th class="r">Typical m³</th><th class="r">Range</th><th class="r">Typical packages</th><th class="r">kg / m³</th></tr></thead><tbody>
   ${S.map(s=>`<tr><td><span class="pk-dot" style="--c:${vcol(s.vendor)}"></span><b>${esc(s.vendor)}</b></td><td><small class="pk-inline">${esc(s.what.join(' · '))}</small></td><td class="r">${s.shipments} of ${s.of}</td><td class="r"><b>${n0(s.medianCbm)} m³</b></td>
    <td class="r"><span class="pk-dens"><span>${n0(s.minCbm)}–${n0(s.maxCbm)}</span><span class="pk-range"><i style="left:${(s.minCbm/smx*100).toFixed(1)}%;width:${Math.max(1,(s.maxCbm-s.minCbm)/smx*100).toFixed(1)}%"></i></span></span></td><td class="r">${n0(s.medianPackages)}</td><td class="r">${n0(s.kgPerM3)}</td></tr>`).join('')}</tbody></table></div>`:'<div class="pk-empty"><b>No supplier data yet</b>Save packing lists that have the PICK-UP POINT column.</div>'}
 </section>`:`<section class="pk-card">
  <div class="pk-head"><div><h2>Standard packing sizes</h2><p>For the packer, before the next shipment: the tightest package already used for each component, and the shipment that packed the whole component tightest.</p></div>
   <div class="pk-tools"><input class="pk-input" id="pkStdQ" type="search" placeholder="Search component" value="${esc(stdQ)}" aria-label="Search component"><button type="button" class="pk-btn" data-csv="standards" ${rows.length?'':'disabled'}>Export</button></div></div>
  ${stds.rows.length?`<div class="pk-tablewrap"><table class="pk-table"><thead><tr><th>Component</th><th class="r">Shipments</th><th>Tightest package used</th><th>Tightest whole component</th><th class="r">Median</th><th class="r">Range (m³)</th></tr></thead><tbody>
   ${rows.map(s=>`<tr><td><b>${esc(s.item)}</b><small>${esc(s.cat)}${s.vendor?` · <span class="pk-dot" style="--c:${vcol(s.vendor)}"></span>${esc(s.vendor)}`:''}</small></td><td class="r">${s.lists}</td>
    <td><b>${esc(s.best.dims)}</b><small>${n2(s.best.cbm)} m³ · ${n0(s.best.kg)} kg · ${esc(s.best.list)} ${esc(s.best.id||'')}</small></td>
    <td><b>${esc(s.bestList.list)}</b><small>${s.bestList.n} pkg · ${n1(s.bestList.cbm)} m³ · ${t1(s.bestList.kg)} t</small></td>
    <td class="r">${n1(s.medianCbm)} m³</td>
    <td class="r"><span class="pk-dens"><span>${n1(s.range[0])}–${n1(s.range[1])}</span><span class="pk-range"><i style="left:${(s.range[0]/mx*100).toFixed(1)}%;width:${Math.max(1,(s.range[1]-s.range[0])/mx*100).toFixed(1)}%"></i></span></span></td></tr>`).join('')||'<tr><td colspan="6" class="pk-muted">Nothing matches.</td></tr>'}
   </tbody></table></div>`:`<div class="pk-empty"><b>Not enough saved shipments yet</b>Standard sizes appear once a component has been shipped on two or more saved packing lists.</div>`}
 </section>`)}

/* ───────── exports ───────── */
function exportCsv(kind){
 const x=cur(),I=ins()||{};
 if(kind==='items'){const G=new Map();for(const p of x.packages||[])for(const i of p.items||[]){const d=String(i.desc||'').trim();if(!d)continue;const u=uomTxt(i.uom)||'pcs',k=d.toLowerCase().replace(/\s+/g,' ')+'|'+u;const g=G.get(k)||{d,u,q:0,pk:new Set()};g.q+=num(i.qty);g.pk.add(p.id);G.set(k,g)}
  return csv(`${x.label} items.csv`,[['Item','Total qty','Unit','Packages','Package nos.'],...[...G.values()].sort((a,b)=>b.q-a.q).map(g=>[g.d,g.q,g.u,g.pk.size,[...g.pk].join(' ')])])}
 if(kind==='packages')return csv(`${x.label} packages.csv`,[['Package','Description','Packed by','DO','Group','Qty','L','W','H','Weight kg','m3','kg per m3','Sheet','Items inside'],...x.packages.map(p=>[p.id,p.desc,p.pickup||'',p.doNo||'',p.cat,p.n||1,p.L,p.W,p.H,p.kg,p.cbm,p.cbm?Math.round(p.kg/p.cbm):'',p.sheet||'',(p.items||[]).map(i=>`${i.desc} ${i.qty??''} ${i.uom||''}`.trim()).join(' | ')])]);
 if(kind==='dx'&&I.diff){const D=I.diff,rows=[['Category','Component','Change',D.ref.label+' packages',D.ref.label+' m3',x.label+' packages',x.label+' m3','Delta m3','Delta packages','What changed',x.label+' package nos.',D.ref.label+' package nos.',D.ref.label+' quantity',x.label+' quantity','Unit','Delta quantity']];
  for(const r of D.rows){rows.push([r.sec,'',(DXK[r.kind]||DXK.same)[0],r.ref.n,r.ref.cbm,r.cur.n,r.cur.cbm,r.dCbm,r.dN,r.why,'','']);
   for(const p of r.parts||[]){rows.push(['',p.label,(DXK[p.kind]||DXK.same)[0],p.ref?p.ref.n:'',p.ref?p.ref.cbm:'',p.cur?p.cur.n:'',p.cur?p.cur.cbm:'',p.dCbm,p.dN,p.why,p.cur?p.cur.packages.map(k=>k.id).join(' '):'',p.ref?p.ref.packages.map(k=>k.id).join(' '):'',p.qty&&p.qty.ref!=null?p.qty.ref:'',p.qty&&p.qty.cur!=null?p.qty.cur:'',p.qty?p.qty.uom:'',p.qty&&p.qty.d!=null?p.qty.d:'']);
    for(const l of p.lines||[])rows.push(['','   '+l.item,'item line','','','','','','','','','',l.ref==null?'':l.ref,l.cur==null?'':l.cur,l.uom,l.d])}}
  rows.push([],['Total','','',D.ref.n,D.ref.cbm,D.cur.n,D.cur.cbm,D.dCbm,D.dN,D.headline]);
  return csv(`${x.label} vs ${D.ref.label} by category.csv`,rows)}
 if(kind==='cmpsec'){const C=compareData();if(!C||!C.sections)return;return csv('Shipments by category.csv',[['Category',...C.labels.flatMap(l=>[l+' m3',l+' packages']),'Spread m3'],...C.sections.map(c=>[c.sec,...C.labels.flatMap(l=>{const v=c.lists[l];return v?[v.cbm,v.n]:['','']}),c.spread])])}
 if(kind==='methods'&&mth&&mth.rows)return csv('Packing record and standards.csv',[['Category','Component',...mth.lists.flatMap(l=>[l+' packages',l+' m3',l+' sizes (L x W x H m)']),'Tightest','Standard'],...mth.rows.map(c=>{const by={};for(const e of c.lists)by[e.list]=e;return [c.sec,c.item,...mth.lists.flatMap(l=>{const e=by[l];return e?[e.n,e.cbm,e.dims.join(' | ')]:['','','']}),c.tightest,c.standard||'(tightest)']})]);
 if(kind==='diff'&&I.bridge)return csv(`${x.label} vs ${I.bridge.ref}.csv`,[['Change','Component','Group',x.label+' pkg',x.label+' m3',I.bridge.ref+' pkg',I.bridge.ref+' m3','Delta m3','Delta pkg'],...I.bridge.rows.map(r=>[KIND[r.kind][0],r.item,r.cat,r.now?r.now.n:'',r.now?r.now.cbm:'',r.ref?r.ref.n:'',r.ref?r.ref.cbm:'',r.dCbm,r.dN])]);
 if(kind==='actions')return csv(`${x.label} solutions.csv`,[['Counted','Type','Component','Step','Why','Saving m3',rate()?'Saving RM':''],...(I.actions||[]).map(a=>[a.proven&&a.save>0?(off.has(a.id)?'no':'yes'):'',a.type,a.item,a.what,a.why,a.save||'',rate()&&a.save?Math.round(a.save*rate()):''])]);
 if(kind==='plan'){const P=planNumbers(),C=(ins()||{}).components||[];return csv(`${x.label} shipment plan.csv`,[['Ship','Component','Group','Packages','Weight kg','m3','Package nos.'],...C.map(c=>[deferred.has(c.key)?'Later':'Now',c.item,c.cat,c.n,c.kg,c.cbm,c.ids.join(' ')]),[],['This shipment','','',P.now.n,Math.round(P.now.kg),P.now.cbm.toFixed(2),P.useRep?`after ${P.reps.length} proven repacks`:''],['Later','','',P.L.n,Math.round(P.L.kg),P.L.cbm.toFixed(2),'']])}
 if(kind==='dims'){const D=compareData();if(!D||!D.dims)return;return csv('Crate sizes by item.csv',[['Item','Group',...D.labels.flatMap(l=>[l+' L x W x H',l+' m3 per pkg',l+' t per pkg',l+' packages']),'Tightest on'],...D.dims.map(d=>[d.item,d.cat,...D.labels.flatMap(l=>{const v=d.lists[l];return v?[dims(v.typical),v.typical.cbmEach,(v.typical.kgEach/1000).toFixed(2),v.n]:['','','','']}),d.best])])}
 if(kind==='suppliers'){
  const A=(I.actions||[]).filter(a=>(a.proven&&a.save>0&&!off.has(a.id))||a.type==='review');
  const tot={};for(const a of A)tot[a.vendor||'—']=(tot[a.vendor||'—']||0)+num(a.save);
  A.sort((a,b)=>(tot[b.vendor||'—']-tot[a.vendor||'—'])||String(a.vendor||'').localeCompare(String(b.vendor||''))||(a.type==='review')-(b.type==='review')||b.save-a.save);
  const pk=id=>(x.packages||[]).find(p=>p.id===id)||{};
  const rows=[['Supplier (pick-up point)','Request','Package','Component','Group','Now L x W x H (m)','Now m3','Achieved before','Seen on','Saves m3',rate()?'Saves RM':'']];let last=null;
  for(const a of A){const v=a.vendor||'—';if(last!==null&&v!==last)rows.push([]);last=v;
   rows.push([v,a.type==='review'?'Big and light — no smaller size proven (for information)':a.type==='regroup'?`Pack as ${a.refN} packages like before (now ${a.nowN})`:'Pack in the size used before',a.pkg||'',a.item,a.cat||'',a.from||'',a.pkgCbm||num(pk(a.pkg).cbm)||a.cbm||'',a.to||'',[a.refList,a.refPkg].filter(Boolean).join(' '),a.save||'',rate()&&a.save?Math.round(a.save*rate()):''])}
  return csv(`${x.label} repack requests by supplier.csv`,rows)}
 if(kind==='stdsuppliers'&&stds&&stds.rows){const by=[...stds.rows].sort((a,b)=>String(a.vendor||'~').localeCompare(String(b.vendor||'~'))||a.item.localeCompare(b.item));const rows=[['Supplier (pick-up point)','Component','Group','Shipments','Standard package (tightest used) L x W x H','m3','kg','From','Median m3 per shipment','Min m3','Max m3']];let last=null;
  for(const s of by){const v=s.vendor||'—';if(last!==null&&v!==last)rows.push([]);last=v;rows.push([v,s.item,s.cat,s.lists,s.best.dims,s.best.cbm,s.best.kg,`${s.best.list} ${s.best.id||''}`.trim(),s.medianCbm,s.range[0],s.range[1]])}
  return csv('Packing standards by supplier.csv',rows)}
 if(kind==='standards'&&stds&&stds.rows)return csv('Standard packing sizes.csv',[['Component','Group','Shipments','Tightest package','m3','kg','From','Tightest whole component','Packages','m3','t','Median m3','Min m3','Max m3'],...stds.rows.map(s=>[s.item,s.cat,s.lists,s.best.dims,s.best.cbm,s.best.kg,`${s.best.list} ${s.best.id||''}`,s.bestList.list,s.bestList.n,s.bestList.cbm,(s.bestList.kg/1000).toFixed(1),s.medianCbm,s.range[0],s.range[1]])]);
}

/* ───────── shell, events, mount ───────── */
const UP='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg>';
const SHELL=`<header class="pk-top2" id="pkHero">
  <div class="pk-title"><span class="pk-eyebrow">Shipping · Packing lists</span><h1>Packing List</h1>
   <p>Every boiler's packing list, draft by draft — what changed, what can go together, how many containers it needs.</p></div>
  <div class="pk-hero-actions"><label class="pk-btn pk-primary pk-lg" id="pkUploadBtn" title="Excel, PDF or a scan (PDF / JPG / PNG) · several at once · the file is not stored"><input type="file" id="pkFiles" accept=".xls,.xlsx,.xlsm,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp" multiple>${UP}<span>Upload packing list</span></label><small>Excel or PDF · several at once · the file is not stored</small></div>
 </header>
 <div class="pk-ribbon" id="pkRibbon"></div>
 <div class="pk-listbar" id="pkListBar" hidden></div>
 <p id="pkStatus" class="pk-status" role="status" aria-live="polite"></p>
 <div class="pk-navrow" id="pkLibTabs">
  <nav class="pk-tabs" role="tablist" aria-label="All packing lists">
   <button type="button" role="tab" data-tab="shipments" aria-selected="true">Shipments <span id="pkCountChip" class="pk-chip"></span></button>
   <button type="button" role="tab" data-tab="compare" aria-selected="false" disabled title="Tick two or more shipments to compare them">Compare <span id="pkCmpChip" class="pk-chip"></span></button>
   <button type="button" role="tab" data-tab="standards" aria-selected="false">Standards</button>
  </nav>
  <button type="button" class="pk-resume" id="pkResume" data-resume hidden></button>
 </div>
 <nav class="pk-tabs pk-listtabs" id="pkListTabs" role="tablist" aria-label="Pages of the open packing list" hidden>
  <button type="button" role="tab" data-tab="draft" aria-selected="false" title="Which draft this is, what changed since the one before, what to do next">Overview</button>
  <button type="button" role="tab" data-tab="analysis" aria-selected="false" title="Where the volume comes from, against the earlier shipments">Analysis</button>
  <button type="button" role="tab" data-tab="advice" aria-selected="false" title="How many containers the draft needs, how many of them high cubes, and what goes in each">AI advice</button>
  <button type="button" role="tab" data-tab="combine" aria-selected="false" title="The packages packed better: what can go together, and what that saves">Combine <span id="pkCombChip" class="pk-chip"></span></button>
  <button type="button" role="tab" data-tab="load" aria-selected="false" title="Which lorries the draft needs, and how each is loaded: in 3D, within every axle limit">Load plan</button>
  <button type="button" role="tab" data-tab="pack" aria-selected="false" title="Every package to scale, in 3D">3D view</button>
 </nav>
 ${TABS.map(t=>`<section id="tab-${t}" class="pk-tab" role="tabpanel" ${t==='shipments'?'':'hidden'}></section>`).join('')}
 <div id="pkDrop" class="pk-dropmask" hidden><div>${UP}<b>Drop the packing lists</b><span>Excel or PDF</span></div></div>
 <div id="pkToast" role="status" aria-live="polite"></div>`;
function onClick(e){
 if(e.target.closest('.pkb')||e.target.closest('.pkp')||e.target.closest('.pkc')||e.target.closest('.pkd'))return;   // the 3D packing board, Photos and Combine handle their own events
 const t=e.target.closest('button,[data-goto],tr[data-pkg],tr[data-ship],tr[data-dx],tr[data-mth]');if(!t||!root.contains(t))return;
 if(t.dataset.gotab&&TABS.includes(t.dataset.gotab)){setTab(t.dataset.gotab);return}   // 1C79: Analysis → Combine
 if(t.dataset.pack3d!==undefined)return open3d(t.dataset.pack3d);
 if(t.dataset.dxmore!==undefined){const k=t.dataset.dxmore;dxMore.has(k)?dxMore.delete(k):dxMore.add(k);return render()}
 if(t.dataset.foldall!==undefined){const have=FOLDS.filter(f=>root.querySelector(`details[data-fold="${f}"]`));if(have.every(f=>folds.has(f)))folds=new Set();else folds=new Set(FOLDS);saveFolds();return render()}
 if(t.dataset.secgo!==undefined){const id=t.dataset.secgo;if(id!=='sum'&&!folds.has(id)){folds.add(id);saveFolds();render()}return showFold(id)}
 if(t.dataset.chm){chartMetric=t.dataset.chm;store.set('chartMetric',chartMetric);chartAll=false;return render()}
 if(t.dataset.chl){chartLevel=t.dataset.chl;store.set('chartLevel',chartLevel);chartAll=false;return render()}
 if(t.dataset.chall!==undefined){chartAll=!chartAll;return render()}
 if(t.dataset.optapply!==undefined){setTab('pack');const b=board();if(b&&b.applyAll)setTimeout(()=>{try{b.applyAll()}catch(e){}},60);return}
 if(t.dataset.edit){editId=editId===t.dataset.edit?null:t.dataset.edit;render();const f=root.querySelector('.pk-editform input[name=label]');if(f){f.focus();f.select()}return}
 if(t.dataset.editcancel!==undefined){editId=null;return render()}
 if(t.dataset.pkgedit!==undefined){const at=+t.dataset.pkgedit;editPkg=editPkg===at&&t.closest('.pk-pkgs')?null:at;addPkg=false;pkgQ='';showPkAll=true;if(!folds.has('pkgs')){folds.add('pkgs');saveFolds()}render();
  const f=root.querySelector('.pk-pkgform');if(f){f.scrollIntoView({block:'center',behavior:'smooth'});const i=f.querySelector('input[name=id]');if(i)i.focus({preventScroll:true})}return}
 if(t.dataset.pkgadd!==undefined){addPkg=!addPkg;editPkg=null;render();const i=root.querySelector('.pk-pkgedit.new input[name=id]');if(i)i.focus();return}
 if(t.dataset.pkgcancel!==undefined){editPkg=null;addPkg=false;return render()}
 if(t.dataset.pkgdel!==undefined){const x=cur(),at=+t.dataset.pkgdel,q=x&&x.packages[at];if(!q)return;
  if(t.dataset.arm!=='1'){t.dataset.arm='1';t.dataset.armAt=Date.now();t.textContent=`Remove ${q.id} — sure?`;return}
  if(Date.now()-Number(t.dataset.armAt||0)<600)return;
  return correct([{op:'remove',at,id:q.id}],`${q.id} removed from the list.`)}
 if(t.dataset.itadd!==undefined){const l=t.closest('form').querySelector('.pk-itlist'),r=l.querySelector('[data-itrow]').cloneNode(true);r.dataset.from='';r.querySelectorAll('input').forEach(i=>i.value='');l.appendChild(r);r.querySelector('input').focus();return}
 if(t.dataset.itdel!==undefined){const r=t.closest('[data-itrow]'),l=r.parentNode;if(l.querySelectorAll('[data-itrow]').length>1)r.remove();else{r.dataset.from='';r.querySelectorAll('input').forEach(i=>i.value='')}return}
 if(t.dataset.scanok!==undefined){const x=cur(),e=x&&x.scan&&x.scan.review[+t.dataset.scanok];if(e){e.done=true;x.info=x.info||{};x.info.scan={...(x.info.scan||{}),open:scanLeft(x).length}}return render()}
 if(t.dataset.scanall!==undefined){scanAll=!scanAll;return render()}
 if(t.dataset.foldopen){folds.add(t.dataset.foldopen);saveFolds();render();return showFold(t.dataset.foldopen)}
 if(t.dataset.dxgo!==undefined){folds.add('dx');saveFolds();if((ins()||{}).diff){dxOpen.add(t.dataset.dxgo);dxFilter='all'}render();return showFold('dx',t.dataset.dxgo)}
 if(t.dataset.go3d!==undefined)return open3d(null);
 if(t.dataset.issall!==undefined){showIss=!showIss;return render()}
 if(t.dataset.light!==undefined){showLight=!showLight;return render()}
 if(t.matches('tr[data-dx]')||t.dataset.dxt!==undefined){if(e.target.closest('a,input,select'))return;const k=t.dataset.dx||t.dataset.dxt;dxOpen.has(k)?dxOpen.delete(k):dxOpen.add(k);return render()}
 if(t.matches('tr[data-mth]')||t.dataset.mtht!==undefined){if(e.target.closest('a,input,select'))return;const k=t.dataset.mth||t.dataset.mtht;mthOpen.has(k)?mthOpen.delete(k):mthOpen.add(k);return render()}
 if(t.dataset.dxf){dxFilter=t.dataset.dxf;return render()}
 if(t.dataset.dxdir){dxDir=t.dataset.dxdir;return render()}
 if(t.dataset.dxall!==undefined){const D=(ins()||{}).diff;if(D){if(dxOpen.size)dxOpen=new Set();else dxOpen=new Set(D.rows.filter(DXF[dxFilter]||dxMoved).map(r=>r.sec))}return render()}
 if(t.matches('tr[data-ship]')){if(e.target.closest('button,input,a,label,.pk-check-cell')||String(getSelection()||'').trim())return;return openSaved(t.dataset.ship)}      // 1D86: a click anywhere on a shipment opens it
 if(t.matches('tr[data-pkg]')){if(e.target.closest('button,input,a'))return;openPkg=openPkg===t.dataset.pkg?null:t.dataset.pkg;return render()}
 if(t.dataset.tab!==undefined&&(t.closest('.pk-tabs')||t.closest('.pk-listbar'))){if(t.disabled)return;
  if(t.dataset.tab==='compare'){const ids=pickedIds();if(ids.length>=2&&ids.join(',')!==cmpFor)return compare()}
  setTab(t.dataset.tab);return}
 if(t.dataset.resume!==undefined){if(cur())setTab(lastListTab&&LIST.includes(lastListTab)?lastListTab:'draft');return}
 if(t.dataset.open)return openSaved(t.dataset.open);
 if(t.dataset.del)return del(t.dataset.del,t);
 if(t.id==='pkCompareBtn')return compare();
 if(t.dataset.clearpick!==undefined){pick.clear();tabState();return render()}
 if(t.dataset.closecmp!==undefined){cmp=null;tabState();return render()}
 if(t.dataset.goto!==undefined){active=+t.dataset.goto;off=new Set();deferred=loadDeferred();tabState();return setTab('draft')}
 if(t.dataset.list!==undefined){active=+t.dataset.list;off=new Set();diffKind='all';deferred=loadDeferred();tabState();return render()}
 if(t.dataset.save!==undefined)return save();
 if(t.dataset.saveidx!==undefined)return save(+t.dataset.saveidx);
 if(t.dataset.saveall!==undefined)return saveAll();
 if(t.dataset.updrop!==undefined)return dropUploaded(+t.dataset.updrop);
 if(t.dataset.upclear!==undefined)return dropUploaded(null);
 if(t.dataset.umlike!==undefined){const f=t.closest('form'),v=String(t.dataset.v||'').split(',');['L','W','H','kg'].forEach((k,i)=>{if(f&&f.elements[k]&&v[i])f.elements[k].value=v[i]});return}
 if(t.dataset.vdet!==undefined){const k=t.dataset.vdet;vOpen.has(k)?vOpen.delete(k):vOpen.add(k);return render()}
 if(t.dataset.more!==undefined){showAll=!showAll;return render()}
 if(t.dataset.showall==='plan'){showPlanAll=!showPlanAll;return render()}
 if(t.dataset.showall==='pk'){showPkAll=!showPkAll;return render()}
 if(t.dataset.pkgview){pkgView=t.dataset.pkgview;showPkAll=false;return render()}
 if(t.dataset.showall==='diff'){showDiffAll=!showDiffAll;return render()}
 if(t.dataset.kind){diffKind=t.dataset.kind;return render()}
 if(t.dataset.latertoggle!==undefined){const o=laterOpen==null?(deferred.size>0||!!(goal('target')||goal('pkgs')||goal('tonnes'))):laterOpen;laterOpen=!o;return render()}
 if(t.dataset.stdview){stdView=t.dataset.stdview;return render()}
 if(t.dataset.cmpview){cmpView=t.dataset.cmpview;return render()}
 if(t.dataset.plan==='suggest')return suggestPlan();
 if(t.dataset.plan==='clear'){deferred=new Set();saveDeferred();return render()}
 if(t.dataset.plancat!==undefined){const C=((ins()||{}).components||[]).filter(c=>c.cat===t.dataset.plancat);const all=C.every(c=>deferred.has(c.key));C.forEach(c=>all?deferred.delete(c.key):deferred.add(c.key));saveDeferred();return render()}
 if(t.dataset.sort){pkgSort=pkgSort.k===t.dataset.sort?{k:pkgSort.k,d:-pkgSort.d}:{k:t.dataset.sort,d:['id','desc','cat','pickup'].includes(t.dataset.sort)?1:-1};return render()}
 if(t.dataset.csv)return exportCsv(t.dataset.csv);
 if(t.dataset.boss==='print')return openReport();
}
function onChange(e){
 const t=e.target;
 if(t.closest('.pkb')||t.closest('.pkp')||t.closest('.pkd'))return;
 if(t.matches('[data-dxmin]')){dxMin=+t.value||0;return render()}
 if(t.matches('[data-dxsort]')){dxSort=t.value==='size'?'size':'sheet';return render()}
 if(t.type==='file')return readFiles(t.files||[]);
 if(t.dataset.listsel!==undefined){active=+t.value||0;off=new Set();diffKind='all';deferred=loadDeferred();UPD=null;tabState();render();loadOverview();return}
 if(t.dataset.pin!==undefined)return pin(t.dataset.pin,t.value);
 if(t.id==='pkMthOnly'){mthOnly=t.checked;return render()}
 if(t.dataset.refsel!==undefined)return setRef(t.value);
 if(t.dataset.pick){t.checked?pick.add(t.dataset.pick):pick.delete(t.dataset.pick);tabState();return render()}
 if(t.dataset.act){const id=+t.dataset.act;t.checked?off.delete(id):off.add(id);return render()}
 if(t.dataset.opt!==undefined){const raw=t.dataset.opt,id=/^\d+$/.test(raw)?+raw:raw;t.checked?off.delete(id):off.add(id);return render()}
 if(t.dataset.later){t.checked?deferred.add(t.dataset.later):deferred.delete(t.dataset.later);saveDeferred();return render()}
 if(t.dataset.goal){store.set(t.dataset.goal+':'+cur().label,t.value);return render()}
 if(t.id==='pkPlanRep'){store.set('planRepacks',t.checked?'1':'0');return render()}
 if(t.id==='pkDimAll'){dimAll=t.checked;return render()}
 if(t.id==='pkRef')return t.value?setRef(t.value):null;
 if(t.id==='pkTarget'){store.set('target:'+cur().label,t.value);return render()}
 if(t.id==='pkRate'){store.set('rate',t.value);return render()}
}
// search boxes: re-render, then put the caret back
function onInput(e){
 const t=e.target,map={pkShipQ:v=>shipQ=v,pkDiffQ:v=>diffQ=v,pkPkgQ:v=>pkgQ=v,pkStdQ:v=>stdQ=v,pkPlanQ:v=>planQ=v,pkDimQ:v=>dimQ=v,pkMthQ:v=>mthQ=v};
 if(!map[t.id])return;map[t.id](t.value);const id=t.id,pos=t.selectionStart;
 render();const n=root.querySelector('#'+id);if(n){n.focus();try{n.setSelectionRange(pos,pos)}catch(_){}}
}
const shown=()=>root&&root.offsetParent!==null;
let dragN=0;
// 1D21: an account that may only look is not offered Upload, Edit and Delete (the server refuses them anyway)
const mayEdit=()=>{const u=window.BM_CURRENT_USER;return !u||u.role==='admin'||!u.permissions||u.permissions.packing==='edit'};
const lookOnly=()=>{if(root)root.classList.toggle('pk-ro',!mayEdit())};
document.addEventListener('bm:v84:nav-ready',lookOnly);
function mount(el){
 if(root)return root;root=el;root.classList.add('pk-app');lookOnly();root.innerHTML=SHELL;
 root.addEventListener('click',onClick);root.addEventListener('change',onChange);root.addEventListener('input',onInput);
 root.addEventListener('submit',e=>{const ed=e.target.closest&&e.target.closest('form[data-editform]');if(ed){e.preventDefault();return saveEdit(ed)}
  const pf=e.target.closest&&e.target.closest('form[data-pkgform]');if(pf){e.preventDefault();return pkgForm(pf)}
  const sq=e.target.closest&&e.target.closest('form[data-scanqty]');if(sq){e.preventDefault();const x=cur(),en=x&&x.scan&&x.scan.review[+sq.dataset.scanqty],q=sq.elements.qty.value.trim();
   if(!en||en.pkg==null||!x.packages[en.pkg])return;if(q===''||!(Number(q)>=0)){sq.elements.qty.focus();return toast('Type the quantity as it stands on the scan')}
   const same=String(en.value)===String(Number(q));
   if(same){en.done=true;x.info=x.info||{};x.info.scan={...(x.info.scan||{}),open:scanLeft(x).length};toast(`${en.id}: ${Number(q)} confirmed`);return render()}
   return correct([{op:'qty',at:en.pkg,id:x.packages[en.pkg].id,item:en.item,qty:Number(q)}],`${en.id}: quantity corrected to ${Number(q)}.`)}
  const f=e.target.closest&&e.target.closest('form[data-umform]');if(!f)return;e.preventDefault();completeSize(f)});
 root.addEventListener('keydown',e=>{if(e.key==='Escape'&&editId&&e.target.closest&&e.target.closest('.pk-editform')){editId=null;render()}
  if(e.key==='Escape'&&(editPkg!=null||addPkg)&&e.target.closest&&e.target.closest('.pk-pkgform')){editPkg=null;addPkg=false;render()}});
 // a block opened or closed by its own line (the toggle event does not bubble, so it is caught on the way down)
 root.addEventListener('toggle',e=>{const d=e.target;if(!d||!d.dataset||!d.dataset.fold)return;const had=folds.has(d.dataset.fold);
  if(d.open===had)return;d.open?folds.add(d.dataset.fold):folds.delete(d.dataset.fold);saveFolds();
  const b=root.querySelector('[data-foldall]');if(b){const have=FOLDS.filter(f=>root.querySelector(`details[data-fold="${f}"]`));b.textContent=have.every(f=>folds.has(f))?'Close all':'Open all'}},true);
 window.addEventListener('dragenter',e=>{if(shown()&&tab!=='photos'&&[...(e.dataTransfer?.types||[])].includes('Files')){dragN++;$('#pkDrop').hidden=false}});   // 1C77: on Photos a photo is dropped on its card
 window.addEventListener('dragleave',()=>{if(!root)return;if(--dragN<=0){dragN=0;$('#pkDrop').hidden=true}});
 window.addEventListener('dragover',e=>{if(shown())e.preventDefault()});
 window.addEventListener('drop',e=>{if(!shown())return;e.preventDefault();dragN=0;$('#pkDrop').hidden=true;if(tab==='photos')return;if(e.dataTransfer?.files?.length)readFiles(e.dataTransfer.files)});
 try{new MutationObserver(()=>{if(tab==='pack')render()}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}catch(e){}
 // 1D66: the load plans are worked out in the background: what shows them is drawn again when they are there
 document.addEventListener('bm-loadplan',()=>{if(!root||!cur())return;listBar();if(shown()&&(tab==='draft'||tab==='combine'))render()});
 tabState();setTab('shipments');loadHistory();return root}
window.BMPackingPage={mount,state:()=>({tab,R,history,cmp,stds,mth,off:[...off],deferred:[...deferred]}),readFiles,openSaved,setTab,open3d,refresh:()=>root&&(asking||loadHistory())};
const auto=document.getElementById('pkApp');if(auto&&!auto.closest('#packingView'))mount(auto);
})();
