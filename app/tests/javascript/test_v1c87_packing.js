// 1C87: the lorry plan searched longer (opt.deep, the background search of the load plan page) — never dearer than the
// quick plan, every lorry checked again; the page uses it only through BMPackLorry.fixed (synthetic packages only)
const fs=require('fs'),path=require('path');const ROOT=path.join(__dirname,'..','..');global.window=global;
require(path.join(ROOT,'web/packing_lorry.js'));const P=window.BMPackLorry;
let PS=0,F=0;const check=(n,ok,i='')=>{ok?PS++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,400)))};
let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const KINDS=[['CRATE','EXAMPLE SPARES',[1.2,2.4],[0.8,1.4],[0.6,1.4],[300,1800]],['CASE','EXAMPLE INSTRUMENT PANEL',[0.8,1.6],[0.6,1.0],[0.8,1.6],[80,400]],
 ['BUNDLE','BOILER TUBES',[6,11.5],[0.6,1.1],[0.5,0.9],[1200,3500]],['SKID','EXAMPLE FEED PUMP',[1.5,2.6],[0.9,1.4],[1.0,1.6],[600,2200]],['','DUCT SECTION',[2.5,4.5],[1.2,1.8],[1.2,1.9],[400,900]]];
const boxes=[];for(let i=0;i<90;i++){const k=KINDS[Math.floor(rnd()*KINDS.length)],r=(a)=>+(a[0]+rnd()*(a[1]-a[0])).toFixed(2);const L=r(k[2]),W=r(k[3]);
 boxes.push({i,k:0,n:1,id:'Z-'+(i+1),label:'Z-'+(i+1),L:Math.max(L,W),W:Math.min(L,W),H:r(k[4]),kg:Math.round(r(k[5])),ptype:k[0],desc:k[1],sec:k[1]})}
const Q=P.optimize(boxes,null,{ms:2500}),D=P.optimize(boxes,null,{ms:8000,deep:true});
console.log('quick',Q.lorries.length,Math.round(P.scoreOf(Q)),'deep',D.lorries.length,Math.round(P.scoreOf(D)));
check('the longer search is never dearer than the quick plan',P.scoreOf(D)<=P.scoreOf(Q)+1e-6,[P.scoreOf(D),P.scoreOf(Q)]);
check('the longer search loads every package the quick plan loads',D.left.length<=Q.left.length,[D.left.length,Q.left.length]);
check('every lorry of it holds (deck, axles)',D.lorries.every(l=>l.ok&&l.axles.every(a=>a.kg<=a.limit+1)));
const X=P.fixed(boxes,null,JSON.parse(JSON.stringify(D.lorries.map(l=>P.groupOf(l)))));   // 1D82: as the page keeps them
check('its lorries, checked again from what is kept of them (as the page does), give the same plan',X.ok&&X.lorries.length===D.lorries.length&&Math.abs(P.scoreOf(X)-P.scoreOf(D))<1e-6,X.why||[X.lorries&&X.lorries.length,D.lorries.length]);
const D2=P.optimize(boxes,null,{ms:8000,deep:true});
check('same list, same plan (the search is counted, not timed)',JSON.stringify(D2.lorries.map(l=>[l.type,l.boxes.map(P.boxKey).sort()]))===JSON.stringify(D.lorries.map(l=>[l.type,l.boxes.map(P.boxKey).sort()])));
const Q2=P.optimize(boxes,null,{ms:2500});check('the quick plan is unchanged by the deep option',P.scoreOf(Q2)===P.scoreOf(Q));
const page=fs.readFileSync(path.join(ROOT,'web/packing_loadplan.js'),'utf8');
check('the page runs it in a worker and uses it only when it costs less, checked with fixed()',/new Worker\(/.test(page)&&page.includes('deep:true')&&page.includes('P.fixed(bx,F,d.groups,leftOf(R))')&&page.includes('P.scoreOf(X)<P.scoreOf(R)-1e-6'));
check('the page says so',page.includes('Improved by a longer search')&&page.includes('Still looking for a better plan'));
console.log(`V1C87 PACKING TESTS: ${PS} passed, ${F} failed`);process.exit(F?1:0);
