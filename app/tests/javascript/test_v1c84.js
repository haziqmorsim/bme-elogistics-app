// 1C84: Start a job — the quotes of the route for every kind of job (a lorry, a barge / vessel, containers, LCL …):
// what a quoted line is, the suppliers of the route before anything is picked, a haulier's any-route rate kept to lorry
// jobs, the items picked and their sections in the job. Synthetic data only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
global.window=global;
require(W+'bm_lorry.js');require(W+'job_lorry_pick.js');
const LP=window.BMJobLorryPick,T=LP._test;
// ── what a quoted line is ────────────────────────────────────────────────────────────────────────────────────
const k=t=>T.specOf(t).kind;
ok(k('Barge 300ft')==='vessel'&&k("barge 300'")==='vessel'&&k('LCT')==='vessel'&&k('Landing craft 250ft')==='vessel'&&k('Tug & barge')==='vessel'&&k('Conventional vessel')==='vessel','barges, landing craft, tugs and vessels are vessels');
ok(T.specOf('Barge 300ft').key===T.specOf("barge 300'").key,'"Barge 300ft" and "barge 300\'" are the same vessel');
ok(k('40HC')==='container'&&k("40' HC")==='container'&&k('1 x 20GP DG')==='container'&&k('20ft container')==='container','containers are containers: '+[k('40HC'),k('20ft container')]);
ok(T.specOf('40HC').key==='C:40HC'&&T.specOf('1 x 20GP DG').label==='20GP DG','a container keeps its size and type (and DG)');
ok(k('20T 40ft')==='lorry'&&k('35T low loader')==='lorry'&&k('lorry 20ft container trailer')==='lorry'&&k('40ft container haulage')==='lorry'&&k('20 ton')==='lorry','a lorry (also one carrying a container) is a lorry');
ok(k('LCL freight')==='lcl'&&k('Ocean freight per W/M')==='lcl'&&k('Air freight')==='air'&&k('Courier')==='courier'&&k('Customs clearance')==='service'&&k('THC')==='service','LCL, air, courier and the other charges');
{const one=T.specOf('10T lorry'),two=T.specOf('2 x 10 ton lorry');ok(two.kind==='lorry'&&two.many===2&&/^2 x /.test(two.label)&&two.key!==one.key&&T.fits(one,two)===0&&T.fits(two,T.specOf('2 units 10T lorry'))===100&&!T.specOf('2 x 40HC').many,'1D45: the price of two lorries together is not the price of one')}
const B=T.specOf('Barge 300ft');
ok(T.fits(B,T.specOf('Barge 300ft'))===100&&T.fits(B,T.specOf('Barge 320ft'))>=60&&T.fits(B,T.specOf('Barge 180ft'))===0&&T.fits(B,T.specOf('20T 40ft'))===0,'a barge fits a barge of about the same length — never a lorry');
ok(T.fits(T.specOf('40HC'),T.specOf('40GP'))===0&&T.fits(T.specOf('40HC'),T.specOf('40HC'))===100,'40HC is not 40GP');
// ── the quotes of a barge route ───────────────────────────────────────────────────────────────────────────────
const day=d=>{const x=new Date();x.setDate(x.getDate()+d);return x.toISOString().slice(0,10)};
const LQ={quotes:[{id:'lq1',supplier:'Example Logistics',ref:'EL-77',validUntil:day(90),state:'valid',lines:[{id:'a',vehicle:'Lorry crane 10T',from:'',to:'',rate:1250,per:'Day'},{id:'b',vehicle:'20T 40ft',from:'EXAMPLE JETTY',to:'EXAMPLE ISLAND',rate:1700,per:'Trip'}]}]};
const QR={records:[
 {id:'q1',recordNo:'QR-0011',supplier:'Example Marine',origin:'EXAMPLE JETTY',destination:'EXAMPLE ISLAND',validUntil:day(150),state:'Valid',reviews:[],lines:[{type:'Barge 300ft',rate:45000,uom:'TRIP'},{type:'Stevedoring',rate:3500,uom:'LOT'}]},
 {id:'q2',recordNo:'QR-0012',supplier:'Sample Shipping',origin:'EXAMPLE JETTY',destination:'EXAMPLE ISLAND',validUntil:day(10),state:'Valid',reviews:[],lines:[{type:'Barge 300ft',rate:42000,uom:'TRIP'}]},
 {id:'q3',recordNo:'QR-0013',supplier:'Example Tug',origin:'EXAMPLE JETTY',destination:'EXAMPLE ISLAND',validUntil:day(-10),state:'Expired',reviews:[],lines:[{type:'Barge 300ft',rate:39000,uom:'TRIP'}]},
 {id:'q4',recordNo:'QR-0014',supplier:'Example Forwarding',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',validUntil:day(60),state:'Valid',reviews:[],lines:[{type:'40HC',rate:3200,uom:'CONT'},{type:'LCL freight',rate:95,uom:'W/M'}]}]};
global.fetch=async u=>({ok:true,status:200,json:async()=>/lorry-quotes/.test(u)?LQ:QR});
(async()=>{
  await LP.load(true);
  LP.update({origin:'EXAMPLE JETTY',destination:'EXAMPLE ISLAND',trips:'2',kind:'vessel'});
  let R=LP.rows();
  ok(!R.some(r=>r.offers.some(o=>o.any)),'a haulier\'s rate for any route is not offered on a barge route: '+R.map(r=>r.name));
  ok(R.length===4&&R.find(r=>r.name==='Example Logistics').rel===0,'the suppliers of the route before anything is picked (a lorry on the route is listed, not counted as a vessel)');
  ok(R[0].valid&&!R[R.length-1].valid&&R[R.length-1].name==='Example Tug','valid first, the expired last');
  ok(T.S.data.sources.get('qr:q2').state==='soon','a quote ending within 14 days is said to end soon');
  LP.setText('300ft');
  ok([...T.S.types.values()][0].kind==='vessel'&&[...T.S.types.values()][0].key==='B:BARGE 300','"300ft" in a barge job is a barge of 300 ft');
  R=LP.rows();
  ok(R.length===3&&R.map(r=>r.name).join()==='Sample Shipping,Example Marine,Example Tug','the barge rates compared — the lowest valid first: '+R.map(r=>r.name+' '+r.total));
  ok(R[0].total===84000&&R[0].cells[0].qty===2,'a barge per trip: rate × trips');
  T.S.on=new Set(R.filter(r=>r.valid).map(r=>r.key));
  // + Use: the stevedoring of Example Marine
  const st=T.S.data.offers.find(o=>/Stevedoring/.test(o.vehicle));T.S.types.set(st.key,{key:st.key,label:st.label,spec:null,kind:st.kind,n:1});
  const C=LP.chosen();
  ok(C.types.map(t=>t.section).join()==='Vessel / barge,Charges from the quotes','one section per kind in the job: '+C.types.map(t=>t.section));
  ok(C.types[0].name==='Vessel / barge — Barge 300ft','the vessel fee is named for it');
  const em=C.suppliers.find(s=>s.name==='Example Marine');
  ok(em.cells[0].rate===45000&&em.cells[0].quote.ref==='QR-0011'&&em.cells[1].rate===3500&&em.cells[1].uom==='LOT'&&em.cells[1].qty===1,'each rate with its unit, QTY and the quote it came from');
  ok(C.suppliers.find(s=>s.name==='Sample Shipping').cells[1].rate===null,'a supplier that did not quote an item: no rate for it');
  // containers and LCL on another route: the CBM of the job is the QTY of a per-W/M rate
  LP.reset();LP.update({origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',trips:'',kind:'container',cbm:'12.5'});
  LP.setText('2 x 40HC, LCL freight');
  const C2=LP.rows().find(r=>r.name==='Example Forwarding');
  ok(C2&&C2.cells[0].qty===2&&C2.cells[0].amount===6400&&C2.cells[1].qty===12.5,'containers × their number; LCL per W/M × the CBM of the job');
  ok(LP.rows().every(r=>!r.offers.some(o=>o.any)),'a container job is not offered lorry rate cards for any route');
  // the page files are wired
  const wb=fs.readFileSync(W+'quotation_workbench.js','utf8'),qr=fs.readFileSync(W+'quote_records.js','utf8'),ja=fs.readFileSync(W+'job_analysis.js','utf8');
  ok(/const QS_KIND=\{land:'lorry',conv:'vessel'/.test(wb)&&/kind:qsKind\(\)/.test(wb)&&/post:qsPost,openQuote:qsOpenQuote/.test(wb),'Start a job tells the quotes what the job is');
  ok(/UI\.field\('Status', 'data-qfs', states\.map/.test(qr)&&/function compareHtml\(x\)/.test(qr)&&/function validityHtml\(x\)/.test(qr),'Quote records: the states to choose from, the record compared, its validity');   // 1D20: the validity of a route is on its page
  ok(/function secTotal\(g,list,tk\)/.test(ja)&&/<tfoot>\$\{foot\}<\/tfoot>/.test(ja),'Analysis: the section totals under their fees, the grand total at the bottom');
  for(const f of ['job_lorry_pick.js','quote_records.js','job_analysis.js','quotation_workbench.js','request_view.js','lorry_view.js','left_nav.js','bm_phone_bar.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
  console.log('test_v1c84.js:',n,'checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
