/* 1C36: vehicle types and supplier vehicle rates (web/bm_lorry.js). Synthetic quotations only. */
const path=require('path');
const L=require(path.join(__dirname,'..','..','web','bm_lorry.js'));
let passed=0,failed=0;
const check=(name,ok,detail)=>{if(ok)passed++;else{failed++;console.log('FAIL',name,detail===undefined?'':JSON.stringify(detail))}};
const P=s=>L.parse(s);
// every way a vehicle is written
const cases=[['20T 40ft','lorry','20T 40ft'],['40 ft, below 22T','lorry','22T 40ft'],['10 tonner','lorry','10T'],['3-ton lorry','lorry','3T'],
 ['12m flatbed trailer','flatbed','39ft flatbed'],["Prime mover + 40' trailer",'primemover','40ft prime mover'],['35T low loader 3-axle','lowloader','35T low loader 3-axle'],
 ['40HC container','container','40HC container'],["20' GP",'container','20GP container'],['50T mobile crane','crane','50T crane'],
 ['lorry crane (HIAB) 10T','hiab','10T lorry crane (HIAB)'],['10-wheeler','lorry','10-wheeler'],['box van 1T','boxvan','1T box van'],
 ['tipper','tipper','tipper'],['5T forklift','forklift','5T forklift'],['45ft extendable trailer','trailer','45ft extendable trailer']];
for(const [t,k,l] of cases){const p=P(t);check('parse '+t,p.kind===k&&p.label===l&&p.known,p)}
check('words only stays free text',!P('Example brand NPR open').known&&P('Example brand NPR open').words.includes('npr'));
// fitting
const f=(w,o)=>L.fit(P(w),P(o)).score;
check('exact size = 100',f('20T 40ft','20T 40ft')===100&&f('50T crane','50 ton mobile crane')===100&&f('40ft container',"40' container")===100);
check('bigger lorry fits, smaller does not',f('20T 40ft','22T 40ft')>80&&f('20T 40ft','10T 40ft')===0);
check('different length does not fit',f('10T 24ft','10T 40ft')===0);
check('a crane is not a lorry',f('20T 40ft','50T crane')===0&&f('50T crane','20T 40ft')===0);
check('a low loader is not a normal lorry',f('20T 40ft','35T low loader')===0&&f('35T low loader','20T 40ft')===0);
check('1D22: a trailer asked without a size: a 40ft one, not a 5-tonne lorry',f('trailer','5T lorry')===0&&f('trailer','10T 24ft')===0&&f('trailer','20T 40ft')>50&&f('trailer','40ft trailer')>80&&f('5T lorry','5T lorry')===100,[f('trailer','5T lorry'),f('trailer','20T 40ft'),f('trailer','40ft trailer')]);
check('lorry ≈ flatbed ≈ trailer',f('20T 40ft','20T 40ft flatbed trailer')===100&&f('30T 40ft flatbed','30T 40ft trailer')>80);
check('20ft container never for 40ft',f('40ft container','20ft container')===0);
check('fewer wheels / axles does not fit',f('60T low loader 4-axle','60T low loader 3-axle')===0);
check('crane: lifts at least the tonnes',f('30T crane','25T crane')===0&&f('30T crane','50T crane')>50);
// a synthetic supplier quotation with every kind of vehicle
const text=['EXAMPLE HAULAGE SDN BHD','Ref No : EX26-Q001','Description Qty UOM Unit Price Amount','40 ft, below','22T 1 Trip 1,111.00 1,111.00',
 '24 ft, below 10T 1 Trip 777.00 777.00','Prime mover with 40ft flatbed trailer RM 1,234.00 per trip','40\' container haulage RM 888.00',
 '50 Ton mobile crane RM 2,222.00 per day','35T low loader RM 3,333.00 per trip','Remarks:','Standby charges RM 99.00 per hour','SST 6% will be charged'].join('\n');
const o=L.ratesFromText(text);const by=lab=>o.find(x=>x.label===lab&&!x.extra);
check('wrapped size line joined',by('22T 40ft')&&by('22T 40ft').rate===1111,o.map(x=>x.label));
check('unit price, not the amount column',by('10T 24ft')&&by('10T 24ft').rate===777);
check('crane per day',by('50T crane')&&by('50T crane').uom==='DAY'&&by('50T crane').rate===2222);
check('container and low loader read',by('40ft container')&&by('40ft container').rate===888&&by('35T 40ft low loader')===undefined&&by('35T low loader')&&by('35T low loader').rate===3333);
check('lines after Remarks are extras',o.some(x=>x.extra&&x.rate===99)&&!L.ranked(P('20T 40ft'),o).some(x=>x.rate===99));
check('SST read',L.sst(text)===6);
check('best pick per vehicle',L.best(P('20T 40ft'),o).rate===1111&&L.best(P('10T 24ft'),o).rate===777&&L.best(P('40ft container'),o).rate===888&&L.best(P('50T crane'),o).rate===2222&&L.best(P('30T low loader'),o).rate===3333);
check('nothing for a vehicle not quoted',L.best(P('5T forklift'),o)===null&&L.best(P('3T 10ft'),o)===null);
check('a heading line is not joined to the rate under it',(()=>{const r=L.ratesFromText('Lorry rates Subang - Port\n20 Ton 40ft trailer RM 1,050.00 per trip');return r.length===1&&r[0].text.startsWith('20 Ton')})());
check('years and references are not prices',L.money('Quotation 2026 ref 2026-0099 RM 500.00').map(m=>m.value).join()==='500');
// AI lines are used only when the figure is printed
const ai=L.fromAiLines([{description:'20T 40ft lorry',unitPrice:1111,quantity:1,uom:'TRIP'},{description:'10T 24ft lorry',unitPrice:999,quantity:1}],text);
check('AI rate proved by the printed text',ai[0].proved===true&&ai[1].proved===false);
check('row names per kind',L.rowName(P('50T crane'))==='Crane hire — 50T crane'&&L.rowName(P('20T 40ft'))==='Transportation — 20T 40ft'&&L.rowName(P('40HC container'))==='Container haulage — 40HC container');
console.log(`V1C36 LORRY TESTS: ${passed} passed, ${failed} failed`);
process.exit(failed?1:0);
