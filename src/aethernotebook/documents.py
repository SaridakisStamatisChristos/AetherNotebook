"""Pure document edits: stable IDs, exact source and explicit change operations."""
from .canonical import ContractError, require_fields
from .contracts import Cell, NotebookDocument, new_id
from .limits import Limits

def edit_document(document, operation, *, limits=Limits()):
    if type(operation) is not dict:
        raise ContractError("operation must be an object")
    action = operation.get("action")
    cells = list(document.ordered_cells)
    metadata = document.metadata
    def locate():
        for i,c in enumerate(cells):
            if c.id == operation.get("cell_id"):
                return i
        raise ContractError("unknown cell ID")
    def index(default, maximum):
        i = operation.get("index", default)
        if type(i) is not int or not 0 <= i <= maximum:
            raise ContractError("invalid cell position")
        return i
    if action == "insert":
        require_fields(operation,("action","kind","source"),("index","metadata"))
        cells.insert(index(len(cells),len(cells)),
                     Cell(new_id(),operation["kind"],operation["source"],operation.get("metadata",{}),limits=limits))
    elif action == "delete":
        require_fields(operation,("action","cell_id"))
        cells.pop(locate())
    elif action == "move":
        require_fields(operation,("action","cell_id","index"))
        cell = cells.pop(locate())
        cells.insert(index(0,len(cells)),cell)
    elif action == "duplicate":
        require_fields(operation,("action","cell_id"),("index",))
        i = locate()
        c = cells[i]
        # Duplicate source, not historical execution identity.
        cells.insert(index(i+1,len(cells)),Cell(new_id(),c.kind,c.source,c.metadata,c.attachments,limits=limits))
    elif action == "replace":
        require_fields(operation,("action","cell_id"),("kind","source","metadata","attachments"))
        i = locate()
        c = cells[i]
        kind = operation.get("kind",c.kind)
        source = operation.get("source",c.source)
        meta = operation.get("metadata",c.metadata)
        attachments = operation.get("attachments",c.attachments if kind != "code" else {})
        unchanged = kind == c.kind and source == c.source and meta == c.metadata and attachments == c.attachments
        cells[i] = Cell(c.id,kind,source,meta,attachments,c.imported_outputs if unchanged else [],
                        c.execution_count if unchanged else None,limits=limits)
    elif action == "metadata":
        require_fields(operation,("action","metadata"))
        if type(operation["metadata"]) is not dict:
            raise ContractError("document metadata must be object")
        metadata = operation["metadata"]
    else:
        raise ContractError("unknown edit action")
    return NotebookDocument(document.notebook_id,cells,metadata,limits=limits)

def diff_documents(before,after):
    if before.notebook_id != after.notebook_id:
        raise ContractError("cannot compare different native notebook identities")
    a = {c.id:(i,c) for i,c in enumerate(before.ordered_cells)}
    b = {c.id:(i,c) for i,c in enumerate(after.ordered_cells)}
    changes = []
    for key in dict.fromkeys([*a,*b]):
        if key not in a:
            changes.append({"id":key,"changes":["added"],"after":b[key][0]})
        elif key not in b:
            changes.append({"id":key,"changes":["deleted"],"before":a[key][0]})
        else:
            i,c = a[key]
            j,d = b[key]
            fields = (["moved"] if i != j else [])
            for field in ("kind","source","metadata","attachments","imported_outputs","execution_count"):
                if getattr(c,field) != getattr(d,field):
                    fields.append(field)
            if fields:
                changes.append({"id":key,"changes":fields,"before":i,"after":j})
    return {"before":before.content_digest,"after":after.content_digest,
            "metadata_changed":before.metadata!=after.metadata,"cells":changes}

def search_document(document, query):
    if type(query) is not str or not query:
        raise ContractError("nonempty search text required")
    return [{"cell_id":c.id,"line":i,"text":line}
            for c in document.ordered_cells
            for i,line in enumerate(c.source.splitlines(),1)
            if query in line]
