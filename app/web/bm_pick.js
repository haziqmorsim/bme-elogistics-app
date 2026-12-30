/* BoilerMech 1D14 — suggestions under a field, from a few letters.

   "trai" brings up Trailer and 40ft trailer, "cn" brings up China and the Chinese ports used before. What the user typed
   himself comes back first the next time. The list opens under its own field, inside the page (it scrolls with it);
   arrow keys, Enter, Esc and a click work.

     BMPick.attach(input, {items: text => [{v, sub, tag, k}], pick(v, item), min})   k = what it is matched by (default v)
     BMPick.rank(text, items)   → the ones that fit, the best first (every typed word must fit)
     BMPick.score(text, label)  → 0 … 100
     BMPick.complete(text)      → "trai" → "Trailer", "40ft trai" → "40ft trailer" (only the usual words for what is shipped)
     BMPick.mine(list) / BMPick.keep(list, value)   what was typed on this computer, the newest first
   Pure functions run in Node too (tests/javascript/test_v1d14_pick.js). */
(function(root){
'use strict';
const S=()=>root.BMSmartSearch||null;
const low=s=>{const n=S();s=String(s==null?'':s);return (n?n.normSizes(s):s).toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9.]+/g,' ').trim()};
const words=s=>low(s).split(' ').filter(Boolean);
/* the usual words for what is shipped: completed from three letters when only one fits */
const USUAL=['trailer','lorry','container','forklift','crane','barge','flatbed','curtain','tipper','vessel','reefer','loader','excavator','generator','pallet','hiab','extendable','landing','breakbulk','courier'];
const SAME=[['lorry','lorries','truck','trucks','lori'],['container','containers','cntr','ctnr'],['crane','cranes','kren'],['trailer','trailers','treler'],['low','lowbed','lowloader'],['barge','barges','tongkang']];
const alike=w=>{const g=SAME.find(x=>x.includes(w));return g||[w]};
/* one letter wrong, missing, extra or swapped */
function near(a,b){if(a===b)return true;const n=a.length,m=b.length;if(Math.abs(n-m)>1)return false;let i=0;while(i<n&&i<m&&a[i]===b[i])i++;
  return a.slice(i+1)===b.slice(i+1)||a.slice(i)===b.slice(i+1)||a.slice(i+1)===b.slice(i)||(a[i]===b[i+1]&&a[i+1]===b[i]&&a.slice(i+2)===b.slice(i+2))}
function wordScore(w,ws,flat){let s=0;
  for(const x of ws){if(x===w)return 100;
    if(x.startsWith(w))s=Math.max(s,/^\d/.test(w)?80:88);
    else if(alike(w).some(y=>x===y||(w.length>=4&&x.startsWith(y))))s=Math.max(s,84);
    else if(w.length>=3&&x.includes(w))s=Math.max(s,62);
    else if(w.length>=4&&!/\d/.test(w)&&(near(w,x)||(x.length>w.length&&(near(w,x.slice(0,w.length))||near(w,x.slice(0,w.length+1))))))s=Math.max(s,46)}
  if(!s&&w.length>=5&&flat.includes(w))s=55;return s}
function score(text,label){const q=words(text);if(!q.length)return 1;const ws=words(label);if(!ws.length)return 0;const flat=ws.join('');let sum=0;
  for(const w of q){const s=wordScore(w,ws,flat);if(!s)return 0;sum+=s}
  return Math.max(1,Math.min(100,sum/q.length+(ws.join(' ').startsWith(q.join(' '))?6:0)-Math.min(8,(ws.length-q.length)*1.5)))}
function rank(text,items,n){const seen=new Set(),out=[];const has=words(text).length>0;
  (items||[]).forEach((it,i)=>{const v=String(it&&it.v||'').trim();if(!v)return;const s=has?Math.max(score(text,v),it.k?Math.max(...[].concat(it.k).map(k=>score(text,k)))-4:0,it.fit||0):1;if(!(s>0))return;out.push({it,s:s+(Number(it.w)||0),i})});
  out.sort((a,b)=>b.s-a.s||a.i-b.i);
  return out.filter(x=>{const k=low(x.it.v);if(!k||seen.has(k))return false;seen.add(k);return true}).slice(0,n||8).map(x=>x.it)}
