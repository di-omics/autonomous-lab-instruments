// node tools/workcells/check-geometry.mjs
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import { inflateSync } from 'node:zlib'
import { benchGeometry } from '../../functional-units/workflow/geometry.js'

const site=new URL('../../functional-units/',import.meta.url)
const renderer=readFileSync(new URL('gl.js',site),'utf8')
const {Pack,Hall,Protocol,writeNodes}=runInNewContext(
  renderer+'\n({Pack,Hall,Protocol,writeNodes})',{TextDecoder})
const raw=inflateSync(readFileSync(new URL('hall.bin',site)))
const P=new Pack(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength))
const H=P.H
const passes=['solid','tex','glass','maps']
const packed=createHash('sha256')
for (const pass of passes) packed.update(P.raw(H.hall[pass].i))
assert.equal(packed.digest('hex'),'8b4850bb82d5ec25967b0d06a7bb9266ff82126886450beba37e08bca11970c1',
  'The packed index buffers changed. Recheck the source station boundaries before using the masks.')

// Simulate the VAO's element buffer, including its original capacity and type.
const mesh={}
for (const pass of passes) {
  const r=H.hall[pass], Index=r.nv<65536?Uint16Array:Uint32Array
  mesh[pass]={vao:pass,n:r.nt*3,chunks:r.chunks,ix:new Index(P.index(r.i,r.nt*3))}
}
let bound=null, uploads=0
const gl={
  ELEMENT_ARRAY_BUFFER:34963,
  bindVertexArray(vao) { bound=vao },
  bufferSubData(target,offset,indices) {
    assert.equal(target,this.ELEMENT_ARRAY_BUFFER)
    assert.equal(offset,0)
    assert.notEqual(bound,'solid')
    assert.equal(indices.constructor,mesh[bound].ix.constructor)
    mesh[bound].ix.set(indices)
    uploads++
  }
}
const hall=Object.assign(Object.create(Hall.prototype),{
  P,H,mesh,gl,lives:[],envs:[],amb:new Map(),nG:H.groups.length,nN:H.names.length,
  W:new Float32Array(33),led:new Float32Array(129),rail:[0,0,H.leds.indexOf('a:rail')],
  nodes:new Float32Array(16*(H.names.length+1))
})
hall.setLight([[0,1]],0.76)
const frame=benchGeometry(hall)
const protocol=new Protocol(hall,'cell')
const poses=new Float32Array(hall.nN*8)

// Expected draws were computed independently by excluding whole source
// station groups before replaying the packer's stable grid sort. Hash the
// actual index streams so omitting a room surface or a label also fails.
function checkDraws(plasma) {
  const digest=createHash('sha256')
  let end=0, elements=0
  for (const [start,count,...bounds] of mesh.solid.chunks) {
    assert.ok(start>=end && count>0 && start%3===0 && count%3===0)
    end=start+count
    const parent=H.hall.solid.chunks.find(([a,n])=>a<=start && end<=a+n)
    assert.ok(parent,'A draw span crossed a culling boundary')
    assert.deepEqual(bounds,Array.from(parent.slice(2)))
    digest.update(mesh.solid.ix.subarray(start,end))
    elements+=count
  }
  const counts=[elements/3]
  for (const pass of passes.slice(1)) {
    const {n,ix}=mesh[pass]
    counts.push(n/3)
    digest.update(ix.subarray(0,n))
  }
  assert.deepEqual(counts,plasma?[989015,715,4115,22232]:[1031044,835,547,24657])
  assert.equal(digest.digest('hex'),plasma
    ? '801a587495fe77e11c2eda675af42e849d8db39d41a696159cafe83ef658f9c6'
    : '8e772a3b8b53ff74d6e1f83b605c3d9a25fc9c26ac64c8066a2b8818719abb02')
}

for (const plasma of [false,true,false]) {
  const lamps=new Set(plasma?['room','star','rail','lcms']:
    ['room','star','rail','el406','stx220','hotel','pherastar'])
  const before=uploads
  for (const t of [0,protocol.len/2,protocol.len,0]) {
    protocol.pose(t,poses)
    const original=poses.slice()
    hall.accent({rail:1,star:1.35,lcms:1.3,pherastar:1.2})
    const lights=hall.led.slice()
    frame(plasma,poses)
    assert.equal(bound,null)
    assert.equal(uploads,before+3,'Only upload on a bench switch')
    assert.equal(hall.rail[0],poses[8*91])
    writeNodes(hall,poses)
    for (let i=0;i<hall.nN;i++) {
      const shared=(i>=6 && i<=70) || (i>=91 && i<=97) || [108,109,111,112,113,114,115,116].includes(i)
      const keep=shared || (plasma ? i===79 || i===110 : i<6 || (i>=74 && i<=78) || i===107)
      const shown=keep && original[i*8+7]>0.5
      const start=(i+1)*16
      assert.equal(hall.nodes.subarray(start,start+12).some(Boolean),shown,'Node '+i)
    }
    H.leds.forEach((name,i)=>{
      const on=lamps.has(name.split(':').at(-1))
      for (let j=3*i;j<3*i+3;j++) assert.equal(hall.led[j],on?lights[j]:0,name)
    })
  }
  checkDraws(plasma)
}
console.log('Verified both benches, all four mesh passes, moving nodes, lights and switching.')
