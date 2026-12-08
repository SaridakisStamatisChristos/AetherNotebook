import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from .canonical import ContractError, strict_loads
from .service import NotebookService
from .store import IntegrityError
from .workspace import Workspace

def parser():
    p = argparse.ArgumentParser(prog="aethernotebook")
    p.add_argument("--project",default=".",help="explicit local project root")
    subs = p.add_subparsers(dest="command",required=True)
    def sub(name):
        s = subs.add_parser(name)
        s.add_argument("--json",action="store_true",help="machine-readable JSON (also the default)")
        return s
    sub("doctor")
    sub("new").add_argument("--notebook-id")
    s = sub("import"); s.add_argument("path"); s.add_argument("--notebook-id")
    sub("list")
    for cmd in ("inspect","validate"):
        sub(cmd).add_argument("revision")
    s = sub("edit"); s.add_argument("revision"); s.add_argument("operation_json",help="JSON file describing an edit")
    sub("history").add_argument("notebook")
    s = sub("diff"); s.add_argument("before"); s.add_argument("after")
    s = sub("restore"); s.add_argument("revision"); s.add_argument("--expected-head",required=True)
    s = sub("search"); s.add_argument("revision"); s.add_argument("query")
    s = sub("export"); s.add_argument("revision"); s.add_argument("path"); s.add_argument("--format",choices=["ipynb","raw","py","html"],default="ipynb"); s.add_argument("--run-id")
    s = sub("bundle"); s.add_argument("run_id"); s.add_argument("path")
    sub("verify-bundle").add_argument("path")
    sub("import-bundle").add_argument("path")
    sub("verify").add_argument("path")
    sub("gallery")
    sub("example").add_argument("identifier")
    sub("environments")
    for cmd in ("run","replay"):
        s = sub(cmd); s.add_argument("revision" if cmd=="run" else "run_id")
        s.add_argument("--allow-code-execution",action="store_true")
        s.add_argument("--interpreter",help="explicit local Python executable")
        if cmd=="run":
            s.add_argument("--parameters-json",default="{}")
            s.add_argument("--input",action="append",default=[],metavar="NAME=PATH")
            s.add_argument("--seed",type=int)
            s.add_argument("--cell-timeout",type=int)
            s.add_argument("--run-timeout",type=int,default=3600)
            s.add_argument("--error-policy",choices=["stop","continue"],default="stop")
        else:
            s.add_argument("--atol",type=float,default=0.0); s.add_argument("--rtol",type=float,default=0.0)
    s = sub("compare"); s.add_argument("reference"); s.add_argument("candidate")
    s.add_argument("--atol",type=float,default=0.0); s.add_argument("--rtol",type=float,default=0.0)
    sub("runs")
    sub("inspect-run").add_argument("run_id")
    s = sub("serve"); s.add_argument("--port",type=int,default=0); s.add_argument("--no-browser",action="store_true"); s.add_argument("--interpreter",action="append",default=[],metavar="NAME=PATH")
    return p

def main(argv=None):
    a = parser().parse_args(argv)
    try:
        if a.command == "doctor":
            result = NotebookService().doctor()
            print(json.dumps(result,indent=2,ensure_ascii=True))
            return 0 if result["kernel_available"] and result["asset_available"] else 5
        if a.command in ("verify-bundle","verify"):
            from .bundles import verify_bundle,read_bundle
            print(json.dumps(verify_bundle(read_bundle(a.path)),indent=2))
            return 0
        if a.command == "serve":
            from .workbench import serve
            serve(a.project,port=a.port,open_browser=not a.no_browser,interpreters=a.interpreter)
            return 0
        w = Workspace.open(a.project)
        code = 0
        if a.command == "new": result = asdict(w.new(a.notebook_id))
        elif a.command == "import": result = asdict(w.import_notebook(a.path,notebook_id=a.notebook_id))
        elif a.command == "list": result = w.store.list_documents()
        elif a.command == "inspect": result = w.inspect(a.revision)
        elif a.command == "validate": result = w.validate(a.revision)
        elif a.command == "edit":
            with Path(a.operation_json).open("rb") as f: operation = strict_loads(f.read(w.limits.import_bytes+1),w.limits)
            result = asdict(w.edit(a.revision,operation))
        elif a.command == "history": result = [asdict(r) for r in w.history(a.notebook)]
        elif a.command == "diff": result = w.diff(a.before,a.after)
        elif a.command == "restore": result = asdict(w.restore(a.revision,expected_head=a.expected_head))
        elif a.command == "search": result = w.search(a.revision,a.query)
        elif a.command == "export": result = w.export(a.revision,a.path,format=a.format,run_id=a.run_id)
        elif a.command == "bundle": result = w.export_bundle(a.run_id,a.path)
        elif a.command == "import-bundle": result = w.import_bundle(a.path)
        elif a.command == "environments": result = w.environments.candidates()
        elif a.command == "gallery":
            from .gallery import catalog
            result = catalog()
        elif a.command == "example":
            from .gallery import open_example
            rev,defaults = open_example(w,a.identifier)
            result = {"revision":asdict(rev),"defaults":{**defaults,"inputs":[x.to_dict() for x in defaults["inputs"]]}}
        elif a.command == "runs": result = w.runs.list()
        elif a.command == "inspect-run": result = w.runs.get(a.run_id).to_dict()
        elif a.command == "compare":
            from .replay import ComparisonPolicy
            result = w.compare_runs(a.reference,a.candidate,ComparisonPolicy(a.atol,a.rtol))
            code = 0 if result["equal"] else 4
        elif a.command in ("run","replay"):
            if not a.allow_code_execution: raise ContractError("explicit --allow-code-execution required")
            env="local-python"
            if a.interpreter:
                env="cli-python"; w.environments.register(env,a.interpreter)
            try:
                revision=a.revision if a.command=="run" else w.runs.get(a.run_id).plan.revision_id
                approval=w.approve_execution(revision,environment=env,mode="clean",allow_code_execution=True)
                if a.command=="run":
                    inputs=[]
                    for item in a.input:
                        name,sep,path=item.partition("=")
                        if not sep or not name or not path: raise ContractError("input must be NAME=PATH")
                        inputs.append(w.declare_input(name,path))
                    params=strict_loads(a.parameters_json.encode("utf-8"),w.limits)
                    plan=w.freeze_plan(revision,approval,parameters=params,inputs=inputs,seed=a.seed,cell_timeout=a.cell_timeout,run_timeout=a.run_timeout,error_policy=a.error_policy)
                    run=w.run_clean(plan,approval); result=run.to_dict(); code=0 if run.state=="succeeded" else 3
                else:
                    from .replay import ComparisonPolicy
                    result=w.replay(a.run_id,approval,ComparisonPolicy(a.atol,a.rtol));code=0 if result["equal"] else 4
            finally: w.close()
        print(json.dumps(result,ensure_ascii=True,indent=2,allow_nan=False))
        return code
    except (ContractError,OSError) as exc:
        print(json.dumps({"error":type(exc).__name__,"message":str(exc)},ensure_ascii=True),file=sys.stderr)
        return 4 if isinstance(exc,IntegrityError) else 5 if isinstance(exc,OSError) else 2

if __name__ == "__main__":
    raise SystemExit(main())
