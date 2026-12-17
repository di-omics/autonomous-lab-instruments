// Half-open triangle ranges in hall.bin. Static equipment shares node zero
// with the room. These runs follow the source station groups through the
// packer's stable solid sort by grid square. See tools/workcells/check-geometry.mjs.
const stations = {
  stx220: {
    solid:[[115754,120839],[126199,127537],[137551,150919],[155964,165357]],
    maps:[[5157,7903]], tex:[[0,18]], nodes:[[0,4]]
  },
  el406: {
    solid:[[212569,263562]], maps:[[7903,8415]], tex:[[18,24],[430,522]],
    glass:[[0,33]], nodes:[[4,6]]
  },
  hotel: {
    solid:[[672072,691440]], maps:[[17584,18196]], nodes:[[74,78]]
  },
  pherastar: {
    solid:[[691440,697530],[772388,772452],[778082,784573]],
    maps:[[18196,19303]], tex:[[544,550]], nodes:[[78,79]]
  },
  lcms: {
    solid:[[772452,774899],[784573,845584],[882007,883059],[885796,891447]],
    maps:[[19303,21855]], tex:[[550,552]], glass:[[130,3731]], nodes:[[79,80]]
  },
  vspin: {
    solid:[[581220,593192],[605839,606503],[661510,672072],[713497,713961]],
    maps:[[17072,17584]], tex:[[542,544]], nodes:[[71,74]]
  },
  wings: {
    solid:[[13313,16379],[24780,36031],[45865,52004],[58189,78971],[85906,103734],
      [918074,921757],[925728,950130],[957609,968897],[975688,975728],[982970,987057],
      [997140,1008792],[1013252,1041846],[1045059,1045965],[1057653,1058855]],
    maps:[[21855,26656]], tex:[[24,400],[552,1361]], glass:[[3731,7859]], nodes:[[80,91]]
  },
  exchange: {
    solid:[[728847,747548],[747556,748320]], maps:[[27432,27674]], nodes:[[98,107]]
  }
}

// Keep each solid chunk's existing culling sphere. Only its draw spans change,
// so the 32-bit solid index buffer stays on the GPU across bench switches.
function visibleSpans(chunks, hidden) {
  return chunks.flatMap(([start,count,...bounds])=>{
    const end=start+count, spans=[]
    let cursor=start
    for (const [a,b] of hidden) {
      if (3*a>=end) break
      if (3*b<=cursor) continue
      if (3*a>cursor) spans.push([cursor,3*a-cursor,...bounds])
      cursor=3*b
    }
    if (cursor<end) spans.push([cursor,end-cursor,...bounds])
    return spans
  })
}

function selection(hall, plasma) {
  const visible=new Set(['room','rail','star',...(plasma?['lcms']:['stx220','el406','hotel','pherastar'])])
  const hidden=Object.keys(stations).filter(id=>!visible.has(id))
  const ranges=pass=>hidden.flatMap(id=>stations[id][pass]||[]).sort(([a],[b])=>a-b)
  const chunks=visibleSpans(hall.H.hall.solid.chunks,ranges('solid'))
  const indices={}
  for (const pass of ['maps','tex','glass']) {
    const r=hall.H.hall[pass]
    const source=hall.P.index(r.i,r.nt*3)
    // These three passes draw one contiguous 16-bit buffer each.
    let offset=0
    for (const [start,n] of visibleSpans([[0,source.length]],ranges(pass))) {
      source.copyWithin(offset,start,start+n)
      offset+=n
    }
    indices[pass]=new Uint16Array(source.subarray(0,offset))
  }
  const lights=[]
  hall.H.leds.forEach((name,i)=>{
    if (!visible.has(name.replace(/^[akw]:/,''))) lights.push(3*i)
  })
  // Retain the STAR deck, the rail and one traveling plate. Omit the two
  // storage spares and props from other recordings.
  const nodes=[...ranges('nodes'),plasma?[107,108]:[110,111],[117,hall.nN]]
  return {chunks,indices,lights,nodes}
}

export function benchGeometry(hall) {
  const {gl,mesh}=hall
  const optical=selection(hall,false), stability=selection(hall,true)
  // The floor shader paints a mobile robot shadow even with its mesh hidden.
  hall.bot=[100,100,1,0]
  hall.botC=[0,0,0]
  let active
  return (plasma,poses)=>{
    const next=plasma?stability:optical
    if (active!==next) {
      mesh.solid.chunks=next.chunks
      for (const [pass,indices] of Object.entries(next.indices)) {
        const m=mesh[pass]
        gl.bindVertexArray(m.vao)
        gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER,0,indices)
        m.n=indices.length
      }
      gl.bindVertexArray(null)
      hall.lastVP=null
      active=next
    }
    for (const [a,b] of active.nodes) {
      for (let i=a;i<b;i++) poses[i*8+7]=0
    }
    for (const k of active.lights) hall.led.fill(0,k,k+3)
    // accent() still sees the previous frame until writeNodes runs.
    hall.rail[0]=poses[91*8]
  }
}
