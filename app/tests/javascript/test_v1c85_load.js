// 1C85: a packing list on lorries — what may be stacked on what (like on like for long steel and plate), the plan made
// cheaper (a few lorries emptied and loaded again), the same plan every time. Synthetic packages only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
global.window=global;
const P=require(W+'packing_lorry.js');
const rule=b=>P.classify(Object.assign({kg:500},b));
// ── what a package is ────────────────────────────────────────────────────────────────────────────────────
ok(rule({sec:'2" DIA TUBE',desc:'2" DIA TUBE NO. EX-1',ptype:'PACKAGE',kg:2300}).rule==='like'&&rule({sec:'2" DIA TUBE',desc:'2" DIA TUBE',ptype:'PACKAGE'}).like==='tube','a bundle of boiler tubes: like on like (tube)');
ok(rule({sec:'BOILER STRUCTURE',desc:'C-01 = 350X175I = 4187',ptype:'PACKAGE',kg:3400}).like==='section'&&rule({sec:'STEEL',desc:'H BEAM 200 X 200',ptype:'BUNDLE'}).like==='section','steel sections (I, H, C) and the boiler structure: like on like (section)');
ok(rule({sec:'PIPES',desc:'PIPE SCH40 2" X 6M',ptype:'PACKAGE',kg:4100}).like==='pipe'&&rule({sec:'BOILER CASING',desc:'UPPER FRONT PLATE',ptype:'PACKAGE',kg:3600}).like==='plate','pipes, plates and casing plates: like on like');
ok(rule({sec:'DOWNCOMER & SUPPLY PIPES',desc:'SHORT PIPE',ptype:'CRATE'}).rule==='stack','pipes in a crate are a crate (it carries and rides)');
ok(rule({sec:'STEAM DRUM',desc:'STEAM DRUM C/W',ptype:'PACKAGE',kg:11000}).rule==='alone'&&rule({sec:'GAS DUCT',desc:'GAS DUCT ELBOW',ptype:'PACKAGE'}).rule==='alone'
  &&rule({sec:'FANS',desc:'ID FAN C/W MOTOR',ptype:'PACKAGE'}).rule==='alone'&&rule({sec:'CONTROL PANEL',desc:'BOILER CONTROL PANEL',ptype:'CASE'}).rule==='alone','a drum, a duct, a fan, a control panel: alone');
ok(rule({sec:'REFRACTORY',desc:'INSULATION TILE (144PCS/CRATE)',ptype:'CRATE',kg:1100}).rule==='stack'&&rule({sec:'REFRACTORY',desc:'CASTABLE',items:'CASTABLE 25KG; ROPE LAGGING 6MM',ptype:'CRATE',kg:1400}).rule==='stack','insulating tiles are rigid; a little rope among the items does not make a crate soft');
ok(rule({sec:'INSULATION & CLADDING',desc:'ROCKWOOL SLAB',ptype:'CRATE'}).rule==='top'&&rule({sec:'INSULATION',desc:'CERAMIC FIBRE BLANKET',ptype:'BAG'}).rule==='top','rockwool and fibre blankets: on top only');
ok(rule({sec:'PAINT',desc:'PAINT GREY',ptype:'CASE',haz:true}).rule==='alone'&&rule({sec:'INSTRUMENTS',desc:'PRESSURE GAUGE',ptype:'CASE'}).rule==='alone','dangerous goods and instruments: alone');
ok(P.RULES.join()==='stack,top,like,alone','four rules');
// ── like on like ─────────────────────────────────────────────────────────────────────────────────────────
const V=P.vehicle(P.FLEET.find(t=>t.id==='t40f'));
const box=(id,o)=>Object.assign({id,label:id,i:0,k:0,L:8,W:1.1,H:.5,kg:1800},o);
const like=(id,k,o)=>Object.assign(box(id,o),{rule:'like',like:k});
let st=P.stacksFor([like('T1','tube'),like('T2','tube'),like('T3','tube')],V);
ok(st.length===2&&Math.max(...st.map(s=>s.boxes.length))===2,'tube bundles: two high at most');
st=P.stacksFor([like('P1','plate',{L:4,W:2,H:.4,kg:3000}),like('P2','plate',{L:4,W:2,H:.4,kg:3000}),like('P3','plate',{L:4,W:2,H:.4,kg:3000})],V);
ok(st.length===1&&st[0].boxes.length===3,'plates: three high');
st=P.stacksFor([like('T1','tube',{kg:2000}),like('S1','pipe',{kg:1500})],V);
ok(st.length===2,'a pipe bundle never on a tube bundle');
st=P.stacksFor([like('T1','tube',{L:4,W:2,H:.6,kg:3000}),box('C1',{L:1.2,W:1.2,H:1,kg:500,rule:'stack',ptype:'CRATE'})],V);
ok(st.length===2,'a crate never on a tube bundle');
st=P.stacksFor([box('C1',{L:8.1,W:1.2,H:.6,kg:3000,rule:'stack',ptype:'CRATE'}),like('T1','tube',{L:8,W:1.1,H:.5,kg:1000})],V);
ok(st.length===2,'and a tube bundle never on a crate');
// ── the plan: cheaper, and the same every time ──────────────────────────────────────────────────────────
let seed=7;const r=()=>(seed=(seed*16807)%2147483647)/2147483647;
const list=[];for(let i=0;i<60;i++){const t=r();
  list.push(t<.35?{id:'C'+i,label:'C'+i,i,k:0,L:1.2+r()*.4,W:1.1+r()*.3,H:1+r()*.4,kg:600+r()*1200,ptype:'CRATE',sec:'REFRACTORY',desc:'FIREBRICKS'}
    :t<.6?{id:'T'+i,label:'T'+i,i,k:0,L:6+r()*5,W:.8+r()*.6,H:.5+r()*.5,kg:900+r()*2000,ptype:'PACKAGE',sec:'3" DIA TUBE',desc:'3" DIA TUBE NO. EX'}
    :t<.8?{id:'S'+i,label:'S'+i,i,k:0,L:4+r()*4,W:.7+r()*.6,H:.6+r()*.6,kg:1500+r()*2500,ptype:'PACKAGE',sec:'BOILER STRUCTURE',desc:'B-1 = 250X125I'}
    :{id:'D'+i,label:'D'+i,i,k:0,L:2+r()*3,W:1.4+r()*.8,H:1.2+r()*.8,kg:300+r()*900,ptype:'PACKAGE',sec:'GAS DUCT',desc:'GAS DUCT ELBOW'})}
