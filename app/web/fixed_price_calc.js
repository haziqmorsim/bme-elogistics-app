/* BoilerMech 1D16 — fixed prices (Quote Data › Fixed Prices): what a price is for, and how many of it a job has.
   Used by the Fixed Prices page and by the job (its Fumigation & insurance block and Start a job). No page, no server:
   BMFixedCalc.words('40FT') → "40ft container"; BMFixedCalc.quantity('40FT', job) → {qty:'2', from:'2 × 40HC in this job'}. */
(function(g,f){const m=f();if(typeof module!=='undefined'&&module.exports)module.exports=m;else g.BMFixedCalc=m})(typeof self!=='undefined'?self:this,function(){
'use strict';
const WORDS={'20FT':'20ft container','40FT':'40ft container','40HC':'40HC container','45FT':'45ft container','20OT':'20ft open top','40OT':'40ft open top','20FR':'20ft flat rack','40FR':'40ft flat rack','20RF':'20ft reefer','40RF':'40ft reefer',CONT:'container',CASE:'case',CRATE:'crate',PACKAGE:'package',PALLET:'pallet',CBM:'CBM',RT:'W/M',TON:'tonne',KG:'kg',
 TRIP:'trip',SHIPMENT:'shipment',SET:'set',LOT:'lot',JOB:'job','B/L':'B/L',DAY:'day'};
/** the units offered while typing, the usual ones first */
const CHOICES=['20ft container','40ft container','40HC container','CBM','case','container','shipment','B/L','set','trip','tonne'];
const words=u=>WORDS[String(u||'').toUpperCase()]||String(u||'').toLowerCase();
/* 1D22 · one service, a price for each size: "Fumigation, 20ft container" and "Fumigation, 40ft container" are one line of the
   price list with a price per 20ft and a price per 40ft. The unit says the size; a price "per container" whose name says it is for that size. */
const UNITS=['CBM','RT','20FT','40FT','40HC','45FT','20OT','40OT','20FR','40FR','20RF','40RF','CONT','CASE','CRATE','PACKAGE','PALLET','TON','KG','B/L','SET','SHIPMENT','TRIP','DAY','LOT','JOB'];
const unitAt=u=>{const i=UNITS.indexOf(u);return i<0?UNITS.length:i};
/** the unit as the heading of a column: "20ft", "40HC", "case" */
const unitHead=u=>words(u).replace(/^(\S+) container$/,'$1');
const SIZED=/^(20|40|45)(FT|HC|OT|FR|RF)$/;
/** a unit that is a size of the shipment: per CBM, per 20ft, 40ft, 40HC … */
const isSize=u=>u==='CBM'||SIZED.test(u);
const BOX=/(^|[^\d.,a-z])(20|40|45)\s*(?:('|’|ft\b|feet\b|foot\b|footer\b)\s*)?-?\s*(gp|dc|dv|hc|hq|high\s*cube|ot|open\s*top|fr|flat\s*rack|rf|rh|reefer)?(?![a-z0-9])\s*(containers?\b|cntrs?\b|conts?\b)?/i;
const boxKind=k=>{k=String(k||'').toLowerCase().replace(/\s+/g,'');return /^(hc|hq|highcube)$/.test(k)?'HC':/^(ot|opentop)$/.test(k)?'OT':/^(fr|flatrack)$/.test(k)?'FR':/^(rf|rh|reefer)$/.test(k)?'RF':'FT'};
/** the container size a text says: {code: '40HC', at, len}, or null */
function boxIn(t){const m=BOX.exec(String(t||''));if(!m||!(m[3]||m[4]||m[5]))return null;const k=boxKind(m[4]);return {code:m[2]+(m[2]==='45'||m[2]==='20'&&k==='HC'?'FT':k),at:m.index+m[1].length,len:m[0].length-m[1].length}}
/** the only size a name says: null for "20ft / 40ft" */
const oneBox=t=>{const b=boxIn(t);return b&&!boxIn(String(t).slice(b.at+b.len))?b:null};
/** what one price is for: its unit, or the size in its name when the unit does not say it */
function unitOf(x){const u=String(x&&x.unit||'').toUpperCase(),b=u==='CONT'||/^(20|40)FT$/.test(u)?oneBox(x.name):null;return b&&(u==='CONT'||b.code.slice(0,2)===u.slice(0,2))?b.code:u}
/** the service without what the price is per: "Fumigation, 40ft container", "Document fee (per B/L)" → "Fumigation", "Document fee" */
function baseName(x){const n=String(x&&x.name||'').trim(),u=unitOf(x),b=oneBox(n);let t=b&&(b.code===u||SIZED.test(u)&&b.code===u.slice(0,2)+'FT')?n.slice(0,b.at)+' '+n.slice(b.at+b.len):n;
 const w=words(u).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');if(w)t=t.replace(new RegExp('\\s*(?:,\\s*(?:per\\s+)?|\\(\\s*(?:per\\s+)?|\\bper\\s+)'+w+'s?\\s*\\)?\\s*$','i'),'');
 t=t.replace(/\(\s*(?:per|for)?\s*\)/gi,' ').replace(/\s{2,}/g,' ').replace(/\s+,/g,',').trim().replace(/(?:\s+(?:per|for|of|a))*[\s,;:(/–—-]*$/i,'').trim();return /[a-z]{3}/i.test(t)?t:n}
const num=v=>{const x=parseFloat(String(v==null?'':v).replace(/,/g,''));return isFinite(x)&&x>0?x:0};
const plural=(n,w)=>`${n} ${/^(CBM|kg|W\/M|B\/L)$/.test(w)||Number(n)===1?w:w+'s'}`;
const trim=x=>String(Math.round(x*1000)/1000);
/** how many the job has: {qty, from} — or {qty:'', ask} when only a person can say (how many cases). own: the other sizes the same
 *  supplier has a price for: a price per 40ft does not count the 40HC then, and one per CBM is not for a job in containers */
function quantity(unit,job,own){const u=String(unit||'').toUpperCase(),J=job||{};
 const plan=(J.plan||[]).filter(e=>num(e.qty)&&String(e.type||'').trim());
 const cont=plan.filter(e=>/^(20|40|45)\s*(FT|GP|DV|HC|HQ|DG|FR|OT|RF|LL)?/i.test(String(e.type).trim())&&!/LORRY|LORRIES|TRUCK|TRAILER|LOADER|LOWBED/i.test(e.type));
 const said=l=>l.map(e=>`${e.qty} × ${e.type}`).join(', ')+' in this job';
 const size=SIZED.exec(u),is=e=>{const b=boxIn(e.type);return b?b.code:String(e.type).trim().slice(0,2)+'FT'};
 const wrong=u==='CBM'?cont.length&&(own||[]).some(x=>SIZED.test(x)):size&&!cont.length&&num(J.cbm)&&(own||[]).includes('CBM');
 if(wrong)return {qty:'',ask:`How many ${plural(2,words(u)).slice(2)}?`,none:true};
 if(size||u==='CONT'||u==='SEAL'){const l=size?cont.filter(e=>String(e.type).trim().startsWith(size[1])&&(size[2]==='FT'?!(own||[]).includes(is(e)):is(e)===u)):cont;const n=l.reduce((a,e)=>a+num(e.qty),0);
  return n?{qty:trim(n),from:said(l),fits:true}:{qty:'',ask:`How many ${words(u)}s?`,none:cont.length>0}}
 if(/^(CASE|CRATE|PACKAGE|PALLET)$/.test(u))return num(J.packages)?{qty:trim(num(J.packages)),from:`${plural(trim(num(J.packages)),'package')} in the packing list${J.packingList?' '+J.packingList:''}`,fits:true}:{qty:'',ask:`How many ${words(u)}s?`};
 if(u==='CBM')return num(J.cbm)?{qty:trim(num(J.cbm)),from:'CBM of this job',fits:true}:{qty:'',ask:'How many CBM?'};
 if(u==='KG')return num(J.weight)?{qty:trim(num(J.weight)),from:'Weight of this job',fits:true}:{qty:'',ask:'How many kg?'};
 if(u==='TON')return num(J.weight)?{qty:trim(num(J.weight)/1000),from:'Weight of this job',fits:true}:{qty:'',ask:'How many tonnes?'};
 if(u==='RT'){const x=Math.max(num(J.cbm),num(J.weight)/1000);return x?{qty:trim(x),from:'The bigger of CBM and tonnes',fits:true}:{qty:'',ask:'How many W/M?'}}
 if(u==='TRIP')return {qty:num(J.trips)?trim(num(J.trips)):'1',from:num(J.trips)?'Trips of this job':'',fits:true};
 if(WORDS[u])return u==='DAY'?{qty:'',ask:'How many days?'}:{qty:'1',from:'',fits:true};
 return {qty:'1',from:''}}
/** the prices of a kind for this job: those whose quantity the job itself gives first, the wrong container size and the
 *  expired last */
function forJob(prices,kind,job){const rank=x=>x.expired?3:x.n.none?2:x.n.fits?0:1;
 return (prices||[]).filter(p=>!kind||p.kind===kind).map(p=>({...p,n:quantity(unitOf(p),job,ownSizes(p,prices))})).sort((a,b)=>rank(a)-rank(b))}
/** 1D22 · the other sizes the same supplier has a price for, for the same service ("40HC" beside a price per 40ft, "20FT" beside one per CBM) */
function ownSizes(p,prices){const u=unitOf(p),k=x=>[x.kind,supKey(x.supplier),baseName(x).toUpperCase().replace(/[^\p{L}\p{N}]+/gu,'')].join('|');if(!isSize(u))return [];const me=k(p);
 return (prices||[]).filter(x=>!x.expired&&x!==p&&isSize(unitOf(x))&&unitOf(x)!==u&&k(x)===me).map(unitOf)}
/* the forwarders' own fees in the comparison of a job (d: the job's document) */
const supKey=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
function sameSupplier(a,b){a=supKey(a);b=supKey(b);if(!a||!b)return false;return a===b||Math.min(a.length,b.length)>=5&&(a.startsWith(b)||b.startsWith(a))}
/** a unit already in the cell that says the same as the price's (40HC for a price per 40ft container) */
function unitFits(cell,unit){const c=String(cell||'').toUpperCase().replace(/^PER\s+/,'').trim(),u=String(unit||'').toUpperCase();if(!c)return false;const m=SIZED.exec(u);
 if(m)return c.startsWith(m[1])&&(m[2]==='FT'||(boxIn(c)||{}).code===u);const eq={'BL':'B/L','PER BL':'B/L','M3':'CBM','CONTAINER':'CONT','DOC':'DOCUMENT','W/M':'RT'};return (eq[c]||c)===(eq[u]||u)}
/** what the list has for this job's forwarders: each price with the fee it belongs to and what is there now —
 *  fill (the fee is there, its price empty), new (no such fee yet), same, differs, other (a container size not in the job) */
function forwarderPlan(prices,d,jobOf,QAE){const out=[],rows=(d.sections||[]).flatMap(s=>(s.rows||[]).map(r=>({r,name:String(r.name||'').split('\n')[0],description:r.description||'',secName:s.name||''})));
 for(const sp of d.suppliers||[]){if(!String(sp.name||'').trim())continue;
  const L=(prices||[]).filter(p=>p.kind==='Forwarder fee'&&!p.expired&&sameSupplier(p.supplier,sp.name)).map(p=>({price:p,n:quantity(unitOf(p),jobOf(sp),ownSizes(p,prices))}));if(!L.length)continue;
  const live=L.filter(x=>!x.n.none);const got=live.length&&QAE?QAE.assign(live.map(x=>({description:x.price.name,uom:SIZED.test(unitOf(x.price))?unitOf(x.price):'',family:QAE.family(x.price.name),section:''})),rows,null):live.map(()=>null);
  const twice=x=>L.filter(y=>supKey(y.price.name)===supKey(x.price.name)).length>1;
  for(const x of L){const i=live.indexOf(x),g=i>=0?got[i]:null,row=g&&g.action==='match'&&g.score>=.55?rows[g.row]:null,b=row&&row.r.bids&&row.r.bids[sp.id];
   const it={key:sp.id+'|'+x.price.id,price:x.price,n:x.n,sid:sp.id,supplier:sp.name,qty:x.n.qty,uom:x.price.unit,rowId:row?row.r.id:'',rowName:row?row.name:'',sure:!!row&&g.score>=.8,
    name:x.price.name+(twice(x)&&!/\d{2}\s*(ft|'|gp|hc)/i.test(x.price.name)?` (${words(x.price.unit)})`:'')};
   const rate=b?String(b.rate==null?'':b.rate).trim():'';
   if(i<0)it.state='other';else if(!row)it.state='new';else if(!rate&&!b?.notApplicable)it.state='fill';else if(Math.abs(num(rate.replace(/^RM\s*/i,''))-x.price.rate)<0.00005)it.state='same';else{it.state='differs';it.has=b.notApplicable?'“not needed”':rate.replace(/^(?=\d)/,'RM ')}
   // the unit of the cell is kept when it says the same; its quantity too when there is one
   if(b&&unitFits(b.uom,x.price.unit)){it.uom=b.uom;if(num(b.qty)&&!it.qty)it.qty=String(b.qty)}
   out.push(it)}}
 return out}
return {WORDS,CHOICES,UNITS,words,unitAt,unitHead,isSize,boxIn,unitOf,baseName,quantity,forJob,ownSizes,sameSupplier,unitFits,forwarderPlan}});
