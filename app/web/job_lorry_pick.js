/* BoilerMech 1C83 / 1C84 — Jobs › Start a job › the quotes of the job's route, ready to compare.

   1C84: as soon as Origin and Destination are typed, every quote kept for that route comes up — from both places:
     · Lorry Quotes › Quote records (one supplier, one route, its rates per vehicle or service — QR-0007 …)
     · Lorry Quotes (a haulier's rate card: vehicle, from → to or any route, rate per trip / day …)
   Each supplier is one row: what it quoted on this route, whether its quote is still valid, who reviewed it. "Review"
   opens the quote under the row (every rate, the quotation no. and date, the file, the reviews — mark it reviewed, or
   open it in Quote records); "+ Use" on a rate adds that item to the job. Tick the suppliers to compare: they become
   the job's supplier columns.
   What is quoted follows the job: a lorry for "Lorry / low loader" (20T, 10T 24ft, 35T low loader …), a barge or vessel
   for "Conventional vessel / barge" (barge 300ft, landing craft …), containers for FCL / DG / flat rack (40HC, 20GP —
   from step 4 when nothing is typed), the per-CBM / per-kg rates for LCL / air. Tap the items quoted on the route (or
   type them, "20T x2"): every supplier's rate for each, what it comes to (rate × trips × units, or × days, CBM, kg) and
   the lowest. By trip or by day for lorries and vessels.
   The job gets one fee per item: each ticked supplier's rate in its column, the QTY worked out, and the quote it came
   from kept with the rate (bid.quote — the worksheet marks it QR / LQ). Nothing is changed in the quotes.
   Installed by quotation_workbench.js (window.BMJobLorryPick). */
(function(){
'use strict';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MON[+m[2]-1]} ${m[1]}`:''};
const money=v=>v==null||!isFinite(v)?'—':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const L=()=>window.BMLorry;
const MAX=6;
const normSup=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
const normTxt=s=>String(s||'').trim().replace(/\s+/g,' ');
const PER={TRIP:'Trip',TRIPS:'Trip',DAY:'Day',DAYS:'Day',HOUR:'Hour',HR:'Hour',HRS:'Hour',HOURS:'Hour',TON:'Ton',TONNE:'Ton',TONS:'Ton',MT:'Ton',MONTH:'Month',LOT:'Lot',LS:'Lot','LUMP SUM':'Lot',
  CBM:'CBM',M3:'CBM','W/M':'W/M',RT:'W/M',FRT:'W/M',KG:'KG',KGS:'KG',CONT:'Cont',CONTAINER:'Cont',CNTR:'Cont',UNIT:'Unit',UNITS:'Unit',SET:'Set',SHPT:'Set',BL:'Set','B/L':'Set',TXN:'Set'};
const perOf=v=>{const w=String(v||'').trim().toUpperCase().replace(/^PER\s+/,'').replace(/\.$/,'');return PER[w]||(Object.values(PER).includes(v)?v:'Trip')};
const UOM={Trip:'TRIP',Day:'DAY',Hour:'HOUR',Ton:'TON',Month:'MONTH',Lot:'LOT',CBM:'CBM','W/M':'W/M',KG:'KG',Cont:'CONT',Unit:'UNIT',Set:'SET'};
const RANK={valid:0,soon:0,future:1,expired:2,withdrawn:3};
const localDay=v=>{const t=new Date(v||'');return isNaN(t)?'':`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};
const today=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
const daysTo=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');if(!m)return null;const t=new Date(),a=Date.UTC(t.getFullYear(),t.getMonth(),t.getDate()),b=Date.UTC(+m[1],+m[2]-1,+m[3]);return Math.round((b-a)/864e5)};
function samePlace(a,b){a=normTxt(a);b=normTxt(b);if(!a||!b)return false;const S=window.BMSmartSearch;
  if(S&&S.placeMatch)try{if(S.placeMatch(a,b,{box:true})||S.placeMatch(b,a,{box:true}))return true}catch(_){}   // 1D14: “cn” or “China” is Shanghai, Ningbo … too
  if(window.BMQuoteFind&&window.BMQuoteFind.place(a,b)===3)return true;   // 1D45: "Kulim Hi-Tech Park" is Kulim, and "Kuilm" too
  const k=x=>x.toUpperCase().replace(/\b(SDN|BHD|PORT|JETTY|WHARF|THE)\b/g,'').replace(/[^A-Z0-9]/g,'');return !!k(a)&&k(a)===k(b)}

