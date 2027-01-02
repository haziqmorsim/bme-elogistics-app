/* Isolated Invoice Intelligence workbench. Other website views and data are not rewritten. */
(()=>{'use strict';
const root=document.getElementById('invoiceView'); if(!root)return;
const $=id=>document.getElementById(id), esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const serviceMap=typeof SERVICES==='object'?SERVICES:{};
const codeOptions=code=>'<option value="">Choose Service Code / Stage</option>'+Object.entries(serviceMap).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>`<option value="${esc(k)}" ${code===k?'selected':''}>${esc(k)} · ${esc(v)}</option>`).join('');
const amt=n=>n==null||n===''?'Not recorded':'RM '+Number(n).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const dec=n=>{if(n==null||n==='')return null; const f=Number(n);return Number.isFinite(f)&&f>=0?Math.round(f*100)/100:null};
const dateISO=v=>{if(!v)return '';let m=String(v).trim().match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);if(!m)return null;const y=+m[3],mm=+m[2],d=+m[1],dt=new Date(Date.UTC(y,mm-1,d));return dt.getUTCFullYear()===y&&dt.getUTCMonth()===mm-1&&dt.getUTCDate()===d?`${m[3]}-${String(mm).padStart(2,'0')}-${String(d).padStart(2,'0')}`:null};
// 1D21: "1 fee line", "2 fee lines"; the fields by their names on the page (the messages said "Invalid invoiceDate", "dest required")
const many=(n,one,more)=>n+' '+(n===1?one:more||one+'s');
const NAME={invoiceDate:'Invoice date',serviceDate:'Service date',deliveryDate:'Delivery date',arrivalDate:'Arrival date',shipmentWeightKg:'Weight',shipmentVolumeM3:'Volume',shipmentPackageCount:'Packages',shipment:'Project Number',origin:'Origin',dest:'Destination'};
const DATES=['invoiceDate','serviceDate','deliveryDate','arrivalDate'],fullDates=x=>{for(const k of DATES){const i=x[k]?dateISO(x[k]):'';if(i)x[k]=i.slice(8)+'/'+i.slice(5,7)+'/'+i.slice(0,4)}return x};   // 5/1/2027 → 05/01/2027, as it is kept
const notDate=(k,v)=>`${NAME[k]}: “${v}” is not a date, please write it as 05/01/2026`;
// OCR candidate safety: PDF headings like '(TYPE)' are not equipment codes.
const equipmentValue=v=>{const raw=String(v??'').trim().toUpperCase();if(!raw||/^[\s([{]*(?:TYPE|CONTAINER TYPE|EQUIPMENT|SIZE|TBD|TBA|N\/?A|NIL|UNKNOWN)[\s)\]}]*$/i.test(raw))return '';return raw;};
const field=(title,k,v,placeholder='',cls='',mark='')=>`<label class="iw-field ${cls}${mark?' iw-doubt':''}"><span>${esc(title)}${mark?`<em class="iw-check-tag" title="${esc(mark)}">Check</em>`:''}</span><input data-doc-field="${esc(k)}" value="${esc(v??'')}" placeholder="${esc(placeholder)}"></label>`;
const lineField=(title,k,v,i,j,cls='',type='text')=>`<label class="iw-field ${cls}"><span>${esc(title)}</span>${k==='description'?`<textarea rows="3" style="width:100%;min-height:82px;resize:vertical" data-line-field="${i}:${j}:${k}" placeholder="Full description from source PDF">${esc(v??'')}</textarea>`:`<input type="${type}" data-line-field="${i}:${j}:${k}" value="${esc(v??'')}" placeholder="${k.includes('Date')?'DD/MM/YYYY':''}">`}</label>`;
let scan=null, sourceFile=null, sourceURL='', scanning=false, importedThisSession=0;
let scanGeneration=0, pendingScanController=null;
let lastImport=null, isImporting=false;
const savedTargetKey='bm_invoice_import_navigation_v1';
// Header approval is tied to an exact snapshot. Any edit invalidates it.
const HEADER_FIELDS=['supplier','supplierShort','invoiceRef','invoiceDate','serviceDate','deliveryDate','arrivalDate','shipment','origin','dest','container','basis','shipmentWeightKg','shipmentVolumeM3','shipmentPackageCount','invoiceTerms','invoiceTermType'];
const headerSnapshot=doc=>Object.fromEntries(HEADER_FIELDS.map(k=>[k,String(doc[k]??'').trim()]));
const signature=doc=>JSON.stringify(headerSnapshot(doc));
const isHeaderConfirmed=doc=>!!doc.headerConfirmed&&doc.headerApprovalSignature===signature(doc);
function invalidateHeader(doc){
 doc.headerConfirmed=false;doc.headerApprovalSignature='';
 for(const fee of (doc.fees||[]))fee.confirmed=false;
}
function headerValidation(doc){
 const errors=[];
 if(!String(doc.supplier||'').trim())errors.push('Supplier is required');
 if(!String(doc.invoiceRef||'').trim())errors.push('Invoice number is required');
 if(doc.basis!=='ACTUAL')doc.basis='ACTUAL';
 for(const k of ['invoiceDate','serviceDate','deliveryDate','arrivalDate'])if(doc[k]&&dateISO(doc[k])===null)errors.push(notDate(k,doc[k]));
 for(const k of ['shipmentWeightKg','shipmentVolumeM3','shipmentPackageCount']){if(doc[k]!==''&&doc[k]!=null&&(!Number.isFinite(Number(doc[k]))||Number(doc[k])<=0))errors.push(NAME[k]+': type a number, or leave it empty');}
 if(doc.container && !equipmentValue(doc.container))errors.push('Container: “'+doc.container+'” is not a type, clear it or type the right one');
 if(doc.invoiceTerms && !['Payment','Delivery','Other'].includes(doc.invoiceTermType))errors.push('Choose what the terms are: payment, delivery or other (under “More invoice details”)');
 if(alreadyThere(doc.invoiceRef).length&&!doc.allowExisting)errors.push('An invoice with this number is already recorded. To add fees to it, tick “Add missing fees to an existing invoice” in Section 03');
 return errors;
}

/* 1C86: pages that are not invoices (quotation, delivery order, PR, return note, job report, lorry checklist) are left out — say which */
function otherPagesNote(r){const o=(r&&r.otherPages)||[];if(!o.length)return '';const by={};o.forEach(x=>{(by[x.kind]=by[x.kind]||[]).push(x.page)});
 const span=a=>{a=a.slice().sort((x,y)=>x-y);const out=[];for(let i=0;i<a.length;){let j=i;while(j+1<a.length&&a[j+1]===a[j]+1)j++;out.push(i===j?a[i]:a[i]+'–'+a[j]);i=j+1}return out.join(', ')};
 return '; '+many(o.length,'page is not an invoice and was','pages are not invoices and were')+' left out ('+Object.entries(by).map(([k,v])=>k.toLowerCase()+': p. '+span(v)).join('; ')+')'}
