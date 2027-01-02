// 1C71: the search reads whole sentences (the shared reader, the lists, Journey) — synthetic data only.
const assert=require('assert');const vm=require('vm');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
const S=require(W+'bm_smart_search.js');
const today='2026-12-11';const P=(q,o)=>S.parse(q,{today,...(o||{})});

// ── a sentence: the words around what is looked for are left out ─────────────────────────────────────────────────
let q=P('can you show me the approved jobs from subang to sibu last month please');
ok(q.route&&q.route.from==='subang'&&q.route.to==='sibu'&&q.period&&q.period.from==='2026-11-01'&&q.status&&q.status.includes('Finalized')&&!q.terms.length,'a whole sentence → route, dates, status, nothing else '+JSON.stringify(q.terms));
q=P('I want to see the work orders for sample freight in march',{own:'all'});
ok(q.kinds.includes('workorder')&&q.period.from==='2026-03-01'&&q.terms.join(' ')==='sample freight','"work orders" says where to look (Ctrl K), the supplier stays');
q=P('I want to see the work orders for sample freight',{own:'workorder'});
ok(q.kinds.includes('workorder')&&q.terms.join(' ')==='sample freight','… on the work order list its own name is a filler word');
q=P('delivery charges to sibu',{own:'quotation'});
ok(q.terms.join(' ')==='delivery charges'&&q.route&&q.route.to==='sibu','… another list\'s name stays a word there ("delivery charges")');
q=P('may i see the jobs to kuching');
ok(q.route&&!q.route.from&&q.route.to==='kuching'&&!q.terms.length&&!q.period,'"may I …" is not the month of May');
q=P('what are the jobs waiting for invoice',{own:'all'});
ok(q.status&&q.status.join()==='Manager Approved'&&!q.kinds.includes('fees'),'"waiting for invoice" stays a status, not the invoices');
q=P('saya nak cari semua job dari subang ke sibu');
ok(q.route&&q.route.from==='subang'&&q.route.to==='sibu'&&!q.terms.length,'Malay: saya nak cari semua … dari … ke …');
q=P('从subang到sibu的job',{own:'all'});
ok(q.route&&q.route.from==='subang'&&q.route.to==='sibu'&&q.kinds.includes('quotation')&&!q.terms.length,'Chinese: 从 … 到 … 的 job');
q=P('上个月 sample freight 的发票',{own:'all'});
ok(q.period&&q.period.from==='2026-11-01'&&q.kinds.includes('fees')&&q.terms.join(' ')==='sample freight','Chinese: 上个月 (last month), 发票 (invoices)');
q=P('jobs last week');ok(q.period&&q.period.from==='2026-11-30'&&q.period.to==='2026-12-06','"last week" (Monday to Sunday)');
q=P('jobs to kuching yesterday',{own:'all'});ok(q.period&&q.period.from==='2026-12-10'&&q.period.to==='2026-12-10'&&q.kinds.includes('quotation'),'"yesterday"');

