/* Project & Invoice filter extension. Keeps the existing stages, invoice UI and AI intact. */
(()=>{
 'use strict';
 const el=id=>document.getElementById(id);
 const ids=['invoiceNumberFilter','costMinFilter','costMaxFilter'];
 const invoiceMap=typeof INVOICE_LABELS==='object'?INVOICE_LABELS:{};
 const quoteMap={'Q-CNC':'MP0815-CNC','Q-CLS':'MP0815-CLS','Q-UNIMAJU':'MP0815-UNIMAJU'};
 if(typeof RECORDS==='undefined'||typeof S==='undefined'||typeof matches!=='function')return;
 // Migrate any stale browser-only records not yet normalized by PostgreSQL.
 const map=typeof PROJECT_LABELS==='object'?PROJECT_LABELS:{};
 function fixRecord(r){
   if(!r||typeof r!=='object')return;
   if(map[r.shipment]){r.legacyShipment=r.legacyShipment||r.shipment;r.projectNo=r.shipment.startsWith('Q-')?'MP0815':map[r.shipment];r.shipment=map[r.shipment];}
   else if(!r.projectNo && r.shipment)r.projectNo=r.shipment;
   const legacy=r.legacyShipment;
   if(invoiceMap[legacy] && r.basis==='ACTUAL'){
     const canonical=invoiceMap[legacy];
     if(r.invoiceRef!==canonical){r.originalInvoiceRef=r.originalInvoiceRef||r.invoiceRef;r.invoiceRef=canonical;r.invoiceNumberReview='EXCEL_VS_PREVIOUS_SOURCE_MISMATCH';}
   }
 }
 // V1C22: invoice numbers checked by eye against the printed supplier PDF (the Excel ledger had OCR slips)
 const REF_FIX={'129561/N':'I29561IN','129853/N':'I29853IN','129813/N':'I29813IN','1298701/N':'I29870IN','129871/N':'I29871IN','129816/N':'I29816IN','E67519/N':'E67519IN','ET2607/0704':'ET2607/0705','ET2607/D078':'ET2607/D079','IVL-2809/125':'IVL-2609/125','IVL-2609/132':'IVL-2609/133'};
 function fixRef(r){
   if(!r||typeof r!=='object')return;
   const old=String(r.invoiceRef||'').trim();
   if(REF_FIX[old]){r.excelInvoiceRef=r.excelInvoiceRef||old;r.invoiceRef=REF_FIX[old];r.originalInvoiceRef=r.invoiceRef;r.invoiceNumberReview='CHECKED_ON_SUPPLIER_PDF';}
   if(r.invoiceRef==='E67519IN'){if(r.invoiceDate==='2026-07-07')r.invoiceDate='2026-09-07';if(r.rawDate==='2026-07-07')r.rawDate='2026-09-07';}
 }
 RECORDS.forEach(r=>{fixRef(r);fixRecord(r);});
 const priorMatches=matches;
 matches=function(r,ignoreStage=false){
   if(!priorMatches(r,ignoreStage))return false;
   const invoice=(el('invoiceNumberFilter')?.value||'').trim().toLowerCase();
   if(invoice&&String(r.invoiceRef||'').trim().toLowerCase()!==invoice)return false;
   const min=el('costMinFilter')?.value||'',max=el('costMaxFilter')?.value||'';
   if(min!==''||max!==''){
     if(r.netRM===null||r.netRM===undefined||r.netRM===''||!Number.isFinite(Number(r.netRM)))return false;
     const net=Number(r.netRM);
     if(min!==''&&net<Number(min))return false;
     if(max!==''&&net>Number(max))return false;
   }
   return true;
 };
 const previousReset=reset;
 reset=function(){ids.forEach(id=>{if(el(id))el(id).value=''});return previousReset()};
 ids.forEach(id=>el(id)?.addEventListener(id==='invoiceNumberFilter'?'change':'input',()=>{S.limits={};render();}));
 function populateInvoiceOptions(){
   const box=el('invoiceNumberFilter');if(!box)return;
   const before=box.value;
   const refs=[...new Set(RECORDS.filter(r=>r.basis==='ACTUAL').map(r=>String(r.invoiceRef||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
   box.replaceChildren(new Option('All Invoice Numbers',''));
   for(const ref of refs)box.add(new Option(ref,ref));
   box.value=refs.includes(before)?before:'';
 }
 populateInvoiceOptions();
 // When new imported items appear, keep internal source reference distinct from display label.
 const originalRender=render;
 render=function(){RECORDS.forEach(fixRecord);return originalRender()};
 // Refresh the project dropdown whenever user-editable records are reloaded.
 const originalRefresh=typeof refreshIndexes==='function'?refreshIndexes:null;
 if(originalRefresh){
   refreshIndexes=function(){RECORDS.forEach(fixRecord);const out=originalRefresh();populateInvoiceOptions();return out};
 }
 // Keep filters in sync when users switch between the pages.
 const bar=el('shipment');if(bar) bar.setAttribute('aria-label','Filter by Project Number');
 const sort=el('sort');if(sort)sort.querySelector('option[value="shipment"]')?.replaceChildren(document.createTextNode('Sort: Project Number'));
 const quick=document.querySelector('.quick-actions');if(quick)quick.style.display='none';
})();
