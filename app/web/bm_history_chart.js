/* BoilerMech 1C36 — price-history graph of one route + lorry type, one supplier at a time.
   BMHistoryChart.mount(el, {data, current, onBand}) draws:
     supplier switcher (largest history first) · latest / lowest / median / highest · line chart over time
     (● invoiced = ACTUAL, ○ quoted = QUOTED, dashed = the rate in front of you now) · hover details · table view.
   data = GET /api/quotation-trips/history → {lorry, origin, destination, suppliers:[{supplier, points:[{date, rate, basis, ref, project, equipment, sameType, route, uom}], n, min, max, median, latest}]}
   current = {supplierName: rate} — the rates being compared now (shown as a dashed line and as a % against the latest).
   Self-contained (styles injected once), light and dark, used by the Request page and the quotation workbench. */
(function(root){
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rm=v=>v==null||!isFinite(v)?'—':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const rmShort=v=>Math.abs(v)>=10000?'RM '+(v/1000).toFixed(v%1000?1:0)+'k':'RM '+Math.round(v).toLocaleString('en-MY');
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmtDate=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?`${+m[3]} ${MONTHS[+m[2]-1]} ${m[1]}`:'no date'};
const norm=s=>String(s||'').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b/g,'').replace(/[^A-Z0-9]/g,'');
/* 1D45: one supplier under two spellings ("Orion", "ORION LOGISTICS SDN BHD"; "Quick2Go", "Quick 2 Go Logistic"), never two companies that begin alike ("Beta", "Betamax Logistics") */
const PLAIN_NAME=/^(?:LOGISTICS?|TRANSPORT(?:ATION)?|FREIGHT|FORWARD(?:ING|ERS?)|SERVICES?|EXPRESS|HAULAGE|SHIPPING|TRADING|GROUP|MALAYSIA|AGENC(?:Y|IES)|LINES?|MARINE|INTERNATIONAL|GLOBAL|HOLDINGS?|CARRIERS?|LORRY|TRUCKING|SPECIALISTS?|CARGO|SOLUTIONS?|COMPANY|CO|INDUSTRIES|ENTERPRISE|SDN|BHD|BERHAD|SENDIRIAN|PLT|M)$/;
function same(a,b){const x=norm(a),y=norm(b);if(!x||!y)return false;if(x===y)return true;const [s,long]=x.length<y.length?[x,b]:[y,a];if(s.length<3)return false;
  const w=String(long||'').toUpperCase().split(/[^A-Z0-9]+/).filter(Boolean);let j='';for(let i=0;i<w.length;i++){if(!/^(?:SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)$/.test(w[i]))j+=w[i];if(j===s)return w.slice(i+1).every(z=>PLAIN_NAME.test(z));if(j.length>=s.length)return false}return false}
