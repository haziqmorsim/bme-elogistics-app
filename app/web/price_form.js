/* BoilerMech 1D30 · the form behind a supplier's link. It shows one shipment and asks for a price for each fee; no account,
   nothing else of the system. What is typed stays on this device until it is sent. Server: backend/price_requests.py. */
(function(){
'use strict';
const app=document.getElementById('app'),tok=(/\/price\/([A-Za-z0-9_-]+)/.exec(location.pathname)||[])[1]||'',API='/api/price/'+tok;
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const CUR=['MYR','USD','SGD','IDR','CNY','EUR','THB','VND','PHP','JPY','KRW','TWD','HKD','INR','BND','AUD','GBP','AED','PGK','KHR','LAK','MMK'],cur=c=>c==='MYR'?'RM':c,money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const KEY='bm.price.'+tok.slice(0,12),ME='bm.price.me';
const kept=k=>{try{return JSON.parse(localStorage.getItem(k)||'null')}catch(_){return null}},keep=(k,v)=>{try{v===null?localStorage.removeItem(k):localStorage.setItem(k,JSON.stringify(v))}catch(_){}};
const MIN=['W/M','CBM','KG','TON'];
let D=null,F=null,busy=false,err='',bad=new Set(),said=false,no=null;
/** "1,200.50", "RM 1200.5", "12,5" → a number; '' when nothing is written, NaN when it is not a number */
function num(v){let s=String(v==null?'':v).replace(/rp\.?|rmb?|myr|usd|sgd|idr|cny|eur|thb|vnd|php|jpy|krw|twd|hkd|inr|bnd|aud|gbp|aed|pgk|khr|lak|mmk|\s/gi,'');if(!s)return '';if(/^\d{1,3}(\.\d{3}){2,}$/.test(s))s=s.replace(/\./g,'');else if(/^\d+,\d{1,2}$/.test(s))s=s.replace(',','.');else if(/^\d{1,3}(,\d{3})+(\.\d*)?$/.test(s))s=s.replace(/,/g,'');return /^\d*\.?\d+$|^\d+\.$/.test(s)?Number(s):NaN}
async function call(path,body,head){const o={cache:'no-store',credentials:'same-origin'};if(body!==undefined){o.method='POST';if(body instanceof Blob){o.body=body;o.headers=head}else{o.body=JSON.stringify(body);o.headers={'Content-Type':'application/json'}}}
 let r;try{r=await fetch(API+path,o)}catch(_){throw Error('No connection. What you typed is still here; please try again.')}
 let d={};try{d=await r.json()}catch(_){}if(!r.ok)throw Object.assign(Error(d.error||'It could not be sent. Please try again in a minute.'),{status:r.status,closed:d.closed});return d}
/** the form as it starts: what was sent before, or what was being typed on this device, or empty */
function start(){const a=D.answer||{},me=kept(ME)||{},by={};(a.lines||[]).forEach(l=>{if(l.id)by[l.id]=l});
 const line=(f,l)=>({id:f.id||'',name:f.name||'',per:(l&&l.per)||f.per||'SHPT',price:l&&l.price!=null?money2(l.price):'',currency:(l&&l.currency)||'MYR',sst:!!(l&&l.sst),min:l&&l.min?money2(l.min):'',cond:l?l.cond||'':a.day&&f.id&&(a.lines||[]).length?'na':'',note:(l&&l.note)||''});
 F={company:a.company||D.supplier||me.company||'',contact:a.contact||me.contact||'',phone:a.phone||me.phone||'',email:a.email||me.email||'',quoteRef:a.quoteRef||'',validUntil:a.validUntil||'',sstPercent:a.sstPercent||0,
  excludes:a.excludes||'',notes:a.notes||'',transitDays:a.transitDays||'',freeDays:a.freeDays||'',lines:D.fees.map(f=>line(f,by[f.id])).concat((a.lines||[]).filter(l=>!l.id).map(l=>line({name:l.name},l))),file:a.file||null,noFile:false};
 const was=kept(KEY);if(was&&was.F&&was.of===(D.status+'|'+(a.at||''))&&Array.isArray(was.F.lines))F={...F,...was.F}}
const money2=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});
const hold=()=>keep(KEY,{F,of:D.status+'|'+((D.answer||{}).at||'')});
const perOf=k=>D.per.find(p=>p.per===k)||{word:'shipment',qty:1};
const qtyWords=k=>{const p=perOf(k);return 'per '+p.word+(p.qty!==1?`, for ${Number(p.qty).toLocaleString('en-MY',{maximumFractionDigits:3})} ${p.word==='CBM or tonne'?'CBM':p.word==='CBM'||p.word==='kg'?p.word:p.word+'s'}`:'')};
const lineSum=l=>{const v=l.cond?0:num(l.price),m=MIN.includes(l.per)&&!l.cond?num(l.min):0;return v&&!isNaN(v)?Math.max(v*perOf(l.per).qty,m>0?m:0):0};
function totals(){const t={};for(const l of F.lines){const v=lineSum(l);if(!v)continue;const x=t[l.currency]=t[l.currency]||[0,0];x[0]+=v;if(l.sst&&F.sstPercent)x[1]+=v*F.sstPercent/100}return CUR.filter(c=>t[c]).map(c=>[c,...t[c]])}
const totalHtml=()=>{const t=totals(),s=t.filter(x=>x[2]);return `<span>Total</span><b>${t.length?t.map(([c,f,x])=>`${cur(c)} ${money(f+x)}`).join(' + '):'RM 0.00'}</b>${s.length?`<small>with SST ${s.map(([c,,x])=>`${cur(c)} ${money(x)}`).join(' + ')}</small>`:''}`};
function feeHtml(l,i){const own=!l.id,q=perOf(l.per).qty;return `<li class="fee${l.cond?' off':''}${bad.has(i)?' bad':''}" data-i="${i}">
 ${own?`<div class="n own"><input data-k="name" value="${esc(l.name)}" maxlength="120" placeholder="What is it for?" aria-label="Name of the extra fee"><select data-k="per" aria-label="Per">${D.per.map(p=>`<option value="${p.per}"${p.per===l.per?' selected':''}>per ${esc(p.word)}</option>`).join('')}</select></div>`:`<div class="n"><b>${esc(l.name)}</b><small>${esc(qtyWords(l.per))}</small></div>`}
 <div class="money"><select data-k="currency" aria-label="Currency"${l.cond?' disabled':''}>${CUR.map(c=>`<option value="${c}"${c===l.currency?' selected':''}>${cur(c)}</option>`).join('')}</select><input data-k="price" inputmode="decimal" autocomplete="off" value="${esc(l.cond?'':l.price)}" placeholder="${l.cond==='incl'?'Included':l.cond==='na'?'Not needed':'0.00'}" aria-label="Price of ${esc(l.name||'the extra fee')}, ${esc(qtyWords(l.per))}"${l.cond?' disabled':''}></div>
 <div class="mini"><span class="pick">${own?`<button type="button" class="x" data-drop="${i}">Remove this fee</button>`:`<label><input type="checkbox" data-c="incl"${l.cond==='incl'?' checked':''}>Included in another price</label><label><input type="checkbox" data-c="na"${l.cond==='na'?' checked':''}>Not needed</label>`}${F.sstPercent&&!l.cond?`<label><input type="checkbox" data-c="sst"${l.sst?' checked':''}>SST ${F.sstPercent}%</label>`:''}${MIN.includes(l.per)&&!l.cond?`<label class="min">Minimum <input data-k="min" inputmode="decimal" autocomplete="off" value="${esc(l.min)}" placeholder="none" aria-label="Minimum charge of ${esc(l.name||'the extra fee')}"></label>`:''}</span><span class="sum">${sumWords(l,q)}</span></div></li>`}
