/* BoilerMech V1B — faster sorting. String.localeCompare(x, locale, options) builds a new collator on every
   call (slow when thousands of rows are sorted). The same comparison through a cached Intl.Collator gives the
   identical order, many times faster. */
(function(){'use strict';
 if(String.prototype.localeCompare.__bmFast||typeof Intl==='undefined'||!Intl.Collator)return;
 var orig=String.prototype.localeCompare,cache=new Map();
 function fast(that,locales,options){
  var key;try{key=JSON.stringify([locales===undefined?null:locales,options||null])}catch(e){return orig.call(this,that,locales,options)}
  var c=cache.get(key);if(!c){try{c=new Intl.Collator(locales,options)}catch(e){return orig.call(this,that,locales,options)}if(cache.size<32)cache.set(key,c)}
  return c.compare(String(this),String(that));}
 fast.__bmFast=true;
 Object.defineProperty(String.prototype,'localeCompare',{value:fast,writable:true,configurable:true});
})();
