// Visual plate variants in the recording's local coordinates. The plate's
// bottom centre, outer silhouette, pose and material stay the same.
const rows=16, columns=24, pitch=4.5, segments=5

// Clockwise perimeter viewed from above, with normals for the vertical walls.
function outline(w,d,r,notch=false) {
  const points=[]
  for(let corner=0;corner<4;corner++) for(let j=0;j<segments;j++) {
    const a=(corner+j/(segments-1))*Math.PI/2
    const nx=Math.cos(a),nz=Math.sin(a)
    const sx=corner===1 || corner===2?-1:1, sz=corner<2?1:-1
    if(notch && sx<0) {
      const u=j/(segments-1), f=sz>0?u:1-u
      points.push([-w+4*(1-f),sz*(d-4*f),-Math.SQRT1_2,sz*Math.SQRT1_2])
    } else points.push([sx*(w-r)+r*nx,sz*(d-r)+r*nz,nx,nz])
  }
  return points
}

// Project the well perimeter onto the surrounding square. Adjacent cells
// share a boundary and every opening has its own bevel, walls and floor.
function rectangle(w,d) {
  return outline(1,1,.4).map(([x,z])=>{
    const s=Math.max(Math.abs(x),Math.abs(z))
    return [w*x/s,d*z/s,0,0]
  })
}

function model(liquid) {
  const vertices=[], indices=[]
  const w=liquid?1.63:63.88, d=liquid?1.63:42.74, h=liquid?1:14.35
  // Match Hall.attribs: unsigned position, material, octahedral normal, AO.
  function vertex(x,y,z,nx,ny,nz,ao) {
    const id=vertices.length/14
    const sum=Math.abs(nx)+Math.abs(ny)+Math.abs(nz)
    const a=nx/sum, b=ny/sum
    const oct=(u,v)=>Math.round(32736*(nz<0?(1-Math.abs(v))*(u<0?-1:1):u))
    vertices.push(Math.round((x/w+1)*32767.5),Math.round(y/h*65535),Math.round((z/d+1)*32767.5),
      0,oct(a,b),oct(b,a),Math.round(ao*255)<<8,0,0,0,0,0,0,0)
    return id
  }
  function ring(points,y,side,up,ao=1,x=0,z=0) {
    return points.map(([dx,dz,nx,nz])=>vertex(x+dx,y,z+dz,side*nx,up,side*nz,ao))
  }
  function join(a,b) {
    for(let i=0;i<a.length;i++) {
      const j=(i+1)%a.length
      indices.push(a[i],b[i],a[j],a[j],b[i],b[j])
    }
  }
  function cap(loop,down=false) {
    for(let i=1;i<loop.length-1;i++) {
      if(down) indices.push(loop[0],loop[i],loop[i+1])
      else indices.push(loop[0],loop[i+1],loop[i])
    }
  }
  if(liquid) {
    const edge=outline(w,d,.5)
    const lip=ring(edge,1,1,1)
    join(ring(edge,0,1,0),lip)
    const face=ring(outline(w-.15,d-.15,.4),.98,0,1)
    join(lip,face)
    cap(face)
  } else {
    const skirt=outline(w,d,3.2,true), side=outline(w-1.6,d-1.6,3,true)
    cap(ring(skirt,0,0,-1),true)
    join(ring(skirt,0,1,0),ring(skirt,2.35,1,0))
    const foot=ring(outline(w-.25,d-.25,3,true),2.6,0,1)
    join(ring(skirt,2.35,1,0),foot)
    join(foot,ring(side,2.6,0,1,.83))
    join(ring(side,2.6,1,0,.86),ring(side,h-.22,1,0))
    const rim=ring(outline(w-1.82,d-1.82,2.78,true),h,0,1)
    join(ring(side,h-.22,1,0),rim)
    join(rim,ring(rectangle(columns*pitch/2,rows*pitch/2),h,0,1))
    const tile=rectangle(pitch/2,pitch/2)
    const lip=outline(1.88,1.88,.7), bore=outline(1.68,1.68,.5)
    for(let i=0;i<rows*columns;i++) {
      const [x,z]=center(i)
      const top=ring(lip,h,0,1,1,x,z)
      const bevel=ring(bore,h-.2,-1,.35,.76,x,z)
      const base=ring(bore,3.05,-1,0,.19,x,z)
      join(ring(tile,h,0,1,1,x,z),top)
      join(top,bevel)
      join(bevel,base)
      cap(ring(bore,3.05,0,1,.27,x,z))
    }
  }
  const data=new Uint16Array(vertices)
  const elements=new Uint16Array(indices)
  return (hall,material)=>{
    const gl=hall.gl
    for(let i=3;i<data.length;i+=14) data[i]=material
    const m={lo:[-w/1000,0,-d/1000], sc:[2*w/1000,liquid?1:h/1000,2*d/1000].map(x=>x/65535),
      vb:gl.createBuffer(),ib:gl.createBuffer(),vao:gl.createVertexArray(),
      n:elements.length,nL:liquid?0:1,type:gl.UNSIGNED_SHORT,small:true,sz:2}
    gl.bindVertexArray(m.vao)
    gl.bindBuffer(gl.ARRAY_BUFFER,m.vb)
    gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW)
    hall.attribs(m)
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.ib)
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,elements,gl.STATIC_DRAW)
    gl.bindVertexArray(null)
    return m
  }
}

