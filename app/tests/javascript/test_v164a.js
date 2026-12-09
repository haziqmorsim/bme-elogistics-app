'use strict';
// V164A · 3D journey / insights map / sign-in film / quotation aligner — offline checks (Node only).
const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('assert');
const ROOT=path.join(__dirname,'..','..');
const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>ROOT+'/'+d+f).find(p=>fs.existsSync(p))||ROOT+'/'+f),'utf8');   // files live in web/, backend/, data/
let passed=0;const check=(name,ok,info)=>{assert(ok,name+(info!==undefined?' <- '+JSON.stringify(info).slice(0,300):''));passed++;};
const load=(files,extra)=>{const w={};const ctx=Object.assign({window:w,console,globalThis:{}},extra||{});vm.createContext(ctx);for(const f of files)vm.runInContext(read(f),ctx,{filename:f});return w;};

// ── 1. every new script parses
for(const f of ['bm3d.js','bm3d_world.js','journey_flow3d.js','journey_guide_data.js','bm_geo.js','insights_map3d.js','bm_login3d.js','bm_intro.js','bm_v164_design.js','quote_aligner.js','quotation_workbench.js'])
  {new vm.Script(read(f),{filename:f});passed++;}

// ── 2. stage guide: every stage complete, sources are real links, English only (no zh), fee notes per code
const G=load(['journey_guide_data.js']).BM_STAGE_GUIDE;
check('guide has stages 01–08',['01','02','03','04','05','06','07','08'].every(c=>G.stages[c]));
const SCENES=['factory','truck','warehouse','port','ship','customs','site','plane','train','generic'];
for(const [code,s] of Object.entries(G.stages)){
  check(code+' scene',SCENES.includes(s.scene),s.scene);
  check(code+' summary',typeof s.summary==='string'&&s.summary.length>80);
  for(const k of ['activities','documents','parties','watch'])check(code+' '+k,Array.isArray(s[k])&&s[k].length>=2&&s[k].every(x=>typeof x==='string'&&x.trim()));
  check(code+' english only',!s.zh&&!/[一-鿿]/.test(JSON.stringify(s)));
  check(code+' sources',Array.isArray(s.sources)&&s.sources.length>=1&&s.sources.every(x=>/^https:\/\//.test(x.u)&&x.t),s.sources);
}
check('fee notes keyed by service code',Object.keys(G.fees).length>=40&&Object.keys(G.fees).every(k=>/^\d{2}[A-Z]{1,2}$/.test(k)));
check('stage codes match the shipped stage list',Object.keys(G.stages).every(c=>read('index.html').includes('"'+c+'"')));

// ── 3. geocoder places (almost) every destination used in the shipped records
const GEO=load(['bm_geo.js']).BMGeo;
const html=read('index.html');
const R=load(['data/bm_company_data.js']).BM_RECORDS||[];   // 1C26: the records moved out of index.html
const X=load(['excel_unified_records.js']).BM_UNIFIED_EXCEL||[];
const dests=[...new Set(R.concat(X).map(r=>String(r.dest||'').trim()).filter(Boolean))];
const placed=dests.filter(d=>GEO.geocode(d));
check('destinations found',dests.length>=20,dests.length);
check('geocoder places ≥95% of destinations',placed.length/dests.length>=.95,dests.filter(d=>!GEO.geocode(d)));
const miri=GEO.geocode('Miri Sarawak');check('Miri → Sarawak, Malaysia',miri&&miri.state==='Sarawak'&&miri.country==='Malaysia'&&Math.abs(miri.lat-4.4)<.3,miri);
check('Surabaya → Indonesia',(GEO.geocode('Surabaya Port')||{}).country==='Indonesia');
check('state-only text falls back to the state centre',(GEO.geocode('somewhere in Johor')||{}).precision!=='place');
check('unknown text is not placed',GEO.geocode('zzzz qqq unknown')===null||GEO.geocode('zzzz qqq unknown')===undefined);
check('origin is Subang',Math.abs(GEO.ORIGIN.lon-101.56)<.2&&Math.abs(GEO.ORIGIN.lat-3.1)<.2,GEO.ORIGIN);

// ── 4. quote aligner engine
const A=load(['quote_aligner.js']).BMQuoteAligner;
const email=`Dear Suhaila,
Please find our rates for ST6648 (Port Klang - Miri):
1. Ocean Freight : USD 350 / 20GP
2. THC: RM 450/20GP x 2 = RM 900
3. B/L Fee RM 200 per BL
4. Seal Fee - RM 30
5. LSS USD 25/20'GP
6. EDI RM 25
7. Trucking from Subang to Westport: RM 1,350 per trip x 2
8. Fumigation - at cost
9. Insurance: excluded
10. Customs declaration (K2) RM 150 per declaration
Total: RM 3,800
Validity: 30/12/2026
Regards, Ahmad`;
const L=A.parseText(email);
check('email: 10 fee lines, totals / validity / greeting skipped',L.length===10,L.map(x=>x.description));
const by=d=>L.find(x=>x.description.toLowerCase().startsWith(d));
check('O/F rate, currency, unit',by('ocean').rate===350&&by('ocean').currency==='USD'&&by('ocean').uom==='20GP'&&by('ocean').family==='OCEAN_FREIGHT',by('ocean'));
check('THC qty and total from "x 2 = RM 900"',by('thc').rate===450&&by('thc').qty===2&&by('thc').total===900&&by('thc').uom==='20GP',by('thc'));
check('B/L fee family + unit',by('b/l').family==='BILL_OF_LADING'&&by('b/l').uom==='BL'&&by('b/l').rate===200,by('b/l'));
check('trucking qty 2 trips, 1,350 parsed',by('trucking').rate===1350&&by('trucking').qty===2&&by('trucking').uom==='TRIP',by('trucking'));
check('K2 is not read as an amount',by('customs').rate===150&&by('customs').family==='CUSTOMS',by('customs'));
check('"at cost" / "excluded" become status, not prices',by('fumigation').status==='at-cost'&&by('fumigation').rate===null&&by('insurance').status==='excluded');
check('20\'GP unit with apostrophe',by('lss').uom==='20GP'&&by('lss').family==='LSS',by('lss'));
const wa=A.parseText('O/F usd350, thc 450, bl 200, seal 30');
check('WhatsApp one-liner splits into 4 items',wa.length===4&&wa[0].family==='OCEAN_FREIGHT'&&wa[2].family==='BILL_OF_LADING'&&wa[3].rate===30,wa.map(x=>[x.description,x.rate]));
const tsv=A.parseText('Description\tRate\tQty\tUOM\tAmount\nOcean Freight\t350\t2\t20GP\t700\nTHC\t450\t2\t20GP\t900\nBL fee\t200\t1\tBL\t200\nSubtotal\t\t\t\t1800');
check('Excel paste uses the header columns and skips the subtotal',tsv.length===3&&tsv[0].qty===2&&tsv[0].total===700&&tsv[2].uom==='BL',tsv);
const pdf=A.parseText('1 OCEAN FREIGHT 350.00 2 20GP 700.00\n2 THC 450.00 2 20GP 900.00\n3 DOCUMENTATION FEE 150.00 1 SET 150.00');
check('PDF text rows: rate × qty = total',pdf.length===3&&pdf.every(x=>x.qty&&x.total===x.rate*x.qty)&&pdf[2].uom==='SET',pdf);
check('dates and container sizes are not prices',A.parseText('Valid until 30/12/2026\n40HC container').length===0);
check('normalised units',A.normUom("40'HC")==='40HC'&&A.normUom('cbm')==='CBM'&&A.normUom('w/m')==='W/M'&&A.normUom('lump sum')==='LUMP SUM'&&A.normUom('B/L')==='BL');
// matching
const rows=[{name:'Ocean Freight From Pklg to POD'},{name:'Low sulphur surcharge (LSS)'},{name:'THC'},{name:'Bill of Lading/SMK/Telex'},{name:'Seal Surcharge'},{name:'EDI'},{name:'Container Haulage to Port Klang'},{name:'Customs Declaration (K2)'},{name:'Bunker surcharge'},{name:'Crane hire charges'}];
const as=A.assign(L,rows,new Map());
const goes=d=>{const k=L.findIndex(x=>x.description.toLowerCase().startsWith(d));return as[k].row==null?null:rows[as[k].row].name};
check('O/F → Ocean Freight row',goes('ocean')==='Ocean Freight From Pklg to POD');
check('LSS → Low sulphur row',goes('lss')==='Low sulphur surcharge (LSS)');
check('B/L fee → Bill of Lading row',goes('b/l')==='Bill of Lading/SMK/Telex');
check('Trucking → Haulage row',goes('trucking')==='Container Haulage to Port Klang');
check('K2 → Customs row',goes('customs')==='Customs Declaration (K2)');
check('LSS never goes to Bunker',goes('lss')!=='Bunker surcharge');
check('each sheet row used at most once',new Set(as.filter(a=>a.row!=null).map(a=>a.row)).size===as.filter(a=>a.row!=null).length);
check('no match for fumigation → new fee',as[L.findIndex(x=>x.description.toLowerCase().startsWith('fumigation'))].action==='new');
const eqRows=[{name:"THC 20'GP"},{name:"THC 40'HC"}];
const eq=A.assign(A.parseText('THC 40HC RM 650 x 3'),eqRows,new Map());
check('container size decides between THC 20GP and THC 40HC',eqRows[eq[0].row].name==="THC 40'HC");
const doc=A.parseText('Documentation fee RM 180');const docRows=[{name:'Bill of Lading/SMK/Telex'},{name:'Forwarding Charges'}];
check('without learning: documentation fee is not forced onto B/L',A.assign(doc,docRows,new Map())[0].row===null);
const learned=new Map([[A.norm('Documentation fee'),new Set([A.norm('Bill of Lading/SMK/Telex')])]]);
const ld=A.assign(doc,docRows,learned)[0];
check('learned wording is matched next time',ld.row===0&&ld.kind==='learned',ld);
check('tax lines are not matched',A.assign(A.parseText('SST 6% RM 54'),[{name:'Service tax'}],new Map())[0].action==='skip');
// sections for new fees
const sec=A.suggestSection({description:'Fumigation',family:'FUMIGATION'},[{id:'a',name:'Port to Port / Ocean Freight',rows:[{name:'Ocean Freight'}]},{id:'b',name:'Fumigation / Insurance',rows:[]}]);
check('new fee goes to the matching section',sec.id==='b',sec);
check('unknown section is proposed by name',A.suggestSection({description:'Crane',family:'CRANE'},[{id:'a',name:'Fees',rows:[]}]).name==='Crane / Heavy Lift');
// like-for-like
const lf=A.likeForLike([{name:'OF',cells:{a:{price:700},b:{price:650},c:{price:800}}},{name:'THC',cells:{a:{price:900},b:{price:null},c:{price:880}}},{name:'BL',cells:{a:{price:200},b:{price:180},c:{price:null,na:true}}}],['a','b','c']);
check('missing fee estimated with the median of the others',lf.suppliers.b.missing.length===1&&lf.suppliers.b.gap===890&&lf.suppliers.b.comparable===1720,lf.suppliers.b);
check('N/A is not a gap',lf.suppliers.c.missing.length===0&&lf.suppliers.c.comparable===1680);
check('cheapest like-for-like is not the cheapest raw total',lf.bestComparable==='c'&&lf.suppliers.b.priced<lf.suppliers.c.priced);
check('common-scope total only uses fees every supplier priced',lf.commonRows===1&&lf.suppliers.a.common===700&&lf.bestCommon==='b');

// ── 5. the workbench wires the aligner in, and nothing is saved before Apply
const wb=read('quotation_workbench.js');
check('aligner button + dialog',wb.includes("b.id='qaOpenBtn'")&&wb.includes("m.id='qaDialog'")&&wb.includes('function qaApply'));
check('apply takes an undo snapshot that includes suppliers',wb.includes("qxSnapshot('map supplier quote',true)")&&/if\(last\.suppliers\)\{doc\.suppliers=JSON\.parse/.test(wb));
check('aligner hidden for view-only users',wb.includes("classList.toggle('bm-quote-view-only',!quoteEdit)")&&read('quote_aligner.css').includes('html.bm-quote-view-only #qaOpenBtn'));
// 1C64d: the like-for-like table is no longer shown on the page (the engine above stays); the price change panel follows the totals
check('like-for-like table no longer drawn; the price change panel follows renderTotals',!wb.includes("qaLikeForLike();}catch")&&wb.includes("try{qxPriceChange()}catch"));
check('aligner dialog positioned inside the embedded iframe',wb.includes("quoteDialogs.push('#qaDialog')")&&wb.includes("prepareDialog('#qaDialog')"));
const qh=read('quotation_workbench.html');
check('page loads engine before workbench',qh.indexOf('quote_aligner.js')>0&&qh.indexOf('quote_aligner.js')<qh.search(/quotation_workbench\.js\?v=(16[4-9][A-Z]|[1-9][A-Z])/));

// ── 6. sign-in film: consumes the sign-in flag before the old splash, can be turned off, Esc closes
const intro=read('bm_intro.js');
check('intro reads and clears bmJustSignedIn',intro.includes("sessionStorage.getItem('bmJustSignedIn')")&&intro.includes("sessionStorage.removeItem('bmJustSignedIn')"));
check('intro can be switched off per user',intro.includes("'bm_intro_off_v1'"));
check('intro respects reduced motion',intro.includes('prefers-reduced-motion'));
check('intro has Esc / skip',intro.includes("k==='Escape'")&&intro.includes('data-act="skip"'));
check('intro loads before the old splash script',html.indexOf('bm_intro.js')>0&&html.indexOf('bm_intro.js')<html.indexOf('bm_v136_motion.js'));
check('intro stays visible while the workspace boots',read('bm_intro.css').includes('body.bm-boot-pending > div#bmIntro{visibility:visible!important}'));
for(const f of ['login.html','register.html','forgot-password.html']){const s=read(f);
  check(f+' loads the 3D background',/\/bm3d.js\?v=(164[A-C]|[1-9][A-Z]\w*)\b/.test(s)&&/\/bm_login3d.js\?v=(164A|[1-9][A-Z]\w*)\b/.test(s)&&/\/bm_auth_v164\.css\?v=(164A|[1-9][A-Z]\w*)\b/.test(s));}
check('login form untouched (ids)',['id="loginBox"','id="username"','id="password"','id="setupBox"','/api/auth/login'].every(x=>read('login.html').includes(x)));

// ── 7. 3D engine: one renderer at a time, guarded WebGL check
const b3=read('bm3d.js');
check('engine pauses when another engine is exclusive (intro)',b3.includes('BM3D.exclusive')&&b3.includes('(!ex||ex===this)'));
check('WebGL support probe is cached and releases its context',b3.includes('let _supported=null')&&b3.includes('loseContext()'));

// ── 8. V164B · zoom-in inspect mode, model detail, Insights month filter, English only
const jf=read('journey_flow3d.js');
check('inspect mode API + Esc / double-click',['function enterInspect','function exitInspect','BMFlow={','inspect:c=>enterInspect(c)','uninspect:()=>exitInspect(true)',"e.key==='Escape'"].every(x=>jf.includes(x)));
check('hotspot sets for every built-in scene',['factory:[','truck:[','truck07:[','warehouse:[','port:[','portImport:[','ship:[','site:[','customs:[','train:[','plane:['].every(x=>jf.includes(x)));
check('custom stages fall back to their own guide activities as pins',jf.includes("(g.activities||[]).slice(0,5)"));
check('no language toggle left',!/bmFlowLang|data-lang|zhAvail/.test(jf)&&!read('journey_flow3d.css').includes('.bmf-lang'));
{const hs=jf.slice(jf.indexOf('const HS='),jf.indexOf('function hotspotsFor'));const sets=[...hs.matchAll(/\{(?:on:'\w+',)?p:\[([^\]]+)\],t:'([^']+)',d:'([^']+)'\}/g)];
 check('hotspots have a position, title and explanation',sets.length>=40&&sets.every(m=>m[1].split(',').length===3&&m[2].length>2&&m[3].length>20),sets.length);}
const bw=read('bm3d_world.js');
check('detail kit: people, vehicles, beacon, scanner, lighthouse, tug',['personInto','forkliftInto','carInto','tugGeo','scanner','setInspect'].every(x=>bw.includes(x)));
const uq=read('unit_quantity.js');
check('Insights Month quick filter on the main row',uq.includes('<label>Month<select id="bmInsightMonth">')&&uq.indexOf('bmInsightMonth')<uq.indexOf('<details class="bm-insight-more">'));
check('Month sets From/To and is cleared by Reset',uq.includes("function monthRange")&&uq.includes("$('bmInsightPeriod').value='dates'")&&/bmInsightClear[\s\S]{0,200}'bmInsightMonth'/.test(uq));
{const ctx={};vm.createContext(ctx);vm.runInContext(uq.match(/function monthRange\(m\)\{[^\n]+\}/)[0]+';this.r=monthRange;',ctx);
 check('monthRange end of month (Feb leap / Nov / Dec)',JSON.stringify([ctx.r('2024-02'),ctx.r('2026-11'),ctx.r('2026-12')])===JSON.stringify([['2024-02-01','2024-02-29'],['2026-11-01','2026-11-30'],['2026-12-01','2026-12-31']]));}

// ── 9. V164C · cost map fee/range/route table, camera pad, AI findings + supplier query, review ring
const mp=read('insights_map3d.js');
check('cost map: fee search drives the Insights fee keyword, month range sets From/To',mp.includes('class="bmm-q"')&&mp.includes("$('#bmInsightKeyword')")&&mp.includes('function setRange')&&mp.includes("per.value=(f||t)?'dates':'all'"));
check('cost map: collapse + full screen (moved to body so fixed positioning works)',mp.includes('data-c="collapse"')&&mp.includes('function toggleMax')&&mp.includes('document.body.append(root)')&&mp.includes('maxHome.replaceWith(root)'));
check('cost map: fee-by-route table with sort + CSV',mp.includes('function renderRoutes')&&mp.includes('function routesCsv')&&mp.includes('data-k="rsort"')&&mp.includes('fee_by_route_'));
{const ctx={};vm.createContext(ctx);vm.runInContext(mp.match(/const monthEnd=m=>\{[^\n]+\};/)[0]+';this.f=monthEnd;',ctx);check('monthEnd handles leap years',ctx.f('2024-02')==='2024-02-29'&&ctx.f('2026-09')==='2026-09-30');}
const b3c=read('bm3d.js');check('orbit: nudge() + rested-pointer scroll zoom',b3c.includes('nudge(o,ms)')&&b3c.includes('rested=this._enterAt'));
const jfc=read('journey_flow3d.js');check('journey camera pad + keyboard + prev/next stage',jfc.includes('class="bmf-pad"')&&jfc.includes('function pad(k)')&&jfc.includes("'[':'prev'")&&jfc.includes('tabindex="0"'));
check('portrait layout runs the route top to bottom',jfc.includes('const port=aspect<.85'));
const iv=read('invoice_verification.js');
check('AI findings card + supplier query dialog (never sends)',['function aiFindings','function supplierQueryText','function openSupplierQuery','data-ai-query','data-ai-copy','DRAFT · NOT SENT'].every(x=>iv.includes(x)));
check('fee review ring replaces the conic square',iv.includes('function reviewOverviewHtml')&&iv.includes('${reviewOverviewHtml(d,groups,labels,filter)}'));
check('verification page loads the V164C styles',/bm_v164c_verify\.css\?v=(164C|[1-9][A-Z]\w*)/.test(read('invoice_verification.html')));

// ── 10. V164D · fee search box, route line details, Journey-filter notice, Show in Journey leaves full screen
check('fee search: list of common fees + fee codes, code picked from list becomes the code',mp.includes('list="bmmFeeList"')&&mp.includes("'B/L fee'".replace(/'/g,'"').slice(1,-1))&&mp.includes('const searchTerm='));
{const ctx={};vm.createContext(ctx);vm.runInContext(mp.match(/const searchTerm=v=>\{[^\n]+?\};/)[0]+';this.f=searchTerm;',ctx);check('searchTerm keeps words and extracts codes',ctx.f('04A · Export documents, B/L')==='04A'&&ctx.f(' B/L ')==='B/L'&&ctx.f('THC')==='THC');}
check('Insights keyword also matches a fee code',read('unit_quantity.js').includes("String(r.code||'').toLowerCase()===keyword"));
check('route details list every fee line + lines CSV',mp.includes('class="bmm-det"')&&mp.includes('data-rdet=')&&mp.includes('function linesCsv'));
check('Journey filter notice with a way back',mp.includes('function journeyNote')&&mp.includes('data-c="jclear"')&&mp.includes('function clearJourney'));
check('Show in Journey exits full screen first',/function goJourney\(dest\)\{if\(root&&root\.classList\.contains\('bmm-max'\)\)toggleMax\(false\)/.test(mp));

console.log(`V164A JS TESTS: ${passed} passed, 0 failed`);
