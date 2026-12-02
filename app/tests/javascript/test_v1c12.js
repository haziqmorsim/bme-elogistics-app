// V1C·12: every item in the 3D packing view drawn as what it is (packing_shapes.js) — and still inside its own room.
// What must hold: the name of an item picks its shape (a fan is a fan, a drum a drum, a tube a tube you can look into);
// no shape ever leaves the box the fit engine gives it; big lots are drawn lighter; the packaging (crate, case, pallet)
// is built around the package; the terrain helpers of the Insights map follow the real mountain ranges.
// Synthetic names and sizes only.
const assert=require('assert');
global.window=global;global.document={createElement:()=>({getContext:()=>null})};
require(__dirname+'/../../web/bm3d.js');require(__dirname+'/../../web/packing_shapes.js');require(__dirname+'/../../web/bm_terrain.js');
const S=window.BMPackShapes,B3=window.BM3D,T=window.BMTerrain;
let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── the name picks the shape (equipment crated on its own)
const main=(k)=>k==='tube'?{k:'tube',d:1.8,l:6,src:'est',main:true}:k==='shell'?{k:'shell',d:1.8,l:6,t:.008,src:'est',main:true}:{k:'box',a:3,b:2,c:2,src:'est',main:true};
const NAMES=[['STEAM DRUM C/W','tube','drum'],['WATER DRUM S/NO X','tube','drum'],['BLOWDOWN TANK','tube','tank'],['MS CHIMNEY C/W','shell','chimney'],
 ['CHIMNEY PLATFORM (120⁰)','box','platform'],['CHIMNEY 1800DIA PLATFORM 360⁰','box','platform'],['CHIMNEY BASE RING 1800MM','box','basering'],
 ['ID FAN MODEL : 730 SWSI (BELT-DRIVEN) CLASS III','box','fan'],['FD FAN MODEL : 1250MMDIA (DIRECT DRIVE)','box','fan'],['SCAVENGE FAN','box','fan'],['FD FAN AXV-48-6','box','fanAxial'],
 ['BOILER CONTROL PANEL (2 UNIT)','box','cabinet'],['DFV CONTROL PANEL','box','cabinet'],['AIR DRYER (10HP)','box','dryer'],['AIR COMPRESSOR 10HP','box','compressor'],
 ["ASH HOPPER 'A'",'box','hopper'],['GRATE ASH DISCHARGE CHUTE','box','chute'],['FORCE DRAFT DUCT (3-WAY DUCT)','box','duct3'],['FORCE DRAFT DUCT ADAPTOR','box','transition'],
 ['MAIN TRANSITION - OUTLET (GF3)','box','transition'],['GAS DUCT GD-1 ELBOW 90 DEGREE DIA 1800','box','elbow'],['GAS DUCT GD-6 WITH EXPANSION JOINT','box','bellows'],
 ['VIBRATING GRATE C/W CAST IRON & STRUCTURE','box','grate'],['VG STRUCTURE','box','structure'],['SCREW CONVEYOR','box','screw'],['MAIN ASH CONVEYOR HORIZONTAL TROUGH','box','trough'],
 ['FLAP VALVE DFV400 NO. 3','box','flapValve'],['FORCE DRAFT DUCT ON/OFF DAMPER','box','damper'],['MAIN PANEL 1ST STAGE (LEFT) (GF52)','box','panel'],['FIRE DOOR C/W FRAME','box','door'],
 ['HEADERS','box','header'],['SPECK PUMP ES5008','box','pump'],['GEAR BOX','box','motor'],['GI PIPE 1/2"','box','pipes'],['SOOTBLOWER HANGER UNIT','box','machine']];
for(const [d,k,f] of NAMES)ok(S.form(d,main(k))===f,`"${d}" is drawn as ${f} (got ${S.form(d,main(k))})`);
ok(S.label('fan')==='centrifugal fan'&&S.label('drum')==='pressure drum'&&S.label('cabinet')==='control panel','shapes have words for the side panel');

// ── items with a size keep their own shape
const IT=[['2" BOILER TUBE',{k:'tube',d:.0508,l:6,src:'desc'},'pipe'],['PAINT @ 5 LITER/TIN',{k:'tube',d:.18,l:.2,src:'est',what:'5 L tin',stand:true},'tin'],
 ['CHEMICAL @ 25KG/PAIL',{k:'tube',d:.3,l:.38,src:'est',what:'25 kg pail',stand:true},'pail'],['CASTABLE X 25KGS',{k:'box',a:.6,b:.4,c:.12,src:'est',what:'25 kg bag',soft:true},'bag'],
 ['WOOL SLABS',{k:'box',a:1.2,b:.6,c:.4,src:'est',what:'bale of 8 slabs',bale:true},'bale'],['FIREBRICKS (SIZE: 230MM X 114MM X 75MM)',{k:'box',a:.23,b:.114,c:.075,src:'desc',what:'block'},'brick'],
 ['PLATE MS 4.5MM X 1524 X 3048',{k:'box',a:3.048,b:1.524,c:.0045,src:'desc'},'plate'],['CHIMNEY PLATE 9 THK',{k:'shell',d:1.8,l:1.8,t:.009,src:'desc'},'shell'],
 ['BOLT & NUT M12 X 35',{k:'bulk',v:.0001,src:'est'},'bulk'],['400X200I',{k:'beam',sec:'I',h:.4,b:.2,l:6,src:'desc'},'beam']];
