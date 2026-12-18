/* BoilerMech V164A — small presentation helpers for the "Atlas" design layer.
   Adds the module number used by the header numeral / page chip and a soft pointer spotlight
   on glass panels. Never touches data, filters, permissions or requests. */
(()=>{'use strict';
const view=()=>document.body.dataset.bmView||'journey';
function paint(){const n='';   // 1C54: no module numbers (the big numeral and the chip number were decoration only)
  const h=document.querySelector('.workspace-heading');if(h&&h.dataset.bmNum!==n)h.dataset.bmNum=n;
  const pg=document.querySelector('header.topbar .bm-x-page');if(pg&&pg.dataset.num!==n)pg.dataset.num=n}
// 1C87: no light follows the mouse over the panels any more (asked: it made the screen swim)
// Opening another module from the side rail starts at its top. (Browser scroll anchoring otherwise keeps
// the previous module's scroll offset and lands mid-page, e.g. below the Journey 3D hero.)
document.addEventListener('click',e=>{const tab=e.target.closest&&e.target.closest('#bmSideMenu .viewtab[data-view]');if(!tab)return;const before=view();
  requestAnimationFrame(()=>requestAnimationFrame(()=>{if(view()!==before)window.scrollTo({top:0,left:0,behavior:'instant'})}))},true);
function start(){paint();new MutationObserver(paint).observe(document.body,{attributes:true,attributeFilter:['data-bm-view']});
  const top=document.querySelector('header.topbar');if(top)new MutationObserver(paint).observe(top,{childList:true,subtree:true});
  setTimeout(paint,800)}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
