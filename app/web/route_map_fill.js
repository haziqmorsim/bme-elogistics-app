/* BoilerMech 1C39 — the route map and distance in a fee's details (Journey, Data table, Insights).
   One distance per fee, the same in every place it is shown (“Road KM · RM per km”, this map card, Insights per km):
     1. the route survey (route_km_table.js) — road km by Google Maps between the exact companies, sea legs along the
        shipping lanes (the sea-lane engine trips and quotations use). The card draws those legs and shows exactly those km;
     2. a distance saved for the pair (road_km.js — typed by a person, or worked out before);
     3. otherwise the route engine (bm_places.js → server): road by the OpenStreetMap road network, sea along the
        shipping lanes. The km it finds is written into “Road KM · RM per km” as well, so both say the same.
   A lorry line is one trip × the trips billed; any other fee is divided by the whole route (as in Insights). */
(function(){
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const kmTxt=v=>Number(v).toLocaleString('en-MY',{maximumFractionDigits:1});
const SEA_KMH=14*1.852;                                    // 14 knots, as the route engine
const HUB={PVG:{name:'Shanghai Pudong International Airport',lat:31.1443,lon:121.8083,area:'Shanghai, China'}};
const hav=(a,b)=>{const R=6371.0088,r=Math.PI/180,dl=(b.lat-a.lat)*r,dn=(b.lon-a.lon)*r;
  const h=Math.sin(dl/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(dn/2)**2;return 2*R*Math.asin(Math.min(1,Math.sqrt(h)))};
const STATES=/\b(?:Johor|Kedah|Kelantan|Melaka|Malacca|Negeri Sembilan|Pahang|Perak|Perlis|Pulau Pinang|Penang|Sabah|Sarawak|Selangor|Terengganu|Kuala Lumpur|Labuan|Putrajaya|Malaysia)\b/ig;
const STATE_ONLY=/\b(?:Johor|Kedah|Kelantan|Melaka|Malacca|Negeri Sembilan|Pahang|Perak|Perlis|Pulau Pinang|Penang|Sabah|Sarawak|Selangor|Terengganu|Malaysia)\b/ig;
const GENERIC=/^(?:tanjung|tanjong|bukit|kampung|kampong|sungai|sungei|kuala|teluk|telok|bandar|taman|jalan|pulau|port|ayer|simpang|padang|pekan|kota|mill|palm|sawit|kilang|kelapa|minyak|estate|industrial|industri|perindustrian|kawasan|raya|berhad|ladang|felda|felcra|plantation|plantations|engineering|enterprise|holdings|metals|steel|works|oil|sdn|bhd)$/i;
const memo=new Map();
async function point(text){
  const P=window.BMPlaces;const t=String(text||'').trim();if(!t||!P)return null;
  if(memo.has(t))return memo.get(t);
  const job=(async()=>{
    const cleaned=t.replace(/\((?:[^)]*(?:NOT PRINTED|ADDRESS|N\/A|not found)[^)]*)\)/ig,' ').replace(/\s+/g,' ').trim();
    let g=await P.resolve(cleaned);
    if(!g){for(const part of cleaned.split(/\s*[·|,]\s*/).reverse()){g=await P.resolve(part);if(g)break}}
    if(!g){const bare=cleaned.replace(STATES,' ').replace(/\s+/g,' ').trim();if(bare&&bare!==cleaned)g=await P.resolve(bare)}
    if(!g){const pc=/\b(\d{5})\b/.exec(cleaned);if(pc){const l=await P.search(pc[1]).catch(()=>[]);if(l&&l[0])g=l[0]}}
    if(!g){// a town named inside a longer text: “Kamunting Raya Industrial Estate”, “Kilang Sawit Jabor (SD Guthrie)”
      const words=cleaned.replace(/\([^)]*\)/g,' ').replace(STATE_ONLY,' ').split(/[\s,·|/]+/).filter(w=>w&&!/^\d/.test(w));let pc=null;
      find:for(let n=Math.min(3,words.length);n>=1;n--)for(let i=words.length-n;i>=0;i--){const w=words.slice(i,i+n).join(' ');
        if(n===1&&(w.length<5||GENERIC.test(w)))continue;const h=await P.resolve(w);if(h&&h.kind!=='q'){g=h;break find}if(h&&!pc)pc=h}
      if(!g&&pc)g=pc}                                       // a postcode area of that name (town level)
    if(g)return {name:cleaned,lat:g.lat,lon:g.lon,area:g.area||'',kind:g.kind};
    return null})();
  memo.set(t,job);return job;
}
function recordOf(box){const id=box.dataset.id;if(!id)return null;
  try{if(typeof byId!=='undefined'&&byId&&byId.get){const r=byId.get(Number(id));if(r)return r}}catch(_){}
  try{if(typeof RECORDS!=='undefined')return RECORDS.find(r=>String(r.id)===String(id))||null}catch(_){}
  return null}
