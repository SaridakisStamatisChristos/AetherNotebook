"""Shared SDK operations used by CLI and the local workbench."""
from dataclasses import asdict
from pathlib import Path
from .canonical import ContractError
from .contracts import NotebookDocument, Cell, new_id
from .documents import edit_document, diff_documents, search_document
from .limits import Limits
from .notebook_io import import_notebook, export_bytes
from .service import NotebookService
from .store import RevisionStore, ConflictError, atomic_write

class Workspace(NotebookService):
    def __init__(self, root, *, limits=Limits()):
        super().__init__(limits)
        self.store = RevisionStore(root,limits=limits)
        self.root = self.store.root

    @classmethod
    def open(cls,root,*,limits=Limits()):
        return cls(root,limits=limits)

    def new(self, notebook_id=None):
        d = NotebookDocument(notebook_id or new_id(),[Cell(new_id(),"code","")],limits=self.limits)
        return self.store.save(d,expected_head=None)

    def import_notebook(self,path,*,notebook_id=None):
        result = import_notebook(path,notebook_id=notebook_id,limits=self.limits)
        return self.store.save(result.document,expected_head=None,original=result.original)

    def inspect(self,revision_id):
        revision,doc = self.store.read(revision_id)
        return {"revision":asdict(revision),"document":doc.to_dict(),"imported_outputs_verified":False}

    def document(self,revision_id):
        return self.store.read(revision_id)[1]

    def validate(self,revision_id):
        revision,doc = self.store.read(revision_id)
        export_bytes(doc,limits=self.limits)
        return {"valid":True,"content_digest":revision.content_digest,"source_digest":revision.source_digest}

    def edit(self,revision_id,operation):
        _,doc = self.store.read(revision_id)
        updated = edit_document(doc,operation,limits=self.limits)
        export_bytes(updated,limits=self.limits)
        return self.store.save(updated,expected_head=revision_id)

    def save_document(self,document,*,expected_head):
        export_bytes(document,limits=self.limits)
        return self.store.save(document,expected_head=expected_head)

    def history(self,notebook_id):
        return self.store.history(notebook_id)

    def diff(self,before,after):
        return diff_documents(self.document(before),self.document(after))

    def search(self,revision_id,query):
        return search_document(self.document(revision_id),query)

    def restore(self,revision_id,*,expected_head):
        return self.store.restore(revision_id,expected_head=expected_head)

    def export_notebook(self,revision_id,path):
        data = export_bytes(self.document(revision_id),limits=self.limits)
        atomic_write(Path(path),data)
        return Path(path)
