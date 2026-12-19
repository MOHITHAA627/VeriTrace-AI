"""Check the published fixture directly, without importing the compiler."""
import csv
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
CASES = {"CASE001", "CASE002", "CASE003"}
POS = set("temporal numerical location identity sequence semantic multi_document".split())
NEG = set("timezone correction detail different_event paraphrase ambiguous".split())


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def extract(path, case):
    if path.suffix == ".pdf":
        pdf = PdfReader(path)
        assert len(pdf.pages) == 1
        body = pdf.pages[0].extract_text()
        rows = [({"page": 1, "line": i}, line) for i, line in enumerate(body.splitlines(), 1)]
    else:
        body = path.read_text(encoding="utf8")
        if path.suffix == ".csv":
            table = list(csv.DictReader(body.splitlines()))
            assert len({r["row_id"] for r in table}) == len(table)
            rows = [({"row_id": r["row_id"]}, ",".join(r[k] for k in ("subject", "field", "value"))) for r in table]
        elif path.suffix == ".json":
            rows = [({"json_path": f"$.events[{i}].message"}, e["message"])
                    for i, e in enumerate(read(path)["events"])]
        else:
            rows = [({"line": i}, line) for i, line in enumerate(body.splitlines(), 1)]
    assert rows and all(value.strip() for _, value in rows)
    assert "SYNTHETIC HACKATHON DEMO" in body and set(re.findall(r"CASE\d+", body)) == {case}
    assert not any(key in body for key in ("expected_answer", "pair_id", "question_id", "should_abstain"))
    return rows


def validate():
    base = ROOT / "datasets" / "synthetic"
    assert {p.name for p in base.iterdir()} == CASES
    sources = {}
    for case in CASES:
        folder = base / case
        manifest = read(folder / "manifest.json")
        assert manifest["case_id"] == case
        files = set((folder / "evidence").iterdir())
        assert Counter(p.suffix for p in files) == {".pdf": 2, ".txt": 4, ".csv": 2, ".json": 2}
        assert len(manifest["documents"]) == 10
        for doc in manifest["documents"]:
            uid = doc["document_id"]
            path = ROOT / doc["relative_path"]
            assert doc["case_id"] == case and re.fullmatch(case + r"-D\d{2}", uid)
            assert path in files and path.stem == uid and uid not in sources
            assert doc["source_description"] and doc["document_type"] and date.fromisoformat(doc["creation_date"])
            sources[uid] = extract(path, case)

    def check(case, refs):
        assert case in CASES
        ids = set()
        for ref in refs:
            uid = ref["document_id"]
            assert uid.startswith(case + "-") and (ref["location"], ref["excerpt"]) in sources[uid], ref
            ids.add(uid)
        return ids

    pairs = {}
    for pair in read(ROOT / "evaluation/pairs.json"):
        case, uid, kind = pair["case_id"], pair["pair_id"], pair["subtype"]
        assert uid not in pairs and re.fullmatch(case + r"-P\d{2}", uid)
        assert kind in POS | NEG and pair["rationale"]
        expected = "contradiction" if kind in POS else ("ambiguous" if kind == "ambiguous" else "compatible")
        assert pair["label"] == expected
        assert pair["left"] and pair["right"] and pair["left"] != pair["right"]
        ids = check(case, pair["left"] + pair["right"])
        if kind == "multi_document":
            assert len(ids) >= 3
        pairs[uid] = pair

    questions = read(ROOT / "evaluation/questions.json")
    assert len({q["question_id"] for q in questions}) == len({q["question"] for q in questions}) == len(questions) == 60
    for case in CASES:
        group = [p for p in pairs.values() if p["case_id"] == case]
        assert Counter(p["label"] for p in group) == dict(contradiction=10, compatible=9, ambiguous=1)
        assert {p["subtype"] for p in group} == POS | NEG
        assert Counter(q["category"] for q in questions if q["case_id"] == case) == dict(
            single_document=5, multi_document=4, contradiction=4, timeline=3, unanswerable=4)
    for q in questions:
        case, cat = q["case_id"], q["category"]
        assert re.fullmatch(case + r"-Q\d{2}", q["question_id"]) and q["question"].endswith("?")
        ids = check(case, q["citations"])
        assert sorted(ids) == q["supporting_document_ids"]
        abstain = cat == "unanswerable"
        assert q["should_abstain"] is abstain
        if abstain:
            assert q["expected_answer"] is None and not ids
        else:
            assert q["expected_answer"].strip() and ids
        if cat == "single_document":
            assert len(ids) == 1
        if cat == "multi_document":
            assert len(ids) >= 2
        if cat == "timeline":
            times = [re.search(r"(\d\d):(\d\d) UTC", r["excerpt"]) for r in q["citations"]]
            start, end = [int(t[1])*60 + int(t[2]) for t in times]
            assert f"{end-start} minutes" in q["expected_answer"]
        if cat == "contradiction":
            key, = q["expected_contradiction_ids"]
            p = pairs[key]
            assert p["case_id"] == case and p["label"] == "contradiction"
            assert q["citations"] == p["left"] + p["right"]
        else:
            assert q["expected_contradiction_ids"] == []


if __name__ == "__main__":
    validate()
    print("Validated 30 documents, 60 pairs and 60 questions.")

