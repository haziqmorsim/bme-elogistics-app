/* My Profile with the shared login service: the password is kept there, not here. */
(function(){'use strict';
fetch(window.BMVM.base+'/api/auth/status',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){
 if(s.loginMode!=='shared')return;var f=document.getElementById('passwordForm');if(f)f.hidden=true;var a=document.querySelector('a[href="#passwordForm"]');if(a)a.remove()}).catch(function(){})})();
