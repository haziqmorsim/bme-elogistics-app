// V1C·5 / V1C·6: the fit engine behind the 3D packing page (packing_fit.js) and the pages that use it.
// What must hold: nothing is ever drawn outside its package or inside another piece; a package with items of unknown
// size is never called empty; room is only claimed where something could really stand; a full bundle is not reported
// as a mistake. V1C·6 adds the packer's common sense: nothing in or on equipment, heavy below light, nothing floating,
// no boxes on round pipes, piles instead of thin layers — and room suggestions only where they are safe.
const fs=require('fs'),assert=require('assert');
const F=require(__dirname+'/../../web/packing_fit.js');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const EPS=1e-6;
const inside=(r)=>r.blocks.every(b=>b.at[0]>=-EPS&&b.at[1]>=-EPS&&b.at[2]>=-EPS&&b.at[0]+b.size[0]<=r.box.L+1e-4&&b.at[1]+b.size[1]<=r.box.H+1e-4&&b.at[2]+b.size[2]<=r.box.W+1e-4);
const overlap=(r)=>{const B=r.blocks;for(let i=0;i<B.length;i++)for(let j=i+1;j<B.length;j++){const a=B[i],b=B[j];
  if(a.at[0]<b.at[0]+b.size[0]-1e-5&&a.at[0]+a.size[0]>b.at[0]+1e-5&&a.at[1]<b.at[1]+b.size[1]-1e-5&&a.at[1]+a.size[1]>b.at[1]+1e-5&&a.at[2]<b.at[2]+b.size[2]-1e-5&&a.at[2]+a.size[2]>b.at[2]+1e-5)return true}return false};
// the block right under a block (its whole footprint lies on that block's top), or null when it stands on the floor
const under=(r,b)=>b.at[1]<1e-5?null:r.blocks.find(c=>c!==b&&Math.abs(c.at[1]+c.size[1]-b.at[1])<1e-4
  &&c.at[0]<=b.at[0]+1e-4&&c.at[0]+c.size[0]>=b.at[0]+b.size[0]-1e-4&&c.at[2]<=b.at[2]+1e-4&&c.at[2]+c.size[2]>=b.at[2]+b.size[2]-1e-4);
// every block stands on the floor or with its WHOLE footprint on the top of one block (nothing floats, nothing overhangs)
const supported=(r)=>r.blocks.every(b=>b.at[1]<1e-5||!!under(r,b));
const solid=(r)=>r.blocks.filter(b=>b.kind!=='bulk').every(b=>b.n===b.rows*b.cols*b.layers);
const placed=(r,line)=>r.blocks.filter(b=>b.line===line).reduce((t,b)=>t+b.n,0);
const L=(g,n,line)=>({g,n,line});

// ── bricks in a case: real size, counted, stacked from the floor
{const brick={k:'box',a:.215,b:.1,c:.065,what:'block',src:'desc'};
 const r=F.layout({L:1.18,W:1.16,H:1.51},[L(brick,650,0)]);
 ok(placed(r,0)===650&&!r.unplaced.length,'all 650 bricks placed');
 ok(inside(r)&&!overlap(r)&&supported(r)&&solid(r),'bricks: inside the case, no overlap, nothing floats, every block a full rectangle');
 ok(Math.abs(r.used-650*.215*.1*.065)<1e-6&&Math.abs(r.fill-r.used/(1.18*1.16*1.51))<1e-9,'fill is the real volume of the bricks');
 ok(r.complete&&r.reliable&&r.room.length&&r.room[0].floor&&r.room[0].vol>0.3,'every size known for certain → the free floor may be claimed');
 ok(F.capacity({L:1.18,W:1.16,H:1.51},brick)>=650,'capacity of the case');
 ok(r.blocks.reduce((t,b)=>t+F.pieces(b,5000).length,0)===650,'one drawn piece per brick');}
// ── an item of unknown size: never drawn, and the package is never called empty
{const r=F.layout({L:2,W:1,H:1},[L({k:'box',a:.5,b:.4,c:.3},4,0),L({k:'unknown'},3,1)]);
 ok(r.unknown.length===1&&r.unknown[0]===1&&placed(r,1)===0,'unknown line is not drawn');
 ok(!r.complete&&!r.reliable&&r.room.length===0,'no room is claimed while a line has no size');
 const e=F.layout({L:2,W:1,H:1},[L({k:'unknown'},3,0)]);
 ok(e.blocks.length===0&&e.room.length===0&&e.fill===null,'only unknown items: no fill figure, no room');}
