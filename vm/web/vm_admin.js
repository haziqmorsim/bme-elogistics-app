/* User Management on the company server: what belonged to the cloud (Supabase, OneDrive, the Power Automate flow) is not
   shown, and with the shared login service neither is what that service does itself. */
(function(){
'use strict';
var $=function(id){return document.getElementById(id)},base=window.BMVM.base;
function hide(id){var e=$(id);if(e)e.hidden=true;var a=document.querySelector('a[href="#'+id+'"]:not(.admin-kpi)');if(a)a.remove()}
hide('supabasePanel');hide('storagePanel');
var form=$('mailForm');if(form)form.hidden=true;
var hint=document.querySelector('#mailPanel .hint');if(hint)hint.textContent='Every e-mail goes out through the mail relay of the company network. The address is set on the server.';
fetch(base+'/api/auth/status',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){
 if(s.loginMode!=='shared')return;
 document.documentElement.classList.add('vm-shared');
 hide('registrationsPanel');hide('recoveryHelp');var k=document.querySelector('.admin-kpi[href="#registrationsPanel"]');if(k)k.hidden=true;
 $('scope').textContent='Who may open this app, and what each person may do in it. Names, e-mail addresses and passwords are kept in the login service.';
 $('inviteExplain').textContent='The login service e-mails a link to this address, and the person sets a password. Somebody who already has a company login keeps it: no e-mail is sent, and they can sign in at once.';
 ['username','display','accountEmail'].forEach(function(id){var e=$(id);new MutationObserver(lock).observe($('formTitle'),{childList:true});if(e)e.dataset.vmLock='1'});
 function lock(){var edit=/^Edit/.test($('formTitle').textContent);['username','display','accountEmail'].forEach(function(id){$(id).readOnly=edit});
  $('recoveryLabel').hidden=true;$('passwordLabel').hidden=true;$('password').disabled=true;$('activeLabel').hidden=true}
 var users=$('users');new MutationObserver(tidy).observe(users,{childList:true,subtree:true});tidy();
 function tidy(){users.querySelectorAll('.actions button').forEach(function(b){var t=b.textContent;if(/^(Deactivate|Activate|Reset code)$/.test(t))b.remove();if(t==='Delete')b.textContent='Remove'})}
}).catch(function(){});
})();
