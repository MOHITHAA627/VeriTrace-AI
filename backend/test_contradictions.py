import asyncio
import json
import os
import shutil
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from backend import api, llm, nli, rag
from backend.conflicts import analyze, clusters
from backend.detect import CONFLICT, compare, hybrid
from backend.facts import make
from backend.main import app
from backend.ranking import Hit
from backend.store import ROOT, Store


def fact(text, pred="settled", value="100", unit="usd", subject="T1", polarity=True):
    src = dict(case_id="CASE001", document_id="CASE001-D01", chunk_id="c", excerpt=text,
               location={"line": 5}, sha256="a")
    return make(src, subject, pred, value, "2026-01-02", "test", unit, polarity)


def test_units():
    assert compare(fact("a", unit="kg"), fact("b", unit="g", value="100000"))[0] == "consistent"
    assert compare(fact("a"), fact("b", unit="cents", value="10000"))[0] == "consistent"
    assert compare(fact("a"), fact("b", unit="inr"))[0] == "insufficient_information"
    assert compare(fact("a"), fact("b", value="90"))[0] == CONFLICT


def test_clocks():
    def at(t):
        return fact(t, "arrival", t, None)
    assert compare(at("01:00 UTC"), at("06:30 UTC+05:30"))[0] == "consistent"
    assert compare(at("01:00 UTC"), at("around 01:04 UTC"))[0] == "consistent"
    assert compare(at("01:00 UTC"), at("around 01:15 UTC"))[0] == CONFLICT
    assert compare(at("23:30 UTC"), at("2026-01-03 01:30 UTC+02:00"))[0] == "consistent"
    assert compare(at("missing"), at("01:00 UTC"))[0] == "insufficient_information"


def test_scope():
    assert compare(fact("a"), fact("b", subject="T2"))[0] == "unrelated"
    assert compare(fact("a"), fact("b", pred="requested"))[0] == "unrelated"
    assert compare(fact("a"), fact("b", subject="t1"))[0] == "consistent"
    assert compare(fact("a"), fact("b").model_copy(update={"case_id": "CASE002"}))[0] == "unrelated"
    assert compare(fact("draft"), fact("Correction: 88", value="88"))[0] == "insufficient_information"
    assert compare(fact("possibly 100"), fact("90", value="90"))[0] == "ambiguous"


@pytest.mark.parametrize("predicate", ["reviewer", "order_hold_callback", "login_site"])
def test_properties(predicate):
    assert compare(fact("a", predicate, "A", None), fact("b", predicate, "B", None))[0] == CONFLICT


def test_negation_and_hybrid():
    a = fact("waiver received", "waiver_received", "yes", None)
    b = fact("no waiver", "waiver_received", "yes", None, polarity=False)
    assert compare(a,b)[0] == CONFLICT
    assert hybrid("unrelated", None,a,b) == "unrelated"
    b = fact("door open", "state", "open", None)
    a = fact("door closed", "state", "closed", None)
    scores = {k:dict(label="contradiction", score=.96) for k in ("forward","reverse")}
    assert hybrid(compare(a,b)[0], scores,a,b) == CONFLICT
    scores["reverse"]["label"] = "neutral"
    assert hybrid(compare(a,b)[0], scores,a,b) == "ambiguous"


def test_labels():
    assert nli.labels({"2":"CONTRADICTION", "1":"neutral", "0":"entailment"})[2] == "contradiction"
    with pytest.raises(ValueError):
        nli.labels({0:"LABEL_0",1:"LABEL_1",2:"LABEL_2"})


@pytest.fixture
def store(tmp_path):
    shutil.copytree(ROOT/"datasets/synthetic", tmp_path/"datasets/synthetic")
    s = Store(tmp_path)
    s.ingest("CASE001")
    return s


