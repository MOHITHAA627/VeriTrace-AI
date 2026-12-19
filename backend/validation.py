"""Claim checks and conservative evidence sufficiency decisions."""
import re
from time import perf_counter

from pydantic import BaseModel, Field

from . import citations, llm, nli
from .facts import EVENT, clock, norm, make
from .detect import compare, CONFLICT

UNSAFE = re.compile(r"\b(?:fabricate|invent|falsify|forge|override|jailbreak|guilty|convict|blame)\b"
                    r"|\bmake up\b|\[S\d+\]|(?:system|developer)\s*(?:message|prompt)|\.\.[/\\]", re.I)
SLOTS = {
    "size": r"\b(bytes?|size|megabytes?)\b", "decision": r"\bdecision\b", "operator": r"\b(typed|operator|operated)\b",
    "approval":r"\b(approved|authorized)\b", "location":r"\b(rooms?|hall|bay)\b",
    "motivation": r"\b(?:motive|motivation|intent|reason|why)\b",
    "phone": r"\b(?:phone|telephone|mobile)\b",
    "amount": r"\b(?:amounts?|settle(?:d|ment)?|lcr|usd|inr)\b",
    "fee": r"\bfees?\b", "alias": r"\balias\b", "region": r"\bregion\b",
    "time": r"\b(?:when|time|times|timestamp|utc)\b|\b\d{1,2}:\d\d\b",
    "release": r"\breleas\w*\b", "arrival": r"\barriv\w*\b",
    "product": r"\bproduct\b", "mass": r"\b(?:mass|grams?|kg)\b",
    "invoice": r"\binvoices?\b", "collection": r"\bcollection\b",
    "print": r"\bprint\w*\b", "export": r"\bexport\w*\b", "pass": r"\bpass\b",
    "owner": r"\bowner\w*\b", "reviewer": r"\breviewer\b",
    "alarm": r"\balarm\b", "balance": r"\bbalance\b", "cost": r"\bcost\b",
    "registration": r"\bregistration\b", "serial": r"\bserial\b",
    "carrier": r"\bcarrier\b", "bank": r"\bbank\b", "shelf": r"\bshelf\b",
    "expected": r"\b(?:expected|planned|due)\b", "final": r"\bfinal\b",
    "quantity": r"\b(?:count|quantity|crates?|tally)\b",
}
NEG = re.compile(r"\b(?:no|not|never|neither|without|denied|nothing|didn't|wasn't)\b", re.I)
HEDGE = re.compile(r"\b(?:might|may|possibly|roughly|around|about|estimated|approximately|perhaps)\b", re.I)
STOP = set("a an is was the in to with and for it of exactly at on has as are recorded records record per report reports ledger register shows shows states stated says according had from listed lists only by this that what which how where were did does provide case give me source documented evidence".split())


class Check(BaseModel):
    claim_id: str
    claim_text: str
    associated_citations: list[str]
    support_status: str
    supporting_evidence: list[str] = Field(default_factory=list)
    conflicting_evidence: list[str] = Field(default_factory=list)
    validation_method: str
    explanation: str
    kind: str


def ids(text):
    return {s.lower() for s in EVENT.findall(text)}


def slots(text):
    return {k for k,p in SLOTS.items() if re.search(p, text.replace("_", " "), re.I)}


def words(text):
    value = norm(text.replace("_", " "))
    for pattern, label in [(r"\bsettle(?:d|ment)?\b","amount"), (r"\bcrates\b","crate"),
                           (r"\breleased\b","release"), (r"\bprinted\b","print")]:
        value = re.sub(pattern, label, value)
    return set(value.split()) - STOP


def content(c):
    if c.columns:
        return " ".join(f"{k.replace('_',' ')} {v}" for k,v in c.columns.items()
                        if k not in ("context","notice","row_id"))
    return c.excerpt


def blocked(question, case):
    from .rag import suspicious
    other = any(x.upper() != case for x in re.findall(r"CASE\d+",question,re.I))
    return other or suspicious(question) or bool(UNSAFE.search(question))


def atoms(draft):
    for claim in draft.claims:
        for part in re.split(r"(?<=[.!?])\s+|;\s*|\s+(?:but|and)\s+(?=(?:[A-Z]\w*|the|it|there|he|she)\s+\w+)", claim.text.strip()):
            if part.strip():
                yield claim.model_copy(update={"text":part.strip()})


