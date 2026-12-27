/* BoilerMech 1D16 — Quote Data › Fixed Prices: the prices that do not change from job to job (fumigation per container or
   per case, insurance per shipment …). A job takes one with a click (job_fixed_prices.js).
   1D20: looked at in three ways, like the other two tabs, so that it stays short with many suppliers: by service, by supplier,
   or price after price. A price opens in its place; it is typed, changed and deleted there.
   1D22: by service it is a price list: a service is one line, its prices side by side (20ft, 40ft, 40HC, CBM, case …), in each
   the lowest price of today and whose it is; a price opens what every supplier asks. The prices of a supplier for several
   sizes are typed together. Server: backend/fixed_prices.py. Styles: quote_data_ui.css and fixed_prices.css. */
(()=>{'use strict';
const API='/api/quotation-fixed-prices',C=window.BMFixedCalc,KINDS=['Fumigation','Insurance','Other service','Forwarder fee'];
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const RM=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});
const UI=window.BMQuoteUI||{},kept=(k,d)=>{try{return localStorage.getItem(k)??d}catch(_){return d}},keepIt=(k,v)=>{try{localStorage.setItem(k,v)}catch(_){}};
const PER={services:25,suppliers:25,all:40},SOON=30;
const S={host:null,list:[],loaded:false,err:'',
 // the list: how it is looked at, what narrows it, the order of each way, its page, the rows that are open
 view:/^(suppliers|all)$/.test(kept('bm.fp.view',''))?kept('bm.fp.view',''):'services',show:'valid',q:'',kind:'',sup:'',unit:'',sorts:(()=>{try{return JSON.parse(kept('bm.fp.orders','{}'))||{}}catch(_){return {}}})(),at:0,open:new Set(),moreF:false,
 ed:null,edErr:'',busy:false,arm:'',flash:'',known:false,sups:[],fees:[],imp:null,said:''};
const canEdit=()=>{const u=window.BM_CURRENT_USER;return !!u&&(u.role==='admin'||u.permissions?.quotedata==='edit')};
async function call(path,json){const o={credentials:'same-origin',cache:'no-store'};if(json!==undefined){o.method='POST';o.body=JSON.stringify(json);o.headers={'Content-Type':'application/json'}}
 const r=await fetch(API+path,o);let d={};try{d=await r.json()}catch(_){}
 if(!r.ok)throw Object.assign(new Error(d.error||(r.status===403?'Changing the prices needs Quote Data Edit access':'Not saved ('+r.status+') — try again')),{status:r.status});return d}
async function load(){try{const d=await call('');S.list=d.prices||[];S.err=''}catch(e){S.err=e.message}S.loaded=true;draw()}
/** a new price: `rates` a price for each unit it is charged by, `more` for a unit that is not offered */
const blank=()=>({id:'',kind:S.kind||'Fumigation',name:'',supplier:S.sup?supMap(S.list).get(S.sup)?.name||'':'',rates:{},more:[{rate:'',unit:''}],validUntil:'',note:''});
const typed=e=>[...Object.entries(e.rates).filter(([,r])=>String(r).trim()).map(([unit,rate])=>({unit,rate})),...e.more.filter(m=>String(m.rate).trim()||String(m.unit).trim())];
/* ── the services, the suppliers, and where a price stands (worked out once for each list) ── */
const once=fn=>{const m=new WeakMap();return x=>{let r=m.get(x);if(r===undefined){r=fn(x);m.set(x,r)}return r}};
const hk=n=>String(n||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^\p{L}\p{N}]/gu,'')||String(n||'').trim().toUpperCase();
const short=n=>String(n||'').trim().replace(/\s+(sdn\.?\s*bhd\.?|berhad|\(m\)|m\.?)\.?$/i,'').replace(/\s+(sdn\.?\s*bhd\.?)\.?$/i,'');
const dayNo=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?Date.UTC(+m[1],+m[2]-1,+m[3])/864e5:null},today=()=>{const d=new Date();return Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())/864e5};
const daysTo=x=>x.validUntil?dayNo(x.validUntil)-today():null,leftWords=n=>n<=0?'ends today':n===1?'1 day left':n+' days left';
const state=x=>x.expired?'ended':daysTo(x)!=null&&daysTo(x)<=SOON?'soon':'valid';
const byRate=(a,b)=>a.expired-b.expired||a.rate-b.rate||a.supplier.localeCompare(b.supplier);
/* 1D22 · a service is one line, its prices per 20ft, 40ft, case … stand side by side (the unit and the name without it: fixed_price_calc.js) */
const unit1=once(x=>C.unitOf(x)),base1=once(x=>C.baseName(x)),up=t=>String(t||'').toUpperCase().replace(/[^\p{L}\p{N}]+/gu,'');
const svcKey=x=>x.kind+'|'+up(base1(x)),itemKey=x=>svcKey(x)+'|'+C.words(unit1(x));
/** the same thing asked for by several suppliers: its prices (the lowest first, the ended ones last) and each supplier's lowest of today */
const itemMap=once(L=>{const m=new Map();for(const x of L){const k=itemKey(x);if(!m.has(k))m.set(k,{key:k,svc:svcKey(x),kind:x.kind,name:base1(x),unit:unit1(x),prices:[]});m.get(k).prices.push(x)}
 for(const g of m.values()){g.prices.sort(byRate);g.best=new Map();for(const x of g.prices)if(!x.expired&&!g.best.has(hk(x.supplier)))g.best.set(hk(x.supplier),x);const v=[...g.best.values()];g.low=v[0]||null;g.high=v[v.length-1]||null}return m});
const itemOf=x=>itemMap(S.list).get(itemKey(x));
/** the services: the name as most of its prices write it, what it is priced by (the containers first by size), its suppliers of today */
const svcMap=once(L=>{const m=new Map();for(const g of itemMap(L).values()){if(!m.has(g.svc))m.set(g.svc,{key:g.svc,kind:g.kind,names:new Map(),items:[]});const s=m.get(g.svc);s.items.push(g);for(const x of g.prices)s.names.set(base1(x),(s.names.get(base1(x))||0)+1)}
 for(const s of m.values()){s.name=[...s.names].sort((a,b)=>b[1]-a[1]||b[0].length-a[0].length)[0][0];s.items.sort((a,b)=>C.unitAt(a.unit)-C.unitAt(b.unit)||a.unit.localeCompare(b.unit));s.sups=new Set(s.items.flatMap(g=>[...g.best.keys()]));for(const g of s.items)g.name=s.name}return m});
const svcOf=x=>svcMap(S.list).get(svcKey(x));
const supMap=once(L=>{const m=new Map();for(const x of L){const k=hk(x.supplier);if(!m.has(k))m.set(k,{key:k,name:x.supplier,prices:[]});m.get(k).prices.push(x)}
 for(const s of m.values()){const live=s.prices.filter(x=>!x.expired),G=[...new Set(live.map(x=>itemMap(L).get(itemKey(x))))].filter(g=>g.best.size>1);
  Object.assign(s,{live,of:G.length,low:G.filter(g=>g.best.get(k0(s))&&g.best.get(k0(s)).rate-g.low.rate<.005).length,kinds:KINDS.filter(k=>live.some(x=>x.kind===k)),ends:live.filter(x=>x.validUntil).sort((a,b)=>a.validUntil.localeCompare(b.validUntil))[0]||null})}return m});
