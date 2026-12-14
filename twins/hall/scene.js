(function(){
'use strict';
const $=x=>document.getElementById(x);
const rows=FEATURED, count=rows.length;
const keys=['star','fluent','flex','vspin','cytation','imagexpress','rotavap'];
const titles=['Hamilton Microlab STAR','Tecan Fluent','Opentrons Flex','Agilent VSpin','Cytation C10','ImageXpress Micro Confocal','Rotavapor R-300'];
const tags=['Hamilton STAR','Tecan Fluent','Flex','VSpin','Cytation C10','ImageXpress','Rotavapor'];
const compact=['STAR','Fluent','Flex','VSpin','C10','ImageXpress','R-300'];
const num=x=>String(x).padStart(2,'0');
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x)),smooth=x=>{x=clamp(x,0,1);return x*x*(3-2*x)}, lerp=(a,b,v)=>a+(b-a)*v;
let T=window.THREE,V=T.Vector3;const stage=$('stage'),canvas=$('viewport');
let selected=-1,ratio=1,w=0,h=0,cam,renderer,anim,drag,view,queued=false;
const btns=[],reduce=matchMedia('(prefers-reduced-motion: reduce)').matches,scene=new T.Scene();
const offsetY=785;
const layout=[
 [-1310,-1840,2190,1110],[-1360,0,2090,1110],[370,-1840,1170,1110],
 [95,0,820,1110],[1165,0,1320,1110],[-1400,1840,1450,1040],[1110,1840,1570,1040]
];
// The builders supply sRGB swatches. Keep accent colours and neutralise the
// blue cast on pale housings before doing illumination in linear light.
function finish(col){
 const c=new T.Color(col),lo=Math.min(c.r,c.g,c.b),hi=Math.max(c.r,c.g,c.b);
 if(hi-lo<.17)c.lerp(new T.Color().setScalar((c.r+2*c.g+c.b)/4),.62);
 return c.convertSRGBToLinear();
}
const mats=new Map(),geos=new Map();
// On orthographic views a distant environment alone looks flat on panes.
// Project nearby strip lights onto the glazing, shifting with the view.
function windowReflection(){
 const c=document.createElement('canvas');c.width=256;c.height=128;
 const ctx=c.getContext('2d');
 ctx.fillStyle='black';ctx.fillRect(0,0,256,128);
 ctx.transform(1,0,-.25,1,0,0);
 const bands=ctx.createLinearGradient(0,0,256,0);
 for(const [x,v] of [[0,0],[.34,0],[.35,.85],[.44,.55],[.45,0],[.46,0],[.47,.36],[.51,.3],[.52,0],[.66,0],[.68,.13],[.79,0],[1,0]])
  bands.addColorStop(x,'rgba(255,255,255,'+v+')');
 ctx.fillStyle=bands;ctx.fillRect(0,0,256,128);
 const fade=ctx.createLinearGradient(0,0,0,128);
 fade.addColorStop(0,'rgba(0,0,0,0)');fade.addColorStop(1,'black');
 ctx.fillStyle=fade;ctx.fillRect(0,0,288,128);
 const t=new T.CanvasTexture(c);t.repeat.x=.55;
 return t;
}
const glazing=windowReflection();
function material(col,op=1){
 const key=col+'|'+op;
 if(!mats.has(key)){
  const color=finish(col);
  if(op<1)mats.set(key,new T.MeshStandardMaterial({
   color,opacity:Math.min(1,op*1.26),transparent:true,depthWrite:false,
   roughness:.1,metalness:.06,emissive:0xffffff,emissiveMap:glazing,emissiveIntensity:2
  }));
  else mats.set(key,new T.MeshLambertMaterial({color})); // Batched in pack().
  mats.get(key).userData.linear=true;
 }
 return mats.get(key);
}
const edgeMat=new T.LineBasicMaterial({color:finish('#4a5d72'),transparent:true,opacity:.086,depthWrite:false});
const paleEdge=new T.LineBasicMaterial({color:finish('#637990'),transparent:true,opacity:.052,depthWrite:false});
const boxGeo=new T.BoxGeometry(1,1,1),boxEdge=new T.EdgesGeometry(boxGeo);
// Small physical bevels catch the light at grazing angles. Keep the many
// markings, vents and internal details as cheap, flat geometry.
function housing(W,H,D){
 const key='shell:'+W+':'+H+':'+D;
 if(geos.has(key))return geos.get(key);
 const g=new T.BoxGeometry(W,H,D,3,3,3),{position,normal}=g.attributes;
 const r=Math.min(8,Math.min(W,H,D)*.17,Math.max(W,H,D)*.012);
 const hx=W/2-r,hy=H/2-r,hz=D/2-r,n=new V();
 for(let i=0;i<position.count;i++){
  const x=position.getX(i),y=position.getY(i),z=position.getZ(i);
  n.set(Math.abs(x)>hx?Math.sign(x):0,Math.abs(y)>hy?Math.sign(y):0,Math.abs(z)>hz?Math.sign(z):0).normalize();
  position.setXYZ(i,Math.sign(x)*hx+r*n.x,Math.sign(y)*hy+r*n.y,Math.sign(z)*hz+r*n.z);
  normal.setXYZ(i,n.x,n.y,n.z);
 }
 geos.set(key,g);return g;
}
function group(p,x=0,y=0,z=0){let a=new T.Group(); a.position.set(x,y,z); if(p)p.add(a);return a;}
function box(p,x,y,z,W,H,D,col,edges=true,o=1){
 const rounded=o===1&&Math.min(W,H,D)>=13&&Math.max(W,H,D)>=100;
 const m=new T.Mesh(rounded?housing(W,H,D):boxGeo,material(col,o));
 if(!rounded)m.scale.set(W,H,D);
 m.position.set(x,y,z);p.add(m);
 if(edges&&!rounded){let e=new T.LineSegments(boxEdge,Math.min(W,H,D)<15?paleEdge:edgeMat);e.renderOrder=3;m.add(e)}
 return m
}
function cyl(p,x,y,z,rt,rb,H,col,n=24,o=1){
 const key=rt+':'+rb+':'+H+':'+n;
 if(!geos.has(key))geos.set(key,new T.CylinderGeometry(rt,rb,H,n));
 const m=new T.Mesh(geos.get(key),material(col,o));m.position.set(x,y,z);p.add(m);return m
}
function line(p,arr,col){
 const m=new T.Line(new T.BufferGeometry().setFromPoints(arr.map(a=>new V(...a))),new T.LineBasicMaterial({color:finish(col)}));p.add(m);return m;
}
function label(p,txt,x,y,z,W,H,col='#31495f'){
 const c=document.createElement('canvas');c.height=128;c.width=clamp(Math.round(W/H*128),192,1536);
 const ctx=c.getContext('2d');ctx.fillStyle=col;ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='500 94px "Helvetica Neue",Helvetica,Arial';
 ctx.fillText(txt,c.width/2,67,c.width*.98);const tex=new T.CanvasTexture(c);tex.anisotropy=4;tex.encoding=T.sRGBEncoding;
 const m=new T.Mesh(new T.PlaneGeometry(W,H), new T.MeshBasicMaterial({map:tex,alphaTest:.15,transparent:true,depthWrite:false,side:T.DoubleSide}));m.renderOrder=6;m.position.set(x,y,z);p.add(m);return m;
}
function plate(p,x,y,z,W=128,D=86,H=15){
 const a=group(p,x,y,z);box(a,0,H*.12,0,W,H*.24,D,'#8295a9',false);box(a,0,H*.57,0,W*.97,H*.86,D*.965,'#f0f5fa');box(a,0,H,0,W*.91,1.2,D*.9,'#afc1d5',false);
 for(let j=-3.5;j<4;j++)box(a,0,H+1, j*.106*D,W*.90,.8,D*.026,'#eef5fa',false);
 for(let j=-5.5;j<6;j++)box(a,j*W*.076,H+1,0,W*.018,.9,D*.91,'#f6fafc',false);return a
}
const K={group,box,cyl,line,label,plate};
// Batch the schematic geometry by finish. Labels and glass stay separate.
function pack(root){
 root.updateMatrixWorld(true); const undo=root.matrixWorld.clone().invert(),remove=[],buckets=new Map();
 root.traverse(o=>{
  const wire=o.isLineSegments,m=o.material;
  if((!o.isMesh&&!wire)||!m||m.map||Array.isArray(m)||(!wire&&(!m.isMeshLambertMaterial||m.transparent)))return;
  const aluminium=!wire&&m.color.g>.19&&m.color.g<.68&&m.color.b-m.color.r<.25;
  const id=wire?m.uuid:aluminium?'metal':'paint';
  if(!buckets.has(id))buckets.set(id,{p:[],n:[],c:[],wire,m,aluminium});
  const b=buckets.get(id),g=o.geometry,mat=new T.Matrix4().multiplyMatrices(undo,o.matrixWorld),norm=new T.Matrix3().getNormalMatrix(mat),v=new V();
  const P=g.attributes.position,N=g.attributes.normal;const len=g.index?g.index.count:P.count;
  for(let i=0;i<len;i++){
    const j=g.index?g.index.getX(i):i;
    v.fromBufferAttribute(P,j).applyMatrix4(mat); b.p.push(v.x,v.y,v.z);
    if(!wire){v.fromBufferAttribute(N,j).applyNormalMatrix(norm);b.n.push(v.x,v.y,v.z);b.c.push(m.color.r,m.color.g,m.color.b)}
  }
  remove.push(o);
 });
 // Preserve children such as labels if a builder parented them to a mesh.
 const removing=new Set(remove);
 for(const obj of remove)for(const child of obj.children.slice())if(!removing.has(child))root.attach(child);
 for(const obj of remove)if(obj.parent)obj.parent.remove(obj);
 for(const b of buckets.values()){
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(b.p,3));let m;
  if(b.wire){m=new T.LineSegments(g,b.m);m.renderOrder=3}
  else{g.setAttribute('normal',new T.Float32BufferAttribute(b.n,3));g.setAttribute('color',new T.Float32BufferAttribute(b.c,3));m=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:b.aluminium?.32:.47,metalness:b.aluminium?.52:.055}));m.castShadow=true;m.receiveShadow=true}
  root.add(m);
 }
}
const floor=group(scene);
const white='#eaf1f7',metal='#c3cfdd',steel='#829aaf',dark='#485868';
function table(p,W,D){
 const h=offsetY;
 contact(p,0,3,0,W*.72,D*.6,460,.082);
 box(p,0,h-18,0,W,36,D,white);
 box(p,0,h-52,0,W-45,31,D-40,'#d1dce8');
 for(let s of [-1,1]){
  let x=s*(W/2-58),z=D/2-65;
  for(let t of [-1,1]){
   box(p,x,(h-54)/2+13,t*z,48,h-80,48,metal);
   cyl(p,x,16,t*z,18,18,30,steel,12);
   cyl(p,x,6,t*z,27,27,10,dark,16);
   contact(p,x,4,t*z,38,38,75,.24);
   box(p,x,h-115,t*z,50,8,50,'#a5b6c9',false);
  }
  box(p,x,184,0,40,37,D-125,metal);
 }
 box(p,0,190,-D/2+65,W-118,36,38,metal);
 box(p,0,h-135,-D/2+90,W-132,70,82,'#dfe8f0');
}
function shelf(p,x,z,levels=7){
 let s=group(p,x,0,z);box(s,0,14,0,202,28,175,metal);let H=levels*44+32;
 for(let d of [-1,1]){box(s,d*87,H/2+20,0,9,H,142,metal);box(s,d*87,H/2+20,64,13,H,12,steel)}
 box(s,0,20+H,0,200,10,162,white);
 for(let k=0;k<levels;k++){box(s,0,39+k*44,0,165,5,144,steel,false);if(k%4!==3)plate(s,0,42+k*44,10)}
}
function monitor(p,x,z){
 const t=group(p,x,0,z);t.rotation.y=-.32;
 box(t,0,16,0,215,18,150,metal);box(t,0,138,0,58,254,31,metal);box(t,0,274,0,445,270,35,metal);
 box(t,0,274,18,438,264,8,dark);box(t,0,276,24,420,234,3,'#d7e8f5',false);
 box(t,0,377,27,420,31,3,'#779bbd',false);
 for(let j=0;j<5;j++){box(t,-135,341-j*36,28,103,14,2,'#f9fcff',false);box(t,-53+(j%3)*19,341-j*36,28,57+(j%3)*38,11,2,'#78a2cb',false)}
 for(let j=0;j<8;j++)for(let k=0;k<6;k++)box(t,49+j*19,341-k*28,28,13,15,2,['#aecce0','#739ac3','#ecf6ff'][(j+k)%3],false);
 box(t,0,13,227,334,16,123,metal);
 for(let k=0;k<5;k++)box(t,0,22,182+k*21,307,3,15,white,false);
}
function arm(p,x,z,mirrored){
 const base=group(p,x,0,z);base.rotation.y=mirrored?-.38:.24;
 box(base,0,59,0,224,36,175,steel);cyl(base,0,108,0,66,76,75,dark);
 const pts=[[0,125,0],[0,288,0],[154,537,-75],[-129,407,-92],[-190,349,-110],[-190,291,-110]];
 const link=(a,b,r,c)=>{
   const A=new V(...a),B=new V(...b),m=A.clone().lerp(B,.5),v=B.sub(A);
   const t=cyl(base,m.x,m.y,m.z,r,r,v.length(),c,18); t.quaternion.setFromUnitVectors(new V(0,1,0),v.normalize());
 };
 for(let j=1;j<pts.length;j++)link(pts[j-1],pts[j],j<4?40:28,'#ecf2f7');
 for(let i=1;i<pts.length-1;i++){
  let [a,b,c]=pts[i],r=i<3?55:40;
  for(const [s,len,R,C] of [[0,103,r,'#d7e2eb'],[54,13,r*.91,dark],[63,5,r*.68,'#667281'],[-53,10,r*.94,dark]])
   cyl(base,a,b,c+s,R,R,len,C,24).rotation.x=Math.PI/2;
 }
 const [a,b,c]=pts.at(-1);cyl(base,a,b,c,36,36,23,dark);box(base,a,b-29,c,151,35,55,metal);
 for(const s of [-1,1])box(base,a+70*s,b-64,c,10,48,46,dark);
}
const assembly=group(scene), units=[], stationMeshes=[], backgrounds=[],allGroups=[];
function extra(p){pack(p);backgrounds.push(p);allGroups.push(p);}
function setDressing(){
 for(let j=0;j<3;j++){
  const z=[-1840,0,1840][j],a=group(assembly,0,0,z),front=j===2?463:492;
  for(let side of [-1,1]){
   let x=side===1?(j===0?1670:1370):-1890;
   box(a,x,799,front,150,27,121,metal);
  }
  box(a,-128,810,front,4120,47,80,'#c7d3e1');
  box(a,-128,833,front,4100,8,42,'#6b8199',false);
  box(a,-128,813,front+41,4080,10,4,'#8297af',false);
  const t=group(a,j===0?1540:j===1?478:-29,offsetY,front);
  arm(t,0,0,!!j);
  if(j===0){const b=group(a,1560,0,0);table(b,1210,1110);const deck=group(b,0,offsetY,0);shelf(deck,-372,-147,11);monitor(deck,186,-280);plate(deck,-362,0,151)}
  if(j===1){const d=group(a,0,offsetY,0);shelf(d,-455,-140,6);shelf(d,1686,-142,8)}
  if(j===2){const b=group(a,-175,0,0);table(b,1000,1040);const d=group(b,0,offsetY,0);monitor(d,-90,-260);shelf(d,287,-120,6);for(let i=0;i<2;i++)plate(d,-300+i*188,0,186)}
  extra(a);
 }
}
const heights=[903,970,840,316,468,654,905],zoff=[-37,-74,-46,-14,-30,-44,-25];
// A small, procedural studio reflection map. It lights rounded trim and
// windows but never changes the white background or fetches external assets.
function studio(){
 const cube=new T.CubeTexture(Array.from({length:6},(_,face)=>{
  const c=document.createElement('canvas');c.width=c.height=128;
  const ctx=c.getContext('2d');
  const g=ctx.createLinearGradient(0,0,0,128);
  g.addColorStop(0,'#adb6bf');g.addColorStop(.56,'#25303a');g.addColorStop(1,'#7f8489');
  ctx.fillStyle=face===2?'#c1c5c8':face===3?'#7f8489':g;
  ctx.fillRect(0,0,128,128);
  ctx.fillStyle='#fff';
  if(face!==3){
   ctx.fillRect(12,8,22,66);ctx.fillRect(37,8,17,66);
   ctx.fillRect(77,10,37,11);
  }
  return c;
 }));
 cube.needsUpdate=true;
 return cube;
}
// Local ambient shadows stay attached to each unit when other units fade.
const shadowTextures=new Map();
function contact(p,x,y,z,width,depth,blur,alpha){
 const w=width+2*blur,d=depth+2*blur,key=[width,depth,blur].join(':');
 if(!shadowTextures.has(key)){
  const c=document.createElement('canvas');c.width=c.height=96;
  const ctx=c.getContext('2d'),im=ctx.createImageData(96,96);
  for(let j=0;j<96;j++)for(let i=0;i<96;i++){
   const dx=Math.max(0,Math.abs((i+.5)/96-.5)*w-width/2);
   const dz=Math.max(0,Math.abs((j+.5)/96-.5)*d-depth/2);
   im.data[4*(96*j+i)+3]=255*(1-smooth(Math.hypot(dx,dz)/blur));
  }
  ctx.putImageData(im,0,0);
  shadowTextures.set(key,new T.CanvasTexture(c));
 }
 const mat=new T.MeshBasicMaterial({map:shadowTextures.get(key),transparent:true,opacity:alpha,depthWrite:false});
 const plane=new T.Mesh(new T.PlaneGeometry(w,d),mat);
 plane.rotation.x=-Math.PI/2;plane.position.set(x,y,z);plane.raycast=()=>{};
 p.add(plane);
}
const rim=new T.PointLight(0xe8f3ff,.95,0,1.3);
const softbox=new T.PointLight(0xf7fbff,.63,0,1.65);
function makeScene(){
 scene.background=new T.Color('#ffffff');
 scene.environment=studio();
 const light=new T.HemisphereLight(0xffffff,0xd0d5dc,.275);
 const key=new T.DirectionalLight(0xffffff,.446);key.position.set(-3100,7000,3600);
 key.castShadow=true;key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-4000,right:4000,top:4000,bottom:-4000,near:200,far:15300});key.shadow.camera.updateProjectionMatrix();
 key.shadow.normalBias=3;key.shadow.bias=-.00032;key.shadow.radius=2;
 const fill=new T.PointLight(0xffffff,.19);fill.position.set(-900,2700,4500);

 scene.add(light,key,fill,rim,softbox);
 const shade=new T.Mesh(new T.PlaneGeometry(20000,20000),new T.ShadowMaterial({color:finish('#59616b'),opacity:.068}));shade.rotation.x=-Math.PI/2;shade.position.y=2;shade.receiveShadow=true;floor.add(shade);
 const grid=new T.GridHelper(26000,94,0x94a2ac,0x94a2ac);grid.position.y=0;
 grid.material.transparent=true;grid.material.opacity=.19;grid.material.depthWrite=false;floor.add(grid);
 keys.forEach((k,i)=>{
  const [x,z,W,D]=layout[i], station=group(assembly,x,0,z);
  table(station,W,D);
  let model=(i<3?window.liquidModel:i<6?window.opticalModel:window.rotavapModel)(k,K);
  const foot=new T.Box3(),bounds=new T.Box3();
  model.updateMatrixWorld(true);
  model.traverse(o=>{
   if(!o.isMesh)return;
   if(!o.geometry.boundingBox)o.geometry.computeBoundingBox();
   bounds.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld);
   if(bounds.min.y<50)foot.union(bounds);
  });
  if(!foot.isEmpty()){
   const size=foot.getSize(new V()),mid=foot.getCenter(new V());
   contact(station,mid.x,offsetY+.6,mid.z+zoff[i],size.x*.97,size.z*.95,74,.28);
  }
  model.position.set(0,offsetY,zoff[i]);station.add(model);station.userData.index=i;
  pack(station);
  units.push(station);allGroups.push(station);
  station.traverse(o=>{if(o.isMesh){o.userData.index=i;stationMeshes.push(o)}})
 });
 setDressing();
 for(const a of allGroups){
  const own=new Map();
  a.traverse(o=>{if(!o.material)return;const mat=o.material;
   if(!own.has(mat)){
    const m=mat.clone();
    if(m.isMeshStandardMaterial){
     if(!m.vertexColors&&!mat.userData.linear)m.color=finish(m.color);
     m.envMapIntensity=m.transparent?1.5:.24;
    }
    m.userData={opacity:m.opacity,trans:m.transparent,depth:m.depthWrite};own.set(mat,m)
   }
   o.material=own.get(mat);
  });
  a.userData.batch=Array.from(own.values());
 }
}
function lightingFade(k,f){
 const prev=k.visible; k.visible=f>.003;
 if(k.visible!==prev)renderer.shadowMap.needsUpdate=true;
 if(!k.visible||k.userData.alpha===f)return;
 k.userData.alpha=f;
 for(const m of k.userData.batch){m.opacity=m.userData.opacity*f; m.transparent=f<.999||m.userData.trans;m.depthWrite=f>.999&&m.userData.depth}
}
const pscale=[2430,2250,1760,1200,1310,1690,1680];
function pose(i){
 const r=ratio;
 if(i<0){
   const az=.385;
   const size=Math.max(5210,(r<1?6770:6910)/r);
   return {x:-135,y:835,z:0,az,el:r<1?.655:.48,span:size,hot:-1}
 }
 const [x,z]=layout[i];const span=Math.max(pscale[i]*.79,pscale[i]/r);
 return {x,y:offsetY+heights[i]*.45,z:z+zoff[i],az:i===6?.21:.37,el:i===6?.26:.348,span,hot:i};
}
function tween(a,b,t){
 const p={hot:t<.5?a.hot:b.hot};
 for(const k of ['x','y','z','az','el','span'])p[k]=lerp(a[k],b[k],t);
 return p;
}
function placeTags(){
 const overview=selected===-1&&!anim;
 $('tags').style.opacity=overview?1:0;$('tags').inert=!overview;
 if(!overview)return;
 const used=[];const compactMode=w<680;
 const loc=layout.map(([x,z],i)=>{
  const t=new V(x,offsetY+heights[i]+32,z+zoff[i]).project(cam);
  return {i,x:(t.x+1)*w/2,y:(1-t.y)*h/2};
 });
 loc.sort((a,b)=>a.y-b.y);
 for(const p of loc){
  const b=btns[p.i];b.lastChild.textContent=compactMode?'':tags[p.i];b.classList.toggle('point',compactMode);b.setAttribute('title',titles[p.i]);
  const bw=b.offsetWidth,bh=b.offsetHeight;
  let x=clamp(p.x,bw/2+5,w-bw/2-5),y=Math.max(bh+5,p.y-Math.min(h*.047,32));
  if(!compactMode){
    const side=[0,-1,0,0,1,-1,1][p.i];if(p.i===0||p.i===2)y=Math.max(bh+6,p.y-h*.062);
    if(side){
      const cd=Math.min(w*.415,3150*h/view.span);
      const aim=w/2+side*cd;
      x=clamp(aim,bw/2+10,w-bw/2-10);
      y=p.y+Math.max(17,heights[p.i]*h/view.span*(p.i===6?.86:.36));
    }
  }else y=p.y-3;
  for(let j=0;j<8&&used.some(r=>Math.abs(x-r.x)<(bw+r.w)/2+4&&Math.abs(y-r.y)<bh+3);j++)y+=bh+3;
  b.style.left=x+'px';b.style.top=y+'px';const dx=p.x-x,dy=p.y-y+bh*.5,sz=Math.hypot(dx,dy);
  b.style.setProperty('--stem',(compactMode?0:sz)+'px');
  const clip=Math.min((bw/2+1)*sz/Math.max(Math.abs(dx),.01),(bh/2+1)*sz/Math.max(Math.abs(dy),.01)); b.style.setProperty('--clip',clip+'px');
  b.style.setProperty('--theta',(Math.atan2(dy,dx)-Math.PI*.5)+'rad');b.style.pointerEvents='auto';
  used.push({x,y,w:bw});
 }
}
function draw(p=view,a=p.hot,b=p.hot,t=1){
 view=p;if(!renderer)return;
 const span=p.span;
 cam.left=-span*ratio/2;cam.right=-cam.left;cam.top=span/2;cam.bottom=-cam.top;
 cam.position.set(p.x+10000*Math.sin(p.az)*Math.cos(p.el),p.y+10000*Math.sin(p.el),p.z+10000*Math.cos(p.az)*Math.cos(p.el));
 cam.lookAt(p.x,p.y,p.z);cam.updateProjectionMatrix();cam.updateMatrixWorld(true);
 for(const g of allGroups){
  const A=a===-1||g===units[a],B=b===-1||g===units[b];
  const alpha=A===B?+A:A?1-smooth(t/.52):smooth((t-.48)/.52);
  lightingFade(g,alpha)
 }
 // Move the studio lights with the framing, keeping smooth transitions.
 glazing.offset.x=.09+.36*Math.sin(p.az);
 const dist=clamp(span,900,2700);
 softbox.position.set(p.x-dist*.48,p.y+dist*.31,p.z+dist*.68);softbox.distance=dist*1.3;
 rim.position.set(p.x+dist*.81,p.y+dist*.64,p.z-dist*.59);rim.distance=dist*1.96;
 renderer.render(scene,cam);placeTags();
}
function resize(){
 if(!stage.clientWidth||!stage.clientHeight)return;

 w=Math.max(stage.clientWidth,2);h=Math.max(stage.clientHeight,2);ratio=w/h;
 if(renderer){renderer.setSize(w,h,false);draw(pose(selected))}
}
function choose(i,notify=true,instant=false){
 if(i< -1||i>=count)return;
 const prev=view||pose(-1);
 selected=i;
 if(notify&&window.parent!==window)window.parent.postMessage({type:'select-instrument',id:i<0?'':rows[i][0]},location.origin);
 if(!renderer){fallback(i);return}
 cancelAnimationFrame(anim);anim=0;
 if(instant||reduce){draw(pose(i));return}
 const start=performance.now(),end=pose(i),wide=pose(-1);
 const switchStation=prev.hot>=0&&i>=0&&prev.hot!==i;
 function tick(stamp){
  const elapsed=clamp((stamp-start)/(switchStation?1280:810),0,1);
  const f=smooth(elapsed);
  if(f>=1){anim=0;draw(end);return}
  anim=requestAnimationFrame(tick);
  if(switchStation){
   const first=elapsed<.5,a=first?prev:wide,b=first?wide:end;
   const k=smooth(elapsed*2-(first?0:1));
   draw(tween(a,b,k),a.hot,b.hot,k);
  }else draw(tween(prev,end,f),prev.hot,end.hot,f);
 }
 tick(start)
}
function pick(i){choose(i)}
function go(d){pick(Math.max(-1,selected+d>=count?-1:selected+d))}
function setup(){
 titles.forEach((t,i)=>{
  const b=document.createElement('button');b.className='tag';b.setAttribute('aria-label',t);
  let s=document.createElement('span');s.textContent=num(i+1);b.append(s,document.createTextNode(tags[i]));
  b.addEventListener('click',()=>pick(i));$('tags').append(b);btns.push(b)
 });
 window.addEventListener('keydown',e=>{
  if(e.target.tagName==='SELECT'||e.target.tagName==='INPUT')return;
  if(e.key==='Escape')pick(-1);if(e.key==='ArrowRight')go(1);if(e.key==='ArrowLeft')go(-1);
 });
 window.addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==window.parent||e.data?.type!=='focus-instrument')return;
  const id=e.data.id,index=rows.findIndex(t=>t[0]===id);
  choose(index,false,!!e.data.instant)
 });
 const ray=new T.Raycaster();
 function under(e){
  const r=canvas.getBoundingClientRect();ray.setFromCamera({x:(e.clientX-r.left)/r.width*2-1,y:1-(e.clientY-r.top)/r.height*2},cam);
  const hit=ray.intersectObjects(stationMeshes,false)[0];return hit?hit.object.userData.index:-1
 }
 canvas.onpointerdown=e=>{if(!renderer||!view)return;canvas.setPointerCapture(e.pointerId);
  drag={x:e.clientX,y:e.clientY,az:view.az,el:view.el,moved:false}};
 canvas.onpointermove=e=>{
  if(!renderer||anim)return;
  if(!drag){
   const i=selected<0?under(e):-1;
   canvas.style.cursor=i>=0?'pointer':'grab';
   btns.forEach((b,k)=>b.classList.toggle('hot',i===k));return
  }
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.hypot(dx,dy)<5&&!drag.moved)return;
  drag.moved=true;
  view.az=drag.az-dx*.005;view.el=clamp(drag.el+dy*.005,.125,1.27);
  if(selected<0)view.span=Math.max(5550,(7200/ratio),5100*Math.sin(view.el)+2080);
  if(!queued){queued=true;requestAnimationFrame(()=>{queued=false;draw(view)})}
 };
 canvas.onpointerup=e=>{if(!drag)return;const click=!drag.moved;drag=null;if(click)pick(selected<0?under(e):-1)};
 canvas.onpointercancel=()=>drag=null;
 canvas.addEventListener('dblclick',()=>pick(-1));
}
function fallback(i){
 cancelAnimationFrame(anim);anim=0;renderer=null;canvas.hidden=true;
 $('tags').style.cssText='position:relative;display:flex;justify-content:center;gap:5px;flex-wrap:wrap;padding:0 8px 9px';
 $('tags').inert=false;
 stage.style.cssText='display:flex;flex-direction:column;justify-content:center';
 btns.forEach((b,k)=>{b.classList.remove('point');b.style.cssText='position:relative;transform:none;--stem:0px;pointer-events:auto;min-height:28px';b.lastChild.textContent=tags[k];b.classList.toggle('hot',k===i)});
 {
  const img=$('still'); img.src='station-'+(i+1)+'.webp?v=studio1';img.hidden=false;
  img.style.cssText='position:relative;flex:1;min-height:0;height:auto';
  img.alt=i<0?'Seven instruments on three benches':titles[i];
 }
}
function init(){
 setup();
 cam=new T.OrthographicCamera(-1,1,1,-1,5,35000);
 try {
  renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'low-power'});
 }catch(e){
  fallback(selected);window.hallReady='fallback';
  if(parent!==window)parent.postMessage({type:'hall-ready'},location.origin);
  return;
 }
 canvas.addEventListener('webglcontextlost',()=>{fallback(selected);window.hallReady='fallback'},{once:true});
 renderer.outputEncoding=T.sRGBEncoding;
 renderer.setPixelRatio(Math.min(2,devicePixelRatio||1));renderer.shadowMap.enabled=true;
 renderer.shadowMap.type=T.PCFShadowMap;renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
 makeScene();
 resize();
 new ResizeObserver(()=>{
   if(stage.clientWidth!==w||stage.clientHeight!==h)resize();
 }).observe(stage);
 window.hallReady='3d';
 if(parent!==window)parent.postMessage({type:'hall-ready'},location.origin);
}
init();
})();
