"""Independent typed comparison; no coercion of integers, booleans or text."""
from dataclasses import dataclass
from decimal import Decimal,localcontext
import base64
import math
from .canonical import canonical,sha256,ContractError,require_fields
from .runs import RunRecord

NUMERIC_MIME="application/vnd.aethernotebook.numeric+json"
_SUPPORTED={"text/plain","application/json","image/png","image/jpeg",NUMERIC_MIME}
@dataclass(frozen=True,slots=True)
class ComparisonPolicy:
    atol:float=0.0
    rtol:float=0.0
    def __post_init__(self):
        for v in (self.atol,self.rtol):
            if type(v) not in (int,float) or not math.isfinite(v) or v<0:
                raise ContractError("finite nonnegative tolerances required")
    def to_dict(self): return {"atol":self.atol,"rtol":self.rtol,"reference":"first run"}

def _decimal(value):
    return Decimal.from_float(value) if type(value) is float else Decimal(value)

def _numeric_payload(value):
    require_fields(value,("dtype","shape","units","values","missing"))
    dtype=value["dtype"]
    if dtype not in ("float32","float64","int64","uint64","bool"):
        raise ContractError("unsupported numeric dtype")
    shape=value["shape"]
    if type(shape) is not list or len(shape)>16 or any(type(n) is not int or n<0 or n>1000000 for n in shape):
        raise ContractError("invalid numeric shape")
    size=math.prod(shape)
    data,missing=value["values"],value["missing"]
    if type(data) is not list or type(missing) is not list or len(data)!=size or len(missing)!=size:
        raise ContractError("array shape/missingness mismatch")
    if value["units"] is not None and type(value["units"]) is not str:
        raise ContractError("units must be string or null")
    for x,m in zip(data,missing):
        if type(m) is not bool: raise ContractError("invalid missingness mask")
        if m:
            if x is not None: raise ContractError("missing entry must be null")
        elif dtype=="bool":
            if type(x) is not bool: raise ContractError("invalid bool value")
        elif dtype in ("int64","uint64"):
            lo,hi=(-2**63,2**63-1) if dtype=="int64" else (0,2**64-1)
            if type(x) is not int or not lo<=x<=hi: raise ContractError("integer dtype violation")
        elif not ((type(x) is float and math.isfinite(x)) or (type(x) is str and x in ("nan","+inf","-inf"))):
            raise ContractError("floating values must be finite floats or explicit nonfinite class")
    return dtype,shape,value["units"],data,missing

def compare_numeric(reference,candidate,policy=ComparisonPolicy()):
    try:
        rd,rs,ru,rv,rm=_numeric_payload(reference)
        cd,cs,cu,cv,cm=_numeric_payload(candidate)
    except ContractError as exc:
        return {"status":"incomparable","reason":str(exc)}
    if (rd,rs,ru,rm)!=(cd,cs,cu,cm):
        return {"status":"mismatch","reason":"dtype, shape, units or missingness differs"}
    indices=[]
    maximum=Decimal(0)
    relative=Decimal(0)
    undefined_relative=False
    exact=True
    with localcontext() as ctx:
        # Exact binary64 values have at most 1074 fractional decimal digits.
        # Extra precision covers products and large finite differences.
        ctx.prec=2500
        for i,(r,c,m) in enumerate(zip(rv,cv,rm)):
            if m: continue
            if type(r) is not type(c):
                indices.append(i); exact=False; continue
            if type(r) is float:
                if canonical(r)!=canonical(c): exact=False
                rr,cc=_decimal(r),_decimal(c)
                error=abs(cc-rr)
                maximum=max(maximum,error)
                if rr!=0: relative=max(relative,error/abs(rr))
                elif error: undefined_relative=True
                if error>_decimal(policy.atol)+_decimal(policy.rtol)*abs(rr):
                    indices.append(i)
                elif policy.atol==0 and policy.rtol==0 and canonical(r)!=canonical(c):
                    # Default exact policy retains the sign of zero.
                    indices.append(i)
            elif r!=c:
                exact=False; indices.append(i)
    return {"status":"mismatch" if indices else "exact" if exact else "within_tolerance",
            "mismatch_indices":indices[:1000],"mismatch_count":len(indices),
            "max_absolute_error":str(maximum),"max_relative_error":str(relative),
            "relative_undefined_at_zero":undefined_relative}

def _compare_mime(mime,a,b,policy):
    if mime not in _SUPPORTED:
        return {"status":"incomparable","reason":"unsupported/inert MIME: "+mime}
    if mime==NUMERIC_MIME: return compare_numeric(a,b,policy)
    if mime in ("image/png","image/jpeg"):
        try:
            aa=base64.b64decode(a,validate=True)
            bb=base64.b64decode(b,validate=True)
        except (ValueError,TypeError):
            return {"status":"incomparable","reason":"invalid image base64"}
        return {"status":"exact" if aa==bb else "mismatch","reference_sha256":sha256(aa),"candidate_sha256":sha256(bb)}
    if mime=="text/plain" and (type(a) is not str or type(b) is not str):
        return {"status":"incomparable","reason":"invalid text/plain value"}
    return {"status":"exact" if canonical(a)==canonical(b) else "mismatch"}

