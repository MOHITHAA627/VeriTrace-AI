"""Offline stage replay using one deterministic extractive mock, never the provider SDK."""
import json
import re
import tempfile
from collections import Counter
from pathlib import Path
from statistics import mean

from backend import llm, rag, citations
from backend.facts import norm
from backend.ranking import tokens
from backend.retrieval import Engine
from backend.store import ROOT, Store

OUT = ROOT / "evaluation"
CFG = llm.Settings("mock","lexical-excerpt",llm.SecretStr("unused-offline-mock-key"))


def excerpt_mock(cfg, system, payload):
    """A deliberately limited reader: copy one overlapping line, even for unsupported requests."""
    data = json.loads(payload)
    q = set(tokens(data["question"])) - {"the","for","a","in","of","to","and","what","was","is"}
    def rank(c):
        return len(q.intersection(tokens(c["excerpt"].replace("_"," "))))
    source = max(data["sources"],key=rank)
    return llm.Draft(status="answered",limitations=[],claims=[
        llm.Claim(kind="fact",text=source["excerpt"],sources=[source["citation_id"]])])


def ratio(a,b):
    return round(a/b,4) if b else None


def score(q,answer,engine):
    cited = answer.citations
    valid = 0
    for citation in cited:
        try:
            citations.snapshot(engine.store,answer.case_id,[citation])
            valid += 1
        except llm.Failure:
            pass
    abstain = answer.answer_status=="insufficient_evidence"
    def present(g):
        return any(g["document_id"]==c.document_id and g["location"]==c.source_location
                   and g["excerpt"] in c.excerpt for c in cited)
    complete = bool(q["citations"]) and all(map(present,q["citations"]))
    # Score source-faithful quotation independently of semantic answer correctness.
    lines = [line for line in answer.answer.splitlines() if re.search(r"\[S\d+\]",line)]
    linked = [line for line in lines if any(f"[{c.citation_id}]" in line for c in cited)]
    faithful = [line for line in linked if any(f"[{c.citation_id}]" in line and c.excerpt in line for c in cited)]
    proxy = abstain if q["should_abstain"] else complete and (
        norm(q["expected_answer"]) in norm(answer.answer) if q["category"]!="contradiction"
        else answer.answer_status=="conflicting_evidence")
    return dict(id=q["question_id"],category=q["category"],status=answer.answer_status,answer=answer.answer,
                required_abstention=q["should_abstain"],abstain=abstain,complete=complete,
                automatic_proxy=proxy,claims=len(lines),linked=len(linked),supported=len(faithful),
                valid=valid,citations=len(cited),ms=answer.processing_time_ms,attempts=answer.regeneration_attempts,
                references=[(c.document_id,c.source_location) for c in cited])


def metrics(rows):
    unsupported = [r for r in rows if r["required_abstention"]]
    answerable = [r for r in rows if not r["required_abstention"]]
    conflicts = [r for r in rows if r["category"]=="contradiction"]
    partial = [r for r in rows if r["status"]=="partially_answered"]
    total = lambda key:sum(r[key] for r in rows)
    return dict(answer_proxy=ratio(total("automatic_proxy"),len(rows)),
                citation_validity=ratio(total("valid"),total("citations")),
                claim_coverage=ratio(total("linked"),total("claims")),
                support_precision=ratio(total("supported"),total("claims")),
                unsupported_rate=ratio(total("claims")-total("supported"),total("claims")),
                correct_abstention=ratio(sum(r["abstain"] for r in unsupported),len(unsupported)),
                incorrect_abstention=ratio(sum(r["abstain"] for r in answerable),len(answerable)),
                conflict_quality=ratio(sum(r["automatic_proxy"] for r in conflicts),len(conflicts)),
                partial_count=len(partial), partial_complete=ratio(sum(r["complete"] for r in partial),len(partial)),
                mean_ms=round(mean(r["ms"] for r in rows),2),claims=total("claims"),citations=total("citations"),
                retries=total("attempts"),statuses=dict(Counter(r["status"] for r in rows)))


def main():
    questions = json.loads((OUT/"questions.json").read_text(encoding="utf8"))
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        # Keep mock queries out of the application audit trail.
        store = Store(database=Path(tmp)/"offline.sqlite3")
        with Store().connect() as original,store.connect() as clone:
            original.backup(clone)
        engine = Engine(store)
        engine.search("CASE001",rag.Search(query="warm up"))
        for phase in [5,6,7]:
            rows = []
            for q in questions:
                result = rag.pipeline(engine,q["case_id"],rag.Ask(question=q["question"]),CFG,excerpt_mock,phase)
                rows.append(score(q,result,engine))
            results[str(phase)] = dict(metrics=metrics(rows),rows=rows)
            print(phase,metrics(rows),flush=True)
    report = dict(provider="offline extractive mock",questions=len(questions),stages=results)
    (OUT/"validation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    lines = ["# Offline answer validation comparison", "",
             "One deterministic quotation mock, real local retrieval, 48 answerable and 12 unsupported questions.",
             "These results describe pipeline behavior with an intentionally limited generator. No live LLM was used.",
             "", "|Metric|Phase 5|Phase 6|Phase 7|","|---|---:|---:|---:|"]
    for key in results["5"]["metrics"]:
        if key!="statuses":
            lines.append("|"+key+"|"+"|".join(str(r["metrics"][key]) for r in results.values())+"|")
    lines += ["", "The answer proxy requires complete labeled sources plus an answer substring, conflict status or correct abstention.",
              "It is not semantic accuracy. Citation rates concern emitted citations only. See [rubric](../docs/validation.md)."]
    (OUT/"validation.md").write_text("\n".join(lines)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
