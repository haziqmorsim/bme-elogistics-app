/* 1C43 · When a script error happens while someone uses BoilerMech, it is sent to the server (at most 5 per page,
   each different error once) so administrators see it under Users → Problems seen in browsers and it can be fixed.
   Only the error, the page and the place in the code are sent — nothing the person typed. Errors of browser
   extensions and of other sites are ignored. Never shows anything to the person. */
(()=>{'use strict';
if(window.__bmErrorReport)return;window.__bmErrorReport=true;
const me=document.currentScript&&document.currentScript.src||'';
const build=(/[?&]v=([\w.-]+)/.exec(me)||[])[1]||'';
const seen=new Set();let sent=0;
const IGNORE=/ResizeObserver loop|^Script error\.?$|Non-Error promise rejection captured|AbortError|The user aborted|NetworkError when attempting|Failed to fetch|Load failed|cancelled|The operation was aborted/i;
function own(src){if(!src)return true;try{const u=new URL(src,location.href);return u.origin===location.origin}catch(_){return false}}
function send(r){
  if(sent>=5)return;const key=r.message+'|'+r.source+'|'+r.line;if(seen.has(key))return;seen.add(key);sent++;
  const body=JSON.stringify({...r,page:location.pathname+(location.hash||'').slice(0,40),view:(document.body&&document.body.dataset.bmView)||'',build,agent:navigator.userAgent.slice(0,160)});
  try{fetch('/api/client-errors',{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json'},body}).catch(()=>{})}catch(_){}
}
addEventListener('error',e=>{
  if(!e||e.target&&e.target!==window&&e.target.tagName)return;   // a missing picture or script file, not a script error
  const msg=String(e.message||'').slice(0,400);if(!msg||IGNORE.test(msg))return;
  if(!own(e.filename))return;
  send({message:msg,source:e.filename||'',line:e.lineno||0,col:e.colno||0,stack:String(e.error&&e.error.stack||'').slice(0,1500)});
},true);
addEventListener('unhandledrejection',e=>{
  const r=e&&e.reason;const msg=String(r&&r.message||r||'').slice(0,400);if(!msg||IGNORE.test(msg))return;
  const stack=String(r&&r.stack||'');const m=/(https?:\/\/[^\s)]+):(\d+):(\d+)/.exec(stack);
  if(m&&!own(m[1]))return;
  send({message:'Unhandled: '+msg,source:m?m[1]:'',line:m?+m[2]:0,col:m?+m[3]:0,stack:stack.slice(0,1500)});
});
})();
