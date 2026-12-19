import asyncio
import os
import shutil

import httpx
import numpy as np
import pytest
from pydantic import ValidationError

from backend import search_api
from backend.embeddings import Embedder, MissingIndex, RetrievalError
from backend.main import app
from backend.ranking import Lexical, Search, fuse, tokens
from backend.retrieval import Engine
from backend.store import AUTHORIZED, ROOT, Store


def test_rrf():
    scores = fuse([["a", "b", "c"], ["b", "b", "d"]], 10)
    assert list(scores)[0] == "b"
    assert scores["b"] == pytest.approx(1/12 + 1/11)
    assert scores["d"] == pytest.approx(1/12)
    assert len(scores) == 4


def test_exact():
    bm = Lexical(dict(a="record TX410", b="TX41", c="other"))
    assert list(bm.rank("TX41", 3)) == ["b"]
    assert set(["2026-03-12", "10:05", "8,400.00", "tx41"]) <= set(tokens("2026-03-12 10:05 8,400.00 TX41"))


@pytest.mark.parametrize("body", [{}, {"query": "  "}, {"query": "x", "top_k": 0},
                                  {"query": "x", "top_k": 4, "candidate_limit": 2},
                                  {"query": "x", "mode": "wrong"}])
def test_inputs(body):
    with pytest.raises(ValidationError):
        Search(**body)


def test_api_missing(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "datasets/synthetic", tmp_path / "datasets/synthetic")
    engine = Engine(Store(tmp_path))
    monkeypatch.setattr(search_api, "engine", engine)

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            route = "/api/cases/CASE001"
            assert (await c.get(route + "/index-status")).json()["status"] == "missing"
            for body in [{}, {"query": " "}, {"query": "x", "top_k": 0}]:
                assert (await c.post(route + "/search", json=body)).status_code == 422
            assert (await c.post(route + "/search", json={"query": "test"})).status_code == 409
            assert (await c.post("/api/cases/CASE099/index")).status_code == 404
            engine.store.ingest("CASE001")

            def fail(texts):
                raise RetrievalError("offline")

            monkeypatch.setattr(engine.encoder, "encode", fail)
            assert (await c.post(route + "/index")).status_code == 503
    asyncio.run(check())


real = pytest.mark.skipif(os.getenv("VERITRACE_REAL_TESTS") != "1", reason="opt-in MiniLM inference")


@real
def test_real_embeddings():
    values = np.array(Embedder().encode(["archive", "settlement"]))
    assert values.shape == (2, 384)
    assert np.allclose(np.linalg.norm(values, axis=1), 1)
    assert not np.allclose(values[0], values[1])


@real
def test_full_index(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "datasets/synthetic", tmp_path / "datasets/synthetic")
    store = Store(tmp_path)
    encoder = Embedder()
    engine = Engine(store, encoder)
    for case in AUTHORIZED:
        store.ingest(case)
        result = engine.status(case, True)
        assert result["indexed"] == result["upserted"] == 24
        saved = engine.collection(case).get(include=["metadatas", "documents"])
        assert set(saved["ids"]) == set(engine.snapshot(case))
        assert all(m["case_id"] == case and m["references"] for m in saved["metadatas"])
        assert all("expected_answer" not in text for text in saved["documents"])
    engine = Engine(store, encoder)
    monkeypatch.setattr(search_api, "engine", engine)

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            root = "/api/cases/CASE001"
            result = (await client.post(root + "/index")).json()
            assert result["upserted"] == 0 and result["indexed"] == 24
            assert (await client.get(root + "/index-status")).json()["status"] == "ready"
            for mode in ("semantic", "bm25", "hybrid"):
                res = await client.post(root + "/search", json=dict(query="TX41", mode=mode, top_k=10))
                assert res.status_code == 200
                hits = res.json()
                assert hits and len({h["chunk_id"] for h in hits}) == len(hits)
                assert all(h["case_id"] == "CASE001" and h["references"] for h in hits)
                assert hits[0]["references"][0]["excerpt"] in hits[0]["original_excerpt"]
                if mode == "bm25":
                    assert "TX41" in hits[0]["original_excerpt"]
    asyncio.run(check())
    before = engine.snapshot("CASE001")
    path = tmp_path / "datasets/synthetic/CASE001/evidence/CASE001-D02.txt"
    path.write_text("New receipt REF98765")
    store.ingest("CASE001")
    assert engine.status("CASE001")["status"] == "stale"
    with pytest.raises(MissingIndex):
        engine.search("CASE001", Search(query="receipt"))
    result = engine.status("CASE001", True)
    assert result["removed"] == result["upserted"] == 1
    ids = set(engine.collection("CASE001").get(include=[])["ids"])
    assert ids == set(engine.snapshot("CASE001")) and len(ids.intersection(before)) == 23
    hits = engine.search("CASE001", Search(query="REF98765", mode="bm25"))
    assert len(hits) == 1 and hits[0].document_id == path.stem
    assert not engine.search("CASE002", Search(query="REF98765", mode="bm25"))
