"""Measured, correctness-gated scientific workloads; no fabricated timings."""
import argparse,base64,json,os,platform,sys,tempfile,time,tracemalloc,statistics
from pathlib import Path
import nbformat
import psutil
from aethernotebook import Workspace
from aethernotebook.contracts import Cell,NotebookDocument
from aethernotebook.notebook_io import import_bytes,export_bytes
from aethernotebook.outputs import OutputReducer
from aethernotebook.gallery import catalog,open_example
from aethernotebook.environments import approve_environment
from aethernotebook.kernels import KernelSession
from aethernotebook.execution import ExecutionRequest,execute
from aethernotebook.bundles import verify_bundle,read_bundle

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from test_c5 import close,records

def doc(cells=1000):
    return NotebookDocument("benchmark",[Cell(f"c{i}","code",("#"+"x"*1014+"\nprint(1)\n")) for i in range(cells)])

def import_work(root):
    d=doc()
    raw=nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(c.source,id=c.id,outputs=[nbformat.v4.new_output("stream",name="stdout",text="x"*5243)]) for c in d.ordered_cells])
    payload=nbformat.writes(raw).encode()
    got=import_bytes(payload)
    nd=got.document
    # Compare independently parsed exchange semantics rather than internal IDs.
    original=nbformat.reads(payload.decode(),as_version=4)
    roundtrip=nbformat.reads(export_bytes(nd).decode(),as_version=4)
    assert [(c.id,c.source,c.outputs) for c in original.cells]==[(c.id,c.source,c.outputs) for c in roundtrip.cells]
    return {"cells":1000,"source_bytes":sum(len(c.source.encode()) for c in original.cells),"output_text_bytes":sum(len(c.outputs[0].text.encode()) for c in original.cells),"archive_bytes":len(payload)}

def run_sources(root,sources):
    with Workspace.open(root) as w:
        rev=w.save_document(NotebookDocument("bench",[Cell(f"c{i}","code",s) for i,s in enumerate(sources)]),expected_head=None)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        result=w.run_clean(w.freeze_plan(rev.id,a),a)
        assert result.state=="succeeded",result.manifest
        return result

def start_work(root):
    root.mkdir(exist_ok=True)
    env=approve_environment(sys.executable,allow_probe=True)
    with KernelSession(env,root) as s:
        rec=execute(s,ExecutionRequest.for_cell("rev",Cell("a","code","2+3"),s.epoch),allow_code_execution=True)
        assert rec.state=="succeeded" and rec.outputs[-1]["data"]["text/plain"]=="5"
    assert not s.is_alive()
    return {"value":5,"managed_kernel_closed":True}

def small_work(root):
    r=run_sources(root,["x=0\nx+=1\nx"]+["x+=1\nx"]*99)
    vals=[int(rec["outputs"][-1]["data"]["text/plain"]) for rec in r.records]
    assert vals==list(range(1,101))
    return {"cells":100,"last":vals[-1]}

def output_work(root):
    r=OutputReducer("epoch")
    r.begin("a")
    events=[]
    for i in range(10000):
        if i%100==0:events.append({"type":"display_data","content":{"data":{"text/plain":str(i)},"metadata":{},"transient":{"display_id":str(i)}}})
        elif i%100==1:events.append({"type":"update_display_data","content":{"data":{"text/plain":str(i)},"metadata":{},"transient":{"display_id":str(i-1)}}})
        else:events.append({"type":"stream","content":{"name":"stdout","text":str(i)}})
    for event in events:r.apply("a",event,"epoch")
    out=r.outputs("a")
    expected=[str(i+1) if i%100==0 else str(i) for i in range(10000) if i%100!=1]
    assert [o.get("text",o.get("data",{}).get("text/plain")) for o in out]==expected
    return {"events":10000,"projection_items":len(out),"omitted":r.omitted}

def scientific_work(root):
    r=run_sources(root,["""import numpy as np
from scipy.integrate import solve_ivp
from IPython.display import display,Image
from io import BytesIO
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
t=np.arange(128)/128; y=np.sin(2*np.pi*8*t)
k=int(np.argmax(np.abs(np.fft.rfft(y))))
ode=solve_ivp(lambda t,y:-2*y,(0,1),[3.],rtol=1e-10,atol=1e-12)
g=np.random.default_rng(42); M=g.normal(size=(128,128)); A=M.T@M+128*np.eye(128); b=g.normal(size=128)
x=np.linalg.solve(A,b)
den=np.linalg.norm(A,np.inf)*np.linalg.norm(x,np.inf)+np.linalg.norm(b,np.inf)
res=float(np.linalg.norm(A@x-b,np.inf)/den)
assert k==8 and abs(ode.y[0,-1]-3*np.exp(-2))<1e-6 and res<1e-12
fig,ax=plt.subplots(); ax.plot(t,y); f=BytesIO(); fig.savefig(f,format='png'); plt.close(fig)
display(Image(data=f.getvalue()))
display({'application/json':{'fft_peak':k,'ode':float(ode.y[0,-1]),'residual':res,'condition':float(np.linalg.cond(A))}},raw=True)"""])
    from PIL import Image
    from io import BytesIO
    out=records(r)
    png=next(o["data"]["image/png"] for o in out if "image/png" in o.get("data",{}))
    with Image.open(BytesIO(base64.b64decode(png))) as img:img.verify()
    return next(o["data"]["application/json"] for o in out if "application/json" in o.get("data",{}))

