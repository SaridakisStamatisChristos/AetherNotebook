from playwright.sync_api import sync_playwright
from aethernotebook.workbench import WorkbenchServer
from aethernotebook.bundles import verify_bundle,read_bundle

def test_browser_parameter_input_replay_and_download(tmp_path):
    with WorkbenchServer(tmp_path/"p") as server,sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page(accept_downloads=True)
        page.on("dialog",lambda d:d.accept());page.goto(server.url)
        page.get_by_role("button",name="New notebook").click()
        page.get_by_role("textbox",name="Cell 1 source").fill("from pathlib import Path\nprint(int(Path(inputs['sample.csv']).read_text()) * parameters['a'])")
        page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
        page.locator("#input-file").set_input_files({"name":"sample.csv","mimeType":"text/csv","buffer":b"3"})
        page.get_by_text("sample.csv",exact=False).first.wait_for()
        page.locator("#parameters").fill('{"a":2}')
        page.get_by_role("button",name="Freeze plan").click()
        page.get_by_text("Frozen plan ready",exact=False).wait_for(timeout=60000)
        page.get_by_role("button",name="Run clean",exact=True).click()
        page.locator("#clean-state").get_by_text("succeeded",exact=False).wait_for(timeout=60000)
        page.locator("#clean-evidence").frame_locator("iframe").get_by_text("6",exact=True).wait_for(timeout=60000)
        first=page.locator("#run-evidence").input_value()
        with page.expect_download() as download:
            page.get_by_role("button",name="Download evidence ZIP").click()
        path=tmp_path/"browser.zip";download.value.save_as(path)
        assert verify_bundle(read_bundle(path))["run_id"]==first
        page.get_by_role("button",name="Fresh replay").click()
        page.locator("#comparison").get_by_text('"status": "exact"',exact=False).wait_for(timeout=60000)
        page.locator("#parameters").fill('{"a":4}')
        assert page.get_by_role("button",name="Run clean",exact=True).is_disabled()
        page.get_by_role("button",name="Freeze plan").click()
        page.get_by_text("Frozen plan ready",exact=False).wait_for(timeout=60000)
        page.get_by_role("button",name="Run clean",exact=True).click()
        page.locator("#clean-evidence").frame_locator("iframe").get_by_text("12",exact=True).wait_for(timeout=60000)
        page.locator("#reference-run").select_option(first)
        page.get_by_role("button",name="Compare",exact=True).click()
        page.locator("#comparison").get_by_text('"status": "mismatch"',exact=False).wait_for(timeout=60000)
        browser.close()
