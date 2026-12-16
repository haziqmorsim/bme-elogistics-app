// 1C82: the lorry load plan (packing_lorry.js) — axle weights from the plate, stacking rules, fewest lorries — synthetic data only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
const P=require(W+'packing_lorry.js');
const near=(a,b,e)=>Math.abs(a-b)<=(e||1);
const FLEET=JSON.parse(JSON.stringify(P.FLEET));
const T40=P.vehicle(FLEET.find(t=>t.id==='t40')),R24=P.vehicle(FLEET.find(t=>t.id==='r24'));

// ── the plate: weights on every axle add up, and follow where the load stands ───────────────────────────────
ok(!T40.problem&&!R24.problem,'the typical lorry types are complete');
let L=P.axleLoads(R24,[{x:3,kg:6000}]);
ok(near(L.axles.reduce((s,a)=>s+a.kg,0),R24.tare+6000),'rigid: the axles carry the unladen weight and the load, no more, no less');
const front=x=>P.axleLoads(R24,[{x,kg:6000}]).axles[0].kg;
ok(front(0)>front(3)&&front(3)>front(6),'rigid: the further back the load stands, the less on the steering axle');
L=P.axleLoads(T40,[{x:6,kg:20000}]);
const pm=L.axles.filter(a=>a.unit==='prime mover').reduce((s,a)=>s+a.kg,0),tr=L.axles.filter(a=>a.unit==='trailer').reduce((s,a)=>s+a.kg,0);
ok(near(pm+tr,T40.tractor.tare+T40.tare+20000),'semi-trailer: prime mover + trailer axles = both unladen weights + the load');
ok(L.gross.some(g=>g.name==='BGK')&&L.gross.some(g=>g.name==='BDM'),'semi-trailer: the trailer BDM and the combination BGK are both checked');
ok(near(L.axles.filter(a=>a.unit==='trailer')[0].kg,L.axles.filter(a=>a.unit==='trailer')[2].kg),'a tridem shares its load (equal limits → equal loads)');
// the window where the centre of the load may be
const w=P.cogWindow(T40,20000);
ok(w&&w[0]<w[1]&&w[0]>=0&&w[1]<=T40.deckL,'there is a place on the deck where 20 t is within every axle limit',w);
ok(P.cogWindow(T40,T40.payMax+2000)===null,'more than the lorry may carry fits nowhere');
ok(T40.payMax<=T40.gross-T40.tare&&T40.payMax<=T40.tractor.gross-T40.tractor.tare-T40.tare,'what a trailer carries stays within BDM − BTM and BGK − BK − BTM');
for(const x of [w[0]+.05,(w[0]+w[1])/2,w[1]-.05]){const l=P.axleLoads(T40,[{x,kg:20000}]);ok(l.axles.every(a=>a.kg<=a.limit+1)&&l.gross.every(g=>g.kg<=g.limit+1),'inside the window every axle holds (x='+x.toFixed(2)+')')}
const out=P.axleLoads(T40,[{x:.2,kg:20000}]);ok(out.axles.some(a=>a.kg>a.limit),'20 t right behind the prime mover overloads its axles');
// a plate figure that cannot be right is reported, not used
ok(P.vehicle(Object.assign({},FLEET.find(t=>t.id==='r24'),{gross:5000})).problem,'BDM below BTM is refused');
ok(P.vehicle(Object.assign({},FLEET.find(t=>t.id==='r24'),{axles:[{name:'BG1',limit:6000,x:-1}]})).problem,'a lorry with one axle is refused');

// ── what may go on what ───────────────────────────────────────────────────────────────────────────────────
const C=(o)=>P.classify(Object.assign({sec:'',desc:'',items:'',ptype:'CRATE',kg:300},o)).rule;
ok(C({desc:'BOILER TUBES 2" DIA'})==='alone','tubes are not stacked on (fragile)');
ok(C({desc:'TUBE PLATE'})==='stack','… a tube plate is steel, it may be');
ok(C({desc:'SIGHT GLASS ASSEMBLY'})==='alone'&&C({desc:'PRESSURE GAUGE'})==='alone'&&C({desc:'CONTROL PANEL'})==='alone','glass, gauges and panels go alone');
ok(C({desc:'ROCKWOOL SLABS'})==='top','insulation rides on top, carries nothing');
ok(C({desc:'FIREBRICKS'})==='stack','crated bricks carry and ride');
ok(C({desc:'PAINT',haz:true})==='alone','dangerous goods go alone');
ok(C({desc:'STEAM DRUM',ptype:'PACKAGE',kg:10900})==='alone','a heavy piece that is not a crate goes alone');
ok(C({desc:'BOLTS',ptype:'BAG'})==='top','not a crate: rides on top only');
ok(C({desc:'GRATING',ptype:'LOOSE'})==='alone'&&C({desc:'PLATFORM RING SEGMENT',ptype:''})==='alone','a bare, loose piece stays on the deck (it would slide or blow off the top)');

