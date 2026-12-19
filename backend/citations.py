"""Re-check provider-visible references against the current manifest, SQLite and disk."""
import hashlib
import json
import re

from . import llm
from .models import Chunk


def snapshot(store, case, sources):
    docs = {d.document_id: d for d in store.manifest(case).documents}
    chunks = {row["chunk_id"]: Chunk.model_validate(row)
              for row in store.page(case, "chunks", limit=-1)["items"]}
    digests, ids = {}, set()
    for c in sources:
        if not re.fullmatch(r"S[1-9]\d*", c.citation_id) or c.citation_id in ids:
            raise llm.Failure(502, "Malformed or repeated citation identifier.")
        ids.add(c.citation_id)
        doc, chunk = docs.get(c.document_id), chunks.get(c.chunk_id)
        if not doc or not chunk or c.case_id != case or chunk.case_id != case or chunk.document_id != c.document_id:
            raise llm.Failure(409, "Unknown or stale evidence reference.")
        if c.document_id not in digests:
            try:
                path = store.safe(doc.relative_path)
                digests[c.document_id] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                raise llm.Failure(409, "Original evidence unavailable.") from None
        if (digests[c.document_id] != chunk.sha256 or doc.relative_path.split("/")[-1] != c.filename
                or chunk.original_filename != c.filename or c.created != doc.creation_date.isoformat()):
            raise llm.Failure(409, "Evidence version changed. Ingest and index again.")
        for r in chunk.references:
            loc = dict(r.location)
            if r.start_char is not None:
                loc.update(start_char=r.start_char, end_char=r.end_char)
            if loc == c.source_location and r.excerpt == c.excerpt and r.columns == c.columns:
                break
        else:
            raise llm.Failure(409, "Citation location or excerpt mismatch.")
        if c.event_utc and not any(r.excerpt == c.event_utc and
                str(r.location.get("json_path", "")).endswith(".utc") for r in chunk.references):
            raise llm.Failure(409, "Invalid event timestamp.")
    return {s.citation_id: s for s in sources}


def verify(store, case, offered, citations):
    known = snapshot(store, case, offered)
    for c in citations:
        if known.get(c.citation_id) != c:
            raise llm.Failure(502, "Citation was not offered to the generator.")


def save(db, uid, case, report, retrieved, cfg):
    db.execute("""CREATE TABLE IF NOT EXISTS answer_validation (
        query_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, report TEXT NOT NULL,
        retrieved TEXT NOT NULL, settings TEXT NOT NULL,
        validated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(query_id) REFERENCES query_audit(query_id))""")
    db.execute("INSERT INTO answer_validation(query_id,case_id,report,retrieved,settings) VALUES(?,?,?,?,?)",
               (uid, case, json.dumps(report), json.dumps(retrieved),
                json.dumps(dict(provider=cfg.provider, model=cfg.model, timeout=cfg.timeout, tokens=cfg.tokens))))


def history(store, case, uid):
    from .rag import Citation
    store.manifest(case)
    with store.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='answer_validation'").fetchone():
            return None
        row = db.execute("""SELECT report,validated_at,answer_status FROM answer_validation
                          JOIN query_audit USING(query_id,case_id) WHERE case_id=? AND query_id=?""",
                         (case, uid)).fetchone()
    if not row:
        return None
    data = json.loads(row[0])
    snapshot(store, case, [Citation.model_validate(c) for c in data["valid_citations"]])
    return dict(data, query_id=uid, case_id=case, validated_at=row[1], answer_status=row[2])