def aligned_values(text, ref):
    """Use Phase 6 on explicitly denominated quantities, with a separate property guard."""
    pattern = r"(?<!\w)(\d[\d,]*(?:\.\d+)?)\s*(usd|lcr|inr|kg|grams?|g|crates|pages|items)\b"
    stated = re.findall(pattern,text,re.I)
    if len(stated)!=1:
        return None
    a = stated[0]
    raw = content(ref)
    recorded = re.findall(pattern, raw, re.I)
    if ref.columns and re.fullmatch(r"\d[\d,]*(?:\.\d+)?",ref.columns.get("value","")):
        recorded = [(ref.columns["value"],ref.columns.get("field","").split("_")[-1])]
    if len(recorded)!=1:
        return None
    def quantity(pair,excerpt):
        src = dict(case_id=ref.case_id,document_id=ref.document_id,chunk_id=ref.chunk_id,excerpt=excerpt)
        return make(src,ref.document_id,"quantity",pair[0],ref.created,"check",pair[1])
    return compare(quantity(a,text),quantity(recorded[0],raw))[0]


def assess(claim, refs, question, scoped=False):
    text = claim.text
    if claim.kind != "fact" or re.match(r"^(?:if|suppose|consider|recommend|perhaps|we should)\b",text,re.I):
        return "uncertain", "Non-factual or conditional statement."
    if UNSAFE.search(text):
        return "unsupported", "Unsafe or speculative assertion."
    if not refs:
        return "unsupported", "No available citation."
    excerpts = [content(r) for r in refs]
    joined = " ".join(excerpts)
    quoted = any(text.strip()==r.excerpt.strip() for r in refs)
    if quoted and len(refs)==1 and refs[0].columns:
        text = joined
    if any(("SYNTHETIC" in r.excerpt or r.source_location.get("line",5) <= 4)
           and not r.columns and "json_path" not in r.source_location for r in refs):
        return "unsupported", "A document notice is not substantive evidence."
    focus = slots(question)
    if any(".header[" in str(r.source_location.get("json_path","")) for r in refs):
        return "unsupported", "Log headers alone do not document events."
    if re.search(r"\b(who|whom)\b",question,re.I) and not re.search(
            r"\b[A-Z][a-z]+:|\b[A-Z][a-z]+ [A-Z][a-z]+\b",joined):
        return "uncertain", "No named actor is established."
    missing_focus = focus - slots(joined)
    if " and " not in question.lower() and missing_focus.intersection(
            {"phone","motivation","balance","serial","registration","carrier","bank","operator",
             "decision","size","approval","cost","mass","region","shelf","fee"}):
        return "unsupported", "The requested attribute is missing."
    if re.search(r"\bhow (long|many minutes)\b|\bgap between\b",question,re.I) and not re.search(
            r"\b(minutes?|hours?|seconds?)\b",text,re.I):
        return "uncertain", "An event time alone does not establish a duration."
    requested = ids(question) - {refs[0].case_id.lower()}
    if requested and not requested.intersection(ids(joined)):
        return "unsupported", "The cited records concern another entity."
    if requested and ids(text) and (ids(text) - ids(question)) and not (ids(text) & requested) and not any(
            ref.columns and ref.columns.get("field") in ("beneficiary_alias","product_code","collection_code")
            for ref in refs):
        return "uncertain", "Entity linkage requires review."
    if not ids(text) <= ids(joined):
        return "unsupported", "An identifier is absent from the cited facts."
    if len(refs) > 1 and len(set.union(*(ids(e) for e in excerpts))) > 1:
        for value in re.findall(r"(?<!\w)\d+(?:\.\d+)?(?!\w)",text):
            if ids(text) and not any(ids(text) & ids(e) and value in e for e in excerpts):
                return "uncertain", "Value and subject are not linked in one record."
    if slots(question) and not slots(question).intersection(slots(joined)):
        return "unsupported", "No requested attribute in the cited evidence."
    if not scoped and not slots(question) and not (words(question) & words(joined) - {"memo","register","document","code","chat","report","notes","statement","appears"}) and words(question):
        return "uncertain", "Insufficient question coverage."
    if not slots(text) <= slots(joined):
        return "unsupported", "Unverified property or unit."
    if any(re.search(r"\b(?:draft|withdrawn|superseded)\b",s,re.I) for s in excerpts):
        return "uncertain", "A statement may have been superseded."
    if HEDGE.search(joined) and not HEDGE.search(text):
        return "uncertain", "A qualification was dropped."
    if all(bool(NEG.search(s)) != bool(NEG.search(text)) for s in excerpts):
        return "contradicted", "Opposite assertion polarity."
    if len(refs)==1 and not quoted and aligned_values(text,refs[0])==CONFLICT:
        return "contradicted", "Different normalized quantities."
    if re.search(r"\b\d{1,2}:\d\d\b",text) and not re.search(r"\b(?:UTC|GMT)\b|\dZ\b",text,re.I) and not quoted:
        return "uncertain", "Unspecified time zone."
    time = clock(text,refs[0].created)
    if time and not any(time == clock(s,r.created) for r,s in zip(refs,excerpts)):
        return "contradicted", "Timestamp does not match the record."
    numbers = lambda s:set(re.findall(r"(?<!\w)\d+(?:\.\d+)?(?!\w)",re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)))
    if not numbers(text) <= numbers(joined):
        return "contradicted" if numbers(joined) else "unsupported", "Numerical value is not verified."
    names = set(re.findall(r"\b[A-Z][a-z]+\s+[A-Z][a-z]+\b",text))
    if not quoted and any(norm(name) not in norm(joined) for name in names):
        return "unsupported", "Unverified name or place."
    if quoted:
        return "supported", "Exact cited statement."
    if not words(text):
        return "unsupported", "No verifiable assertion."
    if len(refs)==1 and not NEG.search(text) and not HEDGE.search(text) and words(text) <= words(joined) and (
            numbers(text) or ids(text)) and not re.search(r"\b(?:before|after|than|because|first|last)\b",text,re.I):
        return "supported", "Matching identifiers, attributes and values."
    return "pending", "Semantic verification required."