const sumWords=(l,q)=>{const v=lineSum(l);return v&&(q!==1||num(l.min)>v-.005&&num(l.price)<v)?`${cur(l.currency)} ${money(v)} in all`:''};
const head=()=>`<div class="top"><img src="/boilermech_energy_logo.png" alt="BoilerMech Energy"><span><b>Price request ${esc(D.no)}</b>${D.askedBy?`from ${esc(D.askedBy)}`:''}</span></div>`;
const facts=()=>[['Cargo',D.cargo],['Cargo ready',day(D.readyDate)],['Please answer by',day(D.replyBy)]].filter(x=>x[1]).map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')+(D.contact?`<div><dt>Questions</dt><dd><a href="mailto:${esc(D.contact)}?subject=${encodeURIComponent('Price request '+D.no)}">${esc(D.contact)}</a></dd></div>`:'');
const ship=()=>`<div class="ship"><h1>${esc(D.origin)} <i>to</i> ${esc(D.destination)}</h1><p>${esc(D.load)}</p><dl>${facts()}</dl></div>`;
const field=(k,label,attr,small,cls)=>`<label class="f${cls?' '+cls:''}${bad.has(k)?' bad':''}"><span>${label}${small?` <small>${small}</small>`:''}</span><input data-f="${k}" value="${esc(F[k])}" ${attr||''}></label>`;
function form(){app.innerHTML=`${head()}${D.ours?'<p class="look">You are signed in to BoilerMech. This is the page the supplier gets; prices sent from here count as the supplier’s.</p>':''}
 ${ship()}${D.note?`<div class="said back"><b>BoilerMech asks you to change something:</b>${esc(D.note)}</div>`:''}${D.message?`<div class="said">${esc(D.message)}</div>`:''}
 <form class="paper" novalidate>
 <section><h2>Your prices</h2><p class="hint">Before SST. A fee you do not charge: tick “Included” or “Not needed”.</p>
  <div class="sst"><b>Do you charge SST?</b><span class="seg" role="group" aria-label="SST">${[[0,'No'],[6,'6%'],[8,'8%']].map(([v,w])=>`<button type="button" data-sst="${v}" aria-pressed="${Number(F.sstPercent)===v}">${w}</button>`).join('')}</span>${F.sstPercent?'<span class="hint">Tick SST at each fee it is charged on.</span>':''}</div>
  <ul class="fees">${F.lines.map(feeHtml).join('')}</ul>
  <button type="button" class="b addfee" data-add>Add another fee</button>
  <p class="total" aria-live="polite">${totalHtml()}</p></section>
 <section><h2>About your quotation</h2><div class="grid">${field('validUntil','Prices valid until',`type="date" min="${today()}"`)}${field('quoteRef','Your quotation number','maxlength="60" autocomplete="off"','if you have one')}
  ${D.days?field('transitDays','Days on the way','inputmode="numeric" maxlength="3" autocomplete="off"','optional')+field('freeDays','Free days at the port','inputmode="numeric" maxlength="3" autocomplete="off"','optional'):''}
  ${field('excludes','Not included in your prices','maxlength="400" placeholder="For example duty and tax, storage" autocomplete="off"','optional','wide')}<label class="f wide"><span>Anything else we should know <small>optional</small></span><textarea data-f="notes" maxlength="1000" placeholder="For example sailing day, payment terms">${esc(F.notes)}</textarea></label></div>
  <div class="file">${F.file?`<span>Your file: <b>${esc(F.file.name)}</b></span><button type="button" class="x" data-nofile>Remove it</button>`:''}<label class="b">${F.file?'Choose another file':'Add your own quotation'}<input type="file" data-file accept=".pdf,.png,.jpg,.jpeg,.xlsx,image/*,application/pdf"></label><span class="hint">Optional. PDF, photo or Excel. With a file you may leave the prices above empty.</span></div></section>
 <section><h2>Who are you?</h2><div class="grid">${field('company','Company','maxlength="160" autocomplete="organization"')}${field('contact','Your name','maxlength="120" autocomplete="name"')}${field('phone','Phone','type="tel" maxlength="40" autocomplete="tel"')}${field('email','E-mail','type="email" maxlength="160" autocomplete="email"','phone or e-mail is enough')}</div></section>
 <section class="send"><p class="err" role="alert"${err?'':' hidden'}>${esc(err)}</p><button type="submit" class="b main"${busy?' disabled':''}>${busy?'Sending…':D.answer?'Send the changed prices':'Send prices to BoilerMech'}</button><span class="hint">You can still change them until BoilerMech decides.</span></section></form>
 ${D.answer||D.status==='declined'?'':`<div class="cannot">${no===null?'<button type="button" class="x" data-cannot>We cannot quote this shipment</button>':`<label class="f"><span>Why can you not quote it? <small>optional</small></span><textarea data-why maxlength="400" placeholder="For example we do not serve this route">${esc(no)}</textarea></label><div class="file"><button type="button" class="b" data-decline${busy?' disabled':''}>Tell BoilerMech</button><button type="button" class="x" data-uncannot>Go back to the prices</button></div>`}</div>`}
 <p class="foot">Only you and BoilerMech can see what you send.</p>`}
