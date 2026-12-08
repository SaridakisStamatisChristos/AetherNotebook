from aethernotebook import Workspace
from aethernotebook.contracts import Cell,NotebookDocument
from aethernotebook.documents import bounded_source_diff

def test_id_aligned_revision_navigation(tmp_path):
    with Workspace.open(tmp_path) as w:
        a=w.save_document(NotebookDocument("n",[Cell("a","code","α = 1\n\n"),Cell("b","code","α = 1\n\n")]),expected_head=None)
        b=w.edit(a.id,{"action":"move","cell_id":"b","index":0})
        c=w.edit(b.id,{"action":"replace","cell_id":"a","source":"α = 2\n\n"})
        d=w.diff(a.id,c.id)
        assert not any("added" in x["changes"] or "deleted" in x["changes"] for x in d["cells"])
        assert d["summary"]["moved"]==2
        item=next(x for x in d["cells"] if x["id"]=="a")
        assert item["left"]["source"]=="α = 1\n\n" and item["right"]["source"]=="α = 2\n\n"
        assert "+α = 2\n" in item["source_diff"]["unified"]
        restored=w.restore(a.id,expected_head=c.id)
        assert restored.id not in (a.id,b.id,c.id) and restored.content_digest==a.content_digest
        assert len(w.history("n"))==4
        assert bounded_source_diff("x"*10000,"y"*10000)["truncated"]

def test_revision_output_provenance(tmp_path):
    with Workspace.open(tmp_path) as w:
        a=w.save_document(NotebookDocument("n",[Cell("a","code","2+3")]),expected_head=None)
        approval=w.approve_execution(a.id,mode="clean",allow_code_execution=True)
        run=w.run_clean(w.freeze_plan(a.id,approval),approval)
        b=w.edit(a.id,{"action":"replace","cell_id":"a","source":"2+4"})
        row=w.diff(a.id,b.id)["cells"][0]
        assert row["left"]["attempts"][0]["badge"]=="historical"
        assert row["left"]["attempts"][0]["output_digest"]==run.records[0]["output_digest"]
        assert row["right"]["attempts"]==[]
