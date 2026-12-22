(()=>{'use strict';
/* 1C89: a comma is the next thing looked for ("sample co, j-12") — every part must be found; the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
const E=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state={quotes:[],quote:null,ocr:null,record:null,scanToken:'',sourceFile:'',evidence:null,csrf:'',role:'',previewEdits:{},step:'details',showAllFees:false,selectedFee:null,dashboardFilter:'all'};
let scanRequest=null;
function wizard(step){
 // V132A: Overview · Scan invoice · Review · Price history. Manager / COO work happens
 // inside the Review screen (workflow card), so legacy steps map to Review.
 if(step==='manager'||step==='coo')step='compare';
 const ready=!!state.record;
 if(!ready&&step==='compare'){msg('Open a review from the Overview, or scan a new invoice first',true);step='overview';}
 const previous=state.step;state.step=step;
 document.querySelectorAll('.bm-wizard [data-step]').forEach(b=>{const on=b.dataset.step===step;b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on));});
 const layout=document.querySelector('.layout');
 const overview=E('overviewView'),history=E('historyView');
 if(overview)overview.hidden=step!=='overview';
 if(history)history.hidden=step!=='history';
 if(layout)layout.hidden=!['details','compare'].includes(step);
 const heading=document.querySelector('.layout>main>.title-row h2');
 if(heading)heading.textContent=step==='compare'?'Invoice review':'Scan a supplier invoice';
 const aside=document.querySelector('.layout>aside');
 if(aside)aside.classList.toggle('bm-hide',step!=='details');
 const main=document.querySelector('.layout>main');
 if(main){main.classList.toggle('bm-stage-compare',step==='compare');main.classList.remove('bm-stage-coo','bm-stage-manager');}
 const label=E('vxReviewLabel');
 if(label)label.textContent=state.record?`${state.record.quotationNumber||''} · ${state.record.invoiceRef||''}`:'none open';
 if(step==='overview'&&typeof loadOverview==='function')loadOverview();
 if(step==='history'&&typeof renderHistoryTool==='function')renderHistoryTool();
 if(step==='compare'&&ready)render();
 if(step==='details'&&state.record&&previous!=='details'&&state.guideHtml){E('review').innerHTML=state.guideHtml;E('overall').textContent='New scan';}
 if(typeof window.vxScrollTop==='function')window.vxScrollTop();else window.scrollTo?.({top:0,behavior:'instant'});
}
document.querySelectorAll('.bm-wizard [data-step]').forEach(b=>b.onclick=()=>wizard(b.dataset.step));
function msg(t,bad=false){const m=E('message');if(!m)return;m.textContent=t;m.classList.toggle('error',bad);m.classList.add('vx-toast-on');clearTimeout(msg.timer);msg.timer=setTimeout(()=>m.classList.remove('vx-toast-on'),bad?9000:4800);m.onclick=()=>m.classList.remove('vx-toast-on');}
async function api(url,opt={}){let headers={...(opt.headers||{})};if(opt.method && opt.method!=='GET')headers['X-BM-CSRF']=state.csrf;
const r=await fetch(url,{credentials:'same-origin',cache:'no-store',...opt,headers});const v=await r.json();if(!r.ok)throw Error(v.error||`HTTP ${r.status}`);return v;}
async function busy(button,action){button.disabled=true;try{await action()}catch(e){msg(e.message,true);const f=E('flowCreate');if(f){f.disabled=false;f.textContent='Continue to AI Comparison →';const v=E('flowValidation');if(v)v.textContent='Cannot save yet: '+e.message;}}finally{button.disabled=false}}
async function init(){state.guideHtml=state.guideHtml||E('review').innerHTML;try{const a=await api('/api/auth/me'),q=await api('/api/quotation-board');state.csrf=a.csrf;state.role=a.user?.role||'';state.user=a.user||{};state.approver=canApproveUser(state.user);state.quotes=q.quotations||[];const chip=E('vxRole');if(chip){chip.hidden=false;chip.textContent=({user:'User',manager:'Manager',coo:'COO',admin:'Administrator'}[state.role]||state.role)+(state.approver&&!['manager','admin'].includes(state.role)?' · Approver':'')+' · '+(a.user?.displayName||a.user?.username||'');}
E('quote').innerHTML='<option value="">Choose job no.</option>'+state.quotes.map(x=>`<option value="${esc(x.id)}">${esc(x.quotationNumber||x.project||x.id)} · ${esc(x.project||'')}</option>`).join('');await loadRecords();const start=(location.hash||'').replace('#','');if(/^review=[a-f0-9-]{36}$/i.test(start))await openReview(start.slice(7));else if(/^check=/i.test(start))await vxCheckFor(start);else wizard(['details','history'].includes(start)?start:'overview');}catch(e){msg(e.message,true);const o=E('overviewView');if(o)o.innerHTML=`<div class="vx-empty"><b>Could not load verification data</b><span>${esc(e.message)}</span></div>`;}}
E('supplier').addEventListener('change',()=>{if(state.selecting||!state.ocr||state.record||!state.quote||!E('supplier').value)return;if(state.ocr.invoices?.length===1)vxRenderScan(state.ocr).catch(e=>msg(e.message,true));});
E('quote').onchange=async()=>{const id=E('quote').value;state.quote=null;E('supplier').innerHTML='<option value="">Loading…</option>';if(!id)return;
try{const o=await api('/api/quotation-board/'+id);state.quote=o.quotation;E('supplier').innerHTML='<option value="">Choose supplier</option>'+state.quote.suppliers.map(s=>`<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('')}catch(e){msg(e.message,true)}};
// Navigation stays in the parent workspace, never inside this iframe.
const returnQuote=new URLSearchParams(location.search).get('returnQuote');
const hasQuoteReturn=/^[a-f0-9-]{36}$/i.test(returnQuote||'');
if(hasQuoteReturn)E('goQuotation').textContent='← Return';
E('goQuotation').addEventListener('click',()=>{
 if(window.parent!==window&&window.frameElement?.id==='verificationFrame'){
  window.parent.postMessage({type:'BM_WORKSPACE_NAV',view:'quotation',returnFromReview:hasQuoteReturn?returnQuote:null},location.origin);
 }else{
  window.location.assign('quotation_workbench.html'+(hasQuoteReturn?'#quote='+returnQuote:''));
 }
});
E('pageMode').addEventListener('change',()=>{
 const selected=E('pageMode').value==='selected';
 E('pageRangeWrap').classList.toggle('hidden',!selected);
 E('pageScopeNotice').classList.toggle('hidden',!selected);
 E('completeInvoiceWrap').classList.toggle('hidden',!selected);E('completeInvoice').checked=false;
 E('pagesReviewed').checked=false;E('create').disabled=true;
});
E('pageRange').addEventListener('input',()=>{E('pagesReviewed').checked=false;E('completeInvoice').checked=false;E('create').disabled=true;});
function resetScanPreview(){
 scanRequest?.abort();
 state.record=null;state.ocr=null;state.previewEdits={};state.scanToken='';state.evidence=null;state.sourceFile='';
 state.quoteMatches=[];state.aiPickNote='';state.dashboardFilter='all';state.showAllFees=false;state.dups=[];
 E('invoiceRef').value='';E('feeCount').value='';E('supplierReason').value='';
 E('pagesReviewed').checked=false;E('currencyVerified').checked=false;E('completeInvoice').checked=false;
 E('create').disabled=true;
}
function showSelectedPdf(){
 resetScanPreview();
 wizard('details');
 E('message').classList.remove('vx-toast-on');
 const file=E('pdf').files[0];
 const label=document.querySelector('.vx-drop-name');
 if(label)label.textContent=file?file.name+' · '+(file.size/1048576).toFixed(1)+' MB':'';
 E('overall').textContent=file?'PDF selected · Ready to scan':'No invoice selected';
 E('review').innerHTML=file
  ?'<div class="notes" role="status">PDF selected. Choose the pages to scan, then click Scan invoice PDF.</div>'
  :'<div class="notes">Choose a PDF and click Scan invoice PDF to see the extracted fees.</div>';
}
E('clearScan').onclick=()=>{E('pdf').value='';showSelectedPdf();msg('Current scan cleared.');};
E('pdf').addEventListener('change',showSelectedPdf);
(function vxDropZone(){
 const input=E('pdf');const label=input?.closest('label');if(!input||!label||label.classList.contains('vx-drop'))return;
 label.classList.add('vx-drop');
 label.insertAdjacentHTML('beforeend','<span class="vx-drop-art" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 16V4m0 0-4.5 4.5M12 4l4.5 4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/></svg></span><span class="vx-drop-title">Drop the invoice PDF here</span><span class="vx-drop-sub">or click to choose · Scan starts when you press Scan invoice PDF</span><span class="vx-drop-name"></span>');
 const area=document.querySelector('.layout>aside')||label;
 const on=e=>{if([...(e.dataTransfer?.types||[])].includes('Files')){e.preventDefault();label.classList.add('over');}};
 const off=()=>label.classList.remove('over');
 area.addEventListener('dragover',on);area.addEventListener('dragenter',on);area.addEventListener('dragleave',e=>{if(!area.contains(e.relatedTarget))off();});
 area.addEventListener('drop',e=>{const f=[...(e.dataTransfer?.files||[])].find(x=>/\.pdf$/i.test(x.name));off();if(!f)return;e.preventDefault();const dt=new DataTransfer();dt.items.add(f);input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}));});
})();
function selectedPages(){
 if(E('pageMode').value!=='selected')return '';
 const spec=E('pageRange').value.trim();
 if(!spec||!/^\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*$/.test(spec))throw Error('Enter valid PDF page numbers, e.g. 3 or 3-5,10');
 const seen=new Set();
 for(const part of spec.split(',')){const [first,last]=part.trim().split(/\s*-\s*/).map(Number);const a=first,b=last||first;if(a<1||b<a||b>100000)throw Error('Invalid page range');for(let k=a;k<=b;k++){seen.add(k);if(seen.size>50)throw Error('Select no more than 50 PDF pages');}}
 return spec;
}
E('scan').onclick=()=>busy(E('scan'),async()=>{
 const file=E('pdf').files[0];
 if(!file||!/\.(pdf|png|jpe?g|webp|bmp|tiff?)$/i.test(file.name))throw Error('Choose the invoice PDF, or a photo / screenshot of it (PNG, JPEG)');
 if(file.size>25*1024*1024)throw Error('PDF is larger than 25 MB');
 const pages=selectedPages();
 resetScanPreview();
 scanRequest=new AbortController();
 const {signal}=scanRequest;
 msg(pages?`Scanning PDF page(s) ${pages}…`:'Scanning original PDF…');
 const scanJob=vxScanJob(),stopProgress=vxScanProgress(file,scanJob);
 try{
  const result=await api('/api/invoice-verification/scan',{method:'POST',headers:{'Content-Type':'application/pdf','X-Original-Filename':encodeURIComponent(file.name),'X-OCR':'1','X-Pages':pages,'X-Scan-Job':scanJob},body:file,signal});
  if(signal.aborted)return;
  state.ocr=result;state.scanToken=result.pdfScanToken;state.sourceFile=result.sourceFile||file.name;
  state.dups=[];
  if(result.invoices?.length===1&&(!state.quote||!E('supplier').value))await vxAutoPick(result,signal);
  else if(result.invoices?.length===1)await vxCheckDuplicates(result.invoices[0]);
  if(!signal.aborted)await vxRenderScan(result);
 }catch(error){
  if(signal.aborted)return;
  if(!state.ocr){
   E('overall').textContent='Scan failed';
   E('review').innerHTML=`<div class="notes">The scan did not finish: ${esc(error.message)}. Check the PDF and try again.</div>`;
  }
  throw error;
 }finally{stopProgress();scanRequest=null;}
});
// V136A: scan first, then AI chooses the quotation and supplier column (the reviewer can change it).
const vxDateFields=[
 ['flowInvoiceDate','invoiceDate','Invoice date'],
 ['flowServiceDate','serviceDate','Service date'],
 ['flowDeliveryDate','deliveryDate','Delivery date'],
 ['flowArrivalDate','arrivalDate','Arrival date']
];
function vxDisplayDate(value){
 return String(value||'').replace(/^(\d{4})-(\d{2})-(\d{2})$/,'$3/$2/$1');
}
// 1C99: a scanned year is easily misread (2026 → 2028 / 2020) and then puts the cost in the wrong month — a date in the
// future, or more than two years old, is pointed out next to the box until it is right
function vxDateDoubt(value){const m=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(vxDisplayDate(value).trim());if(!m)return '';
 const days=(Date.UTC(+m[3],+m[2]-1,+m[1])-Date.now())/864e5;
 return days>31?'This date is in the future — check the year on the invoice.':days<-730?'More than two years ago — check the year on the invoice.':''}
document.addEventListener('input',e=>{const t=e.target;if(t&&t.dataset&&'dateDoubt' in t.dataset){const n=t.parentElement.querySelector('.vx-date-doubt');if(n)n.textContent=vxDateDoubt(t.value)}});
function vxReadHeaderDate(id,label){
 const input=E(id),value=input?.value.trim()||'';
 if(!value)return '';
 const parts=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(value);
 if(parts){
  const [,day,month,year]=parts.map(Number);
  const date=new Date(Date.UTC(year,month-1,day));
  if(year>=2000&&year<=2050&&date.getUTCFullYear()===year&&date.getUTCMonth()===month-1&&date.getUTCDate()===day)
   return String(day).padStart(2,'0')+'/'+String(month).padStart(2,'0')+'/'+year;
 }
 input.closest('details').open=true;
 input.focus();
 throw Error(label+' must be a valid date in DD/MM/YYYY format.');
}
// 1C64: an invoice for a lorry shared by several jobs (from the quotation): each job's share of the NET
function vxSharedTrip(rec){const t=rec&&rec.sharedTrip;if(!t||!(t.count>1))return '';
 const net=(rec.lines||[]).reduce((a,l)=>{const v=Number(String(l.netRM??'').replace(/,/g,''));return a+(isFinite(v)?v:0)},0);
 const money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
 const parts=(t.jobs||[]).map(j=>{const rm=net?Math.round(net*(j.share||0))/100:null;return `<li><b>${esc(j.project||j.wo||j.doNo||'Job')}</b><span>${j.share??'—'} %</span>${rm!=null?`<em>RM ${money(rm)}</em>`:''}${j.drop?`<small>${esc(j.drop)}</small>`:''}</li>`}).join('');
 return `<section class="vx-shared" aria-label="Shared lorry"><div><b>One lorry, ${t.count} jobs</b><span>The quotation shares this lorry ${esc(t.label||'')} — each job's part of the invoice NET${net?' (RM '+money(net)+')':''}. Journey keeps the invoice whole under ${esc(rec.project||'its project')}; the shares are kept with every fee.</span></div><ul>${parts}</ul></section>`}
function vxSavedShipmentDetails(rec){
 const measure=rec.shipmentMeasurements||{};
 const fields=[
  ['Project Number',rec.project],
  ...vxDateFields.map(([,key,label])=>[label,vxDisplayDate(rec[key])]),
  ['Payment terms',rec.invoiceTerms],
  ['Default container (only if verified)',rec.defaultContainerVerified?rec.defaultContainer:''],
  ['Shipment packages / cases',measure.shipmentPackageCount],
  ['Shipment weight (kg)',measure.shipmentWeightKg],
  ['Shipment volume (m³)',measure.shipmentVolumeM3]
 ];
 return `<details class="anchor-panel vx-ship"><summary><span class="vx-ship-title"><b>Shipment &amp; invoice details</b><small>Saved with this review</small></span></summary><dl class="anchor-grid vx-saved-shipment">${fields.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value??'')||'—'}</dd></div>`).join('')}</dl></details>`;
}
function vxTripSummary(row){
 const equipment=[row.tonnage,row.lengthFt].filter(Boolean).join(' / ')||row.vehicleMarker||'Check source';
 return `<div class="fee-summary"><span>Service date <b>${esc(vxDisplayDate(row.serviceDate)||'Check source')}</b></span>
  <span>DO No <b>${esc(row.deliveryOrderRefs||'Check source')}</b></span>
  <span>Lorry <b>${esc(row.vehicleRegistration||'Check source')}</b></span>
  <span>Equipment <b>${esc(equipment)}</b></span></div>
  ${(row.warnings||row.ocrWarnings||[]).length?`<div class="notes">${esc((row.warnings||row.ocrWarnings).join(' · '))}</div>`:''}`;
}
function vxQuotePicker(){
 // V1B: the quotation and supplier are chosen on the left (job number → Supplier); 1C66: the likely ones are listed here, with why
 const c=(state.quoteMatches||[]).slice(0,4);
 const list=c.length?`<ul class="vx-pick-list">${c.map(m=>`<li><button type="button" class="vx-pick-use" data-vx-use="${esc(m.quotationId)}:${esc(m.supplierId)}"><b>${esc(m.quotationNumber||'Quotation')}</b> · ${esc(m.supplierName)}${m.project?' · '+esc(m.project):''}<span>Use</span></button><small>${esc((m.reasons||[]).join(' · '))}</small></li>`).join('')}</ul>`:'';
 return `<div class="notes vx-pick-hint">${c.length?'<b>Likely quotations for this invoice</b> — choose one, or pick the job number and supplier on the left.':'Choose the <b>Q-number</b> and <b>supplier</b> on the left — the comparison opens here as soon as both are chosen.'}${list}</div>`;
}
document.addEventListener('click',e=>{const o=e.target.closest&&e.target.closest('[data-dup-open]');if(o)openReview(o.dataset.dupOpen).catch(err=>msg(err.message,true))});
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-vx-use]');if(!b)return;const [q,sp]=b.dataset.vxUse.split(':');b.disabled=true;
 vxSelectQuote(q,sp).then(()=>state.ocr&&vxRenderScan(state.ocr)).catch(err=>{b.disabled=false;msg(err.message,true)})});
async function vxRenderScan(x){
const hasQuote=Boolean(state.quote&&E('supplier').value);
if(!x.invoices?.length){E('review').innerHTML='<div class="notes">OCR finished but found no invoice candidate. Try another page or inspect the PDF manually.</div>';throw Error('No invoice candidates. Review PDF manually.');}
if(x.invoices.length!==1){E('review').innerHTML=`<div class="notes">Detected ${x.invoices.length} invoice groups. Scan a single supplier invoice or select the relevant pages.</div>`;E('overall').textContent=x.invoices.length?`${x.invoices.length} invoices in one PDF`:'No invoice found';throw Error(`OCR found ${x.invoices.length} invoice groups. Scan an individual invoice PDF before verification.`);}
const inv=x.invoices[0];state.ocrSupplier=inv.supplier||'';E('invoiceRef').value=inv.invoiceRef||'';E('feeCount').value=inv.fees?.length||'';E('create').disabled=!hasQuote||!(inv.fees?.length);
const unresolved=(inv.fees||[]).filter(v=>v.netRM===null||v.netRM===undefined||v.netRM==='').length;
const alerts=(inv.qualityChecks||[]).length;
msg(`${state.aiPickNote?state.aiPickNote+' ':''}OCR extracted ${inv.fees?.length||0} fee candidates from ${x.pageCount} selected page(s) (${(x.pagesScanned||[]).join(', ')||'all'}). ${unresolved?unresolved+' missing NET amount(s). ':''}${alerts?alerts+' quality warning(s). ':''}Check the original PDF before saving.`,unresolved>0);state.aiPickNote='';
state.aiPickNote='';E('overall').textContent=`${inv.fees?.length||0} OCR candidates · Not approved`;
const candidates=(inv.fees||[]);
const rows=candidates.map((v,i)=>{
 const net=v.netRM===null||v.netRM===undefined||v.netRM===''?'Missing / review':Number.isFinite(Number(v.netRM))?'RM '+Number(v.netRM).toFixed(2):'Invalid / review';
 const name=v.description||v.feeDescription||v.service||'Unknown fee';
 return `<article class="fee preview-fee compact-fee" data-preview-row="${i}"><div class="title-row"><b>#${i+1} · ${esc(name)}</b><span class="pill warn">OCR · Pending</span></div>
 <div class="fee-summary"><span>NET <strong>${esc(net)}</strong></span><span>Page ${esc(v.page||v.pageNumber||'?')}</span><span class="preview-mark"></span></div>
 ${v.tripDetails?vxTripSummary(v):''}
 <div class="inline"><button type="button" class="ghost" data-preview-action="edit">Edit OCR</button><button type="button" class="ghost" data-preview-action="flag">Flag for review</button></div>
 <div class="preview-editor hidden"><div class="notes">Original OCR: <strong>${esc(name)}</strong> · The original value is preserved for audit.</div>
 <label style="margin-top:8px">Correct fee description<input class="preview-name" value="${esc(name)}" maxlength="900"></label>
 <div class="anchor-grid" style="margin-top:8px"><label>Verified QTY<input class="preview-qty" type="number" step="any" min="0.000001" max="100000" value="${esc(v.quantity??1)}"></label><label>Verified UOM<input class="preview-uom" maxlength="32" value="${esc(v.uom||'UNIT')}"></label><label>Verified NET (MYR)<input class="preview-net" type="number" step="0.01" min="0" value="${esc(v.netRM??'')}" placeholder="Unknown"></label></div>
 <label style="margin-top:8px">Reason (only when changing data or flagging)<textarea class="preview-reason" maxlength="500" placeholder="Reference the PDF page and explain what was wrong"></textarea></label>
 <label class="inline" style="margin-top:8px"><input class="preview-flag" type="checkbox" style="width:auto"> Request further review (no Journey posting)</label>
 <div class="inline" style="margin-top:8px"><button type="button" data-preview-action="apply">Confirm</button><button type="button" class="ghost" data-preview-action="cancel">Cancel</button></div></div>
 <p class="preview-applied info hidden"></p></article>`;}).join('');
const measure=inv.shipmentMeasurements||{};
const safeNum=v=>v==null||v===''?'':Number(v);
const originCandidate=inv.origin||state.quote?.meta?.origin||'';
const destinationCandidate=inv.dest||state.quote?.meta?.destination||'';
const chip=(k,v)=>v?`<span class="vx-ship-chip"><small>${k}</small>${esc(v)}</span>`:'';
const wTxt=safeNum(measure.shipmentWeightKg)!==''?Number(measure.shipmentWeightKg).toLocaleString('en-US',{maximumFractionDigits:3})+' kg':'';
const mTxt=safeNum(measure.shipmentVolumeM3)!==''?Number(measure.shipmentVolumeM3).toLocaleString('en-US',{maximumFractionDigits:3})+' m³':'';
const routeTxt=[originCandidate,destinationCandidate].filter(Boolean).join(' → ');
const projectChoices=new Set((inv.projectCandidates||[]).map(x=>String(x).trim().toUpperCase()).filter(Boolean));
const project=projectChoices.size>1?'':inv.shipment||state.quote?.meta?.projectNo||state.quote?.meta?.project||'';
const packageCount=Number(measure.shipmentPackageCount??inv.shipmentPackageCount);
const packages=Number.isSafeInteger(packageCount)&&packageCount>0&&packageCount<=999999999?packageCount:'';
const containerCandidate=typeof inv.container==='string'?inv.container.trim():'';
const dates=Object.fromEntries(vxDateFields.map(([id,key,label])=>[id,
 `<label>${label} · DD/MM/YYYY<input id="${id}" inputmode="numeric" maxlength="10" value="${esc(vxDisplayDate(inv[key]))}" placeholder="DD/MM/YYYY" data-date-doubt><small class="vx-date-doubt" role="status">${esc(vxDateDoubt(inv[key]))}</small></label>`
]));
const dateDoubt=vxDateFields.map(([,key])=>vxDateDoubt(inv[key])).find(Boolean)||'';
// V136C: shipment + invoice details folded like Invoice Intelligence; open it only when something needs checking.
const anchors=`<details class="anchor-panel vx-ship"${(measure.measurementConflicts||[]).length||(measure.measurementWarnings||[]).length||dateDoubt?' open':''}><summary><span class="vx-ship-title"><b>Shipment &amp; invoice details</b><small>project, route, dates and shipment measurements</small></span><span class="vx-ship-chips">${chip('Project',project)}${chip('Route',routeTxt)}${chip('Invoice date',vxDisplayDate(inv.invoiceDate)+(vxDateDoubt(inv.invoiceDate)?' — check the year':''))}${chip('Terms',inv.invoiceTerms)}${chip('Weight',wTxt)}${chip('Volume',mTxt)}${chip('Packages',packages)}</span><span class="pill warn">OCR · check</span></summary>
<p class="muted">Shipment-level weight / m³ are NOT the quantity for every fee. A single fee's route can differ from POL → POD.</p>
<div class="anchor-grid"><label>Origin / POL<input id="flowOrigin" maxlength="200" value="${esc(originCandidate)}" placeholder="From / POL"></label>
<label>Destination / POD<input id="flowDest" maxlength="200" value="${esc(destinationCandidate)}" placeholder="To / POD"></label>
<label>Project Number<input id="flowProject" maxlength="120" value="${esc(project)}" placeholder="e.g. PB0818"></label>
<label>Payment terms<input id="flowTerms" maxlength="80" value="${esc(inv.invoiceTerms||'')}" placeholder="e.g. 30 days"></label>
${dates.flowInvoiceDate}${dates.flowServiceDate}${dates.flowDeliveryDate}${dates.flowArrivalDate}
<label>Default container (only if verified)<input id="flowContainer" maxlength="80" placeholder="e.g. 40HC">${containerCandidate?`<small>OCR candidate: ${esc(containerCandidate)}</small>`:''}</label>
<label>Shipment packages / cases<input id="flowPackages" type="number" inputmode="numeric" min="1" max="999999999" step="1" value="${esc(packages)}" placeholder="Not printed"></label>
<label>Shipment weight (kg)<input id="flowWeight" type="number" step="any" min="0.001" value="${esc(safeNum(measure.shipmentWeightKg))}" placeholder="Not printed / unknown"></label>
<label>Shipment volume (m³)<input id="flowM3" type="number" step="any" min="0.001" value="${esc(safeNum(measure.shipmentVolumeM3))}" placeholder="Not printed / unknown"></label></div>
<label class="inline vx-container-confirm"><input id="flowContainerVerified" type="checkbox" style="width:auto"> I verified the default container on the invoice</label>

