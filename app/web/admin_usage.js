/* 1C42 — User Management → Server usage. What the cloud host (Vercel) and the database (Supabase) are used for, as
   BoilerMech measures it itself: server CPU and OCR time, time in flight and calls per page / API, and the Supabase
   traffic per page — plus a month at this pace against the free plans (Vercel Hobby: 4 h Active CPU, 360 GB-h memory,
   1,000,000 invocations; Supabase Free: 5 GB egress). Vercel's own Usage page stays the bill; this shows where it
   comes from. Administrators only. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n1=v=>Number(v||0).toLocaleString('en-MY',{maximumFractionDigits:1});
const n2=v=>Number(v||0).toLocaleString('en-MY',{maximumFractionDigits:2});
const int=v=>Math.round(Number(v||0)).toLocaleString('en-MY');
let hours=168;
function level(p){return p>=90?['bad','Over the free plan soon']:p>=60?['warn','Watch']:['ok','Fine']}
function meter(title,used,limit,unit,share,note){const [k,word]=level(share);const w=Math.max(2,Math.min(100,share));
  return `<div class="us-meter ${k}"><div class="us-mt"><b>${esc(title)}</b><span class="us-tag ${k}">${k==='ok'?'✓':k==='warn'?'!':'▲'} ${esc(word)}</span></div>
   <div class="us-big">${esc(used)} <small>of ${esc(limit)} ${esc(unit)} a month</small></div>
   <div class="us-bar" role="img" aria-label="${esc(title)}: ${n1(share)} percent of the free plan"><i style="width:${w}%"></i></div>
   <small class="us-note">${n1(share)}% of the free plan at this pace${note?' · '+esc(note):''}</small></div>`}
// 1C43: work done outside a page request is named by its thread — say what it is
function job(w){w=String(w||'');if(w==='MainThread')return 'Server start-up';if(/^Thread-\d+/.test(w))return 'Background job';
  if(/^bm-/.test(w))return 'Background · '+w.slice(3).replace(/-/g,' ');return w}
function render(d){
  const m=d.monthAtThisPace||{},s=d.share||{},L=d.limits||{},meas=d.measured||{};
  if(!d.host){$('usageBody').innerHTML=`<p class="us-empty">Nothing measured yet. The counts start with this version — open the system, use it for a while and look again (they are saved every two minutes).</p>`;return}
  const where=d.host==='cloud'?'the cloud host (Vercel)':'this PC (the cloud host has sent nothing yet)';
  const span=Number(d.measuredHours||hours);const spanTxt=span>=48?n1(span/24)+' days':n1(span)+' hours';
  let h=`<p class="us-lead">Measured on ${esc(where)} over ${esc(spanTxt)}${span<hours-1?' (the counts start with version 1C42)':''}: ${int(meas.calls)} requests, ${n1(meas.cpuSeconds)} s of server CPU, ${n1(meas.wallSeconds)} s in flight, ${n2(meas.egressMB)} MB from Supabase.</p>
   <div class="us-meters">${meter('Vercel · Active CPU',m.cpuHours<1?n1(m.cpuHours*60)+' min':n2(m.cpuHours)+' h',L.cpuHours,'h',s.cpuHours,'server code + OCR')}
   ${meter('Vercel · Provisioned memory',(m.memoryGbHours<10?n2(m.memoryGbHours):n1(m.memoryGbHours))+' GB-h',L.memoryGbHours,'GB-h',s.memoryGbHours,'time in flight × 2 GB, an upper bound')}
   ${meter('Vercel · Invocations',int(m.invocations),Number(L.invocations||0).toLocaleString('en-MY'),'',s.invocations,'one per request')}
   ${meter('Supabase · Egress',m.egressGb<1?n1(m.egressGb*1024)+' MB':n2(m.egressGb)+' GB',L.egressGb,'GB',s.egressGb,'what the database sends back')}</div>`;
  const DB=d.database;
  if(DB){const share=100*DB.MB/(DB.limitMB||500);const [k,word]=level(share);
    h+=`<h3 class="us-h">Database size (Supabase)</h3><div class="us-meters"><div class="us-meter ${k}"><div class="us-mt"><b>Supabase · Database</b><span class="us-tag ${k}">${k==='ok'?'✓':k==='warn'?'!':'▲'} ${esc(word)}</span></div>
      <div class="us-big">${n1(DB.MB)} MB <small>of ${esc(DB.limitMB)} MB on the Free plan</small></div><div class="us-bar" role="img" aria-label="Database: ${n1(share)} percent of the free plan"><i style="width:${Math.max(2,Math.min(100,share))}%"></i></div>
      <small class="us-note">Files (PDFs, Excel, pictures) are kept in the storage bucket, not here.</small></div></div>
      <div class="us-tablewrap"><table class="us-table"><thead><tr><th>Largest tables</th><th class="n">MB</th></tr></thead><tbody>${(DB.tables||[]).map(t=>`<tr><td>${esc(t.table)}</td><td class="n">${n2(t.MB)}</td></tr>`).join('')}</tbody></table></div>`}
  const R=d.byRoute||[];
  h+=`<h3 class="us-h">Where the server time goes</h3><div class="us-tablewrap"><table class="us-table"><thead><tr><th>Page / API</th><th class="n">Calls</th><th class="n">CPU s</th><th class="n">OCR s</th><th class="n">In flight s</th><th class="n">Avg ms</th><th class="n">MB sent</th></tr></thead><tbody>${
    R.length?R.map(r=>`<tr><td>${esc(r.what)}</td><td class="n">${int(r.calls)}</td><td class="n">${n2(r.cpuS)}</td><td class="n">${n2(r.ocrS)}</td><td class="n">${n1(r.wallS)}</td><td class="n">${n1(r.avgMs)}</td><td class="n">${n2(r.MB)}</td></tr>`).join(''):'<tr><td colspan="7">No requests yet.</td></tr>'}</tbody></table></div>`;
  const E=d.egressByPage||[];
  h+=`<h3 class="us-h">Supabase traffic by page</h3><div class="us-tablewrap"><table class="us-table"><thead><tr><th>Page / job</th><th class="n">MB</th></tr></thead><tbody>${
    E.length?E.map(r=>`<tr><td>${esc(job(r.what))}</td><td class="n">${n2(r.MB)}</td></tr>`).join(''):'<tr><td colspan="2">Nothing read yet.</td></tr>'}</tbody></table></div>`;
  const D=d.perDay||[];
  if(D.length){const top=Math.max(1,...D.map(x=>x.cpuS));
    h+=`<h3 class="us-h">Per day (UTC)</h3><div class="us-days">${D.map(x=>`<div class="us-day" title="${esc(x.day)} · ${int(x.calls)} requests · ${n1(x.cpuS)} s CPU · ${n1(x.wallS)} s in flight"><i style="height:${Math.max(3,x.cpuS/top*100).toFixed(1)}%"></i><span>${esc(x.day.slice(5))}</span><small>${n1(x.cpuS)} s</small></div>`).join('')}</div>`}
  h+=`<p class="us-foot">How the hosts count: Vercel bills CPU only while code runs (not while it waits for the database), memory while a request is in flight, and one invocation per request; pages kept by the browser (scripts and styles of this version, the Excel register when unchanged) cost nothing. Vercel → Usage is the real bill.</p>`;
  $('usageBody').innerHTML=h}
async function load(){const b=$('usageBody');if(!b)return;b.setAttribute('aria-busy','true');
  try{const r=await fetch('/api/admin/usage?hours='+hours,{credentials:'same-origin',cache:'no-store'});const d=await r.json().catch(()=>({}));
    if(!r.ok)throw Error(d.error||'Could not load the usage');render(d)}
  catch(e){b.innerHTML=`<p class="us-empty">${esc(e.message)}</p>`}
  finally{b.removeAttribute('aria-busy')}}
// 1C43 · Problems seen in browsers
async function loadProblems(){const b=$('probBody');if(!b)return;
  try{const r=await fetch('/api/admin/client-errors',{credentials:'same-origin',cache:'no-store'});const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'Could not load the list');
    const E=d.errors||[];
    b.innerHTML=E.length?`<div class="us-tablewrap"><table class="us-table"><thead><tr><th>Last seen (UTC)</th><th>Page</th><th>Error</th><th>Where</th><th class="n">Times</th><th>Role</th><th>Version</th></tr></thead><tbody>${E.map(x=>`<tr><td>${esc(String(x.lastAt||'').slice(0,16).replace('T',' '))}</td><td>${esc(x.page)}${x.view?' · '+esc(x.view):''}</td><td title="${esc(x.stack)}">${esc(x.message)}</td><td>${esc(String(x.source||'').split('/').pop())}${x.line?':'+esc(x.line):''}</td><td class="n">${esc(x.count)}</td><td>${esc(x.role)}</td><td>${esc(x.build)}</td></tr>`).join('')}</tbody></table></div>`
      :'<p class="us-empty">No problems reported. ✓</p>'}
  catch(e){b.innerHTML=`<p class="us-empty">${esc(e.message)}</p>`}}
function startProblems(){const p=$('problemsPanel');if(!p)return;
  $('probRefresh')?.addEventListener('click',loadProblems);
  $('probClear')?.addEventListener('click',async()=>{if(!confirm('Clear the list of problems?'))return;
    let csrf='';try{csrf=(await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(r=>r.json())).csrf||''}catch(_){}
    await fetch('/api/admin/client-errors/clear',{method:'POST',credentials:'same-origin',headers:{'X-BM-CSRF':csrf,'Content-Type':'application/json'},body:'{}'}).catch(()=>{});loadProblems()});
  if('IntersectionObserver' in window){const io=new IntersectionObserver(es=>{if(es.some(x=>x.isIntersecting)){io.disconnect();loadProblems()}});io.observe(p)}else loadProblems()}
function start(){startProblems();const p=$('usagePanel');if(!p)return;
  p.addEventListener('click',e=>{const t=e.target.closest('[data-h]');if(!t)return;hours=+t.dataset.h||168;p.querySelectorAll('[data-h]').forEach(x=>{x.classList.toggle('on',x===t);x.setAttribute('aria-pressed',String(x===t))});load()});
  if('IntersectionObserver' in window){const io=new IntersectionObserver(es=>{if(es.some(x=>x.isIntersecting)){io.disconnect();load()}});io.observe(p)}else load()}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
