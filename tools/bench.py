"""Kit worker. Only drive targets change after initialization, never SSD transforms."""

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

from isaacsim import SimulationApp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
parser = argparse.ArgumentParser()
parser.add_argument("task",choices=["cube","button","swap","drive","manual","psu"])
parser.add_argument("--shifts",default="0")
parser.add_argument("--widths",default="34")
parser.add_argument("--live",action="store_true")
parser.add_argument("--params")
parser.add_argument("--skill",type=json.loads)
parser.add_argument("--output",default=".run/bench.json")
parser.add_argument("--trace",action="store_true")
args = parser.parse_args()
sys.argv = sys.argv[:1]
app = SimulationApp({"headless":True,"create_new_stage":False,"limit_cpu_threads":6,
                     "extra_args":["--enable","omni.kit.loop-isaac",
                                   "--/app/runLoops/main/manualModeEnabled=true",
                                   "--/app/runLoops/main/rateLimitEnabled=false"],
                     "multi_gpu":False,"fast_shutdown":False},experience=str(ROOT/"tools/robowire.kit"))

import numpy as np
import omni.timeline
import omni.usd
import torch
from omni.physx import get_physx_scene_query_interface, get_physx_simulation_interface
from pxr import PhysxSchema, PhysicsSchemaTools, UsdGeom, UsdPhysics

sys.path.insert(0,str(Path(sys.prefix)/"lib/python3.11/site-packages/isaaclab/source/isaaclab"))
from isaaclab.utils.math import compute_pose_error

from robowire.motion import Arm
from robowire.station import FACE, HANDLE, HEIGHT, SLOT, SPACING
from robowire.trajectory import active, compile_recipe, program, validate
from tools.rig import Rig, fixture


def pose(cache,prim,origin):
    m = cache.GetLocalToWorldTransform(prim)
    q = m.ExtractRotationQuat()
    return [*(np.array(m.ExtractTranslation())-origin),*q.GetImaginary(),q.GetReal()]


