import csv
import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .chunking import chunkify
from .models import Document, Integrity, Manifest, Result
from .parsers import MIME, parse, unique_object

ROOT = Path(__file__).resolve().parents[1]
AUTHORIZED = ("CASE001", "CASE002", "CASE003")
DDL = """
CREATE TABLE IF NOT EXISTS cases (
 case_id TEXT PRIMARY KEY, metadata TEXT NOT NULL, result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
 case_id TEXT, document_id TEXT, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,document_id),
 FOREIGN KEY(case_id) REFERENCES cases(case_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS chunks (
 case_id TEXT, document_id TEXT, chunk_index INTEGER, chunk_id TEXT UNIQUE,
 payload TEXT NOT NULL, PRIMARY KEY(case_id,document_id,chunk_index),
 FOREIGN KEY(case_id,document_id) REFERENCES documents(case_id,document_id) ON DELETE CASCADE
);
"""


class ManifestError(ValueError):
    pass


class Store:
    def __init__(self, root=ROOT, database=None, size=450, overlap=60):
        self.root = root.resolve()
        self.database = database or self.root / "veritrace.sqlite3"
        self.size, self.overlap = size, overlap
        if not 0 <= overlap < size:
            raise ValueError("Invalid overlap")

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(DDL)
            with db:
                yield db

    def safe(self, relative):
        path = self.root / relative
        if path.resolve() != path or (path.exists() and
                (not path.is_file() or path.stat().st_nlink != 1)):
            raise ManifestError("Indirect or non-file source rejected")
        return path

    def manifest(self, case):
        if case not in AUTHORIZED:
            raise KeyError(case)
        prefix = f"datasets/synthetic/{case}/"
        try:
            path = self.safe(prefix + "manifest.json")
            data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
            manifest = Manifest.model_validate(data)
            if manifest.case_id != case:
                raise ManifestError("Manifest case mismatch")
            ids, names = set(), set()
            for doc in manifest.documents:
                uid = doc.document_id
                name = Path(doc.relative_path).name
                if (doc.case_id != case or not re.fullmatch(case + r"-D[0-9]{2}", uid)
                        or uid in ids or name.lower() in names
                        or not re.fullmatch(uid + r"\.[a-zA-Z0-9]+", name)
                        or doc.relative_path != prefix + "evidence/" + name):
                    raise ManifestError("Invalid or duplicate manifest source")
                self.safe(doc.relative_path)
                ids.add(uid)
                names.add(name.lower())
            return manifest
        except ManifestError:
            raise
        except (ValueError, OSError, RuntimeError) as exc:
            raise ManifestError("Missing, unreadable or malformed case manifest") from exc

    def ingest(self, case):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            manifest = self.manifest(case)
            now = datetime.now(timezone.utc)
            result = Result(case_id=case, ingested_at=now)
            db.execute("DELETE FROM cases WHERE case_id=?", (case,))
            db.execute("INSERT INTO cases VALUES(?,?,?)",
                       (case, manifest.model_dump_json(),
                        result.model_dump_json()))
            seen = {}
            for src in manifest.documents:
                path = self.safe(src.relative_path)
                ext = path.suffix.lower()
                doc = Document(**src.model_dump(), original_filename=path.name,
                               integrity=None, parser_status="failed")
                chunks = []
                try:
                    data = path.read_bytes()
                    digest = hashlib.sha256(data).hexdigest()
                    doc.integrity = Integrity(sha256=digest, size_bytes=len(data), ingested_at=now,
                                              mime_type=MIME.get(ext, "application/octet-stream"))
                    doc.duplicate_of = seen.get(digest)
                    seen.setdefault(digest, src.document_id)
                    result.duplicates += int(doc.duplicate_of is not None)
                    groups = parse(ext, data)
                    chunks = list(chunkify(src, path.name, digest, groups, self.size, self.overlap))
                    doc.parser_status = "parsed"
                    doc.chunk_count = len(chunks)
                    result.parsed += 1
                    result.chunks += len(chunks)
                except (ValueError, OSError, csv.Error, RecursionError) as exc:
                    doc.error = f"{path.name}: {exc.strerror if isinstance(exc, OSError) else exc}"
                    result.errors[src.document_id] = doc.error
                db.execute("INSERT INTO documents VALUES(?,?,?)",
                           (case, src.document_id, doc.model_dump_json()))
                db.executemany("INSERT INTO chunks VALUES(?,?,?,?,?)",
                               [(case, src.document_id, c.chunk_index, c.chunk_id, c.model_dump_json()) for c in chunks])
            result.status = "complete" if not result.errors else ("partial" if result.parsed else "failed")
            db.execute("UPDATE cases SET result=? WHERE case_id=?", (result.model_dump_json(), case))
            return result

    def status(self, case):
        self.manifest(case)
        with self.connect() as db:
            row = db.execute("SELECT result FROM cases WHERE case_id=?", (case,)).fetchone()
            return Result.model_validate_json(row[0]) if row else Result(case_id=case)

    def page(self, case, kind, limit=50, offset=0):
        manifest = self.manifest(case)
        if kind not in ("documents", "chunks"):
            raise ValueError("Unknown collection")
        order = "document_id" if kind == "documents" else "document_id, chunk_index"
        with self.connect() as db:
            db.execute("BEGIN")
            saved = db.execute("SELECT metadata FROM cases WHERE case_id=?", (case,)).fetchone()
            if saved and saved[0] != manifest.model_dump_json():
                raise ManifestError("Manifest changed; ingest this case again")
            query = f"FROM {kind} WHERE case_id=?"
            total = db.execute("SELECT count(*) " + query, (case,)).fetchone()[0]
            rows = db.execute(f"SELECT payload {query} ORDER BY {order} LIMIT ? OFFSET ?", (case, limit, offset))
            return dict(total=total, offset=offset, limit=limit, items=[json.loads(row[0]) for row in rows])

