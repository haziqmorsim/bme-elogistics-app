/* 1C80 · Packing List › Overview — the first page of an open packing list.

   A packing list is a draft until the cargo is packed, and it is saved again and again on the way there. This page
   says, in this order and nothing more:
     1. which draft is open (Draft 3 · saved when, by whom · final or not) and the one thing to do with it
        (upload the next draft · save what was just read as the next draft · mark it final),
     2. what changed since the draft before — packages added, taken off, changed, renumbered, and what that does to the
        packages, the m³ and the weight (the server works it out: packing_drafts.py),
     3. what to do on this draft, each line one fact and one button to its page (Combine, Containers, Packages …),
     4. the drafts kept, to compare with or to bring back.

   window.BMPackDraft.render(host, ctx) — ctx comes from packing_page.js (draftCtx). */
(function(){
'use strict';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=v=>{const n=Number(v);return isFinite(n)?n:0};
const fx=(v,d)=>num(v).toLocaleString('en-MY',{minimumFractionDigits:d,maximumFractionDigits:d});
const n0=v=>fx(v,0),n1=v=>fx(v,1),n2=v=>fx(v,2);
const t1=kg=>fx(num(kg)/1000,1);
const sg=(v,d)=>(num(v)>0?'+':num(v)<0?'−':'±')+fx(Math.abs(num(v)),d);
const when=s=>{const d=new Date(s);return !s||isNaN(d)?'':d.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const pl=(n,a,b)=>n===1?a:b;
const who=n=>{n=String(n||'').trim();return n&&!/^unknown/i.test(n)?n:''};
const ICON={up:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg>',
 check:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>',
 merge:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4v5a6 6 0 0 0 6 6h6M6 20v-5M15 12l3 3-3 3"/></svg>',
 box:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 8.5 12 4l9 4.5v7L12 20l-9-4.5zM3 8.5l9 4.5 9-4.5M12 13v7"/></svg>',
 warn:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4 2.5 20h19zM12 10v4.5M12 17.2v.3"/></svg>',
 cam:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-2.5h6L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.6"/></svg>',
 plan:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5h14v14H5zM9 9h6M9 12.5h6M9 16h3"/></svg>'};
const KIND={added:['Added','add'],removed:['Taken off','rem'],changed:['Changed','chg'],renumbered:['Renumbered','ren']};

let el=null,ctx=null;
const S={all:false,kind:'all',arm:null,hist:false};

const dims=d=>Array.isArray(d)&&d.some(v=>v>0)?`${n2(d[0])} × ${n2(d[1])} × ${n2(d[2])} m`:'';
function chRow(r){const K=KIND[r.kind]||KIND.changed,p=r.now||r.before||{};
 const meta=[p.n>1?`${p.n} packages`:'',dims(p.dims),p.kg?n0(p.kg)+' kg':''].filter(Boolean).join(' · ');
 return `<li class="pkd-row ${K[1]}"><span class="pkd-kind ${K[1]}">${K[0]}</span>
  <div class="pkd-what"><b>${esc(r.id||'(no number)')}</b> <span>${esc(p.desc||'')}</span>
   <small>${r.kind==='changed'||r.kind==='renumbered'?(r.what||[]).map(esc).join(' · '):esc(meta)}</small></div>
  <span class="pkd-delta ${r.dCbm>0.0005?'up':r.dCbm<-0.0005?'down':''}">${Math.abs(r.dCbm)>=0.0005?sg(r.dCbm,2)+' m³':r.dN?sg(r.dN,0)+' pkg':'—'}</span></li>`}

function changesHtml(ch,title,pick){
 if(!ch)return '';
 const c=ch.count||{},moved=(c.added||0)+(c.removed||0)+(c.changed||0),B=ch.before||{},N=ch.now||{};
 const tile=(lab,a,b,unit,d)=>{const dv=num(b)-num(a);return `<div class="pkd-tile"><span>${lab}</span><b>${d?fx(b,d):n0(b)}<small> ${unit}</small></b>
   <em class="${Math.abs(dv)<(d?0.05:0.5)?'':dv>0?'up':'down'}">${Math.abs(dv)<(d?0.05:0.5)?'no change':`${sg(dv,d)} ${unit} · was ${d?fx(a,d):n0(a)}`}</em></div>`};
 const rows=(ch.rows||[]).filter(r=>S.kind==='all'?r.kind!=='renumbered'||!moved:r.kind===S.kind);
 const shown=S.all?rows:rows.slice(0,8);
 const chips=[['all','All',moved||(c.renumbered||0)],['added','Added',c.added||0],['removed','Taken off',c.removed||0],['changed','Changed',c.changed||0],['renumbered','Renumbered',c.renumbered||0]].filter(x=>x[0]==='all'||x[2]);
 return `<section class="pk-card pkd-chg">
  <div class="pkd-h"><h3>${title}</h3>${pick||''}</div>
  ${!moved&&!(c.renumbered||0)?`<p class="pkd-none">${ICON.check}<span><b>Nothing changed in the packages.</b>${ch.reordered?' Only their order on the sheet is different.':''}</span></p>`
  :`<div class="pkd-tiles">${tile('Packages',B.packages,N.packages,'pkg',0)}${tile('Volume',B.cbm,N.cbm,'m³',1)}${tile('Weight',num(B.kg)/1000,num(N.kg)/1000,'t',1)}</div>
   ${!moved?`<p class="pkd-none">${ICON.check}<span><b>The cargo is the same.</b> ${c.renumbered} package${pl(c.renumbered,' was',' were')} given another number${ch.reordered?', and the order changed':''} — nothing else.</span></p>`:''}
   ${chips.length>2||!moved?`<div class="pkd-chips" role="group" aria-label="Show">${chips.map(([k,t,n])=>`<button type="button" data-pkd-kind="${k}" aria-pressed="${S.kind===k}">${t} <span>${n}</span></button>`).join('')}</div>`:''}
   ${shown.length?`<ul class="pkd-rows">${shown.map(chRow).join('')}</ul>`:''}
   ${rows.length>8?`<button type="button" class="pkd-link" data-pkd-all>${S.all?'Show the 8 biggest only':`Show all ${rows.length}`}</button>`:''}
   ${ch.more?`<p class="pk-muted">… and ${ch.more} more.</p>`:''}`}
 </section>`}

function todoHtml(F,x){
 const rows=[];const go=(t,l)=>`<button type="button" class="pk-btn pk-sm" data-pkd-go="${t}">${l}</button>`;
 const P=F.plan||{};
 if(P.note&&P.note.dropped)rows.push(['warn',ICON.warn,`<b>${P.note.dropped} step${pl(P.note.dropped,'','s')} of the packing plan ${pl(P.note.dropped,'was','were')} left out</b> — ${(P.note.changed||[]).map(esc).join(', ')||'its packages'} changed on this draft. Plan ${pl((P.note.changed||[]).length,'it','them')} again.`,go('combine','Open Combine')]);
 if(F.combine&&F.combine.n)rows.push(['do',ICON.merge,`<b>${F.combine.n} half-full package${pl(F.combine.n,'','s')} can go into ${pl(F.combine.n,'another','others')}</b> — ${F.combine.pkgs} package${pl(F.combine.pkgs,'','s')} and ${n1(F.combine.cbm)} m³ less${F.combine.first?` (${esc(F.combine.first)}${F.combine.n>1?' …':''})`:''}.`,go('combine','Open Combine')]);
 if(F.load&&F.load.boxes&&F.load.pending)rows.push(['info',ICON.box,'The containers are being worked out…',go('advice','Open AI advice')]);
 else if(F.load&&F.load.boxes)rows.push(['info',ICON.box,`<b>${F.load.mix?esc(F.load.mix):F.load.now+' × '+esc(F.load.type)}</b> by sea as the draft stands${F.load.after<F.load.now?` — <b>${F.load.afterMix?esc(F.load.afterMix):F.load.after}</b> after combining`:''}${F.load.over?` · ${F.load.over} package${pl(F.load.over,' does','s do')} not go in a container`:''}${F.load.saved?` · plan saved by ${esc(F.load.saved.by||'someone')}`:''}.`,go('advice','Open AI advice')]);
 if(F.lorry&&F.lorry.pending)rows.push(['info',ICON.box,'The lorries are being worked out…',go('load','Open Load plan')]);
 if(F.lorry&&F.lorry.n)rows.push([F.lorry.left?'warn':'info',ICON.box,`<b>${F.lorry.types}</b> by road${F.lorry.least!=null&&F.lorry.n<=F.lorry.least?' — the least possible':''}, every axle within its limit${F.lorry.left?` · ${F.lorry.left} package${pl(F.lorry.left,' fits','s fit')} no lorry`:''}${F.lorry.saved?` · plan saved by ${esc(F.lorry.saved.by||'someone')}`:''}.`,go('load','See the lorries in 3D')]);
 const miss=[F.noSize?`${F.noSize} without a size`:'',F.noKg?`${F.noKg} without a weight`:'',F.noItems&&F.noItems<(x.packages||[]).length?`${F.noItems} without item lines`:''].filter(Boolean);
 if(miss.length)rows.push(['warn',ICON.warn,`<b>To correct on the sheet:</b> ${miss.join(' · ')} — the volume, the containers and the combining leave them out until it is filled in.`,go('analysis','Open Analysis')]);
 if(F.read&&F.read.readOk===false)rows.push(['warn',ICON.warn,`<b>The reading differs from the sheet's own totals</b> — check it before anything else.`,go('analysis','Open Analysis')]);
 if(P.steps&&!(P.note&&P.note.dropped))rows.push(['info',ICON.plan,`<b>${P.steps} step${pl(P.steps,'','s')} in the packing plan</b> — print the sheet for the packer from Combine.`,go('combine','Open Combine')]);
 if(F.photos!=null)rows.push(['info',ICON.cam,F.photos?`<b>${F.photos} photo${pl(F.photos,'','s')}</b> kept with it.`:`<b>No photos yet</b> — add them package by package as the crates are packed.`,go('photos','Open Packages')]);
 return `<section class="pk-card pkd-todo"><div class="pkd-h"><h3>On this draft</h3></div>
  ${rows.length?`<ul class="pkd-todos">${rows.map(([k,ic,t,b])=>`<li class="${k}"><i>${ic}</i><p>${t}</p>${b}</li>`).join('')}</ul>`:`<p class="pkd-none">${ICON.check}<span><b>Nothing to do.</b> No half-full packages, nothing missing on the sheet.</span></p>`}
 </section>`}

function savedHtml(){
 const x=ctx.list,d=ctx.draft||{no:1,status:'draft'},O=ctx.overview,data=O&&O.data,cur=data?data.current:null,fin=d.status==='final';
 const drafts=data?data.drafts||[]:[];
 const edit=canEdit();
 const pick=drafts.length>1?`<label class="pkd-pick">Compare with <select class="pk-input" data-pkd-against aria-label="Compare with which draft">${drafts.map(k=>`<option value="${k.no}"${data.against===k.no?' selected':''}>Draft ${k.no}${k.savedAt?' · '+esc(when(k.savedAt)):''}</option>`).join('')}</select></label>`:'';
 const head=`<section class="pk-card pkd-now ${fin?'final':''}">
  <div class="pkd-nowl"><span class="pkd-no" aria-hidden="true"><small>${fin?'Final':'Draft'}</small><b>${d.no}</b></span>
   <div><h2>${fin?`Final <small>draft ${d.no}</small>`:`Draft ${d.no}`}${data&&!fin?` <small>${drafts.length?`${drafts.length} earlier draft${pl(drafts.length,'','s')} kept`:'the first one'}</small>`:''}</h2>
    <p>${cur&&cur.savedAt?`Saved ${esc(when(cur.savedAt))}${who(cur.savedBy)?' by '+esc(who(cur.savedBy)):''}`:'Saved in the library'}${cur&&cur.file?` · ${esc(cur.file)}`:x.file?` · ${esc(x.file)}`:''}${fin&&data&&who(data.statusBy)?` · marked final by ${esc(who(data.statusBy))}`:''}</p>
    ${d.reopened?`<p class="pkd-re">It was marked final, then saved again with other packages — so it is a draft again.</p>`:''}
    ${fin?'':`<p class="pkd-hint">A draft can still change. When the packer sends a new list, upload it here — it becomes Draft ${d.no+1} and this page shows what changed.</p>`}</div></div>
  ${edit?`<div class="pkd-acts"><button type="button" class="pk-btn pk-primary" data-pkd-upload>${ICON.up}<span>Upload ${fin?'a new':'the next'} draft</span></button>
   <button type="button" class="pk-btn" data-pkd-status="${fin?'draft':'final'}" title="${fin?'It can change again':'The cargo is packed as on this list — it will say Final in Shipments'}">${fin?'Back to draft':'Mark as final'}</button></div>`:''}
 </section>`;
 const chg=O&&O.error?`<section class="pk-card"><p class="pk-bad">${esc(O.error)}</p></section>`
  :!data?`<section class="pk-card pkd-chg"><p class="pk-muted">Loading the drafts…</p></section>`
  :drafts.length?changesHtml(data.changes,`What changed since Draft ${data.against}`,pick)
  :`<section class="pk-card pkd-chg"><p class="pkd-none">${ICON.check}<span><b>This is the first draft.</b> Nothing to compare it with yet.</span></p></section>`;
 const hist=data&&drafts.length?`<section class="pk-card pkd-hist"><div class="pkd-h"><h3>Drafts kept <small>${drafts.length+1}</small></h3><button type="button" class="pkd-link" data-pkd-hist aria-expanded="${S.hist}">${S.hist?'Hide':'Show'}</button></div>
  ${S.hist?`<div class="pk-tablewrap"><table class="pk-table pkd-table"><thead><tr><th>Draft</th><th>Saved</th><th>By</th><th class="r">Packages</th><th class="r">Volume</th><th class="r">Weight</th><th></th></tr></thead><tbody>
   <tr class="sel"><td><b>Draft ${data.no}</b> <span class="pkd-cur">open</span></td><td>${esc(when(cur.savedAt))}</td><td>${esc(who(cur.savedBy)||'—')}</td><td class="r">${n0((cur.totals||{}).packages)}</td><td class="r">${n1((cur.totals||{}).cbm)} m³</td><td class="r">${t1((cur.totals||{}).kg)} t</td><td></td></tr>
   ${drafts.map(k=>`<tr><td><b>Draft ${k.no}</b></td><td>${esc(when(k.savedAt))}</td><td>${esc(who(k.savedBy)||'—')}</td><td class="r">${n0((k.totals||{}).packages)}</td><td class="r">${n1((k.totals||{}).cbm)} m³</td><td class="r">${t1((k.totals||{}).kg)} t</td>
    <td class="r"><span class="pkd-tacts"><button type="button" class="pkd-link" data-pkd-cmp="${k.no}">Compare</button>${edit?`<button type="button" class="pkd-link ${S.arm===k.no?'armed':''}" data-pkd-restore="${k.no}" title="Make Draft ${k.no} the open draft again — today's draft is kept first">${S.arm===k.no?'Bring back — sure?':'Bring back'}</button>`:''}</span></td></tr>`).join('')}</tbody></table></div>
   <p class="pk-muted pkd-keep">The package rows of the last 20 drafts are kept (never the file). Bringing one back keeps today's draft first.</p>`:''}</section>`:'';
 return head+chg+todoHtml(ctx.facts||{},x)+hist}

function uploadHtml(){
 const x=ctx.list,U=ctx.upload||{},h=U.continues,D=U.diff,data=D&&D.data,edit=canEdit();
 const opts=`<option value="">A new list (not a draft of a saved one)</option>${(U.candidates||[]).map(c=>`<option value="${esc(c.id)}"${h&&h.id===c.id?' selected':''}>${esc(c.label)} — Draft ${c.no} now</option>`).join('')}`;
 const nextNo=data?data.no+1:null,same=data&&data.identical;
 const head=`<section class="pk-card pkd-now new">
  <div class="pkd-nowl"><span class="pkd-no new" aria-hidden="true"><small>New</small><b>${ICON.up}</b></span>
   <div><h2>Read from the file <small>not saved yet</small></h2>
    <p>${esc(x.file||x.label)}${U.savedNow?' · saved':''}</p>
    ${(U.candidates||[]).length?`<label class="pkd-next">This is <select class="pk-input" data-pkd-next aria-label="Which saved list this is the next draft of">${opts}</select></label>`:''}
    ${h&&data?`<p class="pkd-hint">${same?`It says the same as Draft ${data.no} of ${esc(data.label)} — there is nothing new to save.`:`Saving keeps it as <b>Draft ${nextNo} of ${esc(data.label)}</b>; Draft ${data.no} stays in its history${data.status==='final'?' (the list was marked final — it becomes a draft again)':''}.`}</p>`
     :h&&D&&D.error?`<p class="pk-bad">${esc(D.error)}</p>`:h?`<p class="pkd-hint">Comparing with ${esc(h.label)}…</p>`
     :`<p class="pkd-hint">Saving keeps it in Shipments as Draft 1 of a new list.</p>`}</div></div>
  ${edit?`<div class="pkd-acts"><button type="button" class="pk-btn pk-primary" data-pkd-save ${same?'disabled':''}>${h&&nextNo?`Save as Draft ${nextNo}`:h?'Save as the next draft':'Save to library'}</button></div>`:''}
 </section>`;
 const chg=h&&data&&!same?changesHtml(data.changes,`What changes against Draft ${data.no} of ${esc(data.label)}`,''):'';
 return head+chg+todoHtml(ctx.facts||{},x)}

const canEdit=()=>{const u=window.BM_CURRENT_USER;if(!u)return true;return u.role==='admin'||(u.permissions&&u.permissions.packing==='edit')};
function draw(){if(!el||!ctx||!ctx.list)return;
 el.innerHTML=`<div class="pkd">${ctx.source==='saved'&&ctx.saved?savedHtml():uploadHtml()}</div>`}
function onClick(e){const t=e.target.closest('button');if(!t||!el||!el.contains(t))return;const d=t.dataset;
 if(d.pkdGo){ctx.goTab(d.pkdGo);return}
 if(d.pkdAll!==undefined){S.all=!S.all;return draw()}
 if(d.pkdKind){S.kind=d.pkdKind;S.all=false;return draw()}
 if(d.pkdHist!==undefined){S.hist=!S.hist;return draw()}
 if(d.pkdUpload!==undefined){ctx.pickFile();return}
 if(d.pkdSave!==undefined){t.disabled=true;ctx.save();return}
 if(d.pkdStatus){t.disabled=true;ctx.setStatus(d.pkdStatus);return}
 if(d.pkdCmp){S.kind='all';S.all=false;ctx.pickAgainst(+d.pkdCmp);try{el.querySelector('.pkd-chg').scrollIntoView({block:'nearest',behavior:'smooth'})}catch(_){}return}
 if(d.pkdRestore){const no=+d.pkdRestore;if(S.arm!==no){S.arm=no;S.armAt=Date.now();draw();setTimeout(()=>{if(S.arm===no){S.arm=null;draw()}},6000);return}if(Date.now()-(S.armAt||0)<600)return;S.arm=null;t.disabled=true;ctx.restore(no);return}}
function onChange(e){const t=e.target;if(!el||!el.contains(t))return;
 if(t.dataset.pkdAgainst!==undefined){S.kind='all';S.all=false;ctx.pickAgainst(+t.value);return}
 if(t.dataset.pkdNext!==undefined){S.kind='all';S.all=false;ctx.pickNext(t.value);return}}
function render(host,c){const fresh=!ctx||!c||ctx.list!==c.list;el=host;ctx=c;
 if(fresh){S.all=false;S.kind='all';S.arm=null}
 if(!host._pkd){host._pkd=true;host.addEventListener('click',onClick);host.addEventListener('change',onChange)}
 draw()}
window.BMPackDraft={render,_test:{changesHtml,todoHtml}};
})();
