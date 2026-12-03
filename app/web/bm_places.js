/* BoilerMech 1C38 — From / To like a map app, and the real road distance.
   BMPlaces.attach(input,{onPick,onClear,extra})  suggestions while typing: towns, ports, airports, industrial parks,
                                                 border crossings and postcodes (bm_places_data.js, instant, offline),
                                                 earlier picks, and more places from OpenStreetMap through the server
   BMPlaces.resolve(text)                         the place a free text clearly names (old trips, "Boilermech, Subang")
   BMPlaces.route(a,b)                            road distance + driving time (server: OSRM on OpenStreetMap roads)
   BMPlaces.routeCard(route,a,b,opt)              the distance card with a small route map
   Nobody types a distance: it is worked out from the two picked places. Styles: bm_places.css. */
(function(){
'use strict';
if(window.BMPlaces)return;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const SELF=(document.currentScript&&document.currentScript.src)||'';
const VER='1C38';
let data=null,rows=null,loading=null;
function load(){
  if(rows)return Promise.resolve(rows);
  if(loading)return loading;
  loading=new Promise((ok,bad)=>{
    if(window.BM_PLACES_DATA)return ok();
    const s=document.createElement('script');s.src=(SELF?SELF.replace(/bm_places\.js.*$/,''):'')+'bm_places_data.js?v='+VER;s.async=true;
    s.onload=()=>ok();s.onerror=()=>bad(new Error('Place list could not be loaded'));document.head.append(s);
  }).then(()=>{data=window.BM_PLACES_DATA;rows=data.p.map((r,i)=>{const kind=r[3][0],rank=+(r[3].slice(1)||0);
      const state=data.states[r[4]]||'';const al=r[5]||[];
      return {i,name:r[0],lat:r[1],lon:r[2],kind,rank,state,aliases:al,n:norm(r[0]),na:al.map(norm),ns:norm(state)}});
    const pc=new Map();for(const [k,v] of Object.entries(data.pc))for(const code of v.split(','))pc.set(code,+k);data.pcMap=pc;return rows});
  return loading;
}
function norm(s){return ' '+String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase()
  .replace(/[^a-z0-9]+/g,' ').replace(/\btanjong\b/g,'tanjung').replace(/\bayer\b/g,'air').replace(/\bsg\b/g,'sungai').replace(/\bkg\b/g,'kampung')
  .replace(/\bjln\b/g,'jalan').replace(/\bpt\b/g,'port').replace(/\bbt\b/g,'batu').replace(/\bpdg\b/g,'padang').replace(/\s+/g,' ').trim()+' '}
const KIND={t:'Town',p:'Port',a:'Airport',i:'Industrial area',b:'Border crossing',q:'Postcode area',o:'Place',r:'Used before'};
const COUNTRY={Singapore:'Singapore',Brunei:'Brunei','Southern Thailand':'Thailand'};
const areaOf=r=>r.state?(COUNTRY[r.state]?(r.state==='Southern Thailand'?'Thailand':r.state):r.state+', Malaysia'):'';
function local(q,n=8){
  const qn=norm(q).trim();if(!qn)return [];
  if(/^\d{3,5}$/.test(qn)&&data){
    const out=[],seen=new Set();
    for(const [code,i] of data.pcMap){if(!code.startsWith(qn))continue;if(seen.has(i))continue;seen.add(i);const r=rows[i];
      out.push({...pub(r),postcode:code,area:'Postcode '+code+' · '+areaOf(r)});if(out.length>=n)break}
    return out;
  }
  const toks=qn.split(' ');const out=[];
  for(const r of rows){
    let s=0;const hay=[r.n,...r.na];
    for(const h of hay){const b=h===r.n?0:-4;
      if(h===' '+qn+' ')s=Math.max(s,100+b);else if(h.startsWith(' '+qn))s=Math.max(s,82+b);else if(h.includes(' '+qn))s=Math.max(s,64+b);else if(qn.length>3&&h.includes(qn))s=Math.max(s,30+b)}
    if(!s&&toks.length>1){const all=hay.join(' ')+r.ns;if(toks.every(t=>all.includes(' '+t)))s=48}
    if(!s)continue;
    s+=r.rank*5+(r.kind==='q'?-6:0)+(r.state&&!COUNTRY[r.state]?2:0);
    if(/\b(port|pelabuhan)\b/.test(qn)&&r.kind==='p')s+=10;
    out.push([s,r]);
  }
  out.sort((a,b)=>b[0]-a[0]||a[1].name.length-b[1].name.length);
  const seen=new Set(),res=[];
  for(const [,r] of out){const k=r.name+'|'+r.state;if(seen.has(k))continue;seen.add(k);res.push(pub(r));if(res.length>=n)break}
  return res;
}
const pub=r=>({name:r.name,lat:r.lat,lon:r.lon,kind:r.kind,area:areaOf(r),approx:r.kind==='q',src:'list'});
/* the place a free text clearly names: the whole text (or its part before / after a comma) is a town, alias or port */
async function resolve(text){
  await load().catch(()=>null);if(!rows)return null;
  const t=String(text||'').trim();if(!t)return null;
  for(const part of [t,...t.split(/[,/(]|\s-\s/).map(x=>x.trim()).filter(Boolean)]){
    const pn=norm(part);
    const hit=rows.filter(r=>r.n===pn||r.na.includes(pn)).sort((a,b)=>b.rank-a.rank)[0];
    if(hit)return {...pub(hit),name:t,matched:hit.name};
  }
  return null;
}
/* earlier picks on this computer */
const RKEY='bmPlacesRecent';
function recent(){try{return JSON.parse(localStorage.getItem(RKEY)||'[]').filter(x=>x&&x.name&&isFinite(x.lat))}catch(_){return []}}
function remember(p){try{const l=recent().filter(x=>!(x.name===p.name&&Math.abs(x.lat-p.lat)<1e-4));l.unshift({name:p.name,lat:p.lat,lon:p.lon,area:p.area||'',kind:p.kind||'o'});localStorage.setItem(RKEY,JSON.stringify(l.slice(0,12)))}catch(_){}}

async function api(path){const r=await fetch(path,{credentials:'same-origin',cache:'no-store'});let d={};try{d=await r.json()}catch(_){}if(!r.ok)throw new Error(d.error||('Request failed ('+r.status+')'));return d}
const routeMem=new Map();
async function route(a,b){
  const k=[a.lat,a.lon,b.lat,b.lon].map(x=>Number(x).toFixed(5)).join(',');
  if(routeMem.has(k))return routeMem.get(k);
  const p=api('/api/places/route?'+new URLSearchParams({from:a.lat+','+a.lon,to:b.lat+','+b.lon})).then(d=>d.route).catch(e=>{
    routeMem.delete(k);const line=hav(a,b),km=line*(line>30?1.25:1.35);   // offline: estimate, clearly marked
    return {km:Math.round(km*10)/10,straightKm:Math.round(line*10)/10,carMin:Math.round(km/80*60),lorryMin:Math.round(km/60*60),estimated:true,
      source:'Estimated from the straight line — '+e.message,line:[[a.lat,a.lon],[b.lat,b.lon]],from:[a.lat,a.lon],to:[b.lat,b.lon]}});
  routeMem.set(k,p);return p;
}
function hav(a,b){const R=6371.0088,r=Math.PI/180;const dl=(b.lat-a.lat)*r,dn=(b.lon-a.lon)*r;const h=Math.sin(dl/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(dn/2)**2;return 2*R*Math.asin(Math.sqrt(h))}
const fmtKm=km=>km==null||!isFinite(km)?'—':(km>=100?Math.round(km).toLocaleString('en-MY'):Number(km).toLocaleString('en-MY',{maximumFractionDigits:1}))+' km';
const fmtDur=m=>{if(m==null||!isFinite(m))return '—';m=Math.round(m);const h=Math.floor(m/60),mm=m%60;return h?(h+' h'+(mm?' '+mm+' min':'')):mm+' min'};
/* what the trip is, for the boss at a glance */
function band(r){if(!r||r.noRoad)return null;const km=r.km,m=r.lorryMin;
  if(km<=60)return {k:'local',t:'Local delivery',d:'Same morning'};
  if(m<=8*60)return {k:'day',t:'Day trip',d:'Out and back can need 2 days when the return is empty'};
  if(m<=11*60)return {k:'long',t:'Long day',d:'Driver hours — one day out, return the next day'};
  return {k:'haul',t:'Long haul',d:'Overnight — expect driver allowance and an extra day'}}
/* ── the route map: a drawn map (coast, borders, towns) with street tiles over it when they load, the road as an
   animated line, A / B markers with names, the distance on the line, a scale bar. No map library. ── */
const geoSrc=()=>{try{return window.BMGeo||(window.parent!==window&&window.parent.BMGeo)||null}catch(_){return window.BMGeo||null}};
const MX=(lon,z)=>(lon+180)/360*256*2**z,MY=(lat,z)=>{const s=Math.sin(lat*Math.PI/180);return (0.5-Math.log((1+s)/(1-s))/(4*Math.PI))*256*2**z};
let mapSeq=0;const MAPS=new Map();
function mapHtml(r,a,b,w=640,h=320,opt={}){
  const dark=opt.dark!=null?opt.dark:document.documentElement.getAttribute('data-theme')==='dark';
  const mkey='m'+(++mapSeq);MAPS.set(mkey,{r,a,b,dark});if(MAPS.size>40)MAPS.delete(MAPS.keys().next().value);
  const pts=(r&&r.line&&r.line.length>1?r.line:[[a.lat,a.lon],[b.lat,b.lon]]).filter(p=>isFinite(p[0])&&isFinite(p[1]));
  let la0=Infinity,la1=-Infinity,lo0=Infinity,lo1=-Infinity;for(const [la,lo] of pts){la0=Math.min(la0,la);la1=Math.max(la1,la);lo0=Math.min(lo0,lo);lo1=Math.max(lo1,lo)}
  const padX=150,padY=110;let z=15;
  while(z>3&&((MX(lo1,z)-MX(lo0,z))>w-padX||(MY(la0,z)-MY(la1,z))>h-padY))z--;
  const cx=(MX(lo0,z)+MX(lo1,z))/2,cy=(MY(la0,z)+MY(la1,z))/2,ox=cx-w/2,oy=cy-h/2;
  const px=(la,lo)=>[MX(lo,z)-ox,MY(la,z)-oy];
  const f=v=>v.toFixed(1);
  // drawn base: sea, land, borders
  let base='';const G=geoSrc();
  if(G&&z<=8){const poly=pp=>pp.map(([lo,la])=>px(la,lo)).map(q=>f(q[0])+','+f(q[1])).join(' ');
    for(const g of G.REGION||[])if(g.k==='land'){const xs=g.pts.map(q=>q[0]),ys=g.pts.map(q=>q[1]);
      if(Math.max(...xs)<lo0-3||Math.min(...xs)>lo1+3||Math.max(...ys)<la0-3||Math.min(...ys)>la1+3)continue;
      base+=`<polygon points="${poly(g.pts)}" class="land"/>`}
    for(const l of G.BORDERS||[])base+=`<polyline points="${poly(l)}" class="border"/>`}
  // towns around the route (bigger ones), no overlaps
  let towns='';
  if(rows){const used=[];const near=(x,y)=>used.some(([ux,uy])=>Math.abs(ux-x)<92&&Math.abs(uy-y)<22);
    const [ax,ay]=px(a.lat,a.lon),[bx,by]=px(b.lat,b.lon);used.push([ax,ay],[bx,by],[ax+40,ay],[bx+40,by]);
    const cand=rows.filter(t=>t.kind==='t'&&(t.rank>=2||z>=9)).map(t=>({t,p:px(t.lat,t.lon)})).filter(({p})=>p[0]>24&&p[0]<w-70&&p[1]>18&&p[1]<h-22)
      .sort((x,y)=>y.t.rank-x.t.rank);
    let n=0;for(const {t,p} of cand){if(n>=9||near(p[0],p[1]))continue;used.push(p);n++;
      towns+=`<g class="town"><circle cx="${f(p[0])}" cy="${f(p[1])}" r="2.6"/><text x="${f(p[0]+6)}" y="${f(p[1]+4)}">${esc(t.name)}</text></g>`}}
  // street tiles (CARTO Voyager / Dark Matter, OpenStreetMap as second choice)
  const n2=2**z,tiles=[],hi=(window.devicePixelRatio||1)>1?'@2x':'';const sub='abcd';
  for(let tx=Math.floor(ox/256);tx<=Math.floor((ox+w)/256);tx++)for(let ty=Math.floor(oy/256);ty<=Math.floor((oy+h)/256);ty++){
    if(ty<0||ty>=n2)continue;const wx=((tx%n2)+n2)%n2;const sd=sub[(wx+ty)%4];
    const src=`https://${sd}.basemaps.cartocdn.com/${dark?'dark_all':'rastertiles/voyager'}/${z}/${wx}/${ty}${hi}.png`;
    const alt=`https://tile.openstreetmap.org/${z}/${wx}/${ty}.png`;
    tiles.push(`<img alt="" decoding="async" draggable="false" src="${src}" data-alt="${alt}" style="left:${Math.round(tx*256-ox)}px;top:${Math.round(ty*256-oy)}px" onload="this.classList.add('ok');this.closest('.bmp-map')&&this.closest('.bmp-map').classList.add('tiles')" onerror="if(!this.dataset.f){this.dataset.f=1;this.src=this.dataset.alt}else this.remove()">`)}
  // the road
  const P2=pts.map(([la,lo])=>px(la,lo));
  const d='M'+P2.map(q=>f(q[0])+','+f(q[1])).join('L');const s0=P2[0],e0=P2[P2.length-1];
  const est=r&&(r.estimated||r.noRoad);const id='bmpg'+(++mapSeq);
  // the distance on the middle of the line
  let mid=P2[Math.floor(P2.length/2)];if(P2.length===2)mid=[(s0[0]+e0[0])/2,(s0[1]+e0[1])/2];
  const kmTxt=r&&r.km!=null?fmtKm(r.km):r&&r.noRoad?'No road':'';
  // scale bar
  const mpp=156543.03392*Math.cos(((la0+la1)/2)*Math.PI/180)/2**z;let sk=[1,2,5,10,20,25,50,100,200,250,500,1000].find(k=>k*1000/mpp>=70)||1000;const sw=sk*1000/mpp;
  const label=(p,txt,sub,cls)=>{const right=p[0]<w-190;const tx=right?p[0]+16:p[0]-16;const anchor=right?'start':'end';
    const ty=Math.max(26,Math.min(h-30,p[1]-(cls==='a'?6:-6)));
    return `<g class="lbl ${cls}"><text x="${f(tx)}" y="${f(ty)}" text-anchor="${anchor}" class="n">${esc(txt)}</text>${sub?`<text x="${f(tx)}" y="${f(ty+14)}" text-anchor="${anchor}" class="s">${esc(sub)}</text>`:''}</g>`};
  return `<div class="bmp-map ${dark?'dk':''}" data-w="${w}" data-h="${h}" data-k="${mkey}" style="aspect-ratio:${w}/${h}"><div class="bmp-map-inner" style="width:${w}px;height:${h}px">
    <svg class="bmp-base" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><rect width="${w}" height="${h}" class="${base?'sea':'plain'}"/>${base?'':`<g class="grid">${Array.from({length:Math.ceil(w/40)},(_,i)=>`<path d="M${i*40},0V${h}"/>`).join('')}${Array.from({length:Math.ceil(h/40)},(_,i)=>`<path d="M0,${i*40}H${w}"/>`).join('')}</g>`}${base}${towns}</svg>
    <div class="bmp-tiles">${tiles.join('')}</div>
    <svg class="bmp-over" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Route from ${esc(a.name)} to ${esc(b.name)}${kmTxt?', '+esc(kmTxt):''}">
      <defs><linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${f(s0[0])}" y1="${f(s0[1])}" x2="${f(e0[0])}" y2="${f(e0[1])}"><stop offset="0" stop-color="#0b9e86"/><stop offset="1" stop-color="#4c6fff"/></linearGradient></defs>
      <path d="${d}" class="glow" stroke="url(#${id})"/><path d="${d}" class="halo"/>
      <path d="${d}" class="road ${est?'est':''}" stroke="url(#${id})" pathLength="1"/>
      ${kmTxt?`<g class="midtag" transform="translate(${f(mid[0])},${f(mid[1])})"><rect x="-38" y="-27" width="76" height="22" rx="11"/><text y="-12" text-anchor="middle">${esc(kmTxt)}</text></g>`:''}
      <g class="pin a" transform="translate(${f(s0[0])},${f(s0[1])})"><circle r="13" class="ring"/><circle r="9.5"/><text y="3.6" text-anchor="middle">A</text></g>
      <g class="pin b" transform="translate(${f(e0[0])},${f(e0[1])})"><circle r="13" class="ring"/><circle r="9.5"/><text y="3.6" text-anchor="middle">B</text></g>
      ${label(s0,a.name,a.area,'a')}${label(e0,b.name,b.area,'b')}
      <g class="scale" transform="translate(14,${h-16})"><rect x="-6" y="-17" width="${f(sw+52)}" height="24" rx="6"/><path d="M0,-4V0H${f(sw)}V-4"/><text x="${f(sw+6)}" y="0">${sk} km</text></g>
    </svg></div>
    <span class="bmp-attr">© OpenStreetMap contributors · © CARTO</span></div>`;
}
/* the map is drawn at a fixed size and scaled to its box */
let ro=null;
function fit(root){
  const maps=(root||document).querySelectorAll('.bmp-map[data-w]');
  if(!ro&&window.ResizeObserver)ro=new ResizeObserver(es=>{for(const e of es)scale(e.target)});
  for(const m of maps){scale(m);if(ro&&!m._bmpObs){m._bmpObs=1;ro.observe(m)}}
}
function scale(m){const w=+m.dataset.w||1,h=+m.dataset.h||1;const cw=m.clientWidth,ch=m.clientHeight;if(!m.firstElementChild||!cw)return;
  // a box of another shape gets the map drawn again for its own shape (nothing cut off)
  const v=MAPS.get(m.dataset.k);
  if(v&&ch&&Math.abs((cw/ch)/(w/h)-1)>0.06){const nw=Math.round(Math.min(1400,Math.max(520,cw))),nh=Math.round(nw*ch/cw);
    const t=document.createElement('div');t.innerHTML=mapHtml(v.r,v.a,v.b,nw,nh,{dark:v.dark});const nm=t.firstElementChild;
    m.dataset.w=nw;m.dataset.h=nh;m.dataset.k=nm.dataset.k;m.innerHTML=nm.innerHTML;return scale(m)}
  const inner=m.firstElementChild;
  const k=Math.max(cw/w,(ch||0)/h);inner.style.transform=`translate(${((cw-w*k)/2).toFixed(1)}px,${(((ch||h*k)-h*k)/2).toFixed(1)}px) scale(${k})`}
const gmaps=(a,b)=>'https://www.google.com/maps/dir/?api=1&origin='+a.lat+','+a.lon+'&destination='+b.lat+','+b.lon+'&travelmode=driving';
const SVG=(p,sz=16)=>`<svg viewBox="0 0 24 24" width="${sz}" height="${sz}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
const IC={road:'<path d="M5 21 9 3M19 21 15 3M12 4v2M12 10v3M12 17v3"/>',back:'<path d="M4 7h13a3 3 0 0 1 0 6H6M8 3 4 7l4 4"/>',clock:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  line:'<path d="M5 19 19 5"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="5" r="2"/>',truck:'<path d="M3 6h11v10H3zM14 9h4l3 3v4h-7"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/>',
  ext:'<path d="M14 4h6v6M20 4l-9 9M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>',full:'<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  moon:'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4 12H2M22 12h-2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>'};
const clockAdd=(h0,m)=>{const t=h0*60+Math.round(m);const d=Math.floor(t/1440),mm=t%1440;const hh=Math.floor(mm/60),mi=mm%60;
  return `${((hh+11)%12)+1}:${String(mi).padStart(2,'0')} ${hh<12?'am':'pm'}${d?` <em>+${d} day</em>`:''}`};
const CARDS=new Map();let cardSeq=0;
function routeCard(r,a,b,opt={}){
  const key='k'+(++cardSeq);CARDS.set(key,{r,a,b});if(CARDS.size>40)CARDS.delete(CARDS.keys().next().value);
  const dark=opt.dark!=null?opt.dark:document.documentElement.getAttribute('data-theme')==='dark';
  const ends=`<div class="bmp-ends"><div class="bmp-end a"><i>A</i><div><b title="${esc(a.name)}">${esc(a.name)}</b><span>${esc(a.area||'')}</span></div></div>
    <div class="bmp-arrow"><span></span>${r&&r.km!=null?`<em>${fmtKm(r.km)}</em>`:''}</div>
    <div class="bmp-end b"><i>B</i><div><b title="${esc(b.name)}">${esc(b.name)}</b><span>${esc(b.area||'')}</span></div></div></div>`;
  const head=`<div class="bmp-head">${ends}<div class="bmp-tools"><button type="button" class="bmp-tool" data-bmp-big title="Larger map">${SVG(IC.full,15)}<span>Larger map</span></button><a class="bmp-tool" href="${gmaps(a,b)}" target="_blank" rel="noopener noreferrer" title="Check the route in Google Maps">${SVG(IC.ext,15)}<span>Google Maps</span></a></div></div>`;
  if(!r)return `<div class="bmp-card wait ${dark?'dark':''}" data-bmp-key="${key}">${head}<div class="bmp-loading"><span class="bmp-spin"></span><span>Working out the road distance on the road map…</span></div></div>`;
  const stat=(icon,big,label,sub,cls='')=>`<div class="bmp-stat ${cls}"><i>${SVG(icon,17)}</i><div><span>${label}</span><b>${big}</b>${sub?`<small>${sub}</small>`:''}</div></div>`;
  let stats='';
  if(r.noRoad){
    stats=stat(IC.road,'No road','Between these places',esc(r.source||''),'bad')+stat(IC.line,fmtKm(r.straightKm),'Straight line','Sea freight or a ferry is needed');
  }else{
    const bd=band(r);const ratio=r.straightKm>0?r.km/r.straightKm:null;const start=8;
    stats=stat(IC.road,fmtKm(r.km),r.estimated?'Road distance · estimated':'Road distance','One way','hero')
      +stat(IC.back,fmtKm(r.km*2),'Return trip','Out and back')
      +stat(IC.truck,'≈ '+fmtDur(r.lorryMin),'Driving time by lorry','Car '+fmtDur(r.carMin))
      +stat(IC.clock,'8:00 am → '+clockAdd(start,r.lorryMin),'Leave at 8 → arrive','Without stops')
      +stat(IC.line,fmtKm(r.straightKm),'Straight line',ratio?`Road is ${ratio.toFixed(2)}× the straight line`:'')
      +(bd?`<div class="bmp-stat band ${bd.k}"><i>${SVG(bd.k==='haul'||bd.k==='long'?IC.moon:IC.sun,17)}</i><div><span>Trip</span><b>${bd.t}</b><small>${esc(bd.d)}</small></div></div>`:'');
  }
  return `<div class="bmp-card ${r.estimated?'est':''} ${r.noRoad?'noroad':''} ${dark?'dark':''}" data-bmp-key="${key}">${head}
    <div class="bmp-body">${opt.map===false?'':mapHtml(r,a,b,opt.w,opt.h,{dark})}<div class="bmp-stats">${stats}</div></div>
    <div class="bmp-src">${r.estimated?'⚠ ':SVG('<path d="M5 12.5 10 17l9-10"/>',13)}<span>${esc(r.source||'')}${r.check?' · <b>'+esc(r.check)+'</b>':''}</span></div></div>`;
}
/* the larger map */
document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('[data-bmp-big]');if(!t)return;const card=t.closest('.bmp-card');const v=card&&CARDS.get(card.dataset.bmpKey);if(!v)return;e.preventDefault();big({...v,dark:card.classList.contains('dark')})},true);
function big({r,a,b,dark}){
  const ov=document.createElement('div');ov.className='bmp-overlay'+(dark?' dark':'');ov.setAttribute('role','dialog');ov.setAttribute('aria-label','Route map');
  ov.innerHTML=`<div class="bmp-sheet"><div class="bmp-sheet-head"><b>${esc(a.name)} → ${esc(b.name)}</b>${r&&r.km!=null?`<span>${fmtKm(r.km)} · ≈ ${fmtDur(r.lorryMin)} by lorry</span>`:''}<a class="bmp-tool" href="${gmaps(a,b)}" target="_blank" rel="noopener noreferrer">${SVG(IC.ext,15)}<span>Google Maps</span></a><button type="button" class="bmp-x" aria-label="Close">✕</button></div>${mapHtml(r,a,b,1280,760,{dark})}</div>`;
  const close=()=>{ov.remove();removeEventListener('keydown',k,true)};const k=e=>{if(e.key==='Escape'){e.stopPropagation();close()}};
  ov.addEventListener('click',e=>{if(e.target===ov||e.target.closest('.bmp-x'))close()});addEventListener('keydown',k,true);
  document.body.append(ov);fit(ov);ov.querySelector('.bmp-x').focus();
}
/* ── the suggestion list ── */
let box=null,cur=null;
const ICON={t:'<path d="M3 21V9l6-4 6 4v12M9 21v-5h0M15 21h6V12l-6-3"/>',p:'<path d="M12 3v15M8 7h8M5 13a7 7 0 0 0 14 0M3 13h4M17 13h4"/>',a:'<path d="M3 13l18-6-6 14-3-6z"/>',
  i:'<path d="M3 21V11l5 3V11l5 3V7h3l1 14zM3 21h18"/>',b:'<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',q:'<path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.4"/>',
  o:'<path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.4"/>',r:'<path d="M12 7v5l3 2"/><circle cx="12" cy="12" r="8.5"/>'};
const ico=k=>`<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[k]||ICON.o}</svg>`;
function hl(name,q){const qn=String(q||'').trim();if(!qn)return esc(name);const i=name.toLowerCase().indexOf(qn.toLowerCase());if(i<0)return esc(name);return esc(name.slice(0,i))+'<mark>'+esc(name.slice(i,i+qn.length))+'</mark>'+esc(name.slice(i+qn.length))}
function isDark(el){let n=el;while(n&&n!==document.documentElement){const c=getComputedStyle(n).backgroundColor;const m=/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?/.exec(c);if(m&&(m[4]===undefined||+m[4]>0.4))return (0.299*m[1]+0.587*m[2]+0.114*m[3])<110;n=n.parentElement}return false}
function place(){if(!box||!cur)return;const r=cur.input.getBoundingClientRect();const vh=innerHeight;const below=vh-r.bottom;
  box.style.left=Math.max(8,Math.min(r.left,innerWidth-Math.max(r.width,320)-8))+'px';box.style.width=Math.max(r.width,320)+'px';
  if(below<200&&r.top>below){box.style.top='';box.style.bottom=(vh-r.top+6)+'px';box.style.maxHeight=Math.min(380,r.top-16)+'px'}
  else{box.style.bottom='';box.style.top=(r.bottom+6)+'px';box.style.maxHeight=Math.min(380,below-16)+'px'}}
function close(){if(box){box.hidden=true;box.innerHTML=''}if(cur){cur.input.setAttribute('aria-expanded','false');clearTimeout(cur.t)}cur=null}
function draw(){
  if(!cur)return;const {input,items,q,online,busy}=cur;
  if(!box){box=document.createElement('div');box.className='bmp-list';box.setAttribute('role','listbox');box.id='bmpList';document.body.append(box);
    box.addEventListener('mousedown',e=>e.preventDefault());
    box.addEventListener('click',e=>{const it=e.target.closest('[data-i]');if(it&&cur)pick(+it.dataset.i);const more=e.target.closest('[data-more]');if(more&&cur)online_(true)});
    addEventListener('scroll',()=>place(),true);addEventListener('resize',()=>place())}
  box.classList.toggle('dark',isDark(input));
  let h='',sec='';
  items.forEach((p,i)=>{const s=p.section||'';if(s!==sec){sec=s;if(s)h+=`<div class="bmp-sec">${esc(s)}</div>`}
    h+=`<div class="bmp-item ${i===cur.at?'on':''}" role="option" id="bmp-o${i}" aria-selected="${i===cur.at}" data-i="${i}">
      <span class="bmp-ico k-${p.kind||'o'}">${ico(p.section==='Recent'?'r':p.kind)}</span>
      <span class="bmp-txt"><b>${hl(p.name,q)}</b><small>${esc(p.area||'')}</small></span>
      <span class="bmp-kind">${esc(p.section==='Recent'?'Recent':(KIND[p.kind]||'Place'))}</span></div>`});
  if(busy)h+=`<div class="bmp-note"><span class="bmp-spin"></span>Searching OpenStreetMap…</div>`;
  else if(q.length>=3&&!online)h+=`<button type="button" class="bmp-more" data-more>${ico('o')}<span>Search more places for “${esc(q)}” — estates, mills, factories, streets</span></button>`;
  else if(online&&online.error)h+=`<div class="bmp-note">${esc(online.error)}</div>`;
  if(!items.length&&!busy&&q)h=(online&&!online.error?`<div class="bmp-note">No place called “${esc(q)}” — try the town or the postcode.</div>`:'')+h;
  if(!h){close();return}
  box.innerHTML=h;box.hidden=false;place();input.setAttribute('aria-expanded','true');
  const on=box.querySelector('.bmp-item.on');if(on)on.scrollIntoView({block:'nearest'});
  input.setAttribute('aria-activedescendant',cur.at>=0?'bmp-o'+cur.at:'');
}
function build(){
  if(!cur)return;const q=cur.input.value.trim();cur.q=q;
  let items=[];
  if(!q){items=[...recent().map(p=>({...p,section:'Recent'})),...(cur.opt.extra?cur.opt.extra():[]).map(p=>({...p,section:'Used in earlier trips'}))]
      .filter((p,i,a)=>a.findIndex(x=>x.name===p.name)===i).slice(0,10)}
  else{
    const rq=norm(q);
    const mine=[...recent(),...(cur.opt.extra?cur.opt.extra():[])].filter(p=>norm(p.name).includes(rq.trim())&&rq.trim()).slice(0,3).map(p=>({...p,section:'Recent'}));
    items=[...mine,...local(q,8).map(p=>({...p,section:'Places'}))];
    if(cur.online&&cur.online.q===q)items=items.concat((cur.online.places||[]).filter(p=>!items.some(x=>x.name===p.name&&Math.abs(x.lat-p.lat)<0.01)).map(p=>({...p,src:'osm',section:'More places · OpenStreetMap'})));
    items=items.filter((p,i,a)=>a.findIndex(x=>x.name===p.name&&Math.abs(x.lat-p.lat)<0.002)===i);
  }
  cur.items=items;cur.at=items.length&&q?0:-1;draw();
  clearTimeout(cur.t);
  if(q.length>=3&&!(cur.online&&cur.online.q===q)&&items.filter(x=>x.section==='Places').length<3)cur.t=setTimeout(()=>online_(),450);
}
async function online_(force){
  if(!cur)return;const q=cur.input.value.trim();if(q.length<3)return;const me=cur;
  me.busy=true;me.online=null;draw();
  let d;try{d=await api('/api/places/search?q='+encodeURIComponent(q))}catch(e){d={places:[],error:e.message}}
  if(cur!==me||me.input.value.trim()!==q)return;
  me.busy=false;me.online={q,places:d.places||[],error:d.error||''};build();
}
async function pick(i){
  if(!cur)return;const p=cur.items[i];if(!p)return;const {input,opt}=cur;
  let pl={name:p.name,lat:+p.lat,lon:+p.lon,area:p.area||'',kind:p.kind||'o',approx:!!p.approx};
  close();
  input.value=pl.name;input.dataset.placeLat=pl.lat;input.dataset.placeLon=pl.lon;input._bmPlace=pl;input._bmPicked=pl.name;
  input.classList.add('bmp-picked');
  input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));
  if(pl.approx){  // a postcode town without its own position: ask OpenStreetMap for the exact place first
    try{const d=await api('/api/places/search?q='+encodeURIComponent(pl.name+' '+(pl.area||'').replace(/^Postcode \d+ · /,'')));const best=(d.places||[]).find(x=>x.name.toLowerCase()===pl.name.toLowerCase());
      if(best)pl={...pl,lat:best.lat,lon:best.lon,approx:false}}catch(_){}
  }
  remember(pl);
  if(opt.onPick)opt.onPick(pl,input);
}
function attach(input,opt={}){
  if(!input||input._bmPlaces)return;input._bmPlaces=opt;
  input.setAttribute('autocomplete','off');input.setAttribute('role','combobox');input.setAttribute('aria-autocomplete','list');input.setAttribute('aria-controls','bmpList');input.setAttribute('aria-expanded','false');
  input.removeAttribute('list');
  if(opt.place){input._bmPlace=opt.place;input._bmPicked=opt.place.name;input.classList.add('bmp-picked')}
  const open=()=>{load().then(()=>{if(document.activeElement!==input)return;if(!cur||cur.input!==input)cur={input,opt,items:[],at:-1,q:'',online:null};build()}).catch(()=>{})};
  input.addEventListener('focus',open);
  input.addEventListener('input',e=>{
    if(input._bmPicked&&input.value!==input._bmPicked){input._bmPicked='';input._bmPlace=null;delete input.dataset.placeLat;delete input.dataset.placeLon;input.classList.remove('bmp-picked');if(opt.onClear)opt.onClear(input)}
    if(e.isTrusted)open()});
  input.addEventListener('keydown',e=>{
    if(!cur||cur.input!==input){if(e.key==='ArrowDown'){open();e.preventDefault()}return}
    const n=cur.items.length;
    if(e.key==='ArrowDown'){cur.at=n?(cur.at+1)%n:-1;draw();e.preventDefault()}
    else if(e.key==='ArrowUp'){cur.at=n?(cur.at-1+n)%n:-1;draw();e.preventDefault()}
    else if(e.key==='Enter'){if(cur.at>=0&&n){e.preventDefault();e.stopPropagation();pick(cur.at)}}
    else if(e.key==='Escape'){close();e.stopPropagation()}
  });
  input.addEventListener('blur',()=>setTimeout(()=>{if(cur&&cur.input===input&&document.activeElement!==input)close()},120));
}
setTimeout(()=>load().catch(()=>{}),0);   // the list is small and cached: ready before the first map / keystroke
window.BMPlaces={isDark,fit,load,search:(q,n)=>load().then(()=>local(q,n)),resolve,attach,route,routeCard,mapHtml,fmtKm,fmtDur,band,remember,close,KIND};
})();
