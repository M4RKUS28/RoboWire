import * as T from 'three';
import { OrbitControls } from './vendor/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from './vendor/examples/jsm/loaders/GLTFLoader.js';
import {environment,ceiling,cabinetDetail,finish} from './room.js';

const $ = id => document.getElementById(id);
const point = ([x,y], h=0) => new T.Vector3(x,h,-y);

export async function createView(layout, select) {
  const host = $('canvas');
  const renderer = new T.WebGLRenderer({alpha:true, antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  host.append(renderer.domElement);
  const scene = new T.Scene();
  const ids = new T.Group();
  scene.add(ids);
  const map = new T.OrthographicCamera(-10,10,10,-10,.1,100);
  const perspective = new T.PerspectiveCamera(57,1,.025,80);
  let camera=perspective,controls;
  let dirty = true, top = false, state, selected, labels = true, immersive=true,follow=true;
  const room=environment(scene,renderer,()=>dirty=true,true);
  const lights=ceiling();
  scene.add(lights);
  const mapOnly=new T.Group();
  scene.add(mapOnly);
  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    const span = Math.max(top ? 16.2 : 19.4, (top ? 14.1 : 13.6)*w/h);
    Object.assign(map,{left:-span/2,right:span/2,top:span*h/w/2,bottom:-span*h/w/2});
    perspective.aspect=w/h;
    camera.updateProjectionMatrix();
    renderer.setSize(w,h);
    dirty = true;
  }
  new ResizeObserver(resize).observe(host);
  function reset(mode) {
    top = mode==='bev';
    immersive=mode==='three';
    room.scenery.visible=lights.visible=immersive;
    mapOnly.visible=!immersive;
    ids.visible = top;
    controls?.dispose();
    camera=immersive?perspective:map;
    controls=new OrbitControls(camera,renderer.domElement);
    controls.maxPolarAngle=immersive?1.69:1.45;
    controls.maxDistance=immersive?8:Infinity;
    controls.minDistance=.36;
    controls.minZoom=.55;
    controls.maxZoom=6;
    controls.screenSpacePanning=false;
    controls.addEventListener('change',()=>dirty=true);
    controls.addEventListener('start',()=>follow=false);
    controls.enableRotate = !top;
    follow=immersive;
    if(immersive){
      const p=point(state?.pos||[0,-2.55]);
      controls.target.copy(p).add(new T.Vector3(.12,.99,-.5));
      camera.position.copy(p).add(new T.Vector3(-.92,1.53,2.26));
    }else{
      controls.target.set(0,.64,0);
      camera.position.set(...(top ? [0,26,.001] : [10,14.4,19]));
    }
    camera.zoom = 1;
    controls.update();
    resize();
    for(const key of ['three','overview','bev'])$(key).classList.toggle('active',mode===key);
    host.parentElement.classList.toggle('immersive',immersive);
    renderer.shadowMap.needsUpdate=true;
  }
  for(const key of ['three','overview','bev'])$(key).onclick=()=>reset(key);
  $('home').onclick=()=>reset(immersive?'three':top?'bev':'overview');
  reset('three');
  function zoom(factor) {
    camera.zoom=T.MathUtils.clamp(camera.zoom*factor,.55,6);
    camera.updateProjectionMatrix();
    dirty=true;
  }
  $('plus').onclick=()=>zoom(1.24);
  $('minus').onclick=()=>zoom(1/1.24);
  scene.add(new T.HemisphereLight(0xe6edff,0xadb6bf,.82));
  const sun = new T.DirectionalLight(0xfffaf5,1.62);
  sun.position.set(-3,14,3);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-10,right:10,bottom:-10,top:10,near:1,far:40});
  sun.shadow.bias=-.00015;
  sun.shadow.normalBias=.015;
  scene.add(sun);
  const loader = new GLTFLoader();
  const [{scene:hall},{scene:robot}] = await Promise.all(
    ['hall','r1'].map(n=>loader.loadAsync(`/models/${n}.glb`)));
  scene.add(hall,robot);
  finish(hall);finish(robot);
  const arm = robot.getObjectByName('left_arm_link1');
  const armHome=arm.rotation.z;
  const fan = hall.getObjectByName('Fan_B04');
  const fanHome = fan.position.z;
  const racks = Object.keys(layout.racks).map(id=>hall.getObjectByName(id));
  for(const rack of racks) {
    cabinetDetail(rack,rack.name);
    const label=document.createElement('canvas');
    label.width=160;label.height=80;
    const ctx=label.getContext('2d');
    ctx.fillStyle='white';
    ctx.font='bold 63px Manrope';
    ctx.textAlign='center';
    ctx.fillText(rack.name,80,62);
    const plate=new T.Mesh(new T.PlaneGeometry(.71,.355),
      new T.MeshBasicMaterial({map:new T.CanvasTexture(label),transparent:true}));
    plate.position.copy(point(layout.racks[rack.name],2.13));
    plate.rotation.x=-Math.PI/2;
    ids.add(plate);
  }
  hall.traverse(o=>{
    if (!o.isMesh) return;
    o.receiveShadow=true;
    o.castShadow=!!o.parent.parent&&o.name!=='Raised_floor';
    if (o.material.name==='LED') o.material.emissive.setHex(0x00d6ad);
    if (o.material.name==='Indigo') o.material.color.setHex(0x2252d5);
  });
  renderer.shadowMap.needsUpdate=true;
  // Soft contact shadows keep the orthographic cutaway grounded.
  function shadow(width, depth, pos, opacity, parent=scene) {
    const canvas=document.createElement('canvas');
    canvas.width=canvas.height=256;
    const ctx=canvas.getContext('2d');
    ctx.filter='blur(11px)';
    ctx.fillStyle='#102342';
    ctx.fillRect(25,25,206,206);
    const mesh=new T.Mesh(new T.PlaneGeometry(width,depth),
      new T.MeshBasicMaterial({map:new T.CanvasTexture(canvas),transparent:true,opacity,depthWrite:false}));
    mesh.rotation.x=-Math.PI/2;
    mesh.position.copy(pos);
    parent.add(mesh);
  }
  shadow(18.8,12.8,new T.Vector3(.14,-.41,.22),.32,mapOnly);
  for(const rack of racks) shadow(1.42,1.95,point(layout.racks[rack.name],.018),.46);
  shadow(1,1,new T.Vector3(0,.05,0),.58,robot);
  function ring(inner,outer,opacity) {
    const mesh=new T.Mesh(new T.RingGeometry(inner,outer,80),
      new T.MeshBasicMaterial({color:0x185aff,transparent:true,opacity,depthWrite:false}));
    mesh.rotation.x=-Math.PI/2;
    mesh.position.y=.054;
    mapOnly.add(mesh);
  }
  ring(.72,.78,1);
  ring(.05,.72,.16);
  const outline = new T.Box3Helper(new T.Box3(),0x135fff);
  const path = new T.Line(new T.BufferGeometry(),
    new T.LineDashedMaterial({color:0x145aff,dashSize:.16,gapSize:.08}));
  scene.add(path,outline);
  outline.visible=false;
  const pick = new T.Raycaster();
  let down;
  host.onpointerdown=e=>down=[e.clientX,e.clientY];
  host.onpointerup=e=>{
    if (!down || Math.hypot(e.clientX-down[0],e.clientY-down[1])>5) return;
    const rect=host.getBoundingClientRect();
    camera.updateMatrixWorld();
    pick.setFromCamera(new T.Vector2((e.clientX-rect.x)/rect.width*2-1,1-(e.clientY-rect.y)/rect.height*2),camera);
    selected=pick.intersectObjects(racks.filter(r=>r.visible),true)[0]?.object.parent;
    while(selected && !racks.includes(selected))selected=selected.parent;
    outline.visible=!!selected;
    if(selected) outline.box.setFromObject(selected).expandByScalar(.025);
    select(selected?.name);
    dirty=true;
  };
  $('closeRack').onclick=()=>{outline.visible=false;select();dirty=true};
  $('center').onclick=$('tag').onclick=()=>{
    if(immersive){reset('three');return}
    const target=robot.position.clone().setY(.82);
    camera.position.add(target.clone().sub(controls.target));
    controls.target.copy(target);
    camera.zoom=2.65;
    zoom(1);
    controls.update();
  };
  function overlays(){
    const p=robot.position.clone().setY(top ? .3 : 1.94).project(camera);
    $('tag').hidden=!labels||p.z>1||p.z<0&&immersive;
    $('tag').style.left=`${(1+p.x)*50}%`;
    $('tag').style.top=`calc(${(1-p.y)*50}% - ${top?38:2}px)`;
    const axes=[new T.Vector3(0,1,0),new T.Vector3(1,0,0),new T.Vector3(0,0,-1)];
    document.querySelectorAll('#axes g').forEach((g,i)=>{
      const v=axes[i].transformDirection(camera.matrixWorldInverse);
      g.style.visibility=top && !i?'hidden':'visible';
      g.firstElementChild.setAttribute('x2',24*v.x);
      g.firstElementChild.setAttribute('y2',-24*v.y);
      g.lastElementChild.setAttribute('x',34*v.x);
      g.lastElementChild.setAttribute('y',-34*v.y);
    });
  }
  function animate(){
    requestAnimationFrame(animate);
    if(!state)return;
    const target=point(state.pos);
    if(robot.position.distanceTo(target)>.001){
      const before=robot.position.clone();
      robot.position.lerp(target,.32);
      if(follow){
        const delta=robot.position.clone().sub(before);
        controls.target.add(delta);
        camera.position.add(delta);
      }
      renderer.shadowMap.needsUpdate=true;
      dirty=true;
    }
    if(!dirty)return;
    mapOnly.children.slice(1).forEach(r=>{r.position.x=robot.position.x;r.position.z=robot.position.z});
    room.scenery.position.set(camera.position.x,0,camera.position.z);
    lights.visible=immersive&&camera.position.y<2.55;
    room.scenery.visible=immersive&&camera.position.y<4;
    for(const rack of racks){
      // Cut away only the bank occluding the robot in follow mode.
      rack.visible=!follow||!(rack.position.z>robot.position.z+.6&&
        rack.position.z<camera.position.z+.7&&Math.abs(rack.position.x-robot.position.x)<1.75);
    }
    renderer.render(scene,camera);
    overlays();
    dirty=false;
  }
  $('loading').hidden=true;
  animate();
  return {
    panorama(name){room.load(name);localStorage.setItem('panorama',name)},
    labels(value){labels=value;dirty=true},
    update(next){
      if(state && !state.job && !next.job && state.pos.join()===next.pos.join() && state.yaw===next.yaw)return;
      if(!state){
        robot.position.copy(point(next.pos));
        state=next;
        if(follow)reset('three');
      }
      state=next;
      robot.rotation.y=state.yaw;
      arm.rotation.z=armHome-state.lift;
      fan.position.z=fanHome+state.extension;
      path.visible=!!state.path.length;
      if(path.visible){
        path.geometry.dispose();
        path.geometry=new T.BufferGeometry().setFromPoints([state.pos,...state.path].map(p=>point(p,.058)));
        path.computeLineDistances();
      }
      dirty=true;
    }
  };
}