// ── V1C·6: equipment is not a container — nothing inside a hollow shell, nothing on a crated unit
{const shell={k:'shell',d:1.766,l:1.746,t:.008,main:true,src:'est'};
 const r=F.layout({L:1.8,W:1.84,H:1.85},[L(shell,1,0),L({k:'unknown'},2,1)]);
 ok(r.asCrated&&r.room.length===0&&r.spaces.length===0,'the hollow of a chimney section is not room');
 const full=F.layout({L:1.8,W:1.84,H:1.85},[L(shell,1,0),L({k:'case',a:.87,b:.74,c:.77},1,1)]);
 ok(!full.blocks.some(b=>b.kind==='case')&&full.loose.includes(1),'a case is never drawn inside the shell');
 ok(/one piece of equipment/.test(F.hostBar({id:'G-47',ptype:'PACKAGE',desc:'MS CHIMNEY C/W'},r)),'…and the board is told why: one piece of equipment');
 const typed=F.layout({L:2,W:1.9,H:1.9},[L({k:'shell',d:1.8,l:1.5,t:.006,src:'desc'},1,0),L({k:'box',a:.3,b:.3,c:.3,src:'desc'},2,1)]);
 const sh=typed.blocks.find(b=>b.kind==='shell');
 ok(typed.blocks.filter(b=>b.kind==='box').every(b=>b.at[1]<1e-5&&(b.at[0]>=sh.at[0]+sh.size[0]-1e-5||b.at[2]>=sh.at[2]+sh.size[2]-1e-5)),'boxes stand on the floor beside a shell, never in it or on it');
 ok(typed.room.length===0&&/hollow shell/.test(F.hostBar({id:'X-1',ptype:'CASE',desc:'CHIMNEY PLATE'},typed)),'a package with a shell offers no room');
 ok(Math.abs(F.pieceVolume({k:'shell',d:1,l:2})-2)<1e-9,'a shell takes its whole envelope');
 const drum=F.layout({L:6.7,W:1.95,H:2.1},[L({k:'tube',d:1.872,l:6.499,src:'est',main:true},1,0),L({k:'unknown'},2,1),L({k:'bulk',v:17e-6},500,2),L({k:'box',a:.4,b:.3,c:.2},2,3)]);
 ok(drum.asCrated&&drum.fill===null&&drum.room.length===0,'a drum in its crate claims no room');
 ok(drum.blocks.length===1&&drum.loose.includes(2)&&drum.loose.includes(3)&&!drum.unplaced.length,'its bolts and loose parts travel with it: listed, not drawn, never "does not fit"');}
// ── small parts packed loose: a heap of cartons with their volume, standing in a corner
{const r=F.layout({L:1.2,W:1.0,H:.8},[L({k:'bulk',v:17e-6},12000,0),L({k:'bulk',v:5.8e-6},800,1)]);
 const lots=r.blocks.filter(b=>b.kind==='bulk'),v=lots.reduce((t,b)=>t+b.size[0]*b.size[1]*b.size[2],0);
 ok(lots.length===2&&Math.abs(v-(12000*17e-6+800*5.8e-6))<1e-6,'the heap is exactly as big as the parts');
 ok(lots.every(b=>Math.abs(b.size[1]-lots[0].size[1])<1e-9&&b.at[1]<1e-9)&&inside(r)&&!overlap(r),'one level heap on the floor, inside the case');
 ok(lots[0].size[1]>=.2&&lots.reduce((t,b)=>t+b.size[0],0)<1.2-1e-6,'a heap about as high as it is wide — not a film over the whole floor');
 ok(r.complete&&!r.reliable&&r.room.length&&r.room[0].floor,'the floor beside the heap is free — but volumes of small parts are estimates, so it is not "reliable"');
 const over=F.layout({L:.5,W:.5,H:.5},[L({k:'bulk',v:1e-3},200,0)]);
 ok(over.unplaced.length===1&&over.impossible,'more loose parts than the case holds: cannot fit');
 const top=F.layout({L:1,W:1,H:1},[L({k:'box',a:1,b:1,c:.3,what:'plate',src:'desc'},1,0),L({k:'bulk',v:1e-4},100,1),L({k:'box',a:.2,b:.2,c:.2,src:'desc'},1,2)]);
 const heap=top.blocks.find(b=>b.kind==='bulk');
 ok(heap&&!top.blocks.some(b=>b!==heap&&under(top,b)===heap),'nothing is put on top of loose parts');}
