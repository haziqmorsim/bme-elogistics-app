/* BoilerMech 1C72 — Job › Analysis (the page drawn on the whiteboard: "Analysis of quote — unit economics").

   One screen, two cards — kept as plain as the first version:
     left  · the supplier comparison worksheet as unit economics — every fee, every supplier: what it quoted
             (600 / 3 TRIP) and what one unit costs (= 200). "Compare at" turns every price into the same quantity:
             per 1 unit, as quoted, or a quantity you type (× 2 = 400) — the lowest of each fee is marked.
             Fee by fee the manager (M, violet) and the COO (C, gold) may tick what they find right — optional (1C72), the
             job is approved without them: each sees only its
             own tick to click, and the other's tick only once it is given. A tick keeps what the fee was, so a fee
             changed afterwards shows "!" (changed since ticked). Only the manager can set M, only the COO can set C
             (an admin both); the server checks it again. Nobody who can tick and nothing ticked → no tick column.
     right · the fee you click, one chart at a time (the switch at the top right, remembered):
             Over time — one fee, every price for ONE unit (one trip, one CBM … — "Compare at" × 3 is the table's, a line
                         never adds up several trips): a line per supplier of this job (A, B, C … in the worksheet's colours)
                         through its earlier quotes (○), its checked invoices (●), today's quote (◆) named at the end with its
                         price; Quotes · Invoices · Both (the line runs through the quotes, an invoice is a dot); period, same
                         route / any route, which suppliers; under it each supplier's last quote / last invoice / lowest /
                         median.
             Per km    — (1C72, lorry and transport fees) each supplier's rate per km against the usual rate for a trip of
                         this distance: a row each on one RM / km scale — the market on top (the middle half, the range, the
                         median), each supplier's earlier trips of about this distance and ◆ this job, the typical rate as a
                         dashed line; on the right this job's rate and its gap to the typical. One line above says the lowest.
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
const S={open:false,mode:'unit',qty:2,period:ls('bm_ja_period','12'),view:['km','dist'].includes(ls('bm_ja_view','time'))?ls('bm_ja_view','time'):'time',
  kind:['both','quote','inv'].includes(ls('bm_ja_kind','both'))?ls('bm_ja_kind','both'):'both',sel:null,
  show:{now:true},any:false,row:null,hide:new Set(),others:false,kmOthers:true,cache:new Map(),seq:0,table:false,wasFull:false,data:null,err:'',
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
const canTick=as=>{const r=role();return r==='admin'||r===as};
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
const tickCols=()=>['manager','coo'].filter(as=>canTick(as)||rowsAll().some(({r})=>checksOf(r)[as]));
function tickBtn(r,as){const t=checksOf(r)[as];const chg=t?changedSince(t,r):false;const busy=S.ticking.has(r.id+':'+as);
  const title=t?`${WHO[as]} ✓ ${t.by||''} · ${fmtWhen(t.at)}${chg?' — the fee changed after this tick: click to tick it again as it is now':' · click to take the tick off'}`
    :`Optional — tick when you have checked this fee (${WHO[as]})`;
  return `<button type="button" class="ja-tick ${as}${t?' on':''}${chg?' chg':''}${busy?' busy':''}" data-ja-tick="${as}" data-row="${esc(r.id)}" aria-pressed="${!!t}" ${busy?'disabled':''} title="${esc(title)}" aria-label="${esc(`${WHO[as]} tick for ${feeName(r)}: ${t?(chg?'ticked, changed since':'ticked'):'not ticked'}`)}">${t?(chg?'!':'✓'):as==='manager'?'M':'C'}</button>`}
function tickMark(r,as){const t=checksOf(r)[as];if(!t)return '<span class="ja-tslot" aria-hidden="true"></span>';const chg=changedSince(t,r);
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
const TRANSPORT=/transport|lorry|truck|haulage|trailer|low\s*-?\s*(?:loader|bed)|prime\s*mover|trucking|delivery/i;
const TRIP_UOM=/^(?:per\s*)?(?:trips?|trucks?|lorr(?:y|ies)|units?|trailers?|nos?|sets?|lots?|jobs?|ls|lump\s*sum)$/i;   // the units a trip is quoted in
function kmFits(rowId){const f=rowsAll().find(x=>x.r.id===rowId);if(!f)return false;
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
  el.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();const box=plotOfPop(el.querySelector('.ja-pop'));if(box&&closePop(box)){box.querySelector('svg')?.focus({preventScroll:true});return}close();return}
    if(e.target.closest&&e.target.closest('button'))return;
    const tr=e.target.closest&&e.target.closest('tr[data-ja-row]');if(tr&&(e.key==='Enter'||e.key===' ')){e.preventDefault();pick(tr.dataset.jaRow)}
    if(tr&&(e.key==='ArrowDown'||e.key==='ArrowUp')){e.preventDefault();const all=[...el.querySelectorAll('tr[data-ja-row]')];const i=all.indexOf(tr)+(e.key==='ArrowDown'?1:-1);if(all[i]){all[i].focus();pick(all[i].dataset.jaRow)}}});
  return el}
function open(rowId){const d=doc();if(!d)return;const el=shell();
  S.wasFull=document.body.classList.contains('worksheet-focus');if(!S.wasFull)api.hostFull(true);
  S.open=true;el.hidden=false;document.body.classList.add('ja-open');
  const first=rowsAll().find(x=>priced(x.r));
  S.row=rowId||S.row&&rowsAll().some(x=>x.r.id===S.row)&&S.row||first?.r.id||rowsAll()[0]?.r.id||null;
  paint();ensure();setTimeout(()=>el.querySelector('.ja-back')?.focus(),30)}
function close(){const el=document.getElementById('jaPage');if(!el||el.hidden)return;el.hidden=true;S.open=false;document.body.classList.remove('ja-open');if(!S.wasFull)api.hostFull(false);
  document.getElementById('jaOpenBtn')?.focus()}
function pick(id){if(!id||id===S.row)return;S.row=id;S.hide.clear();S.sel=null;paintLeftSel();paintRight();ensure()}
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
  <div class="ja-body"><section class="ja-left" aria-label="Unit economics"></section><section class="ja-right" aria-label="The fee you picked"></section></div>`;
  paintLeft();paintRight();
  if(!RO&&window.ResizeObserver){RO=new ResizeObserver(()=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(drawPlots)})}
  const rc=el.querySelector('.ja-right');if(RO&&rc){RO.disconnect();RO.observe(rc)}}

/* ── left: the worksheet as unit economics, with the ticks ── */
function paintLeft(){const host=document.querySelector('#jaPage .ja-left');if(!host)return;const list=sups().filter((s,i)=>i<6);
  const keep=host.querySelector('.ja-scroll')?.scrollTop||0;
  const modeWord=S.mode==='unit'?'per 1 unit':S.mode==='qty'?`for ${S.qty} unit${S.qty==1?'':'s'}`:'as quoted';
  const cols=tickCols();const tk=cols.length>0;const span=list.length+1+(tk?1:0);
  let body='',n=0;
  for(const sec of doc().sections||[]){if(!(sec.rows||[]).length)continue;
    body+=`<tr class="ja-sec"><th colspan="${span}">${esc(sec.name||'Fees')}</th></tr>`;
    for(const r of sec.rows){n++;const cells=list.map(s=>cell(r,s));const pr=cells.filter(c=>c.kind==='price');
      const vals=pr.map(shown);const lo=vals.length>1?Math.min(...vals):null,hi=vals.length>1?Math.max(...vals):null;
      const uoms=[...new Set(pr.map(c=>c.uom).filter(Boolean))];const mixed=uoms.length>1;
      body+=`<tr data-ja-row="${esc(r.id)}" tabindex="0" class="${S.row===r.id?'on':''}" aria-selected="${S.row===r.id}">
       ${tk?`<td class="ja-tk n${cols.length}">${tickCell(r,cols)}</td>`:''}
       <th scope="row"><span class="ja-no">${n}</span><b>${esc(feeName(r))}</b>${mixed?`<small class="ja-warn" title="The suppliers quote this fee in different units (${esc(uoms.join(' / '))}) — check what one unit is before comparing">units differ: ${esc(uoms.join(' / '))}</small>`:''}</th>
       ${cells.map(c=>{if(c.kind==='incl')return `<td class="ja-c incl"><span>in ${esc(c.host)}</span></td>`;
         if(c.kind==='na')return '<td class="ja-c na"><span>N/A</span></td>';if(c.kind!=='price')return '<td class="ja-c none"><span>—</span></td>';
         const v=shown(c);const low=lo!=null&&Math.abs(v-lo)<0.005&&hi-lo>0.005;
         const sub=S.mode==='quoted'?`${MONEY(c.unit)} × ${fmtQty(c.qty)} ${esc(c.uom||'')}`:S.mode==='qty'?`${MONEY(c.unit)} × ${fmtQty(S.qty)}`:`${MONEY(c.total)} / ${fmtQty(c.qty)} ${esc(c.uom||'')}`;
         return `<td class="ja-c price${low?' low':''}"><small>${sub}</small><b>${S.mode==='unit'?'= ':''}${MONEY(v)}</b>${low?'<em>lowest</em>':''}</td>`}).join('')}</tr>`}}
  const totals=list.map(s=>{let t=0,k=0;for(const {r} of rowsAll()){const c=cell(r,s);if(c.kind==='price'){t+=c.total;k++}}return {t,k}});
  host.innerHTML=`<div class="ja-card-head"><h3>Supplier comparison <small>${esc(modeWord)} · click a fee to see it over time</small></h3>${tickCountHtml(cols)}</div>
   <div class="ja-scroll"><table class="ja-table${tk?' has-tk':''}"><thead><tr>${tk?`<th scope="col" class="ja-tk-h n${cols.length}" title="Ticked as right, fee by fee — M the manager, C the COO">${cols.map(as=>`<span class="${as==='manager'?'m':'c'}">${as==='manager'?'M':'C'}</span>`).join('')}</th>`:''}<th scope="col">Fee</th>${list.map(s=>`<th scope="col"><i class="ja-key" style="background:${s.color}"></i>${esc(s.name)}</th>`).join('')}</tr></thead>
   <tbody>${body||`<tr><td colspan="${span}" class="ja-empty">No fees yet.</td></tr>`}</tbody>
   <tfoot><tr>${tk?'<td></td>':''}<th scope="row">Total as quoted</th>${totals.map(x=>`<td>${x.k?'RM '+MONEY(x.t):'—'}<small>${x.k} fee${x.k===1?'':'s'} priced</small></td>`).join('')}</tr></tfoot></table></div>`;
  const sc=host.querySelector('.ja-scroll');if(sc&&keep)sc.scrollTop=keep}
