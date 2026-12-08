import time
import pytest
from aethernotebook import Workspace
from aethernotebook.canonical import ContractError
from aethernotebook.execution import ExecutionRequest
from aethernotebook.store import ConflictError

def notebook(w):
    r=w.new("demo")
    c=w.document(r.id).ordered_cells[0].id
    r=w.edit(r.id,{"action":"replace","cell_id":c,"source":"x=2"})
    r=w.edit(r.id,{"action":"insert","kind":"code","source":"x+3"})
    return r,[x.id for x in w.document(r.id).ordered_cells]

def test_interactive_history_stale_and_recovery(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        r,ids=notebook(w)
        with pytest.raises(ContractError): w.approve_execution(r.id)
        approval=w.approve_execution(r.id,allow_code_execution=True)
        s=w.start_session(r.id,approval)
        assert w.run_cell(s,r.id,ids[0],approval).result(15).state=="succeeded"
        record=w.run_cell(s,r.id,ids[1],approval).result(15)
        assert record.outputs[-1]["data"]["text/plain"]=="5"
        assert not w.output_status(r.id,s)["out_of_order"]
        w.run_cell(s,r.id,ids[1],approval).result(15)
        assert w.output_status(r.id,s)["out_of_order"]
        w.clear_display(s,ids[1])
        assert w.output_status(r.id,s)["cells"][1]["outputs"]==[]
        revised=w.edit(r.id,{"action":"replace","cell_id":ids[0],"source":"x=9"})
        assert all(c["badge"]=="stale" for c in w.output_status(revised.id,s)["cells"])
        with pytest.raises(ContractError): w.run_cell(s,revised.id,ids[0],approval)
        old=w.session_status(s)["epoch"]
        w.restart_session(s)
        assert w.session_status(s)["epoch"]!=old
        assert len(w.executions.history("demo"))==3
    reopened=Workspace.open(tmp_path/"p")
    assert len(reopened.executions.history("demo"))==3
    assert reopened.executions.history("demo")[1]["record"]["outputs"][-1]["data"]["text/plain"]=="5"

def test_edit_during_run_and_exclusive_recovery(tmp_path):
    root=tmp_path/"p"
    with Workspace.open(root) as w:
        r,ids=notebook(w)
        r=w.edit(r.id,{"action":"replace","cell_id":ids[0],"source":"import time\ntime.sleep(0.5)\n42"})
        a=w.approve_execution(r.id,allow_code_execution=True)
        sid=w.start_session(r.id,a)
        t=w.run_cell(sid,r.id,ids[0],a)
        assert t.running.wait(5)
        new=w.edit(r.id,{"action":"replace","cell_id":ids[0],"source":"99"})
        record=t.result(15)
        assert record.request.revision_id==r.id and record.outputs[-1]["data"]["text/plain"]=="42"
        assert w.output_status(new.id,sid)["cells"][0]["badge"]=="stale"
        rival=Workspace.open(root)
        with pytest.raises(ConflictError): rival._ensure_owner()
        # Simulate persisted dispatch interrupted before terminal publication.
        req=ExecutionRequest.for_cell(new.id,w.document(new.id).ordered_cells[0],w.session_status(sid)["epoch"])
        w.executions.submit(sid,req)
        w.executions.start(req)
    with Workspace.open(root) as w:
        w._ensure_owner()
        history=w.executions.history("demo")
        assert history[-1]["state"]=="kernel_lost"
        assert history[-2]["state"]=="succeeded"
        assert w.store.integrity()["referenced"]
