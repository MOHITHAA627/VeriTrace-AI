"""Deterministic fixture compiler. Authoring files are private to evaluation."""
import csv
import json
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "datasets" / "synthetic"
KEY = ROOT / "evaluation"
FORMATS = "pdf txt csv json txt csv json pdf txt txt".split()
CATEGORIES = ["single_document"]*5 + ["multi_document"]*4 + ["contradiction"]*4 + ["timeline"]*3 + ["unanswerable"]*4
NOTICE = "SYNTHETIC HACKATHON DEMO - FICTIONAL"


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")


def render(path, heading, rows, doc):
    kind = path.suffix
    if kind == ".pdf":
        page = Canvas(str(path), invariant=1, pagesize=(612, 792))
        page.setTitle(heading[1])
        for i, line in enumerate(heading + rows):
            font = "Helvetica-Bold" if i < 2 else "Helvetica"
            size = 13 if i == 1 else 11
            assert page.stringWidth(line, font, size) <= 532
            page.setFont(font, size)
            page.drawString(40, 740 - 28*i, line)
        page.save()
        return [({"page": 1, "line": len(heading)+i}, value) for i, value in enumerate(rows, 1)]
    if kind == ".txt":
        path.write_text("\n".join(heading + rows) + "\n", encoding="utf8", newline="\n")
        return [({"line": len(heading)+i}, value) for i, value in enumerate(rows, 1)]
    if kind == ".csv":
        with path.open("w", newline="", encoding="utf8") as file:
            writer = csv.writer(file)
            writer.writerow(["row_id", "subject", "field", "value", "notice", "context"])
            for i, row in enumerate(rows, 1):
                writer.writerow([f"R{i}", *row.split("|"), NOTICE, heading[-1]])
        return [({"row_id": f"R{i}"}, row.replace("|", ",")) for i, row in enumerate(rows, 1)]
    events = []
    for row in rows:
        time, note = row.split("|")
        events.append({"utc": doc["creation_date"] + "T" + time + ":00Z", "message": note})
    save(path, {"header": heading, "events": events})
    return [({"json_path": f"$.events[{i}].message"}, event["message"]) for i, event in enumerate(events)]


def generate(case):
    source = KEY / "authoring" / (case + ".txt")
    docs, pairs, questions = source.read_text(encoding="utf8").strip().split("\n#\n")
    title, org, date = docs.splitlines()[0].split("|")
    folder = CASES / case
    (folder / "evidence").mkdir(parents=True, exist_ok=True)
    manifest = dict(case_id=case, title=title, organization=org, notice=NOTICE, documents=[])
    refs = {}
    sections = {}
    for line in docs.splitlines()[1:]:
        if line[1] == "|":
            letter, name, origin = line.split("|")
            rows = []
            sections[letter] = (name, origin, rows)
        else:
            rows.append(line)
    for n, (letter, ext) in enumerate(zip("abcdefghij", FORMATS), 1):
        name, origin, rows = sections[letter]
        uid = f"{case}-D{n:02}"
        path = folder / "evidence" / f"{uid}.{ext}"
        doc = dict(document_id=uid, case_id=case, document_type=name, source_description=origin,
                   creation_date=date, relative_path=path.relative_to(ROOT).as_posix())
        manifest["documents"].append(doc)
        heading = [NOTICE, name, org + " / " + origin, f"{case} | {date} | Times UTC unless offset shown"]
        for i, (loc, value) in enumerate(render(path, heading, rows, doc), 1):
            refs[letter + str(i)] = dict(document_id=uid, location=loc, excerpt=value)
    save(folder / "manifest.json", manifest)

    def citations(keys):
        return [refs[k] for k in keys.split()]

    labels = []
    for i, line in enumerate(pairs.splitlines(), 1):
        kind, left, right, why = line.split("|")
        label = "contradiction" if i <= 10 else ("ambiguous" if kind == "ambiguous" else "compatible")
        labels.append(dict(pair_id=f"{case}-P{i:02}", case_id=case, label=label, subtype=kind,
                           left=citations(left), right=citations(right), rationale=why))
    records = []
    for i, (category, line) in enumerate(zip(CATEGORIES, questions.splitlines(), strict=True), 1):
        abstain = category == "unanswerable"
        question, answer, keys = (line, None, "") if abstain else line.split("|")
        expected = []
        if category == "contradiction":
            pair = labels[int(keys)-1]
            expected = [pair["pair_id"]]
            evidence = pair["left"] + pair["right"]
        else:
            evidence = citations(keys)
        records.append(dict(question_id=f"{case}-Q{i:02}", case_id=case, category=category,
                            question=question, expected_answer=answer, should_abstain=abstain,
                            supporting_document_ids=sorted({e["document_id"] for e in evidence}),
                            citations=evidence, expected_contradiction_ids=expected))
    return labels, records


if __name__ == "__main__":
    groups = [generate(f"CASE{i:03}") for i in range(1, 4)]
    save(KEY / "pairs.json", sum((g[0] for g in groups), []))
    save(KEY / "questions.json", sum((g[1] for g in groups), []))