${(measure.measurementConflicts||[]).length?`<div class="info" role="alert">Conflicting OCR measurements: ${esc(measure.measurementConflicts.map(c=>`${c.field}: first pass ${c.initialOcr}, independent pass ${c.independentCrop}`).join(' · '))}. Verify printed values before approval.</div>`:''}
${(measure.measurementWarnings||[]).length?`<div class="info" role="alert">${esc(measure.measurementWarnings.join(' · '))}</div>`:''}
<div class="notes">${esc((measure.measurementEvidence||[]).join(' · ')||'No printed weight or m³ detected; leave blank if not supported by evidence.')}</div></details>`;
const pageChoice=E('pageMode').value==='selected';
const quotationSupplier=state.quote?.suppliers?.find(v=>v.id===E('supplier').value)?.name||'';
const scannerSupplier=inv.supplier||'Not reliably detected';
const sameSupplier=quotationSupplier&&scannerSupplier&&quotationSupplier.toUpperCase().replace(/[^A-Z0-9]/g,'').replace(/SDNBHD$/,'')===scannerSupplier.toUpperCase().replace(/[^A-Z0-9]/g,'').replace(/SDNBHD$/,'');
const supplierNotice=sameSupplier?`<details class="anchor-panel vx-ship supplier-review"><summary><span class="vx-ship-title"><b>Supplier ✓ ${esc(scannerSupplier)}</b><small>printed issuer matches the quotation supplier</small></span></summary><textarea id="flowSupplierReason" hidden>${esc(E('supplierReason').value||'')}</textarea></details>`:`<section class="anchor-panel supplier-review"><div class="title-row"><b>Supplier Identity · Review</b><span class="pill warn">Check names</span></div><div class="anchor-grid"><div class="notes">Quotation supplier<br><b>${esc(quotationSupplier)}</b></div><div class="notes">PDF supplier / OCR<br><b>${esc(scannerSupplier)}</b></div></div><p class="muted">Abbreviations may refer to the same legal entity. Check the invoice heading, not text similarity alone.</p><label>Supplier name reconciliation reason (if different)<textarea id="flowSupplierReason" maxlength="500" placeholder="e.g. CLS is the abbreviation of COMPLETE LOGISTIC SPECIALISTS SDN BHD shown on the PDF">${esc(E('supplierReason').value||'')}</textarea></label></section>`;
const flow=`<div class="scan-flow" id="scanFlow" role="region" aria-label="Proceed from OCR to quotation matching">
 <div><h3>${hasQuote?'Scan complete · Ready to compare':'Scan complete · Review OCR rows'}</h3>
 <p>${candidates.some(f=>f.tripDetails)?'Multi-trip invoice. Review the service date, route, DO and lorry for each fee. ':''}Compare with a quotation before sending the review for approval.</p></div>
 <div class="scan-stats"><span>${esc(x.pageCount||0)} page(s) scanned</span><span>${candidates.length} fee(s)</span><span>${unresolved} missing NET</span><span>${alerts} quality warning(s)</span></div>
 ${candidates.some(f=>f.tripDetails)?`<div class="scan-stats" aria-label="Printed invoice totals">
  <span>Subtotal: ${inv.summary?.netRM==null?'Check source':'RM '+fmtMoney(inv.summary.netRM)}</span>
  <span>SST: ${inv.summary?.sstRM==null?'Check source':'RM '+fmtMoney(inv.summary.sstRM)}</span>
  <span>Grand total: ${inv.summary?.grossRM==null?'Not read':'RM '+fmtMoney(inv.summary.grossRM)}</span></div>`:''}
 <div class="scan-verify"><label>Invoice number<input id="flowInvoiceRef" value="${esc(E('invoiceRef').value)}" maxlength="100"></label><label>Billable fee rows in original PDF<input id="flowFeeCount" type="number" min="1" max="100" value="${candidates.length}"></label>
 <label class="checkline wide"><input id="flowReviewed" type="checkbox"> I checked the invoice number, fee amounts, currency and original PDF</label>
 ${pageChoice?'<label class="checkline wide"><input id="flowCompleteInvoice" type="checkbox"> These selected pages contain the complete invoice and totals</label>':''}
 </div>
 ${unresolved?`<div class="advice">${unresolved} fee amount(s) are missing. Review and correct the original source before any approval.</div>`:''}
 ${vxDupHtml()}
 ${hasQuote?'<button type="button" id="flowCreate" class="flow-primary">Continue to AI Comparison →</button>':''}
 <p class="advice" id="flowValidation" role="status">${hasQuote?'This saves a review draft.':'Select a quotation and supplier to start comparison.'}</p>
 </div>`;
const previewTotal=candidates.reduce((n,v)=>n+(v.netRM!==null&&v.netRM!==undefined&&v.netRM!==''&&Number.isFinite(Number(v.netRM))?Math.round(Number(v.netRM)*100):0),0)/100;
const preview=`<details class="bm-scan-fee-disclosure" ${unresolved||!hasQuote||candidates.some(f=>f.tripDetails)?'open':''}><summary><span>OCR Fee Details · ${candidates.length} rows</span><span>Captured NET RM ${fmtMoney(previewTotal)}${unresolved?' · '+unresolved+' missing amount(s)':''} · Click to inspect ›</span></summary><div class="bm-scan-fees">${candidates.length?rows:'<div class="notes">No fee rows found. Check the PDF and scan again.</div>'}</div></details>`;
E('review').innerHTML=flow+(hasQuote?supplierNotice+anchors:vxQuotePicker())+preview;
E('review-focus').scrollIntoView({block:'start',behavior:'instant'});
setTimeout(()=>E('flowReviewed')?.focus(),40);
}
async function vxSelectQuote(quoteId,supplierId){
 E('quote').value=quoteId;await E('quote').onchange();
 if(!state.quote)throw Error('Quotation could not be loaded');
 E('supplier').value=supplierId;
 if(E('supplier').value!==supplierId)throw Error('Supplier column not found in this quotation');
 state.selecting=true;try{E('supplier').dispatchEvent(new Event('change',{bubbles:true}));}finally{state.selecting=false;}
}
// 1C66: what the quotation pick reads — the printed references and DO numbers too (our work order / PO, the lorry)
function vxPickBody(inv){return {supplier:inv.supplier,supplierShort:inv.supplierShort,invoiceRef:inv.invoiceRef||'',projectCandidates:inv.projectCandidates||[],printedRefs:(inv.printedRefs||[]).slice(0,20),
 fees:(inv.fees||[]).map(f=>({description:f.description,netRM:f.netRM,quantity:f.quantity,uom:f.uom,tonnage:f.tonnage,container:f.container,lengthFt:f.lengthFt,tripDetails:f.tripDetails,origin:f.origin,dest:f.dest,deliveryOrderRefs:f.deliveryOrderRefs||''}))}}
// 1C66: the same invoice number of the same supplier already being checked (any quotation) — shown at once after the scan
async function vxCheckDuplicates(inv){
 const ref=(inv&&inv.invoiceRef)||'';if(!ref){state.dups=[];return}
 try{const o=await api('/api/invoice-verification/duplicates?'+new URLSearchParams({ref,supplier:inv.supplier||inv.supplierShort||''}));state.dups=o.duplicates||[]}catch(_){state.dups=state.dups||[]}}
const VX_DUP_STAGE={USER_REVIEW:'being prepared',MANAGER_REVIEW:'with the manager',COO_REVIEW:'with the COO',COO_APPROVED:'approved',RETURNED_USER:'returned to the user',RETURNED_MANAGER:'returned to the manager'};
function vxDupHtml(){const d=state.dups||[];if(!d.length)return '';
 return `<div class="vx-dup" role="alert"><b>This invoice is already being checked</b><ul>${d.map(x=>`<li><button type="button" class="vx-dup-open" data-dup-open="${esc(x.id)}">${esc(x.invoiceRef)} · ${esc(x.supplier)} · ${esc(x.quotationNumber||'')}</button> <span>${esc(VX_DUP_STAGE[x.stage]||x.stage)}${x.createdBy?' · added by '+esc(x.createdBy):''}${x.createdAt?' · '+esc(String(x.createdAt).slice(0,10)):''}</span></li>`).join('')}</ul>
 <p>Paying it again would pay it twice. Open the review above, or — only if the supplier really used the same number for another invoice — tick:</p>
 <label class="checkline"><input id="flowDupOk" type="checkbox"> This is a different invoice with the same number</label></div>`}
async function vxAutoPick(x,signal){
 const inv=x.invoices[0];
 let out;try{out=await api('/api/invoice-verification/suggest-quotation',{method:'POST',signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({invoice:vxPickBody(inv)})});}
 catch(e){out={candidates:[],confident:false};}
 if(signal.aborted)return;
 const c=out.candidates||[];state.dups=out.duplicates||[];
 if(out.confident&&c[0]){await vxSelectQuote(c[0].quotationId,c[0].supplierId);state.aiPickNote=`AI matched ${c[0].quotationNumber} · ${c[0].supplierName} (${c[0].workLink?(c[0].reasons[0]||'work order on the invoice'):c[0].feeMatches+'/'+c[0].feeCount+' fees'}).`;return true;}
 state.quoteMatches=c;
 try{const sel=E('quote'),ids=[...new Set(c.map(m=>m.quotationId))];
  for(const id of ids.slice().reverse()){const o=[...sel.options].find(x=>x.value===id);if(o){if(!o.textContent.startsWith('★ '))o.textContent='★ '+o.textContent;sel.insertBefore(o,sel.options[1]||null);}}}catch(_){}
 state.aiPickNote=c.length?'Choose the quotation linked to this invoice.':'No matching quotation found. You can still review the OCR rows.';
 return false;
}
// V1C·13: the scan reports where it is (page 3 of 8, OCR, checking) — the steps follow the server, not the clock
function vxScanJob(){return 'vx'+Date.now().toString(36)+Math.random().toString(36).slice(2,8)}
function vxScanProgress(file,job){
 const box=E('review');if(!box)return ()=>{};
 const pages=E('pageMode').value==='selected'?(E('pageRange').value||'selected pages'):'all pages';
 const steps=['Reading the PDF','Running OCR on each page','Finding fee rows & totals','Checking amounts twice'];
 box.innerHTML=`<div class="vx-scanning" role="status" aria-live="polite"><div class="vx-scan-doc"><i></i><span></span><span></span><span></span><span></span></div><div class="vx-scan-text"><b>Scanning ${esc(file.name)}</b><small>${esc(pages)} · <span data-elapsed>0s</span></small><ol>${steps.map((t,i)=>`<li data-s="${i}">${t}</li>`).join('')}</ol><div class="vx-scan-bar" aria-hidden="true"><i></i></div><small class="vx-scan-live" data-live></small></div></div>`;
 E('overall').textContent='Scanning…';
 const t0=Date.now();
 const tick=setInterval(()=>{const sec=Math.round((Date.now()-t0)/1000);const el=box.querySelector('[data-elapsed]');if(el)el.textContent=sec+'s';if(live)return;const k=Math.min(steps.length-1,Math.floor(sec/4));const bi=box.querySelector('.vx-scan-bar i');if(bi)bi.style.width=Math.min(90,6+sec*3)+'%';box.querySelectorAll('li[data-s]').forEach(li=>{const n=Number(li.dataset.s);li.classList.toggle('done',n<k);li.classList.toggle('now',n===k);});},400);
 let live=null,poll=null;
 if(job){const ask=async()=>{try{const r=await fetch('/api/scan/progress?job='+encodeURIComponent(job),{credentials:'same-origin'});if(!r.ok)return;const p=await r.json();if(!p||!p.stage)return;live=p;
   const k={reading:0,ocr:1,checking:2}[p.stage]??1;box.querySelectorAll('li[data-s]').forEach(li=>{const n=Number(li.dataset.s);li.classList.toggle('done',n<k);li.classList.toggle('now',n===k);});
   const bar=box.querySelector('.vx-scan-bar i'),txt=box.querySelector('[data-live]');const frac=p.pages>1?Math.min(1,(p.page||0)/p.pages):(k+1)/4;
   if(bar)bar.style.width=Math.max(4,Math.round(frac*100))+'%';if(txt)txt.textContent=p.pages>1?`${Math.min(p.pages,p.page||0)} of ${p.pages} pages read`:'';}catch(_){}};
  poll=setInterval(ask,900);setTimeout(ask,350)}
 return ()=>{clearInterval(tick);if(poll)clearInterval(poll)};
}
function syncFlowFields(){
 const map=[['flowInvoiceRef','invoiceRef'],['flowFeeCount','feeCount'],['flowCompleteInvoice','completeInvoice']];
 for(const [from,to] of map){const a=E(from),b=E(to);if(a&&b){if(a.type==='checkbox')b.checked=a.checked;else b.value=a.value;}}
 const reviewed=!!E('flowReviewed')?.checked;E('pagesReviewed').checked=reviewed;E('currencyVerified').checked=reviewed;
}
// Use exactly the existing server-side draft checks: the prominent action only guides the user to them.
E('review').addEventListener('click',e=>{
 if(e.target.id!=='flowCreate')return;
 syncFlowFields();
 const issues=[];
 if(!E('invoiceRef').value.trim())issues.push('Enter the invoice number');
 if(!(Number(E('feeCount').value)>0))issues.push('Confirm the number of billable fee rows');
 if(!E('pagesReviewed').checked||!E('currencyVerified').checked)issues.push('Confirm invoice details against the original PDF');
 if(E('pageMode').value==='selected'&&!E('completeInvoice').checked)issues.push('Confirm the selected pages contain the full invoice');
 if((state.dups||[]).length&&!E('flowDupOk')?.checked)issues.push('This invoice number is already being checked — open that review, or tick that it is a different invoice');
 if(E('flowSupplierReason'))E('supplierReason').value=E('flowSupplierReason').value.trim();
 if(issues.length){E('flowValidation').textContent='Before continuing: '+issues.join(' · ');E('flowValidation').focus();return;}
 E('flowCreate').disabled=true;E('flowCreate').textContent='Saving review & opening workbench…';
 E('create').click();
});
// OCR preview is editable. Corrections remain provisional until a server-side review draft is saved.
E('review').addEventListener('click',e=>{
 const btn=e.target.closest('button[data-preview-action]');if(!btn)return;
 const card=btn.closest('[data-preview-row]');if(!card)return;
 const i=Number(card.dataset.previewRow),action=btn.dataset.previewAction;
 const editor=card.querySelector('.preview-editor');
 if(action==='edit'||action==='flag'){
   editor.classList.remove('hidden');if(action==='flag'){card.querySelector('.preview-flag').checked=true;card.querySelector('.preview-reason').focus();}return;
 }
 if(action==='cancel'){editor.classList.add('hidden');return;}
 if(action!=='apply')return;
 const original=state.ocr?.invoices?.[0]?.fees?.[i]?.description||'';
 const corrected=card.querySelector('.preview-name').value.trim();
 const reason=card.querySelector('.preview-reason').value.trim();
 const flagged=card.querySelector('.preview-flag').checked;
 const qtyText=card.querySelector('.preview-qty').value.trim(),netText=card.querySelector('.preview-net').value.trim(),uom=card.querySelector('.preview-uom').value.trim();
 const qty=Number(qtyText),net=netText===''?null:Number(netText);
 const originalFee=state.ocr?.invoices?.[0]?.fees?.[i]||{};
 const changedQty=Math.abs(qty-Number(originalFee.quantity??1))>0.000001;
 const changedNet=netText!=='' && (originalFee.netRM==null||Math.abs(net-Number(originalFee.netRM))>0.000001);
 const changedUom=uom!==(originalFee.uom||'UNIT');
 if(!qtyText||!Number.isFinite(qty)||qty<=0||qty>100000)return msg('Quantity must be a valid positive number',true);
 if(netText!==''&&(!Number.isFinite(net)||net<0||net>1000000000))return msg('NET amount must be a valid non-negative MYR amount',true);
 if(!uom||uom.length>32)return msg('Enter a valid UOM',true);
 if(corrected.length<2)return msg('Fee description is required',true);
 if((corrected!==original||changedQty||changedNet||changedUom||flagged)&&reason.length<10)return msg('Explain OCR correction / flag reason (at least 10 characters)',true);
 state.previewEdits[i]={description:corrected,quantity:qty,uom,netRM:net,reason,flagged};
 card.querySelector('.preview-applied').textContent=(corrected!==original||changedQty||changedNet||changedUom?'Correction prepared · ':'')+(flagged?'Flag prepared · ':'')+'Save as Verification Draft to record it and unlock matching / history / COO review.';
 card.querySelector('.preview-applied').classList.remove('hidden');
 card.querySelector('.title-row b').textContent=`#${i+1} · ${corrected}`;