function complete(text){const raw=String(text||'').replace(/\s+/g,' ').trim();if(!raw)return '';const t=raw.split(' ');
  const out=t.map((w,i)=>{const l=w.toLowerCase();if(l.length<3||/[^a-z]/.test(l)||USUAL.includes(l)||SAME.some(g=>g.includes(l)))return w;
    const hit=USUAL.filter(u=>u.startsWith(l));if(hit.length!==1)return w;
    if(l.length<4&&/^[A-Z]{3}$/.test(w))return w;   // DHL, TNB … capitals are a name
    return i===0?hit[0][0].toUpperCase()+hit[0].slice(1):hit[0]});
  return out.join(' ')}
/* what was typed on this computer */
const KEY=l=>'bm.pick.'+l;
function mine(list){try{const v=JSON.parse(localStorage.getItem(KEY(list))||'[]');return Array.isArray(v)?v.filter(x=>typeof x==='string'&&x):[]}catch(_){return []}}
function keep(list,value){const v=String(value||'').replace(/\s+/g,' ').trim();if(v.length<2||v.length>100)return;try{localStorage.setItem(KEY(list),JSON.stringify([v,...mine(list).filter(x=>low(x)!==low(v))].slice(0,40)))}catch(_){}}

/* ── the list under the field ── */
let cur=null;
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function css(){if(document.getElementById('bmPickCss'))return;const st=document.createElement('style');st.id='bmPickCss';
  const p='html:not(#bp1):not(#bp2):not(#bp3):not(#bp4):not(#bp5):not(#bp6) body ul.bmpk';
  st.textContent=p+'{position:absolute!important;z-index:60;margin:4px 0 0!important;padding:4px!important;list-style:none!important;max-height:296px;overflow:auto;background:var(--c-plate,#fff)!important;color:var(--c-ink,#0f1a33);border:1px solid var(--c-line2,#cdd3de)!important;border-radius:10px;box-shadow:var(--c-sh2,0 8px 24px rgba(15,26,51,.18));font-family:var(--c-sans,inherit);font-size:14px;line-height:1.35;text-align:left}'
   +p+' li{display:flex!important;flex-wrap:wrap;align-items:baseline;gap:1px 10px;margin:0!important;padding:8px 10px!important;border-radius:7px;cursor:pointer;color:var(--c-ink,#0f1a33)}'
   +p+' li[aria-selected="true"],'+p+' li:hover{background:var(--c-cobaltSoft,#e8eefb)!important}'
   +p+' b{font-weight:650;min-width:0;overflow-wrap:anywhere}'+p+' mark{background:none;color:var(--c-cobalt,#1d4fb8);font-weight:750}'
   +p+' small{color:var(--c-ink3,#5a6478);font-size:12px;font-weight:500;min-width:0;overflow-wrap:anywhere}'+p+' small.t{margin-left:auto}'+p+'.two li small.s{flex:1 0 100%}';
  document.head.append(st)}
function lit(v,text){const q=words(text).filter(w=>w.length>1).sort((a,b)=>b.length-a.length)[0];const i=q?v.toLowerCase().indexOf(q):-1;return i<0?esc(v):esc(v.slice(0,i))+'<mark>'+esc(v.slice(i,i+q.length))+'</mark>'+esc(v.slice(i+q.length))}
function close(){if(!cur)return;const c=cur;cur=null;c.ul.remove();c.input.setAttribute('aria-expanded','false');c.input.removeAttribute('aria-activedescendant')}
function mark(){if(!cur)return;[...cur.ul.children].forEach((li,i)=>li.setAttribute('aria-selected',String(i===cur.at)));const li=cur.ul.children[cur.at];
  if(li){cur.input.setAttribute('aria-activedescendant',li.id);const a=li.offsetTop,b=a+li.offsetHeight;if(a<cur.ul.scrollTop)cur.ul.scrollTop=a-4;else if(b>cur.ul.scrollTop+cur.ul.clientHeight)cur.ul.scrollTop=b-cur.ul.clientHeight+4}else cur.input.removeAttribute('aria-activedescendant')}