for(const [d,g,f] of IT)ok(S.form(d,g)===f,`"${d}" is drawn as ${f} (got ${S.form(d,g)})`);

// ── no shape leaves its room (3 cm tolerance for flange rims and straps)
function over(blk,c,desc,nn){const b=new B3.Builder();S.draw(b,blk,c,'#3366aa',{form:S.form(desc,blk.g),desc,n:nn||1});let o=0;const P=b.P,e=blk.o;
  for(let i=0;i<P.length;i+=3)for(let d=0;d<3;d++)o=Math.max(o,c[d]-e[d]/2-P[i+d],P[i+d]-c[d]-e[d]/2);return {o,verts:b.n}}
const BOX=[['STEAM DRUM C/W',[6.7,1.95,2.1],'tube'],['ID FAN (BELT-DRIVEN)',[4.73,3.46,3.94]],['FD FAN (DIRECT DRIVE)',[3.2,2.0,2.2]],['FD FAN AXV-48-6',[2.0,1.5,1.6]],
 ['BOILER CONTROL PANEL (2 UNIT)',[2.0,0.8,2.3]],['DFV CONTROL PANEL',[0.8,0.4,1.0]],['AIR DRYER 10HP',[0.9,0.6,1.1]],['AIR COMPRESSOR 10HP',[1.8,0.8,1.3]],['BLOWDOWN TANK',[1.6,1.0,1.0],'tube'],
 ['MS CHIMNEY C/W',[6.1,1.9,1.9],'shell'],['CHIMNEY PLATFORM (120⁰)',[3.0,1.3,1.2]],['CHIMNEY 1800DIA PLATFORM 360⁰',[3.84,1.66,0.43]],['CHIMNEY BASE RING 1800MM',[2.3,2.3,0.5]],
 ["ASH HOPPER 'A'",[2.4,1.8,1.6]],['GRATE ASH DISCHARGE CHUTE',[2.2,1.0,1.4]],['FORCE DRAFT DUCT (3-WAY DUCT)',[2.8,1.8,1.0]],['FORCE DRAFT DUCT ADAPTOR',[1.6,1.2,1.0]],
 ['GAS DUCT GD-1 ELBOW 90 DEGREE DIA 1800',[2.9,2.9,1.95]],['GAS DUCT GD-11 ELBOW 31 DEGREE DIA 1800',[2.0,2.0,1.3]],['GAS DUCT GD-6 WITH EXPANSION JOINT',[3.0,2.0,2.0]],
 ['VIBRATING GRATE C/W CAST IRON',[5.0,2.2,1.2]],['VG STRUCTURE',[5.5,2.5,1.5]],['SCREW CONVEYOR',[5.7,1.0,1.2]],['MAIN ASH CONVEYOR HORIZONTAL TROUGH',[6.0,0.9,0.7]],
 ['FLAP VALVE DFV400 NO. 3',[1.0,0.8,1.4]],['MAIN PANEL 1ST STAGE (GF52)',[3.0,2.0,0.4]],['GI PIPE 1/2"',[6.1,0.4,0.3]],['SOOTBLOWER HANGER UNIT',[1.2,0.8,0.9]],
 ['SPECK PUMP ES5008',[1.2,0.5,0.6]],['FORCE DRAFT DUCT ON/OFF DAMPER',[1.0,1.0,0.9]],['HEADERS',[3.0,0.5,0.5]],['FIRE DOOR C/W FRAME',[0.8,0.7,0.15]],['GEAR BOX',[0.8,0.6,0.6]],
 ['SECONDARY AIR DUCT',[3.0,0.8,0.7]],['GAS DUCT DIA 1800',[4.0,2.0,2.0]]];
