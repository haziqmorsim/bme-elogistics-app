// 1C33: supplier quotation formats that were read wrong (synthetic look-alikes, no real documents)
global.window=globalThis;const R=__dirname+'/../../web/';
require(R+'fee_names.js');require(R+'quote_aligner.js');require(R+'quote_doc_parser.js');
const Q=window.BMQuoteDoc;let pass=0,fail=0;const ok=(n,c,d)=>{if(c)pass++;else{fail++;console.log('FAIL',n,d===undefined?'':JSON.stringify(d).slice(0,400))}};
const used=r=>r.lines.filter(l=>l.use);
// 1) e-mail text: "1.1 Name<TAB>RM rate/per m3 (round up)<TAB>RM amount", SST line, grand total incl. SST
const mail=['Dear Sir','Pleased to quote our Import LCL rates as below','Description service\tUnit rates',
 '1. Import handling at Port Sample','1.1 LCL charges\tRM 40.00/per m3 or MT (round up)\tRM 120.00',
 '1.2 D/O fee\tRM 150.00/per set\tRM 150.00','1.3 W/house handling\tRM 10.00/per M3 or MT or Min (round up) RM 20.00/per shpt\tRM 30.00',
 '1.4 Storage charges (if incur)\tRM 5.00/per m3 or MT / per day or as per receipt','1.5 Removal charges (if incur)\tRM 3.00/per m3 or MT or as per receipt',
 '1.6 Transport to factory (FOT)\tRM 300.00/per trip (1 ton lorry)\tRM 300.00','1.7 – SST 6% for above item\tRM 36.00',
 'Total Import Handling\tRM 636.00','Weight/Volume: 500.00 kgs GW / 2.00 M3'].join('\n');
let r=Q.parse(mail,{bodyText:mail});
const by=n=>r.lines.find(l=>new RegExp(n,'i').test(l.description));
ok('section number not in the name',by('^LCL charges')&&by('^D\\/O fee'),r.lines.map(l=>l.description));
ok('quantity = line amount ÷ rate',by('^LCL charges').qty===3&&by('W/house').qty===3,[by('^LCL charges').qty,by('W/house').qty]);
ok('if incur → not ticked',!by('Storage').use&&!by('Removal').use);
ok('SST line is tax, not a fee',!r.lines.some(l=>/SST/.test(l.description)&&l.use));
ok('adds up to the total with SST',r.check.some(c=>c.ok&&c.withTax&&Math.abs(c.tax-36)<.01),r.check);
ok('kg is not the volume',r.facts.volumeCbm===2&&r.facts.weightKg===500,r.facts);
// 2) table with Item | Item Code | Description | Qty | Unit Price | Disc | Amount (amount includes SST 6 %), date 12.09.26
const cell=(t,x)=>({t,x0:x,x1:x+String(t).length*5});
const row=(y,cs)=>({y,cells:cs.map(([t,x])=>cell(t,x))});
const pages=[{page:1,lines:[
 row(10,[['SAMPLE FREIGHT SDN BHD',100]]),row(30,[['Page No',240],['Name',300],['Currency',385],['Date',470]]),
 row(40,[['QUOTATION NO. : QT/1111/001',24],['1 of 1',240],['ANNE',300],['RM',385],['12.09.26',470]]),
 row(60,[['Item',27],['Item Code',58],['Description',135],['Qty',392],['Unit Price',432],['Disc',493],['Amount',527]]),
 row(70,[['1',38],['AB01-2-05',58],['FORWARDING CHARGES',135],['1.000 UNIT',374],['100.00',442],['106.00',538]]),
 row(80,[['2',38],['AB01-2-05',58],['EDI CHARGES',135],['1.000 UNIT',374],['30.00',447],['31.80',543]]),
 row(90,[['3',38],['AB01-2-12',58],['PERMIT CHARGES',135],['1.000 UNIT',374],['10.60',447],['10.60',543]]),
 row(100,[['4',38],['AB01-2-15',58],['HAULAGE CHARGES 40',135],['1.000 UNIT',374],['700.00',442],['742.00',538]]),
 row(120,[['Total :',412],['890.40',521]]),
 row(130,[['Payment terms:',25],['30 days',103],['Ref 1 :',312]]),row(140,[['Delivery terms:',25],['Ref 2 :',312]])]}];
r=Q.parse({pages});
ok('item codes are not in the names',used(r).map(l=>l.description).join('|')==='FORWARDING CHARGES|EDI CHARGES|PERMIT CHARGES|HAULAGE CHARGES 40',used(r).map(l=>l.description));
ok('price before SST kept',used(r).map(l=>l.rate).join(',')==='100,30,10.6,700',used(r).map(l=>l.rate));
ok('SST in the amount column found',r.check.some(c=>c.ok&&c.withTax&&Math.abs(c.tax-49.8)<.01),r.check);
ok('a date is not a price, "Ref 2" is not a fee',!r.lines.some(l=>/QUOTATION NO|Delivery terms/i.test(l.description)&&l.use),r.lines.map(l=>l.description));
// 2b) e-mail table with "TOTAL SST 6% (APPLY ON ITEM 3&4 ONLY)" and a total after SST
const mail2=['NO\tITEM\tPER M3\tEST CHARGES','1\tOcean freight (@ Min 1 M3) - SAMPLE PORT\tRM 200/M3/TON\tRM200.00','2\tBunker surcharge\tRM 40/M3/TON\tRM40.00',
 '3\tBL FEE\tRM60/BL\tRM60.00','4\tTRANSPORT - NORMAL LORRY\tRM 500/TRIP\tRM500.00','TOTAL CHARGES (before SST)\tRM800.00',
 'TOTAL SST 6% (APPLY ON ITEM 3&4 ONLY)\tRM33.60','TOTAL CHARGES (after SST)\tRM833.60'].join('\n');
