// node tools/workcells/check-plates.mjs
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import { inflateSync } from 'node:zlib'
import { plateGeometry } from '../../functional-units/workflow/plate-geometry.js'
import { plateLayouts } from '../../functional-units/workflow/layouts.js'

const site=new URL('../../functional-units/',import.meta.url)
const renderer=readFileSync(new URL('gl.js',site),'utf8')
const {Pack,Hall,Protocol}=runInNewContext(renderer+'\n({Pack,Hall,Protocol})',{TextDecoder})
const raw=inflateSync(readFileSync(new URL('hall.bin',site)))
const P=new Pack(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength))
const H=P.H

// Record the vertex and element buffers supplied to WebGL by the actual
// renderer. The test reads those buffers without needing a GPU.
const bound={}
let buffers=0
const gl={
  ARRAY_BUFFER:1,ELEMENT_ARRAY_BUFFER:2,
  createBuffer(){ buffers++; return {} },
  createVertexArray(){ return {} },
  enableVertexAttribArray(){},vertexAttribPointer(){},vertexAttribIPointer(){},
  vertexAttribDivisor(){},bindVertexArray(){},
  bindBuffer(target,b){ bound[target]=b },
  bufferData(target,data){ bound[target].bytes=new Uint8Array(data.buffer||data).slice() }
}
const hall=Object.assign(Object.create(Hall.prototype),{gl,H,P})
hall.props=H.props.map(r=>({solid:hall.buffer(r.solid,1,null,'p')}))
hall.geo=H.live.map(r=>hall.buffer(r,0,null,'live'))
hall.lives=H.lives.map(s=>{
  const data=new Float32Array(s.n*7)
  s.local.forEach((v,i)=>data.set([v[0],v[1],v[2],0,1,1,1],i*7))
  return {...s,data,dirty:true}
})
const protocol=new Protocol(hall,'cell')
const select=plateGeometry(hall)
const originals=H.propNodes.map(q=>q.prop)

// Sample the topmost triangle over every well centre and every intervening
// rim. A flat plate with painted dots or a 96 mesh under 384 fills must fail.
function checkRecesses(m,cols,material) {
  const vertices=new Uint16Array(m.vb.bytes.buffer), ix=new Uint16Array(m.ib.bytes.buffer)
  const rows=cols*2/3, step=.108/(2*cols), stride=2*cols+1
  const top=new Float32Array(stride*(2*rows+1))
  assert.equal(ix.length,m.n)
  const points=Array.from({length:vertices.length/14},(_,i)=>{
    const at=k=>m.lo[k]+vertices[14*i+k]*m.sc[k]
    assert.equal(vertices[14*i+3],material)
    return [at(0)/step+cols,at(2)/step+rows,at(1)]
  })
  for(let i=0;i<ix.length;i+=3) {
    const [x,y,h]=points[ix[i]], [a,b,c]=points[ix[i+1]], [d,e,f]=points[ix[i+2]]
    const denom=(a-x)*(e-y)-(d-x)*(b-y)
    if(Math.abs(denom)<1e-9) continue
    const left=Math.max(0,Math.ceil(Math.min(x,a,d)))
    const back=Math.max(0,Math.ceil(Math.min(y,b,e)))
    for(let r=back;r<=Math.min(rows*2,Math.max(y,b,e));r++)
      for(let k=left;k<=Math.min(cols*2,Math.max(x,a,d));k++) {
        const u=((k-x)*(e-y)-(r-y)*(d-x))/denom
        const v=((r-y)*(a-x)-(k-x)*(b-y))/denom
        if(u>=-1e-6 && v>=-1e-6 && u+v<=1+1e-6) {
          const at=r*stride+k
          top[at]=Math.max(top[at],h+u*(c-h)+v*(f-h))
        }
      }
  }
  for(let r=0;r<=2*rows;r++) for(let c=0;c<=2*cols;c++) {
    const h=top[r*stride+c], recess=r%2 && c%2
    assert.ok(recess?h>.002 && h<.006:h>.0135,
      cols+' columns at '+r+','+c+' had unexpected surface height '+h)
  }
}

const verified=new Set()
for(let pass=0;pass<2;pass++) {
  const previous=buffers
  for(const plasma of [true,false]) for(const format of ['384','96','quad','384']) {
    const node=plasma?110:107, cols=format==='96'?12:24
    const plate={id:'example',data:Array.from({length:format==='384'?17:5},(_,lane)=>({lane}))}
    const layout=plateLayouts({format,plates:[plate]}).example
    protocol.fill(protocol.len)
    select(format,plasma,layout)
    const links=hall.H.propNodes
    links.forEach(({node:id,prop},i)=>{
      if(id!==node || cols===12) assert.equal(prop,originals[i])
    })
    const prop=links.find(q=>q.node===node).prop
    const m=hall.props[prop].solid
    if(!verified.has(m)) {
      const source=H.propNodes.find(q=>q.node===node).prop
      checkRecesses(m,cols,P.planes(H.props[source].solid.m,1,2)[0])
      verified.add(m)
    }
    const live=hall.lives.find(l=>l.node===node)
    const filled=layout.wells.filter(w=>w.point!==null)
    assert.equal(live.n,filled.length)
    const pitch=.108/cols
    filled.forEach(({index},i)=>{
      const x=(index%cols+.5-cols/2)*pitch, z=(Math.floor(index/cols)+.5-cols/3)*pitch
      const [a,b,c,h]=live.data.subarray(i*7,i*7+4)
      assert.ok(Math.hypot(x-a,z-c)<1e-6 && h>0 && h+b<.01435)
    })
    // Replacing a layout at a held pose must clear stale fills.
    select(format,plasma,{wells:[{point:null,index:0}]})
    assert.equal(live.n,0)
    select(format,plasma,layout)
    assert.equal(live.n,layout.occupied)
    protocol.fill(0)
    select(format,plasma,layout)
    if(!plasma) assert.equal(live.n,0)
  }
  if(pass) assert.equal(buffers,previous,'Switching rebuilt a cached mesh')
}
assert.deepEqual(H.propNodes.map(q=>q.prop),originals)
assert.equal(verified.size,4)
console.log('Verified 96 and 384 physical recesses, rim heights, both plate nodes, fills and switching.')
