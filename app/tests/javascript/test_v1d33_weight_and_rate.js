/* 1D33 · a price for each weight: the one the cargo falls in; a price in USD whose rate nobody typed stays open in the job */
'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),W=path.join(__dirname,'..','..','web')+'/',C=require(W+'quote_record_calc.js');
let n=0;const ok=(c,m)=>{assert.ok(c,m);n++};
const air=(N,o={})=>({mode:'Air',...o,lines:[...N.map(([t,r],i)=>({type:'Air Freight — '+t,rate:r,uom:'KG',min:350,alt:i>0})),{type:'AWB Fee',rate:60,uom:'BL'}]});
const R=air([['-45kg',18.5],['+45kg',16.2],['+100kg',14.8],['+300kg',13.9],['+500kg',13.2]]);
for(const [kg,t] of [[10,410],[44.9,890.65],[45,789],[99,1663.8],[100,1540],[412.5,5793.75],[500,6660],[2000,26460]])ok(Math.abs(C.estimate(R,{kg}).total-t)<.006,`${kg} kg: ${C.estimate(R,{kg}).total}, not ${t}`);
ok(C.forCargo(R,{})===R&&C.forCargo(R,{kg:20})===R,'nothing to change: the same quotation');
const S=air([['1-45 kg',18.5],['46 - 100 kg',16.2],['above 100 kg',14.8]]),on=kg=>C.forCargo(S,{kg}).lines.find(l=>!l.alt).type.split('— ')[1];
ok(on(45)==='1-45 kg'&&on(60)==='46 - 100 kg'&&on(100)==='46 - 100 kg'&&on(100.5)==='above 100 kg','weights written as from – to');
const two=air([['-45kg',18.5],['+45kg',16.2]]);two.lines[1].alt=false;ok(C.forCargo(two,{kg:80})===two,'two counted by the person: left as they are');
const lorry={lines:[{type:'Transport — 3 ton',rate:650,uom:'TRIP'},{type:'Transport — 10 ton',rate:1200,uom:'TRIP',alt:true}]};ok(C.forCargo(lorry,{kg:9000})===lorry,'a lorry of 10 ton is no weight step');
// the exchange rate
const U={lines:[{type:'LCL Ocean Freight',rate:45,min:45,uom:'CBM',currency:'USD'},{type:'D/O',rate:220,uom:'BL'}]};
ok(C.noFx(U).join()==='USD'&&C.withFx(U,{})===U,'without a rate nothing is changed');
ok(Math.abs(C.estimate(C.withFx(U,{USD:4.45}),{cbm:3.4}).total-900.85)<.006,'45 x 3.4 x 4.45 + 220');
const V={...U,serves:new Map([[U.lines[0],['LCL']]])},v=C.withFx(V,{USD:4});ok(v.serves.get(v.lines[0])[0]==='LCL','which load a fee is for goes along');
const lp=fs.readFileSync(W+'job_lorry_pick.js','utf8'),wb=fs.readFileSync(W+'quotation_workbench.js','utf8');
ok(/data-lqp-fx=/.test(lp)&&/function fxBar\(W\)/.test(lp),'the rate is typed once, above the list');
ok(/cells\.delete\(r\.id\+'\|'\+id\);wait\(r,id\)/.test(lp)&&/gap\.set\(r\.id,\[\.\.\.new Set/.test(lp),'without it the kind stays open: not left out, not N/A');
ok(/row\.counted\|\|!l\.cond&&!l\.alt&&cur!=='MYR'/.test(wb),'Map supplier quote: a USD price for the CBM of the job, not for 1');
console.log(n+' passed');
