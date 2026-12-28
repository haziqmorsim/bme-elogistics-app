/* 1D29 · a price or a quantity typed or pasted the way it is printed, put as a plain number when the field is left:
   "RM 1,250.50" → 1250.50 · "1 250.50" → 1250.50 · "1.250,50" → 1250.50 · "45,50" → 45.50 · "RM850/-" → 850 · "12.345.678" → 12345678.
   A price in another currency ("USD 120") and words are left as they were typed: nothing is guessed. */
(function(root){
'use strict';
const RM=/^(?:rm|myr)\s*\.?\s*(?=[\d.,-])/i;
/** the plain number as text, or null when there is nothing to put right (or nothing that can be) */
function clean(text){
  const was=String(text==null?'':text).trim();if(!was)return null;
  let t=was.replace(/[\u00a0\u2009\u202f]/g,' ').replace(RM,'').replace(/\s*(?:rm|myr|nett?|only)\.?$/i,'').replace(/\s*\/\s*-+$|\s*\/=$/,'').trim();
  if(!/^-?[\d., ]+$/.test(t)||!/\d/.test(t))return null;
  const neg=t[0]==='-'?'-':'';if(neg)t=t.slice(1).trim();
  let out=null;
  if(/^(?:\d+|\d*\.\d+|\d+\.)$/.test(t))out=t.replace(/\.$/,'');
  else if(/^\d{1,3}(?:,\d{3})+(?:\.\d+)?$/.test(t))out=t.replace(/,/g,'');
  else if(/^\d{1,3}(?: \d{3})+(?:\.\d+)?$/.test(t))out=t.replace(/ /g,'');
  else if(/^\d{1,3}(?:, \d{3})+(?:\.\d+)?$/.test(t))out=t.replace(/, /g,'');
  else if(/^\d{1,3}(?:\.\d{3})+,\d{1,2}$/.test(t))out=t.replace(/\./g,'').replace(',','.');
  else if(/^\d+,\d{1,2}$/.test(t))out=t.replace(',','.');
  else if(/^\d{1,3}(?:\.\d{3}){2,}$/.test(t))out=t.replace(/\./g,'');
  if(out===null)return null;out=neg+(out[0]==='.'?'0'+out:out);
  return out===was?null:out}
/** true for something typed that is no number ("abc", "12..5") */
const wrong=text=>{const t=String(text==null?'':text).trim();return !!t&&!/^-?(?:\d+(?:\.\d*)?|\.\d+)$/.test(clean(t)??t)};
root.BMTypedNumber={clean,wrong};if(typeof module!=='undefined'&&module.exports)module.exports=root.BMTypedNumber;
if(typeof document==='undefined')return;
document.addEventListener('change',e=>{const i=e.target;if(!(i instanceof HTMLInputElement)||i.type!=='text'&&i.type!==''||i.inputMode!=='decimal')return;
  const v=clean(i.value);if(v===null)return;i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))},true);
})(typeof window!=='undefined'?window:globalThis);