class Trial:
    def __init__(self,stage,index,shift,width,params):
        initial,self.frames = program(args.task,0,**params)
        self.path = f"/Trial{index}"
        self.rig = Rig(stage,self.path,initial,index*3,mobile=args.task=="drive")
        self.parts = fixture(stage,self.rig,shift,"cube" if args.task=="manual" else args.task,width*.001)
        self.width = width
        self.measured = None
        self.params = params
        self.shift = shift
        self.unlocked = False
        self.latched = False
        self.button = self.travel = self.force = self.lift = 0
        self.push_phase,self.slide,self.second_lift = 0,0,0
        self.contacts,self.touched,self.trace = {},set(),[]

    def locate(self):
        # A calibrated front-facing line of depth rays. No part names or poses
        # are read: only surfaces in the handle depth band enter the centroid.
        query = get_physx_scene_query_interface()
        samples = []
        for i in range(-45,46):
            ray_y = SLOT+i*.001
            hit = query.raycast_closest((.56,ray_y+self.rig.base[1],HEIGHT),(1.,0.,0.),.14)
            if hit["hit"] and .025<hit["distance"]<.055:
                samples.append(i)
        if len(samples)<12:
            raise RuntimeError("No handle in depth profile")
        self.measured = round((min(samples)+max(samples))/2)
        _,self.frames = program("swap",self.measured*.001,**self.params)

    def observe(self,stage,i):
        cache = UsdGeom.XformCache()
        p = self.objects = {name:pose(cache,prim,self.rig.base) for name,prim in self.parts.items()}
        self.force = max(self.force,sum(self.contacts.values()))
        self.touched.update(self.contacts)
        self.held = set(self.contacts)
        if args.task=="drive":
            self.chassis = pose(cache,self.rig.links["base_link"],self.rig.base)
        elif args.task=="psu":
            self.travel = max(self.travel,HANDLE-p["PSU_B"][0])
        elif "ReleaseButton" in p:
            self.button = max(self.button,p["ReleaseButton"][0]-(FACE-.015))
            if self.button>.004 and "ReleaseButton" in self.touched and not self.unlocked:
                stage.GetPrimAtPath(self.path+"/Catch").GetAttribute("physics:collisionEnabled").Set(False)
                self.unlocked=True
            self.travel = max(self.travel,HANDLE-p["SSD_A"][0])
            seated = np.linalg.norm(np.array(p["SSD_B"][:3])-[HANDLE,SLOT+self.shift,HEIGHT])<.003
            if self.unlocked and not self.latched and seated and "SSD_B" not in self.held:
                stage.GetPrimAtPath(self.path+"/Catch").GetAttribute("physics:collisionEnabled").Set(True)
                self.latched = True
        else:
            self.lift = max(self.lift,p["Cube"][2]-HEIGHT)
            if args.skill and args.skill["goal"].get("push_mm"):
                self.observe_push(p["Cube"])
        if args.trace and (i%3==0 or i==len(self.frames)-1):
            links = {n:pose(cache,prim,self.rig.base) for n,prim in self.rig.links.items()}
            entry = dict(frame=i,phase="Handbetrieb" if args.task=="manual" else self.frames[i][0],parts=p,links=links,
                         force=sum(self.contacts.values()),unlocked=self.unlocked,latched=self.latched,
                         contacts=sorted(self.contacts))
            if args.task!="manual":
                self.trace.append(entry)
            if args.live and self.path=="/Trial0":
                tmp = ROOT/".run/live.tmp"
                tmp.write_text(json.dumps(entry,allow_nan=False))
                tmp.replace(ROOT/".run/live.json")
            if i%60==0 and args.task!="manual":
                print(i,entry["phase"],{k:np.round(v[:3],4).tolist() for k,v in p.items()},
                      round(entry["force"],2),flush=True)
        self.contacts.clear()

    def observe_push(self,pose):
        # Track the object's path, not the gripper targets or model phase names.
        goal = args.skill["goal"]
        x,y,z = pose[:3]
        on_table = abs(z-HEIGHT)<.004
        held = "Cube" in self.held
        if self.push_phase==0:
            if (not held and on_table and self.lift>=goal["lift_mm"]*.001
                    and abs(x-.55)<.012 and abs(y-goal["y_mm"]*.001)<.009):
                self.push_origin = y
                self.push_phase = 1
        elif self.push_phase==1:
            if not on_table or abs(x-.55)>.014:
                self.push_phase = -1
            elif held:
                self.slide = max(self.slide,y-self.push_origin)
            elif self.slide>0 and abs((y-self.push_origin)*1000-goal["push_mm"])<=5:
                self.push_phase = 2
        elif self.push_phase in (2,3) and held:
            self.second_lift = max(self.second_lift,z-HEIGHT)
            if self.second_lift>=.04:
                self.push_phase = 3
        elif self.push_phase==3 and not held and on_table:
            self.push_phase = 4

    def score(self):
        y = SLOT+self.shift
        p = self.objects
        def placed(name,target,tolerance):
            t = torch.tensor
            pos,rot = compute_pose_error(t([p[name][:3]],dtype=torch.float32),
                t([[p[name][6],*p[name][3:6]]],dtype=torch.float32),
                t([target],dtype=torch.float32),t([[1.,0.,0.,0.]]))
            return pos.norm().item()<tolerance and rot.norm().item()<.1 and name not in self.held
        goal = args.skill["goal"] if args.skill else {}
        if args.task=="drive":
            x,y,z = self.chassis[:3]
            ok = .22<x<.38 and abs(y)<.03 and .025<z<.06 and not self.touched
        elif args.task=="cube":
            target = goal.get("y_mm",130)*.001
            ok = (self.lift>=goal.get("lift_mm",70)*.001 and "Cube" in self.touched
                  and placed("Cube",[.55,target,HEIGHT],.016 if args.skill else .025))
        elif args.task=="button":
            ok = self.unlocked and p["ReleaseButton"][0]<FACE-.014
        elif args.task=="psu":
            ok = (self.travel>=goal.get("stroke_mm",105)*.001 and "PSU_B" in self.touched
                  and placed("PSU_B",[HANDLE,SLOT,HEIGHT],.005))
        else:
            ok = (self.latched and self.travel>.11 and {"SSD_A","SSD_B"}<=self.touched
                  and placed("SSD_A",[HANDLE,y,HEIGHT-SPACING],.009)
                  and placed("SSD_B",[HANDLE,y,HEIGHT],.009))
        if args.skill:
            ok = ok and self.force<=65
        extra = {}
        if goal.get("push_mm"):
            ok = (ok and self.push_phase==4 and abs(self.slide*1000-goal["push_mm"])<=6
                  and abs(p["Cube"][1]*1000-goal["y_mm"])<=8)
            extra = dict(push_phase=self.push_phase,slide_mm=self.slide*1000,second_lift_mm=self.second_lift*1000)
        return dict(**extra,success=bool(ok),shift=self.shift,measured_mm=self.measured,width_mm=self.width,latched=self.latched,contacts=sorted(self.touched),
                    driven_mm=self.chassis[0]*1000 if args.task=="drive" else 0,
                    press_mm=self.button*1000,extracted_mm=self.travel*1000,
                    lift_mm=self.lift*1000,peak_newtons=self.force,final=p)


