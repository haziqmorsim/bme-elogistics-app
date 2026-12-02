// V1C·8: the supplier dashboard is a horizontal bar chart (fee by fee, a bar per supplier), and the 3D packing board
// answers "what can be gained?" for the Analysis page without being opened. Synthetic data only.
const assert=require('assert');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};

// ── the dashboard: what a row of the chart draws ─────────────────────────────────────────────────────────
const D=require(__dirname+'/../../web/quote_dashboard.js');
ok(typeof D.model==='function'&&typeof D.bars==='function'&&typeof D.render==='function'&&D.marker===undefined&&D.logTicks===undefined,'the module draws bars: model, bars, render — no line-chart helpers');
const sup=[{id:'a',name:'Alpha'},{id:'b',name:'Beta'},{id:'c',name:'Gamma'},{id:'d',name:'Nobody'}];
const rows=[
 {no:1,id:'f1',name:'Ocean freight',section:'Freight',cells:{a:{price:18000},b:{price:19500},c:{price:null},d:{price:null}}},
 {no:2,id:'f2',name:'Document fee',section:'Freight',cells:{a:{price:40},b:{price:35},c:{price:60},d:{price:null}}},
 {no:3,id:'f3',name:'THC',section:'Port',cells:{a:{price:500,na:true},b:{price:420},c:{price:null},d:{price:null}}},
 {no:4,id:'f4',name:'Seal',section:'Port',cells:{a:{price:25},b:{price:25},c:{price:25},d:{price:null}}}];
const M=D.model(rows,sup);
ok(M.suppliers.map(s=>s.name).join()==='Alpha,Beta,Gamma'&&M.feeCount===4,'a supplier without any rate is not drawn');
const money=v=>v.toFixed(2);
{const B=D.bars(M.fees[1],M.suppliers,'own',0,{money});
 ok(B.length===3&&B.map(b=>b.s.name).join()==='Alpha,Beta,Gamma','one bar per supplier, in worksheet order');
 ok(Math.abs(B[2].w-1)<1e-9&&Math.abs(B[0].w-40/60)<1e-9&&Math.abs(B[1].w-35/60)<1e-9,'own scale: the dearest quote of the fee is the full bar, the others in proportion — from zero');
 ok(B[1].low&&B[1].sub==='lowest'&&B[0].sub==='+14%'&&B[2].sub==='+71%'&&B[0].text==='RM 40.00','the amount stands behind the bar; the lowest is named, the others say how much dearer');}
{const B=D.bars(M.fees[0],M.suppliers,'own',0,{money});
 ok(B[2].none&&B[2].w===0&&B[2].text==='not quoted'&&B[2].v===null,'a fee that is not quoted has no bar — never a zero-length one that reads as free');}
{const B=D.bars(M.fees[2],M.suppliers,'own',0,{money});
 ok(B[0].none&&B[0].text==='N/A'&&B[1].w===1&&B[1].sub==='','N/A is said as N/A; a single quote is not called the lowest');}
{const B=D.bars(M.fees[3],M.suppliers,'own',0,{money});
 ok(B.every(b=>b.w===1&&!b.low&&b.sub===''),'the same price everywhere: nobody is "lowest"');}
{const top=20000,B=D.bars(M.fees[1],M.suppliers,'rm',top,{money});
 ok(Math.abs(B[0].w-40/top)<1e-9&&B[0].text==='RM 40.00','one RM scale: every bar against the same top');
 const P=D.bars(M.fees[1],M.suppliers,'pct',80,{money});
 ok(P[1].w===0&&P[1].text==='lowest'&&Math.abs(P[2].w-(60-35)/35*100/80)<1e-9&&P[2].text==='+71%'&&P[2].sub==='RM 60.00','% above the lowest: the cheapest has no bar, the amount moves behind the percentage');}
{const S=M.sections,B=D.bars(S[0],M.suppliers,'own',0,{money});
 ok(S.length===2&&S[0].name==='Freight'&&B[2].part&&/1 of 2 fees/.test(B[2].sub)&&!B[0].part,'sections: a supplier who quoted only part of a section is marked as partial');}
ok(JSON.stringify(D.ticks(20000))===JSON.stringify([0,5000,10000,15000,20000])&&D.ticks(0).length===2,'round axis steps for the shared scales');