function status(message,bad=false){$('iwStatus').textContent=message;$('iwStatus').classList.toggle('is-error',bad)}
function allSaved(){return typeof RECORDS!=='undefined'&&Array.isArray(RECORDS)?RECORDS:[];}
function alreadyThere(ref){return allSaved().filter(r=>String(r.invoiceRef||'').trim().toUpperCase()===String(ref||'').trim().toUpperCase())}
/* 1C86: the trip is also a row of the Excel land register — the invoice counts, that row is left out of Journey */
function excelRowNote(f){if(!f||!f.excelRowId)return '';return `<div class="iw-warning iw-history${f.excelRowSame?' is-same':''}"><b>${f.excelRowSame?'Also in the Excel land register':'In the Excel land register with another amount'}</b> · ${esc(f.excelRowNote||'')} · Journey will count this invoice line, not that row.</div>`}
function totals(doc){const vals=doc.fees.filter(f=>f.netRM!==null&&f.netRM!=='');return {lines:doc.fees.length,priced:vals.length,net:vals.reduce((s,f)=>s+Number(f.netRM||0),0),approved:doc.fees.filter(f=>f.confirmed).length};}
// The visible Import Context is the editable header for the SELECTED invoice only.
const CONTEXT_FIELDS={shipment:'iwShipment',supplier:'iwSupplier',invoiceRef:'iwInvoiceRef',origin:'iwOrigin',dest:'iwDest',invoiceDate:'iwInvoiceDate',serviceDate:'iwServiceDate',deliveryDate:'iwDeliveryDate',arrivalDate:'iwArrivalDate',container:'iwContainer',shipmentWeightKg:'iwShipmentWeightKg',shipmentVolumeM3:'iwShipmentVolumeM3',shipmentPackageCount:'iwShipmentPackageCount',basis:'iwBasis',invoiceTerms:'iwInvoiceTerms',invoiceTermType:'iwInvoiceTermType'};
let selectedInvoice=0;
function currentInvoice(){return scan?.invoices?.[selectedInvoice]||null;}
function updateContextStatus(){
 const doc=currentInvoice(), el=$('iwContextApprovalStatus'),btn=$('iwConfirmContext');if(!el||!btn)return;
 $('iwContextFields').hidden=!doc;
 $('iwContextEmpty').hidden=!!doc;
 const ok=!!doc&&isHeaderConfirmed(doc),done=!!doc?._imported;
 el.classList.toggle('ok',ok);
 el.innerHTML=done?'<b>Imported</b><span>This invoice is in the records. Scan the next one above.</span>':ok?'<b>Invoice Details Confirmed</b><span>Now check and approve each fee in Section 03.</span>' : doc ? '<b>Invoice details not confirmed</b><span>Check the details against the original PDF.</span>' : '<b>Awaiting invoice scan</b><span>Confirm the details after scanning.</span>';
 btn.disabled=!doc||done;
 btn.textContent=done?'Imported':ok?'Invoice Details Confirmed':'Confirm Invoice Details →';
}
/* V1C·21: the handwritten PROJ NO. cell of the INVOICE CERTIFICATION stamp, next to the Project Number field. */
function stampMarkup(doc){const st=doc?.projectStamp;const src=doc?.projectSource||'';
 if(!st)return src&&src!=='not found'?`<span>Project number: ${esc(src)}</span>`:'';
 const conf={high:'read from the handwriting ✓',printed:'matches the printed job / project',check:'suggested — compare with the picture',learning:'handwriting not learned yet — check the number; every confirmed invoice teaches the system this handwriting'}[st.confidence]||'';
 const picks=(st.candidates||[]).slice(0,3).filter(c=>c.code&&c.score<=.65).map(c=>`<button type="button" class="iw-outline" data-stamp-pick="${esc(c.code)}">${esc(c.code)}</button>`).join('');
 return `${st.picture?`<img src="${esc(st.picture)}" alt="Handwritten project number on the invoice stamp, page ${esc(st.page)}">`:''}<span><b>Stamp, page ${esc(st.page)}</b> · ${esc(conf)}${src?'<br>Filled from: '+esc(src):''}</span>${picks}`;}
function syncContext(){
 const doc=currentInvoice();
 const box=$('iwStamp');if(box){const html=stampMarkup(doc);box.innerHTML=html;box.hidden=!html;}
 for(const [field,id] of Object.entries(CONTEXT_FIELDS)){
   const el=$(id);if(el)el.value=doc?(doc[field]??''):field==='basis'?'ACTUAL':'';
 }
 updateContextStatus();
}
function refreshContextTargets(){
 const sel=$('iwContextTarget');if(!sel)return;
 sel.innerHTML=scan?.invoices?.map((d,i)=>`<option value="${i}">Invoice ${i+1} · ${esc(d.invoiceRef||'Invoice number missing')}</option>`).join('')||'<option value="0">Scan a PDF to select invoice</option>';
 selectedInvoice=Math.max(0,Math.min(selectedInvoice,(scan?.invoices?.length||1)-1));
 sel.value=String(selectedInvoice);
 sel.disabled=!currentInvoice();
 updateContextStatus();
}
/* Invoice Import Context is the single source for shared shipment fields.
   Previously inherited values follow header edits; user-edited fee routes never do. */
const FEE_CONTEXT_KEYS=['shipment','origin','dest','container'];
function syncFeeContext(doc,key,oldValue,newValue){
 if(!FEE_CONTEXT_KEYS.includes(key))return;
 const old=String(oldValue??'').trim(),next=String(newValue??'').trim();
 for(const fee of doc.fees||[]){
  fee._contextInherited=fee._contextInherited||{};
  fee._contextManual=fee._contextManual||{};
  if(fee._contextManual[key] || (fee.tripDetails && key!=='shipment'))continue;
  const current=String(fee[key]??'').trim();
  if(fee._contextInherited[key] || !current || (!!old && current===old)){
   fee[key]=next;fee._contextInherited[key]=true;fee.confirmed=false;
  }
 }
}
function sanitizeScannedRoute(value){
 const v=String(value??'').trim();
 return /^(?:\d{1,2}[\/-]\d{1,2}[\/-]\d{2,4}|\d{4}[\/-]\d{1,2}[\/-]\d{1,2})$/.test(v)?'':v;
}
function setInvoiceContext(doc,key,value){
 if(key==='container')value=equipmentValue(value);
 if((key==='origin'||key==='dest')&&sanitizeScannedRoute(value)!==String(value??'').trim())value='';
 const old=doc[key];
 if(String(old??'')===String(value??''))return false;
 invalidateHeader(doc);doc[key]=value;syncFeeContext(doc,key,old,value);
 return true;
}
function fillBlankFeeContext(doc){
 for(const key of FEE_CONTEXT_KEYS){
  const val=String(doc[key]??'').trim();if(!val)continue;
  for(const fee of doc.fees||[]){
   fee._contextInherited=fee._contextInherited||{};
   fee._contextManual=fee._contextManual||{};
   if(fee.tripDetails && key!=='shipment')continue;
   if(!fee._contextManual[key]&&!String(fee[key]??'').trim()){
    fee[key]=val;fee._contextInherited[key]=true;
   }
  }
 }
}
function confirmHeader(index){
 const doc=scan?.invoices?.[index];if(!doc)return;
 const errors=headerValidation(doc);
 if(errors.length){status('Not confirmed yet: '+errors.join(' · '),true);updateContextStatus();return;}
 fullDates(doc);fillBlankFeeContext(doc);
 doc.headerConfirmed=true;doc.headerApprovalSignature=signature(doc);
 // Never pre-approve any fee automatically.
 doc.fees.forEach(f=>f.confirmed=false);
 render();syncContext();
 status('Invoice '+doc.invoiceRef+' confirmed. Now check and approve its fees in Section 03.');
}
function lineMarkup(f,i,j){return `<article class="iw-fee" data-line="${i}:${j}"><div class="iw-fee-top"><span class="iw-fee-title">${f.tripDetails?'Trip':'Fee line'} ${esc(f.lineNumber||j+1)} · PDF page ${esc(f.page)}</span><div><button class="iw-small" type="button" data-preview="${esc(f.page)}">Open PDF page</button> <button class="iw-small" type="button" data-remove="${i}:${j}">Remove</button></div></div>${excelRowNote(f)}
 <div class="iw-fee-fields">${lineField('Description','description',f.description,i,j,'wide')}${lineField('NET amount (RM)','netRM',f.netRM,i,j,'','number')}${lineField('Billed quantity','quantity',f.quantity??1,i,j,'','number')}${lineField('Billing unit / UOM','uom',f.uom||'UNIT',i,j)}
 <label class="iw-field"><span>Service Code / Segment</span><select data-line-field="${i}:${j}:code">${codeOptions(f.code)}</select></label>
 ${lineField('Project Number','shipment',f.shipment||'',i,j)}${lineField('Origin','origin',f.origin||'',i,j)}${lineField('Destination','dest',f.dest||'',i,j)}${lineField('Container','container',f.container||'',i,j)}${roadKmField(f,i,j,scan?.invoices?.[i]||{})}
 ${lineField('Service Date','serviceDate',f.serviceDate||'',i,j)}${lineField('Delivery Date','deliveryDate',f.deliveryDate||'',i,j)}${lineField('Arrival Date','arrivalDate',f.arrivalDate||'',i,j)}
 ${f.tripDetails?[
 ['DO No','deliveryOrderRefs'],['Lorry registration','vehicleRegistration'],
 ['Lorry tonnage','tonnage'],['Lorry length','lengthFt'],['Printed vehicle marker','vehicleMarker']
 ].map(([label,key])=>lineField(label,key,f[key]||'',i,j)).join(''):''}</div>
 <div class="iw-fee-tools"><button type="button" class="iw-small" data-resuggest="${i}:${j}">↻ Re-suggest Service Code</button><button type="button" class="iw-small iw-approve-btn ${f.confirmed?'is-approved':''}" data-approve="${i}:${j}" aria-pressed="${f.confirmed?'true':'false'}" ${!isHeaderConfirmed(scan.invoices[i])?'disabled':''}>${f.confirmed?'✓ Approved · Undo':'Review & approve fee'}</button></div>
 ${f.amountReviewSuggestion?.net&&f.netRM==null?`<div class="iw-warning"><b>Possible NET: RM ${esc(f.amountReviewSuggestion.net)}${f.amountReviewSuggestion.sst!=null?` · Tax: RM ${esc(f.amountReviewSuggestion.sst)}`:""}${f.amountReviewSuggestion.gross!=null?` · Gross: RM ${esc(f.amountReviewSuggestion.gross)}`:""}</b> · read from the columns, not proved. Open PDF page ${esc(f.page)}, compare, and type the right NET amount.</div>`:''}
 ${feeCheckMarkup(f)}
 <div class="iw-raw"><b>As read from the PDF:</b> ${esc(f.rawText||'Manual entry')}${f.less?`<br><b>Discount:</b> ${esc(f.less)}`:''}<br><b>Service code:</b> ${esc(f.reason||'Requires verification')} ${f.code?' · '+esc(f.code):' · Not yet assigned'}</div>
 </article>`;}
