// 1C89: a search in parts — each comma is one more thing to look for ("sample trucking, from example site to example
// isle port, 10t") in every list; Map supplier quote reading Quote records and Lorry Quotes together; a job taking the
// lorry from Lorry Quotes beside the forwarders' comparison; the opening film's digital twin. Synthetic data only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
const S=require(W+'bm_smart_search.js');
const today='2026-12-10',places=['EXAMPLE SITE','EXAMPLE ISLE PORT','EXAMPLE PORT'];
// ── the parts ───────────────────────────────────────────────────────────────────────────────────────────────────
ok(JSON.stringify(S.segments('a, b; c，d、e'))==='["a","b","c","d","e"]','commas (and ; ， 、) part the search');
ok(JSON.stringify(S.segments('rm 1,234, sample'))==='["rm 1,234","sample"]','a thousands comma stays in its number');
let q=S.parse('sample trucking, from example site to example isle port, 10t',{today,places});
ok(q.route&&q.route.from==='example site'&&q.route.to==='example isle port','the route part is read as the route');
ok(q.segs===3&&JSON.stringify(q.groups)==='[["sample","trucking"],["10T"]]','each word part is its own group');
ok(q.parts.length===3&&q.parts.map(p=>p.kind).join(',')==='words,route,words','one chip for each part, in the order typed');
q=S.parse('from example site, to example isle port',{today,places});
ok(q.route&&q.route.from==='example site'&&q.route.to==='example isle port'&&q.routes.length===1,'"from …" and "to …" in two parts make one route');
ok(q.parts.filter(p=>p.kind==='route').length===1&&(q.parts.find(p=>p.kind==='route').texts||[]).length===2,'… shown as one route chip that takes out both parts');
q=S.parse('example site to example port, example site to example isle port',{today,places});
ok(q.routes.length===2,'two whole routes: either one');
// ── sizes, however they are written ────────────────────────────────────────────────────────────────────────────
ok(S.parse('10 tonner',{today}).terms.join()==='10T'&&S.parse('10-tonne',{today}).terms.join()==='10T','10 tonner = 10-tonne = 10T');
ok(S.parse("40' hc",{today}).terms.join().toUpperCase()==='40HC'&&S.parse('40ft hc',{today}).terms.join().toUpperCase()==='40HC','40\' HC = 40ft hc = 40HC');
ok(S.textMatch('Sample Trucking 10T lorry','trucking, 10t')&&!S.textMatch('Sample Trucking 3T lorry','trucking, 10t'),'every part must be found');
ok(!S.textMatch('Example crane 110T','10t')&&S.textMatch('2x40HC','40hc'),'10T is not found in 110T; 2x40HC has a 40HC');
ok(S.textMatch(['Example Haulage','5 ton lorry'],'example haulage, 5t'),'a row given as a list of strings');
// ── lists of records ───────────────────────────────────────────────────────────────────────────────────────────
const recs=[{origin:'EXAMPLE SITE',destination:'EXAMPLE ISLE PORT',text:'Sample Trucking 10T lorry',date:'2026-12-01'},
  {origin:'EXAMPLE SITE',destination:'EXAMPLE PORT',text:['Sample Trucking 10T lorry'],date:'2026-12-01'},
  {origin:'',destination:'',anyRoute:true,text:'Lorry crane 10T',date:'2026-12-01'},
  {origin:'EXAMPLE SITE',destination:'EXAMPLE ISLE PORT',text:['Example Haulage Two','5 ton lorry'],date:'2026-12-01'}];
