"""Local-only HTTP workbench. Explicit authorization is not an OS sandbox."""
from dataclasses import asdict
import base64
import hmac
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from importlib.resources import files
import json
import secrets
import threading
from .canonical import canonical,strict_loads,require_fields,ContractError
from .contracts import Cell,NotebookDocument
from .notebook_io import import_bytes
from .render import render_cell
from .publication import REPORT_CSP,REPORT_CSS
from .store import ConflictError,IntegrityError
from .workspace import Workspace

ASSETS={"/":("index.html","text/html; charset=utf-8"),"/base.css":("base.css","text/css; charset=utf-8"),"/app.js":("app.js","application/javascript; charset=utf-8")}
CSP="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src data: 'self'; frame-src 'self' about:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

def revision_json(revision):
    return {**asdict(revision),"parent_ids":list(revision.parent_ids)}

def project_document(revision,doc):
    return {"revision":revision_json(revision),"notebook_id":doc.notebook_id,"cells":[{"id":c.id,"kind":c.kind,"source":c.source} for c in doc.ordered_cells]}

def compose_document(base,cells,limits,prior=None):
    """Client edits only source projection; preserve original typed metadata server-side."""
    if type(cells) is not list or len(cells)>limits.cells:raise ContractError("invalid editor cells")
    existing={c.id:c for c in base.ordered_cells}
    if prior is not None:existing.update({c.id:c for c in prior.ordered_cells})
    result=[]
    for item in cells:
        require_fields(item,("id","kind","source"),("duplicate_of",))
        old=existing.get(item["id"]); original=old or existing.get(item.get("duplicate_of"))
        if original:
            same=old is not None and old.kind==item["kind"] and old.source==item["source"]
            result.append(Cell(item["id"],item["kind"],item["source"],original.metadata,
                         original.attachments if item["kind"]!="code" else {},
                         old.imported_outputs if same else [],old.execution_count if same else None,limits=limits))
        else:result.append(Cell(item["id"],item["kind"],item["source"],limits=limits))
    return NotebookDocument(base.notebook_id,result,base.metadata,limits=limits)

def safe_frame(content):
    from .render import esc
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'+esc(REPORT_CSP)+'"><style>'+REPORT_CSS+'body{margin:0;padding:.4rem;background:white}pre{margin:.25rem 0}figure{margin:.3rem 0}</style></head><body>'+content+'</body></html>'

