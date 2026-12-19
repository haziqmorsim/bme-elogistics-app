// V1C·15: no gray in dark mode, an intro that shows what the workspace does (no numbers), filters on the category
// comparison, a search on the saved shipments, quantities that are easy to read on the packing list, the flat map back.
const fs=require('fs'),path=require('path'),assert=require('assert');
const R=path.join(__dirname,'..','..')+'/';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── the intro's closing card: four features, no counts, no amounts
{const s=read('bm_intro.js');
 ok(/const FEATS=\[/.test(s)&&(s.match(/\{t:'/g)||[]).length>=4,'the closing card lists four features');
 ok(/class="bmi-feats"/.test(s)&&!/class="bmi-stats"/.test(s)&&!/class="bmi-meta"/.test(s),'no stat tiles and no number line on the closing card');
 ok(!/computeStats|renderStats/.test(s),'nothing counts invoices or amounts for the intro any more');
 ok(/function fillStats\(s\)\{s\.statsDone=true\}/.test(s),'the old hook is kept but shows nothing');
 const F=s.slice(s.indexOf('const FEATS='),s.indexOf('function fillStats'));ok(!/\d{2,}/.test(F.replace(/ic:'[^']*'/g,'')),'the feature texts carry no numbers');
 ok(/\.bmi-feats\{/.test(read('bm_intro.css')),'the feature cards are styled')}

// ── dark mode has no neutral gray: every mid-lightness colour carries some hue
{const hls=(r,g,b)=>{r/=255;g/=255;b/=255;const mx=Math.max(r,g,b),mn=Math.min(r,g,b),l=(mx+mn)/2;let s=0;if(mx!==mn){const d=mx-mn;s=l>.5?d/(2-mx-mn):d/(mx+mn)}return {l,s}};
 const bad=[];let seen=0;
 for(const f of fs.readdirSync(R+'web').filter(f=>f.endsWith('.css'))){const t=read(f).replace(/\/\*[\s\S]*?\*\//g,'');
  const test=(r,g,b,raw)=>{const {l,s}=hls(r,g,b);seen++;if(s<.14&&l>.075&&l<.63)bad.push(f+': '+raw)};
  for(const m of t.matchAll(/#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g)){let h=m[1];if(h.length===3)h=[...h].map(c=>c+c).join('');test(parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16),m[0])}
  for(const m of t.matchAll(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/g))test(+m[1],+m[2],+m[3],m[0])}
 ok(seen>1000,'the stylesheets were read ('+seen+' colours)');
 ok(bad.length===0,'no neutral gray left in any stylesheet: '+bad.slice(0,8).join(', '))}

// ── packing page: the pieces, run on a made-up package (synthetic, not a real list)
const P=read('packing_page.js');
const grab=(re,name)=>{const m=P.match(re);assert(m,name+' is in packing_page.js');return m[0]};
const fnSrc=name=>{const i=P.indexOf('function '+name+'(');assert(i>=0,name);let d=0,j=P.indexOf('{',i);for(;j<P.length;j++){if(P[j]==='{')d++;else if(P[j]==='}'){d--;if(!d)break}}return P.slice(i,j+1)};
const src=[grab(/const esc=.*\n/,'esc'),grab(/const num=.*\n/,'num'),grab(/const fmt=.*\n/,'fmt'),grab(/const n0=.*\n/,'n0'),grab(/const qn=.*\n/,'qn'),grab(/const uomTxt=.*\n/,'uomTxt'),
 "const vreg=new Map();",grab(/const vcol=.*\n/,'vcol'),"let pkgSort={k:'cbm',d:-1},showPkAll=false;",
 fnSrc('tm'),fnSrc('qtyParts'),fnSrc('contentsTxt'),fnSrc('itemsTable'),fnSrc('itemsViewHtml'),
 'return {qtyParts,contentsTxt,itemsTable,itemsViewHtml,set:(k,v)=>{if(k==="sort")pkgSort=v;else showPkAll=v}}'].join('\n');
const K=new Function(src)();
const crate={id:'X-1 TO X-4',desc:'TEST TILES 100 X 100',n:4,per:{qty:50,uom:'PCS',pack:'crate'},items:[{desc:'Test tile 100x100',qty:200,uom:'PCS'}]};
const box={id:'X-9',desc:'LOOSE PARTS',n:1,pickup:'ACME',items:[{desc:'Test bolt M12',qty:300,uom:'SET'},{desc:'Test washer',qty:40,uom:'PCS'},{desc:'Test plate',qty:2,uom:'PCS'},{desc:'Test note'}]};
{const c=K.contentsTxt(crate);ok(/<b>200<\/b><u>pcs<\/u>/.test(c),'one item line: the quantity in large type with its unit');
 ok(/50 pcs per crate/.test(c),'… and how many go into one crate underneath');
 const Q=K.qtyParts(box);ok(Q.lines===4&&Q.units[0][0]==='set'&&Q.units[0][1]===300&&Q.units[1][1]===42,'several lines: added up per unit, the biggest first');
 const b=K.contentsTxt(box);ok(/<b>300<\/b><u>set<\/u>/.test(b)&&/4 item lines · \+1 other unit/.test(b),'several lines: the main total, how many lines and that other units exist');
 ok(/no quantity on the sheet/.test(K.contentsTxt({items:[{desc:'a'}]}))&&/—/.test(K.contentsTxt({items:[]})),'without quantities it says so');
 const T=K.itemsTable(box,'washer');ok((T.match(/<tr/g)||[]).length===5&&/<th class="r">Qty<\/th><th>Unit<\/th>/.test(T),'the contents are a table: #, item, qty, unit');
 ok(/<tr class="hit">[\s\S]*?Test washer[\s\S]*?<b>40<\/b>/.test(T),'a searched item is marked in the table, with its quantity');
 ok(/<b>—<\/b>/.test(T),'a line without a quantity shows a dash, not 0')}
{const x={packages:[crate,box,{id:'X-10',desc:'MORE',pickup:'ACME',items:[{desc:'test  BOLT m12',qty:100,uom:'set'}]}]};
 const H=K.itemsViewHtml(x,'');const rows=H.split('<tbody>')[1].split('</tbody>')[0].match(/<tr>/g).length;
 ok(rows===5,'by item: each item once (the same item in the same unit is one row) — '+rows+' rows');
 ok(/Test bolt M12<\/td><td class="r"><span class="pk-qty"><b>400<\/b>/.test(H),'by item: the total over every package it is in (300 + 100)');
 ok(/X-9, X-10/.test(H),'by item: which packages it is in');
 ok(H.indexOf('Test bolt M12')<H.indexOf('Test tile'),'by item: the biggest total first');
 const Hq=K.itemsViewHtml(x,'washer');ok(/Test washer/.test(Hq)&&!/Test bolt/.test(Hq)&&/1 of 5 items/.test(Hq),'by item: the search keeps only matching items and says how many');
 ok(/TEST 9 has no item lines — only package rows/.test(K.itemsViewHtml({label:'TEST 9',packages:[{id:'A',items:[]}]},'')),'by item: a list without item lines says so')}
{const pk=fnSrc('packagesHtml');
 ok(/th\('qty','Quantity',1/.test(pk)&&pk.indexOf("th('qty'")<pk.indexOf("th('n','Pkgs'")&&pk.indexOf("th('desc'")<pk.indexOf("th('qty'"),'All packages: Quantity is its own column, right after the description');
 ok(/k==='qty'/.test(pk),'… and can be sorted');
 ok(/data-pkgview="pkg"/.test(pk)&&/data-pkgview="item"/.test(pk)&&/itemsViewHtml\(x,q\)/.test(pk),'All packages: “By package” and “By item · quantities”');
 ok(/itemHit\(p\)/.test(pk)&&/Items matching/.test(pk),'a search for an item shows that item and its quantity under its package');
 ok(/class="pk-nowrap"><b>\$\{esc\(p\.id\)\}/.test(pk)&&/<td class="pk-nowrap">\$\{p\.pickup/.test(pk),'package numbers and suppliers do not wrap');
 ok(/if\(t\.dataset\.pkgview\)\{pkgView=t\.dataset\.pkgview/.test(P)&&/pkgView='pkg'/.test(P),'the view switch works');
 ok(/kind==='items'/.test(P)&&/'Total qty'/.test(P),'the item totals can be exported')}

// ── category comparison: only bigger / only smaller / at least / order
{const s=fnSrc('aiDiffHtml');
 ok(/up:r=>r\.dCbm>\.05/.test(s)&&/down:r=>r\.dCbm<-\.05/.test(s),'+ means bigger, − means smaller');
 ok(/data-dxdir="\$\{k\}"|data-dxdir=/.test(s)&&/Only \+/.test(s)&&/Only −/.test(s),'the direction chips are there');
 ok(/data-dxmin/.test(s)&&/data-dxsort/.test(s),'“at least” and “order” are there');
 ok(/Math\.abs\(r\.dCbm\)>=dxMin/.test(s),'“at least” filters by the size of the difference');
 ok(/if\(t\.dataset\.dxdir\)\{dxDir=t\.dataset\.dxdir/.test(P)&&/\[data-dxmin\]/.test(P)&&/\[data-dxsort\]/.test(P),'the controls are wired')}

// ── saved shipments: a search over everything on each list
{ok(/id="pkShipQ"/.test(P)&&/pkShipQ:v=>shipQ=v/.test(P),'saved shipments have a search box');
 ok(/function shipHay|shipHay=/.test(P)&&/h\.find/.test(P),'the search looks at the label, model, customer, suppliers and the items on the list');
 ok(/of \$\{history\.length\} shipments match|shipments match/.test(P),'it says how many shipments match');
 const py=read('packing_history.py');ok(/rec\['find'\]/.test(py)&&/\[:6000\]/.test(py),'the library sends a short word list of each saved list for the search')}

// ── Insights: the flat map is back
{const s=read('insights_map3d.js');ok(/const USE_TERRAIN=false/.test(s)&&/if\(USE_TERRAIN&&window\.BMTerrain\)/.test(s),'the 3D terrain is switched off; the earlier flat map is drawn')}

// ── fresh tokens and the README
{const idx=read('index.html'),qh=read('quotation_packing_list.html'),v=read('packing_view.js');
 ok(/bm_intro\.js\?v=1C(?:1[5-9]|[2-9]\d)/.test(idx)&&/bm_intro\.css\?v=1C(?:1[5-9]|[2-9]\d)/.test(idx)&&/insights_map3d\.js\?v=1C(?:1[5-9]|[2-9]\d)/.test(idx)&&/packing_view\.js\?v=1C(?:1[5-9]|[2-9]\d)/.test(idx),'index.html loads the fresh files');
 const tok=new Set((qh.match(/packing_(?:page|fit|3d|board|shapes)\.(?:js|css)\?v=(\w+)/g)||[]).map(s=>s.split('=')[1]));
 ok(tok.size===1&&/^1C(?:1[5-9]|[2-9]\d)$/.test([...tok][0])&&/const V='1C(?:1[5-9]|[2-9]\d)'/.test(v),'the packing files share the fresh token');
 ok(/第 15 版（1C15）/.test(read('../docs/CHANGELOG_zh.txt'))&&/V1C 第 (1[5-9]|2\d) 版是 1C(1[5-9]|2\d)/.test(read('../docs/CHANGELOG_zh.txt')),'README explains round 15')}

console.log(`V1C15 JS TESTS: ${n} passed, 0 failed`);
