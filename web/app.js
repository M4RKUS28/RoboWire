import {createView} from './view.js';
import {catalog,goals,skillName,startSkill} from './skill-picker.js';

const $=s=>document.querySelector(s);
const all=s=>document.querySelectorAll(s);
let layout,view,state,waiting=false,last=0,rack,labels=true;
const messages=$('#messages');
const icons=()=>lucide.createIcons();
const time=()=>new Date().toTimeString().slice(0,8);
function message(text, role='robot', stamp=time()){
  const box=document.createElement('div');
  box.className=`message ${role}`;
  if(role!=='user'){
    box.innerHTML='<div class="message-title"><i data-lucide="bot"></i>R1 <small></small></div>';
    box.querySelector('small').textContent=stamp.slice(0,5);
  }
  const p=document.createElement('p');
  p.textContent=text;
  box.append(p);
  messages.append(box);
  icons();
  messages.scrollTop=messages.scrollHeight;
}
function hello(){
  messages.replaceChildren();
  message('Was soll ich erledigen? Du kannst mehrere Schritte verbinden, zum Beispiel: „Prüfe Reihe B, erstelle einen Bericht und fahre zum Dock.“');
}
const split=$('#split'),main=$('main'),mobile=matchMedia('(max-width:800px)');
function resize(value){
  const vertical=!mobile.matches;
  const key=vertical?'chat-width':'scene-height';
  const span=vertical?main.clientWidth:window.innerHeight;
  const min=vertical?320:210,max=Math.max(min,span-(vertical?390:340));
  const fallback=vertical?Math.min(430,Math.max(346,span*.28)):span*.43;
  const size=Math.round(Math.max(min,Math.min(max,value??(Number(localStorage.getItem(key))||fallback))));
  main.style.setProperty('--'+key,size+'px');
  if(value!=null)localStorage.setItem(key,size);
  split.setAttribute('aria-orientation',vertical?'vertical':'horizontal');
  for(const [k,v] of Object.entries({min,max,now:size}))split.setAttribute('aria-value'+k,v);
}
split.onpointerdown=e=>{
  split.setPointerCapture(e.pointerId);
  document.body.classList.add('dragging');
};
split.onpointermove=e=>{
  if(split.hasPointerCapture(e.pointerId)){
    const rect=main.getBoundingClientRect();
    resize(mobile.matches?e.clientY-rect.top:rect.right-e.clientX);
  }
};
split.onlostpointercapture=()=>document.body.classList.remove('dragging');
split.ondblclick=()=>{localStorage.removeItem(mobile.matches?'scene-height':'chat-width');resize()};
split.onkeydown=e=>{
  const delta={ArrowLeft:24,ArrowRight:-24,ArrowDown:24,ArrowUp:-24}[e.key];
  if(delta){e.preventDefault();resize(+split.getAttribute('aria-valuenow')+delta)}
  if(e.key==='Enter')split.ondblclick();
};
window.addEventListener('resize',()=>resize());
resize();
function progress(next){
  const plan=next.plan||[],box=$('#sequence');
  box.hidden=plan.length<2;
  box.classList.toggle('live',!!next.running);
  if(box.hidden)return;
  const active=plan.findIndex(s=>s.status==='running');
  const done=plan.filter(s=>['done','skipped'].includes(s.status)).length;
  $('#sequence summary').textContent=active>=0?`${active+1}/${plan.length} · ${plan[active].label}`:
    `Auftragsplan · ${done}/${plan.length} abgeschlossen`;
  const list=$('#sequence ol');
  list.replaceChildren();
  const states={running:'Aktiv',queued:'Geplant',done:'Erledigt',skipped:'Übersprungen',stopped:'Gestoppt',failed:'Fehler'};
  for(const item of plan){
    const li=document.createElement('li');
    li.className=item.status;
    li.textContent=item.label+' · '+states[item.status];
    list.append(li);
  }
}
function connected(ok){
  $('.system').classList.toggle('offline',!ok);
  $('#health').textContent=ok?'System online':'Verbindung getrennt';
}
function update(next){
  if(!state || state.paused!==next.paused){
    $('#pause').innerHTML=`<i data-lucide="${next.paused?'play':'pause'}"></i>`;
    $('#pause').title=next.paused?'Fortsetzen':'Pausieren';
    icons();
  }
  if(state&&state.chat_start!==next.chat_start){hello();last=next.chat_start}
  if(!state||state.plan?.map(s=>s.status+s.label).join()!==next.plan?.map(s=>s.status+s.label).join())progress(next);
  state=next;
  connected(true);
  $('#phase').textContent=state.paused?'Pausiert':waiting?'Plane …':state.phase;
  $('#backend').textContent=state.isaac?'ISAAC SIM':'KINEMATIK';
  $('#battery').textContent=state.battery+' %';
  $('#clock').textContent=new Date(state.elapsed*1000).toISOString().slice(11,19);
  $('#speed').textContent=state.speed+'×';
  $('#stop').disabled=!state.running&&!waiting;
  $('#pause').disabled=!!state.lab_running;
  $('#clear').disabled=waiting||!state;
  $('#pick-skill').disabled=waiting||state.running||state.paused;
  $('#replace').hidden=!state.confirmed.includes('B04');
  for(const event of state.events){
    if(event.id<=Math.max(last,state.chat_start||0))continue;
    last=event.id;
    message(event.message,event.role,event.time);
    if(event.source)$('#model').textContent=event.source;
  }
  for(const btn of all('[data-task],form button,#inspect'))btn.disabled=waiting||state.running||state.paused;
  view?.update(state);
}
async function refresh(){
  try{
    const response=await fetch('/api/state');
    if(!response.ok)throw Error();
    update(await response.json());
  }catch{connected(false)}
  setTimeout(refresh,state?.running?140:600);
}
async function post(action,text){
  const response=await fetch(`/api/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});
  const value=await response.json();
  if(!response.ok)throw Error(value.detail);
  update(value);
  if(value.experiment)location.href='/lab.html';
}
async function submit(text){
  if(!state||state.running||waiting||!text.trim())return;
  waiting=true;
  update(state);
  $('#phase').textContent='Plane …';
  try{
    await post('task',text.trim());
    $('textarea').value='';
    $('#closeRack').click();
  }catch(err){message(err.message,'error')}
  finally{waiting=false;update(state)}
}
$('form').onsubmit=e=>{e.preventDefault();submit($('textarea').value)};
$('textarea').onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();$('form').requestSubmit()}
};
for(const b of all('[data-task]')) b.onclick=()=>submit(b.dataset.task);
for(const b of all('[data-action]')) b.onclick=()=>post('control',b.dataset.action).catch(e=>message(e.message,'error'));
$('#clear').onclick=async()=>{
  try{
    await post('control','new_chat');
    hello();$('textarea').value='';$('textarea').focus();
  }catch(e){message(e.message,'error')}
};
$('#laboratory').onclick=()=>location.href='/lab.html';
$('#inspect').onclick=()=>submit('Prüfe Rack '+rack);
function select(name){
  rack=name;
  $('#rack').hidden=!rack;
  $('#rack strong').textContent=`Rack ${rack}`;
}
const dialog=$('dialog');
function show(title,rows){
  $('.dialog-head h2').textContent=title;
  $('#details').replaceChildren();
  for(const [name,description] of rows){
    const item=document.createElement('article');
    const info=document.createElement('small');
    item.textContent=name;
    info.textContent=description;
    item.append(info);
    $('#details').append(item);
  }
  dialog.showModal();
}
$('.dialog-head button').onclick=()=>dialog.close();
$('#pick-skill').onclick=async()=>{
  try{
    const skills=await catalog();
    show('Skill im Greiflabor starten',skills.length?skills.map(s=>[skillName(s),goals(s)]):
      [['Noch keine geprüften Skills','Erstelle und trainiere einen Skill in der Werkstatt.']]);
    skills.forEach((s,i)=>{
      const row=$('#details').children[i];
      const button=document.createElement('button');
      button.className='launch-skill';
      button.textContent='Skill starten';
      button.onclick=async()=>{
        for(const b of all('.launch-skill'))b.disabled=true;
        try{await startSkill(s.id);location.href='/lab.html'}
        catch(e){dialog.close();message(e.message,'error')}
      };
      row.append(button);
    });
  }catch(e){message(e.message,'error')}
};
dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
$('[data-tab=simulation]').onclick=()=>$('#home').click();
$('[data-tab=skills]').onclick=()=>location.href='/skills.html';
$('#settings').insertAdjacentHTML('beforebegin','<button class="icon" id="help" title="Beispielaufträge"><i data-lucide="circle-help"></i></button>');
$('#help').onclick=()=>show('Beispielaufträge',[
  ['Greiflabor · B04','„SSD an B04 tauschen“, „Taster drücken“ oder „Würfel greifen“ öffnet einen separaten PhysX-Versuch.'],
  ['Antrieb und Netzteil','„Prüfe den Radantrieb“ oder „Prüfe die Netzteilschiene an B04“.'],
  ['Inspektion · '+layout.skill,'Rack-ID, Temperatur, Lüfter und Netzteile. '+layout.score+' von '+layout.scenarios+' synthetischen Tests bestanden.'],
  ['Temperaturmessung','„Wie warm ist Rack C02?“'],
  ['Lüftertausch · Skript','„Tausche den Lüfter an B04“ – nach bestätigtem Fehler. Kein PhysX-Griff.'],
  ['Navigation','„Fahre zu A06“ – über die markierten Servicegänge.'],
  ['Laden','„Fahre zur Ladestation“ – am Dock lädt R1 automatisch.']
]);
$('[data-tab=log]').onclick=()=>show('Protokoll',state.events.length?state.events.slice().reverse().map(
  e=>[e.message,[e.time,e.role==='robot'?'R1':'Du',e.source,e.skill,e.backend,
    e.readings?.physx && `PhysX: ${e.readings.physx}`].filter(Boolean).join(' · ')]
):[['Noch keine Aufträge','Hier erscheinen Aufträge und Messwerte der aktuellen Sitzung.']]);
$('#settings').onclick=()=>{
  show('Einstellungen',[
    ['Simulation',state.isaac?'Isaac Sim · Pose synchronisiert':'Lokale Kinematik · Isaac Sim nicht verbunden'],
    ['Kamera','Ziehen zum Drehen, Rechtsklick zum Verschieben, Mausrad zum Zoomen. Rack anklicken, um es zu prüfen.']
  ]);
  const label=document.createElement('label');
  label.innerHTML='<input type="checkbox"> Roboterbeschriftung anzeigen';
  label.firstChild.checked=labels;
  label.firstChild.onchange=e=>{labels=e.target.checked;view?.labels(labels)};
  $('#details').append(label);
  const room=document.createElement('label');
  room.innerHTML='Panorama und Licht <select><option value="cage">Serverhalle</option><option value="network">Netzwerkgang</option></select><small>HDRIs von 3dskillup.art · CC BY 4.0 · angepasst</small>';
  room.querySelector('select').value=localStorage.getItem('panorama')||'cage';
  room.querySelector('select').onchange=e=>view?.panorama(e.target.value);
  $('#details').append(room);
};
hello();
refresh();
layout=await (await fetch('/api/layout')).json();
try{
  view=await createView(layout,select);
  if(state)view.update(state);
}catch(e){
  console.error(e);
  $('#loading').textContent='Szene nicht verfügbar. Bitte WebGL 2 prüfen.';
}
