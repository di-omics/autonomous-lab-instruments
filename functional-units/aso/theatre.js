// Original art direction for an empty exhibition carrier. These deformations
// are keyed to film time and the decorative meshes, with no device interface.
import * as T from 'three'
import {group,put,paint,label} from 'kit'
import {block} from 'models'
const V=(...a)=>new T.Vector3(...a)
const lerp=(a,b,p)=>a+(b-a)*p
const turn=(axis,r)=>new T.Quaternion().setFromAxisAngle(axis,r)
const ease=(v)=>{const x=Math.min(1,Math.max(0,v));return x*x*x*(x*(x*6-15)+10)}
const tag=(name,size,color='#242630')=>label(name,{size,weight:600,px:20,color})
const pickX=-.836, parkX=.612, endX=1.929
const liftOff=.04
const up=V(0,0,1)
const remember=o=>[o,o.position.clone(),o.quaternion.clone(),o.visible]
function restore(list){
  for(const [o,p,q,visible] of list){o.position.copy(p);o.quaternion.copy(q);o.visible=visible}
}

// Keep the illustrated shells attached to their original pivots as the
// shoulder unfolds. The jaws approach the orange tab from opposite sides.
function articulated(shell,reverse){
  const parts=shell.children
  const rest=parts.map(remember)
  const [,,arm,fore,wrist,,palm,jawA,jawB]=rest.map(x=>x[1])
  const radial=V(1,0,0).applyQuaternion(rest[0][2])
  const theta=Math.atan2(radial.y,radial.x)
  const axis=V(-radial.y,radial.x,0)
  const basic=remember(shell)
  const facing=basic[2].clone().multiply(turn(up,(reverse?-1:1)*Math.PI/2-theta))
  const upright=turn(axis,.1508)
  const mid=jawA.clone().lerp(jawB,.5).sub(palm).applyQuaternion(upright).add(palm)
  function pose(low,resting,grip){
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
      if(i>6)part.position.addScaledVector(radial,(i===7?1:-1)*(.015*(1-grip)+.0014))
    }
    return shell.localToWorld(mid.clone().add(dw))
  }
  return {pose,reset:()=>restore([basic,...rest])}
}

export function createTheatre({stage,rail,mobile,stations,camera,ctl,renderer,draw,shadow,exhibit}){
  const art=put(stage,group('Display transfer'))
  const silver=paint('#aab2b7',{m:.6,r:.29}), ceramic=paint('#e6e9e9',{r:.42})
  const dark=paint('#262d37',{r:.4}), edge=paint('#505966',{m:.4,r:.33})
  const orange=paint('#ff5d18',{r:.26}),white=paint('#f6f7f6',{r:.42})
  const ink=paint('#13344f',{r:.3}),gold=paint('#ee983a',{r:.4})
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
  const grip=put(art,group('Carrier 07'))
  block(grip,dark,0,.003,0,.147,.006,.098,.002)
  block(grip,orange,0,.014,0,.154,.02,.104,.003)
  block(grip,white,0,.025,0,.143,.004,.093,.002)
  block(grip,ink,0,.027,0,.13,.002,.079,.0009)
  block(grip,orange,0,.04,0,.068,.026,.021,.002)
  block(grip,ceramic,0,.0536,0,.064,.0016,.019,.0006)
  put(grip,tag('07',.022,'#ffffff'),.049,.029,.003,-Math.PI/2)
  for(let j=0;j<6;j++)block(grip,white,-.061+j*.0036,.029,-.003,j%3===0?.0022:.0014,.001,.037,.0002)
  for(const sign of [-1,1]){
    block(grip,dark,sign*.058,.014,.052,.026,.012,.001,.0003)
    block(grip,white,sign*.058,.014,.053,.01,.003,.0008,.0003)
  }
  put(grip,tag('C  /  0 7',.012,'#1b2026'),0,.014,.0527)
  const port=(x,name,kind)=>{
    const s=put(art,group(name),x)
    const shelf=put(s,group('Exhibit drawer'))
    block(shelf,dark,0,-.029,0,.245,.026,.197,.005)
    block(shelf,silver,0,-.015,0,.231,.012,.183,.004)
    block(shelf,ink,0,-.005,0,.176,.01,.123,.002)
    for(const side of [-1,1]){
      block(shelf,edge,side*.096,-.003,0,.01,.015,.138,.002)
      block(shelf,silver,side*.103,-.038,-.06,.011,.017,.28,.002)
      for(const b of [-1,1])block(shelf,white,side*.083,.001,b*.048,.008,.014,.019,.001)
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
  block(scan,line,0,.059,0,.174,.0014,.002,.0004)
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
    renderer.setPixelRatio(Math.min(originalRatio,1.28))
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
      target.y+=.102+.071*transit+.02*swap
      target.z+=.086+.053*transit
      target.x+=(.085*(1-cut)-.057*cut)*direction
      const reach=1.07+.42*swap+.94*transit+(cart?.18:0)
      offset.set(yaw*reach, (.53+.29*swap)*reach, (.59+.30*transit)*reach)
      if(cart)offset.z=.48*reach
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
      carriages[0].position.x=x1-contact.dx-.94*a(10.12,12.51)
      carriages[1].position.x=x2-contact.dx+1.21*(1-a(10.15,12.58))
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
