/* BoilerMech 1C63 · the driver's page. Opened from a link the office sent for one delivery: its photo list and its
   times, nothing else. No account, no menu, no other page. Photos are made small on the phone before they are sent;
   with no signal they wait and go by themselves. */
(function(){
'use strict';
const app=document.getElementById('app');
const tok=(location.pathname.split('/')[2]||'').replace(/[^A-Za-z0-9_-]/g,'');
const API='/api/driver/'+tok;
// the office's "See what the driver sees" (…?preview=1): every request says so; the plain link is the driver's
const PV=/[?&]preview=1\b/.test(location.search);const Q=(path,more)=>{const x=[...(PV?['preview=1']:[]),...(more?[more]:[])];return path+(x.length?(path.includes('?')?'&':'?')+x.join('&'):'')};
const STAGES=['Planned','At factory','Loaded','On the way','At site','Delivered','Any time'];
const STAGE_C={'Planned':'#64748b','At factory':'#2f6fed','Loaded':'#5b5bf0','On the way':'#d98a0b','At site':'#8b5cf6','Delivered':'#11915a','Any time':'#e0456b'};
const TIMES=[['arrived','Arrived at the factory'],['loaded','Loaded & secured'],['departed','Left the factory'],['siteArrived','Arrived at the site'],['delivered','Unloaded / delivered']];
const I={
 cam:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/></svg>',
 clip:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.5 3.5 0 0 1 5 5l-8.4 8.4a2 2 0 0 1-2.8-2.8L14.5 7"/></svg>',
 clock:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
 pin:'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/></svg>',
 x:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 check:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 5 5L20 7"/></svg>',
 lock:'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>',
 arrow:'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
 note:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
 shield:'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6z"/></svg>'
};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let D=null,queue=[],sending=false,busyTime='';
const p2=x=>String(x).padStart(2,'0');
const nowLocal=()=>{const n=new Date();return `${n.getFullYear()}-${p2(n.getMonth()+1)}-${p2(n.getDate())}T${p2(n.getHours())}:${p2(n.getMinutes())}`};
const fmtT=v=>{if(!v)return '';const t=new Date(v.length===16?v+':00':v);return isNaN(t)?v:t.toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})};
const fmtD=v=>{if(!v)return '';const t=new Date(v+'T00:00:00');return isNaN(t)?v:t.toLocaleDateString('en-GB',{weekday:'short',day:'2-digit',month:'short',year:'numeric'})};
async function api(path,opts={}){const r=await fetch(Q(API+path),{cache:'no-store',credentials:'same-origin',referrerPolicy:'no-referrer',...opts});
 let j={};try{j=await r.json()}catch(_){}
 if(r.status===410){stopped();throw new Error('stopped')}
 if(r.status===403&&j.otherPhone){otherPhone(j);throw new Error('stopped')}
 if(r.status===401&&j.signIn){signIn();throw new Error('stopped')}
 if(!r.ok){const e=new Error(j.error||('Error '+r.status));e.status=r.status;throw e}return j}
function forget(){queue=[];QDB.all().then(xs=>xs.forEach(x=>QDB.del(x.id)));try{['bm-drv-t-','bm-drv-n-','bm-drv-nq-'].forEach(k=>localStorage.removeItem(k+tok))}catch(_){}}
function stopped(){D=null;forget();app.innerHTML=`<div class="dv-stop"><img src="/boilermech_energy_logo.png" alt="BoilerMech"><h1>This link is no longer active</h1>
 <p>The office stopped it, or the delivery is finished. If you still need to send photos or times, ask BoilerMech for a new link.</p></div>`}
// 1C63: the link works on the driver's phone only — forwarded to anyone else, this is all they see
function otherPhone(j){D=null;forget();app.innerHTML=`<div class="dv-stop"><img src="/boilermech_energy_logo.png" alt="BoilerMech"><h1>${j.cookies?'Allow cookies to continue':'This link is in use on another phone'}</h1>
 <p>${j.cookies?esc(j.error):'Only the driver it was sent to can use it, on the phone that opened it first. If you are that driver and changed phone or browser, ask BoilerMech to let this phone open it.'}</p></div>`}
