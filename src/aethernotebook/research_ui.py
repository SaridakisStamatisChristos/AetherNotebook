"""Asynchronous frozen-plan and clean replay controller for the local browser."""
from dataclasses import dataclass,field
import base64
import threading
import time
from .canonical import canonical,strict_loads,ContractError
from .contracts import new_id
from .plans import InputArtifact
from .replay import ComparisonPolicy
from .rich_output import render_outputs
from .bundles import bundle_bytes
from .publication import report_bytes,script_bytes
from .notebook_io import export_bytes

@dataclass(frozen=True)
class Download:
    data:bytes
    mime:str
    name:str

@dataclass
class CleanJob:
    id:str
    revision:str
    plan_id:str
    state:str="running"
    run_id:str|None=None
    diagnostic:str|None=None
    current_cell:str|None=None
    events:int=0
    started:float=field(default_factory=time.monotonic)
    finished:float|None=None
    cancel:threading.Event=field(default_factory=threading.Event)
    thread:threading.Thread|None=None
    report:dict|None=None
    def status(self):
        return {"id":self.id,"revision":self.revision,"plan_id":self.plan_id,"state":self.state,"run_id":self.run_id,
                "diagnostic":self.diagnostic,"current_cell":self.current_cell,"events":self.events,
                "elapsed":round((self.finished or time.monotonic())-self.started,2),"comparison":self.report}

class ResearchController:
    def __init__(self,w):
        self.w=w;self.lock=threading.RLock();self.plans={};self.jobs={}
    def input(self,p):
        try:raw=base64.b64decode(p["data"],validate=True)
        except (ValueError,TypeError) as exc:raise ContractError("invalid input upload encoding") from exc
        return self.w.declare_input_bytes(p["name"],raw).to_dict()
    def inputs(self):
        with self.w.store._connect() as db:
            return [{"name":r["name"],"sha256":r["hash"],"size":r["size"]} for r in db.execute("SELECT * FROM inputs ORDER BY name,hash")]
    def freeze(self,p):
        if p.get("approved") is not True:raise ContractError("explicit interpreter/source approval required")
        rev=p["revision"]
        params=strict_loads(p["parameters_json"].encode("utf-8"),self.w.limits)
        if type(params) is not dict:raise ContractError("parameters must be a JSON object")
        a=self.w.approve_execution(rev,environment=p["environment"],mode="clean",allow_code_execution=True)
        inputs=[InputArtifact(**x) for x in p.get("inputs",[])]
        plan=self.w.freeze_plan(rev,a,parameters=params,inputs=inputs,seed=p.get("seed"),error_policy=p.get("error_policy","stop"))
        with self.lock:
            self.plans[plan.id]=(plan,a)
            while len(self.plans)>64:self.plans.pop(next(iter(self.plans)))
        return {"id":plan.id,"canonical_plan":canonical(plan.to_dict()).decode("utf-8"),"environment":a.environment.to_dict()}
    def _launch(self,plan,approval,reference=None,policy=None):
        notebook=self.w.document(plan.revision_id).notebook_id
        with self.lock:
            prev=self.jobs.get(notebook)
            if prev and prev.state=="running":raise ContractError("clean run already active")
            self.w._approved(plan.revision_id,approval,"clean")
            job=CleanJob(new_id(),plan.revision_id,plan.id);self.jobs[notebook]=job
            def event(cell,e):
                job.current_cell=cell;job.events+=1
            def work():
                try:
                    run=self.w.run_clean(plan,approval,interrupt=job.cancel,on_event=event)
                    job.run_id=run.id
                    if reference:
                        job.report=self.w.compare_runs(reference,run.id,policy)
                    job.state=run.state
                except Exception as exc:job.state="error";job.diagnostic=str(exc)
                finally:job.finished=time.monotonic();job.current_cell=None
            job.thread=threading.Thread(target=work,daemon=True,name="aether-clean-run");job.thread.start()
            return job.status()
    def launch(self,p):
        if p.get("approved") is not True:raise ContractError("explicit clean run approval required")
        try:plan,a=self.plans[p["plan_id"]]
        except KeyError as exc:raise ContractError("unknown or expired frozen plan") from exc
        if plan.revision_id!=p["revision"]:raise ContractError("frozen plan does not match selected revision")
        return self._launch(plan,a)
    def replay(self,p):
        if p.get("approved") is not True:raise ContractError("explicit fresh replay approval required")
        reference=self.w.runs.get(p["run_id"]);plan=reference.plan
        if plan.revision_id!=p["revision"]:raise ContractError("replay requires the original current revision; restore or import its bundle")
        a=self.w.approve_execution(plan.revision_id,environment=p["environment"],mode="clean",allow_code_execution=True)
        if a.environment.fingerprint!=plan.environment_fingerprint:
            raise ContractError("environment differs from frozen plan; replay blocked")
        return self._launch(plan,a,reference.id,ComparisonPolicy(p.get("atol",0.0),p.get("rtol",0.0)))
    def status(self,p):
        notebook=self.w.document(p["revision"]).notebook_id
        job=self.jobs.get(notebook)
        runs=[r for r in self.w.runs.list() if self.w.document(r["revision_id"]).notebook_id==notebook]
        return {"job":job.status() if job else None,"runs":runs}
    def cancel(self,p):
        notebook=self.w.document(p["revision"]).notebook_id;job=self.jobs.get(notebook)
        if job and job.state=="running":job.cancel.set();return {"interrupted":True}
        return {"interrupted":False}
    def detail(self,p):
        run=self.w.runs.get(p["run_id"])
        return {"id":run.id,"state":run.state,"revision":run.plan.revision_id,
                "manifest":canonical(run.manifest).decode("utf-8"),
                "cells":[{"cell_id":r["request"]["cell_id"],"state":r["state"],"output_digest":r["output_digest"],
                          "html":render_outputs(r["outputs"],limits=self.w.limits)} for r in run.records]}
    def download(self,p):
        fmt=p["format"];rev=p["revision"]
        if fmt=="bundle":
            run=self.w.runs.get(p["run_id"])
            return Download(bundle_bytes(self.w,run.id),"application/zip","aether-evidence.zip")
        if fmt=="html":
            return Download(report_bytes(self.w,rev,run_id=p.get("run_id") or None),"text/html; charset=utf-8","aether-report.html")
        if fmt=="ipynb":
            return Download(export_bytes(self.w.document(rev),limits=self.w.limits),"application/json","notebook.ipynb")
        if fmt=="py":
            data,warnings=script_bytes(self.w.document(rev))
            return Download(data,"text/plain; charset=utf-8","notebook.py")
        raise ContractError("unknown export format")
    def close(self):
        with self.lock:
            for job in self.jobs.values():
                if job.state=="running":job.cancel.set()
            threads=[j.thread for j in self.jobs.values() if j.thread]
        for t in threads:t.join(self.w.limits.startup_timeout+self.w.limits.interrupt_grace+30)
