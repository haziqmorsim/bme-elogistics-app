(()=>{'use strict';
const $=id=>document.getElementById(id),esc=v=>String(v??'').replace(/\s*\(\d+\)(?=\.pdf\b)/gi,'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;','\'':'&#39;'}[c]));
const nav=document.querySelector('.viewtabs');if(!nav)return;
const btn=document.createElement('button');btn.type='button';btn.className='viewtab';btn.dataset.view='supplier';btn.textContent='Supplier Quotes';btn.setAttribute('role','tab');btn.setAttribute('aria-selected','false');nav.append(btn);
const root=document.createElement('section');root.id='supplierWorkflowView';root.className='featurepanel hide';root.innerHTML=`<div class="sw-hero"><div><h2>Supplier Quotes</h2><p>Review submissions and compare supplier rates.</p></div><div class="sw-hero-actions"><a class="sw-btn primary" href="#swImportSection" data-sw-upload>⇪ Upload quotation</a><button id="swDownloadForm" class="sw-btn" type="button">Edit form</button><a href="supplier_form.html?v=1C4" target="_blank" rel="noopener" class="sw-btn">Open supplier form ↗</a></div></div>
<div class="sw-wrap"><div class="sw-snapshot" role="group" aria-label="Filter submissions by status">
 <button type="button" data-sw-filter="" aria-pressed="true"><span>All submissions</span><b id="swTotalCount">—</b></button>
 <button type="button" data-sw-filter="PENDING_REVIEW" aria-pressed="false"><span>Awaiting review</span><b id="swPendingCount">—</b></button>
 <button type="button" data-sw-filter="APPROVED" aria-pressed="false"><span>Approved</span><b id="swApprovedCount">—</b></button>
</div><div class="sw-box"><div class="sw-boxhead"><h3>Submission register</h3><div class="sw-register-tools"><span class="sw-hint" id="swCount" role="status">Loading…</span><button id="swRefresh" type="button" class="sw-btn">↻ Refresh</button></div></div><div class="sw-queue-filters" id="swQueueFilters" hidden><label>Search submissions<input id="swSearch" type="search" placeholder="Project, supplier, route or reference"></label><label>Status<select id="swFilter"><option value="">All status</option><option value="PENDING_REVIEW">Awaiting review</option><option value="APPROVED">Approved</option><option value="REJECTED">Rejected</option></select></label></div><div class="sw-tablewrap" id="swRegisterTable" hidden><table><thead><tr><th>Submission</th><th>Project / Route</th><th>Supplier</th><th>Reference</th><th>NET Total (RM)</th><th>Status</th><th>Actions</th></tr></thead><tbody id="swRows"><tr><td colspan="7">Loading…</td></tr></tbody></table></div><div class="sw-empty" id="swRegisterEmpty" role="status"><strong>Loading submissions…</strong></div><div id="swDetails"></div></div><div class="sw-box sw-intake" id="swImportSection"><div class="sw-boxhead"><div><h3>Upload a supplier quotation</h3><p class="sw-sub">PDF, Excel, Outlook e-mail or a picture from the supplier. AI reads the fee lines, you check them against the original, then submit for approval.</p></div><ol class="sw-steps" aria-label="Steps"><li data-step="1" class="on now"><b>1</b>Upload</li><li data-step="2"><b>2</b>Check lines</li><li data-step="3"><b>3</b>Submit for review</li></ol></div><div class="sw-boxbody"><div class="sw-upload"><label class="sw-drop" id="swDrop"><input type="file" accept=".pdf,.xlsx,.xlsm,.xls,.csv,.msg,.eml,.png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff,.json,application/pdf,image/*" id="swFile"><span class="sw-drop-ico" aria-hidden="true">⇪</span><span class="sw-drop-text"><strong id="swFileTitle">Drop the supplier quotation here</strong><small id="swFileName">or click to choose · PDF · Excel · e-mail (.msg, .eml) · picture · up to 25 MB</small></span></label><button id="swImport" class="sw-btn primary" disabled>Read quotation</button></div><div class="sw-msg" id="swMessage" role="status"></div><div id="swDraft"></div></div></div><div class="sw-box"><div class="sw-boxhead"><h3>Supplier rate comparison</h3><button type="button" class="sw-btn" id="swCompareExcel" disabled>↓ Export comparison Excel</button></div><div class="sw-boxbody"><div class="sw-controls sw-compare-tools"><label>Project<select id="swCompareProject" disabled><option value="">No projects available</option></select></label><span class="sw-hint">Compare equivalent fees, equipment and billing units.</span></div><div class="sw-tablewrap" id="swCompareTable"></div></div></div><details class="sw-box sw-rules"><summary>Approval and signing rules</summary><div class="sw-boxbody"><p>Only after the supplier's printed quotation is physically signed, the reviewer confirms the source and the manager approves, is a submission approved. Approved quotations stay here and in Quotation — the Journey shows actual invoices only. Exported Excel has separate supplier signature/stamp and Prepared / Checked / Approved signatures. Keep original signed papers for audit.</p><p><strong>Important:</strong> This server is for internal localhost use only. Use the independent Supplier Form HTML when asking external suppliers to submit quotations. No digital signature service or supplier identity verification is implied.</p></div></details></div>`;
const anchor=$('masterListView')||$('manageView')||$('insightsView');anchor.parentNode.insertBefore(root,anchor.nextSibling);
{const snap=root.querySelector('.sw-snapshot'),box=root.querySelector('#swImportSection');if(snap&&box)snap.after(box);}
let submissions=[],selected=null,loadVersion=0;
function fmt(n){return Number(n||0).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}
// 1D21: the words and the day a person reads ("Pending review", 27/12/2026 here — not PENDING_REVIEW and the UTC day)
const stWord=s=>{const t=String(s||'').replaceAll('_',' ').toLowerCase();return t.charAt(0).toUpperCase()+t.slice(1)};
const dayOf=v=>{const t=new Date(v||'');return !v||isNaN(t)?String(v||'').slice(0,10):t.toLocaleDateString('en-GB')};
function total(x){return x.quotation.lines.reduce((n,r)=>n+Number(r.total||0),0)}
function msg(text,bad=false){
 const status=$('swMessage');
 status.textContent=text;
 status.classList.toggle('is-error',bad);
}
async function api(path,body){if(location.protocol==='file:')throw Error('This feature needs the local Python Server. Run START_HERE_WINDOWS.bat, then open http://127.0.0.1:18765.');const opt=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{};const r=await fetch(path,opt);const raw=await r.text();let j;try{j=JSON.parse(raw)}catch(_){throw Error('This server does not support Supplier Quotes API. Stop the old server and run server.py from this new folder.')}if(!r.ok)throw Error(j.error||'Request failed ('+r.status+')');return j}
/* 1C89: a comma is the next thing looked for — every part must be found (the same search as every list) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
function render(refreshDetails=true){const status=$('swFilter').value, query=$('swSearch').value.trim().toLowerCase();
 const rows=submissions.filter(q=>(!status||q.status===status)&&tm([q.id,q.project,q.supplier,q.reference,q.quotation?.origin,q.quotation?.destination],query));
 $('swTotalCount').textContent=submissions.length;
 $('swPendingCount').textContent=submissions.filter(q=>q.status==='PENDING_REVIEW').length;
 $('swApprovedCount').textContent=submissions.filter(q=>q.status==='APPROVED').length;
 root.querySelectorAll('[data-sw-filter]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.swFilter===status)));
 $('swCount').textContent=submissions.length ? rows.length+' of '+submissions.length+' submissions' : '0 submissions';
 $('swQueueFilters').hidden=!submissions.length;
 $('swRegisterTable').hidden=!rows.length;
 $('swRegisterEmpty').hidden=!!rows.length;
 $('swRegisterEmpty').innerHTML=submissions.length
  ? '<strong>No submissions match your filters</strong><button type="button" class="sw-btn" data-sw-clear>Clear filters</button>'
  : '<strong>No supplier submissions yet</strong><p>Upload the supplier’s quotation (PDF, Excel, e-mail or a picture) — AI reads the fee lines for you to check.</p><a class="sw-btn primary" href="#swImportSection" data-sw-upload>⇪ Upload a quotation</a>';
 root.querySelectorAll('[data-sw-filter]').forEach(button=>{button.disabled=!submissions.length;});$('swRows').innerHTML=rows.length?rows.map(q=>`<tr><td><strong>#${q.id}</strong><br><small>${esc(dayOf(q.createdAt))}</small></td><td><strong>${esc(q.project)}</strong><br><small>${esc(q.quotation.origin)} → ${esc(q.quotation.destination)}</small></td><td>${esc(q.supplier)}</td><td>${esc(q.reference)}</td><td><strong>${fmt(total(q))}</strong></td><td><span class="sw-status ${esc(q.status)}">${esc(q.status.replaceAll('_',' '))}</span></td><td><div class="sw-row-actions"><button class="sw-btn" data-view-id="${q.id}">Review</button><button class="sw-btn" data-export-id="${q.id}">Excel</button></div></td></tr>`).join(''):`<tr><td colspan="7">${submissions.length?'No submissions match this search.':'No supplier quotations imported yet.'}</td></tr>`;
 if(!refreshDetails)return;
 updateComparison();
 if(selected){const q=submissions.find(x=>x.id===selected);if(q)details(q);else{selected=null;$('swDetails').innerHTML='';}}
}
function anchorLabel(a){if(!a||!Object.keys(a).length)return 'Not stated';const units={distanceKm:' km',weightKg:' kg',chargeableWeightKg:' kg',lengthM:' m',widthM:' m',heightM:' m',volumeM3:' m³',containerCount:' units',tripCount:' trips'};return Object.entries(a).filter(([k,v])=>v!==''&&v!=null).map(([k,v])=>k+': '+v+(units[k]||'')).join(' · ')}
function details(q){selected=q.id;const x=q.quotation; $('swDetails').innerHTML=`<div class="sw-detail"><div class="sw-boxhead" style="padding:0 0 16px"><h3>Submission #${q.id} · ${esc(q.reference)}</h3><button class="sw-btn" id="swCloseDetail">Close</button></div><div class="sw-grid"><div class="sw-kpi"><span>Supplier</span><strong>${esc(q.supplier)}</strong></div><div class="sw-kpi"><span>Project / Route</span><strong>${esc(q.project)}</strong><small>${esc(x.origin)} → ${esc(x.destination)}</small></div><div class="sw-kpi"><span>Total NET (MYR)</span><strong>RM ${fmt(total(q))}</strong></div></div><div class="sw-tablewrap"><table class="sw-detailtable"><thead><tr><th>Stage</th><th>Fee</th><th>Container</th><th>Cost anchors</th><th>Qty / UOM</th><th>Unit Price RM</th><th>Total NET RM</th></tr></thead><tbody>${x.lines.map(l=>`<tr><td>${esc(l.stage)}</td><td>${esc(l.description)}</td><td>${esc(l.container||'—')}</td><td>${esc(anchorLabel(l.anchors))}</td><td>${esc(l.quantity)} ${esc(l.uom)}</td><td>${fmt(l.unitPrice)}</td><td>${fmt(l.total)}</td></tr>`).join('')}</tbody></table></div>${(x.customFields||[]).length?`<div class="sw-sign"><strong>Additional Supplier Information</strong><div class="sw-extra-grid">${x.customFields.map(f=>`<div><small>${esc(f.label)}</small><strong>${esc(f.value||'Not provided')}</strong></div>`).join('')}</div></div>`:''}<div class="sw-sign"><strong>Supplier Confirmation</strong><p>Representative: ${esc(x.supplierSignatory)} · Submitted confirmation: Yes</p><p><strong>Paper signature:</strong> ${x.physicalSupplierSigned?'Checked by BoilerMech reviewer':'Not yet verified'} · Supplier Stamp: check original printed document.</p></div>${q.status==='PENDING_REVIEW'?`<div class="sw-grid"><label>Reviewed / Prepared by<input id="swReviewer" placeholder="Full name"></label><label>Management Approver<input id="swManager" placeholder="Full name"></label><label>Review notes<textarea id="swNotes" placeholder="Any exclusions or comparison notes"></textarea></label></div><label class="sw-check"><input type="checkbox" id="swSigned">I inspected the supplier's physically signed/stamped quotation.</label><label class="sw-check"><input type="checkbox" id="swApproval">Management approval is confirmed (signed approval sheet will be retained).</label><div class="sw-row-actions"><button class="sw-btn primary" id="swApprove">Approve quotation</button><button class="sw-btn" id="swReject">Reject quotation</button><button class="sw-btn" id="swExcelSelected">Export Excel to print/sign</button></div>`:`<p><strong>Reviewed by:</strong> ${esc(q.reviewer||'—')} &nbsp; <strong>Approved by:</strong> ${esc(q.manager||'—')}</p><button id="swExcelSelected" class="sw-btn primary">Download approval Excel</button>`}<div class="sw-msg" id="swDetailMsg" role="status"></div></div>`;
 {const sd=x.sourceDocument,head=$('swDetails').querySelector('.sw-boxhead');if(sd&&head){const a=document.createElement('a');a.className='sw-btn';a.target='_blank';a.rel='noopener';a.href='/api/supplier/source/'+sd.sha256+sd.ext;a.textContent='Open supplier document ↗';a.title=sd.name||'';head.querySelector('h3').after(a);}}
 $('swCloseDetail').onclick=()=>{selected=null;$('swDetails').innerHTML=''};
 $('swExcelSelected').onclick=()=>window.open('/api/supplier/'+q.id+'/excel','_blank');
 if(q.status==='PENDING_REVIEW'){
  const action=async(a)=>{const reviewer=$('swReviewer').value.trim(),manager=$('swManager').value.trim(),notes=$('swNotes').value.trim();if(!reviewer||a==='approve'&&!manager){$('swDetailMsg').textContent='Reviewer and manager required';return}if(a==='approve'&&(!$('swSigned').checked||!$('swApproval').checked)){$('swDetailMsg').textContent='Confirm both signature/approval checks first';return}if(!confirm(a==='approve'?'Approve this supplier quotation? (It stays in Supplier Quotes — the Journey shows actual invoices only.)':'Reject this submission?'))return;try{const ans=await api('/api/supplier/review',{id:q.id,action:a,reviewer,manager,notes,supplierPhysicalSigned:$('swSigned').checked,managerApprovalConfirmed:$('swApproval').checked});msg(a==='approve'?(ans.note||'Approved.'):'Submission rejected.');await load()}catch(e){$('swDetailMsg').textContent=e.message}};
  $('swApprove').onclick=()=>action('approve');$('swReject').onclick=()=>action('reject')}
}
function setComparisonProjects(projects, emptyLabel='No projects available'){
 const sel=$('swCompareProject'), before=sel.value;
 sel.innerHTML=projects.length?projects.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join(''):`<option value="">${esc(emptyLabel)}</option>`;
 sel.disabled=!projects.length;
 sel.value=projects.includes(before)?before:projects[0]||'';
 renderComparison();
}
function updateComparison(){
 const projects=[...new Set(submissions.filter(x=>x.status!=='REJECTED').map(x=>x.project).filter(Boolean))].sort();
 setComparisonProjects(projects);
}
function renderComparison(){const project=$('swCompareProject').value,quotes=submissions.filter(q=>q.project===project&&q.status!=='REJECTED');$('swCompareExcel').disabled=!quotes.length;if(!quotes.length){$('swCompareTable').innerHTML='<div class="sw-empty"><strong>No project ready to compare</strong><p>Supplier submissions appear here once they are received.</p></div>';return}let rows=[];for(const q of quotes)for(const l of q.quotation.lines)rows.push({q,l,key:[l.stage,l.description.toLowerCase(),l.container.toLowerCase(),l.uom.toLowerCase()].join('|')});rows.sort((a,b)=>a.key.localeCompare(b.key));
 const compatibility=({q,l,key})=>{const peers=rows.filter(x=>x.key===key&&x.q.supplier!==q.supplier);if(!peers.length)return 'No equivalent fee from another supplier';const a=l.anchors||{};if(!Object.keys(a).length)return 'Anchor details missing';for(const p of peers){const b=p.l.anchors||{};if(Number(p.l.quantity)!==Number(l.quantity))continue;const critical=['distanceKm','chargeableDistanceKm','weightKg','chargeableWeightKg','volumeM3','lengthM','widthM','heightM','tripCount','storageDays'];if(critical.some(k=>(a[k]??null)!==(b[k]??null)))continue;if(!Object.keys(b).length)return 'Anchor details missing';return 'Matching declared anchors & quantities (verify scope)'}return 'Different / incomplete cost anchors or quantities'};
 $('swCompareTable').innerHTML='<table><thead><tr><th>Fee / Equipment</th><th>Supplier</th><th>Anchor data</th><th>Anchor match check</th><th>Qty / UOM</th><th>Unit NET</th><th>Total NET</th><th>Status</th></tr></thead><tbody>'+rows.map(({q,l})=>`<tr><td>${esc(l.stage)} · ${esc(l.description)}<br><small>${esc(l.container||'Not specified')}</small></td><td>${esc(q.supplier)}</td><td>${esc(anchorLabel(l.anchors))}</td><td>${esc(compatibility({q,l,key:[l.stage,l.description.toLowerCase(),l.container.toLowerCase(),l.uom.toLowerCase()].join('|')}))}</td><td>${esc(l.quantity)} ${esc(l.uom)}</td><td>RM ${fmt(l.unitPrice)}</td><td>RM ${fmt(l.total)}</td><td>${esc(stWord(q.status))}</td></tr>`).join('')+'</tbody></table>'}
$('swCompareProject').addEventListener('change',renderComparison);
$('swCompareExcel').onclick=()=>{const p=$('swCompareProject').value;if(p)window.open('/api/supplier/comparison/excel?project='+encodeURIComponent(p),'_blank')};
async function load(){
 const version=++loadVersion;
 $('swRefresh').disabled=true;
 $('swCount').textContent='Loading…';
 if(!$('swRegisterEmpty').hidden){
  $('swRegisterEmpty').innerHTML='<strong>Loading submissions…</strong>';
 }
 root.querySelectorAll('[data-sw-filter]').forEach(button=>{button.disabled=true;});
 try{
  const d=await api('/api/supplier/submissions');
  if(version!==loadVersion)return;
  if(!Array.isArray(d.submissions))throw Error('Unexpected response from the Supplier API.');
  submissions=d.submissions;
  render();
 }catch(e){
  if(version!==loadVersion)return;
  submissions=[];
  selected=null;
  $('swDetails').innerHTML='';
  $('swCount').textContent='Connection error';
  $('swRegisterTable').hidden=true;
  $('swQueueFilters').hidden=true;
  $('swRegisterEmpty').hidden=false;
  $('swRegisterEmpty').innerHTML='<strong>Unable to load supplier submissions</strong><p>'+esc(e.message)+'</p>';
  for(const id of ['swTotalCount','swPendingCount','swApprovedCount'])$(id).textContent='—';
  setComparisonProjects([], 'Supplier API unavailable');
 }finally{
  if(version===loadVersion)$('swRefresh').disabled=false;
 }
}
$('swRows').onclick=e=>{const a=e.target.closest('[data-view-id]'),b=e.target.closest('[data-export-id]');if(a){const q=submissions.find(s=>s.id===Number(a.dataset.viewId));if(q)details(q)}if(b)window.open('/api/supplier/'+b.dataset.exportId+'/excel','_blank')};
$('swRefresh').onclick=load;
$('swRegisterEmpty').onclick=event=>{
 if(!event.target.closest('[data-sw-clear]'))return;
 $('swSearch').value='';
 $('swFilter').value='';
 render(false);
 $('swSearch').focus();
};
$('swSearch').oninput=()=>render(false);
$('swFilter').onchange=()=>render(false);
root.querySelector('.sw-snapshot').onclick=event=>{
 const button=event.target.closest('[data-sw-filter]');
 if(!button)return;
 $('swFilter').value=button.dataset.swFilter;
 render(false);
};
window.addEventListener('storage',e=>{if(e.key==='bm_supplier_new_submission')load()});window.addEventListener('bm:supplier-submitted',()=>load());window.addEventListener('focus',()=>{if(!root.classList.contains('hide'))load()});document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!root.classList.contains('hide'))load()});if('BroadcastChannel' in window){const channel=new BroadcastChannel('bm_supplier_submissions');channel.onmessage=e=>{if(e.data?.type==='submitted')load()}}
/* V139B — supplier quotation intake from the supplier's own PDF / Excel (JSON still accepted). */
const SW_STAGES={'01':'01 · Factory / Packing','02':'02 · Inland Delivery','03':'03 · Temporary Store','04':'04 · Port A / Export','05':'05 · Sea / Freight','06':'06 · Port B / Import','07':'07 · Final Delivery','08':'08 · Site Operations'};
let swIntake=null,swDraftIndex=0;
function swStep(n){root.querySelectorAll('.sw-steps li').forEach(li=>{const k=Number(li.dataset.step);li.classList.toggle('on',k<=n);li.classList.toggle('now',k===n)})}
function updateUpload(){
 const file=$('swFile').files[0];
 $('swFileTitle').textContent=file?file.name:'Drop the supplier quotation here';
 $('swFileName').textContent=file?(Math.max(1,Math.round(file.size/1024))+' KB · ready to read'):'or click to choose · PDF · Excel · e-mail (.msg, .eml) · picture · up to 25 MB';
 $('swDrop').classList.toggle('has-file',!!file);
 $('swImport').disabled=!file;
}
function swNum(v){const n=Number(String(v??'').replace(/,/g,''));return Number.isFinite(n)?n:NaN}
function swLineRow(l,i){
 const opts='<option value="">Choose stage…</option>'+Object.entries(SW_STAGES).map(([k,v])=>`<option value="${k}"${l.stage===k?' selected':''}>${esc(v)}</option>`).join('');
 const warn=(l.warnings||[]).length?`<div class="sw-line-warn">⚠ ${esc(l.warnings.join(' · '))}</div>`:'';
 const ev=l.evidence?`<div class="sw-line-ev">${esc(l.evidence)}</div>`:'';
 return `<tr data-i="${i}"><td class="sw-ln">${i+1}</td><td><select data-k="stage" aria-label="Stage">${opts}</select></td><td><input data-k="description" value="${esc(l.description)}" aria-label="Fee description">${warn}${ev}</td><td><input data-k="container" value="${esc(l.container||'')}" placeholder="—" aria-label="Container / equipment"></td><td><input data-k="quantity" inputmode="decimal" value="${esc(l.quantity??1)}" aria-label="Quantity"></td><td><input data-k="uom" value="${esc(l.uom||'')}" aria-label="UOM"></td><td><input data-k="unitPrice" inputmode="decimal" value="${l.unitPrice==null?'':esc(l.unitPrice)}" placeholder="0.00" aria-label="Unit price RM"></td><td class="sw-line-total" data-total>${l.unitPrice==null?'—':fmt(swNum(l.quantity)*swNum(l.unitPrice))}</td><td><button type="button" class="sw-icon-btn" data-remove="${i}" title="Remove line" aria-label="Remove line ${i+1}">✕</button></td></tr>`;
}
function swDraft(){return swIntake?.drafts?.[swDraftIndex]}
function swRenderDraft(){
 const box=$('swDraft');const d=swDraft();
 if(!d){box.innerHTML='';swStep(1);return}
 swStep(2);
 const src=swIntake.source,srcUrl=src?`/api/supplier/source/${src.sha256}${src.ext}`:'';
 const tabs=swIntake.drafts.length>1?`<div class="sw-draft-tabs" role="tablist" aria-label="Suppliers found in this file">${swIntake.drafts.map((x,i)=>`<button type="button" role="tab" aria-selected="${i===swDraftIndex}" data-draft="${i}">${esc(x.supplier||'Supplier '+(i+1))}<small>${x.lines.length} lines</small></button>`).join('')}</div>`:'';
 const f=(k,label,req,type='text',ph='')=>`<label class="sw-f${req?' req':''}"><span>${label}</span><input data-meta="${k}" type="${type}" value="${esc(d[k]||'')}" placeholder="${esc(ph)}"></label>`;
 box.innerHTML=`<div class="sw-draft">${tabs}
 <div class="sw-draft-head"><div><span class="sw-kicker">AI READ · ${esc((swIntake.kind||'').toUpperCase().replace('-',' · '))}</span><h4>Check the quotation details</h4><p>${esc(swIntake.notice||'')}</p></div>${srcUrl?`<a class="sw-btn" href="${srcUrl}" target="_blank" rel="noopener">Open original ↗</a>`:''}</div>
 ${(d.warnings||[]).length?`<div class="sw-note">${d.warnings.map(esc).join('<br>')}</div>`:''}
 <div class="sw-meta-grid">${f('supplier','Supplier',1)}${f('project','Project number',1,'text','e.g. MP0815')}${f('quotationRef','Quotation reference',1)}${f('quotationDate','Quotation date',1,'date')}${f('validUntil','Valid until',0,'date')}${f('origin','Origin',0)}${f('destination','Destination',0)}${f('terms','Terms / remarks',0)}</div>
 <div class="sw-lines-wrap"><table class="sw-lines"><thead><tr><th>#</th><th>Stage</th><th>Fee description</th><th>Container</th><th>Qty</th><th>UOM</th><th>Unit price (RM)</th><th>Total NET (RM)</th><th></th></tr></thead><tbody id="swLineRows">${d.lines.map(swLineRow).join('')}</tbody></table></div>
 <div class="sw-draft-foot"><button type="button" class="sw-btn" id="swAddLine">+ Add line</button><div class="sw-draft-total"><span>Total NET</span><b id="swDraftTotal">RM 0.00</b><small id="swDraftCount"></small></div></div>
 <label class="sw-check"><input type="checkbox" id="swChecked"> I checked every line against the original supplier document</label>
 <div class="sw-draft-actions"><button type="button" class="sw-btn" id="swDiscard">Discard</button><button type="button" class="sw-btn primary" id="swCreate">Create submission for review →</button></div>
 <div class="sw-msg" id="swDraftMsg" role="status"></div></div>`;
 swTotals();
}
function swTotals(){
 const d=swDraft();if(!d)return;
 let sum=0,priced=0;
 $('swLineRows').querySelectorAll('tr').forEach(tr=>{const l=d.lines[Number(tr.dataset.i)];const q=swNum(l.quantity),r=swNum(l.unitPrice);const ok=l.unitPrice!==''&&l.unitPrice!=null&&Number.isFinite(q)&&Number.isFinite(r);tr.querySelector('[data-total]').textContent=ok?fmt(q*r):'—';if(ok){sum+=q*r;priced++}});
 $('swDraftTotal').textContent='RM '+fmt(sum);
 $('swDraftCount').textContent=priced+' of '+d.lines.length+' lines priced';
}
$('swDraft').addEventListener('input',e=>{
 const d=swDraft();if(!d)return;
 const m=e.target.dataset.meta;if(m){d[m]=e.target.value;return}
 const k=e.target.dataset.k,tr=e.target.closest('tr[data-i]');if(!k||!tr)return;
 d.lines[Number(tr.dataset.i)][k]=e.target.value;
 if(k==='quantity'||k==='unitPrice')swTotals();
});
$('swDraft').addEventListener('change',e=>{const d=swDraft();const k=e.target.dataset.k,tr=e.target.closest('tr[data-i]');if(d&&k&&tr)d.lines[Number(tr.dataset.i)][k]=e.target.value});
$('swDraft').addEventListener('click',async e=>{
 const d=swDraft();if(!d)return;
 const tab=e.target.closest('[data-draft]');if(tab){swDraftIndex=Number(tab.dataset.draft);swRenderDraft();return}
 const rm=e.target.closest('[data-remove]');if(rm){d.lines.splice(Number(rm.dataset.remove),1);swRenderDraft();return}
 if(e.target.id==='swAddLine'){d.lines.push({description:'',stage:'',container:'',quantity:1,uom:'UNIT',unitPrice:null,warnings:[]});swRenderDraft();$('swLineRows').lastElementChild?.querySelector('[data-k="description"]')?.focus();return}
 if(e.target.id==='swDiscard'){if(!confirm('Discard this draft? Nothing has been submitted.'))return;swIntake=null;$('swFile').value='';updateUpload();swRenderDraft();msg('');return}
 if(e.target.id==='swCreate'){
  const out=$('swDraftMsg'),problems=[];
  for(const [k,l] of [['supplier','Supplier'],['project','Project number'],['quotationRef','Quotation reference'],['quotationDate','Quotation date']])if(!String(d[k]||'').trim())problems.push(l+' is required');
  if(!d.lines.length)problems.push('Add at least one fee line');
  d.lines.forEach((l,i)=>{const q=swNum(l.quantity),r=swNum(l.unitPrice);if(!String(l.description||'').trim())problems.push(`Line ${i+1}: description`);if(!l.stage)problems.push(`Line ${i+1}: choose a stage`);if(!(q>0))problems.push(`Line ${i+1}: quantity must be more than 0`);if(l.unitPrice===''||l.unitPrice==null||!(r>=0))problems.push(`Line ${i+1}: unit price`);if(!String(l.uom||'').trim())problems.push(`Line ${i+1}: UOM`)});
  if(!$('swChecked').checked)problems.push('Tick the confirmation that you checked the original document');
  if(problems.length){out.textContent='Before submitting: '+problems.slice(0,6).join(' · ')+(problems.length>6?` · +${problems.length-6} more`:'');out.classList.add('is-error');return}
  const doc={schema:'boilermech-supplier-quotation-v1',intake:'document',reviewerCheckedDocument:true,sourceDocument:swIntake.source,supplier:d.supplier.trim(),project:d.project.trim(),quotationRef:d.quotationRef.trim(),quotationDate:d.quotationDate,validUntil:d.validUntil||'',origin:d.origin||'',destination:d.destination||'',terms:d.terms||'',customFields:[],
   lines:d.lines.map(l=>{const q=swNum(l.quantity),r=swNum(l.unitPrice);return {description:String(l.description).trim(),stage:l.stage,container:l.container||'',quantity:q,uom:String(l.uom).trim(),unitPrice:r,total:Math.round(q*r*100)/100,remarks:l.evidence||'',code:l.code||''}})};
  const btn=e.target;btn.disabled=true;btn.textContent='Submitting…';
  try{const res=await api('/api/supplier/submit',doc);swStep(3);
   if(swIntake.drafts.length>1){swIntake.drafts.splice(swDraftIndex,1);swDraftIndex=0;swRenderDraft();msg(`Submission #${res.id} created for ${doc.supplier}. ${swIntake.drafts.length} more supplier(s) in this file to check.`)}
   else{swIntake=null;$('swFile').value='';updateUpload();swRenderDraft();swStep(3);msg(`Submission #${res.id} created — awaiting review. No costs changed until it is approved.`)}
   await load();
  }catch(err){out.textContent=err.message;out.classList.add('is-error');btn.disabled=false;btn.textContent='Create submission for review →'}
 }
});
$('swFile').addEventListener('change',()=>{msg('');updateUpload()});
const drop=$('swDrop');
['dragenter','dragover'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.add('drag')}));
['dragleave','drop'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.remove('drag')}));
drop.addEventListener('drop',e=>{const f=e.dataTransfer?.files?.[0];if(!f)return;const dt=new DataTransfer();dt.items.add(f);$('swFile').files=dt.files;msg('');updateUpload()});
root.addEventListener('click',e=>{if(e.target.closest('[data-sw-upload]')){e.preventDefault();$('swImportSection').scrollIntoView({behavior:'smooth',block:'start'});setTimeout(()=>$('swFile').click(),350)}});
$('swImport').onclick=async()=>{
 const file=$('swFile').files[0];
 if(!file)return;
 if(file.size>25*1024*1024)return msg('File must be under 25 MB.',true);
 $('swFile').disabled=true;$('swImport').disabled=true;
 try{
  if(/\.json$/i.test(file.name)){
   const doc=JSON.parse(await file.text());
   const res=await api('/api/supplier/submit',doc);
   $('swFile').value='';msg('Submission #'+res.id+' imported for review. No costs changed.');await load();return;
  }
  const t0=Date.now();const tick=setInterval(()=>msg(`Reading ${file.name}… ${Math.round((Date.now()-t0)/1000)}s${/\.pdf$/i.test(file.name)?' · OCR on every page':/\.msg$/i.test(file.name)?' · every attachment':/\.(png|jpe?g|webp|bmp|tiff?)$/i.test(file.name)?' · OCR':''}`),500);
  msg(`Reading ${file.name}…`);$('swImport').textContent='Reading…';
  let r,raw;
  try{const resp=await fetch('/api/supplier/extract',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(file.name)},body:file});raw=await resp.text();try{r=JSON.parse(raw)}catch(_){throw Error('Unexpected server response ('+resp.status+')')}if(!resp.ok)throw Error(r.error||'Could not read this file')}
  finally{clearInterval(tick)}
  swIntake=r;swDraftIndex=0;
  const d=r.drafts[0];
  msg(`Found ${r.drafts.reduce((n,x)=>n+x.lines.length,0)} fee line(s)${r.drafts.length>1?' for '+r.drafts.length+' suppliers':''}. Check them below.`);
  swRenderDraft();
  $('swDraft').scrollIntoView({behavior:'smooth',block:'start'});
 }catch(e){msg(e.message,true)}
 finally{$('swFile').disabled=false;$('swImport').textContent='Read quotation';updateUpload()}
};
function show(){document.getElementById('quotationView')?.classList.add('hide');document.body.classList.remove('bm-quotation-active');if(typeof ACTIVE_VIEW!=='undefined')ACTIVE_VIEW='supplier';nav.querySelectorAll('.viewtab').forEach(b=>{b.classList.toggle('active',b.dataset.view==='supplier');b.setAttribute('aria-selected',String(b.dataset.view==='supplier'))});for(const id of ['timelineShell','insightsView','tableView','invoiceView','manageView','aiView','masterListView','stagePills','emptyAll','controlbar'])$(id)?.classList.add('hide');root.classList.remove('hide');load()}
nav.addEventListener('click',e=>{const b=e.target.closest('.viewtab[data-view]');if(!b)return;if(b.dataset.view==='supplier'){e.preventDefault();e.stopImmediatePropagation();show()}else root.classList.add('hide')},true);
if(typeof chooseView==='function'){const prior=chooseView;chooseView=function(x){if(x==='supplier'){show();return}root.classList.add('hide');return prior(x)}}
if(location.protocol==='file:'){
 $('swCount').textContent='Server required';
 $('swRegisterEmpty').innerHTML='<strong>Start BoilerMech to manage submissions</strong><p>Run START_HERE_WINDOWS.bat. You can still edit the offline supplier form here.</p>';
 $('swCompareTable').innerHTML='<p>Supplier comparison is available when the local server is running.</p>';
}else if(!root.classList.contains('hide'))load(); // V136C: load when the page is opened (no 403 noise for users without Supplier access)
})();
