import asyncio
import json
import shutil
from types import SimpleNamespace

import httpx
import networkx as nx
import pytest

from backend import api, conflicts, llm, rag
from backend.investigation import build
from backend.knowledge_graph import shortest, traverse
from backend.main import app
from backend.store import ROOT, Store, ManifestError
from backend.temporal import temporal
from backend.window import window


@pytest.mark.parametrize("raw,expected",[
    ("2026-05-18T06:32:00Z","2026-05-18T06:32:00+00:00"),
    ("2026-05-18 12:02 UTC+05:30","2026-05-18T06:32:00+00:00"),
    ("18 May 2026 11:30 PM -02:00","2026-05-19T01:30:00+00:00"),
    ("May 18, 2026 6:32 AM UTC","2026-05-18T06:32:00+00:00"),
    ("18/05/2026 06:32 UTC","2026-05-18T06:32:00+00:00"),
])
def test_time(raw,expected):
    assert temporal(raw)["timestamp_normalized"]==expected


@pytest.mark.parametrize("raw,status",[(None,"missing"),("around 9 PM","approximate"),
    ("03/04/2026 09:00 UTC","ambiguous"),("2026-04-07","date_only"),
    ("2026-04-07 09:00","ambiguous"),("9 PM UTC","ambiguous"),
    ("2026-02-29 27:61 UTC","ambiguous"),("yesterday","ambiguous")])
def test_no_guessed_time(raw,status):
    result=temporal(raw)
    assert result["time_status"]==status and result["timestamp_normalized"] is None


def test_interval():
    t=temporal("between 09:00 and 10:00 UTC","2026-05-18")
    assert t["time_status"]=="interval" and not t["timestamp_normalized"]
    assert t["time_interval"]["start"]["timestamp_normalized"].endswith("09:00:00+00:00")
    assert temporal("10:00 to 09:00 UTC","2026-05-18")["time_status"]=="ambiguous"


@pytest.fixture
def store(tmp_path):
    shutil.copytree(ROOT/"datasets/synthetic",tmp_path/"datasets/synthetic")
    local=Store(tmp_path)
    local.ingest("CASE001")
    return local


def test_chronology(store):
    stats,rows,g=build(store,"CASE001")
    stamps=[r["timestamp_normalized"] for r in rows if r["timestamp_normalized"]]
    assert stamps==sorted(stamps)
    assert any(r["time_status"]=="missing" and not r["timestamp_normalized"] for r in rows)
    releases=[r for r in rows if r["event_type"]=="release"]
    assert len(releases)==2 and len({r["event_group_id"] for r in releases})==1
    assert all(r["active_conflict"] and r["associated_contradiction_ids"] for r in releases)
    settlement=next(r for r in rows if r["timestamp_original"]=="10:12 UTC")
    assert len(settlement["accounts"])==2
    assert set(settlement["related_document_ids"])=={"CASE001-D04","CASE001-D05"}
    assert all(g.nodes[r["event_id"]]["type"]=="Event" for r in rows)


def test_refs_and_scope(store):
    _,events,g=build(store,"CASE001")
    chunks={c["chunk_id"]:c for c in store.page("CASE001","chunks",-1)["items"]}
    for data in [*events,*[d for _,d in g.nodes(data=True)],*[d for _,_,d in g.edges(data=True)]]:
        assert data["case_id"]=="CASE001" and data["source_references"]
        assert not any(key in json.dumps(data) for key in ["expected_answer","pair_id","question_id","CASE002"])
        for r in data["source_references"]:
            c=chunks[r["chunk_id"]]
            assert r["sha256"]==c["sha256"] and c["document_id"]==r["document_id"]
            assert any(ref["excerpt"]==r["excerpt"] and ref["location"]==r["location"] for ref in c["references"])


def test_graph(store):
    _,_,g=build(store,"CASE001")
    assert isinstance(g,nx.MultiDiGraph)
    tx=next(k for k,d in g.nodes(data=True) if d["label"]=="TX41")
    name=next(k for k,d in g.nodes(data=True) if d["label"]=="Nera Vossel")
    assert g.nodes[tx]["type"]=="Transaction" and g.nodes[name]["type"]=="Person"
    route=shortest(g,tx,name,True)
    assert len(route)==3 and g.nodes[route[1]]["type"]=="Extracted Fact"
    assert name in traverse(g,tx,2,"bfs",True)
    assert name in traverse(g,tx,3,"dfs",True)
    assert len(g.nodes[tx]["associated_contradiction_ids"])>=1
    assert any(d["relationship_status"]=="inferred" for _,_,d in g.edges(data=True))
    assert any(d["type"]=="contradicted_by" for _,_,d in g.edges(data=True))


def test_persistent_incremental(store):
    d,events,g=build(store,"CASE001")
    d2,again,g2=build(Store(store.root),"CASE001")
    assert d2["cached"] and not d2["changed_records"] and events==again
    assert set(g.edges(keys=True))==set(g2.edges(keys=True))
    path=store.root/"datasets/synthetic/CASE001/evidence/CASE001-D04.json"
    path.write_text(path.read_text().replace("10:08","10:05"))
    with pytest.raises(ManifestError):
        build(store,"CASE001")
    store.ingest("CASE001")
    update,rows,new=build(store,"CASE001")
    assert update["version"]!=d["version"] and 0<update["changed_records"]<d["changed_records"]
    assert not any(r["timestamp_original"]=="10:08 UTC" for r in rows)
    assert len([e for e in rows if e["event_type"]=="release"])==1
    assert set(g.nodes)-set(new.nodes)