q=P('cari kerja ke sibu bulan lepas');ok(q.route&&q.route.to==='sibu'&&!q.route.from&&q.period&&q.period.from==='2026-11-01'&&!q.terms.length,'Malay: cari kerja ke … bulan lepas (last month)');
q=P('penghantaran ke kuching minggu lepas',{own:'all',places:['Subang','Kuching']});ok(!q.kinds.length&&q.route.to==='kuching'&&q.period.label==='Last week'&&q.terms.join(' ')==='delivery','Malay: penghantaran (delivery: a word, no list of its own since 1D88), minggu lepas (last week)');
q=P('senarai invois bulan Mac',{own:'all'});ok(q.kinds.includes('fees')&&q.period.from==='2026-03-01'&&!q.period.word&&!q.terms.length,'Malay: invois (invoices), bulan Mac (March)');
q=P('arahan kerja untuk sample freight',{own:'all'});ok(q.kinds.includes('workorder')&&q.terms.join(' ')==='sample freight','Malay: arahan kerja (work orders)');
q=P('which jobs are waiting for approval',{own:'all'});ok(q.status&&q.status.includes('Manager Review')&&!q.terms.length,'"waiting for approval" — all of it the status');
q=P('jobs pending the COO approval');ok(q.status&&q.status.includes('COO Review')&&!q.terms.length,'"pending the COO approval"');
q=P('did we deliver to bintulu in october');ok(q.route&&!q.route.from&&q.route.to==='bintulu'&&q.period.from==='2026-10-01'&&!q.terms.length,'"did we deliver to …" — the verb is not a place');
// "from" + a name that is no place of the list: the name (a supplier), not a route
const PL=['Boilermech, Subang','SIBU','KUCHING','Port Klang'];
q=P('invoices from sample freight last month',{own:'all',places:PL});ok(!q.route&&q.terms.join(' ')==='sample freight'&&q.kinds.includes('fees')&&q.period.from==='2026-11-01','"invoices from Sample Freight" — a supplier, not a place');
q=P('jobs from subang',{places:PL});ok(q.route&&q.route.from==='subang'&&!q.terms.length,'… "from Subang" — a place of the list stays the route');
q=P('quotes from example haulage to sibu',{places:PL});ok(q.route&&q.route.from==='example haulage'&&q.route.to==='sibu','… both sides written: the route as written');
q=P('to sign',{own:'workorder',places:PL});ok(!q.route&&q.terms.join()==='sign','… "to sign" on the work orders: words');
q=P('jobs to sibu blahblahxyz',{places:PL});ok(q.route&&q.route.to==='sibu'&&q.terms.join()==='blahblahxyz','… "to sibu blahblahxyz": the route, then a word');
q=P('jobs from subang kindly',{places:PL});ok(q.route&&q.route.from==='subang'&&!q.route.to&&!q.terms.length,'… "from subang kindly": the place, the filler gone');
q=P('from port klang 40ft',{places:PL});ok(q.route&&q.route.from==='port klang'&&q.terms.join()==='40ft','… "from port klang 40ft": the place, then the size');
// a month that is part of a name ("MEI HUA TRANSPORT"): read as dates nothing, a record has the word
{const rows=[{o:'Port Klang',d:'Kuching',dt:'2026-02-01',t:'MEI HUA TRANSPORT SDN BHD'},{o:'Port Klang',d:'Kuching',dt:'2026-05-03',t:'Example Haulage'}];
 const map=x=>({origin:x.o,destination:x.d,date:x.dt,text:[x.t]});
 let r=S.filter(rows,'MEI HUA TRANSPORT',map,{today});ok(r.rows.length===1&&r.rows[0].t.startsWith('MEI HUA')&&!r.P.period&&r.P.terms.join(' ')==='MEI HUA TRANSPORT','a month inside a name: the name is found ("MEI HUA TRANSPORT")');
 r=S.filter(rows,'may',map,{today});ok(r.rows.length===1&&r.rows[0].t==='Example Haulage'&&r.P.period.label==='May 2026','… a month alone that finds something stays the month');
 r=S.filter(rows,'in mei',map,{today});ok(r.rows.length===1&&r.rows[0].t==='Example Haulage','… "in Mei": the month (Malay)');}

// ── the left side of "X to Y" that is not a place ─────────────────────────────────────────────────────────────────
q=P('B/L fee to Sibu');ok(q.route&&!q.route.from&&q.route.to==='Sibu'&&q.terms.join(' ')==='B/L fee','"B/L fee to Sibu" — a fee, then the destination (no list of places needed)');
q=P('20 foot trucks to sibu');ok(q.route&&!q.route.from&&q.terms.join(' ')==='20ft trucks','"20 foot trucks to sibu" — the size and the thing are words');
q=P('haulage subang to sibu');ok(q.route&&q.route.from==='subang'&&q.terms.join(' ')==='haulage','"haulage subang to sibu"');
q=P('transport from the subang to sibu please');ok(q.route&&q.route.from==='subang'&&q.route.to==='sibu'&&q.terms.join(' ')==='transport','the route loses the words around it ("the", "please")');
q=P('door to door');ok(!q.route&&q.terms.join(' ')==='door door','"door to door" still words');
q=P('INV-2026-001');ok(!q.period&&q.terms[0]==='INV-2026-001','an invoice number stays a number');

// ── the same thing written another way ──────────────────────────────────────────────────────────────────────────
const has=(t,w)=>S.hasWord(t,w);
ok(has("20' Open Truck",'20ft')&&has('20FT box','20 foot')&&has("40' container",'40-footer'),"20' = 20ft = 20 foot = 40-footer");
ok(has('LORRY 10T','10 ton')&&has('10 T lorry','10t')&&has('Lori 10 tonnes','10T'),'10 ton = 10T = 10 tonnes');
ok(has('1 x 40HC','40 HQ')&&has('40 hc','40HC'),'40 HQ = 40HC');
ok(has("20' Open Truck",'trucks')&&has("20' Open Truck",'lorry')&&has('Deliveries','delivery')&&has('Delivery','deliveries'),'one ↔ many; lorry = truck');
ok(!has('Port Klang','lorry')&&!has('Example Haulage','trucks'),'… and nothing more');
ok(P('40 HQ from port klang').terms.join()==='40HC'&&P('10 Ton lorry').terms[0]==='10T','the case as typed stays on the chip (40HC, 10T)');

