/* BoilerMech 1C77 — Job › Analysis (the page drawn on the whiteboard: "Analysis of quote — unit economics").

   One view, nothing to scroll (1C76): the table on the left, the chart top right, the Details under it (the price you
   click, and every supplier's table) — the table tightens itself to fit, the chart takes the room left; below 1100 px
   the cards go one under the other. The cards:
     left  · the supplier comparison worksheet as unit economics — every fee, every supplier: what it quoted
             (600 / 3 TRIP) and what one unit costs (= 200). "Compare at" turns every price into the same quantity:
             per 1 unit, as quoted, or a quantity you type (× 2 = 400) — the lowest of each fee is marked.
             Fee by fee the manager (M, violet) and the COO (C, gold) may tick what they find right — optional (1C72), the
             job is approved without them: each sees only its
             own tick to click; the other's (and, for everyone else, both) only to see — ticked or not (1C79). A tick keeps what the fee was, so a fee
             changed afterwards shows "!" (changed since ticked). Only the manager can set M, only the COO can set C
             (1C79: not an admin either); the server checks it again. Both columns are always shown (1C79).
     right · the fee you click, one chart at a time (the switch at the top right, remembered):
             Over time — one fee, every price for ONE unit (one trip, one CBM … — "Compare at" × 3 is the table's, a line
                         never adds up several trips): a line per supplier of this job (A, B, C … in the worksheet's colours)
                         through its earlier quotes (○), its checked invoices (●), today's quote (◆) named at the end with its
                         price; Quotes · Invoices · Both (the line runs through the quotes, an invoice is a dot); period, same
                         route / any route, which suppliers; under it each supplier's last quote / last invoice / lowest /
                         median.
             Per km    — (1C74, lorry and transport fees) is each quote a fair price for this trip? In ringgit: the fair
                         price (the typical rate per km of the trips of about this distance × this trip's km) with its usual
                         range, each supplier's quote against it with a verdict (Good price · Fair · High), its last quote
                         and last invoice at this trip's km, what it usually charges against the market, and the rate per
                         km by distance.
             By distance — the same fee on every route, one point per earlier trip — x the km,
                         y what one trip cost — the dashed line is the typical price for the distance, ◆ this job's quotes
                         at this job's km; under it each supplier's RM / km now, at its last quote and its last invoice
                         (with the date and the km), against the typical one. The km are worked out
                         by the same rules as the per-km history check, Journey and Insights (backend/fee_km.py): a lorry
                         on a road + sea route is measured on the road it drives, not across the sea.
   1C71 · every point can be clicked (or reached with the arrow keys and Enter): a card with the date, the job or the
   invoice, the route, the project, the price as billed, this job's price against it, and where to open it (the job, the
   invoice check, or the invoice in Journey — in a new tab). Pointing at a supplier (a point, its chip, its row) fades the
   others. A click on a last quote / last invoice in the table shows that point.
   History comes from the same lookups as before: /api/quotation-trips/history (vehicle) or /fee-history (other fees)
   over time, /api/quotation-history (the per-km history check) by km. Nothing here changes the job; a tick changes only
   the tick (POST …/fee-tick, through api.feeCheck).

   Installed from inside the workbench: BMJobAnalysisInstall(api) → {open(rowId), close(), isOpen(), refresh()}.
   api = {doc (getter), esc, toast, MONEY, price(b), amount(v), hgItems(), hostFull(on), today(), role(),
          feeCheck(rowId, as, on) → Promise, measure(rowId, supplierId, routeKm) → {km, trips, net, perKm, label, transport}} */
(function(){
'use strict';
const PAL={light:['#257de0','#f47230','#00b894','#f2a600','#ee7fac','#008a17'],dark:['#338ced','#e76624','#00a888','#d28e05','#e24d8b','#0aac23']};
const OTHER={light:'#8a94a6',dark:'#7c8799'};
const MN=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmtDate=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MN[+m[2]-1]} ${m[1]}`:'no date'};
const fmtWhen=s=>{const d=new Date(s||'');if(isNaN(d))return fmtDate(s);return `${d.getDate()} ${MN[d.getMonth()]} ${d.getFullYear()}, ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`};
const normSup=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
/* 1D45: one supplier under two spellings, never two companies that begin alike (bm_history_chart.js) */
const sameSup=(a,b)=>window.BMHistoryChart&&BMHistoryChart.same?BMHistoryChart.same(a,b):normSup(a)===normSup(b);
const dayNo=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?Date.UTC(+m[1],+m[2]-1,+m[3])/864e5:null};
const median=a=>{const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length?(s.length%2?s[m]:(s[m-1]+s[m])/2):null};
const fmtQty=q=>{const n=Number(q);return Number.isInteger(n)?String(n):String(Math.round(n*1000)/1000)};
const fmtKm=v=>{const n=Number(v);return !isFinite(n)?'—':n>=100?Math.round(n).toLocaleString('en-MY'):n.toLocaleString('en-MY',{maximumFractionDigits:1})};
function niceStep(range,n){const raw=range/(n||4),p=Math.pow(10,Math.floor(Math.log10(raw||1))),f=raw/p;return (f<=1?1:f<=2?2:f<=2.5?2.5:f<=5?5:10)*p}
const axisNum=(v,big)=>!v?'0':big?(v/1000).toLocaleString('en-MY',{maximumFractionDigits:1})+'K':Math.round(v).toLocaleString('en-MY');
const WHO={manager:'Manager',coo:'COO'};

/** the typical price for the distance — the dashed line:
 *   · a straight line (a fixed part + a price per km) when the trips cover a range of distances and the price rises with the km
 *   · else, with 3 or more trips within ±30 % of this job's km, their median (a short level line over those distances)
 *   · else the median RM per km × the km */
function fitLine(pts,jobKm){const n=pts.length;if(!n)return null;
  const xs=pts.map(p=>p.km),ys=pts.map(p=>p.v);const mx=xs.reduce((a,b)=>a+b,0)/n,my=ys.reduce((a,b)=>a+b,0)/n;
  const sxx=xs.reduce((a,x)=>a+(x-mx)**2,0),sxy=xs.reduce((a,x,i)=>a+(x-mx)*(ys[i]-my),0);const span=Math.max(...xs)-Math.min(...xs);
  if(n>=4&&sxx>0&&span>=Math.max(...xs)*.15){const b=sxy/sxx,a=my-b*mx;if(b>0&&a>-0.25*my)return {kind:'line',a,b,n,at:x=>Math.max(0,a+b*x)}}
  if(jobKm>0){const near=pts.filter(p=>Math.abs(p.km-jobKm)<=jobKm*.3);
    if(near.length>=3){const v=median(near.map(p=>p.v)),k=near.map(p=>p.km);return {kind:'near',a:v,b:0,n:near.length,lo:Math.min(...k),hi:Math.max(...k),routes:new Set(near.map(p=>p.route)).size,at:()=>v}}}
  const per=median(pts.map(p=>p.perKm));return per>0?{kind:'perkm',a:0,b:per,n,at:x=>per*x}:null}
const fitWords=f=>f.kind==='line'?`drawn through ${f.n} trip${f.n===1?'':'s'}`:f.kind==='near'?`the median of ${f.n} trips at ${fmtKm(f.lo)}${f.hi-f.lo>=1?'–'+fmtKm(f.hi):''} km`:`the median RM / km of ${f.n} trip${f.n===1?'':'s'}`;
window.BMJobAnalysisInstall=function(api){
const esc=api.esc,MONEY=api.MONEY;
const ls=(k,d)=>{try{const v=localStorage.getItem(k);return v==null?d:v}catch(_){return d}};
const S={open:false,edit:false,dirty:false,mode:'unit',qty:2,group:ls('bm_ja_group','job')==='svc'?'svc':'job',kindMap:new Map(),kindBusy:false,kindErr:false,period:['3','6','12','24','all'].includes(ls('bm_ja_period','12'))?ls('bm_ja_period','12'):'12',view:['km','dist'].includes(ls('bm_ja_view','time'))?ls('bm_ja_view','time'):'time',
  kind:['both','quote','inv'].includes(ls('bm_ja_kind','both'))?ls('bm_ja_kind','both'):'both',sel:null,
  show:{now:true},any:false,row:null,part:'',size:'',leftOpen:false,hide:new Set(),others:null,kmOthers:true,cache:new Map(),seq:0,table:false,wasFull:false,data:null,err:'',
  kmCache:new Map(),kmData:null,kmErr:'',kmSeq:0,ticking:new Set()};
const dark=()=>document.documentElement.dataset.theme!=='light';
const pal=()=>PAL[dark()?'dark':'light'];
const doc=()=>api.doc;
const sups=()=>(doc()?.suppliers||[]).map((s,i)=>({id:s.id,i,name:String(s.name||'').trim()||`Supplier ${i+1}`,color:pal()[i%6]}));
const rowsAll=()=>{const out=[];for(const sec of doc()?.sections||[])for(const r of sec.rows||[])out.push({sec,r});return out};
const feeName=r=>String(r?.name||'').split('\n')[0].trim()||'Fee';
const num=v=>{const n=api.amount(v);return n==null||!isFinite(n)?null:n};
const curRow=()=>rowsAll().find(x=>x.r.id===S.row)?.r||null;

/* one cell: what the supplier quoted, and per unit */
function cell(r,s){const b=r.bids?.[s.id];
  if(!b)return {kind:'none'};
  if(b.notApplicable)return b.includedIn?{kind:'incl',host:feeName(rowsAll().find(x=>x.r.id===b.includedIn)?.r)}:{kind:'na'};
  if(!String(b.rate??'').trim())return {kind:'none'};
  const total=api.price(b);if(total==null||!isFinite(total))return {kind:'none'};
  const q=num(b.qty);const qty=q&&q>0?q:1;return {kind:'price',total,qty,unit:total/qty,uom:String(b.uom||'').trim().toUpperCase()}}
const shown=(c)=>S.mode==='quoted'?c.total:S.mode==='qty'?c.unit*(S.qty>0?S.qty:1):c.unit;
const priced=r=>Object.values(r.bids||{}).some(b=>b&&!b.notApplicable&&String(b.rate??'').trim());

/* ── the manager's / the COO's tick, fee by fee ── */
const role=()=>{try{return String(api.role?api.role():'')}catch(_){return ''}};
// 1C79: strictly one's own tick — the manager sets M, the COO sets C; nobody ticks for anyone else (an admin or a user only sees them)
// 1C91: the manager's column is ticked by whoever holds the Approve right (an administrator ticks for nobody)
const canTick=as=>{if(as==='manager'){try{if(api.approver)return role()!=='admin'&&!!api.approver()}catch(_){}}return role()===as};
const checksOf=r=>((doc()?.feeChecks||{})[r.id])||{};
// what the fee is now, the way the server keeps it with a tick (quotation_board._fee_snap)
function snapNow(r){const out={};for(const sp of doc()?.suppliers||[]){const b=r.bids?.[sp.id]||{};
    out[sp.id]=b.notApplicable?{na:true,in:String(b.includedIn||'')}:{r:String(b.rate??'').trim(),q:String(b.qty??'').trim(),u:String(b.uom||'').trim().toUpperCase(),x:String(b.fx??'').trim()||'1'}}
  return {n:feeName(r),s:out}}
const sameNum=(a,b)=>{const x=num(a),y=num(b);if(x==null&&y==null)return String(a??'').trim()===String(b??'').trim();return x!=null&&y!=null&&Math.abs(x-y)<0.0005};
/** true when the fee was changed after it was ticked (a name, a rate, a QTY, a UOM, an Ex rate or an N/A) */
function changedSince(t,r){const a=t&&t.snap;if(!a)return false;const b=snapNow(r);
  if(String(a.n||'').trim().toLowerCase()!==String(b.n||'').trim().toLowerCase())return true;
  const ids=new Set([...Object.keys(a.s||{}),...Object.keys(b.s||{})]);
  for(const id of ids){const p=(a.s||{})[id]||{},q=(b.s||{})[id]||{};
    if(!!p.na!==!!q.na)return true;
    if(p.na){if(String(p.in||'')!==String(q.in||''))return true;continue}
    if(!sameNum(p.r,q.r)||!sameNum(p.q,q.q)||String(p.u||'').toUpperCase()!==String(q.u||'').toUpperCase()||!sameNum(p.x||'1',q.x||'1'))return true}
  return false}
/** the tick columns shown: your own (to click), and the other one's only once somebody has ticked — none for a reader of an unticked job */
const tickCols=()=>['manager','coo'];   // 1C79: always both — everyone sees whether the manager and the COO have ticked
function tickBtn(r,as){const t=checksOf(r)[as];const chg=t?changedSince(t,r):false;const busy=S.ticking.has(r.id+':'+as);
  const title=t?`${WHO[as]} ✓ ${t.by||''} · ${fmtWhen(t.at)}${chg?' — the fee changed after this tick: click to tick it again as it is now':' · click to take the tick off'}`
    :`Optional — tick when you have checked this fee (${WHO[as]})`;
  return `<button type="button" class="ja-tick ${as}${t?' on':''}${chg?' chg':''}${busy?' busy':''}" data-ja-tick="${as}" data-row="${esc(r.id)}" aria-pressed="${!!t}" ${busy?'disabled':''} title="${esc(title)}" aria-label="${esc(`${WHO[as]} tick for ${feeName(r)}: ${t?(chg?'ticked, changed since':'ticked'):'not ticked'}`)}">${t?(chg?'!':'✓'):as==='manager'?'M':'C'}</button>`}
function tickMark(r,as){const t=checksOf(r)[as];if(!t)return `<span class="ja-tmark ${as} none" role="img" title="${esc(WHO[as]+' — not ticked')}" aria-label="${esc(WHO[as]+' not ticked')}">${as==='manager'?'M':'C'}</span>`;const chg=changedSince(t,r);
  return `<span class="ja-tmark ${as}${chg?' chg':''}" role="img" title="${esc(`${WHO[as]} ✓ ${t.by||''} · ${fmtWhen(t.at)}${chg?' — the fee changed after this tick':''}`)}" aria-label="${esc(`${WHO[as]} ticked${chg?', changed since':''}`)}">${chg?'!':'✓'}</span>`}
const tickCell=(r,cols)=>priced(r)?cols.map(as=>canTick(as)?tickBtn(r,as):tickMark(r,as)).join(''):'';
function tickCounts(){const rows=rowsAll().map(x=>x.r).filter(priced);const n={total:rows.length,manager:0,coo:0,chg:0};
  for(const r of rows){const c=checksOf(r);for(const as of ['manager','coo'])if(c[as]){n[as]++;if(changedSince(c[as],r))n.chg++}}return n}
// 1C72: the ticks are optional — a help for the manager / the COO, never needed to approve the job; the count says so
function tickCountHtml(cols){const n=tickCounts();if(!n.total||!cols.length)return '';const none=cols.every(as=>!n[as]);
  const tip='Optional — tick the fees you have checked, if you want to. Approving the job never needs a tick.';
  return `<span class="ja-tkn${none?' none':''}" role="status" title="${tip}">${none?`<span class="opt">Ticks optional</span>`
    :cols.map(as=>`<span class="${as}"><i>${as==='manager'?'M':'C'}</i>${n[as]} of ${n.total}</span>`).join('')+'<span class="opt">optional</span>'}${n.chg?`<span class="chg" title="Changed after the tick — check them again">${n.chg} changed</span>`:''}</span>`}
async function tick(rowId,as){const r=rowsAll().find(x=>x.r.id===rowId)?.r;if(!r||!canTick(as)||!api.feeCheck)return;
  const on=!checksOf(r)[as]||changedSince(checksOf(r)[as],r);   // a changed fee is ticked again (as it is now)
  const k=rowId+':'+as;if(S.ticking.has(k))return;S.ticking.add(k);paintLeft();
  try{await api.feeCheck(rowId,as,on);api.toast&&api.toast(`${WHO[as]} ${on?'✓':'tick taken off'} · ${feeName(r)}`)}
  catch(e){api.toast&&api.toast(e.message||'The tick could not be saved')}
  finally{S.ticking.delete(k);paintLeft()}}

/* ── by km is for lorry and transport fees (the same words as the per-km history check, quoteMeasures) ── */
const TRANSPORT=/transport|lorry|truck|haulage|trailer|low\s*-?\s*(?:loader|bed|boy)|tipper|(?:side|self)\s*-?\s*loader|curtain\s*-?\s*sid|flat\s*-?\s*bed|step\s*-?\s*deck|multi\s*-?\s*axle|\bhiab\b|\bvans?\b|prime\s*mover|trucking|delivery/i;
const TRIP_UOM=/^(?:per\s*)?(?:trips?|trucks?|lorr(?:y|ies)|units?|trailers?|nos?|sets?|lots?|jobs?|ls|lump\s*sum)$/i;   // the units a trip is quoted in
function kmFits(rowId){const f=rowsAll().find(x=>x.r.id===rowId);if(!f)return false;const A=rowId===S.row?about():null;
  if(A&&A.kind)return !!A.one&&TRANSPORT.test(A.one.name)&&TRIP_UOM.test(A.one.uom)&&!(window.BMTripExtra&&window.BMTripExtra(A.one.name));   // 1D45: a sum of fees has no price per km
  if(window.BMTripExtra&&window.BMTripExtra(f.r.name))return false;                                                                             // nor has a pick up point, or a waiting hour
  for(const s of sups()){try{const m=api.measure&&api.measure(rowId,s.id,null);if(m)return !!m.transport}catch(_){}}
  return TRANSPORT.test([f.sec?.name,f.r.name].filter(Boolean).join(' '))}
// 1C72: three views — Over time, Per km (each supplier's rate per km against the usual rate for this distance, a row
// each) and By distance (the earlier trips by the km driven, the chart of 1C70–1C71)
const view=()=>(S.view==='km'||S.view==='dist')&&kmFits(S.row)?S.view:'time';
const isKm=plot=>plot==='km'||plot==='dist';

/* ── the page ── */
function shell(){let el=document.getElementById('jaPage');if(el)return el;
  el=document.createElement('section');el.id='jaPage';el.className='ja';el.hidden=true;el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-labelledby','jaTitle');
  document.body.append(el);
  el.addEventListener('click',onClick);el.addEventListener('input',onInput);el.addEventListener('change',onInput);
  el.addEventListener('pointerover',e=>{const t=e.target.closest&&e.target.closest('[data-k]');if(t&&!t.closest('svg'))focusK(t.dataset.k)});
  el.addEventListener('pointerout',e=>{const t=e.target.closest&&e.target.closest('[data-k]');if(t&&!t.closest('svg')&&!t.contains(e.relatedTarget))focusK('')});
  el.addEventListener('focusin',e=>{const t=e.target;if(t.matches&&t.matches('[data-ja-rate]')){if(t.dataset.was==null)t.dataset.was=t.value;if(t.dataset.row!==S.row)pick(t.dataset.row)}});
  el.addEventListener('focusout',e=>{const t=e.target;if(t.matches&&t.matches('[data-ja-rate]')&&t.isConnected){delete t.dataset.was;const v=readRate(t.value);if(v!=null&&v!==t.value)t.value=v}});
  el.addEventListener('keydown',e=>{const t=e.target;
    if(t.matches&&t.matches('[data-ja-rate]')){   // 1C77: Enter / Shift+Enter down and up the supplier's column, Esc puts back what was there
      if(e.key==='Enter'){e.preventDefault();moveIn(t,e.shiftKey?-1:1);return}
      if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();moveIn(t,e.key==='ArrowDown'?1:-1);return}
      if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(t.value!==(t.dataset.was??t.value)){t.value=t.dataset.was;typed(t)}else t.blur();return}
      return}
    if(e.key==='Escape'){e.preventDefault();const box=plotOfPop(el.querySelector('.ja-pop'));if(box&&closePop(box)){box.querySelector('svg')?.focus({preventScroll:true});return}close();return}
    if(e.target.closest&&e.target.closest('button'))return;
    const tr=e.target.closest&&e.target.closest('tr[data-ja-row]');if(tr&&(e.key==='Enter'||e.key===' ')){e.preventDefault();pick(tr.dataset.jaRow)}
    if(tr&&(e.key==='ArrowDown'||e.key==='ArrowUp')){e.preventDefault();const all=[...el.querySelectorAll('tr[data-ja-row]')];const i=all.indexOf(tr)+(e.key==='ArrowDown'?1:-1);if(all[i]){all[i].focus();pick(all[i].dataset.jaRow)}}});
  return el}
function open(rowId){const d=doc();if(!d)return;const el=shell();
  S.wasFull=document.body.classList.contains('worksheet-focus');if(!S.wasFull)api.hostFull(true);
  S.open=true;el.hidden=false;document.body.classList.add('ja-open');
  const first=rowsAll().find(x=>priced(x.r));
  S.row=rowId||S.row&&rowsAll().some(x=>x.r.id===S.row)&&S.row||first?.r.id||rowsAll()[0]?.r.id||null;
  // 1D45: a quotation saved a minute ago counts: nothing is kept from the last time. What a row for a kind of fee is made of stands in Quote Data: it is read first
  S.cache.clear();S.kmCache.clear();S.part='';S.size='';S.leftOpen=false;S.data=null;const LP=window.BMJobLorryPick,old=LP&&LP.age?LP.age():0;paint();
  if(old>30000){const wait=!isFinite(old)&&window.BMKindHistory&&rowsAll().some(x=>BMKindHistory.kindOf(x.r)),go=()=>{if(S.open&&doc()&&doc().id===d.id){paintRight();ensure()}};if(!wait)ensure();LP.load(true).then(go,()=>{if(wait)go()})}else ensure();
  setTimeout(()=>el.querySelector('.ja-back')?.focus(),30)}
function close(){const el=document.getElementById('jaPage');if(!el||el.hidden)return;el.hidden=true;S.open=false;S.edit=false;document.body.classList.remove('ja-open');if(!S.wasFull)api.hostFull(false);
  if(S.dirty){S.dirty=false;try{api.edited&&api.edited()}catch(_){}}   // 1C77: the worksheet shows what was typed here
  document.getElementById('jaOpenBtn')?.focus()}
function pick(id){if(!id||id===S.row)return;S.row=id;S.part='';S.size='';S.leftOpen=false;S.hide.clear();S.sel=null;paintLeftSel();paintRight();ensure()}
/** read what the chart on show needs (the other one is read when it is switched to) */
function ensure(){if(view()!=='time')loadKm();else load()}

let RO=null,raf=0;
function paint(){const el=shell(),d=doc();const m=d.meta||{};
  const route=[m.origin,m.destination].filter(Boolean).join(' → ');
  el.innerHTML=`<header class="ja-top">
    <button type="button" class="ja-back" data-ja="close">← Back to the job</button>
    <div class="ja-title"><span class="ja-eyebrow">Analysis · unit economics</span><h2 id="jaTitle">${esc(d.quotationNumber||'New job')}${m.project?' · '+esc(m.project):''}${route?` <small>${esc(route)}</small>`:''}</h2></div>
    <div class="ja-cmp" role="group" aria-label="Compare at"><span>Compare at</span>
     <span class="ja-seg"><button type="button" data-ja-mode="unit" aria-pressed="${S.mode==='unit'}" title="Every price for one unit (one trip, one container, one CBM …)">Per 1 unit</button><button type="button" data-ja-mode="qty" aria-pressed="${S.mode==='qty'}" title="Every price for the same quantity">Qty</button><button type="button" data-ja-mode="quoted" aria-pressed="${S.mode==='quoted'}" title="As each supplier quoted it (its own quantity)">As quoted</button></span>
     <label class="ja-qty" ${S.mode==='qty'?'':'hidden'}><span class="sr">Quantity</span>× <input type="number" min="0.01" step="any" value="${S.qty}" data-ja-qty aria-label="Quantity to compare at"></label></div>
  </header>
  <div class="ja-body"><section class="ja-left" aria-label="Unit economics"></section><section class="ja-right" aria-label="The fee you picked"></section><section class="ja-detail" aria-label="Details"></section></div>`;
  paintLeft();paintRight();
  if(!RO&&window.ResizeObserver){RO=new ResizeObserver(()=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>{fitLayout();stickyTops();drawPlots()})})}
  const rc=el.querySelector('.ja-right'),bd=el.querySelector('.ja-body');if(RO&&rc){RO.disconnect();RO.observe(rc);if(bd)RO.observe(bd)}}
/* 1C76 · the page itself never scrolls; the table never slides sideways: when it is wider than its column (or taller
   than its card) it goes one line a fee (c1), and when still wider, smaller (c2). A job with more fees than the card
   holds scrolls up and down inside the table only ("over") — its heading row stays on top, the section rows do not */
function fitLayout(){const host=document.querySelector('#jaPage .ja-left');if(!host)return;const w=host.querySelector('.ja-scroll'),t=host.querySelector('.ja-table');if(!w||!t)return;
  host.classList.remove('c1','c2','over');if(matchMedia('(max-width:860px)').matches)return;
  const wide=()=>t.offsetWidth>w.clientWidth+1,tall=()=>t.offsetHeight>w.clientHeight+1;
  if(wide()||tall())host.classList.add('c1');if(wide())host.classList.add('c2');if(tall())host.classList.add('over')}

/* ── 1C77 · typing the rates in Analysis: the same change as typing in the worksheet (api.setBid — saved the same way),
   and the table, the chart and the details follow while you type. Only the rate is typed here (QTY, UOM and Ex rate stay
   in the worksheet); a locked job, or a reader without Quotation Edit, has no "Edit prices". ── */
const canEdit=()=>{try{return !!(api.canEdit&&api.setBid&&api.canEdit())}catch(_){return false}};
// 1C79: an approved (locked) job: no "Edit prices" — a Locked chip says why
const locked=()=>{try{return !!(api.locked&&api.locked())}catch(_){return false}};
function editCell(r,s,c,lo,hi){const b=r.bids?.[s.id]||{};const rate=String(b.rate??'');
  const v=c.kind==='price'?shown(c):null;const low=v!=null&&lo!=null&&Math.abs(v-lo)<0.005&&hi-lo>0.005;
  const q=num(b.qty);const qty=q&&q>0?q:1;const u=String(b.uom||'').trim().toUpperCase();
  const sub=c.kind==='price'?(S.mode==='unit'&&qty!==1?`÷ ${fmtQty(qty)} ${esc(u)} = ${MONEY(c.unit)}`:`× ${fmtQty(qty)} ${esc(u)}`):b.notApplicable?'N/A':/^\s*(?:US|USD|SGD|EUR)\b/i.test(rate)?'needs the Ex Rate (in the job)':'';
  return `<td class="ja-c edit${low?' low':''}${c.kind==='price'?'':' empty'}"><input class="ja-in" type="text" inputmode="decimal" autocomplete="off" spellcheck="false" title="${esc(sub.replace(/&[a-z]+;/g,''))}" data-ja-rate data-row="${esc(r.id)}" data-sid="${esc(s.id)}" value="${esc(rate)}" placeholder="${b.notApplicable?'N/A':'—'}" aria-label="${esc(`Rate of ${feeName(r)} for ${s.name}`)}">${sub?`<small>${sub}</small>`:''}</td>`}
let liveT=0;
/** after a rate is typed: the table (the caret stays where it was), then the chart and the details of that fee */
function leftKeep(){const a=document.activeElement;
  const at=a&&a.matches&&a.matches('[data-ja-rate]')?{r:a.dataset.row,s:a.dataset.sid,p:a.selectionStart,q:a.selectionEnd,was:a.dataset.was,bad:a.classList.contains('bad'),v:a.value}:null;
  paintLeft();
  if(at){const i=document.querySelector(`#jaPage [data-ja-rate][data-row="${CSS.escape(at.r)}"][data-sid="${CSS.escape(at.s)}"]`);
    if(i){i.value=at.v;if(at.bad)i.classList.add('bad');/* what is being typed stays as it is typed */if(at.was!=null)i.dataset.was=at.was;i.focus({preventScroll:true});try{i.setSelectionRange(at.p,at.q)}catch(_){}}}}