const CSS=`
.bmhc{--hc-accent:#1c4fb8;--hc-ink:#0b1320;--hc-muted:#56698a;--hc-line:rgba(11,19,32,.10);--hc-panel:#fff;--hc-panel2:#f3f5f8;--hc-up:#d4532f;--hc-down:#10935a;
 color:var(--hc-ink);font-variant-numeric:tabular-nums;display:flex;flex-direction:column;gap:12px;min-width:0;text-align:left}
.bmhc.dark{--hc-accent:#8fb2ff;--hc-ink:#eef2f6;--hc-muted:#9aa7bd;--hc-line:rgba(255,255,255,.10);--hc-panel:#1f2a3e;--hc-panel2:rgba(255,255,255,.05);--hc-up:#ff7a59;--hc-down:#3ddc97}
.bmhc .bmhc-toggle{display:inline-flex!important;flex-direction:row!important;align-items:center!important;gap:6px!important;margin:0!important;font-size:12px!important;font-weight:500!important}
.bmhc .bmhc-toggle input{width:15px!important;height:15px!important;min-height:0!important;min-width:0!important;padding:0!important;margin:0!important;border-radius:4px!important;flex:0 0 auto;appearance:auto!important;-webkit-appearance:checkbox!important;box-shadow:none!important}
.bmhc *{box-sizing:border-box}
.bmhc-top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}
.bmhc-route{display:flex;flex-direction:column;gap:2px;min-width:0}
.bmhc-route b{font-size:14px;font-weight:650;letter-spacing:-.01em}
.bmhc-seg{display:inline-flex;gap:0;border-radius:9px;overflow:hidden}.bmhc-seg .bmhc-btn{border-radius:0}.bmhc-seg .bmhc-btn:first-child{border-radius:9px 0 0 9px}.bmhc-seg .bmhc-btn:last-child{border-radius:0 9px 9px 0}
.bmhc-seg .bmhc-btn[aria-pressed="true"]{background:var(--hc-accent,#1c4fb8);color:var(--hc-panel,#fff);border-color:transparent}
.bmhc-empty .bmhc-btn{margin-left:8px}
.bmhc-route span{font-size:12px;color:var(--hc-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bmhc-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.bmhc-toggle{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--hc-muted);cursor:pointer;user-select:none}
.bmhc-toggle input{accent-color:var(--hc-accent);margin:0}
.bmhc-btn{border:1px solid var(--hc-line);background:var(--hc-panel);color:var(--hc-ink);border-radius:999px;padding:5px 12px;font-size:12px;font-weight:600;cursor:pointer}
.bmhc-btn:hover{border-color:var(--hc-accent)}
.bmhc-sups{display:flex;gap:6px;overflow-x:auto;padding:2px 2px 4px;scrollbar-width:thin}
.bmhc-sup{flex:0 0 auto;display:flex;flex-direction:column;align-items:flex-start;gap:1px;border:1px solid var(--hc-line);background:var(--hc-panel);color:var(--hc-ink);border-radius:12px;padding:7px 12px;cursor:pointer;text-align:left;min-width:120px;max-width:220px;transition:border-color .15s,box-shadow .15s}
.bmhc-sup:hover{border-color:color-mix(in srgb,var(--hc-accent) 55%,transparent)}
.bmhc-sup[aria-selected="true"]{border-color:var(--hc-accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--hc-accent) 16%,transparent);background:color-mix(in srgb,var(--hc-accent) 6%,var(--hc-panel))}
.bmhc-sup b{font-size:12.5px;font-weight:650;max-width:196px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bmhc-sup small{font-size:11px;color:var(--hc-muted)}
.bmhc-sup .bmhc-now{color:var(--hc-accent);font-weight:650}
.bmhc-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:8px}
.bmhc-stat{background:var(--hc-panel2);border-radius:10px;padding:8px 11px;display:flex;flex-direction:column;gap:1px;min-width:0}
.bmhc-stat span{font-size:10.5px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--hc-muted)}
.bmhc-stat b{font-size:15px;font-weight:650;letter-spacing:-.01em;white-space:nowrap}
.bmhc-stat small{font-size:11px;color:var(--hc-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bmhc-stat.up b{color:var(--hc-up)}.bmhc-stat.down b{color:var(--hc-down)}
.bmhc-plot{position:relative;min-height:220px}
.bmhc-plot svg{display:block;width:100%;height:auto;overflow:visible}
.bmhc-plot .grid line{stroke:var(--hc-line);stroke-width:1}
.bmhc-plot .axis text{fill:var(--hc-muted);font-size:11px}
.bmhc-plot .series{fill:none;stroke:var(--hc-accent);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.bmhc-plot .area{fill:color-mix(in srgb,var(--hc-accent) 9%,transparent);stroke:none}
.bmhc-plot .pt{stroke:var(--hc-panel);stroke-width:2;fill:var(--hc-accent)}
.bmhc-plot .pt.q{fill:var(--hc-panel);stroke:var(--hc-accent);stroke-width:2.2}
.bmhc-plot .pt.near{opacity:.55}
.bmhc-plot .pt.on{stroke-width:3}
.bmhc-plot .ref line{stroke:var(--hc-ink);stroke-width:1.5;stroke-dasharray:5 4;opacity:.65}
.bmhc-plot .ref text{fill:var(--hc-ink);font-size:11px;font-weight:650}
.bmhc-plot .cross{stroke:var(--hc-muted);stroke-width:1;stroke-dasharray:2 3;opacity:0}
.bmhc-tip{position:absolute;pointer-events:none;z-index:3;min-width:180px;max-width:260px;background:var(--hc-panel);border:1px solid var(--hc-line);border-radius:10px;box-shadow:0 10px 30px -12px rgba(3,12,32,.35);padding:9px 11px;font-size:12px;line-height:1.45;opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s}
.bmhc-tip.on{opacity:1;transform:none}
.bmhc-tip b{font-size:14px}
.bmhc-tip .k{color:var(--hc-muted)}
.bmhc-tag{display:inline-block;font-size:10px;font-weight:700;letter-spacing:.05em;border-radius:999px;padding:1px 7px;margin-left:6px;vertical-align:1px;background:color-mix(in srgb,var(--hc-accent) 14%,transparent);color:var(--hc-accent)}
.bmhc-tag.q{background:var(--hc-panel2);color:var(--hc-muted)}
.bmhc-key{display:flex;flex-wrap:wrap;gap:14px;font-size:11.5px;color:var(--hc-muted);align-items:center}
.bmhc-key i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:-1px;background:var(--hc-accent)}
.bmhc-key i.q{background:transparent;border:2px solid var(--hc-accent)}
.bmhc-key i.ref{width:18px;height:0;border-radius:0;border-top:2px dashed var(--hc-ink);opacity:.65;vertical-align:3px}
.bmhc-table{width:100%;border-collapse:collapse;font-size:12px}
.bmhc-table th{text-align:left;font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--hc-muted);font-weight:650;padding:6px 8px;border-bottom:1px solid var(--hc-line)}
.bmhc-table td{padding:7px 8px;border-bottom:1px solid var(--hc-line);vertical-align:top}
.bmhc-table td.n{text-align:right;font-weight:600;white-space:nowrap}
.bmhc-empty{border:1px dashed var(--hc-line);border-radius:12px;padding:22px 16px;text-align:center;color:var(--hc-muted);font-size:13px;line-height:1.55}
.bmhc-empty b{display:block;color:var(--hc-ink);font-size:14px;margin-bottom:2px}
.bmhc-note{font-size:11.5px;color:var(--hc-muted)}
.bmhc-sup.new{border-style:dashed}
.bmhc-others{list-style:none;margin:10px auto 0;padding:0;display:inline-flex;flex-direction:column;gap:3px;text-align:left;font-size:12.5px;color:var(--hc-ink)}
`;
function css(doc){if(doc.getElementById('bmhc-css'))return;const s=doc.createElement('style');s.id='bmhc-css';s.textContent=CSS;doc.head.append(s)}
const day=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?Date.UTC(+m[1],+m[2]-1,+m[3]):null};
function niceTicks(lo,hi,n){const span=hi-lo||Math.max(1,Math.abs(hi)*.1);const raw=span/n;const p=Math.pow(10,Math.floor(Math.log10(raw)));const step=[1,2,2.5,5,10].map(k=>k*p).find(k=>k>=raw)||10*p;
  const a=Math.floor(lo/step)*step,b=Math.ceil(hi/step)*step;const out=[];for(let v=a;v<=b+step*.01;v+=step)out.push(Math.round(v*100)/100);return out}
