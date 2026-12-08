import json
import subprocess
import sys
from pathlib import Path
import pytest
from aethernotebook import Workspace
from aethernotebook.canonical import ContractError
from aethernotebook.cli import main
from aethernotebook.notebook_io import import_bytes

def test_edits_and_diff(tmp_path):
    w = Workspace.open(tmp_path/"p")
    a = w.new("demo")
    cell_id = w.document(a.id).ordered_cells[0].id
    b = w.edit(a.id,{"action":"replace","cell_id":cell_id,"source":"  α\n\n"})
    c = w.edit(b.id,{"action":"duplicate","cell_id":cell_id})
    cells = w.document(c.id).ordered_cells
    assert len(cells)==2 and cells[0].id!=cells[1].id
    d = w.edit(c.id,{"action":"move","cell_id":cell_id,"index":1})
    assert w.document(d.id).ordered_cells[1].id==cell_id
    assert w.diff(c.id,d.id)["cells"][0]["changes"]==["moved"]
    with pytest.raises(ContractError): w.edit(d.id,{"action":"move","cell_id":cell_id,"index":100})
    assert w.store.head("demo")==d.id
    assert w.search(d.id,"α")[0]["line"]==1

def test_cli_sdk_parity(tmp_path,capsys):
    path = Path(__file__).parents[1]/"examples"/"NB01-state.ipynb"
    w = Workspace.open(tmp_path/"sdk")
    rev = w.import_notebook(path)
    assert w.validate(rev.id)["valid"]
    root = tmp_path/"cli"
    result = subprocess.run([sys.executable,"-m","aethernotebook.cli","--project",str(root),"import",str(path)],
                            cwd=tmp_path,capture_output=True,text=True,check=True)
    actual = json.loads(result.stdout)
    assert actual["content_digest"] == rev.content_digest
    assert actual["source_digest"] == rev.source_digest
    assert main(["--project",str(root),"inspect",actual["id"],"--json"])==0
    assert json.loads(capsys.readouterr().out)["imported_outputs_verified"] is False
    out = tmp_path/"out.ipynb"
    w.export_notebook(rev.id,out)
    assert import_bytes(out.read_bytes()).document.content_digest==rev.content_digest

def test_invalid_cli_preserves_revision(tmp_path,capsys):
    w = Workspace.open(tmp_path/"p")
    r = w.new("n")
    op = tmp_path/"edit.json"
    op.write_text('{"action":"delete","cell_id":"missing"}',encoding="utf-8")
    assert main(["--project",str(w.root),"edit",r.id,str(op)])==2
    assert w.store.head("n")==r.id
    assert "ContractError" in capsys.readouterr().err
