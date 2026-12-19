// 1C89: the packing list on lorries — the least number of lorries (now also by the deck length the wide packages need),
// the order to load each lorry, the AI's changes made the most of (the ones that hold are kept, a lorry it meant to empty
// is emptied by the planner), the deeper search with the AI check (and without the AI), the deck upright on a phone, and
// the lorry cards no longer styled as chips. Synthetic packages only.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const W=__dirname+'/../../web/';
global.window=global;
const P=require(W+'packing_lorry.js');
const box=(id,L,Wd,H,kg,o)=>Object.assign({id,label:id,i:0,k:+id.replace(/\D/g,'')||0,L,W:Wd,H,kg,ptype:'CRATE',sec:'EXAMPLE PARTS',desc:'EXAMPLE PARTS'},o||{});
const fleet=P.FLEET.map(t=>Object.assign({},t,{on:t.id==='t40f'}));
// ── the least possible: wide packages one behind the other ─────────────────────────────────────────────────────────
// six bare ducts 3.4 m long and 1.3 m wide, loaded alone: no two side by side on a 2.44 m deck, and too long to turn
// across it — 6 × 3.4 m along the deck is more than one 12.19 m trailer (floor and weight alone would say one)
const ducts=[1,2,3,4,5,6].map(i=>box('D-'+i,3.4,1.3,1.5,600,{ptype:'PACKAGE',sec:'DUCTING',desc:'DUCT SECTION'}));
const R=P.optimize(ducts,fleet,{work:200000});
ok(R.bound.byKg===1&&R.bound.byFloor===1,'by weight and by floor one trailer would do');
ok(R.bound.byLength===2&&P.leastOf(R.bound)===2,'by the deck length the wide packages need: two ('+JSON.stringify(R.bound)+')');
ok(R.lorries.length===2,'the plan is the least possible: two trailers');
// a wide package that can ride on another (a crate on a crate) is not counted: it need not stand on the deck
const crates=[box('C-1',2.0,1.6,1.0,900),box('C-2',2.0,1.6,1.0,800),box('C-3',2.0,1.6,1.0,700)];
const Rc=P.optimize(crates,fleet,{work:100000});
ok(Rc.bound.byLength===0||Rc.bound.byLength<=Rc.lorries.length,'crates that may stack are not counted as standing on the deck');
ok(P.leastOf(Rc.bound)<=Rc.lorries.length,'the least is never more than a plan the planner found');
// the bound is a true lower bound on lists of every kind (the planner never finds fewer)
let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
for(let t=0;t<12;t++){const list=[];for(let i=0;i<14;i++){const k=rnd();
  list.push(k<.3?box('A-'+i,3+rnd()*2,1.3+rnd()*.8,1.4,300+rnd()*600,{ptype:'PACKAGE',sec:'DUCTING',desc:'DUCT SECTION'}):k<.6?box('B-'+i,1+rnd()*.5,1+rnd()*.4,1+rnd()*.3,400+rnd()*900):box('T-'+i,6+rnd()*3,.8+rnd()*.2,.9,1500+rnd()*900,{ptype:'BUNDLE',sec:'BOILER TUBES',desc:'BOILER TUBES'}))}
  const X=P.optimize(list,P.FLEET,{work:150000});ok(P.leastOf(X.bound)<=X.lorries.length,'list '+t+': the least ('+P.leastOf(X.bound)+') is not above the plan ('+X.lorries.length+')')}
