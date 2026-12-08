import json
import sys
import nbformat
from nbclient import NotebookClient
from aethernotebook import Workspace
from aethernotebook.contracts import Cell,NotebookDocument
from aethernotebook.notebook_io import export_object

def setup(w,srcs):
    d=NotebookDocument("demo",[Cell(f"c{i}","code",s) for i,s in enumerate(srcs)])
    r=w.save_document(d,expected_head=None)
    a=w.approve_execution(r.id,mode="clean",allow_code_execution=True)
    return r,a

def plain(run):
    return [o["data"]["text/plain"] for r in run.records for o in r["outputs"] if "text/plain" in o.get("data",{})]

def test_clean_isolation_and_nbclient_oracle(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev,a=setup(w,["x=2","x+3"])
        interactive=w.approve_execution(rev.id,mode="interactive",allow_code_execution=True)
        s=w.start_session(rev.id,interactive)
        w.run_cell(s,rev.id,"c0",interactive).result(15)
        # Mutate the interactive namespace with a repeated stateful cell in a separate
        # low-level test; clean execution must start a fresh process in either case.
        w.run_cell(s,rev.id,"c1",interactive).result(15)
        plan=w.freeze_plan(rev.id,a)
        first=w.run_clean(plan,a)
        second=w.run_clean(plan,a)
        assert first.state==second.state=="succeeded" and first.id!=second.id
        assert plain(first)==plain(second)==["5"]
        oracle=nbformat.from_dict(export_object(w.document(rev.id)))
        NotebookClient(oracle,timeout=30,kernel_name="python3",resources={"metadata":{"path":str(tmp_path)}}).execute()
        assert oracle.cells[1].outputs[0].data["text/plain"]==plain(first)[0]
        assert w.runs.get(first.id).to_dict()==first.to_dict()
        assert first.records[1]["request"]["epoch"]!=second.records[1]["request"]["epoch"]

def test_stop_and_continue_preserve_error(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev,a=setup(w,["print('marker')\nraise ValueError('intentional')","open('sentinel','w').write('yes')\n6"])
        stop=w.run_clean(w.freeze_plan(rev.id,a),a)
        assert stop.state=="error"
        assert stop.manifest["cells"][1]["state"]=="skipped_after_failure"
        assert not (w.root/"workspace"/"runs"/stop.id/"sentinel").exists()
        assert stop.records[0]["outputs"][0]["text"]=="marker\n"
        cont=w.run_clean(w.freeze_plan(rev.id,a,error_policy="continue"),a)
        assert cont.state=="partial" and len(cont.records)==2 and plain(cont)==["6"]
        assert (w.root/"workspace"/"runs"/cont.id/"sentinel").exists()