// ── a bundle of long pieces: built row by row, everything drawn
{const T=(d,q)=>({k:'tube',d,l:6}),B=(a,b,c)=>({k:'box',a,b,c}),M=(h,b,sec)=>({k:'beam',h,b,l:6,sec:sec||'L'});
 const lines=[[T(.0213),8],[T(.0334),10],[T(.0483),4],[T(.0889),2],[T(.1143),10],[T(.2191),6],[T(.0334),75],[T(.0422),75],[T(.0483),13],[T(.1683),3],
   [B(6,.1,.006),50],[B(6,.05,.006),90],[M(.05,.05),18],[M(.075,.075),6],[M(.1,.05,'C'),8],[M(.15,.075,'C'),8]].map(([g,q],i)=>L(g,q,i));
 const r=F.layout({L:6.1,W:1.1,H:1.27},lines);
 ok(r.bundle&&!r.unplaced.length,'the whole bundle is placed');
 ok(lines.every(l=>placed(r,l.line)===l.n),'every length of every size is drawn');
 ok(inside(r)&&!overlap(r),'bundle: inside the package, no overlap');
 const rowsY=[...new Set(r.blocks.map(b=>+b.at[1].toFixed(4)))];
 ok(rowsY.length>=3&&rowsY[0]===0,'rows lie on top of each other from the floor');
 ok(r.room.length===0&&/bundle of long pieces/.test(F.hostBar({id:'S-1',ptype:'CASE'},r))&&F.hostBar({id:'S-1',ptype:'CASE'},r,true)==='','the air above a bundle is not room; a case cannot go in, loose pieces may join');
 const beams=F.layout({L:3.29,W:.65,H:.85},[L({k:'beam',h:.457,b:.191,l:3.28,sec:'I'},2,0),L({k:'beam',h:.256,b:.146,l:3.28,sec:'I'},2,1),L({k:'beam',h:.15,b:.075,l:3.28,sec:'C'},6,2),
   L({k:'beam',h:.125,b:.065,l:1.0,sec:'C'},40,3),L({k:'beam',h:.125,b:.065,l:1.4,sec:'C'},30,4)]);
 ok(inside(beams)&&!overlap(beams),'steel sections: inside, no overlap');
 ok(beams.blocks.some(b=>b.line===3&&b.nx===3),'short pieces go end to end along the package');
 ok(!beams.impossible&&(beams.unplaced.length===0||beams.tight),'sections that nest are a tight bundle, never a misfit');}
// ── what really cannot fit is said plainly
{const r=F.layout({L:1,W:1,H:1},[L({k:'box',a:.6,b:.6,c:.6},3,0)]);
 ok(r.unplaced.length===1&&r.unplaced[0].n===2&&!r.tight,'two of three rigid boxes do not fit — a misfit, not a "tight bundle"');
 const long=F.layout({L:2,W:1,H:1},[L({k:'tube',d:.1,l:3},1,0)]);
 ok(long.impossible&&long.unplaced.length===1,'a piece longer than the package');}
// ── bent boiler tubes: the frame is their envelope
{const r=F.layout({L:7.93,W:.9,H:.85},[L({k:'tube',d:.0508,l:7.88,bent:true},36,0),L({k:'tube',d:.0508,l:7.88,bent:true},36,1)]);
 ok(r.bent&&r.bent.tubes.length===72&&r.room.length===0&&r.used===null,'72 tubes drawn, no free space counted');
 ok(r.bent.tubes.every(t=>t.path.every(p=>p[0]>=0&&p[0]<=7.93&&p[1]>=0&&p[1]<=.85&&p[2]>=0&&p[2]<=.9)),'every tube stays inside the frame');
 ok(/bent tubes/.test(F.hostBar({id:'T-1',ptype:'CRATE'},r))&&/bent tubes/.test(F.hostBar({id:'T-1',ptype:'CRATE'},r,true)),'nothing else is packed into a frame of bent tubes');}
