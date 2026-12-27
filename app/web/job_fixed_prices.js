/* BoilerMech 1D16 — the fixed prices of Quote Data inside a job: "+ Fumigation", "+ Insurance" and "+ Other" show the saved
   prices of that service with the quantity worked out from the job; Add puts the supplier, price, quantity and unit on the
   line. Start a job lists them beside the fees. The prices are read once a minute at most. window.BMFixedPrices */
(function(){'use strict';
const C=window.BMFixedCalc;
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const RM=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});
const S={list:[],at:0,p:null};
function load(force){if(!force&&S.at&&Date.now()-S.at<60000)return Promise.resolve(S.list);if(S.p)return S.p;
 S.p=fetch('/api/quotation-fixed-prices',{credentials:'same-origin',cache:'no-store'}).then(r=>r.ok?r.json():{prices:null}).then(d=>{if(d.prices){S.list=d.prices;S.at=Date.now()}return S.list}).catch(()=>S.list).finally(()=>{S.p=null});return S.p}
const byId=id=>S.list.find(x=>x.id===id)||null;
const has=kind=>S.list.some(x=>!kind||x.kind===kind);
const per=x=>`RM ${RM(x.rate)} per ${C.words(x.unit)}`;
const rowsOf=(kind,job)=>C.forJob(S.list,kind,job);
/** how many of it the job has (a price per 40ft does not count a 40HC the same supplier has its own price for) */
const count=(x,job)=>C.quantity(C.unitOf(x),job,C.ownSizes(x,S.list));
/** 1D22 · the first ones shown: not the container sizes this job does not have, nor what has ended, while there are others */
const first=(L,n)=>{const F=L.filter(x=>!x.n.none&&!x.expired);return (F.length?F:L).slice(0,n)};
/** the list under the buttons of the block */
function pickHtml(kind,job,qty,all){const L=rowsOf(kind,job),show=all?L:first(L,8);const what=kind==='Other service'?'other service':kind.toLowerCase();
 return `<div class="fx-pick" role="group" aria-label="Fixed prices for ${esc(what)}"><div class="fx-pick-head"><b>Fixed prices · ${esc(what)}</b><button type="button" data-fx-own="${esc(kind)}">Type it myself</button><button type="button" class="qx-svc-x" data-fx-close aria-label="Close the fixed prices">×</button></div>
  <ul>${show.map(x=>{const q=qty&&qty[x.id]!==undefined?qty[x.id]:x.n.qty;const a=Number(String(q).replace(/,/g,''))*x.rate;
   return `<li class="${x.expired?'old':''}"><span class="fx-what"><b>${esc(x.name)}</b><small>${esc(x.supplier)}${x.note?' · '+esc(x.note):''}${x.expired?' · ended '+esc(x.validUntil):''}</small></span>
    <span class="fx-rate"><b>RM ${RM(x.rate)}</b><small>per ${esc(C.words(x.unit))}</small></span>
    <label class="fx-qty"><small>${esc(x.n.ask||x.n.from||'Quantity')}</small><input data-fx-qty="${esc(x.id)}" inputmode="decimal" value="${esc(q)}" placeholder="QTY" aria-label="Quantity of ${esc(x.name)}, ${esc(x.supplier)}"></label>
    <span class="fx-amt" data-fx-amt="${esc(x.id)}">${a>0?'RM '+RM(Math.round(a*100)/100):'—'}</span>
    <button type="button" class="primary" data-fx-add="${esc(x.id)}">Add</button></li>`}).join('')}</ul>
  ${show.length<L.length?`<button type="button" class="fx-more" data-fx-all>Show all ${L.length}</button>`:''}</div>`}
/** the ticks in Start a job, step 5 */
function tickHtml(job,ticked,all,skip){const L=rowsOf('',job).filter(x=>x.kind!=='Forwarder fee'&&(!skip||x.kind!==skip)&&(!x.expired||ticked.has(x.id)));if(!L.length)return '';
 const on=x=>ticked.has(x.id);const F=all?L:first(L,6),show=all?L:L.filter(x=>F.includes(x)||on(x));
 return `<div class="fx-ticks"><div class="fx-ticks-head">Fixed prices <span>from Quote Data</span></div>${show.map(x=>{const t=ticked.get(x.id);const q=t&&t.typed?t.qty:x.n.qty;
  return `<div class="qs-fee fx-tick"><label><input type="checkbox" data-fx-tick="${esc(x.id)}" ${on(x)?'checked':''}><span>${esc(x.name)} <small>${esc(x.supplier)} · ${esc(per(x))}</small></span></label>${on(x)?`<input class="qs-n" data-fx-tqty="${esc(x.id)}" inputmode="decimal" value="${esc(q)}" placeholder="QTY" title="${esc(x.n.ask||x.n.from||'Quantity')}" aria-label="Quantity of ${esc(x.name)}">`:''}</div>`}).join('')}
  ${show.length<L.length?`<button type="button" class="qt-link" data-fx-tall>Show all ${L.length}</button>`:''}</div>`}
/** a fixed price as a line beside the comparison */
const line=(x,qty)=>({kind:x.kind,name:x.name,supplier:x.supplier,rate:String(x.rate),qty:String(qty).trim(),uom:x.unit,note:x.note||'',src:'fixed',srcId:x.id});
window.BMFixedPrices={load,byId,has,count,list:()=>S.list,rowsOf,pickHtml,tickHtml,line,per,RM};
})();
