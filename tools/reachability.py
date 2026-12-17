"""Check every planned service pose independently on CUDA using cuRobo."""

import json

import numpy as np
import torch
from curobo.kinematics import Kinematics, KinematicsCfg
from curobo.types import JointState

from robowire.motion import Arm, URDF, ROOT
from robowire.station import BASE_Z
from robowire.trajectory import active, program


def check():
    skill,params = active()
    arms = [Arm("left"),Arm("right")]
    model = Kinematics(KinematicsCfg.from_basic_urdf(
        str(URDF),"base_link",[arm.side+"_gripper_link" for arm in arms]))
    cases = []
    for task in ["cube","button","swap","psu"]:
        initial,frames = program(task,0,**params)
        cases.extend({**initial,**target} for _,target in frames)
    q = torch.tensor([[frame.get(n,0) for n in model.joint_names] for frame in cases],
                     dtype=torch.float32,device="cuda")
    result = model.compute_kinematics(JointState.from_position(q,joint_names=model.joint_names))
    errors = {}
    for arm in arms:
        expected = []
        for frame in cases:
            pos,r = arm.fk(np.array([frame[n] for n in arm.names]))
            expected.append(pos-r@np.array([.072,0,0])-[0.,0.,BASE_Z])
        pose = result.tool_poses.get_link_pose(arm.side+"_gripper_link")
        diff = pose.position.detach().cpu().numpy().reshape(-1,3)-expected
        errors[arm.side] = float(np.linalg.norm(diff,axis=1).max())
        if errors[arm.side]>.0001:
            raise ValueError(f"FK discrepancy: {errors}")
    report = dict(skill=skill,frames=len(cases),gpu=torch.cuda.get_device_name(),max_error_m=errors)
    print(report)
    (ROOT/".run/reachability.json").write_text(json.dumps(report))


if __name__=="__main__":
    check()
