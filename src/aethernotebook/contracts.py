"""Immutable source and content contracts. JSON payloads are privately stored as bytes."""
from dataclasses import dataclass
import json
import re
from uuid import uuid4
from .canonical import canonical, digest, require_fields, ContractError
from .limits import Limits

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_KINDS = ("code", "markdown", "raw")

def new_id():
    return uuid4().hex

def check_id(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ContractError("ID must be 1–64 ASCII letters, digits, hyphens or underscores")
    return value

def _object(value, limits):
    if type(value) is not dict:
        raise ContractError("metadata/attachments must be JSON objects")
    data = canonical(value, limits)
    if len(data) > limits.import_bytes:
        raise ContractError("metadata byte limit exceeded")
    return data

def _source_metadata(obj):
    # Unknown metadata is conservatively considered execution-affecting.
    return {k: v for k, v in obj.items() if k not in
            {"collapsed", "scrolled", "trusted", "execution", "executionInfo", "widgets"}}

@dataclass(frozen=True, slots=True, init=False)
class Cell:
    id: str
    kind: str
    source: str
    execution_count: int | None
    _metadata: bytes
    _attachments: bytes
    _outputs: bytes

    def __init__(self, id, kind, source, metadata=None, attachments=None,
                 imported_outputs=None, execution_count=None, *, limits=Limits()):
        check_id(id)
        if type(kind) is not str or kind not in _KINDS:
            raise ContractError("unsupported cell type")
        if type(source) is not str:
            raise ContractError("source must be an exact Unicode string")
        try:
            if len(source.encode("utf-8")) > limits.source_bytes:
                raise ContractError("source byte limit exceeded")
        except UnicodeError as exc:
            raise ContractError("invalid source Unicode") from exc
        metadata = {} if metadata is None else metadata
        attachments = {} if attachments is None else attachments
        outputs = [] if imported_outputs is None else imported_outputs
        if type(outputs) is not list:
            raise ContractError("outputs must be an array")
        if execution_count is not None and (type(execution_count) is not int or execution_count < 0):
            raise ContractError("invalid execution count")
        if kind != "code" and (outputs or execution_count is not None):
            raise ContractError("non-code cells cannot have execution outputs")
        if kind == "code" and attachments:
            raise ContractError("code cells cannot have attachments")
        for out in outputs:
            if type(out) is not dict or len(canonical(out, limits)) > limits.output_bytes:
                raise ContractError("output bundle invalid or oversized")
        encoded = canonical(outputs, limits)
        if len(encoded) > limits.revision_output_bytes:
            raise ContractError("output retention limit exceeded")
        for name, value in (("id", id), ("kind", kind), ("source", source),
                            ("execution_count", execution_count), ("_metadata", _object(metadata, limits)),
                            ("_attachments", _object(attachments, limits)), ("_outputs", encoded)):
            object.__setattr__(self, name, value)

    @property
    def metadata(self):
        return json.loads(self._metadata)

    @property
    def attachments(self):
        return json.loads(self._attachments)

    @property
    def imported_outputs(self):
        return json.loads(self._outputs)

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "source": self.source,
                "metadata": self.metadata, "attachments": self.attachments,
                "imported_outputs": self.imported_outputs, "execution_count": self.execution_count}

    def source_dict(self):
        return {"id": self.id, "kind": self.kind, "source": self.source,
                "metadata": _source_metadata(self.metadata), "attachments": self.attachments}

    @property
    def source_digest(self):
        return digest(self.source_dict(), "cell-source-v1")

    @classmethod
    def from_dict(cls, obj, *, limits=Limits()):
        require_fields(obj, ("id", "kind", "source", "metadata", "attachments",
                             "imported_outputs", "execution_count"))
        for k, t in (("metadata", dict), ("attachments", dict), ("imported_outputs", list)):
            if type(obj[k]) is not t:
                raise ContractError(f"invalid internal {k}")
        return cls(**obj, limits=limits)

@dataclass(frozen=True, slots=True, init=False)
class NotebookDocument:
    schema_version: int
    notebook_id: str
    ordered_cells: tuple[Cell, ...]
    _metadata: bytes

    def __init__(self, notebook_id, ordered_cells, metadata=None, schema_version=1,
                 *, limits=Limits()):
        if type(schema_version) is not int or schema_version != 1:
            raise ContractError("unsupported internal schema; no migration registered")
        check_id(notebook_id)
        if type(ordered_cells) not in (tuple, list):
            raise ContractError("ordered cells must be list or tuple")
        if len(ordered_cells) > limits.cells:
            raise ContractError("cell count limit exceeded")
        cells = tuple(ordered_cells)
        if any(type(c) is not Cell for c in cells):
            raise ContractError("Cell objects required")
        if len({c.id for c in cells}) != len(cells):
            raise ContractError("duplicate cell ID")
        # Revalidate against caller's possibly stricter limits.
        cells = tuple(Cell.from_dict(c.to_dict(), limits=limits) for c in cells)
        if sum(len(c._outputs) for c in cells) > limits.revision_output_bytes:
            raise ContractError("revision output retention limit exceeded")
        object.__setattr__(self, "schema_version", schema_version)
        object.__setattr__(self, "notebook_id", notebook_id)
        object.__setattr__(self, "ordered_cells", cells)
        object.__setattr__(self, "_metadata", _object({} if metadata is None else metadata, limits))

    @property
    def metadata(self):
        return json.loads(self._metadata)

    def to_dict(self):
        return {"schema_version": self.schema_version, "notebook_id": self.notebook_id,
                "metadata": self.metadata, "ordered_cells": [c.to_dict() for c in self.ordered_cells]}

    @classmethod
    def from_dict(cls, obj, *, limits=Limits()):
        require_fields(obj, ("schema_version", "notebook_id", "metadata", "ordered_cells"))
        if type(obj["ordered_cells"]) is not list or type(obj["metadata"]) is not dict:
            raise ContractError("invalid internal document fields")
        if len(obj["ordered_cells"]) > limits.cells:
            raise ContractError("cell count limit exceeded")
        return cls(obj["notebook_id"], [Cell.from_dict(c, limits=limits) for c in obj["ordered_cells"]],
                   obj["metadata"], obj["schema_version"], limits=limits)

    @property
    def content_digest(self):
        return digest(self.to_dict(), "notebook-content-v1")

    @property
    def source_digest(self):
        return digest({"schema_version": self.schema_version,
                       "metadata": _source_metadata(self.metadata),
                       "ordered_cells": [c.source_dict() for c in self.ordered_cells]},
                      "notebook-source-v1")

@dataclass(frozen=True, slots=True)
class Revision:
    id: str
    parent_ids: tuple[str, ...]
    content_digest: str
    source_digest: str
    created_at: str
    event_id: str

    @classmethod
    def create(cls, document, parent_ids=()):
        from datetime import datetime, timezone
        event_id = new_id()
        created_at = datetime.now(timezone.utc).isoformat()
        parents = tuple(parent_ids)
        value = {"parents": list(parents), "content": document.content_digest,
                 "source": document.source_digest, "created_at": created_at, "event_id": event_id}
        return cls(digest(value, "revision-v1"), parents, document.content_digest,
                   document.source_digest, created_at, event_id)
