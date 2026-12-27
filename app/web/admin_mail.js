/* 1C23 — User Management → E-mail notifications: Power Automate only.
   Every BoilerMech e-mail (approvals, AI verification, invitations, registration decisions, sign-up and password codes)
   is written by BoilerMech and handed to one Power Automate flow of the sender mailbox, which sends it with Outlook.
   "Save and send a test" saves and sends a test at once, so a mistake shows straight away with its reason.
   The flow address holds its own key: never shown again (empty = keep the saved one). */
(()=>{'use strict';
const $=id=>document.getElementById(id);let csrf='',T=null,FLOW_SCHEMA='';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,method='GET',body){const o={method,cache:'no-store',credentials:'same-origin',headers:{}};if(method!=='GET'){o.headers['X-BM-CSRF']=csrf;o.headers['Content-Type']='application/json';o.body=JSON.stringify(body||{})}
 const r=await fetch('/api/auth/'+path,o);const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'Request failed');return d}
function say(t,bad,id='mailNotice'){const n=$(id);if(!n)return;n.textContent=t;n.className='mail-notice'+(bad?' bad':'')}
function fill(s){const set=(id,v)=>{const e=$(id);if(e)e.value=v||''};
 const flow=s.mode==='flow'&&s.configured;
 set('mailFrom',s.mode==='flow'&&s.from?s.from:'autopro@boilermech.com');set('mailName',s.senderName);set('mailLink',s.link);
 set('mailFlow','');$('mailFlow').placeholder=s.hasFlow?`saved (${s.flowHost}) — leave empty to keep it`:'https://….powerplatform.com/… or https://prod-….logic.azure.com/…';
 FLOW_SCHEMA=s.flowSchema||FLOW_SCHEMA;
 const help=$('mailFlowHelp');if(help&&!s.hasFlow)help.open=true;
 const st=$('mailState');
 st.textContent=flow?`E-mail is set up — every e-mail goes out through the Power Automate flow, from ${s.from}.`
  :'Not set up yet — approval steps show only under “Approvals” in the system. Make the flow (steps below), paste its HTTP URL and press “Save and send a test”.';
 st.className='mail-state '+(flow?'ok':'off')}
function form(){return {mode:'flow',from:$('mailFrom').value.trim(),senderName:$('mailName').value,link:$('mailLink').value,flowUrl:$('mailFlow').value.trim()}}
async function save(){fill(await api('mail-settings','POST',form()))}
async function test(){const to=$('mailTestTo').value.trim();if(!to)throw Error('Enter the address to send the test to.');const d=await api('mail-test','POST',{to});return d.sent}
function busy(b,on){if(b){b.disabled=on;b.setAttribute('aria-busy',String(on))}}
async function copySchema(){try{await navigator.clipboard.writeText(FLOW_SCHEMA);say('Schema copied — paste it into “Request Body JSON Schema”.')}
 catch(_){const t=document.createElement('textarea');t.value=FLOW_SCHEMA;document.body.appendChild(t);t.select();try{document.execCommand('copy');say('Schema copied — paste it into “Request Body JSON Schema”.')}catch(e){say(FLOW_SCHEMA)}t.remove()}}
async function start(){if(!$('mailPanel'))return;
 try{const me=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(r=>r.json());csrf=me.csrf||'';$('mailTestTo').value=(me.user&&me.user.email)||''}catch(_){}
 try{fill(await api('mail-settings'))}catch(e){say(e.message,true)}
 $('mailFlowSchema')?.addEventListener('click',copySchema);
 $('mailForm').addEventListener('submit',async e=>{e.preventDefault();const b=$('mailSaveTest');busy(b,true);say('Saving…');
  let saved=false;
  try{await save();saved=true;say('Saved. Sending a test e-mail…');const to=await test();say('Test e-mail sent to '+to+'. Check the inbox (and the spam folder). From now on every approval step is e-mailed.')}
  catch(err){say(err.message,true);if(saved){const st=$('mailState');st.textContent='Saved, but the test e-mail could not be sent — the reason and what to do are below. Approval steps still show under “Approvals”.';st.className='mail-state off'}}
  finally{busy(b,false)}});
 $('mailSamples')?.addEventListener('click',async()=>{const b=$('mailSamples');const to=$('mailTestTo').value.trim();if(!to){say('Enter the address to send the samples to.',true);return}busy(b,true);say('Sending one of each e-mail to '+to+'…');
  try{const r=await api('mail-samples','POST',{to});say(r.results.map(x=>(x.status==='sent'?'✓ ':'✕ ')+x.mail+(x.error?' — '+x.error:'')).join('  ·  ')+'. Look in the inbox of '+r.to+' (also Junk / Other): every one that is missing was held back by the mail filter.');try{mailLog()}catch(_){}}
  catch(err){say(err.message,true)}finally{busy(b,false)}});
 $('mailSave').addEventListener('click',async()=>{const b=$('mailSave');busy(b,true);say('Saving…');try{await save();say('Saved.')}catch(err){say(err.message,true)}finally{busy(b,false)}});
 templates()}
// previews of the designed e-mails
function open(html){const w=window.open('','_blank');if(w){w.document.open();w.document.write(html);w.document.close()}else say('Allow pop-ups for this page to see the preview.',true)}
async function templates(){
 try{T=await api('mail-templates')}catch(e){return}
 document.addEventListener('click',e=>{const b=e.target.closest('[data-preview]');if(!b||!T)return;
  (T.previews||{})[b.dataset.preview]?open(T.previews[b.dataset.preview]):say('Preview not available.',true)})}
// V1C·20: what was sent — so "did the e-mail go out?" is answered here
async function mailLog(){const box=$('mailLog');if(!box)return;
 try{const d=await api('mail-log');const L=d.log||[];
  box.innerHTML=L.length?`<table class="mail-logtable"><thead><tr><th>When</th><th>To</th><th>What</th><th>Result</th></tr></thead><tbody>${L.map(x=>`<tr><td>${esc(new Date(x.at).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}))}</td><td>${esc(x.to)}</td><td><b>${esc(x.kind)}</b><br><small>${esc(x.subject)}</small></td><td><span class="mail-st ${x.status==='sent'?'ok':'bad'}">${x.status==='sent'?'Sent':'Failed'}</span>${x.detail?`<br><small>${esc(x.detail)}</small>`:''}</td></tr>`).join('')}</tbody></table><p class="mail-notice">“Sent” means the mail server accepted the e-mail. If the person still has nothing, it is in their Junk folder or held by the company's mail filter (Microsoft 365 quarantine) — IT can allow the sender address once.</p>`
   :'<p class="mail-notice">No e-mail sent yet.</p>'}catch(e){box.textContent=e.message}}
document.addEventListener('click',e=>{if(e.target.closest('#mailLogRefresh'))mailLog()});
document.addEventListener('toggle',e=>{if(e.target&&e.target.id==='mailLogBox'&&e.target.open)mailLog()},true);
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
