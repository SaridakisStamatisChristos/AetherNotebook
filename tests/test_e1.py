import json,urllib.request,urllib.error
import pytest
from playwright.sync_api import sync_playwright
from aethernotebook import Workspace
from aethernotebook.contracts import NotebookDocument,Cell
from aethernotebook.workbench import WorkbenchServer

def request(server,action,payload,*,origin=None,token=None,host=None):
    req=urllib.request.Request(server.origin+"/api/"+action,data=json.dumps(payload).encode(),
        headers={"Content-Type":"application/json","Origin":origin or server.origin,"X-Aether-Token":server.token if token is None else token,"Host":host or server.host})
    with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)

def test_local_api_security_and_conflicts(tmp_path):
    with WorkbenchServer(tmp_path) as server:
        for kw in [{"origin":"http://evil.invalid"},{"token":"bad"},{"host":"evil.invalid"}]:
            with pytest.raises(urllib.error.HTTPError) as e:request(server,"new",{},**kw)
            assert e.value.code==403
        try:a=request(server,"new",{})
        except urllib.error.HTTPError as exc:pytest.fail(exc.read().decode())
        draft=a["cells"];draft[0]["source"]="a=2\nprint(a)"
        b=request(server,"save",{"revision":a["revision"]["id"],"cells":draft})
        assert server.app.w.document(b["revision"]["id"]).ordered_cells[0].source=="a=2\nprint(a)"
        with pytest.raises(urllib.error.HTTPError) as e:request(server,"save",{"revision":a["revision"]["id"],"cells":draft})
        assert e.value.code==409
        with pytest.raises(urllib.error.HTTPError):request(server,"open",{"revision":"../outside"})

def test_native_browser_editor_and_inert_preview(tmp_path):
    with WorkbenchServer(tmp_path) as server, sync_playwright() as p:
        browser=p.chromium.launch()
        context=browser.new_context()
        external=[]
        def route(r):
            if r.request.url.startswith(server.origin+"/") or r.request.url.startswith("data:"):r.continue_()
            else:external.append(r.request.url);r.abort()
        context.route("**/*",route)
        page=context.new_page();page.goto(server.url)
        page.get_by_role("button",name="New notebook").click()
        area=page.get_by_role("textbox",name="Cell 1 source")
        area.fill("x = 2\nprint(x+3)")
        area.press("Control+s")
        page.get_by_text("Revision saved.",exact=True).wait_for()
        page.get_by_role("button",name="Add Markdown").click()
        area=page.get_by_role("textbox",name="Cell 2 source")
        area.fill("# α\n\n<script>window.pwned=1</script>\n\n![remote](https://bad.invalid/x)\n\n$E=mc^2$")
        page.locator(".cell").nth(1).get_by_role("button",name="Preview").click()
        frame=page.frame_locator("iframe.preview")
        frame.get_by_role("heading",name="α").wait_for()
        assert frame.locator("script").count()==0
        assert frame.locator("img.math").count()==1
        assert page.evaluate("window.pwned") is None
        page.locator(".cell").nth(1).get_by_role("button",name="Move cell up").click()
        page.get_by_role("button",name="Save revision").click()
        page.get_by_text("Revision saved.",exact=True).wait_for()
        notebook,rev=server.app.w.store.list_documents()[0]
        doc=server.app.w.document(rev)
        assert [c.kind for c in doc.ordered_cells]==["markdown","code"]
        assert doc.ordered_cells[1].source=="x = 2\nprint(x+3)"
        page.reload();page.locator("#documents").select_option(rev)
        page.get_by_role("textbox",name="Cell 2 source").wait_for()
        assert page.get_by_role("textbox",name="Cell 2 source").input_value()=="x = 2\nprint(x+3)"
        assert not external
        browser.close()