def manual(stage,trial):
    current,_ = program("manual")
    arms = [Arm(side) for side in ("left","right")]
    trajectory = []
    source = ROOT/".run/setpoint.json"
    modified = 0
    for i in range(60*600):
        if i>=60 and source.exists() and source.stat().st_mtime_ns!=modified:
            modified=source.stat().st_mtime_ns
            targets = {**current,**json.loads(source.read_text())}
            anchors = []
            for arm in arms:
                a,b = [np.array([values[n] for n in arm.names]) for values in (current,targets)]
                p0,p1 = arm.fk(a)[0],arm.fk(b)[0]
                if np.linalg.norm(p0-p1)<.0001:
                    continue
                steps = max(2,int(np.ceil(np.linalg.norm(p1-p0)/.01)))
                iq = [a]
                for xyz in np.linspace(p0,p1,steps+1)[1:]:
                    iq.append(arm.solve(xyz,iq[-1]))
                anchors.append((arm,np.array(iq)))
            count = max(20,*[len(q)*4 for _,q in anchors],int(max(
                abs(current[n]-targets[n])/(.0015 if "finger" in n else .019) for n in targets)))
            trajectory = []
            for t in np.arange(count,0,-1)/count:
                u = t*t*(3-2*t)
                sample = {n:current[n]+u*(targets[n]-current[n]) for n in targets}
                for arm,q in anchors:
                    for k,n in enumerate(arm.names):
                        sample[n] = np.interp(u,np.linspace(0,1,len(q)),q[:,k])
                trajectory.append(sample)
        if trajectory:
            current = trajectory.pop()
        trial.rig.set(current)
        app.update()
        trial.observe(stage,i)
        time.sleep(.003)


def run():
    name,params = active()
    if args.skill:
        name,params = args.skill["name"],compile_recipe(args.task,args.skill["recipe"])
    if args.params:
        name,params = "candidate",validate(json.loads(args.params))
    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1)
    scene = UsdPhysics.Scene.Define(stage,"/Physics")
    PhysxSchema.PhysxSceneAPI.Apply(scene.GetPrim()).CreateTimeStepsPerSecondAttr(240)
    cases = [(float(s)/1000,int(w)) for s in args.shifts.split(",") for w in args.widths.split(",")]
    trials = [Trial(stage,i,s,w,params) for i,(s,w) in enumerate(cases)]

    def contacts(headers,data):
        for h in headers:
            if not h.num_contact_data:
                continue
            paths = [str(PhysicsSchemaTools.intToSdfPath(a)) for a in (h.actor0,h.actor1)]
            for finger,other in (paths,paths[::-1]):
                if "finger_link" not in finger:
                    continue
                trial = trials[int(finger.split("/")[1][5:])]
                obj = other.split("/")[-1]
                force = sum(np.linalg.norm(data[j].impulse) for j in
                            range(h.contact_data_offset,h.contact_data_offset+h.num_contact_data))*60
                trial.contacts[obj] = trial.contacts.get(obj,0)+force

    sub = get_physx_simulation_interface().subscribe_contact_report_events(contacts)
    timeline = omni.timeline.get_timeline_interface()
    timeline.play()
    if args.task=="manual":
        manual(stage,trials[0])
        timeline.stop()
        return
    for i in range(len(trials[0].frames)):
        for trial in trials:
            if i==20 and args.task=="swap":
                trial.locate()
            trial.rig.set(trial.frames[i][1])
        app.update()
        for trial in trials:
            trial.observe(stage,i)
    report = dict(task=args.task,skill=name if args.skill or args.task=="swap" else args.task,
                  skill_id=args.skill.get("id") if args.skill else None,
                  parameters=params,trials=[t.score() for t in trials])
    print("RESULT", json.dumps(report),flush=True)
    report["frames"] = trials[0].trace
    dest = ROOT/args.output
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,allow_nan=False))
    tmp.replace(dest)
    timeline.stop()


try:
    run()
except BaseException:
    print(traceback.format_exc(),flush=True)
    raise
finally:
    app.close(wait_for_replicator=False)