const short=s=>String(s||'').split(',')[0].replace(/\s*\((?:[^)]*not found[^)]*)\)/i,'').trim();

/* The survey's legs (its km), drawn with the route engine's lines. */
async function surveyRoute(rt,a,b,P){
  const T=window.BMRouteTable;const legs=[];
  const where=async(id,isFirst,isLast)=>{if(isFirst&&a)return a;if(isLast&&b)return b;if(HUB[id])return HUB[id];
    return id==='PK'?(await point('Westports'))||(await point(T.place(id))):await point(T.place(id))};
  for(let i=0;i<rt.legs.length;i++){const L=rt.legs[i];
    const pa=await where(L.from,i===0&&L.from===rt.from,false),pb=await where(L.to,false,i===rt.legs.length-1&&L.to===rt.to);
    const mode=L.mode==='sea'?'sea':L.mode==='air'?'air':'road',km=Number(L.km);
    let g=null;if(pa&&pb&&mode!=='air'){try{g=await P.route(pa,pb)}catch(_){g=null}}
    const line=g&&Array.isArray(g.line)&&g.line.length>1&&!g.noRoad?g.line:(pa&&pb?[[pa.lat,pa.lon],[pb.lat,pb.lon]]:null);
    const leg={mode,km,from:short(T.place(L.from)),to:short(T.place(L.to)),line,estimated:false};
    if(mode==='road'){const gk=g&&g.km>0&&!g.estimated?g.km:null;
      leg.lorryMin=Math.round(gk&&g.lorryMin>0?g.lorryMin*km/gk:km/55*60);leg.carMin=Math.round(gk&&g.carMin>0?g.carMin*km/gk:km/75*60)}
    else if(mode==='sea')leg.hours=Math.round(km/SEA_KMH*10)/10;
    else leg.hours=Math.round(km/800*10)/10;
    legs.push(leg)}
  const road=legs.filter(l=>l.mode==='road'),sea=legs.filter(l=>l.mode==='sea'),air=legs.filter(l=>l.mode==='air');
  const sum=(l,k)=>Math.round(l.reduce((s,x)=>s+(Number(x[k])||0),0)*10)/10;
  const r={km:rt.km,straightKm:a&&b?Math.round(hav(a,b)*10)/10:null,estimated:false,survey:true,
    line:legs.flatMap((l,i)=>l.line?(i?l.line.slice(1):l.line):[])};
  if(air.length&&!sea.length&&!road.length)
    return Object.assign(r,{mode:'air',legs,flightMin:Math.round(sum(air,'km')/800*60),source:'Route survey: air distance (great circle) between the airports'});
  r.source='Route survey: '+[road.length?'road by Google Maps between the exact companies':'',sea.length?'sea along the shipping lanes (the same as trips and quotations)':'',
    air.length?'air = great circle':''].filter(Boolean).join(' · ');
  if(sea.length)
    Object.assign(r,{mode:road.length?'road+sea':'sea',legs,roadKm:sum(road,'km'),seaKm:sum(sea,'km'),seaHours:sum(sea,'hours'),
      lorryMin:sum(road,'lorryMin'),carMin:sum(road,'carMin'),portFrom:sea[0].from,portTo:sea[sea.length-1].to});
  else Object.assign(r,{mode:'road',lorryMin:sum(road,'lorryMin'),carMin:sum(road,'carMin'),legs:road.length>1?legs:undefined,
    line:r.line.length>1?r.line:[[a.lat,a.lon],[b.lat,b.lon]]});
  return r;
}
/* The km this fee is divided by — BMRouteTable.feeKm (fee details, Insights) when the route is known there; otherwise
   the same rules on the route engine's answer: a lorry line drives the road leg of its shipment (before the ship for
   origin trucking, after it for delivery) × the trips billed; any other fee is divided by the whole route. */
