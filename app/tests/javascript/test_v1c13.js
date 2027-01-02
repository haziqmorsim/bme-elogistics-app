// V1C·13: the quotation unit column read cleanly, the scan shows where it is, a more real film (sky, clouds, sea,
// light shafts, trees, palms, city), and the packing page / sign-in fixes. Synthetic data only.
const fs=require('fs'),assert=require('assert');
global.window=global;global.document={createElement:()=>({getContext:()=>null})};
const R=__dirname+'/../../';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
require(R+'web/quote_aligner.js');require(R+'web/quote_doc_parser.js');require(R+'web/bm3d.js');require(R+'web/bm3d_cine.js');
const Q=window.BMQuoteDoc,B3=window.BM3D;let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── the unit column of a scanned quotation: '/CBM', 'ICBM', '‘SET', '(SET' are CBM and SET
{const row=(y,cells)=>({y,cells:cells.map(([t,x0,x1])=>({t,x0,x1}))});
 const page={page:1,ocr:true,width:595,lines:[row(50,[['DEMO FORWARDING SDN BHD',56,300]]),row(70,[['QUOTATION',56,140]]),row(90,[['Quotation No : Q-DEMO-0001',56,250]]),
  row(130,[['No',56,70],['Description',80,200],['Rate',330,360],['Currency',380,430],['Basis',450,490]]),
  row(150,[['1',56,62],['Ocean Freight',80,170],['85.00',330,362],['USD',380,405],['/CBM',450,480]]),
  row(166,[['2',56,62],['Documentation Fee',80,190],['150.00',330,368],['MYR',380,405],['‘SET',450,480]]),
  row(182,[['3',56,62],['Terminal Handling',80,190],['25.00',330,362],['MYR',380,405],['ICBM',450,480]]),
  row(198,[['4',56,62],['Seal Fee',80,140],['30.00',330,362],['MYR',380,405],['(SET',450,480]]),
  row(214,[['5',56,62],['Haulage',80,140],['650.00',330,368],['MYR',380,405],['per TRIP',450,495]])]};
 const r=Q.parse({pages:[page]});const u=Object.fromEntries(r.lines.map(l=>[l.description,l.uom]));
 ok(u['Ocean Freight']==='CBM'&&u['Terminal Handling']==='CBM','"/CBM" and "ICBM" are CBM: '+JSON.stringify(u));
 ok(u['Documentation Fee']==='SET'&&u['Seal Fee']==='SET','"‘SET" and "(SET" are SET');
 ok(u['Haulage']==='TRIP'&&r.lines.every(l=>l.use),'"per TRIP" is TRIP and every fee line is kept');
 ok(r.lines.find(l=>l.description==='Ocean Freight').currency==='USD'&&r.lines.find(l=>l.description==='Seal Fee').rate===30,'rates and currencies unchanged')}