function paintLeftSel(){document.querySelectorAll('#jaPage tr[data-ja-row]').forEach(tr=>{const on=tr.dataset.jaRow===S.row;tr.classList.toggle('on',on);tr.setAttribute('aria-selected',String(on))})}

/* ── right: the fee you picked — over time (1C71: one fee, every price for ONE unit) ── */
function itemFor(rowId){const items=api.hgItems?api.hgItems():[];return items.find(it=>(it.rows||[]).some(r=>r.id===rowId))||null}
function query(it){const m=doc().meta||{};const o=String(m.origin||'').trim(),d=String(m.destination||'').trim();const ar=S.any?{anyRoute:'1'}:{};
  if(!it)return null;
  if(it.kind==='vehicle')return '/api/quotation-trips/history?'+new URLSearchParams({origin:o,destination:d,lorry:it.label,band:'0',exclude:doc().quotationNumber||'',...ar});
  return '/api/quotation-trips/fee-history?'+new URLSearchParams({fee:it.fee,origin:o,destination:d,equipment:it.equipment||'',uom:it.uom||'',exclude:doc().quotationNumber||'',...ar})}
async function load(){const row=curRow();if(!row){S.data=null;paintRight();return}
  const it=itemFor(S.row);const q=query(it);const seq=++S.seq;
  const done=()=>{if(view()==='time')paintRight()};
  if(!q){S.data={suppliers:[]};S.err='';done();return}
  const m=doc().meta||{};
  if(!S.any&&(!String(m.origin||'').trim()||!String(m.destination||'').trim())&&it&&it.kind==='vehicle'){S.data={suppliers:[]};S.err='route';done();return}
  if(S.cache.has(q)){S.data=S.cache.get(q);S.err='';done();return}
  S.data=null;S.err='';done();
  try{const r=await fetch(q,{credentials:'same-origin',cache:'no-store'});const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'The earlier prices could not be read');
    S.cache.set(q,j);if(seq!==S.seq)return;S.data=j;S.err=''}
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
  const by=new Map(list.map((s,i)=>[normSup(s.name),out[i]]));
  for(const h of (S.data&&S.data.suppliers)||[]){const k=normSup(h.supplier);let t=by.get(k);
    if(!t){for(const [kk,v] of by)if(kk&&k&&(kk.includes(k)||k.includes(kk))&&Math.min(kk.length,k.length)>=4){t=v;break}}
    for(const p of h.points||[]){if(!(p.rate>0))continue;
      (t||other).pts.push({date:p.date||'',v:p.rate,inv:String(p.basis||'').toUpperCase()==='ACTUAL',ref:p.ref||'',project:p.project||'',route:p.route||'',
        uom:String(p.uom||'').toUpperCase(),sup:h.supplier,id:p.id||'',source:p.source||'',qty:Number(p.qty)||null,net:Number(p.net)||null,label:p.label||'',fee:p.fee||'',eq:p.equipment||''})}}
  const row=curRow();
  // 1C71: today's quote for ONE unit too — "Compare at" (× 3) is the table's, a line never adds up several trips
  if(row)list.forEach((s,i)=>{const c=cell(row,s);if(c.kind==='price'){out[i].now=c.unit;out[i].nowUom=c.uom}});
  for(const x of [...out,other])x.pts.sort((a,b)=>String(a.date).localeCompare(String(b.date)));
  return {mine:out,other}}

const periodCut=()=>S.period==='all'?null:(()=>{const t=api.today();const [y,m,d]=t.split('-').map(Number);const dt=new Date(Date.UTC(y,m-1-(+S.period),d));return dt.toISOString().slice(0,10)})();
function visible(mine,other){const cut=periodCut();
  const keep=p=>keepKind(p)&&(!cut||(p.date&&p.date>=cut));
  const list=[...mine.filter(s=>!S.hide.has(s.key)),...(S.others?[other]:[])];
  return {cut,keep,list:list.map(s=>({...s,pts:s.pts.filter(keep)}))}}

