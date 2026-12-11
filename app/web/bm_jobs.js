/* BoilerMech 1C64 · one lorry, several jobs — and several drops (bm_jobs.js).
   Used by Deliveries, Requests, Quotation and Work Orders. The cost-sharing rules are the same as backend/trip_jobs.py
   (tests keep them equal):
     auto   — one drop for all jobs: by weight (m³ when weights are missing, equal when both are);
              different drops: by weight × road km to the job's drop (t·km); km only when weights are missing
     weight · ft (deck length) · cbm · tkm · km · equal · manual (the % typed, which must add up to 100)
   A job: {id, project, wo, doNo, customer, cargo, weightKg (typed in tonnes), lengthFt (deck length it takes), cbm, pieces,
          dims (biggest piece), drop (a stop id, '' = the last drop), share}
   A stop (a drop before the last one): {id, name, geo, km (road km from the start)} */
(function(root){
'use strict';
if(root.BMJobs)return;
const BASES=[['auto','Auto (recommended)'],['weight','By weight'],['ft','By deck length (ft)'],['cbm','By volume (m³)'],['tkm','By weight × distance'],['km','By distance'],['equal','Equally'],['manual','By the % I type']];
const LABEL={weight:'by weight',ft:'by deck length (ft)',cbm:'by volume (m³)',tkm:'by weight × distance (t·km)',km:'by distance',equal:'equally',manual:'by the % typed'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>{const x=parseFloat(String(v??'').replace(/,/g,''));return isFinite(x)?x:null};
const uid=()=>Math.random().toString(36).slice(2,12).padEnd(10,'0');
const money=v=>v==null||!isFinite(v)?'—':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const r1=x=>Math.round(x*10)/10;
const tonnes=kg=>{const x=num(kg);return x==null?'':String(Math.round(x)/1000)};   // 4500 kg → "4.5"

function dist(j,stops,totalKm){if(j.drop){const s=(stops||[]).find(s=>s.id===j.drop);return s?num(s.km):null}return num(totalKm)}
function basisFor(jobs,stops,basis,totalKm){
 if(basis==='manual')return ['manual',''];
 const haveW=jobs.every(j=>(num(j.weightKg)||0)>0),haveV=jobs.every(j=>(num(j.cbm)||0)>0),haveF=jobs.every(j=>(num(j.lengthFt)||0)>0);
 const ds=jobs.map(j=>dist(j,stops,totalKm)),haveD=ds.every(d=>d!=null&&d>0);
 const oneDrop=new Set(jobs.map(j=>j.drop||'')).size<=1;
 if(!basis||basis==='auto'){
  if(oneDrop)return haveW?['weight','one drop for all']:haveV?['cbm','weights missing']:haveF?['ft','weights and m³ missing']:['equal','no weights, m³ or lengths'];
  if(haveW&&haveD)return ['tkm','different drops'];
  return haveD?['km','weights missing']:haveW?['weight','distances missing']:['equal','no weights or distances']}
 const need={weight:haveW,ft:haveF,cbm:haveV,tkm:haveW&&haveD,km:haveD,equal:true};
 if(need[basis])return [basis,''];
 return [basisFor(jobs,stops,'auto',totalKm)[0],'figures missing for '+(LABEL[basis]||basis)]}
/** {basis, label, why, ok, shares:{job id: %}} — the same as trip_jobs.shares() */
function shares(jobs,stops,basis,totalKm){
 jobs=jobs||[];if(!jobs.length)return {basis:'',label:'',why:'',ok:true,shares:{}};
 if(jobs.length===1)return {basis:'equal',label:'one job',why:'',ok:true,shares:{[jobs[0].id]:100}};
 let [used,why]=basisFor(jobs,stops,basis,totalKm),raw,ok;
 if(used==='manual'){raw=jobs.map(j=>num(j.share)||0);ok=Math.abs(raw.reduce((a,b)=>a+b,0)-100)<=0.05}
 else{const w=j=>{const kg=num(j.weightKg)||0,cbm=num(j.cbm)||0,d=dist(j,stops,totalKm)||0;return {weight:kg,ft:num(j.lengthFt)||0,cbm,tkm:kg/1000*d,km:d,equal:1}[used]};
  raw=jobs.map(w);ok=raw.reduce((a,b)=>a+b,0)>0;if(!ok){raw=jobs.map(()=>1);used='equal';why='nothing to weigh by';ok=true}}
 const tot=raw.reduce((a,b)=>a+b,0)||1;const pct=raw.map(x=>r1(x/tot*100));
 if(ok&&used!=='manual'){const i=pct.indexOf(Math.max(...pct));pct[i]=r1(pct[i]+r1(100-pct.reduce((a,b)=>a+b,0)))}
 const out={};jobs.forEach((j,i)=>out[j.id]=r1(pct[i]));
 return {basis:used,label:LABEL[used]||used,why,ok,shares:out}}
/** an amount shared by the % (cents; the rounding to the biggest share) */
function splitAmount(amount,sh){const keys=Object.keys(sh),out={};if(amount==null||!keys.length)return out;const tot=keys.reduce((a,k)=>a+sh[k],0);
 keys.forEach(k=>out[k]=Math.round(amount*(tot?sh[k]/tot:1/keys.length)*100)/100);
 const big=keys.reduce((a,k)=>out[k]>out[a]?k:a,keys[0]);out[big]=Math.round((out[big]+amount-keys.reduce((a,k)=>a+out[k],0))*100)/100;return out}

const IC={
 plus:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 up:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 15 6-6 6 6"/></svg>',
 down:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
 box:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8l9-5 9 5v8l-9 5-9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/></svg>',
 pin:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/></svg>'};

/** The jobs editor. opt: {jobs, stops, split, totalKm, amount, toName, title, hint, onChange({jobs,split}), readOnly, compact}
    Returns {get(), set(partial), refresh()}. What is typed is kept while the shares are worked out again. */
function editor(box,opt){
 const st={jobs:(opt.jobs||[]).map(j=>Object.assign({id:uid()},j)),stops:opt.stops||[],split:opt.split||'auto',totalKm:opt.totalKm,amount:opt.amount,toName:opt.toName||''};
 const changed=()=>{opt.onChange&&opt.onChange({jobs:st.jobs.map(j=>Object.assign({},j)),split:st.split})};
 const dropName=id=>{if(!id)return st.toName||'Last drop (To)';const i=st.stops.findIndex(s=>s.id===id);return i<0?(st.toName||'Last drop (To)'):`Drop ${i+1} · ${st.stops[i].name}`};
 function render(){
  // 1C69: "Jobs on this lorry" is not offered any more (nobody needs it) — the box only shows for a record that
  // already has two or more jobs, so that its shares can still be seen and the jobs removed
  if(st.jobs.length<2&&!opt.offer){box.hidden=true;box.style.display='none';box.innerHTML='';return}
  box.hidden=false;box.style.display='';
  const ro=!!opt.readOnly,many=st.jobs.length>1,manual=st.split==='manual',drops=st.stops.length>0;
  const opts=id=>[['',st.toName?`Last drop · ${st.toName}`:'Last drop (To)'],...st.stops.map((s,i)=>[s.id,`Drop ${i+1} · ${s.name}`])].map(([v,l])=>`<option value="${esc(v)}"${(id||'')===v?' selected':''}>${esc(l)}</option>`).join('');
  box.classList.add('bmj');box.classList.toggle('bmj-ro',ro);
  box.innerHTML=`<div class="bmj-head"><span class="bmj-ico">${IC.box}</span><div><b>${esc(opt.title||'Jobs on this lorry')}</b><small>${esc(opt.hint||'Two projects on one lorry, or a lorry that unloads at more than one place: list each job — the cost is shared between them.')}</small></div>
    ${many?`<label class="bmj-basis"><span>Share the cost</span><select data-j-split ${ro?'disabled':''}>${BASES.map(([k,l])=>`<option value="${k}"${st.split===k?' selected':''}>${l}</option>`).join('')}</select></label>`:''}</div>
   ${st.jobs.length?`<div class="bmj-list" role="list">${st.jobs.map((j,i)=>`<div class="bmj-job" role="listitem" data-j="${esc(j.id)}">
     <div class="bmj-no"><i>${i+1}</i>${ro?'':`<span class="bmj-move"><button type="button" data-j-up="${i}" aria-label="Move job ${i+1} up"${i?'':' disabled'}>${IC.up}</button><button type="button" data-j-down="${i}" aria-label="Move job ${i+1} down"${i<st.jobs.length-1?'':' disabled'}>${IC.down}</button></span>`}</div>
     <div class="bmj-fields">
      ${fld('project','Project',j.project,'PB1234',ro)}${fld('wo','Work order',j.wo,'WO26-0001',ro)}${fld('doNo','DO no.',j.doNo,'DO number',ro)}
      ${fld('customer','Customer / consignee',j.customer,'Who receives it',ro,'h')}${fld('cargo','Cargo',j.cargo,'What is carried for this job',ro,'h')}
      ${fld('weightT','Weight (t)',tonnes(j.weightKg),'e.g. 4.5',ro,'num')}${fld('lengthFt','Deck length (ft)',j.lengthFt,'e.g. 20',ro,'num')}${fld('cbm','Volume (m³)',j.cbm,'e.g. 18',ro,'num')}
      ${fld('pieces','Pieces',j.pieces,'e.g. 3',ro,'num')}${fld('dims','Biggest piece L × W × H (m)',j.dims,'e.g. 6.0 × 2.4 × 2.8',ro,'w4')}
      ${drops?`<label class="bmj-f wide"><span>Unloaded at</span><select data-jf="drop" ${ro?'disabled':''}>${opts(j.drop)}</select></label>`:''}
     </div>
     <div class="bmj-share"><span>Share</span>${manual&&!ro?`<label class="bmj-pct"><input data-jf="share" inputmode="decimal" value="${esc(j.share??'')}" aria-label="Share of job ${i+1} in %"><em>%</em></label>`:`<b data-j-pct>—</b>`}<small data-j-rm></small></div>
     ${ro?'':`<button type="button" class="bmj-rm" data-j-rm-job="${i}" aria-label="Remove job ${i+1}" title="Remove this job">${IC.x}</button>`}
    </div>`).join('')}</div>`:''}
   <div class="bmj-foot">${ro?'':`<button type="button" class="bmj-add" data-j-add>${IC.plus}<span>${st.jobs.length?'Add another job':'Add the jobs on this lorry'}</span></button>`}<p class="bmj-why" data-j-why aria-live="polite"></p></div>`;
  paintShares()}
 function fld(k,l,v,ph,ro,cls){return `<label class="bmj-f${cls?' '+cls:''}"><span>${l}</span><input data-jf="${k}" value="${esc(v??'')}" placeholder="${esc(ph)}"${/\bnum\b/.test(cls||'')?' inputmode="decimal"':''}${ro?' readonly':''}></label>`}
 function paintShares(){
  const sh=shares(st.jobs,st.stops,st.split,st.totalKm),amt=num(st.amount),rm=amt!=null?splitAmount(amt,sh.shares):{};
  box.querySelectorAll('[data-j]').forEach(el=>{const id=el.dataset.j,p=sh.shares[id];const b=el.querySelector('[data-j-pct]');if(b)b.textContent=p==null?'—':p+' %';
   const r=el.querySelector('[data-j-rm]');if(r)r.textContent=amt!=null&&rm[id]!=null?'RM '+money(rm[id]):''});
  const why=box.querySelector('[data-j-why]');if(!why)return;
  if(st.jobs.length<2){why.textContent=st.jobs.length?'One job — it carries the whole cost. Add another job to share it.':'';why.className='bmj-why';return}
  const sum=st.jobs.reduce((a,j)=>a+(num(j.share)||0),0);
  why.className='bmj-why'+(sh.ok?'':' bad');
  why.textContent=!sh.ok?`The % add up to ${r1(sum)} — they must add up to 100.`
   :`Shared ${sh.label}${sh.why?' ('+sh.why+')':''}.`+(sh.basis==='tkm'?' A job unloaded further away, or heavier, carries more.':'')+(amt!=null?` Total RM ${money(amt)}.`:'')}
 box.addEventListener('input',e=>{const el=e.target.closest('[data-jf]');if(!el)return;const row=el.closest('[data-j]');const j=st.jobs.find(x=>x.id===row.dataset.j);if(!j)return;
  const k=el.dataset.jf,v=el.value.trim();
  if(k==='weightT'){const t=v===''?null:num(v);j.weightKg=t==null?null:Math.round(t*1000*1000)/1000}   // typed in tonnes, kept in kg
  else j[k]=['weightKg','cbm','share','lengthFt','pieces'].includes(k)?(v===''?null:num(v)):el.value;paintShares();changed()});
 box.addEventListener('change',e=>{if(e.target.matches('[data-j-split]')){st.split=e.target.value;if(st.split==='manual'){const sh=shares(st.jobs,st.stops,'auto',st.totalKm);st.jobs.forEach(j=>{if(j.share==null)j.share=sh.shares[j.id]})}render();changed();box.querySelector('[data-j-split]')?.focus();return}
  if(e.target.matches('select[data-jf="drop"]')){const j=st.jobs.find(x=>x.id===e.target.closest('[data-j]').dataset.j);if(j){j.drop=e.target.value;paintShares();changed()}}});
 box.addEventListener('click',e=>{const b=e.target.closest('[data-j-add],[data-j-rm-job],[data-j-up],[data-j-down]');if(!b||opt.readOnly)return;
  if(b.matches('[data-j-add]')){const first=!st.jobs.length&&opt.firstJob?Object.assign({id:uid()},opt.firstJob()):null;if(first)st.jobs.push(first);st.jobs.push({id:uid(),project:'',wo:'',doNo:'',customer:'',cargo:'',weightKg:null,lengthFt:null,cbm:null,pieces:null,dims:'',drop:'',share:null});
   render();changed();const rows=box.querySelectorAll('[data-j]');rows[rows.length-1]?.querySelector('input')?.focus();return}
  if(b.matches('[data-j-rm-job]')){st.jobs.splice(+b.dataset.jRmJob,1);render();changed();box.querySelector('[data-j-add]')?.focus();return}
  const i=+(b.dataset.jUp??b.dataset.jDown),k=b.matches('[data-j-up]')?i-1:i+1;if(k<0||k>=st.jobs.length)return;[st.jobs[i],st.jobs[k]]=[st.jobs[k],st.jobs[i]];render();changed();box.querySelector(`[data-j-${b.matches('[data-j-up]')?'up':'down'}="${k}"]`)?.focus()});
 render();
 return {get:()=>({jobs:st.jobs.map(j=>Object.assign({},j)),split:st.split}),
  set(p){let re=false;if('stops' in p){st.stops=p.stops||[];st.jobs.forEach(j=>{if(j.drop&&!st.stops.some(s=>s.id===j.drop))j.drop=''});re=true}
   if('toName' in p&&p.toName!==st.toName){st.toName=p.toName;re=true}
   if('jobs' in p){st.jobs=(p.jobs||[]).map(j=>Object.assign({id:uid()},j));re=true}if('split' in p){st.split=p.split||'auto';re=true}
   if('totalKm' in p)st.totalKm=p.totalKm;if('amount' in p)st.amount=p.amount;
   if(re&&!box.contains(document.activeElement))render();else paintShares()},
  refresh:render,shares:()=>shares(st.jobs,st.stops,st.split,st.totalKm)}}

/** The drops before the last one. opt: {stops, fromName, toName, onChange(stops), readOnly} — places from BMPlaces when loaded.
    The road km of each drop is worked out by the page (km on each stop) and shown here. */
function stopsEditor(box,opt){
 const st={stops:(opt.stops||[]).map(s=>Object.assign({id:uid()},s))};
 const changed=()=>opt.onChange&&opt.onChange(st.stops.map(s=>Object.assign({},s)));
 const km=v=>v==null||!isFinite(v)?'':(Math.round(v*10)/10).toLocaleString('en-MY',{maximumFractionDigits:1})+' km';
 function render(){const ro=!!opt.readOnly;box.classList.add('bmj-stops');
  box.innerHTML=st.stops.length?`<ol class="bmj-drops">${st.stops.map((s,i)=>`<li data-s="${esc(s.id)}"><i>${i+1}</i><label class="bmj-f"><span>Drop ${i+1}${s.km!=null?` <em>· ${km(s.km)} from the start</em>`:''}</span><input data-sf="name" value="${esc(s.name)}" placeholder="Where the lorry unloads first — town, estate, site" ${ro?'readonly':''}></label>
     ${ro?'':`<span class="bmj-move"><button type="button" data-s-up="${i}" aria-label="Move drop ${i+1} up"${i?'':' disabled'}>${IC.up}</button><button type="button" data-s-down="${i}" aria-label="Move drop ${i+1} down"${i<st.stops.length-1?'':' disabled'}>${IC.down}</button></span><button type="button" class="bmj-rm" data-s-rm="${i}" aria-label="Remove drop ${i+1}">${IC.x}</button>`}</li>`).join('')}
    <li class="bmj-last"><i>${IC.pin}</i><span>Last drop: <b>${esc(opt.toName||'the “To” above')}</b></span></li></ol>`:'';
  if(!ro){const a=document.createElement('button');a.type='button';a.className='bmj-add';a.dataset.sAdd='1';a.innerHTML=`${IC.plus}<span>${st.stops.length?'Add another drop':'Add a drop on the way'}</span>`;box.append(a)}
  const P=root.BMPlaces;if(P&&P.attach)box.querySelectorAll('[data-sf="name"]').forEach(inp=>{const s=st.stops.find(x=>x.id===inp.closest('[data-s]').dataset.s);
   P.attach(inp,{place:s&&s.geo||null,onPick:p=>{if(!s)return;s.name=p.name;s.geo={name:p.name,lat:p.lat,lon:p.lon,area:p.area||'',kind:p.kind||''};s.km=null;changed()}})})}
 box.addEventListener('input',e=>{const el=e.target.closest('[data-sf]');if(!el)return;const s=st.stops.find(x=>x.id===el.closest('[data-s]').dataset.s);if(!s)return;
  s.name=el.value;if(s.geo&&s.geo.name!==el.value){s.geo=null;s.km=null}changed()});
 box.addEventListener('click',e=>{const b=e.target.closest('[data-s-add],[data-s-rm],[data-s-up],[data-s-down]');if(!b||opt.readOnly)return;
  if(b.dataset.sAdd){st.stops.push({id:uid(),name:'',geo:null,km:null});render();changed();const ins=box.querySelectorAll('[data-sf="name"]');ins[ins.length-1]?.focus();return}
  if(b.dataset.sRm!=null){st.stops.splice(+b.dataset.sRm,1);render();changed();return}
  const i=+(b.dataset.sUp??b.dataset.sDown),k=b.dataset.sUp!=null?i-1:i+1;if(k<0||k>=st.stops.length)return;[st.stops[i],st.stops[k]]=[st.stops[k],st.stops[i]];st.stops.forEach(s=>s.km=null);render();changed()});
 render();
 return {get:()=>st.stops.map(s=>Object.assign({},s)),set(p){if('toName' in p)opt.toName=p.toName;if('stops' in p)st.stops=(p.stops||[]).map(s=>Object.assign({id:uid()},s));
  if(!box.contains(document.activeElement))render();else{box.querySelectorAll('[data-s]').forEach(li=>{const s=st.stops.find(x=>x.id===li.dataset.s);const em=li.querySelector('.bmj-f span');if(s&&em)em.innerHTML=`Drop ${[...box.querySelectorAll('[data-s]')].indexOf(li)+1}${s.km!=null?` <em>· ${km(s.km)} from the start</em>`:''}`})}},
  setKm(byId){st.stops.forEach(x=>{if(byId&&x.id in byId)x.km=byId[x.id]});this.set({})}}}

/** a job's size in one line: "4.5 t · 20 ft deck · 18 m³ · 3 pcs · biggest 6.0 × 2.4 × 2.8 m" */
function size(j){if(!j)return '';const kg=num(j.weightKg),ft=num(j.lengthFt),m3=num(j.cbm),pc=num(j.pieces);
 return [kg!=null&&kg>0?(Math.round(kg)/1000).toLocaleString('en-MY',{maximumFractionDigits:3})+' t':'',ft?ft+' ft deck':'',m3?m3+' m³':'',pc?pc+(pc===1?' pc':' pcs'):'',
  j.dims?'biggest '+String(j.dims).trim()+(/m\s*$/i.test(String(j.dims))?'':' m'):''].filter(Boolean).join(' · ')}
/** a short read-only line for lists, cards and prints: "2 jobs · PB1234 60 % · PB5678 40 % · 2 drops" */
function line(jobs,stops,split,totalKm){if(!jobs||jobs.length<2)return '';const sh=shares(jobs,stops,split,totalKm);
 return jobs.length+' jobs · '+jobs.map(j=>(j.project||j.wo||j.doNo||'job')+' '+(sh.shares[j.id]??'—')+' %').join(' · ')+((stops||[]).length?' · '+((stops||[]).length+1)+' drops':'')}

/** The road from → each drop → to, leg by leg (BMPlaces.route). Returns the route for the whole trip (km, lorry minutes, the
    line through the drops, via: the legs) and sets km (from the start) on each drop. Drops not picked from the
    suggestions (no place) leave the route from → to, and their km empty. */
async function routeThrough(P,from,stops,to,names){
 const named=(stops||[]).filter(x=>String(x.name||'').trim()),via=named.filter(x=>x.geo&&x.geo.lat!=null);
 if(!via.length||via.length!==named.length){(stops||[]).forEach(x=>{if(!x.geo)x.km=null});return P.route(from,to)}
 const pts=[from,...via.map(x=>x.geo),to];const legs=await Promise.all(pts.slice(1).map((p,i)=>P.route(pts[i],p)));
 if(legs.some(l=>!l||l.noRoad||l.km==null||(l.legs&&l.legs.some(x=>x.mode==='sea'))))return P.route(from,to);
 let km=0;via.forEach((x,i)=>{km+=legs[i].km;x.km=Math.round(km*10)/10});
 const sum=k=>legs.reduce((a,l)=>a+(l[k]||0),0),n=names||{};
 return {km:Math.round(sum('km')*10)/10,lorryMin:sum('lorryMin'),carMin:sum('carMin'),straightKm:legs.every(l=>l.straightKm!=null)?Math.round(sum('straightKm')*10)/10:undefined,
  line:legs.every(l=>Array.isArray(l.line))?[].concat(...legs.map(l=>l.line)):undefined,from:legs[0].from,to:legs[legs.length-1].to,
  estimated:legs.some(l=>l.estimated),source:legs.some(l=>l.estimated)?'Estimated — some legs from the straight line':'Road, through '+via.length+' drop'+(via.length>1?'s':''),
  via:legs.map((l,i)=>({km:l.km,lorryMin:l.lorryMin,from:i?via[i-1].name:(n.from||'Start'),to:i<via.length?via[i].name:(n.to||'Last drop')}))}}

root.BMJobs={size,shares,splitAmount,basisFor,editor,stopsEditor,line,routeThrough,BASES,LABEL};
})(typeof window!=='undefined'?window:globalThis);
