from datetime import date, datetime, time, timezone
from typing import Literal

import networkx as nx
from fastapi import APIRouter, HTTPException, Query

from . import api
from .investigation import build
from .knowledge_graph import elements, shortest, traverse, NODE_TYPES
from .timeline import in_window

router=APIRouter(prefix="/api/cases/{case_id}",tags=["Timeline and graph"])


def bound(value,end=False):
    if value is None:
        return None
    try:
        if len(value)==10:
            return datetime.combine(date.fromisoformat(value),time.max if end else time.min,tzinfo=timezone.utc)
        parsed=datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            return parsed.astimezone(timezone.utc)
    except (ValueError,OverflowError):
        pass
    raise HTTPException(422,"Use an ISO date or timestamp with UTC offset.")


def require(g,key):
    if key not in g:
        raise HTTPException(404,"Unknown node for this case")
    return g.nodes[key]


@router.post("/graph/generate")
@router.post("/timeline/generate")
def generate(case_id:api.CaseID):
    return build(api.store,case_id)[0]


@router.get("/timeline")
def events(case_id:api.CaseID,limit:api.Limit=50,offset:api.Offset=0,
           start:str|None=None,end:str|None=None,event_type:str|None=Query(None,min_length=1,max_length=80),
           entity_id:str|None=None,document_id:str|None=None,
           conflict:Literal["active","reviewed","none","any"]|None=None,
           timing:Literal["normalized","unresolved","approximate","interval","date_only","missing","ambiguous"]|None=None):
    lo,hi=bound(start),bound(end,True)
    if lo and hi and hi<lo:
        raise HTTPException(422,"End precedes start")
    details,rows,g=build(api.store,case_id)
    if entity_id:
        require(g,entity_id)
    if document_id and require(g,document_id)["type"]!="Evidence Document":
        raise HTTPException(422,"Expected a document ID")
    selected=[]
    for e in rows:
        if (lo or hi) and not in_window(e,lo,hi):
            continue
        if timing=="unresolved":
            if e["timestamp_normalized"]:
                continue
        elif timing and timing!=e["time_status"]:
            continue
        if event_type and event_type!=e["event_type"]:
            continue
        if document_id and document_id not in e["related_document_ids"]:
            continue
        if entity_id and entity_id not in e["related_entities"]:
            continue
        flags=e["reviews"]
        if conflict and not {"any":bool(flags),"none":not flags,"active":e["active_conflict"],
                             "reviewed":any(s!="unreviewed" for s in flags.values())}[conflict]:
            continue
        selected.append(e)
    return dict(case_id=case_id,total=len(selected),limit=limit,offset=offset,version=details["version"],
                items=selected[offset:offset+limit],unordered=sum(not e["timestamp_normalized"] for e in selected))


@router.get("/graph")
def graph(case_id:api.CaseID,limit:api.Limit=50,offset:api.Offset=0,
          node_type:str|None=None,entity_id:str|None=None,document_id:str|None=None,
          label:str|None=Query(None,min_length=1,max_length=120),component_of:str|None=None):
    details,_,g=build(api.store,case_id)
    if node_type and node_type not in NODE_TYPES:
        raise HTTPException(422,"Unknown node type")
    selected=set(g)
    if component_of:
        require(g,component_of)
        selected &= nx.node_connected_component(g.to_undirected(as_view=True),component_of)
    if entity_id:
        require(g,entity_id)
        selected &= set(traverse(g,entity_id,1,"bfs"))
    if document_id and require(g,document_id)["type"]!="Evidence Document":
        raise HTTPException(422,"Expected document ID")
    keys=sorted(k for k in selected if (not node_type or g.nodes[k]["type"]==node_type)
                and (not label or label.casefold() in g.nodes[k]["label"].casefold())
                and (not document_id or any(s["document_id"]==document_id for s in g.nodes[k]["source_references"])))
    return dict(total=len(keys),offset=offset,limit=limit,statistics=details,**elements(g,keys[offset:offset+limit]))


@router.get("/graph/nodes/{node_id}")
def node(case_id:api.CaseID,node_id:str):
    _,_,g=build(api.store,case_id)
    data=require(g,node_id)
    return dict(data=data,contradictions=[g.nodes[c] for c in data["associated_contradiction_ids"] if c in g])


@router.get("/graph/neighbors/{node_id}")
def neighbors(case_id:api.CaseID,node_id:str,method:Literal["bfs","dfs"]="bfs",
              depth:int=Query(1,ge=1,le=4),directed:bool=False,limit:api.Limit=50):
    _,_,g=build(api.store,case_id)
    require(g,node_id)
    keys=traverse(g,node_id,depth,method,directed)
    return dict(total=len(keys),method=method,depth=depth,directed=directed,**elements(g,keys[:limit]))


@router.get("/graph/path")
def path(case_id:api.CaseID,source:str,target:str,directed:bool=False,max_depth:int=Query(6,ge=1,le=10)):
    _,_,g=build(api.store,case_id)
    require(g,source)
    require(g,target)
    try:
        route=shortest(g,source,target,directed)
    except nx.NetworkXNoPath:
        raise HTTPException(404,"No path in selected direction") from None
    if len(route)-1>max_depth:
        raise HTTPException(404,"Path exceeds depth limit")
    return dict(path=route,hops=len(route)-1,directed=directed,**elements(g,route,path=True))
