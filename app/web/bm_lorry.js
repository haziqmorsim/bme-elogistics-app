/* BoilerMech 1C36 — vehicle types and their rates (lorries, trailers, low loaders, containers, cranes …).
   · parse(text) reads any way a vehicle is written:
       "20T 40ft", "40 ft, below 22T", "10 tonner", "3-ton lorry", "12m flatbed trailer", "prime mover + 40' trailer",
       "35T low loader 3-axle", "40HC container", "20' GP", "50T mobile crane", "lorry crane (HIAB) 10T",
       "10-wheeler", "box van 1T", "tipper", "5T forklift"
     → {kind, feet, tonnes, container, wheels, axles, label, known}
   · fit(want, offer): the same kind of vehicle (lorry / flatbed / trailer / prime mover are one family), the same
     length, it carries / lifts at least what was asked, the closest size first. 0 = cannot do it, 100 = exactly.
   · ratesFromText(text): every printed vehicle rate of a supplier quotation, with its unit (trip / day / hour);
     lines after an "Additional / Remarks / Pick up / Terms" heading are extras, never the main rate.
   · A vehicle written in words only ("Isuzu NPR", "open lorry") still works: it is matched by its words.
   Used by the Request page (trip_requests.js) and the quotation workbench; unit-tested in tests/test_v1c36_lorry.js. */