/* V1C·21: users only see a note when something on the fee really needs them (amount unreadable, totals not
   proved, duplicate). The OCR's technical notes stay in the exported review JSON. */
function userWarnings(f){return (f.warnings||[]).filter(w=>/unreadable|do not (?:yet )?add up|hard to read|check the tonnage|could not be read|^Printed in [A-Z]{3}:|is not this amount as read|put right with (?:the printed total|quantity)|duplicate|no net|missing|manual entry|printed on this fee line/i.test(String(w)));}
// V3A: one prioritized summary, never replace blocking import validations.
function invoiceReviewSummary(doc, existing){
 // V47A: show exactly ONE priority, chosen by severity. All validation remains
 // enforced by reviewRisk and the source sign-off form below.
 const cv=doc.feeCoverage||{};
 const missing=Math.max(0,Number(cv.sourceRows||0)-Number(cv.detectedFees||0));
 const unpriced=(doc.fees||[]).filter(f=>f.netRM==null||f.netRM==='').length;
 let title='Review invoice details', detail='Check the original PDF and verify each fee before importing.', level='neutral';
 // 1D00: "Existing invoice detected" is no longer a box of its own here — the import still refuses the lines that are there
 // (importReadiness says why, beside the button)
 if(existing.length&&!missing&&!unpriced)return '';
 if(missing||unpriced){title='Check fee completeness and amounts';detail=[many(doc.fees.length,'fee line')+' found',missing?many(missing,'row')+' may be missing':'',unpriced?many(unpriced,'amount')+' to type':''].filter(Boolean).join(' · ')+'.';level='critical';}
 else if((doc.warnings||[]).length){title='Compare with the PDF';detail='Check the route, the dates, the container and the wording of each fee.';level='neutral';}
 else{title='Verify before import';detail=`${many(doc.fees.length,'fee line')} found. Check the amount and the service code of each.`;}
 return `<div class="iw-review-summary iw-review-summary--single" role="group" aria-label="Main invoice check"><div class="iw-review-item ${level}"><div class="iw-review-line"><span class="iw-review-index">!</span><div><strong>${esc(title)}</strong><p>${esc(detail)}</p></div></div></div></div>`;
}
const openTo=v=>{const t=document.querySelector('#bmSideMenu .viewtabs > .viewtab[data-view="'+v+'"]');return !!t&&!t.hidden&&!t.disabled&&!t.classList.contains('bm-access-denied')};
function docMarkup(doc,i){if(doc._imported)return `<article class="iw-doc" data-invoice="${i}"><header class="iw-doc-heading"><div><h4>${esc(doc.invoiceRef)} · ${esc(doc.supplier)}</h4><small>Imported: ${esc(many(doc._imported.imported,'fee'))}. To change one, open it in Journey or in Manage Fees.</small></div><span class="iw-count-chip">✓ Imported</span></header></article>`;
 const t=totals(doc);const existing=alreadyThere(doc.invoiceRef);return `<article class="iw-doc" data-invoice="${i}"><header class="iw-doc-heading"><div><h4>${esc(doc.invoiceRef||'Invoice reference requires review')} · ${esc(doc.supplier||'Supplier not detected')}</h4><small>${esc(doc.documentType==='CREDIT_NOTE'?'Credit note · needs an adjustment by hand':doc.documentType==='MULTI_SUPPLIER_COMPARISON'?'Supplier comparison · not an invoice':doc.documentType==='PROFORMA'?'Proforma · not an actual invoice':'Invoice')} · ${(doc.pages||[]).length===1?'Page':'Pages'} ${esc((doc.pages||[]).join(', '))} · ${many(t.lines,'fee line')} · please check before importing</small></div><span class="iw-count-chip">${t.approved}/${t.lines} approved</span></header>${proofMarkup(doc)}${headerCheckMarkup(doc)}<div class="iw-doc-inner">
 ${invoiceReviewSummary(doc,existing)}

 <div class="iw-edit-grid">${field('Supplier (issuer)','supplier',doc.supplier,'Company issuing invoice','',markOf(doc,'supplier'))}${field('Invoice number','invoiceRef',doc.invoiceRef,'Original invoice reference','',markOf(doc,'invoiceRef'))}
 ${field('Invoice date','invoiceDate',doc.invoiceDate,'DD/MM/YYYY','',markOf(doc,'invoiceDate'))}${field('Service date','serviceDate',doc.serviceDate,'DD/MM/YYYY')}
 ${field('Project Number','shipment',doc.shipment,'e.g. MP0776T')}${field('Supplier code','supplierShort',doc.supplierShort,'e.g. QEL')}
 ${field('Origin','origin',doc.origin,'e.g. Boilermech, Subang')}${field('Final destination','dest',doc.dest,'e.g. Surabaya')}
 ${field('Delivery date','deliveryDate',doc.deliveryDate,'DD/MM/YYYY')}${field('Arrival date','arrivalDate',doc.arrivalDate,'DD/MM/YYYY')}
 ${field('Invoice Terms (printed on PDF)','invoiceTerms',doc.invoiceTerms,'e.g. 30 Days, CIF Port Klang')}
 <label class="iw-field"><span>Term type</span><select data-doc-field="invoiceTermType">${['Unverified','Payment','Delivery','Other'].map(t=>`<option value="${t}" ${doc.invoiceTermType===t?'selected':''}>${t}</option>`).join('')}</select></label>
 ${field('Default container','container',doc.container,'e.g. 40FR')}
 <label class="iw-field"><span>Record basis</span><select data-doc-field="basis"><option value="ACTUAL" ${doc.basis!=='QUOTED'?'selected':''}>Actual</option></select></label></div>
 <div class="iw-header-approval ${isHeaderConfirmed(doc)?'confirmed':'pending'}">
  <div class="iw-header-approval-copy">
   <b>${isHeaderConfirmed(doc)?'Step 1 complete · Invoice details confirmed':'Step 1 · Confirm Invoice Details'}</b>
   <span>${isHeaderConfirmed(doc)?'If you change something here, confirm it again.':'Check the supplier, the invoice number, the dates and the route against the PDF. The fees are approved one by one below.'}</span>
  </div>
  <span class="iw-header-verified">${isHeaderConfirmed(doc)?'Confirmed':'Confirm the invoice in Section 02 above'}</span>
 </div>
 <div class="iw-fee-gate ${isHeaderConfirmed(doc)?'ready':'locked'}"><b>Step 2 · Approve Fee Lines</b><span>${isHeaderConfirmed(doc)?'Review each description, NET amount, Stage/Service Code and project number, then approve each line.':'Confirm Invoice Details in Step 1 to unlock fee approvals.'}</span></div>
 <div class="iw-fee-head"><strong>The fees of this invoice</strong><button class="iw-outline" type="button" data-add="${i}">+ Add missing fee</button></div>
 ${doc.fees.map((f,j)=>lineMarkup(f,i,j)).join('')||'<div class="iw-empty">No reliable fee lines extracted. Add the source charges individually.</div>'}
 <div class="iw-totals"><div class="iw-total"><small>NET of the fees (${t.priced} of ${t.lines} with an amount)</small><b>${amt(t.net)}</b></div><div class="iw-total"><small>NET printed on the invoice</small><b>${amt(doc.summary?.netRM)}</b></div><div class="iw-total"><small>SST printed</small><b>${amt(doc.summary?.sstRM)}</b></div><div class="iw-total"><small>Total printed</small><b>${amt(doc.summary?.grossRM)}</b></div></div>
 ${doc.summary?.netRM!=null&&t.priced===t.lines&&Math.abs(t.net-doc.summary.netRM)>.03?'<div class="iw-warning">The fees do not add up to the subtotal printed on the invoice. Check every amount.</div>':''}
 <div class="iw-next-step ${importReadiness(doc).state}" aria-live="polite">${esc(importReadiness(doc).text)}</div>
 <div class="iw-doc-actions"><button type="button" class="iw-outline" data-reconcile="${i}">Check NET / SST / Gross</button><label class="iw-checkbox"><input type="checkbox" data-existing="${i}" ${doc.allowExisting?'checked':''}> Add missing fees to an existing invoice (advanced)</label><span class="iw-note">The fees must add up to the printed total before the import.</span><button type="button" class="iw-primary iw-import-cta" data-import="${i}" ${!isHeaderConfirmed(doc)||t.approved===0?'disabled':''}>Import ${many(t.approved,'approved fee')} →</button></div>
 </div></article>`;}

