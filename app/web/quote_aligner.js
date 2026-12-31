/* BoilerMech V164A — supplier quote aligner engine (pure functions, no DOM).
   Every supplier words its quotation differently ("O/F", "Sea freight", "Doc fee", "BL charges"…).
   This engine reads a pasted / extracted quote, understands each line (fee family, equipment,
   rate, QTY, UOM, currency, "included / excluded" notes) and matches it to the fee rows already in
   the quotation sheet. Matches are suggestions: the reviewer confirms them before anything is
   written, and confirmed wording is learned (bm_quote_fee_alias) for next time.
   Used by quotation_workbench.js; unit-tested in tests/test_v164a.js. */
(function(root){'use strict';

/* ── normalisation (mirrors quotation_fee_alias.norm in Python) ── */
function norm(text){
  return String(text==null?'':text).toLowerCase().replace(/['’`]/g,'').replace(/[^\p{L}\p{N}\/]+/gu,' ').replace(/\s+/g,' ').trim().slice(0,200);
}

/* V1C·9: every name in its standard spelling first ("O.F.", "Sea Frt", "T.H.C.", "Terminal Handing" …) — fee_names.js */
const std=t=>(root.BMFeeNames?root.BMFeeNames.standard(t):String(t==null?'':t));

/* ── fee families: most specific first ── */
const FAMILIES=[
 ['TAX',/\b(sst|gst|vat|service\s+tax|sales\s+tax|tax)\b/i],
 ['THC_INCREASE',/\b(thc|terminal\s+handling)\b.*\b(increase|rise|adjust)/i],
 // LSF and LSS are different charges and must never share a row: LSF = low-sulphur FUEL, LSS = low-sulphur SURCHARGE
 ['LSF',/\b(lsf|low\s*sul(ph|f)ur\s+fuel\w*|imo\s*2020)\b/i],
 ['LSS',/\b(lss|low\s*sul(ph|f)ur(\s+(surcharge|charges?|fee))?)\b/i],
 ['ECRS',/\b(ecrs|emission\s+control|eca\s+surcharge)\b/i],
 ['BUNKER',/\b(baf|faf|buc|bunker|ebs|fuel\s+adjust\w*|fuel\s+surcharge|fsc)\b/i],
 ['RATE_RESTORATION',/\b(rr|rate\s+restoration)\b/i],
 // 1C23: channel maintenance (dredging of the port channel) is its own charge — not the carrier's cost recovery surcharge
 ['CHANNEL',/\b(channel\s+maintenance(\s+(recovery|charges?|fee|surcharge))?|cmr)\b/i],
 ['RECOVERY',/\b(cost\s+recovery|maintenance\s+recovery|recovery\s+(surcharge|charges?)|emergency\s+cost)\b/i],
 ['ADJUSTMENT',/\b(caf|taf|currency\s+adjust\w*|transport\s+adjust\w*|adjustment\s+factor)\b/i],
 ['WAR_CONGESTION',/\b(war\s+risk|wrs|congestion|piracy|security\s+surcharge|isps|international\s+ship\s+and\s+port)\b/i],
 ['PEAK_GRI',/\b(gri|general\s+rate\s+increase|pss|peak\s+season)\b/i],
 ['CMC',/\b(cmc|container\s+maintenance)\b/i],
 ['CLEANING',/\b(container|cntr|depot|box)\s+(clean\w*|wash\w*)|\b(cleaning|washing)\s+(fee|charges?)\b/i],   // 1D24: a depot's fee, not one of the freight
 ['BILL_OF_LADING',/(\bb\s*\/\s*l\b|\bbl\b|\bbill\s+of\s+lading\b|\bof\s+lading\b|\bbol\b|\btelex\b|\bseaway\b|\bobl\b|\bsurrender\b)/i],
 ['DELIVERY_ORDER',/(\bd\s*\/\s*o\b|\bdelivery\s+order\b|\bdo\s+(fee|charge)|\backnowledge?ment\s+of\s+do\b)/i],
 ['THC',/\b(o?thc|dthc|terminal\s+handling|terminal\s+charges?|thd)\b/i],
 ['EDI',/\b(edi|e-?manifest|dagang\s*net|ams|ens|afr|isf|manifest)\b/i],
 ['SEAL',/\bseals?\b/i],
 ['VGM',/\b(vgm|solas|verified\s+gross\s+mass|weighing|weighbridge)\b/i],
 ['CUSTOMS',/\b(customs?|k1|k2|k8|k9|declaration|clearance|forwarding|fwd|brokerage)\b/i],
 ['DOCUMENTATION',/\b(doc|docs|document|documents|documentation|smk|certificate\s+of\s+origin|coo\s+fee)\b/i],
 ['GATE_DEPOT',/\b(gate|depot|lift\s*on|lift\s*off|lolo|empty\s+return|empty\s+pick\s*up)\b/i],
 ['CFS_LCL',/\b(cfs|lcl\s+(handling|charges?|fee)|consolidation|devanning|deconsol\w*)\b/i],
 ['STUFFING',/\b(stuffing|unstuffing|stuff|loading\s+labou?r|lashing|securing|dunnage|choking|packing|crating|shoring)\b/i],
 ['CRANE',/\b(crane|forklift|rigging|riggers?|lifting|heavy\s+lift|hiab)\b/i],
 ['STORAGE',/\b(storage|warehous\w*|demurrage|(?<!(?:truck|lorry|trailer|vehicle)\s)detention|(?<!(?:truck|lorry|trailer|crane|forklift|vehicle|loader)\s)rental)\b/i],
 ['FUMIGATION',/\b(fumigat\w*|ispm|phyto\w*)\b/i],
 ['INSURANCE',/\binsurance\b/i],
 ['PERMIT_ESCORT',/\b(permit|escort|police|route\s+survey|over\s*-?\s*(dimension|width|length|size|height)|oog|odc|jpj)\b/i],
 ['TOLL',/\btolls?\b/i],
 ['WAITING',/\b(waiting|standby|stand-by|overnight|(?:truck|lorry|trailer|vehicle)\s+(?:detention|demurrage))\b/i],
 ['PORT_CHARGES',/\b(port\s+(charges?|dues)|wharfage|berthing|pilotage|harbou?r\s+dues|jetty\s+(fee|charges?))\b/i],
 ['AIR_FREIGHT',/\bair\s+freight\b/i],
 ['OCEAN_FREIGHT',/(\bo\s*\/\s*f\b|\b(ocean|sea|coastal|barge|basic|marine|vessel|shipping|main|international|domestic)\s+freight\b|(?<!\b(?:road|land|inland|rail)\s)\bfreight\b)/i],
 ['HAULAGE',/\b((road|land|inland|rail)\s+freight|cartage|haulage|trucking|transport\w*|tran?sportation|tranport\w*|lorry|lorries|prime\s+mover|trailer|low\s*-?\s*loader|flatbed|delivery|pick\s*-?\s*up|collection|drayage|inland|trucks?|side\s*-?\s*loaders?|tippers?|low(?:er)?\s*-?\s*(?:bed(?:d?er)?|boy)s?|lower\s*loader|lo\s*-\s*(?:bed|loader)s?|l\s*\/\s*loaders?|self\s*-?\s*loaders?|tilt\s*-?\s*(?:tray|bed)s?|curtain\s*-?\s*sid(?:e|er|ed)s?|(?:step|drop)\s*-?\s*deck|multi\s*-?\s*axles?|vans?)\b/i],
 // 1C27
 ['SURVEY_INSPECTION',/\b(survey(or)?|inspection|tally(ing)?|examination|pre-?shipment)\b/i],
 ['COURIER',/\b(courier|postage|dhl|fedex|ups\s+(fee|charge))\b/i],
 ['HANDLING_ADMIN',/\b(handling|admin\w*|agency|service\s+(fee|charge)|coordination|processing)\b/i]
];
const FAMILY_LABEL={TAX:'Tax',THC_INCREASE:'THC increase',LSF:'Low-sulphur fuel (LSF)',LSS:'Low-sulphur surcharge (LSS)',ECRS:'Emission surcharge',BUNKER:'Bunker / fuel',RATE_RESTORATION:'Rate restoration',ADJUSTMENT:'Adjustment factor (CAF/TAF)',WAR_CONGESTION:'War risk / congestion',PEAK_GRI:'Peak season / GRI',CMC:'Container maintenance',
 BILL_OF_LADING:'Bill of lading',DELIVERY_ORDER:'Delivery order',THC:'Terminal handling',EDI:'EDI / manifest',SEAL:'Seal',VGM:'VGM',CUSTOMS:'Customs / forwarding',DOCUMENTATION:'Documentation',GATE_DEPOT:'Gate / depot',CLEANING:'Container cleaning',
 CFS_LCL:'CFS / LCL handling',STUFFING:'Stuffing / lashing',CRANE:'Crane / lifting',STORAGE:'Storage',FUMIGATION:'Fumigation',INSURANCE:'Insurance',PERMIT_ESCORT:'Permit / escort',TOLL:'Toll',WAITING:'Waiting time',
 PORT_CHARGES:'Port charges',CHANNEL:'Channel maintenance',RECOVERY:'Cost recovery surcharge',AIR_FREIGHT:'Air freight',OCEAN_FREIGHT:'Ocean freight',HAULAGE:'Haulage / transport',HANDLING_ADMIN:'Handling / admin',SURVEY_INSPECTION:'Survey / inspection',COURIER:'Courier'};
// 1D46: a name the words above do not know, by the kind of fee it is (fee_types.js): "Wharf charges" is a port charge, "Express release" goes with the B/L
const OF_TYPE={};for(const [f,L] of Object.entries({OCEAN_FREIGHT:'OCEAN_FREIGHT',AIR_FREIGHT:'AIR_FREIGHT',THC:'THC',BILL_OF_LADING:'BILL_OF_LADING TELEX',DELIVERY_ORDER:'DELIVERY_ORDER',DOCUMENTATION:'DOCUMENTATION SMK',SEAL:'SEAL',VGM:'VGM',
 EDI:'EDI AMS ENS ISF MANIFEST',CUSTOMS:'CUSTOMS_CLEARANCE CUSTOMS_DECLARATION CUSTOMS_EXAMINATION FORWARDING',HANDLING_ADMIN:'AGENCY HANDLING ADMIN',CFS_LCL:'LCL_HANDLING',PORT_CHARGES:'PORT_CHARGES JETTY',HAULAGE:'TRANSPORT',
 FUMIGATION:'FUMIGATION ISPM PHYTOSANITARY',INSURANCE:'INSURANCE',GATE_DEPOT:'LIFT_ON_OFF DEPOT_GATE GATE_PASS',STORAGE:'STORAGE DETENTION DEMURRAGE',WAITING:'WAITING',STUFFING:'STUFFING LASHING PACKING',CRANE:'CRANE FORKLIFT',
 BUNKER:'BAF FAF EMERGENCY_SURCHARGE',RATE_RESTORATION:'RATE_RESTORATION',CHANNEL:'CHANNEL_MAINTENANCE',WAR_CONGESTION:'CONGESTION WAR_RISK ISPS',PEAK_GRI:'GRI PEAK_SEASON',ADJUSTMENT:'CAF TAF',RECOVERY:'COST_RECOVERY',CMC:'CONTAINER_MAINTENANCE',CLEANING:'CONTAINER_CLEANING',PERMIT_ESCORT:'PERMIT ESCORT',
 TOLL:'TOLL',TAX:'VAT',COURIER:'COURIER',SURVEY_INSPECTION:'SURVEY'}))for(const t of L.split(' '))OF_TYPE[t]=f;
const byType=text=>{const T=root.BMFeeTypes;return T&&T.classify?OF_TYPE[T.classify(text).types[0]]||'':''};
function family(text){const s=' '+std(text)+' ';
  // a line that starts with the transport ("Pick up Subang to CFS", "Trucking to depot") is transport, wherever it goes
  if(/^\s*(pick\s*-?\s*up|trucking|haulage|transport(ation)?|lorry|prime\s+mover|delivery(?!\s+order))\b/i.test(s)&&/\b(to|from|ex)\b/i.test(s))return 'HAULAGE';
  if(/^\s*(haulage|transport\w*|trucking|lorry|inland)\b.*\b(fuel|surcharge)\b/i.test(s))return 'HAULAGE';   // 1D32: the lorry's fuel, not the ship's bunker
  for(const [k,re] of FAMILIES)if(re.test(s))return k;return byType(text)}

/* ── equipment ── */
const CT=/(?<![a-z0-9])(20|40|45)\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|rh|dg|ft)?(?:\s*(?:'|ft|feet|footer))?(?:\s*(gp|dc|dv|hc|hq|fr|ot|rf|dg))?(?![a-z0-9])/gi;
function containerCode(size,a,b){let t=(a||b||'').toUpperCase();if(t==='DC'||t==='DV'||t==='FT')t='GP';if(t==='HQ')t='HC';if(t==='RH')t='RF';if(!t)return '';return size+t}
function equip(text){
  const s=String(text||'');const out={containers:new Set(),lcl:false,tons:new Set()};
  let m;CT.lastIndex=0;while((m=CT.exec(s))){const c=containerCode(m[1],m[2],m[3]);if(c)out.containers.add(c)}
  if(/\b(lcl|cbm|w\s*\/\s*m|wm|rt|revenue\s+ton)\b/i.test(s))out.lcl=true;
  const tr=/(?<![a-z0-9])(\d{1,2}(?:\.\d)?)\s*(t|ton|tons|tonne|tonnes)(?![a-z])/gi;while((m=tr.exec(s)))out.tons.add(String(Number(m[1]))+'T');
  return out}

/* ── tokens for wording similarity ── */
const EXPAND=[[/\bo\s*\/\s*f\b/g,' ocean freight '],[/\bb\s*\/\s*l\b/g,' bill lading '],[/\bd\s*\/\s*o\b/g,' delivery order '],[/\bw\s*\/\s*m\b/g,' wm '],[/\bw\s*\/\s*house\b/g,' warehouse '],
 [/\bthc\b/g,' terminal handling '],[/\blss\b/g,' lss '],[/\blsf\b/g,' lsf '],[/\blow\s+sul(ph|f)ur\s+fuel\w*\b/g,' lsf '],[/\blow\s+sul(ph|f)ur\b/g,' lss '],[/\bbaf\b/g,' bunker '],[/\bcmc\b/g,' container maintenance '],[/\bvgm\b/g,' verified gross mass '],[/\bfwdg?\b/g,' forwarding '],
 [/\bcust\b/g,' customs '],[/\bdocs?\b/g,' documentation '],[/\bdocument\b/g,' documentation '],[/\bchg?s?\b|\bchrgs?\b/g,' '],[/\btrans\b/g,' transport '],[/\bhlg\b/g,' haulage '],[/\bpklg?\b|\bpkl\b/g,' port klang '],
 [/\bsurch\b/g,' surcharge '],[/\badm\b/g,' admin '],[/\btrucking\b/g,' haulage '],[/\bsea\s+freight\b/g,' ocean freight '],[/\bsulfur\b/g,' sulphur '],[/\bbl\b/g,' bill lading '],[/\bdo\b/g,' delivery order ']];
const STOP=new Set('charges charge fee fees cost costs rate rates the of and for from to per at in on a an rm myr usd sgd eur x amount price surcharge service services total each only inclusive incl included via by with by or as is be'.split(' '));
function tokens(text){
  let s=' '+norm(std(text))+' ';for(const [re,to] of EXPAND)s=s.replace(re,to);
  const out=new Set();
  for(let w of s.split(' ')){if(!w||STOP.has(w))continue;if(/^\d+([.,]\d+)?$/.test(w))continue;if(/^(20|40|45)(gp|dc|hc|hq|fr|ot|rf|dg)?$/.test(w))continue;if(/^\d+(t|ft|kg|cbm)$/.test(w))continue;
    if(w.length>3&&w.endsWith('s')&&!w.endsWith('ss'))w=w.slice(0,-1);if(w.length<2)continue;out.add(w)}
  return out}
function similarity(a,b){const A=tokens(a),B=tokens(b);if(!A.size||!B.size)return 0;let n=0;for(const x of A)if(B.has(x))n++;if(!n)return 0;
  const j=n/(A.size+B.size-n),c=n/Math.min(A.size,B.size);return Math.max(j,.85*c)}

/* ── amounts, quantities, units ── */
const UOMS=[[/^(20|40|45)\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|dg)$/i,m=>containerCode(m[1],m[2])],[/^cbm|m3|m³$/i,'CBM'],[/^(w\s*\/\s*m|wm|rt)$/i,'W/M'],[/^(b\s*\/\s*l|bl|bill)$/i,'BL'],[/^sets?$/i,'SET'],[/^trips?$/i,'TRIP'],
 [/^(cntrs?|containers?|ctrs?|box(es)?|units?\s*container)$/i,'CNTR'],[/^(tons?|tonnes?|mt)$/i,'TON'],[/^kgs?$/i,'KG'],[/^days?$/i,'DAY'],[/^(hours?|hrs?)$/i,'HOUR'],[/^(lots?|ls|l\s*\/\s*s|lump\s*sum|lumpsum)$/i,'LUMP SUM'],
 [/^(shipments?|jobs?|consignments?)$/i,'SHIPMENT'],[/^(units?|nos?|pcs?|pieces?|items?)$/i,'UNIT'],[/^pallets?$/i,'PALLET'],[/^(declarations?|k1|k2|forms?)$/i,'DECLARATION'],[/^permits?$/i,'PERMIT'],[/^(trucks?|lorry|lorries|vehicles?)$/i,'TRUCK'],[/^(moves?|ways?)$/i,'MOVE'],[/^(sets? of docs?|docs?)$/i,'SET'],[/^all\s*in$/i,'ALL IN']];
function normUom(u){const s=String(u||'').trim().replace(/[.:;]+$/,'');if(!s)return '';for(const [re,v] of UOMS){const m=re.exec(s);if(m)return typeof v==='function'?v(m):v}return s.toUpperCase().slice(0,20)}
const CUR={rm:'MYR',myr:'MYR',usd:'USD','us$':'USD',$:'USD',sgd:'SGD','s$':'SGD',eur:'EUR','€':'EUR',cny:'CNY',rmb:'CNY'};
const AMT=/(?:(rm|myr|usd|us\$|sgd|s\$|eur|€|cny|rmb|\$)\s*)?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(rm|myr|usd|sgd|eur|cny|rmb)\b)?/gi;
function amounts(s){const out=[];let m;AMT.lastIndex=0;
  while((m=AMT.exec(s))){const start=m.index,end=start+m[0].length,raw=m[2];const after=s.slice(end,end+8),before=s.slice(Math.max(0,start-2),start);
    if(/^\s*('|ft\b|feet|gp|dc|dv|hc|hq|fr\b|ot\b|rf\b|dg\b|t\b|ton|tonne|kg\b|%|\/\d|-\d|cbm|m3|day|hour|hr|x\b|nos?\b|units?\b|trips?\b|sets?\b|pcs|cntr|container|pallet|times)/i.test(after)&&!m[1])continue;
    if(/[a-z]$/i.test(before)&&!m[1])continue; // part of a code (K2, A15939)
    if(/(?:^|\s)(x|\*)\s*$/i.test(s.slice(Math.max(0,start-3),start))&&!m[1])continue; // "x 2" is a quantity
    if(/^\s*[\/\-.]\s*\d{1,2}[\/\-.]\d{2,4}/.test(s.slice(end))||/\d[\/\-.]$/.test(before))continue; // a date
    const cur=(m[1]||m[3]||'').toLowerCase();out.push({value:Number(raw.replace(/,/g,'')),currency:CUR[cur]||'',start,end,text:m[0]})}
  return out}
function findQty(s){let m=/(?:\bx\s*|\*\s*)(\d{1,4})(?!\s*(?:'|ft|gp|hc|dc|dv|hq|fr|ot|rf|t\b|ton|kg|%|\.\d))/i.exec(s);if(m)return Number(m[1]);
  m=/\b(\d{1,4})\s*(?:x|\*)\s*(?=[a-z0-9'])/i.exec(s);if(m)return Number(m[1]);
  m=/\bqty\.?\s*:?\s*(\d{1,4})\b/i.exec(s);if(m)return Number(m[1]);
  m=/\b(\d{1,4})\s*(?:units?|nos?|trips?|sets?|cntrs?|containers?|boxes|pallets?|shipments?|lorries|trucks?|declarations?|permits?)\b/i.exec(s);if(m)return Number(m[1]);return null}
function findUom(s){
  let m=/(?:\/|\bper\b|\beach\b|\bea\b|@|\bp\/)\s*(20\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)|40\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)|45\s*'?\s*hc|cbm|m3|w\s*\/\s*m|wm|rt|b\s*\/\s*l|bl|bill|sets?|trips?|cntrs?|containers?|tons?|tonnes?|mt|kgs?|days?|hours?|hrs?|lots?|shipments?|jobs?|units?|pallets?|declarations?|permits?|trucks?|lorry|moves?|ways?|docs?)\b/i.exec(s);
  if(m)return normUom(m[1]);
  m=/\b(lump\s*sum|lumpsum|l\s*\/\s*s|all\s*in)\b/i.exec(s);if(m)return normUom(m[1]);
  m=/\d\s*(?:x|\*)\s*((?:20|40|45)\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg))\b/i.exec(s);if(m)return normUom(m[1]);
  m=/\b\d{1,4}\s+((?:20|40|45)\s*'?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf|dg)|sets?|trips?|bl|cbm|lots?|units?|cntrs?|containers?|pallets?|days?|shipments?|declarations?|permits?|trucks?)\b/i.exec(s);if(m)return normUom(m[1]);
  return ''}
const STATUS=[['included',/\b(incl(uded|usive)?|inclusive|waived|free\s+of\s+charge|foc|n\s*\/\s*c|no\s+charge)\b/i],['excluded',/\b(excl(uded|usive)?|not\s+included|not\s+covered|by\s+consignee|by\s+shipper|on\s+(consignee|shipper)\s+account)\b/i],['at-cost',/\b(at\s+cost|as\s+per\s+(actual|receipt|invoice)|actual\s+cost|reimburs\w*|cost\s+plus)\b/i],['tba',/\b(tba|tbc|to\s+be\s+(advised|confirmed)|subject\s+to)\b/i]];
const SKIP=/^\s*(sub\s*-?\s*total|grand\s*total|total(\s+(amount|charges?|cost|payable))?|nett?\s*total|amount\s+due|remarks?|notes?|validity|valid\s+(until|till|for)|terms?(\s+and\s+conditions)?|payment|dear\b|hi\b|hello\b|thanks?|thank\s+you|regards|best\b|subject\b|re:|quotation\s+(no|ref|number|date)|ref(erence)?\s*(no)?\s*:|date\s*:|attn|to\s*:|from\s*:|cc\s*:|tel|fax|email|mobile|page\s+\d)/i;

function parseItem(raw){
  let s=' '+String(raw||'').replace(/\s+/g,' ').trim()+' ';
  if(!s.trim()||SKIP.test(s))return null;
  // list markers: "1.", "(2)", "a)", "-", "•", or a bare row number before the fee name
  s=s.replace(/^\s*(?:\(?\d{1,3}[.)]|\d{1,3}\s+(?=[a-wyz]|x[a-z])|\(?[a-z][.)]|[-•*·–])\s*/i,' ');
  if(SKIP.test(s))return null;
  const st=STATUS.find(([,re])=>re.test(s));let status=st?st[0]:'';
  const am=amounts(s);
  if(!am.length&&!status)return null;
  let first=am[0];
  let desc=(first?s.slice(0,first.start):s).replace(/[\s:=\-–—@|]+$/,'').trim();
  if(!desc&&first)desc=s.slice(first.end).replace(/^[\s:=\-–—@|/]+/,'').replace(/(per|\/)\s*\S+/i,'').trim();
  desc=desc.replace(/\s*\b(rm|myr|usd|sgd)\s*$/i,'').trim();
  if(st){const cut=desc.replace(new RegExp(st[1].source,'i'),'').replace(/[\s:=\-–—@|,(]+$/,'').trim();if(cut&&/[a-z\p{L}]/iu.test(cut))desc=cut}
  if(!desc||!/[a-z\p{L}]/iu.test(desc))return null;
  if(status==='tba'&&am.length)status='';
  let qty=findQty(s),uom=findUom(s),rate=first?first.value:null,total=null,currency=(am.find(a=>a.currency)||{}).currency||'';
  if(am.length>=2){const last=am[am.length-1];
    if(qty&&Math.abs(rate*qty-last.value)<.06)total=last.value;
    else if(!qty&&am.length===2&&last.value>rate&&rate>0){const q=last.value/rate;if(Math.abs(q-Math.round(q))<.001&&q<=500){qty=Math.round(q);total=last.value}}
    else if(am.length>=3){const q=am[1].value;if(Math.abs(rate*q-last.value)<.06&&q<=500){qty=q;total=last.value}}}
  const warnings=[];
  if(status==='tba')warnings.push('Price to be advised');
  if(currency&&currency!=='MYR')warnings.push(currency+' rate — enter the exchange rate');
  return {description:desc.slice(0,300),rate,qty:qty||null,uom,total,currency:currency||'MYR',status,family:family(desc),raw:String(raw||'').trim().slice(0,300),warnings}
}
function splitCells(line){if(line.includes('\t'))return line.split('\t');if(/\s{3,}/.test(line.trim()))return line.trim().split(/\s{3,}/);return null}
function parseTable(rows){
  // header detection
  let head=-1,cols={};
  for(let i=0;i<Math.min(rows.length,6);i++){const r=rows[i].map(c=>norm(c));const d=r.findIndex(c=>/\b(desc|description|item|particulars?|charges?|fee|services?|details?)\b/.test(c));
    if(d>=0&&r.some((c,j)=>j!==d&&/\b(rate|price|amount|total|unit|cost|rm|usd|myr)\b/.test(c))){head=i;cols.d=d;r.forEach((c,j)=>{if(j===d)return;
      if(cols.q==null&&/^(qty|quantity|q ty|no of|units?|nos?)$/.test(c))cols.q=j;
      else if(cols.u==null&&/^(uom|unit|units|per|basis|unit of measure)$/.test(c))cols.u=j;
      else if(cols.r==null&&/(unit (price|rate|cost)|rate|price|cost per)/.test(c))cols.r=j;
      else if(cols.t==null&&/(amount|total|sub total|line total|net)/.test(c))cols.t=j;
      else if(cols.c==null&&/(currency|curr|ccy)/.test(c))cols.c=j});break}}
  const out=[];
  rows.forEach((r,i)=>{if(i<=head)return;const cells=r.map(c=>String(c||'').trim());if(!cells.some(Boolean))return;
    if(head<0){const it=parseItem(cells.join('   '));if(it)out.push(it);return}
    const desc=cells[cols.d]||'';if(!desc||SKIP.test(' '+desc+' '))return;
    const num=v=>{const a=amounts(' '+String(v||'')+' ');return a.length?a[0]:null};
    const r1=cols.r!=null?num(cells[cols.r]):null,t1=cols.t!=null?num(cells[cols.t]):null,q1=cols.q!=null?Number(String(cells[cols.q]).replace(/[^\d.]/g,''))||null:null;
    const st=STATUS.find(([,re])=>re.test(' '+cells.join(' ')+' '));
    let rate=r1?r1.value:null,qty=q1,total=t1?t1.value:null;
    if(rate==null&&total!=null)rate=qty?total/qty:total;
    if(rate==null&&!st)return;
    const currency=(cols.c!=null&&CUR[String(cells[cols.c]).toLowerCase().trim()])||(r1&&r1.currency)||(t1&&t1.currency)||'MYR';
    out.push({description:desc.slice(0,300),rate:rate!=null?Math.round(rate*10000)/10000:null,qty:qty||null,uom:normUom(cols.u!=null?cells[cols.u]:'')||findUom(desc),total,currency,status:st&&rate==null?st[0]:'',family:family(desc),raw:cells.join(' | ').slice(0,300),
      warnings:currency!=='MYR'?[currency+' rate — enter the exchange rate']:[]})});
  return out}
function parseText(text){
  const lines=String(text||'').replace(/\r/g,'').split('\n');
  const tab=lines.filter(l=>l.includes('\t')).length;
  if(tab>=2||(tab>=1&&lines.filter(l=>l.trim()).length<=2))return parseTable(lines.map(l=>l.split('\t')));
  const out=[];
  for(const line of lines){if(!line.trim())continue;
    const am=amounts(' '+line+' ');
    // "O/F usd350, THC 450, B/L 200" — several items on one line
    if(am.length>=2&&/[,;]/.test(line)){const parts=line.split(/[;,](?!\d{3}\b)/).map(x=>x.trim()).filter(Boolean);const items=parts.map(parseItem).filter(Boolean);if(items.length>=2){out.push(...items);continue}}
    const it=parseItem(line);if(it)out.push(it)}
  return out}

/* ── matching ── */
const PORT_ALIAS=[[/\b(port\s*klang|westports?|northport|pklg|pkg|klang)\b/i,'portklang'],[/\b(pasir\s*gudang|pgu)\b/i,'pasirgudang'],[/\b(penang|butterworth|pen)\b/i,'penang']];
function linePlaces(t){const out=new Set();for(const [re,k] of PORT_ALIAS)if(re.test(String(t||'')))out.add(k);return out}
function rowPlace(t){const m=/\bto\s+([a-z][a-z .&'-]{2,40})$/i.exec(String(t||'').split('\n')[0].replace(/\(.*?\)/g,' ').replace(/\s+/g,' ').trim());if(!m)return '';if(/^(pod|pol|port|destination|origin|site|door|dest|final\s+destination)$/i.test(m[1].trim()))return '';const k=PORT_ALIAS.find(([re])=>re.test(m[1]));return k?k[1]:norm(m[1])}
function PLACE_WORDS(p){const w=new Set([p]);for(const x of String(p).split(' '))if(x.length>=4&&!/^(sdn|bhd|resources|plantation|mill|factory|site|port)$/.test(x))w.add(x);return w}
function rowText(row){return String(row.name||'')+' '+String(row.description||'').split('\n')[0]}
/* 1C23: which end of the trip a charge belongs to. The supplier's own block ("Destination Charges (MYR) - Miri") says it
   for the quote line; the sheet's section or the row name says it for the row. BoilerMech ships out of Port Klang, so a
   sheet row that names Port Klang / Westports / the factory is an origin row. */
const DEST_RX=/\b(destination|import|discharge|arrival|pod|dthc)\b/i,ORIG_RX=/\b(origin|export|loading|pol|departure|othc)\b/i;
// 1D32: on an import job Port Klang and the factory are where the goods arrive
const HOME_RX=/\b(port\s*klang|pklg|pkl|westports?|northport|subang|bsb|boilermech|factory)\b/i;
function lineSide(line,dir){const s=String(line.section||'');if(DEST_RX.test(s))return 'dest';if(ORIG_RX.test(s))return 'orig';
  // the name says it itself: "Destination THC", "Import customs clearance", "DTHC"
  const n=root.BMFeeTypes?root.BMFeeTypes.classify(line.description).side:'';if(n==='DESTINATION')return 'dest';if(n==='ORIGIN')return 'orig';
  if(dir==='Import'){if(HOME_RX.test(String(line.description||''))&&(line.family||family(line.description))==='HAULAGE')return 'dest'}
  // a lorry line says itself which end it is: "DELIVERY TILL DOOR" is at the destination, "pick up / collection" at the factory
  const d=String(line.description||'')+' '+String(line.raw||'');const fam=line.family||family(line.description);
  if(fam==='HAULAGE'){const origin=/\b(port\s*klang|pklg|westports?|northport|from\s+(the\s+)?(factory|subang|bsb|boilermech))\b/i.test(d);
    if(/\bdeliver(y|ed)?\b/i.test(d)&&!/\bdelivery\s+order\b/i.test(d)&&!origin)return 'dest';
    if(/\b(pick\s*-?\s*up|collection)\b/i.test(d))return 'orig'}
  return ''}
function rowSide(row,dir){const sec=String(row.secName||'');if(DEST_RX.test(sec))return 'dest';if(ORIG_RX.test(sec))return 'orig';
  const t=String(row.name||'');if(DEST_RX.test(t)&&!ORIG_RX.test(t)&&!/\b(from|ex)\s+(port\s*klang|pklg|westports?|northport)\b/i.test(t))return 'dest';
  if(ORIG_RX.test(t))return 'orig';if(HOME_RX.test(t))return dir==='Import'?'dest':'orig';return ''}
// charges that are the same whichever end the supplier lists them under
const ANY_SIDE=new Set(['OCEAN_FREIGHT','INSURANCE','FUMIGATION','TAX','AIR_FREIGHT']);
const FT=()=>root.BMFeeTypes;
const BARE_LORRY=/^(?:\d\s*x\s*)?\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tonners?|ft|feet|foot|footers?|['\u2019\u2032])(?:\s*[,\/(]?\s*\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tonners?|ft|feet|foot|footers?)\)?)?(?:\s+(?:lorr(?:y|ies)|trucks?|trailers?))?$/i;
function score(line,row,aliases,dir){
  const ln=norm(line.description),rn=norm(row.name);
  if(ln&&rn&&ln===rn)return {score:1,kind:'exact',why:'Same wording'};
  const rt=rowText(row);
  // a learned pairing never overrides two different surcharge codes (an old LSS→LSF confirmation must not merge them again)
  const strict=new Set(['LSF','LSS']),f1=line.family||family(line.description),f2=family(rt),clash=f1!==f2&&(strict.has(f1)||strict.has(f2))&&f1&&f2;
  if(clash)return {score:0,kind:'weak',why:(FAMILY_LABEL[f1]||f1)+' ≠ '+(FAMILY_LABEL[f2]||f2)};
  if(aliases&&ln&&aliases.has(ln)&&aliases.get(ln).has(rn))return {score:.99,kind:'learned',why:'Matched before by your team'};
  let s=0;const fa=line.family||family(line.description),fb=family(rt);const why=[];
  // 1D32: the same map of fee names as the invoice check decides first — two different fees never share a row
  const same=FT()?FT().sameFee(line.description,row.name):null;
  // 1D51: "3 tonner", "24 footer": a lorry by its size and nothing else is the job's row for that lorry
  const QC0=root.BMQuoteCalc,size1=t=>{const s=String(t||'').trim();return BARE_LORRY.test(s)||!!(QC0&&QC0.lorryOf&&FT())&&!FT().classify(s).types.length&&!!QC0.lorryOf(s)};
  if(QC0&&QC0.sameLorry&&(size1(line.description)||size1(row.name))&&[line.description,row.name].every(t=>size1(t)||FT()&&FT().classify(t).types.join()==='TRANSPORT')){
    const w=[line.description,row.name].map(t=>size1(t)&&!/lorr|truck|trailer/i.test(t)?t+' lorry':t),v=w.map(QC0.lorryOf);if(v[0]&&v[1])return QC0.sameLorry(w[0],w[1])?{score:v[0]===v[1]?.92:.9,kind:'strong',why:'The same lorry'}:{score:0,kind:'weak',why:'Another lorry'}}
  if(same==='')return {score:0,kind:'weak',why:'Another fee: '+(FT().label(line.description)||'')};
  if(same==='extra')return {score:.3,kind:'weak',why:'Charged beside this fee'};
  // 1D47: the price of a 10T lorry never fills the row of the 40ft one; "20T, 40ft" and "40 ft, below 22T" are one lorry
  const QC=root.BMQuoteCalc,road=(same==='same'||same==='related')&&QC&&QC.sameLorry?QC.sameLorry(line.description,row.name):null;

  if(road===false)return {score:0,kind:'weak',why:'Another lorry'};
  // 1D51: the price of a 20ft container never fills the row of the 40HC
  const bx=QC&&QC.boxesOf?[QC.boxesOf({type:line.description,uom:line.uom}),QC.boxesOf({type:row.name})]:[[],[]],two=bx[0].length>0&&bx[1].length>0;
  if(two&&!bx[0].some(x=>bx[1].some(y=>x.slice(0,2)===y.slice(0,2))))return {score:0,kind:'weak',why:'Another container size'};
  const near=two&&!bx[0].some(x=>bx[1].some(y=>x===y||x.slice(0,2)===y.slice(0,2)&&(x==='40'||y==='40')));
  // 1C23: a Miri destination charge never fills a Port Klang (origin) row — and the other way round
  const ls=lineSide(line,dir);if(ls&&!ANY_SIDE.has(fa)){const rs=rowSide(row,dir)||(dir==='Import'?'dest':'');if(rs!==ls&&(ls==='dest'||rs==='dest'))return {score:0,kind:'weak',why:ls==='dest'?'Destination charge — this row is not a destination row':'Origin charge — this row is a destination row'}}
  if(same==='same'){s+=.55;why.push(FT().label(row.name))}
  else if(fa&&fb){if(fa===fb){s+=.55;why.push(FAMILY_LABEL[fa]||fa)}else s-=.35}
  const sim=similarity(line.description,rt);s+=.45*sim;if(sim>=.5)why.push('similar wording');
  if(same==='same'&&s<.7)s=.7;if(road&&s<.9)s=QC.lorryOf(line.description)===QC.lorryOf(row.name)?.9:.86;
  const ea=equip(line.description+' '+(line.uom||'')),eb=equip(rt);
  if(ea.containers.size&&eb.containers.size){const both=[...ea.containers].some(c=>eb.containers.has(c));s+=both?.08:-.3;if(!both)why.push('different container')}
  if(ea.lcl!==eb.lcl&&(ea.lcl||eb.lcl)&&(ea.containers.size||eb.containers.size))s-=.12;
  // a job with a row for the lowbed and another for the low loader: each price goes to its own word
  if(road&&QC.isBed&&QC.isBed({type:line.description})!=null&&QC.isBed({type:row.name})!=null&&QC.isBed({type:line.description})!==QC.isBed({type:row.name}))s=Math.min(s,.91);
  // a row for one place ("Transportation to SOP Resources Miri") is not a line for another place
  const pr=rowPlace(row.name),ltxt=line.description+' '+(line.raw||''),pl=linePlaces(ltxt);let place=0;
  if(pr){const lw=' '+norm(ltxt)+' ';const hit=pl.has(pr)||[...PLACE_WORDS(pr)].some(w=>lw.includes(' '+w+' '));
    if(hit){s+=.12;place=1;why.push('same place')}else if(pl.size||/\bto\s*:?\s+[A-Z]|[a-z)]\s+[-–]\s+[A-Z]/.test(ltxt)){s-=.22;why.push('different place')}}
  // same family but hardly any shared wording: a reviewer should look at it
  if(same!=='same'&&fa&&fa===fb&&sim<.12&&!place&&s>=.55)s=.54;
  if(near)s=Math.min(s,.5);   // 40GP beside 40HC: looked at first
  if(same==='related'&&!road)s=Math.max(.5,Math.min(FT().classify(line.description).types.some(k=>FT().classify(row.name).types.includes(k))?.74:.62,s));   // a bundle, or a part of one: looked at first
  s=Math.max(0,Math.min(.97,s));
  return {score:s,kind:s>=.8?'strong':s>=.55?'good':s>=.38?'check':'weak',why:why.join(' · ')}}
function assign(lines,rows,aliases,dir){
  // SST is the supplier's own line under the totals; an import duty is a fee of the job like any other
  const sst=l=>l.family==='TAX'&&!(FT()&&FT().classify(l.description).types.some(t=>t!=='VAT'));      // 1D62: nor is an airport tax
  const pairs=[];lines.forEach((l,i)=>{if(sst(l))return;rows.forEach((r,j)=>{const sc=score(l,r,aliases,dir);if(sc.score>=.38)pairs.push({i,j,...sc})})});
  pairs.sort((a,b)=>b.score-a.score||a.i-b.i);
  const usedL=new Set(),usedR=new Set(),res=lines.map(()=>null);
  for(const p of pairs){if(usedL.has(p.i)||usedR.has(p.j))continue;usedL.add(p.i);usedR.add(p.j);res[p.i]={row:p.j,score:p.score,kind:p.kind,why:p.why}}
  // 1D52: what is left on both sides and is often one work ("Forwarding fee", "Customs clearance"): offered, to be looked at
  if(FT()&&FT().soft){const L=lines.map((l,i)=>i).filter(i=>!usedL.has(i)&&!sst(lines[i])&&(lines[i].rate!=null||lines[i].status)),free=rows.map((r,j)=>j).filter(j=>!usedR.has(j)),QC=root.BMQuoteCalc,ok=(i,j)=>FT().soft(lines[i].description,rows[j].name)&&(()=>{const s=lineSide(lines[i],dir),r=rowSide(rows[j],dir);return !(s&&r&&s!==r)})()&&!(QC&&QC.boxesOf&&(a=>b=>a.length&&b.length&&!a.some(x=>b.some(y=>x.slice(0,2)===y.slice(0,2))))(QC.boxesOf({type:lines[i].description}))(QC.boxesOf({type:rows[j].name})));
    for(const i of L){const J=free.filter(j=>ok(i,j));if(J.length===1&&L.filter(k=>ok(k,J[0])).length===1&&!usedR.has(J[0])){usedL.add(i);usedR.add(J[0]);res[i]={row:J[0],score:.5,kind:'check',why:`${FT().label(lines[i].description)}: often the same work as ${FT().label(rows[J[0]].name)}. Look at it`}}}}
  return lines.map((l,i)=>{const alts=pairs.filter(p=>p.i===i).slice(0,4).map(p=>({row:p.j,score:p.score,kind:p.kind}));
    if(sst(l))return {row:null,action:'skip',kind:'tax',score:0,why:'Tax line — enter SST in the supplier totals',alts};
    if(res[i])return {...res[i],action:'match',alts};
    return {row:null,action:l.rate==null&&!l.status?'skip':'new',kind:'new',score:0,why:alts.length?'Closest rows are already taken':'No similar fee in the sheet',alts}})}

/* ── which section should a new row go to ── */
const SECTION_HINTS={OCEAN_FREIGHT:/ocean|sea|freight|port to port/i,BUNKER:/ocean|sea|freight/i,LSF:/ocean|sea|freight/i,LSS:/ocean|sea|freight/i,ECRS:/ocean|sea|freight/i,RATE_RESTORATION:/ocean|sea|freight/i,RECOVERY:/ocean|sea|freight|local|destination/i,CHANNEL:/port|terminal|local|destination|handling/i,ADJUSTMENT:/ocean|sea|freight/i,WAR_CONGESTION:/ocean|sea|freight/i,PEAK_GRI:/ocean|sea|freight/i,
 THC:/thc|terminal|handling/i,THC_INCREASE:/thc|terminal/i,GATE_DEPOT:/thc|terminal|depot|handling/i,CFS_LCL:/lcl|cfs|handling|terminal/i,CMC:/thc|terminal|handling|other/i,
 BILL_OF_LADING:/doc|b\/l|bill/i,EDI:/doc|edi/i,DOCUMENTATION:/doc/i,SEAL:/doc|seal|other/i,VGM:/doc|vgm|other/i,CUSTOMS:/custom|forward/i,DELIVERY_ORDER:/import|destination|d\/o/i,PORT_CHARGES:/port|import|destination/i,
 HAULAGE:/transport|haul|truck|land|deliver|factory|site|lorry/i,TOLL:/transport|haul|truck|land/i,WAITING:/transport|haul|truck|standby/i,PERMIT_ESCORT:/permit|escort|route|transport|haul/i,
 CRANE:/crane|lift|site|unload/i,STUFFING:/stuff|handling|factory|crane/i,STORAGE:/storage|warehouse|demurrage/i,FUMIGATION:/fumig|insurance/i,INSURANCE:/insurance|fumig/i};
const SECTION_DEFAULT={OCEAN_FREIGHT:'Port to Port / Ocean Freight',BUNKER:'Port to Port / Ocean Freight',LSF:'Port to Port / Ocean Freight',LSS:'Port to Port / Ocean Freight',ECRS:'Port to Port / Ocean Freight',RATE_RESTORATION:'Port to Port / Ocean Freight',RECOVERY:'Port to Port / Ocean Freight',CHANNEL:'THC / Terminal / Handling',ADJUSTMENT:'Port to Port / Ocean Freight',WAR_CONGESTION:'Port to Port / Ocean Freight',PEAK_GRI:'Port to Port / Ocean Freight',
 THC:'THC / Terminal / Handling',THC_INCREASE:'THC / Terminal / Handling',GATE_DEPOT:'THC / Terminal / Handling',CFS_LCL:'THC / Terminal / Handling',CMC:'THC / Terminal / Handling',BILL_OF_LADING:'Documentation / B/L / EDI',EDI:'Documentation / B/L / EDI',
 DOCUMENTATION:'Documentation / B/L / EDI',SEAL:'Documentation / B/L / EDI',VGM:'Documentation / B/L / EDI',CUSTOMS:'Forwarding / Customs',DELIVERY_ORDER:'Destination Port / Import',PORT_CHARGES:'Destination Port / Import',
 HAULAGE:'Land to Land (Port Klang)',TOLL:'Land to Land (Port Klang)',WAITING:'Land to Land (Port Klang)',PERMIT_ESCORT:'Land to Land (Port Klang)',CRANE:'Crane / Heavy Lift',STUFFING:'Crane / Heavy Lift',STORAGE:'Storage / Demurrage',FUMIGATION:'Fumigation / Insurance',INSURANCE:'Fumigation / Insurance'};
function suggestSection(line,sections,dir){
  let fam=line.family||family(line.description);const QC=(typeof window!=='undefined'?window:globalThis).BMQuoteCalc;
  if((!fam||fam==='CRANE')&&QC&&QC.lorryOf&&/\d/.test(QC.lorryOf(line.description)))fam='HAULAGE';      // 1D53: "HIAB 10T", "Lorry 10T with crane" is a lorry: with the other lorries, not under Crane
  // 1C23: the supplier's own block (“Destination Charges (MYR) - Miri”, “Origin charges”) decides the side of the trip
  const side=lineSide({...line,family:fam},dir);
  if(side&&fam!=='OCEAN_FREIGHT'){const rx=side==='dest'?/\b(destination|import|discharge|pod|arrival)\b/i:/\b(origin|export|loading|pol|departure)\b/i;
    const sec=sections.find(s=>rx.test(s.name));if(sec)return {id:sec.id,name:sec.name};
    return {id:'',name:side==='dest'?'Destination Charges':'Origin Charges'}}
  if(fam){for(const sec of sections)if((sec.rows||[]).some(r=>family(rowText(r))===fam))return {id:sec.id,name:sec.name}}
  const hint=SECTION_HINTS[fam];if(hint){const sec=sections.find(s=>hint.test(s.name));if(sec)return {id:sec.id,name:sec.name}}
  const name=SECTION_DEFAULT[fam]||'Other charges';let sec=sections.find(s=>norm(s.name)===norm(name));
  // 1D32: the section of the charges at the job's own end takes it, before a new section is made for one fee
  if(!sec&&!['OCEAN_FREIGHT','AIR_FREIGHT','HAULAGE','INSURANCE','FUMIGATION'].includes(fam))sec=sections.find(s=>(dir==='Import'?/\b(destination|import|arrival|local|port\s+klang)\b/i:/\b(origin|export|departure|local|port\s+klang)\b/i).test(s.name)&&!/\b(haul|transport|land|truck)/i.test(s.name));
  return sec?{id:sec.id,name:sec.name}:{id:'',name}}

/* ── like-for-like: compare suppliers on the same scope ── */
function median(v){const a=[...v].sort((x,y)=>x-y);if(!a.length)return 0;const m=a.length>>1;return a.length%2?a[m]:(a[m-1]+a[m])/2}
function likeForLike(rows,supplierIds){
  // rows: [{name, cells:{[sid]:{price:number|null, na:boolean}}}]
  const out={},active=supplierIds.filter(id=>rows.some(r=>r.cells[id]&&r.cells[id].price!=null));
  for(const id of supplierIds)out[id]={priced:0,count:0,missing:[],gap:0,comparable:0,common:0};
  const commonRows=rows.filter(r=>active.length>1&&active.every(id=>r.cells[id]&&r.cells[id].price!=null));
  for(const r of rows){
    for(const id of supplierIds){const c=r.cells[id]||{};const o=out[id];
      if(c.price!=null){o.priced+=c.price;o.count++;continue}
      if(c.na)continue;
      const others=active.filter(x=>x!==id).map(x=>r.cells[x]).filter(x=>x&&x.price!=null).map(x=>x.price);
      if(others.length){const est=median(others);o.missing.push({name:r.name,estimate:est,min:Math.min(...others),max:Math.max(...others)});o.gap+=est}}}
  for(const id of supplierIds){const o=out[id];o.priced=Math.round(o.priced*100)/100;o.gap=Math.round(o.gap*100)/100;o.comparable=Math.round((o.priced+o.gap)*100)/100;
    o.common=Math.round(commonRows.reduce((a,r)=>a+r.cells[id].price*(active.includes(id)?1:0),0)*100)/100}
  const best=k=>{const c=active.filter(id=>out[id].count>0);if(c.length<2)return null;return c.reduce((a,b)=>out[b][k]<out[a][k]?b:a)};
  return {suppliers:out,active,commonRows:commonRows.length,bestComparable:best('comparable'),bestCommon:commonRows.length?best('common'):null}}

const api={lineSide,rowSide,norm,family,FAMILY_LABEL,equip,tokens,similarity,normUom,amounts,parseItem,parseText,parseTable,score,assign,suggestSection,likeForLike,median,rowText};
root.BMQuoteAligner=api;
})(typeof window!=='undefined'?window:globalThis);
