// 1C87: Start a job — every known supplier to pick, equipment one line per type (for every supplier or one), what is
// quoted one line per type with how many (synthetic names only)
const fs=require('fs'),path=require('path'),vm=require('vm');const ROOT=path.join(__dirname,'..','..');
const src=fs.readFileSync(path.join(ROOT,'web/quotation_workbench.js'),'utf8');
let P=0,F=0;const check=(n,ok,i='')=>{ok?P++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,400)))};
const grab=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);let i=src.indexOf('{',a),d=0;for(;i<src.length;i++){if(src[i]==='{')d++;else if(src[i]==='}'&&--d===0)break}return src.slice(a,i+1)};
const line=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);return src.slice(a,src.indexOf('\n',a))};
const code=[grab('function equipNormalize('),line('function equipParse('),grab('function qsNorm('),line('const qsEqText='),line('function qsEqSync('),line('const qsPlanFor='),line('const qsLorryN='),line('function qsLorrySync('),
 src.slice(src.indexOf('function qsLorrySplit('),src.indexOf('function qsNorm(')),grab('function qsEqReadText('),
 "var QS={sups:[],eq:'',eqRows:[],lorry:'',lorryRows:[]};"].join('\n');
const ctx={};vm.createContext(ctx);vm.runInContext(code.replace(/^const /gm,'var '),ctx);
const run=s=>vm.runInContext(s,ctx);
run(`QS.sups=['Example Haulage','Sample Freight'];QS.eqRows=[{qty:'2',type:'40HC',sup:''},{qty:'1',type:'20GP DG',sup:'Sample Freight'},{qty:'1',type:'40HC',sup:'Sample Freight'}];qsEqSync()`);
check('equipment for every supplier is the text the rest reads',run('QS.eq')==='2 x 40HC',run('QS.eq'));
check('a supplier\'s plan: the common lines and its own, same type added up',JSON.stringify(run("qsPlanFor('Sample Freight')"))===JSON.stringify([{qty:'3',type:'40HC'},{qty:'1',type:'20GP DG'}]),JSON.stringify(run("qsPlanFor('Sample Freight')")));
check('another supplier gets only the common lines',JSON.stringify(run("qsPlanFor('Example Haulage')"))===JSON.stringify([{qty:'2',type:'40HC'}]));
check('summary: common + what one supplier has more',run('qsEqReadText()')==='Every supplier: 2 × 40HC — Sample Freight also: 1 × 20GP DG · 1 × 40HC',run('qsEqReadText()'));
run(`QS.eqRows=[{qty:'1',type:'20FR',sup:'Example Haulage'}];qsEqSync()`);
check('only one supplier has equipment: the text still holds it (container quotes)',run('QS.eq')==='1 x 20FR'&&run('qsEqReadText()')==='Example Haulage only: 1 × 20FR',run('qsEqReadText()'));
run(`QS.eqRows=[{qty:'0',type:'40HC',sup:''},{qty:'2',type:'',sup:''}];qsEqSync()`);check('empty or zero lines are left out',run('QS.eq')==='');
run(`QS.lorryRows=[{type:'20T 40ft',qty:'2'},{type:'10T 24ft',qty:'1'},{type:'',qty:'3'},{type:'Low, loader',qty:'25'}];qsLorrySync()`);
check('lorry lines → the text the quotes panel reads ("20T 40ft x2, 10T 24ft")',run('QS.lorry')==='20T 40ft x2, 10T 24ft, Low loader x20',run('QS.lorry'));
const sp=t=>JSON.stringify(run('qsLorrySplit('+JSON.stringify(t)+')'));
check('"20T x2, 10T" typed in one line → two lines with how many',sp('20T x2, 10T')===JSON.stringify([{type:'20T',qty:'2'},{type:'10T',qty:'1'}]),sp('20T x2, 10T'));
check('"3 x barge 300ft" → 3 barges',sp('3 x barge 300ft')===JSON.stringify([{type:'barge 300ft',qty:'3'}]),sp('3 x barge 300ft'));
check('a size is not a count ("10T 24ft")',sp('10T 24ft')===JSON.stringify([{type:'10T 24ft',qty:'1'}]),sp('10T 24ft'));
// the page
check('supplier step: every known supplier, typing narrows it, the list scrolls up and down only',/id="qsSupChips"[^>]*role="group"/.test(src)&&src.includes('BMJobLorryPick.allSuppliers')&&src.includes("QS.supFind=e.target.value")&&fs.readFileSync(path.join(ROOT,'web/quotation_templates.css'),'utf8').includes('.qs-suplist{max-height:188px;overflow-y:auto;overflow-x:hidden'));
check('equipment step: lines with how many, type and which supplier',src.includes('data-qs-eqf="qty"')&&src.includes('data-qs-eqf="type"')&&src.includes('data-qs-eqf="sup"')&&src.includes('<option value="">Every supplier</option>')&&src.includes('data-qs-eqadd'));
check('a job is created with each supplier\'s own equipment and QTY',src.includes('equipmentPlan:plans.get(n).map')&&src.includes('qty:qsQty(f,sp.equipmentPlan,d.meta.cbm)'));
check('what is quoted: lines with how many, + add another',src.includes('data-qs-lf="type"')&&src.includes('data-qs-lf="qty"')&&src.includes('data-qs-ladd'));
check('lorry picker lists every supplier with a quote kept',/function allSuppliers\(\)/.test(fs.readFileSync(path.join(ROOT,'web/job_lorry_pick.js'),'utf8')));
check('UI text in English',!/[\u3400-\u9fff]/.test(src));
console.log(`V1C87 START JOB TESTS: ${P} passed, ${F} failed`);process.exit(F?1:0);
