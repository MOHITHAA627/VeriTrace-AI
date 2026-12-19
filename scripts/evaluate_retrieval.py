"""Offline-only benchmark. Run with python -m scripts.evaluate_retrieval."""
import json
from statistics import mean
from time import perf_counter

from backend.ranking import Search
from backend.retrieval import Engine
from backend.store import AUTHORIZED, ROOT, Store

OUT = ROOT / "evaluation"


def read(name):
    return json.loads((OUT / name).read_text(encoding="utf8"))


def relevant(citations, chunks):
    keys = set()
    for cite in citations:
        matches = {key for key, chunk in chunks.items()
                   if chunk.document_id == cite["document_id"]
                   and any(r.location == cite["location"] and cite["excerpt"] in r.excerpt
                           for r in chunk.references)}
        if not matches:
            raise ValueError(f"Unresolved reference: {cite}")
        keys.update(matches)
    return keys


def score(expected, ids):
    positions = [i for i, key in enumerate(ids, 1) if key in expected]
    return dict(precision5=len(expected.intersection(ids[:5])) / 5,
                mrr=1 / positions[0] if positions else 0,
                **{f"recall{k}": len(expected.intersection(ids[:k])) / len(expected)
                   for k in (3, 5, 10)})


def evaluate(engine, mode, queries, pairs, cases):
    engine.search(AUTHORIZED[0], Search(query="case record", mode=mode))
    records = []
    for q in queries:
        case = q["case_id"]
        params = Search(query=q["question"], mode=mode, top_k=len(cases[case]))
        start = perf_counter()
        hits = engine.search(case, params)
        ms = (perf_counter() - start)*1000
        ids = [h.chunk_id for h in hits]
        row = dict(question_id=q["question_id"], latency_ms=ms, ranked_ids=ids,
                   unanswerable=q["should_abstain"])
        if not q["should_abstain"]:
            expected = relevant(q["citations"], cases[case])
            row.update(score(expected, ids), relevant_ids=sorted(expected))
            if q["expected_contradiction_ids"]:
                required = set()
                for key in q["expected_contradiction_ids"]:
                    pair = pairs[key]
                    assert pair["case_id"] == case and pair["label"] == "contradiction"
                    required.update(relevant(pair["left"] + pair["right"], cases[case]))
                for k in (5, 10):
                    row[f"both{k}"] = required.issubset(ids[:k])
        records.append(row)
    supported = [r for r in records if not r["unanswerable"]]
    unsupported = [r for r in records if r["unanswerable"]]
    conflicts = [r for r in records if "both5" in r]
    summary = {key: round(mean(r[key] for r in supported), 5)
               for key in ("precision5", "recall3", "recall5", "recall10", "mrr")}
    summary.update(average_ms=round(mean(r["latency_ms"] for r in records), 2),
                   both5=sum(r["both5"] for r in conflicts), both10=sum(r["both10"] for r in conflicts),
                   conflict_count=len(conflicts), answerable=len(supported),
                   unanswerable=len(unsupported), unsupported_hits=sum(bool(r["ranked_ids"]) for r in unsupported))
    return dict(summary=summary, records=records)


def main():
    engine = Engine(Store())
    cases = {}
    for case in AUTHORIZED:
        print(engine.status(case, build=True), flush=True)
        cases[case] = engine.snapshot(case)
    queries = read("questions.json")
    pairs = {p["pair_id"]: p for p in read("pairs.json")}
    results = {}
    lines = ["# Retrieval benchmark", "", f"CPU model `{engine.encoder.name}`.", "",
             "48 answerable queries, 12 conflict queries within those 48, and 12 unsupported queries.",
             "Warm engine latency covers all 60 searches. Both columns count complete conflict groups.",
             "Unsupported counts queries returning any result. This is not an abstention test.", "",
             "| Mode | P@5 | R@3 | R@5 | R@10 | MRR | Mean ms | Both@5 | Both@10 | Unsupported with hits |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for mode in ("semantic", "bm25", "hybrid"):
        results[mode] = evaluate(engine, mode, queries, pairs, cases)
        summary = results[mode]["summary"]
        lines.append(("| " + mode + " | {precision5:.3f} | {recall3:.3f} | {recall5:.3f} | "
                      "{recall10:.3f} | {mrr:.3f} | {average_ms} | {both5}/12 | {both10}/12 | "
                      "{unsupported_hits}/12 |").format(**summary))
        print(lines[-1], flush=True)
    lines.extend(["", "Exact cited chunks define relevance. Unlisted evidence may also be useful.",
                  "These synthetic results are descriptive. See [methodology](../docs/retrieval.md)."])
    report = dict(model=engine.encoder.name, settings=Search(query="benchmark").model_dump(
        exclude={"query", "mode", "top_k"}), top_k="case size", modes=results)
    (OUT / "retrieval.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    (OUT / "retrieval.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