const tx=r=>[].concat(r.text).join(' ');
let R=S.filter(recs,'sample trucking, from example site to example isle port, 10t',r=>r,{today});
ok(R.rows.length===1&&tx(R.rows[0])==='Sample Trucking 10T lorry'&&R.rows[0].destination==='EXAMPLE ISLE PORT','the supplier, the route and the size together find the one rate');
R=S.filter(recs,'example site to example isle port, 10t',r=>r,{today});
ok(R.rows.length===2&&R.rows.some(r=>r.anyRoute),'a rate for any route (a crane by the day) is found on every route');
R=S.filter(recs,'example haulage two, 5t',r=>r,{today});
ok(R.rows.length===1&&tx(R.rows[0]).includes('Example Haulage Two'),'a record whose text is one string or a list');
ok(S.without('sample trucking, from example site to example isle port, 10t',S.parse('sample trucking, from example site to example isle port, 10t',{today,places}).parts[1])==='sample trucking, 10t','the × on a chip takes out its part and the comma left behind');
ok(/segs>1&&P\.parts\.length>1/.test(fs.readFileSync(W+'bm_smart_search.js','utf8')),'the chips show a search in parts');
// ── every list reads the parts ─────────────────────────────────────────────────────────────────────────────────
const src=f=>fs.readFileSync(W+f,'utf8');
for(const f of ['master_list.js','packing_page.js','packing_board.js','packing_photos.js','invoice_verification.js','land_dashboard.js','admin_accounts.js','unit_quantity.js','supplier_workflow.js'])
  ok(/function tm\(hay,q\)\{/.test(src(f))&&/S0\.textMatch\(hay,q\)/.test(src(f)),f+': the search in parts');
ok(/<script src="bm_smart_search\.js\?v=1C89"><\/script>/.test(src('quotation_packing_list.html')),'the packing list page loads the search');
ok(/lqParsed\(\)/.test(src('lorry_quotes.js'))&&/chips=lqChips\(\)/.test(src('lorry_quotes.js')),'Lorry Quotes: the search in parts with its chips');
ok(/groups\.every\(g=>rest\(r,g\.join\(' '\)\)\)/.test(src('bm_journey_search.js')),'Journey and the Data Table: each word part on its own');
// ── Map supplier quote: Quote records and Lorry Quotes together ─────────────────────────────────────────────────
const wb=src('quotation_workbench.js');
ok(/>Quote Data<\/button>/.test(wb)&&/\/api\/quotation-lorry-quotes/.test(wb)&&/function qaLorryEntries\(/.test(wb),'Map supplier quote reads Quote records and Lorry Quotes');
ok(/Supplier, route, lorry — e\.g\./.test(wb)&&/qaRecChips/.test(wb),'its search says what to type and shows the parts');
ok(/function qaUseLorry\(e\)/.test(wb)&&/src:'lq'/.test(wb),'a lorry rate card into the job, marked as from Lorry Quotes');
ok(/<option value="svc:lorry">/.test(wb)&&/==='svc:lorry'\?'Lorry transport'/.test(wb),'a haulier\'s lorry beside the comparison (not a column)');
ok(/function svcWords\(/.test(wb)&&/'Lorry transport'/.test(wb),'the totals name the lorry transport beside the comparison');
const jp=src('job_lorry_pick.js');
ok(/function legSups\(\)/.test(jp)&&/leg\.push\(/.test(jp)&&/legSups,KINDS/.test(jp),'Start a job: the hauliers of Lorry Quotes become the lorry leg beside the forwarders');
ok(/'Lorry transport','Fumigation','Insurance','Other service'/.test(src('job_analysis.js')),'Job analysis orders the services: lorry transport first');
ok(/LORRY TRANSPORT/.test(fs.readFileSync(__dirname+'/../../backend/quotation_excel_export.py','utf8')),'the Excel export names the lorry transport');
// ── the opening film: the digital twin ─────────────────────────────────────────────────────────────────────────
// 1C90: the opening was made new (bm3d_opening.js); the checks below follow it
const e3=src('bm3d.js'),op=src('bm3d_opening.js'),intro=src('bm_intro.js'),icss=src('bm_intro.css');
ok(/const SCANU=/.test(e3)&&/function scanD|float scanD/.test(e3)&&/float holo\(/.test(e3),'the engine draws what the scan has not reached as its blueprint');
ok(/if\(uScanP\.x>0\.5&&scanD\(vW\)<0\.0\)discard;/.test(e3),'unlit, textured and shadow parts wait for the scan');
ok(/uPingP/.test(e3)&&/if\(uCut>0\.0&&vUV\.x>uCut\)discard;/.test(e3),'a ring of light; a route drawn as far as it has come');
ok(/eng\.scan=sc<=0\|\|solid\?null:/.test(op)&&/function truckPath\(\)/.test(op)&&/route\.mat\.cut=/.test(op),'the film: a scan line turns it into its blueprint; the route is drawn ahead of the truck');
ok(/call\('Quote records'/.test(intro)&&/call\('Work orders'/.test(intro),'at sea: what the workspace does, pointed out around the ship');
ok(/if\(reduce\)\{s\.T=s\.Tt=CH\[0\]\.key\}/.test(intro),'with reduced motion the film holds still moments (no sweep)');
ok(/function copyShow\(s\)/.test(intro)&&/\.bmi-copy\.in\.gone\{opacity:0/.test(icss),'the words come in when the picture behind them is ready');
ok(/@media \(max-width:760px\)\{[^@]*#bmIntro \.bm3d-call\{display:none!important\}/.test(icss),'no callouts on a phone');
for(const f of ['bm3d.js','bm3d_opening.js','bm_intro.js','bm_smart_search.js','job_lorry_pick.js','lorry_quotes.js'])ok(!/[㐀-鿿]/.test(src(f))||f==='bm_smart_search.js',f+': English only');
console.log('test_v1c89_search.js: '+n+' checks passed');
