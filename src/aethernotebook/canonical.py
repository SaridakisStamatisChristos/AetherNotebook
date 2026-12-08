"""Version 1 canonical UTF-8 JSON. No type coercion or silent normalization."""
import hashlib
import json
import math
from .limits import Limits

class ContractError(ValueError):
    """Invalid or unsupported data contract."""

def validate_json(value, limits=Limits()):
    count = 0
    def visit(x, depth):
        nonlocal count
        count += 1
        if count > limits.json_items or depth > limits.json_depth:
            raise ContractError("JSON structural limit exceeded")
        t = type(x)
        if t is dict:
            for k, v in x.items():
                if type(k) is not str:
                    raise ContractError("JSON keys must be strings")
                visit(k, depth + 1)
                visit(v, depth + 1)
        elif t is list:
            for v in x:
                visit(v, depth + 1)
        elif t is str:
            try:
                x.encode("utf-8", "strict")
            except UnicodeError as exc:
                raise ContractError("invalid Unicode scalar") from exc
        elif t is float:
            if not math.isfinite(x):
                raise ContractError("nonfinite JSON value")
        elif t not in (int, bool, type(None)):
            raise ContractError(f"not a JSON type: {t.__name__}")
    visit(value, 0)
    return value

def canonical(value, limits=Limits()):
    validate_json(value, limits)
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                          allow_nan=False).encode("utf-8")
    except (ValueError, UnicodeError) as exc:
        raise ContractError("canonical encoding failed") from exc

def strict_loads(raw, limits=Limits(), *, max_bytes=None):
    if type(raw) is not bytes:
        raise ContractError("JSON input must be bytes")
    if len(raw) > (limits.import_bytes if max_bytes is None else max_bytes):
        raise ContractError("JSON byte limit exceeded")
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ContractError(f"duplicate JSON key: {k}")
            result[k] = v
        return result
    def constant(value):
        raise ContractError(f"nonfinite JSON constant: {value}")
    try:
        value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                           parse_constant=constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ContractError(f"invalid JSON: {exc}") from exc
    return validate_json(value, limits)

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def digest(value, domain="json-v1"):
    return sha256(domain.encode("ascii") + b"\0" + canonical(value))

def require_fields(obj, required, optional=()):
    if type(obj) is not dict:
        raise ContractError("object required")
    if set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ContractError("missing or unknown internal fields")
