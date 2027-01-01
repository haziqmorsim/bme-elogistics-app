/* 1C44 · The top bar's export button follows the page you are on:
     Journey / Insights / Table         → the records that match the filters (CSV), as before
     Work Orders                        → the work orders in the list — its filter and search (CSV)
     Request                            → the trips in the list — its filter, search and order (CSV)
     Quotation                          → the quotations in the list — its search and status (CSV)
     Deliveries (1C60)                  → the deliveries in the list — its filter, search and order (CSV)
     AI Verification (1D75)             → the invoice checks in the list — its stage, search and order (CSV)
   Elsewhere there is nothing for it to export, so it is hidden. */
(function(){
  const OWN={workorder:['↓ Export work orders','The work orders in the list (its filter and search), as a CSV for Excel',()=>window.BMWorkOrders],
             request:['↓ Export trips','The trips in the list (its filter, search and order), as a CSV for Excel',()=>window.BMTripRequests],
             delivery:['↓ Export deliveries','The deliveries in the list (its filter, search and order), as a CSV for Excel',()=>window.BMDeliveries],
             verification:['↓ Export invoices','The invoice checks in the list (its stage, search and order), as a CSV for Excel',()=>{
               try{return document.getElementById('verificationFrame').contentWindow.BMInvoiceList}catch(_){return null}}],
             quotation:['↓ Export jobs','The jobs in the list (its search and status), as a CSV for Excel',()=>{
               try{const f=document.getElementById('quotationFrame');const lib=f&&f.contentWindow&&f.contentWindow.BMQuotationLibrary;
                 return lib&&{exportCsv(){const r=lib.exportCsv()||{};if(typeof window.toast==='function')window.toast(r.count?r.count+' job'+(r.count===1?'':'s')+' exported':'No job to export')}}}
               catch(_){return null}}]};
  const TABLE=new Set(['journey','insights','table']);   // 1D21: not on the Excel Import Center, which has no filters of its own
  const view=()=>(document.body&&document.body.dataset.bmView)||'journey';
  function paint(){
    const b=document.getElementById('exportBtn');if(!b)return;
    if(b.dataset.bmLabel==null)b.dataset.bmLabel=b.textContent;
    const v=view(),own=OWN[v];
    b.hidden=!(own||TABLE.has(v));
    const label=own?own[0]:b.dataset.bmLabel;if(b.textContent!==label)b.textContent=label;
    b.title=own?own[1]:'The records that match the filters, as a CSV for Excel';
  }
  document.addEventListener('click',e=>{
    const b=e.target&&e.target.closest&&e.target.closest('#exportBtn');if(!b)return;
    const own=OWN[view()];if(!own)return;                 // the data table's own export runs as before
    e.preventDefault();e.stopPropagation();
    const mod=own[2]();if(mod&&typeof mod.exportCsv==='function')mod.exportCsv();
    else if(typeof window.toast==='function')window.toast('Still loading — try again in a moment');
  },true);
  function start(){
    const st=document.createElement('style');st.textContent='html body #exportBtn[hidden]{display:none!important}';document.head.append(st);
    paint();new MutationObserver(paint).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
