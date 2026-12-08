"""Bounded, inert Jupyter v4 interchange. Never consult a kernelspec registry."""
import base64
import binascii
from dataclasses import dataclass
from pathlib import Path
import nbformat
from nbformat.validator import iter_validate
from .canonical import canonical, digest, strict_loads, require_fields, ContractError, sha256
from .contracts import Cell, NotebookDocument, check_id
from .limits import Limits

def _join(value):
    if type(value) is str:
        return value
    if type(value) is list and all(type(s) is str for s in value):
        return "".join(value)
    raise ContractError("multiline text must be string or string array")

def _mime(bundle, limits):
    if type(bundle) is not dict:
        raise ContractError("MIME bundle must be object")
    result = {}
    for mime, value in bundle.items():
        # JSON and +json MIME types may contain arrays, not multiline text.
        if not (mime == "application/json" or mime.endswith("+json")):
            if type(value) is list and all(type(x) is str for x in value):
                value = "".join(value)
        if mime in ("image/png", "image/jpeg", "image/gif", "application/pdf"):
            if type(value) is not str:
                raise ContractError("binary MIME must be base64 text")
            try:
                payload = base64.b64decode(value, validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ContractError("malformed base64 MIME") from exc
            if len(payload) > limits.output_bytes:
                raise ContractError("binary MIME exceeds limit")
        result[mime] = value
    if len(canonical(result, limits)) > limits.output_bytes:
        raise ContractError("MIME bundle exceeds limit")
    return result

def _output(out, limits):
    if type(out) is not dict:
        raise ContractError("output must be object")
    result = dict(out)
    typ = result.get("output_type")
    if typ == "stream" and "text" in result:
        result["text"] = _join(result["text"])
    elif typ in ("display_data", "execute_result") and "data" in result:
        result["data"] = _mime(result["data"], limits)
    return result

def _validate(nb, minor):
    # iter_validate does not normalize or generate IDs. Check the original
    # declared format, and check normalized export again at v4.5.
    try:
        error = next(iter(iter_validate(nb, version=4, version_minor=minor)), None)
    except Exception as exc:
        raise ContractError(f"nbformat validation failed: {exc}") from exc
    if error is not None:
        raise ContractError(f"invalid Jupyter v4.{minor}: {error.message}")

@dataclass(frozen=True, slots=True)
class ImportResult:
    document: NotebookDocument
    original: bytes
    original_minor: int
    migrated_ids: tuple[tuple[int, str], ...]

    @property
    def raw_sha256(self):
        return sha256(self.original)

def import_bytes(raw, *, notebook_id=None, limits=Limits()):
    obj = strict_loads(raw, limits)
    require_fields(obj, ("nbformat", "nbformat_minor", "metadata", "cells"))
    if type(obj["nbformat"]) is not int or obj["nbformat"] != 4:
        raise ContractError("only Jupyter notebook major format 4 is supported")
    minor = obj["nbformat_minor"]
    if type(minor) is not int or not 0 <= minor <= 5:
        raise ContractError("unsupported notebook minor; retain original and migrate explicitly")
    if type(obj["metadata"]) is not dict or type(obj["cells"]) is not list:
        raise ContractError("invalid notebook root fields")
    if len(obj["cells"]) > limits.cells:
        raise ContractError("cell count limit exceeded")
    _validate(obj, minor)
    assigned = []
    cells = []
    ids = set()
    for index, cell in enumerate(obj["cells"]):
        kind = cell.get("cell_type")
        fields = ("cell_type", "metadata", "source")
        optional = ("id",)
        if kind == "code":
            fields += ("outputs", "execution_count")
        elif kind in ("markdown", "raw"):
            optional += ("attachments",)
        else:
            raise ContractError("unknown cell kind")
        require_fields(cell, fields + (("id",) if minor == 5 else ()), optional)
        source = _join(cell["source"])
        attachments = cell.get("attachments", {})
        if type(attachments) is not dict:
            raise ContractError("invalid attachments")
        attachments = {k: _mime(v, limits) for k, v in attachments.items()}
        outputs = [_output(o, limits) for o in cell.get("outputs", [])]
        if "id" in cell:
            cell_id = check_id(cell["id"])
        else:
            if minor == 5:
                raise ContractError("missing mandatory v4.5 ID")
            cell_id = "legacy-" + digest({"index": index, "kind": kind, "source": source,
                                          "metadata": cell["metadata"]}, "legacy-cell-v1")[:40]
            assigned.append((index, cell_id))
        if cell_id in ids:
            raise ContractError("duplicate cell ID; explicit repair required")
        ids.add(cell_id)
        cells.append(Cell(cell_id, kind, source, cell["metadata"], attachments, outputs,
                          cell.get("execution_count"), limits=limits))
    if notebook_id is None:
        notebook_id = "nb-" + digest({"metadata": obj["metadata"], "cells": [c.to_dict() for c in cells]},
                                      "import-identity-v1")[:48]
    document = NotebookDocument(notebook_id, cells, obj["metadata"], limits=limits)
    export_object(document, limits=limits)  # Reject anything not faithfully expressible.
    return ImportResult(document, raw, minor, tuple(assigned))

def import_notebook(path, *, notebook_id=None, limits=Limits()):
    with Path(path).open("rb") as handle:
        raw = handle.read(limits.import_bytes + 1)
    return import_bytes(raw, notebook_id=notebook_id, limits=limits)

def export_object(document, *, limits=Limits()):
    doc = NotebookDocument.from_dict(document.to_dict(), limits=limits)
    cells = []
    for c in doc.ordered_cells:
        out = {"id": c.id, "cell_type": c.kind, "source": c.source, "metadata": c.metadata}
        if c.kind == "code":
            out["outputs"] = c.imported_outputs
            out["execution_count"] = c.execution_count
        elif c.attachments:
            out["attachments"] = c.attachments
        cells.append(out)
    obj = {"nbformat": 4, "nbformat_minor": 5, "metadata": doc.metadata, "cells": cells}
    _validate(obj, 5)
    return obj

def export_bytes(document, *, limits=Limits()):
    # Canonical serialization preserves exact source strings (including CRLF).
    return canonical(export_object(document, limits=limits), limits) + b"\n"
