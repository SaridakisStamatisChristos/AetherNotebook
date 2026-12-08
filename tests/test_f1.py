import json,subprocess,sys,random
from pathlib import Path
import nbformat
from aethernotebook import Workspace
from aethernotebook.notebook_io import export_bytes,import_bytes

def cli(root,*args,code=0):
    p=subprocess.run([sys.executable,"-m","aethernotebook.cli","--project",str(root),*args],capture_output=True,text=True,cwd=root.parent)
    assert p.returncode==code,(p.stdout,p.stderr)
    return json.loads(p.stdout if code in (0,3,4) and p.stdout else p.stderr)

def test_cli_sdk_real_clean_replay(tmp_path):
    root=tmp_path/"project"
    n=nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("print(6*7)")])
    path=tmp_path/"input.ipynb";nbformat.write(n,path)
    rev=cli(root,"import",str(path))["id"]
    cli(root,"run",rev,code=2)
    run=cli(root,"run",rev,"--allow-code-execution")
    assert run["manifest"]["state"]=="succeeded"
    rid=run["manifest"]["id"]
    assert cli(root,"replay",rid,"--allow-code-execution")["equal"]
    dest=tmp_path/"evidence.zip";cli(root,"bundle",rid,str(dest))
    cli(root,"verify",str(dest))
    with Workspace.open(root) as w:
        assert w.runs.get(rid).records[0]["outputs"][0]["text"].strip()=="42"

def test_random_exact_source_and_identity():
    rng=random.Random(8317)
    for _ in range(40):
        src="".join(rng.choice(["a"," ","\n","\r","\t","π","λ"]) for _ in range(rng.randrange(1,100)))
        n=nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(src)])
        r=import_bytes(nbformat.writes(n).encode())
        again=import_bytes(export_bytes(r.document),notebook_id=r.document.notebook_id)
        assert r.document.to_dict()==again.document.to_dict()
