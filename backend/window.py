"""Route explicit time windows to the same verified excerpt pipeline as search."""
import re
from datetime import datetime

from .investigation import build
from .conflicts import analyze
from .models import Reference
from .ranking import Hit
from .temporal import CLOCK, DATE, day_value, temporal


def asks_window(question):
    return bool(re.search(r"\b(?:between|from)\b.*?\b(?:and|to|until)\b",question,re.I)
                and len([m for m in CLOCK.finditer(question) if m[2] or m[5]])>=2)


def window(store,case,question):
    _,events,_ = build(store,case)
    headers = {s["excerpt"].split(" | ")[1] for e in events for s in e["source_references"]
               if s["excerpt"].startswith(case+" | ") and s["excerpt"].endswith("Times UTC unless offset shown")}
    dm = DATE.search(question)
    day = day_value(dm[0]) if dm else next(iter(headers)) if len(headers)==1 else None
    zone = "UTC" if len(headers)==1 else None
    result = temporal(question,day,zone)
    if result["time_status"]!="interval" or (dm and not day):
        return [],"Specify an unambiguous date, time range and UTC offset.",{}
    interval = result["time_interval"]
    start,end = (datetime.fromisoformat(interval[k]["timestamp_normalized"]) for k in ("start","end"))
    note = "Inclusive UTC window " + start.isoformat()+" to "+end.isoformat()+"."
    if not dm or not re.search(r"UTC|GMT|[+-]\d\d:?\d\d",question,re.I):
        note += " Missing context uses the single case day and UTC convention printed in the evidence headers."
    note += " Unordered accounts are excluded."
    hits,metadata = [],{}
    for e in events:
        at = e["timestamp_normalized"]
        if not at or not start<=datetime.fromisoformat(at)<=end:
            continue
        for account in e["accounts"]:
            src = account["source_reference"]
            linked = [s for s in e["source_references"] if s["chunk_id"]==src["chunk_id"]
                      and str(s["location"].get("json_path","")).endswith(".utc")]
            refs = [Reference.model_validate(s) for s in [src]+linked]
            hits.append(Hit(case_id=case,document_id=src["document_id"],chunk_id=src["chunk_id"],
                            filename=src["filename"],original_excerpt=src["excerpt"],references=refs,
                            rank=len(hits)+1,semantic_similarity=None,bm25_score=None,hybrid_score=None))
            metadata[(src["chunk_id"],src["excerpt"])]=dict(event_id=e["event_id"],utc=at,
                precision=e["timestamp_precision"],active_conflict=e["active_conflict"],reviews=e["reviews"])
    return hits,note,metadata


def window_conflicts(store,case,sources,anchored):
    """Only add both-sided warnings when both excerpts actually fit the requested window."""
    details,records=analyze(store,case)
    selected={s.citation_id:s for s in sources if s.citation_id in anchored}
    warnings,linked=[],{}
    for item in records:
        if item["review_status"] in {"false_positive","explained_discrepancy"}:
            continue
        found=[]
        for ref in item["sources"]:
            match=next((s for s in selected.values() if s.chunk_id==ref["chunk_id"] and
                        s.source_location==ref["location"] and s.excerpt==ref["excerpt"]),None)
            if match:
                found.append(match)
        if len(found)==len(item["sources"]):
            warnings.append(dict(contradiction_id=item["contradiction_id"],category=item["contradiction_type"],
                                 review_status=item["review_status"],citation_ids=[s.citation_id for s in found]))
            linked.update({s.citation_id:s for s in found})
    return details,warnings,list(linked.values())
