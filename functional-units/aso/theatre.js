// Original art direction for an empty, shallow 384-well screening plate. These deformations
// are keyed to film time and the decorative meshes, with no device interface.
import * as T from 'three'
import {group,put,paint,label,decal} from 'kit'
import {PLATE,plate,wellXZ} from 'labware'
import {block} from 'models'
const V=(...a)=>new T.Vector3(...a)
const lerp=(a,b,p)=>a+(b-a)*p
const turn=(axis,r)=>new T.Quaternion().setFromAxisAngle(axis,r)
const ease=(v)=>{const x=Math.min(1,Math.max(0,v));return x*x*x*(x*(x*6-15)+10)}
const tag=(name,size,color='#242630')=>label(name,{size,weight:600,px:20,color})
const pickX=-.836, parkX=.612, endX=1.929
// The lower skirt is wider than the white sidewall on the hall plate.
const wallInset=.0016, wallSide=PLATE.d/2-wallInset
const liftOff=.0355
const up=V(0,0,1)
const remember=o=>[o,o.position.clone(),o.quaternion.clone(),o.visible]
function restore(list){
  for(const [o,p,q,visible] of list){o.position.copy(p);o.quaternion.copy(q);o.visible=visible}
}

// Keep the illustrated shells attached to their original pivots as the
// shoulder unfolds. Illustrated pads meet opposite long sides of the empty plate.
function articulated(shell,reverse){
  const parts=shell.children
  const rest=parts.map(remember)
  // Display-only side pads. Both shells use the same art, mirrored on the cart.
  const bridge=put(parts[6],group('Jaw slide'))
  const frame=paint('#252b31',{m:.29,r:.38}),accent=paint('#9ca6ad',{m:.62,r:.31})
  block(bridge,frame,0,0,-.050,.164,.038,.017,.002)
  for(const side of [-1,1]){
    block(bridge,accent,0,side*.019,-.050,.155,.0012,.004,.0004)
    block(bridge,frame,side*.079,0,-.054,.009,.041,.016,.0014)
  }
  bridge.visible=false
  const shoes=[bridge]
  for(const [n,sgn] of [[7,-1],[8,1]]){
    const shoe=put(parts[n],group('Plate shoe'))
    const rubber=paint('#1b2128',{r:.74}),alloy=paint('#414952',{r:.4,m:.22})
    block(shoe,alloy,0,sgn*.0018,.0149,.031,.010,.0338,.0018)
    const pad=block(shoe,rubber,0,sgn*.009,.027,.031,.0045,.008,.00065)
    pad.name='Sidewall contact'
    block(shoe,alloy,0,sgn*.003,.009,.029,.011,.021,.001)
    for(const x of [-.009,.009])block(shoe,rubber,x,-sgn*.00335,.025,.003,.0009,.006,.0003)
    shoe.visible=false
    shoes.push(shoe)
  }
  const [,,arm,fore,wrist,,palm,jawA,jawB]=rest.map(x=>x[1])
  const radial=V(1,0,0).applyQuaternion(rest[0][2])
  const theta=Math.atan2(radial.y,radial.x)
  const axis=V(-radial.y,radial.x,0)
  const basic=remember(shell)
  const facing=basic[2].clone().multiply(turn(up,(reverse?-1:1)*Math.PI/2-theta))
  const upright=turn(axis,.1508)
  const mid=jawA.clone().lerp(jawB,.5).sub(palm).applyQuaternion(upright).add(palm)
  function pose(low,resting,grip){
    for(const shoe of shoes)shoe.visible=true
    const upAngle=lerp(.64,.705,low)-.42*resting
    const outAngle=lerp(-.78,-.322,low)-.05*resting
    const a=turn(axis,upAngle),b=turn(axis,outAngle)
    shell.quaternion.copy(facing)
    const df=fore.clone().sub(arm).applyQuaternion(a).add(arm).sub(fore)
    const dw=wrist.clone().sub(fore).applyQuaternion(b).add(fore).sub(wrist).add(df)
    for(let i=2;i<9;i++){
      const [part,p,q]=rest[i]
      part.position.copy(p)
      part.quaternion.copy(q)
      if(i===2)part.quaternion.premultiply(a)
      if(i===3){part.quaternion.premultiply(b);part.position.add(df)}
      if(i>=4)part.position.add(dw)
      if(i>=6){
        part.position.sub(dw).sub(palm).applyQuaternion(upright).add(palm).add(dw)
        part.quaternion.premultiply(upright)
      }
      if(i>6)part.position.addScaledVector(radial,(i===7?1:-1)*(.019*(1-grip)+wallSide-.01175))
    }
    return shell.localToWorld(mid.clone().add(dw))
  }
  return {pose,reset:()=>{for(const shoe of shoes)shoe.visible=false;restore([basic,...rest])}}
}