function open(input,o){if(!input.isConnected||input.disabled||input.readOnly)return close();const text=input.value.trim();
  let list=[];if(text.length>=(o.min||0)){try{list=o.items(text)||[]}catch(e){console.warn('suggestions',e)}}
  // the only suggestion is what stands there already
  if(!list.length||(list.length===1&&low(list[0].v)===low(text)))return close();
  if(cur&&cur.input!==input)close();css();const host=input.offsetParent||document.body;
  if(!cur){const ul=document.createElement('ul');ul.className='bmpk';ul.id='bmPickList';ul.setAttribute('role','listbox');ul.addEventListener('mousedown',e=>e.preventDefault());
    ul.addEventListener('click',e=>{const li=e.target.closest('li');if(li&&cur)take(Number(li.dataset.i))});host.append(ul);cur={input,o,ul,list,at:-1};input.setAttribute('aria-expanded','true')}
  cur.list=list;cur.at=text&&!(typeof o.free==='function'?o.free(text):o.free)?0:-1;cur.ul.classList.toggle('two',!!o.two);if(text&&list.some(x=>low(x.v)===low(text)))cur.at=list.findIndex(x=>low(x.v)===low(text));
  cur.ul.innerHTML=list.map((x,i)=>`<li role="option" id="bmPick${i}" data-i="${i}" aria-selected="false"><b>${lit(String(x.v),text)}</b>${o.two&&x.tag?`<small class="t">${esc(x.tag)}</small>`:''}${x.sub?`<small class="s">${esc(x.sub)}</small>`:''}${!o.two&&x.tag?`<small class="t">${esc(x.tag)}</small>`:''}</li>`).join('');
  let x=0,y=0,n=input;while(n&&n!==host){x+=n.offsetLeft-(n.offsetParent!==host&&n.offsetParent?n.offsetParent.scrollLeft:0);y+=n.offsetTop;n=n.offsetParent}
  const w=Math.max(input.offsetWidth,Math.min(300,host.clientWidth-x-8));cur.ul.style.left=x+'px';cur.ul.style.top=(y+input.offsetHeight)+'px';cur.ul.style.width=w+'px';
  // no room under the field inside what can be seen: it opens over it
  let box=input.parentElement;while(box&&box!==document.body&&!/(auto|scroll)/.test(getComputedStyle(box).overflowY))box=box.parentElement;
  const v=box&&box!==document.body?box.getBoundingClientRect():{top:0,bottom:innerHeight},f=input.getBoundingClientRect(),h=cur.ul.offsetHeight,lo=Math.min(v.bottom,innerHeight)-f.bottom,up=f.top-Math.max(v.top,0);
  if(lo<h+8&&up>lo){cur.ul.style.maxHeight=Math.max(120,Math.min(296,up-10))+'px';cur.ul.style.top=(y-cur.ul.offsetHeight-8)+'px'}else cur.ul.style.maxHeight=lo>150&&lo<h+8?(lo-10)+'px':'';
  mark()}
function take(i){if(!cur)return;const {input,o,list}=cur,x=list[i];if(!x)return;close();input.value=x.v;input._bmpkTaken=x.v;
  if(o.pick)o.pick(x.v,x);else{input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}))}}
function attach(input,o){if(!input||input._bmpk)return;input._bmpk=o;input.setAttribute('autocomplete','off');input.removeAttribute('list');
  input.setAttribute('role','combobox');input.setAttribute('aria-autocomplete','list');input.setAttribute('aria-expanded','false');input.setAttribute('aria-controls','bmPickList');
  // (_quiet: the page itself put the cursor here: nothing opens until the field is clicked or typed in)
  const show=()=>{if(document.activeElement===input&&!input._quiet)open(input,o)};
  input.addEventListener('focus',()=>setTimeout(show,0));input.addEventListener('click',()=>{input._quiet=false;if(!cur)show()});
  input.addEventListener('input',e=>{if(e.isTrusted){input._quiet=false;open(input,o)}});
  input.addEventListener('keydown',e=>{if(!cur||cur.input!==input){if(e.key==='ArrowDown'){e.preventDefault();input._quiet=false;open(input,o)}return}
    const n=cur.list.length;if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();cur.at=(cur.at+(e.key==='ArrowDown'?1:-1)+n)%n;mark()}
    else if(e.key==='Enter'&&cur.at>=0){e.preventDefault();e.stopImmediatePropagation();take(cur.at)}
    else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close()}else if(e.key==='Tab')close()});
  input.addEventListener('blur',()=>{input._quiet=false;setTimeout(()=>{if(cur&&cur.input===input&&document.activeElement!==input)close()},120)})}
/** the list is drawn again when what it is made of has arrived (the quotes of the route, a moment later) */
function refresh(){if(cur&&cur.input.isConnected)open(cur.input,cur.o);else close()}
/** the list of this field, when it has one, opened (what it is made of came after the field was clicked) */
function show(input){if(input&&input._bmpk&&!input._quiet&&document.activeElement===input)open(input,input._bmpk)}
const api={show,score,rank,complete,mine,keep,attach,close,refresh,words};
if(typeof module==='object'&&module.exports)module.exports=api;else root.BMPick=api;
})(typeof self!=='undefined'?self:globalThis);
