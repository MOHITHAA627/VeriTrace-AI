"""Source-backed NetworkX projection. Every edge keeps the original direction."""
from collections import Counter, defaultdict
import re

import networkx as nx

from .facts import stable
from .timeline import CLOSED, marker

NODE_TYPES = ["Person","Organization","Bank Account","Transaction","Device","Location","Event",
              "Evidence Document","Extracted Fact","Contradiction","Session","Load","Identifier","Time"]
EDGE_TYPES = ["mentioned_in","participated_in","associated_with","occurred_at","occurred_on",
              "transferred_to","supported_by","contradicted_by","related_to","derived_from"]
LEGEND = dict(node_types=NODE_TYPES,edge_types=EDGE_TYPES,
              statuses=["documented","inferred","conflicting","uncertain"],
              caution="Connections describe records and do not establish causation or guilt.")


def entity_type(subject):
    for pattern,kind in [(r"TX\d+","Transaction"),(r"S\d+","Session"),(r"L\d+","Load"),
                         (r"W\d+","Device"),(r"H\d+","Location")]:
        if re.fullmatch(pattern,subject):
            return kind
    return "Identifier"


def entity_id(case,kind,label,scope=""):
    return stable(case,kind,label.casefold(),scope)


def project(case,chunks,facts,findings,events):
    g = nx.MultiDiGraph(case_id=case)
    links = defaultdict(dict)
    for r in findings:
        for src in r["sources"]:
            links[marker(src)][r["contradiction_id"]] = r["review_status"]

    def add(uid,kind,label,refs,attrs=None):
        if not g.has_node(uid):
            g.add_node(uid,id=uid,node_id=uid,case_id=case,type=kind,node_type=kind,label=label,
                       relevant_attributes=attrs or {},source_references=[],associated_contradiction_ids=[])
        data = g.nodes[uid]
        data["source_references"]=list({marker(s):s for s in data["source_references"]+refs}.values())
        data["associated_contradiction_ids"]=sorted({k for src in data["source_references"] for k in links[marker(src)]})
        return uid

    def edge(a,b,kind,refs,ids,status="documented",note=""):
        uid = stable(case,a,b,kind,status)
        old = g.get_edge_data(a,b,uid,default={})
        refs = list({marker(s):s for s in old.get("source_references",[])+refs}.values())
        g.add_edge(a,b,key=uid,id=uid,edge_id=uid,case_id=case,type=kind,relationship_type=kind,
                   source=a,target=b,source_node=a,target_node=b,source_references=refs,
                   related_fact_ids=sorted(set(ids+old.get("related_fact_ids",[]))),
                   relationship_status=status,limitations=note,
                   associated_contradiction_ids=sorted({k for s in refs for k in links[marker(s)]}))

    def entity(kind,label,refs,scope=""):
        return add(entity_id(case,kind,label,scope),kind,label,refs)

    from .facts import source
    for chunk in chunks:
        add(chunk.document_id,"Evidence Document",chunk.original_filename,
            [source(chunk,r) for r in chunk.references],dict(sha256=chunk.sha256,document_type=chunk.document_type))
    entities = defaultdict(set)
    index = {f.fact_id:f for f in facts}
    bases = defaultdict(list)
    for f in facts:
        refs = [f.source]+f.premises
        if not f.premises:
            bases[marker(f.source)].append(f.fact_id)
        derived = bool(f.premises)
        active = any(v not in CLOSED for s in refs for v in links[marker(s)].values())
        status = "inferred" if derived else "conflicting" if active else "uncertain" if (
            f.qualification not in ("asserted","corrected") or not f.polarity) else "documented"
        label = f"{f.subject} / {f.predicate} / " + ("" if f.polarity else "denied ") + f.object
        node = add(f.fact_id,"Extracted Fact",label,refs,
                   dict(predicate=f.predicate,method=f.method,polarity=f.polarity,qualification=f.qualification))
        scope = f.document_id if f.method=="llm_span" else ""
        subj = entity(entity_type(f.subject),f.subject,[f.source],scope)
        entities[node].add(subj)
        edge(subj,node,"associated_with",refs,[node],status,"Association with a claim only.")
        edge(subj,f.document_id,"mentioned_in",[f.source],[node])
        for s in refs:
            edge(node,s["document_id"],"derived_from" if derived else "supported_by",[s],[node],status)
        kind = None
        if f.predicate in ("reviewer","owner","clerk"):
            kind="Person"
        elif f.predicate=="legal_payee":
            kind="Organization"
        elif f.location or f.predicate in ("region","shelf","bin_code"):
            kind="Location"
        elif f.predicate in ("device_code","product_code","queue_code","collection_code","beneficiary_alias"):
            kind=entity_type(f.object)
        if kind and f.polarity:
            obj = entity(kind,f.object,refs,f.document_id if kind=="Person" else "")
            entities[node].add(obj)
            edge(node,obj,"related_to",refs,[node],status)
            if not derived:
                edge(obj,f.document_id,"mentioned_in",[f.source],[node])
    for f in facts:
        if f.premises:
            for s in [f.source]+f.premises:
                for base in bases[marker(s)]:
                    edge(f.fact_id,base,"derived_from",[f.source]+f.premises,[f.fact_id,base],"inferred",
                         "Typed code lookup. Verify scope and assignment.")
    for uid,ev in events.items():
        refs,ids,status = ev["source_references"],ev["fact_ids"],ev["event_status"]
        members = set().union(*(entities[k] for k in ids))
        if ev["subject"]:
            members.add(entity(entity_type(ev["subject"]),ev["subject"],[ev["source_reference"]]))
        ev["related_entities"]=sorted(members)
        node = add(uid,"Event",ev["event_type"]+" "+(ev["subject"] or ""),refs,
                   {k:ev[k] for k in ("event_status","timestamp_normalized","time_status","uncertainty","reviews")})
        for fid in ids:
            f = index[fid]
            edge(node,fid,"derived_from",[f.source]+f.premises,[fid],"inferred" if f.premises else status)
        for doc in ev["related_document_ids"]:
            edge(node,doc,"supported_by",[s for s in refs if s["document_id"]==doc],ids,status)
        for item in members:
            data=g.nodes[item]
            relation="occurred_at" if data["type"]=="Location" and ev["location"]==data["label"] else "associated_with"
            derived = any(index[k].premises and item in entities[k] for k in ids)
            evidence = list({marker(s):s for s in refs + [p for k in ids for p in index[k].premises]}.values())
            edge(node,item,relation,evidence,ids,"inferred" if derived else status)
        if ev["timestamp_normalized"]:
            stamp = entity("Time",ev["timestamp_normalized"],refs)
            edge(node,stamp,"occurred_on",refs,ids,status,"UTC normalization. Check source precision.")
    for r in findings:
        cid=r["contradiction_id"]
        ids=[r[k]["fact_id"] for k in ("fact_a","fact_b")]
        status="conflicting" if r["review_status"] not in CLOSED else "documented"
        add(cid,"Contradiction",r["explanation"],r["sources"],
            {k:r[k] for k in ("review_status","alternative_explanations","contradiction_type","cluster_id")})
        for fid in ids:
            edge(fid,cid,"contradicted_by",r["sources"],ids,status,r["review_status"])
        for s in r["sources"]:
            edge(cid,s["document_id"],"supported_by",[s],ids,status,r["review_status"])
        for ev in events.values():
            if cid in ev["associated_contradiction_ids"]:
                edge(ev["event_id"],cid,"related_to",r["sources"],ids,status,r["review_status"])
    return g