def save_work(root):
    with Workspace.open(root) as w:
        d=doc();a=w.save_document(d,expected_head=None)
        changed=list(d.ordered_cells)
        for i in range(10):changed[i]=Cell(changed[i].id,"code","print(2)")
        for i in range(5):changed[100+2*i],changed[101+2*i]=changed[101+2*i],changed[100+2*i]
        b=w.save_document(NotebookDocument(d.notebook_id,changed),expected_head=a.id)
        report=w.diff(a.id,b.id)
        assert set(c.id for c in w.document(b.id).ordered_cells)==set(c.id for c in d.ordered_cells)
        assert sum("source" in x["changes"] for x in report["cells"])==10
        assert sum("moved" in x["changes"] for x in report["cells"])==10
        return {"cells":1000,"source_changes":10,"adjacent_swaps":5,"moved_ids":10}

def gallery_work(root):
    verified=[]
    for entry in catalog():
        with Workspace.open(root/entry["id"]) as w:
            rev,kw=open_example(w,entry["id"])
            a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
            plan=w.freeze_plan(rev.id,a,**kw)
            runs=[w.run_clean(plan,a),w.run_clean(plan,a)]
            ref=entry["reference"]
            for run in runs:
                assert run.state==entry["expected_state"]
                out=records(run); js=[o["data"]["application/json"] for o in out if "application/json" in o.get("data",{})]
                if "json" in ref:close(js[-1],ref["json"],ref.get("atol",1e-10))
                if "text" in ref:assert ref["text"] in [o.get("text",o.get("data",{}).get("text/plain")) for o in out]
                if ref.get("error"):assert any(o.get("ename")==ref["error"] for o in out)
                if ref.get("statistical"):assert abs(js[-1]["mean"]-.5)<.02
                if ref.get("png"):
                    from PIL import Image
                    from io import BytesIO
                    png=next(o["data"]["image/png"] for o in out if "image/png" in o.get("data",{}))
                    with Image.open(BytesIO(base64.b64decode(png))) as img:img.verify()
            z=root/(entry["id"]+".zip")
            w.export_bundle(runs[0].id,z)
            assert verify_bundle(read_bundle(z))["run_id"]==runs[0].id
            verified.append(entry["id"])
    return {"gallery":verified,"fresh_executions":36,"verified_bundles":18}

def recovery_work(root):
    from aethernotebook.store import RevisionStore
    with Workspace.open(root) as w:
        d=NotebookDocument("recovery",[Cell(f"c{i}","code",f"print({i})") for i in range(100)])
        rev=w.save_document(d,expected_head=None)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        result=w.run_clean(w.freeze_plan(rev.id,a),a)
        assert result.state=="succeeded" and len(result.records)==100
        run_id=result.id
        # A journal is independent of head; an injected failed publication leaves both intact.
        w.store.autosave("benchmark-draft",NotebookDocument("recovery",[Cell("draft","code","unsaved")]),base_revision=rev.id)
        def fail(stage):
            if stage=="before_commit":raise RuntimeError("benchmark injected interruption")
        try:w.store.save(NotebookDocument("recovery",[Cell("failed","code","not committed")]),expected_head=rev.id,fault=fail)
        except RuntimeError:pass
        else:raise AssertionError("fault injection did not occur")
    with Workspace.open(root) as recovered:
        assert recovered.store.head("recovery")==rev.id
        assert len(recovered.runs.get(run_id).records)==100
        assert recovered.store.recover("benchmark-draft")[1].ordered_cells[0].source=="unsaved"
    return {"completed_records":100,"interrupted_write_preserved_head":True,"draft_recovered":True}

WORK={"import":import_work,"kernel_start":start_work,"small_cells":small_work,"output_projection":output_work,"scientific":scientific_work,"save_diff":save_work,"export_replay":gallery_work,"recovery":recovery_work}

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,required=True);parser.add_argument("--workload",choices=list(WORK)+["all"],default="all");a=parser.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    report={"source_sha":os.getenv("GITHUB_SHA","unrecorded"),"python":sys.version,"platform":platform.platform(),"cpu":platform.processor(),"logical_cpus":os.cpu_count(),"threads":{k:os.getenv(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")},"policy":"One correctness warm-up, three measured repetitions, new project per trial; OS cache not flushed. CPU time and tracemalloc are service process only; RSS snapshots are not process peak.","workloads":{}}
    proc=psutil.Process()
    for name,fn in WORK.items():
        if a.workload not in ("all",name):continue
        samples=[]
        for i in range(4):
            with tempfile.TemporaryDirectory(prefix="aether-benchmark-") as temp:
                tracemalloc.start();wall=time.perf_counter();cpu=time.process_time()
                try:
                    result=fn(Path(temp)/"project")
                    elapsed=time.perf_counter()-wall;cpu_elapsed=time.process_time()-cpu;_,peak=tracemalloc.get_traced_memory()
                finally:tracemalloc.stop()
                row={"wall_seconds":elapsed,"service_cpu_seconds":cpu_elapsed,"python_peak_bytes":peak,"service_rss_after_bytes":proc.memory_info().rss,"children_rss_after_bytes":sum(p.memory_info().rss for p in proc.children(recursive=True) if p.is_running()),"parity":result}
                print("BENCHMARK",name,i,json.dumps(row),flush=True)
                if i:samples.append(row)
        report["workloads"][name]={"samples":samples,"median_wall_seconds":statistics.median(s["wall_seconds"] for s in samples)}
        a.out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("AETHER_BENCHMARK_JSON:"+json.dumps(report,separators=(",",":")),flush=True)

if __name__=="__main__":main()
