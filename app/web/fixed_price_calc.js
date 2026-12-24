/* BoilerMech 1D16 — fixed prices (Quote Data › Fixed Prices): what a price is for, and how many of it a job has.
   Used by the Fixed Prices page and by the job (its Fumigation & insurance block and Start a job). No page, no server:
   BMFixedCalc.words('40FT') → "40ft container"; BMFixedCalc.quantity('40FT', job) → {qty:'2', from:'2 × 40HC in this job'}. */
(function(g,f){const m=f();if(typeof module!=='undefined'&&module.exports)module.exports=m;else g.BMFixedCalc=m})(typeof self!=='undefined'?self:this,function(){
'use strict';
const WORDS={'20FT':'20ft container','40FT':'40ft container','45FT':'45ft container',CONT:'container',CASE:'case',CRATE:'crate',PACKAGE:'package',PALLET:'pallet',CBM:'CBM',RT:'W/M',TON:'tonne',KG:'kg',
 TRIP:'trip',SHIPMENT:'shipment',SET:'set',LOT:'lot',JOB:'job','B/L':'B/L',DAY:'day'};
/** the units offered while typing, the usual ones first */
const CHOICES=['40ft container','20ft container','container','case','CBM','tonne','shipment','trip','set'];
const words=u=>WORDS[String(u||'').toUpperCase()]||String(u||'').toLowerCase();
const num=v=>{const x=parseFloat(String(v==null?'':v).replace(/,/g,''));return isFinite(x)&&x>0?x:0};
const plural=(n,w)=>`${n} ${/^(CBM|kg|W\/M|B\/L)$/.test(w)||Number(n)===1?w:w+'s'}`;
const trim=x=>String(Math.round(x*1000)/1000);
/** how many the job has: {qty, from} — or {qty:'', ask} when only a person can say (how many cases) */
function quantity(unit,job){const u=String(unit||'').toUpperCase(),J=job||{};
 const plan=(J.plan||[]).filter(e=>num(e.qty)&&String(e.type||'').trim());
 const cont=plan.filter(e=>/^(20|40|45)\s*(FT|GP|DV|HC|HQ|DG|FR|OT|RF|LL)?/i.test(String(e.type).trim())&&!/LORRY|LORRIES|TRUCK|TRAILER|LOADER|LOWBED/i.test(e.type));
 const said=l=>l.map(e=>`${e.qty} × ${e.type}`).join(', ')+' in this job';
 const size=/^(20|40|45)FT$/.exec(u);
 if(size||u==='CONT'||u==='SEAL'){const l=size?cont.filter(e=>String(e.type).trim().startsWith(size[1])):cont;const n=l.reduce((a,e)=>a+num(e.qty),0);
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
 return (prices||[]).filter(p=>!kind||p.kind===kind).map(p=>({...p,n:quantity(p.unit,job)})).sort((a,b)=>rank(a)-rank(b))}
/* the forwarders' own fees in the comparison of a job (d: the job's document) */
const supKey=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
function sameSupplier(a,b){a=supKey(a);b=supKey(b);if(!a||!b)return false;return a===b||Math.min(a.length,b.length)>=5&&(a.startsWith(b)||b.startsWith(a))}
/** a unit already in the cell that says the same as the price's (40HC for a price per 40ft container) */
function unitFits(cell,unit){const c=String(cell||'').toUpperCase().replace(/^PER\s+/,'').trim(),u=String(unit||'').toUpperCase();if(!c)return false;const m=/^(20|40|45)FT$/.exec(u);
 if(m)return c.startsWith(m[1]);const eq={'BL':'B/L','PER BL':'B/L','M3':'CBM','CONTAINER':'CONT','DOC':'DOCUMENT','W/M':'RT'};return (eq[c]||c)===(eq[u]||u)}
/** what the list has for this job's forwarders: each price with the fee it belongs to and what is there now —
 *  fill (the fee is there, its price empty), new (no such fee yet), same, differs, other (a container size not in the job) */
function forwarderPlan(prices,d,jobOf,QAE){const out=[],rows=(d.sections||[]).flatMap(s=>(s.rows||[]).map(r=>({r,name:String(r.name||'').split('\n')[0],description:r.description||'',secName:s.name||''})));
 for(const sp of d.suppliers||[]){if(!String(sp.name||'').trim())continue;
  const L=(prices||[]).filter(p=>p.kind==='Forwarder fee'&&!p.expired&&sameSupplier(p.supplier,sp.name)).map(p=>({price:p,n:quantity(p.unit,jobOf(sp))}));if(!L.length)continue;
  const live=L.filter(x=>!x.n.none);const got=live.length&&QAE?QAE.assign(live.map(x=>({description:x.price.name,uom:/^(20|40|45)FT$/.test(x.price.unit)?x.price.unit:'',family:QAE.family(x.price.name),section:''})),rows,null):live.map(()=>null);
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
return {WORDS,CHOICES,words,quantity,forJob,sameSupplier,unitFits,forwarderPlan}});
