
(()=>{
 'use strict';
 const escapeHtml=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 // Dedicated web answer styles, without replacing the user's existing index.html.
 if(!document.querySelector('link[data-bm-web-answer]')){
   const css=document.createElement('link'); css.rel='stylesheet'; css.href='web_answer_ui.css?v=1C17'; css.dataset.bmWebAnswer='1'; document.head.appendChild(css);
 }
 const money=n=>typeof n==='number' && isFinite(n) ? 'RM'+n.toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2}) : 'Not available';
 const tabs=document.querySelector('.viewtabs');
 if(!tabs)return;
 const btn=tabs.querySelector('[data-view="assistant"]');
 if(!btn) return;
 // Guarantee exact visual and DOM navigation order even when legacy scripts re-render tabs.
 for(const view of ['journey','insights','table','invoice','manage','assistant']){
   const el=tabs.querySelector(`.viewtab[data-view="${view}"]`);
   if(el) tabs.appendChild(el);
 }

 // Existing navigation has multiple legacy wrappers; extend the final chooseView once.
 // No separate capture handler for AI's internal buttons.
 document.querySelector('.source-verified-banner')?.remove();
 document.getElementById('sourceAuditPanel')?.remove();
 document.title='BoilerMech Logistics · Intelligence Hub';
 const target=document.getElementById('manageView')||document.getElementById('invoiceView');
 if(!target || !target.parentElement)return;
 const panel=document.createElement('section');
 panel.id='aiView';
 panel.className='featurepanel hide';
 panel.setAttribute('aria-label','BoilerMech Logistics AI Assistant');
 panel.innerHTML=`
  <header class="ai-hero">
    <div>
      <span class="ai-label">✦ BoilerMech AI · logistics assistant</span>
      <h2 class="ai-title">Ask BoilerMech AI</h2>
      <p class="ai-sub">Ask in plain English. It looks up your own records (fees paid, price history, projects, quotations, invoice reviews, packing lists, journey stages), does the maths, explains logistics terms and helps you decide. Every company figure comes with a button that opens its record.</p>
      <div id="aiEngineChip" class="ai-engine-chip" data-state="checking">Checking AI…</div>
    </div>
    <div class="ai-brain" aria-hidden="true">✧</div>
  </header>
  <div class="ai-layout">
    <div class="ai-main">
      <form class="ai-form" id="aiForm">
        <textarea id="aiQuestion" class="ai-input ai-input-area" rows="2" maxlength="1000" required autocomplete="off" aria-label="Ask a question" placeholder="e.g. How much did MP0776T cost in total, by stage? · How much did we pay for THC 40HC at Port Klang before? · What is LSS?"></textarea>
        <button class="ai-attach" id="aiAttach" type="button" title="Attach supplier quotations (PDF, Excel, Outlook e-mail, picture) — the AI creates a quotation from them" aria-label="Attach supplier quotations">📎</button>
        <input type="file" id="aiFiles" multiple hidden accept=".pdf,.xlsx,.xlsm,.xls,.csv,.msg,.png,.jpg,.jpeg,.webp">
        <button class="ai-ask" id="aiAskButton" type="submit">Ask AI ✦</button>
        <div class="ai-files" id="aiFileChips" hidden></div>
      </form>
      <div class="ai-toolbar">
        <div class="ai-scope" role="group" aria-label="AI search scope">
          <button type="button" class="ai-scope-btn active" data-scope="auto">Auto</button>
          <button type="button" class="ai-scope-btn" data-scope="local">Logistics data</button>
          <button type="button" class="ai-scope-btn" data-scope="web">Live web</button>
        </div>
        <label><input type="checkbox" id="aiUseFilters">Use current website filters</label>
        <span id="aiScopeInfo">Default: precise internal fee lookup (no cloud API needed)</span>
      </div>
      <div id="aiModelStatus" class="bm-ai-model-status" hidden></div>
      <div id="aiWelcome">
        <div class="ai-section-title">Try asking</div>
        <div class="ai-prompt-grid">
          <button class="ai-example" data-ai-ask="How much did project MP0776T cost in total? Break it down by stage and supplier.">▦ MP0776T total cost by stage</button>
          <button class="ai-example" data-ai-ask="What have we paid for the B/L fee from Port Klang to Bintulu before, and what was the latest one?">⌁ Port Klang → Bintulu B/L fee history</button>
          <button class="ai-example" data-ai-ask="Which supplier is cheapest in the latest quotation? If they quoted different quantities, compare them at the same quantity.">◇ Cheapest supplier in the latest quotation</button>
          <button class="ai-example" data-ai-ask="Which saved packing list is the heaviest, and what are its biggest packages?">▤ Heaviest packing list and its biggest packages</button>
          <button class="ai-example" data-ai-ask="What is LSS and THC, and why do suppliers charge them on an LCL shipment to Sabah?">✳ What are LSS and THC? Why are they charged?</button>
          <button class="ai-example" data-ai-ask="Which invoice reviews still need attention, and why?">↗ Which invoice reviews still need attention?</button>
        </div>
      </div>
      <div class="ai-actions-row"><span class="ai-memory-note">Conversation history is saved locally in this browser.</span><button type="button" class="ai-clear" id="aiClearConversation">Clear conversation</button></div>
      <div id="aiResult" aria-live="polite"></div>
    </div>
    <aside class="ai-rail">
      <h3>Decision Research Navigator</h3>
      <p>For stronger answers, include a project, route, supplier or fee. A unit-price comparison needs matching scope and evidence.</p>
      <div class="ai-section-title">Quick investigations</div>
      <button class="ai-example" data-ai-ask="How much have we spent on transport so far this month, and which supplier was the biggest?">Transport spend this month — top supplier?</button>
      <button class="ai-example" data-ai-ask="Compare what we paid per trip for 20T lorry transport from Subang to Westport over the last 6 months">20T lorry Subang → Westport per trip, last 6 months</button>
      <button class="ai-example" data-ai-ask="Which quotations are waiting for manager or COO approval?">Quotations waiting for approval</button>
      <button class="ai-example" data-ai-ask="Explain the shipment journey stages from factory to site, and which fees usually belong to each stage">Explain the journey stages and their fees</button>
      <button class="ai-example" data-ai-ask="Draft an e-mail asking a supplier to re-quote for 10 × 40HC.">Draft an e-mail: re-quote for 10 × 40HC</button>
      <div class="ai-section-title">How it works</div>
      <p>1. Understands your question (any language)<br>2. Looks up the right records — fees, price history, projects, quotations, invoice reviews, packing lists<br>3. Calculates exactly and compares like with like<br>4. Answers with buttons that open each record</p>
      <div class="ai-section-title">Conversation memory</div>
      <p>Store a short preference for your next questions (local browser only).</p>
      <textarea id="aiMemoryNote" class="ai-memory-input" maxlength="1500" placeholder="e.g. Prefer NET RM; compare the same lane and container size; always cite invoice evidence."></textarea>
      <button type="button" id="aiSaveMemory" class="ai-memory-save">Save memory</button>
      <div class="ai-footnote">The assistant is designed to be multi-purpose: internal logistics analysis plus live external research. Live web research depends on internet access and source availability.</div>
    </aside>
  </div>`;
 target.parentElement.insertBefore(panel,target);
 const CHAT_KEY='boilermech_ai_chat_history_2026';
 const MEM_KEY='boilermech_ai_memory_2026';
 const readStorage=(key,backup)=>{try{const raw=localStorage.getItem(key);return raw?JSON.parse(raw):backup;}catch(e){return backup;}};
 const writeStorage=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));return true;}catch(e){return false;}};
 const savedHistory=readStorage(CHAT_KEY,[]);
 const chatHistory=(Array.isArray(savedHistory)?savedHistory:[]).filter(item=>item&&typeof item.question==='string').slice(-30);
 const aiMemoryInput=document.getElementById('aiMemoryNote');
 aiMemoryInput.value=readStorage(MEM_KEY,'');
 document.getElementById('aiSaveMemory').addEventListener('click',()=>{
   if(writeStorage(MEM_KEY,aiMemoryInput.value.trim())){document.getElementById('aiSaveMemory').textContent='Saved ✓';}
 });
 const q=document.getElementById('aiQuestion');
 const form=document.getElementById('aiForm');
 const result=document.getElementById('aiResult');
 const askBtn=document.getElementById('aiAskButton');
 const modelStatus=document.getElementById('aiModelStatus');
 async function checkResearchMode(){
   const help='Use START_HERE_WINDOWS.bat, then open http://127.0.0.1:18765 (not file://).';
   if(location.protocol==='file:'){
     modelStatus.textContent='Offline HTML mode: AI requires the Python Server. '+help;
     modelStatus.dataset.state='unavailable';return;
   }
   let response;
   try{response=await fetch('/api/assistant/status',{cache:'no-store'});}
   catch(e){
     modelStatus.dataset.state='unavailable';
     modelStatus.textContent='Cannot connect to AI status API. Check that the Python Server is running and this page is opened through it. '+help;
     return;
   }
   if(!response.ok){
     modelStatus.dataset.state='unavailable';
     modelStatus.textContent=response.status===404
       ? 'AI status endpoint not found (HTTP 404). You are likely running an older server.py. Close the old Python process and start the updated server.py from this System folder.'
       : 'AI status request returned HTTP '+response.status+'. Check your Python Server console and restart the updated server.py.';
     return;
   }
   let status;
   try{status=await response.json();}
   catch(_){
     modelStatus.dataset.state='unavailable';
     modelStatus.textContent='AI status endpoint returned an invalid response. Make sure the latest server.py is running.';
     return;
   }
   const chip=document.getElementById('aiEngineChip');
   panel.classList.toggle('ai-claude-on',!!status.claude);
   if(chip){if(status.claude){chip.dataset.state='ready';chip.textContent='AI: '+(status.aiProvider==='gemini'?'Gemini (free)':'Claude')+' · '+(status.claudeModel||'');}
     else{chip.dataset.state='local';chip.textContent='AI key not set — answering with the built-in engine';}}
   if(status.claude){modelStatus.hidden=true;return;}
   modelStatus.hidden=false;
   if(status.synthesisAvailable){
     modelStatus.dataset.state='ready';
     modelStatus.textContent='AI model configured ('+(status.model||'default')+'). This checks configuration only; ask a web research question to test the connection.';
   }else{
     modelStatus.dataset.state='unavailable';
     const reason=status.message||'Set OPENAI_API_KEY and BOILERMECH_ENABLE_CLOUD_WEB_AI=1 in the Python Server environment.';
     modelStatus.textContent='Python Server connected. Web search can work, but AI synthesis is not enabled. '+reason;
   }
 }

 // Cloud-model status is intentionally not polled in the local-first build.
 // Internal fee search works without an API key.
 let currentScope='local';
 let pendingRequest=null;
 const setScope=scope=>{
   currentScope=scope;
   document.getElementById('aiUseFilters').disabled=scope==='web';
   document.querySelectorAll('.ai-scope-btn').forEach(btn=>btn.classList.toggle('active',btn.dataset.scope===scope));
   const map={auto:'Auto mode: search internal records and live web evidence when needed',local:'Internal mode: search your logistics records only',web:'Web mode: search external websites and cite evidence'};
   document.getElementById('aiScopeInfo').textContent=map[scope]||map.auto;
 };
 document.querySelectorAll('.ai-scope-btn').forEach(b=>b.addEventListener('click',()=>setScope(b.dataset.scope)));
 setScope('local');
 document.getElementById('aiClearConversation').addEventListener('click',()=>{pendingRequest?.abort();pendingRequest=null;askBtn.disabled=false;chatHistory.length=0;writeStorage(CHAT_KEY,chatHistory);result.innerHTML='';document.getElementById('aiWelcome').classList.remove('hide');});
 // The core site attaches tab listeners before this add-on; manage the AI panel separately.
 const nativeChooseView=chooseView;
 function openAI(){
   ACTIVE_VIEW='assistant';
   document.querySelectorAll('.viewtabs .viewtab').forEach(el=>{
     const active=el.dataset.view==='assistant';
     el.classList.toggle('active',active);
     el.setAttribute('aria-selected',String(active));
   });
   for(const id of ['timelineShell','insightsView','tableView','invoiceView','manageView','stagePills','emptyAll'])
     document.getElementById(id)?.classList.add('hide');
   document.querySelector('.controlbar')?.classList.add('hide');
   panel.classList.remove('hide');
   q.focus();checkResearchMode();
 }
 // Native click for non-AI tabs is already registered in the original website.
 tabs.addEventListener('click',e=>{ if(e.target.closest('[data-view="assistant"]')) {e.preventDefault();e.stopImmediatePropagation();openAI();} },true);
 // Native tabs and other controls only hide AI when explicitly switching views.
 tabs.querySelectorAll('.viewtab:not([data-view="assistant"])').forEach(el=>{
   el.addEventListener('click',()=>panel.classList.add('hide'));
 });
 // AI buttons deliberately do not trigger any global tab action.
 panel.querySelectorAll('[data-ai-ask]').forEach(b=>b.addEventListener('click',()=>{if(b.hasAttribute('data-ai-web'))setScope('web');q.value=b.dataset.aiAsk;submit();}));
 panel.addEventListener('click',e=>{const b=e.target.closest('[data-ai-follow]');if(!b)return;q.value=b.dataset.aiFollow;submit();});
 for(const entry of chatHistory){
   if(entry.mode==='ai'){result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(entry.question)}</div>`);renderAI({answer:entry.answer,refs:entry.refs||{},followups:[],steps:[],saved:true});continue;}
   result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(entry.question)}</div><article class="ai-result ai-history-entry"><div class="ai-answer-header"><span class="ai-label" style="color:#0b827b">Saved conversation · ${escapeHtml(entry.mode)}</span><p>${escapeHtml(entry.answer)}</p></div></article>`);
 }
 if(chatHistory.length)document.getElementById('aiWelcome').classList.add('hide');
 // 1C33: attach supplier quotations — the AI opens a new quotation and reads each file into it (Map supplier quote)
 let attached=[];const fileIn=document.getElementById('aiFiles'),chips=document.getElementById('aiFileChips');
 if(!document.getElementById('aiFileCss')){const st=document.createElement('style');st.id='aiFileCss';st.textContent='#aiView .ai-form{flex-wrap:wrap}#aiView .ai-attach{border:1px solid rgba(11,129,124,.35);border-radius:10px;background:transparent;font-size:18px;min-width:46px;min-height:44px;cursor:pointer}#aiView .ai-attach:hover{background:rgba(11,129,124,.08)}#aiView .ai-files{flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:6px}#aiView .ai-file-chip{display:inline-flex;align-items:center;gap:4px;padding:4px 4px 4px 10px;border-radius:999px;background:rgba(11,129,124,.1);font-size:12.5px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#aiView .ai-file-chip button{border:0;background:none;font-size:16px;width:26px;height:26px;cursor:pointer;color:inherit}#aiView .ai-files small{opacity:.75;font-size:12px}';document.head.appendChild(st)}
 const drawFiles=()=>{chips.hidden=!attached.length;q.required=!attached.length;
   chips.innerHTML=attached.map((f,i)=>`<span class="ai-file-chip">${escapeHtml(f.name)}<button type="button" data-ai-unfile="${i}" aria-label="Remove ${escapeHtml(f.name)}">×</button></span>`).join('')+(attached.length?`<small>Ask e.g. “Create a quotation from these” — or just press Ask</small>`:'');};
 document.getElementById('aiAttach').addEventListener('click',()=>fileIn.click());
 fileIn.addEventListener('change',()=>{attached=[...attached,...fileIn.files].slice(0,6);fileIn.value='';drawFiles();q.focus();});
 chips.addEventListener('click',e=>{const b=e.target.closest('[data-ai-unfile]');if(!b)return;attached.splice(+b.dataset.aiUnfile,1);drawFiles();});
 async function quotationFromFiles(files,question){
   result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(question||'Create a quotation from these supplier quotations')}<br><small>📎 ${files.map(f=>escapeHtml(f.name)).join(' · ')}</small></div>`);
   document.getElementById('aiWelcome')?.classList.add('hide');
   const say=html=>result.insertAdjacentHTML('beforeend',`<div class="ai-answer ai-answer-ai"><div class="ai-answer-body">${html}</div></div>`);
   const tab=document.querySelector('.viewtab[data-view="quotation"]:not(.bm-access-denied):not([disabled])');
   if(!tab){say('You need Quotation access to create a quotation.');return;}
   tab.click();const frame=document.getElementById('quotationFrame');
   let fn=null;for(let i=0;i<80&&!fn;i++){try{fn=frame&&frame.contentWindow&&frame.contentWindow.bmQuotationFromFiles}catch(_){}if(!fn)await new Promise(r=>setTimeout(r,250));}
   if(!fn){say('The Quotation page did not open — open Quotation and use “Map supplier quote” for each file.');return;}
   say(`Creating a new quotation and reading <b>${files.length}</b> supplier quotation${files.length>1?'s':''} into it, one supplier each. For every file the matched fees are shown first — check them and press <b>Apply</b> (or Cancel to skip that file). When the normal reading does not add up to the supplier’s printed total, Claude reads the file and its reading is used only if it adds up.`);
   try{await fn(files);}catch(err){say('Could not create the quotation: '+escapeHtml(err.message||String(err)));}
 }
 form.addEventListener('submit',e=>{e.preventDefault();
   if(attached.length){const files=attached;attached=[];drawFiles();const question=q.value.trim();q.value='';quotationFromFiles(files,question);return;}
   submit();});
 q.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit?form.requestSubmit():form.dispatchEvent(new Event('submit',{cancelable:true}));}});
 result.addEventListener('click',e=>{const b=e.target.closest('[data-ai-ref]');if(b){e.preventDefault();openRef(b.dataset.aiRef);return;}
   const c=e.target.closest('[data-ai-copy]');if(c){const art=c.closest('.ai-result');const txt=art?.dataset.raw||art?.innerText||'';navigator.clipboard?.writeText(txt).then(()=>{c.textContent='Copied ✓';setTimeout(()=>c.textContent='Copy',1500)}).catch(()=>{});}});

 function verifyLocalAnswer(data){
   if(data.strictFeeType!=='bill_of_lading')return;
   const stages=data.filters?.stage||[];
   const sources=data.sources;
   if(!Array.isArray(sources)||data.recordCount!==sources.length||
      sources.some(row=>row.feeType!=='bill_of_lading'||(stages.length&&!stages.includes(row.stage)))){
     throw Error('B/L evidence was incomplete or outside the requested scope. Refresh the app or retry.');
   }
 }

 function renderLocal(data){
   const warnings=[...new Set((data.warnings||[]).map(x=>String(x||'').trim()).filter(Boolean))];
   const warningsHtml=warnings.length?`<details class="ai-compact-notes"><summary>Analysis notes (${Math.min(warnings.length,3)})</summary><ul>${warnings.slice(0,3).map(x=>`<li>${escapeHtml(x.replace(/^[⚠!\s]+/,''))}</li>`).join('')}</ul></details>`:'';
   const chart=(data.chart||[]).slice(0,18);
   const max=Math.max(...chart.map(x=>x.amount||0),1);
   const breakdown=chart.length ? `<details class="ai-details-collapse"><summary>Cost breakdown · ${escapeHtml((data.filters?.metric||'net').toUpperCase())}</summary>${chart.map(row=>{
      const amount=row.amount;
      const value=row.amountDisplay || (amount==null ? (row.lines!=null ? row.lines+' lines' : '—') : money(amount));
      return `<div class="ai-row"><span class="name">${escapeHtml(row.name)}</span><div class="ai-bar"><i style="width:${Math.max(0,(amount||0)/max*100).toFixed(1)}%"></i></div><span class="value">${escapeHtml(value)}</span></div>`;
   }).join('')}</details>` : '';
   const evidence=(data.sources||[]);
   const sourceLine=r=>{
     const metric=data.filters?.metric||'net';const amountValue=metric==='gross'?r.grossRM:metric==='sst'?r.sstRM:r.netRM;
     const amount=amountValue==null?'Not recorded':money(amountValue);
     return `<li class="ai-evidence-line"><div class="ai-evidence-primary"><strong>${escapeHtml(r.description||'Fee record')}</strong><small>${escapeHtml(r.shipment)} · ${escapeHtml(r.supplier)} · ${escapeHtml(r.code||'')}</small></div><div class="ai-evidence-secondary"><b>${escapeHtml(amount)}</b><small>${escapeHtml(r.invoiceRef||'No invoice ref')} · ${escapeHtml(r.invoiceDate||'Date not recorded')} · ${escapeHtml(r.sourceDocument||'Source not linked')}${r.sourcePages?' p.'+escapeHtml(r.sourcePages):''}</small></div><button type="button" data-ai-source="${escapeHtml(r.id)}">View fee</button></li>`;
   };
   const firstEvidence=evidence.slice(0,6).map(sourceLine).join('');
   const restEvidence=evidence.length>6?`<details class="ai-more-evidence"><summary>Show ${evidence.length-6} more records</summary><ol class="ai-evidence-list" start="7">${evidence.slice(6).map(sourceLine).join('')}</ol></details>`:'';
   const sources=`<ol class="ai-evidence-list">${firstEvidence}</ol>${restEvidence}`;
   const findingsHtml=(data.keyFindings||[]).length ? `<details class="ai-details-collapse"><summary>Supporting findings</summary><ul class="ai-simple-list">${data.keyFindings.slice(0,5).map(x=>`<li>${escapeHtml(x)}</li>`).join('')}</ul></details>` : '';
   const coverage=data.evidenceCoverage||{};
   const coverageHtml=data.intent==='price_history'?'':`<details class="ai-details-collapse"><summary>Evidence coverage</summary><div class="ai-coverage"><span>${escapeHtml(coverage.invoiceRefs??0)} invoice references</span><span>${escapeHtml(coverage.sourceDocuments??0)} source documents</span><span>${escapeHtml(coverage.withInvoiceDate??0)} dated fee lines</span><span>${escapeHtml(data.recordCount||0)} matching fee lines</span></div></details>`;
   const scenarioRows=(data.quotationScenarios||[]);
   const scenariosHtml=scenarioRows.length?`<details class="ai-details-collapse"><summary>Quotation alternatives (compare separately)</summary><div class="ai-scenarios">${scenarioRows.map(r=>`<div><strong>${escapeHtml(r.name)}</strong><span>${escapeHtml(r.amountDisplay||'Not available')}</span><small>${escapeHtml(r.priced??0)}/${escapeHtml(r.lines??0)} priced lines</small></div>`).join('')}</div></details>`:'';
   const ph=data.priceHistory;
   const phMoney=v=>v==null?'—':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
   const priceHistoryHtml=ph&&ph.stats?`<section class="ai-ph"><div class="ai-ph-stats"><div><small>Median</small><b>${phMoney(ph.stats.median)}</b></div><div><small>Usual range</small><b>${phMoney(ph.stats.p25)} – ${phMoney(ph.stats.p75)}</b></div><div><small>Lowest – highest</small><b>${phMoney(ph.stats.min)} – ${phMoney(ph.stats.max)}</b></div><div><small>Latest</small><b>${phMoney(ph.stats.latest?.unitRate)}</b><em>${escapeHtml(ph.stats.latest?.date||'')} · ${escapeHtml(ph.stats.latest?.supplier||'')}</em></div></div><div class="ai-compare-scroll"><table class="ai-compare-table"><thead><tr><th>Date</th><th>Unit price</th><th>Supplier</th><th>Fee as recorded</th><th>Route</th></tr></thead><tbody>${(ph.results||[]).map(r=>`<tr><td>${escapeHtml(r.date||'—')}</td><td><b>${phMoney(r.unitRate)}</b>${r.uom?' / '+escapeHtml(r.uom):''}</td><td>${escapeHtml(r.supplier||'—')}</td><td>${escapeHtml(r.fee)}</td><td>${escapeHtml((r.origin||'?')+' → '+(r.dest||'?'))}</td></tr>`).join('')}</tbody></table></div><p class="ai-compare-note">Fee names are matched by meaning (B/L = BL fee = Bill of Lading). Open AI Verification → Price history to lock or release conditions.</p></section>`:'';
   const comparisonRows=data.intent==='price_history'?[]:(Array.isArray(data.comparisonTable)?data.comparisonTable:[]);
   const comparisonHtml=comparisonRows.length ? `<section class="ai-compare-result"><h4>${data.comparisonDimension==='stage'?'Cost by operational stage':'Recorded amounts by supplier'}</h4>
     <div class="ai-compare-scroll"><table class="ai-compare-table"><thead><tr><th>${data.comparisonDimension==='stage'?'Stage':'Supplier'}</th><th>Basis</th><th>Fee lines</th><th>Priced</th><th>${escapeHtml((data.filters?.metric||'net').toUpperCase())} RM</th></tr></thead><tbody>
     ${comparisonRows.map(r=>`<tr><td>${escapeHtml(r.name)}</td><td>${escapeHtml(r.basis)}</td><td>${escapeHtml(r.count)}</td><td>${escapeHtml(r.priced)} / ${escapeHtml(r.count)}</td><td>${escapeHtml(r.totalDisplay)}</td></tr>`).join('')}
     </tbody></table></div><p class="ai-compare-note">Totals show recorded fee lines within the selected scope. Different stages include different services. Quotation alternatives must not be added together or ranked without matching scope.</p></section>`:'';
   const decisionHtml='';
   const answerHtml=`<article class="ai-result"><div class="ai-answer-header"><span class="ai-label" style="color:#0b827b">${data.modelNarrated?'AI-assisted decision analysis':'Local decision analysis'} · ${escapeHtml(data.recordCount)} matching fees</span><h3>${escapeHtml(data.title)}</h3></div><div class="ai-answer-body"><p class="ai-lead">${escapeHtml(data.answer)}</p>${plusTableHtml(data)}${priceHistoryHtml}${comparisonHtml}<div class="ai-money-grid" ${data.recordCount&&data.intent!=='price_history'?'':'hidden'}><div class="ai-money"><span>Actual · ${escapeHtml((data.filters?.metric||'net').toUpperCase())} RM</span><strong>${escapeHtml(data.actual?.amountDisplay)}</strong><small>${escapeHtml(data.actual?.priced)} of ${escapeHtml(data.actual?.lines)} lines with amounts</small></div><div class="ai-money quote"><span>Quotation · ${escapeHtml((data.filters?.metric||'net').toUpperCase())} RM</span><strong>${data.quotation?.lines ? (data.quotation?.lines===1?escapeHtml(data.quotation.amountDisplay):'Compare scenarios below') : 'Not available'}</strong><small>${escapeHtml(data.quotation?.lines)} quote lines; never combine competing options</small></div></div>${warningsHtml}${findingsHtml}${scenariosHtml}${breakdown}${coverageHtml}${data.intent==='price_history'?'':`<div class="ai-section-title">Fee evidence · ${escapeHtml(evidence.length)} shown / ${escapeHtml(data.recordCount)} matched</div>${evidence.length?sources:'<p class="ai-empty-state">No matching fee records.</p>'}`}${(data.suggestions||[]).length?`<div class="ai-followups"><span>Ask next</span>${data.suggestions.slice(0,4).map(x=>`<button type="button" data-ai-follow="${escapeHtml(x)}">${escapeHtml(x)}</button>`).join('')}</div>`:''}<p class="ai-footnote">${escapeHtml(data.engine||'BoilerMech AI')} · Values use the latest saved local database.</p></div></article>`;
   result.insertAdjacentHTML('beforeend',answerHtml);
   const newAnswer=result.lastElementChild;
   newAnswer.querySelectorAll('[data-ai-source]').forEach(b=>b.addEventListener('click',()=>{
      const id=Number(b.dataset.aiSource);
      if(typeof detail==='function'){ detail(id); return; }
      const item=window.byId?.get(id); if(item) alert(JSON.stringify(item,null,2));
   }));
 }
 // 1C23: a plain table for the direct answers (cost per km, project ranking, invoices, cheapest supplier)
 function plusTableHtml(data){const t=data&&data.plusTable;if(!t||!Array.isArray(t.rows)||!t.rows.length)return '';
   const num=v=>/^-?[\d,]+(\.\d+)?$/.test(String(v));
   return `<section class="ai-compare-result"><div class="ai-compare-scroll"><table class="ai-compare-table"><thead><tr>${(t.columns||[]).map(c=>`<th>${escapeHtml(c)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r=>`<tr>${r.map(c=>`<td${num(c)?' style="text-align:right;white-space:nowrap"':''}>${escapeHtml(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;}
 // A limited, XSS-safe renderer for model prose: headings, paragraphs, lists, emphasis, citations.
 function formatResearchProse(raw, sources){
   // Keep untrusted source text escaped; make long passages readable and extracts collapsible.
   const allowed=(sources||[]);
   const inline=(text)=>{
     let html=escapeHtml(text);
     html=html.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
     html=html.replace(/\[([1-9]\d?)\]/g,(full,n)=>{
       const src=allowed[Number(n)-1];
       const url=src?.url||'';
       return /^https?:\/\//i.test(url)?`<a class="ai-cite-marker" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">[${n}]</a>`:full;
     });
     return html;
   };
   const paragraphs=String(raw||'').replace(/\r/g,'').split(/\n+/);
   let output='', list='', pendingSource='';
   const closeList=()=>{if(list){output+=`</${list}>`;list='';}};
   const splitText=(text)=>{
     if(text.length<=540)return [text];
     const sentences=text.match(/[^.!?。！？]+[.!?。！？]+(?:\s+|$)|[^.!?。！？]+$/g)||[text];
     const parts=[];let buf='';
     for(const sentence of sentences){
       if(buf && (buf+sentence).length>460){parts.push(buf.trim());buf='';}
       if(sentence.length>850){
         if(buf){parts.push(buf.trim());buf='';}
         for(let i=0;i<sentence.length;i+=460)parts.push(sentence.slice(i,i+460).trim());
       }else buf+=sentence;
     }
     if(buf.trim())parts.push(buf.trim());
     return parts.filter(Boolean);
   };
   for(let i=0;i<paragraphs.length;i++){
     const txt=paragraphs[i].trim();if(!txt)continue;
     const sourceHeading=txt.match(/^\*\*(?:Source\s*\[(\d+)\]|来源\s*\[(\d+)\])\s*[:：]\s*(.*?)\*\*$/i);
     if(sourceHeading){
       closeList();
       const n=sourceHeading[1]||sourceHeading[2], label=sourceHeading[3];
       const excerpt=(paragraphs[i+1]||'').trim();
       if(excerpt && !/^#{1,4}\s|^\*\*(?:Source|来源)/i.test(excerpt)) i++;
       output+=`<details class="ai-extract-details"><summary>Source ${escapeHtml(n)} · ${escapeHtml(label)} <span>View extract</span></summary><p>${inline(excerpt)}</p></details>`;
       continue;
     }
     const heading=txt.match(/^#{1,4}\s+(.+)$/);
     if(heading){closeList();output+=`<h4>${inline(heading[1])}</h4>`;continue;}
     const ul=txt.match(/^[-*•]\s+(.+)$/);
     const ol=txt.match(/^\d+[.)]\s+(.+)$/);
     if(ul||ol){const desired=ul?'ul':'ol';if(list!==desired){closeList();output+=`<${desired}>`;list=desired;}output+=`<li>${inline((ul||ol)[1])}</li>`;continue;}
     closeList();for(const part of splitText(txt))output+=`<p>${inline(part)}</p>`;
   }
   closeList();
   return output||'<p>Unable to answer reliably from currently retrieved pages.</p>';
 }
 function renderWeb(data){
   const allSources=data.sources||[];
   const refs=allSources.map((src,i)=>`<li class="ai-research-source"><span class="ai-research-ref">[${i+1}]</span><div><strong>${escapeHtml(src.title||src.site||'Source')}</strong><small>${escapeHtml(src.site||'')}${src.published?' · '+escapeHtml(src.published):''}</small></div><a href="${/^https?:\/\//i.test(src.url||'')?escapeHtml(src.url):'#'}" target="_blank" rel="noopener noreferrer">Open</a></li>`).join('');
   const note=data.researchNote?`<p class="ai-research-note">${escapeHtml(data.researchNote)}</p>`:'';
   const warning=!allSources.length?'<p class="ai-research-note">No confirmed sources available for this request.</p>':'';
   const answer=formatResearchProse(data.answer||'',allSources);
   const html=`<article class="ai-result ai-research-result">
      <div class="ai-answer-header"><span class="ai-label">${data.researchSynthesis?'AI-synthesized answer':'Source evidence only'}</span><h3>${escapeHtml(data.researchSynthesis?'Detailed research answer':'Source review · connect AI for full analysis')}</h3></div>
      <div class="ai-answer-body"><div class="ai-natural-answer">${answer}</div>${warning}
      ${allSources.length?`<details class="ai-research-details"><summary>Sources & evidence · ${allSources.length}</summary><ol>${refs}</ol></details>`:''}
      ${note}</div></article>`;
   result.insertAdjacentHTML('beforeend',html);
 }
 // 1C27: Claude answers — a small, safe markdown renderer (escaped first), with record buttons for [fee:123] etc.
 const REF_RX=/\[((?:fee|quote|review|packing):[\w-]{1,64})\]/g;
 function refChip(ref,refs){const label=(refs&&refs[ref])||ref;const kind=ref.split(':')[0];const icon={fee:'₨',quote:'◇',review:'✓',packing:'▤'}[kind]||'•';
   const short=label.length>34?label.slice(0,33)+'…':label;
   return `<button type="button" class="ai-ref" data-ai-ref="${escapeHtml(ref)}" title="${escapeHtml(label)} — open">${icon} ${escapeHtml(short)}</button>`;}
 function mdInline(t,refs){
   let h=escapeHtml(t);
   const codes=[];h=h.replace(/`([^`]+)`/g,(m,c)=>{codes.push(c);return '\u0000'+(codes.length-1)+'\u0000';});
   h=h.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?!\w)/g,'$1<em>$2</em>');
   h=h.replace(/\[([^\]]{1,120})\]\((https?:\/\/[^\s)]+)\)/g,(m,txt,url)=>`<a href="${url}" target="_blank" rel="noopener noreferrer">${txt}</a>`);
   h=h.replace(REF_RX,(m,ref)=>refChip(ref,refs));
   return h.replace(/\u0000(\d+)\u0000/g,(m,i)=>`<code>${codes[Number(i)]}</code>`);}
 function md(raw,refs){
   const lines=String(raw||'').replace(/\r/g,'').split('\n');let out='',i=0,list='';
   const close=()=>{if(list){out+=`</${list}>`;list='';}};
   while(i<lines.length){const ln=lines[i];const t=ln.trim();
     if(/^```/.test(t)){close();let code='';i++;while(i<lines.length&&!/^```/.test(lines[i].trim())){code+=lines[i]+'\n';i++;}i++;out+=`<pre class="ai-code">${escapeHtml(code)}</pre>`;continue;}
     if(/^\|.*\|\s*$/.test(t)&&i+1<lines.length&&/^\|?\s*:?-{2,}/.test(lines[i+1].trim())){close();
       const cells=r=>r.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim());const head=cells(t);i+=2;const body=[];
       while(i<lines.length&&/^\|.*\|\s*$/.test(lines[i].trim())){body.push(cells(lines[i]));i++;}
       const num=c=>/^(RM\s?)?-?[\d,]+(\.\d+)?%?$/.test(c.replace(/\*\*/g,''));
       out+=`<div class="ai-compare-scroll"><table class="ai-compare-table ai-md-table"><thead><tr>${head.map(c=>`<th>${mdInline(c,refs)}</th>`).join('')}</tr></thead><tbody>${body.map(r=>`<tr>${r.map(c=>`<td${num(c)?' class="num"':''}>${mdInline(c,refs)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;continue;}
     const hd=/^(#{1,4})\s+(.+)$/.exec(t);if(hd){close();out+=`<h4 class="ai-md-h${hd[1].length}">${mdInline(hd[2],refs)}</h4>`;i++;continue;}
     const ul=/^[-*•]\s+(.+)$/.exec(t),ol=/^\d+[.)]\s+(.+)$/.exec(t);
     if(ul||ol){const want=ul?'ul':'ol';if(list!==want){close();out+=`<${want}>`;list=want;}out+=`<li>${mdInline((ul||ol)[1],refs)}</li>`;i++;continue;}
     if(/^(-{3,}|\*{3,})$/.test(t)){close();out+='<hr>';i++;continue;}
     if(!t){close();i++;continue;}
     close();let para=t;i++;
     while(i<lines.length&&lines[i].trim()&&!/^(#{1,4}\s|[-*•]\s|\d+[.)]\s|\||```)/.test(lines[i].trim())){para+='\n'+lines[i].trim();i++;}
     out+=`<p>${mdInline(para,refs).replace(/\n/g,'<br>')}</p>`;}
   close();return out;}
 function openRef(ref){
   const [kind,id]=String(ref).split(':');
   const tab=v=>document.querySelector(`.viewtab[data-view="${v}"]`);
   if(kind==='fee'){if(typeof detail==='function')detail(Number(id));return;}
   if(kind==='quote'||kind==='review'){
     const view=kind==='quote'?'quotation':'verification',frame=document.getElementById(kind==='quote'?'quotationFrame':'verificationFrame');
     tab(view)?.click();panel.classList.add('hide');
     const hash=(kind==='quote'?'quote=':'review=')+id;
     if(frame){try{if(frame.contentWindow&&frame.contentWindow.location.pathname.endsWith('.html'))frame.contentWindow.location.hash=hash;else frame.src=frame.src.split('#')[0]+'#'+hash;}catch(_){frame.src=frame.src.split('#')[0]+'#'+hash;}}
     return;}
   if(kind==='packing'){tab('packing')?.click();panel.classList.add('hide');let n=0;const t=setInterval(()=>{if(window.BMPackingPage?.openSaved){clearInterval(t);window.BMPackingPage.openSaved(id);}else if(++n>40)clearInterval(t);},150);}
 }
 function renderAI(data){
   const refs=data.refs||{};
   const steps=(data.steps||[]);
   const stepsHtml=steps.length?`<details class="ai-steps"><summary>Looked up ${steps.length} ${steps.length===1?'source':'sources'} · ${escapeHtml([...new Set(steps.map(s=>s.label))].slice(0,4).join(' · '))}</summary><ol>${steps.map(s=>`<li><b>${escapeHtml(s.label)}</b>${Object.keys(s.input||{}).length?` <small>${escapeHtml(Object.entries(s.input).map(([k,v])=>k+': '+(typeof v==='object'?JSON.stringify(v):v)).join(' · ').slice(0,180))}</small>`:''}</li>`).join('')}</ol></details>`:'';
   const follow=(data.followups||[]).length?`<div class="ai-followups"><span>Ask next</span>${data.followups.map(x=>`<button type="button" data-ai-follow="${escapeHtml(x)}">${escapeHtml(x)}</button>`).join('')}</div>`:'';
   const notice=data.aiNotice?`<p class="ai-research-note">${escapeHtml(data.aiNotice)}</p>`:'';
   const web=(data.webSources||[]).filter(x=>/^https?:\/\//i.test(x.url||''));
   const webHtml=web.length?`<details class="ai-steps"><summary>Web sources · ${web.length}</summary><ol>${web.map(x=>`<li><a href="${escapeHtml(x.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(x.title||x.url)}</a></li>`).join('')}</ol></details>`:'';
   const html=`<article class="ai-result ai-claude-result"><div class="ai-answer-header"><span class="ai-label">${data.saved?'Saved answer':'BoilerMech AI'}</span><button type="button" class="ai-copy" data-ai-copy>Copy</button></div><div class="ai-answer-body ai-md">${md(data.answer,refs)}</div>${stepsHtml}${webHtml}${follow}${notice}${data.model?`<p class="ai-footnote">Claude · ${escapeHtml(data.model)} · figures come from your records; check important ones with the record buttons.</p>`:''}</article>`;
   result.insertAdjacentHTML('beforeend',html);
   const art=result.lastElementChild;art.dataset.raw=String(data.answer||'').replace(REF_RX,'');
 }
 async function submit(){
   const question=q.value.trim(); if(!question||pendingRequest) return;
   if(location.protocol==='file:'){ result.insertAdjacentHTML('beforeend',`<div class="ai-service-hint">AI needs the local Python Server. Run <strong>START_HERE_WINDOWS.bat</strong> and open <strong>http://127.0.0.1:18765</strong>. Your existing records remain available in Journey and Data Table.</div>`); return;}
   const scope=currentScope;
   const request=new AbortController();
   pendingRequest=request;
   const timeout=setTimeout(()=>request.abort(),200000);   // 1C27: Claude may look up several sources
   const job='ai'+Math.random().toString(36).slice(2,12);let poll=null;
   askBtn.disabled=true; document.getElementById('aiWelcome').classList.add('hide');
   result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(question)}</div><div class="ai-loading"><div class="ai-spin"></div><span class="ai-loading-text">Thinking…</span></div>`);
   const loading=result.lastElementChild;
   q.value='';
   poll=setInterval(async()=>{try{const r=await fetch('/api/scan/progress?job='+job,{cache:'no-store'});const p=await r.json();const st=String(p.stage||'');if(st.startsWith('ai:')){const el=loading.querySelector('.ai-loading-text');if(el)el.textContent=st.slice(3)+'…';}}catch(_){}} ,1200);
   let ids=null;
   try{
     if(document.getElementById('aiUseFilters').checked && scope!=='web' && typeof RECORDS!=='undefined' && typeof matches==='function') ids=RECORDS.filter(r=>matches(r)).map(r=>r.id);
     const response=await fetch('/api/assistant',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-Scan-Job':job},body:JSON.stringify({question,recordIds:ids,scope,history:chatHistory.slice(-6).map(h=>({question:h.question,answer:h.answer})),memory:scope==='web'?'':aiMemoryInput.value.trim()}),signal:request.signal});
     const data=await response.json(); if(!response.ok) throw new Error(data.error||`HTTP ${response.status}`);
     if(pendingRequest!==request)return;
     loading.remove();
     if(data.mode==='ai'){renderAI(data);}
     else{
       if(data.mode==='local') verifyLocalAnswer(data);
       if(data.aiNotice)result.insertAdjacentHTML('beforeend',`<div class="ai-service-hint">${escapeHtml(data.aiNotice)} — answered with the built-in engine.</div>`);
       if(data.mode==='web') renderWeb(data); else renderLocal(data);}
     chatHistory.push({question,answer:String(data.answer||'').slice(0,6000),mode:data.mode==='ai'?'ai':data.mode==='web'?'web':'local',refs:data.mode==='ai'?(data.refs||{}):undefined,when:new Date().toISOString()});
     if(chatHistory.length>30)chatHistory.splice(0,chatHistory.length-30);
     writeStorage(CHAT_KEY,chatHistory);
   }catch(err){
     if(pendingRequest!==request)return;
     loading.remove();
     const message=err.name==='AbortError'
       ? 'The answer took too long. Try a narrower question (one project, one fee or one period) and ask again.'
       : err instanceof SyntaxError?'The server returned an invalid response. Refresh the page and retry.':err instanceof TypeError?'Could not reach the local server. Check that the Windows starter is running.':err.message;
     result.insertAdjacentHTML('beforeend',`<div class="ai-service-hint" role="alert">${escapeHtml(message)}</div>`);
   }finally{
     clearTimeout(timeout);if(poll)clearInterval(poll);
     if(pendingRequest===request){pendingRequest=null;askBtn.disabled=false;}
   }
 }
})();
