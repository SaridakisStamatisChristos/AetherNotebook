"""Fresh-kernel execution and immutable manifest/attempt references."""
from dataclasses import dataclass,replace
import json
import math
import time
from .canonical import canonical,strict_loads,sha256,ContractError
from .contracts import Cell,new_id
from .execution import ExecutionRequest,execute,utc_now
from .kernels import KernelSession,KernelFailure
from .plans import RunPlan,validate_plan,bootstrap_source
from .input_provenance import stage_inputs, end_inputs, end_environment
from .store import contained,atomic_write,IntegrityError,ConflictError

@dataclass(frozen=True,slots=True)
class RunRecord:
    _manifest:bytes
    _records:tuple[bytes,...]
    @property
    def manifest(self): return json.loads(self._manifest)
    @property
    def id(self): return self.manifest["id"]
    @property
    def state(self): return self.manifest["state"]
    @property
    def records(self): return [json.loads(r) for r in self._records]
    @property
    def plan(self): return RunPlan.from_dict(self.manifest["plan"])
    def to_dict(self): return {"manifest":self.manifest,"records":self.records}

class RunHistory:
    def __init__(self,store,attempts):
        self.store=store
        self.attempts=attempts
    def begin(self,run_id,plan,env,started_at):
        with self.store._writer() as db:
            p=self.store._put(canonical(plan.to_dict()))
            e=self.store._put(canonical(env.to_dict()))
            db.execute("INSERT INTO runs(id,revision,state,plan_blob,environment_blob,started_at) VALUES(?,?,?,?,?,?)",
                       (run_id,plan.revision_id,"running",p,e,started_at))
    def finish(self,manifest):
        with self.store._writer() as db:
            row=db.execute("SELECT * FROM runs WHERE id=?",(manifest["id"],)).fetchone()
            if row is None or row["state"]!="running" or row["manifest_blob"]:
                raise ConflictError("run already terminal or missing")
            if canonical(manifest["plan"])!=self.store.get_blob(row["plan_blob"]):
                raise IntegrityError("run plan differs from frozen plan")
            blob=self.store._put(canonical(manifest))
            db.execute("UPDATE runs SET state=?,manifest_blob=? WHERE id=?",(manifest["state"],blob,manifest["id"]))
        return self.get(manifest["id"])
    def get(self,run_id):
        with self.store._connect() as db:
            row=db.execute("SELECT * FROM runs WHERE id=?",(run_id,)).fetchone()
        if row is None or not row["manifest_blob"]:
            raise IntegrityError("unknown or unfinished run")
        raw=self.store.get_blob(row["manifest_blob"])
        manifest=strict_loads(raw,max_bytes=self.store.limits.artifact_bytes)
        plan=RunPlan.from_dict(manifest["plan"],limits=self.store.limits)
        if (manifest["id"]!=run_id or manifest["state"]!=row["state"] or plan.id!=manifest["plan_digest"]
            or canonical(plan.to_dict())!=self.store.get_blob(row["plan_blob"])
            or canonical(manifest["environment"])!=self.store.get_blob(row["environment_blob"])):
            raise IntegrityError("run manifest mismatch")
        attempts=self.attempts.history(session_id=run_id)
        mapping={a["request"]["id"]:a for a in attempts}
        records=[]
        for c in manifest["cells"]:
            if c.get("request_id"):
                entry=mapping.pop(c["request_id"],None)
                if (not entry or not entry["record"] or entry["request"]["revision_id"]!=plan.revision_id
                    or entry["request"]["cell_id"]!=c["cell_id"] or entry["state"]!=c["state"]
                    or entry["record"]["output_digest"]!=c["output_digest"]):
                    raise IntegrityError("run attempt evidence mismatch")
                records.append(canonical(entry["record"]))
        if mapping: raise IntegrityError("unreferenced attempts within run")
        return RunRecord(raw,tuple(records))
    def list(self):
        with self.store._connect() as db:
            return [{"id":r["id"],"revision_id":r["revision"],"state":r["state"],"started_at":r["started_at"]}
                    for r in db.execute("SELECT * FROM runs ORDER BY seq")]
    def recover_unfinished(self):
        with self.store._connect() as db:
            rows=list(db.execute("SELECT * FROM runs WHERE state='running'"))
        for row in rows:
            plan=RunPlan.from_dict(strict_loads(self.store.get_blob(row["plan_blob"])),limits=self.store.limits)
            env=strict_loads(self.store.get_blob(row["environment_blob"]))
            doc=self.store.read(plan.revision_id)[1]
            attempts=self.attempts.history(session_id=row["id"])
            by_cell={a["request"]["cell_id"]:a for a in attempts}
            cells=[]
            for c in doc.ordered_cells:
                a=by_cell.get(c.id)
                if a and a["record"]:
                    cells.append({"cell_id":c.id,"kind":c.kind,"state":a["state"],"request_id":a["request"]["id"],
                                  "output_digest":a["record"]["output_digest"]})
                else:
                    cells.append({"cell_id":c.id,"kind":c.kind,
                                  "state":"skipped_noncode" if c.kind!="code" else "skipped_after_recovery"})
            self.finish({"schema_version":1,"id":row["id"],"state":"kernel_lost","plan":plan.to_dict(),
                         "plan_digest":plan.id,"environment":env,"started_at":row["started_at"],"finished_at":utc_now(),
                         "cells":cells,"bootstrap":None,"diagnostic":"service restarted; no automatic replay",
                         "warnings":["live Python state was not recovered"]})
        return len(rows)

