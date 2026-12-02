/* Supplier Form Builder v2: protected core fields, editable optional layout and validated custom fields. */
(()=>{'use strict';
const $=id=>document.getElementById(id);
const root=$('supplierWorkflowView');if(!root)return;
const button=$('swDownloadForm');if(!button)return;
button.removeAttribute('href');button.removeAttribute('download');button.textContent='✎ Edit Form';button.setAttribute('role','button');button.style.cursor='pointer';
const GROUPS=[
 {name:'Branding & introduction',items:[['eyebrow','Header / company line','BOILERMECH | EXTERNAL SUPPLIER'],['title','Form title','Supplier Quotation Form'],['intro','Instructions to supplier','Fill the shipment measurements and quotation lines, then print for signature or export your submission.']]},
 {name:'Section headings',items:[['heading1','Supplier / shipment heading','1 · Supplier & Shipment'],['heading2','Fee lines heading','3 · Quotation Fee Lines'],['heading3','Confirmation heading','4 · Confirmation & Terms'],['feeHelp','Fee instructions','For each cost item, specify Quantity, billing UOM and Unit Price. Total = Quantity × Unit Price.']]},
 {name:'Supplier & route field labels',items:[['supplier','Supplier company','Supplier company *'],['project','Project number','Project Number *'],['quotationRef','Quotation reference','Quotation Reference *'],['quotationDate','Quotation date','Quotation Date *'],['validUntil','Validity date','Valid Until'],['origin','Origin','Origin'],['destination','Destination','Destination'],['currency','Currency label','Currency']]},
 {name:'Fee table labels',items:[['stage','Stage','Stage'],['description','Fee description','Fee description *'],['container','Container / equipment','Container / Equipment'],['quantity','Quantity','Quantity *'],['uom','Unit of measure','UOM *'],['unitPrice','Unit price','Unit price (RM) *'],['totalNet','Line total','Total NET'],['totalHeading','Total heading','Total NET (RM)']]},
 {name:'Terms & signing',items:[['termsLabel','Terms field','Terms / Exclusions / Additional Notes'],['termsDefault','Default terms / exclusions',''],['signatory','Representative name','Supplier representative name *'],['designation','Position / designation','Position / Designation'],['confirmationDate','Confirmation date','Confirmation Date'],['confirmation','Supplier confirmation statement',"I confirm that the submitted rates and fee quantities represent my company's quotation."],['signature','Supplier signature heading','Supplier Signature'],['stamp','Company stamp heading','Company Stamp'],['signatureHelp','Print & signature note','Digital signature images are stored for review, but do not verify signer identity. Keep the signed/stamped quotation for approval.']]},
 {name:'Action button captions',items:[['addLine','Add fee button','+ Add fee line'],['export','Export JSON button','Export Submission JSON'],['print','Print button','Print for Supplier Signature'],['example','Example fee button','Add example fee']]}
];
const DEFAULT=Object.fromEntries(GROUPS.flatMap(g=>g.items.map(([k,,v])=>[k,v])));
const KEY='boilermech_supplier_form_design_v2';
const OLD_KEY='boilermech_supplier_form_design_v1';
const OPTIONAL=[['validUntil','Valid Until'],['origin','Origin'],['destination','Destination'],['supplierTitle','Position / Designation'],['supplierConfirmedDate','Confirmation Date'],['terms','Terms / Exclusions'],['example','Add example fee button']];
const FIELD_TYPES=['text','textarea','number','date','select','note','heading'];
const SECTIONS=['shipment','confirmation'];
const STANDARD_QUESTIONS={shipment:[['supplier','Supplier company',true],['project','Project Number',true],['quotationRef','Quotation Reference',true],['quotationDate','Quotation Date',true],['validUntil','Valid Until',false],['origin','Origin',false],['destination','Destination',false]],confirmation:[['terms','Terms / Exclusions',false],['supplierSignatory','Supplier representative name',true],['supplierTitle','Position / Designation',false],['supplierConfirmedDate','Confirmation Date',false]]};
const STANDARD_OPTIONAL=new Set(OPTIONAL.map(x=>x[0]));
const allQuestionKeys=()=>[...Object.values(STANDARD_QUESTIONS).flat().map(x=>x[0]),...builder.fields.map(x=>x.id)];
function reorderConfig(order){const known=new Set(allQuestionKeys());const out={};for(const sec of SECTIONS){const base=STANDARD_QUESTIONS[sec].map(q=>q[0]).concat(builder.fields.filter(f=>f.section===sec).map(f=>f.id));const desired=Array.isArray(order?.[sec])?order[sec].filter(x=>known.has(x)&&base.includes(x)):[];out[sec]=[...new Set(desired.concat(base))]}return out}

function normalizeField(x){
 if(!x||typeof x!=='object')return null;
 const id=String(x.id||'').trim();
 if(!/^extra_[a-z0-9_]{3,45}$/.test(id))return null;
 const label=String(x.label||'').trim().slice(0,100),type=String(x.type||'text');
 if(!label||!FIELD_TYPES.includes(type))return null;
 const section=SECTIONS.includes(x.section)?x.section:'shipment';
 const options=type==='select'?String(x.options||'').split('\n').map(v=>v.trim().slice(0,100)).filter(Boolean).slice(0,25):[];
 return {id,label,type,section,required:!!x.required&& !['note','heading'].includes(type),options,placeholder:String(x.placeholder||'').slice(0,140)};
}
function readBuilder(){
 try{
  const saved=JSON.parse(localStorage.getItem(KEY)||localStorage.getItem(OLD_KEY)||'{}');
  const fields=Array.isArray(saved.customFields)?saved.customFields.map(normalizeField).filter(Boolean).slice(0,35):[];
  const hidden=Array.isArray(saved.hiddenStandard)?saved.hiddenStandard.filter(k=>OPTIONAL.some(v=>v[0]===k)):[];
  return {fields,hidden,order:saved.layoutOrder||{}};
 }catch(_){return {fields:[],hidden:[],order:{}}}
}
let builder=readBuilder();builder.order=reorderConfig(builder.order);

function read(){try{const v=JSON.parse(localStorage.getItem(KEY)||localStorage.getItem(OLD_KEY)||'{}');return {...DEFAULT,...Object.fromEntries(Object.entries(v).filter(([k,x])=>Object.hasOwn(DEFAULT,k)&&typeof x==='string'))}}catch(_){return {...DEFAULT}}}
let state=read(),template='';
function bundledTemplate(){try{const data=window.BM_SUPPLIER_FORM_B64;if(!data)return '';const bin=atob(data);const bytes=Uint8Array.from(bin,c=>c.charCodeAt(0));return new TextDecoder('utf-8').decode(bytes)}catch(e){return ''}}

const host=document.createElement('section');host.id='swFormEditor';host.hidden=true;host.innerHTML=`<div class="sfe-top"><div><span class="sfe-kicker">SUPPLIER TEMPLATE SETTINGS</span><h3>Form Editor</h3><p>Customize the form: add or delete your own fields, hide optional fields, change labels and arrange sections. Core quotation, pricing and signature fields remain protected.</p></div><button type="button" class="sw-btn" id="sfeBack">← Back to Supplier Quotes</button></div><div class="sfe-toolbar"><button type="button" id="sfeArrange" class="sw-btn sfe-arrange-btn">↕ Arrange Questions</button><button id="sfeSave" class="sw-btn primary" type="button">Save template settings</button><button id="sfeDownload" class="sw-btn" type="button">↓ Download edited offline form</button><button id="sfeExport" class="sw-btn" type="button">Export settings JSON</button><label class="sw-btn sfe-file">Import settings JSON<input type="file" id="sfeImport" accept=".json,application/json" hidden></label><button id="sfeReset" class="sw-btn" type="button">Reset to default</button></div><p class="sfe-alert" id="sfeAlert" role="status"></p><div class="sfe-layout"><div class="sfe-edit"><div class="sfe-sectionnav" id="sfeNav"></div><div id="sfeFields"></div><div id="sfeBuilder" hidden></div></div><div class="sfe-preview"><div class="sfe-preview-head"><strong>Live supplier form preview</strong><div class="sfe-preview-controls"><select id="sfePreviewTheme" aria-label="Form preview theme"><option value="auto">Match system theme</option><option value="light">Light preview</option><option value="dark">Dark preview</option></select><span>Preview only</span></div></div><iframe title="Supplier form preview" sandbox="allow-scripts" id="sfePreview"></iframe><p class="sfe-help">Only the downloaded edited form should be sent to suppliers. Never send your internal system ZIP or database. Form settings are saved in this browser; export settings JSON for backup or another computer.</p></div></div>`;
root.append(host);
const wrap=root.querySelector('.sw-wrap'),hero=root.querySelector('.sw-hero');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function message(s,err=false){$('sfeAlert').textContent=s;$('sfeAlert').classList.toggle('error',err)}
function download(txt,name,type){const u=URL.createObjectURL(new Blob([txt],{type}));const a=document.createElement('a');a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),5000)}
function makeHTML(forDownload=false){if(!template)throw Error('Supplier form template is not available. Check supplier_form.html exists.');
 // Preview and downloaded templates run independently from the authenticated system.
 let s=template.replace(/<script\s+src="auth_iframe\.js(?:\?[^"]*)?"><\/script>/i,'');
 const rep=(a,b)=>{if(!s.includes(a))throw Error('Supplier Form changed: editor cannot find template marker '+a.slice(0,45));s=s.replace(a,b)};
 const R=(orig,key)=>rep(orig,orig.replace(/>[^<>]*</,`>${esc(state[key])}<`));
 // Replace exact text-only nodes. Do not change field IDs, form JSON schema, validation or fee maths.
 R('<small>BOILERMECH | EXTERNAL SUPPLIER</small>','eyebrow');R('<h1>Supplier Quotation Form</h1>','title');
 // Match the stable hero location, not an outdated sentence (blank-form wording changes over time).
 const heroText=/(<header\b[^>]*class=["'][^"']*\bhero\b[^"']*["'][^>]*>[\s\S]*?<h1>Supplier Quotation Form<\/h1>\s*)(<p\b[^>]*>[\s\S]*?<\/p>)/i;
 if(!heroText.test(s))throw Error('Supplier form hero introduction could not be located.');
 s=s.replace(heroText,(_all,head,_p)=>head+'<p>'+esc(state.intro)+'</p>');
 R('<h2>1 · Supplier & Shipment</h2>','heading1');R('<h2>3 · Quotation Fee Lines</h2>','heading2');R('<h2>4 · Confirmation & Terms</h2>','heading3');
 // The fee-help message also changed for blank Excel/print support: anchor to fee section.
 const feeHelp=/(<h2>3 · Quotation Fee Lines<\/h2>[\s\S]*?<\/div>\s*)(<p class="note">[\s\S]*?<\/p>)/i;
 if(!feeHelp.test(s))throw Error('Quotation Fee Lines help text could not be located.');
 s=s.replace(feeHelp,(_all,head,_p)=>head+'<p class="note">'+esc(state.feeHelp)+'</p>');
 const labels={supplier:'Supplier company *',project:'Project Number *',quotationRef:'Quotation Reference *',quotationDate:'Quotation Date *',validUntil:'Valid Until',origin:'Origin',destination:'Destination',currency:'Currency',termsLabel:'Terms / Exclusions / Additional Notes',signatory:'Supplier representative name *',designation:'Position / Designation',confirmationDate:'Confirmation Date'};
 const IDs={supplier:'supplier',project:'project',quotationRef:'quotationRef',quotationDate:'quotationDate',validUntil:'validUntil',origin:'origin',destination:'destination',currency:null,termsLabel:'terms',signatory:'supplierSignatory',designation:'supplierTitle',confirmationDate:'supplierConfirmedDate'};
 for(const [key,old] of Object.entries(labels)){let p=key==='termsLabel'?'<textarea id="terms"':key==='currency'?'<input disabled value="MYR"':`<input id="${IDs[key]}"`;const match=`<label>${old}${p}`;rep(match,`<label>${esc(state[key])}${p}`)}
 rep(' I confirm that the submitted rates and fee quantities represent my company\'s quotation.</label>',` ${esc(state.confirmation)}</label>`);
 // The live form has a <small> mouse/touch note in its Signature heading.
 const sigMarker=/<p>Supplier Signature(?:\s*<small[^>]*>[^<]*<\/small>)?<\/p>/;
 if(!sigMarker.test(s))throw Error('Supplier Signature heading not found in form template');
 s=s.replace(sigMarker,found=>found.replace('Supplier Signature',esc(state.signature)));
 R('<p>Company Stamp</p>','stamp');
 R('<p class="note">Digital signature images are stored for review, but do not verify signer identity. Keep the signed/stamped quotation for approval.</p>','signatureHelp');
 R('<button class="push" type="button" id="add">+ Add fee line</button>','addLine');
 // Stable button ID selectors avoid breaking the editor after label/design changes.
 for(const [id,key] of [['export','export'],['print','print'],['example','example']]){
   const pattern=new RegExp('(<button\\b[^>]*\\bid="'+id+'"[^>]*>)[\\s\\S]*?(<\\/button>)','i');
   if(!pattern.test(s))throw Error('Supplier form action button not found: '+id);
   s=s.replace(pattern,(_full,opening,closing)=>opening+esc(state[key])+closing);
 }

 R('<span>Total NET (RM)</span>','totalHeading');
 // Inject a label-only presentation layer for fee rows created dynamically.
 // Use JSON-in-script with angle brackets escaped to avoid accidental script termination.
 const dyn={stage:state.stage,description:state.description,container:state.container,quantity:state.quantity,uom:state.uom,unitPrice:state.unitPrice,totalNet:state.totalNet};
 const payload=JSON.stringify(dyn).replace(/</g,'\\u003c').replace(/>/g,'\\u003e');
 const txt=JSON.stringify(state.termsDefault).replace(/</g,'\\u003c').replace(/>/g,'\\u003e');
 const patch=`<script>(()=>{'use strict';const L=${payload};function update(){document.querySelectorAll('#lines .line').forEach(row=>{for(const [key,val] of Object.entries(L)){const inp=key==='totalNet'?row.querySelector('[data-total]'):row.querySelector('[data-k="'+key+'"]');if(!inp)continue;const label=inp.closest('label');if(label&&label.firstChild&&label.firstChild.nodeType===3)label.firstChild.nodeValue=val}})}const target=document.getElementById('lines');new MutationObserver(update).observe(target,{childList:true});update();const terms=document.getElementById('terms');if(terms&&!terms.value)terms.value=${txt};})();<\/script>`;
 // NOTE close script in generated string must be literal </script>, not escaped slash.
 s=s.replace('</body></html>',patch.replace('<\\/script>','</script>')+'</body></html>');
 const safe=x=>JSON.stringify(x).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
 const cfg=safe({fields:builder.fields,hidden:builder.hidden,layoutOrder:reorderConfig(builder.order)});
 const marker='window.BM_BUILDER_CONFIG = {"fields":[],"hidden":[]};';
 if(!s.includes(marker))throw Error('Supplier template is missing the Form Builder support.');
 s=s.replace(marker,'window.BM_BUILDER_CONFIG = '+cfg+';');
 const previewTheme=$('sfePreviewTheme').value;
 const previewDark=previewTheme==='dark'||(previewTheme==='auto'&&document.documentElement.dataset.theme==='dark');
 if(previewDark && !forDownload)s=s.replace('<html lang="en">','<html lang="en" data-preview="dark">');
 return s;
}

function builderControls(){const nav=$('sfeNav');if(!nav.querySelector('[data-section="builder"]'))nav.insertAdjacentHTML('beforeend','<button type="button" data-section="builder">＋ Fields & Layout</button>');}
function builderRender(){
 const host=$('sfeBuilder');host.hidden=false;$('sfeFields').hidden=true;
 host.innerHTML=`<h4>Fields & Layout</h4><p class="sfe-tip">Add fields, change their types and order, or hide optional standard fields. The essential quotation and approval fields remain protected.</p>
 <div class="sfe-arrange-intro"><strong>Arrange Questions</strong><p>Drag a row or use arrows to change its position within a section. Core fields cannot be deleted; optional fields can be hidden.</p></div><div id="sfeQuestionManager"></div><div class="sfe-builder-actions"><button type="button" class="sw-btn primary" id="sfeAddField">＋ Add new field</button><span class="sfe-tip">${builder.fields.length}/35 custom blocks</span></div>
 <div class="sfe-builder-list">${builder.fields.map((f,i)=>`<div class="sfe-builder-card" data-index="${i}"><div class="sfe-builder-card-head"><strong>${esc(f.label)}</strong><span>${esc(f.section)} · ${esc(f.type)}</span></div><div class="sfe-builder-row"><label>Field name<input data-prop="label" value="${esc(f.label)}" maxlength="100"></label><label>Type<select data-prop="type">${FIELD_TYPES.map(t=>`<option value="${t}" ${t===f.type?'selected':''}>${t==='note'?'Instruction / note':t==='heading'?'Section heading':t==='select'?'Dropdown':t==='textarea'?'Long text':t==='date'?'Date':t==='number'?'Number':'Short text'}</option>`).join('')}</select></label><label>Section<select data-prop="section"><option value="shipment" ${f.section==='shipment'?'selected':''}>Supplier & Shipment</option><option value="confirmation" ${f.section==='confirmation'?'selected':''}>Confirmation & Terms</option></select></label><label>Placeholder<input data-prop="placeholder" value="${esc(f.placeholder)}" maxlength="140"></label></div>${f.type==='select'?`<label class="sfe-wide">Dropdown options (one per line)<textarea data-prop="options" rows="3">${esc(f.options.join('\n'))}</textarea></label>`:''}<div class="sfe-builder-bottom"><label class="sfe-check"><input type="checkbox" data-prop="required" ${f.required?'checked':''} ${['note','heading'].includes(f.type)?'disabled':''}> Required</label><span class="sfe-spacer"></span><button data-move="up" type="button" class="sw-btn" ${i===0?'disabled':''}>↑</button><button data-move="down" type="button" class="sw-btn" ${i===builder.fields.length-1?'disabled':''}>↓</button><button data-remove type="button" class="sw-btn sfe-delete">Delete</button></div></div>`).join('')||'<div class="sfe-empty">No custom fields yet. Click Add new field to start.</div>'}</div>
 <h4 class="sfe-subheading">Hide optional standard fields</h4><p class="sfe-tip">Hidden fields remain blank in the JSON. Required identifiers, fee maths, Supplier Confirmation and signatures cannot be removed.</p><div class="sfe-optional">${OPTIONAL.map(([id,label])=>`<label><input type="checkbox" data-hide="${id}" ${builder.hidden.includes(id)?'checked':''}><span>Hide ${esc(label)}</span></label>`).join('')}</div>`;
 questionManagerRender();
}
function questionManagerRender(){
 const container=$('sfeQuestionManager');if(!container)return;builder.order=reorderConfig(builder.order);
 let out='';for(const sec of SECTIONS){out+=`<section class="sfe-question-section"><h5>${sec==='shipment'?'Supplier & Shipment':'Confirmation & Terms'}</h5><div class="sfe-question-sort" data-sec="${sec}">`;
 for(const id of builder.order[sec]){
   const q=STANDARD_QUESTIONS[sec].find(q=>q[0]===id),f=builder.fields.find(x=>x.id===id);
   if(!q&&!f)continue;
   const label=q?q[1]:f.label,mandatory=q?q[2]:!!f.required,optional=q&&!q[2],hidden=builder.hidden.includes(id);
   out+=`<div class="sfe-question-item ${hidden?'sfe-question-muted':''}" draggable="true" data-qid="${esc(id)}" data-sec="${sec}"><span class="sfe-grip" aria-label="Drag to reorder" title="Drag to reorder">⠿</span><span class="sfe-question-name"><b>${esc(label)}</b><small>${f?'Custom '+f.type:mandatory?'Protected field':'Optional field'}${hidden?' · Hidden':''}</small></span><span class="sfe-question-actions"><button type="button" data-qmove="up" title="Move question up" aria-label="Move ${esc(label)} up">↑</button><button type="button" data-qmove="down" title="Move question down" aria-label="Move ${esc(label)} down">↓</button>${optional?`<button type="button" data-qhide="${esc(id)}">${hidden?'Show':'Hide'}</button>`:''}${f?`<button type="button" data-qedit="${esc(id)}">Edit</button><button type="button" data-qdelete="${esc(id)}" class="sfe-qdelete">Delete</button>`:''}</span></div>`;
 }out+='</div></section>'}
 container.innerHTML=out;
}
function builderRefresh(){builderRender();refreshPreview()}
function swapQuestion(id,delta,sec){const order=builder.order[sec];const i=order.indexOf(id),j=i+delta;if(i<0||j<0||j>=order.length)return;[order[i],order[j]]=[order[j],order[i]];builderRefresh()}
function questionClick(e){const item=e.target.closest('[data-qid]');if(!item)return;const id=item.dataset.qid,sec=item.dataset.sec;
 if(e.target.closest('[data-qmove]')){swapQuestion(id,e.target.closest('[data-qmove]').dataset.qmove==='up'?-1:1,sec);return}
 if(e.target.closest('[data-qhide]')){builder.hidden=builder.hidden.filter(x=>x!==id);if(e.target.textContent==='Hide')builder.hidden.push(id);builderRefresh();return}
 if(e.target.closest('[data-qdelete]')){if(!confirm('Delete this custom field from the form?'))return;builder.fields=builder.fields.filter(x=>x.id!==id);builder.order[sec]=builder.order[sec].filter(x=>x!==id);builderRefresh();return}
 if(e.target.closest('[data-qedit]')){const card=[...$('sfeBuilder').querySelectorAll('[data-index]')].find(x=>builder.fields[Number(x.dataset.index)]?.id===id);card?.scrollIntoView({block:'center',behavior:'smooth'});card?.querySelector('[data-prop="label"]')?.focus()}
}
let dragging=null;
$('sfeBuilder').addEventListener('click',e=>{if(e.target.closest('#sfeQuestionManager'))questionClick(e)});
$('sfeBuilder').addEventListener('dragstart',e=>{const item=e.target.closest('.sfe-question-item');if(!item)return;dragging={id:item.dataset.qid,sec:item.dataset.sec};e.dataTransfer.effectAllowed='move'});
$('sfeBuilder').addEventListener('dragover',e=>{if(dragging&&e.target.closest('.sfe-question-item'))e.preventDefault()});
$('sfeBuilder').addEventListener('drop',e=>{const item=e.target.closest('.sfe-question-item');if(!item||!dragging||item.dataset.sec!==dragging.sec)return;e.preventDefault();const order=builder.order[dragging.sec];const from=order.indexOf(dragging.id),to=order.indexOf(item.dataset.qid);if(from<0||to<0)return;order.splice(from,1);order.splice(to,0,dragging.id);dragging=null;builderRefresh()});
$('sfeBuilder').addEventListener('dragend',()=>{dragging=null});

function handleBuilderClick(e){
 if(e.target.closest('#sfeAddField')){
  if(builder.fields.length>=35){message('Maximum 35 extra fields.',true);return}
  const id='extra_'+Math.random().toString(36).slice(2,13);
  builder.fields.push({id,label:'New field',type:'text',section:'shipment',required:false,options:[],placeholder:''});builder.order.shipment.push(id);builderRefresh();return;
 }
 const card=e.target.closest('[data-index]');if(!card)return;
 const i=Number(card.dataset.index);
 if(e.target.closest('[data-remove]')){const f=builder.fields[i];builder.fields.splice(i,1);builder.order[f.section]=builder.order[f.section].filter(x=>x!==f.id);builderRefresh();return}
 const move=e.target.closest('[data-move]');if(move){const j=i+(move.dataset.move==='up'?-1:1);if(j>=0&&j<builder.fields.length)[builder.fields[i],builder.fields[j]]=[builder.fields[j],builder.fields[i]];builderRefresh()}
}
function handleBuilderChange(e){
 if(e.target.dataset.hide){const id=e.target.dataset.hide;builder.hidden=builder.hidden.filter(k=>k!==id);if(e.target.checked)builder.hidden.push(id);builderRefresh();return}
 const card=e.target.closest('[data-index]'),prop=e.target.dataset.prop;if(!card||!prop)return;
 const f=builder.fields[Number(card.dataset.index)];if(!f)return;
 if(prop==='required')f.required=e.target.checked;
 else if(prop==='options')f.options=e.target.value.split('\n').map(t=>t.trim()).filter(Boolean).slice(0,25);
 else {if(prop==='section'&&f.section!==e.target.value){builder.order[f.section]=builder.order[f.section].filter(x=>x!==f.id);builder.order[e.target.value].push(f.id)}f[prop]=e.target.value;}
 if(prop==='type'||prop==='section')builderRender();
 clearTimeout(debounce);debounce=setTimeout(refreshPreview,360);
}
$('sfeBuilder').addEventListener('click',handleBuilderClick);
$('sfeArrange').onclick=()=>{$('sfeNav').querySelectorAll('button').forEach(x=>x.classList.toggle('active',x.dataset.section==='builder'));builderRender();$('sfeQuestionManager').scrollIntoView({block:'start',behavior:'smooth'})};
$('sfeBuilder').addEventListener('change',handleBuilderChange);
$('sfeBuilder').addEventListener('input',e=>{if(e.target.matches('input:not([type=checkbox]),textarea'))handleBuilderChange(e)});
function renderFields(){let active=$('sfeNav').querySelector('.active')?.dataset.section||'0';$('sfeNav').innerHTML=GROUPS.map((g,i)=>`<button type="button" data-section="${i}" class="${active===String(i)?'active':''}">${esc(g.name)}</button>`).join('')+`<button type="button" data-section="builder" class="${active==='builder'?'active':''}">＋ Fields & Layout</button>`;if(active==='builder'){builderRender();return}$('sfeBuilder').hidden=true;$('sfeFields').hidden=false;const g=GROUPS[Number(active)];$('sfeFields').innerHTML=`<h4>${esc(g.name)}</h4><div class="sfe-grid">`+g.items.map(([key,label])=>`<label class="sfe-field"><span>${esc(label)}</span>${key==='intro'||key==='feeHelp'||key==='signatureHelp'||key==='termsDefault'||key==='confirmation'?`<textarea data-key="${esc(key)}" rows="3">${esc(state[key])}</textarea>`:`<input data-key="${esc(key)}" type="text" value="${esc(state[key])}">`}</label>`).join('')+'</div>';}
let debounce;
function refreshPreview(){try{const html=makeHTML();$('sfePreview').srcdoc=html;message('Preview ready. Changes appear here automatically.')}catch(e){$('sfePreview').srcdoc='<!doctype html><html><body style="font-family:Arial;padding:24px;color:#17394a"><h2>Preview unavailable</h2><p>Check the form template and try again.</p></body></html>';message(e.message,true)}}
$('sfeNav').onclick=e=>{const b=e.target.closest('[data-section]');if(!b)return;$('sfeNav').querySelectorAll('button').forEach(x=>x.classList.remove('active'));b.classList.add('active');renderFields()};
$('sfeFields').oninput=e=>{const key=e.target.dataset.key;if(!Object.hasOwn(DEFAULT,key))return;state[key]=e.target.value;clearTimeout(debounce);debounce=setTimeout(refreshPreview,450)};
async function open(){wrap.hidden=true;hero.hidden=true;host.hidden=false;message('Loading supplier form template…');try{if(!template&&location.protocol!=='file:'){const response=await fetch('supplier_form.html',{cache:'no-store'});if(!response.ok)throw Error('Unable to load supplier_form.html ('+response.status+')');template=await response.text()}if(!template)template=bundledTemplate();if(!template)throw Error('Supplier form template missing from package. Extract the entire ZIP.');renderFields();refreshPreview();host.scrollIntoView({block:'start',behavior:'smooth'})}catch(e){renderFields();refreshPreview();message(e.message,true)}}
button.addEventListener('click',e=>{e.preventDefault();open()});
$('sfeBack').onclick=()=>{host.hidden=true;wrap.hidden=false;hero.hidden=false;root.scrollIntoView({block:'start',behavior:'smooth'})};
$('sfeSave').onclick=()=>{try{localStorage.setItem(KEY,JSON.stringify({...state,customFields:builder.fields,hiddenStandard:builder.hidden,layoutOrder:reorderConfig(builder.order)}));message('Template settings saved in this browser. Export settings JSON to back them up.')}catch(e){message('Unable to save: '+e.message,true)}};
$('sfeDownload').onclick=()=>{try{download(makeHTML(true),'BoilerMech_Supplier_Form_Edited.html','text/html;charset=utf-8');message('Edited offline form downloaded. This file works without access to your server.')}catch(e){message(e.message,true)}};
$('sfeExport').onclick=()=>{download(JSON.stringify({schema:'boilermech-supplier-form-settings-v2',settings:{...state,customFields:builder.fields,hiddenStandard:builder.hidden,layoutOrder:reorderConfig(builder.order)}},null,2),'Supplier_Form_Settings.json','application/json')};
$('sfeImport').onchange=async e=>{const file=e.target.files?.[0];if(!file)return;try{if(file.size>100000)throw Error('Settings file too large');const obj=JSON.parse(await file.text());if(!['boilermech-supplier-form-settings-v1','boilermech-supplier-form-settings-v2'].includes(obj.schema)||typeof obj.settings!=='object'||!obj.settings)throw Error('Not a compatible form settings file');state={...DEFAULT};for(const k of Object.keys(DEFAULT))if(typeof obj.settings[k]==='string')state[k]=obj.settings[k].slice(0,4000);builder.fields=Array.isArray(obj.settings.customFields)?obj.settings.customFields.map(normalizeField).filter(Boolean).slice(0,35):[];builder.hidden=Array.isArray(obj.settings.hiddenStandard)?obj.settings.hiddenStandard.filter(k=>OPTIONAL.some(v=>v[0]===k)):[];builder.order=reorderConfig(obj.settings.layoutOrder);renderFields();refreshPreview();message('Settings imported. Click Save template settings to keep them.')}catch(err){message(err.message,true)}finally{e.target.value=''}};
$('sfePreviewTheme').onchange=refreshPreview;
const watchTheme=new MutationObserver(()=>{if($('sfePreviewTheme').value==='auto'&&!host.hidden)refreshPreview()});watchTheme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
$('sfeReset').onclick=()=>{if(!confirm('Restore the original supplier form labels and instructions?'))return;state={...DEFAULT};builder={fields:[],hidden:[],order:{}};builder.order=reorderConfig(builder.order);renderFields();refreshPreview();message('Default form layout and labels restored. Click Save template settings to persist.')} ;
})();