const today=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
function done(){const a=D.answer||{},T=(a.lines||[]);F||start();const S={approved:['Your prices are on record','Thank you. BoilerMech has accepted this quotation. It is not an order yet: you will be contacted for each shipment.'],rejected:['Thank you for your prices','BoilerMech will not use them this time.'],declined:['Thank you for telling us','BoilerMech knows that you cannot quote this shipment. If that changes, you can still send your prices.'],answered:[said?'Thank you, your prices were sent':'Your prices are with BoilerMech','BoilerMech looks at them now and will contact you. You may close this page.']}[D.status]||['Thank you',''];
 app.innerHTML=`${head()}<div class="done" role="status"><h1>${S[0]}</h1><p>${S[1]}</p></div><div class="paper"><section><h2>${esc(D.origin)} to ${esc(D.destination)}</h2><p class="hint">${esc(D.load)}</p>
 ${T.length?`<table class="list"><tbody>${T.map(l=>`<tr><td>${esc(l.name)}<small>${esc(qtyWords(l.per))}${l.sst?`, SST ${a.sstPercent}%`:''}</small></td><td>${l.cond==='incl'?'Included':`${cur(l.currency)} ${money2(l.price)}`}</td></tr>`).join('')}</tbody></table><p class="total">${totalHtml()}</p>`:''}
 ${a.day?`<p class="hint">Valid until ${esc(day(a.validUntil))}${a.transitDays?`. ${a.transitDays} days on the way`:''}${a.freeDays?`. ${a.freeDays} free days`:''}${a.file?`. File: ${esc(a.file.name)}`:''}</p>`:''}<p class="acts">${D.canEdit?`<button type="button" class="b" data-change>${a.day?'Change my prices':'Send prices after all'}</button>`:''}${T.length?'<button type="button" class="b" data-print>Print or save a copy</button>':''}</p></section></div>`}