// ── V1C·6: piles, not thin layers — flanges, tins, plates
{const r=F.layout({L:1,W:1,H:.5},[L({k:'tube',d:.254,l:.0318,stand:true,what:'flange',src:'nominal'},36,0)]);
 ok(placed(r,0)===36&&r.blocks.every(b=>b.axis==='y'),'flanges lie flat, one on another');
 const foot=r.blocks.filter(b=>b.at[1]<1e-9).reduce((t,b)=>t+b.size[0]*b.size[2],0);
 ok(foot<=4*.254*.254+1e-6&&r.blocks.some(b=>b.layers>=9),'36 flanges make a few piles, not one layer over the whole floor');
 ok(supported(r)&&solid(r)&&!overlap(r),'piles: nothing floats, full rectangles');
 const pl=F.layout({L:2.6,W:1.4,H:.6},[L({k:'box',a:2.4,b:1.2,c:.006,what:'plate',src:'desc'},10,0)]);
 ok(pl.blocks.length===1&&pl.blocks[0].layers===10&&Math.abs(pl.blocks[0].size[1]-.06)<1e-9,'ten plates lie flat in one stack');
 const tall=F.layout({L:.3,W:.3,H:1.3},[L({k:'box',a:1.2,b:.25,c:.25,src:'desc'},1,0)]);
 ok(tall.blocks.length===1&&tall.blocks[0].upright&&Math.abs(tall.blocks[0].size[1]-1.2)<1e-9,'a piece stands on end only when it fits no other way — and the block says so');
 const lie=F.layout({L:1.3,W:.3,H:1.3},[L({k:'box',a:1.2,b:.25,c:.25,src:'desc'},1,0)]);
 ok(!lie.blocks[0].upright&&Math.abs(lie.blocks[0].size[1]-.25)<1e-9,'where it can lie down, it lies down');}
// ── V1C·6: heavy and rigid below, light above; bags and wool carry only bags and wool; no boxes on round pipes
{ok(F.load({k:'beam'})===3&&F.load({k:'box',what:'block'})===3&&F.load({k:'box'})===2&&F.load({k:'box',soft:true})===1&&F.load({k:'bulk',v:1})===1&&F.load({k:'tube',what:'pipe insulation'})===1,'load classes: steel and masonry 3, boxed goods 2, soft and loose 1');
 const plate={k:'box',a:1,b:1,c:.05,what:'plate',src:'desc'},bag={k:'box',a:.6,b:.4,c:.1,soft:true,src:'est'},box={k:'box',a:.5,b:.5,c:.3,src:'desc'};
 const r=F.layout({L:1,W:1,H:1},[L(bag,6,0),L(plate,4,1),L(box,2,2)]);
 ok(!r.unplaced.length&&supported(r)&&!overlap(r)&&inside(r),'plates, boxes and bags all placed, nothing floating');
 const yOf=line=>Math.min(...r.blocks.filter(b=>b.line===line).map(b=>b.at[1]));
 ok(yOf(1)<1e-9&&yOf(2)>=.2-1e-9&&yOf(0)>=.2-1e-9,'the steel plates take the floor; boxes and bags go on top');
 ok(r.blocks.every(b=>{const u=under(r,b);return !u||F.load(b.g)<=F.load(u.g)}),'nothing rests on something lighter than itself');
 ok(!r.blocks.some(b=>{const u=under(r,b);return u&&u.g.soft&&!b.g.soft}),'nothing rigid stands on bags');
 ok(F.mayRest(box,{axis:'x',stable:true},F.topOf({g:{k:'tube',d:.1,l:2},axis:'x'}),false)===false,'a box may not stand on pipes lying down');
 ok(F.mayRest({k:'tube',d:.05,l:2},{axis:'x',stable:true},F.topOf({g:{k:'tube',d:.1,l:2},axis:'x'}),false)===true&&F.mayRest({k:'tube',d:.05,l:2},{axis:'z',stable:true},F.topOf({g:{k:'tube',d:.1,l:2},axis:'x'}),false)===false,'pipes lie on pipes only the same way round');
 ok(F.mayRest(bag,{axis:'x',stable:true},F.topOf({g:{k:'tube',d:.1,l:2},axis:'x'}),false)===true&&F.topOf({g:{k:'shell',d:1,l:1},axis:'x'})===null&&F.topOf({g:{k:'box',a:1,b:1,c:1,main:true},axis:'x'})===null,'light goods may lie on pipes; a shell and a crated unit carry nothing');
 // a tight crate: pipes over the whole floor, boxes have nowhere else to go → stacked on battens and marked "snug"
 const snug=F.layout({L:2,W:.2,H:.6},[L({k:'tube',d:.1,l:2,src:'desc'},4,0),L({k:'box',a:.4,b:.2,c:.2,src:'desc'},2,1)]);
 ok(!snug.unplaced.length&&snug.snug&&snug.blocks.filter(b=>b.line===1).every(b=>b.relaxed&&b.at[1]>=.2-1e-9)&&!snug.reliable,'a tight crate is drawn as a tight crate, and says so');
 const noCase=F.layout({L:2,W:.2,H:.6},[L({k:'tube',d:.1,l:2,src:'desc'},4,0),L({k:'case',a:.4,b:.2,c:.2},1,1)]);
 ok(noCase.unplaced.length===1&&noCase.unplaced[0].line===1&&!noCase.tight,'…but a whole case is never squeezed in: it needs real room');}
