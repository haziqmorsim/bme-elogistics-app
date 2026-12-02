// 1C23: a quotation pasted as a picture in an Outlook reply (synthetic lines shaped like OCR output)
const path=require('path'),{execFileSync}=require('child_process');const ROOT=path.join(__dirname,'..','..');
global.window=global;require(path.join(ROOT,'web/quote_aligner.js'));require(path.join(ROOT,'web/quote_doc_parser.js'));
let P=0,F=0;const check=(n,ok,i='')=>{ok?P++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,300)))};
// the OCR clean-up runs on the server
const fixed=JSON.parse(execFileSync('python3',['-c',`import json,quote_pages as q
L=[{'y':1,'cells':[{'t':t,'x0':0,'x1':50}]} for t in ['IBiu OF Lading','Destination Charges (MYRIEM I]','above items subject to 693 GST','Bill of Lading','Door to Port (MYR']]
print(json.dumps([l['cells'][0]['t'] for l in q.ocr_fix(L)]))`],{cwd:ROOT}).toString());
check('OCR slips fixed: “IBiu OF Lading”, “(MYRIEM I]”, “693 GST”',fixed[0]==='Bill Of Lading'&&fixed[1]==='Destination Charges (MYR)'&&fixed[2]==='above items subject to 6% GST'&&fixed[3]==='Bill of Lading'&&fixed[4]==='Door to Port (MYR)',JSON.stringify(fixed));
const row=(y,cells)=>({y,cells:cells.map(([t,x0,x1])=>({t,x0,x1}))});
const pages=[{page:1,ocr:true,width:600,lines:[
 row(40,[['REFERENCE QX123 // RFQ: ST9999 Seafreight charges from door BSB to door Acme Sdn Bhd Miri Sarawak| MYR',0,400]]),
 row(98,[['Item',2,16],['Price',238,254],['Minimum',281,310],['Unit',312,327],['Remark',381,400],['Sub-Amount',560,598]]),
 row(117,[['Door to Port (MYR)',3,57]]),
 row(132,[['Port Klang to Miri',0,52],['300.00',233,254],['300.00 per cbm',290,330],['300.00',577,598]]),
 row(178,[['Subtotal (MYR)',381,428],['300.00',577,598]]),
 row(198,[['Destination Charges (MYR)',0,104]]),
 row(213,[['Bill Of Lading',0,41],['50.00',237,254],['50.00 SET',293,324],['50.00',580,598]]),
 row(224,[['Low Sulphur Surcharge',0,74],['40.00',236,254],['40.00 M3/MT',293,334],['40.00',580,598]]),
 row(234,[['Fumigation Fees',2,51],['40.00',236,254],['200.00 M3/MT',290,334],['If Wooden Packing',381,440]]),
 row(250,[['Transportation to Acme Sdn Bhd',0,90],['2,000.00 per trip',283,335],['2,000.00',570,598]]),
 row(270,[['Subtotal (MYR)',381,428],['2,090.00',570,598]]),
 row(290,[['Total (MYR)',382,428],['2,390.00',563,598]])]}];
const r=window.BMQuoteDoc.parse({pages},{subject:'RE: RFQ: ST9999 Seafreight charges from door BSB to door Acme Sdn Bhd Miri Sarawak',senderCompany:'Test Freight'});
const by=d=>r.lines.find(l=>new RegExp(d,'i').test(l.description));
check('sections kept from the quote',by('Bill Of Lading')?.section==='Destination Charges (MYR)'&&/Door to Port/.test(by('Port Klang')?.section||''),JSON.stringify(r.lines.map(l=>[l.description,l.section])));
check('“from door … to door …” is DOOR TO DOOR (not the “Door to Port” block)',r.facts.term==='DOOR TO DOOR',r.facts.term);
check('conditional fumigation not ticked',by('Fumigation')&&!by('Fumigation').use);
check('printed total matches',r.check.some(c=>c.ok&&Math.abs(c.printed-2390)<.01),JSON.stringify(r.check));
const s=window.BMQuoteAligner.suggestSection({...by('Bill Of Lading')},[{id:'a',name:'Documentation / B/L / EDI',rows:[]},{id:'b',name:'Destination Port / Import',rows:[]}]);
check('destination B/L goes to the destination section of the sheet',s.id==='b',JSON.stringify(s));
check('… or a new “Destination Charges” section',window.BMQuoteAligner.suggestSection({...by('Bill Of Lading')},[]).name==='Destination Charges');
check('ocean freight stays in its own section',window.BMQuoteAligner.suggestSection({family:'OCEAN_FREIGHT',section:'Destination Charges (MYR)',description:'Ocean freight'},[]).name==='Port to Port / Ocean Freight');
console.log(`V1C23 QUOTE PICTURE TESTS: ${P} passed, ${F} failed`);process.exit(F?1:0);
