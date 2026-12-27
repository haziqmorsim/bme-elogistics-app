/* Isolated Journey expanded overview and source-accurate fee units. */
(()=>{
  'use strict';
  const shell=document.getElementById('timelineShell');
  const caption=shell?.querySelector('.timeline-caption');
  if(!shell||!caption)return;
  const btn=document.createElement('button');
  btn.id='bmJourneyExpand';btn.type='button';btn.setAttribute('aria-expanded','false');
  const setExpanded=(expanded)=>{
    shell.classList.toggle('bm-overview',expanded);
    document.body.classList.toggle('bm-overview-open',expanded);
    btn.setAttribute('aria-expanded',String(expanded));
    const stageCount=typeof S!=='undefined'&&S.stages instanceof Set?S.stages.size:(typeof STAGE_NAMES==='object'?Object.keys(STAGE_NAMES).length:8);
    btn.textContent=expanded?'⤢  Exit overview':'⛶  View all stages';
    btn.title=expanded?'Return to normal Journey':'View all selected stages together';
    if(expanded){shell.querySelector('.timeline-scroll')?.scrollTo({left:0,top:0});}
  };
  setExpanded(false);
  caption.appendChild(btn);
  btn.addEventListener('click',()=>setExpanded(!shell.classList.contains('bm-overview')));
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&shell.classList.contains('bm-overview'))setExpanded(false);
  });
  // Close the overview when navigating to another tab; no impact on the regular Journey filter state.
  document.querySelector('.viewtabs')?.addEventListener('click',e=>{
    const tab=e.target.closest('[data-view]');
    if(tab&&tab.dataset.view!=='journey'&&shell.classList.contains('bm-overview'))setExpanded(false);
  });
  // Full-screen executive summary: do not compress the normal fee cards to 1/8 width.
  const lanes=document.getElementById('lanes');
  const stageName=lane=>lane.querySelector('.lane-head h3')?.textContent?.trim()||'Stage';
  const stat=(label,value,missing=false)=>`<div class="bm-stage-stat"><span class="bm-stage-label">${label}</span><div class="bm-stage-value${missing?' bm-missing':''}">${value}</div></div>`;
  const cashValue=(lane,key)=>{
    const el=Array.from(lane.querySelectorAll('.lane-money-line')).find(e=>e.querySelector('span')?.textContent?.trim().toLowerCase()===key);
    return el?.querySelector('strong')?.textContent?.trim()||'—';
  };
  function populateSummaries(){
    if(!lanes)return;
    Array.from(lanes.querySelectorAll(':scope > .lane')).forEach((lane,index)=>{
      let wrap=lane.querySelector(':scope > .bm-stage-compact');
      if(!wrap){wrap=document.createElement('div');wrap.className='bm-stage-compact';lane.appendChild(wrap)}
      const actual=cashValue(lane,'actual cost');
      let quote=cashValue(lane,'quotation scenario');
      // V136C: prefer the stage header's quoted summary ("Multiple alternatives" / RM …) over a UI prompt.
      const head=[...lane.querySelectorAll('.lane-head-cost span')].find(x=>/quoted/i.test(x.textContent||''))?.querySelector('b')?.textContent?.trim();
      if(head&&(quote==='—'||/choose/i.test(quote)))quote=/multiple/i.test(head)?'Several quotes — open the stage to compare':head;
      const count=lane.querySelector('.lane-count')?.textContent?.trim()||'';
      wrap.replaceChildren();
      const makeStat=(title,value)=>{
        const section=document.createElement('div');section.className='bm-stage-stat';
        const label=document.createElement('span');label.className='bm-stage-label';label.textContent=title;
        const amt=document.createElement('div');amt.className='bm-stage-value'+(value==='—'?' bm-missing':'');amt.textContent=value;
        section.append(label,amt);wrap.appendChild(section);
      };
      makeStat('Actual · NET RM',actual);
      if(quote!=='—')makeStat('Quoted',quote);   // 1D21: only when there is a quotation in the filter
      const note=document.createElement('div');note.className='bm-stage-note';note.textContent=count?`${count} · Select to inspect fee lines`:'Select to inspect fee lines';wrap.appendChild(note);
      const open=document.createElement('button');open.type='button';open.className='bm-stage-open';open.textContent='Explore stage ↗';
      open.setAttribute('aria-label','Explore '+stageName(lane)+' fee records');
      open.addEventListener('click',()=>{
        setExpanded(false);
        requestAnimationFrame(()=>{
          const scroller=shell.querySelector('.timeline-scroll');
          if(scroller)scroller.scrollTo({left:lane.offsetLeft-(lanes.offsetLeft||0),behavior:'smooth'});
          lane.querySelector('.lane-head')?.setAttribute('tabindex','-1');
          lane.querySelector('.lane-head')?.focus({preventScroll:true});
        });
      });
      wrap.appendChild(open);
    });
  }
  populateSummaries();
  if(lanes)new MutationObserver(()=>{populateSummaries();if(!shell.classList.contains('bm-overview'))setExpanded(false)}).observe(lanes,{childList:true});
  // Record quantity is a charge-line property, not the shipment container count.
  if(typeof detail==='function'){
    const priorDetail=detail;
    detail=function(id){
      const result=priorDetail(id);
      const r=typeof byId!=='undefined' ? byId.get(Number(id)):null;
      const content=document.getElementById('drawerContent');
      if(!r||!content)return result;
      const safe=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
      const raw=r.quantity;
      const qty=raw===null||raw===undefined||raw===''?null:Number(raw);
      const valid=qty!==null&&Number.isFinite(qty)&&qty>0;
      const uom=String(r.uom||'').trim();
      const amount=typeof r.netRM==='number'&&Number.isFinite(r.netRM)?r.netRM:null;
      const rm=n=>'RM '+n.toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
      const unit=(valid&&uom)? `${qty.toLocaleString('en-MY',{maximumFractionDigits:4})} ${uom}` : 'Not verified';
      const unitCost=valid&&uom&&amount!==null?rm(amount/qty):'Not verified';
      const node=document.createElement('div');node.className='bm-detail-charge';
      node.innerHTML=`<div class="bm-charge-heading">Charge quantity / unit of measure</div><div><div class="detail-label">Billed quantity</div><div class="bm-charge-number">${safe(unit)}</div></div><div><div class="detail-label">NET price per billed unit</div><div class="bm-charge-number">${safe(unitCost)}</div></div><div class="bm-charge-help">Original fee line UOM is preserved. For SET / TRIP fees, this is per SET / TRIP, not automatically per container. Container / equipment context is shown separately below.</div>`;
      const original=content.querySelector('.detail-section');
      if(original)original.after(node);else content.prepend(node);
      return result;
    };
  }
})();
