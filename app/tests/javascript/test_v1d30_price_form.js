// 1D30: what a supplier may type as a price, and that the form and the page behind it hold together. Synthetic only.
const fs=require('fs'),path=require('path'),assert=require('assert');const W=f=>fs.readFileSync(path.join(__dirname,'..','..','web',f),'utf8');
const src=W('price_form.js'),num=new Function(/function num\(v\)\{.*\}\n/.exec(src)[0]+'return num')();let n=0;const eq=(a,b)=>{assert.deepStrictEqual(a,b);n++};
for(const [t,v] of [['1,200.50',1200.5],['RM 1200.5',1200.5],['usd 95',95],['12,5',12.5],['1 850',1850],['.5',.5],['7.',7],['1,234,567.89',1234567.89],['1,234',1234],['',''],['  ',''],[null,'']])eq(num(t),v);
for(const t of ['abc','1.200,50','1,2000','12-15','-5','1.2.3','500 per cbm','ten'])eq(Number.isNaN(num(t)),true);
const page=W('price_requests.js');
for(const f of [src,page]){eq(/[\u3400-\u9fff]/.test(f),false);new Function(f)}
eq(/localStorage/.test(page),false);eq(/try\{return JSON\.parse\(localStorage/.test(src),true);
// everything the supplier or a colleague typed is written as text, never as HTML
for(const k of ['D.origin','D.destination','D.message','D.note','D.cargo','l.name','F.notes','a.file.name'])eq(new RegExp('\\$\\{'+k.replace(/\./g,'\\.')+'\\}').test(src),false);
for(const k of ['x.supplier','a.notes','a.excludes','a.company','l.name','x.note','x.message'])eq(new RegExp('\\$\\{'+k.replace(/\./g,'\\.')+'\\}').test(page.replace(/function message[\s\S]*?\n/,'')),false);
console.log('test_v1d30_price_form: '+n+' passed');