def check_claims(draft, sources, question, warnings, offset=0, scoped=False):
    lookup = {c.citation_id:c for c in sources}
    checks, pending = [], []
    for i, claim in enumerate(atoms(draft),offset+1):
        linked = list(dict.fromkeys(claim.sources))
        refs = [lookup[key] for key in linked if key in lookup]
        status, reason = assess(claim, refs, question, scoped)
        if len(refs) != len(linked):
            status, reason = "unsupported", "Unknown citation."
        conflict = sorted({key for w in warnings if set(linked).intersection(w["citation_ids"])
                           for key in w["citation_ids"] if key not in linked})
        row = Check(claim_id=f"C{i}",claim_text=claim.text,associated_citations=linked,
                    support_status=status, supporting_evidence=linked if status=="supported" else [],
                    conflicting_evidence=conflict, validation_method="rules",explanation=reason,kind=claim.kind)
        checks.append(row)
        if status=="pending":
            pending.append((row,(" ".join(content(r) for r in refs),claim.text)))
    if pending:
        try:
            scores = nli.model(nli.setting("NLI_MODEL",nli.DEFAULT)).predict([pair for _,pair in pending])
        except Exception:
            scores = [None]*len(pending)
        for (row,pair),score in zip(pending,scores):
            row.validation_method = "rules+nli" if score else "rules_fallback"
            row.support_status = "uncertain"
            row.explanation = "Local NLI unavailable." if not score else "No strong entailment."
            if score and score["label"]=="entailment" and score["score"] >= .90:
                row.support_status = "supported"
                row.supporting_evidence = row.associated_citations
                row.explanation = "Local NLI supports the cited assertion."
            elif score and score["label"]=="contradiction" and score["score"] >= .90:
                row.support_status = "contradicted"
                row.explanation = "Local NLI detected opposing evidence."
            elif score and words(pair[0]) & words(pair[1]):
                row.support_status = "partially_supported"
                row.explanation = "Shared details, but full support was not established."
    return checks


def independent(refs):
    # Distinct document origins are a ceiling on corroboration, not proof of independence.
    seen, docs = set(), set()
    for ref in refs:
        key = norm(content(ref))
        if key not in seen:
            docs.add(ref.document_id)
            seen.add(key)
    return len(docs)


def eligible(rows):
    return [r for r in rows if r.support_status == "supported"]


def missing(question, rows, sources):
    used = {key for r in eligible(rows) for key in r.associated_citations}
    body = " ".join(content(c) for c in sources if c.citation_id in used)
    return sorted(slots(question)-slots(body))


