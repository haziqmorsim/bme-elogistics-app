// 1C87: Quote records › Compare quotations — a route is split into like-for-like comparisons (lorry sizes, containers,
// barge, LCL …); equipment sizes read from the fee names (synthetic names only)
const fs=require('fs'),path=require('path'),vm=require('vm');const ROOT=path.join(__dirname,'..','..');
const src=fs.readFileSync(path.join(ROOT,'web/quote_records.js'),'utf8');
let P=0,F=0;const check=(n,ok,i='')=>{ok?P++:(F++,console.log('FAIL',n,'<-',String(i).slice(0,400)))};
const grab=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);let i=src.indexOf('{',a),d=0;for(;i<src.length;i++){if(src[i]==='{')d++;else if(src[i]==='}'&&--d===0)break}return src.slice(a,i+1)};
const line=(start)=>{const a=src.indexOf(start);if(a<0)throw Error('missing '+start);return src.slice(a,src.indexOf('\n',a))};
const code=["var stKey=y=>y.k||'valid';",line('const EQ_NOUN ='),grab('function eqKey('),line('const eqNoun ='),grab('function kindOf('),'var kind1=y=>kindOf(y);',line('const KIND_WORD ='),grab('function cxGroups(')].join('\n');
const ctx={};vm.createContext(ctx);vm.runInContext(code.replace(/^const /gm,'var '),ctx);
const run=s=>vm.runInContext(s,ctx);const J=v=>JSON.stringify(v);
const key=t=>run('eqKey('+J(t)+')');
check('lorry sizes: "10T lorry" and "Lorry crane 10T" are the same size',key('10T lorry')==='10T'&&key('Lorry crane 10T')==='10T',key('Lorry crane 10T'));
check('a trailer: "20T 40ft" → 40ft 20T (feet, then tonnes)',key('20T 40ft')==='40ft 20T',key('20T 40ft'));
check('containers: 20GP, 40HQ → 40HC',key('Haulage 20GP')==='20GP'&&key("40'HQ trucking")==='40HC',key("40'HQ trucking"));
check('barge feet',key('Barge 300ft')==='300ft'&&key("Landing craft (LCT) 250'")==='250ft',key("Landing craft (LCT) 250'"));
check('no size in a plain fee',key('Customs clearance')===''&&key('Documentation fee')==='',key('Documentation fee'));
check('"5 tons" and "1.5 tonne"',key('Lorry 5 tons')==='5T'&&key('1.5 tonne van')==='1.5T',key('1.5 tonne van'));
const kind=r=>run('kindOf('+J(r)+')');
const L=(...t)=>t.map(x=>typeof x==='string'?{type:x,uom:'TRIP'}:x);
check('kinds: lorry, container, barge, LCL by CBM, air',kind({lines:L('10T lorry')})==='Lorry'&&kind({lines:L('Trucking 40HC','THC')})==='Container'
  &&kind({lines:L('Barge 300ft','Stevedoring')})==='Barge'&&kind({lines:L({type:'Freight',uom:'W/M'},{type:'Documentation',uom:'BL'})})==='LCL'&&kind({mode:'Air',lines:L('Air freight')})==='Air',
  [kind({lines:L('Trucking 40HC','THC')}),kind({lines:L({type:'Freight',uom:'W/M'},{type:'Documentation',uom:'BL'})})].join());
check('the written mode wins (LCL, FCL, Land)',kind({mode:'LCL',lines:L('Trucking 10T')})==='LCL'&&kind({mode:'FCL',lines:L('Freight')})==='Container'&&kind({mode:'Land',lines:L('Transport')})==='Lorry');
const route={rows:[
  {id:'a',supplier:'Example Haulage',lines:L('10T lorry','20T 40ft','Customs clearance')},
  {id:'b',supplier:'Example Cranes',lines:L('Lorry crane 10T','20T 40ft')},
  {id:'c',supplier:'Example Forwarding',lines:L('THC','Freight 40HC','Freight 20GP')},
  {id:'d',supplier:'Sample Transport',lines:L('5T lorry')},
  {id:'e',supplier:'Sample Shipping',lines:L('Barge 300ft','Barge 230ft')},
  {id:'f',supplier:'Example Marine',lines:L('Barge 300ft','Landing craft (LCT) 250ft','Stevedoring')},
  {id:'g',supplier:'Sample Lines',mode:'LCL',lines:L({type:'Ocean freight',uom:'W/M'})},
  {id:'h',supplier:'Example Lines',mode:'LCL',lines:L({type:'Ocean freight',uom:'CBM'},{type:'B/L fee',uom:'BL'})}]};
