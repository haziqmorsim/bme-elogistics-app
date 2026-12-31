/* BoilerMech 1D21 — the session ended while a page is open (12 hours after the sign-in, or the password was changed on
   another device). Every page of a signed-in user loads this. A request that is answered "Sign in required" waits while the
   person signs in again over the page, then goes out once more: nothing that was typed is lost. The page behind is
   covered, so nobody reads it meanwhile. Jobs, AI Verification and the Packing List sit in the workspace and use its window.
   Signed in again in another tab: the request takes the new session by itself. Another person signed in: the page is opened again.
   Every save also carries the number of the open page: when the connection drops after the server kept a record and before its answer came,
   pressing Save again goes on with that record (backend/once.py). And when the server is too busy to answer, the page says so in words. */
(function(){'use strict';
if(window.BMSession)return;
var native=window.fetch.bind(window),up=null;
try{if(window.parent!==window&&window.parent.BMSession)up=window.parent.BMSession}catch(e){}
// signing in and out never waits for a sign-in; "who am I" does, once a page of a signed-in user is open (the menu asks it each time the tab is looked at again)
var OPEN=/^\/api\/auth\/(login|logout|setup|status|register|registration-status|verify-email|resend-verification|forgot-password|reset-password|invitation-info|accept-invitation)$/;
/** a number of its own for a page or a form (also where the address is http and the browser has no randomUUID) */
function id(){var c=window.crypto;if(c&&c.randomUUID)return c.randomUUID();var b=c&&c.getRandomValues?c.getRandomValues(new Uint8Array(16)):Array.apply(null,Array(16)).map(function(){return Math.random()*256|0});b[6]=b[6]&15|64;b[8]=b[8]&63|128;
 return Array.prototype.map.call(b,function(x,i){return (i===4||i===6||i===8||i===10?'-':'')+(x+256).toString(16).slice(1)}).join('')}
var S=up||{csrf:'',user:null,left:false,again:again,fresh:fresh,missed:missed,id:id,tab:id()};
window.BMSession=S;

function pathOf(input){var raw=typeof input==='string'?input:(input&&(input.url||input.href))||'';
 try{var u=new URL(raw,location.href);return u.origin===location.origin?u.pathname:''}catch(e){return ''}}
/** the request with the number of this page and, once there is one, the token of the new session */
function fit(init){if(!init||!/^(post|put|patch|delete)$/i.test(init.method||''))return init;var o=Object.assign({},init),h=new Headers(o.headers||{});h.set('X-BM-Tab',S.tab);
 if(S.csrf&&h.has('X-BM-CSRF'))h.set('X-BM-CSRF',S.csrf);o.headers=h;return o}
/** the hosting answered instead of the server (it ran out of time, or is being started again): every page showed "HTTP 504" */
function words(r,init){var saving=!!init&&/^(post|put|patch|delete)$/i.test(init.method||'');
 return new Response(JSON.stringify({error:'The server did not answer in time.'+(saving?' Nothing on this page is lost: wait a moment, then try again.':' Wait a moment, then try again.')}),{status:r.status,headers:{'Content-Type':'application/json'}})}
/** 1D31: the line is down — Jobs and AI Verification said "Failed to fetch"; still a TypeError, for the pages that try again by themselves */
function down(e){if(!e||e.name!=='TypeError')throw e;var n=new TypeError('No connection to the server. Nothing on this page is lost: check the internet connection, then try again.');n.cause=e;throw n}
function me(){return native('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null})}

window.fetch=async function(input,init){
 var path=pathOf(input);
 if(path.indexOf('/api/')!==0)return native(input,init);
 var r=await native(input,fit(init)).catch(down);
 if(r.status>=500&&!/json/i.test(r.headers.get('content-type')||''))return words(r,init);
 if(path==='/api/auth/me'&&r.ok&&!S.user)r.clone().json().then(function(d){if(!S.user&&d&&d.user)S.user=d.user}).catch(function(){});
 if(path==='/api/auth/logout')S.left=true;
 if((r.status!==401&&r.status!==403)||OPEN.test(path)||!S.user||S.left||typeof input!=='string')return r;
 var j={};try{j=await r.clone().json()}catch(e){return r}
 var said=String(j&&j.error||''),ok=false;
 if(r.status===401&&/^Sign in required/.test(said))ok=await S.again();
 else if(r.status===403&&/^Session verification failed/.test(said))ok=await S.fresh();
 if(!ok)return r;
 if(S.csrf)window.BM_CSRF=S.csrf;
 return native(input,fit(init)).catch(down)};

/** signed in again in another tab: this page takes the token of the new session — when it is the same person */
var asked=null;
function fresh(){return asked||(asked=me().then(function(d){
  if(!d)return again();
  if(S.user&&d.user.id!==S.user.id){other(d.user);return new Promise(function(){})}   // the page is opened again: nothing more goes out
  took(d);return true}).catch(function(){return false}).finally(function(){asked=null}))}
function took(d){S.csrf=d.csrf;S.user=d.user;window.BM_CSRF=d.csrf;
 document.querySelectorAll('iframe').forEach(function(f){try{if(f.contentWindow.BM_CSRF)f.contentWindow.BM_CSRF=d.csrf}catch(e){}})}

/* 1D69: Jobs or AI Verification opened in a tab of its own asks who is signed in before this file is there: without a name
   the window never came, the page only said "Not saved: Sign in required" */
if(!up)setTimeout(function(){if(!S.user)me().then(function(d){if(d&&d.user&&!S.user)S.user=d.user}).catch(function(){})},1200);

/* ── the window ── */
var waiting=null,box=null;
function again(){return waiting||(waiting=new Promise(function(done){ask(done)}).finally(function(){waiting=null}))}
var CSS='dialog.bm-again{box-sizing:border-box;width:min(420px,calc(100vw - 32px));max-width:none;max-height:calc(100vh - 32px);overflow:auto;margin:auto;padding:26px;border:1px solid var(--c-line,#dfe3ea);border-radius:16px;background:var(--c-plate,#fff);color:var(--c-ink,#0f1a33);font:15px/1.5 Barlow,"Segoe UI",system-ui,sans-serif;text-align:left}'
 +'dialog.bm-again::backdrop{background:#eef1f5}html[data-theme="dark"] dialog.bm-again::backdrop{background:#141c2d}'
 +'dialog.bm-again h2{margin:0 0 8px;font-size:22px;line-height:1.25;font-weight:700;letter-spacing:0;color:inherit}dialog.bm-again p{margin:0 0 16px;font-size:14.5px;color:var(--c-ink2,#2e3a52)}'
 +'dialog.bm-again label{display:block;margin:0 0 12px;font-size:13.5px;font-weight:600;color:var(--c-ink2,#2e3a52)}'
 +'dialog.bm-again input{box-sizing:border-box;display:block;width:100%;height:44px;margin:5px 0 0;padding:0 12px;border:1px solid var(--c-line2,#cdd3de);border-radius:8px;background:var(--c-plate,#fff);color:var(--c-ink,#0f1a33);font:500 16px/1.2 Barlow,"Segoe UI",system-ui,sans-serif}dialog.bm-again input[readonly]{background:var(--c-plate3,#f0f2f6)!important;color:var(--c-ink3,#5a6478)!important}'
 +'dialog.bm-again input:focus-visible,dialog.bm-again button:focus-visible,dialog.bm-again a:focus-visible{outline:2px solid var(--c-cobalt,#1d4fb8);outline-offset:2px}'
 +'dialog.bm-again .say{margin:0 0 12px;padding:9px 12px;border-radius:8px;background:var(--c-badSoft,#fbe6e4);color:var(--c-bad,#b4322a);font-size:14px;font-weight:600}dialog.bm-again .say[hidden]{display:none}'
 +'dialog.bm-again button{box-sizing:border-box;width:100%;height:44px;margin:2px 0 0;padding:0 16px;border:0;border-radius:8px;background:var(--c-cobaltFill,#1d4fb8);color:#fff;font:600 15.5px/1 Barlow,"Segoe UI",system-ui,sans-serif;cursor:pointer}dialog.bm-again button[disabled]{opacity:.65;cursor:default}'
 +'dialog.bm-again .ways{display:grid;gap:6px;margin:16px 0 0;font-size:13.5px}dialog.bm-again .ways a{color:var(--c-cobalt,#1d4fb8);text-decoration:underline;text-underline-offset:2px}';
function style(){if(document.getElementById('bmAgainCss'))return;var s=document.createElement('style');s.id='bmAgainCss';s.textContent=CSS;document.head.appendChild(s)}
function leave(){var keep='';try{keep=/^#(open=|delivery|workorder)/.test(location.hash)?location.hash:''}catch(e){}location.replace('/login.html'+keep)}
function ask(done){
 if(!window.HTMLDialogElement||!HTMLDialogElement.prototype.showModal){leave();return}
 style();if(document.fullscreenElement&&document.exitFullscreen)try{document.exitFullscreen()}catch(e){}
 var mail=S.user&&(S.user.email||S.user.username)||'',back=document.activeElement;
 box=document.createElement('dialog');box.className='bm-again';box.setAttribute('aria-labelledby','bmAgainH');
 box.innerHTML='<form method="dialog" novalidate><h2 id="bmAgainH">Sign in to go on</h2><p>Your session has ended. What you typed on this page is still here.</p>'
  +'<label>E-mail<input name="mail" autocomplete="username" readonly></label><label>Password<input name="pw" type="password" autocomplete="current-password"></label>'
  +'<div class="say" role="alert" hidden></div><button type="submit">Sign in</button>'
  +'<div class="ways"><a href="/forgot-password.html" target="_blank" rel="noopener">Forgot password?</a><a href="/login.html" data-leave>Leave this page and sign in as someone else</a></div></form>';
 document.body.appendChild(box);
 var form=box.querySelector('form'),pw=form.elements.pw,btn=box.querySelector('button'),say=box.querySelector('.say'),busy=false;form.elements.mail.value=mail;
 function tell(t){say.textContent=t||'';say.hidden=!t}
 function shut(){document.removeEventListener('visibilitychange',look);window.removeEventListener('focus',look);if(box){var b=box;box=null;b.close();b.remove()}}
 function over(){shut();reopen();try{back&&back.focus&&back.focus({preventScroll:true})}catch(e){}done(true)}
 /* signed in again in another tab */
 function look(){if(busy||document.hidden||!box)return;me().then(function(d){if(!d||!box)return;if(S.user&&d.user.id!==S.user.id){shut();other(d.user);return}took(d);over()}).catch(function(){})}
 form.addEventListener('submit',function(e){e.preventDefault();if(busy)return;if(!pw.value){tell('Type your password');pw.focus();return}
  busy=true;btn.disabled=true;btn.textContent='Signing in…';tell('');
  native('/api/auth/login',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:mail,password:pw.value})})
   .then(function(r){return r.json().catch(function(){return {}}).then(function(j){if(!r.ok)throw Error(r.status===401?'That password is not right':j.error||'Could not sign in');return me()})})
   .then(function(d){if(!d)throw Error('Could not sign in. Try again.');took(d);over()})
   .catch(function(x){busy=false;btn.disabled=false;btn.textContent='Sign in';tell(x&&x.name==='TypeError'?'No connection to the server. Check the internet connection, then try again.':x.message);pw.select();pw.focus()})});
 box.addEventListener('cancel',function(e){e.preventDefault()});
 box.addEventListener('close',function(){if(box&&!box.open)try{box.showModal()}catch(e){}});
 box.querySelector('[data-leave]').addEventListener('click',function(e){e.preventDefault();window.onbeforeunload=null;leave()});
 document.addEventListener('visibilitychange',look);window.addEventListener('focus',look);
 box.showModal();pw.focus()}
/** someone else signed in in this browser: what is typed here is not sent under their name */
function other(user){if(!window.HTMLDialogElement||box){location.reload();return}
 style();box=document.createElement('dialog');box.className='bm-again';box.setAttribute('aria-labelledby','bmAgainH');
 box.innerHTML='<h2 id="bmAgainH">Another account is signed in</h2><p></p><button type="button">Open the page again</button>';
 box.querySelector('p').textContent=(user.displayName||user.email||'Someone else')+' signed in in this browser after you. This page still belongs to '+(S.user&&(S.user.displayName||S.user.email)||'the account before')+', so nothing more is saved from it.';
 box.addEventListener('cancel',function(e){e.preventDefault()});box.querySelector('button').addEventListener('click',function(){location.reload()});
 document.body.appendChild(box);box.showModal()}

/* ── a page or a file asked for while the session had ended: once signed in again it is opened once more ── */
var looked=0,lost=[];
function missed(){if(!S.user||S.left||waiting||Date.now()-looked<3000)return;looked=Date.now();me().then(function(d){if(!d)again()}).catch(function(){})}
function reopen(){
 lost.splice(0).forEach(function(l){if(l.isConnected)l.replaceWith(l.cloneNode())});
 document.querySelectorAll('iframe').forEach(function(f){try{if(/^\/login\.html/.test(f.contentWindow.location.pathname)){var s=f.getAttribute('src');f.src='about:blank';setTimeout(function(){f.src=s},30)}}catch(e){}});
 // a page of the menu whose own files had not come (its text says so) is opened again
 var tab=document.querySelector('.viewtab.active[data-view]');
 if(tab&&Array.prototype.some.call(document.querySelectorAll('#qrApp>p,#lqApp>p,#pqApp>p,#woApp>p,#dlApp>p,#pkApp>p'),function(p){return p.getClientRects().length&&/could not load/.test(p.textContent)}))tab.click()}
window.addEventListener('error',function(e){var t=e.target;if(!t||t===window||(t.tagName!=='SCRIPT'&&t.tagName!=='LINK')||!pathOf(t.src||t.href))return;
 if(t.tagName==='LINK'&&/stylesheet/.test(t.rel))lost.push(t);S.missed()},true);
if(!up)document.addEventListener('load',function(e){var f=e.target;if(!f||f.tagName!=='IFRAME')return;try{if(/^\/login\.html/.test(f.contentWindow.location.pathname))missed()}catch(x){}},true);
})();
