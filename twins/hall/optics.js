/* Original illustrated equipment for the automation hall. The dimensions,
   surfaces and control layouts are schematic, not product specifications. */
window.opticalModel = function opticalModel(key, K) {
  'use strict';
  const root = new THREE.Group();
  const {box, cyl, line, label, group} = K;
  const ice='#edf4fa', top='#f6faff', shell='#dfe8f1', edge='#a3b5c7', rim='#cbd9e6',
    steel='#8097ad', blue='#4479ab', deep='#385572', glass='#263f59', near='#1c2d41',
    silver='#bbcede', slit='#7188a0', glow='#7ed7db';
  const b=(...a)=>box(root,...a);
  const rail=(x,y,z,w,h,d,c)=>b(x,y,z,w,h,d,c,false);
  const disc=(x,y,z,r,d,c,side=false)=>{
    const g=group(root,x,y,z);
    if (side) g.rotation.z=Math.PI/2; else g.rotation.x=Math.PI/2;
    cyl(g,0,0,0,r,r,d,c,16);
  };
  function rounded(x,y,z,w,h,d,r,c) {
    // Round in plan, with fine seam lines where the panel meets the lid.
    rail(x,y,z,w-2*r,h,d,c);
    rail(x,y,z,w,h,d-2*r,c);
    for(const sx of [-1,1])for(const sz of [-1,1])
      cyl(root,x+sx*(w/2-r),y,z+sz*(d/2-r),r,r,h,c,24);
  }
  function base(w,d,c) {
    for(const x of [-w/2+30,w/2-30])for(const z of [-d/2+32,d/2-32]) {
      cyl(root,x,5,z,15,16,10,near,16);
      cyl(root,x,13,z,12,12,6,steel,16);
    }
    rounded(0,22,0,w-24,14,d-22,10,glass);
    rounded(0,34,0,w-8,13,d-8,10,c);
  }
  function vent(x,y,z,n,pitch,len,dir) {
    for(let i=0;i<n;i++){
      if(dir==='horizontal')rail(x,y+i*pitch,z,1.8,3,len,slit);
      else if(dir==='top')rail(x+i*pitch,y,z,3,1.3,len,slit);
      else rail(x,y,z+i*pitch,1.8,len,3,slit);
    }
  }
  function slot(x,y,z,w,h) {
    b(x,y,z,w+14,h+13,4,steel,false);
    b(x,y,z+2,w+8,h+8,4,glass,false);
    b(x,y,z+5,w,h,4,near,false);
    rail(x,y-h/2+4,z+7,w-8,3,1.5,slit);
  }
  if (key==='cytation') {
    // Two optical compartments and a stepped, offset face.
    base(632,520,steel);
    rounded(0,235,-7,632,391,506,19,shell);
    rounded(0,61,-3,639,42,518,18,rim);
    rounded(0,84,0,639,6,519,17,deep);
    rounded(0,164,-1,640,154,520,18,ice);
    rounded(0,245,-1,636,9,515,18,steel);
    rounded(0,338,-2,640,178,520,18,ice);
    rounded(0,430,-2,637,6,517,20,edge);
    rounded(0,447,-2,640,28,520,20,top);
    rounded(0,462,-2,634,3,514,18,ice);
    // Distinct blue brow over the front slot, with a strip of controls.
    b(-37,347,259,476,128,9,deep);
    b(-37,350,264,467,112,4,blue,false);
    rail(-37,384,267,464,34,2,'#5288b9');
    label(root,'Cytation C10',-181,385,269,150,19,top);
    slot(-40,326,269,343,48);
    b(-40,320,277,330,18,4,glass,false);
    rail(-40,327,280,309,3,1.5,steel);
    // Small platform outside the aperture.
    b(-40,303,309,186,7,84,glass);
    b(-40,308,310,163,4,75,edge);
    for (const x of [-114,34]) b(x,312,310,5,5,72,steel,false);
    for (const x of [-115,35])for(const z of [281,339]) b(x,314,z,7,6,7,deep,false);
    b(246,341,262,66,120,6,shell);
    for(const y of [366,330]) {
      disc(246,y,267,12,4,steel); disc(246,y,269.5,9,2.5,ice);
      rail(246,y,271,10,2,1,slit);
    }
    disc(246,302,267,4,4,glow);
    for(const x of [-279,47,221])rail(x,164,259.5,1.5,149,1.3,edge);
    b(-116,163,261,281,96,4,shell);
    b(-116,191,264,119,8,4,steel,false);
    rail(-116,193,267,110,3,2,ice);
    for (let i=0;i<8;i++)rail(132,133+i*7,260,108,2,1.5,edge);
    label(root,'BioTek',253,120,261,43,11,deep);
    vent(320,275,-199,12,8,58,'vertical');
    vent(320,125,-172,8,9,107,'horizontal');
    for (const z of [-87,147]) {
      rail(320,336,z,1,160,1.7,edge);
      disc(320,397,z+11,3.5,2,slit,true);
      disc(320,279,z+11,3.5,2,slit,true);
    }
    rail(320,313,132,2,57,6,steel);
    rail(-54,464,-3,369,1,328,edge);
    rail(-54,465,-3,364,1.7,323,ice);
    rail(-54,466.5,134,61,2,6,rim);
    vent(197,464,-135,12,7,102,'top');
  } else if(key==='vspin') {
    base(380,555,steel);
    b(0,164,-8,376,248,534,ice);
    b(0,290,-8,380,4,537,steel,false);
    b(0,302,-8,383,20,540,top);
    rail(0,313,-6,340,2,501,shell);
    b(0,179,265,364,258,11,rim);
    b(0,178,272,333,236,7,ice);
    b(0,212,277,293,134,5,silver);
    slot(0,207,282,230,91);
    // Recessed sliding front and stainless-looking carrier rails.
    b(0,226,290,224,44,5,steel,false);
    rail(0,225,293,215,30,2,edge);
    for(const x of [-129,129]) {
      b(x,208,287,13,105,11,deep,false);
      rail(x,208,293,3,98,2,steel);
      for(const y of [164,251])disc(x,y,294,3.2,2,silver);
    }
    b(0,166,291,199,9,15,edge);
    b(0,172,291,143,3,15,glass,false);
    for(const x of [-79,79]) b(x,178,291,11,13,16,rim);
    b(0,99,277,330,53,6,deep);
    label(root,'VSpin',-96,98,281,94,23,top);
    for(let i=0;i<3;i++)disc(82+i*18,99,282,4,3,i===0?glow:steel);
    for (const x of [-153,153])for(const y of [133,285])disc(x,y,277,4,3,steel);
    for(const z of [-227,210]) for(const y of [62,265])disc(188,y,z,4,3,steel,true);
    for(const z of [-210,-70,70]) vent(188,155,z,8,13,82,'vertical');
    for(const x of [-152,152])for(const z of [-248,226])cyl(root,x,315,z,5,5,2,steel,16);
    rail(0,314,180,218,1,1.7,edge);
    for (const x of [-110,110])rail(x,314,207,1.7,1,56,edge);
    vent(-61,314,-194,13,10,46,'top');
  } else if(key==='imagexpress') {
    // Long optical bay with a deep inset loading hatch, a separate controller
    // column, divided upper cover and service hatches on the side.
    base(882,718,edge);
    rounded(0,331,-10,888,583,698,24,shell);
    rounded(0,66,-3,900,50,715,23,silver);
    rounded(0,99,-3,899,15,714,22,glass);
    rounded(0,205,-5,900,197,710,23,ice);
    rounded(0,307,-5,898,8,708,22,steel);
    rounded(0,450,-5,900,278,710,23,top);
    rounded(0,592,-5,898,7,708,22,edge);
    rounded(0,614,-5,900,37,710,25,ice);
    rounded(0,637,-5,895,10,705,21,top);
    // Central dark blue access panel with an inset pale-blue fascia.
    b(-48,449,350,653,275,12,deep);
    b(-48,454,357,641,255,5,'#476a90',false);
    b(-48,478,361,591,176,4,glass,false);
    b(-48,503,364,572,110,3,'#304f71',false);
    label(root,'ImageXpress',-164,512,367,220,34,top);
    label(root,'MICRO CONFOCAL',36,511,367,140,14,'#c7e0f7');
    slot(-48,402,365,312,64);
    rail(-48,406,374,229,25,6,deep);
    rail(-48,393,378,224,3,2,silver);
    b(-48,367,373,316,10,28,rim);
    for(const x of [-181,85])b(x,375,373,10,7,28,steel,false);
    // Right front control column and status lights.
    b(348,451,351,127,268,10,shell);
    b(349,480,358,70,140,6,rim);
    b(349,483,362,48,115,6,deep,false);
    for(let i=0;i<4;i++){
      disc(344,518-22*i,366,4,2,i===0?glow:'#84a6c4');
      rail(356,518-22*i,366,8,1.5,2,edge);
    }
    disc(349,447,366,8,2,steel);
    label(root,'Molecular Devices',335,355,357,112,14,deep);
    for(const x of [-290,204]) {
      rail(x,205,351,2,190,2,edge);
      disc(x+18,270,352,4,3,steel);
    }
    for(const x of [-355,309])for(let i=0;i<12;i++)rail(x,144+7*i,351,88,2,1.2,edge);
    b(-48,198,351,380,148,4,shell);
    b(-48,247,355,132,11,5,slit,false);
    rail(-48,249,358,114,4,2,edge);
    rail(-48,640,9,620,5,478,edge);
    rail(-48,646,9,614,8,472,top);
    rail(-48,651,224,131,2,11,steel);
    rail(-48,653,224,122,2,8,silver);
    for (const x of [-338,242])for(const z of [-204,226])cyl(root,x,651,z,4,4,2,steel,12);
    for (const y of [204,448]) {
      b(450,y,64,2,156,361,silver,false);
      b(452,y,64,3,151,356,shell,false);
      rail(455,y,214,3,65,10,slit);
      rail(457,y,214,3,61,4,rim);
      for(const z of [-99,227])for (const d of [-60,60])disc(454,y+d,z,3.5,2,steel,true);
    }
    vent(450,165,-239,11,9,96,'horizontal');
    vent(450,412,-239,11,9,96,'horizontal');
    vent(315,642,-166,12,6,134,'top');
    for(let i=0;i<8;i++)rail(-402,409+i*8,351,34,2,2,edge);
  } else throw new Error('Unknown illustrated instrument: '+key);
  return root;
};
