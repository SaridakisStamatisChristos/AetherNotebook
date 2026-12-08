"""Exact source snapshots and immutable per-request execution records."""
from dataclasses import dataclass
from datetime import datetime, timezone
from queue import Empty
import time
from .canonical import canonical, digest, strict_loads, ContractError
from .contracts import Cell, new_id
from .limits import Limits
from .protocol import Correlation

def utc_now():
    return datetime.now(timezone.utc).isoformat()

@dataclass(frozen=True,slots=True)
class ExecutionRequest:
    id: str
    revision_id: str
    cell_id: str
    source: str
    source_digest: str
    epoch: str
    timeout: int
    store_history: bool = True
    @classmethod
    def for_cell(cls,revision_id,cell,epoch,*,timeout=120):
        if type(cell) is not Cell or cell.kind!="code":
            raise ContractError("only code cells can execute")
        if type(timeout) is not int or not 1<=timeout<=120:
            raise ContractError("invalid bounded cell timeout")
        return cls(new_id(),revision_id,cell.id,cell.source,cell.source_digest,epoch,timeout)

@dataclass(frozen=True,slots=True)
class ExecutionRecord:
    request: ExecutionRequest
    session_id: str
    msg_id: str | None
    state: str
    started_at: str
    finished_at: str
    elapsed: float
    execution_count: int | None
    events: tuple[bytes,...]
    _outputs: bytes
    omitted_events: int
    orphan_messages: int
    unsupported_messages: int
    diagnostic: str | None
    @property
    def outputs(self):
        return strict_loads(self._outputs,max_bytes=Limits().revision_output_bytes)
    @property
    def output_digest(self):
        return digest(self.outputs,"execution-output-v1")
    def to_dict(self):
        from dataclasses import asdict
        return {"request":asdict(self.request),"session_id":self.session_id,"msg_id":self.msg_id,
                "state":self.state,"started_at":self.started_at,"finished_at":self.finished_at,
                "elapsed":self.elapsed,"execution_count":self.execution_count,
                "events":[strict_loads(e) for e in self.events],"outputs":self.outputs,
                "output_digest":self.output_digest,"omitted_events":self.omitted_events,
                "orphan_messages":self.orphan_messages,"unsupported_messages":self.unsupported_messages,
                "diagnostic":self.diagnostic}

def empty_record(session,request,state,diagnostic):
    timestamp=utc_now()
    return ExecutionRecord(request,session.id,None,state,timestamp,timestamp,0.0,None,(),b"[]",0,0,0,diagnostic)

def execute(session,request,*,allow_code_execution=False,interrupt=None,on_event=None):
    if allow_code_execution is not True:
        raise ContractError("explicit code execution approval required")
    if type(request) is not ExecutionRequest or request.epoch!=session.epoch:
        raise ContractError("stale or invalid execution request")
    if request.timeout>session.limits.cell_timeout:
        raise ContractError("request exceeds session timeout limit")
    with session._execution_lock:
        if not session.is_alive():
            return empty_record(session,request,"kernel_lost","kernel not ready")
        if interrupt is not None and interrupt.is_set():
            return empty_record(session,request,"cancelled","cancelled before dispatch")
        started=utc_now()
        begin=time.monotonic()
        msg_id=None
        correlation=None
        from .outputs import OutputReducer
        with session._projection_lock:
            if not hasattr(session,"projection"):
                session.projection=OutputReducer(session.epoch,limits=session.limits)
            projection=session.projection
            projection.begin(request.cell_id)
            initial_omitted=projection.omitted
            initial_orphans=projection.orphans
        state="protocol_error"
        diagnostic=None
        interrupt_state=None
        interrupt_deadline=None
        try:
            msg_id=session._client.execute(request.source,allow_stdin=False,stop_on_error=True,store_history=request.store_history)
            correlation=Correlation(msg_id,session.epoch,limits=session.limits)
            while True:
                now=time.monotonic()
                if not session.is_alive():
                    state=interrupt_state or "kernel_lost"
                    diagnostic="managed kernel exited"
                    break
                if interrupt_state is None:
                    if interrupt is not None and interrupt.is_set():
                        interrupt_state="interrupted"
                    elif now-begin>=request.timeout:
                        interrupt_state="timed_out"
                    if interrupt_state:
                        session._manager.interrupt_kernel()
                        interrupt_deadline=time.monotonic()+session.limits.interrupt_grace
                        diagnostic="interrupt requested" if interrupt_state=="interrupted" else "cell deadline expired"
                elif now>=interrupt_deadline:
                    state=interrupt_state
                    diagnostic+="; grace expired, managed kernel closed"
                    session.close()
                    break
                for channel,getter,timeout in (
                    ("iopub",session._client.get_iopub_msg,0.05),
                    ("shell",session._client.get_shell_msg,0)):
                    try:
                        message=getter(timeout=timeout)
                    except Empty:
                        continue
                    previous=len(correlation.events)
                    correlation.accept(channel,message,session.epoch)
                    if len(correlation.events)>previous:
                        event=strict_loads(correlation.events[-1])
                        with session._projection_lock:
                            projection.apply(request.cell_id,event,session.epoch)
                        if on_event: on_event(event)
                if correlation.protocol_error:
                    state="protocol_error"
                    diagnostic=correlation.protocol_error
                    session.close()
                    break
                if correlation.complete:
                    state=interrupt_state or correlation.state
                    break
        except Exception as exc:
            state=interrupt_state or ("kernel_lost" if not session.is_alive() else "protocol_error")
            diagnostic=f"{type(exc).__name__}: {exc}"
            session.close()
        if correlation is None:
            correlation=Correlation(msg_id,session.epoch,limits=session.limits)
        omitted=correlation.omitted+projection.omitted-initial_omitted
        if omitted:
            diagnostic=(diagnostic+"; " if diagnostic else "")+"output retention truncated"
        return ExecutionRecord(request,session.id,msg_id,state,started,utc_now(),time.monotonic()-begin,
                               correlation.shell.get("execution_count") if correlation.shell else None,
                               tuple(correlation.events),canonical(projection.outputs(request.cell_id)),
                               omitted,correlation.orphans+projection.orphans-initial_orphans,correlation.unsupported,diagnostic)