// ── V1C·6: soft goods settle into the gaps — bales and bags that fit by volume are never a misfit
{const bale={k:'box',a:1.2,b:.6,c:.4,bale:true,what:'bale of 8 slabs',hsrc:'est',src:'desc'};
 const r=F.layout({L:2.16,W:1.32,H:1.65},[L(bale,16,0)]);
 ok(placed(r,0)<16&&!r.unplaced.length&&r.settled&&r.settled[0].n===16-placed(r,0)&&r.complete&&!r.reliable,'16 bales fit by volume: the ones not drawn are counted, not reported');
 ok(Math.abs(r.used-16*1.2*.6*.4)<1e-6,'…and their volume is in the fill');
 const tooMany=F.layout({L:2.16,W:1.32,H:1.65},[L(bale,20,0)]);
 ok(tooMany.unplaced.length===1&&!tooMany.settled,'more bales than the crate has volume for is still a misfit');}
// ── V1C·6: room suggestions only where they are safe
{const brick={k:'box',a:.23,b:.114,c:.075,what:'block',src:'desc'};
 const host={idx:0,id:'R-7',L:1.6,W:1.2,H:1.1,n:1,kg:1400,cbm:1.6*1.2*1.1,pickup:'YARD A',sec:'REFRACTORY',ptype:'CASE',layout:F.layout({L:1.6,W:1.2,H:1.1},[L(brick,336,0)])};
 ok(host.layout.reliable&&host.layout.room.some(s=>s.floor),'the host: a case of bricks with free floor');
 const mk=(idx,id,l,w,h,kg,pickup,sec,ptype)=>({idx,id,L:l,W:w,H:h,n:1,kg,cbm:l*w*h,pickup,sec,ptype,layout:F.layout({L:l,W:w,H:h},[L({k:'unknown'},1,0)])});
 const P=[host,mk(1,'R-9',.5,.5,.6,150,'YARD A','REFRACTORY','CASE'),mk(2,'B-1',.5,.5,.6,150,'YARD B','REFRACTORY','CASE'),mk(3,'R-11',.5,.5,.6,2500,'YARD A','REFRACTORY','CASE'),
   mk(4,'R-12',1.5,1.5,1.5,100,'YARD A','REFRACTORY','CASE'),mk(5,'P-1',.5,.5,.6,90,'YARD A','PAINT & CHEMICALS','CASE'),mk(6,'R-13',.5,.5,.6,90,'YARD A','REFRACTORY','PACKAGE'),mk(7,'R-14',.4,.4,.5,90,'YARD A','REFRACTORY','CRATE')];
 const S=F.nestPlan(P,{maxGuest:2.6});
 ok(S.length===1&&S[0].host===0&&S[0].where==='on the floor','one suggestion: the free floor of the brick case');
 ok(S[0].guests.includes(1)&&S[0].guests.includes(7),'small cases of the same goods from the same pick-up point go in');
 ok(!S[0].guests.includes(2),'never a case from another pick-up point');
 ok(!S[0].guests.includes(3),'never a case heavier than the limit');
 ok(!S[0].guests.includes(4),'never a case that does not fit');
 ok(!S[0].guests.includes(5),'never other goods: paint is not packed with bricks');
 ok(!S[0].guests.includes(6),'never something shipped bare');
 ok(Math.abs(S[0].save-(.5*.5*.6+.4*.4*.5))<1e-6&&S[0].pkgs===2,'saving = the volume of the cases that disappear');
 ok(S[0].at.every(a=>Math.abs(a.at[1])<1e-9),'the guests stand on the floor, side by side');
 const un=Object.assign({},host,{layout:F.layout({L:1.6,W:1.2,H:1.1},[L(brick,336,0),L({k:'unknown'},1,1)])});
 ok(F.nestPlan([un,P[1]],{}).length===0,'a package with a line of unknown size is never offered as room');
 const est=Object.assign({},host,{layout:F.layout({L:1.6,W:1.2,H:1.1},[L({k:'box',a:.6,b:.4,c:.1,soft:true,src:'est'},20,0)])});
 ok(est.layout.complete&&!est.layout.reliable&&F.nestPlan([est,P[1]],{}).length===0,'…nor one whose sizes are estimates');
 const bare=Object.assign({},host,{ptype:'PACKAGE'});
 ok(F.nestPlan([bare,P[1]],{}).length===0&&/shipped bare/.test(F.hostBar(bare,bare.layout)),'…nor something that is not a case');
 const shell={k:'shell',d:1.766,l:1.746,t:.008,main:true,src:'est'};
 const chim={idx:0,id:'G-47',L:1.8,W:1.85,H:1.84,n:1,kg:940,cbm:6.13,pickup:'YARD A',sec:'CHIMNEY',ptype:'PACKAGE',layout:F.layout({L:1.8,W:1.85,H:1.84},[L(shell,1,0)])};
 ok(F.nestPlan([chim,mk(1,'G-30',.91,.91,1.16,372,'YARD A','PAINT & CHEMICALS','CASE'),mk(2,'G-29',.87,.74,.77,176,'YARD A','CHIMNEY','CASE')],{}).length===0,'a case of paint is never sent into a chimney section');}
