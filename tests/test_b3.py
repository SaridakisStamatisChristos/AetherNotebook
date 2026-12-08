import sys
import time
import pytest
from aethernotebook.contracts import Cell
from aethernotebook.environments import approve_environment
from aethernotebook.execution import ExecutionRequest
from aethernotebook.kernels import KernelSession
from aethernotebook.queueing import ExecutionQueue
from aethernotebook.limits import Limits

@pytest.fixture(scope="module")
def env(): return approve_environment(sys.executable,allow_probe=True)

def request(q,source,timeout=10):
    return ExecutionRequest.for_cell("rev",Cell("cell","code",source),q.session.epoch,timeout=timeout)

def test_interrupt_cancel_and_restart(env,tmp_path):
    q=ExecutionQueue(KernelSession(env,tmp_path).start())
    try:
        assert q.submit(request(q,"x=99"),allow_code_execution=True).result(15).state=="succeeded"
        long=q.submit(request(q,"import time\nprint('start',flush=True)\ntime.sleep(30)"),allow_code_execution=True)
        assert long.running.wait(5)
        time.sleep(0.5)
        sentinel=q.submit(request(q,"open('sentinel','w').write('bad')"),allow_code_execution=True)
        assert q.cancel(sentinel.request.id)
        assert sentinel.result(5).state=="cancelled"
        assert q.cancel(long.request.id)
        assert long.result(15).state=="interrupted"
        assert not (tmp_path/"sentinel").exists()
        epoch=q.session.epoch
        q=q.restart()
        assert q.session.epoch!=epoch
        fresh=q.submit(request(q,"'x' in globals()"),allow_code_execution=True).result(15)
        assert fresh.outputs[-1]["data"]["text/plain"]=="False"
    finally: q.close()

def test_timeout_and_kernel_death(env,tmp_path):
    q=ExecutionQueue(KernelSession(env,tmp_path,limits=Limits(interrupt_grace=2)).start())
    try:
        timeout=q.submit(request(q,"import time\nprint('partial',flush=True)\ntime.sleep(30)",timeout=1),
                         allow_code_execution=True).result(15)
        assert timeout.state=="timed_out"
        assert any("partial" in o.get("text","") for o in timeout.outputs)
        q=q.restart()
        t=q.submit(request(q,"import time\ntime.sleep(30)"),allow_code_execution=True)
        assert t.running.wait(5)
        time.sleep(.5)
        q.session._manager.provisioner.process.kill()
        lost=t.result(15)
        assert lost.state=="kernel_lost"
        q=q.restart()
        assert q.submit(request(q,"2+3"),allow_code_execution=True).result(15).outputs[-1]["data"]["text/plain"]=="5"
    finally: q.close()