const periodSeg=()=>`<span class="ja-seg" role="group" aria-label="Period">${[['6','6M','The last 6 months'],['12','1Y','The last 12 months'],['24','2Y','The last 24 months'],['all','All','Every date']].map(([k,l,t])=>`<button type="button" data-ja-period="${k}" aria-pressed="${S.period===k}" title="${t}" aria-label="${t}">${l}</button>`).join('')}</span>`;   // 1C71: short, so one row holds the filters
const kindSeg=()=>`<span class="ja-seg ja-kind" role="group" aria-label="Which prices">${[['quote','Quotes','The suppliers’ quotes only'],['inv','Invoices','Checked invoices only — what was billed'],['both','Both','The quotes (the line) and the checked invoices (●)']].map(([k,l,t])=>`<button type="button" data-ja-kind="${k}" aria-pressed="${S.kind===k}" title="${t}">${l}</button>`).join('')}</span>`;
const nowChip=()=>`<button type="button" class="ja-nowchip" data-ja-now aria-pressed="${S.show.now}" title="This job’s quotes (◆) at today">◆ This job</button>`;   // with the supplier chips: what is drawn
function legendHtml(list,km){
  const keys=list.map(s=>`<span data-k="${esc(s.key||'')}"><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join('');
  const lineQ=!km&&S.kind!=='inv',lineI=!km&&S.kind==='inv';
  const glyph=(cls,line)=>`<svg width="${line?22:12}" height="12" aria-hidden="true">${line?'<path class="ln" d="M1 6 H21"/>':''}<circle class="${cls}" cx="${line?11:6}" cy="6" r="${cls==='inv'?4.5:4}"/></svg>`;
  const marks=(showQ()?`<span>${glyph('q',lineQ)}Quote</span>`:'')+(showI()?`<span>${glyph('inv',lineI)}Invoice (checked)</span>`:'')
    +(S.show.now?'<span><svg width="12" height="12" aria-hidden="true"><path class="now" d="M6 .5 11.5 6 6 11.5 .5 6Z"/></svg>This job</span>':'')
    +(km?'<span><svg width="20" height="12" aria-hidden="true"><path class="ja-fit" d="M1 6 H19"/></svg>Typical for the distance</span>':'');
  return `<div class="ja-legend">${keys}${marks}</div>`}   // "click for the details" is said by the card under the pointer
function toolsHtml(v,kmOk){
  return `<span class="ja-tools"><span class="ja-seg ja-view" role="group" aria-label="Show the fee">
    <button type="button" data-ja-view="time" aria-pressed="${v==='time'}" title="This fee's earlier quotes and invoices, month by month — for one unit">Over time</button><button type="button" data-ja-view="km" aria-pressed="${v==='km'}" ${kmOk?'':'disabled'} title="${kmOk?'Each supplier’s rate per km against the usual rate for a trip of this distance':'Per km is for lorry and transport fees'}">Per km</button><button type="button" data-ja-view="dist" aria-pressed="${v==='dist'}" ${kmOk?'':'disabled'} title="${kmOk?'Every earlier trip of this fee by the km driven, on every route':'By distance is for lorry and transport fees'}">By distance</button></span>
    <button type="button" class="ja-tool" data-ja="table" aria-pressed="${S.table}">${S.table?'Graph':'Table view'}</button></span>`}

function paintRight(){const host=document.querySelector('#jaPage .ja-right');if(!host)return;
  const row=curRow();
  if(!row){host.innerHTML='<p class="ja-empty">Add fees to the worksheet to analyse them.</p>';return}
  const kmOk=kmFits(S.row),v=view();
  const it=itemFor(S.row);const uom=unitOf(row);
  const sub=v==='km'?'RM per km · against the typical rate':v==='dist'?'RM per trip · by the km driven, every route':`RM per ${uom?esc(uom):'unit'} · over time`;
  host.classList.toggle('km',v!=='time');
  host.innerHTML=`<div class="ja-card-head"><h3>${esc(feeName(row))}${it&&it.equipment?` <small>${esc(it.equipment)}</small>`:''} <small>· ${sub}</small></h3>${toolsHtml(v,kmOk)}</div>`+(v!=='time'?kmBody(row,v):timeBody());
  drawPlots()}
function timeBody(){
  const {mine,other}=series();const any=[...mine,other].some(x=>x.pts.length);const {keep}=visible(mine,other);
  const filters=`<div class="ja-filters">${periodSeg()}
    <span class="ja-seg" role="group" aria-label="Route">${[['same','Same route'],['any','Any route']].map(([k,l])=>`<button type="button" data-ja-route="${k}" aria-pressed="${(k==='any')===S.any}">${l}</button>`).join('')}</span>${kindSeg()}</div>
   <div class="ja-sups" role="group" aria-label="Suppliers">${mine.map(s=>`<button type="button" data-ja-sup="${esc(s.key)}" data-k="${esc(s.key)}" aria-pressed="${!S.hide.has(s.key)}"><i style="background:${s.color}"></i>${esc(s.name)}<small>${s.pts.filter(keep).length}</small></button>`).join('')}${other.pts.length?`<button type="button" data-ja-sup="~other" data-k="~other" aria-pressed="${S.others}"><i style="background:${other.color}"></i>Other suppliers<small>${other.pts.filter(keep).length}</small></button>`:''}${nowChip()}</div>`;
  let chart;
  if(S.data===null)chart='<div class="ja-plot ja-wait">Looking for earlier quotes and invoices…</div>';
  else if(S.err==='route')chart='<div class="ja-plot ja-wait">Fill in Origin and Destination to see this route’s earlier prices — or choose <b>Any route</b>.</div>';
  else if(S.err)chart=`<div class="ja-plot ja-wait bad">${esc(S.err)}</div>`;
  else if(S.table)chart=tableView(mine,other);
  else chart='<div class="ja-plot" data-plot="time"></div>';
  const vis=visible(mine,other).list;
  return `${filters}${S.data&&!S.err&&!S.table?timeHead(mine,other):''}${chart}${S.data&&!S.err&&!S.table&&vis.length?legendHtml(vis,false):''}${statsHtml(mine,other)}
   ${S.data&&!S.err&&!any?`<p class="ja-note">No earlier quote or invoice of this fee${S.any?'':' on this route'} yet${S.any?'':' — try <button type="button" class="ja-link" data-ja-route="any">Any route</button>'}.</p>`:''}`}

/** 1C72 · one line above the chart: the lowest price of this job for one unit, against the median of the earlier prices shown
 *  (the same unit only — a price per LCL is not set against prices per trip) */
function timeHead(mine,other){const unit=unitOf(curRow());const {list}=visible(mine,other);
  const now=list.filter(s=>s.mine&&s.now>0&&(!unit||!s.nowUom||s.nowUom===unit));if(!now.length)return '';   // a quote in another unit is not "lowest"
  const low=now.slice().sort((a,b)=>a.now-b.now)[0];
  const all=list.flatMap(s=>s.pts.filter(p=>!unit||!p.uom||p.uom===unit).map(p=>p.v)).filter(v=>v>0);const m=all.length>=3?median(all):null;const off=pctOff(low.now,m);
  const per={'6':'the last 6 months','12':'the last 12 months','24':'the last 24 months'}[S.period]||'every date';
  const cls=off==null||Math.abs(off)<0.5?'same':off>0?'up':'down';
  return `<p class="ja-insight" title="The median of the earlier prices shown (${per})">Lowest for this job: <i class="ja-key" style="background:${low.color}"></i><b>${esc(low.name)}</b> RM ${MONEY(low.now)} / ${esc((unit||'unit').toLowerCase())}${m?` — <span class="${cls}">${Math.abs(off)<0.5?'about the median':`${Math.abs(off).toFixed(1)}% ${off>0?'above':'below'} the median`}</span> of ${all.length} earlier prices, RM ${MONEY(m)}`:''}</p>`}

/* the chart over time — x the date, y the price for ONE unit; a line per supplier through its quotes (through its
   invoices when only invoices are shown), ● a checked invoice, ◆ this job's quote at today */
function plotTime(W,H){const {mine,other}=series();const {cut,list}=visible(mine,other);const today=api.today();const unit=unitOf(curRow());
  const ends=S.show.now?list.filter(s=>s.now!=null):[];
  const endTxt=s=>s.name.length>18?s.name.slice(0,17)+'…':s.name;
  const longest=Math.max(0,...ends.map(s=>endTxt(s).length+short(s.now).length+1));
  const pl=60,pr=ends.length?Math.min(200,Math.max(84,longest*6.5+26)):22,pt=28,pb=28;const iw=Math.max(60,W-pl-pr),ih=Math.max(40,H-pt-pb);
  const allPts=list.flatMap(s=>s.pts.filter(p=>p.date));const nowVals=ends.map(s=>s.now);
  const vals=[...allPts.map(p=>p.v),...nowVals];
  if(!vals.length)return {html:`<div class="ja-wait">Nothing to draw for these filters${nowVals.length||!S.show.now?'':' — no supplier priced this fee yet'}.</div>`,hits:[]};
  let x0=cut?dayNo(cut):Math.min(...allPts.map(p=>dayNo(p.date)),dayNo(today)-30);const x1=dayNo(today)+Math.max(6,(dayNo(today)-x0)*.03);
  if(!isFinite(x0))x0=dayNo(today)-365;
  let lo=Math.min(...vals),hi=Math.max(...vals);if(hi-lo<1e-6){lo=lo*.9;hi=hi*1.1||1}const pad=(hi-lo)*.12;lo=Math.max(0,lo-pad);hi=hi+pad;
  const step=niceStep(hi-lo,ih<150?3:ih>=250?5:4);
  const t0=Math.floor(lo/step)*step,t1=Math.ceil(hi/step)*step,ticks=[];for(let v=t0;v<=t1+step*.01;v+=step)ticks.push(Math.round(v*100)/100);lo=ticks[0];hi=ticks[ticks.length-1];   // 1C70: the top tick is above the highest point (it was cut off)
  const X=d=>pl+(d-x0)/(x1-x0)*iw,Y=v=>pt+ih-(v-lo)/(hi-lo||1)*ih;
  const mt=[];{const a=new Date((x0)*864e5),b=new Date(x1*864e5);let y=a.getUTCFullYear(),m=a.getUTCMonth()+1;const months=(b.getUTCFullYear()-y)*12+(b.getUTCMonth()+1-m);const every=Math.max(months>18?3:months>9?2:1,Math.ceil(months/Math.max(2,iw/54)));
    for(let k=0;k<=months+1;k++){const d=Date.UTC(y,m-1+k,1)/864e5;if(d<x0||d>x1)continue;const dt=new Date(d*864e5);if((dt.getUTCMonth())%every)continue;mt.push({d,l:MN[dt.getUTCMonth()]+(dt.getUTCMonth()===0||!mt.length?' '+String(dt.getUTCFullYear()).slice(2):'')})}}
  let g=`<g class="ja-grid">${ticks.map(v=>`<line x1="${pl}" x2="${pl+iw}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/>`).join('')}</g>`;
  const big=hi>=10000;   // one style per axis: compact (5K, 10K) once it reaches 10,000
  g+=`<text class="ja-unit" x="2" y="${pt-14}">RM / ${esc(unit||'unit')}</text>`;
  g+=ticks.map(v=>`<text class="ja-ax" x="${pl-8}" y="${(Y(v)+4).toFixed(1)}" text-anchor="end">${axisNum(v,big)}</text>`).join('');
  g+=mt.map(t=>`<text class="ja-ax" x="${X(t.d).toFixed(1)}" y="${H-7}" text-anchor="middle">${t.l}</text>`).join('');
  g+=`<line class="ja-base" x1="${pl}" x2="${pl+iw}" y1="${pt+ih}" y2="${pt+ih}"/>`;
  const tx=X(dayNo(today));g+=`<line class="ja-today" x1="${tx.toFixed(1)}" x2="${tx.toFixed(1)}" y1="${pt}" y2="${pt+ih}"/><text class="ja-ax ja-today-l" x="${(tx-5).toFixed(1)}" y="${pt-5}" text-anchor="end">Today</text>`;
  const hits=[];let marks='';const lineInv=S.kind==='inv';
  for(const s of list){const pts=s.pts.filter(p=>p.date);const k=esc(s.key);
    const xy=pts.filter(p=>p.inv===lineInv).map(p=>[X(dayNo(p.date)),Y(p.v)]);
    if(xy.length>1)g+=`<path class="ja-line" data-k="${k}" style="stroke:${s.color}" d="M${xy.map(([x,y])=>x.toFixed(1)+','+y.toFixed(1)).join(' L')}"/>`;
    if(S.show.now&&s.now!=null){const last=(xy.length?xy:pts.map(p=>[X(dayNo(p.date)),Y(p.v)])).slice(-1)[0];
      if(last)g+=`<path class="ja-line dash" data-k="${k}" style="stroke:${s.color}" d="M${last[0].toFixed(1)},${last[1].toFixed(1)} L${tx.toFixed(1)},${Y(s.now).toFixed(1)}"/>`}
    for(const p of pts){const x=X(dayNo(p.date)),y=Y(p.v);
      marks+=p.inv?`<circle class="ja-pt inv" data-k="${k}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" style="fill:${s.color}"/>`:`<circle class="ja-pt q" data-k="${k}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.5" style="stroke:${s.color}"/>`;
      hits.push({key:hitKey(s.key,p),k:s.key,x,y,c:s.color,s:s.name,kind:p.inv?'Invoice':'Quote',inv:p.inv,date:p.date,v:p.v,ref:p.ref,project:p.project,route:p.route,sup:p.sup,
        id:p.id,source:p.source,qty:p.qty,net:p.net,label:p.label,fee:p.fee,eq:p.eq,uom:p.uom||unit,nowV:s.now})}
    if(S.show.now&&s.now!=null){const y=Y(s.now);marks+=`<path class="ja-pt now" data-k="${k}" d="M${tx.toFixed(1)},${(y-7).toFixed(1)} L${(tx+7).toFixed(1)},${y.toFixed(1)} L${tx.toFixed(1)},${(y+7).toFixed(1)} L${(tx-7).toFixed(1)},${y.toFixed(1)} Z" style="fill:${s.color}"/>`;
      hits.push({key:s.key+'|now',k:s.key,x:tx,y,c:s.color,s:s.name,kind:'This job',now:true,inv:false,date:today,v:s.now,ref:doc().quotationNumber||'',project:doc().meta?.project||'',
        route:[doc().meta?.origin,doc().meta?.destination].filter(Boolean).join(' → '),sup:s.name,uom:unit})}}
  // today's quotes named at the end with their price, spread apart (14 px) rather than left out
  const E=ends.map(s=>({s,y:Y(s.now)})).sort((a,b)=>a.y-b.y);
  for(let i=1;i<E.length;i++)if(E[i].y-E[i-1].y<14)E[i].y=E[i-1].y+14;
  if(E.length&&E[E.length-1].y>pt+ih+4){const d=E[E.length-1].y-(pt+ih+4);E.forEach(e=>e.y-=d)}
  for(const e of E)g+=`<text class="ja-end" data-k="${esc(e.s.key)}" x="${(tx+11).toFixed(1)}" y="${(e.y+4).toFixed(1)}">${esc(endTxt(e.s))} <tspan class="v">${short(e.s.now)}${e.s.nowUom&&unit&&e.s.nowUom!==unit?' / '+esc(e.s.nowUom):''}</tspan></text>`;
  return {html:svgWrap(W,H,pt,ih,g,marks,`Price of ${feeName(curRow())} for one ${unit||'unit'} over time: ${list.map(s=>s.name).join(', ')}`),hits,tip:tipHtml}}

function statsHtml(mine,other){const {list}=visible(mine,other);if(!list.length)return '';const unit=unitOf(curRow());
  const pick=(s,p)=>p?`<button type="button" class="ja-pick" data-ja-pick="time" data-key="${esc(hitKey(s.key,p))}" title="Show it on the chart"><b>${MONEY(p.v)}</b><small>${fmtDate(p.date)}</small></button>`:'—';
  const rows=list.map(s=>{const q=s.pts.filter(p=>!p.inv),iv=s.pts.filter(p=>p.inv);const lastQ=q[q.length-1],lastI=iv[iv.length-1];
    const all=s.pts.map(p=>p.v);
    // 1C72: "vs last" against the last price in the same unit as today's (a quote per LCL is not set against trips)
    const other=s.nowUom&&unit&&s.nowUom!==unit,same=p=>!s.nowUom||!p.uom||p.uom===s.nowUom;
    const last=[...s.pts].filter(same).sort((a,b)=>String(b.date).localeCompare(String(a.date)))[0];
    return `<tr data-k="${esc(s.key)}"><th scope="row"><i class="ja-key" style="background:${s.color}"></i>${esc(s.name)}</th><td>${s.now!=null?`<b>${MONEY(s.now)}</b>${other?`<small>per ${esc(s.nowUom)}</small>`:''}`:'—'}</td>
     <td>${pick(s,lastQ)}</td><td>${pick(s,lastI)}</td>
     <td>${all.length?MONEY(Math.min(...all)):'—'}</td><td>${all.length?MONEY(median(all)):'—'}</td>
     <td>${s.now!=null&&last?chg(s.now,last.v)||'—':'—'}</td></tr>`}).join('');
  return `<div class="ja-stats"><table><thead><tr><th scope="col">Supplier</th><th scope="col">This job · RM / ${esc(unit||'unit')}</th><th scope="col">Last quote</th><th scope="col">Last invoice</th><th scope="col">Lowest</th><th scope="col">Median</th><th scope="col">vs last</th></tr></thead><tbody>${rows}</tbody></table></div>`}

function tableView(mine,other){const {list}=visible(mine,other);const rows=list.flatMap(s=>s.pts.map(p=>({s,p}))).sort((a,b)=>String(b.p.date).localeCompare(String(a.p.date)));
  if(!rows.length)return '<div class="ja-plot ja-wait">Nothing to list for these filters.</div>';
  return `<div class="ja-plot ja-tablev"><table><thead><tr><th>Date</th><th>Supplier</th><th>Kind</th><th>Ref</th><th>Route</th><th>RM / ${esc(unitOf(curRow())||'unit')}</th></tr></thead><tbody>${rows.map(({s,p})=>`<tr><td>${fmtDate(p.date)}</td><td><i class="ja-key" style="background:${s.color}"></i>${esc(p.sup||s.name)}</td><td>${p.inv?'Invoice':'Quote'}</td><td>${esc(p.ref||'')}${p.project?' · '+esc(p.project):''}</td><td>${esc(p.route||'')}</td><td>${MONEY(p.v)}</td></tr>`).join('')}</tbody></table></div>`}

/* ── right: the same fee by km — every route, one point per earlier trip ── */
function lorrySpec(row){const L=window.BMLorry;let p=null;try{p=L?L.parse([row.tonnage,row.lengthFt,feeName(row)].filter(Boolean).join(' ')):null}catch(_){}
  const t=String(row.tonnage||'').trim()||(p&&p.tonnes?p.tonnes+'T':''),f=String(row.lengthFt||'').trim()||(p&&p.feet?p.feet+'FT':'');
  return {tonnage:t,lengthFt:f,known:!!(t||f||String(row.container||'').trim()),label:p&&p.known?p.label:[t,f].filter(Boolean).join(' ')}}
function kmQuery(){const row=curRow();if(!row)return null;const m=doc().meta||{};
  const us=Object.values(row.bids||{}).filter(b=>b&&!b.notApplicable&&String(b.rate??'').trim()).map(b=>String(b.uom||'').trim().toUpperCase()).filter(Boolean);
  const uom=us.sort((a,b)=>us.filter(x=>x===b).length-us.filter(x=>x===a).length)[0]||'';const sp=lorrySpec(row);
  return '/api/quotation-history?'+new URLSearchParams({fee:feeName(row),origin:String(m.origin||'').trim(),destination:String(m.destination||'').trim(),supplier:'',uom,
    tonnage:sp.tonnage,lengthFt:sp.lengthFt,container:row.container||'',docId:doc().id||'',reviews:'1',limit:'120'})}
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
  const fine=x=>x&&!x.related&&(x.comparable||x.otherRoute||ok.includes(x.miss||''))&&Number(x.km)>0&&Number(x.net)>0&&/^\d{4}-\d{2}-\d{2}/.test(x.date||'');
  const seen=new Set(),out=[];
  for(const x of all){if(!fine(x))continue;const k=[x.invoice,x.date,normSup(x.supplier),Number(x.net).toFixed(2),Number(x.km).toFixed(1)].join('|');if(seen.has(k))continue;seen.add(k);
    const trips=Number(x.trips)>0?Number(x.trips):1;
    out.push({km:Number(x.km),v:Number(x.net)/trips,trips,perKm:Number(x.net)/trips/Number(x.km),date:x.date,sup:x.supplier||'',inv:x.kind!=='quote',ref:x.invoice&&x.invoice!=='Not stated'?x.invoice:'',
      route:[x.origin,x.destination].filter(Boolean).join(' → '),same:!x.otherRoute,label:x.kmLabel||'',checked:!!x.comparable,size:sizeOf(x),
      id:x.id||'',source:x.source||'',project:x.project||'',fee:x.fee||'',net:Number(x.net)||null,qty:Number(x.quantity)||null})}
  return out}
function kmModel(){const d=S.kmData;const row=curRow();if(!row||!d)return null;
  const list=sups();const known=d.routeKm||null;
  const mine=list.map(s=>({s,m:api.measure?api.measure(S.row,s.id,known):null})).filter(x=>x.m);
  const transport=d.scope==='TRANSPORT'||mine.some(x=>x.m.transport);
  const by=new Map(list.map(s=>[normSup(s.name),s]));
  const match=name=>{const k=normSup(name);let s=by.get(k);if(!s)for(const [kk,v] of by)if(kk&&k&&(kk.includes(k)||k.includes(kk))&&Math.min(kk.length,k.length)>=4){s=v;break}return s||null};
  const cut=periodCut();
  const raw=kmPoints().map(p=>({...p,own:match(p.sup)}));
  const pts=raw.filter(p=>keepKind(p)&&(!cut||p.date>=cut)).filter(p=>p.own?!S.hide.has(p.own.id):S.kmOthers);
  const job=mine.find(x=>x.m.km>0)?.m||null;
  // 1C72: a quote per LCL / CBM / tonne is not the price of a trip — it is shown, never set against trips per km
  const now=mine.filter(x=>x.m.km>0&&x.m.net!=null&&x.m.net>0&&!S.hide.has(x.s.id)).map(x=>{const u=cell(row,x.s).uom||'';
    return {s:x.s,km:x.m.km,trips:x.m.trips||1,v:x.m.net/(x.m.trips||1),perKm:x.m.net/(x.m.trips||1)/x.m.km,uom:u,notTrip:!!u&&!TRIP_UOM.test(u)}});
  // 1C72: the typical rate is the market's — every supplier's trips of these dates and kinds, whichever are hidden
  const base=raw.filter(p=>keepKind(p)&&(!cut||p.date>=cut));
  const fit=fitLine(base,job&&job.km);
  const counts=new Map();for(const p of raw){if(!keepKind(p)||(cut&&p.date<cut))continue;const k=p.own?p.own.id:'~other';counts.set(k,(counts.get(k)||0)+1)}
  return {pts,base,now,fit,transport,job,routes:new Set(base.map(p=>p.route)).size,all:raw.length,counts,spec:lorrySpec(row)}}
function kmBody(row,v){
  const M=S.kmData&&!S.kmErr?kmModel():null;const list=sups();const B=M&&M.transport?benchOf(M):null;
  const chips=`<div class="ja-sups" role="group" aria-label="Suppliers">${list.map(s=>`<button type="button" data-ja-sup="${esc(s.id)}" data-k="${esc(s.id)}" aria-pressed="${!S.hide.has(s.id)}"><i style="background:${s.color}"></i>${esc(s.name)}<small>${M?(M.counts.get(s.id)||0):''}</small></button>`).join('')}${M&&M.counts.get('~other')?`<button type="button" data-ja-sup="~kmother" data-k="~other" aria-pressed="${S.kmOthers}"><i style="background:${OTHER[dark()?'dark':'light']}"></i>Other suppliers<small>${M.counts.get('~other')}</small></button>`:''}${nowChip()}</div>`;
  const filters=`<div class="ja-filters">${periodSeg()}${kindSeg()}</div>`;
  let chart,below='';
  if(S.kmData===null)chart='<div class="ja-plot ja-wait">Measuring the earlier trips by km…</div>';
  else if(S.kmErr)chart=`<div class="ja-plot ja-wait bad">${esc(S.kmErr)}</div>`;
  else if(M&&!M.transport)chart=`<div class="ja-plot ja-wait">Per km is for lorry and transport fees — ${esc(feeName(row))} does not depend on the distance.</div>`;
  else if(S.table)chart=kmTableView(M,v==='km'?B:null);
  else if(v==='km'){const n=benchRows(M,B).length;chart=`<div class="ja-plot bench" data-plot="km" style="height:${Math.round(n*40+52)}px"></div>`;below=benchLegend()}
  else{chart='<div class="ja-plot" data-plot="dist"></div>';
        // the chips above name the suppliers in their colours — the legend keeps to the marks (one line)
    if(M&&(M.pts.length||M.now.length))below=legendHtml(S.kmOthers&&M.counts.get('~other')?[{key:'~other',name:'Other suppliers',color:OTHER[dark()?'dark':'light']}]:[],!!M.fit)}
  return `${filters}${chips}${M&&M.transport&&!S.table?kmHead(M,B):''}${chart}${below}${M&&M.transport?kmStatsHtml(M,v,B)+kmCaption(M,v,B):''}`}

/* ── Per km (1C72): each supplier's rate per km against the usual rate for a trip of this distance — a row each on one
   RM / km scale, nothing to read off a scatter. The top row is the market: every supplier's trips of about this distance
   (within ±30 % of this job's km — ±50 % when that finds fewer than 3 — and every trip on this route), the middle half a
   bar, the lowest to the highest a thin line, the median a tick. The dashed line through every row is the typical rate
   (the same "typical" as the table under it and the dashed line By distance). A supplier's row: its earlier trips of
   that distance (○ quote, ● invoice), ◆ this job; on the right this job's rate and how far it is from the typical. ── */
const quant=(a,p)=>{const s=[...a].sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*p,lo=Math.floor(i);return s[lo]+(s[Math.min(s.length-1,lo+1)]-s[lo])*(i-lo)};
function benchOf(M){const jk=M.job?M.job.km:0;const base=M.base;let band=null;
  if(jk>0)for(const f of [.3,.5]){const b=base.filter(p=>p.same||Math.abs(p.km-jk)<=jk*f);if(b.length>=3||(f===.5&&b.length)){band={pts:b,f};break}}
  if(!band)band={pts:base,f:0,all:true};
  const per=band.pts.map(p=>p.perKm),km=band.pts.map(p=>p.km);
  const typ=M.fit&&jk>0?M.fit.at(jk)/jk:median(per);
  const inBand=p=>!!band.all||p.same||Math.abs(p.km-jk)<=jk*band.f;
  return {...band,inBand,n:per.length,lo:km.length?Math.min(...km):null,hi:km.length?Math.max(...km):null,min:per.length?Math.min(...per):null,max:per.length?Math.max(...per):null,
    q1:quant(per,.25),q3:quant(per,.75),med:median(per),typ:typ>0?typ:null,jk}}
/** the rows of Per km: the market, each supplier of this job shown (with trips of this distance or a price now), the others */
function benchRows(M,B){const nowBy=new Map((S.show.now?M.now:[]).map(n=>[n.s.id,n]));const rows=[{key:'~mkt',market:true}];
  for(const s of sups()){if(S.hide.has(s.id))continue;const trips=M.base.filter(p=>p.own&&p.own.id===s.id&&B.inBand(p));if(trips.length||nowBy.has(s.id))rows.push({key:s.id,s,trips,now:nowBy.get(s.id)||null})}
  const oth=S.kmOthers?M.base.filter(p=>!p.own&&B.inBand(p)):[];if(oth.length)rows.push({key:'~other',other:true,trips:oth});
  return rows}
const pctOff=(a,b)=>a>0&&b>0?(a-b)/b*100:null;
const offWords=(p,word)=>p==null?'':Math.abs(p)<0.5?`≈ ${word}`:`${p>0?'▲':'▼'} ${Math.abs(p).toFixed(1)}% ${p>0?'above':'below'} ${word}`;
function plotBench(W,H){const M=kmModel();if(!M)return {html:'',hits:[]};const B=benchOf(M);const rows=benchRows(M,B);
  if(!B.n&&!rows.some(r=>r.now&&!r.now.notTrip))return {html:`<div class="ja-wait">${M.all?'No earlier trip for these filters.':'No earlier trip of this fee with a km yet — Per km fills as trips are invoiced or quoted.'}</div>`,hits:[]};
  const narrow=W<470,L=narrow?112:156,R=narrow?10:118,pt=28,pb=24;const ih=Math.max(40,H-pt-pb),rh=ih/rows.length;const iw=Math.max(60,W-L-R);
  const vals=[...B.pts.map(p=>p.perKm),...rows.filter(r=>r.now&&!r.now.notTrip).map(r=>r.now.perKm),...rows.flatMap(r=>(r.trips||[]).map(p=>p.perKm)),B.typ].filter(x=>x>0);
  let lo=Math.min(...vals),hi=Math.max(...vals);if(!(hi>lo)){lo=lo*.8;hi=hi*1.2||1}const pad=(hi-lo)*.06;lo=Math.max(0,lo-pad);hi+=pad;
  const step=niceStep(hi-lo,Math.max(2,Math.min(6,Math.floor(iw/78))));lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
  const X=v=>L+(v-lo)/(hi-lo)*iw,Yr=i=>pt+rh*(i+.5);const tick=v=>step<1?v.toFixed(step<.1?2:1):Math.round(v).toLocaleString('en-MY');
  const fit=(t,max)=>t.length>max?t.slice(0,max-1)+'…':t;const nameMax=Math.max(8,Math.floor((L-26)/7));
  let g='';rows.forEach((r,i)=>{if(i%2===0)g+=`<rect class="ja-rowbg" x="0" y="${(pt+rh*i).toFixed(1)}" width="${W}" height="${rh.toFixed(1)}"/>`});
  g+=`<g class="ja-grid">`;for(let v=lo;v<=hi+step*.01;v+=step)g+=`<line x1="${X(v).toFixed(1)}" x2="${X(v).toFixed(1)}" y1="${pt}" y2="${pt+ih}"/>`;g+='</g>';
  for(let v=lo,i=0;v<=hi+step*.01;v+=step,i++)g+=`<text class="ja-ax" x="${X(v).toFixed(1)}" y="${pt+ih+16}" text-anchor="middle">${tick(v)}</text>`;
  g+=`<text class="ja-unit" x="8" y="${pt+ih+16}">RM / km</text>`;
  if(!narrow)g+=`<text class="ja-unit" x="${W-6}" y="${pt-14}" text-anchor="end">This job</text>`;
  const hits=[];let marks='';const grey=OTHER[dark()?'dark':'light'];
  rows.forEach((r,i)=>{const y=Yr(i);
    if(r.market){g+=`<text class="ja-bl" x="8" y="${(y-2).toFixed(1)}">All suppliers</text><text class="ja-bs" x="8" y="${(y+11).toFixed(1)}">${B.n?`${B.n} trip${B.n===1?'':'s'}${narrow?'':` · ${B.all?'every distance':`${fmtKm(B.lo)}${B.hi-B.lo>=1?'–'+fmtKm(B.hi):''} km`}`}`:'no trip at this distance'}</text>`;
      if(B.n){g+=`<line class="ja-mk-w" x1="${X(B.min).toFixed(1)}" x2="${X(B.max).toFixed(1)}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}"/>`
        +`<line class="ja-mk-w" x1="${X(B.min).toFixed(1)}" x2="${X(B.min).toFixed(1)}" y1="${(y-5).toFixed(1)}" y2="${(y+5).toFixed(1)}"/><line class="ja-mk-w" x1="${X(B.max).toFixed(1)}" x2="${X(B.max).toFixed(1)}" y1="${(y-5).toFixed(1)}" y2="${(y+5).toFixed(1)}"/>`
        +`<rect class="ja-mk-box" x="${X(B.q1).toFixed(1)}" y="${(y-8).toFixed(1)}" width="${Math.max(3,X(B.q3)-X(B.q1)).toFixed(1)}" height="16" rx="4"><title>The middle half of ${B.n} trips: RM ${MONEY(B.q1)} – ${MONEY(B.q3)} / km</title></rect>`
        +`<line class="ja-mk-med" x1="${X(B.med).toFixed(1)}" x2="${X(B.med).toFixed(1)}" y1="${(y-10).toFixed(1)}" y2="${(y+10).toFixed(1)}"><title>Median RM ${MONEY(B.med)} / km</title></line>`}
      if(!narrow&&B.typ)g+=`<text class="ja-bv" x="${W-10}" y="${(y-2).toFixed(1)}" text-anchor="end">${MONEY(B.typ)}</text><text class="ja-bs" x="${W-10}" y="${(y+11).toFixed(1)}" text-anchor="end">typical / km</text>`;
      return}
    const k=r.other?'~other':r.s.id,c=r.other?grey:r.s.color,name=r.other?'Other suppliers':r.s.name;
    g+=`<g data-k="${esc(k)}"><circle cx="13" cy="${(y-6).toFixed(1)}" r="4.5" style="fill:${c}"/><text class="ja-bl" x="23" y="${(y-2).toFixed(1)}">${esc(fit(name,nameMax))}<title>${esc(name)}</title></text><text class="ja-bs" x="23" y="${(y+11).toFixed(1)}">${r.trips.length?`${r.trips.length} earlier trip${r.trips.length===1?'':'s'}`:'no earlier trip here'}</text></g>`;
    const ts=r.trips.slice().sort((a,b)=>a.perKm-b.perKm);
    if(ts.length>1)marks+=`<line class="ja-rng" data-k="${esc(k)}" x1="${X(ts[0].perKm).toFixed(1)}" x2="${X(ts[ts.length-1].perKm).toFixed(1)}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" style="stroke:${c}"/>`;
    // trips at the same rate side by side, not on top of each other
    const lanes=[0,-6,6,-11,11].filter(o=>Math.abs(o)<rh/2-5),last=new Map();
    for(const p of ts){const x=X(p.perKm);let off=0;for(const o of lanes){if(!(last.get(o)>x-8)){off=o;break}off=o}last.set(off,x);const yy=y+off;
      marks+=p.inv?`<circle class="ja-pt inv${r.other?' other':''}" data-k="${esc(k)}" cx="${x.toFixed(1)}" cy="${yy.toFixed(1)}" r="4.5" style="fill:${c}"/>`:`<circle class="ja-pt q${r.other?' other':''}" data-k="${esc(k)}" cx="${x.toFixed(1)}" cy="${yy.toFixed(1)}" r="4.2" style="stroke:${c}"/>`;
      hits.push({key:hitKey(k,p),k,row:i,x,y:yy,c,s:p.own?p.own.name:p.sup||'Supplier not recorded',sup:p.sup,kind:p.inv?'Invoice':'Quote',inv:p.inv,ref:p.ref,date:p.date,route:p.route,km:p.km,v:p.v,trips:p.trips,perKm:p.perKm,
        kmLabel:p.label,same:p.same,eq:p.size,id:p.id,source:p.source,project:p.project,fee:p.fee,net:p.net,qty:p.qty,uom:'TRIP',nowPerKm:r.now&&!r.now.notTrip?r.now.perKm:null})}
    if(r.now&&!r.now.notTrip){const n=r.now,x=X(n.perKm);marks+=`<path class="ja-pt now bnow" data-k="${esc(k)}" d="M${x.toFixed(1)},${(y-9).toFixed(1)} L${(x+9).toFixed(1)},${y.toFixed(1)} L${x.toFixed(1)},${(y+9).toFixed(1)} L${(x-9).toFixed(1)},${y.toFixed(1)} Z" style="fill:${c}"/>`;
      hits.push({key:n.s.id+'|now',k,row:i,x,y,c,s:n.s.name,sup:n.s.name,kind:'This job',now:true,ref:doc().quotationNumber||'',date:api.today(),route:[doc().meta?.origin,doc().meta?.destination].filter(Boolean).join(' → '),
        km:n.km,v:n.v,trips:n.trips,perKm:n.perKm,kmLabel:M.job?.label||'',same:true,project:doc().meta?.project||'',uom:'TRIP'})}
    if(!narrow){if(r.now&&r.now.notTrip)g+=`<g data-k="${esc(k)}"><text class="ja-bv" x="${W-10}" y="${(y-2).toFixed(1)}" text-anchor="end">per ${esc(r.now.uom)}</text><text class="ja-bs" x="${W-10}" y="${(y+11).toFixed(1)}" text-anchor="end">not a trip price</text></g>`;
      else if(r.now){const off=pctOff(r.now.perKm,B.typ);g+=`<g data-k="${esc(k)}"><text class="ja-bv" x="${W-10}" y="${(y-2).toFixed(1)}" text-anchor="end">◆ ${MONEY(r.now.perKm)}</text>${off!=null?`<text class="ja-bd ${Math.abs(off)<0.5?'same':off>0?'up':'down'}" x="${W-10}" y="${(y+11).toFixed(1)}" text-anchor="end">${Math.abs(off)<0.5?'≈ typical':`${off>0?'▲ +':'▼ −'}${Math.abs(off).toFixed(1)}% vs typical`}</text>`:''}</g>`}
      else g+=`<text class="ja-bs" x="${W-10}" y="${(y+4).toFixed(1)}" text-anchor="end">—</text>`}});
  if(B.typ){const x=X(B.typ);marks=`<line class="ja-fit ja-typ" x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${pt-4}" y2="${pt+ih}"/><text class="ja-typ-l" x="${Math.min(L+iw-4,Math.max(L+4,x)).toFixed(1)}" y="${pt-10}" text-anchor="${x>L+iw-60?'end':x<L+60?'start':'middle'}">Typical ${MONEY(B.typ)} / km</text>`+marks}
  return {html:svgWrap(W,H,pt,ih,g,marks,`Rate per km: ${B.n} trips of about this distance and this job`),hits,tip:tipHtml}}
function benchLegend(){return `<div class="ja-legend">${showQ()?'<span><svg width="12" height="12" aria-hidden="true"><circle class="q" cx="6" cy="6" r="4"/></svg>Quote</span>':''}${showI()?'<span><svg width="12" height="12" aria-hidden="true"><circle class="inv" cx="6" cy="6" r="4.5"/></svg>Invoice (checked)</span>':''}${S.show.now?'<span><svg width="12" height="12" aria-hidden="true"><path class="now" d="M6 .5 11.5 6 6 11.5 .5 6Z"/></svg>This job</span>':''}<span><svg width="22" height="12" aria-hidden="true"><rect class="ja-mk-box" x="1" y="2" width="20" height="8" rx="2.5"/></svg>Middle half of the trips</span><span><svg width="12" height="14" aria-hidden="true"><path class="ja-fit" d="M6 0 V14" style="stroke-dasharray:3 2.5"/></svg>Typical rate</span></div>`}
/** one line above the chart: the lowest rate per km of this job and how far it is from the typical */
function kmHead(M,B){const now=M.now.filter(n=>n.perKm>0&&!n.notTrip);if(!M.job)return '';if(!now.length)return '';
  const low=now.slice().sort((a,b)=>a.perKm-b.perKm)[0];const off=pctOff(low.perKm,B&&B.typ);
  const cls=off==null||Math.abs(off)<0.5?'same':off>0?'up':'down';
  return `<p class="ja-insight">Lowest for this job: <i class="ja-key" style="background:${low.s.color}"></i><b>${esc(low.s.name)}</b> RM ${MONEY(low.perKm)} / km${off!=null&&B.typ?` — <span class="${cls}">${Math.abs(off)<0.5?'about the typical':`${Math.abs(off).toFixed(1)}% ${off>0?'above':'below'} the typical`}</span> RM ${MONEY(B.typ)} / km for ${fmtKm(M.job.km)} km`:''}</p>`}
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
  const typRow=typKm&&j?`<tr class="ja-typ"><th scope="row"><svg width="20" height="10" aria-hidden="true" class="ja-fitsvg"><path class="ja-fit" d="M1 5 H19"/></svg>Typical at ${fmtKm(j.km)} km<small>${M.fit?`${M.fit.n} trip${M.fit.n===1?'':'s'}${(M.fit.routes??M.routes)>1?` · ${M.fit.routes??M.routes} routes`:''}`:`${B.n} trips`}</small></th><td><b>${MONEY(typKm)}</b><small>RM ${short(typ)} / trip</small></td><td></td><td></td><td></td></tr>`:'';
  if(!rows&&!typRow)return '';
  return `<div class="ja-stats"><table><thead><tr><th scope="col">Supplier</th><th scope="col">This job · RM / km</th><th scope="col">Last quote · RM / km</th><th scope="col">Last invoice · RM / km</th><th scope="col">vs typical</th></tr></thead><tbody>${rows}${typRow}</tbody></table></div>`}