// ── a word no record has ────────────────────────────────────────────────────────────────────────────────────────
const rows=[{o:'Boilermech, Subang',d:'SIBU',dt:'2026-03-02',t:'Q-1 Sample Freight'},{o:'Port Klang',d:'Kuching',dt:'2026-05-01',t:'Q-2 Example Haulage'}];
const map=x=>({origin:x.o,destination:x.d,date:x.dt,text:[x.t]});
let r=S.filter(rows,'sample freight kindly blahblah',map,{today});
ok(r.rows.length===1&&r.rows[0].t==='Q-1 Sample Freight'&&r.P.ignored.join()==='blahblah','a list: the unknown word is left out (and kept to say so)');
ok(/Left out: <b>blahblah<\/b>/.test(S.chips(r.P,0)),'… the line under the search says so');
r=S.filter(rows,'blahblah',map,{today});ok(r.rows.length===0&&!(r.P.ignored||[]).length,'only an unknown word: nothing found (not everything)');
r=S.filter(rows,'example haulage',map,{today});ok(r.rows.length===1&&S.chips(r.P,0)==='','plain words that are found: no line, as before');
r=S.filter(rows,'the jobs to kuching please',map,{today,own:'quotation'});ok(r.rows.length===1&&r.rows[0].t==='Q-2 Example Haulage','a sentence on a list');

// ── Journey: the fee records ────────────────────────────────────────────────────────────────────────────────────
{const sb={window:{},console,document:{getElementById:()=>null,head:{append(){}},createElement:()=>({})}};sb.self=sb.window;vm.createContext(sb);
  vm.runInContext(fs.readFileSync(W+'bm_smart_search.js','utf8'),sb);
  vm.runInContext('var RECORDS='+JSON.stringify([
    {id:1,origin:'BOILERMECH SUBANG',dest:'SIBU',invoiceDate:'2026-03-04',description:'Haulage 20FT',supplier:'Example Haulage'},
    {id:2,origin:'PORT KLANG',dest:'KUCHING',invoiceDate:'2026-01-15',description:'B/L fee',supplier:'Sample Freight'}])+';',sb);
  vm.runInContext(fs.readFileSync(W+'bm_journey_search.js','utf8'),sb);
  const J=sb.window.BMJourneySearch;const rest=(rec,w)=>[rec.description,rec.supplier].join(' ').toLowerCase().includes(String(w).toLowerCase());
  const ids=t=>vm.runInContext('RECORDS',sb).filter(x=>J.test(x,t,rest)).map(x=>x.id).join(',');
  ok(ids('please show me the haulage from subang to sibu')==='1','Journey: a sentence → the route and the word');
  ok(ids('haulage zzqqxx')==='1'&&J.query('haulage zzqqxx',rest).ignored.join()==='zzqqxx','… a misspelt word among plain words is left out (and said so)');
  ok(ids('zzqqxx')===''&&J.query('zzqqxx',rest)===null,'… one unknown word alone: nothing (not everything)');
  ok(ids('haulage')==='1'&&J.query('haulage',rest)===null,'… plain words that are found: the search as before');
  ok(ids('invoices from example haulage')==='1','… "from Example Haulage" — the supplier (no place of that name)');}
{const sb={window:{},console,document:{getElementById:()=>null,head:{append(){}},createElement:()=>({})}};sb.self=sb.window;vm.createContext(sb);
  vm.runInContext(fs.readFileSync(W+'bm_smart_search.js','utf8'),sb);
  vm.runInContext('var RECORDS='+JSON.stringify([{id:7,origin:'PORT KLANG',dest:'KUCHING',invoiceDate:'2026-02-04',description:'Haulage',supplier:'MEI HUA TRANSPORT'},
    {id:8,origin:'PORT KLANG',dest:'KUCHING',invoiceDate:'2026-05-04',description:'B/L fee',supplier:'Sample Freight'}])+';',sb);
  vm.runInContext(fs.readFileSync(W+'bm_journey_search.js','utf8'),sb);
  const J=sb.window.BMJourneySearch;const rest=(rec,w)=>String(w).toLowerCase().split(/\s+/).every(x=>[rec.description,rec.supplier].join(' ').toLowerCase().includes(x));
  const ids=t=>vm.runInContext('RECORDS',sb).filter(x=>J.test(x,t,rest)).map(x=>x.id).join(',');
  ok(ids('MEI HUA TRANSPORT')==='7','Journey: a month inside a supplier\'s name — the supplier is found');
  ok(ids('may')==='8','… "may" alone: the month');}

console.log(`V1C71 JS: ${n} checks passed`);
