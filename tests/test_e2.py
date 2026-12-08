from playwright.sync_api import sync_playwright
from aethernotebook.workbench import WorkbenchServer

def test_browser_real_interactive_kernel(tmp_path):
    with WorkbenchServer(tmp_path) as server,sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page()
        page.on("dialog",lambda d:d.accept())
        page.goto(server.url);page.get_by_role("button",name="New notebook").click()
        page.get_by_role("textbox",name="Cell 1 source").fill("x=5")
        page.get_by_role("button",name="Add code cell").click()
        page.get_by_role("textbox",name="Cell 2 source").fill("x+3")
        page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
        page.get_by_role("button",name="Run all",exact=True).click()
        page.locator("#batch-state").get_by_text("succeeded",exact=False).wait_for(timeout=60000)
        page.locator(".cell").nth(1).frame_locator("iframe.output").get_by_text("8",exact=True).wait_for()
        notebook,rev=server.app.w.store.list_documents()[0]
        attempts=server.app.w.executions.history(notebook)
        assert attempts[-1]["record"]["outputs"][-1]["data"]["text/plain"]=="8"
        page.reload();page.get_by_role("textbox",name="Cell 2 source").wait_for()
        page.locator(".cell").nth(1).frame_locator("iframe.output").get_by_text("8",exact=True).wait_for()
        page.get_by_role("button",name="Restart",exact=True).click()
        page.locator("#kernel-state").get_by_text("Ready",exact=False).wait_for(timeout=60000)
        page.locator(".cell").nth(1).get_by_role("button",name="Run cell").click()
        page.locator(".cell").nth(1).frame_locator("iframe.output").get_by_text("NameError",exact=False).first.wait_for(timeout=60000)
        page.get_by_role("button",name="Shutdown",exact=True).click()
        page.locator("#kernel-state").get_by_text("No live kernel",exact=True).wait_for(timeout=60000)
        browser.close()
