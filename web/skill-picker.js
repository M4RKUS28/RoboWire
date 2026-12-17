const fields={y_mm:'Ziel Y',lift_mm:'Mindesthub',push_mm:'Schub',stroke_mm:'Mindestauszug',width_mm:'Griffbreite'};

export async function catalog(){
  const response=await fetch('/api/lab/skills',{cache:'no-store'});
  if(!response.ok)throw Error('Skill-Liste nicht verfügbar.');
  return response.json();
}

export function skillName(skill){
  return `${skill.name} · v${skill.version}`;
}

export function goals(skill){
  return Object.entries(skill.goal).map(([key,value])=>`${fields[key]} ${value} mm`).join(' · ');
}

export async function startSkill(id){
  const response=await fetch('/api/workshop/run',{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:id})
  });
  if(!response.ok)throw Error((await response.json()).detail);
}