card.querySelector('.fee-summary strong').textContent=net===null?'Missing / review':'RM '+net.toFixed(2);
 editor.classList.add('hidden');msg('Change prepared. Create Verification Draft to save the audit trail.');
});
E('create').onclick=()=>busy(E('create'),async()=>{
if(!state.ocr?.invoices?.length)throw Error('Scan a PDF first');if(!E('pagesReviewed').checked)throw Error('Check all selected PDF pages and invoice fee rows first');if(E('pageMode').value==='selected'&&!E('completeInvoice').checked)throw Error('Confirm that selected pages contain the entire invoice before creating a verification draft');
if([...E('review').querySelectorAll('.preview-editor')].some(el=>!el.classList.contains('hidden')))throw Error('Apply or cancel open OCR corrections before creating the draft');
const inv=state.ocr.invoices[0],invoiceRef=E('invoiceRef').value.trim();
if(!invoiceRef)throw Error('Invoice number required');inv.invoiceRef=invoiceRef;
if(E('flowSupplierReason'))E('supplierReason').value=E('flowSupplierReason').value.trim();
// A prior draft is not a dead end. Reopen it without duplicating original invoice/evidence.
const existingList=await api('/api/invoice-verification');
const existing=(existingList.records||[]).find(r=>r.quoteId===state.quote?.id&&r.supplierId===E('supplier').value&&String(r.invoiceRef||'').trim().toUpperCase()===invoiceRef.toUpperCase());
if(existing){const loaded=await api('/api/invoice-verification/'+existing.id);state.record=await refreshLegacyMatches(loaded.record);wizard('compare');await loadRecords();msg('Existing verification reopened. Review and continue from the saved draft; no duplicate created.');return;}
// Validate the shipment header before saving the original PDF or creating a draft.
const val=id=>E(id)?.value?.trim()||'';
const weight=val('flowWeight'),m3=val('flowM3'),packages=val('flowPackages');
for(const [name,v] of [['weight',weight],['m³',m3]])if(v && (!Number.isFinite(Number(v))||Number(v)<=0))throw Error('Invalid '+name+'; use a positive number or leave it blank');
if(E('flowPackages')?.validity.badInput || (packages&&(!Number.isSafeInteger(Number(packages))||Number(packages)<1||Number(packages)>999999999))){
 E('flowPackages').closest('details').open=true;E('flowPackages').focus();
 throw Error('Shipment packages / cases must be a positive whole number.');
}
const container=val('flowContainer');
if(container&&!E('flowContainerVerified')?.checked){
 E('flowContainer').closest('details').open=true;E('flowContainerVerified').focus();
 throw Error('Verify the default container against the invoice, or leave it blank.');
}
const dates=Object.fromEntries(vxDateFields.map(([id,key,label])=>[key,vxReadHeaderDate(id,label)]));
Object.assign(inv,dates,{shipment:val('flowProject'),origin:val('flowOrigin'),dest:val('flowDest'),
 invoiceTerms:val('flowTerms'),defaultContainer:container,defaultContainerVerified:Boolean(container)});
inv.shipmentMeasurements={...(inv.shipmentMeasurements||{}),shipmentWeightKg:weight?Number(weight):null,
 shipmentVolumeM3:m3?Number(m3):null,shipmentPackageCount:packages?Number(packages):null,
 measurementEvidence:[...(inv.shipmentMeasurements?.measurementEvidence||[]),'Human-edited shipment context from Verification preview; approval still requires source confirmation'],measurementStatus:'REVIEWED_CANDIDATE_NOT_APPROVED'};
if(!state.evidence){const r=await api('/api/invoice-verification/evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pdfScanToken:state.scanToken,sourceFile:state.sourceFile})});state.evidence=r.evidence;}
// The evidence library de-duplicates by file content; use the name it stored for this exact PDF.
const d={quoteId:state.quote.id,supplierId:E('supplier').value,invoiceRef,invoice:inv,sourceFile:state.evidence.name||state.sourceFile,pdfDocumentId:state.evidence.id,
sourcePagesReviewed:true,sourcePageSelection:E('pageMode').value==='selected'?selectedPages():'',selectedInvoiceComplete:E('pageMode').value!=='selected'||E('completeInvoice').checked,currencyConfirmedRM:E('currencyVerified').checked,verifiedSourceFeeCount:Number(E('feeCount').value),supplierMismatchReason:E('supplierReason').value,duplicateOk:!!E('flowDupOk')?.checked};
const x=await api('/api/invoice-verification',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});
state.record=x.record;
const queued=Object.entries(state.previewEdits).sort((a,b)=>Number(a[0])-Number(b[0]));
let applied=0, processedRows=0, pendingError='';
for(const [index,edit] of queued){
 const line=state.record.lines[Number(index)];if(!line)continue;
 try{
  const changed=edit.description!==line.description||Math.abs(edit.quantity-Number(line.quantity??1))>0.000001||edit.uom!==line.uom||(edit.netRM!==null&&Number(edit.netRM)!==Number(line.netRM));
  if(changed){
   const updated=await api(`/api/invoice-verification/${state.record.id}/lines/${line.id}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({description:edit.description,quantity:edit.quantity,uom:edit.uom,...(edit.netRM===null?{}:{netRM:edit.netRM}),ocrCorrectionReason:edit.reason})});
   state.record=updated.record;applied++;
  }
  if(edit.flagged){
   if(canApprove()){
    const flagged=await api(`/api/invoice-verification/${state.record.id}/lines/${line.id}/flag`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason:edit.reason})});
    state.record=flagged.record;
   }else{
    const reviewRequest=await api(`/api/invoice-verification/${state.record.id}/lines/${line.id}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason:edit.reason})});
    state.record=reviewRequest.record;
   }applied++;
  }
  processedRows++;
 }catch(err){pendingError=`Row ${Number(index)+1}: ${err.message}`;break;}
}
if(pendingError)state.previewEdits=Object.fromEntries(queued.slice(processedRows));else state.previewEdits={};wizard('compare');E('review-focus').scrollIntoView({block:'start',behavior:'instant'});await loadRecords();
msg(pendingError?`Review draft saved, but one correction was not applied: ${pendingError}. Open the fee and edit it manually.`:`Review draft saved. ${applied} correction/flag action(s) recorded. Expand fee cards for matching, History Graph, Flag and COO confirmation. Nothing was added to Journey.`,Boolean(pendingError));
});
const v120AutoRematched=new Set();
async function refreshLegacyMatches(rec){
 if(!rec?.id||v120AutoRematched.has(rec.id)||!['USER_REVIEW','RETURNED_USER'].includes(rec.workflowStage||'USER_REVIEW')||!canPrepare())return rec;
 v120AutoRematched.add(rec.id);
 if(!(rec.lines||[]).some(x=>!['Confirmed','VerifiedQuotation'].includes(x.status)))return rec;
 try{
  const d=await api(`/api/invoice-verification/${encodeURIComponent(rec.id)}/rematch`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  return d.record||rec;
 }catch(err){console.warn('Existing review matching refresh could not run:',err.message);return rec;}
}
async function loadRecords(){const d=await api('/api/invoice-verification');E('saved').innerHTML=(d.records||[]).map(r=>`<button class="entry" data-open="${esc(r.id)}">${esc(r.quotationNumber)} · ${esc(r.invoiceRef)}<br><small>${esc(r.supplier)} · ${esc((r.workflowStage||'USER_REVIEW').replaceAll('_',' '))} · ${r.confirmed}/${r.lines} COO approved</small></button>`).join('')||'<small>No reviews yet</small>';}
E('saved').onclick=async e=>{const b=e.target.closest('[data-open]');if(!b)return;await busy(b,async()=>{const d=await api('/api/invoice-verification/'+b.dataset.open);state.record=await refreshLegacyMatches(d.record);state.postCodes=null;state.journeyDraft=null;state.wf={};state.dashboardFilter='all';state.showAllFees=false;wizard('compare');E('review-focus').scrollIntoView({block:'start',behavior:'instant'});msg('Review loaded')})};
const STAGE_NAMES={USER_REVIEW:'User reviewing',MANAGER_REVIEW:'Manager reviewing',COO_REVIEW:'Pending Manager approval',COO_APPROVED:'Approved',RETURNED_USER:'Returned to User',RETURNED_MANAGER:'Returned to Manager'};
const can=(...roles)=>roles.includes(state.role);
const revCan=()=>window.BMReview?BMReview.can():can('coo','admin');   // 1C52: the Review right
const revMine=rec=>window.BMReview?BMReview.mine(rec):!!rec.cooReviewedAt;
// 1C36: two levels — 1 Prepared By (user), 2 Approved By (manager decides every fee and approves). The approval step
// keeps its old internal name COO_REVIEW; the COO only marks an approved invoice as reviewed.
/* 1C91: the approving step goes with the Approve right (administrators; Manager accounts unless an administrator took it
   away; anyone given it) — the same rule as the server; the preparer's steps stay with user accounts (also approvers)
   and with a manager who cannot approve. Delete and Journey keep the account's own role. */
function canApproveUser(u){u=u||{};if(u.role==='admin')return true;const p=u.permissions||{};return p.approve==null?u.role==='manager':p.approve==='edit'}
const canApprove=()=>!!state.approver;
const canPrepare=()=>can('user','admin')||(state.role==='manager'&&!state.approver);
const stageOf=()=>state.record?.workflowStage||'USER_REVIEW';
const readonly=()=>stageOf()==='COO_APPROVED'||(stageOf()==='COO_REVIEW'&&!canApprove())||(stageOf()==='MANAGER_REVIEW'&&!canApprove());
const actionHtml=(action,title,klass='')=>`<button type="button" data-action="${action}" class="${klass}">${title}</button>`;
function workflowPanel(rec){
 const stage=stageOf(),n=rec.lines.length,approved=rec.lines.filter(x=>x.status==='VerifiedQuotation').length;
 const workflow=rec.workflowHistory||[];
 let actions='';
 if(['USER_REVIEW','RETURNED_USER'].includes(stage)&&canPrepare())actions=actionHtml('user-complete','✓ Complete User Review');
 if(['MANAGER_REVIEW','RETURNED_MANAGER'].includes(stage)&&canApprove())actions=actionHtml('manager-submit','Move to approval →')+actionHtml('return-user','↩ Return to User','ghost');
 if(stage==='COO_REVIEW'&&canApprove())actions=actionHtml('coo-finalize','✓ Approve · Finalize')+actionHtml('return-user','↩ Return to User','ghost');
 const history=workflow.slice(-4).reverse().map(x=>`<span>${esc(x.action.replaceAll('_',' '))} · ${esc(x.by)} · ${esc(x.at)}${x.reason?' · '+esc(x.reason):''}</span>`).join('<br>');
 const description=stage==='USER_REVIEW'||stage==='RETURNED_USER'?'User checks AI matches, explains meaningful differences, or records that evidence is pending.':stage==='MANAGER_REVIEW'||stage==='RETURNED_MANAGER'?'Manager checks the explanation and evidence. Return unclear fees to User or submit to COO.':stage==='COO_REVIEW'?'COO checks significant differences and original PDF, then approves fees or returns the invoice.': 'Final decisions recorded. No Journey / ACTUAL posting performed.';
 return `<div class="bm-workflow-toolbar"><div class="title-row"><b>${esc(STAGE_NAMES[stage]||stage)}</b><span class="pill">${approved}/${n} fee decisions</span></div><p style="margin:0">${esc(description)}</p><div class="bm-approval-actions">${actions}</div><small>${history||'No hand-off actions yet.'}</small></div>`;
}
function closeSide(){const panel=E('bmDetailSide'),overlay=E('bmDetailOverlay');if(panel)panel.hidden=true;if(overlay)overlay.hidden=true;}
function feeDiagnosis(r,q,delta,split=false){
 // Primary finding (one line) for dashboard rows. Precedence is stable since V129A.
 // The full, evidence-level investigation lives in investigateFee().
 const flags=Array.isArray(r.flags)?r.flags:[];
 const inv=typeof investigateFee==='function'?investigateFee(r,q,null):null;
 const sig=k=>inv?.signals?.find(x=>x.key===k);
 const transport=/transport|lorry|haulage|trucking|delivery|low.loader|trip|freight|prime mover/i.test(String(r.description||'')+' '+String(q?.description||''));
 const ie=equipmentOf(r,'invoice'),qe=equipmentOf(q,'quote');
 const equipment=flags.includes('EQUIPMENT_MISMATCH')||equipmentConflict(ie,qe).length>0;
 if(!q)return {key:'new',label:'Invoice charge has no matched quotation fee',question:sig('new')?.ask||'Check whether the service was quoted under another name, is a separately authorized extra, or needs a revised quotation. Do not assume the charge is valid.'};
 if(q.total===null||q.total===undefined||String(q.total).trim()==='')return {key:'unpriced',label:'Matched fee has no priced quotation total',question:'Confirm the quoted rate, quantity, FX and scope before calculating any difference. Missing quoted amounts cannot be treated as RM0.'};
 if(split&&Array.isArray(q.includes)&&q.includes.length){const peers=(state?.record?.lines||[]).filter(x=>x.quoteRowId===q.id);const sum=peers.reduce((n,x)=>n+(Number(x.netRM)||0),0);const same=Math.abs(sum-Number(q.total))<=.02;
  return {key:'split',label:same?`Covered by “${q.description}” — combined RM ${fmtMoney(sum)} matches the inclusive price`:`Covered by “${q.description}” — combined RM ${fmtMoney(sum)} vs inclusive price RM ${fmtMoney(q.total)}`,question:`The quotation prices ${q.includes.join(', ')} together as one inclusive amount. Compare the combined NET of all ${peers.length} linked invoice fee(s) with RM ${fmtMoney(q.total)}; an included charge billed again on top would be a double charge.`};}
 if(split)return {key:'split',label:'Several invoice fees share one quoted line',question:'Compare the combined NET for all linked invoice fees with the single quoted total. Confirm no charges or tax have been counted twice.'};
 if(equipment){const c=equipmentConflict(ie,qe);return {key:'equipment',label:c.length?`Equipment differs: ${c.map(x=>`invoice ${x.invoice} vs quoted ${x.quote}`).join(', ')}`:'Equipment or tonnage may differ',question:'Check the booked versus actual equipment/lorry size, dispatch or trip record, and any authorized change.'};}
 if(flags.includes('SERVICE_EVIDENCE_REQUIRED'))return {key:'service',label:'Service / transport proof is not verified',question:'Request DO, gate pass, trip record or POD. Matching price alone does not prove the lorry departed.'};
 if(flags.includes('QUANTITY_MISMATCH'))return {key:'quantity',label:sig('quantity')?.title||'Quantity / billing basis may have changed',question:'Verify actual quantity, CBM, weight, container count, billing unit and rate with source documents.'};
 if(delta!==null&&Number.isFinite(delta)&&Math.abs(delta)>.02){
  const pct=Number(q.total)?` (${delta>0?'+':'−'}${Math.abs(delta/Number(q.total)*100).toFixed(1)}%)`:'';
  const why=inv?.signals?.find(x=>['tax','multiple','surcharge','rounding','unitrate'].includes(x.key));
  return {key:'price',label:`${delta>0?`Invoice is RM ${fmtMoney(Math.abs(delta))} above quotation`:`Invoice is RM ${fmtMoney(Math.abs(delta))} below quotation`}${pct}${why?' · '+why.short:''}`,question:why?.ask||'Check rate revisions, quantity, surcharge, currency conversion or supplier adjustment. These are possible checks, not confirmed explanations; ask the User for evidence.'};
 }
 if(flags.includes('UOM_MISMATCH'))return {key:'quantity',label:'Billing unit differs from quotation',question:'Verify the printed billing unit and rate basis before approval.'};
 if(flags.includes('OCR_REVIEW_REQUIRED'))return {key:'ocr',label:'OCR amount or fee identity needs checking',question:'Compare the printed PDF line, NET, SST and Gross before confirming the charge.'};
 return {key:'clear',label:'No price difference detected on this matched fee',question:transport?'Check dispatch / delivery evidence separately if this is a transport service.':'COO still checks source evidence and authorization before final approval.'};
}
// V130A · Reason categories the User picks with keys 1–9 (stored as reasonCategory + text).
const REASON_CATEGORIES=[
 {key:'RATE_REVISED',label:'Supplier rate revised'},
 {key:'EXTRA_QUANTITY',label:'Extra quantity / trips'},
 {key:'EQUIPMENT_CHANGED',label:'Different lorry / equipment'},
 {key:'ADDITIONAL_SERVICE',label:'Extra service not quoted'},
 {key:'WAITING_DETENTION',label:'Waiting / detention / overtime'},
 {key:'TAX_INCLUDED',label:'SST / tax in amount'},
 {key:'OCR_ERROR',label:'OCR / data error'},
 {key:'AWAITING_SUPPLIER',label:'Waiting supplier explanation'},
 {key:'OTHER',label:'Other'}];
function feeNavIds(){
 const d=dashboardData(state.record);
 const order={variance:0,unmatched:1,evidence:2,matched:3,approved:4};
 return d.rows.slice().sort((a,b)=>order[a.className]-order[b.className]||a.index-b.index);
}
const SIDE_SUPPORT_TYPES=[['OTHER','Other supporting document'],['REVISED_QUOTE','Revised quotation'],
 ['DO','Delivery Order'],['POD','Proof of Delivery'],['TRIP_RECORD','Trip record'],['GATE_PASS','Gate pass']];
function sideSupportList(rec,line){
 return (line.supportDocuments||[]).map(d=>`<div class="history-row"><a class="bm-fee-document-link" target="_blank" rel="noopener" href="/api/invoice-verification/${encodeURIComponent(rec.id)}/lines/${encodeURIComponent(line.id)}/support/${encodeURIComponent(d.id)}">${esc(d.docType)} · ${esc(d.filename)}</a></div>`).join('')||'<p class="bm-muted">No supporting document uploaded.</p>';
}
const sideSupportFields=`<details class="bm-explain-attachment"><summary>＋ Upload supporting document</summary>
 <div class="bm-explain-upload-fields"><label>Document type<select class="bm-explain-support-type">${SIDE_SUPPORT_TYPES.map(([key,label])=>`<option value="${key}">${label}</option>`).join('')}</select></label>
 <label>File (PDF, PNG or JPEG · max 8 MB)<input class="bm-explain-support-file" type="file" accept=".pdf,.png,.jpg,.jpeg"></label>
 <button type="button" class="vx-btn" data-side-upload>Attach file</button></div>
 <p class="bm-explain-status bm-explain-upload-status" role="status"></p></details>`;
function showSide(lineId){
 const rec=state.record,r=rec?.lines?.find(x=>x.id===lineId);if(!r)return;
 state.selectedFee=lineId;
 const q=rec.quoteFeeOptions?.find(x=>x.id===r.quoteRowId);
 const peers=q?(rec.lines||[]).filter(x=>x.quoteRowId===q.id):[];
 const validMoney=x=>x!==null&&x!==undefined&&String(x).trim()!==''&&Number.isFinite(Number(x));
 const grouped=peers.length>1;
 const completeGroup=grouped&&peers.every(x=>validMoney(x.netRM));
 const scopedInvoice=grouped?(completeGroup?peers.reduce((sum,x)=>sum+Math.round(Number(x.netRM)*100),0)/100:null):(validMoney(r.netRM)?Number(r.netRM):null);
 const difference=q&&validMoney(q.total)&&scopedInvoice!==null?((Math.round(scopedInvoice*100)-Math.round(Number(q.total)*100))/100).toFixed(2):'Not comparable';
 const diffNum=difference==='Not comparable'?null:Number(difference);
 const diagnosis=feeDiagnosis(r,q,diffNum,grouped);
 const study=investigateFee(r,q,grouped?peers:null);
 const pdf=rec.pdfDocumentId?`/api/pdf-library/document/${Number(rec.pdfDocumentId)}#page=${Number(r.page)||1}`:'';
 const events=(rec.events||[]).filter(e=>e.lineId===lineId).slice(-10).reverse();
 const approved=r.status==='VerifiedQuotation';
 const tone=approved?'ok':diagnosis.key==='clear'?'ok':['price','quantity','equipment','new'].includes(diagnosis.key)?'bad':'warn';
 const nav=feeNavIds(),pos=nav.findIndex(x=>x.id===lineId);
 const prev=pos>0?nav[pos-1].id:'',next=pos>=0&&pos<nav.length-1?nav[pos+1].id:'';
 const ie=study.invoice,qe=study.quote;
 const cell=v=>v===null||v===undefined||v===''?'<span class="bm-na">—</span>':esc(v);
 const unitDelta=ie.unitRate!==null&&qe.unitRate!==null?ie.unitRate-qe.unitRate:null;
 const compareRows=[
  ['NET amount',ie.amount===null?null:'RM '+fmtMoney(ie.amount),qe.amount===null?null:'RM '+fmtMoney(qe.amount),diffNum===null||grouped?null:(diffNum>0?'+':diffNum<0?'−':'')+'RM '+fmtMoney(Math.abs(diffNum)),diffNum!==null&&!grouped&&Math.abs(diffNum)>.02],
  ['Quantity × unit',ie.qtyText,qe.qtyText,study.qtyDiffers?'Differs':'',study.qtyDiffers],
  ['Unit rate',ie.unitRate===null?null:'RM '+fmtMoney(ie.unitRate),qe.unitRate===null?null:'RM '+fmtMoney(qe.unitRate),unitDelta===null||Math.abs(unitDelta)<=.02?'':(unitDelta>0?'+':'−')+'RM '+fmtMoney(Math.abs(unitDelta)),unitDelta!==null&&Math.abs(unitDelta)>.02],
  ['Equipment / tonnage',ie.equipmentText,qe.equipmentText,study.equipmentConflicts.length?'Differs':'',study.equipmentConflicts.length>0],
  ...(r.routeText||r.origin||r.dest?[['Route (printed)',r.routeText||`${r.origin||'?'} → ${r.dest||'?'}`,q?.route||'—','',false]]:[]),
  ...(r.deliveryOrderRefs?[['D/O on invoice',r.deliveryOrderRefs,'—','',false]]:[]),
  ['Description',r.description,q?.description||'Unmatched','',false]];
 const userCanExplain=['USER_REVIEW','RETURNED_USER'].includes(stageOf())&&canPrepare()&&!approved;
 const chosen=r.reasonCategory||'';
 const explainForm=userCanExplain?`<form class="bm-explain" data-explain-form="${esc(lineId)}" autocomplete="off"><div class="bm-explain-chips" role="radiogroup" aria-label="Reason category (keys 1–9)">${REASON_CATEGORIES.map((c,i)=>`<button type="button" role="radio" aria-checked="${chosen===c.key}" data-reason-cat="${c.key}"><kbd>${i+1}</kbd>${esc(c.label)}</button>`).join('')}</div><textarea class="bm-explain-text" maxlength="1500" placeholder="${esc(study.reasonPrompt)}">${esc(r.reason||'')}</textarea>${sideSupportFields}<div class="bm-explain-foot"><label class="inline"><input type="checkbox" class="bm-explain-pending" ${r.evidencePending?'checked':''}> Proof / supplier answer still pending</label><button type="submit" class="bm-explain-save">Save reason${next?' &amp; next':''} <kbd>Ctrl ↵</kbd></button></div><p class="bm-explain-status" role="status"></p></form>`:`<p>${esc(r.reason||'No explanation recorded')}</p>${r.reasonCategory?`<span class="bm-reason-chip">${esc((REASON_CATEGORIES.find(c=>c.key===r.reasonCategory)||{}).label||r.reasonCategory)}</span>`:''}${r.evidencePending?'<span class="bm-reason-chip pending">Evidence pending</span>':''}`;
 const signalHtml=study.signals.length?study.signals.map(x=>`<li class="bm-signal bm-sev-${x.severity}"><div><b>${esc(x.title)}</b>${x.evidence?`<small>${esc(x.evidence)}</small>`:''}</div>${x.ask?`<p>${esc(x.ask)}</p>`:''}</li>`).join(''):'<li class="bm-signal bm-sev-info"><div><b>No difference signals found</b><small>Amount, quantity and equipment agree with the quotation.</small></div></li>';
 const proofForm=study.transport&&userCanExplain?`<form class="bm-proof-form" data-proof-form="${esc(lineId)}" autocomplete="off"><div class="bm-proof-grid"><label>Proof type<select class="bm-proof-type"><option value="DO">Delivery Order</option><option value="POD">Proof of Delivery</option><option value="TRIP_RECORD">Trip record</option><option value="GATE_PASS">Gate pass</option></select></label><label>File (PDF / photo, max 8 MB)<input type="file" class="bm-proof-file" accept=".pdf,.png,.jpg,.jpeg"></label></div><label>Reference (D/O no., lorry no., trip date)<input class="bm-proof-ref" maxlength="300" value="${esc(r.serviceEvidence||r.deliveryOrderRefs||'')}" placeholder="e.g. D/O 23165 · WXY 1234 · 15 Nov"></label><div class="bm-proof-dl" data-proof-dl="${esc(lineId)}"><button type="button" class="ghost bm-proof-find" data-proof-find="${esc(lineId)}">Find it in Deliveries</button><div class="bm-proof-dl-list" role="status"></div></div><label class="inline"><input type="checkbox" class="bm-proof-inspected" ${r.evidenceVerified?'checked':''}> I opened the document and it matches this trip</label><div class="bm-explain-foot"><span class="bm-muted">${(r.supportDocuments||[]).length?`${(r.supportDocuments||[]).length} document(s) already attached`:'COO can only approve a transport fee with an attached, inspected document.'}</span><button type="submit" class="bm-proof-save">Attach proof</button></div><p class="bm-explain-status bm-proof-status" role="status"></p></form>`:'';
 const proof=study.transport&&study.proofStatus==='ok'?`<div class="bm-proof ${study.proofStatus==='ok'?'ok':'missing'}"><b>${study.proofStatus==='ok'?'✓ Trip / delivery proof attached':'⚠ Lorry trip not yet proven'}</b><span>${study.proofStatus==='ok'?esc(study.proofText):'Ask for DO, gate pass, trip record or POD. A matching price does not prove the lorry departed.'}</span></div>`:'';
 E('bmDetailSide').innerHTML=`<header class="bm-side-head"><div><small>AI INVOICE INVESTIGATION · ${pos+1} / ${nav.length}</small><h2>${esc(r.description)}</h2><span class="bm-side-sub">${esc(rec.invoiceRef||'')} · ${esc(rec.quotationNumber||'')} · ${esc(rec.supplier||'')} · PDF page ${esc(r.page||1)}</span></div><div class="bm-side-nav"><button type="button" class="ghost" data-side-go="${esc(prev)}" ${prev?'':'disabled'} aria-label="Previous fee (←)">←</button><button type="button" class="ghost" data-side-go="${esc(next)}" ${next?'':'disabled'} aria-label="Next fee (→)">→</button><button type="button" class="ghost" data-close-side aria-label="Close (Esc)">Close ×</button></div></header>
  <div class="bm-verdict-banner bm-tone-${tone}"><span class="bm-verdict-icon" aria-hidden="true">${tone==='ok'?'✓':tone==='bad'?'!':'?'}</span><div><b>${approved?(r.reconciliationStatus==='CONFIRMED_WITH_VARIANCE'?'COO approved · variance documented':'COO approved'):esc(diagnosis.label)}</b><p>${esc(diagnosis.question)}</p></div></div>
  <h3>Invoice vs quotation</h3><table class="bm-compare"><thead><tr><th></th><th>Invoice (actual)</th><th>Quotation</th><th>Δ</th></tr></thead><tbody>${compareRows.map(([k,a,b,c,hot])=>`<tr class="${hot?'hot':''}"><th scope="row">${k}</th><td>${cell(a)}</td><td>${cell(b)}</td><td>${cell(c)}</td></tr>`).join('')}</tbody></table>
  ${grouped?`<div class="history-row"><span>Shared quotation scope</span><b>${peers.length} invoice lines · ${completeGroup?'Combined NET RM '+fmtMoney(scopedInvoice):'Incomplete group; no variance calculated'}</b></div>`:''}
  <div class="history-row bm-diff-row"><span>${grouped?'Group difference (combined NET − Quote)':'Difference (Invoice − Quote)'}</span><b>${esc(difference)}</b></div>
  <h3>Why it may differ · AI findings</h3><ul class="bm-signals">${signalHtml}</ul>${proof}${proofForm?'<h3>Trip proof</h3>'+proofForm:''}
  <p class="bm-ai-note">AI points to evidence and asks questions. It does not invent the supplier's reason — the User writes it, the Manager checks and decides.</p>
  ${typeof drawerHistoryShell==='function'?'<h3>Past prices · same conditions</h3>'+drawerHistoryShell(rec,r):''}
  <h3>User explanation</h3>${explainForm}
  <h3>Supporting documents</h3><div data-side-support-list>${sideSupportList(rec,r)}</div>
  <details class="bm-side-pdf" open><summary>Original Invoice PDF · Page ${esc(r.page||1)}</summary><div class="history-row"><span>Source document</span>${pdf?`<a class="bm-fee-document-link" href="${pdf}" target="_blank" rel="noopener">Open larger ↗</a>`:'Evidence unavailable'}</div>${pdf?`<iframe title="Original invoice evidence" loading="lazy" src="${pdf}"></iframe>`:'<p>Original PDF not linked. Do not approve without source verification.</p>'}</details>
  <details class="bm-side-more"><summary>Route, OCR and approval history</summary><div class="history-row"><span>QTY / UOM</span><b>${esc(r.quantity)} ${esc(r.uom)} vs ${esc(q?.qty??'N/A')} ${esc(q?.uom||'')}</b></div><div class="history-row"><span>Route</span><b>${esc(r.origin||'Unverified')} → ${esc(r.dest||'Unverified')}</b></div><div class="history-row"><span>Original OCR text</span><b>${esc(r.originalOcrDescription||'—')}</b></div><h4>Approval history</h4>${events.map(e=>`<div class="history-row"><span>${esc(e.action)} · ${esc(e.by||'')} · ${esc(e.at||'')}</span></div>`).join('')||'<p class="bm-muted">No fee approval events yet.</p>'}</details>
  ${(()=>{const bl=lineBlockers(r),stg=stageOf();if(!bl.length)return r.evidenceVerified&&r.status!=='VerifiedQuotation'?'<p class="vx-trip vx-trip-ok">✓ Trip proof inspected.</p>':'';
   const items=`<ul class="vx-blockers">${bl.map(b=>`<li><b>${esc(b)}</b>${BLOCKER_HELP[b]?`<span>${esc(BLOCKER_HELP[b])}</span>`:''}</li>`).join('')}</ul>`;
   const docs=(r.supportDocuments||[]).filter(d=>['DO','GATE_PASS','TRIP_RECORD','POD'].includes(d.docType)).length;
   if(stg==='COO_REVIEW'){const hard=bl.filter(b=>HARD_BLOCKERS.includes(b));
    return `<div class="vx-trip vx-trip-bad"><b>${hard.length?'This fee cannot be approved':'Open point on this fee'}</b>${items}${canApprove()&&!hard.length?`<label class="vx-field">If you accept the User's explanation / proof, write why (saved in the audit)<textarea id="vxOverrideNote" maxlength="500" placeholder="e.g. Checked DO 23165 with the site — trip confirmed"></textarea></label><div class="vx-action-buttons"><button type="button" class="vx-btn vx-btn-primary" data-side-override="${esc(lineId)}">✓ Approve with COO note</button><button type="button" class="vx-btn vx-btn-ghost" data-side-return-proof="${esc(lineId)}">↩ Return to Manager</button></div>`:can('coo','admin')?`<button type="button" class="vx-btn" data-side-return-proof="${esc(lineId)}">↩ Prepare return to Manager</button>`:''}</div>`;}
   if(['MANAGER_REVIEW','RETURNED_MANAGER'].includes(stg))return `<div class="vx-trip"><b>Fix before sending to COO</b>${items}${canApprove()&&docs&&bl.includes('Reviewer must inspect the uploaded transport evidence')?`<button type="button" class="vx-btn vx-btn-primary" data-side-inspect="${esc(lineId)}">✓ I inspected the trip proof</button>`:''}</div>`;
   return `<div class="vx-trip"><b>Before the Manager can approve</b>${items}</div>`;})()}
  <div class="bm-approval-actions"><button type="button" data-side-edit="${esc(lineId)}" class="ghost">Full review form (upload proof, correct OCR)</button>${stageOf()==='COO_REVIEW'&&canApprove()&&r.status!=='VerifiedQuotation'?(lineBlockers(r).length?`<button type="button" class="vx-btn" disabled title="${esc(lineBlockers(r)[0])}">Approve blocked — see above</button>`:`<button type="button" class="vx-btn vx-btn-primary" data-side-approve="${esc(lineId)}">✓ Approve this fee <kbd>A</kbd></button>`):''}</div>
  <p class="bm-kbd-help"><kbd>←</kbd><kbd>→</kbd> previous / next fee · <kbd>1</kbd>–<kbd>9</kbd> reason type · <kbd>Ctrl</kbd>+<kbd>↵</kbd> save${stageOf()==='COO_REVIEW'&&canApprove()?' · <kbd>A</kbd> approve (press twice)':''} · <kbd>Esc</kbd> close</p>`;
 E('bmDetailSide').hidden=false;E('bmDetailOverlay').hidden=false;
 if(typeof loadDrawerHistory==='function')loadDrawerHistory();
}
E('bmDetailOverlay').onclick=closeSide;
E('bmDetailSide').onclick=e=>{const upload=e.target.closest('[data-side-upload]');if(upload){attachSideSupport(upload.closest('[data-explain-form]'));return;}if(e.target.closest('[data-close-side]'))return closeSide();const go=e.target.closest('[data-side-go]');if(go){if(go.dataset.sideGo)showSide(go.dataset.sideGo);return;}const cat=e.target.closest('[data-reason-cat]');if(cat){pickReasonCategory(cat.dataset.reasonCat);return;}const editor=e.target.closest('[data-side-edit]');if(editor){const id=editor.dataset.sideEdit;closeSide();state.showAllFees=true;render();const card=[...E('review').querySelectorAll('[data-line]')].find(x=>x.dataset.line===id);if(card){card.querySelector('.fee-detail')?.setAttribute('open','');card.scrollIntoView({block:'center',behavior:'smooth'});}return;}const b=e.target.closest('[data-side-approve]');if(b){closeSide();wizard('coo');const card=E('review').querySelector(`[data-line="${CSS.escape(b.dataset.sideApprove)}"]`);card?.querySelector('[data-action="confirm"]')?.click();}};
// V124A: decision-first summary. It reads the same persisted review record as detailed cards.
function dashboardData(rec){
 const quotes=new Map((rec.quoteFeeOptions||[]).map(q=>[q.id,q]));
 const grouped=new Map();
 for(const r of rec.lines||[])if(r.quoteRowId){if(!grouped.has(r.quoteRowId))grouped.set(r.quoteRowId,[]);grouped.get(r.quoteRowId).push(r);}
 const cents=x=>Math.round(Number(x)*100);
 const numeric=x=>x!==null&&x!==undefined&&String(x).trim()!==''&&Number.isFinite(Number(x));
 const rows=(rec.lines||[]).map((r,i)=>{
  const q=quotes.get(r.quoteRowId), inv=numeric(r.netRM)?Number(r.netRM):null;
  const quoted=q&&numeric(q.total)?Number(q.total):null;
  const diff=inv!==null&&quoted!==null?(cents(inv)-cents(quoted))/100:null;
  const flags=(r.flags||[]).filter(x=>!['ROUTE_REQUIRES_CONFIRMATION','CLASSIFICATION_REQUIRES_CONFIRMATION','EQUIPMENT_REQUIRES_CONFIRMATION'].includes(x));
  const qtyRequiresReview=flags.includes('QUANTITY_MISMATCH')&&!['','UNIT','EACH','EA','PCS','PIECE'].includes(String(r.uom||'').trim().toUpperCase());
  const critical=qtyRequiresReview||flags.some(x=>['EQUIPMENT_MISMATCH','UOM_MISMATCH','SERVICE_EVIDENCE_REQUIRED','OCR_REVIEW_REQUIRED','LOW_CONFIDENCE_QUOTE_MATCH','ZERO_NET_REVIEW'].includes(x));
  // V164E: an inclusive quoted price ("FOB charges incl. THC, B/L") is compared with the combined invoice NET of every fee it covers
  const bundle=!!q&&Array.isArray(q.includes)&&q.includes.length>0,peers=q?(grouped.get(q.id)||[]):[];
  const bundleOk=bundle&&quoted!==null&&peers.every(p=>numeric(p.netRM))&&peers.reduce((n,p)=>n+cents(p.netRM),0)===cents(quoted);
  const approved=r.status==='VerifiedQuotation',split=!!q&&(peers.length>1||(bundle&&r.matchBasis==='included'));
  const className=approved?'approved':!q||diff===null?'unmatched':bundleOk&&!critical?'matched':split?'evidence':critical?'evidence':Math.abs(diff)>.02?'variance':'matched';
  const reason=String(r.reason||'').trim();
  const unresolved=['variance','unmatched','evidence'].includes(className);
  const diagnostic=typeof feeDiagnosis==='function'?feeDiagnosis(r,q,split?null:diff,split):{label:'Verify fee with source'};
  const varianceApproved=approved&&diff!==null&&!split&&Math.abs(diff)>.02;
  return {id:r.id,index:i,name:r.description||'Unknown fee',invoice:inv,quote:quoted,quoteId:q?.id||'',diff:split?null:diff,className,approved,split,bundle,bundleOk,includedIn:bundle&&r.matchBasis==='included'?(q.description||''):'',reason,pending:!!r.evidencePending,quoteName:q?.matchDescription?`${q.description} · ${q.matchDescription}`:(q?.description||''),flags,diagnostic,varianceApproved,needsExplanation:unresolved&&reason.length<10&&r.status!=='Flagged'};
 });
 // Compare complete, non-overlapping matched quotation scopes only. Missing
 // NET or an unpriced quote must never silently become a zero in variance.
 const completeScopes=[];let incompleteScopes=0;
 for(const [id,items] of grouped){
  const q=quotes.get(id);
  if(!q||!numeric(q.total)||items.some(x=>!numeric(x.netRM))){incompleteScopes++;continue;}
  completeScopes.push({id,quoteCents:cents(q.total),invoiceCents:items.reduce((n,x)=>n+cents(x.netRM),0),split:items.length>1});
 }
 const quotedCents=completeScopes.reduce((n,x)=>n+x.quoteCents,0),invoiceScopedCents=completeScopes.reduce((n,x)=>n+x.invoiceCents,0);
 const unpriced=rows.filter(r=>!r.quoteId||r.quote===null).length;
 const missing=rows.filter(r=>r.invoice===null).length;
 const repeated=[...grouped.values()].reduce((n,v)=>n+Math.max(0,v.length-1),0);
 const exceptions=rows.filter(r=>['variance','unmatched','evidence'].includes(r.className)).length;
 const reasonNeeded=rows.filter(r=>r.needsExplanation).length;
 const pendingEvidence=rows.filter(r=>r.pending).length;
 const approvedVariance=rows.filter(r=>r.varianceApproved).length;
 return {rows,matched:rows.filter(r=>r.className==='matched').length,exceptions,approved:rows.filter(r=>r.approved).length,
  invoiceTotal:rows.reduce((n,r)=>n+(r.invoice===null?0:cents(r.invoice)),0)/100,
  quoteComparable:quotedCents/100,matchedAmount:invoiceScopedCents/100,
  variance:(invoiceScopedCents-quotedCents)/100,comparableScopes:completeScopes.length,
  incompleteScopes,reasonNeeded,pendingEvidence,approvedVariance,repeated,unmatched:unpriced,missing,
  partial:unpriced>0||missing>0||incompleteScopes>0};
}
const fmtMoney=x=>Number(x).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
// V164C: fee review overview — SVG ring (crisp in every theme) + one tile per status.
function reviewOverviewHtml(d,groups,labels,filter){
 const n=d.rows.length,total=n||1,R=50,C=2*Math.PI*R,gap=n>1?3:0;let off=0;
 const amt=k=>d.rows.filter(r=>r.className===k).reduce((s,r)=>s+(r.invoice||0),0);
 const segs=groups.filter(g=>g.n).map(g=>{const len=g.n/total*C;const seg=`<circle class="seg bm-ring-${g.key}${filter===g.key?' on':''}" r="${R}" cx="64" cy="64" stroke-dasharray="${Math.max(.1,len-gap).toFixed(2)} ${(C-Math.max(.1,len-gap)).toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}"><title>${esc(labels[g.key])}: ${g.n}</title></circle>`;off+=len;return seg}).join('');
 const clean=d.matched+d.approved,pct=n?Math.round(clean/n*100):0;
 const head=filter==='all'?`${pct}% clear`:esc(labels[filter]||'');
 const tiles=groups.map(g=>`<button type="button" class="bm-rv-tile bm-dash-${g.key}${g.n?'':' zero'}" data-dash-filter="${g.key}" aria-pressed="${filter===g.key}" ${g.n?'':'disabled'}><span class="t"><i class="bm-dash-dot bm-dash-${g.key}"></i>${esc(labels[g.key])}</span><b>${g.n}</b><small>${g.n?`${Math.round(g.n/total*100)}% · RM ${fmtMoney(amt(g.key))}`:'none'}</small><span class="m"><i style="width:${(g.n/total*100).toFixed(1)}%"></i></span></button>`).join('');
 return `<div class="bm-dash-panel bm-rv" style="margin-top:14px"><div class="bm-dash-chart-head"><strong>Fee review overview</strong><span>${d.approved} COO approved · ${clean} AI clear / approved · ${d.exceptions} need attention</span></div>
 <div class="bm-rv-body"><button type="button" class="bm-donut" data-dash-cycle="1" title="Click to cycle fee categories" aria-label="Click chart to cycle fee categories; ${n} fee lines, ${d.exceptions} need attention"><svg viewBox="0 0 128 128" aria-hidden="true"><circle class="track" r="${R}" cx="64" cy="64"/><g transform="rotate(-90 64 64)">${segs}</g></svg><span class="bm-donut-core"><strong>${n}</strong><small>fees</small><em>${head}</em></span></button>
 <div class="bm-rv-side"><div class="bm-rv-sum"><strong>${clean} of ${n} fee${n===1?'':'s'} clear / approved</strong><span>${d.exceptions?`${d.exceptions} need attention — click a tile to list them`:'Nothing needs attention'}</span></div><div class="bm-rv-tiles">${tiles}</div></div></div>
 <div class="bm-rv-foot"><button type="button" class="bm-rv-all" data-dash-filter="all" aria-pressed="${filter==='all'}">Show all ${n} fees</button><span>Click the ring to step through the categories.</span></div></div>`;
}
// V164C: AI findings — plain-English summary of the comparison + a ready supplier query (nothing is sent automatically).
function aiFindings(rec,d){
 const open=d.rows.filter(r=>!r.approved);
 const priced=r=>!r.split&&r.diff!==null&&['variance','evidence'].includes(r.className);
 const up=open.filter(r=>priced(r)&&r.diff>.02).sort((a,b)=>b.diff-a.diff);
 const down=open.filter(r=>priced(r)&&r.diff<-.02);
 const cause=r=>{const l=String(r.diagnostic?.label||'').trim();if(!l)return'';const t=/^invoice is /i.test(l)?(l.split('·').slice(1).join('·').trim()):l;return t?` · ${t}`:''};
 const names=list=>{const m=new Map();for(const r of list)m.set(r.name,(m.get(r.name)||0)+1);return[...m.entries()].map(([n,k])=>k>1?`${n} ×${k}`:n)};
 const unq=open.filter(r=>r.className==='unmatched'&&r.invoice!==null);
 const ev=open.filter(r=>r.className==='evidence');
 const pct=r=>r.quote?` (${r.diff>0?'+':'−'}${Math.abs(r.diff/r.quote*100).toFixed(1)}%)`:'';
 const items=[];
 if(d.comparableScopes)items.push({tone:Math.abs(d.variance)<=.02?'ok':d.variance>0?'up':'down',id:'',text:Math.abs(d.variance)<=.02?`Comparable fees match the quotation (RM ${fmtMoney(d.quoteComparable)}).`:`Comparable fees are RM ${fmtMoney(Math.abs(d.variance))} ${d.variance>0?'above':'below'} the quotation (RM ${fmtMoney(d.matchedAmount)} vs RM ${fmtMoney(d.quoteComparable)}).`});
 for(const r of up.slice(0,4))items.push({tone:'up',id:r.id,text:`${r.name}: RM ${fmtMoney(r.invoice)} vs quoted RM ${fmtMoney(r.quote)} — +RM ${fmtMoney(r.diff)}${pct(r)}${cause(r)}`});
 if(up.length>4)items.push({tone:'up',id:'',text:`${up.length-4} more fee(s) above the quotation.`});
 for(const r of down.slice(0,2))items.push({tone:'down',id:r.id,text:`${r.name}: RM ${fmtMoney(Math.abs(r.diff))} below the quotation${pct(r)} — check nothing was left off the invoice.`});
 if(unq.length){const t=unq.reduce((a,r)=>a+r.invoice,0);items.push({tone:'up',id:unq[0].id,text:`${unq.length} fee(s) not in the quotation · RM ${fmtMoney(t)}: ${names(unq).slice(0,3).join('; ')}${names(unq).length>3?'…':''}. Ask the supplier what they cover and who approved them.`})}
 if(d.approvedVariance)items.push({tone:'ok',id:'',text:`${d.approvedVariance} price difference(s) already approved by the Manager.`});
 const evOnly=ev.filter(r=>!up.includes(r)&&!down.includes(r));
 if(evOnly.length)items.push({tone:'check',id:evOnly[0].id,text:`${evOnly.length} fee(s) need a source check (OCR amount, shared quote line or trip proof) before approval.`});
 if(!items.length)items.push({tone:'ok',id:'',text:'Every fee matches the quotation. Nothing needs the supplier.'});
 const stage=rec.workflowStage||'USER_REVIEW';
 const next=d.reasonNeeded&&['USER_REVIEW','RETURNED_USER'].includes(stage)?`Explain ${d.reasonNeeded} difference(s), then submit to the Manager.`:stage==='MANAGER_REVIEW'?'Check the reasons and proof, then send to the COO or return to the User.':stage==='COO_REVIEW'?'Approve or return each open fee, then finalize.':stage==='APPROVED'?'Approved — nothing left to do.':d.exceptions?'Resolve the open fees, then move the review on.':'Submit the review.';
 return{items,next,queries:[...up,...unq],up,unq,down,ev};
}
function supplierQueryText(rec,f){
 const lines=f.queries.map((r,i)=>r.className==='unmatched'?`${i+1}. ${r.name} — RM ${fmtMoney(r.invoice)} is not in quotation ${rec.quotationNumber||''}. Please confirm what this charge covers and send the supporting document / approval.`
  :`${i+1}. ${r.name} — invoiced RM ${fmtMoney(r.invoice)}, quoted RM ${fmtMoney(r.quote)} (+RM ${fmtMoney(r.diff)}${r.quote?`, +${(r.diff/r.quote*100).toFixed(1)}%`:''}). Please confirm the reason for the change and send the revised rate or supporting document.`);
 const subject=`Query on invoice ${rec.invoiceRef||''} — quotation ${rec.quotationNumber||''}${rec.project?' · '+rec.project:''}`;
 const body=`Dear ${rec.supplier||'Sir / Madam'},\n\nWe are checking invoice ${rec.invoiceRef||''}${rec.invoiceDate?' dated '+rec.invoiceDate:''} against quotation ${rec.quotationNumber||''}${rec.project?' for project '+rec.project:''}. Please clarify the following charge(s):\n\n${lines.join('\n')}\n\nWe will complete our review once we receive your reply. Thank you.\n\nRegards,\n${state.user?.displayName||''}`.trim();
 return{subject,body};
}
function aiFindingsHtml(rec,d){const f=aiFindings(rec,d);
 return `<div class="bm-ai-card"><div class="bm-ai-h"><span class="bm-ai-badge">AI</span><div><strong>AI findings</strong><small>Read from the scanned invoice, the quotation and the fee checks. Click a finding to open that fee.</small></div>
  <div class="bm-ai-act"><button type="button" class="ghost" data-ai-copy="1" title="Copy these findings as text">Copy summary</button><button type="button" data-ai-query="1" ${f.queries.length?'':'disabled title="No fee needs a supplier query"'}>Draft supplier query${f.queries.length?` · ${f.queries.length}`:''}</button></div></div>
  <ul class="bm-ai-list">${f.items.map(it=>`<li class="t-${it.tone}">${it.id?`<button type="button" data-dash-line="${esc(it.id)}">${esc(it.text)}</button>`:`<span>${esc(it.text)}</span>`}</li>`).join('')}</ul>
  <p class="bm-ai-next"><b>Next step</b>${esc(f.next)}</p></div>`;
}
function aiSummaryText(rec){const d=dashboardData(rec);const f=aiFindings(rec,d);return `${rec.quotationNumber||''} · ${rec.invoiceRef||''} · ${rec.supplier||''}\nInvoice fee NET RM ${fmtMoney(d.invoiceTotal)} · comparable quote RM ${fmtMoney(d.quoteComparable)}\n\n${f.items.map(i=>'• '+i.text).join('\n')}\n\nNext step: ${f.next}`}
async function copyOut(text){try{await navigator.clipboard.writeText(text);return true}catch(e){const t=document.createElement('textarea');t.value=text;t.style.position='fixed';t.style.opacity='0';document.body.append(t);t.select();let ok=false;try{ok=document.execCommand('copy')}catch(_){}t.remove();return ok}}
function openSupplierQuery(rec){const d=dashboardData(rec);const f=aiFindings(rec,d);if(!f.queries.length){msg('No fee needs a supplier query.');return}
 const q=supplierQueryText(rec,f);let dlg=E('bmAiQuery');if(!dlg){dlg=document.createElement('dialog');dlg.id='bmAiQuery';dlg.className='bm-ai-dialog';document.body.append(dlg)}
 dlg.innerHTML=`<form method="dialog"><header><div><small>DRAFT · NOT SENT</small><h3>Supplier query</h3></div><button value="close" aria-label="Close">×</button></header>
  <label>Subject<input id="bmAiQSubj" value="${esc(q.subject)}"></label><label>Message<textarea id="bmAiQBody" rows="14">${esc(q.body)}</textarea></label>
  <p class="hint">Edit as needed, then copy it into your email or WhatsApp. Nothing is sent from here.</p>
  <footer><button type="button" class="ghost" data-q="mail">Open in email</button><button type="button" data-q="copy">Copy message</button></footer></form>`;
 dlg.onclick=async e=>{const b=e.target.closest('[data-q]');if(!b)return;const subj=E('bmAiQSubj').value,body=E('bmAiQBody').value;
  if(b.dataset.q==='copy'){const ok=await copyOut(`Subject: ${subj}\n\n${body}`);msg(ok?'Supplier query copied':'Copy failed — select the text and copy it',!ok)}
  else{location.href='mailto:?subject='+encodeURIComponent(subj)+'&body='+encodeURIComponent(body)}};
 if(dlg.showModal)dlg.showModal();else dlg.setAttribute('open','')}
// 1C44: the work order made from this quotation for this supplier — the chain Request → Quotation → Work order →
// Invoice in one place: the reviewer sees the WO number and how the invoice fee NET compares with the WO before SST
const WO_STATE={list:null,loading:null,at:0};
if(typeof document!=='undefined')(()=>{const st=document.createElement('style');st.textContent=`.bm-wo-list{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.bm-wo-list li{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px}
body .bm-wo-list .bm-wo-link{all:unset;cursor:pointer;color:var(--bm-teal,#0f766e);font:700 13px/1.3 inherit;font-family:inherit;border-bottom:1px dashed currentColor;background:none;box-shadow:none}
body .bm-wo-list .bm-wo-link b{all:unset;font-weight:700}
body .bm-wo-list .bm-wo-link:hover{filter:brightness(1.15)}body .bm-wo-list .bm-wo-link:focus-visible{outline:2px solid var(--bm-focus,#0ea5a4);outline-offset:2px;border-radius:3px}
body .bm-wo-list .bm-wo-link em{font-style:normal;font-size:10.5px;opacity:.8}.bm-wo-list span{font-size:12px;color:var(--bm-text-2,inherit)}
.bm-dash-sidecard p.bm-wo-over b{color:var(--bm-amber,#b45309)}.bm-dash-sidecard p.bm-wo-under b{color:var(--bm-sky,#0369a1)}
.bm-dash-sidecard p.bm-wo-ok{color:var(--bm-green,#047857)}`;document.head.append(st)})();
function woFor(rec){const qid=rec.quoteId||rec.quotationId;return (WO_STATE.list||[]).filter(o=>o.status!=='Cancelled'&&o.source&&o.source.kind==='quotation'&&qid&&o.source.id===qid
  &&(!o.source.supplierId||!rec.supplierId||o.source.supplierId===rec.supplierId))}
function woCardHtml(rec,d){
 const w=woFor(rec);if(!w.length)return '<div class="bm-dash-sidecard bm-wo-card" data-wo-card hidden></div>';
 const one=w.length===1?w[0]:null;const cur=one&&(one.currency||'MYR');const base=one&&Number(one.subtotal!=null?one.subtotal:one.total);
 const cmp=one&&cur==='MYR'&&Number.isFinite(base)&&d&&!d.missing?Number(d.invoiceTotal)-base:null;
 const line=o=>`<li><button type="button" class="bm-wo-link" data-open-wo="${esc(o.id)}"><b>${esc(o.woNo)}</b>${o.revision?` <em>R${esc(o.revision)}</em>`:''}</button><span>${esc(o.status)}${o.signed?' · signed copy kept':''} · ${esc(o.currency||'MYR')} ${fmtMoney(o.subtotal!=null?o.subtotal:o.total)}${o.sst?' + SST':''}</span></li>`;
 return `<div class="bm-dash-sidecard bm-wo-card" data-wo-card><h4>Work order</h4><ul class="bm-wo-list">${w.map(line).join('')}</ul>`
  +(cmp==null?'':Math.abs(cmp)<0.01?'<p class="bm-wo-ok">The invoice fee NET equals the work order (before SST).</p>'
    :`<p class="${cmp>0?'bm-wo-over':'bm-wo-under'}">The invoice fee NET is <b>RM ${fmtMoney(Math.abs(cmp))} ${cmp>0?'above':'below'}</b> the work order (before SST).</p>`)
  +'<p>Made from this quotation for this supplier. Open it to see its lines, revisions and signed copy.</p></div>'}
function loadWorkOrders(){
 if(typeof api!=='function'||typeof document==='undefined')return null;
 if(WO_STATE.loading||(WO_STATE.list&&Date.now()-WO_STATE.at<120000))return WO_STATE.loading;
 WO_STATE.loading=api('/api/quotation-workorders').then(d=>{WO_STATE.list=d.orders||[]}).catch(()=>{WO_STATE.list=WO_STATE.list||[]}).then(()=>{
  WO_STATE.at=Date.now();WO_STATE.loading=null;
  const rec=state.record;const el=document.querySelector('[data-wo-card]');if(!rec||!el)return;
  const t=document.createElement('div');t.innerHTML=woCardHtml(rec,dashboardData(rec));el.replaceWith(t.firstElementChild)});
 return WO_STATE.loading}
if(typeof document!=='undefined')document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-open-wo]');if(!b)return;
 if(window.parent!==window&&window.frameElement&&window.frameElement.id==='verificationFrame')window.parent.postMessage({type:'BM_WORKORDER_NAV',openWo:b.dataset.openWo},location.origin)});
