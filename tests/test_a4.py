from dataclasses import replace
import pytest
from aethernotebook.contracts import NotebookDocument, Cell
from aethernotebook.store import RevisionStore, ConflictError, IntegrityError, contained
from aethernotebook.canonical import ContractError
from aethernotebook.limits import Limits

def doc(source):
    return NotebookDocument("n",[Cell("a","code",source)])

def test_history_conflict_restore_and_original(tmp_path):
    s = RevisionStore(tmp_path/"p")
    first = s.save(doc("x=1"),expected_head=None,original=b"original")
    second = s.save(doc("x=2"),expected_head=first.id)
    with pytest.raises(ConflictError):
        s.save(doc("lost"),expected_head=first.id)
    assert s.read(s.head("n"))[1].ordered_cells[0].source == "x=2"
    restored = s.restore(first.id,expected_head=second.id)
    assert restored.parent_ids == (second.id,)
    assert s.read(restored.id)[1].content_digest == s.read(first.id)[1].content_digest
    assert s.original(restored.id) == b"original"
    assert [r.id for r in s.history("n")] == [first.id,second.id,restored.id]

@pytest.mark.parametrize("stage",["before_blob_rename","after_blob_rename","before_head_publication","before_commit","after_commit"])
def test_crash_boundaries(tmp_path,stage):
    s = RevisionStore(tmp_path/"p")
    first = s.save(doc("x=1"),expected_head=None)
    def fault(point):
        if point == stage: raise RuntimeError("injected crash")
    with pytest.raises(RuntimeError):
        s.save(doc("x=2"),expected_head=first.id,fault=fault)
    reopened = RevisionStore(s.root)
    head = reopened.head("n")
    assert (head != first.id) == (stage=="after_commit")
    assert reopened.read(head)[1].ordered_cells[0].source == ("x=2" if stage=="after_commit" else "x=1")
    info = reopened.integrity()
    if stage in ("after_blob_rename","before_head_publication","before_commit"):
        assert info["orphans"]

def test_journal_and_consistent_backup(tmp_path):
    s = RevisionStore(tmp_path/"p")
    first = s.save(doc("old"),expected_head=None)
    s.autosave("draft-a",doc("edit α"),base_revision=first.id)
    s.autosave("draft-b",doc("other"),base_revision=first.id)
    reopened = RevisionStore(s.root)
    assert reopened.head("n") == first.id
    base,draft = reopened.recover("draft-a")
    assert base == first.id and draft.ordered_cells[0].source == "edit α"
    destination = reopened.backup(tmp_path/"backup")
    clone = RevisionStore(destination)
    assert clone.head("n") == first.id
    assert clone.recover("draft-b")[1].ordered_cells[0].source == "other"

def test_corrupt_blob_and_containment(tmp_path):
    s = RevisionStore(tmp_path/"p")
    first = s.save(doc("x=1"),expected_head=None)
    key = s.integrity()["referenced"][0]
    s._object_path(key).write_bytes(b"bad")
    with pytest.raises(IntegrityError): s.read(first.id)
    for bad in ("../outside","/etc/passwd","C:/temp","a/../b","a\\b","a//b","NUL"):
        with pytest.raises(ContractError): contained(s.root,bad)

def test_quota_and_disk_failure(tmp_path):
    s = RevisionStore(tmp_path/"p",limits=Limits(artifact_bytes=1024))
    first = s.save(doc("x"),expected_head=None)
    with pytest.raises(ContractError): s.put_blob(b"x"*1025)
    def fault(stage):
        if stage == "before_blob_rename": raise OSError("disk full")
    with pytest.raises(OSError): s.save(doc("new"),expected_head=first.id,fault=fault)
    assert s.head("n") == first.id
