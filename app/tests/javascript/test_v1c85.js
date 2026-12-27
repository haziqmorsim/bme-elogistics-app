// 1C85: what a forwarder's quotation comes to (per W/M, CBM, B/L, trip … a minimum, SST, if incurred, alternatives, USD),
// a new quotation against the one it replaces (by heading, by kind of fee, a lorry under another name), and Start a job
// taking whole quotations of the route into the job. Synthetic data only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
global.window=global;
global.document={createElement:()=>({}),head:{appendChild(){}}};
require(W+'bm_lorry.js');require(W+'fee_names.js');require(W+'quote_aligner.js');require(W+'quote_record_calc.js');require(W+'quote_diff.js');require(W+'job_lorry_pick.js');
const C=window.BMQuoteCalc,D=window.BMQuoteDiff,LP=window.BMJobLorryPick,T=LP._test;
// ── what a quotation comes to ────────────────────────────────────────────────────────────────────────────────
const rec={sstPercent:6,cargo:{cbm:3.2,kg:1500},quotedTotal:{before:924,sst:37.2,total:961.2},lines:[
 {section:'Ocean freight',type:'Ocean freight',rate:95,uom:'W/M',min:95},
 {section:'Origin charges',type:'BL fee',rate:50,uom:'BL',sst:true},
 {section:'Origin charges',type:'Forwarding fee',rate:120,uom:'SET',sst:true},
 {section:'Delivery',type:'Delivery - normal truck',rate:450,uom:'TRIP',sst:true},
 {section:'Delivery',type:'Delivery - tailgate truck',rate:650,uom:'TRIP',sst:true,alt:true},
 {section:'Incidental',type:'Storage',rate:null,uom:'DAY',cond:'if'}]};
