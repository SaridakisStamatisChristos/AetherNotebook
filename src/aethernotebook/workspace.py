"""Shared SDK operations used by CLI and the local workbench."""
from dataclasses import asdict
from pathlib import Path
from .canonical import ContractError
from .contracts import NotebookDocument, Cell, new_id
from .documents import edit_document, diff_documents, search_document
from .limits import Limits
from .notebook_io import import_notebook, export_bytes
from .service import NotebookService
from .store import RevisionStore, ConflictError, atomic_write

class Workspace(NotebookService):
    def __init__(self, root, *, limits=Limits()):
        super().__init__(limits)
        self.store = RevisionStore(root,limits=limits)
        self.root = self.store.root
        from .environments import EnvironmentRegistry
        from .trust import ApprovalRegistry
        from .provenance import ExecutionOwner, ExecutionHistory
        import threading
        self.environments = EnvironmentRegistry()
        self._approvals = ApprovalRegistry()
        self._owner = ExecutionOwner(self.root)
        self.executions = ExecutionHistory(self.store)
        self._queues = {}
        self._session_notebooks = {}
        self._runtime_lock = threading.RLock()
        from .runs import RunHistory
        self.runs = RunHistory(self.store,self.executions)
        self._clean_active = 0

    @classmethod
    def open(cls,root,*,limits=Limits()):
        return cls(root,limits=limits)

    def new(self, notebook_id=None):
        d = NotebookDocument(notebook_id or new_id(),[Cell(new_id(),"code","")],limits=self.limits)
        return self.store.save(d,expected_head=None)

    def import_notebook(self,path,*,notebook_id=None):
        result = import_notebook(path,notebook_id=notebook_id,limits=self.limits)
        return self.store.save(result.document,expected_head=None,original=result.original)

    def inspect(self,revision_id):
        revision,doc = self.store.read(revision_id)
        return {"revision":asdict(revision),"document":doc.to_dict(),"imported_outputs_verified":False}

    def document(self,revision_id):
        return self.store.read(revision_id)[1]

    def validate(self,revision_id):
        revision,doc = self.store.read(revision_id)
        export_bytes(doc,limits=self.limits)
        return {"valid":True,"content_digest":revision.content_digest,"source_digest":revision.source_digest}

    def edit(self,revision_id,operation):
        _,doc = self.store.read(revision_id)
        updated = edit_document(doc,operation,limits=self.limits)
        export_bytes(updated,limits=self.limits)
        return self.store.save(updated,expected_head=revision_id)

    def save_document(self,document,*,expected_head):
        export_bytes(document,limits=self.limits)
        return self.store.save(document,expected_head=expected_head)

    def history(self,notebook_id):
        return self.store.history(notebook_id)

    def diff(self,before,after):
        from .documents import revision_comparison
        return revision_comparison(self,before,after)

    def search(self,revision_id,query):
        return search_document(self.document(revision_id),query)

    def restore(self,revision_id,*,expected_head):
        return self.store.restore(revision_id,expected_head=expected_head)

    def export_notebook(self,revision_id,path):
        data = export_bytes(self.document(revision_id),limits=self.limits)
        atomic_write(Path(path),data)
        return Path(path)

    def approve_execution(self,revision_id,*,environment="local-python",mode="interactive",allow_code_execution=False):
        if allow_code_execution is not True:
            raise ContractError("explicit code execution approval required")
        revision,doc=self.store.read(revision_id)
        if self.store.head(doc.notebook_id)!=revision_id:
            raise ConflictError("approval must bind the current revision; restore first")
        env=self.environments.approve(environment,allow_probe=True,limits=self.limits)
        return self._approvals.issue(revision,env,self.root,mode,allow_code_execution=True)

    def _approved(self,revision_id,approval,mode):
        revision,doc=self.store.read(revision_id)
        if self.store.head(doc.notebook_id)!=revision_id:
            raise ConflictError("revision changed; renew approval")
        return doc,self._approvals.validate(approval,revision,self.root,mode)

    def _ensure_owner(self):
        if self._owner.handle is None:
            self._owner.acquire()
            try:
                self.executions.recover_unfinished(self._owner)
                self.runs.recover_unfinished()
            except BaseException:
                self._owner.close()
                raise

    def start_session(self,revision_id,approval):
        from .kernels import KernelSession, KernelFailure
        from .queueing import ExecutionQueue
        with self._runtime_lock:
            doc,env=self._approved(revision_id,approval,"interactive")
            if len(self._queues)+self._clean_active>=self.limits.live_kernels:
                raise KernelFailure("live kernel limit reached")
            self._ensure_owner()
            session=KernelSession(env,self.root/"workspace",limits=self.limits).start()
            queue=ExecutionQueue(session,on_submit=lambda req:self.executions.submit(session.id,req),
                                 on_start=self.executions.start,on_finish=self.executions.finish)
            self._queues[session.id]=queue
            self._session_notebooks[session.id]=doc.notebook_id
            return session.id

    def _queue(self,session_id):
        if session_id not in self._queues:
            raise ContractError("unknown local session")
        return self._queues[session_id]

    def run_cell(self,session_id,revision_id,cell_id,approval,*,timeout=None):
        from .execution import ExecutionRequest
        with self._runtime_lock:
            doc,env=self._approved(revision_id,approval,"interactive")
            q=self._queue(session_id)
            if self._session_notebooks[session_id]!=doc.notebook_id or q.session.environment.fingerprint!=env.fingerprint:
                raise ContractError("session does not match approved notebook/environment")
            cell=next((c for c in doc.ordered_cells if c.id==cell_id),None)
            if cell is None: raise ContractError("unknown cell")
            request=ExecutionRequest.for_cell(revision_id,cell,q.session.epoch,
                                              timeout=self.limits.cell_timeout if timeout is None else timeout)
            return q.submit(request,allow_code_execution=True)

    def session_status(self,session_id):
        q=self._queue(session_id)
        return {**q.status(),"session_id":session_id,"alive":q.session.is_alive(),
                "notebook_id":self._session_notebooks[session_id]}

    def interrupt(self,session_id,request_id):
        return self._queue(session_id).cancel(request_id)

    def restart_session(self,session_id):
        with self._runtime_lock:
            self._queues[session_id]=self._queue(session_id).restart()
            return self.session_status(session_id)

    def shutdown_session(self,session_id):
        with self._runtime_lock:
            self._queue(session_id).close()
            del self._queues[session_id]
            del self._session_notebooks[session_id]

    def clear_display(self,session_id,cell_id):
        q=self._queue(session_id)
        with q.session._projection_lock:
            if hasattr(q.session,"projection"): q.session.projection.clear(cell_id)

    def output_status(self,revision_id,session_id=None):
        doc=self.document(revision_id)
        history=self.executions.history(doc.notebook_id,session_id)
        epoch=self._queues[session_id].session.epoch if session_id in self._queues else None
        latest={}
        sequence=[]
        for item in history:
            req=item["request"]
            latest[req["cell_id"]]=item
            if item["record"]:
                if req["epoch"]==epoch and item["state"] not in ("cancelled","kernel_lost"):
                    sequence.append(req["cell_id"])
        order=[c.id for c in doc.ordered_cells if c.kind=="code"]
        results=[]
        for cell in doc.ordered_cells:
            item=latest.get(cell.id)
            if not item:
                results.append({"cell_id":cell.id,"badge":"historical" if cell.imported_outputs else "not_run",
                                "outputs":cell.imported_outputs})
                continue
            request=item["request"]
            previous=self.document(request["revision_id"])
            stale=epoch is None or request["epoch"]!=epoch or previous.source_digest!=doc.source_digest
            record=item["record"]
            outputs=record["outputs"] if record else []
            if not stale and session_id in self._queues and item["state"]!="queued":
                q=self._queues[session_id]
                with q.session._projection_lock:
                    if hasattr(q.session,"projection"): outputs=q.session.projection.outputs(cell.id)
            results.append({"cell_id":cell.id,"badge":"stale" if stale else "current","state":item["state"],
                            "request_id":request["id"],"outputs":outputs,
                            "source_digest":request["source_digest"],"omitted_events":record["omitted_events"] if record else 0,
                            "output_digest":record["output_digest"] if record else None})
        return {"cells":results,"execution_sequence":sequence,
                "out_of_order":sequence!=order[:len(sequence)] or len(set(sequence))!=len(sequence),
                "reproducible":False}

    def close(self):
        with self._runtime_lock:
            if self._clean_active:
                raise ConflictError("clean runs are still active; cancel or join before closing")
            for sid in list(self._queues):
                self.shutdown_session(sid)
            self._owner.close()

    def __enter__(self): return self
    def __exit__(self,*args): self.close()

    def declare_input(self,name,path):
        from .plans import declare_input
        return declare_input(self.store,name,path)

    def declare_input_bytes(self,name,data):
        from .plans import declare_input_bytes
        return declare_input_bytes(self.store,name,data)

    def freeze_plan(self,revision_id,approval,*,parameters=None,inputs=(),seed=None,
                    cell_timeout=None,run_timeout=3600,error_policy="stop"):
        from .plans import RunPlan,validate_plan
        doc,env=self._approved(revision_id,approval,"clean")
        plan=RunPlan(revision_id,doc.source_digest,env.fingerprint,
                     [c.id for c in doc.ordered_cells if c.kind=="code"],
                     parameters,inputs,seed,self.limits.cell_timeout if cell_timeout is None else cell_timeout,
                     run_timeout,error_policy,limits=self.limits)
        validate_plan(self,plan,approval)
        return plan

    def run_clean(self,plan,approval,*,interrupt=None,on_event=None):
        from .runs import run_clean
        return run_clean(self,plan,approval,interrupt=interrupt,on_event=on_event)

    def compare_runs(self,reference_run,candidate_run,policy=None):
        from .replay import compare_runs,ComparisonPolicy
        return compare_runs(self.runs.get(reference_run),self.runs.get(candidate_run),policy or ComparisonPolicy())

    def replay(self,run_id,approval,policy=None):
        from .replay import replay,ComparisonPolicy
        return replay(self,run_id,approval,policy or ComparisonPolicy())


    def export(self,revision_id,path,*,format="ipynb",run_id=None):
        from .publication import export
        return export(self,revision_id,path,format=format,run_id=run_id)


    def export_bundle(self,run_id,path):
        from .bundles import export_bundle
        return export_bundle(self,run_id,path)

    def import_bundle(self,path):
        from .bundles import import_bundle,read_bundle
        return import_bundle(self,read_bundle(path,limits=self.limits))
