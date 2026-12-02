/* BoilerMech V1C·12 — bm_terrain.js: land as terrain for the Insights map.

   The coastlines of bm_geo.js are drawn into a mask, softened and turned into a height field: a shelf under the sea
   that deepens away from the coast, beaches, lowlands, and the real mountain ranges of the map (Titiwangsa, Crocker
   with Kinabalu, Borneo's central highlands, Barisan, the volcanoes of Java …; on the world view the Himalaya and
   Tibet, the Andes, the Rockies, the Alps …). A little fractal noise breaks the straight polygon edges into a natural
   coast. Colours follow height (seabed → shallow water → beach → lowland → hills → rock) and the light gives the relief.
   A see-through sea surface with a soft sun reflection lies over it, so the shallow water along every coast shows
   lighter. The data on the map does not change: pillars, routes and the heat glow sit on top as before.

   BMTerrain.build(eng, {polys, proj, inv, bounds:[west,south,east,north], cell, theme:'dark'|'light', view:'my'|'world'})
     -> {meshes:[land, sea], heightAt(x, z)}   (heightAt in scene units, 0 = sea level) */
(function(){
'use strict';
const PALETTE={
  dark:[[-1,'#081422'],[-.28,'#0c2236'],[-.08,'#164a5c'],[0,'#2d6b6e'],[.24,'#62705c'],[.32,'#2f4a3b'],[.55,'#3e5340'],[.85,'#55573f'],[1.25,'#6f6a58'],[1.8,'#a7a294']],
  light:[[-1,'#8eaac0'],[-.28,'#9dbdd0'],[-.08,'#a9d0d8'],[0,'#bfe0de'],[.24,'#d9cfae'],[.32,'#a9bf98'],[.55,'#9cb187'],[.85,'#a7a57f'],[1.25,'#a39478'],[1.8,'#e4dfd5']]};
const SEA={dark:{deep:'#06121f',shallow:'#0f2c40',skyC:'#3d5d7a',opacity:.8},light:{deep:'#9db8cb',shallow:'#c3dbe7',skyC:'#eef5fa',opacity:.72}};
// mountain ranges: polyline in lon/lat, height, half-width in degrees
const RANGES={
  my:[[[[101.0,6.4],[101.35,5.4],[101.55,4.5],[101.75,3.6],[102.05,3.0],[102.3,2.55]],.95,.32],
      [[[102.15,5.1],[102.45,4.65],[102.7,4.3]],.8,.26],
      [[[115.55,4.55],[115.95,5.15],[116.25,5.7],[116.6,6.3]],.95,.24],[[[116.55,6.07]],1.55,.13],
      [[[113.1,0.7],[114.2,1.4],[114.9,2.2],[115.35,3.1],[115.6,3.9],[115.75,4.35]],1.0,.45],
      [[[110.8,-0.55],[111.8,-0.4],[112.7,-0.35],[113.6,-0.55]],.7,.45],[[[115.25,-3.6],[115.55,-2.9],[115.8,-2.2]],.55,.22],
      [[[95.5,4.9],[96.6,4.1],[97.6,3.1],[98.6,2.1],[99.5,0.7],[100.5,-0.5],[101.5,-1.9],[102.8,-3.5],[104.2,-5.1]],1.15,.3],
      [[[105.9,-6.75],[107.6,-7.05],[109.4,-7.3],[111.3,-7.6],[112.9,-7.85],[114.2,-8.0]],.85,.22],
      [[[98.7,13.8],[99.2,12.0],[99.05,10.2],[98.85,8.6]],.75,.3],
      [[[119.9,-1.2],[120.6,-2.3],[121.3,-3.1]],.85,.3],[[[117.35,8.45],[118.1,9.15],[118.7,9.9]],.5,.18],
      [[[103.2,12.0],[104.0,11.6]],.55,.35],[[[124.2,8.0],[125.2,7.4]],.8,.35]],
  world:[[[[73,36],[80,33],[85,28.6],[92,27.8],[97,28]],1.9,1.8],[[[80,34.5],[88,33.5],[95,33]],.9,3.6],[[[88,48],[96,46]],.9,2.5],
      [[[-77,9],[-78.5,-2],[-75,-12],[-69,-20],[-69.5,-30],[-70.5,-40],[-72.5,-50]],1.7,2.2],
      [[[-125,57],[-116,49],[-110,43],[-106,37],[-106,31]],1.1,3.4],[[[-121,40],[-119,36]],.6,1.2],
      [[[6,45.8],[10,46.6],[14,47]],.9,1.1],[[[40,43],[47,41.5]],.8,1.2],[[[46,36],[52,32],[57,28]],.65,1.6],
      [[[-7,31],[0,33.5],[8,35.5]],.55,1.3],[[[38.5,12],[39,8],[37,0],[36,-5]],.75,2.6],[[[59.5,50],[59.5,60],[61,66]],.4,1.6],
      [[[7,60],[12,63],[17,68]],.5,1.8],[[[146,-17],[150,-28],[147,-37]],.45,2],[[[-42,72],[-40,66]],1.1,6],
      [[[139,36],[141,39]],.6,1.2],[[[101,26],[100,20]],.6,2],[[[69,38],[73,40],[80,42]],.9,2.2],[[[-3,42.8],[2,42.6]],.5,1],[[[29,-3],[30,-8]],.5,1.6]]};
const sm=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)};
function rgb(c){const n=parseInt(c.slice(1),16);return[((n>>16)&255)/255,((n>>8)&255)/255,(n&255)/255]}
function hash2(i,j){let h=Math.imul(i,374761393)+Math.imul(j,668265263)|0;h=Math.imul(h^(h>>>13),1274126177);h^=h>>>16;return(h>>>0)/4294967295}
function vnoise(x,y){const i=Math.floor(x),j=Math.floor(y),fx=x-i,fy=y-j,ux=fx*fx*(3-2*fx),uy=fy*fy*(3-2*fy);
  const a=hash2(i,j),b=hash2(i+1,j),c=hash2(i,j+1),d=hash2(i+1,j+1);return a+(b-a)*ux+(c-a)*uy+(a-b-c+d)*ux*uy}
