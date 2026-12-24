/* The page policy of this server allows styles, scripts, pictures and connections only from files of its own address
   (default-src 'self'). The pages are written the usual way, with a style on an element here and there, so this script —
   the second one of every page — carries each of those out in the way the policy provides for, instead of the policy being
   widened:
     · style="…" in HTML made by a script   → set through the element's own style object
     · <style> made by a script             → a constructed style sheet of the document
     · a picture made in the browser (a photo chosen, a drawing)  → kept for a short time by the app's own server and shown from there
     · a print window or preview frame       → the same, inside that window
   Scripts are never touched: a script or an event handler inside HTML stays refused by the policy. */
(function(){
'use strict';
var base=(window.BMVM&&window.BMVM.base)||'';
var TAG=/<!--[\s\S]*?-->|<[a-zA-Z](?:[^"'>]|"[^"]*"|'[^']*')*>/g,STYLE=/<!--[\s\S]*?-->|<style\b((?:[^"'>]|"[^"]*"|'[^']*')*)>([\s\S]*?)<\/style\s*>/gi;
var LOCAL=/^\s*(?:data:|blob:)/i;
/** HTML as the policy takes it: what must be set by script waits in data-vs / data-vi */
function tags(html){return html.replace(TAG,function(t){if(t.charAt(1)==='!')return t;
  if(/\sstyle\s*=/i.test(t))t=t.replace(/("[^"]*"|'[^']*')|(\s)style(\s*=)/gi,function(m,q,s,e){return q?m:s+'data-vs'+e});
  if(/^<(?:img|iframe)\b/i.test(t)&&/\ssrc\s*=\s*["']?\s*(?:data:|blob:)/i.test(t))t=t.replace(/("[^"]*"|'[^']*')|(\s)src(\s*=)/gi,function(m,q,s,e){return q?m:s+'data-vi'+e});
  return t})}
function needs(html){return /\sstyle\s*=|<style\b|\ssrc\s*=\s*["']?\s*(?:data:|blob:)/i.test(html)}
function esc(t){return t.replace(/&/g,'&amp;').replace(/</g,'&lt;')}
function part(html){html=html==null?'':String(html);if(!needs(html))return html;
 return tags(html.replace(STYLE,function(m,a,css){return m.charAt(1)==='!'?m:'<vm-style'+a+'>'+esc(css)+'</vm-style>'}))}
/** a whole document: its styles are taken out, in their order */
function whole(html){html=String(html==null?'':html);var css=[];html=html.replace(STYLE,function(w,a,t){if(w.charAt(1)==='!')return w;var m=/\bmedia\s*=\s*["']?([^"'>]+)/i.exec(a);css.push(m?'@media '+m[1]+'{'+t+'}':t);return ''});return {html:tags(html),css:css}}

/* pictures made in the browser */
var blobs=new Map(),sent=new Map(),waiting=new Set();
var mk=URL.createObjectURL,rv=URL.revokeObjectURL;
URL.createObjectURL=function(b){var u=mk.call(URL,b);if(b instanceof Blob)blobs.set(u,b);return u};
URL.revokeObjectURL=function(u){blobs.delete(u);return rv.call(URL,u)};
function toBlob(u){u=u.trim();if(/^blob:/i.test(u))return blobs.get(u.split('#')[0])||null;
 var m=/^data:([^,;]*)((?:;[^,;]*)*),([\s\S]*)$/i.exec(u);if(!m)return null;
 try{if(/;base64/i.test(m[2])){var s=atob(m[3].replace(/\s+/g,'')),a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);return new Blob([a],{type:m[1]})}
  return new Blob([decodeURIComponent(m[3])],{type:m[1]})}catch(e){return null}}
function keep(u){var k=u.length>200?u.length+':'+u.slice(0,60)+u.slice(-140):u;var h=sent.get(k);if(h&&h.u===u)return h.p;
 var b=toBlob(u);var p=!b?Promise.reject(new Error('no picture')):fetch(base+'/api/vm/picture',{method:'POST',credentials:'same-origin',headers:{'Content-Type':b.type||'application/octet-stream'},body:b}).then(function(r){if(!r.ok)throw new Error('picture '+r.status);return r.json()}).then(function(d){return base+'/api/vm/picture/'+d.id});
 waiting.add(p);var off=function(){waiting.delete(p)};p.then(off,off);
 sent.set(k,{u:u,p:p});if(sent.size>300)sent.delete(sent.keys().next().value);p.catch(function(){sent.delete(k)});return p}

function install(w){
 if(w.__vmPolicy)return w.__vmPolicy;
 var D=w.document,E=w.Element.prototype,own=function(o,k){return Object.getOwnPropertyDescriptor(o,k)};
 function adopt(root,sheet){root.adoptedStyleSheets=[].concat(Array.prototype.slice.call(root.adoptedStyleSheets||[]),sheet)}
 function drop(root,sheet){root.adoptedStyleSheets=Array.prototype.filter.call(root.adoptedStyleSheets||[],function(s){return s!==sheet})}
 function sheetOf(text,media){var s=new w.CSSStyleSheet(media?{media:media}:{});s.replaceSync(text);return s}
 function apply(root){if(!root)return;if(root.nodeName==='TEMPLATE'&&root.content)root=root.content;if(!root.querySelectorAll)return;
  var l=Array.prototype.slice.call(root.querySelectorAll('[data-vs],[data-vi]'));if(root.hasAttribute&&(root.hasAttribute('data-vs')||root.hasAttribute('data-vi')))l.unshift(root);
  for(var i=0;i<l.length;i++){var e=l[i],v=e.getAttribute('data-vs');if(v!==null){if(e.style)e.style.cssText=v;e.removeAttribute('data-vs')}
   v=e.getAttribute('data-vi');if(v!==null){e.removeAttribute('data-vi');e.src=v}}}

 /* <style> made by a script */
 class VmStyle extends w.HTMLElement{
  connectedCallback(){this.vmOn()}
  disconnectedCallback(){if(this._r){drop(this._r,this._s);this._r=null}}
  vmOn(){var r=this.getRootNode();if(!r||!('adoptedStyleSheets' in r))return;if(this._r)drop(this._r,this._s);
   this._s=sheetOf(super.textContent+'\nvm-style{display:none!important}',this.getAttribute('media')||'');this._s.disabled=!!this._off;try{Object.defineProperty(this._s,'ownerNode',{value:this})}catch(e){}
   this._r=r;adopt(r,this._s)}
  vmNew(){if(this.isConnected){if(this._r&&this._s)this._s.replaceSync(super.textContent+'\nvm-style{display:none!important}');else this.vmOn()}}
  get textContent(){return super.textContent}
  set textContent(v){super.textContent=v;this.vmNew()}
  get innerHTML(){return super.textContent}
  set innerHTML(v){super.textContent=v;this.vmNew()}
  get innerText(){return super.textContent}
  set innerText(v){super.textContent=v;this.vmNew()}
  append(){super.append.apply(this,arguments);this.vmNew()}
  appendChild(n){n=super.appendChild(n);this.vmNew();return n}
  replaceChildren(){super.replaceChildren.apply(this,arguments);this.vmNew()}
  get sheet(){return this._s||null}
  get disabled(){return !!this._off}
  set disabled(v){this._off=!!v;if(this._s)this._s.disabled=!!v}
  get media(){return this.getAttribute('media')||''}
  set media(v){this.setAttribute('media',v);if(this.isConnected)this.vmOn()}
  get type(){return 'text/css'}
  set type(v){}
 }
 w.customElements.define('vm-style',VmStyle);
 var mkEl=w.Document.prototype.createElement;
 w.Document.prototype.createElement=function(n,o){return String(n).toLowerCase()==='style'?mkEl.call(this,'vm-style'):arguments.length>1?mkEl.call(this,n,o):mkEl.call(this,n)};

 /* HTML made by a script */
 var ih=own(E,'innerHTML'),oh=own(E,'outerHTML');
 Object.defineProperty(E,'innerHTML',{configurable:true,enumerable:true,get:ih.get,set:function(v){var t=part(v);ih.set.call(this,t);if(t!==v)apply(this)}});
 Object.defineProperty(E,'outerHTML',{configurable:true,enumerable:true,get:oh.get,set:function(v){var t=part(v),p=this.parentNode;oh.set.call(this,t);if(t!==v)apply(p)}});
 var sh=own(w.ShadowRoot.prototype,'innerHTML');
 Object.defineProperty(w.ShadowRoot.prototype,'innerHTML',{configurable:true,enumerable:true,get:sh.get,set:function(v){var t=part(v);sh.set.call(this,t);if(t!==v)apply(this)}});
 var ia=E.insertAdjacentHTML;
 E.insertAdjacentHTML=function(at,v){var t=part(v);ia.call(this,at,t);if(t!==v)apply(/^(beforebegin|afterend)$/i.test(at)?this.parentNode:this)};
 var cf=w.Range.prototype.createContextualFragment;
 w.Range.prototype.createContextualFragment=function(v){var t=part(v),f=cf.call(this,t);if(t!==v)apply(f);return f};
 var dw=w.Document.prototype.write;
 w.Document.prototype.write=function(){var x=whole(Array.prototype.join.call(arguments,'')),doc=this;dw.call(this,x.html);if(x.css.length)adopt(this,x.css.map(function(c){return sheetOf(c)}));apply(doc)};
 w.Document.prototype.writeln=function(){return this.write(Array.prototype.join.call(arguments,'')+'\n')};

 /* one attribute or address at a time */
 var sa=E.setAttribute;
 E.setAttribute=function(n,v){var k=String(n).toLowerCase();
  if(k==='style'&&this.style){this.style.cssText=v;return}
  if(k==='src'&&LOCAL.test(v)&&/^(IMG|IFRAME)$/.test(this.nodeName)){this.src=v;return}
  if(k==='srcdoc'&&this.nodeName==='IFRAME'){this.srcdoc=v;return}
  return sa.call(this,n,v)};
 [w.HTMLImageElement,w.HTMLIFrameElement].forEach(function(C){var s=own(C.prototype,'src');
  Object.defineProperty(C.prototype,'src',{configurable:true,enumerable:true,get:function(){return this.__vmSrc||s.get.call(this)},
   set:function(v){var me=this;v=String(v);if(!LOCAL.test(v)){me.__vmSrc=null;s.set.call(me,v);return}
    me.__vmSrc=v;keep(v).then(function(u){if(me.__vmSrc===v){me.__vmSrc=null;s.set.call(me,u)}},function(){if(me.__vmSrc===v){me.__vmSrc=null;me.dispatchEvent(new w.Event('error'))}})}})});
 var sd=own(w.HTMLIFrameElement.prototype,'srcdoc');
 Object.defineProperty(w.HTMLIFrameElement.prototype,'srcdoc',{configurable:true,enumerable:true,get:sd.get,set:function(v){var x=whole(v);
  var lead='<script type="application/json" data-vm-css>'+JSON.stringify(x.css).replace(/</g,'\\u003c')+'<\/script><script src="'+base+'/vm_shell.js" data-base="'+base+'"><\/script><script src="'+base+'/vm_policy.js"><\/script>';
  var h=x.html,k=/<head\b[^>]*>/i.exec(h)||/<html\b[^>]*>/i.exec(h)||/<!doctype[^>]*>/i.exec(h);
  sd.set.call(this,k?h.slice(0,k.index+k[0].length)+lead+h.slice(k.index+k[0].length):lead+h)}});

 /* a new window for printing or a preview; printing waits for the pictures */
 var op=w.open;w.open=function(u){var n=op.apply(w,arguments);if(n&&(!u||/^about:blank$/i.test(u)))try{install(n)}catch(e){}return n};
 var pr=w.print;function ready(){if(waiting.size)return true;var l=D.images;for(var i=0;i<l.length;i++)if(l[i].__vmSrc||(l[i].loading!=='lazy'&&l[i].getAttribute('src')&&!l[i].complete))return true;return false}
 w.print=function(){if(!ready())return pr.call(w);var t0=Date.now();(function again(){if(ready()&&Date.now()-t0<8000)return setTimeout(again,80);pr.call(w)})()};
 return w.__vmPolicy={apply:apply,adopt:adopt,sheet:sheetOf};
}
var P=install(window);
/* the page itself: what was written in its HTML, as it arrives */
var j=document.querySelector('script[data-vm-css]');if(j)try{P.adopt(document,JSON.parse(j.textContent).map(function(c){return P.sheet(c)}))}catch(e){}
P.apply(document);
if(document.readyState==='loading'){var mo=new MutationObserver(function(l){for(var i=0;i<l.length;i++)for(var k=0;k<l[i].addedNodes.length;k++)if(l[i].addedNodes[k].nodeType===1)P.apply(l[i].addedNodes[k])});
 mo.observe(document,{childList:true,subtree:true});document.addEventListener('DOMContentLoaded',function(){P.apply(document);mo.disconnect()})}
})();
