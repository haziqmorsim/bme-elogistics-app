/* 1D21 · The Back button of the browser (and of a phone) inside the workspace.
   Every page of the side menu is part of one web page, so Back left the whole system, whatever had been opened before. Now each
   page that is opened is one step: Back first closes what stands open on the page (a window, or an opened job, work order,
   delivery or invoice check, with that page's own question about unsaved changes) and then shows the page that was open before.
   Quote Data keeps its own steps inside its pages (quote_data_ui.js). Nothing is loaded or saved here; when something in this
   file fails, Back works the way the browser does it.
   Step 0 is the page the workspace started on. It gets a twin (step 1) at the first click: Back from the twin closes what is
   open there, or leaves the system as before. */
(()=>{'use strict';
const H=window.history;if(!H||!H.pushState||!window.MutationObserver)return;
const active=()=>{const b=document.querySelector('.viewtab.active[data-view]');return b?b.dataset.view:''};
let at=null,        // the page shown now and its entry in the browser's history: {view, n, state, url}
 moving=false,      // the browser went back or forward and the page is being shown
 stay=false,        // it went back, but only to close something: the page stays
 touched=false;     // something was clicked or typed since the workspace was loaded; before that it opens its page by itself
const ours=()=>{const s=H.state;return {...(s&&typeof s==='object'?s:{}),bmv:at.view,bmn:at.n}};
function write(){try{H.replaceState(ours(),'',location.href);at.state=H.state;at.url=location.href}catch(_){}}
/* the pages write their own address (#delivery/…) and forget the rest of the entry */
function keep(){if(!at||moving||active()!==at.view)return;const s=H.state;if(!s||s.bmv!==at.view||s.bmn!==at.n)write();else{at.state=s;at.url=location.href}}
function used(){if(moving)return;touched=true;keep();if(at&&!at.n&&active()===at.view)try{at.n=1;H.pushState(ours(),'',location.href);keep()}catch(_){}
 setTimeout(keep,0)}
const watch=w=>{for(const t of ['click','keydown'])w.addEventListener(t,used,true)};
watch(window);
// the Jobs and AI Verification pages stand in a frame of their own
window.addEventListener('load',e=>{const f=e.target;try{if(f&&f.tagName==='IFRAME'&&f.contentWindow&&f.contentDocument)watch(f.contentWindow)}catch(_){}},true);

function changed(){const v=active();if(!v)return;
 if(!at){at={view:v,n:Number(H.state&&H.state.bmn)||0};write();return}
 if(v===at.view)return;
 if(moving||!touched){at={view:v,n:at.n};write();return}
 // the new page wrote its address into the entry of the page that was left: that one gets its own back, the new page a new one
 const url=location.href,state=H.state;
 try{H.replaceState(at.state,'',at.url);H.pushState(state,'',url)}catch(_){}
 at={view:v,n:at.n+1};write();
}

const shown=e=>{try{if(!e||!e.getClientRects().length)return false;const w=e.ownerDocument.defaultView,c=w.getComputedStyle(e),b=e.getBoundingClientRect();
 return c.visibility!=='hidden'&&Number(c.opacity)>.05&&b.width>0&&b.height>0&&b.right>0&&b.left<w.innerWidth}catch(_){return false}};
const WINDOW='[aria-modal="true"],dialog[open],#bmDetailSide,#bmNotifyPanel',
 BACK='#backLibrary,[data-vx-go="overview"],#workOrderView [data-act="back"],#deliveryView [data-act="back"],#mlBack';
/** what stands open on the page shown now, as the function that closes it (null: nothing) */
function open(){const docs=[document];
 for(const f of document.querySelectorAll('#quotationFrame,#verificationFrame'))if(shown(f))try{if(f.contentDocument)docs.unshift(f.contentDocument)}catch(_){}
 for(const d of docs){const w=[...d.querySelectorAll(WINDOW+(innerWidth<760?',#bmbPanel':''))].filter(shown).pop();
  if(w)return()=>{const on=w.contains(d.activeElement)?d.activeElement:w;on.dispatchEvent(new d.defaultView.KeyboardEvent('keydown',{key:'Escape',code:'Escape',keyCode:27,bubbles:true,cancelable:true}))}}
 for(const d of docs){const b=[...d.querySelectorAll(BACK)].find(b=>shown(b)&&!b.disabled);if(b)return()=>b.click()}
 return null}

window.addEventListener('popstate',e=>{if(!at)return;const s=e.state||{},view=s.bmv,n=Number(s.bmn)||0;
 if(!view||(view===at.view&&n===at.n))return;        // not a step of ours, or one inside the same page
 if(n<at.n){const shut=open();
  if(shut){e.stopImmediatePropagation();stay=true;setTimeout(()=>{stay=false},0);
   try{H.pushState(at.state,'',at.url)}catch(_){}
   setTimeout(shut,0);return}
  if(!n&&view===at.view){at.n=0;at.state=H.state;at.url=location.href;H.back();return}}      // the twin of the first page: on to what was before the system
 const b=[...document.querySelectorAll('.viewtab[data-view]')].find(b=>b.dataset.view===view&&!b.hidden&&!b.disabled);if(!b)return;
 moving=true;const url=location.href;
 if(view!==active())b.click();
 at={view:active()||view,n};
 try{H.replaceState(s,'',url)}catch(_){}
 at.state=H.state;at.url=url;
 setTimeout(()=>{moving=false;keep()},60);
});
// the address of the step that was not taken is not opened either
window.addEventListener('hashchange',e=>{if(stay)e.stopImmediatePropagation()},true);

/** F5 stays on the page that was open (most pages went back to Journey): it is opened as soon as this account's pages are known */
function again(view,first,n=0){const b=document.querySelector('.viewtab[data-view="'+view+'"]');if(!b||active()!==first||first===view)return;
 if(b.hidden||b.disabled||b.classList.contains('bm-access-denied')||document.body.classList.contains('bm-nav-permissions-pending')){if(n<100)setTimeout(()=>again(view,first,n+1),200);return}
 moving=true;b.click();setTimeout(()=>{moving=false;keep()},60)}
function start(){const nav=document.querySelector('.viewtabs');if(!nav)return;const was=H.state&&H.state.bmv;
 new MutationObserver(changed).observe(nav,{subtree:true,attributes:true,attributeFilter:['class']});changed();
 if(typeof was==='string'&&/^[a-z]+$/.test(was)&&!/^#(request|lorry|packing|delivery|workorder)\b/.test(location.hash))again(was,active())}   // those pages open themselves by their address
document.readyState==='loading'?document.addEventListener('DOMContentLoaded',start):start();
window.BMBack={at:()=>at&&{view:at.view,n:at.n},open:()=>!!open()};
})();