class Workbench:
    def __init__(self,workspace):
        self.w=workspace
        workspace._ensure_owner()
        self.lock=threading.RLock()
        from .interactive_ui import InteractiveController
        self.interactive=InteractiveController(workspace)
        from .research_ui import ResearchController
        self.research=ResearchController(workspace)
    def document(self,revision):
        rev,doc=self.w.store.read(revision)
        return project_document(rev,doc)
    def compose_draft(self,base,p):
        prior=None
        draft=p.get("draft_id")
        if draft and any(d["id"]==draft for d in self.w.store.drafts(base.notebook_id)):
            old_base,prior=self.w.store.recover(draft)
            if old_base!=p["revision"]:raise ConflictError("draft base differs from editor base")
        return compose_document(base,p["cells"],self.w.limits,prior)
    def dispatch(self,action,p):
        w=self.w
        if type(p) is not dict:raise ContractError("API payload must be an object")
        if action=="list":return {"notebooks":[{"id":n,"revision":r} for n,r in w.store.list_documents()]}
        if action=="new":return self.document(w.new().id)
        if action=="open":return self.document(p["revision"])
        if action=="import":
            try: raw=base64.b64decode(p["data"],validate=True)
            except (ValueError,TypeError) as exc:raise ContractError("invalid upload encoding") from exc
            from .contracts import new_id
            result=import_bytes(raw,notebook_id=new_id(),limits=w.limits)
            return self.document(w.store.save(result.document,expected_head=None,original=raw).id)
        if action=="save":
            r,base=w.store.read(p["revision"])
            doc=self.compose_draft(base,p)
            draft=p.get("draft_id")
            if draft:w.store.autosave(draft,doc,base_revision=r.id)
            if w.store.head(base.notebook_id)!=r.id:raise ConflictError("Head changed. Your draft is retained; reload or compare before saving.")
            rev=r if doc.content_digest==r.content_digest else w.save_document(doc,expected_head=r.id)
            if draft:w.store.discard_draft(draft)
            return self.document(rev.id)
        if action=="preview":
            base=w.document(p["revision"])
            doc=compose_document(base,[p["cell"]],w.limits)
            return {"html":safe_frame(render_cell(doc.ordered_cells[0],limits=w.limits))}
        if action=="environments":return {"candidates":w.environments.candidates()}
        if action=="interactive-approve":return self.interactive.approve(p)
        if action=="interactive-run":return self.interactive.launch(p)
        if action=="interactive-status":return self.interactive.status(p)
        if action=="interactive-interrupt":return self.interactive.cancel(p)
        if action=="interactive-restart":return self.interactive.lifecycle(p,True)
        if action=="interactive-shutdown":return self.interactive.lifecycle(p,False)
        if action=="clear-output":
            sid=self.interactive._session(p["revision"])
            if sid is None:raise ContractError("no live kernel")
            w.clear_display(sid,p["cell"]);return {"cleared":True}
        if action=="input-upload":return self.research.input(p)
        if action=="input-list":return {"inputs":self.research.inputs()}
        if action=="plan-freeze":return self.research.freeze(p)
        if action=="clean-run":return self.research.launch(p)
        if action=="clean-replay":return self.research.replay(p)
        if action=="clean-status":return self.research.status(p)
        if action=="clean-interrupt":return self.research.cancel(p)
        if action=="run-detail":return self.research.detail(p)
        if action=="run-compare":
            from .replay import ComparisonPolicy
            return w.compare_runs(p["reference"],p["candidate"],ComparisonPolicy(p.get("atol",0.0),p.get("rtol",0.0)))
        if action=="download":return self.research.download(p)
        if action=="draft-save":
            base=w.document(p["revision"])
            doc=self.compose_draft(base,p)
            w.store.autosave(p["draft_id"],doc,base_revision=p["revision"])
            return {"saved":True,"content_digest":doc.content_digest,"conflict":w.store.head(doc.notebook_id)!=p["revision"]}
        if action=="draft-list":return {"drafts":w.store.drafts(p["notebook"])}
        if action=="draft-recover":
            base,doc=w.store.recover(p["draft_id"])
            if doc.notebook_id!=p["notebook"]:raise ContractError("draft notebook mismatch")
            w.store.autosave(p["new_draft_id"],doc,base_revision=base)
            rev=w.store.read(base)[0]
            return project_document(rev,doc)
        if action=="draft-discard":
            if p.get("confirmed") is not True:raise ContractError("explicit discard required")
            w.store.discard_draft(p["draft_id"]);return {"discarded":True}
        if action=="history":return {"revisions":[revision_json(x) for x in w.history(p["notebook"])]}
        if action=="revision-diff":return w.diff(p["before"],p["after"])
        if action=="revision-restore":
            if p.get("confirmed") is not True:raise ContractError("explicit restore required")
            return self.document(w.restore(p["revision"],expected_head=p["expected_head"]).id)
        if action=="project-diagnostics":
            return {"integrity":w.store.integrity(),"limits":asdict(w.limits),"capabilities":w.doctor()}
        if action=="artifact-list":
            with w.store._connect() as db:refs=sorted(w.store._references(db))
            return {"artifacts":[{"sha256":h,"size":len(w.store.get_blob(h))} for h in refs[:1000]],"total":len(refs)}
        if action=="artifact-download":
            from .research_ui import Download
            with w.store._connect() as db:
                if p["sha256"] not in w.store._references(db):raise ContractError("unknown managed artifact")
            return Download(w.store.get_blob(p["sha256"]),"application/octet-stream","artifact-"+p["sha256"]+".bin")
        if action=="gallery-list":
            from .gallery import catalog
            return {"examples":catalog()}
        if action=="gallery-open":
            from .gallery import open_example
            r,defaults=open_example(w,p["id"])
            return {"document":self.document(r.id),"parameters_json":canonical(defaults["parameters"]).decode("utf-8"),
                    "inputs":[a.to_dict() for a in defaults["inputs"]],"seed":defaults["seed"]}
        raise ContractError("unknown workbench action")
    def close(self):
        self.research.close()
        self.interactive.close()
        self.w.close()

class _Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False