// ── stacks: never on what may not carry, never heavier on lighter, never above the fence + allowance ─────────
const box=(id,L,W,H,kg,rule)=>({id,label:id,short:id,L,W,H,kg,rule,sec:'S',desc:id});
let st=P.stacksFor([box('A',1.3,1.3,.8,900,'stack'),box('B',1.3,1.3,.8,500,'stack'),box('C',1.3,1.3,.8,400,'stack'),box('D',1.3,1.3,.8,300,'stack'),box('T',1.2,1.2,.5,100,'alone')],T40);
ok(st.every(s=>s.boxes.length<=3),'at most three high');
ok(st.every(s=>s.boxes.every((b,k)=>k===0||b.kg<=s.boxes[k-1].kg)),'the lighter on the heavier');
ok(st.find(s=>s.boxes.some(b=>b.id==='T')).boxes.length===1,'"alone" stands on its own');
ok(st.every(s=>s.h<=T40.maxH),'within the load height');
const fenced=P.vehicle(Object.assign({},FLEET.find(t=>t.id==='r24'),{fenceH:1.5,overFence:.2}));
st=P.stacksFor([box('A',1.3,1.3,.8,900,'stack'),box('B',1.3,1.3,.8,500,'stack')],fenced);
ok(st.length===2,'a 1.5 m fence: two 0.8 m crates (1.6 m) would put the top one above the fence — kept side by side');
st=P.stacksFor([box('A',1.3,1.3,.7,900,'stack'),box('B',1.3,1.3,.7,500,'stack')],fenced);
ok(st.length===1,'… two 0.7 m crates (1.4 m) stay inside it: stacked');
st=P.stacksFor([box('A',1.3,1.3,1,900,'stack'),box('B',1.3,1.3,1,500,'stack')],fenced);
ok(st.length===2,'… two 1.0 m crates (2.0 m) would rise 0.5 m above the fence: kept side by side');
st=P.stacksFor([box('A',1.3,1.3,1,900,'stack'),box('B',1.3,1.3,1,500,'stack')],R24);
ok(st.length===1,'… on the same lorry without the limit they are stacked');

// ── the fewest lorries: heavy-short and light-long goods are mixed, not split by kind ─────────────────────
const bx=[];for(let k=0;k<8;k++)bx.push(box('S'+k,1.2,1,.5,4500,'stack'));          // 36 t of steel in short crates
for(let k=0;k<8;k++)bx.push(box('P'+k,6,1.1,1,350,'top'));                            // long, light pipe crates
const only=FLEET.map(t=>Object.assign({},t,{on:t.id==='t40'}));
const R=P.optimize(bx,only,{ms:1500});
const placed=R.lorries.flatMap(l=>l.boxes.map(b=>b.id));
ok(new Set(placed).size===placed.length&&placed.length+R.left.length===bx.length,'every package on exactly one lorry, or listed as not loaded');
ok(R.lorries.every(l=>l.axles.every(a=>a.kg<=a.limit+1)&&l.gross.every(g=>g.kg<=g.limit+1)),'no axle and no gross weight over the plate');
for(const l of R.lorries){const s=l.stacks;
  ok(s.every(a=>a.x>=-1e-6&&a.y>=-1e-6&&a.x+a.l<=l.V.deckL+1e-6&&a.y+a.w<=l.V.deckW+1e-6),'every stack on the deck (lorry '+l.no+')');
  ok(s.every((a,i)=>s.every((b,j)=>i===j||a.x+a.l<=b.x+1e-6||b.x+b.l<=a.x+1e-6||a.y+a.w<=b.y+1e-6||b.y+b.w<=a.y+1e-6)),'no two stacks in the same place (lorry '+l.no+')')}
