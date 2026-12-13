/* Original illustrative rotary evaporator for the hall. Display geometry only. */
window.rotavapModel = function (key, K) {
  const g=K.group(null), b=K.box, c=K.cyl;
  const white='#edf3f6', steel='#b1c2ce', pearl='#d7e3eb', dark='#344459', slate='#526779',
        band='#218968', green='#56a385', ink='#83bbc6', crystal='#88c8dc', bright='#f7ffff';
  function mesh(p,geometry,color,alpha=1) {
    const m=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({
      color,roughness:alpha<1?.14:.47,metalness:alpha<1?.07:.15,
      transparent:alpha<1,opacity:alpha,depthWrite:alpha>=1,side:THREE.DoubleSide}));
    p.add(m);return m;
  }
  function spin(p,x,y,z,profile,color,alpha=1,n=30){
    const f=mesh(p,new THREE.LatheGeometry(profile.map(([r,h])=>new THREE.Vector2(r,h)),n),color,alpha);
    f.position.set(x,y,z);return f;
  }
  function tube(p,r,pts,color,n=20,s=8,opacity=1){
    const curve=new THREE.CatmullRomCurve3(pts.map(a=>new THREE.Vector3(...a)));
    return mesh(p,new THREE.TubeGeometry(curve,n,r,s,false),color,opacity);
  }
  function rim(p,x,y,z,r,color,t=2){
    const f=mesh(p,new THREE.TorusGeometry(r,t,6,32),color);
    f.rotation.x=-Math.PI/2;f.position.set(x,y,z);return f;
  }
  function dial(p,x,y,z,r) {
    const h=K.group(p,x,y,z);h.rotation.x=Math.PI/2;
    c(h,0,0,0,r,r,8,dark);c(h,0,6,0,r*.83,r*.85,8,steel);
    c(h,0,11,0,r*.73,r*.73,3,slate);
    b(h,0,13,r*.42,2,1,r*.32,white,false);
  }
  // Rounded base, lift column and trim
  [-150,12,340].forEach(x=>[-136,137].forEach(z=>c(g,x,8,z,15,14,16,dark,12)));
  b(g,94,23,0,551,19,330,slate);
  b(g,92,41,0,555,26,336,white);
  b(g,92,52,0,555,4,336,pearl);
  b(g,-97,96,-44,153,92,211,white);
  b(g,-94,266,-70,113,359,106,pearl);
  b(g,-94,293,-17,84,303,7,steel);
  [-126,-61].forEach(x=>b(g,x,279,-13,5,323,5,slate,false));
  b(g,-93,370,-47,151,208,153,white);
  b(g,-93,270,-47,153,9,154,slate);
  b(g,-95,290,30,99,10,4,band);
  b(g,-81,85,95,103,50,55,white);
  b(g,-81,94,124,90,19,4,dark);
  for(let i=0;i<4;i++)b(g,-111+i*15,94,127,8,6,1,i===0?green:steel,false);
  K.label(g,'BUCHI',-90,39,169.5,72,15,band);
  // Bath with brushed metal lip, inset shell and paired handles
  const bath=K.group(g,202,0,23);
  b(bath,0,75,0,326,42,314,pearl);
  b(bath,0,100,0,328,17,316,white);
  c(bath,0,111,0,149,145,12,slate,40);
  spin(bath,0,0,0,[[143,115],[149,124],[155,207],[155,220],[150,223],[143,223],[137,214],[131,131],[0,131]],white,1,44);
  rim(bath,0,222,0,151,steel,4);
  spin(bath,0,0,0,[[128,132],[139,219],[142,222]],steel,1,42);
  c(bath,0,185,0,134,126,2,crystal,40,.6);
  [-1,1].forEach(a=>{
    b(bath,a*154,189,0,20,34,105,pearl);
    b(bath,a*169,179,0,18,43,99,slate);
    b(bath,a*169,179,0,20,27,70,dark,false);
  });
  b(bath,0,83,160,323,57,17,white);
  b(bath,-22,85,170,180,37,6,dark);
  b(bath,-60,85,174,68,26,3,'#405e71');
  for(let i=0;i<3;i++)b(bath,-82+i*17,85,176,9,11,1,'#a6d9e8',false);
  for(let i=0;i<4;i++)b(bath,-12+i*19,85,174,12,14,3,i===0?green:steel,false);
  dial(bath,104,84,171,20);
  K.label(bath,'B-305',-136,84,169,35,9,slate);
  // Glass flasks in local coordinates, neck along +Y
  function flask(p,r,len,angle){
    const shape=[[0,-1],[.38,-.924],[.71,-.707],[.9,-.436],[.99,-.14],[1,0],[.97,.24],[.84,.54],[.64,.77],[.41,.93],[.27,1.03],[.225,1.16]].map(([a,y])=>[a*r,y*r]);
    shape.push([r*.225,len],[r*.26,len+4]);
    spin(p,0,0,0,shape,crystal,.28);
    rim(p,0,len+4,0,.26*r,ink,2.6);
    for (const a of [-1.13,2.08]){
      tube(p,1.6,shape.map(([rr,y])=>[rr*Math.sin(a),y,rr*Math.cos(a)]),ink,24,5,.86);
    }
    tube(p,3.1,shape.slice(4,10).map(([rr,y])=>[-.5*rr,y,.875*rr]),bright,12,6,.94);
    const low=K.group(p,0,0,0);low.rotation.z=-angle;
    spin(low,0,0,0,[[0,-r*.97],[.37*r,-.9*r],[.69*r,-.68*r],[.88*r,-.4*r],[.956*r,-.2*r],[0,-.2*r]],'#8cc4d8',.51);
    rim(low,0,-.2*r,0,.953*r,'#74b0c0',1.25);
  }
  // Tall condenser. Two slender helical sketches remain visible through glass.
  const tower=K.group(g,-260,0,28);
  flask(K.group(tower,0,254,0),92,134,0);
  c(tower,0,405,0,22,21,35,ink,24,.46);
  c(tower,0,392,0,30,28,12,band);
  b(tower,-26,392,2,24,12,15,green,false);
  spin(tower,0,0,0,[[19,412],[23,433],[43,464],[48,477],[54,510],[54,832],[47,847],[23,859],[16,870],[16,887]],crystal,.24);
  [510,518,830,838,886].forEach((y,i)=>rim(tower,0,y,0,i===4?17:54,ink,2.2));
  for (const a of [-1.15,2]){
    K.line(tower,[[46*Math.sin(a),465,46*Math.cos(a)],[54*Math.sin(a),509,54*Math.cos(a)],[54*Math.sin(a),831,54*Math.cos(a)],[23*Math.sin(a),858,23*Math.cos(a)]],ink);
  }
  c(tower,0,677,0,12,12,315,ink,18,.48);
  [0,Math.PI].forEach((a,i)=>{
    const path=Array.from({length:241},(_,j)=>{
      const t=j/240*2*Math.PI*10+a;
      return [34*Math.cos(t),532+j*1.21,34*Math.sin(t)];
    });
    tube(tower,5,path,i?'#9cced2':'#63a0ae',220,6,.88);
  });
  tube(tower,2,[[-20,540,51],[-20,650,51],[-20,817,51]],bright,4,6,.72);
  c(tower,0,896,0,19,18,18,band,20);
  for(const h of [530,814]){
    tube(tower,7,[[-42,h,0],[-70,h+5,0],[-84,h+23,0]],ink,9);
    c(tower,-84,h+27,0,11,11,16,band,14);
  }
  tube(tower,3.6,[[-84,841,0],[-117,827,-17],[-133,510,-43],[-122,246,-84],[-39,86,-102],[118,97,-137]],slate,45);
  tube(tower,3.5,[[-84,557,0],[-103,544,-17],[-111,492,-50],[-103,190,-73],[-39,70,-83],[142,93,-121]],'#7997a8',38);
  // Motor and diagonal flask axis
  const a=Math.PI/3, bulb=K.group(g,182,259,28);bulb.rotation.z=a;
  flask(bulb,98,155,a);
  c(bulb,0,192,0,18,20,64,crystal,20,.59);
  c(bulb,0,167,0,31,30,14,band);
  c(bulb,0,182,0,33,31,14,steel);
  c(bulb,0,204,0,47,42,28,slate);
  c(bulb,0,232,0,73,52,37,white);
  c(bulb,0,277,0,73,73,78,pearl,36);
  c(bulb,0,307,0,76,76,9,band);
  c(bulb,0,351,0,78,76,78,white,36);
  c(bulb,0,396,0,67,78,17,steel);
  c(bulb,0,411,0,53,61,18,slate);
  c(bulb,0,443,0,23,24,54,crystal,24,.57);
  c(bulb,0,445,0,36,36,22,band);
  c(bulb,0,468,0,26,25,27,ink,24,.6);
  b(bulb,0,341,72,77,79,19,white);
  dial(bulb,0,346,84,24);
  // Display and vertical support
  b(g,66,384,-106,36,646,42,steel);
  b(g,66,426,-82,20,546,5,slate);
  const display=K.group(g,85,645,-75);display.rotation.x=-.15;
  b(display,0,0,0,214,156,43,white);
  b(display,0,0,23,203,147,9,dark);
  b(display,0,10,28,179,108,5,'#e3f2f6');
  b(display,0,56,31,179,14,2,band,false);
  for(let j=0;j<3;j++){
    b(display,-57+j*57,30,31,49,18,2,'#a9c4d3',false);
    b(display,-57+j*57,30,33,26,6,1,slate,false);
  }
  for(let j=0;j<4;j++)b(display,0,6-j*12,32,162,1.4,1,steel,false);
  K.line(display,[[-77,-30,34],[-48,-23,34],[-28,-28,34],[10,-5,34],[35,-8,34],[74,9,34]],band);
  dial(display,69,-55,29,13);
  K.label(display,'BUCHI',-54,-56,29,57,13,white);
  return g;
};
