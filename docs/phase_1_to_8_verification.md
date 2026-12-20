# VeriTrace AI verification of Phases 1?8

19 December 2026 ? Windows ? synthetic demonstration only

**Recommendation ? proceed to Phase 9 for local demo development.** No critical blocker surfaced. Keep this a trusted local application. The audit did not establish deployment safety, real-world accuracy or the truth of competing accounts.

## Scope and verdicts

PASS means the requested checks worked on the supplied cases. Timings are observations from this workstation. The API run used FastAPI TestClient against a temporary copy of the current code and evidence, fresh SQLite and Chroma stores, real local models and live Gemini. This exercised ASGI routing, serialization and persistence without an external HTTP server or browser. Benchmarks used a separate temporary copy. No production review records were edited.

| Phase | Verdict | Observed result |
|---|---|---|
| 1 Foundation | PASS | Health 200, provider settings loaded, pip check clean, TypeScript and Vite 7.3.8 build passed, 27 modules transformed in a 3.05 s Vite build. |
| 2 Dataset | PASS | Validator accepted 30 documents, 60 labeled pairs and 60 questions. Each case has 2 PDF, 4 TXT, 2 CSV and 2 JSON evidence files. Three manifests are separate. |
| 3 Ingestion | PASS | Each case parsed 10 files into 24 chunks, zero failures or duplicates. Second ingestion returned identical chunks and stable IDs. All document hashes matched independently computed SHA-256 over originals. All chunks matched case, document hash and nonempty references. |
| 4 Retrieval | PASS | Three ready Chroma collections with 24 vectors each. IDs matched the evidence chunks exactly and metadata stayed in case. No evaluation labels or questions were indexed. All nine mode/case searches returned only in-case hits. |
| 5 RAG | PASS | Three live Gemini calls and three successful hybrid answers, including the required TX41 query. |
| 6 Contradictions | PASS | Real DeBERTa and deterministic rules ran across all cases. Review PATCH persisted false_positive on one finding per case, checked by GET, then reset to unreviewed in the disposable store. |
| 7 Validation | PASS | Exact originals matched 3/3 live citations. Validation and citation lookups worked for all answers. Unsupported and mixed claims were tested in controlled regression tests. |
| 8 Timeline and graph | PASS | All three projections persisted, repeated generation changed zero records and kept the same version. Both BFS and DFS returned neighbors. Directed paths succeeded across all cases. |

SQLite quick_check returned ok for the existing workspace and benchmark databases. Each had 24 chunks per case. Independent queries of the API database confirmed the projection counts below. Integrity checks establish content consistency only.

## Automated verification

- With VERITRACE_REAL_TESTS=1 and HF_HUB_OFFLINE=1, root virtual environment pytest -q -rs --tb=short completed **144 passed, 0 failed, 0 skipped in 77.71 s**. Offline mode applied to Hugging Face model loading.
- The five opt-in tests normally skipped without that flag exercise MiniLM embeddings, a full index, hybrid RAG with a controlled generator, DeBERTa NLI and semantic validation. All ran. The controlled generator supplies no live-provider evidence.
- Tests include wrong claims, partial and atomic claims, wrong attributes and units, forged or stale citations, cross-case history and provider failures. Live results below were measured separately.
- Dataset validation, pip check and npm.cmd --prefix frontend run build all succeeded. No evidence diff observed.

## Live CASE001 answers

Gemini gemini-3.5-flash-lite, timeout 30 s, output budget 1024 tokens. Each POST used hybrid retrieval and top_k 8. Exactly three upstream HTTP 200 responses were observed. Answer wording below is condensed.

| Question | Result and verified evidence | API ms |
|---|---|---:|
| What was the recorded amount for transaction TX41? | conflicting_evidence. CASE001-D01.pdf page 1 line 6 says 8400 LCR. CASE001-D03.csv row R1 records settled_LCR 8750. The 350 LCR difference remains unresolved. | 6090.6 |
| Which alias does the ledger list for TX41? | answered. B17, CASE001-D03.csv row R3. | 2833.3 |
| What was the callback recipient's phone number? | insufficient_evidence. No number given and no citations emitted. | 3560.4 |

