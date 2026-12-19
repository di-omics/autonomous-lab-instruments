// Only the instruments on the physical bench. Transport and review are separate.
export const stations=workflow=>workflow==='plasma'
  ? ['star','lcms']
  : ['el406','stx220','star','hotel','pherastar']
export const labels={
  el406:'EL406',stx220:'LiCONiC STX220',star:'Hamilton STAR',
  hotel:'Dark hotel',pherastar:'PHERAstar FSX',lcms:'LC-MS · Agilent 6470B'
}
