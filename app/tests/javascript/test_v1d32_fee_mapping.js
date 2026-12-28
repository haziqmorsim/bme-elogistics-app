/* 1D32 · "Map supplier quote": each line of a supplier's quotation finds the fee it is — and only that one. */
'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),W=path.join(__dirname,'..','..','web')+'/';
require(W+'fee_names.js');const T=require(W+'fee_types.js');require(W+'quote_aligner.js');const A=globalThis.BMQuoteAligner,C=require('./fee_mapping_cases.js');
let n=0;const ok=(c,m)=>{assert.ok(c,m);n++};
for(const s of C){const rows=s.rows.map((x,i)=>({name:x,id:'r'+i,secName:''})),lines=s.lines.map(([d])=>({description:d,rate:100,uom:'',family:A.family(d),raw:d}));
 A.assign(lines,rows,null,s.dir).forEach((m,i)=>{const got=m.row==null?null:s.rows[m.row];ok(got===s.lines[i][1],`${s.name}: ${s.lines[i][0]} -> ${got}, not ${s.lines[i][1]}`)})}
// two names: the same fee, a part or an extra of it, or another fee
for(const [a,b,w] of [["O/F 40'HC",'Ocean freight','same'],['THC','Terminal handling charges','same'],['Telex release','Surrender B/L','same'],['B/L fee','B/L amendment','extra'],
 ['Demurrage','Detention',''],['DTHC','Origin THC',''],['K2 declaration','Customs clearance','related'],['Haulage fuel surcharge','Haulage','extra'],['Container seal','B/L fee','']])
 ok(T.sameFee(a,b)===w,`${a} / ${b}: ${JSON.stringify(T.sameFee(a,b))}, not ${JSON.stringify(w)}`);
ok(T.sameFee('Blue thing','Ocean freight')===null,'a name that says no fee is not judged');
// Master List › Fee name mapping is asked first
T.setNames([['Blue thing','OCEAN_FREIGHT']]);ok(T.sameFee('Blue thing','Ocean freight')==='same','a name mapped in Master List');T.setNames([]);
// the pages load it before what asks it
const h=fs.readFileSync(W+'quotation_workbench.html','utf8');ok(h.indexOf('fee_types.js')>0&&h.indexOf('fee_types.js')<h.indexOf('quote_aligner.js'),'loaded before the aligner');
// the worksheet
const wb=fs.readFileSync(W+'quotation_workbench.js','utf8');
ok(/function pendingCell\(b\)\{if\(b&&b\.notApplicable\)return '<span class="pending na"/.test(wb),'a fee that does not apply reads N/A, not a price still missing');
ok(/— Choose the column —/.test(wb),'with every supplier column in use the user chooses; no column is written over by itself');
console.log(n+' passed');