function kmCaption(M,v,B){const j=M.job;const bits=[];
  bits.push(j?`This job <b>${fmtKm(j.km)} km</b>${j.trips>1?` × ${fmtQty(j.trips)} trips`:''} — ${esc(j.label||'road distance')}`:'<span class="warn">This job’s km is not known — pick Origin and Destination from the suggestions in the job header</span>');
  bits.push(M.spec.known?`lorry <b>${esc(M.spec.label)}</b> — only this size compared`:'<span class="warn">no lorry size on this fee — every size is shown; write it (e.g. 20ft, 10T) to compare the same lorry</span>');
  if(v==='km'&&B&&B.n)bits.push(B.all?'compared with trips of every distance (none near this one)':`compared with trips of ${fmtKm(B.lo)}${B.hi-B.lo>=1?'–'+fmtKm(B.hi):''} km (this route and ±${Math.round(B.f*100)}% of the km)`);
  if(M.fit&&!(v==='km'&&M.fit.kind==='near'))bits.push(`typical: ${fitWords(M.fit)}`);   // Per km: the trips it is the median of are said just before
  else if(!M.pts.length)bits.push(M.all?'no earlier trip for these filters':'no earlier trip of this fee with a km yet');
  return `<p class="ja-cap">${bits.join(' · ')}</p>`}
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
      kmLabel:p.label,same:p.same,eq:p.size,id:p.id,source:p.source,project:p.project,fee:p.fee,net:p.net,qty:p.qty,uom:'TRIP',nowPerKm:p.own?nowBy.get(p.own.id)?.perKm:null})}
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
       :`<div class="big"><span>RM ${MONEY(h.v)}</span><span>per ${esc(String(h.uom||'unit').toLowerCase())}</span></div>${h.route&&S.any?`<div><span>${esc(h.route)}</span></div>`:''}`}
   <div class="hint">${h.now?'This job’s quote — click for the details':'Click for the details'}</div>`}
/** where a point can be opened: the job it was quoted in, the invoice's review, or the invoice in Journey (a new tab) */
function linksOf(h){const out=[];const id=String(h.id||'');
  let m=/^Q([a-f0-9-]{36}):/i.exec(id);if(m&&m[1]!==doc().id)out.push({href:'index.html#open=quotation:'+m[1],label:`Open ${h.ref||'the job'}`});
  m=/^R([a-f0-9-]{36}):/i.exec(id);if(m)out.push({href:'index.html#open=verification:'+m[1],label:'Open the invoice check'});
  if(h.inv&&h.ref&&!m)out.push({href:'index.html?journeyInvoice='+encodeURIComponent(h.ref),label:'Show the invoice in Journey'});
  return out}
function popHtml(h,plot){const rows=[];const u=String(h.uom||'unit').toLowerCase();const row=curRow();
  if(isKm(plot)){rows.push(['Distance',`${fmtKm(h.km)} km${h.trips>1?` · ${fmtQty(h.trips)} trips`:''}`]);
    rows.push(['Per trip',`<b>RM ${MONEY(h.v)}</b>`]);rows.push(['Per km',`<b>RM ${MONEY(h.perKm)}</b>`])}
  else{rows.push([`Per ${esc(u)}`,`<b>RM ${MONEY(h.v)}</b>`]);
    if(h.qty>1&&h.net>0)rows.push(['Billed',`${fmtQty(h.qty)} × ${MONEY(h.v)} = RM ${MONEY(h.net)}`])}
  if(h.route)rows.push(['Route',esc(h.route)+(h.same===false?' <small>another route</small>':'')]);
  // an invoice from AI Verification carries the job it was checked against (Q-75), not a project number
  if(h.project)rows.push([/^R[a-f0-9-]{36}:/i.test(String(h.id||''))?'Job':'Project',esc(h.project)]);
  if(h.eq)rows.push([isKm(plot)?'Lorry':'Equipment',esc(h.eq)]);
  if(h.fee&&row&&normFee(h.fee)!==normFee(feeName(row)))rows.push(['Written as',esc(h.fee)]);
  // where it came from — not when the header says it already ("QUOTE · Q-74"); a quote the job chose says so
  let from=h.label||(isKm(plot)?h.source:'');
  if(from&&h.ref&&/^Quotation\b/i.test(from)&&from.includes(h.ref))from=/·\s*selected/i.test(from)?`Chosen in ${h.ref}`:'';
  if(from&&!h.now)rows.push(['From',esc(from)]);
  if(!h.now&&h.sup&&normSup(h.sup)!==normSup(h.s))rows.push(['Named',esc(h.sup)]);
  // against this job's quote of the same supplier
  const cmp=h.now?'':isKm(plot)?(h.nowPerKm>0&&h.perKm>0?`RM ${MONEY(h.nowPerKm)} / km ${chg(h.nowPerKm,h.perKm)} <small>vs this</small>`:'')
    :(h.nowV>0?`RM ${MONEY(h.nowV)} ${chg(h.nowV,h.v)} <small>vs this</small>`:'');
  if(cmp)rows.push(['This job',cmp]);
  const links=linksOf(h);
  return `<header><i style="background:${h.c}"></i><div><b>${esc(h.s)}</b><span><em class="k ${kindCls(h)}">${esc(h.kind)}</em>${fmtDate(h.date)}${h.ref?' · '+esc(h.ref):''}</span></div><button type="button" class="ja-pop-x" data-ja="pop-close" aria-label="Close the details">×</button></header>
   <dl>${rows.map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>${isKm(plot)&&h.kmLabel?`<p class="ja-pop-note">${esc(h.kmLabel)}</p>`:''}${links.length?`<footer>${links.map(l=>`<a href="${esc(l.href)}" target="_blank" rel="noopener">${esc(l.label)} <span aria-hidden="true">↗</span></a>`).join('')}</footer>`:''}`}
function placeIn(el,h,box,gap){const bw=box.clientWidth,bh=box.clientHeight,w=el.offsetWidth,ht=el.offsetHeight;
  let left=h.x+gap;if(left+w>bw-4)left=h.x-w-gap;if(left<4)left=Math.max(4,Math.min(bw-w-4,h.x-w/2));
  let top=h.y-ht/2;top=Math.max(4,Math.min(bh-ht-4,top));el.style.left=left+'px';el.style.top=top+'px'}
/** the card lives in the chart's card (.ja-right), not in the chart: below a short chart it may reach over the legend
 *  rather than scroll inside itself with its links out of sight */
const popHost=box=>box.closest('.ja-right')||box;
const popOf=box=>popHost(box).querySelector('.ja-pop');
const plotOfPop=p=>p?(p.closest('.ja-right')?.querySelector('.ja-plot[data-plot]')||p.closest('.ja-plot')):null;
function placeCard(el,h,box,gap){const host=popHost(box),bx=host===box?0:box.offsetLeft,by=host===box?0:box.offsetTop;
  const bw=box.clientWidth,w=el.offsetWidth,ht=el.offsetHeight,room=(host===box?box.clientHeight:host.scrollHeight-by)-4;
  let left=h.x+gap;if(left+w>bw-4)left=h.x-w-gap;if(left<4)left=Math.max(4,Math.min(bw-w-4,h.x-w/2));
  let top=h.y-ht/2;top=Math.max(4,Math.min(room-ht,top));el.style.left=(bx+left)+'px';el.style.top=(by+top)+'px'}
function closePop(box){if(!box)return false;const p=popOf(box);const ring=box.querySelector('.ja-selring');if(ring)ring.classList.remove('on');S.sel=null;if(!p)return false;p.remove();return true}
function openPop(box,plot,h,quiet){if(!box||!h)return;let p=popOf(box);if(!p){p=document.createElement('div');p.className='ja-pop';p.setAttribute('role','dialog');p.setAttribute('aria-label','The point’s details');popHost(box).append(p)}
  // a narrow chart (a phone): the card is a sheet at the bottom of the screen — inside the chart it would cover all of
  // it and its links would be out of reach
  const sheet=box.clientWidth<520;p.classList.toggle('sheet',sheet);p.innerHTML=popHtml(h,plot);
  if(sheet){p.style.maxHeight=p.style.left=p.style.top=''}
  else{const host=popHost(box);p.style.maxHeight=Math.max(160,(host===box?box.clientHeight:host.scrollHeight-box.offsetTop)-8)+'px';placeCard(p,h,box,18)}
  const ring=box.querySelector('.ja-selring');if(ring){ring.setAttribute('cx',h.x);ring.setAttribute('cy',h.y);ring.classList.add('on')}
  const tip=box.querySelector('.ja-tip');if(tip)tip.classList.remove('on');
  S.sel={plot,key:h.key};if(!quiet)p.querySelector('.ja-pop-x')?.focus({preventScroll:true})}
/** the other suppliers fade while one is pointed at (a point, its chip, its row in the table) */
function focusK(k){document.querySelectorAll('#jaPage .ja-svg').forEach(svg=>{svg.classList.toggle('focus',!!k);svg.querySelectorAll('[data-k]').forEach(e=>e.classList.toggle('hl',!!k&&e.dataset.k===k))})}

/* the chart is drawn at the size of its box (crisp, and the page fits one screen) */
function drawPlots(){if(!S.open)return;
  for(const [plot,fn] of [['time',plotTime],['km',plotBench],['dist',plotKm]]){const box=document.querySelector(`#jaPage [data-plot="${plot}"]`);if(!box)continue;
    const W=Math.floor(box.clientWidth),H=Math.floor(box.clientHeight);if(W<80||H<60)continue;
    const r=fn(W,H);box.innerHTML=r.html;box._hits=r.hits;wireChart(box,plot,r.hits,r.tip)}}
