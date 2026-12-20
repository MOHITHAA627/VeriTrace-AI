# Phase 9 frontend implementation and verification

20 December 2026 | VeriTrace AI | HACKDAY 2.0 | FOR06

**Recommendation: ready for a local synthetic demo and Phase 10 planning.** The frontend runs against the existing FastAPI application. Public deployment and real evidence remain out of scope. No backend algorithms, original evidence or existing tests were changed during Phase 9.

## Run locally on Windows

From the repository root in PowerShell, use the existing root virtual environment and configured backend .env. Run each server in a separate terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

Open [VeriTrace AI](http://127.0.0.1:5173). The install command is only necessary when restoring dependencies. Vite proxies /api and /health to loopback port 8000. VITE_API_BASE_URL can point to another trusted local API during development. Never put credentials in Vite variables. The local backend needs its previously installed models and provider configuration.

For a fresh database open Investigation Cases, ingest each case and index it. Wait for Indexed before asking. Run Analyze case in Contradiction Intelligence for hybrid analysis. Cold model loading may take time. The dashboard and graph use case-specific records. A review changes the backend record, so use only demonstration data.

## Implementation

| Module | Features |
|---|---|
| main.tsx, ui.tsx | Persistent navigation, case selector, connection health, configured provider, synthetic marker, responsive drawer and per-case in-memory conversations |
| api.ts | Typed request and response fields, configurable base URL, duplicate in-flight request suppression, timeouts, manual retries and stale result protection |
| Dashboard.tsx | Overview and investigation cases with live selected-case metrics, distribution, findings by category, graph counts, case metadata and ingestion controls |
| Assistant.tsx | Questions, hybrid retrieval, conflict comparison, citations, abstention, query validation, current-session audit and stored claim checks |
| Records.tsx | Searchable documents and excerpts, SHA-256, copyable locations, hybrid ranking, human review, analysis, normalized chronology and separate unordered assertions |
| Graph.tsx | Cytoscape focused neighborhoods, node and neighbor type filters, eight neighbors per view, pan, zoom, fit, paths, edge labels, provenance and finding links |
| Performance.tsx | Historical comparison charts, counts and timing tables from the [verification snapshot](phase_1_to_8_verification.md), with benchmark sizes and synthetic limitations |
| style.css | Responsive dark interface and shared component styling |

Added lucide-react 1.94.0, recharts 3.11.3 and cytoscape 3.35.1. The existing project had no Tailwind setup. Scoped component classes and ordinary CSS kept the Vite configuration small. Graph and performance code load on demand. Playwright Core and Prettier were temporary verification tools outside the frontend package.

## Backend integration

All 25 documented operations are represented. Case paths below are relative to `/api/cases/{case_id}` unless shown as global.

| Area | Routes |
|---|---|
| Global | GET /health, GET /api/llm/status, GET /api/cases |
| Case manifest | GET /api/cases/{case_id} |
| Evidence | POST /ingest, GET /ingestion-status, GET /documents, GET /chunks |
| Retrieval | POST /index, GET /index-status, POST /search |
| Assistant | POST /ask, GET /queries/{query_id}/validation, GET /queries/{query_id}/citations |
| Discrepancies | POST /contradictions/analyze, GET /contradictions, GET /contradictions/{uid}, PATCH /contradictions/{uid}/review |
| Timeline | POST /timeline/generate, GET /timeline |
| Graph | POST /graph/generate, GET /graph, GET /graph/nodes/{node_id}, GET /graph/neighbors/{node_id}, GET /graph/path |

## Executed checks

- Standalone TypeScript check passed with exit 0. Production build passed using Vite 7.3.8 in 8.71 s. The final main JS file was 265.83 kB, 84.05 kB gzip. The graph and performance chunks were 457.93 and 450.59 kB respectively.
- No existing frontend unit test script was available. Browser checks were executed through temporary Playwright tooling in headless Chrome on Windows. The checks used Vite on 5173, the real backend on 8019 via the base URL override, disposable SQLite and Chroma stores and copies of the original three cases. The default port 8000 proxy was configured but was not the browser test transport.
- Backend pytest with VERITRACE_REAL_TESTS=1 and HF_HUB_OFFLINE=1 passed 144 tests in 37.93 s with zero failures or skips.
- The scan of 16 frontend source, configuration and built files found no configured secret values or typical provider key patterns. Git ignored .env. This is a targeted check only.
- All nine screens opened. Each case showed its own evidence. A delayed CASE002 chunks response arrived after selecting CASE003 and zero CASE002 items appeared. Switching cases hid prior answers and returning restored the conversation.
- CASE001 overview showed 10 documents, 24 indexed chunks, 10 findings, 31 timeline records, 113 nodes and 300 relationships. Ingest and index buttons returned HTTP 200. Hybrid ranking, empty exact search and timeline-to-evidence highlighting worked.
- Hybrid analysis completed. The numerical filter worked. A review status change and reset to unreviewed were confirmed in the isolated store. The timeline showed 31 records and 20 when filtered to active conflicts. Generation controls were exercised.
- Graph rendering, neighborhood paging, category selection, fit and zoom controls and a TX41 to Nera Vossel path worked. The path returned two hops and three nodes. Charts rendered on the performance screen.
- The empty audit screen, live loading indicator and retry after blocking the case-list network request worked. The browser logged the expected blocked request. A missing favicon and a Cytoscape wheel warning from the first pass were addressed. Subsequent normal checks showed no console errors. The 390 px overview had a 390 px scroll width. Other mobile screens and browsers were not exhaustively checked.
- Both temporary listeners were deliberately stopped after testing. No server was published externally.

## Three live assistant questions

Chrome sent three explicit CASE001 requests with top_k 8 and hybrid mode. All returned HTTP 200 using gemini-3.5-flash-lite. Times below are backend processing times shown in the UI.

| Question | Result | Seconds |
|---|---|---:|
| What was the recorded amount for transaction TX41? | Conflicting evidence, limited validation. CASE001-D01.pdf page 1 line 6 reports 8,400 LCR. CASE001-D03.csv row R1 reports 8,750 LCR. The UI calculated the 350 LCR difference from the two excerpts. | 3.70 |
| Which alias does the ledger list for TX41? | Verified answer B17, CASE001-D03.csv row R3 | 1.80 |
| What was the callback recipient's phone number? | Insufficient evidence, abstained without a number | 2.28 |

Both conflicting citations opened and highlighted the correct source excerpt. Validation history displayed claim checks and the recorded UTC validation time. The assistant screenshot captures the original live run before removing repeated warning text. The duplicate display was fixed without repeating that paid-capable request.

## Screenshots

[Overview](phase9-overview.png) · [Assistant](phase9-assistant.png) · [Findings](phase9-findings.png) · [Knowledge graph](phase9-graph.png) · [Performance](phase9-performance.png)

## Limitations and follow-up

- No authentication or user authorization. Stay on loopback. Provider status indicates configuration, while generation can still fail because of network, model access or quota.
- Session questions are held in memory. Reloading clears the frontend list. The backend lacks a history listing route and original-file preview, so the UI uses known query IDs and extracted evidence with exact references.
- The backend provides organizations and document source descriptions in place of narrative case descriptions. No severity was inferred. Where present, NLI scores represent directional model outputs.
- Numeric difference display recognizes matching synthetic transaction settlement formats only. Other differences retain their original excerpts and findings. No source is automatically selected as correct.
- Documents, chunks, findings, timeline records and direct neighbors use the API limit of 100. This covers the current cases. The graph node directory fetches additional pages. Add full list pagination and a maintained browser regression suite before expanding the corpus.
- Clipboard permissions, deliberate provider failures, long-running timeout behavior and every graph interaction were not individually exercised. The benchmark snapshot does not establish real-world forensic accuracy.

No commit, push, deployment or Phase 10 work was performed.
