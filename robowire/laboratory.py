"""One locally owned, isolated PhysX worker per service experiment."""

import json
import subprocess
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from scipy.spatial.transform import Rotation

from robowire.motion import Arm, forward
from robowire.train import RUN, ROOT, environment, store, worker
from robowire.trajectory import active, program, SKILLS
from robowire.workshop import library, workshop

router = APIRouter(prefix="/api/lab")
output = RUN/"service.json"
live = RUN/"live.json"


class Experiment(BaseModel):
    task: str = Field(pattern="^(cube|button|swap|drive|manual|psu|stop|reset)$")
    width: int = Field(default=34, ge=22, le=38)


class Lab:
    reserved = False

    def __init__(self):
        self.proc = None
        self.started = 0
        self.task,self.width = None,34
        self.skill = None
        self.skill_id = None
        self.status = "idle"
        self.summary = None

    def fresh(self,file):
        return file.exists() and file.stat().st_mtime_ns>=self.started

    def restore(self):
        """Keep the last completed recording available after restarting Kit."""
        if not output.exists() or not live.exists() or output.stat().st_mtime_ns<live.stat().st_mtime_ns:
            return
        marker = RUN/"lab-reset"
        if marker.exists() and marker.stat().st_mtime_ns>=output.stat().st_mtime_ns:
            return
        report = json.loads(output.read_text())
        self.task = report["task"]
        self.skill = report["skill"]
        self.skill_id = report.get("skill_id")
        # Older recordings only stored the name. Never guess between versions.
        if not self.skill_id and self.skill!=self.task:
            matches = [s for s in library() if s["name"]==self.skill and s["task"]==self.task]
            if len(matches)==1:
                self.skill_id = matches[0]["id"]
        self.summary = report["trials"][0]
        self.width = self.summary["width_mm"]
        self.started = live.stat().st_mtime_ns
        self.status = "passed" if self.summary["success"] else "failed"

    def poll(self):
        if not self.proc:
            return
        if self.proc.poll() is None:
            if time.time_ns()-self.started>(600 if self.task=="manual" else 180)*10**9:
                self.stop()
                self.status = "error"
            return
        if self.proc.returncode or not self.fresh(output):
            self.status = "error"
        else:
            report = json.loads(output.read_text())
            self.summary = report["trials"][0]
            self.status = "passed" if self.summary["success"] else "failed"
            with (RUN/"trials.jsonl").open("a") as log:
                log.write(json.dumps(dict(start=self.started,task=self.task,
                                          skill=report["skill"],skill_id=self.skill_id,result=self.summary))+"\n")
        self.proc = None

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.__init__()

    def start_skill(self,s):
        self.start(s["task"],s["goal"].get("width_mm",34),s)

    def start(self,task,width,skill=None):
        if workshop.busy:
            raise HTTPException(409,"Lernlauf aktiv. Bitte in der Skill-Werkstatt abschließen.")
        if self.proc:
            raise HTTPException(409,"Versuch läuft bereits.")
        if not (ROOT/".venv-isaac/bin/python").exists():
            raise HTTPException(503,"Isaac Sim fehlt.")
        self.__init__()
        self.task,self.started,self.status,self.width = task,time.time_ns(),"running",width
        options = ["--trace","--live","--widths",str(width)]
        if skill:
            self.skill = skill["name"]
            self.skill_id = skill["id"]
            options += ["--skill",json.dumps({k:skill[k] for k in ("id","name","recipe","task","goal")})]
        if task=="manual":
            store(RUN/"setpoint.json",{})
        with (RUN/"station.log").open("w") as log:
            self.proc = subprocess.Popen(worker(task,output,options),
                cwd=ROOT,env=environment(),stdout=log,stderr=subprocess.STDOUT)


lab = Lab()


class Setpoint(BaseModel):
    arm: str = Field(pattern="^(left|right)$")
    x: int = Field(ge=390,le=680)
    y: int = Field(ge=100,le=420)
    z: int = Field(ge=1060,le=1420)
    gap: int = Field(ge=0,le=100)


@router.post("/target")
async def target(p: Setpoint):
    if lab.task!="manual" or lab.status!="running":
        raise HTTPException(409,"Handbetrieb zuerst starten.")
    arm = Arm(p.arm)
    try:
        q = arm.solve([p.x*.001,p.y*(.001 if p.arm=="left" else -.001),p.z*.001])
    except ValueError as e:
        raise HTTPException(422,"Ziel außerhalb des erreichbaren Bereichs.") from e
    path = RUN/"setpoint.json"
    commands = json.loads(path.read_text())
    commands.update(zip(arm.names,q))
    for i in (1,2):
        commands[f"{p.arm}_gripper_finger_joint{i}"] = p.gap*.0005
    store(path,commands)
    return dict(joints=q.tolist())


@router.get("/initial")
def initial():
    q,_ = program("button")
    return {n:[*p,*Rotation.from_matrix(r).as_quat()] for n,(p,r) in forward(q).items()}


@router.post("/run")
async def run(exp: Experiment):
    if lab.reserved and not lab.proc:
        raise HTTPException(409,"Auftragsplan aktiv. Bitte zuerst im Leitstand stoppen.")
    if exp.task in ("reset","stop"):
        lab.stop()
        (RUN/"lab-reset").touch()
    else:
        lab.start(exp.task,exp.width)
    return await state()


@router.get("/skills")
async def catalog():
    fields = ("id","name","version","task","description","goal")
    return [{key:s[key] for key in fields} for s in library()]


@router.get("/state")
async def state():
    frame = json.loads(live.read_text()) if lab.task and lab.fresh(live) else None
    return dict(task=lab.task,status=lab.status,started=str(lab.started),frame=frame,skill_id=lab.skill_id,
                training=workshop.busy,reserved=lab.reserved,
                result=lab.summary,skill=lab.skill or (active()[0] if lab.task=="swap" else lab.task),width=lab.width)


@router.get("/trace")
async def trace():
    if not lab.summary:
        raise HTTPException(404,"Kein abgeschlossener Versuch.")
    return FileResponse(output,headers={"Cache-Control":"no-store"})


@router.get("/training")
async def training():
    path = RUN/"training.json"
    version,params = active()
    report = json.loads((SKILLS/(version+".json")).read_text())
    data = json.loads(path.read_text()) if path.exists() else dict(phase="Noch kein Lauf",history=[])
    return dict(active=version,params=params,holdout=report.get("holdout",[]),**data)