// 1C49: what this page shows, for the chat (Ollie) in the hub — the open invoice review (its comparison with the
// quotation, line by line) or the step the page is on; plain data sent with the person's question
if(typeof window!=='undefined')window.BMPageContext=function(){
 const STEP={overview:'Overview',details:'Scan an invoice',compare:'Invoice review',history:'History'}[state.step]||'AI Verification';
 const rec=state.record;
 if(!rec||state.step!=='compare'){const o=state.ocr||null;
  return {label:'AI Verification · '+STEP,facts:o&&state.step==='details'?{page:'AI Verification',step:STEP,scannedInvoice:{invoiceRef:o.invoiceRef||o.invoiceNo||'',supplier:o.supplier||'',
   invoiceDate:o.invoiceDate||'',lines:(o.lines||[]).length,quotation:E('quote')&&E('quote').selectedOptions[0]?E('quote').selectedOptions[0].textContent:''}}:{page:'AI Verification',step:STEP}};}
 const d=dashboardData(rec);const qid=rec.quoteId||rec.quotationId;
 return {label:'Invoice '+(rec.invoiceRef||'')+(rec.supplier?' · '+rec.supplier:''),facts:{page:'AI Verification',openReview:{
  ref:'review:'+rec.id,invoiceRef:rec.invoiceRef||'',invoiceDate:rec.invoiceDate||'',supplier:rec.supplier||'',project:rec.project||'',
  quotation:rec.quotationNumber?{number:rec.quotationNumber,ref:qid?'quote:'+qid:''}:null,stage:(typeof STAGE_NAMES!=='undefined'&&STAGE_NAMES[rec.workflowStage])||rec.workflowStage||'',
  route:{from:rec.origin||'',to:rec.dest||''},
  comparison:{invoiceFeeNetRM:d.invoiceTotal,quotedForMatchedScopesRM:d.quoteComparable,invoiceForMatchedScopesRM:d.matchedAmount,differenceRM:d.variance,
   linesMatched:d.matched,linesNeedingAttention:d.exceptions,linesApproved:d.approved,reasonsStillNeeded:d.reasonNeeded,linesWithoutQuotationPrice:d.unmatched,linesMissingNet:d.missing,comparisonIncomplete:d.partial},
  lines:d.rows.slice(0,40).map(r=>({fee:r.name,invoiceNetRM:r.invoice,quotedRM:r.quote,differenceRM:r.diff,result:r.className,approved:!!r.approved,reason:r.reason||'',includedInQuotedLine:r.includedIn||''})),
  workOrders:woFor(rec).map(o=>({woNo:o.woNo,status:o.status,subtotal:o.subtotal,total:o.total,currency:o.currency||'MYR'}))}}};
};
function dashboardHtml(rec){
 const d=dashboardData(rec),n=d.rows.length||1,labels={approved:'Approved',matched:'AI matched',variance:'Price difference',unmatched:'Unmatched / no quote',evidence:'Check evidence / split fees'};
 const groups=['matched','variance','unmatched','evidence','approved'].map(k=>({key:k,n:d.rows.filter(r=>r.className===k).length}));
 const causes=typeof causeBreakdown==='function'?causeBreakdown(rec):[];
 const causeFilter=String(state.dashboardFilter||'').startsWith('cause:')?causes.find(c=>'cause:'+c.key===state.dashboardFilter):null;
 const filter=causeFilter?state.dashboardFilter:groups.some(g=>g.key===state.dashboardFilter&&g.n)?state.dashboardFilter:'all';
 const visible=d.rows.filter(r=>filter==='all'||(causeFilter?causeFilter.ids.includes(r.id):r.className===filter)).sort((a,b)=>{
  const order={variance:0,unmatched:1,evidence:2,matched:3,approved:4};return order[a.className]-order[b.className]||a.index-b.index;
 });
 const bar=groups.filter(x=>x.n).map(x=>`<button type="button" data-dash-filter="${x.key}" aria-pressed="${filter===x.key}" class="bm-dash-segment bm-dash-${x.key}" style="width:${x.n/n*100}%" title="${esc(labels[x.key])}: ${x.n}" aria-label="Filter ${esc(labels[x.key])} fees (${x.n})"></button>`).join('');
 const donutParts=[];let angle=0;const palette={matched:'#15b8a6',variance:'#edaa56',unmatched:'#cc7386',evidence:'#a58cd2',approved:'#6ddbc5'};
 for(const g of groups.filter(g=>g.n)){const end=angle+g.n/n*100;donutParts.push(`${palette[g.key]} ${angle.toFixed(3)}% ${end.toFixed(3)}%`);angle=end;}
 const donutStyle=donutParts.length?`background:conic-gradient(${donutParts.join(',')})`:'background:#29485b';
 const priceGaps=d.rows.filter(r=>r.diff!==null&&!r.split&&Math.abs(r.diff)>.02).sort((a,b)=>Math.abs(b.diff)-Math.abs(a.diff)).slice(0,5);
 const maxGap=Math.max(1,...priceGaps.map(r=>Math.abs(r.diff)));
 const gapGraph=priceGaps.length?`<div class="bm-gap-graph" aria-label="Largest fee price differences">${priceGaps.map(r=>`<button type="button" class="bm-gap-row" data-dash-line="${esc(r.id)}" title="Open ${esc(r.name)} evidence · ${esc(r.diagnostic.label)}"><span>${esc(r.name)}</span><span class="bm-gap-track"><i style="width:${Math.max(3,Math.abs(r.diff)/maxGap*100).toFixed(2)}%"></i></span><b>${r.diff>0?'+':'−'} RM ${fmtMoney(Math.abs(r.diff))}</b></button>`).join('')}</div>`:'<p class="bm-chart-empty">No comparable line-level price differences found.</p>';
 const maxAmt=Math.max(1,...visible.map(r=>Math.max(Math.abs(r.invoice||0),Math.abs(r.quote||0))));
 const rows=visible.map(r=>{const q=r.quote,iv=r.invoice,diffTxt=r.bundle&&r.split?(r.bundleOk?'Included · combined matches':'Included · check combined'):r.split?'Split fee · combined review':r.diff===null?(q===null||!r.quoteId?'No quotation price':'No comparison'):Math.abs(r.diff)<=.02?'Same as quote':`${r.diff>0?'+':'−'}RM ${fmtMoney(Math.abs(r.diff))}${q?` · ${r.diff>0?'+':'−'}${Math.abs(r.diff/q*100).toFixed(1)}%`:''}`;
  const tone=r.bundleOk&&r.split?'same':r.split||r.diff===null?'none':Math.abs(r.diff)<=.02?'same':r.diff>0?'up':'down';
  const cmp=`<span class="bm-fee-cmp" aria-hidden="true"><i class="q" style="width:${q===null?0:Math.max(2,Math.abs(q)/maxAmt*100).toFixed(1)}%"></i><i class="v" style="width:${iv===null?0:Math.max(2,Math.abs(iv)/maxAmt*100).toFixed(1)}%"></i></span>`;
  return `<button type="button" class="bm-dash-fee" data-dash-line="${esc(r.id)}" data-tone="${tone}"><span class="bm-dash-fee-name"><b><em>${r.index+1}</em>${esc(r.name)}</b><small>${esc(r.quoteName||'No quotation match')}${r.includedIn?' · included in this inclusive price':r.split?' · Shared quote, verify combined fees':''}</small><small class="bm-dash-cause">${esc(r.diagnostic.label)}</small>${r.pending?'<small class="bm-dash-pending">Evidence pending</small>':r.reason&&r.className!=='matched'?`<small class="bm-dash-reason">Reason: ${esc(r.reason.slice(0,100))}</small>`:r.needsExplanation?'<small class="bm-dash-pending">Explanation required</small>':''}</span><span class="bm-fee-qi"><span><small>Quoted</small>${q===null||!r.quoteId?'—':'RM '+fmtMoney(q)}</span><span class="arrow">→</span><span><small>Invoice</small><span class="bm-dash-fee-values">RM ${iv===null?'—':fmtMoney(iv)}</span></span>${cmp}</span><span class="bm-fee-diff bm-tone-${tone}">${diffTxt}</span><span class="bm-dash-fee-status bm-dash-${r.className}">${r.varianceApproved?'COO approved · variance':esc(labels[r.className])}</span><span class="bm-fee-chev" aria-hidden="true">›</span></button>`}).join('');
 const maxCause=Math.max(1,...causes.map(c=>c.ids.length));
 const causeGraph=causes.length?`<div class="bm-cause-graph" aria-label="Why invoice fees differ from the quotation">${causes.map(c=>`<button type="button" class="bm-cause-row bm-cause-${esc(c.key)}" data-dash-filter="cause:${esc(c.key)}" aria-pressed="${filter==='cause:'+c.key}"><span>${esc(c.label)}</span><span class="bm-gap-track"><i style="width:${Math.max(8,c.ids.length/maxCause*100).toFixed(1)}%"></i></span><b>${c.ids.length}</b></button>`).join('')}</div>`:'<p class="bm-chart-empty">No open differences. Every fee agrees with the quotation or is approved.</p>';
 const stage=rec.workflowStage||'USER_REVIEW';
 const stepIndex={USER_REVIEW:2,RETURNED_USER:2,MANAGER_REVIEW:3,RETURNED_MANAGER:3,COO_REVIEW:3,COO_APPROVED:4}[stage]??2;
 // 1C39: the COO review is beside the manager's approval, not after it — done only when the COO pressed the button
 const cooSent=['COO_REVIEW','COO_APPROVED','MANAGER_REVIEW','RETURNED_MANAGER'].includes(stage),cooDoneAt=rec.cooReviewedAt||(rec.reviews||[]).length;
 const steps=['Scan invoice','Confirm original amounts','AI compare & explain','Manager approval','Review'];   // 1C52: anyone with the Review right
 const stepper=`<ol class="bm-stepper" aria-label="Invoice review progress">${steps.map((t,i)=>{const st=i===4?(cooDoneAt?'done':cooSent?'now':''):i<stepIndex?'done':i===stepIndex?'now':'';return `<li class="${st}"><span>${st==='done'?'✓':i+1}</span>${esc(t)}${i===4&&!cooDoneAt&&cooSent?'<small>Can review now</small>':''}${i===2&&stepIndex===2&&d.reasonNeeded?`<small>${d.reasonNeeded} reason(s) needed</small>`:''}</li>`}).join('')}</ol>`;
 const explainNext=d.reasonNeeded&&['USER_REVIEW','RETURNED_USER'].includes(stage)?`<button type="button" class="bm-explain-next" data-dash-explain-next="1">Explain next fee → <kbd>E</kbd></button>`:'';
 const note=d.repeated?'Shared quotation lines are compared only as a complete group. ':'';
 const cleanCount=d.matched+d.approved;
 const focusFilter=groups.find(g=>['variance','unmatched','evidence'].includes(g.key)&&g.n)?.key||'all';
 const wfStage=rec.workflowStage||'USER_REVIEW';
 const nextAction=wfStage==='COO_APPROVED'?((window.BMReview?BMReview.list(rec).length:rec.cooReviewedAt)?'Approved by the manager and '+(window.BMReview?BMReview.text(rec).replace(/^Reviewed/,'reviewed'):'reviewed')+' — nothing left to do. Journey was not changed.':'Approved by the manager — waiting for a reviewer to look through it and press “Mark as reviewed”.'):wfStage==='COO_REVIEW'?'Manager: open each fee, check the evidence and approve — or return it with a reason. A reviewer can review it at the same time.':d.reasonNeeded?'User explanation required before Manager sign-off':d.pendingEvidence?'Manager should wait for supporting evidence before sending to COO':d.exceptions?'Manager should review exception queue and either explain or escalate':'Ready for Manager / COO review';
 const brief=d.exceptions?`<div class="bm-dash-brief"><div><strong>Decision brief</strong><p>${d.reasonNeeded?`${d.reasonNeeded} exception(s) still need a User explanation. `:''}${d.pendingEvidence?`${d.pendingEvidence} item(s) have evidence pending. `:''}${d.unmatched?`${d.unmatched} fee(s) do not have a priced quote match. `:''}${d.repeated?`${d.repeated} shared quote allocation(s) need combined review. `:''}${d.approvedVariance?`${d.approvedVariance} approved fee(s) had a documented price variance. `:''}Open any fee to inspect PDF, quotation, explanation and approval history.</p></div><div class="bm-brief-actions">${explainNext}<button type="button" data-dash-filter="${focusFilter}">Open exception queue →</button></div></div>`:`<div class="bm-dash-brief bm-dash-brief-clean"><div><strong>AI comparison looks clean</strong><p>No outstanding price or matching exception was detected. Commercial approval and delivery verification remain Manager decisions.</p></div><button type="button" data-dash-filter="matched">Open clean items →</button></div>`;
 return `<section class="bm-dash" aria-label="Invoice review summary dashboard"><div class="bm-dash-head"><div><span class="bm-summary-chip">Summary dashboard</span><h3>Invoice Comparison Dashboard</h3><p>Scan confirmed · ${esc(rec.invoiceRef||'Invoice')} · ${esc(rec.quotationNumber||'Quotation')} · ${esc(rec.supplier||'Supplier')}</p></div><span class="bm-dash-stage">${esc((rec.workflowStage||'USER_REVIEW').replaceAll('_',' '))}</span></div>${stepper}
 <div class="bm-dash-kpis"><div><small>Captured invoice fee NET${d.missing?' · incomplete':''}</small><strong>RM ${fmtMoney(d.invoiceTotal)}</strong></div><div><small>Comparable quoted NET</small><strong>${d.comparableScopes?'RM '+fmtMoney(d.quoteComparable):'N/A'}</strong></div><div><small>Difference · comparable scope${d.partial?' · partial':''}</small><strong>${d.comparableScopes?`${d.variance>=0?'+':''}RM ${fmtMoney(d.variance)}`:'N/A'}</strong></div><div><small>Needs attention</small><strong>${d.exceptions} / ${d.rows.length}</strong></div></div>
 <div class="bm-dash-layout"><div>${aiFindingsHtml(rec,d)}${brief}${typeof bridgeHtml==='function'?bridgeHtml(rec):''}${reviewOverviewHtml(d,groups,labels,filter)}</div><aside class="bm-decision-rail">${(loadWorkOrders(),woCardHtml(rec,d))}<div class="bm-dash-sidecard bm-cause-card"><h4>Why the invoice differs</h4>${causeGraph}<p>AI's main finding per open fee. Click a bar to list those fees.</p></div><div class="bm-dash-sidecard"><h4>Largest price differences</h4>${gapGraph}<p>Compared only where quotation scope and fee amount are available.</p></div><div class="bm-dash-sidecard"><h4>Next action</h4><p>${nextAction}</p><button type="button" class="ghost" data-dash-filter="${focusFilter}">Focus on decision items</button></div></aside></div>
 <div class="bm-dash-list-head"><strong>${filter==='all'?'Fee overview · attention first':causeFilter?esc(causeFilter.label)+' · '+visible.length+' fee(s)':esc(labels[filter])+' · '+visible.length+' fee(s)'}</strong><button type="button" class="ghost" data-dash-all="1">${state.showAllFees?'Hide detailed forms':'Advanced review forms'}</button></div><div class="bm-dash-fees">${rows||'<p class="bm-dash-foot">No fees in this category.</p>'}</div><p class="bm-dash-foot">${note}${d.unmatched?`${d.unmatched} unpriced/unmatched fee(s) excluded from variance. `:''}${d.missing?`${d.missing} missing invoice NET value(s) excluded from captured total. `:''}${d.incompleteScopes?`${d.incompleteScopes} quotation scope(s) excluded because their values are incomplete. `:''}Fee NET excludes overall SST/Gross. Price matched does not prove delivery or authorize payment.</p></section>`;
}
// ───────── V130A AI investigation engine ─────────
// Pure, deterministic checks on the saved record. Each signal cites the evidence
// it used. It never asserts the supplier's reason — it tells the User what to verify.
function equipmentOf(x,side){
 const empty={tonnage:[],lengthFt:[],containers:[],vehicles:[]};if(!x)return empty;
 const ai=side==='invoice'?(x.aiInterpretation?.equipment||{}):{};
 const text=[x.description,x.tonnage,x.container,x.lengthFt,x.equipmentDetected,...(ai.tonnage||[]),...(ai.lengthFt||[]),...(ai.containers||[])].map(v=>String(v??'')).join(' ').toUpperCase().replace(/(\d)\s*[X×*]\s*(?=\d)/g,'$1 X ');
 const out={tonnage:new Set(),lengthFt:new Set(),containers:new Set(),vehicles:new Set()};
 for(const m of text.matchAll(/(?<![A-Z0-9.])(\d{1,3}(?:\.\d)?)\s*(?:-\s*)?(TONNES?|TONS?|MT|T)(?![A-Z])/g))out.tonnage.add(Number(m[1])+'T');
 for(const m of text.matchAll(/(?<![A-Z0-9])(\d{1,3})\s*(?:FT|FEET|FOOT)(?![A-Z])/g))out.lengthFt.add(Number(m[1])+'FT');
 for(const m of text.matchAll(/(?<![A-Z0-9])(20|40|45)\s*['’]?\s*(GP|HC|HQ|DC|DV|FR|OT|RF|RH|FLAT\s*RACK|OPEN\s*TOP|REEFER)?(?![A-Z0-9])/g)){if(m[2]||/CONTAINER|CNTR|FCL|\bGP\b|\bHC\b/.test(text)){const kind=(m[2]||'').replace(/\s+/g,'').replace('HQ','HC').replace('DC','GP').replace('DV','GP').replace('FLATRACK','FR').replace('OPENTOP','OT').replace('REEFER','RF');out.containers.add(m[1]+(kind||''));}}
 for(const [re,label] of [[/LOW\s*-?\s*LOADER|LOWBED|LOW\s*BED/,'Low loader'],[/PRIME\s*MOVER/,'Prime mover'],[/TRI\s*-?\s*AXLE/,'Tri-axle'],[/DOUBLE\s*-?\s*AXLE/,'Double axle'],[/SINGLE\s*-?\s*AXLE/,'Single axle'],[/CRANE/,'Crane'],[/FORKLIFT/,'Forklift'],[/SIDE\s*LOADER/,'Side loader'],[/CURTAIN\s*SIDER/,'Curtain sider']])if(re.test(text))out.vehicles.add(label);
 return {tonnage:[...out.tonnage],lengthFt:[...out.lengthFt],containers:[...out.containers],vehicles:[...out.vehicles]};
}
function equipmentConflict(a,b){
 const out=[];
 for(const [k,label] of [['tonnage','Tonnage'],['lengthFt','Length'],['containers','Container'],['vehicles','Vehicle']]){
  const x=a[k]||[],y=b[k]||[];
  if(x.length&&y.length&&!x.some(v=>y.includes(v)))out.push({field:label,invoice:x.join('/'),quote:y.join('/')});
 }
 return out;
}
function investigateFee(r,q,peers){
 const num=v=>v===null||v===undefined||String(v).trim()===''||!Number.isFinite(Number(v))?null:Number(v);
 const cents=v=>Math.round(Number(v)*100);
 const flags=Array.isArray(r?.flags)?r.flags:[];
 const grouped=Array.isArray(peers)&&peers.length>1;
 const invAmount=grouped?(peers.every(p=>num(p.netRM)!==null)?peers.reduce((n,p)=>n+cents(p.netRM),0)/100:null):num(r?.netRM);
 const quoteAmount=q?num(q.total):null;
 const invQty=num(r?.quantity),quoteQty=q?num(q.qty):null;
 const genericUnit=u=>['','UNIT','UNITS','EACH','EA','PCS','PIECE','LOT','SET'].includes(String(u||'').trim().toUpperCase());
 const invUnitKnown=!genericUnit(r?.uom)||(invQty!==null&&invQty!==1);
 const printedUnit=num(r?.unitPrice)!==null&&num(r?.exRate)===null?num(r.unitPrice):null;
 const invUnitRate=!grouped&&invAmount!==null&&invQty?(printedUnit!==null&&Math.abs(printedUnit*invQty-invAmount)<=.05?printedUnit:invAmount/invQty):null;
 const quoteUnitRate=q&&num(q.rate)!==null?num(q.rate):(quoteAmount!==null&&quoteQty?quoteAmount/quoteQty:null);
 const ie=equipmentOf(r,'invoice'),qe=equipmentOf(q,'quote');
 const conflicts=q?equipmentConflict(ie,qe):[];
 const eqText=e=>[...e.tonnage,...e.lengthFt,...e.containers,...e.vehicles].join(' · ')||null;
 const diff=invAmount!==null&&quoteAmount!==null?(cents(invAmount)-cents(quoteAmount))/100:null;
 const text=String(r?.description||'')+' '+String(r?.originalOcrDescription||'');
 const transport=/transport|lorry|haulage|truck|delivery|low.?loader|trip|prime mover|trailer|collection/i.test(text+' '+String(q?.description||''));
 const docs=(r?.supportDocuments||[]).filter(d=>['DO','GATE_PASS','TRIP_RECORD','POD'].includes(d.docType));
 const proofStatus=docs.length||String(r?.serviceEvidence||'').trim().length>=4?'ok':'missing';
 const signals=[];
 const add=(key,severity,title,evidence,ask,short)=>signals.push({key,severity,title,evidence,ask,short:short||title});
 const qtyDiffers=!grouped&&invQty!==null&&quoteQty!==null&&Math.abs(invQty-quoteQty)>1e-6&&(invUnitKnown||flags.includes('QUANTITY_MISMATCH'));
 if(!q){
  const alt=(r?.alternatives||[]).filter(a=>a&&a.description).slice(0,2);
  add('new','high','Charge is not in the quotation',alt.length?`Closest quoted fees: ${alt.map(a=>`${a.description} (${Math.round((Number(a.score)||0)*100)}% similar)`).join(' · ')}`:'No quoted fee has a similar name.','Was this an extra service approved outside the quotation? Write who approved it, or attach the revised quote. If it is a quoted fee under another name, pick it in the full review form.');
 }else if(quoteAmount===null){
  add('unpriced','medium','Quoted fee has no price','The matched quotation line has no rate × quantity total.','Fill the supplier rate in the quotation before comparing. A blank quote is not RM0.');
 }
 if(grouped)add('split','medium',`${peers.length} invoice lines share one quoted fee`,`Combined invoice ${invAmount===null?'incomplete':'RM '+fmtMoney(invAmount)} vs quoted ${quoteAmount===null?'N/A':'RM '+fmtMoney(quoteAmount)}`,'Make sure the supplier did not split one service into extra charges, and that nothing is counted twice.');
 if(conflicts.length)add('equipment','high',`Different equipment: ${conflicts.map(c=>`invoice ${c.invoice} vs quoted ${c.quote}`).join(', ')}`,`AI read the invoice line "${String(r?.description||'').slice(0,80)}" and the quoted line "${String(q?.description||'').slice(0,80)}".`,'Was a different lorry / container actually used? Who asked for the change? Attach the trip record or booking confirmation.');
 else if(flags.includes('EQUIPMENT_MISMATCH'))add('equipment','high','Equipment or tonnage may differ','Matching engine flagged an equipment difference.','Check booked vs actual lorry size or container with the trip record.');
 if(qtyDiffers){
  const sameRate=invUnitRate!==null&&quoteUnitRate!==null&&Math.abs(invUnitRate-quoteUnitRate)<=Math.max(.05,quoteUnitRate*.005);
  add('quantity','high',`Quantity differs: invoice ${invQty} ${r.uom||''} vs quoted ${quoteQty} ${q.uom||''}`.replace(/\s+/g,' ').trim(),sameRate?`Unit rate is unchanged at RM ${fmtMoney(quoteUnitRate)} — the whole difference comes from quantity.`:invUnitRate!==null&&quoteUnitRate!==null?`Unit rate also changed: RM ${fmtMoney(invUnitRate)} vs RM ${fmtMoney(quoteUnitRate)}.`:'',sameRate?'Confirm the extra trips / units really happened (trip record, DO, weighbridge or CBM sheet).':'Both quantity and unit rate changed. Ask the supplier for the billing breakdown.',sameRate?'same rate, more quantity':'quantity and rate changed');
 }else if(flags.includes('QUANTITY_MISMATCH')&&!grouped)add('quantity','medium','Quantity / billing basis may have changed',`Invoice ${invQty??'?'} ${r?.uom||''} vs quoted ${quoteQty??'?'} ${q?.uom||''}`,'Verify actual quantity, CBM, weight or container count.');
 if(diff!==null&&!grouped&&Math.abs(diff)>.02&&quoteAmount){
  const ratio=invAmount/quoteAmount;
  const taxHit=[6,8,10].find(t=>Math.abs(invAmount-quoteAmount*(1+t/100))<=Math.max(.05,quoteAmount*.002));
  const taxOut=[6,8,10].find(t=>Math.abs(quoteAmount-invAmount*(1+t/100))<=Math.max(.05,invAmount*.002));
  const multiple=Math.round(ratio);
  const word=/(waiting|detention|demurrage|overtime|over\s*time|surcharge|fuel|peak|storage|after\s*hours?|weekend|public\s*holiday|urgent|express|re-?delivery|failed)/i.exec(text);
  if(taxHit)add('tax','high',`Difference is exactly ${taxHit}% of the quote`,`RM ${fmtMoney(quoteAmount)} × ${(1+taxHit/100).toFixed(2)} = RM ${fmtMoney(quoteAmount*(1+taxHit/100))}, the invoiced amount.`,`The invoice amount probably includes ${taxHit}% SST. Check the printed NET vs Gross on the PDF — enter NET, not Gross.`,`looks like ${taxHit}% SST included`);
  else if(taxOut)add('tax','medium',`Quote may include ${taxOut}% tax`,`Invoice RM ${fmtMoney(invAmount)} × ${(1+taxOut/100).toFixed(2)} ≈ quoted RM ${fmtMoney(quoteAmount)}.`,'Check whether the quotation rate was entered including SST.','quote may include SST');
  else if(!qtyDiffers&&multiple>=2&&multiple<=50&&Math.abs(ratio-multiple)<=.005)add('multiple','high',`Invoice is exactly ${multiple} × the quoted amount`,`RM ${fmtMoney(quoteAmount)} × ${multiple} = RM ${fmtMoney(invAmount)}.`,`Probably ${multiple} trips / containers / units were billed but the invoice shows ${invQty??1} ${r?.uom||'unit'}. Confirm the real quantity with the trip record.`,`exactly ${multiple}× quote`);
  if(word)add('surcharge','medium',`Invoice text mentions “${word[1].toUpperCase()}”`,`Printed description: “${String(r?.description||'').slice(0,100)}”.`,'This looks like an extra-time / surcharge item that is usually not in the base quote. Ask who approved it and for the time log.',`mentions ${word[1].toLowerCase()}`);
  if(!taxHit&&!taxOut&&!(multiple>=2&&Math.abs(ratio-multiple)<=.005)&&!qtyDiffers&&!conflicts.length){
   if(Math.abs(diff)<1)add('rounding','info',`Only RM ${fmtMoney(Math.abs(diff))} different`,'Small difference, likely rounding or currency conversion.','Confirm and note “rounding” as the reason.','likely rounding');
   else add('unitrate','high',`Same fee, same quantity — the price itself changed (${diff>0?'+':'−'}${(Math.abs(diff)/quoteAmount*100).toFixed(1)}%)`,`Quoted RM ${fmtMoney(quoteAmount)} → invoiced RM ${fmtMoney(invAmount)}. Equipment and quantity agree, so this is a rate difference.`,'Did the supplier revise the rate (new quote, fuel adjustment, peak season)? Ask for the revised quotation or approval email.','rate changed');
  }
 }
 const printedDO=String(r?.deliveryOrderRefs||'').trim();
 if(transport&&proofStatus!=='ok'){if(printedDO)add('service','medium',`Trip claimed with D/O ${printedDO.slice(0,60)} — copy not attached`,'The supplier printed a delivery-order number on the invoice. That is their claim, not proof.','Attach the DO / POD copy for that number, or confirm it against the site / warehouse record.');else add('service',flags.includes('SERVICE_EVIDENCE_REQUIRED')?'high':'medium','Lorry trip is not proven yet','No DO, gate pass, trip record or POD is attached, and no D/O number is printed on this invoice line.','Confirm the lorry actually departed: upload DO / POD or write the trip date and lorry number.');}
 if(r?.matchBasis==='amount'&&q&&!flags.includes('LOW_CONFIDENCE_QUOTE_MATCH'))add('match','info','Different name, same amount',`Invoice “${String(r?.description||'').slice(0,60)}” = quote “${String(q.description||'').slice(0,60)}”. Same amount, and it is the only quoted fee with this amount.`,'If it is a different service, choose another quoted fee.');
 if(flags.includes('LOW_CONFIDENCE_QUOTE_MATCH')&&q)add('match','medium','AI is not sure this is the same quoted fee',`Similarity ${Math.round((Number(r?.matchConfidence)||0)*100)}% between “${String(r?.description||'').slice(0,60)}” and “${String(q.description||'').slice(0,60)}”.`,'Confirm the match, or choose the correct quoted fee in the full review form.');
 const ocrNotes=(r?.ocrWarnings||[]).map(String).filter(Boolean);
 const ocrConfirms=ocrNotes.length&&ocrNotes.every(w=>/confirm|reconcile|agree|corroborat|match/i.test(w));
 if(r?.originalOcrNetRM===null)add('ocr','medium','Amount was not readable by OCR','The scanner found the row but not its NET amount; it was entered or corrected by a person.','Check the entered NET against the printed PDF line before explaining any difference.');
 else if(flags.includes('OCR_REVIEW_REQUIRED')&&ocrNotes.length)add('ocr',ocrConfirms?'info':'medium',ocrConfirms?'OCR double-checked this amount':'Scanner left a note on this line',ocrNotes.slice(0,2).join(' · ').slice(0,220),ocrConfirms?'':'Compare with the printed PDF line before writing a reason — the difference may be a reading error.');
 const sevRank={high:0,medium:1,info:2};signals.sort((a,b)=>sevRank[a.severity]-sevRank[b.severity]);
 const prompts={new:'e.g. Extra forklift requested by site on 12 Nov, approved by Mr Tan by email. Revised quote pending.',equipment:'e.g. 10T lorry not available, supplier sent 20T. Approved by PIC on WhatsApp 14 Nov.',quantity:'e.g. Cargo needed 3 trips instead of 2 because of overweight. Trip records attached.',multiple:'e.g. 2 lorries were used for the same delivery. Trip sheet attached.',tax:'e.g. Supplier invoice amount includes 8% SST; NET corrected to quoted amount.',surcharge:'e.g. Lorry waited 4 hours at port due to gate congestion; supplier charged waiting time.',unitrate:'e.g. Supplier increased rate from 1 Nov (fuel adjustment). Asked supplier for revised quotation.',service:'e.g. Trip done 15 Nov, lorry WXY 1234. DO attached / still waiting for POD.'};
 const top=signals.find(x=>prompts[x.key]);
 return {signals,transport,proofStatus,proofText:docs.length?docs.map(d=>`${d.docType} · ${d.filename}`).join(', '):String(r?.serviceEvidence||''),equipmentConflicts:conflicts,qtyDiffers,diff,
  reasonPrompt:top?prompts[top.key]:'Explain why this fee differs, or what proof is still pending (at least 10 characters).',
  invoice:{amount:invAmount,qtyText:invQty===null?null:`${invQty} ${r?.uom||''}`.trim(),unitRate:invUnitRate,equipmentText:eqText(ie)},
  quote:{amount:quoteAmount,qtyText:quoteQty===null?null:`${quoteQty} ${q?.uom||''}`.trim(),unitRate:quoteUnitRate,equipmentText:eqText(qe)}};
}
// Cause breakdown for the dashboard graph ("why do invoices differ from quotes?").
const CAUSE_LABELS={unitrate:'Rate changed',quantity:'Quantity / trips',multiple:'Billed multiple times',equipment:'Different equipment',new:'Not in quotation',tax:'SST / tax in amount',surcharge:'Waiting / surcharge',service:'Trip not proven',split:'Split across lines',ocr:'OCR uncertain',match:'Uncertain match',unpriced:'Quote not priced',rounding:'Rounding'};
function causeBreakdown(rec){
 const counts={};
 const quotes=new Map((rec.quoteFeeOptions||[]).map(q=>[q.id,q]));
 const groups=new Map();for(const r of rec.lines||[])if(r.quoteRowId){if(!groups.has(r.quoteRowId))groups.set(r.quoteRowId,[]);groups.get(r.quoteRowId).push(r);}
 for(const r of rec.lines||[]){
  if(r.status==='VerifiedQuotation')continue;
  const peers=groups.get(r.quoteRowId)||[];
  const st=investigateFee(r,quotes.get(r.quoteRowId),peers.length>1?peers:null);
  const top=st.signals.find(x=>x.severity!=='info')||st.signals[0];
  if(top){(counts[top.key]=counts[top.key]||{key:top.key,label:CAUSE_LABELS[top.key]||top.key,ids:[]}).ids.push(r.id);}
 }
 return Object.values(counts).sort((a,b)=>b.ids.length-a.ids.length);
}
function pickReasonCategory(key){
 const form=E('bmDetailSide').querySelector?.('[data-explain-form]');if(!form)return;
 form.querySelectorAll('[data-reason-cat]').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.reasonCat===key)));
 const cat=REASON_CATEGORIES.find(c=>c.key===key);const area=form.querySelector('.bm-explain-text');
 if(key==='AWAITING_SUPPLIER')form.querySelector('.bm-explain-pending').checked=true;
 if(area&&cat&&!area.value.trim()){area.value=cat.label+': ';}
 area?.focus();area?.setSelectionRange?.(area.value.length,area.value.length);
}
async function attachSideSupport(form){
 const record=state.record, lineId=form.dataset.explainForm;
 const fileInput=form.querySelector('.bm-explain-support-file');
 const typeInput=form.querySelector('.bm-explain-support-type');
 const button=form.querySelector('[data-side-upload]');
 const save=form.querySelector('.bm-explain-save');
 const status=form.querySelector('.bm-explain-upload-status');
 const say=(message,bad=false)=>{status.textContent=message;status.classList.toggle('bad',bad);};
 if(button.disabled||save.disabled||!record)return;
 const file=fileInput.files[0];
 if(!file)return say('Choose a supporting file first.',true);
 if(!/\.(pdf|png|jpe?g)$/i.test(file.name))return say('Choose a PDF, PNG or JPEG file.',true);
 if(file.size>8*1024*1024)return say('Choose a file no larger than 8 MB.',true);
 const docType=typeInput.value;
 for(const control of [fileInput,typeInput,button,save])control.disabled=true;
 say('Uploading…');
 try{
  const contentBase64=await new Promise((resolve,reject)=>{
   const reader=new FileReader();
   reader.onerror=()=>reject(Error('Unable to read the selected file.'));
   reader.onload=()=>resolve(String(reader.result).split(',')[1]);
   reader.readAsDataURL(file);
  });
  const response=await api(`/api/invoice-verification/${encodeURIComponent(record.id)}/lines/${encodeURIComponent(lineId)}/support`,
   {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({docType,filename:file.name,contentBase64})});
  if(state.record?.id!==record.id)return;
  const line=state.record.lines.find(item=>item.id===lineId);
  const uploadedLine=response.record.lines.find(item=>item.id===lineId);
  if(!line||!uploadedLine)return;
  if(state.record===record){
   state.record=response.record;
  }else{
   const uploaded=uploadedLine.supportDocuments.find(item=>item.id===response.evidenceId);
   if(uploaded&&!(line.supportDocuments||[]).some(item=>item.id===uploaded.id)){
    (line.supportDocuments??=[]).push(uploaded);
    line.evidenceVerified=false;
   }
  }
  if(state.selectedFee===lineId){
   const side=E('bmDetailSide');
   side.querySelector('[data-side-support-list]').innerHTML=sideSupportList(state.record,
    state.record.lines.find(item=>item.id===lineId));
   const checked=side.querySelector('.bm-proof-inspected');
   if(checked)checked.checked=false;
  }
  render();
  fileInput.value='';
  say('Attached. You can continue writing or save the explanation.');
 }catch(error){
  say('Upload failed: '+error.message,true);
 }finally{
  for(const control of [fileInput,typeInput,button,save])control.disabled=false;
 }
}
async function saveSideExplanation(form){
 const btn=form.querySelector('.bm-explain-save');
 if(btn.disabled)return;
 const lineId=form.dataset.explainForm;const status=form.querySelector('.bm-explain-status');
 const reason=form.querySelector('.bm-explain-text').value.trim();
 const category=form.querySelector('[data-reason-cat][aria-checked="true"]')?.dataset.reasonCat||'';
 const pending=form.querySelector('.bm-explain-pending').checked;
 if(reason.length<10){status.textContent='Write at least 10 characters: what happened, or what proof is still pending.';status.classList.add('bad');form.querySelector('.bm-explain-text').focus();return;}
 btn.disabled=true;status.classList.remove('bad');status.textContent='Saving…';
 try{
  const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}/explain`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason,evidencePending:pending,reasonCategory:category})});
  state.record=d.record;render();
  const left=dashboardData(state.record).rows.filter(x=>x.needsExplanation);
  const nextUp=left.find(x=>x.id!==lineId);
  msg(`Reason saved. ${left.length?left.length+' fee(s) still need a reason.':'All exceptions explained — you can Complete User Review.'} Journey unchanged.`);
  if(nextUp)showSide(nextUp.id);else showSide(lineId);
 }catch(err){status.textContent='Not saved: '+err.message;status.classList.add('bad');btn.disabled=false;}
}
// ───────── V132A · formatting + quotation → invoice bridge (waterfall) ─────────
function vxMoney(n,dp=2){return Number(n||0).toLocaleString('en-MY',{minimumFractionDigits:dp,maximumFractionDigits:dp});}
function vxRM(n,dp=2){const v=Number(n||0);return (v<0?'−':'')+'RM '+vxMoney(Math.abs(v),dp);}
function vxCompact(n){const v=Number(n||0),a=Math.abs(v);const s=a>=1e6?(a/1e6).toFixed(a>=1e7?0:1)+'M':a>=1e3?(a/1e3).toFixed(a>=1e4?0:1)+'k':String(Math.round(a));return (v<0?'−':'')+s;}
function bridgeData(rec){
 const ok=x=>x!==null&&x!==undefined&&String(x).trim()!==''&&Number.isFinite(Number(x));
 const cents=x=>Math.round(Number(x)*100);
 const quotes=new Map((rec.quoteFeeOptions||[]).map(q=>[q.id,q]));
 const groups=new Map();const causes=new Map();
 let unmatched=0,quoted=0,savings=0,incomplete=0,invoice=0;
 for(const r of rec.lines||[]){
  if(ok(r.netRM))invoice+=cents(r.netRM);
  if(r.quoteRowId&&quotes.has(r.quoteRowId)){if(!groups.has(r.quoteRowId))groups.set(r.quoteRowId,[]);groups.get(r.quoteRowId).push(r);}
  else if(ok(r.netRM))unmatched+=cents(r.netRM);
 }
 for(const [id,items] of groups){
  const q=quotes.get(id);
  if(!ok(q.total)||items.some(x=>!ok(x.netRM))){incomplete+=items.reduce((n,x)=>n+(ok(x.netRM)?cents(x.netRM):0),0);continue;}
  const inv=items.reduce((n,x)=>n+cents(x.netRM),0),diff=inv-cents(q.total);quoted+=cents(q.total);
  if(diff>0){
   const st=typeof investigateFee==='function'?investigateFee(items[0],q,items.length>1?items:null):null;
   const top=st?.signals?.find(x=>x.severity!=='info'&&!['service','ocr','match'].includes(x.key))||st?.signals?.find(x=>x.severity!=='info');
   const label=(typeof CAUSE_LABELS!=='undefined'&&top&&CAUSE_LABELS[top.key])||'Price difference';
   causes.set(label,(causes.get(label)||0)+diff);
  }else if(diff<0)savings+=diff;
 }
 const steps=[{label:'Quoted · comparable fees',value:quoted/100,kind:'total'}];
 for(const [label,v] of [...causes].sort((a,b)=>b[1]-a[1]))steps.push({label:label,value:v/100,kind:'up'});
 if(savings)steps.push({label:'Below quotation',value:savings/100,kind:'down'});
 if(unmatched)steps.push({label:'Not in quotation',value:unmatched/100,kind:'up',tone:'rose'});
 if(incomplete)steps.push({label:'Not comparable · missing price',value:incomplete/100,kind:'up',tone:'muted'});
 steps.push({label:'Invoice · NET total',value:invoice/100,kind:'total',final:true});
 return {steps,quoted:quoted/100,invoice:invoice/100,unmatched:unmatched/100,over:[...causes.values()].reduce((n,v)=>n+v,0)/100,savings:savings/100};
}
function bridgeHtml(rec){
 const b=bridgeData(rec);
 if(!(b.invoice>0)&&!(b.quoted>0))return '';
 let run=0;const placed=b.steps.map(s=>{let start,end;if(s.kind==='total'){start=0;end=s.value;}else{start=run;end=run+s.value;}run=end;return {...s,start,end};});
 const max=Math.max(1,...placed.flatMap(s=>[s.start,s.end]));
 const rows=placed.map(s=>{
  const left=Math.min(s.start,s.end)/max*100,width=Math.max(.8,Math.abs(s.end-s.start)/max*100);
  const tone=s.kind==='total'?(s.final?'final':'base'):s.kind==='down'?'green':(s.tone||'amber');
  const sign=s.kind==='total'?'':s.value>=0?'+':'';
  return `<div class="vx-bridge-row vx-bridge-${s.kind}"><span class="vx-bridge-label">${s.kind==='up'?'<em>+</em>':s.kind==='down'?'<em>−</em>':s.final?'<em>=</em>':''}${esc(s.label)}</span><span class="vx-bridge-track"><i class="vx-bridge-bar vx-${tone}" style="left:${left.toFixed(2)}%;width:${width.toFixed(2)}%"></i></span><b>${sign}${vxRM(s.value)}</b></div>`;
 }).join('');
 const gap=b.invoice-b.quoted;
 return `<div class="bm-dash-panel vx-bridge" aria-label="How the quotation becomes the invoice"><div class="bm-dash-chart-head"><strong>Quotation → invoice bridge</strong><span>Invoice is ${gap>=0?vxRM(gap)+' above':vxRM(-gap)+' below'} the comparable quote${b.unmatched?` · ${vxRM(b.unmatched)} not quoted`:''}</span></div><div class="vx-bridge-rows">${rows}</div><p class="vx-foot">Each bar starts where the previous one ends. Charges not in the quotation and missing prices are shown on their own, never treated as RM 0.</p></div>`;
}
// V132A: what would stop the COO approval of a fee (server computes approvalBlockers; transport fallback for older payloads).
function lineBlockers(l){if(!l||l.status==='VerifiedQuotation'||l.status==='Confirmed')return [];if(Array.isArray(l.approvalBlockers))return l.approvalBlockers;const trip=/\b(HAULAGE|TRANSPORT|TRANSPORTATION|TRUCK|LORRY|WAITING|UNSTUFFING)\b/i.test(String(l.description||'').replace(/[^A-Za-z0-9]+/g,' '));if(!trip||l.evidenceVerified)return [];return [(l.supportDocuments||[]).some(d=>['DO','GATE_PASS','TRIP_RECORD','POD'].includes(d.docType))?'Reviewer must inspect the uploaded transport evidence':'Transport charge requires an attached DO, Gate Pass, Trip Record or POD'];}
const HARD_BLOCKERS=['Quotation fee no longer exists for this supplier','Verify invoice NET and positive quantity before confirmation','Correct or confirm fee description first','Invoice printed NET does not reconcile with all fee rows'];
const BLOCKER_HELP={'Explain OCR description correction':'The fee name was changed from the scanned text — the User must write why (Full review form → OCR correction reason).','Reviewer must inspect the uploaded transport evidence':'A Manager must open the trip proof and confirm it matches this trip.','Transport charge requires an attached DO, Gate Pass, Trip Record or POD':'The User must attach the DO / POD / gate pass / trip record.','Explain exceptions or flag the fee for more evidence':'The User must explain the difference (at least 10 characters).','Unquoted fee requires an explicit explanation':'Not in the quotation — the User must explain who approved it.','Invoice printed NET does not reconcile with all fee rows':'The fee rows do not add up to the printed invoice NET — fix the scanned amounts.','Verify invoice NET and positive quantity before confirmation':'Amount or quantity is missing.'};
const CODES=window.BM_VERIFICATION_CODES||{};
function openNextExplanation(){
 if(!state.record)return;
 const left=dashboardData(state.record).rows.filter(x=>x.needsExplanation);
 if(!left.length){msg('No fee is waiting for a reason. You can Complete User Review.');return;}
 const open=!E('bmDetailSide').hidden;const cur=state.record.lines.findIndex(l=>l.id===state.selectedFee);
 const after=(!open&&left.find(x=>x.id===state.selectedFee))||left.find(x=>x.index>cur)||left[0];
 showSide(after.id);setTimeout(()=>E('bmDetailSide').querySelector('.bm-explain-text')?.focus(),30);
}
// V130A keyboard-first review: no mouse needed once the invoice is scanned.
document.addEventListener('keydown',e=>{
 const side=E('bmDetailSide');const open=side&&!side.hidden;
 const typing=e.target.closest?.('input,textarea,select,[contenteditable="true"]');
 if(open){
  if(e.key==='Escape'){e.preventDefault();closeSide();E('review').querySelector(`[data-dash-line="${CSS.escape(state.selectedFee||'')}"]`)?.focus();return;}
  if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){const form=side.querySelector('[data-explain-form]');if(form){e.preventDefault();saveSideExplanation(form);}return;}
  if(typing)return;
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){const b=side.querySelector(`[data-side-go]:nth-of-type(${e.key==='ArrowLeft'?1:2})`);if(b&&b.dataset.sideGo){e.preventDefault();showSide(b.dataset.sideGo);}return;}
  if(/^[1-9]$/.test(e.key)){const c=REASON_CATEGORIES[Number(e.key)-1];if(c&&side.querySelector('[data-explain-form]')){e.preventDefault();pickReasonCategory(c.key);}return;}
  return;
 }
 if(typing||e.ctrlKey||e.metaKey||e.altKey||!state.record||state.step==='details')return;
 if(e.key==='e'||e.key==='E'){e.preventDefault();openNextExplanation();}
 if(e.key==='/'){const first=E('review').querySelector('[data-dash-line]');if(first){e.preventDefault();first.focus();}}
});
// Up/Down moves between dashboard fee rows; Enter opens the evidence drawer.
E('review').addEventListener('keydown',e=>{
 const row=e.target.closest?.('.bm-dash-fee');if(!row||!['ArrowDown','ArrowUp'].includes(e.key))return;
 const all=[...E('review').querySelectorAll('.bm-dash-fee')];const i=all.indexOf(row);const next=all[i+(e.key==='ArrowDown'?1:-1)];
 if(next){e.preventDefault();next.focus();}
});
// Type-to-find job: "J-1000" (or the old "Q-1000"), project or customer → Enter. Supplier auto-picked when only one.
(function quoteFinder(){
 const find=E('quoteFind'),select=E('quote');if(!find||!select)return;
 const box=document.createElement('ul');box.className='bm-palette';box.id='quoteFindList';box.setAttribute('role','listbox');box.hidden=true;find.insertAdjacentElement('afterend',box);
 let items=[],active=0;
 const label=x=>`${x.quotationNumber||'No job no.'} · ${x.project||''}${x.customer?' · '+x.customer:''}`;
 const draw=()=>{
  const q=find.value.trim().toLowerCase().replace(/^[jq]-?0*/,'');
  const words=q.split(/[\s,\uff0c;\uff1b\u3001]+/).filter(Boolean);   // 1C89: a comma is the next thing looked for
  items=state.quotes.filter(x=>{const t=[x.quotationNumber,x.project,x.customer,x.destination].join(' ').toLowerCase().replace(/\b[jq]-0*/g,'j-');return words.every(w=>t.includes(w));}).slice(0,8);
  if(active>=items.length)active=0;
  box.innerHTML=items.map((x,i)=>`<li role="option" data-i="${i}" aria-selected="${i===active}">${esc(label(x))}${i===active?'<kbd>Enter</kbd>':''}</li>`).join('')||'<li class="empty">No quotation matches</li>';
  box.hidden=document.activeElement!==find;
 };
 const choose=async x=>{
  if(!x)return;select.value=x.id;find.value=x.quotationNumber||x.project||'';box.hidden=true;
  await select.onchange?.();
  const sup=E('supplier');const opts=[...sup.options].filter(o=>o.value);
  if(opts.length===1){sup.value=opts[0].value;E('pdf').focus();msg(`${x.quotationNumber} · supplier ${opts[0].textContent} selected. Choose the invoice PDF.`);}
  else{sup.focus();msg(`${x.quotationNumber} selected. Pick the supplier (↑↓), then the PDF.`);}
 };
 find.addEventListener('input',()=>{active=0;draw();});find.addEventListener('focus',draw);
 find.addEventListener('blur',()=>setTimeout(()=>box.hidden=true,120));
 box.addEventListener('mousedown',e=>{const li=e.target.closest('li[data-i]');if(li){e.preventDefault();choose(items[Number(li.dataset.i)]);}});
 find.addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(items.length){active=(active+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;draw();}}
  else if(e.key==='Enter'){e.preventDefault();choose(items[active]);}
  else if(e.key==='Escape'){find.value='';draw();}
 });
})();
E('bmDetailSide').onsubmit=e=>{const proof=e.target.closest?.('[data-proof-form]');if(proof){e.preventDefault();saveSideProof(proof);return;}const form=e.target.closest?.('[data-explain-form]');if(!form)return;e.preventDefault();saveSideExplanation(form);};
async function saveSideProof(form){
 const lineId=form.dataset.proofForm,status=form.querySelector('.bm-proof-status'),btn=form.querySelector('.bm-proof-save');
 const file=form.querySelector('.bm-proof-file').files[0],ref=form.querySelector('.bm-proof-ref').value.trim(),inspected=form.querySelector('.bm-proof-inspected').checked;
 const say=(t,bad=false)=>{status.textContent=t;status.classList.toggle('bad',bad);};
 if(!file&&!ref)return say('Choose the proof file, or at least write the D/O / lorry reference.',true);
 if(file&&file.size>8*1024*1024)return say('File must be under 8 MB.',true);
 if(file&&!inspected)return say('Tick "I opened the document" after checking it matches this trip.',true);
 btn.disabled=true;say('Saving…');
 try{
  if(file){
   const contentBase64=await new Promise((ok,bad)=>{const rd=new FileReader();rd.onerror=()=>bad(Error('Cannot read file'));rd.onload=()=>ok(String(rd.result).split(',')[1]);rd.readAsDataURL(file);});
   const up=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}/support`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({docType:form.querySelector('.bm-proof-type').value,filename:file.name,contentBase64})});
   state.record=up.record;
  }
  const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({serviceEvidence:ref,evidenceVerified:!!(inspected&&(file||(state.record.lines.find(l=>l.id===lineId)?.supportDocuments||[]).length))})});
  state.record=d.record;render();showSide(lineId);
  msg(file?'Trip proof attached and marked as inspected. Journey unchanged.':'Trip reference saved. the Manager still needs an attached document to approve.');
 }catch(err){say('Not saved: '+err.message,true);btn.disabled=false;}
}

