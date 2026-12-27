/* BoilerMech V164A/V164C — Insights: 3D logistics cost heat map (command-centre view).
   Presentation only. Uses exactly the same rows as the Insights charts
   (RECORDS + Journey filters + Insights filters) and adds map-only Area / Period / Colour
   choices. Supplier and Source are mirrored with the Insights filter controls. */
(()=>{'use strict';
const BM3D=window.BM3D,GEO=window.BMGeo;
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
const fmt=n=>(Number(n)||0).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const short=n=>{n=Number(n)||0;const a=Math.abs(n);return(a>=1e6?(n/1e6).toFixed(2)+'M':a>=1e4?(n/1e3).toFixed(0)+'K':a>=1e3?(n/1e3).toFixed(1)+'K':n.toFixed(0))};
const pct=v=>(v>0?'+':'')+(v*100).toFixed(1)+'%';
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const monthLabel=m=>m?MONTHS[+m.slice(5,7)-1]+' '+m.slice(0,4):'';
const VIEWS={my:{lon0:109,lat0:2.2,K:4.2,colR:.62,colH:18,heatR:3.4,bounds:[97.5,-6.5,121.5,9.5],title:'Malaysia and region'},world:{lon0:25,lat0:12,K:.52,colR:1.15,colH:30,heatR:5,bounds:[-180,-58,180,80],title:'World network'}};
const AREAS=[['all','All areas'],['peninsular','Peninsular Malaysia'],['east','East Malaysia (Sabah · Sarawak)'],['overseas','Overseas'],['r:Peninsular North','· Peninsular North'],['r:Peninsular Central','· Peninsular Central'],['r:Peninsular South','· Peninsular South (Johor)'],['r:East Coast','· East Coast'],['r:Sabah','· Sabah'],['r:Sarawak','· Sarawak']];
const st={selFee:'',selSup:'',selSort:'net',selAll:false,unit:'net',fopen:new Set(),clusters:null,cr:0,crT:0,ropen:new Set(),rmore:new Set(),collapsed:false,lyrOpen:true,rsort:'total',rall:false,view:'my',period:'all',anchor:null,color:'net',area:'all',layers:{heat:true,cols:true,hex:false,routes:true},rank:'region',site:'largest',sel:null,auto:true,tilt:true,data:null,built:false,theme:'dark'};
try{const sv=JSON.parse(localStorage.getItem('bmMapPrefs')||'{}');Object.assign(st.layers,sv.layers||{});['view','period','color','area','auto','tilt','collapsed','unit','lyrOpen'].forEach(k=>{if(sv[k]!==undefined)st[k]=sv[k]});
  if(sv.lyrOpen===undefined&&window.matchMedia&&matchMedia('(max-width:640px)').matches)st.lyrOpen=false}catch(e){}   // 1C49: a phone starts with the layer list folded (the map stays visible)
const save=()=>{try{localStorage.setItem('bmMapPrefs',JSON.stringify({layers:st.layers,view:st.view,period:st.period,color:st.color,area:st.area,auto:st.auto,tilt:st.tilt,collapsed:st.collapsed,unit:st.unit,lyrOpen:st.lyrOpen}))}catch(e){}};
const lab=(cls,html)=>{const w=document.createElement('div');w.className='bmm-lab';w.innerHTML=`<div class="${cls}">${html}</div>`;return w};
const proj=(lon,lat,v)=>{v=v||VIEWS[st.view];return[(lon-v.lon0)*v.K,-(lat-v.lat0)*v.K]};
const inView=(g,v)=>{const b=(v||VIEWS[st.view]).bounds;return g.lon>=b[0]&&g.lon<=b[2]&&g.lat>=b[1]&&g.lat<=b[3]};
const themeName=()=>document.documentElement.dataset.theme==='light'?'light':'dark';

/* ───── data ───── */
const UNPLACED='Not on the map';
const validMoney=r=>(!r.excludeOperationalCost||r.isExcelSource)&&typeof r.netRM==='number'&&Number.isFinite(r.netRM);
const monthOf=r=>{const d=String(r.invoiceDate||r.quoteDate||'');return/^\d{4}-\d{2}/.test(d)?d.slice(0,7):''};
const addMonths=(m,k)=>{let y=+m.slice(0,4),mo=+m.slice(5,7)-1+k;y+=Math.floor(mo/12);mo=((mo%12)+12)%12;return y+'-'+String(mo+1).padStart(2,'0')};
function areaOk(g){if(st.area==='all')return true;if(!g)return false;const my=g.country==='Malaysia';
  if(st.area==='peninsular')return my&&!['Sabah','Sarawak'].includes(g.region);if(st.area==='east')return my&&['Sabah','Sarawak'].includes(g.region);if(st.area==='overseas')return!my;
  if(st.area.startsWith('r:'))return g.region===st.area.slice(2);return true}
function compute(){const recs=typeof RECORDS!=='undefined'?RECORDS:[];const rows=[];
  for(const r of recs){let ok=false;try{ok=(typeof matches!=='function'||matches(r))&&(typeof window.bmInsightMatches!=='function'||window.bmInsightMatches(r))}catch(e){ok=false}if(ok&&validMoney(r))rows.push(r)}
  const months=[...new Set(rows.map(monthOf).filter(Boolean))].sort();const latest=months[months.length-1]||null;
  let anchor=st.anchor&&months.includes(st.anchor)?st.anchor:latest;if(!anchor)st.period='all';
  const len=st.period==='all'?0:+st.period;const cur=new Set(),prev=new Set();if(len&&anchor){for(let k=0;k<len;k++){cur.add(addMonths(anchor,-k));prev.add(addMonths(anchor,-k-len))}}
  const inCur=m=>!len||cur.has(m),inPrev=m=>len&&prev.has(m);
  const routes=new Map();const sites=new Map();let total=0,ptotal=0,lines=0,unplaced=0,unplacedV=0,placedV=0;const unplacedAt=new Map();const regions=new Map(),states=new Map(),sups=new Map();const trend=new Map();
  // 1D21: “PENANG” and “Penang” are one place — it was two destinations, each with a part of the cost
  const spelt=new Map(),low=t=>t.toLowerCase().replace(/\s+/g,' ');for(const r of rows)for(const v of [r.origin,r.dest]){const t=String(v||'').trim();if(!t)continue;const h=spelt.get(low(t));if(!h||!/[a-z]/.test(h)&&/[a-z]/.test(t)||!/[A-Z]/.test(h)&&/[A-Z]/.test(t))spelt.set(low(t),t)}
  const nice=v=>{const t=String(v||'').trim();return t?spelt.get(low(t))||t:''};
  for(const r of rows){const key=nice(r.dest)||'(no destination)';const g=key==='(no destination)'?null:GEO.geocode(key);
    const m=monthOf(r);const v=r.netRM;
    if(!areaOk(g))continue;
    if(m)trend.set(m,(trend.get(m)||0)+v);
    const c=inCur(m),p=inPrev(m);if(!c&&!p)continue;
    // 1C40: one route however its places are spelt (“ISPOC INTERGRATED …” = “ISPOC INTEGRATED …”) — the route survey's
    // place ids (BMRouteTable.canon), else the text as written
    if(c){const o=nice(r.origin)||'—',dk=key;const T=window.BMRouteTable;const co=T&&T.canon?T.canon(o):null,cdst=T&&T.canon?T.canon(dk):null;
      const rk=co&&cdst&&co!=='X'&&cdst!=='X'?'C:'+co+'\u0001'+cdst:o+'\u0001'+dk;let R=routes.get(rk);if(!R){R={key:rk,origin:o,dest:dk,v:0,n:0,min:Infinity,max:-Infinity,projects:new Set(),sups:new Map(),codes:new Map(),months:new Set(),last:''};routes.set(rk,R)}
      R.recs=R.recs||[];R.recs.push(r);R.v+=v;R.n++;R.min=Math.min(R.min,v);R.max=Math.max(R.max,v);if(r.shipment)R.projects.add(r.shipment);const sp=r.supplier||'—';R.sups.set(sp,(R.sups.get(sp)||0)+v);const cd=r.code||'—';R.codes.set(cd,(R.codes.get(cd)||0)+v);if(m){R.months.add(m);if(m>R.last)R.last=m}}
    // 1C41: a line whose place the map doesn't know still counts in the totals (the same RM and lines as “Fee by route”
    // and Cost Insights) — it just isn't drawn; the overview names those places
    if(!g){if(c){unplaced++;unplacedV+=v;total+=v;lines++;const u=unplacedAt.get(key)||{n:0,v:0};u.n++;u.v+=v;unplacedAt.set(key,u);
      regions.set(UNPLACED,(regions.get(UNPLACED)||0)+v);states.set(UNPLACED,(states.get(UNPLACED)||0)+v);sups.set(r.supplier||'—',(sups.get(r.supplier||'—')||0)+v)}
      if(p)ptotal+=v;continue}
    let s=sites.get(key);if(!s){s={key,geo:g,v:0,pv:0,n:0,sup:new Map(),codes:new Map(),projects:new Set(),recs:[]};sites.set(key,s)}
    if(c){s.v+=v;s.n++;s.recs.push(r);total+=v;placedV+=v;lines++;s.projects.add(r.shipment);s.sup.set(r.supplier||'—',(s.sup.get(r.supplier||'—')||0)+v);s.codes.set(r.code||'—',(s.codes.get(r.code||'—')||0)+v);
      regions.set(g.region,(regions.get(g.region)||0)+v);states.set(g.country==='Malaysia'?g.state:g.country,(states.get(g.country==='Malaysia'?g.state:g.country)||0)+v);sups.set(r.supplier||'—',(sups.get(r.supplier||'—')||0)+v)}
    if(p){s.pv+=v;ptotal+=v}}
  const list=[...sites.values()].filter(s=>s.v!==0||s.pv!==0);
  const tm=[];if(latest){for(let k=12;k>=0;k--)tm.push(addMonths(latest,-k))}
  return{routes:[...routes.values()],rows,list,total,ptotal,lines,unplaced,unplacedV,placedV,unplacedAt:[...unplacedAt.entries()].sort((a,b)=>b[1].v-a[1].v),regions,states,sups,months,latest,anchor,len,trend:tm.map(m=>[m,trend.get(m)||0]),active:list.filter(s=>s.v!==0).length}}

/* ───── DOM ───── */
let root,canvas,labelLayer,eng=null,orbit=null,tip,groups={},colObjs=[],hexObjs=[],routeObjs=[],heatObj=null,siteLabels=[];
function build(){const dash=$('#insightsView .bm-insight-dashboard');if(!dash||$('#bmCostMap'))return false;
  root=document.createElement('section');root.className='bmm';root.id='bmCostMap';root.setAttribute('aria-label','Logistics cost heat map');
  root.innerHTML=`<header class="bmm-top"><div class="bmm-title"><i class="bmm-dot"></i><h2>Logistics Cost Map</h2><span class="bmm-sub">Cost heat map · <b class="bmm-src">actual invoices</b> · from Subang</span></div>
   <div class="bmm-chips"><span class="bmm-clock">--:--:-- MYT</span><span class="bmm-range">—</span><span class="bmm-count">— sites</span><button type="button" class="bmm-tbtn" data-c="max" title="Full screen (Esc to close)" aria-label="Full screen">⤢ Full screen</button><button type="button" class="bmm-tbtn bmm-fold" data-c="collapse" aria-expanded="true">▴ Hide map</button></div></header>
   <div class="bmm-filters">
    <label class="bmm-f"><span>Area</span><select class="bmm-area">${AREAS.map(([v,t])=>`<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select></label>
    <label class="bmm-f"><span>Supplier</span><select class="bmm-sup"><option value="">All suppliers</option></select></label>
    <label class="bmm-f bmm-search-f"><span>Fee search</span><span class="bmm-search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg><input type="search" class="bmm-q" list="bmmFeeList" autocomplete="off" placeholder="Search a fee — B/L, THC, EDI, haulage, 04A…" aria-label="Search fees"><button type="button" class="bmm-q-x" data-c="qclear" aria-label="Clear search" hidden>×</button></span><datalist id="bmmFeeList"><option value="B/L fee"></option><option value="Telex release"></option><option value="THC"></option><option value="EDI"></option><option value="VGM"></option><option value="Declaration"></option><option value="Customs clearance"></option><option value="Haulage"></option><option value="Transport charges"></option><option value="Forwarding"></option><option value="Documentation fee"></option><option value="Handling"></option><option value="Seal fee"></option><option value="Storage"></option><option value="Demurrage"></option><option value="Detention"></option><option value="Wharfage"></option><option value="Ocean freight"></option><option value="Insurance"></option><option value="Fumigation"></option><option value="Crane"></option><option value="Stuffing"></option><option value="Unstuffing"></option><option value="Fuel surcharge"></option></datalist></label>
    <div class="bmm-f bmm-range-f"><span>Months, from and to</span><div class="bmm-rangesel"><select class="bmm-from" aria-label="From month"></select><i aria-hidden="true">→</i><select class="bmm-to" aria-label="To month"></select></div></div>
    <div class="bmm-f"><span>Period</span><div class="bmm-seg" data-k="period"><button data-v="1">Month</button><button data-v="3">3 months</button><button data-v="6">6 months</button><button data-v="all">All</button></div></div>
    <div class="bmm-f"><span>Colour</span><div class="bmm-seg" data-k="color"><button data-v="net">NET level</button><button data-v="delta">vs previous</button></div></div>
    <button type="button" class="bmm-clearf" data-c="clearf">Clear all filters</button>
   </div>
   <div class="bmm-jnote" hidden></div>
   <div class="bmm-body"><div class="bmm-stage"><canvas class="bmm-canvas" aria-hidden="true"></canvas><div class="bmm-labels" aria-hidden="true"></div>
     <div class="bmm-corner tl"></div><div class="bmm-corner tr"></div><div class="bmm-corner bl"></div><div class="bmm-corner br"></div>
     <div class="bmm-scan"><h3 class="bmm-vt">Malaysia and region</h3><b class="bmm-total">RM 0</b><span class="bmm-meta"></span></div>
     <div class="bmm-ctrl"><div class="bmm-views"><button data-view="my">Malaysia</button><button data-view="world">World</button></div>
      <button data-c="auto">⟳ Auto-rotate</button><button data-c="tilt">3D view</button><button data-c="fit">Fit view</button>
      <div class="bmm-layers"><button type="button" class="bmm-lyr-t" data-c="lyr" aria-expanded="true" title="Hide / show the layer list"><small>Layers</small><em class="bmm-lyr-n"></em><i class="bmm-lyr-ch" aria-hidden="true">▾</i></button><div class="bmm-lyr-list">${[['heat','Heat glow'],['cols','3D columns'],['hex','Hex clusters'],['routes','Routes from Subang']].map(([k,t])=>`<label><input type="checkbox" data-l="${k}"><i class="bmm-check" aria-hidden="true"></i><span>${t}</span></label>`).join('')}</div></div></div>
     <div class="bmm-legend"><small>One column per destination · height = NET · <b class="bmm-lg-mode">colour = NET level</b></small><div class="bmm-ramp"></div><div class="bmm-lg-ax"><span>Low</span><span>High</span></div></div>
     <div class="bmm-note"></div><div class="bmm-tip" role="tooltip" hidden></div><div class="bmm-fallback" hidden>3D map unavailable on this device — the rankings on the right still follow every filter.</div></div>
    <aside class="bmm-side">
     <section class="bmm-card"><h4>Cost overview<span class="bmm-scope"></span></h4><div class="bmm-ov"></div></section>
     <section class="bmm-card"><h4>Monthly trend<span>click a bar → that month</span></h4><div class="bmm-trend"></div></section>
     <section class="bmm-card"><h4>Ranking<span class="bmm-tabs" data-k="rank"><button data-v="region">Region</button><button data-v="state">State</button><button data-v="supplier">Supplier</button></span></h4><div class="bmm-rank"></div></section>
     <section class="bmm-card"><h4>Destinations<span class="bmm-tabs" data-k="site"><button data-v="largest">Largest</button><button data-v="rising">Rising</button><button data-v="falling">Falling</button></span></h4><div class="bmm-sites"></div></section>
    </aside></div>
   <section class="bmm-routes" aria-label="Fee by route"><header class="bmm-rt-h"><div><small>Fee by route</small><h3 class="bmm-rt-title">All fees</h3><span class="bmm-rt-sub"></span></div>
    <div class="bmm-rt-act"><span class="bmm-rt-sortl">Sort by</span><div class="bmm-tabs" data-k="rsort"><button data-v="total">Total</button><button data-v="avg">Avg / line</button><button data-v="lines">Lines</button></div><button type="button" class="bmm-tbtn" data-c="rcsv" title="One row per route">⇩ Routes CSV</button><button type="button" class="bmm-tbtn" data-c="lcsv" title="Every fee line, one row each">⇩ Lines CSV</button></div></header>
    <div class="bmm-unitbar"><span>Cost per</span><div class="bmm-seg bmm-unitseg" data-k="unit"><button data-v="net">Total NET</button><button data-v="km">per km</button><button data-v="kg">per kg</button><button data-v="t" title="Weight of the cargo (printed on the invoice or the project's cargo weight)">per tonne</button><button data-v="lt" title="Size of the lorry paid for (20 t, 10 t…) — not the cargo">per lorry t</button><button data-v="tkm" title="Lorry size × km: compares lorries of different sizes on different routes">per t·km</button><button data-v="m3">per m³</button><button data-v="ctr">per container</button><button data-v="trip">per trip</button></div><span class="bmm-unit-kpi" aria-live="polite"></span></div>
    <div class="bmm-rt"></div></section>`;
  dash.insertBefore(root,dash.firstChild);
  canvas=$('.bmm-canvas',root);labelLayer=$('.bmm-labels',root);tip=$('.bmm-tip',root);
  $('.bmm-area',root).value=AREAS.some(a=>a[0]===st.area)?st.area:'all';
  root.addEventListener('click',onClick);root.addEventListener('change',onChange);
  root.addEventListener('input',e=>{if(e.target.classList.contains('bmm-q')){$('.bmm-q-x',root).hidden=!e.target.value;setSearch(e.target.value,false)}});
  root.addEventListener('keydown',e=>{if(e.target.classList.contains('bmm-q')&&e.key==='Enter'){e.preventDefault();setSearch(e.target.value,true)}});
  $$('.bmm-layers input',root).forEach(i=>i.checked=!!st.layers[i.dataset.l]);paintLayers();
  syncMirrors();paintControls();
  setInterval(()=>{if(!root.isConnected||document.hidden)return;const d=new Date(),p=n=>String(n).padStart(2,'0');$('.bmm-clock',root).textContent=p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds())+' MYT'},1000);
  return true}
function paintControls(){$$('.bmm-seg[data-k="period"] button',root).forEach(b=>b.classList.toggle('on',String(st.period)===b.dataset.v));
  $$('.bmm-seg[data-k="color"] button',root).forEach(b=>b.classList.toggle('on',st.color===b.dataset.v));
  const basis=$('#bmInsightBasis')?.value||'ACTUAL';$$('.bmm-seg[data-k="basis"] button',root).forEach(b=>b.classList.toggle('on',basis===b.dataset.v));
  $$('.bmm-tabs[data-k="rank"] button',root).forEach(b=>b.classList.toggle('on',st.rank===b.dataset.v));$$('.bmm-tabs[data-k="rsort"] button',root).forEach(b=>b.classList.toggle('on',st.rsort===b.dataset.v));$$('.bmm-seg[data-k="unit"] button',root).forEach(b=>b.classList.toggle('on',st.unit===b.dataset.v));{const u=UNITS[st.unit];const t=$$('.bmm-tabs[data-k="rsort"] button',root);if(t.length===3){t[0].textContent=u?'NET':'Total';t[1].textContent=u?`RM / ${u.u}`:'Avg / line';t[2].textContent=u?'Shipments':'Lines'}}
  root.classList.toggle('bmm-collapsed',!!st.collapsed);const fold=$('.bmm-fold',root);fold.textContent=st.collapsed?'▾ Show map':'▴ Hide map';fold.setAttribute('aria-expanded',String(!st.collapsed));const ranged=customRange();if(ranged)$$('.bmm-seg[data-k="period"] button',root).forEach(b=>b.classList.remove('on'));$$('.bmm-tabs[data-k="site"] button',root).forEach(b=>b.classList.toggle('on',st.site===b.dataset.v));
  $$('.bmm-views button',root).forEach(b=>b.classList.toggle('on',st.view===b.dataset.view));$('[data-c="auto"]',root).classList.toggle('on',!!st.auto);$('[data-c="tilt"]',root).classList.toggle('on',!!st.tilt);
  $('.bmm-src',root).textContent=basis==='QUOTED'?'supplier quotations':'actual invoices';$('.bmm-lg-mode',root).textContent=st.color==='delta'?'colour = change vs previous period':'colour = NET level';
  $('.bmm-ramp',root).classList.toggle('delta',st.color==='delta');const ax=$$('.bmm-lg-ax span',root);ax[0].textContent=st.color==='delta'?'Lower':'Low';ax[1].textContent=st.color==='delta'?'Higher':'High'}
const monthEnd=m=>{const y=+m.slice(0,4),mo=+m.slice(5,7);return m+'-'+String(new Date(Date.UTC(y,mo,0)).getUTCDate()).padStart(2,'0')};
function customRange(){const per=$('#bmInsightPeriod'),f=$('#bmInsightFrom'),t=$('#bmInsightTo');return!!(per&&per.value==='dates'&&((f&&f.value)||(t&&t.value)))}
function allMonths(){const set=new Set();for(const r of (typeof RECORDS!=='undefined'?RECORDS:[])){const d=String(r.invoiceDate||'');if(/^\d{4}-\d{2}/.test(d))set.add(d.slice(0,7))}return[...set].sort()}
function syncRange(){const fs=$('.bmm-from',root),ts=$('.bmm-to',root);if(!fs||!ts)return;const ms=allMonths();const sig=ms.join(',');
  if(fs.dataset.sig!==sig){const opt=(ph)=>`<option value="">${ph}</option>`+ms.slice().reverse().map(m=>`<option value="${m}">${esc(monthLabel(m))}</option>`).join('');fs.innerHTML=opt('Any start');ts.innerHTML=opt('Any end');fs.dataset.sig=ts.dataset.sig=sig}
  const on=customRange();const f=on?($('#bmInsightFrom')?.value||'').slice(0,7):'',t=on?($('#bmInsightTo')?.value||'').slice(0,7):'';fs.value=ms.includes(f)?f:'';ts.value=ms.includes(t)?t:'';root.classList.toggle('bmm-ranged',on)}
/* V164D: one search box for fees — B/L, THC, EDI, a fee code (04A) or a pick from the list.
   It drives the Insights “Fee keyword”, so the map, the charts and the route table always agree. */
const searchTerm=v=>{v=String(v||'').trim();const m=v.match(/^([0-9]{2}[A-Z]{1,2})\s+·\s+/i);return m?m[1].toUpperCase():v};
let qTimer=0;function setSearch(v,now){const kw=$('#bmInsightKeyword');if(!kw)return;clearTimeout(qTimer);const go=()=>{const t=searchTerm(v);if(kw.value===t)return;kw.value=t;const fee=$('#bmInsightFee');if(t&&fee&&fee.value){fee.value=''}fire(kw)};if(now)go();else qTimer=setTimeout(go,280)}
function journeyActive(){if(typeof RECORDS==='undefined'||typeof matches!=='function')return null;let all=0,kept=0;for(const r of RECORDS){all++;try{if(matches(r))kept++}catch(e){}}
  if(kept>=all)return null;const S0=typeof S!=='undefined'?S:null,bits=[];if(S0){if(S0.destination&&S0.destination!=='all')bits.push('Destination: '+S0.destination);if(S0.origin&&S0.origin!=='all')bits.push('Origin: '+S0.origin);if(S0.shipment&&S0.shipment!=='all')bits.push('Project: '+S0.shipment);if(S0.service&&S0.service!=='all')bits.push('Service: '+S0.service);if(S0.status&&S0.status!=='all')bits.push('Status: '+S0.status);if(S0.supplier&&S0.supplier.size)bits.push('Supplier: '+[...S0.supplier].slice(0,2).join(', '));if(S0.search)bits.push('Search: '+S0.search);if(S0.fee)bits.push('Fee: '+S0.fee);if(S0.stages&&typeof STAGE_NAMES!=='undefined'&&S0.stages.size<Object.keys(STAGE_NAMES).length)bits.push(S0.stages.size+' stage(s)')}
  return{bits,kept,all}}
function journeyNote(){const el=$('.bmm-jnote',root);if(!el)return;const j=journeyActive();el.hidden=!j;if(!j){el.innerHTML='';return}
  el.innerHTML=`<span class="dot"></span><span><b>Journey filters are on</b> — the map only uses ${j.kept} of ${j.all} records${j.bits.length?` (${esc(j.bits.join(' · '))})`:''}.</span><button type="button" data-c="jclear">Show everything again</button>`}
function clearJourney(){const b=$('#resetTop')||$('#resetBtn');if(b)b.click();else if(typeof reset==='function')reset()}
function setRange(f,t){if(f&&t&&f>t){const x=f;f=t;t=x}const per=$('#bmInsightPeriod'),fi=$('#bmInsightFrom'),ti=$('#bmInsightTo');if(!per||!fi||!ti)return;
  fi.value=f?f+'-01':'';ti.value=t?monthEnd(t):'';per.value=(f||t)?'dates':'all';if(f||t){st.period='all';st.anchor=null;save()}fire(per)}
function syncMirrors(){syncRange();const kw=$('#bmInsightKeyword'),q=$('.bmm-q',root);if(kw&&q&&document.activeElement!==q)q.value=kw.value;if(q)$('.bmm-q-x',root).hidden=!q.value;
  const dl=$('#bmmFeeList');if(dl&&!dl.dataset.codes&&typeof SERVICES!=='undefined'){const used=new Set((typeof RECORDS!=='undefined'?RECORDS:[]).map(r=>r.code));dl.insertAdjacentHTML('beforeend',Object.entries(SERVICES).filter(([c])=>used.has(c)).map(([c,n])=>`<option value="${esc(c)} · ${esc(n)}"></option>`).join(''));dl.dataset.codes='1'}
  journeyNote();
const src=$('#bmInsightSupplier'),mine=$('.bmm-sup',root);if(src&&mine){const opts=[...src.options].map(o=>[o.value,o.textContent]);if([...mine.options].map(o=>o.value).join('\n')!==opts.map(o=>o[0]).join('\n'))mine.innerHTML=opts.map(([v,t])=>`<option value="${esc(v)}">${esc(t)}</option>`).join('');mine.value=src.value}}
function fire(el){el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))}
function onChange(e){const t=e.target;
  if(t.classList.contains('bmm-area')){st.area=t.value;save();refresh(true);return}
  if(t.classList.contains('bmm-from')||t.classList.contains('bmm-to')){setRange($('.bmm-from',root).value,$('.bmm-to',root).value);return}
  if(t.classList.contains('bmm-sup')){const src=$('#bmInsightSupplier');if(src){src.value=t.value;fire(src)}return}
  if(t.dataset.l){st.layers[t.dataset.l]=t.checked;save();applyLayers();paintLayers();return}}
function paintLayers(){const box=$('.bmm-layers',root);if(!box)return;box.classList.toggle('closed',!st.lyrOpen);const b=$('.bmm-lyr-t',box);b.setAttribute('aria-expanded',String(!!st.lyrOpen));$('.bmm-lyr-list',box).hidden=!st.lyrOpen;$('.bmm-lyr-n',box).textContent=st.lyrOpen?'':`${Object.values(st.layers).filter(Boolean).length} on`}
function onClick(e){const b=e.target.closest('button');if(!b||!root.contains(b))return;if(b.dataset.c==='lyr'){st.lyrOpen=!st.lyrOpen;save();paintLayers();return}const seg=b.closest('[data-k]');
  if(seg&&b.dataset.v!==undefined){const k=seg.dataset.k,v=b.dataset.v;
    if(k==='period'){st.period=v==='all'?'all':+v;if(st.period==='all')st.anchor=null;save();if(customRange())setRange('','');else refresh(true)}
    else if(k==='color'){st.color=v;save();refresh(false)}
    else if(k==='basis'){const src=$('#bmInsightBasis');if(src&&src.value!==v){src.value=v;fire(src)}}
    else if(k==='rank'){st.rank=v;renderSide()}else if(k==='rsort'){st.rsort=v;renderRoutes()}else if(k==='unit'){st.unit=v;st.ropen.clear();save();paintControls();renderRoutes()}else if(k==='site'){st.site=v;renderSide()}
    paintControls();return}
  if(b.dataset.view){if(st.view!==b.dataset.view){st.view=b.dataset.view;save();paintControls();rebuild()}return}
  if(b.dataset.c==='auto'){st.auto=!st.auto;save();if(orbit)orbit.auto=st.auto?.025:0;paintControls();return}
  if(b.dataset.c==='tilt'){st.tilt=!st.tilt;save();paintControls();fit(true);return}
  if(b.dataset.c==='collapse'){st.collapsed=!st.collapsed;save();paintControls();if(eng){eng.setActive(!st.collapsed&&active());if(!st.collapsed)setTimeout(()=>eng.resize(true),60)}return}
  if(b.dataset.c==='max'){toggleMax();return}
  if(b.dataset.c==='clearf'){st.area='all';$('.bmm-area',root).value='all';const sup=$('#bmInsightSupplier'),fee=$('#bmInsightFee'),kw=$('#bmInsightKeyword');if(sup)sup.value='';if(fee)fee.value='';if(kw)kw.value='';$('.bmm-q',root).value='';st.period='all';st.anchor=null;st.sel=null;st.ropen.clear();save();if(journeyActive())clearJourney();setRange('','');if(fee)fire(fee);if(kw)fire(kw);return}
  if(b.dataset.c==='jclear'){clearJourney();setTimeout(()=>refresh(true),80);return}
  if(b.dataset.c==='qclear'){$('.bmm-q',root).value='';setSearch('',true);return}
  if(b.dataset.c==='lcsv'){linesCsv();return}
  if(b.dataset.fdet!==undefined){const k=String(b.dataset.fdet);st.fopen.has(k)?st.fopen.delete(k):st.fopen.add(k);renderRoutes();return}
  if(b.dataset.frec!==undefined){if(typeof detail==='function')detail(b.dataset.frec);return}
  if(b.dataset.near!==undefined){selectSite(b.dataset.near,false);return}
  if(b.dataset.rdet!==undefined){const k=b.dataset.rdet;if(st.ropen.has(k))st.ropen.delete(k);else st.ropen.add(k);renderRoutes();return}
  if(b.dataset.rmore!==undefined){st.rmore.add(b.dataset.rmore);renderRoutes();return}
  if(b.dataset.c==='rcsv'){routesCsv();return}
  if(b.dataset.c==='rall'){st.rall=!st.rall;renderRoutes();return}
  if(b.dataset.fee!==undefined){$('.bmm-q',root).value=b.dataset.fee;setSearch(b.dataset.fee,true);return}
  if(b.dataset.route){const R=(st.data?.routes||[]).find(x=>x.key===b.dataset.route);if(R&&st.data.list.some(x=>x.key===R.dest)){if(st.collapsed){st.collapsed=false;save();paintControls();if(eng){eng.setActive(true);setTimeout(()=>eng.resize(true),60)}}selectSite(R.dest,true);$('.bmm-stage',root).scrollIntoView({behavior:reduce?'auto':'smooth',block:'center'})}return}
  if(b.dataset.c==='fit'){st.sel=null;fit(true);renderSide();return}
  if(b.dataset.month){st.anchor=b.dataset.month;if(st.period==='all')st.period=1;save();paintControls();refresh(true);return}
  if(b.dataset.site){selectSite(b.dataset.site,true);return}
  if(b.dataset.region){const v=AREAS.find(a=>a[0]==='r:'+b.dataset.region);if(v){st.area=v[0];$('.bmm-area',root).value=v[0];save();refresh(true)}return}
  if(b.dataset.supplier){const src=$('#bmInsightSupplier');if(src&&[...src.options].some(o=>o.value===b.dataset.supplier)){src.value=src.value===b.dataset.supplier?'':b.dataset.supplier;fire(src)}return}
  if(b.dataset.journey){goJourney(b.dataset.journey);return}
  if(b.dataset.clear==='sel'){st.sel=null;st.selFee=st.selSup='';st.selAll=false;renderSide();highlight();return}
  if(b.dataset.selfee!==undefined){st.selFee=st.selFee===b.dataset.selfee?'':b.dataset.selfee;st.selAll=false;renderSide();return}
  if(b.dataset.selsup!==undefined){st.selSup=st.selSup===b.dataset.selsup?'':b.dataset.selsup;st.selAll=false;renderSide();return}
  if(b.dataset.selsort!==undefined){st.selSort=b.dataset.selsort;renderSide();return}
  if(b.dataset.selclear!==undefined){st.selFee=st.selSup='';renderSide();return}
  if(b.dataset.selall!==undefined){st.selAll=!st.selAll;renderSide();return}}
function goJourney(dest){if(root&&root.classList.contains('bmm-max'))toggleMax(false);const sel=$('#destination');if(!sel)return;if(![...sel.options].some(o=>o.value===dest)){alert('This destination is not in the Journey filter list.');return}sel.value=dest;fire(sel);const tab=[...document.querySelectorAll('.viewtab[data-view="journey"]')].find(x=>x.offsetParent)||document.querySelector('.viewtab[data-view="journey"]');if(tab)tab.click();setTimeout(()=>document.querySelector('.workspace')?.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start'}),250)}

/* ───── 3D map ───── */
const MAPTHEME={dark:{bg:'#0f1a2c',fog:'#0f1a2c',land:'#22304a',land2:'#1c2840',coast:'#6f8fd6',border:'#4a5b7d',ocean:'#121d31',grid:'#1b2740',grid2:'#26344f',label:'dark'},
                light:{bg:'#f3f5f8',fog:'#f3f5f8',land:'#ffffff',land2:'#f1f3f7',coast:'#8796b1',border:'#b5bfd0',ocean:'#edf0f5',grid:'#e2e6ed',grid2:'#d2d8e2',label:'light'}};
// 1C88: one hue for "how much" (pale to deep cobalt in the light theme, dim to bright in the dark one) — no rainbow
const SEQ={light:[[0,'#c9d6f2'],[.4,'#6f95e6'],[.75,'#1d4fb8'],[1,'#15336f']],dark:[[0,'#2b3c5e'],[.4,'#3f68c4'],[.75,'#7aa2ff'],[1,'#d3e0ff']]};
const HEAT={light:[[0,[201,214,242]],[.45,[111,149,230]],[.8,[29,79,184]],[1,[21,51,111]]],dark:[[0,[33,48,82]],[.45,[63,104,196]],[.8,[122,162,255]],[1,[211,224,255]]]};
function seqCol(k){const R=SEQ[st.theme]||SEQ.dark;k=Math.max(0,Math.min(1,k));let j=0;while(j<R.length-2&&k>R[j+1][0])j++;const a=R[j],b=R[j+1];return BM3D.mix(a[1],b[1],Math.max(0,Math.min(1,(k-a[0])/((b[0]-a[0])||1))))}
function initEngine(){if(!BM3D||!BM3D.supported()){root.classList.add('bmm-no3d');$('.bmm-fallback',root).hidden=false;return false}
  st.theme=themeName();const T=MAPTHEME[st.theme];
  eng=BM3D.create(canvas,{theme:Object.assign({},BM3D.world?BM3D.world.themes[st.theme]:{},{bg:T.bg,fog:T.fog,fogNear:150,fogFar:520,bloom:st.theme==='light'?.35:.9}),labelLayer,dprMax:1.75,fov:36,far:1400});
  if(!eng){root.classList.add('bmm-no3d');$('.bmm-fallback',root).hidden=false;return false}
  orbit=new BM3D.Orbit(eng,{target:[0,0,0],distance:120,theta:0,phi:.95,minDist:14,maxDist:700,minPhi:.03,maxPhi:1.4,autoRotate:st.auto?.025:0,damping:.1,onHint:()=>{const n=$('.bmm-note',root);n.textContent='Ctrl + scroll to zoom · drag to rotate · right-drag to pan';n.classList.add('on');clearTimeout(n.t);n.t=setTimeout(()=>n.classList.remove('on'),2200)}});
  canvas.addEventListener('pointermove',onMove);canvas.addEventListener('pointerleave',()=>{tip.hidden=true;hover(null)});canvas.addEventListener('pointerup',e=>{if(orbit.moved())return;const k=pickSite(e);if(k)selectSite(k,false);});
  eng.onFrame(frame);eng.start();window.BM_MAP_ENGINE=eng;return true}
function clear(){if(!eng)return;for(const c of [...eng.scene.children])eng.remove(c);eng.clearLabels();colObjs=[];hexObjs=[];routeObjs=[];heatObj=null;siteLabels=[];groups={}}
function landGeo(polys,v,h){const B=new BM3D.Builder();for(const poly of polys){const pts=poly.pts.map(p=>proj(p[0],p[1],v));B.add(BM3D.geo.extrude(pts,h,{axis:'y',bottom:false}),null,'#ffffff',0)}return B.build()}
function rebuild(){if(!eng)return;clear();st.theme=themeName();const T=MAPTHEME[st.theme];const v=VIEWS[st.view];
  eng.theme=Object.assign({},eng.theme,BM3D.world?BM3D.world.themes[st.theme]:{},{bg:T.bg,fog:T.fog,fogNear:st.view==='world'?260:150,fogFar:st.view==='world'?900:520,bloom:st.theme==='light'?.35:.9,rimC:st.theme==='light'?'#8fa8de':'#7aa2ff'});
  const polys=st.view==='world'?GEO.WORLD.concat(GEO.REGION):GEO.REGION;
  // V1C·12: land as terrain (relief, beaches, the real mountain ranges) under a see-through sea — bm_terrain.js.
  // The flat land and the grid ocean stay as the fallback when terrain cannot be built here.
  // V1C·15: back to the earlier flat map (land, coastline glow, grid sea) — the relief terrain is switched off
  const USE_TERRAIN=false;let TR=null;if(USE_TERRAIN&&window.BMTerrain)try{TR=window.BMTerrain.build(eng,{polys,proj:(lon,lat)=>proj(lon,lat,v),inv:(x,z)=>[x/v.K+v.lon0,-z/v.K+v.lat0],bounds:v.bounds,theme:st.theme,view:st.view,cell:st.view==='world'?.5:.38});for(const m of TR.meshes)eng.add(m)}catch(e){TR=null;try{console.error('Insights map · terrain',e)}catch(_){}}
  st.hAt=TR?TR.heightAt:null;const lift=(x,z,d)=>st.hAt?Math.max(.3,st.hAt(x,z)+(d||0)):.35+(d||0);
  if(TR){const step=st.view==='world'?30:5,[w0,s0,e0,n0]=v.bounds,G2=[];
    for(let lon=Math.ceil(w0/step)*step;lon<=e0;lon+=step){const a=proj(lon,n0,v),b=proj(lon,s0,v);G2.push([[a[0],.02,a[1]],[b[0],.02,b[1]]])}
    for(let lat=Math.ceil(s0/step)*step;lat<=n0;lat+=step){const a=proj(w0,lat,v),b=proj(e0,lat,v);G2.push([[a[0],.02,a[1]],[b[0],.02,b[1]]])}
    const gl=eng.mesh(BM3D.geo.lines(G2),{type:'unlit',color:st.theme==='light'?'#7f97ad':'#6f8fb0',opacity:st.theme==='light'?.3:.16,blend:'alpha',depthWrite:false});gl.order=1;eng.add(gl)}
  else{const ocean=eng.mesh(BM3D.geo.plane(3000,3000,1,1),{type:'ground',color:T.ocean,lineC:T.grid,lineC2:T.grid2,cell:st.view==='world'?v.K*10:v.K,major:5,fade:st.view==='world'?520:260,lineK:st.theme==='light'?.6:.55});ocean.order=-10;eng.add(ocean);
    const land=eng.mesh(landGeo(polys,v,.35),{type:'std',color:T.land,rim:.35,spec:.05});land.position=[0,-.02,0];eng.add(land);
    const coast=eng.mesh(BM3D.geo.lines(polys.map(p=>p.pts.map(q=>{const a=proj(q[0],q[1],v);return[a[0],.36,a[1]]})),true),{type:'unlit',color:T.coast,opacity:st.theme==='light'?.85:.55,blend:st.theme==='light'?'alpha':'add',depthWrite:false,bloomK:.5});coast.order=3;eng.add(coast)}
  // borders lie on the ground: each line follows the terrain
  const drape=l=>{const out=[];for(let i=0;i<l.length;i++){const a=proj(l[i][0],l[i][1],v);if(i){const b=proj(l[i-1][0],l[i-1][1],v),n=Math.max(1,Math.ceil(Math.hypot(a[0]-b[0],a[1]-b[1])/.35));
      for(let k=1;k<n;k++){const x=b[0]+(a[0]-b[0])*k/n,z=b[1]+(a[1]-b[1])*k/n;out.push([x,lift(x,z,.05),z])}}out.push([a[0],lift(a[0],a[1],.05),a[1]])}return out};
  if(st.view==='my'){const bd=eng.mesh(BM3D.geo.lines(GEO.BORDERS.map(drape)),{type:'unlit',color:T.border,opacity:TR?.55:.7,blend:st.theme==='light'?'alpha':'add',depthWrite:false,bloomK:.15});bd.order=3;eng.add(bd);
    for(const [t,lon,lat,lvl] of GEO.LABELS_REGION){const el=lab('bmm-geo l'+lvl,esc(t));const a=proj(lon,lat,v);eng.label(el,[a[0],.6,a[1]])}
    for(const [t,lon,lat] of GEO.CITIES){if(lat>9.5)continue;const el=lab('bmm-city','<i></i>'+esc(t));const a=proj(lon,lat,v);eng.label(el,[a[0],.5,a[1]],{collide:true,prio:-1,ax:0,ay:.5})}}
  else{for(const [t,lon,lat] of [['AFRICA',20,5],['ASIA',95,40],['EUROPE',15,50],['SOUTH AMERICA',-60,-15],['NORTH AMERICA',-100,45],['OCEANIA',134,-25],['INDIAN OCEAN',75,-15],['PACIFIC OCEAN',-150,0],['ATLANTIC OCEAN',-35,10]]){const el=lab('bmm-geo l'+(t.includes('OCEAN')?4:1),esc(t));const a=proj(lon,lat,v);eng.label(el,[a[0],.6,a[1]])}}
  // origin beacon (BoilerMech, Subang)
  const o=proj(GEO.ORIGIN.lon,GEO.ORIGIN.lat,v),oy=lift(o[0],o[1],0)-.35;const ob=eng.mesh(BM3D.geo.sprites([{pos:[0,1.2,0],size:st.view==='world'?4:2.2,color:st.theme==='light'?'#1d4fb8':'#7aa2ff'}]),{type:'sprite',blend:st.theme==='light'?'premul':'add',depthWrite:false,soft:2,core:.8,bloomK:1.4});ob.position=[o[0],oy,o[1]];eng.add(ob);
  const ring=eng.mesh(BM3D.geo.ring(.9,1.15,48),{type:'unlit',color:st.theme==='light'?'#1d4fb8':'#7aa2ff',blend:st.theme==='light'?'premul':'add',depthWrite:false,bloomK:1});ring.position=[o[0],oy+.47,o[1]];eng.add(ring);groups.originRing=ring;
  const oel=lab('bmm-origin','BoilerMech · Subang');eng.label(oel,[o[0],2.2,o[1]],{collide:true,prio:1e12});
  st.built=true;refresh(false);fit(false,true)}
function fit(tilt,first){if(!orbit)return;const v=VIEWS[st.view];const my=st.view==='my';
  let tgt=my?[-7,0,-3]:[22,0,-4];let dist=my?84:132;const aspect=(eng.w||900)/(eng.h||600);
  // 1C87: the world view takes in every place with a cost and BoilerMech, so no route line runs off the screen
  if(!my&&st.data&&st.data.list){const ps=st.data.list.filter(s=>s.v>0&&s.geo&&inView(s.geo,v)).map(s=>proj(s.geo.lon,s.geo.lat,v)).concat([proj(GEO.ORIGIN.lon,GEO.ORIGIN.lat,v)]);
    const xs=ps.map(p=>p[0]),zs=ps.map(p=>p[1]),x0=Math.min(...xs),x1=Math.max(...xs),z0=Math.min(...zs),z1=Math.max(...zs);
    if(x1-x0>60){tgt=[(x0+x1)/2,0,(z0+z1)/2];const vh=2*Math.tan(18*Math.PI/180);   // the camera sees 36° high
      dist=Math.max(dist,Math.min(560,Math.max((x1-x0)/(vh*aspect),(z1-z0)/vh)*1.18))}}
  else if(aspect<1.5)dist*=1.5/aspect;
  const phi=st.tilt?(my?.88:.7):.04,theta=st.tilt?-.05:0;orbit.home={target:tgt,dist,theta,phi};
  if(first&&!reduce){orbit.target=tgt.slice();orbit.dist=dist*1.6;orbit.theta=-.6;orbit.phi=.55;orbit.flyTo({target:tgt,distance:dist,theta,phi},2400)}else orbit.flyTo({target:tgt,distance:dist,theta,phi},reduce?10:1100);void v}
function colorFor(s,max,maxD){if(st.color==='delta'){const d=s.v-s.pv;if(!st.data.len)return'#94a3b8';const k=Math.max(-1,Math.min(1,d/(maxD||1)));const lt=st.theme==='light';return k>=0?BM3D.hex(BM3D.mix('#94a3b8',lt?'#b4322a':'#ff7b72',k)):BM3D.hex(BM3D.mix('#94a3b8',lt?'#1d4fb8':'#7aa2ff',-k))}
  return BM3D.hex(seqCol(Math.pow(Math.max(0,s.v)/(max||1),.55)))}
let unitCyl=null,unitHex=null;
// V1C: nearby destinations share one pillar (no forest of thin columns around Klang Valley). The radius follows
// the camera distance, so zooming in splits a pillar back into its destinations.
function clusterR(){const my=st.view==='my';const d=orbit?orbit.dist:(my?84:132);const base=my?84:132;const k=d/base;
  const steps=my?[.5,1,2.2,3.2]:[1.4,2.6,4.2,6];const lim=[.45,.75,1.15];let i=0;while(i<lim.length&&k>lim[i])i++;return steps[i]}
function clusterSites(vis,v,R){const out=[];for(const s of vis.slice().sort((a,b)=>b.v-a.v)){const p=proj(s.geo.lon,s.geo.lat,v);let best=null,bd=R*R;
    for(const c of out){const dx=c.p[0]-p[0],dz=c.p[1]-p[1],d=dx*dx+dz*dz;if(d<bd){bd=d;best=c}}
    if(best){best.sites.push(s);best.v+=s.v;best.pv+=s.pv;best.n+=s.n}else out.push({key:s.key,lead:s,geo:s.geo,p,sites:[s],v:s.v,pv:s.pv,n:s.n})}
  return out}
/* 1C87 · what a column stands for: places of one country → the biggest place, with how many places; places of several
   countries → the two biggest countries (a world view puts Malaysia and Sumatra in one column) */
function clusterName(c){if(c.sites.length<2)return c.geo.place;const by=new Map();for(const s of c.sites){const k=s.geo.country||'—';by.set(k,(by.get(k)||0)+s.v)}
  const cs=[...by.entries()].sort((a,b)=>b[1]-a[1]).map(x=>x[0]);return cs.length===1?c.geo.place:cs.slice(0,2).join(' · ')+(cs.length>2?` +${cs.length-2}`:'')}
function placeColumns(){if(!eng)return;const v=VIEWS[st.view],D=st.data;for(const o of colObjs){eng.remove(o.mesh);eng.remove(o.base);if(o.cap)eng.remove(o.cap)}colObjs=[];for(const L of siteLabels){L.el.remove();const i=eng.labels.indexOf(L);if(i>=0)eng.labels.splice(i,1)}siteLabels=[];
  unitCyl=unitCyl||BM3D.geo.cyl(1,1,1,20,{flat:false});const vis=D.list.filter(s=>inView(s.geo,v)&&s.v>0);st.cr=clusterR();const cl=clusterSites(vis,v,st.cr);st.clusters=new Map(cl.map(c=>[c.key,c]));st.siteCol=new Map();for(const c of cl)for(const x of c.sites)st.siteCol.set(x.key,c.key);
  const max=Math.max(1,...cl.map(c=>c.v));const maxD=Math.max(1,...cl.map(c=>Math.abs(c.v-c.pv)));const light=st.theme==='light';
  for(const c of cl){const col=colorFor(c,max,maxD);const h=Math.max(.8,Math.pow(c.v/max,.62)*v.colH);const r=v.colR*(c.sites.length>1?.95:.72);
    /* V1C·4: solid pillars — no glow, no white cap, no bloom; the colour alone carries the cost level */
    const y0=st.hAt?Math.max(.3,st.hAt(c.p[0],c.p[1])-.03):.35;
    const m=eng.mesh(unitCyl,{type:'std',color:col,emissive:col,emissiveK:light?.14:.2,rim:light?.25:.2,spec:.35,opacity:1,noBloom:true});m.position=[c.p[0],y0,c.p[1]];m.scale=[r,.01,r];m.pickable=true;m.userData={site:c.key,cluster:c.key};eng.add(m);
    const base=eng.mesh(BM3D.geo.sprites([{pos:[0,.2,0],size:r*(c.sites.length>1?5.2:3.8),color:col}]),{type:'sprite',blend:'alpha',depthWrite:false,soft:2.4,core:.1,noBloom:true,opacity:light?.26:.22});base.position=[c.p[0],y0,c.p[1]];eng.add(base);
    const cap=null;
    colObjs.push({mesh:m,base,cap,site:c,h,cur:0,col})}
  colObjs.sort((a,b)=>b.site.v-a.site.v);colObjs.slice(0,st.view==='world'?8:10).forEach(o=>{const c=o.site,more=c.sites.length-1;
    const el=lab('bmm-pin',`<b>${esc(clusterName(c))}${more?`<em title="${more+1} places in this column">${more+1} places</em>`:''}</b><span>RM ${short(c.v)}</span>`);const L=eng.label(el,()=>[o.mesh.position[0],o.mesh.position[1]+o.cur+1.2,o.mesh.position[2]],{collide:true,prio:c.v});siteLabels.push(L)});
  buildHex(vis,Math.max(1,...vis.map(s=>s.v)));buildRoutes(cl);buildHeat(vis,Math.max(1,...vis.map(s=>s.v)));applyLayers();highlight()}
function buildHex(vis,max){for(const o of hexObjs)eng.remove(o.mesh);hexObjs=[];const v=VIEWS[st.view];const size=st.view==='world'?6:2.4;const cells=new Map();
  for(const s of vis){const p=proj(s.geo.lon,s.geo.lat,v);const q=(p[0]*Math.sqrt(3)/3-p[1]/3)/size,r=(p[1]*2/3)/size;let rx=Math.round(q),rz=Math.round(r),ry=Math.round(-q-r);const dx=Math.abs(rx-q),dz=Math.abs(rz-r),dy=Math.abs(ry+q+r);if(dx>dy&&dx>dz)rx=-ry-rz;else if(dy<=dz)rz=-rx-ry;const k=rx+','+rz;const c=cells.get(k)||{q:rx,r:rz,v:0,n:0};c.v+=s.v;c.n++;cells.set(k,c)}
  unitHex=unitHex||BM3D.geo.cyl(1,1,1,6,{flat:true});const hmax=Math.max(1,...[...cells.values()].map(c=>c.v));
  for(const c of cells.values()){const x=size*Math.sqrt(3)*(c.q+c.r/2),z=size*1.5*c.r;const col=BM3D.hex(seqCol(Math.pow(c.v/hmax,.55)));const h=Math.max(.3,Math.pow(c.v/hmax,.75)*v.colH*.8);
    const m=eng.mesh(unitHex,{type:'std',color:col,emissive:col,emissiveK:.25,rim:.7,opacity:.92});m.position=[x,st.hAt?Math.max(.3,st.hAt(x,z)-.03):.35,z];m.rotation=[0,Math.PI/6,0];m.scale=[size*.92,.01,size*.92];eng.add(m);hexObjs.push({mesh:m,h,cur:0})}}
/* 1C87 · a route line runs from BoilerMech to the column it is about: one line per column (the places grouped into one
   column share it), ending on the ground where the column stands — before, a line went to every place of a group, so the
   lines ended beside the columns, several to one group */
function buildRoutes(cl){for(const o of routeObjs)eng.remove(o);routeObjs=[];const v=VIEWS[st.view];const o=proj(GEO.ORIGIN.lon,GEO.ORIGIN.lat,v);
  const gy=(x,z)=>st.hAt?Math.max(.3,st.hAt(x,z)-.03):.35,y0=gy(o[0],o[1]);
  const top=cl.slice().sort((a,b)=>b.v-a.v).slice(0,st.view==='world'?24:30);
  for(const c of top){const p=c.p;const d=Math.hypot(p[0]-o[0],p[1]-o[1]);if(d<1.2)continue;const y1=gy(p[0],p[1]);const hgt=Math.min(st.view==='world'?40:16,1.5+d*.32);const pts=[];for(let i=0;i<=48;i++){const t=i/48;pts.push([o[0]+(p[0]-o[0])*t,y0+(y1-y0)*t+Math.sin(t*Math.PI)*hgt,o[1]+(p[1]-o[1])*t])}
    // 1C75: on the light map an added glow is white on white — the routes are drawn darker and blended there
    const lt=st.theme==='light';
    const m=eng.mesh(BM3D.geo.tube(pts,(st.view==='world'?.16:.07)*(lt?1.35:1),5),{opacity:1,type:'flow',color:lt?'#1d4fb8':'#7aa2ff',color2:lt?'#6f95e6':'#d3e0ff',blend:lt?'premul':'add',depthWrite:false,speed:st.view==='world'?14:6,dash:st.view==='world'?14:5,duty:.3,base:lt?.42:.16,edge:0,bloomK:lt?.25:.7});m.order=4;m.userData={route:c.key};eng.add(m);routeObjs.push(m)}}
function buildHeat(vis,max){if(heatObj){eng.remove(heatObj);heatObj=null}const v=VIEWS[st.view];const b=v.bounds;const a=proj(b[0],b[3],v),c=proj(b[2],b[1],v);const W=c[0]-a[0],H=c[1]-a[1];
  const TW=st.view==='world'?1024:640,TH=Math.round(TW*H/W);const k=TW/W;
  const pts=vis.map(s=>{const p=proj(s.geo.lon,s.geo.lat,v);const f=Math.max(0,s.v)/max;return{x:(p[0]-a[0])*k,y:(p[1]-a[1])*k,v:Math.pow(f,.45),r:v.heatR*k*(1+Math.pow(f,.5)*1.4)}});
  const cv=BM3D.heatCanvas([TW,TH],pts,HEAT[st.theme]||HEAT.dark);const g=BM3D.geo.plane(W,H,1,1);// uv: u along +x (west→east), v along +z (north→south) = canvas rows
  heatObj=eng.mesh(g,{type:'tex',tex:cv,blend:st.theme==='light'?'premul':'add',depthWrite:false,opacity:st.theme==='light'?.6:.95,bloomK:.55});/* 1C75: light map — blended, not added (white on white) */heatObj.position=[a[0]+W/2,.42,a[1]+H/2];heatObj.order=2;eng.add(heatObj)}
function applyLayers(){const L=st.layers;for(const o of colObjs){o.mesh.visible=L.cols&&!L.hex;o.base.visible=L.cols&&!L.hex;if(o.cap)o.cap.visible=L.cols&&!L.hex}for(const o of hexObjs)o.mesh.visible=!!L.hex;for(const o of routeObjs)o.visible=!!L.routes;if(heatObj)heatObj.visible=!!L.heat;for(const S of siteLabels)S.when=()=>(L.cols&&!L.hex)}
function frame(t,dt){const k=Math.min(1,dt*3.2);if(st.built&&st.data&&orbit&&!st.crT){const r=clusterR();if(r!==st.cr){st.crT=setTimeout(()=>{st.crT=0;placeColumns()},220)}}
  for(const o of colObjs){if(Math.abs(o.h-o.cur)>.001){o.cur+=(o.h-o.cur)*k;o.mesh.scale=[o.mesh.scale[0],o.cur,o.mesh.scale[2]];o.mesh.dirty=true;if(o.cap){o.cap.position=[o.cap.position[0],.36+o.cur,o.cap.position[2]];o.cap.dirty=true}}
    const want=st.sel===o.site.key?1:st.hover===o.site.key?.7:0;o.mesh.hi=(o.mesh.hi||0)+(want-(o.mesh.hi||0))*Math.min(1,dt*8)}
  for(const o of hexObjs){if(Math.abs(o.h-o.cur)>.001){o.cur+=(o.h-o.cur)*k;o.mesh.scale=[o.mesh.scale[0],o.cur,o.mesh.scale[2]];o.mesh.dirty=true}}
  // 1C87: the column pointed at or chosen — its route line stays bright, the other lines fade, so it is clear where it goes
  {const f=st.hover||st.sel,fc=f?((st.siteCol&&st.siteCol.get(f))||f):'';for(const m of routeObjs){const want=!fc?1:(m.userData&&m.userData.route===fc?1:.14),cur=m.mat.opacity==null?1:m.mat.opacity;
    if(Math.abs(want-cur)>.005){m.mat.opacity=cur+(want-cur)*Math.min(1,dt*8);m.dirty=true}}}
  if(groups.originRing){const s=1+((t*.6)%1)*2.2;groups.originRing.scale=[s,1,s];groups.originRing.mat.opacity=1-((t*.6)%1);groups.originRing.dirty=true}}
function pickSite(e){if(!eng)return null;const h=eng.pick(e.clientX,e.clientY,o=>o.userData&&o.userData.site&&o.visible);return h?h.obj.userData.site:null}
function hover(k){if(st.hover===k)return;st.hover=k;canvas.style.cursor=k?'pointer':''}
function onMove(e){if(e.buttons){tip.hidden=true;return}const k=pickSite(e);hover(k);if(!k){tip.hidden=true;return}const s=st.data.list.find(x=>x.key===k);if(!s){tip.hidden=true;return}
  const C=st.clusters&&st.clusters.get(k);if(C&&C.sites.length>1){const r0=canvas.getBoundingClientRect();
    tip.innerHTML=`<b>${esc(C.geo.place)} area</b><small>${C.sites.length} destinations in this pillar · zoom in to split</small><div><span>NET</span><em>RM ${fmt(C.v)}</em></div><div><span>Fee lines</span><em>${C.n}</em></div>${C.sites.slice(0,6).map(x=>`<div><span>${esc(x.key)}</span><em>RM ${short(x.v)}</em></div>`).join('')}${C.sites.length>6?`<div><span>+ ${C.sites.length-6} more</span><em></em></div>`:''}`;
    tip.hidden=false;const x=e.clientX-r0.left,y=e.clientY-r0.top;tip.style.left=Math.min(r0.width-260,x+16)+'px';tip.style.top=Math.max(8,y-20)+'px';return}
  const r=canvas.getBoundingClientRect();const topSup=[...s.sup.entries()].sort((a,b)=>b[1]-a[1])[0];const topCode=[...s.codes.entries()].sort((a,b)=>b[1]-a[1])[0];const d=st.data.len?(s.pv?((s.v-s.pv)/Math.abs(s.pv)):null):null;
  tip.innerHTML=`<b>${esc(s.key)}</b><small>${esc(s.geo.place)} · ${esc(s.geo.region)}${s.geo.precision!=='place'?' · approx. position':''}</small><div><span>NET</span><em>RM ${fmt(s.v)}</em></div><div><span>Fee lines</span><em>${s.n}</em></div>${topSup?`<div><span>Top supplier</span><em>${esc(topSup[0])}</em></div>`:''}${topCode?`<div><span>Top fee</span><em>${esc(topCode[0])}</em></div>`:''}${d!==null?`<div><span>vs previous</span><em class="${d>0?'up':'down'}">${pct(d)}</em></div>`:''}`;
  tip.hidden=false;const x=e.clientX-r.left,y=e.clientY-r.top;tip.style.left=Math.min(r.width-240,x+16)+'px';tip.style.top=Math.max(8,y-20)+'px'}
function selectSite(key,fly){if(st.sel!==key){st.selFee=st.selSup='';st.selAll=false}st.sel=key;const s=st.data&&st.data.list.find(x=>x.key===key);if(s&&fly&&orbit){const v=VIEWS[st.view];if(!inView(s.geo,v)&&st.view==='my'){st.view='world';paintControls();rebuild()}const p=proj(s.geo.lon,s.geo.lat,VIEWS[st.view]);orbit.flyTo({target:[p[0],2,p[1]],distance:st.view==='world'?70:34,theta:orbit.theta,phi:.85},reduce?10:1300)}renderSide();highlight()}
function highlight(){/* column highlight is animated in frame() */}

/* ───── side panel ───── */
function renderSide(){const D=st.data;if(!D)return;const basis=$('#bmInsightBasis')?.value||'ACTUAL';const supName=$('#bmInsightSupplier')?.value||'';
  const areaName=(AREAS.find(a=>a[0]===st.area)||['','All areas'])[1].replace(/^· /,'');
  const periodName=rangeText();const feeName=$('#bmInsightFee')?.value||'';
  $('.bmm-scope',root).textContent=areaName;
  const chg=D.len&&D.ptotal?((D.total-D.ptotal)/Math.abs(D.ptotal)):null;
  const avg=D.active?D.placedV/D.active:0;
  $('.bmm-ov',root).innerHTML=`<div class="bmm-chiprow"><span>${esc(areaName)}</span><span>${esc(supName||'All suppliers')}</span>${feeName?`<span class="fee">${esc(feeName)}</span>`:''}${($('#bmInsightKeyword')?.value||'').trim()?`<span class="fee">“${esc($('#bmInsightKeyword').value.trim())}”</span>`:''}<span>${esc(periodName)}</span></div>
   <div class="bmm-ov-g"><div><small>${basis==='QUOTED'?'Quoted NET':'Invoice NET'} · ${esc(periodName)}</small><b class="big">RM ${fmt(D.total)}</b><span>${chg===null?(D.len?'No previous-period data':customRange()?'Custom month range':'All dates — no previous period'):`vs previous period <em class="${chg>0?'up':'down'}">${pct(chg)}</em> (RM ${fmt(D.ptotal)})`}</span></div>
   <div><small>Active destinations</small><b class="mid">${D.active}</b><span>Avg per destination RM ${short(avg)}</span></div></div>
   ${D.unplaced?`<details class="bmm-unplaced"><summary>${D.unplaced} line${D.unplaced>1?'s':''} · RM ${fmt(D.unplacedV)} counted but not on the map</summary><p>Their place isn't known to the map (for example the address isn't printed on the invoice):</p><ul>${D.unplacedAt.slice(0,8).map(([k,u])=>`<li><span>${esc(k)}</span><b>${u.n} · RM ${fmt(u.v)}</b></li>`).join('')}${D.unplacedAt.length>8?`<li><span>… ${D.unplacedAt.length-8} more</span></li>`:''}</ul></details>`:''}
   ${basis==='QUOTED'&&st.period!=='all'?'<p class="bmm-warn">Supplier quotations have no invoice date — choose “All” period to see them.</p>':''}
   ${st.sel?siteCard(D.list.find(s=>s.key===st.sel)):''}`;
  // trend
  const tmax=Math.max(1,...D.trend.map(x=>Math.abs(x[1])));const curSet=new Set();if(D.len&&D.anchor)for(let k=0;k<D.len;k++)curSet.add(addMonths(D.anchor,-k));
  $('.bmm-trend',root).innerHTML=D.trend.length?`<div class="bmm-bars">${D.trend.map(([m,v],i)=>`<button data-month="${m}" class="${curSet.has(m)?'on':''}" title="${esc(monthLabel(m))} · RM ${fmt(v)}"><i style="height:${Math.max(2,Math.abs(v)/tmax*100).toFixed(1)}%"></i><span>${i%2?'':m.slice(2,4)+'/'+m.slice(5,7)}</span></button>`).join('')}</div><div class="bmm-ax"><span>RM ${short(tmax)}</span><span>${esc(monthLabel(D.trend[0][0]))} → ${esc(monthLabel(D.trend[D.trend.length-1][0]))}</span></div>`:'<p class="bmm-empty">No dated records in this scope.</p>';
  // ranking
  const src=st.rank==='region'?D.regions:st.rank==='state'?D.states:D.sups;const arr=[...src.entries()].sort((a,b)=>b[1]-a[1]).slice(0,8);const rmax=Math.max(1,...arr.map(x=>Math.abs(x[1])));
  $('.bmm-rank',root).innerHTML=arr.length?arr.map(([k,v])=>`<button class="bmm-row${k===UNPLACED?' x':''}" ${k===UNPLACED?'disabled title="Lines whose place the map does not know"':st.rank==='region'?`data-region="${esc(k)}"`:st.rank==='supplier'?`data-supplier="${esc(k)}"`:''}><span class="n">${esc(k)}</span><span class="bar"><i style="width:${(Math.abs(v)/rmax*100).toFixed(1)}%"></i></span><b>${short(v)}</b></button>`).join(''):'<p class="bmm-empty">No data.</p>';
  // sites
  let sl=D.list.slice();if(st.site==='largest')sl.sort((a,b)=>b.v-a.v);else if(st.site==='rising')sl=sl.filter(s=>s.v-s.pv>0).sort((a,b)=>(b.v-b.pv)-(a.v-a.pv));else sl=sl.filter(s=>s.v-s.pv<0).sort((a,b)=>(a.v-a.pv)-(b.v-b.pv));
  $('.bmm-sites',root).innerHTML=(st.site!=='largest'&&!D.len)?'<p class="bmm-empty">Choose Month, 3 or 6 months to compare with the previous period.</p>':sl.slice(0,8).map((s,i)=>`<button class="bmm-site ${st.sel===s.key?'on':''}" data-site="${esc(s.key)}"><span class="i">${String(i+1).padStart(2,'0')}</span><span class="t"><b>${esc(s.key)}</b><small>${esc(s.geo.place)} · ${esc([...s.sup.entries()].sort((a,b)=>b[1]-a[1])[0]?.[0]||'')}</small></span><em>${st.site==='largest'?short(s.v):(s.v-s.pv>0?'+':'')+short(s.v-s.pv)}</em></button>`).join('')||'<p class="bmm-empty">No destinations.</p>';
  // header chips
  $('.bmm-range',root).textContent=D.months.length?`${D.months[0]} → ${D.months[D.months.length-1]}`:'No dated records';$('.bmm-count',root).textContent=`${D.active} sites · ${basis==='QUOTED'?'quoted':'actual'}`;
  $('.bmm-total',root).textContent='RM '+fmt(D.total);$('.bmm-meta',root).textContent=`${periodName} · ${D.active} active · ${D.lines} lines${D.unplaced?' · '+D.unplaced+' not on the map':''}${chg!==null?' · '+pct(chg):''}`;$('.bmm-vt',root).textContent=VIEWS[st.view].title;
  const off=D.list.filter(s=>s.v>0&&!inView(s.geo,VIEWS.my)).length;const note=$('.bmm-note',root);if(st.view==='my'&&off){note.innerHTML=`<button data-view="world">+${off} overseas destination${off>1?'s':''} — open World view →</button>`;note.classList.add('on','sticky')}else if(note.classList.contains('sticky')){note.classList.remove('sticky','on');note.innerHTML=''}}
/* 1C23: the fee lines behind a destination's total — one row each, with its km and RM per km; a click opens the source */
function selLines(s){const svc=typeof SERVICES!=='undefined'?SERVICES:{};const T=window.BMRouteTable;
  let L=(s.recs||[]).filter(r=>(!st.selFee||(r.code||'—')===st.selFee)&&(!st.selSup||(r.supplier||'—')===st.selSup));
  const km=r=>{const rt=T&&T.forRecord(r);if(!rt||!(rt.km>0))return null;return rt.mode==='road'&&T.isTrip(r)?rt.km*T.trips(r):rt.km};
  const dk=r=>String(r.invoiceDate||r.quoteDate||'');
  L=L.slice().sort((a,b)=>st.selSort==='date'?dk(b).localeCompare(dk(a)):st.selSort==='km'?((b.netRM/(km(b)||Infinity))-(a.netRM/(km(a)||Infinity))):b.netRM-a.netRM);
  const tot=L.reduce((x,r)=>x+r.netRM,0);const show=st.selAll?L:L.slice(0,12);
  const filt=st.selFee||st.selSup;
  return`<div class="bmm-sellines"><div class="hd"><small>${L.length} FEE LINE${L.length===1?'':'S'}${filt?' · '+esc([st.selFee,st.selSup].filter(Boolean).join(' · ')):''} · RM ${fmt(tot)}</small>
    <span class="srt">${[['net','Largest'],['date','Latest'],['km','RM/km']].map(([v,t])=>`<button type="button" data-selsort="${v}" class="${st.selSort===v?'on':''}">${t}</button>`).join('')}${filt?'<button type="button" data-selclear="1">Show all</button>':''}</span></div>
   <ol>${show.map(r=>{const k=km(r);return`<li><button type="button" data-frec="${esc(r.id)}" title="Open the full source of this line">
     <span class="l1"><b>${esc(r.code||'—')}</b> ${esc(svc[r.code]||r.service||'')}<em>RM ${fmt(r.netRM)}</em></span>
     <span class="l2">${esc(dk(r)||'no date')} · ${esc(r.shipment||r.projectNo||'—')} · ${esc(r.invoiceRef||'—')} · ${esc(r.supplier||'—')}</span>
     <span class="l3">${esc(String(r.description||'').slice(0,90))}${k?` <i>${k.toLocaleString('en-MY')} km · RM ${(r.netRM/k).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}/km</i>`:''}</span></button></li>`}).join('')||'<li class="none">No line with this filter.</li>'}</ol>
   ${L.length>12?`<button type="button" class="more" data-selall="1">${st.selAll?'Show the first 12':'Show all '+L.length+' lines'}</button>`:''}</div>`}
function siteCard(s){if(!s)return'';const sups=[...s.sup.entries()].sort((a,b)=>b[1]-a[1]).slice(0,3);const codes=[...s.codes.entries()].sort((a,b)=>b[1]-a[1]).slice(0,4);const svc=typeof SERVICES!=='undefined'?SERVICES:{};
  return`<div class="bmm-selcard"><div class="h"><small>SELECTED DESTINATION</small><button data-clear="sel" aria-label="Clear selection">×</button></div><b>${esc(s.key)}</b><span>${esc(s.geo.place)} · ${esc(s.geo.region)}${s.geo.precision!=='place'?' · approx.':''}</span>
   <div class="g"><div><small>NET</small><em>RM ${fmt(s.v)}</em></div><div><small>Lines</small><em>${s.n}</em></div><div><small>Projects</small><em>${s.projects.size}</em></div></div>
   ${sups.length?`<p><small>Suppliers · click to show only one</small>${sups.map(([n,v])=>`<button type="button" class="chip ${st.selSup===n?'on':''}" data-selsup="${esc(n)}">${esc(n)} · ${short(v)}</button>`).join('')}</p>`:''}${codes.length?`<p><small>Top fees · click to show only one</small>${codes.map(([c,v])=>`<button type="button" class="chip ${st.selFee===c?'on':''}" data-selfee="${esc(c)}" title="${esc(svc[c]||'')}">${esc(c)} · ${short(v)}</button>`).join('')}</p>`:''}
   ${selLines(s)}
   ${(()=>{const C=st.clusters&&st.clusters.get(s.key);return C&&C.sites.length>1?`<p class="bmm-near"><small>Same pillar · ${C.sites.length} destinations · RM ${short(C.v)}</small>${C.sites.map(x=>`<button type="button" data-near="${esc(x.key)}"><span>${esc(x.key)}</span><em>${short(x.v)}</em></button>`).join('')}</p>`:''})()}
   <button class="go" data-journey="${esc(s.key)}">Show in Journey →</button></div>`}

/* ───── V164C: full screen, fee by route ───── */
let maxHome=null;
function toggleMax(on){const want=on===undefined?!root.classList.contains('bmm-max'):on;if(want===root.classList.contains('bmm-max'))return;
  /* an ancestor with a transform would trap position:fixed, so the map moves to <body> while full screen */
  if(want){maxHome=document.createComment('bmm-home');root.before(maxHome);document.body.append(root)}else if(maxHome&&maxHome.parentNode){maxHome.replaceWith(root);maxHome=null}
  root.classList.toggle('bmm-max',want);root.scrollTop=0;requestAnimationFrame(()=>{root.scrollTop=0});document.documentElement.classList.toggle('bmm-max-open',want);
  const b=$('[data-c="max"]',root);b.textContent=want?'✕ Exit full screen':'⤢ Full screen';if(want&&st.collapsed){st.collapsed=false;paintControls()}if(eng){eng.setActive(true);setTimeout(()=>{eng.resize(true);fit(true)},80)}}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&root&&root.classList.contains('bmm-max'))toggleMax(false)});
function routeRows(){const D=st.data;if(!D)return[];const arr=(D.routes||[]).filter(R=>R.n);const k=st.rsort;
  arr.sort((a,b)=>k==='avg'?(b.v/b.n)-(a.v/a.n):k==='lines'?b.n-a.n||b.v-a.v:b.v-a.v);return arr}
function rangeText(){const D=st.data;if(customRange()){const f=($('#bmInsightFrom')?.value||'').slice(0,7),t=($('#bmInsightTo')?.value||'').slice(0,7);return`${f?monthLabel(f):'start'} → ${t?monthLabel(t):'latest'}`}
  return D&&D.len?(D.len===1?monthLabel(D.anchor):`${D.len} months to ${monthLabel(D.anchor)}`):'All dates'}
/* ───── V164E: cost per km / kg / tonne / m³ / container / trip ─────
   Line measures (fee distance, billed weight / CBM, containers, trips) divide that fee line.
   Shipment measures (printed invoice weight / volume, project cargo weight) are counted ONCE per shipment:
   the NET of every fee line of that shipment on the route is divided by the shipment's own weight / volume. */
const UNITS={km:{u:'km',name:'distance'},kg:{u:'kg',name:'weight'},t:{u:'tonne',name:'weight'},lt:{u:'lorry t',name:'lorry size'},tkm:{u:'t·km',name:'lorry size and km'},m3:{u:'m³',name:'volume'},ctr:{u:'container',name:'container count'},trip:{u:'trip',name:'trip count'}};
const posNum=v=>{const n=Number(v);return Number.isFinite(n)&&n>0?n:null};
const CTR_UOM=/^(?:PER\s*)?(?:CONTAINERS?|CONTR|CONT|CTRS?|TEU|FEU|(?:20|40|45)\s*'?\s*(?:FT|GP|HC|DG|FR|OT|LL|RF)?(?:\s*'?\s*(?:GP|HC|DG|FR|OT|LL))?(?:\s*(?:GP|HC|DG|FR|OT|LL))?)$/;
const shipKey=r=>'S:'+(r.shipment||r.projectNo||'')+'|'+(r.invoiceRef||'');
function measureOf(r,u){const a=r.anchors||{},sa=r.shipmentAnchors||{},uom=String(r.uom||'').trim().toUpperCase(),q=posNum(r.quantity);let v;
  if(u==='km'){
    /* 1C39: the km a fee is divided by comes from one place, BMRouteTable.feeKm — the same as the fee's details and its
       map card: the km on the fee line; a lorry line = the road it drives (factory → port, port → site, or the whole
       road route) × trips; any other fee shares the whole route of its shipment, once per shipment. */
    const f=window.BMRouteTable&&BMRouteTable.feeKm?BMRouteTable.feeKm(r):null;if(!f||!(f.total>0))return null;
    if(f.billed)return{v:f.total,scope:'line',src:f.label||'Fee distance (km)'};
    if(f.scope==='line')return{v:f.total,scope:'line',src:(f.trips>1?f.trips+' trips × ':'')+f.label};
    return{v:f.km,scope:'ship',key:'K:'+(r.shipment||r.projectNo||'')+'|'+f.key,src:'Route of the shipment — '+f.label}}
  /* 1C40: the lorry paid for — its rated tonnes (20 t, 10 t …, never the cargo) × trips, and × the km it drives */
  if(u==='lt'||u==='tkm'){const T=window.BMRouteTable;const L=T&&T.lorryT?T.lorryT(r):null;if(!L)return null;
    if(u==='lt'){const t=T.isTrip(r)?T.trips(r):1;return{v:L.t*t,scope:'line',src:L.label+(t>1?' × '+t+' trips':'')+' — '+L.src}}
    const f=T.feeKm(r);if(!f||!(f.total>0)||f.scope!=='line')return null;
    return{v:L.t*f.total,scope:'line',src:L.label+' × '+(f.trips>1?f.trips+' trips × ':'')+f.km.toLocaleString('en-MY',{maximumFractionDigits:1})+' km — '+f.label}}
  if(u==='kg'||u==='t'){const d=u==='t'?1000:1;
    v=posNum(a.chargeableWeightKg)||posNum(a.weightKg)||(q&&/^(?:PER\s*)?KGS?$/.test(uom)?q:null)||(q&&/^(?:PER\s*)?(?:MT|TONS?|TONNES?)$/.test(uom)?q*1000:null);if(v)return{v:v/d,scope:'line',src:'Billed weight on the fee line'};
    v=posNum(sa.shipmentWeightKg);if(v)return{v:v/d,scope:'ship',key:shipKey(r),src:'Shipment weight printed on the invoice'};
    v=posNum(r.weightKg);if(v)return{v:v/d,scope:'ship',key:'P:'+(r.shipment||''),src:'Project cargo weight'};return null}
  if(u==='m3'){v=posNum(a.volumeM3)||(q&&/^(?:PER\s*)?(?:CBM|M3|M³)$/.test(uom)?q:null);if(v)return{v,scope:'line',src:'Billed volume on the fee line'};
    v=posNum(sa.shipmentVolumeM3);if(v)return{v,scope:'ship',key:shipKey(r),src:'Shipment volume printed on the invoice'};return null}
  if(u==='ctr'){v=posNum(a.containerCount)||(q&&CTR_UOM.test(uom)?q:null);return v?{v,scope:'line',src:'Containers billed on the fee line'}:null}
  if(u==='trip'){v=posNum(a.tripCount)||(q&&/^(?:PER\s*)?(?:TRIPS?|TRUCKS?|LORRY|LORRIES)$/.test(uom)?q:null);return v?{v,scope:'line',src:'Trips billed on the fee line'}:null}
  return null}
/** Units of one route: line units + one unit per shipment. */
function unitStats(recs,u,prefix=''){const units=new Map();let totalNet=0,coveredNet=0,coveredLines=0;
  for(const r of recs){totalNet+=r.netRM;const m=measureOf(r,u);if(!m)continue;coveredLines++;coveredNet+=r.netRM;
    const key=m.scope==='line'?'L:'+r.id:prefix+m.key;let U=units.get(key);if(!U){U={key,scope:m.scope,v:0,net:0,recs:[],src:m.src,ship:r.shipment||r.projectNo||'',inv:r.invoiceRef||''};units.set(key,U)}
    if(m.scope==='line')U.v+=m.v;else U.v=Math.max(U.v,m.v);U.net+=r.netRM;U.recs.push(r)}
  const list=[...units.values()];const meas=list.reduce((a,U)=>a+U.v,0);const rates=list.map(U=>U.net/U.v);
  return{list,meas,net:coveredNet,rate:meas?coveredNet/meas:null,min:rates.length?Math.min(...rates):null,max:rates.length?Math.max(...rates):null,coveredLines,totalLines:recs.length,totalNet,share:totalNet?coveredNet/totalNet:0}}
const unitFmt=(v,u)=>{if(v===null||!Number.isFinite(v))return'—';const a=Math.abs(v);return'RM '+(a>=100?fmt(v):a>=1?v.toFixed(2):a>=.01?v.toFixed(3):v.toPrecision(2))};
const qtyFmt=v=>{const a=Math.abs(v);return a>=1000?Math.round(v).toLocaleString('en-MY'):a>=10?(Math.round(v*10)/10).toLocaleString('en-MY'):(Math.round(v*1000)/1000).toLocaleString('en-MY')};
function renderUnitRoutes(box){const u=st.unit,U=UNITS[u];const svc=typeof SERVICES!=='undefined'?SERVICES:{};const fee=$('#bmInsightFee')?.value||'';const kw=($('#bmInsightKeyword')?.value||'').trim();const sup=$('#bmInsightSupplier')?.value||'';
  const all=routeRows();const allRecs=all.flatMap(R=>R.recs);const overall=unitStats(allRecs,u);
  const rows=all.map(R=>Object.assign({R},unitStats(R.recs,u,R.key+'|'))).filter(x=>x.list.length);
  const key=x=>st.rsort==='avg'?x.rate:st.rsort==='lines'?x.list.length:x.net;rows.sort((a,b)=>key(b)-key(a));
  $('.bmm-rt-title',root).textContent=`${kw?`“${kw}”`:fee?fee+(svc[fee]?' · '+svc[fee]:''):'All fees'} — cost per ${U.u}`;
  $('.bmm-rt-sub',root).textContent=`${rangeText()} · ${(AREAS.find(a=>a[0]===st.area)||['','All areas'])[1].replace(/^· /,'')} · ${sup||'All suppliers'} — ${rows.length} of ${all.length} route${all.length===1?'':'s'} have a ${U.name} · ${overall.coveredLines} of ${overall.totalLines} fee lines (${Math.round(overall.share*100)}% of NET)`;
  $('.bmm-unit-kpi',root).innerHTML=overall.rate===null?`<em>No ${esc(U.name)} recorded for these fees</em>`:`<b>${unitFmt(overall.rate,u)}</b> per ${esc(U.u)} <small>· RM ${fmt(overall.net)} ÷ ${qtyFmt(overall.meas)} ${esc(many(overall.meas,U.u))}</small>`;
  if(!rows.length){box.innerHTML=`<p class="bmm-empty">None of these ${all.length?overall.totalLines+' ':''}fee lines has a ${esc(U.name)} recorded, so a cost per ${esc(U.u)} cannot be worked out. ${u==='km'?'These lines have no address printed on the invoice, or start and end at the same place.':u==='kg'||u==='t'?'Weight comes from the shipment weight printed on the invoice or the cargo weight of the project.':u==='lt'||u==='tkm'?'The lorry size comes from the transport record (“20T/40FT”) or the fee line (“10 TON LORRY”); sea and port fees have none.':u==='m3'?'Volume comes from CBM-billed fees or the shipment volume printed on the invoice.':'Try “Total NET” or another unit.'}</p>`;return}
  const max=Math.max(...rows.map(x=>Math.abs(key(x))||0),1e-9);const show=st.rall?rows:rows.slice(0,12);const onMap=new Set(st.data.list.map(x=>x.key));
  const dkey=r=>String(r.invoiceDate||r.quoteDate||'');
  const Unit=esc(U.name[0].toUpperCase()+U.name.slice(1));
  // V1C·7: one tidy line per fee (date · supplier · fee · what it measures · NET · rate) with its own Details button;
  // where the measure comes from is said in the details, not in a column of its own
  const months=ms=>{if(!ms.length)return'—';const a=monthLabel(ms[0]),b=monthLabel(ms[ms.length-1]);if(ms.length===1||a===b)return esc(a);const ya=a.split(' ').pop(),yb=b.split(' ').pop();return esc(ya===yb?a.replace(' '+ya,'')+' – '+b:a+' – '+b).replace(/ /g,' ')};
  const detail=x=>{const L=x.list.slice().sort((a,b)=>(b.net/b.v)-(a.net/a.v));const allOpen=st.rmore.has(x.R.key);const vis=allOpen?L:L.slice(0,60);const ship=L.some(y=>y.scope==='ship');
    return`<tr class="bmm-rt-det"><td></td><td colspan="7"><div class="bmm-det-wrap"><table class="bmm-det bmm-udet"><thead><tr><th>Date</th><th>Supplier</th><th>${ship?'Shipment / fee':'Fee'}</th><th class="n">${Unit}</th><th class="n">NET RM</th><th class="n">RM / ${esc(U.u)}</th><th class="dt"></th></tr></thead><tbody>${vis.map(y=>{const r0=y.recs[0];const one=y.recs.length===1;const k=one?String(r0.id):'U:'+y.key;const fo=st.fopen.has(k);
      const codes=[...new Set(y.recs.map(r=>r.code).filter(Boolean))];
      const what=y.scope==='ship'?`<b>${esc(y.ship||'—')}</b><small>${esc(y.inv||'')} · ${y.recs.length} fee line${y.recs.length===1?'':'s'}</small>`
        :`${codes.map(c=>`<button type="button" data-fee="${esc(c)}" class="code" title="${esc((svc[c]||c)+' — search this fee')}">${esc(c)}</button>`).join(' ')} <b>${esc(svc[r0.code]||r0.service||'Fee')}</b><small title="${esc(r0.description||'')}">${esc((r0.description||'').slice(0,110))}</small>`;
      return`<tr class="${fo?'fo':''}"><td class="mo">${esc(showDay(dkey(r0))||'—')}</td><td>${esc([...new Set(y.recs.map(r=>r.supplier||'—'))].join(', '))}</td><td class="what">${what}</td><td class="n" title="${esc(y.src)}">${qtyFmt(y.v)} <small>${esc(many(y.v,U.u))}</small></td><td class="n">${fmt(y.net)}</td><td class="n t">${unitFmt(y.net/y.v,u)}</td>
       <td class="dt"><button type="button" class="bmm-fee-det" data-fdet="${esc(k)}" aria-expanded="${fo}">${fo?'Hide':'Details'}</button></td></tr>${!fo?'':one?feeDetail(r0,7,`${qtyFmt(y.v)} ${U.u} — ${y.src}`,U.name):unitLines(y,7,u,U)}`}).join('')}</tbody>
      <tfoot><tr><td colspan="3">${x.list.length} ${ship?'shipment / line unit':'fee line'}${x.list.length===1?'':'s'} with a ${esc(U.name)}${x.coveredLines<x.totalLines?` · ${x.totalLines-x.coveredLines} fee line${x.totalLines-x.coveredLines===1?'':'s'} on this route have none and are left out`:''}</td><td class="n">${qtyFmt(x.meas)} <small>${esc(many(x.meas,U.u))}</small></td><td class="n">${fmt(x.net)}</td><td class="n t">${unitFmt(x.rate,u)}</td><td></td></tr></tfoot></table>
      ${!allOpen&&L.length>60?`<button type="button" class="bmm-rt-more" data-rmore="${esc(x.R.key)}">Show all ${L.length}</button>`:''}</div></td></tr>`};
  box.innerHTML=`<div class="bmm-rt-scroll"><table class="bmm-rt-table bmm-unit-table"><thead><tr><th>#</th><th>Route</th><th class="n">RM per ${esc(U.u)}</th><th class="n">${Unit}</th><th class="n">NET used</th><th class="n">Fee lines</th><th>Months</th><th class="dt">Details</th></tr></thead><tbody>${show.map((x,i)=>{const R=x.R;const ms=[...R.months].sort();const open=st.ropen.has(R.key);const ships=x.list.filter(y=>y.scope==='ship').length;
    return`<tr class="${open?'open':''}"><td class="i">${String(i+1).padStart(2,'0')}</td><td class="r"><button type="button" class="bmm-rt-route" data-route="${esc(R.key)}" ${onMap.has(R.dest)?'':'disabled'} title="${esc(R.origin+' → '+R.dest)}${onMap.has(R.dest)?' — show on the map':''}"><span>${esc(R.origin)}</span><i>→</i><b>${esc(R.dest)}</b></button><span class="bmm-rt-bar"><i style="width:${(Math.abs(key(x))/max*100).toFixed(1)}%"></i></span></td>
     <td class="n t">${unitFmt(x.rate,u)}${x.list.length>1&&x.max-x.min>1e-9?`<small>${unitFmt(x.min,u).replace('RM ','')} – ${unitFmt(x.max,u).replace('RM ','')}</small>`:''}</td>
     <td class="n">${qtyFmt(x.meas)} <small class="u">${esc(many(x.meas,U.u))}</small></td><td class="n">RM ${fmt(x.net)}</td>
     <td class="n">${x.coveredLines} <small class="u">of ${x.totalLines}</small>${ships?`<small>${ships} shipment${ships===1?'':'s'}</small>`:''}</td>
     <td class="mo">${months(ms)}</td><td class="dt"><button type="button" class="bmm-det-btn" data-rdet="${esc(R.key)}" aria-expanded="${open}">${open?'Hide ▴':'Details ▾'}</button></td></tr>${open?detail(x):''}`}).join('')}</tbody></table></div>
   ${rows.length>12?`<button type="button" class="bmm-rt-more" data-c="rall">${st.rall?'Show top 12':`Show all ${rows.length} routes`}</button>`:''}
   <p class="bmm-unit-note">RM per ${esc(U.u)} = NET used ÷ ${esc(U.name)}; the small figures under it are the lowest and the highest single fee. ${u==='km'?'Road km: Google Maps between the exact companies; sea legs along the shipping lanes (the same km as each fee’s details and map). A lorry line counts the road it drives × its trips (factory → port, port → site); other fees (THC, B/L, freight…) share the whole route once per shipment. ':''}${u==='kg'||u==='t'||u==='m3'?'A shipment’s printed weight / volume is counted once: every fee of that shipment on the route is added up and divided by it. ':''}${u==='lt'||u==='tkm'?'Lorry size = the rated tonnes of the lorry paid for (not the cargo) × its trips'+(u==='tkm'?', × the km it drives (factory → port for a sea shipment) — so a 10 t and a 20 t lorry, a short and a long route, can be compared':'')+'. ':''}Fee lines without a ${esc(U.name)} are left out of the rate, never counted as zero. “Details” opens every fee line; each line has its own Details.</p>`}
// the fee lines behind one shipment unit (weight / volume printed once per shipment): each with its own Details
function unitLines(y,cols,u,U){const svc=typeof SERVICES!=='undefined'?SERVICES:{};
  return`<tr class="bmm-fee-more"><td colspan="${cols}"><div class="bmm-fd"><p class="bmm-fd-desc"><small>${esc(y.src)}</small>${qtyFmt(y.v)} ${esc(many(y.v,U.u))} for the whole shipment — RM ${fmt(y.net)} ÷ ${qtyFmt(y.v)} = ${unitFmt(y.net/y.v,u)} per ${esc(U.u)}</p>
   <table class="bmm-det bmm-ulines"><tbody>${y.recs.slice().sort((a,b)=>b.netRM-a.netRM).map(r=>{const fo=st.fopen.has(String(r.id));return`<tr><td class="mo">${esc(showDay(r.invoiceDate||r.quoteDate)||'—')}</td><td><button type="button" data-fee="${esc(r.code||'')}" class="code">${esc(r.code||'—')}</button> <b>${esc(svc[r.code]||r.service||'')}</b><small>${esc((r.description||'').slice(0,110))}</small></td><td class="n t">${fmt(r.netRM)}</td><td class="dt"><button type="button" class="bmm-fee-det" data-fdet="${esc(r.id)}" aria-expanded="${fo}">${fo?'Hide':'Details'}</button></td></tr>${fo?feeDetail(r,4):''}`}).join('')}</tbody></table></div></td></tr>`}
// V1C: everything known about one fee line, without leaving the map (the drawer still has the full source trace)
const showDay=v=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(String(v||''));return m?`${m[3]}/${m[2]}/${m[1]}`:String(v||'')};   // 1D21: 15/12/2026, as on every other page
const many=(v,u)=>/^(container|trip)$/.test(u)&&v!==1?u+'s':u;
function feeDetail(r,cols,measure,measureName){const svc=typeof SERVICES!=='undefined'?SERVICES:{};const SN=typeof STAGE_NAMES!=='undefined'?STAGE_NAMES:{};
  let notes=r.notes;try{if(typeof notes==='string'&&notes.trim().startsWith('['))notes=JSON.parse(notes)}catch(e){}notes=Array.isArray(notes)?notes:notes?[notes]:[];
  const an=r.anchors&&typeof r.anchors==='object'?r.anchors:{};const qn=Number(r.quantity),hasQ=Number.isFinite(qn)&&qn>0;
  const EQ={EXPLICIT_FEE:'stated on this fee line',SAME_INVOICE_CONTEXT:'from the same invoice',MIXED_INVOICE_CONTEXT:'mixed types on the invoice — check the line',SOURCE_NON_CONTAINER:'not a container shipment'};
  const it=(k,v)=>v?`<div><small>${k}</small><span>${v}</span></div>`:'';
  const pdf=Number(r.pdfDocumentId)>0?`/api/pdf-library/document/${Number(r.pdfDocumentId)}${/^\d+$/.test(String(r.sourcePages||''))?'#page='+r.sourcePages:''}`:'';
  return`<tr class="bmm-fee-more"><td colspan="${cols||11}"><div class="bmm-fd">
   <div class="bmm-fd-g">
    ${measure?it(measureName?measureName[0].toUpperCase()+measureName.slice(1)+' used':'Measure',esc(measure)):''}
    ${it('Route',esc((r.sourceFrom||r.origin||'—')+' → '+(r.sourceTo||r.dest||'—')))}
    ${(()=>{const T=window.BMRouteTable;if(!T||!T.feeKm)return'';const f=T.feeKm(r),L=T.lorryT?T.lorryT(r):null;   // 1C40: the km and lorry of this fee
      return it('Km of this fee',f&&f.total>0?esc(f.km.toLocaleString('en-MY',{maximumFractionDigits:1})+' km'+(f.trips>1?' × '+f.trips+' trips':'')+' — '+f.label):f&&f.reason?esc('not known — '+f.reason):'')
        +it('Lorry size',L?esc(L.label+' — '+L.src):'')})()}
    ${it('Stage',esc((SN[r.stage]||r.originalStage||r.stage||'')+(r.code?' · '+r.code+' '+(svc[r.code]||r.service||''):'')))}
    ${it('Supplier',esc(r.supplierFull||r.supplier||''))}
    ${it('Invoice',esc([r.invoiceRef,showDay(r.invoiceDate)].filter(Boolean).join(' · ')))}
    ${it('Equipment',esc((r.equipmentDisplay||r.container||'')+(r.equipmentEvidence&&EQ[r.equipmentEvidence]?' — '+EQ[r.equipmentEvidence]:'')))}
    ${it('Charged',hasQ?esc(`${r.quantity} ${r.uom||''} × RM ${fmt(r.netRM/qn)} = RM ${fmt(r.netRM)}`):esc('RM '+fmt(r.netRM)))}
    ${it('SST / gross',Number(r.sstRM)?esc(`SST RM ${fmt(r.sstRM)} · gross RM ${fmt(r.grossRM)}`):'')}
    ${it('Weight',Number(r.weightKg)>0?esc(fmt(r.weightKg)+' kg'):'')}
   </div>
   ${(()=>{const src=[it('Source',esc([r.sourceDocument,r.sourcePages?'p. '+r.sourcePages:'',r.source].filter(Boolean).join(' · '))),it('Dates',esc(r.dateProvenance||r.sourceDateEvidence||'')),it('Rate basis',esc(an.rateBasis||'')),it('Check',esc([r.auditStatus,r.status].filter(Boolean).join(' · ')))].join('');
     /* V1C·9: where the figures come from is one click away, not in the way */
     return src?`<details class="bmm-fd-src"><summary>Where this comes from</summary><div class="bmm-fd-g">${src}</div></details>`:''})()}
   <p class="bmm-fd-desc"><small>Original description</small>${esc(r.description||r.displayDescription||'')}</p>
   ${notes.length?`<ul class="bmm-fd-notes">${notes.map(n=>`<li>${esc(n)}</li>`).join('')}</ul>`:''}
   <div class="bmm-fd-act">${pdf?`<a href="${esc(pdf)}" target="_blank" rel="noopener">Open supplier PDF ↗</a>`:''}<button type="button" data-frec="${esc(r.id)}">Full source trace →</button></div>
  </div></td></tr>`}
function renderRoutes(){const box=$('.bmm-rt',root);if(!box||!st.data)return;if(UNITS[st.unit]){renderUnitRoutes(box);return}const kpi=$('.bmm-unit-kpi',root);if(kpi)kpi.textContent='';const svc=typeof SERVICES!=='undefined'?SERVICES:{};const fee=$('#bmInsightFee')?.value||'';const kw=($('#bmInsightKeyword')?.value||'').trim();const sup=$('#bmInsightSupplier')?.value||'';
  const rows=routeRows();const tot=rows.reduce((a,R)=>a+R.v,0),ln=rows.reduce((a,R)=>a+R.n,0);const max=Math.max(1,...rows.map(R=>Math.abs(k(R))));function k(R){return st.rsort==='avg'?R.v/R.n:st.rsort==='lines'?R.n:R.v}
  $('.bmm-rt-title',root).textContent=kw?`Search: “${kw}”${fee?' · '+fee:''}`:fee?`${fee}${svc[fee]?' · '+svc[fee]:''}`:'All fees';
  $('.bmm-rt-sub',root).textContent=`${rangeText()} · ${(AREAS.find(a=>a[0]===st.area)||['','All areas'])[1].replace(/^· /,'')} · ${sup||'All suppliers'} — ${rows.length} route${rows.length===1?'':'s'} · ${ln} fee line${ln===1?'':'s'} · RM ${fmt(tot)}${(fee||kw)&&ln?` · avg RM ${fmt(tot/ln)} per line`:''}`;
  if(!rows.length){box.innerHTML=`<p class="bmm-empty">No ${kw?'“'+esc(kw)+'” ':fee?esc(fee)+' ':''}fee lines in this scope. Try another word, a wider month range or “Clear all filters”.</p>`;return}
  const show=st.rall?rows:rows.slice(0,12);const onMap=new Set(st.data.list.map(x=>x.key));const cols=fee?10:11;
  const dkey=r=>String(r.invoiceDate||r.quoteDate||'');
  const detail=R=>{const L=R.recs.slice().sort((a,b)=>dkey(b).localeCompare(dkey(a))||(b.netRM-a.netRM));const all=st.rmore.has(R.key);const vis=all?L:L.slice(0,60);
    return`<tr class="bmm-rt-det"><td></td><td colspan="${cols-1}"><div class="bmm-det-wrap"><table class="bmm-det"><thead><tr><th>Date</th><th>Project</th><th>Invoice</th><th>Supplier</th><th>Fee</th><th>Description</th><th class="n">Qty</th><th>UOM</th><th class="n">Rate</th><th class="n">NET RM</th><th class="dt"></th></tr></thead><tbody>${vis.map(r=>{const qn=Number(r.quantity),hasQ=Number.isFinite(qn)&&qn>0;const rate=hasQ?r.netRM/qn:null;const fo=st.fopen.has(String(r.id));
      return`<tr><td class="mo">${esc(showDay(dkey(r))||'—')}</td><td>${esc(r.shipment||r.projectNo||'—')}</td><td>${esc(r.invoiceRef||'—')}</td><td>${esc(r.supplier||'—')}</td><td><button type="button" data-fee="${esc(r.code||'')}" class="code" title="${esc(svc[r.code]||'')}">${esc(r.code||'—')}</button></td><td class="desc">${esc(r.description||r.service||'')}</td><td class="n">${hasQ?esc(String(r.quantity)):'—'}</td><td>${esc(r.uom||'')}</td><td class="n">${rate!==null&&hasQ&&Number.isFinite(rate)?fmt(rate):'—'}</td><td class="n t">${fmt(r.netRM)}</td><td class="dt"><button type="button" class="bmm-fee-det" data-fdet="${esc(r.id)}" aria-expanded="${fo}">${fo?'Hide':'Details'}</button></td></tr>${fo?feeDetail(r):''}`}).join('')}</tbody>
      <tfoot><tr><td colspan="9">${R.n} fee line${R.n===1?'':'s'}${all||L.length<=60?'':` · showing the latest 60`}</td><td class="n t">${fmt(R.v)}</td><td></td></tr></tfoot></table>
      ${!all&&L.length>60?`<button type="button" class="bmm-rt-more" data-rmore="${esc(R.key)}">Show all ${L.length} lines</button>`:''}</div></td></tr>`};
  box.innerHTML=`<div class="bmm-rt-scroll"><table class="bmm-rt-table"><thead><tr><th>#</th><th>Route</th><th class="n">Lines</th><th class="n c-proj">Projects</th><th>Suppliers</th>${fee?'':'<th>Main fees</th>'}<th class="n">Avg / line</th><th class="n c-range">Min – max</th><th class="n">Total NET</th><th>Months</th><th class="dt">Details</th></tr></thead><tbody>${show.map((R,i)=>{
    const sps=[...R.sups.entries()].sort((a,b)=>b[1]-a[1]);const cds=[...R.codes.entries()].sort((a,b)=>b[1]-a[1]).slice(0,3);const ms=[...R.months].sort();const open=st.ropen.has(R.key);
    return`<tr class="${open?'open':''}"><td class="i">${String(i+1).padStart(2,'0')}</td><td class="r"><button type="button" class="bmm-rt-route" data-route="${esc(R.key)}" ${onMap.has(R.dest)?'':'disabled'} title="${onMap.has(R.dest)?'Show on the map':'Not on the map (destination unknown)'}"><span>${esc(R.origin)}</span><i>→</i><b>${esc(R.dest)}</b></button><span class="bmm-rt-bar"><i style="width:${(Math.abs(k(R))/max*100).toFixed(1)}%"></i></span></td>
     <td class="n">${R.n}</td><td class="n c-proj">${R.projects.size}</td><td class="s">${sps.slice(0,2).map(([n])=>esc(n)).join('<br>')}${sps.length>2?`<small> +${sps.length-2}</small>`:''}</td>${fee?'':`<td class="c">${cds.map(([c,v])=>`<button type="button" data-fee="${esc(c)}" title="${esc((svc[c]||c)+' · RM '+fmt(v)+' — search this fee')}">${esc(c)}</button>`).join('')}</td>`}
     <td class="n">RM ${fmt(R.v/R.n)}</td><td class="n m c-range">${R.n>1?`${short(R.min)} – ${short(R.max)}`:'—'}</td><td class="n t">RM ${fmt(R.v)}</td><td class="mo">${ms.length?(ms.length===1?esc(monthLabel(ms[0])):`${esc(monthLabel(ms[0])).replace(/ /g,'\u00a0')} – ${esc(monthLabel(ms[ms.length-1])).replace(/ /g,'\u00a0')}`):'—'}</td>
     <td class="dt"><button type="button" class="bmm-det-btn" data-rdet="${esc(R.key)}" aria-expanded="${open}">${open?'Hide ▴':`${R.n} line${R.n===1?'':'s'} ▾`}</button></td></tr>${open?detail(R):''}`}).join('')}</tbody></table></div>
   ${rows.length>12?`<button type="button" class="bmm-rt-more" data-c="rall">${st.rall?'Show top 12':`Show all ${rows.length} routes`}</button>`:''}`}
function linesCsv(){const rows=routeRows();const kw=($('#bmInsightKeyword')?.value||'').trim(),fee=$('#bmInsightFee')?.value||'';const q=v=>{v=(v=>/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v)(String(v??''));return/[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
  const out=[['Origin','Destination','Date','Project','Invoice','Supplier','Fee code','Fee name','Description','Quantity','UOM','NET RM'].map(q).join(',')];const svc=typeof SERVICES!=='undefined'?SERVICES:{};
  for(const R of rows)for(const r of R.recs.slice().sort((a,b)=>String(b.invoiceDate||'').localeCompare(String(a.invoiceDate||''))))out.push([R.origin,R.dest,r.invoiceDate||r.quoteDate||'',r.shipment||r.projectNo||'',r.invoiceRef||'',r.supplier||'',r.code||'',svc[r.code]||'',r.description||'',r.quantity??'',r.uom||'',Number(r.netRM).toFixed(2)].map(q).join(','));
  const blob=new Blob(['﻿'+out.join('\r\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`fee_lines_by_route_${(kw||fee||'all').replace(/[^\w-]+/g,'_')}.csv`;document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}
function routesCsv(){if(UNITS[st.unit]){const u=st.unit,U=UNITS[u];const q=v=>{v=(v=>/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v)(String(v??''));return/[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
  const out=[['Origin','Destination','Period',`Units with a ${U.name}`,'Fee lines used','Fee lines on route',`Total ${U.name} (${U.u})`,'NET used RM',`RM per ${U.u}`,`Min RM per ${U.u}`,`Max RM per ${U.u}`].map(q).join(',')];
  for(const R of routeRows()){const x=unitStats(R.recs,u,R.key+'|');if(!x.list.length)continue;out.push([R.origin,R.dest,rangeText(),x.list.length,x.coveredLines,x.totalLines,x.meas.toFixed(3),x.net.toFixed(2),x.rate.toFixed(4),x.min.toFixed(4),x.max.toFixed(4)].map(q).join(','))}
  const blob=new Blob(['\ufeff'+out.join('\r\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`cost_per_${U.u.replace(/[^\w]+/g,'')}_by_route.csv`;document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500);return}
const rows=routeRows();const fee=($('#bmInsightKeyword')?.value||'').trim()||$('#bmInsightFee')?.value||'';const q=v=>{v=(v=>/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v)(String(v??''));return/[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
  const lines=[['Origin','Destination','Fee filter','Period','Fee lines','Projects','Suppliers','Fee codes','Avg per line RM','Min RM','Max RM','Total NET RM','First month','Last month'].map(q).join(',')];
  for(const R of rows){const ms=[...R.months].sort();lines.push([R.origin,R.dest,fee||'All fees',rangeText(),R.n,R.projects.size,[...R.sups.keys()].join(' / '),[...R.codes.keys()].join(' / '),(R.v/R.n).toFixed(2),R.min.toFixed(2),R.max.toFixed(2),R.v.toFixed(2),ms[0]||'',ms[ms.length-1]||''].map(q).join(','))}
  const blob=new Blob(['\ufeff'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`fee_by_route_${(fee||'all').replace(/[^\w-]+/g,'_')}.csv`;document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}

/* ───── lifecycle ───── */
let pend=0;function refresh(recolumn){clearTimeout(pend);pend=setTimeout(()=>{if(!root)return;syncMirrors();paintControls();st.data=compute();if(eng&&st.built)placeColumns();renderSide();renderRoutes()},recolumn===false?10:60)}
function active(){return(document.body.dataset.bmView||'')==='insights'&&!$('#insightsView')?.classList.contains('hide')}
function wake(){if(!root){if(!build())return}if(active()){if(!eng&&!root.classList.contains('bmm-no3d')){if(initEngine())rebuild();else refresh()}else if(eng){eng.setActive(!st.collapsed);eng.resize(true)}}else if(eng)eng.setActive(false)}
function start(){if(!GEO||!$('#insightsView'))return;build();refresh();
  new MutationObserver(()=>wake()).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});new MutationObserver(()=>wake()).observe($('#insightsView'),{attributes:true,attributeFilter:['class']});
  const fm=$('#finMetrics');if(fm)new MutationObserver(()=>refresh()).observe(fm,{childList:true,subtree:true,characterData:true});
  new MutationObserver(()=>{if(eng&&themeName()!==st.theme)rebuild()}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  window.addEventListener('resize',()=>{if(eng)eng.resize()});wake();
  window.BMCostMap={state:st,refresh,range:setRange,max:toggleMax,select:k=>selectSite(k,true),view:v=>{st.view=v;paintControls();rebuild()}}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>setTimeout(start,120));else setTimeout(start,120);
})();
