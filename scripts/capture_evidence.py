"""Actual browser and scientific output capture; no generated mock-ups."""
import base64,hashlib,io,json,os,sys,tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from aethernotebook.workbench import WorkbenchServer
from aethernotebook import Workspace
from aethernotebook.gallery import open_example
from importlib.metadata import distributions

out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as t:
    with WorkbenchServer(Path(t)/"browser") as server,sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":1280,"height":920},device_scale_factor=1)
        page.on("dialog",lambda d:d.accept())
        page.goto(server.url)
        page.locator("#gallery-search").fill("NB05")
        page.get_by_role("button",name="NB05 · Harmonic oscillator").click()
        page.get_by_text("opened inertly",exact=False).wait_for()
        page.get_by_role("button",name="Freeze plan").click()
        page.get_by_text("Frozen plan ready",exact=False).wait_for(timeout=60000)
        page.get_by_role("button",name="Run clean",exact=True).click()
        page.locator("#clean-state").filter(has_text="succeeded").wait_for(timeout=60000)
        page.locator("#clean-evidence").frame_locator("iframe").locator("img").first.wait_for(timeout=60000)
        page.screenshot(path=str(out/"workbench-editor.png"))
        page.locator("#clean-evidence").scroll_into_view_if_needed()
        page.screenshot(path=str(out/"workbench-results.png"))
        browser.close()
    with Workspace.open(Path(t)/"science") as w:
        rev,kw=open_example(w,"NB05")
        approval=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        r=w.run_clean(w.freeze_plan(rev.id,approval,**kw),approval)
        assert r.state=="succeeded"
        png=next(o["data"]["image/png"] for rec in r.records for o in rec["outputs"] if "image/png" in o.get("data",{}))
        raw=base64.b64decode(png)
        with Image.open(io.BytesIO(raw)) as im:im.verify()
        (out/"oscillator.png").write_bytes(raw)
# Smaller lossless palette encoding of actual screen capture for repository transport.
for path in sorted(out.glob("*.png")):
    with Image.open(path) as im:
        im.convert("RGB").quantize(colors=128).save(path.with_suffix(".tmp"),format="PNG",optimize=True)
    path.with_suffix(".tmp").replace(path)
    raw=path.read_bytes()
    print("IMAGE_SHA256",path.name,hashlib.sha256(raw).hexdigest(),len(raw),flush=True)
    encoded=base64.b64encode(raw).decode()
    for i in range(0,len(encoded),3072):print("AETHER_PNG:"+path.name+":"+str(i//3072)+":"+encoded[i:i+3072],flush=True)
inventory=[]
for d in sorted(distributions(),key=lambda x:x.metadata["Name"].lower()):
    inventory.append({"name":d.metadata["Name"],"version":d.version,"license_expression":d.metadata.get("License-Expression"),"license":(d.metadata.get("License") or "")[:300],"license_classifiers":[x for x in d.metadata.get_all("Classifier",[]) if x.startswith("License ::")]})
(out/"dependency-licenses.json").write_text(json.dumps(inventory,indent=2),encoding="utf-8")
print("AETHER_LICENSES:"+json.dumps(inventory,separators=(",",":")),flush=True)
