/* BoilerMech BM3D — compact WebGL renderer (V164A).
   Written for this app (no external libraries; works offline).
   Presentation only: it never reads or writes business data by itself.
   Features: geometry builders, lit / unlit / flow / sprite / ground / water / sky / texture
   materials, selective bloom, orbit + fly-to camera, camera splines, picking,
   HTML label projection, render-only-when-visible, adaptive resolution. */
(function(){
'use strict';
const BM3D=window.BM3D=window.BM3D||{};

/* ───────────── math ───────────── */
const V3={
  add:(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],
  sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],
  scale:(a,s)=>[a[0]*s,a[1]*s,a[2]*s],
  dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
  cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
  len:a=>Math.hypot(a[0],a[1],a[2]),
  norm:a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l]},
  lerp:(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t],
  dist:(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2])
};
const M4={
  ident(){const m=new Float32Array(16);m[0]=m[5]=m[10]=m[15]=1;return m},
  mul(a,b,out){const o=new Float32Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];o[i*4+j]=s}if(out){out.set(o);return out}return o},
  ortho(l,r,b,t,n,f){const m=new Float32Array(16);m[0]=2/(r-l);m[5]=2/(t-b);m[10]=-2/(f-n);m[12]=-(r+l)/(r-l);m[13]=-(t+b)/(t-b);m[14]=-(f+n)/(f-n);m[15]=1;return m},
  persp(fovy,aspect,near,far){const f=1/Math.tan(fovy/2),m=new Float32Array(16);m[0]=f/aspect;m[5]=f;m[10]=(far+near)/(near-far);m[11]=-1;m[14]=2*far*near/(near-far);return m},
  lookAt(e,c,up){let z=V3.norm(V3.sub(e,c));let x=V3.cross(up,z);if(V3.len(x)<1e-6)x=V3.cross([0,0,1],z);x=V3.norm(x);const y=V3.cross(z,x);const m=new Float32Array(16);
    m[0]=x[0];m[4]=x[1];m[8]=x[2];m[12]=-V3.dot(x,e);m[1]=y[0];m[5]=y[1];m[9]=y[2];m[13]=-V3.dot(y,e);m[2]=z[0];m[6]=z[1];m[10]=z[2];m[14]=-V3.dot(z,e);m[15]=1;return m},
  trs(p,r,s){const [rx,ry,rz]=r||[0,0,0],[sx,sy,sz]=s||[1,1,1];
    const cx=Math.cos(rx),sxn=Math.sin(rx),cy=Math.cos(ry),syn=Math.sin(ry),cz=Math.cos(rz),szn=Math.sin(rz);
    // R = Ry * Rx * Rz
    const r00=cy*cz+syn*sxn*szn,r01=-cy*szn+syn*sxn*cz,r02=syn*cx;
    const r10=cx*szn,r11=cx*cz,r12=-sxn;
    const r20=-syn*cz+cy*sxn*szn,r21=syn*szn+cy*sxn*cz,r22=cy*cx;
    const m=new Float32Array(16);
    m[0]=r00*sx;m[1]=r10*sx;m[2]=r20*sx;m[4]=r01*sy;m[5]=r11*sy;m[6]=r21*sy;m[8]=r02*sz;m[9]=r12*sz;m[10]=r22*sz;
    m[12]=p?p[0]:0;m[13]=p?p[1]:0;m[14]=p?p[2]:0;m[15]=1;return m},
  invert(a){const o=new Float32Array(16);
    const a00=a[0],a01=a[1],a02=a[2],a03=a[3],a10=a[4],a11=a[5],a12=a[6],a13=a[7],a20=a[8],a21=a[9],a22=a[10],a23=a[11],a30=a[12],a31=a[13],a32=a[14],a33=a[15];
    const b00=a00*a11-a01*a10,b01=a00*a12-a02*a10,b02=a00*a13-a03*a10,b03=a01*a12-a02*a11,b04=a01*a13-a03*a11,b05=a02*a13-a03*a12,
      b06=a20*a31-a21*a30,b07=a20*a32-a22*a30,b08=a20*a33-a23*a30,b09=a21*a32-a22*a31,b10=a21*a33-a23*a31,b11=a22*a33-a23*a32;
    let det=b00*b11-b01*b10+b02*b09+b03*b08-b04*b07+b05*b06;if(!det)return M4.ident();det=1/det;
    o[0]=(a11*b11-a12*b10+a13*b09)*det;o[1]=(a02*b10-a01*b11-a03*b09)*det;o[2]=(a31*b05-a32*b04+a33*b03)*det;o[3]=(a22*b04-a21*b05-a23*b03)*det;
    o[4]=(a12*b08-a10*b11-a13*b07)*det;o[5]=(a00*b11-a02*b08+a03*b07)*det;o[6]=(a32*b02-a30*b05-a33*b01)*det;o[7]=(a20*b05-a22*b02+a23*b01)*det;
    o[8]=(a10*b10-a11*b08+a13*b06)*det;o[9]=(a01*b08-a00*b10-a03*b06)*det;o[10]=(a30*b04-a31*b02+a33*b00)*det;o[11]=(a21*b02-a20*b04-a23*b00)*det;
    o[12]=(a11*b07-a10*b09-a12*b06)*det;o[13]=(a00*b09-a01*b07+a02*b06)*det;o[14]=(a31*b01-a30*b03-a32*b00)*det;o[15]=(a20*b03-a21*b01+a22*b00)*det;return o},
  normal3(m){// inverse-transpose of upper 3x3
    const a00=m[0],a01=m[1],a02=m[2],a10=m[4],a11=m[5],a12=m[6],a20=m[8],a21=m[9],a22=m[10];
    const b01=a22*a11-a12*a21,b11=-a22*a10+a12*a20,b21=a21*a10-a11*a20;let det=a00*b01+a01*b11+a02*b21;const o=new Float32Array(9);if(!det){o[0]=o[4]=o[8]=1;return o}det=1/det;
    o[0]=b01*det;o[3]=(-a22*a01+a02*a21)*det;o[6]=(a12*a01-a02*a11)*det;o[1]=b11*det;o[4]=(a22*a00-a02*a20)*det;o[7]=(-a12*a00+a02*a10)*det;o[2]=b21*det;o[5]=(-a21*a00+a01*a20)*det;o[8]=(a11*a00-a01*a10)*det;
    // o is already transpose(inverse(M3)) in column-major order
    return o},
  point(m,p){const x=p[0],y=p[1],z=p[2];const w=m[3]*x+m[7]*y+m[11]*z+m[15]||1;return[(m[0]*x+m[4]*y+m[8]*z+m[12])/w,(m[1]*x+m[5]*y+m[9]*z+m[13])/w,(m[2]*x+m[6]*y+m[10]*z+m[14])/w]},
  dir(m,d){return[m[0]*d[0]+m[4]*d[1]+m[8]*d[2],m[1]*d[0]+m[5]*d[1]+m[9]*d[2],m[2]*d[0]+m[6]*d[1]+m[10]*d[2]]}
};
BM3D.V3=V3;BM3D.M4=M4;

