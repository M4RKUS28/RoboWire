"""Own the subprocesses for one local simulation or offline learning session."""

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from robowire.strata import command

RUN = ROOT / ".run"
RUN.mkdir(exist_ok=True)
children = []


def start(name, args, **env):
    print(f"{name}: .run/{name}.log", flush=True)
    with (RUN / f"{name}.log").open("w") as output:
        proc = subprocess.Popen(args, env={**os.environ, **env}, cwd=ROOT, stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=True)
    children.append((name, proc))
    return proc


def check():
    for name, proc in children:
        if proc.poll() is not None:
            raise SystemExit(f"{name} stopped; see .run/{name}.log")


def ready(port, endpoint, timeout=40):
    with httpx.Client(timeout=.8, trust_env=False) as client:
        for _ in range(timeout * 4):
            check()
            try:
                if client.get(f"http://127.0.0.1:{port}/{endpoint}").is_success:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(.25)
    raise SystemExit(f"Startup timeout: {port}")


def learn(proposal=False):
    start("qwen",command(RUN/"qwen.json"))
    ready(8788, "v1/models", 240)
    module = "robowire.train" if proposal else "robowire.learn"
    subprocess.run([sys.executable, "-m", module], cwd=ROOT, check=True)


def serve(isaac):
    start("planner", [".tools/llama/llama-server", "-m", ".tools/planner.gguf", "--host",
                      "127.0.0.1", "--port", "8787", "-c", "2048", "-t", "6", "-ngl", "0",
                      "--reasoning", "off", "--alias", "planner"])
    ready(8787, "health")
    start("web", [sys.executable, "-m", "uvicorn", "robowire.server:app",
                  "--host", "127.0.0.1", "--port", "8090", "--no-access-log"])
    ready(8090, "api/state")
    if isaac:
        start("isaac", [".venv-isaac/bin/python", "-u", "tools/isaac.py", "--follow"],
              LD_PRELOAD="libgomp.so.1", GLIBC_TUNABLES="glibc.rtld.optional_static_tls=16384")
        for _ in range(120):
            check()
            if httpx.get("http://127.0.0.1:8090/api/state", trust_env=False).json()["isaac"]:
                break
            time.sleep(.25)
        else:
            raise SystemExit("Isaac Sim is not publishing; see .run/isaac.log")
    print("RoboWire: http://127.0.0.1:8090", flush=True)
    while True:
        check()
        time.sleep(1)


def stop(*_):
    raise SystemExit(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["web", "sim", "learn", "propose"])
    mode = parser.parse_args().mode
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        if mode in ("learn","propose"):
            learn(mode=="propose")
        else:
            serve(mode == "sim")
    finally:
        for _, proc in reversed(children):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
