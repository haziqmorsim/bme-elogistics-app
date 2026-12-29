/* BoilerMech 1D41 — the currencies suppliers quote in, in one place (backend: price_requests.CURRENCIES).

   A price in another currency counts once it is known what it is worth in ringgit. For a dollar that is "1 USD = RM 4.45".
   For rupiah it would be "1 IDR = RM 0.00027", which nobody writes: there it is asked the way banks and forwarders say it,
   "RM 1 = 3,700 IDR". Kept is always what 1 of it is in RM.
     BMCur.LIST               [[code, name], …], ringgit first
     BMCur.options(now)       <option>s of a list
     BMCur.per(code)          true: asked as "RM 1 = … IDR"
     BMCur.ask(code)          the words of the box: "1 USD in RM" / "IDR for RM 1"
     BMCur.eg(code)           an example for the empty box
     BMCur.toFx(code, typed)  what was typed → what 1 of it is in RM (null: not a rate)
     BMCur.shown(code, fx)    what 1 of it is in RM → as it is typed
     BMCur.words(code, fx)    "1 USD = RM 4.45" / "RM 1 = 3,700 IDR"
     BMCur.codeIn(text)       the currency a piece of text names, '' for none: "Rp 40.000", "US$ 5", "S$" */
(function(g){
'use strict';
const LIST=[['MYR','Ringgit'],['USD','US dollar'],['SGD','Singapore dollar'],['IDR','Indonesian rupiah'],['CNY','Chinese yuan'],['EUR','Euro'],['THB','Thai baht'],['VND','Vietnamese dong'],['PHP','Philippine peso'],
 ['JPY','Japanese yen'],['KRW','Korean won'],['TWD','Taiwan dollar'],['HKD','Hong Kong dollar'],['INR','Indian rupee'],['BND','Brunei dollar'],['AUD','Australian dollar'],['GBP','British pound'],['AED','UAE dirham'],['PGK','Papua New Guinea kina'],
 ['KHR','Cambodian riel'],['LAK','Lao kip'],['MMK','Myanmar kyat']];
const MANY={IDR:'3,700',VND:'5,900',KRW:'330',JPY:'35',KHR:'950',LAK:'5,000',MMK:'490'},EG={USD:'4.45',SGD:'3.40',EUR:'5.00',CNY:'0.62',THB:'0.13',PHP:'0.076',TWD:'0.14',HKD:'0.57',INR:'0.052',BND:'3.40',AUD:'2.90',GBP:'5.80',AED:'1.21',PGK:'1.10'};
const per=c=>!!MANY[c];
const esc=s=>String(s).replace(/[&<>"]/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[x]));
function options(now){const have=LIST.some(x=>x[0]===now)||!now;return (have?LIST:[...LIST,[now,now]]).map(([c,n])=>`<option value="${esc(c)}"${c===(now||'MYR')?' selected':''}>${esc(c)}${c==='MYR'?'':' · '+esc(n)}</option>`).join('')}
const num=v=>{const x=parseFloat(String(v==null?'':v).replace(/[,\s]/g,'').replace(/^(?:RM|MYR)/i,''));return isFinite(x)&&x>0?x:null};
/* typed the other way round it is understood as well: 0.00027 for rupiah is no "RM 1 = 0.00027 IDR" */
function toFx(c,typed){const v=num(typed);if(v==null)return null;return per(c)&&v>=1?1/v:v}
const trim=(v,n)=>String(Number(v.toPrecision(n)));
function shown(c,fx){const v=num(fx);if(v==null)return '';return per(c)&&v<1?trim(1/v,7):trim(v,8)}
function words(c,fx){const v=num(fx);if(v==null)return '';return per(c)?`RM 1 = ${Number(trim(1/v,6)).toLocaleString('en-MY',{maximumFractionDigits:2})} ${c}`:`1 ${c} = RM ${trim(v,6)}`}
const ask=c=>per(c)?`${c} for RM 1`:`1 ${c} in RM`;
const eg=c=>'e.g. '+(MANY[c]||EG[c]||'4.45');
const RX=new RegExp('(?:^|[^A-Za-z])('+LIST.map(x=>x[0]).join('|')+'|RM|RP|US|RMB|NTD|NT\\$|HK\\$|US\\$|S\\$|A\\$|B\\$|€|£|₩|฿|₫|₹|₱|\\$)(?![A-Za-z])','i');
const SAME={RM:'MYR',RP:'IDR',US:'USD','US$':'USD',$:'USD','S$':'SGD','A$':'AUD','B$':'BND',RMB:'CNY',NTD:'TWD','NT$':'TWD','HK$':'HKD','€':'EUR','£':'GBP','₩':'KRW','฿':'THB','₫':'VND','₹':'INR','₱':'PHP'};
function codeIn(t){const m=RX.exec(String(t||''));if(!m)return '';const u=m[1].toUpperCase();return SAME[u]||u}
g.BMCur={LIST,CODES:LIST.map(x=>x[0]),options,per,ask,eg,toFx,shown,words,codeIn};
})(typeof window==='undefined'?globalThis:window);