function wireChart(box,plot,hits,tip){const svg=box.querySelector('svg'),tp=box.querySelector('.ja-tip'),cross=box.querySelector('.ja-cross'),halo=box.querySelector('.ja-halo');
  if(!svg||!tp||!hits.length)return;
  const order=hits.map((h,i)=>i).sort((a,b)=>(hits[a].row??0)-(hits[b].row??0)||hits[a].x-hits[b].x||hits[a].y-hits[b].y);let cur=-1;
  const near=(x,y)=>{let best=-1,bd=1e9;hits.forEach((h,i)=>{const d=Math.hypot(h.x-x,(h.y-y)/1.3);if(d<bd){bd=d;best=i}});return bd<=26?best:-1};
  const show=(i,kb)=>{cur=i;const h=hits[i];
    if(!h){tp.classList.remove('on');cross.style.opacity=0;halo.classList.remove('on');svg.classList.remove('pt');focusK('');return}
    cross.setAttribute('x1',h.x);cross.setAttribute('x2',h.x);cross.style.opacity=.5;
    halo.setAttribute('cx',h.x);halo.setAttribute('cy',h.y);halo.style.color=h.c;halo.classList.add('on');svg.classList.add('pt');focusK(h.k);
    if(popOf(box)&&!kb){tp.classList.remove('on');return}
    tp.innerHTML=tip(h);tp.classList.add('on');placeIn(tp,h,box,12)};
  svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();const i=near(e.clientX-r.left,e.clientY-r.top);if(i!==cur)show(i)});
  svg.addEventListener('pointerleave',()=>show(-1));
  svg.addEventListener('click',e=>{const r=svg.getBoundingClientRect();const i=near(e.clientX-r.left,e.clientY-r.top);if(i<0){closePop(box);return}openPop(box,plot,hits[i],true)});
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
  box.scrollIntoView({block:'nearest',behavior:'smooth'});openPop(box,plot,h)}

