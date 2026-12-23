// Drawing primitives only. Files in this folder have no control or scheduling interface.
import * as THREE from 'three'
import {M,paint,put,rbox,glow} from 'kit'
import {build as star} from 'star'
import {build as washer} from 'el406'
import {build as cabinet} from 'stx220'
import {build as profiler} from 'aviti'
import {build as cytometer} from 'sh800'

export const ink=M.charcoal, paper=M.white, metal=paint('#aaa',{r:.26,m:.65}), led=glow('#fff',1.5)
export function block(parent,material,x,y,z,width,height,depth,radius=.005,pitch=0) {
 const round=Math.min(width*.42,height*.42,depth*.42,radius)
 return put(parent,rbox(width,height,depth,round,material,radius>.02?6:2),x,y,z,pitch)
}

// A standard Three.js scene with just the equipment outlines, labels and arm shells.
// Some static hosts decompress .gz files automatically.
const response=await fetch('./shapes.json.gz',{credentials:'omit'})
if(!response.ok)throw new Error('Display geometry unavailable')
const raw=new Uint8Array(await response.arrayBuffer())
const bytes=raw[0]===31 && raw[1]===139
 ? await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).text()
 : new TextDecoder().decode(raw)
const fixture=await new THREE.ObjectLoader().parseAsync(JSON.parse(bytes))
const pieces=new Map(fixture.children.map(o=>[o.name,o]))
export function model(id) {
 const fromHall={star,el406:washer,liconic:cabinet,sh800:cytometer}
 if(fromHall[id])return fromHall[id]()
 if(id==='a24'){
  const frame=profiler()
  frame.traverse(node=>{
   const m=node.material
   if(node.isMesh&&m?.userData?.pt?.kind==='opaque'&&m.color?.r>.43&&!m.map)node.material=ink
  })
  return frame
 }
 if(!pieces.has(id))throw new Error('Unknown display')
 return pieces.get(id).clone(true)
}
export function illustratedRail(scene) {
 const base=pieces.get('fixed')
 scene.add(base)
 const slides=base.children.filter(o=>o.name==='YAM carriage')
 const original=slides.map(o=>o.position.x)
 // Offset the visual composition when changing camera presets.
 return {base,animate(offset=0){
  slides.forEach((o,i)=>{ o.position.x=original[i]+Math.min(.68,Math.max(-.68,offset)) })
 }}
}
