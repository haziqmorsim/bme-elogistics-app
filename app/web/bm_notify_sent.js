/* BoilerMech V1C·16 — after an approval step: say who was told (and how), inside AI Verification and Quotation.
   When e-mail is not set up, offer a ready e-mail to the same people (it opens the user's own mail program).
   Used by invoice_verification.js and quotation_workbench.js through window.BMNotifySent(notified). */
(()=>{'use strict';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const HOW={sent:'e-mailed',queued:'e-mail on its way',off:'sees it under Approvals',failed:'e-mail failed — sees it under Approvals',['no e-mail']:'no e-mail address — sees it under Approvals'};
const ROLE={manager:'Manager',coo:'COO',user:'User',admin:'Admin'};
function text(n){if(!n||!Array.isArray(n.recipients))return '';if(!n.recipients.length)return 'Nobody else needs to act on this step.';
 return 'Told: '+n.recipients.map(r=>`${r.name} (${ROLE[r.role]||r.role}, ${HOW[r.emailStatus]||'sees it under Approvals'})`).join(', ')+'.'}
function show(n){
 try{if(window.parent!==window)window.parent.postMessage({type:'BM_NOTIFY_REFRESH'},location.origin)}catch(_){}
 if(!n||!Array.isArray(n.recipients)||!n.recipients.length)return;
 // inside the hub the page is a tall frame: show the card on the hub itself, where the user is looking
 try{if(window.parent!==window&&window.parent.BMNotifySent&&window.parent.BMNotifySent!==show){window.parent.BMNotifySent(n);return}}catch(_){}
 let box=document.getElementById('bmnSentBox');if(box)box.remove();
 const dark=document.documentElement.dataset.theme==='dark'||document.documentElement.classList.contains('dark')||(()=>{try{return parent.document.documentElement.dataset.theme==='dark'}catch(_){return false}})();
 box=document.createElement('div');box.id='bmnSentBox';box.setAttribute('role','status');
 // 1C90: at the top right, under the header beside Approvals — at the bottom it lay over the page's own message (both in
 // the bottom right corner), the owl and, on a phone, the tab bar. The app's font and its cobalt links.
 const phone=(()=>{try{return matchMedia('(max-width:760px)').matches}catch(_){return false}})();
 box.style.cssText=`position:fixed;right:${phone?12:18}px;top:${phone?'calc(66px + env(safe-area-inset-top,0px))':'78px'};z-index:2147483001;max-width:min(440px,calc(100vw - ${phone?24:36}px));padding:14px 34px 13px 16px;border-radius:14px;font:13px/1.5 Barlow,system-ui,-apple-system,"Segoe UI",sans-serif;box-shadow:0 18px 50px rgba(8,25,55,.3);`+
  (dark?'background:#10284c;color:#dbeaff;border:1px solid #2f5a8f':'background:#ffffff;color:#0e2743;border:1px solid #b8d4f2');
 const link=dark?'#9bb8ff':'#1d4fb8';
 box.innerHTML=`<button type="button" aria-label="Close" style="all:unset;cursor:pointer;box-sizing:border-box!important;width:28px!important;height:28px!important;min-height:0!important;padding:0!important;border:0!important;background:none!important;box-shadow:none!important;text-align:center!important;position:absolute;top:5px;right:5px;font-size:17px;line-height:28px;opacity:.7">×</button>
  <b style="display:block;margin-bottom:4px">Notification sent</b>${n.recipients.map(r=>`<div>• <b>${esc(r.name)}</b> · ${esc(ROLE[r.role]||r.role)} — ${esc(HOW[r.emailStatus]||'sees it under Approvals')}</div>`).join('')}
  ${n.mailto?`<div style="margin-top:8px">E-mail is not set up on the server yet. <a href="${esc(n.mailto)}" style="color:${link};font-weight:700">Send them an e-mail now</a> (opens your mail program, already filled in).</div>`:''}`;
 box.querySelector('button').onclick=()=>box.remove();
 document.body.appendChild(box);clearTimeout(show.t);show.t=setTimeout(()=>box.remove(),n.mailto?30000:12000)}
window.BMNotifySent=show;window.BMNotifySent.text=text;
})();