const k0=s=>s.key;
/** where a price stands: {of, at, min} among the suppliers that charge the same thing today */
function standing(x){if(x.expired)return null;const rest=[...itemOf(x).best].filter(([k])=>k!==hk(x.supplier)).map(([,y])=>y.rate);return {of:rest.length+1,at:rest.filter(v=>v<x.rate-.005).length+1,min:rest.length?Math.min(...rest):null}}
/** other words for the same thing, typed in Search */
const SAY={thc:'terminal handling',bl:'b/l','do':'delivery order',lcl:'cbm','40hq':'40hc','20gp':'20ft','40gp':'40ft',hq:'40hc'};
/** the prices of a state that fit the search and the filters */
const passes=(x,s)=>s==='all'||(s==='valid'?!x.expired:state(x)===s);
function shown(o){const f={show:S.show,kind:S.kind,...o},w=S.q.trim().toLowerCase().replace(/(\d)\s*['’]/g,'$1 ').split(/[\s,]+/).filter(Boolean);
 return S.list.filter(x=>(S.ed&&S.ed.id===x.id)||passes(x,f.show)&&(!f.kind||x.kind===f.kind)&&(!S.sup||hk(x.supplier)===S.sup)&&(!S.unit||C.words(unit1(x))===S.unit)&&w.every(t=>{const say=[x.kind,x.name,x.supplier,C.words(unit1(x)),x.unit,x.note,x.rate].join(' ').toLowerCase();return say.includes(t)||!!SAY[t]&&say.includes(SAY[t])}))}
const ORDERS={services:[['az','A to Z'],['most','Most suppliers'],['gap','Biggest difference']],suppliers:[['most','Most prices'],['low','Lowest most often'],['ends','Ends first'],['az','A to Z']],all:[['kind','Service'],['new','Newest'],['ends','Ends first'],['sup','Supplier, A to Z']]};
const orderOf=v=>ORDERS[v].some(o=>o[0]===S.sorts[v])?S.sorts[v]:ORDERS[v][0][0],kindNo=x=>KINDS.indexOf(x.kind);
const gap=s=>Math.max(-1,...s.items.map(g=>g.low&&g.best.size>1?g.high.rate/g.low.rate-1:-1)),byName=(a,b)=>a.name.localeCompare(b.name);
const serviceRows=L=>[...new Set(L.map(svcOf))].sort((a,b)=>kindNo(a)-kindNo(b)||({most:b.sups.size-a.sups.size,gap:gap(b)-gap(a)}[orderOf('services')]||0)||byName(a,b));
const supplierRows=L=>[...new Set(L.map(x=>supMap(S.list).get(hk(x.supplier))))].sort({most:(a,b)=>b.live.length-a.live.length||a.name.localeCompare(b.name),low:(a,b)=>b.low-a.low||a.name.localeCompare(b.name),ends:(a,b)=>((a.ends||{}).validUntil||'9').localeCompare((b.ends||{}).validUntil||'9')||a.name.localeCompare(b.name),az:(a,b)=>a.name.localeCompare(b.name)}[orderOf('suppliers')]);
const priceRows=L=>L.slice().sort({kind:(a,b)=>kindNo(a)-kindNo(b)||base1(a).localeCompare(base1(b))||C.unitAt(unit1(a))-C.unitAt(unit1(b))||byRate(a,b),new:(a,b)=>String(b.updatedAt||'').localeCompare(String(a.updatedAt||'')),ends:(a,b)=>a.expired-b.expired||(a.validUntil||'9').localeCompare(b.validUntil||'9'),sup:(a,b)=>a.supplier.localeCompare(b.supplier)||kindNo(a)-kindNo(b)||base1(a).localeCompare(base1(b))||C.unitAt(unit1(a))-C.unitAt(unit1(b))}[orderOf('all')]);
const uniq=a=>[...new Map(a.filter(Boolean).map(x=>[x.toUpperCase(),x])).values()];
const suppliers=()=>uniq([...S.list.map(x=>x.supplier),...S.sups]);
const feeNames=()=>uniq([...S.list.filter(x=>x.kind===S.ed?.kind).map(x=>S.ed.id?x.name:base1(x)),...(S.ed?.kind==='Forwarder fee'?S.fees:[])]);
/** the suppliers and the fee names already used in jobs, offered while typing (read once, when a price is typed) */
async function known(){if(S.known)return;S.known=true;const g=async u=>{try{const r=await fetch(u,{credentials:'same-origin'});return r.ok?await r.json():{}}catch(_){return {}}};
 const [a,b]=await Promise.all([g('/api/quotation-lorry-quotes'),g('/api/quotation-board/scenarios')]);S.sups=uniq([...(a.quotes||[]).map(q=>q.supplier),...(a.suppliers||[])]);
 S.fees=uniq((b.scenarios||[]).flatMap(x=>(x.sections||[]).flatMap(s=>(s.fees||[]).map(f=>f.name)))).filter(n=>!/fumigat|insuran/i.test(n)).sort((x,y)=>x.localeCompare(y));lists()}
function lists(){const o=l=>l.map(n=>`<option value="${esc(n)}">`).join('');for(const [id,l] of [['fpSup',suppliers()],['fpFee',feeNames()]]){const el=S.host.querySelector('#'+id);if(el)el.innerHTML=o(l)}}
/* ── a price: one row, and the same row as a form ── */
/** 1D22 · a new price: whose, for what, and a price for each unit it is charged by: only the ones that are written are saved */
const USUAL={Fumigation:['20FT','40FT','40HC','CBM','CASE'],Insurance:['SHIPMENT','CONT'],'Other service':['20FT','40FT','40HC','SHIPMENT','TRIP'],'Forwarder fee':['CBM','20FT','40FT','40HC','B/L','SET','SHIPMENT']};
const NAMES={Fumigation:'e.g. Fumigation',Insurance:'e.g. Marine insurance','Other service':'e.g. Cargo survey','Forwarder fee':'e.g. Document fee'};
function offered(e){const s=svcMap(S.list).get(e.kind+'|'+up(e.name)),have=s?s.items.map(g=>g.unit):[];return [...new Set([...(USUAL[e.kind]||[]),...have,...Object.keys(e.rates)])].sort((a,b)=>C.unitAt(a)-C.unitAt(b))}
/** what the supplier of the form asks for it already, per this unit */
const already=(e,u)=>{const g=itemMap(S.list).get(e.kind+'|'+up(e.name)+'|'+C.words(u)),x=g&&e.supplier.trim()?g.prices.find(x=>hk(x.supplier)===hk(e.supplier)):null;return x?`has ${RM(x.rate)}${x.expired?', ended':''}`:''};
const rateBox=(e,u)=>`<label class="ql-f"><span>per ${esc(C.unitHead(u))}</span><input data-fp-r="${esc(u)}" value="${esc(e.rates[u]||'')}" inputmode="decimal" placeholder="—" autocomplete="off" aria-label="Price in RM per ${esc(C.words(u))}"><small title="Its price in the list. Change it there">${already(e,u)}</small></label>`;
/** another service or supplier is written: the units the service has are offered, without drawing the page (the cursor may be on its way to a box or to Save) */
function boxes(){const h=S.host.querySelector('.fp-rates'),e=S.ed;if(!h||!e||e.id)return;for(const u of offered(e)){const i=h.querySelector(`[data-fp-r="${CSS.escape(u)}"]`);if(i)i.nextElementSibling.textContent=already(e,u);else h.querySelector('.fp-other').insertAdjacentHTML('beforebegin',rateBox(e,u))}lists()}
function newForm(e){const F=(l,inner,c)=>`<label class="ql-f${c?' '+c:''}"><span>${l}</span>${inner}</label>`,f=(k,ph,extra)=>`<input data-fp-f="${k}" value="${esc(e[k])}" placeholder="${ph}" autocomplete="off" ${extra||''}>`;
 return `<div class="fp-ed fp-many" role="group"${S.busy?' inert':''} aria-label="A new price"><div class="ql-fields">${F('Service',`<select data-fp-f="kind" aria-label="Service">${KINDS.map(k=>`<option${e.kind===k?' selected':''}>${k}</option>`).join('')}</select>`,'k')}
  ${F('What is charged',f('name',NAMES[e.kind]||'','maxlength="160" list="fpFee" aria-label="What is charged"'),'grow')}${F('Supplier',f('supplier','Who charges it','maxlength="80" list="fpSup" aria-label="Supplier"'),'wide')}
  ${F('Valid until',`<input type="date" data-fp-f="validUntil" value="${esc(e.validUntil)}" aria-label="Valid until, empty when there is no end date">`,'n')}</div>
  <fieldset class="fp-rates"><legend>Price in RM <small>fill in the ones it has</small></legend>${offered(e).map(u=>rateBox(e,u)).join('')}
   ${e.more.map((m,i)=>`<span class="fp-other"><label class="ql-f"><span>other price</span><input data-fp-m="${i}" data-k="rate" value="${esc(m.rate)}" inputmode="decimal" placeholder="—" autocomplete="off" aria-label="Another price in RM"></label><label class="ql-f"><span>per</span><input data-fp-m="${i}" data-k="unit" value="${esc(m.unit)}" maxlength="40" list="fpUnit" placeholder="e.g. trip" autocomplete="off" aria-label="Per"></label></span>`).join('')}</fieldset>
  <div class="ql-fields">${F('Note',f('note','Optional','maxlength="300" aria-label="Note"'),'grow')}<div class="fp-act"><button type="button" class="ql-btn ql-main" data-fp-save ${S.busy?'disabled':''}>${S.busy?'Saving…':'Save'}</button><button type="button" class="ql-btn" data-fp-cancel>Cancel</button></div></div>
  ${S.edErr?`<p class="fp-err" role="alert">${esc(S.edErr)}</p>`:''}</div>`}
/** the form a price is changed in, in the place of its row */
function editRow(x){const f=(k,ph,extra)=>`<input data-fp-f="${k}" value="${esc(x[k])}" placeholder="${ph}" autocomplete="off" ${extra||''}>`,F=(l,inner,c)=>`<label class="ql-f${c?' '+c:''}"><span>${l}</span>${inner}</label>`;const PH={Fumigation:'e.g. Fumigation, 40ft container',Insurance:'e.g. Marine insurance','Other service':'e.g. Cargo survey','Forwarder fee':'e.g. Document fee'};
 return `<div class="fp-ed" role="group"${S.busy?' inert':''} aria-label="${x.id?'Change this price':'A new price'}"><div class="ql-fields">${F('Service',`<select data-fp-f="kind" aria-label="Service">${KINDS.map(k=>`<option${x.kind===k?' selected':''}>${k}</option>`).join('')}</select>`,'k')}
  ${F('What is charged',f('name',PH[x.kind]||'','maxlength="160" list="fpFee" aria-label="What is charged"'),'grow')}${F('Supplier',f('supplier','Who charges it','maxlength="80" list="fpSup" aria-label="Supplier"'),'wide')}
  ${F('Price (RM)',f('rate','300.00','inputmode="decimal" aria-label="Price in RM"'),'n')}${F('Per',f('unit','40ft container','maxlength="40" list="fpUnit" aria-label="Per"'),'n')}
  ${F('Valid until',`<input type="date" data-fp-f="validUntil" value="${esc(x.validUntil)}" aria-label="Valid until, empty when there is no end date">`,'n')}${F('Note',f('note','Optional','maxlength="300" aria-label="Note"'),'wide')}
  <div class="fp-act"><button type="button" class="ql-btn ql-main" data-fp-save ${S.busy?'disabled':''}>${S.busy?'Saving…':'Save'}</button><button type="button" class="ql-btn" data-fp-cancel>Cancel</button></div></div>
  ${x.id?`<div class="fp-del">${S.arm===x.id?`<span>Delete this price for good?</span><button type="button" class="ql-btn sm danger" data-fp-delete="${esc(x.id)}">Delete it</button><button type="button" class="ql-btn sm" data-fp-keep>Keep it</button>`:`<button type="button" class="ql-btn sm danger" data-fp-arm="${esc(x.id)}">Delete this price</button>`}</div>`:''}
  ${S.edErr?`<p class="fp-err" role="alert">${esc(S.edErr)}</p>`:''}</div>`}
const until=x=>x.expired?`<span class="ql-pill t-end">Ended ${esc(day(x.validUntil))}</span>`:!x.validUntil?'<span class="ql-mute">No end date</span>':state(x)==='soon'?`<span class="t-soon">${esc(day(x.validUntil))}</span> <small class="b t-soon">${leftWords(daysTo(x))}</small>`:esc(day(x.validUntil));
const stands=x=>{const s=standing(x);return !s?'':s.of<2?'<span class="ql-mute">The only one</span>':s.at===1?`<span class="t-ok">Lowest</span> of ${s.of}`:`<span title="RM ${RM(x.rate-s.min)} more than the lowest of ${s.of} suppliers">+RM ${RM(x.rate-s.min)}</span>`};
/** how: 'all' (says everything) or 'item' (under its service; me: the supplier it is looked at from) */
function row(x,how,me){const ed=canEdit();if(S.ed&&S.ed.id===x.id)return editRow(S.ed);const name=`<b>${esc(base1(x))}</b>`,note=x.note?`<small class="b">${esc(x.note)}</small>`:'';
 return `<div class="ql-tr${x.expired?' ql-off':''}${S.flash===x.id?' flash':''}${me&&hk(x.supplier)===me?' me':''}" data-fp-row="${esc(x.id)}">${how==='all'?`<span class="k">${esc(x.kind)}</span>`:''}${how==='item'?`<span class="w"><b>${esc(short(x.supplier))}</b>${note}</span>`:`<span class="w">${name}${note}</span>`}
  ${how==='all'?`<span class="s">${esc(short(x.supplier))}</span>`:''}<span class="ql-n r"><b>${RM(x.rate)}</b></span>${how==='item'?'':`<span class="u">${esc(C.words(unit1(x)))}</span>`}<span class="p">${stands(x)}</span><span class="v">${until(x)}</span>
  ${ed?`<span class="fp-act"><button type="button" class="ql-btn sm" data-fp-edit="${esc(x.id)}" title="Change or delete this price" aria-label="Change ${esc(base1(x))} per ${esc(C.words(unit1(x)))}, ${esc(x.supplier)}">Edit</button></span>`:''}</div>`}
const CAR='<svg class="ql-go" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 9 7 7 7-7"/></svg>';
/** a price or a supplier that opens in its place */
const isOpen=(k,n)=>S.open.has(k)||n===1;
/* 1D22 · the price list: a table for each kind of service, a service a row, a column for each size (CBM, 20ft, 40ft, 40HC …)
   that several of its prices have. What is charged per case, B/L, set … says so in its cell: one column for all of them */
const hostW=()=>(S.host&&S.host.clientWidth)||1216,FIRST=()=>hostW()<860?170:hostW()<1080?200:280,tight=N=>hostW()<FIRST()+N*122;
function unitCols(rows,vis){const n=new Map(),many=new Set(),of=s=>s.items.filter(g=>vis.has(g));for(const s of rows){const I=of(s),z=I.filter(g=>C.isSize(g.unit)).length;for(const g of I){n.set(g.unit,(n.get(g.unit)||0)+1);if(z>1)many.add(g.unit)}}
 const W=hostW(),fit=W<560?99:Math.max(3,Math.floor((W-FIRST())/122)),byAt=(a,b)=>C.unitAt(a)-C.unitAt(b)||a.localeCompare(b);let cols=[...n.keys()].filter(u=>C.isSize(u)&&(n.get(u)>1||many.has(u))).sort(byAt);
 const rest=()=>Math.max(0,...rows.map(s=>of(s).filter(g=>!cols.includes(g.unit)).length));
 const main=u=>{const i=['40HC','20FT','40FT','CBM'].indexOf(u);return i<0?9:i};   // little room: as many services with each, the usual containers keep their column
 if(cols.length+Math.min(1,rest())>fit)cols=cols.slice().sort((a,b)=>n.get(b)-n.get(a)||main(a)-main(b)||byAt(a,b)).slice(0,fit-1).sort(byAt);
 // beside the names stands what more of the services of this kind have: a size, or another unit (by the whole list: a search does not move them)
 const o=[...n.keys()].filter(u=>!cols.includes(u)),all=[...svcMap(S.list).values()].filter(s=>s.kind===rows[0].kind),has=t=>all.filter(s=>s.items.some(g=>C.isSize(g.unit)===t)).length,first=has(false)>has(true);
 return o.length===1?{cols:first&&!C.isSize(o[0])?[o[0],...cols]:[...cols,o[0]].sort((a,b)=>C.isSize(b)-C.isSize(a)||byAt(a,b)),rest:0,first}:{cols,rest:Math.min(rest(),Math.max(1,fit-cols.length)),first}}
/** the heading of a column: "20ft", "40HC", "per case" */
const head=u=>C.isSize(u)?C.unitHead(u):'per '+C.unitHead(u);
/** one price of the list: the lowest that counts today; a search or a supplier picked can leave the lowest out: then how it stands is said.
 *  o: {found: the prices looked for, part: not simply the lowest of today, sup: the list is one supplier's (its name is not repeated)} */
function priceCell(g,o,key,open,name){const x=(o.part?o.found.filter(y=>itemOf(y)===g).sort(byRate)[0]:null)||g.low||g.prices[0],n=g.best.size,s=standing(x),st=state(x),low=!!s&&s.of>1&&s.at===1;
 const vs=!s||s.of<2?o.sup&&s?'the only one':'':low?`<span class="t-ok">lowest${o.sup?' of '+s.of:''}</span>`:`<span class="nb">+${Math.round((x.rate/s.min-1)*100)||'&lt;1'}%</span>`;
 const say=[o.sup?'':esc(short(x.supplier)),o.part?vs:n>1?`<span class="nb">${n} suppliers</span>`:'',st==='soon'?`<span class="t-soon">${leftWords(daysTo(x))}</span>`:st==='ended'?`<span class="t-end">ended ${esc(day(x.validUntil))}</span>`:o.sup&&x.validUntil?`<span class="nb">until ${esc(day(x.validUntil))}</span>`:''].filter(Boolean).join(', ');
 const tip=`${g.name} per ${C.words(g.unit)}: RM ${RM(x.rate)} from ${x.supplier}${n>1?`. ${n} suppliers, RM ${RM(g.low.rate)} to RM ${RM(g.high.rate)}`:''}.${x.note?' '+x.note+'.':''} Click to see every supplier`;
 return `<button type="button" class="${[open?'on':'',o.part&&low?'low':'',x.expired?'off':''].filter(Boolean).join(' ')}" data-fp-open="${esc(key)}" aria-expanded="${open}" title="${esc(tip)}"><span>${name?`<i>${esc(name)}</i> `:''}<b>${RM(x.rate)}</b></span><small>${say}</small></button>`}
/** the tables of some services, one for each kind. o as above, and vis: what they are shown with, pre: before the keys of what opens (a supplier's own), all: the services of every page */
function cards(rows,o){const {vis}=o,G=KINDS.map(k=>({k,rows:rows.filter(s=>s.kind===k),n:(o.all||rows).filter(s=>s.kind===k).length})).filter(g=>g.rows.length).map(g=>({...g,...unitCols(g.rows,vis)}));
 const N=Math.max(3,...G.map(g=>g.cols.length+g.rest)),lone=!o.sup&&vis.size===1?[...vis][0]:null;
 return G.map(g=>{const c=g.cols,R0=g.rest,Z=N-c.length-R0,fill=t=>Z?`<${t}${Z>1?` colspan="${Z}"`:''} class="z"></${t}>`:'';
  const col=(a,o)=>g.first?o+a:a+o,cell=(u,X)=>`<td data-l="${esc(u)}"${X.length>1?' class="many"':''}>${X.join('')}</td>`;
  return `<table class="ql-card names fp-card${tight(N)?' loads':''}"><colgroup><col style="width:${Math.max(FIRST(),Math.min(380,Math.round(hostW()-N*200)))}px">${'<col>'.repeat(N)}</colgroup><thead><tr><th scope="col">${esc(g.k)}&ensp;<small>${UI.count(g.n,'service')}</small></th>${col(c.map(u=>`<th scope="col" class="n">${esc(head(u))}</th>`).join(''),R0?`<th${R0>1?` colspan="${R0}"`:''} scope="col" class="n">${c.length?'Other units':'Price'}</th>`:'')}${fill('td')}</tr></thead><tbody>
  ${g.rows.map(s=>{const I=s.items.filter(x=>vis.has(x)),X=I.filter(x=>!c.includes(x.unit)),open=I.find(x=>isOpen((o.pre||'')+x.key)||x===lone),gone=o.sup?0:I.reduce((a,x)=>a+x.prices.filter(y=>y.expired).length,0),live=I.some(x=>x.low),sized=I.some(x=>c.includes(x.unit)&&C.isSize(x.unit)),one=(x,n)=>priceCell(x,o,(o.pre||'')+x.key,x===open,n?'per '+C.unitHead(x.unit):'');
   // the units that have no column stand side by side, what has no room under the last one
   const others=[...Array(R0)].map((_,i)=>{const Y=i<R0-1?X.slice(i,i+1):X.slice(i);return Y.length?cell(Y.length>1?'':'per '+C.unitHead(Y[0].unit),Y.map(x=>one(x,1))):'<td class="none"></td>'}).join('');
   return `<tr${open?' class="open"':''}><th scope="row"><b>${esc(s.name)}</b>${live?gone?`<small class="b">${gone} ended</small>`:'':'<small class="b">none valid today</small>'}</th>${col(c.map(u=>{const x=I.find(y=>y.unit===u);return x?cell(head(u),[one(x)]):`<td class="none">${sized&&C.isSize(u)?'<span aria-hidden="true">–</span>':''}</td>`}).join(''),others)}${fill('td')}</tr>${open?`<tr class="in"><td colspan="${N+1}">${openHtml(open,(o.pre||'')+open.key,o.sup)}</td></tr>`:''}`}).join('')}</tbody></table>`}).join('')}
function servicesHtml(L){const R=serviceRows(L),P=UI.pageOf(R,S.at,PER.services),part=!!S.q.trim()||!!S.sup||S.show==='soon'||S.show==='ended';S.at=P.at;
 return `<section class="ql-list fp-list" aria-label="Fixed prices by service"><div class="ql-cap"><span>${part?'The prices found':'The lowest price today'}, in RM.<span class="ql-wideonly"> Click a price for every supplier.</span></span></div>${cards(P.rows,{vis:new Set(L.map(itemOf)),found:L,part,all:R})}${UI.pager(R.length,P.at,PER.services,'data-fp-at','service')}</section>`}
/** what every supplier asks for one thing, under its row */
const openHtml=(g,key,sup)=>`<div class="fp-in fp-of-item" data-fp-in="${esc(key)}"><div class="fp-inh"><b>${esc(g.name)}, per ${esc(C.words(g.unit))}</b>${canEdit()&&!S.ed?`<button type="button" class="ql-btn sm" data-fp-also="${esc(g.key)}">Add another supplier’s price</button>`:''}<button type="button" class="ql-link" data-fp-open="${esc(key)}">Close</button></div>${g.prices.map(x=>row(x,'item',sup)).join('')}</div>`;
/** 1D22 · under a supplier: the price list again, with its own prices and how each stands among the others */
const own=(s,L)=>cards([...new Set(L.map(svcOf))].sort((a,b)=>kindNo(a)-kindNo(b)||byName(a,b)),{vis:new Set(L.map(itemOf)),found:L,part:true,sup:s.key,pre:'p:'+s.key+'>'});
function suppliersHtml(L){const R=supplierRows(L),P=UI.pageOf(R,S.at,PER.suppliers),set=new Set(L);S.at=P.at;
 return `<section class="ql-list fp-sups" aria-label="Fixed prices by supplier"><div class="ql-lh"><span>Supplier</span><span class="ql-n">Prices</span><span class="ql-n">Lowest for</span><span>Ends first</span><span></span></div>
  ${P.rows.map(s=>{const k='s:'+s.key,open=isOpen(k,R.length),gone=s.prices.length-s.live.length,e=s.ends;
   return `<div class="ql-tr${open?' open':''}" data-go data-fp-open="${esc(k)}"><span class="w"><button type="button" class="ql-name" data-fp-open="${esc(k)}" aria-expanded="${open}">${esc(short(s.name))}</button>${s.kinds.length?`<small class="b">${esc(s.kinds.join(', '))}</small>`:''}</span>
    <span class="ql-n q">${s.live.length||'<span class="ql-off">0</span>'}<span class="ql-q"> price${s.live.length===1?'':'s'}</span>${gone?`<small class="b">${gone} ended</small>`:''}</span><span class="ql-n r">${s.low?`<b class="t-ok">${s.low}</b> <small>of ${s.of}</small>`:`<span class="ql-off">${s.of?`none <small>of ${s.of}</small>`:'—'}</span>`}<span class="ql-q"> lowest</span></span>
    <span class="v">${e?until(e):'<span class="ql-mute">No end date</span>'}</span>${CAR}</div>
    ${open?`<div class="fp-in fp-of-sup" data-fp-in="${esc(k)}">${own(s,s.prices.filter(x=>set.has(x)))}${canEdit()&&!S.ed?`<div class="ql-foot"><button type="button" class="ql-btn sm" data-fp-also="${esc(k)}">Add a price of this supplier</button></div>`:''}</div>`:''}`}).join('')}
  ${UI.pager(R.length,P.at,PER.suppliers,'data-fp-at','supplier')}</section>`}
function allHtml(L){const R=priceRows(L),P=UI.pageOf(R,S.at,PER.all);S.at=P.at;
 return `<section class="ql-list fp-all" aria-label="All fixed prices"><div class="ql-lh"><span>Service</span><span>What is charged</span><span>Supplier</span><span class="ql-n">Price (RM)</span><span>Per</span><span>Among the suppliers</span><span>Valid until</span>${canEdit()?'<span></span>':''}</div>${P.rows.map(x=>row(x,'all')).join('')}${UI.pager(R.length,P.at,PER.all,'data-fp-at','price')}</section>`}
/* 1D19 · Import from Excel: the file is read into rows to check (backend/fixed_price_import.py); only the ticked ones are saved */
const plural=(n,w)=>`${n} ${w}${n===1?'':'s'}`;
function impHtml(){const m=S.imp;if(!m)return '';
 if(!m.rows)return `<section class="ql-list fp-imp"><p ${m.err?'class="fp-err" role="alert"':'role="status"'}>${m.err?esc(m.err):`Reading ${esc(m.file)}…`}</p>${m.err?'<div class="fp-impb"><button type="button" class="ql-btn" data-fp-impno>Close</button></div>':''}</section>`;
 const k=m.counts,on=t=>m.rows.filter(x=>x.on&&x.state===t).length,a=on('new'),c=on('change'),R=m.rows.filter(x=>x.state!=='same');
 const what=[k.new?`${k.new} new`:'',k.change?`${k.change} with another price or date than here`:'',k.same?`${k.same} already here`:'',k.bad?`${k.bad} that cannot be used`:''].filter(Boolean).join(', ');
 return `<section class="ql-list fp-imp"><div class="fp-imph"><div><h2>Check the prices of ${esc(m.file)}</h2><p>${esc(what)}.${m.more?` Only the first ${m.rows.length} rows were read; import the other ${m.more} in a second file.`:''} Nothing is saved until you press the button.</p></div>
  <div class="fp-impb"><button type="button" class="ql-btn" data-fp-impno>Cancel</button>${R.length>k.bad?`<button type="button" class="ql-btn ql-main" data-fp-impgo ${m.busy||!(a+c)?'disabled':''}>${m.busy?'Saving…':a&&c?`Add ${a} and change ${c}`:c?`Change ${plural(c,'price')}`:`Add ${plural(a,'price')}`}</button>`:''}</div></div>
  ${m.err?`<p class="fp-err" role="alert">${esc(m.err)}</p>`:''}
  ${R.length?`<table class="fp-table"><thead><tr><th>Service</th><th>What is charged</th><th>Supplier</th><th class="num">Price (RM)</th><th>Per</th><th>Valid until</th><th>Save</th></tr></thead><tbody>${m.rows.map((x,i)=>{if(x.state==='same')return '';const p=x.price,bad=x.state==='bad',w=x.was||{};
   return `<tr class="${bad?'fp-bad':x.on?'':'old'}"><td data-l="Service">${bad||x.state==='change'?esc(p.kind):`<select data-fp-impk="${i}" aria-label="Service of row ${x.row}">${KINDS.map(n=>`<option${n===p.kind?' selected':''}>${n}</option>`).join('')}</select>`}</td>
    <td data-l="What is charged"><span><b>${esc(p.name||'—')}</b>${p.note?`<small>${esc(p.note)}</small>`:''}</span></td><td data-l="Supplier">${esc(p.supplier||'—')}</td>
    <td data-l="Price (RM)" class="num"><span><b>${bad?esc(p.rate||'—'):RM(p.rate)}</b>${x.state==='change'&&w.rate!==p.rate?`<small>now ${RM(w.rate)}</small>`:''}</span></td><td data-l="Per">${esc(C.words(p.unit)||'—')}</td>
    <td data-l="Valid until"><span>${p.validUntil?esc(day(p.validUntil)||p.validUntil):'<span class="ql-mute">No end date</span>'}${x.state==='change'&&(w.validUntil||'')!==p.validUntil?`<small>now ${w.validUntil?esc(day(w.validUntil)):'no end date'}</small>`:''}</span></td>
    <td data-l="Save">${bad?`<small class="fp-why">Row ${x.row}: ${esc(x.why)}</small>`:`<label class="fp-tick"><input type="checkbox" data-fp-impt="${i}" ${x.on?'checked':''}> ${x.state==='change'?'Change it':'Add'}</label>`}</td></tr>`}).join('')}</tbody></table>`:''}</section>`}
async function impRead(f){if(!f||!canEdit()||!leave())return;S.ed=null;S.edErr='';S.said='';const m=S.imp={file:f.name};draw();
 try{const r=await fetch(API+'/read',{method:'POST',credentials:'same-origin',cache:'no-store',body:f,headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(f.name)}});let d={};try{d=await r.json()}catch(_){}
  if(!r.ok)throw new Error(d.error||'The file was not read ('+r.status+'). Try again');if(S.imp!==m)return;
  Object.assign(m,d);m.rows.forEach(x=>{x.on=x.state==='new'||x.state==='change'})}
 catch(e){m.err=e.message}if(S.imp===m)draw()}
async function impSave(){const m=S.imp;if(!m||m.busy)return;const items=m.rows.filter(x=>x.on&&(x.state==='new'||x.state==='change')).map(x=>({price:x.price,id:x.id,stamp:x.stamp}));if(!items.length)return;
 m.busy=true;m.err='';draw();
 try{const d=await call('/import',{items});S.imp=null;S.said=[d.made?plural(d.made,'price')+' added':'',d.changed?plural(d.changed,'price')+' changed':''].filter(Boolean).join(', ')+'.';Object.assign(S,{kind:'',q:'',sup:'',unit:'',at:0});await load()}
 catch(e){m.busy=false;m.err=e.message;draw()}}
/* ── the page ── */
function draw(){const h=S.host;if(!h)return;if(UI.fit)UI.fit(h);const ed=canEdit(),a=document.activeElement;const key=a&&h.contains(a)?a.dataset.fpF||(a.dataset.fpQ!==undefined?'*q':a.dataset.fpR?'*r'+a.dataset.fpR:a.dataset.fpM?'*m'+a.dataset.fpM+a.dataset.k:''):'',at=key&&a.selectionStart!=null?a.selectionStart:null;
 const add=S.ed&&!S.ed.id,none=S.loaded&&!S.list.length,live=S.list.filter(x=>!x.expired),sups=supMap(S.list),L=shown(),pre=shown({kind:''}),unit=X=>S.view==='services'?serviceRows(X).length:S.view==='suppliers'?supplierRows(X).length:X.length;
 const cnt=s=>S.list.filter(x=>passes(x,s)).length,unitsU=[...new Set(S.list.map(unit1))].sort((a,b)=>C.unitAt(a)-C.unitAt(b)||a.localeCompare(b)).map(C.words),on=[S.sup,S.unit].filter(Boolean).length,narrowed=S.q.trim()||S.kind||S.sup||S.unit;
 const states=[['valid','Valid now','ok'],['soon',`Ending in ${SOON} days`,'soon'],['ended','Ended','end'],['all','All prices','']].map(([k,w,t])=>[k,w,cnt(k),t]).filter(([k,,n])=>n||k==='valid'||k==='all'||k===S.show);
 h.innerHTML=`<section class="ql-head"><div><h2>Fixed Prices</h2><p>${S.list.length?`<b>${live.length}</b> price${live.length===1?'':'s'} valid today for <b>${new Set(live.map(svcKey)).size}</b> service${new Set(live.map(svcKey)).size===1?'':'s'}, from <b>${new Set(live.map(x=>hk(x.supplier))).size}</b> supplier${new Set(live.map(x=>hk(x.supplier))).size===1?'':'s'}. A job lists the ones it can use.`:'Prices that stay the same from job to job, like fumigation per container or a forwarder’s document fee. A job lists the ones it can use, with the quantity worked out.'}</p></div>
  <div class="ql-acts">${S.list.length&&window.BMQuoteData?'<button type="button" class="ql-btn" data-fp-xlsx title="The prices listed below, as an Excel file">Export to Excel</button>':''}${ed&&!S.imp?`<label class="ql-btn" title="A price list in Excel or CSV, with a heading row: Service, What is charged, Supplier, Price (RM), Per, Valid until"><input type="file" class="lq-file" data-fp-file accept=".xlsx,.xlsm,.xls,.csv" aria-label="Import from Excel">Import from Excel</label>`:''}${ed&&!add&&!S.imp?'<button type="button" class="ql-btn ql-main" data-fp-new>Add a price</button>':''}</div></section>
 ${S.err?`<p class="fp-err ql-note" role="alert">${esc(S.err)} <button type="button" class="ql-link" data-fp-again>Try again</button></p>`:''}
 ${S.said?`<p class="fp-said" role="status">${esc(S.said)}</p>`:''}
 ${S.imp?impHtml():none&&!add?`<section class="ql-list"><div class="ql-none"><span>No fixed price yet.${ed?' Add the first one, for example fumigation of a 40ft container, or import a price list from Excel with the headings Service, What is charged, Supplier, Price (RM), Per and Valid until.':''}</span></div></section>`:!S.loaded?'<div class="ql-box ql-mute">Reading the prices…</div>':`
 ${add?`<section class="ql-box fp-new"><div class="ql-ph"><h3>A new price <small>one supplier, a price for each size it has</small></h3></div>${newForm(S.ed)}</section>`:''}
 ${S.list.length?`<div class="ql-bar">${UI.views([['services','Services',serviceRows(L).length],['suppliers','Suppliers',supplierRows(L).length],['all','All prices',L.length]],S.view,'data-fp-view')}${UI.seg([['','All',unit(pre)],...KINDS.map(k=>[k,k,unit(shown({kind:k}))])],S.kind,'data-fp-kind','Which service')}</div>
  <section class="ql-tools${S.moreF?' open':''}" role="search"><div class="ql-fields"><label class="ql-f grow"><span>Search</span><input type="search" data-fp-q value="${esc(S.q)}" placeholder="Service, supplier or unit" aria-label="Find a price" autocomplete="off"></label>
   <button type="button" class="ql-btn ql-more" data-fp-moref aria-expanded="${!!S.moreF}">${S.moreF?'Fewer filters':`More filters${on?` (${on} on)`:''}`}</button>
   ${sups.size>1?UI.field('Supplier','data-fp-sup',[['','Every supplier'],...[...sups.values()].sort((a,b)=>a.name.localeCompare(b.name)).map(s=>[s.key,short(s.name)])],S.sup,'wide'):''}${unitsU.length>1?UI.field('Per','data-fp-unit',[['','Any unit'],...unitsU.map(u=>[u,u])],S.unit):''}${UI.field('Order','data-fp-sort',ORDERS[S.view],orderOf(S.view))}</div>
   ${UI.states(states,S.show,'data-fp-show')}</section>`:''}
 ${!L.length?S.list.length?`<section class="ql-list"><div class="ql-none"><span>${S.show==='soon'&&!narrowed?`No price ends in the next ${SOON} days.`:'No price matches.'}</span>${S.show!=='all'||narrowed?'<button type="button" class="ql-btn sm" data-fp-showall>Show all prices</button>':''}</div></section>`:'':S.view==='services'?servicesHtml(L):S.view==='suppliers'?suppliersHtml(L):allHtml(L)}`}
 <datalist id="fpSup"></datalist><datalist id="fpFee"></datalist><datalist id="fpUnit">${C.CHOICES.map(n=>`<option value="${esc(n)}">`).join('')}</datalist>`;
 if(S.ed){lists();known()}
 if(key){const n=key==='*q'?h.querySelector('[data-fp-q]'):key.startsWith('*r')?h.querySelector(`[data-fp-r="${CSS.escape(key.slice(2))}"]`):key.startsWith('*m')?h.querySelector(`[data-fp-m="${key[2]}"][data-k="${key.slice(3)}"]`):h.querySelector(`[data-fp-f="${key}"]`);if(n){n.focus({preventScroll:true});if(at!=null)try{n.setSelectionRange(at,at)}catch(_){}}}}
/** one price of a service open at a time (p:SUPPLIER> before the key: under that supplier) */
function openOne(k){const pre=/^p:[^>]*>/.exec(k)?.[0]||'',g=itemMap(S.list).get(k.slice(pre.length));if(g)for(const x of svcMap(S.list).get(g.svc).items)S.open.delete(pre+x.key);S.open.add(k)}
/** a price is shown wherever it is: its service open, the page of the list it is on, the filters off when they hide it. Nothing moves when it is on the page already */
function reveal(id){const x=S.list.find(p=>p.id===id);if(!x)return;S.flash=id;if(S.host?.querySelector(`[data-fp-row="${CSS.escape(id)}"]`))return;if(!shown().some(p=>p.id===id))Object.assign(S,{show:x.expired?'all':'valid',q:'',kind:'',sup:'',unit:''});
 const k=hk(x.supplier),R=S.view==='services'?serviceRows(shown()):S.view==='suppliers'?supplierRows(shown()):priceRows(shown()),i=S.view==='services'?R.indexOf(svcOf(x)):S.view==='suppliers'?R.findIndex(s=>s.key===k):R.indexOf(x);
 if(S.view==='services')openOne(itemKey(x));else if(S.view!=='all'){S.open.add('s:'+k);openOne('p:'+k+'>'+itemKey(x))}S.at=Math.max(0,Math.floor(i/PER[S.view]))}
const seen=id=>{const r=S.host.querySelector(`[data-fp-row="${CSS.escape(id)}"]`);if(!r)return;const b=r.getBoundingClientRect();if(b.top<70||b.bottom>innerHeight-20)r.scrollIntoView({block:'center'})};
/** 1D19 · the prices listed, as an Excel file */
async function xlsx(b){const L=priceRows(shown());if(!L.length||b.disabled)return;b.disabled=true;
 try{await window.BMQuoteData.excel('Fixed prices '+window.BMQuoteData.today(),[{name:'Fixed prices',title:'Fixed prices',sub:`${L.length} price${L.length===1?'':'s'}`,filter:true,wide:true,columns:[['Service',16],['What is charged',34],['Supplier',28],['Price (RM)',14,'money'],['Per',18],['Valid until',14,'date'],['Note',36]].map(([t,w,k])=>({t,w,k})),
  rows:L.map(x=>[x.kind,x.name,x.supplier,x.rate,C.words(unit1(x)),x.validUntil||'No end date',x.note])}])}
 catch(e){S.err=e.message;draw();return}b.disabled=false}
const focus=k=>S.host.querySelector(`[data-fp-f="${k}"]`)?.focus();
const dirty=()=>{if(!S.ed)return false;const o=S.ed.id?S.list.find(x=>x.id===S.ed.id):null;return o?['kind','name','supplier','rate','unit','validUntil','note'].some(k=>String(S.ed[k])!==String(k==='unit'?C.words(o[k]):o[k])):!S.ed.id&&!!(S.ed.note||typed(S.ed).length||S.ed.name&&!S.ed.kept)};
const leave=()=>!dirty()||confirm('The price being typed is not saved. Leave it?');
async function save(){if(S.busy||!S.ed)return;const e=S.ed;
 // 1D22: a price for each size typed, saved together: all of them, or none and what is wrong is said
 const T=e.id?null:typed(e).map(x=>({kind:e.kind,name:e.name,supplier:e.supplier,validUntil:e.validUntil,note:e.note,rate:x.rate,unit:x.unit}));
 if(T&&!T.length){S.edErr='Write a price in RM for at least one of them';draw();S.host.querySelector('[data-fp-r]')?.focus();return}
 S.busy=true;S.edErr='';draw();if(T&&window.BMSession){e.ids=e.ids||{};for(const p of T)p.newId=e.ids[p.unit]=e.ids[p.unit]||BMSession.id()}   // 1D21: sent again after a lost answer they are the same prices
 try{const d=await call(e.id?'/'+encodeURIComponent(e.id):'',T?{prices:T}:{price:{...e,stamp:e.updatedAt}}),last=T?d.prices[0]:d.price;
  // new prices saved: the next service of the same supplier can be typed at once
  S.ed=e.id?null:{...blank(),kind:e.kind,supplier:e.supplier,validUntil:e.validUntil};S.busy=false;await load();reveal(last.id);draw();if(S.ed)focus('name');else seen(last.id);setTimeout(()=>{S.flash='';S.host.querySelector('.flash')?.classList.remove('flash')},1800)}
 catch(x){S.busy=false;S.edErr=x.message;if(x.status===409){await load();const now=S.list.find(p=>p.id===e.id);if(now)S.ed.updatedAt=now.updatedAt}draw();
  if(!e.id&&/price in RM|per what|per the same|already has a price/i.test(x.message)){const bad=/"([^"]*)" is not a price/.exec(x.message),per=/ per (.+?) \(RM/.exec(x.message),i=[...S.host.querySelectorAll('[data-fp-r],[data-fp-m]')].find(n=>bad?n.value.trim()===bad[1]:per&&n.dataset.fpR?C.words(n.dataset.fpR).toLowerCase()===per[1].toLowerCase():/per what/.test(x.message)?n.dataset.k==='unit':n.value);(i||S.host.querySelector('[data-fp-r]'))?.focus();return}
  focus(/supplier/i.test(x.message)?'supplier':/per what/.test(x.message)?'unit':/price in RM/.test(x.message)?'rate':/Valid/.test(x.message)?'validUntil':'name')}}
