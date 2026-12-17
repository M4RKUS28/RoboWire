import math
import unittest
from unittest.mock import patch

from robowire.driver import Driver, route
from robowire.layout import BLOCKS, RACKS, START
from robowire.skills import SKILLS, current, decode, evaluate


class DriverTest(unittest.TestCase):
    def test_all_aisle_transfers_clear_robot_footprint(self):
        goals = [*RACKS, None]
        for start in [START] + [route(START, rack)[-1] for rack in goals]:
            for rack in goals:
                prev = start
                for point in route(start, rack):
                    self.assertTrue(prev[0] == point[0] or prev[1] == point[1])
                    for x, y, w, d, _ in BLOCKS:
                        dx = max(0, min(prev[0], point[0])-x, x-max(prev[0], point[0]))
                        dy = max(0, min(prev[1], point[1])-y, y-max(prev[1], point[1]))
                        self.assertGreater(math.hypot(max(0, dx-w/2), max(0, dy-d/2)), .48)
                    prev = point

    @patch("robowire.driver.physics", return_value=None)
    @patch.object(Driver, "log")
    def test_pause_cancel_and_reroute(self, log, physics):
        driver = Driver()
        driver.start("A01", "inspect", "A01", "test")
        driver.tick(.5)
        driver.control("pause")
        here = driver.pos
        driver.tick(2)
        self.assertEqual(here, driver.pos)
        driver.control("stop")
        driver.control("pause")
        driver.start("C02", "inspect", "C02", "test")
        for _ in range(400):
            driver.tick(.05)
        self.assertIn("Netzteilfehler", log.call_args.args[0])
        self.assertIsNone(driver.job)

    @patch("robowire.driver.physics")
    @patch.object(Driver, "log")
    def test_wrong_physics_target_aborts_inspection(self, log, physics):
        driver = Driver()
        driver.pos = route(START, "B04")[-1]
        physics.return_value = dict(pos=list(driver.pos), yaw=math.pi/2, target="B05")
        driver.start("B04", "inspect", "B04", "test")
        driver.tick(1)
        self.assertIsNone(driver.job)
        self.assertIn("abgebrochen", log.call_args.args[0])

    def test_skill_replay_and_rejection(self):
        first = decode((SKILLS / "diagnose_v001.py").read_text())
        _, learned = current()
        self.assertGreater(evaluate(learned)[0], evaluate(first)[0])
        self.assertFalse(evaluate(learned)[1])
        for call in ["unknown()", "fan(1)", "identify()", "power(); return 0"]:
            with self.assertRaises(ValueError):
                decode("def diagnose():\n    identify()\n    " + call)

    @patch("robowire.driver.physics", return_value=None)
    @patch.object(Driver, "log")
    def test_cancelled_service_does_not_clear_fault(self, log, physics):
        driver = Driver()
        driver.pos = route(START, "B04")[-1]
        with self.assertRaises(ValueError):
            driver.start("B04", "replace", "B04", "test")
        driver.start("B04", "inspect", "B04", "test")
        for _ in range(6):
            driver.tick(1)
        driver.start("B04", "replace", "B04", "test")
        for _ in range(5):
            driver.tick(1)
        driver.control("stop")
        self.assertEqual(driver.faults["B04"], "fan")
        self.assertEqual(driver.extension, 0)
