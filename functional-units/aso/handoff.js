// Keyframed exhibit. The blue token and stands are fictional display props.
// All poses are local artwork coordinates. No hardware or operating procedure.
import * as T from 'three'
import {group,put,paint,label} from 'kit'
import {block} from 'models'

const V=(...p)=>new T.Vector3(...p)
const clamp=x=>Math.max(0,Math.min(1,x))
const ease=x=>{const t=clamp(x);return t*t*t*(t*(t*6-15)+10)}
const curve=(t,a,b)=>ease((t-a)/(b-a))
const mix=(a,b,u)=>a+(b-a)*u
const up=V(0,0,1)
const turn=(axis,angle)=>new T.Quaternion().setFromAxisAngle(axis,angle)

// Turn a posed display mesh into an articulated visual. The model's own
// elbow and wrist origins stay coincident along the arc. The tool stays level.
function shell(obj,angle) {
  const parts=obj.children
  const home=parts.map(p=>({point:p.position.clone(),rotation:p.quaternion.clone()}))
  const center=home[7].point.clone().lerp(home[8].point,.5)
  const radial=center.clone().setZ(0).normalize()
  const elbow=home[3].point, wrist=home[4].point
  const axis=V(radial.y,-radial.x,0)
  const original=obj.quaternion.clone()
  const facing=original.clone().multiply(turn(up,angle-Math.atan2(center.y,center.x)))
  const extent=Math.hypot(center.x,center.y)
  const hand=()=>obj.localToWorld(center.clone().add(offset))
  const offset=V()
  function pose(lift,closure) {
    obj.quaternion.copy(facing)
    const rot=turn(axis,lift*.53)
    offset.copy(wrist).sub(elbow).applyQuaternion(rot).add(elbow).sub(wrist)
    for(let i=3;i<9;i++) {
      const p=parts[i],rest=home[i]
      p.position.copy(rest.point)
      p.quaternion.copy(rest.rotation)
      if(i===3)p.quaternion.premultiply(rot)
      else p.position.add(offset)
      if(i>=7) {
        const sign=Math.sign(rest.point.clone().sub(center).dot(radial))
        p.position.addScaledVector(radial,sign*(1-closure)*.011)
      }
    }
  }
  function reset(){
    obj.quaternion.copy(original)
    parts.forEach((p,i)=>{p.position.copy(home[i].point);p.quaternion.copy(home[i].rotation)})
  }
  return {hand,pose,extent,reset}
}

