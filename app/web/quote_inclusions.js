/* BoilerMech V164E — inclusive prices in the quotation workbench.
   "FOB charges RM 1,000 (incl. THC, B/L, EDI, seal)": one click records what a supplier's price covers.
   · The list is read from the fee text automatically (incl. / inclusive of / including / all-in …).
   · Typical contents are offered for FOB, CIF, DAP, local charges, all-in freight, lump-sum transport …
   · Fees of this quotation that the price covers show "in FOB charges" for that supplier instead of a gap.
   · AI Verification links invoice fees (THC, B/L …) to the inclusive price and checks the combined amount.
   Stored per supplier: bid.includes = ['THC','B/L fee',…]; a covered row: bid.includedIn = <row id>. */
(function(){
'use strict';
/* Installed from inside the workbench (its state is private): BMInclusionsInstall(api) returns the hooks it calls. */
window.BMInclusionsInstall=function(api){
const esc=api.esc,toast=api.toast,MONEY=api.MONEY,price=api.price,qxSnapshot=api.qxSnapshot,isFinalLocked=api.isFinalLocked,changed=api.changed,renderTotals=api.renderTotals,renderSections=api.renderSections;

const FEES=[
 ['THC',/\bthc\b|terminal\s*handl/i],
 ['B/L fee',/\bb\s*\/\s*l\b|\bbl\b|bill\s*of\s*lading|\bobl\b/i],
 ['Telex release',/telex|surrender(?:ed)?\s*b/i],
 ['EDI',/\bedi\b|e-?manifest/i],
 ['VGM',/\bvgm\b|verified\s*gross/i],
 ['Seal fee',/\bseals?\b/i],
 ['Documentation',/\bdoc(?:s|ument|uments|umentation)?\b/i],
 ['Jetty charges',/jetty/i],
 ['Customs clearance',/custom|clearance|declaration|\bk[1-9]\b|brokerage/i],
 ['Forwarding',/forwarding|agency\s*fee/i],
 ['Haulage',/haulage|trucking|transport(?:ation)?\b|lorry|prime\s*mover|trailer|cartage|inland\s*delivery|pick[\s-]*up/i],
 ['Ocean freight',/ocean\s*freight|sea\s*freight|\bo\/f\b|basic\s*freight/i],
 ['BAF',/\bbaf\b|bunker|fuel\s*adjust/i],
 ['CAF',/\bcaf\b|currency\s*adjust/i],
 ['LSS',/\blss\b|low\s*sulph/i],
 ['PSS',/\bpss\b|peak\s*season/i],
 ['EBS',/\bebs\b|emergency\s*bunker/i],
 ['Insurance',/insurance/i],
 ['Toll',/\btolls?\b/i],
 ['Fuel surcharge',/fuel\s*surcharge|\bfsc\b|diesel/i],
 ['Lift on / lift off',/lift[\s-]*on|lift[\s-]*off|\blolo\b/i],
 ['D/O fee',/\bd\s*\/\s*o\b|delivery\s*order/i],
 ['Port charges',/port\s*(?:charges?|dues?|fees?)|wharfage/i],
 ['Handling',/(?<!terminal\s)handling(?!\s*agent)/i],
 ['Storage',/storage|warehous/i],
 ['Inspection',/inspection|examination|\bsurvey/i],
 ['Permit',/permit|\bpdrm\b|\bjkr\b|licen[cs]e/i],
 ['Fumigation',/fumigat/i],
 ['Crane / forklift',/crane|cranage|forklift|heavy\s*lift/i],
 ['Waiting time',/waiting/i],
 ['Escort',/escort|police/i],
 ['Lashing',/lashing|choking|securing/i],
 ['Loading / unloading',/\bloading|unloading|stuffing|unstuffing/i],
 ['Duties & taxes',/\bdut(?:y|ies)\b|import\s*tax|\bsst\b|\bgst\b/i]
];
const BUNDLE=/\b(fob|cif|cfr|c\s*&\s*f|cnf|dap|ddp|ddu|exw|fca|all[\s-]*in(?:clusive)?|inclusive|incl\b|package|lump\s*sum|local\s*charges|origin\s*charges|destination\s*charges|port\s*charges|door[\s-]*to[\s-]*door|turnkey)\b/i;
const PRESETS=[
 [/\bddp\b/i,['Haulage','Customs clearance','THC','B/L fee','Documentation','Ocean freight','BAF','Insurance','D/O fee','Port charges','Duties & taxes']],
 [/\b(dap|ddu|door[\s-]*to[\s-]*door)\b/i,['Haulage','Customs clearance','THC','B/L fee','Documentation','Ocean freight','BAF','D/O fee','Port charges']],
 [/\bcif\b/i,['Haulage','Customs clearance','THC','B/L fee','Documentation','EDI','VGM','Seal fee','Ocean freight','BAF','Insurance']],
 [/\b(cfr|c\s*&\s*f|cnf)\b/i,['Haulage','Customs clearance','THC','B/L fee','Documentation','EDI','VGM','Seal fee','Ocean freight','BAF']],
 [/\b(fob|fca)\b/i,['Haulage','Customs clearance','THC','B/L fee','Documentation','EDI','VGM','Seal fee','Forwarding']],
 [/destination\s*charges|import\s*charges/i,['THC','D/O fee','Customs clearance','Handling','Port charges']],
 [/local\s*charges|origin\s*charges|port\s*charges/i,['THC','Documentation','B/L fee','EDI','Seal fee','VGM']],
 [/freight|ocean|sea/i,['Ocean freight','BAF','CAF','LSS','PSS','EBS']],
 [/transport|haulage|trucking|lorry|delivery|low\s*loader|trailer/i,['Toll','Fuel surcharge','Loading / unloading','Waiting time','Permit','Escort']],
 [/custom|clearance|forwarding|declaration/i,['Customs clearance','Documentation','Permit','Inspection','Handling']],
 [/./,['THC','B/L fee','Documentation','EDI','Customs clearance','Haulage','Seal fee','VGM','Handling','Toll']]
];
const INCL_RE=/\b(?:incl(?:\.|uding|usive(?:\s+of)?|udes?|uded)?|inclusive(?:\s+of)?|included|all[\s-]*in(?:clusive)?\s*(?:of|with)?|covers?|consists?\s+of|comprising)\b\.?\s*[:\-–]?\s*/i;

const keysOf=text=>{const t=String(text||'');return new Set(FEES.filter(([,re])=>re.test(t)).map(([n])=>n))};
const STOP=/^(?:lump\s*sum|package|all[\s-]*in(?:clusive)?|charges?|fees?|rates?|prices?|basis|only|etc\.?|the|others?|per\s+\w+|above|below|as\s+above|everything|full|complete|total)$/i;
const canonical=piece=>{const k=FEES.find(([,re])=>re.test(piece));if(k)return k[0];
  const t=piece.replace(/[()\[\]{}"']/g,' ').replace(/^[\s,;:&+.\-–]+|[\s,;:&+.\-–]+$/g,'').replace(/\s+/g,' ');
  if(!t||STOP.test(t)||/^\d+([.,]\d+)?$/.test(t)||t.split(' ').length>5||t.length>40)return '';return t.charAt(0).toUpperCase()+t.slice(1).toLowerCase()};
/** Charges named after "incl. / inclusive of / including / all-in" in a fee text. */
const INCL_STRONG=/\b(?:incl(?:\.|uding|usive(?:\s+of)?|udes?|uded)?|inc\b\.?(?!\s*$)|inclusive(?:\s+of)?|included|covers?|consists?\s+of|comprising)\b\.?\s*[:\-–]?\s*/gi;
const INCL_ALLIN=/\ball[\s-]*in(?:clusive)?\b\s*(?:of|with)?\s*[:\-–]?\s*/gi;
/** Charges named after "incl. / inclusive of / including / INC / all-in" in a fee text (every such phrase is read). */
function parseIncludes(text){const s=String(text||'');let ms=[...s.matchAll(INCL_STRONG)];if(!ms.length)ms=[...s.matchAll(INCL_ALLIN)];if(!ms.length)return[];
  const out=[];const push=c=>{if(c&&!out.includes(c)&&!BUNDLE.test(c))out.push(c)};
  ms.forEach((m,k)=>{let tail=s.slice(m.index+m[0].length,k+1<ms.length?ms[k+1].index:s.length);
    tail=tail.split(/\)|\]|\.\s|\s[-–]\s|\*\*|\bexcl(?:uding|usive|\.)?\b|\bnot\s+incl|\bsubject\s+to\b|\bquoted\b|\n/i)[0];
    for(const piece of tail.split(/[,;]|\s+\/\s+|\s+&\s+|\s+\+\s+|\s+and\s+/i))push(canonical(piece));
    for(const kk of keysOf(tail))push(kk)});   // "THC/BL/EDI" in one piece: read the known names too
  return out.slice(0,20)}
const isBundle=r=>BUNDLE.test(`${r.name||''} ${r.description||''}`)||INCL_RE.test(r.name||'');
const presetFor=r=>{const t=`${r.name||''} ${r.description||''}`;return (PRESETS.find(([re])=>re.test(t))||PRESETS[PRESETS.length-1])[1]};
const priced=b=>!!b&&!b.notApplicable&&String(b.rate??'').trim()!=='';
const locked=()=>typeof isFinalLocked==='function'?isFinalLocked():false;
const rowText=r=>[r.name,r.description!==r.name?r.description:'',r.explanation,r.evidence].filter(Boolean).join(' \n ');
const allRows=()=>api.doc?api.doc.sections.flatMap(sec=>sec.rows.map(r=>({sec,r}))):[];
const findRow=id=>allRows().find(x=>x.r.id===id)?.r||null;
const supName=sid=>{const i=api.doc.suppliers.findIndex(s=>s.id===sid);const s=api.doc.suppliers[i];return (s&&String(s.name||'').trim())||`Supplier ${i+1}`};
const money=v=>typeof MONEY==='function'?MONEY(v):Number(v).toFixed(2);
const shortName=r=>String(r?.name||'inclusive price').split('\n')[0].replace(/\s*[\(\[].*$/,'').replace(INCL_RE,'').trim().slice(0,32)||'inclusive price';

/** Rows (other than the bundle) whose fee is one of the included charges. */
function coveredRows(bundle,includes){const want=new Set(includes);
  return allRows().map(x=>x.r).filter(r=>r.id!==bundle.id&&!isBundle(r)&&[...keysOf(r.name)].some(k=>want.has(k)))}

/** Write the list for one supplier and keep the covered rows in step. Returns {covered,clash}. */
function setIncludes(bundle,sid,list,auto){
  const b=bundle.bids[sid]||(bundle.bids[sid]={rate:'',qty:'',uom:'',fx:'1'});
  const clean=[...new Set((list||[]).map(x=>String(x).trim().slice(0,60)).filter(Boolean))].slice(0,30);
  if(clean.length){b.includes=clean;if(auto)b.includesAuto=true;else delete b.includesAuto}else{delete b.includes;delete b.includesAuto}
  // undo old links that are no longer covered
  const now=new Set(coveredRows(bundle,clean).map(r=>r.id));
  for(const {r} of allRows()){const x=r.bids?.[sid];if(x&&x.includedIn===bundle.id&&!now.has(r.id))r.bids[sid]={rate:'',qty:'',uom:'',fx:'1'}}
  let covered=0;const clash=[];
  for(const r of coveredRows(bundle,clean)){const x=r.bids?.[sid];
    if(priced(x)){clash.push(r);continue}                               // priced separately: leave it, flag a possible double charge
    if(x&&x.includedIn&&x.includedIn!==bundle.id)continue;              // already covered by another inclusive price
    r.bids=r.bids||{};r.bids[sid]={rate:'',qty:'',uom:'',fx:'1',notApplicable:true,includedIn:bundle.id};covered++}
  return {covered,clash}}

/** Find inclusive prices in the fee texts and record them. Never overwrites a list a person saved. */
function autoDetect(onlySid,skip){if(!api.doc||locked())return [];const found=[];
  for(const {r} of allRows()){if(skip&&skip.has(r.id))continue;const list=parseIncludes(rowText(r));if(!list.length)continue;
    for(const s of api.doc.suppliers){if(onlySid&&s.id!==onlySid)continue;const b=r.bids?.[s.id];if(!priced(b)||(b.includes&&!b.includesAuto))continue;
      if(b.includes&&b.includesAuto&&b.includes.join('|')===list.join('|'))continue;
      setIncludes(r,s.id,list,true);found.push({r,s,list})}}
  return found}
function afterChange(){renderSections();if(typeof renderTotals==='function')renderTotals();if(typeof changed==='function')changed()}

/* ───── grid decoration ───── */
// a deleted inclusive price leaves no "in …" marks behind
function sweepOrphans(){if(!api.doc||locked())return false;const ids=new Set(allRows().map(x=>x.r.id));let n=0;
  for(const {r} of allRows())for(const k of Object.keys(r.bids||{})){const b=r.bids[k];if(b&&b.includedIn&&!ids.has(b.includedIn)){r.bids[k]={rate:'',qty:'',uom:'',fx:'1'};n++}}
  if(n)setTimeout(()=>changed(),0);return n>0}
function decorate(){if(!api.doc)return;sweepOrphans();const lock=locked();
  for(const {r} of allRows())for(const s of api.doc.suppliers){const cell=document.querySelector(`[data-computed="${CSS.escape(r.id+':'+s.id)}"]`);if(!cell)continue;decorateCell(cell,r,s,lock)}}
function decorateCell(cell,r,s,lock){cell.querySelectorAll('.qi-chip,.qi-in,.qi-add').forEach(x=>x.remove());cell.classList.remove('qi-covered');
  const b=r.bids?.[s.id];
  if(b&&b.notApplicable&&b.includedIn){const host=findRow(b.includedIn);if(host){cell.classList.add('qi-covered');cell.innerHTML='';
    const t=document.createElement('button');t.type='button';t.className='qi-in';t.dataset.qi=`${host.id}|${s.id}`;t.textContent='in '+shortName(host);t.title=`${supName(s.id)} covers this inside “${String(host.name||'').split('\n')[0]}” — click to see what that price includes`;cell.append(t);
    cell.closest('tr')?.querySelectorAll(`input[data-sid="${CSS.escape(s.id)}"]`).forEach(i=>{if(!i.value)i.placeholder='incl.'});return}}
  if(!priced(b))return;
  const n=(b.includes||[]).length;
  if(n){const c=document.createElement('button');c.type='button';c.className='qi-chip'+(b.includesAuto?' auto':'');c.dataset.qi=`${r.id}|${s.id}`;c.textContent=`Incl. ${n}${b.includesAuto?' · auto':''}`;c.title=`Includes: ${b.includes.join(', ')}${b.includesAuto?' (read from the fee text — click to check)':''}`;cell.append(c);return}
  if(lock)return;const a=document.createElement('button');a.type='button';a.className='qi-add'+(isBundle(r)?' hint':'');a.dataset.qi=`${r.id}|${s.id}`;a.textContent='+ incl.';a.title='What does this price include? (THC, B/L, EDI …)';cell.append(a)}

/* ───── editor ───── */
let ed=null;
function dlg(){let d=document.getElementById('qiDialog');if(d)return d;d=document.createElement('dialog');d.id='qiDialog';d.className='qi-dialog';document.body.append(d);
  d.addEventListener('click',onDlgClick);d.addEventListener('keydown',e=>{if(e.target.id==='qiAdd'&&e.key==='Enter'){e.preventDefault();addTyped()}});
  d.addEventListener('close',()=>{ed=null});return d}
function openEditor(rowId,sid){const r=findRow(rowId);if(!r||!api.doc)return;const b=r.bids?.[sid]||{};
  const detected=parseIncludes(rowText(r));
  ed={rowId,sid,sel:new Set(b.includes&&b.includes.length?b.includes:detected),detected,all:false};paint();const d=dlg();if(!d.open)(d.showModal?d.showModal():d.setAttribute('open',''));setTimeout(()=>d.querySelector('#qiAdd')?.focus(),30)}
function chip(name,extra=''){const on=ed.sel.has(name);return `<button type="button" class="qi-opt${on?' on':''}" data-opt="${esc(name)}" aria-pressed="${on}" ${extra}>${on?'✓ ':''}${esc(name)}</button>`}
function paint(){const d=dlg(),r=findRow(ed.rowId);if(!r){d.close?.();return}const b=r.bids?.[ed.sid]||{};const lock=locked();
  const preset=presetFor(r).filter(x=>!ed.detected.includes(x));
  const others=allRows().map(x=>x.r).filter(x=>x.id!==r.id&&!isBundle(x)&&String(x.name||'').trim());
  const otherKeys=new Map();for(const o of others){for(const k of keysOf(o.name)){if(!otherKeys.has(k))otherKeys.set(k,[]);otherKeys.get(k).push(o)}}
  const fromQuote=[...otherKeys.keys()].filter(k=>!ed.detected.includes(k)&&!preset.includes(k));
  const custom=[...ed.sel].filter(x=>!ed.detected.includes(x)&&!preset.includes(x)&&!fromQuote.includes(x));
  const covered=coveredRows(r,[...ed.sel]);const clash=covered.filter(x=>priced(x.bids?.[ed.sid]));
  const sameOther=api.doc.suppliers.filter(s=>s.id!==ed.sid&&(r.bids?.[s.id]?.includes||[]).length);
  const p=typeof price==='function'?price(b):null;
  d.innerHTML=`<form method="dialog" onsubmit="return false"><header><div><small>INCLUSIVE PRICE · ${esc(supName(ed.sid))}</small><h3>${esc(String(r.name||'Fee').split('\n')[0])}</h3><span>${p!==null?'RM '+money(p)+' · ':''}tick everything this one price already covers</span></div><button type="button" class="x" data-q="close" aria-label="Close">×</button></header>
   <div class="qi-sel" aria-live="polite">${ed.sel.size?[...ed.sel].map(x=>`<span>${esc(x)}<button type="button" data-rm="${esc(x)}" aria-label="Remove ${esc(x)}">×</button></span>`).join(''):'<em>Nothing ticked yet — pick below or type a charge.</em>'}</div>
   ${ed.detected.length?`<section><h4>Found in the fee text <i>auto</i></h4><div class="qi-opts">${ed.detected.map(x=>chip(x)).join('')}</div></section>`:''}
   <section><h4>Usually inside “${esc(shortName(r))}”</h4><div class="qi-opts">${preset.map(x=>chip(x)).join('')}</div></section>
   ${fromQuote.length?`<section><h4>Other fees in this quotation</h4><div class="qi-opts">${fromQuote.map(x=>chip(x,`title="${esc(otherKeys.get(x).map(o=>o.name).join(' · '))}"`)).join('')}</div></section>`:''}
   ${custom.length?`<section><h4>Added by you</h4><div class="qi-opts">${custom.map(x=>chip(x)).join('')}</div></section>`:''}
   <label class="qi-type">Something else<input id="qiAdd" list="qiNames" maxlength="60" placeholder="Type a charge and press Enter — e.g. labelling" ${lock?'disabled':''}><datalist id="qiNames">${FEES.map(([n])=>`<option value="${esc(n)}">`).join('')}</datalist></label>
   <div class="qi-effect">${covered.length?`<b>${covered.length-clash.length} fee row${covered.length-clash.length===1?'':'s'}</b> in this quotation will show <em>in ${esc(shortName(r))}</em> for ${esc(supName(ed.sid))}${covered.length-clash.length?`: ${esc(covered.filter(x=>!clash.includes(x)).map(x=>String(x.name).split('\n')[0]).slice(0,5).join(', '))}`:''}.`:'Invoices that bill these charges separately will be checked against this one price in AI Verification.'}
    ${clash.length?`<p class="warn">⚠ ${esc(supName(ed.sid))} also priced ${esc(clash.map(x=>String(x.name).split('\n')[0]).join(', '))} separately — possible double charge. Those prices are kept.</p>`:''}</div>
   ${api.doc.suppliers.length>1?`<label class="qi-all"><input type="checkbox" id="qiAll" ${ed.all?'checked':''}> Same list for every supplier who priced this fee</label>`:''}
   ${sameOther.length?`<div class="qi-copy">Copy from: ${sameOther.map(s=>`<button type="button" data-copy="${esc(s.id)}">${esc(supName(s.id))} (${r.bids[s.id].includes.length})</button>`).join('')}</div>`:''}
   <footer><button type="button" class="ghost" data-q="clear" ${lock?'disabled':''}>Not inclusive</button><span></span><button type="button" class="ghost" data-q="close">Cancel</button><button type="button" class="primary" data-q="save" ${lock?'disabled':''}>Save${ed.sel.size?` · ${ed.sel.size} included`:''}</button></footer></form>`;
  if(lock)d.querySelectorAll('.qi-opt,[data-rm],[data-copy],#qiAll').forEach(x=>x.disabled=true)}
function addTyped(){const i=document.getElementById('qiAdd');const v=String(i?.value||'').trim();if(!v)return;const c=FEES.find(([n])=>n.toLowerCase()===v.toLowerCase())?.[0]||canonical(v)||v.slice(0,60);ed.sel.add(c);paint();setTimeout(()=>document.getElementById('qiAdd')?.focus(),0)}
function onDlgClick(e){if(!ed)return;const t=e.target.closest('button,input');if(!t)return;const d=dlg();
  if(t.id==='qiAll'){ed.all=t.checked;return}
  if(t.dataset.opt){const n=t.dataset.opt;ed.sel.has(n)?ed.sel.delete(n):ed.sel.add(n);paint();return}
  if(t.dataset.rm){ed.sel.delete(t.dataset.rm);paint();return}
  if(t.dataset.copy){const r=findRow(ed.rowId);ed.sel=new Set(r.bids[t.dataset.copy].includes||[]);paint();return}
  const q=t.dataset.q;if(!q)return;
  if(q==='close'){d.close();return}
  if(locked())return;
  if(q==='save'||q==='clear'){const r=findRow(ed.rowId);if(!r)return;if(typeof qxSnapshot==='function')qxSnapshot('inclusive price',false);
    const list=q==='clear'?[]:[...ed.sel];const sids=ed.all?api.doc.suppliers.filter(s=>s.id===ed.sid||priced(r.bids?.[s.id])).map(s=>s.id):[ed.sid];
    let covered=0;const clash=new Set();for(const sid of sids){const res=setIncludes(r,sid,list,false);covered+=res.covered;res.clash.forEach(x=>clash.add(String(x.name).split('\n')[0]))}
    d.close();afterChange();
    if(typeof toast==='function')toast(list.length?`${String(r.name).split('\n')[0]}: includes ${list.length} charge${list.length===1?'':'s'}${sids.length>1?` · ${sids.length} suppliers`:''}${covered?` · ${covered} row${covered===1?'':'s'} marked “in ${shortName(r)}”`:''}${clash.size?` · ⚠ also priced separately: ${[...clash].join(', ')}`:''}. Ctrl+Z to undo.`:'Inclusive list cleared. Ctrl+Z to undo.')}}

/* ───── wiring ───── */
document.addEventListener('click',e=>{const b=e.target.closest('[data-qi]');if(!b||!b.closest('#sectionList'))return;e.preventDefault();e.stopPropagation();const [rid,sid]=b.dataset.qi.split('|');openEditor(rid,sid)},true);
// a fee renamed to "… incl. THC, B/L" is read straight away for every supplier who priced it
document.addEventListener('change',e=>{const t=e.target;if(!t.matches?.('#sectionList textarea[data-name]')||!api.doc||locked())return;const r=findRow(t.dataset.name);if(!r||!parseIncludes(rowText(r)).length)return;
  const before=JSON.stringify(r.bids);const f=autoDetect();if(f.length&&JSON.stringify(r.bids)!==before){afterChange();toast(`Inclusive price read from the text: ${parseIncludes(rowText(r)).join(', ')} — click “Incl.” to check.`)}});
const hooks={
 afterRender(){try{decorate()}catch(err){console.warn('inclusions',err)}},
 afterCell(r,s){try{const cell=document.querySelector(`[data-computed="${CSS.escape(r.id+':'+s.id)}"]`);if(cell)decorateCell(cell,r,s,locked())}catch(err){}},
 beforeQa(){const QA=api.QA();return {plan:(QA&&QA.plan&&QA.lines)?QA.lines.map((l,i)=>({l,p:QA.plan[i]})):[],before:new Set((api.doc?.suppliers||[]).map(s=>s.id)),pick:api.qaTargetSid()}},
 afterQa(c){try{const sid=c.pick||api.doc.suppliers.find(s=>!c.before.has(s.id))?.id;if(!sid)return;let n=0;const done=new Set();
   for(const x of c.plan){if(x.p?.action!=='match')continue;const r=findRow(x.p.rowId);const b=r?.bids?.[sid];if(!r||!priced(b)||(b.includes&&!b.includesAuto))continue;const list=parseIncludes(`${x.l.raw||''} ${x.l.description||''}`);if(list.length){setIncludes(r,sid,list,true);done.add(r.id);n++}}
   n+=autoDetect(sid,done).length;if(n){afterChange();setTimeout(()=>toast(`${n} inclusive price${n===1?'':'s'} read from the supplier quote — look for the “Incl.” chips.`),4200)}}catch(err){console.warn('inclusions',err)}},
 afterImport(){try{if(autoDetect().length)afterChange()}catch(err){}}
};
window.BMQuoteInclusions={parseIncludes,keysOf,presetFor,isBundle,autoDetect,setIncludes,openEditor,decorate};
return hooks};
})();
