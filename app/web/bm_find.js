/* 1C60 · Search — Ctrl K (⌘ K on a Mac), "/" or the Search button in the top bar.
   One box for the whole workspace: quotations (Q-no., project, customer, route), work orders (WO no., supplier,
   project), deliveries (DL no., DO, plate, route), requests (trip no., customer, route) and the pages themselves,
   plus a few quick actions (new delivery, new work order, new trip, create quotation, light / dark).
   Every result opens through the page's own door (its menu tab and the same "open" the page uses), so it shows
   exactly what the page would show; a page the account may not open is not searched. Lists are read when the box
   opens (a copy younger than 15 s is reused). Nothing is sent anywhere else. */
(function(){
'use strict';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const SVG=p=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
const I={search:SVG('<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>'),
 plus:SVG('<path d="M12 5v14M5 12h14"/>'),moon:SVG('<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'),
 clock:SVG('<circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 2"/>'),cube:SVG('<path d="M12 3 4 7.5v9L12 21l8-4.5v-9z"/><path d="M4 7.5 12 12l8-4.5M12 12v9"/>')};
const IS_MAC=/Mac|iPhone|iPad/.test(navigator.platform||'');
const tabOf=v=>document.querySelector('#bmSideMenu .viewtabs > .viewtab[data-view="'+v+'"]');
const usable=t=>!!t&&!t.hidden&&!t.disabled&&!t.classList.contains('bm-access-denied');
const can=v=>usable(tabOf(v));
const icoOf=v=>tabOf(v)?.querySelector('.bm-nav-ico')?.innerHTML||I.search;
const colOf=v=>{try{return getComputedStyle(tabOf(v)).getPropertyValue('--nav').trim()}catch(_){return ''}};
const nameOf=t=>(t.querySelector('.bm-nav-text')?.textContent||t.getAttribute('aria-label')||t.dataset.view||'').trim();
const HINT={quotation:'Build, compare and send quotations',verification:'Check supplier invoices against the quotation',request:'Trips and the suppliers’ quote records',
 workorder:'Subcontract work orders',packing:'Packing lists, volume and 3D packing',delivery:'The lorry, its times and photos',journey:'The whole route, stage by stage',
 insights:'Costs by stage, supplier and project',table:'Every cost record',invoice:'Invoices read and matched',land:'Bring Excel files in',manage:'Fees and tax settings',master:'The master list'};
const route=(a,b)=>[a,b].filter(Boolean).join(' → ');
const SOURCES=[
 {k:'quotation',label:'Quotations',url:'/api/quotation-board',arr:'quotations',
  map:x=>({id:x.id,title:x.quotationNumber||'Quotation',sub:[x.project,x.customer,route(x.origin,x.destination)].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.quotationNumber,x.project,x.customer,x.origin,x.destination,x.status,x.createdBy].join(' '),at:x.updatedAt||''})},
 {k:'workorder',label:'Work orders',url:'/api/quotation-workorders',arr:'orders',
  map:x=>({id:x.id,title:x.woNo||'Work order (draft)',sub:[x.supplier,(x.projects||[]).join(', '),x.firstLine].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.woNo,x.supplier,(x.projects||[]).join(' '),x.firstLine,x.status,x.vendorNo,x.requestor].join(' '),at:x.updatedAt||''})},
 {k:'delivery',label:'Deliveries',url:'/api/deliveries',arr:'deliveries',
  map:x=>({id:x.id,title:x.no||'Delivery',sub:[route(x.from,x.to),x.plate,x.doNo,x.projectNo].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.no,x.from,x.to,x.plate,x.doNo,x.woNo,x.projectNo,x.haulier,x.type,x.status,x.tripLabel].join(' '),at:x.updatedAt||x.date||''})},
 {k:'request',label:'Requests',url:'/api/quotation-trips',arr:'trips',
  map:x=>({id:x.id,title:x.tripNo||x.customer||'Trip request',sub:[x.tripNo?x.customer:'',route(x.origin,x.destination),x.project].filter(Boolean).join(' · '),tag:x.status||'',
   hay:[x.tripNo,x.customer,x.origin,x.destination,x.project,x.status].join(' '),at:x.updatedAt||x.createdAt||''})}
];
const ACTIONS=[
 {id:'new-delivery',title:'New delivery',sub:'Start a delivery record — lorry, times and photos',view:'delivery',words:'new delivery add lorry photo',run:()=>window.BMDeliveryView&&window.BMDeliveryView.go({create:true})},
 {id:'new-wo',title:'New work order',sub:'A blank work order',view:'workorder',words:'new work order wo add subcontract',run:()=>{window.BMWorkOrderView&&window.BMWorkOrderView.show();clickWhen('#workOrderView [data-act="new"]')}},
 {id:'new-trip',title:'New trip request',sub:'Ask for a trip on a route',view:'request',words:'new trip request lorry route add',run:()=>{tabOf('request')?.click();clickWhen('#requestView [data-act="new"]')}},
 {id:'new-quote',title:'Create quotation',sub:'Reuse a past one, a standard scenario or Excel',view:'quotation',words:'new create quotation quote',run:()=>{tabOf('quotation')?.click();inQuotation(lib=>lib.create&&lib.create())}},
 {id:'planner',title:'Load planner (3D)',sub:'How the cargo fits on the lorry',view:'delivery',words:'load planner 3d lorry cargo pack fit',run:()=>{window.BMDeliveryView&&window.BMDeliveryView.show();clickWhen('#deliveryView [data-act="planner"]')}},
 {id:'theme',title:'Switch light / dark',sub:'The same as the top-bar button',view:null,words:'theme dark light mode night',run:()=>document.getElementById('bmThemeToggle')?.click(),icon:I.moon}
];
function clickWhen(sel,n){n=n||0;const el=[...document.querySelectorAll(sel)].find(x=>x.offsetParent!==null&&!x.disabled);if(el){el.click();return}if(n<40)setTimeout(()=>clickWhen(sel,n+1),150)}
function inQuotation(fn,n){n=n||0;try{const w=document.getElementById('quotationFrame')?.contentWindow;const lib=w&&w.BMQuotationLibrary;if(lib&&lib.open&&w.document.readyState==='complete'){fn(lib);return}}catch(_){}
 if(n<60)setTimeout(()=>inQuotation(fn,n+1),150)}
