// V165A: real supplier quotes (names / phones anonymised) — a forwarder's 2-page LCL quote with remarks,
// "-" in the amount column, optional incidental charges and SST; an ad-hoc quote with truck alternatives and
// option totals; a quote pasted as a picture in an e-mail (OCR). Every fee, quantity and total must be right.
const fs=require('fs'),assert=require('assert');
global.window=globalThis;
require(__dirname+'/../../web/quote_aligner.js');require(__dirname+'/../../web/quote_doc_parser.js');
const D=JSON.parse(fs.readFileSync(__dirname+'/../fixtures/v165a_quotes.json','utf8'));
const Q=window.BMQuoteDoc,A=window.BMQuoteAligner;let n=0;
const ok=(c,m)=>{assert(c,m);n++;};
const used=r=>r.lines.filter(l=>l.use);
const find=(r,re)=>r.lines.find(l=>re.test(l.description));
const q=l=>l.qty||l.qtyFromCargo||1;

// ── forwarder quote: 6 ticked fees, + SST 61.62 = Grand Total 1,338.62
{const r=Q.parse(D.fm);
  ok(used(r).length===6,'fm: 6 fees ticked, got '+used(r).map(l=>l.description).join(' / '));
  ok(r.check[0].ok&&r.check[0].withTax&&r.check[0].printed===1338.62&&r.check[0].tax===61.62,'fm: fees + SST = grand total');
  ok(used(r).reduce((a,l)=>a+l.rate*q(l),0)===1277,'fm: ticked fees 1,277');
  const of=find(r,/^Ocean Freight/);ok(of.uom==='CBM'&&q(of)===1&&of.minQty===1,'fm: PER CBM, MIN 1 CBM from the remark');
  ok(!find(r,/^Bill of Lading/).use&&find(r,/^Bill of Lading/).notInTotal,'fm: “-” in the amount column → not in the supplier total');
  ok(!find(r,/K3 Declaration/).use&&find(r,/K3 Declaration/).optional,'fm: (if require) is optional');
  ok(find(r,/K3 Declaration/).warnings.some(w=>/Min 80\.00\/BL/.test(w)),'fm: “Min 80.00/BL” kept as a note');
  ok(find(r,/^Fumigation/).warnings.some(w=>/Thereafter/.test(w)),'fm: “Thereafter …” kept as a note');
  ok(!r.lines.some(l=>/^(min|thereafter)\b/i.test(l.description)||l.description==='MIN'),'fm: notes are not fees');
  ok(r.lines.filter(l=>/Incidental/.test(l.section)).every(l=>!l.use),'fm: incidental section (only when applicable) unticked');
  ok(r.taxes.length===1&&r.taxes[0].amount===61.62&&r.taxes[0].percent===6,'fm: SST amount read');
  const F=r.facts;ok(F.project==='ST7034'&&F.term==='DAP'&&F.origin==='Port Klang'&&F.destination==='Miri','fm: project / term / route');
  ok(F.weightKg===130&&F.chargeableKg===137&&F.volumeCbm===1&&F.mode==='LCL','fm: weight / volume / mode');
  ok(F.equipment[0].qty===1&&/LCL/.test(F.equipment[0].type),'fm: equipment 1 CBM LCL');
  ok(/OCEANIC FORWARDING/.test(r.meta.supplier),'fm: supplier');}
// ── ad-hoc quote: truck alternatives, option totals with SST, MIN 1 CBM found from the total
{const r=Q.parse(D.ftl);
  ok(used(r).length===4,'ftl: 4 fees ticked');
  const nt=find(r,/Normal Truck/),tt=find(r,/Tailgate Truck/);
  ok(nt&&nt.use&&/^Delivery Charges – /.test(nt.description)&&tt&&!tt.use&&tt.alternative,'ftl: a./b. are alternatives under “Delivery Charges”');
  ok(!r.lines.some(l=>/valid/i.test(l.description)),'ftl: “**Valid …” is a note, not part of the B/L fee');
  ok(find(r,/^BL Fee/).description==='BL Fee','ftl: B/L fee description clean');
  ok(r.check[0].ok&&r.check[0].printed===1302&&r.check[0].option,'ftl: matches the Normal Truck option total');
  ok(q(find(r,/^Ocean Freight/))===1&&/minimum 1 CBM/.test(find(r,/^Ocean Freight/).qtyNote),'ftl: 0.82 CBM charged as 1 CBM (what the total uses)');
  ok(r.totals.every(t=>t.value>100),'ftl: list numbers “1.” / “2.” are not totals');
  ok(r.meta.supplier==='HARBOUR LINK SDN BHD','ftl: supplier from the footer (registration no. ignored)');
  ok(r.facts.origin==='Port Klang'&&r.facts.destination==='Miri'&&r.facts.term==='DOOR TO DOOR','ftl: route and term');
  ok(r.facts.weightKg===130&&r.facts.volumeCbm===0.82&&r.facts.dims==='135 × 135 × 45 cm','ftl: cargo details');
  ok(!r.facts.equipment.some(e=>/45GP/.test(e.type)),'ftl: 135 x 135 x 45 cm is not a 45-foot container');}
// ── picture of a quote in an e-mail (OCR)
{const r=Q.parse(D.cj);
  ok(used(r).length===11&&!find(r,/^Marine Insurance/).use,'cj: 11 fees ticked (1C23: Marine Insurance “At cost” is not), got '+used(r).length);
  ok(r.check[0].ok&&r.check[0].printed===2979,'cj: adds up to Total 2,979');
  const tr=find(r,/^Tranportation to/);ok(tr&&tr.rate===2500&&tr.use&&tr.warnings.some(w=>/^Address: Lot 1/.test(w)),'cj: transport priced on the address line');
  ok(find(r,/^Ocean freight Port Klang to Miri$/).family==='OCEAN_FREIGHT','cj: “Port Klang to Miri” per cbm is the ocean freight');
  ok(!find(r,/^Fumigation Fees/).use,'cj: “If Wooden Packing” is optional');
  ok(find(r,/Solas/).uom==='W/M','cj: M3/MT is W/M');
  ok(r.lines.filter(l=>l.uom==='W/M').every(l=>q(l)===1),'cj: rounded-up 1 CBM used');
  ok(!r.lines.some(l=>/chargeable|round up|above items/i.test(l.description)),'cj: shipment lines and notes are not fees');
  ok(r.facts.project==='ST7034'&&r.facts.roundUpCbm===1&&r.facts.chargeableCbm===0.82,'cj: project and chargeable volume');
  ok(r.meta.ref==='QT260820','cj: supplier reference');}
// ── no own-company supplier, matching vocabulary
{const r=Q.parse('From: Boilermech Sdn Bhd\nCompany: BOILERMECH SDN BHD\nTHC RM 450\n');ok(!r.meta.supplier,'own company is never the supplier');}
ok(A.family('Acknowledgement Of DO')==='DELIVERY_ORDER'&&A.family('IBiu OF Lading')==='BILL_OF_LADING'&&A.family('Solas Charges')==='VGM'&&A.family('Cost Recovery Surcharge')==='RECOVERY'&&A.family('Tranportation to site')==='HAULAGE','fee vocabulary');
{const as=A.assign([{description:'Ocean freight Port Klang to Miri',family:'OCEAN_FREIGHT',rate:305,uom:'CBM'}],[{name:'Ocean Freight From Pklg to POD'}],new Map());ok(!/different place/.test(as[0].why),'“to POD” is not a place');}
console.log(`V165A JS TESTS: ${n} passed, 0 failed`);
