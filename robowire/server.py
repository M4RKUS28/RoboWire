import asyncio
import re
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from robowire.driver import Driver, LABELS, RUN
from robowire.laboratory import lab, router
from robowire.layout import RACKS, DOCK
from robowire.planning import mission, RACK
from robowire.sequence import Sequence
from robowire.skills import ROOT, current, evaluate
from robowire.workshop import Design, library, workshop

driver = Driver()
sequence = Sequence(driver,lab)
generation = 0


async def simulate():
    last = time.monotonic()
    while True:
        now = time.monotonic()
        if lab.proc:
            lab.poll()
            if lab.status in ("passed","failed","error"):
                verdict = {"passed":"bestanden","failed":"fehlgeschlagen","error":"abgebrochen"}[lab.status]
                label = lab.skill or LABELS.get(lab.task,"Versuch")
                driver.log(f"Greiflabor B04: {label} {verdict}.",
                           skill=lab.skill or lab.task,backend="Isaac Sim")
        driver.tick(min(now-last, .2))
        sequence.advance()
        driver.publish()
        last = now
        await asyncio.sleep(.05)


@asynccontextmanager
async def lifespan(app):
    RUN.mkdir(exist_ok=True)
    lab.restore()
    workshop.restore()
    task = asyncio.create_task(simulate())
    try:
        yield
    finally:
        task.cancel()
        await workshop.cancel()
        lab.stop()


app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


class Request(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.get("/api/workshop")
async def skills():
    return dict(run=workshop.state,skills=library(),busy=workshop.busy,occupied=bool(lab.proc or sequence.reserved))


@app.post("/api/workshop")
async def design(spec: Design):
    if sequence.reserved or lab.proc:
        raise HTTPException(409,"Bitte zuerst den aktiven Auftrag beenden.")
    try:
        workshop.start(spec)
    except ValueError as e:
        raise HTTPException(422,str(e)) from e
    return await skills()


@app.post("/api/workshop/cancel")
async def cancel(request: Request):
    if request.text!=workshop.state.get("id"):
        raise HTTPException(409,"Der Lernlauf hat sich geändert.")
    await workshop.cancel()
    return await skills()


@app.post("/api/workshop/run")
async def run_skill(request: Request):
    if sequence.reserved or driver.paused:
        raise HTTPException(409,"Halle ist beschäftigt oder pausiert.")
    skill = next((s for s in library() if s["id"]==request.text),None)
    if not skill:
        raise HTTPException(404,"Kein geprüfter Skill mit dieser ID.")
    lab.start_skill(skill)
    driver.log(f"Greiflabor: {skill['name']} · v{skill['version']} gestartet.",
               skill=skill["name"],backend="Isaac Sim")
    return dict(**sequence.state(),experiment=skill["task"])


@app.get("/api/state")
async def state():
    return sequence.state()


@app.get("/api/layout")
def layout():
    path, steps = current()
    score, errors = evaluate(steps)
    return dict(racks=RACKS, dock=DOCK, skill=path.stem, steps=steps,
                score=score, scenarios=score+len(errors))


@app.post("/api/task")
async def submit(request: Request):
    global generation
    version = generation
    if sequence.reserved or lab.proc:
        raise HTTPException(409, "Ein Auftrag läuft bereits.")
    text = request.text.strip()
    if sequence.pending and RACK.fullmatch(text):
        text = sequence.pending+" "+text
    try:
        steps,source = await mission(text,sequence.context,library(),sequence.previous)
        if version != generation or lab.proc:
            raise ValueError("Auftrag verworfen.")
        sequence.begin(request.text,steps,source)
        generation += 1
        state = sequence.state()
        if len(steps)==1 and lab.proc:
            state["experiment"] = lab.task
        return state
    except ValueError as e:
        if version==generation and str(e).startswith("Welches Rack") and re.search(
                "temperatur|prüf|pruef|insp|warm|fahr|lüfter|rack",text,re.I):
            sequence.pending = text
            driver.log(request.text,"user")
            driver.log(str(e))
            generation += 1
            return sequence.state()
        raise HTTPException(400, str(e)) from e


@app.post("/api/control")
async def control(request: Request):
    global generation
    try:
        if request.text=="new_chat":
            sequence.new_chat()
            generation += 1
            return sequence.state()
        if request.text in ("stop","reset"):
            sequence.stop()
            if request.text=="reset":
                sequence.context,sequence.pending,sequence.records = None,"",{}
                sequence.previous = None
                sequence.steps = []
        if lab.proc and request.text in ("stop","reset"):
            lab.stop()
        driver.control(request.text)
        generation += 1
        return sequence.state()
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/models/{name}")
def model(name: str):
    if name not in {"hall.glb", "r1.glb","aisle.splat"}:
        raise HTTPException(404)
    return FileResponse(ROOT / "assets" / name)


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
