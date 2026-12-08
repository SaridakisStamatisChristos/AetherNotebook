"""Declared input copies, whitelist-only environment observations and tamper diagnostics."""
from .canonical import sha256
from .environments import approve_environment,_file_sha
from .store import contained,atomic_write,IntegrityError

def stage_inputs(store,artifacts,cwd):
    directory=contained(cwd,"inputs")
    directory.mkdir(exist_ok=False)
    result=[]
    for a in artifacts:
        raw=store.get_blob(a.sha256)
        if len(raw)!=a.size: raise IntegrityError(f"input size changed: {a.name}")
        target=contained(cwd,"inputs/"+a.name)
        atomic_write(target,raw)
        # Re-read published copy, independently verify against frozen digest.
        actual=target.read_bytes()
        if sha256(actual)!=a.sha256 or len(actual)!=a.size:
            raise IntegrityError(f"staged input failed integrity: {a.name}")
        result.append({**a.to_dict(),"relative_path":"inputs/"+a.name,"verified":True})
    return result

def end_inputs(artifacts,cwd,limits):
    result=[]
    for a in artifacts:
        try:
            path=contained(cwd,"inputs/"+a.name)
            with path.open("rb") as f: data=f.read(limits.artifact_bytes+1)
            if len(data)>limits.artifact_bytes:
                result.append({"name":a.name,"status":"oversized"})
                continue
            actual=sha256(data)
            result.append({"name":a.name,"sha256":actual,"size":len(data),
                           "status":"unchanged" if actual==a.sha256 and len(data)==a.size else "modified"})
        except Exception as exc:
            result.append({"name":a.name,"status":"missing_or_unreadable","diagnostic":type(exc).__name__})
    return result

def end_environment(environment,limits):
    try:
        if _file_sha(environment.executable)!=environment.binary_sha256:
            return {"status":"changed_binary","fingerprint":None}
        current=approve_environment(environment.executable,allow_probe=True,limits=limits)
        return {"status":"unchanged" if current.fingerprint==environment.fingerprint else "changed",
                "fingerprint":current.fingerprint,"inventory":current.to_dict()}
    except Exception as exc:
        return {"status":"unavailable","fingerprint":None,"diagnostic":type(exc).__name__}
