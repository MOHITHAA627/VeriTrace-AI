import json
from collections import Counter
from threading import RLock

from . import llm, nli
from .detect import CONFLICT, candidates, clusters, record, statement
from .facts import Fact, assisted, derive, extract, source, stable
from .models import Chunk
from .store import ManifestError

LOCK = RLock()
DDL = """
CREATE TABLE IF NOT EXISTS analysis (
 case_id TEXT PRIMARY KEY, version TEXT, mode TEXT, model TEXT, details TEXT);
CREATE TABLE IF NOT EXISTS facts (
 case_id TEXT, fact_id TEXT, payload TEXT, PRIMARY KEY(case_id,fact_id));
CREATE TABLE IF NOT EXISTS contradictions (
 case_id TEXT, id TEXT, payload TEXT, PRIMARY KEY(case_id,id));
CREATE TABLE IF NOT EXISTS discrepancy_reviews (
 case_id TEXT, id TEXT, status TEXT, notes TEXT, PRIMARY KEY(case_id,id));
CREATE TABLE IF NOT EXISTS extraction_cache (
 case_id TEXT, key TEXT, payload TEXT, PRIMARY KEY(case_id,key));
"""


def snapshot(store, case):
    rows = store.page(case, "chunks", limit=-1)["items"]
    docs = {d.document_id: d.creation_date.isoformat() for d in store.manifest(case).documents}
    chunks = [Chunk.model_validate(row) for row in rows]
    if any(c.case_id != case or c.document_id not in docs for c in chunks):
        raise ManifestError("Evidence scope mismatch")
    return stable("facts-v2", docs, rows), chunks, docs


def read(db, case):
    result = []
    for payload, status, notes in db.execute(
            """SELECT c.payload,r.status,r.notes FROM contradictions c
               LEFT JOIN discrepancy_reviews r ON r.case_id=c.case_id AND r.id=c.id
               WHERE c.case_id=? ORDER BY c.id""", (case,)):
        item = json.loads(payload)
        if status:
            item.update(review_status=status, review_notes=notes)
        result.append(item)
    return result


def extract_all(db, case, chunks, dates, use_llm):
    facts, missing = [], []
    for c in chunks:
        for ref in c.references:
            date = dates[c.document_id]
            claims = extract(c, ref, date)
            facts.extend(claims)
            if not claims and c.original_filename.endswith((".pdf", ".txt")) and ref.location["line"] > 4:
                missing.append((source(c, ref), date))
    if use_llm and missing:
        cfg = llm.Settings.load()
        key = stable(cfg.provider, cfg.model, missing)
        row = db.execute("SELECT payload FROM extraction_cache WHERE case_id=? AND key=?", (case, key)).fetchone()
        if row:
            facts.extend(Fact.model_validate(f) for f in json.loads(row[0]))
        else:
            extra = list(assisted(missing, cfg))
            db.execute("INSERT INTO extraction_cache VALUES(?,?,?)",
                       (case, key, json.dumps([f.model_dump() for f in extra])))
            db.commit()
            facts.extend(extra)
    return list({f.fact_id: f for f in facts + list(derive(facts))}.values())


def analyze(store, case, mode=None, use_llm=False):
    with LOCK, store.connect() as db:
        db.executescript(DDL)
        version, chunks, dates = snapshot(store, case)
        if not chunks:
            for table in ("analysis", "facts", "contradictions"):
                db.execute(f"DELETE FROM {table} WHERE case_id=?", (case,))
            db.commit()
            raise ManifestError("Ingest this case before analysis.")
        name = nli.setting("NLI_MODEL", nli.DEFAULT)
        old = db.execute("SELECT version,mode,model,details FROM analysis WHERE case_id=?", (case,)).fetchone()
        if old and old[0] == version:
            details = json.loads(old[3])
            if (mode is None and (old[1] == "rules_only" or old[2] == name)) or (old[1] == mode and old[2] == name and details["llm_extraction"] == use_llm):
                return details, read(db, case)
        mode = mode or "rules_only"
        if old and old[0] == version and not use_llm and not json.loads(old[3])["llm_extraction"]:
            facts = [Fact.model_validate_json(r[0]) for r in db.execute(
                "SELECT payload FROM facts WHERE case_id=? ORDER BY rowid", (case,))]
        else:
            facts = extract_all(db, case, chunks, dates, use_llm)
        pairs = list(candidates(facts))
        scores = [None] * len(pairs)
        warning = None
        if mode == "hybrid":
            try:
                scores = nli.model(name).both([(statement(a), statement(b)) for a, b in pairs])
            except Exception as exc:
                warning = f"NLI unavailable ({type(exc).__name__}). Check local model and label mapping. Rules only."
                mode = "rules_only"
        results = [record(a, b, score) for (a, b), score in zip(pairs, scores)]
        findings = [r for r in results if r["result"] == CONFLICT]
        details = dict(case_id=case, version=version, detection_mode=mode, warning=warning,
                       model=name if mode == "hybrid" else None, llm_extraction=use_llm, facts=len(facts),
                       derived=sum(f.method == "typed_join" for f in facts), candidates=len(results),
                       outcomes=dict(Counter(r["result"] for r in results)), contradictions=len(findings),
                       categories=dict(Counter(r["contradiction_type"] for r in findings)))
        db.execute("BEGIN IMMEDIATE")
        current = [json.loads(row[0]) for row in db.execute(
            "SELECT payload FROM chunks WHERE case_id=? ORDER BY document_id,chunk_index", (case,))]
        if stable("facts-v2", dates, current) != version:
            raise ManifestError("Case changed during analysis. Retry.")
        db.execute("DELETE FROM facts WHERE case_id=?", (case,))
        db.execute("DELETE FROM contradictions WHERE case_id=?", (case,))
        db.executemany("INSERT INTO facts VALUES (?,?,?)", [(case, f.fact_id, f.model_dump_json()) for f in facts])
        db.executemany("INSERT INTO contradictions VALUES (?,?,?)",
                       [(case, r["contradiction_id"], json.dumps(r)) for r in findings])
        db.execute("INSERT OR REPLACE INTO analysis VALUES(?,?,?,?,?)",
                   (case, version, mode, name, json.dumps(details)))
        return details, read(db, case)


def review(store, case, uid, status, notes):
    with LOCK:
        details, rows = analyze(store, case)
        item = next((r for r in rows if r["contradiction_id"] == uid), None)
        if not item:
            return None
        with store.connect() as db:
            db.execute("INSERT OR REPLACE INTO discrepancy_reviews VALUES (?,?,?,?)", (case, uid, status, notes))
        return dict(item, review_status=status, review_notes=notes)
