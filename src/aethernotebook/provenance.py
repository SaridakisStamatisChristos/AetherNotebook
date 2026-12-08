"""Durable immutable terminal attempts and a process-owned execution lock."""
from dataclasses import asdict
from pathlib import Path
import os
from types import SimpleNamespace
from .canonical import canonical, digest, strict_loads, ContractError
from .execution import ExecutionRequest, empty_record
from .store import contained, ConflictError, IntegrityError

_TERMINAL={"succeeded","error","timed_out","interrupted","kernel_lost","cancelled","protocol_error"}

class ExecutionOwner:
    def __init__(self,root):
        self.path=contained(root,"execution.lock")
        self.handle=None
    def acquire(self):
        if self.handle is not None: return
        f=self.path.open("a+b")
        try:
            if os.name=="nt":
                import msvcrt
                f.seek(0,2)
                if f.tell()==0: f.write(b"0"); f.flush()
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            f.close()
            raise ConflictError("another process owns notebook execution") from exc
        self.handle=f
    def close(self):
        f=self.handle
        if f is None: return
        try:
            if os.name=="nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)
        finally:
            f.close()
            self.handle=None

class ExecutionHistory:
    def __init__(self,store): self.store=store
    def submit(self,session_id,request):
        revision,doc=self.store.read(request.revision_id)
        cells={c.id:c for c in doc.ordered_cells}
        c=cells.get(request.cell_id)
        if c is None or c.kind!="code" or c.source!=request.source or c.source_digest!=request.source_digest:
            raise IntegrityError("request does not match immutable revision source")
        with self.store._writer() as db:
            if db.execute("SELECT id FROM attempts WHERE id=?",(request.id,)).fetchone():
                raise ConflictError("execution attempt ID already used")
            blob=self.store._put(canonical(asdict(request)))
            db.execute("INSERT INTO attempts(id,session,epoch,revision,cell,state,request_blob) VALUES(?,?,?,?,?,?,?)",
                       (request.id,session_id,request.epoch,request.revision_id,request.cell_id,"queued",blob))
    def start(self,request):
        with self.store._writer() as db:
            if db.execute("UPDATE attempts SET state='running' WHERE id=? AND state='queued'",(request.id,)).rowcount!=1:
                raise ConflictError("attempt not queued")
    def finish(self,record):
        if record.state not in _TERMINAL: raise ContractError("terminal record required")
        data=record.to_dict()
        with self.store._writer() as db:
            row=db.execute("SELECT * FROM attempts WHERE id=?",(record.request.id,)).fetchone()
            if row is None or row["state"] not in ("queued","running") or row["record_blob"] is not None:
                raise ConflictError("attempt already terminal or missing")
            if row["session"]!=record.session_id or canonical(asdict(record.request))!=self.store.get_blob(row["request_blob"]):
                raise IntegrityError("attempt record identity mismatch")
            blob=self.store._put(canonical(data))
            db.execute("UPDATE attempts SET state=?,record_blob=? WHERE id=?",(record.state,blob,record.request.id))
    def recover_unfinished(self,owner):
        if owner.handle is None: raise ConflictError("exclusive execution ownership required for recovery")
        with self.store._connect() as db:
            rows=list(db.execute("SELECT * FROM attempts WHERE state IN ('queued','running')"))
        for row in rows:
            request=ExecutionRequest(**strict_loads(self.store.get_blob(row["request_blob"])))
            state="cancelled" if row["state"]=="queued" else "kernel_lost"
            record=empty_record(SimpleNamespace(id=row["session"]),request,state,
                                "service restarted; unresolved attempt not replayed")
            self.finish(record)
        return len(rows)
    def history(self,notebook_id=None,session_id=None):
        with self.store._connect() as db:
            rows=list(db.execute("SELECT a.* FROM attempts a JOIN revisions r ON r.id=a.revision WHERE (? IS NULL OR r.notebook=?) AND (? IS NULL OR a.session=?) ORDER BY a.seq",
                                 (notebook_id,notebook_id,session_id,session_id)))
        result=[]
        for row in rows:
            request=strict_loads(self.store.get_blob(row["request_blob"]))
            if (request["id"]!=row["id"] or request["epoch"]!=row["epoch"] or request["revision_id"]!=row["revision"] or request["cell_id"]!=row["cell"]):
                raise IntegrityError("execution request mismatch")
            record=None
            if row["record_blob"]:
                record=strict_loads(self.store.get_blob(row["record_blob"]),max_bytes=self.store.limits.artifact_bytes)
                if (record["request"]!=request or record["session_id"]!=row["session"] or record["state"]!=row["state"]
                    or digest(record["outputs"],"execution-output-v1")!=record["output_digest"]):
                    raise IntegrityError("execution record mismatch")
            result.append({"sequence":row["seq"],"request":request,"state":row["state"],
                           "session_id":row["session"],"record":record})
        return result
