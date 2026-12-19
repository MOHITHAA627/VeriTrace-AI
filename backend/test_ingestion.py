import asyncio
import hashlib
import json
import shutil

import httpx
import pymupdf
import pytest

from backend import api
from backend.chunking import windows
from backend.main import app
from backend.parsers import parse
from backend.store import AUTHORIZED, ROOT, ManifestError, Store


@pytest.fixture
def store(tmp_path):
    shutil.copytree(ROOT / "datasets/synthetic", tmp_path / "datasets/synthetic")
    return Store(tmp_path)


def evidence(store, uid):
    return store.root / store.manifest("CASE001").documents[uid-1].relative_path


def test_all_citations_and_hashes(store):
    for case in AUTHORIZED:
        docs = store.manifest(case).documents
        before = {d.document_id: hashlib.sha256((store.root / d.relative_path).read_bytes()).hexdigest()
                  for d in docs}
        result = store.ingest(case)
        assert result.parsed == 10 and result.duplicates == 0 and result.status == "complete"
        assert result.chunks == 24
        for doc in store.page(case, "documents")["items"]:
            assert doc["integrity"]["sha256"] == before[doc["document_id"]]
            assert doc["chunk_count"] and doc["parser_status"] == "parsed"
            assert hashlib.sha256((store.root / doc["relative_path"]).read_bytes()).hexdigest() == doc["integrity"]["sha256"]
        chunks = store.page(case, "chunks")["items"]
        assert all(c["case_id"] == case and c["sha256"] == before[c["document_id"]] for c in chunks)
        assert all(c["normalized_text"] and c["references"] for c in chunks)
        assert not any("expected_answer" in c["normalized_text"] for c in chunks)
        assert store.ingest(case).chunks == len(chunks)
        assert Store(store.root).page(case, "chunks")["items"] == chunks

    # Evaluation data is read only by the test oracle, never by ingestion.
    for name in ["questions", "pairs"]:
        records = json.loads((ROOT / f"evaluation/{name}.json").read_text())
        for record in records:
            chunks = store.page(record["case_id"], "chunks")["items"]
            citations = record["citations"] if name == "questions" else record["left"] + record["right"]
            for citation in citations:
                assert any(ref["location"] == citation["location"] and citation["excerpt"] in ref["excerpt"]
                           for c in chunks if c["document_id"] == citation["document_id"]
                           for ref in c["references"]), citation


def test_csv_and_nested_json():
    row, = parse(".csv", b'row_id,note\r\nK9,"line one\r\nline two"\r\n')
    assert row[0].location == {"row_id": "K9"}
    assert row[0].columns["note"] == "line one\r\nline two"
    assert row[0].excerpt == 'K9,"line one\r\nline two"'
    group, = parse(".json", b'{"events":[{"a.b":{"units":[1.20,"kg"]}}]}')
    assert group[0].location == {"json_path": '$.events[0]["a.b"].units[0]'}
    assert [ref.excerpt for ref in group] == ["1.20", "kg"]


def test_lines_and_windows():
    text = "  No  fee: 25 LCR on 2026-04-07.\n\n" + " ".join(map(str, range(1000)))
    refs, = parse(".txt", text.encode("utf-8-sig"))
    assert refs[1].location == {"line": 3}
    parts = list(windows(refs))
    words = [" ".join(ref.excerpt for ref in part).split() for part in parts]
    assert len(parts) == 3 and len(words[0]) == 450
    assert words[0][-60:] == words[1][:60]
    assert words[0] + words[1][60:] + words[2][60:] == text.split()
    for part in parts:
        for ref in part:
            original = text.splitlines()[ref.location["line"]-1]
            assert original[ref.start_char:ref.end_char] == ref.excerpt
    smaller = [" ".join(r.excerpt for r in p).split() for p in windows(refs, 100, 10)]
    assert all(len(p) == 100 for p in smaller[:-1])
    assert all(a[-10:] == b[:10] for a, b in zip(smaller, smaller[1:]))
    assert smaller[0] + [w for part in smaller[1:] for w in part[10:]] == text.split()


def test_page_boundaries_and_ocr():
    with pymupdf.open() as pdf:
        for line in ("First page", "Second page"):
            pdf.new_page().insert_text((40, 50), line)
        pages = parse(".pdf", pdf.tobytes())
        assert [p[0].location for p in pages] == [{"page": 1, "line": 1}, {"page": 2, "line": 1}]
        pdf.new_page()
        with pytest.raises(ValueError, match="OCR"):
            parse(".pdf", pdf.tobytes())


