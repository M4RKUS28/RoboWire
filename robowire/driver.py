import json
import math
import re
import time

import httpx

from robowire.layout import DOCK, RACKS, START, YAW
from robowire.skills import FAULTS, ROOT, STEPS, current, finding, readings

RUN = ROOT / ".run"
LABELS = {"inspect": "Inspektion", "thermal": "Temperaturmessung", "replace": "Lüftertausch",
          "navigate": "Anfahrt", "dock": "Ladestation","swap":"SSD-Wechsel",
          "cube":"Würfel umsetzen","button":"Entriegelung","drive":"Radantrieb","psu":"Netzteilschiene"}
LAB_TASKS = {"swap":r"\bssd\b","cube":r"würfel|wuerfel","button":r"taster|entriegelung",
             "drive":r"radantrieb","psu":r"netzteilschiene|netzteil.*(?:zieh|schieb)|\bpsu\b"}
EXAMPLES = {
    "Prüfe Rack A04": "inspect", "Untersuche B01": "inspect",
    "Wie warm ist C06?": "thermal", "Miss die Temperatur an D03": "thermal",
    "Fahre zu Rack A01": "navigate", "Navigiere nach B05": "navigate",
    "Zur Ladestation": "dock", "Schreib ein Gedicht": "unknown",
    "Tausche den Lüfter an B04": "replace",
    "Tausche die SSD an B04":"swap","Greife den Würfel":"cube",
    "Drücke den Taster":"button","Prüfe den Radantrieb":"drive",
    "Prüfe die Netzteilschiene":"psu",
}


async def plan(text):
    ids = re.findall(r"\b([a-z])[- ]?(\d+)\b", text, re.I)
    if len(ids) > 1:
        raise ValueError("Bitte gib nur ein Rack pro Auftrag an.")
    rack = (ids[0][0].upper() + ids[0][1].zfill(2)) if ids else None
    if rack and rack not in RACKS:
        raise ValueError("Dieses Rack gibt es nicht. Wähle Reihe A bis D und Nummer 01 bis 06.")
    if re.search(r"\b(nicht|kein\w*|stop\w*|abbrechen|abbruch)\b", text, re.I):
        raise ValueError("Keine Fahrt gestartet. Zum Stoppen nutze die Stopp-Taste.")
    messages = [{"role": "system", "content": "Classify the German robot command. Output one skill."}]
    for sample, intent in EXAMPLES.items():
        messages.extend([{"role": "user", "content": sample}, {"role": "assistant", "content": intent}])
    messages.append({"role": "user", "content": text})
    source = "Qwen3 · 0.6B"
    try:
        async with httpx.AsyncClient(timeout=4, trust_env=False) as client:
            result = await client.post("http://127.0.0.1:8787/v1/chat/completions", json={
                "messages": messages, "temperature": 0, "max_tokens": 8,
                "grammar": 'root ::= "inspect" | "thermal" | "navigate" | "dock" | "replace" | "swap" | "cube" | "button" | "drive" | "psu" | "unknown"'})
            predicted = result.raise_for_status().json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        predicted = None
    # Explicit wording wins over a small model's occasional misclassification.
    rules = {"replace": r"tausch|wechsel|ersetze|replace",
             "thermal": r"temperatur|wärme|warm|thermal|heiß",
             "inspect": r"prüf|pruef|check|insp|diagnos|untersuch|scan|kontroll|fehler",
             "navigate": r"fahr|navig|bewege|gehe|goto|drive",
             "dock": r"dock|ladestation|aufladen|zur basis"}
    experiment = next((k for k,pat in LAB_TASKS.items() if re.search(pat,text,re.I)),None)
    if experiment:
        if rack and rack!="B04":
            raise ValueError("Das Greiflabor ist nur an B04 eingerichtet.")
        kind,rack = experiment,"B04"
    elif not rack:
        if not re.search(rules["dock"], text, re.I):
            raise ValueError("Welches Rack meinst du? Zum Beispiel: „Prüfe Rack B04“.")
        kind = "dock"
    else:
        kind = next((k for k, pat in rules.items() if re.search(pat, text, re.I)), predicted)
        if kind == "replace" and not (re.search(rules["replace"], text, re.I)
                                      and re.search(r"lüfter|luefter|fan", text, re.I)):
            raise ValueError("Zum Tausch bitte Lüfter und Rack ausdrücklich nennen.")
        if kind not in LABELS or kind == "dock" or kind in LAB_TASKS:
            raise ValueError("Bitte wähle Inspektion, Anfahrt oder Temperaturmessung.")
    if predicted != kind:
        source = "Regeln" if not predicted else "Qwen3 + Regeln"
    return kind, rack, source