def summary(g):
    return dict(nodes=len(g),edges=g.number_of_edges(),node_types=dict(Counter(d["type"] for _,d in g.nodes(data=True))),
                edge_types=dict(Counter(d["type"] for _,_,d in g.edges(data=True))),
                components=sorted(map(len,nx.weakly_connected_components(g)),reverse=True))


def elements(g,selected,edge_limit=500,path=False):
    selected=list(dict.fromkeys(selected))
    allowed=set(selected)
    steps={frozenset(pair) for pair in zip(selected,selected[1:])}
    edges=[d for a,b,d in g.edges(data=True) if a in allowed and b in allowed
           and (not path or frozenset((a,b)) in steps)]
    return dict(nodes=[dict(data=g.nodes[k]) for k in selected],
                edges=[dict(data=d) for d in edges[:edge_limit]],edges_truncated=len(edges)>edge_limit,legend=LEGEND)


def traverse(g,start,depth,method,directed=False):
    graph = g if directed else g.to_undirected(as_view=True)
    walk = nx.bfs_edges if method=="bfs" else nx.dfs_edges
    return [start]+[b for a,b in walk(graph,start,depth_limit=depth)]


def shortest(g,start,end,directed=False):
    return nx.shortest_path(g if directed else g.to_undirected(as_view=True),start,end)
