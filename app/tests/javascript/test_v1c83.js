// 1C83: Start a job — the lorry quotes of the route (job_lorry_pick.js); the quotation reader's plain table rates
// (bm_lorry.js); the load plan given lorry by lorry, as the AI's moves are checked (packing_lorry.js fixed / scoreOf).
// Synthetic data only.
const assert=require('assert');const fs=require('fs');const vm=require('vm');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
global.window=global;
require(W+'bm_lorry.js');
const L=window.BMLorry;

// ── the quotation reader: a plain rate in a table row, its unit column, and what is not a rate ──────────────
const rows=L.ratesFromText('No Description Rate (RM) Per\n1 20T 40ft flatbed lorry 1950 Trip\n2 10T lorry 1200 Trip\n3 Lorry crane 10T 950 Day\nValidity: valid until 31/03/2027\nQuotation 2026 for 20T lorry\nNPR400 lorry 3 ton\nCredit 120 days for 10T lorry');
const got=rows.map(o=>[o.label,o.rate,o.uom]);
ok(got.some(r=>r[1]===1950&&r[2]==='TRIP'),'a rate like a year (1950) followed by its unit (Trip) is a rate: '+JSON.stringify(got));
ok(got.some(r=>r[1]===1200&&r[2]==='TRIP'),'a plain rate after a word ("lorry 1200") is read — only a letter right before the digits is a code');
ok(got.some(r=>r[1]===950&&r[2]==='DAY'),'"950 Day": the unit column after the rate says per day');
ok(!got.some(r=>r[1]===2026||r[1]===400||r[1]===120),'a year, a model code (NPR400) and "120 days" are not rates');
ok(L.ratesFromText('20T 40ft lorry RM 1,800.00 per trip').map(o=>o.uom).join()==='TRIP'&&L.ratesFromText('Lorry crane 10T RM 900.00 / day').map(o=>o.uom).join()==='DAY','the units written out still work');
ok(L.money('NPR400 truck').length===0&&L.money('lorry 1200').length===1,'money(): a code is not a price, a number after a word is');

// ── the lorry quotes of a route: both stores, valid first, the rate it came from kept ────────────────────────
require(W+'job_lorry_pick.js');
const LP=window.BMJobLorryPick;
const day=n=>{const d=new Date();d.setDate(d.getDate()+n);return d.toISOString().slice(0,10)};
const LQ={quotes:[{id:'lq1',supplier:'Example Logistics',ref:'EL-77',validUntil:day(120),state:'valid',lines:[{id:'a',vehicle:'20T 40ft',from:'EXAMPLE SITE',to:'EXAMPLE PORT',rate:1780,per:'Trip'},{id:'b',vehicle:'Lorry crane 10T',from:'',to:'',rate:1250,per:'Day'}]},
  {id:'lq2',supplier:'Sample Freight',ref:'SF/Q/0011',validUntil:day(-30),state:'expired',lines:[{id:'c',vehicle:'20 ton',from:'EXAMPLE SITE',to:'EXAMPLE PORT',rate:1700,per:'Trip'}]}]};
