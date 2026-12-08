"""Interpreter discovery is inert. Explicit approval permits executing a local probe."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from .canonical import ContractError, digest, strict_loads
from .limits import Limits

class EnvironmentError(ContractError):
    pass

_PROBE = """
import importlib.metadata as m, importlib.util as u, json, platform, sys
packages = sorted({(d.metadata.get('Name',''),d.version) for d in m.distributions()})
print(json.dumps({'version':sys.version,'platform':platform.system()+' '+platform.release(),
'machine':platform.machine(),'packages':packages,'kernel':u.find_spec('ipykernel') is not None,
'executable':sys.executable},ensure_ascii=True))
"""

def executable_path(path):
    # Keep a venv's final interpreter symlink: resolving it to the base Python
    # would silently select a different package environment.
    p = Path(os.path.abspath(os.path.expanduser(os.fspath(path))))
    if not p.is_file():
        raise EnvironmentError("interpreter path is not a local file")
    return str(p)

def _file_sha(path):
    h = hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

@dataclass(frozen=True,slots=True)
class KernelEnvironment:
    executable: str
    version: str
    platform: str
    machine: str
    packages: tuple[tuple[str,str],...]
    binary_sha256: str
    fingerprint: str

    def to_dict(self):
        return {"executable":self.executable,"version":self.version,"platform":self.platform,
                "machine":self.machine,"packages":[list(p) for p in self.packages],
                "binary_sha256":self.binary_sha256,"fingerprint":self.fingerprint}

def approve_environment(path, *, allow_probe=False, limits=Limits()):
    if allow_probe is not True:
        raise EnvironmentError("explicit permission required to probe a local executable")
    executable = executable_path(path)
    try:
        # The approved executable is arbitrary local code; this is not isolation.
        result = subprocess.run([executable,"-I","-c",_PROBE],capture_output=True,
                                timeout=limits.startup_timeout,check=True)
        data = strict_loads(result.stdout,limits)
        if not data["kernel"]:
            raise EnvironmentError("ipykernel not installed in selected interpreter")
        if not os.path.samefile(executable,data["executable"]):
            raise EnvironmentError("probe executable does not match selected path")
        packages = tuple(tuple(p) for p in data["packages"])
        binary = _file_sha(executable)
        payload = {"executable":executable,"version":data["version"],"platform":data["platform"],
                   "machine":data["machine"],"packages":[list(p) for p in packages],"binary_sha256":binary}
        return KernelEnvironment(executable,data["version"],data["platform"],data["machine"],packages,binary,
                                 digest(payload,"environment-v1"))
    except EnvironmentError:
        raise
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        raise EnvironmentError(f"interpreter probe failed: {type(exc).__name__}") from exc

class EnvironmentRegistry:
    def __init__(self):
        self._paths = {"local-python":executable_path(sys.executable)}
    def register(self,name,path):
        if type(name) is not str or not name or name=="local-python":
            raise EnvironmentError("invalid environment name")
        self._paths[name] = executable_path(path)
    def candidates(self):
        return dict(self._paths)
    def approve(self,name,*,allow_probe=False,limits=Limits()):
        try:
            path = self._paths[name]
        except KeyError as exc:
            raise EnvironmentError("unknown registered environment") from exc
        return approve_environment(path,allow_probe=allow_probe,limits=limits)
