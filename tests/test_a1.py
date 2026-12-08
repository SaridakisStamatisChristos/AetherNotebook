from dataclasses import asdict
from importlib.resources import files
import pytest
from aethernotebook.limits import Limits
from aethernotebook.service import NotebookService

def test_doctor_is_inert(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("diagnostics must not launch code")
    monkeypatch.setattr("subprocess.Popen", forbidden)
    result = NotebookService().doctor()
    assert result["asset_available"] and result["kernel_available"]
    assert result["sandboxed"] is False
    assert result["automatic_downloads"] is False
    assert result["limits"] == asdict(Limits())
    assert files("aethernotebook").joinpath("assets", "base.css").read_text()

def test_missing_kernel(monkeypatch):
    monkeypatch.setattr("importlib.util.find_spec", lambda name: None)
    result = NotebookService().doctor()
    assert not result["kernel_available"]
    assert "not installed" in result["kernel_diagnostic"]

def test_limits():
    assert Limits(cells=1, live_kernels=4).cells == 1
    for kwargs in ({"cells":1001}, {"live_kernels":5}, {"source_bytes":0}, {"cells":True}):
        with pytest.raises(ValueError):
            Limits(**kwargs)
