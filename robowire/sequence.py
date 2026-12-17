"""Advance only on confirmed completion, never on an elapsed-time estimate."""

from fastapi import HTTPException

from robowire.driver import LAB_TASKS


class Sequence:
    def __init__(self,driver,lab):
        self.driver,self.lab = driver,lab
        self.steps = []
        self.context = None
        self.previous = None
        self.pending = ""
        self.records = {}
        self.chat_start = 0
        self.reserved = False
        self.index = 0

    def new_chat(self):
        self.chat_start = self.driver.sequence
        self.context,self.pending,self.records = None,"",{}
        self.previous = None
        if not self.reserved:
            self.steps = []

    def state(self):
        d = self.driver.state()
        d.update(chat_start=self.chat_start,plan=[dict(label=s["label"],status=s["status"]) for s in self.steps],
                 running=self.reserved or bool(self.lab.proc),lab_running=bool(self.lab.proc))
        if self.lab.proc:
            d["phase"] = "Greiflabor · PhysX"
        return d

    def begin(self,text,steps,source):
        d = self.driver
        if self.reserved or d.job or self.lab.proc or d.paused:
            raise ValueError("Simulation pausiert oder bereits beschäftigt.")
        self.index,self.steps,self.source = 0,steps,source
        self.reserved = True
        self.lab.reserved = True
        self.pending = ""
        for item in steps:
            item["status"] = "queued"
        d.log(text,"user")
        if len(steps)>1:
            d.log(f"Plan mit {len(steps)} Schritten: "+" → ".join(s["label"] for s in steps),source=source)
        self.advance()

    def stop(self):
        self.reserved = False
        self.lab.reserved = False
        for step in self.steps:
            if step["status"] in ("running","queued"):
                step["status"] = "stopped"

    def report(self):
        if not self.records:
            return "Noch keine Messungen in diesem Chat."
        lines = []
        for rack,data in self.records.items():
            fault = ("Lüfterfehler" if data.get("fan") is False else
                     "Netzteilfehler" if data.get("power") is False else
                     "Normalbetrieb" if data.get("power") and data.get("fan") else "Temperatur")
            lines.append(f"{rack}: {data['thermal']} °C · {fault}")
        return "Letzte Messungen:\n"+"\n".join(lines)

    def advance(self):
        d = self.driver
        if not self.reserved or d.paused or d.job or self.lab.proc:
            return
        while self.index<len(self.steps):
            s = self.steps[self.index]
            kind,rack = s["kind"],s["rack"]
            experiment = kind in LAB_TASKS or kind=="custom"
            if s["status"]=="running":
                if s.get("charge") and d.completed and d.battery<100:
                    d.phase = "Akku laden"
                    return
                if s.get("charge"):
                    d.phase = "Bereit"
                success = self.lab.status=="passed" if experiment else d.completed
                if not success:
                    s["status"] = "failed"
                    self.stop()
                    if len(self.steps)>1:
                        d.log("Plan gestoppt: Der letzte Schritt war nicht erfolgreich.")
                    return
                if rack:
                    self.context = rack
                    self.previous = kind
                if not experiment and kind in ("inspect","thermal","replace"):
                    self.records[rack] = d.last_readings
                s["status"] = "done"
            elif kind=="report":
                d.log(self.report())
                s["status"] = "done"
            elif s["conditional"] and rack not in d.diagnosed:
                d.log(f"{rack}: Kein bestätigter Lüfterfehler. Tausch übersprungen.")
                s["status"] = "skipped"
            else:
                try:
                    if experiment:
                        if s["custom"]:
                            self.lab.start_skill(s["custom"])
                        else:
                            self.lab.start(kind,34)
                        d.log(f"Greiflabor: {s['label']} gestartet.",source=self.source,
                              skill=kind,backend="Isaac Sim")
                    else:
                        d.start(None,kind,rack,self.source)
                    s["status"] = "running"
                except (ValueError,HTTPException,OSError) as e:
                    s["status"] = "failed"
                    d.log(getattr(e,"detail",str(e)))
                    self.stop()
                return
            self.index += 1
        self.reserved = False
        self.lab.reserved = False
        if len(self.steps)>1:
            skipped = sum(s["status"]=="skipped" for s in self.steps)
            d.log(f"Plan abgeschlossen: {len(self.steps)-skipped} ausgeführt, {skipped} übersprungen.")