function live(rid){clearTimeout(liveT);liveT=setTimeout(()=>{if(!S.open)return;leftKeep();if(rid===S.row)paintRight()},160)}
// 1D32: read as the worksheet reads it ("USD 650", "2,850.50", "1.2k", "=1400*2") — a rate in USD was called wrong here
const readRate=v=>{const s=String(v).trim();if(!s)return '';if(!api.readRate)return num(s)!=null?s:null;return api.readRate(s)};
function typed(t){const v=readRate(t.value),ok=v!=null;t.classList.toggle('bad',!ok);t.setAttribute('aria-invalid',String(!ok));
  if(!ok)return;if(api.setBid(t.dataset.row,t.dataset.sid,'rate',v)){S.dirty=true;live(t.dataset.row)}}
function moveIn(t,d){const all=[...document.querySelectorAll(`#jaPage [data-ja-rate][data-sid="${CSS.escape(t.dataset.sid)}"]`)];const n=all[all.indexOf(t)+d];
  if(n){n.focus();n.select()}}

/* ── left: the worksheet as unit economics, with the ticks ── */
function paintLeft(){const host=document.querySelector('#jaPage .ja-left');if(!host)return;const list=sups().filter((s,i)=>i<6);
  const can=canEdit();if(!can)S.edit=false;const ed=S.edit;
  const keep=host.querySelector('.ja-scroll')?.scrollTop||0;
  const modeWord=S.mode==='unit'?'per 1 unit':S.mode==='qty'?`for ${S.qty} unit${S.qty==1?'':'s'}`:'as quoted';
  const cols=tickCols();const tk=cols.length>0;const span=list.length+1+(tk?1:0);
  let body='',n=0;const G=groupsOf();
  for(const sec of G||[]){
    body+=secRow(sec,list,tk,span);
    for(const r of sec.rows){n++;const cells=list.map(s=>cell(r,s));const pr=cells.filter(c=>c.kind==='price');
      const uoms=[...new Set(pr.map(c=>c.uom).filter(Boolean))];const mixed=uoms.length>1,cmp=c=>mixed&&S.mode!=='quoted'?c.total:shown(c);   // 1D46: RM 12 a CBM is not lower than RM 250 a set: with two units the amounts are compared
      const vals=pr.map(cmp);const lo=vals.length>1?Math.min(...vals):null,hi=vals.length>1?Math.max(...vals):null;
      body+=`<tr data-ja-row="${esc(r.id)}" tabindex="${ed?'-1':'0'}" class="${S.row===r.id?'on':''}" aria-selected="${S.row===r.id}">
       ${tk?`<td class="ja-tk n${cols.length}">${tickCell(r,cols)}</td>`:''}
       <th scope="row"><span class="ja-no">${n}</span><b>${esc(feeName(r))}</b>${mixed?`<small class="ja-warn" title="The suppliers quote this fee in different units (${esc(uoms.join(' / '))}) — check what one unit is before comparing">units differ: ${esc(uoms.join(' / '))}</small>`:''}</th>
       ${cells.map((c,ci)=>{if(c.kind==='incl')return `<td class="ja-c incl"><span>in ${esc(c.host)}</span></td>`;
         if(ed)return editCell(r,list[ci],c,mixed?null:lo,hi);
         if(c.kind==='na')return '<td class="ja-c na"><span>N/A</span></td>';if(c.kind!=='price')return '<td class="ja-c none"><span>—</span></td>';
         const v=shown(c);const low=lo!=null&&Math.abs(cmp(c)-lo)<0.005&&hi-lo>0.005;
         const sub=S.mode==='quoted'?`${MONEY(c.unit)} × ${fmtQty(c.qty)} ${esc(c.uom||'')}`:S.mode==='qty'?`${MONEY(c.unit)} × ${fmtQty(S.qty)}`:`${MONEY(c.total)} / ${fmtQty(c.qty)} ${esc(c.uom||'')}`;
         return `<td class="ja-c price${low?' low':''}" title="${sub}${low?' · the lowest':''}"><small>${sub}</small><b>${S.mode==='unit'?'= ':''}${MONEY(v)}</b>${low?'<em>lowest</em>':''}</td>`}).join('')}</tr>`}
    body+=secTotal(sec,list,tk)}
  const totals=list.map(s=>{let t=0,k=0;for(const {r} of rowsAll()){const c=cell(r,s);if(c.kind==='price'){t+=c.total;k++}}return {t,k}});
  // 1C83 / 1C85: every supplier's grand total — its total with discount and SST. Fumigation & insurance are quoted by
  // other suppliers: they are not in these columns (1C85), they are compared in their own view (Fumigation & insurance)
  const svc=(()=>{try{return api.services?api.services():[]}catch(_){return []}})();
  const GT=list.map(s=>{try{const g=api.grand?api.grand(s.id):null;return g?{...g,grand:g.gross}:null}catch(_){return null}});
  const gFull=GT.filter(g=>g&&g.priced&&!g.missing);const gLo=gFull.length>1?Math.min(...gFull.map(g=>g.grand)):null;const gMany=new Set(gFull.map(g=>g.grand.toFixed(2))).size>1;
  const grandRow=GT.some(g=>g)?`<tr class="ja-grand"><th scope="row"${tk?' colspan="2"':''} class="ja-lab" title="What each supplier's whole quote comes to: the fees, less the discount, plus SST">Grand total<small>incl. discount &amp; SST</small></th>${list.map((s,i)=>{const g=GT[i];
      if(!g||!g.priced)return '<th class="ja-gt none"><b>—</b><small>not quoted</small></th>';const low=gLo!=null&&gMany&&!g.missing&&Math.abs(g.grand-gLo)<0.005;
      return `<th class="ja-gt${low?' low':''}" title="${esc(s.name)}: fees RM ${MONEY(g.net+(g.discount||0))}${g.discount?` − discount RM ${MONEY(g.discount)}`:''}${g.sst?` + SST RM ${MONEY(g.sst)}`:''} = RM ${MONEY(g.grand)}${g.missing?` — ${g.missing} fee${g.missing===1?'':'s'} not priced`:''}"><b><i>RM</i>${MONEY(g.grand)}</b>${low?'<em>lowest</em>':''}</th>`}).join('')}</tr>`:'';
  // the bottom of the table, top to bottom: the fees as quoted, the discount and SST (when any), and the grand total
  const anyDisc=GT.some(g=>g&&g.discount),anySst=GT.some(g=>g&&g.sst);
  const footRow=(cls,label,fn)=>`<tr class="${cls}"><th scope="row"${tk?' colspan="2"':''} class="ja-lab">${label}</th>${list.map((s,i)=>{const g=GT[i];return `<td>${g&&g.priced?fn(g):'—'}</td>`}).join('')}</tr>`;
  const foot=`<tr class="ja-foot-fees"><th scope="row"${tk?' colspan="2"':''} class="ja-lab">Total as quoted</th>${totals.map(x=>`<td>${x.k?'RM '+MONEY(x.t):'—'}<small>${x.k} fee${x.k===1?'':'s'} priced</small></td>`).join('')}</tr>`
    +(anyDisc?footRow('ja-foot-adj','Discount',g=>g.discount?'− RM '+MONEY(g.discount):'—'):'')
    +(anySst?footRow('ja-foot-adj','SST',g=>g.sst?'+ RM '+MONEY(g.sst):'—'):'')
    +grandRow;
  // 1C85: the forwarders' fees by the job's sections — or fumigation & insurance, supplier against supplier
  const grp=`<span class="ja-seg ja-grp" role="group" aria-label="What to compare">${[['job','Job sections','The forwarders\' fees, by the sections of the job'],['svc',`${esc(svcWords(svc))}${svc.length?` <i>${svc.length}</i>`:''}`,'Fumigation, insurance, a haulier\'s lorry and other services — quoted by their own suppliers: each supplier\'s price side by side, the lowest marked']].map(([k,l,t])=>`<button type="button" data-ja-group="${k}" aria-pressed="${S.group===k}" title="${t}">${l}</button>`).join('')}</span>`;
  if(!G)body=`<tr><td colspan="${span}" class="ja-empty">Sorting the fees by kind…</td></tr>`;
  const editBtn=can?`<button type="button" class="ja-editbtn${ed?' on':''}" data-ja="edit" aria-pressed="${ed}" title="${ed?'Stop typing prices here (everything typed is saved already)':'Type the rates here — the chart, the totals and the job follow as you type (saved like the worksheet)'}">${ed?'✓ Done':'<svg viewBox="0 0 24 24" width="13" height="13" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg> Edit prices'}</button>`:locked()?'<span class="ja-lockchip" title="The job is approved and locked — prices cannot be changed here or in the worksheet. Duplicate the job for a revision."><svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2"/></svg>Locked</span>':'';
  host.classList.toggle('editing',ed);
  host.innerHTML=`<div class="ja-card-head"><h3 title="${ed?'Type a rate: Enter goes down, Shift+Enter up, Esc puts back what was there':'Click a fee to see it over time'}">Supplier comparison <small>${esc(modeWord)}${ed?' · <b>typing rates</b>':''}</small></h3><span class="ja-lhead">${editBtn}${grp}${tickCountHtml(cols)}</span></div>
   ${S.group==='svc'?svcView(svc):`<div class="ja-scroll"><table class="ja-table${tk?' has-tk':''}"><thead><tr>${tk?`<th scope="col" class="ja-tk-h n${cols.length}" title="Ticked as right, fee by fee — M the manager, C the COO">${cols.map(as=>`<span class="${as==='manager'?'m':'c'}">${as==='manager'?'M':'C'}</span>`).join('')}</th>`:''}<th scope="col">Fee</th>${list.map(s=>`<th scope="col"><i class="ja-key" style="background:${s.color}"></i>${esc(s.name)}</th>`).join('')}</tr></thead>
   <tbody>${body||`<tr><td colspan="${span}" class="ja-empty">No fees yet.</td></tr>`}</tbody>
   <tfoot>${foot}</tfoot></table></div>`}`;
  const sc=host.querySelector('.ja-scroll');if(sc&&keep)sc.scrollTop=keep;fitLayout();stickyTops()}
/** 1C83 · the real height of the head (the names), for what sticks under it · 1C84: the grand total is the table's last
 *  line — it sticks to the bottom of the box, the lines above it (fees, discount, SST, services) scroll */
