// 1D09: the load plan is safe and tight — nothing crushed, nothing sticking out of what it stands on, the weight over the middle of the
// deck, several packages side by side on a big lid; fragile items inside a package carry nothing (synthetic packages only)
const path=require('path');const ROOT=path.join(__dirname,'..','..');global.window=global;
require(path.join(ROOT,'web/packing_lorry.js'));const P=window.BMPackLorry;const F=require(path.join(ROOT,'web/packing_fit.js'));window.BMPackFit=F;
let PS=0,FF=0;const check=(n,ok,i='')=>{ok?PS++:(FF++,console.log('FAIL',n,'<-',String(typeof i==='string'?i:JSON.stringify(i)).slice(0,400)))};
const box=(id,L,W,H,kg,o)=>Object.assign({i:0,k:0,n:1,id,label:id,pid:id,L:Math.max(L,W),W:Math.min(L,W),H,kg,ptype:'CRATE',desc:'EXAMPLE SPARES',sec:'EXAMPLE SPARES'},o||{});
const V=P.vehicle(P.FLEET.find(t=>t.id==='r24')),ruled=bx=>bx.map(b=>Object.assign({rule:P.classify(b).rule},b));

// ── side by side on one lid
let st=P.stacksFor(ruled([box('A',2.4,1.2,.6,2400),box('B',1.1,1.1,.6,500),box('C',1.1,1.1,.6,480)]),V);
check('two crates side by side on a long one',st.length===1&&st[0].boxes.length===3&&st[0].at[1].on===0&&st[0].at[2].on===0,st.map(s=>s.at));
// ── nothing crushed
st=P.stacksFor(ruled([box('A',2.4,2.0,.6,3000,{ptype:'PLYWOOD CASE'}),box('B',.8,.8,.5,700)]),V);
check('a small heavy crate does not go on a plywood lid that takes 600 kg on a square metre',st.length===2,st.map(s=>s.boxes.map(b=>b.id)));
st=P.stacksFor(ruled([box('A',2.4,2.0,.6,3000),box('B',.8,.8,.5,700)]),V);
check('… on a timber crate it does',st.length===1);
st=P.stacksFor(ruled([box('A',2.4,1.2,.6,900),box('B',1.1,1.1,.5,500),box('C',1.1,1.1,.5,480)]),V);
check('all that stands on a package is never more than its own weight',st.every(s=>s.boxes.slice(1).reduce((a,b)=>a+b.kg,0)<=s.boxes[0].kg),st.map(s=>s.boxes.map(b=>b.kg)));
st=P.stacksFor(ruled([box('A',3.0,1.2,.5,3000),box('B',1.1,1.1,.5,1200),box('C',.9,.9,.5,160)]),V);
check('the weight of a stack stays over the middle third of its base',st.every(s=>Math.abs(s.cx-s.L/2)<=s.L/6+1e-6&&Math.abs(s.cy-s.W/2)<=s.W/6+1e-6),st.map(s=>[s.cx,s.cy]));

// ── a whole plan, checked from its plain numbers
let seed=21;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const K=[['CRATE','SPARES',[1.2,2.4],[.8,1.4],[.5,1.2],[300,1800]],['CASE','VALVES',[.8,1.6],[.6,1.0],[.5,1.1],[80,900]],['BUNDLE','BOILER TUBES',[6,11.5],[.6,1.1],[.4,.7],[1200,3500]],['','DUCT SECTION',[2.5,4.5],[1.2,1.8],[1.2,1.9],[400,900]],['PALLET','FIRE BRICKS',[1.1,1.2],[1.0,1.1],[.7,1.1],[900,1500]]];
const bx=[];for(let i=0;i<60;i++){const k=K[Math.floor(rnd()*K.length)],r=a=>+(a[0]+rnd()*(a[1]-a[0])).toFixed(2);bx.push(box('Z'+i,r(k[2]),r(k[3]),r(k[4]),Math.round(r(k[5])),{i,ptype:k[0],desc:k[1],sec:k[1]}))}
const per=b=>b.rule==='like'&&b.like!=='tube'?5000:/CASE|BOX|CARTON/.test(b.ptype)&&!/CRATE/.test(b.ptype)?600:1500;
function faults(R){const out=[];for(const l of R.lorries){const V=l.V,at=[];
  for(const s of l.stacks)s.boxes.forEach((b,k)=>{const a=s.at[k];at.push({b,x:s.x+a.x,y:s.y+a.y,z:a.z,l:a.l,w:a.w,on:a.on<0?null:s.boxes[a.on]})});const by=new Map(at.map(p=>[p.b,p]));
  const above=b=>at.filter(p=>p.on===b).reduce((s,p)=>s+p.b.kg+above(p.b),0);
  at.forEach((p,i)=>{if(p.x<-.02||p.x+p.l>V.deckL+.02||p.y<-.02||p.y+p.w>Math.max(V.deckW,V.permitW||0)+.02)out.push('off the deck '+p.b.id);
    for(const q of at.slice(0,i))if(p.x+p.l>q.x+1e-4&&q.x+q.l>p.x+1e-4&&p.y+p.w>q.y+1e-4&&q.y+q.w>p.y+1e-4&&p.z+p.b.H>q.z+1e-4&&q.z+q.b.H>p.z+1e-4)out.push('two in one place '+p.b.id+' '+q.b.id);
    if(p.on){const o=by.get(p.on);if(p.x<o.x-.02||p.x+p.l>o.x+o.l+.02||p.y<o.y-.02||p.y+p.w>o.y+o.w+.02)out.push('sticks out '+p.b.id);if(p.b.kg+above(p.b)>per(p.on)*p.l*p.w+1e-6)out.push('goes through the lid '+p.b.id)}
    const a=above(p.b);if(a>(p.b.rule==='like'&&p.b.like!=='tube'?2:1)*p.b.kg+1e-6||a>per(p.b)*p.b.L*p.b.W+1e-6)out.push('crushed '+p.b.id)});
  const W=at.reduce((s,p)=>s+p.b.kg,0),cy=at.reduce((s,p)=>s+p.b.kg*(p.y+p.w/2),0)/W,cx=at.reduce((s,p)=>s+p.b.kg*(p.x+p.l/2),0)/W;
  if(!(V.permitW>V.deckW)&&W>.25*V.payMax&&Math.abs(cy-V.deckW/2)>.1*V.deckW+1e-6)out.push('on one side '+l.no);
  if(V.kind==='container'&&Math.abs(cx/V.deckL-.5)>.1+1e-6)out.push('more than 60 % in one half '+l.no);
  if(V.kind!=='container'&&P.axleLoads(V,at.map(p=>({x:p.x+p.l/2,kg:p.b.kg}))).axles.some(a=>a.kg>a.limit+2))out.push('axle '+l.no)}return out}