def test_review(store):
    _,rows,_=build(store,"CASE001")
    uid=next(e for e in rows if e["event_type"]=="release")["associated_contradiction_ids"][0]
    conflicts.review(store,"CASE001",uid,"explained_discrepancy","Reviewed")
    stats,events,graph=build(store,"CASE001")
    assert not stats["cached"]
    assert graph.nodes[uid]["relevant_attributes"]["review_status"]=="explained_discrepancy"
    assert not any(e["active_conflict"] for e in events if uid in e["reviews"])


def test_window(store,monkeypatch):
    question="What happened between 9 AM and 10 AM?"
    hits,note,_=window(store,"CASE001",question)
    assert len(hits)==4 and "UTC" in note
    assert not window(store,"CASE001","Between 11 AM and 10 AM?")[0]
    def response(cfg,system,payload):
        assert "Inclusive UTC" in system
        assert "10:08 UTC" not in payload and "expected_answer" not in payload
        ref=json.loads(payload)["sources"][0]
        return llm.Draft(status="answered",claims=[
            llm.Claim(kind="fact",text=ref["excerpt"],sources=[ref["citation_id"]])],limitations=[])
    monkeypatch.setattr(llm,"generate",response)
    engine=SimpleNamespace(store=store,search=lambda *args:[])
    result=rag.ask(engine,"CASE001",rag.Ask(question=question),
                   llm.Settings("openai","mock",llm.SecretStr("dummy-credential")))
    assert result.citations[0].source_location["json_path"]=="$.events[0].message"
    assert "09:20 UTC" in result.answer


def test_routes(store,monkeypatch):
    store.ingest("CASE002")
    monkeypatch.setattr(api,"store",store)
    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            root="/api/cases/CASE001"
            for kind in ("timeline","graph"):
                assert (await c.post(root+"/"+kind+"/generate")).status_code==200
            graph=root+"/graph"
            data=(await c.get(graph,params={"node_type":"Transaction","label":"TX41"})).json()
            node=data["nodes"][0]["data"]
            tx=node["id"]
            assert node["label"]=="TX41" and "legend" in data
            person=(await c.get(graph,params={"node_type":"Person","label":"Nera"})).json()["nodes"][0]["data"]["id"]
            detail=(await c.get(graph+"/nodes/"+tx)).json()
            assert detail["contradictions"]
            for method in ("bfs","dfs"):
                page=(await c.get(graph+"/neighbors/"+tx,params=dict(method=method,depth=2))).json()
                assert page["edges"] and all(e["data"]["source"] for e in page["edges"])
            p=(await c.get(graph+"/path",params=dict(source=tx,target=person,directed=True))).json()
            assert p["hops"]==2 and len(p["nodes"])==3
            assert (await c.get(graph+"/neighbors/"+tx+"?depth=99")).status_code==422
            assert (await c.get(graph.replace("CASE001","CASE002")+"/nodes/"+tx)).status_code==404
            assert (await c.get(graph+"/path",params=dict(source=tx,target="CASE002-D01"))).status_code==404
            assert (await c.get("/api/cases/CASE099/graph")).status_code==404
            timeline=root+"/timeline"
            assert (await c.get(timeline+"?start=2026-03-12T09:00")).status_code==422
            params=dict(start="2026-03-12T09:00Z",end="2026-03-12T10:00Z",entity_id=tx,
                        document_id="CASE001-D07",event_type="submission",conflict="active")
            assert (await c.get(timeline,params=params)).json()["total"]==1
            assert (await c.get(timeline+"?timing=unresolved&limit=2")).json()["items"][0]["timestamp_normalized"] is None
    asyncio.run(check())


def test_window_links_only_in_range(store):
    from backend.window import window_conflicts
    for stop,n in [("10:06",0),("10:09",1)]:
        question=f"Between 10:00 and {stop} UTC?"
        hits,_,metadata=window(store,"CASE001",question)
        refs,_=rag.context("CASE001",question,hits,store.manifest("CASE001"))
        anchored={r.citation_id:metadata[(r.chunk_id,r.excerpt)] for r in refs if (r.chunk_id,r.excerpt) in metadata}
        _,warnings,linked=window_conflicts(store,"CASE001",refs,anchored)
        assert len(warnings)==n and len(linked)==2*n


def test_unknown_timezone_and_overlap():
    from backend.temporal import stamp
    from backend.timeline import in_window
    from datetime import datetime
    assert temporal(stamp("The event was at 10:15 CST."),"2026-04-07","UTC")["time_status"]=="ambiguous"
    span=temporal("09:00-10:00 UTC","2026-04-07")
    assert in_window(span,datetime.fromisoformat("2026-04-07T09:30Z"),None)
