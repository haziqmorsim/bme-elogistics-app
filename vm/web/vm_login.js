/* The sign-in page with the shared login service of the server (VM-REQUIREMENTS.md, section 6). With LOGIN_MODE=own the
   page signs in with the BoilerMech account, as before, and nothing here runs. */
(function(){
'use strict';
var $=function(id){return document.getElementById(id)},base=window.BMVM.base,form=$('loginBox');
var WORDS={WRONG_CREDENTIALS:'Wrong username or password.',LOCKED:'Too many attempts. Try again later or contact the administrator.',
 NO_ACCESS:"Your account doesn't have access to this app.",SLOW_DOWN:'Please wait a moment and try again.',
 UNAVAILABLE:"Sign-in isn't available right now. Try again shortly.",ERROR:'Sign-in did not work. Please tell the administrator.'};
function say(t){var m=$('message');m.className='msg';m.textContent=t;window.BMAuth&&BMAuth.shake($('card'))}
form.setAttribute('method','post');form.setAttribute('action',base+'/login');
async function signIn(username,password){
 var hash=/^#[\w=:&/-]{1,300}$/.test(location.hash)?location.hash:'';
 var returnTo=window.BMVM.back()||(base+'/'+(hash?'index.html'+hash:'')),res;
 try{res=await fetch(base+'/login-api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:username,password:password,returnTo:returnTo})})}
 catch(e){return 'UNAVAILABLE'}
 if(res.status===429)return 'SLOW_DOWN';
 if(res.status===400||res.status===403||res.status===404)return 'ERROR';
 if(!res.ok)return 'UNAVAILABLE';
 var data=await res.json().catch(function(){return null});
 if(!data)return 'UNAVAILABLE';
 if(data.result==='OK'){
  if(String(data.next).indexOf(base+'/api/auth/callback?')!==0)return 'ERROR';
  try{sessionStorage.setItem('bmJustSignedIn','1')}catch(e){}
  location.assign(data.next);return 'OK'}
 return WORDS[data.result]?data.result:'ERROR';
}
fetch(base+'/api/auth/status',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){
 if(s.loginMode!=='shared')return;
 var user=$('username');user.removeAttribute('inputmode');user.placeholder='Your company login';
 var word=user.closest('label').querySelector('span');if(word)word.textContent='Username';
 $('intro').textContent='Sign in with your company login.';
 var forgot=form.querySelector('a[href*="forgot-password"]');if(forgot)forgot.remove();
 var reg=form.querySelector('.links');if(reg)reg.textContent='No access yet, or forgot your password? Ask the administrator.';
 $('setupBox').hidden=true;form.hidden=false;
 if(/[?&]failed=1/.test(location.search))say('The sign-in was not finished. Please sign in again.');
 form.onsubmit=async function(e){e.preventDefault();$('message').textContent='';
  var u=user.value.trim(),p=$('password').value,btn=form.querySelector('button[type=submit]');
  if(!u||!p){say('Enter your username and password');return}
  BMAuth.busy(btn,true,'Signing in…');
  var r=await signIn(u,p);p='';
  if(r==='OK'){BMAuth.busy(btn,true,'Opening workspace…');return}
  if(r==='WRONG_CREDENTIALS')$('password').value='';
  BMAuth.busy(btn,false,'Sign in');say(WORDS[r])};
}).catch(function(){});
})();
