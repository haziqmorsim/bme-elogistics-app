/* One unified History & Restore view: no duplicate panel. */
(()=>{'use strict';
const root=document.getElementById('bmUnifiedAudit');
const body=document.getElementById('mgHistory');
const count=document.getElementById('mgHistoryCount');
const status=document.getElementById('bmAuditStatus');
const filter=document.getElementById('bmAuditFilter');
if(!root||!body)return;
const safe=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const short=v=>String(v??'').slice(0,220);
const date=v=>{try{return v?new Date(v).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):'Date not recorded'}catch{return String(v||'')}};
let cached=[], busy=false, queued=false, timer=0, serverMode=false;
const kinds={EDIT:'edit',RECORD_CHANGE:'edit',CREATE:'create','OCR IMPORT':'create',INVOICE_OCR_IMPORT:'create',ARCHIVE:'archive',DELETE:'archive',RESTORE:'restore',RESTORE_RECORD:'restore',TAXONOMY_CHANGE:'edit'};
function normalize(e){
 let action=String(e.action||'UPDATE').toUpperCase();let id=e.recordId||e.id||e.code||'';
 let kind=kinds[action]||'edit';const area=String(e.area||(e.detail&&e.detail.area)||'');
 // 1D21: archiving a fee was listed as "Created / Imported" next to "Archived / Deleted" (it leaves one part of the ledger and enters another)
 if(area==='archived'&&action==='CREATE')kind='archive';else if(area==='archived'&&action==='DELETE')kind='restore';
 if(action==='RECORD_CHANGE'&&e.area==='archived')kind=e.after==null?'restore':'archive';
 if(action==='RECORD_CHANGE'&&e.area==='overrides'&&e.before==null)kind='create';
 return {...e,action,kind,recordId:String(id),area,at:String(e.at||'')};
}
function dedupe(rows){const out=[],seen=new Set();for(const e of rows){const sig=[e.action,e.recordId,e.area,e.at,JSON.stringify(e.before??null),JSON.stringify(e.after??null)].join('|');if(!seen.has(sig)){out.push(e);seen.add(sig);}}return out;}
// Browser annotations and server snapshots describe the same save; collapse duplicate actions.
function collapseEvents(raw){
 const rows=dedupe(raw), near=(row,pred)=>rows.filter(x=>x!==row&&x.recordId===row.recordId&&pred(x)&&Number.isFinite(Date.parse(x.at))&&Number.isFinite(Date.parse(row.at))&&Math.abs(Date.parse(x.at)-Date.parse(row.at))<7000),hasNear=(row,pred)=>near(row,pred).length>0;
 // 1D21: the first change of a fee of the first ledger or of an Excel import stood here as "Created / Imported", without what was changed
 for(const e of rows)if(e.action==='RECORD_CHANGE'&&e.area==='overrides'&&e.kind==='create'&&!hasNear(e,x=>x.action==='CREATE')){const x=near(e,x=>x.action==='EDIT'&&x.before&&Date.parse(x.at)<=Date.parse(e.at)+1000).sort((p,q)=>Math.abs(Date.parse(p.at)-Date.parse(e.at))-Math.abs(Date.parse(q.at)-Date.parse(e.at)))[0];if(x){e.kind='edit';e.before=x.before}}
 return rows.filter(e=>{
   if(['EDIT','CREATE','ARCHIVE','RESTORE'].includes(e.action)){
     if(hasNear(e,x=>x.action==='RECORD_CHANGE'))return false;
     if(e.action==='RESTORE'&&hasNear(e,x=>x.action==='RESTORE_RECORD'))return false;
   }
   if(e.area==='overrides'&&e.action==='DELETE'&&hasNear(e,x=>x.area==='archived'&&x.action==='CREATE'))return false;
   if(e.area==='overrides'&&e.action==='CREATE'&&hasNear(e,x=>x.area==='archived'&&x.action==='DELETE'))return false;
   if(e.action==='RECORD_CHANGE'&&e.area==='overrides'&&e.after==null&&hasNear(e,x=>x.action==='RECORD_CHANGE'&&x.area==='archived'&&x.after!=null))return false;
   return true;
 });
}
function category(e){return ({edit:'Edited',archive:'Archived / Deleted',restore:'Restored',create:'Created / Imported'})[e.kind]||'Updated'}
// the names people know; what only the program needs is left out
const FIELD={description:'Fee',shipment:'Project',supplier:'Supplier',origin:'From',dest:'To',code:'Service code',container:'Container',netRM:'NET (RM)',sstRM:'SST (RM)',grossRM:'Total with SST (RM)',invoiceRef:'Invoice No.',invoiceDate:'Invoice date',serviceDate:'Service date',deliveryDate:'Delivery date',arrivalDate:'Arrival date',quoteDate:'Quotation date',quantity:'Quantity',uom:'Unit',weightKg:'Weight (kg)',invoiceTerms:'Invoice terms',basis:'Basis',sourceDocument:'File',sourcePages:'Page',equipmentDisplay:'Container / lorry',tonnage:'Lorry',lengthFt:'Length',unitPriceRM:'Price of one unit (RM)'};
// the names of the form's "more details" boxes
const DETAIL=Object.fromEntries([...(typeof BM_ANCHOR_FIELDS==='undefined'?[]:BM_ANCHOR_FIELDS.map(([k,l,u])=>[k,l+(u?' ('+u+')':'')])),['vehicleRatedTonnage','Lorry size'],['vehicleLengthFt','Lorry length']]);
const HIDDEN=new Set(['updatedAt','updatedBy','updatedByUserId','createdAt','createdBy','createdByUserId','archivedAt','archivedBy','archivedByUserId','notes','displayDescription','projectNo','legacyShipment','amountQuality','status','stage','service','supplierFull','originalStage','source','sourceFrom','sourceTo','id','bmEquipment','bmEquipmentStatus','equipmentEvidence','equipmentContext']);
const reasonOf=e=>{const n=e.after&&typeof e.after==='object'&&Array.isArray(e.after.notes)?e.after.notes[e.after.notes.length-1]:'';const m=/^Edited \d{4}-\d{2}-\d{2}: ([\s\S]*)$/.exec(String(n||''));return m&&(e.kind==='edit'||e.kind==='create')?m[1]:''};
const nameOf=e=>{if(e.area.startsWith('taxonomy/')||/^\d{2}[A-Z]{0,2}$/.test(e.recordId))return (e.area==='taxonomy/stages'||/^\d{2}$/.test(e.recordId)?'Segment ':'Service ')+(e.recordId||e.code||'');return e.recordId?'Fee #'+e.recordId:'Classification'};
function changedFields(e){
 if(e.before==null&&e.after==null)return [];
 if(typeof e.before==='string'||typeof e.after==='string')return e.before&&e.after?[{name:'Name',before:e.before,after:e.after}]:[];
 if(e.before&&e.after&&typeof e.before==='object'&&typeof e.after==='object'){
 const fields=[...new Set([...Object.keys(e.before),...Object.keys(e.after)])];
 const empty=v=>v===undefined||v===null||v==='',other=(a,b,k)=>!(empty(a[k])&&empty(b[k]))&&JSON.stringify(a[k])!==JSON.stringify(b[k]),out=[];
 for(const k of fields){
  // 1D21: the details of the lorry one by one (all of them stood in one line, with words of the program); a lorry the page reads from the fee's name is not a change
  if(k==='anchors'){const a=e.before[k]||{},b=e.after[k]||{};for(const s of Object.keys(DETAIL))if(other(a,b,s))out.push({name:DETAIL[s],before:a[s],after:b[s]});continue}
  if(HIDDEN.has(k)||!other(e.before,e.after,k)||(k==='equipmentDisplay'&&(empty(e.before[k])||empty(e.after[k]))))continue;
  out.push({name:FIELD[k]||k,before:e.before[k],after:e.after[k]})}
 return out.slice(0,25);
 }
 if(e.before&&typeof e.before==='object')return [{name:'Record status',before:'Active',after:'Archived'}];
 return [];
}
function val(v){if(v==null||v==='')return 'Not recorded';if(typeof v==='object'){const n=Object.entries(v).filter(([,x])=>x!==null&&x!=='');return n.length?n.map(([k,x])=>k+' '+x).join(', ').slice(0,160):'none'}const d=/^(\d{4})-(\d{2})-(\d{2})$/.exec(String(v));return d?d[3]+'/'+d[2]+'/'+d[1]:String(v).slice(0,160);}
function render(){
 const rows=cached.filter(e=>filter.value==='all'||e.kind===filter.value);
 count.textContent=`(${cached.length} actions)`;
 if(!rows.length){body.innerHTML='<p class="bm-audit-empty">No '+(cached.length?'matching actions':'recorded actions yet')+'. New changes will appear here automatically.</p>';return;}
 const wasOpen=new Set([...body.querySelectorAll('.bm-audit-event details[open]')].map(x=>x.closest('.bm-audit-event')?.dataset.auditKey).filter(Boolean));
 body.innerHTML='<div class="bm-audit-list">'+rows.slice(0,150).map(e=>{
 const diff=changedFields(e);
 const why=reasonOf(e),title=category(e),named=v=>typeof v==='string'?v:v?.description||'',desc=short(e.description||named(e.after)||named(e.before))+(why?' · Reason: '+short(why):'');
 const detail=diff.length?'<details><summary>View changes ('+diff.length+')</summary><div class="bm-audit-diffs">'+diff.map(x=>'<div><b>'+safe(x.name)+'</b><span>'+safe(val(x.before))+'</span><span>→</span><span>'+safe(val(x.after))+'</span></div>').join('')+'</div></details>':'';
 const archived=window.BMGetLocalAudit?.().archivedIds||[];
 const canArchive=e.kind==='archive'&&archived.includes(e.recordId);
 const canRestore=e.action==='RECORD_CHANGE'&&e.kind==='edit'&&e.area==='overrides'&&Number.isInteger(Number(e.historyIndex));
 const auditKey=safe([e.recordId,e.at,e.action,e.area].join('|'));
 return '<article class="bm-audit-event" data-audit-key="'+auditKey+'"><div class="bm-audit-event-top"><span class="bm-audit-type bm-audit-type--'+safe(e.kind)+'">'+title+'</span><strong>'+safe(nameOf(e))+'</strong><time>'+safe(date(e.at))+'</time></div><div class="bm-audit-by">By '+safe(e.actor||'Legacy: not recorded')+(e.actorRole?' · '+safe(e.actorRole):'')+'</div>'+ (desc?'<p>'+safe(desc)+'</p>':'')+detail+(canArchive?'<button type="button" data-mg-restore="'+safe(e.recordId)+'" class="mg-outline">Bring this fee back</button>':canRestore?'<button type="button" data-bm-audit-restore="'+safe(e.historyIndex)+'" data-id="'+safe(e.recordId)+'" class="mg-outline">Restore previous value</button>':'')+'</article>';
 }).join('')+'</div>'+(rows.length>150?'<p class="bm-audit-empty">Showing the latest 150 of '+rows.length+' actions.</p>':'');
 for(const el of body.querySelectorAll('.bm-audit-event'))if(wasOpen.has(el.dataset.auditKey)){const d=el.querySelector('details');if(d)d.open=true;}
}
async function refresh(){
 if(busy){queued=true;return;}
 busy=true;status.textContent='Updating…';
 try{
 const level=(window.BM_CURRENT_USER?.permissions||{}).manage;
 if(window.BM_CURRENT_USER&&(!level||level==='none'))throw Error('no-manage-access'); // V139B: no 403 noise for accounts without Manage Fees access
 const r=await fetch('/api/audit/history',{cache:'no-store'});
 if(!r.ok)throw Error('HTTP '+r.status);
 const d=await r.json();
 cached=collapseEvents((d.events||[]).map(normalize)).sort((a,b)=>(b.at||'').localeCompare(a.at||''));
 serverMode=true;status.textContent='Kept in the shared database';
 }catch(_){
 const local=window.BMGetLocalAudit?.();
 cached=dedupe((local?.history||[]).map(normalize)).sort((a,b)=>(b.at||'').localeCompare(a.at||''));
 serverMode=false;status.textContent='Changes made in this browser only — the server\u2019s history could not be read';
 }
 busy=false;render();if(queued){queued=false;schedule(250);}
}
// 1C42: only while Manage Fees is on screen — the hub used to load the whole history on every page load
function schedule(delay=160){if(!root.open||!root.offsetParent)return;if(body.querySelector('details[open]'))return;clearTimeout(timer);timer=setTimeout(()=>{if(!body.querySelector('details[open]'))refresh()},delay);}
window.BMUnifiedAudit={refresh,schedule};
root.addEventListener('toggle',()=>{if(root.open)schedule(0)});
filter.addEventListener('change',render);
document.getElementById('bmAuditRefresh')?.addEventListener('click',refresh);
body.addEventListener('click',async e=>{
 const b=e.target.closest('[data-bm-audit-restore]');if(!b)return;
 const id=b.dataset.id;if(!serverMode){alert('No connection to the server — nothing was restored. Try again in a moment.');return;}
 if(!confirm('Restore Fee #'+id+' to its previous saved value? A new audit event will be recorded.'))return;
 b.disabled=true;
 try{
 const r=await fetch('/api/audit/restore',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({historyIndex:Number(b.dataset.bmAuditRestore),recordId:id})});
 const d=await r.json();if(!r.ok)throw Error(d.error||'Restore blocked');
 await refresh();alert('Restored Fee #'+id+'. Reloading records.');location.reload();
 }catch(err){alert('Restore blocked: '+err.message);b.disabled=false;}
});
// Fee Archive/Restore handlers in the original page persist changes asynchronously.
root.addEventListener('click',e=>{if(e.target.closest('[data-mg-restore]'))schedule(650)});
if('IntersectionObserver' in window){let first=true;new IntersectionObserver(es=>{if(es.some(e=>e.isIntersecting)&&first){first=false;schedule(0)}}).observe(root)}else schedule(250);
})();
