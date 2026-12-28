/* BoilerMech 1C69 — Jobs › operations dashboard (replaces the row of count boxes on the job list).

   It always describes the jobs the list shows — so "from Subang to Sibu 2026" in the search turns it into the report of
   that route for that year. Small on purpose (one row, where the six count boxes were — the list stays under it):
     · Jobs per month — columns, split by where each job stands (in progress / waiting for the invoice / approved & locked)
     · Where the jobs stand — one bar per stage; a click filters the list (what the six count boxes used to do)
     · Busiest routes — a click searches the route ("from … to …"); the approved value and the suppliers chosen are in the
       caption and the table view
   Every chart has a hover / focus tooltip and the whole dashboard has a table view.

   BMJobDash.model(records, {from, to, today}) is pure (Node tests); BMJobDash.render(host, records, opt) draws it.
   record = {id, no, project, customer, origin, destination, date:'YYYY-MM-DD', status, value, supplier, reviewPending, ending}
   opt = {period:{from,to,label}|null, onStatus(key), onSearch(text), money(v), today}
   Colours: the validated categorical palette already used for suppliers (slots 1–3), one hue for single-measure charts. */
(function(root){
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MN=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const STAGES=[['progress','In progress','Preparing or sent to the manager'],['waiting','Waiting for invoice','Approved — the supplier\'s invoice is not checked yet'],['locked','Approved & locked','Approved by the manager and locked']];
const stageOf=s=>s==='Finalized'?'locked':s==='Manager Approved'?'waiting':'progress';
const monthKey=d=>String(d||'').slice(0,7);
function monthsBetween(from,to){const out=[];let [y,m]=from.split('-').map(Number);const [ty,tm]=to.split('-').map(Number);
  let guard=0;while((y<ty||(y===ty&&m<=tm))&&guard++<400){out.push(`${y}-${String(m).padStart(2,'0')}`);m++;if(m>12){m=1;y++}}return out}
function shortRoute(s){return String(s||'').replace(/\b(?:sdn\.?\s*bhd\.?|berhad)\b/ig,'').replace(/\s+/g,' ').replace(/^[\s,]+|[\s,]+$/g,'').trim()}

/** 1C76 · the period: 1 or 3 months in weeks (a column a week, Monday to Sunday), 6 or 12 months and All in months; a
 *  searched period as it is. Every box counts the jobs of the period — "Where the jobs stand" counts every job (it says
 *  where they are now) */
const iso=d=>d.toISOString().slice(0,10);
const addDays=(s,n)=>{const d=new Date(s+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);return iso(d)};
const monday=s=>{const d=new Date(String(s).slice(0,10)+'T00:00:00Z');if(isNaN(d))return '';const k=(d.getUTCDay()+6)%7;d.setUTCDate(d.getUTCDate()-k);return iso(d)};
const backMonths=(s,n)=>{const [y,m,d]=s.split('-').map(Number);const t=new Date(Date.UTC(y,m-1-n,1));const last=new Date(Date.UTC(t.getUTCFullYear(),t.getUTCMonth()+1,0)).getUTCDate();t.setUTCDate(Math.min(d,last));return iso(t)};
const dayLabel=s=>`${+s.slice(8,10)} ${MN[+s.slice(5,7)-1]}`;
function model(records,opt){
  opt=opt||{};records=Array.isArray(records)?records:[];const today=opt.today||new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10);
  const n=Math.max(1,Math.min(36,Math.round(+opt.months||12)));const weeks=!opt.all&&!(opt.from&&opt.to)&&n<=3;
  let from,to,keys,months,first='',bucket;
  if(weeks){first=backMonths(today,n);const w0=monday(first);keys=[];for(let w=w0,g=0;w<=today&&g<30;w=addDays(w,7),g++)keys.push(w);
    bucket=r=>{const d=String(r.date||'').slice(0,10);return d&&d>=first&&d<=today?monday(d):''};
    months=keys.map((k,i)=>{const e=addDays(k,6);return {key:k,label:dayLabel(k<first?first:k),long:`from ${k<first?first:k} to ${e>today?today:e}`,week:true,progress:0,waiting:0,locked:0,total:0,value:0,approved:0}});
    from=first.slice(0,7);to=today.slice(0,7)}
  else{
    if(opt.from&&opt.to&&opt.from>'0000-01-01'&&opt.to<'9999-12-31'){from=opt.from.slice(0,7);to=opt.to.slice(0,7)}
    else{const dated=records.map(r=>monthKey(r.date)).filter(Boolean).sort();const [y,m]=today.split('-').map(Number);
      let fy=y,fm=m-(n-1);while(fm<1){fm+=12;fy--}   // the last 6 / 12 months, this one included
      from=`${fy}-${String(fm).padStart(2,'0')}`;to=today.slice(0,7);
      if(opt.all&&dated.length){from=dated[0];to=dated[dated.length-1]>to?dated[dated.length-1]:to}}
    keys=monthsBetween(from,to);if(keys.length>36)keys=keys.slice(-36);
    bucket=r=>monthKey(r.date);
    months=keys.map(k=>({key:k,label:MN[+k.slice(5)-1]+(k.endsWith('-01')||k===keys[0]?' '+k.slice(2,4):''),long:MN[+k.slice(5)-1]+' '+k.slice(0,4),progress:0,waiting:0,locked:0,total:0,value:0,approved:0}))}
  const inPeriod=r=>opt.all?true:!!bucket(r)&&(weeks||keys.includes(bucket(r)));
  const byKey=new Map(months.map(m=>[m.key,m]));let undated=0,outside=0;
  for(const r of records){const m=byKey.get(bucket(r));if(!r.date){undated++;continue}if(!m){outside++;continue}
    const st=stageOf(r.status);m[st]++;m.total++;if(st!=='progress'&&r.value>0){m.value+=r.value;m.approved++}}
  for(const m of months)m.value=Math.round(m.value*100)/100;
  // where the jobs stand: every job (where they are now); the rest: the jobs of the period
  const all=opt.stand||records;const count=k=>all.filter(r=>(r.status||'Preparing')===k).length;
  const stand=[['Preparing','Preparing',count('Preparing')],['Manager Review','With the manager',count('Manager Review')+count('COO Review')],['Manager Approved','Waiting for invoice',count('Manager Approved')],
    ['Finalized','Approved & locked',count('Finalized')],...(all.some(r=>r.noInvoice!=null)||opt.status==='~noinvoice'?[['~noinvoice','Approved, no invoice yet',all.filter(r=>r.noInvoice).length]]:[]),['~toreview','Not reviewed yet',all.filter(r=>r.reviewPending).length],['~ending','Validity ending ≤ 7 days',all.filter(r=>r.ending).length]]
    .map(([key,label,n])=>({key,label,n}));
  records=opt.all?records:records.filter(inPeriod);
  const rmap=new Map();for(const r of records){const a=shortRoute(r.origin),b=shortRoute(r.destination);if(!a&&!b)continue;const k=(a+'>'+b).toLowerCase();const x=rmap.get(k)||{from:a,to:b,n:0,value:0};x.n++;if(stageOf(r.status)!=='progress'&&r.value>0)x.value+=r.value;rmap.set(k,x)}
  const routes=[...rmap.values()].sort((p,q)=>q.n-p.n||String(p.from+p.to).localeCompare(q.from+q.to));
  const smap=new Map();for(const r of records){if(stageOf(r.status)==='progress'||!r.supplier)continue;const k=String(r.supplier).trim().toUpperCase();const x=smap.get(k)||{name:String(r.supplier).trim(),n:0,value:0};x.n++;x.value+=r.value>0?r.value:0;smap.set(k,x)}
  const suppliers=[...smap.values()].sort((p,q)=>q.n-p.n||q.value-p.value);
  const approved=records.filter(r=>stageOf(r.status)!=='progress');
  return {months,stand,routes,suppliers,total:records.length,undated,outside:opt.all?outside:0,older:opt.all||(opt.from&&opt.to)?0:outside,weeks,approved:approved.length,value:Math.round(approved.reduce((a,r)=>a+(r.value>0?r.value:0),0)*100)/100,from,to}}

/* "nice" axis top and ticks */
function niceTicks(max,n,whole){n=n||4;if(!(max>0))return [0,1];const raw=max/n,p=Math.pow(10,Math.floor(Math.log10(raw))),f=raw/p;let step=(f<=1?1:f<=2?2:f<=2.5?2.5:f<=5?5:10)*p;
  if(whole)step=Math.max(1,Math.round(step));   // counts: whole numbers only (no 0.25 of a job)
  const top=Math.ceil(max/step)*step;const out=[];for(let v=0;v<=top+step/2;v+=step)out.push(Math.round(v*100)/100);return out}
const compact=v=>v>=1e6?(v/1e6).toFixed(v%1e6?1:0)+'M':v>=1e4?(v/1e3).toFixed(v%1e3?1:0)+'K':Math.round(v).toLocaleString('en-MY');

const CSS=`
.jd{--jd-ink:#0b1320;--jd-muted:#56698a;--jd-line:rgba(11,19,32,.09);--jd-axis:#c2c8d2;--jd-card:#fff;--jd-card2:#f6f8fb;--jd-s1:#257de0;--jd-s2:#f47230;--jd-s3:#00b894;--jd-hit:rgba(37,125,224,.07);
 color:var(--jd-ink);display:flex;flex-direction:column;gap:8px;margin:10px 0 6px;min-width:0;font-variant-numeric:normal}
html[data-theme="dark"] .jd{--jd-ink:#eef2f6;--jd-muted:#9aa7bd;--jd-line:rgba(255,255,255,.09);--jd-axis:#475569;--jd-card:rgba(255,255,255,.035);--jd-card2:rgba(255,255,255,.05);--jd-s1:#338ced;--jd-s2:#e76624;--jd-s3:#00a888;--jd-hit:rgba(51,140,237,.10)}
.jd *{box-sizing:border-box}
.jd-head{display:flex;align-items:flex-end;justify-content:space-between;gap:10px 16px;flex-wrap:wrap}
.jd-head>div:first-child{display:flex;align-items:baseline;gap:4px 10px;flex-wrap:wrap;min-width:0}
.jd-head h2{margin:0;font-size:13.5px;font-weight:700;letter-spacing:-.01em;color:var(--jd-ink)}
.jd-head p{margin:0;font-size:12px;color:var(--jd-muted)}
.jd-older{all:unset;cursor:pointer;color:var(--jd-s1);font-weight:600;text-decoration:underline;text-underline-offset:2px}.jd-older:hover{text-decoration-thickness:2px}.jd-older:focus-visible{outline:2px solid var(--jd-s1);outline-offset:2px;border-radius:3px}
.jd-tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.jd-seg{display:inline-flex;border:1px solid var(--jd-line);border-radius:999px;overflow:hidden}
.jd-seg button,.jd-tool{border:0;background:transparent;color:var(--jd-muted);font:inherit;font-size:11.5px;font-weight:650;padding:4px 10px;cursor:pointer;min-height:26px}
.jd-tool{border:1px solid var(--jd-line);border-radius:999px}
.jd-seg button[aria-pressed="true"]{background:var(--jd-s1);color:#fff}
html body .jd .jd-seg button{background:transparent!important;color:var(--jd-muted)!important;border:0!important;border-radius:0!important;box-shadow:none!important;min-height:26px!important;padding:4px 10px!important}
html body .jd .jd-seg button[aria-pressed="true"]{background:var(--jd-s1)!important;color:#fff!important}
html body .jd .jd-seg button:not([aria-pressed="true"]):hover{color:var(--jd-ink)!important;background:var(--jd-hit)!important}
.jd-seg button:not([aria-pressed="true"]):hover,.jd-tool:hover{color:var(--jd-ink);background:var(--jd-hit)}
.jd-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:10px}
.jd-card{grid-column:span 4;background:var(--jd-card);border:1px solid var(--jd-line);border-radius:14px;padding:10px 12px 8px;min-width:0;position:relative;display:flex;flex-direction:column;gap:5px}
.jd-card.wide{grid-column:span 5}
.jd-card.narrow{grid-column:span 3}
.jd-card h3{margin:0;font-size:12.5px;font-weight:700;color:var(--jd-ink);letter-spacing:-.005em;display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}
.jd-card h3 small{font-weight:500;color:var(--jd-muted);font-size:11px}
.jd-card h3 .jd-legend{margin-left:auto}
.jd-legend{display:flex;gap:10px;flex-wrap:wrap;font-size:11px;font-weight:500;color:var(--jd-muted)}
.jd-legend span{display:inline-flex;align-items:center;gap:5px}
.jd-legend i{width:10px;height:10px;border-radius:3px;display:inline-block}
.jd-svg{width:100%;height:auto;display:block;overflow:visible}
.jd-svg .grid line{stroke:var(--jd-line);stroke-width:1}
.jd-svg .base{stroke:var(--jd-axis);stroke-width:1}
.jd-svg text{fill:var(--jd-muted);font-size:11px;font-family:inherit}
.jd-svg text.v{fill:var(--jd-ink);font-weight:650;font-size:11px}
.jd-svg .col{cursor:pointer;outline:none}
.jd-svg .col .hit{fill:transparent}
.jd-svg .col:hover .hit,.jd-svg .col:focus .hit,.jd-svg .col.on .hit{fill:var(--jd-hit)}
.jd-bars{display:flex;flex-direction:column;gap:1px;margin:0;padding:0;list-style:none}
#jobDash .jd-bar,#jobDash .jd-bar:hover{box-shadow:none;border:0;min-width:0;letter-spacing:normal;text-transform:none;transform:none}
#jobDash .jd-bar:not(:hover):not(:focus-visible):not([aria-pressed="true"]){background:transparent}
.jd-bar{display:grid;grid-template-columns:minmax(0,62%) minmax(0,1fr) auto;align-items:center;gap:8px;width:100%;border:0;background:transparent;color:inherit;font:inherit;font-size:12px;padding:2px 6px;border-radius:7px;cursor:pointer;text-align:left;min-height:21px}
.jd-bar:hover,.jd-bar:focus-visible,.jd-bar[aria-pressed="true"]{background:var(--jd-hit);outline:none}
.jd-bar[aria-pressed="true"] .jd-bl{font-weight:700}
.jd-bl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--jd-ink)}
.jd-bt{height:8px;position:relative}
.jd-bt i{position:absolute;left:0;top:0;bottom:0;border-radius:0 4px 4px 0;background:var(--jd-s1);min-width:2px}
.jd-bv{font-weight:700;font-variant-numeric:tabular-nums;color:var(--jd-ink);min-width:2ch;text-align:right}
.jd-bar.zero .jd-bv{color:var(--jd-muted);font-weight:500}
.jd-empty{font-size:12px;color:var(--jd-muted);padding:6px 2px}
.jd-total{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-top:auto;padding:5px 6px 0;border-top:1px solid var(--jd-line);font-size:11.5px;color:var(--jd-muted)}
.jd-total b{font-size:13px;color:var(--jd-ink);font-variant-numeric:tabular-nums}
.jd-tip{position:absolute;z-index:5;pointer-events:none;background:var(--jd-card);border:1px solid var(--jd-line);box-shadow:0 10px 30px -12px rgba(4,14,32,.35);border-radius:10px;padding:8px 10px;font-size:12px;color:var(--jd-ink);min-width:150px;opacity:0;transition:opacity .08s}
html[data-theme="dark"] .jd-tip{background:#1f2a3e}
.jd-tip.on{opacity:1}
.jd-tip b{display:block;margin-bottom:3px}
.jd-tip div{display:flex;justify-content:space-between;gap:12px;color:var(--jd-muted)}
.jd-tip div span:last-child{color:var(--jd-ink);font-weight:650;font-variant-numeric:tabular-nums}
.jd-tip i{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:5px}
.jd-note{font-size:11px;color:var(--jd-muted);margin:0}
.jd-table{width:100%;border-collapse:collapse;font-size:12px}
.jd-table th,.jd-table td{padding:5px 6px;border-bottom:1px solid var(--jd-line);text-align:right;font-variant-numeric:tabular-nums}
.jd-table th:first-child,.jd-table td:first-child{text-align:left}
.jd-table th{color:var(--jd-muted);font-weight:650;font-size:11px}
.jd.folded .jd-grid{display:none}
.jd-table-wrap{max-height:320px;overflow:auto}
@media (max-width:1100px){.jd-card,.jd-card.narrow{grid-column:span 6}.jd-card.wide{grid-column:span 12}}
@media (max-width:720px){.jd-card,.jd-card.wide,.jd-card.narrow{grid-column:span 12}.jd-head{align-items:flex-start}
 .jd:not(.jd-tablev) .jd-card.wide,.jd:not(.jd-tablev) .jd-card.narrow{display:none}   /* a phone keeps it small: where the jobs stand (the filters); the rest in Table view */
 .jd-seg button,.jd-tool{padding:4px 9px}}
`;
function injectCss(doc){if(doc.getElementById('bm-jd-css'))return;const s=doc.createElement('style');s.id='bm-jd-css';s.textContent=CSS;doc.head.append(s)}

/* 12,345: a count of any length can be read (the boxes grow with it) */
const N=v=>Number(v||0).toLocaleString('en-US');
/* columns: data [{key,label,long,parts:[v…],total}], series [{name,cls}] */
function columnsSvg(data,series,o){
  const max=Math.max(0,...data.map(d=>d.total));const t=niceTicks(max||1,Math.min(4,Math.max(1,o.money?4:Math.ceil(max)||1)),!o.money),top=t[t.length-1]||1;
  const W=o.width||640,H=o.height||190,padL=o.money?46:Math.max(26,N(top).length*7+10),padR=6,padT=14,padB=20;const iw=W-padL-padR,ih=H-padT-padB;
  const band=iw/Math.max(1,data.length),bw=Math.min(24,Math.max(4,band*.62));const y=v=>padT+ih-v/top*ih;
  const every=Math.max(1,Math.ceil(data.length/(iw/46)));let g=`<g class="grid">${t.map(v=>`<line x1="${padL}" x2="${W-padR}" y1="${y(v)}" y2="${y(v)}"/>`).join('')}</g>`;
  g+=t.map(v=>`<text x="${padL-6}" y="${y(v)+4}" text-anchor="end">${o.money?compact(v):N(v)}</text>`).join('');
  data.forEach((d,i)=>{const x=padL+i*band+(band-bw)/2;let acc=0;let segs='';
    const parts=d.parts.map((v,si)=>({v,si})).filter(q=>q.v>0);
    parts.forEach((q,k)=>{const y0=y(acc),y1=y(acc+q.v);acc+=q.v;const top=k===parts.length-1,h=y0-y1;
      if(top){const r=Math.min(4,h/2,bw/2);   // the rounded data-end, square at the baseline
        segs+=`<path class="${series[q.si].cls}" d="M${x},${y0} V${y1+r} Q${x},${y1} ${x+r},${y1} H${x+bw-r} Q${x+bw},${y1} ${x+bw},${y1+r} V${y0} Z"/>`}
      else segs+=`<rect class="${series[q.si].cls}" x="${x}" y="${y1+2}" width="${bw}" height="${Math.max(.5,h-2)}"/>`});   // 2px surface gap between the parts
    const label=((data.length-1-i)%every===0)?`<text x="${x+bw/2}" y="${H-6}" text-anchor="middle">${esc(d.label)}</text>`:'';
    g+=`<g class="col" tabindex="0" role="img" data-i="${i}" aria-label="${esc(o.aria(d))}"><rect class="hit" x="${padL+i*band}" y="${padT}" width="${band}" height="${ih}"/>${segs}${label}</g>`});
  g+=`<line class="base" x1="${padL}" x2="${W-padR}" y1="${y(0)}" y2="${y(0)}"/>`;
  // one direct label: the highest column
  if(max>0&&o.peak){const i=data.findIndex(d=>d.total===max);const x=padL+i*band+band/2;g+=`<text class="v" x="${x}" y="${y(max)-5}" text-anchor="middle">${o.money?compact(max):N(max)}</text>`}
  return `<svg class="jd-svg" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(o.title)}">${g}</svg>`}

function barsHtml(list,o){if(!list.length)return `<p class="jd-empty">${esc(o.empty||'Nothing yet')}</p>`;const max=Math.max(1,...list.map(x=>x.n));
  return `<div class="jd-bars" role="list">${list.map((x,i)=>`<button type="button" role="listitem" class="jd-bar${x.n?'':' zero'}" data-${o.kind}="${esc(x.key??i)}" aria-pressed="${!!x.on}" title="${esc(x.title||x.label)}">
    <span class="jd-bl">${esc(x.label)}</span><span class="jd-bt" aria-hidden="true">${x.n?`<i style="width:${Math.max(1.5,x.n/max*100)}%"></i>`:''}</span><span class="jd-bv">${N(x.n)}</span></button>`).join('')}</div>`}

function render(host,records,opt){
  opt=opt||{};if(!host)return;injectCss(host.ownerDocument||document);
  const money=opt.money||(v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2}));
  const st=host._jd||(host._jd={range:(()=>{try{const v=localStorage.getItem('bm_jd_range');return ['1','3','6','12','all'].includes(v)?v:'12'}catch(_){return '12'}})(),table:false,folded:(()=>{try{return localStorage.getItem('bm_jd_fold')==='1'}catch(_){return false}})()});
  const p=opt.period;const today=opt.today||new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10);
  const year=today.slice(0,4);
  const range=p?{from:p.from,to:p.to}:st.range==='all'?{all:true}:{months:+st.range||12};   // 1C76: 1 / 3 / 6 / 12 months or all (“this year” was too close to “12 months”)
  const M=model(records,{...range,today,stand:opt.stand,status:opt.status});
  host.classList.add('jd');host.classList.toggle('folded',!!st.folded);
  const w=Math.max(320,Math.round((host.clientWidth||1100)));
  const wideW=Math.round(w*(w>1100?5/12:1))-26;
  // 1C80: the chart is drawn for the width it has. Drawn while the page was hidden (no width yet) or before the window
  // was resized, it came out small with tiny words — so it is drawn again when its width really changes.
  st.args=[records,opt];st.w=host.clientWidth||0;
  if(!st.ro&&typeof ResizeObserver==='function'){let t=0;st.ro=new ResizeObserver(()=>{const cw=host.clientWidth||0;if(!cw||Math.abs(cw-(st.w||0))<24)return;
    clearTimeout(t);t=setTimeout(()=>{if(host.isConnected&&st.args)render(host,st.args[0],st.args[1])},120)});st.ro.observe(host)}
  const span=p?p.label:st.range==='all'?'All dates':+st.range===1?'Last month':`Last ${+st.range||12} months`;
  // 1C99: "Waiting for invoice" is a stage of older jobs only (an approval locks the job now) — named only when a job is in it
  const wt=(M.stand.find(s=>s.key==='Manager Approved')||{}).n>0||M.months.some(m=>m.waiting>0);
  const standRows=M.stand.filter(s=>s.key!=='Manager Approved'||s.n>0||(opt.status||'')===s.key);
  const ser=[{name:STAGES[0][1],cls:'s1'},{name:STAGES[1][1],cls:'s2'},{name:STAGES[2][1],cls:'s3'}];
  const cols=M.months.map(m=>({...m,parts:[m.progress,m.waiting,m.locked]}));
  const vals=M.months.map(m=>({...m,parts:[m.value],total:m.value}));
  const head=`<div class="jd-head"><div><h2>Overview</h2><p>${N(M.total)} job${M.total===1?'':'s'}${opt.caption?' · '+esc(opt.caption):''} · ${esc(span)}${M.approved?` · ${N(M.approved)} approved`:''}${M.older&&opt.caption?` · <button type="button" class="jd-older" data-jd-older title="These jobs are older than the period — show all dates">+ ${N(M.older)} older</button>`:''}</p></div>
   <div class="jd-tools">${p?'':`<span class="jd-seg" role="group" aria-label="Months shown">${[['1','1 month'],['3','3 months'],['6','6 months'],['12','12 months'],['all','All']].map(([k,l])=>`<button type="button" data-jd-range="${k}" aria-pressed="${st.range===k}">${l}</button>`).join('')}</span>`}
    <button type="button" class="jd-tool" data-jd-table aria-pressed="${st.table}">${st.table?'Charts':'Table view'}</button>
    <button type="button" class="jd-tool" data-jd-fold aria-expanded="${!st.folded}">${st.folded?'Show ▾':'Hide ▴'}</button></div></div>`;
  host.classList.toggle('jd-tablev',!!st.table);
  if(st.table){
    host.innerHTML=head+`<div class="jd-grid"><div class="jd-card wide"><h3>Jobs per ${M.weeks?'week':'month'}</h3><div class="jd-table-wrap"><table class="jd-table"><thead><tr><th>${M.weeks?'Week':'Month'}</th><th>In progress</th>${wt?'<th>Waiting for invoice</th>':''}<th>Approved &amp; locked</th><th>Total</th></tr></thead><tbody>${M.months.map(m=>`<tr><td>${esc(m.long)}</td><td>${N(m.progress)}</td>${wt?`<td>${N(m.waiting)}</td>`:''}<td>${N(m.locked)}</td><td>${N(m.total)}</td></tr>`).join('')}</tbody></table></div></div>
     <div class="jd-card"><h3>Where the jobs stand</h3><table class="jd-table"><tbody>${standRows.map(s=>`<tr><td>${esc(s.label)}</td><td>${N(s.n)}</td></tr>`).join('')}</tbody></table></div>
     <div class="jd-card"><h3>Busiest routes</h3><table class="jd-table"><thead><tr><th>Route</th><th>Jobs</th></tr></thead><tbody>${M.routes.slice(0,12).map(r=>`<tr><td>${esc(r.from)} → ${esc(r.to)}</td><td>${N(r.n)}</td></tr>`).join('')||'<tr><td colspan="2">—</td></tr>'}</tbody></table></div>
     <div class="jd-card"><h3>Suppliers chosen</h3><table class="jd-table"><thead><tr><th>Supplier</th><th>Jobs</th></tr></thead><tbody>${M.suppliers.slice(0,12).map(s=>`<tr><td>${esc(s.name)}</td><td>${N(s.n)}</td></tr>`).join('')||'<tr><td colspan="2">—</td></tr>'}</tbody></table></div></div>`;
    wire(host,opt,M);return}
  const curStatus=opt.status||'';
  host.innerHTML=head+`<div class="jd-grid">
   <section class="jd-card wide" data-jd-chart="months"><h3>Jobs per ${M.weeks?'week':'month'}<small>by the job's date</small><span class="jd-legend">${ser.filter(s=>wt||s.cls!=='s2').map(s=>`<span${s.cls==='s2'?` title="Approved, and the supplier's invoice is not approved yet"`:''}><i class="${s.cls}-key"></i>${esc(s.name)}</span>`).join('')}</span></h3>
    ${columnsSvg(cols,ser,{width:wideW,height:128,title:M.weeks?'Jobs per week':'Jobs per month',peak:true,aria:d=>`${d.long}: ${d.total} jobs — ${d.progress} in progress, ${d.waiting?d.waiting+' waiting for invoice, ':''}${d.locked} approved and locked`})}
    ${M.undated?`<p class="jd-note">${N(M.undated)} job${M.undated>1?'s':''} without a date — only in “Where the jobs stand”.</p>`:''}
    <div class="jd-tip" aria-hidden="true"></div></section>
   <section class="jd-card" data-jd-chart="stand"><h3>Where the jobs stand<small>every job, now · click to filter</small></h3>
    ${barsHtml(standRows.map(s=>({key:s.key,label:s.label,n:s.n,on:curStatus===s.key,title:`Show only: ${s.label}`})),{kind:'jd-status'})}</section>
   <section class="jd-card narrow" data-jd-chart="routes"><h3>Busiest routes<small>click to search</small></h3>
    ${barsHtml(M.routes.slice(0,5).map((r,i)=>({key:i,label:`${r.from||'?'} → ${r.to||'?'}`,n:r.n,title:`Search: from ${r.from} to ${r.to}`})),{kind:'jd-route',empty:'No route written on these jobs yet.'})}
    ${M.suppliers.length?`<div class="jd-total" title="${esc(M.suppliers.slice(0,6).map(x=>`${x.name}: ${x.n} job${x.n===1?'':'s'}`).join('\n'))}"><span>Chosen most</span><b>${esc(M.suppliers[0].name)} · ${N(M.suppliers[0].n)}</b></div>`:''}</section>
  </div>`;
  // the colour keys and fills (CSS classes, so light / dark swap in one place)
  const sty=host.querySelector('style.jd-fills')||Object.assign(document.createElement('style'),{className:'jd-fills'});
  sty.textContent='.jd .s1{fill:var(--jd-s1)}.jd .s2{fill:var(--jd-s2)}.jd .s3{fill:var(--jd-s3)}.jd .s1-key{background:var(--jd-s1)}.jd .s2-key{background:var(--jd-s2)}.jd .s3-key{background:var(--jd-s3)}';host.append(sty);
  wire(host,opt,M,cols,vals,money)}