// 1C63: the first time on a phone, the driver types their name and phone number — the number must be the one the
// office has for the driver. Then this phone keeps the link; nobody else can use it, even with the link.
function signIn(){if(document.getElementById('dvSign'))return;D=null;
 let nm='';try{nm=localStorage.getItem('bm-drv-name')||''}catch(_){}
 app.innerHTML=`<form class="dv-sign" id="dvSign" novalidate><img src="/boilermech_energy_logo.png" alt="BoilerMech">
  <h1>Open your delivery</h1><p>Type your name and your phone number. After this, the delivery opens on this phone only.</p>
  <label class="dv-f"><span>Your name</span><input id="dvName" autocomplete="name" maxlength="40" required value="${esc(nm)}"></label>
  <label class="dv-f"><span>Your phone number</span><input id="dvPhone" type="tel" inputmode="tel" autocomplete="tel" maxlength="20" placeholder="012-345 6789" required></label>
  <p class="dv-sign-err" id="dvErr" role="alert" hidden></p>
  <button type="submit" class="dv-btn primary">${I.arrow}<span>Open the delivery</span></button>
  <small>${I.shield}<span>Your number is only checked against the one BoilerMech has for this delivery.</span></small></form>`;
 const f=document.getElementById('dvSign'),err=document.getElementById('dvErr');
 (nm?document.getElementById('dvPhone'):document.getElementById('dvName')).focus();
 f.addEventListener('submit',async e=>{e.preventDefault();const b=f.querySelector('button');const name=document.getElementById('dvName').value.trim(),phone=document.getElementById('dvPhone').value.trim();
  const say=m=>{err.textContent=m;err.hidden=!m};
  if(name.length<2)return say('Type your name.');if(phone.replace(/\D/g,'').length<7)return say('Type your phone number.');
  say('');b.disabled=true;
  try{const r=await fetch(API+'/sign-in',{method:'POST',cache:'no-store',credentials:'same-origin',referrerPolicy:'no-referrer',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,phone})});
   let j={};try{j=await r.json()}catch(_){}
   if(r.status===410){stopped();return}if(r.status===403&&j.otherPhone){otherPhone(j);return}
   if(!r.ok){say(j.error||('Error '+r.status));b.disabled=false;return}
   try{localStorage.setItem('bm-drv-name',name)}catch(_){}
   D=j;paint();toast('Welcome, '+name);restore();sendTimes()}
  catch(_){say('No signal — try again when you have signal.');b.disabled=false}})}
function toast(msg,bad){let t=document.querySelector('.dv-toast');if(!t){t=document.createElement('div');t.className='dv-toast';t.setAttribute('role','status');document.body.append(t)}
 t.textContent=msg;t.classList.toggle('bad',!!bad);t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),bad?5000:2600)}
// 1C63: photos waiting to be sent are kept on the phone (not only in this page), so if the phone closes the browser
// or the page is reloaded before there is signal, they are still there and go the next time the link is opened
const QDB={db:null,
 open(){if(this.db)return Promise.resolve(this.db);return new Promise((ok,bad)=>{let r;try{r=indexedDB.open('bm-driver',1)}catch(e){bad(e);return}
  r.onupgradeneeded=()=>{r.result.createObjectStore('q',{keyPath:'id'})};r.onsuccess=()=>{this.db=r.result;ok(this.db)};r.onerror=()=>bad(r.error)})},
 async put(q){try{const db=await this.open();await new Promise(ok=>{const t=db.transaction('q','readwrite');t.objectStore('q').put({id:q.id,tok,step:q.step,blob:q.blob,name:q.name,taken:q.taken});t.oncomplete=ok;t.onerror=ok;t.onabort=ok})}catch(_){}},
 async del(id){try{const db=await this.open();await new Promise(ok=>{const t=db.transaction('q','readwrite');t.objectStore('q').delete(id);t.oncomplete=ok;t.onerror=ok;t.onabort=ok})}catch(_){}},
 async all(){try{const db=await this.open();return await new Promise(ok=>{const out=[];const c=db.transaction('q').objectStore('q').openCursor();
  c.onsuccess=e=>{const x=e.target.result;if(x){if(x.value.tok===tok)out.push(x.value);x.continue()}else ok(out)};c.onerror=()=>ok(out)})}catch(_){return []}}};
