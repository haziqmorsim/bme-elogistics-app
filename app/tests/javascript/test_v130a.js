'use strict';
// V130A · AI investigation engine, evidence drawer, cause graph, keyboard reason flow.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(__dirname+'/../../web/invoice_verification.js','utf8');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const elements={bmDetailSide:{innerHTML:'',hidden:true},bmDetailOverlay:{hidden:true}};
let role='user';
const context={state:{record:null,dashboardFilter:'all',showAllFees:false,folds:new Set()},E:id=>elements[id]||({}),esc,can:(...r)=>r.includes(role),canPrepare:()=>['user','admin'].includes(role),canApprove:()=>['manager','admin'].includes(role),   /* 1C91: as the page decides them with the role defaults */
 closeSide:()=>{},wizard:()=>{},render:()=>{},stageOf:()=>context.state.record?.workflowStage||'USER_REVIEW',console};
context.BMFeeBoard=require(__dirname+'/../../web/fee_match_board.js');vm.createContext(context);
const a=source.indexOf('function feeDiagnosis(r,q,delta,split=false){'),b=source.indexOf('const CODES=window.BM_VERIFICATION_CODES||{};',a);
assert(a>0&&b>a);
vm.runInContext(source.slice(a,b)+';globalThis.qa={feeDiagnosis,investigateFee,equipmentOf,equipmentConflict,causeBreakdown,dashboardData,dashboardHtml,showSide,REASON_CATEGORIES};',context);
const {feeDiagnosis,investigateFee,equipmentOf,equipmentConflict,causeBreakdown,dashboardHtml,showSide,REASON_CATEGORIES}=context.qa;
const Q=(id,description,rate,qty=1,uom='SET',extra={})=>({id,description,rate,qty,uom,total:rate==null?null:Math.round(rate*qty*100)/100,...extra});
const L=(id,description,netRM,quoteRowId,more={})=>({id,description,netRM,quoteRowId,quantity:1,uom:'SET',flags:[],status:'Pending',page:1,...more});
const keys=st=>st.signals.map(s=>s.key);

// Equipment parsing never confuses tonnage with feet, and reads containers.
let e=equipmentOf({description:'TRANSPORT 20T LORRY 40FT TRAILER'},'invoice');
assert.deepEqual(e.tonnage,['20T']);assert.deepEqual(e.lengthFt,['40FT']);
assert.deepEqual(equipmentOf({description:"Ocean Freight 40'HC"},'quote').containers,['40HC']);
assert.deepEqual(equipmentOf({description:'LOW LOADER TRANSPORT'},'invoice').vehicles,['Low loader']);
assert.equal(equipmentConflict(equipmentOf({description:'10T lorry'}),equipmentOf({description:'10 TON lorry'})).length,0);

// Price changed with same qty and equipment → rate signal.
let st=investigateFee(L('1','B/L FEE',500,'q'),Q('q','Bill of Lading',400),null);
assert(keys(st).includes('unitrate'));assert.equal(st.diff,100);
assert(/RM 100\.00 above quotation \(\+25\.0%\)/.test(feeDiagnosis(L('1','B/L FEE',500,'q'),Q('q','Bill of Lading',400),100).label));
// SST included: 8% exactly.
st=investigateFee(L('1','DOCUMENTATION',21.6,'q'),Q('q','Documentation',20),null);assert.equal(st.signals[0].key,'tax');
assert(/8%/.test(st.signals[0].title));
// Invoice is exactly N × quote.
st=investigateFee(L('1','HAULAGE',1200,'q',{uom:'TRIP'}),Q('q','Haulage',600,1,'TRIP'),null);assert(keys(st).includes('multiple'));
// Quantity changed, unit rate unchanged → explains whole difference.
st=investigateFee(L('1','THC 40HC',2850,'q',{quantity:3,uom:'UNIT',flags:['QUANTITY_MISMATCH']}),Q('q','THC 40HC',950,2,'UNIT'),null);
assert.equal(st.signals[0].key,'quantity');assert(/Unit rate is unchanged at RM 950\.00/.test(st.signals[0].evidence));
// Equipment differs (20T vs 10T) and lorry trip not proven.
st=investigateFee(L('1','TRANSPORT 20T LORRY',2400,'q',{uom:'TRIP'}),Q('q','Transport 10T lorry',1800,1,'TRIP'),null);
assert(keys(st).includes('equipment'));assert(keys(st).includes('service'));assert.equal(st.proofStatus,'missing');
assert.equal(feeDiagnosis(L('1','TRANSPORT 20T LORRY',2400,'q'),Q('q','Transport 10T lorry',1800),600).key,'equipment');
// Proof attached clears the trip signal.
st=investigateFee(L('1','TRANSPORT 10T LORRY',1800,'q',{supportDocuments:[{docType:'POD',filename:'pod.pdf'}]}),Q('q','Transport 10T lorry',1800),null);
assert(!keys(st).includes('service'));assert.equal(st.proofStatus,'ok');
// Surcharge words, unmatched fee with closest alternatives.
st=investigateFee(L('1','WAITING CHARGES 4 HRS',320,null,{alternatives:[{description:'Haulage',score:.31}]}),null,null);
assert.equal(st.signals[0].key,'new');assert(/Haulage \(31% similar\)/.test(st.signals[0].evidence));
st=investigateFee(L('1','HAULAGE + WAITING',700,'q'),Q('q','Haulage',600),null);assert(keys(st).includes('surcharge'));
// Rounding is informational only.
st=investigateFee(L('1','DOC',20.4,'q'),Q('q','Doc',20),null);assert.equal(st.signals[0].key,'rounding');assert.equal(st.signals[0].severity,'info');
// Missing amounts never become zero.
st=investigateFee(L('1','X',null,'q'),Q('q','X',100),null);assert.equal(st.diff,null);
st=investigateFee(L('1','X',100,'q'),Q('q','X',null),null);assert(keys(st).includes('unpriced'));