const F=P.FLEET.map(t=>Object.assign({},t));
const A=P.optimize(list,F,{work:900000}),B=P.optimize(list,F,{work:900000}),N=P.optimize(list,F,{work:900000,repack:false});
ok(A.lorries.length&&!A.left.length,'every package on a lorry: '+A.lorries.length);
ok(P.scoreOf(A)===P.scoreOf(B)&&JSON.stringify(A.lorries.map(l=>[l.V.id,l.boxes.map(b=>b.id)]))===JSON.stringify(B.lorries.map(l=>[l.V.id,l.boxes.map(b=>b.id)])),'the same list gives the same plan every time (the work is counted, not timed)');
ok(P.scoreOf(A)<=P.scoreOf(N),'loading a few lorries again never costs more: '+P.scoreOf(A)+' ≤ '+P.scoreOf(N));
let badStack=0;for(const l of A.lorries)for(const s of l.stacks)for(let k=1;k<s.boxes.length;k++){const lo=s.boxes[k-1],up=s.boxes[k];
  const fine=up.rule==='like'?lo.rule==='like'&&lo.like===up.like:lo.rule==='stack'&&up.rule!=='alone';if(!fine||up.kg>lo.kg+1e-6)badStack++}
ok(badStack===0,'every stack of the plan keeps the rules (like on like, crates on crates, nothing on what is alone)');
ok(A.lorries.every(l=>l.axles.every(a=>a.kg<=a.limit+1)&&l.gross.every(g=>g.kg<=g.limit+1)),'every axle and the gross weight within the plate');
const X=P.fixed(list,F,A.lorries.map(l=>({type:l.V.id,keys:l.boxes.map(P.boxKey)})));
ok(X.ok&&Math.abs(P.scoreOf(X)-P.scoreOf(A))<1e-6,'the plan given lorry by lorry is checked to the same (as a chosen AI plan is)');
const wide=list.slice(0,12).concat([{id:'W1',label:'W1',i:99,k:0,L:4.7,W:4.6,H:3.9,kg:7000,ptype:'PACKAGE',sec:'FANS',desc:'ID FAN'}]);
const Wp=P.optimize(wide,F,{work:300000}),Wx=P.fixed(wide,F,Wp.lorries.map(l=>({type:l.V.id,keys:l.boxes.map(P.boxKey)})));
ok(Wp.left.length===1&&Wx.ok,'a package no lorry type takes is not "missing" when a plan is checked (the AI\'s plan of such a list holds)');
// ── the page and the AI check ───────────────────────────────────────────────────────────────────────────
const lp=fs.readFileSync(W+'packing_loadplan.js','utf8'),ai=fs.readFileSync(__dirname+'/../../backend/packing_load_ai.py','utf8');
ok(/like:'Like on like'/.test(lp)&&/\['stack','top','like','alone'\]\.map/.test(lp),'the page shows and sets "Like on like"');
ok(/P\.optimize\(m2\.B\.bx,m2\.F,\{ms:7500(,deep:true)?\}\)/.test(lp)&&/A\.deep/.test(lp),'with the AI check, the planner searches three times as long and offers the cheaper plan, checked');
ok(/RULES = \('stack', 'top', 'like', 'alone'\)/.test(ai)&&/like = long steel or plate stacked ONLY on its own kind/.test(ai)&&/makes the plan cheaper/.test(ai),'the AI is told like on like and to cut the cost');
for(const f of ['packing_lorry.js','packing_loadplan.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
console.log('test_v1c85_load.js: '+n+' checks passed');
