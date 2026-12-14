// 1C69: the search that reads routes and dates (every list), the small overview over the job list, and the supplier
// dashboard's earlier prices. Synthetic data only.
const assert=require('assert');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';

// ── search: "from subang to sibu", "jan to dec", statuses, words ─────────────────────────────────────────────
const S=require(W+'bm_smart_search.js');
const today='2026-12-10';
let q=S.parse('from subang to sibu',{today});
ok(q.route&&q.route.from==='subang'&&q.route.to==='sibu'&&!q.period&&!q.terms.length,'route from … to …');
ok(q.parts[0].label==='Subang → Sibu','the route chip is written in title case');
q=S.parse('from January to December',{today});
ok(q.period&&q.period.from==='2026-01-01'&&q.period.to==='2026-12-31','a month range (this year)');
q=S.parse('from nov to feb',{today});
ok(q.period&&q.period.from==='2025-11-01'&&q.period.to==='2026-02-28','a month range over the new year');
q=S.parse('subang to sibu jan to apr 2026 40HC',{today,places:['Boilermech, Subang','SIBU']});
ok(q.route&&q.route.to==='sibu'&&q.period&&q.period.from==='2026-01-01'&&q.period.to==='2026-04-30'&&q.terms.join(' ')==='40HC','route + dates + a word together');
q=S.parse('door to door',{today});
ok(!q.route&&q.terms.join(' ')==='door door','"door to door" stays words, not a route');
q=S.parse('subang to sibu jan to apr 2026 40HC',{today,places:['Boilermech, Subang','SIBU']});
ok(S.without(q.raw,q.parts.find(p=>p.kind==='route'))==='jan to apr 2026 40HC','the × on the route chip takes out the route only');
q=S.parse('pkg to kch',{today});
ok(S.placeMatch('Port Klang Westports',q.route.from)&&S.placeMatch('KUCHING',q.route.to),'short forms: PKG = Port Klang, KCH = Kuching');
q=S.parse('approved last month',{today});
ok(q.status&&q.status.includes('Finalized')&&q.period.from==='2026-11-01'&&q.period.to==='2026-11-30','status words and "last month"');
ok(!S.parse('draft',{today,status:false}).status&&S.parse('draft',{today,status:false}).terms[0]==='draft','other lists keep status words as words');
const rows=[{o:'Boilermech, Subang',d:'SIBU',dt:'2026-03-02',t:'A'},{o:'SIBU',d:'Boilermech, Subang',dt:'2026-05-01',t:'B'},{o:'Port Klang',d:'Kuching',dt:'2025-12-01',t:'C draft'}];
const map=x=>({origin:x.o,destination:x.d,date:x.dt,text:[x.t]});
let r=S.filter(rows,'from subang to sibu',map,{today});
ok(r.rows.length===1&&r.rows[0].t==='A'&&r.back===1,'a list: one the route way, one the other way counted');
ok(S.filter(rows,'from january to december',map,{today}).rows.map(x=>x.t).join()==='A,B','a list by dates');
ok(S.filter(rows,'draft',map,{today}).rows.map(x=>x.t).join()==='C draft','a list by a word');
ok(S.filter(rows,'',map,{today}).rows.length===3,'an empty search shows everything');
ok(/Route[\s\S]*Subang → Sibu[\s\S]*1 more the other way \(Sibu → Subang\)/.test(S.chips(r.P,r.back)),'the line under the search says what it understood');
ok(S.chips(S.parse('draft',{today,status:false}),0)==='','plain words need no line');

// ── the small overview over the job list ─────────────────────────────────────────────────────────────────────
const D=require(W+'job_dashboard.js');
const recs=[{id:1,date:'2026-11-03',status:'Preparing',origin:'Boilermech, Subang',destination:'SIBU'},{id:2,date:'2026-11-20',status:'Manager Approved',value:4000,supplier:'Sample Freight',origin:'Boilermech, Subang',destination:'SIBU'},
  {id:3,date:'2026-10-02',status:'Finalized',value:2500,supplier:'Example Haulage',origin:'Port Klang',destination:'KUCHING',reviewPending:true},{id:4,date:'',status:'Manager Review'},{id:5,date:'2024-01-02',status:'Finalized',ending:true}];
const M=D.model(recs,{today});
ok(M.months.length===12&&M.months[11].key==='2026-12'&&M.months[10].progress===1&&M.months[10].waiting===1&&M.months[9].locked===1,'jobs per month, split by where they stand');
const st=Object.fromEntries(M.stand.map(x=>[x.key,x.n]));
ok(st.Preparing===1&&st['Manager Review']===1&&st['Manager Approved']===1&&st.Finalized===2&&st['~toreview']===1&&st['~ending']===1,'where the jobs stand (the six old count boxes)');
ok(M.routes[0].from==='Boilermech, Subang'&&M.routes[0].to==='SIBU'&&M.routes[0].n===2,'busiest route first');
ok(M.undated===1&&M.older===1&&M.approved===2&&M.value===6500,'undated / older than the period (1C76: "+ 1 older") / the approved value of the period');
ok(JSON.stringify(D.niceTicks(3,4,true))==='[0,1,2,3]','counts on the axis are whole numbers');

// ── supplier dashboard: each supplier's own earlier price ────────────────────────────────────────────────────
const Q=require(W+'quote_dashboard.js');
const sup=[{id:'a',name:'Alpha'},{id:'b',name:'Beta'}];
const rw=[{no:1,id:'f1',name:'Lorry 10T',section:'Transport',cells:{a:{price:1100,hist:{kind:'up',base:'invoice',rate:1000,ratio:1000/1100,date:'2026-05-01',ref:'INV-EX-1',p:10}},b:{price:900,hist:{kind:'down',base:'quote',rate:1000,ratio:1000/900,date:'2026-06-01',ref:'Q-7',p:-10}}}},
          {no:2,id:'f2',name:'B/L fee',section:'Docs',cells:{a:{price:80},b:{price:75,hist:{kind:'odd',base:'quote',rate:300,ratio:4,date:'2026-01-01',p:-75}}}}];
const QM=Q.model(rw,sup);
ok(QM.fees[0].h.a.was===1000&&QM.fees[0].h.a.more===100&&QM.fees[0].h.b.was===1000&&QM.fees[0].h.b.more===-100,'the earlier price at this quantity, and how much more or less');
const A=QM.suppliers.find(s=>s.id==='a').hist,B=QM.suppliers.find(s=>s.id==='b').hist;
ok(A.n===1&&A.up===1&&A.more===100&&B.n===1&&B.down===1&&B.more===-100&&B.odd===1,'per supplier: more or less than its earlier prices; a far-off one is "to check", not counted');
const bars=Q.bars(QM.fees[0],QM.suppliers,'own',0,{money:v=>String(v)});
ok(Math.abs(bars[0].w-1100/1100)<1e-9&&Math.abs(bars[0].m-1000/1100)<1e-9&&Math.abs(bars[1].m-1000/1100)<1e-9,'the tick sits where the earlier price ends, on the same scale as the bars');
const bars2=Q.bars(QM.fees[1],QM.suppliers,'own',0,{money:v=>String(v)});
ok(bars2[1].m===null,'an earlier price that is far off ("check it") gets no tick');
ok(Q.bars(QM.fees[0],QM.suppliers,'own',0,{money:v=>String(v),hist:false}).every(b=>b.m==null),'without history: no ticks (the old drawing)');

console.log('V1C69 JS TESTS: '+n+' passed, 0 failed');