// ── the scan shows where it is: a job id goes with the upload, the page asks the server for the stage and pages read
{const vx=read('invoice_verification.js'),iw=read('invoice_workbench.js'),css=read('bm_verification_v132.css');
 ok(/function vxScanJob\(\)/.test(vx)&&/'X-Scan-Job':scanJob/.test(vx),'AI Verification sends a scan job with the PDF');
 ok(/\/api\/scan\/progress\?job=/.test(vx)&&/Looking for the invoice/.test(vx)&&/Reading the invoice/.test(vx)&&/ of \$\{/.test(vx)&&/vx-scan-bar/.test(vx),'it shows "N of M pages" and a progress bar from the server');
 ok(/if\(!live\)wide\(/.test(vx),'the clock only drives the bar until the server answers');
 ok(/clearInterval\(tick\);if\(poll\)clearInterval\(poll\)/.test(vx),'polling stops when the scan ends');
 ok(/'X-Scan-Job':scanJob/.test(iw)&&/\/api\/scan\/progress\?job=/.test(iw)&&/pages read/.test(iw),'Invoice Intelligence shows the same live progress');
 const qw=read('quotation_workbench.js');ok(/'X-Scan-Job':job/.test(qw)&&/finally\{live=false;clearInterval\(poll\)\}/.test(qw)&&/OCR · /.test(qw),'reading a supplier quotation shows the pages read, and stops asking when done');
 ok(/\.vx-scan-bar\{/.test(css)&&/vxBarShine/.test(css)&&/prefers-reduced-motion:reduce\)\{[^}]*\.vx-scan-bar i::after\{animation:none\}/.test(css),'the bar is styled and still under reduced motion')}

// ── a more real film: sky, clouds, sea, light shafts
{const src=read('bm3d.js');
 ok(/uniform float uBloom,uStars,uTime,uCloud/.test(src)&&/float fbm\(vec2 p\)/.test(src),'the sky has drifting clouds');
 ok(/smoothstep\(0\.1,1\.0,az\)/.test(src),'the sun glow sits on its own side of the horizon only');
 ok(/uMicro/.test(src)&&/1\.0-smoothstep\(30\.0,560\.0,vD\)/.test(src),'fine ripples on the sea, faded with distance');
 ok(/crepuscular rays/.test(src)&&/uniform vec2 uRes,uSunUV/.test(src),'light shafts in the cinematic pass');
 // GLSL ES 1.0: loops need constant bounds
 const loops=src.match(/for\(int i=0;i<[^;]+;/g)||[];ok(loops.length>=4&&loops.every(l=>/i<\d+;/.test(l)),'every shader loop has a constant bound');
 // where the sun is on the screen: in the middle when the camera looks at it, nothing when it is behind
 const M4=B3.M4,V=M4.lookAt([0,0,0],[0,0,-1],[0,1,0]),P=M4.persp(40*Math.PI/180,16/9,.5,4000),VP=M4.mul(P,V);
 const me={sky:{sun:[0,0,-1],sunC:'#ffb978'},cam:{eye:[0,0,0]},VP};const f=B3.Engine.prototype._sunRays;
 let r=f.call(me,.6);ok(Math.abs(r.u-.5)<1e-6&&Math.abs(r.v-.5)<1e-6&&Math.abs(r.k-.6)<1e-9,'sun ahead: rays from the middle at full strength '+JSON.stringify(r));
 me.sky.sun=[0,0,1];ok(f.call(me,.6).k===0,'sun behind the camera: no rays');
 me.sky.sun=[1,0,-.15];ok(f.call(me,.6).k===0,'sun far outside the frame: no rays');
 me.sky.sun=[.2,.05,-1];r=f.call(me,.6);ok(r.k>0&&r.u>.5,'sun to the right: rays from the right');
 ok(f.call(me,0).k===0,'rays off unless the film asks for them')}

// ── the film itself: builds in both themes, clouds and shafts set, trees with crowns, palms on the highway, a budget
{const meshes=[];const mk=()=>({children:[],add(c){this.children.push(c)},remove(){},position:[0,0,0],rotation:[0,0,0],scale:[1,1,1],visible:true});
 const eng={theme:{},cam:{eye:[0,0,0],target:[0,0,0],up:[0,1,0],fov:45,near:.1,far:100},mesh(g,m){const o=Object.assign(mk(),{geo:g,mat:m||{}});meshes.push(o);return o},group:mk,add(){},sky:null};
 for(const th of['dark','light']){meshes.length=0;const film=B3.cine.logistics(eng,{theme:th});
  ok(film&&typeof film.update==='function'&&film.chapters.length===6,th+': the film builds with its six chapters');
  ok(eng.sky.clouds>0&&eng.theme.cine.rays>0,th+': clouds and light shafts are on');
  const water=meshes.filter(m=>m.mat.type==='water');ok(water.length>=2&&water.every(m=>m.mat.micro>0),th+': the sea has fine ripples');
  const per={};let all=0;for(const m of meshes){const v=m.geo&&m.geo.pos?m.geo.pos.length/3:0;per[m.set||'-']=(per[m.set||'-']||0)+v;all+=v}
  ok(all<1.3e6&&Math.max(...Object.values(per))<6e5,th+': vertex budget kept (all '+all+', largest set '+Math.max(...Object.values(per))+')')}
 const cine=read('bm3d_cine.js');
 ok(/function tree\(B,x,z,h,r,RT\)/.test(cine)&&/oil-palm estate rows/.test(cine)&&/function facade\(/.test(cine),'crowned trees, oil-palm estates and lit office floors');
 ok(/const R=rng\(11\),RT=rng\(57\),RB=rng\(91\)/.test(cine),'new detail has its own random streams: the sets keep their layout')}

// ── packing page and sign-in fixes
{ok(/\.pk-app>\.pk-top2,\.pk-hero-actions\{position:relative;z-index:6\}/.test(read('packing_page.css')),'"Upload packing list" stays above the mask of the parts bar');
 ok(/lab\('H '\+fmt\(H\)\+' m','dim'\),\[L\/2\+/.test(read('packing_3d.js')),'the height label is on the far edge, away from the 1.75 m figure');
 ok(/\.auth \.input\{border-radius:13px\}/.test(read('bm_auth_v164.css')),'the sign-in field ring follows its rounded corners');
 ok(/'private, no-cache'/.test(read('server.py')),'scripts and styles are revalidated (an old copy never outlives an update)')}

// ── fresh tokens for every file changed in this round
{const idx=read('index.html'),vh=read('invoice_verification.html'),qh=read('quotation_workbench.html'),sp=read('quotation_packing_list.html'),view=read('packing_view.js');
 for(const f of['bm3d.js','bm3d_cine.js','journey_flow3d.js','invoice_workbench.js','packing_view.js'])ok(new RegExp(f.replace('.','\\.')+'\\?v=1C(?:1[3-9]|[2-9]\\d)\\b').test(idx),'index.html loads a fresh '+f);
 for(const p of['login.html','register.html','forgot-password.html'])ok(/\/bm3d\.js\?v=1C(?:1[3-9]|[2-9]\d)\b/.test(read(p))&&/\/bm3d_cine\.js\?v=1C(?:1[3-9]|[2-9]\d)\b/.test(read(p))&&/\/bm_auth_v164\.css\?v=1C(?:1[3-9]|[2-9]\d)\b/.test(read(p)),p+' loads fresh files');
 ok(/invoice_verification\.js\?v=1C(1[3-9]|[2-9]\d)\b/.test(vh)&&/bm_verification_v132\.css\?v=1C(1[3-9]|[2-9]\d)\b/.test(vh),'AI Verification loads fresh files');
 ok(/quote_doc_parser\.js\?v=1C(?:1[3-9]|[2-9]\d)\b/.test(qh),'the quotation page loads the fresh reader');
 ok(/quotation_workbench\.js\?v=1C(?:1[3-9]|[2-9]\d)\b/.test(qh),'the quotation page loads the fresh workbench');
 const tok=new Set((sp.match(/packing_(?:page|fit|3d|board|shapes)\.(?:js|css)\?v=(\w+)/g)||[]).map(s=>s.split('=')[1]));ok(tok.size===1&&/^1C(?:1[3-9]|[2-9]\d)$/.test([...tok][0]),'packing files share one fresh token');
 ok(/const V='1C(?:1[3-9]|[2-9]\d)'/.test(view),'the packing view loads its files with the fresh token')}

console.log(`V1C13 JS TESTS: ${n} passed, 0 failed`);
