"""Offline evaluation only. No label or question is supplied to production analysis."""
import json
from time import perf_counter

from backend.conflicts import analyze
from backend.detect import CONFLICT, compare, hybrid, candidates
from backend.facts import Fact
from backend.nli import DEFAULT, model, setting
from backend.store import AUTHORIZED, ROOT, Store

OUT = ROOT / "evaluation"


def key(item):
    return item["document_id"], json.dumps(item["location"], sort_keys=True)


def text(side, refs):
    return " ".join(refs[key(s)] for s in side)


def matches(f, side):
    return all(key(src) in side for src in [f.source, *f.premises])


def metrics(rows, mode):
    def count(actual, predicted):
        return sum(r["positive"] == actual and (r[mode] == CONFLICT) == predicted for r in rows)
    tp, fp, tn, fn = count(True, True), count(False, True), count(False, False), count(True, False)
    def div(a, b):
        return round(a/b, 4) if b else None
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, precision=div(tp, tp+fp), recall=div(tp, tp+fn),
                f1=div(2*tp, 2*tp+fp+fn), fpr=div(fp, fp+tn),
                uncertain=sum(r[mode] in {"ambiguous", "insufficient_information"} for r in rows))


def main():
    store = Store()
    net = model(setting("NLI_MODEL", DEFAULT))
    summaries, by_case, refs, production = {}, {}, {}, {}
    for case in AUTHORIZED:
        summaries[case], production[case] = analyze(store, case, "hybrid")
        if summaries[case]["detection_mode"] != "hybrid":
            raise RuntimeError(summaries[case]["warning"])
        with store.connect() as db:
            facts = [Fact.model_validate_json(r[0]) for r in db.execute(
                "SELECT payload FROM facts WHERE case_id=?", (case,))]
        by_case[case] = list(candidates(facts))
        for chunk in store.page(case, "chunks", -1)["items"]:
            for ref in chunk["references"]:
                refs[chunk["document_id"], json.dumps(ref["location"], sort_keys=True)] = ref["excerpt"]
    pairs = json.loads((OUT / "pairs.json").read_text(encoding="utf8"))
    questions = json.loads((OUT / "questions.json").read_text(encoding="utf8"))
    inputs = [(text(p["left"], refs), text(p["right"], refs)) for p in pairs]
    net.both([("The door opened.", "The door stayed closed.")])
    net.cache.clear()
    start = perf_counter()
    scores = net.both(inputs)
    nli_ms = (perf_counter()-start)*1000/len(pairs)
    result = []
    precedence = [CONFLICT, "consistent", "ambiguous", "insufficient_information", "unrelated"]
    rule_time = fusion_time = 0
    for p, score in zip(pairs, scores):
        left, right = [set(map(key, p[s])) for s in ("left", "right")]
        start = perf_counter()
        aligned = [(a,b) for a,b in by_case[p["case_id"]]
                   if (matches(a,left) and matches(b,right)) or (matches(a,right) and matches(b,left))]
        decisions = [compare(a,b)[0] for a,b in aligned]
        def best(values):
            return min(values, key=precedence.index) if values else "insufficient_information"
        rule_result = best(decisions)
        rule_time += perf_counter() - start
        start = perf_counter()
        fused = best([hybrid(d,score,a,b) for (a,b),d in zip(aligned,decisions)])
        fusion_time += perf_counter() - start
        if all(s["label"] == "contradiction" for s in score.values()):
            label = CONFLICT
        elif all(s["label"] == "entailment" for s in score.values()):
            label = "consistent"
        else:
            label = "ambiguous"
        result.append(dict(pair_id=p["pair_id"], category=p["subtype"], positive=p["label"]=="contradiction",
                           nli=label, scores=score, rules=rule_result, hybrid=fused))
    rule_ms = rule_time*1000/len(pairs)
    latency = dict(nli=nli_ms, rules=rule_ms, hybrid=nli_ms+rule_ms+fusion_time*1000/len(pairs))
    modes = ["nli","rules","hybrid"]
    stats = {m:dict(metrics(result,m), mean_ms=round(latency[m],3)) for m in modes}
    categories = {k:{m:metrics([r for r in result if r["category"]==k],m) for m in modes}
                  for k in sorted({r["category"] for r in result})}
    linked = {q["question_id"]:q["expected_contradiction_ids"] for q in questions if q["category"]=="contradiction"}
    coverage = {m:sum(set(ids) <= {r["pair_id"] for r in result if r[m]==CONFLICT}
                      for ids in linked.values()) for m in modes}
    # Count production findings that connect the two labeled sides, including qualified multi-hop groups.
    unmatched = []
    for case in AUTHORIZED:
        for finding in production[case]:
            a,b = Fact.model_validate(finding["fact_a"]),Fact.model_validate(finding["fact_b"])
            if not any(p["label"]=="contradiction" and matches(a,set(map(key,p[x]))) and matches(b,set(map(key,p[y])))
                       for p in pairs for x,y in [("left","right"),("right","left")]):
                unmatched.append(finding["contradiction_id"])
    outcomes = {m:{v:sum(r[m]==v for r in result) for v in precedence} for m in modes}
    report = dict(outcomes=outcomes, model=net.name, labels=net.components[2], cases=summaries, metrics=stats, categories=categories,
                  question_coverage=coverage, unjudged=unmatched, pairs=result)
    (OUT/"contradictions.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    lines = ["# Offline discrepancy comparison", "", "60 labeled groups, 30 positives and 30 controls.",
             "Abstentions count as non-flags. Values are descriptive of this fictional benchmark only.", "",
             "|Mode|TP|FP|TN|FN|Precision|Recall|F1|FPR|Uncertain|Mean ms|Question groups / 12|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m in modes:
        lines.append(f"|{m}|"+"|".join(map(str,stats[m].values()))+f"|{coverage[m]}|")
    lines += ["", "## Flags by category", "", "|Category|NLI|Rules|Hybrid|Total|", "|---|---:|---:|---:|---:|"]
    for cat, group in categories.items():
        lines.append(f"|{cat}|"+"|".join(str(group[m]["tp"]+group[m]["fp"]) for m in modes)
                     +f"|{sum(r['category']==cat for r in result)}|")
    lines += ["", "## Interpretation", "",
              "The rules were written for the known fictional evidence formats. There is no independent holdout.",
              "Both control matches and unresolved controls count as true negatives in this flagging task.",
              "A high binary score does not establish that the engine resolved the meaning of each control.",
              "Two-direction NLI requires agreement to flag a contradiction. Other outcomes can be ambiguous.",
              "Question coverage counts linked discrepancy groups flagged, not generated answer correctness.", ""]
    for m in modes:
        lines.append(f"- {m} returned " + ", ".join(f"{count} {key}" for key,count in outcomes[m].items()) + ".")
        errors = [r["pair_id"] for r in result if not r["positive"] and r[m]==CONFLICT]
        lines += ["", f"False positives for {m} were " + (", ".join(errors) or "absent on labeled controls") + "."]
    lines += ["",f"Production flags outside labeled positive groups numbered {len(unmatched)}. These require review.",
              "Latency excludes extraction and model loading. Hybrid sums shared batch and comparison times.",
              "See [methodology](../docs/contradictions.md)."]
    (OUT/"contradictions.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
