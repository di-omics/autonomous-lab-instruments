// Original static artwork based on the FLOW base and LinearBot silhouette.
// The arm visuals reuse the licensed YAM shells already present in the room.
// This is an illustration. It has no physics, travel, control surface, or collision model.
import * as T from 'three'
import {group,put,paint,cyl,label} from 'kit'
import {block} from 'models'
export function mobileDisplay({stage,rail,shadow,halos,light}){
 const body=put(stage,group('I2RT mobile concept'),1.78,0,-.17,0,.19)
 const ivory=paint('#e6e7e5',{r:.31,m:.09}),alloy=paint('#bdc3c6',{m:.65,r:.34}),bright=paint('#dfe4e6',{m:.42,r:.22})
 const core=paint('#41474f',{r:.29,m:.29}),graphite=paint('#21272d',{r:.45}),rubber=paint('#17191c',{r:.8})
 const control=paint('#c02725',{r:.38}),brass=paint('#f4b933',{r:.37}),glass=paint('#234c69',{r:.22})
 const part=(owner,mat,x,y,z,w,h,d,r=.004)=>block(owner,mat,x,y,z,w,h,d,r)
 const bolt=(o,x,y,z,r=.005,m=graphite,axis='y')=>put(o,cyl(r,.002,m,{axis,seg:10}),x,y,z)
 const emblem=(g,txt,x,y,z,sz,c='#3b4248')=>put(g,label(txt,{size:sz,weight:600,px:16,color:c}),x,y,z)
 const base=put(body,group('FLOW body'))
 shadow(body,0,0,0,1.42,1.24,.49)
 shadow(body,0,0,0,.96,.89,.66)
 for(const sx of [-1,1])for(const sz of [-1,1]){
   const leg=put(base,group('Caster'),sx*.233,0,sz*.205,0,.14*sz+.13*sx)
   shadow(leg,0,0,0,.24,.23,.77)
   put(leg,cyl(.047,.049,core),0,.09,0)
   part(leg,alloy,0,.085,0,.106,.056,.083,.011)
   for(const side of [-1,1]){
     const off=side*.047
     put(leg,cyl(.055,.025,rubber,{axis:'x',bevel:.005}),off-.0125,.055,0)
     put(leg,cyl(.034,.026,graphite,{axis:'x'}),off-.013,.055,0)
     put(leg,cyl(.024,.027,alloy,{axis:'x'}),off-.0135,.055,0)
     put(leg,cyl(.012,.029,core,{axis:'x'}),off-.0145,.055,0)
   }
 }
 part(base,graphite,0,.136,0,.572,.066,.536,.019)
 part(base,ivory,0,.173,0,.650,.087,.595,.026)
 part(base,alloy,0,.217,0,.620,.015,.570,.006)
 part(base,ivory,0,.260,0,.656,.084,.598,.024)
 part(base,graphite,0,.299,0,.627,.011,.572,.005)
 part(base,core,0,.305,0,.626,.006,.571,.002)
 for(const side of [-1,1]){
   part(base,alloy,side*.176,.322,-.022,.038,.028,.50)
   part(base,graphite,side*.176,.337,-.022,.009,.002,.493)
   part(base,bright,side*.186,.337,-.022,.008,.002,.498)
   for(let i=0;i<6;i++)bolt(base,side*.296,.308,-.25+i*.1,.005)
   for(let i=0;i<9;i++)part(base,core,side*.328,.258,-.19+.014*i,.0025,.029,.005,.001)
   for(const px of [-.276,.276])for(const y of [.172,.26])bolt(base,px,y,.299,.005,core,'z')
 }
 part(base,graphite,-.128,.26,.3,.124,.035,.006)
 part(base,alloy,-.128,.26,.304,.105,.014,.005)
 emblem(base,'I2RT',.172,.26,.300,.027)
 part(base,graphite,.159,.314,.242,.209,.013,.062)
 part(base,glass,.133,.322,.242,.055,.006,.038,.002)
 for(let i=0;i<3;i++)part(base,bright,.127,.325,.235+i*.007,.025-.003*i,.001,.002)
 put(base,cyl(.022,.01,brass),.223,.32,.24)
 put(base,cyl(.015,.014,control),.223,.329,.24)
 for(const i of [0,1,2])bolt(base,.078,.321,.23+.012*i,.004,i===1?bright:alloy)
 const mast=put(body,group('Vertical column'),0,.308,-.102)
 part(mast,bright,0,.012,0,.265,.022,.275)
 for(const s of [-1,1]){
  part(mast,alloy,s*.094,.137,.007,.013,.248,.023)
  part(mast,bright,s*.094,.136,.066,.015,.263,.018).rotation.x=-.448
  part(mast,alloy,s*.094,.061,.043,.013,.014,.089)
  part(mast,alloy,s*.094,.147,.025,.013,.013,.057)
  for(const d of [-1,1])bolt(mast,s*.116,.023,d*.114,.007)
 }
 part(mast,ivory,0,.683,0,.146,1.34,.128,.009)
 part(mast,alloy,0,.69,.064,.127,1.301,.012)
 part(mast,graphite,0,.692,.071,.052,1.3,.005)
 part(mast,core,0,.693,.075,.033,1.296,.003)
 for(const side of [-1,1]){
  part(mast,alloy,side*.073,.692,0,.012,1.299,.109)
  part(mast,graphite,side*.080,.69,.013,.002,1.283,.011)
  part(mast,bright,side*.045,.69,.075,.013,1.301,.013)
  for(let i=0;i<17;i++)bolt(mast,side*.045,.089+i*.075,.081,.0035,core,'z')
 }
 part(mast,alloy,0,1.339,0,.154,.036,.136)
 part(mast,ivory,0,1.402,0,.163,.109,.163,.014)
 part(mast,core,0,1.46,0,.088,.016,.094)
 part(mast,alloy,0,1.48,0,.075,.025,.078)
 put(mast,cyl(.047,.052,core,{axis:'x'}),-.124,1.401,0)
 put(mast,cyl(.036,.008,alloy,{axis:'x'}),-.132,1.401,0)
 for(const x of [-.065,.065])for(const y of [1.375,1.43])bolt(mast,x,y,.081,.004,core,'z')
 const bridge=put(body,group('Shoulder beam'),0,.892,.044)
 part(bridge,alloy,0,.03,-.036,.174,.189,.101,.01)
 part(bridge,ivory,0,.016,.006,.805,.109,.13,.014)
 part(bridge,alloy,0,.009,.069,.77,.08,.009)
 part(bridge,graphite,0,-.023,.076,.765,.007,.004)
 part(bridge,ivory,0,.019,.076,.155,.053,.008)
 emblem(bridge,'I2RT',0,.022,.081,.027)
 for(const x of [-.373,-.116,.116,.373])for(const y of [-.009,.032])bolt(bridge,x,y,.074,.004,core,'z')
 const skins=rail.children.filter(x=>x.name==='YAM carriage').map(x=>x.getObjectByName('I2RT YAM'))
 if(skins.length!==2||skins.some(x=>!x))throw Error('Two YAM visual shells required')
 for(const [idx,dir] of [-1,1].entries()){
   const shoulder=put(bridge,group('YAM '+(idx+1)),dir*.344,.061,.018,0,dir*2.09)
   part(shoulder,alloy,0,.013,0,.129,.028,.132)
   put(shoulder,cyl(.053,.01,graphite),0,.026,0)
   const ring=put(shoulder,cyl(.049,.009,light),0,.035,0)
   halos.push(ring)
   put(shoulder,cyl(.05,.006,alloy),0,.044,0)
   for(const k of [-1,1])for(const l of [-1,1])bolt(shoulder,k*.052,.028,l*.05,.004)
   const skin=skins[idx].clone(true)
   skin.position.y=.049;shoulder.add(skin)
 }
 body.userData.ref='rail'
 body.visible=false
 return body
}