function engineFeeKm(rec,r,a,b){const T=window.BMRouteTable;if(!r||!(r.km>0))return null;
  const lorry=!!(rec&&T&&T.isTrip(rec)),t=lorry?T.trips(rec):1;const legs=r.legs||[];const ship=legs.findIndex(l=>l.mode!=='road');
  const label=ship>=0?'route engine: road by OpenStreetMap, sea along the shipping lanes':r.estimated?'estimated from the straight line — worked out again next time':'route engine: OpenStreetMap road network';
  if(lorry&&ship>=0){let last=ship;legs.forEach((l,i)=>{if(l.mode!=='road')last=i});const delivery=/^07/.test(String(rec.code||''));
    const leg=delivery?legs.slice(last+1).filter(l=>l.mode==='road').pop():legs.slice(0,ship).filter(l=>l.mode==='road')[0];
    if(!leg)return {km:null,reason:(delivery?'delivery':'lorry')+' fee, but this route has no road '+(delivery?'after':'before')+' the sea'};
    const name=(x,end)=>short(x||end&&end.name||'');
    return {km:leg.km,total:leg.km*t,trips:t,scope:'line',label:`${name(leg.from,a)} → ${name(leg.to,b)}: ${kmTxt(leg.km)} km — the road leg (${label})`}}
  return {km:r.km,total:r.km*t,trips:t,scope:lorry?'line':'route',label}}
function perKm(rec,net,f,routeKm){if(!isFinite(net)||!f||!(f.total>0))return null;
  const what=f.billed?(f.trips>1?`${f.trips} trips × ${kmTxt(f.km)} km`:`${kmTxt(f.km)} km`)+` (${esc(f.label)})`:f.scope==='line'?(f.trips>1?`${f.trips} trips × ${kmTxt(f.km)} km`:`${kmTxt(f.km)} km (one trip)`)
    +(f.leg||/road leg/.test(f.label||'')?' — the road leg of the shipment':''):`${kmTxt(f.km)} km (the whole route)`;
  const note=f.billed&&routeKm>0&&!f.leg&&Math.abs(f.km-routeKm)>Math.max(2,routeKm*.03)?` — the route above is ${kmTxt(routeKm)} km`:'';
  const T=window.BMRouteTable,L=f.scope==='line'&&rec&&T&&T.lorryT?T.lorryT(rec):null;
  const tkm=L?` · <b>RM ${(net/(L.t*f.total)).toFixed(3)} per t·km</b> (${esc(L.label)})`:'';
  return {rate:net/f.total,total:f.total,txt:`<b>RM ${money(net/f.total)} per km</b> · this fee RM ${money(net)} ÷ ${what}${note}${tkm}`}}
function setTile(box,rec,f){const sec=box.closest('.bm-anchor-context');const tile=sec&&sec.querySelector('.bm-route-kmval');const T=window.BMRouteTable;
  if(tile&&T&&T.feeKmHtml)tile.innerHTML=T.feeKmHtml(rec||{},f)}

