"""Single-flight Qwen4 -> PhysX experiments. Only validated recipes are executable."""

import asyncio
import json
import re
import time
from contextlib import asynccontextmanager
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from robowire.strata import command
from robowire.train import MODEL, ROOT, RUN, environment, store, worker
from robowire.trajectory import PARAMS, SKILLS, compile_recipe, program

STATUS = RUN/"workshop.json"
ENDPOINT = "http://127.0.0.1:8788/v1"


class Design(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid")
    name: str = Field(min_length=3,max_length=48,pattern=r"^[\p{L}\p{N} _-]+$")
    description: str = Field(min_length=5,max_length=400)
    task: Literal["cube","psu","swap"]
    y_mm: int = Field(default=160,ge=130,le=355)
    lift_mm: int = Field(default=75,ge=40,le=105)
    stroke_mm: int = Field(default=110,ge=75,le=140)
    width_mm: int = Field(default=26,ge=22,le=38)
    push_mm: int = Field(default=0,ge=0,le=50)

    def goal(self):
        fields = {"cube":["y_mm","lift_mm"],"psu":["stroke_mm"],"swap":["width_mm"]}
        goal = {k:getattr(self,k) for k in fields[self.task]}
        if self.task=="cube" and self.push_mm:
            if self.push_mm<15 or self.y_mm+self.push_mm>350:
                raise ValueError("Für den Schiebetest: 15–50 mm und Ziel Y + Schub höchstens 350 mm.")
            goal["push_mm"] = self.push_mm
        return goal


def library():
    skills = (json.loads(path.read_text()) for path in SKILLS.glob("custom_*.json"))
    return sorted((s for s in skills if s.get("status")=="passed"),key=lambda s:s["finished"],reverse=True)


def instruction(d):
    text = ("Design a PhysX robot skill. Respond with ONLY JSON, no markdown or Python. "
            f"Task: {d.task}. User preference: {d.description}. Mandatory metric: {d.goal()}. ")
    if d.task=="swap":
        return text+("Tune a two-finger SSD swap. Return an object of integer mm within "
                     f"{PARAMS}. Choose gap_mm > 20 for approach, grip_mm for holding "
                     "(HALF gap each, compress narrowest grip by 2-4mm per side; widths "
                     f"{d.width_mm},24,34 mm). Tray is 137 mm long, needs clearance on "
                     "retreat and lift of about 10 mm for its rails.")
    text += ("Plan a new motion as an array of 4 to 24 waypoints. Each is EXACTLY "
             "[x_mm,y_mm,z_offset_mm,full_opening_mm,frames] of 5 integers. Bounds: "
             "[465..650,120..375,0..145,4..96,15..100], total <=1250 frames. "
             "Start at X480 Y250. Front-facing parallel gripper. Use ~55 frames per "
             "large motion, 24 per gripper action. Always wait to close until centred. "
             "Open by at least 15mm more than object width. Closing target should be "
             "8 to 12mm LESS than width for friction. Peak contact must stay <=65 N. ")
    if d.task=="cube":
        text += ("Cube 48 mm wide at X615 Y250. Start with a pause to open the "
                 "gripper. Approach and grasp at z_offset 7 (palm/table clearance). "
                 f"Lift to Z offset {d.lift_mm+17} mm (absolute offset, not a delta). Carry to X550 "
                 "and specified y_mm. Lower to z_offset 11 and let go in place. "
                 "Open completely to 88 before moving. End with the jaws open at the target; "
                 "never retreat diagonally through the cube.")
        if d.push_mm:
            y = d.y_mm+d.push_mm
            text += (f" After the first placement, wait for release. Then slide the cube on "
                     f"the table from Y{d.y_mm} to Y{y} with the right finger. X stays 550. "
                     f"Keep the 88mm opening and Z7. With a 48mm cube the palm must move "
                     f"20mm further than the cube: push to palm Y{y+20} then center open "
                     f"gripper at Y{y}. Re-grasp, lift to Z offset {d.lift_mm+17}, carry back to Y{d.y_mm}, "
                     "lower, release again. Do not skip any phase. Use about 18 waypoints.")
        return text
    return text+("PSU handle 40 mm wide at X615 Y250 Z0. First wait 72 frames at "
                 "X480 Y250 Z0 while opening. Stay at Y250 Z0 throughout. Pull toward "
                 "lower X by stroke_mm + 7 mm. Reinsert to X615 then release and retreat. "
                 "Use 70 frames for each translation.")


def parse_proposal(content,d):
    result = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$","",content.strip()))
    if isinstance(result,dict) and d.task!="swap":
        arrays = [v for v in result.values() if isinstance(v,list)]
        if len(arrays)==1:
            result = arrays[0]
    params = compile_recipe(d.task,result)
    if d.task=="cube" and max(row[2] for row in result)<d.lift_mm+7:
        raise ValueError(f"Height too low: use Z offset {d.lift_mm+17} on all lift and carry rows.")
    return result,params


@asynccontextmanager
async def process(cmd,log,env=None):
    with (RUN/log).open("w") as stream:
        proc = await asyncio.create_subprocess_exec(*cmd,cwd=ROOT,env=env,stdout=stream,
                                                     stderr=asyncio.subprocess.STDOUT)
        try:
            yield proc
        finally:
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(),12)
                except TimeoutError:
                    proc.kill()
                    await proc.wait()