let worst=0;
for(const [desc,[L,W,H],kind] of BOX)for(const turn of [0,1]){const k=kind||'box';
  const g=k==='tube'?{k:'tube',d:Math.min(W,H)*.96,l:L*.97,src:'est',main:true}:k==='shell'?{k:'shell',d:Math.min(W,H)*.96,l:L*.97,t:.008,src:'est',main:true}:{k:'box',a:L*.96,b:W*.94,c:H*.94,src:'est',main:true};
  let o=k==='box'?[g.a,g.c,g.b]:[g.l,g.d,g.d];if(turn)o=[o[2],o[1],o[0]];
  const r=over({line:0,kind:k,g,o,axis:k==='box'?'x':(turn?'z':'x'),n:1},[1.5,o[1]/2+.3,-2],desc);worst=Math.max(worst,r.o);
  ok(r.o<=.03,`${desc}${turn?' (turned)':''} stays inside its crate (${r.o.toFixed(3)} m out)`);ok(r.verts>60,`${desc} is a real shape (${r.verts} vertices)`)}
for(const [d,g] of IT){const k=g.k==='bulk'?'bulk':g.k,axis=g.stand?'y':'x';const o=g.k==='tube'?(g.stand?[g.d,g.l,g.d]:[g.l,g.d,g.d]):g.k==='shell'?[g.l,g.d,g.d]:g.k==='beam'?[g.l,g.h,g.b]:g.k==='bulk'?[.6,.3,.5]:[g.a,g.c,g.b];
  const r=over({line:0,kind:k,g,o,axis,n:1,turn:0},[0,o[1]/2,0],d);ok(r.o<=.012,`${d} stays inside its own size (${r.o.toFixed(4)} m out)`)}
// a bundle of 500 tubes is drawn lighter than one tube, and every tube is still hollow at small counts
{const g={k:'tube',d:.0508,l:6,src:'desc'},blk={line:0,kind:'tube',g,o:[6,.0508,.0508],axis:'x'};const one=over(Object.assign({n:1},blk),[0,.03,0],'2" TUBE',1),many=over(Object.assign({n:500},blk),[0,.03,0],'2" TUBE',500);
 ok(many.verts<one.verts,'many tubes are drawn with fewer vertices each');ok(one.verts>=200,'a single tube has an open end you can look into')}
// a standing tube stays upright inside its room
{const g={k:'tube',d:.1,l:2,src:'desc'},r=over({line:0,kind:'tube',g,o:[.1,2,.1],axis:'y',n:3},[0,1,0],'PIPE');ok(r.o<=.001,'a standing tube is drawn standing')}

// ── packaging: crate, case, pallet — none for steel shipped as it is
{const f=new B3.Builder(),s=new B3.Builder();ok(S.crate(f,s,2,1.2,1.4,'CRATE')==='crate'&&f.n>0&&s.n>0,'a crate has a timber frame and see-through slats');
 const f2=new B3.Builder(),s2=new B3.Builder();ok(S.crate(f2,s2,2,1.2,1.4,'CASE')==='case'&&s2.n>0,'a case has see-through plywood');
 const f3=new B3.Builder(),s3=new B3.Builder();ok(S.crate(f3,s3,2,1.2,1.4,'PALLET')==='pallet'&&f3.n>0,'a pallet has its deck');
 ok(S.crate(new B3.Builder(),new B3.Builder(),2,1.2,1.4,'PACKAGE')===null,'a package of bare steel gets only its outline');
 let o=0;const P=f.P;for(let i=0;i<P.length;i+=3){o=Math.max(o,Math.abs(P[i])-1,Math.abs(P[i+2])-.6,-P[i+1],P[i+1]-1.4)}ok(o<=.08,'the crate frame follows the outer size ('+o.toFixed(3)+' m)')}

// ── the Insights terrain follows the real mountain ranges
{const R=T._test.RANGES.my;ok(T._test.ridgeAt(R,116.55,6.07)>T._test.ridgeAt(R,101.7,3.1),'Kinabalu stands higher than the Klang Valley');
 ok(T._test.ridgeAt(R,101.55,4.5)>.6&&T._test.ridgeAt(R,103.5,3.5)<.2,'the Titiwangsa range is the spine of the peninsula; the east coast is low');
 ok(T._test.ridgeAt(T._test.RANGES.world,86,28.5)>T._test.ridgeAt(T._test.RANGES.world,10,50),'the Himalaya stands above central Europe');
 const sm=T._test.chaikin([[0,0],[1,0],[1,1],[0,1]],2);ok(sm.length===16&&sm.every(p=>p[0]>=0&&p[0]<=1&&p[1]>=0&&p[1]<=1),'coastlines are softened without growing');
 const b=T._test.blur(Float32Array.from([0,0,0,1,1,1,0,0,0]),9,1,1,2);ok(b[4]>b[1]&&b[4]<1&&Math.abs(b.reduce((s,v)=>s+v,0)-3)<.6,'the coast mask is blurred, not lost')}

console.log(`V1C12 JS TESTS: ${n} passed, 0 failed (worst overhang ${worst.toFixed(3)} m)`);