export function handoff({stage,rail,mobile,stations,camera,ctl,renderer,draw,shadow}){
  const exhibition=put(stage,group('Illustrative handoff'))
  const foreground=[stage.children.find(c=>c.name==='bench'&&c.position.z>1),...['tape','q7','qx'].map(id=>stations[id].holder)]
  const slides=rail.children.filter(o=>o.name==='YAM carriage')
  const lift=mobile.getObjectByName('Shoulder beam')
  const shoulders=[1,2].map(id=>lift.getObjectByName('YAM '+id))
  const mounted=slides.map((s,i)=>shell(s.getObjectByName('I2RT YAM'),i?Math.PI:0))
  const wheeled=shoulders.map(s=>shell(s.getObjectByName('I2RT YAM'),Math.PI/2))
  const initial=[...slides, mobile, ...shoulders, lift].map(o=>[o,o.position.clone(),o.quaternion.clone()])
  const paintBlue=paint('#1160e7',{r:.26,m:.22}),pale=paint('#d9e0e5',{r:.38})
  const black=paint('#27323a',{r:.45}),steel=paint('#9da6ab',{m:.5,r:.28})
  const lit=new T.MeshBasicMaterial({color:'#6ad4ff'}),white=paint('#f5f6f4',{r:.35})
  const token=put(exhibition,group('Blue carrier'))
  block(token,paintBlue,0,.014,0,.149,.028,.104,.006)
  block(token,pale,0,.029,0,.134,.006,.09,.002)
  block(token,paintBlue,0,.042,0,.031,.027,.032,.003)
  for(const sign of [-1,1]){
    block(token,lit,0,.016,sign*.052,.114,.004,.002,.0006)
    block(token,paintBlue,sign*.049,.033,0,.028,.004,.06,.001)
  }
  const desks=[-1.5,0,1.5].map((x,i)=>{
    const desk=put(exhibition,group('Display support'),x)
    const panel=put(desk,group('Plinth'))
    block(panel,steel,0,-.5,0,.09,1,.085,.005)
    block(panel,black,0,-.982,0,.32,.036,.24,.009)
    const top=put(desk,group('Top'))
    block(top,black,0,-.024,0,.222,.039,.186,.008)
    block(top,white,0,-.003,0,.211,.006,.181,.003)
    block(top,lit,0,-.02,.094,.139,.004,.004,.001)
    const beam=block(desk,steel,0,-.047,0,.118,.035,.32,.006)
    const badge=put(desk,label(['A','B','C'][i],{size:.067,weight:600,px:32,color:'#303840'}),0,-.16,.048)
    const deck=block(desk,pale,0,-.166,.044,.144,.114,.006,.002)
    shadow(top,0,0,.0001,.193,.145,.35)
    return (y,z,onBase)=>{
      const outward=onBase?1:-1
      desk.position.set(x,y,z)
      panel.scale.y=y-.055
      panel.position.set(0,-.055,outward*.315)
      beam.position.z=outward*.153
      badge.position.z=outward*.315+.05
      deck.position.z=outward*.315+.045
    }
  })
  let live=false, mode=null, originalRatio
  function restore(){
    for(const [o,p,q] of initial){o.position.copy(p);o.quaternion.copy(q)}
    for(const arm of [...mounted,...wheeled])arm.reset()
    exhibition.visible=false
    for(const obj of foreground)obj.visible=true
  }
  exhibition.visible=false
  function exit(){
    if(!live)return
    restore()
    renderer.setPixelRatio(originalRatio)
    live=false
  }
  function seek(seconds,platform) {
    const t=Math.min(18,Math.max(0,seconds))
    const onBase=platform==='mobile'
    const a=(l,r)=>curve(t,l,r)
    if(!live||mode!==platform){
      if(!live){
        originalRatio=renderer.getPixelRatio()
        renderer.setPixelRatio(Math.min(originalRatio,1.25))
      }
      restore()
      exhibition.visible=true
      if(onBase)for(const obj of foreground)obj.visible=false
      live=true;mode=platform
    }
    const arms=onBase?wheeled:mounted
    const left=mix(-1.5,0,a(2.6,5.6))
    const right=mix(0,1.5,a(11.4,14.6))
    const down1=a(.28,1.25)-a(1.65,2.55)+a(5.65,6.65)-a(7.1,8)
    const down2=a(9.28,10.2)-a(10.55,11.35)+a(14.65,15.63)-a(16.05,17.05)
    const carry1=a(1.25,1.6)-a(6.7,7.08)
    const carry2=a(10.2,10.52)-a(15.65,16.02)
    if(onBase){
      mobile.rotation.y=0
      for(const s of shoulders)s.rotation.y=0
      mobile.position.x=left+.344-.688*a(7.9,9.25)+right
      lift.position.y=.892+.075*(a(1.7,2.65)-a(5.55,6.55)+a(10.6,11.5)-a(14.53,15.56))
    }else{
      slides[0].position.x=left-arms[0].extent-.93*a(7.9,9.6)
      slides[1].position.x=right+arms[1].extent+1.16*(1-a(7.05,9.25))
    }
    arms[0].pose(1-down1,carry1)
    arms[1].pose(1-down2,carry2)
    const h=arms.map(a=>a.hand())
    const y=onBase?1.076:.838
    const z=onBase?arms[0].extent-.108:-.687
    desks.forEach(d=>d(y,z,onBase))
    // During a carry the prop follows the visible jaws. The center stand
    // supports it throughout the time between release and the second grip.
    const owner=t<1.60?'A':t<6.70?'left':t<10.52?'B':t<15.65?'right':'C'
    if(owner==='left'||owner==='right'){
      const grip=h[owner==='left'?0:1]
      token.position.copy(grip);token.position.y-=.04475
    }else token.position.set(({A:-1.5,B:0,C:1.5})[owner],y,z)
    const x=left+right
    const towards=a(5.1,7.8)-a(10.6,12.6)
    const pullout=.75*(1-a(0,1.25))+.68*a(16.6,18)
    const focus=V(x*.96,y+(onBase?-.025:.115),z+(onBase?-.15:0))
    const length=Math.max(1,1.39/camera.aspect)*(1+pullout)
    const offset=V((onBase?1:.32)-(onBase?2:.66)*a(1,16),onBase?.96:.588,(onBase?2.18:1.74)+.48*towards)
    ctl.target.copy(focus)
    camera.position.copy(focus).addScaledVector(offset,length)
    camera.fov=33;camera.updateProjectionMatrix()
    ctl.update();draw(performance.now())
    const cue=t<1.6?'Arm 1 approaches':t<5.65?'Arm 1 carries':t<7.08?'Arm 1 releases':t<9.28?'Carrier supported':t<10.52?'Arm 2 takes over':t<14.65?'Arm 2 carries':t<16.05?'Arm 2 releases':'Transfer complete'
    return {owner,cue,point:token.position.toArray()}
  }
  return {exit,seek}
}