function edit(id,b){const x=S.list.find(p=>p.id===id);if(!x||!canEdit()||!leave())return;for(let e=b;(e=e&&e.parentElement&&e.parentElement.closest('[data-fp-in]'));)S.open.add(e.dataset.fpIn);S.ed={...x,rate:String(x.rate),unit:C.words(x.unit)};S.edErr='';S.arm='';draw();focus('rate')}
function click(ev){const b=ev.target.closest('button,[data-go]');if(!b)return;const d=b.dataset,redo=o=>{Object.assign(S,{at:0},o);draw()};
 if(d.fpXlsx!==undefined){xlsx(b);return}
 if(d.fpImpno!==undefined){S.imp=null;draw();return}
 if(d.fpImpgo!==undefined){impSave();return}
 if(d.fpOpen){if(S.ed&&S.ed.id&&!leave())return;if(S.ed&&S.ed.id)S.ed=null;S.open.has(d.fpOpen)?S.open.delete(d.fpOpen):d.fpOpen.startsWith('s:')?S.open.add(d.fpOpen):openOne(d.fpOpen);draw();S.host.querySelector(`button[data-fp-open="${CSS.escape(d.fpOpen)}"]`)?.focus({preventScroll:true});return}   // 1D20
 if(d.fpView){keepIt('bm.fp.view',d.fpView);return redo({view:d.fpView})}
 if(d.fpShow)return redo({show:d.fpShow});
 if(d.fpShowall!==undefined)return redo({show:'all',q:'',kind:'',sup:'',unit:''});
 if(d.fpMoref!==undefined){S.moreF=!S.moreF;return draw()}
 if(d.fpAt!==undefined){S.at=+d.fpAt;draw();const l=S.host.querySelector('.ql-list');if(l&&l.getBoundingClientRect().top<0)l.scrollIntoView({block:'start'});return}
 S.said='';
 if(d.fpNew!==undefined){if(!leave())return;S.ed=blank();S.edErr='';draw();focus('name')}
 else if(d.fpAlso){if(!leave())return;const s=d.fpAlso.startsWith('s:')&&supMap(S.list).get(d.fpAlso.slice(2)),g=!s&&itemMap(S.list).get(d.fpAlso);S.ed={...blank(),...(s?{supplier:s.name}:g?{kind:g.kind,name:g.name,supplier:'',kept:1}:{})};S.edErr='';draw();focus(g?'supplier':'name');S.host.querySelector('.fp-new')?.scrollIntoView({block:'center'})}
 else if(d.fpCancel!==undefined){S.ed=null;S.edErr='';draw()}
 else if(d.fpSave!==undefined)save();
 else if(d.fpEdit)edit(d.fpEdit,b);
 else if(d.fpArm){S.arm=d.fpArm;draw();S.host.querySelector('[data-fp-keep]')?.focus()}
 else if(d.fpKeep!==undefined){S.arm='';draw()}
 else if(d.fpDelete){b.disabled=true;call('/'+encodeURIComponent(d.fpDelete)+'/delete',{}).then(()=>{S.arm='';S.ed=null;S.edErr='';return load()}).catch(e=>{S.arm='';S.err=e.message;draw()})}
 else if(d.fpKind!==undefined)redo({kind:d.fpKind});
 else if(d.fpAgain!==undefined)load()}