for(const [n,F2] of [['lorries',null],['containers',P.CONTAINERS]]){const R=P.optimize(bx,F2,{ms:1200});
  check(n+': every package once',R.lorries.reduce((s,l)=>s+l.boxes.length,0)+R.left.length===bx.length);
  check(n+': no fault anywhere',!faults(R).length,faults(R));
  const X=P.fixed(bx,F2,R.lorries.map(P.groupOf));check(n+': the plan, kept as which package stands on which, is worked out again the same',X.ok&&X.lorries.length===R.lorries.length&&!faults(X).length,X.why);
  check(n+': loaded from the front, what is below before what stands on it',R.lorries.every(l=>{const seen=new Set();return P.loadOrder(l).every(s=>{const ok=!s.on||seen.has(s.on);seen.add(s.b);return ok})}));
  check(n+': the 3D picture shows the places of the plan',R.lorries.every(l=>P.plan3d(l).plan.placed.length===l.boxes.length))}
// the weight along and across
let r=P.arrange(P.vehicle(P.CONTAINERS[1]),[...Array(5)].map((_,k)=>P.stacksFor(ruled([box('H'+k,2.2,1.1,1,k<2?6000:900)]),V)[0]));
check('two heavy crates and three light ones in a 40ft: not all the weight at one end or on one side',r.ok&&r.cog/12.032>=.4-1e-6&&r.cog/12.032<=.6+1e-6&&r.side<=.1*2.352+1e-6,[r.ok,r.cog,r.side,r.why]);
r=P.optimize([box('M',1.8,1.6,1.8,12000,{ptype:'CRATE',desc:'EXAMPLE PRESS'})],P.CONTAINERS.filter(c=>c.id==='c40'),{ms:300});
check('a heavy, short piece in a container: beams under it',r.lorries.length===1&&r.lorries[0].beams.length===1,r.lorries.map(l=>l.beams));

// ── inside a package: glass and gauges on top of the rest, nothing on them
check('fragile by its description',['SIGHT GLASS 12"','PRESSURE GAUGE 0-10 BAR','LED LAMP 20W','TEMPERATURE TRANSMITTER'].every(F.fragile)&&!['GLASS WOOL 50MM','STEEL PLATE','VALVE 2"'].some(F.fragile));
const g=(a,b,c)=>({k:'box',a,b,c});
const lay=F.layout({L:1,W:1,H:1},[{line:0,g:F.shapeOf(g(1,1,.3),'SIGHT GLASS'),n:1},{line:1,g:F.shapeOf(g(1,1,.3),'STEEL FLANGE BLOCK'),n:2}]);
const gl=lay.blocks.find(b=>b.line===0);check('the glass lies on the steel, not under it',!!gl&&lay.blocks.filter(b=>b.line===1).every(b=>b.at[1]+b.size[1]<=gl.at[1]+1e-6),lay.blocks.map(b=>[b.line,b.at]));
console.log(`1D09 PACKING: ${PS} passed, ${FF} failed`);process.exit(FF?1:0);
