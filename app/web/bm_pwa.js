/* 1C32 · Install BoilerMech on a phone as an app (home-screen icon, opens full screen).
   Registers the service worker, shows a small "Install app" card on phones, and opens a page from an app
   shortcut (long-press the icon: Ask Ollie, AI Verification, Quotation, Journey → index.html#open=view:<name>). */
(function(){
  'use strict';
  if('serviceWorker' in navigator && (location.protocol==='https:'||/^(localhost|127\.0\.0\.1)$/.test(location.hostname))){
    // 1C87: ask for a newer app copy every time a page opens, when it comes back to the front and every 30 minutes —
    // the browser on its own could keep an old copy (and the old screens) for a day after an update
    addEventListener('load',function(){navigator.serviceWorker.register('/sw.js').then(function(reg){
      var last=0,check=function(){if(Date.now()-last<60000)return;last=Date.now();reg.update().catch(function(){})};
      check();setInterval(check,30*60000);
      document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')check()});
    }).catch(function(){})});
  }
  var KEY='bm_install_hint_off_v1';
  var standalone=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
  var phone=matchMedia('(max-width: 760px)').matches||/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  var ios=/iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
  var deferred=null;
  function hidden(){try{var t=+localStorage.getItem(KEY)||0;return Date.now()-t<14*864e5}catch(e){return false}}
  function card(text,action){
    if(standalone||!phone||hidden()||document.getElementById('bmInstallCard'))return;
    var c=document.createElement('div');c.id='bmInstallCard';c.setAttribute('role','dialog');c.setAttribute('aria-label','Install BoilerMech');
    c.innerHTML='<img src="/app-icon-192.png" alt=""><div class="bmi-t"><b>Install BoilerMech</b><span></span></div>'
      +(action?'<button type="button" class="bmi-go">Install</button>':'')+'<button type="button" class="bmi-x" aria-label="Not now">×</button>';
    c.querySelector('span').textContent=text;
    var css=document.createElement('style');css.textContent='#bmInstallCard{position:fixed;left:10px;right:10px;bottom:calc(74px + env(safe-area-inset-bottom,0px));z-index:2000;display:flex;align-items:center;gap:10px;padding:10px 10px 10px 12px;border-radius:16px;background:#fff;color:#173a50;box-shadow:0 10px 30px rgba(10,40,60,.22);font:14px/1.35 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}'
      +'#bmInstallCard img{width:42px;height:42px;border-radius:10px;flex:none}#bmInstallCard .bmi-t{flex:1;min-width:0;display:flex;flex-direction:column}#bmInstallCard b{font-size:15px}#bmInstallCard span{color:#4b6a80;font-size:13px}'
      +'#bmInstallCard .bmi-go{border:0;border-radius:10px;background:#0f7d83;color:#fff;font:inherit;font-weight:700;padding:10px 14px;min-height:42px}'
      +'#bmInstallCard .bmi-x{border:0;background:none;color:#58738a;font-size:24px;line-height:1;width:40px;height:42px}'
      +'html[data-theme="dark"] #bmInstallCard{background:#12222f;color:#e6eef4}html[data-theme="dark"] #bmInstallCard span{color:#9fb5c6}'
      +'body.bm-login #bmInstallCard,body:not(.bm-left-nav-ready) #bmInstallCard{bottom:calc(14px + env(safe-area-inset-bottom,0px))}';
    document.head.appendChild(css);document.body.appendChild(c);
    c.querySelector('.bmi-x').onclick=function(){try{localStorage.setItem(KEY,String(Date.now()))}catch(e){}c.remove()};
    if(action)c.querySelector('.bmi-go').onclick=action;
  }
  addEventListener('beforeinstallprompt',function(e){
    e.preventDefault();deferred=e;
    var show=function(){card('Add it to your home screen: one tap to open, full screen.',function(){
      var c=document.getElementById('bmInstallCard');if(c)c.remove();
      deferred.prompt();deferred.userChoice.finally(function(){deferred=null});
    })};
    if(document.body)show();else addEventListener('DOMContentLoaded',show);
  });
  addEventListener('appinstalled',function(){var c=document.getElementById('bmInstallCard');if(c)c.remove()});
  if(ios&&!standalone){
    var tip=function(){card('In Safari tap Share ( ↑ ), then "Add to Home Screen".',null)};
    if(document.readyState==='loading')addEventListener('DOMContentLoaded',function(){setTimeout(tip,1500)});else setTimeout(tip,1500);
  }
  // app shortcut: index.html#open=view:<name>
  var m=/^#open=view:([a-z]+)$/.exec(location.hash||'');
  if(m&&/\/(index\.html)?$/.test(location.pathname)){
    try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}
    var tries=0,go=function(){
      // 1C49: "Ask Ollie" opens the assistant chat (the Ask AI page is gone)
      if(m[1]==='chat'||m[1]==='assistant'){if(window.BMBuddy&&document.body.classList.contains('bmb-on')){window.BMBuddy.open();return}if(++tries<60)setTimeout(go,250);return}
      var t=document.querySelector('.viewtab[data-view="'+m[1]+'"]:not(.bm-access-denied):not([disabled])');
      if(t&&document.body.classList.contains('bm-left-nav-ready')){t.click();return}
      if(++tries<60)setTimeout(go,250);
    };
    if(document.readyState==='loading')addEventListener('DOMContentLoaded',go);else go();
  }
})();
