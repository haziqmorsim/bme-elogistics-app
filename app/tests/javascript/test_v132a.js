'use strict';
// V132A · quotation→invoice bridge, workflow/overview wiring, price history, Excel-speed quotation grid.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// ── 1. Bridge chart must add up exactly: quote + differences + not-quoted = invoice ──
const vsrc=fs.readFileSync(__dirname+'/../../web/invoice_verification.js','utf8');
const context={state:{record:null,dashboardFilter:'all',showAllFees:false},E:()=>({}),esc,can:()=>false,canPrepare:()=>false,canApprove:()=>false,   /* 1C91: the page's own helpers for the two steps */
 closeSide:()=>{},wizard:()=>{},render:()=>{},stageOf:()=>'USER_REVIEW',console};
context.BMFeeBoard=require(__dirname+'/../../web/fee_match_board.js');vm.createContext(context);
const a=vsrc.indexOf('function feeDiagnosis(r,q,delta,split=false){'),b=vsrc.indexOf('const CODES=window.BM_VERIFICATION_CODES||{};',a);
assert(a>0&&b>a);
vm.runInContext(vsrc.slice(a,b)+';globalThis.qa={bridgeData,bridgeHtml,dashboardHtml,vxRM,vxCompact};',context);
const qa=context.qa;
const rec={id:'r',quotationNumber:'Q-1000000',invoiceRef:'INV<9>',supplier:'CNC',workflowStage:'USER_REVIEW',
 quoteLines:[{id:'q1',fee:'B/L',total:400,qty:1,uom:'SET',unitRate:400},{id:'q2',fee:'Transport',total:1800,qty:1,uom:'TRIP',unitRate:1800},{id:'q3',fee:'THC',total:700,qty:1,uom:'20GP',unitRate:700}],
 lines:[{id:'a',description:'B/L FEE',netRM:500,quantity:1,uom:'SET',quoteRowId:'q1',status:'Variance'},
        {id:'b',description:'TRANSPORT 20T',netRM:3600,quantity:2,uom:'TRIP',quoteRowId:'q2',status:'Variance'},
        {id:'c',description:'THC',netRM:650.01,quantity:1,uom:'20GP',quoteRowId:'q3',status:'Variance'},
        {id:'d',description:'SEAL FEE',netRM:45.5,quantity:1,uom:'SET',status:'Unmatched'},
        {id:'e',description:'OCR line',netRM:null,quantity:1,uom:'SET',status:'Unmatched'}]};