// 1C53: the review stamp next to the invoice's title — "COO REVIEWED · name · date", or "WAITING FOR REVIEW" once the
// manager has it (in the approval card at the top of the Review screen)
function vxReviewSeal(rec){const st=rec.workflowStage||'USER_REVIEW';return window.BMReview?`<div class="vx-review-seal">${BMReview.seal(rec,{pending:['COO_REVIEW','COO_APPROVED'].includes(st),waitText:st==='COO_APPROVED'?'Approved by the manager · not reviewed by the COO yet':'With the manager · not reviewed by the COO yet'})}</div>`:'';}
function render(){const rec=state.record;if(!rec)return;
E('overall').textContent=`${rec.quotationNumber||''} · ${rec.lines.filter(x=>['Confirmed','VerifiedQuotation'].includes(x.status)).length}/${rec.lines.length} confirmed`;
const verified=rec.lines.filter(x=>['Confirmed','VerifiedQuotation'].includes(x.status)).length;
const variance=rec.lines.filter(x=>x.status!=='VerifiedQuotation'&&(x.flags||[]).some(f=>['PRICE_VARIANCE','QUANTITY_MISMATCH','EQUIPMENT_MISMATCH','UNMATCHED_FEE','SERVICE_EVIDENCE_REQUIRED'].includes(f))).length;
const header=typeof vxWorkflowHtml==='function'?vxWorkflowHtml(rec):workflowPanel(rec);
E('review').innerHTML=header+vxSharedTrip(rec)+vxSavedShipmentDetails(rec)+dashboardHtml(rec)+`<div class="bm-detail-editor" id="bmDetailEditor" ${state.showAllFees?'':'hidden'}><div class="workbench-guide"><b>Invoice details saved · AI comparison ready</b><br>AI pre-matches the fees. Only open rows with a price, quantity, equipment or service question. Confirming here never posts to Journey.<div class="inline" style="margin-top:9px">${canPrepare()&&['USER_REVIEW','RETURNED_USER'].includes(stageOf())?'<button type="button" data-action="rematch">Refresh AI matching</button>':''}<button type="button" class="ghost" data-review-jump="flagged">Show flagged / exceptions</button></div></div>`+rec.lines.map((r,i)=>{const confirmed=['Confirmed','VerifiedQuotation'].includes(r.status);const isFlagged=r.status==='Flagged';const options=rec.quoteFeeOptions||[];
const choices=options.map(x=>`<option value="${esc(x.id)}" ${x.id===r.quoteRowId?'selected':''}>${esc(x.description)} · ${x.total===null?'No quoted total':'RM '+Number(x.total).toFixed(2)} · ${esc(x.uom)}</option>`).join('');
const originalQuote=options.find(x=>x.id===r.quoteRowId);const quotedAmount=originalQuote?.total;const invAmount=(r.netRM===null || r.netRM===undefined || String(r.netRM).trim()==='')?NaN:Number(r.netRM);
const hasComparison=quotedAmount!==null && quotedAmount!==undefined && Number.isFinite(Number(quotedAmount)) && Number.isFinite(invAmount);
const diff=hasComparison?invAmount-Number(quotedAmount):null;const pct=hasComparison&&Number(quotedAmount)!==0?diff/Number(quotedAmount)*100:null;
const money=n=>Number(n).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const reviewFlags=(r.flags||[]).filter(x=>!['ROUTE_REQUIRES_CONFIRMATION','CLASSIFICATION_REQUIRES_CONFIRMATION','EQUIPMENT_REQUIRES_CONFIRMATION'].includes(x));
// Older drafts have stale flags from earlier matching algorithms. Display the
// current quotation and amounts, while keeping serious OCR/service issues.
const cleanUnit=(x)=>String(x||'').toUpperCase().trim().replace(/[^A-Z0-9]/g,'');
const unitCompatible=originalQuote && ((cleanUnit(r.uom)===cleanUnit(originalQuote.uom))||(!cleanUnit(r.uom)||!cleanUnit(originalQuote.uom))||(['UNIT','EACH','EA','PCS','PIECE'].includes(cleanUnit(r.uom)))||(['UNIT','SET','LOT','EACH','EA','PCS','PIECE'].includes(cleanUnit(r.uom))&&['UNIT','SET','LOT','EACH','EA','PCS','PIECE'].includes(cleanUnit(originalQuote.uom))&&Number(r.quantity)===1&&Number(originalQuote.qty)===1&&diff!==null&&Math.abs(diff)<=.02));
const attention=reviewFlags.filter(x=>!(x==='UNMATCHED_FEE'&&originalQuote) && !(x==='UOM_MISMATCH'&&unitCompatible) && !(x==='PRICE_VARIANCE'&&diff!==null&&Math.abs(diff)<=.02));
const priceVariance=diff!==null&&Math.abs(diff)>.02;
const differencePct=diff!==null&&Number(quotedAmount)>0?Math.abs(diff)/Number(quotedAmount)*100:null;
const valueExplanation=priceVariance?`${diff>0?'Invoice is higher than quotation':'Invoice is lower than quotation'} by RM ${money(Math.abs(diff))}${differencePct===null?'':` (${differencePct.toFixed(1)}%)`}. Confirm whether rate, quantity or supplier billing changed; record the reason.`:'';
const significant=attention.filter(x=>(x!=='QUANTITY_MISMATCH'||!['','UNIT','EACH','EA','PCS','PIECE'].includes(cleanUnit(r.uom)))&&['UNMATCHED_FEE','PRICE_VARIANCE','UOM_MISMATCH','QUANTITY_MISMATCH','EQUIPMENT_MISMATCH','SERVICE_EVIDENCE_REQUIRED','OCR_REVIEW_REQUIRED','LOW_CONFIDENCE_QUOTE_MATCH','MISSING_QUOTED_AMOUNT','ZERO_NET_REVIEW'].includes(x));
const cleanMatched=!!originalQuote&&diff!==null&&!priceVariance&&!significant.length;
const flagLabels={PRICE_VARIANCE:'Invoice amount differs from quote; request revised pricing reason',
UNMATCHED_FEE:'No matching quotation fee; ask why this charge was added',
EQUIPMENT_MISMATCH:'Equipment / tonnage does not match; verify actual trip or container',
QUANTITY_MISMATCH:'Invoice quantity differs from quotation',
UOM_MISMATCH:'Invoice billing unit differs from quotation',
SERVICE_EVIDENCE_REQUIRED:'Transport proof is missing; request DO, Gate Pass or POD',
OCR_REVIEW_REQUIRED:'OCR reading needs original PDF review',
LOW_CONFIDENCE_QUOTE_MATCH:'AI match is uncertain; choose the correct quoted fee',
MISSING_QUOTED_AMOUNT:'Quotation amount is missing; comparison unavailable'};
const finding=attention.filter(x=>flagLabels[x]).map(x=>flagLabels[x]).slice(0,2);
const statusLabel=r.postedId?'Posted to Journey':confirmed?(r.reconciliationStatus==='CONFIRMED_WITH_VARIANCE'?'COO Approved · Difference':r.reconciliationStatus==='CONFIRMED_WITH_NOTES'?'COO Approved · Noted':'COO Approved'):isFlagged?'Explanation requested':cleanMatched?(stageOf()==='COO_REVIEW'?'Ready for COO':'AI review · No problem'):significant.length?'Needs explanation':'AI review pending';
return `<section class="fee ${confirmed?'confirmed':''}" data-line="${esc(r.id)}"><div class="title-row"><b>#${i+1} ${esc(r.description)}</b><span class="pill ${confirmed?'ok':cleanMatched?'ready':'warn'}">${statusLabel}</span></div>
<div class="fee-summary bm-context-summary"><span>From <strong>${esc(r.origin||'Check source')}</strong> → <strong>${esc(r.dest||'Check source')}</strong></span><span>Weight <strong>${esc(r.shipmentWeightKg??'N/A')} kg</strong></span><span>Volume <strong>${esc(r.shipmentVolumeM3??'N/A')} m³</strong></span><span>Tonnage <strong>${esc(r.tonnage||'N/A')}</strong></span><span>Length <strong>${esc(r.lengthFt||'N/A')}</strong></span><span>Container <strong>${esc(r.container||'N/A')}</strong></span></div>
<div class="fee-summary"><button type="button" class="ghost" data-action="view-evidence">Open PDF / quotation / history ↗</button></div>${originalQuote?`<div class="fee-summary bm-quote-identity"><span>Matched quote: <strong>${esc(originalQuote.description)}</strong></span></div>`:''}<div class="fee-summary"><span>Invoice <strong>${Number.isFinite(invAmount)?'RM '+money(invAmount):'Amount missing'}</strong></span><span>Quote <strong>${hasComparison?'RM '+money(quotedAmount):'Unmatched'}</strong></span><span>${diff===null?'No comparison':`Difference <strong>${diff>=0?'+':''}RM ${money(diff)}</strong>`}</span></div>
${cleanMatched?'<div class="bm-verdict good">AI review · No price or matching issue found. Ready for COO review.</div>':priceVariance?`<div class="bm-verdict issue"><b>${esc(valueExplanation)}</b>${finding.filter(x=>!x.startsWith('Invoice amount differs')).length?`<div class="bm-extra-reasons">${esc(finding.filter(x=>!x.startsWith('Invoice amount differs')).join(' · '))}</div>`:''}</div>`:finding.length?`<div class="bm-verdict issue">${esc(finding.join(' · '))}</div>`:''}${!confirmed&&state.step==='compare'&&['USER_REVIEW','RETURNED_USER'].includes(stageOf())&&canPrepare()&&significant.length?
 `<div class="bm-quick-explain"><label>Why is this fee different? Or state what evidence is still pending.<textarea class="bm-quick-reason" placeholder="Example: Supplier explanation requested for the RM ${diff===null?'unmatched fee':money(Math.abs(diff))+' difference'}. Waiting for revised quote or trip record.">${esc(r.reason||'')}</textarea></label><label class="inline"><input class="bm-quick-pending" type="checkbox" style="width:auto" ${r.evidencePending?'checked':''}/> Supplier explanation / proof still pending</label><button type="button" data-action="quick-explain">Save explanation</button><span class="bm-inline-feedback" role="status"></span></div>`:''}
<div class="inline bm-review-actions" style="margin-bottom:8px"><button type="button" class="ghost" data-action="history">History</button>${!cleanMatched?`<button type="button" class="ghost" data-action="expand">Open review</button>`:''}</div><details class="fee-detail" ${!confirmed && isFlagged?'open':''}><summary>${confirmed?'Approved record':cleanMatched?'Quote details':'Explain difference'}</summary>
<details class="advanced-review"><summary>Advanced details (only if needed)</summary>
<div class="notes advanced-evidence" style="margin-top:9px"><b>AI fee suggestion:</b> ${esc(r.aiInterpretation?.feeFamily||'Unclassified')} · Tonnage ${esc((r.aiInterpretation?.equipment?.tonnage||[]).join(', ')||'not identified')} · Length ${esc((r.aiInterpretation?.equipment?.lengthFt||[]).join(', ')||'not identified')} · Container ${esc((r.aiInterpretation?.equipment?.containers||[]).join(', ')||'not identified')}<br><b>Suggested origin → destination:</b> ${esc(r.aiInterpretation?.route?.origin||'not identified')} → ${esc(r.aiInterpretation?.route?.destination||'not identified')} (verify against PDF; not auto-approved)</div>
<div class="notes advanced-evidence" style="margin-top:9px"><b>Original OCR (read-only):</b> ${esc(r.originalOcrText||r.originalOcrDescription||'Original OCR unavailable in legacy record')} · Page ${esc(r.page)}<br><b>Original amount:</b> ${r.originalOcrNetRM==null?'Not identified':'RM '+money(r.originalOcrNetRM)}<br>${r.amountReviewSuggestion?.net&&r.originalOcrNetRM==null?`<b>OCR candidate (NOT verified):</b> NET RM ${esc(r.amountReviewSuggestion.net)}${r.amountReviewSuggestion.sst!=null?` · Tax RM ${esc(r.amountReviewSuggestion.sst)}`:""}${r.amountReviewSuggestion.gross!=null?` · Gross RM ${esc(r.amountReviewSuggestion.gross)}`:""} · Open PDF page ${esc(r.page)} to check printed NET, QTY, SST and Gross before entering a verified amount.<br>`:''}${(r.ocrCorrections||[]).map(c=>`<small>Correction: ${esc(c.before)} → ${esc(c.after)} · ${esc(c.by)} · ${esc(c.at)}</small>`).join('<br>')}<br><b>OCR cannot establish fee identity by itself.</b> If correcting B/L to THC, choose the appropriate Quotation fee again and reconfirm the Journey classification.</div>
<label style="margin-top:9px">Verified Fee Description<input name="description" value="${esc(r.description)}" ${confirmed||readonly()?'disabled':''}></label>
<div class="grid"><label>Verified NET (RM)<input name="netRM" type="number" step=".01" min="0" value="${esc(r.netRM)}" ${confirmed||readonly()?'disabled':''}></label><label>QTY<input name="quantity" type="number" min=".001" step="any" value="${esc(r.quantity)}" ${confirmed||readonly()?'disabled':''}></label><label>UOM<input name="uom" value="${esc(r.uom)}" ${confirmed||readonly()?'disabled':''}></label><label>Suggested Service Code<select name="code" ${confirmed||readonly()?'disabled':''}><option value="" ${!r.code?'selected':''} disabled>Review classification</option>${Object.keys(CODES).sort().map(c=>`<option value="${esc(c)}" ${c===r.code?'selected':''}>${esc(c)} · ${esc(CODES[c])}</option>`).join('')}</select></label></div>
<label class="inline" style="margin-top:8px"><input name="classificationVerified" type="checkbox" ${r.classificationVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I checked fee identity and classification against the original PDF (THC and B/L are different fees)</label>
<label class="inline" style="margin-top:8px"><input name="amountVerified" type="checkbox" ${r.amountVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I checked the exact NET amount against the printed invoice page and verified NET is not Gross or SST</label>
<label>OCR Correction Reason (required when changing Fee Description)<textarea name="ocrCorrectionReason" ${confirmed||readonly()?'disabled':''} placeholder="What did OCR read incorrectly? Cite source PDF page and verified description.">${esc(r.ocrCorrectionReason||'')}</textarea></label>
${r.tripDetails?`${vxTripSummary(r)}<div class="grid">${[
 ['Trip service date','serviceDate',vxDisplayDate(r.serviceDate)],
 ['DO No','deliveryOrderRefs',r.deliveryOrderRefs],['Lorry registration','vehicleRegistration',r.vehicleRegistration],
 ['Printed vehicle marker','vehicleMarker',r.vehicleMarker]
 ].map(([label,key,value])=>`<label>${esc(label)}<input name="${key}" value="${esc(value||'')}" maxlength="${key==='deliveryOrderRefs'?160:80}" ${confirmed||readonly()?'disabled':''}></label>`).join('')}</div>`:''}
<div class="split" style="margin-top:9px"><label>Fee Origin (not necessarily project origin)<input name="origin" value="${esc(r.origin)}" ${confirmed||readonly()?'disabled':''}></label><label>Fee Destination<input name="dest" value="${esc(r.dest)}" ${confirmed||readonly()?'disabled':''}></label></div><label class="inline" style="margin-top:8px"><input name="routeVerified" type="checkbox" ${r.routeVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I verified this fee's origin and destination against evidence</label>
<div class="anchor-panel" style="margin-top:10px"><b>Shipment details (whole shipment, not per-fee quantity)</b><p class="muted">These are shipment-level anchors. They do not replace this fee's own QTY/UOM. Blank means not supported by this invoice.</p>
<div class="split"><label>Shipment weight (kg)<input name="shipmentWeightKg" type="number" min="0.001" step="any" value="${esc(r.shipmentWeightKg??'')}" ${confirmed||readonly()?'disabled':''} placeholder="Not available"></label>
<label>Shipment volume (m³)<input name="shipmentVolumeM3" type="number" min="0.001" step="any" value="${esc(r.shipmentVolumeM3??'')}" ${confirmed||readonly()?'disabled':''} placeholder="Not available"></label></div>
<label class="inline" style="margin-top:8px"><input name="shipmentMeasurementsVerified" type="checkbox" ${r.shipmentMeasurementsVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I verified shipment weight / m³ against the original PDF or supporting evidence (if provided)</label>
</div>
<div class="grid"><label>Equipment / container<input name="container" value="${esc(r.container)}" ${confirmed||readonly()?'disabled':''}></label><label>Lorry tonnage<input name="tonnage" value="${esc(r.tonnage)}" ${confirmed||readonly()?'disabled':''}></label><label>Lorry length FT<input name="lengthFt" value="${esc(r.lengthFt)}" ${confirmed||readonly()?'disabled':''}></label><label>Invoice page<input value="${esc(r.page)}" disabled></label></div><label class="inline" style="margin-top:8px"><input name="equipmentVerified" type="checkbox" ${r.equipmentVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I verified inferred vehicle tonnage / equipment length against source evidence</label>
</details>
<label style="margin-top:9px">Suggested quotation fee<select name="quoteRowId" ${confirmed||readonly()?'disabled':''}><option value="">Unmatched / no quote evidence</option>${choices}</select></label>
<div class="split" style="margin-top:9px"><div class="notes">Quoted line amount (rate × qty × FX; excl. overall SST/discount): <b>${hasComparison?'RM '+money(quotedAmount):'Not matched'}</b></div><div class="notes">Invoice NET: <b>${Number.isFinite(invAmount)?'RM '+money(invAmount):'Not verified'}</b> · Variance: <b>${diff===null?'Unverifiable':(diff>=0?'+':'')+'RM '+money(diff)+(pct===null?'':' ('+(pct>=0?'+':'')+pct.toFixed(1)+'%)')}</b></div></div>
<div class="flags"><b>${(r.flags||[]).length?'Review required:':'No automatic exception'}</b> ${esc((r.flags||[]).join(' · ')||'Human confirmation still required.')}<br><small>AI suggestions require review when uncertain.</small></div>
<label>Reason for difference (only if needed)<textarea name="reason" ${confirmed||readonly()?'disabled':''}>${esc(r.reason)}</textarea></label>
<details class="advanced-review"><summary>Transport proof / Supporting documents (if needed)</summary><label>Service evidence reference (DO / gate pass / trip record / amended quote)<textarea name="serviceEvidence" ${confirmed||readonly()?'disabled':''}>${esc(r.serviceEvidence)}</textarea></label>
<div class="notes" style="margin-top:10px"><b>Attached evidence (shared PostgreSQL, immutable)</b><div class="evidence-docs">${(r.supportDocuments||[]).map(d=>`<div class="history-row"><a target="_blank" rel="noopener" href="/api/invoice-verification/${encodeURIComponent(rec.id)}/lines/${encodeURIComponent(r.id)}/support/${encodeURIComponent(d.id)}">${esc(d.docType)} · ${esc(d.filename)}</a><span>${Math.round(d.sizeBytes/1024)} KB</span></div>`).join('')||'<span>No supporting files attached yet</span>'}</div></div>
${confirmed?'':`<div class="split" style="margin-top:10px"><label>Evidence category<select name="supportType"><option value="DO">Delivery Order</option><option value="GATE_PASS">Gate Pass</option><option value="TRIP_RECORD">Trip Record</option><option value="POD">Proof of Delivery</option><option value="REVISED_QUOTE">Revised Quotation</option><option value="OTHER">Other</option></select></label><label>Upload DO / Gate Pass / Trip evidence (max 8 MB)<input name="supportFile" type="file" accept=".pdf,.png,.jpg,.jpeg"></label></div><button class="ghost" data-action="upload">Upload Supporting Evidence</button>`}
<label class="inline" style="margin-top:8px"><input name="evidenceVerified" type="checkbox" ${r.evidenceVerified?'checked':''} ${confirmed||readonly()?'disabled':''} style="width:auto"> I personally inspected the attached documents and verified the service evidence (a reference number alone is insufficient)</label>

</details>
<div class="notes advanced-evidence" style="margin-top:8px">If you change fee amount, route, equipment, description or matching: click <b>Save Review</b> first. Recheck the verification boxes before COO/Admin confirms. A changed fee cannot reuse an old sign-off.</div><div class="inline" style="margin-top:10px">${confirmed||readonly()?'':`<button type="button" data-action="save" class="ghost">Save Explanation / Details</button>${stageOf()==='COO_REVIEW'&&canApprove()?'<button type="button" data-action="flag" class="danger">⚑ Request Explanation</button>':''}`}</div><p class="bm-inline-feedback" role="status" aria-live="polite"></p></details>${state.step==='coo'&&stageOf()==='COO_REVIEW'&&canApprove()?`<div class="inline" style="margin-top:8px">${confirmed&&r.status==='VerifiedQuotation'?'<button type="button" class="ghost" data-action="reopen">Reopen with reason</button>':!confirmed?'<button type="button" data-action="confirm">✓ Approve fee</button>':''}</div>`:''}<div class="hist hidden"></div>
</section>`}).join('')+'</div>'; }
E('review').ondblclick=e=>{const card=e.target.closest('[data-line]');if(card&&!e.target.closest('button,input,textarea,select,a,summary'))showSide(card.dataset.line);};
E('review').onclick=async e=>{
 const nextBtn=e.target.closest('[data-dash-explain-next]');if(nextBtn){openNextExplanation();return;}
 const aiCopy=e.target.closest('[data-ai-copy]');if(aiCopy){const ok=await copyOut(aiSummaryText(state.record));msg(ok?'AI findings copied':'Copy failed',!ok);return;}
 const aiQ=e.target.closest('[data-ai-query]');if(aiQ){openSupplierQuery(state.record);return;}
 const rowBtn=e.target.closest('[data-dash-line]');if(rowBtn){state.selectedFee=rowBtn.dataset.dashLine;showSide(state.selectedFee);return;}
 const donut=e.target.closest('[data-dash-cycle]');if(donut){const d=dashboardData(state.record);const values=['all','variance','unmatched','evidence','matched','approved'];const available=values.filter(k=>k==='all'||d.rows.some(r=>r.className===k));const next=(available.indexOf(state.dashboardFilter)+1)%available.length;state.dashboardFilter=available[next];render();return;}
 const filterBtn=e.target.closest('[data-dash-filter]');if(filterBtn){const kind=filterBtn.dataset.dashFilter;state.dashboardFilter=state.dashboardFilter===kind?'all':kind;render();return;}
 const allBtn=e.target.closest('[data-dash-all]');if(allBtn){state.showAllFees=!state.showAllFees;render();if(state.showAllFees)E('bmDetailEditor')?.scrollIntoView({block:'start',behavior:'smooth'});return;}

 const transition=e.target.closest('button[data-action]');
 if(transition&&['user-complete','manager-submit','return-user','return-manager','coo-finalize'].includes(transition.dataset.action)){
   const act=transition.dataset.action.replaceAll('-','_');
   let reason='';
   if(act.startsWith('return_')){reason=prompt('Why are you returning this invoice? Explain what must be corrected.')||'';if(!reason)return;}
   if(act==='coo_finalize'&&!confirm('Finalize this invoice review? All fee decisions must be approved. Review the Journey details after approval to post ACTUAL fees.'))return;
   return busy(transition,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/workflow`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:act,reason})});state.record=d.record;render();loadRecords().catch(()=>{});msg('Workflow updated: '+(STAGE_NAMES[stageOf()]||stageOf())+'. Journey unchanged. '+((window.BMNotifySent&&BMNotifySent.text(d.notified))||''));window.BMNotifySent&&BMNotifySent(d.notified);});
 }
 const stage=e.target.closest('[data-stage-next]');if(stage){wizard(stage.dataset.stageNext);return;}const jump=e.target.closest('button[data-review-jump]');if(jump){const cards=[...E('review').querySelectorAll('[data-line]')];const target=jump.dataset.reviewJump==='flagged'?(cards.find(c=>c.querySelector('.pill.warn'))||cards[0]):cards[0];if(target){state.showAllFees=true;E('bmDetailEditor').hidden=false;target.querySelector('details').open=true;target.scrollIntoView({behavior:'smooth',block:'start'});}return;}const button=e.target.closest('button[data-action]');if(!button)return;const card=button.closest('[data-line]'),lineId=card?.dataset.line;const action=button.dataset.action;
if(action==='quick-explain'){
 const area=card.querySelector('.bm-quick-explain');
 const reason=area?.querySelector('.bm-quick-reason')?.value?.trim()||'';
 const pending=!!area?.querySelector('.bm-quick-pending')?.checked;
 const feedback=area?.querySelector('.bm-inline-feedback');
 if(reason.length<10){if(feedback)feedback.textContent='Explain the issue or what information is pending (at least 10 characters).';return;}
 return busy(button,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}/explain`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason,evidencePending:pending})});state.record=d.record;render();msg('Explanation saved for Manager review. No Journey changes.');});
}
if(action==='view-evidence'){showSide(lineId);return;}
if(action==='confirm-clean'){if(!confirm('Confirm all eligible matching fees against the original invoice? Only clean matched fees will be approved. Differences stay pending. Nothing goes to Journey.'))return;return busy(button,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/confirm-clean`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});state.record=d.record;render();loadRecords().catch(()=>{});msg(`${d.confirmed} matching fee(s) confirmed; ${(d.skipped||[]).length} require individual review. Journey unchanged.`);});}
if(action==='rematch'){return busy(button,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/rematch`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});state.record=d.record;render();msg(`${d.matched} fee(s) newly matched; ${d.rechecked||0} existing matches rechecked. Only price or service exceptions need explanation. Journey unchanged.`);});}
if(action==='expand'){const details=card.querySelector('.fee-detail');details.open=!details.open;return;}
if(action==='reopen'){
 const reason=prompt('Why should this approved fee be reopened? The existing confirmation will remain in the audit log.');
 if(reason===null)return;
 if(reason.trim().length<10)return msg('Provide a specific reopening reason (at least 10 characters)',true);
 return busy(button,async()=>{
  const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reopenReconciliation:true,reason:reason.trim()})});
  state.record=d.record;render();loadRecords().catch(()=>{});msg('Approval reopened with an audit event. Quotation tick cleared; no Journey changes.');
 });
}
if(action==='flag'){
  const fee=state.record.lines.find(x=>x.id===lineId);
  const field=card.querySelector('textarea[name="reason"]');
  const feedback=card.querySelector('.bm-inline-feedback');
  // Flag is a REQUEST for an explanation. It must not require the COO to invent
  // a supplier answer before sending that request. Preserve an entered reason,
  // otherwise record the observed issue and a neutral question for the supplier.
  const quote=state.record.quoteFeeOptions?.find(x=>x.id===fee.quoteRowId);
  const diff=quote?.total!=null && fee.netRM!=null ? Number(fee.netRM)-Number(quote.total):null;
  const fact=diff!==null && Number.isFinite(diff) && Math.abs(diff)>.02
   ? `Invoice ${fee.description}: RM ${Number(fee.netRM).toFixed(2)} vs quotation RM ${Number(quote.total).toFixed(2)}. Request supplier explanation for RM ${diff.toFixed(2)} difference.`
   : `Request explanation and evidence for invoice fee ${fee.description}${quote?' against quoted '+quote.description:' not matched to a quotation fee'}. Confirm the service and billing basis.`;
  const reason=field?.value?.trim()||fact;
  if(feedback){feedback.textContent='Submitting review request…';feedback.classList.remove('bm-feedback-error');}
  return busy(button,async()=>{try{const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}/flag`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason})});state.record=d.record;render();const refreshed=document.querySelector(`[data-line="${lineId}"]`);const msgEl=refreshed?.querySelector('.bm-inline-feedback');if(msgEl)msgEl.textContent='✓ Explanation requested. This fee remains on hold; not posted to Journey.';msg('Explanation requested; no Journey posting.');}catch(err){if(feedback){feedback.textContent='Could not flag fee: '+err.message;feedback.classList.add('bm-feedback-error');}throw err;}});
}
if(action==='upload'){
  const f=card.querySelector('input[name="supportFile"]')?.files[0];
  if(!f) return msg('Choose a DO / Gate Pass / Trip Record file first',true);
  if(f.size>8*1024*1024) return msg('Supporting evidence must be under 8 MB',true);
  await busy(button,async()=>{
    const contentBase64=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=()=>reject(Error('Unable to read evidence'));reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.readAsDataURL(f)});
    const payload={docType:card.querySelector('select[name="supportType"]').value,filename:f.name,contentBase64};
    const response=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}/support`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    state.record=response.record;render();msg('Evidence uploaded to shared database. Reviewer must inspect it before confirmation.');
  });return;
}
if(action==='history'){
 const area=card.querySelector('.hist');area.classList.toggle('hidden');
 if(area.classList.contains('hidden'))return;
 const line=state.record.lines.find(r=>r.id===lineId);
 const current=state.record.quoteFeeOptions?.find(q=>q.id===line.quoteRowId);
 const ownEvents=(state.record.events||[]).filter(v=>v.lineId===line.id).slice(-12).reverse();
 const quoteAmt=current?.total==null?'Not matched':'RM '+Number(current.total).toFixed(2);
 const invoiceAmt=line.netRM==null?'Missing':'RM '+Number(line.netRM).toFixed(2);
 const delta=current?.total!=null && line.netRM!=null?'RM '+(Number(line.netRM)-Number(current.total)).toFixed(2):'Not comparable';
 // Show useful history instantly, even if the historical ledger is slow/offline.
 area.innerHTML=`<div class="bm-history-heading"><strong>Current fee history</strong><button type="button" class="ghost" data-action="history-close">Close</button></div><div class="history-row"><span>Quotation · ${esc(current?.description||'Unmatched')}</span><b>${esc(quoteAmt)}</b></div><div class="history-row"><span>Invoice · ${esc(line.description)}</span><b>${esc(invoiceAmt)}</b></div><div class="history-row"><span>Difference</span><b>${esc(delta)}</b></div><h4>Review activity</h4>${ownEvents.map(v=>`<div class="history-row"><span>${esc(v.action||'Updated')} · ${esc(v.at||'')} · ${esc(v.by||'')}</span></div>`).join('')||'<p class="notes">No previous action recorded for this fee.</p>'}<div class="bm-history-remote"><span class="notes">Loading certified historical prices separately…</span></div>`;
 const remote=area.querySelector('.bm-history-remote');
 const query=new URLSearchParams({fee:line.description,origin:line.origin||'',destination:line.dest||'',supplier:state.record.supplier||'',uom:line.uom||'',tonnage:line.tonnage||'',lengthFt:line.lengthFt||'',container:line.container||''});
 const renderHistory=(d)=>{
   const series=(d.comparable||[]).filter(x=>Number.isFinite(Number(x.unitRate))&&Number(x.unitRate)>0).sort((a,b)=>String(a.date).localeCompare(String(b.date)));
   const rows=series.slice(-12).map(x=>`<div class="history-row"><span>${esc(x.date)} · ${esc(x.invoice)}</span><b>RM ${Number(x.unitRate).toFixed(2)} / ${esc(x.uom)}</b></div>`).join('');
   remote.innerHTML=`<h4>Certified historical prices (${series.length})</h4><p class="notes">${esc(d.note||'')}</p>${rows||'<p class="notes">No certified like-for-like rates yet. Do not use unrelated charges as evidence.</p>'}<p class="notes">${(d.review||[]).length} other reference-only record(s). Not price-equivalent.</p><button type="button" class="ghost" data-action="history-deep">Search extended Excel history</button><span class="bm-history-deep"></span>`;
 };
 // History should never lock the UI or spin forever.
 const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),6500);
 try{const response=await fetch('/api/quotation-history?'+query,{credentials:'same-origin',cache:'no-store',signal:controller.signal});const d=await response.json();if(!response.ok)throw Error(d.error||'History unavailable');if(area.classList.contains('hidden'))return;renderHistory(d);}
 catch(err){remote.innerHTML='<p class="notes">Historical rate search is temporarily unavailable. Current quotation, invoice and review activity above remain available.</p><button type="button" class="ghost" data-action="history-retry">Retry history search</button>';}
 finally{clearTimeout(timeout);}
 return;
}
if(action==='history-close'){card.querySelector('.hist').classList.add('hidden');return;}
if(action==='history-retry'){card.querySelector('.hist').classList.add('hidden');card.querySelector('[data-action="history"]').click();return;}
if(action==='history-deep'){
 const area=card.querySelector('.hist'),target=area.querySelector('.bm-history-deep');
 if(!target)return;target.textContent=' Searching Excel sources…';button.disabled=true;
 try{const line=state.record.lines.find(x=>x.id===lineId);const q=new URLSearchParams({fee:line.description,origin:line.origin||'',destination:line.dest||'',supplier:state.record.supplier||'',uom:line.uom||'',tonnage:line.tonnage||'',lengthFt:line.lengthFt||'',container:line.container||'',deep:'1'});const c=new AbortController();const timer=setTimeout(()=>c.abort(),14000);let response;try{response=await fetch('/api/quotation-history?'+q,{credentials:'same-origin',signal:c.signal});}finally{clearTimeout(timer)}const d=await response.json();if(!response.ok)throw Error(d.error||'Extended history unavailable');target.textContent=` Found ${(d.comparable||[]).length} certified and ${(d.review||[]).length} reference-only historical rate(s).`;}
 catch(err){target.textContent=' Extended history unavailable. You can continue reviewing this fee.';}finally{button.disabled=false;}return;
}
const fields={};card.querySelectorAll('input[name],select[name],textarea[name]').forEach(el=>{if(el.name==='supportType'||el.name==='supportFile')return;fields[el.name]=el.type==='checkbox'?el.checked:el.value;});
fields.quoteRowId=fields.quoteRowId||'';if(action==='confirm'&&!confirm('Approve this fee after checking the original invoice, quotation and explanation?\n\nThis verifies the fee for review purposes, with variance flags kept if needed.\n\nNOTHING will be posted to Journey / ACTUAL.'))return;
await busy(button,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(action==='confirm'?{confirmReconciliation:true,acknowledge:true}:{...fields,confirm:false})});state.record=d.record;render();loadRecords().catch(()=>{});msg(action==='confirm'?'Fee approved for review. Quotation marked; Journey untouched.':'Review saved. Continue to Manager / COO Review when ready.');});};
// ═════════════════════ V132A · Overview · Workflow · Price history ═════════════════════
const VX_STAGE={USER_REVIEW:{label:'User review',tone:'sky',node:'user'},RETURNED_USER:{label:'Returned to User',tone:'rose',node:'user'},
 MANAGER_REVIEW:{label:'Manager check',tone:'violet',node:'manager'},RETURNED_MANAGER:{label:'Returned to Manager',tone:'rose',node:'manager'},
 COO_REVIEW:{label:'Manager approval',tone:'amber',node:'coo'},COO_APPROVED:{label:'Approved',tone:'green',node:'done'}};
