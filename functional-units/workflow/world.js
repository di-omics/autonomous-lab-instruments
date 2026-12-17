// Reuse the public hall mesh, recorded kinematics and lighting. The schedule
// supplies the frame, so pausing, seeking or changing plates stays deterministic.
const views = {
  seed:[-1.02,1.42,-0.12,-1.66,0.92,-1.25,37],
  stx220:[-2.52,1.92,0.45,-2.4,1.03,-1.22,48],
  hotel:[0.55,1.58,0.06,1.1,1.1,-1.28,39],
  lcms:[1.47,1.87,-.72,1.95,1.18,-1.23,41],
  pherastar:[0.4,1.55,0.14,1.44,1.01,-1.38,40],
  series:[-0.9,1.5,-0.95,-0.49,0.93,-1.46,41],
  star:[0.06,1.39,-0.885,-0.31,0.93,-1.37,54],
  detect:[0.05,1.41,-0.875,-0.45,0.91,-1.38,54],
  bench:[-0.7,3.5,3.7,-0.22,0.95,-1.35,34]
}

export function world(canvas,toggle,note) {
  let hall,protocol,poses,current,wide=false,pending=0,stills=0
  function draw() {
    pending=0
    if (!hall || !current) return
    const {event:e,frame} = current
    const w=canvas.clientWidth,h=canvas.clientHeight
    const scale=Math.min(devicePixelRatio,1.7,Math.sqrt(1700000/(w*h)))
    const width=Math.round(w*scale), height=Math.round(h*scale)
    if (canvas.width!==width || canvas.height!==height) {
      canvas.width=width
      canvas.height=height
    }
    protocol.pose(frame,poses)
    protocol.fill(frame)
    writeNodes(hall,poses)
    let view = views[e.key] || views[e.station] || views[e.camera] || views.pherastar
    if (e.from) {
      const {pick,set}=sceneData.see[e.job]
      const job=sceneData.jobs[e.job]
      const u=ease(clamp((frame-job.pick)/(job.set-job.pick)))
      const at=protocol.plates[job.plate].node*8
      const target=Array.from(poses.subarray(at,at+3))
      let delta=V3.mix(V3.sub(pick.slice(0,3),pick.slice(3)),V3.sub(set.slice(0,3),set.slice(3)),u)
      // Rise over the carriage when changing sides between the hotel and reader.
      if (e.job===5) delta=V3.mix(delta,[-0.12,0.76,0.16],Math.sin(Math.PI*u))
      const weight=clamp(Math.min(frame-job.pick+0.6,job.set-frame+0.6)*2)
      const focus=V3.mix(V3.mix(pick.slice(3),set.slice(3),u),target,weight)
      view=[...V3.add(focus,V3.mul(delta,1+0.25*weight)),...focus,39]
    }
    if (wide) view=views.bench
    const target=view.slice(3,6)
    const fov=2*Math.atan(Math.tan(view[6]*Math.PI/360)*Math.max(1,(wide?1.8:1.18)*h/w))*180/Math.PI
    const cam=camera(view.slice(0,3),target,fov,w,h)
    const N=hall.nodes
    const nearest=Object.keys(sceneData.boxes).map(Number).filter(i=>N[(i+1)*16]||N[(i+1)*16+1]||N[(i+1)*16+2])
      .map(i=>{
        const k=(i+1)*16
        return [i,Math.hypot(N[k+3]-target[0],N[k+7]-target[1],N[k+11]-target[2])-sceneData.boxes[i][5]]
      }).filter(x=>x[1]<1.1).sort((a,b)=>a[1]-b[1]).map(x=>x[0])
    hall.accent(e.from?{rail:1,[e.from]:1.3,[e.to]:1.3}:{[e.station]:1.35})
    hall.shadows(nearest,!wide)
    hall.draw(cam,protocol,{quiet:stills>0})
    canvas.style.opacity=1
    if (++stills<8) pending=requestAnimationFrame(draw)
  }
  function refresh() {
    stills=0
    if (!pending && hall) pending=requestAnimationFrame(draw)
  }
  toggle.onclick=()=>{
    wide=!wide
    toggle.textContent=wide?'Follow plate':'Whole bench'
    toggle.setAttribute('aria-pressed',wide)
    refresh()
  }
  function fallback() {
    hall=null
    toggle.hidden=true
    canvas.style.opacity=0
    note.hidden=false
    note.textContent='3D unavailable. The schedule, plate map and results still work.'
  }
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback()})
  canvas.addEventListener('webglcontextrestored',()=>load().catch(fallback))
  async function load() {
    if (!canvas.getContext('webgl2',{antialias:false,alpha:false,depth:false})) return fallback()
    const res=await fetch('../hall.bin?v='+sceneData.version)
    if (!res.ok) throw Error('Scene unavailable')
    const data=await new Response(res.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()
    const h=new Hall(canvas,new Pack(data))
    await h.ready
    protocol=new Protocol(h,'cell')
    poses=new Float32Array(h.nN*8)
    h.setLight([[0,1]],0.76)
    hall=h
    note.hidden=true
    toggle.hidden=false
    refresh()
  }
  load().catch(err=>{console.warn(err);fallback()})
  new ResizeObserver(refresh).observe(canvas)
  return s=>{
    if (current?.frame===s.frame && current.event===s.event) return
    current=s
    refresh()
  }
}
