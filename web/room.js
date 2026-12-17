import * as T from 'three';
import {GroundedSkybox} from './vendor/examples/jsm/objects/GroundedSkybox.js';
import {HDRLoader} from './vendor/examples/jsm/loaders/HDRLoader.js';

// Keep the sharp backplate separate from the smaller linear reflection map.
export function environment(scene,renderer,update,hall=false){
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.08;
  const scenery=new T.Group();
  scene.add(scenery);
  let current,request=0;
  async function load(name){
    const id=++request;
    const [photo,hdr]=await Promise.all([
      new T.TextureLoader().loadAsync(`/${name}.jpg`),
      new HDRLoader().loadAsync(`/${name}.hdr`)]);
    if(id!==request){photo.dispose();hdr.dispose();return}
    photo.colorSpace=T.SRGBColorSpace;
    photo.anisotropy=4;
    const radius=hall?22:16;
    const sky=new GroundedSkybox(photo,hall?2.65:1.82,radius,80);
    sky.position.y=(hall?2.65:1.82)-.025;
    sky.rotation.y=hall?-Math.PI/2:2.53;
    sky.material.toneMapped=false;
    sky.material.color.setScalar(.82);
    sky.renderOrder=-10;
    if(current){
      scenery.remove(current);
      current.material.map.dispose();
      current.material.dispose();
      current.geometry.dispose();
      scene.environment.dispose();
    }
    current=sky;
    scenery.add(sky);
    hdr.mapping=T.EquirectangularReflectionMapping;
    scene.environment=hdr;
    scene.environmentRotation.y=sky.rotation.y;
    scene.environmentIntensity=1.06;
    update();
  }
  const name=localStorage.getItem('panorama')==='network'?'network':'cage';
  load(name).catch(e=>console.warn('Panorama:',e));
  return {scenery,load,name};
}

const finishes={
  Graphite:[0x30363c,.27,.35],Cabinet:[0x3e454a,.46,.41],Steel:[0x687078,.62,.31],
  Aluminium:[0x99a1a9,.85,.28],Ceramic:[0xdedfe1,.13,.29],Tile:[0x9ca3aa,.26,.3],
  Seam:[0x505861,.25,.5],LED:[0x54ffe1,.2,.24],Fibre:[0x008890,.17,.4],
  Safety:[0xf3a823,.06,.45],Ethernet:[0x1755ae,.18,.38],Latch:[0xf77a18,.13,.38]
};
export function finish(group){
  group.traverse(o=>{
    if(!o.isMesh||!o.material.isMeshStandardMaterial)return;
    o.castShadow=o.receiveShadow=true;
    const m=o.material;
    const values=finishes[m.name];
    if(values){
      m.color.setHex(values[0]);m.metalness=values[1];m.roughness=values[2];
    }
    if(m.name==='LED'){m.emissive.setHex(0x00e1b4);m.emissiveIntensity=1.65}
  });
}

export function contact(parent,x,z,w,d,opacity=.7){
  const c=document.createElement('canvas');
  c.width=c.height=256;
  const ctx=c.getContext('2d');
  ctx.filter='blur(16px)';
  ctx.fillRect(39,39,178,178);
  const mesh=new T.Mesh(new T.PlaneGeometry(w,d),new T.MeshBasicMaterial({
    map:new T.CanvasTexture(c),transparent:true,opacity,depthWrite:false
  }));
  mesh.rotation.x=-Math.PI/2;
  mesh.position.set(x,.003,z);
  parent.add(mesh);
  return mesh;
}

function printed(width,height,paint){
  const c=document.createElement('canvas');
  c.width=width;c.height=height;
  paint(c.getContext('2d'));
  const t=new T.CanvasTexture(c);
  t.colorSpace=T.SRGBColorSpace;
  t.anisotropy=8;
  return t;
}

let panel;
export function cabinetDetail(rack,name){
  // Brushed and perforated side panels, captive screws, asset tags.
  panel??=printed(512,1024,c=>{
    c.fillStyle='#212529';c.fillRect(0,0,512,1024);
    for(let i=0;i<1024;i++){
      c.fillStyle=`rgba(170,185,196,${.015+.014*Math.cos(19*i)})`;c.fillRect(0,i,512,1);
    }
    for(const y of [0,512]){
      c.strokeStyle='#080b0d';c.lineWidth=4;c.strokeRect(3,y+2,506,508);
      c.strokeStyle='#363b40';c.lineWidth=2;c.strokeRect(8,y+7,496,498);
      for(let j=0;j<9;j++)for(let i=0;i<37;i++){
        c.fillStyle='#0c0e11';c.fillRect(36+12*i,y+414+7*j,9,4);
      }
      for(const a of [22,490])for(const b of [22,490]){
        c.fillStyle='#798086';c.beginPath();c.arc(a,y+b,3,0,Math.PI*2);c.fill();
        c.fillStyle='#070809';c.fillRect(a-2,y+b-1,4,2);
      }
      c.fillStyle='#111518';c.fillRect(211,y+36,90,25);
      c.fillStyle='#404448';c.fillRect(213,y+38,86,7);
      c.fillStyle='#17191b';c.fillRect(223,y+44,66,10);
    }
  });
  for(const side of [-1,1]){
    const mesh=new T.Mesh(new T.PlaneGeometry(1.12,1.98),new T.MeshStandardMaterial({
      map:panel,metalness:.44,roughness:.37}));
    mesh.position.set(side*.395,1.004,0);
    mesh.rotation.y=side*Math.PI/2;
    mesh.receiveShadow=true;
    rack.add(mesh);
  }
  const tag=printed(768,112,c=>{
    c.fillStyle='#15191c';c.fillRect(0,0,768,112);
    c.fillStyle='#f3f3ee';c.fillRect(30,20,235,72);
    c.fillStyle='#0a0e11';
    for(let i=0;i<105;i++)if((i*61)%13<7)c.fillRect(42+i*2,29,1+i%3,36);
    c.font='bold 16px monospace';c.fillText('DC01 • RW-24-'+name,71,84);
    c.fillStyle='#fff';c.font='bold 87px monospace';c.fillText(name,305,85);
    c.fillStyle='#90989d';c.font='bold 24px monospace';c.fillText('R1 / 42U',534,63);
    c.fillStyle='#26ffca';c.fillRect(704,40,12,30);
  });
  const label=new T.Mesh(new T.PlaneGeometry(.741,.109),new T.MeshBasicMaterial({map:tag}));
  label.position.set(0,2.05,.601);
  rack.add(label);
}

