/* A new person sets a password from the e-mailed link (VM-REQUIREMENTS.md, section 7.4). */
(function(){
'use strict';
var $=function(id){return document.getElementById(id)},base=window.BMVM.base;
var token=(new URLSearchParams(location.hash.slice(1)).get('token')||'').trim();
try{history.replaceState(null,'',location.pathname)}catch(e){}
function say(t){$('message').className='msg';$('message').textContent=t}
var form=$('activateForm');
if(!token){form.hidden=true;$('intro').textContent='';say('This page needs the link from your invitation e-mail.');return}
form.onsubmit=async function(e){e.preventDefault();$('message').textContent='';
 var a=$('password').value,b=$('confirmPassword').value,btn=form.querySelector('button[type=submit]');
 if(a.length<12){say('Use at least 12 characters, and not a common password.');return}
 if(a!==b){say('The two passwords are not the same.');return}
 BMAuth.busy(btn,true,'Saving…');
 var r='UNAVAILABLE';
 try{var res=await fetch(base+'/activate-api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:token,password:a})});
  if(res.status===429)r='SLOW_DOWN';else if(res.ok){var d=await res.json().catch(function(){return {}});r=d.result||'UNAVAILABLE'}}catch(x){}
 BMAuth.busy(btn,false,'Save my password');
 if(r==='OK'){token='';form.hidden=true;$('heading').textContent='Your account is ready.';$('intro').textContent='Sign in with your username and the password you just chose.';$('toLogin').hidden=false;return}
 if(r==='INVALID_LINK'){form.hidden=true;$('intro').textContent=''}
 say({WEAK_PASSWORD:'Use at least 12 characters, and not a common password.',INVALID_LINK:'This link has expired or was already used. Ask for a new invitation.',
  SLOW_DOWN:'Please wait a moment and try again.'}[r]||"This isn't available right now. Try again shortly.")};
$('show').onchange=function(){['password','confirmPassword'].forEach(function(id){$(id).type=$('show').checked?'text':'password'})};
})();
