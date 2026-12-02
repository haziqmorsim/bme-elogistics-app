// V1A: supplier quote reader — no wrong fees ticked. Made-up quotes (no real supplier or customer data):
// an e-mail full of vessel / ETD / free-time / notes; a lorry quote with truck sizes as columns; a numbered
// table with AT COST / FOC / TBA and remarks; a reply that quotes the earlier e-mail; LSS vs LSF.
const fs=require('fs'),assert=require('assert');
global.window=globalThis;
require(__dirname+'/../../web/quote_aligner.js');require(__dirname+'/../../web/quote_doc_parser.js');
const D=JSON.parse(fs.readFileSync(__dirname+'/../fixtures/v1a_quotes.json','utf8'));
const Q=window.BMQuoteDoc,A=window.BMQuoteAligner;let n=0;
const ok=(c,m)=>{assert(c,m);n++;};
const used=r=>r.lines.filter(l=>l.use);
const find=(r,re)=>r.lines.find(l=>re.test(l.description));
const names=r=>used(r).map(l=>l.description).join(' / ');

// ── e-mail with vessel, ETD, free time, closing time and notes: only the 7 real fees
{const r=Q.parse(D.adv);
 ok(used(r).length===7,'adv: 7 fees ticked, got '+names(r));
 ok(['Ocean freight','BAF','LSS','THC origin','B/L fee','Seal','Trucking Subang - Westports'].every(d=>used(r).some(l=>l.description===d)),'adv: the right 7 fees: '+names(r));
 const det=find(r,/detention|free time/i);ok(det&&!det.use&&det.optional&&det.warnings.some(w=>/after free time/i.test(w)),'adv: detention after free time is not ticked');
 ok(!r.lines.some(l=>/closing|vessel|etd|eta|transit|weight limit|payment|valid/i.test(l.description)),'adv: vessel / ETD / closing 12:00 / notes are not fees');
 ok(!r.lines.some(l=>l.rate===12||l.rate===26500||l.rate===30&&/day/i.test(l.uom)),'adv: times, weight limits and payment days are not prices');
 ok(find(r,/^Seal$/).qtyFromCargo===2,'adv: seal per container × 2 containers');
 ok(find(r,/^Ocean freight$/).qtyFromCargo===2&&find(r,/^Ocean freight$/).uom==='40HC','adv: ocean freight per 40HC × 2');
 ok(find(r,/^Trucking/).qty===2,'adv: trucking × 2 trips');
 ok(r.facts.project==='ST7101'&&r.facts.origin==='Port Klang'&&r.facts.destination==='Bintulu','adv: RFQ number and route');
 ok(/SEALINK FREIGHT/.test(r.meta.supplier),'adv: supplier from the signature');}
// ── lorry quote with truck sizes as columns: one size ticked per move, the others are alternatives
{const r=Q.parse(D.lorry);
 const pk=r.lines.filter(l=>/Port Klang/.test(l.description)),pg=r.lines.filter(l=>/Pasir Gudang/.test(l.description));
 ok(pk.length===3&&pg.length===3,'lorry: 3 truck sizes per move');
 ok(pk.filter(l=>l.use).length===1&&pg.filter(l=>l.use).length===1,'lorry: one size ticked per move');
 ok(pk.every(l=>l.family==='HAULAGE'&&l.uom==='TRIP')&&/^Transport /.test(pk[0].description),'lorry: route lines are transport per trip');
 ok(pk.slice(1).every(l=>l.alternative&&l.reasons.some(x=>/truck size/i.test(x))),'lorry: other sizes say why they are not ticked');
 ok(r.lines.filter(l=>/Waiting/.test(l.description)).every(l=>!l.use),'lorry: waiting time after 2 hours is not ticked');
 ok(find(r,/^Toll/).status==='included','lorry: toll included');}
// ── numbered table: AT COST / FOC / TBA, remarks with prices, SST and Grand Total
{const r=Q.parse(D.table);
 ok(used(r).filter(l=>l.rate!=null).map(l=>l.description).join('|')==='Haulage PGU - factory|Lift on / lift off|Customs clearance (K2)','table: the priced fees: '+names(r));
 ok(find(r,/^Haulage/).qty===2&&find(r,/^Lift on/).qty===2,'table: quantities from the Qty column');
 ok(!find(r,/^Port charges/).use&&find(r,/^Port charges/).status==='at-cost','table: AT COST with “-” amount is not ticked');
 ok(find(r,/^Fumigation/).status==='included','table: FOC = included');
 ok(!find(r,/^Storage/).use&&!find(r,/^Overtime/).use,'table: remarks with prices are not ticked');
 const ot=find(r,/^Overtime/);ok(ot.rate===200&&ot.rangeTo===350&&ot.warnings.some(w=>/range/i.test(w)),'table: “RM 200 - 350” flagged as a range');
 ok(r.check[0].ok&&r.check[0].withTax&&r.check[0].printed===3410,'table: fees + SST = Grand Total');
 ok(!r.facts.project,'table: “Ref: BM-2026-118” is not a project number');
 ok(/ACE LOGISTICS/.test(r.meta.supplier||'')||!r.meta.supplier,'table: supplier not taken from the wrong place');
 ok(!r.lines.some(l=>/Tel|Mobile|Lot 2045|Jalan/.test(l.description)),'table: contact / address are not fees');}
// ── reply that quotes the earlier e-mail; prices per container size written in the description
{const r=Q.parse(D.reply);
 ok(names(r)==='Sea freight Port Klang - Kota Kinabalu 40GP / THC · 40GP / Documentation / DO fee at POD / EDI','reply: only the 40GP fees: '+names(r));
 ok(find(r,/20GP$/).notInCargo&&find(r,/THC · 20GP/).notInCargo,'reply: 20GP lines say the cargo is 1 x 40GP');
 ok(r.check[0].ok&&r.check[0].printed===5185,'reply: ticked fees = the supplier’s total');
 ok(!r.lines.some(l=>l.rate===4100),'reply: the price in the quoted earlier e-mail is not a fee');
 ok(r.meta.supplier!=='Tan','reply: the sender of the quoted e-mail is not the supplier');
 ok(r.ignored.some(i=>/Earlier e-mail/.test(i.reason)),'reply: the quoted e-mail is listed as ignored');
 ok(r.facts.project==='ST7120','reply: RFQ number still read from the thread');}
// ── a quote forwarded to us (the quote is below "Original Message"): still read
{const r=Q.parse('FYI\n-----Original Message-----\nFrom: Sales <s@x.com>\nSent: Monday\nSubject: Quote\nOcean freight USD 900/20GP\nTHC RM 650/20GP\n');
 ok(used(r).length===2,'forwarded: the quote under the separator is read when nothing came before it');}
// ── LSS and LSF are different charges
{const fam=d=>A.family(d);
 ok(fam('LSF')==='LSF'&&fam('Low sulphur fuel surcharge')==='LSF'&&fam('IMO 2020 surcharge')==='LSF','LSF family');
 ok(fam('LSS')==='LSS'&&fam('Low Sulphur Surcharge')==='LSS','LSS family');}
console.log('V1A JS TESTS: '+n+' passed');
