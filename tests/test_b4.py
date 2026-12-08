import random
import sys
import pytest
from aethernotebook.outputs import OutputReducer
from aethernotebook.limits import Limits
from aethernotebook.contracts import Cell
from aethernotebook.execution import ExecutionRequest,execute
from aethernotebook.environments import approve_environment
from aethernotebook.kernels import KernelSession

def event(typ,**content): return {"type":typ,"content":content}
def display(text,display_id,typ="display_data"):
    return event(typ,data={"text/plain":text},metadata={},transient={"display_id":display_id})

def test_display_updates_clear_and_epoch():
    r=OutputReducer("e")
    r.begin("a")
    r.apply("a",display("first","d"),"e")
    r.apply("a",display("first","d"),"e")
    r.begin("b")
    r.apply("b",display("third","d"),"e")
    r.apply("b",display("second","d","update_display_data"),"e")
    assert [o["data"]["text/plain"] for o in r.outputs("a")]==["second","second"]
    assert r.outputs("b")[0]["data"]["text/plain"]=="second"
    r.apply("b",event("clear_output",wait=True),"e")
    assert len(r.outputs("b"))==1
    r.apply("b",event("stream",name="stdout",text="new"),"e")
    assert r.outputs("b")==[{"output_type":"stream","name":"stdout","text":"new"}]
    r.apply("a",display("stale","d","update_display_data"),"old")
    assert r.outputs("a")[0]["data"]["text/plain"]=="second"
    assert r.orphans==1

def test_batches_and_quotas():
    events=[event("stream",name="stdout",text=str(i)) for i in range(50)]
    events.insert(20,event("clear_output",wait=True))
    a=OutputReducer("e"); b=OutputReducer("e")
    a.begin("x"); b.begin("x")
    for e in events: a.apply("x",e,"e")
    rng=random.Random(44); i=0
    while i<len(events):
        n=rng.randint(1,7)
        for e in events[i:i+n]: b.apply("x",e,"e")
        i+=n
    assert a.outputs("x")==b.outputs("x")
    assert [x["text"] for x in a.outputs("x")]==[str(i) for i in range(20,50)]
    tiny=OutputReducer("e",limits=Limits(output_bytes=256,revision_output_bytes=512,output_events=10))
    for _ in range(1000): tiny.apply("x",event("stream",name="stdout",text="a"*100),"e")
    assert tiny.retained_bytes<=256 and tiny.omitted>0

def test_real_display_and_plot(tmp_path):
    env=approve_environment(sys.executable,allow_probe=True)
    with KernelSession(env,tmp_path) as s:
        def run(cell,source):
            return execute(s,ExecutionRequest.for_cell("rev",Cell(cell,"code",source),s.epoch),
                           allow_code_execution=True)
        a=run("a","from IPython.display import display,clear_output\nh=display('first',display_id=True)")
        assert a.state=="succeeded"
        b=run("b","h.update('second')")
        assert b.state=="succeeded"
        assert s.projection.outputs("a")[0]["data"]["text/plain"]=="'second'"
        assert a.outputs[0]["data"]["text/plain"]=="'first'"
        c=run("c","display('old')\nclear_output(wait=True)\ndisplay('new')")
        assert c.outputs[-1]["data"]["text/plain"]=="'new'" and len(c.outputs)==1
        d=run("d","%matplotlib inline\nimport matplotlib.pyplot as plt\nplt.plot([0,1],[0,1]); plt.show()")
        assert d.state=="succeeded"
        assert any("image/png" in o.get("data",{}) for o in d.outputs)