def run_clean(w,plan,approval,*,interrupt=None,on_event=None):
    doc,env=validate_plan(w,plan,approval)
    original=w.store.original(plan.revision_id)
    original_hash=sha256(original) if original is not None else None
    with w._runtime_lock:
        if len(w._queues)+w._clean_active>=w.limits.live_kernels:
            raise KernelFailure("live kernel limit reached")
        w._ensure_owner()
        w._clean_active+=1
    run_id=new_id()
    started=utc_now()
    start=time.monotonic()
    session=None
    cwd=None
    staged=[]
    final_inputs=[]
    environment_end=None
    bootstrap=None
    diagnostic=None
    attempted={}
    state="error"
    try:
        w.runs.begin(run_id,plan,env,started)
    except BaseException:
        with w._runtime_lock: w._clean_active-=1
        raise
    try:
        cwd=contained(w.root,"workspace/runs/"+run_id)
        cwd.mkdir(parents=True,exist_ok=False)
        staged=stage_inputs(w.store,plan.inputs,cwd)
        session=KernelSession(env,cwd,limits=w.limits,session_id=run_id).start()
        remaining=plan.run_timeout-(time.monotonic()-start)
        if remaining<=0: raise KernelFailure("run budget exhausted during startup")
        boot=Cell(new_id(),"code",bootstrap_source(plan),limits=w.limits)
        req=replace(ExecutionRequest.for_cell(plan.revision_id,boot,session.epoch,
                    timeout=min(plan.cell_timeout,max(1,math.ceil(remaining)))),store_history=False)
        bootstrap=execute(session,req,allow_code_execution=True,interrupt=interrupt).to_dict()
        if hasattr(session,"projection"): session.projection.clear(boot.id)
        if bootstrap["state"]!="succeeded":
            state=bootstrap["state"]
            diagnostic="parameter/bootstrap execution failed"
        else:
            state="succeeded"
            for c in doc.ordered_cells:
                if c.kind!="code": continue
                remaining=plan.run_timeout-(time.monotonic()-start)
                if interrupt is not None and interrupt.is_set():
                    state="cancelled"
                    diagnostic="run cancellation requested"
                    break
                if remaining<=0:
                    state="timed_out"
                    diagnostic="run deadline expired"
                    break
                if not session.is_alive():
                    state="kernel_lost"
                    diagnostic="kernel unavailable; no replay"
                    break
                req=ExecutionRequest.for_cell(plan.revision_id,c,session.epoch,
                                              timeout=min(plan.cell_timeout,max(1,math.ceil(remaining))))
                w.executions.submit(run_id,req)
                w.executions.start(req)
                record=execute(session,req,allow_code_execution=True,interrupt=interrupt,
                               on_event=(lambda event:on_event(c.id,event)) if on_event else None)
                w.executions.finish(record)
                attempted[c.id]={"cell_id":c.id,"kind":c.kind,"state":record.state,
                                 "request_id":req.id,"output_digest":record.output_digest}
                if record.state!="succeeded" or record.omitted_events:
                    state="partial" if plan.error_policy=="continue" else ("partial" if record.omitted_events and record.state=="succeeded" else record.state)
                    if record.state not in ("error","succeeded") or plan.error_policy=="stop":
                        break
    except Exception as exc:
        state="environment_error" if session is None else "protocol_error"
        diagnostic=f"{type(exc).__name__}: {exc}"
    finally:
        try:
            if session is not None: session.close()
        except Exception as exc:
            state="protocol_error"
            diagnostic=f"kernel shutdown failed: {type(exc).__name__}"
        finally:
            if cwd is not None and staged:
                final_inputs=end_inputs(plan.inputs,cwd,w.limits)
            environment_end=end_environment(env,w.limits)
    cells=[]
    for c in doc.ordered_cells:
        cells.append(attempted.get(c.id,{"cell_id":c.id,"kind":c.kind,
                     "state":"skipped_noncode" if c.kind!="code" else "skipped_after_failure"}))
    try:
        return w.runs.finish({"schema_version":1,"id":run_id,"state":state,"plan":plan.to_dict(),
                          "plan_digest":plan.id,"environment":env.to_dict(),"started_at":started,"finished_at":utc_now(),
                          "cells":cells,"bootstrap":bootstrap,"diagnostic":diagnostic,
                          "original_raw_sha256":original_hash,"cwd_policy":"fresh project workspace/runs/<run_id>",
                          "input_start":staged,"input_end":final_inputs,"environment_end":environment_end,
                          "warnings":["arbitrary Python may read undeclared inputs or mutate the local environment",
                                      "fresh process, not an OS sandbox",
                                      "seed helpers do not control all random generators"]})
    finally:
        with w._runtime_lock: w._clean_active-=1