function stickyTops(){const t=document.querySelector('#jaPage .ja-table');if(!t||!t.tHead)return;const r1=t.tHead.rows[0];
  t.style.setProperty('--ja-h1',(r1?r1.offsetHeight:33)+'px');t.style.setProperty('--ja-hh',t.tHead.offsetHeight+'px');
  const g=t.tFoot&&t.tFoot.querySelector('tr.ja-grand');t.style.setProperty('--ja-gh',(g?g.offsetHeight:0)+'px')}
/** 1C73 · the groups of the table: the job's sections, or every fee in the section of its kind (Transport, Customs,
 *  THC / Port … — the same sorting as Arrange fees and Fee Name Mapping, read from the server once). null: still sorting */
function groupsOf(){const secs=(doc().sections||[]).filter(s=>(s.rows||[]).length);
  if(S.group!=='kind'||!api.kinds)return secs.map(s=>({name:s.name||'Fees',rows:s.rows}));
  const names=secs.flatMap(s=>s.rows.map(feeName));
  if(names.some(n=>!S.kindMap.has(n))&&!S.kindErr){if(!S.kindBusy){S.kindBusy=true;
      Promise.resolve(api.kinds(names)).then(m=>{for(const [n,v] of Object.entries(m||{}))S.kindMap.set(n,(v&&v.section)||'Other charges')}).catch(()=>{S.kindErr=true;api.toast&&api.toast('The fees could not be sorted by kind — shown in the job’s sections')})
        .finally(()=>{S.kindBusy=false;if(S.open)paintLeft()})}
    return null}
  if(S.kindErr)return secs.map(s=>({name:s.name||'Fees',rows:s.rows}));
  const order=api.kindOrder||[],by=new Map();
  for(const s of secs)for(const r of s.rows){const k=S.kindMap.get(feeName(r))||'Other charges';if(!by.has(k))by.set(k,[]);by.get(k).push(r)}
  const rank=k=>{const i=order.indexOf(k);return i<0?order.length:i};
  return [...by].sort((a,b)=>rank(a[0])-rank(b[0])).map(([name,rows])=>({name,rows,kind:true}))}
/** a group's heading row: its name across the table (1C84: its total is under its fees — secTotal) */
/** 1C89 · what is beside the comparison, in words: fumigation & insurance, a haulier's lorry ("Lorry transport"), or both */
function svcWords(svc){const k=new Set((svc||[]).map(x=>x&&x.kind||'Other service'));const lorry=k.has('Lorry transport'),fi=[...k].some(x=>x!=='Lorry transport');
  return lorry&&fi?'Lorry transport and other services':lorry?'Lorry transport':'Other services'}   // 1D64 (asked): not only fumigation and insurance
/** 1C85 · Fumigation & insurance (and other services), quoted by their own suppliers: by kind, every supplier's price
 *  side by side — the lowest marked, the one the job counts said (the lowest unless another was chosen); "Use" picks it */
function svcView(svc){
  if(!svc.length)return `<div class="ja-svcv-empty"><b>No other service yet</b><span>Fumigation, insurance, a survey and the like come from their own suppliers, not from the forwarders compared here. Add them in the job, under its table. Their prices are compared here.</span></div>`;
  const can=canEdit()&&!locked();const kinds=new Map();
  const named=new Map(),kindOf=x=>{const k=x.kind||'Other service',n=String(x.name||'').replace(/\s+/g,' ').trim(),id=n.toUpperCase().replace(/[^A-Z0-9]/g,'');if(k!=='Other service'||!id)return k;if(!named.has(id))named.set(id,n);return named.get(id)};   // 1D64: a survey and a permit are two services, each compared with its own kind
  svc.forEach((x,i)=>{const k=kindOf(x);if(!kinds.has(k))kinds.set(k,[]);kinds.get(k).push({x,i,a:api.svcAmount?api.svcAmount(x):null,used:api.svcCounted?api.svcCounted(x):true})});
  const order=['Lorry transport','Fumigation','Insurance','Other service'];const rank=k=>{const i=order.indexOf(k);return i<0?order.length:i};const K=[...kinds].sort((a,b)=>rank(a[0])-rank(b[0]));
  let sum=0;
  const blocks=K.map(([k,rows])=>{const pr=rows.filter(r=>r.a!=null);const lo=pr.length>1?Math.min(...pr.map(r=>r.a)):null;const many=new Set(rows.map(r=>String(r.x.supplier||'').trim().toUpperCase())).size>1;
    const counted=rows.filter(r=>r.used&&r.a!=null).reduce((t,r)=>t+r.a,0);sum+=counted;
    return `<tbody class="ja-svcv-k"><tr class="ja-sec ja-svc"><th colspan="5">${esc(k)} <small>${rows.length} quote${rows.length===1?'':'s'}${many?' · different suppliers':''}</small></th></tr>
     ${rows.sort((a,b)=>(a.a==null)-(b.a==null)||(a.a||0)-(b.a||0)).map(r=>{const low=lo!=null&&r.a!=null&&Math.abs(r.a-lo)<0.005;
       return `<tr class="ja-svcv-row${r.used?' used':''}"><th scope="row"><b>${esc(r.x.supplier||'Supplier not typed')}</b><small>${esc(r.x.name||k)}</small></th>
        <td class="ja-c"><small>${r.x.rate?`${esc(r.x.rate)} × ${esc(r.x.qty||'1')} ${esc(r.x.uom||'')}`:'no rate yet'}</small></td>
        <td class="ja-c price${low?' low':''}"><b>${r.a==null?'—':'RM '+MONEY(r.a)}</b>${low?'<em>lowest</em>':''}</td>
        <td class="ja-svcv-st">${r.used?'<span class="ja-svcv-use on">Counted in the job</span>':many&&can?`<button type="button" class="ja-svcv-use" data-ja-svcuse="${r.i}" title="Count this supplier's ${esc(k.toLowerCase())} in the job instead">Use this one</button>`:'<span class="ja-svcv-use">Not counted</span>'}</td>
        <td class="ja-svcv-note">${esc(r.x.note||'')}</td></tr>`}).join('')}
     <tr class="ja-subtot"><th scope="row" class="ja-lab"><span class="ja-tl">Total</span>${esc(k)}</th><td></td><td class="ja-sub">RM ${MONEY(counted)}</td><td colspan="2"><small>${many?'one supplier counted — the lowest unless another is chosen':'counted in the job'}</small></td></tr></tbody>`}).join('');
  return `<div class="ja-scroll ja-svcv"><table class="ja-table"><thead><tr><th scope="col">Supplier</th><th scope="col">Rate × QTY</th><th scope="col">Amount</th><th scope="col">In the job</th><th scope="col">Note</th></tr></thead>${blocks}
   <tfoot><tr class="ja-grand"><th scope="row" class="ja-lab">${esc(svcWords(svc))}<small>on top of the forwarder chosen — not in the forwarders' totals</small></th><td></td><th class="ja-gt"><b>RM ${MONEY(sum)}</b></th><td colspan="2"></td></tr></tfoot></table></div>`}
function secRow(g,list,tk,span){const rows=g.rows.filter(priced);
  return `<tr class="ja-sec${g.kind?' kind':''}"><th colspan="${span||list.length+1+(tk?1:0)}">${esc(g.name)} <small>${rows.length} fee${rows.length===1?'':'s'}</small></th></tr>`}
/** 1C84 · under a group's fees: what each supplier quoted for it (as quoted) — the lowest of the suppliers that priced
 *  every fee of it marked; a fee a supplier left out is said ("2 not priced") */
function secTotal(g,list,tk){const rows=g.rows.filter(priced);
  const sub=list.map(s=>{let t=0,k=0,miss=0;for(const r of rows){const c=cell(r,s);if(c.kind==='price'){t+=c.total;k++}else if(c.kind==='none')miss++}return {t,k,miss}});
  const full=sub.filter(x=>x.k&&!x.miss);const lo=full.length>1?Math.min(...full.map(x=>x.t)):null;const many=new Set(full.map(x=>x.t.toFixed(2))).size>1;
  return `<tr class="ja-subtot${g.kind?' kind':''}"><th scope="row"${tk?' colspan="2"':''} class="ja-lab"><span class="ja-tl">${S.mode==='quoted'?'Total':'Total as quoted'}</span>${esc(g.name)}</th>${sub.map(x=>{const low=lo!=null&&many&&!x.miss&&x.k&&Math.abs(x.t-lo)<0.005&&x.k>=Math.max(...full.map(y=>y.k));   // 1D33: the supplier with fewer fees priced here is not "lowest"
    return `<td class="ja-sub${low?' low':''}" title="${x.k?`RM ${MONEY(x.t)} as quoted for the ${x.k} fee${x.k===1?'':'s'} it priced in ${esc(g.name)}${x.miss?` — ${x.miss} not priced`:''}`:'Nothing priced here'}">${x.k?`<span class="ja-amt"><i>RM</i>${MONEY(x.t)}</span>`:'—'}${low?'<em>lowest</em>':''}</td>`}).join('')}</tr>`}
function paintLeftSel(){document.querySelectorAll('#jaPage tr[data-ja-row]').forEach(tr=>{const on=tr.dataset.jaRow===S.row;tr.classList.toggle('on',on);tr.setAttribute('aria-selected',String(on))})}

/* 1D45 (asked: "make sure the data is true: the same route, and it is this fee") · what the right side is about. The fee of the row — or, in a job that took whole
   quotations, where a row is a kind of fee ("Freight & surcharges"), that sum for this job's cargo, or one of the fees in it. An earlier price stands here only
   when it is that fee, on this route and this way round, for the same lorry or container, in the same unit (backend/same_price.py, web/kind_history.js); how many
   others there are, and why they are left out, is said under the chart and listed when it is clicked. */
function about(){const r=curRow();if(!r)return null;const K=window.BMKindHistory,kind=K?K.kindOf(r):'',fees=kind?K.fees(r,doc().suppliers):[];
  const one=fees.length===1?fees[0]:fees.find(f=>f.key===S.part)||null;
  return {r,kind:fees.length?kind:'',fees,one,name:one?one.name:feeName(r),uom:one?one.uom:fees.length?'LOT':unitOf(r)}}
/** one supplier's price of it in this job, for ONE unit */
function nowOf(a,s){if(a.one){const b=a.one.bids[s.id];return b?{unit:b.rate,uom:b.uom}:null}const c=cell(a.r,s);return c.kind==='price'?{unit:c.unit,uom:c.uom}:null}
const secOf=r=>(rowsAll().find(x=>x.r===r)||{sec:{}}).sec;
const lorryText=a=>a.one?a.name:[a.r.tonnage,a.r.lengthFt,a.name].filter(Boolean).join(' ');
/** the day the job is looked at from: today, or its own date when it is older — the earlier prices are those before it */
const asOf=()=>{const t=api.today(),d=String((doc()?.meta||{}).date||'').slice(0,10);return /^\d{4}-\d{2}-\d{2}$/.test(d)&&dayNo(t)-dayNo(d)>14?d:t};

/* ── right: the fee you picked — over time (1C71: one fee, every price for ONE unit) ── */
function itemFor(){const a=about();if(!a)return null;if(a.kind&&!a.one)return {kind:'kind',key:'k|'+a.kind+(((window.BMQuoteCalc.kindOfRow(a.name)||{}).size)?'|'+window.BMQuoteCalc.kindOfRow(a.name).size:''),fee:a.name,uom:'LOT',rows:[a.r]};
  return api.itemOf?api.itemOf(a.name,{uom:a.uom,equipment:a.one?'':[a.r.container,a.r.tonnage,a.r.lengthFt].filter(Boolean).join(' '),section:secOf(a.r).name,row:a.r,...(a.one?{names:Object.values(a.one.bids).map(b=>b.name)}:{})}):null}
async function load(){const row=curRow();if(!row){S.data=null;paintRight();return}
  const it=itemFor(),how={any:S.any,size:S.size},seq=++S.seq;
  const done=()=>{if(view()==='time')paintRight()};
  if(!it||!api.read){S.data={suppliers:[]};S.err='';done();return}
  const m=doc().meta||{},q=api.url(it,how)||[it.key,row.id,S.any,m.origin,m.destination,Object.values(row.bids||{}).map(b=>b&&b.rate)].join('|');
  const A=about();if(A.one&&!A.uom){S.data={suppliers:[],note:'Only the amount of this fee was kept, and its quotation is no longer in Quote Data: it is not known what one of it costs, so there is nothing to compare it with.'};S.err='';done();return}   // 1D45
  if(!S.any&&(!String(m.origin||'').trim()||!String(m.destination||'').trim())){S.data={suppliers:[]};S.err='route';done();return}
  if(S.cache.has(q)){S.data=S.cache.get(q);S.err='';done();return}
  S.data=null;S.err='';done();
  try{const j=await api.read(it,how);S.cache.set(q,j);if(seq!==S.seq)return;S.data=j;S.err=''}
  catch(e){if(seq!==S.seq)return;S.data={suppliers:[]};S.err=e.message||'The earlier prices could not be read'}
  done()}

/* which prices: the suppliers' quotes, the checked invoices, or both (the line runs through the quotes, an invoice is a ●) */
const showQ=()=>S.kind!=='inv',showI=()=>S.kind!=='quote';
const keepKind=p=>p.inv?showI():showQ();
/** the unit the suppliers quote this fee in (TRIP, CBM …) — the chart over time is for one of it */
function unitOf(row){const u=Object.values(row?.bids||{}).filter(b=>b&&!b.notApplicable&&String(b.rate??'').trim()).map(b=>String(b.uom||'').trim().toUpperCase()).filter(Boolean);
  return u.sort((a,b)=>u.filter(x=>x===b).length-u.filter(x=>x===a).length)[0]||''}
const short=v=>Math.abs(v)>=1000?Math.round(v).toLocaleString('en-MY'):MONEY(v);
const normFee=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,'');
/** how much a is above / below b (▲ +7.7 %), or "≈ same" */
const chg=(a,b,word)=>{if(!(a>0)||!(b>0))return '';const p=(a-b)/b*100;
  return Math.abs(p)<0.5?`<span class="same">≈ ${word||'same'}</span>`:`<span class="${p>0?'up':'down'}">${p>0?'▲ +':'▼ −'}${Math.abs(p).toFixed(1)}%</span>`};
/** one point's key — the same in the chart and in the table under it (a click on "last quote" finds its point) */
const hitKey=(k,p)=>[k,p.date||'',Number(p.v).toFixed(2),p.inv?'i':'q',p.ref||'',p.km!=null?Number(p.km).toFixed(1):''].join('|');

/* the series: one per supplier of this job (its colour), the others together */
function series(){const list=sups();const out=list.map(s=>({key:s.id,name:s.name,color:s.color,pts:[],now:null,mine:true}));
  const other={key:'~other',name:'Other suppliers',color:OTHER[dark()?'dark':'light'],pts:[],now:null,mine:false};
  for(const h of (S.data&&S.data.suppliers)||[]){const t=out.find(x=>sameSup(x.name,h.supplier));
    for(const p of h.points||[]){if(!(p.rate>0))continue;
      (t||other).pts.push({date:p.date||'',v:p.rate,inv:String(p.basis||'').toUpperCase()==='ACTUAL',ref:jref(p.ref),project:p.project||'',route:p.route||'',
        uom:String(p.uom||'').toUpperCase(),sup:h.supplier,id:p.id||'',source:p.source||'',qty:Number(p.qty)||null,net:Number(p.net)||null,label:p.label||'',fee:p.fee||'',eq:p.equipment||'',usedIn:p.usedIn||[]})}}
  const a=about();
  // 1C71: today's quote for ONE unit too — "Compare at" (× 3) is the table's, a line never adds up several trips
  if(a)list.forEach((s,i)=>{const c=nowOf(a,s);if(c){out[i].now=c.unit;out[i].nowUom=c.uom}});
  for(const x of [...out,other])x.pts.sort((a,b)=>String(a.date).localeCompare(String(b.date)));
  return {mine:out,other}}

const periodCut=()=>S.period==='all'?null:(()=>{const t=asOf();const [y,m,d]=t.split('-').map(Number);const dt=new Date(Date.UTC(y,m-1-(+S.period),d));return dt.toISOString().slice(0,10)})();
/* 1D45: before = the prices known when the job was made: its median, lowest and last quote are of these. The later ones are drawn too, after the line of the job */
/* 1D45: the suppliers that are not in the job: drawn when asked for, or when those of the job have no earlier price: then theirs is all there is to compare with */
const othersOn=(mine,other)=>S.others==null?other.pts.length>0&&!mine.some(s=>s.pts.some(keepKind)):S.others;
function visible(mine,other){const cut=periodCut(),end=asOf();
  const keep=p=>keepKind(p)&&(!cut||(p.date&&p.date>=cut));
  const list=[...mine.filter(s=>!S.hide.has(s.key)),...(othersOn(mine,other)?[other]:[])];
  return {cut,keep,list:list.map(s=>{const pts=s.pts.filter(keep);return {...s,pts,before:pts.filter(p=>!(p.date>end))}})}}
/** "RM / TRIP"; a kind of fee is added up for the cargo of the job */
const perWord=u=>{const a=about();return a&&a.kind&&!a.one?'RM, this cargo':'RM / '+(u||'unit')};
/** is a price in the unit of the job: the server has seen to it when it says which (a lorry per LOT is a lorry per TRIP) */
const inUnit=(p,u)=>!!(S.data&&S.data.unit)||!u||!p.uom||p.uom===u;

