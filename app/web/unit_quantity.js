/* BoilerMech fee-line analysis. Non-destructive: never writes back or changes source amounts, source UOM or quantities. */
(()=>{'use strict';
const $=id=>document.getElementById(id), E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
if(typeof RECORDS==='undefined'||typeof matches!=='function'||typeof render!=='function')return;
const money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const validQ=r=>r.quantity!==null&&r.quantity!==undefined&&r.quantity!==''&&Number.isFinite(Number(r.quantity))&&Number(r.quantity)>0&&!!String(r.uom||'').trim()&&!/^(SST|TAX)(\b|\s)/i.test(String(r.description||''))&&r.code!=='04I';
const equipment=s=>{const a=String(s||'').toUpperCase().replace(/[’‘]/g,"'").replace(/\s+/g,'');if(/40(?:'|FT|FEET)?(?:HC|HQ|HIGHCUBE)/.test(a)||/40HC/.test(a))return '40HC';if(/40(?:'|FT)?(?:FR|FLATRACK)/.test(a)||/40FR/.test(a))return '40FR';if(/20(?:'|FT)?(?:GP|GPOG)/.test(a)||/20GP/.test(a))return '20GP';if(/20(?:'|FT)?(?:DG|GPDG)/.test(a)||/20DG/.test(a))return '20DG';return ''};
const containerUnits=new Set(['40HC','40FR','20GP','20DG']);
// 1D21: the lorry written in the fee itself ("Transportation 20T 40ft …" → 20T/40FT); the card said "Equipment not stated"
const lorrySeen=new WeakMap();
const lorry=r=>{const key=String(r.description||'')+'|'+String(r.container||''),was=lorrySeen.get(r);if(was&&was[0]===key)return was[1];let out='';
 try{if(typeof bmSpecCategories==='function'){const own=bmSpecCategories({container:r.container}),c=own.tons.size||[...own.size].some(x=>/FT$/.test(x))?own:bmSpecCategories({description:r.description}),t=[...c.tons],f=[...c.size].filter(x=>/FT$/.test(x));   // typed in the box for the lorry: that, not the fee's name
  out=t.length===1&&f.length<2?t[0]+(f[0]?'/'+f[0]:''):!t.length&&f.length===1&&/\b(?:lorry|truck|trailer|transport\w*|haulage|delivery|low\s*loader)\b/i.test(r.description||'')?f[0]:''}}catch(_){out=''}
 lorrySeen.set(r,[key,out]);return out};
function enrich(){
 const grouped=new Map();for(const r of RECORDS){const key=[r.shipment||'',r.invoiceRef||'',r.supplier||'',r.basis||''].join('\u241f');if(!grouped.has(key))grouped.set(key,[]);grouped.get(key).push(r)}
 let explicit=0,contextual=0,mixed=0,unknown=0;
 for(const rows of grouped.values()){
  const known=new Set();for(const r of rows){const type=equipment(r.sourceContainerOriginal||r.container)||equipment(r.description)||equipment(r.uom);if(type)known.add(type)}
  const context=[...known].sort().join(' + ');
  for(const r of rows){
   const direct=equipment(r.sourceContainerOriginal||r.container)||equipment(r.description)||equipment(r.uom)||((!r.equipmentDisplay||r.equipmentEvidence==='UNKNOWN')?lorry(r):'');
   if(!r.equipmentDisplay || r.equipmentEvidence==='UNKNOWN'){
    if(direct){r.equipmentDisplay=direct;r.equipmentEvidence='EXPLICIT_FEE'}
    else if(known.size===1){r.equipmentDisplay=context;r.equipmentEvidence='SAME_INVOICE_CONTEXT'}
    else if(known.size>1){r.equipmentDisplay=context;r.equipmentEvidence='MIXED_INVOICE_CONTEXT'}
    else {r.equipmentDisplay='Equipment not stated';r.equipmentEvidence='UNKNOWN'}   // 1D21: "Not verified" on the card read as if the fee itself was not verified
   }
   r.bmEquipment=r.equipmentDisplay;
   r.bmEquipmentStatus=r.equipmentEvidence==='SAME_INVOICE_CONTEXT'?'same-invoice':r.equipmentEvidence==='MIXED_INVOICE_CONTEXT'?'mixed':r.equipmentEvidence==='EXPLICIT_FEE'?'explicit':'unconfirmed';
   if(r.bmEquipmentStatus==='explicit')explicit++;else if(r.bmEquipmentStatus==='same-invoice')contextual++;else if(r.bmEquipmentStatus==='mixed')mixed++;else unknown++;
  }
 }
 return {explicit,contextual,mixed,unknown};
}
let audit=enrich();
const quantities=[...new Set(RECORDS.filter(validQ).map(r=>Number(r.quantity)).filter(n=>Number.isInteger(n)&&n>0))].sort((a,b)=>a-b);
const qty=$('bmQtyExact');for(const n of quantities)qty.add(new Option(String(n)+' units',String(n)));
const uoms=[...new Set(RECORDS.map(r=>String(r.uom||'').trim()).filter(Boolean))].sort();for(const u of uoms)$('bmChargeUom').add(new Option(u,u));
function applyQty(r){const q=Number(r.quantity),yes=validQ(r),val=qty.value;
 if(val==='unknown'&&yes)return false;
 if(val&&val!=='unknown'&&(!yes||q!==Number(val)))return false;
 if($('bmQtyMin').value!==''&&(!yes||q<Number($('bmQtyMin').value)))return false;
 if($('bmQtyMax').value!==''&&(!yes||q>Number($('bmQtyMax').value)))return false;
 if($('bmChargeUom').value&&String(r.uom||'').trim()!==$('bmChargeUom').value)return false;
 return true;
}
const previousMatches=matches;
matches=function(r,ignoreStage=false){return previousMatches(r,ignoreStage)&&applyQty(r)};
for(const id of ['bmQtyExact','bmQtyMin','bmQtyMax','bmChargeUom','bmPriceMode'])$(id).addEventListener('input',()=>{if(typeof S!=='undefined')S.limits={};render();refreshInsights()});
// Original reset() is referenced by various controls and HTML event handlers.
const priorReset=reset;
reset=function(){for(const id of ['bmQtyExact','bmQtyMin','bmQtyMax','bmChargeUom'])$(id).value='';$('bmPriceMode').value='both';return priorReset()};
for(const id of ['resetBtn','resetTop','emptyReset'])$(id)?.addEventListener('click',()=>{for(const k of ['bmQtyExact','bmQtyMin','bmQtyMax','bmChargeUom'])$(k).value='';$('bmPriceMode').value='both';refreshInsights()});
const view=$('insightsView');if(!view)return;
const box=document.createElement('section');
box.className='bm-insight-box bm-insight-filters';
box.setAttribute('aria-label','Insight filters');
box.innerHTML=`<div class="bm-insight-section-head"><h3>Filters</h3><button id="bmInsightClear" type="button">Reset filters</button></div>
<div class="bm-insight-controls">
<label class="bm-v1c-hidden" hidden>Source<select id="bmInsightBasis"><option value="ACTUAL">Actual invoices</option></select></label>
<label>Chart metric<select id="analysisMetric"><option value="auto">Auto</option><option value="money">NET RM</option><option value="count">Fee count</option></select></label>
<label>Supplier<select id="bmInsightSupplier"><option value="">All suppliers</option></select></label>
<label>Stage<select id="bmInsightStage"><option value="">All stages</option></select></label>
<label>Fee type<select id="bmInsightFee"><option value="">All fees</option></select></label>
<label>Month<select id="bmInsightMonth"><option value="">All months</option></select></label>
<label>Project / invoice<input id="bmInsightSearch" type="search" placeholder="Search project or invoice"></label>
</div>
<details class="bm-insight-more"><summary>More filters</summary>
<div class="bm-insight-controls">
<label>Period<select id="bmInsightPeriod"><option value="all">All dates</option><option value="dates">Date range</option></select></label>
<label>From date<input id="bmInsightFrom" type="date"></label>
<label>To date<input id="bmInsightTo" type="date"></label>
<label>Origin<select id="bmInsightOrigin"><option value="">All origins</option></select></label>
<label>Destination<select id="bmInsightDestination"><option value="">All destinations</option></select></label>
<label>Equipment<select id="bmInsightEquipment"><option value="">All equipment types</option></select></label>
<label>Lorry tonnage (T)<select id="bmInsightTonnage"><option value="">All tonnages</option></select></label>
<label>Lorry length (FT)<select id="bmInsightLorryFt"><option value="">All lengths</option></select></label>
<label>Fee keyword<input id="bmInsightKeyword" type="search" placeholder="e.g. THC, B/L"></label>
</div></details>`;
const detail=document.createElement('details');
detail.className='bm-insight-box bm-insight-register';
detail.innerHTML=`<summary>Fee details <span id="bmInsightStatus"></span></summary><div class="bm-insight-register-actions"><button id="bmInsightExport" type="button">Export CSV</button></div><div class="bm-kpis" id="bmInsightKpis"></div><div class="bm-unit-table-wrap"><table class="bm-unit-table"><thead><tr><th>Project / Invoice</th><th>Supplier / Stage</th><th>Fee description</th><th>Container / lorry</th><th>Quantity &amp; unit</th><th>Total NET</th><th>NET per unit</th><th>Evidence</th></tr></thead><tbody id="bmInsightRows"></tbody></table></div><div class="bm-insight-pager" id="bmInsightPager"><span id="bmInsightPageInfo" aria-live="polite"></span><div><button type="button" id="bmInsightPrev">Previous</button><button type="button" id="bmInsightNext">Next</button></div></div>`;
const trend=document.createElement('section');
trend.className='bm-insight-trends';
trend.setAttribute('aria-label','Cost charts');
trend.innerHTML=`<div class="viz-card bm-month-card"><h3>Monthly NET trend</h3>
<div class="bm-v49-chart-controls"><label>Monthly metric<select id="bmMonthlyMetric"><option value="total">NET total</option><option value="avgline">NET per fee line</option><option value="unit">NET per billing unit</option></select></label></div>
<div id="bmMonthlyMetricNote" role="status"></div>
<div id="bmMonthTotals"></div><div id="bmLanePointDetail" class="bm-v43-point-detail bm-v49-month-detail"></div></div>`;
const analytics=view.querySelector('.bm-insight-dashboard');
analytics.insertBefore(box,$('finMetrics'));
analytics.insertBefore(trend,$('bmInsightStageCard'));
trend.prepend($('bmInsightStageCard'));
analytics.append(detail);
$('analysisMetric').addEventListener('change',e=>{selectedAnalysisMetric=e.target.value;renderFinance()});
const anchorPanel=$('bmAnchorInsights');if(anchorPanel)anchorPanel.remove();
for(const [k,v] of Object.entries(typeof STAGE_NAMES==='object'?STAGE_NAMES:{}))$('bmInsightStage').add(new Option(k+' '+v,k));
for(const [k,v] of Object.entries(typeof SERVICES==='object'?SERVICES:{}))$('bmInsightFee').add(new Option(k+' · '+v,k));
// 1D21: the records arrive after this script (and new ones with every approved invoice) — the list stayed at "All suppliers"
function updateSupplierOptions(){const sel=$('bmInsightSupplier');if(!sel)return;const old=sel.value,have=[...new Set(RECORDS.map(r=>String(r.supplier||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b));
 if(old&&!have.includes(old))have.push(old);if([...sel.options].slice(1).map(o=>o.value).join('\n')===have.join('\n'))return;
 while(sel.options.length>1)sel.remove(1);for(const v of have)sel.add(new Option(v,v));sel.value=old}
updateSupplierOptions();
// Origin and destination refer to each fee line's actual stored route, not the inferred invoice label.
const routeOptions={bmInsightOrigin:'origin',bmInsightDestination:'dest',bmInsightEquipment:'equipmentDisplay'};
function updateRouteOptions(){
 for(const [id,key] of Object.entries(routeOptions)){
  const sel=$(id),old=sel.value,seen=new Set([...sel.options].map(o=>o.value));
  for(const v of [...new Set(RECORDS.map(r=>String(r[key]||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b))){
   if(!seen.has(v)){sel.add(new Option(v,v));seen.add(v)}
  }
  if(old)sel.value=old;
 }
}
updateRouteOptions();
function updateLorryOptions(){for(const [id,key] of [['bmInsightTonnage','tons'],['bmInsightLorryFt','size']]){const sel=$(id),old=sel.value,values=new Set();for(const row of RECORDS){if(typeof bmSpecCategories==='function'){for(const val of bmSpecCategories(row)[key]||[])if(key==='tons'?/\d+(?:\.\d+)?T$/i.test(val):/FT$/i.test(val))values.add(val)}}for(const val of [...values].sort((a,b)=>parseFloat(a)-parseFloat(b)))if(![...sel.options].some(o=>o.value===val))sel.add(new Option(val,val));sel.value=old}}
updateLorryOptions();
// V164B: quick month filter — sets the date range to one calendar month.
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function monthRange(m){const [y,mo]=m.split('-').map(Number);const last=new Date(Date.UTC(y,mo,0)).getUTCDate();return [m+'-01',m+'-'+String(last).padStart(2,'0')]}
function updateMonthOptions(){const sel=$('bmInsightMonth');if(!sel)return;const old=sel.value,set=new Set();for(const r of RECORDS){const d=String(r.invoiceDate||'');if(/^\d{4}-\d{2}/.test(d))set.add(d.slice(0,7))}
 if(old)set.add(old);while(sel.options.length>1)sel.remove(1);for(const m of [...set].sort().reverse()){const [y,mo]=m.split('-');sel.add(new Option(`${MONTHS[Number(mo)-1]||mo} ${y}`,m))}sel.value=old&&set.has(old)?old:''}
function syncMonthFromRange(){const sel=$('bmInsightMonth');if(!sel)return;const a=$('bmInsightFrom').value,b=$('bmInsightTo').value;let v='';
 if($('bmInsightPeriod').value==='dates'&&a&&b&&a.slice(0,7)===b.slice(0,7)){const [f,t]=monthRange(a.slice(0,7));if(a===f&&b===t)v=a.slice(0,7)}
 if(v&&![...sel.options].some(o=>o.value===v))updateMonthOptions();sel.value=[...sel.options].some(o=>o.value===v)?v:''}
updateMonthOptions();
const feeKind=(r)=>String(r.code||r.service||r.description||'').trim();
const feeLabel=(r)=>{const code=String(r.code||'').trim(),service=String(r.service||'').trim(),desc=String(r.description||'').trim();
 return code&&service?`${code} · ${service}`:code||service||desc||'Fee not recorded';
};
function laneFeeKeywordMatch(r,keyword){const q=String(keyword||'').trim().toLowerCase();if(!q)return true;return [r.description,r.service,r.code].some(v=>String(v||'').toLowerCase().includes(q));}
let current=[];let insightPage=0;const INSIGHT_PAGE_SIZE=100;let activeMonthSeries=[],activeMonthMetricLabel='';
const dateMatch=r=>{const mode=$('bmInsightPeriod').value,d=String(r.invoiceDate||''),m=/^\d{4}-\d{2}/.test(d)?d.slice(0,7):'';
 if(mode==='all')return true;if(!m)return false;
 const a=$('bmInsightFrom').value,b=$('bmInsightTo').value;return !!(a||b)&&(!a||d>=a)&&(!b||d<=b)};
const validCost=r=>!r.excludeOperationalCost&&r.netRM!==null&&r.netRM!==''&&r.netRM!==undefined&&Number.isFinite(Number(r.netRM)); // V139B: credit notes (negative NET) reduce the total instead of being dropped
function insightMatches(r){
 const search=$('bmInsightSearch').value.trim().toLowerCase(),keyword=$('bmInsightKeyword').value.trim().toLowerCase();
 return r.basis===$('bmInsightBasis').value && dateMatch(r)
 && (!$('bmInsightStage').value||r.stage===$('bmInsightStage').value)
 && (!$('bmInsightFee').value||r.code===$('bmInsightFee').value)
 && (!$('bmInsightSupplier').value||r.supplier===$('bmInsightSupplier').value)
 && (!$('bmInsightOrigin').value||String(r.origin||'').trim()===$('bmInsightOrigin').value)
 && (!$('bmInsightDestination').value||String(r.dest||'').trim()===$('bmInsightDestination').value)
 && (!$('bmInsightTonnage').value||(typeof bmSpecCategories==='function'&&bmSpecCategories(r).tons.has($('bmInsightTonnage').value)))
 && (!$('bmInsightLorryFt').value||(typeof bmSpecCategories==='function'&&bmSpecCategories(r).size.has($('bmInsightLorryFt').value)))
 && (!$('bmInsightEquipment').value||String(r.equipmentDisplay||'').trim()===$('bmInsightEquipment').value)
 && (!keyword||String(r.code||'').toLowerCase()===keyword||(typeof bmFeeExactMatch==='function' ? bmFeeExactMatch(r,keyword) : String(r.description||'').toLowerCase().includes(keyword))) /* V164D: a fee code (e.g. 04A) also matches */
 && tm([r.shipment,r.projectNo,r.invoiceRef,r.description,r.container,r.supplier,r.origin,r.dest],search);
}
/* 1C89: a comma is the next thing looked for ("sample co, j-12") — every part must be found; the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
// The financial charts use the exact same fee-line filters as this table.
// Global workspace filters remain separate and continue to apply to all views.
window.bmInsightMatches=insightMatches;
function scope(){return RECORDS.filter(r=>matches(r)&&insightMatches(r))}
function csvExport(rows){const str='\ufeff'+rows.map(row=>row.map(v=>'"'+(v=>/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v)(String(v??'')).replaceAll('"','""')+'"').join(',')).join('\r\n');const url=URL.createObjectURL(new Blob([str],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='BoilerMech_Fee_Unit_Analysis.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1200)}
const nice=r=>String(r.description||r.service||'Unknown fee').trim().replace(/\s+/g,' ');
const groups=rows=>{const m=new Map();for(const r of rows){if(!validCost(r))continue;const k=[r.shipment,r.invoiceRef,r.supplier,r.basis,r.code,nice(r).toUpperCase(),r.equipmentDisplay||r.bmEquipment,r.uom].join('\u241f');if(!m.has(k))m.set(k,{r,fee:nice(r),qty:0,ok:true,total:0,lines:0});const g=m.get(k);g.total+=Number(r.netRM);g.lines++;if(validQ(r))g.qty+=Number(r.quantity);else g.ok=false}return [...m.values()].sort((a,b)=>b.total-a.total)};
const calcUnit=g=>g.ok&&g.qty>0?g.total/g.qty:null;
function renderInsightPage(){
 const pages=Math.max(1,Math.ceil(current.length/INSIGHT_PAGE_SIZE));
 insightPage=Math.max(0,Math.min(insightPage,pages-1));
 const start=insightPage*INSIGHT_PAGE_SIZE,shown=current.slice(start,start+INSIGHT_PAGE_SIZE);
 $('bmInsightRows').innerHTML=shown.map(g=>{const r=g.r,u=calcUnit(g),context=r.bmEquipmentStatus==='same-invoice'?'from the same invoice':r.bmEquipmentStatus==='mixed'?'mixed types, check the line':r.bmEquipmentStatus==='explicit'?'stated on this fee line':'';return `<tr><td>${E(r.shipment)}<small>${E(r.invoiceRef||'No invoice number')}</small></td><td>${E(r.supplier)}<small>Stage ${E(r.stage)} · ${E(r.basis)}</small></td><td>${E(g.fee)}<small>${E(r.code)}</small></td><td>${E(r.equipmentDisplay||r.bmEquipment||'Not verified')}<small>${E(context)}</small></td><td>${g.ok?E(String(g.qty)):'Unverified'} ${E(r.uom||'')}<small>${g.lines} fee line${g.lines===1?'':'s'}</small></td><td>RM ${money(g.total)}</td><td><strong>${u===null?'Not verified':'RM '+money(u)}</strong><small>${u===null?'Missing / invalid billing quantity':'per '+E(r.uom)}</small></td><td><small>${E(r.sourceDocument||r.source||'Source not listed')}</small></td></tr>`}).join('')||'<tr><td colspan="8">No matching priced fee lines. Change your filters.</td></tr>';
 $('bmInsightPageInfo').textContent=current.length?`Showing ${start+1}–${Math.min(start+INSIGHT_PAGE_SIZE,current.length)} of ${current.length} fee groups · Page ${insightPage+1}/${pages}`:'No matching fee groups';
 $('bmInsightPrev').disabled=insightPage===0;$('bmInsightNext').disabled=insightPage>=pages-1;
}
$('bmInsightPrev').addEventListener('click',()=>{if(insightPage>0){insightPage--;renderInsightPage()}});
$('bmInsightNext').addEventListener('click',()=>{if((insightPage+1)*INSIGHT_PAGE_SIZE<current.length){insightPage++;renderInsightPage()}});
function refreshInsights(){if(!$('bmInsightRows'))return;
 const src=scope(),all=src.filter(validCost),grouped=groups(src);current=grouped;
 const total=all.reduce((a,r)=>a+Number(r.netRM),0),priced=grouped.filter(g=>calcUnit(g)!==null).length;
 $('bmInsightStatus').textContent=grouped.length.toLocaleString('en-MY')+' groups';
 $('bmInsightKpis').innerHTML=`<div>Selected NET total<b>RM ${money(total)}</b></div><div>Fee lines<b>${all.length}</b></div><div>Unit prices available<b>${priced} / ${grouped.length}</b></div><div>Size taken from the same invoice<b>${src.filter(r=>r.bmEquipmentStatus==='same-invoice').length}</b></div>`;
 renderInsightPage();
 const dated=all.filter(r=>/^\d{4}-\d{2}/.test(String(r.invoiceDate||'')));
 const months=[...new Set(dated.map(r=>String(r.invoiceDate).slice(0,7)))].sort();
 const series=months.map(month=>{const records=dated.filter(r=>String(r.invoiceDate).slice(0,7)===month);const net=records.reduce((a,r)=>a+Number(r.netRM),0);return {month,records,lines:records.length,net,avg:records.length?net/records.length:0};});
 // 1D21: a month without a fee stands in its place (January next to June looked like one step); its total is 0, an average has none
 if(months.length>1){const all60=[];let [y,m]=months[0].split('-').map(Number);const end=months[months.length-1];for(let n=0;n<61;n++){const k=`${y}-${String(m).padStart(2,'0')}`;all60.push(series.find(x=>x.month===k)||{month:k,records:[],lines:0,net:0,avg:null,gap:true});if(k>=end)break;m++;if(m>12){m=1;y++}}
  if(all60[all60.length-1].month===end)series.splice(0,series.length,...all60)}
 const metric=$('bmMonthlyMetric').value,documentedUoms=[...new Set(all.filter(validQ).map(r=>String(r.uom||'').trim()).filter(Boolean))];
 const oneUom=documentedUoms.length===1?documentedUoms[0]:'';
 const metricLabel=metric==='total'?'Monthly NET total':metric==='avgline'?'Average NET per fee line':`NET per ${oneUom||'documented billing unit'}`;
 activeMonthSeries=series;activeMonthMetricLabel=metricLabel;
 const info=$('bmMonthlyMetricNote');
 info.textContent=metric==='unit'&&series.length&&!oneUom?'Select fees with one billing unit.':'';
 const points=series.map(m=>{const same=m.records.filter(r=>oneUom&&String(r.uom||'').trim()===oneUom&&validQ(r));const units=same.reduce((a,r)=>a+Number(r.quantity),0);return {...m,value:metric==='total'?m.net:metric==='avgline'?m.avg:oneUom&&units>0?same.reduce((a,r)=>a+Number(r.netRM),0)/units:null};});
 if(!series.length||metric==='unit'&&!oneUom){
  $('bmMonthTotals').innerHTML=series.length?'':'<div class="bm-graph-empty">No matching dated fees.</div>';
  renderLanePointDetail(null,'');
 }
 else{
  // Reuse the same chart geometry, grid, axis and markers as the existing
  // Cost movement across months chart. Keep only the monthly drilldown behavior.
  const W=680,H=330,L=94,R=18,T=25,B=58,plotW=W-L-R,plotH=H-T-B;
  const vmax=Math.max(1,...points.map(p=>p.value??0)),vmin=Math.min(0,...points.map(p=>p.value??0));
  const x=i=>L+(points.length===1?plotW/2:i*plotW/(points.length-1));
  const y=v=>T+plotH-((v-vmin)/(vmax-vmin))*plotH;
  const ticks=Array.from({length:5},(_,i)=>{const Y=T+plotH-i*plotH/4;return `<line x1="${L}" x2="${W-R}" y1="${Y}" y2="${Y}" stroke="#6d8597" stroke-opacity=".45"/><text x="${L-13}" y="${Y+5}" fill="#dcedf7" font-size="14" font-weight="700" text-anchor="end">${Math.round(vmin+(vmax-vmin)*i/4).toLocaleString('en-MY')}</text>`}).join('');
  let paths=[],segment=[];for(let i=0;i<points.length;i++){const v=points[i].value;if(v===null){if(segment.length)paths.push(segment.join(' '));segment=[];}else segment.push(`${segment.length?'L':'M'} ${x(i)} ${y(v)}`);}if(segment.length)paths.push(segment.join(' '));
  const marks=points.map((p,i)=>p.value===null||p.gap?'':`<circle class="trend-dot bm-v49-month-point" data-month="${E(p.month)}" tabindex="0" role="button" aria-label="View details for ${E(p.month)}" cx="${x(i)}" cy="${y(p.value)}" r="5" fill="#3b6fe0" stroke="#a9c3f8" stroke-width="1.5"><title>${E(p.month)} | RM ${money(p.value)} | ${p.lines} fee lines</title></circle>`).join('');
  const labels=points.map((p,i)=>points.length<=12||i%Math.ceil(points.length/10)===0?`<text x="${x(i)}" y="${H-25}" fill="#dcedf7" font-size="13" font-weight="700" text-anchor="middle">${E(p.month.slice(2))}</text>`:'').join('');
  $('bmMonthTotals').innerHTML=`<div class="bm-month-graph"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Interactive monthly net trend" preserveAspectRatio="xMidYMid meet"><defs><linearGradient id="bmMonthArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--c-cobalt,#3b6fe0)" stop-opacity=".24"/><stop offset="1" style="stop-color:var(--c-cobalt,#3b6fe0)" stop-opacity="0"/></linearGradient></defs>${ticks}${paths.map(d=>{const xs=[...d.matchAll(/[ML] ([\d.]+) /g)].map(m=>m[1]);return xs.length>1?`<path d="${d} L ${xs[xs.length-1]} ${y(0)} L ${xs[0]} ${y(0)} Z" fill="url(#bmMonthArea)" stroke="none"/>`:''}).join('')}${paths.map(d=>`<path d="${d}" style="stroke:var(--c-cobalt,#3b6fe0)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" fill="none"/>`).join('')}${marks}${labels}</svg></div>`;
  // Stable delegated listener below survives SVG redraws and filter changes.
  const opened=$('bmLanePointDetail')?.dataset.openMonth;if(opened){const hit=series.find(p=>p.month===opened);renderLanePointDetail(hit||null,metricLabel);}
 }
 if(typeof renderFinance==='function')renderFinance();
}
// Event delegation is attached once to the stable plot container, not to temporary SVG nodes.
$('bmMonthTotals').addEventListener('click',e=>{const node=e.target.closest?.('[data-month]');if(!node)return;const m=activeMonthSeries.find(p=>p.month===node.dataset.month);if(m)renderLanePointDetail(m,activeMonthMetricLabel)});
$('bmMonthTotals').addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;const node=e.target.closest?.('[data-month]');if(!node)return;e.preventDefault();const m=activeMonthSeries.find(p=>p.month===node.dataset.month);if(m)renderLanePointDetail(m,activeMonthMetricLabel)});
// Consolidated month drilldown, shared with the existing Fee Detail drawer.
function renderLanePointDetail(monthPack,metricLabel){
 const host=$('bmLanePointDetail');if(!host)return;
 if(!monthPack){host.innerHTML='';delete host.dataset.openMonth;return;}host.dataset.openMonth=monthPack.month;
 const records=monthPack.records.slice().sort((a,b)=>(Number(b.netRM)||0)-(Number(a.netRM)||0));
 const rows=records.map(r=>{
  const id=Number(r.id),open=Number.isFinite(id)&&id>0?`<button type="button" class="bm-v48-open-detail" data-fee="${id}" aria-label="Open original fee details">Details</button>`:'<span>Unavailable</span>';
  return `<tr><td><strong>${E(r.projectNo||r.shipment||'Not recorded')}</strong><small>${E(r.invoiceRef||'Invoice not recorded')}</small></td><td>${E(r.supplier||'Not recorded')}<small>${E(r.origin||'')} → ${E(r.dest||'')}</small></td><td>${E(r.description||r.service||'Not recorded')}</td><td>${validQ(r)?`${money(Number(r.quantity))} ${E(r.uom||'')}`:'Not documented'}</td><td class="bm-v48-amount">RM ${money(Number(r.netRM)||0)}</td><td>${open}</td></tr>`;
 }).join('');
 host.innerHTML=`<div class="bm-v43-point-card"><div class="bm-v43-point-head"><div><h4>${E(monthPack.month)} · Fee details</h4><p>${E(metricLabel)} · ${monthPack.lines} fee lines · RM ${money(monthPack.net)} total</p></div><button type="button" id="bmLanePointClose">Close</button></div><div class="bm-v43-point-table"><table><colgroup><col style="width:17%"><col style="width:25%"><col style="width:28%"><col style="width:12%"><col style="width:11%"><col style="width:7%"></colgroup><thead><tr><th>Project / Invoice</th><th>Supplier / Route</th><th>Fee description</th><th>Quantity</th><th>NET</th><th>Details</th></tr></thead><tbody>${rows||'<tr><td colspan="6">No fee records found.</td></tr>'}</tbody></table></div></div>`;
 $('bmLanePointClose')?.addEventListener('click',()=>{host.innerHTML='';delete host.dataset.openMonth});
 // Details buttons reuse the document-level data-fee handler and original Audited Fee Source Detail drawer.
}

function laneChoices(){} // Compatibility hook for refreshed fee data.
function renderLaneTrend(){} // Monthly analysis is now rendered by refreshInsights().
$('bmMonthlyMetric').addEventListener('change',refreshInsights);

const insightIds=['bmInsightMonth','bmInsightPeriod','bmInsightFrom','bmInsightTo','bmInsightStage','bmInsightFee','bmInsightSupplier','bmInsightOrigin','bmInsightDestination','bmInsightEquipment','bmInsightTonnage','bmInsightLorryFt','bmInsightKeyword','bmInsightSearch','bmInsightBasis'];
function applyInsightChange(e){
 insightPage=0;
 const id=e?.target?.id||'';
 if((id==='bmInsightFrom'||id==='bmInsightTo')&&($('bmInsightFrom').value||$('bmInsightTo').value))$('bmInsightPeriod').value='dates';
 if(id==='bmInsightMonth'){const m=$('bmInsightMonth').value;if(m){const [f,t]=monthRange(m);$('bmInsightFrom').value=f;$('bmInsightTo').value=t;$('bmInsightPeriod').value='dates'}else{$('bmInsightFrom').value='';$('bmInsightTo').value='';$('bmInsightPeriod').value='all'}}
 else if(id==='bmInsightFrom'||id==='bmInsightTo'||id==='bmInsightPeriod')syncMonthFromRange();
 refreshInsights();renderLaneTrend();
}
let insightInputTimer=null;
for(const id of insightIds){
 const control=$(id);
 // Select/date updates should render once on change, not twice on input+change.
 if(control.matches('select,input[type="date"],input[type="month"]')){
  control.addEventListener('change',applyInsightChange);
 }else if(control.type==='search'){
  control.addEventListener('input',e=>{clearTimeout(insightInputTimer);insightInputTimer=setTimeout(()=>applyInsightChange(e),200)});
  control.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();clearTimeout(insightInputTimer);applyInsightChange(e)}});
 }else control.addEventListener('input',applyInsightChange);
}

$('bmInsightClear').addEventListener('click',()=>{insightPage=0;clearTimeout(insightInputTimer);for(const id of ['bmInsightMonth','bmInsightPeriod','bmInsightStage','bmInsightFee','bmInsightSupplier','bmInsightOrigin','bmInsightDestination','bmInsightEquipment','bmInsightTonnage','bmInsightLorryFt'])$(id).value=id==='bmInsightPeriod'?'all':'';for(const id of ['bmInsightFrom','bmInsightTo','bmInsightSearch','bmInsightKeyword'])$(id).value='';$('bmInsightBasis').value='ACTUAL';$('analysisMetric').value=selectedAnalysisMetric='auto';refreshInsights();renderLaneTrend()});
$('bmInsightExport').addEventListener('click',()=>csvExport([['Project','Invoice','Supplier','Stage','Fee code','Fee description','Equipment context','Basis','Fee lines','Quantity','UOM','NET total RM','NET per unit RM','Equipment evidence'],...current.map(g=>{const r=g.r;return [r.shipment,r.invoiceRef,r.supplier,r.stage,r.code,g.fee,r.bmEquipment,r.basis,g.lines,g.ok?g.qty:'',r.uom,g.total.toFixed(2),calcUnit(g)===null?'':calcUnit(g).toFixed(2),r.bmEquipmentStatus]})]));
// New inserts / edits should re-derive context on render, without altering historical charges.
const oldRender=render;render=function(){audit=enrich();updateMonthOptions();
 const previousQ=qty.value,previousU=$('bmChargeUom').value;
 for(const n of [...new Set(RECORDS.filter(validQ).map(r=>Number(r.quantity)).filter(n=>Number.isInteger(n)&&n>0))].sort((a,b)=>a-b))if(![...qty.options].some(o=>o.value===String(n)))qty.add(new Option(String(n)+' units',String(n)));
 for(const u of [...new Set(RECORDS.map(r=>String(r.uom||'').trim()).filter(Boolean))])if(![...$('bmChargeUom').options].some(o=>o.value===u))$('bmChargeUom').add(new Option(u,u));
 if(previousQ)qty.value=previousQ;if(previousU)$('bmChargeUom').value=previousU;
 updateSupplierOptions();updateRouteOptions();updateLorryOptions();const result=oldRender();refreshInsights();laneChoices();renderLaneTrend();return result};
window.BM_UNIT_AUDIT=()=>({...audit});
refreshInsights();render();
})();