function fbm(x,y,o){let s=0,a=.5,f=1,n=0;for(let k=0;k<o;k++){s+=a*vnoise(x*f+k*17.3,y*f-k*9.1);n+=a;f*=2.03;a*=.5}return s/n}
function chaikin(pts,it){let p=pts;for(let k=0;k<it;k++){const q=[];for(let i=0;i<p.length;i++){const a=p[i],b=p[(i+1)%p.length];q.push([a[0]*.75+b[0]*.25,a[1]*.75+b[1]*.25],[a[0]*.25+b[0]*.75,a[1]*.25+b[1]*.75])}p=q}return p}
// a separable box blur run twice (close to a Gaussian)
function blur(src,w,h,r,passes){let a=Float32Array.from(src),b=new Float32Array(src.length);const n=2*r+1;
  for(let p=0;p<passes;p++){
    for(let y=0;y<h;y++){let s=0;const o=y*w;for(let x=-r;x<=r;x++)s+=a[o+Math.max(0,Math.min(w-1,x))];for(let x=0;x<w;x++){b[o+x]=s/n;s+=a[o+Math.min(w-1,x+r+1)]-a[o+Math.max(0,x-r)]}}
    for(let x=0;x<w;x++){let s=0;for(let y=-r;y<=r;y++)s+=b[Math.max(0,Math.min(h-1,y))*w+x];for(let y=0;y<h;y++){a[y*w+x]=s/n;s+=b[Math.min(h-1,y+r+1)*w+x]-b[Math.max(0,y-r)*w+x]}}}
  return a}
function segD2(px,py,a,b){const dx=b[0]-a[0],dy=b[1]-a[1],l=dx*dx+dy*dy;let t=l?((px-a[0])*dx+(py-a[1])*dy)/l:0;t=Math.max(0,Math.min(1,t));const x=a[0]+dx*t-px,y=a[1]+dy*t-py;return x*x+y*y}
// ranges add up softly (no crease where two meet), capped a little above the highest one
function ridgeAt(R,lon,lat){let h=0,top=0;for(const [line,ht,w] of R){top=Math.max(top,ht);let d2=Infinity;if(line.length===1){const x=line[0][0]-lon,y=line[0][1]-lat;d2=x*x+y*y}else for(let i=0;i<line.length-1;i++)d2=Math.min(d2,segD2(lon,lat,line[i],line[i+1]));
    if(d2<w*w*9)h+=ht*Math.exp(-d2/(2*w*w))}const cap=top*1.1;return h>cap*.7?cap*.7+(cap*.3)*Math.tanh((h-cap*.7)/(cap*.3)):h}

