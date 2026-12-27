/* Excel Intelligence follows the same 01 Source / 02 Confirm Context / 03 Review / Import flow as Invoice Intelligence. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const nav=document.querySelector('#bmSideMenu .viewtabs')||document.querySelector('.viewtabs');
const workspace=document.querySelector('.workspace');if(!nav||!workspace)return;
const tab=document.createElement('button');tab.className='viewtab';tab.type='button';tab.dataset.view='land';tab.setAttribute('role','tab');tab.textContent='Excel Import Center';
const invoice=nav.querySelector('[data-view="invoice"]');if(invoice)invoice.insertAdjacentElement('afterend',tab);else nav.appendChild(tab);
const page=document.createElement('section');page.id='landDashboard';page.className='land-dashboard';page.innerHTML=`
<section class="iw-intro land-import-intro"><h2>Excel Import Center</h2><p>Preview worksheets, check the column mapping and review fee records before importing.</p></section>
<div class="iw-metrics land-kpi-strip"><div><small>Worksheets detected</small><b id="landMetricSheets">0</b></div><div><small>Fee candidates</small><b id="landMetricRows">0</b></div><div><small>Needs review</small><b id="landMetricReview">0</b></div><div><small>Imported this session</small><b id="landMetricImported">0</b></div></div>
<div class="iw-two-col land-intake-grid">
<section class="iw-card land-source-card"><div class="iw-card-head"><span class="iw-step">01</span><div><h3>Source document</h3><p>Choose an Excel workbook and press “Analyze workbook”. Nothing is imported until you say so in step 03.</p></div></div>
<label class="iw-drop land-drop" id="landDrop"><input id="landUpload" type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"><span class="iw-upload-icon">↑</span><strong>Drop an Excel workbook here</strong><span>or choose an .xlsx file from your computer</span><em id="landFileLabel">No file selected</em></label>
<div class="iw-action-row land-action-row"><button id="landPreview" class="iw-primary" type="button">Analyze workbook</button><button id="landClear" class="iw-clear-btn" type="button">Clear workbook</button></div>
<div id="landImportStatus" class="iw-status land-status" role="status" aria-live="polite">Select an XLSX workbook to begin. No data is imported automatically.</div></section>
<section class="iw-card land-context-card"><div class="iw-card-head"><span class="iw-step">02</span><div><h3>Check column mapping</h3><p>Confirm the project, supplier, invoice number and route for each worksheet.</p></div></div>
<label class="iw-field"><span>Worksheet to confirm</span><select id="landSheetSelect" disabled><option value="">Analyze a workbook first</option></select></label>
<div id="bmExcelImportContext" class="land-context-empty">Analyze a workbook to view the extracted source fields.</div><div id="landMappingPanel" class="land-mapping-panel" hidden><h4>Which column is what</h4><p>Open a worksheet to see or change its columns, then press “Read again with these columns”. A worksheet with every field on “Not mapped” is left out.</p><div id="landMappingFields"></div><button type="button" class="iw-outline" id="landApplyMapping">Read again with these columns</button><p id="landMappingStatus" role="status"></p></div>
<div class="land-context-actions"><label class="land-check"><input type="checkbox" id="landContextCheck" disabled><span>The supplier, project, invoice and route above are right for this worksheet.</span></label><button id="landConfirmContext" class="iw-outline" type="button" disabled>Confirm worksheet details →</button></div>
<div id="landContextStatus" class="land-context-status" role="status"></div></section>
</div>
<section class="iw-card land-review-card"><div class="iw-card-head"><span class="iw-step">03</span><div><h3>Review invoices & fee records</h3><p>Search the rows, press “Edit” to correct one, then import.</p></div></div>
<div class="land-review-toolbar"><input type="search" id="landSearchRows" placeholder="Find project, invoice, supplier, route, DO, size…" disabled><select id="landReviewSheet" disabled><option value="">Select a worksheet</option></select><span id="landReviewCount"></span></div>
<div id="landImportPreview" class="land-preview-grid"><div class="land-empty-review">Confirm worksheet details in Step 02 before reviewing fee candidates.</div></div>
<div class="land-pagination"><button type="button" id="landPrev" class="iw-outline" disabled>Previous</button><span id="landPageStatus"></span><button type="button" id="landNext" class="iw-outline" disabled>Next</button></div>
<div class="land-final-approval"><label class="land-check"><input type="checkbox" id="landReviewCheck"><span>I checked the rows. Import all of the confirmed worksheets.</span></label><button id="landConfirm" class="iw-primary" type="button" disabled>Import confirmed Excel fees →</button></div>
<div class="land-note">An empty amount or date stays empty. Lorry tonnage (T) is the size of the lorry, not the weight of the cargo.</div>
</section>
<div id="landEditOverlay" class="land-edit-overlay" hidden><section class="land-edit-dialog" role="dialog" aria-modal="true" aria-labelledby="landEditTitle"><div class="land-edit-head"><div><h3 id="landEditTitle">Correct this row</h3><p id="landEditSource"></p></div><button type="button" id="landEditClose" class="iw-outline" aria-label="Close editor">×</button></div><div class="land-edit-grid" id="landEditFields"></div><div class="land-edit-actions"><button id="landEditCancel" class="iw-outline" type="button">Cancel</button><button id="landEditSave" class="iw-primary" type="button">Save correction</button></div><div id="landEditStatus" role="status"></div><p class="land-edit-note">What was in the file and what you typed are both kept in the history.</p></section></div>
<section class="iw-card land-library-card"><div class="iw-card-head"><span class="iw-step">04</span><div><h3>Excel source library</h3><p>The workbooks that were imported. Download the original here.</p></div></div><div id="bmExcelLibraryList">Loading library…</div></section>`;
workspace.appendChild(page);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>v===null||v===undefined||v===''?'Not recorded':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const pct=n=>Number(n).toLocaleString('en-MY');
const many=(n,one,more)=>pct(n)+' '+(Number(n)===1?one:more||one+'s');
let active=false,hash='',preview=null,stagedSpecs=null,confirmed=new Set(),sheet='',reviewSheet='',search='',pageNo=0,imported=0,busy=false;
const PAGE_SIZE=25;
const EDIT_FIELDS=[['project_no','Project Number','text'],['invoice_no','Invoice Number','text'],['do_no','DO Number','text'],['supplier','Supplier','text'],['origin_company','Origin company','text'],['origin','Origin','text'],['destination_company','Destination company','text'],['destination','Destination','text'],['lorry_type','Lorry type','text'],['tonnage_t','Vehicle tonnage (T)','number'],['length_ft_numeric','Vehicle length (FT)','number'],['lorry_no','Lorry number','text'],['delivery_date','Delivery Date','date'],['invoice_date','Invoice Date','date'],['quote_rm','Quoted RM','number'],['invoice_rm','Invoice NET RM','number'],['sst_rm','SST RM','number'],['total_rm','Gross Total RM','number'],['distance_km','Distance KM','number'],['fee_description','Fee Description','text'],['quantity','Quantity','number'],['uom','Billing UOM','text'],['unit_price','Unit Price RM','number'],['equipment','Equipment','text'],['source_basis','Actual / Quoted','select']].map(x=>x.length===2?[x[0],x[1],'text']:x);
let editing=null;
async function api(url,options){let r;try{r=await fetch(url,options)}catch(e){throw Error('No connection to the server. Check your internet connection and try again. The Excel file has NOT been imported.')}let j;try{j=await r.json()}catch(e){throw Error('Server returned an unexpected response (HTTP '+r.status+'). Reload the page and try again.')}if(!r.ok||!j.ok)throw Error(j.error||`HTTP ${r.status}`);return j}
function status(message,isError=false){const el=$('landImportStatus');el.textContent=message;el.classList.toggle('is-error',isError)}
function setMetrics(){const names=Object.keys(preview?.sheets||{});const rows=names.reduce((n,k)=>n+Number(preview.sheets[k]?.rows||0),0);const missing=names.reduce((n,k)=>n+Number(preview.sheets[k]?.summary?.missing_amount||0),0);$('landMetricSheets').textContent=pct(names.length);$('landMetricRows').textContent=pct(rows);$('landMetricReview').textContent=pct(missing);$('landMetricImported').textContent=pct(imported)}
function reset(message='Select an XLSX workbook to begin. No data is imported automatically.'){
 hash='';preview=null;stagedSpecs=null;$('landMappingPanel').hidden=true;confirmed=new Set();sheet='';reviewSheet='';search='';pageNo=0;busy=false;
 $('landConfirm').disabled=true;$('landConfirmContext').disabled=true;$('landContextCheck').disabled=true;$('landContextCheck').checked=false;$('landReviewCheck').disabled=true;$('landReviewCheck').checked=false;
 $('landSheetSelect').innerHTML='<option value="">Analyze a workbook first</option>';$('landSheetSelect').disabled=true;
 $('landReviewSheet').innerHTML='<option value="">Select a worksheet</option>';$('landReviewSheet').disabled=true;
 $('landSearchRows').value='';$('landSearchRows').disabled=true;$('bmExcelImportContext').innerHTML='<div class="land-context-empty">Analyze a workbook to view the extracted source fields.</div>';
 $('landContextStatus').textContent='';$('landImportPreview').innerHTML='<div class="land-empty-review">Confirm worksheet details in Step 02 before reviewing fee candidates.</div>';
 $('landReviewCount').textContent='';$('landPageStatus').textContent='';$('landPrev').disabled=true;$('landNext').disabled=true;setMetrics();status(message);
}
function applySourceFile(file){$('landFileLabel').textContent=file?file.name:'No file selected';reset(file?'Workbook selected. Click Analyze workbook to inspect the source.':'Select an XLSX workbook to begin. No data is imported automatically.');if(location.protocol==='file:'){status('OFFLINE VIEW: Excel/PDF Import requires the Python server. Close this file:// tab, double-click START_HERE_WINDOWS.bat, then use http://127.0.0.1:18765 . Your workbook has NOT been imported.',true)}}
function markChanged(){confirmed.clear();$('landContextCheck').checked=false;$('landReviewCheck').checked=false;$('landReviewCheck').disabled=true;$('landConfirm').disabled=true}
function textField(label,value){return `<div class="land-context-field"><small>${esc(label)}</small><strong>${esc(value||'Not recorded')}</strong></div>`}
const MAPPABLE=[['project_no','Project No'],['invoice_no','Invoice No'],['basis','Actual / Quoted'],['supplier','Supplier'],['fee_description','Fee Description'],['quantity','Quantity'],['uom','UOM'],['unit_price','Unit Price'],['invoice_rm','Invoice NET'],['quote_rm','Quotation Amount'],['sst_rm','SST'],['total_rm','Gross Total'],['invoice_date','Invoice Date'],['origin','Origin / POL'],['destination','Destination / POD'],['equipment','Container / Equipment'],['tonnage_t','Lorry Ton'],['length_ft_numeric','Length FT'],['lorry_type','Vehicle Type'],['do_no','Delivery Order']];
function showMapping(){
 const panel=$('landMappingPanel');if(!stagedSpecs){panel.hidden=true;return}
 panel.hidden=false;const items=Object.entries(stagedSpecs);
 $('landMappingFields').innerHTML=items.map(([name,spec])=>{const n=Object.keys(spec.mapping||{}).length;return `<details class="land-mapping-sheet"${preview||!n&&items.some(([,x])=>Object.keys(x.mapping||{}).length)?'':' open'}><summary><b>${esc(name)}</b> · headings in row ${esc(spec.header_row)} · ${n?many(n,'column')+' recognised':'no fee columns, left out'}</summary><div class="land-mapping-grid">${MAPPABLE.map(([key,label])=>`<label>${label}<select data-map-sheet="${esc(name)}" data-map-key="${key}"><option value="">Not mapped</option>${Object.entries(spec.headers||{}).map(([idx,title])=>`<option value="${esc(idx)}" ${String(spec.mapping?.[key]||'')===String(idx)?'selected':''}>${esc(idx)} · ${esc(title)}</option>`).join('')}</select></label>`).join('')}</div></details>`}).join('');
}
$('landApplyMapping').addEventListener('click',async()=>{if(!hash||!stagedSpecs)return;
 const copy=JSON.parse(JSON.stringify(stagedSpecs));for(const entry of Object.values(copy))entry.mapping={};
 for(const el of $('landMappingFields').querySelectorAll('select[data-map-sheet]'))if(el.value)copy[el.dataset.mapSheet].mapping[el.dataset.mapKey]=el.value;
 const btn=$('landApplyMapping');btn.disabled=true;$('landMappingStatus').textContent='Reading…';
 try{const j=await api('/api/land/remap',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sha256:hash,mapping:copy})});preview=j;stagedSpecs=j.mapping_specs;confirmed.clear();sheet=Object.keys(j.sheets)[0]||'';$('landSheetSelect').innerHTML=Object.keys(j.sheets).map(n=>`<option value="${esc(n)}">${esc(n)}</option>`).join('');$('landSheetSelect').disabled=!sheet;$('landSheetSelect').value=sheet;setMetrics();showMapping();contextView();renderRows();$('landMappingStatus').textContent='Read again. Now confirm each worksheet below.';status(ready(j));}
 catch(e){$('landMappingStatus').textContent=e.message;status(e.message,true)}finally{btn.disabled=false}
});
const dayOf=v=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(String(v||''));return m?m[3]+'/'+m[2]+'/'+m[1]:String(v||'')},whenOf=v=>{const d=new Date(v);return isNaN(d)?String(v||''):d.toLocaleString('en-GB',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const BASIS={ACTUAL:'invoiced',QUOTED:'quoted',UNVERIFIED:'invoiced or quoted?'};
const ready=j=>{const names=Object.keys(j.sheets||{});return many(names.reduce((n,k)=>n+Number(j.sheets[k].rows||0),0),'row')+' found on '+many(names.length,'worksheet')+'. Check '+(names.length===1?'it':'each one')+' in step 02 and confirm.'+((j.warnings||[]).length?' Note: '+j.warnings.join('; ')+'.':'')};
function contextView(){if(!preview||!sheet)return;
 const entry=preview.sheets[sheet],rows=entry.records||[],meta=entry.summary||{},example=rows[0]||{},approved=confirmed.has(sheet);const feeMode=rows.some(r=>r.fee_description);
 $('bmExcelImportContext').innerHTML=`<div class="land-context-grid">${textField('Workbook',preview.filename)}${textField('Worksheet',sheet)}${textField('Source fee candidates',pct(entry.rows))}${textField('Detected suppliers',`${pct(meta.supplier_count||0)} · ${(meta.suppliers||[]).slice(0,4).join(', ')}`)}${textField('Detected projects',`${pct(meta.project_count||0)} · ${(meta.projects||[]).slice(0,5).join(', ')}`)}${textField('Invoice number example',example.invoice_no||'Not recorded')}${textField('Origin company / location',[example.origin_company,example.origin].filter(Boolean).join(' · '))}${textField('Destination company / location',[example.destination_company,example.destination].filter(Boolean).join(' · '))}${feeMode?textField('Detected fee',example.fee_description||'Needs review')+textField('Quantity / UOM',[example.quantity,example.uom].filter(x=>x!==null&&x!==undefined).join(' · '))+textField('Unit price',money(example.unit_price)):textField('Transport type / tonnage / length',[example.lorry_type,example.tonnage_t==null?'':example.tonnage_t+'T',example.length_ft_numeric==null?'':example.length_ft_numeric+'FT'].filter(Boolean).join(' · '))}${textField('Without an amount',many(meta.missing_amount||0,'row'))}${textField('Without an invoice date',many(meta.missing_invoice_date||0,'row'))}</div>`;
 $('landContextCheck').disabled=approved;$('landContextCheck').checked=approved;$('landConfirmContext').disabled=approved;
 $('landConfirmContext').textContent=approved?'Worksheet details confirmed':'Confirm worksheet details →';
 $('landContextStatus').textContent=approved?`Confirmed (${confirmed.size} of ${Object.keys(preview.sheets).length}).`:'Compare with your Excel file, then confirm this worksheet to see its rows.';
}
/* 1C89: a comma is the next thing looked for ("sample co, j-12") — every part must be found; the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
function renderRows(){if(!preview)return;
 const names=Object.keys(preview.sheets),allowed=names.filter(name=>confirmed.has(name));
 $('landReviewSheet').disabled=!allowed.length;$('landSearchRows').disabled=!allowed.length;$('landReviewCheck').disabled=false;
 if(!allowed.includes(reviewSheet))reviewSheet=allowed[0]||'';
 $('landReviewSheet').innerHTML=allowed.map(name=>`<option value="${esc(name)}">${esc(name)}</option>`).join('')||'<option value="">Confirm worksheet details first</option>';
 $('landReviewSheet').value=reviewSheet;
 const all=preview.sheets[reviewSheet]?.records||[];
 const q=search.trim().toUpperCase();const filtered=q?all.filter(row=>tm([row.project_no,row.invoice_no,row.do_no,row.supplier,row.origin,row.origin_company,row.destination,row.destination_company,row.lorry_type,row.tonnage_t,row.length_ft_numeric,row.lorry_no,row.fee_description,row.equipment,row.uom],q)):all;
 const pages=Math.max(1,Math.ceil(filtered.length/PAGE_SIZE));pageNo=Math.min(pageNo,pages-1);
 const visible=filtered.slice(pageNo*PAGE_SIZE,(pageNo+1)*PAGE_SIZE);const feeMode=all.some(r=>r.fee_description);
 const feeHead=feeMode?'<th>Fee Description</th><th>Qty / UOM / Rate</th>':'<th>DO / Vehicle</th>';
 const feeCells=r=>feeMode?`<td><b>${esc(r.fee_description||'Needs fee description')}</b><small>${esc([r.equipment,BASIS[r.source_basis]||r.source_basis].filter(Boolean).join(' · '))}</small></td><td><b>${esc(r.quantity??'—')} ${esc(r.uom||'')}</b><small>${r.unit_price==null?'Unit rate not supplied':money(r.unit_price)}</small></td>`:`<td><b>${esc(r.do_no||'—')}</b><small>${esc([r.lorry_type,r.tonnage_t==null?'':r.tonnage_t+'T',r.length_ft_numeric==null?'':r.length_ft_numeric+'FT'].filter(Boolean).join(' · ')||'Not recorded')}</small></td>`;
 $('landReviewCount').textContent=reviewSheet?`${pct(filtered.length)} / ${pct(all.length)} rows`:'No worksheet confirmed';
 $('landPageStatus').textContent=reviewSheet?`Page ${pageNo+1} / ${pages}`:'';
 $('landPrev').disabled=!reviewSheet||pageNo===0;$('landNext').disabled=!reviewSheet||pageNo+1>=pages;
 $('landImportPreview').innerHTML=!reviewSheet?'<div class="land-empty-review">Confirm each worksheet in Step 02 to unlock its fee records.</div>':`<div class="land-preview-summary"><strong>${esc(reviewSheet)}</strong><span>${many(all.length,'row')}${preview.sheets[reviewSheet].summary?.missing_amount?' · '+many(preview.sheets[reviewSheet].summary.missing_amount,'row')+' without an amount':''}${feeMode&&all.some(r=>r.source_basis==='UNVERIFIED')?' · '+many(all.filter(r=>r.source_basis==='UNVERIFIED').length,'row')+' without an invoice number: not counted as invoiced':''}</span></div><div class="land-review-scroll"><table class="land-review-table"><thead><tr><th>Excel row</th><th>Project / Invoice</th><th>Supplier / route</th>${feeHead}<th>Invoice date</th><th>NET (RM)</th><th>Review</th></tr></thead><tbody>${visible.map(r=>`<tr><td>${esc(r.source_row)}</td><td><b>${esc(r.project_no||'—')}</b><small>${esc(r.invoice_no||'—')}</small></td><td><b>${esc(r.supplier||'—')}</b><small>${esc([r.origin_company,r.origin].filter(Boolean).join(', ')||'—')} → ${esc([r.destination_company,r.destination].filter(Boolean).join(', ')||'—')}</small></td>${feeCells(r)}<td>${esc(dayOf(r.invoice_date)||'Not recorded')}</td><td class="land-money">${money(r.invoice_rm)}</td><td><button class="land-edit-row" type="button" data-edit-row="${esc(r.source_row)}" data-edit-sheet="${esc(reviewSheet)}">Edit</button>${r._corrected?'<span class="land-corrected">Corrected</span>':''}</td></tr>`).join('')}</tbody></table></div>`;
 $('landConfirm').disabled=busy||confirmed.size!==names.length||!$('landReviewCheck').checked;
}
function openEdit(sheetName,sourceRow){
 const rec=preview?.sheets[sheetName]?.records?.find(x=>Number(x.source_row)===Number(sourceRow));if(!rec)return;
 editing={sheet:sheetName,row:Number(sourceRow),record:rec};
 $('landEditSource').textContent=`${sheetName}, row ${sourceRow} of the Excel file. Only the import changes, not your file.`;
 $('landEditFields').innerHTML=EDIT_FIELDS.map(([key,label,type])=>`<label class="land-edit-field"><span>${esc(label)}</span>${type==='select'?`<select data-edit-field="${key}">${['UNVERIFIED','ACTUAL','QUOTED'].map(v=>`<option value="${v}" ${String(rec[key]||'UNVERIFIED')===v?'selected':''}>${v}</option>`).join('')}</select>`:`<input data-edit-field="${key}" type="${type}" ${type==='number'?'step="any"':''} maxlength="250" value="${esc(rec[key]??'')}">`}</label>`).join('');
 $('landEditStatus').textContent='';$('landEditOverlay').hidden=false;
}
function closeEdit(){$('landEditOverlay').hidden=true;editing=null;}
$('landImportPreview').addEventListener('click',ev=>{const b=ev.target.closest('[data-edit-row]');if(b)openEdit(b.dataset.editSheet,b.dataset.editRow)});
$('landEditClose').onclick=closeEdit;$('landEditCancel').onclick=closeEdit;
$('landEditOverlay').addEventListener('click',ev=>{if(ev.target===$('landEditOverlay'))closeEdit()});
document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&!$('landEditOverlay').hidden){ev.preventDefault();closeEdit()}});   // V1C·6: Esc closes the review dialog
$('landEditSave').onclick=async()=>{
 if(!editing||!hash||busy)return;
 const fields=[...$('landEditFields').querySelectorAll('[data-edit-field]')];
 const patches=fields.filter(el=>String(el.value??'').trim()!==String(editing.record[el.dataset.editField]??'').trim());
 if(!patches.length){closeEdit();return}
 $('landEditSave').disabled=true;$('landEditStatus').textContent='Saving…';
 try{
   const modified={};
   for(const field of patches){
     const key=field.dataset.editField;
     const ans=await api('/api/land/edit-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sha256:hash,sheet:editing.sheet,row:editing.row,field:key,value:field.value})});
     modified[key]=ans.value;
   }
   const summary=preview.sheets[editing.sheet].summary||{};
   if(Object.prototype.hasOwnProperty.call(modified,'invoice_rm')){
     const wasMissing=editing.record.invoice_rm==null||editing.record.invoice_rm==='';
     const nowMissing=modified.invoice_rm==null||modified.invoice_rm==='';
     summary.missing_amount=Math.max(0,Number(summary.missing_amount||0)+(nowMissing?1:0)-(wasMissing?1:0));
   }
   if(Object.prototype.hasOwnProperty.call(modified,'invoice_date')){
     summary.missing_invoice_date=Math.max(0,Number(summary.missing_invoice_date||0)+(modified.invoice_date?0:1)-(editing.record.invoice_date?0:1));
   }
   Object.assign(editing.record,modified);editing.record._corrected=true;
   setMetrics();
   // Context approval is invalid after modifying previously reviewed values.
   confirmed.delete(editing.sheet);$('landReviewCheck').checked=false;
   sheet=editing.sheet;reviewSheet=editing.sheet;
   $('landSheetSelect').value=sheet;contextView();renderRows();
   status(`${many(patches.length,'correction')} saved in ${editing.sheet}, row ${editing.row}. Confirm this worksheet again before the import.`);
   closeEdit();
 }catch(err){$('landEditStatus').textContent='Not saved: '+err.message}
 finally{$('landEditSave').disabled=false}
};
async function loadLibrary(){try{const j=await api('/api/excel-library/files');$('bmExcelLibraryList').innerHTML=j.files?.length?j.files.map(f=>`<div class="land-library-item"><div><strong>${esc(f.filename)}</strong><small>${esc(f.imported_at?'Imported '+whenOf(f.imported_at):'')}</small></div><a class="land-btn" href="/api/excel-library/file?sha=${encodeURIComponent(f.sha)}">Open / Download Excel</a></div>`).join(''):'<p>No imported workbook in the source library yet.</p>'}catch(e){$('bmExcelLibraryList').textContent='Source library unavailable: '+e.message}}
function show(){if(location.protocol==='file:')status('Offline read-only mode. To import Excel or scan PDF, double-click START_HERE_WINDOWS.bat and open http://127.0.0.1:18765 .',true);else loadLibrary();active=true;workspace.classList.add('land-active');document.body.classList.add('land-active');nav.querySelectorAll('.viewtab').forEach(b=>{b.classList.toggle('active',b===tab);b.setAttribute('aria-selected',String(b===tab))});page.classList.add('visible');const heading=document.querySelector('.workspace-heading h2');if(heading)heading.textContent='Excel Import Center';for(const id of ['supplierWorkflowView','masterListView','mlRoot'])$(id)?.classList.add('hide')}
function hide(){active=false;workspace.classList.remove('land-active');document.body.classList.remove('land-active');page.classList.remove('visible')}
// V1C·16: another view that takes the click first (Packing List) closes this page through BMLandView.hide
window.BMLandView={show,hide,isActive:()=>active};
document.addEventListener('click',ev=>{const button=ev.target.closest('.viewtab[data-view]');if(!button||!nav.contains(button))return;if(button===tab){ev.preventDefault();ev.stopImmediatePropagation();show()}else if(active)hide()},true);
$('landUpload').addEventListener('change',()=>applySourceFile($('landUpload').files?.[0]));
$('landClear').addEventListener('click',()=>{$('landUpload').value='';applySourceFile(null)});
$('landPreview').addEventListener('click',async()=>{if(location.protocol==='file:'){status('This is an offline HTML page, not the import server. Open START_HERE_WINDOWS.bat in the system folder and browse to http://127.0.0.1:18765 before selecting your workbook. No data has been imported.',true);return}const f=$('landUpload').files?.[0];if(!f){status('Choose an XLSX workbook first.',true);return}reset('Reading workbook…');busy=true;$('landPreview').disabled=true;
 try{const j=await api('/api/land/preview',{method:'POST',headers:{'Content-Type':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','X-Original-Filename':encodeURIComponent(f.name)},body:f});
  preview=j;hash=j.sha256;stagedSpecs=j.mapping_mode==='review-required'?j.mapping_specs:null;const names=Object.keys(j.sheets||{});if(!names.length||!names.every(name=>Array.isArray(j.sheets[name].records)))throw Error('No reviewable Excel fee records returned');
  sheet=names[0];$('landSheetSelect').innerHTML=names.map(n=>`<option value="${esc(n)}">${esc(n)}</option>`).join('');$('landSheetSelect').disabled=false;$('landSheetSelect').value=sheet;
  setMetrics();showMapping();contextView();renderRows();status(ready(j));
 }catch(e){
  try{const fallback=await api('/api/land/inspect',{method:'POST',headers:{'Content-Type':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','X-Original-Filename':encodeURIComponent(f.name)},body:f});hash=fallback.sha256;stagedSpecs=fallback.mapping_specs;showMapping();status('The headings of this workbook are not known yet. Choose which column is what in step 02, then press “Read again with these columns”.',true)}
  catch(other){reset((/no table with headings|not an Excel workbook/.test(e.message)?e.message:other.message)+' Nothing was imported.');$('landImportStatus').classList.add('is-error')}
 }finally{busy=false;$('landPreview').disabled=false}
});
$('landSheetSelect').addEventListener('change',e=>{sheet=e.target.value;contextView()});
$('landConfirmContext').addEventListener('click',()=>{if(!hash||!sheet||!$('landContextCheck').checked)return;confirmed.add(sheet);$('landReviewCheck').checked=false;contextView();renderRows();status(`“${sheet}” confirmed (${confirmed.size} of ${Object.keys(preview.sheets).length}). ${confirmed.size===Object.keys(preview.sheets).length?'Now check the rows in step 03.':'Choose the next worksheet.'}`)});
$('landContextCheck').addEventListener('change',()=>{$('landConfirmContext').disabled=!$('landContextCheck').checked});
$('landReviewSheet').addEventListener('change',e=>{reviewSheet=e.target.value;pageNo=0;renderRows()});
$('landSearchRows').addEventListener('input',e=>{search=e.target.value;pageNo=0;renderRows()});
$('landPrev').addEventListener('click',()=>{pageNo=Math.max(0,pageNo-1);renderRows()});
$('landNext').addEventListener('click',()=>{pageNo++;renderRows()});
$('landReviewCheck').addEventListener('change',()=>{if($('landReviewCheck').checked&&confirmed.size!==Object.keys(preview?.sheets||{}).length){$('landReviewCheck').checked=false;const pending=Object.keys(preview?.sheets||{}).filter(n=>!confirmed.has(n));status('Before importing, confirm these worksheets in Step 02: '+pending.join(', '),true);$('landSheetSelect').value=pending[0]||'';sheet=pending[0]||'';contextView();$('landContextCheck').focus();}renderRows()});
$('landConfirm').addEventListener('click',async()=>{if(!hash||!preview||busy||confirmed.size!==Object.keys(preview.sheets).length||!$('landReviewCheck').checked)return;
 if(!confirm('Import '+many(Object.values(preview.sheets).reduce((n,x)=>n+Number(x.rows||0),0),'row')+'? Rows that are already there are updated, not added twice.'))return;
 busy=true;$('landConfirm').disabled=true;status('Importing reviewed workbook…');try{const j=await api('/api/land/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sha256:hash,reviewed:true})});imported+=Number(j.inserted||0)+Number(j.updated||0);setMetrics();const done=`Imported: ${j.inserted} added, ${j.updated} updated, ${j.unchanged} already the same.`;status(done);try{sessionStorage.setItem('bm_land_done',JSON.stringify({at:Date.now(),done,n:imported}))}catch(_){}window.location.reload()}catch(e){status('Not imported: '+e.message,true);busy=false;renderRows()}
});
// 1D21: the page is read again after an import — its result was gone before anybody could read it
try{const x=JSON.parse(sessionStorage.getItem('bm_land_done')||'null');sessionStorage.removeItem('bm_land_done');if(x&&Date.now()-x.at<120000){const t=setInterval(()=>{if(!document.body.classList.contains('bm-boot-ready'))return;clearInterval(t);tab.click();imported=Number(x.n)||0;setMetrics();status(x.done+' They are in Journey, Insights and the Data Table.')},150);setTimeout(()=>clearInterval(t),20000)}}catch(_){}
})();
