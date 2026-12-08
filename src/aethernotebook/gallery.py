"""Installed, editable original scientific fixtures; opening never executes code."""
from importlib.resources import files
from .canonical import strict_loads,ContractError
from .contracts import new_id
from .notebook_io import import_bytes

def catalog():
    return strict_loads(files("aethernotebook").joinpath("gallery_data","catalog.json").read_bytes())

def example(identifier):
    for entry in catalog():
        if entry["id"]==identifier: return entry
    raise ContractError("unknown example")

def open_example(workspace,identifier):
    entry=example(identifier)
    raw=files("aethernotebook").joinpath("gallery_data",entry["file"]).read_bytes()
    result=import_bytes(raw,notebook_id=new_id(),limits=workspace.limits)
    revision=workspace.store.save(result.document,expected_head=None,original=raw)
    inputs=[workspace.declare_input_bytes(name,text.encode("utf-8")) for name,text in entry["inputs"].items()]
    return revision,{"parameters":entry["parameters"],"inputs":inputs,"seed":entry["seed"]}
