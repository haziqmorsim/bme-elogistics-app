/* BoilerMech V1C·16 — the bell in the top bar: approval steps that wait for you (AI Verification, Quotation).
   The server records a notification for every person who must act when a step moves (user → manager → COO, or back)
   and e-mails them when e-mail is set up. Here: the count, the list, and a click opens the invoice review or the
   quotation. Polls every 45 s while the page is visible, and right after a step was sent. */
(()=>{'use strict';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ago=t=>{const s=(Date.now()-Date.parse(t))/1000;if(!(s>=0))return '';if(s<60)return 'just now';if(s<3600)return Math.floor(s/60)+' min ago';if(s<86400)return Math.floor(s/3600)+' h ago';return Math.floor(s/86400)+' d ago'};
const MAIL={sent:'e-mailed',queued:'e-mail on its way',failed:'e-mail failed — seen here only',off:'',['no e-mail']:'no e-mail address on the account'};
let data={items:[],unread:0,mail:false},open=false,btn=null,panel=null;
async function call(u,o){try{const r=await fetch(u,{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json','Content-Type':'application/json'},...(o||{})});return r.ok?await r.json():null}catch(e){return null}}
function mount(){
 if(btn)return true;const theme=document.getElementById('bmThemeToggle');if(!theme)return false;
 btn=document.createElement('button');btn.type='button';btn.id='bmNotifyBtn';btn.className='bmn-btn';btn.setAttribute('aria-haspopup','dialog');btn.setAttribute('aria-expanded','false');
 btn.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16V11a6 6 0 1 1 12 0v5l1.6 2H4.4z"/><path d="M10 20.5a2 2 0 0 0 4 0"/></svg><span class="bmn-lab">Approvals</span><b class="bmn-n" hidden>0</b>';
 theme.parentNode.insertBefore(btn,theme);
 panel=document.createElement('div');panel.id='bmNotifyPanel';panel.className='bmn-panel';panel.hidden=true;panel.setAttribute('role','dialog');panel.setAttribute('aria-label','Approval notifications');
 document.body.appendChild(panel);
 btn.addEventListener('click',e=>{e.stopPropagation();toggle(!open)});
 document.addEventListener('click',e=>{if(open&&!panel.contains(e.target)&&e.target!==btn)toggle(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&open)toggle(false)});
 // 1D75: Jobs and AI Verification are frames: a click in them never reaches this page, and the list stayed open over them
 addEventListener('blur',()=>setTimeout(()=>{if(open&&document.activeElement&&document.activeElement.tagName==='IFRAME')toggle(false)},0));
 new MutationObserver(()=>{if(open)toggle(false)}).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
 panel.addEventListener('click',onPanel);
 return true}
function place(){if(!btn||!panel)return;const r=btn.getBoundingClientRect();panel.style.top=Math.round(r.bottom+8)+'px';panel.style.right=Math.max(10,Math.round(innerWidth-r.right))+'px'}
function toggle(v){open=v;panel.hidden=!v;btn.setAttribute('aria-expanded',String(v));if(v){place();render();load();loadWork()}}
/* 1C41: the reviews waiting for you come from the same count as the AI Verification badge (and its page's
   “Waiting for you”), so the numbers always agree; the bell's own number is the new (unread) updates */
/* 1D34 · To do: what waits for this person, from the records themselves (/api/my-work, asked when the panel is opened). One line each: how
   many, what to do, the oldest ones to open at once; "See all" opens the page with only those. */
let work=null,workAt=0,workBusy=false;
const WORK={approve:['job to approve','jobs to approve'],back:['job sent back to you','jobs sent back to you'],prices:['supplier price to approve','supplier prices to approve'],issue:['work order to check and issue','work orders to check and issue'],
 sign:['work order to get signed','work orders to get signed'],ending:['quotation ends within 7 days','quotations end within 7 days'],noinvoice:['approved job without an invoice yet','approved jobs without an invoice yet']};
const HINT={noinvoice:'Approved two weeks ago or more',ending:'Ask the supplier for new rates before they end',sign:'Issued, no signed copy attached'};
const since=(k,d)=>d==null?'':k==='ending'?(d===0?'today':-d===1?'tomorrow':`in ${-d} days`):d<1?'today':d===1?'1 day':d+' days';
async function loadWork(){if(workBusy||work&&Date.now()-workAt<20000)return;workBusy=true;const d=await call('/api/my-work');workBusy=false;if(d&&Array.isArray(d.work)){work=d.work;workAt=Date.now();render()}}
function workHtml(w){const G=(work||[]).filter(g=>WORK[g.key]&&g.n>0),rows=[];
 if(w)rows.push(`<div class="bmn-do"><button type="button" class="bmn-dogo" data-wait><b>${w}</b><span>invoice${w===1?'':'s'} waiting for you</span><em>See all</em></button></div>`);
 for(const g of G)rows.push(`<div class="bmn-do"><button type="button" class="bmn-dogo" data-work="${g.key}"${HINT[g.key]?` title="${HINT[g.key]}"`:''}><b>${g.n}</b><span>${WORK[g.key][g.n===1?0:1]}</span><em>See all</em></button>
  ${/^(approve|back|prices)$/.test(g.key)||g.n===1?`<div class="bmn-dorows">${(g.rows||[]).slice(0,3).map(r=>`<button type="button" data-workrow="${g.key}:${esc(r.id)}" title="${esc([r.no,r.text].filter(Boolean).join(' · '))}"><b>${esc(r.no||r.text||'Open')}</b>${r.no&&r.text?`<span>${esc(r.text)}</span>`:''}${since(g.key,r.days)?`<i>${since(g.key,r.days)}</i>`:''}</button>`).join('')}</div>`:''}</div>`);
 if(!rows.length)return work?'<p class="bmn-clear">Nothing is waiting for you.</p>':'';
 return rows.join('')}
function goWork(k,id){
 if(id){if(k==='approve'||k==='back'||k==='noinvoice')return go('quotation',id);if(k==='prices')return go('price',id);if(k==='ending')return go('quote',id);if(k==='issue'||k==='sign'){if(window.BMWorkOrderView)return BMWorkOrderView.go({openWo:id});return view('workorder')}}
 const later=(f,n=0)=>{let ok=false;try{ok=f()}catch(_){}if(!ok&&n<40)setTimeout(()=>later(f,n+1),250)};
 if(k==='prices'){if(window.BMLorryView)BMLorryView.asked();return}
 if(k==='ending'){if(window.BMRequestView)BMRequestView.records();later(()=>window.BMQuoteRecords&&BMQuoteRecords.only&&BMQuoteRecords.only('Week'));return}
 if(k==='issue'||k==='sign'){view('workorder');later(()=>window.BMWorkOrders&&BMWorkOrders.only&&BMWorkOrders.only(k==='issue'?'Draft':'To sign'));return}
 view('quotation');later(()=>{const f=document.getElementById('quotationFrame'),L=f&&f.contentWindow&&f.contentWindow.BMQuotationLibrary;return !!(L&&L.only&&L.only({approve:'Manager Review',back:'~back',noinvoice:'~noinvoice'}[k]))})}
const waitingReviews=()=>{const q=window.BMQueue&&Number(window.BMQueue.verification);return q>0?q:0};
function render(){
 if(!btn)return;const n=data.unread||0,w=waitingReviews(),b=btn.querySelector('.bmn-n');b.hidden=!n;b.textContent=n>99?'99+':String(n);btn.classList.toggle('has',n>0);
 btn.title=[n?`${n} new update${n===1?'':'s'}`:'',w?`${w} invoice review${w===1?'':'s'} waiting for you`:''].filter(Boolean).join(' · ')||'Approval notifications';
 if(!panel||panel.hidden)return;
 const it=data.items||[];
 // a step that has moved on since (a newer notice about the same invoice or quotation) is no longer a to-do
 const seen=new Set(),later=it.map(x=>{const k=x.kind+'|'+x.refId,had=seen.has(k);seen.add(k);return x.todo?x.todo!=='open':had});
 panel.innerHTML=`<div class="bmn-head"><b>Approvals</b><span>${n?n+' new':'nothing new'}</span>${n?'<button type="button" class="bmn-all" data-all>Mark all read</button>':''}</div>
  <div class="bmn-body"><h3 class="bmn-h">To do</h3><div class="bmn-work">${workHtml(w)}</div><h3 class="bmn-h">What happened</h3>
  <div class="bmn-list">${it.length?it.map((x,i)=>`<button type="button" class="bmn-item ${x.read?'':'new'}${later[i]?' old':''}" data-id="${x.id}" data-kind="${esc(x.kind)}" data-ref="${esc(x.refId)}">
   <span class="bmn-ic ${x.kind==='quotation'?'q':x.kind==='delivery'?'d':x.kind==='price'?'q':'v'}" aria-hidden="true">${x.kind==='quotation'?'J':x.kind==='delivery'?'DL':x.kind==='price'?'RM':'AI'}</span>
   <span class="bmn-tx"><b>${esc(x.title)}</b>${line(x,later[i])}<small class="bmn-meta">${esc(ago(x.at))}${MAIL[x.email]?' · '+esc(MAIL[x.email]):''}</small></span></button>`).join('')
   :'<p class="bmn-empty">When an invoice review or a job is sent to you — or returned, or approved — or a driver sends photos or times, it appears here.</p>'}</div></div>
  <p class="bmn-foot">${data.mail?'You also get these by e-mail.':'E-mail is not set up yet — notifications show here. An administrator can set up e-mail under User Management → E-mail notifications.'}</p>`}
/* V1C·20: the first line says what to do ("To do: Please approve or reject it."), then the record */
function line(x,moved){const L=String(x.body||'').split('\n').filter(Boolean);const todo=/^(Invoice review|Quotation|Job|Price request):/.test(L[0]||'')?'':L.shift();const note=x.kind==='delivery'?'':(L.find(t=>/^Note: ./.test(t))||'').slice(6);   // 1D21: the reason it was sent back for
 const act=/^To do:/.test(todo||'');
 const rest=L.slice(1,3).join(' · ');return (todo?(act&&moved?`<small class="bmn-todo done">${x.todo==='rules'?`Nothing needed from you — under the current approval steps this step is the ${esc(x.todoBy==='coo'?'COO':x.todoBy||'other role')}'s.`:'Done — this step has moved on (see the newer notice above).'}</small>`:`<small class="bmn-todo ${act?'act':''}">${esc(todo)}</small>`):'')+(note&&!moved?`<small class="bmn-note">“${esc(note.length>220?note.slice(0,219)+'…':note)}”</small>`:'')+(rest?`<small>${esc(rest)}</small>`:'')}
async function load(){const d=await call('/api/notifications'+(data&&data.v?'?v='+encodeURIComponent(data.v):''));if(d&&!d.same){data=d;render()}}   // 1C33: unchanged → a few bytes
async function onPanel(e){
 if(e.target.closest('[data-wait]')){toggle(false);view('verification');return}
 {const r=e.target.closest('[data-workrow]'),g=!r&&e.target.closest('[data-work]');if(r||g){workAt=0;toggle(false);if(r){const[k,id]=r.dataset.workrow.split(':');goWork(k,UUID.test(id)?id:'')}else goWork(g.dataset.work);return}}
 if(e.target.closest('[data-all]')){const d=await call('/api/notifications/read',{method:'POST',body:'{}'});if(d){data=d;render()}return}
 const it=e.target.closest('.bmn-item');if(!it)return;
 call('/api/notifications/read',{method:'POST',body:JSON.stringify({ids:[+it.dataset.id]})}).then(d=>{if(d){data=d;render()}});
 toggle(false);go(it.dataset.kind,it.dataset.ref)}
const UUID=/^[a-f0-9-]{36}$/i;
function view(v){const t=[...document.querySelectorAll(`.viewtab[data-view="${v}"],[data-view="${v}"]`)].find(x=>x.offsetParent)||document.querySelector(`[data-view="${v}"]`);if(t)t.click();else if(typeof chooseView==='function')chooseView(v)}
function go(kind,ref,at){
 if(kind==='verification'){const f=document.getElementById('verificationFrame');if(f&&UUID.test(ref)){const base=(f.getAttribute('src')||'invoice_verification.html').split('#')[0].replace(/[?&]returnQuote=[^&#]*/,'');f.src=base+'#review='+ref}view('verification')}
 else if(kind==='price'){const open=(n=0)=>{if(window.BMLorryView&&document.body.classList.contains('bm-boot-ready')&&!document.body.classList.contains('bm-nav-permissions-pending')){BMLorryView.asked(UUID.test(ref)?{id:ref}:{});return}if(n<50)setTimeout(()=>open(n+1),300)};open()}   // 1D30: the prices a supplier sent
 else if(kind==='delivery'){if(UUID.test(ref)){location.hash='#delivery/'+ref}view('delivery')}   // 1C63: what a driver sent
 else if(kind==='quotation'){const f=document.getElementById('quotationFrame');if(f&&UUID.test(ref)){const base=(f.getAttribute('src')||'quotation_workbench.html').split('#')[0];f.src=base+'#quote='+ref+(/^(?:&(?:fee|sup)=[A-Za-z0-9_-]{1,64}){1,2}$/.test(at||'')?at:'');
   try{f.contentWindow&&f.contentWindow.postMessage({type:'BM_QUOTE_SHOWN',id:ref},location.origin)}catch(_){}}view('quotation')}
 // 1C85: a supplier quotation replaced — the Quote record, or the Lorry Quotes rate card
 else if(kind==='quote'||kind==='lorryquote'){const open=(n=0)=>{const R=window.BMRequestView,L=window.BMLorryView;   // an e-mail link: the hub may still be starting
   if(!UUID.test(ref))return view('lorry');if((kind==='quote'?R:L)&&document.body.classList.contains('bm-boot-ready')&&!document.body.classList.contains('bm-nav-permissions-pending')){kind==='quote'?R.openQuoteRecord(ref):L.go({id:ref});return}
   if(n<50)setTimeout(()=>open(n+1),300)};open()}}   // 1C75: the same job open already — it refreshes its work order
/* a link from an e-mail: index.html#open=verification:<id> */
// 1C77: …#open=quotation:<id>&fee=<fee row>&sup=<supplier> opens the job at that fee (Analysis → "Open J-41")
function fromHash(){const m=/^#open=(verification|quotation|quote|price):([a-f0-9-]{36})((?:&(?:fee|sup)=[A-Za-z0-9_-]{1,64}){0,2})$/i.exec(location.hash||'');if(!m)return;try{history.replaceState(null,'',location.pathname+location.search)}catch(_){}go(m[1].toLowerCase(),m[2],m[1].toLowerCase()==='quotation'?m[3]:'')}
/* the pages in the frames tell the hub after a step was sent, so the count follows at once */
window.addEventListener('message',e=>{if(e.origin===location.origin&&e.data&&e.data.type==='BM_NOTIFY_REFRESH')setTimeout(load,600)});
window.addEventListener('bm-queue',()=>render());
function start(){if(!mount()){setTimeout(start,800);return}load();
 const ready=()=>setTimeout(fromHash,500);if(document.body.classList.contains('bm-boot-ready'))ready();else{const t=setInterval(()=>{if(document.body.classList.contains('bm-boot-ready')){clearInterval(t);ready()}},400);setTimeout(()=>clearInterval(t),60000)}}
// 1C36: only while someone is using the page (a tab left open all day must not keep the cloud server awake —
// Vercel bills every minute it is kept busy); coming back to the tab refreshes at once
let lastUse=Date.now();['pointerdown','keydown','wheel','touchstart'].forEach(ev=>addEventListener(ev,()=>{lastUse=Date.now()},{passive:true,capture:true}));
window.BMLastUse=()=>lastUse;
setInterval(()=>{if(!document.hidden&&Date.now()-lastUse<2*60000)load()},180000);   // 1C56: only while someone is working (each call keeps a billed server copy up 5 min)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()});
addEventListener('resize',()=>{if(open)place()});
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
// 1C66: open AI Verification ready to check a supplier's invoice — the quotation and the approved supplier already chosen
function check(quoteId,supplierId,via){const f=document.getElementById('verificationFrame');if(!f||!UUID.test(quoteId||'')||!/^(?:svc:)?[A-Za-z0-9_-]{1,40}$/.test(supplierId||''))return false;
 const base=(f.getAttribute('src')||'invoice_verification.html').split('#')[0].replace(/[?&]returnQuote=[^&#]*/,'');
 f.src=base+'#check='+quoteId+':'+supplierId+(via?':'+encodeURIComponent(String(via).slice(0,40)):'');view('verification');return true}
window.BMNotify={load,go,check,state:()=>data};
})();
