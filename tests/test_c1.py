import pytest
from aethernotebook import Workspace,RunPlan
from aethernotebook.canonical import ContractError
from aethernotebook.plans import bootstrap_source,validate_plan
from aethernotebook.store import IntegrityError

def test_plan_identity_parameters_inputs_and_approval(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev=w.new("demo")
        app=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        a=w.declare_input_bytes("data.csv",b"x\n1\n")
        b=w.declare_input_bytes("data.csv",b"x\n2\n")
        payload={"a":2,"string":"'\n__import__('os').system('never')"}
        p=w.freeze_plan(rev.id,app,parameters=payload,inputs=[a],seed=42)
        assert p.id==RunPlan.from_dict(p.to_dict()).id
        assert p.id==w.freeze_plan(rev.id,app,parameters=dict(reversed(list(payload.items()))),inputs=[a],seed=42).id
        assert p.id!=w.freeze_plan(rev.id,app,parameters={"a":3},inputs=[a],seed=42).id
        assert p.id!=w.freeze_plan(rev.id,app,parameters=payload,inputs=[b],seed=42).id
        ns={}
        exec(bootstrap_source(p),ns)
        assert ns["parameters"]==payload and ns["inputs"]=={"data.csv":"inputs/data.csv"}
        with pytest.raises(ContractError): w.freeze_plan(rev.id,app,parameters={"x":float("nan")})
        with pytest.raises(ContractError): w.declare_input_bytes("../escape",b"bad")
        w.store._object_path(a.sha256).write_bytes(b"tamper")
        with pytest.raises(IntegrityError): validate_plan(w,p,app)
        cell=w.document(rev.id).ordered_cells[0].id
        new=w.edit(rev.id,{"action":"replace","cell_id":cell,"source":"1"})
        with pytest.raises(ContractError): w.freeze_plan(new.id,app)
