/* V56: apply API permission checks server-side; UI merely reflects them. */
(()=>{'use strict';
if(location.protocol==='file:'){location.replace('http://127.0.0.1:18765/login.html');return;}
const nativeFetch=window.fetch.bind(window);
// 1C91: a link to one thing (an e-mail's #open=…, a work order, the delivery log) is kept through the sign-in — the
// same links login.html takes on; also when the session ended while the page was open
const keepLink=()=>/^#open=((verification|quotation|quote):[a-f0-9-]{36}(&(fee|sup)=[A-Za-z0-9_-]{1,64}){0,2}|view:[a-z]+)$|^#(delivery|workorder)(\/[a-f0-9-]{36})?$|^#workorder-from=[a-f0-9-]{36}$/i.test(location.hash)?location.hash:'';
const ready=nativeFetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(async r=>{
 if(!r.ok){location.replace('/login.html'+keepLink());throw Error('Not authenticated');}
 const data=await r.json();window.BM_CURRENT_USER=data.user;window.BM_CAN_MANAGE_USERS=data.canManageUsers;window.BM_CSRF=data.csrf;window.BMCanEditFees=()=>{const manage=data.user.role==='admin'||data.user.permissions?.manage==='edit';const journey=data.user.role==='admin'||data.user.permissions?.journey==='edit';const onJourney=document.querySelector('.viewtab[data-view=journey].active')&&!document.querySelector('.viewtab[data-view=manage].active');return Boolean(manage&&(!onJourney||journey));};window.BMRefreshFeePermission=()=>document.documentElement.classList.toggle('bm-fee-read-only',!window.BMCanEditFees());window.BMRefreshFeePermission();document.addEventListener('click',()=>requestAnimationFrame(window.BMRefreshFeePermission),true);document.addEventListener('DOMContentLoaded',()=>{const tabs=document.querySelectorAll('.viewtab[data-view]');const observer=new MutationObserver(window.BMRefreshFeePermission);tabs.forEach(tab=>observer.observe(tab,{attributes:true,attributeFilter:['class']}));window.BMRefreshFeePermission();},{once:true});return data.user;
}).catch(e=>{if(!location.pathname.endsWith('/login.html'))location.replace('/login.html'+keepLink());throw e});
window.BM_AUTH_READY=ready;
window.fetch=async function(input,options={}){
 const method=String(options.method||((input&&input.method)||'GET')).toUpperCase();
 const raw=typeof input==='string'?input:(input&&input.url)||'';
 const url=new URL(raw,location.href);
 if(url.origin===location.origin&&method!=='GET'&&method!=='HEAD'&&url.pathname.startsWith('/api/')&&!url.pathname.startsWith('/api/auth/')){
  try{await ready}catch(e){throw e}
  const headers=new Headers(options.headers||((typeof input!=='string'&&input.headers)||{}));
  headers.set('X-BM-CSRF',window.BM_CSRF);
  options={...options,headers,credentials:'same-origin'};
 }
 let response;
 try{response=await nativeFetch(input,options)}
 catch(e){
  // 1C92: the connection dropped (Wi-Fi, mobile data, the server restarting) — plain words instead of "Failed to fetch";
  // still a TypeError for the pages that keep a change and send it again when the line is back
  if(e&&e.name==='TypeError'&&url.origin===location.origin&&url.pathname.startsWith('/api/')){const n=new TypeError('No connection to the server — check the internet connection, then try again.');n.cause=e;throw n}
  throw e}
 if(response.status===401&&url.pathname.startsWith('/api/')&&!url.pathname.startsWith('/api/auth/'))location.replace('/login.html'+keepLink());
 return response;
};
document.addEventListener('click',event=>{
 const btn=event.target.closest('[data-mg-edit],[data-mg-archive],[data-mg-restore],#mgNew,#taxSave,#taxDelete');
 if(btn&&window.BMCanEditFees&&!window.BMCanEditFees()){
  event.preventDefault();event.stopImmediatePropagation();
  const msg=document.getElementById('mgSaveState');if(msg)msg.textContent='View only · changes are not permitted';
 }
},true);
const access=(user,module,level='view')=>user.role==='admin'||({'none':0,'view':1,'edit':2}[user.permissions?.[module]||'none']>=({'view':1,'edit':2}[level]));
ready.then(user=>{
 const tabs={packing:'packing',quotation:'quotation',journey:'journey',insights:'insights',table:'table',invoice:'invoice',manage:'manage',master:'master',assistant:'assistant',land:'excel',supplier:'supplier'};
 function apply(){
  for(const el of document.querySelectorAll('.viewtab[data-view]')){
   const key=tabs[el.dataset.view];if(!key)continue;
   if(!access(user,key)) {el.hidden=true;el.style.display='none';el.disabled=true;} 
  }
  const active=document.querySelector('.viewtab.active[data-view]');
  // 1C92: only the pages listed above are judged here — a page outside the list (Work Orders, Deliveries, Lorry Quotes,
  // Requests, AI Verification) is the side menu's to check: opened by a link before this ran, it was closed again (Journey)
  if(active&&tabs[active.dataset.view]&&!access(user,tabs[active.dataset.view])){
   const first=Array.from(document.querySelectorAll('.viewtab[data-view]')).find(e=>!e.hidden&&!e.disabled);
   first?.click();
  }
  if(!access(user,'manage','edit')){
   // UI writes are gated on the server even where an old button is still visible.
   for(const el of document.querySelectorAll('#mgNew,#mgAdd,#mgSave,#mgDelete,#taxSave,#taxDelete,#mgForm button[type=submit]')){el.disabled=true;el.title='View-only account';}
   // 1D21: a page that may only be read offers no "+ Add Segment": its form could be filled in and never saved
   for(const el of document.querySelectorAll('#taxAddStageBtn,#taxAddServiceBtn,#taxEditStageBtn,#taxEditServiceBtn'))el.hidden=true;
  }
  const old=document.getElementById('bm-account-controls');if(old)old.remove();
  const nav=document.createElement('div');
  nav.id='bm-account-controls';
  nav.setAttribute('role','group');
  nav.setAttribute('aria-label','Account');
  const icon=path=>`<svg class="bm-account-icon" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
  nav.innerHTML=`<div class="bm-account-user">
    <span class="bm-account-avatar" aria-hidden="true"></span>
    <div class="bm-account-identity"><strong class="bm-account-name"></strong><span class="bm-account-role"></span></div>
   </div>
   <a href="/profile.html" id="bm-profile-link" aria-label="My Profile">${icon('<circle cx="12" cy="8" r="3.2"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/>')}<span class="bm-account-label">My Profile</span></a>
   <a href="/admin.html" id="bm-admin-link" aria-label="User Management">${icon('<circle cx="9" cy="8" r="3"/><path d="M3 20v-1a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v1m0-15a3 3 0 0 1 0 6m3 3a5 5 0 0 1 3 5v1"/>')}<span class="bm-account-label">User Management</span></a>
   <button id="bm-logout" type="button" aria-label="Log out">${icon('<path d="M11 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5m4-4 4-4-4-4m-6 4h10"/>')}<span class="bm-account-label">Log out</span></button>`;
  const roleNames={admin:'Administrator',coo:'COO',manager:'Manager',user:'User'};
  const displayName=user.displayName?.trim()||user.username;
  nav.dataset.role=user.role;
  const name=nav.querySelector('.bm-account-name');
  name.textContent=displayName;
  name.title=displayName;
  nav.querySelector('.bm-account-role').textContent=roleNames[user.role]||user.role;
  nav.querySelector('.bm-account-avatar').textContent=displayName.split(/\s+/).slice(0,2)
    .map(part=>Array.from(part)[0]).join('').toUpperCase();
  if(!window.BM_CAN_MANAGE_USERS)nav.querySelector('#bm-admin-link').remove();
  (document.querySelector('#bmSideMenu')||document.querySelector('.topbar')||document.body).appendChild(nav);
  nav.querySelector('#bm-logout').addEventListener('click',async()=>{await nativeFetch('/api/auth/logout',{method:'POST',credentials:'same-origin',headers:{'X-BM-CSRF':window.BM_CSRF}});location.replace('/login.html')});
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>setTimeout(apply,0));else setTimeout(apply,0);
}).catch(()=>{});
})();
