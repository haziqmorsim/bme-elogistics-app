/* PDF evidence management, stored locally by server. Original record source references remain immutable. */
(()=>{
'use strict';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let docs=[], linked={}, wantedName='', wantedPages='';
const $=id=>document.getElementById(id);
function safeServer(){return /^https?:$/.test(location.protocol);}
const block=document.createElement('div');block.id='bmPdfModal';block.className='bm-pdf-modal';block.hidden=true;
block.innerHTML=`<section class="bm-pdf-panel" role="dialog" aria-modal="true" aria-labelledby="bmPdfTitle"><header class="bm-pdf-header"><div><span class="bm-pdf-kicker">DOCUMENT EVIDENCE</span><h2 id="bmPdfTitle">Invoice PDF Library</h2><p>Upload originals, find the exact source filename and open the PDF for verification.</p></div><button class="bm-pdf-close" id="bmPdfClose" aria-label="Close PDF Library">×</button></header><div class="bm-pdf-body"><div id="bmPdfReference" class="bm-pdf-ref" hidden></div><div class="bm-pdf-upload"><label for="bmPdfFile">Add original PDF <span>PDF only · up to 25 MB</span></label><div class="bm-pdf-controls"><input id="bmPdfFile" type="file" accept=".pdf,application/pdf"><button id="bmPdfUpload" type="button">Upload PDF</button></div><small>Files stay on this computer's Python server. Uploading does not change any fee amount, classification, invoice reference or source page.</small></div><div class="bm-pdf-search"><label for="bmPdfSearch">Search by original filename</label><div class="bm-pdf-controls"><input id="bmPdfSearch" type="search" placeholder="Search original or normalized filename"><button id="bmPdfRefresh" type="button" class="subtle">Refresh</button></div></div><div class="bm-pdf-status" id="bmPdfStatus" role="status"></div><div id="bmPdfResults" class="bm-pdf-results"></div></div></section>`;
document.body.appendChild(block);
const styles=document.createElement('style');styles.id='bm-pdf-library-style';styles.textContent=`
/* Stage-specific service headers: the 01A/01B family shares stage 01 accent; 02A/02B shares stage 02. */
#timelineShell .lane .group-title{border-left:4px solid var(--accent)!important;border-color:color-mix(in srgb,var(--accent),#344e60 62%)!important;background:color-mix(in srgb,var(--accent),#183244 18%)!important;color:#eff8fd!important;}
#timelineShell .lane .group-title .sn{background:var(--accent)!important;border:1px solid color-mix(in srgb,var(--accent),white 19%)!important;color:#fff!important;}
#timelineShell .lane .group-title .n{background:color-mix(in srgb,var(--accent),#1a384c 48%)!important;color:#f5fbff!important;border:1px solid color-mix(in srgb,var(--accent),white 19%)!important;}
html:not([data-theme="dark"]) #timelineShell .lane .group-title{background:color-mix(in srgb,var(--accent),white 88%)!important;color:#1d3748!important;border-color:color-mix(in srgb,var(--accent),white 55%)!important;}
.bm-pdf-modal[hidden]{display:none!important}.bm-pdf-modal{position:fixed;inset:0;background:#051421c9;z-index:4000;display:flex;align-items:center;justify-content:center;padding:20px}.bm-pdf-panel{width:min(920px,100%);max-height:91vh;overflow:auto;background:#142b3c;color:#f0f8ff;border:1px solid #3e6175;border-radius:19px;box-shadow:0 24px 70px #0008}.bm-pdf-header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;background:linear-gradient(100deg,#153c51,#155d66);padding:22px 26px}.bm-pdf-kicker{font-size:11px;letter-spacing:.14em;color:#82e3d8;font-weight:850}.bm-pdf-header h2{margin:7px 0;font-size:25px;color:#fff}.bm-pdf-header p{color:#c5deeb;font-size:13px;margin:0;line-height:1.5}.bm-pdf-close{border:1px solid #668a9a;background:#244b62;color:white;border-radius:9px;padding:8px 14px;font-size:22px}.bm-pdf-body{padding:22px 26px;display:grid;gap:17px}.bm-pdf-upload,.bm-pdf-search,.bm-pdf-ref{border:1px solid #47677b;background:#213d51;border-radius:12px;padding:16px}.bm-pdf-ref{border-left:4px solid #62d8c9;line-height:1.7}.bm-pdf-upload label,.bm-pdf-search label{display:block;font-weight:800;color:#e9f8ff;margin-bottom:10px}.bm-pdf-upload label span{color:#a5c5d7;font-size:12px;font-weight:500;margin-left:8px}.bm-pdf-controls{display:flex;flex-wrap:wrap;align-items:center;gap:10px}.bm-pdf-controls input[type=search]{flex:1;min-width:190px}.bm-pdf-controls input{font:inherit;font-size:13px;color:#f3f9ff;background:#102637;border:1px solid #58798d;padding:11px;border-radius:9px;min-width:0}.bm-pdf-controls input[type=file]{flex:1}.bm-pdf-controls button,.bm-pdf-result button,.bm-pdf-detail-button{background:#0f7e81;color:white;border:1px solid #4da8a5;border-radius:9px;padding:10px 15px;font-weight:750;cursor:pointer}.bm-pdf-controls button.subtle{background:#294b61;border-color:#53778c}.bm-pdf-upload small{display:block;color:#b6ccda;margin-top:10px;line-height:1.6}.bm-pdf-status{color:#c5e6ee;font-size:13px}.bm-pdf-status.error{color:#ffb4ad}.bm-pdf-results{display:grid;gap:9px;max-height:40vh;overflow:auto}.bm-pdf-result{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;background:#203c4f;border:1px solid #436579;border-radius:10px;padding:12px 14px}.bm-pdf-result strong{display:block;overflow-wrap:anywhere;color:#f6fcff;font-size:13px}.bm-pdf-result small{display:block;color:#b5cddd;margin-top:5px}.bm-pdf-result.match{border-color:#59cfc0;background:#24504f}.bm-pdf-badge{font-size:11px;background:#2b6862;color:#e5fffa;border-radius:7px;padding:4px 7px;display:inline-block;margin-top:6px}.bm-pdf-detail-box{margin-top:12px;padding:13px;background:#1d4050;border:1px solid #436e76;border-radius:10px}.bm-pdf-detail-box h4{margin:0 0 5px;color:#c1e8f1}.bm-pdf-detail-box p{font-size:12px;color:#c5d9e6;margin:3px 0 10px;overflow-wrap:anywhere}.bm-pdf-detail-button{background:#245c65!important;color:#fff!important}.bm-pdf-linkbutton{margin-left:8px}.bm-pdf-help{font-size:12px;color:#afcbda}@media(max-width:600px){.bm-pdf-body,.bm-pdf-header{padding:14px}.bm-pdf-result{grid-template-columns:1fr}.bm-pdf-controls button{width:100%}}
`;
document.head.appendChild(styles);
function setStatus(message,error=false){$('bmPdfStatus').textContent=message;$('bmPdfStatus').classList.toggle('error',error)}
function normalize(s){return String(s||'').trim().toLowerCase()}
function pdfKey(s){return normalize(s).replace(/\s*\(\d+\)(?=\.pdf$)/i,'')}
function cleanName(s){return String(s||'').trim().replace(/\s*\(\d+\)(?=\.pdf$)/i,'')}
function lookup(){
 const query=pdfKey($('bmPdfSearch').value), exact=normalize(wantedName), key=pdfKey(wantedName);
 const matches=docs.filter(x=>!query||pdfKey(x.original_name).includes(query)||normalize(x.original_name).includes(normalize($('bmPdfSearch').value)));
 const exactMatches=docs.filter(x=>normalize(x.original_name)===exact);
 const canonicalMatches=docs.filter(x=>pdfKey(x.original_name)===key);
 const related=exactMatches.length?exactMatches:canonicalMatches;
 const uniqueRelated=new Set(related.map(d=>d.file_hash)).size===1;
 $('bmPdfResults').innerHTML=matches.map(d=>{
   const same=!!exact&&normalize(d.original_name)===exact;
   const aliases=!!key&&!same&&pdfKey(d.original_name)===key;
   const manual=!!exact&&Number(linked[exact])===d.id;
   return `<div class="bm-pdf-result ${same||manual?'match':''}"><div><strong>${esc(cleanName(d.original_name))}</strong><small>${d.pages} pages · ${(d.size_bytes/1024/1024).toFixed(2)} MB · Uploaded ${esc(d.uploaded_utc.slice(0,10))}</small>${cleanName(d.original_name)!==d.original_name?`<small>Original upload retained for audit</small>`:''}${same?'<span class="bm-pdf-badge">Exact source filename</span>':manual?'<span class="bm-pdf-badge">Verified source link</span>':aliases?'<span class="bm-pdf-badge">Normalized filename match · verify content</span>':''}</div><div class="bm-pdf-actions"><button data-bm-pdf-id="${d.id}" type="button">Open PDF</button>${exact&&!same&&!manual?`<button class="subtle" data-bm-pdf-link="${d.id}" type="button" title="Verify and explicitly link this file">Verify & link</button>`:''}</div></div>`;
 }).join('')||'<p class="bm-pdf-help">No PDF found. Upload the original invoice PDF above.</p>';
 if(exact){
  if(linked[exact]&&docs.some(d=>d.id===Number(linked[exact])))setStatus('Verified source link available. Check the PDF pages.');
  else if(related.length&&uniqueRelated)setStatus('Matching PDF found by original or normalized filename. Verify supplier, invoice number and source page.');
  else if(related.length)setStatus('Several different PDFs match this name. Verify the correct file and link manually.',true);
  else setStatus('No matching original PDF is stored yet. Upload it to link the fee.');
 }
}
async function refresh(){if(!safeServer()){setStatus('Start the Python server and open http://127.0.0.1:18765. PDF storage is not available when opening index.html directly.',true);$('bmPdfResults').innerHTML='';return}
try{const resp=await fetch('/api/pdf-library/files',{cache:'no-store'});if(!resp.ok)throw Error('Library API unavailable ('+resp.status+'). Update server.py and restart Python.');const data=await resp.json();docs=data.files||[];linked=data.links||{};setStatus(docs.length+' document(s) stored locally.');lookup()}catch(e){setStatus('PDF Library connection error: '+e.message,true);$('bmPdfResults').innerHTML=''}}
function open(opts={}){wantedName=opts.name||'';wantedPages=opts.pages||'';$('bmPdfModal').hidden=false;document.body.style.overflow='hidden';$('bmPdfSearch').value=cleanName(wantedName);$('bmPdfReference').hidden=!wantedName;if(wantedName){$('bmPdfReference').innerHTML=`<strong>Source PDF reference</strong><div>Original document: <b>${esc(cleanName(wantedName))}</b></div><div>Recorded source pages: <b>${esc(wantedPages||'Not recorded')}</b><br><small>Audit reference: ${esc(cleanName(wantedName))}</small></div><small>Filename match is not proof of document authenticity. Verify the supplier, invoice number, and fee line inside the PDF.</small>`;}refresh();}
function close(){block.hidden=true;document.body.style.overflow=''}
$('bmPdfClose').addEventListener('click',close);block.addEventListener('click',e=>{if(e.target===block)close();const btn=e.target.closest('[data-bm-pdf-id]');if(btn){const id=Number(btn.dataset.bmPdfId);const item=docs.find(d=>d.id===id);if(!item)return;let page=1;const m=String(wantedPages).match(/\d+/);if(m)page=Number(m[0])||1;const ref='/api/pdf-library/document/'+id+'#page='+page;window.open(ref,'_blank','noopener,noreferrer')}const linker=e.target.closest('[data-bm-pdf-link]');if(linker&&wantedName){const item=docs.find(d=>d.id===Number(linker.dataset.bmPdfLink));if(!item)return;if(!confirm('Link source reference '+wantedName+' to uploaded PDF '+item.original_name+'? Confirm the correct invoice, supplier and pages first.'))return;fetch('/api/pdf-library/link',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source_reference:wantedName,document_id:item.id})}).then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error||'Link failed');await refresh();setStatus('Manual source link saved. The original reference name remains unchanged.')}).catch(er=>setStatus(er.message,true))}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!block.hidden)close()});$('bmPdfSearch').addEventListener('input',lookup);$('bmPdfRefresh').addEventListener('click',refresh);
$('bmPdfUpload').addEventListener('click',async()=>{const f=$('bmPdfFile').files[0];if(!f){setStatus('Select a PDF first.',true);return}if(f.size>25*1024*1024||!f.name.toLowerCase().endsWith('.pdf')){setStatus('Upload a PDF under 25 MB.',true);return}if(!safeServer()){setStatus('Start the Python server before uploading PDFs.',true);return}
setStatus('Uploading '+cleanName(f.name)+'...');try{const resp=await fetch('/api/pdf-library/upload',{method:'POST',headers:{'Content-Type':'application/pdf','X-Original-Filename':encodeURIComponent(f.name)},body:f});const data=await resp.json();if(!resp.ok)throw Error(data.error||'Upload failed');$('bmPdfFile').value='';await refresh();setStatus('Saved original PDF: '+cleanName(data.name)+' ('+data.pages+' pages).')}catch(e){setStatus(e.message,true)}});
document.addEventListener('click',async e=>{
 const btn=e.target.closest('[data-bm-pdf-library]');if(!btn)return;
 e.preventDefault();
 const name=btn.dataset.bmName||'',pages=btn.dataset.bmPages||'';
 if(!name||!safeServer()){open({name,pages});return}
 // A direct linked PDF is opened with one click. Ambiguous/not uploaded evidence
 // goes to the review modal instead of guessing the document.
 const tab=window.open('about:blank','_blank');
 if(tab){try{tab.document.title='Checking invoice evidence…';tab.document.body.textContent='Locating original invoice PDF…'}catch(_){}}
 try{
  const resp=await fetch('/api/pdf-library/resolve?source='+encodeURIComponent(name),{cache:'no-store'});
  if(!resp.ok)throw Error('PDF lookup unavailable');
  const data=await resp.json();
  if((data.status==='linked'||data.status==='unique')&&data.document){
   const page=Math.max(1,Number(String(pages).match(/\d+/)?.[0]||1));
   const url='/api/pdf-library/document/'+data.document.id+'#page='+page;
   if(tab)tab.location.href=url;
   else window.location.href=url;
   return;
  }
  if(tab)tab.close();open({name,pages});
 }catch(err){if(tab)tab.close();open({name,pages});setStatus('Could not open a linked PDF directly: '+err.message,true)}
});
window.BMPdfLibrary={open,refresh};
})();

