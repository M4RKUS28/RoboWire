"""R1 forward/inverse kinematics in metres and radians, from the vendor URDF."""

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from robowire.station import BASE_Z

ROOT = Path(__file__).resolve().parents[1]
URDF = ROOT / "assets/urdf/r1_v2_1_0.urdf"
TREE = ET.parse(URDF)
MASS = {link.get("name"):float(link.find("inertial/mass").get("value")) for link in TREE.findall("link")}
JOINTS = {}
for item in TREE.findall("joint"):
    origin = item.find("origin")
    limit = item.find("limit")
    JOINTS[item.get("name")] = dict(
        kind=item.get("type"), parent=item.find("parent").get("link"),
        child=item.find("child").get("link"),
        offset=np.fromstring(origin.get("xyz"), sep=" "),
        rotation=Rotation.from_euler("xyz",np.fromstring(origin.get("rpy"),sep=" ")).as_matrix(),
        axis=np.fromstring(item.find("axis").get("xyz"), sep=" "),
        limits=tuple(float(limit.get(k)) for k in ("lower","upper","effort","velocity"))
        if limit is not None else None)


def forward(q):
    poses = {"base_link": (np.array([0.,0.,BASE_Z]),np.eye(3))}
    for name, j in JOINTS.items():
        p, r = poses[j["parent"]]
        pos, rot = p+r@j["offset"], r@j["rotation"]
        if j["kind"] == "prismatic":
            pos += rot@j["axis"] * q.get(name,0)
        elif j["kind"] != "fixed":
            rot = rot@Rotation.from_rotvec(j["axis"]*q.get(name,0)).as_matrix()
        poses[j["child"]] = (pos,rot)
    return poses


class Arm:
    def __init__(self, side="left"):
        self.side = side
        self.names = [f"{side}_arm_joint{i}" for i in range(1,7)]
        self.start = forward({})[side+"_arm_base_link"][0]
        self.axes = np.array([JOINTS[n]["axis"] for n in self.names])
        self.offsets = np.array([JOINTS[n]["offset"] for n in self.names])
        self.tip = JOINTS[side+"_gripper_joint"]["offset"] + [.072,0,0]
        self.bounds = np.array([JOINTS[n]["limits"][:2] for n in self.names]).T

    def fk(self, angles):
        p,r = self.start,np.eye(3)
        rotations = Rotation.from_rotvec(self.axes*angles[:,None]).as_matrix()
        for offset,turn in zip(self.offsets, rotations):
            p, r = p + r@offset, r@turn
        return p+r@self.tip, r

    def solve(self, target, seed=None):
        def residual(q):
            p,r = self.fk(q)
            return np.r_[p-target,.22*Rotation.from_matrix(r).as_rotvec()]
        if seed is None:
            sign = 1 if self.side == "left" else -1
            seed = np.array([-.9*sign,1.5,-1.6,-1.5*sign,1.2,1.5*sign])
        result = least_squares(residual,seed,bounds=self.bounds,gtol=1e-9,max_nfev=90)
        if np.linalg.norm(result.fun) > .0005:
            raise ValueError(f"Unreachable TCP {target}, residual {result.fun.round(4)}")
        return result.x