function mount(el,opts){
  const doc=el.ownerDocument;css(doc);
  const state={data:opts.data||{suppliers:[]},current:opts.current||{},band:!!(opts.data&&opts.data.band),sel:0,table:false};
  // the suppliers with history, then the suppliers being compared now that have none yet
  const sups=()=>{const have=state.data.suppliers||[];const extra=Object.keys(state.current).filter(k=>!have.some(s=>same(k,s.supplier))).map(k=>({supplier:k,points:[],n:0,empty:true}));return have.concat(extra)};
  // start with the supplier being compared now, otherwise the one with the most history
  const prefer=opts.selected||Object.keys(state.current)[0];   // 1C67: the supplier picked before a switch stays picked
  if(prefer){const i=sups().findIndex(s=>same(s.supplier,prefer));if(i>=0)state.sel=i}
  const currentFor=s=>{if(!s)return null;for(const [k,v] of Object.entries(state.current))if(same(k,s.supplier))return Number(v);return null};
  let ro=null;
  function dark(){
    if(doc.documentElement.getAttribute('data-theme')==='dark')return true;
    for(let n=el;n&&n.nodeType===1;n=n.parentElement){const m=/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/.exec(getComputedStyle(n).backgroundColor||'');
      if(m&&(m[4]==null||+m[4]>.5))return (0.2126*m[1]+0.7152*m[2]+0.0722*m[3])/255<.45}
    return false}
  function render(){
    const d=state.data,list=sups();const s=list[state.sel];
    const any=!!d.anyRoute,where=any?'this':'this route and';
    const route=any?'Any route — each record shows its own':`${esc(d.origin||'—')} → ${esc(d.destination||'—')}`;
    let h=`<div class="bmhc"><div class="bmhc-top"><div class="bmhc-route"><b>Price history · ${esc(d.lorry||'')}</b><span title="${any?'The same supplier and the same fee on every route':'The same route, the same way round'}">${route}</span></div><div class="bmhc-tools">`;
    // 1C67: the same route only, or any route (the same supplier and the same fee wherever it went)
    if(opts.onRoute)h+=`<div class="bmhc-seg" role="group" aria-label="Which routes"><button type="button" class="bmhc-btn" data-route="same" aria-pressed="${!any}" title="Only this route, the same way round">Same route</button><button type="button" class="bmhc-btn" data-route="any" aria-pressed="${any}" title="Every route — the same supplier and the same fee">Any route</button></div>`;
    // 1D45: the job does not say which container or lorry: one size at a time
    const sz=Object.entries(d.sizes||{}).sort((a,b)=>b[1]-a[1]);if(opts.onSize&&sz.length>1)h+=`<div class="bmhc-seg" role="group" aria-label="Which size">${sz.slice(0,5).map(([k,n])=>`<button type="button" class="bmhc-btn" data-size="${esc(k)}" aria-pressed="${d.size===k}">${esc(k)} (${n})</button>`).join('')}</div>`;
    if(opts.onBand)h+=`<label class="bmhc-toggle" title="Also show the same length with up to 4 tonnes more (each point keeps its own lorry type)"><input type="checkbox" data-band ${state.band?'checked':''}>Include close sizes (+4T)</label>`;
    if(s&&!s.empty)h+=`<button type="button" class="bmhc-btn" data-table aria-pressed="${state.table}">${state.table?'Show graph':'Show table'}</button>`;
    h+='</div></div>';
    if(!(state.data.suppliers||[]).length&&!list.length){
      h+=`<div class="bmhc-empty"><b>No price history for ${any?'this fee':'this route'} yet</b>${any?'No quotation or invoice of this fee with the same equipment and unit is on record.':'Records appear here once a quotation or an invoice of this fee on this route is saved.'}${opts.onBand&&!state.band?' Try “Include close sizes”.':''}${opts.onRoute&&!any?' Try “Any route”.':''}</div></div>`;
      el.innerHTML=h;wire();el.firstElementChild.classList.toggle('dark',dark());return;
    }
    h+='<div class="bmhc-sups" role="tablist" aria-label="Supplier">'+list.map((x,i)=>{const c=currentFor(x);return `<button type="button" role="tab" class="bmhc-sup${x.empty?' new':''}" data-sup="${i}" aria-selected="${i===state.sel}"><b title="${esc(x.supplier)}">${esc(x.supplier)}</b><small>${x.empty?'No history yet':`${x.n} record${x.n>1?'s':''} · latest ${rm(x.latest.rate)}`}${c!=null?` · <span class="bmhc-now">now ${rm(c)}</span>`:''}</small></button>`}).join('')+'</div>';
    if(s.empty){
      const others=(state.data.suppliers||[]).map(o=>`<li><b>${esc(o.supplier)}</b> · latest ${rm(o.latest.rate)} <span class="bmhc-note">(${fmtDate(o.latest.date)}, ${o.latest.basis==='ACTUAL'?'invoiced':'quoted'})</span></li>`).join('');
      const c=currentFor(s);
      h+=`<div class="bmhc-empty"><b>No earlier price from ${esc(s.supplier)} for ${where} fee</b>${c!=null?`This quotation (${rm(c)}) will be its first record.`:''}${opts.onRoute&&!any?' <button type="button" class="bmhc-btn" data-route="any">Look on any route</button>':''}${others?`<ul class="bmhc-others">${others}</ul>`:''}</div>`;
      if(d.note)h+=`<div class="bmhc-note">${esc(d.note)}</div>`;
      el.innerHTML=h+'</div>';wire();el.firstElementChild.classList.toggle('dark',dark());return;
    }
    const cur=currentFor(s);const vs=cur!=null&&s.latest.rate?((cur-s.latest.rate)/s.latest.rate*100):null;
    h+=`<div class="bmhc-stats">
      <div class="bmhc-stat"><span>Latest</span><b>${rm(s.latest.rate)}</b><small>${fmtDate(s.latest.date)} · ${s.latest.basis==='ACTUAL'?'invoiced':'quoted'}</small></div>
      <div class="bmhc-stat"><span>Lowest</span><b>${rm(s.min)}</b><small>of ${s.n} record${s.n>1?'s':''}</small></div>
      <div class="bmhc-stat"><span>Median</span><b>${rm(s.median)}</b><small>${s.actual} invoiced · ${s.quoted} quoted</small></div>
      <div class="bmhc-stat"><span>Highest</span><b>${rm(s.max)}</b><small>${fmtDate((s.points.find(p=>p.rate===s.max)||{}).date)}</small></div>
      ${cur!=null?`<div class="bmhc-stat ${vs>0.05?'up':vs<-0.05?'down':''}"><span>This quote</span><b>${rm(cur)}</b><small>${vs==null?'':Math.abs(vs)<0.05?'same as latest':(vs>0?'▲ ':'▼ ')+Math.abs(vs).toFixed(1)+'% vs latest'}</small></div>`:''}
    </div>`;
    if(state.table){
      h+=`<table class="bmhc-table"><thead><tr><th>Date</th><th>Rate</th><th>Type</th><th>Lorry</th><th>Reference</th><th>Fee and route</th></tr></thead><tbody>${[...s.points].reverse().map(p=>`<tr><td>${fmtDate(p.date)}</td><td class="n">${rm(p.rate)}${p.uom?` <span class="bmhc-note">/${esc(p.uom)}</span>`:''}</td><td>${p.basis==='ACTUAL'?'Invoiced':'Quoted'}</td><td>${esc(p.equipment)}${p.sameType===false?' <span class="bmhc-note">(close size)</span>':''}</td><td>${esc(p.ref||'—')}${p.project?` <span class="bmhc-note">· ${esc(p.project)}</span>`:''}</td><td class="bmhc-note">${p.fee?esc(p.fee)+'<br>':''}${esc(p.route)}</td></tr>`).join('')}</tbody></table>`;
    }else{
      h+='<div class="bmhc-plot"><div class="bmhc-tip" role="status"></div></div>';
      h+=`<div class="bmhc-key"><span><i></i>Invoiced (actual)</span><span><i class="q"></i>Quoted</span>${cur!=null?'<span><i class="ref"></i>This quotation</span>':''}${s.points.some(p=>p.sameType===false)?'<span style="opacity:.75">Faded = close size</span>':''}${s.points.some(p=>!p.date)?`<span>${s.points.filter(p=>!p.date).length} without a date — see the table</span>`:''}</div>`;
    }
    if(d.note)h+=`<div class="bmhc-note">${esc(d.note)}</div>`;
    h+='</div>';
    el.innerHTML=h;wire();el.firstElementChild.classList.toggle('dark',dark());
    if(!state.table)plot(s,cur);
  }
  function plot(s,cur){
    const box=el.querySelector('.bmhc-plot');if(!box)return;
    const W=Math.max(300,Math.round(box.clientWidth||600)),H=W<520?210:250,M={l:64,r:cur!=null?18:14,t:14,b:30};
    const pts=s.points.filter(p=>p.date&&day(p.date)!=null).map(p=>({...p,t:day(p.date)}));
    if(!pts.length){box.insertAdjacentHTML('beforeend','<div class="bmhc-empty">These records have no date — see the table.</div>');return}
    let t0=Math.min(...pts.map(p=>p.t)),t1=Math.max(...pts.map(p=>p.t));if(t1-t0<864e5*20){t0-=864e5*30;t1+=864e5*30}
    const vals=pts.map(p=>p.rate).concat(cur!=null?[cur]:[]);let lo=Math.min(...vals),hi=Math.max(...vals);const pad=(hi-lo)*.15||Math.max(50,hi*.1);
    const ticks=niceTicks(Math.max(0,lo-pad),hi+pad,4);lo=ticks[0];hi=ticks[ticks.length-1];
    const X=t=>M.l+(t-t0)/(t1-t0)*(W-M.l-M.r),Y=v=>M.t+(1-(v-lo)/(hi-lo))*(H-M.t-M.b);
    // x ticks: months, thinned to fit
    const xt=[];const a=new Date(t0),b=new Date(t1);let c=new Date(Date.UTC(a.getUTCFullYear(),a.getUTCMonth()+1,1));
    while(c<=b){xt.push(c.getTime());c=new Date(Date.UTC(c.getUTCFullYear(),c.getUTCMonth()+1,1))}
    const room=Math.max(1,Math.floor((W-M.l-M.r)/72));const every=Math.ceil(xt.length/room)||1;
    const xl=xt.filter((_,i)=>i%every===0);
    let g=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(s.supplier)} price history"><g class="grid">${ticks.map(v=>`<line x1="${M.l}" x2="${W-M.r}" y1="${Y(v)}" y2="${Y(v)}"/>`).join('')}</g>`;
    g+=`<g class="axis">${ticks.map(v=>`<text x="${M.l-10}" y="${Y(v)+4}" text-anchor="end">${rmShort(v)}</text>`).join('')}${xl.map(t=>{const d=new Date(t);return `<text x="${X(t)}" y="${H-8}" text-anchor="middle">${MONTHS[d.getUTCMonth()]}${d.getUTCMonth()===0||t===xl[0]?' '+String(d.getUTCFullYear()).slice(2):''}</text>`}).join('')}</g>`;
    const line=pts.map((p,i)=>(i?'L':'M')+X(p.t).toFixed(1)+' '+Y(p.rate).toFixed(1)).join(' ');
    if(pts.length>1)g+=`<path class="area" d="${line} L${X(pts[pts.length-1].t).toFixed(1)} ${Y(lo)} L${X(pts[0].t).toFixed(1)} ${Y(lo)} Z"/><path class="series" d="${line}"/>`;
    if(cur!=null)g+=`<g class="ref"><line x1="${M.l}" x2="${W-M.r}" y1="${Y(cur)}" y2="${Y(cur)}"/><text x="${W-M.r}" y="${Y(cur)-6}" text-anchor="end">This quote ${rm(cur)}</text></g>`;
    g+=`<line class="cross" x1="0" x2="0" y1="${M.t}" y2="${H-M.b}"/>`;
    g+=pts.map((p,i)=>`<circle class="pt${p.basis==='ACTUAL'?'':' q'}${p.sameType===false?' near':''}" data-i="${i}" cx="${X(p.t).toFixed(1)}" cy="${Y(p.rate).toFixed(1)}" r="5"/>`).join('');
    g+=`<rect class="hit" x="${M.l}" y="${M.t}" width="${W-M.l-M.r}" height="${H-M.t-M.b}" fill="transparent"/></svg>`;
    box.insertAdjacentHTML('beforeend',g);
    const svg=box.querySelector('svg'),tip=box.querySelector('.bmhc-tip'),cross=svg.querySelector('.cross');
    const show=i=>{const p=pts[i];if(!p)return;svg.querySelectorAll('.pt').forEach(c=>c.classList.toggle('on',+c.dataset.i===i));
      const sx=box.clientWidth/W;const x=X(p.t)*sx,y=Y(p.rate)*sx;cross.setAttribute('x1',X(p.t));cross.setAttribute('x2',X(p.t));cross.style.opacity=1;
      tip.innerHTML=`<div><b>${rm(p.rate)}</b>${p.uom?` <span class="k">/ ${esc(p.uom)}</span>`:''}<span class="bmhc-tag ${p.basis==='ACTUAL'?'':'q'}">${p.basis==='ACTUAL'?'INVOICED':'QUOTED'}</span></div><div class="k">${fmtDate(p.date)}</div><div>${esc(p.ref||'—')}${p.project?` · ${esc(p.project)}`:''}</div>${p.fee?`<div class="k">${esc(p.fee)}</div>`:''}${p.route?`<div class="k">${esc(p.route)}</div>`:''}<div class="k">${esc(p.equipment)}${p.sameType===false?' (close size)':''}</div>${cur!=null?`<div class="k">This quote ${cur>=p.rate?'+':''}${rm(cur-p.rate).replace('RM ','RM ')}</div>`:''}`;
      tip.classList.add('on');const tw=tip.offsetWidth,th=tip.offsetHeight;let left=x+14;if(left+tw>box.clientWidth)left=x-tw-14;let top=y-th/2;top=Math.max(0,Math.min(top,box.clientHeight-th));tip.style.left=Math.max(0,left)+'px';tip.style.top=top+'px'};
    const hide=()=>{tip.classList.remove('on');cross.style.opacity=0;svg.querySelectorAll('.pt.on').forEach(c=>c.classList.remove('on'))};
    svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect();const x=(e.clientX-r.left)/r.width*W;let bi=0,bd=1e9;pts.forEach((p,i)=>{const d=Math.abs(X(p.t)-x);if(d<bd){bd=d;bi=i}});show(bi)});
    svg.addEventListener('pointerleave',hide);
  }
  function wire(){
    el.querySelectorAll('[data-sup]').forEach(b=>b.onclick=()=>{state.sel=+b.dataset.sup;render()});
    const t=el.querySelector('[data-table]');if(t)t.onclick=()=>{state.table=!state.table;render()};
    const bd=el.querySelector('[data-band]');if(bd)bd.onchange=()=>{state.band=bd.checked;opts.onBand&&opts.onBand(state.band)};
    el.querySelectorAll('[data-size]').forEach(b=>b.onclick=()=>{const s=sups()[state.sel];opts.onSize&&opts.onSize(b.dataset.size,s&&s.supplier)});
    el.querySelectorAll('[data-route]').forEach(b=>b.onclick=()=>{const any=b.dataset.route==='any';if(any===!!state.data.anyRoute)return;const s=sups()[state.sel];opts.onRoute&&opts.onRoute(any,s&&s.supplier)});
    // keyboard: ← → between suppliers
    const tl=el.querySelector('.bmhc-sups');if(tl)tl.onkeydown=e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();state.sel=(state.sel+(e.key==='ArrowRight'?1:-1)+sups().length)%sups().length;render();el.querySelector(`[data-sup="${state.sel}"]`)?.focus()}};
  }
  render();
  if(root.ResizeObserver){let w=el.clientWidth;ro=new ResizeObserver(()=>{if(Math.abs(el.clientWidth-w)>24){w=el.clientWidth;render()}});ro.observe(el)}
  return {update(data,current){const name=(sups()[state.sel]||{}).supplier;state.data=data||{suppliers:[]};if(current)state.current=current;state.band=!!state.data.band;const i=sups().findIndex(s=>s.supplier===name);state.sel=i>=0?i:0;render()},destroy(){ro&&ro.disconnect();el.innerHTML=''}};
}
root.BMHistoryChart={mount,same};
})(typeof window!=='undefined'?window:globalThis);