const VX_ROLE_NAME={user:'User',manager:'Manager',coo:'COO',admin:'Administrator'};
const VX_REASON_LABEL={RATE_REVISED:'Supplier rate revised',EXTRA_QUANTITY:'Extra quantity / trips',EQUIPMENT_CHANGED:'Different lorry / equipment',ADDITIONAL_SERVICE:'Extra service not quoted',WAITING_DETENTION:'Waiting / detention',TAX_INCLUDED:'SST / tax in amount',OCR_ERROR:'OCR / data error',AWAITING_SUPPLIER:'Waiting for supplier',OTHER:'Other'};
const VX_FAMILY_LABEL={TRANSPORT:'Transport / lorry',BILL_OF_LADING:'Bill of Lading (B/L)',TERMINAL_HANDLING:'Terminal handling (THC)',OCEAN_FREIGHT:'Ocean freight',DOCUMENTATION:'Documentation',FORWARDING:'Forwarding',STORAGE:'Storage / warehouse',WAITING:'Waiting / standby',DETENTION:'Detention / demurrage',CUSTOMS_DECLARATION:'Customs declaration (K1/K2)',VGM:'VGM',FUMIGATION:'Fumigation',INSURANCE:'Insurance',CRANE:'Crane / lifting',EFC:'EFC',LSF:'LSF (low sulphur)',OOG:'Out of gauge (OOG)',SEAL:'Seal fee',DEPOT_GATE:'Depot gate',EDI:'EDI',FAF:'FAF (fuel)',SURVEY:'Survey',OTHER:'Other fees'};
const vxFamily=f=>VX_FAMILY_LABEL[f]||(String(f||'').length<=4?String(f||'Other').toUpperCase():String(f).replaceAll('_',' ').toLowerCase().replace(/^./,c=>c.toUpperCase()));
const vxStageChip=stage=>{const s=VX_STAGE[stage]||{label:String(stage||'').replaceAll('_',' '),tone:'sky'};return `<span class="vx-chip vx-${s.tone}">${esc(s.label)}</span>`;};
const vxAge=d=>d===null||d===undefined?'—':d<1/24?'just now':d<1?Math.max(1,Math.round(d*24))+' h':(d<10?d.toFixed(1):Math.round(d))+' d';
const vxAgeTone=d=>d===null||d===undefined?'':d>=5?'vx-age-bad':d>=2?'vx-age-warn':'vx-age-ok';
const vxWhen=iso=>{const t=Date.parse(iso||'');if(!Number.isFinite(t))return '';const dt=new Date(t);return dt.toLocaleDateString('en-GB',{day:'2-digit',month:'short'})+' '+dt.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});};
const vxInitials=name=>String(name||'?').trim().split(/\s+/).map(x=>x[0]).join('').slice(0,2).toUpperCase()||'?';
function vxCanDelete(m){if(m.journeyPosted)return false;const r=state.role||state.overview?.role;if(r==='admin')return true;if(m.stage==='COO_APPROVED')return false;if(r==='coo'||r==='manager')return true;return r==='user'&&['USER_REVIEW','RETURNED_USER'].includes(m.stage);}
const VX_ICON={trash:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>',lock:'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>',
 unlock:'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.5-2"/></svg>',
 arrow:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'};

// ── SVG / HTML chart kit (no external libraries; theme via CSS variables) ──
function vxBarList(items,{format=v=>vxRM(v,0),empty='No data yet',max}={}){
 if(!items.length)return `<p class="vx-chart-empty">${esc(empty)}</p>`;
 const top=max||Math.max(1,...items.map(x=>x.total??x.value??0));
 return `<div class="vx-barlist">${items.map(x=>{const parts=x.parts||[{value:x.value,tone:x.tone||'amber'}];return `<button type="button" class="vx-barrow" ${x.attr||''} title="${esc(x.title||x.label)}"><span class="vx-barlabel">${esc(x.label)}${x.sub?`<small>${esc(x.sub)}</small>`:''}</span><span class="vx-bartrack">${parts.map(p=>`<i class="vx-seg vx-${p.tone}" style="width:${p.value>0?Math.max(1.2,p.value/top*100).toFixed(2):0}%"></i>`).join('')}</span><b>${format(x.total??x.value)}</b></button>`;}).join('')}</div>`;
}
function vxDonut(segs,{center='',sub='',empty='No data yet'}={}){
 const total=segs.reduce((n,s)=>n+s.value,0);
 if(!total)return `<p class="vx-chart-empty">${esc(empty)}</p>`;
 const R=46,C=2*Math.PI*R;let offset=0;
 const arcs=segs.filter(s=>s.value>0).map(s=>{const len=s.value/total*C;const a=`<circle r="${R}" cx="60" cy="60" class="vx-arc vx-${s.tone}" stroke-dasharray="${len.toFixed(2)} ${(C-len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}"><title>${esc(s.label)} · ${s.value}</title></circle>`;offset+=len;return a;}).join('');
 return `<div class="vx-donut"><svg viewBox="0 0 120 120" role="img" aria-label="${esc(sub)}"><circle r="${R}" cx="60" cy="60" class="vx-arc-bg"/>${arcs}<text x="60" y="58" class="vx-donut-num">${esc(center)}</text><text x="60" y="74" class="vx-donut-sub">${esc(sub)}</text></svg><ul class="vx-legend">${segs.filter(s=>s.value>0).map(s=>`<li><i class="vx-dot vx-${s.tone}"></i><span>${esc(s.label)}</span><b>${s.value}</b></li>`).join('')}</ul></div>`;
}
function vxMonthChart(months){
 const data=months.filter(m=>m.month&&m.month!=='Undated').slice(-12);
 if(!data.length)return '<p class="vx-chart-empty">No reviewed invoices yet</p>';
 const W=660,H=240,L=54,R=52,T=18,B=34,pw=W-L-R,ph=H-T-B;
 const maxV=Math.max(1,...data.map(m=>m.invoiceNet))*1.15;
 const drift=data.map(m=>m.comparableQuote>0?m.overRM/m.comparableQuote*100:0);
 const maxP=Math.max(5,...drift)*1.25;
 const bw=Math.min(44,pw/data.length*.52),x=i=>L+pw*(i+.5)/data.length,y=v=>T+ph-v/maxV*ph,yp=p=>T+ph-p/maxP*ph;
 const grid=[0,.25,.5,.75,1].map(t=>`<line x1="${L}" x2="${W-R}" y1="${y(t*maxV).toFixed(1)}" y2="${y(t*maxV).toFixed(1)}" class="vx-grid"/><text x="${L-8}" y="${(y(t*maxV)+4).toFixed(1)}" class="vx-axis" text-anchor="end">${vxCompact(t*maxV)}</text><text x="${W-R+8}" y="${(yp(t*maxP)+4).toFixed(1)}" class="vx-axis vx-axis-amber">${(t*maxP).toFixed(0)}%</text>`).join('');
 const bars=data.map((m,i)=>`<g><rect x="${(x(i)-bw/2).toFixed(1)}" y="${y(m.invoiceNet).toFixed(1)}" width="${bw.toFixed(1)}" height="${(T+ph-y(m.invoiceNet)).toFixed(1)}" rx="5" class="vx-col"/><title>${esc(m.month)} · ${m.reviews} invoice(s) · ${vxRM(m.invoiceNet,0)} invoiced · ${vxRM(m.overRM,0)} over quotation</title><text x="${x(i).toFixed(1)}" y="${H-12}" class="vx-axis" text-anchor="middle">${esc(new Date(m.month+'-01T00:00:00').toLocaleDateString('en-GB',{month:'short',year:'2-digit'}))}</text></g>`).join('');
 const path=data.map((m,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+yp(drift[i]).toFixed(1)).join(' ');
 const dots=data.map((m,i)=>`<circle cx="${x(i).toFixed(1)}" cy="${yp(drift[i]).toFixed(1)}" r="4.5" class="vx-line-dot"><title>${esc(m.month)} · price drift ${drift[i].toFixed(1)}% over comparable quotes</title></circle>`).join('');
 return `<svg class="vx-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Invoice value per month and price drift">${grid}${bars}${data.length>1?`<path d="${path}" class="vx-line"/>`:''}${dots}</svg><div class="vx-legend-row"><span><i class="vx-dot vx-teal"></i>Invoice value reviewed (RM)</span><span><i class="vx-dot vx-amber"></i>Price drift · over quotation %</span></div>`;
}
const vxNotReviewed=m=>m&&m.stage==='COO_APPROVED'&&!(window.BMReview?BMReview.list(m).length:(m.cooReviewedAt||m.cooReviewed));
function vxPipeline(d){
 const s=d.byStage||{},c=k=>s[k]?.count||0,w=k=>s[k]?.avgWaitingDays;
 const nodes=[
  {key:'user',stages:['USER_REVIEW','RETURNED_USER'],title:'1 · Prepared by',sub:'Explain differences',count:c('USER_REVIEW')+c('RETURNED_USER'),wait:w('USER_REVIEW'),ret:c('RETURNED_USER')},
  {key:'coo',stages:['COO_REVIEW','MANAGER_REVIEW','RETURNED_MANAGER'],title:'2 · Manager approval',sub:'Decide fees · approve',count:c('COO_REVIEW')+c('MANAGER_REVIEW')+c('RETURNED_MANAGER'),wait:w('COO_REVIEW'),ret:c('RETURNED_MANAGER')},
  {key:'done',stages:['COO_APPROVED'],title:'Approved',sub:'COO reviews it',count:c('COO_APPROVED'),wait:null,ret:0},
  // 1C53: approved but nobody reviewed it yet — one click lists them
  {key:'toreview',stages:['COO_APPROVED'],title:'Waiting for COO review',sub:'Approved · not reviewed',count:(d.records||[]).filter(vxNotReviewed).length,wait:null,ret:0}];
 const mine={user:'user',manager:'coo',admin:'',coo:'done'}[d.role];
 const active=state.ov?.stage||'';
 return `<div class="vx-pipeline">${nodes.map((n,i)=>`<button type="button" class="vx-node vx-node-${n.key} ${mine===n.key?'vx-mine':''} ${active===n.key?'vx-active':''}" data-ov-stage="${n.key}" aria-pressed="${active===n.key}"><span class="vx-node-step">${i+1}</span><span class="vx-node-title">${n.title}</span><strong>${n.count}</strong><small>${n.sub}</small><span class="vx-node-meta">${n.wait!=null&&n.count?'avg wait '+vxAge(n.wait):n.key==='done'?'finalized':'&nbsp;'}${n.ret?` · <em>${n.ret} returned</em>`:''}</span>${mine===n.key?'<span class="vx-you">You</span>':''}</button>${i<nodes.length-1?`<span class="vx-node-link" aria-hidden="true">${VX_ICON.arrow}</span>`:''}`).join('')}</div>`;
}

// ── Overview screen ──
state.ov={stage:'',q:'',sort:'waiting',dir:-1};
async function loadOverview(){
 const box=E('overviewView');if(!box)return;
 if(!state.overview)box.innerHTML='<div class="vx-loading">Loading overview…</div>';
 try{state.overview=await api('/api/invoice-verification/overview');renderOverview();updateQueueBadge();}
 catch(e){box.innerHTML=`<div class="vx-empty"><b>Overview unavailable</b><span>${esc(e.message)}</span></div>`;}
}
function updateQueueBadge(){
 const n=state.overview?.totals?.awaitingMe||0,badge=E('vxQueueBadge');
 if(badge){badge.hidden=!n;badge.textContent=String(n);}
 try{if(window.parent!==window)window.parent.postMessage({type:'BM_VERIFICATION_QUEUE',count:n,role:state.overview?.role||''},window.location.origin);}catch(e){}
}
function vxQueueCard(m){
 return `<article class="vx-qcard"><div class="vx-qcard-top">${vxStageChip(m.stage)}${window.BMReview?BMReview.badge(m,{pending:m.stage==='COO_APPROVED'}):''}<span class="vx-age ${vxAgeTone(m.waitingDays)}" title="Time in this stage">${vxAge(m.waitingDays)}</span></div><h4>${esc(m.quotationNumber||'—')} · ${esc(m.invoiceRef||'Invoice')}</h4><p>${esc(m.supplier||'Supplier')}${m.project?' · '+esc(m.project):''}</p><div class="vx-qcard-nums"><span><small>Invoice</small><b>${vxRM(m.invoiceNet,0)}</b></span><span><small>Over quote</small><b class="${m.overRM>0?'vx-t-amber':''}">${m.overRM>0?'+'+vxRM(m.overRM,0):'—'}</b></span><span><small>Not quoted</small><b class="${m.unmatchedRM>0?'vx-t-rose':''}">${m.unmatchedRM>0?vxRM(m.unmatchedRM,0):'—'}</b></span></div>${m.stage.startsWith('RETURNED')&&m.lastAction?.reason?`<p class="vx-qcard-return"><b>Returned:</b> ${esc(m.lastAction.reason)}</p>`:''}<div class="vx-qcard-foot"><span>${m.unexplainedCount?`<i class="vx-dot vx-rose"></i>${m.unexplainedCount} reason(s) missing`:m.tripProofOpen?`<i class="vx-dot vx-violet"></i>${m.tripProofOpen} trip proof open`:`<i class="vx-dot vx-green"></i>Ready to act`}</span><span class="vx-qcard-actions">${vxCanDelete(m)?`<button type="button" class="vx-btn vx-btn-ghost vx-del" data-ov-del="${esc(m.id)}" title="Delete this review">${VX_ICON.trash}</button>`:''}<button type="button" class="vx-btn vx-btn-primary" data-ov-open="${esc(m.id)}">Open ${VX_ICON.arrow}</button></span></div></article>`;
}
function overviewHtml(d){
 const t=d.totals||{},role=d.role||state.role;
 const hour=new Date().getHours(),greet=hour<12?'Good morning':hour<18?'Good afternoon':'Good evening';
 const queueTitle={user:'Invoices waiting for your explanation',manager:'Waiting for your manager check',coo:'Waiting for your decision',admin:'All open reviews'}[role]||'Your queue';
 const myAges=(d.queue||[]).map(q=>q&&q.waitingDays).filter(v=>typeof v==='number'&&isFinite(v)),myOldest=myAges.length?Math.max(...myAges):null;   // 1C49: the oldest of the invoices waiting for this person ('—' when not known → left out)
 const summary=t.awaitingMe?`You have <b>${t.awaitingMe}</b> invoice${t.awaitingMe>1?'s':''} waiting${myOldest!=null?`, oldest ${vxAge(myOldest)}`:''}.`:'Nothing is waiting for you right now.';
 const kpi=(label,value,note,tone='',attr='')=>`<button type="button" class="vx-kpi ${tone}" ${attr}><small>${label}</small><strong>${value}</strong><span>${note}</span></button>`;
 const sup=(d.bySupplier||[]).slice(0,7).map(s=>({label:s.supplier,sub:`${s.reviews} invoice${s.reviews>1?'s':''} · ${vxRM(s.invoiceNet,0)}`,total:s.overRM+s.unmatchedRM,parts:[{value:s.overRM,tone:'amber'},{value:s.unmatchedRM,tone:'rose'}],title:`${s.supplier}: ${vxRM(s.overRM)} over quotation, ${vxRM(s.unmatchedRM)} not quoted`,attr:`data-ov-search="${esc(s.supplier)}"`}));
 const fam=(d.byFamily||[]).slice(0,7).map(f=>({label:vxFamily(f.family),sub:`${f.count} fee${f.count>1?'s':''} above quote`,value:f.overRM,tone:'amber'}));
 const reasonTones=['amber','violet','sky','rose','teal','green','muted','amber','violet'];
 const reasons=Object.entries(d.reasons||{}).sort((a,b)=>b[1]-a[1]).map(([k,v],i)=>({label:VX_REASON_LABEL[k]||k,value:v,tone:reasonTones[i%reasonTones.length]}));
 const reasonTotal=reasons.reduce((n,r)=>n+r.value,0);
 const list=overviewRows(d);
 const sortMark=k=>state.ov.sort===k?(state.ov.dir<0?' ↓':' ↑'):'';
 return `<div class="vx-hero"><div><span class="vx-eyebrow">${esc(VX_ROLE_NAME[role]||'Workspace')} workspace</span><h2>${greet}${d.user?', '+esc(d.user.split(' ')[0]):''}</h2><p>${summary}</p></div><div class="vx-hero-actions">${d.queue?.length?`<button type="button" class="vx-btn vx-btn-primary vx-btn-lg" data-ov-open="${esc(d.queue[0].id)}">Open my next task ${VX_ICON.arrow}</button>`:''}<button type="button" class="vx-btn ${d.queue?.length?'':'vx-btn-primary vx-btn-lg'}" data-vx-go="details">+ Scan new invoice</button><button type="button" class="vx-btn" data-vx-go="history">Price history</button></div></div>
 <div class="vx-kpis">${kpi('Waiting for you',t.awaitingMe||0,role==='admin'?'open reviews across all stages':'in your '+(VX_ROLE_NAME[role]||'')+' queue','vx-kpi-accent','data-ov-scroll="queue"')}${kpi('Open reviews',t.open||0,`${t.returned||0} returned for rework`,'','data-ov-stage-all="open"')}${kpi('Approved by COO',t.approved||0,t.avgCycleDays!=null?`avg ${vxAge(t.avgCycleDays)} scan → approval`:'no approvals yet','vx-kpi-green','data-ov-stage="done"')}${kpi('Invoice value reviewed',vxRM(t.invoiceNet,0),`${t.reviews||0} invoices · NET excl. SST`)}${kpi('Above quotation',vxRM(t.overRM,0),t.underRM?`${vxRM(t.underRM,0)} below quotation`:'on comparable fees','vx-kpi-amber')}${kpi('Not in quotation',vxRM(t.unmatchedRM,0),'charges without a quoted line','vx-kpi-rose')}</div>
 <section class="vx-card vx-flow-card"><header><div><h3>Approval workflow</h3><p>1 · Prepared by: the User explains differences → 2 · Approved by: the Manager decides every fee and approves (finalizes) → the COO marks it as reviewed.</p></div>${state.ov.stage?'<button type="button" class="vx-btn vx-btn-ghost" data-ov-stage="">Clear filter</button>':''}</header>${vxPipeline(d)}</section>
 <section class="vx-card" id="vxQueue"><header><div><h3>${esc(queueTitle)}</h3><p>${role==='user'?'Explain every difference, attach trip proof, then submit to your Manager.':role==='manager'?'Check the User\'s reasons and evidence. Send to COO, or return with a clear instruction.':role==='coo'?'Approve each fee after checking the evidence, then finalize. Return to Manager if something is unclear.':'Every review that is not yet approved.'}</p></div><span class="vx-count">${d.queue?.length||0}</span></header>${d.queue?.length?`<div class="vx-queue">${d.queue.slice(0,9).map(vxQueueCard).join('')}</div>`:'<div class="vx-empty vx-empty-ok"><b>All clear</b><span>No invoice is waiting for your role. New work appears here automatically.</span></div>'}</section>
 <div class="vx-grid2"><section class="vx-card"><header><div><h3>Who charges above the quotation</h3><p>Amber: above quoted price · Rose: charges not in the quotation. Click a supplier to list its invoices.</p></div></header>${vxBarList(sup,{empty:'No differences recorded yet'})}</section>
 <section class="vx-card"><header><div><h3>Monthly invoice value & price drift</h3><p>Columns: invoice NET reviewed per month · Line: % above comparable quotes</p></div></header>${vxMonthChart(d.byMonth||[])}</section>
 <section class="vx-card"><header><div><h3>Which fees cost more than quoted</h3><p>Extra RM above the quotation, by fee type</p></div></header>${vxBarList(fam,{empty:'No fee was above its quotation'})}</section>
 <section class="vx-card"><header><div><h3>Why invoices differ</h3><p>Reasons recorded by Users (keys 1–9 in the review)</p></div></header>${vxDonut(reasons,{center:String(reasonTotal),sub:'reasons',empty:'No reasons recorded yet'})}</section></div>
 <section class="vx-card vx-table-card"><header><div><h3>All invoice reviews</h3><p>${list.length} shown${state.ov.stage?' · filtered by stage':''}${state.ov.q?` · matching “${esc(state.ov.q)}”`:''}</p></div><input type="search" class="vx-search" id="vxOvSearch" placeholder="Search Q-number, invoice, supplier, project…" value="${esc(state.ov.q)}" aria-label="Search reviews"></header>
 <div class="vx-table-wrap"><table class="vx-table"><thead><tr><th><button type="button" data-ov-sort="quotationNumber">Quotation · invoice${sortMark('quotationNumber')}</button></th><th><button type="button" data-ov-sort="supplier">Supplier${sortMark('supplier')}</button></th><th><button type="button" data-ov-sort="stage">Stage${sortMark('stage')}</button></th><th>Progress</th><th class="num"><button type="button" data-ov-sort="invoiceNet">Invoice NET${sortMark('invoiceNet')}</button></th><th class="num"><button type="button" data-ov-sort="overRM">Above quote${sortMark('overRM')}</button></th><th class="num"><button type="button" data-ov-sort="unmatchedRM">Not quoted${sortMark('unmatchedRM')}</button></th><th class="num"><button type="button" data-ov-sort="waiting">Waiting${sortMark('waiting')}</button></th><th class="vx-th-del"></th></tr></thead><tbody>${list.map(m=>`<tr data-ov-open="${esc(m.id)}" tabindex="0"><td><b>${esc(m.quotationNumber||'—')}</b><small>${esc(m.invoiceRef||'')}${m.project?' · '+esc(m.project):''}</small></td><td>${esc(m.supplier||'—')}</td><td>${vxStageChip(m.stage)}${window.BMReview?' '+BMReview.badge(m,{pending:m.stage==='COO_APPROVED'}):''}</td><td><span class="vx-progress" title="${m.approvedCount}/${m.lineCount} fees approved"><i style="width:${m.lineCount?(m.approvedCount/m.lineCount*100).toFixed(0):0}%"></i></span><small>${m.approvedCount}/${m.lineCount} approved${m.unexplainedCount?` · ${m.unexplainedCount} reason(s) missing`:''}</small></td><td class="num">${vxRM(m.invoiceNet)}</td><td class="num ${m.overRM>0?'vx-t-amber':''}">${m.overRM>0?'+'+vxRM(m.overRM):'—'}</td><td class="num ${m.unmatchedRM>0?'vx-t-rose':''}">${m.unmatchedRM>0?vxRM(m.unmatchedRM):'—'}</td><td class="num"><span class="vx-age ${vxAgeTone(m.waitingDays)}">${m.stage==='COO_APPROVED'?'done':vxAge(m.waitingDays)}</span></td><td class="vx-td-del">${vxCanDelete(m)?`<button type="button" class="vx-del" data-ov-del="${esc(m.id)}" title="Delete this review">${VX_ICON.trash}</button>`:''}</td></tr>`).join('')||'<tr><td colspan="9" class="vx-td-empty">No review matches. Clear the filter or scan a new invoice.</td></tr>'}</tbody></table></div></section>`;
}
function overviewRows(d){
 const nodeStages={user:['USER_REVIEW','RETURNED_USER'],manager:['MANAGER_REVIEW','RETURNED_MANAGER'],coo:['COO_REVIEW'],done:['COO_APPROVED'],open:['USER_REVIEW','RETURNED_USER','MANAGER_REVIEW','RETURNED_MANAGER','COO_REVIEW']};
 const q=state.ov.q.trim().toLowerCase();
 let list=(d.records||[]).filter(m=>(!state.ov.stage||(state.ov.stage==='toreview'?vxNotReviewed(m):(nodeStages[state.ov.stage]||[]).includes(m.stage)))&&tm([m.quotationNumber,m.invoiceRef,m.supplier,m.project],q));
 const key=state.ov.sort,dir=state.ov.dir;
 const val=m=>key==='waiting'?(m.stage==='COO_APPROVED'?-1:m.waitingDays??0):key==='stage'?['RETURNED_USER','USER_REVIEW','RETURNED_MANAGER','MANAGER_REVIEW','COO_REVIEW','COO_APPROVED'].indexOf(m.stage):m[key];
 list=list.slice().sort((a,b)=>{const x=val(a),y=val(b);return (typeof x==='number'&&typeof y==='number'?x-y:String(x??'').localeCompare(String(y??'')))*dir;});
 return list;
}
function renderOverview(){
 const box=E('overviewView');if(!box||!state.overview)return;
 const focused=document.activeElement?.id==='vxOvSearch',caret=focused?document.activeElement.selectionStart:0;
 box.innerHTML=overviewHtml(state.overview);
 if(focused){const s=E('vxOvSearch');s.focus();s.setSelectionRange(caret,caret);}
}
async function openReview(id){
 try{const d=await api('/api/invoice-verification/'+encodeURIComponent(id));state.postCodes=null;state.journeyDraft=null;state.record=typeof refreshLegacyMatches==='function'?await refreshLegacyMatches(d.record):d.record;state.dashboardFilter='all';state.showAllFees=false;state.wf={};wizard('compare');}
 catch(e){msg(e.message,true);}
}
state.ovDel='';
async function vxDeleteReview(btn){
 const id=btn.dataset.ovDel;
 if(state.ovDel!==id){state.ovDel=id;btn.classList.add('vx-del-armed');btn.innerHTML=VX_ICON.trash+'<span>Delete?</span>';setTimeout(()=>{if(state.ovDel===id){state.ovDel='';if(btn.isConnected){btn.classList.remove('vx-del-armed');btn.innerHTML=VX_ICON.trash;}}},5000);return;}
 state.ovDel='';
 try{const d=await api('/api/invoice-verification/'+encodeURIComponent(id),{method:'DELETE'});if(state.record?.id===id){state.record=null;}msg(`Review ${d.invoiceRef||''} deleted. Journey and the quotation are unchanged.`);loadRecords().catch(()=>{});await loadOverview();}
 catch(e){msg(e.message,true);btn.classList.remove('vx-del-armed');btn.innerHTML=VX_ICON.trash;}
}
E('overviewView').addEventListener('click',e=>{
 const del=e.target.closest('[data-ov-del]');if(del){e.stopPropagation();vxDeleteReview(del);return;}
 const open=e.target.closest('[data-ov-open]');if(open){openReview(open.dataset.ovOpen);return;}
 const go=e.target.closest('[data-vx-go]');if(go){wizard(go.dataset.vxGo);return;}
 const stage=e.target.closest('[data-ov-stage]');if(stage){state.ov.stage=state.ov.stage===stage.dataset.ovStage?'':stage.dataset.ovStage;renderOverview();E('overviewView').querySelector('.vx-table-card')?.scrollIntoView({behavior:'smooth',block:'start'});return;}
 const all=e.target.closest('[data-ov-stage-all]');if(all){state.ov.stage='open';renderOverview();E('overviewView').querySelector('.vx-table-card')?.scrollIntoView({behavior:'smooth',block:'start'});return;}
 const scroll=e.target.closest('[data-ov-scroll]');if(scroll){E('vxQueue')?.scrollIntoView({behavior:'smooth',block:'start'});return;}
 const search=e.target.closest('[data-ov-search]');if(search){state.ov.q=search.dataset.ovSearch;renderOverview();E('overviewView').querySelector('.vx-table-card')?.scrollIntoView({behavior:'smooth',block:'start'});return;}
 const sort=e.target.closest('[data-ov-sort]');if(sort){const k=sort.dataset.ovSort;state.ov.dir=state.ov.sort===k?-state.ov.dir:(k==='quotationNumber'||k==='supplier'?1:-1);state.ov.sort=k;renderOverview();return;}
});
E('overviewView').addEventListener('input',e=>{if(e.target.id==='vxOvSearch'){state.ov.q=e.target.value;renderOverview();}});
E('overviewView').addEventListener('keydown',e=>{const row=e.target.closest?.('tr[data-ov-open]');if(row&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openReview(row.dataset.ovOpen);}});

// ── Workflow card on the Review screen ──
state.wf={};
function vxTripOpen(rec){return (rec.lines||[]).filter(l=>l.status!=='VerifiedQuotation'&&vxTripBlocked(l)).length;}
function vxPrepareProofReturn(){const rec=state.record,blocked=(rec.lines||[]).filter(l=>l.status!=='VerifiedQuotation'&&vxTripBlocked(l));state.wf.reason=('Cannot approve yet — '+blocked.slice(0,5).map(l=>`${l.description}: ${lineBlockers(l)[0]}`).join('; ')+'. Please fix and resubmit.').slice(0,500);closeSide();render();const box=E('vxWfReason');box?.scrollIntoView({behavior:'smooth',block:'center'});box?.focus();msg('Return reason prepared — check it and click “Return to Manager”.');}
function journeyDraftLines(rec,codes){
 return rec.lines.map(line=>{
  const quote=(rec.quoteFeeOptions||[]).find(option=>option.id===line.quoteRowId);
  const arrival=rec.shipmentRouteCandidate?.destination;
  const site=rec.dest;
  const deliverySection=/land to land.*\bsite\b|port to site|destination.*delivery/i.test(quote?.section||'');
  const destinationDelivery=deliverySection&&arrival&&site&&arrival.trim().toLowerCase()!==site.trim().toLowerCase();
  return {
   id:line.id,
   code:destinationDelivery&&!line.classificationVerified&&codes['07A']?'07A':line.code||'',
   origin:destinationDelivery&&!line.routeVerified?arrival:line.origin||'',
   dest:destinationDelivery&&!line.routeVerified?site:line.dest||'',
   uom:line.uom||'',
   container:line.equipmentVerified?line.container||'':'',
   tonnage:line.equipmentVerified?line.tonnage||'':'',
   lengthFt:line.equipmentVerified?line.lengthFt||'':'',
   shipmentWeightKg:line.shipmentMeasurementsVerified?line.shipmentWeightKg??'':'',
   shipmentVolumeM3:line.shipmentMeasurementsVerified?line.shipmentVolumeM3??'':'',
   distanceKm:line.roadKm??'',distanceSource:line.roadKmSource||''
  };
 });
}
/* 1C23: the same road km as Invoice Intelligence — lorry fees (02x / 07x) get the surveyed route km, else a road
   lookup; across the sea the lorry leg runs to / from the port. A typed km always wins. */
const vxRoadFee=code=>/^0[27]/.test(String(code||''));
async function vxFillRoadKm(draft){
 if(!window.BMRoadKm)return;
 for(const d of draft.lines){
  if(!vxRoadFee(d.code)||d._kmTyped||!d.origin||!d.dest)continue;
  const key=d.origin+'>'+d.dest+'>'+String(d.code).slice(0,2);if(d._kmKey===key&&d.distanceKm)continue;d._kmKey=key;
  let km='',src='';
  try{
   const known=window.BMRouteTable&&BMRouteTable.route(d.origin,d.dest);
   if(known&&known.km>0&&known.mode==='road'){km=known.km;src='Google Maps: '+known.label+(known.approx?' — '+known.approx:'');}
   else{
    let r=await BMRoadKm.lookup(d.origin,d.dest),from='';
    if(r&&r.status==='no_road'){const dest=String(d.code).startsWith('07');const port=dest?BMRoadKm.portFor(d.dest):BMRoadKm.portFor(d.origin);
     if(port){const r2=dest?await BMRoadKm.lookup(port,d.dest):await BMRoadKm.lookup(d.origin,port);if(r2&&(r2.status==='ok'||r2.status==='manual')){r=r2;from=port.replace(/, Malaysia$/,'');}}}
    if(r&&(r.status==='ok'||r.status==='manual')){km=Number(r.km);src=(r.status==='manual'||r.confirmed?'Road km typed earlier for this route':'Road route estimate (OpenStreetMap) — check')+(from?' · lorry leg via '+from:'');}
   }
  }catch(_){}
  if(d._kmTyped||d._kmKey!==key||!km)continue;
  d.distanceKm=km;d.distanceSource=src;
  const row=document.querySelector(`#vxJourneyPosting [data-post-line="${CSS.escape(d.id)}"]`);
  if(row){const i=row.querySelector('[name="distanceKm"]'),h=row.querySelector('[name="distanceSource"]'),n=row.querySelector('[data-km-note]');
   if(i&&!i.value)i.value=km;if(h)h.value=src;if(n)n.textContent=src;}
 }
}

function journeyPostingForm(rec){
 const codes=state.postCodes;
 const drafts=state.journeyDraft?.lines||[];
 const input=(name,label,value,attrs='')=>`<label>${label}<input name="${name}" value="${esc(value??'')}" ${attrs}></label>`;
 const rows=rec.lines.map(line=>{
  const draft=drafts.find(row=>row.id===line.id);
  const incomplete=!codes[draft.code]||!draft.origin||!draft.dest||!draft.uom;
  return `<details class="vx-post-fee" data-post-line="${esc(line.id)}" ${incomplete?'open':''}>
   <summary>
    <span class="vx-post-name"><b>${esc(line.description)}</b><small>Invoice page ${Number(line.page)||1}</small></span>
    <span data-post-summary="service">${esc(codes[draft.code]||'Choose service')}</span>
    <span class="vx-post-route" data-post-summary="route">${esc(draft.origin||'Choose origin')} → ${esc(draft.dest||'Choose destination')}</span>
    <span class="vx-post-billing" data-post-summary="billing">${esc(line.quantity)} ${esc(draft.uom)}</span>
    <strong class="vx-post-amount">${vxRM(line.netRM)}</strong>
    <span class="vx-post-edit"><span>Edit</span><span aria-hidden="true">⌄</span></span>
   </summary>
   <div class="vx-post-fields">
    <div class="vx-post-core">
     <label>Journey service<select name="code" required aria-label="Journey service for ${esc(line.description)}">
      <option value="">Choose service</option>${Object.entries(codes).sort().map(([code,name])=>`<option value="${esc(code)}" ${draft.code===code?'selected':''}>${esc(code)} · ${esc(name)}</option>`).join('')}
     </select></label>
     ${input('origin','From',draft.origin,'required minlength="2" maxlength="200"')}
     ${input('dest','To',draft.dest,'required minlength="2" maxlength="200"')}
     ${input('uom','Billing unit',draft.uom,'required maxlength="32"')}
     <label data-km-field ${vxRoadFee(draft.code)?'':'hidden'}>Road km<input name="distanceKm" type="number" min="0.1" max="6000" step="0.1" value="${esc(draft.distanceKm??'')}"><small data-km-note style="display:block;opacity:.75;font-size:11px">${esc(draft.distanceSource||'Lorry fee — the km is worked out from origin → destination')}</small></label>
     <input type="hidden" name="distanceSource" value="${esc(draft.distanceSource||'')}">
    </div>
    <details class="vx-post-optional"><summary>Equipment & shipment measurements</summary><div class="vx-post-extra">
     ${input('container','Container / equipment',draft.container,'maxlength="80"')}
     ${input('tonnage','Rated tonnage',draft.tonnage,'maxlength="80"')}
     ${input('lengthFt','Length FT',draft.lengthFt,'maxlength="80"')}
     ${input('shipmentWeightKg','Shipment weight (kg)',draft.shipmentWeightKg,'type="number" step="any" min=".001" max="1000000000"')}
     ${input('shipmentVolumeM3','Shipment volume (m³)',draft.shipmentVolumeM3,'type="number" step="any" min=".001" max="100000000"')}
    </div></details>
    <a class="vx-post-source" href="/api/pdf-library/document/${Number(rec.pdfDocumentId)}#page=${Number(line.page)||1}" target="_blank" rel="noopener">Open invoice page ↗</a>
   </div>
  </details>`;
 }).join('');
 return `<form id="vxJourneyPosting" class="vx-post-form">
  <p class="vx-post-help">Check the service, route and billing unit. Open a fee to edit its details.</p>
  <div class="vx-post-columns" aria-hidden="true"><span>Fee</span><span>Journey service</span><span>From → To</span><span>Qty / unit</span><span>NET</span><span></span></div>
  <div class="vx-post-list">${rows}</div>
  <div class="vx-post-error" role="alert" hidden></div>
  <div class="vx-post-footer"><p>Confirming adds all ${rec.lines.length} approved fees to Journey.</p>
   <button type="submit" class="vx-btn vx-btn-primary vx-btn-lg">Confirm & add ${rec.lines.length} fees</button></div>
 </form>`;
}

function journeyWorkflowHtml(rec){
 const receipt=rec.journeyPosting;
 const link=`index.html?journeyInvoice=${encodeURIComponent(rec.invoiceRef||'')}`;
 const total=receipt?.netRM??rec.lines.reduce((sum,line)=>sum+Number(line.netRM||0),0);
 const heading=receipt?'Added to Journey':'Ready for Journey';
 const approval=`Approved by ${esc(rec.cooApprovedBy||'COO')}${rec.cooApprovedAt?' · '+esc(vxWhen(rec.cooApprovedAt)):''}`;
 const header=`<div class="vx-post-header"><div class="vx-post-heading"><span class="vx-post-check" aria-hidden="true">✓</span><div><h4>${heading}</h4><p>${approval}</p></div></div>
  <div class="vx-post-total"><strong>${vxRM(total)}</strong><span>${rec.lines.length} fees · NET</span></div></div>`;
 if(receipt)return `<div class="vx-action vx-action-done vx-post-panel">${header}
  <div class="vx-post-result"><p>Added by ${esc(receipt.by)} · ${esc(vxWhen(receipt.at))}</p>
  <a class="vx-btn vx-btn-primary" href="${esc(link)}" target="_blank" rel="noopener">Open in Journey ↗</a></div></div>`;
 if(rec.lines.some(line=>line.postedId))return `<div class="vx-action vx-post-panel"><h4>Journey records available</h4>
  <a class="vx-btn" href="${esc(link)}" target="_blank" rel="noopener">Open in Journey ↗</a></div>`;
 const permitted=state.role==='admin'||(can('manager','coo')&&state.user?.permissions?.journey==='edit'&&state.user?.permissions?.verification==='edit');
 if(!permitted)return `<div class="vx-action vx-action-done vx-post-panel">${header}<p>Manager, COO or Admin can add these approved fees to Journey.</p></div>`;
 const posting=state.postCodes?journeyPostingForm(rec):'<button type="button" class="vx-btn vx-btn-primary vx-btn-lg" data-journey-prepare>Review & add to Journey</button>';
 const correction=canApprove()?`<details class="vx-post-correction"><summary>Return for correction</summary><label class="vx-field">Reason<textarea id="vxWfReason" maxlength="500">${esc(state.wf.reason||'')}</textarea></label>
  <button type="button" class="vx-btn" data-wf="return_manager">Return to User</button></details>`:'';
 return `<div class="vx-action vx-action-done vx-post-panel">${header}${posting}${correction}</div>`;
}

function vxWorkflowHtml(rec){
 const stage=stageOf(),d=dashboardData(rec),history=(rec.workflowHistory||[]).slice();
 const last=a=>[...history].reverse().find(h=>h.action===a);
 const userDone=last('USER_COMPLETE'),mgrDone=last('MANAGER_SUBMIT'),cooDone=last('COO_FINALIZE');
 const order={USER_REVIEW:1,RETURNED_USER:1,MANAGER_REVIEW:2,RETURNED_MANAGER:2,COO_REVIEW:2,COO_APPROVED:3}[stage]||1;
 const node=(i,title,who,when,sub)=>{const st=i<order||stage==='COO_APPROVED'&&i<3?'done':i===order?'now':'todo';return `<li class="vx-step vx-step-${st}"><span class="vx-step-dot">${st==='done'?'✓':i+1}</span><div><b>${title}</b><small>${st==='done'?esc(who||'')+(when?' · '+esc(vxWhen(when)):''):st==='now'?esc(sub):'Waiting'}</small></div></li>`;};
 // 1C52: every review (anyone with the Review right), with name, role and date — everyone sees them here
 const revList=window.BMReview?BMReview.list(rec):(rec.cooReviewedAt?[{by:rec.cooReviewedBy,role:'COO',at:rec.cooReviewedAt}]:[]);
 const reviewed=revList.length?revList.map(r=>`<li class="vx-step vx-step-done"><span class="vx-step-dot">✓</span><div><b>Reviewed — ${esc(r.by||'')}${r.role?' ('+esc(r.role)+')':''}</b><small>${esc(r.at?vxWhen(r.at):'')}${r.note?' · '+esc(r.note):''}</small></div></li>`).join(''):['COO_REVIEW','COO_APPROVED'].includes(stage)?`<li class="vx-step vx-step-now"><span class="vx-step-dot">◷</span><div><b>Review</b><small>Waiting for a reviewer — beside the manager's approval, it does not need the approval first. It counts only when a reviewer presses the button.</small></div></li>`:'';
 const steps=`<ol class="vx-steps">${node(0,'Scanned & amounts confirmed',rec.createdBy,rec.createdAt,'')}${node(1,'1 · Prepared by',userDone?.by||rec.userReviewedBy,userDone?.at||rec.userReviewedAt,stage==='RETURNED_USER'?'Returned for rework':'In progress')}${node(2,'2 · Approved by (Manager)',cooDone?.by||rec.cooApprovedBy,cooDone?.at||rec.cooApprovedAt,'Deciding')}${reviewed}</ol>`;
 const lastEntry=history[history.length-1];
 const returned=stage.startsWith('RETURNED')&&lastEntry?.reason?`<div class="vx-returned"><b>${stage==='RETURNED_USER'?'Returned to User':'Returned to Manager'} by ${esc(lastEntry.by||'')}</b><p>${esc(lastEntry.reason)}</p></div>`:'';
 const total=rec.lines.length,approved=d.approved,unexplained=d.reasonNeeded,trip=(rec.lines||[]).filter(l=>lineBlockers(l).some(b=>!/^(Explain exceptions|Unquoted fee)/.test(b))).length,pending=d.rows.filter(r=>r.pending).length,explained=d.rows.filter(r=>r.reason.length>=10).length;
 const check=(ok,text,warn=false)=>`<li class="${ok?'vx-ok':warn?'vx-warn':'vx-bad'}"><span>${ok?'✓':warn?'!':'×'}</span><div>${text}</div></li>`;
 const mine=(['USER_REVIEW','RETURNED_USER'].includes(stage)&&canPrepare())?'user':(['MANAGER_REVIEW','RETURNED_MANAGER'].includes(stage)&&canApprove())?'manager':(stage==='COO_REVIEW'&&canApprove())?'coo':'';
 let action='';
 if(mine==='user'){
  action=`<div class="vx-action"><h4>Your action · User</h4><ul class="vx-checks">${check(!unexplained,unexplained?`<b>${unexplained}</b> fee difference(s) still need a reason`:'Every difference has a reason')}${check(!trip,trip?`<b>${trip}</b> fee(s) the Manager could not approve yet (trip proof / OCR reason missing) — open them to fix`:'Nothing would block the approval',true)}${check(!pending,pending?`${pending} fee(s) marked “proof pending”`:'No pending evidence',true)}</ul><div class="vx-action-buttons">${unexplained?`<button type="button" class="vx-btn vx-btn-primary" data-dash-explain-next="1">Explain next fee <kbd>E</kbd></button>`:''}<button type="button" class="vx-btn ${unexplained?'':'vx-btn-primary'}" data-wf="user_complete" ${unexplained?'disabled title="Explain every difference first"':''}>Submit to Manager ${VX_ICON.arrow}</button></div></div>`;
 }else if(mine==='manager'){
  action=`<div class="vx-action"><h4>Your action · Manager</h4><ul class="vx-checks">${check(true,`<b>${explained}</b> reason(s) written by the User — open fees to check them`)}${check(!pending,pending?`${pending} fee(s) with proof still pending`:'No pending evidence',true)}${check(!trip,trip?`${trip} fee(s) would block the approval — open them, inspect proof or return to the User`:'Nothing would block the approval',true)}</ul><label class="vx-field">Note for COO (optional)<textarea id="vxWfNote" maxlength="500" placeholder="e.g. Rate revision confirmed with supplier email 12 Nov">${esc(state.wf.note||'')}</textarea></label><label class="vx-field">Reject reason (required to reject)<textarea id="vxWfReason" maxlength="500" placeholder="What must the User correct? e.g. Attach DO for the 3 transport lines">${esc(state.wf.reason||'')}</textarea></label><div class="vx-action-buttons"><button type="button" class="vx-btn vx-btn-primary" data-wf="manager_submit">Send to COO ${VX_ICON.arrow}</button><button type="button" class="vx-btn vx-btn-ghost" data-wf="return_user">↩ Return to User</button></div></div>`;
 }else if(mine==='coo'){
  const left=total-approved;
  action=`<div class="vx-action"><h4>Your decision · Manager (2 · Approved by)</h4><ul class="vx-checks">${check(!left,left?`<b>${approved}/${total}</b> fees approved — open the rest to decide`:`All ${total} fees approved`)}${check(!trip,trip?`${trip} fee(s) still blocked (proof / explanation) — open it to approve with a COO note, or <button type="button" class="vx-linkbtn" data-wf-return-proof="1">return to the User</button>`:'No blocking issue on any fee',true)}${mgrDone?.reason?check(true,'Manager note: '+esc(mgrDone.reason)):''}</ul><label class="vx-field">Return reason (required to return)<textarea id="vxWfReason" maxlength="500" placeholder="Reason if you reject — what must the User correct?">${esc(state.wf.reason||'')}</textarea></label><div class="vx-action-buttons">${left?`<button type="button" class="vx-btn ${state.wf.clean?'vx-btn-warn':''}" data-wf-clean="1" title="Approves only fees whose amount matches the quotation with no open question">${state.wf.clean?'Click again · approve AI-clear fees':'✓ Approve AI-clear fees'}</button>`:''}${left?'<button type="button" class="vx-btn" data-wf-next-approve="1">Open next fee to approve</button>':''}<button type="button" class="vx-btn vx-btn-primary ${state.wf.confirm?'vx-btn-danger':''}" data-wf="coo_finalize" ${left?'disabled title="Approve every fee first"':''}>${state.wf.confirm?'Click again to approve':'✓ Approve · finalize'}</button><button type="button" class="vx-btn vx-btn-ghost" data-wf="return_user" title="Reject: the User gets an e-mail with your reason">✕ Reject · return to User</button></div></div>`;
 }else if(stage==='COO_APPROVED'){
  // 1C36: the COO only marks it as reviewed
  // 1C52: one review is enough — when someone already reviewed it, another reviewer may add his own (optional)
  const cooBox=revCan()&&!revMine(rec)?(revList.length
    ?`<div class="vx-action"><h4>✓ Reviewed</h4><p>${esc(window.BMReview?BMReview.text(rec):'')}. Nothing more is needed — you can add your own review if you looked at it too.</p><div class="vx-action-buttons"><button type="button" class="vx-btn" data-wf="coo_review">✓ Add my review</button></div></div>`
    :`<div class="vx-action"><h4>Review</h4><p>The manager approved this invoice. Look through it, then mark it as reviewed — nothing else changes.</p><div class="vx-action-buttons"><button type="button" class="vx-btn vx-btn-primary" data-wf="coo_review">✓ Mark as reviewed</button></div></div>`):'';
  action=cooBox+journeyWorkflowHtml(rec);
 }else{
  const who={USER_REVIEW:'the User',RETURNED_USER:'the User',MANAGER_REVIEW:'the Manager',RETURNED_MANAGER:'the Manager',COO_REVIEW:'the Manager (approval)'}[stage]||'the next reviewer';
  action=`<div class="vx-action vx-action-wait"><h4>Waiting for ${who}</h4><p>You can read everything and open each fee. Actions unlock when it is your turn.</p></div>`;
  // 1C37: the COO can review it as soon as the user has sent it to the manager
  if(stage==='COO_REVIEW'&&revCan()&&!revMine(rec)&&!revList.length)action=`<div class="vx-action"><h4>Review</h4><p>Sent to the manager for approval. You can look through it now and mark it as reviewed — nothing else changes.</p><div class="vx-action-buttons"><button type="button" class="vx-btn vx-btn-primary" data-wf="coo_review">✓ Mark as reviewed</button></div></div>`+action;
  else if(stage==='COO_REVIEW'&&revList.length)action=`<div class="vx-action"><h4>✓ Reviewed</h4><p>${esc(window.BMReview?BMReview.text(rec):'')}</p></div>`+action;
 }
 const timeline=history.length?`<details class="vx-activity"><summary>Activity · ${history.length} step${history.length>1?'s':''}</summary><ol>${history.slice().reverse().map(h=>`<li><span class="vx-avatar">${esc(vxInitials(h.by))}</span><div><b>${esc(({USER_COMPLETE:'Prepared — sent to the Manager',MANAGER_SUBMIT:'Moved to approval',RETURN_USER:'Manager returned to User',RETURN_MANAGER:'Approval withdrawn — returned to User',COO_FINALIZE:'Approved by the Manager',COO_REVIEW:'Reviewed by the COO'})[h.action]||h.action)}</b><small>${esc(h.by||'')} · ${esc(vxWhen(h.at))}</small>${h.reason?`<p>${esc(h.reason)}</p>`:''}</div></li>`).join('')}<li><span class="vx-avatar">${esc(vxInitials(rec.createdBy))}</span><div><b>Invoice scanned & review created</b><small>${esc(rec.createdBy||'')} · ${esc(vxWhen(rec.createdAt))}</small></div></li></ol></details>`:'';
 return `<section class="vx-flow ${stage==='COO_APPROVED'?'vx-flow-approved':''}" aria-label="Approval workflow"><div class="vx-flow-head"><div><span class="vx-eyebrow">${esc(rec.quotationNumber||'')} · ${esc(rec.supplier||'')}</span><h3>${esc(rec.invoiceRef||'Invoice')} ${vxStageChip(stage)}</h3><p>${esc(rec.project||'')}${rec.invoiceDate?' · invoice date '+esc(rec.invoiceDate):''}</p></div>${vxReviewSeal(rec)}<button type="button" class="vx-btn vx-btn-ghost" data-vx-go="overview">← Overview</button></div>${steps}${returned}<div class="vx-flow-body">${action}${timeline}</div></section>`;
}
async function vxWorkflowAction(act,button){
 const reasonBox=E('vxWfReason'),noteBox=E('vxWfNote');
 state.wf.reason=reasonBox?.value||'';state.wf.note=noteBox?.value||'';
 let reason='';
 if(act.startsWith('return_')){reason=(reasonBox?.value||'').trim();if(reason.length<10){msg('Write a specific return reason (at least 10 characters) so the next person knows what to fix.',true);reasonBox?.focus();reasonBox?.classList.add('vx-invalid');return;}}
 if(act==='manager_submit')reason=(noteBox?.value||'').trim();
 if(act==='coo_finalize'&&!state.wf.confirm){state.wf.confirm=true;render();setTimeout(()=>{if(state.wf.confirm){state.wf.confirm=false;if(state.step==='compare')render();}},6000);return;}
 state.wf.confirm=false;
 return busy(button,async()=>{
  const d=await api(`/api/invoice-verification/${state.record.id}/workflow`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:act,reason})});
  state.record=d.record;state.wf={};state.postCodes=null;state.journeyDraft=null;render();loadRecords().catch(()=>{});state.overview=null;
  msg({user_complete:'Sent to the Manager for approval.',manager_submit:'Moved to approval.',return_user:'Returned to User with your instruction.',return_manager:'Returned to User with your instruction.',coo_finalize:'Invoice approved. Review the Journey details to post ACTUAL fees.',coo_review:'Marked as reviewed — everyone on it can see your review.'}[act]+' '+((window.BMNotifySent&&BMNotifySent.text(d.notified))||''));window.BMNotifySent&&BMNotifySent(d.notified);
  api('/api/invoice-verification/overview').then(o=>{state.overview=o;updateQueueBadge();}).catch(()=>{});
 });
}
function vxNextToApprove(after=''){
 const rec=state.record;if(!rec)return null;
 const blocked=new Set((rec.lines||[]).filter(vxTripBlocked).map(l=>l.id));
 const open=feeNavIds().filter(x=>!x.approved);
 const nav=[...open.filter(x=>!blocked.has(x.id)),...open.filter(x=>blocked.has(x.id))];
 if(!nav.length)return null;
 const i=nav.findIndex(x=>x.id===after);
 return (i>=0?nav[i+1]:null)||nav.find(x=>x.id!==after)||null;
}
async function vxApproveClean(button){
 if(!state.wf.clean){state.wf.clean=true;render();setTimeout(()=>{if(state.wf.clean){state.wf.clean=false;if(state.step==='compare')render();}},6000);return;}
 state.wf.clean=false;
 return busy(button,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/confirm-clean`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});state.record=d.record;render();loadRecords().catch(()=>{});
  const left=state.record.lines.filter(x=>x.status!=='VerifiedQuotation').length;
  msg(`${d.confirmed} AI-clear fee(s) approved. ${left?left+' fee(s) need your individual decision — opening the first one.':'Every fee is approved — Finalize when ready.'} Journey unchanged.`);
  const next=vxNextToApprove();if(next)showSide(next.id);});
}
E('review').addEventListener('click',e=>{
 const clean=e.target.closest('[data-wf-clean]');if(clean&&!clean.disabled){e.stopPropagation();vxApproveClean(clean);return;}
 const rp=e.target.closest('[data-wf-return-proof]');if(rp){e.stopPropagation();vxPrepareProofReturn();return;}
 const nextApprove=e.target.closest('[data-wf-next-approve]');if(nextApprove){e.stopPropagation();const n=vxNextToApprove();if(n)showSide(n.id);else msg(vxTripOpen(state.record)?'Only blocked fees are left (proof / explanation missing) — return to Manager.':'Every fee is approved. Finalize when ready.',!!vxTripOpen(state.record));return;}
 const wf=e.target.closest('[data-wf]');if(wf&&!wf.disabled){e.stopPropagation();vxWorkflowAction(wf.dataset.wf,wf);return;}
 const openPosting=e.target.closest('[data-journey-prepare]');
 if(openPosting){e.stopPropagation();busy(openPosting,async()=>{
   const rec=state.record;
   const result=await api('/api/invoice-verification/journey-codes');
   if(state.record!==rec)return;
   state.postCodes=result.codes;
   state.journeyDraft={id:rec.id,lines:journeyDraftLines(rec,result.codes)};
   render();E('vxJourneyPosting')?.scrollIntoView({block:'start',behavior:'smooth'});
   vxFillRoadKm(state.journeyDraft).catch(()=>{});
 });return;}
 const go=e.target.closest('[data-vx-go]');if(go){e.stopPropagation();wizard(go.dataset.vxGo);}
},true);
E('review').addEventListener('submit',async e=>{
 if(e.target.id!=='vxJourneyPosting')return;
 e.preventDefault();
 if(state.journeyPosting)return;
 const form=e.target,rec=state.record;
 const button=e.submitter||form.querySelector('button[type="submit"]');
 const error=form.querySelector('.vx-post-error');
 const lines=[...form.querySelectorAll('[data-post-line]')].map(row=>({
  id:row.dataset.postLine,...Object.fromEntries([...row.querySelectorAll('[name]')].filter(el=>!(el.name==='distanceKm'&&el.closest('[data-km-field]')?.hidden)).map(el=>[el.name,el.value.trim()]))
 }));
 state.journeyPosting=true;
 error.hidden=true;
 button.disabled=true;button.textContent='Adding fees…';form.setAttribute('aria-busy','true');
 form.querySelectorAll('input,select').forEach(el=>{el.disabled=true;});
 try{
  const data=await api(`/api/invoice-verification/${encodeURIComponent(rec.id)}/journey`,{
   method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({acknowledge:true,lines})
  });
  if(state.record?.id===rec.id){state.record=data.record;state.postCodes=null;state.journeyDraft=null;render();}
  state.overview=null;loadRecords().catch(()=>{});
  msg(`${data.record.journeyPosting.feeIds.length} ACTUAL fees added to Journey.`);
 }catch(err){
  error.textContent=err.message;error.hidden=false;
  error.scrollIntoView({block:'nearest',behavior:'smooth'});
 }finally{
  state.journeyPosting=false;
  form.removeAttribute('aria-busy');
  form.querySelectorAll('input,select').forEach(el=>{el.disabled=false;});
  button.disabled=false;button.textContent=`Confirm & add ${lines.length} fees`;
 }
});
E('review').addEventListener('invalid',e=>{
 if(!e.target.closest('#vxJourneyPosting'))return;
 for(let parent=e.target.parentElement;parent&&parent.id!=='vxJourneyPosting';parent=parent.parentElement){
  if(parent.tagName==='DETAILS')parent.open=true;
 }
},true);
E('review').addEventListener('input',e=>{
 const row=e.target.closest('[data-post-line]');
 if(!row||!e.target.name)return;
 const draft=state.journeyDraft?.lines.find(line=>line.id===row.dataset.postLine);
 if(!draft)return;
 draft[e.target.name]=e.target.value;
 if(e.target.name==='distanceKm'){draft._kmTyped=!!e.target.value;const h=row.querySelector('[name="distanceSource"]');draft.distanceSource=e.target.value?'Road km typed at Journey posting':'';if(h)h.value=draft.distanceSource;const n=row.querySelector('[data-km-note]');if(n)n.textContent=draft.distanceSource;}
 if(['code','origin','dest'].includes(e.target.name)){const f=row.querySelector('[data-km-field]');if(f)f.hidden=!vxRoadFee(draft.code);clearTimeout(draft._kmT);draft._kmT=setTimeout(()=>{if(!draft._kmTyped){draft.distanceKm='';const i=row.querySelector('[name="distanceKm"]');if(i)i.value='';}vxFillRoadKm(state.journeyDraft).catch(()=>{});},600);}
 const line=state.record.lines.find(line=>line.id===draft.id);
 row.querySelector('[data-post-summary="service"]').textContent=state.postCodes[draft.code]||'Choose service';
 row.querySelector('[data-post-summary="route"]').textContent=`${draft.origin||'Choose origin'} → ${draft.dest||'Choose destination'}`;
 row.querySelector('[data-post-summary="billing"]').textContent=`${line.quantity} ${draft.uom}`;
});
E('review').addEventListener('input',e=>{if(e.target.id==='vxWfReason'){state.wf.reason=e.target.value;e.target.classList.remove('vx-invalid');}if(e.target.id==='vxWfNote')state.wf.note=e.target.value;});

// ── Price history (standalone tool) ──
state.hist={fee:'',origin:'',destination:'',equipment:'',supplier:'',uom:'',current:'',months:0,mode:'similar',reverse:false,locks:new Set(['route','equipment','uom']),sources:new Set(['journey','land','quotation','review']),seq:0,data:null};
const VX_SOURCE_LABEL={journey:'Journey invoices & quotes',land:'Land ledger (Excel)',quotation:'Quotation workspace',review:'Verified invoices'};
function historyQuery(h,extra={}){
 const p=new URLSearchParams({fee:h.fee,origin:h.origin,destination:h.destination,equipment:h.equipment,supplier:h.supplier,uom:h.uom,current:h.current,months:String(h.months||0),mode:h.mode,reverse:h.reverse?'1':'0',locks:[...h.locks].join(','),sources:[...h.sources].join(','),...extra});
 return '/api/invoice-verification/cost-history?'+p;
}
function vxScatter(rows,{current=null,median=null,height=220}={}){
 const pts=rows.filter(r=>r.date&&r.unitRate>0).map(r=>({...r,t:Date.parse(r.date+'T00:00:00')})).filter(r=>Number.isFinite(r.t));
 if(!pts.length)return '<p class="vx-chart-empty">No dated prices to chart</p>';
 const W=height>200?900:680,H=height,L=58,R=18,T=16,B=30,pw=W-L-R,ph=H-T-B;
 let t0=Math.min(...pts.map(p=>p.t)),t1=Math.max(...pts.map(p=>p.t));if(t1-t0<86400000*20){t0-=86400000*15;t1+=86400000*15;}
 const values=pts.map(p=>p.unitRate).concat(current?[Number(current)]:[]);
 const top=Math.max(1,...values)*1.15;
 const x=t=>L+(t-t0)/(t1-t0)*pw,y=v=>T+ph-v/top*ph;
 const grid=[0,.25,.5,.75,1].map(k=>`<line x1="${L}" x2="${W-R}" y1="${y(k*top).toFixed(1)}" y2="${y(k*top).toFixed(1)}" class="vx-grid"/><text x="${L-8}" y="${(y(k*top)+4).toFixed(1)}" text-anchor="end" class="vx-axis">${vxCompact(k*top)}</text>`).join('');
 const short=t1-t0<86400000*150,seen=new Set();
 const ticks=[0,1/3,2/3,1].map(k=>{const t=t0+(t1-t0)*k,label=new Date(t).toLocaleDateString('en-GB',short?{day:'2-digit',month:'short'}:{month:'short',year:'2-digit'});if(seen.has(label))return '';seen.add(label);return `<text x="${x(t).toFixed(1)}" y="${H-9}" text-anchor="${k===0?'start':k===1?'end':'middle'}" class="vx-axis">${esc(label)}</text>`;}).join('');
 const med=median?`<line x1="${L}" x2="${W-R}" y1="${y(median).toFixed(1)}" y2="${y(median).toFixed(1)}" class="vx-median"/><text x="${L+6}" y="${(y(median)-6).toFixed(1)}" class="vx-axis vx-median-label">median ${vxCompact(median)}</text>`:'';
 const cur=current?`<line x1="${L}" x2="${W-R}" y1="${y(current).toFixed(1)}" y2="${y(current).toFixed(1)}" class="vx-current"/><text x="${W-R-6}" y="${(y(current)-6).toFixed(1)}" text-anchor="end" class="vx-axis vx-current-label">this invoice ${vxCompact(current)}</text>`:'';
 const dots=pts.map(p=>`<circle cx="${x(p.t).toFixed(1)}" cy="${y(p.unitRate).toFixed(1)}" r="5" class="vx-pt vx-pt-${p.source}"><title>${esc(p.date)} · ${esc(p.supplier)} · ${vxRM(p.unitRate)} ${p.uom?'/ '+esc(p.uom):''} · ${esc(p.label)}${p.ref?' · '+esc(p.ref):''}</title></circle>`).join('');
 return `<svg class="vx-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Historical prices over time">${grid}${ticks}${med}${cur}${dots}</svg>`;
}
function historyResultsHtml(data,{compact=false}={}){
 if(!data)return '';
 if(data.error)return `<div class="vx-empty"><b>${esc(data.error)}</b></div>`;
 const s=data.stats||{},c=data.comparison,u=data.criteria?.uomLabel||'',n=data.count;
 const unlock=Object.entries(data.unlock||{}).filter(([,v])=>v>0);
 const unlockNames={route:'Route',equipment:'Equipment',uom:'Billing unit',supplier:'Supplier',period:'Period',feeSimilar:'Similar fee names'};
 const unlockHtml=unlock.length?`<div class="vx-unlock">${n?'Widen the search:':'No exact match. Release a condition:'} ${unlock.map(([k,v])=>`<button type="button" class="vx-chip-btn" data-hist-unlock="${k}">${VX_ICON.unlock} ${unlockNames[k]||k} <b>+${v}</b></button>`).join('')}</div>`:'';
 if(!n)return `<div class="vx-empty"><b>No past price matches every locked condition</b><span>Fee “${esc(data.criteria?.fee||'')}” is read as ${esc((data.criteria?.feeWords||[]).join(' + ')||'—')}.</span></div>${unlockHtml}`;
 const verdict=c?`<div class="vx-verdict ${c.vsMedianPct>10?'vx-verdict-high':c.vsMedianPct<-10?'vx-verdict-low':'vx-verdict-ok'}"><b>${c.vsMedianPct>0?'+':''}${c.vsMedianPct}% vs median</b><span>${c.aboveMax?'Higher than every past price':c.belowMin?'Lower than every past price':c.vsMedianPct>=0?`Higher than ${c.percentile}% of past prices`:`Lower than ${c.abovePct??100-c.percentile}% of past prices`} · ${c.vsLatestPct>0?'+':''}${c.vsLatestPct}% vs latest</span></div>`:'';
 const cards=!s.n?`<p class="vx-foot">Related historical records only. A verified comparable median or variance is not available.</p>`:`<div class="vx-hstats">${verdict}<div><small>Median${u&&!/^any/i.test(u)?' · '+esc(u):''}</small><strong>${vxRM(s.median)}</strong><span>${s.n} price${s.n>1?'s':''}</span></div><div><small>Typical range</small><strong>${vxRM(s.p25,0)} – ${vxMoney(s.p75,0)}</strong><span>middle 50%</span></div><div><small>Lowest – highest</small><strong>${vxRM(s.min,0)} – ${vxMoney(s.max,0)}</strong><span>all matches</span></div><div><small>Latest</small><strong>${vxRM(s.latest?.unitRate)}</strong><span>${esc(s.latest?.date||'')} · ${esc((s.latest?.supplier||'').slice(0,24))}</span></div></div>`;
 const rows=(data.results||[]).slice(0,compact?6:150);
 const table=`<div class="vx-table-wrap"><table class="vx-table vx-htable"><thead><tr><th>Date</th><th>Source</th><th>Supplier</th><th>Fee (as recorded)</th>${compact?'':'<th>Route</th><th>Equipment</th>'}<th class="num">Qty</th><th class="num">Unit price</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(r.date||'—')}</td><td><span class="vx-src vx-src-${r.source}">${esc(r.label)}</span>${r.ref?`<small>${esc(r.ref)}</small>`:''}</td><td>${esc(r.supplier||'—')}</td><td class="vx-clip" title="${esc(r.fee)}"><span>${esc(r.fee)}</span>${r.feeScore<0.999?`<small>${Math.round(r.feeScore*100)}% similar name</small>`:''}</td>${compact?'':`<td class="vx-clip" title="${esc((r.origin||'?')+' → '+(r.dest||'?'))}"><span>${esc(r.origin||'?')} → ${esc(r.dest||'?')}</span></td><td>${esc(r.equipment||'—')}</td>`}<td class="num">${r.qty!=null&&r.qty!==''?esc(String(r.qty))+' ':'per '}${esc(r.uom||'—')}</td><td class="num"><b>${vxRM(r.unitRate)}</b></td></tr>`).join('')}</tbody></table></div>`;
 const legend=`<div class="vx-legend-row">${Object.entries(data.sources||{}).filter(([,v])=>v).map(([k,v])=>`<span><i class="vx-dot vx-pt-${k}"></i>${esc(VX_SOURCE_LABEL[k])} · ${v}</span>`).join('')}</div>`;
 return `${cards}${unlockHtml}<div class="vx-hchart">${vxScatter(data.results||[],{current:c?.value||null,median:s.median,height:compact?190:240})}${legend}</div>${table}${n>rows.length?`<p class="vx-foot">Showing ${rows.length} of ${n}. ${compact?'Open Price history for all.':''}</p>`:''}<p class="vx-foot">${esc(data.note||'')}</p>`;
}
function renderHistoryTool(){
 const box=E('historyView');if(!box)return;
 const h=state.hist;
 const lockBtn=(key,label)=>`<button type="button" class="vx-lock ${h.locks.has(key)?'on':''}" data-hist-lock="${key}" aria-pressed="${h.locks.has(key)}" title="${h.locks.has(key)?'Locked: results must match':'Unlocked: ignored'}">${h.locks.has(key)?VX_ICON.lock:VX_ICON.unlock}<span>${label}</span></button>`;
 if(!box.dataset.ready){
  box.dataset.ready='1';
  box.innerHTML=`<div class="vx-hist-layout"><section class="vx-card vx-hist-form"><header><div><h3>Price history</h3><p>What did we pay or get quoted before? Lock the conditions that matter. Fee names match by meaning — “B/L”, “BL fee” and “Bill of Lading” are the same fee.</p></div></header>
  <label class="vx-field vx-field-fee">Fee <input id="hFee" autocomplete="off" placeholder="e.g. B/L fee · THC 40HC · Transport 20T lorry" value="${esc(h.fee)}"></label>
  <div class="vx-mode" role="group" aria-label="Fee name matching"><button type="button" data-hist-mode="similar">Similar names</button><button type="button" data-hist-mode="exact">Exact fee</button></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Route</span><span data-lock-slot="route"></span></div><div class="vx-cond-row"><input id="hOrigin" placeholder="From · e.g. Subang" value="${esc(h.origin)}"><span>→</span><input id="hDest" placeholder="To · e.g. Port Klang" value="${esc(h.destination)}"></div><label class="vx-inline"><input type="checkbox" id="hReverse" ${h.reverse?'checked':''}> Include the return direction</label></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Equipment</span><span data-lock-slot="equipment"></span></div><input id="hEquip" placeholder="e.g. 20T · 40FT · 40HC · Low loader" value="${esc(h.equipment)}"><div class="vx-suggest">${['20T','10T','5T','3T','40FT','40HC','20GP','Low loader'].map(x=>`<button type="button" data-hist-equip="${x}">${x}</button>`).join('')}</div></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Billing unit</span><span data-lock-slot="uom"></span></div><select id="hUom"><option value="">Any unit</option>${[['SET','Per set / job / shipment'],['TRIP','Per trip / lorry'],['40HC','Per container'],['CBM','Per CBM / RT'],['KG','Per weight'],['WEEK','Per day / week']].map(([v,l])=>`<option value="${v}" ${h.uom===v?'selected':''}>${l}</option>`).join('')}</select></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Supplier</span><span data-lock-slot="supplier"></span></div><input id="hSupplier" placeholder="Any supplier · e.g. CLS" value="${esc(h.supplier)}"></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Period</span><span data-lock-slot="period"></span></div><select id="hMonths">${[[0,'All time'],[3,'Last 3 months'],[6,'Last 6 months'],[12,'Last 12 months'],[24,'Last 24 months']].map(([v,l])=>`<option value="${v}" ${Number(h.months)===v?'selected':''}>${l}</option>`).join('')}</select></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Compare a price (optional)</span></div><input id="hCurrent" inputmode="decimal" placeholder="e.g. 1800 — your invoice or quote unit price" value="${esc(h.current)}"></div>
  <div class="vx-cond"><div class="vx-cond-head"><span>Sources</span></div><div class="vx-sources">${Object.entries(VX_SOURCE_LABEL).map(([k,l])=>`<label class="vx-inline"><input type="checkbox" data-hist-source="${k}" ${h.sources.has(k)?'checked':''}> ${l}</label>`).join('')}</div></div>
  </section><section class="vx-card vx-hist-results" aria-live="polite"><div id="hResults"><div class="vx-empty"><b>Type a fee to start</b><span>Try “B/L fee”, “THC 40HC”, or “Transport” from Port Klang to Pahang with 20T.</span></div></div></section></div>`;
  const read=()=>{h.fee=E('hFee').value;h.origin=E('hOrigin').value;h.destination=E('hDest').value;h.equipment=E('hEquip').value;h.supplier=E('hSupplier').value;h.uom=E('hUom').value;h.months=Number(E('hMonths').value)||0;h.current=E('hCurrent').value.replace(/[^0-9.]/g,'');h.reverse=E('hReverse').checked;};
  box.addEventListener('input',e=>{if(e.target.closest('.vx-hist-form')){read();scheduleHistory();}});
  box.addEventListener('change',e=>{const src=e.target.closest('[data-hist-source]');if(src){src.checked?h.sources.add(src.dataset.histSource):h.sources.delete(src.dataset.histSource);}read();scheduleHistory(0);});
  box.addEventListener('click',e=>{
   const lock=e.target.closest('[data-hist-lock]');if(lock){const k=lock.dataset.histLock;h.locks.has(k)?h.locks.delete(k):h.locks.add(k);paintLocks();scheduleHistory(0);return;}
   const un=e.target.closest('[data-hist-unlock]');if(un){const k=un.dataset.histUnlock;if(k==='feeSimilar')h.mode='similar';else h.locks.delete(k);paintLocks();scheduleHistory(0);return;}
   const mode=e.target.closest('[data-hist-mode]');if(mode){h.mode=mode.dataset.histMode;paintLocks();scheduleHistory(0);return;}
   const eq=e.target.closest('[data-hist-equip]');if(eq){E('hEquip').value=eq.dataset.histEquip;h.locks.add('equipment');read();paintLocks();scheduleHistory(0);}
  });
 }else{
  for(const [id,key] of [['hFee','fee'],['hOrigin','origin'],['hDest','destination'],['hEquip','equipment'],['hSupplier','supplier'],['hCurrent','current']])if(E(id)&&E(id).value!==String(h[key]??''))E(id).value=h[key]??'';
  if(E('hUom'))E('hUom').value=h.uom;if(E('hMonths'))E('hMonths').value=String(h.months||0);if(E('hReverse'))E('hReverse').checked=!!h.reverse;
 }
 function paintLocks(){
  box.querySelectorAll('[data-lock-slot]').forEach(slot=>{const k=slot.dataset.lockSlot;slot.innerHTML=lockBtn(k,h.locks.has(k)?'Locked':'Ignored');});
  box.querySelectorAll('[data-hist-mode]').forEach(b=>b.classList.toggle('on',b.dataset.histMode===h.mode));
 }
 paintLocks();
 if(h.fee.trim())scheduleHistory(0);
 setTimeout(()=>E('hFee')?.focus(),30);
}
let historyTimer=0;
function scheduleHistory(delay=260){clearTimeout(historyTimer);historyTimer=setTimeout(runHistory,delay);}
async function runHistory(){
 const h=state.hist,out=E('hResults');if(!out)return;
 if(!h.fee.trim()){out.innerHTML='<div class="vx-empty"><b>Type a fee to start</b><span>Try “B/L fee”, “THC 40HC”, or “Transport” from Port Klang to Pahang with 20T.</span></div>';return;}
 const seq=++h.seq;out.classList.add('vx-busy');
 try{const data=await api(historyQuery(h));if(seq!==h.seq)return;h.data=data;out.innerHTML=historyResultsHtml(data);}
 catch(e){if(seq===h.seq)out.innerHTML=`<div class="vx-empty"><b>Price history unavailable</b><span>${esc(e.message)}</span></div>`;}
 finally{if(seq===h.seq)out.classList.remove('vx-busy');}
}

