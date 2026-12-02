// V1C·7: the 3D packing board opens for every list — also one saved by an earlier version (package rows only, no item
// lines) — and one part that cannot be drawn never blanks the rest. Synthetic data; a very small stand-in for the page.
const assert=require('assert');
const F=require(__dirname+'/../../web/packing_fit.js');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
// the board reports a part it cannot draw on the console; the two deliberate failures below are kept quiet
const quiet=f=>{const e=console.error;console.error=()=>{};try{return f()}finally{console.error=e}};

// ── the engine: a package nothing is known about is not "empty"
{const e=F.layout({L:2,W:1,H:1},[]);
 ok(e.blocks.length===0&&e.room.length===0&&e.reliable===false&&e.fill===null&&e.free===null,'no item lines: no fill figure, no room, not reliable');
 ok(/room in it is not known/.test(F.hostBar({id:'G-2',ptype:'CASE'},e))&&/room in it is not known/.test(F.hostBar({id:'G-2',ptype:'CASE'},e,true))&&/room in it is not known/.test(F.hostBar({id:'G-1',ptype:''},e)),
    'a package with nothing listed inside takes neither a case nor loose items');
 const brick={k:'box',a:.215,b:.1,c:.065,what:'block',src:'desc'},r=F.layout({L:1.2,W:1.15,H:1.5},[{g:brick,n:100,line:0}]);
 ok(r.reliable&&r.room.length>0&&F.hostBar({id:'G-3',ptype:'CASE'},r)==='','a case with known contents and free floor still takes one');
 ok(/does not say whether it is a case/.test(F.hostBar({id:'G-4',ptype:''},r)),'a package whose kind is not on the list takes no case');}