const periodSeg=()=>`<span class="ja-seg" role="group" aria-label="Period">${[['3','3M','The last 3 months'],['6','6M','The last 6 months'],['12','12M','The last 12 months'],['24','24M','The last 24 months'],['all','All','Every date']].map(([k,l,t])=>`<button type="button" data-ja-period="${k}" aria-pressed="${S.period===k}" title="${t}" aria-label="${t}">${l}</button>`).join('')}</span>`;   // 1C71: short, so one row holds the filters
const kindSeg=()=>`<span class="ja-seg ja-kind" role="group" aria-label="Which prices">${[['quote','Quotes','The suppliers’ quotes only'],['inv','Invoices','Invoices only: what was billed'],['both','Both','The quotes (the line) and the invoices (●)']].map(([k,l,t])=>`<button type="button" data-ja-kind="${k}" aria-pressed="${S.kind===k}" title="${t}">${l}</button>`).join('')}</span>`;
const nowChip=()=>`<button type="button" class="ja-nowchip" data-ja-now aria-pressed="${S.show.now}" title="This job’s quotes (◆)">◆ This job</button>`;   // with the supplier chips: what is drawn
/** 1C77 · the key under the chart: the suppliers (click to hide / show a line) and then what the marks mean */
const keyRow=(chips,legend)=>`<div class="ja-keyrow">${chips}${legend?`<span class="ja-keysep" aria-hidden="true"></span>${legend}`:''}</div>`;
function legendHtml(list,km,noNow){   // noNow: the "◆ This job" chip is beside it already (1C77)
  const keys=list.map(s=>`<span data-k="${esc(s.key||'')}"><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join('');
  const lineQ=!km&&S.kind!=='inv',lineI=!km&&S.kind==='inv';
  const glyph=(cls,line)=>`<svg width="${line?22:12}" height="12" aria-hidden="true">${line?'<path class="ln" d="M1 6 H21"/>':''}<circle class="${cls}" cx="${line?11:6}" cy="6" r="${cls==='inv'?4.5:4}"/></svg>`;
  const marks=(showQ()?`<span>${glyph('q',lineQ)}Quote</span>`:'')+(showI()?`<span>${glyph('inv',lineI)}Invoice</span>`:'')
    +(S.show.now&&!noNow?'<span><svg width="12" height="12" aria-hidden="true"><path class="now" d="M6 .5 11.5 6 6 11.5 .5 6Z"/></svg>This job</span>':'')
    +(!km?'<span><svg width="20" height="12" aria-hidden="true"><path class="ja-medk" d="M1 6 H19"/></svg>Median before</span>':'')
    +(km?'<span><svg width="20" height="12" aria-hidden="true"><path class="ja-fit" d="M1 6 H19"/></svg>Typical for the distance</span>':'');
  return `<div class="ja-legend">${keys}${marks}</div>`}   // "click for the details" is said by the card under the pointer
function toolsHtml(v,kmOk){
  return `<span class="ja-tools"><span class="ja-seg ja-view" role="group" aria-label="Show the fee">
    <button type="button" data-ja-view="time" aria-pressed="${v==='time'}" title="This fee's earlier quotes and invoices, month by month — for one unit">Over time</button><button type="button" data-ja-view="km" aria-pressed="${v==='km'}" ${kmOk?'':'disabled'} title="${kmOk?'Each supplier’s rate per km against the usual rate for a trip of this distance':'Per km is for lorry and transport fees'}">Per km</button><button type="button" data-ja-view="dist" aria-pressed="${v==='dist'}" ${kmOk?'':'disabled'} title="${kmOk?'Every earlier trip of this fee by the km driven, on every route':'By distance is for lorry and transport fees'}">By distance</button></span>
    <button type="button" class="ja-tool" data-ja="table" aria-pressed="${S.table}">${S.table?'Graph':'Table view'}</button></span>`}

function paintRight(){const host=document.querySelector('#jaPage .ja-right');if(!host)return;const det=document.querySelector('#jaPage .ja-detail');selMode(!!S.sel);
  const row=curRow();
  if(!row){host.innerHTML='<p class="ja-empty">Add fees to the worksheet to analyse them.</p>';if(det)det.innerHTML='';return}
  const kmOk=kmFits(S.row),v=view(),A=about(),D=S.data||{};
  const it=itemFor()||{},uom=A.uom,whole=A.kind&&!A.one,eq=[D.size||it.equipment||(A.one?'':[row.container,row.tonnage,row.lengthFt].filter(Boolean).join(' '))].filter(x=>x&&!A.name.toUpperCase().includes(String(x).toUpperCase())).join('');
  const sub=v==='km'?'a fair price for this trip?':v==='dist'?'RM per trip · by the km driven, every route':whole?`RM for this job’s cargo${D.what?' ('+esc(D.what)+')':''} · over time`:`RM per ${uom?esc(uom):'unit'} · over time`;
  // a row that is a kind of fee: the sum of it, or one of the fees in it
  const parts=A.fees.length>1?`<select class="ja-part" data-ja-part aria-label="Which fee of ${esc(feeName(row))}"><option value="">All of it, added up</option>${A.fees.slice(0,30).map(f=>`<option value="${esc(f.key)}"${S.part===f.key?' selected':''}>${esc(f.name.length>44?f.name.slice(0,43)+'…':f.name)}</option>`).join('')}</select>`:'';
  host.classList.toggle('km',v!=='time');
  const [top,bottom]=v!=='time'?kmBody(row,v):timeBody();
  host.innerHTML=`<div class="ja-card-head"><h3>${esc(A.name)}${eq?` <small>${esc(eq)}</small>`:''} <small>· ${sub}</small></h3>${parts}${toolsHtml(v,kmOk)}</div>`+top;
  if(det)det.innerHTML=`<div class="ja-card-head"><h3 title="Click a point on the chart or a price in the table to see where ${v==='time'?'it':'that trip'} came from and how it compares">Details <small>· <b>click a point or a price</b> to see where it came from and how it compares</small></h3></div>
    <div class="ja-dslot">${DHINT}</div>${bottom}`;
  drawPlots()}
const DHINT='';   // 1C76: the hint is the Details' heading (the room is the chart's)
// a job is J-12 on screen (stored Q-12 — 1C75); invoice numbers stay as they are
// 1C85: Q-261201 is J2612-01 (a job of the month; Q-26121701, numbered by the day, J261217-01), Q-12 is J-12
const jnum=(d=>{const ok=(y,mo,seq)=>+y>=20&&+mo>=1&&+mo<=12&&+seq>=1&&(seq.length===2||+seq>=100);
  let m=/^(\d{2})(\d{2})(\d{2,3})$/.exec(d);if(m&&ok(m[1],m[2],m[3]))return 'J'+m[1]+m[2]+'-'+m[3];
  m=/^(\d{2})(\d{2})(\d{2})(\d{2,3})$/.exec(d);if(m&&ok(m[1],m[2],m[4])&&+m[3]>=1&&+m[3]<=31)return 'J'+m[1]+m[2]+m[3]+'-'+m[4];return 'J-'+d});
const jref=r=>String(r||'').trim().replace(/^Q-(\d+)$/i,(_,d)=>jnum(d));
function timeBody(){
  const {mine,other}=series();const any=[...mine,other].some(x=>x.pts.length);const {keep}=visible(mine,other);
  // 1C77: one row of controls over the chart — the period, the route, which prices; the suppliers (they switch their line
  // on and off) sit with the marks in the key under the chart, so the chart has every row it can get
  const filters=`<div class="ja-filters">${periodSeg()}
    <span class="ja-seg" role="group" aria-label="Route">${[['same','Same route','This job’s route only'],['any','Any route','Every route']].map(([k,l,t])=>`<button type="button" data-ja-route="${k}" aria-pressed="${(k==='any')===S.any}" title="${t}">${l}</button>`).join('')}</span>${kindSeg()}</div>`;
  const chips=`<span class="ja-sups" role="group" aria-label="Suppliers — click to hide or show a line">${mine.map(s=>`<button type="button" data-ja-sup="${esc(s.key)}" data-k="${esc(s.key)}" aria-pressed="${!S.hide.has(s.key)}" title="${S.hide.has(s.key)?'Show':'Hide'} ${esc(s.name)}"><i style="background:${s.color}"></i>${esc(s.name)}<small>${s.pts.filter(keep).length}</small></button>`).join('')}${other.pts.length?`<button type="button" data-ja-sup="~other" data-k="~other" aria-pressed="${othersOn(mine,other)}" title="${othersOn(mine,other)?'Hide':'Show'} the other suppliers' prices"><i style="background:${other.color}"></i>Other suppliers<small>${other.pts.filter(keep).length}</small></button>`:''}${nowChip()}</span>`;
  let chart;
  if(S.data===null)chart='<div class="ja-plot ja-wait">Looking for earlier quotes and invoices…</div>';
  else if(S.err==='route')chart='<div class="ja-plot ja-wait">Fill in Origin and Destination to see this route’s earlier prices — or choose <b>Any route</b>.</div>';
  else if(S.err)chart=`<div class="ja-plot ja-wait bad">${esc(S.err)}</div>`;
  else if(S.table)chart=tableView(mine,other);
  else chart='<div class="ja-plot" data-plot="time"></div>';
  const vis=visible(mine,other).list,D=S.data||{},sz=Object.entries(D.sizes||{}).sort((a,b)=>b[1]-a[1]);
  // the job does not say which container or lorry it is for: one size at a time, never two in one line
  const sizes=sz.length>1?`<span class="ja-seg ja-size" role="group" aria-label="Which size">${sz.slice(0,5).map(([k,n])=>`<button type="button" data-ja-size="${esc(k)}" aria-pressed="${D.size===k}" title="${n} price${n===1?'':'s'} for ${esc(k)}">${esc(k)} <i>${n}</i></button>`).join('')}</span>`:'';
  return [`${sizes?filters.replace(/<\/div>$/,sizes+'</div>'):filters}${chart}${keyRow(chips,S.data&&!S.err&&!S.table&&vis.length?legendHtml([],false,true):'')}
   ${S.data&&!S.err&&!any?`<p class="ja-note">${D.note&&(D.kind?!D.facts:!D.left)?esc(D.note):`No earlier quote or invoice of this fee${S.any?'':' on this route'} yet.${S.any?'':D.left&&D.left.route?` There ${D.left.route===1?'is 1 price':`are ${D.left.route} prices`} on other routes: <button type="button" class="ja-link" data-ja-route="any">show them</button>.`:' Try <button type="button" class="ja-link" data-ja-route="any">Any route</button>.'}`}</p>`:''}${leftHtml()}`,
   S.leftOpen?leftList():statsHtml(mine,other)]}
/* 1D45 · only what is that price is drawn: how many others there are and why they are not — and, clicked, which ones */
const LEFT={route:'on another route',way:'the other way round',size:'of another size, or none written',unit:'in another unit',fee:'a similar fee, not the same',open:'not approved yet',trip:'in the register without one lorry named',date:'without a date',fx:'without the exchange rate'};
function leftHtml(){if(!S.data||S.err||S.data.note&&!S.data.left)return '';const L=S.data.left||{},K=Object.keys(LEFT).filter(k=>L[k]);
  const list=(S.data.leftRows||[]).length,text=K.map(k=>`${L[k]} ${LEFT[k]}`).join(', ');
  return `<p class="ja-left-out"><span>${S.any?'Every route':'Same route, same way round'}${S.data.kind?', same load':', same size, same unit'}.</span>${text?(list?` <button type="button" class="ja-link" data-ja="left" aria-expanded="${S.leftOpen}">Not shown: ${esc(text)}</button>`:` <span>Not shown: ${esc(text)}.</span>`):''}</p>`}
function leftList(){const rows=S.data.leftRows||[];
  return `<div class="ja-leftlist"><div class="ja-leftlist-h"><b>Not shown on the chart</b><button type="button" class="ja-link" data-ja="left">Close</button></div><table><thead><tr><th>Why</th><th>Date</th><th>Supplier</th><th>Written as</th><th>Route</th><th>Price</th></tr></thead><tbody>${rows.slice(0,60).map(r=>`<tr><td>${esc(LEFT[r.why]||'')}</td><td>${fmtDate(r.date)}<small>${esc(jref(r.ref))}</small></td><td>${esc(r.supplier||'')}</td><td>${esc(r.fee||'')}</td><td>${esc(r.route||'')}</td><td>RM ${MONEY(r.rate)}<small>${r.uom?'per '+esc(String(r.uom).toLowerCase()):'no unit'}</small></td></tr>`).join('')}</tbody></table>${S.data.left&&S.data.left.route&&!S.any?`<p class="ja-note">${S.data.left.route} on another route: choose Any route to see them.</p>`:''}</div>`}

/* 1C79: the three figures above the Over time chart (lowest for this job, median before, latest) are gone — asked
   for; the chart has their room. The legend under the chart still names each supplier with its price. */
const key=c=>`<i class="ja-key" style="background:${c}"></i>`;
const offCls=p=>p==null||Math.abs(p)<0.5?'same':p>0?'up':'down';
/** figure tiles: [{k: what, v: the figure, u: its unit, sub: one line under it, svg}] */
const kpis=list=>`<div class="ja-kpis">${list.map(t=>`<div class="ja-kpi"><span>${t.k}</span><b>${t.v}${t.u?`<i> ${t.u}</i>`:''}${t.svg||''}</b><small>${t.sub||''}</small></div>`).join('')}</div>`;

/* the chart over time — x the date, y the price for ONE unit; a line per supplier through its quotes (through its
   invoices when only invoices are shown), ● a checked invoice, ◆ this job's quote at today */
function plotTime(W,H){const {mine,other}=series();const {cut,list}=visible(mine,other);const today=asOf(),old=today!==api.today();const A=about(),unit=A.uom;
  const ends=S.show.now?list.filter(s=>s.now!=null):[];
  const endTxt=s=>s.name.length>18?s.name.slice(0,17)+'…':s.name;
  const longest=Math.max(0,...ends.map(s=>endTxt(s).length+short(s.now).length+1));
  const pl=60,pr=ends.length?Math.min(200,Math.max(84,longest*6.5+26)):22,pt=28,pb=28;const iw=Math.max(60,W-pl-pr),ih=Math.max(40,H-pt-pb);
  const allPts=list.flatMap(s=>s.pts.filter(p=>p.date));const nowVals=ends.map(s=>s.now);
  const vals=[...allPts.map(p=>p.v),...nowVals];
  if(!vals.length)return {html:`<div class="ja-wait">Nothing to draw for these filters${nowVals.length||!S.show.now?'':' — no supplier priced this fee yet'}.</div>`,hits:[]};
  // 1C78: the time axis starts where the prices start (a little before), not at the start of the period — three months
  // of prices in a 12-month window filled only the right quarter of the chart; the period still decides what is shown
  const first=allPts.length?Math.min(...allPts.map(p=>dayNo(p.date))):dayNo(today)-30;
  let x0=Math.max(cut?dayNo(cut):-Infinity,first-Math.max(10,(dayNo(today)-first)*.06));if(dayNo(today)-x0<60)x0=dayNo(today)-60;
  const newest=Math.max(dayNo(today),...allPts.map(p=>dayNo(p.date))),x1=newest+Math.max(6,(newest-x0)*.03),after=newest>dayNo(today);   // 1D45: an older job: what was quoted since stands after its line
  if(!isFinite(x0))x0=dayNo(today)-365;
  let lo=Math.min(...vals),hi=Math.max(...vals);if(hi-lo<1e-6){lo=lo*.9;hi=hi*1.1||1}const pad=(hi-lo)*.16;lo=Math.max(0,lo-pad);hi=hi+pad;
  const step=niceStep(hi-lo,ih<150?3:ih>=250?5:4);
  const t0=Math.floor(lo/step)*step,t1=Math.ceil(hi/step)*step,ticks=[];for(let v=t0;v<=t1+step*.01;v+=step)ticks.push(Math.round(v*100)/100);lo=ticks[0];hi=ticks[ticks.length-1];   // 1C70: the top tick is above the highest point (it was cut off)
  const X=d=>pl+(d-x0)/(x1-x0)*iw,Y=v=>pt+ih-(v-lo)/(hi-lo||1)*ih;
  const mt=[];{const a=new Date((x0)*864e5),b=new Date(x1*864e5);let y=a.getUTCFullYear(),m=a.getUTCMonth()+1;const months=(b.getUTCFullYear()-y)*12+(b.getUTCMonth()+1-m);const every=Math.max(months>18?3:months>9?2:1,Math.ceil(months/Math.max(2,iw/54)));
    for(let k=0;k<=months+1;k++){const d=Date.UTC(y,m-1+k,1)/864e5;if(d<x0||d>x1)continue;const dt=new Date(d*864e5);if((dt.getUTCMonth())%every)continue;mt.push({d,l:MN[dt.getUTCMonth()]+(dt.getUTCMonth()===0||!mt.length?' '+String(dt.getUTCFullYear()).slice(2):'')})}}
  let g=`<g class="ja-grid">${ticks.map(v=>`<line x1="${pl}" x2="${pl+iw}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/>`).join('')}</g>`;
  const big=hi>=10000;   // one style per axis: compact (5K, 10K) once it reaches 10,000
  g+=`<text class="ja-unit" x="2" y="${pt-14}">${esc(perWord(unit))}</text>`;
  g+=ticks.map(v=>`<text class="ja-ax" x="${pl-8}" y="${(Y(v)+4).toFixed(1)}" text-anchor="end">${axisNum(v,big)}</text>`).join('');
  g+=mt.map(t=>`<text class="ja-ax" x="${X(t.d).toFixed(1)}" y="${H-7}" text-anchor="middle">${t.l}</text>`).join('');
  g+=`<line class="ja-base" x1="${pl}" x2="${pl+iw}" y1="${pt+ih}" y2="${pt+ih}"/>`;
  const tx=X(dayNo(today)),left=tx-pl<130&&tx+130<pl+iw;g+=`<line class="ja-today" x1="${tx.toFixed(1)}" x2="${tx.toFixed(1)}" y1="${pt}" y2="${pt+ih}"/><text class="ja-ax ja-today-l" x="${(left?tx+5:tx-5).toFixed(1)}" y="${pt-5}" text-anchor="${left?'start':'end'}">${old?'This job, '+fmtDate(today):'Today'}</text>`;
  // 1C76 · the look: a band a month (every other one shaded), the median of the earlier prices as a dashed line
  for(let i=0;i<mt.length;i++)if(i%2===0){const xa=Math.max(pl,X(mt[i].d)),xb=Math.min(pl+iw,i+1<mt.length?X(mt[i+1].d):pl+iw);if(xb>xa)g=`<rect class="ja-mband" x="${xa.toFixed(1)}" y="${pt}" width="${(xb-xa).toFixed(1)}" height="${ih}"/>`+g}
  const sameU=p=>inUnit(p,unit);const medVals=list.flatMap(s=>s.before.filter(p=>p.date)).filter(sameU).map(p=>p.v);const med=medVals.length>=2?median(medVals):null;
  if(med!=null){const ym=Y(med);g+=`<line class="ja-med" x1="${pl}" x2="${(tx).toFixed(1)}" y1="${ym.toFixed(1)}" y2="${ym.toFixed(1)}"/>`}
  // 1C76 · two suppliers at the same price on the same day were drawn one on top of the other (one colour showed):
  // points that meet are set a few px apart, each line beside the other
  const D=7,DN=9,lane=new Map(),seat=(x,y,i,dd)=>{const k=Math.round(x/3)+'|'+Math.round(y/3);if(!lane.has(k))lane.set(k,[]);const l=lane.get(k);if(!l.includes(i))l.push(i);return ()=>{const n=l.length,r=l.indexOf(i);return n>1?(r-(n-1)/2)*dd:0}};
  const plan=list.map((s,i)=>{const pts=s.pts.filter(p=>p.date).map(p=>({p,x:X(dayNo(p.date)),y:Y(p.v)}));for(const q of pts)q.off=seat(q.x,q.y,i,D);
    const nowY=S.show.now&&s.now!=null?Y(s.now):null;const nowOff=nowY!=null?seat(tx,nowY,i,DN):null;return {s,pts,nowY,nowOff}});
  const hits=[];let marks='',areas='',defs='';const lineInv=S.kind==='inv';
  plan.forEach(({s,pts,nowY,nowOff},si)=>{const k=esc(s.key);const at=q=>q.y+q.off();
    const onLine=pts.filter(q=>q.p.inv===lineInv);const xy=onLine.map(q=>[q.x,at(q)]);
    // 1D45: a line is one supplier's price as it changed: the prices of several others stand as points
    if(xy.length>1&&(s.key!=='~other'||new Set(onLine.map(q=>normSup(q.p.sup))).size<2)){defs+=`<linearGradient id="jaA${si}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${s.color}" stop-opacity=".24"/><stop offset=".85" stop-color="${s.color}" stop-opacity="0"/></linearGradient>`;
      areas+=`<path class="ja-area${list.length>1?' many':''}" data-k="${k}" fill="url(#jaA${si})" d="M${xy[0][0].toFixed(1)},${(pt+ih).toFixed(1)} L${xy.map(([x,y])=>x.toFixed(1)+','+y.toFixed(1)).join(' L')} L${xy[xy.length-1][0].toFixed(1)},${(pt+ih).toFixed(1)} Z"/>`;
      g+=`<path class="ja-line" data-k="${k}" style="stroke:${s.color}" d="M${xy.map(([x,y])=>x.toFixed(1)+','+y.toFixed(1)).join(' L')}"/>`}
    const ny=nowY!=null?nowY+nowOff():null;
    if(ny!=null){const was=l=>l.filter(q=>!(q.p.date>today)),last=(was(onLine).length?was(onLine):was(pts)).map(q=>[q.x,at(q)]).slice(-1)[0];
      if(last)g+=`<path class="ja-line dash" data-k="${k}" style="stroke:${s.color}" d="M${last[0].toFixed(1)},${last[1].toFixed(1)} L${tx.toFixed(1)},${ny.toFixed(1)}"/>`}
    pts.forEach((q,qi)=>{const p=q.p,x=q.x,y=at(q);const prev=qi?pts[qi-1].p:null;
      marks+=p.inv?`<circle class="ja-pt inv" data-k="${k}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5.2" style="fill:${s.color}"/>`:`<circle class="ja-pt q" data-k="${k}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.6" style="stroke:${s.color}"/>`;
      hits.push({key:hitKey(s.key,p),k:s.key,x,y,c:s.color,s:s.name,kind:p.inv?'Invoice':'Quote',inv:p.inv,date:p.date,v:p.v,ref:p.ref,project:p.project,route:p.route,sup:p.sup,
        id:p.id,source:p.source,qty:p.qty,net:p.net,label:p.label,fee:p.fee,eq:p.eq,usedIn:p.usedIn,uom:p.uom||unit,nowV:s.now,med,prevV:prev&&sameU(prev)&&sameU(p)?prev.v:null,prevDate:prev?prev.date:'',prevInv:prev?prev.inv:false,mine:s.mine})});
    if(ny!=null){const y=ny;marks+=`<path class="ja-pt now" data-k="${k}" d="M${tx.toFixed(1)},${(y-7).toFixed(1)} L${(tx+7).toFixed(1)},${y.toFixed(1)} L${tx.toFixed(1)},${(y+7).toFixed(1)} L${(tx-7).toFixed(1)},${y.toFixed(1)} Z" style="fill:${s.color}"/>`;
      const was=pts.filter(q=>!(q.p.date>today)).reverse(),lq=was.find(q=>!q.p.inv),li=was.find(q=>q.p.inv);
      hits.push({key:s.key+'|now',k:s.key,x:tx,y,c:s.color,s:s.name,kind:'This job',now:true,inv:false,date:today,v:s.now,ref:doc().quotationNumber||'',project:doc().meta?.project||'',
        route:[doc().meta?.origin,doc().meta?.destination].filter(Boolean).join(' → '),sup:s.name,uom:s.nowUom||unit,med:s.nowUom&&unit&&s.nowUom!==unit?null:med,
        lastQ:lq&&sameU(lq.p)?{v:lq.p.v,date:lq.p.date}:null,lastI:li&&sameU(li.p)?{v:li.p.v,date:li.p.date}:null,mine:true})}});
  if(defs)g=`<defs>${defs}</defs>`+g.replace('<g class="ja-grid">',areas+'<g class="ja-grid">');
  // the median's tag on the axis (as a price tag), its line across — the tick under it gives way
  if(med!=null){const ym=Y(med),txt=axisNum(med,big),tw=Math.max(34,txt.length*6.4+12);
    g=g.replace(/<text class="ja-ax" x="[\d.]+" y="([\d.]+)" text-anchor="end">[^<]*<\/text>/g,(m,y)=>Math.abs(+y-4-ym)<11?'':m);
    g+=`<g class="ja-medtag"><title>The median of the earlier prices shown: RM ${MONEY(med)}</title><rect x="${(pl-tw-3).toFixed(1)}" y="${(ym-8.5).toFixed(1)}" width="${tw.toFixed(1)}" height="17" rx="4"/><text x="${(pl-tw/2-3).toFixed(1)}" y="${(ym+3.8).toFixed(1)}" text-anchor="middle">${txt}</text></g>`}
  // today's quotes named at the end with their price, spread apart (14 px) rather than left out
  const E=ends.map(s=>({s,y:Y(s.now),at:Y(s.now)})).sort((a,b)=>a.y-b.y),ex=after?pl+iw:tx;
  for(let i=1;i<E.length;i++)if(E[i].y-E[i-1].y<14)E[i].y=E[i-1].y+14;
  if(E.length&&E[E.length-1].y>pt+ih+4){const d=E[E.length-1].y-(pt+ih+4);E.forEach(e=>e.y-=d)}
  if(after)for(const e of E)g+=`<path class="ja-lead" data-k="${esc(e.s.key)}" style="stroke:${e.s.color}" d="M${(tx+9).toFixed(1)},${e.at.toFixed(1)} L${ex.toFixed(1)},${e.at.toFixed(1)} L${(ex+8).toFixed(1)},${e.y.toFixed(1)}"/>`;
  for(const e of E)g+=`<text class="ja-end" data-k="${esc(e.s.key)}" x="${(ex+11).toFixed(1)}" y="${(e.y+4).toFixed(1)}">${esc(endTxt(e.s))} <tspan class="v">${short(e.s.now)}${e.s.nowUom&&unit&&e.s.nowUom!==unit?' / '+esc(e.s.nowUom):''}</tspan></text>`;
  return {html:svgWrap(W,H,pt,ih,g,marks,`Price of ${A.name} for one ${unit||'unit'} over time: ${list.map(s=>s.name).join(', ')}`),hits,tip:tipHtml}}

function statsHtml(mine,other){const {list}=visible(mine,other);if(!list.length)return '';const unit=(about()||{}).uom;
  const pick=(s,p)=>p?`<button type="button" class="ja-pick" data-ja-pick="time" data-key="${esc(hitKey(s.key,p))}" title="Show it on the chart"><b>${MONEY(p.v)}</b><small>${fmtDate(p.date)}</small></button>`:'—';
  const rows=list.map(s=>{const q=s.before.filter(p=>!p.inv),iv=s.before.filter(p=>p.inv);const lastQ=q[q.length-1],lastI=iv[iv.length-1];
    const all=s.before.map(p=>p.v);
    // 1C72: "vs last" against the last price in the same unit as today's (a quote per LCL is not set against trips)
    const other=s.nowUom&&unit&&s.nowUom!==unit,same=p=>inUnit(p,s.nowUom);
    const last=[...s.before].filter(same).sort((a,b)=>String(b.date).localeCompare(String(a.date)))[0];
    return `<tr data-k="${esc(s.key)}"><th scope="row"><i class="ja-key" style="background:${s.color}"></i>${esc(s.name)}</th><td>${s.now!=null?`<b>${MONEY(s.now)}</b>${other?`<small>per ${esc(s.nowUom)}</small>`:''}`:'—'}</td>
     <td>${pick(s,lastQ)}</td><td>${pick(s,lastI)}</td>
     <td>${all.length?MONEY(Math.min(...all)):'—'}</td><td>${all.length?MONEY(median(all)):'—'}</td>
     <td>${s.now!=null&&last?chg(s.now,last.v)||'—':'—'}</td></tr>`}).join('');
  return `<div class="ja-stats"><table><thead><tr><th scope="col">Supplier</th><th scope="col">This job · ${esc(perWord(unit))}</th><th scope="col">Last quote</th><th scope="col">Last invoice</th><th scope="col">Lowest</th><th scope="col">Median</th><th scope="col">vs last</th></tr></thead><tbody>${rows}</tbody></table></div>`}

function tableView(mine,other){const {list}=visible(mine,other);const rows=list.flatMap(s=>s.pts.map(p=>({s,p}))).sort((a,b)=>String(b.p.date).localeCompare(String(a.p.date)));
  if(!rows.length)return '<div class="ja-plot ja-wait">Nothing to list for these filters.</div>';
  return `<div class="ja-plot ja-tablev"><table><thead><tr><th>Date</th><th>Supplier</th><th>Kind</th><th>Ref</th><th>Written as</th><th>Route</th><th>${esc(perWord((about()||{}).uom))}</th></tr></thead><tbody>${rows.map(({s,p})=>`<tr><td>${fmtDate(p.date)}</td><td><i class="ja-key" style="background:${s.color}"></i>${esc(p.sup||s.name)}</td><td>${p.inv?'Invoice':'Quote'}</td><td>${esc(p.ref||'')}${p.project?' · '+esc(p.project):''}</td><td>${esc(p.fee||'')}</td><td>${esc(p.route||'')}</td><td>${MONEY(p.v)}</td></tr>`).join('')}</tbody></table></div>`}

/* ── right: the same fee by km — every route, one point per earlier trip ── */
function lorrySpec(row){const L=window.BMLorry,A=row&&row===curRow()?about():null;if(A&&A.one)row={name:A.one.name};let p=null;try{p=L?L.parse([row.tonnage,row.lengthFt,feeName(row)].filter(Boolean).join(' ')):null}catch(_){}
  const t=String(row.tonnage||'').trim()||(p&&p.tonnes?p.tonnes+'T':''),f=String(row.lengthFt||'').trim()||(p&&p.feet?p.feet+'FT':'');
  if(p&&p.feet>=40&&p.known)return {tonnage:'',lengthFt:f,known:true,label:p.label};   // 1D45: a 40 ft lorry is one class: "40 ft, below 22T", "20T 40ft", "40ft" (as over time compares them)
  return {tonnage:t,lengthFt:f,known:!!(t||f||String(row.container||'').trim()),label:p&&p.known?p.label:[t,f].filter(Boolean).join(' ')}}
function kmQuery(){const A=about();if(!A)return null;const m=doc().meta||{},row=A.r,uom=A.uom,sp=lorrySpec(row);
  return '/api/quotation-history?'+new URLSearchParams({fee:A.name,origin:String(m.origin||'').trim(),destination:String(m.destination||'').trim(),supplier:'',uom,
    tonnage:sp.tonnage,lengthFt:sp.lengthFt,container:A.one?'':row.container||'',docId:doc().id||'',reviews:'1',limit:'120'})}
async function loadKm(){if(!S.open||view()==='time')return;const q=kmQuery();const seq=++S.kmSeq;
  const done=()=>{if(view()!=='time')paintRight()};
  if(!q){S.kmData=null;S.kmErr='';done();return}
  if(S.kmCache.has(q)){S.kmData=S.kmCache.get(q);S.kmErr='';done();return}
  S.kmData=null;S.kmErr='';done();
  try{const ctl=new AbortController(),stop=setTimeout(()=>ctl.abort(),60000);
    const r=await fetch(q,{credentials:'same-origin',cache:'no-store',signal:ctl.signal});clearTimeout(stop);
    const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'The earlier trips could not be read');
    S.kmCache.set(q,j);if(seq!==S.kmSeq)return;S.kmData=j;S.kmErr=''}
  catch(e){if(seq!==S.kmSeq)return;S.kmData={};S.kmErr=e.name==='AbortError'?'The earlier trips did not answer within 60 s — try again later':(e.message||'The earlier trips could not be read')}
  done()}
/** the earlier trips of this fee that can be measured: the same fee (not a related one), the same lorry size, a km and a
 *  price — same route and other routes alike; y = what one trip cost (NET ÷ the trips billed) */
/** a lorry's size as people write it: 10T · 20ft (a container of the same length is not written twice) */
function sizeOf(x){const t=String(x.tonnage||'').trim(),f=String(x.lengthFt||'').trim(),c=String(x.container||'').trim();const out=[];
  if(t)out.push(/[a-z]$/i.test(t)?t.toUpperCase():t+'T');if(f)out.push(/ft$/i.test(f)?f.replace(/FT$/,'ft'):f+'ft');
  if(c&&!(/^\d+$/.test(c)&&f&&parseFloat(c)===parseFloat(f)))out.push(/^\d+$/.test(c)?c+"' container":c);
  return [...new Set(out)].join(' · ')}
function kmPoints(){const d=S.kmData||{};const all=[...(d.comparable||[]),...(d.review||[]),...(d.otherRoutes||[])];
  const row=curRow();const known=row?lorrySpec(row).known:true;
  // the same fee, the same lorry size (another size = "equipment"); with no size written on the fee, every size (said so)
  const ok=['unverified','unit',...(known?[]:['spec'])];
  // 1D45: a price per day, per hour or per tonne is no price of a trip; the km of the job when the route is the same one and its own is not known
  const perTrip=x=>{const u=String(x.uom||'').trim();return !u||TRIP_UOM.test(u)||/^(?:per\s*)?(?:cont|container|cntr|ctr)s?$/i.test(u)},M=(doc().meta||{}),own=Number((d.routeKm&&d.routeKm.own||{}).km)||Number((M.route||{}).km)||Number((d.routeKm||{}).km)||0;
  for(const x of all)if(x&&!(Number(x.km)>0)&&x.sameRoute&&!x.otherRoute&&!S.any&&own>0){x.km=own;x.kmLabel=x.kmLabel||'the km of this job, the same route'}
  const fine=x=>x&&!x.related&&perTrip(x)&&(x.comparable||x.otherRoute||ok.includes(x.miss||''))&&Number(x.km)>0&&Number(x.net)>0&&/^\d{4}-\d{2}-\d{2}/.test(x.date||'');
  const seen=new Set(),out=[];
  for(const x of all){if(!fine(x))continue;const k=[x.invoice,x.date,normSup(x.supplier),Number(x.net).toFixed(2),Number(x.km).toFixed(1)].join('|');if(seen.has(k))continue;seen.add(k);
    const trips=Number(x.trips)>0?Number(x.trips):1;
    out.push({km:Number(x.km),v:Number(x.net)/trips,trips,perKm:Number(x.net)/trips/Number(x.km),date:x.date,sup:x.supplier||'',inv:x.kind!=='quote',ref:x.invoice&&x.invoice!=='Not stated'?jref(x.invoice):'',
      route:[x.origin,x.destination].filter(Boolean).join(' → '),same:!x.otherRoute,label:x.kmLabel||'',checked:!!x.comparable,size:sizeOf(x),
      id:x.id||'',source:x.source||'',project:x.project||'',fee:x.fee||'',net:Number(x.net)||null,qty:Number(x.quantity)||null})}
  return out}
/** why this job's lorry has no km: by sea, the job's From and To are two ports — the lorry's own trip has to be in the fee's name */
const kmWhy=()=>/sea|air/.test(String(S.kmData&&S.kmData.routeKm&&S.kmData.routeKm.mode||''))?'the lorry’s trip is not known. Write it in the fee name, e.g. “Haulage Subang to Port Klang”':'this job’s km is not known. Pick Origin and Destination from the suggestions';
function kmModel(){const d=S.kmData;const row=curRow();if(!row||!d)return null;
  const list=sups();const known=d.routeKm||null;
  const A=about(),mine=list.map(s=>({s,m:api.measure?api.measure(S.row,s.id,known,A.one?{name:A.one.name,...(A.one.bids[s.id]||{})}:null):null})).filter(x=>x.m);
  const transport=d.scope==='TRANSPORT'||mine.some(x=>x.m.transport);
  const match=name=>list.find(s=>sameSup(s.name,name))||null;
  const cut=periodCut();
  const raw=kmPoints().map(p=>({...p,own:match(p.sup)}));
  const pts=raw.filter(p=>keepKind(p)&&(!cut||p.date>=cut)).filter(p=>p.own?!S.hide.has(p.own.id):S.kmOthers);
  const job=mine.find(x=>x.m.km>0)?.m||null;
  // 1C72: a quote per LCL / CBM / tonne is not the price of a trip — it is shown, never set against trips per km
  const now=mine.filter(x=>x.m.km>0&&x.m.net!=null&&x.m.net>0&&!S.hide.has(x.s.id)).map(x=>{const u=(nowOf(A,x.s)||{}).uom||'';
    return {s:x.s,km:x.m.km,trips:x.m.trips||1,v:x.m.net/(x.m.trips||1),perKm:x.m.net/(x.m.trips||1)/x.m.km,uom:u,notTrip:!!u&&!TRIP_UOM.test(u)}});
  // 1C72: the typical rate is the market's — every supplier's trips of these dates and kinds, whichever are hidden
  const base=raw.filter(p=>keepKind(p)&&(!cut||p.date>=cut));
  const fit=fitLine(base,job&&job.km);
  const counts=new Map();for(const p of raw){if(!keepKind(p)||(cut&&p.date<cut))continue;const k=p.own?p.own.id:'~other';counts.set(k,(counts.get(k)||0)+1)}
  return {pts,base,now,fit,transport,job,routes:new Set(base.map(p=>p.route)).size,all:raw.length,counts,spec:lorrySpec(row)}}
function kmBody(row,v){
  const M=S.kmData&&!S.kmErr?kmModel():null;const list=sups();const B=M&&M.transport?benchOf(M):null;
  const chips=`<span class="ja-sups" role="group" aria-label="Suppliers">${list.map(s=>`<button type="button" data-ja-sup="${esc(s.id)}" data-k="${esc(s.id)}" aria-pressed="${!S.hide.has(s.id)}"><i style="background:${s.color}"></i>${esc(s.name)}<small>${M?(M.counts.get(s.id)||0):''}</small></button>`).join('')}${M&&M.counts.get('~other')?`<button type="button" data-ja-sup="~kmother" data-k="~other" aria-pressed="${S.kmOthers}"><i style="background:${OTHER[dark()?'dark':'light']}"></i>Other suppliers<small>${M.counts.get('~other')}</small></button>`:''}${nowChip()}</span>`;
  // Per km compares this job's suppliers: "Other suppliers" (they are in the typical rate) and "This job" are By distance's
  const kmChips=`<span class="ja-sups" role="group" aria-label="Suppliers">${list.map(s=>`<button type="button" data-ja-sup="${esc(s.id)}" data-k="${esc(s.id)}" aria-pressed="${!S.hide.has(s.id)}"><i style="background:${s.color}"></i>${esc(s.name)}<small>${M?(M.counts.get(s.id)||0):''}</small></button>`).join('')}</span>`;
  const filters=`<div class="ja-filters">${periodSeg()}${kindSeg()}</div>`;
  let chart,below='';
  if(S.kmData===null)chart='<div class="ja-plot ja-wait">Measuring the earlier trips by km…</div>';
  else if(S.kmErr)chart=`<div class="ja-plot ja-wait bad">${esc(S.kmErr)}</div>`;
  else if(M&&!M.transport)chart=`<div class="ja-plot ja-wait">Per km is for lorry and transport fees. ${esc(about().name)} does not depend on the distance.</div>`;
  else if(S.table)chart=kmTableView(M,v==='km'?B:null);
  else if(v==='km'){const n=B?benchRows(M,B).length:0;chart=`<div class="ja-plot bench" data-plot="km" style="height:${Math.round(Math.max(1,n)*44+54)}px"></div>`;below=n?benchLegend():''}
  else{chart='<div class="ja-plot" data-plot="dist"></div>';
        // the chips above name the suppliers in their colours — the legend keeps to the marks (one line)
    if(M&&(M.pts.length||M.now.length))below=legendHtml([],!!M.fit,true)}   // "Other suppliers" is a chip beside it
  return [`${filters}${M&&M.transport&&!S.table?kmTiles(M,B):''}${chart}${M&&!M.transport?'':keyRow(v==='km'?kmChips:chips,below)}`,
    M&&M.transport?(v==='km'&&B?verdictTable(M,B):kmStatsHtml(M,v,B))+kmCaption(M,v,B):'']}

/* ── Per km (1C74): is each quote a fair price for this trip? Said in ringgit, not read off a chart of km:
   · three figures — the fair price for this trip (the typical rate per km of the trips of about this distance × this
     trip's km, with its usual range and where the market is going), the best quote with its verdict, and the rate per
     km by distance (short trips cost more per km — where this trip sits)
   · a row per supplier, the best first, on one ringgit scale for this trip: the usual range (the middle half of the
     market), the fair price (the dashed line), ◆ its quote, ○ its last quote and ● its last invoice of this distance (at
     this trip's km), and the verdict on the right — Good price (below the usual range), Fair (in it), High (above it)
   · the table: the verdict, what the supplier usually charges against the market (its trips of this distance), its
     last quote and last invoice. The trips compared: this route, and within ±30 % of this job's km (±50 % when that
     finds fewer than 3), every supplier. Every trip one by one: By distance or Table view. ── */
const quant=(a,p)=>{const s=[...a].sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*p,lo=Math.floor(i);return s[lo]+(s[Math.min(s.length-1,lo+1)]-s[lo])*(i-lo)};
function benchOf(M){const jk=M.job?M.job.km:0;const base=M.base;let band=null;
  if(jk>0)for(const f of [.3,.5]){const b=base.filter(p=>p.same||Math.abs(p.km-jk)<=jk*f);if(b.length>=3||(f===.5&&b.length)){band={pts:b,f};break}}
  if(!band)band={pts:base,f:0,all:true};
  const per=band.pts.map(p=>p.perKm),km=band.pts.map(p=>p.km);
  const typ=M.fit&&jk>0?M.fit.at(jk)/jk:median(per);
  const inBand=p=>!!band.all||p.same||Math.abs(p.km-jk)<=jk*band.f;
  return {...band,inBand,n:per.length,lo:km.length?Math.min(...km):null,hi:km.length?Math.max(...km):null,min:per.length?Math.min(...per):null,max:per.length?Math.max(...per):null,
    q1:quant(per,.25),q3:quant(per,.75),med:median(per),typ:typ>0?typ:null,jk}}
/** the rows: each supplier of this job shown with a price for this trip or an earlier trip of this distance — the best
 *  first (a price per LCL … last); usual: the median rate per km of its trips of this distance */
function benchRows(M,B){const rows=[];
  for(const s of sups()){if(S.hide.has(s.id))continue;const now=M.now.find(n=>n.s.id===s.id)||null;
    const mine=M.pts.filter(p=>p.own&&p.own.id===s.id&&B.inBand(p)).sort((a,b)=>String(a.date).localeCompare(String(b.date)));
    const lq=showQ()?mine.filter(p=>!p.inv).pop()||null:null,li=showI()?mine.filter(p=>p.inv).pop()||null:null;
    if(now||lq||li)rows.push({s,now:now&&!now.notTrip?now:null,other:now&&now.notTrip?now:null,lq,li,n:mine.length,usual:mine.length?median(mine.map(p=>p.perKm)):null})}
  return rows.sort((a,b)=>(a.now?a.now.perKm:1e12)-(b.now?b.now.perKm:1e12))}
const pctOff=(a,b)=>a>0&&b>0?(a-b)/b*100:null;
/** where the market is going: the trips of the recent half of the period against the earlier half (said on the fair
 *  price) */
function trendOf(B){const pts=B.pts.filter(p=>/^\d{4}-\d{2}/.test(p.date||''));if(pts.length<4)return null;
  const ds=pts.map(p=>dayNo(p.date)),t1=dayNo(api.today()),cut=periodCut(),t0=cut?dayNo(cut):Math.min(...ds);const mid=(t0+t1)/2;
  const early=pts.filter(p=>dayNo(p.date)<mid).map(p=>p.perKm),late=pts.filter(p=>dayNo(p.date)>=mid).map(p=>p.perKm);
  if(early.length<2||late.length<2)return null;const pct=pctOff(median(late),median(early));
  const by=new Map();for(const p of pts){const m=p.date.slice(0,7);if(!by.has(m))by.set(m,[]);by.get(m).push(p.perKm)}
  const months=[...by].sort((a,b)=>a[0].localeCompare(b[0])).map(([m,v])=>({m,v:median(v)}));
  const half=S.period==='all'?'the recent half against the earlier half':`the last ${Math.round((+S.period)/2)} months against the ${Math.round((+S.period)/2)} before`;
  return {pct,months,half,n:pts.length}}
/** the fair price of this trip and its usual range, in ringgit (the rate per km × this trip's km) — fewer than 3 trips:
 *  ±5 % of the fair price */
function fairOf(B){const jk=B&&B.jk;if(!(jk>0)||!B.typ)return null;const fair=B.typ*jk;
  const ranged=B.n>=3&&B.q3>B.q1;return {fair,lo:ranged?Math.min(B.q1*jk,fair):fair*.95,hi:ranged?Math.max(B.q3*jk,fair):fair*1.05,ranged,jk}}
/** the verdict on a price for this trip: Good price below the usual range, Fair in it, High above it */
function verdict(v,F){if(!F||!(v>0))return null;const d=v-F.fair,pct=d/F.fair*100;
  const k=v<F.lo-0.005?'good':v>F.hi+0.005?'high':'fair';return {k,word:{good:'Good price',fair:'Fair',high:'High'}[k],d,pct}}
const vCls=V=>V?{good:'down',fair:'same',high:'up'}[V.k]:'same';
const rmDiff=d=>`${d<0?'−':'+'}RM ${short(Math.abs(d))}`;
/** the trips of every distance in bands — the median rate per km of each (short trips cost more per km) */
const KM_BANDS=[[0,25,'< 25'],[25,50,'25–50'],[50,100,'50–100'],[100,200,'100–200'],[200,400,'200–400'],[400,1e9,'400+']];
function distBands(M){const out=[];for(const [a,b,l] of KM_BANDS){const ps=M.base.filter(p=>p.km>=a&&p.km<b);if(ps.length)out.push({a,b,l,n:ps.length,med:median(ps.map(p=>p.perKm))})}return out}
function bandsSvg(bands,jk){const W=Math.min(84,bands.length*14),H=24,hi=Math.max(...bands.map(b=>b.med))||1,w=(W-(bands.length-1)*3)/bands.length;
  return `<svg class="ja-mini" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${bands.map((b,i)=>{const h=Math.max(2,b.med/hi*(H-2));const on=jk>=b.a&&jk<b.b;
    return `<rect class="${on?'on':''}" x="${(i*(w+3)).toFixed(1)}" y="${(H-h).toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="2"><title>${b.l} km: RM ${MONEY(b.med)} / km · ${b.n} trip${b.n===1?'':'s'}</title></rect>`}).join('')}</svg>`}
/** three figures above Per km: the fair price for this trip, the best quote and its verdict, the rate per km by distance */
function kmTiles(M,B){const j=M.job;const F=fairOf(B);const T=B?trendOf(B):null;const rows=B?benchRows(M,B).filter(r=>r.now):[];const best=rows[0];
  const bands=distBands(M);const jb=j?bands.find(b=>j.km>=b.a&&j.km<b.b):null,far=bands[bands.length-1];
  return kpis([
    F?{k:'Fair price for this trip',v:`RM ${MONEY(F.fair)}`,u:'/ trip',sub:`${F.ranged?`usual ${short(F.lo)}–${short(F.hi)} · `:''}${B.n} trip${B.n===1?'':'s'} of ~${fmtKm(j.km)} km${T&&Math.abs(T.pct)>=0.5?` · market <em class="${offCls(T.pct)}" title="The rate per km of these trips, ${esc(T.half)}">${T.pct>0?'▲ +':'▼ −'}${Math.abs(T.pct).toFixed(1)}%</em>`:''}`}
     :{k:'Fair price for this trip',v:'—',sub:!j?`<em class="warn">${kmWhy()}</em>`:M.all?'no earlier trip for these filters':'no earlier trip of this fee with a km yet'},
    best?(V=>({k:'Best quote',v:`RM ${MONEY(best.now.v)}`,u:'/ trip',sub:`${key(best.s.color)}${esc(best.s.name)}${V?` — <em class="${vCls(V)}">${V.word}</em>, ${Math.abs(V.d)<0.5?'the fair price':`RM ${MONEY(Math.abs(V.d))} ${V.d<0?'under':'over'} the fair price`}`:''}`}))(verdict(best.now.v,F))
        :{k:'Best quote',v:'—',sub:!j?'shown when the km is known':'no trip price in this job'},
    bands.length>=2?{k:'RM / km by distance',v:jb?`RM ${MONEY(jb.med)}`:'—',u:jb?'/ km':'',svg:bandsSvg(bands,j?j.km:0),sub:`${jb?`trips of ${jb.l} km, like this one`:'this job’s km is not known'}${far&&far!==jb?` · <span class="nw">${far.l} km: RM ${MONEY(far.med)} / km</span>`:''}`}
      :{k:'RM / km by distance',v:'—',sub:'every trip is about this distance'}])}
function plotBench(W,H){const M=kmModel();if(!M)return {html:'',hits:[]};const B=benchOf(M);const rows=benchRows(M,B);const F=fairOf(B);
  if(!rows.length)return {html:'<div class="ja-wait">No supplier of this job has a trip price or an earlier trip of this distance.</div>',hits:[]};
  if(!M.job)return {html:`<div class="ja-wait">${kmWhy().replace(/^./,c=>c.toUpperCase())}.</div>`,hits:[]};
  if(!F)return {html:'<div class="ja-wait">No fair price yet — no earlier trip of this fee with a km for these filters.</div>',hits:[]};
  const jk=F.jk,narrow=W<470,L=narrow?104:172,R=narrow?70:112,pt=30,pb=22;const ih=Math.max(30,H-pt-pb),rh=ih/rows.length,iw=Math.max(80,W-L-R);
  const vals=[F.lo,F.hi,F.fair,...rows.flatMap(r=>[r.now&&r.now.v,r.lq&&r.lq.perKm*jk,r.li&&r.li.perKm*jk])].filter(v=>v>0);
  let lo=Math.min(...vals),hi=Math.max(...vals);const pad=Math.max((hi-lo)*.1,F.fair*.04);lo=Math.max(0,lo-pad);hi+=pad;
  const step=niceStep(hi-lo,narrow?3:Math.max(3,Math.min(6,Math.floor(iw/90))));lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
  const X=v=>L+(v-lo)/(hi-lo)*iw,Yr=i=>pt+rh*(i+.5),xf=X(F.fair);
  const fit=(t,max)=>t.length>max?t.slice(0,max-1)+'…':t,nameMax=Math.max(8,Math.floor((L-18)/7));
  let g=`<rect class="ja-band" x="${X(F.lo).toFixed(1)}" y="${pt-4}" width="${Math.max(2,X(F.hi)-X(F.lo)).toFixed(1)}" height="${ih+4}"><title>Usual range for this trip: RM ${MONEY(F.lo)} – ${MONEY(F.hi)}${F.ranged?` (the middle half of ${B.n} trips)`:' (± 5 % — too few trips for a range)'}</title></rect>`;
  g+='<g class="ja-grid">';for(let v=lo;v<=hi+step*.01;v+=step)g+=`<line x1="${X(v).toFixed(1)}" x2="${X(v).toFixed(1)}" y1="${pt}" y2="${pt+ih}"/>`;g+='</g>';
  for(let v=lo;v<=hi+step*.01;v+=step)g+=`<text class="ja-ax" x="${X(v).toFixed(1)}" y="${pt+ih+15}" text-anchor="middle">${short(v)}</text>`;
  g+=`<text class="ja-unit" x="8" y="${pt+ih+15}">RM / trip</text>`;
  g+=`<text class="ja-typ-l" x="${Math.min(L+iw-4,Math.max(L+4,xf)).toFixed(1)}" y="${pt-12}" text-anchor="${xf>L+iw-70?'end':xf<L+70?'start':'middle'}">Fair price ${short(F.fair)}</text>`;
  if(!narrow)g+=`<text class="ja-unit" x="${W-4}" y="${pt-12}" text-anchor="end">Verdict</text>`;
  const hits=[];let marks='';
  rows.forEach((r,i)=>{const y=Yr(i),k=r.s.id,c=r.s.color;if(i)g+=`<line class="ja-rowline" x1="0" x2="${W}" y1="${(pt+rh*i).toFixed(1)}" y2="${(pt+rh*i).toFixed(1)}"/>`;
    g+=`<g data-k="${esc(k)}"><circle cx="7" cy="${(y-5).toFixed(1)}" r="4.5" style="fill:${c}"/><text class="ja-bl" x="17" y="${(y-1).toFixed(1)}">${esc(fit(r.s.name,nameMax))}<title>${esc(r.s.name)}</title></text>`
      +`<text class="ja-bs" x="17" y="${(y+12).toFixed(1)}">${r.now?`RM ${short(r.now.v)} · ${MONEY(r.now.perKm)}/km`:r.other?`per ${esc(r.other.uom)}`:'no price in this job'}</text></g>`;
    // the supplier's last quote and last invoice of this distance, at this trip's km
    for(const p of [r.lq,r.li]){if(!p)continue;const x=X(p.perKm*jk);
      marks+=`<circle class="ja-mk ${p.inv?'inv':'q'}" data-k="${esc(k)}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" style="${p.inv?`fill:${c}`:`stroke:${c}`}"/>`;
      hits.push({key:hitKey(k,p),k,row:i,x,y,c,s:r.s.name,sup:p.sup,kind:p.inv?'Invoice':'Quote',inv:p.inv,ref:p.ref,date:p.date,route:p.route,km:p.km,v:p.v,trips:p.trips,perKm:p.perKm,
        kmLabel:p.label,same:p.same,eq:p.size,id:p.id,source:p.source,project:p.project,fee:p.fee,net:p.net,qty:p.qty,uom:'TRIP',nowPerKm:r.now?r.now.perKm:null,typ:B.typ})}
    if(r.now){const V=verdict(r.now.v,F),x=X(r.now.v);
      marks+=`<line class="ja-stem ${vCls(V)}" data-k="${esc(k)}" x1="${xf.toFixed(1)}" x2="${x.toFixed(1)}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}"/>`
        +`<path class="ja-pt now bnow" data-k="${esc(k)}" d="M${x.toFixed(1)},${(y-8).toFixed(1)} L${(x+8).toFixed(1)},${y.toFixed(1)} L${x.toFixed(1)},${(y+8).toFixed(1)} L${(x-8).toFixed(1)},${y.toFixed(1)} Z" style="fill:${c}"/>`;
      hits.push({key:k+'|now',k,row:i,x,y,c,s:r.s.name,sup:r.s.name,kind:'This job',now:true,ref:doc().quotationNumber||'',date:api.today(),route:[doc().meta?.origin,doc().meta?.destination].filter(Boolean).join(' → '),
        km:r.now.km,v:r.now.v,trips:r.now.trips,perKm:r.now.perKm,typ:B.typ,fair:F.fair,verdict:V,kmLabel:M.job?.label||'',same:true,project:doc().meta?.project||'',uom:'TRIP'});
      if(V){const cw=narrow?58:76;g+=`<g data-k="${esc(k)}"><rect class="ja-vchip ${V.k}" x="${(W-4-cw).toFixed(1)}" y="${(y-15).toFixed(1)}" width="${cw}" height="17" rx="8.5"/><text class="ja-vword ${V.k}" x="${(W-4-cw/2).toFixed(1)}" y="${(y-3).toFixed(1)}" text-anchor="middle">${narrow&&V.k==='good'?'Good':V.word}</text>`
        +`<text class="ja-bd ${vCls(V)}" x="${(W-4-cw/2).toFixed(1)}" y="${(y+13).toFixed(1)}" text-anchor="middle">${Math.abs(V.d)<0.5?'= fair':rmDiff(V.d)}</text></g>`}}
    else{const cw=narrow?58:76;g+=`<g data-k="${esc(k)}"><rect class="ja-vchip none" x="${(W-4-cw).toFixed(1)}" y="${(y-15).toFixed(1)}" width="${cw}" height="17" rx="8.5"/><text class="ja-vword none" x="${(W-4-cw/2).toFixed(1)}" y="${(y-3).toFixed(1)}" text-anchor="middle">${r.other?`per ${esc(String(r.other.uom).slice(0,6))}`:'No price'}</text>`
        +`<text class="ja-bd same" x="${(W-4-cw/2).toFixed(1)}" y="${(y+13).toFixed(1)}" text-anchor="middle">${r.other?'not a trip':'in this job'}</text></g>`;
      if(!r.lq&&!r.li)g+=`<text class="ja-bs" data-k="${esc(k)}" x="${(L+6).toFixed(1)}" y="${(y+4).toFixed(1)}">${r.other?(narrow?'Not a trip price':`Quoted per ${esc(r.other.uom)} — not a trip price`):(narrow?'No price here':'No price for this trip in this job')}</text>`}});
  marks=`<line class="ja-zero" x1="${xf.toFixed(1)}" x2="${xf.toFixed(1)}" y1="${pt-4}" y2="${pt+ih}"/>`+marks;
  return {html:svgWrap(W,H,pt,ih,g,marks,`Each supplier's quote for this ${fmtKm(jk)} km trip against its fair price of RM ${MONEY(F.fair)}, the best first`),hits,tip:tipHtml}}
function benchLegend(){return `<div class="ja-legend"><span><svg width="12" height="12" aria-hidden="true"><path class="now" d="M6 .5 11.5 6 6 11.5 .5 6Z"/></svg>This job’s quote</span>${showQ()?'<span><svg width="12" height="12" aria-hidden="true"><circle class="ja-lgq" cx="6" cy="6" r="4.2"/></svg>Last quote</span>':''}${showI()?'<span><svg width="12" height="12" aria-hidden="true"><circle class="ja-lgi" cx="6" cy="6" r="4.5"/></svg>Last invoice</span>':''}<span><svg width="20" height="12" aria-hidden="true"><rect x="1" y="1" width="18" height="10" rx="2" class="ja-band"/></svg>Usual range</span><span><svg width="12" height="14" aria-hidden="true"><path class="ja-fit" d="M6 0 V14" style="stroke-dasharray:3 2.5"/></svg>Fair price (at this trip’s km)</span></div>`}
/** Per km's table: the verdict of each quote, what the supplier usually charges against the market (its trips of this
 *  distance), its last quote and last invoice (a click shows it on the chart) */
function verdictTable(M,B){const F=fairOf(B);const rows=benchRows(M,B);if(!rows.length)return '';const jk=F?F.jk:0;
  const pick=(p,k)=>p?`<button type="button" class="ja-pick" data-ja-pick="km" data-key="${esc(hitKey(k,p))}" title="${fmtKm(p.km)} km · RM ${MONEY(p.perKm)} / km${p.route?' · '+esc(p.route):''} — show it on the chart"><b>${MONEY(p.v)}</b><small>${fmtDate(p.date)}</small></button>`:'<span class="ja-none">—</span>';
  const body=rows.map(r=>{const k=r.s.id;const V=r.now&&F?verdict(r.now.v,F):null;const u=r.usual&&B.typ?pctOff(r.usual,B.typ):null;const nowPct=r.now&&B.typ?pctOff(r.now.perKm,B.typ):null;
    return `<tr data-k="${esc(k)}"><th scope="row"><i class="ja-key" style="background:${r.s.color}"></i>${esc(r.s.name)}</th>
      <td>${r.now?`<b>${MONEY(r.now.v)}</b><small>RM ${MONEY(r.now.perKm)} / km</small>`:r.other?`<span class="ja-none">per ${esc(r.other.uom)}</span><small>not a trip price</small>`:'<span class="ja-none">—</span>'}</td>
      <td>${V?`<span class="ja-verdict ${V.k}">${V.word}</span><small>${Math.abs(V.d)<0.5?'the fair price':`${rmDiff(V.d)} · ${V.pct>0?'+':'−'}${Math.abs(V.pct).toFixed(1)}%`}</small>`:'<span class="ja-none">—</span>'}</td>
      <td title="${u!=null?`Its ${r.n} earlier trip${r.n===1?'':'s'} of this distance: a median RM ${MONEY(r.usual)} / km, against the market’s RM ${MONEY(B.typ)} / km${nowPct!=null?` — this quote RM ${MONEY(r.now.perKm)} / km`:''}`:''}">${u!=null?`<b class="${offCls(u)}">${Math.abs(u)<0.5?'≈ market':`${u>0?'+':'−'}${Math.abs(u).toFixed(1)}%`}</b><small>${r.n} trip${r.n===1?'':'s'}${nowPct!=null&&Math.abs(nowPct-u)>=1?` · now ${nowPct-u>0?'higher':'lower'}`:''}</small>`:'<span class="ja-none">—</span>'}</td>
      <td>${pick(r.lq,k)}</td><td>${pick(r.li,k)}</td></tr>`}).join('');
  return `<div class="ja-stats ja-vt"><table><thead><tr><th scope="col">Supplier</th><th scope="col">This job</th><th scope="col">Against fair price</th><th scope="col" title="What the supplier usually charges per km on trips of this distance, against the market — and whether this quote is higher or lower than it usually charges">Usually vs market</th><th scope="col">Last quote</th><th scope="col">Last invoice</th></tr></thead><tbody>${body}</tbody></table></div>`}
/** by km, each supplier of this job: its rate now, at its last quote and its last invoice — RM per km, with the km and the
 *  date under it (a click shows that trip) — and against the typical rate. Per km: the trips of about this distance. */
function kmStatsHtml(M,v,B){const j=M.job;const typKm=B&&B.typ?B.typ:null;const typ=typKm&&j?typKm*j.km:null;const plot=v==='km'?'km':'dist';
  const pool=v==='km'&&B?M.pts.filter(p=>B.inBand(p)):M.pts;
  const pick=(p,k)=>p?`<button type="button" class="ja-pick" data-ja-pick="${plot}" data-key="${esc(hitKey(k,p))}" title="RM ${MONEY(p.v)} a trip${p.route?' · '+esc(p.route):''} — show it on the chart"><b>${MONEY(p.perKm)}</b><small>${fmtDate(p.date)} · ${fmtKm(p.km)} km</small></button>`:'<span class="ja-none">—</span>';
  const rows=M.now.map(n=>{const mine=pool.filter(p=>p.own&&p.own.id===n.s.id).sort((a,b)=>String(a.date).localeCompare(String(b.date)));
    const lq=mine.filter(p=>!p.inv).pop(),li=mine.filter(p=>p.inv).pop();
    return `<tr data-k="${esc(n.s.id)}"><th scope="row"><i class="ja-key" style="background:${n.s.color}"></i>${esc(n.s.name)}<small>${mine.length} earlier trip${mine.length===1?'':'s'}</small></th>
      <td>${n.notTrip?`<span class="ja-none" title="Quoted per ${esc(n.uom)} — not the price of a trip, so not set against trips per km">per ${esc(n.uom)}</span><small>RM ${short(n.v)} — not a trip</small>`:`<b>${MONEY(n.perKm)}</b><small>RM ${short(n.v)} / trip${n.trips>1?` × ${fmtQty(n.trips)}`:''}</small>`}</td>
      <td>${showQ()?pick(lq,n.s.id):'<span class="ja-none">—</span>'}</td><td>${showI()?pick(li,n.s.id):'<span class="ja-none">—</span>'}</td>
      <td>${typKm&&!n.notTrip?chg(n.perKm,typKm,'typical')||'—':'—'}</td></tr>`}).join('');
  const typRow=typKm&&j&&v!=='km'?`<tr class="ja-typ"><th scope="row"><svg width="20" height="10" aria-hidden="true" class="ja-fitsvg"><path class="ja-fit" d="M1 5 H19"/></svg>Typical at ${fmtKm(j.km)} km<small>${M.fit?`${M.fit.n} trip${M.fit.n===1?'':'s'}${(M.fit.routes??M.routes)>1?` · ${M.fit.routes??M.routes} routes`:''}`:`${B.n} trips`}</small></th><td><b>${MONEY(typKm)}</b><small>RM ${short(typ)} / trip</small></td><td></td><td></td><td></td></tr>`:'';
  if(!rows&&!typRow)return '';
  return `<div class="ja-stats"><table><thead><tr><th scope="col">Supplier</th><th scope="col">This job · RM / km</th><th scope="col">Last quote · RM / km</th><th scope="col">Last invoice · RM / km</th><th scope="col">vs typical</th></tr></thead><tbody>${rows}${typRow}</tbody></table></div>`}
function kmCaption(M,v,B){const j=M.job;const bits=[];
  if(v==='dist')bits.push(j?`This job <b>${fmtKm(j.km)} km</b>${j.trips>1?` × ${fmtQty(j.trips)} trips`:''} — ${esc(j.label||'road distance')}`:`<span class="warn">${kmWhy()}</span>`);
  else if(j)bits.push(`This trip <b>${fmtKm(j.km)} km</b>${j.trips>1?` × ${fmtQty(j.trips)}`:''} — ${esc(j.label||'road distance')}`);
  bits.push(M.spec.known?`lorry <b>${esc(M.spec.label)}</b> — only this size compared`:'<span class="warn">no lorry size on this fee — every size is in; write it (e.g. 20ft, 10T) to compare the same lorry</span>');
  if(v==='km'&&B&&B.n)bits.push(B.all?`fair price from ${B.n} trips of every distance (none near this one)`:`fair price${B.n>=3?' and usual range (the middle half)':''} from ${B.n} trip${B.n===1?'':'s'} of ${fmtKm(B.lo)}${B.hi-B.lo>=1?'–'+fmtKm(B.hi):''} km by every supplier — this route, and within ±${Math.round(B.f*100)}% of the km`);
  if(M.fit&&!(v==='km'&&M.fit.kind==='near'))bits.push(`typical: ${fitWords(M.fit)}`);
  else if(!M.pts.length&&!(B&&B.n))bits.push(M.all?'no earlier trip for these filters':'no earlier trip of this fee with a km yet');
  return `<p class="ja-cap" title="${esc(bits.join(' · ').replace(/<[^>]+>/g,''))}">${bits.join(' · ')}</p>`}
function kmTableView(M,B){const rows=(M?(B?M.pts.filter(p=>B.inBand(p)):M.pts):[]).slice().sort((a,b)=>String(b.date).localeCompare(String(a.date)));
  if(!rows.length)return '<div class="ja-plot ja-wait">Nothing to list for these filters.</div>';
  return `<div class="ja-plot ja-tablev"><table><thead><tr><th>Date</th><th>Supplier</th><th>Kind</th><th>Ref</th><th>Route</th><th>km</th><th>RM / trip</th><th>RM / km</th></tr></thead><tbody>${rows.map(p=>`<tr><td>${fmtDate(p.date)}</td><td>${p.own?`<i class="ja-key" style="background:${p.own.color}"></i>`:''}${esc(p.sup||'—')}</td><td>${p.inv?'Invoice':'Quote'}</td><td>${esc(p.ref||'')}</td><td>${esc(p.route||'')}${p.same?'':' <small>(another route)</small>'}</td><td>${fmtKm(p.km)}</td><td>${MONEY(p.v)}</td><td>${MONEY(p.perKm)}</td></tr>`).join('')}</tbody></table></div>`}
function plotKm(W,H){const M=kmModel();if(!M)return {html:'',hits:[]};
  const pts=M.pts,now=S.show.now?M.now.filter(n=>!n.notTrip):[];
  if(!pts.length&&!now.length)return {html:`<div class="ja-wait">${M.all?'No earlier trip for these filters.':'No earlier trip of this fee with a km yet — the chart fills as trips are invoiced or quoted.'}</div>`,hits:[]};
  const pl=60,pr=20,pt=28,pb=34;const iw=Math.max(60,W-pl-pr),ih=Math.max(40,H-pt-pb);
  const xs=[...pts.map(p=>p.km),...now.map(n=>n.km)],ys=[...pts.map(p=>p.v),...now.map(n=>n.v)];
  let xhi=Math.max(...xs)*1.08||1;const xstep=niceStep(xhi,Math.max(2,Math.min(6,Math.floor(iw/90))));xhi=Math.ceil(xhi/xstep)*xstep;
  let yhi=Math.max(...ys)*1.1||1;const ystep=niceStep(yhi,ih<150?3:4);yhi=Math.ceil(yhi/ystep)*ystep;   // 1C70: the trips set the height, not the dashed line
  const X=v=>pl+v/xhi*iw,Y=v=>pt+ih-v/yhi*ih;
  const yt=[];for(let v=0;v<=yhi+ystep*.01;v+=ystep)yt.push(Math.round(v*100)/100);
  const xt=[];for(let v=0;v<=xhi+xstep*.01;v+=xstep)xt.push(Math.round(v*10)/10);
  const big=yhi>=10000;
  let g=`<g class="ja-grid">${yt.map(v=>`<line x1="${pl}" x2="${pl+iw}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/>`).join('')}</g>`;
  g+=`<text class="ja-unit" x="2" y="${pt-14}">RM / trip</text>`;
  g+=yt.map(v=>`<text class="ja-ax" x="${pl-8}" y="${(Y(v)+4).toFixed(1)}" text-anchor="end">${axisNum(v,big)}</text>`).join('');
  g+=xt.map((v,i)=>`<text class="ja-ax" x="${X(v).toFixed(1)}" y="${pt+ih+15}" text-anchor="${i===xt.length-1?'end':'middle'}">${fmtKm(v)}${i===xt.length-1?' km':''}</text>`).join('');
  g+=`<line class="ja-base" x1="${pl}" x2="${pl+iw}" y1="${pt+ih}" y2="${pt+ih}"/>`;
  if(M.fit){// over the distances there are trips for (a little either side), and only as high as the chart
    const lo0=M.fit.kind==='near'?Math.min(M.fit.lo,M.job?M.job.km:M.fit.lo):Math.min(...xs),hi0=M.fit.kind==='near'?Math.max(M.fit.hi,M.job?M.job.km:M.fit.hi):Math.max(...xs);
    let xa=Math.max(0,M.fit.kind==='near'?lo0-xhi*.04:lo0-(hi0-lo0)*.05-lo0*.1),xb=Math.min(xhi,M.fit.kind==='near'?hi0+xhi*.04:hi0+(hi0-lo0)*.05+hi0*.05);
    if(M.fit.at(xb)>yhi&&M.fit.b>0)xb=Math.max(xa,(yhi-(M.fit.kind==='line'?M.fit.a:0))/M.fit.b);
    if(xb>xa)g+=`<path class="ja-fit" d="M${X(xa).toFixed(1)},${Y(M.fit.at(xa)).toFixed(1)} L${X(xb).toFixed(1)},${Y(Math.min(yhi,M.fit.at(xb))).toFixed(1)}"/>`}
  if(M.job){const x=X(M.job.km);g+=`<line class="ja-today" x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${pt}" y2="${pt+ih}"/><text class="ja-ax ja-today-l" x="${Math.min(pl+iw-30,Math.max(pl+30,x)).toFixed(1)}" y="${pt+ih+29}" text-anchor="middle">This job · ${fmtKm(M.job.km)} km</text>`}
  const hits=[];const grey=OTHER[dark()?'dark':'light'];let marks='';const nowBy=new Map(M.now.filter(n=>!n.notTrip).map(n=>[n.s.id,n]));
  for(const p of [...pts].sort((a,b)=>(a.own?1:0)-(b.own?1:0))){const x=X(p.km),y=Y(p.v);const c=p.own?p.own.color:grey;const k=p.own?p.own.id:'~other';
    marks+=p.inv?`<circle class="ja-pt inv${p.own?'':' other'}" data-k="${esc(k)}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${p.own?5:4}" style="fill:${c}"/>`:`<circle class="ja-pt q${p.own?'':' other'}" data-k="${esc(k)}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${p.own?4.5:3.5}" style="stroke:${c}"/>`;
    hits.push({key:hitKey(k,p),k,x,y,c,s:p.own?p.own.name:p.sup||'Supplier not recorded',sup:p.sup,kind:p.inv?'Invoice':'Quote',inv:p.inv,ref:p.ref,date:p.date,route:p.route,km:p.km,v:p.v,trips:p.trips,perKm:p.perKm,
      kmLabel:p.label,same:p.same,eq:p.size,id:p.id,source:p.source,project:p.project,fee:p.fee,net:p.net,qty:p.qty,uom:'TRIP',nowPerKm:p.own?nowBy.get(p.own.id)?.perKm:null,typ:M.fit&&p.km>0?M.fit.at(p.km)/p.km:null})}
  const lab=[];
  for(const n of now){const x=X(n.km),y=Y(n.v);marks+=`<path class="ja-pt now" data-k="${esc(n.s.id)}" d="M${x.toFixed(1)},${(y-7).toFixed(1)} L${(x+7).toFixed(1)},${y.toFixed(1)} L${x.toFixed(1)},${(y+7).toFixed(1)} L${(x-7).toFixed(1)},${y.toFixed(1)} Z" style="fill:${n.s.color}"/>`;lab.push({n,x,y});
    hits.push({key:n.s.id+'|now',k:n.s.id,x,y,c:n.s.color,s:n.s.name,sup:n.s.name,kind:'This job',now:true,ref:doc().quotationNumber||'',date:api.today(),route:[doc().meta?.origin,doc().meta?.destination].filter(Boolean).join(' → '),
      km:n.km,v:n.v,trips:n.trips,perKm:n.perKm,kmLabel:M.job?.label||'',same:true,project:doc().meta?.project||'',uom:'TRIP'})}
  lab.sort((a,b)=>a.y-b.y);for(let i=1;i<lab.length;i++)if(lab[i].y-lab[i-1].y<14)lab[i].ly=(lab[i-1].ly??lab[i-1].y)+14;
  for(const e of lab){const left=e.x>pl+iw-150;const ly=e.ly??e.y;
    marks+=`<text class="ja-end" data-k="${esc(e.n.s.id)}" x="${(left?e.x-11:e.x+11).toFixed(1)}" y="${(ly+4).toFixed(1)}" text-anchor="${left?'end':'start'}">${esc(e.n.s.name.length>16?e.n.s.name.slice(0,15)+'…':e.n.s.name)} <tspan class="v">${short(e.n.perKm)}/km</tspan></text>`}
  return {html:svgWrap(W,H,pt,ih,g,marks,`Price by km: ${pts.length} earlier trips and this job`),hits,tip:tipHtml}}

/* ── the drawing kit both charts share: the frame, the hover card, the detail card, the keys ── */
function svgWrap(W,H,pt,ih,g,marks,label){
  return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" class="ja-svg" tabindex="0" role="group" aria-roledescription="chart" aria-label="${esc(label+' — the arrow keys go from point to point, Enter shows the details')}">${g}<line class="ja-cross" x1="0" x2="0" y1="${pt}" y2="${pt+ih}"/><circle class="ja-halo" r="11" cx="-99" cy="-99"/>${marks}<circle class="ja-selring" r="9.5" cx="-99" cy="-99"/></svg><div class="ja-tip" role="status" aria-live="polite"></div>`}
const kindCls=h=>h.now?'now':h.inv?'inv':'q';
function tipHtml(h){const km=h.km!=null;
  return `<b><i style="background:${h.c}"></i><span>${esc(h.s)}</span><em class="k ${kindCls(h)}">${esc(h.kind)}</em></b>
   <div class="d"><span>${fmtDate(h.date)}${h.ref?' · '+esc(h.ref):''}</span></div>
   ${km?`<div class="big"><span>RM ${MONEY(h.perKm)} / km</span><span>${fmtKm(h.km)} km</span></div><div><span>RM ${MONEY(h.v)} a trip</span>${h.same===false?'<span>another route</span>':''}</div>`
       :`<div class="big"><span>RM ${MONEY(h.v)}</span><span>${S.data&&S.data.kind?'for this cargo':'per '+esc(String(h.uom||'unit').toLowerCase())}</span></div>${h.fee?`<div class="t">${esc(h.fee.length>80?h.fee.slice(0,79)+'…':h.fee)}</div>`:''}${h.route?`<div class="t">${esc(h.route)}</div>`:''}`}
   <div class="hint">${h.now?'This job’s quote — click for the details':'Click for the details'}</div>`}
/** where a point can be opened: the job it was quoted in, the invoice's review, or the invoice in Journey (a new tab) */
function linksOf(h){const out=[];const id=String(h.id||'');
  // 1C77: the job opens at the fee the price came from (Q<job>:<fee row>:<supplier>), lit up in its worksheet
  let m=/^Q([a-f0-9-]{36}):([A-Za-z0-9_-]{1,64})?(?::([A-Za-z0-9_-]{1,64}))?/i.exec(id);
  // 1D00: one clear button, "See details", for every price that has a place to look at — a price of the job that is open
  // goes back to the worksheet, at that fee
  if(m&&m[1]!==doc().id)out.push({href:'index.html#open=quotation:'+m[1]+(m[2]?'&fee='+m[2]:'')+(m[2]&&m[3]?'&sup='+m[3]:''),title:`Open ${h.ref||'the job'} in a new tab, at this fee${h.s?' ('+h.s+')':''}`});
  else if(m&&m[2])out.push({fee:m[2],sup:m[3]||'',title:'Show this fee in the worksheet of this job'});
  else if(h.now&&S.row){const n=normSup(h.sup||h.s);const own=sups().find(x=>x.id===h.k)||sups().find(x=>normSup(x.name)===n);out.push({fee:S.row,sup:own?own.id:'',title:'Show this fee in the worksheet of this job'})}
  m=/^D([a-f0-9-]{36}):/i.exec(id);if(m)return [{href:'index.html#open=quote:'+m[1],title:'Open this quotation in Quote Data, in a new tab'}];
  m=/^R([a-f0-9-]{36}):/i.exec(id);if(m)out.push({href:'index.html#open=verification:'+m[1],title:'Open the invoice check in a new tab'});
  if(h.inv&&h.ref&&!m)out.push({href:'index.html?journeyInvoice='+encodeURIComponent(h.ref),title:'Show the invoice in Journey, in a new tab'});
  return out}
/* 1C76 · the details of the price you click, in the Details card under the chart (it covered the chart before):
   the price in large, how it compares (this job, the median, its own previous price — or, for this job's quote, its
   last quote and last invoice), where it came from, and where to open it */
function cmpCell(label,v,base,when){if(!(v>0)||!(base>0))return '';const p=(v-base)/base*100,d=v-base;const cls=Math.abs(p)<0.5?'same':p>0?'up':'down';
  return `<li class="${cls}"><small>${label}</small><b>${Math.abs(p)<0.5?'≈ same':`${p>0?'▲ +':'▼ −'}${Math.abs(p).toFixed(1)}%`}</b><span>${Math.abs(p)<0.5?`RM ${MONEY(base)}`:`${d>0?'+':'−'}RM ${MONEY(Math.abs(d))} · vs RM ${MONEY(base)}`}${when?` <i>${when}</i>`:''}</span></li>`}
function popHtml(h,plot){const rows=[];const u=String(h.uom||'unit').toLowerCase();const row=curRow();const km=isKm(plot);
  let fig='',cmp=[];
  if(km){if(h.trips>1)rows.push(['Trips',`${fmtQty(h.trips)} trips of ${fmtKm(h.km)} km`]);
    fig=`<div class="ja-pop-fig"><small>Per trip</small><b>RM ${MONEY(h.v)}</b><span>RM ${MONEY(h.perKm)} / km · ${fmtKm(h.km)} km</span></div>`;
    // 1C76: how it compares, in figures — this job's rate against it, the typical rate for the distance
    if(h.now)cmp.push(cmpCell('vs the fair price',h.v,h.fair,''),cmpCell('per km vs typical',h.perKm,h.typ,''));
    else cmp.push(cmpCell('This job vs this (per km)',h.nowPerKm,h.perKm,''),cmpCell('vs typical (per km)',h.perKm,h.typ,''))}
  else{fig=`<div class="ja-pop-fig"><small>${S.data&&S.data.kind?'For this job’s cargo':'Per '+esc(u)}</small><b>RM ${MONEY(h.v)}</b>${h.qty>1&&h.net>0?`<span>${h.inv?'Billed':'Quoted'} ${fmtQty(h.qty)} × ${MONEY(h.v)} = RM ${MONEY(h.net)}</span>`:''}</div>`;
    if(h.now){cmp.push(cmpCell('vs median before',h.v,h.med,''),cmpCell('vs its last quote',h.v,h.lastQ&&h.lastQ.v,h.lastQ?fmtDate(h.lastQ.date):''),cmpCell('vs its last invoice',h.v,h.lastI&&h.lastI.v,h.lastI?fmtDate(h.lastI.date):''))}
    else{cmp.push(cmpCell('This job vs this',h.nowV,h.v,''),cmpCell('vs median before',h.v,h.med,''),cmpCell(`vs its ${h.prevInv?'invoice':'quote'} before`,h.v,h.prevV,h.prevDate?fmtDate(h.prevDate):''))}}
  if(h.now&&h.fair>0&&km){rows.push(['Fair price',`RM ${MONEY(h.fair)} <small class="in">· ${MONEY(h.typ)} / km</small>`]);
    if(h.verdict)rows.push(['Verdict',`<span class="ja-verdict ${h.verdict.k}">${h.verdict.word}</span> ${Math.abs(h.verdict.d)<0.5?'the fair price':`${rmDiff(h.verdict.d)} · ${h.verdict.pct>0?'+':'−'}${Math.abs(h.verdict.pct).toFixed(1)}%`}`])}
  if(h.route)rows.push(['Route',esc(h.route)+(h.same===false?' <small>another route</small>':'')]);
  // an invoice from AI Verification carries the job it was checked against (J-75), not a project number
  if(h.project)rows.push([/^R[a-f0-9-]{36}:/i.test(String(h.id||''))?'Job':'Project',esc(h.project)]);
  if(h.eq)rows.push([km?'Lorry':'Equipment',esc(h.eq)]);
  if(h.fee)rows.push([S.data&&S.data.kind&&!km?'Fees in it':'Written as',esc(h.fee)]);   // 1D45: always, so that it is seen to be this fee
  if((h.usedIn||[]).length)rows.push(['Taken by',esc(h.usedIn.map(jref).join(', '))]);
  // where it came from — not when the header says it already ("QUOTE · J-74"); a quote the job chose says so
  let from=h.label||(km?h.source:'');
  if(from&&h.ref&&/^(?:Quotation|Job)\b/i.test(from)&&from.includes(h.ref))from=/·\s*selected/i.test(from)?`Chosen in ${h.ref}`:'';
  if(from&&!h.now)rows.push(['From',esc(from)]);
  if(!h.now&&h.sup&&normSup(h.sup)!==normSup(h.s))rows.push(['Named',esc(h.sup)]);
  // against this job's quote of the same supplier (Per km and By distance — over time says it in the figures)
  // this job against it is in the figures above (per km)
  const links=linksOf(h);cmp=cmp.filter(Boolean);
  const acts=links.map(l=>l.href?`<a class="ja-see" href="${esc(l.href)}" target="_blank" rel="noopener" title="${esc(l.title)}">See details <span aria-hidden="true">↗</span></a>`
    :`<button type="button" class="ja-see" data-ja="go-fee" data-fee="${esc(l.fee)}" data-sup="${esc(l.sup)}" title="${esc(l.title)}">See details</button>`).join('');
  return `<header><i style="background:${h.c}"></i><div><b>${esc(h.s)}</b><span><em class="k ${kindCls(h)}">${esc(h.kind)}</em>${fmtDate(h.date)}${h.ref?' · '+esc(h.ref):''}</span></div><span class="ja-pop-acts">${acts}<button type="button" class="ja-pop-x" data-ja="pop-close" aria-label="Close the details">×</button></span></header>
   <div class="ja-pop-main">${fig}${cmp.length?`<ul class="ja-pop-cmp">${cmp.join('')}</ul>`:''}</div>
   ${rows.length?`<dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`:''}${km&&h.kmLabel?`<p class="ja-pop-note">${esc(h.kmLabel)}</p>`:''}`}
/** the hover tip beside the point, inside the chart */
function placeIn(el,h,box,gap){const bw=box.clientWidth,bh=box.clientHeight,w=el.offsetWidth,ht=el.offsetHeight;
  let left=h.x+gap;if(left+w>bw-4)left=h.x-w-gap;if(left<4)left=Math.max(4,Math.min(bw-w-4,h.x-w/2));
  let top=h.y-ht/2;top=Math.max(4,Math.min(bh-ht-4,top));el.style.left=left+'px';el.style.top=top+'px'}
/** the details live in the Details card (.ja-dslot); the chart keeps a ring on the point */
const popHost=()=>document.querySelector('#jaPage .ja-detail .ja-dslot');
const popOf=()=>popHost()?.querySelector('.ja-pop')||null;
const plotOfPop=el=>{const p=el&&el.closest?el.closest('.ja-pop'):null;if(!p)return null;return document.querySelector(`#jaPage .ja-right .ja-plot[data-plot="${p.dataset.plot||''}"]`)||document.querySelector('#jaPage .ja-right .ja-plot[data-plot]')};
function closePop(box){const ring=box&&box.querySelector('.ja-selring');if(ring)ring.classList.remove('on');S.sel=null;const p=popOf();if(!p)return false;
  const host=popHost();p.remove();if(host&&!host.firstElementChild)host.innerHTML=DHINT;selMode(false);return true}
/** a price clicked: its details stand in for the three figures above the chart (the chart keeps its room) */
function selMode(on){const bd=document.querySelector('#jaPage .ja-body');if(bd&&bd.classList.contains('sel')!==on)bd.classList.toggle('sel',on)}
function openPop(box,plot,h,quiet,reveal){if(!box||!h)return;const host=popHost();if(!host)return;let p=popOf();
  if(!p){host.innerHTML='';p=document.createElement('div');p.className='ja-pop';p.setAttribute('role','region');p.setAttribute('aria-label','The point’s details');host.append(p)}
  // the same price again (the chart drawn again): the details stay as they are — the × keeps the focus
  if(p.dataset.key!==h.key||p.dataset.plot!==plot){const kept=p.contains(document.activeElement);p.dataset.plot=plot;p.dataset.key=h.key;p.style.setProperty('--c',h.c||'var(--ja-acc)');p.innerHTML=popHtml(h,plot);if(kept)p.querySelector('.ja-pop-x')?.focus({preventScroll:true})}
  selMode(true);
  const ring=box.querySelector('.ja-selring');if(ring){ring.setAttribute('cx',h.x);ring.setAttribute('cy',h.y);ring.style.color=h.c;ring.classList.add('on')}
  S.sel={plot,key:h.key};
  if(reveal){const r=p.getBoundingClientRect();if(r.bottom>innerHeight-8||r.top<0)p.scrollIntoView({block:'nearest',behavior:'smooth'})}
  if(!quiet)p.querySelector('.ja-pop-x')?.focus({preventScroll:true})}
/** the other suppliers fade while one is pointed at (a point, its chip, its row in the table) */
function focusK(k){document.querySelectorAll('#jaPage .ja-svg').forEach(svg=>{svg.classList.toggle('focus',!!k);svg.querySelectorAll('[data-k]').forEach(e=>e.classList.toggle('hl',!!k&&e.dataset.k===k))})}

/* the chart is drawn at the size of its box (crisp, and the page fits one screen) */
function drawPlots(){if(!S.open)return;
  for(const [plot,fn] of [['time',plotTime],['km',plotBench],['dist',plotKm]]){const box=document.querySelector(`#jaPage [data-plot="${plot}"]`);if(!box)continue;
    const W=Math.floor(box.clientWidth),H=Math.floor(box.clientHeight);if(W<80||H<60)continue;
    const had=box.contains(document.activeElement);   // 1C76: drawn again (the details opened, a resize) — the keys stay on the chart
    const r=fn(W,H);box.innerHTML=r.html;box._hits=r.hits;wireChart(box,plot,r.hits,r.tip);if(had)box.querySelector('svg')?.focus({preventScroll:true})}}
function wireChart(box,plot,hits,tip){const svg=box.querySelector('svg'),tp=box.querySelector('.ja-tip'),cross=box.querySelector('.ja-cross'),halo=box.querySelector('.ja-halo');
  if(!svg||!tp||!hits.length)return;
  const order=hits.map((h,i)=>i).sort((a,b)=>(hits[a].row??0)-(hits[b].row??0)||hits[a].x-hits[b].x||hits[a].y-hits[b].y);let cur=-1;
  const near=(x,y)=>{let best=-1,bd=1e9;hits.forEach((h,i)=>{const d=Math.hypot(h.x-x,(h.y-y)/1.3);if(d<bd){bd=d;best=i}});return bd<=26?best:-1};
  const show=(i,kb)=>{cur=i;const h=hits[i];
    if(!h){tp.classList.remove('on');cross.style.opacity=0;halo.classList.remove('on');svg.classList.remove('pt');focusK('');return}
    cross.setAttribute('x1',h.x);cross.setAttribute('x2',h.x);cross.style.opacity=.5;
    halo.setAttribute('cx',h.x);halo.setAttribute('cy',h.y);halo.style.color=h.c;halo.classList.add('on');svg.classList.add('pt');focusK(h.k);
    tp.innerHTML=tip(h);tp.classList.add('on');placeIn(tp,h,box,12)};
  svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();const i=near(e.clientX-r.left,e.clientY-r.top);if(i!==cur)show(i)});
  svg.addEventListener('pointerleave',()=>show(-1));
  svg.addEventListener('click',e=>{const r=svg.getBoundingClientRect();const i=near(e.clientX-r.left,e.clientY-r.top);if(i<0){closePop(box);return}openPop(box,plot,hits[i],true,true)});
  svg.addEventListener('keydown',e=>{const k=e.key;
    if(['ArrowRight','ArrowLeft','ArrowUp','ArrowDown','Home','End'].includes(k)){e.preventDefault();e.stopPropagation();const pos=cur<0?-1:order.indexOf(cur);
      let n=k==='Home'?0:k==='End'?order.length-1:pos<0?0:pos+((k==='ArrowRight'||k==='ArrowDown')?1:-1);n=Math.max(0,Math.min(order.length-1,n));show(order[n],true);return}
    if((k==='Enter'||k===' ')&&cur>=0){e.preventDefault();e.stopPropagation();openPop(box,plot,hits[cur]);return}
    if(k==='Escape'&&popOf(box)){e.preventDefault();e.stopPropagation();closePop(box);svg.focus()}});
  svg.addEventListener('blur',()=>{if(!svg.matches(':hover'))show(-1)});
  // a point picked before the redraw (a resize, the prices read again) stays picked
  if(S.sel&&S.sel.plot===plot){const h=hits.find(x=>x.key===S.sel.key);if(h)openPop(box,plot,h,true);else closePop(box)}
  else closePop(box)}
/** a click on a "last quote / last invoice" in the table: that point on the chart, with its details */
function pickPoint(plot,key){const box=document.querySelector(`#jaPage [data-plot="${plot}"]`);const h=box&&(box._hits||[]).find(x=>x.key===key);if(!h)return;
  openPop(box,plot,h,false,true)}   // 1C76: the details open in their card (the table is in it) — the chart keeps a ring on the point

function onClick(e){const b=e.target.closest('button,tr[data-ja-row]');if(!b||b.disabled)return;
  if(b.dataset.jaTick){e.stopPropagation();tick(b.dataset.row,b.dataset.jaTick);return}
  if(b.matches('tr[data-ja-row]')){pick(b.dataset.jaRow);return}
  if(b.dataset.ja==='close'){close();return}
  if(b.dataset.ja==='edit'){S.edit=!S.edit&&canEdit();paintLeft();if(S.edit){const i=document.querySelector(`#jaPage [data-ja-rate][data-row="${CSS.escape(S.row||'')}"]`)||document.querySelector('#jaPage [data-ja-rate]');if(i){i.focus();i.select()}}else document.querySelector('#jaPage [data-ja="edit"]')?.focus();return}
  if(b.dataset.ja==='go-fee'){const{fee,sup}=b.dataset;close();setTimeout(()=>api.goFee&&api.goFee(fee,sup),120);return}   // 1D00
  if(b.dataset.ja==='pop-close'){const box=plotOfPop(b);closePop(box);box?.querySelector('svg')?.focus({preventScroll:true});return}
  if(b.dataset.jaPick){pickPoint(b.dataset.jaPick,b.dataset.key);return}
  if(b.dataset.ja==='table'){S.table=!S.table;S.sel=null;paintRight();return}
  if(b.dataset.jaView){S.view=['km','dist'].includes(b.dataset.jaView)?b.dataset.jaView:'time';S.sel=null;try{localStorage.setItem('bm_ja_view',S.view)}catch(_){}paintRight();ensure();return}
  if(b.dataset.jaMode){S.mode=b.dataset.jaMode;paint();return}
  if(b.dataset.jaSvcuse!==undefined){if(api.useService)api.useService(+b.dataset.jaSvcuse);paintLeft();return}   // 1C85
  if(b.dataset.jaGroup){S.group=b.dataset.jaGroup==='svc'?'svc':'job';S.kindErr=false;try{localStorage.setItem('bm_ja_group',S.group)}catch(_){}paintLeft();return}   // 1C73
  if(b.dataset.jaPeriod){S.period=b.dataset.jaPeriod;S.sel=null;try{localStorage.setItem('bm_ja_period',S.period)}catch(_){}paintRight();return}
  if(b.dataset.jaKind){S.kind=b.dataset.jaKind;S.sel=null;try{localStorage.setItem('bm_ja_kind',S.kind)}catch(_){}paintRight();return}   // 1C71: quotes · invoices · both
  if(b.dataset.jaRoute){S.any=b.dataset.jaRoute==='any';S.sel=null;S.leftOpen=false;paintRight();load();return}
  if(b.dataset.jaSize!==undefined){S.size=b.dataset.jaSize;S.sel=null;load();return}   // 1D45
  if(b.dataset.ja==='left'){S.leftOpen=!S.leftOpen;S.sel=null;paintRight();document.querySelector('#jaPage .ja-right [data-ja="left"]')?.focus({preventScroll:true});return}
  if(b.hasAttribute('data-ja-now')){S.show.now=!S.show.now;S.sel=null;paintRight();return}
  if(b.dataset.jaSup){const k=b.dataset.jaSup;if(k==='~other'){const x=series();S.others=!othersOn(x.mine,x.other)}else if(k==='~kmother')S.kmOthers=!S.kmOthers;else S.hide.has(k)?S.hide.delete(k):S.hide.add(k);S.sel=null;paintRight();return}}
function onInput(e){const t=e.target;
  if(t.matches('[data-ja-rate]')){if(e.type==='input')typed(t);return}
  if(t.matches('[data-ja-qty]')){const v=Number(t.value);if(v>0&&v!==S.qty){S.qty=v;paintLeft();paintRight()}return}   // the change on blur repeats the input: no redraw under the next click
  if(t.matches('[data-ja-part]')){if(e.type==='change'){S.part=t.value;S.size='';S.sel=null;S.leftOpen=false;paintRight();ensure();document.querySelector('#jaPage [data-ja-part]')?.focus({preventScroll:true})}return}   // 1D45
  if(t.matches('[data-ja-show]')&&e.type==='change'){S.show[t.dataset.jaShow]=t.checked;S.sel=null;paintRight()}}

document.addEventListener('keydown',e=>{if(S.open&&e.key==='Escape'&&!document.getElementById('jaPage')?.contains(document.activeElement)){e.preventDefault();
  if(popOf()){closePop(document.querySelector('#jaPage .ja-plot[data-plot]'));return}   // 1C76: Esc closes the details first
  close()}});
/** 1D50: who ticked a fee, for the worksheet: [{who, by, at, changed: the fee was changed after the tick}] */
const ticksOf=r=>['manager','coo'].flatMap(as=>{const t=checksOf(r)[as];return t?[{who:WHO[as],by:t.by||'',at:fmtWhen(t.at),changed:changedSince(t,r)}]:[]});
return {open,close,ticksOf,isOpen:()=>S.open,refresh:()=>{if(S.open){leftKeep();paintRight()}}}};
window.BMJobAnalysisInstall._test={fitLine,fitWords,axisNum};
})();
