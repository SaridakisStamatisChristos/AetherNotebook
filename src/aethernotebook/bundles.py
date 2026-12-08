"""Portable inert evidence archives. Integrity is not a digital signature or trust grant."""
import io
import re
import stat
import zipfile
from dataclasses import asdict
from pathlib import Path,PureWindowsPath
from .canonical import canonical,strict_loads,digest,sha256,require_fields,ContractError
from .contracts import NotebookDocument,check_id
from .plans import RunPlan
from .provenance import _TERMINAL
from .notebook_io import export_bytes,import_bytes
from .publication import report_bytes
from .store import IntegrityError,ConflictError,atomic_write
from .limits import Limits

_MAX_ARCHIVE=128*1024**2
_MAX_FILES=4096
_HASH=re.compile(r"[0-9a-f]{64}\Z")
def _hash(value):
    if type(value) is not str or not _HASH.fullmatch(value): raise IntegrityError("invalid digest")
    return value

def _safe_name(name):
    if type(name) is not str or len(name.encode("utf-8"))>240 or "\\" in name or "\x00" in name:
        raise IntegrityError("unsafe archive entry")
    parts=name.split("/")
    if any(not p or p in (".","..") or any(c in p for c in ':<>|"?*') or p.rstrip(" .")!=p or PureWindowsPath(p).is_reserved() for p in parts):
        raise IntegrityError("unsafe archive path")
    return name

def _budget(limits):return min(limits.artifact_bytes,_MAX_ARCHIVE)

def bundle_bytes(workspace,run_id):
    run=workspace.runs.get(run_id)
    rev,doc=workspace.store.read(run.plan.revision_id)
    entries={}
    chain=[]
    while True:
        r,d=workspace.store.read(rev.id)
        manifest=asdict(r);manifest["parent_ids"]=list(r.parent_ids)
        prefix="revisions/"+r.id
        entries[prefix+"/document.json"]=canonical(d.to_dict())
        original=workspace.store.original(r.id)
        if original is not None:entries[prefix+"/original.ipynb"]=original
        chain.append({"revision":manifest,"document":prefix+"/document.json","original":prefix+"/original.ipynb" if original is not None else None})
        if not r.parent_ids:break
        rev=workspace.store.read(r.parent_ids[0])[0]
        if len(chain)>=1000:raise ContractError("bundle revision ancestry budget exceeded")
    entries["notebook.ipynb"]=export_bytes(doc,limits=workspace.limits)
    entries["run.json"]=canonical(run.manifest)
    records=[]
    for record in run.records:
        name="records/"+record["request"]["id"]+".json"
        entries[name]=canonical(record);records.append(name)
    input_entries=[]
    for artifact in run.plan.inputs:
        name="inputs/"+artifact.sha256
        entries[name]=workspace.store.get_blob(artifact.sha256)
        input_entries.append({**artifact.to_dict(),"entry":name})
    entries["report.html"]=report_bytes(workspace,run.plan.revision_id,run_id=run.id)
    payload={"schema_version":1,"notebook_id":doc.notebook_id,"head":run.plan.revision_id,
             "run_id":run.id,"revisions":list(reversed(chain)),"records":records,"inputs":input_entries,
             "files":{k:{"sha256":sha256(v),"size":len(v)} for k,v in sorted(entries.items())}}
    manifest={**payload,"manifest_digest":digest(payload,"evidence-bundle-v1")}
    entries["manifest.json"]=canonical(manifest)
    if len(entries)>_MAX_FILES or sum(map(len,entries.values()))>_budget(workspace.limits):
        raise ContractError("bundle budget exceeded")
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as z:
        for name,value in sorted(entries.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.external_attr=(stat.S_IFREG|0o600)<<16
            z.writestr(info,value)
    if stream.tell()>_budget(workspace.limits):raise ContractError("archive byte budget exceeded")
    return stream.getvalue()

def _read_archive(data,limits):
    if type(data) is not bytes or len(data)>_budget(limits):raise IntegrityError("archive byte budget exceeded")
    try:
        with zipfile.ZipFile(io.BytesIO(data),"r") as z:
            infos=z.infolist()
            if len(infos)>_MAX_FILES:raise IntegrityError("too many archive entries")
            seen=set();total=0
            for i in infos:
                name=_safe_name(i.filename); folded=name.casefold()
                if folded in seen:raise IntegrityError("duplicate or case-colliding archive entry")
                seen.add(folded)
                mode=(i.external_attr>>16)&0o170000
                if i.is_dir() or mode not in (0,stat.S_IFREG) or i.flag_bits&1:
                    raise IntegrityError("nonregular or encrypted archive entry")
                if i.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                    raise IntegrityError("unsupported archive compression")
                if i.file_size>max(1,i.compress_size)*200:raise IntegrityError("archive compression ratio exceeded")
                total+=i.file_size
                if total>_budget(limits):raise IntegrityError("expanded archive budget exceeded")
            result={}
            for i in infos:
                with z.open(i) as f: content=f.read(i.file_size+1)
                if len(content)!=i.file_size:raise IntegrityError("archive size mismatch")
                result[i.filename]=content
            return result
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,OSError) as exc:raise IntegrityError("invalid ZIP archive") from exc

