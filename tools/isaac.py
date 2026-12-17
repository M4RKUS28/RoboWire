"""Run a PhysX smoke test or follow live RoboWire poses in Isaac Sim."""

import argparse
import json
import math
import signal
import time
import traceback
from pathlib import Path

from isaacsim import SimulationApp

parser = argparse.ArgumentParser()
parser.add_argument("--follow", action="store_true")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
run = root / ".run"
app = SimulationApp({"headless": True, "create_new_stage": False,
                     "limit_cpu_threads": 8, "multi_gpu": False, "fast_shutdown": False},
                    experience=str(root / "tools/robowire.kit"))

# Kit extensions must be imported after SimulationApp starts.
import omni.timeline
import omni.usd
from omni.physx import get_physx_scene_query_interface
from pxr import UsdGeom, UsdPhysics


def sense(x, y, yaw):
    dx, dy = math.cos(yaw), math.sin(yaw)
    hit = get_physx_scene_query_interface().raycast_closest(
        (x + dx*.51, y + dy*.51, 1.24), (dx, dy, 0), .8)
    return hit["collision"].split("/")[-1] if hit["hit"] else None


def shutdown(*_):
    global running
    running = False


def main():
    ctx = omni.usd.get_context()
    if not ctx.open_stage(str(root / "assets/RoboWire.usda")):
        raise RuntimeError("Cannot open RoboWire stage")
    for _ in range(12):
        app.update()
    stage = ctx.get_stage()
    print("Loaded", stage.GetRootLayer().identifier, flush=True)
    robot = stage.GetPrimAtPath("/World/R1")
    fan = stage.GetPrimAtPath("/World/Fan_B04").GetAttribute("xformOp:translate")
    origin = fan.Get()
    assert robot.HasAPI(UsdPhysics.RigidBodyAPI)
    assert stage.GetPrimAtPath("/World/B04")
    arm = next(p for p in stage.Traverse()
               if p.GetName() == "left_arm_link1" and p.IsA(UsdGeom.Xform))
    timeline = omni.timeline.get_timeline_interface()
    if not args.follow:
        sphere = UsdGeom.Sphere.Define(stage, "/World/TestProbe")
        sphere.CreateRadiusAttr(.1)
        sphere.AddTranslateOp().Set((0, 0, 1))
        UsdPhysics.CollisionAPI.Apply(sphere.GetPrim())
        UsdPhysics.RigidBodyAPI.Apply(sphere.GetPrim())
    timeline.play()
    frame = 0
    last = 0
    # The renderer-free Kit experience has no window lifecycle.
    while running:
        if args.follow:
            path = run / "pose.json"
            if path.exists() and path.stat().st_mtime_ns != last:
                last = path.stat().st_mtime_ns
                x, y, yaw, lift, extension = json.loads(path.read_text())
                fan.Set((origin[0], origin[1] - extension, origin[2]))
            else:
                time.sleep(.015)
                continue
        else:
            x, y, yaw, lift = 4 * min(frame / 100, 1), 1.11, math.pi / 2, .25
        robot.GetAttribute("xformOp:translate").Set((x, y, 0))
        robot.GetAttribute("xformOp:rotateXYZ").Set((0, 0, math.degrees(yaw)))
        arm.GetAttribute("xformOp:rotateXYZ").Set((0, math.degrees(-1.16 + lift), 0))
        app.update()
        frame += 1
        if args.follow:
            sample = {"pos": [x, y], "yaw": yaw, "target": sense(x, y, yaw), "frame": frame}
            tmp = run / "isaac.tmp"
            tmp.write_text(json.dumps(sample))
            tmp.replace(run / "isaac.json")
        if not args.follow and frame == 150:
            height = sphere.ComputeLocalToWorldTransform(0).ExtractTranslation()[2]
            print(f"PhysX probe: {height:.4f} m", flush=True)
            assert .085 < height < .115, height
            assert abs(robot.GetAttribute("xformOp:translate").Get()[0] - 4) < .001
            assert sense(x, y, yaw) == "B04", sense(x, y, yaw)
            print("ROBOWIRE_ISAAC_OK", flush=True)
            break
    timeline.stop()


running = True
signal.signal(signal.SIGINT, shutdown)
signal.signal(signal.SIGTERM, shutdown)
try:
    main()
except BaseException:
    print(traceback.format_exc(), flush=True)
    raise
finally:
    app.close(wait_for_replicator=False)