const qid=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,8);
async function restore(){if(!D||D.preview)return;const saved=await QDB.all();let n=0;
 for(const x of saved)if(!queue.some(q=>q.id===x.id)){queue.push({id:x.id,step:x.step,blob:x.blob,name:x.name,taken:x.taken,tries:0});n++}
 if(n){toast(n===1?'1 photo from before is being sent':n+' photos from before are being sent');paint();pump()}}
// 1C63: live — what the office changes (a time it filled, a photo it removed, the link stopped) shows here by itself
async function live(){if(!D||sending||busyTime||document.visibilityState==='hidden')return;
 try{const n=await api('?live=1');if(!D||sending||busyTime||!n||n.stamp===D.stamp)return;const y=scrollY;D=n;paint();try{scrollTo(0,y)}catch(_){}}catch(_){}}
setInterval(()=>{live();sendTimes();sendNotes()},12000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'){pump();sendTimes();sendNotes();live()}});
async function load(){try{D=await api('');paint();restore();sendTimes();sendNotes()}catch(e){if(e.message!=='stopped')app.innerHTML=`<div class="dv-stop"><img src="/boilermech_energy_logo.png" alt="BoilerMech"><h1>Could not open the delivery</h1><p>${esc(e.message)}</p><button type="button" class="dv-btn primary" onclick="location.reload()">Try again</button></div>`}}

// 1C64: the drops on the way come after leaving the factory — each with its own arrival and unloading
function rows(){const st=(D&&D.stops)||[],out=[];
 for(const [k,l] of TIMES){if(k==='siteArrived')st.forEach((x,i)=>{for(const [kind,w] of [['arrived','Arrived at'],['delivered','Unloaded at']])
   out.push(['stop:'+x.id+':'+kind,`${w} drop ${i+1} · ${x.name}`,(x.times||{})[kind]||'',(x.by||{})[kind]||{}])});
  out.push([k,st.length&&(k==='siteArrived'||k==='delivered')?l.replace('the site','the last drop')+(D.to?' · '+D.to:''):l])}
 return out}
// 1C64: notes — the text being typed is kept on the phone (and through a repaint); with no signal a note waits and sends by itself
const NKEY='bm-drv-n-'+tok,NQKEY='bm-drv-nq-'+tok;let noteDraft='',noteWait=[];
try{noteDraft=localStorage.getItem(NKEY)||'';noteWait=JSON.parse(localStorage.getItem(NQKEY)||'[]')||[]}catch(_){}
const saveN=()=>{try{noteDraft?localStorage.setItem(NKEY,noteDraft):localStorage.removeItem(NKEY);noteWait.length?localStorage.setItem(NQKEY,JSON.stringify(noteWait)):localStorage.removeItem(NQKEY)}catch(_){}};
function notesList(){const sent=(D.notes||[]),wait=noteWait.filter(w=>!sent.some(n=>n.cid===w.cid));
 if(!sent.length&&!wait.length)return '';
 return `<ol class="dv-notes">${sent.map(n=>`<li><div><time>${esc(fmtT(n.at))}</time>${D.preview?'':`<button type="button" class="dv-note-x" data-note-del="${esc(n.id)}" aria-label="Remove this note">${I.x}</button>`}</div><p>${esc(n.text)}</p></li>`).join('')}
  ${wait.map(w=>`<li class="wait"><div><time>${esc(fmtT(w.at))} · ${sendingN&&navigator.onLine!==false?'sending…':'waiting for signal'}</time></div><p>${esc(w.text)}</p></li>`).join('')}</ol>`}
let sendingN=false;
// 1D21: no signal, or the server is busy for a moment: kept on the phone and sent again (a time or a note was thrown away when the server answered "busy")
const later=e=>e instanceof TypeError||(e.message!=='stopped'&&(!e.status||e.status>=500||e.status===429||e.status===408));
async function sendNotes(say){if(sendingN||!D||D.preview||!noteWait.length)return;sendingN=true;
 try{while(noteWait.length){const w=noteWait[0];
  try{D=await api('/note',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:w.text,cid:w.cid})});noteWait=noteWait.filter(x=>x.cid!==w.cid);saveN();toast('Note sent to BoilerMech')}
  catch(e){if(later(e)){if(say)toast((e instanceof TypeError?'No signal':'The server did not answer')+' — the note is kept on the phone and sends by itself');break}
   if(e.message==='stopped'){noteWait=[];saveN();return}
   noteWait=noteWait.filter(x=>x.cid!==w.cid);noteDraft=[w.text,noteDraft].filter(Boolean).join('\n').slice(0,1000);saveN();toast(e.message,true)}}}   // refused: the words are back in the box
 finally{sendingN=false;if(D)paint()}}
