/* The app under its own path on the company server (first script of every page). Addresses in the pages are already
   written with the path when the release is built; this catches the ones made later from data. */
(function(){
'use strict';
var self=document.currentScript,base=(self&&self.getAttribute('data-base'))||'';
function add(u){return typeof u==='string'&&u.charAt(0)==='/'&&u.charAt(1)!=='/'&&u!==base&&u.indexOf(base+'/')!==0?base+u:u}
var nativeFetch=window.fetch;
if(nativeFetch)window.fetch=function(input,init){return nativeFetch.call(window,add(input),init)};
var open=XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open=function(){var a=[].slice.call(arguments);a[1]=add(String(a[1]));return open.apply(this,a)};
var wopen=window.open;
window.open=function(u,n,f){return arguments.length<2?wopen.call(window,add(u)):arguments.length<3?wopen.call(window,add(u),n):wopen.call(window,add(u),n,f)};
/* the page to come back to after signing in: only a page of this app */
function back(){var v='';try{v=new URLSearchParams(location.search).get('returnTo')||''}catch(e){}
 if(v.indexOf(base+'/')!==0||v.indexOf('\\')>=0)return '';
 try{var u=new URL(v,location.origin);if(u.origin!==location.origin||u.pathname.indexOf(base+'/')!==0||new RegExp('^'+base+'/(login|activate|api)(\\.html)?(/|$)').test(u.pathname))return '';return u.pathname+u.search+u.hash}catch(e){return ''}}
window.BMVM={base:base,add:add,back:back,offline:true};
/* small actions that used to be written inside the HTML */
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('[data-vm-do]');if(!b)return;var w=b.getAttribute('data-vm-do');if(w==='reload')location.reload();if(w==='print')window.print()});
document.addEventListener('submit',function(e){if(e.target.matches&&e.target.matches('[data-vm-nosubmit]'))e.preventDefault()},true);
})();
