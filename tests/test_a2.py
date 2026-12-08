import hashlib
import json
from dataclasses import FrozenInstanceError
import pytest
from aethernotebook.canonical import canonical, strict_loads, ContractError
from aethernotebook.contracts import Cell, NotebookDocument, Revision
from aethernotebook.limits import Limits

def test_independent_encoding_and_source():
    source = "    α = 1\r\n\n# Ελληνικά\n"
    c = Cell("a", "code", source, {"z": 2, "a": [1, True]})
    d = NotebookDocument("n", [c, Cell("b", "raw", "\n")], {"x": 1})
    payload = json.dumps(d.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    assert d.content_digest == hashlib.sha256(b"notebook-content-v1\0" + payload).hexdigest()
    assert NotebookDocument.from_dict(strict_loads(canonical(d.to_dict()))).ordered_cells[0].source == source
    assert NotebookDocument("n", list(reversed(d.ordered_cells)), d.metadata).source_digest != d.source_digest
    assert Cell("a", "code", source, {"a":[1,True],"z":2}).source_digest == c.source_digest
    assert Cell("a", "code", source+"\n", c.metadata).source_digest != c.source_digest

@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"a":NaN}', b'{"a":1e309}', b'{"a":"\\ud800"}'])
def test_bad_json(raw):
    with pytest.raises(ContractError):
        strict_loads(raw)

def test_bounds_types_and_aliasing():
    original = {"nested":[1]}
    c = Cell("a","code","x",original)
    original["nested"].append(2)
    c.metadata["nested"].append(3)
    assert c.metadata == {"nested":[1]}
    d = NotebookDocument("n",[c])
    with pytest.raises(FrozenInstanceError):
        c.source = "different"
    with pytest.raises(ContractError):
        NotebookDocument("n",[c,c])
    with pytest.raises(ContractError):
        Cell("bad id","code","x")
    with pytest.raises(ContractError):
        Cell("a","code",123)
    with pytest.raises(ContractError):
        Cell("a","code","12345",limits=Limits(source_bytes=4))
    with pytest.raises(ContractError):
        strict_loads(b'[[[[1]]]]',Limits(json_depth=2))
    with pytest.raises(ContractError):
        NotebookDocument.from_dict({**d.to_dict(),"schema_version":2})
    with pytest.raises(ContractError):
        NotebookDocument.from_dict({**d.to_dict(),"surprise":True})
    first, second = Revision.create(d), Revision.create(d)
    assert first.id != second.id
    assert Revision.create(d,(first.id,)).parent_ids == (first.id,)

def test_output_not_source():
    a = Cell("a","code","2+2")
    b = Cell("a","code","2+2",imported_outputs=[{"output_type":"stream","name":"stdout","text":"4"}],execution_count=2)
    assert a.source_digest == b.source_digest
    assert NotebookDocument("n",[a]).content_digest != NotebookDocument("n",[b]).content_digest
