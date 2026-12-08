import json
from pathlib import Path
import nbformat
import pytest
from aethernotebook.canonical import ContractError, sha256
from aethernotebook.notebook_io import import_bytes, export_bytes
from aethernotebook.limits import Limits

def fixture(minor=5):
    cells = [
        {"cell_type":"markdown","metadata":{"foreign":{"x":True}},"source":["# α\r\n","\n"]},
        {"cell_type":"code","metadata":{"trusted":True},"source":["    x=2\n","\n"],"execution_count":7,
         "outputs":[{"output_type":"display_data","metadata":{},"data":{"text/html":"<script>bad()</script>",
                   "application/json":{"x":[1,2]}, "text/plain":["one\n","two"]}}]},
        {"cell_type":"raw","metadata":{},"source":"<script>never</script>"}]
    if minor == 5:
        for i,c in enumerate(cells):
            c["id"] = f"cell-{i}"
    return {"nbformat":4,"nbformat_minor":minor,"metadata":{"kernelspec":{
        "name":"untrusted","display_name":"Untrusted","argv":["bad-command"]}}, "cells":cells}

def raw(obj):
    return json.dumps(obj,ensure_ascii=False).encode()

def test_roundtrip_preserves_source_outputs_and_raw():
    original = raw(fixture())
    result = import_bytes(original)
    assert result.original == original and result.raw_sha256 == sha256(original)
    assert result.document.ordered_cells[0].source == "# α\r\n\n"
    assert result.document.ordered_cells[1].source == "    x=2\n\n"
    assert result.document.ordered_cells[1].execution_count == 7
    assert result.document.ordered_cells[1].imported_outputs[0]["data"]["text/html"] == "<script>bad()</script>"
    out = export_bytes(result.document)
    nb = nbformat.reads(out.decode(), as_version=4)
    nbformat.validate(nb)
    second = import_bytes(out)
    assert second.document.content_digest == result.document.content_digest
    assert second.raw_sha256 != result.raw_sha256

def test_legacy_migration():
    src = fixture(4)
    a = import_bytes(raw(src))
    b = import_bytes(raw(src))
    assert len(a.migrated_ids) == 3 and a.migrated_ids == b.migrated_ids
    assert a.document.content_digest == import_bytes(export_bytes(a.document)).document.content_digest

def test_reject_duplicate_missing_future_and_invalid_mime():
    obj = fixture()
    obj["cells"][1]["id"] = obj["cells"][0]["id"]
    with pytest.raises(ContractError): import_bytes(raw(obj))
    obj = fixture()
    del obj["cells"][1]["id"]
    with pytest.raises(ContractError): import_bytes(raw(obj))
    obj = fixture()
    obj["nbformat_minor"] = 6
    with pytest.raises(ContractError): import_bytes(raw(obj))
    obj = fixture()
    obj["cells"][1]["outputs"][0]["data"]["image/png"] = "not valid!"
    with pytest.raises(ContractError): import_bytes(raw(obj))
    with pytest.raises(ContractError): import_bytes(raw(fixture()),limits=Limits(import_bytes=32))

def test_import_is_inert(monkeypatch,tmp_path):
    marker = tmp_path/"marker"
    obj = fixture()
    obj["cells"][1]["source"] = f"open({str(marker)!r},'w').write('unsafe')"
    def forbidden(*args,**kwargs): raise AssertionError("import launched subprocess")
    monkeypatch.setattr("subprocess.Popen",forbidden)
    result = import_bytes(raw(obj))
    export_bytes(result.document)
    assert not marker.exists()
