// 1C87: Quote records › Compare quotations — the price history on the left: each supplier a step line of what its
// quotations came to for the same cargo, earlier (replaced) quotations kept on it (synthetic names only)
const fs=require('fs'),path=require('path'),vm=require('vm');const ROOT=path.join(__dirname,'..','..');
const src=fs.readFileSync(path.join(ROOT,'web/quote_records.js'),'utf8');
const calc=require(path.join(ROOT,'web/quote_record_calc.js'));
let P=0,F=0;const check=(n,ok,i='')=>{ok?P++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,400)))};
const grab=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);let i=src.indexOf('{',a),d=0;for(;i<src.length;i++){if(src[i]==='{')d++;else if(src[i]==='}'&&--d===0)break}return src.slice(a,i+1)};
// 1D20: the chart itself is drawn by quote_data_ui.js, for Lorry Quotes too
const W={addEventListener(){}};vm.runInNewContext(fs.readFileSync(path.join(ROOT,'web/quote_data_ui.js'),'utf8'),{window:W,document:{}});
const line=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);return src.slice(a,src.indexOf('\n',a))};
const ctx={calc,UI:W.BMQuoteUI};vm.createContext(ctx);
vm.runInContext([line('const rm ='),line('const MONTHS ='),line('const localDay ='),line('const day ='),line('const dnum ='),line('const isoOf ='),line('const short ='),
  "var esc=s=>String(s==null?'':s).replace(/[&<>\"']/g,c=>'&#'+c.charCodeAt(0)+';');var stKey=y=>y.k||'valid';var C=()=>calc;var todayIso=()=>'2026-12-18';",
  line('const PH_COL ='),grab('function phSeries('),grab('function priceChartHtml(')].join('\n').replace(/^\s*const /gm,'var '),ctx);
const run=s=>vm.runInContext(s,ctx),J=JSON.stringify;
const L=r=>[{type:'Lorry 10T',rate:r,uom:'TRIP'}];
const cranes={id:'a',recordNo:'Q2612-04',supplier:'Example Cranes Sdn Bhd',validFrom:'2026-12-01',validUntil:'2027-01-31',lines:L(1000),
  history:[{validFrom:'2026-06-01',validUntil:'2026-11-30',lines:L(900),replacedAt:'2026-12-01T09:00:00'},{validFrom:'2026-01-01',validUntil:'2026-05-31',lines:L(800),replacedAt:'2026-06-01T09:00:00'}]};
const crOld={id:'b',recordNo:'Q2512-02',supplier:'Example Cranes',validFrom:'2025-09-01',validUntil:'2025-12-31',lines:L(750),k:'expired'};
const haul={id:'c',recordNo:'Q2612-05',supplier:'Example Haulage',validFrom:'2026-11-15',validUntil:'2027-02-28',lines:L(950)};
const cols=[cranes,crOld,haul].map(y=>({y,total:calc.estimate(y,{}).total}));
ctx.cols=cols;const S=run('phSeries(cols, {})');
check('one line per supplier (a supplier\'s records are one line)',S.length===2&&S.map(s=>s.name).sort().join()==='Example Cranes,Example Haulage',J(S.map(s=>s.name)));
const cr=S.find(s=>s.name==='Example Cranes');
check('the line holds every earlier quotation, oldest first',J(cr.pts.map(p=>p.v))===J([750,800,900,1000]),J(cr.pts.map(p=>p.v)));
check('earlier quotations are marked (hollow), the current one is not',J(cr.pts.map(p=>p.was))===J([false,true,true,false]),J(cr.pts.map(p=>p.was)));
check('the cheapest supplier valid today comes first (the first colour)',S[0].name==='Example Haulage'&&S[0].col==='--qr-s1',J(S.map(s=>[s.name,s.cur])));
const html=run('priceChartHtml(cols, {})');
check('the chart: an SVG with a step line per supplier, a dot per quotation, a dot where each line ends and today marked',(html.match(/class="ln"/g)||[]).length===2&&(html.match(/data-qph=/g)||[]).length===7&&(html.match(/class="endc"/g)||[]).length===2&&html.includes('class="now"'),html.slice(0,300));
check('the legend shows the rise since the first quotation',html.includes('▲ RM 250.00 since Sep 2025'),html.match(/qr-ph-legend[\s\S]{0,400}/)[0]);
check('a dot opens its quotation',html.includes('data-qopen="a"')&&html.includes('data-qopen="b"'));
check('the earlier quotations counted in the note: the replaced ones and the one that ended',html.includes('3 earlier quotations on the chart'),html.match(/qr-ph-note[^<]*/)[0]);
ctx.none=[{y:{id:'z',supplier:'Example X',lines:[]},total:null}];
check('no totals: a short note, no empty chart',run('priceChartHtml(none, {})').includes('No totals to chart yet'));
check('the latest price written at the end of each line',(html.match(/class="endl/g)||[]).length===2&&html.includes('>RM 1,000<'),html.match(/class="endl[^<]*</g));
console.log(`${P} passed, ${F} failed`);process.exit(F?1:0);
