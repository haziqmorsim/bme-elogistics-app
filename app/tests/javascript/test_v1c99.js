// 1C99: what Enter adds in Quick add fee · what a typed rate still waits for · the chat without Claude
const fs=require('fs'),path=require('path');const W=f=>fs.readFileSync(path.join(__dirname,'../../web',f),'utf8');
let P=0,F=0;const ok=(n,c,i='')=>{if(c)P++;else{F++;console.log('FAIL',n,'<-',i)}};
const q=W('quotation_workbench.js'),cut=(a,b)=>{const i=q.indexOf(a);return q.slice(i,q.indexOf(b,i))};
const takes=new Function(cut('function paletteTakes','function installCommandPalette')+';return paletteTakes')();
for(const [t,l,w] of [['Seal fee','Special service fee',false],['Lashing','Lashing inspection',false],['Haulage','Port haulage',false],['thc','THC 40HC',true],['docu','Documentation',true],['ocean fre','Ocean freight',true],['Fumigation','Fumigation charges',true],['b/l','B/L fee',true]])ok(`"${t}" + Enter ${w?'takes':'does not take'} "${l}"`,takes(t,l)===w);
const waits=new Function(cut('const amount=','const round=')+cut('function rateAmount','\nconst docFactory')+cut('function waitsFor','function pendingCell')+';return waitsFor')();
for(const [b,w] of [[{rate:'50'},'needs QTY'],[{rate:'50',qty:'1'},'needs UOM'],[{rate:'50',qty:'1',uom:'SET'},''],[{rate:'USD 50',qty:'1',uom:'SET',fx:'1'},'needs Ex Rate'],[{rate:'-5',qty:'1',uom:'SET'},'check the rate'],[{rate:'TBA'},''],[{rate:'at cost'},''],[{rate:''},''],[{rate:'9',notApplicable:true},''],[{rate:'50',qty:'0',uom:'SET'},'needs QTY']])ok('rate '+JSON.stringify(b)+' → '+(w||'nothing'),waits(b)===w,waits(b));
ok('sending a job nobody has priced asks first',q.includes("action==='to_manager'&&!doc.suppliers.some("));
const b=W('bm_buddy.js');ok('the chat shows the system answer with its records and next questions',b.includes("engine:own?'From this page':'System answer'")&&b.includes('refs:own?refsFrom(c.facts):d.refs||{}'));
ok('a long answer is read from its start',b.includes('el.offsetHeight>log.clientHeight-20'));
ok('the closed fee drawer casts no shadow on the page',W('bm_cobalt.css').includes('#drawer.drawer:not(.open){box-shadow:none!important}'));
ok('full screen shows the rates only — fumigation & insurance stay in the editor',W('quotation_templates.css').includes('body.worksheet-focus #qxSvcPanel{display:none!important}'));
ok('the round buttons step aside while a dialog is open',W('index.html').includes('(function dialogClear()')&&W('bm_buddy.css').includes('body.bm-dialog-on #backTop'));
{ // the owl may step aside only for a dialog that covers its corner — never for the closed fee drawer beside the scroll bar
 const h=W('index.html'),i=h.indexOf('const covers='),src=h.slice(i,h.indexOf(' const any=',i));
 const mk=new Function('document','innerHeight',src+';return covers');const cov=mk({documentElement:{clientWidth:1798}},900);
 const el=(l,t,r,b,hid=false,vis=true)=>({getBoundingClientRect:()=>({left:l,top:t,right:r,bottom:b,width:r-l,height:b-t}),closest:()=>hid?{}:null,checkVisibility:()=>vis});
 ok('the owl stays when the fee drawer is closed (with a scroll bar)',!cov(el(1809,0,2359,900),0,0)&&!cov(el(1798,0,2348,900),0,0)&&!cov(el(1790,0,2340,900),0,0));
 ok('the owl steps aside for an open drawer and a dialog over its corner',cov(el(1248,0,1798,900),0,0)&&cov(el(0,0,1798,900),0,0)&&cov(el(16,16,1700,800),64,60));
 ok('… and stays for a small, hidden or invisible one',!cov(el(700,300,1100,600),0,0)&&!cov(el(0,0,1798,900,true),0,0)&&!cov(el(0,0,1798,900,false,false),0,0));
 ok('an open dialog is looked at again until it is gone',/if\(on&&!t\)t=setTimeout\(calc,350\)/.test(h));
}
const D=require('../../web/job_dashboard.js');globalThis.document={createElement:()=>({}),getElementById:()=>({}),head:{append(){},appendChild(){}}};const draw=st=>{const card={querySelector:()=>null,querySelectorAll:()=>[]};let h='';const host={_jd:{range:'12',table:true},classList:{toggle(){},add(){}},isConnected:true,clientWidth:900,querySelector:()=>null,querySelectorAll:()=>[],append(){},get innerHTML(){return h},set innerHTML(v){h=v}};try{D.render(host,[{id:'1',date:'2026-12-01',status:st}],{today:'2026-12-22',money:v=>v})}catch(e){h=h||e.message}return h};
ok('"Waiting for invoice" is named only when a job is in it',!/Waiting for invoice/.test(draw('Preparing'))&&/In progress/.test(draw('Preparing'))&&/Waiting for invoice/.test(draw('Manager Approved')),draw('Preparing').slice(0,200));
console.log(`test_v1c99: ${P} passed, ${F} failed`);process.exit(F?1:0);