function center(i) {
  return [(i%columns-(columns-1)/2)*pitch,(Math.floor(i/columns)-(rows-1)/2)*pitch]
}

export function plateGeometry(hall) {
  // The deck plates share prop IDs with the moving plates. Keep the packed
  // metadata intact and redirect only the two traveling nodes in this view.
  const propNodes=hall.H.propNodes.map(q=>({...q}))
  hall.H={...hall.H,propNodes}
  const slots=[107,110].map(node=>{
    const link=propNodes.find(q=>q.node===node)
    const index=hall.lives.findIndex(l=>l.node===node)
    const source=hall.lives[index]
    return {link,index,source,original:link.prop,variants:{}}
  })
  const material=r=>hall.P.planes(r.m,1,2)[0]
  let geo384, active, lastLayout
  function build384() {
    const body=model(false)
    for(const slot of slots) {
      const solid=body(hall,material(hall.H.props[slot.original].solid))
      slot.dense=hall.props.push({solid})-1
    }
    const surface=model(true)(hall,material(hall.H.live[slots[0].source.geo]))
    geo384=hall.geo.push(surface)-1
  }
  function variant(slot,size) {
    if(size===384 && geo384===undefined) build384()
    const geo=size===96?slot.source.geo:geo384
    const live={node:slot.link.node,geo,buf:hall.gl.createBuffer(),data:new Float32Array(size*7),n:0}
    live.vao=hall.liveVao(hall.geo[geo],live)
    return {slot,live,prop:size===96?slot.original:slot.dense}
  }
  // Called after Protocol.fill. The original animation supplies reference
  // colours and heights only. The selected plate layout controls occupancy.
  return (format,plasma,layout)=>{
    const size=format==='96'?96:384
    const slot=slots[plasma?1:0]
    const {link,index,source}=slot
    const next=slot.variants[size]??=variant(slot,size)
    if(next!==active) {
      if(active) {
        const old=active.slot
        old.link.prop=old.original
        hall.lives[old.index]=old.source
      }
      link.prop=next.prop
      hall.lives[index]=next.live
      active=next
      hall.lastVP=null
    } else if(!source.dirty && layout===lastLayout) return
    if(layout!==lastLayout) hall.lastVP=null
    lastLayout=layout
    const {live}=next
    live.n=0
    for(const {index:i,point} of layout?.wells||[]) {
      if(point==null || i<0 || i>=size) continue
      // Each 2x2 group samples the corresponding recorded 96-well animation.
      const reference=size===96?i:Math.floor(i/(2*columns))*12+Math.floor(i%columns/2)
      const src=reference*7, height=source.data[src+3]
      if(!(height>0)) continue
      const dest=live.n++*7
      if(size===96) live.data.set(source.data.subarray(src,src+7),dest)
      else {
        const [x,z]=center(i)
        live.data[dest]=x/1000
        live.data[dest+1]=.00315
        live.data[dest+2]=z/1000
        // Preserve the animated fraction of the available visual depth.
        live.data[dest+3]=height/source.local[reference][3]*.011
        live.data.set(source.data.subarray(src+4,src+7),dest+4)
      }
    }
    live.dirty=true
    source.dirty=false
  }
}