function paint(){
 if(!D)return;const ae=document.activeElement,nf=ae&&ae.id==='dvNote'?[ae.selectionStart,ae.selectionEnd]:null;
 paintPage();
 if(nf){const t=document.getElementById('dvNote');if(t){t.focus({preventScroll:true});try{t.setSelectionRange(nf[0],nf[1])}catch(_){}}}}
function paintPage(){const ck=D.checklist||{done:0,total:0};const pct=ck.total?Math.round(ck.done/ck.total*100):0;
 const byStage={};for(const s of D.steps||[]){(byStage[s.stage||'Any time']=byStage[s.stage||'Any time']||[]).push(s)}
 const pend=k=>queue.filter(q=>q.step===k).length;
 app.innerHTML=`${D.preview?`<div class="dv-preview"><b>Preview for the office.</b> This link is for ${esc(D.driver||'the driver')}. ${D.phone?`It is in use on ${esc(D.driver||'the driver')}'s phone (${esc(D.phone.name)}, since ${esc(fmtT(D.phone.since))}).`:`It has not been opened on ${esc(D.driver||'the driver')}'s phone yet — it will work on the first phone that opens it.`} Nothing can be sent from here, and this preview does not use up the link.</div>`:''}
 <header class="dv-head">
  <div class="dv-brand"><img src="/boilermech_energy_logo.png" alt="BoilerMech"><span>Delivery</span></div>
  <h1>${esc(D.no||'')}</h1>
  <div class="dv-meta">${D.date?`<span>${esc(fmtD(D.date))}</span>`:''}${D.plate?`<span class="dv-plate">${esc(D.plate)}</span>`:''}<span class="dv-chip">${esc(D.status)}</span></div>
  ${D.from||D.to?`<div class="dv-route"><div><small>From</small><b>${esc(D.from||'—')}</b></div><i>${I.arrow}</i><div><small>To</small><b>${esc(D.to||'—')}</b></div></div>`:''}
  <div class="dv-prog"><div class="dv-ring" style="--p:${pct}"><b>${ck.done}/${ck.total}</b></div><div><b>${ck.done===ck.total&&ck.total?'All the photos needed are in — thank you':'Photos needed'}</b><span>${ck.total-ck.done>0?(ck.total-ck.done)+' still to take':'Add more if something is worth showing'}</span></div></div>
 </header>
 ${queue.length?`<div class="dv-queue">${navigator.onLine?'Sending':'No signal — waiting to send'} ${queue.length} photo${queue.length>1?'s':''}… they are kept on the phone and go by themselves</div>`:''}
 <section class="dv-card"><h2>${I.clock}Times</h2><p class="dv-sub">Press <b>Now</b> when it happens. Your place is kept with the time.</p>
  <ol class="dv-times">${rows().map(([k,l,sv,sb],i)=>{const w=waitT[k],v=(sv!==undefined?sv:(D.times||{})[k])||(w&&w.value),b=w?{mine:true,place:!!(w.loc&&w.loc.lat!=null)}:(sb!==undefined?sb:(D.timesBy||{})[k])||{};const locked=v&&!b.mine;
   return `<li class="${v?'done':''}${w?' wait':''}"><i>${v?I.check:i+1}</i><div class="dv-t"><b>${esc(l)}</b><span>${v?esc(fmtT(v)):'Not yet'}${w?' · waiting for signal':''}${v&&b.mine&&!w?(D.preview?' · by the driver':' · you'):''}${v&&b.mine&&b.place?` · ${I.pin}place kept`:''}${locked?` · ${I.lock}filled by BoilerMech`:''}</span></div>
    ${locked?'':`<div class="dv-ta"><button type="button" class="dv-btn ${v?'':'primary'}" data-now="${k}" ${busyTime?'disabled':''}>${busyTime===k?'Finding your place…':v?'Again':'Now'}</button>${v&&!D.preview?`<button type="button" class="dv-off" data-off="${k}" aria-label="Take this time off — ${esc(l)}" ${busyTime?'disabled':''}>${I.x}</button>`:''}</div>`}</li>`}).join('')}</ol></section>
 <section class="dv-card" id="dvNotes"><h2>${I.note}Notes</h2><p class="dv-sub">Write what BoilerMech should know — a delay, a road closed, damage, who signed, where the goods were left. The office sees it at once.</p>
  ${notesList()}
  <label class="dv-note-in"><span class="dv-sr">Note</span><textarea id="dvNote" rows="3" maxlength="1000" placeholder="Type a note…" ${D.preview?'disabled':''}>${esc(noteDraft)}</textarea></label>
  <div class="dv-note-acts"><small id="dvNoteN">${noteDraft.length?noteDraft.length+' / 1000':''}</small><button type="button" class="dv-btn primary" data-note-add ${!noteDraft.trim()||D.preview?'disabled':''}>${I.note}<span>Add note</span></button></div></section>
 <section class="dv-card"><h2>${I.cam}Photos</h2><p class="dv-sub">Take each one here, or attach a photo or a PDF (the DO, the POD). With no signal they wait and send by themselves.</p>
  ${STAGES.filter(st=>byStage[st]).map(st=>`<div class="dv-stage" style="--st:${STAGE_C[st]}"><h3>${esc(st)}</h3>${byStage[st].map(s=>{const ps=(D.photos||[]).filter(p=>p.step===s.key),n=pend(s.key);
   return `<div class="dv-step ${ps.length?'has':''}"><div class="dv-step-h"><i>${ps.length?I.check:''}</i><div><b>${esc(s.label)}${s.required?'':' <em>if needed</em>'}</b>${s.hint?`<span>${esc(s.hint)}</span>`:''}</div></div>
    ${ps.length||n?`<div class="dv-thumbs">${ps.map(p=>`<figure><a href="${Q(API+'/photo/'+p.id)}" target="_blank" rel="noopener noreferrer"><img src="${Q(API+'/photo/'+p.id+'?thumb=1')}" alt="${esc(s.label)}" loading="lazy">${p.type==='application/pdf'?'<span class="dv-pdf">PDF</span>':''}</a>${p.mine?`<button type="button" class="dv-del" data-del="${p.id}" aria-label="Remove this photo">${I.x}</button>`:''}</figure>`).join('')}${Array.from({length:n},()=>'<figure class="dv-wait"><span></span></figure>').join('')}</div>`:''}
    <div class="dv-acts"><label class="dv-btn ${ps.length?'':'primary'}">${I.cam}<span>${ps.length?'Add a photo':'Take photo'}</span><input type="file" accept="image/*" capture="environment" data-step="${esc(s.key)}" data-cam="1" hidden></label>
     <label class="dv-btn" title="Proof — a photo (JPG, PNG…) or a PDF from the phone">${I.clip}<span>Attach</span><input type="file" accept="image/*,application/pdf,.pdf,.png,.jpg,.jpeg,.webp,.heic,.heif" multiple data-step="${esc(s.key)}" hidden></label></div></div>`}).join('')}</div>`).join('')}
 </section>
 <footer class="dv-foot">${I.shield}<span>This page shows only this delivery and works only for it. It stops when BoilerMech stops it${D.autoStop?' or soon after the delivery is done':''} (at the latest ${esc(fmtT(String(D.expiresAt||'')))}).</span></footer>`;
}
// photos: made small on the phone (long side 1600 px), then sent one by one; with no signal they wait
// 1C63: JPG / PNG / WebP / PDF go as they are (made smaller when it helps); any other photo (HEIC, GIF…) becomes a JPG
function shrink(file){return new Promise(res=>{const nm=String(file.name||'').toLowerCase();if(file.type==='application/pdf'||nm.endsWith('.pdf'))return res(file);
 if((!/^image\//.test(file.type)&&!/\.(heic|heif|png|jpe?g|webp|gif|bmp|tiff?)$/.test(nm))||/svg/.test(file.type))return res(file);const must=!/^image\/(jpeg|png|webp)$/.test(file.type);
 const img=new Image(),u=URL.createObjectURL(file);img.onload=()=>{const k=Math.min(1,1600/Math.max(img.naturalWidth,img.naturalHeight));
  const c=document.createElement('canvas');c.width=Math.round(img.naturalWidth*k);c.height=Math.round(img.naturalHeight*k);c.getContext('2d').drawImage(img,0,0,c.width,c.height);
  c.toBlob(b=>{URL.revokeObjectURL(u);res(b&&(must||b.size<file.size)?b:file)},'image/jpeg',.84)};img.onerror=()=>{URL.revokeObjectURL(u);res(file)};img.src=u})}
async function addFiles(files,step,cam){for(const f of files){if(!f.size){toast('This photo is empty — take it or choose it again',true);continue}
  if(f.size>8*1024*1024&&!/^image\//.test(f.type)){toast('A PDF must be under 8 MB',true);continue}
  const blob=await shrink(f);const q={id:qid(),step,blob,name:f.name||'photo.jpg',taken:new Date(cam?Date.now():(f.lastModified||Date.now())).toISOString(),tries:0};queue.push(q);QDB.put(q)}
 paint();pump()}
async function pump(){if(sending||!queue.length)return;sending=true;
 while(queue.length){const q=queue[0];
  if(!navigator.onLine){sending=false;paint();return}
  try{const j=await api('/photo',{method:'POST',headers:{'Content-Type':q.blob.type||'application/octet-stream','X-Step':q.step,'X-Original-Filename':encodeURIComponent(q.name),'X-Taken-At':q.taken},body:q.blob});
   queue.shift();QDB.del(q.id);D.photos=(D.photos||[]).concat([j.photo]);try{D=await api('')}catch(_){}paint()}
  catch(e){if(e.message==='stopped'){queue=[];break}
   const net=e instanceof TypeError;                 // no answer at all (weak signal): try again, the photo is kept
   // 1D21: "no" from the office is final (not a photo, too big, the item is gone); only a busy server is asked again
   const no=!net&&e.status>=400&&e.status<500&&![401,408,425,429].includes(e.status);
   if(!net)q.tries++;if(!net&&(no||q.tries>=6)){queue.shift();QDB.del(q.id);toast(e.message,true);paint();continue}
   sending=false;paint();setTimeout(pump,net?10000:6000);return}}
 sending=false;if(D)paint();sendTimes()}
addEventListener('online',()=>{pump();sendTimes();sendNotes()});
// 1C63: a time pressed with no signal is kept on the phone, with the minute it was pressed, and sent when there is signal
const TKEY='bm-drv-t-'+tok;let waitT={};try{waitT=JSON.parse(localStorage.getItem(TKEY)||'{}')||{}}catch(_){}
const saveT=()=>{try{Object.keys(waitT).length?localStorage.setItem(TKEY,JSON.stringify(waitT)):localStorage.removeItem(TKEY)}catch(_){}};
let sendingT=false;
async function sendTimes(){if(sendingT||!D||D.preview||!Object.keys(waitT).length)return;sendingT=true;
 try{for(const [k,x] of Object.entries(waitT)){
  try{D=await api('/time',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k,value:x.value,loc:x.loc})});delete waitT[k];saveT();toast('Time sent · '+fmtT(x.value))}
  catch(e){if(later(e))break;if(e.message==='stopped'){waitT={};saveT();return}delete waitT[k];saveT();toast(e.message,true)}}}
 finally{sendingT=false;if(D)paint()}}