const bd=qa.bridgeData(rec);
const steps=bd.steps||bd;
const list=Array.isArray(steps)?steps:[];
assert(list.length>=3,'bridge has steps');
const total=list.find(s=>s.final),start=list[0];
const moved=list.filter(s=>!s.total&&!s.final).reduce((n,s)=>n+(s.dir==='down'?-Math.abs(s.value):s.value),0);
assert(Math.abs(start.value+moved-total.value)<0.011,`bridge adds up: ${start.value}+${moved} vs ${total.value}`);
assert(Math.abs(total.value-4795.51)<0.011,'invoice NET total = sum of priced lines '+total.value);
const html=qa.bridgeHtml(rec);
assert(html.includes('Quotation → invoice bridge')&&!html.includes('INV<9>'),'bridge renders and escapes');
const dash=qa.dashboardHtml(rec);
assert(dash.includes('vx-bridge'),'dashboard embeds the bridge');
assert(qa.vxRM(-1234.5)==='−RM 1,234.50','negative money');
// ── 2. Wiring: overview, workflow card, price history, queue badge ──
for(const needle of ["'/api/invoice-verification/overview'","function vxWorkflowHtml","data-wf=\"user_complete\"","data-wf=\"manager_submit\"","data-wf=\"return_user\"","data-wf=\"return_manager\"","data-wf=\"coo_finalize\"","'/api/invoice-verification/cost-history?'","BM_VERIFICATION_QUEUE","data-side-approve","function drawerHistoryShell"])assert(vsrc.includes(needle),'verification wiring: '+needle);
assert(!/prompt\(/.test(vsrc.slice(vsrc.indexOf('function vxWorkflowAction'),vsrc.indexOf('function vxWorkflowAction')+3000)),'workflow uses inline forms, not prompt()');
const vhtml=fs.readFileSync(__dirname+'/../../web/invoice_verification.html','utf8');
for(const id of ['overviewView','historyView','vxQueueBadge','bmDetailSide','message'])assert(vhtml.includes(`id="${id}"`),'verification html: '+id);
assert(vhtml.indexOf('id="bmDetailSide"')<vhtml.indexOf('invoice_verification.js'),'drawer markup before script');
assert(fs.existsSync(__dirname+'/../../web/bm_verification_v132.css')&&fs.existsSync(__dirname+'/../../web/bm_quotation_v132.css'),'V132 stylesheets present');
// ── 3. Quotation grid helpers (formulas, Excel paste parsing) ──
const qsrc=fs.readFileSync(__dirname+'/../../web/quotation_workbench.js','utf8');
const qc={};vm.createContext(qc);
const take=(from,to)=>{const i=qsrc.indexOf(from),j=qsrc.indexOf(to,i);assert(i>0&&j>i,'slice '+from);return qsrc.slice(i,j);};
vm.runInContext(take('function rateAmount(raw){','const docFactory')+take('function qxCalc(src){','function qxCommit(el){')+take('function qxParseTSV(text){','function qxPasteMatrix(')+take('function qxParseBulk(text){','function qxOpenPaste(')+';var doc={suppliers:[{id:"s1"},{id:"s2"}]};globalThis.G={qxEvaluate,qxCalc,qxParseTSV,qxParseBulk};',qc);
const G=qc.G;
assert.strictEqual(G.qxEvaluate('=120*1.06','rate').value,'127.2');
assert.strictEqual(G.qxEvaluate('1.2k','rate').value,'1200');
assert.deepStrictEqual({...G.qxEvaluate('600/trip','rate')},{value:'600',uom:'TRIP'});
assert.strictEqual(G.qxEvaluate('US 2*300','rate').value,'US 600');
assert.strictEqual(G.qxEvaluate('RM 1,250','rate').value,'1250');
assert.strictEqual(G.qxEvaluate('250','rate'),null,'plain numbers untouched');
assert.strictEqual(G.qxEvaluate('TBA','rate'),null,'text untouched');
assert.strictEqual(G.qxEvaluate('=1/0','qty'),null,'division by zero rejected');
assert.strictEqual(G.qxEvaluate('2x3','qty').value,'6');
assert.throws(()=>G.qxCalc('alert(1)'),'no code execution');
assert.deepStrictEqual(JSON.parse(JSON.stringify(G.qxParseTSV('A\t1\n"B\nC"\t2\n\n'))),[['A','1'],['B\nC','2']]);
const bulk=G.qxParseBulk('Fee\tRate\nB/L\t250\t1\tSET\t280\t1\tSET\nTHC\t100\t200\n');
assert.strictEqual(bulk.lines.length,2);assert.strictEqual(bulk.lines[0].bids[1].rate,'280');assert.strictEqual(bulk.lines[1].bids[1].rate,'200');
for(const needle of ['qxPasteMatrix','QX_TEMPLATES','qxShortcuts','/api/quotation-cost-history?','qxUndo','Alt+M'])assert(qsrc.includes(needle),'quotation grid wiring: '+needle);
assert(qsrc.includes("if(e.detail>=2){QX.edit=true;return;}")&&qsrc.includes("e.preventDefault();qxFocus(el,false);"),'one click selects the cell so arrow keys move (Excel model)');
assert(qsrc.includes("if(e.target.closest('select,button,input,textarea'))return;"),'double-click inside a cell edits, it does not open Details');
const qhtml=fs.readFileSync(__dirname+'/../../web/quotation_workbench.html','utf8');assert(qhtml.includes('bm_quotation_v132.css'));
// V132D wiring

for(const n of ['data-side-override','vxOverrideNote','excludeRef:rec.invoiceRef','HARD_BLOCKERS'])assert(vsrc.includes(n),'V132D verification wiring: '+n);
for(const n of ['qxApplyImport','/api/quotation-board/parse-excel','qxExcelFile','no prices in file'])assert(qsrc.includes(n),'V132D Excel import wiring: '+n);
const ssrc=fs.readFileSync(__dirname+'/../../server.py','utf8');assert(ssrc.includes("val('excludeRef',80)")&&ssrc.includes('/api/quotation-board/parse-excel'),'V132D server routes');
const hsrc=fs.readFileSync(__dirname+'/../../web/index.html','utf8');for(const n of ['bm-v132d-insights','bm-v132d-journey3d','bm-v132d-tilt'])assert(hsrc.includes(n),'V132D hub layer: '+n);
console.log('V132A REGRESSION PASS: bridge arithmetic & escaping, overview/workflow/price-history wiring, quotation formulas, Excel paste parsing, templates & shortcuts');
