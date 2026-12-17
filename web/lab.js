import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {environment,contact,finish,cabinetDetail,serviceLabels} from './room.js';
import {catalog,goals,skillName,startSkill} from './skill-picker.js';

const $=s=>document.querySelector(s);
const all=s=>document.querySelectorAll(s);
const icons=()=>lucide.createIcons();
const notice=text=>{$('#notice').textContent=text;$('#notice').hidden=!text};
async function api(path,body){
  const response=await fetch('/api/lab/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const data=await response.json();
  if(!response.ok)throw Error(data.detail);
  return data;
}
const host=$('#canvas');
const renderer=new T.WebGLRenderer({alpha:true,antialias:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
host.append(renderer.domElement);
const scene=new T.Scene(), camera=new T.PerspectiveCamera(41,1,.008,40);
const orbit=new OrbitControls(camera,renderer.domElement);
orbit.minDistance=.09;
orbit.maxDistance=7;
let dirty=true,mode='orbit',depth=false,playing=false,frames=[],epoch='',task='swap',busy=false;
let startedAt=0, loaded='', engine, cloud;
let skills=new Map(),pending=false,blocked='',training=false;
const picker=$('#task');
const selectedSkill=()=>skills.get(picker.value);
async function loadSkills(){
  const items=await catalog();
  const previous=picker.value;
  skills=new Map(items.map(s=>[s.id,s]));
  $('#learned').replaceChildren(...items.map(s=>new Option(skillName(s),s.id)));
  $('#learned').hidden=!items.length;
  picker.value=previous;
}
function controls(){
  picker.disabled=$('#width').disabled=busy||pending;
  $('#reset').disabled=pending||!!blocked;
  $('#run').disabled=pending||!!blocked||!picker.value;
  $('#run').dataset.busy=busy;
  $('#run').textContent=busy?'Versuch stoppen':blocked||(selectedSkill()?'Skill starten':'Versuch starten');
}
const update=()=>dirty=true;
orbit.addEventListener('change',update);
new ResizeObserver(()=>{
  camera.aspect=host.clientWidth/host.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(host.clientWidth,host.clientHeight);
  update();
}).observe(host);
const room=environment(scene,renderer,update);
renderer.shadowMap.enabled=true;
renderer.shadowMap.type=T.PCFSoftShadowMap;
scene.add(new T.HemisphereLight(0xe9f2ff,0x94a4b5,.69));
for(const [x,y,z,k] of [[-1.3,5,-1.5,1.7],[2,3,1,.67]]){
  const sun=new T.DirectionalLight(0xffffff,k);
  sun.position.set(x,y,z);
  if(x<0){
    sun.castShadow=true;
    sun.shadow.mapSize.set(1536,1536);
    Object.assign(sun.shadow.camera,{left:-2,right:2,top:2,bottom:-2,near:.1,far:10});
    sun.shadow.normalBias=.0025;
    sun.shadow.bias=-.00015;
  }
  scene.add(sun);
}
function box(color,w,h,d,x,y,z){
  const obj=new T.Mesh(new T.BoxGeometry(w,h,d),new T.MeshStandardMaterial({color}));
  obj.position.set(x,y,z);
  scene.add(obj);
  return obj;
}
const floor=new T.Mesh(new T.PlaneGeometry(12,12),new T.ShadowMaterial({opacity:.38}));
floor.receiveShadow=true;
floor.rotation.x=-Math.PI/2;
scene.add(floor);
const feet=contact(scene,0,0,1.05,1,.84);
const baseShade=contact(scene,1.2,-.135,1.73,1.2);
const cube=box(0xf78322,.048,.05,.048,.615,1.23125,-.25);
const table=box(0x617891,.32,.05,.48,.58,1.18125,-.25);
const bench=new T.Group();
scene.add(bench);
for(const x of [.455,.705])for(const z of [-.45,-.05]){
  bench.add(box(0x41484d,.038,1.16,.038,x,.58,z));
  bench.add(box(0x111519,.054,.03,.054,x,.015,z));
}
bench.add(box(0x41484d,.31,.035,.46,.58,.26,-.25));
bench.add(table,cube);
const depthMat=new T.ShaderMaterial({
  vertexShader:`varying float meters;
    void main(){vec4 p=modelViewMatrix*vec4(position,1.);meters=-p.z;gl_Position=projectionMatrix*p;}`,
  fragmentShader:`varying float meters;
    void main(){float t=clamp(meters/2.,0.,1.);
    gl_FragColor=vec4(mix(vec3(1.,.85,.34),vec3(.03,.07,.22),sqrt(t)),1.);}`
});
const loader=new GLTFLoader();
const [initial,{scene:hall},{scene:r1}]=await Promise.all([api('initial'),
  loader.loadAsync('/models/hall.glb'),loader.loadAsync('/models/r1.glb')]);
const rack=hall.getObjectByName('B04');
const psu=rack.getObjectByName('PSU_B');
const psuHome=psu.position.z;
rack.position.set(1.2,0,-.135);
rack.rotation.y=-Math.PI/2;
scene.add(rack);
finish(rack);finish(r1);finish(bench);
cabinetDetail(rack,'B04');
serviceLabels(rack);
const links={},parts={Cube:cube};
for(const name of Object.keys(initial))links[name]=r1.getObjectByName(name);
for(const obj of Object.values(links))scene.add(obj);
const rest={};
for(const n of ['SSD_A','SSD_B','ReleaseButton']){
  const obj=rack.getObjectByName(n);
  scene.attach(obj);
  parts[n]=obj;
  rest[n]={position:obj.position.clone(),rotation:obj.quaternion.clone()};
}
// Scale the handle only; tray and slot dimensions are independent of the grip.
const handles=[];
for(const name of ['SSD_A','SSD_B']){
  parts[name].traverse(o=>{
    if(!o.isMesh)return;
    o.geometry=o.geometry.clone();
    const attr=o.geometry.attributes.position;
    handles.push({attr,original:attr.clone()});
  });
}
function width(value){
  $('#millimeters').textContent=value+' mm';
  for(const {attr,original} of handles){
    for(let i=0;i<attr.count;i++){
      if(Math.abs(original.getX(i))<=.0171)attr.setX(i,original.getX(i)*value/34);
    }
    attr.needsUpdate=true;
  }
  update();
}
const conversion=new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0),-Math.PI/2);
const inverse=conversion.clone().invert();
const rotateRack=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),-Math.PI/2);
function setPose(obj,[x,y,z,qx,qy,qz,qw],part=false){
  obj.position.set(x,z,-y);
  obj.quaternion.set(qx,qy,qz,qw).premultiply(conversion).multiply(inverse);
  if(part)obj.quaternion.multiply(rotateRack);
}
function setFrame(f){
  for(const [name,p] of Object.entries(f.links)) setPose(links[name],p);
  feet.position.x=links.base_link.position.x;
  for(const [name,p] of Object.entries(f.parts)){
    if(name==='PSU_B')psu.position.z=psuHome+p[0]-.615;
    else setPose(parts[name],p,true);
  }
  const arm=task==='manual'?$('#side').value:'left';
  const gap=links[arm+'_gripper_finger_link1'].position.distanceTo(links[arm+'_gripper_finger_link2'].position)-.0269;
  const mm=v=>Math.round(v*1000)+' mm';
  $('#gap').textContent=mm(gap);
  $('#force').textContent=f.force.toFixed(1)+' N';
  $('#phase').textContent=f.phase;
  $('#contact').textContent=f.contacts.join(', ')||'–';
  $('#stamp').textContent=(f.frame/60).toFixed(2)+' s';
  $('#lock').textContent=!rack.visible||task==='psu'?'–':f.latched?'Eingerastet':f.unlocked?'Offen':'Geschlossen';
  $('#motion').textContent=task==='drive'?'Fahrweg':cube.visible?'Hub':task==='button'?'Taste':'Auszug';
  $('#travel').textContent=mm(task==='psu'?psuHome-psu.position.z:task==='drive'?links.base_link.position.x:cube.visible?cube.position.y-1.23125:task==='button'?
    parts.ReleaseButton.position.x-.645:.615-parts.SSD_A.position.x);
  update();
}
function reset(value){
  picker.value=value;
  const skill=selectedSkill();
  const t=skill?.task||value;
  task=t;
  $('#skill-info').hidden=!skill;
  if(skill){
    const base=picker.querySelector(`option[value="${t}"]`).textContent;
    $('#skill-type').textContent=`Geprüft · ${base}`;
    $('#skill-description').textContent=skill.description;
    $('#skill-goals').textContent=goals(skill);
  }
  $('#size').hidden=t!=='swap'||!!skill;
  if(t==='swap')width(skill?.goal.width_mm??$('#width').value);
  bench.visible=cube.visible=table.visible=t==='cube'||t==='manual';
  rack.visible=!cube.visible&&t!=='drive';
  baseShade.visible=rack.visible;
  rack.rotation.y=t==='psu'?Math.PI/2:-Math.PI/2;
  rack.position.z=t==='psu'?-.143:-.135;
  psu.position.z=psuHome;
  cube.position.set(.615,1.23125,-.25);
  for(const [name,o] of Object.entries(rest)){
    parts[name].visible=rack.visible&&t!=='psu';
    parts[name].position.copy(o.position);
    parts[name].quaternion.copy(o.rotation);
  }
  frames=[];
  playing=false;
  $('#play').disabled=$('#seek').disabled=true;
  $('#seek').value=0;
  $('#result').className='';
  $('#result').textContent='Die Auswertung prüft Kontakt und Endpositionen der Bauteile.';
  setFrame({links:initial,phase:'Bereit',parts:{},contacts:[],force:0,frame:0});
  controls();
}
function view(name){
  mode=name;
  for(const b of all('[data-cam]'))b.classList.toggle('active',name===b.dataset.cam);
  orbit.enabled=name==='orbit'||name==='close';
  camera.fov=orbit.enabled?41:71;
  camera.updateProjectionMatrix();
  if(orbit.enabled){
    const close=mode==='close';
    camera.position.set(...(close?[.12,1.48,-.68]:[-2.08,1.63,-3.48]));
    orbit.target.set(...(close?[.57,1.226,-.209]:[.46,.96,-.13]));
    orbit.update();
  }
  update();
}
function render(){
  requestAnimationFrame(render);
  if(playing){
    const index=Math.floor((performance.now()-startedAt)/50);
    $('#seek').value=Math.min(index,frames.length-1);
    setFrame(frames[Number($('#seek').value)]);
    if(index>=frames.length-1)play(false);
  }
  if(!dirty)return;
  if(!orbit.enabled){
    const head=mode==='head';
    const mount=head?links.torso_link4:links[(task==='manual'?$('#side').value:'left')+'_gripper_link'];
    camera.position.copy(mount.localToWorld(new T.Vector3(...(head?[.14,.476,0]:[.01,.062,0]))));
    camera.up.set(0,1,0).applyQuaternion(mount.quaternion);
    camera.lookAt(mount.localToWorld(new T.Vector3(...(head?[.61,.13,-.2]:[.17,.006,0]))));
  }else camera.up.set(0,1,0);
  scene.overrideMaterial=depth?depthMat:null;
  room.scenery.visible=!depth&&!cloud;
  room.scenery.position.set(camera.position.x,0,camera.position.z);
  feet.visible=!depth;
  baseShade.visible=!depth&&rack.visible;
  if(engine)engine.visible=!depth;
  if(cloud)cloud.visible=!depth;
  renderer.render(scene,camera);
  dirty=false;
}
function play(value){
  playing=value;
  if(value){
    if($('#seek').value===$('#seek').max)$('#seek').value=0;
    startedAt=performance.now()-Number($('#seek').value)*50;
  }
  $('#play').innerHTML=`<i data-lucide="${value?'pause':'play'}"></i>`;
  icons();
}
async function refresh(){
  let state;
  try{
    state=await api('state');
    if(pending)return;
    if((training&&!state.training)||(state.started!==epoch&&state.skill_id&&!skills.has(state.skill_id))){
      await loadSkills();
    }
    training=state.training;
    const live=state.status==='running';
    blocked=live?'':training?'Lernlauf aktiv':state.reserved?'Auftragsplan aktiv':'';
    if(state.started!==epoch){
      epoch=state.started;
      loaded='';
      if(state.task==='swap'&&!state.skill_id)$('#width').value=state.width;
      reset(skills.has(state.skill_id)?state.skill_id:state.task||picker.value);
      if(state.skill_id&&state.task==='swap')width(state.width);
    }
    $('#manual').hidden=!live||state.task!=='manual';
    busy=live;
    controls();
    const label=selectedSkill()?skillName(selectedSkill()):state.skill;
    if(live){
      notice(`PhysX live · ${label}`);
      if(state.frame)setFrame(state.frame);
      else $('#phase').textContent='Isaac Sim startet …';
    }else if(state.status==='error'){
      notice('Fehler beim Versuch · siehe .run/station.log');
    }else if(state.result&&loaded!==epoch){
      const data=await api('trace');
      if(epoch!==state.started||pending||loaded===epoch)return;
      frames=data.frames;
      loaded=epoch;
      $('#play').disabled=$('#seek').disabled=false;
      $('#seek').max=frames.length-1;
      $('#seek').value=frames.length-1;
      setFrame(frames.at(-1));
      const r=state.result;
      $('#result').className=state.status;
      $('#result').textContent=`${r.success?'Bestanden':'Fehlversuch'} · Spitze ${r.peak_newtons.toFixed(1)} N · ${
        task==='psu'?`Auszug ${r.extracted_mm.toFixed(1)} mm`:task==='drive'?`Fahrweg ${r.driven_mm.toFixed(1)} mm`:task==='cube'?`Hub ${r.lift_mm.toFixed(1)} mm`:
        `Taste ${r.press_mm.toFixed(1)} mm`+(task==='swap'?` · Auszug ${r.extracted_mm.toFixed(1)} mm`:'')}`;
      if(r.slide_mm!=null)$('#result').textContent+=` · Schub ${r.slide_mm.toFixed(1)} mm · zweiter Hub ${r.second_lift_mm.toFixed(1)} mm`;
      notice(`${label} · Wiedergabe verfügbar`);
    }
  }catch(e){notice(e.message)}
}
async function command(action){
  if(pending)return;
  pending=true;
  controls();
  try{
    if(skills.has(action))await startSkill(action);
    else await api('run',{task:action,width:Number($('#width').value)});
    play(false);
    notice('');
    if(action==='reset'||action==='stop')reset(picker.value);
  }catch(e){notice(e.message)}
  finally{pending=false;await refresh()}
}
async function showTraining(){
  const data=await api('training');
  const rows=[[data.active,data.phase]];
  for(const [n,h] of data.history.entries()){
    const score=h.trials.filter(t=>t.success).length;
    rows.push([`${h.trials.length===4?'Kontrollgruppe':n?'Kandidat '+n:'Ausgangswert'} · ${score}/${h.trials.length}`,
      `Greiferziel je Finger: ${h.parameters.grip_mm} mm · Hub: ${h.parameters.lift_mm} mm · Rückzug: ${h.parameters.retreat_mm} mm`]);
  }
  if(data.holdout.length)rows.push(['Kontrollgruppe',`${data.holdout.filter(t=>t.success).length}/${data.holdout.length} unbekannte Kombinationen bestanden`]);
  rows.push(['Eigene Skills trainieren','Öffne „Skills“ für neue Bewegungen mit Qwen4 und PhysX. Diese Ansicht zeigt den separaten SSD-Benchmark von make train.']);
  $('#details').replaceChildren();
  for(const [title,text] of rows){
    const item=document.createElement('article');
    item.textContent=title;
    const small=document.createElement('small');
    small.textContent=text;
    item.append(small);
    $('#details').append(item);
  }
  $('#train').showModal();
}
function align(){
  if(!cloud)return;
  cloud.scale.setScalar(Number($('#scale').value));
  cloud.rotation.y=Number($('#turn').value)*Math.PI/180;
  cloud.position.y=Number($('#height').value);
  update();
}
async function splat(options){
  $('#splats').close();
  notice('Gaussians werden geladen …');
  try{
    const {SparkRenderer,SplatMesh}=await import('./vendor/dist/spark.module.min.js');
    if(!engine){
      engine=new SparkRenderer({renderer,onDirty:update});
      scene.add(engine);
    }
    const next=new SplatMesh(options);
    await next.initialized;
    if(cloud){scene.remove(cloud);cloud.dispose()}
    cloud=next;
    scene.add(cloud);
    align();
    notice('');
  }catch(e){notice('Splat konnte nicht geladen werden: '+e.message)}
}
$('#sample').onclick=()=>splat({url:'/models/aisle.splat'});
$('#scan').onchange=async e=>{
  const file=e.target.files[0];
  if(file)await splat({fileBytes:new Uint8Array(await file.arrayBuffer()),fileName:file.name});
};
for(const slider of all('#splats input[type=range]')) slider.oninput=align;
$('#off').onclick=()=>{
  if(cloud){scene.remove(cloud);cloud.dispose();cloud=null}
  $('#splats').close();update();
};
$('#training').onclick=showTraining;
$('#workshop').onclick=()=>location.href='/skills.html';
$('#background').onclick=()=>$('#splats').showModal();
$('#panorama').value=room.name;
$('#panorama').onchange=async e=>{
  try{
    await room.load(e.target.value);
    localStorage.setItem('panorama',e.target.value);
    $('#off').click();
  }catch{notice('Panorama konnte nicht geladen werden.')}
};
for(const b of all('.dialog-head button'))b.onclick=()=>b.closest('dialog').close();
$('#back').onclick=()=>location.href='/';
$('#lab').onclick=()=>view('orbit');
for(const b of all('[data-cam]'))b.onclick=()=>view(b.dataset.cam);
$('#depth').onclick=()=>{
  depth=!depth;
  $('#depth').textContent=depth?'Tiefe · 0–2 m':'RGB';
  update();
};
$('#width').oninput=e=>width(e.target.value);
$('#jaw').oninput=e=>$('#opening').textContent=e.target.value+' mm';
$('#move').onclick=async()=>{
  const target={arm:$('#side').value,gap:Number($('#jaw').value)};
  for(const axis of ['x','y','z']){
    const input=$('#'+axis);
    if(!input.reportValidity())return;
    target[axis]=Number(input.value);
  }
  try{
    await api('target',target);
    $('#result').textContent=`${$('#side').selectedOptions[0].text}: Ziel übernommen.`;
  }catch(e){$('#result').textContent=e.message}
};
$('#run').onclick=()=>command(busy?'stop':picker.value);
$('#reset').onclick=()=>command('reset');
picker.onchange=()=>{loaded=epoch;notice('');play(false);reset(picker.value)};
$('#seek').oninput=e=>{play(false);setFrame(frames[Number(e.target.value)])};
$('#play').onclick=()=>play(!playing);
const requested=new URLSearchParams(location.search).get('task');
view('orbit');
notice('');
icons();
render();
await loadSkills().catch(e=>notice(e.message));
window.addEventListener('focus',()=>loadSkills().catch(e=>notice(e.message)));
await refresh();
if(requested&&!busy&&requested!==picker.value&&[...picker.options].some(o=>o.value===requested)){
  picker.value=requested;
  picker.onchange();
}
async function poll(){await refresh();setTimeout(poll,busy?100:1000)}
poll();