function importReadiness(doc){
 if(!isHeaderConfirmed(doc))return {text:'Step 1 · Confirm Invoice Details before approving fee lines.',state:'pending'};
 const selected=doc.fees.filter(f=>f.confirmed);
 const errors=reviewRisk(doc);
 if(!selected.length) return {text:'Step 2 · Check the description, the amount and the service code of each fee, then approve it.',state:'pending'};
 if(errors.length) return {text:'To do before the import · '+errors.slice(0,3).join(' · '),state:'error'};
 return {text:'Ready · '+many(selected.length,'fee')+' can be imported now.',state:'ready'};
}
/* V1C·21: one line that says whether the amounts were proved by the invoice's own printed total. */
/* V1C22: the invoice number / date notes from the scan (a split date reading, a number that does not line up with
   the supplier's other invoices in the PDF) are shown above the fees, so the person checks them before importing. */
/* 1D04: what to check, in a few words: a small "Check" beside the field and one short line above; the reader's own full note is
   the tip shown when the mouse rests on it. */
function headerChecks(doc){const out=[],add=(field,label,w)=>{const x=out.find(o=>o.label===label);if(x)x.why.push(w);else out.push({field,label,why:[w]});};
 for(const w of new Set((doc.ocrWarnings||[]).map(String))){
  if(/^\s*Read by\b(?! the table's)|every amount read|add up to the (?:printed )?total/i.test(w))continue;
  const or=(w.match(/\(or ([^()]{2,60})\)/)||[])[1],alt=or?' — or '+or:'';
  if(/has no invoice number/i.test(w))add('invoiceRef','Invoice number',w);
  else if(/is out of focus/i.test(w))add('','Photo not clear',w);
  else if(/invoice number/i.test(w))add('invoiceRef','Invoice number'+alt,w);
  else if(/invoice date|date readings/i.test(w))add('invoiceDate','Invoice date'+alt,w);
  else if(/^Supplier name read/i.test(w))add('supplier','Supplier',w);
  else if(/^(?:The tax of the lines|The printed total with tax)/i.test(w))add('','Tax and total',w);
  else if(/^Row [\d, ]+ of the charges/i.test(w))add('','Charges — '+w.match(/^Row [\d, ]+/i)[0].trim().toLowerCase(),w);
  else if(/^Read by the table's columns/i.test(w))add('','Amounts',w);
  else if(/^This invoice is in ([A-Z]{3})\b/i.test(w))add('',w.match(/^This invoice is in ([A-Z]{3})/i)[1]+' invoice — RM amounts',w);
  else if(/^Discount printed/i.test(w))add('','Discount',w);
 }
 return out;}
function markOf(doc,k){return headerChecks(doc).filter(x=>x.field===k).flatMap(x=>x.why).join(' · ');}
function headerCheckMarkup(doc){const c=headerChecks(doc);if(!c.length)return '';
 return `<div class="iw-checks" role="status"><b>Please check</b>${c.map(x=>`<span title="${esc(x.why.join(' · '))}">${esc(x.label)}</span>`).join('')}</div>`;}
function feeCheck(w,f){w=String(w);
 if(/^Printed in [A-Z]{3}:|duplicate|manual entry/i.test(w))return w;                 // says something of its own
 if(f.netRM==null||f.netRM==='')return 'Type the amount';
 if(/tonnage/i.test(w))return 'Check the tonnage';
 if(/description|wording|hard to read/i.test(w))return 'Check the description';
 return 'Check the amount';}
function feeCheckMarkup(f){const by=new Map();for(const w of userWarnings(f)){const k=feeCheck(w,f);by.set(k,[...(by.get(k)||[]),w]);}
 return by.size?`<div class="iw-checks">${[...by].map(([k,w])=>`<span title="${esc(w.join(' · '))}">${esc(k)}</span>`).join('')}</div>`:'';}
/* V1C22: road km of a lorry fee (02x origin trucking, 07x delivery). Worked out automatically from the fee's origin →
   destination as soon as both are filled (OpenStreetMap place search + driving route), kept with the fee when it is
   imported (Journey then shows km and RM per km). A typed km always wins. */
function isRoadLine(f){return /^0[27]/.test(String(f.code||''));}
function roadEnds(f,doc){return [String(f.origin||doc.origin||'').trim(),String(f.dest||doc.dest||'').trim()];}
function roadKmField(f,i,j,doc){if(!isRoadLine(f))return '';const [o,d]=roadEnds(f,doc);
 const note=f.distanceKm?(f.distanceSource||''):f._kmState==='busy'?'Working out the road distance…':f._kmState==='no_road'?'No road between origin and destination (sea crossing) — type the lorry km':f._kmState==='not_found'?'Origin or destination not found on the map — type the km':f._kmState==='error'?'Map service not reachable — type the km':(!o||!d)?'Fill origin and destination — the km is worked out automatically':'';
 const per=f.distanceKm&&Number(f.netRM)>0?` · RM ${(Number(f.netRM)/Number(f.distanceKm)).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})} per km`:'';
 return `<label class="iw-field"><span>Road km</span><input type="number" min="0.1" step="0.1" data-line-field="${i}:${j}:distanceKm" value="${f.distanceKm??''}"><small style="display:block;opacity:.75;font-size:11px">${esc(note+per)}</small></label>`;}
async function autoRoadKm(doc,i){
 if(!window.BMRoadKm||!doc)return;let changed=false;
 for(const f of doc.fees||[]){if(!isRoadLine(f)||f._kmTyped)continue;const [o,d]=roadEnds(f,doc);if(!o||!d)continue;
  const key=o+'>'+d;if(f._kmKey===key)continue;f._kmKey=key;f._kmState='busy';f.distanceKm='';f.distanceSource='';
  // 1C23: a surveyed route (Google Maps between the exact companies) is used as it is — no lookup, no “check”
  const known=window.BMRouteTable&&BMRouteTable.route(o,d);
  if(known&&known.km>0&&known.mode==='road'){f.distanceKm=known.km;f._kmState='ok';f.distanceSource='Google Maps: '+known.label+(known.approx?' — '+known.approx:'');changed=true;continue;}
  (async()=>{let r=await BMRoadKm.lookup(o,d),from='';
   // across the sea (Subang → a mill in Bintulu): the lorry runs port → site for a delivery (07x), site → port for
   // origin trucking (02x)
   if(r&&r.status==='no_road'){const code=String(f.code||'');const port=code.startsWith('07')?BMRoadKm.portFor(d):BMRoadKm.portFor(o);
    if(port){const r2=code.startsWith('07')?await BMRoadKm.lookup(port,d):await BMRoadKm.lookup(o,port);if(r2&&(r2.status==='ok'||r2.status==='manual')){r=r2;from=port.replace(/, Malaysia$/,'');}}}
   if(f._kmTyped||f._kmKey!==key)return;
   if(r&&(r.status==='ok'||r.status==='manual')){f.distanceKm=Number(r.km);f._kmState='ok';
    f.distanceSource=(r.status==='manual'||r.confirmed?'Road km typed earlier for this route':/town-level/.test(r.source||'')?'Road route estimate between the towns (company not on the map) — check':'Road route estimate (OpenStreetMap) — check')+(from?` · lorry leg ${String(f.code).startsWith('07')?'from':'to'} ${from} (origin and destination are across the sea)`:'');}
   else f._kmState=r?r.status:'not_found';
   render();})().catch(()=>{if(f._kmKey===key){f._kmState='error';render();}});}
 if(changed)render();
}
function proofMarkup(doc){const c=doc.tableCheck||{};const sum=(doc.fees||[]).reduce((a,f)=>a+(Number(f.netRM)||0),0);
 if(c.validated)return `<div class="iw-proof ok">✓ Amounts checked: the ${(doc.fees||[]).length===1?'charge is':(doc.fees||[]).length+' charges add up to'} the printed total RM ${Number(c.total||sum).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}${(c.pages||[]).length>1?' (all pages together)':''}.</div>`;
 if((doc.tableCheck||{}).currency)return '';   // 1D03: an invoice in US dollars says so itself, and its RM amounts are typed in
 return `<div class="iw-proof check">⚠ The charges come to RM ${sum.toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}, but no printed total matches — please check the amounts.</div>`;}
/* Step 03 shows only the invoice chosen in step 02, so its fees never mix with other invoices. */
function invoicePicker(){const n=scan?.invoices?.length||0;if(n<2)return '';const d=scan.invoices[selectedInvoice]||{};return `<div class="iw-invoice-picker" role="navigation" aria-label="Choose invoice"><button type="button" class="iw-outline" data-pick-invoice="${selectedInvoice-1}" ${selectedInvoice<1?'disabled':''}>← Previous</button><span>Showing <b>Invoice ${selectedInvoice+1} of ${n}</b> · ${esc(d.invoiceRef||'number missing')} · ${esc(d.supplier||'')} · ${many((d.fees||[]).length,'fee')}</span><button type="button" class="iw-outline" data-pick-invoice="${selectedInvoice+1}" ${selectedInvoice>=n-1?'disabled':''}>Next →</button></div>`;}
function pickInvoice(i){const n=scan?.invoices?.length||0;if(!n)return;selectedInvoice=Math.max(0,Math.min(n-1,i));const sel=$('iwContextTarget');if(sel)sel.value=String(selectedInvoice);syncContext();render();}
function reviewGuide(){
 return `<div class="iw-progress" aria-label="Invoice import workflow"><div class="iw-progress-step"><b>1 · Confirm the invoice</b><span>Supplier, invoice number and dates</span></div><div class="iw-progress-step"><b>2 · Approve the fees</b><span>Amount, service code and project of each</span></div><div class="iw-progress-step"><b>3 · Import</b><span>They are then in Journey and in the Data Table</span></div></div>`;
}
function outcomeMarkup(){
 if(!lastImport)return '';
 return `<section class="iw-import-success" id="iwImportSuccess" role="status" aria-live="polite"><div class="iw-success-header"><div class="iw-success-icon">✓</div><div><strong>${esc(many(lastImport.imported,'fee'))} imported</strong><span>Invoice ${esc(lastImport.invoiceRef)} · saved in the shared records</span></div></div><p>Where do you want to see them?</p><div class="iw-success-actions">${openTo('journey')?'<button type="button" class="iw-primary" data-view-import="journey">View in Journey →</button>':''}${openTo('table')?'<button type="button" class="iw-outline" data-view-import="table">Open Data Table</button>':''}${openTo('manage')?'<button type="button" class="iw-outline" data-view-import="manage">Open Manage Fees</button>':''}${scan?.invoices?.length>1&&selectedInvoice<scan.invoices.length-1?'<button type="button" class="iw-outline" data-view-import="invoice">Next invoice of this file</button>':''}</div></section>`;
}
function render(){if(!scan)return; $('iwExport').disabled=!scan.invoices?.length; for(const doc of scan.invoices){for(const k of ['origin','dest'])if(sanitizeScannedRoute(doc[k])!==String(doc[k]??'').trim())doc[k]='';if(!doc._bmMeasurementInitialized){doc.shipmentWeightKg=doc.shipmentMeasurements?.shipmentWeightKg??'';doc.shipmentVolumeM3=doc.shipmentMeasurements?.shipmentVolumeM3??'';doc.shipmentPackageCount=doc.shipmentMeasurements?.shipmentPackageCount??'';doc._bmMeasurementInitialized=true;}}let n=scan.invoices.reduce((x,d)=>x+d.fees.length,0);$('iwInvoiceCount').textContent=scan.invoices.length;$('iwFeeCount').textContent=n;$('iwReviewCount').textContent=scan.invoices.reduce((x,d)=>x+d.fees.filter(f=>!f.confirmed||!f.code||f.warnings?.length).length,0);$('iwImportedCount').textContent=importedThisSession;
 $('iwResults').innerHTML=reviewGuide()+outcomeMarkup()+invoicePicker()+scan.invoices.map((d,i)=>i===selectedInvoice?docMarkup(d,i):'').join('')+(scan.pageErrors||[]).map(e=>`<div class="iw-warning">Page ${esc(e.page)}: ${esc(e.error)}</div>`).join('');updateContextStatus();
 try{autoRoadKm(scan.invoices[selectedInvoice],selectedInvoice);}catch(_){}}
function findLine(str){const [i,j]=str.split(':').map(Number);return scan?.invoices?.[i]?.fees?.[j]}
function newLine(page){return {lineNumber:1,page,quantity:1,uom:'UNIT',description:'',rawText:'',code:'',stage:'',service:'',netRM:null,sstRM:null,grossRM:null,serviceDate:'',deliveryDate:'',arrivalDate:'',shipment:'',origin:'',dest:'',container:'',warnings:['Manual entry, verify PDF source'],reason:'Manually entered',confirmed:false}}
function reviewRisk(doc){const errors=[];if((scan?.pageErrors||[]).length)errors.push('A page could not be read: scan it again, or use a complete PDF');if(doc.documentType==='CREDIT_NOTE'||/CN$/i.test(String(doc.invoiceRef||'')))errors.push('This is a credit note: it is not imported as a cost, ask Finance for the adjustment');if(doc.documentType==='MULTI_SUPPLIER_COMPARISON')errors.push('This compares several suppliers, it is not one invoice: use Jobs');if(!isHeaderConfirmed(doc))errors.push('Confirm the invoice details first');const chosen=doc.fees.filter(f=>f.confirmed);const total=totals(doc);if(!doc.invoiceRef.trim())errors.push('Invoice number is required');if(!doc.supplier.trim())errors.push('Supplier is required');if(!chosen.length)errors.push('Approve at least one fee');
 if(!doc.allowExisting&&chosen.length!==doc.fees.length)errors.push('Approve every fee, or remove the lines that are not fees');for(const k of ['invoiceDate','serviceDate','deliveryDate','arrivalDate'])if(doc[k]&&dateISO(doc[k])===null)errors.push(notDate(k,doc[k]));if(doc.invoiceTerms && !['Payment','Delivery','Other'].includes(doc.invoiceTermType))errors.push('Choose what the terms are: payment, delivery or other');
 for(const f of chosen){if(/\b(?:ON|FOR|FROM|TO|EX|AT|BY|WITH|VIA|PER|OF|AND)\s*$/i.test(String(f.description||'').trim()))errors.push('A description ends in the middle of a sentence: check the next line in the PDF');if(!f.description.trim())errors.push('A fee has no description');if(!serviceMap[f.code])errors.push('Choose the service code of each fee');if(f.netRM==null||!Number.isFinite(Number(f.netRM))||Number(f.netRM)<0)errors.push('Type the NET amount of each fee');if(!(Number(f.quantity)>0)||!String(f.uom||'').trim())errors.push('Each fee needs a quantity and a unit');for(const k of ['shipment','origin','dest'])if(!String(f[k]||doc[k]||'').trim())errors.push(NAME[k]+' is missing');for(const k of ['serviceDate','deliveryDate','arrivalDate'])if(f[k]&&dateISO(f[k])===null)errors.push(notDate(k,f[k]))}
 if(alreadyThere(doc.invoiceRef).length&&!doc.allowExisting)errors.push('This invoice number is already recorded');
 if(total.priced===total.lines&&doc.summary?.netRM!=null&&Math.abs(total.net-doc.summary.netRM)>.03)errors.push('The fees do not add up to the subtotal printed on the invoice');
 return [...new Set(errors)];}
async function importInvoice(i){
 if(isImporting)return;
 const doc=scan?.invoices?.[i];if(!doc)return;
 const errors=reviewRisk(doc);
 if(errors.length){status('Not imported yet: '+errors.join(' · '),true);return;}
 const approved=doc.fees.filter(f=>f.confirmed).map(fullDates);
 if(!confirm(`Import ${many(approved.length,'fee')} of invoice ${doc.invoiceRef}? They are then in Journey, Insights and the Data Table.`))return;
 isImporting=true;
 const button=root.querySelector(`[data-import="${i}"]`);
 if(button){button.disabled=true;button.textContent='Saving approved fees…';}
 try{
  const resp=await fetch('/api/invoice/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sourceFile:(doc.pdfScanToken&&doc.sourceFile)||(scan?.pdfScanToken&&scan?.sourceFile)||sourceFile?.name||'manual-text',pdfScanToken:doc.pdfScanToken||scan?.pdfScanToken||'',invoice:{...doc,headerConfirmed:isHeaderConfirmed(doc),headerConfirmation:headerSnapshot(doc)},lines:approved,allowExistingInvoice:!!doc.allowExisting,acceptMismatch:!!doc.acceptMismatch})});
  const payload=await resp.json();if(!resp.ok)throw Error(payload.error||'Import rejected');
  importedThisSession+=payload.imported||0;
  lastImport={imported:payload.imported||0,invoiceRef:payload.invoiceRef||doc.invoiceRef,ids:payload.ids||[]};
  // The imported invoice is now in the database; prevent accidental double clicks in this review session.
  invalidateHeader(doc);doc.allowExisting=false;doc._imported=lastImport;
  try{window.postMessage({type:'BM_LEDGER_CHANGED'},location.origin)}catch(_){}   // Journey, Insights and the Data Table read the new fees
  const pdfNotice=payload.pdfEvidence?.status==='linked'?' The PDF is kept with them.':payload.pdfEvidence?.status==='not_linked'?' The PDF could not be kept: '+payload.pdfEvidence.error:' No PDF is kept with them (upload it in Manage Fees → Invoice PDF Library if you need it).';
  status(`${many(lastImport.imported,'fee')} of ${lastImport.invoiceRef} saved.`+pdfNotice);
  render();
  document.getElementById('iwImportSuccess')?.scrollIntoView({behavior:'smooth',block:'center'});
 }catch(err){status('Not imported: '+(err instanceof TypeError?'no connection, nothing was saved. Try again.':err.message),true);}
 finally{isImporting=false;if(button&&button.isConnected)button.disabled=false;}
}
function navigateToImported(view){
 if(view==='invoice'){
   lastImport=null;if(scan?.invoices&&selectedInvoice<scan.invoices.length-1){pickInvoice(selectedInvoice+1);}else render();
   document.getElementById('iwResults')?.scrollIntoView({behavior:'smooth',block:'start'});
   return;
 }
 if(!lastImport?.ids?.length)return;
 try{sessionStorage.setItem(savedTargetKey,JSON.stringify({view,ids:lastImport.ids,invoiceRef:lastImport.invoiceRef,created:Date.now()}));}
 catch(e){status('Unable to save navigation state. Refresh the page and open the tab manually.',true);return;}
 location.reload();
}

/* 1D69: a discount (a rebate, rounding) is not a fee: it is taken off the largest fee, so the fees add up to what the invoice asks for */
const REDUCES=/\b(?:discount|disc|diskaun|rebate|rounding|round(?:ed)?\s+(?:off|down|adj\w*)|waive[dr]?|less|deduct\w*|credit|adjustment|pelarasan)\b/i;
function foldDiscounts(doc){if(doc.documentType==='CREDIT_NOTE')return;const cut=(doc.fees||[]).filter(f=>Number(f.netRM)<0&&REDUCES.test(f.description||''));if(!cut.length)return;
 let less=-cut.reduce((t,f)=>t+Number(f.netRM),0);const keep=doc.fees.filter(f=>!cut.includes(f));if(keep.some(f=>f.netRM==null||Number(f.netRM)<0)||keep.reduce((t,f)=>t+Number(f.netRM),0)<less)return;
 for(const f of [...keep].sort((a,b)=>Number(b.netRM)-Number(a.netRM))){if(less<.005)break;const was=Number(f.netRM),p=Math.min(less,was),rm=v=>'RM '+v.toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});if(!p)continue;f.netRM=Math.round((was-p)*100)/100;f.grossRM=null;if(f.sstRM)f.sstRM=null;f.less=`${rm(p)} is taken off this fee, as printed on the invoice: ${rm(was)} becomes ${rm(f.netRM)}.`;less-=p}
 doc.fees=keep}
function initFromResult(result){scan=result;lastImport=null;scan.invoices.forEach(foldDiscounts);scan.invoices.forEach(doc=>{
 doc.basis=$('iwBasis').value||'ACTUAL';doc.allowExisting=false;doc.acceptMismatch=false;doc.headerConfirmed=false;doc.headerApprovalSignature='';
 const existing=alreadyThere(doc.invoiceRef);
 const uniform=k=>{const filled=[...new Set(existing.map(x=>String(x[k]||'').trim()).filter(Boolean))];return filled.length===1?filled[0]:''};
 // Existing audited records are only suggestions. For multi-shipment invoices, never assign a single shipment to every fee.
 doc.shipment=doc.shipment||uniform('shipment');doc.origin=doc.origin||uniform('origin');doc.dest=doc.dest||uniform('dest');doc.container=equipmentValue(doc.container); // Never borrow equipment from a prior invoice: type must be printed or manually verified.doc.shipmentWeightKg=doc.shipmentWeightKg??doc.shipmentMeasurements?.shipmentWeightKg??'';doc.shipmentVolumeM3=doc.shipmentVolumeM3??doc.shipmentMeasurements?.shipmentVolumeM3??'';doc.shipmentPackageCount=doc.shipmentPackageCount??doc.shipmentMeasurements?.shipmentPackageCount??'';
 if(existing.length){doc.warnings=doc.warnings||[];doc.warnings.push('Route and shipment suggestions may come from matching existing records, not necessarily printed invoice fields. Verify against PDF.');}
 for(const f of doc.fees){f.confirmed=false;f.shipment=f.shipment||'';f.origin=f.origin||'';f.dest=f.dest||'';f.container=equipmentValue(f.container);f._contextManual=Object.fromEntries(FEE_CONTEXT_KEYS.map(k=>[k,!!String(f[k]||'').trim()&&String(f[k]).trim()!==String(doc[k]||'').trim()]));f._contextInherited=Object.fromEntries(FEE_CONTEXT_KEYS.map(k=>[k,!!String(f[k]||'').trim()&&!f._contextManual[k]]));f.quantity=(Number(f.quantity)>0?Number(f.quantity):1);f.uom=f.uom||'UNIT';f.netRM=dec(f.netRM);f.warnings=f.warnings||[];
  const matched=f.netRM==null?[]:existing.filter(x=>Math.abs(Number(x.netRM||0)-Number(f.netRM))<.011);
  if(matched.length===1){
    const previous=matched[0];
    // A matching NET alone is not proof of a matching route or project.
    // Never overwrite OCR line-specific fields using another record's amount.
    if(previous.code&&serviceMap[previous.code]&&f.code!==previous.code){
      f.code=previous.code;f.stage=previous.code.slice(0,2);f.service=serviceMap[previous.code];
      f.warnings.push(`Prior audited record suggests ${previous.code}; the OCR keyword suggestion differed. Verify the actual service location before approval.`);
    }
    f.reason=(f.reason||'')+' · Prior source-audited invoice record with matching invoice number and amount suggests shipment/route/service. This is not independent PDF verification.';
  }
 }
  fillBlankFeeContext(doc);
 });
 selectedInvoice=0;refreshContextTargets();syncContext();render();status(`${many(scan.invoices.length,'invoice')} with ${many(scan.invoices.reduce((a,d)=>a+d.fees.length,0),'fee line')} found on ${many(scan.pageCount||scan.pagesScanned?.length||1,'page')}${otherPagesNote(scan)}. Compare each fee with the PDF before you approve it.`);
 if(scan.pageErrors?.length)status(`${many(scan.pageErrors.length,'page')} could not be read: ${scan.pageErrors.map(x=>'page '+x.page+' '+x.error).join(' | ')}. Scan again, or type the fees of that page.`,true);
 if($('iwPageMode').value==='selected')status('Only the pages you chose were read. Check that the invoice does not go on on another page.',true);
}
async function runScan(){
 if(location.protocol==='file:'){status('Invoice scanning needs Python Server. Run START_HERE_WINDOWS.bat and open http://127.0.0.1:18765.',true);return;}
 if(scanning||isImporting)return;
 const f=$('iwFile').files?.[0];
 if(!f){status('Please choose a PDF invoice first.',true);return;}
 if(!/\.(pdf|png|jpe?g|webp|bmp|tiff?)$/i.test(f.name)){status('Choose a PDF invoice, or a photo / screenshot of it (PNG, JPEG).',true);return;}
 const pageMode=$('iwPageMode').value;
 const pageSpec=pageMode==='all'?'':$('iwPages').value.trim();
 if(pageMode==='selected'&&!pageSpec){status('Enter at least one page number, e.g. 3 or 3-5,10.',true);return;}
 if(pageMode==='selected'&&!/^\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*$/.test(pageSpec)){status('Invalid pages. Use 3 or 3-5,10.',true);return;}
 scanning=true;const gen=++scanGeneration;
 pendingScanController=new AbortController();
 $('iwScan').disabled=true;
 // Nonblocking progress message for lengthy image-only PDF scans.
 // The server may use several OCR passes; show activity without claiming a page is done.
 const scanStarted=Date.now();
 const scanJob='iw'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);let scanLive=null;
 const heartbeat=setInterval(()=>{
  if(gen===scanGeneration&&scanning){
   const secs=Math.floor((Date.now()-scanStarted)/1000);
   // V1C·13: the step comes from the scan itself when it reports (page 3 of 8), otherwise from the clock
   fetch('/api/scan/progress?job='+encodeURIComponent(scanJob),{credentials:'same-origin'}).then(r=>r.ok?r.json():null).then(p=>{if(p&&p.stage)scanLive=p}).catch(()=>{});
   const lv=scanLive,step=lv?(lv.pages>1?`OCR · ${Math.min(lv.pages,lv.page||0)} of ${lv.pages} pages read`:{reading:'Reading the PDF',ocr:'Running OCR',checking:'Checking every amount'}[lv.stage]||'Scanning')
     :secs<3?'Reading the PDF':secs<8?'Running OCR on each page':secs<14?'Finding fee rows and printed totals':'Checking every amount a second time';
   status(step+' … '+secs+'s. Keep this tab open, or use Clear scan to cancel.');
  }
 },1000);
 sourceFile=f;
 if(sourceURL)URL.revokeObjectURL(sourceURL);
 sourceURL=URL.createObjectURL(f);
 status(pageMode==='all'?'Scanning all PDF pages. Large scanned documents may take longer; no fees are imported until verified.':'Scanning page '+pageSpec+'…');
 try{
  const resp=await fetch('/api/invoice/scan',{method:'POST',headers:{'Content-Type':'application/pdf','X-Pages':pageSpec,'X-OCR':$('iwOcr').checked?'1':'0','X-Original-Filename':encodeURIComponent(f.name),'X-Scan-Job':scanJob},body:await f.arrayBuffer(),signal:pendingScanController.signal});
  const result=await resp.json();
  if(gen!==scanGeneration)return;
  if(!resp.ok)throw Error(result.error||'Scan failed');
  initFromResult(result);
 }catch(err){if(gen===scanGeneration&&err.name!=='AbortError')status('Not scanned: '+(err instanceof TypeError?'no connection. Try again.':err.message),true)}
 finally{clearInterval(heartbeat);if(gen===scanGeneration){scanning=false;pendingScanController=null;$('iwScan').disabled=false;}}
}
async function manualScan(){
 if(location.protocol==='file:'){status('Text analysis needs Python Server. Run START_HERE_WINDOWS.bat and open http://127.0.0.1:18765.',true);return;}
 if(scanning||isImporting)return;
 const t=$('iwPaste').value.trim();if(!t){status('Please paste invoice text first.',true);return;}
 const gen=++scanGeneration;
 scanning=true;$('iwAnalyzeText').disabled=true;
 pendingScanController=new AbortController();
 sourceFile=null;if(sourceURL)URL.revokeObjectURL(sourceURL);sourceURL='';
 status('Analyzing pasted invoice text…');
 try{const r=await fetch('/api/invoice/text',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t}),signal:pendingScanController.signal});const d=await r.json();if(gen!==scanGeneration)return;if(!r.ok)throw Error(d.error||'Analyze failed');initFromResult(d);}
 catch(e){if(gen===scanGeneration&&e.name!=='AbortError')status('Analysis failed: '+e.message,true)}
 finally{if(gen===scanGeneration){scanning=false;pendingScanController=null;$('iwAnalyzeText').disabled=false;}}
}
function resetScanResults(){
 ++scanGeneration;
 if(pendingScanController){pendingScanController.abort();pendingScanController=null;}
 scanning=false;scan=null;sourceFile=null;selectedInvoice=0;lastImport=null;
 if(sourceURL){URL.revokeObjectURL(sourceURL);sourceURL='';}
 $('iwScan').disabled=false;$('iwAnalyzeText').disabled=false;
 $('iwExport').disabled=true;
 $('iwInvoiceCount').textContent='0';$('iwFeeCount').textContent='0';$('iwReviewCount').textContent='0';
 $('iwResults').innerHTML='<div class="iw-empty"><span class="iw-empty-icon" aria-hidden="true">▤</span><strong>No invoices scanned yet</strong><span>Choose a PDF (or a photo of the invoice) and click Scan invoice, or analyze pasted text.</span></div>';
 refreshContextTargets();syncContext();
}
function clearCurrentScan(){
 if(isImporting){status('Wait for the current import to finish before clearing the scan.');return;}
 if((scan||sourceFile||$('iwFile').files?.length||$('iwPaste').value.trim()||scanning)&&!confirm('Clear the current scan and unimported review edits? Previously imported fee records will NOT be deleted.'))return;
 resetScanResults();
 $('iwFile').value='';$('iwFileLabel').textContent='No file selected';
 $('iwPaste').value='';$('iwPages').value='';$('iwPageMode').value='all';updatePageSelection();$('iwOcr').checked=true;
 status('Current scan cleared. Choose another PDF to scan. Saved fee records are unchanged.');
}
function download(){if(!scan){status('Scan an invoice before exporting.',true);return;}const blob=new Blob([JSON.stringify(scan,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='invoice-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
$('iwClearScan').addEventListener('click',clearCurrentScan);
function updatePageSelection(){
 const selected=$('iwPageMode').value==='selected';
 $('iwPageRangeWrap').hidden=!selected;
 $('iwPages').disabled=!selected;
 $('iwPageHelp').textContent=selected?'Select up to 50 pages, e.g. 3 or 3-5,10. Check whether the invoice continues on other pages.':'Scans every page (up to 50 pages per batch). Verify NET, fee count and invoice completeness before import.';
}
$('iwPageMode').addEventListener('change',updatePageSelection);updatePageSelection();
$('iwScan').addEventListener('click',runScan);$('iwAnalyzeText').addEventListener('click',manualScan);$('iwExport').addEventListener('click',download);
$('iwFile').addEventListener('change',()=>{
 const file=$('iwFile').files[0];
 $('iwFileLabel').textContent=file?file.name+' · '+(file.size<1048576?Math.max(1,Math.round(file.size/1024))+' KB':(file.size/1048576).toFixed(1)+' MB'):'No file selected';
 resetScanResults();
 if(file&&!/\.(pdf|png|jpe?g|webp|bmp|tiff?)$/i.test(file.name)){status('This file cannot be read. Choose a PDF invoice, or a photo / screenshot of it (PNG, JPEG).',true);return;}
 status(file?(/\.pdf$/i.test(file.name)?'PDF':'Picture')+' selected. Set the scan options, then click Scan invoice.':'Choose a PDF (or a photo of the invoice), set the scan options, then click Scan invoice.');
});
const drop=$('iwDrop');for(const ev of ['dragover','dragenter'])drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add('drag')});for(const ev of ['dragleave','drop'])drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove('drag')});drop.addEventListener('drop',e=>{const f=e.dataTransfer?.files?.[0];if(f){try{const dt=new DataTransfer();dt.items.add(f);$('iwFile').files=dt.files;}catch(_){status('Please choose the PDF using the file picker.',true);return;}$('iwFile').dispatchEvent(new Event('change',{bubbles:true}));}});
// The context fields now directly edit the selected invoice. Never silently copy values to other invoices.
$('iwStamp')?.addEventListener('click',e=>{const b=e.target.closest('[data-stamp-pick]');if(!b)return;e.preventDefault();const el=$('iwShipment');el.value=b.dataset.stampPick;el.dispatchEvent(new Event('input',{bubbles:true}));});
$('iwContextTarget').addEventListener('change',e=>{
  selectedInvoice=Number(e.target.value)||0;
  syncContext();render();
  status('Reviewing Invoice '+(selectedInvoice+1)+'. Header edits apply only to this invoice.');
});
for(const [key,id] of Object.entries(CONTEXT_FIELDS)){
  const el=$(id);if(!el)continue;
  el.addEventListener('input',()=>{
    const doc=currentInvoice();if(!doc)return;
    const value=el.value;
    if(String(doc[key]??'')!==String(value)){
      setInvoiceContext(doc,key,value);
      root.querySelectorAll(`[data-invoice="${selectedInvoice}"] [data-approve]`).forEach(btn=>{btn.disabled=true;btn.setAttribute('aria-pressed','false');});
      updateContextStatus();
    }
  });
  el.addEventListener('change',()=>{
    const doc=currentInvoice();if(!doc)return;
    setInvoiceContext(doc,key,el.value);
    refreshContextTargets();render();syncContext();
  });
}
$('iwConfirmContext').addEventListener('click',()=>{
  if(!scan?.invoices?.length){status('Scan an invoice before confirming Invoice Details.',true);return;}
  // Read current input values (even when the field has not yet blurred).
  const doc=currentInvoice();
  for(const [k,id] of Object.entries(CONTEXT_FIELDS)){
    const val=$(id).value;
    setInvoiceContext(doc,k,val);
  }
  confirmHeader(selectedInvoice);
});
root.addEventListener('input',e=>{const el=e.target;const d=el.closest('[data-invoice]');if(!d)return;const i=Number(d.dataset.invoice),doc=scan?.invoices?.[i];if(!doc)return;if(el.dataset.docField){if(doc[el.dataset.docField]!==el.value){setInvoiceContext(doc,el.dataset.docField,el.value);d.querySelectorAll("[data-approve]").forEach(btn=>{btn.disabled=true;btn.setAttribute('aria-pressed','false');});updateContextStatus();}setInvoiceContext(doc,el.dataset.docField,el.value);}else if(el.dataset.lineField){const f=findLine(el.dataset.lineField);if(!f)return;const key=el.dataset.lineField.split(':')[2];f[key]=key==='netRM'?dec(el.value):key==='quantity'?Number(el.value):el.value;if(FEE_CONTEXT_KEYS.includes(key)){f._contextManual=f._contextManual||{};f._contextManual[key]=true;f._contextInherited=f._contextInherited||{};f._contextInherited[key]=false;}f.confirmed=false;}});
root.addEventListener('change',e=>{const el=e.target,d=el.closest('[data-invoice]');if(!d||!scan)return;const i=Number(d.dataset.invoice),doc=scan.invoices[i];if(el.dataset.docField){setInvoiceContext(doc,el.dataset.docField,el.value);refreshContextTargets();render();syncContext();return;}if(el.dataset.confirm){if(!isHeaderConfirmed(doc)){status('Confirm Invoice Details first.',true);render();return;}const f=findLine(el.dataset.confirm);if(f)f.confirmed=el.checked;render();return;}if(el.dataset.lineField){const f=findLine(el.dataset.lineField);if(!f)return;const k=el.dataset.lineField.split(':')[2];f[k]=k==='netRM'?dec(el.value):k==='quantity'?Number(el.value):k==='distanceKm'?(el.value===''?'':Number(el.value)):el.value;if(k==='distanceKm'){f._kmTyped=el.value!=='';f.distanceSource=el.value===''?'':'Typed by a person';if(el.value!==''&&window.BMRoadKm){const [o,d]=roadEnds(f,doc);if(o&&d)BMRoadKm.confirmKm(o,d,el.value).catch(()=>{});}}if(['origin','dest'].includes(k)&&!f._kmTyped){f.distanceKm='';f._kmKey='';}if(FEE_CONTEXT_KEYS.includes(k)){f._contextManual=f._contextManual||{};f._contextManual[k]=true;f._contextInherited=f._contextInherited||{};f._contextInherited[k]=false;}f.confirmed=false;if(k==='code'){f.stage=el.value.slice(0,2);f.service=serviceMap[el.value]||'';f.reason='Manually selected Service Code';f.warnings=[];}render();return;}if(el.dataset.sourceFeeCount!==undefined){doc.verifiedSourceFeeCount=el.value===''?'':Number(el.value);render();return;}if(el.dataset.sourcePagesChecked!==undefined){doc.sourcePagesReviewed=!!el.checked;render();return;}if(el.dataset.existing!==undefined){doc.allowExisting=el.checked;return;}if(el.dataset.mismatch!==undefined){doc.acceptMismatch=el.checked;return;}});
root.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b||!scan)return;
 if(b.dataset.approve){const f=findLine(b.dataset.approve);const i=Number(b.dataset.approve.split(':')[0]);const doc=scan.invoices[i];if(!isHeaderConfirmed(doc)){status('Confirm Invoice Details first.',true);return;}if(f){f.confirmed=!f.confirmed;render();}return;}
 if(b.dataset.preview){if(!sourceURL){status('PDF preview is only available for a PDF uploaded in this session.',true);return;}const own=scan?.invoices?.[Number(b.closest('[data-invoice]')?.dataset.invoice)]?.sourcePages;   // 1D81: of a PDF with several invoices each keeps its own pages, numbered from 1
  window.open(sourceURL+'#page='+encodeURIComponent(own?.[Number(b.dataset.preview)-1]||b.dataset.preview),'_blank','noopener,noreferrer');return;}
 if(b.dataset.add!==undefined){const d=scan.invoices[Number(b.dataset.add)];const f=newLine(d.pages?.[0]||1);f.lineNumber=d.fees.length+1;d.fees.push(f);fillBlankFeeContext(d);render();return;}
 if(b.dataset.remove){const [i,j]=b.dataset.remove.split(':').map(Number);scan.invoices[i].fees.splice(j,1);render();return;}
 if(b.dataset.resuggest){const f=findLine(b.dataset.resuggest);const text=f.description.toUpperCase();let code='';if(/\b(?:B\/?L|BILL OF LADING)\b/.test(text))code=/IMPORT|DESTINATION|ARRIVAL/.test(text)?'06A':'04A';else if(/FUMIGAT/.test(text))code='03C';else if(/\bTHC\b|TERMINAL HANDLING/.test(text))code=/IMPORT|DESTINATION|ARRIVAL/.test(text)?'06B':'04B';else if(/OCEAN FREIGHT|SEA FREIGHT/.test(text))code='05A';else if(/STORAGE/.test(text))code='03A';else if(/LOW LOADER|HAULAGE|TRANSPORT/.test(text))code='02G';else if(/FORWARDING|CUSTOMS/.test(text))code='04C';else if(/STUFFING/.test(text))code='03B';f.code=code;f.stage=code.slice(0,2);f.service=serviceMap[code]||'';f.reason=code?'Re-suggested after manual OCR correction':'No reliable match; choose manually';f.warnings=code==='04B'||code==='03B'?['Confirm actual location of service before approval']:code?[]:['Unknown description, manual classification required'];f.confirmed=false;render();return;}
 if(b.dataset.reconcile!==undefined){const doc=scan.invoices[Number(b.dataset.reconcile)];try{
   const r=await fetch('/api/invoice/reconcile',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({invoice:{...doc,headerConfirmed:isHeaderConfirmed(doc)},lines:doc.fees.filter(f=>f.confirmed)})});
   const report=await r.json();if(!r.ok)throw Error(report.error||'Reconciliation unavailable');
   status((report.ok?'Reconciliation ready. ':'Review required. ')+`Approved NET RM ${report.approvedNet||'—'}; Printed NET RM ${report.printedNet||'—'}. `+[...report.blocks,...report.warnings].join(' · '),!report.ok);
 }catch(e){status('Reconciliation unavailable: '+e.message,true);}return;}
 if(b.dataset.import!==undefined){importInvoice(Number(b.dataset.import));return;}
 if(b.dataset.pickInvoice!=null){pickInvoice(Number(b.dataset.pickInvoice));return;}
 if(b.dataset.viewImport){navigateToImported(b.dataset.viewImport);return;}
});
// Tab navigation fix scoped to this single view. Existing Journey / Insights / AI / Manage scripts untouched.
const earlierChoose=chooseView;
chooseView=function(view){if(view!=='invoice'){root.classList.add('hide');return earlierChoose(view);}ACTIVE_VIEW='invoice';document.querySelectorAll('.viewtabs [data-view]').forEach(tab=>{const selected=tab.dataset.view==='invoice';tab.classList.toggle('active',selected);tab.setAttribute('aria-selected',String(selected));});for(const id of ['timelineShell','insightsView','tableView','manageView','aiView','stagePills','emptyAll','controlbar'])document.getElementById(id)?.classList.add('hide');root.classList.remove('hide');};
const nav=document.querySelector('.viewtabs [data-view="invoice"]');nav?.addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();chooseView('invoice');},true);
function restoreImportedNavigation(){
 let pending=null;
 try{pending=JSON.parse(sessionStorage.getItem(savedTargetKey)||'null');}catch(e){return;}
 if(!pending||!['journey','table','manage'].includes(pending.view)||Date.now()-pending.created>300000)return;
 let count=0;
 const timer=setInterval(()=>{
   count++;
   const ready=(pending.ids||[]).every(id=>typeof byId!=='undefined' && byId.has(Number(id)));
   if(ready){
     clearInterval(timer);
     sessionStorage.removeItem(savedTargetKey);
     // Search by invoice number so the new fee lines are easy to spot.
     if(pending.view==='manage'){
       const search=document.getElementById('mgSearch');if(search){search.value=pending.invoiceRef;search.dispatchEvent(new Event('input',{bubbles:true}));}
     }
     chooseView(pending.view);
     // 1D21: typed into the search box like a person does — the stages below kept showing every fee
     if(pending.view!=='manage'&&pending.invoiceRef){const search=document.getElementById('search');if(search){search.value=pending.invoiceRef;search.dispatchEvent(new Event('input',{bubbles:true}));}}
     (document.querySelector('.main>.searchbar')||document.querySelector('.viewbar'))?.scrollIntoView({block:'start',behavior:'smooth'});
     return;
   }
   if(count>80){clearInterval(timer);sessionStorage.removeItem(savedTargetKey);}
 },100);
}
restoreImportedNavigation();
})();
