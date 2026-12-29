/* BoilerMech 1D13 — the budget of a job.

   On the job page, one small card under the title: a little ring (how much of the budget is used), the budget, what is
   used, what is left — and what is left can be transferred to another job. In the list of jobs, a tiny ring and what is left.

     used      the approved supplier's quote incl. SST; the approved invoices once they come to more (backend/job_budget.py)
     expected  nothing approved yet: the lowest complete quote as it stands in the worksheet, shown paler, never taken off
     left      budget − used

   The budget is kept apart from the job (its own table), so an approved & locked job still shows it and can still give
   what is left away. The card lives in a shadow root: the worksheet's styles and its "lock everything" do not reach in.
   Everything opens inside the card — nothing floats over the page and nothing follows it.

   Installed from inside the workbench: BMJobBudgetInstall(api) → {open(doc), close(), live(), chip(job), load()}.
   api = {esc, toast, MONEY, call(path, options) → Promise, jobs() → the list, saved() → is this job in the database yet,
          keep() → Promise (save it), expected() → {amount, name} | null, canEdit(), painted() (the list has budgets now)} */
(function(){
'use strict';
const TAU=Math.PI*2;
const CSS_TEXT=`
:host{display:block;margin:0 0 12px;font-family:var(--c-sans,inherit);color:var(--c-ink);font-size:14px;line-height:1.4}
:host([hidden]){display:none}
*{box-sizing:border-box}
.card{background:var(--c-plate);border:1px solid var(--c-line);border-radius:12px;padding:12px 16px}
.row{display:flex;align-items:center;gap:12px 22px;flex-wrap:wrap}
.ring{flex:none;width:64px;height:64px;display:block}
.ring text{font-family:inherit;font-weight:700;font-size:15px;fill:var(--c-ink)}
.track{stroke:var(--c-line2)}.left{stroke:var(--c-good)}.exp{stroke:var(--c-cobaltLine)}.used{stroke:var(--c-cobaltFill)}.over{stroke:var(--c-bad)}
dl{display:flex;flex-wrap:wrap;gap:10px 28px;margin:0;flex:1 1 320px;min-width:0}
dl>div{min-width:0;max-width:100%}
dt{font-size:12px;font-weight:600;color:var(--c-ink3);display:flex;align-items:center;gap:6px}
dt i{width:9px;height:9px;border-radius:3px;flex:none}
dt i.u{background:var(--c-cobaltFill)}dt i.l{background:var(--c-good)}dt i.o{background:var(--c-bad)}dt i.e{background:var(--c-cobaltLine)}
dd{margin:1px 0 0;font-size:17px;font-weight:700;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
dd.bad{color:var(--c-bad)}
dd small{display:block;font-size:12px;font-weight:500;color:var(--c-ink3);margin-top:1px;overflow-wrap:anywhere}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-left:auto}
button{font:inherit;font-weight:600;font-size:13.5px;min-height:36px;padding:6px 14px;border-radius:8px;border:1px solid var(--c-line2);background:var(--c-plate2);color:var(--c-ink2);cursor:pointer}
button:hover{border-color:var(--c-line3);color:var(--c-ink)}
button.go{background:var(--c-cobaltFill);border-color:var(--c-cobaltFill);color:var(--c-onCobalt)}
button.go:hover{background:var(--c-fillHover)}
button.text{background:none;border-color:transparent;color:var(--c-cobalt);padding:6px 8px}
button:disabled{opacity:.5;cursor:default}
:is(button,input):focus-visible{outline:none;box-shadow:var(--c-focus);border-color:var(--c-cobalt)}
form,.log{margin:12px 0 0;padding:12px 0 0;border-top:1px solid var(--c-line)}
.none{padding:8px 10px 8px 16px}.none p{margin:0;font-size:13.5px;color:var(--c-ink3)}.none p b{color:var(--c-ink);margin-right:4px}
.first form{margin:0;padding:0;border:0;flex:1 1 380px}
h4{margin:0 0 8px;font-size:14px;font-weight:700}
.fields{display:flex;flex-wrap:wrap;gap:10px 12px;align-items:flex-start}
.fields>button{margin-top:21px}form>.fields:last-child>button{margin-top:0}
label{display:block;font-size:12px;font-weight:600;color:var(--c-ink3);min-width:0}
input{font:inherit;font-size:14.5px;font-weight:500;color:var(--c-ink);background:var(--c-plate);border:1px solid var(--c-line2);border-radius:8px;min-height:36px;padding:6px 10px;display:block;width:100%;margin-top:4px}
input::placeholder{color:var(--c-ink4)}
.amt{width:170px}.amt input{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
.why{flex:1 1 200px}
.said{margin:8px 0 0;font-size:13px;color:var(--c-ink3)}
.said.bad{color:var(--c-bad);font-weight:600}.said.warn{color:var(--c-warn);font-weight:600}
.pick{list-style:none;margin:8px 0 0;padding:0;border:1px solid var(--c-line);border-radius:8px;overflow:hidden}
.pick li+li{border-top:1px solid var(--c-line)}
.pick button{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:baseline;width:100%;text-align:left;border:0;border-radius:0;background:none;padding:8px 12px;font-weight:500}
.pick button:hover,.pick button:focus-visible{background:var(--c-cobaltSoft)}
.pick b{font-weight:700;color:var(--c-ink)}.pick span{min-width:0;overflow-wrap:anywhere}.pick em{font-style:normal;margin-left:auto;color:var(--c-ink3);font-size:12.5px}
.to{display:flex;flex-wrap:wrap;align-items:center;gap:2px 10px;padding:2px 4px 2px 12px;border:1px solid var(--c-cobaltLine);background:var(--c-cobaltSoft);border-radius:8px;margin-top:4px;min-height:36px;color:var(--c-ink);font-size:14px;font-weight:600}
.to button{min-height:28px;padding:2px 8px}
.wide{flex:1 1 300px}
.log ol{list-style:none;margin:0;padding:0}
.log li{display:grid;grid-template-columns:120px minmax(0,1fr) auto;gap:2px 14px;padding:7px 0;border-top:1px solid var(--c-line);font-size:13px}
.log li:first-child{border-top:0}
.log time{color:var(--c-ink3)}.log p{margin:0;overflow-wrap:anywhere}.log p small{display:block;color:var(--c-ink3);font-size:12px}
.log b{font-variant-numeric:tabular-nums;text-align:right}
@media(max-width:640px){
 .card{padding:12px}.first .ring{display:none}.first form{flex-basis:100%}.first .fields>button{margin-top:0;width:100%}.acts{margin-left:0;width:100%}.acts button{flex:1 1 auto}
 dl{gap:10px 20px;flex-basis:180px}
 .amt,.why,.wide{width:100%;flex:1 1 100%}
 .log li{grid-template-columns:minmax(0,1fr) auto}.log time{grid-column:1/-1}
}
@media print{:host{display:none!important}}
`;
/* the ring: used from twelve o'clock, then (paler) what the lowest quote would take, the rest is what is left */
function ring(f,exp,size,label){
 const r=size<30?8:26,w=size<30?5:9,c=size<30?11:32,len=TAU*r,B=f.budget;
 const part=v=>B>0?Math.max(0,Math.min(1,v/B)):v>0?1:0;
 const over=f.used>B+.004,u=part(f.used),e=over||f.used?0:part(exp||0);
 const arc=(cls,from,to)=>to-from<=.0005?'':`<circle class="${cls}" cx="${c}" cy="${c}" r="${r}" fill="none" stroke-width="${w}" stroke-dasharray="${((to-from)*len).toFixed(2)} ${len.toFixed(2)}" stroke-dashoffset="${(-from*len).toFixed(2)}" transform="rotate(-90 ${c} ${c})"/>`;
 const pct=B>0?f.used/B*100:f.used>0?100:0,words=pct>999?'999%+':(pct>0&&pct<1?'<1':String(pct>99&&pct<100?99:Math.round(pct)))+'%';
 return {svg:`<svg class="ring" viewBox="0 0 ${c*2} ${c*2}" width="${size}" height="${size}" ${label?`role="img" aria-label="${words} of the budget used"`:'aria-hidden="true"'}><circle class="track" cx="${c}" cy="${c}" r="${r}" fill="none" stroke-width="${w}"/>${arc(over?'over':'used',0,over?1:u)}${arc('exp',u,Math.max(u,e))}${B>0&&!over?arc('left',Math.max(u,e),1):''}${label?`<text x="${c}" y="${c}" text-anchor="middle" dominant-baseline="central"${words.length>4?' style="font-size:12px"':''}>${words.replace('<','&lt;')}</text>`:''}</svg>`,words,over}}

window.BMJobBudgetInstall=function(api){
 const {esc,toast,MONEY}=api;const RM=v=>'RM '+MONEY(v);
 let host=null,root=null,job='',F=null,mode='',to='',ALL=new Map(),busy=false,seq=0,failed='';
 const num=v=>{const t=String(v??'').replace(/^\s*(?:rm|myr)/i,'').replace(/[,\s]/g,'');return /^\d+(?:\.\d*)?$|^\.\d+$/.test(t)?Math.round(Number(t)*100)/100:null};
 const name=x=>[x.quotationNumber,x.project].filter(Boolean).join(' · ')||'Job';
 const when=s=>{const d=new Date(s);return isNaN(d)?'':d.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})+', '+d.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})};
 function mount(){if(host)return;host=document.getElementById('qxBudget');if(!host)return;root=host.attachShadow({mode:'open'});
  root.innerHTML='<style>'+CSS_TEXT+'</style><div id="box"></div>';
  // what is typed here is not the worksheet's: its shortcuts and its autosave do not hear it
  for(const t of ['input','change','keyup','keypress','submit'])root.addEventListener(t,e=>{on(e);e.stopPropagation()});
  root.addEventListener('keydown',e=>{if(e.key==='Escape'&&mode){e.preventDefault();e.stopPropagation();mode='';paint();root.querySelector('.acts button')?.focus();return}
   if(!((e.ctrlKey||e.metaKey)&&String(e.key).toLowerCase()==='k'))e.stopPropagation()});
  root.addEventListener('click',on)}
 const $=s=>root.querySelector(s);
 const post=(path,body)=>api.call(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});

 function figuresHtml(){const f=F,x=f.used?null:api.expected();const over=f.used>f.budget+.004;const w=x?f.budget-x.amount:0;
  const how=[f.in?`+ ${RM(f.in)} from other jobs`:'',f.out?`− ${RM(f.out)} transferred to other jobs`:''].filter(Boolean).join(', ');
  const usedBy=f.usedBy==='invoices'?`${f.invoices} approved invoice${f.invoices===1?'':'s'}, more than the quote (${RM(f.quote)})`:f.usedBy==='quote'?`${esc(f.supplier||'Approved supplier')}, approved quote`:'Nothing approved yet';
  return `<div><dt>Budget</dt><dd>${RM(f.budget)}${how?`<small>${f.given?RM(f.given)+' ':''}${how}</small>`:''}</dd></div>
   <div><dt><i class="${over?'o':'u'}"></i>Used</dt><dd>${RM(f.used)}<small>${usedBy}</small></dd></div>
   <div><dt>${over?'':'<i class="l"></i>'}${over?'Over the budget by':'Balance'}</dt><dd class="${over?'bad':''}">${RM(Math.abs(f.left))}</dd></div>
   ${x?`<div><dt><i class="e"></i>Lowest quote now</dt><dd class="${w<-.004?'bad':''}">${RM(x.amount)}<small>${esc(x.name)} — ${w<-.004?`${RM(-w)} over the budget`:`${RM(w)} would be left`}</small></dd></div>`:''}`}

 function setForm(first){return `<form data-form="set" novalidate>${first?'':'<h4>Change the budget</h4>'}<div class="fields">
   <label class="amt">${first?'Budget for this job (RM)':'Budget given to this job (RM)'}<input name="amount" inputmode="decimal" autocomplete="off" placeholder="0.00" value="${F.given?MONEY(F.given):''}"></label>
   <label class="why">Note (optional)<input name="note" maxlength="300" autocomplete="off" placeholder="Who gave it, or what it covers"></label>
   <button type="submit" class="go">${first?'Save budget':'Save change'}</button><button type="button" data-do="shut">Cancel</button></div><p class="said" role="status"></p></form>`}
 function moveForm(){const t=to&&api.jobs().find(x=>x.id===to);
  return `<form data-form="move" novalidate><h4>Transfer balance to another job</h4><div class="fields">
   <label class="amt">Amount (RM)<input name="amount" inputmode="decimal" autocomplete="off" value="${esc(mode.amount??MONEY(F.left))}"></label>
   ${t?`<div class="wide"><label>To job</label><div class="to"><span>${esc(name(t))}</span><button type="button" class="text" data-do="again">Change job</button></div></div>`
    :`<label class="wide">To job<input name="find" autocomplete="off" placeholder="Job no., project or customer" value="${esc(mode.find||'')}"></label>`}
   <label class="why">Reason (optional)<input name="note" maxlength="300" autocomplete="off" value="${esc(mode.note||'')}"></label></div>
   ${t?'':'<ul class="pick"></ul>'}<p class="said" role="status"></p>
   <div class="fields" style="margin-top:10px"><button type="submit" class="go"${t?'':' disabled'}>Transfer</button><button type="button" data-do="shut">Cancel</button></div></form>`}
 function logHtml(){const L=F.log||[];return `<div class="log"><h4>Budget history</h4><ol>${L.map(x=>{const out=x.kind==='move'&&x.job===job;
   const what=x.kind==='set'?(Number(x.amount)>0?'Budget set':'Budget taken off'):out?`Transferred to ${esc(x.toName)}`:`Received from ${esc(x.jobName)}`;
   return `<li><time>${esc(when(x.at))}</time><p>${what}<small>${esc(x.by)}${x.note?' — '+esc(x.note):''}</small></p><b>${x.kind==='set'?'':out?'− ':'+ '}${RM(x.amount)}</b></li>`}).join('')}</ol></div>`}

 function paint(){if(!root)return;const box=$('#box');if(!F){box.innerHTML=failed?`<div class="card"><div class="row"><span class="said bad" style="margin:0">The budget could not be read: ${esc(failed)}</span><div class="acts"><button type="button" data-do="reload">Try again</button></div></div></div>`:'';host.hidden=!failed;return}
  const edit=api.canEdit();host.hidden=!F.has&&!edit;
  // 1D40: no budget yet is one line; the fields open when somebody wants to set one
  if(!F.has){const past=F.log&&F.log.length;box.innerHTML=mode==='set'?`<div class="card first"><div class="row">${ring({budget:0,used:0},0,64,false).svg}${setForm(true)}</div></div>`
   :`<div class="card none"><div class="row"><p><b>Budget</b> not set for this job</p><div class="acts"><button type="button" data-do="set" aria-expanded="false">Set budget</button>${past?`<button type="button" class="text" data-do="log" aria-expanded="${mode==='log'}">${mode==='log'?'Hide history':'History'}</button>`:''}</div></div>${past&&mode==='log'?logHtml():''}</div>`;return}
  const x=F.used?null:api.expected(),k=mode&&mode.kind||mode;
  box.innerHTML=`<div class="card"><div class="row">${ring(F,x?x.amount:0,64,true).svg}<dl>${figuresHtml()}</dl><div class="acts">
   ${edit&&F.left>0?`<button type="button" data-do="move" aria-expanded="${k==='move'}">Transfer balance</button>`:''}
   ${edit?`<button type="button" data-do="set" aria-expanded="${k==='set'}">Change budget</button>`:''}
   <button type="button" class="text" data-do="log" aria-expanded="${k==='log'}">${k==='log'?'Hide history':'History'}</button></div></div>
   ${k==='set'&&edit?setForm(false):k==='move'&&edit?moveForm():k==='log'?logHtml():''}</div>`;
  if(k==='move'&&edit){pick();check()}}
 // only the figures — a form being filled in is left alone (the worksheet's totals change while somebody types)
 function live(){if(!root||!F||!F.has||F.used||host.hidden)return;const x=api.expected(),dl=$('dl'),r=$('.ring');if(!dl||!r)return;
  const h=figuresHtml();if(dl.dataset.h!==h){dl.innerHTML=h;dl.dataset.h=h;r.outerHTML=ring(F,x?x.amount:0,64,true).svg}if(mode&&mode.kind==='move')check()}

 function pick(){const ul=$('.pick');if(!ul)return;const q=(mode.find||'').toLowerCase().split(/\s+/).filter(Boolean);
  const all=api.jobs().filter(x=>x.id!==job&&(!q.length||q.every(w=>[x.quotationNumber,x.project,x.customer,x.site,x.destination].join(' ').toLowerCase().includes(w))));
  ul.innerHTML=all.slice(0,6).map(x=>{const b=ALL.get(x.id);return `<li><button type="button" data-to="${esc(x.id)}"><b>${esc(x.quotationNumber||'Job')}</b><span>${esc([x.project,x.customer].filter(Boolean).join(' · ')||'Untitled job')}</span><em>${b&&b.has?(b.left<0?`${RM(-b.left)} over its budget`:`${RM(b.left)} left`):'No budget yet'}</em></button></li>`}).join('')||`<li><button type="button" disabled>${q.length?'No other job matches':'No other job yet'}</button></li>`;
  if(all.length>6)ul.insertAdjacentHTML('beforeend',`<li><button type="button" disabled>${all.length-6} more — type to narrow them down</button></li>`)}
 function check(){const f=$('form[data-form="move"]');if(!f)return;const s=f.querySelector('.said'),go=f.querySelector('.go'),n=num(f.elements.amount.value);let bad='',warn='',ok='';
  const x=F.used?null:api.expected(),t=to&&api.jobs().find(j=>j.id===to);
  if(n===null)bad=f.elements.amount.value.trim()?'Type an amount in RM, e.g. 50,000.00':'Type the amount to transfer';else if(n<=0)bad='Type the amount to transfer';
  else if(n>F.left+.004)bad=`Only ${RM(F.left)} is left on this job`;
  else if(x&&F.left-n<x.amount-.004)warn=`${RM(F.left-n)} would stay here — less than the lowest quote now (${RM(x.amount)}).`;
  else ok=`${RM(F.left-n)} stays on this job.`;
  if(t&&!bad){const b=ALL.get(t.id),has=b&&b.has?b.budget:0;ok+=(ok?' ':'');const more=`${t.quotationNumber||'That job'} gets a budget of ${RM(has+n)}.`;if(warn)warn+=' '+more;else ok+=more}
  s.className='said'+(bad?' bad':warn?' warn':'');s.textContent=bad||warn||ok;go.disabled=busy||!!bad||!t;go.textContent=!bad&&n?`Transfer ${RM(n)}`:'Transfer'}

 async function on(e){const el=e.target;
  if(e.type==='input'){if(mode&&mode.kind==='move'){if(el.name==='find'){mode.find=el.value;pick()}else if(el.name==='amount'){mode.amount=el.value;check()}else if(el.name==='note')mode.note=el.value}
   else{const s=el.closest('form')?.querySelector('.said');if(s&&s.textContent){s.textContent='';s.className='said'}}return}
  if(e.type==='submit'){e.preventDefault();if(!busy)await (el.dataset.form==='move'?move(el):set(el));return}
  if(e.type!=='click')return;
  const t=el.closest('[data-to]');if(t&&mode&&mode.kind==='move'){to=t.dataset.to;paint();$('.go[type=submit]')?.focus();return}
  const b=el.closest('[data-do]');if(!b)return;const d=b.dataset.do;
  if(d==='reload')return load(job);
  if(d==='again'){to='';paint();$('[name=find]')?.focus();return}
  const was=mode&&mode.kind||mode;to='';mode=d==='shut'||was===d?'':d==='move'?{kind:'move'}:d;paint();if(d==='move'&&mode)me.load();   // the other jobs' budgets as they are now
  if(mode)(mode==='set'?$('form [name=amount]'):mode==='log'?null:$('[name=find]'))?.focus()}
 function wait(form,on_){busy=on_;form.querySelectorAll('button').forEach(b=>b.disabled=on_)}
 function fail(form,m){wait(form,false);const s=form.querySelector('.said');s.className='said bad';s.textContent=m}
 async function set(form){const raw=form.elements.amount.value,n=num(raw),id=job;
  if(n===null||(!F.has&&n<=0))return fail(form,raw.trim()?'Type an amount in RM, e.g. 50,000.00':'Type the budget of this job');
  wait(form,true);
  try{if(!api.saved())await api.keep();const r=await post('/'+encodeURIComponent(id)+'/budget',{amount:raw,note:form.elements.note.value,was:F.given});busy=false;ALL.set(id,r.budget);
   if(job===id){F=r.budget;mode='';paint()}toast(Number(r.budget.budget)>0?`Budget saved: ${RM(r.budget.budget)}`:'This job has no budget any more')}
  catch(e){busy=false;if(job!==id)return;fail(form,e.message);if(/meanwhile/.test(e.message)){const m=e.message;await load(id);toast(m)}}}
 async function move(form){const id=job,target=to;if(!target)return;wait(form,true);
  const sum=num(form.elements.amount.value),what=target+'|'+sum;if(!mode.key||mode.what!==what){mode.key=window.BMSession&&BMSession.id?BMSession.id():'';mode.what=what}   // 1D21: sent again after a lost answer it is the same transfer
  try{const r=await post('/'+encodeURIComponent(id)+'/budget/move',{to:target,amount:form.elements.amount.value,note:form.elements.note.value,newId:mode.key||undefined});busy=false;
   const n=sum??F.left-r.from.left;ALL.set(id,r.from);ALL.set(target,r.to);if(job===id){F=r.from;mode='';to='';paint()}toast(`${RM(n)} transferred to ${r.to.name}`)}
  catch(e){busy=false;if(job!==id)return;fail(form,e.message);
   try{const r=await api.call('/'+encodeURIComponent(id)+'/budget');if(job===id){F=r.budget;const m=e.message;paint();const s=$('form .said');if(s){s.className='said bad';s.textContent=m}}}catch(_){}}}

 async function load(id){const n=++seq;failed='';
  try{const r=await api.call('/'+encodeURIComponent(id)+'/budget');if(n!==seq||job!==id)return;F=r.budget}
  catch(e){if(n!==seq||job!==id)return;F=null;failed=e.message||'no answer'}
  paint()}
 let after=0;
 const me={
  open(d){mount();if(!root)return;const same=job===d.id;job=d.id;if(!same){F=null;mode='';to='';failed='';paint()}load(job)},
  close(){job='';F=null;mode='';to='';seq++},
  live(){clearTimeout(after);after=setTimeout(live,120)},
  async load(){try{const r=await api.call('/budgets');ALL=new Map(Object.entries(r.budgets||{}));api.painted();if(root&&mode&&mode.kind==='move'){pick();check()}}catch(_){}},
  // the list of jobs: a tiny ring and what is left
  chip(x){const f=ALL.get(x.id);if(!f||!f.has)return '';const g=ring(f,0,16,false),over=f.left<-.004;
   return `<span class="lib-chip jb-chip${over?' bad':''}" title="Budget ${RM(f.budget)}, used ${RM(f.used)} (${esc(g.words)})">${g.svg}${over?`${RM(-f.left)} over budget`:`${RM(f.left)} left of ${RM(f.budget)}`}</span>`}
 };
 return me};
})();