PDF text and CSV rows were read independently from workspace originals. The validation records showed zero invalid citations. All three validation lookups under CASE002 returned 404. This is a three-question smoke test. No full live accuracy estimate was attempted.

## Retrieval benchmark

Real sentence-transformers/all-MiniLM-L6-v2 on CPU. Exact labeled chunks define relevance for 48 answerable queries. Conflict coverage requires both sides of 12 groups. Mean warm time includes all 60 queries. Reciprocal rank fusion sums 1/(60 + rank) across the lexical and vector rankings before diversity handling.

| Mode | P@5 | R@3 | R@5 | R@10 | MRR | Both@5 | Both@10 | Mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Semantic | .308 | .705 | .842 | .931 | .766 | 8/12 | 9/12 | 133.83 |
| BM25 | .283 | .693 | .788 | .899 | .731 | 7/12 | 11/12 | 87.06 |
| Hybrid | .321 | .741 | .878 | .962 | .780 | 8/12 | 11/12 | 110.37 |

All modes returned hits on 12/12 unsupported queries. Evidence validation and abstention remain essential. Hybrid missed a complete conflict group at 10 and four at 5. First index creation took 29.78 s including initialization, subsequent cases 1.32 and 1.34 s.

## Contradiction benchmark

Real cross-encoder/nli-deberta-v3-xsmall, 30 positives and 30 controls. Non-flags include abstentions. Mean milliseconds exclude extraction and model loading.

| Mode | TP | FP | TN | FN | Precision | Recall | F1 | Uncertain | Groups / 12 | Mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NLI | 22 | 13 | 17 | 8 | .6286 | .7333 | .6769 | 25 | 8 | 217.719 |
| Rules | 30 | 0 | 30 | 0 | 1 | 1 | 1 | 25 | 12 | .483 |
| Hybrid | 30 | 0 | 30 | 0 | 1 | 1 | 1 | 25 | 12 | 218.205 |

Standalone NLI flagged 43.33% of controls incorrectly. Rules and hybrid classified only five controls explicitly consistent and returned insufficient information on 25. Perfect binary scores on this development set do not imply generalization or an incremental gain from NLI.

Full analysis produced 32 findings. Two lacked matching positive labels and need human adjudication. CASE002-D05 reports no printing in S7 while D08 reports six pages. CASE003-D05 describes a hundred expected crates for L6 while D08 records 98 planned. The first account may use a rounded number. Neither extra flag was counted as a confirmed false positive or as proof of wrongdoing.

## Timeline and knowledge graph

| Case | Events | Normalized | Unordered | Nodes | Edges | Findings | Mean warm BFS ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| CASE001 | 31 | 9 | 22 | 113 | 300 | 10 | 115.514 |
| CASE002 | 31 | 8 | 23 | 108 | 285 | 11 | 112.454 |
| CASE003 | 31 | 9 | 22 | 111 | 297 | 11 | 150.726 |
| Total | 93 | 26 | 67 | 332 | 882 | 32 | |

Chronological API order held for all normalized entries. Reviewed timestamp matches 26/26, ordering 77/77, equivalent offsets grouped 3/3, conflicting time links 3/3, receipt-time safeguard 1/1 and duplicate normalized keys 0/26. Reviewed extraction precision and recall both 24/24. Unordered assertions should not be presented as dated events.

All 2,284 reference occurrences including repeated uses passed provenance checks. Sampled entity checks 9/9 and role checks 6/6. Two-hop paths linked TX41 to Nera Vossel, S7 to Olin Veyro and L6 to Rilo Fanet via role claims. Paths show assertions subject to review. CASE001 node lookups in the other two cases returned 404.

## Security and operational limits

- Git ignores .env, .venv, .chroma and local SQLite files. Only .env.example was tracked among root environment files. No .env history entry or tracked match for typical Google/OpenAI key patterns surfaced. This limited scan cannot rule out all secrets.
- CORS is limited to the two local Vite origins. No API authentication or user-level authorization was evident. Case scoping protects queries from accidental mixing but does not restrict who can request another case. Keep the server on loopback. SQLite stores plaintext questions and records. Only synthetic excerpts were sent to Gemini.
- Starlette emitted a TestClient/httpx deprecation warning. Cold model initialization and live latency merit attention before a demo. No browser automation, network load testing, penetration testing or external case validation was performed.
- No application changes, commit, push or Phase 9 implementation were made in this audit.

