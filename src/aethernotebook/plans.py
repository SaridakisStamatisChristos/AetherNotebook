"""Frozen source, typed parameters and immutable declared input identities."""
from dataclasses import dataclass
import json
from pathlib import Path,PureWindowsPath
import re
from .canonical import canonical,digest,require_fields,ContractError,sha256,strict_loads
from .contracts import check_id
from .limits import Limits
from .store import IntegrityError

_HASH=re.compile(r"[0-9a-f]{64}\Z")
def _hash(value):
    if type(value) is not str or not _HASH.fullmatch(value):
        raise ContractError("invalid SHA-256 digest")
    return value

def input_name(name):
    if (type(name) is not str or not name or len(name.encode("utf-8"))>240
        or name in (".","..") or any(c in name for c in "/\\:\x00") or name.rstrip(" .")!=name
        or PureWindowsPath(name).is_reserved()):
        raise ContractError("input name must be a portable single filename")
    return name

@dataclass(frozen=True,slots=True)
class InputArtifact:
    name:str
    sha256:str
    size:int
    def __post_init__(self):
        input_name(self.name)
        _hash(self.sha256)
        if type(self.size) is not int or self.size<0:
            raise ContractError("invalid input size")
    def to_dict(self): return {"name":self.name,"sha256":self.sha256,"size":self.size}

@dataclass(frozen=True,slots=True,init=False)
class RunPlan:
    schema_version:int
    revision_id:str
    source_digest:str
    environment_fingerprint:str
    order:tuple[str,...]
    _parameters:bytes
    inputs:tuple[InputArtifact,...]
    seed:int|None
    cell_timeout:int
    run_timeout:int
    error_policy:str
    def __init__(self,revision_id,source_digest,environment_fingerprint,order,
                 parameters=None,inputs=(),seed=None,cell_timeout=120,run_timeout=3600,
                 error_policy="stop",schema_version=1,*,limits=Limits()):
        if type(schema_version) is not int or schema_version!=1:
            raise ContractError("unsupported plan version")
        for value in (revision_id,source_digest,environment_fingerprint): _hash(value)
        if type(order) not in (tuple,list) or len(order)>limits.cells:
            raise ContractError("invalid execution order")
        for cell_id in order: check_id(cell_id)
        if len(set(order))!=len(order): raise ContractError("duplicate cell in run order")
        params={} if parameters is None else parameters
        if type(params) is not dict: raise ContractError("parameters must be a finite JSON object")
        encoded=canonical(params,limits)
        if len(encoded)>limits.source_bytes//2: raise ContractError("parameter byte budget exceeded")
        if type(inputs) not in (tuple,list) or len(inputs)>limits.cells or any(type(a) is not InputArtifact for a in inputs):
            raise ContractError("invalid declared input list")
        if len({a.name.casefold() for a in inputs})!=len(inputs):
            raise ContractError("duplicate or case-colliding input name")
        if sum(a.size for a in inputs)>limits.artifact_bytes:
            raise ContractError("declared inputs exceed quota")
        if seed is not None and (type(seed) is not int or not 0<=seed<=2**32-1):
            raise ContractError("seed must be uint32 or absent")
        if type(cell_timeout) is not int or not 1<=cell_timeout<=limits.cell_timeout:
            raise ContractError("invalid cell timeout")
        if type(run_timeout) is not int or not 1<=run_timeout<=3600:
            raise ContractError("invalid run timeout (maximum 3600 seconds)")
        if error_policy not in ("stop","continue"): raise ContractError("invalid error policy")
        for key,value in locals().copy().items():
            if key in ("schema_version","revision_id","source_digest","environment_fingerprint","seed",
                       "cell_timeout","run_timeout","error_policy"):
                object.__setattr__(self,key,value)
        object.__setattr__(self,"order",tuple(order))
        object.__setattr__(self,"inputs",tuple(sorted(inputs,key=lambda x:x.name)))
        object.__setattr__(self,"_parameters",encoded)
    @property
    def parameters(self): return json.loads(self._parameters)
    def to_dict(self):
        return {"schema_version":self.schema_version,"revision_id":self.revision_id,
                "source_digest":self.source_digest,"environment_fingerprint":self.environment_fingerprint,
                "order":list(self.order),"parameters":self.parameters,"inputs":[a.to_dict() for a in self.inputs],
                "seed":self.seed,"cell_timeout":self.cell_timeout,"run_timeout":self.run_timeout,"error_policy":self.error_policy}
    @property
    def id(self): return digest(self.to_dict(),"run-plan-v1")
    @classmethod
    def from_dict(cls,obj,*,limits=Limits()):
        require_fields(obj,("schema_version","revision_id","source_digest","environment_fingerprint","order",
                            "parameters","inputs","seed","cell_timeout","run_timeout","error_policy"))
        if type(obj["parameters"]) is not dict or type(obj["inputs"]) is not list:
            raise ContractError("invalid internal plan fields")
        artifacts=[]
        for a in obj["inputs"]:
            require_fields(a,("name","sha256","size"))
            artifacts.append(InputArtifact(**a))
        return cls(**{**obj,"inputs":artifacts},limits=limits)

def declare_input_bytes(store,name,data):
    name=input_name(name)
    if type(data) is not bytes:
        raise ContractError("input artifact must be bytes")
    artifact=InputArtifact(name,sha256(data),len(data))
    with store._writer() as db:
        hash_value=store._put(data)
        db.execute("INSERT OR IGNORE INTO inputs VALUES(?,?,?)",(name,hash_value,len(data)))
    return artifact

def declare_input(store,name,path):
    with Path(path).open("rb") as f:
        data=f.read(store.limits.artifact_bytes+1)
    if len(data)>store.limits.artifact_bytes: raise ContractError("input exceeds quota")
    return declare_input_bytes(store,name,data)

def validate_inputs(store,inputs):
    for a in inputs:
        with store._connect() as db:
            row=db.execute("SELECT size FROM inputs WHERE name=? AND hash=?",(a.name,a.sha256)).fetchone()
        if row is None or row[0]!=a.size or len(store.get_blob(a.sha256))!=a.size:
            raise IntegrityError(f"unregistered or altered input: {a.name}")

def validate_plan(workspace,plan,approval):
    if type(plan) is not RunPlan: raise ContractError("RunPlan required")
    plan=RunPlan.from_dict(plan.to_dict(),limits=workspace.limits)
    doc,env=workspace._approved(plan.revision_id,approval,"clean")
    if doc.source_digest!=plan.source_digest or env.fingerprint!=plan.environment_fingerprint:
        raise ContractError("plan source or environment differs from approval")
    if tuple(c.id for c in doc.ordered_cells if c.kind=="code")!=plan.order:
        raise ContractError("plan is not exact document code order")
    validate_inputs(workspace.store,plan.inputs)
    return doc,env

def bootstrap_source(plan):
    # JSON serialization + repr of the entire JSON string prevents parameter
    # strings from becoming Python source. Names are not variable interpolation.
    encoded=canonical(plan.parameters).decode()
    names=canonical({a.name:"inputs/"+a.name for a in plan.inputs}).decode()
    lines=["import json as _aether_json",
           "parameters = _aether_json.loads("+repr(encoded)+")",
           "inputs = _aether_json.loads("+repr(names)+")",
           "del _aether_json"]
    if plan.seed is not None:
        lines += ["import random as _aether_random","_aether_random.seed("+str(plan.seed)+")",
                  "del _aether_random","try:","    import numpy as _aether_np",
                  "except ImportError:","    pass","else:","    _aether_np.random.seed("+str(plan.seed)+")",
                  "    del _aether_np"]
    return "\n".join(lines)