const clamp=(v,a,b)=>v<a?a:v>b?b:v;
const ease={
  inOut:t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2,
  out:t=>1-Math.pow(1-t,3),
  in:t=>t*t*t,
  smooth:t=>t*t*(3-2*t),
  expoOut:t=>t===1?1:1-Math.pow(2,-10*t)
};
BM3D.ease=ease;BM3D.clamp=clamp;
function color(c){
  if(Array.isArray(c))return c.slice(0,3);
  if(typeof c==='number')return[((c>>16)&255)/255,((c>>8)&255)/255,(c&255)/255];
  const s=String(c||'#ffffff').trim();
  let m=s.match(/^#?([0-9a-f]{6})$/i);if(m){const n=parseInt(m[1],16);return[((n>>16)&255)/255,((n>>8)&255)/255,(n&255)/255]}
  m=s.match(/^#?([0-9a-f]{3})$/i);if(m){const h=m[1];return[parseInt(h[0]+h[0],16)/255,parseInt(h[1]+h[1],16)/255,parseInt(h[2]+h[2],16)/255]}
  m=s.match(/rgba?\(([^)]+)\)/i);if(m){const p=m[1].split(',').map(Number);return[p[0]/255,p[1]/255,p[2]/255]}
  return[1,1,1];
}
BM3D.color=color;
BM3D.mix=(a,b,t)=>{a=color(a);b=color(b);return[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t]};

/* Catmull-Rom spline through points (centripetal-ish uniform). */
function catmull(pts,t,closed){
  const n=pts.length;if(n===1)return pts[0].slice();
  const segs=closed?n:n-1;let f=clamp(t,0,1)*segs;let i=Math.floor(f);if(i>=segs)i=segs-1;const u=f-i;
  const P=k=>closed?pts[((k%n)+n)%n]:pts[clamp(k,0,n-1)];
  const p0=P(i-1),p1=P(i),p2=P(i+1),p3=P(i+2);const u2=u*u,u3=u2*u;
  const out=[0,0,0];for(let d=0;d<3;d++){out[d]=0.5*((2*p1[d])+(-p0[d]+p2[d])*u+(2*p0[d]-5*p1[d]+4*p2[d]-p3[d])*u2+(-p0[d]+3*p1[d]-3*p2[d]+p3[d])*u3)}
  return out;
}
BM3D.catmull=catmull;
/* Arc-length sampled polyline from control points. */
function sampleCurve(ctrl,count,closed){const out=[];for(let i=0;i<count;i++)out.push(catmull(ctrl,i/(count-1),closed));return out}
BM3D.sampleCurve=sampleCurve;
function pathLengths(path){const L=[0];for(let i=1;i<path.length;i++)L.push(L[i-1]+V3.dist(path[i-1],path[i]));return L}
function pointAt(path,L,d){const total=L[L.length-1];d=clamp(d,0,total);let lo=0,hi=L.length-1;while(hi-lo>1){const mid=(lo+hi)>>1;if(L[mid]<d)lo=mid;else hi=mid}const seg=L[hi]-L[lo]||1,t=(d-L[lo])/seg;return{p:V3.lerp(path[lo],path[hi],t),dir:V3.norm(V3.sub(path[hi],path[lo]))}}
BM3D.pathLengths=pathLengths;BM3D.pointAt=pointAt;

/* ───────────── geometry ───────────── */
function geo(pos,nrm,idx,extra){const g=Object.assign({pos:new Float32Array(pos),nrm:nrm?new Float32Array(nrm):null,idx:null,mode:'tri'},extra||{});
  const n=g.pos.length/3;g.idx=idx?(n>65535?new Uint32Array(idx):new Uint16Array(idx)):null;g.count=idx?idx.length:n;bounds(g);return g}
function bounds(g){const p=g.pos;let a=[Infinity,Infinity,Infinity],b=[-Infinity,-Infinity,-Infinity];for(let i=0;i<p.length;i+=3){for(let d=0;d<3;d++){const v=p[i+d];if(v<a[d])a[d]=v;if(v>b[d])b[d]=v}}g.min=a;g.max=b;return g}
function box(w,h,d){const x=w/2,y=h/2,z=d/2;const P=[],N=[],I=[];
  // faces given as [normal, u, v] with u x v = normal (counter-clockwise from outside)
  const F=[[[1,0,0],[0,0,-1],[0,1,0]],[[-1,0,0],[0,0,1],[0,1,0]],[[0,1,0],[1,0,0],[0,0,-1]],[[0,-1,0],[1,0,0],[0,0,1]],[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[-1,0,0],[0,1,0]]];
  for(const [n,u,v] of F){const b=P.length/3;for(const [su,sv] of [[-1,-1],[1,-1],[1,1],[-1,1]]){P.push((n[0]+u[0]*su+v[0]*sv)*x,(n[1]+u[1]*su+v[1]*sv)*y,(n[2]+u[2]*su+v[2]*sv)*z);N.push(n[0],n[1],n[2])}I.push(b,b+1,b+2,b,b+2,b+3)}
  return geo(P,N,I)}
function cyl(rt,rb,h,seg,opt){opt=opt||{};seg=seg||16;const flat=opt.flat!==undefined?opt.flat:seg<=10;const P=[],N=[],I=[];const y0=opt.center?-h/2:0,y1=y0+h;const slope=(rb-rt)/h;
  for(let i=0;i<seg;i++){const a0=i/seg*Math.PI*2,a1=(i+1)/seg*Math.PI*2;const c0=Math.cos(a0),s0=Math.sin(a0),c1=Math.cos(a1),s1=Math.sin(a1);const b=P.length/3;
    P.push(c0*rb,y0,s0*rb,c1*rb,y0,s1*rb,c1*rt,y1,s1*rt,c0*rt,y1,s0*rt);
    if(flat){const am=(a0+a1)/2;const n=V3.norm([Math.cos(am),slope,Math.sin(am)]);for(let k=0;k<4;k++)N.push(n[0],n[1],n[2])}
    else{const n0=V3.norm([c0,slope,s0]),n1=V3.norm([c1,slope,s1]);N.push(...n0,...n1,...n1,...n0)}
    I.push(b,b+3,b+2,b,b+2,b+1)}
  if(opt.top!==false&&rt>0){const c=P.length/3;P.push(0,y1,0);N.push(0,1,0);for(let i=0;i<=seg;i++){const a=i/seg*Math.PI*2;P.push(Math.cos(a)*rt,y1,Math.sin(a)*rt);N.push(0,1,0)}for(let i=0;i<seg;i++)I.push(c,c+2+i,c+1+i)}
  if(opt.bottom!==false&&rb>0){const c=P.length/3;P.push(0,y0,0);N.push(0,-1,0);for(let i=0;i<=seg;i++){const a=i/seg*Math.PI*2;P.push(Math.cos(a)*rb,y0,Math.sin(a)*rb);N.push(0,-1,0)}for(let i=0;i<seg;i++)I.push(c,c+1+i,c+2+i)}
  return geo(P,N,I)}
function sphere(r,ws,hs){ws=ws||16;hs=hs||12;const P=[],N=[],I=[];for(let y=0;y<=hs;y++){const v=y/hs,th=v*Math.PI;for(let x=0;x<=ws;x++){const u=x/ws,ph=u*Math.PI*2;const nx=-Math.cos(ph)*Math.sin(th),ny=Math.cos(th),nz=Math.sin(ph)*Math.sin(th);P.push(nx*r,ny*r,nz*r);N.push(nx,ny,nz)}}
  for(let y=0;y<hs;y++)for(let x=0;x<ws;x++){const a=y*(ws+1)+x,b=a+ws+1;I.push(a,b,a+1,b,b+1,a+1)}return geo(P,N,I)}
function plane(w,d,sx,sz){sx=sx||1;sz=sz||1;const P=[],N=[],U=[],I=[];for(let j=0;j<=sz;j++)for(let i=0;i<=sx;i++){P.push(-w/2+w*i/sx,0,-d/2+d*j/sz);N.push(0,1,0);U.push(i/sx,j/sz)}
  for(let j=0;j<sz;j++)for(let i=0;i<sx;i++){const a=j*(sx+1)+i,b=a+sx+1;I.push(a,b,a+1,b,b+1,a+1)}return geo(P,N,I,{uv:new Float32Array(U)})}
function ring(ri,ro,seg){seg=seg||48;const P=[],N=[],U=[],I=[];for(let i=0;i<=seg;i++){const a=i/seg*Math.PI*2,c=Math.cos(a),s=Math.sin(a);P.push(c*ri,0,s*ri,c*ro,0,s*ro);N.push(0,1,0,0,1,0);U.push(i/seg,0,i/seg,1)}
  for(let i=0;i<seg;i++){const a=i*2;I.push(a,a+3,a+1,a,a+2,a+3)}return geo(P,N,I,{uv:new Float32Array(U)})}
function triArea(pts){let a=0;for(let i=0,j=pts.length-1;i<pts.length;j=i++)a+=pts[j][0]*pts[i][1]-pts[i][0]*pts[j][1];return a/2}
function inTri(p,a,b,c){const d1=(p[0]-b[0])*(a[1]-b[1])-(a[0]-b[0])*(p[1]-b[1]),d2=(p[0]-c[0])*(b[1]-c[1])-(b[0]-c[0])*(p[1]-c[1]),d3=(p[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(p[1]-a[1]);const neg=d1<0||d2<0||d3<0,pos=d1>0||d2>0||d3>0;return!(neg&&pos)}
function triangulate(pts){const n=pts.length;if(n<3)return[];const idx=[];for(let i=0;i<n;i++)idx.push(i);if(triArea(pts)<0)idx.reverse();const tris=[];let guard=0;
  while(idx.length>3&&guard++<20000){let found=false;const m=idx.length;
    for(let i=0;i<m;i++){const a=idx[(i+m-1)%m],b=idx[i],c=idx[(i+1)%m];const A=pts[a],B=pts[b],C=pts[c];
      const cr=(B[0]-A[0])*(C[1]-A[1])-(B[1]-A[1])*(C[0]-A[0]);if(cr<=1e-12)continue;let inside=false;
      for(let k=0;k<m;k++){const p=idx[k];if(p===a||p===b||p===c)continue;const P=pts[p];if((P[0]===A[0]&&P[1]===A[1])||(P[0]===B[0]&&P[1]===B[1])||(P[0]===C[0]&&P[1]===C[1]))continue;if(inTri(P,A,B,C)){inside=true;break}}
      if(inside)continue;tris.push(a,b,c);idx.splice(i,1);found=true;break}
    if(!found){tris.push(idx[0],idx[1],idx[2]);idx.splice(1,1)}}
  if(idx.length===3)tris.push(idx[0],idx[1],idx[2]);return tris}
BM3D.triangulate=triangulate;
/* Extrude a 2D outline. axis 'z': outline in XY, extrude 0..depth along +Z.
   axis 'y': outline in XZ (as [x,z]), extrude 0..depth up +Y (map land, floor plates). */
function extrude(pts,depth,opt){opt=opt||{};const axis=opt.axis||'z';const P=[],N=[],I=[];
  if(triArea(pts)<0)pts=pts.slice().reverse();// CCW
  const to3=(x,y,h)=>axis==='y'?[x,h,y]:[x,y,h];
  const tris=triangulate(pts);
  // caps
  const capTop=opt.top!==false,capBottom=opt.bottom!==false;
  if(capTop){const b=P.length/3;for(const p of pts){P.push(...to3(p[0],p[1],depth));N.push(...(axis==='y'?[0,1,0]:[0,0,1]))}for(let i=0;i<tris.length;i+=3){if(axis==='y')I.push(b+tris[i],b+tris[i+2],b+tris[i+1]);else I.push(b+tris[i],b+tris[i+1],b+tris[i+2])}}
  if(capBottom){const b=P.length/3;for(const p of pts){P.push(...to3(p[0],p[1],0));N.push(...(axis==='y'?[0,-1,0]:[0,0,-1]))}for(let i=0;i<tris.length;i+=3){if(axis==='y')I.push(b+tris[i],b+tris[i+1],b+tris[i+2]);else I.push(b+tris[i],b+tris[i+2],b+tris[i+1])}}
  // sides
  if(opt.sides!==false)for(let i=0;i<pts.length;i++){const a=pts[i],c=pts[(i+1)%pts.length];const dx=c[0]-a[0],dy=c[1]-a[1];const l=Math.hypot(dx,dy)||1;
    let n=axis==='y'?[dy/l,0,-dx/l]:[dy/l,-dx/l,0];
    const b=P.length/3;P.push(...to3(a[0],a[1],0),...to3(c[0],c[1],0),...to3(c[0],c[1],depth),...to3(a[0],a[1],depth));for(let k=0;k<4;k++)N.push(...n);
    if(axis==='y')I.push(b,b+2,b+1,b,b+3,b+2);else I.push(b,b+1,b+2,b,b+2,b+3)}
  return geo(P,N,I)}
/* Flat ribbon along a 3D path (uv.x = distance, uv.y = 0..1 across). */
function ribbon(path,width,up){up=up||[0,1,0];const P=[],N=[],U=[],I=[];let acc=0;
  for(let i=0;i<path.length;i++){const p=path[i],a=path[Math.max(0,i-1)],b=path[Math.min(path.length-1,i+1)];const t=V3.norm(V3.sub(b,a));let s=V3.norm(V3.cross(t,up));if(!isFinite(s[0]))s=[1,0,0];
    if(i>0)acc+=V3.dist(path[i-1],p);const hw=width/2;P.push(p[0]-s[0]*hw,p[1]-s[1]*hw,p[2]-s[2]*hw,p[0]+s[0]*hw,p[1]+s[1]*hw,p[2]+s[2]*hw);N.push(...up,...up);U.push(acc,0,acc,1)}
  for(let i=0;i<path.length-1;i++){const a=i*2;I.push(a,a+2,a+1,a+1,a+2,a+3)}return geo(P,N,I,{uv:new Float32Array(U),length:acc})}
/* Tube along a path (uv.x = distance). */
function tube(path,radius,radial){radial=radial||6;const P=[],N=[],U=[],I=[];let acc=0;let prevN=null;
  for(let i=0;i<path.length;i++){const p=path[i],a=path[Math.max(0,i-1)],b=path[Math.min(path.length-1,i+1)];const t=V3.norm(V3.sub(b,a));
    let nrm=prevN?V3.norm(V3.sub(prevN,V3.scale(t,V3.dot(prevN,t)))):V3.norm(V3.cross(t,Math.abs(t[1])<.9?[0,1,0]:[1,0,0]));prevN=nrm;const bin=V3.cross(t,nrm);
    if(i>0)acc+=V3.dist(path[i-1],p);
    for(let k=0;k<=radial;k++){const ang=k/radial*Math.PI*2,c=Math.cos(ang),s=Math.sin(ang);const d=[nrm[0]*c+bin[0]*s,nrm[1]*c+bin[1]*s,nrm[2]*c+bin[2]*s];P.push(p[0]+d[0]*radius,p[1]+d[1]*radius,p[2]+d[2]*radius);N.push(...d);U.push(acc,.5)}}
  const r=radial+1;for(let i=0;i<path.length-1;i++)for(let k=0;k<radial;k++){const a=i*r+k,b=a+r;I.push(a,b,a+1,b,b+1,a+1)}return geo(P,N,I,{uv:new Float32Array(U),length:acc})}
/* Line segments from polylines: [[ [x,y,z], ... ], ...] */
function lines(polys,closed){const P=[],I=[];for(const poly of polys){const b=P.length/3;for(const p of poly)P.push(p[0],p[1],p[2]);for(let i=0;i<poly.length-1;i++)I.push(b+i,b+i+1);if(closed&&poly.length>2)I.push(b+poly.length-1,b)}
  const g=geo(P,null,I);g.mode='lines';return g}
/* Sprite cloud: per-sprite center, velocity, color, size, seed, life. */
function sprites(list){const P=[],C=[],V=[],K=[],S=[],I=[];list.forEach((s,i)=>{const col=color(s.color||'#ffffff');const a=s.alpha==null?1:s.alpha;for(const [cx,cy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){P.push(...s.pos);C.push(col[0],col[1],col[2],a);V.push(...(s.vel||[0,0,0]));K.push(cx,cy);S.push(s.size||1,s.grow||0,s.seed==null?Math.random():s.seed,s.life||0)}const b=i*4;I.push(b,b+1,b+2,b,b+2,b+3)});
  const g=geo(P,null,I,{col:new Float32Array(C),vel:new Float32Array(V),corner:new Float32Array(K),spr:new Float32Array(S)});return g}
function disc(r,rings,seg,sides){rings=rings||16;seg=seg||48;const P=[],N=[],U=[],I=[];P.push(0,0,0);N.push(0,1,0);U.push(.5,.5);
  const rad=a=>{if(!sides)return 1;const k=Math.PI/sides;const t=((a%(2*k))+2*k)%(2*k)-k;return Math.cos(k)/Math.cos(t)};
  for(let j=1;j<=rings;j++){for(let i=0;i<seg;i++){const a=i/seg*Math.PI*2;const rr=r*j/rings*rad(a);P.push(Math.cos(a)*rr,0,Math.sin(a)*rr);N.push(0,1,0);U.push(.5+Math.cos(a)*rr/(2*r),.5+Math.sin(a)*rr/(2*r))}}
  for(let i=0;i<seg;i++)I.push(0,1+((i+1)%seg),1+i);
  for(let j=1;j<rings;j++){const b0=1+(j-1)*seg,b1=1+j*seg;for(let i=0;i<seg;i++){const i2=(i+1)%seg;I.push(b0+i,b0+i2,b1+i2,b0+i,b1+i2,b1+i)}}
  return geo(P,N,I,{uv:new Float32Array(U)})}
BM3D.geo={box,cyl,sphere,plane,ring,disc,extrude,ribbon,tube,lines,sprites,raw:geo,bounds};

/* Merge many colored parts into one mesh (vertex color rgb + emissive in alpha). */
class Builder{
  constructor(){this.P=[];this.N=[];this.C=[];this.I=[];this.n=0}
  add(g,m,c,e){const vcol=(c==null&&g.col)?g.col:null;const col=color(c==null?'#ffffff':c),em=e||0;const nm=m?M4.normal3(m):null;const p=g.pos,n=g.nrm;const vc=p.length/3;
    for(let i=0;i<vc;i++){let v=[p[i*3],p[i*3+1],p[i*3+2]];if(m)v=M4.point(m,v);this.P.push(v[0],v[1],v[2]);
      let nn=n?[n[i*3],n[i*3+1],n[i*3+2]]:[0,1,0];if(nm){nn=[nm[0]*nn[0]+nm[3]*nn[1]+nm[6]*nn[2],nm[1]*nn[0]+nm[4]*nn[1]+nm[7]*nn[2],nm[2]*nn[0]+nm[5]*nn[1]+nm[8]*nn[2]];nn=V3.norm(nn)}
      this.N.push(nn[0],nn[1],nn[2]);if(vcol)this.C.push(vcol[i*4],vcol[i*4+1],vcol[i*4+2],e==null?vcol[i*4+3]:em);else this.C.push(col[0],col[1],col[2],em)}
    if(g.idx){for(let i=0;i<g.idx.length;i++)this.I.push(g.idx[i]+this.n)}else{for(let i=0;i<vc;i++)this.I.push(i+this.n)}
    this.n+=vc;return this}
  part(g,o){o=o||{};return this.add(g,M4.trs([o.x||0,o.y||0,o.z||0],[o.rx||0,o.ry||0,o.rz||0],[o.sx||1,o.sy||1,o.sz||1]),o.c,o.e)}
  box(w,h,d,o){o=o||{};const g=box(w,h,d);return this.part(g,Object.assign({},o,{y:(o.y||0)+(o.center?0:h/2)}))}
  cyl(r,h,o){o=o||{};return this.part(cyl(o.rt==null?r:o.rt,r,h,o.seg||16,{flat:o.flat,top:o.top,bottom:o.bottom}),o)}
  sphere(r,o){o=o||{};return this.part(sphere(r,o.ws||14,o.hs||10),o)}
  prism(pts,depth,o){o=o||{};return this.part(extrude(pts,depth,{axis:o.axis||'z'}),o)}
  build(){const g=geo(this.P,this.N,this.I);g.col=new Float32Array(this.C);return g}
}
BM3D.Builder=Builder;

/* ───────────── shaders ───────────── */
const HEAD='precision highp float;\n';
const FOG='uniform vec3 uFogC;uniform vec2 uFog;varying float vD;\n';
const SH={};
// V1C cinematic helpers (all opt-in through the theme: grade / shadow / pbr / fogSun)
const GRADE='uniform vec4 uGrade;uniform vec3 uLift,uGain;\nvec3 grade(vec3 c){if(uGrade.w<0.5)return c;c*=uGrade.x;if(uGrade.w>1.5){vec3 k=max(c-0.78,0.0);c=min(c,vec3(0.78))+k/(1.0+k/0.22);}else{c=(c*(2.51*c+0.03))/(c*(2.43*c+0.59)+0.14);}c=clamp(c,0.0,1.0);float l=dot(c,vec3(0.2126,0.7152,0.0722));c=mix(vec3(l),c,uGrade.z);c=(c-0.5)*uGrade.y+0.5;c=c*uGain+uLift*(1.0-c);return clamp(c,0.0,1.0);}\n';
const FOGS='uniform vec3 uFogS;\nvec3 fogMix(vec3 c,float f,vec3 V,vec3 L){float s=pow(max(dot(-V,L),0.0),6.0);return mix(c,mix(uFogC,uFogS,s),f);}\n';
/* 1C89 · the scan (the opening film's "digital twin"): everything farther than uScan.w from uScan.xyz is not built yet —
   it is drawn as its blueprint (contour slices up the sides, a plan grid over the tops, an outline where a surface turns
   away), a band of light marks the edge, and the solid world stands behind it. uScanP = (on, band width, line strength,
   glow). uPing: a ring of light that passes over the place a chapter is about. Off (uScanP.x 0) in every other view. */
const DERIV='#ifdef GL_OES_standard_derivatives\n#extension GL_OES_standard_derivatives : enable\n#endif\n';
const SCANU='uniform vec4 uScan,uScanP;\nfloat scanD(vec3 w){return uScan.w-distance(w,uScan.xyz);}\n';
const SCANH='uniform vec4 uPing;uniform vec3 uScanC,uScanBg;uniform vec2 uPingP;\nfloat scanLn(float v,float cell){float p=v/cell;\n#ifdef GL_OES_standard_derivatives\nreturn 1.0-min(abs(fract(p-0.5)-0.5)/max(fwidth(p)*1.25,1e-4),1.0);\n#else\nreturn 1.0-smoothstep(0.0,0.035,abs(fract(p-0.5)-0.5));\n#endif\n}\n'
 +'float holo(vec3 w,vec3 n,vec3 V){vec3 a=abs(n);float k=a.y>0.72?max(scanLn(w.x,12.0),scanLn(w.z,12.0)):a.y>0.3?scanLn(w.y,2.6):max(scanLn(w.y,1.6),0.55*(a.x>a.z?scanLn(w.z,8.0):scanLn(w.x,8.0)));return clamp(max(k,pow(1.0-abs(dot(n,V)),4.0)*0.85),0.0,1.0);}\n';
SH.std={v:HEAD+`attribute vec3 aPos;attribute vec3 aNrm;attribute vec4 aCol;uniform mat4 uP,uV,uM;uniform mat3 uN;varying vec3 vN;varying vec4 vC;varying vec3 vW;varying float vD;
void main(){vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;vN=uN*aNrm;vC=aCol;vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:DERIV+HEAD+FOG+GRADE+FOGS+SCANU+SCANH+`uniform vec3 uColor,uEmis,uLight,uLightC,uSky,uGnd,uCam,uRimC,uHorC;uniform float uOpacity,uRim,uBloom,uEmisBoost,uHi,uSpec,uMetal,uRough,uDetail,uPanel,uPbr,uShadowOn,uCorr,uAo;
uniform sampler2D uShadow;uniform mat4 uLVP;uniform vec3 uShadowP;uniform vec4 uClay;uniform float uClayK;varying vec3 vN;varying vec4 vC;varying vec3 vW;
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vnz(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1.0,0.0)),f.x),mix(h21(i+vec2(0.0,1.0)),h21(i+vec2(1.0,1.0)),f.x),f.y);}
float unpackD(vec4 c){return dot(c,vec4(1.0,1.0/255.0,1.0/65025.0,1.0/16581375.0));}
float shadowAt(vec3 w,float ndl){vec4 p=uLVP*vec4(w,1.0);vec3 q=p.xyz/p.w*0.5+0.5;if(q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0||q.z>1.0)return 1.0;
float b=uShadowP.y*(1.0+3.0*(1.0-ndl));float s=0.0;for(int i=-1;i<=1;i++){for(int j=-1;j<=1;j++){s+=step(q.z-b,unpackD(texture2D(uShadow,q.xy+vec2(float(i),float(j))*uShadowP.x)));}}return mix(1.0,s/9.0,uShadowP.z);}
vec3 skyEnv(vec3 d){float y=d.y;return y>0.0?mix(uHorC,uSky,pow(clamp(y,0.0,1.0),0.6)):mix(uHorC,uGnd,pow(clamp(-y,0.0,1.0),0.45));}
void main(){vec3 base=uColor*vC.rgb;float ck=uClay.a*uClayK;if(ck>0.0){float lu=dot(base,vec3(0.2126,0.7152,0.0722));base=mix(base,uClay.rgb*(0.62+0.5*lu),ck);}vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;vec3 V=normalize(uCam-vW);
float sd=1e5;if(uScanP.x>0.5){sd=scanD(vW);if(sd<0.0){
 /* trees and palms (a darker green) have no blueprint: they grow when the scan reaches them (the light green hills keep their contours) */
 float lu=dot(base,vec3(0.2126,0.7152,0.0722));if(base.g>base.r+0.12&&base.g>base.b+0.08&&lu<0.64)discard;
 float fl=1.0-smoothstep(0.0,uScanP.y*0.6,-sd);float k=holo(vW,n,V)*uScanP.z;k=max(k*(1.0+fl*1.5),fl*0.5);if(k<0.04)discard;k=min(k,1.0);float f0=smoothstep(uFog.x,uFog.y,vD);
 if(uBloom>0.5){gl_FragColor=vec4(uScanC*k*uScanP.w*(1.0-f0),1.0);return;}gl_FragColor=vec4(mix(mix(uScanBg,uScanC,k),uFogC,f0*0.8),1.0);return;}}
if(uDetail>0.0){vec3 a=abs(n);vec2 p=a.x>a.y&&a.x>a.z?vW.zy:(a.y>a.z?vW.xz:vW.xy);vec2 g=abs(fract(p/uPanel)-0.5);float seam=1.0-smoothstep(0.0,0.03,0.5-max(g.x,g.y));
 float grime=vnz(p*0.45)*0.6+vnz(p*1.9)*0.4;float streak=vnz(vec2(p.x*2.6,p.y*0.22));base*=mix(1.0,(0.74+0.34*grime)*(1.0-0.3*seam)*(0.9+0.14*streak),uDetail);}
if(uCorr>0.0&&abs(n.y)<0.5){float cu=abs(n.x)>abs(n.z)?vW.z:vW.x;float cr=smoothstep(-0.55,0.55,sin(cu*uCorr));base*=mix(1.0,0.8+0.26*cr,1.0-smoothstep(70.0,260.0,vD));}
if(uAo>0.0){base*=1.0-uAo*(1.0-smoothstep(0.0,2.8,vW.y))*(1.0-max(n.y,0.0));}
float hemi=n.y*0.5+0.5;vec3 amb=mix(uGnd,uSky,hemi);float ndl=max(dot(n,uLight),0.0);
float sh=uShadowOn>0.5?shadowAt(vW+n*0.04,ndl):1.0;
float rim=pow(1.0-max(dot(n,V),0.0),2.6)*uRim;vec3 H=normalize(uLight+V);
vec3 em=base*vC.a*uEmisBoost+uEmis;float f=smoothstep(uFog.x,uFog.y,vD);
if(uBloom>0.5){vec3 g=(em+uRimC*rim*uHi*0.6)*(1.0-f);if(sd<uScanP.y){float b=1.0-sd/uScanP.y;g+=uScanC*b*b*uScanP.w*0.8;}
 if(uPingP.x>0.0){float pd=abs(distance(vW,uPing.xyz)-uPing.w);g+=uScanC*(1.0-smoothstep(0.0,2.2,pd))*uPingP.x*0.7*(1.0-f);}gl_FragColor=vec4(g,1.0);return;}
vec3 c;if(uPbr<0.5){float sp=pow(max(dot(n,H),0.0),40.0)*uSpec;c=base*(amb+uLightC*ndl*sh)+uLightC*sp*sh+uRimC*rim+em;}
else{float rough=clamp(uRough,0.05,1.0);float gl2=mix(6.0,220.0,pow(1.0-rough,2.2));float sp=pow(max(dot(n,H),0.0),gl2)*(gl2+8.0)/30.0*uSpec;
 float fres=pow(1.0-max(dot(n,V),0.0),5.0);vec3 F0=mix(vec3(0.045),base,uMetal);vec3 F=F0+(1.0-F0)*fres;vec3 env=skyEnv(reflect(-V,n));
 c=base*(1.0-uMetal*0.82)*(amb+uLightC*ndl*sh)+uLightC*sp*sh*mix(vec3(0.35),F,0.75)+env*F*(1.0-rough*0.8)*(0.4+0.6*uMetal)+uRimC*rim+em;}
c+=uHi*(base*0.35+uRimC*0.22);
if(sd<uScanP.y){float b=1.0-sd/uScanP.y;b*=b;c=mix(c,uScanC*1.15,b*max(holo(vW,n,V),0.45)*0.92);}
if(uPingP.x>0.0){float pd=abs(distance(vW,uPing.xyz)-uPing.w);float pb=1.0-smoothstep(0.0,uPingP.y,pd),pl=1.0-smoothstep(0.0,2.2,pd);if(pb>0.0)c=mix(c,uScanC*1.1,uPingP.x*max(pl,pb*max(holo(vW,n,V),0.35)));}
gl_FragColor=vec4(grade(fogMix(c,f,V,uLight)),uOpacity);}`};
SH.unlit={v:HEAD+`attribute vec3 aPos;attribute vec4 aCol;uniform mat4 uP,uV,uM;varying vec4 vC;varying float vD;varying vec3 vW;void main(){vC=aCol;vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:HEAD+FOG+SCANU+`uniform vec3 uColor;uniform float uOpacity,uBloom,uBloomK,uAdd;varying vec4 vC;varying vec3 vW;void main(){if(uScanP.x>0.5&&scanD(vW)<0.0)discard;vec3 c=uColor*vC.rgb;float a=uOpacity*vC.a;float f=smoothstep(uFog.x,uFog.y,vD);
if(uBloom>0.5){gl_FragColor=vec4(c*a*uBloomK*(1.0-f),1.0);return;}if(uAdd>0.5){gl_FragColor=vec4(c*a*(1.0-f),a);return;}gl_FragColor=vec4(mix(c,uFogC,f),a);}`};
SH.flow={v:HEAD+`attribute vec3 aPos;attribute vec2 aUV;uniform mat4 uP,uV,uM;varying vec2 vUV;varying float vD;void main(){vUV=aUV;vec4 v=uV*uM*vec4(aPos,1.0);vD=-v.z;gl_Position=uP*v;}`,
f:HEAD+FOG+`uniform vec3 uColor,uColor2;uniform float uOpacity,uTime,uSpeed,uDash,uDuty,uBase,uLen,uBloom,uBloomK,uEdge,uHead,uCut;varying vec2 vUV;
void main(){if(uCut>0.0&&vUV.x>uCut)discard;float t=fract((vUV.x-uTime*uSpeed)/uDash);float dash=smoothstep(0.0,0.06,t)*(1.0-smoothstep(uDuty,uDuty+0.06,t));
float e=1.0-abs(vUV.y*2.0-1.0);e=mix(1.0,pow(e,0.7),uEdge);vec3 col=mix(uColor,uColor2,clamp(vUV.x/max(uLen,0.001),0.0,1.0));
float hd=uHead>0.0?smoothstep(uHead-6.0,uHead,vUV.x)*(1.0-step(uHead,vUV.x)):0.0;
float a=(uBase+dash*(1.0-uBase)+hd*2.0)*e*uOpacity;float f=smoothstep(uFog.x,uFog.y,vD);if(uBloom>0.5){gl_FragColor=vec4(col*a*uBloomK*(1.0-f),1.0);return;}gl_FragColor=vec4(col*a*(1.0-f),a);}`};
SH.sprite={v:HEAD+`attribute vec3 aPos;attribute vec4 aCol;attribute vec3 aVel;attribute vec2 aCorner;attribute vec4 aSpr;uniform mat4 uP,uV,uM;uniform float uTime,uScale;uniform vec3 uGrav;varying vec4 vC;varying vec2 vK;varying float vD;
void main(){float life=aSpr.w;float age=0.0;float k=1.0;vec3 c=aPos;if(life>0.0){age=mod(uTime+aSpr.z*life,life);k=age/life;c+=aVel*age+0.5*uGrav*age*age;}
vec4 v=uV*uM*vec4(c,1.0);float sz=(aSpr.x+aSpr.y*k)*uScale;v.xy+=aCorner*sz;vD=-v.z;gl_Position=uP*v;vK=aCorner;float fade=life>0.0?smoothstep(0.0,0.15,k)*(1.0-smoothstep(0.55,1.0,k)):1.0;vC=vec4(aCol.rgb,aCol.a*fade);}`,
f:HEAD+FOG+`uniform vec3 uColor;uniform float uOpacity,uBloom,uBloomK,uCore,uSoft,uAdd,uNoFog;varying vec4 vC;varying vec2 vK;void main(){float r=length(vK);if(r>1.0)discard;float a=pow(1.0-r,uSoft);a+=uCore*smoothstep(0.3,0.0,r);a*=vC.a*uOpacity;
vec3 c=uColor*vC.rgb;float f=smoothstep(uFog.x,uFog.y,vD)*(1.0-uNoFog);if(uBloom>0.5){gl_FragColor=vec4(c*a*uBloomK*(1.0-f),1.0);return;}if(uAdd>0.5){gl_FragColor=vec4(c*a*(1.0-f),a);return;}gl_FragColor=vec4(mix(c,uFogC,f),a);}`};
SH.ground={v:HEAD+`attribute vec3 aPos;uniform mat4 uP,uV,uM;varying vec3 vW;varying float vD;void main(){vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:'#ifdef GL_OES_standard_derivatives\n#extension GL_OES_standard_derivatives : enable\n#endif\n'+HEAD+FOG+GRADE+FOGS+`uniform vec3 uCam,uLight;uniform vec3 uColor,uLineC,uLineC2;uniform float uCell,uFade,uOpacity,uBloom,uMajor,uLineK;uniform vec2 uCenter;varying vec3 vW;
float grid(vec2 p,float w){
#ifdef GL_OES_standard_derivatives
vec2 g=abs(fract(p-0.5)-0.5)/max(fwidth(p)*w,vec2(1e-4));return 1.0-min(min(g.x,g.y),1.0);
#else
vec2 g=abs(fract(p-0.5)-0.5);return 1.0-smoothstep(0.0,0.02*w,min(g.x,g.y));
#endif
}
void main(){vec2 p=vW.xz/uCell;float l1=grid(p,1.0);float l2=grid(p/uMajor,1.4);float dist=length(vW.xz-uCenter);float fade=1.0-smoothstep(uFade*0.35,uFade,dist);
vec3 c=uColor+(uLineC*l1*0.55+uLineC2*l2)*fade*uLineK;float f=smoothstep(uFog.x,uFog.y,vD);if(uBloom>0.5){gl_FragColor=vec4(uLineC2*l2*fade*0.25*(1.0-f),1.0);return;}gl_FragColor=vec4(grade(fogMix(c,f,normalize(uCam-vW),uLight)),uOpacity);}`};
SH.water={v:HEAD+`attribute vec3 aPos;uniform mat4 uP,uV,uM;uniform float uTime,uAmp;varying vec3 vW;varying vec3 vN;varying float vD;
float h(vec2 p){return sin(p.x*0.35+uTime*0.9)*0.5+sin(p.y*0.48-uTime*1.1)*0.35+sin((p.x+p.y)*0.8+uTime*1.7)*0.18;}
void main(){vec4 w=uM*vec4(aPos,1.0);float e=0.4;float y=h(w.xz)*uAmp;float hx=(h(w.xz+vec2(e,0.0))-h(w.xz-vec2(e,0.0)))*uAmp/(2.0*e);float hz=(h(w.xz+vec2(0.0,e))-h(w.xz-vec2(0.0,e)))*uAmp/(2.0*e);
w.y+=y;vW=w.xyz;vN=normalize(vec3(-hx,1.0,-hz));vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:DERIV+HEAD+FOG+GRADE+FOGS+SCANU+SCANH+`uniform vec3 uDeep,uShallow,uSkyC,uLight,uLightC,uCam;uniform float uOpacity,uBloom,uTime,uSpec,uGlit,uMicro,uMicroS,uCells,uCellS;varying vec3 vW;varying vec3 vN;
vec2 hh2(vec2 p){p=vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3)));return fract(sin(p)*43758.5453);}
/* V1C·14: moving light cells on the water (the bright sea of a miniature world): distance to the second-nearest point minus the nearest */
float cells(vec2 p,float t){vec2 i=floor(p),f=fract(p);float d1=8.0,d2=8.0;for(int y=-1;y<=1;y++){for(int x=-1;x<=1;x++){vec2 g=vec2(float(x),float(y));vec2 o=hh2(i+g);o=0.5+0.42*sin(t*0.55+6.2831*o);float d=length(g+o-f);if(d<d1){d2=d1;d1=d;}else if(d<d2){d2=d;}}}return d2-d1;}
void main(){vec3 n=normalize(vN);vec3 V=normalize(uCam-vW);
float sd=1e5;if(uScanP.x>0.5){sd=scanD(vW);if(sd<0.0){float fl=1.0-smoothstep(0.0,uScanP.y*0.6,-sd);float k=max(scanLn(vW.x,20.0),scanLn(vW.z,20.0))*uScanP.z*0.7;k=min(1.0,max(k*(1.0+fl*1.5),fl*0.45));float f0=smoothstep(uFog.x,uFog.y,vD);
 if(uBloom>0.5){gl_FragColor=vec4(uScanC*k*uScanP.w*0.5*(1.0-f0),1.0);return;}gl_FragColor=vec4(mix(mix(uScanBg,uScanC,k),uFogC,f0*0.8),1.0);return;}}
/* V1C·13: wind ripples a few metres long on top of the swell, faded with distance so far water never shimmers */
float mk=uMicro*(1.0-smoothstep(30.0,560.0,vD));if(mk>0.0){vec2 p=vW.xz*uMicroS;vec2 gr=vec2(0.0);
 for(int i=0;i<6;i++){float fi=float(i);float an=fi*2.3999+0.7;vec2 dr=vec2(cos(an),sin(an));float fq=0.55*pow(1.62,fi);float am=0.09/pow(1.7,fi);gr+=dr*cos(dot(dr,p)*fq+uTime*(0.9+fi*0.45))*fq*am;}
 n=normalize(n+vec3(-gr.x,0.0,-gr.y)*mk);}
float cv=max(dot(n,V),0.0);float fr=uMicro>0.0?(0.02+0.98*pow(1.0-cv,5.0))*0.95:pow(1.0-cv,3.0)*0.65;vec3 c=mix(uDeep,uShallow,clamp(n.y*0.5+0.2,0.0,1.0));
vec3 R=reflect(-V,n);vec3 rs=uMicro>0.0?mix(uSkyC,uSkyC*0.62+uDeep*0.3,smoothstep(0.02,0.5,R.y)):uSkyC;c=mix(c,rs,clamp(fr,0.0,1.0));
if(uCells>0.0){float fade=1.0-smoothstep(260.0,1500.0,vD);if(fade>0.0){float e=cells(vW.xz*uCellS,uTime);float ln=1.0-smoothstep(0.0,0.07,e);float e2=cells(vW.xz*uCellS*2.3+vec2(17.0,3.0),uTime*1.3);float ln2=1.0-smoothstep(0.0,0.05,e2);
 c=mix(c,mix(uShallow,vec3(1.0),0.3),clamp(ln*0.42+ln2*0.16,0.0,1.0)*uCells*fade);}}
vec3 H=normalize(uLight+V);float sp=pow(max(dot(n,H),0.0),90.0);c+=uLightC*sp*1.4*uSpec;float sparkle=step(0.985,fract(sin(dot(floor(vW.xz*3.0),vec2(12.9898,78.233)))*43758.5453+uTime*0.05));c+=sparkle*sp*0.6;c+=uLightC*(pow(max(dot(n,H),0.0),16.0)*0.34+pow(max(dot(n,H),0.0),4.0)*0.07)*uGlit;
if(sd<uScanP.y){float b=1.0-sd/uScanP.y;b*=b;c=mix(c,uScanC*1.1,b*max(max(scanLn(vW.x,20.0),scanLn(vW.z,20.0)),0.25)*0.85);}
float f=smoothstep(uFog.x,uFog.y,vD);if(uBloom>0.5){vec3 g=uLightC*sp*0.9*(1.0-f);if(sd<uScanP.y){float b=1.0-sd/uScanP.y;g+=uScanC*b*b*uScanP.w*0.5;}gl_FragColor=vec4(g,1.0);return;}gl_FragColor=vec4(grade(fogMix(c,f,V,uLight)),uOpacity);}`};
SH.sky={v:HEAD+`attribute vec2 aPos;varying vec2 vP;void main(){vP=aPos;gl_Position=vec4(aPos,0.9999,1.0);}`,
f:HEAD+GRADE+`uniform mat4 uInv;uniform vec3 uCam,uTop,uHor,uBot,uSun,uSunC;uniform float uBloom,uStars,uTime,uCloud;varying vec2 vP;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(hash(i),hash(i+vec2(1.0,0.0)),f.x),mix(hash(i+vec2(0.0,1.0)),hash(i+vec2(1.0,1.0)),f.x),f.y);}
float fbm(vec2 p){float s=0.0,a=0.5;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.07+vec2(13.7,7.3);a*=0.5;}return s;}
float cloud(vec2 uv,float y){return smoothstep(0.52,0.8,fbm(uv))*smoothstep(0.0,0.14,y);}
void main(){vec4 a=uInv*vec4(vP,1.0,1.0);vec3 d=normalize(a.xyz/a.w-uCam);float y=d.y;vec3 L=normalize(uSun);
/* V1C·13: the glow of the low sun sits on its side of the horizon only; the far side stays a cool dusk, the zenith deepens fast */
vec2 hz=normalize(d.xz+vec2(1e-5)),hs=normalize(L.xz+vec2(1e-5));float az=dot(hz,hs)*0.5+0.5;
vec3 cool=mix(uHor,uTop,0.45)+vec3(0.02,0.018,0.03);vec3 hor=mix(cool,uHor,smoothstep(0.1,1.0,az));
vec3 c=y>0.0?mix(hor,uTop,1.0-exp(-y*4.0)):mix(hor,uBot,pow(clamp(-y,0.0,1.0),0.4));
float s=max(dot(d,L),0.0);vec3 sun=uSunC*(pow(s,600.0)*3.0+pow(s,18.0)*0.35+pow(s,3.0)*0.12*(0.6+0.4*az));
vec2 g=floor(d.xz/(abs(d.y)+0.25)*180.0);float st=step(0.9975,hash(g))*smoothstep(0.05,0.4,y)*uStars;
vec2 uv=d.xz/(max(y,0.0)+0.12)*1.5+vec2(uTime*0.010,uTime*0.004);
if(uBloom>0.5){float k=1.0;if(uCloud>0.0&&s>0.985&&y>0.0)k=1.0-0.85*cloud(uv,y)*uCloud;gl_FragColor=vec4(uSunC*pow(s,600.0)*2.0*k+vec3(st),1.0);return;}
c+=sun;
if(uCloud>0.0&&y>0.0){float n=fbm(uv);float dens=smoothstep(0.52,0.8,n)*smoothstep(0.0,0.14,y)*uCloud;
 if(dens>0.002){float n2=fbm(uv+hs*0.22);float lit=clamp(0.5+(n-n2)*3.2,0.0,1.0);
  vec3 shade=mix(uTop,hor,0.5)*0.8;vec3 lc=mix(hor,uSunC,0.5)*1.12+uSunC*pow(s,5.0)*0.9;
  c=mix(c,mix(shade,lc,lit),dens*0.88);st*=1.0-dens;}}
gl_FragColor=vec4(grade(c)+vec3(st)*0.8,1.0);}`};
SH.tex={v:HEAD+`attribute vec3 aPos;attribute vec2 aUV;uniform mat4 uP,uV,uM;varying vec2 vUV;varying float vD;varying vec3 vW;void main(){vUV=aUV;vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:HEAD+FOG+SCANU+`uniform sampler2D uTex;uniform float uOpacity,uBloom,uBloomK;uniform vec3 uColor;varying vec2 vUV;varying vec3 vW;void main(){if(uScanP.x>0.5&&scanD(vW)<0.0)discard;vec4 t=texture2D(uTex,vUV);float a=t.a*uOpacity;vec3 c=t.rgb*uColor;float f=smoothstep(uFog.x,uFog.y,vD);
if(uBloom>0.5){gl_FragColor=vec4(c*a*uBloomK*(1.0-f),1.0);return;}gl_FragColor=vec4(c*a*(1.0-f),a*(1.0-f));}`};   // 1C90: far away it fades out (premultiplied) instead of darkening a light ground
/* 1C90 · a printed surface that is lit like the paint around it (the name on the boiler, the marks on a deck): the
   picture's colour × the same sky / ground / sun light and shadow as SH.std, so it never glows in a shadow */
SH.decal={v:HEAD+`attribute vec3 aPos;attribute vec3 aNrm;attribute vec2 aUV;uniform mat4 uP,uV,uM;uniform mat3 uN;varying vec2 vUV;varying vec3 vN;varying vec3 vW;varying float vD;void main(){vUV=aUV;vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;vN=uN*aNrm;vec4 v=uV*w;vD=-v.z;gl_Position=uP*v;}`,
f:HEAD+FOG+GRADE+FOGS+SCANU+`uniform sampler2D uTex,uShadow;uniform vec3 uColor,uLight,uLightC,uSky,uGnd,uCam;uniform float uOpacity,uBloom,uShadowOn;uniform mat4 uLVP;uniform vec3 uShadowP;varying vec2 vUV;varying vec3 vN;varying vec3 vW;
float unpackD(vec4 c){return dot(c,vec4(1.0,1.0/255.0,1.0/65025.0,1.0/16581375.0));}
float shadowAt(vec3 w,float ndl){vec4 p=uLVP*vec4(w,1.0);vec3 q=p.xyz/p.w*0.5+0.5;if(q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0||q.z>1.0)return 1.0;float b=uShadowP.y*(1.0+3.0*(1.0-ndl));float s=0.0;for(int i=-1;i<=1;i++){for(int j=-1;j<=1;j++){s+=step(q.z-b,unpackD(texture2D(uShadow,q.xy+vec2(float(i),float(j))*uShadowP.x)));}}return mix(1.0,s/9.0,uShadowP.z);}
void main(){if(uScanP.x>0.5&&scanD(vW)<0.0)discard;vec4 t=texture2D(uTex,vUV);float a=t.a*uOpacity;if(a<0.004)discard;vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;vec3 V=normalize(uCam-vW);
float ndl=max(dot(n,uLight),0.0);float sh=uShadowOn>0.5?shadowAt(vW+n*0.04,ndl):1.0;vec3 c=t.rgb*uColor*(mix(uGnd,uSky,n.y*0.5+0.5)+uLightC*ndl*sh);float f=smoothstep(uFog.x,uFog.y,vD);
if(uBloom>0.5){gl_FragColor=vec4(0.0,0.0,0.0,1.0);return;}gl_FragColor=vec4(grade(fogMix(c,f,V,uLight)),a);}`};
SH.blur={v:HEAD+`attribute vec2 aPos;varying vec2 vUV;void main(){vUV=aPos*0.5+0.5;gl_Position=vec4(aPos,0.0,1.0);}`,
f:HEAD+`uniform sampler2D uTex;uniform vec2 uDir;varying vec2 vUV;void main(){vec3 c=texture2D(uTex,vUV).rgb*0.2270270;
c+=texture2D(uTex,vUV+uDir*1.3846153).rgb*0.3162162;c+=texture2D(uTex,vUV-uDir*1.3846153).rgb*0.3162162;
c+=texture2D(uTex,vUV+uDir*3.2307692).rgb*0.0702702;c+=texture2D(uTex,vUV-uDir*3.2307692).rgb*0.0702702;gl_FragColor=vec4(c,1.0);}`};
SH.depth={v:HEAD+`attribute vec3 aPos;uniform mat4 uLVP,uM;varying vec3 vW;void main(){vec4 w=uM*vec4(aPos,1.0);vW=w.xyz;gl_Position=uLVP*w;}`,
f:HEAD+SCANU+`varying vec3 vW;void main(){if(uScanP.x>0.5&&scanD(vW)<0.0)discard;vec4 e=fract(gl_FragCoord.z*vec4(1.0,255.0,65025.0,16581375.0));e-=e.yzww*vec4(1.0/255.0,1.0/255.0,1.0/255.0,0.0);gl_FragColor=e;}`};
SH.post={v:HEAD+`attribute vec2 aPos;varying vec2 vUV;void main(){vUV=aPos*0.5+0.5;gl_Position=vec4(aPos,0.0,1.0);}`,
f:HEAD+`uniform float uVig,uGrain,uTime;uniform vec2 uRes;varying vec2 vUV;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
void main(){vec2 q=vUV-0.5;q.x*=uRes.x/max(uRes.y,1.0);float v=1.0-uVig*smoothstep(0.28,1.1,length(q)*1.3);float g=(h(floor(vUV*uRes)+fract(uTime*7.13)*91.7)-0.5)*uGrain;gl_FragColor=vec4(vec3(0.5*v*(1.0+g)),1.0);}`};
/* V1C·9: the cinematic final pass — the frame is rendered into a texture first, then: FXAA (the texture has no MSAA),
   tilt-shift depth of field (a diorama looks like a real place photographed), chromatic fringe towards the edges,
   lens ghosts and an anamorphic streak from the bright parts, vignette, grain and a letterbox. theme.cine turns it on. */
SH.cine={v:HEAD+`attribute vec2 aPos;varying vec2 vUV;void main(){vUV=aPos*0.5+0.5;gl_Position=vec4(aPos,0.0,1.0);}`,
f:HEAD+`uniform sampler2D uScene,uGlow;uniform vec2 uRes,uSunUV;uniform vec3 uRaysC;uniform float uTime,uVig,uGrain,uCA,uTilt,uTiltC,uTiltW,uFlare,uLetter,uGlowOn,uRays;varying vec2 vUV;
const vec3 LU=vec3(0.299,0.587,0.114);
float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
vec3 fxaa(vec2 uv,vec2 px){vec3 nw=texture2D(uScene,uv+vec2(-px.x,-px.y)).rgb,ne=texture2D(uScene,uv+vec2(px.x,-px.y)).rgb,sw=texture2D(uScene,uv+vec2(-px.x,px.y)).rgb,se=texture2D(uScene,uv+px).rgb,m=texture2D(uScene,uv).rgb;
 float a=dot(nw,LU),b=dot(ne,LU),c=dot(sw,LU),d=dot(se,LU),e=dot(m,LU);float lo=min(e,min(min(a,b),min(c,d))),hi=max(e,max(max(a,b),max(c,d)));
 vec2 dir=vec2(-((a+b)-(c+d)),(a+c)-(b+d));float red=max((a+b+c+d)*0.03125,0.0078125);float rc=1.0/(min(abs(dir.x),abs(dir.y))+red);dir=clamp(dir*rc,-8.0,8.0)*px;
 vec3 A=0.5*(texture2D(uScene,uv+dir*(-0.1666)).rgb+texture2D(uScene,uv+dir*0.1666).rgb);vec3 B=A*0.5+0.25*(texture2D(uScene,uv-dir*0.5).rgb+texture2D(uScene,uv+dir*0.5).rgb);
 float lb=dot(B,LU);return(lb<lo||lb>hi)?A:B;}
void main(){vec2 uv=vUV;if(uv.y<uLetter||uv.y>1.0-uLetter){gl_FragColor=vec4(0.0,0.0,0.0,1.0);return;}
 vec2 px=1.0/uRes;float r=clamp((abs(uv.y-uTiltC)-uTiltW)*uTilt*40.0,0.0,6.0);vec3 c;
 if(r<0.35){c=fxaa(uv,px);}else{c=texture2D(uScene,uv).rgb;for(int i=0;i<24;i++){float fi=float(i);float an=fi*2.39996;float rr=sqrt((fi+0.5)/24.0)*r;c+=texture2D(uScene,uv+vec2(cos(an),sin(an))*rr*px).rgb;}c/=25.0;}
 vec2 q=uv-0.5;float e2=dot(q,q);
 if(uCA>0.0){vec2 o=q*e2*uCA*0.03;c.r=mix(c.r,texture2D(uScene,uv+o).r,0.8);c.b=mix(c.b,texture2D(uScene,uv-o).b,0.8);}
 if(uFlare>0.0&&uGlowOn>0.5){vec2 g=vec2(1.0)-uv;vec3 f=texture2D(uGlow,0.5+(g-0.5)*0.55).rgb*vec3(1.0,0.62,0.32)+texture2D(uGlow,0.5+(g-0.5)*1.35).rgb*vec3(0.32,0.55,1.0)*0.75+texture2D(uGlow,0.5-(g-0.5)*0.35).rgb*vec3(0.55,0.9,0.75)*0.5;
  vec3 st=vec3(0.0);for(int i=1;i<=7;i++){float o=float(i)*0.042;st+=texture2D(uGlow,uv+vec2(o,0.0)).rgb+texture2D(uGlow,uv-vec2(o,0.0)).rgb;}
  c+=(f*0.18+st*0.075*vec3(0.55,0.72,1.0))*uFlare;}
 /* V1C·13: crepuscular rays — march towards the sun over the bright sky around it; whatever stands in front of the sun
    (a crane, a mast, a tree) leaves its dark shaft */
 if(uRays>0.0){vec2 asp=vec2(uRes.x/max(uRes.y,1.0),1.0);vec2 stp=(uv-uSunUV)/36.0;vec2 sp=uv;float acc=0.0,w=1.0;
  for(int i=0;i<36;i++){sp-=stp;vec2 cl=clamp(sp,vec2(0.001),vec2(0.999));float b=max(dot(texture2D(uScene,cl).rgb,LU)-0.42,0.0);acc+=b*w*(1.0-smoothstep(0.0,0.55,length((cl-uSunUV)*asp)));w*=0.965;}
  c+=uRaysC*acc*uRays*0.075;}
 vec2 qa=q;qa.x*=uRes.x/max(uRes.y,1.0);c*=1.0-uVig*smoothstep(0.28,1.1,length(qa)*1.3);
 c*=1.0+(h(floor(uv*uRes)+fract(uTime*7.13)*91.7)-0.5)*uGrain;gl_FragColor=vec4(c,1.0);}`};
SH.comp={v:SH.blur.v,f:HEAD+`uniform sampler2D uTex,uTex2;uniform float uK,uK2;varying vec2 vUV;void main(){vec3 c=texture2D(uTex,vUV).rgb*uK+texture2D(uTex2,vUV).rgb*uK2;gl_FragColor=vec4(c,1.0);}`};

/* ───────────── engine ───────────── */
let ENGINE_ID=0;
let _supported=null;function supported(){if(_supported!==null)return _supported;try{const c=document.createElement('canvas');const g=window.WebGLRenderingContext&&(c.getContext('webgl')||c.getContext('experimental-webgl'));_supported=!!g;if(g){const l=g.getExtension('WEBGL_lose_context');if(l)l.loseContext()}}catch(e){_supported=false}return _supported}
BM3D.supported=supported;
const DEFAULT_THEME={
  bg:'#050c16',fog:'#050c16',fogNear:60,fogFar:240,sky:'#3b5873',gnd:'#0b1420',light:[-.45,.8,.38],lightC:'#fff2e0',lightK:.95,rim:.55,rimC:'#3fd6ff',spec:.25,
  bloom:.85,emisBoost:1.4
};
class Obj{
  constructor(g,mat){this.geo=g;this.mat=mat||{};this.position=[0,0,0];this.rotation=[0,0,0];this.scale=[1,1,1];this.children=[];this.parent=null;this.visible=true;this.world=M4.ident();this.local=M4.ident();this.dirty=true;this.pickable=false;this.userData={};this.order=0;this.hi=0}
  add(o){if(o.parent)o.parent.remove(o);o.parent=this;this.children.push(o);return o}
  remove(o){const i=this.children.indexOf(o);if(i>=0)this.children.splice(i,1);o.parent=null}
  set(p,r,s){if(p)this.position=p.slice();if(r)this.rotation=r.slice();if(s)this.scale=typeof s==='number'?[s,s,s]:s.slice();this.dirty=true;return this}
  update(parentWorld,force){const changed=this.dirty||force;if(changed){this.local=M4.trs(this.position,this.rotation,this.scale);this.world=parentWorld?M4.mul(parentWorld,this.local):this.local;this.nmat=M4.normal3(this.world);this.dirty=false}
    for(const c of this.children)c.update(this.world,changed);}
  traverse(fn){fn(this);for(const c of this.children)c.traverse(fn)}
}
BM3D.Obj=Obj;

class Engine{
  constructor(canvas,opt){
    opt=opt||{};this.id=++ENGINE_ID;this.canvas=canvas;this.opt=opt;this.theme=Object.assign({},DEFAULT_THEME,opt.theme||{});
    const attrs={antialias:opt.antialias!==false,alpha:!!opt.alpha,premultipliedAlpha:true,preserveDrawingBuffer:!!opt.preserve,powerPreference:'high-performance',depth:true};
    const gl=canvas.getContext('webgl',attrs)||canvas.getContext('experimental-webgl',attrs);
    if(!gl)throw new Error('WebGL unavailable');
    this.gl=gl;this.ext={deriv:gl.getExtension('OES_standard_derivatives'),uint:gl.getExtension('OES_element_index_uint')};
    this.scene=new Obj(null,null);this.time=0;this.dt=0;this.running=false;this.visible=true;this.active=true;this.frameFns=[];this.labels=[];
    this.cam={fov:opt.fov||38,near:opt.near||.5,far:opt.far||900,eye:[30,30,30],target:[0,0,0],up:[0,1,0]};
    this.dprMax=opt.dprMax||2;this.dprBase=this.dprMax;this.dpr=Math.min(window.devicePixelRatio||1,this.dprMax);this._q=null;this.minDpr=Math.max(1,opt.minDpr||1);   /* 1C88: never fewer pixels than the screen shows (a stretched frame is a blurred one) */this.bloomOn=opt.bloom!==false;this.sky=opt.sky||null;
    this.progs={};this.gen=1;this._errs=0;this._perf={n:0,t:0};this.lastInteract=0;this.labelLayer=opt.labelLayer||null;
    this._initGL();this._observe();
    canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();this.lost=true},false);
    canvas.addEventListener('webglcontextrestored',()=>{this.lost=false;this.gen++;this.progs={};this._initGL();},false);
  }
  _initGL(){const gl=this.gl;this.quad=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,this.quad);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);this.fbo=null;this.resize(true)}
  prog(name){if(this.progs[name])return this.progs[name];const gl=this.gl,src=SH[name];
    const mk=(type,s)=>{const sh=gl.createShader(type);gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS)){const log=gl.getShaderInfoLog(sh);console.warn('BM3D shader',name,log);throw new Error('Shader '+name+': '+log)}return sh};
    const p=gl.createProgram();gl.attachShader(p,mk(gl.VERTEX_SHADER,src.v));gl.attachShader(p,mk(gl.FRAGMENT_SHADER,src.f));gl.linkProgram(p);
    if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw new Error('Link '+name+': '+gl.getProgramInfoLog(p));
    const info={p,u:{},a:{}};const nu=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);for(let i=0;i<nu;i++){const u=gl.getActiveUniform(p,i);info.u[u.name.replace(/\[0\]$/,'')]=gl.getUniformLocation(p,u.name)}
    const na=gl.getProgramParameter(p,gl.ACTIVE_ATTRIBUTES);for(let i=0;i<na;i++){const a=gl.getActiveAttrib(p,i);info.a[a.name]=gl.getAttribLocation(p,a.name)}
    this.progs[name]=info;return info}
  upload(g){const gl=this.gl;g._gpu=g._gpu||{};const key=this.id+':'+this.gen;if(g._gpu[key]&&!g._dirty)return g._gpu[key];
    const old=g._gpu[key];
    const mk=(arr,target)=>{const b=gl.createBuffer();gl.bindBuffer(target||gl.ARRAY_BUFFER,b);gl.bufferData(target||gl.ARRAY_BUFFER,arr,g._dynamic?gl.DYNAMIC_DRAW:gl.STATIC_DRAW);return b};
    if(old)for(const k in old.b)gl.deleteBuffer(old.b[k]);
    const r={b:{}};r.b.aPos=mk(g.pos);if(g.nrm)r.b.aNrm=mk(g.nrm);if(g.col)r.b.aCol=mk(g.col);if(g.uv)r.b.aUV=mk(g.uv);if(g.vel)r.b.aVel=mk(g.vel);if(g.corner)r.b.aCorner=mk(g.corner);if(g.spr)r.b.aSpr=mk(g.spr);
    if(g.idx){r.b.idx=mk(g.idx,gl.ELEMENT_ARRAY_BUFFER);r.itype=g.idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT}r.count=g.idx?g.idx.length:g.pos.length/3;g._gpu[key]=r;g._dirty=false;return r}
  mesh(g,mat){const o=new Obj(g,Object.assign({type:'std',color:'#ffffff',opacity:1,blend:'opaque'},mat||{}));return o}
  group(){return new Obj(null,null)}
  add(o){return this.scene.add(o)}
  remove(o){if(o&&o.parent)o.parent.remove(o)}
  onFrame(fn){this.frameFns.push(fn);return()=>{const i=this.frameFns.indexOf(fn);if(i>=0)this.frameFns.splice(i,1)}}
  /* ── sizing / visibility ── */
  _observe(){const c=this.canvas;if(window.ResizeObserver){this._ro=new ResizeObserver(()=>{this._cleared=false;this.resize();
      // 1C80: the same when the window is re-sized — the emptied canvas is drawn again before it is shown
      const ex=window.BM3D&&BM3D.exclusive;if(this._cleared&&this.running&&this._last&&this.visible&&!document.hidden&&this.active&&c.offsetParent!==null&&(!ex||ex===this)){this._cleared=false;try{this.renderFrame()}catch(e){}}});this._ro.observe(c)}else window.addEventListener('resize',()=>this.resize());
    if(window.IntersectionObserver){this._io=new IntersectionObserver(es=>{for(const e of es)this.visible=e.isIntersecting;if(this.visible)this._kick()},{threshold:0});this._io.observe(c)}
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)this._kick()})}
  resize(force){const c=this.canvas,w=Math.max(1,c.clientWidth),h=Math.max(1,c.clientHeight);const W=Math.round(w*this.dpr),H=Math.round(h*this.dpr);
    if(!force&&c.width===W&&c.height===H)return;c.width=W;c.height=H;this.w=w;this.h=h;this._fboSize=null;this._cleared=true}
  setActive(on){this.active=!!on;if(on)this._kick()}
  _kick(){if(this.running&&!this._raf&&this.active)this._raf=requestAnimationFrame(t=>this._loop(t))}
  start(){if(this.running)return;this.running=true;this._last=performance.now();this._kick()}
  stop(){this.running=false;if(this._raf)cancelAnimationFrame(this._raf);this._raf=0}
  _loop(ts){this._raf=0;if(!this.running)return;const ex=window.BM3D&&BM3D.exclusive;const vis=this.visible&&!document.hidden&&this.active&&this.canvas.offsetParent!==null&&(!ex||ex===this);
    if(!vis){this._last=ts;setTimeout(()=>this._kick(),400);return}
    const dt=Math.min(.05,Math.max(0,(ts-(this._last||ts))/1000));this._last=ts;this.dt=dt;this.time+=dt;
    try{this.renderFrame()}catch(e){console.warn('BM3D frame',e);if(++this._errs>5){this.stop();return}}
    /* 1C80: when the quality or the resolution steps down the canvas is re-sized, which empties it — draw it
       again at once (on a slow PC the picture went black until the next frame, exactly when frames are slow) */
    this._cleared=false;this._perfCheck(dt);this._govern(ts);if(this._cleared){this._cleared=false;try{this.renderFrame()}catch(e){}}
    this._raf=requestAnimationFrame(t=>this._loop(t))}
  _govern(ts){const g=this._gov||(this._gov={n:0,t:0,fast:0,prev:0});const raw=g.prev?ts-g.prev:0;g.prev=ts;if(!raw||raw>400)return;const q=this.quality;
    /* 1C81: the first look comes after 16 frames (was 40) and a very slow start drops two steps at once, so a film that
       starts too heavy for the PC settles within a second instead of stuttering for several; the level it settles on is
       remembered for this graphics card, so the next 3D view starts there straight away */
    g.n++;g.t+=raw;const early=!g.seen;if(g.n<(early?16:40))return;const avg=g.t/g.n;g.n=0;g.t=0;g.seen=true;const since=performance.now()-(this._qAt||0);
    if(avg>30&&q>0&&since>(early?500:1500)){this._qMax=q;this.quality=q-(avg>55&&q>1?2:1);g.fast=0;this._learn()}
    else if(avg<13&&q<Math.min(3,this._qMax)&&since>6000){if(++g.fast>=3){this.quality=q+1;g.fast=0;this._learn()}}else g.fast=0}
  _learn(){try{localStorage.setItem('bm3d_qlearn',JSON.stringify({gpu:this.gpu||'',q:this._q,at:Date.now()}))}catch(e){}}
  /* V1C quality ladder — 3 full (shadows 2048, bloom, grade, grain) · 2 shadows 1024 · 1 no shadows / grain, 1× pixels
     · 0 no bloom / post, reduced pixels. Starts from the GPU, then follows the measured frame time. */
  _tier(){let q=3;try{const gl=this.gl,x=gl.getExtension('WEBGL_debug_renderer_info');const r=x?String(gl.getParameter(x.UNMASKED_RENDERER_WEBGL)||''):'';this.gpu=r;
      if(/SwiftShader|llvmpipe|softpipe|Basic Render|Microsoft Basic|Mesa Offscreen|Software/i.test(r))q=0;
      else if(/Intel.*(GMA|HD Graphics( [2-5]\d{2,3})?\b(?! ?[6-9]\d{2})|G41|Q45)|Mali-[T4]|Adreno \(TM\) [2-4]\d\d|PowerVR/i.test(r))q=1;
      else if(/Intel|Mali|Adreno|Apple GPU|Radeon\(TM\) Graphics|Radeon Vega|Radeon Graphics/i.test(r))q=2;   // 1C81: AMD built-in graphics as Intel's
      const mem=navigator.deviceMemory||8,cores=navigator.hardwareConcurrency||8;if(mem<=4||cores<=4)q=Math.min(q,2);if(mem<=2)q=Math.min(q,1)}catch(e){q=2}
    // 1C81: start from the level this graphics card settled on last time (within 30 days)
    try{const L=JSON.parse(localStorage.getItem('bm3d_qlearn')||'null');if(L&&L.gpu===(this.gpu||'')&&/^[0-3]$/.test(String(L.q))&&Date.now()-(L.at||0)<2592e6)q=Math.min(q,+L.q)}catch(e){}
    try{const f=localStorage.getItem('bm3d_quality');if(f!==null&&/^[0-3]$/.test(f))q=+f}catch(e){}return q}
  get quality(){if(this._q===null){this._q=this._tier();this._qMax=3;this._applyQ()}return this._q}
  set quality(q){q=Math.max(0,Math.min(3,q|0));if(q===this._q)return;this._q=q;this._applyQ()}
  _applyQ(){const q=this._q;const want=q>=2?this.dprBase:q===1?Math.min(this.dprBase,1.5):1;   /* 1C88: a slower card gives up shadows and effects first, sharpness last */this.dprMax=want;this.minDpr=Math.min(this.minDpr,want);
    this.dpr=Math.min(window.devicePixelRatio||1,want);if(this.w)this.resize(true);this._qAt=performance.now()}
  _perfCheck(dt){const p=this._perf;p.n++;p.t+=dt;if(p.n>=(this._perfSeen?60:16)){const avg=p.t/p.n;p.n=0;p.t=0;this._perfSeen=true;
      // V1B: react quickly to a slow first second, and never step back up after a drop (re-sizing
      // the canvas back and forth was itself a visible stutter)
      if(avg>0.034&&this.dpr>this.minDpr){this.dpr=Math.max(this.minDpr,this.dpr-(avg>0.06?.5:.25));this.dprMax=this.dpr;this.resize(true)}
      else if(avg<0.018&&this.dpr<Math.min(window.devicePixelRatio||1,this.dprMax)){this.dpr=Math.min(Math.min(window.devicePixelRatio||1,this.dprMax),this.dpr+.25);this.resize(true)}}}
  /* ── camera ── */
  matrices(){const c=this.cam,aspect=(this.w||1)/(this.h||1);this.P=M4.persp(c.fov*Math.PI/180,aspect,c.near,c.far);this.V=M4.lookAt(c.eye,c.target,c.up);this.VP=M4.mul(this.P,this.V);this.invVP=M4.invert(this.VP)}
  project(p){const v=this.VP;if(!v)return{x:0,y:0,visible:false};const x=p[0],y=p[1],z=p[2];const cw=v[3]*x+v[7]*y+v[11]*z+v[15];const cx=(v[0]*x+v[4]*y+v[8]*z+v[12])/cw,cy=(v[1]*x+v[5]*y+v[9]*z+v[13])/cw,cz=(v[2]*x+v[6]*y+v[10]*z+v[14])/cw;
    return{x:(cx*.5+.5)*this.w,y:(1-(cy*.5+.5))*this.h,depth:cz,visible:cw>0&&cz<1&&Math.abs(cx)<1.25&&Math.abs(cy)<1.25,w:cw}}
  ray(px,py){const r=this.canvas.getBoundingClientRect();const nx=((px-r.left)/r.width)*2-1,ny=1-((py-r.top)/r.height)*2;const a=M4.point(this.invVP,[nx,ny,-1]),b=M4.point(this.invVP,[nx,ny,1]);return{o:a,d:V3.norm(V3.sub(b,a))}}
  pick(px,py,filter){if(!this.invVP)return null;const ray=this.ray(px,py);let best=null;
    this.scene.traverse(o=>{if(!o.visible||!o.pickable||!o.geo&&!o.hitBox)return;if(filter&&!filter(o))return;let p=o;while(p){if(!p.visible)return;p=p.parent}
      const inv=M4.invert(o.world);const lo=M4.point(inv,ray.o),ld=V3.norm(M4.dir(inv,ray.d));const mn=o.hitBox?o.hitBox.min:o.geo.min,mx=o.hitBox?o.hitBox.max:o.geo.max;
      let t0=-Infinity,t1=Infinity;for(let k=0;k<3;k++){if(Math.abs(ld[k])<1e-9){if(lo[k]<mn[k]||lo[k]>mx[k])return;continue}let a=(mn[k]-lo[k])/ld[k],b=(mx[k]-lo[k])/ld[k];if(a>b){const s=a;a=b;b=s}t0=Math.max(t0,a);t1=Math.min(t1,b);if(t0>t1)return}
      if(t1<0)return;const hitL=V3.add(lo,V3.scale(ld,Math.max(t0,0)));const hitW=M4.point(o.world,hitL);const dist=V3.dist(hitW,ray.o);if(!best||dist<best.dist)best={obj:o,point:hitW,dist}});return best}
  /* ── labels: {el, pos:[x,y,z] | ()=>[x,y,z], obj?, offset:[dx,dy], hideBehind} ── */
  label(el,pos,opt){const L=Object.assign({el,pos,off:[0,0]},opt||{});this.labels.push(L);if(this.labelLayer&&!el.parentNode)this.labelLayer.append(el);return L}
  clearLabels(){for(const L of this.labels)L.el.remove();this.labels=[]}
  _labels(){const placed=[];const order=this.labels.some(L=>L.collide)?this.labels.slice().sort((a,b)=>(b.prio||0)-(a.prio||0)):this.labels;
    // 1C85: the size of the label layer read once, before any label moves (read after each move it forced a layout per label)
    const LW=this.labelLayer&&this.labels.length?this.labelLayer.clientWidth:0,LH=LW?this.labelLayer.clientHeight:0;
    for(const L of order){let p=typeof L.pos==='function'?L.pos():L.pos;if(L.obj){p=M4.point(L.obj.world,p||[0,0,0])}
      const q=this.project(p);let show=q.visible&&(!L.when||L.when());
      // 1C81: a label that must be read whole is hidden while any part of it would be cut by the edge of the view
      if(show&&L.inside&&this.labelLayer){if(!L.w||!L.h){const m=L.el.firstElementChild||L.el;const r=m.getBoundingClientRect();L.w=r.width||m.offsetWidth||0;L.h=r.height||m.offsetHeight||0}
        const ax=L.ax==null?.5:L.ax,ay=L.ay==null?1:L.ay,vw=LW,vh=LH;
        if(L.w&&vw&&(q.x-L.w*ax<6||q.x+L.w*(1-ax)>vw-6||q.y-L.h*ay<6||q.y+L.h*(1-ay)>vh-6))show=false}
      if(show&&L.collide){if(!L.w){L.el.style.display='';const m=L.self||!L.el.firstElementChild?L.el:L.el.firstElementChild;const r=m.getBoundingClientRect();L.w=r.width||m.offsetWidth;L.h=r.height||m.offsetHeight;if(!L.w){L.w=120;L.h=30}if(L.shown===false)L.el.style.display='none'}   // 1C82: measured, then hidden again if it was
        const ax=L.ax==null?.5:L.ax,ay=L.ay==null?1:L.ay;const rx=q.x-L.w*ax,ry=q.y-L.h*ay;const hit=placed.some(r=>rx<r[0]+r[2]+4&&rx+L.w+4>r[0]&&ry<r[1]+r[3]+3&&ry+L.h+3>r[1]);if(hit)show=false;else placed.push([rx,ry,L.w,L.h])}if(L.shown!==show){L.el.style.display=show?'':'none';L.shown=show}if(!show)continue;
      const x=Math.round(q.x+(L.off[0]||0)),y=Math.round(q.y+(L.off[1]||0));if(L.x!==x||L.y!==y){L.el.style.transform=`translate3d(${x}px,${y}px,0)`;L.x=x;L.y=y}
      const z=Math.round((1-q.depth)*2000);if(L.z!==z){L.el.style.zIndex=String(z);L.z=z}}}
  /* ── rendering ── */
  _fbos(){const gl=this.gl,W=this.canvas.width,H=this.canvas.height;const key=W+'x'+H;if(this._fboSize===key&&this.fbo)return;this._fboSize=key;
    const mkTex=(w,h)=>{const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);return t};
    const mkFbo=(w,h,depth)=>{const tex=mkTex(w,h),fb=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0);let rb=null;if(depth){rb=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,rb);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,w,h);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,rb)}gl.bindFramebuffer(gl.FRAMEBUFFER,null);return{fb,tex,rb,w,h}};
    if(this.fbo)for(const f of Object.values(this.fbo)){gl.deleteFramebuffer(f.fb);gl.deleteTexture(f.tex);if(f.rb)gl.deleteRenderbuffer(f.rb)}
    const bw=Math.max(2,W>>1),bh=Math.max(2,H>>1),qw=Math.max(2,W>>2),qh=Math.max(2,H>>2);
    this.fbo={main:mkFbo(bw,bh,true),a:mkFbo(bw,bh,false),b:mkFbo(bw,bh,false),qa:mkFbo(qw,qh,false),qb:mkFbo(qw,qh,false)}}
  _sceneFbo(){const gl=this.gl,W=this.canvas.width,H=this.canvas.height,key=W+'x'+H;if(this._scn&&this._scnKey===key)return this._scn;
    if(this._scn){gl.deleteFramebuffer(this._scn.fb);gl.deleteTexture(this._scn.tex);gl.deleteRenderbuffer(this._scn.rb)}
    const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,W,H,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    for(const [k,v] of [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);
    const fb=gl.createFramebuffer(),rb=gl.createRenderbuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0);
    // depth + stencil: 24-bit depth on every GPU (16-bit depth makes distant surfaces fight)
    gl.bindRenderbuffer(gl.RENDERBUFFER,rb);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_STENCIL,W,H);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_STENCIL_ATTACHMENT,gl.RENDERBUFFER,rb);
    const ok=gl.checkFramebufferStatus(gl.FRAMEBUFFER)===gl.FRAMEBUFFER_COMPLETE;gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    if(!ok){gl.deleteFramebuffer(fb);gl.deleteTexture(tex);gl.deleteRenderbuffer(rb);this._scn=null;throw new Error('no scene target')}
    this._scnKey=key;this._scn={fb,tex,rb,w:W,h:H};return this._scn}
  _common(info,bloom){const gl=this.gl,t=this.theme,u=info.u;
    if(u.uP)gl.uniformMatrix4fv(u.uP,false,this.P);if(u.uV)gl.uniformMatrix4fv(u.uV,false,this.V);
    if(u.uFogC)gl.uniform3fv(u.uFogC,color(t.fog));if(u.uFog)gl.uniform2f(u.uFog,t.fogNear,t.fogFar);if(u.uBloom)gl.uniform1f(u.uBloom,bloom?1:0);
    if(u.uLight)gl.uniform3fv(u.uLight,V3.norm(t.light));if(u.uLightC)gl.uniform3fv(u.uLightC,V3.scale(color(t.lightC),t.lightK));if(u.uSky)gl.uniform3fv(u.uSky,color(t.sky));if(u.uGnd)gl.uniform3fv(u.uGnd,color(t.gnd));
    if(u.uCam)gl.uniform3fv(u.uCam,this.cam.eye);if(u.uRimC)gl.uniform3fv(u.uRimC,color(t.rimC));if(u.uTime)gl.uniform1f(u.uTime,this.time);if(u.uEmisBoost)gl.uniform1f(u.uEmisBoost,t.emisBoost);
    if(u.uFogS)gl.uniform3fv(u.uFogS,color(t.fogSun||t.fog));if(u.uHorC)gl.uniform3fv(u.uHorC,color(t.hor||t.fog));if(u.uPbr)gl.uniform1f(u.uPbr,t.pbr?1:0);if(u.uAo)gl.uniform1f(u.uAo,t.ao||0);
    if(u.uScan){const S=this.scan,on=!!(S&&S.on),c=on&&S.c?S.c:[0,0,0];gl.uniform4f(u.uScan,c[0],c[1],c[2],on?S.r:0)}   // 1C89: the scan of the opening film
    if(u.uScanC){const S=this.scan||{},P=this.ping;gl.uniform3fv(u.uScanC,color(S.color||(P&&P.color)||'#1d4fb8'));gl.uniform3fv(u.uScanBg,color(S.bg||t.bg||'#ffffff'));
      const pc=P&&P.c?P.c:[0,0,0];gl.uniform4f(u.uPing,pc[0],pc[1],pc[2],P?P.r||0:0);gl.uniform2f(u.uPingP,P&&P.k>0?P.k:0,P&&P.w?P.w:8)}
    if(u.uClay){const C=t.clay;const c=C?color(C.tint||'#ffffff'):[1,1,1];gl.uniform4f(u.uClay,c[0],c[1],c[2],C?(C.k||0):0)}   // 1C88: models in one clay
    if(u.uGrade){const G=t.grade;gl.uniform4f(u.uGrade,G?(G.exposure||1):1,G?(G.contrast||1):1,G?(G.sat==null?1:G.sat):1,G?(G.knee?2:1):0);gl.uniform3fv(u.uLift,G&&G.lift?G.lift:[0,0,0]);gl.uniform3fv(u.uGain,G&&G.gain?G.gain:[1,1,1])}
    if(u.uShadow){const on=!!(this.LVP&&t.shadow&&!bloom);gl.uniform1f(u.uShadowOn,on?1:0);gl.activeTexture(gl.TEXTURE3);gl.bindTexture(gl.TEXTURE_2D,on?this._sh.tex:this._dummy());gl.uniform1i(u.uShadow,3);gl.activeTexture(gl.TEXTURE0);
      if(on){gl.uniformMatrix4fv(u.uLVP,false,this.LVP);gl.uniform3f(u.uShadowP,1/this._sh.size,t.shadow.bias||.0015,t.shadow.strength==null?.85:t.shadow.strength)}}}
  _dummy(){const gl=this.gl;if(this._dum)return this._dum;const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);this._dum=t;return t}
  _shadowPass(opq,Q){const gl=this.gl,t=this.theme,S=t.shadow;const size=Q>=3?(S.size||2048):Math.min(1024,S.size||2048);
    if(!this._sh||this._sh.size!==size){if(this._sh){gl.deleteFramebuffer(this._sh.fb);gl.deleteTexture(this._sh.tex);gl.deleteRenderbuffer(this._sh.rb)}
      const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,size,size,0,gl.RGBA,gl.UNSIGNED_BYTE,null);['TEXTURE_MIN_FILTER','TEXTURE_MAG_FILTER'].forEach(k=>gl.texParameteri(gl.TEXTURE_2D,gl[k],gl.NEAREST));['TEXTURE_WRAP_S','TEXTURE_WRAP_T'].forEach(k=>gl.texParameteri(gl.TEXTURE_2D,gl[k],gl.CLAMP_TO_EDGE));
      const fb=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0);const rb=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,rb);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,size,size);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,rb);this._sh={fb,tex,rb,size}}
    const L=V3.norm(t.light),c=typeof S.center==='function'?S.center():(S.center||[0,0,0]),R=S.radius||60;const eye=V3.add(c,V3.scale(L,R*2));const up=Math.abs(L[1])>.98?[0,0,1]:[0,1,0];
    this.LVP=M4.mul(M4.ortho(-R,R,-R,R,.1,R*4.5),M4.lookAt(eye,c,up));
    gl.bindFramebuffer(gl.FRAMEBUFFER,this._sh.fb);gl.viewport(0,0,size,size);gl.clearColor(1,1,1,1);gl.depthMask(true);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);
    const info=this.prog('depth');gl.useProgram(info.p);this._curProg=null;gl.uniformMatrix4fv(info.u.uLVP,false,this.LVP);
    {const S=this.scan,on=!!(S&&S.on),c=on&&S.c?S.c:[0,0,0];if(info.u.uScan)gl.uniform4f(info.u.uScan,c[0],c[1],c[2],on?S.r:0);if(info.u.uScanP)gl.uniform4f(info.u.uScanP,on?1:0,0,0,0)}
    for(const o of opq){const m=o.mat;if(m.type!=='std'||m.castShadow===false||o.geo.mode==='lines')continue;const r=this.upload(o.geo);this._attr(info,'aPos',r.b.aPos,3);gl.uniformMatrix4fv(info.u.uM,false,o.world);
      if(r.b.idx){gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,r.b.idx);if(r.itype===gl.UNSIGNED_INT&&!this.ext.uint)continue;gl.drawElements(gl.TRIANGLES,r.count,r.itype,0)}else gl.drawArrays(gl.TRIANGLES,0,r.count)}}
  _attr(info,name,buf,size){const gl=this.gl,loc=info.a[name];if(loc===undefined||loc<0)return;if(buf){gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,0,0)}else{gl.disableVertexAttribArray(loc);if(size===4)gl.vertexAttrib4f(loc,1,1,1,info===this.progs.std?0:1);else if(size===3)gl.vertexAttrib3f(loc,0,1,0);else gl.vertexAttrib2f(loc,0,0)}}
  _draw(o,bloom){const gl=this.gl,m=o.mat,type=m.type;if(bloom&&m.noBloom)return;
    if(bloom&&(m.blend==='alpha'||m.blend==='premul')&&!m.bloomK)return;
    const info=this.prog(type);gl.useProgram(info.p);if(this._curProg!==info){this._curProg=info;this._common(info,bloom)}
    const g=o.geo,r=this.upload(g),u=info.u;
    this._attr(info,'aPos',r.b.aPos,3);this._attr(info,'aNrm',r.b.aNrm,3);this._attr(info,'aCol',r.b.aCol,4);this._attr(info,'aUV',r.b.aUV,2);this._attr(info,'aVel',r.b.aVel,3);this._attr(info,'aCorner',r.b.aCorner,2);this._attr(info,'aSpr',r.b.aSpr,4);
    if(u.uM)gl.uniformMatrix4fv(u.uM,false,o.world);if(u.uN)gl.uniformMatrix3fv(u.uN,false,o.nmat||M4.normal3(o.world));
    if(u.uColor)gl.uniform3fv(u.uColor,o._col||(o._col=color(m.color)));if(u.uOpacity)gl.uniform1f(u.uOpacity,m.opacity==null?1:m.opacity);
    if(u.uEmis)gl.uniform3fv(u.uEmis,m.emissive?color(m.emissive).map(v=>v*(m.emissiveK==null?1:m.emissiveK)):[0,0,0]);if(u.uRim)gl.uniform1f(u.uRim,m.rim==null?this.theme.rim:m.rim);if(u.uSpec)gl.uniform1f(u.uSpec,m.spec==null?(type==='water'?1:this.theme.spec):m.spec);
    if(u.uMetal){const t=this.theme;gl.uniform1f(u.uMetal,m.metal==null?(t.metal||0):m.metal);gl.uniform1f(u.uRough,m.rough==null?(t.rough==null?.55:t.rough):m.rough);gl.uniform1f(u.uDetail,m.detail==null?(t.detail||0):m.detail);gl.uniform1f(u.uPanel,m.panel||t.panel||2)}
    if(u.uCorr)gl.uniform1f(u.uCorr,m.corr||0);if(u.uClayK)gl.uniform1f(u.uClayK,m.noClay?0:1);
    if(u.uScanP){const S=this.scan,on=!!(S&&S.on)&&!m.noScan;gl.uniform4f(u.uScanP,on?1:0,on?(S.rim||12):0,on?(S.holo==null?1:S.holo):0,on?(S.glow==null?1:S.glow):0)}
    if(u.uHi)gl.uniform1f(u.uHi,o.hi||0);if(u.uBloomK)gl.uniform1f(u.uBloomK,m.bloomK==null?1:m.bloomK);if(u.uAdd)gl.uniform1f(u.uAdd,m.blend==='add'?1:0);
    if(type==='flow'){gl.uniform3fv(u.uColor2,color(m.color2||m.color));gl.uniform1f(u.uSpeed,m.speed==null?4:m.speed);gl.uniform1f(u.uDash,m.dash||3);gl.uniform1f(u.uDuty,m.duty==null?.35:m.duty);gl.uniform1f(u.uBase,m.base==null?.18:m.base);gl.uniform1f(u.uLen,g.length||1);gl.uniform1f(u.uEdge,m.edge==null?1:m.edge);gl.uniform1f(u.uHead,m.head||0);if(u.uCut)gl.uniform1f(u.uCut,m.cut||0)}
    if(type==='sprite'){gl.uniform1f(u.uScale,m.scale||1);gl.uniform3fv(u.uGrav,m.grav||[0,0,0]);gl.uniform1f(u.uCore,m.core||0);gl.uniform1f(u.uSoft,m.soft||2);if(u.uNoFog)gl.uniform1f(u.uNoFog,m.noFog?1:0)}
    if(type==='ground'){gl.uniform3fv(u.uLineC,color(m.lineC||'#1f6f8b'));gl.uniform3fv(u.uLineC2,color(m.lineC2||m.lineC||'#2fb7d6'));gl.uniform1f(u.uCell,m.cell||2);gl.uniform1f(u.uMajor,m.major||5);gl.uniform1f(u.uFade,m.fade||120);gl.uniform2fv(u.uCenter,m.center||[0,0]);gl.uniform1f(u.uLineK,m.lineK==null?1:m.lineK)}
    if(type==='water'){gl.uniform3fv(u.uDeep,color(m.deep||'#06263a'));gl.uniform3fv(u.uShallow,color(m.shallow||'#0e5a78'));gl.uniform3fv(u.uSkyC,color(m.skyC||'#4aa6c8'));gl.uniform1f(u.uAmp,m.amp==null?.18:m.amp);if(u.uGlit)gl.uniform1f(u.uGlit,m.glitter||0);if(u.uMicro)gl.uniform1f(u.uMicro,this.quality>=1?(m.micro||0):0);if(u.uMicroS)gl.uniform1f(u.uMicroS,m.microS||1);if(u.uCells)gl.uniform1f(u.uCells,m.cells||0);if(u.uCellS)gl.uniform1f(u.uCellS,m.cellS||.06)}
    if((type==='tex'||type==='decal')&&m.tex){gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,this._tex(m));gl.uniform1i(u.uTex,0)}
    // state
    const blend=m.blend||'opaque';if(bloom){gl.disable(gl.BLEND);if(blend==='add'){gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE)}}
    else if(blend==='add'){gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE)}else if(blend==='alpha'){gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA)}
    else if(blend==='premul'){gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)}   // 1C75: shaders that give colour × alpha (flow, tex) over a light ground
    else gl.disable(gl.BLEND);
    gl.depthMask(m.depthWrite!==undefined?!!m.depthWrite:blend==='opaque');if(m.depthTest===false)gl.disable(gl.DEPTH_TEST);else gl.enable(gl.DEPTH_TEST);
    if(m.cull===false||type==='sprite'||type==='flow'||type==='tex'||type==='decal'||type==='ground'||type==='water')gl.disable(gl.CULL_FACE);else{gl.enable(gl.CULL_FACE);gl.cullFace(gl.BACK)}
    const mode=g.mode==='lines'?gl.LINES:gl.TRIANGLES;
    if(r.b.idx){gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,r.b.idx);if(r.itype===gl.UNSIGNED_INT&&!this.ext.uint)return;gl.drawElements(mode,r.count,r.itype,0)}else gl.drawArrays(mode,0,r.count)}
  _tex(m){const gl=this.gl;const key='_t'+this.id+'_'+this.gen;let t=m[key];if(!t||m.texDirty){if(!t){t=gl.createTexture();m[key]=t}gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,m.tex);
      // V1C·14: printed signs seen at an angle stay sharp — mipmaps (power-of-two pictures) and anisotropic filtering
      const pot=v=>v>0&&(v&(v-1))===0,mip=m.mip&&pot(m.tex.width)&&pot(m.tex.height);if(mip){gl.generateMipmap(gl.TEXTURE_2D);const an=gl.getExtension('EXT_texture_filter_anisotropic')||gl.getExtension('WEBKIT_EXT_texture_filter_anisotropic');if(an)gl.texParameterf(gl.TEXTURE_2D,an.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(an.MAX_TEXTURE_MAX_ANISOTROPY_EXT)||1))}
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,mip?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);m.texDirty=false}return t}
  _sky(bloom){if(!this.sky)return;const gl=this.gl,info=this.prog('sky');gl.useProgram(info.p);this._curProg=info;const s=this.sky,u=info.u;gl.uniformMatrix4fv(u.uInv,false,this.invVP);gl.uniform3fv(u.uCam,this.cam.eye);
    gl.uniform3fv(u.uTop,color(s.top));gl.uniform3fv(u.uHor,color(s.horizon));gl.uniform3fv(u.uBot,color(s.bottom||s.horizon));gl.uniform3fv(u.uSun,s.sun||[.4,.18,-.9]);gl.uniform3fv(u.uSunC,color(s.sunC||'#ffd9a0'));gl.uniform1f(u.uBloom,bloom?1:0);gl.uniform1f(u.uStars,s.stars||0);if(u.uTime)gl.uniform1f(u.uTime,this.time||0);if(u.uCloud)gl.uniform1f(u.uCloud,this.quality>=2?(s.clouds||0):0);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.quad);const loc=info.a.aPos;gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);gl.disable(gl.DEPTH_TEST);gl.depthMask(false);gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);gl.drawArrays(gl.TRIANGLES,0,3);gl.enable(gl.DEPTH_TEST)}
  _sunRays(k){const out={k:0,u:.5,v:.5,c:[1,.8,.6]};if(!(k>0)||!this.sky)return out;const sd=this.sky.sun||[.4,.18,-.9],l=Math.hypot(sd[0],sd[1],sd[2])||1,e=this.cam.eye,M=this.VP;
    const x=e[0]+sd[0]/l*1000,y=e[1]+sd[1]/l*1000,z=e[2]+sd[2]/l*1000;const cx=M[0]*x+M[4]*y+M[8]*z+M[12],cy=M[1]*x+M[5]*y+M[9]*z+M[13],cw=M[3]*x+M[7]*y+M[11]*z+M[15];if(!(cw>0))return out;
    out.u=cx/cw*.5+.5;out.v=cy/cw*.5+.5;const off=Math.max(0,Math.max(Math.abs(out.u-.5),Math.abs(out.v-.5))-.5);out.k=k*Math.max(0,1-off*2.2);out.c=color(this.sky.sunC||'#ffd9a0');return out}
  _fs(info){const gl=this.gl;gl.bindBuffer(gl.ARRAY_BUFFER,this.quad);const loc=info.a.aPos;gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);gl.drawArrays(gl.TRIANGLES,0,3)}
  renderFrame(){const gl=this.gl;if(this.lost)return;
    for(const fn of this.frameFns)fn(this.time,this.dt,this);
    if(this.controls)this.controls.update(this.dt);
    this.matrices();this.scene.update(null,false);
    // gather draw lists
    const opq=[],trn=[],add=[];const eye=this.cam.eye;
    const walk=o=>{if(!o.visible)return;if(o.geo&&o.mat){const b=o.mat.blend||'opaque';if(b==='opaque')opq.push(o);else{o._d=V3.dist(eye,[o.world[12],o.world[13],o.world[14]]);(b==='add'?add:trn).push(o)}}for(const c of o.children)walk(c)};walk(this.scene);
    opq.sort((a,b)=>(a.order-b.order)||(a.mat.type<b.mat.type?-1:a.mat.type>b.mat.type?1:0));trn.sort((a,b)=>(a.order-b.order)||(b._d-a._d));add.sort((a,b)=>a.order-b.order);
    const W=this.canvas.width,H=this.canvas.height;const Q=this.quality;const useBloom=this.bloomOn&&this.theme.bloom>0&&Q>=1;
    const CI=Q>=2&&this.theme.cine&&!this.opt.alpha&&!this._cineOff?this.theme.cine:null;let SC=null;
    if(CI){try{SC=this._sceneFbo()}catch(e){this._cineOff=true;SC=null}}
    if(this.theme.shadow&&this.theme.pbr&&Q>=2){try{this._shadowPass(opq,Q)}catch(e){this.theme.shadow=null;this.LVP=null}}else this.LVP=null;
    if(useBloom){this._fbos();const F=this.fbo;gl.bindFramebuffer(gl.FRAMEBUFFER,F.main.fb);gl.viewport(0,0,F.main.w,F.main.h);gl.clearColor(0,0,0,1);gl.depthMask(true);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);this._curProg=null;
      this._sky(true);for(const o of opq)this._draw(o,true);for(const o of add)this._draw(o,true);
      // blur: main -> a(h) -> b(v) -> qa(h) -> qb(v)
      gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.depthMask(false);const blur=this.prog('blur');gl.useProgram(blur.p);this._curProg=null;
      const pass=(src,dst,dx,dy)=>{gl.bindFramebuffer(gl.FRAMEBUFFER,dst.fb);gl.viewport(0,0,dst.w,dst.h);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,src.tex);gl.uniform1i(blur.u.uTex,0);gl.uniform2f(blur.u.uDir,dx/src.w,dy/src.h);this._fs(blur)};
      pass(F.main,F.a,1,0);pass(F.a,F.b,0,1);pass(F.b,F.qa,1.5,0);pass(F.qa,F.qb,0,1.5);pass(F.qb,F.qa,2.5,0);pass(F.qa,F.qb,0,2.5)}
    gl.bindFramebuffer(gl.FRAMEBUFFER,SC?SC.fb:null);gl.viewport(0,0,W,H);const bg=color(this.theme.bg);gl.clearColor(bg[0],bg[1],bg[2],this.opt.alpha?0:1);gl.depthMask(true);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);this._curProg=null;
    this._sky(false);for(const o of opq)this._draw(o,false);for(const o of trn)this._draw(o,false);for(const o of add)this._draw(o,false);
    if(useBloom){const F=this.fbo,cp=this.prog('comp');gl.useProgram(cp.p);this._curProg=null;gl.disable(gl.DEPTH_TEST);gl.depthMask(false);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
      gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,F.b.tex);gl.uniform1i(cp.u.uTex,0);gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,F.qb.tex);gl.uniform1i(cp.u.uTex2,1);
      gl.uniform1f(cp.u.uK,this.theme.bloom*.75);gl.uniform1f(cp.u.uK2,this.theme.bloom*1.05);this._fs(cp);gl.activeTexture(gl.TEXTURE0);gl.disable(gl.BLEND);gl.enable(gl.DEPTH_TEST);gl.depthMask(true)}
    if(SC){const cp=this.prog('cine');gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H);gl.useProgram(cp.p);this._curProg=null;gl.disable(gl.DEPTH_TEST);gl.depthMask(false);gl.disable(gl.BLEND);
      gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,SC.tex);gl.uniform1i(cp.u.uScene,0);gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,useBloom?this.fbo.qb.tex:SC.tex);gl.uniform1i(cp.u.uGlow,1);
      const f=(k,d)=>CI[k]==null?d:CI[k];gl.uniform2f(cp.u.uRes,W,H);gl.uniform1f(cp.u.uTime,this.time);gl.uniform1f(cp.u.uVig,this.theme.vignette||0);gl.uniform1f(cp.u.uGrain,this.theme.grain||0);
      gl.uniform1f(cp.u.uCA,f('ca',0));gl.uniform1f(cp.u.uTilt,f('tilt',0));gl.uniform1f(cp.u.uTiltC,f('tiltC',.5));gl.uniform1f(cp.u.uTiltW,f('tiltW',.2));gl.uniform1f(cp.u.uFlare,f('flare',0));
      gl.uniform1f(cp.u.uLetter,f('letter',0));gl.uniform1f(cp.u.uGlowOn,useBloom?1:0);const ry=this._sunRays(f('rays',0));if(cp.u.uRays){gl.uniform1f(cp.u.uRays,ry.k);gl.uniform2f(cp.u.uSunUV,ry.u,ry.v);gl.uniform3fv(cp.u.uRaysC,ry.c)}this._fs(cp);gl.activeTexture(gl.TEXTURE0);gl.enable(gl.DEPTH_TEST);gl.depthMask(true)}
    else if(Q>=1&&(this.theme.vignette||this.theme.grain)){const pp=this.prog('post');gl.useProgram(pp.p);this._curProg=null;gl.disable(gl.DEPTH_TEST);gl.depthMask(false);gl.enable(gl.BLEND);gl.blendFunc(gl.DST_COLOR,gl.SRC_COLOR);
      gl.uniform1f(pp.u.uVig,this.theme.vignette||0);gl.uniform1f(pp.u.uGrain,Q>=2?(this.theme.grain||0):0);gl.uniform1f(pp.u.uTime,this.time);gl.uniform2f(pp.u.uRes,W,H);this._fs(pp);gl.disable(gl.BLEND);gl.enable(gl.DEPTH_TEST);gl.depthMask(true)}
    this._labels()}
  /* render a single frame immediately (used for snapshots / reduced motion) */
  renderOnce(){this.resize();try{this.renderFrame()}catch(e){console.warn(e)}}
  dispose(){this.stop();if(window.BM3D&&BM3D.exclusive===this)BM3D.exclusive=null;if(this._ro)this._ro.disconnect();if(this._io)this._io.disconnect();this.clearLabels();if(this.controls)this.controls.detach();const lose=this.gl.getExtension('WEBGL_lose_context');if(lose)lose.loseContext()}
}
BM3D.Engine=Engine;
BM3D.create=(canvas,opt)=>{if(!supported())return null;try{return new Engine(canvas,opt)}catch(e){console.warn('BM3D unavailable',e);return null}};

/* ───────────── orbit controls ───────────── */
class Orbit{
  constructor(eng,o){o=o||{};this.eng=eng;this.target=(o.target||[0,0,0]).slice();this.dist=o.distance||60;this.theta=o.theta==null?.6:o.theta;this.phi=o.phi==null?1:o.phi;
    this.minDist=o.minDist||8;this.maxDist=o.maxDist||400;this.minPhi=o.minPhi==null?.12:o.minPhi;this.maxPhi=o.maxPhi==null?1.48:o.maxPhi;this.auto=o.autoRotate||0;this.damp=o.damping||.12;this.pan=o.pan!==false;this.zoomNeedsFocus=o.zoomNeedsFocus!==false;
    this.bounds=o.bounds||null;this._enterAt=0;this._scrollAt=0;this.vt=0;this.vp=0;this.tween=null;this.idle=0;this.home={target:this.target.slice(),dist:this.dist,theta:this.theta,phi:this.phi};this.enabled=true;this.focusUntil=0;this.onHint=o.onHint||null;
    this._bind();eng.controls=this;this.apply()}
  _bind(){const c=this.eng.canvas;this._h={};let drag=null,pts=new Map(),pinch=0;
    const down=e=>{if(!this.enabled)return;c.setPointerCapture&&c.setPointerCapture(e.pointerId);pts.set(e.pointerId,[e.clientX,e.clientY]);drag={x:e.clientX,y:e.clientY,mode:(e.button===2||e.shiftKey||e.ctrlKey&&e.button===0)&&this.pan?'pan':'rot',moved:0};this.tween=null;this.idle=0;this.focusUntil=performance.now()+12000;this.eng.lastInteract=performance.now();c.classList.add('bm3d-grabbing')};
    const move=e=>{if(!drag||!this.enabled)return;if(pts.has(e.pointerId))pts.set(e.pointerId,[e.clientX,e.clientY]);
      if(pts.size===2){const [a,b]=[...pts.values()];const d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(pinch)this.dist=clamp(this.dist*pinch/d,this.minDist,this.maxDist);pinch=d;return}
      const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;drag.moved+=Math.abs(dx)+Math.abs(dy);
      if(drag.mode==='rot'){this.vt=-dx*.0065;this.vp=-dy*.0055;this.theta+=this.vt;this.phi=clamp(this.phi+this.vp,this.minPhi,this.maxPhi)}
      else{const k=this.dist*.0016;const st=Math.sin(this.theta),ct=Math.cos(this.theta);this.target[0]+=(-dx*ct-dy*st)*k;this.target[2]+=(dx*st-dy*ct)*k;this._clampT()}
      this.eng.lastInteract=performance.now()};
    const up=e=>{pts.delete(e.pointerId);if(pts.size<2)pinch=0;if(drag){this._lastMoved=drag.moved}drag=null;c.classList.remove('bm3d-grabbing')};
    /* V164C: scroll-zoom also works after resting the pointer on the 3D view briefly, while a page scroll that
       just passes over it keeps scrolling the page */
    const ts=e=>(e&&e.timeStamp>0?e.timeStamp:performance.now());/* event times, not handler times: a busy frame must not turn a quick pass-over into a rested wheel */
    const enter=e=>{this._enterAt=ts(e)},leave=()=>{this._enterAt=0},onScroll=e=>{this._scrollAt=ts(e);if(this._enterAt)this._enterAt=ts(e)};
    const wheel=e=>{if(!this.enabled)return;const now=ts(e);const rested=this._enterAt&&now-this._enterAt>600&&now-this._scrollAt>450;const focused=now<this.focusUntil||rested;if(this.zoomNeedsFocus&&!focused&&!e.ctrlKey&&!e.metaKey){if(this.onHint)this.onHint();return}
      e.preventDefault();this.tween=null;this.dist=clamp(this.dist*Math.exp(e.deltaY*.0012),this.minDist,this.maxDist);this.idle=0;this.focusUntil=now+12000;/* event time: a slow frame must not stretch the focus window */this.eng.lastInteract=performance.now()};
    const ctx=e=>{if(this.pan)e.preventDefault()};
    c.addEventListener('pointerdown',down);c.addEventListener('pointermove',move);c.addEventListener('pointerup',up);c.addEventListener('pointercancel',up);c.addEventListener('wheel',wheel,{passive:false});c.addEventListener('contextmenu',ctx);c.addEventListener('pointerenter',enter);c.addEventListener('pointerleave',leave);window.addEventListener('scroll',onScroll,{passive:true,capture:true});
    this._h={down,move,up,wheel,ctx,enter,leave,onScroll}}
  moved(){return(this._lastMoved||0)>6}
  detach(){const c=this.eng.canvas,h=this._h;c.removeEventListener('pointerdown',h.down);c.removeEventListener('pointermove',h.move);c.removeEventListener('pointerup',h.up);c.removeEventListener('pointercancel',h.up);c.removeEventListener('wheel',h.wheel);c.removeEventListener('contextmenu',h.ctx);c.removeEventListener('pointerenter',h.enter);c.removeEventListener('pointerleave',h.leave);window.removeEventListener('scroll',h.onScroll,{capture:true})}
  _clampT(){const b=this.bounds;if(!b)return;this.target[0]=clamp(this.target[0],b[0],b[2]);this.target[2]=clamp(this.target[2],b[1],b[3])}
  flyTo(o,ms){const s={target:this.target.slice(),dist:this.dist,theta:this.theta,phi:this.phi};const e={target:(o.target||s.target).slice(),dist:o.distance==null?s.dist:o.distance,theta:o.theta==null?s.theta:o.theta,phi:o.phi==null?s.phi:o.phi};
    let dt=e.theta-s.theta;while(dt>Math.PI)dt-=Math.PI*2;while(dt<-Math.PI)dt+=Math.PI*2;e.theta=s.theta+dt;this.tween={s,e,t:0,ms:ms||1200,ease:o.ease||ease.inOut,done:o.done};this.vt=this.vp=0}
  reset(ms){this.flyTo(Object.assign({},this.home),ms||1000)}
  /* V164C: step controls for on-screen buttons and the keyboard (relative, animated) */
  nudge(o,ms){const b=this.tween?this.tween.e:{target:this.target,dist:this.dist,theta:this.theta,phi:this.phi};const t=b.target.slice();
    if(o.pan){const k=b.dist*.18,st=Math.sin(b.theta),ct=Math.cos(b.theta),dx=o.pan[0]||0,dz=o.pan[1]||0;t[0]+=(dx*ct+dz*st)*k;t[2]+=(-dx*st+dz*ct)*k;if(this.bounds){t[0]=clamp(t[0],this.bounds[0],this.bounds[2]);t[2]=clamp(t[2],this.bounds[1],this.bounds[3])}}
    this.flyTo({target:t,distance:clamp(b.dist*(o.zoom||1),this.minDist,this.maxDist),theta:b.theta+(o.theta||0),phi:clamp(b.phi+(o.phi||0),this.minPhi,this.maxPhi)},ms||420);this.idle=0;this.focusUntil=performance.now()+12000;this.eng.lastInteract=performance.now()}
  update(dt){if(this.tween){const tw=this.tween;tw.t+=dt*1000;const k=tw.ease(clamp(tw.t/tw.ms,0,1));this.target=V3.lerp(tw.s.target,tw.e.target,k);this.dist=tw.s.dist+(tw.e.dist-tw.s.dist)*k;this.theta=tw.s.theta+(tw.e.theta-tw.s.theta)*k;this.phi=tw.s.phi+(tw.e.phi-tw.s.phi)*k;if(tw.t>=tw.ms){this.tween=null;if(tw.done)tw.done()}}
    else{this.idle+=dt;if(Math.abs(this.vt)>1e-5||Math.abs(this.vp)>1e-5){const k=Math.pow(1-this.damp,dt*60);this.vt*=k;this.vp*=k;if(this.idle>.05){this.theta+=this.vt*.6;this.phi=clamp(this.phi+this.vp*.6,this.minPhi,this.maxPhi)}}
      if(this.auto&&this.idle>3.5&&performance.now()-this.eng.lastInteract>3500)this.theta+=this.auto*dt}
    this.apply()}
  apply(){const sp=Math.sin(this.phi);const e=[this.target[0]+this.dist*sp*Math.sin(this.theta),this.target[1]+this.dist*Math.cos(this.phi),this.target[2]+this.dist*sp*Math.cos(this.theta)];this.eng.cam.eye=e;this.eng.cam.target=this.target.slice()}
}
BM3D.Orbit=Orbit;

/* Canvas heat texture helper: points [{x,y,v(0..1),r}] in texture pixels. */
BM3D.heatCanvas=function(size,points,ramp){const SW=Array.isArray(size)?size[0]:size,SH=Array.isArray(size)?size[1]:size;const c=document.createElement('canvas');c.width=SW;c.height=SH;const g=c.getContext('2d');
  const acc=new Float32Array(SW*SH);
  for(const p of points){const r=Math.max(2,p.r),r2=r*r,w=clamp(p.v,0,1);const x0=Math.max(0,Math.floor(p.x-r)),x1=Math.min(SW-1,Math.ceil(p.x+r)),y0=Math.max(0,Math.floor(p.y-r)),y1=Math.min(SH-1,Math.ceil(p.y+r));
    for(let y=y0;y<=y1;y++){const dy=y-p.y;for(let x=x0;x<=x1;x++){const dx=x-p.x,d2=dx*dx+dy*dy;if(d2>r2)continue;const f=1-d2/r2;acc[y*SW+x]+=w*f*f}}}
  let max=0;for(let i=0;i<acc.length;i++)if(acc[i]>max)max=acc[i];max=max||1;
  const img=g.createImageData(SW,SH),d=img.data;const R=ramp||[[0,[10,40,120]],[.2,[20,150,230]],[.42,[40,220,170]],[.62,[250,225,70]],[.82,[255,150,40]],[1,[255,70,55]]];
  for(let i=0,o=0;i<acc.length;i++,o+=4){const k=Math.pow(acc[i]/max,.62);if(k<=0.01){d[o+3]=0;continue}let j=0;while(j<R.length-2&&k>R[j+1][0])j++;const a=R[j],b=R[j+1],t=clamp((k-a[0])/((b[0]-a[0])||1),0,1);
    d[o]=a[1][0]+(b[1][0]-a[1][0])*t;d[o+1]=a[1][1]+(b[1][1]-a[1][1])*t;d[o+2]=a[1][2]+(b[1][2]-a[1][2])*t;d[o+3]=Math.round(clamp(Math.pow(k,1.15)*1.05,0,.9)*255)}
  g.putImageData(img,0,0);return c};
/* Color ramp for values 0..1 (blue → cyan → green → yellow → orange → red). */
BM3D.ramp=function(k){const R=[[0,'#1e5bd8'],[.22,'#22b8f0'],[.42,'#3ee0b0'],[.62,'#f6dd4a'],[.8,'#ff9b2e'],[1,'#ff4a3d']];k=clamp(k,0,1);let j=0;while(j<R.length-2&&k>R[j+1][0])j++;const a=R[j],b=R[j+1];return BM3D.mix(a[1],b[1],clamp((k-a[0])/((b[0]-a[0])||1),0,1))};
BM3D.hex=c=>{c=color(c);return'#'+c.map(v=>Math.round(clamp(v,0,1)*255).toString(16).padStart(2,'0')).join('')};
})();
