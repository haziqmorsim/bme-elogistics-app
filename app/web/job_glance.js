/* BoilerMech 1D40 — a job at a glance.

   One card at the top of a job: the route and what is moved, and every supplier's total from the lowest up — who is
   chosen, and how far the others are from the lowest. The boss reads this first; everything else on the page is the
   detail behind it.

   It works nothing out by itself: the figures are the worksheet's own totals, handed over by the workbench. A supplier
   that has not priced every fee comes after the others and is never called the lowest. */
(function(g){
'use strict';
const cents=v=>Math.round((Number(v)||0)*100)/100;
/** suppliers [{id,name,amount,priced,na,missing,total,complete,plan}] → what each line says; the complete ones first, from the lowest up */
function rank(list,chosen){
 const all=(list||[]).filter(s=>s.priced>0);
 const done=all.filter(s=>s.complete&&s.amount>0).sort((a,b)=>a.amount-b.amount),rest=all.filter(s=>!done.includes(s)).sort((a,b)=>b.priced-a.priced);
 const low=done.length?done[0].amount:null,uneven=new Set(done.map(s=>s.priced)).size>1;   // the rest marked not applicable: complete, with fewer fees
 return [...done,...rest].map(s=>{const full=done.includes(s),over=full?cents(s.amount-low):null;
  return {...s,full,chosen:!!chosen&&s.id===chosen,over,pct:full&&low>0?over/low*100:0,
   mark:!full?'':done.length<2?(rest.length?'only':''):over===0?'low':'',
   uneven:full&&uneven}})}
/** at most `room` lines; the chosen supplier is always one of them */
function shown(rows,room){const top=rows.slice(0,room),c=rows.find(r=>r.chosen);if(c&&!top.includes(c))top[top.length-1]=c;return top}
function pctText(p){return p<.1?'under 0.1%':p<10?p.toFixed(1)+'%':Math.round(p)+'%'}
function lineHtml(r,max,{esc,MONEY}){
 const say=!r.full?(r.missing?`${r.priced} of ${r.priced+r.missing} fees priced`:'SST still to check'):r.uneven?`${r.priced} fee${r.priced===1?'':'s'} priced`:'';
 const gap=!r.full?'so far':r.over?`+ RM ${MONEY(r.over)} (${pctText(r.pct)})`:'';
 const tags=(r.chosen?'<em class="chosen">Chosen</em>':'')+(r.mark==='low'?'<em class="low">Lowest</em>':r.mark==='only'?'<em class="low">Only one with every fee</em>':'');
 return `<li class="${r.full?'':'part'}${r.chosen?' is-chosen':''}"><span class="who"><b>${esc(r.name)}</b>${tags}${r.plan?`<small>${esc(r.plan)}</small>`:''}${say?`<small>${esc(say)}</small>`:''}</span>`+
  `<span class="bar" aria-hidden="true"><i style="width:${max>0?Math.max(2,Math.round(r.amount/max*100)):0}%"></i></span>`+
  `<span class="sum"><b>RM ${MONEY(r.amount)}</b>${gap?`<small>${gap}</small>`:''}</span></li>`}
/** the whole card; '' when no supplier has a price yet */
function html(o){
 const rows=rank(o.suppliers,o.chosen);if(!rows.length)return '';
 const ROOM=4,top=shown(rows,ROOM),max=Math.max(...rows.map(r=>r.amount)),{esc}=o,more=rows.length-top.length;
 const facts=(o.facts||[]).filter(f=>f&&f.text).map(f=>`<span${f.bad?' class="bad"':''}>${esc(f.text)}</span>`).join('');
 const notes=[{text:rows.some(r=>r.uneven)?'Not every supplier priced the same fees — check the scope':'',go:'comparisonPanel'},...(o.notes||[])].filter(n=>n&&n.text).map(n=>`<button type="button" class="note" data-glance="${esc(n.go)}">${esc(n.text)}</button>`).join('');
 return `<div class="top"><div><h2>${esc(o.title||'At a glance')}</h2>${facts?`<p>${facts}</p>`:''}</div><button type="button" data-glance="comparisonPanel">Compare totals</button></div>`+
  `<ol>${top.map(r=>lineHtml(r,max,o)).join('')}</ol>`+
  `${more||notes||o.foot?`<div class="foot">${more?`<button type="button" class="note plain" data-glance="comparisonPanel">${more} more supplier${more===1?'':'s'}</button>`:''}${notes}${o.foot?`<span>${esc(o.foot)}</span>`:''}</div>`:''}`}
g.BMJobGlance={rank,shown,html,pctText};
})(typeof window==='undefined'?globalThis:window);