def compare_outputs(a,b,policy):
    if len(a)!=len(b): return [{"status":"mismatch","reason":"output count differs"}]
    results=[]
    for i,(x,y) in enumerate(zip(a,b)):
        typ=x.get("output_type")
        if typ!=y.get("output_type"):
            results.append({"index":i,"status":"mismatch","reason":"output category differs"})
            continue
        if typ in ("display_data","execute_result"):
            if set(x.get("data",{}))!=set(y.get("data",{})):
                results.append({"index":i,"status":"mismatch","reason":"MIME set differs"})
                continue
            if canonical(x.get("metadata",{}))!=canonical(y.get("metadata",{})):
                results.append({"index":i,"status":"mismatch","reason":"output metadata differs"})
            for mime in sorted(x["data"]):
                results.append({"index":i,"mime":mime,**_compare_mime(mime,x["data"][mime],y["data"][mime],policy)})
        elif typ in ("stream","error"):
            results.append({"index":i,"status":"exact" if canonical(x)==canonical(y) else "mismatch"})
        else:
            results.append({"index":i,"status":"incomparable","reason":"unknown output category"})
    return results

def compare_runs(reference,candidate,policy=ComparisonPolicy()):
    if type(reference) is not RunRecord or type(candidate) is not RunRecord or type(policy) is not ComparisonPolicy:
        raise ContractError("typed RunRecord and ComparisonPolicy required")
    a,b=reference.manifest,candidate.manifest
    result={"reference_run":reference.id,"candidate_run":candidate.id,"policy":policy.to_dict(),
            "raw_record_equality":reference._manifest==candidate._manifest and reference._records==candidate._records,
            "cells":[],"diagnostics":[],"status":"exact"}
    statuses=[]
    if a["plan_digest"]!=b["plan_digest"]:
        result["diagnostics"].append("frozen plan identity differs (source, inputs, parameters, environment or budget)")
        statuses.append("mismatch")
    if a["environment"]["fingerprint"]!=b["environment"]["fingerprint"]:
        result["diagnostics"].append("environment mismatch")
        statuses.append("incomparable")
    for m in (a,b):
        if m.get("environment_end",{}).get("status") not in (None,"unchanged"):
            statuses.append("incomparable")
            result["diagnostics"].append("environment changed or end probe unavailable")
    if a["state"]!=b["state"]:
        statuses.append("mismatch")
        result["diagnostics"].append("run status differs")
    ac,bc=a["cells"],b["cells"]
    if [(c["cell_id"],c["kind"]) for c in ac]!=[(c["cell_id"],c["kind"]) for c in bc]:
        result["diagnostics"].append("ordered cell identity/type differs")
        statuses.append("mismatch")
    else:
        ar={r["request"]["id"]:r for r in reference.records}
        br={r["request"]["id"]:r for r in candidate.records}
        for x,y in zip(ac,bc):
            findings=[]
            if x["state"]!=y["state"]:
                findings.append({"status":"mismatch","reason":"cell status differs"})
            r,s=ar.get(x.get("request_id")),br.get(y.get("request_id"))
            if (r is None)!=(s is None):
                findings.append({"status":"mismatch","reason":"attempt presence differs"})
            elif r is not None:
                if r["request"]["source_digest"]!=s["request"]["source_digest"]:
                    findings.append({"status":"mismatch","reason":"cell source digest differs"})
                if r["omitted_events"] or s["omitted_events"]:
                    findings.append({"status":"incomparable","reason":"truncated output evidence"})
                else:
                    findings.extend(compare_outputs(r["outputs"],s["outputs"],policy))
            statuses.extend(f["status"] for f in findings)
            result["cells"].append({"cell_id":x["cell_id"],"reference_state":x["state"],
                                    "candidate_state":y["state"],"findings":findings})
    # Explicit mismatches dominate incomparable; tolerance never masks missing evidence.
    result["status"]=next((s for s in ("mismatch","incomparable","within_tolerance") if s in statuses),"exact")
    result["equal"]=result["status"] in ("exact","within_tolerance")
    return result

def replay(workspace,run_id,approval,policy=ComparisonPolicy()):
    original=workspace.runs.get(run_id)
    plan=original.plan
    doc,env=workspace._approved(plan.revision_id,approval,"clean")
    if env.fingerprint!=plan.environment_fingerprint:
        return {"reference_run":run_id,"candidate_run":None,"status":"incomparable","equal":False,
                "diagnostics":["approved environment differs; no execution dispatched"]}
    repeated=workspace.run_clean(plan,approval)
    return compare_runs(original,repeated,policy)
