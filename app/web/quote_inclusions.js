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
// 1C69: "Not included", "excluding", "without" never make a price inclusive
const NEG=/\b(?:excl(?:\.|uded|uding|usive)?|not\s+incl\w*|not\s+included|without|except)\b/i;
const isBundle=r=>!NEG.test(String(r.name||''))&&(BUNDLE.test(`${r.name||''} ${r.description||''}`)||INCL_RE.test(r.name||''));
const presetFor=r=>{const t=`${r.name||''} ${r.description||''}`;return (PRESETS.find(([re])=>re.test(t))||PRESETS[PRESETS.length-1])[1]};
const priced=b=>!!b&&!b.notApplicable&&String(b.rate??'').trim()!=='';
const locked=()=>typeof isFinalLocked==='function'?isFinalLocked():false;
const rowText=r=>[r.name,r.description!==r.name?r.description:'',r.explanation,r.evidence].filter(Boolean).join(' \n ');
const allRows=()=>api.doc?api.doc.sections.flatMap(sec=>sec.rows.map(r=>({sec,r}))):[];
const findRow=id=>allRows().find(x=>x.r.id===id)?.r||null;
const supName=sid=>{const i=api.doc.suppliers.findIndex(s=>s.id===sid);const s=api.doc.suppliers[i];return (s&&String(s.name||'').trim())||`Supplier ${i+1}`};
const money=v=>typeof MONEY==='function'?MONEY(v):Number(v).toFixed(2);
const shortName=r=>String(r?.name||'inclusive price').split('\n')[0].replace(/\s*[\(\[].*$/,'').replace(INCL_RE,'').trim().slice(0,32)||'inclusive price';

/** Rows (other than the bundle) whose fee is one of the included charges (1C68: a typed name also covers the fee line of that name). */
function coveredRows(bundle,includes){const want=new Set(includes),low=new Set([...want].map(x=>String(x).toLowerCase()));
  return allRows().map(x=>x.r).filter(r=>r.id!==bundle.id&&!isBundle(r)&&([...keysOf(r.name)].some(k=>want.has(k))||low.has(String(r.name||'').split('\n')[0].trim().toLowerCase())))}
/* 1C68 · an inclusive (lump-sum) price compared fee by fee. The lines it covers are split out of it: by the supplier's own
   figures where it gave them (bid.splits), otherwise in proportion to what the other suppliers charge for each line (≈). */
/* 1C69: what asks "What's in it?" — only a real lump sum: a price above zero whose NAME says all-in / lump sum / package /
   FOB / CIF / door to door / local charges …, or whose unit is LS / lump sum and whose name is not one single charge.
   (1C68 also took the unit LOT — the mapper writes LOT on every line printed without a unit — so VAT, fumigation and
   insurance lines at RM 0 were all asked "What's in it?".) */
const LS_UOM=/^\s*(?:ls|l\/s|lump\s*sum|lumpsum|all[\s-]*in)\s*$/i;
const STRONG=/\b(?:all[\s-]*in(?:clusive)?|lump\s*sum|lumpsum|package\s*(?:price|rate|deal)?|fob|cif|cfr|c\s*&\s*f|cnf|dap|ddp|ddu|door[\s-]*to[\s-]*door|turnkey|local\s+charges|origin\s+charges|destination\s+charges)\b/i;
const SINGLE=/\b(?:vat|gst|sst|tax(?:es)?|dut(?:y|ies)|insurance|fumigat\w*|survey\w*|inspection|thc|b\s*\/\s*l|seal|vgm|edi|telex|d\s*\/\s*o|toll|escort|permit|storage|demurrage|detention|waiting)\b/i;
const bundleLike=(r,b)=>{const nm=String(r.name||'').split('\n')[0];if(NEG.test(nm)||!priced(b))return false;const v=price(b);if(!(v>0))return false;
  return STRONG.test(nm)||INCL_RE.test(nm)||(LS_UOM.test(String(b&&b.uom||''))&&!SINGLE.test(nm))};
const isIn=(b,id)=>!!b&&!!b.notApplicable&&b.includedIn===id;
const coveredOf=(bundle,sid)=>allRows().map(x=>x.r).filter(r=>r.id!==bundle.id&&isIn(r.bids?.[sid],bundle.id));
const num=v=>{const n=Number(String(v??'').replace(/[^\d.\-]/g,''));return String(v??'').trim()!==''&&isFinite(n)?n:null};
const rnd=v=>Math.round(v*100)/100;
/** what the other suppliers charge for one line on its own (not inside an inclusive price) */
function plainOthers(row,sid){return api.doc.suppliers.filter(s=>s.id!==sid).map(s=>{const b=row.bids?.[s.id];return priced(b)&&!(b.includes||[]).length?price(b):null}).filter(v=>v!=null&&v>0)}
const median=a=>{const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length?(s.length%2?s[m]:(s[m-1]+s[m])/2):null};
/** {rowId:{amount,how}} — how: stated (its own figure) / est (from the other suppliers) / even / none */
function splitOf(bundle,sid,splits,cover){const b=bundle.bids?.[sid];const total=priced(b)?price(b)||0:0,out={},stated={};
  const lines=[...(plainOthers(bundle,sid).length?[bundle]:[]),...(cover||coveredOf(bundle,sid))];const ids=lines.map(r=>r.id);
  for(const [k,v] of Object.entries(splits||b?.splits||{})){const n=num(v);if(n!=null&&n>=0&&ids.includes(k))stated[k]=n}
  const left=Math.max(0,total-Object.values(stated).reduce((a,v)=>a+v,0));
  for(const [k,v] of Object.entries(stated))out[k]={amount:rnd(v),how:'stated'};
  const rest=lines.filter(r=>!(r.id in stated));if(!rest.length)return out;
  const w=new Map();for(const r of rest){const m=median(plainOthers(r,sid));if(m)w.set(r.id,m)}
  const base=[...w.values()].reduce((a,v)=>a+v,0);
  for(const r of rest)out[r.id]=base>0?(w.has(r.id)?{amount:rnd(left*w.get(r.id)/base),how:'est'}:{amount:null,how:'none'}):{amount:rnd(left/rest.length),how:'even'};
  return out}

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

/* 1C69 · "Fumigation: included", "Insurance — inclusive", "Rates are inclusive of THC & B/L" in a scanned quote: those
   charges are inside the supplier's main price of that quote (its largest line, freight / transport first). The covered
   lines show "in <main fee>" and the main price lists them, so the comparison and AI Verification need no editing. */
function linkIncluded(c,sid){if(!api.doc||locked())return 0;const QA=api.QA&&api.QA();if(!QA||!QA.lines)return 0;
  const inc=c.plan.filter(x=>x.l&&x.l.status==='included');if(!inc.length)return 0;
  const rows=allRows().map(x=>x.r).filter(r=>priced(r.bids?.[sid])&&!(r.bids[sid].includedIn));if(!rows.length)return 0;
  const MAIN=/freight|transport|truck|lorry|haulage|trailer|all[\s-]*in|lump|package|delivery|door/i;
  const main=rows.slice().sort((a,b)=>(MAIN.test(b.name||'')-MAIN.test(a.name||''))||((price(b.bids[sid])||0)-(price(a.bids[sid])||0)))[0];
  if(!main||!(price(main.bids[sid])>0))return 0;
  const names=new Set(main.bids[sid].includes||[]);let k=0;
  for(const x of inc){const text=`${x.l.raw||''} ${x.l.description||''}`;
    const listed=parseIncludes(text);const own=listed.length?listed:[canonical(String(x.l.description||'').replace(INCL_RE,' ').replace(/[:\-–]\s*$/,'').trim())].filter(Boolean);
    own.forEach(n=>names.add(n));
    const r=x.p&&x.p.action==='match'?findRow(x.p.rowId):null;
    if(r&&r.id!==main.id){const b=r.bids?.[sid];if(!b||!priced(b)){r.bids[sid]={rate:'',qty:'',uom:'',fx:'1',notApplicable:true,includedIn:main.id};k++}}
    else if(!r)k++}
  if(!k)return 0;
  const list=[...names].slice(0,30);const b=main.bids[sid];b.includes=list;b.includesAuto=true;
  // the other lines of this quotation that the list names, still empty for this supplier, are covered too
  for(const r of coveredRows(main,list)){const x=r.bids?.[sid];if(!x||(!priced(x)&&!x.includedIn))r.bids[sid]={rate:'',qty:'',uom:'',fx:'1',notApplicable:true,includedIn:main.id}}
  return k}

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
    const e=splitOf(host,s.id)[r.id];if(e&&e.amount!=null){const x=document.createElement('span');x.className='qi-est'+(e.how==='stated'?' own':'');x.textContent=(e.how==='stated'?'':'≈ ')+money(e.amount);
      x.title=e.how==='stated'?`${supName(s.id)}'s own figure for this line`:e.how==='est'?'Its share of the inclusive price, estimated from what the other suppliers charge for this line — not the supplier\'s own figure':'An even share of the inclusive price — nothing to go by';cell.append(x)}
    cell.closest('tr')?.querySelectorAll(`input[data-sid="${CSS.escape(s.id)}"]`).forEach(i=>{if(!i.value)i.placeholder='incl.'});return}}
  if(!priced(b))return;
  const n=(b.includes||[]).length;
  if(n){const c=document.createElement('button');c.type='button';c.className='qi-chip'+(b.includesAuto?' auto':'');c.dataset.qi=`${r.id}|${s.id}`;c.textContent=`Incl. ${n}${b.includesAuto?' · auto':''}`;c.title=`Includes: ${b.includes.join(', ')}${b.includesAuto?' (read from the fee text — click to check)':''}`;cell.append(c);return}
  if(lock)return;const a=document.createElement('button');a.type='button';const ask=bundleLike(r,b);a.className='qi-add'+(ask?' hint':'');a.dataset.qi=`${r.id}|${s.id}`;a.textContent=ask?'What\'s in it?':'+ incl.';a.title=ask?'Looks like a lump sum — tick what it covers so the suppliers can be compared fee by fee':'What does this price include? (THC, B/L, EDI …)';cell.append(a)}

