/* BoilerMech 1C70 / 1C71 — the Journey search reads routes and dates the way the Jobs, Request, Work order and Delivery lists
   do since 1C69 ("无论 journey 那些全部都做到这样子"). Journey, Data table and Insights share the search box; Manage fees too.
     "from subang to sibu", "subang to sibu", "pkg to kch", "to sibu"
                → fee records whose origin is Subang and destination Sibu (the short forms pkg, kch, jb … are known)
     "from January to December", "jan to mar 2026", "last month", "Q3", "2025", "01/03/2026 to 15/04/2026"
                → dated in that period — by the date chosen under Advanced filters › Date (Invoice date unless changed);
                  a record without that date is placed by its other date (delivery, service, arrival, quote)
   They combine with everything the search already found: "B/L fee to sibu", "40ft subang to sibu jan to jun 2026".
   Anything else ("PB1234", "INV-2026-001", "10T", a supplier) goes to the search exactly as before.
   1C71 · a whole sentence too: the words around what is looked for are left out, and a word no fee record has is left
   out and said so ("Left out: kindly") — the Filters on bar shows it with its own ×.
   The Filters on bar shows what was understood (Route · Dates · Search) — each × takes only that part out.
   Read only; built on BMSmartSearch (bm_smart_search.js). */
(function(){
'use strict';
const SS=()=>window.BMSmartSearch||null;
const recs=()=>{try{return typeof RECORDS!=='undefined'&&Array.isArray(RECORDS)?RECORDS:[]}catch(_){return []}};
const C={raw:null,n:-1,P:null,places:null,pn:-1};
const memo=new Map();
/* the same place test as the lists, kept per field and typed place (a few hundred places, thousands of records) */
function pm(field,typed){const k=field+'\u0001'+typed;let v=memo.get(k);
  if(v===undefined){if(memo.size>50000)memo.clear();v=!!SS().placeMatch(field,typed);memo.set(k,v)}return v}
const originOf=r=>{const x=r.excelSource||{};return [r.origin,r.sourceFrom,r.originCompany,x.origin,x.origin_company].filter(Boolean).join(' ')};
const destOf=r=>{const x=r.excelSource||{};return [r.dest,r.sourceTo,r.destinationCompany,x.destination,x.destination_company].filter(Boolean).join(' ')};
function places(){const R=recs();if(C.places&&C.pn===R.length)return C.places;const s=new Set();
  for(const r of R)for(const v of [r.origin,r.dest,r.sourceFrom,r.sourceTo])if(v)s.add(String(v));
  C.places=[...s];C.pn=R.length;return C.places}
const pad=n=>String(n).padStart(2,'0');
function today(){const d=new Date();return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`}
/** what was understood: the BMSmartSearch reading when it found a route or dates, or words around what is looked for
 *  (1C71: a whole sentence — "show me the haulage from subang to sibu last month please"); null when the text is plain
 *  words (the search stays exactly as it was). With `rest` (the page's own search) a word no record has is left out
 *  (P.ignored) — unless nothing else would be left */
function query(text,rest){const t=String(text||'').trim();if(!t||!SS())return null;const n=recs().length;
  if(C.raw===t&&C.n===n&&(!rest||C.rest===rest))return C.P;
  let P=null;try{P=SS().parse(t,{today:today(),status:false,places:places(),own:'fees'})}catch(_){P=null}
  // 1C71: a month that is part of a name ("MEI HUA TRANSPORT"): read as dates it finds nothing, as a word it does
  if(P&&P.period&&P.period.word&&rest){const R=recs(),has=(r,w)=>{try{return rest(r,w)}catch(_){return false}};
    if(!R.some(r=>fits(r,P,rest))&&R.some(r=>has(r,P.period.word))){try{P=SS().parse(t,{today:today(),status:false,places:places(),own:'fees',bareMonth:false})}catch(_){}}}
  const plain=P&&!P.route&&!P.period&&!(P.kinds||[]).length&&P.terms.join(' ').toLowerCase()===t.replace(/\s+/g,' ').toLowerCase();
  let left=false;
  if(P&&P.terms.length&&rest&&(!plain||P.terms.length>1)){const R=recs();const known=P.terms.filter(w=>R.some(r=>{try{return rest(r,w)}catch(_){return false}}));
    if(known.length<P.terms.length&&(known.length||P.route||P.period)){const ignored=P.terms.filter(w=>!known.includes(w));left=true;
      P={...P,terms:known,groups:(P.groups||[P.terms]).map(g=>g.filter(w=>known.includes(w))).filter(g=>g.length),ignored,parts:[...P.parts.filter(x=>x.kind!=='words'),...(known.length?[{kind:'words',label:known.join(' '),text:known.join(' ')}]:[])]}}}
  // 1D29: nothing found and a word no record has: read as the word it stands nearest to ("jakata" → Jakarta, PB950 → PB0950)
  if(P&&rest&&SS().mend&&(left||!recs().some(r=>fits(r,P,rest)))){const Q0=left?SS().parse(t,{today:today(),status:false,places:places(),own:'fees'}):P;
    const M=SS().mend(Q0,recs().map(r=>({origin:originOf(r),destination:destOf(r),text:[r.shipment,r.projectNo,r.invoiceRef,r.supplier,r.supplierFull,r.description,r.service,r.container]})));
    if(M&&recs().some(r=>fits(r,M,rest))){P=M;left=true}}
  if(plain&&!left)P=null;   // plain words, every one found somewhere: the search as before
  C.raw=t;C.n=n;if(rest)C.rest=rest;C.P=P;return P}
const iso=v=>{const s=String(v||'').trim();let m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s);if(m)return m[0];
  m=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s);return m?`${m[3]}-${pad(m[2])}-${pad(m[1])}`:''};
const KINDS=['invoiceDate','deliveryDate','serviceDate','arrivalDate','quoteDate'];
function dateOf(r){let k='invoiceDate';try{k=document.getElementById('dateKind')?.value||k}catch(_){}
  for(const f of [k,...KINDS.filter(x=>x!==k)]){const d=iso(r[f]);if(d)return d}return ''}
/** one fee record against the search text; rest(r, words) is the page's own search for whatever is left */
function test(r,text,rest){const P=query(text,rest);if(!P)return rest?rest(r,text):true;return fits(r,P,rest)}
function fits(r,P,rest){
  // 1C89: "a, b to c, d" — a comma is the next thing looked for; two routes (or two dates) typed are either one
  const routes=P.routes&&P.routes.length>1?P.routes:P.route?[P.route]:[];
  if(routes.length&&!routes.some(x=>(!x.from||pm(originOf(r),x.from))&&(!x.to||pm(destOf(r),x.to))))return false;
  const periods=P.periods&&P.periods.length>1?P.periods:P.period?[P.period]:[];
  if(periods.length){const d=dateOf(r);if(!d||!periods.some(p=>d>=p.from&&d<=p.to))return false}
  if(!rest)return true;
  // the words of each comma part are looked for apart ("sample co, 10T" is two things, not one phrase)
  const groups=P.groups&&P.groups.length?P.groups:P.terms.length?[P.terms]:[];
  return groups.every(g=>rest(r,g.join(' ')))}
/** the words to mark in the cards: only the words left once the route and the dates were read */
function words(text){const P=query(text);return P?P.terms.join(' '):String(text||'')}
/** the search text without one understood part (the × on its chip) */
function without(text,part){const S=SS();if(!S||!part)return text;
  if(part.kind==='ignored')part={kind:'words',text:part.text};
  if(part.kind!=='words')return S.without(text,part);
  let t=' '+String(text||'')+' ';for(const w of String(part.text||'').split(/\s+/).filter(Boolean)){
    const i=t.toLowerCase().indexOf(' '+w.toLowerCase()+' ');if(i>=0)t=t.slice(0,i)+' '+t.slice(i+w.length+2)}
  return t.replace(/\s+/g,' ').trim()}
window.BMJourneySearch={query,test,words,without,dateOf,originOf,destOf};
})();
