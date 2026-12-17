const $=s=>document.querySelector(s);
const templates={
  cube:['Prüfablage','Hebe den Würfel vorsichtig an und lege ihn auf der Prüfposition ab. Öffne den Greifer vor dem Rückzug.',
    'Ziel X = 550 mm. PhysX prüft Hub, Kontakt und Ablage innerhalb von 16 mm. Kontrolle mit ±2 mm Startversatz.',
    [['y_mm','Ziel Y',130,355,165],['lift_mm','Mindesthub',40,105,75],['push_mm','Schub',0,50,0]]],
  psu:['Schienentest','Ziehe das Netzteil kontrolliert heraus und schiebe es wieder vollständig zurück.',
    'Netzteil B muss nach dem Loslassen wieder sitzen. Kontrolle mit zwei weiteren Massen.',
    [['stroke_mm','Mindestauszug',75,140,115]]],
  swap:['SSD Präzisionsgriff','Greife beide Einschübe zuverlässig und tausche die SSD bei unterschiedlichen Griffbreiten.',
    'Ablage, Austausch und Verriegelung müssen gelingen. Weitere Tests mit 24 und 34 mm, danach vier Kontrollfälle.',
    [['width_mm','Griffbreite',22,38,26]]]
};
let current={},last='',timer;
function element(tag,text,parent){
  const el=document.createElement(tag);
  el.textContent=text;
  parent.append(el);
  return el;
}
function preset(item){
  const t=templates[$('#task').value];
  $('#name').value=item?.name??t[0];
  $('#description').value=item?.description??t[1];
  $('#criteria').textContent=t[2]+' Kraftgrenze: 65 N.'+($('#task').value==='cube'?
    ' Optional: Schub 15–50 mm nach links, erneut greifen und zur Zielposition zurücklegen. 0 = nur ablegen.':'');
  $('#metrics').replaceChildren();
  for(const [field,title,min,max,value] of t[3]){
    const label=element('label',title+' (mm)',$('#metrics'));
    const input=element('input','',label);
    Object.assign(input,{type:'number',name:field,min,max,required:true,value:item?.goal[field]??value});
  }
}
function error(text){
  $('#error').hidden=false;
  $('#error').textContent=text;
  clearTimeout(timer);
  timer=setTimeout(()=>$('#error').hidden=true,6500);
}
async function api(path='',body){
  const response=await fetch('/api/workshop'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const value=await response.json();
  if(!response.ok)throw Error(value.detail?.[0]?.msg||value.detail);
  return value;
}
function evidence(container,history){
  for(const [i,h] of history.entries()){
    const row=element('article','',container);
    const trials=h.trials.concat(h.control||[]);
    const passed=trials.filter(t=>t.success).length;
    element('b',`Versuch ${i+1} · ${trials.length?`${passed}/${trials.length} bestanden`:'läuft'}`,row);
    for(const [k,t] of trials.entries()){
      const metric=t.cube_xyz_mm?`Hub ${t.lift_mm.toFixed(1)} mm · Y ${t.cube_xyz_mm[1]} mm`:
        `Auszug ${t.extracted_mm.toFixed(1)} mm`;
      element('p',`${k<h.trials.length?'Test':'Kontrolle'} ${t.success?'✓':'×'} · ${metric} · ${t.peak_newtons.toFixed(1)} N`,row);
      if(t.slide_mm!=null)element('p',`Schub ${t.slide_mm.toFixed(1)} mm · zweiter Hub ${t.second_lift_mm>=40?'≥ 40 mm':'unter 40 mm'}`,row);
      if(!t.success&&t.cube_xyz_mm){
        element('p',`Endposition X/Y/Z: ${t.cube_xyz_mm.join(' / ')} mm`,row);
        const reasons={0:'Erste Ablage oder Hub nicht bestätigt',1:'Seitenschub nicht bestätigt',
          2:'Erneutes Anheben nicht bestätigt',3:'Zweite Ablage nicht bestätigt',4:'Endpose oder Schub außerhalb der Toleranz'};
        if(t.push_phase!=null)element('p',reasons[t.push_phase]||'Würfel beim Verschieben außerhalb des Messbereichs',row);
      }
      if(t.peak_newtons>65)element('p','Kontaktkraft über der Grenze von 65 N',row);
    }
    const details=element('details','',row);
    const moves=Array.isArray(h.recipe);
    element('summary',moves?'Wegpunkte anzeigen':'Greifparameter anzeigen',details);
    element('pre',moves?'X, Y, ΔZ, Öffnung (mm), Frames\n'+h.recipe.map(r=>r.join(', ')).join('\n'):
      JSON.stringify(h.recipe,null,2),details);
  }
}
function render(data){
  const key=JSON.stringify(data);
  if(key===last)return;
  last=key;
  current=data;
  const {run,busy,skills,occupied}=data;
  if(busy&&run.goal&&$('#name').value!==run.name){
    $('#task').value=run.task;
    preset(run);
  }
  $('#health').textContent=busy?'Training aktiv':occupied?'Simulation aktiv':'Lokal';
  $('#design fieldset').disabled=busy;
  $('#submit').disabled=busy||occupied;
  $('#hint').textContent=occupied?'Bitte den laufenden Auftrag zuerst abschließen.':busy?
    'Du kannst diese Seite verlassen. Der Lauf geht lokal weiter.':'Nutzen zwei Skills denselben Namen, wird eine neue Version gespeichert. Der Lauf belegt das Greiflabor für einige Minuten.';
  $('#cancel').hidden=!busy;
  $('#title').textContent=run.name?`${run.name} · v${run.version}`:'Noch kein Lernlauf';
  $('#phase').textContent=run.phase||'Starte mit einem messbaren Ziel. Maximal drei Entwürfe pro Lauf.';
  const index=run.status==='passed'?4:run.phase?.includes('Kontroll')?2:run.phase?.includes('PhysX')?1:0;
  $('#track').querySelectorAll('span').forEach((s,i)=>{
    s.className=i<index?'done':i===index?(busy?'now':run.status?'failed':''):'';
  });
  $('#attempts').replaceChildren();
  if(run.goal)element('p',templates[run.task][3].filter(([field])=>run.goal[field]!=null)
    .map(([field,label])=>`${label}: ${run.goal[field]} mm`).join(' · '),$('#attempts'));
  evidence($('#attempts'),run.history||[]);
  if(!busy&&run.goal){
    const edit=element('button','Lauf als Vorlage verwenden',$('#attempts'));
    edit.onclick=()=>{$('#task').value=run.task;preset(run);$('#description').focus()};
  }
  $('#count').textContent=skills.length;
  $('#library').replaceChildren();
  if(!skills.length)element('p','Nach bestandener Kontrolle kannst du deinen Skill hier oder im Chat starten.',$('#library'));
  for(const item of skills){
    const box=element('article','',$('#library'));
    element('b',`${item.name} · v${item.version}`,box);
    element('p',item.description,box);
    element('p',`Chat: Skill: ${item.name} · startet die neueste Version`,box);
    const details=element('details','',box);
    element('summary','Messwerte und Plan',details);
    evidence(details,item.history);
    const actions=element('div','',box);
    actions.className='actions';
    const edit=element('button','Als Vorlage',actions);
    edit.disabled=busy;
    edit.onclick=()=>{$('#task').value=item.task;preset(item);$('#name').focus()};
    const go=element('button','Ausführen',actions);
    go.className='run';
    go.disabled=busy||occupied;
    go.onclick=async()=>{
      go.disabled=true;
      try{await api('/run',{text:item.id});location.href='/lab.html'}
      catch(e){error(e.message);go.disabled=false}
    };
  }
}
async function poll(){
  try{render(await api())}catch(e){error(e.message)}
  setTimeout(poll,current.busy?1200:3200);
}
$('#task').onchange=()=>preset();
$('#design').onsubmit=async e=>{
  e.preventDefault();
  const data={name:$('#name').value,description:$('#description').value,task:$('#task').value};
  for(const el of document.querySelectorAll('#metrics input'))data[el.name]=Number(el.value);
  $('#submit').disabled=true;
  try{render(await api('',data));$('#progress').scrollIntoView({block:'nearest',behavior:'smooth'})}
  catch(e){error(e.message);$('#submit').disabled=false}
};
$('#cancel').onclick=async()=>{
  $('#cancel').disabled=true;
  try{render(await api('/cancel',{text:current.run.id}))}catch(e){error(e.message)}
  finally{$('#cancel').disabled=false}
};
for(const b of document.querySelectorAll('[data-url]'))b.onclick=()=>location.href=b.dataset.url;
lucide.createIcons();
preset();
poll();