/* ───── editor ───── */
let ed=null;
function dlg(){let d=document.getElementById('qiDialog');if(d)return d;d=document.createElement('dialog');d.id='qiDialog';d.className='qi-dialog';document.body.append(d);
  d.addEventListener('click',onDlgClick);
  d.addEventListener('input',e=>{if(!ed)return;const t=e.target;if(t.id==='qiPaste'){ed.paste=t.value;return}
    if(t.dataset.own){const v=t.value.trim(),id=t.dataset.own,pos=t.selectionStart;if(v)ed.splits[id]=v;else delete ed.splits[id];paint();
      const again=d.querySelector(`[data-own="${CSS.escape(id)}"]`);if(again){again.focus();try{again.setSelectionRange(pos,pos)}catch(_){}}}});d.addEventListener('keydown',e=>{if(e.target.id==='qiAdd'&&e.key==='Enter'){e.preventDefault();addTyped()}});
  d.addEventListener('close',()=>{ed=null});return d}
function openEditor(rowId,sid){const r=findRow(rowId);if(!r||!api.doc)return;const b=r.bids?.[sid]||{};
  const detected=parseIncludes(rowText(r));
  ed={rowId,sid,sel:new Set(b.includes&&b.includes.length?b.includes:detected),detected,all:false,splits:{...(b.splits||{})},paste:'',read:''};paint();const d=dlg();if(!d.open)(d.showModal?d.showModal():d.setAttribute('open',''));setTimeout(()=>d.querySelector('#qiAdd')?.focus(),30)}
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
   ${lock?'':`<div class="qi-paste"><textarea id="qiPaste" rows="2" maxlength="4000" placeholder="Paste what the supplier wrote — e.g. “All in rate inclusive of THC, B/L fee, DO and customs clearance”">${esc(ed.paste)}</textarea><button type="button" data-q="read">Read it</button></div>${ed.read?`<p class="qi-read" role="status">${ed.read}</p>`:''}`}
   <div class="qi-sel" aria-live="polite">${ed.sel.size?[...ed.sel].map(x=>`<span>${esc(x)}<button type="button" data-rm="${esc(x)}" aria-label="Remove ${esc(x)}">×</button></span>`).join(''):'<em>Nothing ticked yet — pick below or type a charge.</em>'}</div>
   ${ed.detected.length?`<section><h4>Found in the fee text <i>auto</i></h4><div class="qi-opts">${ed.detected.map(x=>chip(x)).join('')}</div></section>`:''}
   <section><h4>Usually inside “${esc(shortName(r))}”</h4><div class="qi-opts">${preset.map(x=>chip(x)).join('')}</div></section>
   ${fromQuote.length?`<section><h4>Other fees in this quotation</h4><div class="qi-opts">${fromQuote.map(x=>chip(x,`title="${esc(otherKeys.get(x).map(o=>o.name).join(' · '))}"`)).join('')}</div></section>`:''}
   ${custom.length?`<section><h4>Added by you</h4><div class="qi-opts">${custom.map(x=>chip(x)).join('')}</div></section>`:''}
   <label class="qi-type">Something else<input id="qiAdd" list="qiNames" maxlength="60" placeholder="Type a charge and press Enter — e.g. labelling" ${lock?'disabled':''}><datalist id="qiNames">${FEES.map(([n])=>`<option value="${esc(n)}">`).join('')}</datalist></label>
   <div class="qi-effect">${covered.length?`<b>${covered.length-clash.length} fee row${covered.length-clash.length===1?'':'s'}</b> in this quotation will show <em>in ${esc(shortName(r))}</em> for ${esc(supName(ed.sid))}${covered.length-clash.length?`: ${esc(covered.filter(x=>!clash.includes(x)).map(x=>String(x.name).split('\n')[0]).slice(0,5).join(', '))}`:''}.`:'Invoices that bill these charges separately will be checked against this one price in AI Verification.'}
    ${splitHtml(r,covered.filter(x=>!clash.includes(x)),lock)}
    ${clash.length?`<p class="warn">⚠ ${esc(supName(ed.sid))} also priced ${esc(clash.map(x=>String(x.name).split('\n')[0]).join(', '))} separately — possible double charge. Those prices are kept.</p>`:''}</div>
   ${api.doc.suppliers.length>1?`<label class="qi-all"><input type="checkbox" id="qiAll" ${ed.all?'checked':''}> Same list for every supplier who priced this fee</label>`:''}
   ${sameOther.length?`<div class="qi-copy">Copy from: ${sameOther.map(s=>`<button type="button" data-copy="${esc(s.id)}">${esc(supName(s.id))} (${r.bids[s.id].includes.length})</button>`).join('')}</div>`:''}
   <footer><button type="button" class="ghost" data-q="clear" ${lock?'disabled':''}>Not inclusive</button><button type="button" class="ghost" data-q="ask" title="An e-mail asking ${esc(supName(ed.sid))} what this price includes and the amount of each">✉ Ask for the breakdown</button><span></span><button type="button" class="ghost" data-q="close">Cancel</button><button type="button" class="primary" data-q="save" ${lock?'disabled':''}>Save${ed.sel.size?` · ${ed.sel.size} included`:''}</button></footer></form>`;
  if(lock)d.querySelectorAll('.qi-opt,[data-rm],[data-copy],#qiAll').forEach(x=>x.disabled=true)}
/** the lines it covers with their share: the supplier's own figure if typed, otherwise ≈ from the other suppliers */
function splitHtml(r,cover,lock){if(!cover.length)return '';const sp=splitOf(r,ed.sid,ed.splits,cover);
  const lines=[...(plainOthers(r,ed.sid).length?[r]:[]),...cover];const typed=Object.entries(ed.splits).filter(([k])=>lines.some(x=>x.id===k)).reduce((a,[,v])=>a+(num(v)||0),0);
  const p=priced(r.bids?.[ed.sid])?price(r.bids[ed.sid]):null;
  return `<table class="qi-split"><thead><tr><th>Line</th><th>Share</th><th>${esc(supName(ed.sid))}'s own figure</th></tr></thead><tbody>${lines.map(x=>{const e=sp[x.id]||{};
    return `<tr><td>${esc(String(x.name||'').split('\n')[0])}${x===r?' <small>(itself)</small>':''}</td><td class="n">${e.amount!=null?`${e.how==='stated'?'':'≈ '}${money(e.amount)}`:'—'}<small>${e.how==='stated'?'its figure':e.how==='est'?'from the others':e.how==='even'?'even share':'nobody else priced it'}</small></td>
     <td><input type="text" inputmode="decimal" data-own="${esc(x.id)}" value="${esc(ed.splits[x.id]??'')}" placeholder="if it gave one" ${lock?'disabled':''} aria-label="${esc(supName(ed.sid))}'s own amount for ${esc(String(x.name||'').split('\n')[0])}"></td></tr>`}).join('')}</tbody></table>
   ${p!=null&&typed>p+0.005?'<p class="warn">Its own figures add up to more than the price.</p>':''}`}
/** an e-mail to the supplier: which of the quotation's charges this price includes, and the amount of each */
function askBreakdown(r,sid){const m=api.doc.meta||{},nm=supName(sid),fee=String(r.name||'').split('\n')[0];const p=priced(r.bids?.[sid])?price(r.bids[sid]):null;
  const names=allRows().map(x=>x.r).filter(x=>x.id!==r.id&&String(x.name||'').trim()).map(x=>String(x.name).split('\n')[0]);
  const body=[`Dear ${nm},`,'',`Thank you for your quotation${m.project?' for '+m.project:''}${m.origin||m.destination?` (${m.origin||''} → ${m.destination||''})`:''}.`,'',
    `Your ${fee} is quoted as one amount${p!=null?' (RM '+money(p)+')':''}. To compare it with the other quotations, please let us know which of these charges it includes, and the amount of each:`,'',
    ...names.map((n,i)=>`${i+1}. ${n}`),'','Please also tell us anything that is not included (e.g. duties, taxes, storage, demurrage).','','Thank you.','','BoilerMech Sdn Bhd'].join('\n');
  let txt=body;if(encodeURIComponent(txt).length>1800){try{navigator.clipboard.writeText(body)}catch(_){}txt='(The list of charges is on your clipboard — paste it here.)'}
  const a=document.createElement('a');a.href='mailto:?subject='+encodeURIComponent(`Breakdown of your ${fee}${m.project?' · '+m.project:''}`)+'&body='+encodeURIComponent(txt);a.target='_top';document.body.append(a);a.click();a.remove();
  if(typeof toast==='function')toast(txt===body?'E-mail opened — nothing is sent until you press Send':'E-mail opened — the list of charges is on your clipboard, paste it in')}
/** "inclusive of THC, B/L & DO" pasted from the supplier: the charges it names */
function readPasted(text){let list=parseIncludes(text);if(!list.length){const t=String(text).split(/\bexcl(?:uding|usive|\.)?\b|\bnot\s+incl/i)[0];
    list=[...new Set([...keysOf(t),...t.split(/[,;\n]|\s+\/\s+|\s+&\s+|\s+\+\s+|\s+and\s+/i).map(canonical).filter(c=>c&&!BUNDLE.test(c))])].slice(0,20)}
  return list}
function addTyped(){const i=document.getElementById('qiAdd');const v=String(i?.value||'').trim();if(!v)return;const c=FEES.find(([n])=>n.toLowerCase()===v.toLowerCase())?.[0]||canonical(v)||v.slice(0,60);ed.sel.add(c);paint();setTimeout(()=>document.getElementById('qiAdd')?.focus(),0)}
function onDlgClick(e){if(!ed)return;const t=e.target.closest('button,input');if(!t)return;const d=dlg();
  if(t.id==='qiAll'){ed.all=t.checked;return}
  if(t.dataset.opt){const n=t.dataset.opt;ed.sel.has(n)?ed.sel.delete(n):ed.sel.add(n);paint();return}
  if(t.dataset.rm){ed.sel.delete(t.dataset.rm);paint();return}
  if(t.dataset.copy){const r=findRow(ed.rowId);ed.sel=new Set(r.bids[t.dataset.copy].includes||[]);paint();return}
  const q=t.dataset.q;if(!q)return;
  if(q==='close'){d.close();return}
  if(q==='ask'){const r=findRow(ed.rowId);if(r)askBreakdown(r,ed.sid);return}
  if(q==='read'){ed.paste=String(document.getElementById('qiPaste')?.value||'').trim();if(!ed.paste){ed.read='Paste what the supplier wrote first.';paint();return}
    const list=readPasted(ed.paste);list.forEach(x=>ed.sel.add(x));const r=findRow(ed.rowId);
    const hit=new Set(coveredRows(r,list).map(x=>x.id)),none=list.filter(x=>!coveredRows(r,[x]).length);
    ed.read=list.length?`Found ${list.length}: ${esc(list.join(', '))}.${hit.size?` ${hit.size} fee line${hit.size===1?'':'s'} of this quotation covered.`:''}${none.length?` <span class="warn">Not a fee line here: ${esc(none.join(', '))}</span> — kept in the list, so AI Verification still knows the invoice may bill it.`:''}`:'No charge found in it — tick them below.';
    paint();return}
  if(locked())return;
  if(q==='save'||q==='clear'){const r=findRow(ed.rowId);if(!r)return;if(typeof qxSnapshot==='function')qxSnapshot('inclusive price',false);
    const list=q==='clear'?[]:[...ed.sel];const sids=ed.all?api.doc.suppliers.filter(s=>s.id===ed.sid||priced(r.bids?.[s.id])).map(s=>s.id):[ed.sid];
    let covered=0;const clash=new Set();for(const sid of sids){const res=setIncludes(r,sid,list,false);covered+=res.covered;res.clash.forEach(x=>clash.add(String(x.name).split('\n')[0]))}
    // 1C68: the supplier's own figures for the lines (only lines this price really covers)
    const bb=r.bids?.[ed.sid];if(bb){const ok=new Set([r.id,...coveredOf(r,ed.sid).map(x=>x.id)]),sp={};
      if(q==='save')for(const [k,v] of Object.entries(ed.splits)){const n=num(v);if(ok.has(k)&&n!=null&&n>=0)sp[k]=String(v).trim().slice(0,30)}
      if(Object.keys(sp).length)bb.splits=sp;else delete bb.splits}
    d.close();afterChange();
    if(typeof toast==='function')toast(list.length?`${String(r.name).split('\n')[0]}: includes ${list.length} charge${list.length===1?'':'s'}${sids.length>1?` · ${sids.length} suppliers`:''}${covered?` · ${covered} row${covered===1?'':'s'} marked “in ${shortName(r)}”`:''}${clash.size?` · ⚠ also priced separately: ${[...clash].join(', ')}`:''}. Ctrl+Z to undo.`:'Inclusive list cleared. Ctrl+Z to undo.')}}

/* ───── 1C68 · inclusive prices compared like for like ───── */
// Each inclusive price is set against what every other supplier charges for the same lines. A supplier whose own
// inclusive price on the same fee covers the same lines is compared whole; a line it left out, or put inside another
// of its prices, makes it "not like for like" (said which). Shares marked ≈ are estimates, never the supplier's figure.
function compareHtml(){const items=[],asks=[];
  for(const {r} of allRows())for(const s of api.doc.suppliers){const b=r.bids?.[s.id];if(!priced(b))continue;
    const cov=coveredOf(r,s.id);if(cov.length)items.push({r,s,b,cov});else if(bundleLike(r,b)&&!(b.includes||[]).length)asks.push({r,s})}
  if(!items.length&&!asks.length)return '';
  const nm=sid=>esc(supName(sid)),fee=r=>esc(String(r.name||'').split('\n')[0]);
  let h=`<header><span class="qi-cmp-eyebrow">Inclusive prices</span><h3>${items.length?`${items.length} inclusive price${items.length>1?'s':''} compared line for line`:'Inclusive prices not broken down yet'}</h3>
   <p>Each price that covers other fees is set against what every other supplier charges for the same lines. “≈” is a share estimated from the other suppliers' prices — not the supplier's own figure.</p></header>`;
  for(const {r,s,b,cov} of items){const total=price(b)||0,sp=splitOf(r,s.id),lines=[r,...cov];
    const vs=api.doc.suppliers.filter(t=>t.id!==s.id).map(t=>{let sum=0,ok=0;const miss=[],other=[];
      for(const x of lines){const ob=x.bids?.[t.id];
        if(isIn(ob,r.id)){ok++;continue}                                   // inside its own price for the same fee
        if(ob&&ob.notApplicable&&ob.includedIn){other.push(String(x.name).split('\n')[0]);continue}
        if(priced(ob)){sum+=price(ob);ok++;continue}
        if(x===r){ok++;continue}                                           // no price on the inclusive line itself: nothing missing
        miss.push(String(x.name).split('\n')[0])}
      return {t,sum:rnd(sum),full:ok===lines.length,miss,other}});
    h+=`<article class="qi-cmp-card"><div class="qi-cmp-head"><b>${nm(s.id)} · ${fee(r)}</b><span class="amt">RM ${money(total)}</span>${locked()?'':`<button type="button" data-qi="${esc(r.id)}|${esc(s.id)}">Change</button>`}</div>
     <p class="qi-cmp-lines">Covers ${lines.length} line${lines.length>1?'s':''}: ${lines.map(x=>{const e=sp[x.id];return `${fee(x)}${e&&e.amount!=null?` <i>${e.how==='stated'?'':'≈'}${money(e.amount)}</i>`:''}`}).join(' · ')}</p>
     <table class="qi-cmp-vs"><thead><tr><th>Supplier</th><th>Same lines</th><th>Against ${nm(s.id)}</th></tr></thead><tbody>${vs.map(x=>{const d=rnd(x.sum-total);
      return `<tr><td>${nm(x.t.id)}</td><td>${x.sum||x.full?'RM '+money(x.sum):'—'}</td><td>${x.full?(Math.abs(d)<0.005?'<span class="same">the same</span>':`<span class="${d>0?'up':'down'}">RM ${money(Math.abs(d))} ${d>0?'more':'less'}</span>`)
        :`<span class="part">not like for like</span><small>${esc([...x.miss.map(m=>m+' not quoted'),...x.other.map(m=>m+' inside another of its prices')].slice(0,4).join(' · '))}</small>`}</td></tr>`}).join('')}</tbody></table></article>`}
  if(asks.length)h+=`<div class="qi-cmp-asks"><b>Not broken down</b>${asks.map(({r,s})=>`<span>${nm(s.id)} · ${fee(r)}${locked()?'':` <button type="button" data-qi="${esc(r.id)}|${esc(s.id)}">What's in it?</button>`}</span>`).join('')}</div>`;
  return h}
let cmpPending=0;
function renderCompare(){if(cmpPending)return;cmpPending=requestAnimationFrame(()=>{cmpPending=0;const list=document.getElementById('sectionList');if(!list||!api.doc)return;
  let host=document.getElementById('qiCompare');const h=compareHtml();
  if(!h){if(host){host.hidden=true;host.innerHTML=''}return}
  if(!host){host=document.createElement('section');host.id='qiCompare';host.className='qi-cmp';host.setAttribute('aria-label','Inclusive prices compared')}
  if(host.previousElementSibling!==list)list.after(host);host.hidden=false;host.innerHTML=h})}

/* ───── wiring ───── */
document.addEventListener('click',e=>{const b=e.target.closest('[data-qi]');if(!b||!b.closest('#sectionList,#qiCompare'))return;e.preventDefault();e.stopPropagation();const [rid,sid]=b.dataset.qi.split('|');openEditor(rid,sid)},true);
// a fee renamed to "… incl. THC, B/L" is read straight away for every supplier who priced it
document.addEventListener('change',e=>{const t=e.target;if(!t.matches?.('#sectionList textarea[data-name]')||!api.doc||locked())return;const r=findRow(t.dataset.name);if(!r||!parseIncludes(rowText(r)).length)return;
  const before=JSON.stringify(r.bids);const f=autoDetect();if(f.length&&JSON.stringify(r.bids)!==before){afterChange();toast(`Inclusive price read from the text: ${parseIncludes(rowText(r)).join(', ')} — click “Incl.” to check.`)}});
const hooks={
 afterRender(){try{decorate();renderCompare()}catch(err){console.warn('inclusions',err)}},
 // a price typed anywhere moves the shares of the inclusive prices: their covered cells and the comparison follow
 afterCell(r,s){try{const cell=document.querySelector(`[data-computed="${CSS.escape(r.id+':'+s.id)}"]`);if(cell)decorateCell(cell,r,s,locked());
   if(document.querySelector('#sectionList .qi-in')){for(const c of document.querySelectorAll('#sectionList td.qi-covered[data-computed]')){const [rid,sid]=c.dataset.computed.split(':');const rr=findRow(rid),ss=api.doc.suppliers.find(x=>x.id===sid);if(rr&&ss)decorateCell(c,rr,ss,locked())}}
   renderCompare()}catch(err){}},
 beforeQa(){const QA=api.QA();return {plan:(QA&&QA.plan&&QA.lines)?QA.lines.map((l,i)=>({l,p:QA.plan[i]})):[],before:new Set((api.doc?.suppliers||[]).map(s=>s.id)),pick:api.qaTargetSid()}},
 afterQa(c){try{const sid=c.pick||api.doc.suppliers.find(s=>!c.before.has(s.id))?.id;if(!sid)return;let n=0;const done=new Set();
   for(const x of c.plan){if(x.p?.action!=='match')continue;const r=findRow(x.p.rowId);const b=r?.bids?.[sid];if(!r||!priced(b)||(b.includes&&!b.includesAuto))continue;const list=parseIncludes(`${x.l.raw||''} ${x.l.description||''}`);if(list.length){setIncludes(r,sid,list,true);done.add(r.id);n++}}
   n+=autoDetect(sid,done).length;
   const k=linkIncluded(c,sid);
   if(n||k){afterChange();setTimeout(()=>toast(`${n?`${n} inclusive price${n===1?'':'s'} read from the supplier quote`:''}${n&&k?' · ':''}${k?`${k} charge${k===1?'':'s'} the supplier marked “included” counted inside its main price`:''} — look for the “Incl.” chips.`),4200)}}catch(err){console.warn('inclusions',err)}},
 afterImport(){try{if(autoDetect().length)afterChange()}catch(err){}}
};
window.BMQuoteInclusions={parseIncludes,keysOf,presetFor,isBundle,autoDetect,setIncludes,openEditor,decorate,splitOf,coveredOf,readPasted,renderCompare};
return hooks};
})();
