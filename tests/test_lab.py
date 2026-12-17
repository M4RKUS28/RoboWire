import unittest
from unittest.mock import patch

import httpx
import numpy as np

from robowire.driver import plan
from robowire.motion import Arm, forward
from robowire.trajectory import active, validate


class Kinematics(unittest.TestCase):
    def test_ik_matches_urdf_finger_midpoint_on_both_sides(self):
        for side,sign in [("left",1),("right",-1)]:
            arm = Arm(side)
            target = [.615,.25*sign,1.23125]
            poses = forward(dict(zip(arm.names,arm.solve(target))))
            tips = []
            for finger in (1,2):
                point,r = poses[f"{side}_gripper_finger_link{finger}"]
                tips.append(point+r@[.03511,0,0])
            np.testing.assert_allclose(np.mean(tips,axis=0),target,atol=.0001)
        with self.assertRaises(ValueError):
            arm.solve([5.,0.,1.])

    def test_candidate_cannot_add_actions_or_override_verdict(self):
        _,params = active()
        for extra in [dict(success=True),dict(grip_mm=-5),dict(lift_mm=False),dict(gap_mm=29.1)]:
            with self.assertRaises(ValueError):
                validate({**params,**extra})


class LabPlanner(unittest.IsolatedAsyncioTestCase):
    @patch("httpx.AsyncClient.post",side_effect=httpx.ConnectError("offline"))
    async def test_explicit_experiment_even_without_qwen(self,post):
        for text,kind in [("Tausche die SSD an B04","swap"),("Greife den Würfel","cube"),
                          ("Prüfe die Netzteilschiene","psu"),("Drücke den Taster","button")]:
            self.assertEqual((await plan(text))[:2],(kind,"B04"))
        for text in ["Tausche die SSD an B03","Tausche die SSD nicht"]:
            with self.assertRaises(ValueError):
                await plan(text)
