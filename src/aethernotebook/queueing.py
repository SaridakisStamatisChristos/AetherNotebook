"""Bounded per-kernel serialized queue. Cancellation is not rollback."""
from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass,field
import threading
from .canonical import ContractError
from .execution import ExecutionRequest, execute, empty_record
from .kernels import KernelSession, KernelFailure

@dataclass(slots=True)
class Ticket:
    request: ExecutionRequest
    _future: Future=field(default_factory=Future)
    running: threading.Event=field(default_factory=threading.Event)
    interrupt: threading.Event=field(default_factory=threading.Event)
    def result(self,timeout=None):
        return self._future.result(timeout)
    @property
    def done(self):
        return self._future.done()

class ExecutionQueue:
    def __init__(self,session,*,on_submit=None,on_start=None,on_finish=None,on_event=None):
        self.session=session
        self._condition=threading.Condition()
        self._pending=deque()
        self._running=None
        self._closed=False
        self._on_submit=on_submit
        self._on_start=on_start
        self._on_finish=on_finish
        self._on_event=on_event
        self._thread=threading.Thread(target=self._worker,name="aether-execution-"+session.id,daemon=True)
        self._thread.start()

    def submit(self,request,*,allow_code_execution=False):
        if allow_code_execution is not True:
            raise ContractError("explicit code execution approval required")
        if type(request) is not ExecutionRequest or request.epoch!=self.session.epoch:
            raise ContractError("invalid or stale request")
        if request.timeout>self.session.limits.cell_timeout:
            raise ContractError("request exceeds session timeout limit")
        with self._condition:
            if self._closed or len(self._pending)>=self.session.limits.cells:
                raise KernelFailure("queue closed or full")
            if any(t.request.id==request.id for t in self._pending) or (self._running and self._running.request.id==request.id):
                raise ContractError("duplicate queued request")
            ticket=Ticket(request)
            if self._on_submit: self._on_submit(request)
            self._pending.append(ticket)
            self._condition.notify()
            return ticket

    def _finish(self,ticket,record):
        try:
            if self._on_finish: self._on_finish(record)
            ticket._future.set_result(record)
        except Exception as exc:
            ticket._future.set_exception(exc)

    def cancel(self,request_id):
        with self._condition:
            for t in self._pending:
                if t.request.id==request_id:
                    self._pending.remove(t)
                    self._finish(t,empty_record(self.session,t.request,"cancelled","cancelled before dispatch"))
                    return True
            if self._running and self._running.request.id==request_id:
                self._running.interrupt.set()
                return True
            return False

    def status(self):
        with self._condition:
            return {"closed":self._closed,"epoch":self.session.epoch,
                    "running":self._running.request.id if self._running else None,
                    "queued":[t.request.id for t in self._pending]}

    def _worker(self):
        while True:
            with self._condition:
                while not self._pending and not self._closed:
                    self._condition.wait()
                if not self._pending and self._closed:
                    return
                ticket=self._pending.popleft()
                self._running=ticket
                ticket.running.set()
            try:
                if self._on_start: self._on_start(ticket.request)
                record=execute(self.session,ticket.request,allow_code_execution=True,
                               interrupt=ticket.interrupt,
                               on_event=(lambda event:self._on_event(ticket.request,event)) if self._on_event else None)
            except Exception as exc:
                record=empty_record(self.session,ticket.request,
                                    "protocol_error" if self.session.is_alive() else "kernel_lost",
                                    f"{type(exc).__name__}: {exc}")
            self._finish(ticket,record)
            with self._condition:
                self._running=None

    def close(self):
        with self._condition:
            self._closed=True
            while self._pending:
                t=self._pending.popleft()
                self._finish(t,empty_record(self.session,t.request,"cancelled","queue shutting down"))
            if self._running: self._running.interrupt.set()
            self._condition.notify_all()
        self._thread.join(self.session.limits.interrupt_grace+15)
        if self._thread.is_alive():
            raise KernelFailure("queue failed to terminate within shutdown budget")
        self.session.close()

    def restart(self):
        session=self.session
        self.close()
        new=KernelSession(session.environment,session.cwd,limits=session.limits,session_id=session.id).start()
        return ExecutionQueue(new,on_submit=self._on_submit,on_start=self._on_start,
                              on_finish=self._on_finish,on_event=self._on_event)
