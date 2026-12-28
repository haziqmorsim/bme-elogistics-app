/* BoilerMech 1D32 — what a fee is, by its name: the browser's copy of fee_map.py (the map the invoice check, the price
   history and Master List use). "Map supplier quote" asks it before it puts a supplier's price on a fee of the job:
   "Freight surcharge" is not the ocean freight, "B/L amendment" is not the B/L fee, "Surrender B/L" is the telex release.
   TYPES, SECONDARY, NOISE and SUB must stay identical to fee_map.py — tests/python/test_v1d32.py compares the two, and the
   answers for some hundred names. No DOM; sizes, vehicles and places are judged by quote_aligner.js itself. */
(function(root){'use strict';
const TYPES=[
 ["REMOTE_AREA","Outskirt / remote area surcharge","\\bOUTSKIRT\\b|\\bREMOTE\\s+AREA\\b|\\bOUT\\s+OF\\s+TOWN\\b|\\bOUTSTATION\\b"],
 ["ADDITIONAL_JOB","Call-out / additional job","\\bCALL\\s*-?\\s*OUT\\b|\\bADDITIONAL\\s+(?:JOB|WORK)\\b"],
 ["AIRPORT","Airport fee","\\bAIRPORT\\s+(?:FEES?|CHARG\\w*|TAX|HANDLING)\\b"],
 ["FREE_ZONE","Free zone (FCZ / FTZ) fee","\\bFCZ\\b|\\bFTZ\\b|\\bFREE\\s+(?:COMMERCIAL|TRADE|INDUSTRIAL)\\s+ZONE\\b"],
 ["BREAKBULK","Breakbulk handling","\\bBREAK\\s*-?\\s*BULK\\b"],
 ["TOLL","Toll / parking","\\bTOLLS?\\b|\\bPARKING\\b"],
 ["THC_RATE_INCREASE","THC rate increase","\\b(?:THC|TERMINAL\\s+HANDLING(?:\\s+CHARG\\w*)?)\\s+RATE\\s+INCREASE\\b"],
 ["RATE_RESTORATION","Rate restoration surcharge","\\bRATE\\s+RESTORATION\\b|\\bRRS?\\b(?=.*SURCHARGE)|^RR$|(?<=[/+&,])\\s*RR\\b|\\bRR\\s*(?=[/+&,])"],
 ["FREIGHT_RATE_SURCHARGE","Freight rate surcharge","\\bFREIGHT\\s+(?:RATE\\s+)?SURCHARGES?\\b"],
 ["HAULAGE_RECOVERY","Haulage recovery surcharge","\\b(?:HAULAGE|HUALAGE|TRANSPORT)\\s+RECOVERY\\b"],
 ["AGENCY_RECOVERY","Agency recovery cost","\\bAGENCY\\s+RECOVERY\\b"],
 ["EMERGENCY_SURCHARGE","Emergency bunker / cost recovery surcharge","\\bEMERGENCY\\s+(?:BUNKER|FUEL|COST\\s+RECOVERY|RECOVERY)\\b|\\bEBS\\b|\\bBRS\\b|\\bECRS\\b|\\bEFS\\b"],
 ["LOW_SULPHUR_FUEL","Low sulphur fuel (LSF)","\\bLSF\\b|\\bLOW\\s+SUL(?:PH|F)UR\\s+FUEL\\b"],
 ["LOW_SULPHUR","Low sulphur surcharge (LSS)","\\bLSS\\b"],
 ["LOW_SULPHUR_ANY","Low sulphur surcharge","\\bLOW\\s+SUL(?:PH|F)UR\\b"],
 ["BAF","Bunker adjustment factor","\\bBAF\\b|\\bBUNKER\\b|\\bBUC\\b"],
 ["TAF","Transport adjustment factor","\\bTRANSPORT\\s+ADJUSTMENT\\s+FACTOR\\b|\\bTAF\\b"],
 ["FAF","Fuel adjustment factor","\\bFAF\\b|\\bFUEL\\s+(?:ADJUSTMENT|SURCHARGE)\\b|\\bFSC\\b"],
 ["CAF","Currency adjustment factor","\\bCAF\\b|\\bCURRENCY\\s+ADJUSTMENT\\b"],
 ["GRI","General rate increase","\\bGRI\\b|\\bGENERAL\\s+RATE\\s+INCREASE\\b"],
 ["PEAK_SEASON","Peak season surcharge","\\bPSS\\b|\\bPEAK\\s+SEASON\\b"],
 ["WAR_RISK","War risk surcharge","\\bWRS\\b|\\bWAR\\s+RISK\\b"],
 ["CONGESTION","Congestion surcharge","\\bCONGESTION\\b"],
 ["ISPS","ISPS / security surcharge","\\bISPS\\b|\\bSECURITY\\s+SURCHARGE\\b|\\bCARRIER\\s+SECURITY\\b|\\bPORT\\s+(?:FACILITY\\s+)?SECURITY\\b|\\bCSF\\b"],
 ["IMBALANCE","Container imbalance surcharge","\\bCIC\\b|\\bEIS\\b|\\b(?:CONTAINER|EQUIPMENT)\\s+IMBALANCE\\b"],
 ["CANAL","Canal surcharge (Suez / Panama)","\\b(?:SUEZ|PANAMA)\\s+(?:CANAL|SURCHARGE)\\b|\\bCANAL\\s+(?:SURCHARGE|TRANSIT|FEES?|CHARG\\w*)\\b"],
 ["EMISSION","Emission surcharge (EU ETS / ECA)","\\bETS\\b|\\bECA\\b|\\bEMISSIONS?\\b|\\bCARBON\\s+(?:SURCHARGE|TAX|LEVY)\\b"],
 ["SABAH_SURCHARGE","Sabah surcharge","\\bSABAH\\s+(?:PORT\\s+)?SURCHARGE\\b"],
 ["COST_RECOVERY","Operation cost recovery surcharge","\\b(?:OP[AE]RATION(?:AL)?\\s+)?COST\\s+RECOVERY\\b|^\\s*OCRS?\\s*(?:SURCHARGES?|CHARGES?|FEES?)?\\s*$"],
 ["OVERLENGTH","Overlength surcharge","\\bOVER\\s*LENG(?:TH|HT)\\b|\\bLONG\\s+LENG(?:TH|HT)\\b"],
 ["OVERWEIGHT","Overweight surcharge","\\bOVER\\s*WEIGHT\\b|\\bHEAVY\\s*LIFT\\s+SURCHARGE\\b"],
 ["OOG_INSPECTION","OOG inspection / survey","\\b(?:OOG|OUT\\s+OF\\s+GAUGE)\\s+(?:INSPECTION|SURVEY\\w*)\\b|\\bINSPECTION\\b(?=.*\\b(?:OOG|OUT\\s+OF\\s+GAUGE)\\b)"],
 ["OOG","Out of gauge (OOG) surcharge","\\bOOG\\b|\\bOUT\\s+OF\\s+GAUGE\\b|\\bOVER\\s*(?:WIDTH|HEIGHT|DIMENSION)\\b"],
 ["DG_SUBMISSION","DG submission / port approval","\\bDG\\s+(?:SUBMISSION|APPROVAL|DECLARATION|PERMIT)\\b|\\bLPK\\b|\\bLEMBAGA\\s+PELABUHAN\\b"],
 ["DG_SURVEY","DG survey / inspection","\\bDG\\s+(?:SURVEY\\w*|CARGO\\s+INSPECTION|INSPECTION)\\b"],
 ["DG_SURCHARGE","DG surcharge","\\bDG\\s+(?:SURCHARGE|FEE|CHARG\\w*)\\b|\\bDANGEROUS\\s+GOODS?\\s+SURCHARGE\\b|\\bIMO\\s+SURCHARGE\\b"],
 ["CONTAINER_MAINTENANCE","Container maintenance (CMC)","\\bCMC\\b|\\bCONTAINER\\s+MAINT[AE]N[AE]NCE\\b"],
 ["CHANNEL_MAINTENANCE","Channel maintenance","\\bCHANNEL\\s+MAINT[AE]N[AE]NCE\\b"],
 ["CONTAINER_CLEANING","Container cleaning / ARC","\\bCLEANING\\b|\\bWASHING\\b|\\bARC\\b"],
 ["CARGO_TRACKING_NOTE","Cargo tracking note (ECTN / BSC)","\\bECTN\\b|\\bBSC\\b|\\bCARGO\\s+TRACKING\\s+NOTE\\b|\\bBORDEREAU\\b"],
 ["SEAL","Container seal","\\bSEALS?\\b"],
 ["VGM","VGM / SOLAS weighing","\\bVGM\\b|\\bSOLAS\\b|\\bSOLAR\\s+(?:CHARG\\w*|FEES?)\\b|\\bVERIFIED\\s+GROSS\\s+MASS\\b|\\bWEIGH(?:T|ING)?\\s*BRIDGE\\b"],
 ["TELEX","Telex / surrender release","\\bTELEX\\b|\\bSURRENDER\\w*\\b|\\bEXPRESS\\s+RELEASE\\b"],
 ["SMK","SMK (customs e-declaration)","\\bSMK\\b"],
 ["EDI","EDI / Dagang Net","\\bEDI\\b|\\bDAGANG\\s*NET\\b|\\bE\\s*-\\s*DECLARATION\\b"],
 ["AIR_WAYBILL","Air waybill (AWB)","\\b[HM]?\\s?AWB\\b|\\bAIR\\s*-?\\s*WAY\\s*-?\\s*BILL\\b"],
 ["BILL_OF_LADING","Bill of lading (B/L)","\\bB\\s*[/-]\\s*L\\b|\\bBL\\b|\\bBILL\\s+OF\\s+LADING\\b|\\bBOL\\b|\\bSEA\\s*WAY\\s*BILL\\b|\\bHOUSE\\s+B/L\\b|\\bMASTER\\s+B/L\\b"],
 ["DELIVERY_ORDER","Delivery order (D/O)","\\bD\\s*/\\s*O\\b|\\bDELIVERY\\s+ORDER\\b|\\bOF\\s+DO\\b"],
 ["AMS","AMS cargo filing (USA)","\\bAMS\\b"],
 ["ENS","ENS cargo filing (EU)","\\bENS\\b|\\bENTRY\\s+SUMMARY\\b|\\bICS2\\b"],
 ["ISF","ISF cargo filing (USA)","\\bISF\\b"],
 ["MANIFEST","Manifest","\\bMANIFEST\\b"],
 ["EFC","EFC","\\bE\\s*[/.-]?\\s*F\\s*[/.-]?\\s*C\\b"],
 ["GATE_PASS","Gate pass","\\bGATE\\s+PASS\\b"],
 ["JETTY","Jetty charges","\\bJETTY\\b"],
 ["CUSTOMS_EXAMINATION","Customs examination / inspection","\\bEXAMIN\\w*\\b|\\bCUSTOMS?\\s+(?:INSPECTION|ATTENDANCE)\\b|\\bSSR\\b|\\bATTENDANCE\\b"],
 ["CUSTOMS_DECLARATION","Customs declaration (K1 / K2 / K8)","\\bDECLARATION\\b|\\bK[12389]\\b(?!\\s+(?:[A-Z]+\\s+){0,2}CLEARANCE)(?<!CLEARANCE K[12389])(?<!CLEARANCE \\(K[12389])|\\bCUSTOMS?\\s+FORMS?\\b"],
 ["CUSTOMS_CLEARANCE","Customs clearance / brokerage","\\bCUSTOMS?\\s+(?:CLEARANCE|BROKERAGE|FORMALIT\\w*)\\b|\\bCLEARANCE\\b"],
 ["IMPORT_DUTY","Import duty / tax","\\bIMPORT\\s+DUTY\\b|\\bDUT(?:Y|IES)\\b"],
 ["VAT","VAT / GST / sales tax","\\bVAT\\b|\\bGST\\b|\\bSST\\b|\\bSALES\\s+TAX\\b|^TAX$|\\bTAX\\s+CODE\\b"],
 ["INSURANCE","Insurance","\\bINSURANCE\\b|\\bINS\\b|\\bPREMIUM\\b"],
 ["PHYTOSANITARY","Phytosanitary certificate","\\bPHYTO\\w*\\b"],
 ["CERTIFICATE_OF_ORIGIN","Certificate of origin (C/O)","\\bCERTIFICATE\\s+OF\\s+ORIGIN\\b|\\bCOO\\b|\\bC\\s*/\\s*O\\s+(?:APPLICATION|FEES?|CHARG\\w*|CERTIFICATE|ENDORSE\\w*|FORM)\\b|^\\s*C\\s*/\\s*O\\s*$"],
 ["EXTRA_DROP","Extra drop","\\bEXTRA\\s+DROP\\b"],
 ["ISPM","ISPM-15 certificate","\\bISPM\\b(?!.*\\bFUMIGAT)"],
 ["FUMIGATION","Fumigation","\\bFUMIGAT\\w*\\b"],
 ["SURVEY","Survey","\\bSURVEY\\w*\\b"],
 ["DOCUMENTATION","Documentation","\\bDOC(?:S|UMENT\\w*)?\\b"],
 ["FORWARDING","Forwarding","\\bFORWARD\\w*\\b|\\bFWDG\\b|\\bFWD\\b"],
 ["AGENCY","Agency / shipping agent","\\bAGENCY\\b|\\bSHIPPING\\s+AGENT\\b"],
 ["LIFT_ON_OFF","Lift on / lift off","\\bLIFT\\s*-?\\s*(?:ON|OFF)\\b|\\bLOLO\\b|\\bL\\s*/\\s*[OF]\\b|\\bLIFTING\\b"],
 ["DEPOT_GATE","Depot gate","\\bDEPO[TH]?\\s+GATE\\b|\\bGATE\\s+(?:IN|OUT|CHARG\\w*)\\b|\\bDEPOT\\s+(?:CHARG\\w*|FEES?)\\b|^DEPOT$"],
 ["WAITING","Waiting / standby","\\b(?:LORRY|TRUCK|TRAILER|VEHICLE)\\s+DETENTION\\b|\\bDETENTION\\s+(?:OF\\s+)?(?:THE\\s+)?(?:LORRY|TRUCK|TRAILER|VEHICLE)\\b"],
 ["DETENTION","Detention","\\bDETENTION\\b"],
 ["DEMURRAGE","Demurrage","\\bDEMURRAGE\\b"],
 ["WAITING","Waiting / standby","\\bWAITING\\b|\\bSTANDBY\\b|\\bSTAND\\s+BY\\b|\\bOVERNIGHT\\b"],
 ["STUFFING","Stuffing / unstuffing","\\b(?:UN)?STUFF\\w*\\b|\\bLOADING\\s+INTO\\s+CONTAINER\\b|\\bDEVANNING\\b|\\bVANNING\\b"],
 ["LOADING_UNLOADING","Loading / unloading labour","\\b(?:UN)?LOADING\\b|\\bLABOU?R\\b|\\bRIGGERS?\\b|\\bMANPOWER\\b"],
 ["CRANE","Crane hire","\\bCRANES?\\b|\\bCRAN(?:AGE|GE)\\b|\\bHIAB\\b"],
 ["FORKLIFT","Forklift","\\bFORK\\s*LIFTS?\\b"],
 ["LASHING","Lashing / securing","\\bLASHING\\b|\\bSECURING\\b|\\bCHOCKING\\b|\\bDUNNAGE\\b"],
 ["PACKING","Packing / crating","\\bPACKING\\b|\\bPALLETI[SZ]\\w*\\b|\\bCRATING\\b|\\bWOODEN\\s+(?:CASE|CRATE|BOX)\\w*\\b"],
 ["THC","Terminal handling (THC)","\\bTHC\\b|\\bTERMINAL\\s+HANDLING\\b|\\bTERMINAL\\s+CHARG\\w*\\b"],
 ["LOCAL_CONTAINER_HANDLING","Local container handling (LCHC)","\\bLOCAL\\s+CONTAINER\\s+HANDLING\\b|\\bLCHC\\b"],
 ["LCL_HANDLING","LCL / CFS handling","\\b(?:LOCAL\\s+)?L\\.?\\s?C\\.?\\s?L\\.?\\s*(?:HANDLING|CHARG\\w*)|\\bCFS\\b"],
 ["PORT_CHARGES","Port charges / port dues","\\bPORT\\s+(?:CHARG\\w*|DUES?)\\b|\\bWHARFAGE\\b"],
 ["LOCAL_CHARGES","Local charges","\\bLOCAL\\s+CHARG\\w*\\b"],
 ["WAREHOUSE_HANDLING","Warehouse handling","\\bWAREHOUSE\\s+HANDLING\\b"],
 ["HANDLING","Handling","\\bHANDLING\\b|\\bHANDLE\\b"],
 ["STORAGE","Storage / warehouse","\\bST(?:OR|RO)AGE\\b|\\bWAREHOUS\\w*\\b"],
 ["ESCORT","Escort","\\bESCORT\\b"],
 ["PERMIT","Permit","\\bPERMIT\\b|\\bJPJ\\b|\\bAPAD\\b"],
 ["AIR_FREIGHT","Air freight","\\bAIR\\s*FREIGHT\\b|\\bAIR\\s+CARGO\\b"],
 ["OCEAN_FREIGHT","Ocean / sea freight","\\b(?:OCEAN|SEA|DOMESTIC|COASTAL|BARGE|VESSEL|BASIC|MAIN|MARINE)\\s+FREIGHT\\b|\\bSEAFREIGHT\\b|\\bTRANSPORT\\w*\\s*\\(\\s*SEA\\s*\\)|(?<!ROAD )(?<!LAND )(?<!INLAND )(?<!AIR )\\bFREIGHT\\b(?!\\s+(?:COLLECT|PREPAID|FORWARD|RATE))|\\bDIRECT\\s+LOADING(?:\\s+TO\\s+VESSEL)?\\b|\\bSHIPPING\\s+CHARG\\w*\\b|\\bPORT\\s+TO\\s+PORT\\b|\\bDOOR\\s+TO\\s+PORT\\b|\\bLINER\\s+TERMS?\\b|\\bCY\\s*/\\s*CY\\b|^\\s*BARGE(?:\\s+(?:CHARTER|HIRE|CHARG\\w*|FEES?))?\\s*$"],
 ["TRANSPORT","Land transport / haulage","\\bTRANSPORT\\w*\\b|\\bH(?:AU|UA)L(?:AGE|IER|ING)\\b|\\bTRUCK\\w*\\b|\\bLORR(?:Y|IES)\\b|\\bTRAILERS?\\b|\\bLOW\\s*-?\\s*(?:LOADER|BED)S?\\b|\\bPRIME\\s+MOVER\\b|\\bFLATBED\\w*\\b|\\bSELF\\s+LOADER\\b|\\bSIDE\\s*-?\\s*LOADER\\b|\\bLAST\\s+MILE\\b|\\bDELIVER(?:Y|IES|ED)\\b|\\bPICK\\s*-?\\s*UP\\b|\\bCOLLECTION\\b|\\bCARTAGE\\b|\\bDRAYAGE\\b|\\bINLAND\\b|\\bDOUBLE\\s+AXLE\\b|\\bROAD\\s+FREIGHT\\b|\\bINLAND\\s+FREIGHT\\b|\\bLINE\\s*-?\\s*HAUL\\b|\\bLAND\\s+(?:FREIGHT|TRANSPORT)\\b|\\bLAND\\s+TO\\s+LAND\\b|\\bPORT\\s+TO\\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\\b|\\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\\s+TO\\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\\b"],
 ["SHUNTING","Shunting / yard transfer","\\bSHUNT\\w*\\b|\\bTRANSFER\\s+TO\\s+(?:THE\\s+)?YARD\\b|\\bYARD\\s+TRANSFER\\b"],
 ["COURIER","Courier","\\bCOURIER\\b|\\bDHL\\b|\\bFEDEX\\b|\\bPOSTAGE\\b"],
 ["DISBURSEMENT","Disbursement","\\bDISBURSEMENTS?\\b"],
 ["CARGO_VALUE","Cargo value (not a fee)","^\\s*CARGO\\s+VALUE\\s*$|\\bVALUE\\s+OF\\s+(?:THE\\s+)?(?:CARGO|GOODS)\\b"],
 ["FOB_PACKAGE","FOB / port package","\\bFOB\\b"],
 ["ALL_IN","All-in / lump sum","\\bALL\\s*-?\\s*IN\\b|\\bLUMP\\s+SUM\\b|\\bPACKAGE\\s+(?:PRICE|RATE)\\b"],
 ["ADMIN","Administration fee","^\\s*ADMIN\\s*(?:FEES?|CHARG\\w*|COSTS?)?\\s*$"],
 ["OTHER","Other / service charges","^(?:OTHER|MISC\\w*|SUNDRY|SERVICE)\\s+(?:CHARG\\w*|FEES?|COSTS?|ITEMS?)$|\\bMISCELLANEOUS\\b|\\bSUNDRIES\\b"]];
const SECONDARY=new Set(["DG_SURCHARGE", "OOG"]),NOISE=new Set(["ADMIN", "ALL", "AND", "AT", "BY", "CHARGE", "CHARGER", "CHARGERS", "CHARGES", "CHG", "CHGS", "COST", "COSTS", "FEE", "FEES", "FOR", "IN", "INCLUDED", "MYR", "NOT", "OF", "ON", "ONE", "PER", "PROVIDE", "RM", "SERVICE", "SERVICES", "SUPPLY", "SURCHARGE", "SURCHARGES", "THE", "TRIP", "TRIPS", "USD", "WAY", "WITH"]),SUB=new Set(["ADDITIONAL", "AMEND", "AMENDMENT", "APPLICATION", "CANCELLATION", "CARPENTER", "CERTIFICATE", "CERTIFICATES", "CORRECTION", "COURIER", "DEMOBILIZATION", "EMPTY", "ENDORSEMENT", "EXPRESS", "EXTRA", "HOLIDAY", "MOBILISATION", "MOBILIZATION", "NIGHT", "OVERTIME", "PHARMACY", "REISSUE", "RETURN", "ROUND", "SPECIAL", "SUNDAY", "SURVEYOR", "SWITCH", "UNSTUFF", "UNSTUFFING", "URGENT", "WOODEN"]);
const RX=TYPES.map(([k,,p])=>[k,new RegExp(p)]),KEEP_PLACE=new Set(['PACKING','STORAGE','JETTY','CRANE','LIFT_ON_OFF','FORWARDING']);
const SURCHARGE=new Set('OVERWEIGHT OVERLENGTH HAULAGE_RECOVERY COST_RECOVERY AGENCY_RECOVERY EMERGENCY_SURCHARGE LOW_SULPHUR LOW_SULPHUR_FUEL LOW_SULPHUR_ANY BAF FAF CAF TAF GRI PEAK_SEASON WAR_RISK CONGESTION ISPS IMBALANCE CANAL EMISSION REMOTE_AREA FREIGHT_RATE_SURCHARGE RATE_RESTORATION THC_RATE_INCREASE'.split(' '));
const strip=(t,set)=>t.replace(new RegExp('^['+set+']+|['+set+']+$','g'),'');
const ROUTE_END=/\s+(?:-\s*)?(?:\d{1,2}\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)\b|\d{2}\s*['’′](?=\s|$)|\d+\s*(?:T|TON\w*|FT)\b|DATED\b|ON\s+\d|DO\s+\S+|D\/O\b|INV\b|\(|\+|,\s*(?:INCLUDED|INCL)\b|-\s+(?=[^-]*\d{3,})|,?\s*(?:INCL(?:UDED|UDING|USIVE)?|EXCL(?:UDED|UDING|USIVE)?)\.?\b|-\s*(?:OPEN\s*TOP|FLAT\s*RACK|HIGH\s*CUBE|DG\b|REEFER|DRY|GENERAL\s+PURPOSE|STANDARD)\b|-\s*(?:20|40|45)\b).*$/;
const NOT_A_PLACE=/^\s*(?:CARRY|LOAD|UNLOAD|DELIVER|PICK|COLLECT|MOVE|SHIFT|TRANSFER|LIFT|SUPPLY|PROVIDE|BE|THE\s+SITE\s+FOR)\b/;
function place(text){const EDGE=' "\\-·,.:;/';
 let t=strip(String(text||'').replace(/\s+/g,' '),EDGE).replace(/^(?:(?:20|40|45)\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)?\s+)+/,'');
 t=strip((' '+t).replace(ROUTE_END,''),EDGE);t=strip(t.replace(/^(?:POD|POL|PORT\s+OF\s+(?:DISCHARGE|LOADING|DESTINATION|ORIGIN)|DESTINATION|ORIGIN)\s*[,:\-]?\s+/,''),EDGE);
 const w=t.split(' ').filter(Boolean);while(w.length&&(NOISE.has(w[0])||['EX','FROM','-','ONE','WAY'].includes(w[0])))w.shift();
 return w.join(' ')}
/** the words about the fee itself: the route written behind or before them is taken off ("Transport BSB to Example Packing") */
function feePart(text){const s=' '+text+' ';
 let m=/\bFROM\s+(.+?)\s+(?:TO|→|->|=>)\s+(.+)$/.exec(s);if(m)return [s.slice(0,m.index),place(m[1])+' '+place(m[2])];
 m=/\s(?:→|->|=>)\s/.exec(s);if(m)return [s.slice(0,m.index).trim().split(/\s/)[0]||'',place(s.slice(0,m.index).trim().split(/\s/).slice(1).join(' '))+' '+place(s.slice(m.index+m[0].length))];
 m=/\sTO\s/.exec(s);if(m&&NOT_A_PLACE.test(s.slice(m.index+m[0].length)))m=null;
 if(m){const left=s.slice(0,m.index),right=s.slice(m.index+m[0].length);let hit=null;
  for(const [,rx] of RX)for(const h of left.matchAll(new RegExp(rx.source,'g')))if(hit===null||h.index+h[0].length>hit)hit=h.index+h[0].length;
  if(hit!==null)return [left.slice(0,hit),place(left.slice(hit))+' '+place(right)];
  let tail=null;
  for(const [k,rx] of RX){if(KEEP_PLACE.has(k))continue;for(const h of right.matchAll(new RegExp(rx.source,'g')))if(h.index>0&&/^[\s,.]*(?:(?:CHARGES?|FEES?|SURCHARGES?|COST|RATE)\s*)*$/.test(right.slice(h.index+h[0].length))&&(tail===null||h.index<tail))tail=h.index}
  if(tail!==null&&place(right.slice(0,tail)))return [right.slice(tail),place(left)+' '+place(right.slice(0,tail))];
  return [left,place(left)+' '+place(right)]}
 return [text,'']}
function find(text){const types=[],has=k=>types.includes(k);let taken=text;
 for(const [k,rx] of RX){const m=rx.exec(taken);if(!m)continue;
  if(k==='OCEAN_FREIGHT'&&has('AIR_FREIGHT'))continue;
  if(k==='LOADING_UNLOADING'&&(has('STUFFING')||/\bDIRECT\s+LOADING\b/.test(taken)))continue;
  if(k==='HANDLING'&&['THC','LCL_HANDLING','LOCAL_CONTAINER_HANDLING','DOCUMENTATION','LOCAL_CHARGES','PORT_CHARGES'].some(has))continue;
  if(k==='TRANSPORT'&&['TAF','HAULAGE_RECOVERY','OCEAN_FREIGHT','AIR_FREIGHT'].some(has))continue;
  if(k==='BILL_OF_LADING'&&has('SMK')&&!/BILL\s+OF\s+LADING|B\s*\/\s*L/.test(taken))continue;
  if(k==='CUSTOMS_CLEARANCE'&&has('CUSTOMS_DECLARATION'))continue;
  if(k==='LOW_SULPHUR_ANY'&&(has('LOW_SULPHUR')||has('LOW_SULPHUR_FUEL')))continue;
  types.push(k);taken=taken.slice(0,m.index)+' '+taken.slice(m.index+m[0].length)}
 const drop=k=>{const i=types.indexOf(k);if(i>=0)types.splice(i,1)};
 if(has('TELEX')&&has('BILL_OF_LADING')&&!/[/+,&]\s*\S|\bAND\b/.test(text.replace(/\bB\s*\/\s*L\b/g,'BL')))drop('BILL_OF_LADING');
 if(has('OOG_INSPECTION')&&has('OOG'))drop('OOG');
 if(types.length>1&&has('HANDLING'))drop('HANDLING');
 const sec=types.filter(t=>SECONDARY.has(t));
 return [types.length>1&&sec.length&&sec.length<types.length?[...types.filter(t=>!SECONDARY.has(t)),...sec]:types,taken]}
let CUSTOM=[];const memo=new Map();
/** the names a person mapped in Master List › Fee name mapping: [[name, type]] */
function setNames(pairs){CUSTOM=(pairs||[]).map(([a,k])=>[std(a).trim(),k]).filter(x=>x[0]).sort((a,b)=>b[0].length-a[0].length)
  .map(([a,k])=>[new RegExp('(?<![A-Z0-9])'+a.replace(/[.*+?^${}()|[\]\\/-]/g,'\\$&').replace(/ /g,'\\s+')+'(?![A-Z0-9])'),k]);memo.clear()}
const std=t=>root.BMFeeNames?root.BMFeeNames.standard(t):String(t==null?'':t).toUpperCase();
/** {types, side, dg, words}: the kinds of fee a name says, most specific first; [] when it says none */
function classify(name){const key=String(name==null?'':name);let out=memo.get(key);if(out)return out;
 const s=std(key).replace(/[–—]/g,'-').replace(/\bHUALAGE\b/g,'HAULAGE').replace(/\bMAINTANENCE\b/g,'MAINTENANCE').replace(/\bDEPOH\b/g,'DEPOT').replace(/\bCHARGERS?\b/g,'CHARGES')
  .replace(/\bPKLG\b|\bPKL\b|\bP\.?\s*KLANG\b/g,'PORT KLANG').replace(/\bW\s*\/\s*H\b/g,'WAREHOUSE').replace(/\bINS\b(?=.*\b(?:OOG|OUT\s+OF\s+GAUGE)\b)/g,'INSPECTION')
  .replace(/(?:\/\s*)?\b(?:PER|EACH|\/)\s*(?:B\s*\/\s*L|BL)\b(?!\s*(?:FEES?|CHARGES?)\b)/g,' ').replace(/\bDO\s*(?=[+&/]|\s+(?:FEES?|CHARGES?)\b)/g,'D/O ');
 const [fee,places]=feePart(s);let side='';
 for(const [n,rx] of [['ORIGIN',/\bORIGIN\b|\bEXPORT\b|\bPOL\b|\bLOADING\s+PORT\b/],['DESTINATION',/\bDEST(?:INATION)?\b|\bIMPORT\b|\bPOD\b|\bDISCHARGE\s+PORT\b/]])if(rx.test(fee))side=side?'BOTH':n;
 const part=fee.replace(/\bTRANSPORT\w*\s*\(\s*SEA\s*\)/g,' SEA FREIGHT ').replace(/\(\s*(LSS|LSF)\s*\)/g,' $1 ').replace(/\([^)]*\)/g,' ').replace(/\bAT\s+(?!RM\b|\d)[A-Z'’ .]+?(?=$|[-+,/;:]|\s+(?:AND|WITH)\s)/g,' ');
 const head=part.split(/\bFOR\b/)[0];let [types,taken]=find(find(head)[0].length?head:part);
 if(!types.length&&part!==s){const gone=new Set(places.match(/[A-Z]+/g)||[]);[types,taken]=find((s.match(/[A-Z0-9/'’()]+/g)||[]).filter(w=>!gone.has(w)).join(' '))}
 if(!types.length){if(/\bPORT\s+TO\s+PORT\b|\bDOOR\s+TO\s+PORT\b|\bLINER\s+TERMS?\b|\bCY\s*\/\s*CY\b/.test(s))types=['OCEAN_FREIGHT'];
  else if(/\bLAND\s+TO\s+LAND\b|\bPORT\s+TO\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\b|\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\s+TO\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\b|\bPICK\s*-?\s*UP\b|\bDROP\s*-?\s*OFF\b|\bLOW\s*LO[WA]DER\b|^\s*(?:20|40|45)\s*(?:FT|GP|HC|HQ)\b.*\bTO\b/.test(s))types=['TRANSPORT']}
 types=[...types];const more=(t,no=[])=>{for(const k of find(t)[0])if(!types.includes(k)&&!no.includes(k))types.push(k)};
 if(types.length)for(const m of s.matchAll(/\+\s*([^+]+)/g))more(m[1].replace(/\bAT\s+[A-Z'’ .]+$/,' '));
 if(types.length&&!/\b(?:NOT|EXCL\w*)\s+INCL/.test(s))for(const m of s.matchAll(/\bINCL(?:UDED|UDING|USIVE)?\.?\s+(?:OF\s+)?([A-Z/&, ]{2,40}?)(?=\s+-|\s+\d|$|\s*[(,;])/g))more(m[1],['HANDLING','OTHER']);
 const own=CUSTOM.filter(([rx])=>rx.test(s)).map(x=>x[1]);if(own.length)types=[...new Set([...own,...types])];
 out={types,side,dg:/\bDG\b|\bDANGEROUS\b|\bIMO\b/.test(s),words:(taken.match(/[A-Z]{3,}/g)||[]).filter(w=>!NOISE.has(w))};
 if(memo.size>6000)memo.clear();memo.set(key,out);return out}
/** 'same' one fee · 'related' a part, a bundle or an extra of it · '' two different fees · null: one name says no kind of fee */
function sameFee(a,b){let A=classify(a).types,B=classify(b).types;const fa=classify(a),fb=classify(b);if(!A.length||!B.length)return null;
 const low=['LOW_SULPHUR_ANY','LOW_SULPHUR','LOW_SULPHUR_FUEL'];
 if(A.length===1&&B.length===1&&low.includes(A[0])&&low.includes(B[0])&&(A[0]===low[0]||B[0]===low[0]))A=B=[low[1]];
 if(A.length===1&&B.length===1&&A[0]!==B[0]&&A[0].startsWith('CUSTOMS_')&&B[0].startsWith('CUSTOMS_')&&!/EXAM/.test(A[0]+B[0])&&!(fa.side&&fb.side&&fa.side!==fb.side))return 'related';   // "K2 declaration" · "Customs clearance"
 if(!A.some(k=>B.includes(k)))return '';
 // the two ends of one work are two charges: stuffing and unstuffing, loading and unloading, lift on and lift off
 const pa=std(a),pb=std(b);for(const [x,y] of [[/\bUNSTUFF|\bDEVANN/,/(?<!UN)STUFF|(?<!DE)VANNING|\bLOADING\s+INTO\b/],[/\bUNLOADING\b/,/(?<!UN)\bLOADING\b(?!\s+(?:PORT|POINT))/],[/\bLIFT\s*-?\s*OFF\b/,/\bLIFT\s*-?\s*ON\b/]])
  if(x.test(pa)!==x.test(pb)&&y.test(pa)!==y.test(pb)&&x.test(pa)!==y.test(pa))return '';
 if(fa.side&&fb.side&&fa.side!=='BOTH'&&fb.side!=='BOTH'&&fa.side!==fb.side)return '';
 if(fa.dg!==fb.dg&&(A[0]!=='TRANSPORT'||[...A,...B].includes('DG_SURCHARGE')))return 'related';
 const sub=x=>x.words.filter(w=>SUB.has(w)).sort().join();
 if(sub(fa)!==sub(fb))return 'extra';
 if(A[0]!==B[0]&&SURCHARGE.has(A[0])!==SURCHARGE.has(B[0]))return 'extra';   // "Haulage fuel surcharge" beside the haulage
 return A.length===B.length&&A.every(k=>B.includes(k))?'same':'related'}
root.BMFeeTypes={TYPES,classify,sameFee,setNames,label:n=>classify(n).types.map(k=>(TYPES.find(t=>t[0]===k)||[k,k])[1]).join(' + ')};
if(typeof module!=='undefined'&&module.exports)module.exports=root.BMFeeTypes;
})(typeof window!=='undefined'?window:globalThis);