export function createTheatre({stage,rail,mobile,stations,camera,ctl,renderer,draw,shadow,exhibit}){
  const art=put(stage,group('Display transfer'))
  const silver=paint('#aab2b7',{m:.6,r:.29}), ceramic=paint('#e6e9e9',{r:.42})
  const dark=paint('#262d37',{r:.4}), edge=paint('#505966',{m:.4,r:.33})
  const gold=paint('#ee983a',{r:.4})
  const signal=['#b3c0cc','#4de7a1','#f8b344','#fd5c46'].map(color=>new T.MeshBasicMaterial({color,toneMapped:false}))
  const leds=[]
  const carriages=rail.children.filter(o=>o.name==='YAM carriage')
  const crossbar=mobile.getObjectByName('Shoulder beam')
  const mounts=['YAM 2','YAM 1'].map(n=>crossbar.getObjectByName(n))
  const fixed=carriages.map(c=>articulated(c.getObjectByName('I2RT YAM'),false))
  const moving=mounts.map(c=>articulated(c.getObjectByName('I2RT YAM'),true))
  const retained=[...carriages,mobile,crossbar,...mounts].map(remember)
  const drawer=stations.vario.holder.getObjectByName('Reader detail')
  // The existing still model has a placeholder in its drawer. It comes
  // back unchanged when the user leaves playback.
  const originalDrawer=drawer.children.slice(1,6)
  // Use the hall's molded 16 × 24 plate. wells:false omits the liquid mesh.
  const grip=put(art,plate({n:384,wells:false,lid:false,mat:paint('#fbfbf8',{r:.37})}))
  grip.name='SBS plate 07'
  Object.assign(grip.userData,{n:384,rows:16,cols:24})
  const {w,d,h}=PLATE
  const black=paint('#202429',{r:.48}),blue=paint('#164480',{r:.4})
  // Tint the recesses locally so the open grid reads under the soft room light.
  const [,body,deck,bottom]=grip.children
  deck.name='384 open wells'
  bottom.material=paint('#747f8c',{r:.58})
  for(const part of [body,deck]){
    part.geometry=part.geometry.clone()
    const {position,normal}=part.geometry.attributes
    const colors=new Float32Array(position.count*3).fill(1)
    for(let i=0;i<position.count;i++){
      const inner=Math.abs(position.getX(i))<.054 && Math.abs(position.getZ(i))<.036
      if(!inner||normal.getY(i)>.8)continue
      const y=(part.position.y+position.getY(i))/h
      const shade=.10+.33*y*y
      colors[3*i]=shade*.85
      colors[3*i+1]=shade
      colors[3*i+2]=shade*1.15
    }
    part.geometry.setAttribute('color',new T.BufferAttribute(colors,3))
    part.material=part.material.clone()
    part.material.vertexColors=true
  }
  // Registration marks sit on the rim, leaving every well open.
  const rim=decal(w,d,(ctx,W,D)=>{
    ctx.fillStyle='#29405b'
    ctx.font='bold 2.3px Helvetica, Arial, sans-serif'
    ctx.textAlign='center'
    for(let c=0;c<24;c++)ctx.fillText(String(c+1),W/2+1000*wellXZ(384,0,c)[0],4.7)
    for(let r=0;r<16;r++)ctx.fillText(String.fromCharCode(65+r),6.2,D/2+1000*wellXZ(384,r,0)[1])
    ctx.fillStyle='#164480'
    ctx.beginPath()
    ctx.moveTo(5,4);ctx.lineTo(9,4);ctx.lineTo(9,7.5);ctx.fill()
  },{px:9})
  put(grip,rim,0,h+.00005,0,-Math.PI/2)
  for(const sign of [-1,1]){
    const end=put(grip,group('Plate identity'),sign*(w/2-wallInset+.0001),.0081,0,0,sign*Math.PI/2)
    block(end,blue,.014,0,0,.027,.008,.0003,.0001)
    put(end,tag('07',.0067,'#fff'),.014,0,.00028)
    for(let j=0;j<11;j++)block(end,black,-.029+j*.00227,0,.0001,j%3===1?.0015:.00078,.0066,.0002,.00006)
    const side=put(grip,group('Long side label'),0,.0081,sign*(wallSide+.0001),0,sign===1?0:Math.PI)
    put(side,tag('SBS   384',.0049,'#29405b'),-.039,0,.00012)
    put(side,tag('07',.0067,'#143f78'),.043,0,.00012)
  }
  const port=(x,name,kind)=>{
    const s=put(art,group(name),x)
    const shelf=put(s,group('Exhibit drawer'))
    block(shelf,dark,0,-.029,0,.245,.026,.197,.005)
    block(shelf,silver,0,-.015,0,.231,.012,.183,.004)
    block(shelf,black,0,-.005,0,.150,.01,.108,.002)
    for(const i of [-1,1])for(const j of [-1,1]){
      block(shelf,dark,i*.0709,.0027,j*.04175,.008,.0054,.024,.001)
      block(shelf,dark,i*.0629,.0027,j*.04975,.024,.0054,.008,.001)
    }
    for(const side of [-1,1]){
      block(shelf,edge,side*.096,-.003,0,.01,.015,.138,.002)
      block(shelf,silver,side*.103,-.038,-.06,.011,.017,.28,.002)
    }
    block(shelf,ceramic,0,-.03,.099,.252,.046,.009,.004)
    block(shelf,dark,.078,-.03,.104,.05,.012,.002,.0006)
    leds.push(block(shelf,signal[0],.078,-.03,.1054,.041,.005,.002,.0005))
    put(shelf,tag(name,.017),-.035,-.03,.1045)
    shadow(shelf,0,0,.0002,.202,.154,.51)
    // The body sits on the edge of the black worktop. An apron runs
    // down the cabinet face, with two angled supports below the tray.
    block(s,edge,0,-.118,-.242,.279,.016,.102,.003)
    block(s,ceramic,0,-.183,-.197,.276,.133,.022,.003)
    block(s,dark,0,-.196,-.185,.233,.055,.004,.001)
    put(s,tag(['01    DECK','02    RELAY','03    READER'][kind],.024,'#ffffff'),0,-.196,-.1815)
    for(const sign of [-1,1]){
      block(s,silver,.115*sign,-.098,-.131,.021,.028,.222,.004)
      const brace=block(s,edge,.113*sign,-.158,-.111,.016,.021,.208,.003)
      brace.rotation.x=-.69
    }
    if(kind===1){
      block(s,edge,0,-.085,-.161,.302,.06,.27,.008)
      block(s,ceramic,0,-.125,-.169,.31,.077,.215,.011)
      block(s,dark,0,-.082,-.032,.235,.032,.029,.003)
      for(const side of [-1,1]){
        block(s,silver,side*.112,-.063,-.137,.038,.051,.228,.005)
        block(s,edge,side*.129,.014,-.079,.023,.027,.05,.005)
        block(s,gold,side*.129,.016,-.052,.014,.004,.004,.0006)
      }
    }else{
      block(s,edge,0,-.076,-.204,.271,.054,.201,.006)
      block(s,dark,0,-.071,-.103,.256,.033,.01,.002)
      for(const side of [-1,1])block(s,silver,.101*side,-.053,-.142,.016,.01,.236,.001)
    }
    return s
  }
  const docks=[port(pickX,'DECK',0),port(parkX,'RELAY',1),port(endX,'READER',2)]
  const scan=put(art,group('Identity check'))
  const line=new T.MeshBasicMaterial({color:'#66e7cf',transparent:true,opacity:.85,toneMapped:false})
  block(scan,line,0,.024,0,.174,.0014,.002,.0004)
  const originalRatio=renderer.getPixelRatio()
  let visible=false,layout=null,contact,theme
  art.visible=false
  function leave(){
    if(!visible)return
    visible=false
    art.visible=false
    for(const arm of [...fixed,...moving])arm.reset()
    restore(retained)
    for(const item of originalDrawer)item.visible=true
    renderer.setPixelRatio(originalRatio)
    ctl.enabled=true
    layout=null
  }

  function setup(kind,look){
    const cart=kind==='mobile'
    if(visible)leave()
    visible=art.visible=true
    layout=kind;theme=look
    exhibit.transport(kind)
    exhibit.set('room',look)
    for(const item of originalDrawer)item.visible=false
    ctl.enabled=false
    renderer.setPixelRatio(Math.min(originalRatio,1.5))
    // Both illustrations put the same prop at the same three display trays.
    // Set complete rotations so changing rigs repeatedly cannot retain a
    // previous Euler representation in the illustrated shoulders.
    mobile.rotation.set(0,Math.PI,0)
    mobile.position.set(0,0,-.625)
    crossbar.position.y=.654
    for(const o of mounts)o.rotation.set(0,0,0)
    for(const c of carriages)c.position.x=0
    const joint=(cart?moving:fixed)[0].pose(1,0,1)
    contact={y:joint.y-liftOff,z:joint.z,dx:joint.x+(cart?.344:0)}
    for(const d of docks){d.position.y=contact.y;d.position.z=contact.z}
  }

  // The camera follows a bounded composition, with static alternatives
  // for reviewers comparing a particular frame across two replays.
  function compose(t,focus,view,cart){
    const ramp=(a,b)=>ease((t-a)/(b-a))
    const wide=Math.max(1,1.61/camera.aspect)
    const target=focus.clone()
    const offset=V()
    let fov=32
    if(view==='follow'){
      const opening=1-ramp(.25,2.35),finish=ramp(19.8,22)
      const transit=ramp(3.85,5.8)-ramp(6.45,8.45)+ramp(14,15.85)-ramp(16.5,18.65)
      const swap=ramp(8.85,9.8)-ramp(12.4,13.2)
      const cut=ramp(4.4,7.9)-ramp(15.25,18)
      const direction=cart?-1:1
      const dockYaw=cart?-.93:1.04
      const yaw=lerp(direction*1.04,dockYaw,cut)
      target.y+=.044+.056*transit-.022*swap
      target.z+=.028+.049*transit
      target.x+=(.022*(1-cut)-.018*cut)*direction
      const reach=.485-.080*swap+.49*transit+(cart?.036:0)
      offset.set(yaw*reach, (.57+.68*swap)*reach, (.59+.30*transit)*reach)
      if(cart)offset.z=.48*reach
      // The dock needs a clear sight line as the other wrist approaches.
      const dockView=ramp(9.5,10.42)-ramp(12.06,12.98)
      target.lerp(focus,dockView)
      target.y+=.008*dockView
      offset.z=lerp(offset.z,.125,dockView)
      offset.x=lerp(offset.x,.139*direction,dockView)
      offset.y=lerp(offset.y,.315,dockView)
      const center=V(.51,1.01,-.96)
      target.lerp(center,opening*.95+finish*.72)
      offset.lerp(V(cart?-2.9:2.93,2.25,3.53),opening+finish*.92)
      offset.multiplyScalar(Math.max(.94,1.3/camera.aspect))
    }else{
      target.set(.48,1,-.918)
      if(view==='top') offset.set(.01,5.85,.025)
      if(view==='front') offset.set(.02,1.65,5.86)
      if(view==='wide') offset.set(3.72,3.47,4.22)
      offset.multiplyScalar(wide)
    }
    camera.position.copy(target).add(offset)
    camera.fov=fov
    camera.updateProjectionMatrix()
    ctl.target.copy(target)
    camera.lookAt(target)
  }

  function show(view,kind,look,angle){
    if(kind!==layout||look!==theme||!visible)setup(kind,look)
    const t=view.t, a=(s,f)=>ease((t-s)/(f-s))
    const cart=kind==='mobile'
    const arms=cart?moving:fixed
    const x1=lerp(pickX,parkX,a(5.4,7.7)),x2=lerp(parkX,endX,a(15.4,18))
    const low1=a(2.6,3.5)-a(3.9,5.12)+a(7.7,8.8)-a(9.3,10.1)
    const low2=a(12.6,13.62)-a(14,15.22)+a(18,19.1)-a(19.55,20.41)
    const g1=a(3.5,3.9)-a(8.8,9.3),g2=a(13.62,14)-a(19.1,19.55)
    const rest1=1-a(1.35,2.56)+a(10.08,11.23)
    const rest2=1-a(11.82,12.6)+a(20.4,21.5)
    if(cart){
      mobile.position.x=x1+.344-contact.dx-.688*a(10.15,12.55)+(x2-parkX)
      crossbar.position.y=.654+.028*(a(4.03,5.18)-a(7.6,8.5)+a(14.12,15.23)-a(17.87,18.8))
    }else{
      carriages[0].position.x=x1-contact.dx-.94*a(10.08,11.78)
      carriages[1].position.x=x2-contact.dx+1.21*(1-a(11.35,12.59))
    }
    const left=arms[0].pose(low1,rest1,g1),right=arms[1].pose(low2,rest2,g2)
    const source=docks[0].children[0],receiver=docks[2].children[0]
    source.position.z=-.153*(1-a(.89,2.42)+a(5.28,6.69))
    receiver.position.z=-.144*(1-a(15.65,17.76)+a(20.25,21.8))
    const hand={ 'YAM 01':left, 'YAM 02':right }[view.support]
    if(hand){grip.position.copy(hand);grip.position.y-=liftOff}
    else if(view.support==='Shared dock')grip.position.copy(docks[1].position)
    else grip.position.copy((view.support==='Deck tray'?source:receiver).getWorldPosition(V()))
    scan.visible=t>=10.08&&t<11.45
    scan.position.copy(docks[1].position);scan.position.z+=.056*Math.cos(Math.PI*a(10.08,11.45))
    const colors=[t<5.1?1:0,view.held?3:t<8.8?0:t<11.8?2:t<14.5?1:0,t>=18.8?1:0]
    leds.forEach((lamp,i)=>{lamp.material=signal[colors[i]]})
    exhibit.signal(view.held?2:t>=22?0:1)
    compose(t,grip.position,angle,cart)
    draw(performance.now())
  }
  return {show,leave,get active(){return visible}}
}
