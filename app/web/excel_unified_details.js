/* Excel source evidence inside the SAME native fee details drawer as PDF. */
(()=>{'use strict';
if(typeof detail!=='function'||typeof byId==='undefined')return;
const base=detail;
const e=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const empty=v=>v==null||v===''?'Not recorded':v;
detail=function(id){
 const f=byId.get(Number(id));if(!f?.isExcelSource)return base(id);
 const r=f.excelSource||{};
 base(id);
 const root=document.getElementById('drawerContent');if(!root)return;
 const evidence=root.querySelector('.bm-source-pdf');
 if(evidence){
  const sheet=r.source_sheet||'Unknown sheet',sourceRow=r.source_row||'Unknown row';
  const href=f.sourceWorkbookSha?'/api/excel-library/file?sha='+encodeURIComponent(f.sourceWorkbookSha||''):'/api/excel-library/workbook';
  evidence.setAttribute('aria-label','Original Excel source evidence');
  evidence.innerHTML=`<div class="bm-source-pdf-head"><span class="bm-source-pdf-icon" aria-hidden="true">XLSX</span><div><h4>Original source workbook</h4><p>Worksheet and row evidence</p></div></div><div class="bm-source-pdf-meta"><div><span>Source document</span><strong>${e(f.sourceDocument||'Not recorded')}</strong></div><div><span>Sheet / row</span><strong>${e(sheet)} · ${e(sourceRow)}</strong></div></div><a class="bm-pdf-detail-button" href="${e(href)}" target="_blank" rel="noopener">Open / Download source Excel</a>`;
 }
 const box=document.createElement('div');box.className='detail-section bm-excel-transport-details';
 box.innerHTML=`<div class="detail-label">Transport details · source evidence</div><div class="detail-grid">${[
 ['Origin company',r.origin_company],['Pickup location',r.origin],
 ['Destination company',r.destination_company],['Delivery location',r.destination],
 ['DO Number',r.do_no],['Lorry number',r.lorry_no],['Lorry type',r.lorry_type],
 ['Vehicle rated tonnage',r.tonnage|| (r.tonnage_t!=null?r.tonnage_t+'T':null)],
 ['Vehicle length (not cargo dimension)',r.length_ft|| (r.length_ft_numeric!=null?r.length_ft_numeric+'FT':null)],
 ['Recorded distance',r.distance_km!=null?r.distance_km+' KM':null],['Payment date',r.payment_date]
 ].filter(([,v])=>v!==null&&v!==undefined&&v!=='').map(([a,b])=>`<div><div class="detail-label">${e(a)}</div><div class="detail-value">${e(b)}</div></div>`).join('')}</div>`;
 const source=root.querySelector('.bm-source-section');if(source)source.after(box);else root.appendChild(box);
 root.querySelectorAll('[data-mg-edit],[data-mg-archive]').forEach(x=>x.remove());
 // This control must exist before binding. Older versions tried to attach to a
 // missing element, breaking the details drawer for Excel-sourced fees.
 if(r.source_sheet&&r.row_key&&typeof SERVICES==='object'){
  const classify=document.createElement('section');classify.className='detail-section bm-excel-classification';
  const options=Object.entries(SERVICES).sort(([a],[b])=>a.localeCompare(b)).map(([code,name])=>`<option value="${e(code)}" ${code===f.code?'selected':''}>${e(code)} · ${e(name)}</option>`).join('');
  classify.innerHTML=`<div class="detail-label">Excel service classification · review</div><p class="bm-excel-class-note">Change the fee category only after checking its source worksheet. Fee amount and original workbook are not changed.</p><div class="bm-excel-class-controls"><select id="bmExcelCategory" aria-label="Excel fee service classification">${options}</select><button type="button" class="btn" id="bmExcelClassSave">Save classification</button></div><small id="bmExcelClassStatus" role="status"></small>`;
  box.after(classify);
 }
 const classifyButton=document.getElementById('bmExcelClassSave');
 if(!classifyButton)return;
 classifyButton.onclick=async()=>{
  const btn=document.getElementById('bmExcelClassSave');btn.disabled=true;
  const msg=document.getElementById('bmExcelClassStatus');
  try{const res=await fetch('/api/land/classify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sheet:r.source_sheet,row_key:r.row_key,service_code:document.getElementById('bmExcelCategory').value})});const out=await res.json();if(!res.ok||!out.ok)throw Error(out.error||'Save failed');msg.textContent='Saved';location.reload()}
  catch(err){msg.textContent=String(err.message||err);btn.disabled=false}
 };
};
if(typeof showEdit==='function'){const original=showEdit;showEdit=function(id=null){if(id!=null&&byId.get(Number(id))?.isExcelSource)return detail(id);return original(id)}}
})();