function onClick(e){const b=e.target.closest('button,tr[data-ja-row]');if(!b||b.disabled)return;
  if(b.dataset.jaTick){e.stopPropagation();tick(b.dataset.row,b.dataset.jaTick);return}
  if(b.matches('tr[data-ja-row]')){pick(b.dataset.jaRow);return}
  if(b.dataset.ja==='close'){close();return}
  if(b.dataset.ja==='pop-close'){const box=plotOfPop(b);closePop(box);box?.querySelector('svg')?.focus({preventScroll:true});return}
  if(b.dataset.jaPick){pickPoint(b.dataset.jaPick,b.dataset.key);return}
  if(b.dataset.ja==='table'){S.table=!S.table;S.sel=null;paintRight();return}
  if(b.dataset.jaView){S.view=['km','dist'].includes(b.dataset.jaView)?b.dataset.jaView:'time';S.sel=null;try{localStorage.setItem('bm_ja_view',S.view)}catch(_){}paintRight();ensure();return}
  if(b.dataset.jaMode){S.mode=b.dataset.jaMode;paint();return}
  if(b.dataset.jaPeriod){S.period=b.dataset.jaPeriod;S.sel=null;try{localStorage.setItem('bm_ja_period',S.period)}catch(_){}paintRight();return}
  if(b.dataset.jaKind){S.kind=b.dataset.jaKind;S.sel=null;try{localStorage.setItem('bm_ja_kind',S.kind)}catch(_){}paintRight();return}   // 1C71: quotes · invoices · both
  if(b.dataset.jaRoute){S.any=b.dataset.jaRoute==='any';S.sel=null;paintRight();load();return}
  if(b.hasAttribute('data-ja-now')){S.show.now=!S.show.now;S.sel=null;paintRight();return}
  if(b.dataset.jaSup){const k=b.dataset.jaSup;if(k==='~other')S.others=!S.others;else if(k==='~kmother')S.kmOthers=!S.kmOthers;else S.hide.has(k)?S.hide.delete(k):S.hide.add(k);S.sel=null;paintRight();return}}
function onInput(e){const t=e.target;
  if(t.matches('[data-ja-qty]')){const v=Number(t.value);if(v>0&&v!==S.qty){S.qty=v;paintLeft();paintRight()}return}   // the change on blur repeats the input: no redraw under the next click
  if(t.matches('[data-ja-show]')&&e.type==='change'){S.show[t.dataset.jaShow]=t.checked;S.sel=null;paintRight()}}

document.addEventListener('keydown',e=>{if(S.open&&e.key==='Escape'&&!document.getElementById('jaPage')?.contains(document.activeElement)){e.preventDefault();close()}});
return {open,close,isOpen:()=>S.open,refresh:()=>{if(S.open){paintLeft();paintRight()}}}};
window.BMJobAnalysisInstall._test={fitLine,fitWords,axisNum};
})();