def _verify(data,limits):
    entries=_read_archive(data,limits)
    def read(name):
        if name not in entries:raise IntegrityError("missing archive entry")
        return strict_loads(entries[name],limits,max_bytes=_budget(limits))
    manifest=read("manifest.json")
    require_fields(manifest,("schema_version","notebook_id","head","run_id","revisions","records","inputs","files","manifest_digest"))
    body={k:v for k,v in manifest.items() if k!="manifest_digest"}
    if type(manifest["schema_version"]) is not int or manifest["schema_version"]!=1 or digest(body,"evidence-bundle-v1")!=manifest["manifest_digest"]:
        raise IntegrityError("bundle manifest digest or version mismatch")
    check_id(manifest["notebook_id"]);check_id(manifest["run_id"]);_hash(manifest["head"])
    if type(manifest["files"]) is not dict or set(manifest["files"])!=set(entries)-{"manifest.json"}:
        raise IntegrityError("manifest entry set mismatch")
    for name,expected in manifest["files"].items():
        require_fields(expected,("sha256","size"))
        if type(expected["size"]) is not int or expected["size"]!=len(entries[name]) or expected["sha256"]!=sha256(entries[name]):
            raise IntegrityError("archive entry hash/size mismatch: "+name)
    expected_names={"notebook.ipynb","run.json","report.html","manifest.json"}
    revisions=[];previous=None
    for item in manifest["revisions"]:
        require_fields(item,("revision","document","original"))
        r=item["revision"];require_fields(r,("id","parent_ids","content_digest","source_digest","created_at","event_id"))
        _hash(r["id"]);check_id(r["event_id"])
        if r["parent_ids"]!=([previous] if previous else []):raise IntegrityError("revision ancestry mismatch")
        if item["document"]!="revisions/"+r["id"]+"/document.json":raise IntegrityError("revision entry identity mismatch")
        doc=NotebookDocument.from_dict(read(item["document"]),limits=limits)
        if (doc.notebook_id!=manifest["notebook_id"] or doc.content_digest!=r["content_digest"] or doc.source_digest!=r["source_digest"] or
            digest({"parents":r["parent_ids"],"content":r["content_digest"],"source":r["source_digest"],"created_at":r["created_at"],"event_id":r["event_id"]},"revision-v1")!=r["id"]):
            raise IntegrityError("revision content identity mismatch")
        expected_names.add(item["document"])
        original=None
        if item["original"] is not None:
            if item["original"]!="revisions/"+r["id"]+"/original.ipynb":raise IntegrityError("original entry identity mismatch")
            original=entries[item["original"]];import_bytes(original,limits=limits)
            expected_names.add(item["original"])
        revisions.append((r,doc,original));previous=r["id"]
    if not revisions or previous!=manifest["head"]:raise IntegrityError("missing head ancestry")
    doc=revisions[-1][1]
    if export_bytes(doc,limits=limits)!=entries["notebook.ipynb"]:raise IntegrityError("normalized notebook mismatch")
    run=read("run.json");plan=RunPlan.from_dict(run["plan"],limits=limits)
    if (run["id"]!=manifest["run_id"] or plan.revision_id!=manifest["head"] or plan.source_digest!=doc.source_digest or
        plan.id!=run["plan_digest"] or plan.environment_fingerprint!=run["environment"]["fingerprint"] or
        tuple(c.id for c in doc.ordered_cells if c.kind=="code")!=plan.order):
        raise IntegrityError("run plan identity mismatch")
    if run["state"] not in _TERMINAL|{"partial","environment_error"}:raise IntegrityError("nonterminal run")
    if [(c["cell_id"],c["kind"]) for c in run["cells"]]!=[(c.id,c.kind) for c in doc.ordered_cells]:
        raise IntegrityError("run cell order mismatch")
    records=[];ids=set();bycell={c.id:c for c in doc.ordered_cells}
    for path in manifest["records"]:
        record=read(path);req=record["request"];rid=req["id"];check_id(rid);check_id(req["epoch"])
        cell=bycell.get(req["cell_id"])
        if (rid in ids or path!="records/"+rid+".json" or record["session_id"]!=run["id"] or req["revision_id"]!=plan.revision_id or
            cell is None or cell.kind!="code" or req["source"]!=cell.source or req["source_digest"]!=cell.source_digest or
            record["state"] not in _TERMINAL or digest(record["outputs"],"execution-output-v1")!=record["output_digest"]):
            raise IntegrityError("attempt evidence identity mismatch")
        records.append(record);ids.add(rid);expected_names.add(path)
    matches=[(c["cell_id"],c["request_id"],c["state"],c["output_digest"]) for c in run["cells"] if c.get("request_id")]
    if matches!=[(r["request"]["cell_id"],r["request"]["id"],r["state"],r["output_digest"]) for r in records]:
        raise IntegrityError("run and attempt references mismatch")
    if len(manifest["inputs"])!=len(plan.inputs):raise IntegrityError("declared input count mismatch")
    for artifact,item in zip(plan.inputs,manifest["inputs"]):
        require_fields(item,("name","sha256","size","entry"))
        if {k:item[k] for k in ("name","sha256","size")}!=artifact.to_dict() or item["entry"]!="inputs/"+artifact.sha256:
            raise IntegrityError("input identity mismatch")
        raw=entries[item["entry"]]
        if sha256(raw)!=artifact.sha256 or len(raw)!=artifact.size:raise IntegrityError("input hash mismatch")
        expected_names.add(item["entry"])
    if expected_names!=set(entries):raise IntegrityError("unreferenced archive entries")
    if run.get("original_raw_sha256")!=(sha256(revisions[-1][2]) if revisions[-1][2] is not None else None):
        raise IntegrityError("original import provenance mismatch")
    return manifest,entries,revisions,run,records

