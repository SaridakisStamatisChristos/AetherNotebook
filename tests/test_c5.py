import base64,io,time,json,math
from pathlib import Path
import nbformat
from nbclient import NotebookClient
from PIL import Image
import pytest
from aethernotebook import Workspace
from aethernotebook.gallery import catalog,open_example
from aethernotebook.notebook_io import export_bytes

def records(run):
    return [out for record in run.records for out in record["outputs"]]

def close(a,b,tol):
    if type(b) is bool or type(b) is str: assert a==b and type(a) is type(b)
    elif type(b) is dict:
        assert set(a)==set(b)
        for k in b: close(a[k],b[k],tol)
    elif type(b) is list:
        assert len(a)==len(b)
        for x,y in zip(a,b): close(x,y,tol)
    else: assert math.isclose(a,b,abs_tol=tol,rel_tol=0)

@pytest.mark.parametrize("entry",catalog(),ids=lambda x:x["id"])
def test_scientific_gallery(entry,tmp_path,record_property):
    with Workspace.open(tmp_path/"p") as w:
        rev,kw=open_example(w,entry["id"])
        nb=nbformat.reads(export_bytes(w.document(rev.id)).decode(),as_version=4)
        nbformat.validate(nb)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        started=time.monotonic()
        result=w.run_clean(w.freeze_plan(rev.id,a,**kw),a)
        record_property("baseline_seconds",time.monotonic()-started)
        assert result.state==entry["expected_state"],result.manifest
        outputs=records(result); ref=entry["reference"]
        js=[o["data"]["application/json"] for o in outputs if "application/json" in o.get("data",{})]
        if "json" in ref: close(js[-1],ref["json"],ref.get("atol",1e-10))
        if "text" in ref:
            texts=[o.get("text",o.get("data",{}).get("text/plain")) for o in outputs]
            assert ref["text"] in texts,texts
        if ref.get("png"):
            png=next(o["data"]["image/png"] for o in outputs if "image/png" in o.get("data",{}))
            with Image.open(io.BytesIO(base64.b64decode(png))) as img:
                assert img.format=="PNG" and img.width>100
                img.verify()
        if ref.get("error"):
            assert any(o.get("ename")==ref["error"] for o in outputs)
            assert result.manifest["cells"][-1]["state"]=="skipped_after_failure"
        if ref.get("statistical"):
            assert abs(js[-1]["mean"]-.5)<.02
            assert abs(js[-1]["variance"]-1/12)<.01
            assert w.replay(result.id,a)["status"]=="exact"
        if entry["id"] in {"NB01","NB02","NB04","NB06","NB07","NB10","NB12","NB15"}:
            independent=NotebookClient(nb,timeout=60,allow_errors=True,kernel_name="python3",
                                       resources={"metadata":{"path":str(tmp_path)}}).execute()
            other=[o for c in independent.cells if c.cell_type=="code" for o in c.outputs]
            if "json" in ref:
                vals=[o.data["application/json"] for o in other if "application/json" in o.get("data",{})]
                close(vals[-1],ref["json"],ref.get("atol",1e-10))
            if ref.get("png"): assert any("image/png" in o.get("data",{}) for o in other)
            if ref.get("error"): assert any(o.get("ename")==ref["error"] for o in other)
            if entry["id"]=="NB01": assert other[-1].data["text/plain"]=="5"

def test_catalog_is_complete_and_inert():
    c=catalog()
    assert len(c)==18 and len({x["id"] for x in c})==18
    assert {x["expected_state"] for x in c}=={"succeeded","error"}
