import io,zipfile,os
import pytest
from aethernotebook.canonical import strict_loads,ContractError
from aethernotebook.store import contained,IntegrityError
from aethernotebook.bundles import verify_bundle
from aethernotebook import Workspace
from aethernotebook.contracts import NotebookDocument,Cell

@pytest.mark.parametrize("name",["a/../b","/absolute","C:/other","a\\b","a/NUL.txt","a/x:y","a/x?y","a/x. ","a//b"])
def test_nonportable_paths_rejected(tmp_path,name):
    with pytest.raises(ContractError):contained(tmp_path,name)

@pytest.mark.parametrize("names",[["../outside"],["X","x"],["a/NUL.txt"],["a/x?y"]])
def test_archive_refuses_unsafe_names(names):
    f=io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:
        for name in names:z.writestr(name,b"data")
    with pytest.raises(IntegrityError):verify_bundle(f.getvalue())

@pytest.mark.parametrize("raw",[b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',b'{"x":"\\ud800"}'])
def test_noncanonical_input(raw):
    with pytest.raises(ContractError):strict_loads(raw)

def test_restore_preserves_absence_of_original(tmp_path):
    with Workspace.open(tmp_path) as w:
        d=NotebookDocument("n",[Cell("a","code","1")])
        r=w.save_document(d,expected_head=None)
        s=w.store.save(d,expected_head=r.id,original=b"source bytes")
        t=w.restore(r.id,expected_head=s.id)
        assert w.store.original(t.id) is None