function closed(){app.innerHTML=`${D.no?head():''}<div class="closed"><h1>${D.closed==='ended'?'The last day to answer is over':'This link is no longer active'}</h1><p>${D.closed==='ended'?'If you still want to send your prices, please ask BoilerMech for more time.':'Please ask BoilerMech for a new link.'}${D.contact?` <a href="mailto:${esc(D.contact)}">${esc(D.contact)}</a>`:''}</p></div>`}
function lost(m){app.innerHTML=`<div class="closed"><h1>This price request does not open</h1><p>${esc(m)}</p><p><button type="button" class="b" data-again>Try again</button></p></div>`}
function show(){if(D.closed)return closed();if(D.status==='answered'||D.status==='declined'||!D.canEdit)return done();form()}
async function load(){try{D=await call('');document.title='BoilerMech price request '+D.no;if(!D.closed){start()}show()}catch(e){lost(e.message)}}
/** what is still missing, in the order of the page: [where, words] */
function missing(){const out=[],any=F.lines.some(l=>!l.cond&&num(l.price)>0);
 F.lines.forEach((l,i)=>{const v=num(l.price);if(l.cond)return;if(MIN.includes(l.per)&&Number.isNaN(num(l.min))){out.push([i,`${l.name||'The extra fee'}: the minimum “${l.min}” is not a price`]);return}if(v!==''&&(isNaN(v)||v<0))out.push([i,`${l.name||'The extra fee'}: “${l.price}” is not a price`]);else if(!l.id){if(v&&!l.name.trim())out.push([i,'Write what the extra fee is for'])}else if(!v&&(any||!F.file))out.push([i,'gap'])});
 const gaps=out.filter(x=>x[1]==='gap').length;const rest=out.filter(x=>x[1]!=='gap');
 const W=[];if(gaps)W.push(gaps===F.lines.filter(l=>l.id).length?'type your prices, or add your own quotation as a file':`${gaps===1?'one fee has':gaps+' fees have'} no price yet (or tick “Included” or “Not needed”)`);rest.forEach(x=>W.push(x[1]));
 if(F.sstPercent&&any&&!F.lines.some(l=>l.sst&&!l.cond))W.push('tick SST at the fees it is charged on, or choose “No”');
 if(!F.validUntil){out.push(['validUntil']);W.push('choose until when the prices are valid')}else if(F.validUntil<today()){out.push(['validUntil']);W.push('“valid until” is over already')}
 for(const k of ['transitDays','freeDays'])if(String(F[k]).trim()&&!/^\d{1,3}$/.test(String(F[k]).trim())){out.push([k]);W.push(k==='freeDays'?'free days: a number':'days on the way: a number')}
 if(!F.company.trim()){out.push(['company']);W.push('your company')}if(!F.contact.trim()){out.push(['contact']);W.push('your name')}
 if(!F.phone.trim()&&!F.email.trim()){out.push(['phone']);W.push('your phone or e-mail')}else if(F.email.trim()&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(F.email.trim())){out.push(['email']);W.push('the e-mail address does not look right')}
 return {at:out.map(x=>x[0]),words:W}}