let e=C.estimate(rec);
ok(e.fees===924&&e.sst===37.2&&e.total===961.2,'the fees, SST on the fees marked and the total: '+JSON.stringify([e.fees,e.sst,e.total]));
ok(e.check&&e.check.ok&&e.check.diff===0,'… the same as the supplier\'s own total');
ok(e.sections.map(s=>s.name).join()==='Ocean freight,Origin charges,Delivery,Incidental','the fees under their headings, in the order of the quotation');
ok(!e.sections[2].rows[1].counted&&!e.sections[3].rows[0].counted,'an alternative and a fee only if incurred are not counted');
ok(C.qty({uom:'W/M'},{cbm:1,kg:2500})===2.5&&C.qty({uom:'W/M'},{cbm:3.2,kg:1500})===3.2&&C.qty({uom:'TON'},{kg:1500})===1.5&&C.qty({uom:'BL'},{cbm:9})===1,'W/M is the bigger of CBM and tonnes; a B/L is one');
ok(C.amount({rate:95,uom:'W/M',min:190},{cbm:.5,kg:100})===190,'a small cargo pays the minimum');
ok(C.amount({rate:10,uom:'W/M',currency:'USD',fx:4.3},{cbm:3.2})===137.6&&C.amount({rate:10,uom:'W/M',currency:'USD'},{cbm:3.2})===null,'a USD rate at its exchange rate (none: not counted)');
e=C.estimate({...rec,quotedTotal:{total:1000}});ok(!e.check.ok&&e.check.diff===-38.8,'a reading that does not come to their total is flagged');
ok(C.unitWord('W/M')==='W/M'&&C.unitWord('BL')==='B/L'&&C.condWord('tba')==='To be advised','units and conditions in words');
// ── a new quotation against the one it replaces ─────────────────────────────────────────────────────────────
const neu=rec.lines.filter(l=>l.type!=='Forwarding fee').map(l=>({...l}));neu[0].rate=105;neu[2].rate=420;neu.push({section:'Origin charges',type:'Documentation fee',rate:30,uom:'SET'});
let ch=D.diff(rec.lines,neu);const by=t=>ch.find(c=>c.type===t);
ok(by('Ocean freight').dir==='up'&&by('Ocean freight').pct===10.5&&by('Delivery - normal truck').dir==='down','up and down, with the change in %');
ok(by('Forwarding fee').dir==='gone'&&by('Documentation fee').dir==='new'&&by('Storage').dir==='same','left out, new, and a fee with no rate on either side unchanged');
const s=D.summary(ch);ok(s.up===1&&s.down===1&&s.gone===1&&s.new===1,'the summary');
ch=D.diff([{section:'Origin',type:'BL fee',rate:50,uom:'BL'},{section:'Destination',type:'BL fee',rate:80,uom:'BL'}],[{section:'Destination',type:'BL fee',rate:90,uom:'BL'},{section:'Origin',type:'BL fee',rate:50,uom:'BL'}]);
ok(ch[0].old===80&&ch[0].dir==='up'&&ch[1].dir==='same','the same fee is compared under the same heading');
ch=D.diff([{type:'Transportation - normal lorry',rate:480,uom:'TRIP'}],[{type:'Option 1: transport - normal lorry',rate:450,uom:'TRIP'}]);
ok(ch.length===1&&ch[0].dir==='down','the same kind of fee under other words');
ch=D.diff([{type:'Storage',rate:null,uom:'DAY'}],[{type:'Storage',rate:12,uom:'DAY'}]);ok(ch[0].dir==='other','a rate on one side only is a change of terms, not up or down');
ch=D.diff([{vehicle:'20T 40ft',rate:1800,per:'Trip'}],[{vehicle:'20T 40ft flatbed',rate:1950,per:'Trip'}],{type:'vehicle',unit:'per'});ok(ch.length===1&&ch[0].pct===8.3,'a lorry under another name');
// ── Start a job: whole quotations of the route ──────────────────────────────────────────────────────────────
const day=d=>{const x=new Date();x.setDate(x.getDate()+d);return x.toISOString().slice(0,10)};
const QR={records:[
 {id:'w1',recordNo:'QR-0101',supplier:'Example Freight',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',mode:'LCL',validUntil:day(60),state:'Valid',reviews:[],...rec},
 {id:'w2',recordNo:'QR-0102',supplier:'Sample Shipping',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',mode:'LCL',validUntil:day(90),state:'Valid',reviews:[],sstPercent:6,cargo:{cbm:2.5,kg:900},lines:[
  {section:'Ocean freight',type:'Ocean freight',rate:88,uom:'W/M',min:88},{section:'Ocean freight',type:'Bunker surcharge',rate:12,uom:'W/M'},
  {section:'Port charges',type:'Bill of lading fee',rate:45,uom:'BL',sst:true},{section:'Port charges',type:'Customs declaration',rate:150,uom:'SET',sst:true},
  {section:'Delivery',type:'Transportation - normal lorry',rate:480,uom:'TRIP',sst:true},{section:'Incidental',type:'Storage',rate:null,uom:'DAY',cond:'if'}]},
 {id:'w3',recordNo:'QR-0103',supplier:'Example Haulage',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',validUntil:day(60),state:'Valid',reviews:[],lines:[{type:'20T 40ft',rate:1800,uom:'TRIP'}]}]};
global.fetch=async u=>({ok:true,status:200,json:async()=>/lorry-quotes/.test(u)?{quotes:[]}:QR});
(async()=>{
  await LP.load(true);
  LP.update({origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',cbm:'3.2',weight:'1500',kind:'lcl'});
  const Wr=LP.wholeRows();   // 1D22: one load at a time: the LCL quotations here, the lorry rate under its own load
  T.S.load='LORRY 40ft';const Wl=LP.wholeRows();T.S.load='';
  ok(Wr.length===2&&T.loadList().map(x=>x.k).join()==='LCL,LORRY 40ft'&&Wl.length===1&&Wl[0].r.id==='w3'&&Wl[0].e.total===1800,'whole quotations: every quote record of the route — a haulier\'s one-line lorry rate too (no list of single fees any more): '+JSON.stringify([T.loadList(),Wr.map(w=>w.r.id),Wl.map(w=>w.r.id)]));
  ok(Wr[0].r.id==='w1'&&Wr[0].e.total===961.2&&Wr[1].e.total===Math.round((88*3.2+12*3.2+45+150+480+675*.06)*100)/100,'each for this job\'s cargo, the cheapest first: '+Wr.map(w=>w.e.total));
  T.S.whole=new Set(['w1','w2']);
  // 1C85: by kind of fee (the default) — every supplier's fees of one kind on one row, so the columns line up
  T.S.wholeBy='kind';const K=LP.chosen();const krow=l=>K.types.find(t=>t.label===l),kcell=(n,l)=>K.suppliers.find(s=>s.name===n).cells.find(c=>c.typeKey===krow(l).key);
  ok(K.types.map(t=>t.label).join()==='Freight & surcharges,Customs & documents,Delivery & haulage','by kind of fee: one row per kind, in a fixed order: '+K.types.map(t=>t.label));
  ok(kcell('Example Freight','Freight & surcharges').rate===304&&kcell('Sample Shipping','Freight & surcharges').rate===320&&kcell('Sample Shipping','Customs & documents').rate===195&&kcell('Example Freight','Customs & documents').rate===170,'each supplier\'s fees of that kind added up for this job\'s cargo');
  ok(kcell('Example Freight','Delivery & haulage').rate===450&&kcell('Sample Shipping','Delivery & haulage').rate===480&&K.types.every(t=>t.dqty==='1'&&t.duom==='LOT'),'1 LOT each — the alternative lorry and the fees only if incurred left out');
  ok(/Ocean freight/.test(kcell('Sample Shipping','Freight & surcharges').quote.vehicle)&&/Bunker/.test(kcell('Sample Shipping','Freight & surcharges').quote.vehicle),'which fees a row holds goes with the rate (the QR mark)');
  ok(K.suppliers.find(s=>s.name==='Example Freight').sst===37.2,'the SST is the same as fee by fee');
  T.S.wholeBy='fee';
  const Ch=LP.chosen();
  ok(LP.active()&&Ch.types.length===5&&Ch.types.every(t=>t.kind==='quote'),'ticked: one row per fee across both suppliers: '+Ch.types.map(t=>t.label));
  const row=l=>Ch.types.find(t=>t.label===l);
  ok(row('Ocean freight').section==='Ocean freight'&&row('BL fee')&&!row('Bill of lading fee')&&row('Delivery - normal truck')&&!row('Transportation - normal lorry')&&!row('Customs declaration'),'the same fee of each supplier on one row (by its kind and unit — forwarding and customs declaration are both customs)');
  ok(!Ch.types.some(t=>/tailgate|Storage/i.test(t.label)),'alternatives and fees only if incurred are not brought in');
  const ef=Ch.suppliers.find(s=>s.name==='Example Freight'),ss=Ch.suppliers.find(s=>s.name==='Sample Shipping');
  const cell=(sp,l)=>sp.cells.find(c=>c.typeKey===row(l).key);
  ok(cell(ef,'Ocean freight').rate===95&&cell(ef,'Ocean freight').qty===3.2&&cell(ss,'Ocean freight').rate===88&&cell(ss,'BL fee').rate===45,'each supplier\'s rate and QTY in its column');
  ok(cell(ef,'Ocean freight').quote.src==='qr'&&cell(ef,'Ocean freight').quote.ref==='QR-0101','the quote it came from kept with the rate');
  ok(!cell(ef,'Bunker surcharge')&&cell(ss,'Bunker surcharge').rate===12,'a fee one supplier does not charge has no cell for it (N/A in the job)');
  ok(ef.sst===37.2&&ss.sst===40.5,'the SST of the fees marked, per supplier: '+[ef.sst,ss.sst]);
  ok(row('Ocean freight').dqty==='3.2'&&row('BL fee').duom==='SET','the QTY and unit for a supplier without the fee');
  LP.update({cbm:'0.5',weight:'100'});const small=LP.chosen().suppliers.find(s=>s.name==='Example Freight').cells.find(c=>c.quote.vehicle==='Ocean freight');
  ok(small.rate===95&&small.qty===1&&small.uom==='SET'&&small.quote.min===true,'a small cargo: the minimum charge, once');
  LP.untick('Sample Shipping');ok(!T.S.whole.has('w2')&&T.S.whole.has('w1'),'a supplier left out of the job is unticked here too');
  // the page files are wired
  const qr=fs.readFileSync(W+'quote_records.js','utf8'),lq=fs.readFileSync(W+'lorry_quotes.js','utf8'),wb=fs.readFileSync(W+'quotation_workbench.js','utf8');
  ok(/function conflictsOf\(f\)/.test(qr)&&/repOpen\(f, c\)/.test(qr)&&/function lqConflicts\(d,exceptId\)/.test(lq),'a supplier\'s second quotation on a route is reviewed before it is saved — on both pages');
  ok(/t\.kind==='quote'\?\{qty:t\.dqty/.test(wb)&&/notApplicable:true/.test(wb),'the job page builds the whole quotations\' rows');
  ok(!/data-qt-tab="reuse"/.test(wb)&&/QT\.tab=preselectId\?'reuse':'blank'/.test(wb),'Start a job: no "Reuse a past job" tab — it opens on the standard scenarios');
  ok(/id="qxUomBtn"[^>]*>Same QTY for all suppliers</.test(wb)&&/qxOpenSameQty\(\)/.test(wb)&&/function qxOpenSameQty/.test(wb),'the worksheet\'s "Same QTY for all suppliers" (instead of UOM options)');
  ok(/function sqfRows\(\)\{return flatRows\(\)\.filter/.test(wb)&&/SQF\.by==='low'/.test(wb)&&/function sqfSkips\(x,t\)/.test(wb)&&!/id="sqfFee"/.test(fs.readFileSync(W+'quotation_workbench.html','utf8')),'… every fee at once (no fee to pick): each at the QTY of a supplier, the most common, the lowest or the highest; a one-off charge quoted once stays once');
  ok(/function sqfPutBack\(b\)/.test(wb)&&/b\.quotedUom!==undefined/.test(wb)&&/x\.b\.quotedQty===undefined\)x\.b\.quotedQty=/.test(wb),'… the quoted QTY and unit are kept and come back with Restore as quoted');
  for(const f of ['quote_record_calc.js','quote_diff.js','quote_records.js','lorry_quotes.js','job_lorry_pick.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
  console.log('test_v1c85.js: '+n+' checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
