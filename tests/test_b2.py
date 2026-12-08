import sys
import pytest
from aethernotebook.contracts import Cell
from aethernotebook.environments import approve_environment
from aethernotebook.kernels import KernelSession
from aethernotebook.execution import ExecutionRequest, execute
from aethernotebook.protocol import Correlation
from aethernotebook.canonical import ContractError

def msg(typ,parent,**content):
    return {"msg_type":typ,"parent_header":{"msg_id":parent},"content":content}

@pytest.mark.parametrize("reverse",[False,True])
def test_shell_and_idle_both_required(reverse):
    c=Correlation("A","e")
    c.accept("iopub",msg("status","A",execution_state="busy"),"e")
    c.accept("iopub",msg("stream","B",name="stdout",text="wrong"),"e")
    c.accept("iopub",msg("stream","A",name="stdout",text="stale"),"old")
    c.accept("iopub",msg("stream","A",name="stdout",text="correct"),"e")
    a=("iopub",msg("status","A",execution_state="idle"),"e")
    b=("shell",msg("execute_reply","A",status="ok",execution_count=1),"e")
    first,last=(b,a) if reverse else (a,b)
    c.accept(*first)
    assert c.state=="running" and not c.complete
    c.accept(*last)
    assert c.state=="succeeded" and c.orphans==2
    assert c.basic_outputs()==[{"output_type":"stream","name":"stdout","text":"correct"}]

def test_real_protocol_and_partial_error(tmp_path):
    env=approve_environment(sys.executable,allow_probe=True)
    with KernelSession(env,tmp_path) as s:
        def run(id,source):
            req=ExecutionRequest.for_cell("rev",Cell(id,"code",source),s.epoch)
            with pytest.raises(ContractError): execute(s,req)
            return execute(s,req,allow_code_execution=True)
        a=run("a","x=2")
        b=run("c","x+3")
        assert a.state==b.state=="succeeded" and b.outputs[-1]["data"]["text/plain"]=="5"
        err=run("b","print('marker')\nraise ValueError('intentional')")
        assert err.state=="error"
        assert err.outputs[0]["text"]=="marker\n" and err.outputs[-1]["ename"]=="ValueError"
        again=run("c","x+3")
        assert again.request.id!=b.request.id and again.outputs[-1]["data"]==b.outputs[-1]["data"]
        assert again.execution_count!=b.execution_count
        stale=ExecutionRequest.for_cell("rev",Cell("a","code","1"),"stale")
        with pytest.raises(ContractError): execute(s,stale,allow_code_execution=True)
