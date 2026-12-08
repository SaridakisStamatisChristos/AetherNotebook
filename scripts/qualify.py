"""Native wheelhouse acquisition and installed-wheel qualification, no checkout imports."""
import argparse,hashlib,json,os,platform,subprocess,sys,venv,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"qualification"
HOUSE=OUT/"wheelhouse"
ENV=OUT/"venv"
EVIDENCE=OUT/"evidence"
PY=ENV/("Scripts/python.exe" if os.name=="nt" else "bin/python")
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def run(cmd,*,cwd=ROOT,env=None):
    cmd=[str(x) for x in cmd]
    print("COMMAND",json.dumps(cmd),flush=True)
    subprocess.run(cmd,cwd=cwd,env=env,check=True)
def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True),encoding="utf-8")
def acquire():
    HOUSE.mkdir(parents=True,exist_ok=True);EVIDENCE.mkdir(parents=True,exist_ok=True)
    run([sys.executable,"-m","build","--wheel","--outdir",HOUSE])
    wheels=list(HOUSE.glob("aethernotebook-*.whl"));assert len(wheels)==1,wheels
    wheel=wheels[0]
    run([sys.executable,"-m","pip","download","--only-binary=:all:","--dest",HOUSE,str(wheel)+"[science,test]"])
    write(EVIDENCE/"wheelhouse.json",{p.name:{"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(HOUSE.glob("*.whl"))})
    print("WHEELHOUSE",json.dumps(json.loads((EVIDENCE/"wheelhouse.json").read_text())),flush=True)
def install():
    venv.EnvBuilder(with_pip=True,clear=True).create(ENV)
    wheel=next(HOUSE.glob("aethernotebook-*.whl"))
    run([PY,"-m","pip","install","--no-index","--find-links",HOUSE,str(wheel)+"[science,test]"])
    run([PY,"-m","pip","check"])
    freeze=subprocess.check_output([str(PY),"-m","pip","freeze"],text=True)
    (EVIDENCE/"resolved-dependencies.txt").write_text(freeze,encoding="utf-8")
    print("RESOLVED_DEPENDENCIES",json.dumps(freeze.splitlines()),flush=True)
    run([PY,"-m","playwright","install",*(["--with-deps"] if os.name!="nt" else []),"chromium"])
def qualify(scope):
    assert (3,11)<=sys.version_info[:2]<=(3,12)
    assert platform.machine().lower() in ("x86_64","amd64")
    outside=OUT/"outside";outside.mkdir(exist_ok=True)
    env={**os.environ,"PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1",
         "AETHER_EVIDENCE_DIR":str(EVIDENCE),"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
    env.pop("PYTHONPATH",None)
    run([PY,"-c","import aethernotebook, pathlib; p=pathlib.Path(aethernotebook.__file__).resolve(); assert not p.is_relative_to(pathlib.Path("+repr(str(ROOT/"src"))+")); print('INSTALLED_MODULE',p)"],cwd=outside,env=env)
    run([PY,"-m","aethernotebook.cli","doctor","--json"],cwd=outside,env=env)
    paths=[str(ROOT/"tests")] if scope=="full" else [str(ROOT/"tests"/x) for x in ("test_a1.py","test_a3.py","test_b1.py","test_e1.py","test_f2.py")]
    junit=EVIDENCE/"tests.xml"
    try:
        run([PY,"-m","pytest","-q",*paths,"--junitxml="+str(junit)],cwd=outside,env=env)
        suite=ET.parse(junit).getroot()
        suites=[suite] if suite.tag=="testsuite" else list(suite.findall("testsuite"))
        totals={k:sum(int(s.get(k,"0")) for s in suites) for k in ("tests","failures","errors","skipped")}
        assert totals["tests"]>0 and not any(totals[k] for k in ("failures","errors","skipped")),totals
        write(EVIDENCE/"test-summary.json",totals);print("TEST_TOTALS",json.dumps(totals),flush=True)
    finally:
        manifest={"source_sha":os.getenv("GITHUB_SHA","local-unrecorded"),"scope":scope,
          "os":platform.platform(),"python":sys.version,"machine":platform.machine(),
          "runtime":"no-index venv, outside source checkout; browser requests guarded by tests, not OS-level isolation",
          "files":{str(p.relative_to(EVIDENCE)):{"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(EVIDENCE.rglob("*")) if p.is_file() and p.name!="manifest.json"}}
        write(EVIDENCE/"manifest.json",manifest);print("QUALIFICATION_MANIFEST",json.dumps(manifest),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("phase",choices=["acquire","install","test"]);p.add_argument("--scope",choices=["development","full"],default="development");a=p.parse_args()
    {"acquire":acquire,"install":install,"test":lambda:qualify(a.scope)}[a.phase]()