// Dashboard: the numbers, the fees with one word each, the cause graph folded (1D81: no stepper, no second list of things to do).
const rec={id:'r',invoiceRef:'INV-1',quotationNumber:'Q-1000000000',supplier:'CLS',workflowStage:'USER_REVIEW',events:[],pdfDocumentId:3,
 quoteFeeOptions:[Q('q1','Bill of Lading',400),Q('q2','Documentation',20),Q('q3','Transport 10T lorry',1800,1,'TRIP')],
 lines:[L('a','B/L FEE',500,'q1'),L('b','DOCUMENTATION',21.6,'q2'),L('c','TRANSPORT 20T LORRY',2400,'q3',{uom:'TRIP'}),L('d','<img src=x onerror=alert(1)>',50,null)]};
context.state.record=rec;
let causes=causeBreakdown(rec);assert.deepEqual(causes.map(c=>c.key).sort(),['equipment','new','tax','unitrate']);
let html=dashboardHtml(rec);
assert(!html.includes('bm-stepper'));assert.equal((html.match(/>Needs a reason</g)||[]).length,4);
assert(html.includes('Why the invoice differs'));assert(html.includes('data-dash-filter="cause:tax"'));
assert(!html.includes('<img src=x'));assert(html.indexOf('class="fb')<html.indexOf('vx-more-fold')&&html.indexOf('vx-more-fold')<html.indexOf('bm-cause-graph'));
context.state.dashboardFilter='cause:tax';html=dashboardHtml(rec);
assert(html.includes('SST / tax in amount · 1 fee(s)'));assert(html.includes('data-dash-line="b"'));assert(!html.includes('data-fb-line="a"')&&html.includes('data-fb-line="b"'));
context.state.dashboardFilter='all';

// Drawer: comparison table, AI findings, keyboard reason form for User only.
showSide('c');let side=elements.bmDetailSide.innerHTML;
assert(side.includes('class="bm-compare"'));assert(side.includes('Different equipment: invoice 20T vs quoted 10T'));
assert(side.includes('data-explain-form="c"'));assert.equal((side.match(/data-reason-cat=/g)||[]).length,REASON_CATEGORIES.length);
assert(side.includes('The invoice page'));assert(side.includes('What the AI sees'));assert(side.includes('data-side-go="'));
showSide('d');assert(!elements.bmDetailSide.innerHTML.includes('<img src=x'));
role='coo';showSide('c');assert(!elements.bmDetailSide.innerHTML.includes('data-explain-form'));role='user';
rec.workflowStage='MANAGER_REVIEW';showSide('c');assert(!elements.bmDetailSide.innerHTML.includes('data-explain-form'));rec.workflowStage='USER_REVIEW';
rec.lines[0].reason='Supplier rate revised from 1 Nov';rec.lines[0].reasonCategory='RATE_REVISED';role='manager';rec.workflowStage='MANAGER_REVIEW';
showSide('a');assert(elements.bmDetailSide.innerHTML.includes('Supplier rate revised from 1 Nov'));assert(elements.bmDetailSide.innerHTML.includes('bm-reason-chip'));

// Reason categories identical in browser and server.
const py=fs.readFileSync(__dirname+'/../../backend/invoice_verification.py','utf8');
const pyCats=py.match(/REASON_CATEGORIES=\(([^)]*)\)/)[1].match(/'([A-Z_]+)'/g).map(x=>x.replace(/'/g,''));
assert.deepEqual(REASON_CATEGORIES.map(c=>c.key),pyCats);

// Quotation: keyboard palette, row navigation, custom Q-number.
const qjs=fs.readFileSync(__dirname+'/../../web/quotation_workbench.js','utf8'),qhtml=fs.readFileSync(__dirname+'/../../web/quotation_workbench.html','utf8');
assert(qjs.includes('installCommandPalette'));assert(qjs.includes('requestedQuotationNumber'));assert(qhtml.includes('id="quoteNumberInput"'));
assert(!/id="feeQuickCommand" list=/.test(qhtml));
const vhtml=fs.readFileSync(__dirname+'/../../web/invoice_verification.html','utf8');
assert(vhtml.indexOf('id="bmDetailSide"')<vhtml.indexOf('invoice_verification.js'),'drawer markup must exist before the script runs');
console.log('V130A REGRESSION PASS: SST / multiple / quantity / equipment / surcharge / rate / rounding diagnosis, trip proof, cause graph & filter, stepper, keyboard reason drawer, role locks, escaping, Q-number + palette wiring');
