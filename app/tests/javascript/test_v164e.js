// V164E: AI Verification treats an inclusive quoted price (FOB charges incl. THC, B/L …) as one combined amount.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(__dirname+'/../../web/invoice_verification.js','utf8');
const start=source.indexOf('function dashboardData(rec){'),end=source.indexOf('const CODES=window.BM_VERIFICATION_CODES||{};',start);
assert(start>=0&&end>start);
const box={state:{dashboardFilter:'all',showAllFees:false,record:null},esc:s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))};
box.BMFeeBoard=require(__dirname+'/../../web/fee_match_board.js');vm.createContext(box);vm.runInContext(source.slice(start,end)+';globalThis.fn={dashboardData,dashboardHtml};',box);
const {dashboardData:data,dashboardHtml:html}=box.fn;let n=0;
const mk=thc=>({invoiceRef:'T',quotationNumber:'Q-1',supplier:'CLS',workflowStage:'USER_REVIEW',quoteFeeOptions:[{id:'fob',description:'FOB charges',total:1000,includes:['THC','B/L fee','EDI','Seal fee']},{id:'of',description:'Ocean freight',total:2600,includes:[]}],
 lines:[{id:'1',description:'THC',netRM:thc,quoteRowId:'fob',matchBasis:'included',flags:[],status:'Pending'},{id:'2',description:'B/L FEE',netRM:200,quoteRowId:'fob',matchBasis:'included',flags:[],status:'Pending'},{id:'3',description:'EDI',netRM:50,quoteRowId:'fob',matchBasis:'included',flags:[],status:'Pending'},{id:'4',description:'SEAL',netRM:50,quoteRowId:'fob',matchBasis:'included',flags:[],status:'Pending'},{id:'5',description:'OCEAN FREIGHT',netRM:2600,quoteRowId:'of',matchBasis:'name',flags:[],status:'Pending'}]});
let r=mk(700);box.state.record=r;let d=data(r);
assert(d.rows.slice(0,4).every(x=>x.className==='matched'&&x.bundleOk&&x.split));n++;
assert.equal(d.rows[4].className,'matched');n++;
assert.equal(d.exceptions,0);n++;
assert(d.rows[0].includedIn==='FOB charges');n++;
{const h=html(r);assert(h.includes('covers THC, B/L fee, EDI, Seal fee')&&h.includes('4 together')&&!h.includes('class="up"'),'1D85: the fees the price covers stand beside it, together they are the same');}n++;
r=mk(760);box.state.record=r;d=data(r);
assert(d.rows.slice(0,4).every(x=>x.className==='evidence'&&!x.bundleOk));n++;
assert(html(r).includes('+RM 60.00')&&html(r).includes('4 together: <span class="nb">RM 1,060.00'));n++;
// one included fee alone (FOB itself not invoiced) is still a combined review, never "RM 300 below the quotation"
r=mk(700);r.lines=[r.lines[0]];box.state.record=r;d=data(r);
assert(d.rows[0].split&&d.rows[0].diff===null);n++;
assert(html(r).includes('RM 700.00 of it on this invoice')&&!html(r).slice(html(r).indexOf('class="fb'),html(r).indexOf('vx-more-fold')).includes('RM 300.00'));n++;
// a shared quote line WITHOUT an inclusive list keeps the old split behaviour
r=mk(700);r.quoteFeeOptions[0].includes=[];box.state.record=r;d=data(r);
assert(d.rows.slice(0,4).every(x=>x.className==='evidence'&&!x.bundle));n++;
console.log(`V164E JS TESTS: ${n} passed, 0 failed`);
