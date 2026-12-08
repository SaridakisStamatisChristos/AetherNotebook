import sys
from queue import Empty
import pytest
from aethernotebook.environments import EnvironmentRegistry, approve_environment, EnvironmentError
from aethernotebook.kernels import KernelSession, KernelPool, KernelFailure
from aethernotebook.limits import Limits

@pytest.fixture(scope="module")
def env():
    return approve_environment(sys.executable,allow_probe=True)

def answer(session,source):
    msg_id=session._client.execute(source,allow_stdin=False)
    while True:
        msg=session._client.get_shell_msg(timeout=10)
        if msg["parent_header"].get("msg_id")==msg_id: break
    outputs=[]
    while True:
        msg=session._client.get_iopub_msg(timeout=10)
        if msg["parent_header"].get("msg_id")!=msg_id: continue
        if msg["msg_type"]=="execute_result": outputs.append(msg["content"]["data"]["text/plain"])
        if msg["msg_type"]=="status" and msg["content"]["execution_state"]=="idle": break
    return outputs

def test_real_kernel_and_state(env,tmp_path):
    with KernelSession(env,tmp_path) as first:
        epoch=first.epoch
        assert first.is_alive()
        assert answer(first,"x=2+3\nx")==["5"]
        assert answer(first,"x+1")==["6"]
        connection=first._temp.name
    assert not first.is_alive()
    from pathlib import Path
    assert not Path(connection).exists()
    with KernelSession(env,tmp_path) as fresh:
        assert fresh.epoch!=epoch
        assert answer(fresh,"'x' in globals()")==["False"]

def test_registration_inert(monkeypatch,tmp_path):
    registry=EnvironmentRegistry()
    monkeypatch.setattr("subprocess.Popen",lambda *a,**k: pytest.fail("unapproved probe"))
    registry.register("copy",sys.executable)
    assert "copy" in registry.candidates()
    with pytest.raises(EnvironmentError): registry.approve("copy")
    with pytest.raises(EnvironmentError): registry.register("missing",tmp_path/"absent")

def test_pool_limit(env,tmp_path):
    pool=KernelPool(limits=Limits(live_kernels=1))
    try:
        s=pool.start(env,tmp_path)
        with pytest.raises(KernelFailure): pool.start(env,tmp_path)
        assert s.is_alive()
    finally: pool.close()
    assert not s.is_alive()
