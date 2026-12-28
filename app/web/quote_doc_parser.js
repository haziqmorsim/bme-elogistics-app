/* BoilerMech V164F — read a supplier's whole quotation (PDF pages, Excel sheets or pasted text) and find the fees.
   A real quote is 5–6 pages: letterhead, customer / cargo details, rate tables (often one price column per
   container size), optional charges, exclusions, totals, terms & conditions and bank details.
   Rules (the reviewer must be able to trust every suggestion):
   · A line is only suggested as a fee when it has a fee description AND a price (or Included / At cost / TBA).
   · Addresses, phone / fax / e-mail, company & SST numbers, bank accounts, dates, validity, cargo weight /
     volume, totals, page numbers and long terms-&-conditions sentences are never fees.
   · Tables are read column by column using the printed position of every cell, so “20'GP | 40'HC” price
     columns become one line per container size, and the Basis / UOM / Remarks columns are respected.
   · Charges in a “Not included / Exclusions / Collect” section or marked optional / if required are listed
     but NOT ticked. Unknown or doubtful lines are listed but NOT ticked. Nothing is dropped silently:
     every other printed line that carries a number is in “Not read as fees” with the reason.
   · Each line keeps its page and the printed text, and the printed totals are checked against the lines. */
(function(root){
'use strict';
const A=()=>root.BMQuoteAligner;

/* ───── vocabulary ───── */
const FURNITURE=/^\s*(page\s*\d+(\s*(of|\/)\s*\d+)?|\d+\s*(of|\/)\s*\d+|continued|cont'?d\.?|c\/f|b\/f)\s*$/i;
const TOTAL_ANY=/\b(total\s+amount(\s+(due|payable))?|amount\s+(due|payable)|grand\s*total|total\s+payable|sub\s*-?\s*total|total\s+charges)\b/i;
const CONTACT=/(\b(tel|telephone|fax|phone|h\/?p|hp|mobile|mob|whatsapp|wa|e-?mail|website|web)\b\s*(no\.?)?\s*[:.]?\s*[+(]?\d[\d\s()\-]{5,}(?![\d.])|\b(e-?mail|website)\s*:|www\.|https?:|[a-z0-9._-]+@[a-z0-9-]+\.[a-z])/i;
const IDREF=/\b(acc(oun)?t|a\/c|ref(erence)?|inv(oice)?|quot(ation|e)?|cust(omer)?|do|po|so|job|file|bid)?\s*(no|nos|number|#)\s*\.?\s*[:#]\s*[a-z0-9]{0,6}\s*[a-z0-9]*[\-\/][a-z0-9\-\/]+/i;
const PHONE=/(?:\+?6?0\d{1,2}[- ]?\d{3,4}[- ]?\d{3,4}\b)/;
const REGNO=/(\bco\.?\s*(reg(istration)?\.?\s*)?no\b|\bcompany\s*(reg(istration)?\s*)?no\b|\breg(istration)?\.?\s*no\b|\b(sst|gst|tin|brn|roc)\s*(reg(istration)?\.?\s*)?(no|id|number)\b|\(\s*\d{5,12}\s*-\s*[a-z]\s*\)|\b\d{12}\s*\(\s*\d{5,7}-[a-z]\s*\))/i;
const BANK=/\b(bank(ing)?\s*(details|name|account)?|account\s*(name|no|number)|a\/c\s*(no)?|acct|swift|iban|beneficiary|maybank|cimb|public\s+bank|rhb|hong\s+leong|ambank|ocbc|uob|hsbc|standard\s+chartered|bank\s+islam|affin|alliance\s+bank)\b/i;
const ADDRESS=/\b(jalan|jln\.?|lorong|persiaran|lebuh|lebuhraya|taman|kampung|kg\.|kawasan\s+perindustrian|industrial\s+(park|estate|area)|lot\s*\d|lot\s+no\.?\s*\d+\s*,\s*block|no\.?\s*\d+[a-z]?\s*,|level\s*\d|floor|tingkat|blok|block\s+[a-z0-9]|wisma|menara|plaza|p\.?\s*o\.?\s*box)\b/i;
const POSTCODE=/\b\d{5}\b\s+[A-Z][a-z]+|\b(selangor|kuala\s+lumpur|wilayah|johor|pulau\s+pinang|penang|perak|pahang|kedah|kelantan|terengganu|melaka|malacca|negeri\s+sembilan|sabah|sarawak|labuan|perlis|putrajaya)\b\s*,?\s*(malaysia)?\s*\.?\s*$/i;
const META=/^\s*(quot(ation|e)\s*(no|ref|reference|number|#|date)\.?|our\s+ref|your\s+ref|ref(erence)?|q(uotation)?\s*no|date[d]?|issue\s+date|attn|attention|to|from|cc|customer|client|consignee|shipper|subject|re|project|job\s*(no)?|commodity|cargo(\s+details)?|cargo\s*\/\s*(equipment|containers?)|equipment\s*\/\s*(cargo|containers?)|shipment(\s+(type|details|mode))?|goods|description\s+of\s+goods|incoterms?|terms?\s+of\s+(delivery|shipment|trade)|term|pol|pod|port\s+of\s+(loading|discharge)|place\s+of\s+(receipt|delivery)|origin|destination|routing|route|vessel|voyage|carrier|etd|eta|closing|cut\s*-?\s*off|si\s+cut\s*-?\s*off|transit(\s+time)?|frequency|service|weight|gross\s*weight|g\.?\s*w\.?|nett?\s*weight|volume|measurement|dimensions?|cbm|no\.?\s*of\s*(packages|pkgs|cases|crates)|packages?|packing|quantity\s+of\s+cargo|container\s+(type|size|required|needed)|containers?\s+required|no\.?\s*of\s+containers?|equipment|validity|valid\s+(until|till|thru|through|to|from)|prepared\s+by|requested\s+by|request\s+by|sales\s*(person|rep)?|pic|contact\s+person)\b\s*[:\-–]/i;
const GREETING=/^\s*(dear|hi|hello|good\s+(morning|afternoon|day)|thank(s| you)|regards|best\s+regards|warm\s+regards|kind\s+regards|yours\s+(faithfully|sincerely|truly)|sincerely|we\s+(are\s+pleased|look\s+forward|trust)|please\s+(find|note|contact|do\s+not)|kindly|should\s+you|feel\s+free|for\s+and\s+on\s+behalf|authori[sz]ed\s+signature|signature|e\.?\s*&\s*o\.?\s*e|this\s+is\s+a\s+computer)/i;
const TERMS_HEAD=/^\s*(terms?(\s*(&|and)\s*conditions?)?|t\s*&\s*c'?s?|conditions?|remarks?|remark[a-z]|notes?|important(\s+notes?)?|disclaimer|general\s+terms|payment(\s+terms)?|validity)\s*[:.]?\s*$/i;
const SENTENCE=/\b(shall|will\s+be|unless\s+(otherwise\s+)?(stated|specified|mentioned|agreed)|are\s+subject|is\s+subject|subject\s+to|liable|liability|responsib|valid\s+for|validity|we\s+(are|will|shall|do)|our\s+(rates|quotation|company)|please|kindly|thereafter|as\s+per\s+carrier|payment|invoice\s+date|working\s+days|not\s+be\s+held|accept|any\s+additional|where\s+applicable)\b/i;
const TOTAL=/^\s*(?:[a-z0-9]{1,3}[.)]\s*)?(sub\s*-?\s*total|grand\s*total|nett?\s*total|total(\s+[a-z()&/\- ]{0,40})?|amount\s+(due|payable)|balance\s+due|sum\b)\s*(\(([a-z]{2,3})\))?\s*[:=\-–]?/i;
const TAX=/\b(sst|gst|vat|service\s+tax|sales\s+tax)\b/i;
const EXCLUDED=/\b(not\s+included|exclud(ed|ing|es)|exclusions?|collect(\s+at|\s+basis)?|by\s+(customer|consignee|shipper|client)|(customer|consignee|shipper)'?s?\s+(account|cost)|for\s+(your|consignee|customer)\s+account|outside\s+(our\s+)?scope|not\s+covered)\b/i;
const OPTIONAL=/\b(optional|if\s+(require[ds]?|required|needed|any|applicable|necessary|wooden\s+packing|requested|incur(red|s)?)|only\s+(incur(red)?|appl(y|ies)|charged)\s+(when|if)|when\s+applicable|where\s+(applicable|required)|upon\s+request|on\s+request|additional\s+charges?|ancillary|accessorial|extra\s+charges?)\b/i;
const SECTION_WORD=/\b(origin|export|pol|loading|destination|import|pod|discharge|ocean|sea|freight|air|local|port|terminal|customs|clearance|forwarding|transport(ation)?|haulage|trucking|inland|land|delivery|documentation|documents?|surcharges?|charges|fees|rates?|optional|additional|other|ancillary|accessorial|warehouse|storage|crane|lifting|exclusions?|inclusions?|services?|cost|costs|summary)\b/i;
const STATUS_WORDS=[['included',/^\s*(incl(\.|uded|usive)?|inclusive|waived|free(\s+of\s+charge)?|foc|n\s*\/\s*c|no\s+charge|nil)\s*$/i],
  ['at-cost',/^\s*(at\s*cost|as\s+per\s+(actual|receipt|invoice)|actual(\s+cost)?|cost\s+plus|reimburs\w*|as\s+charged)\s*$/i],
  ['tba',/^\s*(tba|tbc|tbd|to\s+be\s+(advised|confirmed)|on\s+application|poa|subject\s+to\s+.*)\s*$/i],
  ['excluded',/^\s*(excl(\.|uded|usive)?|not\s+included|n\/?a|by\s+(customer|consignee)|collect)\s*$/i]];
const EQUIP_HEAD=/^(?:per\s+)?(?:(20|40|45)\s*'?\s*(?:ft|feet|footer)?\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|rh|dg|gpdg|hcdg|std|st)?|lcl|cbm|w\s*\/\s*m|rt|m3|m³)\s*(?:\((usd|myr|rm|sgd)\))?$/i;
const TRUCK_HEAD=/^(?:(\d{1,2}(?:\.\d)?)\s*(?:ton(?:ne)?s?|t|mt)\b(?:\s*(?:lorry|truck))?|(prime\s+mover|low\s*-?\s*loader|trailer|\d{2}\s*ft\s+trailer|flat\s*-?\s*bed|tail\s*-?\s*gate(?:\s+truck)?|lorry|truck|crane\s+\d+\s*t(?:on)?))$/i;
const DESC_HEAD=/^(description|desc\.?|item(s|\s+description)?|particulars?|charges?(\s+description)?|fees?(\s+description)?|services?|details?|scope(\s+of\s+(work|service))?|activity|cost\s+item|nature\s+of\s+charges?)$/i;
const RATE_HEAD=/^(unit\s*(price|rate|cost)|(price|rate|cost)\s*\/\s*unit|price\s+per\s+unit|rate|price|cost(\s+per\s+(uom|unit))?|charges?\s*\((rm|myr|usd)\)|amount\s*per\s*unit|tariff|selling\s+rate|our\s+rate|(rm|myr|usd|sgd)(\s*\/\s*unit)?)$/i;
const TOTAL_HEAD=/^(amount|amt\.?|total(\s+(amount|charges?))?|line\s+total|sub\s*-?\s*total|sub\s*-?\s*amount|nett?|net\s+amount|extended|total\s*\((rm|myr|usd)\)|est(?:imated|\.)?\s+(?:charges?|amount|cost|total)(?:\s+(?:based\s+on|for|@)\b.{0,30})?)$/i;   // V1C22: 'EST CHARGES BASED ON MIN 1M3'
const QTY_HEAD=/^(qty|quantity|q'?ty|no\.?\s*of\s*(units?|containers?|trips?)|nos\.?|[o0qa]?t[yv]|q[il1|]?ty|oty|qly|gty|aty|qiy|[qo0][a-z1|]?y)$/i;   // 1C27: also as OCR reads it ("ty", "Oty", "Qly")
const UOM_HEAD=/^(uom|unit|units|per|basis|unit\s+of\s+measure(ment)?|charge\s+basis|billing\s+unit|rate\s+basis)$/i;
const TAX_HEAD=/^((sst|gst|vat|service)\s*(tax)?(\s*(amount|amt))?|tax(\s*(amount|amt|code|rate|%))?|.{0,8}\btax|disc(ount)?\.?|total\s*(incl|inc|with|after)\.?\s*.{0,12}|amount\s*(incl|inc)\.?\s*.{0,12})$/i;
const MIN_HEAD=/^min(imum)?\.?(\s+(charges?|amount|rate))?$/i;
const MINUOM_HEAD=/^min(imum)?\.?\s+(unit|uom)$/i;
const CUR_HEAD=/^(currency|curr\.?|ccy)$/i;
const REMARK_HEAD=/^(remarks?|notes?|comments?|condition|conditions)$/i;
const OWN_CO=/\bboiler\s*mech\b|\bBSB\b/i;
const NOTE_LINE=/^\s*(?:[-•]\s*)?(min(imum)?\.?\s*(charges?)?\s*[:\-]?\s*(rm|myr|usd|sgd)?\s*[\d,.]+|thereafter|subsequent(ly)?\b|each\s+additional|additional\s+\d|next\s+\d)/i;
const AFTER_FREE=/\bfree\s+time\b|\bthereafter\b|\bafter\s+(the\s+)?(free|first|\d+\s*(days?|hours?|hrs?))\b|\bper\s+(day|hour)\b.*\bafter\b|\b(detention|demurrage|storage)\b.*(\bper\s+day\b|\/\s*day\b)/i;
const STAR_NOTE=/^\s*\*{1,3}\s*\S/;
const OPTION_TOTAL=/\+\s*(sst|gst|tax)\b[^=]*=/i;
const DOTS=/^[.\-_·•=~ ]{3,}$/;
const MARKER=/^\s*(?:\(?\d{1,3}[.)]|\(?[a-h][.)]|[ivx]{1,4}[.)]|[-•*·–])\s+/i;

/* ───── helpers ───── */
const clean=s=>String(s??'').replace(/\s+/g,' ').trim();
const words=s=>clean(s).split(' ').filter(Boolean).length;
const hasLetters=s=>/[a-zÀ-ɏ]{2}/i.test(String(s||''));
const descOk=d=>hasLetters(d)||!!(root.BMQuoteAligner&&root.BMQuoteAligner.family(d));
const curOf=s=>{const m=/\b(usd|us\$|myr|rm|sgd|s\$|eur|cny|rmb)\b|(\$)/i.exec(String(s||''));if(!m)return '';const t=(m[1]||m[2]).toLowerCase();return {usd:'USD','us$':'USD',$:'USD',myr:'MYR',rm:'MYR',sgd:'SGD','s$':'SGD',eur:'EUR',cny:'CNY',rmb:'CNY'}[t]||''};
const eqCode=t=>{const m=EQUIP_HEAD.exec(clean(t).replace(/^per\s+/i,''));if(!m)return '';if(m[1]){let k=(m[2]||'').toUpperCase();if(!k||k==='FT'||k==='STD'||k==='ST'||k==='DC'||k==='DV')k='GP';if(k==='HQ')k='HC';if(k==='GPDG')k='GPDG';return m[1]+k}const u=A().normUom(t.replace(/\((usd|myr|rm|sgd)\)/i,''));return u};
const CONTAINERISH=/\b(container|cntr|ctr|box|unit|equipment|teu|feu|20|40|45)\b/i;
function statusOf(t){t=clean(t);for(const [k,re] of STATUS_WORDS)if(re.test(t))return k;return ''}
/** Numbers in a text that can be prices; drops quantities, sizes, dates, codes, percentages, phone-like numbers. */
function prices(text){const s=' '+String(text||'')+' ';const out=[];
  for(const a of A().amounts(s)){
    const before=s.slice(Math.max(0,a.start-3),a.start),after=s.slice(a.end,a.end+6);
    if(/^\s*%/.test(after))continue;                                    // 8%
    if(/^:\d{2}/.test(after)||/\d:$/.test(before))continue;           // 12:00 noon
    {const nt=a.text.replace(/^[^\d]*/,'');if(/^\d{1,2}\.\d{2}$/.test(nt)&&/^\.\d{2}(\d{2})?(?![\d.])/.test(after)||/^\d{2}\.\d{2}$/.test(nt)&&/(^|[^\d.])\d{1,2}\.$/.test(before))continue;}   // 1C33: a date 12.09.26 is not RM 12.09
    if(!a.currency&&!/[.,]\d{2}$/.test(a.text)&&/\b(ref|no|page|item|line|rev)\.?\s*$/i.test(s.slice(Math.max(0,a.start-9),a.start)))continue;   // 1C33: "Ref 2 :"
    if(/^-\s*[a-z]/i.test(after)||/[a-z]-$/i.test(before))continue;     // 3-axle
    if(!a.currency&&/^\s*[a-z]/i.test(after)&&!/^\s*(per|\/|each|ea\b|only|nett?|net|lump|ls\b|x\b)/i.test(after)&&!/^\s*(rm|myr|usd|sgd)/i.test(after))continue; // 2 riggers, 25 tons
    if(!a.currency&&/\d{4,}/.test(String(a.value))&&!/[.,]/.test(a.text)&&/^(19|20)\d\d$/.test(String(a.value)))continue; // a year
    if(!a.currency&&/^\d{7,}$/.test(a.text.replace(/\s/g,'')))continue;  // account / phone number
    out.push({...a,start:Math.max(0,a.start-1),end:Math.max(0,a.end-1)})}
  return out}
function looksPrice(t){t=clean(t);if(!t)return false;if(statusOf(t))return true;const p=prices(t);return p.length>0&&!hasLetters(t.replace(/\b(rm|myr|usd|sgd|eur|us\$|s\$)(?=\s*\d|\b)/ig,'').replace(/\b(per|\/)\s*\S+/ig,''))}
function uomFrom(text){const s=String(text||'');const out=[];
  // V1C22: 'RM 270/M3/TON' = per W/M (cubic metre or tonne, whichever is more); 'RM 3/M3' = per CBM
  if(/\/\s*(?:m3|m³|cbm)\s*\/\s*(?:ton|tonne|mt|t)\b|\/\s*(?:ton|mt)\s*\/\s*(?:m3|cbm)\b|\bper\s+(?:m3|cbm)\s+or\s+(?:ton|mt)\b/i.test(s))return 'W/M';
  if(/\/\s*(?:m3|m³)(?![a-z0-9])/i.test(s))return 'CBM';const re=/(?:\/|\bper\b|\beach\b|\bp\/)\s*(\d{2}\s*'?\s*(?:ft\b\s*)?(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)?|[a-z][a-z\/ ]{0,14}?)(?=$|[\s,;).]|\s+(?:per|after|for|x|min))/gi;let m;
  while((m=re.exec(s))){const t=clean(m[1]).replace(/\s+(after|for|min|minimum|max|x).*$/i,'');if(!t)continue;let u=eqCode(t)||A().normUom(t);if(/^(the|first|each|every|a|an)$/i.test(t))continue;if(u.length>14)continue;if(!out.includes(u))out.push(u)}
  if(out.length)return out.join('/');return A().findUom?'':''}

/* ───── normalise input into pages → lines → cells ───── */
function fromText(text){const lines=String(text||'').replace(/\r/g,'').split('\n').map((l,i)=>{const parts=l.includes('\t')?l.split('\t'):l.trim().split(/\s{3,}/);let x=0;
    const cells=parts.map((t,j)=>({t:clean(t),x0:l.includes('\t')?j*10:(x+=1,j*10),x1:(l.includes('\t')?j*10:j*10)+9})).filter(c=>c.t);return {y:i,cells}});
  return [{page:1,lines,text:true}]}
function prepPages(pages){return (pages||[]).map(p=>({page:p.page||1,sheet:p.sheet||'',ocr:!!p.ocr,lines:(p.lines||[]).map(l=>({y:l.y,cells:(l.cells||[]).map(c=>({t:clean(c.t),x0:+c.x0||0,x1:+c.x1||0})).filter(c=>c.t&&!DOTS.test(c.t))})).filter(l=>l.cells.length)}))}

/* ───── header rows (tables) ───── */
function readHeader(cells){
  // V1C22: a row with an amount in it ('RM80/BL', 'RM80.00') is a fee, never a header — '/BL' is not a container column
  if(cells.some(c=>A().amounts(' '+c.t+' ').some(a=>a.currency||/[.,]\d{2}$/.test(a.text))))return null;
  const roles=cells.map(c=>{const t=clean(c.t).replace(/^[_‘’'"`~|.,]+/,'').replace(/[:*.,_]+$/,'').replace(/\s*[\[(](rm|myr|usd|sgd|eur)[\])]\s*$/i,'').replace(/^(amount|price|rate|total|cost)\s*[\[(][^\])]{1,5}[\])]?$/i,'$1').replace(/^[il|1]no\.?$/i,'No').trim(),tc=curOf(c.t);if(/^(item\s*code|stock\s*code|code|part\s*(no|number)|sku)$/i.test(t))return {k:'code'};if(/^items?$/i.test(t)&&cells.some(o=>/^(description|desc\.?|particulars?)$/i.test(clean(o.t).replace(/[:*.,_]+$/,''))))return {k:'no'};if(DESC_HEAD.test(t))return {k:'desc'};{const tm=TRUCK_HEAD.exec(t);if(tm)return {k:'eq',truck:true,eq:tm[1]?tm[1]+'T':clean(tm[2]).toUpperCase(),cur:tc}}const e=EQUIP_HEAD.test(t)?eqCode(t):'';if(e)return {k:'eq',eq:e,cur:tc};
    if(UOM_HEAD.test(t))return {k:'uom'};if(QTY_HEAD.test(t))return {k:'qty'};if(TOTAL_HEAD.test(t))return {k:'total',cur:tc};if(RATE_HEAD.test(t))return {k:'rate',cur:tc};if(CUR_HEAD.test(t))return {k:'cur'};if(MINUOM_HEAD.test(t))return {k:'minuom'};if(MIN_HEAD.test(t))return {k:'min'};if(TAX_HEAD.test(t))return {k:'tax'};if(REMARK_HEAD.test(t))return {k:'remark'};
    if(/^(no\.?|#|s\/?n|item\s*no\.?)$/i.test(t))return {k:'no'};return {k:'?'}});
  const priceCols=roles.filter(r=>['eq','rate','total'].includes(r.k)).length;const known=roles.filter(r=>r.k!=='?').length;   // 1C33: 'code' counts as known
  const hasDesc=roles.some(r=>r.k==='desc');
  if(!priceCols||known<2||(known<cells.length*.6&&!(hasDesc&&known>=3&&roles.filter(r=>r.k==='?').every((r,i)=>clean(cells[roles.indexOf(r)].t).length<=14))))return null;
  if(!roles.some(r=>r.k==='desc')){const i=roles.findIndex(r=>r.k==='?');
    // 1C27: the "Description" heading itself was not read — the description column is the space before the first number column
    if(i<0||i>1){const first=roles.findIndex(r=>r.k!=='no');const prevX=first>0?cells[first-1].x1:0;
      if(first<0||first>1||cells[first].x0-prevX<60||!roles.some(r=>['rate','total','eq'].includes(r.k)))return null;
      const out=cells.map((c,j)=>({...roles[j],x0:c.x0,x1:c.x1,cx:(c.x0+c.x1)/2,label:c.t}));
      const d={k:'desc',x0:prevX+4,x1:cells[first].x0-6,label:'(description)'};d.cx=(d.x0+d.x1)/2;out.splice(first,0,d);return out}
    roles[i]={k:'desc'}}
  // "Amount | Subtotal": the first amount column is the rate; "Amt | Unit" (no Qty): the amount is per unit
  if(!roles.some(r=>r.k==='rate')){const tot=roles.filter(r=>r.k==='total');
    if(tot.length>=2)tot[0].k='rate';else if(tot.length===1&&roles.some(r=>r.k==='uom'||r.k==='minuom')&&!roles.some(r=>r.k==='qty'))tot[0].k='rate'}
  return cells.map((c,i)=>({...roles[i],x0:c.x0,x1:c.x1,cx:(c.x0+c.x1)/2,label:c.t}))}
function colFor(head,c){let best=null,bo=-1;const cx=(c.x0+c.x1)/2;
  for(const h of head){const o=Math.min(c.x1,h.x1)-Math.max(c.x0,h.x0);if(o>bo){bo=o;best=h}}
  if(bo>0)return best;let bd=Infinity;for(const h of head){const d=Math.min(Math.abs(cx-h.cx),Math.abs(c.x1-h.x1),Math.abs(c.x0-h.x0));if(d<bd){bd=d;best=h}}return best}

// V1A: the start of an earlier e-mail quoted under a reply
function replyStart(p,l,text){
  if(/^-{2,}\s*original\s+message\s*-{2,}$/i.test(text)||/^on\s.{6,160}\bwrote:\s*$/i.test(text)||/^_{8,}$/.test(text))return true;
  if(!/^from:\s/i.test(text))return false;const i=p.lines.indexOf(l);
  return p.lines.slice(i+1,i+4).some(n=>/^\s*(sent|date):\s/i.test(n.cells.map(c=>c.t).join(' ')))}
/* ───── main ───── */
function parse(input,opts){opts=opts||{};
  const pages=prepPages(input&&input.pages?input.pages:typeof input==='string'?fromText(input):input);
  const lines=[],ignored=[],totals=[],meta={};let furnitureCount=0;
  // repeated letterhead / footer lines on several pages
  const seen=new Map();if(pages.length>1)for(const p of pages){const set=new Set(p.lines.map(l=>clean(l.cells.map(c=>c.t).join(' ')).toLowerCase().replace(/\d+/g,'#')));for(const k of set)seen.set(k,(seen.get(k)||0)+1)}
  const repeated=k=>pages.length>1&&(seen.get(k)||0)>=Math.max(2,Math.ceil(pages.length*.5));
  // document currency: the most common explicit currency
  const curCount={};for(const p of pages)for(const l of p.lines)for(const a of A().amounts(' '+l.cells.map(c=>c.t).join(' ')+' '))if(a.currency)curCount[a.currency]=(curCount[a.currency]||0)+1;
  const topCur=Object.entries(curCount).sort((a,b)=>b[1]-a[1])[0];const docCur=!curCount.MYR&&topCur&&topCur[1]>=3?topCur[0]:'MYR';foreignDoc=Object.keys(curCount).some(c=>c!=='MYR');
  let quoted=false,section={name:'',cur:'',excluded:false,optional:false,terms:false},head=null,pending=null,last=null,totalBlock=false,parent=null;const taxes=[];
  // supplier: the first company-style name in the letterhead (page 1 top, or a repeated header line)
  const CO=/\b(sdn\.?\s*bhd|bhd|berhad|pte\.?\s*ltd|co\.?,?\s*ltd|limited|llc|inc\.?|logistics|shipping|freight|forwarding|transport|express|agency|lines?)\b/i;
  // 1D32: a line of the quotation is not its supplier ("Freight surcharge RM 90 / cntr x 2", "Ocean freight")
  const isPrice=t=>/\b(?:rm|myr|usd|us\$|sgd|eur)\s*\d|\d\s*(?:\/|per\b)|\bper\s+(?:cbm|container|cntr|trip|set|b\/?l|kg|ton)\b/i.test(t)||!/\b(?:sdn|bhd|ltd|llc|inc|co)\b/i.test(t)&&!!A().family(t)&&/^(?:\W*(?:ocean|sea|air|inland|local|land|road|basic|freight|transport\w*|surcharges?|charges?|fees?|cost|shipping|line|agency|rates?|and|&))+\W*$/i.test(t);
  const coGuess=[],coSig=[];for(const p of pages)for(const l of p.lines){const t=clean(l.cells.map(c=>c.t).join(' ').replace(/\s*\(\s*[\d-]+[a-z]?\s*-?\s*[a-z]?\s*\)\s*$/i,''));if(t&&l.cells.length===1&&CO.test(t)&&!/\b(quot(ation|e)|invoice|rates?|tariff)\b/i.test(t)&&t.split(' ').length<=8&&!/[:@|]|\d/.test(t)&&upperRatio(t)>=.6)coSig.push(t.slice(0,80))}
  for(const p of pages.slice(0,1))for(const l of p.lines.slice(0,8)){const t=clean(l.cells.map(c=>c.t).join(' '));if(t&&CO.test(t)&&!/\b(quot(ation|e)|invoice|rates?|tariff)\b/i.test(t)&&t.split(' ').length<=9&&!/[:@]|\d{3}/.test(t)&&!/^(to|attn|attention|customer|bill to)\b/i.test(t)&&!isPrice(t))coGuess.push(t.replace(/\s*\([^)]*\)\s*$/,'').slice(0,80))}
  const ign=(p,l,text,reason)=>{if(/\d/.test(text))ignored.push({page:p.page,text:text.slice(0,240),reason})};
  for(const p of pages){pending=null;last=null;
    for(const l of p.lines){const text=clean(l.cells.map(c=>c.t).join(' '));if(!text)continue;
      const key=text.toLowerCase().replace(/\d+/g,'#');
      // V1A: an earlier e-mail quoted under the reply ("-----Original Message-----", "On … wrote:", "From: … Sent: …") is not this quote
      if(quoted){ign(p,l,text,'Earlier e-mail in the thread — not part of this quote');continue}
      if(lines.length&&replyStart(p,l,text)){quoted=true;ignored.push({page:p.page,text:text.slice(0,240),reason:'Earlier e-mail in the thread — not part of this quote'});continue}
      // a header row starts a table (1C27: also when it is printed again at the top of every page)
      const h=readHeader(l.cells);if(h){head=h;pending=null;last=null;continue}
      if(FURNITURE.test(text)||repeated(key)){furnitureCount++;continue}
      // meta (kept for the reviewer, never a fee)
      const mm=/^\s*([a-z][a-z .\/]{1,30}?)\s*[:\-–]\s*(.+)$/i.exec(l.cells[0].t);
      if(META.test(text)&&!(head&&l.cells.length>1&&l.cells.slice(1).some(c=>looksPrice(c.t)))){
        if(mm){const k=mm[1].toLowerCase().trim(),v=clean(mm[2]);
          if(/quot|ref/.test(k)&&!meta.ref)meta.ref=v.slice(0,60);else if(/^date/.test(k)&&!meta.date)meta.date=v.slice(0,30);else if(/valid/.test(k))meta.validity=v.slice(0,60);
          else if(/^(cargo|equipment|container)/.test(k))meta.cargo=v.slice(0,80);else if(/\d\s*x\s*(20|40|45)/i.test(v)&&!meta.cargo)meta.cargo=(v.match(/\d{1,3}\s*[x×]\s*(?:20|40|45)\s*'?\s*(?:ft)?\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf)?/gi)||[v]).join(' + ').slice(0,80);else if(/^(pol|port of loading|origin)/.test(k))meta.pol=v.slice(0,60);else if(/^(pod|port of discharge|destination)/.test(k))meta.pod=v.slice(0,60);
          else if(/^(attn|attention|to|customer|client)$/.test(k))meta.to=v.slice(0,60);else if(/^(supplier|company)$/.test(k))meta.supplier=v.slice(0,80);else if(k==='from'&&!meta.fromName)meta.fromName=v.replace(/<[^>]*>|\S+@\S+/g,'').trim().slice(0,80);}
        for(const c of l.cells.slice(1)){const m2=/^\s*([a-z][a-z .\/]{1,30}?)\s*[:\-–]\s*(.+)$/i.exec(c.t);if(m2&&/^(pod|port of discharge|destination)/i.test(m2[1]))meta.pod=clean(m2[2]).slice(0,60)}
        ign(p,l,text,'Quotation details (reference, date, cargo, validity…)');continue}
      {const rf=/^\s*(?:ref(?:erence)?|our\s+ref|quotation\s+no)\.?\s+([A-Z0-9][\w\/-]{4,})/i.exec(text);if(rf&&!prices(text).some(a=>a.currency)){meta.ref=meta.ref||rf[1].slice(0,40);ign(p,l,text,'Quotation details (reference, date, cargo, validity…)');continue}}
      if(/^\s*(chargeable|round(ed)?\s*up|actual)\s+(cbm|weight|volume|w\s*\/\s*m|m3)\b/i.test(text)){ign(p,l,text,'Shipment details (weight / volume)');continue}
      if(CONTACT.test(text)||REGNO.test(text)||BANK.test(text)||(PHONE.test(text)&&!prices(text.replace(PHONE,' ')).some(a=>a.currency))){ign(p,l,text,'Contact, company or bank details');continue}
      // V1C: "Acct No.: 809-321", "Ref #: Q-2211" — a reference number, not a fee (unless the words are a known fee)
      if(IDREF.test(text)&&!A().family(text.replace(IDREF,' '))&&!prices(text).some(a=>a.currency)){ign(p,l,text,'Reference number');continue}
      if((ADDRESS.test(text)||POSTCODE.test(text))&&pending&&pending.page===p.page&&A().family(pending.text)&&prices(text).some(a=>/[.,]\d{2}$/.test(a.text))){
        const addr=clean(l.cells[0].t);const row=head?tableRow(p,{y:l.y,cells:[{t:pending.text,x0:l.cells[0].x0,x1:l.cells[0].x1},...l.cells.slice(1)]},head,section,docCur,meta):null;
        const it=row&&row.lines?row.lines:textItem(p,pending.text+' '+text.slice(addr.length),section,docCur,meta);
        if(it&&it.length){for(const x of it){x.description=clean(pending.text.replace(/[:,]\s*$/,''));x.family=A().family(x.description);x.warnings.push('Address: '+addr.replace(/,\s*$/,'').slice(0,60));score(x)}lines.push(...it);last={...it[0],group:it,fromTable:!!row,y:l.y};pending=null;continue}}
      // 1C23: "Destination Charges (MYR) - Labuan" ends in a state name but is a section bar, not an address
      if((ADDRESS.test(text)||POSTCODE.test(text))&&!A().family(text)&&!prices(text).some(a=>a.currency)&&!/\(\s*(usd|myr|rm|sgd)\b|\bcharges?\b/i.test(text)){ign(p,l,text,'Address');continue}
      if(GREETING.test(text)){ign(p,l,text,'Greeting / signature');continue}
      if(TAX.test(text)&&/%/.test(text)&&words(text.replace(SUBNUM,'').replace(MARKER,'').replace(/\b(for\s+)?(the\s+)?(above|all|these)\s+(items?|charges?|services?|fees?)\b/i,'').replace(/[\d.,%]+|rm|myr|[\-–]/gi,''))<=4){const pr=prices(text.replace(/\d+(\.\d+)?\s*%/g,' '));if(pr.length){const pc=/(\d+(?:\.\d+)?)\s*%/.exec(text);taxes.push({page:p.page,amount:pr[pr.length-1].value,percent:pc?Number(pc[1]):null,currency:pr[pr.length-1].currency||section.cur||docCur,label:clean(text).slice(0,40)})}ign(p,l,text,'Tax line (SST) — not a fee');continue}
      // "Min 80.00/BL", "Thereafter 10 CBM 10/CBM", "**Valid …" under a fee: a note on that fee, not another fee
      if((NOTE_LINE.test(text)||STAR_NOTE.test(text)&&!prices(text).some(a=>a.value>=1&&/[.,]\d{2}/.test(a.text)))&&last&&last.group&&last.page===p.page&&words(text)<=12){for(const x of last.group)x.warnings.push('Supplier’s note: '+text.replace(/^\s*\*+\s*/,'').slice(0,70));ign(p,l,text,'Note on the fee above');continue}
      // "Total" on its own line, then one total per option ("1. Normal truck – MYR 1,302 + SST = MYR 1,380.12")
      if(/^\s*(grand\s+)?total\s*[:\-]?\s*$/i.test(text)){totalBlock=true;pending=null;last=null;continue}
      if(totalBlock||OPTION_TOTAL.test(text)){const tb=text.replace(MARKER,'').replace(/\d+(\.\d+)?\s*%/g,' ');const am=prices(tb);if(am.length){const lab=clean(tb.slice(0,Math.max(0,am[0].start)).replace(/[\-–:=]+\s*(rm|myr|usd)?\s*$/i,''));
          for(const a of am)totals.push({page:p.page,label:(lab||'Total').slice(0,80),value:a.value,currency:a.currency||section.cur||docCur,option:true});
          ign(p,l,text,'Total for one option — used only to check the fees add up');last=null;continue}
        if(!hasLetters(text))continue;totalBlock=false}
      if(TERMS_HEAD.test(text)){section={...section,name:clean(text.replace(/[:.]$/,'')),terms:true};head=null;continue}
      const body=text.replace(MARKER,'');
      // totals: kept for the cross-check
      const tm=TOTAL.exec(text)||(!A().family(text.replace(TOTAL_ANY,' '))&&TOTAL_ANY.exec(text));
      // 1C33: "MYR ONE THOUSAND … ONLY.  Total (MYR) 1,234.56" — the amount in words is not a fee; a total on the line is a total
      if(/\b(thousand|hundred|million)\b/i.test(text)&&/\bonly\b/i.test(text)&&!/\d[\d,]*\.\d{2}.*\bonly\b/i.test(text)){const tt=/\btotal\b[^0-9]*?(?:\(\s*([a-z]{3})\s*\))?[^0-9]*([\d,]+\.\d{2})/i.exec(text);
        if(tt)totals.push({page:p.page,label:'Total',value:Number(tt[2].replace(/,/g,'')),currency:curOf(tt[1]||'')||section.cur||docCur});ign(p,l,text,'Amount in words');last=null;continue}
      // 1C33: "TOTAL SST 6% (APPLY ON ITEM 3&4 ONLY)  RM12.00" is the tax, not a total (and "3&4" is not RM 4)
      if(tm&&TAX.test(text)&&!/\b(after|before|excl(uding|usive)?|without|incl(uding|usive)?|with|plus|\+)\s*(sst|gst|tax)|\b(sst|gst|tax)\s*(incl|excl)/i.test(text)){const pr=prices(text.replace(/\d+(\.\d+)?\s*%/g,' ').replace(/\([^)]*\)/g,' '));
        if(pr.length){const pc=/(\d+(?:\.\d+)?)\s*%/.exec(text);taxes.push({page:p.page,amount:pr[pr.length-1].value,percent:pc?Number(pc[1]):null,currency:pr[pr.length-1].currency||section.cur||docCur,label:clean(text).slice(0,40)});ign(p,l,text,'Tax line (SST) — not a fee');last=null;continue}}
      if(tm&&!/^\s*total\s+(handling|transport|logistics)\b/i.test(text)){const am=prices(text.replace(/\(\s*\d{1,4}\s*\)/g,' '));if(am.length){for(const a of am)totals.push({page:p.page,label:clean(text.slice(0,a.start).replace(/\(\s*\d{1,4}\s*\)/g,' ').replace(/[\d.,\s|]+$/,'')).replace(/^[|\s]+/,'').replace(/^notes?\s*:\s*/i,'').replace(/\(\s*$/,'').replace(/[:=\-–]+$/,'').slice(0,80),value:a.value,currency:a.currency||curOf(tm[0])||section.cur||docCur})}
        ign(p,l,text,'Total line — used only to check the fees add up');last=null;continue}
      // "USD 3 X EX.RATE 4.25" under a fee: the supplier's own conversion, not another fee
      if(/\b(ex\.?\s*rate|exch(ange)?\.?\s*rate|rate\s+of\s+exchange|roe)\b/i.test(text)&&words(text)<=10){if(last&&last.group)for(const x of last.group)x.warnings.push('Supplier’s note: '+text.slice(0,60));ign(p,l,text,'Exchange-rate note under the line above');continue}
      // section heading
      const nums=prices(body);
      const letters=body.replace(/\([^)]*\)/g,'').replace(/[^a-z]/gi,''),upper=letters?letters.replace(/[^A-Z]/g,'').length/letters.length:0;
      // 1C28: "Transportation to:" / "Delivery from:" is a charge whose place follows on the next lines, not a section bar
      const headingLike=words(text)<=12&&!nums.length&&!statusOf(body)&&!/\b(incl(uded|usive)?|at\s*cost|tba|tbc|foc|waived)\s*$/i.test(body)&&!/\b(to|from|at|via)\s*:\s*$/i.test(text)&&(upper>=.7&&letters.length>=3||/:$/.test(text)&&words(text)<=8||/[.;]$/.test(text)&&words(text)<=4&&/\b(charges|fees|costs?)[.;]$/i.test(text)&&!SENTENCE.test(text)||/^(section|part)\b/i.test(text)||/^\(?[A-H]\)\s+[A-Z]/.test(text))&&SECTION_WORD.test(text);
      const curHead=/\(\s*(usd|myr|rm|sgd)\b\s*\)?|\bin\s+(usd|myr|rm|sgd)\b|\b(usd|myr|sgd)\s+charges\b/i.exec(text)
        // 1C23: a coloured section bar read half-way ("Changes (iviiR)- Sibu", "Destination Charges (MVR)"): a short line
        // with no amount, a bracketed currency-like word and a "Charges"-like word or a trailing "- Town"
        ||(!nums.length&&words(text)<=8&&/\(\s*[a-z]{2,5}\s*\)/i.test(text)&&/\b(char|chan|chg)\w*\b|\)\s*-\s*[A-Z][a-z]/i.test(text)?/\(MYR\)/.exec('(MYR)'):null);
      if((headingLike&&!(section.terms&&text!==text.toUpperCase()&&!/^\(?[A-H]\)\s/.test(text)))||(!nums.length&&curHead&&words(text)<=8&&!section.terms)){section={name:clean(text.replace(/[:.]$/,'').replace(/[\s|\][]+$/,'')).slice(0,80),cur:curHead?curOf(curHead[0]):'',excluded:EXCLUDED.test(text),optional:OPTIONAL.test(text),terms:false};pending=null;last=null;parent=null;continue}
      // ── a table row
      const aligned=head&&l.cells.length>=2&&l.cells.some(c=>{const h=colFor(head,c);return h&&['eq','rate','total','uom','remark','qty'].includes(h.k)&&Math.min(c.x1,h.x1)-Math.max(c.x0,h.x0)>-2});
      if(head&&(aligned||(l.cells.length===1&&!prices(text).length&&last&&last.fromTable&&words(text)<=8))){const row=tableRow(p,l,head,section,docCur,meta);
        if(row==='tax'){ign(p,l,text,'Tax line (SST) — not a fee');continue}
        if(row==='desc-only'){// wrapped description inside a table
          const under=last&&last.x0!=null&&Math.abs(l.cells[0].x0-last.x0)<=8&&last.gap&&l.y-last.y<last.gap*.9;
          if(SENTENCE.test(text)||TAX.test(text)||/\b(above|below)\s+(items?|rates?|charges?)\b/i.test(text)){ign(p,l,text,'Note, not a fee');continue}
          if(last&&last.page===p.page&&last.fromTable&&words(text)<=8&&(under||/^[a-z(&+]/.test(text)||/(\bto|\bfor|\bat|\bof|&|-|,|\+|and)$/i.test(last.description))){for(const x of last.group)x.description=clean(x.description.replace(/ · (\d{2}[A-Z]+)$/,'')+' '+text)+(x.eqTag?' · '+x.eqTag:'');continue}
          if(pending&&pending.page===p.page&&/(:|\bto)\s*$/i.test(pending.text)&&words(text)<=6){pending.text=clean(pending.text+' '+text);continue}
          pending={text,page:p.page};continue}
        if(row){if(pending&&pending.page===p.page&&row.descEmpty){for(const x of row.lines)x.description=clean(pending.text+' '+x.description)}pending=null;
          for(const x of row.lines)lines.push(x);const prevY=last&&last.fromTable&&last.page===p.page?last.y:null;
          last=row.lines[0]?{...row.lines[0],group:row.lines,fromTable:true,y:l.y,x0:(l.cells.find(c=>hasLetters(c.t)&&!/^\d{1,3}$/.test(c.t))||l.cells[0]).x0,gap:prevY!=null?l.y-prevY:(last&&last.gap)||null}:null;continue}}
      // ── free text
      // 1C27: "Marine Insurance | Subject to actual", "Storage | Subject to availability": a fee name with a status in
      // its own column is a fee line with no price, not a sentence
      const tailStatus=/^(.{3,80}?)\s*[:\-–]\s*(subject\s+to\s+(actual|availability|confirmation|receipt)|as\s+per\s+(actual|receipt)|at\s*cost|excluded|not\s+included|included|waived|tba|tbc|to\s+be\s+advised)\s*\.?$/i.exec(text);
      const statusCell=!nums.length&&words(text)<=11&&((l.cells.length>=2&&statusOf(l.cells[l.cells.length-1].t)&&A().family(l.cells.slice(0,-1).map(c=>c.t).join(' ')))||(tailStatus&&A().family(tailStatus[1])));
      if(!statusCell&&(section.terms||(words(text)>16&&SENTENCE.test(text))||(SENTENCE.test(text)&&!nums.some(a=>a.currency)))){
        if(nums.some(a=>a.currency)&&words(text)<=22){const it=textItem(p,body,section,docCur,meta);if(it){for(const x of it){x.forceOff=true;x.lowFixed=true;x.use=false;x.confidence='low';x.reasons.unshift('Written inside terms / remarks — check before using')}lines.push(...it);continue}}
        ign(p,l,text,section.terms?'Terms & conditions / remarks':'Sentence, not a priced line');continue}
      if(!statusCell&&!nums.length&&!statusOf(body.replace(/^.*[:\-–]\s*/,''))&&!/\b(incl(uded|usive)?|at\s*cost|tba|tbc|excluded|foc|waived|subject\s+to\s+actual)\b/i.test(body)){
        // a description waiting for its price on the next line, or the tail of the previous description
        if(last&&last.page===p.page&&words(text)<=6&&/^[a-z(&+]/.test(text)&&/[a-z]{3,}/i.test(text)&&!SENTENCE.test(text)&&!TAX.test(text)&&!/\b(above|below|items?)\b/i.test(text)&&(last.y==null||l.y-last.y<=(last.gap||30)*1.3)){for(const x of last.group)x.description=clean(x.description+' '+text);continue}
        if(pending&&pending.page===p.page&&/(:|\bto)\s*$/i.test(pending.text)&&words(body)<=6)pending.text=clean(pending.text+' '+body);
        else if(hasLetters(body)&&words(body)<=14)pending={text:body,page:p.page};
        // "4. Delivery Charges" followed by "a. Normal truck …" / "b. Tailgate truck …"
        if(/^\s*\(?\d{1,3}[.)]\s/.test(text)&&hasLetters(body)&&words(body)<=8)parent={text:clean(body.replace(/[:\-–]\s*$/,'')),page:p.page,id:(parent&&parent.id||0)+1};
        if(/\d/.test(text))ign(p,l,text,'No price on this line');continue}
      const letterItem=/^\s*\(?[a-h][.)]\s/i.test(text);
      if(/^\s*\(?\d{1,3}[.)]\s/.test(text))parent=null;
      if(letterItem&&parent&&parent.page===p.page)pending=null;
      let items=textItem(p,body,section,docCur,meta);
      const numbered=SUBNUM.test(text)&&hasLetters(items&&items[0]?items[0].descRaw:'');   // 1C33: "1.1 LCL charges" is its own item, not the end of the heading above
      if(items&&items.length&&pending&&pending.page===p.page&&!numbered&&(!hasLetters(items[0].descRaw)||words(items[0].descRaw)<=2)){for(const x of items){x.description=clean(pending.text+' '+(hasLetters(x.descRaw)?x.descRaw:''))+(x.eqTag?' · '+x.eqTag:'');x.family=A().family(x.description);score(x)}}
      else if(items&&items.length&&pending&&pending.page===p.page&&!numbered&&words(items[0].descRaw)<=3&&/^[a-z]/.test(items[0].descRaw)){for(const x of items){x.description=clean(pending.text+' '+x.descRaw)+(x.eqTag?' · '+x.eqTag:'');x.family=A().family(x.description);score(x)}}
      pending=null;
      if(items&&items.length&&letterItem&&parent&&parent.page===p.page){for(const x of items){x.description=clean(parent.text+' – '+x.description);x.altGroup=parent.id;x.family=x.family||A().family(x.description);score(x)}}
      if(items&&items.length){lines.push(...items);last={...items[0],group:items,fromTable:false};continue}
      ign(p,l,text,'Could not read a fee and price here');last=null}
  }
  // duplicates (a summary page repeating the table)
  const keyOf=x=>[A().norm(x.description),x.rate,x.uom,x.currency,x.status].join('|');const first=new Map();
  for(const x of lines){const k=keyOf(x);if(first.has(k)){x.use=false;x.forceOff=true;x.duplicate=true;x.reasons.unshift(`Same line already on page ${first.get(k).page}`)}else first.set(k,x)}
  // quantities from the cargo line ("2 x 40HC + 1 x 20GP") for container-size prices
  const mix={};String(meta.cargo||'').replace(/(\d{1,3})\s*[x×*]\s*((?:20|40|45)\s*'?\s*(?:ft)?\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)?)/gi,(m,n,t)=>{const c=eqCode(t);if(c)mix[c]=(mix[c]||0)+Number(n)});
  meta.mix=mix;
  const boxes=Object.values(mix).reduce((a,b)=>a+b,0);
  for(const x of lines){if(!x.qty&&mix[x.uom])x.qtyFromCargo=mix[x.uom];else if(!x.qty&&boxes&&/^(CNTR|CONTAINER|CTNR|BOX|UNIT)$/.test(x.uom||''))x.qtyFromCargo=boxes}
  // V1A: "Sea freight Port Klang - Kota Kinabalu 40GP: RM 3,900" — the container size is in the description
  for(const x of lines){if(x.eqTag||x.qty)continue;const m=/(?:^|\s)((?:20|40|45)\s*'?\s*(?:ft)?\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf)|(?:20|40|45)\s*'?\s*ft)\s*$/i.exec(x.descRaw||'');const c=m&&eqCode(m[1]);
    if(c&&(!x.uom||x.uom===c)){x.uom=c;x.eqTag=c;x.eqBase=clean(x.descRaw.slice(0,m.index));if(mix[c])x.qtyFromCargo=mix[c]}}
  // a container size the cargo line does not have (cargo "2 x 40HC", line "THC · 20GP") is not part of this shipment
  if(Object.keys(mix).length)for(const x of lines){const e=x.eqTag||'';if(e&&!mix[e]&&lines.some(y=>y!==x&&(x.eqBase?y.eqBase===x.eqBase:y.descRaw===x.descRaw)&&y.page===x.page&&mix[y.eqTag])){x.use=false;x.forceOff=true;x.notInCargo=true;x.reasons.unshift(`${e} is not in the quote’s cargo (${meta.cargo})`)}}
  // "Port Klang to Miri  305.00 per cbm": a route priced per CBM / container is the freight
  for(const x of lines)if(!x.family&&x.rate!=null&&/^[a-z][a-z .']{2,30}\s+to\s+[a-z][a-z .']{2,30}$/i.test(x.descRaw||x.description)&&/^(CBM|W\/M|\d{2}[A-Z]{2}|CNTR|TEU|FEU)$/.test(x.uom||'')){x.description='Ocean freight '+x.description;x.family='OCEAN_FREIGHT';score(x)}
  for(const x of lines)if(!x.family&&(x.rate!=null||x.status)&&/^[a-z][a-z .'()-]{2,40}\s+(to|-|–)\s+[a-z][a-z .'()-]{2,40}$/i.test((x.descRaw||x.description).replace(/ · .*$/,''))&&(x.truck||/^(TRIP|LOT|JOB|LORRY|TRUCK)$/.test(x.uom||'')||/\b(lorry|truck|transport|haulage|trucking)\b/i.test(x.section||''))){x.family='HAULAGE';x.description='Transport '+x.description;score(x)}
  // alternatives quoted side by side ("a. Normal truck 850 / b. Tailgate truck 1,000"): only the first is ticked
  const alts=new Map();for(const x of lines)if(x.altGroup&&(x.rate!=null||x.truck)){if(!alts.has(x.altGroup))alts.set(x.altGroup,[]);alts.get(x.altGroup).push(x)}
  for(const g of alts.values())if(g.length>1)for(const x of g.slice(1)){x.use=false;x.forceOff=true;x.alternative=true;x.reasons.unshift(x.truck?`Another truck size for the same move — tick the size you use (now: ${g[0].eqTag})`:`Alternative to “${g[0].description}” — the supplier quoted both; tick the one you use`)}
  // V1A: "RM 200 - 350 per hour": a price range — the lower figure is read, flagged for checking
  for(const x of lines){if(x.rate==null||!x.raw)continue;const m=/(?:rm|myr|usd|sgd)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:-|–|to)\s*(?:rm|myr|usd|sgd)?\s*(\d[\d,]*(?:\.\d+)?)/i.exec(x.raw);
    if(m){const a=Number(m[1].replace(/,/g,'')),b=Number(m[2].replace(/,/g,''));if(a===x.rate&&b>a&&b<a*20){x.rangeTo=b;x.confidence='low';x.warnings.unshift(`Price range ${m[1]} – ${m[2]} — the lower figure is filled in; check which applies`)}}}
  // a price with "-" in the amount column while other lines have amounts: not in the supplier's own total
  for(const x of lines)if(x.totalDash&&lines.some(y=>y!==x&&y.page===x.page&&y.total!=null)&&!x.optional&&!x.excluded){x.use=false;x.forceOff=true;x.notInTotal=true;x.reasons.unshift('Not counted in the supplier’s own total (amount shows “-”) — tick it if it applies')}
  // V1C: stray quote marks that OCR reads from a tick or a smudge next to the words ("EFC CHARGES”")
  for(const x of lines)if(x.description){const d=x.description.replace(/^[\s"“”'’`´]+|[\s"“”'’`´]+$/g,'');if(d&&d!==x.description){x.description=d;if(x.descRaw)x.descRaw=x.descRaw.replace(/^[\s"“”'’`´]+|[\s"“”'’`´]+$/g,'')}}
  // shipment facts printed on the quote: project, route, term, weight, volume, dimensions, equipment
  const facts=shipmentFacts(pages,meta,opts);
  // 1C23: a section bar whose name OCR only half read ("Changes (iviiR)- Sibu") still names the destination town of the
  // quote's own route ("…to door Lestari Palm Oil Mill Sibu Sarawak") — its charges are destination charges
  {const words=t=>String(t||'').toLowerCase().split(/[^a-z]+/).filter(w=>w.length>=4&&!/^(sarawak|sabah|malaysia|labuan|door|port|sdn|bhd|mill|palm|charges?|freight|myr)$/.test(w));
   const dst=new Set(words(facts.destination)),org=new Set(words(facts.origin));
   if(dst.size)for(const x of lines){const sec=String(x.section||'');if(!sec||/destination|origin|export|import|pod|pol/i.test(sec))continue;
     const w=words(sec);if(w.some(v=>dst.has(v)&&!org.has(v))&&!/\bto\b/i.test(sec))x.section=sec+' (Destination)'}}
  // per-CBM / W/M prices: quantity = chargeable volume (the rounded-up or minimum one when that is what the supplier totalled)
  qtyFromFacts(lines,facts,totals,taxes);
  if(facts.mode==='LCL'&&facts.equipment&&facts.equipment[0]&&facts.equipment[0].type==='CBM (LCL)'){
    // 1C23: the quantity the supplier actually charged (minimum 1 M3 for 0.37 m³ / 402 kg), not the raw cargo volume
    let q=facts.chargedWm;
    if(!q){const qs=lines.filter(x=>x.use!==false&&x.rate!=null&&x.qty>0&&MEASURE_UOM.test(String(x.uom||'').toUpperCase().replace(/\s/g,''))).map(x=>x.qty);
      if(qs.length&&qs.every(v=>v===qs[0])&&qs[0]>=(facts.wm||0)-1e-9)q=qs[0];}
    if(q)facts.equipment[0].qty=q;}
  // printed totals vs the lines
  // 1C33: rows that print "price  ex-rate | amount ex-tax | tax % | tax | amount incl. tax" (e.g. 100.00 4.50 | 900.00 |
  // 6.00 | 54.00 | 954.00): the tax goes to the tax line, and a foreign price is converted with the rate printed on
  // its own row — only when every figure agrees to the cent.
  {const r2=v=>Math.round(v*100)/100;const tax={};let n=0;
   for(const x of lines){if(!x.fromTable||!x.use||x.rate==null||!x.raw)continue;
    const nums=(x.raw.match(/\d[\d,]*\.\d{1,4}/g)||[]).map(t=>Number(t.replace(/,/g,'')));
    const base=r2(x.rate*(x.qty||1));let fx=1,local=null;
    if(x.currency&&x.currency!=='MYR'){for(let i=0;i<nums.length&&local==null;i++){const f=nums[i];if(!(f>1&&f<10))continue;for(const a of nums)if(Math.abs(r2(base*f)-a)<=.011){fx=f;local=a;break}}if(local==null)continue}
    else local=base;
    for(let i=0;i<nums.length;i++){const t=nums[i];if(!(t>0&&t<local))continue;
     if(nums.some(b=>Math.abs(r2(local+t)-b)<=.011)&&[5,6,8,10].some(p=>Math.abs(r2(local*p/100)-t)<=.011)){
      if(fx!==1){x.fx=fx;x.amountLocal=local;x.warnings.push(`Supplier converted at ${fx} → RM ${local.toFixed(2)}`)}
      x.rowTax=t;tax.MYR=r2((tax.MYR||0)+t);n++;break}}}
   if(n>=2&&!taxes.length)taxes.push({page:1,amount:tax.MYR,percent:null,currency:'MYR',label:'Tax column of the table'})}
  // 1C33: "Unit Price 100.00 | Amount 106.00": the amount column carries SST (6 / 8 / 10 %). When two or more rows show the
  // same rate, the price as printed is kept (before tax) and the SST goes to the tax line — the price is not 'mended'.
  {const r2=v=>Math.round(v*100)/100;const rows=lines.filter(x=>x.fromTable&&x.use&&x.total!=null&&x.rate>0&&x.total>0);
   const rateOf=x=>{const base=r2(x.rate*(x.qty||1));if(Math.abs(base-x.total)<=.011)return 0;for(const t of [6,8,10,5])if(Math.abs(r2(base*(1+t/100))-x.total)<=.011)return t;return null};
   const by={};for(const x of rows){const t=rateOf(x);if(t)(by[t]=by[t]||[]).push(x)}
   const best=Object.entries(by).sort((a,b)=>b[1].length-a[1].length)[0];
   if(best&&best[1].length>=2&&rows.every(x=>{const t=rateOf(x);return t===0||t===+best[0]})){const t=+best[0];const tax={};
     for(const x of best[1]){const base=r2(x.rate*(x.qty||1));const v=r2(x.total-base);x.sstIncluded={percent:t,amount:v,amountWithTax:x.total};x.total=base;
       x.warnings.push(`Amount column includes SST ${t}% (RM ${v.toFixed(2)}) — price kept before tax`);tax[x.currency]=r2((tax[x.currency]||0)+v)}
     for(const [cur,amount] of Object.entries(tax))taxes.push({page:best[1][0].page,amount,percent:t,currency:cur,label:`SST ${t}% in the amount column`})}}
  let check=crossCheck(lines,totals,mix,taxes);
  if(repairRowConflicts(lines,check,totals))check=crossCheck(lines,totals,mix,taxes);
  if(reconcileToTotal(lines,check))check=crossCheck(lines,totals,mix,taxes);
  if(meta.supplier&&OWN_CO.test(meta.supplier))delete meta.supplier;
  if(!meta.supplier){const to=(meta.to||'').toLowerCase(),notTo=t=>!OWN_CO.test(t)&&(!to||!t.toLowerCase().includes(to.split(' ')[0]));const g=coGuess.find(notTo)||coSig.filter(notTo).pop()||(meta.fromName&&!OWN_CO.test(meta.fromName)?meta.fromName:'');if(g)meta.supplier=g}
  delete meta.fromName;
  if(!meta.supplier&&opts.senderCompany&&!OWN_CO.test(opts.senderCompany))meta.supplier=opts.senderCompany;
  return {lines,ignored,totals,taxes,meta,facts,check,docCurrency:docCur,pages:pages.length,furniture:furnitureCount}}

function baseLine(p,desc,section,cur){return {description:clean(desc),descRaw:clean(desc),rate:null,qty:null,uom:'',total:null,currency:cur,status:'',family:A().family(desc),raw:'',page:p.page,sheet:p.sheet||'',section:section.name||'',warnings:[],reasons:[],use:true,confidence:'high',optional:section.optional,excluded:section.excluded,eqTag:''}}
function score(x){const w=words(String(x.descRaw||x.description).replace(/\([^)]*\)/g,' '));   // V1C22: a scope note in brackets ('(DELIVERY TILL DOOR ONLY, EXCLUDE LABOUR)') is not a longer fee name
  x.reasons=x.reasons.filter(r=>!/^Fee name not recognised|^Long description|^Unusual amount|^Supplier says this is not included|^Optional/.test(r));x.confidence=x.lowFixed?'low':'high';x.use=!x.forceOff;
  if(x.status==='excluded'||x.excluded){x.use=false;x.status=x.status||'excluded';x.confidence='high';if(!x.reasons.some(r=>/not included/i.test(r)))x.reasons.push('Supplier says this is not included')}
  else if(x.optional){x.use=false;if(!x.reasons.some(r=>/optional/i.test(r)))x.reasons.push('Optional / only if required — tick it if it applies')}
  if(x.rate!=null&&(x.rate<=0||x.rate>2e6)){x.use=false;x.confidence='low';x.reasons.push('Unusual amount')}
  // 1C23: "At cost" / "TBA" without a price: noted, nothing to enter
  if(x.rate==null&&x.total==null&&(x.status==='at-cost'||x.status==='tba')){x.use=false;if(!x.reasons.some(r=>/no price/i.test(r)))x.reasons.push(x.status==='tba'?'Price to be advised — no price to enter':'At cost — no price to enter')}
  if(!x.family&&!x.status){x.confidence=x.fromTable||x.currencyMarked?'medium':'low';x.reasons.push('Fee name not recognised — check the match');if(x.confidence==='low')x.use=false}
  if(w>14){x.confidence='low';x.use=false;x.reasons.push('Long description — check it is really a fee')}
  return x}
/* a row under a table header */
function tableRow(p,l,head,section,docCur,meta){
  const by={desc:[],qty:[],uom:[],rate:[],total:[],cur:[],remark:[],eq:[],other:[],no:[],min:[],minuom:[]};
  const px=Math.min(...head.filter(h=>['eq','rate','total'].includes(h.k)).map(h=>h.x0));
  // OCR leaves tick marks or a stray letter beside an amount ("3.50 Se", "500.00 WA") — keep the amount
  const num=t=>{const m=/^\s*((?:rm|myr|usd|sgd)?\s*[\d,]+\.\d{1,2})\s+[a-z]{1,3}\.?\s*$/i.exec(t);return m?m[1]:t};
  let farStatus='';
  for(const c of l.cells){const h=colFor(head,c);if(!h){by.other.push(c.t);continue}
    if(h.k==='tax'||(h.k==='?'&&h.x0>=px)){if(!farStatus&&statusOf(c.t))farStatus=statusOf(c.t);continue} // tax / discount / incl.-tax columns and unreadable columns right of the prices
    if(h.k==='code')continue;   // 1C33: item / stock codes ("AB01-2-05") are not part of the fee name
    if(h.k==='no'&&hasLetters(c.t)){by.desc.push(c.t);continue} // a left-aligned description under a centred header
    if(h.k==='eq')by.eq.push({h,t:num(c.t)});else if(by[h.k])by[h.k].push(h.k==='rate'||h.k==='total'?{h,t:num(c.t)}:c.t);else by.other.push(c.t)}
  let desc=clean(by.desc.join(' ')+' '+by.other.filter(t=>!looksPrice(t)&&!statusOf(t)).join(' '));
  const priceCells=[...by.rate,...by.total,...by.eq].filter(x=>looksPrice(x.t));
  // 1C27: "Fumigation (if required) | SET | Excluded" — a status where the price would be is a line, not a wrapped name
  const statusIn=farStatus||[...by.rate,...by.total,...by.eq].map(x=>statusOf(x.t)).find(Boolean)||by.other.map(t=>statusOf(t)).find(Boolean)||'';
  if(!priceCells.length){if(hasLetters(desc)&&!by.remark.some(t=>statusOf(t))&&!statusIn)return 'desc-only';
    if(!hasLetters(desc))return null}
  desc=desc.replace(/^\s*(\(?\d{1,3}[.)]|\d{1,3}\s+(?=[a-z])|[a-h][.)]|[-•*·–])\s*/i,'');
  if(TOTAL.test(desc)||!hasLetters(desc)&&!priceCells.length)return null;
  if(TAX.test(desc)&&(/%/.test(desc)||words(desc)<=3))return 'tax';
  const qtyUnit=by.qty.length?clean(String(by.qty[0]).replace(/[\d.,\s]+/g,' ')):'';
  const minText=clean(by.min.join(' ')+' '+by.minuom.join(' '));const minUnit=clean(by.minuom.join(' ').replace(/^\s*[\d.,]+\s*/,''));
  const remarkAll=clean(by.remark.join(' '));const remUom=(/\bper\s+([a-z][a-z\/ ]{0,14}?)(?=$|[,;.]|\s+min)/i.exec(remarkAll)||[])[1]||'';
  const basis=clean(by.uom.join(' '))||(/^[a-z\/]{2,12}$/i.test(qtyUnit)?qtyUnit:'')||(/^[a-z][a-z0-9\/ ]{1,14}$/i.test(minUnit)?minUnit:'')||remUom;const basisP=basis.replace(/^(?:per\s+|\/\s*)/i,'').replace(/^[Il|‘’'"`(\[]\s*(?=(?:CBM|SET|CNTR|CTNR|TRIP|UNIT|SHPT|SHIPMENT|KG|KGS|TON|CTN|TEU|FEU|BL|B\/L|DOC|W\/M|RT|HOUR|DAY)\b)/i,'');const basisU=basis?(/^m3\s*\/\s*mt$|^cbm\s*\/\s*mt$/i.test(basisP)?'W/M':(eqCode(basisP)||A().normUom(basisP))):'';const containerBasis=!basis||CONTAINERISH.test(basis)||/^CNTR$/.test(basisU);
  const rowCur=curOf(by.cur.join(' '))||'';
  const remark=clean(by.remark.join(' '));const remStatus=statusOf(remark)||(/\bincl(uded|usive)?\b/i.test(remark)&&!/\bnot\s+incl/i.test(remark)?'':'');
  const mk=(valueText,col,eqc)=>{const x=baseLine(p,desc,section,'');x.fromTable=true;x.raw=clean(l.cells.map(c=>c.t).join(' | ')).slice(0,300);
    const st=statusOf(valueText);const a=prices(valueText)[0];
    x.currencyMarked=!!(a&&a.currency);x.currency=(a&&a.currency)||col.cur||rowCur||section.cur||docCur;
    if(a){x.rate=a.value}else if(st){x.status=st}
    const ownUnit=uomFrom(valueText);   // V1C22: 'RM80/BL' under a 'PER M3' column is per B/L, 'RM 900/TRIP' per trip
    if(eqc&&col.truck){x.eqTag=eqc;x.truck=true;x.description=desc+' · '+eqc;x.uom=basisU||uomFrom(remark)||'TRIP'}else if(eqc&&ownUnit&&!/^\d/.test(eqc)&&(ownUnit==='W/M'?ownUnit:ownUnit.split('/')[0])!==eqc){x.uom=ownUnit==='W/M'?ownUnit:ownUnit.split('/')[0]}else if(eqc&&!/^\d/.test(eqc)&&!head.some(h=>h.k==='eq'&&/^\d/.test(h.eq||''))&&head.filter(h=>h.k==='eq').length===1){x.uom=eqc}else if(eqc){x.uom=eqc;x.eqTag=eqc;x.description=desc+' · '+eqc}else x.uom=basisU||ownUnit||'';
    const q=by.qty.length?Number(String(by.qty[0]).replace(/[^\d.]/g,''))||null:null;if(q){x.qty=q;x.qtySource='doc'}
    if(by.total.length&&col.k!=='total'){const tt=by.total[0].t;const t=prices(tt)[0];if(t){let tv=t.value;
      // 1C27: "6400" in the amount column for 64.00 — OCR lost the decimal point (the price beside it has its decimals)
      if(x.rate&&/[.,]\d{2}\b/.test(valueText)&&!/[.,]\d{2}\b/.test(tt)&&/^\s*(?:rm|myr)?\s*\d{3,}\s*$/i.test(tt)){const v2=tv/100,q0=x.qty||1;
        if(Math.abs(v2-x.rate*q0)<.011||(!x.qty&&Math.abs(v2/x.rate-Math.round(v2/x.rate))<1e-6&&v2/x.rate<=50&&Math.abs(tv/x.rate-Math.round(tv/x.rate))>1e-6))tv=v2;
        else if(!x.qty&&Math.abs(tv/x.rate-Math.round(tv/x.rate))<1e-6&&Math.abs(v2/x.rate-Math.round(v2/x.rate))<1e-6&&v2/x.rate<=50)tv=v2;}
      x.total=tv;if(!x.qty&&x.rate){const qq=tv/x.rate;if(Math.abs(qq-Math.round(qq))<.001&&qq<=999){x.qty=Math.round(qq);x.qtySource='doc'}}}}
    if(col.k==='total'&&!by.rate.length){x.total=x.rate;if(x.qty&&x.qty>0)x.rate=Math.round(x.rate/x.qty*10000)/10000}
    if(!x.status&&remStatus&&!a)x.status=remStatus;
    if(remark&&EXCLUDED.test(remark))x.excluded=true;if(remark&&OPTIONAL.test(remark))x.optional=true;
    if(remark&&(a||!statusOf(remark)))x.warnings.push('Remark: '+remark.slice(0,80));
    // "PER CBM, MIN 1 CBM" / a Minimum column: kept with the line, used for the quantity
    const mq=/\bmin(imum)?\.?\s*([\d.]+)\s*(cbm|m3|w\/m|ton|kg|bl|set|trip|cntr|unit)s?\b/i.exec(remark);if(mq){x.minQty=Number(mq[2]);x.minQtyUnit=mq[3].toUpperCase()}
    const mc=prices(minText)[0];if(mc&&x.rate!=null&&Math.abs(mc.value-x.rate)>.004){x.minCharge=mc.value;x.warnings.push(`Minimum charge ${x.currency} ${mc.value.toFixed(2)}`)}
    if(OPTIONAL.test(desc)||OPTIONAL.test(remark)){x.optional=true}
    if(AFTER_FREE.test(desc+' '+remark)){x.optional=true;if(!x.warnings.includes('Charged only after free time'))x.warnings.push('Charged only after free time')}
    // a priced line whose amount column shows "-" was not counted in the supplier's own total
    if(by.total.length&&col.k!=='total'&&by.total.every(t=>/^[-–—]+$/.test(clean(t.t))))x.totalDash=true;
    if(x.currency&&x.currency!=='MYR')x.warnings.push(x.currency+' rate — enter the exchange rate');
    return score(x)};
  const out=[];
  const eqCells=by.eq.filter(x=>looksPrice(x.t));
  if(eqCells.length){
    const perContainer=containerBasis;
    if(eqCells.some(e=>e.h.truck)&&eqCells.every(e=>!prices(e.t).length)&&new Set(eqCells.map(e=>statusOf(e.t))).size===1)out.push(mk(eqCells[0].t,{...eqCells[0].h,truck:false},''));
    else if(eqCells.some(e=>e.h.truck)){const g='t'+(++ALT_SEQ);for(const e of eqCells){const x=mk(e.t,e.h,e.h.eq);x.altGroup=g;out.push(x)}}
    else if(perContainer||eqCells.length>1){for(const e of eqCells)out.push(mk(e.t,e.h,e.h.eq))}
    else out.push(mk(eqCells[0].t,eqCells[0].h,''))}
  else{const r=by.rate.find(x=>looksPrice(x.t))||by.total.find(x=>looksPrice(x.t));if(r)out.push(mk(r.t,r.h,''));
    else if(remStatus){const x=baseLine(p,desc,section,section.cur||docCur);x.fromTable=true;x.status=remStatus;x.raw=clean(l.cells.map(c=>c.t).join(' | '));out.push(score(x))}}
  // a status written in a price column ("Included") when no price
  if(!out.length){const st=[...by.eq,...by.rate,...by.total].map(x=>statusOf(x.t)).find(Boolean)||remStatus||statusIn;if(st&&hasLetters(desc)){const x=baseLine(p,desc,section,section.cur||docCur);x.fromTable=true;x.status=st;x.raw=clean(l.cells.map(c=>c.t).join(' | '));out.push(score(x))}}
  return out.length?{lines:out,descEmpty:!hasLetters(desc)}:null}
/* a free-text line: "THC : RM 520.00 / 20GP   RM 780.00 / 40HC", "1) Lorry 10 ton …… RM 850.00 / trip" */
let foreignDoc=false,ALT_SEQ=0;
function textItem(p,text,section,docCur,meta){
  const s=text;const am=prices(s);const st=statusOf(text.replace(/^.*?[:\-–]\s*(?=\S+\s*$)/,''))||(/\b(included|inclusive|incl\.?)\s*$/i.test(text)?'included':/\bat\s*cost\s*$/i.test(text)?'at-cost':/\b(tba|tbc|to\s+be\s+advised)\s*$/i.test(text)?'tba':/\b(excluded|not\s+included)\s*$/i.test(text)?'excluded':/\b(subject\s+to\s+(actual|availability|confirmation|receipt)|as\s+per\s+(actual|receipt))\s*$/i.test(text)?'at-cost':'');
  const marked=am.filter(a=>a.currency);const use=marked.length?marked:am;
  // one price per container size: "RM 520 / 20GP  RM 780 / 40HC"
  const EQ="((?:20|40|45)\\s*'?\\s*(?:ft|feet)?\\s*'?\\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)?)";
  const eqAfter=new RegExp("^\\s*(?:\\/|per|x|\\()?\\s*"+EQ+"(?![\\d])",'i'),eqBefore=new RegExp(EQ+"\\s*(?:'|\\))?\\s*[:=\\-–]?\\s*(?:rm|myr|usd|sgd|us\\$)?\\s*$",'i');
  const bef=use.map((a,i)=>{const from=i?use[i-1].end:0;const m=eqBefore.exec(s.slice(Math.max(from,a.start-14),a.start));return m?eqCode(m[1]):''});
  const aft=use.map((a,i)=>{const to=i+1<use.length?use[i+1].start:s.length;const m=eqAfter.exec(s.slice(a.end,Math.min(to,a.end+16)));return m?eqCode(m[1]):''});
  const ok=v=>v.every(Boolean)&&new Set(v).size===v.length;const eqs=ok(bef)?bef:ok(aft)?aft:use.map(()=>'');
  let descEnd=use[0]?use[0].start:0;if(use[0]&&eqs===bef){const m=new RegExp(EQ,'i').exec(s.slice(0,use[0].start));if(m&&m.index>0)descEnd=m.index}
  if(use.length>=2&&eqs.every(Boolean)&&new Set(eqs).size===eqs.length){const desc=cleanDesc(s.slice(0,descEnd));if(!descOk(desc))return null;
    return use.map((a,i)=>{const x=baseLine(p,desc,section,a.currency||section.cur||docCur);x.rate=a.value;x.uom=eqs[i];x.eqTag=eqs[i];x.description=desc+' · '+eqs[i];x.raw=text.slice(0,300);x.currencyMarked=!!a.currency;if(x.currency!=='MYR')x.warnings.push(x.currency+' rate — enter the exchange rate');return score(x)})}
  if(am.length>=2&&/[,;]/.test(text)){const parts=text.split(/[;,](?!\d{3}\b)(?!\d{2}(?!\d))/).map(x=>x.trim()).filter(Boolean);if(parts.length>=2){const got=parts.map(x=>textItem(p,x,section,docCur,meta)).filter(Boolean).flat();if(got.length>=2&&got.every(g=>descOk(g.descRaw)))return got}}
  const it=A().parseItem(text);
  if(!use.length&&!st&&!(it&&it.status))return null;
  let desc,rate=null,qty=null,uom='',total=null,cur='';
  if(use.length){const a=use[0];desc=cleanDesc(s.slice(0,a.start));rate=a.value;cur=a.currency;
    const rest=s.slice(a.end);uom=uomFrom(rest)||(it&&it.rate===a.value?it.uom:'')||'';
    const q=/(?:^|\s)(?:x|×|\*)\s*(\d{1,4})\b(?!\s*(?:'|ft|gp|hc|t\b|ton|kg|%))/i.exec(rest)||/^\s*(?:\/\s*\w+\s*)?(?:x|×)\s*(\d{1,4})/i.exec(rest);if(q)qty=Number(q[1]);
    const last=use[use.length-1];if(use.length>=2&&qty&&Math.abs(rate*qty-last.value)<.06)total=last.value;
    // 1C33: "RM 54.00/per m3 (round up)   RM 162.00" — the last amount is the line amount: quantity = amount ÷ rate
    if(!qty&&use.length>=2&&rate>0&&last.currency&&a.currency&&last.value>=rate){const k=last.value/rate,kr=Math.round(k*100)/100;if(Math.abs(k-kr)<1e-6&&kr>=1&&kr<=999&&(Number.isInteger(kr)||/\/\s*(?:per\s+)?(m3|m³|cbm|mt|ton|tonne|kg|w\/m|rt)\b/i.test(rest))){qty=kr;total=last.value}}
    if(!descOk(desc)&&it&&descOk(it.description))desc=it.description;
    if(!uom&&it&&it.uom&&it.rate===rate)uom=it.uom;
    if(!qty&&it&&it.qty&&it.rate===rate){qty=it.qty;total=it.total}}
  else{const STATUS_TAIL=/[:\-–]?\s*(incl(uded|usive)?|inclusive|at\s*cost|tba|tbc|to\s+be\s+advised|excluded|not\s+included|waived|subject\s+to\s+(actual|availability|confirmation|receipt)|as\s+per\s+(actual|receipt)|(subject\s+to\s+)?actual(\s+cost)?)\s*\.?$/i;
    desc=cleanDesc((it&&it.description?it.description:text).replace(STATUS_TAIL,'').replace(STATUS_TAIL,''))}
  if(!descOk(desc))return null;
  // a bare number with no currency, no decimals and no fee word ("Invoice … 5", "D/O No 7") is not a price
  const plainNum=rate!=null&&!cur&&use[0]&&!/[.,]\d{2}\b/.test(s.slice(use[0].start,use[0].end));
  if(plainNum&&(/\b(invoice|d\/o\s*no|our\s+ref|your\s+ref|page|sdn\.?\s*bhd|berhad|jalan|taman|selangor|kuala\s+lumpur)\b/i.test(text)||rate<10&&!A().family(desc)))return null;
  if(A().family(desc)==='TAX'&&/%/.test(text)&&!marked.length)return null;
  const x=baseLine(p,desc,section,cur||section.cur||docCur);if(rate!=null&&!cur&&!section.cur&&foreignDoc)x.warnings.push(`Currency not printed on this line — assumed ${x.currency}`);x.rate=rate;x.qty=qty;if(qty)x.qtySource="doc";x.uom=uom;x.total=total;x.raw=text.slice(0,300);x.currencyMarked=!!cur;
  x.status=rate==null?(st||(it&&it.status)||''):'';
  if(x.status==='included'&&/\bnot\s+incl(uded|usive)?\b/i.test(text))x.status='excluded';   // 1C27: "not included" is never "included"
  if(x.status==='excluded')x.excluded=true;
  if(EXCLUDED.test(text)&&!x.status){x.excluded=true}
  if(OPTIONAL.test(text))x.optional=true;
  if(x.currency&&x.currency!=='MYR'&&rate!=null)x.warnings.push(x.currency+' rate — enter the exchange rate');
  if(/\bmin(imum)?\b/i.test(text)&&/%/.test(text)){x.reasons.push('Percentage-based charge (minimum shown)');x.lowFixed=true;x.forceOff=true}
  if(AFTER_FREE.test(text)){x.warnings.push('Charged only after free time');x.optional=true}
  return [score(x)]}
function upperRatio(t){const l=String(t).replace(/[^a-z]/gi,"");return l.length?l.replace(/[^A-Z]/g,"").length/l.length:0}
const SUBNUM=/^\s*\d{1,2}\.\d{1,2}\.?(?=\s*[\-–]?\s*(?!(?:tons?|tonnes?|t|mt|m3|cbm|kgs?|ft|feet|m|cm|mm|x)\b)[a-z(])\s*[\-–]?\s*/i;   // 1C33: "1.1 LCL charges", "1.15 – SST"
function cleanDesc(t){return clean(String(t||'').replace(SUBNUM,'').replace(/\.{3,}|_{3,}|…+/g,' ').replace(/^\s*(\(?\d{1,3}[.)]|\d{1,3}\s+(?=[a-z])|\(?[a-h][.)]|[-•*·–])\s*/i,'').replace(/[\s:=\-–—@|("“”'’`´]+$/,'').replace(/\b(rm|myr|usd|sgd)\s*$/i,'').replace(/[\s:=\-–—@|("“”'’`´]+$/,''))}
/* 1C23: the ticked fees come to more than the printed total by exactly the amount of one or two lines that have no
   amount of their own in the table ("Fumigation Fees 40.00 … If Wooden Packing", sub-amount empty): those lines are
   not part of the supplier's total — they are unticked, with the reason shown. Only one exact way is accepted. */
/* 1C27: a table row whose price × quantity is not its own amount ("398.00 × 6 = 2,388.00" read as "3928.00", or a
   "29.00" amount read "22.00") has one misread figure. Each such row can be read two ways — the price as printed, or the
   amount ÷ quantity. The combination that adds up to the supplier's printed total is used (only when exactly one does);
   with no total to tell, a price that is the amount ÷ quantity with one digit or the decimal point lost is mended. */
function repairRowConflicts(lines,check,totals){
  const r2=v=>Math.round(v*100)/100,digits=v=>String(r2(v).toFixed(2)).replace(/\D/g,'').replace(/^0+/,'');
  const main=lines.filter(x=>x.use&&x.rate!=null&&!x.optional&&!x.excluded&&!x.notInTotal);
  const bad=main.filter(x=>x.fromTable&&x.total!=null&&x.total>0&&x.rate>0&&Math.abs(r2(x.rate*(x.qty||1))-x.total)>.011);
  if(!bad.length)return false;
  const alt=x=>{const v=x.total/(x.qty||1);return Math.abs(v*100-Math.round(v*100))<1e-6?r2(v):null};
  // "5800" for 58.00: an amount whose decimal point was lost
  const alt100=x=>{if(!(x.total>=100)||Math.abs(x.total-Math.round(x.total))>1e-9)return null;const v=x.total/100/(x.qty||1);return Math.abs(v*100-Math.round(v*100))<1e-6?r2(v):null};
  const fix=(x,v,why)=>{x.rateAsPrinted=x.rate;x.rate=v;x.confidence='medium';x.warnings.unshift(`Price read as ${x.rateAsPrinted} — ${why}; check it`)};
  const c=(check||[]).find(k=>!k.ok);
  if(c&&bad.length<=10){
    const pool=bad.filter(x=>x.currency===c.currency);
    const opts=pool.map(x=>[...new Set([x.rate,alt(x),alt100(x)].filter(v=>v!=null&&v>0))]);
    const want=[...new Set([c.printed,...(c.tax?[c.printed-c.tax]:[]),...totals.filter(t=>t.currency===c.currency&&!t.option).map(t=>t.value)])];
    const sols=[];const pick=new Array(pool.length).fill(0);
    (function dfs(i,sum){if(sols.length>40)return;if(i===pool.length){if(want.some(w=>Math.abs(r2(sum)-w)<=.011))sols.push(pick.slice());return}
      for(let n=0;n<opts[i].length;n++){pick[i]=n;dfs(i+1,sum+r2(opts[i][n]*(pool[i].qty||1))-r2(pool[i].rate*(pool[i].qty||1)))}pick[i]=0})(0,c.sum);
    const changes=p=>p.filter(n=>n>0).length;
    if(sols.length){const fewest=Math.min(...sols.map(changes));const top=sols.filter(p=>changes(p)===fewest);
      if(top.length===1&&fewest>0){top[0].forEach((n,i)=>{if(n)fix(pool[i],opts[i][n],`its amount ${pool[i].total.toFixed(2)}${opts[i][n]===alt100(pool[i])?' (decimal point lost)':''} ÷ ${pool[i].qty||1} adds up to the supplier’s total`)});return true}}}
  let changed=false;
  for(const x of bad){const v=alt(x);if(v==null)continue;const a=digits(x.rate),b=digits(v);
    // "5800" for 58.00 (decimal point lost), "3928" for 398 (one digit too many), "39" for 398 (one too few)
    const oneOff=(p,q)=>{if(Math.abs(p.length-q.length)!==1)return false;const [lo,hi]=p.length<q.length?[p,q]:[q,p];for(let i=0;i<hi.length;i++)if(hi.slice(0,i)+hi.slice(i+1)===lo)return true;return false};
    if(a===b||oneOff(a,b)||String(Math.round(x.rate))===digits(v)){fix(x,v,`the amount column says ${x.total.toFixed(2)}`);changed=true}
    else{x.confidence='low';x.warnings.unshift(`Price × quantity (${r2(x.rate*(x.qty||1)).toFixed(2)}) is not the amount printed (${x.total.toFixed(2)}) — check this line`)}}
  return changed}
function reconcileToTotal(lines,check){
  const bad=(check||[]).filter(c=>!c.ok&&c.sum>c.printed+0.004);if(bad.length!==1)return false;const c=bad[0];
  const amt=x=>Math.round(x.rate*(x.qty||x.qtyFromCargo||1)*100)/100;
  const main=lines.filter(x=>x.use&&x.rate!=null&&!x.optional&&!x.excluded&&!x.notInTotal&&x.currency===c.currency);
  if(!main.some(x=>x.total!=null))return false;              // the table has no amount column to tell
  // lines with no amount of their own, or whose name is not a fee at all (an address line under a transport cell)
  const pool=main.filter(x=>x.total==null||!x.family);if(!pool.length||pool.length>12)return false;
  const diffs=[c.sum-c.printed];if(c.tax)diffs.push(c.sum+c.tax-c.printed);
  const sols=[];
  for(const d of diffs){for(let i=0;i<pool.length;i++){if(Math.abs(amt(pool[i])-d)<=0.011)sols.push([pool[i]]);
    for(let j=i+1;j<pool.length;j++)if(Math.abs(amt(pool[i])+amt(pool[j])-d)<=0.011)sols.push([pool[i],pool[j]]);}}
  const uniq=[...new Set(sols.map(s=>s.map(x=>lines.indexOf(x)).sort().join(',')))];
  if(uniq.length!==1)return false;
  for(const x of sols[0]){x.use=false;x.forceOff=true;x.notInTotal=true;x.reasons=(x.reasons||[]).concat(x.family?'Not in the supplier’s printed total (no amount in the table) — tick it if it applies':'Not a fee in the supplier’s printed total — tick it if it is one')}
  return true}
function crossCheck(lines,totals,mix,taxes){const main=lines.filter(x=>x.use&&x.rate!=null&&!x.optional&&!x.excluded&&!x.notInTotal);const by={};
  for(const x of main){const q=x.qty||x.qtyFromCargo||1;if(x.fx&&x.amountLocal!=null&&!totals.some(t=>t.currency===x.currency)){by.MYR=(by.MYR||0)+x.amountLocal;continue}by[x.currency]=(by[x.currency]||0)+Math.round(x.rate*q*100)/100}
  const res=[];for(const [cur,sum0] of Object.entries(by)){const sum=Math.round(sum0*100)/100;const printed=totals.filter(t=>t.currency===cur);if(!printed.length)continue;
    // 1C23: amounts in one currency add up to the cent — 0.2 % let RM 2,983 pass for a printed RM 2,979
    const nLines=main.filter(x=>x.currency===cur).length;
    const tax=Math.round((taxes||[]).filter(t=>t.currency===cur).reduce((a,t)=>a+t.amount,0)*100)/100;const tol=v=>.02+.005*nLines;
    const hits=printed.filter(t=>Math.abs(t.value-sum)<=tol(sum)).map(t=>({t,withTax:false})).concat(tax?printed.filter(t=>Math.abs(t.value-(sum+tax))<=tol(sum+tax)).map(t=>({t,withTax:true})):[]);
    const best=hits.sort((a,b)=>b.t.value-a.t.value)[0];const near=printed.slice().sort((a,b)=>Math.abs(a.value-sum)-Math.abs(b.value-sum))[0];const pick=best?best.t:near;
    res.push({currency:cur,sum,printed:pick.value,label:pick.label,page:pick.page,ok:!!best,withTax:!!(best&&best.withTax),tax:best&&best.withTax?tax:0,option:!!pick.option})}
  return res}
/* shipment facts printed on the quote (never guessed): project no., route, term, cargo weight / volume, equipment */
const PORT_CODE={PKG:'Port Klang',PKL:'Port Klang',MYPKG:'Port Klang',WESTPORT:'Port Klang',WESTPORTS:'Port Klang',NORTHPORT:'Port Klang',BTU:'Bintulu',MYBTU:'Bintulu',MYY:'Miri',MYMYY:'Miri',KCH:'Kuching',MYKCH:'Kuching',SBW:'Sibu',BKI:'Kota Kinabalu',MYBKI:'Kota Kinabalu',SDK:'Sandakan',TWU:'Tawau',LBU:'Labuan',PEN:'Penang',PGU:'Pasir Gudang',TPP:'Tanjung Pelepas',KUA:'Kuantan',BSB:'Boilermech, Subang'};
function placeName(t){let x=clean(String(t||'').replace(/\bpotr\b/ig,'Port').replace(/^(the\s+)?(door|cy|cfs|site|factory|warehouse)\s+(at\s+)?/i,'').replace(/\s*[|,;].*$/,'').replace(/\s+(\(|-|–)\s*$/,''));
  const up=x.toUpperCase().replace(/[^A-Z]/g,'');if(PORT_CODE[up])return PORT_CODE[up];
  x=x.replace(/\b(sdn\.?\s*bhd\.?|bhd)\b\.?,?/ig,'').replace(/\s{2,}/g,' ').replace(/[,.\s]+$/,'');
  return x.replace(/\w\S*/g,w=>/\d/.test(w)?w:w[0].toUpperCase()+w.slice(1).toLowerCase()).slice(0,60)}
function shipmentFacts(pages,meta,opts){
  const L=[];if(opts.subject)L.push(clean(opts.subject));for(const p of pages.slice(0,3))for(const l of p.lines)L.push(clean(l.cells.map(c=>c.t).join(' ')));if(opts.bodyText)for(const t of String(opts.bodyText).split('\n').slice(0,80))L.push(clean(t));
  const all=L.join('\n'),f={};const num=v=>Number(String(v).replace(/,/g,''));const line=re=>{for(const t of L){const m=re.exec(t);if(m)return m}return null};
  const pr=/\b(ST|PB|MP|SP|BM|PO)[-\s]?(\d{4,5}[A-Z]?)\b(?![-\/.]\d)/;for(const t of L){if(OWN_CO.test(t)&&/\bbmwt\b/i.test(t))continue;const m=pr.exec(t);if(m&&!/^PO$/.test(m[1])){f.project=m[1]+m[2];break}}
  let m;
  if((m=line(/\b(?:inco\s*)?term[s]?\s*[:\-]\s*([a-z ]{3,30}?)(?=\s{2,}|\s*$|\s+(credit|quote|date|validity|ref))/i)))f.term=clean(m[1]).toUpperCase();
  // 1C23: “from door BSB to door Gayanis …” in the subject / request is door to door, whatever a section is called
  if(!f.term&&/\bfrom\s+(the\s+)?door\b[^\n]{0,80}?\bto\s+(the\s+)?door\b/i.test(all))f.term='DOOR TO DOOR';
  if(!f.term&&(m=/\b(door\s+to\s+(door|port|cy)|port\s+to\s+(port|door)|cy\s*\/\s*cy|exw|fob|cif|cfr|dap|ddp|fca|cpt|cip|dpu)\b/i.exec(all)))f.term=clean(m[1]).toUpperCase();
  // route: explicit fields first, then "EX A TO B", "from (door) A to (door) B", "A to B" on a priced / title line
  if(meta.pol)f.origin=placeName(meta.pol);if(meta.pod)f.destination=placeName(meta.pod);
  // "… 2 x 40HC Port Klang to Bintulu", "PKG - BTU": known ports / cities on a reference or subject line
  if(!f.origin||!f.destination){const P="port\\s+klang|westports?|northport|pasir\\s+gudang|tanjung\\s+pelepas|penang|butterworth|kuantan|kemaman|bintulu|miri|kuching|sibu|kota\\s+kinabalu|sandakan|tawau|lahad\\s+datu|labuan|subang|shah\\s+alam|klang|jakarta|surabaya|belawan|semarang|singapore|chittagong|chattogram|ho\\s+chi\\s+minh|bangkok|manila|abidjan|durban|mombasa|dar\\s+es\\s+salaam|colombo|karachi|yangon|PKG|BTU|MYY|KCH|SDK|TWU|BKI|PGU|TPP|PEN";
    const re=new RegExp('\\b('+P+')\\s*(?:to|-|–|→|>)\\s*('+P+')\\b','i');
    for(const t of L){if(!/\b(rfq|quot\w*|rates?\s+(for|from)|route|routing|shipment|lane|re\s*:|subject|for\s+\d+\s*x)\b/i.test(t)&&t!==clean(opts.subject||''))continue;const r=re.exec(t);if(r){f.origin=f.origin||placeName(r[1]);f.destination=f.destination||placeName(r[2]);break}}}
  for(const t of L){const r=/^\s*delivery\s+address\b/i.exec(t);if(r&&!f.destination){const i=L.indexOf(t);for(const nx of [t,L[i+1]||'',L[i+2]||'']){const c=/\b\d{5}\s+([a-z][a-z ]+?)(?:\s*,|\s*$)/i.exec(nx);if(c){f.destination=placeName(c[1]);break}}}}
  for(const t of L){if(f.origin&&f.destination)break;
    let r=/\bex\.?\s+([a-z][a-z .']{2,30}?)\s+to\s+([a-z][a-z .']{2,40}?)(?=\s*$|\s*[|(,;]|\s+(door|term|via|per|min)\b)/i.exec(t)||/\bfrom\s+(?:door\s+)?([a-z][a-z .']{2,30}?)\s+to\s+(?:door\s+)?([a-z][a-z0-9 .'&]{2,60}?)(?=\s*$|\s*[|(,;:\]}])/i.exec(t);
    if(r&&!/\b(date|valid|nov|dec|jan)\b/i.test(r[0])){f.origin=f.origin||placeName(r[1]);f.destination=f.destination||placeName(r[2])}}
  for(const t of L){const r=/^\s*delivery\s+address\s+(.*)$/i.exec(t);if(r&&!f.destination){const nx=L[L.indexOf(t)+1]||'';const c=/\d{5}\s+([a-z ]+?)(?:,|$)/i.exec(nx)||/\d{5}\s+([a-z ]+?)(?:,|$)/i.exec(r[1]);if(c)f.destination=placeName(c[1])}}
  if(!f.origin)for(const t of L){const r=/\bexport\b.*\bat\s+([a-z][a-z ]{2,30}?)(?:\s*\(|\s*-|$)/i.exec(t)||/^\s*pick\s*-?\s*up\s+(?:address|point)\s*[:\-]?\s*(.+)$/i.exec(t);if(r){f.origin=placeName(r[1]);break}}
  // weight / volume / dimensions / packages
  const kg=v=>({v:num(v[1]),u:(v[2]||'kg').toLowerCase()});
  if((m=line(/\bchargeable\s+weight\s*[:\-]?\s*([\d,.]+)\s*(kgs?|kg)\b/i)))f.chargeableKg=num(m[1]);
  if((m=line(/\b(?:gross\s*weight|g\.?\s*w\.?|weight(?:\s*\/\s*volume)?)\s*[:\-]?\s*([\d,.]+)\s*(kgs?|tons?|mt)\b/i))||(m=/(?:^|[\s/(:])([\d,.]+)\s*(kgs?)\b/i.exec(L.find(t=>/\bcargo\b|\bcases?\b|\bpkgs?\b|\bpackages?\b/i.test(t)&&/kgs?\b/i.test(t))||''))){const w=kg(m);f.weightKg=/ton|mt/.test(w.u)?w.v*1000:w.v}
  if((m=line(/\bchargeable\s+(?:cbm|volume|w\s*\/\s*m)\s*[:\-]?\s*([\d.]+)/i)))f.chargeableCbm=num(m[1]);
  if((m=line(/\bround(?:ed)?\s*up\s*(?:cbm|volume|w\s*\/\s*m)?\s*[:\-]?\s*([\d.]+)/i)))f.roundUpCbm=num(m[1]);
  if((m=line(/\b(?:volume|measurement|meas\.?|total\s+cbm|cbm)\s*[:\-]?\s*([\d.]+)(?![\d.])(?!\s*(?:kgs?|tons?|mt|lbs?)\b)\s*(cbm|m3|m³)?/i))&&!/\b(per|rate|lss|freight)\b/i.test(m.input)&&num(m[1])>0&&num(m[1])<5000)f.volumeCbm=num(m[1]);
  // 1C23: the cargo's own volume — a line of its own next to the dimensions / weight ("0.37M3" under "CARGO DIMENSION"),
  // never a condition in the terms ("surcharge if cargo exceeding 2.5 tons/3 M3 per unit")
  const COND=/\b(exceed\w*|surcharges?|subject\s+to|minimum|min\.?|per\s+unit|above|over|whichever|rate|charge[sd]?|maximum|max\.?|up\s+to|more\s+than|less\s+than)\b/i;
  if(!f.volumeCbm){for(let i=0;i<L.length;i++){const r=/^\W*(\d+(?:\.\d+)?)\s*(cbm|m3|m³)\W*$/i.exec(L[i]);
    if(r&&L.slice(Math.max(0,i-2),i+3).some(t=>/\b(cargo|dimensions?|gw|g\.w\.|gross|weight|kgs?|cases?|pkgs?|packages?|crates?|pallets?)\b/i.test(t))&&num(r[1])>0&&num(r[1])<5000){f.volumeCbm=num(r[1]);break}}}
  if(!f.volumeCbm&&(m=/(?:^|[\s/(:])([\d.]+)\s*(cbm|m3|m³)\b/i.exec(L.find(t=>/\bcargo\b|\bcases?\b|\bpkgs?\b|\bkgs?\b/i.test(t)&&/(cbm|m3|m³)\b/i.test(t)&&!COND.test(t))||'')))f.volumeCbm=num(m[1]);
  if((m=line(/(\d+(?:\.\d+)?)\s*(?:cm|mm|m)?\s*[x×*]\s*(\d+(?:\.\d+)?)\s*(?:cm|mm|m)?\s*[x×*]\s*(\d+(?:\.\d+)?)\s*(cm|mm|m)\b/i)))f.dims=`${m[1]} × ${m[2]} × ${m[3]} ${m[4].toLowerCase()}`;
  if((m=/\b(\d{1,4})\s*(cases?|crates?|pkgs?|packages?|pallets?|cartons?|boxes|bundles?|skids?)\b/i.exec(L.filter(t=>/\bcargo|dimension|pkg|case|crate|pallet|package/i.test(t)).join(' '))))f.packages=`${m[1]} ${m[2].toLowerCase()}`;
  // mode and equipment
  const mixTxt=clean(meta.cargo||'')+' '+all;const cont=[];mixTxt.replace(/(?<![x×*]\s*)\b(\d{1,3})\s*[x×*]\s*((?:20|40|45)\s*(?:'|ft\b|feet)?\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf)|(?:20|40|45)\s*(?:'|ft\b|feet))(?!\s*[x×*]|\s*(cm|mm|m)\b)/gi,(x,n,t)=>{const c=eqCode(t);if(c&&!cont.some(k=>k.type===c))cont.push({qty:Number(n),type:c})});
  if(/\blcl\b|\bconsol/i.test(all)||(!cont.length&&/\bper\s+(cbm|w\s*\/\s*m|m3)\b|\b(cbm|m3\/mt|w\/m)\b/i.test(all)&&!/\bair\s*(freight|waybill)|\bawb\b/i.test(all)))f.mode='LCL';
  else if(cont.length)f.mode='FCL';else if(/\bair\s*(freight|waybill)|\bawb\b/i.test(all))f.mode='Air';else if(/\b(lorry|truck|prime\s+mover|low\s*loader|trailer)\b/i.test(all)&&!/\bocean|sea\s*freight|\bbl\b|bill\s+of\s+lading/i.test(all))f.mode='Land';
  const wm=Math.max(f.chargeableCbm||f.volumeCbm||0,(f.chargeableKg||f.weightKg||0)/1000);if(wm>0)f.wm=Math.round(wm*1000)/1000;
  if(cont.length)f.equipment=cont;else if(f.mode==='LCL'&&(f.roundUpCbm||f.wm))f.equipment=[{qty:f.roundUpCbm||f.wm,type:'CBM (LCL)'}];
  return f}
const MEASURE_UOM=/^(CBM|M3|W\/M|M3\/MT|RT|FRT|CBM\/MT)$/;
function qtyFromFacts(lines,facts,totals,taxes){
  const target=lines.filter(x=>x.rate!=null&&!x.qty&&MEASURE_UOM.test(String(x.uom||'').toUpperCase().replace(/\s/g,'')));if(!target.length||!(facts.wm||facts.roundUpCbm))return;
  const base=facts.wm||facts.roundUpCbm;const minQ=Math.max(0,...target.map(x=>x.minQty||0));
  const cands=[];const add=(q,why)=>{q=Math.round(q*1000)/1000;if(q>0&&!cands.some(c=>c.q===q))cands.push({q,why})};
  if(facts.roundUpCbm)add(facts.roundUpCbm,'rounded-up W/M printed on the quote');
  add(Math.max(base,minQ),minQ>base?`minimum ${minQ} CBM`:'chargeable W/M');
  add(Math.max(base,1),'minimum 1 CBM');
  const sumWith=q=>{const by={};for(const x of lines){if(!x.use||x.rate==null||x.optional||x.excluded||x.notInTotal)continue;const qq=target.includes(x)?Math.max(q,x.minQty||0):(x.qty||x.qtyFromCargo||1);by[x.currency]=(by[x.currency]||0)+x.rate*qq}return by};
  const matches=c=>{const by=sumWith(c.q);return Object.entries(by).some(([cur,v])=>{const tax=(taxes||[]).filter(t=>t.currency===cur).reduce((a,t)=>a+t.amount,0);return totals.some(t=>t.currency===cur&&(Math.abs(t.value-v)<=Math.max(.05,v*.002)||tax&&Math.abs(t.value-v-tax)<=Math.max(.05,v*.002)))})};
  const pick=cands.find(matches)||cands[0];const ok=matches(pick);
  const src=[facts.volumeCbm?`volume ${facts.volumeCbm} CBM`:'',facts.chargeableCbm?`chargeable ${facts.chargeableCbm} CBM`:'',(facts.chargeableKg||facts.weightKg)?`${facts.chargeableKg||facts.weightKg} kg`:''].filter(Boolean).join(', ');
  facts.chargedWm=pick.q;
  for(const x of target){x.qtyFromCargo=Math.max(pick.q,x.minQty||0);x.qtyNote=`QTY ${x.qtyFromCargo} = ${pick.why}${src?' ('+src+')':''}${ok?' — matches the supplier’s total':''}`}}

const api={parse,parseText:t=>parse(t),prices,eqCode,readHeader,fromText};
root.BMQuoteDoc=api;
})(typeof window!=='undefined'?window:globalThis);