export function serviceLabels(rack){
  const scale=printed(96,4032,c=>{
    c.fillStyle='#22282d';c.fillRect(0,0,96,4032);
    c.textAlign='center';c.font='bold 44px monospace';
    for(let i=0;i<42;i++){
      c.fillStyle=i===17?'#e8b331':'#c9d2d8';
      c.fillText(String(42-i).padStart(2,'0'),49,96*i+62);
      c.fillRect(0,i*96,96,4);
    }
  });
  const strip=new T.Mesh(new T.PlaneGeometry(.021,42*.04445),new T.MeshStandardMaterial({map:scale}));
  strip.position.set(-.253,.12+21*.04445,.558);
  rack.add(strip);
  const names={Server_U25:'U25   /   NVMe',SpareBay:'SPARE   /   B',ReturnBay:'RETURN   /   A'};
  for(const [part,text] of Object.entries(names)){
    const decal=printed(416,132,c=>{
      c.fillStyle='#dadcdb';c.fillRect(0,0,416,132);
      c.fillStyle='#20282b';c.font='bold 44px monospace';c.fillText(text,18,50);
      for(let n=0;n<86;n++)if(n%5!==2)c.fillRect(20+n*4,68,1+(n*7)%3,40);
      c.fillStyle=part==='Server_U25'?'#f29527':'#139995';c.fillRect(378,0,38,132);
    });
    const label=new T.Mesh(new T.PlaneGeometry(.052,.0165),new T.MeshStandardMaterial({map:decal}));
    label.position.set(-.192,.022,.54);
    rack.getObjectByName(part)?.add(label);
  }
  const vent=printed(360,200,c=>{
    c.fillStyle='#161c21';c.fillRect(0,0,360,200);
    for(let j=0;j<9;j++)for(let i=0;i<16;i++){
      c.fillStyle='#414648';c.beginPath();c.arc(10+i*22+j%2*11,13+j*22,9,0,2*Math.PI);c.fill();
      c.fillStyle='#020405';c.beginPath();c.arc(10+i*22+j%2*11,11+j*22,8,0,2*Math.PI);c.fill();
    }
  });
  const material=new T.MeshStandardMaterial({map:vent,roughness:.52});
  for(const part of Object.keys(names))for(let i=0;i<4;i++){
    const grille=new T.Mesh(new T.PlaneGeometry(.033,.031),material);
    grille.position.set(-.037+i*.07,-.003,.551);
    rack.getObjectByName(part)?.add(grille);
  }
}

export function ceiling(){
  const room=new T.Group();
  const parts=new Map();
  function part(color,x,y,z,w,h,d){
    if(!parts.has(color))parts.set(color,[]);
    parts.get(color).push(new T.Matrix4().makeScale(w,h,d).setPosition(x,y,z));
  }
  const metal=0x687580,black=0x19232f;
  for(const x of [-6.45,0,6.45]){
    for(let i=0;i<6;i++){
      const z=-4.25+i*1.7;
      part(metal,x,3.02,z,.38,.075,1.43);
      part(0xffffff,x,2.975,z,.33,.024,1.37);
    }
  }
  for(const z of [-2.7,1.08]){
    for(const y of [2.6,2.69]){
      part(metal,0,y,z-.26,14,.04,.035);
      part(metal,0,y,z+.26,14,.04,.035);
    }
    for(let i=0;i<70;i++)part(black,0.2*i-7,2.59,z,.035,.025,.54);
    for(let j=0;j<11;j++)part([0x116194,0x232833,0x151b1c,0xec981c][j%4],0,2.63,z-.21+.042*j,14,.035,.035);
    for(let i=-3;i<=3;i++)for(const side of [-1,1])part(metal,2*i,3.01,z+side*.27,.014,.87,.014);
  }
  for(const [color,matrices] of parts){
    const material=color===0xffffff?new T.MeshBasicMaterial({color,toneMapped:false}):
      new T.MeshStandardMaterial({color,metalness:.48,roughness:.33});
    const inst=new T.InstancedMesh(new T.BoxGeometry(),material,matrices.length);
    matrices.forEach((m,i)=>inst.setMatrixAt(i,m));
    room.add(inst);
  }
  return room;
}
