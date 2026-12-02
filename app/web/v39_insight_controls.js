(function(){
'use strict';
const root=document.getElementById('insightsView');
if(!root)return;

const dashboard=root.querySelector('.bm-insight-dashboard');
const dialog=document.createElement('dialog');
dialog.id='bmInsightExpanded';
dashboard.append(dialog);

const drill=document.getElementById('chartDrillOverlay');
const drillHome=drill.parentElement;
let active=null;

function restore(){
 if(!active)return;
 const {card,marker,expand}=active;
 active=null;
 if(drill.classList.contains('open'))document.getElementById('chartDrillClose').click();
 drillHome.append(drill);
 marker.replaceWith(card);
 dialog.close();
 document.body.classList.remove('bm-insight-expanded-open');
 expand.setAttribute('aria-expanded','false');
 expand.textContent='⛶ Expand';
 if(!root.classList.contains('hide'))expand.focus({preventScroll:true});
}

function open(card,heading,expand){
 const marker=document.createComment('Chart position');
 card.before(marker);
 active={card,marker,expand};
 dialog.setAttribute('aria-labelledby',heading.id);
 dialog.append(card,drill);
 dialog.showModal();
 document.body.classList.add('bm-insight-expanded-open');
 expand.setAttribute('aria-expanded','true');
 expand.textContent='↙ Restore';
 dialog.scrollTop=0;
 expand.focus({preventScroll:true});
}

for(const card of dashboard.querySelectorAll('.viz-card')){
 const heading=card.querySelector('h3');
 const chart=card.querySelector('.viz-chart,[id="bmMonthTotals"]');
 if(!heading||!chart)continue;
 if(!heading.id)heading.id=chart.id+'Title';
 card.classList.add('bm-v39-panel');
 const bar=document.createElement('div');
 bar.className='bm-v39-panel-controls';
 const expand=document.createElement('button');
 expand.type='button';
 expand.className='bm-v39-expand';
 expand.textContent='⛶ Expand';
 expand.setAttribute('aria-expanded','false');
 expand.setAttribute('aria-controls',dialog.id);
 expand.setAttribute('aria-haspopup','dialog');

 const collapse=document.createElement('button');
 collapse.type='button';
 collapse.className='bm-v39-collapse';
 collapse.textContent='−';
 collapse.setAttribute('aria-label','Show or hide chart');
 collapse.setAttribute('aria-controls',chart.id);
 collapse.setAttribute('aria-expanded','true');
 function setCollapsed(collapsed){
  card.classList.toggle('bm-v39-collapsed',collapsed);
  collapse.textContent=collapsed?'+':'−';
  collapse.setAttribute('aria-expanded',String(!collapsed));
 }
 expand.addEventListener('click',()=>{
  if(active){restore();return;}
  setCollapsed(false);
  open(card,heading,expand);
 });
 collapse.addEventListener('click',()=>setCollapsed(!card.classList.contains('bm-v39-collapsed')));
 bar.append(expand,collapse);
 card.prepend(bar);
}

dialog.addEventListener('cancel',event=>{event.preventDefault();restore();});
dialog.addEventListener('keydown',event=>{if(event.key==='Escape')event.stopPropagation();});
dialog.addEventListener('click',event=>{
 if(event.target!==dialog)return;
 const bounds=dialog.getBoundingClientRect();
 if(event.clientX<bounds.left||event.clientX>=bounds.right||event.clientY<bounds.top||event.clientY>=bounds.bottom)restore();
});
document.addEventListener('bm:fee-detail-opening',restore);
new MutationObserver(()=>{
 if(root.classList.contains('hide'))restore();
}).observe(root,{attributes:true,attributeFilter:['class']});
})();
