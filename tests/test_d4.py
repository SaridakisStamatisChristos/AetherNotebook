import subprocess,sys
import nbformat
from aethernotebook import Workspace
from aethernotebook.contracts import NotebookDocument,Cell
from aethernotebook.publication import report_bytes,script_bytes

def test_independent_export_script_and_notebook(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev=w.save_document(NotebookDocument("n",[Cell("m","markdown","# Test α"),Cell("a","code","x=2"),Cell("b","code","print(x+3)"),Cell("r","raw","<script>")]),expected_head=None)
        script=tmp_path/"test.py"; result=w.export(rev.id,script,format="py")
        assert not result["warnings"]
        assert subprocess.check_output([sys.executable,str(script)],text=True).strip()=="5"
        nb=tmp_path/"test.ipynb";w.export(rev.id,nb)
        nbformat.validate(nbformat.read(nb,as_version=4))
        magic=NotebookDocument("n",[Cell("a","code","%time 2+3")])
        data,warnings=script_bytes(magic)
        assert warnings and b"# %time 2+3" in data
        compile(data,"export","exec")

def test_static_report_failure_and_staleness(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev=w.save_document(NotebookDocument("n",[Cell("m","markdown","$x^2$ ![remote](https://bad.invalid/x) <script>window.pwned=1</script>"),Cell("a","code","raise ValueError('bad')")]),expected_head=None)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        run=w.run_clean(w.freeze_plan(rev.id,a),a)
        report=report_bytes(w,rev.id,run_id=run.id).decode()
        assert "Clean run: error" in report and "ValueError" in report
        assert "Content-Security-Policy" in report and "data:image/png;base64," in report
        assert "<script>" not in report and 'src="https://' not in report
        revised=w.edit(rev.id,{"action":"replace","cell_id":"a","source":"2+2"})
        assert "stale" in report_bytes(w,revised.id).decode()