// ── Price history inside the fee drawer (conditions pre-filled from the invoice line) ──
state.drawerHist={lineId:'',locks:new Set(),seq:0};
function drawerHistoryCriteria(rec,r){
 const eq=typeof equipmentOf==='function'?equipmentOf(r,'invoice'):{tonnage:[],lengthFt:[],containers:[],vehicles:[]};
 const equipment=[...(eq.tonnage||[]),...(eq.containers||[]),...(eq.vehicles||[]).filter(v=>/low loader/i.test(v))].join(' ');
 const qty=Number(r.quantity),net=Number(r.netRM);
 const unit=Number.isFinite(net)&&net>0?(qty>0?net/qty:net):'';
 const generic=['','UNIT','UNITS','UN','EA','EACH'].includes(String(r.uom||'').toUpperCase().trim());
 return {fee:r.description||'',origin:r.origin||rec.origin||'',destination:r.dest||rec.dest||'',equipment,supplier:rec.supplier||'',uom:generic?'':r.uom||'',current:unit?String(Math.round(unit*100)/100):''};
}
function drawerHistoryShell(rec,r){
 const c=drawerHistoryCriteria(rec,r),dh=state.drawerHist;
 if(dh.lineId!==r.id){dh.lineId=r.id;dh.locks=new Set(['uom',...(c.equipment?['equipment']:[])]);if(c.origin&&c.destination)dh.locks.add('route');}
 const chip=(k,label,value)=>value?`<button type="button" class="vx-lockchip ${dh.locks.has(k)?'on':''}" data-dh-lock="${k}" aria-pressed="${dh.locks.has(k)}" title="${dh.locks.has(k)?'Locked — click to ignore':'Ignored — click to lock'}">${dh.locks.has(k)?VX_ICON.lock:VX_ICON.unlock}<span><small>${label}</small>${esc(value)}</span></button>`:'';
 return `<div class="vx-dhist" data-dh-line="${esc(r.id)}"><div class="vx-lockchips"><span class="vx-lockchip on fixed">${VX_ICON.lock}<span><small>Fee</small>${esc(c.fee.slice(0,40))}</span></span>${chip('route','Route',c.origin&&c.destination?`${c.origin.slice(0,24)} → ${c.destination.slice(0,24)}`:'')}${chip('equipment','Equipment',c.equipment)}${chip('uom','Unit',c.uom)}${chip('supplier','Supplier',c.supplier.slice(0,26))}</div><div class="vx-dhist-body"><div class="vx-loading">Looking up past prices…</div></div><div class="vx-dhist-foot"><button type="button" class="vx-btn vx-btn-ghost" data-dh-open="1">Open in Price history ${VX_ICON.arrow}</button></div></div>`;
}
async function loadDrawerHistory(){
 const rec=state.record,dh=state.drawerHist,r=rec?.lines?.find(x=>x.id===dh.lineId);
 const box=document.querySelector(`.vx-dhist[data-dh-line="${CSS.escape(dh.lineId)}"] .vx-dhist-body`);if(!rec||!r||!box)return;
 const c=drawerHistoryCriteria(rec,r),seq=++dh.seq;
 const h={...c,months:0,mode:'similar',reverse:true,locks:dh.locks,sources:new Set(['journey','land','quotation','review'])};
 try{const data=await api(historyQuery(h,{exclude:rec.id,excludeRef:rec.invoiceRef||''}));if(seq!==dh.seq)return;box.innerHTML=historyResultsHtml(data,{compact:true});}
 catch(e){if(seq===dh.seq)box.innerHTML=`<p class="vx-foot">Price history unavailable: ${esc(e.message)}</p>`;}
}
function vxTripBlocked(l){return lineBlockers(l).length>0;}
// 1C59: the transport proof from the delivery log — the signed POD / DO and the lorry photos already taken on site
E('bmDetailSide').addEventListener('click',async e=>{
 const find=e.target.closest('[data-proof-find]'),use=e.target.closest('[data-proof-use]');if(!find&&!use)return;
 const box=e.target.closest('[data-proof-dl]'),list=box.querySelector('.bm-proof-dl-list'),lineId=box.dataset.proofDl;
 const rec=state.record,line=(rec.lines||[]).find(l=>l.id===lineId)||{};
 if(find){
  const form=box.closest('[data-proof-form]'),text=[form?.querySelector('.bm-proof-ref')?.value,line.deliveryOrderRefs,line.serviceEvidence,rec.deliveryOrderRefs,rec.projectNo,rec.project,line.description].filter(Boolean).join(' ');
  list.textContent='Looking…';
  try{const r=await fetch('/api/deliveries/find?text='+encodeURIComponent(text.slice(0,1800)),{credentials:'same-origin'});const j=await r.json().catch(()=>({}));
   if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
   const ds=j.deliveries||[];
   list.innerHTML=ds.length?ds.map(d=>`<div class="bm-proof-dl-row"><b>${esc(d.no)}</b> · ${esc([d.date,d.doNo?'DO '+d.doNo:'',d.plate,d.from&&d.to?d.from+' → '+d.to:''].filter(Boolean).join(' · '))}${d.mismatch?`<br><span class="bad">${esc(d.mismatch)}</span>`:''}${d.stepNotes&&Object.keys(d.stepNotes).length?`<br><span class="bm-muted">Notes on the photos: ${esc(Object.entries(d.stepNotes).map(([k,v])=>k+' — '+String(v).replace(/\s+/g,' ')).join(' · ').slice(0,260))}</span>`:''}<div class="bm-proof-dl-btns">${(d.podPhotos||[]).filter(p=>p.type!=='image/webp').map(p=>`<button type="button" class="ghost" data-proof-use="${esc(d.id)}|${esc(p.id)}|${esc(p.step)}|${esc(p.type)}|${esc(d.no)}|${esc(d.doNo||'')}|${esc(d.plate||'')}">Attach ${p.step==='pod'?'signed DO / POD':p.step==='arrival'?'lorry photo':'unloading photo'}</button>`).join('')||'<span class="bm-muted">No POD or photos in it yet.</span>'}</div></div>`).join(''):'No delivery in the log has this DO number, plate or delivery number. Type the DO number in the reference box and look again.';
  }catch(err){list.textContent='Deliveries could not be searched: '+err.message}
  return;
 }
 const [dlId,photoId,step,type,no,doNo,plate]=use.dataset.proofUse.split('|');use.disabled=true;const was=use.textContent;use.textContent='Attaching…';
 try{
  const r=await fetch(`/api/deliveries/${dlId}/photo/${photoId}`,{credentials:'same-origin'});if(!r.ok)throw new Error('the photo could not be opened');
  const blob=await r.blob();if(blob.size>8*1024*1024)throw new Error('the file is over 8 MB');
  const contentBase64=await new Promise((ok,bad)=>{const rd=new FileReader();rd.onerror=()=>bad(Error('Cannot read file'));rd.onload=()=>ok(String(rd.result).split(',')[1]);rd.readAsDataURL(blob);});
  const ext=type==='application/pdf'?'.pdf':type==='image/png'?'.png':'.jpg';
  const up=await api(`/api/invoice-verification/${rec.id}/lines/${lineId}/support`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({docType:step==='pod'?'POD':'TRIP_RECORD',filename:`${no}_${step}${ext}`,contentBase64})});
  state.record=up.record;
  const ref=[doNo?'D/O '+doNo:'',plate,no].filter(Boolean).join(' · ');
  const cur=(state.record.lines.find(l=>l.id===lineId)||{}).serviceEvidence||'';
  if(ref&&!cur){const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({serviceEvidence:ref})});state.record=d.record;}
  render();showSide(lineId);msg(`Attached from delivery ${no}. Open it, check it matches this trip, then tick "I opened the document".`);
 }catch(err){use.disabled=false;use.textContent=was;list.insertAdjacentHTML('beforeend',`<p class="bad">Not attached: ${esc(err.message)}</p>`)}
});
E('bmDetailSide').addEventListener('click',e=>{
 const inspect=e.target.closest('[data-side-inspect]');
 if(inspect){e.stopPropagation();const lineId=inspect.dataset.sideInspect;busy(inspect,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({evidenceVerified:true})});state.record=d.record;render();showSide(lineId);msg('Trip proof marked as inspected. COO can now approve this fee.');});return;}
 const ov=e.target.closest('[data-side-override]');
 if(ov){e.stopPropagation();const lineId=ov.dataset.sideOverride,note=(E('vxOverrideNote')?.value||'').trim();
  if(note.length<10){msg('Write why you approve (at least 10 characters).',true);E('vxOverrideNote')?.focus();E('vxOverrideNote')?.classList.add('vx-invalid');return;}
  busy(ov,async()=>{const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirmReconciliation:true,acknowledge:true,override:true,overrideNote:note})});
   state.record=d.record;render();loadRecords().catch(()=>{});const next=vxNextToApprove(lineId),left=state.record.lines.filter(x=>x.status!=='VerifiedQuotation').length;
   msg(`Fee approved with your note. ${left?left+' fee(s) left.':'All fees approved — Finalize approval.'}`);if(next)showSide(next.id);else closeSide();});return;}
 const ret=e.target.closest('[data-side-return-proof]');
 if(ret){e.stopPropagation();vxPrepareProofReturn();return;}
},true);
state.sideApprove='';
document.addEventListener('keydown',e=>{
 const side=E('bmDetailSide');if(!side||side.hidden)return;
 if(e.target.closest?.('input,textarea,select,[contenteditable="true"]')||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='a'||e.key==='A'){const b=side.querySelector('[data-side-approve]');if(b&&!b.disabled){e.preventDefault();b.click();}}
});
E('bmDetailSide').addEventListener('click',e=>{
 const approve=e.target.closest('[data-side-approve]');
 if(approve){
  e.stopPropagation();const lineId=approve.dataset.sideApprove;
  if(state.sideApprove!==lineId){state.sideApprove=lineId;approve.classList.add('vx-btn-warn');approve.textContent='Click again to approve · nothing posts to Journey';setTimeout(()=>{if(state.sideApprove===lineId){state.sideApprove='';if(approve.isConnected){approve.classList.remove('vx-btn-warn');approve.innerHTML='✓ Approve this fee <kbd>A</kbd>';}}},6000);return;}
  state.sideApprove='';
  busy(approve,async()=>{
   const d=await api(`/api/invoice-verification/${state.record.id}/lines/${lineId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirmReconciliation:true,acknowledge:true})});
   state.record=d.record;render();loadRecords().catch(()=>{});
   const next=vxNextToApprove(lineId),left=state.record.lines.filter(x=>x.status!=='VerifiedQuotation').length;
   msg(`Fee approved. ${left?left+' fee(s) left to decide.':'All fees approved — Finalize approval in the workflow card.'} Quotation ✓ marked; Journey untouched.`);
   if(next)showSide(next.id);else{closeSide();E('review').querySelector('.vx-flow')?.scrollIntoView({behavior:'smooth',block:'start'});}
  });
  return;
 }
 const lock=e.target.closest('[data-dh-lock]');
 if(lock){e.stopPropagation();const k=lock.dataset.dhLock,dh=state.drawerHist;dh.locks.has(k)?dh.locks.delete(k):dh.locks.add(k);const rec=state.record,r=rec?.lines?.find(x=>x.id===dh.lineId);const shell=document.querySelector(`.vx-dhist[data-dh-line="${CSS.escape(dh.lineId)}"]`);if(shell&&r){shell.outerHTML=drawerHistoryShell(rec,r);loadDrawerHistory();}return;}
 const un=e.target.closest('.vx-dhist [data-hist-unlock]');
 if(un){e.stopPropagation();state.drawerHist.locks.delete(un.dataset.histUnlock);const rec=state.record,r=rec?.lines?.find(x=>x.id===state.drawerHist.lineId);const shell=document.querySelector('.vx-dhist');if(shell&&r){shell.outerHTML=drawerHistoryShell(rec,r);loadDrawerHistory();}return;}
 const open=e.target.closest('[data-dh-open]');
 if(open){e.stopPropagation();const rec=state.record,r=rec?.lines?.find(x=>x.id===state.drawerHist.lineId);if(!r)return;const c=drawerHistoryCriteria(rec,r);Object.assign(state.hist,c,{locks:new Set(state.drawerHist.locks),reverse:true});closeSide();wizard('history');}
},true);
// V132C: inside the hub the page grows to its full height and the hub page scrolls (one scrollbar only).
// Drawer, overlay and notifications are pinned to the part of the frame the user can actually see.
(function vxEmbed(){
 let host=null;try{host=window.parent!==window&&window.frameElement&&window.frameElement.id==='verificationFrame'?window.frameElement:null;}catch(e){host=null;}
 if(!host)return;
 const root=document.documentElement;root.classList.add('vx-embedded');
 const contentHeight=()=>{let bottom=0;for(const el of document.body.children){const cs=getComputedStyle(el);if(cs.position==='fixed'||cs.display==='none'||el.hidden)continue;const r=el.getBoundingClientRect();bottom=Math.max(bottom,r.bottom+window.scrollY+(parseFloat(cs.marginBottom)||0));}return Math.ceil(bottom+(parseFloat(getComputedStyle(document.body).paddingBottom)||0));};
 let last=0;
 const fit=()=>{const min=Math.max(480,window.parent.innerHeight-140);const h=Math.max(min,contentHeight());if(Math.abs(h-last)>2){last=h;host.style.height=h+'px';}sync();};
 const sync=()=>{const r=host.getBoundingClientRect(),vh=window.parent.innerHeight;const top=Math.max(0,-r.top);const visible=Math.max(240,Math.min(vh,r.bottom)-Math.max(0,r.top));root.style.setProperty('--vx-vtop',top+'px');root.style.setProperty('--vx-vh',visible+'px');
  // 1C91: the message sits above the hub's round buttons (back to top, Ollie) and its phone bar — they float over this corner
  let clear=22;try{clear=parseFloat(window.parent.getComputedStyle(window.parent.document.documentElement).getPropertyValue('--bm-float-clear'))||22}catch(e){}
  root.style.setProperty('--vx-lift',Math.max(22,clear-Math.max(0,vh-r.bottom))+'px');};
 try{window.parent.addEventListener('scroll',sync,{passive:true});window.parent.addEventListener('resize',fit);}catch(e){}
 addEventListener('bm-float-clear',sync);   // 1C91: the hub's round buttons came back or stepped aside
 new ResizeObserver(fit).observe(document.body);
 new MutationObserver(()=>requestAnimationFrame(fit)).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden','open']});
 window.vxScrollTop=()=>{try{const r=host.getBoundingClientRect();if(r.top<0)window.parent.scrollBy({top:r.top-12,behavior:'instant'});}catch(e){}};
 fit();
})();
/* V1C·20: the Approvals bell (or an e-mail link) opens a review while this page is already open */
addEventListener('hashchange',()=>{const h=(location.hash||'').replace('#','');if(/^review=[a-f0-9-]{36}$/i.test(h))openReview(h.slice(7)).catch(e=>msg(e.message,true));else if(/^check=/i.test(h))vxCheckFor(h).catch(e=>msg(e.message,true));});
// 1C66: "Check the supplier's invoice" from a work order, a delivery or a request — the quotation and the approved
// supplier are chosen already; only the invoice PDF is left to pick
async function vxCheckFor(h){
 const m=/^check=([a-f0-9-]{36}):([A-Za-z0-9_-]{1,40})(?::(.{0,60}))?$/i.exec(h);if(!m){wizard('overview');return}
 resetScanPreview();wizard('details');
 E('review').innerHTML=state.guideHtml||'';
 try{await vxSelectQuote(m[1],m[2])}catch(e){msg(e.message,true);return}
 const q=state.quote||{},sup=(q.suppliers||[]).find(x=>x.id===m[2])||{},via=decodeURIComponent(m[3]||'');
 const box=document.createElement('div');box.className='vx-checkfor';box.setAttribute('role','status');
 box.innerHTML=`<b>Checking the invoice of ${esc(sup.name||'the supplier')}</b><span>${esc(q.quotationNumber||'')}${via?' · '+esc(via):''} — choose the invoice PDF (or a photo of it) on the left and press Scan.</span>`;
 E('review').prepend(box);
 try{history.replaceState(null,'',location.pathname+location.search)}catch(_){}
 setTimeout(()=>E('pdf')?.focus(),60);
}
init();
})();

// 1C60: Ctrl K / ⌘ K inside this page opens the workspace Search of the main window
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&String(e.key).toLowerCase()==='k'){try{const top=window.parent!==window&&window.parent.BMFind;if(top){e.preventDefault();e.stopPropagation();top.open()}}catch(_){}}},true);