(function(root){
'use strict';
const num=s=>Number(String(s).replace(/,/g,''));
const FT=/(\d{1,2}(?:\.\d)?)\s*(?:-\s*)?(?:ft\b|feet\b|foot(?:ers?)?\b|fts\b|'(?!\s*s\b)|’|′)/i;
const MTR=/(?<![\d.])(\d{1,2}(?:\.\d)?)\s*(?:m|meter|metre|meters|metres)\b(?!\s*(?:3|³))/i;
const TN=/(?<![\w.])(\d{1,3}(?:\.\d)?)\s*(?:-\s*)?(?:t|ton|tons|tonne|tonnes|tonner|mt|tan)(?![a-z])/i;
const CONT=/(?<![\d.])(20|40|45)\s*(?:['’′]|ft\b|feet\b)?\s*-?\s*(gp|dc|dv|hc|hq|rf|reefer|ot|open\s*top|fr|flat\s*rack|iso\s*tank|tank|container|ctnr|cntr|box)\b/i;
const KINDS=[
 ['hiab',/\b(hiab|lorry\s*(?:with\s*)?crane|crane\s*lorry|boom\s*truck|truck\s*(?:mounted\s*)?crane|with\s*crane)\b/i,'lorry crane (HIAB)'],
 ['crane',/\b(mobile\s*crane|crawler\s*crane|rough\s*terrain\s*crane|all\s*terrain\s*crane|tower\s*crane|crane)\b/i,'crane'],
 ['forklift',/\bfork\s*-?\s*lift(?:er)?\b|\bforklift\b/i,'forklift'],
 ['lowloader',/\blow(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)s?\b|\blo\s*-\s*(?:loader|bed)\b|\bl\s*\/\s*loader\b|\bLL\b|\bmulti[\s-]*axle\b|\bmodular\s*trailer\b/i,'low loader'],
 ['container',/\bcontainers?\b|\bctnrs?\b|\bcntrs?\b|\bskeletal\b|\bskele\b/i,'container'],
 ['selfloader',/\bself\s*-?\s*loaders?\b|\btilt\s*-?\s*(?:tray|bed)s?\b|\bcar\s*carriers?\b/i,'self loader'],
 ['sideloader',/\bside\s*-?\s*(?:loader|lifter)s?\b/i,'side loader'],
 ['stepdeck',/\b(?:step|drop)\s*-?\s*decks?\b/i,'step deck trailer'],
 ['tanker',/\btanker\s*(?:lorry|truck)\b|\btank\s*(?:lorry|truck)\b/i,'tanker lorry'],
 ['boxvan',/\bbox\s*-?\s*van\b|\bpanel\s*van\b|\bclosed\s*(?:van|lorry|truck|body)\b/i,'box van'],
 ['curtain',/\bcurtain\s*-?\s*sider?\b/i,'curtain sider'],
 ['tipper',/\btipper\b|\bdump\s*truck\b/i,'tipper'],
 ['reefer',/\breefer\b|\brefrigerated\b|\bchiller\s*(?:lorry|truck)\b/i,'refrigerated'],
 ['primemover',/\bprime\s*-?\s*mover\b|\btractor\s*head\b|\bhaulier\b/i,'prime mover'],
 ['highfence',/\bhigh\s*-?\s*(?:fence[ds]?|side[ds]?|sided)\b|\bpagar\s*tinggi\b/i,'high fence lorry'],   // 1C59: a lorry with high side fences — not an open lorry
 ['platform',/\bplatforms?\b/i,'platform'],
 ['flatbed',/\bflat\s*-?\s*bed\b|\bflatbed\b|\bflat\s*deck\b|\bopen\s*(?:trailer|deck)\b/i,'flatbed'],
 ['trailer',/\b(?:semi[\s-]*)?trailer\b|\bextendable\b/i,'trailer'],
 ['van',/\bvan\b/i,'van'],
 ['lorry',/\blorr(?:y|ies)\b|\btrucks?\b|\btonner\b|\bwheeler\b|\bcargo\s*truck\b|\bopen\s*lorry\b/i,'lorry']
];
const KIND_LABEL=Object.fromEntries(KINDS.map(k=>[k[0],k[2]]));
// one family for road haulage: a 40ft lorry, a 40ft flatbed and a prime mover with a 40ft trailer do the same job
const ROAD=new Set(['lorry','flatbed','trailer','primemover','highfence','']);
const STOP=new Set(['the','and','of','a','for','to','from','with','per','trip','rate','rm','myr','price','charge','charges','transport','transportation','delivery','haulage','one','way','below','under','up','max','min','sdn','bhd']);
const words=s=>String(s||'').toLowerCase().replace(/[^a-z0-9 ]+/g,' ').split(/\s+/).filter(w=>w&&w.length>1&&!STOP.has(w)&&!/^\d+(t|ft|m)?$/.test(w));
function parse(text){
  const s=String(text||'');
  let kind='';for(const [k,re] of KINDS)if(re.test(s)){kind=k;break}
  const c=CONT.exec(s);let container='';
  if(c){const t=c[2].toLowerCase().replace(/\s+/g,'');const code={gp:'GP',dc:'GP',dv:'GP',box:'GP',container:'',ctnr:'',cntr:'',hc:'HC',hq:'HC',rf:'RF',reefer:'RF',ot:'OT',opentop:'OT',fr:'FR',flatrack:'FR',isotank:'TANK',tank:'TANK'}[t];container=c[1]+(code||'');if(!kind||ROAD.has(kind)||kind==='reefer')kind='container'}
  const f=FT.exec(s),m=f?null:MTR.exec(s),t=TN.exec(s);
  let feet=f?num(f[1]):m?Math.round(num(m[1])*3.2808):null;
  if(feet==null&&container)feet=num(container.slice(0,2));
  let tonnes=t?num(t[1]):null;
  if(tonnes!=null&&(tonnes<=0||tonnes>1500))tonnes=null;
  const w=/(\d{1,2})\s*-?\s*wheel(?:er|s)?\b/i.exec(s),a=/(\d)\s*-?\s*(?:axle|axles|line)\b/i.exec(s);
  const wheels=w?num(w[1]):null,axles=a?num(a[1]):null;
  if(!kind&&(tonnes!=null||feet!=null||wheels!=null))kind='lorry';
  const kl=kind==='trailer'&&/extendable/i.test(s)?'extendable trailer':KIND_LABEL[kind];
  const parts=[tonnes!=null?tonnes+'T':'',container?container+(container.length===2?'ft':'')+' container':(feet!=null?feet+'ft':''),kind&&kind!=='lorry'&&kind!=='container'?kl:'',wheels?wheels+'-wheeler':'',axles?axles+'-axle':''].filter(Boolean);
  const known=feet!=null||tonnes!=null||!!container||wheels!=null||(!!kind&&kind!=='lorry')||(kind==='lorry'&&/\b(lorry|truck|tonner)\b/i.test(s));
  return {kind,feet,tonnes,container,wheels,axles,lowLoader:kind==='lowloader',words:words(s),label:parts.join(' ')||(known?KIND_LABEL[kind]:s.trim().slice(0,60)),known,sized:feet!=null||tonnes!=null||!!container||wheels!=null};
}
const key=sp=>[sp.kind||'',sp.tonnes??'',sp.feet??'',sp.container||'',sp.wheels??'',sp.axles??''].join('|');
function sameKind(a,b){
  if(a===b)return 0;
  if((a==='platform'&&b==='flatbed')||(a==='flatbed'&&b==='platform'))return 0;
  if(a==='highfence')return null;                 // 1C59: a high fence lorry asked — an open lorry or a flatbed is not it
  if((a==='lorry'||a==='')&&(b==='curtain'||b==='boxvan'))return 5;   // 1C59: a plain lorry asked — a curtain sider or a box van carries it too
  if(ROAD.has(a)&&ROAD.has(b))return a==='lorry'||a===''?(b==='primemover'?3:0):5;   // lorry ≈ flatbed ≈ trailer ≈ prime mover
  if((a==='boxvan'&&b==='van')||(a==='van'&&b==='boxvan'))return 5;
  if((a==='container'&&b==='primemover')||(a==='primemover'&&b==='container'))return 10;
  return null;
}
/* how well an offered vehicle serves the requested one: 0 = no, 100 = exactly */
function fit(want,offer){
  const why=[];
  // written in words only: the words must agree
  if(!want.known){const a=new Set(want.words||[]),b=new Set(offer.words||[]);const same=[...a].filter(x=>b.has(x)).length;
    const sc=a.size?Math.round(same/a.size*70):0;return sc>=40?{score:sc,why:'matched by its words'}:{score:0,why:''}}
  const k=sameKind(want.kind||'',offer.kind||'');
  if(k==null)return {score:0,why:`a ${KIND_LABEL[offer.kind]||'different vehicle'}`};
  let score=50-k;if(k)why.push(KIND_LABEL[offer.kind]||'');
  const wf=want.feet,wt=want.tonnes,of=offer.feet,ot=offer.tonnes;
  // 1D22: "trailer" asked without a size: a 5-tonne lorry is not one (it stood first as the lowest)
  if(/^(trailer|primemover)$/.test(want.kind)&&offer.kind==='lorry'&&wf==null&&wt==null&&(of!=null?of<30:ot!=null&&ot<15))return {score:0,why:'a small lorry'};
  if(wf!=null){if(of==null){score-=20;why.push('length not printed')}else if(Math.abs(of-wf)<=(Math.max(wf,of)>=30?1:0.5))score+=30;else return {score:0,why:`different length (${of}ft)`}}
  if(want.container&&offer.container&&want.container!==offer.container){const sameLen=want.container.slice(0,2)===offer.container.slice(0,2);if(!sameLen)return {score:0,why:`a ${offer.container}ft container`};
    if(want.container.length>2&&offer.container.length>2){score-=8;why.push(offer.container)}else score-=2}
  if(wt!=null){if(ot==null){score-=20;why.push(offer.kind==='crane'?'capacity not printed':'tonnes not printed')}else if(ot+.01<wt)return {score:0,why:`${offer.kind==='crane'?'lifts':'carries'} less (${ot}T)`};else{score+=20-Math.min(15,(ot-wt)*(wt>=40?.5:1.5));if(ot>wt)why.push(`bigger (${ot}T)`)}}
  else if(want.kind&&want.kind===offer.kind&&!want.sized)score+=30;           // "low loader" asked, "low loader" offered
  if(want.wheels!=null){if(offer.wheels==null)score-=8;else if(offer.wheels<want.wheels)return {score:0,why:`${offer.wheels}-wheeler`};else if(offer.wheels>want.wheels){score-=5;why.push(offer.wheels+'-wheeler')}}
  if(want.axles!=null){if(offer.axles==null)score-=8;else if(offer.axles<want.axles)return {score:0,why:`${offer.axles}-axle`};else if(offer.axles>want.axles){score-=5;why.push(offer.axles+'-axle')}}
  // out of what this request can score: a crane asked by tonnes only is 100 when the tonnes are the same
  const max=50+(wf!=null?30:0)+(wt!=null?20:(want.kind&&!want.sized?30:0));
  score=Math.round(Math.min(100,score/max*100));
  return score<40?{score:0,why:why.filter(Boolean).join(', ')||'size not printed'}:{score,why:why.filter(Boolean).join(', ')};
}
/* money printed on a line, not counting the figures of the vehicle itself */
// 1C83: the unit printed right after a price ("1950 Trip", "950 Day", "/ day") — a table's Per column
const UNIT_AFTER=/^\s*(?:\/|per\b)?\s*(trips?|days?|hours?|hrs?|lots?|months?|tons?|tonnes?|loads?|lorry|truck|units?|sets?|ways?|ls)\b/i;
function money(line){
  const out=[];const re=/(RM|MYR|USD|US\$|SGD|S\$)?\s*(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+\.\d{2}|\d{3,7})(?![\d.,]*\s*(?:ft\b|feet|foot|'|’|′|t\b|ton|tonne|mt\b|m\b|meter|metre|kg|cbm|m3|%|km\b|days\b|hrs\b|hours\b|wheel|axle|pcs|units?\b|nos?\b))/gi;
  let m;while((m=re.exec(line))){
    const v=num(m[2]);if(!(v>=20&&v<1e7))continue;
    const plain=!m[1]&&!/[.,]/.test(m[2]);
    const at=m.index+m[0].length-m[2].length,after=line.slice(m.index+m[0].length);   // where the digits start; what follows
    const unit=UNIT_AFTER.exec(after);
    // a year (2026) — unless a unit follows it: "1950 Trip" is a rate (1C83)
    if(plain&&/^(19|20)\d{2}$/.test(m[2])&&!(unit&&!/^\s*\//.test(after)))continue;
    if(plain&&/[A-Za-z]-?$/.test(line.slice(Math.max(0,at-2),at)))continue;   // part of a code (NPR400) — the letter right before the digits
    if(plain&&/\d{3,}[-/]|[-/]\d{3,}/.test(line.slice(Math.max(0,m.index-6),m.index+m[0].length+6)))continue;   // a reference
    out.push({value:v,marked:!!m[1]||/[.,]/.test(m[2]),at:m.index,end:m.index+m[0].length,unit:unit?unit[1].toLowerCase():'',currency:/US/i.test(m[1]||'')?'USD':/^S/i.test(m[1]||'')?'SGD':'MYR'});
  }
  return out;
}
/* the unit of a rate: the one printed right after it ("950 Day"), else what the line says (per day, daily …) */
function unitAt(c,line){const u=c&&c.unit||'';
  if(/^days?$/.test(u))return 'DAY';if(/^(hours?|hrs?)$/.test(u))return 'HOUR';if(/^months?$/.test(u))return 'MONTH';if(/^(tons?|tonnes?)$/.test(u))return 'TON';if(/^(lots?|ls)$/.test(u))return 'LOT';
  if(/^(trips?|loads?|ways?)$/.test(u))return 'TRIP';if(/^(lorry|truck|units?|sets?)$/.test(u))return 'LORRY';
  return unitOf(line)}
const EXTRA_HEAD=/^\s*(?:\d+[.)]\s*)?(additional|addition|remarks?|pick\s*-?\s*up|note[s]?|terms?|conditions?|exclu\w*|optional|surcharge|other\s+charges?)\b/i;
const QTY=/\b(\d{1,3})\s*(trips?|lorr(?:y|ies)|units?|loads?|nos?|days?|vehicles?|trucks?)\b/i;
const unitOf=l=>/\b(per\s*day|\/\s*day|daily|a\s+day|per\s+shift)\b/i.test(l)?'DAY':/\b(per\s*(?:hour|hr)|\/\s*(?:hour|hr)|hourly)\b/i.test(l)?'HOUR':/\b(per\s*month|monthly)\b/i.test(l)?'MONTH':/\bper\s*(?:ton|tonne|mt)\b/i.test(l)?'TON':/\b(lump\s*sum)\b/i.test(l)?'LOT':/\bper\s*(lorry|truck|vehicle|unit)\b/i.test(l)?'LORRY':'TRIP';
const EXTRA_WORDS=/\b(additional|extra|per\s+drop|drop\s+point|waiting|detention|overnight|standby|night|sunday|public\s+holiday|escort|police|permit|toll|loading|unloading|labou?r|rigger|mobili[sz]ation|demobili[sz]ation|insurance|fuel\s+surcharge)\b/i;
function ratesFromText(text){
  const raw=String(text||'').split(/\r?\n/).map(s=>s.replace(/\s+/g,' ').trim()).filter(Boolean);
  const out=[];let extra=false;
  for(let i=0;i<raw.length;i++){
    let line=raw[i];
    if(EXTRA_HEAD.test(line)&&!money(line).length){extra=true;continue}
    let spec=parse(line);
    if(!spec.known){
      // an extra charge (standby, waiting, permit …) is listed for the user, never used as a vehicle rate
      if((extra||EXTRA_WORDS.test(line))&&!/\b(total|sub\s*-?\s*total|sst|tax|gst|grand)\b/i.test(line)){const c=money(line);if(c.length)out.push({spec,label:'',rate:c[0].value,qty:1,uom:unitOf(line),text:line.slice(0,220),extra:true,currency:c[0].currency})}
      continue}
    let cash=money(line);
    // "40 ft, below" + "22T 1 Trip 1,000.00": the size or the price is wrapped onto the next line
    if(i+1<raw.length){const nx=raw[i+1],ns=parse(nx);
      const sizeNext=/^\W*(below|under|<|up\s*to|max)?\s*\d{1,3}(\.\d)?\s*(t|ton|tons|tonne|tonnes|tonner|mt|ft|feet|')(?![a-z])/i.test(nx);
      if(!cash.length&&!EXTRA_HEAD.test(nx)&&(!ns.known||sizeNext&&((spec.feet!=null&&ns.feet==null)||(spec.tonnes!=null&&ns.tonnes==null)||(!spec.sized&&spec.kind!=='lorry'&&(!ns.kind||ns.kind==='lorry'))))){line=line+' '+nx;spec=parse(line);cash=money(line);i++}}
    if(!cash.length)continue;
    const q=QTY.exec(line);const qty=q?Number(q[1]):1;
    let rate=cash[0].value;
    if(cash.length>=2){const a=cash[cash.length-2].value,b=cash[cash.length-1].value;rate=Math.abs(a*qty-b)<.01?a:(qty>1&&Math.abs(b/qty-a)<.01?a:cash[0].value)}
    const rc=cash.find(c=>c.value===rate)||cash[0];
    out.push({spec,label:spec.label,rate,qty,uom:unitAt(rc,line),text:line.slice(0,220),extra:extra||EXTRA_WORDS.test(line),currency:cash[0].currency});
  }
  const seen=new Set();return out.filter(o=>{const k=key(o.spec)+'|'+o.rate+'|'+o.uom+'|'+o.extra;if(seen.has(k))return false;seen.add(k);return true});
}
/* the offers that can serve a requested vehicle, best first: closest size, then lowest rate */
function ranked(want,offers){
  return offers.filter(o=>!o.extra).map(o=>({...o,fit:fit(want,o.spec)})).filter(o=>o.fit.score>0).sort((a,b)=>b.fit.score-a.fit.score||a.rate-b.rate);
}
function best(want,offers){return ranked(want,offers)[0]||null}
function sst(text){const m=/\b(?:sst|service\s+tax)\s*(?:@|of|:|at)?\s*(\d{1,2}(?:\.\d+)?)\s*%|(\d{1,2}(?:\.\d+)?)\s*%\s*(?:sst|service\s+tax)/i.exec(String(text||''));return m?Number(m[1]||m[2]):0}
function printed(text,v){if(v==null||!(v>0))return false;const flat=String(text).replace(/(\d)[ ,](?=\d{3}\b)/g,'$1');const a=Number(v).toFixed(2);return flat.includes(a)||(Number.isInteger(+v)&&new RegExp('(^|[^\\d.])'+v+'(?![\\d])').test(flat))}
function fromAiLines(lines,text){
  const out=[];
  for(const l of lines||[]){const t=(l.description||'')+' '+(l.note||'');const spec=parse(t);if(!spec.known||!(l.unitPrice>0))continue;
    out.push({spec,label:spec.label,rate:l.unitPrice,qty:l.quantity||1,uom:String(l.uom||unitOf(t)).toUpperCase().slice(0,10)||'TRIP',text:String(l.description||'').slice(0,220),
      extra:!!l.optional||EXTRA_WORDS.test(l.description||''),currency:l.currency||'MYR',ai:true,proved:printed(text,l.unitPrice)});}
  return out;
}
/* the quotation row for a requested vehicle */
function rowName(spec){const k=spec.kind;return (k==='crane'?'Crane hire':k==='forklift'?'Forklift hire':k==='hiab'?'Lorry crane (HIAB)':k==='container'?'Container haulage':'Transportation')+' — '+spec.label}
const PRESETS=[
 {group:'Lorry',items:['1T 10ft','3T 14ft','5T 17ft','10T 24ft','20T 40ft','22T 40ft','6-wheeler','10-wheeler']},
 {group:'Trailer',items:['Prime mover 40ft flatbed','40ft flatbed trailer','45ft flatbed trailer','30T 40ft flatbed trailer','45ft extendable trailer','35T low loader','50T low loader','60T low loader 3-axle','80T low loader 4-axle']},
 {group:'Container',items:['20ft container','40ft container','40HC container','20ft flat rack','40ft flat rack','40ft open top']},
 {group:'Crane & lifting',items:['10T lorry crane (HIAB)','25T mobile crane','50T mobile crane','70T mobile crane','100T mobile crane','5T forklift','10T forklift']},
 {group:'Other',items:['1T box van','3T box van','Tipper lorry','40ft curtain sider']}
];
const api={parse,fit,money,ratesFromText,ranked,best,sst,printed,fromAiLines,key,rowName,unitOf,PRESETS,KIND_LABEL};
root.BMLorry=api;
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
