# How VeriTrace AI traces an answer to evidence

The local application has two processes. Vite serves the React workspace on 127.0.0.1:5173. FastAPI serves 25 documented operations on 127.0.0.1:8000. The browser uses the Vite proxy by default. Only the backend reads provider credentials.

## From original file to search result

```mermaid
flowchart TD
  M[Allowlisted case manifest] --> P[Parse originals and compute SHA-256]
  P --> S[(SQLite case, documents and chunks)]
  S --> K[BM25 token index]
  S --> E[MiniLM normalized vectors]
  E --> V[(Case and model Chroma collection)]
  V --> F[Reciprocal rank fusion]
  K --> F
  S --> C[Structured facts and discrepancy reviews]
  C --> R[Case context and competing accounts]
  F --> R
  R --> L[Structured provider draft]
  L --> Q[Claim support and citation checks]
  Q --> A[(Query audit and validation)]
  Q --> UI[React answer and source links]
  C --> T[Temporal normalization]
  T --> G[NetworkX MultiDiGraph]
  G --> UI
```

1. **Case boundary.** FastAPI validates the case identifier. The store accepts the three authorized manifests and validates document paths under each synthetic evidence directory. Evaluation files are outside the ingestion boundary. The case selector drives hash navigation. The React workspace separates session answers by case, remounts case screens and ignores obsolete read results.
2. **Parsing.** PyMuPDF extracts text from PDF pages. Text and chat records retain line numbers, CSV rows retain original identifiers and columns, and JSON references retain paths. Chunks contain normalized search text and separate original excerpts. SQLite stores parser status, source metadata, SHA-256 and chunk identity. Failed parsing is reported. Scanned images need OCR.
3. **Indexing.** The retrieval engine compares signatures against the selected case and embedding-model collection, removes stale rows and embeds changed chunks. MiniLM generates normalized 384-dimensional vectors with the default model. Chroma uses cosine distance. The lexical branch builds BM25 ranks over the same case. Search rejects missing or stale indexes.
4. **Fusion.** For each ranked list, a distinct chunk at one-based rank r contributes 1 / (60 + r) by default. The scores are summed, then document diversity constraints are applied. This combines ranks without calibrating raw vector and keyword scores. The chat sends hybrid mode and top_k 8.

## What happens when the analyst asks about TX41

```mermaid
sequenceDiagram
  participant U as React
  participant R as FastAPI RAG
  participant D as Case records
  participant L as Gemini
  U->>R: POST ask with case, question and retrieval settings
  R->>D: Retrieve chunks and consult related findings
  D-->>R: Excerpts with locations and competing accounts
  R->>R: Verify the source snapshot
  R->>L: Send question and bounded source context
  L-->>R: Typed claims with citation IDs
  R->>R: Resolve citations and check each claim
  R->>D: Save query and validation records
  R-->>U: Return answer status, limitations and citations
  U->>R: Fetch case chunks for a clicked citation
  U->>U: Highlight the original excerpt
```

The provider adapter accepts a structured draft containing status, claims, source IDs and limitations. Gemini was used for the live demonstration. An OpenAI adapter is also available. The application resolves model-selected IDs against the supplied context. A model cannot supply its own file location. The validator checks references against case, chunk, file digest, exact location and excerpt. Claim checks consider identifiers, attributes, quantities and relevant conflicts. Some claims use semantic checks. An eligible incomplete draft can trigger one repair attempt.

Missing support can remove a claim, leave a partial answer or cause abstention. Blocked questions and unusable source contexts can avoid generation entirely. A provider failure is reported separately. Two different statements can each be supported by a source while the combined answer is conflicting. The React assistant calculates the displayed difference only when it recognizes two matching transaction settlement formats. Neither amount is selected as true.

SQLite stores query IDs, retrieved chunk IDs, status, provider, timing and validation details. The audit workspace requests the case-scoped validation and citations records for session query IDs. Reloading clears the browser list. The API has no history enumeration route.

## Discrepancies and human review

The extractor maps synthetic statements into typed facts with subjects, predicates, values, qualifications and source references. Some derived facts preserve multiple premises. Candidate comparisons use deterministic rules. Hybrid analysis also runs the local cross-encoder/nli-deberta-v3-xsmall in both directions. NLI scores describe textual relationships. They cannot determine witness credibility.

An explicit hybrid analysis populates the case cache. Without that analysis, the application can operate with rules. Missing NLI resources can result in a reported fallback. A reviewer can change a finding's status and notes using PATCH. Explained or false-positive records remain traceable. A finding is a review lead, never a conclusion about intent.

## Time and graph projections

The timeline groups compatible event accounts and normalizes supported times, including stated offsets. Undated assertions stay separate. Conflicting times retain links to their sources. Explicit time-window questions can use the temporal scope before generation.

NetworkX projects a directed multigraph of entities, facts, events, times, documents and findings. Node and edge records retain source references. Both generation routes share a case version derived from evidence, facts and reviews. An unchanged version restores cached records. A changed version recomputes the projection and writes the differences to SQLite. Cytoscape displays focused neighborhoods and paths with original edge directions. The default path search can traverse edges in either direction. A short path does not prove causation.

## Implementation map

| Responsibility | Repository files |
|---|---|
| Navigation, data access and views | frontend/src/main.tsx, api.ts, Dashboard.tsx, Assistant.tsx, Records.tsx, Graph.tsx, Performance.tsx |
| Routing | backend/main.py, api.py, search_api.py, ask_api.py, contradiction_api.py, investigation_api.py |
| Evidence and retrieval | backend/store.py, parsers.py, chunking.py, embeddings.py, retrieval.py, ranking.py |
| Generation and checking | backend/rag.py, llm.py, validation.py, citations.py |
| Facts and comparisons | backend/facts.py, detect.py, nli.py, conflicts.py |
| Time and graph | backend/temporal.py, timeline.py, window.py, knowledge_graph.py, investigation.py |

## Trust boundary

Case separation is an application-level data boundary. Anyone with local API access can select a case. There is no production identity, authorization or encrypted evidence vault. Keep SQLite, Chroma, model caches and secrets local. Only use the fictional demonstration cases. SHA-256 detects content changes relative to a known digest and cannot establish the origin or authenticity of evidence.
