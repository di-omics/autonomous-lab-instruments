import * as T from 'three'
import {studio} from 'studio'
import {createTheatre} from 'theatre'
import {OrbitControls} from 'orbit'
import {RoomEnvironment} from 'env'
import {group,put,M,paint,glow,label} from 'kit'
import {block,model,illustratedRail,metal,paper,ink,led} from 'models'
const canvas=document.querySelector('#studio'),host=canvas.parentElement,pins=document.querySelector('#pins')
const V=(x,y,z)=>new T.Vector3(x,y,z)
const stage=new T.Scene(),camera=new T.PerspectiveCamera(32,2,.045,91)
stage.background=new T.Color('#f4f4f4')
const options={antialias:true,alpha:false,preserveDrawingBuffer:true,powerPreference:'high-performance'}
const context=canvas.getContext('webgl2',options)
if(!context){window.workcell.noGL()}else{
const renderer=new T.WebGLRenderer({canvas,context,...options})
renderer.setPixelRatio(Math.min(1.75,window.devicePixelRatio||1))
renderer.shadowMap.enabled=true
renderer.shadowMap.type=T.PCFSoftShadowMap
renderer.toneMapping=T.AgXToneMapping
renderer.toneMappingExposure=.966
const env=new RoomEnvironment(),pm=new T.PMREMGenerator(renderer)
stage.environment=pm.fromScene(env,.04).texture
stage.environmentIntensity=.40
env.dispose()
pm.dispose()
stage.add(new T.HemisphereLight(0xffffff,0xdddddd,.88))
const key=new T.DirectionalLight(0xffffff,1.88)
key.position.set(-2.8,6.5,3.8);key.castShadow=true
Object.assign(key.shadow.camera,{left:-5.8,right:5.8,top:5,bottom:-5,near:.2,far:20})
key.shadow.mapSize.set(2048,2048);key.shadow.normalBias=.003;key.shadow.bias=-.00028
stage.add(key)
const fill=new T.DirectionalLight(0xffffff,.33);fill.position.set(4,4,-1);stage.add(fill)
const ctl=new OrbitControls(camera,canvas)
ctl.enablePan=false;ctl.enableDamping=false;ctl.minDistance=.85;ctl.maxDistance=24
ctl.minPolarAngle=.05;ctl.maxPolarAngle=1.46;ctl.minAzimuthAngle=-1.49;ctl.maxAzimuthAngle=1.49
ctl.rotateSpeed=.58;ctl.zoomSpeed=.8;ctl.zoomToCursor=false
const floor=paint('#eeeeee',{r:.4}),wall=paint('#e6e6e6',{r:.83}),base=paint('#c1c1c1',{r:.57}),edging=paint('#cdcdcd',{r:.32}),trim=paint('#ececec',{r:.29}),shade=paint('#575757',{r:.8})
// The architectural shell is a visual reference. No measured room or hardware coordinates.
block(stage,floor,0,-.08,0,48,.16,48)
const contact=document.createElement('canvas');contact.width=contact.height=128
const ctx=contact.getContext('2d'),grad=ctx.createRadialGradient(64,64,2,64,64,64)
grad.addColorStop(0,'#000');grad.addColorStop(.46,'rgba(0,0,0,.65)');grad.addColorStop(.8,'rgba(0,0,0,.12)');grad.addColorStop(1,'rgba(0,0,0,0)')
ctx.fillStyle=grad;ctx.fillRect(0,0,128,128)
const tex=new T.CanvasTexture(contact)
function shadow(parent,x,z,y,w,d,o=.35){
 const m=new T.Mesh(new T.PlaneGeometry(w,d),new T.MeshBasicMaterial({map:tex,transparent:true,opacity:o,depthWrite:false,toneMapped:false}))
 put(parent,m,x,y+.002,z,-Math.PI/2);m.renderOrder=1
}
function bench(x,z,angle,w){
 const g=put(stage,group('bench'),x,0,z,0,angle)
 shadow(g,0,0,0,w*1.65,2.2,.3)
 block(g,shade,0,.055,-.019,w-.05,.11,.811)
 block(g,base,0,.414,0,w,.625,.855)
 const n=Math.ceil(w/.615)
 for(let i=0;i<n;i++){
  let off=w*((i+.5)/n-.5)
  block(g,trim,off,.411,.427,w/n-.005,.621,.037)
  block(g,M.grey2,off,.699,.447,w/n*.5,.005,.004)
 }
 block(g,led,0,.73,0,w,.012,.88)
 block(g,paper,0,.758,0,w+.021,.041,.926)
 block(g,edging,0,.838,-.44,w,.121,.042)
 return g
}
function surround(x,z,angle,w){
 const g=put(stage,group('gallery'),x,0,z,0,angle)
 block(g,wall,0,1.55,0,w,3.1,.105)
 block(g,base,0,.044,.056,w,.085,.024)
 const n=Math.ceil(w/.92)
 for(let i=1;i<n;i++) {
  block(g,edging,w*(i/n-.5),1.54,.056,.024,3.06,.018)
  block(g,glow('#ffffff',2.0),w*(i/n-.5),1.54,.069,.011,3.06,.007)
 }
 block(g,led,0,2.896,.064,w,.018,.011)
}
surround(0,-2.46,0,8.86)
const theta=1.09
for(const sign of [-1,1]) surround(5.465*sign,-.227,-sign*theta,4.95)
// Visual order around the room. The viewing order is independent of event order.
bench(-3.585,-1.75,0,.828)
bench(1.095,-1.75,0,6.492)
bench(4.71,-.038,-theta,1.77)
bench(.05,1.345,0,2.5)
const at=[
 ['whelix',-4.554,0,.262,.82,1.93,1.93],
 ['el406',-3.585,.779,-1.649,0,.57,.393],
 ['liconic',-2.661,0,-1.713,0,.76,1.26],
 ['king',-1.725,.779,-1.702,0,.62,.555],
 ['star',-.399,.779,-1.74,0,1.7,.963],
 ['fire',1.009,.779,-1.72,0,.65,.748],
 ['vario',1.929,.779,-1.673,0,.568,.477],
 ['sh800',3.12,.779,-1.695,0,.72,.82],
 ['a24',4.685,.779,-.012,-.91,.958,.761],
 ['tape',-.853,.779,1.348,0,.32,.523],
 ['q7',-.16,.779,1.348,0,.43,.538],
 ['qx',.767,.779,1.348,0,.84,.35]
]
const stations={},tags=[],pickable=[]
// Static lab models keep their original optics and decals. Shadows are visual aids only.
const baseMat=new Map()
function simplify(obj){
 obj.traverse(o=>{
  if(!o.isMesh)return
  const src=o.material
  if(!src||Array.isArray(src))return
  if(src.transparent)o.castShadow=false
  if(src.isMeshPhysicalMaterial){
   if(!baseMat.has(src)){
    const mat=new T.MeshStandardMaterial({color:src.color,emissive:src.emissive,emissiveIntensity:src.emissiveIntensity,metalness:src.metalness,roughness:src.roughness,side:src.side,map:src.map,transparent:src.transparent,opacity:src.opacity,depthWrite:src.depthWrite})
    baseMat.set(src,mat)
   }
   o.material=baseMat.get(src)
  }
 })
 return obj
}
function tag(k,pos){
 const e=document.createElement('button')
 e.type='button';e.className='tag';e.dataset.ref=k
 e.onclick=()=>window.workcell.pick(k)
 pins.append(e);tags.push({e,k,pos})
}
for(const [k,x,y,z,angle,w,h] of at){
 const holder=put(stage,group(k),x,y,z,0,angle)
 const mesh=simplify(model(k,false))
 holder.add(mesh)
 holder.userData.ref=k
 pickable.push(holder)
 shadow(holder,0,0,0,w*1.62,k==='whelix'?1.52:1.01,.4)
 const b=block(holder,ink,0,.009,k==='whelix'?.468:.464,w,.016,.025)
 b.visible=false
 stations[k]={holder,b,mesh,angle,w,h}
 tag(k,V(x,y+h+.124,z))
}

const rigs=[[illustratedRail(stage)]]
for(const set of rigs)for(const arm of set){simplify(arm.base);arm.base.userData.ref='rail';pickable.push(arm.base)}
tag('rail',V(0,.676,-.583))
const rigPos={whelix:[-.347,.056,-.122],liconic:[-.292,.215,-.07],el406:[-.372,.16,.1],king:[-.323,-.1,.04],star:[-.184,-.02,.2],fire:[.045,-.21,.16],tape:[.27,.15,.28],a24:[.377,.16,.16],qx:[-.27,.23,.03],q7:[-.25,-.18,.24],sh800:[.31,-.22,-.372],vario:[.32,-.25,.1],rail:[.03,.04,-.1]}
const exhibit=studio({stage,stations,rigs,floor,wall,trim,key,fill,shadow})
const theatre=createTheatre({stage,rail:rigs[0][0].base,mobile:exhibit.mobile,stations,camera,ctl,renderer,draw,shadow,exhibit})
pickable.push(exhibit.mobile)
let lens=null
function inspectSet(name,look=1,u=.5){
 const change=!lens||lens.name!==name||lens.look!==look
 lens={name,look,u}
 moving=aim=null;labels=false;view='study';ctl.minDistance=.24;ctl.maxDistance=60
 if(change)exhibit.set(name,look)
 const {center,eye,fov}=exhibit.project(name,look,camera.aspect,u)
 camera.fov=fov;camera.updateProjectionMatrix()
 camera.position.copy(eye);ctl.target.copy(center);ctl.update();draw(performance.now())
}
function normalView(){
 if(!lens)return
 lens=null;exhibit.reset()
 ctl.minDistance=.85;ctl.maxDistance=24
 camera.fov=32;camera.updateProjectionMatrix()
 view='whole';labels=true
}
let currentRig=0,railOn=true,moving=null,autoFrame=0,aim=null,labels=true,keySel=null,current={x:-.06,y:.06,z:.046},view='whole',inspection=null
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches
const home=()=>{
 const target=V(-.082,.962,-.214),a=canvas.clientWidth/Math.max(1,canvas.clientHeight)
 const d=Math.max(6.84,12.18/(2*Math.tan(16*Math.PI/180)*a)+1.37)
 return [target.clone().add(V(.012,.49,.872).normalize().multiplyScalar(d)),target]
}
function framing(mode,k){
 const [eye0,t0]=home()
 if(mode==='top')return [V(0,Math.max(10.42,eye0.distanceTo(t0)+.45),.06),V(0,0,-.57)]
 if(mode==='detail'&&k==='rail'){
  const t=V(0,1.095,-.687)
  return [t.clone().add(V(.11,1.365,3.547).multiplyScalar(Math.max(1,2.04/camera.aspect))),t]
 }
 if(mode!=='detail'||!stations[k])return [eye0,t0]
 const {holder,angle,w,h}=stations[k],p=holder.position.clone().add(V(0,h*.52,0))
 const r=angle-.278
 const dist=Math.max(1.87,(h+.365)*2.18,(w+.55)*2.08/camera.aspect)
 return [p.clone().add(V(Math.sin(r)*.94,.342,Math.cos(r)*.94).multiplyScalar(dist)),p]
}
function displayRigs(){
 const unobstructed=view==='detail'&&!!stations[keySel]
 for(const [i,row] of rigs.entries())for(const r of row)r.base.visible=railOn&&currentRig===i&&!unobstructed
}
function frame(mode='whole',k=keySel,instant=false){
 view=mode;displayRigs();host.classList.toggle('closeup',mode==='detail'&&!!stations[k]);const [eye,target]=framing(mode,k)
 document.getElementById('glhint').textContent=mode==='detail'&&railOn&&stations[k]?'Inspection view  /  Rail hidden':'Drag to orbit  /  Select a station to inspect'
 moving={t:performance.now(),start:camera.position.clone(),at:ctl.target.clone(),eye,target,ms:(reduced||instant)?1:635}
 draw(instant?performance.now()+2:performance.now())
}
const smooth=u=>u*u*(3-2*u)
function renderLabels(){
 const w=host.clientWidth,h=host.clientHeight
 if(!w||!h)return
 const used=[]
 const sorted=tags.slice().sort((a,b)=>(a.k===keySel?-1:b.k===keySel?1:a.pos.z-b.pos.z))
 for(const {e,k,pos} of sorted){
  const p=pos.clone().project(camera)
  const x=(p.x+1)*.5*w, y=(1-p.y)*.5*h
  const on=keySel===k,tw=e.offsetWidth||45
  if(w<600&&!on&&['rail','tape','qx','liconic','el406','vario'].includes(k)){e.style.visibility='hidden';continue}
  const edge=y<14||y>=h-5||x<tw*.49||x>w-tw*.49||p.z>1
  if(!labels||edge||(k==='rail'&&!railOn)||view==='detail'&&!on){e.style.visibility='hidden';continue}
  let y2=y
  for(let z=0;z<5;z++){
   if(!used.some(v=>Math.abs(v.x-x)<(v.tw+tw)/2+4&&Math.abs(v.y2-y2)<24))break
   y2-=26
  }
  if(y2<14||(y2<65&&((x+tw*.5>w-(w<600?180:265))||(x-tw*.5<165)))){e.style.visibility='hidden';continue}
  e.style.visibility='visible';e.style.left=x+'px';e.style.top=y2+'px';e.style.setProperty('--leader',Math.max(5,y-y2+8)+'px')
  used.push({tw,x,y2})
 }
}
let lock=false
function draw(now){
 if(lock)return
 lock=true
 if(moving){
  const u=Math.min(1,Math.max(0,(now-moving.t)/moving.ms))
  camera.position.lerpVectors(moving.start,moving.eye,smooth(u));ctl.target.lerpVectors(moving.at,moving.target,smooth(u))
  ctl.update()
  if(u>=1)moving=null
 }
 if(aim){
  const u=Math.min(1,Math.max(0,(now-aim.t)/aim.ms))
  const q=smooth(u)
  for(const [i,n] of ['x','y','z'].entries()) {
   current[n]=T.MathUtils.lerp(aim.from[n],aim.to[i],q)
   rigs[currentRig][i]?.animate(current[n],Math.PI*q)
  }
  if(u>=1)aim=null
 }
 // Retain the original studio lighting as the fit camera retreats in a narrow pane.
 if(lens&&stage.fog){
  const extra=Math.max(0,camera.position.distanceTo(ctl.target)-15.9)
  stage.fog.near=15.4+extra;stage.fog.far=23.75+extra
 }
 renderer.render(stage,camera);renderLabels();lock=false
 if(moving||aim)redraw()
}
function redraw(){if(!autoFrame)autoFrame=requestAnimationFrame(t=>{autoFrame=0;draw(t)})}
function refresh(opt){
 normalView()
 currentRig=0;railOn=opt.rail;labels=opt.labels;keySel=opt.focus
 stations.star.mesh.visible=true
 for(const [k,s] of Object.entries(stations))s.b.visible=keySel===k
 displayRigs()
 for(const {e,k} of tags){
   e.textContent=opt.names[k];e.setAttribute('aria-label','Inspect '+opt.names[k])
   e.classList.toggle('act',keySel===k)
 }
 const next=rigPos[keySel]||[.173,.034,-.07]
 aim={t:performance.now(),from:{...current},to:next,ms:opt.instant||!railOn||reduced?1:950}
 if(inspection===keySel&&opt.keep)aim=null
 inspection=keySel
 if(opt.zoom)frame('detail',keySel)
 else if(view==='detail'&&!opt.keep)frame('whole')
 redraw()
}
function size(){
 if(!host.clientWidth||!host.clientHeight)return
 renderer.setSize(host.clientWidth,host.clientHeight,false)
 camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix()
 if(theatre.active)return window.displayReplay?.resize()
 if(lens)return inspectSet(lens.name,lens.look,lens.u)
 frame(view==='free'?'whole':view,keySel,true)
}
ctl.addEventListener('start',()=>{moving=null;if(view!=='detail')view='free'})
ctl.addEventListener('change',()=>{if(!lock)redraw()})
const ray=new T.Raycaster()
let down=null
canvas.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY])
canvas.addEventListener('pointerup',e=>{
 if(theatre.active||!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>4)return
 const r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-r.left)*2/r.width-1,1-(e.clientY-r.top)*2/r.height),camera)
 const all=ray.intersectObjects(pickable,true)
 for(const hit of all){
  let n=hit.object,ref='',ok=true
  while(n){if(!n.visible)ok=false;if(n.userData.ref)ref=n.userData.ref;n=n.parent}
  if(ok&&ref){window.workcell.pick(ref);return}
 }
})
new ResizeObserver(size).observe(host)
size()
window.chamber={theatre,restoreStudio(){lens=null},transport(key){exhibit.transport(key);if(lens)inspectSet(lens.name,lens.look,lens.u)},signal(k){exhibit.signal(k);draw(performance.now())},inspectSet,normalView,views:exhibit.names,refresh,frame,resize:size,zoom(dir){
 moving=null;camera.position.sub(ctl.target).multiplyScalar(dir>0?.80:1.24).add(ctl.target);ctl.update();if(view!=='detail')view='free';redraw()
}}
canvas.addEventListener('webglcontextlost',()=>{window.workcell.noGL()})
window.workcell.loaded()
}
