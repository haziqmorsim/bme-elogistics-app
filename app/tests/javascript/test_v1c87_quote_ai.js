// 1C87: a scanned supplier quotation read by Claude (its transcript → lines → the same quotation reader) — synthetic pages
const path=require('path'),{execFileSync}=require('child_process');const ROOT=path.join(__dirname,'..','..');
global.window=global;require(path.join(ROOT,'web/quote_aligner.js'));require(path.join(ROOT,'web/quote_doc_parser.js'));
let P=0,F=0;const check=(n,ok,i='')=>{ok?P++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,400)))};
const texts=[`EXAMPLE HAULAGE SDN BHD
No. 1, Jalan Contoh, Example Town
QUOTATION
To : Boilermech Sdn Bhd      Date : 01/12/2026
Ref No : EH-Q001
No.   Description   Type of Lorry   Qty   Unit   Unit Rate (RM)   Total (RM)
1   Example Town to Example Port   40 ft, below 22T   1   Trip   1,450.00   1,450.00
2   Loading at site      1   Lot   300.00   300.00
3   Toll charges      1   Trip   80.00   80.00
Sub Total   1,830.00
SST 6%   109.80
Grand Total   1,939.80
Terms: 30 days`,
`EXAMPLE FREIGHT SDN BHD
QUOTATION NO: EF/26/001
Item   Description   Qty   UOM   Price (RM)   Amount (RM)
1   Haulage 20' container Example Port - Example Site   2   Unit   950.00   1,900.00
2   Crane 25T   1   Day   1,200.00   1,200.00
TOTAL   3,100.00`];
const read=t=>{const pages=JSON.parse(execFileSync('python3',['-c','import json,sys,quote_pages as q;print(json.dumps([{"page":1,"ocr":True,"aiRead":True,"width":600,"lines":q.text_lines(sys.stdin.read())}]))'],{cwd:ROOT,input:t,env:{...process.env,PYTHONPATH:[path.join(ROOT,'backend'),ROOT,process.env.PYTHONPATH||''].join(path.delimiter)}}).toString());return window.BMQuoteDoc.parse({pages})};
const a=read(texts[0]),b=read(texts[1]);
check('lorry quotation: three fees, rows add up with SST to the printed grand total',a.lines.filter(l=>l.use).length===3&&a.check.some(c=>c.ok&&c.printed===1939.8&&c.withTax),JSON.stringify([a.lines.map(l=>[l.description,l.rate]),a.check]));
check('lorry quotation: the trip rate and route kept',a.lines[0].rate===1450&&/Example Town to Example Port/.test(a.lines[0].description),JSON.stringify(a.lines[0]));
check('lorry quotation: supplier read',a.meta.supplier==='EXAMPLE HAULAGE SDN BHD',JSON.stringify(a.meta));
check('freight quotation: qty x rate and the printed total',b.lines.length===2&&b.lines[0].qty===2&&b.lines[0].rate===950&&b.check.some(c=>c.ok&&c.printed===3100),JSON.stringify([b.lines,b.check]));
check('freight quotation: quotation number read',b.meta.ref==='EF/26/001',JSON.stringify(b.meta));
console.log(`V1C87 QUOTE AI TESTS: ${P} passed, ${F} failed`);process.exit(F?1:0);
