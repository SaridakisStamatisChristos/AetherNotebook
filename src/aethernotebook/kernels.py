"""Owned loopback kernel lifecycle. No imported kernelspec is ever consulted."""
from pathlib import Path
import tempfile
import threading
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager, KernelSpec
from .canonical import ContractError
from .contracts import new_id
from .environments import KernelEnvironment, approve_environment
from .limits import Limits

class KernelFailure(ContractError):
    pass

class _ApprovedSpec(KernelSpecManager):
    def __init__(self, executable):
        super().__init__()
        self.executable = executable
    def get_kernel_spec(self,kernel_name):
        if kernel_name != "aether-approved-python":
            raise KernelFailure("only program-generated approved Python spec is allowed")
        return KernelSpec(argv=[self.executable,"-I","-m","ipykernel_launcher","-f","{connection_file}"],
                          display_name="Aether approved Python",language="python",env={},
                          interrupt_mode="signal",metadata={})

class KernelSession:
    def __init__(self,environment,cwd,*,limits=Limits(),session_id=None):
        if type(environment) is not KernelEnvironment:
            raise KernelFailure("approved environment required")
        self.environment = environment
        self.cwd = Path(cwd).resolve(strict=True)
        if not self.cwd.is_dir():
            raise KernelFailure("kernel working directory must exist")
        self.limits = limits
        self.id = session_id or new_id()
        self.epoch = new_id()
        self.lifecycle = "new"
        self._manager = None
        self._client = None
        self._temp = None
        self._lifecycle_lock = threading.RLock()
        self._execution_lock = threading.Lock()
        self._projection_lock = threading.RLock()

    def start(self):
        with self._lifecycle_lock:
            if self.lifecycle != "new":
                raise KernelFailure("session cannot be started twice")
            self.lifecycle = "starting"
            try:
                current = approve_environment(self.environment.executable,allow_probe=True,limits=self.limits)
                if current.fingerprint != self.environment.fingerprint:
                    raise KernelFailure("environment fingerprint changed; renew approval")
                self._temp = tempfile.TemporaryDirectory(prefix="aether-kernel-")
                connection = str(Path(self._temp.name)/"connection.json")
                self._manager = KernelManager(kernel_name="aether-approved-python",
                                              kernel_spec_manager=_ApprovedSpec(self.environment.executable),
                                              connection_file=connection,transport="tcp",ip="127.0.0.1",
                                              autorestart=False)
                self._manager.start_kernel(cwd=str(self.cwd))
                self._client = self._manager.blocking_client()
                self._client.start_channels()
                self._client.wait_for_ready(timeout=self.limits.startup_timeout)
                if not self._manager.is_alive():
                    raise KernelFailure("kernel died during startup")
                self.lifecycle = "ready"
                return self
            except BaseException as exc:
                self.close()
                self.lifecycle = "failed"
                if isinstance(exc,(KeyboardInterrupt,SystemExit)):
                    raise
                raise KernelFailure(f"kernel startup failed: {type(exc).__name__}: {exc}") from exc

    def is_alive(self):
        return bool(self._manager is not None and self.lifecycle=="ready" and self._manager.is_alive())

    def close(self):
        with self._lifecycle_lock:
            self.lifecycle = "closing"
            try:
                if self._client is not None:
                    self._client.stop_channels()
            finally:
                try:
                    if self._manager is not None and self._manager.has_kernel:
                        self._manager.shutdown_kernel(now=True)
                finally:
                    self._client = None
                    self._manager = None
                    if self._temp is not None:
                        self._temp.cleanup()
                        self._temp = None
                    self.lifecycle = "closed"

    def __enter__(self):
        return self.start()

    def __exit__(self,*args):
        self.close()

class KernelPool:
    """Single process owner; bounded live sessions."""
    def __init__(self,*,limits=Limits()):
        self.limits=limits
        self._lock=threading.RLock()
        self._sessions={}
    def start(self,environment,cwd):
        with self._lock:
            if len(self._sessions)>=self.limits.live_kernels:
                raise KernelFailure("live kernel limit reached")
            s=KernelSession(environment,cwd,limits=self.limits).start()
            self._sessions[s.id]=s
            return s
    def get(self,session_id):
        with self._lock:
            if session_id not in self._sessions:
                raise KernelFailure("unknown session")
            return self._sessions[session_id]
    def shutdown(self,session_id):
        with self._lock:
            self.get(session_id).close()
            del self._sessions[session_id]
    def close(self):
        with self._lock:
            for sid in list(self._sessions):
                self.shutdown(sid)
