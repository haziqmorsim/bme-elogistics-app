/* BoilerMech 1C69 — smart search for the lists (Jobs, Requests, Quote records, Work orders · 1C70: Journey).

   Type the way you would say it:
     "from subang to sibu"          → jobs whose Origin is Subang and Destination is Sibu
     "subang to sibu", "subang → sibu", "subang ke sibu"
     "to sibu" / "from port klang"  → only the destination / only the origin
     "from January to December"     → dated Jan … Dec (this year when no year is typed; a month that has not come yet is last year's)
     "jan 2026", "Mar–May 2025", "2026", "Q3", "last month", "this year", "last 3 months", "since June"
     "01/03/2026 to 15/04/2026"     → a day range (day first, as in Malaysia)
     "approved", "preparing", "manager review", "waiting for invoice", "not reviewed", "ending"
   Everything else is a word to find (project, customer, supplier, job number J-12, equipment …): every word must be found.
   They combine: "40HC subang to sibu from jan to jun 2026 approved".
   1C71 · a whole sentence works too: "can you show me the approved jobs from subang to sibu last month please" — the words
   around what is looked for are left out (show me, the, please, can you …, in Malay saya nak, tunjuk, semua …), a word
   no record has is left out and said so ("Left out: kindly"), the same thing written another way meets (20' = 20ft =
   20 foot = 20 footer, 10 ton = 10T, 40 HQ = 40HC, trucks = truck, deliveries = delivery), and a little Chinese is read
   ("从 subang 到 sibu", "上个月", "3月", "工单"). The name of the list itself is a filler word there ("jobs" on Jobs,
   "work orders" on Work Orders …); the Search box (Ctrl K) takes it as which list to look in.

   BMSmartSearch.parse(text, {today:'YYYY-MM-DD', own, places}) → {route, period, status, kinds, terms, parts}
     own   the list it is for — 'quotation' (default), 'workorder', 'request', 'quote', 'fees' or 'all'
           (Search: every list's name is read as which list)
   BMSmartSearch.relax(P, records) → P without the words no record has (P.ignored), or null when every word is found
   BMSmartSearch.test(record, query, {bothWays}) → true / false
     record = {origin, destination, date:'YYYY-MM-DD', status, text:[strings]}
   BMSmartSearch.placeMatch(fieldText, typed) → true when every typed word starts a word of the field (aliases known)
   Pure functions; also runs in Node (tests/javascript/test_v1c69_search.js). */