function openRecord(k,id){
 if(k==='quotation'){tabOf('quotation')?.click();inQuotation(lib=>lib.open(id));return}
 if(k==='workorder'){window.BMWorkOrderView&&window.BMWorkOrderView.go({openWo:id});return}
 if(k==='delivery'){window.BMDeliveryView&&window.BMDeliveryView.go({id});return}
 if(k==='request'){tabOf('request')?.click();window.BMRequestView&&window.BMRequestView.openRequest(id)}
}

// ── data ─────────────────────────────────────────────────────────────────────────────────────────────────────
const cache={};let loadingAll=null;
async function fetchSource(s){
 const c=cache[s.k];if(c&&Date.now()-c.at<15000)return c.rows;
 try{const r=await fetch(s.url,{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json'}});if(!r.ok)throw 0;
  const j=await r.json();const rows=(j[s.arr]||[]).map(s.map);cache[s.k]={at:Date.now(),rows};return rows}
 catch(_){cache[s.k]={at:Date.now()-5000,rows:(c&&c.rows)||[],failed:true};return (c&&c.rows)||[]}
}
function loadAll(){if(!loadingAll)loadingAll=Promise.all(SOURCES.filter(s=>can(s.k)).map(fetchSource)).finally(()=>{loadingAll=null;draw()});return loadingAll}
// a record saved anywhere makes the copies stale (Work Orders, Deliveries, Quotation and Request all save with POST)
const origFetch=window.fetch;
window.fetch=function(u,o){const p=origFetch.apply(this,arguments);try{const m=String((o&&o.method)||'GET').toUpperCase();if(m!=='GET'&&m!=='HEAD'&&/\/api\/(quotation-board|quotation-workorders|deliveries|quotation-trips)/.test(String(u&&u.url||u)))
 p.then(()=>{for(const k in cache)cache[k].at=0}).catch(()=>{})}catch(_){}return p};

// ── recent ───────────────────────────────────────────────────────────────────────────────────────────────────
const RKEY='bm_find_recent_v1';
const recent=()=>{try{const v=JSON.parse(localStorage.getItem(RKEY)||'[]');return Array.isArray(v)?v:[]}catch(_){return []}};
function remember(it){if(!it.k||!it.id)return;try{const r=recent().filter(x=>!(x.k===it.k&&x.id===it.id));r.unshift({k:it.k,id:it.id,title:it.title,sub:it.sub,tag:it.tag});localStorage.setItem(RKEY,JSON.stringify(r.slice(0,8)))}catch(_){}}

// ── search ───────────────────────────────────────────────────────────────────────────────────────────────────
const norm=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'');
function score(it,words,hay){
 const t=norm(it.title);let sc=0;
 for(const w of words){if(!hay.includes(w))return -1;if(t===w)sc+=120;else if(t.startsWith(w))sc+=60;else if(t.includes(w))sc+=30;else sc+=8}
 return sc+(it.at?Math.min(10,Math.max(0,10-(Date.now()-Date.parse(it.at))/864e5/30)):0);
}
function results(q){
 const words=norm(q).split(/[\s,]+/).filter(Boolean);const groups=[];
 const pages=[...document.querySelectorAll('#bmSideMenu .viewtabs > .viewtab[data-view]')].filter(usable).filter(t=>t.dataset.view!=='supplier')
  .map(t=>({kind:'page',k:t.dataset.view,id:t.dataset.view,title:nameOf(t),sub:HINT[t.dataset.view]||'',view:t.dataset.view}));
 const acts=ACTIONS.filter(a=>!a.view||can(a.view)).map(a=>({kind:'action',id:a.id,title:a.title,sub:a.sub,view:a.view,icon:a.icon||I.plus,run:a.run,words:a.words}));
 if(!words.length){
  const r=recent().filter(x=>can(x.k));if(r.length)groups.push(['Recent',r.map(x=>({kind:'record',...x,recent:true}))]);
  groups.push(['Quick actions',acts.slice(0,5)]);groups.push(['Pages',pages]);return groups}
 const pick=(list,hayOf,n)=>list.map(it=>({it,s:score(it,words,norm(hayOf(it)))})).filter(x=>x.s>=0).sort((a,b)=>b.s-a.s).slice(0,n).map(x=>x.it);
 const pg=pick(pages,p=>p.title+' '+p.sub+' '+p.k,4);const ac=pick(acts,a=>a.title+' '+a.words,3);
 const recs=[];
 for(const s of SOURCES){if(!can(s.k))continue;const rows=(cache[s.k]&&cache[s.k].rows)||[];
  const hits=pick(rows.map(r=>({kind:'record',k:s.k,...r})),r=>r.hay,6);if(hits.length)recs.push([s.label,hits,hits[0]._s])}
 // the group whose best hit is best comes first; a number typed in full puts its record on top
 recs.forEach(g=>g[2]=score(g[1][0],words,norm(g[1][0].hay)));recs.sort((a,b)=>b[2]-a[2]);
 for(const g of recs)groups.push([g[0],g[1]]);
 if(pg.length)groups.push(['Pages',pg]);if(ac.length)groups.push(['Actions',ac]);
 return groups;
}

// ── the box ──────────────────────────────────────────────────────────────────────────────────────────────────
let wrap=null,input=null,list=null,flat=[],sel=0,lastFocus=null,btn=null;
function mark(text,words){let h=esc(text);for(const w of words.filter(x=>x.length>1).sort((a,b)=>b.length-a.length)){const re=new RegExp('('+w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','ig');h=h.replace(/(<[^>]*>)|([^<]+)/g,(m,tag,txt)=>tag?tag:txt.replace(re,'<mark>$1</mark>'))}return h}
function draw(){
 if(!wrap)return;const q=input.value;const words=norm(q).split(/[\s,]+/).filter(Boolean);
 const groups=results(q);flat=[];let html='';
 for(const [label,items] of groups){if(!items.length)continue;
  html+='<div class="bmf-group" role="group" aria-label="'+esc(label)+'"><p class="bmf-gl">'+esc(label)+'</p>';
  for(const it of items){const i=flat.length;flat.push(it);
   const v=it.kind==='page'?it.view:it.kind==='record'?it.k:it.view;const c=v?colOf(v):'';
   const ico=it.kind==='action'?it.icon:it.recent?icoOf(it.k):icoOf(v);
   html+='<div class="bmf-item" role="option" id="bmf-o'+i+'" data-i="'+i+'" aria-selected="false"'+(c?' style="--c:'+esc(c)+'"':'')+'>'
    +'<span class="bmf-ico">'+ico+'</span><span class="bmf-t"><b>'+mark(it.title,words)+'</b>'+(it.sub?'<small>'+mark(it.sub,words)+'</small>':'')+'</span>'
    +(it.tag?'<em class="bmf-tag">'+esc(it.tag)+'</em>':'')+(it.recent?'<span class="bmf-r" aria-hidden="true">'+I.clock+'</span>':'')
    +'<span class="bmf-go" aria-hidden="true">'+(it.kind==='action'?'Run':'Open')+' ↵</span></div>'}
  html+='</div>'}
 const busy=!!loadingAll,failed=SOURCES.filter(s=>can(s.k)&&cache[s.k]&&cache[s.k].failed).map(s=>s.label.toLowerCase());
 if(!flat.length)html='<div class="bmf-empty">'+(busy?'<span class="bmf-spin" aria-hidden="true"></span>Looking…':'<b>Nothing found for “'+esc(q)+'”</b><span>Try a number (Q-12, WO26-0003, DL2612-004), a project, a customer, a plate or a place.</span>')+'</div>';
 list.innerHTML=html;sel=Math.min(sel,Math.max(0,flat.length-1));select(sel,false);
 const st=wrap.querySelector('.bmf-status');st.textContent=busy?'Reading the lists…':failed.length?'Could not read '+failed.join(', '):'';
}
function select(i,scroll){
 const items=list.querySelectorAll('.bmf-item');items.forEach(e=>e.setAttribute('aria-selected','false'));
 const el=items[i];if(!el){input.removeAttribute('aria-activedescendant');return}
 el.setAttribute('aria-selected','true');input.setAttribute('aria-activedescendant',el.id);if(scroll!==false)el.scrollIntoView({block:'nearest'});
}
function run(i){
 const it=flat[i];if(!it)return;close(true);
 if(it.kind==='page'){const t=tabOf(it.view);if(t&&!t.classList.contains('active'))t.click()}
 else if(it.kind==='action'){it.run()}
 else{remember(it);openRecord(it.k,it.id)}
}
function open(){
 if(wrap){input.focus();input.select();return}
 lastFocus=document.activeElement;
 wrap=document.createElement('div');wrap.className='bmf-wrap';
 wrap.innerHTML='<div class="bmf-box" role="dialog" aria-modal="true" aria-label="Search the workspace"><label class="bmf-in"><span class="bmf-lens">'+I.search+'</span>'
  +'<input type="search" role="combobox" aria-expanded="true" aria-controls="bmfList" aria-autocomplete="list" autocomplete="off" spellcheck="false" placeholder="Search quotations, work orders, deliveries, requests…">'
  +'<button type="button" class="bmf-esc" aria-label="Close">Esc</button></label><div class="bmf-list" id="bmfList" role="listbox" aria-label="Results"></div>'
  +'<div class="bmf-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>'+(IS_MAC?'⌘':'Ctrl')+'</kbd><kbd>K</kbd> from any page</span><span class="bmf-status" role="status"></span></div></div>';
 document.body.append(wrap);document.body.classList.add('bmf-locked');
 input=wrap.querySelector('input');list=wrap.querySelector('.bmf-list');
 input.addEventListener('input',()=>{sel=0;draw()});
 input.addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!flat.length)return;sel=(sel+(e.key==='ArrowDown'?1:-1)+flat.length)%flat.length;select(sel)}
  else if(e.key==='Home'&&e.ctrlKey){e.preventDefault();sel=0;select(0)}
  else if(e.key==='End'&&e.ctrlKey){e.preventDefault();sel=flat.length-1;select(sel)}
  else if(e.key==='Enter'){e.preventDefault();run(sel)}
  else if(e.key==='Escape'){e.preventDefault();if(input.value){input.value='';sel=0;draw()}else close()}
  else if(e.key==='Tab'){e.preventDefault()}});
 list.addEventListener('mousemove',e=>{const it=e.target.closest('.bmf-item');if(it&&+it.dataset.i!==sel){sel=+it.dataset.i;select(sel,false)}});
 list.addEventListener('click',e=>{const it=e.target.closest('.bmf-item');if(it)run(+it.dataset.i)});
 wrap.addEventListener('mousedown',e=>{if(e.target===wrap)close()});
 wrap.querySelector('.bmf-esc').addEventListener('click',()=>close());
 requestAnimationFrame(()=>wrap&&wrap.classList.add('on'));
 draw();loadAll();input.focus();
}
function close(keepFocus){
 if(!wrap)return;wrap.remove();wrap=null;input=null;list=null;flat=[];document.body.classList.remove('bmf-locked');
 if(!keepFocus&&lastFocus&&document.contains(lastFocus))try{lastFocus.focus({preventScroll:true})}catch(_){}
}
// another dialog on screen (a drawer that slid away does not count)
const modalOpen=()=>[...document.querySelectorAll('[aria-modal="true"],dialog[open]')].some(m=>{if(m.hidden||m.closest('[hidden],.hide'))return false;const c=getComputedStyle(m);if(c.display==='none'||c.visibility==='hidden'||+c.opacity===0)return false;
 const r=m.getBoundingClientRect();return r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight});