/* ── what a quoted line is: a lorry, a barge / vessel, a container, an LCL or air rate, or another charge ── */
const KINDS={lorry:'Lorry',vessel:'Vessel / barge',container:'Container',lcl:'LCL',air:'Air freight',courier:'Courier',service:'Other charges'};
const LORRY_W=/\b(LORRY|LORRIES|TRUCK|TRAILER|HAULAGE|LOW\s*-?\s*(?:LOADER|BED)|LOWBED|PRIME\s*MOVER|TONNER|WHEELER|TIPPER|FLAT\s*-?\s*BED|BOX\s*VAN|HIAB|CRANE)\b/;
const CONT_RE=/\b(20|40|45)\s*(?:'|’|FT|FOOT|FEET)?\s*(GP|DV|DC|GENERAL|STD|HC|HQ|HIGH\s*CUBE|RF|RH|REEFER|FR|FLAT\s*RACK|OT|OPEN\s*TOP)?(?![A-Z0-9])/;
const MANY_W=/(?:^|[^\d.,X\u00d7])([2-9])\s*(?:X|\u00d7|UNITS?(?:\s+OF)?|NOS?\.?(?:\s+OF)?)\s*(?:(?:LOW\s*-?\s*(?:LOADER|BED)S?|LORR(?:Y|IES)|LORI|TRUCKS?|TRAILERS?|CARGO)\s+)*(?=\d{1,3}(?:\.\d)?\s*-?\s*(?:TONNERS?|TONNES?|TONS?|MT\b|T\b|FT|FEET|FOOT|['\u2019\u2032]))/;   // 1D45: "2 x 10T lorry": the price of two together
function specOf(text){const t=normTxt(text),u=t.toUpperCase(),two=MANY_W.exec(u);
  if(two&&!CONT_RE.exec(u.slice(two.index+two[0].length))?.[2]){const o=specOf(t.slice(two.index+two[0].length).replace(/^\s*/,/\bLOW\s*-?\s*(?:LOADER|BED)/.test(two[0])?'Low loader ':''));if(o.kind==='lorry')return {...o,key:o.key+' X'+two[1],label:two[1]+' x '+o.label,many:+two[1]}}
  if(/\bBARGE\b|\bLCT\b|LANDING\s*CRAFT|\bTUG\b|\bVESSEL\b|BREAK\s*-?\s*BULK|CONVENTIONAL|\bSHIP\b|\bRO\s*-?\s*RO\b|\bLO\s*-?\s*LO\b/.test(u)){
    const ft=/(\d{2,3})\s*(?:FT|'|’|FEET|FOOT)(?![A-Z])/.exec(u);
    const w=/\bLCT\b|LANDING\s*CRAFT/.test(u)?'LCT':/\bTUG\b/.test(u)&&/\bBARGE\b/.test(u)?'TUG BARGE':/\bBARGE\b/.test(u)?'BARGE':/BREAK\s*-?\s*BULK|CONVENTIONAL/.test(u)?'BREAKBULK':'VESSEL';
    const label=({LCT:'Landing craft (LCT)','TUG BARGE':'Tug & barge',BARGE:'Barge',BREAKBULK:'Break-bulk vessel',VESSEL:'Vessel'}[w])+(ft?' '+ft[1]+'ft':'');
    return {kind:'vessel',key:'B:'+w+(ft?' '+ft[1]:''),label,spec:{w,ft:ft?+ft[1]:null},isVeh:true}}
  let s=null;try{s=L()?L().parse(t):null}catch(_){s=null}
  const cm=CONT_RE.exec(u);
  const isCont=s&&s.known&&s.kind==='container'||(cm&&cm[2]);
  // a lorry or trailer carrying a container is haulage (a lorry); a container alone is the box shipped
  if(LORRY_W.test(u)||(!isCont&&s&&s.known))
    return s&&s.known?{kind:'lorry',key:'V:'+String(s.label).toUpperCase(),label:s.label,spec:s,isVeh:true}:{kind:'lorry',key:'T:'+u,label:t,spec:s,isVeh:true};
  if(cm&&(cm[2]||/CONTAINER|CNTR|\bFCL\b|['’]/.test(u))){const ty=cm[2]?(/HC|HQ|HIGH/.test(cm[2])?'HC':/RF|RH|REEF/.test(cm[2])?'RF':/FR|FLAT/.test(cm[2])?'FR':/OT|OPEN/.test(cm[2])?'OT':'GP'):'GP';const dg=/\bDG\b|DANGEROUS/.test(u);
    const label=cm[1]+ty+(dg?' DG':'');return {kind:'container',key:'C:'+label,label,spec:null,isVeh:false}}
  if(/\bLCL\b|\bCBM\b|W\s*\/\s*M|\bFRT\b|PER\s*M3/.test(u))return {kind:'lcl',key:'T:'+u,label:t,spec:null,isVeh:false};
  if(/\bAIR\b|\bAWB\b|CHARGEABLE/.test(u))return {kind:'air',key:'T:'+u,label:t,spec:null,isVeh:false};
  if(/COURIER|\bDHL\b|FEDEX|\bUPS\b|PARCEL/.test(u))return {kind:'courier',key:'T:'+u,label:t,spec:null,isVeh:false};
  return {kind:'service',key:'T:'+u,label:t,spec:null,isVeh:false}}
const words=t=>String(t||'').toUpperCase().split(/[^A-Z0-9]+/).filter(w=>w.length>1&&!/^(THE|AND|FOR|PER|OF|TO)$/.test(w));
/** how well a quoted line fits the item wanted: 100 the same, 0 not at all */
function fits(want,o){if(want.key===o.key)return 100;if(want.kind!==o.kind||(want.many||1)!==(o.many||1))return 0;
  if(want.kind==='lorry'){try{if(want.spec&&o.spec&&want.spec.known&&o.spec.known)return Number((L().fit(want.spec,o.spec)||{}).score)||0}catch(_){}
    return want.label&&o.label&&o.label.toUpperCase().includes(want.label.toUpperCase())?60:0}
  if(want.kind==='vessel'){const a=want.spec||{},b=o.spec||{};if(a.w!==b.w&&!(a.w==='VESSEL'||b.w==='VESSEL'))return 0;if(!a.ft)return 70;if(!b.ft)return 55;const r=Math.abs(a.ft-b.ft)/a.ft;return r<=.1?90:r<=.2?60:0}
  if(want.kind==='container')return 0;   // 40HC is not 40GP: the same key or nothing
  const a=words(want.label),b=new Set(words(o.label));if(!a.length)return 0;const hit=a.filter(w=>b.has(w)||(w.length>=3&&[...b].some(x=>x.startsWith(w)))).length;return hit===a.length?75:hit/a.length>=.5?55:0}

const S={data:null,loading:null,err:'',text:'',whole:new Set(),wholeBy:(()=>{try{return localStorage.getItem('bm.lqp.wby')==='fee'?'fee':'kind'}catch(_){return 'kind'}})(),types:new Map(),basis:'Trip',days:'',any:false,on:new Set(),pick:new Map(),open:new Set(),find:'',kept:new Set(),load:'',fx:{},host:null,ctx:null,touched:false,autoDone:false};
function reset(){S.text='';S.whole=new Set();S.types=new Map();S.basis='Trip';S.days='';S.any=false;S.on=new Set();S.pick=new Map();S.open=new Set();S.find='';S.kept=new Set();S.load='';S.fx={};S.airVol=false;S.touched=false;S.err='';S.autoDone=false;S.n=0;S.many=null;S.want=null;S.board=null;
  if(S.data&&Date.now()-S.data.at>20000)load(true).then(paint,()=>{})}   // 1D25: a new job: the quotes, and the lorries left, as they are now

/** 1D25 · of the lorries the haulier can give, how many the jobs approved have not taken (null: it does not say how many it has) */
const leftOf=(ln,use)=>ln.units==null||ln.units===''?null:Math.max(0,Number(ln.units)-(use?use.used:0));
/** the lorries left, as a mark beside the rate: amber when the job needs more */
const leftTag=(o,need)=>o.left==null?'':`<span class="lqp-st ${o.left<(need||1)?'warn':'ok'}" title="${o.units} given in the quotation, ${o.units-o.left} used by approved jobs">${o.left?`${o.left} of ${o.units} left`:`None of ${o.units} left`}</span>`;
/* ── the quotes: Lorry Quotes (rate cards) and Quote records (per route), as one list of offers ── */
async function load(force){
  if(S.data&&!force&&!S.loading)return S.data;   // 1D45: while they are read again, the new ones
  if(!S.loading)S.loading=(async()=>{
    const get=async u=>{const r=await fetch(u,{credentials:'same-origin',cache:'no-store'});let j={};try{j=await r.json()}catch(_){}if(!r.ok)throw new Error(j.error||('The quotes could not be read ('+r.status+')'));return j};
    const [a,b,u]=await Promise.allSettled([get('/api/quotation-lorry-quotes'),get('/api/quote-records'),get('/api/quote-records/used')]);
    if(b.status==='fulfilled'&&u.status==='fulfilled')for(const r of b.value.records||[])r.usedFor=(u.value.used||{})[r.id]||[];   // 1D48: a quotation of another project a job of this one took
    const offers=[],sources=new Map();let n=0;
    if(a.status==='fulfilled')for(const q of a.value.quotes||[]){
      sources.set('lq:'+q.id,{src:'lq',id:q.id,ref:q.ref||'Lorry quote',where:'Lorry Quotes',supplier:normTxt(q.supplier),quoteRef:q.ref||'',quoteDate:q.quoteDate||'',validFrom:q.validFrom||'',validUntil:q.validUntil||'',state:q.state||'valid',reviews:[],file:(q.source||{}).name||q.fileName||'',notes:normTxt(q.notes),by:q.createdBy||''});
      for(const ln of q.lines||[]){if(!(ln&&ln.rate>0))continue;const v=specOf(ln.vehicle);
        offers.push({uid:'lq:'+q.id+':'+(ln.id||n++),src:'lq',sid:'lq:'+q.id,id:q.id,lineId:ln.id||'',ref:q.ref||'Lorry quote',where:'Lorry Quotes',supplier:normTxt(q.supplier),from:normTxt(ln.from),to:normTxt(ln.to),any:!normTxt(ln.from)&&!normTxt(ln.to),
          ...v,vehicle:normTxt(ln.vehicle),rate:Number(ln.rate),per:perOf(ln.per),state:q.state||'valid',validFrom:q.validFrom||'',validUntil:q.validUntil||'',avail:ln.availability||'',units:ln.units==null||ln.units===''?null:Number(ln.units),left:leftOf(ln,((a.value.used||{})[q.id]||{})[ln.id]),note:normTxt(ln.note),sst:0})}}
    // 1D45: a haulier's list with prices for several places is a quotation for each of them (BMQuoteCalc.trips)
    const recs=b.status==='fulfilled'?(b.value.records||[]).flatMap(r=>QC()&&QC().trips?QC().trips(r):[r]):[];
    for(const r of recs){
      const st=r.future?'future':r.state==='Valid'?'valid':r.state==='Expired'?'expired':'withdrawn';   // 1D19: one that starts later says so, and comes after those valid today
      sources.set('qr:'+r.id,{src:'qr',id:r.id,ref:r.recordNo||'Quote record',where:'Quote records',supplier:normTxt(r.supplier),quoteRef:r.quoteRef||'',quoteDate:r.quoteDate||'',validFrom:r.validFrom||'',validUntil:r.validUntil||'',state:st,reviews:r.reviews||[],file:(r.source||{}).name||'',notes:normTxt(r.notes),by:r.createdBy||'',sst:Number(r.sstPercent)||0,rec:r});
      (r.lines||[]).forEach((ln,i)=>{if(!(ln&&ln.rate>0))return;
        // 1C87: a percentage is not a rate of its own; a rate in another currency is compared in ringgit at the record's
        // exchange rate (without one it cannot be compared)
        if(String(ln.uom||'').trim()==='%')return;const cur=ln.currency&&ln.currency!=='MYR'?String(ln.currency):'';const fx=cur?Number(ln.fx)||0:1;if(!fx)return;
        const v=specOf(ln.type);
        offers.push({uid:'qr:'+r.id+':'+i,src:'qr',sid:'qr:'+r.id,id:r.id,lineId:String(ln.at??i),ref:r.recordNo||'Quote record',where:'Quote records',supplier:normTxt(r.supplier),from:normTxt(r.origin),to:normTxt(r.destination),any:false,
          ...v,vehicle:normTxt(ln.type),rate:(v=>v<1?Math.round(v*1e4)/1e4:Math.round(v*100)/100)(Number(ln.rate)*fx),per:perOf(ln.uom),state:st,validFrom:r.validFrom||'',validUntil:r.validUntil||'',avail:'',
          note:[cur?`${cur} ${money(Number(ln.rate))} ${atFx(cur,fx)}`:'',normTxt(ln.note)].filter(Boolean).join(' · '),sst:sstR(r)})})}
    const errs=[a,b].filter(x=>x.status==='rejected').map(x=>x.reason&&x.reason.message||'');
    S.err=offers.length||errs.length<2?'':(errs[0]||'The quotes could not be read');
    const soon=o=>{if(o.state==='valid'){const d=daysTo(o.validUntil);if(d!=null&&d<=14)o.state='soon'}};
    offers.forEach(soon);sources.forEach(soon);
    S.data={offers,sources,records:recs,at:Date.now(),partial:errs.length===1?errs[0]:''};return S.data})().finally(()=>{S.loading=null});
  return S.loading}

/* ── what is shown ── */
const ctx=()=>S.ctx||{};
const kind=()=>KINDS[ctx().kind]&&ctx().kind!=='service'?ctx().kind:'any';
const routeOk=()=>!!(normTxt(ctx().origin)&&normTxt(ctx().destination));
/* 1D14 · one side typed is enough when an item is typed or something is looked for: the other side is any place */
const sideOk=(have,want)=>!normTxt(want)||samePlace(have,want);
const routeSome=()=>!!(normTxt(ctx().origin)||normTxt(ctx().destination));
const partOk=()=>routeOk()||(routeSome()&&S.types.size>0);
/** 1D14 · "Find a quote": supplier, reference, place (a country finds its ports), item, mode — a few letters are enough; a comma is the next thing */
function found(text){const q=normTxt(S.find);if(!q)return true;const SS=window.BMSmartSearch,P=window.BMPick;const hay=text.map(x=>String(x||''));
  if(SS&&SS.textMatch&&SS.textMatch(hay,q))return true;return !!P&&P.score(q.replace(/,/g,' '),hay.join(' '))>0}
const recText=r=>[r.supplier,r.recordNo,r.quoteRef,r.origin,r.destination,r.mode,r.direction,r.term,r.project,r.consignee,...(r.lines||[]).map(l=>l.type)];
const offText=o=>[o.supplier,o.ref,o.from,o.to,o.vehicle,o.label,KINDS[o.kind]];
function onRoute(o){if(S.kept.has(o.uid))return true;if(S.find)return found(offText(o));if(S.any)return true;if(!partOk())return false;
  // a haulier's rate for any route (Lorry Quotes) belongs to a lorry job, or to an item picked that it fits — not to a barge route
  if(o.any)return kind()==='lorry'||[...S.types.values()].some(t=>fits(t,o)>=50);
  return sideOk(o.from,ctx().origin)&&sideOk(o.to,ctx().destination)}
/** is a rate shown for the route itself (not only because it was looked for) — one that is not, once used, is kept with the job */
const base0=o=>{const f=S.find,k=S.kept;S.find='';S.kept=new Set();try{return onRoute(o)}finally{S.find=f;S.kept=k}};
const offersHere=()=>(S.data?.offers||[]).filter(onRoute);
const num=v=>{const n=parseFloat(String(v||'').replace(/,/g,'').replace(/[^\d.]/g,''));return n>0?n:null};
const trips=()=>{const n=parseInt(String(ctx().trips||'').replace(/[^\d]/g,''),10);return n>0?Math.min(n,999):1};
const tripsSaid=()=>parseInt(String(ctx().trips||'').replace(/[^\d]/g,''),10)>0;
/** 1C87 · how many containers the job ships (its equipment, step 4) — null when it does not say */
const conts=()=>{const n=parseInt(String(ctx().conts||'').replace(/[^\d]/g,''),10);if(n>0)return Math.min(n,999);
  let k=0;for(const t of S.types.values())if(t.kind==='container')k+=t.n||1;return k?Math.min(k,999):null};   // 1D26: "40HC x2" typed in step 2 says it too
/* 1D26 · the job does not say how many containers or trips: every quotation is priced for as many, and it can be changed above the list.
   One supplier's paper for 2 x 40HC stood beside another's for 1: the one for less was "Lowest". As many as the papers here say when
   they agree (first those ticked), else one. */
const boxLoad=k=>!!(QC()&&QC().isBoxLoad)&&partsOf(k).some(x=>QC().isBoxLoad(x)),tripLoad=k=>/^(LORRY|BARGE)/.test(String(k||''))&&!String(k).includes('+');
function setMany(load,H,at){const box=boxLoad(load),trip=!box&&tripLoad(load);S.many=null;if(!QC()||!QC().cargoOf||!load||!box&&!trip||box&&conts()||trip&&tripsSaid())return;
  const here=H.filter((r,i)=>at[i].includes(partsOf(load)[0])),of=L=>[...new Set(L.map(r=>{const c=QC().cargoOf(viewOf(r,load));return Math.max(1,(box?c.conts:c.trips)||1)}))];
  // the papers ticked say it (the most of them, when they differ: nobody is asked for less than it quoted), else all of them when they agree
  const on=of(here.filter(r=>S.whole.has(r.id))),all=of(here.filter(r=>r.state==='Valid'&&!r.future));
  S.many={what:box?'conts':'trips',n:box&&S.n>0?S.n:on.length?Math.max(...on):all.length===1?all[0]:1}}
const manyConts=()=>conts()||(S.many&&S.many.what==='conts'?S.many.n:null),manyTrips=()=>tripsSaid()?trips():S.many&&S.many.what==='trips'?S.many.n:null;
const days=()=>{const n=parseFloat(String(S.days||'').replace(',','.'));return n>0?Math.min(n,999):null};
const mainKind=k=>kind()==='any'?k!=='service':k===kind();
/** the items quoted on this route (and those typed): the job's kind first, then the other charges */
function typesHere(){const m=new Map();
  for(const o of offersHere()){const t=m.get(o.key)||{key:o.key,label:o.label,spec:o.spec,kind:o.kind,count:0,sups:new Set(),typed:false};t.count++;t.sups.add(normSup(o.supplier));m.set(o.key,t)}
  for(const t of S.types.values())if(!m.has(t.key))m.set(t.key,{key:t.key,label:t.label,spec:t.spec,kind:t.kind,count:0,sups:new Set(),typed:true});
  return [...m.values()].sort((a,b)=>(S.types.has(b.key)-S.types.has(a.key))||b.sups.size-a.sups.size||b.count-a.count||a.label.localeCompare(b.label))}
/** free text ("20t, 10T lorry x2", "barge 300ft", "40HC x2") → the items picked, each with how many */
function setText(t){S.text=String(t||'');const keep=new Map();
  for(const part of S.text.split(/[,;\n]+|\band\b/i)){const p=normTxt(part);if(!p)continue;const m=/(?:^|\s)[x×*]\s*(\d{1,2})\s*$|^(\d{1,2})\s*[x×*]\s+/i.exec(p);const n=m?+(m[1]||m[2]):1;
    const typed=p.replace(/(?:^|\s)[x×*]\s*\d{1,2}\s*$|^\d{1,2}\s*[x×*]\s+/i,'').trim();if(!typed)continue;
    const label=window.BMPick?BMPick.complete(typed):typed;let v=specOf(label);   // 1D14: "trai" is a trailer
    // typed in a vessel job without the word: "300ft" is a barge
    if(v.kind!=='vessel'&&kind()==='vessel'&&/^\d{2,3}\s*(ft|')?$/i.test(label))v=specOf('barge '+label);
    keep.set(v.key,{key:v.key,label:v.label.toLowerCase()===label.toLowerCase()?label:v.label,spec:v.spec,kind:v.kind,n:Math.max(1,Math.min(n,20)),typed:true})}
  for(const [k,t] of S.types)if(!t.typed&&!keep.has(k))keep.set(k,t);   // tapped items stay
  S.types=keep;S.touched=true}
/** for one supplier and one item: every rate that fits, the best first (valid, quoted in the chosen unit, closest, lowest) */
function cands(sup,t){const out=[];for(const o of offersHere()){if(normSup(o.supplier)!==sup)continue;const f=fits(t,o);if(f<50)continue;out.push({o,f})}
  return out.sort((a,b)=>(RANK[a.o.state]-RANK[b.o.state])||((a.o.per!==S.basis)-(b.o.per!==S.basis))||(b.f-a.f)||(a.o.rate-b.o.rate)).map(x=>x.o)}
function qtyFor(o,t){const n=t.n||1,c=ctx();
  if(o.per==='Day')return (days()||1)*n;if(o.per==='Trip')return trips()*n;
  if(o.per==='CBM'||o.per==='W/M')return num(c.cbm)||n;if(o.per==='KG')return num(c.weight)||n;return n}
const usesBasis=()=>[...S.types.values()].some(t=>t.kind==='lorry'||t.kind==='vessel')||(!S.types.size&&(kind()==='lorry'||kind()==='vessel'));
/** every supplier quoting on this route: with items picked, its rate for each and what it comes to; without, what it
 *  quoted — valid first, then the cheapest */
function rows(){const types=[...S.types.values()];const here=offersHere();
  const keys=new Map();for(const o of here){if(types.length&&!types.some(t=>fits(t,o)>=50))continue;const k=normSup(o.supplier);if(!keys.has(k))keys.set(k,o.supplier)}
  const out=[];
  for(const [k,name] of keys){const all=here.filter(o=>normSup(o.supplier)===k);
    const srcs=[...new Set(all.map(o=>o.sid))].map(id=>S.data.sources.get(id)).filter(Boolean).sort((a,b)=>RANK[a.state]-RANK[b.state]);
    const cells=types.map(t=>{const cs=cands(k,t),inUnit=(t.kind==='lorry'||t.kind==='vessel')?cs.filter(o=>o.per===S.basis):cs;const al=inUnit.length?inUnit:cs;
      const pickId=S.pick.get(k+'|'+t.key);const o=al.find(x=>x.uid===pickId)||al[0]||null;
      return {t,o,all:al,qty:o?qtyFor(o,t):0,amount:o?Math.round(o.rate*qtyFor(o,t)*100)/100:null,unit:o?o.per:null}});
    const priced=cells.filter(c=>c.o);const total=priced.reduce((a,c)=>a+c.amount,0);
    const valid=types.length?(priced.length>0&&priced.every(c=>RANK[c.o.state]===0)):all.some(o=>RANK[o.state]===0);
    out.push({key:k,name,offers:all,srcs,cells,total,complete:types.length?priced.length===types.length:true,valid,rel:all.filter(o=>mainKind(o.kind)).length,stale:!valid,
      reviewed:srcs.some(s=>(s.reviews||[]).length),units:[...new Set(priced.map(c=>c.unit))]})}
  return out.sort((a,b)=>(b.valid-a.valid)||(b.complete-a.complete)||(types.length?a.total-b.total:(b.rel-a.rel))||a.name.localeCompare(b.name))}
/** 1C85 · every supplier the job takes from the quotes: the whole quotations ticked, then the suppliers ticked for items */
function supNames(){const out=[];const seen=new Set();const leg=legSups();for(const r of [...(S.board?S.board.chosen().suppliers.map(x=>({name:x.name,key:normSup(x.name)})):[]),...(S.data?wholeRows().filter(w=>S.whole.has(w.r.id)).map(w=>({name:normTxt(w.r.supplier),key:normSup(w.r.supplier)})):[]),...ticked()]){if(seen.has(r.key)||leg.has(r.key)||out.length>=MAX)continue;seen.add(r.key);out.push(r.name)}return out}
/** 1C89 · a job with the forwarders' whole quotations (LCL, FCL …) and a lorry or a barge from a haulier that quoted only
 *  that (Lorry Quotes, or a quote record of vehicles only): the haulier is not a column next to the forwarders — it does
 *  not quote their freight — its rate goes beside the comparison ("Lorry transport"), the lowest counted in every
 *  forwarder's grand total. The suppliers ticked for the lorries that have no whole quotation ticked. */
function legSups(){const out=new Set();if(!S.data||!S.whole.size)return out;
  const whole=new Set(wholeRows().filter(w=>S.whole.has(w.r.id)).map(w=>normSup(w.r.supplier)));
  for(const r of ticked()){if(whole.has(r.key))continue;const priced=r.cells.filter(c=>c.o);if(priced.length&&priced.every(c=>c.t.kind==='lorry'||c.t.kind==='vessel'))out.add(r.key)}
  return out}
/** the suppliers ticked (in the order shown), at most MAX */
/* 1D61 (asked) · Start a job shows one table only (quote_board.js, lorry_board.js). The older list is not drawn any more, so nothing can be ticked in it either; only() unticks what the table does not show */
function only(ids){const on=new Set(ids),was=S.whole.size;for(const i of [...S.whole])if(!on.has(i))S.whole.delete(i);S.on=new Set();if(S.whole.size!==was)notify()}
/** the quotations with all these words in them, the valid ones first, the newest first */
function search(text,ok){const T=String(text||'').toLowerCase().split(/[\s,]+/).filter(Boolean),R=(S.data&&S.data.records||[]).filter(r=>r.state!=='Withdrawn'&&(!ok||ok(r)));if(!T.length)return [];const hit=r=>{const h=recText(r).join(' ').toLowerCase();return T.every(t=>h.includes(t))};return R.filter(hit).map(priced).sort(newest)}
function ticked(){return S.host&&S.host.dataset.shut?[]:rows().filter(r=>S.on.has(r.key)).slice(0,MAX)}
/** the first time items are picked: the cheapest valid complete ones are ticked (up to 3) — unless suppliers were ticked already */
/** 1D27 · started from Quote Data: the load, how many and the quotations that were compared there */
function want(w){if(!w)return;S.load=String(w.load||'');S.n=Number(w.n)>0?Number(w.n):0;S.want=Array.isArray(w.ids)&&w.ids.length?w.ids.slice(0,MAX):null}
function tickWanted(){if(!S.want)return;const H=new Set(wholeHere().map(r=>r.id)),ids=S.want.filter(i=>H.has(i));if(!H.size)return;S.want=null;if(!ids.length)return;for(const i of ids)S.whole.add(i);S.autoDone=true;setTimeout(notify,0)}
function autoTick(){tickWanted();if(S.host&&S.host.dataset.shut||S.autoDone||!S.types.size)return;const R=rows();if(!R.length)return;S.autoDone=true;if(S.on.size)return;
  R.filter(r=>r.valid&&r.complete).slice(0,3).forEach(r=>S.on.add(r.key));notify()}

/* ── 1C85 · whole quotations: a forwarder's quotation for the route (Quote records — ocean freight, port and customs
   charges, delivery …, each fee per W/M, B/L, set, trip …) compared as a whole: what each comes to for this job's cargo,
   the lowest; ticked, all its fees go into the job — the same fee of each supplier on one row (by its kind and unit), each
   supplier's rate, QTY and the quote it came from in its column. Fees only if incurred, at cost or to be advised, and
   alternatives (a tailgate truck instead of the normal one) are not brought in. ── */
const QC=()=>window.BMQuoteCalc;
/** the quotation itself: one place of a haulier's list is '<its id>~2' here */
const paperId=id=>String(id||'').split('~')[0];
/* 1D41 · the SST of a quotation's marked fees, in per cent of them (their SST may be on a part of the price only) */
const sstR=r=>QC()&&QC().sstRate?QC().sstRate(r):Number(r.sstPercent)||0;
/* 1D41 · the currencies: rupiah, dong, yen … are typed and said as "RM 1 = 3,700 IDR" (bm_currency.js) */
const CU=()=>window.BMCur,atFx=(c,fx)=>CU()&&CU().per(c)?`at ${CU().words(c,fx)}`:`at ${fx}`,showFx=(c,fx)=>CU()?CU().shown(c,fx):String(fx||''),askFx=c=>CU()?CU().ask(c):`1 ${c} in RM`;
/** 1D41 (asked) · the quotations kept under a project number: "PB0923" finds those of PB0923, and of "PB0923 & PB0924" */
const pjOf=v=>window.BMProject?window.BMProject.keys(v).filter(p=>p.length>=3):String(v||'').toUpperCase().replace(/\s+/g,'').split(/[,&/;+]|(?<=\d)AND(?=[A-Z])/).map(p=>p.replace(/-COPY$/,'')).filter(p=>p.length>=3);
const sameProject=(r,v)=>{const w=pjOf(v);return w.length>0&&[r.project,...(r.alsoFor||[]),...(r.usedFor||[]).map(x=>x.project)].some(n=>pjOf(n).some(p=>w.includes(p)))};
/** 1D49 · the kind of job a quotation is for: inside Malaysia by lorry it is a Local job, by sea or air (to Sabah, to Sarawak) an Export one, as "Start a job" of Quote Data has it */
// 1D86: from where to where says it when the quotation does not, or says it the wrong way round: by sea or air from Shanghai to Boilermech is an Import
const jobWay=r=>{const w=r.direction==='Domestic'||!r.direction?(r.mode==='Land'||!r.mode&&r.direction?'Local':r.direction?'Export':''):r.direction,F=typeof window!=='undefined'&&window.BMQuoteFind;if(w==='Local'||!r.mode||r.mode==='Land'||!r.origin||!r.destination||!F||!F.ours)return w;const a=F.ours(r.origin),b=F.ours(r.destination);return a===b?w:b?'Import':'Export'};
const ofProject=r=>sameProject(r,ctx().project);
/* 1D45 (asked) · the quotations that are for a job: of its project number, or to the place it goes to however the supplier writes it, or for its customer or site.
   One of them is enough: only "Kulim" typed as the destination finds them */
const FD=()=>window.BMQuoteFind;
const jobNow=()=>{const c=ctx();return {project:c.project||'',origin:c.origin||'',destination:c.destination||'',customer:c.customer||'',site:c.site||''}};
let hitsAt=null;
function hits(){const F=FD(),R=S.data&&S.data.records;if(!F||!R)return new Map();const j=jobNow(),k=JSON.stringify(j)+!!window.BM_PLACES_DATA;
  if(!hitsAt||hitsAt.R!==R||hitsAt.k!==k)hitsAt={R,k,m:new Map(F.list(j,R).map(x=>[x.r.id,x]))};return hitsAt.m}
/** sure enough to stand among the quotations of the job (one close by, or sent from elsewhere, is only offered) */
const forJob=r=>{const h=hits().get(r.id);return !!h&&h.n>=70};
/** 1D44 · what a quotation comes to: with a price for several loads (a 20ft, a 40HC) from the lowest to the highest of them — they were added up, a price for a 20ft
   and a 40ft together that nobody ships — unless they were one shipment, or one of them is what its own total is for */
function priceOf(r){const C0=QC();if(!C0)return {total:0,noFx:[]};const e=C0.estimate(r),L=C0.loads?C0.loads(r):[];if(L.length<2||e.noFx&&e.noFx.length||C0.shippedLoads&&C0.shippedLoads(r).length)return e;
  const T=L.map(k=>C0.estimate(C0.forLoad(r,k)||r)).filter(t=>t.total>0);if(!T.length)return e;const own=T.find(t=>t.check&&t.check.ok);if(own)return own;const by=T.map(t=>t.total).sort((a,b)=>a-b);return {...e,total:by[0],hi:by[by.length-1]}}
const stateOf=r=>r.future?'future':r.state==='Expired'?'expired':'valid',priced=r=>{const e=priceOf(r);return {r,st:stateOf(r),total:e.noFx&&e.noFx.length?0:e.total,hi:e.hi||0,fx:e.noFx||[]}};
const newest=(a,b)=>RANK[a.st]-RANK[b.st]||String(b.r.quoteDate||b.r.createdAt||'').localeCompare(String(a.r.quoteDate||a.r.createdAt||''))||String(b.r.createdAt||'').localeCompare(String(a.r.createdAt||''));
function projectRecs(v,j){if(!S.data)return [];
  const L=(S.data.records||[]).filter(r=>r.state!=='Withdrawn'&&sameProject(r,v)),away=FD()&&FD().strays?FD().strays({...(j||{}),project:v},L):new Set();   // 1D45: of a haulier's list the place this job goes to
  return L.filter(r=>!away.has(r)).map(priced).sort(newest)}
/** 1D58 · every trip the project has a price for, also the ones inside a haulier's list ("Low loader from Alpha Works Meru"). A long price list (more than five places) gives
   only those that end where the project goes: its other places are other customers' */
function projectTrips(v){if(!S.data)return [];const L=(S.data.records||[]).filter(r=>r.state!=='Withdrawn'&&sameProject(r,v)),away=FD()&&FD().strays?FD().strays({project:v},L):new Set(),C=QC(),n=new Map();for(const r of L){const k=paperId(r.id);n.set(k,(n.get(k)||0)+1)}
  const main=L.filter(r=>!away.has(r)),ends=r=>!!(C&&C.sameEnd)&&main.some(m=>C.sameEnd(m.destination,r.destination,m.destinationGeo,r.destinationGeo,m.pod,r.pod));
  return L.filter(r=>!away.has(r)||n.get(paperId(r.id))<=5||ends(r)).map(priced).sort(newest)}
/** 1D45 · what Quote Data has for a job {project, origin, destination, customer, site}: {own: of its project number, same: others that go to the same place or to its
   customer, near: close by, or sent from elsewhere} — each {r, st, total, hi, fx, k, say, at}, the valid ones first, then those of the newest project */
function jobRecs(j){if(!S.data)return {own:[],same:[],near:[]};const own=projectRecs(j.project,j),had=new Set(own.map(x=>x.r.id)),F=FD(),pk=r=>window.BMProject?window.BMProject.key(r.project):String(r.project||'');
  const L=F?F.list(j,S.data.records).filter(x=>x.k!=='project'&&!had.has(x.r.id)).map(x=>({r:x.r,st:stateOf(x.r),k:x.k,n:x.n,say:x.say,at:x.at||''})):[];
  // the project most suppliers quoted (of two, the newer) first, then the others, the newest first
  const at=new Map(),n=new Map();for(const x of L)if(x.st==='valid'&&x.n>=70){const k=pk(x.r),d=String(x.r.quoteDate||x.r.createdAt||'');if(!at.has(k)||d>at.get(k))at.set(k,d);if(!n.has(k))n.set(k,new Set());n.get(k).add(normSup(x.r.supplier))}
  const lead=[...n.keys()].filter(Boolean).sort((a,b)=>n.get(b).size-n.get(a).size||at.get(b).localeCompare(at.get(a)))[0],first=x=>lead&&pk(x.r)===lead?0:1;
  const by=(a,b)=>RANK[a.st]-RANK[b.st]||first(a)-first(b)||(at.get(pk(b.r))||'').localeCompare(at.get(pk(a.r))||'')||pk(a.r).localeCompare(pk(b.r))||newest(a,b);
  const some=(L0,n)=>L0.map((x,i)=>i<n?{...priced(x.r),...x}:{...x,total:0,hi:0,fx:[],later:true});
  return {own,same:some(L.filter(x=>x.n>=70).sort(by),12),near:some(L.filter(x=>x.n<70).sort((a,b)=>RANK[a.st]-RANK[b.st]||b.n-a.n||newest(a,b)),12)}}
/** which of them a job takes with one click: those of its project; without a number typed, of those to the same place the newest project's: the newest valid one of each
   supplier. A job with another number has them to look at, and to tick */
function jobPick(j,J){J=J||jobRecs(j);if(J.own.length)return projectPick(j.project,j);const L=J.same.filter(x=>x.st==='valid');if(!L.length||String(j.project||'').trim())return [];const pk=r=>window.BMProject?window.BMProject.key(r.project):String(r.project||'');
  const lead=pk(L[0].r),seen=new Set(),out=[];if(!lead)return [];      // jobRecs has put the project most suppliers quoted first
  for(const x of L.filter(x=>pk(x.r)===lead)){const k=normSup(x.r.supplier);if(seen.has(k)||out.length>=MAX)continue;seen.add(k);out.push(x)}return out}
/** 1D41 · the total on the supplier's paper when it multiplied or added wrong: the price here is worked out again, the supplier may still mean its own */
const paperOf=r=>{const t=Number((r.quotedTotal||{}).total||(r.quotedTotal||{}).before)||0;return (r.slips||[]).length&&t>0&&QC()&&Math.abs(QC().estimate(r).total-t)>1?t:0};
/** 1D42 · of one project: the same trip, however each supplier writes the places */
const sameWay=(a,b)=>samePlace(a.origin,b.origin)&&samePlace(a.destination,b.destination)||!!(QC()&&QC().sameTrip&&QC().sameTrip(a,b));
/** the quotations ticked for the job, in the place of those of the project ticked before */
/** 1D44 · the same quotation saved twice: the number of the one saved first ('' when it is there once) */
let twinsAt=null;const twinNo=r=>{const X=window.BMQuoteSame,L=S.data&&S.data.records;if(!X||!L)return '';if(!twinsAt||twinsAt.L!==L)twinsAt={L,m:X.twins(L)};const t=twinsAt.m.get(r.id);return t?t.x.recordNo:''};
function take(ids,project,load){for(const id of Array.isArray(project)?project:projectRecs(project).map(x=>x.r.id))S.whole.delete(id);S.load=load||'';S.want=ids.slice(0,MAX);S.autoDone=true}
/** those a job takes with one click: the newest valid one of each supplier, all of one route */
function projectPick(v,j,max,ok){const L=projectRecs(v,j).filter(x=>x.st==='valid'&&(!ok||ok(x.r)));if(!L.length)return [];
  // 1D42: the trip most suppliers quote (of two alike, the newest quotation's) — 1D45: first the one to the place typed
  const F=FD(),goes=g=>F&&j&&String(j.destination||'').trim()&&g.some(r=>sameWay(r,j))?2:F&&j&&String(j.destination||'').trim()&&g.some(r=>(F.of({origin:j.origin,destination:j.destination},r)||{n:0}).n>=60)?1:0;
  const G=QC()&&QC().tripGroups?QC().tripGroups(L.map(x=>x.r)):[L.filter(x=>sameWay(x.r,L[0].r)).map(x=>x.r)],n=g=>new Set(g.map(r=>normSup(r.supplier))).size,g=new Set(G.slice().sort((a,b)=>goes(b)-goes(a)||n(b)-n(a))[0]),seen=new Set(),out=[];
  for(const x of L){const k=normSup(x.r.supplier);if(!g.has(x.r)||seen.has(k)||out.length>=(max||MAX))continue;seen.add(k);out.push(x)}return out}
const famOf=t=>{try{return window.BMQuoteAligner?window.BMQuoteAligner.family(t)||'':''}catch(_){return ''}};
/** the quote records of this route that are whole quotations (fees under headings, or several fees in their own units) */
function wholeHere(){if(!S.data)return [];
  // 1C85: every quote record of the route is a whole quotation (a forwarder's, or a haulier's one-line rate)
  // 1D14: those ticked stay; "Find a quote" looks at every quotation; with one side of the route only those that quote the item typed
  const R=S.data.records||[];if(S.find)return R.filter(r=>S.whole.has(r.id)||found(recText(r)));
  return R.filter(r=>S.whole.has(r.id)||S.want&&S.want.includes(r.id)||S.any||r.state!=='Withdrawn'&&(ofProject(r)||forJob(r))||(partOk()&&sideOk(r.origin,ctx().origin)&&sideOk(r.destination,ctx().destination)&&(routeOk()||itemsOf(r).length>0)))}
/** 1D14 · which of the items typed a quotation has a rate for */
function itemsOf(r){const T=[...S.types.values()];if(!T.length)return [];const L0=(r.lines||[]).filter(l=>Number(l.rate)>0).map(l=>specOf(l.type));return T.filter(t=>L0.some(o=>fits(t,o)>=70)).map(t=>t.label)}
/* 1D22 · on one route some quotations are LCL and some for a 20ft, a 40ft or a 40HC, and one paper often has a price for several of them.
   The job ships one: what its equipment or the item typed says (40HC, a lorry of 10 tonnes), else what its type says (LCL, a container, a
   lorry), else what most suppliers quote — and it can be changed above the list. A job with two sizes (2 x 20GP, 1 x 40HC) ships both:
   '20FT+40HC'. Each quotation is priced for that load only; before, a 20ft stood beside a 40HC as "Lowest". */
/** the loads of the quotations here, a list for each (a lorry whose size is not written goes with the only size there is) */
const loadsOf=H=>QC()&&QC().routeLoads?QC().routeLoads(H):H.map(()=>['OTHER']);
/** the loads the quotations here have a price for: [{k, n: suppliers, live: with a valid one}] */
function loadList(R){const m=new Map(),H=R||wholeHere(),at=loadsOf(H);for(const [i,r] of H.entries())for(const k of at[i]){const x=m.get(k)||{k,n:new Set(),live:new Set()};x.n.add(normSup(r.supplier));if(r.state==='Valid'&&!r.future)x.live.add(normSup(r.supplier));m.set(k,x)}
  return [...m.values()].sort((a,b)=>QC().loadOrder(a.k)-QC().loadOrder(b.k))}
const partsOf=k=>String(k||'').split('+').filter(Boolean);
/** the loads the job says it ships and how many of each: {'20FT':2,'40HC':1}, {'LORRY 10T':1} — the containers of its equipment (step 4), else the items typed */
function ships(){const C0=QC(),out={},eq=(ctx().equip||[]).map(e=>[e.type,Number(e.qty)||1]),typed=[...S.types.values()].map(t=>[t.label,t.n||1,t.kind]);if(!C0||!C0.vehicleOf)return out;
  const box=L0=>{for(const [t,n] of L0){const b=C0.boxes(t)[0];if(b){const k=b==='40GP'||b==='40'?'40FT':b;out[k]=(out[k]||0)+n}}};box(eq);if(!Object.keys(out).length)box(typed.filter(t=>t[2]==='container'));
  if(!Object.keys(out).length)for(const [t,n,kd] of typed){const f=kd==='lorry'?'LORRY':kd==='vessel'?'BARGE':'',v=f&&(f==='LORRY'&&C0.lorryOf?C0.lorryOf(t):C0.vehicleOf({type:t},f));if(v)out[f+' '+v]=(out[f+' '+v]||0)+n}
  return out}
const saidNow=L=>Object.keys(ships()).filter(k=>L.some(x=>x.k===k)).sort((a,b)=>QC().loadOrder(a)-QC().loadOrder(b)).join('+');
function loadNow(L){L=L||loadList();if(S.load&&partsOf(S.load).every(k=>L.some(x=>x.k===k)))return S.load;if(L.length<2)return L.length?L[0].k:'';const said=saidNow(L);if(said)return said;
  const F={lcl:'LCL',lorry:'LORRY',vessel:'BARGE',air:'AIR',courier:'COURIER'}[kind()],pool=L.filter(x=>kind()==='container'?QC().isBoxLoad(x.k):F&&QC().loadFam(x.k)===F);
  return (pool.length?pool:L).slice().sort((a,b)=>b.live.size-a.live.size||b.n.size-a.n.size)[0].k}
/** a quotation with the fees of the job's load only; one that was ticked and has no price for it keeps its own */
function viewOf(r,k){const C0=QC();if(!C0||!C0.forLoad)return r;const v=C0.forLoad(r,k)||C0.forLoad(r,C0.quotedLoad(r))||r;return C0.forCargo?C0.withFx(C0.forCargo(v,cargoFor(v)),S.fx):v}   // 1D33: the price for the weight of this job, and the exchange rate typed here
/** the fee's place in the whole quotation (kept with the rate that goes into the job) */
const lineAt=(r,l)=>{if(l.at!=null)return l.at;const L0=r.lines||[],i=L0.indexOf(l);return i>=0?i:L0.findIndex(x=>x.type===l.type&&x.rate===l.rate&&x.uom===l.uom&&(x.section||'')===(l.section||''))};
/** the job's cargo — CBM and weight from step 1; null when they are not typed */
function jobCargo(){const c=ctx();const cbm=num(c.cbm),kg=num(c.weight);return cbm||kg?{cbm,kg,trips:manyTrips()||trips(),conts:manyConts()||1}:null}
/** 1D34 · air freight: the kg of the size when it is more than the weight (used when the user says so) */
const airKg=r=>QC()&&QC().airKg?QC().airKg(r,num(ctx().cbm),num(ctx().weight)):null;
function airBar(W){const kg=num(ctx().weight),v=W.map(w=>airKg(w.r)).find(Boolean);if(!v)return '';const f=x=>Number(x).toLocaleString('en-MY',{maximumFractionDigits:1});
  return `<div class="lqp-fxbar${S.airVol?'':' need'}"><span>${S.airVol?`Priced on the size: ${f(num(ctx().cbm))} CBM = ${f(v)} kg by air, not the ${f(kg)} kg it weighs.`:`Big but light: ${f(num(ctx().cbm))} CBM counts as ${f(v)} kg by air, more than the ${f(kg)} kg it weighs. Airlines charge the bigger one.`}</span><button type="button" class="lqp-fxuse" data-lqp-air="${S.airVol?0:1}">Use ${f(S.airVol?kg:v)} kg</button></div>`}
/** 1C87 · the cargo one quotation is compared for: what the job says (CBM and weight, trips, containers), else the
 *  quotation's own — its CBM and weight, and the QTY printed on each fee ("2 x 40HC" stays 2, "crane × 2 days" stays 2
 *  days unless the job says otherwise) */
function cargoFor(r){const c=ctx();const own=QC()?QC().cargoOf(r):{};const cbm=num(c.cbm),kg=S.airVol&&airKg(r)||num(c.weight);
  if(!cbm&&!kg&&!manyTrips()&&!manyConts())return own;
  const by=ships();return {cbm:cbm||kg?cbm:own.cbm,kg:cbm||kg?kg:own.kg,trips:tripsSaid()||manyTrips()!==own.trips?manyTrips():null,conts:conts()||manyConts()!==own.conts?manyConts():null,   // 1D26: as many as the paper itself is for: each fee keeps its printed quantity
   ...(conts()&&Object.keys(by).length>1?{contsBy:by}:{}),mine:r.id||true}}
/** 1C87 · a quotation whose route is written otherwise than the job's ("Example Port" for "Example Port West") — its own
 *  route is shown with it */
const otherWords=r=>{const k=x=>normTxt(x).toUpperCase().replace(/[^A-Z0-9]+/g,' ').trim();return S.find||!routeOk()||!S.any&&(k(r.origin)!==k(ctx().origin)||k(r.destination)!==k(ctx().destination))};
/** a quotation with a fee per CBM, W/M, kg or ton — its total depends on the CBM and the weight */
const measured=r=>(r.lines||[]).some(l=>/^(CBM|W\/M|KG|TON)$/i.test(String(l.uom||''))&&!l.alt);
/** the QTY of a unit for this job, for a supplier column with no quotation ('' when the job does not say) */
function jobQty(u,l,v){const c=ctx(),cbm=num(c.cbm),kg=S.airVol&&v&&airKg(v)||num(c.weight);u=String(u||'').toUpperCase();
  if(u==='CONT'&&l&&conts()&&Object.keys(ships()).length>1)return String(QC().qty(l,cargoFor(v),v));   // 1D22: two sizes: as many as there are of its size
  if(u==='TRIP')return String(manyTrips()||trips());if(u==='CONT')return manyConts()?String(manyConts()):'';
  if(u==='CBM')return cbm?String(cbm):'';if(u==='KG')return kg?String(kg):'';if(u==='TON')return kg?String(Math.round(kg/10)/100):'';
  if(u==='W/M'){const w=Math.max(cbm||0,kg?kg/1000:0);return w>0?String(Math.round(w*1000)/1000):''}
  return u==='%'?'1':'1'}
/** what the job's comparison is for, in words ('' when the job says nothing) */
function cargoWords(){const c=ctx(),cbm=num(c.cbm),kg=num(c.weight);
  return [cbm?cbm+' CBM':'',kg?kg+' kg':'',manyTrips()?manyTrips()+' trip'+(manyTrips()===1?'':'s'):'',manyConts()?manyConts()+' container'+(manyConts()===1?'':'s'):''].filter(Boolean).join(' · ')}
/** 1D21 · what a quotation comes to for each kind of fee */
function kindSums(r,e){const by={};for(const q of (e&&e.sections)||[])for(const x of q.rows)if(x.counted){const k=QC().bucketOf(x.line,r);by[k]=(by[k]||0)+x.amount}return by}
/** 1D21 · the kinds of fee the other quotations taken charge and this one does not mention. In the job they stay open (ask the
 *  supplier, or mark them N/A) — as N/A the ocean freight alone was "the lowest total of the suppliers that priced every fee" */
function gapKinds(recs){const out=new Map(),C0=QC();if(!C0||!C0.gaps)return out;const B=recs.map(r=>({rec:r,by:kindSums(r,C0.estimate(r,cargoFor(r)))}));
  B.forEach((x,i)=>out.set(x.rec.id,C0.gaps(x.rec,x.by,B.filter((_,j)=>j!==i))));return out}
function wholeRows(){const cg=jobCargo(),H=wholeHere(),load=loadNow(loadList(H));
  const need=partsOf(load),at=loadsOf(H);setMany(load,H,at);const of=new Map(H.map((r,i)=>[r,at[i]])),out=H.filter(r=>!load||need.some(k=>of.get(r).includes(k))||S.whole.has(r.id)).map(r=>{const v=viewOf(r,load),L1=of.get(r),lacks=need.filter(k=>!L1.includes(k)),st=r.future?'future':r.state==='Valid'?(daysTo(r.validUntil)!=null&&daysTo(r.validUntil)<=14?'soon':'valid'):r.state==='Expired'?'expired':'withdrawn';
    const e=QC()?QC().estimate(v,cargoFor(v)):{total:0,fees:0,sst:0},ask=QC()&&QC().withFx?[...new Set((v.lines||[]).filter(l=>!l.cond&&!l.alt&&(QC().noFx({lines:[l]}).length||S.fx[l.currency]&&QC().noFx({lines:(r.lines||[]).filter(x=>x.type===l.type&&x.currency===l.currency&&x.rate===l.rate)}).length)).map(l=>l.currency))]:[];if(e.noFx&&e.noFx.length){e.total=0;e.sst=0}   // 1D27: USD without its rate: no total, never the lowest
    return {r,v,st,e,ask,load:v.load||need.filter(k=>L1.includes(k)).join('+')||L1[0]||'',off:!!load&&lacks.length===need.length,lacks:lacks.length<need.length?lacks:[],loads:L1,own:!cg,open:(v.lines||[]).filter(l=>l.cond&&l.cond!=='incl').length,alt:(v.lines||[]).filter(l=>l.alt).length,
      disc:(v.lines||[]).filter(l=>!l.cond&&!l.alt&&Number(l.rate)<0).length}});
  const W0=out.map(w=>w.r).filter(r=>ofProject(r)&&sideOk(r.origin,ctx().origin)&&sideOk(r.destination,ctx().destination));
  for(const w of out){w.has=itemsOf(w.r);w.pj=ofProject(w.r);w.far=w.pj&&routeOk()&&!(sideOk(w.r.origin,ctx().origin)&&sideOk(w.r.destination,ctx().destination))&&!sameWay(w.r,{origin:ctx().origin,destination:ctx().destination})&&!W0.some(r=>sameWay(r,w.r))}   // 1D41: of this project, for another route
  // 1D21: the kinds of fee the other valid quotations charge and this one does not mention — the ocean freight alone came out as "Lowest"
  if(QC()&&QC().gaps){for(const w of out)w.by=kindSums(w.v,w.e);
    const ref=out.filter(w=>RANK[w.st]===0&&w.e.total>0&&!w.off&&!w.lacks.length&&!w.far);for(const w of out)w.gap=w.e.total>0&&!w.off&&!w.lacks.length?QC().gaps(w.v,w.by,ref.filter(x=>x!==w).map(x=>({rec:x.v,by:x.by}))):[]}
  return out.sort((a,b)=>(a.off-b.off)||(!!a.far-!!b.far)||(RANK[a.st]-RANK[b.st])||(a.lacks.length-b.lacks.length)||(b.has.length-a.has.length)||(a.e.total||1e12)-(b.e.total||1e12)||String(a.r.supplier).localeCompare(b.r.supplier))}
/** the loads as a switch above the list, with how many suppliers quote each */
function loadBar(R){const L=loadList(R);if(L.length<2)return manyBar()?`<div class="lqp-loads">${manyBar()}</div>`:'';const on=loadNow(L),C0=QC(),said=saidNow(L);
  // two sizes in one job: both together first
  const both=[...new Set([said,on])].filter(k=>k.includes('+')).map(k=>({k,n:new Set(),live:new Set([...L.find(x=>x.k===partsOf(k)[0]).live].filter(s=>partsOf(k).every(p=>L.find(x=>x.k===p).live.has(s))))}));
  const word=(k,i)=>{const n=C0.loadName(k),w=n.split(' ')[0],p=i?C0.loadName(L[i-1].k).split(' ')[0]:'';return /^(LORRY|BARGE) /.test(k)&&p===w&&n.includes(' ')?n.slice(w.length+1):n};   // Lorry 10T, 40ft: the word once
  const btn=(x,t)=>`<button type="button" data-lqp-load="${esc(x.k)}" aria-pressed="${x.k===on}" title="${esc(C0.loadName(x.k,true))}: ${x.live.size?x.live.size+' supplier'+(x.live.size===1?'':'s')+' with a valid quotation':'no valid quotation'}">${esc(t)} <b>${x.live.size||x.n.size}</b></button>`;
  return `<div class="lqp-loads"><span>What it ships</span><span class="lqp-seg" role="group" aria-label="What the job ships">${both.map(x=>btn(x,C0.loadName(x.k))).join('')}${L.map((x,i)=>btn(x,word(x.k,i))).join('')}</span>${manyBar()}</div>`}
/** 1D26 · how many the quotations are priced for, one more or one less (when the job does not say it already) */
function manyBar(){const m=S.many;if(!m)return '';const w=m.what==='conts'?'container':'trip';
  return `<span class="lqp-many"><span>How many</span><span class="lqp-n" role="group" aria-label="How many ${w}s"><button type="button" data-lqp-many="-1" aria-label="One less" ${m.n<2?'disabled':''}>−</button><b>${m.n} ${w}${m.n===1?'':'s'}</b><button type="button" data-lqp-many="1" aria-label="One more">+</button></span></span>`}
/** 1D33 · what 1 USD (…) is in RM, for the quotations of this list that do not say it: typed once */
/* 1D34: the rate typed last (here, or in the newest quotation that has one), to use with one click — never put in by itself */
const FXK='bm.fx.last';
function lastFx(k){let x=null;try{const v=(JSON.parse(localStorage.getItem(FXK)||'{}')||{})[k];if(v&&v.v>0)x=v}catch(_){}
  for(const r of (S.data&&S.data.records)||[]){const l=(r.lines||[]).find(l=>l.currency===k&&Number(l.fx)>0),at=String(r.quoteDate||'').slice(0,10)||localDay(r.createdAt);if(l&&at&&at<=today()&&(!x||at>x.at))x={v:Number(l.fx),at}}
  return x}
function keepFx(k,v){try{const m=JSON.parse(localStorage.getItem(FXK)||'{}')||{};m[k]={v:Number(v),at:today()};localStorage.setItem(FXK,JSON.stringify(m))}catch(_){}}
function fxBar(W){const ks=[...new Set(W.flatMap(w=>w.ask||[]))];if(!ks.length)return '';const need=ks.some(k=>!S.fx[k]);
  return `<div class="lqp-fxbar${need?' need':''}">${ks.map(k=>`<label><span>${CU()&&CU().per(k)?`RM 1 = ${esc(k)}`:`1 ${esc(k)} = RM`}</span><input id="lqpFx-${esc(k)}" data-lqp-fx="${esc(k)}" inputmode="decimal" autocomplete="off" value="${esc(S.fx[k]?showFx(k,S.fx[k]):'')}" placeholder="${esc(CU()?CU().eg(k).replace('e.g. ',''):'4.45')}"></label>${!S.fx[k]&&lastFx(k)?`<button type="button" class="lqp-fxuse" data-lqp-fxuse="${esc(k)}" title="The rate used last">Use ${esc(showFx(k,lastFx(k).v))} <small>${esc(day(lastFx(k).at))}</small></button>`:''}`).join('')}<span>${need?'Some quotations are in '+esc(ks.filter(k=>!S.fx[k]).join(' and '))+'. Type the exchange rate to compare them. Without it their price stays open in the job.':'The rate you typed is used for the quotations that do not say one.'}</span></div>`}
function wholeHtml(){const W=wholeRows();if(!W.length)return '';const cg=jobCargo();const said=cargoWords();
  const live=W.filter(w=>RANK[w.st]===0&&w.e.total>0&&!w.off&&!w.lacks.length&&!w.far);
  // 1D26: without the CBM of the job each LCL paper is for its own cargo: the one for the smaller cargo is not "Lowest"
  const alike=cg||!live.some(w=>measured(w.v))||new Set(live.map(w=>{const c=QC().cargoOf(w.v);return [c.cbm||0,c.kg||0].join()})).size<2;const lo=live.length>1&&alike?Math.min(...live.map(w=>w.e.total)):null;
  const byKind=S.wholeBy!=='fee';
  return `<div class="lqp-whole"><div class="lqp-wh"><span class="lqp-lab">Quotations ${esc(routeWords())} <i>— tick the suppliers to compare: they become the job's columns</i></span>
   <span class="lqp-seg sm" role="group" aria-label="How their fees go into the job"><button type="button" data-lqp-wby="kind" aria-pressed="${byKind}" title="One row for each kind of fee — freight, port & handling, customs & documents, delivery, other — each supplier's own fees added up: easy to compare when they list different fees">By kind of fee</button><button type="button" data-lqp-wby="fee" aria-pressed="${!byKind}" title="Every fee on its own row (the same fee of each supplier on one row)">Every fee</button></span></div>${loadBar()}${airBar(W)}${fxBar(W)}
   ${cg||!W.some(w=>measured(w.v))?'':`<p class="lqp-warn">Type the CBM and the weight in step 1 to compare them for this job — until then ${said?'each quotation’s own CBM and weight are used':'each is shown for the cargo it was quoted for'}.</p>`}
   <div class="lqp-scroll"><table class="lqp-table lqp-wtable"><thead><tr><th class="lqp-tick"><span class="sr">Use</span></th><th scope="col">Supplier</th><th scope="col">For</th><th scope="col" class="num">${said?'For this job':'For the cargo quoted'}<small>${esc(said)}</small></th><th scope="col">Fees</th><th scope="col">Validity</th><th></th></tr></thead><tbody>
   ${W.map(w=>{const r=w.r,on=S.whole.has(r.id),low=lo!=null&&RANK[w.st]===0&&!w.off&&!w.far&&!w.lacks.length&&Math.abs(w.e.total-lo)<0.005,also=w.loads.filter(k=>!partsOf(w.load).includes(k));const c=r.cargo||{};
     return `<tr class="${on?'on':''}${RANK[w.st]===0?'':' stale'}"><td class="lqp-tick"><input type="checkbox" data-lqp-whole="${esc(r.id)}" ${on?'checked':''} aria-label="Use ${esc(r.supplier)}'s quotation ${esc(r.recordNo)}"></td>
      <th scope="row"><span class="lqp-sname">${esc(r.supplier)}${low?`<em class="lqp-low${w.gap&&w.gap.length?' part':''}">${w.gap&&w.gap.length?'Lowest, fewer fees':'Lowest'}</em>`:''}${twinNo(r)?`<em class="lqp-has" title="The same quotation is saved twice in Quote Data">Same as ${esc(twinNo(r))}</em>`:''}${w.pj?`<em class="lqp-has" title="Its project number is the one of this job">This project</em>`:normTxt(r.project)&&!S.find&&!S.any?`<em class="lqp-has" title="The project it was quoted for">${esc(window.BMProject?window.BMProject.shown(r.project):normTxt(r.project))}</em>`:''}${w.has.length?`<em class="lqp-has" title="This quotation has a rate for it">Has ${esc(w.has.join(', '))}</em>`:''}</span><span class="lqp-srcs"><span>${esc(r.recordNo)}</span>${r.quoteRef?' · '+esc(r.quoteRef):''}${otherWords(r)?`<span class="lqp-route" title="This quotation's own route">${esc(normTxt(r.origin))} → ${esc(normTxt(r.destination))}</span>`:''}</span></th>
      <td>${w.load&&w.load!=='OTHER'?`${esc(QC().loadName(w.load,true))}${w.off?'<small class="lqp-gap">not what the job ships</small>':w.lacks.length?`<small class="lqp-gap">no price for ${esc(w.lacks.map(k=>QC().loadName(k)).join(', '))}</small>`:''}${also.length?`<small>also ${esc(also.map(k=>QC().loadName(k)).join(', '))}</small>`:''}<small>${esc([r.direction,r.term].filter(Boolean).join(', '))}</small>`:`${esc([r.mode,r.direction].filter(Boolean).join(' · ')||'—')}${r.term?`<small>${esc(r.term)}</small>`:''}`}</td>
      <td class="num lqp-tot">${w.e.total?'RM '+money(w.e.total):'—'}${(w.ask||[]).length?(w.ask.every(k=>S.fx[k])?`<small>${esc(w.ask.map(k=>CU()&&CU().per(k)?CU().words(k,S.fx[k]):k+' at '+S.fx[k]).join(', '))}</small>`:`<small class="lqp-gap">needs the ${esc(w.ask.filter(k=>!S.fx[k]).join(', '))} rate, type it above</small>`):''}${w.e.sst?`<small>incl. SST RM ${money(w.e.sst)}</small>`:''}${paperOf(r)?`<small class="lqp-gap" title="${esc((r.slips||[]).map(k=>k.say).join(' '))}">their paper: RM ${money(paperOf(r))}, added up wrong. Ask before you choose it</small>`:''}${w.own&&(c.cbm||c.kg)?`<small>${esc([c.cbm?c.cbm+' CBM':'',c.kg?c.kg+' kg':''].filter(Boolean).join(' · '))}</small>`:''}</td>
      <td>${(w.v.lines||[]).length} fee${(w.v.lines||[]).length===1?'':'s'}${w.open?`<small>+ ${w.open} if incurred</small>`:''}${w.alt?`<small>${w.alt} alternative${w.alt===1?'':'s'}</small>`:''}${w.disc?`<small>with a discount</small>`:''}${w.gap&&w.gap.length?`<small class="lqp-gap">no price for ${esc(w.gap.map(k=>(QC().BUCKETS.find(b=>b[0]===k)||['',k])[1]).join(', '))}</small>`:''}</td>
      <td>${stateChip({state:w.st,validUntil:r.validUntil,validFrom:r.validFrom})}${revTag({src:'qr',rec:r})}</td>
      <td class="lqp-rvb"><button type="button" class="qt-link" data-lqp-openq="${esc('qr:'+paperId(r.id))}">Open ↗</button>${(r.files||[]).length?`<a class="qt-link" href="/api/quote-records/files/record/${esc(paperId(r.id))}/${r.files[0].sha}" target="_blank" rel="noopener" title="${esc(r.files[0].name)}">View document</a>`:''}</td></tr>`}).join('')}</tbody></table></div></div>`}
/** the fees of the ticked whole quotations, one row per fee across the suppliers */
/* 1D60 (asked) · the fees the user moved to another row (fee_moves.js): the table of Start a job and the job itself have them there */
let MV=[];const mvOf=by=>window.BMFeeMoves?MV.filter(m=>m.by===by):[];
function wholeChosen(){const W=wholeLaid(),FM=window.BMFeeMoves;if(!FM||!W.cells.size)return W;const sup=new Map(W.recs.map(r=>[r.id,normSup(r.supplier)])),list=[...W.cells].map(([k,c])=>({s:sup.get(k.slice(0,k.lastIndexOf('|'+c.typeKey)))||'',rid:k.slice(0,k.lastIndexOf('|'+c.typeKey)),c})),types=FM.arrange(W.types,list,mvOf(S.wholeBy==='fee'?'fee':'kind'));
  return {...W,types,cells:new Map(list.map(x=>[x.rid+'|'+x.c.typeKey,x.c]))}}
function wholeLaid(){const seen=new Set();   // one quotation a supplier (the valid, lowest first)
  const recs=wholeRows().filter(w=>S.whole.has(w.r.id)).filter(w=>{const k=normSup(w.r.supplier);if(seen.has(k))return false;seen.add(k);return true}).map(w=>w.v);   // 1D22: with the fees of the job's load
  if(!recs.length)return {types:[],cells:new Map(),recs:[],disc:new Map()};
  const gap=gapKinds(recs);
  // 1D33: a price in USD without its rate is a price still to come, not a fee the supplier does not charge: the freight was left out of the job
  // and the supplier read "every fee priced"
  const open=new Map();for(const r of recs)for(const l of r.lines||[])if(QC()&&QC().noFx({lines:[l]}).length){const k=QC().bucketOf(l,r);(open.get(r.id)||open.set(r.id,new Set()).get(r.id)).add(k);gap.set(r.id,[...new Set([...(gap.get(r.id)||[]),k])])}
  if(S.wholeBy!=='fee')return {...wholeByKind(recs,open),gap};
  const cg=jobCargo();const groups=[],cells=new Map(),disc=new Map();
  // 1D51: two lorries (or two containers) of one quotation never share a row, whatever the names
  const KR=QC()&&QC().kindRows?QC().kindRows(recs.map(r=>({rec:r,lines:(r.lines||[]).filter(l=>!l.cond&&!l.alt)}))):null,rowInfo=KR?new Map(KR.rows.map(x=>[x.id,x])):null,two=loadNow().includes('+')||!!(KR&&KR.split.size),sizeIn=l=>{const x=KR&&rowInfo.get(KR.of.get(l));return x&&x.size||''};
  // 1D46: whose line is whose, all the suppliers looked at together (fee_types.js)
  const FT=window.BMFeeTypes,asks=(r,est)=>(r.lines||[]).filter(l=>!(l.cond||l.alt||!(l.rate>0))&&!(String(l.uom||'').toUpperCase()==='%'&&!est.has(l)));
  const pctOf=(r,cargo)=>{const est=QC()?QC().estimate(r,cargo):null,M=new Map();if(est)for(const sec of est.sections)for(const row of sec.rows)if(String(row.line.uom||'').toUpperCase()==='%'&&row.counted)M.set(row.line,row.amount);return M};
  const unitOf=l=>{const u=String(l.uom||'TRIP').toUpperCase();return u==='SHPT'||u==='BL'?'SET':u},sizeOf=l=>sizeIn(l)||(loadNow().includes('+')?(QC().boxesOf(l).join('/')||QC().vehicleOf(l,'LORRY')):''),rowOf=new Map();
  if(FT&&FT.align){const L=recs.map(r=>asks(r,pctOf(r,cargoFor(r)))),A=FT.align(L.map(x=>x.map(l=>({name:normTxt(l.type),unit:unitOf(l),size:sizeOf(l)}))));L.forEach((x,i)=>x.forEach((l,j)=>rowOf.set(l,A.of[i][j])));A.rows.forEach((g,n)=>rowOf.set('name'+n,FT.clearest(g.names)))}
  for(const r of recs){const cargo=cargoFor(r);const used=new Set();
    discountOf(r,cargo,disc);
    // 1C87: a percentage ("BAF 12% of the ocean freight") comes in as what it comes to for this cargo
    const pctAmt=pctOf(r,cargo);
    const whole=S.data.records.find(x=>x.id===r.id)||r;
    (r.lines||[]).forEach(l=>{if(l.cond||l.alt||!(l.rate>0))return;const i=lineAt(whole,l);const u=String(l.uom||'TRIP').toUpperCase();if(u==='%'&&!pctAmt.has(l))return;   // a discount (below 0): the supplier's discount
      const fam=famOf(l.type);const key=rowOf.has(l)?'R:'+rowOf.get(l):(fam?'F:'+fam:'T:'+normTxt(l.type).toUpperCase())+'|'+(u==='SHPT'||u==='BL'?'SET':u)+(two?'|'+sizeOf(l):'');   // 1D21: "per B/L", "per shipment" and "per set" are one of each in the job: one row
      // the same kind of fee of another supplier, not taken yet for this one; else a new row
      let g=groups.find(x=>x.key===key&&!x.sups.has(r.id));if(!g){g={key,id:'W:'+groups.length,label:rowOf.get('name'+rowOf.get(l))||normTxt(l.type),section:normTxt(l.section)||'Charges',uom:u,fkind:QC()?QC().bucketOf(l,r):'',size:sizeIn(l),dqty:u==='%'?'1':jobQty(u,l,r),sups:new Set()};groups.push(g)}
      g.sups.add(r.id);used.add(g.id);
      const fx=l.currency&&l.currency!=='MYR'?(Number(l.fx)||0):1;if(!fx)return;
      const q=QC()?QC().qty(l,cargo,r):1;let rate=Math.round(l.rate*fx*100)/100,qty=q==null?1:q,uom=u==='SHPT'?'SET':u==='BL'?'SET':u;
      const OFW={freight:'of the freight',all:'of all the fees'};let quoted=fx!==1?`${l.currency} ${money(l.rate)} / ${QC().unitWord(u)} ${atFx(l.currency,fx)}`:'';
      if(u==='%'){rate=pctAmt.get(l);qty=1;uom='LOT';quoted=`${l.rate}% ${OFW[QC().pctOn(l)]||''}`.trim()}
      let isMin=false;const minAmt=(Number(l.min)||0)*fx;if(minAmt&&rate*qty<minAmt){rate=Math.round(minAmt*100)/100;qty=1;uom='SET';isMin=true;   // the minimum charge applies
        quoted=`${fx!==1?l.currency+' ':''}${money(l.rate)} / ${QC().unitWord(u)}, minimum ${fx!==1?l.currency+' ':''}${money(Number(l.min))}${fx!==1?' '+atFx(l.currency,fx):''}`}
      // 1D41: a small rate in rupiah (IDR 350 per kg = RM 0.0946) loses too much as RM 0.09: the fee comes in as its amount
      else if(fx!==1&&u!=='%'){const x=Math.round(l.rate*fx*qty*100)/100;if(Math.abs(Math.round(rate*qty*100)/100-x)>Math.max(.5,Math.abs(x)*.002)){rate=x;qty=1;uom='LOT'}}
      // 1C87: the quote's rate is the rate as it went into the job (in ringgit); what the quotation says, when not that, with it
      cells.set(r.id+'|'+g.id,{typeKey:g.id,rate,qty,uom,sst:l.sst?r6(rate*qty*sstR(r)/100):0,quote:{src:'qr',id:paperId(r.id),lineId:String(i),ref:r.recordNo||'Quote record',where:'Quote records',vehicle:normTxt(l.type),rate,per:uom,lorries:1,sst:l.sst?sstR(r):0,
        validUntil:r.validUntil||'',state:r.state==='Valid'?'valid':'expired',route:`${normTxt(r.origin)} → ${normTxt(r.destination)}`,at:today(),...(fx!==1?{currency:l.currency,fx}:{}),...(isMin?{min:true}:{}),...(quoted?{quoted}:{})}})})}
  // 1D51: a supplier with a price for the 40ft and none for the low loader: that row waits for its price
  const openKeys=new Map();if(KR){const of=id=>{const x=rowInfo.get(id);return groups.filter(g=>g.fkind===x.kind&&g.size===x.size).sort((a,b)=>b.sups.size-a.sups.size)};recs.forEach((r,n)=>{for(const x of QC().lackingRows(KR,n,recs.length,(i,id)=>of(id).some(g=>g.sups.has(recs[i].id)))){const g=of(x.id)[0];if(g)(openKeys.get(r.id)||openKeys.set(r.id,new Set()).get(r.id)).add(g.id)}})}
  const cgText=cg?[cg.cbm?cg.cbm+' CBM':'',cg.kg?cg.kg+' kg':''].filter(Boolean).join(' · '):'the cargo quoted';
  const types=groups.map(g=>({key:g.id,label:g.label,kind:'quote',fkind:g.fkind,n:1,name:g.label,section:g.section,
    explain:`${g.uom==='%'?'a percentage, as it comes to':'per '+(QC()?QC().unitWord(g.uom):g.uom.toLowerCase())}${/^(CBM|W\/M|KG|TON|%)$/.test(g.uom)?' · '+cgText:''} — from the quotations of the route`,
    dqty:g.dqty,duom:g.uom==='SHPT'||g.uom==='BL'?'SET':g.uom==='%'?'LOT':g.uom}));
  return {types,cells,recs,disc,gap,openKeys}}
/** 1D27 · the SST of each fee is kept whole and rounded once, on the total, as Quote Data does: rounded fee by fee the job was one sen away */
const r6=x=>Math.round(x*1e6)/1e6;
/** 1C87 · a quotation's discount ("Less: special discount (100.00)"): taken off the supplier's total in the job, with the
 *  SST it takes off — the job has no fee below zero */
function discountOf(r,cargo,disc){const C0=QC();if(!C0)return;
  for(const l of r.lines||[]){if(l.cond||l.alt||!(Number(l.rate)<0))continue;const a=C0.amount(l,cargo,false,r);if(a==null||!(a<0))continue;
    const d=disc.get(r.id)||{amount:0,sst:0,fees:[]};d.amount=Math.round((d.amount-a)*100)/100;
    if(l.sst)d.sst=r6(d.sst+a*sstR(r)/100);d.fees.push(normTxt(l.type));disc.set(r.id,d)}}

/** 1C85 · by kind of fee: one row per kind (freight & surcharges, port & handling, customs & documents, delivery &
 *  haulage, other), each supplier's own fees of that kind added up (for this job's cargo, minimums applied) — the fees
 *  in it named with the rate; a kind a supplier has no fee of is N/A for it */
function wholeByKind(recs,open){const cg=jobCargo();const C0=QC();const cells=new Map(),seen=new Set(),disc=new Map();
  // 1D51: a kind of fee is one row, but two lorries or two container sizes in it are two (quote_record_calc.js kindRows)
  const est=new Map(recs.map(r=>[r,C0?C0.estimate(r,cargoFor(r)):{sections:[]}])),yet=r=>(r.lines||[]).filter(l=>!l.cond&&!l.alt&&C0.noFx({lines:[l]}).length);
  const KR=C0?C0.kindRows(recs.map(r=>({rec:r,lines:[...new Set([...est.get(r).sections.flatMap(s=>s.rows).filter(x=>x.counted&&!(Number(x.line.rate)<0)).map(x=>x.line),...yet(r)])]}))):{of:new Map(),rows:[]};
  for(const r of recs){const cargo=cargoFor(r);const e=est.get(r);discountOf(r,cargo,disc);
    for(const sec of e.sections)for(const row of sec.rows){if(!row.counted||Number(row.line.rate)<0)continue;
      const id=KR.of.get(row.line);if(!id)continue;const c=cells.get(r.id+'|'+id)||{typeKey:id,rate:0,qty:1,uom:'LOT',sst:0,fees:[],quote:{src:'qr',id:paperId(r.id),lineId:'',ref:r.recordNo||'Quote record',where:'Quote records',vehicle:'',rate:0,per:'LOT',lorries:1,
        validUntil:r.validUntil||'',state:r.state==='Valid'?'valid':'expired',route:`${normTxt(r.origin)} → ${normTxt(r.destination)}`,at:today()}};
      c.rate=Math.round((c.rate+row.amount)*100)/100;if(row.line.sst)c.sst=r6(c.sst+row.amount*sstR(r)/100);
      // 1D30: the fees themselves are kept with the price: the invoice is compared with them, the work order lists them
      {const q=Number(row.qty)>0?Number(row.qty):1,rt=Math.round(row.amount/q*1e4)/1e4;(c.quote.parts=c.quote.parts||[]).push({d:normTxt(row.line.type).slice(0,200),a:Math.round(row.amount*100)/100,r:Math.abs(rt*q-row.amount)<.006?rt:Math.round(row.amount*100)/100,q:Math.abs(rt*q-row.amount)<.006?q:1,u:String(row.line.uom||''),s:row.line.sst?sstR(r):0});const k=window.BMSstFollow&&BMSstFollow.ofParts(c.quote.parts);if(k){c.quote.sst=k.pct;if(k.mix)c.quote.sstMix=k.mix;else delete c.quote.sstMix}}
      c.fees.push(`${normTxt(row.line.type)} ${money(row.amount)}`);c.quote.rate=c.rate;c.quote.vehicle=c.fees.join(' · ').slice(0,300);
      cells.set(r.id+'|'+id,c);seen.add(id)}}
  const openKeys=new Map(),wait=(r,id)=>(openKeys.get(r.id)||openKeys.set(r.id,new Set()).get(r.id)).add(id);
  if(open&&open.size)for(const r of recs)for(const l of yet(r)){const id=KR.of.get(l);if(id){seen.add(id);cells.delete(r.id+'|'+id);wait(r,id)}}   // 1D33
  // a supplier with a price for the 40ft and none for the low loader has no price yet for it: it is not "free", and its total is not the lowest
  if(C0)recs.forEach((r,n)=>{for(const x of C0.lackingRows(KR,n,recs.length,(i,id)=>cells.has(recs[i].id+'|'+id)))wait(r,x.id)});
  const cgw=cargoWords();
  const types=KR.rows.filter(x=>seen.has(x.id)).map(({id,kind:k,label,split,size})=>({key:id,label,rest:split&&!size,kind:'quote',fkind:k,n:1,name:label,section:'From the quotations',
    explain:'each supplier\'s own '+label.toLowerCase()+' added up'+(cgw?' for '+cgw:' (for the cargo each quoted)')+' — which fees: the QR mark on each rate',dqty:'1',duom:'LOT'}));
  return {types,cells,recs,disc,openKeys}}

/** the route as it stands, in words */
function routeWords(){const o=normTxt(ctx().origin),d=normTxt(ctx().destination),who=normTxt(ctx().project||ctx().site||ctx().customer);return S.find?`found for “${normTxt(S.find)}”`:S.any?'on any route':o&&d?`for ${o} → ${d}`:o&&who&&!S.types.size?`for ${who}`:o?`from ${o}`:d?`to ${d}`:who?`for ${who}`:''}

/* ── drawing ── */
const stateChip=o=>{if(!o)return '';const d=daysTo(o.validUntil);
  if(o.state==='withdrawn')return '<span class="lqp-st bad">Withdrawn</span>';
  if(o.state==='expired')return `<span class="lqp-st bad" title="Ask the supplier for a new rate">Expired ${esc(day(o.validUntil))}</span>`;
  if(o.state==='future')return `<span class="lqp-st warn">From ${esc(day(o.validFrom))}</span>`;
  if(o.state==='soon')return `<span class="lqp-st warn">Ends ${d===0?'today':d===1?'tomorrow':'in '+d+' days'}</span>`;
  return o.validUntil?`<span class="lqp-st ok">Valid to ${esc(day(o.validUntil))}</span>`:'<span class="lqp-st ok">Valid</span>'};
const perWord=p=>({Trip:'trip',Day:'day',Hour:'hour',Ton:'ton',Month:'month',Lot:'lot',CBM:'CBM','W/M':'W/M',KG:'kg',Cont:'container',Unit:'unit',Set:'set'}[p]||String(p||'trip').toLowerCase());
const offerLine=o=>`RM ${money(o.rate)} / ${perWord(o.per)} · ${o.vehicle}${o.any?' · any route':S.any?` · ${o.from} → ${o.to}`:''} · ${o.ref}${o.validUntil?' · '+(RANK[o.state]>=2?'expired ':'to ')+day(o.validUntil):''}`;
const RV=()=>window.BMReview;
const revTag=s=>'';   // 1C85: quote records are not reviewed any more
const revTagOld=s=>{const B=RV();if(!B||!s||s.src!=='qr')return '';const rec=s.rec||s;return B.list(rec).length?B.badge(rec):'<span class="lqp-st warn" title="Nobody has reviewed this quote yet">Not reviewed</span>'};
const NOUN={lorry:['lorry','lorries'],vessel:['vessel','vessels'],container:['container','containers'],lcl:['shipment','shipments'],air:['shipment','shipments'],courier:['parcel','parcels'],service:['unit','units'],any:['unit','units']};
const noun=(k,n)=>(NOUN[k]||NOUN.any)[n===1?0:1];
function html(){const c=ctx();
  if(!S.data){if(!S.loading&&!S.err)load().then(paint,e=>{S.err=e.message;paint()});return `<p class="lqp-wait">${S.err?esc(S.err):'Reading the quotes of this route…'}</p>`}
  const route=routeOk()?`${esc(c.origin)} → ${esc(c.destination)}`:partOk()?esc(routeWords()):'';const mine=!route&&!S.any&&!S.find&&S.data.records.some(r=>r.state!=='Withdrawn'&&(ofProject(r)||forJob(r))),shown=!!(route||S.any||S.find||S.whole.size||mine);
  const T=typesHere(),main=T.filter(t=>mainKind(t.kind)||S.types.has(t.key)),other=T.filter(t=>!main.includes(t));
  const chip=t=>{const on=S.types.get(t.key);
    return `<span class="lqp-type${on?' on':''}"><button type="button" class="qt-chip${on?' on':''}" data-lqp-type="${esc(t.key)}" title="${t.count?`${t.sups.size} supplier${t.sups.size===1?'':'s'} quoted it on ${S.any?'any route':'this route'} — tap to compare their rates`:'Typed — no quote of exactly this yet; the quotes that fit it are shown'}">${esc(t.label)}${t.count?`<small>${t.sups.size}</small>`:'<small>typed</small>'}</button>${on?`<span class="lqp-n" role="group" aria-label="How many ${esc(t.label)}"><button type="button" data-lqp-n="${esc(t.key)}" data-d="-1" aria-label="One less">−</button><b>${on.n} ${noun(t.kind,on.n)}</b><button type="button" data-lqp-n="${esc(t.key)}" data-d="1" aria-label="One more">+</button></span>`:''}</span>`};
  const what={any:'Items',lorry:'Lorry types',vessel:'Vessels and barges',container:'Containers',lcl:'LCL rates',air:'Air freight rates',courier:'Courier rates'}[kind()];
  const head=`<div class="lqp-bar">
    ${usesBasis()?`<span class="lqp-seg" role="group" aria-label="Rates by"><button type="button" data-lqp-basis="Trip" aria-pressed="${S.basis==='Trip'}">By trip</button><button type="button" data-lqp-basis="Day" aria-pressed="${S.basis==='Day'}">By day</button></span>
    <label class="lqp-num">Trips<input id="lqpTrips" inputmode="numeric" value="${esc(c.trips||'')}" placeholder="1" aria-label="Number of trips"></label>
    ${S.basis==='Day'?`<label class="lqp-num">Days<input id="lqpDays" inputmode="decimal" value="${esc(S.days)}" placeholder="1" aria-label="Number of days"></label>`:''}`:''}
    <span class="lqp-seg sm" role="group" aria-label="Which routes"><button type="button" data-lqp-any="0" aria-pressed="${!S.any}" ${routeOk()?'':'disabled'}>This route</button><button type="button" data-lqp-any="1" aria-pressed="${S.any}">Any route</button></span></div>`;
  // 1C85: the whole quotations of the route first; the rates of single items (a lorry, a barge …, from the hauliers'
  // rate cards too) only for what is typed in "What are you quoting?" — no list of every fee quoted
  const R=shown&&S.types.size?rows():[];const W=shown?wholeRows():[];
  const cards=shown?offersHere().filter(o=>o.src==='lq').length:0;
  const typed=[...S.types.values()];
  const tchip=t=>{const fit=offersHere().filter(o=>fits(t,o)>=50);return chip({...t,count:fit.length,sups:new Set(fit.map(o=>normSup(o.supplier)))})};
  const nq=S.data.records.length+new Set(S.data.offers.filter(o=>o.src==='lq').map(o=>o.sid)).size;
  // 1D14: looked for by a few letters — the hauliers' rates found, to use straight away
  const hits=S.find?offersHere().filter(o=>o.src==='lq'&&!S.types.has(o.key)&&found(offText(o))).sort((a,b)=>(RANK[a.state]-RANK[b.state])||a.rate-b.rate):[];
  const find=`<div class="lqp-find"><label for="lqpFind">Find a quote</label><input id="lqpFind" type="search" value="${esc(S.find)}" placeholder="A few letters: supplier, place, item or QR no. — e.g. trai · cn · low loader, port klang" autocomplete="off" spellcheck="false">${S.find?`<button type="button" class="qt-link" data-lqp-clear>Clear</button>`:''}<small>${S.find?`${W.length+hits.length} found in ${nq} quotes, any route`:`${nq} quotes kept`}</small></div>`;
  const hitHtml=hits.length?`<div class="lqp-hits"><span class="lqp-lab">Hauliers’ rates found <i>— “+ Use” adds the item to the job and compares every supplier's rate for it</i></span><table class="lqp-rv-lines"><tbody>${hits.slice(0,12).map(o=>`<tr class="${RANK[o.state]>=2?'stale':''}"><td><b>${esc(o.supplier)}</b> <small>${esc(o.ref)}</small></td><td>${esc(o.vehicle)}</td><td>${o.any?'any route':`${esc(o.from||'anywhere')} → ${esc(o.to||'anywhere')}`}</td><td class="num">RM ${money(o.rate)} <small>/ ${perWord(o.per)}</small></td><td>${stateChip(o)}${leftTag(o)}</td><td><button type="button" class="qt-link" data-lqp-use="${esc(o.uid)}">+ Use</button></td></tr>`).join('')}</tbody></table>${hits.length>12?`<small class="qt-muted">${hits.length-12} more — type more to narrow them down</small>`:''}</div>`:'';
  return `${find}${shown?'':'<p class="qt-muted lqp-hint">Type the project number or the destination in step 1. Every quotation kept for it shows here. Or find one by a few letters above.</p>'}
   ${shown?wholeHtml():''}
   ${typed.length?`<div class="lqp-types"><span class="lqp-lab">${esc(what)} typed in step 2 <i>— every supplier's rate for each</i></span>${typed.map(tchip).join('')}</div>${head}<div id="lqpTable">${tableHtml(R)}</div>`:''}
   ${hitHtml}${S.find&&!W.length&&!hits.length?`<p class="qt-muted lqp-none">No quote has “${esc(S.find)}”. Try fewer letters, or clear the box to see the quotes of the route.</p>`:''}
   ${!S.find&&shown&&!W.length&&!typed.length?(cards?`<p class="qt-muted lqp-none">No supplier quotation kept for ${route||'any route'} yet. ${cards} haulier rate${cards===1?'':'s'} in Lorry Quotes fit${cards===1?'s':''} it — type the lorry in step 2 (e.g. 20T, 10T x2) to compare them.</p>`
     :`<p class="qt-muted lqp-none">No quotation kept for ${route||'any route'} yet. Add the suppliers' quotations in <b>Quote Data › Quote records</b> — they come up here for every job on this route.${S.any?'':' Or look at “Any route”.'}</p>`):''}
   ${!S.find&&shown&&W.length&&!typed.length&&cards?`<p class="qt-muted lqp-hint">${cards} haulier rate${cards===1?'':'s'} in Lorry Quotes also fit${cards===1?'s':''} this route — type the lorry in step 2 to compare them.</p>`:''}
   ${S.data.partial?`<p class="lqp-warn">Some quotes could not be read: ${esc(S.data.partial)}</p>`:''}`}
function reviewHtml(r,cols){const B=RV();
  const blocks=r.srcs.map(s=>{const lines=r.offers.filter(o=>o.sid===s.src+':'+s.id);const rec=s.rec||s;
    return `<div class="lqp-rv"><div class="lqp-rv-top"><b>${esc(s.ref)}</b><span>${esc(s.where)}</span>${stateChip(s)}${revTag(s)}</div>
     <p class="lqp-rv-facts">${[s.quoteRef&&s.quoteRef!==s.ref?'Supplier quotation '+esc(s.quoteRef):'',s.quoteDate?'dated '+esc(day(s.quoteDate)):'',s.validFrom||s.validUntil?'valid '+(s.validFrom?esc(day(s.validFrom))+' – ':'to ')+esc(day(s.validUntil)):'',s.file?'file '+esc(s.file):'',s.sst?'SST '+s.sst+' %':'',s.by?'added by '+esc(s.by):''].filter(Boolean).join(' · ')}</p>
     ${s.notes?`<p class="lqp-rv-note">${esc(s.notes)}</p>`:''}
     <table class="lqp-rv-lines"><tbody>${lines.map(o=>`<tr><td>${esc(o.vehicle)}${o.any?' <small>any route</small>':''}</td><td class="num">RM ${money(o.rate)} <small>/ ${perWord(o.per)}</small></td><td>${S.types.has(o.key)?'<span class="lqp-st ok">In the job</span>':`<button type="button" class="qt-link" data-lqp-use="${esc(o.uid)}" title="Add ${esc(o.label)} to the job and compare every supplier's rate for it">+ Use</button>`}</td></tr>`).join('')}</tbody></table>
     <div class="lqp-rv-acts"><button type="button" class="qt-link" data-lqp-openq="${esc(s.src+':'+paperId(s.id))}">Open in ${esc(s.where)} ↗</button></div></div>`}).join('');
  return `<tr class="lqp-rvrow"><td colspan="${cols}">${blocks||'<p class="qt-muted">Nothing more to show.</p>'}</td></tr>`}
function tableHtml(R){R=R||rows();const types=[...S.types.values()];
  if(!R.length)return types.length?`<p class="qt-muted lqp-none">No supplier has quoted ${types.map(t=>esc(t.label)).join(' or ')} ${S.any?'on any route':'on this route'}${usesBasis()&&S.basis==='Day'?' by the day':''}. ${S.any?'':'Try “Any route”, or '}add the quote in Quote Data › Quote records.</p>`:'';
  const full=R.filter(r=>r.valid&&r.complete);const lo=types.length&&full.length>1?Math.min(...full.map(r=>r.total)):null;
  const unitNote=t=>{const c0=R.map(r=>r.cells.find(c=>c.t.key===t.key)).find(c=>c&&c.o);const per=c0?c0.o.per:((t.kind==='lorry'||t.kind==='vessel')?S.basis:'Unit');
    return per==='Trip'?`${trips()} trip${trips()===1?'':'s'} × ${t.n}`:per==='Day'?`${days()||1} day${(days()||1)===1?'':'s'} × ${t.n}`:per==='CBM'||per==='W/M'?(num(ctx().cbm)?`${num(ctx().cbm)} CBM`:`× ${t.n}`):per==='KG'?(num(ctx().weight)?`${num(ctx().weight)} kg`:`× ${t.n}`):`× ${t.n} ${noun(t.kind,t.n)}`};
  const cols=types.length?types.length+4:5;
  const sup=r=>`<th scope="row"><span class="lqp-sname">${esc(r.name)}${lo!=null&&r.valid&&r.complete&&Math.abs(r.total-lo)<0.005?'<em class="lqp-low">Lowest</em>':''}</span><span class="lqp-srcs">${r.srcs.map(s=>`<span title="${esc(s.where)}">${esc(s.ref)}</span>`).join(' · ')}</span>${revTag(r.srcs.find(s=>s.src==='qr'))}</th>`;
  const rvBtn=r=>`<td class="lqp-rvb"><button type="button" class="qt-link" data-lqp-open="${esc(r.key)}" aria-expanded="${S.open.has(r.key)}">${S.open.has(r.key)?'Close':'Review'}</button></td>`;
  const row=r=>{const on=S.on.has(r.key);
    const mid=types.length?r.cells.map(c=>{if(!c.o)return `<td class="lqp-c none">Not quoted</td>`;const o=c.o;
       const alt=c.all.length>1?`<select data-lqp-pick="${esc(r.key+'|'+c.t.key)}" aria-label="Which rate of ${esc(r.name)} for ${esc(c.t.label)}">${c.all.map(x=>`<option value="${esc(x.uid)}" ${x.uid===o.uid?'selected':''}>${esc(offerLine(x))}</option>`).join('')}</select>`:'';
       const unitBad=(c.t.kind==='lorry'||c.t.kind==='vessel')&&o.per!==S.basis;
       return `<td class="lqp-c${RANK[o.state]>=2?' old':''}"><b>RM ${money(o.rate)}<small>/ ${perWord(o.per)}</small></b><span>× ${c.qty} = RM ${money(c.amount)}</span>
        <i title="${esc(o.where+' '+o.ref+(o.note?' · '+o.note:''))}">${esc(o.vehicle)} · ${esc(o.ref)}${o.any?' · any route':''}</i>${stateChip(o)}${unitBad?`<span class="lqp-st warn">quoted per ${perWord(o.per)}</span>`:''}${o.avail&&o.avail!=='Available'?`<span class="lqp-st warn">${esc(o.avail)}</span>`:''}${leftTag(o,c.t.n)}${alt}</td>`}).join('')
       +`<td class="lqp-tot">${r.complete?`RM ${money(r.total)}`:`RM ${money(r.total)}<small>${r.cells.filter(c=>!c.o).length} not quoted</small>`}</td>`
      :`<td class="lqp-rates">${r.offers.slice().sort((a,b)=>(mainKind(b.kind)-mainKind(a.kind))||(RANK[a.state]-RANK[b.state])||a.rate-b.rate).slice(0,5).map(o=>`<span class="lqp-rate${mainKind(o.kind)?'':' dim'}${RANK[o.state]>=2?' old':''}">${esc(o.vehicle)} <b>RM ${money(o.rate)}</b><small>/ ${perWord(o.per)}</small></span>`).join('')}${r.offers.length>5?`<span class="lqp-more">+${r.offers.length-5} more</span>`:''}</td>
       <td class="lqp-val">${stateChip(r.srcs[0]||r.offers[0])}</td>`;
    return `<tr class="${on?'on':''}${r.valid?'':' stale'}"><td class="lqp-tick"><input type="checkbox" data-lqp-on="${esc(r.key)}" ${on?'checked':''} aria-label="Compare ${esc(r.name)}"></td>${sup(r)}${mid}${rvBtn(r)}</tr>${S.open.has(r.key)?reviewHtml(r,cols):''}`};
  const valid=R.filter(r=>r.valid),old=R.filter(r=>!r.valid);
  const n=ticked().length;
  return `<div class="lqp-scroll"><table class="lqp-table"><thead><tr><th class="lqp-tick"><span class="sr">Compare</span></th><th scope="col">Supplier</th>${types.length?types.map(t=>`<th scope="col">${esc(t.label)}<small>${unitNote(t)}</small></th>`).join('')+'<th scope="col">Total</th>':'<th scope="col">Rates quoted on this route</th><th scope="col">Validity</th>'}<th><span class="sr">Review</span></th></tr></thead>
   <tbody>${valid.length?`<tr class="lqp-grp"><td colspan="${cols}">Valid quotes · ${valid.length}</td></tr>`+valid.map(row).join(''):''}
   ${old.length?`<tr class="lqp-grp old"><td colspan="${cols}">Expired or not valid yet · ${old.length} — for reference, ask them for a new rate</td></tr>`+old.map(row).join(''):''}</tbody></table></div>
   ${ctx().dir==='Local'&&types.some(t=>t.kind==='lorry')&&n?'<p class="lqp-leg">These are the prices as quoted. The job adds SST 6% to a lorry; you can change it there.</p>':''}
   ${(()=>{const L=legSups();if(!L.size)return '';const names=R.filter(r=>L.has(r.key)).map(r=>r.name);return `<p class="lqp-leg" role="status"><b>Beside the comparison:</b> ${esc(names.join(', '))} quoted only the ${types.some(t=>t.kind==='vessel')?'vessel':'lorry'} — not a column next to the forwarders. Their rates go to <b>Lorry transport</b> under the worksheet; the lowest is counted in every forwarder's grand total (you can pick another there).</p>`})()}
   <p class="lqp-foot" role="status">${n&&legSups().size>=n?`<b>${n} haulier${n===1?'':'s'} ticked</b> — beside the comparison: the lowest is counted, the rates keep where they came from.`:n?`<b>${n-legSups().size} supplier${n-legSups().size===1?'':'s'} ticked</b> — the supplier columns of the job${types.length?'; their rates go into the fees and keep where they came from':' — tap the items above to bring their rates in too'}.`:'Tick the suppliers to compare — they become the supplier columns of the job. “Review” shows a supplier\'s quote in full.'}${R.length>MAX?` At most ${MAX}.`:''}</p>`}
function paint(){if(!S.host||!S.host.isConnected)return;const a=document.activeElement;const keep=a&&S.host.contains(a)&&a.id?{id:a.id,s:a.selectionStart,e:a.selectionEnd}:null;
  if(S.data)autoTick();S.host.innerHTML=html();
  if(keep){const i=document.getElementById(keep.id);if(i){i.focus();try{i.setSelectionRange(keep.s,keep.e)}catch(_){}}}}
function paintTable(){const t=S.host&&S.host.querySelector('#lqpTable');if(t)t.innerHTML=tableHtml();else paint()}
function notify(){try{ctx().onSuppliers&&ctx().onSuppliers(supNames())}catch(_){}try{ctx().onChange&&ctx().onChange()}catch(_){}}
function addType(o){if(!o||S.types.has(o.key))return;S.types.set(o.key,{key:o.key,label:o.label,spec:o.spec,kind:o.kind,n:1,typed:false});S.touched=true}

/* ── what the user does ── */
function bind(host){if(host._lqp)return;host._lqp=true;
  host.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b||!host.contains(b))return;const d=b.dataset;
    if(d.lqpType){const t=typesHere().find(x=>x.key===d.lqpType);if(S.types.has(d.lqpType))S.types.delete(d.lqpType);else if(t)S.types.set(t.key,{key:t.key,label:t.label,spec:t.spec,kind:t.kind,n:1,typed:false});S.touched=true;paint();notify();return}
    if(d.lqpN){const t=S.types.get(d.lqpN);if(t){t.n=Math.max(1,Math.min(20,(t.n||1)+(+d.d||0)));paint();notify()}return}
    if(d.lqpBasis){S.basis=d.lqpBasis==='Day'?'Day':'Trip';paint();notify();return}
    if(d.lqpClear!==undefined){S.find='';paint();document.getElementById('lqpFind')?.focus();return}
    if(d.lqpAny!==undefined){S.any=d.lqpAny==='1';paint();notify();return}
    if(d.lqpMany&&S.many){const n=Math.max(1,Math.min(999,S.many.n+Number(d.lqpMany)));if(S.many.what==='conts')S.n=n;else{try{ctx().onTrips&&ctx().onTrips(String(n))}catch(_){}S.ctx={...ctx(),trips:String(n)}}paint();host.querySelector(`[data-lqp-many="${d.lqpMany}"]`)?.focus();notify();return}   // 1D26
    if(d.lqpAir){S.airVol=d.lqpAir==='1';paint();notify();return}   // 1D34
    if(d.lqpFxuse){const x=lastFx(d.lqpFxuse);if(x){S.fx[d.lqpFxuse]=String(x.v);paint();notify();document.getElementById('lqpFx-'+d.lqpFxuse)?.focus()}return}
    if(d.lqpLoad){S.load=d.lqpLoad;paint();notify();return}   // 1D22
    if(d.lqpWby){S.wholeBy=d.lqpWby==='fee'?'fee':'kind';try{localStorage.setItem('bm.lqp.wby',S.wholeBy)}catch(_){}paint();notify();return}
    if(d.lqpOpen){if(S.open.has(d.lqpOpen))S.open.delete(d.lqpOpen);else S.open.add(d.lqpOpen);paintTable();return}
    if(d.lqpUse){const o=(S.data?.offers||[]).find(x=>x.uid===d.lqpUse);if(o){addType(o);if(!base0(o))S.kept.add(o.uid);if(ticked().length<MAX)S.on.add(normSup(o.supplier));S.autoDone=true;paint();notify()}return}
    if(d.lqpOpenq){try{ctx().openQuote&&ctx().openQuote(d.lqpOpenq)}catch(_){}return}
    if(d.lqpReview){const s=S.data.sources.get('qr:'+d.lqpReview);if(!s||!ctx().post)return;b.disabled=true;b.textContent='Saving…';
      try{const r=await ctx().post('/api/quote-records/'+encodeURIComponent(paperId(d.lqpReview))+'/review',{note:''});if(r&&r.record){s.rec=r.record;s.reviews=r.record.reviews||[]}try{ctx().toast&&ctx().toast('✓ Marked as reviewed — everyone can see it')}catch(_){}}
      catch(err){try{ctx().toast&&ctx().toast(err.message)}catch(_){}}
      paintTable();return}});
  host.addEventListener('keydown',e=>{if(e.target.id==='lqpFind'){if(e.key==='Escape'&&S.find){e.preventDefault();e.stopPropagation();S.find='';paint()}else if(e.key==='Enter')e.preventDefault()}});
  host.addEventListener('change',e=>{const t=e.target;
    if(t.matches('[data-lqp-fx]')){const k=t.dataset.lqpFx,v0=Number(String(t.value).replace(/[^\d.]/g,'')),v=v0>0&&CU()?CU().toFx(k,v0):v0;if(v>0&&v<1e5){S.fx[k]=String(v);keepFx(k,v)}else{delete S.fx[k];if(t.value.trim())try{ctx().toast&&ctx().toast(`Type the exchange rate: ${askFx(k)}`)}catch(_){}}paint();notify();return}   // 1D33
    if(t.matches('[data-lqp-on]')){const k=t.dataset.lqpOn;const row=rows().find(x=>x.key===k);if(row)for(const c of row.cells)if(c.o){if(t.checked&&!base0(c.o))S.kept.add(c.o.uid);else if(!t.checked)S.kept.delete(c.o.uid)}
      if(t.checked){if(ticked().length>=MAX){t.checked=false;try{ctx().toast&&ctx().toast(`Up to ${MAX} suppliers`)}catch(_){}return}S.on.add(k)}else S.on.delete(k);paintTable();notify();return}
    if(t.matches('[data-lqp-pick]')){S.pick.set(t.dataset.lqpPick,t.value);paintTable();notify();return}
    if(t.matches('[data-lqp-whole]')){const id=t.dataset.lqpWhole;if(t.checked){
        // 1C87: one quotation a supplier — another of the same supplier ticked before gives way (its fees are not mixed in)
        const W=S.data?wholeRows():[],me=W.find(w=>w.r.id===id),k=me?normSup(me.r.supplier):'';const other=W.filter(w=>w.r.id!==id&&S.whole.has(w.r.id)&&normSup(w.r.supplier)===k);
        if(!other.length&&S.whole.size>=MAX){t.checked=false;try{ctx().toast&&ctx().toast(`Up to ${MAX} suppliers`)}catch(_){}return}
        for(const w of other)S.whole.delete(w.r.id);S.whole.add(id);
        if(other.length)try{ctx().toast&&ctx().toast(`${normTxt(me.r.supplier)}: ${me.r.recordNo||'this quotation'} instead of ${other.map(w=>w.r.recordNo||'the other').join(', ')} — one quotation a supplier`)}catch(_){}}
      else S.whole.delete(id);S.autoDone=true;paint();notify();return}});
  host.addEventListener('input',e=>{const t=e.target;
    if(t.id==='lqpFind'){S.find=t.value;clearTimeout(bind._f);bind._f=setTimeout(paint,140);return}
    if(t.id==='lqpTrips'){try{ctx().onTrips&&ctx().onTrips(t.value)}catch(_){}S.ctx={...ctx(),trips:t.value};paintTable();return}
    if(t.id==='lqpDays'){S.days=t.value;paintTable();return}})}
function mount(host,c){S.host=host;S.ctx=c||{};bind(host);paint()}
function update(c){S.ctx={...ctx(),...(c||{})};paint()}

/* ── into the job ── */
const SECTION={lorry:'Lorry transport',vessel:'Vessel / barge',container:'Freight',lcl:'LCL freight',air:'Air freight',courier:'Courier',service:'Charges from the quotes'};
function ROWNAME(t){if(t.kind==='lorry'||!t.kind){try{return t.spec&&t.spec.known&&L().rowName?L().rowName(t.spec):'Transportation — '+t.label}catch(_){return 'Transportation — '+t.label}}
  if(t.kind==='vessel')return 'Vessel / barge — '+t.label;if(t.kind==='container')return 'Freight — '+t.label;return t.label}
/** what the job is made of: one fee per item and, per ticked supplier, its rate for each — with the quote it came from */
function chosen(){if(S.board){const kept=S.board;S.board=null;let O;try{O=chosen()}finally{S.board=kept}const B=kept.chosen();if(window.BMFeeMoves)B.types=BMFeeMoves.arrange(B.types,B.suppliers.flatMap(x=>x.cells.map(c=>({s:normSup(x.name),c}))),mvOf('lorry'));   // 1D47: the lorries ticked in the table first, then what was typed or ticked beside it
  const sups=B.suppliers.map(x=>({...x,cells:x.cells.slice()}));for(const x of O.suppliers){const y=sups.find(z=>normSup(z.name)===normSup(x.name));if(y){y.cells.push(...x.cells.filter(c=>c.rate!=null));y.sst=r6((y.sst||0)+(x.sst||0))}else sups.push(x)}
  return {...O,types:[...B.types,...O.types],suppliers:sups.slice(0,MAX),whole:[...(B.papers||[]),...O.whole]}}
 const types=[...S.types.values()];const W=S.data?wholeChosen():{types:[],cells:new Map(),recs:[]};
  // 1C89: the hauliers beside the comparison (legSups) are not columns: their lorry rates are the leg
  const legK=legSups();const R=ticked().filter(r=>!legK.has(r.key));
  const leg=[];for(const r of ticked()){if(!legK.has(r.key))continue;
    for(const c of r.cells){const name=ROWNAME(c.t);
      leg.push(c.o?{supplier:r.name,typeKey:c.t.key,kind:c.t.kind,name,label:c.t.label,rate:c.o.rate,qty:c.qty,uom:UOM[c.o.per]||String(c.o.per).toUpperCase(),
        quote:{src:c.o.src,id:paperId(c.o.id),lineId:c.o.lineId,ref:c.o.ref,where:c.o.where,vehicle:c.o.vehicle,rate:c.o.rate,per:c.o.per,lorries:c.t.n||1,validUntil:c.o.validUntil,state:c.o.state,route:c.o.any?'any route':`${c.o.from} → ${c.o.to}`,at:today()}}
       :{supplier:r.name,typeKey:c.t.key,kind:c.t.kind,name,label:c.t.label,rate:null,qty:0,uom:(c.t.kind==='lorry'||c.t.kind==='vessel')&&S.basis==='Day'?'DAY':'TRIP',quote:null})}}
  // a supplier whose whole quotation is taken keeps only its items that are not lines of that quotation (no fee twice)
  const wholeIds=new Set((W.recs||[]).map(x=>x.id));
  const base=chosenItems(types,R.map(r=>({...r,cells:r.cells.map(c=>c.o&&c.o.src==='qr'&&wholeIds.has(c.o.id)?{...c,o:null,dup:true}:c)})));
  // a lorry row only the hauliers beside the comparison priced is not a row of the comparison
  if(legK.size){const keep=new Set(base.suppliers.flatMap(sp=>sp.cells.filter(c=>c.rate!=null).map(c=>c.typeKey)));base.types=base.types.filter(t=>keep.has(t.key)||!leg.some(x=>x.typeKey===t.key))}
  // 1C85: the whole quotations' fees first (in their headings), then the items picked; a supplier in both keeps all its cells
  const sups=[];for(const r of W.recs||[]){const k=normSup(r.supplier);let sp=sups.find(x=>normSup(x.name)===k);if(!sp){sp={name:normTxt(r.supplier),cells:[]};sups.push(sp)}
    let took=false;
    for(const t of W.types){const c=W.cells.get(r.id+'|'+t.key);if(c&&!sp.cells.some(x=>x.typeKey===t.key&&x.rate!=null)){sp.cells.push(c);took=true;sp.sst=r6((sp.sst||0)+(c.sst||0))}}
    // 1C87: the quotation's discount comes off the supplier's total (and the SST on it) — once per quotation taken
    const d=W.disc&&W.disc.get(r.id);if(d&&(took||!W.types.length)){sp.discount=Math.round(((sp.discount||0)+d.amount)*100)/100;sp.sst=r6((sp.sst||0)+d.sst);sp.discountOf=[...(sp.discountOf||[]),...d.fees]}
    const ok=W.openKeys&&W.openKeys.get(r.id);if(ok)sp.openKeys=[...new Set([...(sp.openKeys||[]),...ok])];
    const gk=W.gap&&W.gap.get(r.id);if(gk&&gk.length)sp.gapKinds=[...new Set([...(sp.gapKinds||[]),...gk])]}
  for(const sp of base.suppliers){const o=sups.find(x=>normSup(x.name)===normSup(sp.name));if(o)o.cells.push(...sp.cells);else sups.push(sp)}
  return {...base,types:[...W.types,...base.types],suppliers:sups.slice(0,MAX),whole:(W.recs||[]).map(r=>r.recordNo),leg,equip:equipOf(W)}}
/** 1D26 · the containers the quotations were priced for, when the job says none: they are the job's equipment (it said "Not specified" beside the prices of 2 x 40HC) */
function equipOf(W){if(!(W.recs||[]).length||!S.many||S.many.what!=='conts')return null;const k=partsOf(loadNow());if(k.length!==1)return null;const t={'20FT':'20GP','40FT':'40GP'}[k[0]]||k[0];return [{type:t,qty:String(S.many.n)}]}
function chosenItems(types,R){
  return {basis:S.basis,trips:trips(),days:days(),route:{from:normTxt(ctx().origin),to:normTxt(ctx().destination)},
    types:types.map(t=>({key:t.key,label:t.label,kind:t.kind||'lorry',n:t.n||1,name:ROWNAME(t),section:SECTION[t.kind]||SECTION.lorry})),
    suppliers:R.map(r=>({name:r.name,cells:r.cells.map(c=>c.o?{typeKey:c.t.key,rate:c.o.rate,qty:c.qty,uom:UOM[c.o.per]||String(c.o.per).toUpperCase(),
      quote:{src:c.o.src,id:paperId(c.o.id),lineId:c.o.lineId,ref:c.o.ref,where:c.o.where,vehicle:c.o.vehicle,rate:c.o.rate,per:c.o.per,lorries:c.t.n||1,validUntil:c.o.validUntil,state:c.o.state,route:c.o.any?'any route':`${c.o.from} → ${c.o.to}`,at:today()}}:{typeKey:c.t.key,rate:null})}))}}
/** 1D14 · every item quoted (Quote records and Lorry Quotes), with how many suppliers — the suggestions of "Item quoted" */
function items(){const m=new Map();for(const o of S.data?S.data.offers:[]){if((!o.isVeh&&o.kind==='service')||(o.key.startsWith('T:')&&/\b(HAULAGE|DELIVERY|TRANSPORT|TRANSPORTATION|CHARGES?|FEES?|TO)\b/i.test(o.label)))continue;const k=o.key,x=m.get(k)||{label:o.label,words:new Set(),sups:new Set(),here:false};x.sups.add(normSup(o.supplier));x.words.add(o.vehicle);if(!x.here&&partOk()&&onRoute(o))x.here=true;m.set(k,x)}
  return [...m.values()].map(x=>({label:x.label,words:[...x.words].slice(0,12),n:x.sups.size,here:x.here}))}
/** 1D14 · every place a quote names, with how many quotes */
function places(){const m=new Map();const add=(p,side)=>{p=normTxt(p);if(!p)return;const k=p.toUpperCase(),x=m.get(k)||{name:p,o:0,d:0};x[side]++;m.set(k,x)};
  for(const r of S.data?S.data.records:[]){add(r.origin,'o');add(r.destination,'d')}for(const o of S.data?S.data.offers:[])if(o.src==='lq'&&!o.any){add(o.from,'o');add(o.to,'d')}return [...m.values()]}
const active=()=>S.types.size>0||S.whole.size>0||!!(S.board&&S.board.chosen().types.length);
/** 1D47 · the lorry table of a job by road (lorry_board.js, drawn by quotation_workbench.js): {chosen(), off(name)}; null when the job has none */
function setBoard(b,quiet){const had=!!S.board;S.board=b||null;if(b){S.whole=new Set();S.want=null;S.autoDone=true}if(!quiet||had!==!!b){paint();notify()}}
/** a supplier left out in the job's supplier list is unticked here too */
function untick(name){const k=normSup(name);if(S.board&&S.board.off)S.board.off(k);let ch=S.on.delete(k);for(const w of (S.data?wholeRows():[]))if(normSup(w.r.supplier)===k&&S.whole.delete(w.r.id))ch=true;if(ch)paint()}
/** 1C87: every supplier with a quote kept (Lorry Quotes and Quote records, any route) — listed to pick in Start a job */
function allSuppliers(){const m=new Map();for(const src of S.data&&S.data.sources?S.data.sources.values():[]){const n=normTxt(src.supplier);if(n&&!m.has(n.toUpperCase()))m.set(n.toUpperCase(),n)}return [...m.values()]}
/** 1D45 (asked) · the lorries the quotations of a job have a price for, the one the job takes, and what a quotation asks for it: one of its prices, not all of them */
function lorriesOf(recs){const C0=QC(),K=new Set();if(!C0||!C0.loads)return [];for(const r of recs)for(const k of C0.loads(r))if(/^LORRY /.test(k))K.add(k);return [...K].sort((a,b)=>C0.loadOrder(a)-C0.loadOrder(b)||(a<b?-1:1)).map(k=>({k,name:C0.loadName(k,true)}))}
function atLoad(r,k){const C0=QC();if(!k||!C0||!(C0.ownLoad?C0.ownLoad(r,k):C0.loads(r).includes(k)))return null;const e=C0.estimate(viewOf(r,k));return e&&e.total>0&&!e.noFx.length?e.total:null}
/** 1D48 · what these quotations would give the job, as wholeChosen makes it, for as many containers as the job has now. Nothing is ticked by it */
function preview(ids){if(!S.data)return null;const kept=[S.whole,S.want,S.many,S.n];wholeRows();if(S.many&&S.many.what==='conts')S.n=S.many.n;S.want=null;S.whole=new Set(ids);
  try{const W=wholeRows().filter(w=>S.whole.has(w.r.id)),C=wholeChosen(),R=W.map(w=>w.r);for(const w of W)w.short=[...(C.openKeys&&C.openKeys.get(w.r.id)||[])].map(k=>C.types.find(t=>t.key===k)).filter(t=>t&&!(w.ask||[]).length).map(t=>t.rest===undefined?t.label:t.label.replace(/^.*?, /,''));return {W,C,load:loadNow(),many:S.many,words:cargoWords(),bars:loadBar(R)+airBar(W)+fxBar(W),measured:!jobCargo()&&W.some(w=>measured(w.v))}}
  finally{[S.whole,S.want,S.many,S.n]=kept}}
/** what the job ships is something these quotations have a price for: an LCL paper alone is not looked at for a 40HC */
function fitLoad(ids){if(!S.data)return;const R=S.data.records.filter(r=>ids.includes(r.id)),L=loadList(R);if(L.length)S.load=loadNow(L)}
function setWhole(ids,drop){for(const i of drop||[])S.whole.delete(i);S.want=null;for(const i of ids)if(S.whole.size<MAX)S.whole.add(i);S.autoDone=true;paint();notify()}
/** the valid quotations of a project for one trip, the newest of each supplier, however many suppliers there are */
const boardPick=(j,J,ok)=>{const L=J.own.length?projectPick(j.project,j,99,ok):J.same.filter(x=>x.st==='valid'),seen=new Set();return L.filter(x=>{const k=normSup(x.r.supplier);if(seen.has(k))return false;seen.add(k);return true})};
/** 1D49 · those of the project that have ended, the newest of each supplier that has no valid one: to look at beside the valid ones, and to use all the same */
const boardOver=(J,had,goes)=>{const seen=new Set(had.map(x=>normSup(x.r.supplier)));return J.own.filter(x=>x.st!=='valid'&&goes(x.r)).filter(x=>{const k=normSup(x.r.supplier);if(seen.has(k))return false;seen.add(k);return true})};
function setLoad(k){S.load=k||'';S.touched=true;paint();notify()}
window.BMJobLorryPick={only,search,setMoves:L=>{MV=L||[]},preview,setWhole,fitLoad,boardPick,boardOver,jobWay,bind,rowsBy:()=>S.wholeBy==='fee'?'fee':'kind',wanted:()=>S.want||[],setBoard,notify,wantNow:()=>({load:S.load,ids:S.want||[]}),lineAt,paperId,sameWay,lorriesOf,atLoad,setLoad,loadOf:()=>S.load,take,jobRecs,jobPick,priced,records:()=>S.data?S.data.records:[],age:()=>S.data?Date.now()-S.data.at:0,normSup,MAX,paperOf,taken:id=>S.whole.has(id)||!!(S.want&&S.want.includes(id)),projectRecs,projectTrips,projectPick,twinNo,sameProject,want,items,places,setFind:t=>{S.find=String(t||'');paint()},reset,load,allSuppliers,setText,mount,update,chosen,active,rows,ticked,untick,legSups,KINDS,wholeRows,_test:{tickWanted,loadList,loadNow,wholeHtml,specOf,fits,perOf,samePlace,S,wholeChosen,legSups}};
})();
