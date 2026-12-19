"""Case snapshot cache shared by timeline and graph routes."""
import json

import networkx as nx

from . import conflicts
from .facts import Fact, stable
from .knowledge_graph import project, summary
from .store import ManifestError
from .timeline import timeline, sort_key

DDL = """
CREATE TABLE IF NOT EXISTS investigation_versions(
 case_id TEXT PRIMARY KEY, version TEXT, details TEXT);
CREATE TABLE IF NOT EXISTS investigation_records(
 case_id TEXT, kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(case_id,kind,id));
"""


def integrity(store,case,chunks):
    import hashlib
    docs = {d.document_id:d for d in store.manifest(case).documents}
    checked = {}
    for c in chunks:
        doc = docs.get(c.document_id)
        if not doc or c.case_id!=case or c.original_filename!=doc.relative_path.split("/")[-1]:
            raise ManifestError("Invalid investigation scope")
        if c.document_id not in checked:
            try:
                checked[c.document_id]=hashlib.sha256(store.safe(doc.relative_path).read_bytes()).hexdigest()
            except OSError:
                raise ManifestError("Original file unavailable. Re-ingest this case.") from None
        if checked[c.document_id]!=c.sha256:
            raise ManifestError("Evidence changed. Re-ingest this case.")


def restore(db,case):
    g = nx.MultiDiGraph(case_id=case)
    events = {}
    for kind,key,raw in db.execute("SELECT kind,id,payload FROM investigation_records WHERE case_id=? ORDER BY kind DESC,id",(case,)):
        d=json.loads(raw)
        if d["case_id"]!=case:
            raise ManifestError("Invalid persisted scope")
        if kind=="node":
            g.add_node(key,**d)
        elif kind=="event":
            events[key]=d
        else:
            if not g.has_node(d["source"]) or not g.has_node(d["target"]):
                raise ManifestError("Missing graph endpoint")
            g.add_edge(d["source"],d["target"],key=key,**d)
    return events,g


def build(store,case):
    with conflicts.LOCK:
        analysis,findings=conflicts.analyze(store,case)
        snapshot,chunks,_=conflicts.snapshot(store,case)
        if analysis["version"]!=snapshot:
            raise ManifestError("Evidence changed. Retry.")
        integrity(store,case,chunks)
        with store.connect() as db:
            db.executescript(DDL)
            db.execute("BEGIN IMMEDIATE")
            saved=db.execute("SELECT version,details FROM investigation_versions WHERE case_id=?",(case,)).fetchone()
            facts=[Fact.model_validate_json(r[0]) for r in db.execute(
                "SELECT payload FROM facts WHERE case_id=? ORDER BY fact_id",(case,))]
            version=stable("timeline-v1",snapshot,[f.fact_id for f in facts],
                           sorted((r["contradiction_id"],r["review_status"]) for r in findings))
            if saved and saved[0]==version:
                events,g=restore(db,case)
                details=dict(json.loads(saved[1]),cached=True,changed_records=0)
            else:
                events=timeline(case,chunks,facts,findings)
                g=project(case,chunks,facts,findings,events)
                records={"node":dict(g.nodes(data=True)),"event":events,
                         "edge":{d["id"]:d for _,_,d in g.edges(data=True)}}
                before=db.total_changes
                for kind,items in records.items():
                    existing={x[0] for x in db.execute(
                        "SELECT id FROM investigation_records WHERE case_id=? AND kind=?",(case,kind))}
                    db.executemany("DELETE FROM investigation_records WHERE case_id=? AND kind=? AND id=?",
                                   [(case,kind,key) for key in existing-items.keys()])
                    db.executemany("""INSERT INTO investigation_records VALUES (?,?,?,?)
                        ON CONFLICT(case_id,kind,id) DO UPDATE SET payload=excluded.payload
                        WHERE payload!=excluded.payload""",
                        [(case,kind,key,json.dumps(d,sort_keys=True)) for key,d in items.items()])
                details=dict(case_id=case,version=version,events=len(events),
                             timed=sum(bool(e["timestamp_normalized"]) for e in events.values()),
                             active_conflicts=sum(e["active_conflict"] for e in events.values()),
                             cached=False,changed_records=db.total_changes-before,**summary(g))
                db.execute("INSERT OR REPLACE INTO investigation_versions VALUES(?,?,?)",
                           (case,version,json.dumps(details)))
            return details,sorted(events.values(),key=sort_key),g
