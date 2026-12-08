"""Transactional local revision and artifact store. Trusted kernel code is not confined."""
from contextlib import contextmanager, closing
from dataclasses import asdict
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import sqlite3
import tempfile
from .canonical import canonical, digest, strict_loads, sha256, ContractError
from .contracts import NotebookDocument, Revision, check_id, new_id
from .limits import Limits

class ConflictError(ContractError):
    pass

class IntegrityError(ContractError):
    pass

_HASH = re.compile(r"[0-9a-f]{64}\Z")

def _hash(value):
    if type(value) is not str or not _HASH.fullmatch(value):
        raise IntegrityError("invalid digest")
    return value

def contained(root, relative):
    if type(relative) is not str or "\\" in relative or "\x00" in relative:
        raise ContractError("invalid managed relative path")
    posix = PurePosixPath(relative)
    win = PureWindowsPath(relative)
    if posix.is_absolute() or win.drive or win.root or any(p in ("", ".", "..") for p in relative.split("/")):
        raise ContractError("managed path must be normalized and relative")
    path = root
    for part in posix.parts:
        if any(c in part for c in ':<>|"?*') or part.rstrip(" .") != part or PureWindowsPath(part).is_reserved():
            raise ContractError("nonportable managed path")
        path = path / part
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ContractError("managed path crosses a symlink or junction")
    if not path.resolve().is_relative_to(root):
        raise ContractError("path escapes project")
    return path

