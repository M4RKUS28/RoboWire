"""Tune motor parameters against physical trials, not the diagnosis table."""

import json
import os
import re
import subprocess
import sys
import time

import httpx

from robowire.motion import ROOT
from robowire.trajectory import PARAMS, SKILLS, active, validate

RUN = ROOT/".run"
MODEL = "qwen4-35b-a3b-compact"


def store(path,data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)


def propose():
    experience = json.loads((RUN/"experience.json").read_text())
    narrow = min(t["width_mm"] for t in experience[0]["trials"])
    wide = max(t["width_mm"] for t in experience[0]["trials"])
    prompt = ("Tune a simulated dual finger gripper for SSD extraction. Return JSON only "
              "with integer millimetres within these inclusive bounds: "+json.dumps(PARAMS)+
              ". gap_mm and grip_mm are HALF the jaw spacing at approach and during carry. "
              "The finger spring needs 2-4 mm compression on the narrowest handle to hold. "
              "Keep successful dimensions unchanged where possible. Extraction must exceed "
              "110 mm and clear a 137 mm tray before vertical travel. Here are real PhysX trials: "
              +json.dumps(experience)+
              f"\nPhysical constraints: unloaded grip_mm MUST be smaller than {narrow/2} "
              f"for the {narrow} mm handle. gap_mm must exceed {wide/2}. "
              "Maintain nonzero shelf clearance. Change the grip, not just the approach.")
    for _ in range(3):
        r = httpx.post("http://127.0.0.1:8788/v1/chat/completions",timeout=90,json={
            "model":MODEL,"reasoning_effort":"none","temperature":.25,"max_tokens":280,
            "messages":[{"role":"user","content":prompt}]})
        text = r.raise_for_status().json()["choices"][0]["message"]["content"]
        try:
            params = validate(json.loads(re.search(r"\{[^{}]*\}",text)[0]))
            if 2*params["grip_mm"]>=narrow or 2*params["gap_mm"]<=wide or not params["lift_mm"]:
                raise ValueError("Grip cannot compress the narrowest handle")
            if params in [v["parameters"] for v in experience]:
                raise ValueError("Duplicate")
        except (AttributeError,TypeError,ValueError):
            prompt += "\nRetry with a new valid JSON object, no nested values."
            continue
        store(RUN/"candidate.json",params)
        return
    raise ValueError("No valid proposal")


def worker(task,output,extra=()):
    return [str(ROOT/".venv-isaac/bin/python"),"-u","tools/bench.py",task,"--output",str(output),*extra]


def environment():
    return dict(os.environ,LD_PRELOAD="libgomp.so.1",GLIBC_TUNABLES="glibc.rtld.optional_static_tls=16384")


def evaluate(params,holdout=False):
    path = RUN/"evaluation.json"
    cases = ["--widths","26,32","--shifts=-3,3"] if holdout else ["--widths","34,24,30"]
    with (RUN/"evaluation.log").open("w") as log:
        subprocess.run(worker("swap",path,[*cases,"--params",json.dumps(params)]),
                       env=environment(),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    report = json.loads(path.read_text())
    if params!=report["parameters"] or report["task"]!="swap":
        raise RuntimeError("Invalid evaluation result")
    if len(report["trials"])!=(4 if holdout else 3):
        raise ValueError("Incomplete PhysX batch")
    for trial in report["trials"]:
        trial.pop("final")
        if trial["peak_newtons"]>65:
            trial.update(success=False,reason="Peak contact load exceeds benchmark limit")
    return dict(parameters=params,trials=report["trials"])


def train():
    version,initial = active()
    history = []
    def update(phase):
        print(phase,flush=True)
        store(RUN/"training.json",dict(phase=phase,started=started,history=history))
    started = time.time()
    update("Referenzlauf")
    history.append(evaluate(initial))
    if all(t["success"] for t in history[0]["trials"]):
        history.append(evaluate(initial,True))
        if not all(t["success"] for t in history[-1]["trials"]):
            update("Kontrollgruppe fehlgeschlagen")
            raise SystemExit(1)
        update("Alle Trainingsfälle bestanden")
        return
    for _ in range(3):
        update("Qwen4 optimiert")
        store(RUN/"experience.json",history)
        subprocess.run([sys.executable,"tools/launch.py","propose"],check=True)
        params = validate(json.loads((RUN/"candidate.json").read_text()))
        update("PhysX prüft Kandidat")
        result = evaluate(params)
        history.append(result)
        if not all(t["success"] for t in result["trials"]):
            continue
        update("Unbekannte Griffbreiten und Versätze")
        holdout = evaluate(params,True)
        if not all(t["success"] for t in holdout["trials"]):
            history.append(holdout)
            break
        if active()!=(version,initial):
            raise RuntimeError("Active skill changed during training")
        name = f"swap_v{int(version.split('_v')[1])+1:03}"
        store(SKILLS/f"{name}.json",dict(parameters=params,model=MODEL,baseline=version,
                                        history=history,holdout=holdout["trials"]))
        update("Übernommen: "+name)
        return
    update("Referenz beibehalten")
    raise SystemExit(1)


if __name__=="__main__":
    propose()