// ── the order to load a lorry ───────────────────────────────────────────────────────────────────────────────────────
const lo=P.loadOrder({stacks:[{x:.02,y:1.2,boxes:[{label:'A'}]},{x:0,y:0,boxes:[{label:'B'},{label:'C'}]},{x:1.5,y:0,boxes:[{label:'D'}]},{x:1.4,y:1.1,boxes:[{label:'E'}]}]});
ok(lo.map(x=>x.b.label).join('')==='BCADE','front to back, a row across the deck at a time, each stack from the bottom up');
ok(lo[1].on&&lo[1].on.label==='B'&&lo[1].level===1&&!lo[0].on&&lo.every((x,i)=>x.step===i+1),'each step says what it stands on');
ok(P.loadOrder(R.lorries[0]).length===R.lorries[0].boxes.length,'every package of a lorry has its step');
// ── the AI's changes made the most of ───────────────────────────────────────────────────────────────────────────────
const mixed=[];for(let i=0;i<10;i++)mixed.push(box('M-'+i,1.2,1.0,1.0,700+i*40));
const Rm=P.optimize(mixed,fleet,{work:100000});
const g=Rm.lorries.map(l=>({type:l.V.id,keys:l.boxes.map(P.boxKey)}));
// one lorry too many: the first split in two
const g2=g.map(x=>({type:x.type,keys:x.keys.slice()}));const half=g2[0].keys.splice(0,3);g2.push({type:'t40f',keys:half});
ok(P.fixed(mixed,fleet,g2).ok&&g2.length===Rm.lorries.length+1,'a plan with a lorry too many holds');
const S=P.salvage(mixed,fleet,g2,{moves:[{keys:[half[0]],to:0},{keys:[P.boxKey(mixed[0])],to:7}],retype:[{at:0,type:'r10'}],empty:[g2.length-1]});
ok(S.kept.length===1&&S.dropped.length===2,'a change that holds is kept, one to no lorry and a type too small are left out ('+JSON.stringify(S.dropped.map(d=>d.why))+')');
ok(S.emptied.length===1&&S.groups.length===Rm.lorries.length,'the lorry the AI meant to empty is emptied by the planner');
ok(P.fixed(mixed,fleet,S.groups).ok,'the plan after the salvage holds — every lorry checked as always');
ok(new Set(S.groups.flatMap(x=>x.keys)).size===mixed.length&&S.groups.flatMap(x=>x.keys).length===mixed.length,'every package on exactly one lorry');
ok(P.salvage(mixed,fleet,g2.map((x,i)=>i?x:{type:'r10',keys:x.keys}),{})===null,'a plan that does not hold to begin with is not salvaged');
// ── the page ────────────────────────────────────────────────────────────────────────────────────────────────────────
const lp=fs.readFileSync(W+'packing_loadplan.js','utf8'),css=fs.readFileSync(W+'packing_loadplan.css','utf8'),ai=fs.readFileSync(__dirname+'/../../backend/packing_load_ai.py','utf8');
ok(/Math\.max\(b\.byKg,b\.byFloor,b\.byLength\|\|0\)/.test(lp)&&/by the deck length the wide packages need/.test(lp),'the page counts the length too and says why no plan can do with fewer');
ok(/Load in this order — from the front of the deck to the back, each stack from the bottom up/.test(lp)&&/function runs\(l\)/.test(lp),'the lorry lists its packages in the order to load');
ok(/<th class="st">Step<\/th>/.test(lp)&&/Stands on/.test(lp),'the printed load sheet has the step and what each package stands on');
ok(/P\.salvage\(m\.B\.bx,m\.F,base,ch\)/.test(lp)&&/Not all of the AI's changes hold together/.test(lp)&&/emptied by the planner onto the others/.test(lp),'the AI\'s changes that hold are kept and offered');
ok(/\{ms:7500,deep:true\}/.test(lp)&&/the planner searched three times as long on its own instead/.test(lp),'the deeper search runs with the AI check, and without the AI too');
ok(/the planner keeps the moves that hold/.test(ai),'the AI is told the planner completes a lorry it means to empty');
ok(/deckSvg\(l,col,maxL,up\)/.test(lp)&&/matrix\(0,1,-1,0,/.test(lp)&&/@media \(max-width:700px\)\{\.pk-app \.lp-list \.lp-c\{grid-template-columns:minmax\(0,1fr\) auto/.test(css),'a phone gets the deck upright beside the figures, nothing scrolls sideways');
ok(/\.pk-app \.lp-chips2 \.lp-c\{display:inline-flex/.test(css)&&!/\n\.pk-app \.lp-c\{display:inline-flex/.test(css),'the chip style is only for the chips — the lorry cards keep their layout');
for(const f of ['packing_lorry.js','packing_loadplan.js'])ok(!/[㐀-鿿]/.test(fs.readFileSync(W+f,'utf8')),f+': English only');
console.log('test_v1c89_load.js: '+n+' checks passed');
