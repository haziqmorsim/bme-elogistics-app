(()=>{
 'use strict';
 const nav=document.querySelector('.workspace-nav-row .viewtabs');
 const workspace=document.querySelector('.workspace');
 if(!nav||!workspace) return;
 const rail=document.createElement('aside');
 rail.id='bmSideMenu';rail.setAttribute('aria-label','Main navigation');
 rail.innerHTML='<div class="bm-menu-head"><span class="bm-brand-mark" aria-hidden="true">BM</span><span class="bm-menu-title"><b>BoilerMech</b><small>Logistics workspace</small></span><button type="button" id="bmMenuToggle" aria-label="Collapse navigation" aria-expanded="true" ><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m14.5 6-6 6 6 6"/></svg></button></div>';
 document.body.appendChild(rail); rail.appendChild(nav);
 // The tabs were moved into the left rail. Replace their old empty slot with a compact page indicator.
 const oldToolbar=document.querySelector('.workspace-nav-row .viewbar');
 const mainHeading=document.querySelector('.workspace-heading');
 const journeyTools=oldToolbar?.querySelector('.quick-actions');
 const journeyTarget=document.querySelector('.main .controlbar');
 if(journeyTools&&journeyTarget){
   journeyTools.classList.add('bm-journey-saved-tools');
   journeyTools.setAttribute('aria-hidden','true');
   journeyTarget.parentNode.insertBefore(journeyTools,journeyTarget);
 }
 const workspaceToggle=document.querySelector('.workspace-toggle-row');
 let pageIndicator=null;
 if(oldToolbar){
   pageIndicator=document.createElement('div');
   pageIndicator.id='bmCurrentPage';
   pageIndicator.className='bm-current-page';
   pageIndicator.setAttribute('aria-live','polite');
   if(mainHeading){
     const controls=document.createElement('div');
     controls.className='bm-heading-controls';
     mainHeading.appendChild(controls);
     controls.appendChild(pageIndicator);
     const filterButton=workspaceToggle?.querySelector('#sidebarToggle');
     const journeyMain=document.querySelector('.workspace .main');
     if(filterButton && journeyMain){
       // Keep the filter button outside the saved-views container, which is hidden.
       const searchbar=journeyMain.querySelector('.searchbar');
       const filterRow=document.createElement('div');filterRow.id='bmFilterControlRow';filterRow.className='bm-filter-control-row';
       if(searchbar)searchbar.insertAdjacentElement('afterend',filterRow);
       else journeyMain.insertBefore(filterRow,journeyMain.firstChild);
       filterRow.appendChild(filterButton);
       filterButton.classList.add('bm-left-filter-toggle');
       filterButton.removeAttribute('style');
     }

   }else{oldToolbar.insertBefore(pageIndicator,oldToolbar.firstChild);}
 }

 const iconMap={
   delivery:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 15.5V7.5c0-.6.4-1 1-1h9c.6 0 1 .4 1 1v8"></path><path d="M13.5 10h3.4l2.6 3v2.5"></path><circle cx="6.5" cy="17" r="1.6"></circle><circle cx="16.5" cy="17" r="1.6"></circle><path d="M5.5 11.5l1.6 1.6 3-3"></path></svg>`,
   workorder:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6z"></path><path d="M15 3v4h4M9 11h7M9 15h7M9 19h4"></path><path d="M3.5 8.5 6 11"></path></svg>`,
   request:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 16.5V7.8c0-.7.6-1.3 1.3-1.3h9.4c.7 0 1.3.6 1.3 1.3v8.7"></path><path d="M15 10h3.2l2.8 3.3v3.2h-6"></path><circle cx="7" cy="17.5" r="1.8"></circle><circle cx="17" cy="17.5" r="1.8"></circle><path d="M6.5 10.5h5M6.5 13h3"></path></svg>`,
   packing:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5v-9Z"></path><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9"></path><path d="m7.8 5.3 8.4 4.5"></path></svg>`,
   verification:`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="3" width="16" height="18" rx="2"></rect><path d="M8 8h8M8 12h4m-4 5 2 2 5-5"></path></svg>`,
   journey:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 18c0-1.66 1.34-3 3-3h3.5c1.38 0 2.5-1.12 2.5-2.5S15.12 10 16.5 10H18"></path><circle cx="5" cy="18" r="2.2"></circle><circle cx="18.5" cy="10" r="2.2"></circle><path d="M9 6l3-3 3 3"></path><path d="M12 3v5"></path></svg>`,
   insights:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19h16"></path><path d="M7 16V9"></path><path d="M12 16V5"></path><path d="M17 16v-4"></path><path d="M6 8l5-4 5 2 2-2"></path></svg>`,
   table:`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="5" width="16" height="14" rx="1.5"></rect><path d="M4 10h16M9.33 5v14M14.66 5v14"></path></svg>`,
   invoice:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h8l4 4v13l-2-1-2 1-2-1-2 1-2-1-2 1V4.5A1.5 1.5 0 0 1 7 3Z"></path><path d="M15 3v5h5"></path><path d="M9 11h6M9 15h6"></path></svg>`,
   manage:`<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="2.7"></circle><path d="M19.4 15a1 1 0 0 0 .2 1.1l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1 1 0 0 0-1.1-.2 1 1 0 0 0-.6.9V20a2 2 0 1 1-4 0v-.2a1 1 0 0 0-.6-.9 1 1 0 0 0-1.1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1 1 0 0 0 .2-1.1 1 1 0 0 0-.9-.6H4a2 2 0 1 1 0-4h.2a1 1 0 0 0 .9-.6 1 1 0 0 0-.2-1.1l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1 1 0 0 0 1.1.2 1 1 0 0 0 .6-.9V4a2 2 0 1 1 4 0v.2a1 1 0 0 0 .6.9 1 1 0 0 0 1.1-.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1 1 0 0 0-.2 1.1 1 1 0 0 0 .9.6H20a2 2 0 1 1 0 4h-.2a1 1 0 0 0-.9.6Z"></path></svg>`,
   assistant:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7L12 3Z"></path><path d="M18.5 14.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z"></path><path d="M6 15.5l.6 1.5 1.5.6-1.5.6-.6 1.5-.6-1.5-1.5-.6 1.5-.6.6-1.5Z"></path></svg>`,
   master:`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"></rect><path d="M9 4v16M15 4v16M4 9h16M4 15h16"></path></svg>`,
   land:`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"></rect><path d="M3 10h18M9 4v16M15 4v16"></path></svg>`,
   supplier:`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 13a3 3 0 1 1 0-6 3 3 0 0 1 0 6Zm8 3a3 3 0 1 1 0-6 3 3 0 0 1 0 6Z"></path><path d="M10.5 10.5 13.5 13.5"></path><path d="M4.5 18c1.2-1.7 3-2.5 5-2.5"></path><path d="M14.5 18c1.2-1.4 2.9-2 5-2"></path></svg>`
 };

 // Single source of truth: .workspace.sidebar-collapsed is the actual panel state.
 // Do not change that class when switching between app sections.
 const journeyFilterToggle=document.getElementById('sidebarToggle');
 const syncJourneyFilterButton=()=>{
   if(!journeyFilterToggle)return;
   const isOpen=!workspace.classList.contains('sidebar-collapsed');
   const label=document.getElementById('sidebarToggleLabel');
   if(label)label.textContent=isOpen?'Hide filters':'Show filters';
   journeyFilterToggle.setAttribute('aria-expanded',String(isOpen));
   journeyFilterToggle.setAttribute('aria-label',isOpen?'Hide Journey filters':'Show Journey filters');
 };
 if(journeyFilterToggle){
   // Old app's click callback does the toggle. Synchronize after its handler.
   journeyFilterToggle.addEventListener('click',()=>queueMicrotask(syncJourneyFilterButton));
   new MutationObserver(syncJourneyFilterButton).observe(workspace,{attributes:true,attributeFilter:['class']});
   syncJourneyFilterButton();
 }
 // V25: stable independent visible control. The old #sidebarToggle stays as a handler
 // and does not need to be visible to the user. Never put this inside quick-actions.
 const realToggle=document.getElementById('sidebarToggle');
 const journeyMain=document.querySelector('.workspace .main');
 if(realToggle && journeyMain && !document.getElementById('bmJourneyFilterAction')){
   const control=document.createElement('button');
   control.id='bmJourneyFilterAction';control.type='button';control.className='bm-v25-filter-action';
   control.setAttribute('aria-controls','filterPanel');
   control.textContent='Show filters';
   const toolbar=journeyMain.querySelector('.controlbar');
   (toolbar||journeyMain).prepend(control);
   function refresh(){
     const isOpen=!workspace.classList.contains('sidebar-collapsed');
     control.textContent=isOpen?'Hide filters':'Show filters';
     control.setAttribute('aria-expanded',String(isOpen));
   }
   control.addEventListener('click',()=>{realToggle.click();refresh()});
   new MutationObserver(refresh).observe(workspace,{attributes:true,attributeFilter:['class']});
   refresh();
 }
 const restoreKey='bm_left_nav_collapsed_v1';
 let minimized=true;try{const saved=localStorage.getItem(restoreKey);minimized=saved===null?true:saved==='1'}catch(_){ }
 const toggle=rail.querySelector('#bmMenuToggle');
 const setCollapsed=(v)=>{
  minimized=!!v;
  document.body.classList.toggle('bm-nav-minimized',minimized);
  const label=minimized?'Expand navigation':'Collapse navigation';
  toggle.setAttribute('aria-expanded',String(!minimized));
  toggle.setAttribute('aria-label',label);
  try{localStorage.setItem(restoreKey,minimized?'1':'0')}catch(_){ }
 };
 setCollapsed(minimized);
 toggle.addEventListener('click',()=>setCollapsed(!minimized));
 function decorate(){
  nav.querySelectorAll('.viewtab[data-view]').forEach(tab=>{
   const value=tab.dataset.view;
   if(!tab.dataset.bmLabeled){
    tab.dataset.bmLabeled='1';
    const name=(tab.textContent||value).replace(/^[^A-Za-z]+/,'').trim();
    tab.textContent='';
    const ico=document.createElement('span');ico.className='bm-nav-ico';ico.innerHTML=iconMap[value]||iconMap.master;ico.setAttribute('aria-hidden','true');
    const title=document.createElement('span');title.className='bm-nav-text';title.textContent=name||value;
    tab.append(ico,title);tab.title=name||value;tab.setAttribute('aria-label',name||value);
   }
  });
 }
 decorate();
 // V83: direct-child accordion navigation. Keep every existing .viewtab directly under
 // .viewtabs because legacy route handlers use .viewtabs > .viewtab selectors.
 // V81: keep modules invisible until the signed-in user's permission map arrives.
 document.body.classList.add('bm-nav-permissions-pending');
 const menuGroups=[
  // 1C54: Supplier Quotes is opened from Request → Quote records (one place for supplier rates)
  // 1C55: Excel Import Center back under DATA & ANALYSIS (it brings data in)
  {id:'workspace',name:'WORKSPACE',items:['quotation','request','verification','supplier','workorder','delivery','packing','journey'],hint:'Daily operations'},
  {id:'data',name:'DATA & ANALYSIS',items:['insights','table','invoice','land'],hint:'Costs and evidence'},
  {id:'admin',name:'TOOLS & ADMIN',items:['manage','master'],hint:'Configuration'},
  {id:'other',name:'MORE',items:[],hint:'Additional pages'}
 ];
 // 1C59: two families of pages under a heading of their own, drawn as a small tree (open menu, computer):
 //   Procurement › Quotation, AI Verification, Request   ·   Shipping › Work Orders, Packing List, Deliveries
 const navTree={quote:['quotation','verification','request'],wo:['workorder','packing','delivery']};   // Supplier Quotes opens from Request
 const subNames={quote:'Procurement',wo:'Shipping'},subHints={quote:'Quotation, AI Verification, Request',wo:'Work Orders, Packing List, Deliveries'};
 const subSvg={quote:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.6"/></svg>',
  wo:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5 12 12l9-4.5M12 12v9M7.5 5.2l9 4.6"/></svg>'};
 const subKey='bm_nav_subs_v1';let subPrefs={quote:true,wo:true};
 try{const v=JSON.parse(localStorage.getItem(subKey)||'null');if(v&&typeof v==='object')for(const k in subPrefs)if(typeof v[k]==='boolean')subPrefs[k]=v[k]}catch(_){}
 const subHeads=new Map();
 // the tree is drawn only in the open menu on a computer; the narrow rail and the phone bar show every page as before
 const treeOn=()=>window.innerWidth>820&&!document.body.classList.contains('bm-nav-minimized');
 // 1C59d: folding works on a computer in both the open menu and the narrow rail (the rail shows the two group tiles;
 // a click opens a small menu of their pages). The phone bar keeps every page.
 const foldOn=()=>window.innerWidth>820;
 const railOn=()=>foldOn()&&document.body.classList.contains('bm-nav-minimized');
 const subOf=view=>Object.keys(navTree).find(k=>navTree[k].includes(view));
 const groupByView=new Map(menuGroups.flatMap(g=>g.items.map(v=>[v,g.id])));
 const savedGroupKey='bm_nav_groups_v83';
 let groupPrefs={workspace:true,data:false,admin:false,other:false};
 try {const saved=JSON.parse(localStorage.getItem(savedGroupKey)||'null');
  if(saved && typeof saved==='object')for(const g of menuGroups)if(typeof saved[g.id]==='boolean')groupPrefs[g.id]=saved[g.id];
 } catch(_){ }
 // V84: meaningful category icons. Decorative SVGs do not change route handlers.
 const groupIconPaths={
  workspace:'<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18M10 13v2h4v-2"/>',
  data:'<path d="M4 19h16M6 16v-5M12 16V5M18 16V9"/><circle cx="6" cy="8" r="1"/><circle cx="18" cy="6" r="1"/>',
  admin:'<path d="M12 3.5l1.4 1.3 2-.3.7 1.8 1.9.9-.1 2 1.3 1.5-1.3 1.5.1 2-1.9.9-.7 1.8-2-.3-1.4 1.3-1.4-1.3-2 .3-.7-1.8-1.9-.9.1-2L4.8 11l1.3-1.5-.1-2L7.9 6.6l.7-1.8 2 .3z" transform="translate(0 1)"/><circle cx="12" cy="12" r="2.5"/>',
  other:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>'
 };
 const groupIcon=id=>'<span class="bm-group-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+(groupIconPaths[id]||groupIconPaths.other)+'</svg></span>';
 const groupHeads=new Map();
 const persistGroups=()=>{try{localStorage.setItem(savedGroupKey,JSON.stringify(groupPrefs))}catch(_){ }};
 const syncGroups=()=>{
  for(const g of menuGroups){
   let head=groupHeads.get(g.id);
   if(!head){
    head=document.createElement('button');head.type='button';head.className='bm-nav-group-head';
    head.dataset.group=g.id;head.innerHTML=groupIcon(g.id)+'<span class="bm-group-caption"></span><span class="bm-group-chevron" aria-hidden="true">⌄</span>';
    head.querySelector('.bm-group-caption').textContent=g.name;
    head.title=g.name+' · '+g.hint+' — click to fold or unfold';
    head.setAttribute('aria-label',g.name);
    head.addEventListener('click',()=>{groupPrefs[g.id]=!groupPrefs[g.id];persistGroups();syncGroups()});
    groupHeads.set(g.id,head);
   }
  }
  for(const k of Object.keys(navTree)){if(subHeads.has(k))continue;
   const h=document.createElement('button');h.type='button';h.className='bm-nav-sub-head';h.dataset.sub=k;
   h.innerHTML='<span class="bm-nav-ico" aria-hidden="true">'+subSvg[k]+'</span><span class="bm-nav-text"></span><span class="bm-sub-chevron" aria-hidden="true">⌄</span>';
   h.querySelector('.bm-nav-text').textContent=subNames[k];h.title=subNames[k]+' · '+subHints[k];h.setAttribute('aria-label',subNames[k]);
   h.addEventListener('click',()=>{if(railOn())return openFly(k);setSub(k,!subPrefs[k])});
   subHeads.set(k,h)}
  const tabs=Array.from(nav.querySelectorAll(':scope > .viewtab[data-view]'));
  for(const tab of tabs){tab.dataset.bmGroup=groupByView.get(tab.dataset.view)||'other'};
  // Assemble in one pass, but do not reparent tabs inside wrappers.
  const ordered=[];
  for(const g of menuGroups){
   const items=tabs.filter(tab=>tab.dataset.bmGroup===g.id);
   const head=groupHeads.get(g.id);
   head.hidden=items.every(tab=>tab.classList.contains('bm-access-denied'));
   head.setAttribute('aria-expanded',String(!!groupPrefs[g.id]));
   ordered.push(head,...items);
   if(g.id==='workspace')ordered.push(...subHeads.values());
   for(const tab of items){
    // 1C59d: a folded group (or Procurement / Shipping) keeps only the page in use — it no longer opens itself again
    const sub=subOf(tab.dataset.view),here=tab.classList.contains('active');
    const off=tab.classList.contains('bm-access-denied')||(!here&&(!groupPrefs[g.id]||(foldOn()&&sub&&!subPrefs[sub])));
    tab.classList.toggle('bm-group-hidden',!!off);
    tab.setAttribute('aria-hidden',String(!!off));
    tab.tabIndex=off?-1:0;
   }
  }
  const current=Array.from(nav.children);
  if(current.length!==ordered.length||ordered.some((element,i)=>current[i]!==element))nav.replaceChildren(...ordered);
  const usable=t=>t&&!t.hidden&&!t.classList.contains('bm-access-denied');
  const byView=new Map(tabs.map(t=>[t.dataset.view,t]));
  for(const [k,kids] of Object.entries(navTree)){
   const h=subHeads.get(k),all=kids.map(v=>byView.get(v)).filter(usable),shown=all.filter(t=>!t.classList.contains('bm-group-hidden'));
   h.hidden=!all.length||!groupPrefs.workspace||!foldOn();h.classList.toggle('bm-group-hidden',h.hidden);h.setAttribute('aria-expanded',String(!!subPrefs[k]));
   if(railOn()){h.setAttribute('aria-haspopup','menu');h.title=subNames[k]+' — '+subHints[k]}else{h.removeAttribute('aria-haspopup');h.title=subNames[k]+' · '+subHints[k]+' — click to fold or unfold'}
   h.dataset.count=String(all.length);
   h.classList.toggle('has-active',all.some(t=>t.classList.contains('active')));
   for(const v of kids){const t=byView.get(v);if(!t)continue;const child=foldOn()&&groupPrefs.workspace&&shown.includes(t);
    t.classList.toggle('bm-nav-child',child);t.classList.remove('bm-nav-parent');
    if(child){t.dataset.bmTree=t===shown[shown.length-1]?'last':'mid';t.dataset.bmParent=k}else{delete t.dataset.bmTree;delete t.dataset.bmParent}}
  }
 };
 let lastRevealedView='';
 const revealActiveGroup=()=>{
  const active=nav.querySelector(':scope > .viewtab.active[data-view]');
  const group=active?.dataset.bmGroup;
  if(!active||active.dataset.view===lastRevealedView)return;
  lastRevealedView=active.dataset.view;
  if(fly)closeFly();
 };
 const setSub=(k,on)=>{subPrefs[k]=!!on;try{localStorage.setItem(subKey,JSON.stringify(subPrefs))}catch(_){}syncGroups()};
 // 1C59d: the rail's group menu
 let fly=null,flyFor='';
 const flyItems=()=>fly?[...fly.querySelectorAll('button')]:[];
 const flyOutside=e=>{if(fly&&!fly.contains(e.target)&&!e.target.closest?.('.bm-nav-sub-head'))closeFly()};
 const flyKey=e=>{if(!fly)return;
  if(e.key==='Escape'){e.preventDefault();const k=flyFor;closeFly();subHeads.get(k)?.focus();return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'||e.key==='Home'||e.key==='End'){e.preventDefault();const a=flyItems(),i=a.indexOf(document.activeElement);
   const n=e.key==='Home'?0:e.key==='End'?a.length-1:(i+(e.key==='ArrowDown'?1:-1)+a.length)%a.length;a[n]?.focus()}
  if(e.key==='Tab'){closeFly()}};
 function closeFly(){if(!fly)return;const k=flyFor;fly.remove();fly=null;flyFor='';subHeads.get(k)?.classList.remove('fly-open');
  document.removeEventListener('pointerdown',flyOutside,true);document.removeEventListener('keydown',flyKey,true);removeEventListener('resize',closeFly)}
 function openFly(k){
  if(flyFor===k)return closeFly();closeFly();
  const h=subHeads.get(k);if(!h)return;
  const pages=navTree[k].map(v=>nav.querySelector(`:scope > .viewtab[data-view="${v}"]`)).filter(t=>t&&!t.hidden&&!t.classList.contains('bm-access-denied'));
  fly=document.createElement('div');fly.className='bm-nav-fly';fly.dataset.sub=k;fly.setAttribute('role','menu');fly.setAttribute('aria-label',subNames[k]);
  fly.style.setProperty('--nav',getComputedStyle(h).getPropertyValue('--nav')||'#2dd4bf');
  const head=document.createElement('div');head.className='bm-fly-head';head.innerHTML='<span class="bm-fly-ico">'+subSvg[k]+'</span><b></b>';head.querySelector('b').textContent=subNames[k];fly.append(head);
  for(const t of pages){
   const b=document.createElement('button');b.type='button';b.className='bm-fly-item'+(t.classList.contains('active')?' active':'');b.setAttribute('role','menuitem');b.dataset.view=t.dataset.view;
   b.style.setProperty('--nav',getComputedStyle(t).getPropertyValue('--nav')||'#2dd4bf');
   b.innerHTML='<span class="bm-fly-ico">'+(t.querySelector('.bm-nav-ico')?.innerHTML||'')+'</span><span class="bm-fly-name"></span>';
   b.querySelector('.bm-fly-name').textContent=t.querySelector('.bm-nav-text')?.textContent||t.dataset.view;
   const badge=t.querySelector('.bm-queue-badge');const n=badge&&!badge.hidden&&getComputedStyle(badge).display!=='none'?badge.textContent.trim():'';
   if(n&&n!=='0'){const s=document.createElement('span');s.className='bm-fly-badge';s.textContent=n;b.append(s)}
   b.addEventListener('click',()=>{closeFly();t.click()});fly.append(b)}
  const pin=document.createElement('button');pin.type='button';pin.className='bm-fly-pin';pin.setAttribute('role','menuitem');
  pin.textContent=subPrefs[k]?'Fold — show only this tile':'Show its pages in the rail';
  pin.addEventListener('click',()=>{const on=!subPrefs[k];closeFly();setSub(k,on)});fly.append(pin);
  document.body.append(fly);flyFor=k;h.classList.add('fly-open');
  const r=h.getBoundingClientRect();fly.style.left=Math.round(r.right+12)+'px';
  fly.style.top=Math.round(Math.max(8,Math.min(r.top-6,innerHeight-fly.offsetHeight-8)))+'px';
  document.addEventListener('pointerdown',flyOutside,true);document.addEventListener('keydown',flyKey,true);addEventListener('resize',closeFly);
  (fly.querySelector('.bm-fly-item.active')||fly.querySelector('.bm-fly-item'))?.focus({preventScroll:true});
 }
 syncGroups();
 revealActiveGroup();
 const setViewState=()=>{
  const landVisible=document.body.classList.contains('land-active');
  if(landVisible){
    nav.querySelectorAll('.viewtab[data-view]').forEach(b=>{const on=b.dataset.view==='land';b.classList.toggle('active',on);b.setAttribute('aria-selected',String(on))});
  }
  const active=nav.querySelector('.viewtab.active[data-view]');
  const name=active?.dataset.view||'journey';
  const labels={journey:'Journey',insights:'Insights',table:'Data Table',quotation:'Quotation',verification:'AI Verification',invoice:'Invoice Intelligence',manage:'Manage Fees',assistant:'Ask AI',master:'Master List',supplier:'Supplier Quotes',land:'Excel Import Center',packing:'Packing List',request:'Request · Trips',workorder:'Work Orders',delivery:'Deliveries'};
  if(pageIndicator){
    pageIndicator.textContent=labels[name]||name;
    pageIndicator.dataset.view=name;
  }
  const heading=mainHeading?.querySelector('h2');
  if(heading) heading.textContent=labels[name]||name;
  if(oldToolbar) oldToolbar.classList.toggle('bm-nonjourney',name!=='journey');
  if(mainHeading)mainHeading.classList.toggle('bm-heading-journey',name==='journey');
  if(journeyTools)journeyTools.hidden=name!=='journey';
  const filterBtn=journeyFilterToggle;
  if(filterBtn){filterBtn.hidden=name!=='journey';filterBtn.setAttribute('aria-hidden',String(name!=='journey'));const row=document.getElementById('bmFilterControlRow');if(row)row.hidden=name!=='journey';}
  workspace.classList.toggle('bm-is-journey',name==='journey');
  // Keep the Journey filter's open/closed state when switching pages.
  // Non-Journey pages are hidden via CSS, not by mutating this state.
  if(typeof syncJourneyFilterButton==='function') syncJourneyFilterButton();
 };
 setViewState();
 // Existing navigation has multiple legacy handlers. Observe the final active tab instead of changing those handlers.
 let scheduled=false;
 const observer=new MutationObserver(()=>{
   if(scheduled)return;scheduled=true;
   requestAnimationFrame(()=>{scheduled=false;decorate();syncGroups();setViewState();revealActiveGroup()});
 });
 observer.observe(nav,{subtree:true,childList:true,attributes:true,attributeFilter:['class']});
 let treeWas=treeOn()+'|'+foldOn();const treeCheck=()=>{const t=treeOn()+'|'+foldOn();if(t!==treeWas){treeWas=t;closeFly();syncGroups()}};
 nav.addEventListener('scroll',()=>closeFly(),{passive:true});
 addEventListener('resize',treeCheck);new MutationObserver(treeCheck).observe(document.body,{attributes:true,attributeFilter:['class']});
 nav.addEventListener('click',e=>{
  if(e.target.closest('.viewtab[data-view]')){
   requestAnimationFrame(()=>{setViewState();revealActiveGroup()});
   if(window.innerWidth<=820) setCollapsed(true);
  }
 });
 // V81: Never offer modules denied by the authoritative backend session.
 // This is navigation hygiene, not a replacement for server-side access checks.
 const permissionModules={request:'quotation',workorder:'quotation',delivery:'quotation',packing:'quotation',quotation:'quotation',verification:'verification',journey:'journey',supplier:'supplier',insights:'insights',table:'table',invoice:'invoice',land:'excel',manage:'manage',master:'master',assistant:'assistant'};
 let grantedViews=null;
 let lastUser=null;
 // V136A: a tab added after the permission check (e.g. Excel Import Center) is judged from the
 // same signed-in user instead of being silently blocked.
 function grantedFor(view){if(!lastUser)return false;const module=permissionModules[view]||view;return lastUser.role==='admin'||['view','edit'].includes((lastUser.permissions||{})[module]);}
 function isGranted(view){return grantedViews===null || grantedViews.has(view) || grantedFor(view)}
 function applyPermissions(user){
  lastUser=user||null;
  const isAdmin=user?.role==='admin';
  const permissions=user?.permissions||{};
  const tabs=Array.from(nav.querySelectorAll('.viewtab[data-view]'));
  grantedViews=new Set();
  for(const tab of tabs){
   const module=permissionModules[tab.dataset.view]||tab.dataset.view;
   const granted=isAdmin || ['view','edit'].includes(permissions[module]);
   tab.classList.toggle('bm-access-denied',!granted);
   tab.hidden=!granted;
   if(granted)grantedViews.add(tab.dataset.view);
  }
  document.body.classList.remove('bm-nav-permissions-pending');
  document.body.classList.toggle('bm-no-journey',!grantedViews.has('journey'));
  document.body.classList.add('bm-nav-access-ready');
  document.dispatchEvent(new Event('bm:v84:nav-ready'));
  syncGroups();
  const active=nav.querySelector('.viewtab.active[data-view]');
  if(!active||!isGranted(active.dataset.view)){
   const first=tabs.find(tab=>isGranted(tab.dataset.view));
   if(first){first.click();setViewState()}
   else {if(pageIndicator)pageIndicator.textContent='No modules assigned';}
  }
 }
 let lastPermissionCheck=0;
 let permissionCheckPromise=null;
 async function refreshPermissions(force=false){
  if(permissionCheckPromise)return permissionCheckPromise;
  if(!force && window.BM_CURRENT_USER && Date.now()-lastPermissionCheck<4000){
   applyPermissions(window.BM_CURRENT_USER);return;
  }
  permissionCheckPromise=(async()=>{try{
   let user;
   // First paint uses the bootstrap-auth result. No duplicate network request.
   if(!force && window.BM_AUTH_READY && !lastPermissionCheck){
    user=await window.BM_AUTH_READY;
   }else{
    const response=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'});
    if(response.status===401){location.assign('/login.html');return}
    if(!response.ok)throw Error('Permission response '+response.status);
    const payload=await response.json();
    user=payload.user;
   }
   if(!user||typeof user.permissions!=='object')throw Error('Invalid permission response');
   window.BM_CURRENT_USER=user;
   lastPermissionCheck=Date.now();
   applyPermissions(user);
  }catch(error){
   // Fail closed: no inaccessible modules become visible while identity is unknown.
   grantedViews=new Set();
   nav.querySelectorAll('.viewtab[data-view]').forEach(tab=>{tab.hidden=true;tab.classList.add('bm-access-denied')});
   document.body.classList.remove('bm-nav-permissions-pending');
   document.body.classList.add('bm-no-journey');
   syncGroups();
   if(pageIndicator)pageIndicator.textContent='Unable to verify access · Refresh';
   console.warn('Navigation permission check failed:',error);
  }finally{permissionCheckPromise=null;}})();
  return permissionCheckPromise;
 }
 // Block legacy navigation listeners before a denied tab can switch sections.
 document.addEventListener('click',event=>{
  const tab=event.target.closest?.('.viewtab[data-view]');
  if(tab&&!isGranted(tab.dataset.view)){
   event.preventDefault();event.stopImmediatePropagation();
  }
 },true);
 refreshPermissions();
 window.addEventListener('load',()=>{if(lastUser)applyPermissions(lastUser)},{once:true});
 window.addEventListener('focus',()=>refreshPermissions(true));
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshPermissions()});
 document.body.classList.add('bm-left-nav-ready');
})();