class WorkbenchServer:
    def __init__(self,root,*,port=0,workspace=None):
        self.app=Workbench(workspace or Workspace.open(root))
        self.token=secrets.token_urlsafe(32)
        outer=self
        class Handler(BaseHTTPRequestHandler):
            protocol_version="HTTP/1.1"
            server_version="AetherNotebook"
            sys_version=""
            def setup(self):
                super().setup();self.connection.settimeout(30)
            def log_message(self,*args):pass  # Do not log capability tokens or user data.
            def _respond(self,status,data,mime="application/json; charset=utf-8",filename=None):
                self.send_response(status)
                self.send_header("Content-Type",mime)
                self.send_header("Content-Length",str(len(data)))
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Referrer-Policy","no-referrer")
                self.send_header("Content-Security-Policy",CSP)
                self.send_header("X-Frame-Options","DENY")
                self.send_header("Connection","close")
                if filename:self.send_header("Content-Disposition",'attachment; filename="'+filename+'"')
                self.end_headers();self.close_connection=True
                try:self.wfile.write(data)
                except (BrokenPipeError,ConnectionResetError):pass
            def _error(self,status,message):
                self._respond(status,canonical({"error":message}))
            def _host(self):
                return self.headers.get("Host")==outer.host and self.client_address[0]=="127.0.0.1"
            def do_GET(self):
                if not self._host():return self._error(403,"invalid host")
                if self.path not in ASSETS:return self._error(404,"not found")
                name,mime=ASSETS[self.path]
                self._respond(200,files("aethernotebook").joinpath("assets",name).read_bytes(),mime)
            def do_POST(self):
                if not self._host() or self.headers.get("Origin")!=outer.origin:
                    return self._error(403,"invalid origin or host")
                if not hmac.compare_digest(self.headers.get("X-Aether-Token",""),outer.token):
                    return self._error(403,"local capability required")
                if not self.path.startswith("/api/") or "/" in self.path[5:] or "?" in self.path:
                    return self._error(404,"not found")
                if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Type","").split(";")[0]!="application/json":
                    return self._error(415,"JSON request required")
                try:
                    length=int(self.headers.get("Content-Length","-1"))
                    maximum=min(32*1024**2,outer.app.w.limits.artifact_bytes)
                    if not 0<=length<=maximum:return self._error(413,"request byte budget exceeded")
                    data=self.rfile.read(length)
                    if len(data)!=length:raise ContractError("incomplete request")
                    payload=strict_loads(data,outer.app.w.limits,max_bytes=maximum)
                    result=outer.app.dispatch(self.path[5:],payload)
                    from .research_ui import Download
                    if isinstance(result,Download):
                        if len(result.data)>min(128*1024**2,outer.app.w.limits.artifact_bytes):
                            return self._error(413,"download exceeds budget")
                        return self._respond(200,result.data,result.mime,filename=result.name)
                    response=canonical(result)
                    if len(response)>maximum:return self._error(413,"response exceeds presentation budget")
                    self._respond(200,response)
                except ConflictError as exc:self._error(409,str(exc))
                except (ContractError,KeyError,TypeError,ValueError) as exc:self._error(400,str(exc))
                except (OSError,IntegrityError) as exc:self._error(500,str(exc))
                except Exception as exc:self._error(500,"local operation failed: "+type(exc).__name__)
        self.http=_Server(("127.0.0.1",port),Handler)
        self.host="127.0.0.1:"+str(self.http.server_port)
        self.origin="http://"+self.host
        self.url=self.origin+"/#"+self.token
        self.thread=None
    def start(self):
        if self.thread is not None:raise RuntimeError("already started")
        self.thread=threading.Thread(target=self.http.serve_forever,name="aether-workbench",daemon=True)
        self.thread.start();return self
    def close(self):
        if self.thread:
            self.http.shutdown();self.thread.join(10);self.thread=None
        self.http.server_close();self.app.close()
    def __enter__(self):return self.start()
    def __exit__(self,*args):self.close()

def serve(root,*,port=0,open_browser=True,interpreters=()):
    import webbrowser
    workspace=Workspace.open(root)
    for entry in interpreters:
        name,sep,path=entry.partition("=")
        if not sep:raise ContractError("interpreter registration must be NAME=PATH")
        workspace.environments.register(name,path)
    with WorkbenchServer(root,port=port,workspace=workspace) as server:
        print("AetherNotebook local workbench: "+server.origin,flush=True)
        if not open_browser: print("Private launch URL (do not share): "+server.url,flush=True)
        print("Approved Python executes with your local permissions; not sandboxed. Ctrl+C to stop.",flush=True)
        if open_browser:webbrowser.open(server.url)
        try:
            while server.thread.is_alive():server.thread.join(.5)
        except KeyboardInterrupt:pass