def verify_bundle(data,*,limits=Limits()):
    try:
        manifest,_,_,run,records=_verify(data,limits)
    except (KeyError,TypeError,IndexError,AttributeError,ContractError) as exc:
        if isinstance(exc,IntegrityError):raise
        raise IntegrityError("invalid bundle: "+str(exc)) from exc
    return {"verified":True,"manifest_digest":manifest["manifest_digest"],"run_id":run["id"],"state":run["state"],
            "revision":manifest["head"],"records":len(records),"archive_sha256":sha256(data),
            "trust":"integrity only; no code execution or authenticity guarantee"}

def read_bundle(path,*,limits=Limits()):
    with Path(path).open("rb") as f:return f.read(_budget(limits)+1)

def import_bundle(workspace,data):
    verify_bundle(data,limits=workspace.limits)
    m,entries,revisions,run,records=_verify(data,workspace.limits)
    s=workspace.store
    # Ingest only fully validated data; SQLite publication is atomic.
    with s._writer() as db:
        if db.execute("SELECT 1 FROM heads WHERE notebook=?",(m["notebook_id"],)).fetchone():
            raise ConflictError("notebook already exists; import into a fresh project or different notebook")
        for r,doc,raw in revisions:
            blob=s._put(canonical(doc.to_dict())); original=s._put(raw) if raw is not None else None
            db.execute("INSERT INTO revisions(id,notebook,parent,manifest,document_blob,original_blob) VALUES(?,?,?,?,?,?)",
                       (r["id"],doc.notebook_id,r["parent_ids"][0] if r["parent_ids"] else None,canonical(r),blob,original))
        for item in m["inputs"]:
            h=s._put(entries[item["entry"]]);db.execute("INSERT OR IGNORE INTO inputs VALUES(?,?,?)",(item["name"],h,item["size"]))
        for rec in records:
            req=rec["request"]; request_blob=s._put(canonical(req)); record_blob=s._put(canonical(rec))
            db.execute("INSERT INTO attempts(id,session,epoch,revision,cell,state,request_blob,record_blob) VALUES(?,?,?,?,?,?,?,?)",
                       (req["id"],rec["session_id"],req["epoch"],req["revision_id"],req["cell_id"],rec["state"],request_blob,record_blob))
        db.execute("INSERT INTO runs(id,revision,state,plan_blob,environment_blob,started_at,manifest_blob) VALUES(?,?,?,?,?,?,?)",
                   (run["id"],m["head"],run["state"],s._put(canonical(run["plan"])),s._put(canonical(run["environment"])),run["started_at"],s._put(canonical(run))))
        db.execute("INSERT INTO heads VALUES(?,?)",(m["notebook_id"],m["head"]))
    return {"revision":m["head"],"run_id":run["id"],"state":run["state"],"trusted":False,"manifest_digest":m["manifest_digest"]}

def export_bundle(workspace,run_id,path):
    data=bundle_bytes(workspace,run_id)
    result=verify_bundle(data,limits=workspace.limits)
    atomic_write(Path(path),data)
    return {**result,"path":str(path)}
