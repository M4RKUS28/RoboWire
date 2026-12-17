"""Interpret a tiny Python skill language. Never execute model output."""

import ast
from pathlib import Path

from robowire.layout import RACKS

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
FAULTS = {"B04": "fan", "C02": "power"}
STEPS = {
    "identify": "Rack-ID lesen",
    "thermal": "Temperatur messen",
    "fan": "Lüfter prüfen",
    "power": "Netzteile prüfen",
}


def decode(source):
    match ast.parse(source).body:
        case [ast.FunctionDef(name="diagnose", body=body)] if 1 <= len(body) <= len(STEPS):
            pass
        case _:
            raise ValueError("Expected one diagnose function")
    actions = []
    for stmt in body:
        match stmt:
            case ast.Expr(value=ast.Call(func=ast.Name(id=name), args=[], keywords=[])) if name in STEPS:
                actions.append(name)
            case _:
                raise ValueError("Unsupported action")
    if actions[0] != "identify" or len(set(actions)) != len(actions):
        raise ValueError("Identify first, no repeated steps")
    return actions


def current():
    files = sorted(SKILLS.glob("diagnose_v*.py"))
    return files[-1], decode(files[-1].read_text())


def readings(rack, fault=None):
    """Synthetic rack sensors, independent of the graphics backend."""
    if fault is None:
        fault = FAULTS.get(rack, "normal")
    temp = 21 + (ord(rack[0]) + int(rack[1:])) % 5
    return {"identify": rack, "thermal": 38 if fault in ("heat", "fan") else temp,
            "power": fault != "power", "fan": fault != "fan"}


def finding(data):
    if data.get("fan") is False:
        return "fan"
    if data.get("power") is False:
        return "power"
    if data.get("thermal", 0) >= 30:
        return "heat"
    return "normal"


def evaluate(steps):
    failed = []
    for rack in RACKS:
        for fault in ("normal", "power", "heat", "fan"):
            sample = readings(rack, fault)
            seen = {s: sample[s] for s in steps}
            if finding(seen) != fault:
                failed.append(dict(observed=seen, expected=fault, actual=finding(seen)))
    return 4 * len(RACKS) - len(failed), failed
