import importlib.metadata as md
import importlib.util
import platform
import sys
from dataclasses import asdict
from importlib.resources import files
from .limits import Limits

class NotebookService:
    """Shared application boundary. Construction has no kernel side effects."""
    def __init__(self, limits: Limits | None = None):
        self.limits = limits or Limits()

    def doctor(self):
        names = ("nbformat", "jupyter-client", "ipykernel", "nbclient", "pydantic", "markdown-it-py", "Pillow", "matplotlib")
        inventory = {}
        for name in names:
            try:
                inventory[name] = md.version(name)
            except md.PackageNotFoundError:
                inventory[name] = None
        kernel = importlib.util.find_spec("ipykernel") is not None
        return {"python": sys.version, "executable": sys.executable,
                "platform": f"{platform.system()} {platform.release()}", "machine": platform.machine(),
                "packages": inventory, "kernel_available": kernel,
                "kernel_diagnostic": "available (not launched)" if kernel else "ipykernel not installed in this interpreter",
                "formats": ["ipynb-v4"], "limits": asdict(self.limits),
                "asset_available": files("aethernotebook").joinpath("assets", "base.css").is_file(),
                "features": {"doctor": True, "execution": True, "workbench": True},
                "sandboxed": False, "automatic_downloads": False}