r=Q.parse(mail2,{bodyText:mail2});
ok('SST total line is the tax, "3&4" is not RM 4',!r.totals.some(t=>t.value===4)&&r.check.some(c=>c.ok&&c.withTax&&Math.abs(c.tax-33.6)<.01&&c.printed===833.6),{t:r.totals,c:r.check});
// 2c) table with "price ex-rate | amount ex-tax | tax % | tax | amount incl." and a USD line converted on its own row; amount in words
const row2=(y,cs)=>({y,cells:cs.map(([t,x])=>({t,x0:x,x1:x+String(t).length*5}))});
const pages2=[{page:1,lines:[
 row2(10,[['No',10],['Description',30],['Qty',200],['UOM',240],['Curr',280],['Price/Unit',320],['Amount (Ex. Tax)',400],['Tax Rate (%)',470],['Tax Amount',520],['Amount (Inc. Tax)',580]]),
 row2(20,[['1 .',10],['OCEAN FREIGHT',30],['2.0000',200],['RT',240],['USD',280],['100.00 4.50',320],['900.00 SST-NA',400],['6.00',470],['54.00',520],['954.00',580]]),
 row2(30,[['2 .',10],['AGENCY FEE',30],['1',200],['SET',240],['MYR',280],['100.00 1.00',320],['100.00 SST-SV',400],['6.00',470],['6.00',520],['106.00',580]]),
 row2(40,[['3 .',10],['D/O FEE',30],['1',200],['SET',240],['MYR',280],['150.00 1.00',320],['150.00 SST-SV',400],['6.00',470],['9.00',520],['159.00',580]]),
 row2(60,[['MYR ONE THOUSAND TWO HUNDRED NINETEEN ONLY.',30],['Total (MYR)',440],['1,219.00',540]])]}];
r=Q.parse({pages:pages2});
ok('amount in words is not a fee',!r.lines.some(l=>/THOUSAND/i.test(l.description)),r.lines.map(l=>l.description));
const of=r.lines.find(l=>/OCEAN/.test(l.description));
ok('USD line converted with the rate on its own row',of&&of.fx===4.5&&of.amountLocal===900,of);
ok('adds up to the total with the tax column',r.check.some(c=>c.ok&&c.currency==='MYR'&&c.printed===1219&&c.withTax&&Math.abs(c.tax-69)<.01),r.check);
// 3) the AI reading → table text (workbench helper)
const src=require('fs').readFileSync(R+'quotation_workbench.js','utf8');
const grab=n=>{const i=src.indexOf('function '+n+'(');let d=0,j=src.indexOf('{',i);for(;j<src.length;j++){if(src[j]==='{')d++;else if(src[j]==='}'){d--;if(!d)break;}}return src.slice(i,j+1);};
eval(grab('qaAiToText')+';'+grab('qaPrinted')+';'+grab('qaGrandOk')+';globalThis.qaAiToText=qaAiToText;globalThis.qaPrinted=qaPrinted;globalThis.qaGrandOk=qaGrandOk;');
const ai={currency:'MYR',subtotal:1250,tax:75,total:1325,lines:[{description:'Agency fee',quantity:1,uom:'SHPT',unitPrice:200,amount:200,currency:'MYR',taxPercent:6},
 {description:'THC',quantity:2.5,uom:'W/M',unitPrice:60,amount:150,currency:'MYR',taxPercent:6},{description:'Trucking',quantity:1,uom:'TRIP',unitPrice:900,amount:900,currency:'MYR',taxPercent:6},
 {description:'Storage',quantity:null,uom:'DAY',unitPrice:5,amount:null,currency:'MYR',optional:true}]};
r=Q.parse(qaAiToText(ai));
ok('AI reading parses into fees',used(r).length===3&&used(r).map(l=>l.rate).join(',')==='200,60,900',r.lines.map(l=>[l.description,l.rate,l.use]));
ok('AI reading adds up (with SST)',qaGrandOk(r),r.check);
ok('optional AI line not ticked',r.lines.some(l=>/Storage/.test(l.description)&&!l.use));
ok('printed total found with thousands separator',qaPrinted('TOTAL RM 1,325.00',1325)&&qaPrinted('Grand total 1325.00',1325)&&!qaPrinted('Total 1352.00',1325));
console.log(`V1C33 QUOTE READING JS TESTS: ${pass} passed, ${fail} failed`);process.exit(fail?1:0);
