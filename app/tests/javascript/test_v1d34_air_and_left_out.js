/* 1D34 · air freight on the size of the cargo; a USD price left out of a job; one mark per price; the last exchange rate */
'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),W=path.join(__dirname,'..','..','web')+'/',C=require(W+'quote_record_calc.js');
let n=0;const ok=(c,m)=>{assert.ok(c,m);n++},rd=f=>fs.readFileSync(W+f,'utf8');
const A={mode:'Air',lines:[{type:'Air Freight',rate:10,uom:'KG'}]};
for(const [cbm,kg,v] of [[3.4,200,566.7],[3.4,900,null],[6,1000,null],[6.001,1000,1000.2],[0,200,null],[3.4,0,null],[null,null,null]])ok(C.airKg(A,cbm,kg)===v,`${cbm} CBM ${kg} kg: ${C.airKg(A,cbm,kg)}`);
ok(C.airKg({...A,mode:'LCL'},3.4,200)===null,'not by air: never');ok(C.airKg({mode:'Air',lines:[{type:'AWB',rate:60,uom:'BL'}]},3.4,200)===null,'no price per kg: nothing to say');
ok(C.airKg({mode:'Air',lines:[{type:'Storage',rate:1,uom:'KG',cond:'if'}]},3.4,200)===null&&C.airKg(null,1,1)===null,'only what is always charged');
ok(C.estimate(A,{cbm:3.4,kg:200}).total===2000,'the calculation itself is not changed: the user decides');
const wb=rd('quotation_workbench.js'),lp=rd('job_lorry_pick.js'),h=rd('quotation_workbench.html');
ok(/if\(QA\.airFor!==whole\.id\)\{QA\.airVol=false/.test(wb)&&/S\.airVol=false;/.test(lp),'another quotation, another job: the weight again');
ok(/id="qxLeftOut"/.test(h)&&/const can=!cantEdit\(\)/.test(wb),'the price left out: a button only when the job can be changed');
ok(/const badge=document\.createElement\('span'\);badge\.dataset\.verificationBadge/.test(wb)&&/of \$\{n\} approved/.test(wb),'one mark for all the invoices of a price');
ok(/data-lqp-fxuse=/.test(lp)&&/at<=today\(\)/.test(lp),'the last rate is offered, not put in');
console.log(n+' passed');