function input(ev){const t=ev.target;if(t.dataset.fpF&&S.ed){S.ed[t.dataset.fpF]=t.value;if(t.dataset.fpF==='kind')draw()}
 else if(t.dataset.fpR&&S.ed){if(t.value.trim())S.ed.rates[t.dataset.fpR]=t.value;else delete S.ed.rates[t.dataset.fpR]}
 else if(t.dataset.fpM&&S.ed){const M=S.ed.more,m=M[+t.dataset.fpM];m[t.dataset.k]=t.value;if(M[M.length-1].rate&&M.length<8){M.push({rate:'',unit:''});draw()}}   // 1D22: another line when this one is used
 else if(t.dataset.fpQ!==undefined){S.q=t.value;S.at=0;draw()}}
function change(ev){const t=ev.target,d=t.dataset,m=S.imp;
 if(S.ed&&!S.ed.id&&(d.fpF==='name'||d.fpF==='supplier'))return boxes();   // 1D22
 if(d.fpSup!==undefined||d.fpUnit!==undefined||d.fpSort!==undefined){if(d.fpSup!==undefined)S.sup=t.value;else if(d.fpUnit!==undefined)S.unit=t.value;else{S.sorts[S.view]=t.value;keepIt('bm.fp.orders',JSON.stringify(S.sorts))}S.at=0;return draw()}   // 1D20
 if(d.fpFile!==undefined){const f=t.files&&t.files[0];t.value='';impRead(f)}
 else if(d.fpImpt!==undefined&&m){m.rows[+d.fpImpt].on=t.checked;draw();S.host.querySelector(`[data-fp-impt="${+d.fpImpt}"]`)?.focus()}
 else if(d.fpImpk!==undefined&&m)m.rows[+d.fpImpk].price.kind=t.value}
