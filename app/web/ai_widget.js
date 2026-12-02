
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
      <span class="ai-label">✦ Hybrid logistics research assistant</span>
      <h2 class="ai-title">Ask BoilerMech AI</h2>
      <p class="ai-sub">Ask about your logistics journey, cost records, suppliers, shipment stages, or external market intelligence. Get evidence-based cost recommendations, supplier comparisons and next steps. Internal analysis checks route, equipment, billing unit and source quality before recommending a decision. Live market research is available when the server can access web sources.</p>
    </div>
    <div class="ai-brain" aria-hidden="true">✧</div>
  </header>
  <div class="ai-layout">
    <div class="ai-main">
      <form class="ai-form" id="aiForm">
        <input id="aiQuestion" class="ai-input" type="text" maxlength="1000" required autocomplete="off" aria-label="Ask a question" placeholder="e.g. Show the stage breakdown for MP0776T actual costs, or find the latest Southeast Asia freight market outlook">
        <button class="ai-ask" id="aiAskButton" type="submit">Ask AI ✦</button>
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
          <button class="ai-example" data-ai-ask="Show the stage breakdown for MP0776T actual costs">▦ Show the stage breakdown for MP0776T actual costs</button>
          <button class="ai-example" data-ai-ask="List all Port A B/L fees">▤ List all Port A B/L fees</button>
          <button class="ai-example" data-ai-ask="Which supplier should we choose for comparable quotations on the same lane and fee?">◇ Which supplier should we choose for a comparable fee?</button>
          <button class="ai-example" data-ai-ask="Show the monthly actual cost trend">⌁ Show the monthly actual cost trend</button>
          <button class="ai-example" data-ai-web data-ai-ask="Find the latest Malaysia logistics market outlook">✳ Find the latest Malaysia logistics market outlook</button>
          <button class="ai-example" data-ai-web data-ai-ask="Search for current Southeast Asia freight rate news with evidence">↗ Search for current Southeast Asia freight rate news with evidence</button>
        </div>
      </div>
      <div class="ai-actions-row"><span class="ai-memory-note">Conversation history is saved locally in this browser.</span><button type="button" class="ai-clear" id="aiClearConversation">Clear conversation</button></div>
      <div id="aiResult" aria-live="polite"></div>
    </div>
    <aside class="ai-rail">
      <h3>Decision Research Navigator</h3>
      <p>For stronger answers, include a project, route, supplier or fee. A unit-price comparison needs matching scope and evidence.</p>
      <div class="ai-section-title">Quick investigations</div>
      <button class="ai-example" data-ai-ask="Show invoice dates and evidence for MP0776T">Show invoice dates and evidence for MP0776T</button>
      <button class="ai-example" data-ai-ask="Show the sea freight cost breakdown">Show the sea freight cost breakdown</button>
      <button class="ai-example" data-ai-web data-ai-ask="Search for palm oil logistics market updates in Malaysia">Search for palm oil logistics market updates in Malaysia</button>
      <button class="ai-example" data-ai-web data-ai-ask="Find competitor logistics trends and cite sources">Find competitor logistics trends and cite sources</button>
      <div class="ai-section-title">How it works</div>
      <p>1. Interpret your question<br>2. Search internal logistics records and/or the live web<br>3. Return a grounded answer with evidence<br>4. Show traceable sources for follow-up</p>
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
   result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(entry.question)}</div><article class="ai-result ai-history-entry"><div class="ai-answer-header"><span class="ai-label" style="color:#0b827b">Saved conversation · ${escapeHtml(entry.mode)}</span><p>${escapeHtml(entry.answer)}</p></div></article>`);
 }
 if(chatHistory.length)document.getElementById('aiWelcome').classList.add('hide');
 form.addEventListener('submit',e=>{e.preventDefault(); submit();});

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
 async function submit(){
   const question=q.value.trim(); if(!question||pendingRequest) return;
   if(location.protocol==='file:'){ result.insertAdjacentHTML('beforeend',`<div class="ai-service-hint">AI needs the local Python Server. Run <strong>START_HERE_WINDOWS.bat</strong> and open <strong>http://127.0.0.1:18765</strong>. Your existing records remain available in Journey and Data Table.</div>`); return;}
   const scope=currentScope;
   const request=new AbortController();
   pendingRequest=request;
   const timeout=setTimeout(()=>request.abort(),scope==='local'?25000:40000);
   askBtn.disabled=true; document.getElementById('aiWelcome').classList.add('hide');
   result.insertAdjacentHTML('beforeend',`<div class="ai-user-message">${escapeHtml(question)}</div><div class="ai-loading"><div class="ai-spin"></div>${scope==='local'?'Searching logistics records…':'Searching available evidence…'}</div>`);
   const loading=result.lastElementChild;
   let ids=null;
   try{
     if(document.getElementById('aiUseFilters').checked && scope!=='web' && typeof RECORDS!=='undefined' && typeof matches==='function') ids=RECORDS.filter(r=>matches(r)).map(r=>r.id);
     const response=await fetch('/api/assistant',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,recordIds:ids,scope,history:chatHistory.slice(-6),memory:scope==='web'?'':aiMemoryInput.value.trim()}),signal:request.signal});
     const data=await response.json(); if(!response.ok) throw new Error(data.error||`HTTP ${response.status}`);
     if(pendingRequest!==request)return;
     loading.remove();
     if(data.mode==='local') verifyLocalAnswer(data);
     if(data.mode==='web') renderWeb(data); else renderLocal(data);
     chatHistory.push({question,answer:String(data.answer||'').slice(0,4500),mode:data.mode==='web'?'web':'local',when:new Date().toISOString()});
     if(chatHistory.length>30)chatHistory.splice(0,chatHistory.length-30);
     writeStorage(CHAT_KEY,chatHistory);
   }catch(err){
     if(pendingRequest!==request)return;
     loading.remove();
     const message=err.name==='AbortError'
       ? (scope==='local'?'The logistics data request timed out. Check the local server connection and try again.':'The request timed out. For company records, switch to Logistics data and try again.')
       : err instanceof SyntaxError?'The server returned an invalid response. Refresh the page and retry.':err instanceof TypeError?'Could not reach the local server. Check that the Windows starter is running.':err.message;
     result.insertAdjacentHTML('beforeend',`<div class="ai-service-hint" role="alert">${escapeHtml(message)}</div>`);
   }finally{
     clearTimeout(timeout);
     if(pendingRequest===request){pendingRequest=null;askBtn.disabled=false;}
   }
 }
})();
