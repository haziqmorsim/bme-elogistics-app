/* 1C97 — User Management → OneDrive storage: invoice PDFs and Excel workbooks in the company's OneDrive, through one Power Automate flow of autopro.
   "Save and test" saves a small PDF with the flow and reads it back; the address is kept only when both work.
   Copy: invoices and workbooks saved before go to OneDrive, nothing is removed. Remove old copies: each one only after the file in OneDrive was read
   back and is the same. Both run in short rounds, so the page can be closed at any time and continued later. */
(()=>{'use strict';
const $=id=>document.getElementById(id);let csrf='',S={},stop=false,running=false;
const n=v=>Number(v||0).toLocaleString('en-MY'),mb=v=>{v=Number(v||0)/1048576;return v>=1024?(v/1024).toFixed(1)+' GB':v>=10?Math.round(v)+' MB':v.toFixed(1)+' MB'};
const files=(v,w)=>`${n(v)} ${w}${Number(v)===1?'':'s'}`;
async function api(path,method='GET',body){const o={method,cache:'no-store',credentials:'same-origin',headers:{}};if(method!=='GET'){o.headers['X-BM-CSRF']=csrf;o.headers['Content-Type']='application/json';o.body=JSON.stringify(body||{})}
 const r=await fetch('/api/auth/'+path,o);const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||(r.status===504?'The server needed too long. Press the button again: it goes on where it stopped.':'Request failed'));return d}
function say(t,bad){const e=$('driveNotice');e.textContent=t;e.className='mail-notice'+(bad?' bad':'')}
function fill(d){S=d;const st=$('driveState');
 st.textContent=d.configured?`Connected. New invoices and Excel workbooks are saved in OneDrive → ${d.folder}. There now: ${files(d.files,'invoice')}, ${files(d.excel,'Excel file')} (${mb(d.bytes)}).`
  :'Not connected yet. Invoices are kept in the present storage. Make the flow (steps below), paste its HTTP URL and press “Save and test”.';
 st.className='mail-state '+(d.configured?'ok':'off');
 $('driveUrl').value='';$('driveUrl').disabled=!!d.fixed;$('driveUrl').placeholder=d.configured?`saved (${d.host}). Leave empty to keep it`:'https://….powerplatform.com/… or https://prod-….logic.azure.com/…';
 $('driveHelp').open=!d.configured;$('driveOld').hidden=!d.configured;
 const w=Number(d.waiting||0),o=Number(d.oldCopies||0);
 $('driveOldText').textContent=w?`${files(w,'file')} not copied to OneDrive yet (invoices and Excel).${o?` ${files(o,'invoice')} copied, with the old copy still there.`:''}`
  :o?`Everything is in OneDrive. ${files(o,'invoice')} still ${o===1?'has':'have'} an old copy.`:'Everything is in OneDrive. Nothing left to do.';
 $('driveMove').hidden=!w;$('driveClean').hidden=!!w||!o;
 if(d.configured&&d.lastError)say('Last problem: '+d.lastError,true)}
async function load(){fill(await api('storage-settings'))}
function busy(on,b){running=on;for(const id of ['driveSave','driveMove','driveClean'])$(id).disabled=on;$('driveStop').hidden=!on||b==='driveSave';if(b)$(b).setAttribute('aria-busy',String(on))}
async function rounds(button,path,words,done){if(running)return;stop=false;busy(true,button);let total=0,last=null;say(words(0,null));
 try{for(;;){const r=await api(path,'POST',{});last=r;const got=Number(r.copied||0)+Number(r.removed||0);total+=Number(r.copied||r.removed||0);
   if(r.failed&&r.failed.length&&!got)throw Error(`${words(total,r.left)} Stopped: ${r.failed[0]}`);
   if(!r.left||stop||!got)break;say(words(total,r.left))}
  await load();say(last.failed&&last.failed.length?`${done(total)} Not done: ${last.failed[0]}`:stop&&last.left?`Stopped. ${words(total,last.left)} Press the button to go on.`:done(total),!!(last.failed&&last.failed.length))}
 catch(e){await load().catch(()=>{});say(e.message,true)}finally{busy(false,button)}}
async function copy(b){const t=b.dataset.copy==='schema'?S.schema:$(b.dataset.copy).textContent.trim();
 try{await navigator.clipboard.writeText(t)}catch(_){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();try{document.execCommand('copy')}catch(e){}a.remove()}
 const w=b.textContent;b.textContent='Copied';setTimeout(()=>{b.textContent=w},1500)}
async function start(){if(!$('storagePanel'))return;
 try{const me=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(r=>r.json());csrf=me.csrf||''}catch(_){}
 $('storagePanel').addEventListener('click',e=>{const b=e.target.closest('[data-copy]');if(b)copy(b)});
 $('driveForm').addEventListener('submit',async e=>{e.preventDefault();if(running)return;busy(true,'driveSave');say('Saving a test PDF in OneDrive and reading it back…');
  try{const d=await api('storage-settings','POST',{flowUrl:$('driveUrl').value.trim()});fill(d);say(`It works: “${d.test}” was saved in ${d.folder} and read back. You can delete that file.`)}
  catch(err){say(err.message,true)}finally{busy(false,'driveSave')}});
 $('driveMove').addEventListener('click',()=>rounds('driveMove','storage-move',(t,l)=>l==null?'Copying… keep this page open.':`${files(t,'file')} copied, ${n(l)} left.`,t=>`${files(t,'file')} copied to OneDrive. The old copies are still there.`));
 $('driveClean').addEventListener('click',()=>{if(confirm('Remove the old copies of the invoices?\n\nEach one is removed only after the file in OneDrive was read back and is exactly the same. After that OneDrive holds the only copy: files must not be deleted from that folder.'))
  rounds('driveClean','storage-clean',(t,l)=>l==null?'Checking each file in OneDrive… keep this page open.':`${files(t,'invoice')} checked and removed from the old storage, ${n(l)} left.`,t=>`${files(t,'invoice')} checked; the old copies are removed.`)});
 $('driveStop').addEventListener('click',()=>{stop=true;say('Stopping after this round…')});
 try{await load()}catch(e){$('storagePanel').hidden=/Only an administrator/.test(e.message);say(e.message,true)}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
