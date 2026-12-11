// 1C70: the work order against the lines approved in its job (live, as typed), and the Analysis page's "typical for the
// distance" line. Synthetic data only.
const assert=require('assert'),fs=require('fs'),vm=require('vm');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
const load=f=>{const sb={window:{},console,crypto:require('crypto').webcrypto,localStorage:{getItem:()=>null,setItem(){}},document:{addEventListener(){},documentElement:{dataset:{}}},addEventListener(){}};
  sb.window.localStorage=sb.localStorage;vm.createContext(sb);vm.runInContext(fs.readFileSync(W+f,'utf8'),sb,{filename:f});return sb.window};

// ── the work order against its job ───────────────────────────────────────────────────────────────────────────────
const WO=load('workorders.js').BMWorkOrders._test;
const jc={approved:2330,currency:'MYR',job:{number:'Q-77'},approvedLines:[
  {description:"20' Open Truck",qty:2,uom:'TRIP',rate:1000,amount:2000},{description:'Customs clearance',qty:1,uom:'TRIP',rate:300,amount:300},
  {description:'B/L fee',qty:1,uom:'SET',rate:80,amount:80},{description:'Less discount',qty:1,uom:'LOT',rate:-50,amount:-50,discount:true}]};
const lines=()=>[{description:"20' Open Truck",qty:'2',uom:'TRIP',unitPrice:'1000'},{description:'Customs clearance',qty:'1',uom:'trip',unitPrice:'300'},
  {description:'B/L fee',qty:'1',uom:'SET',unitPrice:'80'},{description:'Less discount (as quoted in Q-77)',qty:'1',uom:'LOT',unitPrice:'-50'},{description:'',qty:'',unitPrice:''}];
let r=WO.jobDiff({lines:lines(),sstMode:'none'},jc);
ok(r.diff===0&&r.lines.length===0&&r.amount===2330,'the same as approved (a unit in small letters and an empty row are no difference)');
let w={lines:lines(),sstMode:'percent',sstPercent:'8'};w.lines[0].unitPrice='1100';w.lines.splice(2,1);w.lines.push({description:'Waiting time\nper hour',qty:'2',uom:'HOUR',unitPrice:'50'});
r=WO.jobDiff(w,jc);
const what=r.lines.map(x=>x.what+':'+x.description).sort().join(' | ');
ok(what==="added:Waiting time | changed:20' Open Truck | missing:B/L fee",'changed, missing and added lines: '+what);
ok(r.diff===2200+300-50+100-2330,'the difference is before SST (SST on the work order is no difference)');
ok(r.lines.find(x=>x.what==='changed').wo.no===1,'the changed line knows its item number');
ok(WO.jobDiff({lines:lines()},{approved:null})===null&&WO.jobDiff(null,jc)===null,'nothing to compare without the approved lines');

// ── Analysis: the typical price for the distance ────────────────────────────────────────────────────────────────
const A=load('job_analysis.js').BMJobAnalysisInstall._test;
const pt=(km,v)=>({km,v,perKm:v/km});
let f=A.fitLine([pt(120,1650),pt(260,2510),pt(410,3450),pt(120,1700),pt(260,2400)],410);
ok(f.kind==='line'&&Math.abs(f.at(410)-(900+6.2*410))<120,'a straight line when the price rises with the km');
f=A.fitLine([pt(45,4100),pt(45,4300),pt(40,3900),pt(300,1500),pt(410,1300)],45);
ok(f.kind==='near'&&f.at(45)===4100&&f.n===3&&f.lo===40&&f.hi===45,'the trips at about this job\'s km when longer trips are cheaper');
ok(/the median of 3 trips at 40–45 km/.test(A.fitWords(f)),'said as it is worked out');
f=A.fitLine([pt(100,1000),pt(300,1500)],500);
ok(f.kind==='perkm'&&Math.abs(f.at(500)-500*7.5)<1e-9,'else the median RM per km');
ok(A.fitLine([],100)===null,'no trips, no line');
ok(A.axisNum(0,true)==='0'&&A.axisNum(15000,true)==='15K'&&A.axisNum(4000,false)==='4,000','the axis: 0, 15K, 4,000');

// ── Journey: the search reads routes and dates like the other lists ─────────────────────────
{const sb={window:{},console,document:{getElementById:()=>null,head:{append(){}},createElement:()=>({})}};sb.self=sb.window;vm.createContext(sb);
  vm.runInContext(fs.readFileSync(W+'bm_smart_search.js','utf8'),sb);
  vm.runInContext('var RECORDS='+JSON.stringify([
    {id:1,origin:'BOILERMECH SUBANG',dest:'SIBU',invoiceDate:'2026-03-04',description:'B/L fee',supplier:'Example Shipping',invoiceRef:'INV-2026-001'},
    {id:2,origin:'BOILERMECH SUBANG',dest:'SIBU',invoiceDate:'2025-11-20',description:'Haulage 40FT',supplier:'Example Haulage'},
    {id:3,origin:'PORT KLANG',dest:'KUCHING',invoiceDate:'2026-01-15',description:'B/L fee',supplier:'Sample Freight'},
    {id:4,origin:'SIBU',dest:'BOILERMECH SUBANG',deliveryDate:'2026-02-01',description:'Return haulage',supplier:'Example Haulage'},
    {id:5,origin:'EXAMPLE SITE',dest:'',sourceTo:'Sibu, Sarawak',invoiceDate:'2026-05-02',description:'Crane',supplier:'Sample Freight'}])+';',sb);
  vm.runInContext(fs.readFileSync(W+'bm_journey_search.js','utf8'),sb);
  const J=sb.window.BMJourneySearch;const old=(r,q)=>[r.description,r.supplier,r.invoiceRef].join(' ').toLowerCase().includes(String(q).toLowerCase());
  const ids=q=>vm.runInContext('RECORDS',sb).filter(r=>J.test(r,q,old)).map(r=>r.id).join(',');
  ok(ids('from subang to sibu')==='1,2','Journey: from subang to sibu → '+ids('from subang to sibu'));
  ok(ids('subang to sibu jan to dec 2026')==='1','… with the dates (Jan – Dec 2026)');
  ok(ids('pkg to kch')==='3','… the short forms (pkg → Port Klang, kch → Kuching)');
  ok(ids('to sibu')==='1,2,5','… only the destination (Sibu, from the source line too)');
  ok(ids('b/l fee to sibu')==='1','… a fee and a destination: "B/L fee to Sibu" (the left side is not a place)');
  ok(ids('from january to march')==='1,3,4','… dates only (this year, by the invoice date — the return trip by its delivery date) → '+ids('from january to march'));
  ok(ids('2026-02')==='4','… a record without an invoice date is placed by its delivery date');
  ok(ids('INV-2026-001')==='1'&&J.query('INV-2026-001')===null,'an invoice number stays a number (no date read in it)');
  ok(ids('haulage')==='2,4'&&J.query('haulage')===null,'plain words: the search as before');
  ok(J.words('B/L fee from subang to sibu last month')==='B/L fee','the cards mark only the words left');
  ok(J.without('B/L fee from subang to sibu jan 2026',J.query('B/L fee from subang to sibu jan 2026').parts.find(x=>x.kind==='route'))==='B/L fee jan 2026','× on Route takes out only the route');
  ok(J.without('40ft subang to sibu',J.query('40ft subang to sibu').parts.find(x=>x.kind==='words'))==='subang to sibu','× on Search takes out only the words');}

console.log(`V1C70 JS: ${n} checks passed`);
