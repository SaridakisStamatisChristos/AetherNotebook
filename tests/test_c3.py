import json
from aethernotebook import Workspace
from aethernotebook.contracts import Cell,NotebookDocument
from aethernotebook.canonical import sha256
from aethernotebook.plans import RunPlan
from aethernotebook.notebook_io import export_bytes

def test_unicode_input_provenance_and_secret_whitelist(tmp_path,monkeypatch):
    monkeypatch.setenv("AETHER_PRIVATE_TEST_SECRET","NEVER_IN_MANIFEST_3327")
    with Workspace.open(tmp_path/"p") as w:
        source="from pathlib import Path\nprint(Path(inputs['δ.csv']).read_text(encoding='utf-8').strip())"
        d=NotebookDocument("n",[Cell("a","code",source)])
        raw=export_bytes(d)
        source_file=tmp_path/"doc.ipynb"
        source_file.write_bytes(raw)
        rev=w.import_notebook(source_file)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        path1=tmp_path/"α.csv"; path2=tmp_path/"β.csv"
        path1.write_bytes(b"x\n3\n"); path2.write_bytes(path1.read_bytes())
        i=w.declare_input("δ.csv",path1)
        j=w.declare_input("δ.csv",path2)
        assert i==j
        p=w.freeze_plan(rev.id,a,inputs=[i])
        assert p.id==w.freeze_plan(rev.id,a,inputs=[j]).id
        result=w.run_clean(p,a)
        assert result.state=="succeeded"
        m=result.manifest
        assert m["original_raw_sha256"]==sha256(raw)
        assert m["input_start"][0]["verified"] and m["input_end"][0]["status"]=="unchanged"
        assert m["environment_end"]["status"]=="unchanged"
        assert "NEVER_IN_MANIFEST_3327" not in json.dumps(m)
        assert "AETHER_PRIVATE_TEST_SECRET" not in json.dumps(m)
        assert result.records[0]["outputs"][0]["text"]=="x\n3\n"

def test_modified_staged_input_reported(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        r=w.save_document(NotebookDocument("n",[Cell("a","code","from pathlib import Path\nPath(inputs['x']).write_text('changed')")]),expected_head=None)
        a=w.approve_execution(r.id,mode="clean",allow_code_execution=True)
        i=w.declare_input_bytes("x",b"before")
        run=w.run_clean(w.freeze_plan(r.id,a,inputs=[i]),a)
        assert run.manifest["input_end"][0]["status"]=="modified"
        assert w.store.get_blob(i.sha256)==b"before"