async function fill(box){
  box.dataset.done='1';
  const P=window.BMPlaces;if(!P)return;
  const rec=recordOf(box),T=window.BMRouteTable;
  const rt=rec&&T?T.forRecord(rec):null;
  // the places the distance is for — the same as “Road KM · RM per km” (BMRouteTable.forRecord): the whole shipment,
  // or the fee leg printed on the invoice when the shipment's own places are not known
  const usable=p=>p[0]&&p[1]&&!/not stated|not printed/i.test(p[0]+' '+p[1]);
  const pairs=[];
  if(rec){const whole=[rec.origin,rec.dest],leg=[rec.sourceFrom||rec.origin,rec.sourceTo||rec.dest];
    if(rt&&rt.km!=null)pairs.push(T.route(rec.origin,rec.dest).km!=null?whole:leg);else pairs.push(whole,leg)}
  else pairs.push([box.dataset.o,box.dataset.d]);
  const cand=pairs.filter(usable);if(!cand.length)return;
  if(rt&&/same place/i.test(rt.reason||'')){box.innerHTML='<div class="bm-route-mapwait">Same place at both ends — this fee has no transport distance.</div>';return}
  box.innerHTML='<div class="bm-route-mapwait">Finding the places on the map…</div>';
  let a=null,b=null,fromTxt=cand[0][0],toTxt=cand[0][1];
  for(const [o,d] of cand){let pa=await point(o),pb=await point(d);
    if((!pa||!pb)&&window.BMRoadKm&&BMRoadKm.lookup){        // a company name: OpenStreetMap place search (as for road km)
      try{const r=await BMRoadKm.lookup(o,d);
        if(r&&!pa&&r.originPoint)pa={name:o,lat:r.originPoint[0],lon:r.originPoint[1],area:r.originQuery||''};
        if(r&&!pb&&r.destPoint)pb={name:d,lat:r.destPoint[0],lon:r.destPoint[1],area:r.destQuery||''};}catch(_){}}
    a=pa;b=pb;fromTxt=o;toTxt=d;if((a&&b)||(rt&&rt.km!=null))break}
  const surveyed=rt&&rt.km!=null&&rt.legs&&rt.legs.length;
  if((!a||!b)&&surveyed){                                 // the survey knows the companies: draw from its places
    const L=rt.legs;if(!a)a=HUB[L[0].from]||await point(T.place(L[0].from));if(!b)b=HUB[L[L.length-1].to]||await point(T.place(L[L.length-1].to));
    if(a)a={...a,name:fromTxt};if(b)b={...b,name:toTxt}}
  if(!a||!b){const T2=window.BMRouteTable,f0=rec&&T2&&T2.feeKm?T2.feeKm(rec):null;
    box.innerHTML=`<div class="bm-route-mapwait">The ${!a?'origin':'destination'} (“${esc(!a?fromTxt:toTxt)}”) cannot be placed on the map, so the route is not drawn.${f0&&f0.total>0?' The km in “Road KM · RM per km” above is still the one this fee uses.':''}</div>`;return}
  if(Math.abs(a.lat-b.lat)<5e-4&&Math.abs(a.lon-b.lon)<5e-4){box.innerHTML='<div class="bm-route-mapwait">Same place at both ends — this fee has no transport distance.</div>';return}
  const dark=document.documentElement.getAttribute('data-theme')==='dark'||P.isDark(box);
  box.innerHTML=P.routeCard(null,a,b,{dark});
  let r;
  if(surveyed)r=await surveyRoute(rt,a,b,P);
  else if(rt&&rt.km!=null){r=await P.route(a,b);if(r&&!r.noRoad){r={...r};const k=r.km>0?rt.km/r.km:1;r.km=rt.km;r.lorryMin=Math.round((r.lorryMin||0)*k);r.carMin=Math.round((r.carMin||0)*k);
      r.source=rt.label+(rt.approx?' — '+rt.approx:'');r.estimated=false;if(r.legs)delete r.legs}}
  else r=await P.route(a,b);
  if(!box.isConnected)return;
  const net=parseFloat(box.dataset.net);
  const known=rec&&T&&T.feeKm?T.feeKm(rec):null;               // the km of “Road KM · RM per km” and Insights
  const f=known&&known.total>0?known:(r&&r.km>0&&!(rt&&rt.km!=null)?engineFeeKm(rec,r,a,b):known);
  const pk=perKm(rec,net,f,r&&r.km);
  box.innerHTML=P.routeCard(r,a,b,{w:760,h:360,dark})+(pk?`<div class="bm-route-perkm">${pk.txt}</div>`:'');
  const link=box.closest('.bm-anchor-context')?.querySelector('.bm-route-map-link');if(link&&r&&!r.noRoad)link.style.display="none";   // the card has its own map buttons
  // the engine found a distance the survey did not have: “Road KM · RM per km” says the same km
  if(f&&f!==known&&rec)setTile(box,rec,f);
  P.fit(box);
}
const seen=new WeakSet();
function scan(root){(root||document).querySelectorAll('.bm-route-mapbox:not([data-done])').forEach(b=>{if(seen.has(b))return;seen.add(b);
  // only when it is opened (in view): a long list does not ask the server for every record
  if('IntersectionObserver' in window){const io=new IntersectionObserver(es=>{if(es.some(e=>e.isIntersecting)){io.disconnect();fill(b)}},{rootMargin:'200px'});io.observe(b)}else fill(b)})}
new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1&&(n.matches?.('.bm-route-mapbox')||n.querySelector?.('.bm-route-mapbox')))scan(n.parentNode||n)}).observe(document.documentElement,{childList:true,subtree:true});
document.addEventListener('DOMContentLoaded',()=>scan());
window.BMRouteMapFill={_test:{perKm,engineFeeKm,surveyRoute,point}};
})();
