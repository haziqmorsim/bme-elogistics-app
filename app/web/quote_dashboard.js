/* BoilerMech V1C·8 — Quotation › 03 Supplier cost comparison › Supplier dashboard.
   "Which supplier quotes what, fee by fee?" — a horizontal bar chart: every fee of the worksheet is a row (in sheet
   order, under its section), and inside the row there is one bar per supplier. Under it the same numbers as a table,
   above it one tile per supplier.

   model(rows, suppliers)   pure (also runs in Node for the tests): what is drawn, and nothing else
   bars(fee, shown, scale)  pure: the bars of one row
   render(host, data)       draws tiles + controls + bar chart + table into `host`; called after every change

   Reading the chart
     · a row = a fee (or a section); a bar = one supplier's line total (rate × qty) for it. The supplier's name stands in
       front of every bar and the amount behind it, so nothing has to be read off a colour or an axis.
     · a supplier who did not quote a fee has NO bar there ("not quoted" / "N/A") — never a zero.
     · the lowest quote of a fee is marked "lowest"; the others say how much dearer they are (+12%).
   Colours: the validated categorical palette already used for suppliers on the Packing List page (fixed order). */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.BMQuoteDash=api})(typeof self!=='undefined'?self:this,function(){
'use strict';
const PALETTE={light:['#257de0','#f47230','#00b894','#f2a600','#ee7fac','#008a17'],dark:['#338ced','#e76624','#00a888','#d28e05','#e24d8b','#0aac23']};
const MAX_SERIES=6;
const num=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
const sum=a=>a.reduce((s,v)=>s+v,0);

/* rows: [{no, id, name, section, cells:{supplierId:{price|null, na}}}], suppliers: [{id, name}] */
function model(rows,suppliers){
  rows=Array.isArray(rows)?rows:[];suppliers=Array.isArray(suppliers)?suppliers:[];
  // a supplier takes part once it has priced at least one fee; its colour slot is its place on the worksheet
  const active=suppliers.map((s,i)=>({id:s.id,name:String(s.name||'Supplier '+(i+1)),slot:i%MAX_SERIES,idx:i}))
    .filter(s=>rows.some(r=>num(r.cells&&r.cells[s.id]&&r.cells[s.id].price)!==null)).slice(0,MAX_SERIES);
  const ids=active.map(s=>s.id);
  const fees=rows.map((r,i)=>{
    const v={};let quoted=0;
    for(const id of ids){const c=(r.cells||{})[id]||{};const p=c.na?null:num(c.price);v[id]=p;if(p!==null)quoted++}
    const vals=ids.map(id=>v[id]).filter(x=>x!==null);
    const min=vals.length?Math.min(...vals):null,max=vals.length?Math.max(...vals):null;
    const low=vals.length>=2&&max-min>0.005?ids.filter(id=>v[id]!==null&&Math.abs(v[id]-min)<0.005):[];
    const pct={},diff={};for(const id of ids){pct[id]=v[id]!==null&&vals.length>=2&&min>0?(v[id]-min)/min*100:null;diff[id]=v[id]!==null&&vals.length>=2?v[id]-min:null}
    return {i,no:r.no==null?i+1:r.no,id:r.id,name:String(r.name||'Fee '+(i+1)),section:String(r.section||''),v,pct,diff,quoted,min,max,low,
            spread:vals.length>=2?max-min:null,spreadPct:vals.length>=2&&min>0?(max-min)/min*100:null,
            na:Object.fromEntries(ids.map(id=>[id,!!((r.cells||{})[id]||{}).na]))}});
  // sections: what each supplier quoted in the section, and how many of its fees that covers
  const secs=[];for(const f of fees){let s=secs[secs.length-1];if(!s||s.name!==f.section){s={i:secs.length,name:f.section,fees:[]};secs.push(s)}s.fees.push(f)}
  const sections=secs.map(s=>{const v={},n={};for(const id of ids){const q=s.fees.filter(f=>f.v[id]!==null);v[id]=q.length?sum(q.map(f=>f.v[id])):null;n[id]=q.length}
    const full=ids.filter(id=>n[id]===s.fees.length&&s.fees.length>0);const vals=full.map(id=>v[id]);const min=vals.length?Math.min(...vals):null,max=vals.length?Math.max(...vals):null;
    const pct={},diff={};for(const id of ids){const ok=v[id]!==null&&full.includes(id)&&full.length>=2;pct[id]=ok&&min>0?(v[id]-min)/min*100:null;diff[id]=ok?v[id]-min:null}
    return {i:s.i,no:s.i+1,name:s.name||'Fees',count:s.fees.length,v,n,pct,diff,quoted:ids.filter(id=>v[id]!==null).length,min,max,
            low:full.length>=2&&max-min>0.005?full.filter(id=>Math.abs(v[id]-min)<0.005):[],spread:full.length>=2?max-min:null,spreadPct:full.length>=2&&min>0?(max-min)/min*100:null}});
  // per supplier: everything quoted, the fees every supplier quoted (a fair total), and how often it is the lowest
  const common=fees.filter(f=>ids.length>=2&&f.quoted===ids.length);
  const compared=fees.filter(f=>f.quoted>=2);
  const sup=active.map(s=>({id:s.id,name:s.name,slot:s.slot,
    total:sum(fees.map(f=>f.v[s.id]||0)),count:fees.filter(f=>f.v[s.id]!==null).length,
    common:common.length?sum(common.map(f=>f.v[s.id])):null,
    lowest:compared.filter(f=>f.low.includes(s.id)).length,highest:compared.filter(f=>f.spread>0.005&&f.v[s.id]!==null&&Math.abs(f.v[s.id]-f.max)<0.005).length}));
  const cv=sup.filter(s=>s.common!==null).map(s=>s.common);
  return {suppliers:sup,fees,sections,commonCount:common.length,comparedCount:compared.length,feeCount:fees.length,
          bestCommon:cv.length>=2&&Math.max(...cv)-Math.min(...cv)>0.005?sup.find(s=>s.common===Math.min(...cv)).id:null}}

/* "nice" axis: 0 … a round top, 4–5 steps */
function ticks(max){
  if(!(max>0))return [0,1];
  const raw=max/4,p=Math.pow(10,Math.floor(Math.log10(raw))),m=raw/p,step=(m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)*p;
  const out=[];for(let v=0;v<max+step*0.999;v+=step)out.push(Math.round(v/step)*step);return out}
const compact=v=>{const a=Math.abs(v);return a>=1e6?(v/1e6).toFixed(a>=1e7?0:1).replace(/\.0$/,'')+'M':a>=1e4?Math.round(v/1e3)+'k':a>=1e3?(v/1e3).toFixed(1).replace(/\.0$/,'')+'k':String(Math.round(v*100)/100)};

/* ───────── drawing (browser only) ─────────
   A horizontal bar chart, fee by fee: every fee is a row; inside it one bar per supplier, the supplier's name in front
   of its bar and the amount behind it. Three scales:
     own   every fee on its own scale (default) — a RM 40 document fee is as readable as a RM 18,000 freight; the longest
           bar of a row is that fee's dearest quote. Bars always start at zero.
     rm    one RM scale for all rows — shows which fees carry the money.
     pct   percent above the lowest quote of the fee — the cheapest has no bar ("lowest").
   A fee a supplier did not quote has no bar ("not quoted" / "N/A"), never a zero-length one that reads as free. */
const STATE=new WeakMap();
function el(tag,attrs,text){const n=document.createElement(tag);if(attrs)for(const k in attrs){if(attrs[k]==null||attrs[k]===false)continue;if(k==='class')n.className=attrs[k];else n.setAttribute(k,attrs[k]===true?'':attrs[k])}if(text!=null)n.textContent=text;return n}
const theme=()=>document.documentElement.dataset.theme==='light'?'light':'dark';
const short=(t,n)=>{t=String(t||'');return t.length>n?t.slice(0,n-1).trimEnd()+'…':t};
const pctTxt=p=>p<0.05?'lowest':'+'+(p>=10?Math.round(p):p.toFixed(1))+'%';

function render(host,data){
  if(!host)return;
  let st=STATE.get(host);
  if(!st){st={group:'fee',scale:'own',off:new Set(),all:false,tall:false,sort:'sheet'};STATE.set(host,st)}
  st.data=data;draw(host,st)}

/* what the chart draws for one row: [{s, v, w (0..1 of the track), text, sub, low, part, none}] — pure, used by the tests */
function bars(f,shown,scale,top,opt){
  opt=opt||{};const vals=shown.map(s=>f.v[s.id]).filter(v=>v!==null&&v!==undefined);
  const own=vals.length?Math.max(...vals):0;
  return shown.map(s=>{const v=f.v[s.id],p=f.pct[s.id];
    if(v===null||v===undefined)return {s,v:null,w:0,none:true,text:f.na&&f.na[s.id]?'N/A':'not quoted',sub:'',low:false,part:false};
    const low=f.low.includes(s.id),part=!!(f.n&&f.count&&f.n[s.id]<f.count);
    let w=0;
    if(scale==='pct')w=p===null||!(top>0)?0:Math.max(0,p)/top;
    else if(scale==='rm')w=top>0?v/top:0;
    else w=own>0?v/own:0;
    return {s,v,w:Math.max(0,Math.min(1,w)),none:false,low,part,
            text:scale==='pct'?(p===null?'RM '+(opt.money?opt.money(v):v):pctTxt(p)):'RM '+(opt.money?opt.money(v):v),
            sub:scale==='pct'?(p===null?'only quote':'RM '+(opt.money?opt.money(v):v)):(low?'lowest':p!==null&&p>=0.05?pctTxt(p):'')+(part?` · ${f.n[s.id]} of ${f.count} fees`:'')}})}

function draw(host,st){
  const data=st.data,money=data.money||(v=>Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2}));
  const M=model(data.rows,data.suppliers),pal=PALETTE[theme()],col=s=>pal[s.slot];
  const keepY=host.querySelector('.qd-hb')?host.querySelector('.qd-hb').scrollTop:0;
  host.textContent='';host.classList.add('qd');
  const head=el('header',{class:'qd-head'});
  const hl=el('div');hl.append(el('span',{class:'qd-eyebrow'},'SUPPLIER DASHBOARD'),el('h3',null,'Fee by fee — who quotes what'),
    el('p',null,M.suppliers.length>=2?`Every fee of the worksheet is a row; inside it, one bar per supplier with the amount behind it — so the suppliers are compared fee against fee. A fee a supplier did not quote has no bar. Amounts are line totals (rate × quantity), before discount and SST.`
      :'Enter rates for at least two suppliers: the dashboard then compares them fee by fee.'));
  head.append(hl);host.append(head);
  if(M.suppliers.length<2||!M.feeCount){host.classList.add('qd-empty');return}
  host.classList.remove('qd-empty');
  const key=s=>{const i=el('i',{class:'qd-sw'});i.style.background=col(s);return i};

  // ── tiles: one per supplier (colour key + name; the value leads)
  const tiles=el('div',{class:'qd-tiles'});
  for(const s of M.suppliers){const t=el('div',{class:'qd-tile'+(M.bestCommon===s.id?' best':'')});
    const k=el('div',{class:'qd-key'});k.append(key(s),el('span',null,s.name));
    t.append(k,el('b',null,'RM '+money(s.total)),el('small',null,`${s.count} of ${M.feeCount} fees quoted`),
      el('small',null,M.comparedCount?`lowest on ${s.lowest} of ${M.comparedCount} compared fee${M.comparedCount===1?'':'s'}`:'nothing to compare yet'));
    if(M.commonCount)t.append(el('small',{class:'qd-common'},`RM ${money(s.common)} on the ${M.commonCount} fee${M.commonCount===1?'':'s'} everyone quoted${M.bestCommon===s.id?' — lowest':''}`));
    tiles.append(t)}
  host.append(tiles);

  // ── controls: one row above the chart
  const bar=el('div',{class:'qd-bar',role:'group','aria-label':'Chart options'});
  const seg=(label,k,opts)=>{const w=el('div',{class:'qd-seg'});w.append(el('span',null,label));for(const [v,t,tip] of opts){const b=el('button',{type:'button','aria-pressed':String(st[k]===v),title:tip},t);b.addEventListener('click',()=>{st[k]=v;draw(host,st)});w.append(b)}return w};
  bar.append(seg('Compare','group',[['fee','Each fee','One row per fee line'],['section','Each section','One row per cost section (what each supplier quoted in it)']]),
             seg('Bars','scale',[['own','Each fee on its own scale','The longest bar of a row is the dearest quote for that fee — small and big fees are equally readable'],['rm','One RM scale','Every bar on the same RM axis: shows which fees carry the money'],['pct','% above the lowest','How much dearer than the cheapest quote for the same fee (the cheapest has no bar)']]),
             seg('Order','sort',[['sheet','As on the worksheet'],['spread','Biggest difference first','The fees where the suppliers are furthest apart in RM']]));
  host.append(bar);

  const X=(st.group==='section'?M.sections:M.fees).slice();
  if(st.sort==='spread')X.sort((a,b)=>(b.spread||0)-(a.spread||0));
  const shown=M.suppliers.filter(s=>!st.off.has(s.id));
  // ── legend (always, ≥ 2 series): a click hides / shows a supplier
  const leg=el('div',{class:'qd-legend',role:'group','aria-label':'Suppliers shown'});
  for(const s of M.suppliers){const b=el('button',{type:'button','aria-pressed':String(!st.off.has(s.id)),title:(st.off.has(s.id)?'Show ':'Hide ')+s.name});
    b.append(key(s),el('span',null,s.name));b.addEventListener('click',()=>{if(st.off.has(s.id))st.off.delete(s.id);else if(shown.length>1)st.off.add(s.id);draw(host,st)});leg.append(b)}
  host.append(leg);

  // ── the chart
  let top=0;
  if(st.scale==='rm')for(const f of X)for(const s of shown){const v=f.v[s.id];if(v!==null&&v>top)top=v}
  if(st.scale==='pct')for(const f of X)for(const s of shown){const p=f.pct[s.id];if(p!==null&&p>top)top=p}
  const T=st.scale==='own'?null:ticks(top||1);if(T)top=T[T.length-1];
  const wrap=el('div',{class:'qd-chart'});host.append(wrap);
  if(T){const ax=el('div',{class:'qd-hax','aria-hidden':'true'});const trk=el('div',{class:'trk'});
    T.forEach((v,i)=>{const t=el('span',null,st.scale==='pct'?Math.round(v)+'%':(i?'':'RM ')+compact(v));t.style.left=(v/top*100)+'%';if(i===T.length-1)t.className='last';trk.append(t)});ax.append(el('span'),trk,el('span'));wrap.append(ax)}
  const cap=st.all?X.length:Math.min(X.length,12);
  const list=el('div',{class:'qd-hb'+(st.tall?' tall':''),role:'list','aria-label':`Bar chart: ${shown.map(s=>s.name).join(', ')} across ${X.length} ${st.group==='section'?'sections':'fees'}. Every bar is labelled with its amount; the table below lists the same numbers.`});
  if(T)list.style.setProperty('--qd-step',(100/(T.length-1))+'%');
  const tip=el('div',{class:'qd-tip',role:'status','aria-live':'polite',hidden:true});
  let lastSec=null;
  X.slice(0,cap).forEach((f,ri)=>{
    if(st.group==='fee'&&st.sort==='sheet'&&f.section!==lastSec){lastSec=f.section;if(f.section)list.append(el('div',{class:'qd-hsec'},f.section))}
    const B=bars(f,shown,st.scale,top,{money});
    const row=el('div',{class:'qd-hrow',role:'listitem',tabindex:0,'data-i':ri,
      'aria-label':(st.group==='fee'?'Fee '+f.no+', ':'Section ')+f.name+': '+B.map(b=>b.s.name+' '+(b.none?b.text:'RM '+money(b.v)+(b.low?' (lowest)':''))).join('; ')+(f.spread>0.005?`. Spread RM ${money(f.spread)}`:'')});
    const lab=el('div',{class:'qd-hlab'});
    if(st.group==='fee'){if(data.jump){const jb=el('button',{type:'button',class:'qd-jump',title:'Go to this fee on the worksheet',tabindex:-1},'#'+f.no);jb.addEventListener('click',ev=>{ev.stopPropagation();data.jump(f.id)});lab.append(jb)}else lab.append(el('span',{class:'no'},'#'+f.no))}
    lab.append(el('b',{title:f.name},f.name));
    lab.append(el('small',null,st.group==='section'?f.count+' fee'+(f.count===1?'':'s'):f.spread!==null&&f.spread>0.005?`spread RM ${money(f.spread)}${f.spreadPct!==null?` · ${f.spreadPct>=10?Math.round(f.spreadPct):f.spreadPct.toFixed(1)}%`:''}`:f.quoted>=2?'same price':f.quoted===1?'one quote only':'not quoted'));
    const box=el('div',{class:'qd-hbars'});
    for(const b of B){const line=el('div',{class:'qd-hbar'+(b.none?' none':'')+(b.low?' low':'')+(b.part?' part':'')});
      const trk=el('span',{class:'trk'});if(!b.none){const i=el('i');i.style.width=(b.w*100).toFixed(2)+'%';i.style.setProperty('--c',col(b.s));trk.append(i)}
      const val=el('span',{class:'val'});val.append(el('b',null,b.text));if(b.sub)val.append(el('small',null,b.sub));
      line.append(el('span',{class:'who',title:b.s.name},b.s.name),trk,val);box.append(line)}
    row.append(lab,box);list.append(row);
    // hover layer: one small read-out per bar, above its end — who, how much, and how far from the lowest quote
    box.querySelectorAll('.qd-hbar').forEach((line,k)=>{const bb=B[k];
      const show=()=>{tip.textContent='';tip.hidden=false;
        const h=el('div',{class:'qd-tip-r'});const sw=el('i');sw.style.background=col(bb.s);h.append(sw,el('b',null,bb.none?bb.text:'RM '+money(bb.v)),el('span',null,bb.s.name));tip.append(h);
        const lowS=f.low.length?M.suppliers.find(s=>s.id===f.low[0]):null,p=f.pct[bb.s.id];
        tip.append(el('div',{class:'qd-tip-s'},bb.none?(bb.text==='N/A'?'Marked not applicable on the worksheet':'No rate entered for this fee')
          :bb.low?`Lowest of ${f.quoted} quotes for this ${st.group==='section'?'section':'fee'}`
          :p!==null&&p>=0.05&&lowS?`${pctTxt(p)} · RM ${money(bb.v-f.min)} more than ${lowS.name}`
          :f.quoted>=2?'Same price as the lowest quote':'The only quote for this '+(st.group==='section'?'section':'fee')));
        if(bb.part)tip.append(el('div',{class:'qd-tip-s'},`Only ${f.n[bb.s.id]} of the ${f.count} fees of this section are quoted`));
        const wr=wrap.getBoundingClientRect(),lr=line.getBoundingClientRect(),tr=line.querySelector('.trk').getBoundingClientRect(),tw=tip.offsetWidth||220,th=tip.offsetHeight||52;
        const x=tr.left-wr.left+tr.width*(bb.none?0:bb.w);
        tip.style.left=Math.max(6,Math.min(wr.width-tw-6,x-tw/2))+'px';
        let y=lr.top-wr.top-th-6;if(y<4)y=lr.bottom-wr.top+6;tip.style.top=y+'px'};
      line.addEventListener('pointerenter',show);line.addEventListener('pointerleave',()=>{tip.hidden=true})});
    row.addEventListener('keydown',ev=>{
      if(ev.key==='ArrowDown'||ev.key==='ArrowUp'){ev.preventDefault();const all=[...list.querySelectorAll('.qd-hrow')],k=all.indexOf(row)+(ev.key==='ArrowDown'?1:-1);if(all[k])all[k].focus()}
      else if(ev.key==='Home'||ev.key==='End'){ev.preventDefault();const all=list.querySelectorAll('.qd-hrow');all[ev.key==='Home'?0:all.length-1].focus()}
      else if(ev.key==='Enter'&&st.group==='fee'&&data.jump){ev.preventDefault();data.jump(f.id)}
      else if(ev.key==='Escape')row.blur()})});
  wrap.append(list,tip);if(keepY)list.scrollTop=keepY;
  const foot=el('div',{class:'qd-foot'});
  if(X.length>12){const more=el('button',{type:'button',class:'qd-more'},st.all?'Show the first 12 only':`Show all ${X.length} ${st.group==='fee'?'fees':'sections'}`);more.addEventListener('click',()=>{st.all=!st.all;draw(host,st)});foot.append(more)}
  foot.append(el('p',{class:'qd-note'},st.scale==='own'?'Every row has its own scale: its longest bar is the dearest quote for that fee, so the bars of a row compare with each other, not with other rows. Choose “One RM scale” to see which fees carry the money.'
    :st.scale==='rm'?'One RM axis for every row. Small fees are short here — “Each fee on its own scale” makes them readable.'
    :'0% = the cheapest quote for that '+(st.group==='section'?'section (only suppliers who quoted every fee of the section are compared)':'fee')+'; a longer bar is dearer by that much. A fee needs at least two quotes to compare.'));
  if(st.group==='section')foot.append(el('p',{class:'qd-note'},'A hatched bar means the supplier quoted only part of the fees of that section — its subtotal is not comparable there.'));
  host.append(foot);

  // ── the table: every value of the chart, the lowest marked in words as well as in weight
  const tw=el('div',{class:'qd-tablewrap'});const tb=el('table',{class:'qd-table'});
  const thead=el('thead'),hr=el('tr');hr.append(el('th',null,st.group==='fee'?'#':''),el('th',null,st.group==='fee'?'Fee':'Section'));
  for(const s of M.suppliers){const th=el('th',{class:'n'});th.append(key(s),document.createTextNode(short(s.name,18)));hr.append(th)}
  hr.append(el('th',{class:'n'},'Spread'),el('th',null,'Lowest'));thead.append(hr);tb.append(thead);
  const body=el('tbody');
  for(const f of X.slice(0,cap)){const tr=el('tr');
    const noCell=el('td',{class:'no'});
    if(st.group==='fee'&&data.jump){const jb=el('button',{type:'button',class:'qd-jump',title:'Go to this fee on the worksheet'},String(f.no));jb.addEventListener('click',()=>data.jump(f.id));noCell.append(jb)}else noCell.textContent=st.group==='fee'?String(f.no):'';
    const name=el('td',{class:'fee'});name.append(el('b',null,f.name));if(st.group==='fee'&&f.section)name.append(el('small',null,f.section));else if(st.group==='section')name.append(el('small',null,f.count+' fee'+(f.count===1?'':'s')));
    tr.append(noCell,name);
    for(const s of M.suppliers){const v=f.v[s.id],low=f.low.includes(s.id);const td=el('td',{class:'n'+(low?' low':'')});
      if(v===null)td.append(el('span',{class:'none'},st.group==='fee'&&f.na&&f.na[s.id]?'N/A':'—'));
      else{td.append(el('b',null,money(v)));if(low)td.append(el('small',null,'lowest'));else if(f.pct[s.id]!==null&&f.pct[s.id]>=0.05)td.append(el('small',null,pctTxt(f.pct[s.id])));
        if(st.group==='section'&&f.n[s.id]<f.count)td.append(el('small',null,f.n[s.id]+' of '+f.count+' fees'))}
      tr.append(td)}
    tr.append(el('td',{class:'n'},f.spread!==null&&f.spread>0.005?money(f.spread)+(f.spreadPct!==null?` (${Math.round(f.spreadPct)}%)`:''):'—'),
              el('td',{class:'who'},f.low.length?f.low.map(id=>M.suppliers.find(s=>s.id===id).name).join(', '):f.quoted>=2?'same price':'—'));
    body.append(tr)}
  tb.append(body);
  if(st.group==='fee'){const tf=el('tfoot'),fr=el('tr');fr.append(el('td'),el('td',null,'Total of the fees quoted'));for(const s of M.suppliers)fr.append(el('td',{class:'n'},money(s.total)));fr.append(el('td'),el('td'));tf.append(fr);
    if(M.commonCount){const cr=el('tr');cr.append(el('td'),el('td',null,`The ${M.commonCount} fee${M.commonCount===1?'':'s'} everyone quoted`));for(const s of M.suppliers){const td=el('td',{class:'n'+(M.bestCommon===s.id?' low':'')});td.append(el('b',null,money(s.common)));if(M.bestCommon===s.id)td.append(el('small',null,'lowest'));cr.append(td)}cr.append(el('td'),el('td'));tf.append(cr)}
    tb.append(tf)}
  tw.append(tb);
  const det=el('details',{class:'qd-tbl'});if(st.table)det.open=true;det.addEventListener('toggle',()=>{st.table=det.open});
  det.append(el('summary',null,st.group==='fee'?'The same numbers as a table, fee by fee':'The same numbers as a table, section by section'),tw);host.append(det)}

return {model,render,bars,ticks,PALETTE,MAX_SERIES};
});
