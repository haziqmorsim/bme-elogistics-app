/* BoilerMech V1C — next to every place that takes pictures or scanned PDFs (Invoice Intelligence, Supplier Quotes,
   AI Verification scan, Quotation import) a small line appears ONLY when this PC cannot read pictures (nothing is shown when OCR works): the server
   runs an OCR self-test at start (Tesseract or Windows' own OCR). Presentation only. */
(()=>{'use strict';
const SEL='#invoiceView .iw-drop,.sw-drop,label.vx-drop,label.qa-drop';
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let st=null,busy=null,tries=0;
// 1C42: a working engine is remembered for this browser session (one call instead of one per page load — each call
// is a billed request on the cloud host); a broken one is asked again
const KEY='bm_ocr_status_v1';
function remembered(){try{const d=JSON.parse(sessionStorage.getItem(KEY)||'null');return d&&d.engine&&d.engine!=='none'&&d.selftest&&d.selftest.ok?d:null}catch(e){return null}}
function load(){if(st)return Promise.resolve(st);const keep=remembered();if(keep){st=keep;return Promise.resolve(st)}if(busy)return busy;
  busy=fetch('/api/ocr/status',{credentials:'same-origin'}).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{busy=null;if(d){st=d;try{if(d.selftest&&d.selftest.ok)sessionStorage.setItem(KEY,JSON.stringify(d))}catch(e){}}return d});return busy}
function html(d){const t=(d&&d.selftest)||{};const ok=!!(d&&d.engine!=='none'&&t.ok);const name=d?({tesseract:'Tesseract',windows:'Windows OCR',none:'none'}[d.engine]||d.engine):'';
  if(!d||ok)return['ok',''];
  return['bad',`<i></i><b>Pictures &amp; scans cannot be read yet</b><span>${esc(d.message||'')}</span>`]}
function paint(){const zones=[...document.querySelectorAll(SEL)].filter(z=>!z.dataset.ocrChip);if(!zones.length)return;
  for(const z of zones){z.dataset.ocrChip='1';const c=document.createElement('div');c.className='bm-ocr-chip ok';c.hidden=true;c.style.display='none';c.setAttribute('role','status');z.insertAdjacentElement('afterend',c)}
  load().then(d=>{const [k,h]=html(d);document.querySelectorAll('.bm-ocr-chip').forEach(c=>{c.className='bm-ocr-chip '+k;c.innerHTML=h;c.hidden=!h;c.style.display=h?'':'none'});
    if(!d&&++tries<4)setTimeout(()=>{st=null;paintAll()},4000)})}
function paintAll(){document.querySelectorAll('.bm-ocr-chip').forEach(c=>c.remove());document.querySelectorAll('[data-ocr-chip]').forEach(z=>delete z.dataset.ocrChip);paint()}
let t=0;new MutationObserver(()=>{clearTimeout(t);t=setTimeout(paint,350)}).observe(document.documentElement,{childList:true,subtree:true});
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',paint);else paint();
window.BMOcrStatus={refresh:()=>{st=null;try{sessionStorage.removeItem(KEY)}catch(e){}paintAll()}};
})();