const typing=t=>t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&String(e.key).toLowerCase()==='k'){e.preventDefault();wrap?close():open();return}
 if(e.key==='/'&&!wrap&&!typing(e.target)&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!modalOpen()){e.preventDefault();open()}
});
// the button in the top bar
function mount(n){
 n=n||0;const theme=document.getElementById('bmThemeToggle');if(!theme){if(n<40)setTimeout(()=>mount(n+1),250);return}
 if(document.getElementById('bmFindBtn'))return;
 btn=document.createElement('button');btn.type='button';btn.id='bmFindBtn';btn.className='bmf-btn';btn.setAttribute('aria-label','Search the workspace ('+(IS_MAC?'⌘':'Ctrl')+' K)');btn.setAttribute('aria-haspopup','dialog');
 btn.title='Search quotations, work orders, deliveries and requests — '+(IS_MAC?'⌘':'Ctrl')+' K or /';
 btn.innerHTML=I.search+'<span class="bmf-lab">Search</span><kbd class="bmf-k">'+(IS_MAC?'⌘':'Ctrl')+' K</kbd>';
 const bar=theme.parentNode;bar.insertBefore(btn,bar.firstChild);btn.addEventListener('click',open);
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>mount());else mount();
window.BMFind={open,close,_results:results,_cache:cache};
})();