const QR={records:[{id:'qr1',recordNo:'QR-0002',supplier:'Example Haulage',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',validUntil:day(60),state:'Valid',lines:[{type:'20T 40ft',rate:1800,uom:'TRIP'},{type:'Customs clearance',rate:250,uom:'SET'}]},
  {id:'qr2',recordNo:'QR-0005',supplier:'Sample Movers',origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',validUntil:day(30),state:'Withdrawn',lines:[{type:'20T 40ft',rate:1500,uom:'TRIP'}]},
  {id:'qr3',recordNo:'QR-0009',supplier:'Example Haulage',origin:'ELSEWHERE',destination:'EXAMPLE PORT',validUntil:day(60),state:'Valid',lines:[{type:'20T 40ft',rate:900,uom:'TRIP'}]}]};
global.fetch=async u=>({ok:true,status:200,json:async()=>/lorry-quotes/.test(u)?LQ:QR});
(async()=>{
  await LP.load(true);
  const offers=LP._test.S.data.offers;
  ok(!offers.some(o=>o.vehicle===true||o.vehicle===false)&&offers.every(o=>typeof o.vehicle==='string'),'an offer keeps the vehicle as quoted (text), not a yes/no');
  ok(offers.filter(o=>/customs/i.test(o.vehicle)).every(o=>o.kind==='service'&&!o.isVeh),'a customs line of a quote record is not a lorry (1C84: it is kept as another charge of the route)');
  LP.update({origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',trips:'3'});
  LP.setText('20t');
  const R=LP.rows();
  ok(R.length===4,'the suppliers with a 20T rate on this route — the expired and withdrawn too, for reference; the one on another route left out: '+R.map(r=>r.name).join(', '));
  const byName=Object.fromEntries(R.map(r=>[r.name,r]));
  ok(byName['Example Logistics'].valid&&byName['Example Haulage'].valid&&!byName['Sample Freight'].valid&&!byName['Sample Movers'].valid,'valid quotes apart from the withdrawn or expired ones');
  ok(byName['Example Haulage'].cells[0].o.rate===1800,'the record on another route (RM 900) is not used for this route');
  ok(R.slice(0,2).every(r=>r.valid)&&R.slice(2).every(r=>!r.valid),'the valid ones listed first');
  ok(byName['Example Logistics'].total===1780*3&&byName['Example Logistics'].cells[0].qty===3,'what it comes to: rate × trips × lorries');
  ok(R[0].name==='Example Logistics','the lowest valid first');
  LP._test.S.on=new Set(R.filter(r=>r.valid).map(r=>r.key));
  const C=LP.chosen();
  ok(C.basis==='Trip'&&C.trips===3&&C.types.length===1&&/^Transportation/.test(C.types[0].name),'the lorry fee of the job: '+C.types[0].name);
  const q=C.suppliers.find(s=>s.name==='Example Haulage').cells[0];
  ok(q.rate===1800&&q.uom==='TRIP'&&q.quote.src==='qr'&&q.quote.ref==='QR-0002'&&q.quote.vehicle==='20T 40ft'&&q.quote.lorries===1,'each rate keeps the quote it came from (store, number, vehicle, lorries): '+JSON.stringify(q.quote));
  // two lorries: the quantity follows
  LP._test.S.types.forEach(t=>{t.n=2});
  ok(LP.rows().find(r=>r.name==='Example Logistics').total===1780*3*2&&LP.chosen().suppliers[0].cells[0].quote.lorries===2,'two lorries: trips × 2');
  // by the day: the day rates come first, the trip rates say so
  LP.setText('lorry crane 10t');LP._test.S.basis='Day';LP._test.S.days='4';
  const D=LP.rows().find(r=>r.name==='Example Logistics');
  ok(D&&D.cells.some(c=>c.o&&c.o.per==='Day'&&c.qty===4),'by the day: days × lorries for a day rate');
  ok(LP._test.perOf('PER DAY')==='Day'&&LP._test.perOf('trip')==='Trip'&&LP._test.perOf('')==='Trip','the unit of a quote line');
  ok(LP._test.samePlace('Example Site','EXAMPLE  SITE')&&!LP._test.samePlace('EXAMPLE SITE','EXAMPLE PORT'),'the same place written two ways');

  // ── a plan given lorry by lorry, checked as the planner checks its own ───────────────────────────────────
  const P=require(W+'packing_lorry.js');
  const bx=[];let i=0;
  const add=(id,n,Ln,Wd,H,kg,pt,desc)=>{for(let k=0;k<n;k++)bx.push({i,k,n,id,short:id,label:n>1?`${id} (${k+1}/${n})`:id,L:Ln,W:Wd,H,kg,sec:'S'+i,desc:desc||id,ptype:pt||'CRATE',base:true,haz:false});i++};
  add('B-1',1,8.2,1.6,1.8,9000,'SKID','STEAM DRUM');add('R-1 TO R-6',6,1.3,1.3,1.2,1450,'CRATE','FIREBRICKS');add('G-01',1,2.1,1.1,1.4,800,'CASE','AIR COMPRESSOR');
  add('T-1 TO T-3',3,7.9,1.1,.9,2600,'BUNDLE','BOILER TUBES');add('I-1 TO I-4',4,1.2,1,1.1,180,'CRATE','INSULATION');
  const F=JSON.parse(JSON.stringify(P.FLEET));
  const own=P.optimize(bx,F,{ms:800});
  const groups=own.lorries.map(l=>({type:l.V.id,keys:l.boxes.map(P.boxKey)}));
  const same=P.fixed(bx,F,groups);
  ok(same.ok&&same.lorries.length===own.lorries.length&&Math.abs(P.scoreOf(same)-P.scoreOf(own))<1,'the planner\'s own plan given back holds and costs the same');
  ok(same.lorries.every(l=>l.axles.every(a=>a.kg<=a.limit+1)),'… every axle within its limit');
  const g2=JSON.parse(JSON.stringify(groups));const last=g2.pop();g2[0].keys.push(...last.keys);
  const merged=P.fixed(bx,F,g2);
  ok(merged.ok===false&&/lorry 1/.test(merged.why),'a move that overloads a lorry is refused, naming the lorry: '+merged.why);
  ok(/no lorry type/.test(P.fixed(bx,F,[{type:'nope',keys:groups[0].keys}]).why),'an unknown lorry type is refused');
  ok(/on no lorry/.test(P.fixed(bx,F,groups.slice(0,1)).why),'every package must be on a lorry');
  ok(/on two lorries/.test(P.fixed(bx,F,[groups[0],{type:groups[0].type,keys:[groups[0].keys[0]]}].concat(groups.slice(1))).why),'a package on two lorries is refused');
  const one=P.fixed(bx,F,own.lorries.map(()=>null).concat([]).length?bx.filter(b=>b.L>0).map(b=>({type:own.lorries[0].V.id,keys:[P.boxKey(b)]})):[]);
  ok(one.ok&&one.lorries.length===bx.length&&P.scoreOf(one)>P.scoreOf(own),'a lorry per package holds but costs more — the AI plan is offered only when it saves');

  // ── the page files are wired ──────────────────────────────────────────────────────────────────────────────
  const lp=fs.readFileSync(W+'packing_loadplan.js','utf8'),wb=fs.readFileSync(W+'quotation_workbench.js','utf8'),ja=fs.readFileSync(W+'job_analysis.js','utf8'),qr=fs.readFileSync(W+'quote_records.js','utf8');
  ok(/function aiTry\(m,A\)/.test(lp)&&/P\.fixed\(m\.B\.bx,m\.F,gs,leftOf\(R\)\)/.test(lp)&&/data-lp-aiuse/.test(lp)&&/data-lp-unpin/.test(lp),'the AI moves are checked by the planner before "Use the AI plan"');
  ok(/class="ja-grand"/.test(wb)===false&&/tr class="ja-grand"/.test(ja)&&/ja-svc-row|ja-svcv/.test(ja),'Analysis: the grand total under the supplier names, fumigation & insurance under the fees');
  ok(/function scanReplace\(/.test(qr)&&/data-rep-reason/.test(qr)&&/\/replace`/.test(qr),'Quote records: a new quotation scanned on the record replaces it, with a reason');
  ok(/function qxServicesRender\(/.test(wb)&&/\['grand2','Grand total \(MYR\)'\]/.test(wb),'the worksheet: fumigation & insurance beside the comparison, the grand total');
  for(const f of ['job_lorry_pick.js','quote_records.js','packing_loadplan.js','job_analysis.js','quotation_workbench.js','packing_combine.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
  console.log('test_v1c83.js:',n,'checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