// ── the 3D packing board: suggestions without the page, and an open board is left alone ──────────────────
const F=require(__dirname+'/../../web/packing_fit.js');
function El(tag){const kids=new Map();
  return {tagName:tag||'DIV',innerHTML:'',textContent:'',hidden:false,value:'',checked:false,dataset:{},style:{},
    classList:{add(){},remove(){},toggle(){},contains(){return false}},
    querySelector(sel){if(/\[data-pkg=|^tr\[|^details/.test(sel))return null;if(!kids.has(sel))kids.set(sel,El(sel==='.pkb-cap'?'P':'DIV'));return kids.get(sel)},
    querySelectorAll(){return []},addEventListener(){},scrollIntoView(){}}}
global.window={BMPackFit:F};global.document={};
require(__dirname+'/../../web/packing_board.js');
const B=window.BMPackBoard;
ok(typeof B.propose==='function'&&typeof B.applyAll==='function','the board offers propose() and applyAll()');
const toasts=[];const ctx=(list,insight)=>({list,insight:insight||{actions:[],diff:null},api:async()=>({}),toast:m=>toasts.push(m),theme:()=>'dark'});
const row=(id,desc,L,W,H,kg,extra)=>Object.assign({id,n:1,desc,cat:'Other',key:desc,kgEach:kg,kg,L,W,H,cbmEach:L*W*H,cbm:L*W*H,sheet:'PACKING LIST'},extra||{});
const brick={desc:'COMMON RED BRICKS 215 X 100 X 65',qty:650,uom:'PCS',each:650,g:{k:'box',a:.215,b:.1,c:.065,what:'block',src:'desc'}};
const listA={label:'PB-A',packages:[row('A-1','COMMON RED BRICKS',1.2,1.15,1.5,1800,{items:[brick],sec:'REFRACTORY',ptype:'CASE',lk:'RED BRICK',pickup:'YARD B'})],unmeasured:[],sections:[{sec:'REFRACTORY'}],methods:{},plan:null};
const listB={label:'PB-B',packages:[row('B-1','COMMON RED BRICKS',1.2,1.15,1.5,1800,{items:[brick],sec:'REFRACTORY',ptype:'CASE',lk:'RED BRICK',pickup:'YARD B'}),row('B-2','ID FAN',2.4,2.1,2.3,2600,{items:[],sec:'FANS',ptype:'PACKAGE'})],
  unmeasured:[{id:'B-9',desc:'VG STRUCTURE',items:[]}],sections:[],methods:{},plan:null};
const insB={actions:[{id:0,type:'resize',proven:true,save:.41,pkg:'B-1',item:'COMMON RED BRICKS',from:'1.2 × 1.15 × 1.5',to:'1.2 × 1.15 × 1.2',refList:'PB-OLD',refPkg:'T-3'}],diff:{missing:[],ref:{label:'PB-OLD'}}};
const before=B.propose(listB,insB);
ok(Array.isArray(before)&&before.some(s=>s.type==='resize'&&s.pkg==='B-1'&&Math.abs(s.save-.41)<1e-9&&s.vendor==='YARD B'&&s.sec==='REFRACTORY'),'propose(): the proven size from an earlier shipment, with its package, section and supplier');
ok(before.some(s=>s.type==='missing')&&before.every(s=>typeof s.title==='string'&&typeof s.applied==='boolean'),'propose(): a package without a size is listed too; every entry is plain data');
const host=El();B.sync(host,ctx(listA));
ok(B.state().label==='PB-A','a board is open on list A');
const again=B.propose(listB,insB);
ok(B.state().label==='PB-A'&&again.length===before.length,'asking about list B leaves the open board on list A');
ok(B.propose(null).length===0&&B.propose({label:'X',packages:[row('X-1','SOMETHING',1,1,1,10)]},{}).length===0,'nothing to propose for nothing, or for a list without item lines');
// a list with a saved plan: the plan is read against that list (a step already in the plan is reported as applied)
{const planned=JSON.parse(JSON.stringify(listB));planned.label='PB-P';planned.plan={dims:{0:[1.2,1.15,1.2]},nest:[{g:0,h:1}],moves:[],added:[],ticks:[]};
 let err=null;const ce=console.error;console.error=(...a)=>{err=a.join(' ')};
 const P=B.propose(planned,insB);console.error=ce;
 ok(err===null&&P.some(s=>s.type==='resize'&&s.pkg==='B-1'&&s.applied===true)&&P.some(s=>s.type==='nest'&&s.applied===true&&/B-1/.test(s.title)&&/B-2/.test(s.title)),
    'propose() with a saved plan: no error; the plan is read against that list — its resize and its nest are reported as already applied');
 ok(B.state().label==='PB-A','…and the open board is still on list A');}
// applying everything on the open board resizes what is proven
const hostB=El();B.sync(hostB,ctx(listB,insB));
const t0=B.state().totals.ca,nApplied=B.applyAll();
ok(nApplied===1&&Math.abs(t0-B.state().totals.ca-.414)<.01&&/1 step applied/.test(toasts.pop()||''),'applyAll(): the proven step is applied and the plan total follows');
ok(B.applyAll()===0&&/Nothing to apply/.test(toasts.pop()||''),'…and a second time there is nothing left to apply');
console.log(`V1C8 JS TESTS: ${n} passed, 0 failed`);
