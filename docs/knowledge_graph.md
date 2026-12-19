# Evidence knowledge graph

The service projects the selected case into a NetworkX MultiDiGraph. The
case's original documents, structured claims, timeline events and reviewed
discrepancies retain their own identities. A graph path is a sequence of
associations. It does not prove identity, causality, corroboration or guilt.

## Query from PowerShell

Start FastAPI as described in [timeline setup](timeline.md). No dashboard
or external provider is needed for these endpoints.

```powershell
$base = "http://127.0.0.1:8000/api/cases/CASE001"
$graph = "$base/graph"
Invoke-RestMethod -Method Post "$graph/generate"
$tx = (Invoke-RestMethod "$base/graph?node_type=Transaction&label=TX41").nodes[0].data.id
$person = (Invoke-RestMethod "$base/graph?node_type=Person&label=Nera").nodes[0].data.id
Invoke-RestMethod "$graph/nodes/$tx" | ConvertTo-Json -Depth 14
Invoke-RestMethod "$graph/neighbors/$tx`?method=bfs&depth=2&limit=50" | ConvertTo-Json -Depth 14
Invoke-RestMethod "$base/graph/path?source=$tx&target=$person&directed=true" | ConvertTo-Json -Depth 14
```

- POST /api/cases/{case_id}/graph/generate and POST timeline/generate build
  the same snapshot. GET routes also refresh missing or stale projections.
- GET graph returns a node page, induced edges, legend and statistics.
  Use node_type, label (case-insensitive substring), document_id, entity_id
  (one-hop scope) or component_of (weakly connected component). Combine
  filters as an intersection. Limit is 1 through 100, default 50. Offset
  is zero-based. An edge appears only when both endpoints are present.
  Use neighbors to obtain a connected slice across page boundaries.
- GET graph/nodes/{node_id} returns data and related contradiction nodes.
  A document node uses its original document ID. Other IDs come from graph
  data. GET graph?document_id=CASE001-D01 filters by supporting source.
- GET graph/neighbors/{node_id} supports method=bfs or dfs, depth 1 through
  4 and limit 1 through 100. The seed is included. Responses are capped at
  500 edges and expose edges_truncated.
- GET graph/path requires source and target node IDs. max_depth defaults to
  6 with a maximum of 10. A missing node, no path or a path beyond that
  bound gives 404. The path list records step order. Parallel relationships
  between steps remain visible. Shortest means fewest hops, not reliability.
  Both traversal endpoints follow either direction by default while keeping
  the original edge direction in the response. Use directed=true for forward
  traversal only. A shared document can give a shorter route than a causal
  interpretation would suggest.

## Cytoscape data and provenance

Each nodes entry has a data object with id, type and label. Edges expose
data.id, type, source and target. Both include case_id, source_references
and associated_contradiction_ids. Node metadata includes node_id, node_type
and relevant_attributes. Each edge carries edge_id, source_node, target_node,
relationship_type, related_fact_ids, relationship_status and limitations.
IDs are deterministic. Entity IDs are scoped by case, kind and normalized
label. Person names are scoped to a document to avoid silently merging
namesakes. A name or an identifier alone does not establish real identity.

The legend includes Person, Organization, Bank Account, Transaction, Device,
Location, Event, Evidence Document, Extracted Fact and Contradiction plus
Session, Load, Identifier and Time. Beneficiary aliases are identifiers.
The fixtures contain no verified bank account numbers. A recorded payee
is not proof of receipt of funds. The legend reserves participated_in and
transferred_to without creating those edges merely from mentions.

- mentioned_in ties an entity to its source document.
- associated_with and related_to link claims, entities and events.
- occurred_at and occurred_on represent recorded locations and UTC times.
- supported_by and derived_from preserve source and typed lookup premises.
- contradicted_by and related_to connect disputed claims and events to
  review items with status and alternative explanations.

Documented, inferred, conflicting and uncertain are relationship statuses.
A typed lookup remains inferred even when its premises are disputed.
Inspect linked review statuses separately. A conflict node remains available
after false_positive or explained_discrepancy review. The graph contains
no human review notes or provider credentials.

## Storage and limitations

The ignored local SQLite database stores investigation_versions and
investigation_records keyed by case, kind and ID. A version covers the
Phase 6 evidence snapshot, fact IDs, finding IDs and current review states.
Source hashes are checked against authorized files. Re-ingest after edits.
A changed snapshot is projected again and only changed records are upserted.
Removed records are deleted in the same transaction. Matching snapshots
restore cached records instead of re-extracting events. This is incremental
storage with a case-level rebuild, not streaming graph maintenance. Older
versions are not retained. Use a single trusted local writer. The API is a
local demonstration without authentication.

The offline [evaluation](../evaluation/investigation.json) checks three
selected entity labels per case and one cited two-hop role per case plus a
different-subject negative control. Verify the sampled report role on PDF
page 1 line 8 in each case. The entity test is label and type uniqueness,
not general entity resolution. All emitted source occurrences in events,
nodes and edges are matched against case, document, chunk, hash, location
and excerpt. Repeated references are counted. This check does not establish
the meaning of every inferred edge. Neighborhood latency averages ten warm
calls per case including SQLite restoration, source checks, depth-two BFS
and serialization of up to 50 nodes, excluding HTTP. No evaluation labels
enter production inference, evidence directories or the retrieval index.
