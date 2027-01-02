const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(__dirname+'/../../web/invoice_verification.js','utf8');
const start=source.indexOf('function dashboardData(rec){'),end=source.indexOf('const CODES=window.BM_VERIFICATION_CODES||{};',start);
assert(start>=0&&end>start);
const box={state:{dashboardFilter:'all',showAllFees:false},esc:s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))};
box.BMFeeBoard=require(__dirname+'/../../web/fee_match_board.js');vm.createContext(box);vm.runInContext(source.slice(start,end)+';globalThis.fn={dashboardData,dashboardHtml};',box);
const {dashboardData:data,dashboardHtml:html}=box.fn;
const fee=(id,netRM,quoteRowId,more={})=>({id,description:id,netRM,quoteRowId,flags:[],status:'Pending',...more});
const quote=(id,total)=>({id,total,description:id});
const review=(lines,quotes)=>({invoiceRef:'TEST',quotationNumber:'Q-100000000000000000',supplier:'CLS',workflowStage:'USER_REVIEW',lines,quoteFeeOptions:quotes});
let r=review([fee('Documentation',20,'q1'),fee('EDI',30,'q2'),fee('Handling',116.88,'q3',{reason:'Waiting for supplier clarification'}),fee('VGM',48.70,'q4',{evidencePending:true})],[quote('q1',20),quote('q2',30),quote('q3',144),quote('q4',60)]);
let d=data(r);assert.equal(d.matched,2);assert.equal(d.exceptions,2);assert.equal(d.variance,-38.42);assert.equal(d.reasonNeeded,1);assert.equal(d.pendingEvidence,1);assert(!/Decision brief|bm-donut|bm-stepper/.test(html(r)));assert(html(r).includes('Waiting for supplier clarification'));assert(html(r).includes('>Needs a reason<'));assert(html(r).includes('>Explained<'));
{const h=html(r);assert(h.indexOf('data-dash-line="Documentation"')<h.indexOf('data-dash-line="Handling"'),'1D85: in the order of the job, each beside its fee');assert(h.indexOf('class="fb')>0&&h.indexOf('class="fb')<h.indexOf('vx-more-fold'),'the fees, then everything else folded')
 const u=html(review([fee('Documentation',20,'q1'),fee('Storage',30,null)],[quote('q1',20)]));assert(u.indexOf('data-dash-line="Storage"')<u.indexOf('data-dash-line="Documentation"'),'what the job has not stands at the top')}
r=review([fee('Split A',60,'q1'),fee('Split B',40,'q1')],[quote('q1',100)]);d=data(r);assert.equal(d.quoteComparable,100);assert.equal(d.matchedAmount,100);assert.equal(d.variance,0);assert.equal(d.repeated,1);assert.equal(d.exceptions,2);
r=review([fee('Missing',null,'q1'),fee('Clean',20,'q2'),fee('Extra',10,null)],[quote('q1',100),quote('q2',20)]);d=data(r);assert.equal(d.quoteComparable,20);assert.equal(d.matchedAmount,20);assert.equal(d.variance,0);assert.equal(d.incompleteScopes,1);assert.equal(d.missing,1);assert.equal(d.unmatched,1);assert(d.partial);assert(html(r).includes('1 fee(s) have no amount yet'));
r=review([fee('No match',50,null)],[quote('q1',100)]);d=data(r);assert.equal(d.comparableScopes,0);assert(html(r).includes('no price for these fees'));assert(html(r).includes('RM 50.00 not quoted'));
r=review([fee('<script>alert(1)</script>',50,'q1',{reason:'<img src=x onerror=alert(1)>'})],[quote('q1',100)]);assert(!html(r).includes('<script>'));assert(!html(r).includes('<img'));
r=review([fee('Approved',10,'q1',{status:'VerifiedQuotation'})],[quote('q1',10)]);assert.equal(data(r).approved,1);assert.equal(data(r).exceptions,0);
console.log('V126A regression PASS: complete scopes, split quote, missing NET, unpriced fee, reason/evidence, filtering, long Q-number, HTML escaping, COO status');