// where Now was pressed: the GPS first, then the ordinary way; the time is kept even without a place
function whereNow(){return new Promise(res=>{if(!navigator.geolocation)return res(null);let done=false;const fin=v=>{if(!done){done=true;res(v)}};setTimeout(()=>fin(null),16000);
 const ok=p=>fin({lat:+p.coords.latitude.toFixed(6),lon:+p.coords.longitude.toFixed(6),acc:Math.round(p.coords.accuracy||0)});
 navigator.geolocation.getCurrentPosition(ok,e=>{if(e&&e.code===1)return fin({note:'Location not shared'});navigator.geolocation.getCurrentPosition(ok,()=>fin({note:'No location found'}),{enableHighAccuracy:false,timeout:9000,maximumAge:600000})},{enableHighAccuracy:true,timeout:6000,maximumAge:60000})})}
const timeRow=k=>{const r=rows().find(x=>x[0]===k)||[k,'',''];return {label:r[1],at:(r[2]||(D.times||{})[k]||(waitT[k]||{}).value||'')}};
app.addEventListener('click',async e=>{
 const off=e.target.closest('[data-off]');
 if(off&&!busyTime){const k=off.dataset.off,r=timeRow(k);if(!confirm(`Take off “${r.label} · ${fmtT(r.at)}”? Press Now again when it happens.`))return;   // 1D21: the wrong line was pressed
  const was=waitT[k];delete waitT[k];saveT();
  try{D=await api('/time',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k,off:true})});toast('Taken off')}
  catch(err){if(err instanceof TypeError){if(was&&!((D.times||{})[k]))toast('Taken off');else{if(was){waitT[k]=was;saveT()}toast('No signal — try again when you have signal',true)}}else if(err.message!=='stopped')toast(err.message,true)}
  if(D)paint();return}
 const n=e.target.closest('[data-now]');
 if(n&&!busyTime){const k=n.dataset.now,had=timeRow(k);if(had.at&&!confirm(`Change “${had.label}” from ${fmtT(had.at)} to now?`))return;   // 1D21: Again is not pressed by accident
  const val=nowLocal();busyTime=k;paint();const loc=await whereNow();
  try{D=await api('/time',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k,value:val,loc})});delete waitT[k];saveT();toast('Time kept · '+fmtT(val)+(loc&&loc.lat!=null?' · with your place':''))}
  catch(err){if(later(err)){waitT[k]={value:val,loc};saveT();toast((err instanceof TypeError?'No signal':'The server did not answer')+' — '+fmtT(val)+' is kept on the phone and sends by itself')}
   else if(err.message!=='stopped')toast(err.message,true)}
  busyTime='';if(D)paint();return}
 const na=e.target.closest('[data-note-add]');
 if(na){const text=noteDraft.trim();if(!text||D.preview)return;const cid='n'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
  // 1D21: into the list at once, and sent from there: on a slow line a second tap sent it twice, and what was typed meanwhile was wiped
  noteWait.push({cid,text,at:new Date().toISOString()});noteDraft='';saveN();const going=sendNotes(true);paint();await going;return}
 const nd=e.target.closest('[data-note-del]');
 if(nd){if(!confirm('Remove this note?'))return;try{D=await api('/note/'+nd.dataset.noteDel+'/delete',{method:'POST'});paint();toast('Note removed')}catch(err){if(err.message!=='stopped')toast(err.message,true)}return}
 const d=e.target.closest('[data-del]');
 if(d){if(!confirm('Remove this photo?'))return;try{await api('/photo/'+d.dataset.del+'/delete',{method:'POST'});D=await api('');paint();toast('Removed')}catch(err){if(err.message!=='stopped')toast(err.message,true)}}
});
app.addEventListener('input',e=>{if(e.target.id!=='dvNote')return;noteDraft=e.target.value.slice(0,1000);saveN();
 const b=app.querySelector('[data-note-add]');if(b)b.disabled=!noteDraft.trim();const n=document.getElementById('dvNoteN');if(n)n.textContent=noteDraft.length?noteDraft.length+' / 1000':''});
app.addEventListener('change',e=>{const el=e.target;if(el.matches('input[type=file][data-step]')){const fs=[...(el.files||[])];el.value='';if(fs.length)addFiles(fs,el.dataset.step,!!el.dataset.cam)}});
addEventListener('beforeunload',e=>{if(queue.length){e.preventDefault();e.returnValue=''}});
if(!tok)stopped();else load();
})();