def _sync_dir(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

def atomic_write(path, data, fault=lambda stage: None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".stage-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        fault("before_blob_rename")
        os.replace(name, path)
        _sync_dir(path.parent)
        fault("after_blob_rename")
    finally:
        if os.path.exists(name):
            os.unlink(name)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revisions(
    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, notebook TEXT NOT NULL,
    parent TEXT REFERENCES revisions(id), manifest BLOB NOT NULL,
    document_blob TEXT NOT NULL, original_blob TEXT
);
CREATE TABLE IF NOT EXISTS heads(notebook TEXT PRIMARY KEY, revision TEXT NOT NULL REFERENCES revisions(id));
CREATE TABLE IF NOT EXISTS runs(
    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, revision TEXT NOT NULL REFERENCES revisions(id),
    state TEXT NOT NULL, plan_blob TEXT NOT NULL, environment_blob TEXT NOT NULL,
    started_at TEXT NOT NULL, manifest_blob TEXT
);
CREATE TABLE IF NOT EXISTS inputs(
    name TEXT NOT NULL, hash TEXT NOT NULL, size INTEGER NOT NULL,
    PRIMARY KEY(name,hash)
);
CREATE TABLE IF NOT EXISTS attempts(
    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, session TEXT NOT NULL,
    epoch TEXT NOT NULL, revision TEXT NOT NULL REFERENCES revisions(id), cell TEXT NOT NULL,
    state TEXT NOT NULL, request_blob TEXT NOT NULL, record_blob TEXT
);
CREATE TABLE IF NOT EXISTS journals(
    id TEXT PRIMARY KEY, notebook TEXT NOT NULL, base TEXT, blob TEXT NOT NULL
);
"""

class RevisionStore:
    def __init__(self, root, *, limits=Limits()):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.limits = limits
        for name in ("objects/sha256", "workspace"):
            contained(self.root, name).mkdir(parents=True, exist_ok=True)
        self.database = contained(self.root, "project.sqlite3")
        with self._connect() as db:
            db.executescript(_SCHEMA)
            db.execute("INSERT OR IGNORE INTO meta VALUES('schema','1')")
            if db.execute("SELECT value FROM meta WHERE key='schema'").fetchone()[0] != "1":
                raise IntegrityError("unsupported project schema")
            db.commit()

    @contextmanager
    def _connect(self):
        # SQLite serializes all project writers across processes.
        contained(self.root, "project.sqlite3")
        with closing(sqlite3.connect(self.database, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            yield db

    @contextmanager
    def _writer(self):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _object_path(self, hash_value):
        return contained(self.root, "objects/sha256/" + _hash(hash_value))

    def _usage(self):
        directory = contained(self.root, "objects/sha256")
        total = 0
        for p in directory.iterdir():
            if p.is_symlink() or not p.is_file():
                raise IntegrityError("unexpected managed artifact entry")
            total += p.stat().st_size
        return total

    def _put(self, raw, fault=lambda stage: None):
        key = sha256(raw)
        path = self._object_path(key)
        if path.exists():
            if self.get_blob(key) != raw:
                raise IntegrityError("existing object does not match hash")
            return key
        if len(raw) + self._usage() > self.limits.artifact_bytes:
            raise ContractError("project artifact quota exceeded")
        atomic_write(path, raw, fault)
        return key

    def put_blob(self, raw):
        if type(raw) is not bytes:
            raise ContractError("artifact must be bytes")
        with self._writer():
            return self._put(raw)

    def get_blob(self, key):
        path = self._object_path(key)
        try:
            if path.stat().st_size > self.limits.artifact_bytes:
                raise IntegrityError("artifact exceeds project limit")
            raw = path.read_bytes()
        except OSError as exc:
            raise IntegrityError(f"missing/unreadable object {key}") from exc
        if sha256(raw) != key:
            raise IntegrityError(f"corrupt object {key}")
        return raw

    def head(self, notebook):
        check_id(notebook)
        with self._connect() as db:
            row = db.execute("SELECT revision FROM heads WHERE notebook=?", (notebook,)).fetchone()
            return row[0] if row else None

    def list_documents(self):
        with self._connect() as db:
            return [(r["notebook"],r["revision"]) for r in
                    db.execute("SELECT * FROM heads ORDER BY notebook")]

    def save(self, document, *, expected_head, original=None, inherit_original=True, fault=lambda stage: None):
        doc = NotebookDocument.from_dict(document.to_dict(), limits=self.limits)
        if original is not None and type(original) is not bytes:
            raise ContractError("original notebook must be bytes")
        with self._writer() as db:
            row = db.execute("SELECT revision FROM heads WHERE notebook=?", (doc.notebook_id,)).fetchone()
            head = row[0] if row else None
            if head != expected_head:
                raise ConflictError("head changed; preserve draft and compare before retry")
            parent = (head,) if head else ()
            revision = Revision.create(doc, parent)
            blob = self._put(canonical(doc.to_dict()), fault)
            if original is not None:
                original_blob = self._put(original, fault)
            elif head and inherit_original:
                original_blob = db.execute("SELECT original_blob FROM revisions WHERE id=?", (head,)).fetchone()[0]
            else:
                original_blob = None
            manifest = asdict(revision)
            manifest["parent_ids"] = list(revision.parent_ids)
            db.execute("INSERT INTO revisions(id,notebook,parent,manifest,document_blob,original_blob) VALUES(?,?,?,?,?,?)",
                       (revision.id, doc.notebook_id, head, canonical(manifest), blob, original_blob))
            fault("before_head_publication")
            db.execute("INSERT INTO heads VALUES(?,?) ON CONFLICT(notebook) DO UPDATE SET revision=excluded.revision",
                       (doc.notebook_id, revision.id))
            fault("before_commit")
        fault("after_commit")
        return revision

    def _read_row(self, row):
        if row is None:
            raise IntegrityError("unknown revision")
        manifest = strict_loads(row["manifest"])
        doc = NotebookDocument.from_dict(strict_loads(self.get_blob(row["document_blob"]),
                    self.limits, max_bytes=self.limits.artifact_bytes), limits=self.limits)
        try:
            revision = Revision(manifest["id"], tuple(manifest["parent_ids"]), manifest["content_digest"],
                                manifest["source_digest"], manifest["created_at"], manifest["event_id"])
        except (KeyError, TypeError) as exc:
            raise IntegrityError("invalid revision manifest") from exc
        calculated = digest({"parents": list(revision.parent_ids), "content": revision.content_digest,
                             "source": revision.source_digest, "created_at": revision.created_at,
                             "event_id": revision.event_id}, "revision-v1")
        if (revision.id != row["id"] or revision.id != calculated or
            doc.notebook_id != row["notebook"] or revision.parent_ids != ((row["parent"],) if row["parent"] else ()) or
            revision.content_digest != doc.content_digest or revision.source_digest != doc.source_digest):
            raise IntegrityError("revision manifest or document digest mismatch")
        if row["original_blob"]:
            self.get_blob(row["original_blob"])
        return revision, doc

    def read(self, revision_id):
        _hash(revision_id)
        with self._connect() as db:
            return self._read_row(db.execute("SELECT * FROM revisions WHERE id=?", (revision_id,)).fetchone())

    def original(self, revision_id):
        with self._connect() as db:
            row = db.execute("SELECT * FROM revisions WHERE id=?", (_hash(revision_id),)).fetchone()
            self._read_row(row)
            return self.get_blob(row["original_blob"]) if row["original_blob"] else None

    def history(self, notebook):
        check_id(notebook)
        with self._connect() as db:
            return [self._read_row(row)[0] for row in
                    db.execute("SELECT * FROM revisions WHERE notebook=? ORDER BY seq", (notebook,))]

    def restore(self, revision_id, *, expected_head):
        _, doc = self.read(revision_id)
        return self.save(doc, expected_head=expected_head, original=self.original(revision_id), inherit_original=False)

    def autosave(self, draft_id, doc, *, base_revision):
        check_id(draft_id)
        document = NotebookDocument.from_dict(doc.to_dict(), limits=self.limits)
        with self._writer() as db:
            if base_revision is not None:
                row = db.execute("SELECT notebook FROM revisions WHERE id=?", (_hash(base_revision),)).fetchone()
                if not row or row[0] != document.notebook_id:
                    raise ContractError("draft base does not match notebook")
            previous = db.execute("SELECT notebook FROM journals WHERE id=?", (draft_id,)).fetchone()
            if previous and previous[0] != document.notebook_id:
                raise ConflictError("draft ID already belongs to another notebook")
            blob = self._put(canonical(document.to_dict()))
            db.execute("INSERT INTO journals VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET base=excluded.base,blob=excluded.blob",
                       (draft_id, document.notebook_id, base_revision, blob))

    def drafts(self, notebook):
        check_id(notebook)
        with self._connect() as db:
            return [{"id":r["id"],"base_revision":r["base"],"blob":r["blob"]} for r in
                    db.execute("SELECT * FROM journals WHERE notebook=? ORDER BY id", (notebook,))]

    def recover(self, draft_id):
        check_id(draft_id)
        with self._connect() as db:
            row = db.execute("SELECT * FROM journals WHERE id=?", (draft_id,)).fetchone()
            if not row:
                raise IntegrityError("unknown draft")
            doc = NotebookDocument.from_dict(strict_loads(self.get_blob(row["blob"]), self.limits,
                                                max_bytes=self.limits.artifact_bytes), limits=self.limits)
            if doc.notebook_id != row["notebook"]:
                raise IntegrityError("draft notebook identity mismatch")
            return row["base"], doc

    def discard_draft(self, draft_id):
        check_id(draft_id)
        with self._writer() as db:
            db.execute("DELETE FROM journals WHERE id=?", (draft_id,))

    def _references(self, db):
        refs = {r[0] for r in db.execute("SELECT document_blob FROM revisions UNION SELECT blob FROM journals")}
        refs.update(r[0] for r in db.execute("SELECT original_blob FROM revisions WHERE original_blob IS NOT NULL"))
        refs.update(r[0] for r in db.execute("SELECT hash FROM inputs"))
        refs.update(r[0] for r in db.execute("SELECT plan_blob FROM runs UNION SELECT environment_blob FROM runs UNION SELECT manifest_blob FROM runs WHERE manifest_blob IS NOT NULL"))
        refs.update(r[0] for r in db.execute("SELECT request_blob FROM attempts UNION SELECT record_blob FROM attempts WHERE record_blob IS NOT NULL"))
        return refs

    def integrity(self):
        with self._writer() as db:
            refs = self._references(db)
            for row in db.execute("SELECT * FROM revisions ORDER BY seq"):
                self._read_row(row)
            for key in refs:
                self.get_blob(key)
            present = {p.name for p in contained(self.root,"objects/sha256").iterdir()
                       if _HASH.fullmatch(p.name)}
            return {"referenced": sorted(refs), "orphans": sorted(present-refs),
                    "artifact_bytes": self._usage()}

    def backup(self, destination):
        destination = Path(destination).expanduser().resolve()
        if destination.exists() or destination.is_relative_to(self.root):
            raise ContractError("backup destination must be a new location outside project")
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".backup-", dir=destination.parent))
        try:
            with self._writer() as db:
                # A separate read connection sees the stable committed snapshot while
                # BEGIN IMMEDIATE excludes other writers. SQLite backup handles its journal.
                with self._connect() as src, closing(sqlite3.connect(stage/"project.sqlite3")) as target:
                    src.backup(target)
                for key in self._references(db):
                    atomic_write(stage/"objects"/"sha256"/key, self.get_blob(key))
                (stage/"workspace").mkdir()
            _sync_dir(stage)
            os.replace(stage,destination)
            _sync_dir(destination.parent)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
        return destination