// ── a stand-in for the page: it remembers what the board writes into each part
function El(tag){const kids=new Map();
  return {tagName:tag||'DIV',innerHTML:'',textContent:'',hidden:false,value:'',checked:false,dataset:{},style:{},
    classList:{add(){},remove(){},toggle(){},contains(){return false}},
    querySelector(sel){if(/\[data-pkg=|^tr\[|^details/.test(sel))return null;if(!kids.has(sel))kids.set(sel,El(sel==='.pkb-cap'?'P':'DIV'));return kids.get(sel)},
    querySelectorAll(){return []},addEventListener(){},scrollIntoView(){}}}
global.window={BMPackFit:F};global.document={};
require(__dirname+'/../../web/packing_board.js');
const B=window.BMPackBoard;
const toasts=[];const ctx=list=>({list,insight:{actions:[],diff:null},api:async()=>({}),toast:m=>toasts.push(m),theme:()=>'dark'});
const row=(id,desc,L,W,H,kg,extra)=>Object.assign({id,n:1,desc,cat:'Other',key:desc,kgEach:kg,kg,L,W,H,cbmEach:L*W*H,cbm:L*W*H,sheet:'PACKING LIST'},extra||{});

// ── a list the way an early version saved it: no "items" at all, no section, no kind of package
{const list={label:'PB0001',packages:[row('G-1','STEAM DRUM C/W',6.7,1.95,2.1,11039),row('G-2','WATER DRUM C/W',6.47,1.3,1.4,6000),row('G-3','2" DIA TUBE NO. BMWT 0001',7.93,.9,.85,3900)],unmeasured:undefined,sections:undefined,methods:undefined,plan:null};
 const host=El();
 assert.doesNotThrow(()=>B.sync(host,ctx(list)),'the board opens a list without item lines');n++;
 const bar=host.querySelector('.pkb-bar').innerHTML,items=host.querySelector('.pkb-items').innerHTML,side=host.querySelector('.pkb-side').innerHTML,cap=host.querySelector('.pkb-cap').textContent;
 ok(list.packages.every(p=>Array.isArray(p.items)&&p.items.length===0),'every package gets an (empty) item list');
 ok(/saved without its item lines/.test(host.innerHTML),'the page says the list was saved without its item lines');
 ok(/As on the sheet/.test(bar)&&/3 packages/.test(bar),'the totals are drawn');
 ok((items.match(/class="pkb-card/g)||[]).length===3&&/contents not saved/.test(items)&&!/>empty</.test(items),'all three packages are listed, none is called empty');
 ok(/Contents not saved/.test(side)&&/saved without its item lines/.test(cap),'the selected package says its contents were not saved');
 ok(!/free floor|% full/.test(items+side),'no room and no fill figure are claimed');
 const st=B.state();
 ok(st&&st.label==='PB0001'&&Math.abs(st.totals.cb-(6.7*1.95*2.1+6.47*1.3*1.4+7.93*.9*.85))<1e-6&&st.suggestions.length===0,'state: totals from the rows, no suggestion');
 ok(B._test.tryNest(1,0)===false&&/room in it is not known/.test(toasts.pop()||''),'nothing can be nested on such a list — and the reason is given');}

// ── a list with item lines: no notice, contents drawn
{const brick={desc:'COMMON RED BRICKS 215 X 100 X 65',qty:650,uom:'PCS',each:650,g:{k:'box',a:.215,b:.1,c:.065,what:'block',src:'desc'}};
 const list={label:'PB0002',packages:[row('T-1','COMMON RED BRICKS',1.2,1.15,1.5,1800,{items:[brick],sec:'REFRACTORY',ptype:'CASE',lk:'RED BRICK'}),row('T-2','ID FAN',2.4,2.1,2.3,2600,{items:[{desc:'ID FAN',qty:1,uom:'UNIT',each:1,g:{k:'unknown'}}],sec:'FANS',ptype:'PACKAGE',lk:'ID FAN'})],unmeasured:[],sections:[{sec:'REFRACTORY'},{sec:'FANS'}],methods:{},plan:null};
 const host=El();B.sync(host,ctx(list));
 const items=host.querySelector('.pkb-items').innerHTML;
 ok(!/saved without its item lines/.test(host.innerHTML)&&/% full/.test(items)&&/no sizes/.test(items),'a list with item lines: fill for known sizes, "no sizes" for unknown ones, no notice');
 // one part fails (a broken "packed before" record): it says so in its own place, the rest is drawn
 const list2=JSON.parse(JSON.stringify(list));list2.label='PB0003';list2.methods={'RED BRICK':{}};
 const host2=El();
 assert.doesNotThrow(()=>quiet(()=>B.sync(host2,ctx(list2))),'a part that fails does not stop the board');n++;
 ok(/could not be drawn/.test(host2.querySelector('.pkb-side').innerHTML)&&/As on the sheet/.test(host2.querySelector('.pkb-bar').innerHTML)&&/pkb-card/.test(host2.querySelector('.pkb-items').innerHTML),
    'the broken part says so; totals and packages are still there');}

// ── the engine itself fails on a package: it is shown at its outer size, the board stays
{const real=F.layout;window.BMPackFit=Object.assign({},F,{layout(){throw new Error('boom')}});
 const list={label:'PB0004',packages:[row('X-1','SOMETHING',2,1,1,500,{items:[{desc:'PART',qty:2,uom:'PCS',each:2,g:{k:'box',a:.5,b:.5,c:.5,src:'desc'}}],sec:'OTHER',ptype:'CASE'})],unmeasured:[],sections:[],methods:{},plan:null};
 const host=El();
 assert.doesNotThrow(()=>quiet(()=>B.sync(host,ctx(list))),'an engine error does not blank the board');n++;
 ok(/As on the sheet/.test(host.querySelector('.pkb-bar').innerHTML)&&/pkb-card/.test(host.querySelector('.pkb-items').innerHTML)&&/no sizes/.test(host.querySelector('.pkb-items').innerHTML),'the package is listed without a fill figure');
 window.BMPackFit=F;F.layout=real;}
console.log(`V1C7 JS TESTS: ${n} passed, 0 failed`);