// split by kind (what goes wrong by hand): steel needs 2 trailers by weight, the pipes 2 by floor = 4
ok(R.lorries.length<=3&&R.lorries.length>=Math.max(R.bound.byKg,R.bound.byFloor),'mixed: '+R.lorries.length+' trailers, not the 4 of steel-apart-from-pipes, and never fewer than the bound');
ok(R.lorries.some(l=>l.boxes.some(b=>b.id[0]==='S')&&l.boxes.some(b=>b.id[0]==='P')),'… a trailer carries steel and pipes together');
ok(R.lorries.every(l=>['weight','floor','both'].includes(l.decides)),'each lorry says what fills it');
// what nothing carries
const R2=P.optimize([box('X',14,2,1,500,'stack'),box('Y',2,2,1,60000,'stack')],only,{ms:300,special:false});
ok(R2.lorries.length===0&&R2.left.length===2&&R2.left.every(x=>x.why),'too long or too heavy for the chosen lorries (no special trailers): listed with the reason',R2.left);
const R2b=P.optimize([box('Z',40,2,1,500,'stack')],only,{ms:300});
ok(R2b.left.length===1&&/specialist/.test(R2b.left[0].why),'longer than any trailer at all: listed, a specialist haulier',R2b.left);
// downsizing: a small load goes on the smaller lorry when it carries it
const R3=P.optimize([box('Q',1,1,1,800,'stack')],FLEET,{ms:300});
ok(R3.lorries.length===1&&R3.lorries[0].V.id!=='t40','one small crate: not a 40ft trailer');
// the same list always gives the same plan (restarts use a fixed seed)
const Ra=P.optimize(bx,only,{ms:1500}),Rb=P.optimize(bx,only,{ms:1500});
ok(JSON.stringify(Ra.lorries.map(l=>l.boxes.map(b=>b.id)))===JSON.stringify(Rb.lorries.map(l=>l.boxes.map(b=>b.id))),'the same list, the same plan');
// against the headboard when the axles allow it; moved back only as far as they need
const light=P.optimize([box('L1',1.2,1,1,300,'stack'),box('L2',1.2,1,1,300,'stack')],only,{ms:300}).lorries[0];
ok(Math.min(...light.stacks.map(s=>s.x))<.01,'a light load stands against the front of the trailer');
const heavyR=P.optimize([box('H1',1.2,1.2,1,3000,'stack'),box('H2',1.2,1.2,1,3000,'stack')],FLEET.map(t=>Object.assign({},t,{on:t.id==='r24'})),{ms:300}).lorries[0];
ok(heavyR&&heavyR.axles.every(a=>a.kg<=a.limit+1)&&heavyR.cog>=heavyR.win[0]&&heavyR.cog<=heavyR.win[1],'6 t on a rigid lorry: moved back just enough for the steering axle',heavyR&&[heavyR.cog,heavyR.win]);
// a mix of sizes packs as tightly as the floor allows (the seeded restarts find the 2-trailer plan)
const mixB=[];for(let k=0;k<6;k++)mixB.push(box('M'+k,4,1.2,1,900,'top'));for(let k=0;k<10;k++)mixB.push(box('N'+k,1.2,1.2,1,700,'top'));
const Rm=P.optimize(mixB,only,{ms:1500});ok(Rm.lorries.length===Math.max(Rm.bound.byKg,Rm.bound.byFloor),'mixed sizes: the least possible ('+Rm.lorries.length+')');
// the plan in the form the 3D viewer draws
const d=P.plan3d(R.lorries[0]);
ok(d.plan.placed.length===R.lorries[0].boxes.length&&d.vehicle.axleAt.length===3&&d.axles.length>=5,'plan3d: every package, the trailer axles where the plate puts them, the axle labels');
ok(P.plan3d(P.optimize([box('Q',1,1,1,800,'stack')],FLEET.map(t=>Object.assign({},t,{on:t.id==='r24'})),{ms:200}).lorries[0]).vehicle.body==='fence','a lorry with a high fence is drawn with its fence');

