(()=>{'use strict';
 function moveFilter(){
   const toggle=document.getElementById('sidebarToggle');
   const saved=document.querySelector('.bm-journey-saved-tools')||document.querySelector('.quick-actions');
   if(!toggle||!saved)return;
   saved.prepend(toggle);
   toggle.classList.add('bm-inline-filter-toggle');
   toggle.classList.remove('bm-left-filter-toggle');
   const old=document.getElementById('bmSearchFilterRow');if(old&&!old.children.length)old.remove();
   const label=document.getElementById('sidebarToggleLabel');
   if(label)label.textContent=document.querySelector('.workspace.sidebar-collapsed')?'Show filters':'Hide filters';
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',moveFilter);
 else moveFilter();
})();
