/* BoilerMech 1D16 — Quote Data › Fixed Prices: the prices that do not change from job to job (fumigation per container or
   per case, insurance per shipment …), one row a price, typed into the table itself. A job takes one with a click
   (job_fixed_prices.js). Server: backend/fixed_prices.py. Styles: lorry_quotes.css (.lq-app) and fixed_prices.css. */
(()=>{'use strict';
const API='/api/quotation-fixed-prices',C=window.BMFixedCalc,KINDS=['Fumigation','Insurance','Other service','Forwarder fee'];
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const RM=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});
const I={pen:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',bin:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13"/></svg>',
 search:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>'};
const S={host:null,list:[],loaded:false,err:'',q:'',kind:'',ed:null,edErr:'',busy:false,arm:'',flash:'',known:false,sups:[],fees:[]};
const canEdit=()=>{const u=window.BM_CURRENT_USER;return !!u&&(u.role==='admin'||u.permissions?.quotedata==='edit')};
async function call(path,json){const o={credentials:'same-origin',cache:'no-store'};if(json!==undefined){o.method='POST';o.body=JSON.stringify(json);o.headers={'Content-Type':'application/json'}}
 const r=await fetch(API+path,o);let d={};try{d=await r.json()}catch(_){}
 if(!r.ok)throw Object.assign(new Error(d.error||(r.status===403?'Changing the prices needs Quote Data Edit access':'Not saved ('+r.status+') — try again')),{status:r.status});return d}
async function load(){try{const d=await call('');S.list=d.prices||[];S.err=''}catch(e){S.err=e.message}S.loaded=true;draw()}
const blank=()=>({id:'',kind:S.kind||'Fumigation',name:'',supplier:'',rate:'',unit:'',validUntil:'',note:''});
function shown(){const w=S.q.trim().toLowerCase().split(/[\s,]+/).filter(Boolean);
 return S.list.filter(x=>(!S.kind||x.kind===S.kind)&&(S.ed&&S.ed.id===x.id||w.every(t=>[x.kind,x.name,x.supplier,C.words(x.unit),x.unit,x.note,x.rate].join(' ').toLowerCase().includes(t))))}
const uniq=a=>[...new Map(a.filter(Boolean).map(x=>[x.toUpperCase(),x])).values()];
const suppliers=()=>uniq([...S.list.map(x=>x.supplier),...S.sups]);
const feeNames=()=>uniq([...S.list.filter(x=>x.kind===S.ed?.kind).map(x=>x.name),...(S.ed?.kind==='Forwarder fee'?S.fees:[])]);
/** the suppliers and the fee names already used in jobs, offered while typing (read once, when a price is typed) */
async function known(){if(S.known)return;S.known=true;const g=async u=>{try{const r=await fetch(u,{credentials:'same-origin'});return r.ok?await r.json():{}}catch(_){return {}}};
 const [a,b]=await Promise.all([g('/api/quotation-lorry-quotes'),g('/api/quotation-board/scenarios')]);S.sups=uniq([...(a.quotes||[]).map(q=>q.supplier),...(a.suppliers||[])]);
 S.fees=uniq((b.scenarios||[]).flatMap(x=>(x.sections||[]).flatMap(s=>(s.fees||[]).map(f=>f.name)))).filter(n=>!/fumigat|insuran/i.test(n)).sort((x,y)=>x.localeCompare(y));lists()}
function lists(){const o=l=>l.map(n=>`<option value="${esc(n)}">`).join('');for(const [id,l] of [['fpSup',suppliers()],['fpFee',feeNames()]]){const el=S.host.querySelector('#'+id);if(el)el.innerHTML=o(l)}}
function editRow(x){const f=(k,ph,extra)=>`<input data-fp-f="${k}" value="${esc(x[k])}" placeholder="${ph}" autocomplete="off" ${extra||''}>`;const PH={Fumigation:'e.g. Fumigation, 40ft container',Insurance:'e.g. Marine insurance','Other service':'e.g. Cargo survey','Forwarder fee':'e.g. Document fee'};
 return `<tr class="fp-ed"><td data-l="Service"><select data-fp-f="kind" aria-label="Service">${KINDS.map(k=>`<option${x.kind===k?' selected':''}>${k}</option>`).join('')}</select></td>
  <td data-l="What is charged">${f('name',PH[x.kind]||'','maxlength="160" list="fpFee" aria-label="What is charged"')}${f('note','Note (optional)','maxlength="300" aria-label="Note"')}</td><td data-l="Supplier">${f('supplier','Who charges it','maxlength="80" list="fpSup" aria-label="Supplier"')}</td>
  <td data-l="Price (RM)" class="num">${f('rate','300.00','inputmode="decimal" aria-label="Price in RM"')}</td><td data-l="Per">${f('unit','40ft container','maxlength="40" list="fpUnit" aria-label="Per"')}</td>
  <td data-l="Valid until"><input type="date" data-fp-f="validUntil" value="${esc(x.validUntil)}" aria-label="Valid until, empty when there is no end date"></td>
  <td class="fp-act"><button type="button" class="lq-btn lq-primary" data-fp-save ${S.busy?'disabled':''}>${S.busy?'Saving…':'Save'}</button><button type="button" class="lq-btn" data-fp-cancel>Cancel</button></td></tr>
  ${S.edErr?`<tr class="fp-err"><td colspan="7" role="alert">${esc(S.edErr)}</td></tr>`:''}`}
function row(x){const ed=canEdit();if(S.ed&&S.ed.id===x.id)return editRow(S.ed);
 return `<tr class="${x.expired?'old':''}${S.flash===x.id?' flash':''}" data-fp-row="${esc(x.id)}"><td data-l="Service">${esc(x.kind)}</td><td data-l="What is charged"><span><b>${esc(x.name)}</b>${x.note?`<small>${esc(x.note)}</small>`:''}</span></td><td data-l="Supplier">${esc(x.supplier)}</td>
  <td data-l="Price (RM)" class="num"><b>${RM(x.rate)}</b></td><td data-l="Per">${esc(C.words(x.unit))}</td><td data-l="Valid until">${x.validUntil?x.expired?`<span class="lq-pill bad">Ended ${esc(day(x.validUntil))}</span>`:esc(day(x.validUntil)):'<span class="lq-muted">No end date</span>'}</td>
  ${ed?`<td class="fp-act">${S.arm===x.id?`<button type="button" class="lq-btn lq-danger" data-fp-delete="${esc(x.id)}">Delete</button><button type="button" class="lq-btn" data-fp-keep>Keep</button>`:`<button type="button" class="lq-ibtn" data-fp-edit="${esc(x.id)}" title="Change this price" aria-label="Change ${esc(x.name)}, ${esc(x.supplier)}">${I.pen}</button><button type="button" class="lq-ibtn lq-del" data-fp-arm="${esc(x.id)}" title="Delete this price" aria-label="Delete ${esc(x.name)}, ${esc(x.supplier)}">${I.bin}</button>`}</td>`:''}</tr>`}
function draw(){const h=S.host;if(!h)return;const ed=canEdit(),L=shown(),a=document.activeElement;const key=a&&h.contains(a)?a.dataset.fpF||(a.dataset.fpQ!==undefined?'*q':''):'',at=key&&a.selectionStart!=null?a.selectionStart:null;
 const add=S.ed&&!S.ed.id,none=S.loaded&&!S.list.length;
 h.innerHTML=`<header class="lq-top"><div class="lq-top-title"><h1>Fixed Prices</h1><p>Prices that stay the same from job to job, like fumigation per container or a forwarder’s document fee. A job lists the ones it can use, with the quantity worked out.</p></div>${ed&&!add?'<button type="button" class="lq-btn lq-primary" data-fp-new>Add a price</button>':''}</header>
 ${S.err?`<p class="lq-bad" role="alert">${esc(S.err)} <button type="button" class="lq-link" data-fp-again>Try again</button></p>`:''}
 ${none&&!add?`<section class="lq-card lq-none"><p>No fixed price yet.${ed?' Add the first one, for example fumigation of a 40ft container.':''}</p></section>`:!S.loaded?'<p class="lq-muted">Reading the prices…</p>':`
 ${S.list.length?`<div class="lq-bar"><label class="lq-search">${I.search}<input type="search" data-fp-q value="${esc(S.q)}" placeholder="Service, supplier or unit" aria-label="Find a price" autocomplete="off" style="border:0!important;background:transparent!important;box-shadow:none!important;padding:0!important;height:100%!important;min-height:0!important;outline:0!important;border-radius:0!important"></label>
  <span class="lq-seg sm" role="group" aria-label="Which service">${['',...KINDS].map(k=>`<button type="button" data-fp-kind="${k}" aria-pressed="${S.kind===k}">${k||'All'} <small>${S.list.filter(x=>!k||x.kind===k).length}</small></button>`).join('')}</span></div>`:''}
 <section class="lq-card fp-card"><table class="fp-table"><thead><tr><th>Service</th><th>What is charged</th><th>Supplier</th><th class="num">Price (RM)</th><th>Per</th><th>Valid until</th>${ed?'<th><span class="fp-sr">Change</span></th>':''}</tr></thead>
  <tbody>${add?editRow(S.ed):''}${L.map(row).join('')}${!L.length&&!add?`<tr><td colspan="7" class="lq-muted">No price matches.</td></tr>`:''}</tbody></table></section>`}
 <datalist id="fpSup"></datalist><datalist id="fpFee"></datalist><datalist id="fpUnit">${C.CHOICES.map(n=>`<option value="${esc(n)}">`).join('')}</datalist>`;
 if(S.ed){lists();known()}
 if(key){const n=key==='*q'?h.querySelector('[data-fp-q]'):h.querySelector(`[data-fp-f="${key}"]`);if(n){n.focus({preventScroll:true});if(at!=null)try{n.setSelectionRange(at,at)}catch(_){}}}}
const focus=k=>S.host.querySelector(`[data-fp-f="${k}"]`)?.focus();
const dirty=()=>{if(!S.ed)return false;const o=S.ed.id?S.list.find(x=>x.id===S.ed.id):null;return o?['kind','name','supplier','rate','unit','validUntil','note'].some(k=>String(S.ed[k])!==String(k==='unit'?C.words(o[k]):o[k])):!!(S.ed.name||S.ed.rate||S.ed.unit||S.ed.note)};
const leave=()=>!dirty()||confirm('The price being typed is not saved. Leave it?');
async function save(){if(S.busy||!S.ed)return;S.busy=true;S.edErr='';draw();const e=S.ed;
 try{const d=await call(e.id?'/'+encodeURIComponent(e.id):'',{price:{...e,stamp:e.id?e.updatedAt:undefined}});S.flash=d.price.id;
  // a new price saved: the next one of the same supplier can be typed at once
  S.ed=e.id?null:{...blank(),kind:e.kind,supplier:e.supplier};S.busy=false;await load();if(S.ed)focus('name');setTimeout(()=>{S.flash='';S.host.querySelector('.flash')?.classList.remove('flash')},1600)}
 catch(x){S.busy=false;S.edErr=x.message;if(x.status===409){await load();const now=S.list.find(p=>p.id===e.id);if(now)S.ed.updatedAt=now.updatedAt}draw();
  focus(/supplier/i.test(x.message)?'supplier':/per what/.test(x.message)?'unit':/price in RM/.test(x.message)?'rate':/Valid/.test(x.message)?'validUntil':'name')}}
function edit(id){const x=S.list.find(p=>p.id===id);if(!x||!canEdit()||!leave())return;S.ed={...x,rate:String(x.rate),unit:C.words(x.unit)};S.edErr='';S.arm='';draw();focus('rate')}
function click(ev){const b=ev.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.fpNew!==undefined){if(!leave())return;S.ed=blank();S.edErr='';draw();focus('name')}
 else if(d.fpCancel!==undefined){S.ed=null;S.edErr='';draw()}
 else if(d.fpSave!==undefined)save();
 else if(d.fpEdit)edit(d.fpEdit);
 else if(d.fpArm){S.arm=d.fpArm;draw();S.host.querySelector('[data-fp-keep]')?.focus()}
 else if(d.fpKeep!==undefined){S.arm='';draw()}
 else if(d.fpDelete){b.disabled=true;call('/'+encodeURIComponent(d.fpDelete)+'/delete',{}).then(()=>{S.arm='';return load()}).catch(e=>{S.arm='';S.err=e.message;draw()})}
 else if(d.fpKind!==undefined){S.kind=d.fpKind;draw()}
 else if(d.fpAgain!==undefined)load()}
function input(ev){const t=ev.target;if(t.dataset.fpF&&S.ed){S.ed[t.dataset.fpF]=t.value;if(t.dataset.fpF==='kind')draw()}else if(t.dataset.fpQ!==undefined){S.q=t.value;draw()}}
function key(ev){if(!ev.target.dataset.fpF)return;if(ev.key==='Enter'){ev.preventDefault();save()}else if(ev.key==='Escape'){ev.stopPropagation();if(leave()){S.ed=null;S.edErr='';draw()}}}
function mount(host){S.host=host;host.className='lq-app fp-app';host.addEventListener('click',click);host.addEventListener('input',input);host.addEventListener('keydown',key);draw();load()}
function go(m){const open=()=>{if(m.create&&canEdit()){S.ed=S.ed||blank();draw();focus('name')}else if(m.id){S.q='';S.kind='';S.flash=m.id;draw();S.host.querySelector(`[data-fp-row="${CSS.escape(m.id)}"]`)?.scrollIntoView({block:'center'})}};S.loaded?open():setTimeout(()=>go(m),120)}
window.BMFixedPage={mount,refresh:()=>{if(!S.ed)load()},go};
})();
