import {mapping} from './curves.js'

// A uniform, fictional volume for testing totals and interleaved layouts.
// No reagent quantities or liquid handling commands are derived from it.
export function plateLayouts(run) {
  const copies=run.format==='quad'?4:1
  const volume_uL=10
  const plates={}
  for (const p of run.plates) {
    const wells=[]
    for (const c of p.data) for(let x=0;x<12;x++) for(let r=0;r<copies;r++) {
      const {well,index,source}=mapping(run.format,c.lane,x,r)
      wells.push({well,index,code:c.code,point:x===11?null:x+1,copy:r+1,
        source:run.workflow==='ipone'?source:null,volume_uL:x===11?0:volume_uL})
    }
    wells.sort((a,b)=>a.index-b.index)
    const occupied=wells.filter(w=>w.point!==null).length
    plates[p.id]={volume_uL,total_uL:occupied*volume_uL,occupied,reserved:wells.length-occupied,wells}
  }
  return plates
}
