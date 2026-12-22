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
const date=v=>{try{return v?new Date(v).toLocaleString('en-GB'):'Date not recorded'}catch{return String(v||'')}};
let cached=[], busy=false, queued=false, timer=0, serverMode=false;
const kinds={EDIT:'edit',RECORD_CHANGE:'edit',CREATE:'create','OCR IMPORT':'create',INVOICE_OCR_IMPORT:'create',ARCHIVE:'archive',DELETE:'archive',RESTORE:'restore',RESTORE_RECORD:'restore',TAXONOMY_CHANGE:'edit'};
function normalize(e){
 let action=String(e.action||'UPDATE').toUpperCase();let id=e.recordId||e.id||e.code||'';
 let kind=kinds[action]||'edit';
 if(action==='RECORD_CHANGE'&&e.area==='archived')kind=e.after==null?'restore':'archive';
 if(action==='RECORD_CHANGE'&&e.area==='overrides'&&e.before==null)kind='create';
 return {...e,action,kind,recordId:String(id),area:String(e.area||''),at:String(e.at||'')};
}
function dedupe(rows){const out=[],seen=new Set();for(const e of rows){const sig=[e.action,e.recordId,e.area,e.at,JSON.stringify(e.before??null),JSON.stringify(e.after??null)].join('|');if(!seen.has(sig)){out.push(e);seen.add(sig);}}return out;}
// Browser annotations and server snapshots describe the same save; collapse duplicate actions.
function collapseEvents(raw){
 const rows=dedupe(raw), hasNear=(row,pred)=>rows.some(x=>x!==row&&x.recordId===row.recordId&&pred(x)&&Number.isFinite(Date.parse(x.at))&&Number.isFinite(Date.parse(row.at))&&Math.abs(Date.parse(x.at)-Date.parse(row.at))<7000);
 return rows.filter(e=>{
   if(['EDIT','CREATE','ARCHIVE','RESTORE'].includes(e.action)){
     if(hasNear(e,x=>x.action==='RECORD_CHANGE'))return false;
     if(e.action==='RESTORE'&&hasNear(e,x=>x.action==='RESTORE_RECORD'))return false;
   }
   if(e.action==='RECORD_CHANGE'&&e.area==='overrides'&&e.after==null&&hasNear(e,x=>x.action==='RECORD_CHANGE'&&x.area==='archived'&&x.after!=null))return false;
   return true;
 });
}
function category(e){return ({edit:'Edited',archive:'Archived / Deleted',restore:'Restored',create:'Created / Imported'})[e.kind]||'Updated'}
function changedFields(e){
 if(e.before==null&&e.after==null)return [];
 if(e.before&&e.after&&typeof e.before==='object'&&typeof e.after==='object'){
 const fields=[...new Set([...Object.keys(e.before),...Object.keys(e.after)])];
 return fields.filter(k=>JSON.stringify(e.before[k])!==JSON.stringify(e.after[k])).slice(0,25).map(k=>({name:k,before:e.before[k],after:e.after[k]}));
 }
 if(e.before&&typeof e.before==='object')return [{name:'Record status',before:'Active',after:'Archived'}];
 return [];
}
function val(v){if(v==null)return 'Not recorded';if(typeof v==='object')return JSON.stringify(v).slice(0,160);return String(v).slice(0,160);}
function render(){
 const rows=cached.filter(e=>filter.value==='all'||e.kind===filter.value);
 count.textContent=`(${cached.length} actions)`;
 if(!rows.length){body.innerHTML='<p class="bm-audit-empty">No '+(cached.length?'matching actions':'recorded actions yet')+'. New changes will appear here automatically.</p>';return;}
 const wasOpen=new Set([...body.querySelectorAll('.bm-audit-event details[open]')].map(x=>x.closest('.bm-audit-event')?.dataset.auditKey).filter(Boolean));
 body.innerHTML='<div class="bm-audit-list">'+rows.slice(0,150).map(e=>{
 const diff=changedFields(e);
 const title=category(e),desc=short(e.description||e.reason||e.after?.description||e.before?.description||'');
 const detail=diff.length?'<details><summary>View changes ('+diff.length+')</summary><div class="bm-audit-diffs">'+diff.map(x=>'<div><b>'+safe(x.name)+'</b><span>'+safe(val(x.before))+'</span><span>→</span><span>'+safe(val(x.after))+'</span></div>').join('')+'</div></details>':(e.before?'<details><summary>Original record</summary><pre>'+safe(JSON.stringify(e.before,null,2).slice(0,1200))+'</pre></details>':'');
 const archived=window.BMGetLocalAudit?.().archivedIds||[];
 const canArchive=e.kind==='archive'&&archived.includes(e.recordId);
 const canRestore=e.action==='RECORD_CHANGE'&&e.kind==='edit'&&e.area==='overrides'&&Number.isInteger(Number(e.historyIndex));
 const auditKey=safe([e.recordId,e.at,e.action,e.area].join('|'));
 return '<article class="bm-audit-event" data-audit-key="'+auditKey+'"><div class="bm-audit-event-top"><span class="bm-audit-type bm-audit-type--'+safe(e.kind)+'">'+title+'</span><strong>'+safe(e.area.startsWith('taxonomy/')?('Classification '+e.recordId):(e.recordId?('Fee #'+e.recordId):'Classification update'))+'</strong><time>'+safe(date(e.at))+'</time></div><div class="bm-audit-by">By '+safe(e.actor||'Legacy: not recorded')+(e.actorRole?' · '+safe(e.actorRole):'')+'</div>'+ (desc?'<p>'+safe(desc)+'</p>':'')+detail+(canArchive?'<button type="button" data-mg-restore="'+safe(e.recordId)+'" class="mg-outline">Restore archived Fee</button>':canRestore?'<button type="button" data-bm-audit-restore="'+safe(e.historyIndex)+'" data-id="'+safe(e.recordId)+'" class="mg-outline">Restore previous value</button>':'')+'</article>';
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
 serverMode=true;status.textContent='Saved in local database';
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