async function send(){if(busy)return;const m=missing();bad=new Set(m.at);if(m.words.length){err='Please check: '+m.words.join('; ')+'.';form();const el=app.querySelector('.bad');if(el){el.scrollIntoView({block:'center'});const i=el.querySelector('input:not([type=checkbox]):not([disabled])');if(i)i.focus({preventScroll:true})}return}
 busy=true;err='';form();
 try{D=await call('',{...F,lines:F.lines.map(l=>({...l,price:l.cond?'':String(num(l.price)),min:MIN.includes(l.per)&&!l.cond?String(num(l.min)):''}))});busy=false;said=true;bad.clear();keep(KEY,null);keep(ME,{company:F.company,contact:F.contact,phone:F.phone,email:F.email});start();show();window.scrollTo(0,0)}
 catch(e){busy=false;if(e.closed){D.closed=e.closed;return show()}err=e.message;form();const x=app.querySelector('.err');if(x)x.scrollIntoView({block:'center'})}}
/** a photo is made small on the phone first (the longest side 2000 px) */
async function small(f){if(!/^image\/(jpe?g|png|webp|heic|heif)/i.test(f.type)||(f.size<900000&&/jpe?g|png/i.test(f.type)))return f;
 try{const b=await createImageBitmap(f),k=Math.min(1,2000/Math.max(b.width,b.height)),c=document.createElement('canvas');c.width=Math.round(b.width*k);c.height=Math.round(b.height*k);c.getContext('2d').drawImage(b,0,0,c.width,c.height);const o=await new Promise(r=>c.toBlob(r,'image/jpeg',.85));return o?Object.assign(o,{name:f.name.replace(/\.[^.]+$/,'')+'.jpg'}):f}catch(_){return f}}
async function upload(f0){if(!f0||busy)return;busy=true;err='';form();try{const f=await small(f0);if(f.size>4*1024*1024)throw Error('The file is bigger than 4 MB. Please send a smaller one, or e-mail it.');
  const d=await call('/file',f instanceof File?f.slice(0,f.size,f.type||'application/octet-stream'):f,{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(f.name||f0.name)});F.file=d.file;F.noFile=false;hold()}catch(e){err=e.message}busy=false;form();if(err)app.querySelector('.err').scrollIntoView({block:'center'});else{const x=app.querySelector('.file');if(x)x.scrollIntoView({block:'nearest'})}}