- Stored audit result **conflicting_evidence** had validation status limited, 2 claim checks and 0 invalid citations.
- Stored audit result **answered** had validation status verified, 1 claim checks and 0 invalid citations.
- Stored audit result **insufficient_evidence** had validation status abstained, 0 claim checks and 0 invalid citations.

## Endpoint measurements

105 requests total. 100 returned HTTP 200 and five deliberate cross-case checks returned 404. The table groups successful requests for all 25 OpenAPI operations and one hidden alias. Elapsed milliseconds include application processing and TestClient overhead. Single observations and small samples are descriptive. Mixed calls include cold starts, cached projections and different search or analysis modes.

| Method | Path | HTTP | Calls | Min ms | Median ms | Max ms |
|---|---|---:|---:|---:|---:|---:|
| GET | /health | 200 | 1 | 68.5 | 68.50 | 68.5 |
| GET | /api/cases | 200 | 1 | 74.8 | 74.80 | 74.8 |
| GET | /api/cases/{case_id} | 200 | 3 | 31.9 | 51.50 | 136.6 |
| POST | /api/cases/{case_id}/ingest | 200 | 6 | 67.6 | 117.90 | 357.6 |
| GET | /api/cases/{case_id}/documents | 200 | 3 | 41.9 | 65.60 | 79.7 |
| GET | /api/cases/{case_id}/chunks | 200 | 6 | 33.1 | 48.25 | 201.5 |
| GET | /api/cases/{case_id}/ingestion-status | 200 | 3 | 30.4 | 47.90 | 68.0 |
| POST | /api/cases/{case_id}/timeline/generate | 200 | 6 | 39.6 | 133.40 | 234.5 |
| POST | /api/cases/{case_id}/graph/generate | 200 | 3 | 37.6 | 129.50 | 133.6 |
| GET | /api/cases/{case_id}/timeline | 200 | 3 | 62.0 | 154.90 | 170.7 |
| GET | /api/cases/{case_id}/graph | 200 | 6 | 63.8 | 160.25 | 465.3 |
| GET | /api/cases/{case_id}/graph/nodes/{node_id} | 200 | 3 | 87.5 | 127.80 | 171.6 |
| GET | /api/cases/{case_id}/graph/neighbors/{node_id} | 200 | 6 | 138.8 | 166.40 | 305.2 |
| GET | /api/cases/{case_id}/graph/path | 200 | 3 | 118.2 | 129.50 | 447.0 |
| POST | /api/cases/{case_id}/index | 200 | 3 | 1319.8 | 1344.70 | 29778.4 |
| GET | /api/cases/{case_id}/index-status | 200 | 3 | 46.6 | 87.10 | 109.0 |
| POST | /api/cases/{case_id}/search | 200 | 9 | 48.9 | 114.10 | 191.7 |
| GET | /api/llm/status | 200 | 1 | 16.9 | 16.90 | 16.9 |
| POST | /api/cases/{case_id}/ask | 200 | 3 | 2833.3 | 3560.40 | 6090.6 |
| GET | /api/cases/{case_id}/queries/{query_id}/validation | 200 | 3 | 46.7 | 50.00 | 57.7 |
| GET | /api/cases/{case_id}/queries/{query_id}/citations | 200 | 3 | 51.1 | 54.90 | 59.5 |
| POST | /api/cases/{case_id}/contradictions/analyze | 200 | 6 | 82.9 | 1532.20 | 3969.3 |
| GET | /api/cases/{case_id}/contradictions | 200 | 3 | 31.2 | 71.90 | 81.1 |
| GET | /api/cases/{case_id}/contradictions/{uid} | 200 | 6 | 20.2 | 45.55 | 290.4 |
| PATCH | /api/cases/{case_id}/contradictions/{uid}/review | 200 | 6 | 32.4 | 60.40 | 87.0 |
| GET | /api/cases/ | 200 | 1 | 105.6 | 105.60 | 105.6 |