function wire(host,opt,M,cols,vals,money){
  host.onclick=e=>{const b=e.target.closest('button,[data-i]');if(!b)return;const st=host._jd;
    if(b.dataset.jdRange){st.range=b.dataset.jdRange;try{localStorage.setItem('bm_jd_range',st.range)}catch(_){}opt.redraw&&opt.redraw();return}
    if(b.hasAttribute('data-jd-older')){st.range='all';try{localStorage.setItem('bm_jd_range','all')}catch(_){}opt.redraw&&opt.redraw();return}
    if(b.hasAttribute('data-jd-table')){st.table=!st.table;opt.redraw&&opt.redraw();return}
    if(b.hasAttribute('data-jd-fold')){st.folded=!st.folded;try{localStorage.setItem('bm_jd_fold',st.folded?'1':'0')}catch(_){}opt.redraw&&opt.redraw();return}
    if(b.dataset.jdStatus!==undefined){opt.onStatus&&opt.onStatus(b.dataset.jdStatus);return}
    if(b.dataset.jdRoute!==undefined){const r=M.routes[+b.dataset.jdRoute];if(r&&opt.onSearch)opt.onSearch(`from ${r.from} to ${r.to}`);return}
    if(b.dataset.jdSup!==undefined){const s=M.suppliers[+b.dataset.jdSup];if(s&&opt.onSearch)opt.onSearch(s.name);return}
    const col=e.target.closest('[data-jd-chart="months"] .col');if(col&&opt.onMonth){const m=M.months[+col.dataset.i];if(m)opt.onMonth(m.key,m.long)}};
  if(!cols)return;
  const tipFor=(card,list,fmt)=>{if(!card)return;const tip=card.querySelector('.jd-tip');
    const show=g=>{const d=list[+g.dataset.i];if(!d)return;tip.innerHTML=fmt(d);tip.classList.add('on');const cr=card.getBoundingClientRect(),gr=g.getBoundingClientRect();
      let x=gr.left-cr.left+gr.width/2-tip.offsetWidth/2;x=Math.max(6,Math.min(x,cr.width-tip.offsetWidth-6));tip.style.left=x+'px';tip.style.top=Math.max(6,gr.top-cr.top-tip.offsetHeight+30)+'px';
      card.querySelectorAll('.col.on').forEach(c=>c.classList.remove('on'));g.classList.add('on')};
    const hide=()=>{tip.classList.remove('on');card.querySelectorAll('.col.on').forEach(c=>c.classList.remove('on'))};
    card.querySelectorAll('.col').forEach(g=>{g.addEventListener('pointerenter',()=>show(g));g.addEventListener('focus',()=>show(g));g.addEventListener('pointerleave',hide);g.addEventListener('blur',hide)})};
  tipFor(host.querySelector('[data-jd-chart="months"]'),cols,d=>`<b>${esc(d.long)} · ${N(d.total)} job${d.total===1?'':'s'}</b><div><span><i class="s1-key"></i>In progress</span><span>${N(d.progress)}</span></div>${d.waiting?`<div><span><i class="s2-key"></i>Waiting for invoice</span><span>${N(d.waiting)}</span></div>`:''}<div><span><i class="s3-key"></i>Approved &amp; locked</span><span>${N(d.locked)}</span></div>${opt.onMonth?`<div><span>Click to show this ${d.week?'week':'month'}</span><span></span></div>`:''}`);}

const api={model,render,niceTicks,stageOf,STAGES};
if(typeof module==='object'&&module.exports)module.exports=api;else root.BMJobDash=api;
})(typeof self!=='undefined'?self:this);
