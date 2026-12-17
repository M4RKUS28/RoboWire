import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from robowire.driver import Driver
from robowire.planning import decode, mission
from robowire.sequence import Sequence
from robowire.trajectory import compile_recipe
from robowire.workshop import Design,parse_proposal


class Planning(unittest.IsolatedAsyncioTestCase):
    async def test_unrequested_exchange_and_loop_rejected(self):
        for answer in [["replace B04"],["inspect B04"]*12]:
            with patch("robowire.planning.infer",return_value=answer):
                with self.assertRaises(ValueError):
                    await mission("Prüfe B04")

    async def test_dock_is_barrier_and_rack_list_expands(self):
        with patch("robowire.planning.infer",side_effect=[["thermal A03"],["inspect B05"]]):
            steps,_ = await mission("Miss die Temperatur an A Nummer 3, dann laden und prüfe B05 und B06")
        self.assertEqual([s["rack"] for s in steps],["A03",None,"B05","B06"])
        self.assertTrue(steps[1]["charge"])

    def test_plan_stops_on_failure_not_on_skipped_service(self):
        with tempfile.TemporaryDirectory() as tmp,patch("robowire.driver.RUN",Path(tmp)):
            d = Driver()
            run = Sequence(d,SimpleNamespace(proc=None))
            items = decode(["inspect A01","replace A01","inspect B04","replace B04","report"],{},True)
            run.begin("Runde",items,"test")
            for _ in range(300):
                d.tick(.25)
                run.advance()
            self.assertEqual([s["status"] for s in items],["done","skipped","done","done","done"])
            self.assertNotIn("B04",d.faults)
            self.assertIn("B04",run.report())
            run.new_chat()
            self.assertIsNone(run.context)
            self.assertNotIn("B04",run.report())
            items = decode(["replace A01","dock"],{},False)
            run.begin("No fault",items,"test")
            self.assertEqual([s["status"] for s in items],["failed","stopped"])

    def test_model_cannot_supply_code_or_out_of_range_moves(self):
        for invalid in ["run()",[[615,250,5,80,40]]*25,[[615,250,1,120,40]]*5]:
            with self.assertRaises(ValueError):
                compile_recipe("cube",invalid)

    def test_impossible_lift_and_push_rejected(self):
        design = Design(name="Schub",task="cube",description="Versetzen",lift_mm=75)
        low = [[550,165,17,38,55]]*4
        with self.assertRaisesRegex(ValueError,"Height too low"):
            parse_proposal(json.dumps({"waypoints":low}),design)
        design.push_mm,design.y_mm = 30,350
        with self.assertRaises(ValueError):
            design.goal()
