// 1C92: two lists saved from the pages, run as they are in the page files (synthetic data only):
// · Packing — "by category" CSV: each changed component and its item lines are written (the loop over the components
//   had lost its braces, so the export stopped with an error as soon as a category had components);
// · Lorry Quotes — the CSV never makes an Excel formula from a cell that starts with = + - @ (as the other lists).
const fs=require('fs'),assert=require('assert');
const R=__dirname+'/../../';const read=f=>fs.readFileSync(R+'web/'+f,'utf8');
let n=0;const ok=(c,m)=>{assert(c,m);n++};

// the block of packing_page.js that writes the "by category" CSV, cut out by matching its braces
function block(src,start){const i=src.indexOf(start);assert(i>=0,'found: '+start);let d=0;
  for(let j=i+start.length-1;j<src.length;j++){const c=src[j];if(c==='{')d++;else if(c==='}'){d--;if(d===0)return src.slice(i,j+1)}}
  throw new Error('no end of block')}
const pk=read('packing_page.js');
const dx=block(pk,"if(kind==='dx'&&I.diff){");
const run=new Function('kind','I','x','DXK','csv',dx+';return null');
const pkgs=ids=>ids.map(id=>({id}));
const D={ref:{label:'Ref list',n:4,cbm:9.5},cur:{n:5,cbm:11},dCbm:1.5,dN:1,headline:'One more package',
  rows:[{sec:'Valves',kind:'more',ref:{n:2,cbm:4},cur:{n:3,cbm:5.5},dCbm:1.5,dN:1,why:'one more crate',
    parts:[{label:'Gate valve',kind:'more',ref:{n:1,cbm:2,packages:pkgs(['P1'])},cur:{n:2,cbm:3.5,packages:pkgs(['P1','P7'])},dCbm:1.5,dN:1,why:'added',
      qty:{ref:2,cur:3,uom:'PCS',d:1},lines:[{item:'Gate valve DN50',ref:2,cur:3,uom:'PCS',d:1}]},
      {label:'Spare gasket',kind:'same',ref:null,cur:{n:1,cbm:0.1,packages:pkgs(['P7'])},dCbm:0,dN:0,why:'',qty:null,lines:[]}]},
    {sec:'Steel',kind:'same',ref:{n:2,cbm:5.5},cur:{n:2,cbm:5.5},dCbm:0,dN:0,why:''}]};
const DXK={more:['More'],same:['Same']};
const out=run('dx',{diff:D},{label:'Now list'},DXK,(name,rows)=>({name,rows}));
ok(out&&out.name==='Now list vs Ref list by category.csv','the "by category" list is made (no error)');
const flat=out.rows.map(r=>r.join('|'));
ok(flat.some(r=>r.startsWith('|Gate valve|More|1|2|2|3.5|1.5|1|added|P1 P7|P1|2|3|PCS|1')),'each changed component has its row, with its packages and quantities');
ok(flat.some(r=>r.startsWith('|   Gate valve DN50|item line|')),'… and its item lines under it');
ok(flat.some(r=>r.startsWith('|Spare gasket|Same|||1|0.1|')),'a component only in the new list is written with blanks for the other list');
ok(flat.some(r=>r.startsWith('Steel||Same|2|5.5|2|5.5|0|0|')),'a category without components is still written');
ok(out.rows[out.rows.length-1][0]==='Total'&&out.rows[out.rows.length-1][9]==='One more package','the total line closes the list');

// the Lorry Quotes CSV: the cell writer, as it is in the page
const lq=read('lorry_quotes.js');
const m=lq.match(/r\.map\((v=>\{let s=String\(v==null\?'':v\);[\s\S]*?:s\})\)\.join/);
ok(m,'the Lorry Quotes CSV cell writer is found');
const cell=eval('('+m[1]+')');
ok(cell('=HYPERLINK("http://example.test","x")').startsWith("\"'=HYPERLINK"),'a cell starting with = is written as text (and quoted for its commas)');
ok(cell('@SUM(A1)')==="'@SUM(A1)"&&cell('+cmd')==="'+cmd"&&cell('-x')==="'-x",'… also @, + and - in front of text');
ok(cell('-5')==='-5'&&cell('1,250.50')==='"1,250.50"'&&cell('+60 3-0000 0000')==="'+60 3-0000 0000",'numbers stay numbers; a phone number with spaces is text');
ok(cell(null)===''&&cell(0)==='0'&&cell('Example Haulage')==='Example Haulage','blanks, zero and plain names are written as they are');

console.log('test_v1c92_exports.js: '+n+' checks passed');