def route(pos, rack):
    # Orthogonal aisle graph. A cancelled trip can restart anywhere on an edge.
    x, y = RACKS[rack] if rack else DOCK
    destination = (x, round(y - 1.44, 2)) if rack else DOCK
    via = [] if pos[1] == destination[1] else [(0, pos[1]), (0, destination[1])]
    return [p for p in via + [destination] if p != pos]


def physics():
    path = RUN / "isaac.json"
    if path.exists() and time.time() - path.stat().st_mtime < 2:
        return json.loads(path.read_text())
    return None


class Driver:
    def __init__(self):
        self.pos, self.yaw, self.lift = START, YAW, 0
        self.paused, self.speed = False, 1
        self.elapsed, self.battery = 0, 86
        self.job = None
        self.faults = FAULTS.copy()
        self.diagnosed = set()
        self.extension = 0
        self.events = []
        self.path = []
        self.phase = "Bereit"
        self.sequence = 0
        self.completed = False
        self.last_readings = {}

    def log(self, message, role="robot", **details):
        self.sequence += 1
        event = dict(id=self.sequence, time=time.strftime("%H:%M:%S"), role=role,
                     message=message, pos=self.pos, **details)
        self.events = self.events[-59:] + [event]
        with (RUN / "events.jsonl").open("a") as f:
            f.write(json.dumps(event) + "\n")

    def start(self, text, kind, rack, source):
        if self.job or self.paused:
            raise ValueError("Simulation pausiert oder bereits beschäftigt.")
        if self.battery < 3 and kind != "dock":
            raise ValueError("Akku schwach. Bitte zuerst zur Ladestation fahren.")
        filename, actions = current()
        if kind == "replace":
            if rack not in self.diagnosed or self.faults.get(rack) != "fan":
                raise ValueError("Kein bestätigter Lüfterfehler. Prüfe das Rack zuerst.")
            actions = ["identify", "swap", "fan", "thermal"]
        elif kind != "inspect":
            actions = ["identify", "thermal"] if kind == "thermal" else []
        self.path = route(self.pos, rack)
        self.completed = False
        self.job = dict(kind=kind, rack=rack, actions=actions, seen={}, timer=0,
                        source=source, isaac=physics() is not None)
        self.phase = "Unterwegs"
        if text:
            self.log(text, "user")
        info = f"{LABELS[kind]} · Rack {rack}" if rack else "Rückfahrt zur Ladestation"
        self.log(f"{info} gestartet.", source=source, skill=filename.stem if kind == "inspect" else kind,
                 backend="Isaac Sim" if self.job["isaac"] else "Kinematik")

    def control(self, command):
        if command == "pause":
            self.paused = not self.paused
        elif command == "speed":
            self.speed = {1: 2, 2: 4, 4: 1}[self.speed]
        elif command in ("stop", "reset"):
            self.path, self.job, self.phase, self.lift = [], None, "Bereit", 0
            self.extension = 0
            if command == "reset":
                self.faults = FAULTS.copy()
                self.diagnosed.clear()
                self.pos, self.yaw, self.elapsed, self.battery = START, YAW, 0, 86
                self.speed, self.paused = 1, False
            self.log("Simulation zurückgesetzt." if command == "reset" else "Auftrag abgebrochen.")
        else:
            raise ValueError("Unbekannte Aktion.")

    def tick(self, dt):
        if self.paused:
            return
        dt *= self.speed
        self.elapsed += dt
        job = self.job
        if not job:
            if self.pos == DOCK:
                self.battery = min(100, self.battery + dt * .8)
            return
        self.battery = max(0, self.battery - dt * .074)
        if self.path:
            goal = self.path[0]
            dx, dy = (a-b for a, b in zip(goal, self.pos))
            self.yaw = math.atan2(dy, dx)
            distance = math.hypot(dx, dy)
            if distance <= dt * .9:
                self.pos = self.path.pop(0)
            else:
                self.pos = tuple(a + b * dt * .9 / distance for a, b in zip(self.pos, (dx, dy)))
            return
        rack = job["rack"]
        self.yaw = math.pi / 2
        if job["actions"]:
            step = job["actions"][0]
            job["timer"] += dt
            if step == "swap":
                self.phase = "Lüftertausch"
                self.extension = .36 * math.sin(min(job["timer"]/4, 1) * math.pi)
                self.lift = self.extension * 1.6
                if job["timer"] >= 4:
                    self.extension = self.lift = job["timer"] = 0
                    job["actions"].pop(0)
                    job["seen"]["replacement"] = True
                return
            self.phase = STEPS[step]
            self.lift = .42 * math.sin(min(1, job["timer"]) * math.pi)
            if job["timer"] >= 1:
                if step == "identify" and job["isaac"]:
                    hit = physics()
                    if not hit or hit["pos"] != list(self.pos) or hit["yaw"] != self.yaw:
                        if job["timer"] < 4:
                            return
                    elif hit["target"] == rack:
                        job["seen"]["physx"] = rack
                    if not job["seen"].get("physx"):
                        self.log("PhysX konnte das Rack nicht bestätigen. Inspektion abgebrochen.")
                        self.job, self.phase, self.lift = None, "Bereit", 0
                        return
                # Stage the new module until post-service checks finish.
                fault = "normal" if job["seen"].get("replacement") else self.faults.get(rack, "normal")
                job["seen"][step] = readings(rack, fault)[step]
                job["actions"].pop(0)
                job["timer"] = 0
            return
        data = job["seen"]
        message = f"Rack {rack} erreicht." if rack else "Am Dock angekommen. Akku wird geladen."
        if data:
            message = f"Rack {rack}: {data['thermal']} °C."
            if job["kind"] == "replace" and data["fan"] and data["thermal"] < 30:
                self.faults.pop(rack)
                self.diagnosed.discard(rack)
                message = f"Rack {rack}: Lüfter getauscht. Kontrollmessung: {data['thermal']} °C."
            if job["kind"] == "inspect":
                if finding(data) == "fan":
                    self.diagnosed.add(rack)
                message += " " + {"fan": "Lüfter ausgefallen. Wartung erforderlich.",
                                  "power": "Netzteilfehler erkannt.", "heat": "Temperatur erhöht.",
                                  "normal": "Alle Messwerte im Normalbereich."}[finding(data)]
        self.last_readings = data
        self.log(message, readings=data)
        self.completed = True
        self.job, self.phase, self.lift = None, "Bereit", 0

    def publish(self):
        tmp = RUN / "pose.tmp"
        tmp.write_text(json.dumps([*self.pos, self.yaw, self.lift, self.extension]))
        tmp.replace(RUN / "pose.json")

    def state(self):
        return dict(pos=self.pos, yaw=self.yaw, lift=self.lift, path=self.path,
                    extension=self.extension, confirmed=sorted(self.diagnosed),
                    paused=self.paused, speed=self.speed, elapsed=int(self.elapsed),
                    battery=round(self.battery), phase=self.phase, job=self.job,
                    events=self.events, isaac=physics() is not None)
