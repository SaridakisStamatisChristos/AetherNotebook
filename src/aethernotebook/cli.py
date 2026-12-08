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
    s = sub("serve"); s.add_argument("--port",type=int,default=0); s.add_argument("--no-browser",action="store_true"); s.add_argument("--interpreter",action="append",default=[],metavar="NAME=PATH")
    return p

def main(argv=None):
    a = parser().parse_args(argv)
    try:
        if a.command == "doctor":
            result = NotebookService().doctor()
            print(json.dumps(result,indent=2,ensure_ascii=True))
            return 0 if result["kernel_available"] and result["asset_available"] else 5
        if a.command == "verify-bundle":
            from .bundles import verify_bundle,read_bundle
            print(json.dumps(verify_bundle(read_bundle(a.path)),indent=2))
            return 0
        if a.command == "serve":
            from .workbench import serve
            serve(a.project,port=a.port,open_browser=not a.no_browser,interpreters=a.interpreter)
            return 0
        w = Workspace.open(a.project)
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
        print(json.dumps(result,ensure_ascii=True,indent=2,allow_nan=False))
        return 0
    except (ContractError,OSError) as exc:
        print(json.dumps({"error":type(exc).__name__,"message":str(exc)},ensure_ascii=True),file=sys.stderr)
        return 4 if isinstance(exc,IntegrityError) else 5 if isinstance(exc,OSError) else 2

if __name__ == "__main__":
    raise SystemExit(main())
