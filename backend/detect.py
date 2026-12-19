from datetime import datetime
from decimal import Decimal
from itertools import combinations

from .facts import IDENTITIES, PLACES, norm, stable

CONFLICT = "potential_contradiction"
TIMES = {"start", "end", "release", "arrival", "inspection_end", "settlement_time",
         "submission", "flag_time", "move"}


def kind(f):
    if f.quantity is not None:
        return "numerical"
    if f.predicate in TIMES:
        return "temporal"
    if f.predicate in PLACES:
        return "spatial"
    if f.predicate in IDENTITIES:
        return "identity"
    if f.predicate.startswith("order_"):
        return "sequential"
    return "semantic"


def compare(a, b):
    if a.case_id != b.case_id or a.predicate != b.predicate or norm(a.subject) != norm(b.subject):
        return "unrelated", "Different case, event or property."
    if a.event_id != b.event_id:
        return "unrelated", "Different event identifiers."
    if a.timestamp and b.timestamp and kind(a) == "spatial" and a.timestamp != b.timestamp:
        return "ambiguous", "Locations were recorded at different times."
    quals = {a.qualification, b.qualification}
    if "superseded" in quals:
        return "insufficient_information", "Draft or superseded statement."
    if "uncertain" in quals:
        return "ambiguous", "Qualification or entity alignment requires review."
    if not a.object or not b.object:
        return "insufficient_information", "Missing value."
    equal = norm(a.object) == norm(b.object)
    category = kind(a)
    if category == "temporal":
        if not a.timestamp or not b.timestamp:
            return "insufficient_information", "Missing time."
        gap = abs((datetime.fromisoformat(a.timestamp) - datetime.fromisoformat(b.timestamp)).total_seconds())
        tolerance = 300 * sum(f.qualification == "approximate" for f in (a, b))
        equal = gap <= tolerance
    elif category == "numerical":
        if a.unit != b.unit or b.quantity is None:
            return "insufficient_information", "Incompatible units."
        equal = Decimal(a.quantity) == Decimal(b.quantity)
        if not equal and "approximate" in quals:
            return "ambiguous", "No precision bound for estimated quantity."
    elif category == "spatial" and not equal:
        if set(norm(a.object).split()) <= set(norm(b.object).split()) or set(norm(b.object).split()) <= set(norm(a.object).split()):
            return "ambiguous", "Possibly nested locations."
    if not a.polarity or not b.polarity:
        if not equal:
            return "ambiguous", "Negation concerns a different value."
        equal = a.polarity == b.polarity
    elif category == "semantic" and not equal:
        return "ambiguous", "Different wording without explicit opposition."
    if equal:
        return "consistent", "Compatible normalized values and polarity."
    return CONFLICT, f"Different {a.predicate} assertions for {a.subject}."


def hybrid(decision, scores, a, b):
    if decision == "ambiguous" and scores and a.qualification == b.qualification == "asserted" and a.polarity and b.polarity:
        if kind(a) == "semantic" and all(x["score"] >= 0.90 for x in scores.values()):
            if all(x["label"] == "contradiction" for x in scores.values()):
                return CONFLICT
            if all(x["label"] == "entailment" for x in scores.values()):
                return "consistent"
    return decision


def candidates(facts):
    groups = {}
    for f in facts:
        groups.setdefault((f.case_id, norm(f.subject), f.predicate), []).append(f)
    for group in groups.values():
        for a, b in combinations(group, 2):
            if a.document_id == b.document_id or a.source["sha256"] == b.source["sha256"]:
                continue
            if norm(a.original_claim) == norm(b.original_claim) and a.method == b.method:
                continue
            yield a, b


def statement(f):
    return " ".join([f.original_claim] + [s["excerpt"] for s in f.premises])


def record(a, b, scores):
    rule, why = compare(a, b)
    result = hybrid(rule, scores, a, b)
    sources = [a.source, *a.premises, b.source, *b.premises]
    if scores:
        # Symmetric entailment is a semantic agreement signal, never a truth score.
        agreement = min(s["score"] if s["label"] == "entailment" else 0 for s in scores.values())
    else:
        agreement = None
    return dict(semantic_agreement=agreement, contradiction_id=stable(*sorted([a.fact_id, b.fact_id])), case_id=a.case_id,
                contradiction_type=kind(a), cluster_id=stable(a.case_id, a.event_id),
                fact_a=a.model_dump(), fact_b=b.model_dump(), source_a=a.source, source_b=b.source,
                sources=sources, rule_findings=dict(result=rule, reason=why), nli=scores,
                result=result, detection_method="hybrid" if scores else "rules_only",
                explanation=f"{a.subject} / {a.predicate}: {a.object} ({'affirmed' if a.polarity else 'denied'}) vs "
                            f"{b.object} ({'affirmed' if b.polarity else 'denied'}). {why}",
                alternative_explanations=["Recording or transcription error", "Different scope or amended record"],
                review_status="unreviewed", review_notes="")


def clusters(records):
    groups = {}
    for r in records:
        group = groups.setdefault(r["cluster_id"], {"ids": [], "sources": {}, "distinct_wordings": set()})
        group["ids"].append(r["contradiction_id"])
        for src in r["sources"]:
            group["sources"][stable(src)] = src
            group["distinct_wordings"].add(norm(src["excerpt"]))
    return [dict(cluster_id=k, contradiction_ids=g["ids"], sources=list(g["sources"].values()),
                 distinct_wordings=len(g["distinct_wordings"])) for k, g in groups.items()]