const fresh=i=>{const li=app.querySelector(`.fee[data-i="${i}"] .sum`);if(li)li.textContent=sumWords(F.lines[i],perOf(F.lines[i].per).qty);const t=app.querySelector('form .total');if(t)t.innerHTML=totalHtml()};
app.addEventListener('input',e=>{const el=e.target,li=el.closest('.fee');if(!F)return;if(el.dataset.k&&li){const i=+li.dataset.i;F.lines[i][el.dataset.k]=el.value;if(el.dataset.k!=='name'){if(el.dataset.k==='per'||el.dataset.k==='currency'||el.dataset.k==='price'||el.dataset.k==='min')fresh(i)}if(bad.delete(i))li.classList.remove('bad')}
 else if(el.dataset.why!==undefined){no=el.value;return}else if(el.dataset.f){F[el.dataset.f]=el.value;if(bad.delete(el.dataset.f))el.closest('.f').classList.remove('bad')}else return;if(err&&!bad.size){err='';const x=app.querySelector('.err');if(x)x.hidden=true}hold()});
function redraw(li,focus){const i=+li.dataset.i,t=document.createElement('ul');t.innerHTML=feeHtml(F.lines[i],i);const n=t.firstElementChild;li.replaceWith(n);fresh(i);const f=n.querySelector(focus);if(f)f.focus({preventScroll:true})}
async function decline(){busy=true;err='';form();try{D=await call('/decline',{reason:no||''});busy=false;no=null;keep(KEY,null);start();show();window.scrollTo(0,0)}catch(e){busy=false;if(e.closed){D.closed=e.closed;return show()}err=e.message;form();app.querySelector('.err').scrollIntoView({block:'center'})}}
app.addEventListener('change',e=>{const el=e.target,li=el.closest('.fee');if(el.matches('[data-file]')){upload(el.files[0]);return}
 if(el.dataset.c&&li){const l=F.lines[+li.dataset.i],c=el.dataset.c;if(c==='sst')l.sst=el.checked;else l.cond=el.checked?c:'';bad.delete(+li.dataset.i);hold();redraw(li,`[data-c="${c}"]`);return}
 if(el.dataset.k==='price'||el.dataset.k==='min'){const v=num(el.value);if(v!==''&&!isNaN(v)){el.value=money2(v);F.lines[+li.dataset.i][el.dataset.k]=el.value;hold()}}
 if(el.dataset.k==='per'){redraw(li,'[data-k="per"]');return}
 // the first price in another currency: one click makes it the currency of the others that are still empty
 if(el.dataset.k==='currency'){const i=+li.dataset.i,more=F.lines.filter((l,j)=>j!==i&&!l.cond&&l.currency!==el.value).length;app.querySelectorAll('.samecur').forEach(x=>x.remove());if(more)li.insertAdjacentHTML('beforeend',`<div class="samecur"><button type="button" class="x" data-samecur="${el.value}">Use ${cur(el.value)} for every fee</button></div>`)}});
app.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.again!==undefined){app.innerHTML='<p class="wait">Opening the price request…</p>';load();return}
 if(b.dataset.sst!==undefined){const v=+b.dataset.sst;F.sstPercent=v;if(!v)F.lines.forEach(l=>{l.sst=false});hold();form();app.querySelector(`[data-sst="${v}"]`).focus({preventScroll:true})}
 else if(b.dataset.add!==undefined){F.lines.push({id:'',name:'',per:'SHPT',price:'',currency:'MYR',sst:false,cond:'',note:''});hold();form();const n=app.querySelectorAll('.fee');n[n.length-1].querySelector('input').focus()}
 else if(b.dataset.drop!==undefined){F.lines.splice(+b.dataset.drop,1);bad.clear();hold();form();app.querySelector('[data-add]').focus({preventScroll:true})}
 else if(b.dataset.samecur){F.lines.forEach(l=>{l.currency=b.dataset.samecur});hold();form()}
 else if(b.dataset.cannot!==undefined){no='';form();app.querySelector('[data-why]').focus()}else if(b.dataset.uncannot!==undefined){no=null;form()}else if(b.dataset.decline!==undefined)decline()
 else if(b.dataset.print!==undefined)window.print()
 else if(b.dataset.nofile!==undefined){F.file=null;F.noFile=true;hold();form()}
 else if(b.dataset.change!==undefined){start();form();window.scrollTo(0,0)}});
app.addEventListener('submit',e=>{e.preventDefault();send()});
if(tok)load();else lost('This link is not complete. Please copy all of it.');
window.BMPriceForm={num};
})();