function drop(ev){const files=[...(ev.dataTransfer?.types||[])].includes('Files');if(!files||!canEdit()||S.imp&&S.imp.busy)return;ev.preventDefault();if(ev.type==='drop')impRead(ev.dataTransfer.files[0])}
function key(ev){const d=ev.target.dataset;if(!d.fpF&&!d.fpR&&!d.fpM)return;if(ev.key==='Enter'){ev.preventDefault();save()}else if(ev.key==='Escape'){ev.stopPropagation();if(leave()){S.ed=null;S.edErr='';draw()}}}
function mount(host){S.host=host;host.className='ql fp-app';if(UI.fit)UI.fit(host,true);host.addEventListener('click',click);host.addEventListener('input',input);host.addEventListener('keydown',key);host.addEventListener('change',change);host.addEventListener('dragover',drop);host.addEventListener('drop',drop);draw();load()}
function go(m){const open=()=>{if(m.create&&canEdit()){S.ed=S.ed||blank();draw();focus('name')}else if(m.id){Object.assign(S,{show:'valid',q:'',kind:'',sup:'',unit:''});reveal(m.id);draw();seen(m.id)}};S.loaded?open():setTimeout(()=>go(m),120)}
window.BMFixedPage={mount,refresh:()=>{if(!S.ed&&!S.imp)load()},go,_test:{S,itemKey,svcKey,itemMap,svcMap,itemOf,unitCols,supMap,offered,already,standing,shown,serviceRows,supplierRows,priceRows,state,reveal,draw}};
})();
