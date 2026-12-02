/* BoilerMech V1C·9 — one spelling for every fee name (the browser's copy of fee_names.py).
   "O/F", "O.F.", "OFR", "Sea Frt", "Seafreight" are all ocean freight; "T.H.C.", "Terminal Handing Charges" are THC;
   "DO fee", "D.O." the delivery order. BMFeeNames.standard(text) rewrites abbreviations with dots or slashes, short forms
   and common misspellings to the standard spelling before anything decides what a fee is.
   RULES must stay identical to fee_names.py — tests/test_v1c9.py compares the two files. */
(function(root){'use strict';
const RULES=[["\\bT\\s*[./]\\s*H\\s*[./]\\s*C\\b\\.?", "THC"], ["\\bV\\s*[./]\\s*G\\s*[./]\\s*M\\b\\.?", "VGM"], ["\\b([A-Z])\\.([A-Z])\\.([A-Z])\\b\\.?", "$1$2$3"], ["\\bO\\s*\\.\\s*F\\b\\.?", "OCEAN FREIGHT"], ["\\bO\\s*/\\s*F(?:RT|REIGHT)?\\b\\.?", "OCEAN FREIGHT"], ["\\bOFR\\b|\\bBOF\\b", "OCEAN FREIGHT"], ["\\bB\\s*\\.\\s*L\\b\\.?", "B/L"], ["\\bD\\s*\\.\\s*O\\b\\.?", "D/O"], ["\\bDO\\s+(?=FEE|CHARG|CHG)", "D/O "], ["\\bOBL\\b", "B/L"], ["\\bHBL\\b", "HOUSE B/L"], ["\\bMBL\\b", "MASTER B/L"], ["\\bBILLS\\s+OF\\s+LADING\\b", "BILL OF LADING"], ["\\bSEA\\s*WAY\\s*-?\\s*BILLS?\\b|\\bSWB\\b", "SEAWAY BILL"], ["\\bO\\s*-?\\s*THC\\b", "ORIGIN THC"], ["\\bD\\s*-?\\s*THC\\b", "DESTINATION THC"], ["\\bL\\s*/\\s*O\\b", "LIFT ON"], ["\\bL\\s*/\\s*F\\b", "LIFT OFF"], ["\\bLO\\s*/\\s*LO\\b|\\bLOLO\\b", "LIFT ON LIFT OFF"], ["\\bDGC\\b", "DEPOT GATE CHARGE"], ["\\b(OCEAN|SEA|AIR)\\s*-?\\s*FR(?:EIGH)?T\\b\\.?", "$1 FREIGHT"], ["\\bFRT\\b\\.?", "FREIGHT"], ["\\bTERM\\.?\\s+(?=HAND|HDL)", "TERMINAL "], ["\\bHAND(?:ING|LNG|LIG|LG|ELING)\\b|\\bHDLG?\\b\\.?", "HANDLING"], ["\\bTRA(?:NPORT|NSPOR|NSPOT|SNPORT)(?:ATION)?\\b", "TRANSPORTATION"], ["\\bCLEAR(?:ENCE|ANE)\\b|\\bCLERANCE\\b", "CLEARANCE"], ["\\bFO(?:WARD|RWAD|RWRD)ING\\b|\\bFWDG?\\b\\.?", "FORWARDING"], ["\\bDOCU\\b\\.?", "DOCUMENTATION"], ["\\bDOC\\.", "DOC "], ["\\bCNTRS?\\b\\.?|\\bCTNRS?\\b\\.?", "CONTAINER"], ["\\bCHRGS?\\b\\.?|\\bCHGS?\\b\\.?", "CHARGES"], ["\\bSURCH\\b\\.?|\\bSCHG\\b\\.?", "SURCHARGE"], ["\\bHAUL(?:GE|AG)\\b|\\bHLG\\b\\.?", "HAULAGE"], ["\\bDEM(?:MURAGE|URAGE|MURRAGE)\\b", "DEMURRAGE"], ["\\bW\\s*/\\s*HOUSE\\b|\\bWHSE\\b\\.?|\\bWAREHSE\\b", "WAREHOUSE"], ["\\bINSUR(?:ENCE|ANSE)\\b", "INSURANCE"], ["\\bSTAND\\s*-\\s*BY\\b", "STANDBY"]];
const RX=RULES.map(([p,to])=>[new RegExp(p,'g'),to]);
const cache=new Map();
function standard(text){
  const key=String(text==null?'':text).toUpperCase();
  let out=cache.get(key);
  if(out===undefined){out=key;for(const [rx,to] of RX)out=out.replace(rx,to);out=out.replace(/[ \t]{2,}/g,' ');if(cache.size>20000)cache.clear();cache.set(key,out)}
  return out}
root.BMFeeNames={standard,RULES};
if(typeof module!=='undefined'&&module.exports)module.exports=root.BMFeeNames;
})(typeof window!=='undefined'?window:globalThis);
