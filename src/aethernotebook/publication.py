"""Deterministic inert interchange and self-contained scientific report publication."""
import ast
import json
from pathlib import Path
from .canonical import ContractError,sha256
from .notebook_io import export_bytes
from .render import esc,render_cell,text_block
from .rich_output import render_outputs
from .store import atomic_write

REPORT_CSP="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-src 'none'; object-src 'none'"
REPORT_CSS="""body{font-family:system-ui,sans-serif;color:#24354a;background:#f4f7fb;max-width:1000px;margin:2rem auto;padding:0 1rem}
header,article{background:white;border:1px solid #d5deea;border-radius:8px;margin:1rem 0;padding:1.2rem}h1,h2,h3{color:#24354a}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3f8;padding:.8rem;border-radius:5px}
img{max-width:100%;height:auto}.math{vertical-align:middle;max-height:4rem}.table-scroll{overflow:auto}table{border-collapse:collapse}td,th{border:1px solid #cbd6e3;padding:.45rem}.error{border-left:4px solid #ad3232;padding:.6rem}.badge{font-weight:bold;font-size:.85rem}.warning{color:#80520a}a{color:#295d99}"""

def script_bytes(document):
    sections=["# -*- coding: utf-8 -*-\n# AetherNotebook export: explicitly inspect before executing.\n"
              "# Ordinary Python only; notebook display semantics, cell parameters and live state are not reproduced.\n"]
    warnings=[]
    for cell in document.ordered_cells:
        marker="\n# %% ["+cell.kind+"] id="+cell.id+"\n"
        source=cell.source
        if cell.kind!="code":
            sections.append(marker+"".join("# "+line+"\n" for line in source.split("\n")))
            continue
        try: ast.parse(source,filename="cell-"+cell.id)
        except (SyntaxError,ValueError):
            warnings.append({"cell_id":cell.id,"reason":"nonstandard or invalid Python (including IPython magics); original source commented out"})
            sections.append(marker+"# UNSUPPORTED CODE — not executed by this script\n"+"".join("# "+line+"\n" for line in source.split("\n")))
        else:sections.append(marker+source+("\n" if not source.endswith("\n") else ""))
    return "".join(sections).encode("utf-8"),warnings

def report_bytes(workspace,revision_id,*,run_id=None):
    revision,document=workspace.store.read(revision_id)
    run=workspace.runs.get(run_id) if run_id else None
    if run and run.plan.revision_id!=revision_id: raise ContractError("run belongs to a different source revision")
    sections=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="'+esc(REPORT_CSP)+'"><title>AetherNotebook scientific report</title><style>'+REPORT_CSS+'</style></head><body>',
              "<header><h1>AetherNotebook scientific report</h1><p>Notebook "+esc(document.notebook_id)+"</p><p>Revision "+esc(revision.id)+"</p><p>Source digest "+esc(revision.source_digest)+"</p>"]
    original=workspace.store.original(revision_id)
    sections.append("<p>Original import SHA-256: "+esc(sha256(original) if original is not None else "not imported")+"</p>")
    sections.append("<p>Normalized document digest: "+esc(document.content_digest)+"</p>")
    if run:
        sections.append('<p class="badge">Clean run: '+esc(run.state)+'</p><p>Run ID: '+esc(run.id)+'</p><p>Plan digest: '+esc(run.plan.id)+'</p>')
        sections.append("<details><summary>Frozen plan and environment provenance</summary>"+text_block(json.dumps(run.manifest,indent=2,ensure_ascii=False),"json")+"</details>")
    else: sections.append('<p class="warning">No clean run selected. Imported and prior execution outputs are historical, not verified current results.</p>')
    sections.append('<p>Approved local Python is arbitrary user-permission code, not sandboxed. This static report executes no notebook code.</p></header>')
    records={r["request"]["cell_id"]:r for r in run.records} if run else {}
    states={c["cell_id"]:c["state"] for c in run.manifest["cells"]} if run else {}
    status={c["cell_id"]:c for c in workspace.output_status(revision_id)["cells"]} if not run else {}
    for i,cell in enumerate(document.ordered_cells,1):
        sections.append('<article><h2>Cell '+str(i)+" · "+esc(cell.kind)+" · "+esc(cell.id)+"</h2>"+render_cell(cell,limits=workspace.limits))
        if cell.kind=="code":
            if run:
                rec=records.get(cell.id)
                sections.append('<p class="badge">'+esc(states.get(cell.id,"not_run"))+'</p>')
                if rec:
                    sections.append("<p>Output digest: "+esc(rec["output_digest"])+"</p>")
                    if rec["omitted_events"]:sections.append('<p class="warning">Truncated evidence: '+str(rec["omitted_events"])+' events omitted.</p>')
                    sections.append(render_outputs(rec["outputs"],limits=workspace.limits))
            else:
                current=status.get(cell.id,{})
                sections.append('<p class="badge">'+esc(current.get("badge","not_run"))+' · unverified or historical</p>')
                sections.append(render_outputs(current.get("outputs",[]),limits=workspace.limits))
        sections.append("</article>")
    sections.append("</body></html>")
    result="".join(sections).encode("utf-8")
    if len(result)>workspace.limits.artifact_bytes: raise ContractError("report exceeds artifact quota")
    return result

def export(workspace,revision_id,path,*,format="ipynb",run_id=None):
    document=workspace.document(revision_id); warnings=[]
    if format=="ipynb": data=export_bytes(document,limits=workspace.limits)
    elif format=="raw":
        data=workspace.store.original(revision_id)
        if data is None:raise ContractError("no original import available")
    elif format=="py":data,warnings=script_bytes(document)
    elif format=="html":data=report_bytes(workspace,revision_id,run_id=run_id)
    else:raise ContractError("unsupported export format")
    atomic_write(Path(path),data)
    return {"path":str(path),"format":format,"sha256":sha256(data),"warnings":warnings}
