"""Constrained local high-level planning. A plan contains skill names, never motor commands."""

import json
import re

import httpx

from robowire.driver import LAB_TASKS, LABELS, plan
from robowire.layout import RACKS

EXAMPLES = [
    ("Fahre zu A03","navigate A03"),
    ("Prüfe B04, miss die Temperatur an D01 und fahre zum Dock","inspect B04;thermal D01;dock"),
    ("Untersuche B01 und B05 und erstelle einen Bericht","inspect B01;inspect B05;report"),
    ("Prüfe B04, tausche bei Bedarf den Lüfter, prüfe erneut und fahre zur Ladestation",
     "inspect B04;replace B04;inspect B04;dock"),
    ("Wie warm ist C02?","thermal C02"),
    ("Fahre zu B04, tausche die SSD und kehre zurück zur Basis","navigate B04;swap;dock"),
    ("erst temp messen in A02 und dann laden dann C05 anfahren, vorbei fahren und 05 prüfen",
     "thermal A02;dock;navigate C05;inspect C05"),
    ("Prüfe Reihe C und tausche bei Defekt die Lüfter","inspect C*;replace C*"),
    ("Miss die Temperatur an A01 und A02","thermal A01;thermal A02"),
    ("Prüfe A01 und B04, miss die Temperatur an C02 und fahre zur Ladestation",
     "inspect A01;inspect B04;thermal C02;dock"),
    ("Führe K1 aus und fahre danach zur Ladestation","K1;dock"),
    ("Erzähl mir einen Witz","unknown"),
]
RACK = re.compile(r"\b([a-z])[- ]?(\d{1,3})\b",re.I)
GROUP = re.compile(r"\b(?:reihe|zeile|reihe von|row)\s+([a-d])\b",re.I)
DOCK = r"dock|ladestation|\b(?:auf)?lade(?:n)?\b|zur (?:basis|station)|heimkehr|heimfahren"
TEMP = r"temperatur|\btemp\b|wie warm|wie heiß"
CHECK = r"prüf|kontroll|check|diagnos|inspizi|inspektion|untersuch"
FAN = r"lüfter|luefter|ventilator|fan\b"
SERVICE = r"tausch|wechs[el]|ersetz|replace|reparier|beheb"
REPORT = r"bericht|report|zusammenfass|zusammen\b|protokoll|ergebnis"
CONDITIONAL = r"\b(falls|wenn|bei|sofern|defekt\w*|bedarf|nötig|ausgefallen\w*|nur)\b"


def normalise(match):
    name = match[1].upper()+match[2].zfill(2)
    if name not in RACKS:
        raise ValueError("Dieses Rack gibt es nicht. Wähle Reihe A bis D und Nummer 01 bis 06.")
    return name


async def infer(text,choices,context):
    alternatives = " | ".join(json.dumps(c) for c in choices)
    grammar = ('root ::= "unknown" | step (";" step){0,23}\nstep ::= '+alternatives)
    messages = [{"role":"system","content":(
        "You plan German robot jobs. Output only the ordered sequence of all requested steps, "
        "separated by semicolons. inspect includes driving, thermal only measures temperature. "
        "replace is fan service only, swap is SSD. Use row B* for Reihe B. Repeat a target "
        "when requested. Use the previous rack for pronouns. No extra actions. "
        f"Previous rack: {context or 'none'}. Allowed steps: {', '.join(choices)}.")}]
    for user,answer in EXAMPLES:
        messages.extend([{"role":"user","content":user},{"role":"assistant","content":answer}])
    messages.append({"role":"user","content":text})
    try:
        async with httpx.AsyncClient(timeout=16,trust_env=False) as client:
            response = await client.post("http://127.0.0.1:8787/v1/chat/completions",json={
                "messages":messages,"grammar":grammar,"max_tokens":190,"temperature":0})
            choice = response.raise_for_status().json()["choices"][0]
            if choice.get("finish_reason")=="length":
                raise ValueError("Plan zu lang. Bitte teile den Auftrag auf.")
            return choice["message"]["content"].strip().split(";")
    except (httpx.HTTPError,KeyError,IndexError):
        return []


def decode(tokens,aliases,conditional):
    steps = []
    for token in tokens:
        kind,_,target = token.partition(" ")
        targets = [target or None]
        if target.endswith("*"):
            targets = [r for r in RACKS if target=="*" or r[0]==target[0]]
        for rack in targets:
            custom = aliases.get(kind)
            if custom:
                action,label = "custom",custom["name"]
            else:
                action = kind
                label = "Bericht" if kind=="report" else LABELS[kind]
            if action in LAB_TASKS or custom:
                rack = "B04"
            if action=="replace" and conditional:
                label += " bei Lüfterfehler"
            if rack:
                label += " · "+rack
            steps.append(dict(kind=action,rack=rack,label=label,custom=custom,
                              conditional=action=="replace" and conditional))
    if len(steps)>80:
        raise ValueError("Bitte den Auftrag auf höchstens 80 Schritte aufteilen.")
    return steps