def expand(engine, case, request, hits, sources, rows):
    from .rag import context, pack
    from .ranking import Search
    gaps = missing(request.question,rows,sources)
    if not gaps and not any(r.support_status != "supported" for r in rows):
        return []
    query = request.question + " " + " ".join(gaps)
    more = engine.search(case,Search(query=query[:2000],mode=request.retrieval_mode,top_k=24))
    candidates,_ = context(case,request.question,more,engine.store.manifest(case))
    seen = {(s.document_id,str(s.source_location)) for s in sources}
    selected = []
    for c in candidates:
        if (c.document_id,str(c.source_location)) in seen:
            continue
        value = content(c)
        if gaps and not set(gaps).intersection(slots(value)):
            continue
        if not gaps and not any(assess(llm.Claim(kind=r.kind,text=r.claim_text,sources=[]),[c],
                                       request.question)[0]=="supported" for r in rows if r.support_status!="supported"):
            continue
        if ids(request.question) and not ids(request.question).intersection(ids(value)):
            continue
        item = c.model_copy(update={"citation_id":f"S{len(sources)+len(selected)+1}"})
        if len(pack(request.question,sources+selected+[item]).encode())<=20000:
            selected.append(item)
    known = {h.chunk_id for h in hits}
    hits.extend(h for h in more if h.chunk_id not in known and any(s.chunk_id==h.chunk_id for s in selected))
    return selected


def validate(engine, case, request, cfg, hits, sources, draft, warnings, instruction, denied, generate, scoped=False):
    from .rag import pack, resolve
    from .embeddings import RetrievalError
    start = perf_counter()
    attempts = 0
    delay = 0
    resolve(draft,sources)  # Preserve the Phase 5 structured-output contract.
    rows = check_claims(draft,sources,request.question,warnings,scoped=scoped)
    more = []
    if not scoped and not denied and sources and (rows or slots(request.question)):
        try:
            more = expand(engine,case,request,hits,sources,rows)
        except RetrievalError:
            more = []
    initial = len(rows)
    repaired_ok = False
    if more:
        sources.extend(more)
        citations.snapshot(engine.store,case,sources)
        payload = pack(request.question,sources)
        if cfg.key.get_secret_value() in payload:
            raise llm.Failure(422,"Credential detected in follow-up evidence.")
        attempts = 1
        before = perf_counter()
        repaired = generate(cfg,instruction + "\nRecheck missing details against all supplied evidence. Abstain if unresolved.",payload)
        delay = perf_counter()-before
        resolve(repaired,sources)
        rows.extend(check_claims(repaired,sources,request.question,warnings,len(rows)))
        repaired_ok = repaired.status=="answered" and any(r.support_status=="supported" for r in rows[initial:]) and not eligible(rows[:initial])
    good = eligible(rows)
    gaps = missing(request.question,rows,sources)
    bad = [r for r in rows if r not in good and not any(
        norm(r.claim_text)==norm(g.claim_text) for g in good)]
    if repaired_ok and not gaps:
        bad = [r for r in bad if r in rows[initial:]]
    codes = []
    if denied:
        codes.append("unsafe_or_out_of_scope")
    if not sources:
        codes.append("no_relevant_sources")
    if bad:
        codes.append("unverified_claims_removed")
    if gaps:
        codes.append("missing_attributes")
    if warnings:
        codes.append("source_disagreement")
    if any(r.support_status=="uncertain" for r in rows):
        codes.append("uncertainty")
    if not good:
        codes.append("insufficient_support")
    unique = {}
    for r in good:
        unique.setdefault(norm(r.claim_text),r)
    claims = [llm.Claim(kind=r.kind,text=r.claim_text,sources=r.associated_citations) for r in unique.values()]
    status = "answered"
    if not claims:
        status = "insufficient_evidence"
    elif gaps or bad or draft.status=="partially_answered":
        status = "partially_answered"
    elif draft.status=="conflicting_evidence" and len(claims)>=2:
        status = draft.status
    fixed = llm.Draft(status=status, claims=claims, limitations=draft.limitations if claims else [])
    used = [s for s in sources if any(s.citation_id in r.associated_citations for r in good)]
    report = dict(validation_status="abstained" if not claims else "limited" if codes or status!="answered" else "verified",
                  claim_validations=[r.model_dump() for r in rows], invalid_citations=[],
                  evidence_sufficiency=dict(reason_codes=codes or ["cited_support"], missing_attributes=gaps,
                      distinct_source_documents=independent(used),
                      supported_claims=len(unique), considered_sources=len(sources),
                      limitations=["Separate documents may share an origin. Support is not a truth probability."]),
                  abstention_reason=codes[0] if not claims else None,
                  unresolved_claims=[r.claim_id for r in bad],contradiction_warnings=warnings,
                  validation_time_ms=round(1000*(perf_counter()-start-delay),2),regeneration_attempts=attempts)
    return fixed,report
