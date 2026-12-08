from playwright.sync_api import sync_playwright,expect
from aethernotebook.workbench import WorkbenchServer
from aethernotebook import Workspace
from aethernotebook.store import IntegrityError
import pytest

def test_browser_draft_restart_recover_and_conflict(tmp_path):
    with sync_playwright() as p:
        browser=p.chromium.launch()
        with WorkbenchServer(tmp_path/"p") as server:
            page=browser.new_page();page.on("dialog",lambda d:d.accept());page.goto(server.url)
            page.get_by_role("button",name="New notebook").click()
            page.get_by_role("textbox",name="Cell 1 source").fill("saved source")
            page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
            notebook,rev=server.app.w.store.list_documents()[0]
            page.get_by_role("textbox",name="Cell 1 source").fill("unsaved α")
            page.locator("#journal-status").get_by_text("Draft journal saved",exact=True).wait_for()
            assert server.app.w.document(rev).ordered_cells[0].source=="saved source"
            page.close()
        with WorkbenchServer(tmp_path/"p") as server:
            page=browser.new_page();page.on("dialog",lambda d:d.accept());page.goto(server.url)
            page.locator("#documents").select_option(rev)
            page.get_by_role("textbox",name="Cell 1 source").wait_for()
            assert page.get_by_role("textbox",name="Cell 1 source").input_value()=="saved source"
            page.get_by_role("button",name="Recover draft",exact=True).click()
            expect(page.get_by_role("textbox",name="Cell 1 source")).to_have_value("unsaved α")
            page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
            head=server.app.w.store.head(notebook)
            assert server.app.w.document(head).ordered_cells[0].source=="unsaved α"
            rival=browser.new_page();rival.on("dialog",lambda d:d.accept());rival.goto(server.url);rival.locator("#documents").select_option(head)
            rival.get_by_role("textbox",name="Cell 1 source").fill("rival edit")
            rival.locator("#journal-status").get_by_text("Draft journal saved",exact=True).wait_for()
            page.get_by_role("textbox",name="Cell 1 source").fill("first tab wins")
            page.get_by_role("button",name="Save revision").click();page.get_by_text("Revision saved.",exact=True).wait_for()
            rival.get_by_role("button",name="Save revision").click()
            rival.get_by_text("Head changed.",exact=False).wait_for()
            assert len(server.app.w.store.drafts(notebook))>=1
            assert server.app.w.document(server.app.w.store.head(notebook)).ordered_cells[0].source=="first tab wins"
            page.locator("#historical-revision").select_option(rev)
            page.get_by_role("button",name="Restore as new revision").click()
            page.get_by_text("Historical content restored",exact=False).wait_for()
            assert server.app.w.document(server.app.w.store.head(notebook)).ordered_cells[0].source=="saved source"
            assert len(server.app.w.history(notebook))==5
            browser.close()
