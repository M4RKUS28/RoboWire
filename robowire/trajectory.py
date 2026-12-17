"""Compile Cartesian service waypoints to joint targets, never to object poses."""

import json
from functools import lru_cache

import numpy as np

from robowire.motion import Arm, ROOT
from robowire.station import BUTTON, HANDLE, HEIGHT, SLOT, SPACING

SKILLS = ROOT / "skills"
PARAMS = dict(gap_mm=(19,42),lift_mm=(0,26),retreat_mm=(65,150),grip_mm=(8,25))


def active():
    file = sorted(SKILLS.glob("swap_v*.json"))[-1]
    return file.stem, validate(json.loads(file.read_text())["parameters"])


def validate(params):
    if not isinstance(params,dict) or params.keys()!=PARAMS.keys() or any(type(v)!=int or not PARAMS[k][0]<=v<=PARAMS[k][1]
                                          for k,v in params.items()):
        raise ValueError(f"Expected integer millimetres {PARAMS}")
    return params


def compile_recipe(task, recipe):
    """Only data crosses the model boundary. Never evaluate generated Python."""
    if task == "swap":
        return validate(recipe)
    if task not in ("cube","psu") or not isinstance(recipe,list) or not 4<=len(recipe)<=24:
        raise ValueError("Expected 4 to 24 waypoints")
    limits = [(465,650),(120,375),(0,145),(4,96),(15,100)]
    for row in recipe:
        if not isinstance(row,list) or len(row)!=5 or any(
                type(v)!=int or not lo<=v<=hi for v,(lo,hi) in zip(row,limits)):
            raise ValueError(f"Expected integer [X,Y,Z above centre,gap,frames] within {limits}")
    if sum(row[4] for row in recipe)>1250:
        raise ValueError("Plan exceeds 1250 frames")
    return {"waypoints":tuple(map(tuple,recipe))}


@lru_cache(maxsize=256)
def program(task, shift=0, gap_mm=26, lift_mm=10, retreat_mm=148, grip_mm=13,waypoints=()):
    left, right = Arm(),Arm("right")
    y = SLOT+shift
    z = HEIGHT
    gap,grip = gap_mm*.001,grip_mm*.001
    lift = lift_mm*.001
    clear = HANDLE - retreat_mm*.001
    start = (.48,SLOT,z+.007 if task in ("cube","manual") else z)
    q = left.solve(start)
    idle = dict(zip(right.names,right.solve([.41,-.29,1.16])))
    idle.update({f"right_gripper_finger_joint{i}":.02 for i in (1,2)})
    frames = []
    last = np.array(start)
    prev = gap

    def move(label,x,h,width,steps,cy=y):
        nonlocal q,last,prev
        goal = np.array([x,cy,h])
        count = max(1,int(np.ceil(np.linalg.norm(goal-last)/.016)))
        anchors = [q]
        for p in np.linspace(last,goal,count+1)[1:]:
            if np.linalg.norm(p-last)>1e-7:
                q = left.solve(p,q)
            anchors.append(q)
        for t in np.arange(1,steps+1)/steps:
            smooth = t*t*(3-2*t)
            i = min(count-1,int(count*smooth))
            angles = anchors[i]+(anchors[i+1]-anchors[i])*(count*smooth-i)
            values = dict(zip(left.names,angles))
            for finger in (1,2):
                values[f"left_gripper_finger_joint{finger}"] = prev+(width-prev)*smooth
            frames.append((label,values))
        last,prev = goal,width

    move("Bereit",start[0],start[2],gap,24,SLOT)
    if task=="drive":
        # Stow both arms over the chassis before applying traction.
        parked = {f"{side}_arm_joint1":sign*1.12 for side,sign in [("left",-1),("right",1)]}
        parked.update({f"{side}_arm_joint5":sign*1.12 for side,sign in [("left",1),("right",-1)]})
        frames = []
        for i in range(176):
            targets = dict(parked)
            for wheel in (1,2,3):
                targets[f"wheel_motor_joint{wheel}"] = 2.6*max(0,min(1,(i-24)/18,(144-i)/18))
            frames.append(("Radantrieb" if 24<=i<144 else "Halten",targets))
        return parked,frames
    if waypoints:
        for i,(x,cy,dz,opening,steps) in enumerate(waypoints,1):
            move(f"Wegpunkt {i}/{len(waypoints)}",x*.001,z+dz*.001,opening*.0005,steps,cy*.001)
        move("Kontrolle",last[0],last[2],prev,32,last[1])
        return {**idle,**frames[0][1]},frames
    if task == "cube":
        move("Anfahren",HANDLE,z+.007,.037,45)
        move("Greifen",HANDLE,z+.007,.019,24)
        move("Anheben",HANDLE,z+.095,.019,45)
        move("Versetzen",.55,z+.095,.019,36,y-.12)
        move("Absetzen",.55,z+.011,.019,45,y-.12)
        move("Loslassen",.55,z+.011,.037,30,y-.12)
    if task=="psu":
        move("Ausrichten",.48,z,.038,72)
        move("Netzteil anfahren",HANDLE,z,.038,70)
        move("Griff schließen",HANDLE,z,.015,24)
        move("Netzteil ausziehen",.49,z,.015,70)
        move("Schiene prüfen",.49,z,.015,25)
        move("Netzteil einsetzen",HANDLE,z,.015,70)
        move("Griff öffnen",HANDLE,z,.034,24)
        move("Rückzug",.48,z,.034,55)
    if task in ("button","swap"):
        move("Ausrichten",.57,z,.002,54,BUTTON)
        move("Entriegeln",.634,z,.002,45,BUTTON)
        move("Zurückziehen",.57,z,.002,42,BUTTON)
        move("Öffnen",.49,z,gap,48)
    if task=="swap":
        for part,source,destination in [("A",z,z-SPACING),("B",z+SPACING,z)]:
            move("Ausrichten "+part,clear,source,gap,60)
            move("Anfahren "+part,HANDLE,source,gap,48)
            move("Greifen "+part,HANDLE,source,grip,24)
            move("Anheben "+part,HANDLE,source+lift,grip,20)
            move("Entnehmen "+part,clear,source+lift,grip,60)
            move("Transport "+part,clear,destination+lift,grip,68)
            move("Einsetzen "+part,HANDLE,destination+lift,grip,60)
            move("Absetzen "+part,HANDLE,destination+.001,grip,18)
            move("Loslassen "+part,HANDLE,destination+.001,gap,22)
            move("Rückzug "+part,clear,destination+.001,gap,48)
    move("Kontrolle",*last[::2],prev,32,last[1])
    return {**idle,**frames[0][1]},frames
