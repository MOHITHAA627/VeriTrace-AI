"""Timeline projections over source statements and existing Phase 6 facts."""
from collections import defaultdict
from datetime import datetime
import re

from .facts import EVENT, source, stable
from .temporal import temporal, stamp

CLOSED = {"false_positive","explained_discrepancy"}
ACTIONS = {
    "settled":"settlement","settlement_time":"settlement","terminal_site":"release_site",
    "login_site":"login_site","unloading_site":"unloading","flag_time":"risk_flag",
    "queue_code":"queue_assignment","device_code":"device_record","bin_code":"bin_assignment",
    "exported":"export","printed":"printing","final":"physical_count","expected":"planned_count",
    "invoices":"invoice_count","pass_issued":"pass_issuance","waiver_received":"waiver_receipt",
    "reviewer":"review_assignment","clerk":"receiving_assignment","owner":"ownership",
    "damage_seen":"inspection_finding","read_only":"read_only_change","recount_requested":"recount",
    "fee":"fee_record","beneficiary_alias":"beneficiary_record","collection_code":"collection_record",
    "product_code":"product_record","risk_flag":"risk_flag","legal_payee":"payee_record",
    "storage_zone":"zone_record","collection":"collection_record","product":"product_record",
    "device":"device_record","queue":"queue_assignment"}
TIMED = {"release","settlement_time","start","end","arrival","inspection_end","move",
         "submission","flag_time"}
EXTRA = [(r"reconciliation (?:session )?(?:opened|started)","reconciliation"),
         (r"finished settling","settlement"),(r"review request","review_request"),
         (r"alarm fired","alarm"),(r"variance form","variance_submission")]


def marker(ref):
    return (ref["chunk_id"],str(sorted(ref["location"].items())),ref.get("start_char"))


def convention(c):
    for ref in c.references:
        value = ref.columns.get("context","") if ref.columns else ref.excerpt
        m = re.fullmatch(re.escape(c.case_id)+r" \| (\d{4}-\d\d-\d\d) \| Times UTC unless offset shown",value)
        if m:
            return m[1],source(c,ref)
    return None,None


def action(facts,text):
    for f in facts:
        if f.predicate in TIMED:
            return ACTIONS.get(f.predicate,f.predicate)
    for f in facts:
        if f.predicate.startswith("order_"):
            return f.predicate
    for pattern,name in EXTRA:
        if re.search(pattern,text,re.I) and stamp(text):
            return name
    for f in facts:
        if f.predicate in ACTIONS and re.fullmatch(r"(?:TX|S|L)\d+",f.subject):
            return ACTIONS[f.predicate]
    return None


def timeline(case,chunks,facts,findings):
    by_ref, reviews = defaultdict(list),defaultdict(dict)
    for f in facts:
        by_ref[marker(f.source)].append(f)
    for r in findings:
        for s in r["sources"]:
            reviews[marker(s)][r["contradiction_id"]] = r["review_status"]
    conventions = {}
    for c in chunks:
        day,header = convention(c)
        if day:
            conventions[c.document_id] = (day,header)
    events = {}
    for c in chunks:
        day,header = conventions.get(c.document_id,(None,None))
        utc = next((r for r in c.references if str(r.location.get("json_path","")).endswith(".utc")),None)
        for ref in c.references:
            src = source(c,ref)
            fs = sorted(by_ref[marker(src)],key=lambda f:(f.method=="typed_join",f.fact_id))
            text = ref.excerpt
            if "json_path" in ref.location and not ref.location["json_path"].endswith(".message"):
                continue
            name = action(fs,text)
            if not name:
                continue
            entity = fs[0].subject if fs else next(iter(EVENT.findall(text)),None)
            # CSV context is document metadata. A log's recorded UTC may describe a receipt.
            raw = None if ref.columns else stamp(text)
            receipt = bool(re.search(r"receipt|previously|reported earlier",text,re.I))
            if not raw and utc and not receipt:
                raw = utc.excerpt
            time = temporal(raw,day,"UTC" if day else None)
            if not raw:
                time["calendar_date"] = None
            refs = [src]
            if utc:
                refs.append(source(c,utc))
            if header and raw and marker(src)!=marker(header):
                refs.append(header)
            instant = time["timestamp_normalized"]
            # Do not merge accounts based solely on vague timing or common identifiers.
            group = stable(case,entity,name)
            key = stable(group,instant or text.strip().casefold(),time["timestamp_precision"])
            ev = events.setdefault(key,dict(event_id=key,case_id=case,event_type=name,
                event_group_id=group,event_description=text,subject=entity,related_entities=[],
                related_document_ids=[],fact_ids=[],location=None,original_evidence_excerpt=text,
                source_reference=src,source_references=[],accounts=[],reviews={},uncertainty=[],**time))
            ev["accounts"].append(dict(source_reference=src,time=time,recorded_utc=utc.excerpt if utc else None))
            if receipt:
                ev["uncertainty"].append("Receipt time is not assigned to the underlying event.")
            if time["time_status"]!="normalized":
                ev["uncertainty"].append("Time "+time["time_status"])
            for f in fs:
                ev["fact_ids"].append(f.fact_id)
                if f.location and f.method!="typed_join":
                    ev["location"]=f.location
                if f.qualification not in ("asserted","corrected"):
                    ev["uncertainty"].append(f.qualification)
                if not f.polarity:
                    ev["uncertainty"].append("Negative assertion, occurrence not established")
            ev["reviews"].update(reviews[marker(src)])
            ev["source_references"].extend(refs)
            ev["related_document_ids"].append(c.document_id)
    for ev in events.values():
        ev["source_references"]=list({marker(s):s for s in ev["source_references"]}.values())
        for key in ("related_document_ids","fact_ids","uncertainty"):
            ev[key]=sorted(set(ev[key]))
        ev["associated_contradiction_ids"]=sorted(ev["reviews"])
        ev["active_conflict"]=any(s not in CLOSED for s in ev["reviews"].values())
        ev["event_status"]="conflicting" if ev["active_conflict"] else "uncertain" if ev["uncertainty"] else "documented"
    return events


def sort_key(event):
    return (not event["timestamp_normalized"],event["timestamp_normalized"] or "",event["event_id"])


def in_window(event,start,end):
    stamp = event["timestamp_normalized"]
    if event["time_status"]=="interval":
        lo,hi=(datetime.fromisoformat(event["time_interval"][key]["timestamp_normalized"])
               for key in ("start","end"))
        return (not start or hi>=start) and (not end or lo<=end)
    if not stamp:
        return False
    when = datetime.fromisoformat(stamp)
    return (start is None or when>=start) and (end is None or when<=end)
