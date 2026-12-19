"""Offline only. Labels never enter the investigation service."""
import json
from collections import Counter
from itertools import combinations
from statistics import mean
from time import perf_counter

from backend.investigation import build
from backend.knowledge_graph import elements, shortest, traverse
from backend.store import Store, ROOT, AUTHORIZED

OUT = ROOT / "evaluation"


def read(file):
    return json.loads((OUT/file).read_text(encoding="utf8"))


def loc(src):
    return src["document_id"], json.dumps(src["location"],sort_keys=True)


def sample(store,case,g,events,expected,pairs):
    checked = Counter()
    def score(test,correct):
        checked[test+"_total"] += 1
        checked[test+"_correct"] += int(bool(correct))

    def iso(t):
        return expected["date"]+"T"+t+":00+00:00" if t else None

    def identify(label,kind):
        return [k for k,d in g.nodes(data=True) if d["label"]==label and d["type"]==kind]

    by_src={}
    predictions=[]
    for idx,event in enumerate(events):
        for account in event["accounts"]:
            src=account["source_reference"]
            by_src[loc(src)]=(idx,event)
            if src["document_id"][-3:] in ("D04","D07"):
                predictions.append((loc(src),event["subject"],event["event_type"]))
    gold=[]
    sequence=[]
    for doc in ("D04","D07"):
        for i,(subject,kind,time) in enumerate(expected[doc]):
            key=(case+"-"+doc,json.dumps({"json_path":f"$.events[{i}].message"}))
            gold.append((key,subject,kind))
            hit=by_src.get(key)
            if time:
                score("timestamp",hit and hit[1]["timestamp_normalized"]==iso(time))
                sequence.append((time,hit[0] if hit else None))
            else:
                score("receipt_not_backdated",hit and hit[1]["timestamp_normalized"] is None)
    matches=sum((Counter(predictions)&Counter(gold)).values())
    checked.update(precision_correct=matches,precision_total=len(predictions),
                   recall_correct=matches,recall_total=len(gold))
    for (a,x),(b,y) in combinations(sequence,2):
        if a!=b:
            score("ordering",x is not None and y is not None and (a<b)==(x<y) and x!=y)
    line,time=expected["offset"]
    chat=by_src.get((case+"-D05",json.dumps({"line":line})))
    score("timestamp",chat and chat[1]["timestamp_normalized"]==iso(time))
    score("grouped_offset",chat and len(chat[1]["accounts"])>=2)
    timed=[(e["subject"],e["event_type"],e["timestamp_normalized"]) for e in events if e["timestamp_normalized"]]
    checked.update(timed=len(timed),duplicate_keys=len(timed)-len(set(timed)))

    subject,kind,predicate,name,target,doc,line=expected["path"]
    for label,t in [(subject,kind),(name,target),(expected["negative"],kind)]:
        score("entity",len(identify(label,t))==1)
    start,end=identify(subject,kind)[0],identify(name,target)[0]
    path=shortest(g,start,end,True)
    def has_role(uid):
        return any(g.nodes[m]["type"]=="Extracted Fact" and
                   g.nodes[m]["relevant_attributes"]["predicate"]==predicate and g.has_edge(m,end)
                   and any(s["document_id"]==doc and s["location"].get("line")==line
                           for s in g.nodes[m]["source_references"]) for m in g.successors(uid))
    score("role",has_role(start))
    score("role",not has_role(identify(expected["negative"],kind)[0]))
    for pair in pairs:
        if pair["case_id"]==case and pair["subtype"]=="temporal" and pair["label"]=="contradiction":
            a,b=[by_src.get(loc(pair[side][0])) for side in ("left","right")]
            shared=set(a[1]["associated_contradiction_ids"]) & set(b[1]["associated_contradiction_ids"]) if a and b else set()
            score("conflict_link",any(g.nodes[c]["relevant_attributes"]["contradiction_type"]=="temporal"
                                      and g.has_edge(a[1]["event_id"],c) and g.has_edge(b[1]["event_id"],c)
                                      for c in shared))
    chunks={c["chunk_id"]:c for c in store.page(case,"chunks",-1)["items"]}
    for row in [*events,*[d for k,d in g.nodes(data=True)],*[d for a,b,d in g.edges(data=True)]]:
        if not row["source_references"]:
            score("reference",False)
        for s in row["source_references"]:
            c=chunks.get(s["chunk_id"])
            score("reference",c and s["document_id"]==c["document_id"] and s["case_id"]==case
                  and c["sha256"]==s["sha256"] and any(
                      r["location"]==s["location"] and r["excerpt"]==s["excerpt"] for r in c["references"]))
    times=[]
    for _ in range(10):
        before=perf_counter()
        _,_,cached=build(store,case)
        json.dumps(elements(cached,traverse(cached,start,2,"bfs")[:50]))
        times.append((perf_counter()-before)*1000)
    return dict(counts=checked,mean_neighborhood_ms=round(mean(times),3),
                example_path=[dict(id=k,label=g.nodes[k]["label"]) for k in path],
                example_sources=[g.get_edge_data(a,b)[key]["source_references"]
                                 for a,b in zip(path,path[1:]) for key in g.get_edge_data(a,b)])


def main():
    store=Store()
    data={case:build(store,case) for case in AUTHORIZED}
    labels=read("investigation_labels.json")
    pairs=read("pairs.json")
    results={}
    totals=Counter()
    lines=["# Timeline and graph checks","","Offline development-set evaluation. See [scope](../docs/timeline.md).","",
           "|Case|Events|Normalized|Unordered|Nodes|Edges|Mean BFS ms|","|---|---:|---:|---:|---:|---:|---:|"]
    for case,(stats,events,g) in data.items():
        result=sample(store,case,g,events,labels[case],pairs)
        totals.update(result["counts"])
        results[case]=dict(stats=stats,**result)
        lines.append(f"|{case}|{stats['events']}|{stats['timed']}|{stats['events']-stats['timed']}|"
                     f"{stats['nodes']}|{stats['edges']}|{result['mean_neighborhood_ms']}|")
    lines.extend(["","|Check|Matched|Reviewed|","|---|---:|---:|"])
    for k in sorted(totals):
        if k.endswith("_total"):
            name=k[:-6]
            lines.append(f"|{name}|{totals[name+'_correct']}|{totals[k]}|")
    lines+=["",f"Duplicate normalized keys: {totals['duplicate_keys']} of {totals['timed']}.",
            "Reference counts include repeated uses. Entity, role and event samples are limited.",
            "The ordering check uses all pairs of dated event times in the reviewed logs, within each case."]
    (OUT/"investigation.json").write_text(json.dumps(dict(cases=results,totals=totals),indent=2)+"\n",encoding="utf8")
    (OUT/"investigation.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print("\n".join(lines))
    for c,r in results.items():
        print(c,[node["label"] for node in r["example_path"]],r["stats"]["node_types"],r["stats"]["edge_types"])


if __name__=="__main__":
    main()