// ── the page: English only, no secrets, wired in ──────────────────────────────────────────────────────────
for(const f of ['packing_lorry.js','packing_loadplan.js','packing_loadplan.css','packing_combine3d.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
const page=fs.readFileSync(W+'packing_loadplan.js','utf8');
ok(/\/api\/quotation-board\/lorry-fleet/.test(page)&&/'\/load-ai'/.test(page),'the page reads and saves the lorry types, and asks the AI');
ok(/position:\s*sticky/.test(fs.readFileSync(W+'packing_loadplan.css','utf8'))===false,'nothing sticky');
ok(/function estimate\(x,bx,P,S\)/.test(page)&&/noSize\(x\)/.test(page)&&/no size or weight on the sheet/.test(page)&&/lp-est/.test(page),'packages the sheet gives no size for go on a lorry at the size of their kind, marked est.');
ok(/function planOf\(/.test(page)&&/function planFor\(/.test(page)&&/sum\(planFor\(list,bx,F,kind\|\|'lorry'\)\)/.test(page)&&/const R=planFor\(ctx\.list,B\.bx,F\)/.test(page),'the Overview and the page share one plan (1C83: the AI plan chosen, else the planner\'s)');
const l3=fs.readFileSync(W+'lorry_3d.js','utf8'),e3=fs.readFileSync(W+'bm3d.js','utf8');
ok(/!\(mode==='load'&&o\.userData&&o\.userData\.lorry\)/.test(l3),'with the load shown, a click reaches the package');
ok(/if\(L\.shown===false\)L\.el\.style\.display='none'/.test(e3),'a label measured for overlap is hidden again (no stray label in the corner)');
ok(/put\(fr,model\.steerX/.test(l3),'the steering and drive axles have their load labels too');
// ── nothing crushed, nothing toppling, stacked only where the deck is full ──
const pb=(id,L,W,H,kg,ptype)=>Object.assign(box(id,L,W,H,kg,'stack'),{ptype});
ok(P._test.bear(pb('c',1.3,1.3,1.2,1450,'CRATE'))===1450&&Math.round(P._test.bear(pb('p',1,.8,1,900,'CASE')))===480,'a crate carries its own weight at most; a plywood case 600 kg per m² of lid');
const V24=P.vehicle(FLEET.find(t=>t.id==='r24'));
let ss=P.stacksFor([pb('A',1.2,1,1,1000,'CRATE'),pb('B',1.2,1,1,900,'CRATE'),pb('C',1.2,1,.5,800,'CRATE')],V24);
ok(ss.every(st=>st.boxes.every((j,k)=>st.boxes.slice(k+1).reduce((a,x)=>a+x.kg,0)<=P._test.bear(j)+1e-6)),'no package under more than it can carry');
ss=P.stacksFor([pb('T1',.6,.6,1.2,300,'CRATE'),pb('T2',.6,.6,1.2,200,'CRATE')],V24);
ok(ss.length===2,'a narrow crate is not stacked into a tower that can topple');
const few=P.optimize([pb('A',1.2,1,1,1000,'CRATE'),pb('B',1.2,1,1,900,'CRATE')],[FLEET.find(t=>t.id==='r24')],{ms:300});
ok(few.lorries.length===1&&few.lorries[0].stacks.every(st=>st.boxes.length===1),'with room on the deck nothing is stacked');
// ── every package on a lorry: a special trailer is brought in for what no chosen type carries ──
const odd=[pb('LONG',15,1,1,3000,'BUNDLE'),pb('TALL',5,2.4,3.1,12000,'SKID'),pb('HEAVY',7,2.6,3.4,32000,'SKID'),pb('C1',1.2,1,1,400,'CRATE')];
const Ro=P.optimize(odd,FLEET,{ms:600});
ok(Ro.left.length===0&&Ro.lorries.filter(l=>l.auto).length>=2&&Ro.lorries.every(l=>!l.auto||l.needs.length),'too long, too high, too heavy: each on a special trailer brought in for it, nothing left',Ro.left);
ok(P.optimize(odd,FLEET,{ms:300,special:false}).left.length===3,'… without the special trailers they would be left');
ok(P._test.costIdx(P.vehicle(FLEET.find(t=>t.id==='r17')))<P._test.costIdx(P.vehicle(FLEET.find(t=>t.id==='t40f'))),'a 5-ton lorry costs less than a 40ft trailer (when no rate is set)');
ss=P.stacksFor([pb('BIG',1.3,1.3,1.2,900,'CRATE'),pb('SMALL',.5,.4,.3,40,'CRATE')],V24);
ok(ss.length===2,'a small, light package does not ride on top (it would shift or blow off)');
console.log('test_v1c82.js:',n,'checks passed');
