import io,zipfile,stat,json
import pytest
from aethernotebook import Workspace
from aethernotebook.gallery import open_example
from aethernotebook.bundles import bundle_bytes,verify_bundle,import_bundle
from aethernotebook.store import IntegrityError,ConflictError
from aethernotebook.canonical import canonical,digest

def mutate(raw,name,transform):
    output=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src,zipfile.ZipFile(output,"w") as dst:
        for i in src.infolist():
            value=src.read(i)
            dst.writestr(i,transform(value) if i.filename==name else value)
    return output.getvalue()

def test_portable_bundle_roundtrip_and_replay(tmp_path):
    with Workspace.open(tmp_path/"a") as w:
        rev,kw=open_example(w,"NB16")
        rev=w.edit(rev.id,{"action":"insert","kind":"markdown","source":"# Evidence"})
        a=w.approve_execution(rev.id,mode="clean",allow_code_execution=True)
        result=w.run_clean(w.freeze_plan(rev.id,a,**kw),a)
        raw=bundle_bytes(w,result.id)
        verified=verify_bundle(raw)
        assert verified["verified"] and verified["revision"]==rev.id
        assert bundle_bytes(w,result.id)==raw
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            assert not any("connection" in x or "kernel-" in x for x in names)
            assert "report.html" in names
        for name in ["manifest.json","run.json",next(x for x in names if x.startswith("inputs/")),next(x for x in names if x.startswith("records/"))]:
            with pytest.raises(IntegrityError):verify_bundle(mutate(raw,name,lambda b:b+b"x"))
        with Workspace.open(tmp_path/"b") as other:
            imported=import_bundle(other,raw)
            assert not imported["trusted"]
            assert other.runs.get(result.id).to_dict()==result.to_dict()
            assert other.document(rev.id).content_digest==rev.content_digest
            assert len(other.history(other.document(rev.id).notebook_id))==2
            with pytest.raises(ConflictError):import_bundle(other,raw)
            approval=other.approve_execution(rev.id,mode="clean",allow_code_execution=True)
            assert other.replay(result.id,approval)["status"]=="exact"

@pytest.mark.parametrize("names", [["../evil"],["/abs"],["C:/evil"],["a\\\\b"],["a","A"],["a","a"],["CON"]])
def test_archive_unsafe_names(names):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as z:
        for n in names:z.writestr(n,b"x")
    with pytest.raises(IntegrityError):verify_bundle(stream.getvalue())

def test_archive_symlink_and_ratio():
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as z:
        i=zipfile.ZipInfo("link");i.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(i,b"outside")
    with pytest.raises(IntegrityError):verify_bundle(stream.getvalue())
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:z.writestr("bomb",b"x"*1000000)
    with pytest.raises(IntegrityError):verify_bundle(stream.getvalue())
