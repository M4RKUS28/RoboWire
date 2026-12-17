"""Against an idle make sim: command -> PhysX, then inspect the recorded bodies."""

import math
import os

from playwright.sync_api import expect, sync_playwright

url = os.environ.get("ROBOWIRE_URL","http://127.0.0.1:8090")

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome",args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width":1340,"height":820})
    errors = []
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(url)
    page.wait_for_selector("#tag")
    page.fill("textarea","Tausche die SSD an B04")
    page.keyboard.press("Enter")
    page.wait_for_url("**/lab.html",timeout=10000)
    expect(page.locator("#run")).to_have_text("Versuch stoppen",timeout=10000)
    page.click("[data-cam=close]")
    page.click("[data-cam=head]")
    page.click("[data-cam=wrist]")
    page.click("#depth")
    page.click("#depth")
    page.click("[data-cam=orbit]")
    page.click("#background")
    page.click("#sample")
    page.click("#training")
    expect(page.locator("#details")).to_contain_text("swap_v")
    page.keyboard.press("Escape")
    expect(page.locator("#result")).to_contain_text("Bestanden",timeout=90000)
    trace = page.request.get(url+"/api/lab/trace").json()
    frames = trace["frames"]
    assert frames[-1]["latched"] and not frames[-1]["contacts"]
    for part in ["SSD_A","SSD_B"]:
        held = [f for f in frames if part in f["contacts"] and f["force"]>1]
        assert len(held)>20
        assert min(f["parts"][part][0] for f in held)<.5
        assert min(f["parts"][part][2] for f in frames)>1.
    assert math.dist(frames[0]["parts"]["SSD_A"][:3],frames[-1]["parts"]["SSD_B"][:3])<.009
    page.click("#play")
    expect(page.locator("#phase")).not_to_have_text("Kontrolle")
    page.set_viewport_size({"width":390,"height":844})
    page.click("#reset")
    expect(page.locator("#phase")).to_have_text("Bereit")
    skills = page.request.get(url+"/api/lab/skills").json()
    if skills:
        skill = skills[0]
        page.select_option("#task",skill["id"])
        expect(page.locator("#run")).to_have_text("Skill starten")
        page.click("#run")
        expect(page.locator("#run")).to_have_text("Versuch stoppen")
        page.reload()
        expect(page.locator("#task")).to_have_value(skill["id"],timeout=15000)
        expect(page.locator("#result")).to_contain_text("Bestanden",timeout=180000)
        recording = page.request.get(url+"/api/lab/trace").json()
        assert recording["skill_id"]==skill["id"] and recording["task"]==skill["task"]
        expect(page.locator("#play")).to_be_enabled()
    assert not errors,errors
    print(trace["skill"],trace["trials"][0]["extracted_mm"],"mm; SSD swap, replay, reset OK")
    browser.close()
