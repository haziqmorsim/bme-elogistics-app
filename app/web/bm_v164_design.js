/* BoilerMech V164A — small presentation helpers for the "Atlas" design layer.
   Adds the module number used by the header numeral / page chip and a soft pointer spotlight
   on glass panels. Never touches data, filters, permissions or requests. */
(()=>{'use strict';
const NUM={journey:'01',quotation:'02',verification:'03',supplier:'04',insights:'05',table:'06',invoice:'07',land:'08',master:'09',manage:'10',assistant:'11',packing:'12',request:'13',workorder:'14'};
const view=()=>document.body.dataset.bmView||'journey';
function paint(){const n=NUM[view()]||'';
  const h=document.querySelector('.workspace-heading');if(h&&h.dataset.bmNum!==n)h.dataset.bmNum=n;
  const pg=document.querySelector('header.topbar .bm-x-page');if(pg&&pg.dataset.num!==n)pg.dataset.num=n}
const SPOT='aside#filterPanel.filters,section.featurepanel,.invoice-workbench,.land-dashboard,.analytics-hero,.ai-hero,.sw-hero,.iw-intro,.taxonomy-panel,.bm-insight-box,.workspace>section.main';
let raf=0,last=null;
document.addEventListener('pointermove',e=>{last=e;if(raf)return;raf=requestAnimationFrame(()=>{raf=0;const ev=last;if(!ev||!ev.target||!ev.target.closest)return;
  const el=ev.target.closest(SPOT);if(!el)return;const r=el.getBoundingClientRect();
  el.style.setProperty('--mx',Math.round(ev.clientX-r.left)+'px');el.style.setProperty('--my',Math.round(ev.clientY-r.top)+'px')})},{passive:true});
// Opening another module from the side rail starts at its top. (Browser scroll anchoring otherwise keeps
// the previous module's scroll offset and lands mid-page, e.g. below the Journey 3D hero.)
document.addEventListener('click',e=>{const tab=e.target.closest&&e.target.closest('#bmSideMenu .viewtab[data-view]');if(!tab)return;const before=view();
  requestAnimationFrame(()=>requestAnimationFrame(()=>{if(view()!==before)window.scrollTo({top:0,left:0,behavior:'instant'})}))},true);
function start(){paint();new MutationObserver(paint).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
  const top=document.querySelector('header.topbar');if(top)new MutationObserver(paint).observe(top,{childList:true,subtree:true});
  setTimeout(paint,800)}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
