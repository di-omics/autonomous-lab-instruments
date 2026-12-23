// Presentation lighting and cameras for the same imaginary room. Visual states only.
import * as T from 'three'
import {mobileDisplay} from 'mobile'
import {paint,group,put,M,glow,label,cyl} from 'kit'
import {plate} from 'labware'
import {block,metal,paper,ink} from 'models'
export function studio({stage,stations,rigs,floor,wall,trim,key,fill,shadow}){
 const V=(...a)=>new T.Vector3(...a)
 const root=put(stage,group('Exhibition finishes'))
 const fixed=[...stage.children]
 const bg=stage.background
 const floorItem=fixed.find(o=>o.material===floor)
 const finishes=[
  {floor:'#ced1d4',top:'#66696f',facia:'#c6c6ca',background:'#ffffff',wall:'#f4f4f4'},
  {floor:'#9da3a6',top:'#242527',facia:'#cbd0cc',background:'#b9c0c6',wall:'#b9c0c6'},
  {floor:'#7d8487',top:'#c5c9c8',facia:'#6f7679',background:'#b4bbc1',wall:'#b4bbc1'}
 ].map(p=>({floor:paint(p.floor,{r:.73}),top:paint(p.top,{r:.38}),facia:paint(p.facia,{r:.59}),wall:paint(p.wall,{r:.78}),background:new T.Color(p.background)}))
 const tops=[],gates=[],allWalls=fixed.filter(o=>o.name==='gallery')
 for(const bench of fixed.filter(o=>o.name==='bench')){
   for(const piece of bench.children){
     if(Math.abs(piece.position.y-.758)<.00001)tops.push([piece,piece.material])
     if(piece.material===trim)gates.push([piece,piece.material])
   }
 }
 const bands={stripe:paint('#ffd000',{r:.51}),guard:paint('#2b2b2c',{r:.61}),washer:paint('#a6a9ac',{r:.4}),arm:paint('#a9adb0',{r:.45,m:.24}),glass:paint('#5f2e0a',{r:.23}),blue:paint('#196591',{r:.32}),navy:paint('#1c2c69',{r:.44}),iris:paint('#513888',{r:.34})}
 const blueSteel=paint('#4884bd',{r:.31})
 const dark=paint('#222222',{r:.35,m:.12}),steel=paint('#818181',{r:.32,m:.46})
 const ghost=paint('#c4c4c4',{r:.62}), light=glow('#dddddd',.8)
 // A stylised plate drawer, blank display and identifying fascia on the existing reader model.
 const reader=stations.vario.holder
 const drawer=put(reader,group('Reader detail'))
 block(drawer,dark,0,.1,.275,.256,.073,.019)
 block(drawer,steel,0,.085,.348,.229,.019,.163)
 block(drawer,ink,0,.103,.364,.221,.022,.164)
 block(drawer,ghost,0,.101,.45,.24,.05,.013,.003)
 block(drawer,dark,0,.114,.371,.146,.008,.107,.002)
 put(drawer,plate({wells:false,mat:M.psWhite}),0,.119,.371)
 block(drawer,dark,.132,.25,.268,.184,.069,.008)
 block(drawer,bands.blue,.132,.25,.272,.16,.049,.004)
 block(drawer,bands.iris,.083,.25,.275,.038,.042,.003)
 block(drawer,bands.blue,.175,.046,.266,.119,.004,.002)
 block(drawer,light,.168,.25,.275,.046,.003,.001)
 for(let i=0;i<23;i++)block(drawer,steel,-.2661,.208,-.153+i*.011,.002,.155,.003,.0006)
 const deco=put(root,group('Rail details'))
 const stripe=put(deco,group('Floor graphic'),0,.003,-.685)
 // These stripes are a graphic, not a safety boundary.
 for(const s of [-1,1]){
  const perimeter=put(stripe,group('Marking'),0,0,.276*s)
  block(perimeter,bands.guard,0,0,0,7.64,.002,.086,.0004)
  for(let i=-34;i<=34;i++){
    const m=block(perimeter,bands.stripe,.109*i,.0015,0,.044,.001,.081,.0003)
    m.rotation.y=-.64
  }
  const elbow=put(stripe,group('Marking'),3.785*s,0,0,0,1.5707963)
  block(elbow,bands.guard,0,0,0,.478,.002,.081,.0004)
  for(let j=-2;j<=2;j++){
   const m=block(elbow,bands.stripe,.107*j,.0015,0,.044,.001,.078,.0003);m.rotation.y=-.64
  }
 }
 const statusMats=['#f9feff','#4bc878','#ffca23','#ea3434'].map(color=>new T.MeshBasicMaterial({color,toneMapped:false}))
 const halos=[]
 const screenBlue=paint('#305185',{r:.29})
 block(drawer,bands.navy,.021,.24,.268,.013,.067,.002)
 block(drawer,blueSteel,-.267,.21,.101,.003,.206,.072)
 for(let j=0;j<10;j++)block(drawer,light,-.269,.133+j*.016,.101,.002,.0008,.071)
 const pop=put(stations.fire.holder,group('Display details'))
 block(pop,screenBlue,0,.573,.317,.198,.103,.003)
 block(pop,bands.iris,-.047,.587,.32,.093,.059,.002)
 block(pop,bands.blue,.048,.562,.32,.089,.047,.002)
 for(let i=0;i<4;i++)block(pop,light,-.057+i*.008,.613-.013*i,.322,.054,.002,.001)
 const column=put(stations.whelix.holder,group('Identification'))
 block(column,bands.navy,.264,1.331,.445,1.147,.019,.004)
 const washerMeshes=[]
 stations.el406.mesh.traverse(o=>{if(o.isMesh&&o.material?.color?.r>.66&&!o.material.map&&!o.material.transparent)washerMeshes.push([o,o.material])})
 for(const sign of [-1,1]){
   for(let j=0;j<20;j++)block(deco,steel,sign*(.08+j*.177),.696,-.686,.012,.003,.01)
   block(deco,bands.guard,sign*3.45,.66,-.558,.223,.052,.007)
   for(let j=0;j<10;j++){
    const mark=block(deco,bands.stripe,sign*3.45-.094+j*.021,.66,-.551,.009,.045,.002,.0006)
    mark.rotation.z=-.42
   }
 }
 const logo=(str,size)=>label(str,{size,weight:500,color:'#292929',px:12})
 const art=[]
 // Small inset lamp is a hypothetical UI indicator, independent of the equipment's own lights.
 const boxLamp=put(drawer,group('File state'),.209,.095,.266)
 block(boxLamp,ink,0,0,0,.036,.033,.005)
 const diode=put(boxLamp,cyl(.009,.004,statusMats[1],{axis:'z'}),0,0,.004)
 diode.traverse(part=>{if(part.isMesh)halos.push(part)})
 for(const [index,carrier] of rigs[0][0].base.children.filter(c=>c.name==='YAM carriage').entries()){
   const ext=put(carrier,group('Carriage nameplate'))
   block(ext,paper,0,.031,.130,.125,.024,.003)
   put(ext,logo('YAM    /    0'+(index+1),.014),0,.031,.132)
   for(const s of [-1,1])for(const b of [-1,1])block(ext,ink,s*.132,.047,b*.092,.011,.003,.011,.001)
   block(ext,bands.arm,0,.029,.128,.31,.028,.004)
   put(ext,cyl(.047,.014,dark),0,.115,0)
   const ring=put(ext,cyl(.048,.009,statusMats[1]),0,.116,0)
   const bar=block(ext,statusMats[1],-.117,.024,.134,.052,.01,.003)
   halos.push(ring,bar)
   art.push(ext)
 }
 const cover=stations.star.mesh.getObjectByName('cover')
 const fixedRail=rigs[0][0].base
 const mobile=mobileDisplay({stage,rail:fixedRail,shadow,halos,light:statusMats[1]})
 let travelling=false
 const soft=put(stage,group("Soft shadows"))
 const railFloor=put(soft,group('Rail shadows'))
 for (const [x,z,w,d,h] of [[-.38,-1.67,2.46,1.43,.78],[1.96,-1.62,.86,.8,.781],[1.02,-1.62,.984,.94,.781],[3.12,-1.69,1.08,1.17,.781],[-2.66,-1.664,1.48,1.28,0]])shadow(soft,x,z,h,w,d,.43)
 shadow(railFloor,0,-.7,0,10.8,1.2,.43)
 for (const a of [-3.43,-1.716,0,1.716,3.43])shadow(railFloor,a,-.68,0,.71,.594,.55)
 soft.visible=false
 const wallItems=allWalls.flatMap(g=>g.children.filter(o=>o.material===wall))
 // Render the lab on a seamless floor for the comparison, as in a studio photograph.
 const cam={
  quant:[[-.48,1.565,2.66],[-.16,.973,1.372],30],
  drop:[[1.24,1.556,2.98],[.745,.95,1.345],30],
  pair:[[.84,2.23,3.61],[0,.89,-.737],33],
  chassis:[[-.14,1.245,.39],[-1.29,.78,-.687],30],
  light:[[-1.166,1.061,-.223],[-1.363,.838,-.656],27],
  lamp:[[2.219,1.027,-1.205],[2.113,.899,-1.412],26],
  room:[[6.31,11.69,9.82],[.34,.54,-.035],29],
  deck:[[-1.104,2.141,.399],[-.53,1.168,-1.555],32],
  across:[[-1.627,2.3,3.75],[.05,1.09,-.852],31],
  arm:[[.53,1.735,.40],[1.448,.996,-.745],33],
  incubator:[[-1.095,1.89,-.004],[-2.36,.943,-1.265],32],
  reader:[[1.384,1.48,-.62],[1.904,.96,-1.552],34],
  source:[[3.765,1.927,1.457],[4.695,1.115,-.011],34],
  board:[[.83,1.717,.246],[1.5,1.009,-1.24],34],
  dish:[[1.595,1.228,-.945],[1.90,.92,-1.328],28],
  wide:[[-.03,6.6,11.43],[-.05,.77,-.179],30],
  detail:[[-.746,1.383,-.50],[-.519,1.065,-1.564],30],
  readout:[[-.994,1.644,2.465],[-.115,.982,1.48],34],
  lid:[[-2.905,1.655,-.262],[-3.528,.96,-1.527],29],
  tip:[[-1.485,1.071,-.17],[-1.09,.97,-.661],28],
  gantry:[[.208,1.52,-.55],[-.19,1.034,-1.41],28],
  sorter:[[2.39,1.726,-.413],[3.112,1.165,-1.581],34]
 }
 const mobileCam={
  pair:[[3.04,1.52,3.16],[1.78,.865,-.094],35],
  arm:[[2.81,1.62,1.874],[1.79,1.178,-.018],34],
  chassis:[[2.824,.86,.901],[1.79,.228,-.15],32],
  across:[[-1.06,2.27,4.22],[.61,.9,-.64],31],
  light:[[1.743,1.157,.429],[1.448,.992,-.052],24]
 }
 function transport(t){
  travelling=t==='mobile'
  fixedRail.visible=deco.visible=railFloor.visible=!travelling
  mobile.visible=travelling
 }
 let used=false
 const settings={environment:stage.environmentIntensity,key:key.intensity,fill:fill.intensity}
 function reset(){
  if(!used)return
  used=false;soft.visible=root.visible=drawer.visible=false
  for(const x of art)x.visible=false
  stage.background=bg;stage.fog=null;floorItem.material=floor
  for(const [obj,old] of [...tops,...gates])obj.material=old
  for(const w of allWalls)w.visible=true
  for(const w of wallItems)w.material=wall
  if(cover)cover.visible=true
  key.intensity=settings.key;fill.intensity=settings.fill;stage.environmentIntensity=settings.environment
  for(const x of Object.values(stations))x.holder.visible=true
 }
 root.visible=drawer.visible=false
 for(const x of art)x.visible=false
 function project(name,look,aspect,q=.5){
   const [eye,at,fov]=(travelling&&mobileCam[name])||cam[name]||cam.room
   const center=V(...at),offset=V(...eye).sub(center)
   const wide=name==='room'||name==='wide'
   const aspectFix=wide?Math.max(.84,1.565/aspect):name==='pair'?(travelling?Math.max(1,1.02/aspect):Math.max(.96,1.55/aspect)):Math.max(.97,1.30/aspect)
   offset.multiplyScalar(aspectFix*(1+.039*(.5-q)))
   offset.applyAxisAngle(V(0,1,0),(q-.5)*(wide?.108:.15))
   return {eye:center.clone().add(offset),center,fov}
 }
 let lastSignal=1
 function signal(i=1){lastSignal=i;for(const light of halos)light.material=statusMats[i]||statusMats[0]}
 function set(name='room',look=1){
   const p=finishes[look]
   used=true;soft.visible=root.visible=drawer.visible=true
   for(const x of art)x.visible=true
   stage.background=p.background;floorItem.material=p.floor
   stripe.visible=look!==0
   for(const [o,mat] of washerMeshes)o.material=look===0?mat:bands.washer
   stage.fog=new T.Fog(p.background,15.4,23.75)
   signal(lastSignal)
   for(const [o] of tops)o.material=p.top
   for(const [o] of gates)o.material=p.facia
   for(const w of allWalls)w.visible=false
   for(const w of wallItems)w.material=p.wall
   if(cover)cover.visible=!['deck','detail','gantry'].includes(name)
   key.intensity=1.44;fill.intensity=.46;stage.environmentIntensity=.47
   for(const st of Object.values(stations)){st.b.visible=false;st.holder.visible=true}
   transport(travelling?'mobile':'rail')
   // Framing offsets are for the stills. They do not represent any transfer or joint path.
   const pose={room:0,wide:0,across:0,deck:.306,incubator:-.65,arm:.049,
     reader:.179,board:.062,detail:-.33,tip:0,dish:.36,gantry:.327,source:.32,sorter:.13}
   rigs[0][0].animate(pose[name]||0)
 }
 return {project,set,reset,signal,transport,mobile,names:Object.keys(cam)}
}
