/* 1D29 — a price typed or pasted as it is printed becomes a plain number; words and other currencies stay. Run: node tests/javascript/test_v1d29_typed_number.js */
const {clean,wrong}=require('../../web/bm_typed_number.js');let ok=0,bad=0;const t=(n,g,w)=>{if(g===w)ok++;else{bad++;console.log('FAIL',n,g,'want',w)}};
for(const [a,b] of [['RM 1,250.50','1250.50'],['MYR 90 nett','90'],['1 250.50','1250.50'],['1.250,50','1250.50'],['45,50','45.50'],['RM850/-','850'],['12.345.678','12345678'],['1,250','1250'],['RM1, 219.79','1219.79'],['.5','0.5'],['-1,200.00','-1200.00'],
  ['850',null],['1.250',null],['USD 120',null],['at cost',null],['2x3',null],['1,25,0',null],['',null],[null,null]])t(JSON.stringify(a),clean(a),b);
for(const [a,b] of [['abc',true],['USD 120',true],['12..5',true],['850',false],['RM 1,250.50',false],['',false],['-5',false]])t('wrong '+a,wrong(a),b);
console.log(`test_v1d29_typed_number: ${ok} passed, ${bad} failed`);process.exit(bad?1:0);
