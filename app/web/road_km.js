/* V1C22 · Road kilometres for lorry fees (Service Codes 02x and 07x), worked out in Invoice Intelligence from the
   origin and destination filled in for the fee (OpenStreetMap place search + OSRM driving route). The server keeps
   each route once (table bm_road_km), so the next invoice on the same route gets the same km at once. A distance typed
   by a person is kept as confirmed and is never replaced by an estimate. The km is saved with the fee on import
   (anchors.distanceKm); Journey shows it with RM per km. */
(()=>{
'use strict';
const ROAD_STAGES=['02','07'];
const ALIASES=[
 [/\bBOILER\s*ME?R?CH\b|\bBSB\b/i,'Taman Perindustrian Subang, Subang Jaya, Selangor, Malaysia'],
 [/\bWEST\s*PORT\b/i,'Westport, Pulau Indah, Selangor, Malaysia'],
 [/\bNORTH\s*PORT\b/i,'Northport, Port Klang, Selangor, Malaysia'],
 [/\bPULAU\s+INDAH\b/i,'Pulau Indah, Selangor, Malaysia'],
 [/\bPORT\s*K(?:E)?LANG\b|\bPELABUHAN\s+KLANG\b/i,'Port Klang, Selangor, Malaysia'],
 [/\bPASIR\s+GUDANG\b/i,'Pasir Gudang, Johor, Malaysia'],
 [/\bPENANG\s+PORT\b|\bBUTTERWORTH\b/i,'Butterworth, Penang, Malaysia'],
 [/\bKUANTAN\s+PORT\b/i,'Kuantan Port, Pahang, Malaysia'],
];
const COUNTRY=/\b(MALAYSIA|INDONESIA|THAILAND|SINGAPORE|PHILIPPINES|VIETNAM|BRUNEI|SABAH|SARAWAK)\b/i;
const NOISE=/\((?:[^)]*(?:NOT PRINTED|ADDRESS|N\/A)[^)]*)\)|\bCONSIGNEE NOT PRINTED\b|\bADDRESS NOT PRINTED\b/ig;
function place(t){return String(t||'').replace(NOISE,' ').toUpperCase().replace(/[^A-Z0-9]+/g,' ').trim();}
function pairKey(o,d){const a=place(o),b=place(d);return a&&b&&a!==b?a+'>'+b:'';}
/* the lorry trip a fee pays for: factory → port of loading (02x), port of discharge → site (07x) — same rule as road_km.py */
function roadLeg(r){const c=String(r.code||'').slice(0,2),o=r.origin||'',d=r.dest||'',sf=r.sourceFrom||'',st=r.sourceTo||'';
 if(c==='02'&&place(sf)&&![place(o),place(d)].includes(place(sf)))return [o,sf];
 if(c==='07'&&place(st)&&![place(o),place(d)].includes(place(st)))return [st,d];
 return [o,d];}
function isRoadFee(r){return !!r&&ROAD_STAGES.includes(String(r.code||'').slice(0,2))&&!!pairKey(...roadLeg(r));}
/* the text sent to the place search: known ports and the factory by name, '(ADDRESS NOT PRINTED)' removed */
const STATES=/^(?:JOHOR|KEDAH|KELANTAN|MELAKA|MALACCA|NEGERI SEMBILAN|PAHANG|PERAK|PERLIS|PULAU PINANG|PENANG|SABAH|SARAWAK|SELANGOR|TERENGGANU|KUALA LUMPUR|PUTRAJAYA|LABUAN|MALAYSIA|INDONESIA|THAILAND)$/i;
const COMPANY=/\b(?:SDN\.?\s*BHD\.?|BHD\.?|BERHAD|\(M\)|PTE\.?\s*LTD\.?|LTD\.?|PT\.?|CO\.?)\b/ig;
/* What is sent to the place search, best first: [{q, state, exact}].
   A fee writes 'Company · Town', 'Company · State' or 'Company, Town, State'. Known ports and the factory are
   searched by name; then the name without company / mill words ('BUKIT BEREMBUN PALM OIL MILL' → 'Bukit Berembun');
   then the town; then the last words of the name inside its state ('BACRE GEBENG' → 'Gebeng, Pahang'). A state on
   its own is never used (Pahang is 300 km wide). Anything after the first try is an approximate (town-level) place,
   and a hit outside the state written on the fee is not accepted. */