// ── the pages load and expose what the Packing List page calls
{global.window={};global.document={};
 require(__dirname+'/../../web/packing_board.js');require(__dirname+'/../../web/packing_3d.js');
 ok(['sync','pause','focus','state'].every(k=>typeof window.BMPackBoard[k]==='function'),'board API');
 ok(typeof window.BMPack3D.create==='function'&&window.BMPackBoard.state()===null,'viewer API; no state before a list is opened');
 const v=fs.readFileSync(__dirname+'/../../web/packing_3d.js','utf8'),b=fs.readFileSync(__dirname+'/../../web/packing_board.js','utf8');
 ok(/1\.75 m/.test(v)&&/G\.box\(L,H,W\)/.test(v)&&/lay\.room/.test(v)&&/free floor/.test(v),'viewer: package at its exact L × W × H, a 1.75 m figure, only the free floor is shown as room');
 ok(/r\.unknown\.length/.test(b)&&/not checked/.test(b),'board warns when room cannot be checked');
 ok(/hostBar\(b,layoutOf\(h\)\)/.test(b)&&/hostBar\(b,layoutOf\(to\),true\)/.test(b),'the board asks the engine before anything is moved into a package');
 ok(!/hollow inside/.test(b)&&!/is hollow/.test(b)&&!/Confirm the hollow/.test(b),'the board no longer offers the hollow of equipment as room');
 ok(!/innerHTML\s*=\s*[^`'"]*\$\{(?!esc\()[a-z.]*desc/.test(b),'descriptions are escaped');}
console.log(`V1C5 JS TESTS: ${n} passed, 0 failed`);
