/* User-selectable appearance. No cost or record data is modified. */
(()=>{
  'use strict';
  const key='boilermech_appearance_v1';
  const root=document.documentElement;
  const button=document.getElementById('bmThemeToggle');
  function apply(mode){
    const dark=mode==='dark';
    root.dataset.theme=dark?'dark':'light';
    root.style.colorScheme=dark?'dark':'light';
    if(button){
      button.setAttribute('aria-label', dark?'Switch to light mode':'Switch to dark mode');
      button.setAttribute('aria-pressed',String(dark));
      const icon=button.querySelector('.theme-toggle-icon');
      const label=button.querySelector('.theme-toggle-label');
      if(icon)icon.textContent=dark?'☀':'☾';
      if(label)label.textContent=dark?'Light mode':'Dark mode';
      button.title=dark?'Switch to light mode':'Switch to dark mode';
    }
  }
  let mode='light';
  try{mode=localStorage.getItem(key)==='dark'?'dark':'light';}catch(e){}
  apply(mode);
  button?.addEventListener('click',()=>{
    const next=root.dataset.theme==='dark'?'light':'dark';
    apply(next);
    try{localStorage.setItem(key,next);}catch(e){}
  });
})();