function build(eng,o){
  const B3=window.BM3D,theme=o.theme==='light'?'light':'dark',world=o.view==='world';
  const [w0,s0,e0,n0]=o.bounds,tl=o.proj(w0,n0),br=o.proj(e0,s0),mg=o.margin==null?(world?2:5):o.margin;
  const x0=tl[0]-mg,z0=tl[1]-mg,x1=br[0]+mg,z1=br[1]+mg,cell=o.cell||(world?.5:.36);
  const gw=Math.ceil((x1-x0)/cell)+1,gh=Math.ceil((z1-z0)/cell)+1,N=gw*gh;
  // 1. the land mask, polygons softened first
  const cv=document.createElement('canvas');cv.width=gw;cv.height=gh;const g=cv.getContext('2d');g.fillStyle='#000';g.fillRect(0,0,gw,gh);g.fillStyle='#fff';
  for(const p of o.polys){const pts=chaikin(p.pts,2);g.beginPath();pts.forEach((q,i)=>{const r=o.proj(q[0],q[1]);const px=(r[0]-x0)/cell+.5,py=(r[1]-z0)/cell+.5;i?g.lineTo(px,py):g.moveTo(px,py)});g.closePath();g.fill()}
  const img=g.getImageData(0,0,gw,gh).data,M=new Float32Array(N);for(let i=0;i<N;i++)M[i]=img[i*4]/255;
  const near=blur(M,gw,gh,world?1:1,2),mid=blur(M,gw,gh,world?3:6,2),far=blur(M,gw,gh,world?7:14,2);
  // 2. heights
  const R=RANGES[world?'world':'my'],H=new Float32Array(N),rough=world?.16:.2,coast=world?.24:.3,K=world?1.1:1;
  for(let j=0;j<gh;j++)for(let i=0;i<gw;i++){const k=j*gw+i,x=x0+i*cell,z=z0+j*cell,ll=o.inv(x,z);
    const n1=fbm(x*(world?.35:.22),z*(world?.35:.22),4),mk=near[k]+(n1-.5)*rough*(1-Math.abs(near[k]-.5)*1.2);
    const land=sm(.44,.56,mk),inl=sm(.5,.95,far[k]),shelf=sm(.02,.5,mid[k]);
    const sea=-.04-(1-shelf)*.3-(1-near[k])*.05;
    let hl=coast+.05*inl;
    if(land>0){const rid=ridgeAt(R,ll[0],ll[1])*K,hills=Math.max(0,fbm(x*(world?.11:.075)+31,z*(world?.11:.075)-17,5)-.42)*(world?.9:.75);
      hl+=(rid*(.3+.7*inl)+hills*inl)*(.85+.3*fbm(x*.6,z*.6,2))}
    H[k]=sea+(hl-sea)*land}
  // 3. the mesh: positions, normals from the slopes, colours from the height
  const P=new Float32Array(N*3),Nn=new Float32Array(N*3),C=new Float32Array(N*4),pal=PALETTE[theme].map(([h,c])=>[h,rgb(c)]);
  const at=(i,j)=>H[Math.max(0,Math.min(gh-1,j))*gw+Math.max(0,Math.min(gw-1,i))];
  for(let j=0;j<gh;j++)for(let i=0;i<gw;i++){const k=j*gw+i,h=H[k];P[k*3]=x0+i*cell;P[k*3+1]=h;P[k*3+2]=z0+j*cell;
    const dx=(at(i+1,j)-at(i-1,j))/(2*cell)*1.6,dz=(at(i,j+1)-at(i,j-1))/(2*cell)*1.6,l=Math.hypot(dx,1,dz);Nn[k*3]=-dx/l;Nn[k*3+1]=1/l;Nn[k*3+2]=-dz/l;
    let a=pal[0],b=pal[pal.length-1];for(let q=0;q<pal.length-1;q++)if(h>=pal[q][0]&&h<=pal[q+1][0]){a=pal[q];b=pal[q+1];break}
    const t=b[0]>a[0]?Math.max(0,Math.min(1,(h-a[0])/(b[0]-a[0]))):0,v=h>.3?.86+.26*fbm(P[k*3]*.5+5,P[k*3+2]*.5,3):.95+.1*fbm(P[k*3]*.9,P[k*3+2]*.9,2);
    for(let c=0;c<3;c++)C[k*4+c]=(a[1][c]+(b[1][c]-a[1][c])*t)*v;C[k*4+3]=0}
  const I=[];for(let j=0;j<gh-1;j++)for(let i=0;i<gw-1;i++){const a=j*gw+i,b=a+1,c=a+gw,d=c+1;
    if(Math.max(H[a],H[b],H[c],H[d])<-.3)continue;I.push(a,c,b,b,c,d)}
  const land=eng.mesh(B3.geo.raw(P,Nn,I,{col:C}),{type:'std',color:theme==='light'?'#d2d2d2':'#ffffff',spec:.06,rough:.92,metal:0,detail:0,rim:theme==='light'?.02:.08,noBloom:true});land.order=-9;
  const S=SEA[theme],sea=eng.mesh(B3.geo.plane(4000,4000,1,1),{type:'water',deep:S.deep,shallow:S.shallow,skyC:S.skyC,amp:0,spec:theme==='light'?.25:.5,glitter:theme==='light'?.15:.35,opacity:S.opacity,blend:'alpha',depthWrite:false});
  sea.position=[0,0,0];sea.order=-8;
  const heightAt=(x,z)=>{const fi=(x-x0)/cell,fj=(z-z0)/cell,i=Math.floor(fi),j=Math.floor(fj),u=fi-i,v=fj-j;
    const a=at(i,j),b=at(i+1,j),c=at(i,j+1),d=at(i+1,j+1);return Math.max(0,a*(1-u)*(1-v)+b*u*(1-v)+c*(1-u)*v+d*u*v)};
  return {meshes:[land,sea],heightAt,grid:{gw,gh,cell}}}

window.BMTerrain={build,_test:{chaikin,blur,ridgeAt,RANGES,PALETTE}};
})();