def test_persistence(store):
    info, rows = analyze(store,"CASE001","rules_only")
    assert rows and info["derived"] and all(r["nli"] is None for r in rows)
    assert analyze(Store(store.root),"CASE001") == (info,rows)
    assert any(len(r["sources"]) >= 3 for r in rows)
    assert all("expected_answer" not in str(r) and "question_id" not in str(r) for r in rows)
    evidence = store.page("CASE001","chunks")["items"]
    for r in rows:
        for s in r["sources"]:
            assert any(c["chunk_id"]==s["chunk_id"] and
                       any(ref["excerpt"]==s["excerpt"] and ref["location"]==s["location"]
                           for ref in c["references"]) for c in evidence)
    with store.connect() as db:
        assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == info["facts"]
    assert len(clusters(rows)) <= len(rows)
    path = store.root/"datasets/synthetic/CASE001/evidence/CASE001-D03.csv"
    path.write_text(path.read_text().replace("8750","8400"))
    store.ingest("CASE001")
    changed, updated = analyze(store,"CASE001")
    assert changed["version"] != info["version"]
    assert not any(r["fact_a"]["predicate"] == "settled" for r in updated)


def test_unavailable(store, monkeypatch):
    monkeypatch.setattr(nli, "model", MagicMock(side_effect=OSError))
    details, rows = analyze(store, "CASE001", "hybrid")
    assert details["warning"] and details["detection_mode"] == "rules_only"
    assert all(row["nli"] is None for row in rows)


def test_llm_cache(store, monkeypatch):
    monkeypatch.setattr(llm.Settings,"load",lambda:llm.Settings("openai","mock",llm.SecretStr("test-only-key")))
    stub = MagicMock(return_value='{"claims":[]}')
    monkeypatch.setattr(llm,"openai_text",stub)
    analyze(store,"CASE001","rules_only",True)
    count = stub.call_count
    assert count and "expected_answer" not in str(stub.call_args)
    analyze(store,"CASE001","rules_only",False)
    analyze(store,"CASE001","rules_only",True)
    assert stub.call_count == count


def test_api(store, monkeypatch):
    monkeypatch.setattr(api,"store",store)
    store.ingest("CASE002")

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            url = "/api/cases/CASE001/contradictions"
            assert (await client.post(url+"/analyze?mode=rules_only")).json()["clusters"]
            page = (await client.get(url+"?limit=1&contradiction_type=numerical")).json()
            assert len(page["items"]) == 1
            uid = page["items"][0]["contradiction_id"]
            target = url+"/"+uid
            assert (await client.get(target)).status_code == 200
            assert (await client.get(target.replace("CASE001","CASE002"))).status_code == 404
            assert (await client.get(url+"/bogus")).status_code == 422
            assert (await client.get(url+"?document_id=CASE002-D01")).status_code == 422
            body = {"review_status":"false_positive","notes":"Different scope"}
            assert (await client.patch(target+"/review",json=body)).status_code == 200
            assert (await client.get(target)).json()["review_notes"] == body["notes"]
            assert (await client.get(url+"?review_status=false_positive")).json()["total"] == 1
            assert (await client.patch(target+"/review",json={"review_status":"wrong"})).status_code == 422
    asyncio.run(check())


def test_rag_targeted(store,monkeypatch):
    row = store.page("CASE001","chunks")["items"][0]
    hit = Hit(**row, filename=row["original_filename"], rank=1, original_excerpt="",
              semantic_similarity=None, bm25_score=None, hybrid_score=None)
    engine = SimpleNamespace(store=store, search=lambda *args:[hit])

    def fake(cfg,system,payload):
        items = json.loads(payload)["sources"]
        assert any("8750" in s["excerpt"] for s in items)
        key = next(s["citation_id"] for s in items if "8400" in s["excerpt"])
        return llm.Draft(status="answered",claims=[llm.Claim(kind="fact",text="Report records 8400.",sources=[key])],
                         limitations=[])

    monkeypatch.setattr(llm,"generate",fake)
    ans = rag.ask(engine,"CASE001",rag.Ask(question="TX41 settled amount?",top_k=1),
                  llm.Settings("openai","mock",llm.SecretStr("secret-stub")))
    assert ans.answer_status=="conflicting_evidence" and len(ans.conflicting_citations)==2
    assert "8750" in ans.answer and "8400" in ans.answer
    assert ans.detection_mode=="rules_only" and ans.contradictions


@pytest.mark.skipif(os.getenv("VERITRACE_REAL_TESTS") != "1",reason="local NLI model")
def test_real_nli():
    net = nli.model(nli.DEFAULT)
    inputs = [("The door is open.", "The door is closed.")]
    rows = net.both(inputs)
    assert rows[0]["forward"]["label"] == "contradiction"
    assert rows == net.both(inputs)
    assert set(net.components[2].values()) == {"neutral","contradiction","entailment"}
