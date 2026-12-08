from playwright.sync_api import sync_playwright,expect
from aethernotebook.workbench import WorkbenchServer
from aethernotebook.gallery import open_example
from aethernotebook.bundles import bundle_bytes,import_bundle
from aethernotebook import Workspace
from aethernotebook.render import markdown
from aethernotebook.gallery import catalog

def test_browser_gallery_plot_interrupt_and_staleness(tmp_path):
    with WorkbenchServer(tmp_path/"p") as server,sync_playwright() as p:
        browser=p.chromium.launch();context=browser.new_context(viewport={"width":1280,"height":920});external=[]
        def route(r):
            if r.request.url.startswith(server.origin+"/") or r.request.url.startswith("data:"):r.continue_()
            else:external.append(r.request.url);r.abort()
        context.route("**/*",route)
        page=context.new_page();page.on("dialog",lambda d:d.accept())
        diagnostics=[]
        page.on("pageerror",lambda e:diagnostics.append(str(e)))
        page.on("response",lambda r:diagnostics.append(f"{r.status} {r.url}") if r.status>=400 else None)
        page.goto(server.url)
        page.locator("#gallery-search").fill("NB05")
        page.get_by_role("button",name="NB05 · Harmonic oscillator").click()
        page.get_by_text("opened inertly",exact=False).wait_for()
        assert server.app.w.runs.list()==[]
        page.get_by_role("button",name="Freeze plan").click()
        page.get_by_text("Frozen plan ready",exact=False).wait_for(timeout=60000)
        page.get_by_role("button",name="Run clean",exact=True).click()
        page.locator("#clean-state").get_by_text("succeeded",exact=False).wait_for(timeout=60000)
        page.locator("#clean-evidence").frame_locator("iframe").locator("img").first.wait_for(timeout=60000)
        previous_title=page.locator("#title").inner_text()
        page.get_by_role("button",name="New notebook").click()
        source="import time\nprint('started',flush=True)\ntime.sleep(30)\nprint('finished')"
        # Deliberately fill immediately after clicking New: old cells must no longer accept edits.
        page.get_by_role("textbox",name="Cell 1 source").fill(source)
        expect(page.locator("#title")).not_to_have_text(previous_title)
        expect(page.get_by_role("textbox",name="Cell 1 source")).to_have_value(source)
        page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
        current=page.locator("#identity").inner_text().split()[1]
        assert server.app.w.document(current).ordered_cells[0].source==source
        page.get_by_role("button",name="Run all",exact=True).click()
        try:
            page.locator(".cell").first.frame_locator("iframe.output").get_by_text("started",exact=False).wait_for(timeout=60000)
        except Exception as exc:
            raise AssertionError({"notice":page.locator("#notice").inner_text(),"kernel":page.locator("#kernel-state").inner_text(),"batch":page.locator("#batch-state").inner_text(),"diagnostics":diagnostics,"attempts":[(x["request"]["source"],x["state"]) for x in server.app.w.executions.history()[-3:]]}) from exc
        page.get_by_role("textbox",name="Cell 1 source").fill("changed while running")
        page.locator(".output-badge").filter(has_text="stale").wait_for()
        page.get_by_role("button",name="Interrupt",exact=True).click()
        page.locator("#batch-state").filter(has_text="interrupted").wait_for(timeout=60000)
        assert not external
        page.set_viewport_size({"width":700,"height":900})
        assert page.get_by_role("textbox",name="Cell 1 source").is_visible()
        browser.close()

def test_gallery_state_parameter_revision_and_portability(tmp_path):
    with Workspace.open(tmp_path/"a") as w:
        rev,kw=open_example(w,"NB01")
        a=w.approve_execution(rev.id,mode="interactive",allow_code_execution=True);s=w.start_session(rev.id,a)
        for c in ["assign","increment","read"]:w.run_cell(s,rev.id,c,a).result(20)
        w.run_cell(s,rev.id,"increment",a).result(20)
        assert w.run_cell(s,rev.id,"read",a).result(20).outputs[-1]["data"]["text/plain"]=="8"
        w.shutdown_session(s)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        assert w.run_clean(w.freeze_plan(rev.id,a,**kw),a).records[-1]["outputs"][-1]["data"]["text/plain"]=="5"
        rev,kw=open_example(w,"NB14");a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        x=w.run_clean(w.freeze_plan(rev.id,a,**kw),a)
        kw["parameters"]={"a":4,"b":3};y=w.run_clean(w.freeze_plan(rev.id,a,**kw),a)
        assert y.records[-1]["outputs"][-1]["data"]["application/json"]["product"]==12
        assert w.compare_runs(x.id,y.id)["status"]=="mismatch"
        rev,kw=open_example(w,"NB18")
        changed=w.edit(rev.id,{"action":"replace","cell_id":"code-1","source":"print(99)"})
        restored=w.restore(rev.id,expected_head=changed.id)
        assert restored.content_digest==rev.content_digest and len(w.history(w.document(rev.id).notebook_id))==3
        a=w.approve_execution(restored.id,mode="clean",allow_code_execution=True)
        run=w.run_clean(w.freeze_plan(restored.id,a,**kw),a)
        with Workspace.open(tmp_path/"b") as b:
            import_bundle(b,bundle_bytes(w,run.id))
            approval=b.approve_execution(restored.id,mode="clean",allow_code_execution=True)
            assert b.replay(run.id,approval)["status"]=="exact"
        rev,_=open_example(w,"NB17")
        cell=w.document(rev.id).ordered_cells[0]
        assert 'class="attachment"' in markdown(cell.source,cell.attachments)
