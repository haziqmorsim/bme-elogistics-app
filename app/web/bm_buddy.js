/* 1C49 · Ollie — the BoilerMech assistant. A little owl in the corner of every page: click it and a chat opens. It greets
   first, knows which page you are on (the quotation, work order, trip or invoice review you have open — what the page
   shows right now) and answers about it, with the company records behind it (the same AI and tools as the old Ask AI
   page, which it replaces). Without an AI key the built-in engine and the page itself still give an answer.
   All text is English; nothing from an answer runs as HTML. */
(()=>{'use strict';
if(window.BMBuddy||!document.body)return;
const escapeHtml=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const VIEWS={journey:'Journey',insights:'Insights',table:'Data Table',invoice:'Invoice Intelligence',land:'Excel Import Center',quotation:'Jobs',
  verification:'AI Verification',supplier:'Supplier Quotes',packing:'Packing Lists',manage:'Manage Fees',master:'Master List',request:'Request',workorder:'Work Orders',delivery:'Deliveries',lorry:'Quote Data'};
const ROOTS={journey:'timelineShell',insights:'insightsView',table:'tableView',invoice:'invoiceView',land:'landDashboard',supplier:'supplierWorkflowView',
  packing:'packingView',manage:'manageView',master:'masterListView',request:'requestView',workorder:'workOrderView',delivery:'deliveryView'};
const FRAMES={quotation:'quotationFrame',verification:'verificationFrame'};
// what each page is for — shown when there is no AI to explain it, and the questions worth asking there
const HELP={
 quotation:['**+ Create Job** starts a new one. Type the project number: its quotations in Quote Data come in by themselves.','Every supplier has a column. The lowest price is marked, and the totals and SST update by themselves.','**Analysis** shows each fee beside its earlier prices. **Map supplier quote** puts one more quotation into the table.','When it is complete, press **Send to Manager** at the end of the job. Once approved it is locked, and a draft work order is made from it.'],
 lorry:['**Scan quotations** reads the suppliers\' files, one or several: PDF, Excel, a photo or the whole e-mail. Check what was read, then save.','Every line is one project: its suppliers, the lowest price today and how long the prices are good. Click it to see each quotation and its paper.','**Compare** puts the suppliers of one project side by side, and **Start a job** takes them into a job.','**Local Quotes** are the lorry prices inside Malaysia. **Price Requests** asks a supplier for a price with a link.'],
 workorder:['When a job is approved, its work order stands here as a draft. **From approved job** and **Blank work order** start one by hand.','Check it, then press **Issue**: it is locked, and **Print / PDF** makes the paper for the supplier.','After signing, **Upload the signed copy** (a scan or a phone photo) on the issued work order.','**Revise** makes the next revision. The issued copy stays under Earlier issued copies.'],
 request:['New trip: the customer, From and To (the road distance is worked out), the vehicles and how long the price must be valid.','Then scan the suppliers\' quotations — their vehicle rates fall into place — and confirm.','A quoted trip links to its job and, later, its work order.'],
delivery:['New delivery: the trip (From and To — the road distance and the lorry\'s driving time are worked out), the vehicle ordered and the one that came.','Photos: one list by stage — take or attach them; the times fill in from the photos, or press Now.','Driver link: send the driver a link for this delivery\'s photos and times only; stop it any time.'],
 verification:['**+ Scan new invoice**: drop the supplier\'s invoice, one or several. The job is found by the project number on it. One invoice for the trips of several jobs? Then the job stands under each fee.','Each fee stands beside the price of the job. Blue is the same, orange is another price, red was never quoted, purple is a lorry trip without its proof.','**Explain next fee** asks for the reason, or for the delivery order of a trip. Then press **Submit to Manager**.','The manager approves the fees and the invoice, and adds them to Journey.'],
 invoice:['Drop invoices (PDF or photos) — the fee lines, service codes and segments are read for you.','Check the lines, then confirm to add them to the records.'],
 insights:['Totals, charts and the cost map for the records that match the filters.','Change the filters to focus on a project, supplier, route or period.'],
 journey:['Each shipment from factory to site, stage by stage, with the fees paid at each stage.','Use the filters to find a project; click a fee to see its record.'],
 table:['Every fee record that matches the filters, one line each.','Export filtered CSV (top right) gives the same list for Excel.'],
 supplier:['Upload a supplier quotation — the fee lines are read for you — check them and submit for review.','Supplier rate comparison puts the suppliers of a project side by side.'],
 packing:['**Upload packing list** reads an Excel, PDF or scan: weights, CBM and what is in every package.','**Combine** finds half-full packages that can share a crate; **Load plan** puts them on lorries or into containers, in 3D.'],
 land:['Import the Land to Land Excel register; the imported versions are kept and compared.'],
 manage:['Add, edit or archive fee records (with edit rights).'],
 master:['The master list of fee categories and codes used to classify fees.']};
const ASK={
 quotation:['Which supplier is cheapest here?','Explain the fees on this job','Is this rate normal compared with history?'],
 quotationLibrary:['What is waiting for me?','Show the latest jobs','What can I do on this page?'],
 workorder:['Summarise this work order','Does it match its job?','What do I do after it is signed?'],
 workorderList:['Which work orders are still drafts?','How much did we issue this month?','How do I make a work order from a job?'],
delivery:['Which deliveries are still missing photos?','Which lorries were not as ordered?','Where did the lorries wait longest?'],
 deliveryOne:['Summarise this delivery','Which photos are still missing?','Was the lorry as ordered, and how long did it wait?'],
 lorry:['How do I scan a quotation?','Which quotations end soon?','How do I compare the suppliers?'],
 request:['Have we quoted a similar trip before?','What should I do next for this trip?','Which vehicle is right for this cargo?'],
 verification:['Why is this invoice different from the quote?','Which fees still need a reason?','Is this invoice ready to submit?'],
 verificationList:['Which invoice reviews still need attention?','How do I check a new invoice?','What does each review stage mean?'],
 insights:['What stands out in these figures?','Which supplier costs us the most?','Explain the cost map'],
 journey:['Where is the most money spent in the journey?','Explain the journey stages','Which fees belong to each stage?'],
 any:['What can you help me with?','What is THC and why is it charged?','Draft an e-mail asking a supplier to re-quote']};

let user=null,open=false,busy=null,status=null,seq=0;
const KEY=()=>'bm_buddy_chat_v1:'+((user&&(user.id||user.username))||'me');
const store={read(){try{const v=JSON.parse(localStorage.getItem(KEY())||'null');return v&&Array.isArray(v.msgs)?v.msgs.slice(-40):[]}catch(_){return []}},
  write(msgs){try{localStorage.setItem(KEY(),JSON.stringify({at:Date.now(),msgs:msgs.slice(-40)}))}catch(_){}}};
let msgs=[];

// ── the owl ──────────────────────────────────────────────────────────────────────────────────────────────────────
function owl(cls=''){const g='bmbG'+(++seq);
 return `<svg class="bmb-owl ${cls}" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><defs><linearGradient id="${g}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#14b8a6"/><stop offset="1" stop-color="#4f5bd5"/></linearGradient></defs>
 <g class="bmb-bob"><path d="M15.5 18 13 5.5l10.5 7z" fill="#0f766e"/><path d="M48.5 18 51 5.5l-10.5 7z" fill="#3f4fc4"/>
 <path d="M32 8c12.7 0 22 9.3 22 22v8c0 11.6-9.8 19-22 19S10 49.6 10 38v-8C10 17.3 19.3 8 32 8z" fill="url(#${g})"/>
 <ellipse cx="32" cy="44.5" rx="12.5" ry="10" fill="#e6faf6"/><path d="M26 41.5q2 2 4 0M34 41.5q2 2 4 0M30 46.5q2 2 4 0" stroke="#58b3a8" stroke-width="1.4" fill="none" stroke-linecap="round"/>
 <circle cx="23.5" cy="27" r="9.6" fill="#fff7ed"/><circle cx="40.5" cy="27" r="9.6" fill="#fff7ed"/>
 <g class="bmb-eyes"><circle cx="23.5" cy="27.5" r="5.3" fill="#1e293b"/><circle cx="40.5" cy="27.5" r="5.3" fill="#1e293b"/><circle cx="25.3" cy="25.6" r="1.8" fill="#fff"/><circle cx="42.3" cy="25.6" r="1.8" fill="#fff"/></g>
 <g class="bmb-lids"><rect x="17" y="20.8" width="13" height="13.4" rx="6.5" fill="#fff7ed"/><rect x="34" y="20.8" width="13" height="13.4" rx="6.5" fill="#fff7ed"/></g>
 <path d="M29.4 32.6h5.2L32 37.2z" fill="#f59e0b"/><circle cx="16.8" cy="33.6" r="2.1" fill="#fb7185" opacity=".45"/><circle cx="47.2" cy="33.6" r="2.1" fill="#fb7185" opacity=".45"/>
 <path d="M25 56.6c1.2 1.6 3 1.6 4.2 0M34.8 56.6c1.2 1.6 3 1.6 4.2 0" stroke="#f59e0b" stroke-width="2.3" fill="none" stroke-linecap="round"/></g></svg>`}

// ── what the page shows right now ────────────────────────────────────────────────────────────────────────────────
const SKIP=new Set(['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','SVG','CANVAS','IFRAME','OPTION','DATALIST']);
const BLOCK=/^(DIV|P|LI|TR|H[1-6]|SECTION|ARTICLE|HEADER|FOOTER|TABLE|TBODY|THEAD|UL|OL|DL|DT|DD|FORM|FIELDSET|LABEL|BR|ASIDE|NAV|MAIN|DETAILS|SUMMARY|FIGURE|BLOCKQUOTE)$/;
function visible(el){try{if(el.checkVisibility)return el.checkVisibility({checkVisibilityCSS:true});return el.getClientRects().length>0}catch(_){return true}}
function snapshot(root,limit){
 if(!root)return '';let out='',n=0;
 const walk=el=>{
  if(out.length>=limit||++n>6000)return;
  for(let c=el.firstChild;c&&out.length<limit;c=c.nextSibling){
   if(c.nodeType===3){const t=c.nodeValue.replace(/\s+/g,' ');if(t.trim())out+=t;continue}
   if(c.nodeType!==1||SKIP.has(c.tagName.toUpperCase())||c.id==='bmBuddy'||c.getAttribute('aria-hidden')==='true')continue;
   if(c.tagName==='INPUT'||c.tagName==='TEXTAREA'){const v=c.type==='password'?'':String(c.value||'').trim();if(v&&c.type!=='hidden'&&c.type!=='file'){const l=c.getAttribute('aria-label')||c.placeholder||c.name||'';out+=' ['+(l?l+': ':'')+v.slice(0,120)+'] '}continue}
   if(c.tagName==='SELECT'){const o=c.selectedOptions&&c.selectedOptions[0];if(o&&o.textContent.trim())out+=' ['+o.textContent.trim().slice(0,80)+'] ';continue}
   if(!visible(c))continue;
   const b=BLOCK.test(c.tagName);if(b)out+='\n';walk(c);if(b)out+='\n';
  }};
 try{walk(root)}catch(_){}
 return out.replace(/[ \t]+\n/g,'\n').replace(/\n[ \t]+/g,'\n').replace(/\n{2,}/g,'\n').replace(/ {2,}/g,' ').trim().slice(0,limit)}
function view(){return (document.body.dataset.bmView||'journey')}
/** 1D78: Quote Data had no name here ("You're on BoilerMech") and no help. What stands on the screen: the list, a project, a quotation, Compare … */
const quotePage=()=>['requestView','lorryView'].map(id=>document.getElementById(id)).find(e=>e&&visible(e));
function quoteLabel(title){const h=[...(quotePage()?.querySelectorAll('h2,h3')||[])].find(visible),t=h?h.textContent.replace(/\s+/g,' ').trim().slice(0,60):'';return t?title+' \u00b7 '+t:title}
function pageLabel(){const v=view(),title=VIEWS[v]||'BoilerMech';
 try{if(v==='lorry')return quoteLabel(title);if(FRAMES[v]){const w=document.getElementById(FRAMES[v])?.contentWindow;if(w&&typeof w.BMPageContext==='function')return w.BMPageContext()?.label||title}
  const mod=v==='workorder'?window.BMWorkOrders:v==='request'?window.BMTripRequests:v==='delivery'?window.BMDeliveries:null;if(mod&&typeof mod.context==='function')return mod.context()?.label||title}catch(_){}
 return title}
function pageContext(){
 const v=view(),title=VIEWS[v]||'BoilerMech';let facts=null,label=title,text='',sel='';
 try{
  if(FRAMES[v]){const f=document.getElementById(FRAMES[v]);const w=f&&f.contentWindow;const d=f&&f.contentDocument;
   if(w&&typeof w.BMPageContext==='function'){const c=w.BMPageContext()||{};facts=c.facts||null;label=c.label||label}
   if(d&&d.body)text=snapshot(d.body,facts?3500:6000);try{sel=String(w.getSelection()||'').trim()}catch(_){}}
  else if(v==='lorry'){label=quoteLabel(title);text=snapshot(quotePage()||document.querySelector('main'),6000)}
  else{const mod=v==='workorder'?window.BMWorkOrders:v==='request'?window.BMTripRequests:v==='delivery'?window.BMDeliveries:null;
   if(mod&&typeof mod.context==='function'){const c=mod.context()||{};facts=c.facts||null;label=c.label||label}
   text=snapshot(document.getElementById(ROOTS[v])||document.querySelector('main'),facts?3000:6000)}
  if(!sel)sel=String(window.getSelection?window.getSelection():'').trim();
 }catch(_){}
 if(sel&&document.getElementById('bmBuddy')?.contains(window.getSelection().anchorNode))sel='';
 return {view:v,title,label,facts,text,selection:sel.slice(0,1500)}}
const askKey=(c)=>c.view==='quotation'?(c.facts&&c.facts.openQuotation?'quotation':'quotationLibrary'):c.view==='workorder'?(c.facts&&c.facts.openWorkOrder?'workorder':'workorderList')
  :c.view==='verification'?(c.facts&&c.facts.openReview?'verification':'verificationList'):c.view==='delivery'?(c.facts&&c.facts.openDelivery?'deliveryOne':'delivery'):(ASK[c.view]?c.view:'any');

// ── markdown → safe HTML (escaped first; record references become buttons) ────────────────────────────────────────
const REF_RX=/\[((?:fee|quote|review|packing|wo|trip):[\w-]{1,64})\]/g;
function refChip(ref,refs){const label=(refs&&refs[ref])||ref;const kind=ref.split(':')[0];const icon={fee:'₨',quote:'◇',review:'✓',packing:'▤',wo:'▦',trip:'➜'}[kind]||'•';
 const short=label.length>34?label.slice(0,33)+'…':label;
 return `<button type="button" class="ai-ref" data-ai-ref="${escapeHtml(ref)}" title="${escapeHtml(label)} — open">${icon} ${escapeHtml(short)}</button>`}
function mdInline(t,refs){
 let h=escapeHtml(t);
 const codes=[];h=h.replace(/`([^`]+)`/g,(m,c)=>{codes.push(c);return '\u0000'+(codes.length-1)+'\u0000'});
 h=h.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?!\w)/g,'$1<em>$2</em>');
 h=h.replace(/\[([^\]]{1,120})\]\((https?:\/\/[^\s)]+)\)/g,(m,txt,url)=>`<a href="${url}" target="_blank" rel="noopener noreferrer">${txt}</a>`);
 h=h.replace(REF_RX,(m,ref)=>refChip(ref,refs));
 return h.replace(/\u0000(\d+)\u0000/g,(m,i)=>`<code>${codes[Number(i)]}</code>`)}
function md(raw,refs){
 const lines=String(raw||'').replace(/\r/g,'').split('\n');let out='',i=0,list='';
 const close=()=>{if(list){out+=`</${list}>`;list=''}};
 while(i<lines.length){const ln=lines[i];const t=ln.trim();
  if(/^```/.test(t)){close();let code='';i++;while(i<lines.length&&!/^```/.test(lines[i].trim())){code+=lines[i]+'\n';i++}i++;out+=`<pre class="ai-code">${escapeHtml(code)}</pre>`;continue}
  if(/^\|.*\|\s*$/.test(t)&&i+1<lines.length&&/^\|?\s*:?-{2,}/.test(lines[i+1].trim())){close();
   const cells=r=>r.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim());const head=cells(t),right=cells(lines[i+1]).map(c=>/^-+:$/.test(c));i+=2;const body=[];
   while(i<lines.length&&/^\|.*\|\s*$/.test(lines[i].trim())){body.push(cells(lines[i]));i++}
   const num=c=>/^(RM\s?)?-?[\d,]+(\.\d+)?%?$/.test(c.replace(/\*\*/g,''));
   out+=`<div class="bmb-table"><table><thead><tr>${head.map((c,k)=>`<th${right[k]||body.length&&body.every(r=>num(r[k]||''))?' class="num"':''}>${mdInline(c,refs)}</th>`).join('')}</tr></thead><tbody>${body.map(r=>`<tr>${r.map((c,k)=>`<td${right[k]||num(c)?' class="num"':''}>${mdInline(c,refs)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;continue}
  const hd=/^(#{1,4})\s+(.+)$/.exec(t);if(hd){close();out+=`<h4 class="ai-md-h${hd[1].length}">${mdInline(hd[2],refs)}</h4>`;i++;continue}
  const ul=/^[-*•]\s+(.+)$/.exec(t),ol=/^\d+[.)]\s+(.+)$/.exec(t);
  if(ul||ol){const want=ul?'ul':'ol';if(list!==want){close();out+=`<${want}>`;list=want}out+=`<li>${mdInline((ul||ol)[1],refs)}</li>`;i++;continue}
  if(/^(-{3,}|\*{3,})$/.test(t)){close();out+='<hr>';i++;continue}
  if(!t){close();i++;continue}
  close();let para=t;i++;
  while(i<lines.length&&lines[i].trim()&&!/^(#{1,4}\s|[-*•]\s|\d+[.)]\s|\||```)/.test(lines[i].trim())){para+='\n'+lines[i].trim();i++}
  out+=`<p>${mdInline(para,refs).replace(/\n/g,'<br>')}</p>`}
 close();return out}

// ── answers the page itself can give (used when the server answers without AI) ─────────────────────────────────────
const RM=v=>v==null||!isFinite(v)?'—':'RM '+Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
function pageAnswer(q,c){
 const s=q.toLowerCase(),f=c.facts||{};
 const oq=f.openQuotation,ow=f.openWorkOrder,or=f.openReview;
 if(oq&&/cheap|lowest|best|compare|total|supplier|price|cost/.test(s)){
  const sup=(oq.suppliers||[]).filter(x=>x.grandTotal!=null);
  if(!sup.length)return `No supplier on **Job ${escapeMd(oq.number||'(new)')}** has a complete price yet (rate, QTY and UOM).`;
  const rows=sup.slice().sort((a,b)=>a.grandTotal-b.grandTotal);
  return `On **Job ${escapeMd(oq.number||'(new)')}**${oq.project?' ('+escapeMd(oq.project)+')':''}, the lowest grand total ${rows.some(x=>x.linesMissing)?'so far ':''}is **${escapeMd(rows[0].supplier)} — ${RM(rows[0].grandTotal)}**${rows.length>1?`, ${RM(rows[1].grandTotal-rows[0].grandTotal)} below the next supplier`:''}.\n\n| Supplier | Fees | SST | Grand total | Lines priced |\n|---|---:|---:|---:|---:|\n`
   +rows.map(x=>`| ${escapeMd(x.supplier)} | ${RM(x.feesSubtotal)} | ${RM(x.sst)} | ${RM(x.grandTotal)} | ${x.linesPriced}${x.linesMissing?` (${x.linesMissing} missing)`:''} |`).join('\n')
   +(rows.some(x=>x.linesMissing)?'\n\nA supplier with missing lines is not comparable yet — its total is lower only because lines are empty.':'')}
 if(ow&&/total|sum|summar|amount|line|cost|price|what/.test(s)){
  const t=ow.totals||{};return `**Work order ${escapeMd(ow.woNo||'(new)')}** · ${escapeMd(ow.status||'')}${ow.supplier?' · '+escapeMd(ow.supplier):''}\n\n- ${t.items||0} item(s), subtotal ${RM(t.subtotal)}, SST ${RM(t.sst)}, **total ${RM(t.total)}** (${escapeMd(ow.currency||'MYR')})\n`
   +(ow.fromQuotation?`- Made from quotation ${escapeMd(ow.fromQuotation.number)}\n`:'')+(ow.signedCopy?`- Signed copy kept (${escapeMd(isNaN(new Date(ow.signedCopy.at||''))?'':new Date(ow.signedCopy.at).toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'}))})\n`:(ow.status==='Issued'?'- No signed copy yet — print it, sign it and use **Upload the signed copy**.\n':''))
   +(ow.lines||[]).slice(0,8).map(l=>`- ${escapeMd(l.description)} — ${l.qty||0} ${escapeMd(l.uom||'')} × ${RM(Number(l.unitPrice))} = ${RM(l.amount)}`).join('\n')}
 if(or&&/differ|why|varian|attention|reason|mismatch|wrong|check|ready|submit/.test(s)){
  const cm=or.comparison||{};const bad=(or.lines||[]).filter(l=>['variance','unmatched','evidence'].includes(l.result));
  const diff=Number(cm.differenceRM)||0;
  return `**Invoice ${escapeMd(or.invoiceRef)}** (${escapeMd(or.supplier)}) against ${or.quotation?'quotation '+escapeMd(or.quotation.number):'its quotation'}: invoice fee NET ${RM(cm.invoiceFeeNetRM)}. `
   +`For the fees matched to the quotation the invoice is ${RM(cm.invoiceForMatchedScopesRM)} against ${RM(cm.quotedForMatchedScopesRM)} quoted — `
   +(Math.abs(diff)<0.01?'**no difference**.':`**${RM(Math.abs(diff))} ${diff>0?'above':'below'} the quotation**.`)+(cm.linesWithoutQuotationPrice?` ${cm.linesWithoutQuotationPrice} line(s) have no quotation price to compare.`:'')+'\n\n'
   +(bad.length?`${bad.length} line(s) need attention:\n\n| Fee | Invoice NET | Quoted | Difference | Reason |\n|---|---:|---:|---:|---|\n`+bad.slice(0,12).map(l=>`| ${escapeMd(l.fee)} | ${RM(l.invoiceNetRM)} | ${RM(l.quotedRM)} | ${RM(l.differenceRM)} | ${escapeMd(l.reason||'— needed')} |`).join('\n')
    :'Every line matches its quotation price.')+(cm.reasonsStillNeeded?`\n\n${cm.reasonsStillNeeded} reason(s) still needed before it can be submitted.`:'')}
 return ''}
const escapeMd=x=>String(x??'').replace(/[|*_`[\]]/g,' ').trim();

// ── the chat ─────────────────────────────────────────────────────────────────────────────────────────────────────
const root=document.createElement('div');root.id='bmBuddy';root.className='bmb';
root.innerHTML=`<div class="bmb-nudge" hidden><span>Hi! I'm <b>Ollie</b> — ask me anything about this page.</span><button type="button" class="bmb-x" data-bmb="nudge-x" aria-label="Hide">×</button></div>
 <button type="button" class="bmb-fab" data-bmb="toggle" aria-label="Open the assistant chat (Ollie)" aria-expanded="false" aria-controls="bmbPanel" title="Ask Ollie">${owl()}</button>
 <section class="bmb-panel" id="bmbPanel" role="dialog" aria-label="Ollie, the BoilerMech assistant" hidden>
  <header class="bmb-head"><span class="bmb-avatar">${owl('mini')}</span><div class="bmb-id"><b>Ollie</b><span class="bmb-engine">BoilerMech assistant</span></div>
   <button type="button" class="bmb-icon" data-bmb="new" title="New chat" aria-label="Start a new chat"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></button>
   <button type="button" class="bmb-icon" data-bmb="close" title="Close (Esc)" aria-label="Close the chat"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></header>
  <div class="bmb-where"><span>On this page</span><b class="bmb-page">—</b></div>
  <div class="bmb-log" aria-live="polite"></div>
  <div class="bmb-files" hidden aria-label="Files in this chat"></div>
  <form class="bmb-form"><label class="bmb-attach" title="Attach a PDF, a photo, Excel or CSV — Ollie reads it (or drop / paste it here)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.3 3.3 0 0 1 4.7 4.7L9.3 17a1.7 1.7 0 0 1-2.4-2.4L14.5 7"/></svg><span class="bmb-sr">Attach files</span><input type="file" multiple accept="application/pdf,.pdf,image/*,.heic,.heif,.xlsx,.xlsm,.csv,.tsv,.txt" hidden></label><textarea rows="1" maxlength="1000" placeholder="Ask about this page, or anything else…" aria-label="Your message"></textarea>
   <button type="submit" class="bmb-send" aria-label="Send"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12 20 4l-6 16-2.5-6.5z"/></svg></button></form>
  <p class="bmb-foot">Ollie reads this page and your BoilerMech records. Check important figures before you act.</p></section>`;
const $=s=>root.querySelector(s);
const log=$('.bmb-log'),ta=$('textarea'),form=$('form'),panel=$('.bmb-panel'),fab=$('.bmb-fab');

function firstName(){const n=String(user&&(user.displayName||user.username)||'').trim();return n?n.split(/[\s@.]/)[0].replace(/^./,c=>c.toUpperCase()):''}
function greeting(c){const n=firstName();const k=askKey(c);
 const where=c.label&&c.label!==c.title?`I can see **${escapeMd(c.label)}** on your screen.`:`You're on **${escapeMd(c.title)}**.`;
 return {role:'bot',greet:true,text:`Hi${n?' '+n:''}! 👋 I'm Ollie, your BoilerMech assistant. How can I help you today?\n\n${where} Ask me about it — or about any job, fee, supplier or shipment.`,chips:(ASK[k]||ASK.any).slice(0,3),view:c.view,k,label:c.label||c.title,at:Date.now()}}
function bubble(m){
 if(m.role==='me')return `<div class="bmb-msg me"><div class="bmb-bubble">${(m.files||[]).length?`<span class="bmb-sent-files">${m.files.map(f=>`<span>${CLIP}${escapeHtml(f)}</span>`).join('')}</span>`:''}${escapeHtml(m.text).replace(/\n/g,'<br>')}</div></div>`;
 const body=md(m.text,m.refs||{})+(m.extra||'');
 const steps=(m.steps||[]).length?`<details class="bmb-steps"><summary>Looked up ${m.steps.length} source${m.steps.length>1?'s':''}</summary><ol>${m.steps.map(s=>`<li>${escapeHtml(s.label||s.tool)}${s.input&&Object.keys(s.input).length?` · <small>${escapeHtml(Object.values(s.input).join(' · ').slice(0,90))}</small>`:''}</li>`).join('')}</ol></details>`:'';
 const chips=(m.chips||[]).length?`<div class="bmb-chips">${m.chips.map(x=>`<button type="button" data-ask="${escapeHtml(x)}">${escapeHtml(x)}</button>`).join('')}</div>`:'';
 const note=m.note?`<p class="bmb-note">${escapeHtml(m.note)}</p>`:'';
 const tools=m.greet||m.error?'':`<div class="bmb-tools"><button type="button" data-bmb="copy" title="Copy the answer">Copy</button>${m.engine?`<span>${escapeHtml(m.engine)}</span>`:''}</div>`;
 return `<div class="bmb-msg bot${m.error?' err':''}"><span class="bmb-avatar">${owl('mini')}</span><div class="bmb-col"><div class="bmb-bubble">${body}${note}${steps}</div>${chips}${tools}</div></div>`}
function paint(){log.innerHTML=msgs.map(bubble).join('');log.scrollTop=log.scrollHeight}
function add(m){msgs.push(m);store.write(msgs.filter(x=>!x.temp));log.insertAdjacentHTML('beforeend',bubble(m));log.scrollTop=log.scrollHeight;
 // 1C99: an answer longer than the window is read from its start, not from its end
 const el=log.lastElementChild;if(m.role==='bot'&&el&&el.offsetHeight>log.clientHeight-20)log.scrollTop+=el.getBoundingClientRect().top-log.getBoundingClientRect().top-10}
function refreshWhere(){const c=pageContext();$('.bmb-page').textContent=c.label||c.title;return c}
let whereTimer=0;
function watchWhere(on){clearInterval(whereTimer);if(on)whereTimer=setInterval(()=>{if(document.hidden)return;const l=pageLabel();const el=$('.bmb-page');if(el&&el.textContent!==l){el.textContent=l;if(!busy&&follow(pageContext()))paint()}},1500)}
// 1C63: the greeting and its questions follow the page (and what is open on it) until the chat really starts;
// after that a short "You're now on …" with the questions of the new page is added once
function follow(c){const k=askKey(c),last=msgs[msgs.length-1];if(!last)return false;
 if(last.greet&&(last.view!==c.view||last.k!==k||last.label!==(c.label||c.title))){const only=msgs.length===1;
  msgs[msgs.length-1]=only?greeting(c):Object.assign(greeting(c),{text:`You're now on **${escapeMd(c.label||c.title)}**. What would you like to know about it?`});store.write(msgs);return true}
 if(!last.greet&&last.view!==c.view){msgs.push(Object.assign(greeting(c),{text:`You're now on **${escapeMd(c.label||c.title)}**. What would you like to know about it?`}));store.write(msgs);return true}
 return false}
async function loadStatus(){if(status)return status;
 try{const r=await fetch('/api/assistant/status',{cache:'no-store',credentials:'same-origin'});status=r.ok?await r.json():{}}catch(_){status={}}
 $('.bmb-engine').textContent=status.claude?'BoilerMech assistant · AI on':'BoilerMech assistant · built-in answers';return status}

function show(){if(open)return;open=true;panel.hidden=false;root.classList.add('open');fab.setAttribute('aria-expanded','true');$('.bmb-nudge').hidden=true;watchWhere(true);
 const c=refreshWhere();
 if(!msgs.length){msgs=[greeting(c)];store.write(msgs)}
 else if(!busy)follow(c)
 paint();loadStatus();setTimeout(()=>ta.focus({preventScroll:true}),40)}
function hide(){if(!open)return;open=false;panel.hidden=true;watchWhere(false);root.classList.remove('open');fab.setAttribute('aria-expanded','false');fab.focus({preventScroll:true})}
function newChat(){if(busy){busy.abort();busy=null}clearFiles();msgs=[greeting(refreshWhere())];store.write(msgs);paint();ta.focus()}

function openRef(ref){
 const [kind,id]=String(ref).split(':');const tab=v=>document.querySelector(`.viewtab[data-view="${v}"]`);
 if(window.innerWidth<=760)hide();
 // 1C50: a work order or a transport request opens on its own page (the page is loaded first when needed)
 const whenReady=(get,fn)=>{let n=0;const t=setInterval(()=>{const api=get();if(api&&fn(api)!==null){clearInterval(t)}else if(++n>60)clearInterval(t)},150)};
 if(kind==='wo'){window.chooseView?window.chooseView('workorder'):tab('workorder')?.click();whenReady(()=>window.BMWorkOrders,api=>api.open?api.open(id):null);return}
 if(kind==='trip'){window.chooseView?window.chooseView('request'):tab('request')?.click();whenReady(()=>window.BMTripRequests,api=>api.open?api.open(id):null);return}
 if(kind==='fee'){if(typeof window.detail==='function')window.detail(Number(id));return}
 if(kind==='quote'||kind==='review'){const v=kind==='quote'?'quotation':'verification',frame=document.getElementById(FRAMES[v]);tab(v)?.click();
  const hash=(kind==='quote'?'quote=':'review=')+id;
  if(frame){try{if(frame.contentWindow&&frame.contentWindow.location.pathname.endsWith('.html'))frame.contentWindow.location.hash=hash;else frame.src=frame.src.split('#')[0]+'#'+hash}catch(_){frame.src=frame.src.split('#')[0]+'#'+hash}}
  return}
 if(kind==='packing'){tab('packing')?.click();let n=0;const t=setInterval(()=>{if(window.BMPackingPage?.openSaved){clearInterval(t);window.BMPackingPage.openSaved(id)}else if(++n>40)clearInterval(t)},150)}}

// ── 1C63: files in the chat — a PDF, a photo, an Excel / CSV sheet. They stay with the chat (sent with each question,
// so follow-ups can use them) until removed or a new chat. Photos are made small here; nothing is kept on the server.
const CLIP='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.3 3.3 0 0 1 4.7 4.7L9.3 17a1.7 1.7 0 0 1-2.4-2.4L14.5 7"/></svg>';
const MAXF=4,MAXB=3200000;let files=[];
const kb=n=>n>=1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';
const b64=buf=>{const a=new Uint8Array(buf);let s='';for(let i=0;i<a.length;i+=0x8000)s+=String.fromCharCode.apply(null,a.subarray(i,i+0x8000));return btoa(s)};
function photoSmall(file){return new Promise((ok,bad)=>{const u=URL.createObjectURL(file),im=new Image();
 im.onload=()=>{const k=Math.min(1,1600/Math.max(im.naturalWidth,im.naturalHeight)),c=document.createElement('canvas');c.width=Math.round(im.naturalWidth*k);c.height=Math.round(im.naturalHeight*k);
  const g=c.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,c.width,c.height);g.drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);
  c.toBlob(b=>b?ok(b):bad(new Error('x')),'image/jpeg',.82)};im.onerror=()=>{URL.revokeObjectURL(u);bad(new Error('x'))};im.src=u})}
function fileNote(t,bad){const n=$('.bmb-files');let e=n.querySelector('.bmb-file-msg');if(!e){e=document.createElement('p');e.className='bmb-file-msg';n.append(e)}e.textContent=t;e.classList.toggle('bad',!!bad);n.hidden=false;clearTimeout(e._t);e._t=setTimeout(()=>{e.remove();paintFiles()},bad?6000:2500)}
async function addFiles(list){
 if(list.length)fileNote(list.length===1?'Getting the file ready…':'Getting the files ready…');
 for(const f of [...list]){
  if(files.length>=MAXF){fileNote('At most '+MAXF+' files in one chat — remove one first.',true);break}
  const nm=String(f.name||'pasted photo').slice(0,100),low=nm.toLowerCase();
  try{let blob=f,type=f.type||'';
   if(/^image\//.test(type)||/\.(heic|heif|png|jpe?g|webp|gif|bmp)$/.test(low)){
    try{blob=await photoSmall(f);type='image/jpeg'}catch(_){if(!/^image\/(jpeg|png|webp|gif)$/.test(type))throw new Error(nm+': this photo could not be opened — send a JPG or PNG')}}
   else if(type==='application/pdf'||low.endsWith('.pdf')){type='application/pdf'}
   else if(!/\.(xlsx|xlsm|csv|tsv|txt)$/.test(low))throw new Error(nm+': Ollie reads PDFs, photos, Excel (.xlsx), CSV and text files');
   const total=files.reduce((a,x)=>a+x.size,0)+blob.size;
   if(total>MAXB)throw new Error(type==='application/pdf'?nm+' is too big — at most 3 MB in one chat (send fewer pages)':'The files are too big together — at most 3 MB');
   const data=b64(await blob.arrayBuffer());
   const thumb=type.startsWith('image/')?URL.createObjectURL(blob):'';
   files.push({name:type==='image/jpeg'&&!/\.jpe?g$/.test(low)?nm.replace(/\.[a-z0-9]+$/i,'')+'.jpg':nm,size:blob.size,type,data,thumb,sent:false})}
  catch(e){fileNote(e.message||'That file could not be added',true)}}
 paintFiles();ta.focus()}
function paintFiles(){const n=$('.bmb-files');const msg=n.querySelector('.bmb-file-msg');
 n.replaceChildren(document.createRange().createContextualFragment(files.map((f,i)=>`<span class="bmb-file${f.sent?' sent':''}" title="${escapeHtml(f.name)} · ${kb(f.size)}${f.sent?' · in this chat — sent with each question':''}">${f.thumb?`<img src="${f.thumb}" alt="">`:`<i class="k-${f.type==='application/pdf'?'pdf':/\.(xlsx|xlsm|csv|tsv)$/i.test(f.name)?'xls':'txt'}">${f.type==='application/pdf'?'PDF':/\.(xlsx|xlsm)$/i.test(f.name)?'XLS':/\.(csv|tsv)$/i.test(f.name)?'CSV':'TXT'}</i>`}<span>${escapeHtml(f.name)}</span><small>${kb(f.size)}</small><button type="button" data-bmb-rmfile="${i}" aria-label="Remove ${escapeHtml(f.name)}">×</button></span>`).join('')));
 if(msg)n.append(msg);n.hidden=!files.length&&!msg;const small=window.matchMedia&&matchMedia('(max-width:520px)').matches;
 ta.placeholder=files.length?(small?'What should Ollie do?':'What should Ollie do with '+(files.length===1?'this file':'these files')+'?'):(small?'Ask Ollie anything…':'Ask about this page, or anything else…')}
function clearFiles(){files.forEach(f=>{if(f.thumb)URL.revokeObjectURL(f.thumb)});files=[];paintFiles()}
async function send(text){
 let question=String(text||'').trim().slice(0,1000);if(busy)return;
 if(!question&&files.length)question=files.length===1?'Read the attached file and tell me what is in it.':'Read the attached files and tell me what is in them.';
 if(!question)return;
 const sendFiles=files.slice();
 const c=refreshWhere();
 const history=[];for(let i=0;i<msgs.length;i++){const m=msgs[i];if(m.role==='me'){const a=msgs.slice(i+1).find(x=>x.role==='bot'&&!x.greet);if(a&&!a.error)history.push({question:m.text,answer:String(a.text||'').slice(0,2500)})}}
 add({role:'me',text:question,files:sendFiles.map(f=>f.name),view:c.view,at:Date.now()});ta.value='';fit();
 const job='buddy'+Math.random().toString(36).slice(2,12);
 log.insertAdjacentHTML('beforeend',`<div class="bmb-msg bot typing"><span class="bmb-avatar">${owl('mini thinking')}</span><div class="bmb-col"><div class="bmb-bubble"><span class="bmb-dots"><i></i><i></i><i></i></span><small class="bmb-stage">Reading ${escapeHtml(sendFiles.length?(sendFiles.length===1?sendFiles[0].name:sendFiles.length+' files'):(c.label||c.title))}…</small></div></div></div>`);
 const typing=log.lastElementChild;log.scrollTop=log.scrollHeight;root.classList.add('thinking');
 const ctl=new AbortController();busy=ctl;const timer=setTimeout(()=>ctl.abort(),200000);
 // 1C56: no more asking the server "where are you?" while it answers — on the cloud host each of those calls started a
 // second server copy (billed for 5 more minutes). The steps are shown here instead.
 const steps=['Looking through the records','Checking the numbers','Writing the answer'];let si=0;
 const poll=setInterval(()=>{si=Math.min(si+1,steps.length-1);const el=typing.querySelector('.bmb-stage');if(el)el.textContent=steps[si]+'…'},6000);
 try{
  const page={view:c.view,title:c.title,facts:c.facts,text:c.text,selection:c.selection};
  let body=JSON.stringify({question,history:history.slice(-6),scope:'auto',page});
  if(body.length>15000){page.text=String(page.text||'').slice(0,2500);body=JSON.stringify({question,history:history.slice(-6),scope:'auto',page})}
  if(sendFiles.length)body=body.slice(0,-1)+',"files":'+JSON.stringify(sendFiles.map(f=>({name:f.name,data:f.data})))+'}';
  const r=await fetch('/api/assistant',{method:'POST',cache:'no-store',credentials:'same-origin',signal:ctl.signal,headers:{'Content-Type':'application/json','X-Scan-Job':job},body});
  const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||('The assistant is not available right now (HTTP '+r.status+').'));
  if(busy!==ctl)return;typing.remove();
  if(sendFiles.length){sendFiles.forEach(f=>f.sent=true);paintFiles()}
  $('.bmb-engine').textContent='BoilerMech assistant · '+(d.mode==='ai'?'AI on':'system answers');
  if(d.mode==='ai'){add({role:'bot',text:String(d.answer||''),refs:Object.assign(refsFrom(c.facts),d.refs||{}),steps:d.steps||[],chips:(d.followups||[]).slice(0,3),engine:d.aiNotice?'':'AI',note:d.aiNotice||'',view:c.view,at:Date.now()})}
  else{
   // 1C99: Claude is off, used up or out of reach — the system answers. An open job / work order / invoice is answered
   // from the page (it knows what is not saved yet), unless the question was about something else (how to…, another record)
   const intent=String(d.intent||''),elsewhere=!!d.sure&&!/^(which|jobs|job|review|reviews|workorder|workorders|cost|price|found|help)$/.test(intent);
   const names=/\b(?:[jq]-?\s?\d|wo\s?\d|t-\d|job \d|latest|last|all|waiting|pending|which jobs|which invoices)/i.test(question);
   const own=elsewhere||names?'':pageAnswer(question,c),local=String(d.answer||'').trim(),tips=HELP[c.view]||[];
   const guide=intent==='page'&&tips.length?`Here is what you can do on **${escapeMd(c.title)}**:\n\n`+tips.map(t=>'- '+t).join('\n'):'';
   const text=own||guide||local||'I have no answer to that. Ask about a job, an invoice, a work order, a packing list or a cost — or how to do something here.';
   const table=!own&&!guide&&!d.sure&&d.recordCount?tableHtml(d):'';
   add({role:'bot',text,refs:own?refsFrom(c.facts):d.refs||{},extra:table,chips:own?[]:(d.followups&&d.followups.length?d.followups:(ASK[askKey(c)]||ASK.any)).slice(0,3),engine:own?'From this page':'System answer',note:d.aiNotice||'',view:c.view,at:Date.now()})}
 }catch(e){if(busy!==ctl)return;typing.remove();
  add({role:'bot',error:true,text:e.name==='AbortError'?'That took too long. Try a narrower question (one project, one fee or one period).':(e.message||'Something went wrong — please try again.'),view:c.view,at:Date.now()})}
 finally{clearTimeout(timer);clearInterval(poll);if(busy===ctl)busy=null;root.classList.remove('thinking')}}
// labels for the record buttons the page itself names (a tool gives its own labels; the page facts carry refs too)
function refsFrom(facts){const out={};
 const walk=(o)=>{if(!o||typeof o!=='object')return;if(Array.isArray(o)){o.forEach(walk);return}
  if(typeof o.ref==='string'&&/^(quote|review|fee|packing):[\w-]{1,64}$/.test(o.ref)&&!out[o.ref]){
   const l=o.ref.startsWith('quote:')?['Quotation '+(o.number||''),o.project].filter(Boolean).join(' · '):o.ref.startsWith('review:')?['Invoice '+(o.invoiceRef||''),o.supplier].filter(Boolean).join(' · '):'';
   if(l.trim())out[o.ref]=l.trim()}
  for(const k in o)walk(o[k])};
 walk(facts);return out}
function tableHtml(d){
 const t=d.plusTable&&Array.isArray(d.plusTable.rows)&&d.plusTable.rows.length?{cols:d.plusTable.columns||[],rows:d.plusTable.rows}
  :Array.isArray(d.comparisonTable)&&d.comparisonTable.length?{cols:[d.comparisonDimension==='stage'?'Stage':'Supplier','Fee lines','Total'],rows:d.comparisonTable.map(r=>[r.name,r.count,r.totalDisplay])}:null;
 if(!t)return '';
 return `<div class="bmb-table"><table><thead><tr>${t.cols.map(c=>`<th>${escapeHtml(c)}</th>`).join('')}</tr></thead><tbody>${t.rows.slice(0,12).map(r=>`<tr>${r.map(x=>`<td>${escapeHtml(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}

function fit(){ta.style.height='auto';ta.style.height=Math.min(140,ta.scrollHeight)+'px'}
ta.addEventListener('input',fit);
ta.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send(ta.value)}});
form.addEventListener('submit',e=>{e.preventDefault();send(ta.value)});
paintFiles();
$('.bmb-attach input').addEventListener('change',e=>{const l=[...(e.target.files||[])];e.target.value='';if(l.length)addFiles(l)});
ta.addEventListener('paste',e=>{const l=[...((e.clipboardData&&e.clipboardData.files)||[])];if(l.length){e.preventDefault();addFiles(l)}});
panel.addEventListener('dragover',e=>{if([...(e.dataTransfer&&e.dataTransfer.types||[])].includes('Files')){e.preventDefault();panel.classList.add('drop')}});
panel.addEventListener('dragleave',e=>{if(!panel.contains(e.relatedTarget))panel.classList.remove('drop')});
panel.addEventListener('drop',e=>{panel.classList.remove('drop');const l=[...((e.dataTransfer&&e.dataTransfer.files)||[])];if(l.length){e.preventDefault();addFiles(l)}});
root.addEventListener('click',e=>{
 const rm=e.target.closest('[data-bmb-rmfile]');if(rm){const f=files.splice(+rm.dataset.bmbRmfile,1)[0];if(f&&f.thumb)URL.revokeObjectURL(f.thumb);paintFiles();ta.focus();return}
 const b=e.target.closest('[data-bmb],[data-ask],[data-ai-ref]');if(!b)return;
 if(b.dataset.aiRef){e.preventDefault();openRef(b.dataset.aiRef);return}
 if(b.dataset.ask){send(b.dataset.ask);return}
 const a=b.dataset.bmb;
 if(a==='toggle')return open?hide():show();
 if(a==='close')return hide();
 if(a==='new')return newChat();
 if(a==='nudge-x'){$('.bmb-nudge').hidden=true;return}
 if(a==='copy'){const t=b.closest('.bmb-col')?.querySelector('.bmb-bubble')?.innerText||'';navigator.clipboard?.writeText(t).then(()=>{b.textContent='Copied ✓';setTimeout(()=>b.textContent='Copy',1500)}).catch(()=>{})}});
root.addEventListener('keydown',e=>{if(e.key==='Escape'&&open){e.stopPropagation();hide()}});
new MutationObserver(()=>{if(open)refreshWhere()}).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});

// the old Ask AI page is gone — anything that still asks for it opens the chat
window.BMBuddy={open:show,close:hide,ask:q=>{show();send(q)},attach:l=>{show();return addFiles(l)},context:pageContext,_test:{md,pageAnswer,snapshot,greeting}};
(window.BM_AUTH_READY||Promise.resolve(window.BM_CURRENT_USER)).then(u=>{
 user=u||window.BM_CURRENT_USER||null;
 const ok=!user||user.role==='admin'||['view','edit'].includes((user.permissions||{}).assistant);
 if(!ok)return;
 document.body.appendChild(root);document.body.classList.add('bmb-on');msgs=store.read();
 try{if(!localStorage.getItem('bm_buddy_nudged')){setTimeout(()=>{if(!open){$('.bmb-nudge').hidden=false;setTimeout(()=>{$('.bmb-nudge').hidden=true},9000)}},2500);localStorage.setItem('bm_buddy_nudged','1')}}catch(_){}
}).catch(()=>{});
})();
