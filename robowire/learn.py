"""Offline Strata coding harness: propose, replay, promote."""

import json
import re

import httpx

from robowire.skills import ROOT, SKILLS, current, decode, evaluate


def improve():
    path, steps = current()
    score, failed = evaluate(steps)
    replay = not failed
    if replay:
        print("Active skill passes all cases. Replaying from v001 without promotion.")
        path = SKILLS / "diagnose_v001.py"
        steps = decode(path.read_text())
        score, failed = evaluate(steps)
    prompt = (
        "Improve this simulated server rack diagnostic Python skill. "
        "Return ONLY def diagnose(): followed by a flat sequence of unique calls, "
        "identify() MUST be first. Other available calls: thermal() detects heat, "
        "fan() detects a failed fan, power() detects PSU faults. Each reads a sensor. "
        "An external evaluator classifies the collected readings. No return, no arguments, "
        "no imports. Cover normal, heat, fan, power faults. Current skill:\n"
        + path.read_text() + "\nFailed traces:\n" + json.dumps(failed[:4]))
    for attempt in range(3):
        response = httpx.post("http://127.0.0.1:8788/v1/chat/completions", timeout=90, json={
            "model": "qwen4-35b-a3b-compact", "messages": [{"role": "user", "content": prompt}],
            "reasoning_effort": "none", "max_tokens": 320, "temperature": .2})
        text = response.raise_for_status().json()["choices"][0]["message"]["content"]
        block = re.search(r"```(?:python)?\s*(.*?)```", text, re.S)
        source = (block[1] if block else text).strip()
        try:
            candidate = decode(source)
        except (ValueError, SyntaxError) as exc:
            prompt += f"\nRetry: {exc}"
            continue
        new, misses = evaluate(candidate)
        print(f"Replay {attempt+1}: {score} -> {new}, {len(misses)} failed")
        if new > score and not misses and set(steps) <= set(candidate):
            version = int(path.stem.split("_v")[1]) + 1
            name = f"diagnose_v{version:03}"
            # Store only canonical allowlisted calls, not raw generated code.
            code = "def diagnose():\n" + "".join(f"    {a}()\n" for a in candidate)
            report = dict(model="qwen4-35b-a3b-compact", baseline=path.name,
                          before=score, after=new, failures=failed[:4], steps=candidate)
            if replay:
                (ROOT / ".run/replay.json").write_text(json.dumps(report, indent=2) + "\n")
                return
            (SKILLS / f"{name}.json").write_text(json.dumps(report, indent=2) + "\n")
            tmp = ROOT / ".run" / f"{name}.tmp"
            tmp.write_text(code)
            tmp.replace(SKILLS / f"{name}.py")
            return
        prompt += "\nStill missing: " + json.dumps(misses[:4])
    raise SystemExit("No valid improvement; original skill retained.")


if __name__ == "__main__":
    improve()
