// Schematic enclosures, in scene millimetres. Front faces +Z.
// Each instrument is a self-contained group. The hall supplies its own tables.
window.liquidModel = function liquidModel(key, K) {
  'use strict';
  const body = new THREE.Group();
  body.name = key;
  const white='#f2f7fb', shell='#e3ecf4', edge='#b6c8d8', metal='#9aafc0',
        slate='#52667a', graphite='#344557', black='#192936', glass='#b0d7e8',
        steel='#cbd9e5', blue='#4979ab', led='#79cbdf', highlight='#fdfefe';
  const b=(...a)=>K.box(body,...a), c=(...a)=>K.cyl(body,...a),
        line=(points,color)=>K.line(body,points,color), tag=(...a)=>K.label(body,...a);
  function feet(x,z) {
    for (const i of [-x,x]) for (const j of [-z,z]) {
      c(i,6,j,26,26,12,graphite,16);
      c(i,17,j,20,21,10,metal,16);
    }
  }
  function vents(x,y,z,n,w,step) {
    for (let k=0;k<n;k++) b(x,y+k*step,z,2,3,w,slate,false);
  }
  function display(x,y,z,w,h,tilt) {
    const pad=K.group(body,x,y,z);
    pad.rotation.x=tilt;
    const m=(...a)=>K.box(pad,...a);
    m(0,0,0,w,h,16,graphite);
    m(0,0,9,w-6,h-6,5,black,false);
    m(0,0,12,w-21,h-20,2,'#e3f0f7',false);
    m(0,h*.33,14,w-21,h*.13,2,'#345878',false);
    m(-w*.26,h*.115,14,w*.25,4,2,blue,false);
    for(let i=0;i<3;i++){
      m(-w*.18,h*(.02-i*.09),14,w*.4,2.3,1,metal,false);
      m(w*.22,h*(.02-i*.09),14,w*.095,2.3,1,steel,false);
    }
    m(w*.235,-h*.29,14,w*.25,h*.09,2,blue,false);
  }
  // Sparse hatch lines let very small deck components stay legible at hall scale.
  function tips(x,y,z,color) {
    b(x,y+4,z,129,8,86,white);
    b(x,y+27,z,124,38,81,edge,false);
    b(x,y+47,z,128,7,85,color);
    b(x,y+21,z+41.1,58,13,1.8,white,false);
    for (let i=-5;i<=5;i++) line([[x+9*i,y+51,z-33],[x+9*i,y+51,z+33]],steel);
    for (let i=-3;i<=3;i++) line([[x-55,y+51,z+9*i],[x+55,y+51,z+9*i]],steel);
  }
  function deck(x,y,z,n) {
    const w=149*n;
    b(x,y-10,z,w+38,20,562,slate);
    for(let i=0;i<n;i++){
      const px=x+(i-(n-1)/2)*149;
      b(px,y+4,z,143,8,548,steel);
      b(px,y+10,z+248,109,5,24,edge,false);
      b(px,y+10,z-248,109,5,24,edge,false);
      for (let j=0;j<4;j++) {
        const pz=z+(j-1.5)*117;
        b(px,y+10,pz,134,5,94,metal,false);
        const slot=(i*3+j*7)%10;
        if((i===0&&j===3)||(i===n-1&&j===2)) tips(px,y+13,pz,i?'#79a3c8':'#86b9c9');
        else if (slot<3) K.plate(body,px,y+13,pz,128,86,15);
        else if(slot===5){
          b(px,y+28,pz,124,32,81,white);
          for(let k=-2;k<=2;k++) b(px+23*k,y+45,pz,19,3,74,edge,false);
        } else b(px,y+14,pz,120,3,80,edge,false);
      }
    }
  }
  function head(x,y,z,n,spacing) {
    b(x,y+154,z,100,78,n*spacing+14,shell);
    b(x,y+117,z,108,19,n*spacing+18,slate);
    for(let j=0;j<n;j++){
      const pz=z+spacing*((n-1)/2-j);
      c(x,y+79,pz,9.8,9.8,62,metal,12);
      c(x,y+48,pz,10.5,10.5,18,black,12);
      c(x,y+29,pz,5,4,22,slate,10);
      c(x,y+9,pz,4,1.4,18,steel,10);
    }
  }
  function star() {
    feet(772,375);
    b(0,53,0,1664,62,879,edge);
    b(0,102,0,1696,48,897,white);
    b(0,128,433,1590,14,13,slate);
    b(0,124,6,1596,20,802,steel);
    b(0,153,7,1530,37,710,edge);
    b(0,129,379,1510,24,137,shell);
    b(0,144,400,1495,6,12,metal,false);
    b(0,505,-430,1634,717,38,shell);
    b(0,520,-402,1500,577,19,steel);
    b(0,737,-379,1540,31,33,graphite);
    b(0,717,-372,1500,8,24,metal);
    b(0,228,-374,1490,105,44,white);
    for(const i of [-1,1]){
      const sx=i*823;
      b(sx,495,0,54,760,899,shell);
      b(sx,852,0,54,74,899,white);
      b(sx,492,442,56,772,16,white);
      b(i*794,496,385,21,550,27,edge);
      b(i*774,500,374,8,522,9,metal);
      for(let n=0;n<3;n++)b(i*785,375+n*133,415,23,54,18,slate);
      b(i*810,201,433,24,110,14,edge);
    }
    // Narrow rear service panel with two banks of cooling slits.
    b(850,447,-212,2,538,326,steel,false);
    for(const j of [260,594]) vents(852,j,-214,9,220,9);
    b(0,882,0,1700,36,900,white);
    for(const x of [-435,435]){
      b(x,900,-331,608,2,103,steel,false);
      for(let z=-365;z<-290;z+=13) b(x,902,z,563,1.5,4,metal,false);
    }
    b(0,808,393,1614,137,105,'#274c86');
    b(0,750,447,1606,9,3,'#4979ab',false);
    b(-148,760,449,1186,3,2,white,false);
    tag('Microlab STAR',-604,809,451,265,37,highlight);
    tag('HAMILTON',568,813,451,320,50,highlight);
    for(const x of [-777,777]) for(const y of [763,854]) b(x,y,446,8,8,4,metal,false);
    // Rails, gantry and travelling head.
    for(const z of [-315,304]){
      b(0,684,z,1570,87,65,steel);
      b(0,700,z+34,1515,15,9,slate);
      b(0,638,z,1560,7,38,white,false);
    }
    b(-121,690,0,239,105,672,graphite);
    b(-208,664,-6,33,91,697,metal);
    b(-30,656,0,59,119,693,slate);
    b(-110,603,90,215,31,359,black);
    b(-110,541,84,184,126,334,white);
    b(-110,531,253,138,57,7,slate);
    b(-110,547,259,90,5,4,led,false);
    head(-114,313,90,8,27);
    for (const i of [-1,1]){
      b(-110+i*109,514,183,27,72,175,graphite);
      b(-110+i*109,470,242,15,74,33,slate);
      b(-110+i*105,430,245,25,12,25,black);
    }
    deck(-59,184,-33,9);
    b(710,201,39,122,50,549,graphite);
    b(710,259,254,103,75,92,shell);
    b(710,261,302,85,53,5,'#ad586b',false);
    b(710,261,306,55,4,3,white,false);
    // Front window split, indexing ruler and handle.
    b(0,504,418,1580,474,4,glass,true,.115);
    b(0,599,429,1576,19,23,edge);
    b(0,595,442,1574,5,4,metal,false);
    b(0,304,429,1576,30,16,graphite);
    for(let i=0;i<=54;i++) b((i-27)*23.9,305,438,2.7,i%5?11:22,2,white,false);
    for(const x of [-715,715]) {
      b(x,339,424,39,26,4,'#dfbb67',false);
      b(x,338,428,8,17,3,slate,false);
    }
  }
  function fluent() {
    feet(655,355);
    b(0,65,0,1438,86,840,edge);
    b(0,113,0,1450,61,858,white);
    b(0,140,388,1374,13,62,metal);
    b(0,483,-407,1424,723,40,shell);
    b(0,443,-375,1290,550,30,steel);
    b(0,621,-355,1334,38,29,slate);
    for (const i of [-1,1]){
      b(i*694,413,-385,62,564,90,shell);
      b(i*694,406,375,62,549,103,'#809eb5');
      b(i*694,400,421,60,537,15,'#6689a4');
      b(i*710,185,-5,30,90,674,steel);
      b(i*710,557,-5,30,136,674,steel);
      b(i*710,354,0,4,263,647,glass,true,.21);
      b(i*713,365,-163,22,271,36,white);
      b(i*675,405,398,4,490,16,graphite);
    }
    b(0,946,-3,1450,48,848,white);
    b(0,795,-23,1449,266,799,shell);
    b(0,797,399,1438,298,57,steel);
    // Rounded ribbed brow and a dark curved fascia.
    for (let i=0;i<6;i++) b(0,895+i*10,429,1401,5,5,metal,false);
    function fascia(shape,color,z) {
      const panel=new THREE.Mesh(new THREE.ShapeGeometry(shape,40),
        new THREE.MeshStandardMaterial({color,roughness:.57,metalness:.16,side:THREE.DoubleSide}));
      panel.position.z=z;
      body.add(panel);
    }
    const inset=new THREE.Shape();
    inset.moveTo(-594,877); inset.quadraticCurveTo(-54,691,594,877);
    inset.lineTo(-594,877); fascia(inset,graphite,430);
    const scoop=new THREE.Shape();
    scoop.moveTo(-85,650); scoop.quadraticCurveTo(170,770,717,817);
    scoop.lineTo(717,650); scoop.lineTo(-85,650); fascia(scoop,shell,430);
    for(let i=0;i<8;i++){
      b(-297+31*i,840,433,5,50,3,metal,false);
      b(-297+31*i,815,433,12,9,3,led,false);
    }
    line(scoop.getPoints(25).slice(0,26).map(p=>[p.x,p.y,432]),metal);
    for(const y of [0,2,4]) line([[465,794+y,434],[535,803+y,434],[626,813+y,434],[681,818+y,434]],'#61b6b7');
    tag('FLUENT',-572,697,433,176,32,slate);
    tag('TECAN',567,693,433,145,30,graphite);
    b(477,693,432,11,11,5,'#c24d4b',false);
    for(let a=0;a<2;a++)vents(725,703+a*95,-230,6,226,9);
    b(0,593,1,1390,65,747,steel);
    b(0,554,310,1330,12,37,graphite);
    b(0,551,283,1220,7,12,white,false);
    for(const x of [-264,306]){
      b(x,542,0,141,80,653,slate);
      b(x,528,290,137,103,83,shell);
      b(x,530,333,130,96,8,graphite);
      b(x+32,511,338,53,8,3,metal,false);
    }
    b(-223,488,86,173,82,352,shell);
    head(-220,264,89,8,25);
    b(322,454,103,152,119,198,white);
    b(322,386,103,115,36,162,graphite);
    for(const i of [-1,1]){
      b(322+i*57,336,107,14,78,124,slate);
      b(322+i*52,299,107,23,8,110,black,false);
    }
    deck(0,153,-21,8);
    b(0,397,410,1318,500,5,glass,true,.13);
    b(0,165,418,1320,11,15,graphite);
    b(0,177,425,1300,4,3,'#d1ad5f',false);
    for(const x of [-596,-143,344,593]) b(x,624,414,50,29,27,slate);
    b(0,87,429,47,47,5,steel);
    b(0,87,433,30,30,6,'#5ca6aa',false);
    b(-414,93,443,111,41,37,slate);
    display(-414,109,478,233,142,-.42);
  }
  function flex() {
    feet(372,286);
    b(0,89,0,857,137,677,shell);
    b(0,88,337,856,137,15,black);
    b(0,95,351,626,42,13,graphite);
    b(0,98,359,588,23,4,black,false);
    b(0,148,0,847,23,662,graphite);
    b(0,164,-8,770,9,557,metal);
    b(0,495,-329,844,653,31,graphite);
    b(0,482,-309,735,610,8,slate);
    b(0,816,0,860,48,684,white);
    b(0,814,330,846,52,28,black);
    b(0,817,346,522,8,3,'#aedfeb',false);
    for (const i of [-1,1]){
      b(i*414,494,-304,42,666,78,shell);
      b(i*416,480,310,38,710,66,shell);
      b(i*401,475,337,46,672,17,black);
      b(i*428,480,0,14,628,576,glass,true,.14);
      b(i*428,493,-285,13,606,24,graphite);
      b(i*428,493,285,13,606,25,graphite);
      b(i*428,180,0,13,39,572,graphite);
      b(i*428,781,0,13,28,572,graphite);
      b(i*428,110,0,14,101,670,shell);
      for (let v=0;v<4;v++) b(i*435,90,-199+134*v,2,39,110,graphite,false);
      b(i*370,651,3,51,77,553,white);
      b(i*344,640,3,7,29,517,metal,false);
      b(i*380,488,344,9,589,10,graphite);
    }
    b(0,488,334,756,607,6,glass,true,.11);
    for(const x of [-230,230]) b(x,768,343,43,23,17,graphite);
    b(0,695,-36,742,113,85,white);
    b(0,694,8,704,80,4,steel,false);
    b(-106,661,44,198,127,92,graphite);
    b(-105,600,72,208,263,99,white);
    b(-105,590,126,165,159,13,steel);
    b(-170,449,128,51,177,76,slate);
    b(-47,463,127,58,155,79,graphite);
    for (let i=0;i<8;i++){
      c(-171,349,98+i*9,3.8,3.8,24,metal,10);
      c(-171,324,98+i*9,3.1,1.2,26,'#cfecf9',10);
    }
    c(-48,368,116,7,7,35,metal,12);
    c(-48,332,116,4.5,1,39,'#c2e3f0',12);
    for(let col=0;col<4;col++){
      const x=-243+col*160;
      for(let row=0;row<4;row++){
        const z=163-113*row;
        b(x,172,z,147,7,102,shell);
        b(x,177,z,130,4,88,edge,false);
        if ((col===0||col===1)&&row===3) tips(x,179,z,'#af90c8');
        else if(col===0&&row===2) tips(x,179,z,'#e5c17a');
        else if(col===2&&row===1||col===1&&row===0||col===2&&row===3)
          K.plate(body,x,179,z,128,86,15);
        else if (col===3&&row===0) {
          b(x,222,z,127,86,85,slate);
          b(x,265,z,104,3,68,black,false);
        }
      }
    }
    b(351,555,344,40,72,39,slate);
    display(326,549,374,179,118,-.1);
    tag('opentrons',-226,92,363,136,25,white);
  }
  if(key==='star') star();
  else if(key==='fluent') fluent();
  else if(key==='flex') flex();
  else throw Error('Unknown liquid handler drawing: '+key);
  return body;
};
