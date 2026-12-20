# Evaluation on the fictional demonstration cases

All evidence in these benchmarks is synthetic. The figures below distinguish the [Phase 1–8 offline measurements](phase_1_to_8_verification.md) from the final Chrome walkthrough. The offline benchmarks were not rerun to select better scores in Phase 10. These cases were used during development and cannot estimate production accuracy.

## Corpus

| Case | Documents | Chunks | Findings | Normalized times | Unordered records | Graph nodes | Edges |
|---|---:|---:|---:|---:|---:|---:|---:|
| CASE001 Financial transactions | 10 | 24 | 10 | 9 | 22 | 113 | 300 |
| CASE002 System access | 10 | 24 | 11 | 8 | 23 | 108 | 285 |
| CASE003 Inventory | 10 | 24 | 11 | 9 | 22 | 111 | 297 |
| Total | 30 | 72 | 32 | 26 | 67 | 332 | 882 |

There are six PDFs, twelve TXT records, six CSV files and six JSON evidence logs. The three manifests are separate. The benchmark has 15 single-document, 12 multi-document, 12 contradiction, nine timeline and 12 unanswerable questions. The validator accepted all 30 documents, 60 labeled groups and 60 questions in the final run.

## Retrieval

The benchmark covers 60 questions. For the 48 answerable ones, a chunk is relevant when it contains the labeled excerpt at the specified document location. Recall@k measures the fraction of expected chunks retrieved in the first k ranks. MRR averages the reciprocal rank of the first relevant result. Mean warm search latency includes all 60 queries and excludes model startup, generation and HTTP transport.

| Method | Recall@3 | Recall@5 | Recall@10 | MRR | Mean ms | Both sides @10 |
|---|---:|---:|---:|---:|---:|---:|
| MiniLM semantic | 70.5% | 84.2% | 93.1% | 0.766 | 133.83 | 9/12 |
| BM25 | 69.3% | 78.8% | 89.9% | 0.731 | 87.06 | 11/12 |
| Hybrid RRF | 74.1% | 87.8% | 96.2% | 0.780 | 110.37 | 11/12 |

Hybrid had the highest recall and MRR. BM25 had the shortest mean search time. Hybrid recovered complete competing evidence for 8/12 conflict questions at rank five. Every method returned some results for all 12 unsupported questions. A hit alone cannot justify an answer.

## Contradiction classification

The set has 60 labeled groups, with 30 positives and 30 controls. Non-flags include uncertain outcomes. Times per group exclude extraction and model loading. Hybrid timing combines shared batched inference and comparison costs.

| Method | TP | FP | TN | FN | Precision | Recall | F1 | Mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| DeBERTa NLI | 22 | 13 | 17 | 8 | 62.86% | 73.33% | 67.69% | 217.719 |
| Rules | 30 | 0 | 30 | 0 | 100% | 100% | 100% | 0.483 |
| Hybrid | 30 | 0 | 30 | 0 | 100% | 100% | 100% | 218.205 |

**Rules and hybrid achieved identical scores.** Each classified five controls as consistent and 25 as insufficient information. Perfect binary scores do not establish real-world forensic accuracy or an added accuracy benefit from NLI. The full application surfaced two additional, unjudged discrepancies about S7 printing and the planned L6 crate count. They need human review and are excluded from the labeled confusion matrices.

## Timeline and graph

Of 93 event-related records, 67 lack a normalized time. The reviewed samples matched 24/24 extracted log events for both precision and recall, 26/26 timestamps, 77/77 order comparisons, 3/3 equivalent-offset groups and 3/3 conflicting time links. No duplicate normalized keys appeared among the 26 timed records.

The prior checks matched 9/9 sampled entities, 6/6 sampled role checks and 2,284/2,284 provenance occurrences including repeats. Mean cached breadth-first traversal times were 115.514, 112.454 and 150.726 ms in case order. Small samples measure consistency with these fictional records. They cannot establish that any reported event occurred.

## Final Chrome demonstration

The UI submitted three CASE001 questions with hybrid retrieval and top_k 8. Gemini used gemini-3.5-flash-lite. All three application requests returned HTTP 200. The UI reports backend processing time including retrieval and validation. These values are single observations, not isolated Gemini latency or service-level guarantees.

| Question | Result | Phase 9 seconds | Phase 10 seconds |
|---|---|---:|---:|
| Recorded TX41 amount | Conflicting evidence, limited validation, two supported claims | 3.70 | 28.73 |
| Ledger alias | B17, verified, CSV row R3 | 1.80 | 2.82 |
| Callback phone number | Abstained, zero citations | 2.28 | 2.99 |

The first request followed a backend restart and ran while other verification work was underway. Its timing does not identify the cause of the delay. Both disputed citations opened the corresponding source excerpt. No full live-provider accuracy evaluation was attempted.

## Reproduction

Follow the [setup and case preparation instructions](../README.md). Use a separate working copy if you want to preserve existing results. These offline evaluators write report files under evaluation and may refresh local case data.

```powershell
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python.exe -m scripts.evaluate_retrieval
.\.venv\Scripts\python.exe -m scripts.evaluate_contradictions
.\.venv\Scripts\python.exe -m scripts.evaluate_investigation
```

The Phase 10 regression run enabled VERITRACE_REAL_TESTS=1. All 144 tests passed in 66.22 seconds with zero failures and zero skips. Optional tests used cached CPU models. Controlled provider tests do not count as live inference. Standalone TypeScript, the production build, pip check and top-level npm inspection passed. There is no frontend unit-test script. Browser observations are documented in the [final report](phase_10_final_report.md).