async def propose(design,history):
    prompt = instruction(design)
    if history:
        prompt += "\nPrevious unsuccessful trials. Correct the motion:\n"+json.dumps(history,ensure_ascii=False)
        if design.task!="swap":
            prompt += "\nReturn ONLY the new waypoint array [[x,y,z,opening,frames],...]. No trial metadata."
    async with httpx.AsyncClient(trust_env=False,timeout=100) as client:
        try:
            await client.get(ENDPOINT+"/models",timeout=1)
        except httpx.ConnectError:
            pass
        else:
            raise RuntimeError("Port 8788 ist belegt. Bitte den anderen Strata-Lauf beenden.")
        async with process(command(RUN/"workshop-qwen.json"),"workshop-qwen.log") as proc:
            async with asyncio.timeout(240):
                while True:
                    if proc.returncode is not None:
                        raise RuntimeError("Strata konnte nicht starten. Siehe .run/workshop-qwen.log.")
                    try:
                        if (await client.get(ENDPOINT+"/models",timeout=1)).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(.5)
            for attempt in range(3):
                response = await client.post(ENDPOINT+"/chat/completions",json={
                    "model":MODEL,"messages":[{"role":"user","content":prompt}],
                    "temperature":.2+.15*attempt,"max_tokens":1200,"reasoning_effort":"none"})
                content = response.raise_for_status().json()["choices"][0]["message"]["content"]
                try:
                    result,params = parse_proposal(content,design)
                    if any(h["recipe"]==result for h in history):
                        raise ValueError("Do not repeat a failed proposal")
                    await asyncio.to_thread(program,design.task,0,**params)
                    return result
                except (TypeError,ValueError) as e:
                    reason = str(e)
                    prompt += f"\nRetry with only JSON. Fix: {reason}"
            raise RuntimeError(f"Kein gültiger Qwen4-Entwurf: {reason}")


async def test_recipe(skill,control=False):
    if skill["task"]=="swap":
        widths = list(dict.fromkeys([skill["goal"]["width_mm"],24,34]))
        args = ["--widths","26,32","--shifts=-3,3"] if control else ["--widths",",".join(map(str,widths))]
        count = 4 if control else len(widths)
    else:
        args,count = (["--shifts=-2,2"],2) if control else ([],1)
    path = RUN/"workshop-trials.json"
    cmd = worker(skill["task"],path,[*args,"--skill",json.dumps(skill)])
    async with process(cmd,"workshop-physx.log",environment()) as proc:
        if await asyncio.wait_for(proc.wait(),180):
            raise RuntimeError("PhysX-Versuch abgebrochen. Siehe .run/workshop-physx.log.")
    data = json.loads(path.read_text())
    if data["task"]!=skill["task"] or data["skill"]!=skill["name"] or len(data["trials"])!=count:
        raise RuntimeError("Unvollständige Messreihe.")
    for trial in data["trials"]:
        final = trial.pop("final")
        if "Cube" in final:
            trial["cube_xyz_mm"] = [round(x*1000) for x in final["Cube"][:3]]
    return data["trials"]


class Workshop:
    def __init__(self):
        self.job = None
        self.state = {}

    @property
    def busy(self):
        return self.job is not None and not self.job.done()

    def restore(self):
        if STATUS.exists():
            self.state = json.loads(STATUS.read_text())
            if self.state["status"]=="running":
                self.update("Unterbrochen durch Neustart","stopped")

    def update(self,phase,status="running"):
        self.state.update(phase=phase,status=status)
        store(STATUS,self.state)

    def start(self,design):
        if self.busy:
            raise HTTPException(409,"Ein Lernlauf ist bereits aktiv.")
        if not (ROOT/".venv-isaac/bin/python").exists():
            raise HTTPException(503,"Isaac Sim fehlt.")
        versions = [s["version"] for s in library() if s["name"].casefold()==design.name.casefold()]
        self.state = dict(id=uuid4().hex,name=design.name,version=max(versions,default=0)+1,
                          description=design.description,task=design.task,goal=design.goal(),model=MODEL,
                          started=time.time(),history=[])
        self.update("Lernlauf startet")
        self.job = asyncio.create_task(self.train(design))

    async def cancel(self):
        if self.busy:
            self.job.cancel()
            await asyncio.gather(self.job,return_exceptions=True)
            self.update("Abgebrochen","stopped")

    async def train(self,d):
        history = self.state["history"]
        try:
            for i in range(3):
                self.update(f"Qwen4 entwirft Versuch {i+1} von 3")
                recipe = await propose(d,history)
                skill = dict(task=d.task,goal=d.goal(),name=d.name,recipe=recipe)
                row = dict(recipe=recipe,trials=[])
                history.append(row)
                self.update("PhysX prüft die Bewegung")
                row["trials"] = await test_recipe(skill)
                if not all(t["success"] for t in row["trials"]):
                    continue
                self.update("PhysX prüft die Kontrollgruppe")
                row["control"] = await test_recipe(skill,True)
                if all(t["success"] for t in row["control"]):
                    self.state.update(recipe=recipe,finished=time.time())
                    verified = dict(self.state,phase="Geprüft und gespeichert",status="passed")
                    store(SKILLS/f"custom_{self.state['id']}.json",verified)
                    self.update(verified["phase"],"passed")
                    return
                # Once disclosed to the model, control cases are no longer independent.
                break
            self.update("Prüfung nicht bestanden · nichts veröffentlicht","failed")
        except (TimeoutError,httpx.TimeoutException):
            self.update("Zeitlimit beim lokalen Modell oder Simulator erreicht.","error")
        except Exception as e:
            self.update(f"Lernlauf gestoppt: {e}","error")


workshop = Workshop()