def dock_legs(text):
    """Anchor intermediate charging stops before asking Qwen to plan each leg."""
    match = re.search(DOCK,text,re.I)
    if not match:
        return
    before = re.sub(r"(?i)(?:[,;.! ]|\b(?:und|dann|danach|anschließend|fahr[e]?|zur|zum|an|die|bitte|erst|jetzt|zurück|direkt|zu|der|in|als|nächstes|geh[e]?|kehre|lade|akku)\b)+$","",text[:match.start()])
    after = re.sub(r"(?i)^(?:[,;.! ]|\b(?:und|dann|danach|anschließend|zurück|fahren|bitte|auf|voll|weiter)\b)+","",text[match.end():])
    if after and re.search(rack_or_action,after,re.I):
        return before,after


rack_or_action = rf"[a-d]\s*(?:nummer\s*)?\d|{TEMP}|{CHECK}|{REPORT}|{FAN}|ssd|würfel|skill:"


async def mission(text,context=None,skills=(),previous=None,split=True):
    if re.search(r"\b(nicht|nie|kein\w*|stop\w*|abbrechen|abbruch)\b",text,re.I):
        raise ValueError("Keine Aktion gestartet. Zum Abbrechen nutze Stopp.")
    if split and (legs:=dock_legs(text)):
        before,after = legs
        first = []
        if before:
            first,_ = await mission(before,context,skills,previous,False)
            context = first[-1]["rack"] or context
        second,_ = await mission(after,context,skills,previous,False)
        stop = decode(["dock"],{},False)[0]
        if re.search(r"\b(?:auf)?lade(?:n)?\b",text,re.I):
            stop.update(charge=True,label="Vollständig aufladen")
        if len(first)+len(second)>79:
            raise ValueError("Bitte den Auftrag auf höchstens 80 Schritte aufteilen.")
        return first+[stop]+second,"Qwen3 + Planprüfung"
    aliases = {}
    for skill in sorted(skills,key=lambda s:-len(s["name"])):
        pattern = r"(?<!\w)(?:skill:\s*)?"+re.escape(skill["name"])+r"(?!\w)"
        if re.search(pattern,text,re.I):
            key = f"K{len(aliases)+1}"
            aliases[key] = skill
            text = re.sub(pattern,key,text,flags=re.I)
    if re.search(r"\bskill:",text,re.I):
        raise ValueError("Kein geprüfter Skill mit diesem Namen.")
    text = re.sub(r"\b([a-d])\s*(?:nummer|nr\.?|#)\s*(\d+)\b",r"\1\2",text,flags=re.I)
    text = re.sub(r"\brag\b","Rack",text,flags=re.I)
    text = re.sub(r"\banfaren\b","anfahren",text,flags=re.I)
    text = re.sub(r"[,; ]*\bvorbei\s*fahren\b[!. ,;]*"," ",text,flags=re.I)
    text = re.sub(r"[\s.!;,]+$","",text)
    text = RACK.sub(lambda m:m[0] if m[0] in aliases else normalise(m),text)
    if re.fullmatch(r"(?:und |dann |danach |auch |jetzt |rack )*[A-D]\d\d[.?!]?",text,re.I):
        if previous not in ("inspect","thermal","navigate"):
            raise ValueError("Was soll ich dort tun: prüfen, Temperatur messen oder hinfahren?")
        text = {"inspect":"Prüfe ","thermal":"Miss die Temperatur an ","navigate":"Fahre zu "}[previous]+RACK.search(text)[0]
    groups = {}
    # Give an enumeration a single planning target; the local model can
    # otherwise assign different actions to members of the same list.
    def group(match):
        racks = re.findall(r"[A-D]\d\d",match[0])
        groups[racks[0]] = racks
        return racks[0]
    text = re.sub(r"\b[A-D]\d\d(?:\s*(?:,|und|sowie|&)\s*(?:(?:dann|danach)\s+)?(?:Rack\s+)?[A-D]\d\d\b)+",group,text)
    targets = [m[0] for m in RACK.finditer(text) if m[0] not in aliases]
    targets.extend(m[1].upper()+"*" for m in GROUP.finditer(text))
    if not GROUP.search(text) and re.search(r"alle(?:n)? (?:racks|reihen)|gesamte (?:halle|rechenzentrum)",text,re.I):
        targets.append("*")
    if not targets and context and re.search(r"\b(dort|da|nochmal|erneut|es|das|diesen|daran|weiter|jetzt|auch|ihn|noch)\b|temperatur|lüfter|warm",text,re.I):
        targets.append(context)
    targets = list(dict.fromkeys(targets))
    if len(targets)==1 and not targets[0].endswith("*"):
        text = re.sub(rf"(?<!\w){targets[0][1:]}(?=\s+(?:{CHECK}))",targets[0],text,flags=re.I)
    experiments = [k for k,pattern in LAB_TASKS.items() if re.search(pattern,text,re.I)]
    if experiments and targets and "B04" not in targets:
        raise ValueError("Das Greiflabor ist nur an B04 eingerichtet.")
    change = bool(re.search(FAN,text,re.I) and re.search(SERVICE,text,re.I))
    conditional = bool(re.search(CONDITIONAL,text,re.I) or any(r.endswith("*") for r in targets))
    if not change and re.search(r"\b(falls|wenn|sofern)\b",text,re.I):
        raise ValueError("Bedingungen unterstütze ich derzeit nur für einen bestätigten Lüfterausfall.")
    if change and re.search(r"(?:über|unter|mehr als|weniger als|[<>])\s*\d",text,re.I):
        raise ValueError("Als Bedingung für den Tausch kann ich nur einen bestätigten Lüfterausfall prüfen.")
    actions = ["inspect","navigate","thermal"]+(["replace"] if change else [])
    temperature = re.search(TEMP,text,re.I)
    if temperature and len(targets)==1 and not change:
        rest = re.sub(rf"(?:{CHECK})\w*\s+(?:die\s+)?(?:{TEMP})","",text,flags=re.I)
        if not re.search(CHECK,rest,re.I):
            actions = ["thermal"]
            if re.search("fahr|navig",text,re.I) and not re.search(DOCK,text,re.I):
                actions.append("navigate")
    choices = [f"{kind} {r}" for r in targets for kind in actions]
    choices.extend([*experiments,*aliases])
    dock = re.search(DOCK,text,re.I)
    if dock:
        choices.append("dock")
    if re.search(REPORT,text,re.I):
        choices.append("report")
    if not choices:
        raise ValueError("Welches Rack soll ich verwenden? Nenne zum Beispiel B04.")
    if len(targets)>12:
        raise ValueError("Bitte verwende für große Aufträge „Reihe B“ oder „alle Racks“.")
    tokens = await infer(text,choices,context)
    if not tokens:
        if not split or len(targets)>1 or aliases or groups or any(r.endswith("*") for r in targets) or re.search(
                r"[,;]|\b(und|danach|dann|anschließend|falls)\b",text,re.I):
            raise ValueError("Qwen3 ist nicht erreichbar. Mehrschrittauftrag nicht gestartet.")
        kind,rack,source = await plan(text)
        return decode([kind+(f" {rack}" if rack and kind not in LAB_TASKS else "")],{},False),source
    if tokens==["unknown"] or any(t not in choices for t in tokens):
        raise ValueError("Auftrag nicht eindeutig. Welche Aufgabe soll ich an welchem Rack ausführen?")
    if any(tokens.count(t)>3 for t in tokens):
        raise ValueError("Der Plan enthält zu viele Wiederholungen. Bitte formuliere die Reihenfolge genauer.")
    if tokens.count("dock")>len(re.findall(DOCK,text,re.I)):
        raise ValueError("Die Anzahl der Ladehalte ist nicht eindeutig. Bitte trenne die Abschnitte.")
    if temperature and targets and not any(t.startswith("thermal ") for t in tokens):
        raise ValueError("Die Temperaturmessung fehlt im Plan. Bitte nenne Messung und Rack zusammen.")
    if any(t not in tokens for t in [*experiments,*aliases]):
        raise ValueError("Nicht alle angeforderten Skills erkannt. Bitte trenne die Schritte durch „danach“.")
    if not experiments and not aliases and any(not any(t.endswith(" "+r) for t in tokens) for r in targets):
        raise ValueError("Nicht alle Rackziele konnten zugeordnet werden. Bitte formuliere den Auftrag genauer.")
    if dock and "dock" not in tokens:
        raise ValueError("Die Position der Rückfahrt ist unklar. Bitte „danach zum Dock“ ergänzen.")
    if change and not any(t.startswith("replace ") for t in tokens):
        raise ValueError("Der Lüftertausch fehlt im Plan. Bitte formuliere die Reihenfolge genauer.")
    expanded = []
    for token in tokens:
        action,_,target = token.partition(" ")
        if target in groups:
            expanded.extend(action+" "+r for r in groups[target])
        else:
            expanded.append(token)
    steps = decode(expanded,aliases,conditional)
    for step in steps[:-1]:
        if step["kind"]=="dock" and re.search(r"\b(?:auf)?lade(?:n)?\b",text,re.I):
            step.update(charge=True,label="Vollständig aufladen")
    return steps,"Qwen3 · 0.6B"