const G=run('cxGroups('+J(route)+')');const ids=G.map(g=>g.rows.map(r=>r.id).sort().join(''));
check('like for like: lorries sharing a size together, a 5T lorry on its own, containers, barges, LCL',J(ids.slice().sort())===J(['ab','c','d','ef','gh']),J(G.map(g=>[g.label,g.rows.map(r=>r.id)])));
check('a group is named by its kind and sizes',G.some(g=>g.label==='Lorry & haulage · 10T · 20T · 40ft')&&G.some(g=>/^Barge & vessel · 300ft/.test(g.label))&&G.some(g=>g.label==='LCL (by CBM)'),J(G.map(g=>g.label)));
check('the biggest group first',G[0].rows.length===2);
const G2=run('cxGroups('+J({rows:[{id:'x',lines:L('10T lorry')},{id:'y',lines:L('Lorry transport','Toll')}]})+')');
check('a lorry quotation with no size written joins the only lorry group',G2.length===1&&G2[0].rows.length===2,J(G2));
const G3=run('cxGroups('+J({rows:[{id:'x',lines:L('10T lorry'),k:'valid'},{id:'y',lines:L('10T lorry'),k:'expired'},{id:'z',lines:L('40HC'),k:'valid'},{id:'w',lines:L('40HC'),k:'valid'}]})+')');
check('the group with more quotations valid today comes first',G3[0].kind==='Container',J(G3.map(g=>g.kind)));
// the board
check('the board: route picker, like-for-like chips, analysis strip, graph left, validity right, the list going down',src.includes('<select data-qroute aria-label="Route">')&&src.includes('data-qcxgrp=')&&src.includes("'Compare like for like'")===false&&src.includes('Compare like for like')
  &&src.includes('${head}${sumHtml}${pager}<div class="qr-cx-top${side ? \' beside\' : \'\'}">${priceChartHtml(cols, cargo, bySlot)}${side ? `<div class="qr-cx-side">${valid}${table}</div>` : valid}</div>${side ? \'\' : table}')&&src.includes("'Biggest difference'")&&src.includes("'Ends first'")&&src.includes("'Lowest valid'"));
check('the compare list: equipment row, by equipment, other fees by kind, fees, SST, total, valid until',src.includes('>Equipment</th>')&&src.includes('By equipment')&&src.includes("'Other fees, by kind'")&&src.includes('Total incl. SST')&&src.includes('Valid until</th>'));
check('a quotation not valid yet is shown but not ranked',src.includes("const live = y => /valid|soon/.test(stKey(y));   // valid today"));
check('changing Route (at the top) resets the comparison picked and the list follows',src.includes("S.route = e.target.value; S.cxGroup = ''; S.cxListAll = false;")&&src.includes('if (d.qcxgrp !== undefined) { S.cxGroup = d.qcxgrp; S.cxListAll = false; render(); return; }'));
// 1C87 (asked): search and Route at the top, the list follows the comparison, suppliers can be left out
check('search & filters (with Route) above the comparison',src.indexOf('`${tools}${list.length || S.list.length ?')>0&&src.indexOf('`${tools}${list.length')<src.indexOf('compareBoardHtml(boardList)')&&src.includes('function routeOpts()'));
check('the list below follows the comparison picked on a chosen route, with a way back to the whole route',src.includes("if (X && X.picked && X.GG.length > 1 && !S.cxListAll)")&&src.includes('data-qa="cxlistall"')&&src.includes("if (a === 'cxlistall') { S.cxListAll = true; render(); return; }"));
check('a supplier is left out (its chip), kept in this browser per comparison, Show all puts them back',src.includes('data-qcxsup="${esc(k)}"')&&src.includes("localStorage.setItem('bm.qr.cxhide'")&&src.includes('data-qcxsupall')&&src.includes("rows: grp.rows.filter(y => !hide.has(cxSup(y)))"));
check('a quotation left out says so in the list',src.includes("'<small class=\"qr-outtag\">left out of the comparison</small>'"));
check('the validity rows name the supplier, then the dates in a few words',src.includes('<span class="qr-cx-dates"><b>${esc(short(x.supplier))}</b>')&&src.includes('function vShort(x)'));
check('the analysis points to a lower price that has ended (ask for new rates)',src.includes("sum.push(['Lower before'")&&src.includes('ask for new rates'));
check('a few quotations: the compare list beside the chart only when it fits whole',src.includes('side = hostW >= 1000 && 150 + every.length * 165 <= (hostW - 60) * 0.46'));
check('a search with no result on the route picked offers every route',src.includes('data-qa="allroutes"')&&src.includes("if (a === 'allroutes') { S.route = ''"));
console.log(`${P} passed, ${F} failed`);process.exit(F?1:0);
