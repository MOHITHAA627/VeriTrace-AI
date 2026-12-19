"""Manual execution only. Evaluation labels are consumed after inference."""
import argparse
import json
import re
from statistics import mean

from backend import llm, rag
from backend.ranking import Search
from backend.search_api import engine
from backend.store import ROOT

OUT = ROOT / "evaluation"


def choose(questions, full=False):
    if full:
        return questions
    # One question per category, rotating cases in file order.
    kinds = list(dict.fromkeys(q["category"] for q in questions))
    cases = list(dict.fromkeys(q["case_id"] for q in questions))
    return [next(q for q in questions if q["category"] == kind and q["case_id"] == cases[i % len(cases)])
            for i, kind in enumerate(kinds)]


def exact(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def metrics(q, answer, sources):
    def matches(gold, cite):
        return (gold["document_id"] == cite.document_id and gold["location"] == cite.source_location
                and gold["excerpt"] in cite.excerpt)

    covered = sum(any(matches(gold, c) for c in answer.citations) for gold in q["citations"])
    return dict(abstained=answer.answer_status == "insufficient_evidence",
                valid=sum(c in sources for c in answer.citations), cited=len(answer.citations),
                covered=covered, required=len(q["citations"]),
                exact_match=None if q["should_abstain"] else
                exact(re.sub(r"\[S\d+\]", "", answer.answer)) == exact(q["expected_answer"]))


def ratio(n, d):
    return n / d if d else None


def summarize(rows):
    measured = [r for r in rows if "metrics" in r]
    def total(key):
        return sum(r["metrics"][key] for r in measured)
    unsupported = [r for r in measured if r["should_abstain"]]
    supported = [r for r in measured if not r["should_abstain"]]
    return dict(completed=len(measured), citation_validity=ratio(total("valid"), total("cited")),
                gold_citation_coverage=ratio(total("covered"), total("required")),
                normalized_exact_match=ratio(sum(r["metrics"]["exact_match"] for r in supported), len(supported)),
                abstention_accuracy=ratio(sum(r["metrics"]["abstained"] == r["should_abstain"]
                                              for r in measured), len(measured)),
                unsupported_abstention=ratio(sum(r["metrics"]["abstained"] for r in unsupported), len(unsupported)),
                average_ms=mean(r["answer"]["processing_time_ms"] for r in measured) if measured else None,
                semantic_correctness=None, unsupported_factual_assertions=None)


def review(report):
    completed = [r for r in report["rows"] if "answer" in r]
    judgments = [r["review"] for r in completed]
    correct = [r["semantically_correct"] for r in judgments if type(r["semantically_correct"]) is bool]
    counts = [r["unsupported_assertions"] for r in judgments
              if type(r["unsupported_assertions"]) is int and r["unsupported_assertions"] >= 0]
    return dict(completed=len(completed), correctness_reviewed=len(correct),
                semantic_correctness=ratio(sum(correct), len(correct)), assertions_reviewed=len(counts),
                unsupported_factual_assertions=sum(counts) if counts else None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", choices=["pilot", "full"])
    parser.add_argument("--approved-full-run", action="store_true")
    parser.add_argument("--review", choices=["pilot", "full"])
    args = parser.parse_args()
    if args.review:
        path = OUT / ("rag_" + args.review + ".json")
        report = json.loads(path.read_text(encoding="utf8"))
        print(json.dumps(review(report), indent=2))
        return
    pilot = OUT / "rag_pilot.json"
    full = args.live == "full"
    if full and (not args.approved_full_run or not pilot.exists() or
                 json.loads(pilot.read_text(encoding="utf8"))["summary"]["completed"] != 5):
        parser.error("Run and review the pilot first. Full evaluation needs explicit approval.")
    cfg = llm.Settings.load() if args.live else None
    rows = []
    questions = json.loads((OUT / "questions.json").read_text(encoding="utf8"))
    for q in choose(questions, full):
        case, question = q["case_id"], q["question"]
        hits = engine.search(case, Search(query=question, top_k=8))
        sources, omitted = rag.context(case, question, hits, engine.store.manifest(case))
        row = dict(question_id=q["question_id"], category=q["category"], should_abstain=q["should_abstain"],
                   source_count=len(sources), omitted=omitted,
                   input_bytes=len((rag.SYSTEM + rag.pack(question, sources)).encode()),
                   review=dict(semantically_correct=None, unsupported_assertions=None))
        rows.append(row)
        if args.live:
            try:
                result = rag.ask(engine, case, rag.Ask(question=question), cfg)
            except llm.Failure as exc:
                row["error"] = exc.detail
                break
            row.update(answer=result.model_dump(), metrics=metrics(q, result, sources))
    report = dict(mode=args.live or "dry", rows=rows, summary=summarize(rows))
    path = OUT / ("rag_" + report["mode"] + ".json")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(path, report["summary"], "input bytes", sum(r["input_bytes"] for r in rows))
    if any("error" in r for r in rows):
        raise SystemExit("Stopped after provider failure. Review the sanitized report.")


if __name__ == "__main__":
    main()