def test_duplicate_provenance_change_and_removal(store):
    first, second = evidence(store, 2), evidence(store, 5)
    second.write_bytes(first.read_bytes())
    assert store.ingest("CASE001").duplicates == 1
    docs = store.page("CASE001", "documents")["items"]
    assert docs[4]["duplicate_of"] == docs[1]["document_id"]
    assert docs[4]["original_filename"] != docs[1]["original_filename"]
    assert store.ingest("CASE002").duplicates == 0
    other = store.page("CASE002", "chunks")
    previous = store.page("CASE001", "chunks")["items"]
    second.write_text("No   charge: 25 LCR", encoding="utf8")
    assert store.ingest("CASE001").duplicates == 0
    current = store.page("CASE001", "chunks")["items"]
    assert len(current) == len(previous)
    assert len({c["chunk_id"] for c in previous + current}) == len(current)+1
    revised = next(c for c in current if c["document_id"] == second.stem)
    assert revised["normalized_text"] == "No charge: 25 LCR"
    assert revised["references"][0]["excerpt"] == "No   charge: 25 LCR"
    second.unlink()
    result = store.ingest("CASE001")
    assert result.status == "partial" and second.stem in result.errors
    assert all(c["document_id"] != second.stem for c in store.page("CASE001", "chunks")["items"])
    assert store.page("CASE002", "chunks") == other


@pytest.mark.parametrize("number,data", [
    (1, b"broken"), (2, b"\xff"), (3, b"id,name\n1"), (4, b"{bad"),
    (4, b'[{"question_id":"Q1","expected_answer":"private"}]'),
    (4, b'{"id":1,"id":2}'), (2, b"  "),
])
def test_malformed(store, number, data):
    path = evidence(store, number)
    path.write_bytes(data)
    result = store.ingest("CASE001")
    assert result.parsed == 9 and result.errors[path.stem]
    doc = store.page("CASE001", "documents")["items"][number-1]
    assert doc["parser_status"] == "failed" and doc["chunk_count"] == 0
    assert doc["integrity"]["sha256"] == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("bad", ["evaluation/questions.json", "scripts/generate.py",
                                 "datasets/synthetic/CASE001/evidence/../../CASE002/evidence/CASE002-D01.pdf",
                                 "datasets/synthetic/CASE002/evidence/CASE002-D01.pdf",
                                 "datasets/synthetic/CASE001/evidence/questions.json",
                                 "C:/outside/CASE001-D01.pdf"])
def test_manifest_restrictions(store, bad):
    path = store.root / "datasets/synthetic/CASE001/manifest.json"
    original = path.read_bytes()
    store.ingest("CASE001")
    manifest = json.loads(original)
    manifest["documents"][0]["relative_path"] = bad
    path.write_text(json.dumps(manifest))
    with pytest.raises(ManifestError):
        store.ingest("CASE001")
    path.write_bytes(original)
    assert store.page("CASE001", "documents")["total"] == 10


def test_unsupported_and_unlisted(store):
    path = evidence(store, 2)
    path.with_name("questions.json").write_text('{"expected_answer":"ignored"}')
    assert store.ingest("CASE001").parsed == 10
    manifest = path.parent.parent / "manifest.json"
    manifest.write_text(manifest.read_text().replace("D02.txt", "D02.bin"))
    path.rename(path.with_suffix(".bin"))
    assert "Unsupported" in store.ingest("CASE001").errors[path.stem]


def test_api(store, monkeypatch):
    monkeypatch.setattr(api, "store", store)

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            root = "/api/cases"
            case = root + "/CASE001"
            assert len((await client.get(root)).json()) == 3
            assert (await client.get(root + "/")).status_code == 200
            assert (await client.get(case)).json()["case_id"] == "CASE001"
            assert (await client.get(case + "/ingestion-status")).json()["status"] == "not_started"
            assert (await client.post(case + "/ingest")).json()["parsed"] == 10
            assert (await client.get(case + "/ingestion-status")).json()["chunks"] == 24
            assert (await client.get(case + "/documents")).json()["total"] == 10
            page = (await client.get(case + "/chunks?limit=2&offset=1")).json()
            assert len(page["items"]) == 2 and page["total"] == 24
            assert (await client.get(case + "/chunks?limit=101")).status_code == 422
            assert (await client.get(root + "/CASE002/chunks")).json()["total"] == 0
            assert (await client.post(root + "/CASE099/ingest")).status_code == 404
            assert (await client.post(root + "/..%2Fevaluation/ingest")).status_code == 404
            (store.root / "datasets/synthetic/CASE001/manifest.json").write_text("{}")
            assert (await client.post(case + "/ingest")).status_code == 409

    asyncio.run(check())
