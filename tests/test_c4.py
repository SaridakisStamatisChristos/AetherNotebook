import math
import pytest
from aethernotebook import Workspace,ComparisonPolicy
from aethernotebook.contracts import NotebookDocument,Cell
from aethernotebook.replay import compare_numeric,compare_outputs
from aethernotebook.canonical import ContractError

def arr(values,dtype="float64",shape=None,units="m",missing=None):
    return {"dtype":dtype,"shape":shape if shape is not None else [len(values)],"units":units,
            "values":values,"missing":missing if missing is not None else [False]*len(values)}

def test_independent_tolerance_boundary_and_exact_types():
    p=ComparisonPolicy(atol=.01,rtol=.001)
    assert compare_numeric(arr([100.]),arr([100.10]),p)["status"]=="within_tolerance"
    assert compare_numeric(arr([100.]),arr([100.12]),p)["status"]=="mismatch"
    x=1.0; y=math.nextafter(x,2.)
    assert compare_numeric(arr([x]),arr([y]))["status"]=="mismatch"
    assert compare_numeric(arr([x]),arr([y]),ComparisonPolicy(atol=math.ulp(x)))["status"]=="within_tolerance"
    assert compare_numeric(arr([9007199254740993],"int64"),arr([9007199254740992],"int64"),ComparisonPolicy(atol=10))["status"]=="mismatch"
    assert compare_numeric(arr([True],"bool"),arr([1],"int64"),p)["status"]=="mismatch"
    assert compare_numeric(arr([1.]),arr([1.],shape=[1,1]),p)["status"]=="mismatch"
    assert compare_numeric(arr([None],missing=[True]),arr(["nan"]),p)["status"]=="mismatch"
    assert compare_numeric(arr([0.]),arr([-0.]))["status"]=="mismatch"
    assert compare_numeric(arr(["+inf"]),arr(["-inf"]),p)["status"]=="mismatch"
    with pytest.raises(ContractError): ComparisonPolicy(atol=float("nan"))

def test_unsupported_mime_and_text():
    a=[{"output_type":"display_data","metadata":{},"data":{"text/html":"<b>x</b>"}}]
    assert compare_outputs(a,a,ComparisonPolicy())[0]["status"]=="incomparable"
    a=[{"output_type":"display_data","metadata":{},"data":{"application/json":{"x":True}}}]
    b=[{"output_type":"display_data","metadata":{},"data":{"application/json":{"x":1}}}]
    assert compare_outputs(a,b,ComparisonPolicy())[0]["status"]=="mismatch"

def test_fresh_seeded_replay_and_deterministic_divergence(tmp_path):
    with Workspace.open(tmp_path/"p") as w:
        rev=w.save_document(NotebookDocument("seed",[Cell("a","code","import random\nrandom.random()")]),expected_head=None)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        run=w.run_clean(w.freeze_plan(rev.id,a,seed=7),a)
        a2=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        report=w.replay(run.id,a2)
        assert report["status"]=="exact" and report["candidate_run"]!=run.id and not report["raw_record_equality"]
        # Explicitly changed undeclared local state gives reproducible divergence.
        external=w.root/"workspace"/"value"
        external.write_text("first",encoding="utf-8")
        src="from pathlib import Path\nprint(Path("+repr(str(external))+").read_text())"
        rev=w.save_document(NotebookDocument("dynamic",[Cell("a","code",src)]),expected_head=None)
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        run=w.run_clean(w.freeze_plan(rev.id,a),a)
        external.write_text("second",encoding="utf-8")
        assert w.replay(run.id,a)["status"]=="mismatch"