const GENERIC=/\b(?:PALM\s+OIL|OIL\s+MILL|OIL|OILS|MILLS?|KILANG(?:\s+KELAPA)?(?:\s+SAWIT)?|KELAPA|SAWIT|KKS|POM|COMPLEX|INTE[GR]+ATED|SUSTAINABLE|EDIBLE|REFINERY|ENGINEERING|INDUSTRIES|INDUSTRY|TRADING|ENTERPRISE|PLANTATIONS?|ESTATES?|FACTORY|SERVICES|HOLDINGS|GROUP|QUALITY|MANUFACTURING|WORKS|PORT|PELABUHAN|TERMINAL|JETTY|WHARF)\b/ig;
const ABBR=[[/\bBKT\b/ig,'BUKIT'],[/\bKG\b/ig,'KAMPUNG'],[/\bJLN\b/ig,'JALAN'],[/\bTMN\b/ig,'TAMAN'],[/\bSG\b/ig,'SUNGAI'],[/\bP\.\s*CAREY\b/ig,'PULAU CAREY'],[/\bPT\.?\s*/ig,'']];
function tidy(x){let t=String(x||'');for(const [rx,to] of ABBR)t=t.replace(rx,to);return t.replace(COMPANY,' ').replace(/[^A-Za-z0-9&'.\- ]+/g,' ').replace(/\s+/g,' ').trim();}
function queries(text){
 const raw=String(text||'').replace(NOISE,' ').replace(/\s+/g,' ').trim().replace(/^[,·\s]+|[,·\s]+$/g,'');
 for(const [rx,q] of ALIASES)if(rx.test(raw))return [{q,state:'',exact:true}];
 // 'LOT NO.29', 'BLOCK 10', 'PIC: …', 'TEL: …' say nothing to the map
 const parts=raw.split(/\s*[,·|]\s*/).map(tidy).filter(p=>p&&!/^(?:LOT|NO\.?|BLOC[KL]|BLK|UNIT|PIC|TEL|FAX|ATTN|LEVEL|FLOOR|PT\.?\s*NO|PLOT)\b/i.test(p));
 const stateIdx=parts.findIndex(p=>STATES.test(p));const state=stateIdx>=0&&!/^(MALAYSIA|INDONESIA|THAILAND)$/i.test(parts[stateIdx])?parts[stateIdx]:'';
 const names=(stateIdx>=0?parts.slice(0,stateIdx):parts);const tail=state?', '+state:'';const country=COUNTRY.test(raw)?'':', Malaysia';
 const out=[];const add=(q,exact)=>{q=q.replace(/\s+/g,' ').trim();if(q.replace(/[^A-Za-z]/g,'').length>=3&&!out.some(o=>o.q===q))out.push({q,state,exact});};
 if(names.length){
  add(names.join(', ')+tail+country,true);
  // a postcode and town ('97000 BINTULU') is the surest fallback after the full address
  const pc=names.find(n=>/^\d{5}\s+[A-Za-z]/.test(n));
  const co=names[0].replace(GENERIC,' ').replace(/\s+/g,' ').trim();
  if(pc&&co&&co!==pc)add(co+', '+pc.replace(/^\d{5}\s+/,'')+tail+country,true);
  if(pc)add(pc+tail+country,false);
  const plain=names.map(n=>n.replace(GENERIC,' ').replace(/\s+/g,' ').trim()).filter(Boolean);
  if(plain.length)add(plain.join(', ')+tail+country,false);
  for(let i=1;i<names.length;i++)add(names.slice(i).join(', ')+tail+country,false);   // the town
  if(state&&plain.length){const words=plain[0].split(' ').filter(w=>w.length>=3&&!STATES.test(w));
   const k=words.length>=3?2:words.length===2?1:0;   // 'DARA LAM SOON' → 'Lam Soon'; 'BACRE GEBENG' → 'Gebeng'
   if(k&&words.slice(-k).join('').length>=5)add(words.slice(-k).join(' ')+tail+country,false);}
 }
 return out.slice(0,6);
}
let routes=null,loading=null,csrf='',gap=Promise.resolve();
const pending=new Map();
async function token(){if(csrf)return csrf;try{const me=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(r=>r.json());csrf=me.csrf||'';}catch(e){}return csrf;}
async function loadRoutes(force){
 if(routes&&!force)return routes;
 if(!loading||force)loading=fetch('/api/road-km',{credentials:'same-origin',cache:'no-store'}).then(r=>r.ok?r.json():{routes:[]}).then(d=>{routes=new Map((d.routes||[]).map(x=>[x.pairKey,x]));return routes;}).catch(()=>{routes=new Map();return routes;});
 return loading;
}
/* OpenStreetMap's place search allows about one request a second: requests wait for each other */
function paced(fn){const run=gap.then(fn);gap=run.catch(()=>{}).then(()=>new Promise(r=>setTimeout(r,1100)));return run;}
/* Container ports by their gates, checked on OpenStreetMap (a port's name alone often finds a fishing jetty or a
   street of the same name) */
const PORT_POINTS={'Port Klang':[2.9997,101.3914],'Westport':[2.9488,101.3082],'Bintulu Port':[3.2398,113.0958],'Miri Port':[4.4161,113.9963],
 'Sibu Port':[2.2888,111.8235],'Kota Kinabalu Port':[5.9949,116.0828],'Sandakan Port':[5.8096,118.0791],'Tawau Port':[4.2447,117.8798],
 'Lahad Datu Port':[5.0188,118.3504],'Kuantan Port':[3.9805,103.4241],'Pasir Gudang':[1.4729,103.9014],'Butterworth':[5.3947,100.3651]};
async function geocode(text){
 const known=Object.keys(PORT_POINTS).find(k=>String(text||'').toLowerCase().startsWith(k.toLowerCase()));
 if(known)return {query:known,point:PORT_POINTS[known],name:known,town:false};
 for(const {q,state,exact} of queries(text)){
  const hit=await paced(()=>fetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=3&q='+encodeURIComponent(q)).then(r=>{if(!r.ok)throw Error('place search '+r.status);return r.json();}));
  const st=String(state||'').toUpperCase().replace('PULAU PINANG','PENANG');
  const good=(hit||[]).find(h=>!st||String(h.display_name||'').toUpperCase().includes(st));
  if(good)return {query:q,point:[Number(good.lat),Number(good.lon)],name:good.display_name,town:!exact};
 }
 return null;
}
async function drive(a,b){
 const base=`https://router.project-osrm.org/route/v1/driving/${a.point[1]},${a.point[0]};${b.point[1]},${b.point[0]}?overview=false`;
 // a sea crossing answers NoRoute (Port Klang → Kota Kinabalu, Port Klang → Belawan); a network error is retried once
 for(let i=0;i<2;i++){
  try{const r=await fetch(base).then(x=>x.json());
   if(r.code==='Ok'&&r.routes&&r.routes[0])return {km:r.routes[0].distance/1000,minutes:r.routes[0].duration/60};
   if(r.code==='NoRoute')return null;
  }catch(e){}
 }
 throw Error('route service unreachable');
}
function straightKm(a,b){const R=6371,t=x=>x*Math.PI/180;const dLat=t(b[0]-a[0]),dLon=t(b[1]-a[1]);const h=Math.sin(dLat/2)**2+Math.cos(t(a[0]))*Math.cos(t(b[0]))*Math.sin(dLon/2)**2;return 2*R*Math.asin(Math.sqrt(h));}
async function save(list){
 const t=await token();
 try{await fetch('/api/road-km',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-BM-CSRF':t},body:JSON.stringify({routes:list})});}catch(e){}
}
async function lookup(origin,dest){
 const key=pairKey(origin,dest);if(!key)return null;
 const map=await loadRoutes();if(map.has(key))return map.get(key);
 if(pending.has(key))return pending.get(key);
 const job=(async()=>{try{
  const a=await geocode(origin),b=a&&await geocode(dest);
  let route={pairKey:key,origin,dest,originQuery:a?.query||'',destQuery:b?.query||'',originPoint:a?.point,destPoint:b?.point};
  if(!a||!b)route={...route,status:'not_found',km:null,source:'Place not found on OpenStreetMap'};
  else{const d=await drive(a,b);const line=straightKm(a.point,b.point);
   // a sea crossing (Peninsular → Sabah, Port Klang → Belawan) has no road; a detour of more than 4× the straight
   // line means the route went round the sea, not along a road the lorry would use
   if(!d||d.km>4*line+30)route={...route,status:'no_road',km:null,source:'No road between these places (sea crossing)'};
   else route={...route,status:'ok',km:Math.round(d.km*10)/10,minutes:Math.round(d.minutes),
    source:a.town||b.town?'OpenStreetMap route (estimate, town-level: the company itself was not on the map)':'OpenStreetMap route (estimate)'};}
  map.set(key,route);await save([route]);return route;
 }finally{pending.delete(key);}})();
 pending.set(key,job);return job;
}
async function confirmKm(origin,dest,km){
 const v=Number(km);if(!(v>0&&v<6000))throw Error('Enter the road distance in km (0–6000)');
 const route={pairKey:pairKey(origin,dest),origin,dest,km:Math.round(v*10)/10,status:'manual'};
 const t=await token();
 const r=await fetch('/api/road-km',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-BM-CSRF':t},body:JSON.stringify({routes:[route]})});
 if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'Not saved');
 (await loadRoutes()).set(route.pairKey,{...route,confirmed:1,source:'Typed by a person'});return route;
}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>Number(n).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
function describe(route,net){
 if(!route)return 'Checking road distance…';
 if(route.status==='no_road')return 'No road route (sea crossing) — not a road leg';
 if(route.status==='not_found')return 'Place not found on the map — type the km';
 const km=Number(route.km);const per=Number.isFinite(net)&&km>0?` · <b>RM ${money(net/km)} per km</b>`:'';
 return `${esc(km.toLocaleString('en-MY',{maximumFractionDigits:1}))} km${per}<br><small>${route.confirmed||route.status==='manual'?'Confirmed (typed)':/town-level/.test(route.source||'')?'Estimate between the towns (company not on the map) — check':'Road route estimate (OpenStreetMap)'}${route.originQuery&&!route.confirmed?' · '+esc(route.originQuery)+' → '+esc(route.destQuery):''}</small>`;
}
/* The port a lorry leg starts or ends at when origin and destination are across the sea (Subang → Bintulu mill):
   a Sabah / Sarawak town has its own port; in Peninsular Malaysia the state's main port. */
const MAIN_PORT={SELANGOR:'Port Klang, Selangor, Malaysia','KUALA LUMPUR':'Port Klang, Selangor, Malaysia',PUTRAJAYA:'Port Klang, Selangor, Malaysia',
 'NEGERI SEMBILAN':'Port Dickson, Negeri Sembilan, Malaysia',MELAKA:'Melaka, Malaysia',JOHOR:'Pasir Gudang, Johor, Malaysia',PAHANG:'Kuantan Port, Pahang, Malaysia',
 TERENGGANU:'Kemaman, Terengganu, Malaysia',KELANTAN:'Kota Bharu, Kelantan, Malaysia',PERAK:'Lumut, Perak, Malaysia',PENANG:'Butterworth, Penang, Malaysia','PULAU PINANG':'Butterworth, Penang, Malaysia',
 KEDAH:'Butterworth, Penang, Malaysia',PERLIS:'Butterworth, Penang, Malaysia',LABUAN:'Labuan, Malaysia'};
function portFor(text){
 const raw=String(text||'').replace(NOISE,' ');
 if(ALIASES[0][0].test(raw))return 'Port Klang, Selangor, Malaysia';
 const parts=raw.split(/\s*[,·|]\s*/).map(tidy).filter(Boolean);
 const state=(parts.find(p=>STATES.test(p))||'').toUpperCase();
 const pc=parts.find(p=>/^\d{5}\s+[A-Za-z]/.test(p));
 const town=(pc?pc.replace(/^\d{5}\s+/,''):(parts.filter(p=>!STATES.test(p)).slice(-1)[0]||'')).replace(/\s+(?:PORT|PELABUHAN)$/i,'');
 if((state==='SABAH'||state==='SARAWAK')&&town){const t=town[0].toUpperCase()+town.slice(1).toLowerCase();
  return (PORT_POINTS[t+' Port']?t+' Port':t)+', '+state[0]+state.slice(1).toLowerCase()+', Malaysia';}
 return MAIN_PORT[state]||'';
}
/* 1C23: a route already worked out (and saved in the database) for places the Google survey does not have yet */
function cached(origin,dest){const k=pairKey(origin,dest);const r=k&&routes&&routes.get(k);return r&&(r.status==='ok'||r.status==='manual')&&Number(r.km)>0?r:null;}
window.BMRoadKm={portFor,place,pairKey,isRoadFee,queries,lookup,confirmKm,loadRoutes,describe,cached,
 roadLeg};
})();