(function(root){
'use strict';
const MONTH_RX='jan(?:uary|uari)?|feb(?:ruary|ruari)?|mar(?:ch)?|mac|apr(?:il)?|may|mei|jun(?:e)?|jul(?:y|ai)?|aug(?:ust)?|ogos|sept?(?:ember)?|oct(?:ober)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?|dis(?:ember)?';
const MONTH_NO=t=>{t=String(t).toLowerCase();const k=t.slice(0,3);
  return {jan:1,feb:2,mar:3,mac:3,apr:4,may:5,mei:5,jun:6,jul:7,aug:8,ogo:8,sep:9,oct:10,okt:10,nov:11,dec:12,dis:12}[k]||null};
const MN=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const pad=n=>String(n).padStart(2,'0');
const lastDay=(y,m)=>new Date(Date.UTC(y,m,0)).getUTCDate();
const iso=(y,m,d)=>`${y}-${pad(m)}-${pad(d)}`;
const fmtDay=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(s||'');return m?`${+m[3]} ${MN[+m[2]-1]} ${m[1]}`:s};
const fmtMonth=(y,m)=>`${MN[m-1]} ${y}`;
const YEAR=v=>{v=String(v||'').replace(/^['’]/,'');if(!v)return null;const n=+v;return v.length===2?2000+n:n};

/* places: lower case, no punctuation; a few short forms people type */
const ALIAS=[[/\bpkg\b|\bpelabuhan klang\b/g,'port klang'],[/\bkl\b/g,'kuala lumpur'],[/\bjb\b/g,'johor bahru'],[/\bkk\b/g,'kota kinabalu'],
  [/\bpulau pinang\b|\bpg\b/g,'penang'],[/\bptp\b/g,'tanjung pelepas'],[/\bkch\b/g,'kuching'],[/\bbtu\b/g,'bintulu'],[/\bsdk\b/g,'sandakan'],[/\btwu\b/g,'tawau'],
  [/\bsg\b|\bspore\b/g,'singapore'],[/\bbkh\b/g,'bukit kayu hitam'],[/\bs\s*alam\b/g,'shah alam']];
function normPlace(s){let t=' '+String(s||'').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]+/g,' ').trim()+' ';
  for(const [rx,to] of ALIAS)t=t.replace(rx,to);return t.replace(/\s+/g,' ').trim()}
/* 1D14 · a country typed by its code or its name ("cn", "prc", "chi" → China) finds its ports and towns too ("Shanghai", "Ningbo") —
   [name, codes that are no English word, codes that are (read only in a From / To box), its ports and towns] */
const COUNTRY=[['China','cn prc chn','','shanghai ningbo shenzhen yantian shekou guangzhou nansha huangpu qingdao tianjin xingang xiamen dalian fuzhou lianyungang zhangjiagang taicang foshan dongguan wuxi changzhou nanjing suzhou hangzhou wuhan chongqing zhongshan zhuhai yantai jinan beijing jiangyin jiangsu zhejiang guangdong shandong fujian'],
 ['Malaysia','mys','my','port klang|kuala lumpur|subang|shah alam|klang|penang|butterworth|johor bahru|johor|pasir gudang|tanjung pelepas|kuantan|bintulu|kuching|sibu|miri|sandakan|tawau|lahad datu|kota kinabalu|labuan|ipoh|melaka|sabah|sarawak|selangor|perak|pahang'],
 ['Singapore','sgp','sg','jurong|tuas'],['Indonesia','idn','id','jakarta|tanjung priok|surabaya|belawan|medan|semarang|balikpapan|samarinda|palembang|batam|dumai|pontianak|makassar'],
 ['Thailand','tha','th','bangkok|laem chabang|songkhla|hat yai|sadao'],['Vietnam','vn vnm','','ho chi minh|hochiminh|haiphong|hai phong|hanoi|da nang|cat lai'],
 ['Philippines','phl','ph','manila|cebu|davao|subic'],['Taiwan','tw twn','','kaohsiung|keelung|taichung|taipei'],['Japan','jp jpn','','tokyo|yokohama|osaka|kobe|nagoya|hakata|moji'],
 ['South Korea','kr kor korea','','busan|pusan|incheon|seoul|gwangyang|ulsan'],['Hong Kong','hk hkg','','kowloon|kwai chung'],['India','ind','in','mumbai|nhava sheva|mundra|chennai|kolkata|cochin|kochi|tuticorin|hyderabad|pune|delhi'],
 ['Germany','deu','de','hamburg|bremerhaven|bremen|frankfurt|munich|dusseldorf'],['Netherlands','nl nld holland','','rotterdam|amsterdam'],['Belgium','bel','be','antwerp|zeebrugge'],
 ['United Kingdom','uk gb gbr','','felixstowe|southampton|london|liverpool|tilbury'],['Italy','ita','it','genoa|genova|la spezia|livorno|trieste|venice|naples'],['Spain','esp','es','valencia|barcelona|algeciras|bilbao'],
 ['France','fra','fr','le havre|marseille|fos'],['Turkey','tur turkiye','tr','istanbul|mersin|izmir|ambarli'],['United States','usa','us','los angeles|long beach|new york|houston|savannah|seattle|oakland|charleston|norfolk'],
 ['Australia','aus','au','sydney|melbourne|brisbane|fremantle|perth|adelaide'],['New Zealand','nz nzl','','auckland|tauranga|lyttelton'],['Papua New Guinea','png','','port moresby|lae'],
 ['Brunei','brn','bn','muara|bandar seri begawan'],['Myanmar','mmr','mm','yangon|thilawa'],['Cambodia','khm','kh','sihanoukville|phnom penh'],['Bangladesh','bgd','bd','chittagong|chattogram|dhaka'],['Sri Lanka','lka','lk','colombo|hambantota'],
 ['Pakistan','pak','pk','karachi|port qasim'],['United Arab Emirates','uae','ae','jebel ali|dubai|abu dhabi|sharjah'],['Saudi Arabia','ksa sau','','jeddah|dammam|riyadh'],['Ivory Coast','civ',"ci",'abidjan|san pedro'],
 ['Ghana','gha','gh','tema|takoradi|accra'],['Nigeria','nga','ng','lagos|apapa|onne|port harcourt'],['Cameroon','cmr','cm','douala|kribi'],['Gabon','gab','ga','libreville|owendo'],['Liberia','lbr','lr','monrovia'],
 ['South Africa','zaf rsa','za','durban|cape town|johannesburg'],['Brazil','bra','br','santos|paranagua|itajai'],['Colombia','col','','cartagena|buenaventura'],['Mexico','mex','mx','manzanillo|veracruz|altamira'],
 ['Guatemala','gtm','gt','puerto quetzal'],['Honduras','hnd','hn','puerto cortes'],['Ecuador','ecu','ec','guayaquil']].map(([name,codes,box,towns])=>({name,n:name.toLowerCase(),codes:codes.split(' ').filter(Boolean),box:box.split(' ').filter(Boolean),towns:towns.includes('|')?towns.split('|'):towns.split(' ')}));
/** the countries a typed text names: its code, its name, or the start of its name (three letters or more) */
function countriesOf(typed,box){const t=String(typed||'').toLowerCase().normalize('NFKD').replace(/[^a-z ]+/g,' ').replace(/\s+/g,' ').trim();if(!t)return [];
  return COUNTRY.filter(c=>c.n===t||c.codes.includes(t)||(box&&c.box.includes(t))||(box&&t.length>=3&&c.n.startsWith(t)))}
const inWords=(f,w)=>(' '+f+' ').includes(' '+w+' ');
function inCountry(field,c){const f=normPlace(field);return !!f&&(inWords(f,c.n)||c.codes.some(x=>inWords(f,x))||c.box.some(x=>f===x||f.endsWith(' '+x))||c.towns.some(x=>inWords(f,x)))}
const PLACE_STOP=new Set(['the','of','sdn','bhd','to','from','di','ke']);
function placeMatch(field,typed,opt){{const cs=countriesOf(typed,!!(opt&&opt.box));if(cs.length&&cs.some(c=>inCountry(field,c)))return true}
  const f=normPlace(field).split(' ').filter(Boolean),w=normPlace(typed).split(' ').filter(x=>x&&!PLACE_STOP.has(x));
  if(!w.length||!f.length)return false;
  return w.every(x=>f.some(y=>y.startsWith(x)||(x.length>=4&&y.length>=4&&(x.startsWith(y)))))}

/* words: lower case without separators, so "PB 0942", "pb-0942" and "PB0942" are the same */
const squash=s=>String(s||'').toLowerCase().replace(/[\s_\-./,]+/g,'');   // 1C89: and the thousands comma (1,350 = 1350)
/* 1C71 · sizes written the way people write them: 20' = 20ft = 20 foot = 20-footer, 10 ton = 10 T = 10T, 40 HQ = 40HC */
function normSizes(s){const up=u=>/[A-Z]/.test(u)&&u===u.toUpperCase();   // the case as typed stays (10T, 40HC on the chip)
  return String(s||'')
  // 1C89: a container with its foot mark — 40'HC, 40 ft HC, 40-foot high cube — is 40HC (not "40ft" and "HC" apart)
  .replace(/(\d{2})\s*(?:'|’|′|-?\s*f(?:ee)?t\.?|-?\s*foot(?:er)?)\s*-?\s*(hc|hq|high\s*cube|gp|dv|rf|ot|fr)\b/gi,(m,n,k)=>n+(/^(hq|high)/i.test(k)?(up(k)?'HC':'hc'):k))
  .replace(/(\d+(?:\.\d+)?)\s*('|’|′|-?\s*f(?:ee)?t\b\.?|-?\s*foot(?:er)?s?\b)/gi,(m,n,u)=>n+(up(u)?'FT':'ft'))
  .replace(/(\d+(?:\.\d+)?)\s*(-?\s*tonn?ers?|-?\s*tonnes?|-?\s*tons?|t)\b/gi,(m,n)=>n+'T')   // tonnes written as people write lorries: 10T (1C89: 10 tonner too)
  .replace(/(\d{2})\s*(hc|hq|gp|dv|rf|ot|fr)\b/gi,(m,n,k)=>n+(/^hq$/i.test(k)?(up(k)?'HC':'hc'):k))}
/* 1C89 · a size typed (10T, 40ft, 40HC) is found as that size only: "10T" is not in "110T" nor in "10TEU" */
const SIZE_RX=/^\d+(?:\.\d+)?(?:t|ft|hc|gp|dv|rf|ot|fr)$/i;
const escRx=s=>String(s).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
/* the words around what is looked for (English, Malay) — never a thing to find */
const WORD_STOP=new Set(('from to in on at the a an of for and or but with by into onto over about within during between than then so as also too '+
  'is are was were be been being am do does did done have has had having will would shall should can could might must '+
  'i me my mine we us our ours you your yours he him his she her they them their it its there here this that these those '+
  'which who whom whose what when where why how '+
  'show find search get give list see view display open want wants need needs help tell know check look looking bring pull please pls plz kindly thanks '+
  'all any some every each only just very really more most much many latest recent recently newest '+
  'records record entries entry results result items item things thing stuff details detail info information data everything anything something '+
  'route routes period date dated dates '+
  'deliver ship send '+
  'ke dari saya aku kami kita anda awak nak hendak mahu mau ingin cari carikan tunjuk tunjukkan papar paparkan senarai senaraikan semua segala yang untuk dan atau di pada bagi sila tolong ada apa mana bila ini itu dengan kepada dalam oleh boleh lagi juga sahaja saja '+
  'kerja rekod maklumat butiran').split(' '));
/* phrases around it: "can you", "I want to see", "show me", "is there", "may I" … */
const FILLER_RX=/\b(?:can|could|would|will)\s+(?:you|u)\b|\bmay\s+(?:i|we)\b|\b(?:i|we)\s*(?:'m|am|are|'d)?\s*(?:want|need|would\s+like|wanna|like|looking\s+for|trying\s+to\s+find)\b(?:\s+to\s+(?:see|find|know|check|look\s+at|get))?|\b(?:show|find|get|give|list|bring|pull)\s+(?:up\s+)?(?:me|us)\b|\b(?:search|look(?:ing)?)\s+(?:for|up|at)\b|\b(?:what|which)\s+(?:are|is|were|was)\b|\bhow\s+(?:much|many)\b|\b(?:is|are)\s+there\b|\bdo\s+we\s+have\b|\bthank\s+you\b/gi;
/* the names of the lists: on its own list a filler word; in Search (own 'all') which list to look in */
const KINDS={quotation:/\b(?:jobs?|quotations?)\b/gi,workorder:/\bwork\s*-?\s*orders?\b|\bwos?\b/gi,
  request:/\b(?:trip\s+)?requests?\b/gi,quote:/\bquote\s+(?:records?|data)\b|\bsupplier\s+quotes?\b/gi,lorry:/\blorry\s+quotes?\b/gi,packing:/\bpacking\s*-?\s*lists?\b/gi,verification:/\binvoice\s+(?:reviews?|checks?|verifications?)\b|\bai\s+verifications?\b/gi,fees:/\b(?:fee|cost)\s+records?\b|\bfee\s+lines?\b|\binvoices?\b/gi};
/* a little Chinese: the route, the dates, the names of the lists, and the words around them */
const ZH=[[/工单/g,' work order '],[/报价单?/g,' job '],[/送货|交货|运送/g,' delivery '],[/发票/g,' invoice '],[/请求|申请/g,' request '],
  [/从|由/g,' from '],[/到|至/g,' to '],[/上个?月/g,' last month '],[/这个?月|本月/g,' this month '],[/今年/g,' this year '],[/去年/g,' last year '],[/今天/g,' today '],
  [/(\d{1,2})\s*月份?/g,(m,n)=>' '+(MN[+n-1]||n)+' '],[/(\d{4})\s*年/g,' $1 '],
  [/的|了|吗|呢|吧|啊|呀|请|帮我|给我|我想|我要|想要|我们|我|要|找|查|看看|看|显示|所有|全部|一下|有哪些|哪些|什么|这些|那些|个|和|与|及|在/g,' ']];
/* 1C71 · a little Malay: the dates ("bulan lepas", "bulan Mac" — the months themselves are read in Malay too), the lists */
const MS_MONTH={januari:'january',februari:'february',mac:'march',april:'april',mei:'may',jun:'june',julai:'july',ogos:'august',september:'september',oktober:'october',november:'november',disember:'december'};
const MS=[[/\bbulan\s+(?:lepas|lalu|sudah)\b/gi,' last month '],[/\bbulan\s+ini\b/gi,' this month '],[/\btahun\s+(?:lepas|lalu)\b/gi,' last year '],[/\btahun\s+ini\b/gi,' this year '],
  [/\bminggu\s+(?:lepas|lalu)\b/gi,' last week '],[/\bminggu\s+ini\b/gi,' this week '],[/\bhari\s+ini\b/gi,' today '],
  [/\bbulan\s+(januari|februari|mac|april|mei|jun|julai|ogos|september|oktober|november|disember)\b/gi,(m,mo)=>' in '+MS_MONTH[mo.toLowerCase()]+' '],
  [/\barahan\s+kerja\b/gi,' work order '],[/\bpenghantaran\b/gi,' delivery '],[/\binvois\b/gi,' invoice '],[/\bsebut\s*harga\b/gi,' job '],[/\bpermintaan\b/gi,' request ']];
function prep(text,opt){let t=' '+String(text||'')+' ';
  if(/[\u3400-\u9fff]/.test(t))for(const [rx,to] of ZH)t=t.replace(rx,to);
  for(const [rx,to] of MS)t=t.replace(rx,to);
  t=t.replace(/(^|[\s(])q(?:\s?-\s?(\d{1,15})|(\d{2,15}))(?=[\s),.]|$)/gi,(m,a,x,y)=>y&&(y.length>=6||(y.length>=4&&+y.slice(0,2)>=20&&+y.slice(2,4)>=1&&+y.slice(2,4)<=12))?m:a+'J-'+(x||y));   // 1C75: a job number typed the old way (Q-12, Q12) is J-12 — Q1…Q4 stay quarters; 1C85: Q2612 (a month) is a quote record of that month
  t=t.replace(/[“”"«»]/g,' ').replace(FILLER_RX,' ').replace(/\bwaiting\s+for\s+(?:the\s+)?invoices?\b|\bno\s+invoice\s+yet\b/gi,' waitingforinvoice ');
  const kinds=[];const own=opt&&opt.own||'quotation';
  for(const [k,rx] of Object.entries(KINDS)){rx.lastIndex=0;if(own!=='all'&&k!==own)continue;if(rx.test(t)){kinds.push(k);rx.lastIndex=0;t=t.replace(rx,' ')}}
  return {text:normSizes(t).replace(/[?!¿¡]+/g,' ').replace(/\s+/g,' ').trim(),kinds}}
/* 1D88: where a work order stands, typed in words: "unsigned", "not signed yet", "to sign", "signed", "to issue". Each becomes one word that
   only such a work order has (WO_WORDS): "signed" found the unsigned ones, and "to sign" was read as a place */
const WO_WORDS={Draft:'draft stagedraft','To sign':'issued stagetosign',Signed:'issued stagesigned',Cancelled:'cancelled'};
const WO_SAID={stagedraft:'to issue',stagetosign:'not signed',stagesigned:'signed'},saidOf=t=>String(t||'').replace(/\bstage(?:draft|tosign|signed)\b/g,w=>WO_SAID[w]);   // … shown in words again
const woSaid=q=>String(q||'').replace(/\b(?:not(?:\s+yet)?\s+|un-?)signed(?:\s+yet)?\b|\bto\s+(?:be\s+)?sign(?:ed)?\b/gi,' stagetosign ').replace(/\b(?:not(?:\s+yet)?\s+|un-?)issued(?:\s+yet)?\b|\bto\s+(?:be\s+)?issued?\b/gi,' stagedraft ').replace(/\bsigned\b/gi,' stagesigned ').replace(/\s+/g,' ').trim();
/* one word against a record's text: as typed, without separators, or one ↔ many (trucks = truck, deliveries = delivery) */
const SAME=[['lorry','lorries','truck','trucks','lori'],['container','containers','cntr','ctnr'],['forklift','fork-lift'],['crane','cranes','kren']];
function wordForms(w){const lw=w.toLowerCase(),out=[lw];const g=SAME.find(x=>x.includes(lw));if(g)out.push(...g.filter(x=>x!==lw));
  if(lw.length>4&&/[^aeiou]y$/.test(lw))out.push(lw.slice(0,-1)+'ies');
  if(lw.length>3&&/ies$/.test(lw))out.push(lw.slice(0,-3)+'y');else if(lw.length>3&&/(?:ches|shes|sses|xes)$/.test(lw))out.push(lw.slice(0,-2));else if(lw.length>3&&/[^s]s$/.test(lw))out.push(lw.slice(0,-1));
  return out}
/* 1C89: the record's places are part of what is searched ("example site, isle port" finds the record from Example Site to Example Isle Port) */
/* 1C89: a record's text may be one string or a list of strings */
function hayOf(rec){const hay=[...[].concat(rec.text==null?[]:rec.text),rec.origin,rec.destination].filter(v=>v!=null&&v!=='').map(v=>normSizes(String(v)).toLowerCase());return {hay,flat:hay.map(squash)}}
function hasWord(H,w){
  if(SIZE_RX.test(w)){const rx=new RegExp('(?:^|[^0-9.a-z]|x)'+escRx(w.toLowerCase())+'(?![a-z0-9])');return H.hay.some(h=>rx.test(h))}   // "2x40HC" too
  for(const f of wordForms(w)){const sw=squash(f);if(H.hay.some(h=>h.includes(f))||(sw&&H.flat.some(h=>h.includes(sw))))return true}
  {const cs=countriesOf(w,false);if(cs.length&&H.hay.some(h=>cs.some(c=>inCountry(h,c))))return true}   // 1D14: "cn", "china" find Shanghai, Ningbo …
  return false}
const STATUS=[
  [/\b(?:not\s+(?:yet\s+)?reviewed|to\s+review|unreviewed)\b/i,['~toreview'],'Not reviewed yet'],
  [/\bno\s+invoice(?:\s+yet)?\b/i,['Manager Approved','~noinvoice'],'No invoice yet'],
  [/\b(?:waiting\s+for\s+(?:the\s+)?invoices?|waitingforinvoice)\b/i,['Manager Approved'],'Waiting for invoice'],
  [/\b(?:sent\s+back|returned)\b/i,['~back'],'Sent back'],
  [/\b(?:approved\s*(?:&|and)\s*locked|locked|finali[sz]ed)\b/i,['Finalized'],'Approved & locked'],
  [/\b(?:approved)\b/i,['Manager Approved','Finalized'],'Approved'],
  [/\b(?:(?:(?:waiting|awaiting|pending|needs?)\s+(?:for\s+)?|for\s+)(?:(?:the\s+)?(?:manager|coo)(?:'s)?\s+)?approvals?|manager\s+review|in\s+review|to\s+approve|sent\s+to\s+(?:the\s+)?manager)\b/i,['Manager Review','COO Review'],'In review'],
  [/\b(?:preparing|draft|drafts)\b/i,['Preparing'],'Preparing'],
  [/\b(?:ending|expiring|expired|validity\s+ending|rates?\s+ending)\b/i,['~ending'],'Validity ending']];

function monthRange(y,m){return {from:iso(y,m,1),to:iso(y,m,lastDay(y,m))}}
/* the date expressions, longest first; each returns {from,to,label} */
function periodRules(today){
  const T=/^(\d{4})-(\d{2})-(\d{2})$/.exec(today)||[];const ty=+T[1]||new Date().getFullYear(),tm=+T[2]||1,td=+T[3]||1;
  const ago=(days)=>{const d=new Date(Date.UTC(ty,tm-1,td-days));return d.toISOString().slice(0,10)};
  const addMonths=(n)=>{let y=ty,m=tm+n;while(m<1){m+=12;y--}while(m>12){m-=12;y++}return [y,m]};
  const M=`(${MONTH_RX})`,Y=`(?:\\s*,?\\s*(['’]\\d{2}|\\d{4}))?`,TO=`\\s*(?:to|until|till|through|thru|-|–|—|~|and|hingga|sampai|ke)\\s*`,FROM=`(?:(?:from|between|dari)\\s+)?`;
  const D=`(\\d{1,2})[/.\\-](\\d{1,2})[/.\\-](\\d{2,4})`;
  const dmy=(d,m,y)=>{y=YEAR(y);d=+d;m=+m;if(!(m>=1&&m<=12&&d>=1&&d<=lastDay(y,m)))return null;return iso(y,m,d)};
  return [
    // 01/03/2026 to 15/04/2026
    [new RegExp(`\\b${FROM}${D}${TO}${D}\\b`,'i'),m=>{const a=dmy(m[1],m[2],m[3]),b=dmy(m[4],m[5],m[6]);if(!a||!b)return null;const [f,t]=a<=b?[a,b]:[b,a];return {from:f,to:t,label:`${fmtDay(f)} – ${fmtDay(t)}`}}],
    // 2026-03-01 to 2026-04-15
    [/\b(?:(?:from|between|dari)\s+)?(\d{4})-(\d{2})-(\d{2})\s*(?:to|until|till|-|–|—|and)\s*(\d{4})-(\d{2})-(\d{2})\b/i,m=>{const a=iso(+m[1],+m[2],+m[3]),b=iso(+m[4],+m[5],+m[6]);const [f,t]=a<=b?[a,b]:[b,a];return {from:f,to:t,label:`${fmtDay(f)} – ${fmtDay(t)}`}}],
    // from January to December (2026) · Jan 2025 – Mar 2026 · Mar–May
    [new RegExp(`\\b${FROM}${M}${Y}${TO}${M}${Y}\\b`,'i'),m=>{const m1=MONTH_NO(m[1]),m2=MONTH_NO(m[3]);let y2=YEAR(m[4])||YEAR(m[2])||ty,y1=YEAR(m[2])||(m1>m2?y2-1:y2);
      if(!m[2]&&!m[4]&&m1>m2){y1=ty-1;y2=ty}   // "from November to February": the one that ends this year
      else if(!m[2]&&!m[4]&&m1>tm)y1=y2=ty-1;   // 1D21: "oct to dec" typed in January: the ones that were, not the ones to come
      const f=iso(y1,m1,1),t=iso(y2,m2,lastDay(y2,m2));if(f>t)return null;return {from:f,to:t,label:`${fmtMonth(y1,m1)} – ${fmtMonth(y2,m2)}`,guess:!m[2]&&!m[4]}}],
    // 2025 to 2026
    [/\b(?:(?:from|between|dari)\s+)?(20[1-3]\d)\s*(?:to|until|till|-|–|—|and)\s*(20[1-3]\d)\b/i,m=>{const a=+m[1],b=+m[2];const [f,t]=a<=b?[a,b]:[b,a];return {from:iso(f,1,1),to:iso(t,12,31),label:`${f} – ${t}`}}],
    // last 3 months / past 30 days / last 2 weeks
    [/\b(?:last|past|previous)\s+(\d{1,3})\s+(days?|weeks?|months?|years?)\b/i,m=>{const n=+m[1],u=m[2].toLowerCase()[0];
      if(u==='d')return {from:ago(n-1),to:today,label:`Last ${n} day${n>1?'s':''}`};if(u==='w')return {from:ago(n*7-1),to:today,label:`Last ${n} week${n>1?'s':''}`};
      if(u==='y')return {from:iso(ty-n,tm,1),to:today,label:`Last ${n} year${n>1?'s':''}`};
      const [y,mm]=addMonths(-(n-1));return {from:iso(y,mm,1),to:today,label:`Last ${n} month${n>1?'s':''}`}}],
    [/\b(?:this|current)\s+month\b/i,()=>({...monthRange(ty,tm),label:fmtMonth(ty,tm)})],
    [/\b(?:last|previous)\s+month\b/i,()=>{const [y,m]=addMonths(-1);return {...monthRange(y,m),label:fmtMonth(y,m)}}],
    [/\b(?:this|current)\s+year\b|\bytd\b|\byear\s+to\s+date\b/i,()=>({from:iso(ty,1,1),to:iso(ty,12,31),label:String(ty)})],
    [/\b(?:last|previous)\s+year\b/i,()=>({from:iso(ty-1,1,1),to:iso(ty-1,12,31),label:String(ty-1)})],
    [/\b(?:this)\s+week\b/i,()=>{const wd=(new Date(Date.UTC(ty,tm-1,td)).getUTCDay()+6)%7;return {from:ago(wd),to:today,label:'This week'}}],
    [/\b(?:last|previous)\s+week\b/i,()=>{const wd=(new Date(Date.UTC(ty,tm-1,td)).getUTCDay()+6)%7;return {from:ago(wd+7),to:ago(wd+1),label:'Last week'}}],   // 1C71
    [/\byesterday\b|\bsemalam\b/i,()=>({from:ago(1),to:ago(1),label:'Yesterday'})],
    [/\btoday\b/i,()=>({from:today,to:today,label:'Today'})],
    // since June (2026) / after March / before May
    [new RegExp(`\\b(since|after|from)\\s+${M}${Y}\\b`,'i'),m=>{const mo=MONTH_NO(m[2]);const y=YEAR(m[3])||(mo>tm?ty-1:ty);const f=m[1].toLowerCase()==='after'?(mo===12?iso(y+1,1,1):iso(y,mo+1,1)):iso(y,mo,1);return {from:f,to:'9999-12-31',label:`From ${fmtDay(f)}`}}],
    [new RegExp(`\\b(before|until|till)\\s+${M}${Y}\\b`,'i'),m=>{const mo=MONTH_NO(m[2]);const y=YEAR(m[3])||ty;const t=mo===1?iso(y-1,12,31):iso(y,mo-1,lastDay(y,mo-1));return {from:'0000-01-01',to:t,label:`Before ${fmtMonth(y,mo)}`}}],
    // Q3 2026
    [/\bq([1-4])(?:\s*['’]?\s*(\d{4}|\d{2}))?\b/i,m=>{const q=+m[1],y=YEAR(m[2])||(q*3-2>tm?ty-1:ty);return {from:iso(y,q*3-2,1),to:iso(y,q*3,lastDay(y,q*3)),label:`Q${q} ${y}`,guess:!m[2]}}],
    // 03/2026 · 2026-03
    [/\b(\d{1,2})\/(\d{4})\b/,m=>{const mo=+m[1],y=+m[2];if(mo<1||mo>12)return null;return {...monthRange(y,mo),label:fmtMonth(y,mo)}}],
    [/(?:^|[\s,;(])(20\d{2})-(\d{2})(?=$|[\s,;)])/,m=>{const y=+m[1],mo=+m[2];if(mo<1||mo>12)return null;return {...monthRange(y,mo),label:fmtMonth(y,mo)}}],   // 1C70: not inside a number (QT-2026-03)
    // one day: 15/04/2026
    [new RegExp(`\\b${D}\\b`),m=>{const a=dmy(m[1],m[2],m[3]);return a?{from:a,to:a,label:fmtDay(a)}:null}],
    // in March (2026) / March 2026 / Mar
    [new RegExp(`\\b(?:in\\s+)?${M}${Y}\\b`,'i'),m=>{const mo=MONTH_NO(m[1]);const y=YEAR(m[2])||(mo>tm?ty-1:ty);const bare=!m[2]&&!/^in\s/i.test(m[0].trim());
      return {...monthRange(y,mo),label:fmtMonth(y,mo),guess:!m[2],...(bare?{word:m[0].trim()}:{})}}],   // 1C71: a month alone may be part of a name
    // a year on its own: 2026
    [/(?:^|[\s,;(])(?:in\s+)?(20[1-3]\d)(?=$|[\s,;)])/,m=>({from:iso(+m[1],1,1),to:iso(+m[1],12,31),label:m[1]})]];   // 1C70: INV-2026-001 stays a number
}

/* "from X to Y" / "X to Y" / "X → Y" / "to Y" / "from X" — what is left after the dates were taken out */
const NOT_A_ROUTE=/^(?:door|port|point|site|house|end|day|back|face|case|one|top|bottom|side|step|time|year|month|week|date|page|line)$/i;
const NOT_A_PLACE=new Set('truck trucks lorry lorries lori transport transportation haulage trucking fee fees charge charges rate rates price prices cost costs trip trips container containers cargo crane cranes forklift trailer prime mover low loader lowbed open closed box curtain side flatbed approved draft preparing'.split(' '));
const trimStop=x=>{const w=String(x||'').split(' ').filter(Boolean);while(w.length&&WORD_STOP.has(w[0].toLowerCase()))w.shift();while(w.length&&WORD_STOP.has(w[w.length-1].toLowerCase()))w.pop();return w.join(' ')};
function routeOf(s){
  const t=s.replace(/\s+/g,' ').trim();if(!t)return null;
  const arrow=t.replace(/\s*(?:→|->|=>|⇄|↔)\s*/g,' to ');
  let m=/^(.*?)\bfrom\s+(.+?)\s+(?:to|ke)\s+(.+)$/i.exec(arrow)||/^(.*?)\bdari\s+(.+?)\s+(?:ke|to)\s+(.+)$/i.exec(arrow);
  if(m)return {before:m[1],from:m[2],to:m[3],after:''};
  m=/^(.+?)\s+(?:to|ke)\s+(.+)$/i.exec(arrow);
  if(m&&!/^(?:from|dari)$/i.test(m[1].trim()))return {before:'',from:m[1],to:m[2],after:'',bare:true};
  m=/^(.*?)\b(?:to|ke)\s+(.+)$/i.exec(arrow);if(m&&m[2].trim())return {before:m[1],from:'',to:m[2],after:''};
  m=/^(.*?)\b(?:from|dari)\s+(.+)$/i.exec(arrow);if(m&&m[2].trim())return {before:m[1],from:m[2],to:'',after:''};
  return null}

/* 1C89 · a comma is the next thing looked for: "sample trucking, from example site to isle port, 10t" is three things a
   record must all have — the supplier, the route Example Site → Isle Port, a 10T lorry. Each part is read on its own (a route, dates, a status, a size,
   words), so a route never takes the words after it. A thousands separator (1,350) is not a break; the full-width comma and semicolon and the ideographic comma count as commas. */
function segments(text){const t=String(text||'').replace(/(\d),(?=\d{3}(?!\d))/g,'$1\u0001');
  return t.split(/[,\uff0c;\uff1b\u3001]+/).map(s=>s.replace(/\u0001/g,',').trim()).filter(s=>/[a-z0-9\u00c0-\uffff]/i.test(s))}
function parse(text,opt){
  opt=opt||{};const segs=segments(text);
  if(segs.length<2)return parseOne(text,opt);
  const parts=segs.map(s=>parseOne(s,opt));
  const out={raw:String(text||''),route:null,routes:[],period:null,periods:[],status:null,kinds:[...new Set(parts.flatMap(p=>p.kinds||[]))],terms:[],parts:[],ignored:[],segs:parts.length};
  Object.defineProperty(out,'opt',{value:opt,enumerable:false});
  // the route: "from example site" and "to isle port" in two parts are one route; two whole routes are either one ("example site to isle port,
  // example site to example port" — a record can only be on one of them)
  const full=[],from=[],to=[];for(const p of parts){const r=p.route;if(!r)continue;if(r.from&&r.to)full.push(r);else if(r.from)from.push(r.from);else if(r.to)to.push(r.to)}
  const halves=[];if(from.length<=1&&to.length<=1&&(from.length||to.length))halves.push({from:from[0]||'',to:to[0]||''});else{for(const f of from)halves.push({from:f,to:''});for(const t of to)halves.push({from:'',to:t})}
  out.routes=[...full,...halves];out.route=out.routes[0]||null;
  out.periods=parts.map(p=>p.period).filter(Boolean);out.period=out.periods[0]||null;
  const st=parts.filter(p=>p.status&&p.status.length);if(st.length)out.status=[...new Set(st.flatMap(p=>p.status))];
  out.terms=parts.flatMap(p=>p.terms||[]);out.groups=parts.map(p=>(p.terms||[]).slice()).filter(g=>g.length);
  // what was understood: one chip a part, in the order typed (the two halves of a route are one chip)
  const tc=x=>String(x||'').replace(/\b([a-z])([a-z]*)/g,(m0,c,rest)=>c.toUpperCase()+rest);
  let routeShown=false;
  for(const p of parts)for(const x of p.parts){
    if(x.kind==='route'&&halves.length===1&&!(p.route&&p.route.from&&p.route.to)){if(routeShown)continue;routeShown=true;const h=halves[0];
      out.parts.push({kind:'route',label:h.from&&h.to?`${tc(h.from)} → ${tc(h.to)}`:h.from?`From ${tc(h.from)}`:`To ${tc(h.to)}`,text:x.text,texts:parts.filter(q=>q.route&&!(q.route.from&&q.route.to)).map(q=>(q.parts.find(y=>y.kind==='route')||{}).text).filter(Boolean)});continue}
    out.parts.push(x)}
  return out}
function parseOne(text,opt){
  opt=opt||{};const today=opt.today||new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10);   // 1D21: the day here — before 8 am it is still yesterday in UTC
  const pre=prep(text,opt);
  let rest=' '+pre.text+' ';
  const out={raw:String(text||''),route:null,period:null,status:null,kinds:pre.kinds,terms:[],parts:[],ignored:[]};
  Object.defineProperty(out,'opt',{value:opt,enumerable:false});   // relax() reads it again (a month that is a name)
  if(!rest.trim())return out;
  // 1 · status words
  for(const [rx,keys,label] of (opt.status===false?[]:STATUS)){const m=rx.exec(rest);if(m){out.status=keys;out.parts.push({kind:'status',label,text:m[0].trim()});rest=rest.replace(m[0],' ');break}}
  // 2 · dates (the first one found)
  for(const [rx,fn] of periodRules(today)){const m=rx.exec(rest);if(!m)continue;const p=fn(m);if(!p||(p.word&&opt.bareMonth===false))continue;
    out.period=p;out.parts.push({kind:'period',label:p.label,text:m[0].trim()});rest=rest.replace(m[0],' ');break}
  rest=rest.replace(/\s+(?:in|on|during|dated)\s*$/i,' ').replace(/\s+/g,' ').trim();
  // 3 · the route
  const r=routeOf(rest);
  if(r){let from=trimStop(r.from),to=trimStop(r.to);let lead0='';
    if(r.bare){const w=from.split(' ').filter(Boolean);let cut=-1;w.forEach((x,i)=>{if(/^\d/.test(x)||NOT_A_PLACE.has(x.toLowerCase()))cut=i});   // 1C71: "B/L fee to sibu", "20ft trucks to sibu"
      if(cut>=0){lead0=w.slice(0,cut+1).join(' ');from=w.slice(cut+1).join(' ')}}
    const bad=(!from&&!to)||[from,to].some(x=>x&&NOT_A_ROUTE.test(x))||(from&&to&&normPlace(from)===normPlace(to))||/^\d+$/.test(from)||/^\d+$/.test(to);
    if(!bad){
      // "40HC subang to sibu": only the end of the left side and the start of the right side name the places when they are
      // long — the opts.places (every origin / destination in the list) decide how many words belong to a place
      let f=from,t=to,lead='',tail='';
      if(r.bare&&opt.places&&f.split(' ').length>1){const w=f.split(' ');for(let k=1;k<=w.length;k++){const cand=w.slice(w.length-k).join(' ');if(opt.places.some(p=>placeMatch(p,cand))){f=cand;lead=w.slice(0,w.length-k).join(' ')}else if(k>1)break}}
      // 1C70: "B/L fee to Sibu", "transport to sibu" — the left side names no place of the list: it is words, the route "to Sibu"
      if(r.bare&&opt.places&&opt.places.length&&f&&!opt.places.some(p=>placeMatch(p,f))){lead=[lead,f].filter(Boolean).join(' ');f=''}
      if(opt.places&&t.split(' ').length>1){const w=t.split(' ');let best=0;for(let k=1;k<=w.length;k++){if(opt.places.some(p=>placeMatch(p,w.slice(0,k).join(' '))))best=k}if(best&&best<w.length){tail=w.slice(best).join(' ');t=w.slice(0,best).join(' ')}}
      // 1C71: one side alone ("from Sample Freight", "to sibu blahblah"): the longest start of it that names a place of the
      // list is the place (the rest words); none — a name (a supplier, a customer): words, not a route
      if(!r.bare&&opt.places&&opt.places.length&&!(f&&t)){const side=f||t,w=side.split(' ');let best=0;
        for(let k=1;k<=w.length;k++){if(opt.places.some(p=>placeMatch(p,w.slice(0,k).join(' '))))best=k}
        if(!best){lead=[lead,side].filter(Boolean).join(' ');f=t=''}
        else if(f&&best<w.length){tail=[w.slice(best).join(' '),tail].filter(Boolean).join(' ');f=w.slice(0,best).join(' ')}}
      lead=[lead0,lead].join(' ').trim();
      if(!f&&!t){rest=[r.before,lead,tail,r.after].join(' ')}else{
      out.route={from:f,to:t};const tc=x=>x.replace(/\b([a-z])([a-z]*)/g,(m0,c,rest)=>c.toUpperCase()+rest);   // "subang" → "Subang" on the chip
      out.parts.push({kind:'route',label:f&&t?`${tc(f)} → ${tc(t)}`:f?`From ${tc(f)}`:`To ${tc(t)}`,text:[f?(r.bare?f:'from '+f):'',t?'to '+t:''].filter(Boolean).join(' ')});   // what the × on the chip takes out (the words around stay)
      rest=[r.before,lead,tail,r.after].join(' ')}}}
  // 4 · the words left
  out.terms=rest.replace(/(\d),(?=\d{3}(?!\d))/g,'$1').split(/[\s,;]+/).map(x=>x.trim().replace(/^[.,:;(]+|[.,:;)]+$/g,'')).filter(x=>x&&/[a-z0-9\u00c0-\uffff]/i.test(x)&&!WORD_STOP.has(x.toLowerCase()));   // 1C70: no lone ")" or "-"
  if(out.terms.length)out.parts.push({kind:'words',label:out.terms.join(' '),text:out.terms.join(' ')});
  out.groups=out.terms.length?[out.terms.slice()]:[];   // 1C89: the words of each comma part (one part here)
  return out}
/* 1D29 · a word typed wrong ("jakata", "surbaya", "frieght", "aproved", "pb950" for PB0950) is read as the word it stands nearest to: a word of the
   records themselves, a country, or one of the few words the search knows. One letter wrong in a short word, two in a long one, the first letter
   right; never a number, never a word that a record has. What was changed is said (P.mended). */
const KNOWN=('approved preparing draft locked expired review ending january february march april june july august september october november december yesterday today month week year '+
  'jobs quotations deliveries invoices freight ocean haulage lorry trailer container customs clearance terminal handling fumigation insurance storage crane documentation surcharge transport delivery export import local supplier').split(' ');
function osa(a,b,max){if(Math.abs(a.length-b.length)>max)return max+1;let p2=[],p=[...Array(b.length+1).keys()];
  for(let i=1;i<=a.length;i++){const c=[i];let low=i;for(let j=1;j<=b.length;j++){c[j]=Math.min(p[j]+1,c[j-1]+1,p[j-1]+(a[i-1]===b[j-1]?0:1));if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])c[j]=Math.min(c[j],p2[j-2]+1);if(c[j]<low)low=c[j]}
    if(low>max)return max+1;p2=p;p=c}return p[b.length]}
function vocabulary(H){const V=new Map();for(const h of H)for(const t of h.hay)for(const w of t.split(/[^a-z0-9]+/))if(w.length>=4)V.set(w,(V.get(w)||0)+1);
  for(const w of KNOWN)if(!V.has(w))V.set(w,0);for(const c of COUNTRY)for(const w of c.n.split(' ').concat(...c.towns.map(x=>x.split(' '))))if(w.length>=4&&!V.has(w))V.set(w,0);return V}
function nearest(word,V){const w=word.toLowerCase();
  const code=/^([a-z]{1,4})-?0*(\d{2,6})([a-z]?)$/.exec(w);   // the zeros of a project or job number
  if(code){for(const v of V.keys()){const m=/^([a-z]{1,4})0*(\d{2,6})([a-z]?)$/.exec(v);if(m&&m[1]===code[1]&&m[2]===code[2]&&(!code[3]||m[3]===code[3])&&v!==w)return v}return ''}
  if(!/^[a-z]{4,}$/.test(w)||WORD_STOP.has(w))return '';const max=w.length>=8?2:1;let best='',bd=max+1,bn=-1;
  for(const [v,n] of V){if(v===w)return '';if(!/^[a-z]+$/.test(v)||v.length<4)continue;
    let d=osa(w,v,max);if(d>max&&v.length>w.length+1&&w.length>=5&&n){const s=Math.min(osa(w,v.slice(0,w.length),1),osa(w,v.slice(0,w.length+1),1));if(s<=1)d=s+.5}   // the start of a longer word: "surbay"
    if(d>max+.5||(w[0]!==v[0]&&!(d<=1&&w[0]===v[1]&&w[1]===v[0])))continue;
    if(d<bd||(d===bd&&n>bn)){best=v;bd=d;bn=n}}
  return best}
function mend(P,recs,H){if(!P||P.mended||!(recs||[]).length)return null;H=H||recs.map(hayOf);
  const off=P.terms.filter(w=>!H.some(h=>hasWord(h,w)));
  const R=P.routes&&P.routes.length?P.routes:P.route?[P.route]:[],side=(t,k)=>t&&!recs.some(r=>r.anyRoute||placeMatch(r[k],t))&&!recs.some(r=>placeMatch(r[k==='origin'?'destination':'origin'],t))?t.split(' '):[];
  const words=[...new Set([...off,...R.flatMap(r=>[...side(r.from,'origin'),...side(r.to,'destination')])])].filter(w=>!H.some(h=>hasWord(h,w)));
  if(!words.length)return null;const V=vocabulary(H),pairs=[];let raw=P.raw;
  for(const w of words){const v=nearest(w,V);if(!v)continue;const rx=new RegExp('(^|[^a-z0-9])'+escRx(w)+'(?![a-z0-9])','i');if(!rx.test(raw))continue;raw=raw.replace(rx,(m,a)=>a+v);pairs.push([w,v])}
  if(!pairs.length)return null;const Q=parse(raw,P.opt||{});Q.mended=pairs;Q.raw=P.raw;Q.text=raw;return asTyped(Q)}
/* the parts keep the words as they were typed: × on a chip takes them out of the search box */
function asTyped(Q){if(Q&&Q.mended)Q.parts=Q.parts.map(x=>({...x,text:Q.mended.reduce((t,[was,now])=>t.replace(new RegExp('(^|[^a-z0-9])'+escRx(now)+'(?![a-z0-9])','i'),(m,a)=>a+was),x.text||'')}));return Q}
/** two words of a name that are one apart ("wrk" and "work") */
const nearWord=(a,b)=>a===b||a.length>=3&&b.length>=3&&!/\d/.test(a+b)&&a[0]===b[0]&&osa(a,b,a.length>=8?2:1)<=(a.length>=8?2:1);
/* 1C71 · the words no record has are left out (and said so): "kindly", a typo, a word of the sentence the list did not
   expect. null when every word is found somewhere (then nothing is left out). */
function relax(P,recs){if(!P)return null;const H=(recs||[]).map(hayOf);
  {const M=mend(P,recs,H);if(M){const Q=relax(M,recs);return Q?asTyped({...Q,mended:M.mended}):M}}   // 1D29: first the word it was meant to be
  // 1C71: a month that is part of a name ("MEI HUA TRANSPORT", "JUN LOGISTICS"): the dates found nothing and a record has
  // the word — read again with the month as a word
  if(P.period&&P.period.word&&P.opt&&H.some(h=>hasWord(h,P.period.word))){const Q=parse(P.raw,{...P.opt,bareMonth:false});return relax(Q,recs)||Q}
  if(!P.terms||!P.terms.length)return null;
  const known=P.terms.filter(w=>WO_SAID[w]||H.some(h=>hasWord(h,w)));if(known.length===P.terms.length)return null;
  // only unknown words (with at most the name of a list): nothing found — not everything ("invoices from <a supplier with no
  // invoice>" is not every invoice)
  if(!known.length&&!P.route&&!P.period&&!(P.status&&P.status.length))return null;
  const ignored=P.terms.filter(w=>!known.includes(w));
  const parts=P.parts.filter(x=>x.kind!=='words');if(known.length)parts.push({kind:'words',label:known.join(' '),text:known.join(' ')});
  return {...P,terms:known,groups:(P.groups||[known]).map(g=>g.filter(w=>known.includes(w))).filter(g=>g.length),parts,ignored:[...(P.ignored||[]),...ignored]}}

/* one record against the parsed query */
/* 1C89: a record for any route (a haulier's rate for anywhere) is on every route */
function onRoute(rec,r,opt){if(rec.anyRoute&&!String(rec.origin||'').trim()&&!String(rec.destination||'').trim())return true;
  const fw=(!r.from||placeMatch(rec.origin,r.from))&&(!r.to||placeMatch(rec.destination,r.to));
  const back=opt.bothWays&&r.from&&r.to&&placeMatch(rec.origin,r.to)&&placeMatch(rec.destination,r.from);
  return fw||back}
function inPeriod(rec,p){const d=String(rec.date||'').slice(0,10);return !!d&&d>=p.from&&d<=p.to}
function test(rec,q,opt){
  opt=opt||{};if(!q)return true;
  const routes=q.routes&&q.routes.length>1?q.routes:q.route?[q.route]:[];
  if(routes.length&&!routes.some(r=>onRoute(rec,r,opt)))return false;
  const periods=q.periods&&q.periods.length>1?q.periods:q.period?[q.period]:[];
  if(periods.length&&!periods.some(p=>inPeriod(rec,p)))return false;
  if(q.status&&q.status.length&&!opt.ignoreStatus){const st=rec.status||'Preparing';const flags=rec.flags||[];if(!q.status.some(k=>k===st||flags.includes(k)))return false}
  if(q.terms&&q.terms.length){const H=hayOf(rec);for(const w of q.terms)if(!hasWord(H,normSizes(w)))return false}
  return true}
/* the same route the other way round (Sibu → Subang when Subang → Sibu was typed) */
function reverse(rec,q){if(!q)return false;if(rec&&rec.anyRoute&&!String(rec.origin||'').trim()&&!String(rec.destination||'').trim())return false;
  const routes=q.routes&&q.routes.length>1?q.routes:q.route?[q.route]:[];
  return routes.some(r=>r.from&&r.to&&placeMatch(rec.origin,r.to)&&placeMatch(rec.destination,r.from))}
/* the text without one understood part (the × on its chip) — 1C89: and the commas it leaves behind */
const tidy=t=>String(t).replace(/\s+/g,' ').replace(/\s*([,\uff0c;\uff1b\u3001])(?:\s*[,\uff0c;\uff1b\u3001])+/g,'$1').replace(/^\s*[,\uff0c;\uff1b\u3001]\s*|\s*[,\uff0c;\uff1b\u3001]\s*$/g,'').replace(/\s+([,\uff0c;\uff1b\u3001])/g,'$1').trim();
function without(text,part){if(!part||!part.text)return text;let out=String(text);
  for(const t of part.texts&&part.texts.length?part.texts:[part.text]){const i=out.toLowerCase().indexOf(String(t).toLowerCase());
    if(i<0){if(part.kind==='route')out=out.replace(/\b(?:from|dari)\b.*?\b(?:to|ke)\b\s+\S+(?:\s+\S+)?/i,'');continue}
    out=out.slice(0,i)+' '+out.slice(i+String(t).length)}
  return tidy(out)}
/* 1C89 · the lists that are plain rows (packing, master values, accounts, the documents …): every comma part must be
   found — its words anywhere in the row, in any order; sizes however written (10T = 10 ton = 10-tonne, 40HC = 40'HC);
   one ↔ many (lorries = lorry). The words around what is looked for (from, to, the …) are left out of a part that has
   other words. hay: a string or a list of strings. */
function partWords(s){const raw=normSizes(String(s||'')).replace(/[“”"«»()]/g,' ').split(/\s+/).map(x=>x.replace(/^[.,:;'’]+|[.,:;'’]+$/g,'')).filter(x=>x&&/[a-z0-9\u00c0-\uffff]/i.test(x));
  const keep=raw.filter(x=>!WORD_STOP.has(x.toLowerCase()));return keep.length?keep:raw}
function textMatch(hay,q){const segs=segments(q);if(!segs.length)return true;const H=hayOf({text:[].concat(hay)});
  return segs.every(s=>partWords(s).every(w=>hasWord(H,w)))}

/** the same search a year later or earlier — when the year was not typed */
function otherYear(P,n){const mv=p=>p&&p.guess?{...p,from:+p.from.slice(0,4)+n+p.from.slice(4),to:+p.to.slice(0,4)+n+p.to.slice(4),label:p.label.replace(/\b20\d\d\b/g,y=>+y+n)}:p;
  if(!(P.periods||[P.period]).some(p=>p&&p.guess))return null;const periods=(P.periods||[]).map(mv),period=mv(P.period);
  return {...P,period,periods,parts:P.parts.map(x=>x.kind==='period'?{...x,label:(periods.concat(period).find(p=>p&&p.label===x.label.replace(/\b20\d\d\b/g,y=>+y+n))||x).label}:x)}}

/* 1C69 · the same reading on the other lists (Request, Quote records, Work orders): `map` turns a row into
   {origin, destination, date, text:[…]}; status words stay ordinary words there (each list has its own status buttons). */
function filter(rows,text,map,opt){opt=opt||{};rows=Array.isArray(rows)?rows:[];
  const recs=rows.map(x=>map(x)||{});
  let P=parse(text,{today:opt.today,status:false,own:opt.own,places:[...new Set(recs.flatMap(r=>[r.origin,r.destination].filter(Boolean)))]});
  if(!P.route&&!P.period&&!P.terms.length)return {rows:rows.slice(),P,back:0};
  const find=P=>rows.filter((x,i)=>test(recs[i],P,{ignoreStatus:true,bothWays:!!opt.bothWays}));
  // 1D21: a month without a year, and nothing in the year it was taken for: the year beside it ("jan" typed in December for the jobs planned next month)
  const beside=()=>{for(const n of [1,-1]){const Q=otherYear(P,n),L=Q?find(Q):[];if(L.length){P=Q;return L}}return []};
  let out=find(P);if(!out.length)out=beside();
  if(!out.length){const R=relax(P,recs);if(R){P=R;out=find(P);if(!out.length)out=beside()}}   // 1C71: a word no record has
  const back=P.route&&P.route.from&&P.route.to&&!opt.bothWays?rows.filter((x,i)=>reverse(recs[i],P)&&test(recs[i],{...P,route:null,routes:[]},{ignoreStatus:true})).length:0;
  return {rows:out,P,back}}
const escH=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* what was understood, as a line of chips under a search box ('' when only plain words were typed) */
/** 1D29 · "jakata" read as "jakarta": said in words (HTML), '' when nothing was changed */
const mendedWords=P=>P&&P.mended&&P.mended.length?`Read as <b>${P.mended.map(x=>escH(x[1])).join(', ')}</b>`:'';
function chips(P,back){if(!P||(!P.route&&!P.period&&!(P.ignored&&P.ignored.length)&&!(P.mended&&P.mended.length)&&!(P.segs>1&&P.parts.length>1)))return '';ensureCss();   // 1C89: a search in parts shows each part
  const k={route:'Route',period:'Dates',words:'Words'};
  const ord={route:0,period:1,words:2};   // 1C70: the route, the dates, then the words — the way it is said
  return `<div class="bmss-line" role="status"><span>Searching</span>${[...P.parts].sort((a,b)=>(ord[a.kind]??3)-(ord[b.kind]??3)).map(x=>`<span class="bmss-chip"><b>${k[x.kind]||x.kind}</b>${escH(saidOf(x.label))}</span>`).join('')}${back?`<span class="bmss-back">${back} more the other way (${escH((P.parts.find(x=>x.kind==='route')||{label:''}).label.split(' → ').reverse().join(' → '))})</span>`:''}${P.ignored&&P.ignored.length?`<span class="bmss-ign" title="No record has these words, so they were left out">Left out: <b>${escH(P.ignored.join(', '))}</b></span>`:''}${mendedWords(P)?`<span class="bmss-ign" title="No record has the word as it was typed">${mendedWords(P)}</span>`:''}</div>`}
function ensureCss(){if(typeof document==='undefined'||document.getElementById('bmssCss'))return;const st=document.createElement('style');st.id='bmssCss';
  // 1C89: the system's cobalt (bm_cobalt.css tokens, with the same colours when a page has none)
  st.textContent='.bmss-line{display:flex;flex-wrap:wrap;gap:5px 6px;align-items:center;margin:6px 0 4px;font-size:11.5px;line-height:1.3;color:var(--c-ink3,#93a0ba)}'
   +'.bmss-line>span:first-child{font-weight:600}'
   +'.bmss-chip{display:inline-flex;gap:6px;align-items:baseline;padding:3px 9px;border-radius:7px;background:var(--c-cobaltSoft,rgba(122,162,255,.14));color:var(--c-cobalt2,#9dbbff);box-shadow:inset 0 0 0 1px var(--c-cobaltLine,rgba(122,162,255,.42));font-weight:650}'
   +'.bmss-chip b{font:700 9.5px/1 var(--c-sans,system-ui,sans-serif);letter-spacing:.06em;opacity:.75}'
   +'.bmss-back{font-style:italic}.bmss-ign{font-style:italic;opacity:.85}.bmss-ign b{font-style:normal}'
   +'html[data-theme="light"] .bmss-line{color:var(--c-ink3,#5a6478)}html[data-theme="light"] .bmss-chip{background:var(--c-cobaltSoft,#e8eefb);color:var(--c-cobalt2,#183f94);box-shadow:inset 0 0 0 1px var(--c-cobaltLine,#b9c9ee)}';
  document.head.append(st)}

const api={woSaid,WO_WORDS,saidOf,parse,test,reverse,placeMatch,countriesOf,countryNames:COUNTRY.map(c=>c.name),normPlace,without,fmtDay,filter,chips,relax,mend,mendedWords,nearWord,prep,normSizes,segments,textMatch,partWords,hasWord:(text,w)=>hasWord(hayOf({text:[].concat(text)}),normSizes(w))};
if(typeof module==='object'&&module.exports)module.exports=api;else root.BMSmartSearch=api;
})(typeof self!=='undefined'?self:this);
