"""Browser-facing interactive controller; runtime state stays server-side."""
from dataclasses import dataclass,field
import threading
import time
from .canonical import ContractError
from .contracts import new_id
from .rich_output import render_outputs

@dataclass
class Batch:
    id:str
    revision:str
    cells:list
    state:str="queued"
    completed:list=field(default_factory=list)
    current:str|None=None
    current_cell:str|None=None
    message:str=""
    started:float=field(default_factory=time.monotonic)
    finished:float|None=None
    cancel:threading.Event=field(default_factory=threading.Event)
    thread:threading.Thread|None=None
    def status(self):
        return {"id":self.id,"revision":self.revision,"state":self.state,"completed":list(self.completed),
                "current":self.current,"current_cell":self.current_cell,"message":self.message,
                "elapsed":round((self.finished or time.monotonic())-self.started,2),"queued":self.cells[len(self.completed)+(1 if self.current else 0):]}

class InteractiveController:
    def __init__(self,w):
        self.w=w;self.lock=threading.RLock();self.approvals={};self.batches={}
    def _session(self,revision):
        notebook=self.w.document(revision).notebook_id
        return next((sid for sid,n in self.w._session_notebooks.items() if n==notebook),None)
    def _busy(self,sid):
        b=self.batches.get(sid);return b is not None and b.state in ("queued","running")
    def approve(self,p):
        if p.get("approved") is not True:raise ContractError("explicit approval required")
        rev=p["revision"];environment=p["environment"]
        with self.lock:
            a=self.w.approve_execution(rev,environment=environment,mode="interactive",allow_code_execution=True)
            sid=self._session(rev)
            if sid is None:sid=self.w.start_session(rev,a)
            else:
                q=self.w._queue(sid)
                if q.session.environment.fingerprint!=a.environment.fingerprint:
                    raise ContractError("shutdown current kernel before selecting another interpreter")
            self.approvals[sid]=a
            return {"session":self.w.session_status(sid),"environment":a.environment.to_dict(),"approved_revision":a.revision_id}
    def launch(self,p):
        rev=p["revision"];sid=self._session(rev)
        with self.lock:
            if sid is None or sid not in self.approvals:raise ContractError("start and approve the kernel first")
            a=self.approvals[sid]
            if a.revision_id!=rev:raise ContractError("saved source changed; renew approval")
            if self._busy(sid):raise ContractError("interactive batch already running")
            doc=self.w.document(rev)
            order=[c.id for c in doc.ordered_cells if c.kind=="code"]
            mode=p["mode"]
            if mode=="all":cells=order
            elif mode in ("selected","below"):
                if p.get("cell") not in order:raise ContractError("select a code cell")
                index=order.index(p["cell"]);cells=order[index:index+1] if mode=="selected" else order[index:]
            else:raise ContractError("unknown interactive execution mode")
            if not cells:raise ContractError("no code cells")
            stop=p.get("stop_on_error",True)
            if type(stop) is not bool:raise ContractError("invalid error policy")
            b=Batch(new_id(),rev,cells);self.batches[sid]=b
            def work():
                b.state="running"
                try:
                    for cell in cells:
                        if b.cancel.is_set():b.state="cancelled";break
                        t=self.w.run_cell(sid,rev,cell,a)
                        with self.lock:b.current=t.request.id;b.current_cell=cell
                        if b.cancel.is_set():self.w.interrupt(sid,t.request.id)
                        record=t.result()
                        with self.lock:
                            b.completed.append({"cell_id":cell,"state":record.state,"request_id":record.request.id})
                            b.current=None;b.current_cell=None
                        if record.state!="succeeded" and stop:b.state=record.state;break
                    else:b.state="succeeded" if all(x["state"]=="succeeded" for x in b.completed) else "partial"
                except Exception as exc:b.state="error";b.message=str(exc)
                finally:b.finished=time.monotonic();b.current=None;b.current_cell=None
            b.thread=threading.Thread(target=work,daemon=True,name="aether-browser-batch");b.thread.start()
            return b.status()
    def cancel(self,p):
        sid=self._session(p["revision"])
        with self.lock:
            b=self.batches.get(sid)
            if not b or not self._busy(sid):return {"interrupted":False}
            b.cancel.set()
            if b.current:self.w.interrupt(sid,b.current)
            return {"interrupted":True}
    def lifecycle(self,p,restart):
        sid=self._session(p["revision"])
        with self.lock:
            if sid is None:raise ContractError("no live kernel")
            if self._busy(sid):raise ContractError("interrupt and wait for batch to finish first")
            if restart:return {"session":self.w.restart_session(sid)}
            self.w.shutdown_session(sid);self.approvals.pop(sid,None);self.batches.pop(sid,None)
            return {"session":None}
    def status(self,p):
        rev=p["revision"];sid=self._session(rev)
        with self.lock:
            session=self.w.session_status(sid) if sid else None
            b=self.batches.get(sid);a=self.approvals.get(sid)
            batch=b.status() if b else None
        status=self.w.output_status(rev,sid)
        for cell in status["cells"]:
            cell["html"]=render_outputs(cell.pop("outputs"),limits=self.w.limits)
        return {"session":session,"batch":batch,"approved_revision":a.revision_id if a else None,
                "environment":a.environment.executable if a else None,"outputs":status}
    def close(self):
        with self.lock:
            for sid,b in self.batches.items():
                if self._busy(sid):
                    b.cancel.set()
                    if b.current:self.w.interrupt(sid,b.current)
            threads=[b.thread for b in self.batches.values() if b.thread]
        for t in threads:t.join(self.w.limits.interrupt_grace+20)
