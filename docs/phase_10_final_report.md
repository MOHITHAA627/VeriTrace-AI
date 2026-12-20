# Phase 10 final verification

**READY WITH DOCUMENTED LIMITATIONS** · HACKDAY 2.0 · FOR06 · 20 December 2026

The local demo worked through the standard Vite proxy and real FastAPI backend. No critical blocker surfaced. No application algorithm or original evidence was changed in Phase 10. The package is ready for owner review. No public deployment, staging, commit, push or event submission was performed.

## What was exercised

Headless Google Chrome driven by temporary Playwright Core tooling opened http://127.0.0.1:5173. Vite forwarded requests to FastAPI on 127.0.0.1:8000. The existing workspace SQLite and Chroma stores, cached local models and configured Gemini provider were used. These were real application requests. The three queries created local audit records.

| Area | Phase 10 result |
|---|---|
| Overview and cases | Health, provider status and case list returned 200. The selected case determined the displayed counts. CASE001/002/003 each showed 10 files, 24 indexed chunks and 31 timeline records. Findings were 10/11/11, graph nodes 113/108/111 and edges 300/285/297. |
| Isolation | All three evidence lists showed ten case-specific documents and zero foreign entries. Switching to CASE002 showed zero CASE001 replies. Switching back restored all three. |
| Assistant and explorer | Processing indicator visible. Both disputed citations opened the right highlighted excerpt. See the [captured live response](phase10-live.png). |
| Contradictions | The numerical filter showed the competing invoice statements and source links. The review action saved the original unreviewed state with HTTP 200. No new adjudication was introduced. The earlier isolated [Phase 9 check](phase_9_frontend_report.md) changed and restored a decision. The reference for CASE001-D05.txt opened line 9. |
| Timeline | CASE001 separated nine chronological events and 22 uncertain or undated assertions. Event navigation highlighted the underlying source. |
| Knowledge graph | The detail panel exposed a CASE001-D07.json source. The path from TX41 to Nera Vossel contained three nodes and two edges. Persisted edge references were also checked independently. |
| Validation and audit | A fresh session displayed an empty audit. In the live session, the three stored records showed two supported claims with limited overall validation, one verified claim and an abstention with zero citations. |
| Model performance | Both historical comparison charts rendered. Their data comes from the Phase 1–8 verification snapshot. |
| Browser reliability | All nine routes opened. No unexpected console or page errors were observed. A deliberately aborted case-list request produced the expected browser network error and visible Retry action. Retry recovered after removing the block. No horizontal overflow on the sampled 1440 px desktop views or 390 px overview. |

The checks covered core controls and links. No exhaustive device, keyboard, permission, load or long-timeout testing was performed. Phase 9 separately checked a delayed response during a case change.

## Live walkthrough

Model: gemini-3.5-flash-lite. Hybrid retrieval, top_k 8. Times are application processing times from the UI. All three POST /api/cases/CASE001/ask requests returned 200. The assistant generated responses from evidence and ran the existing validators.

| Question | Observed result | Time |
|---|---|---:|
| What was the recorded amount for transaction TX41? | Conflicting evidence. CASE001-D01.pdf page 1 line 6 showed 8,400 LCR. CASE001-D03.csv row R1 showed 8,750 LCR. The derived difference was 350 LCR. | 28.73 s |
| Which alias does the ledger list for TX41? | B17, CASE001-D03.csv row R3, verified | 2.82 s |
| What was the callback recipient's phone number? | Insufficient evidence. No number or source was invented. | 2.99 s |

The first question was measured after starting the backend. Allow time for model initialization and network variability. The [demo script](demo_script.md) includes a retrieval warm-up. The earlier [verification](phase_1_to_8_verification.md) measured all 25 API operations. This run focused on the browser workflow.

## Automated checks

| Check | Result |
|---|---|
| VERITRACE_REAL_TESTS=1, HF_HUB_OFFLINE=1, python -m pytest -q -rs --tb=short | 144 passed, zero failed, zero skipped, 66.22 s |
| Optional model tests | Real MiniLM and DeBERTa checks enabled. Controlled generator tests were separate from the browser run. |
| scripts/validate.py | 30 documents, 60 labeled groups, 60 questions |
| pip check and npm ls --depth=0 | No broken Python requirements or top-level npm dependency errors |
| Standalone tsc --noEmit | Exit 0 |
| npm.cmd --prefix frontend run build | TypeScript and Vite 7.3.8 passed. 2,864 modules transformed. Vite build 15.78 s. Main JS 265.83 kB, 84.05 kB compressed. |
| Existing frontend tests | No test script defined. Chrome verification was performed separately. |

## Integrity and security

- Read-only checks matched all 30 file digests with the stored SHA-256 values. An isolated copy of the generator reproduced the 30 evidence files, three manifests, pairs and questions byte for byte. All 33 synthetic dataset files were already tracked. No original evidence edits occurred.
- Across the 72 chunks, the audit found zero missing source lists or mismatches in 1,306 edge references, 823 node references, 155 timeline references and 70 finding references. Checks included case ID, document ID, chunk ID, hash, location and exact excerpt. References can repeat.
- The provider fields in .env.example are blank. Git ignores .env, .venv, node_modules, dist, SQLite, Chroma, local model folders and Python caches. No .env commit appeared in local reachable history.
- A targeted scan compared configured credential values and common Google, OpenAI, GitHub, Hugging Face and private-key patterns against repository files, five production artifacts and reachable Git objects including 122 blobs. No matches were detected. This does not cover inaccessible remote history or guarantee absence of every secret format.
- All supplied evidence is labeled fictional and matched the synthetic generator. No confidential evidence or real personal records were identified in the demonstration data. Git authorship metadata is separate from the evidence corpus.
- Never use real evidence or expose the API publicly. There is no production authentication, authorization or protected audit vault. Provider requests can send synthetic question and excerpt content outside the machine.

## Stabilization and changes

No critical functional issue required a code change. Updated README.md and clarified .env.example, including the process-only MiniLM override. Created architecture.md, evaluation.md, demo_script.md, submission_checklist.md and this report in docs, plus phase10-live.png. The frontend work, Gemini error handling, regression test, Phase 9 screenshots and previous reports were already in the working tree. The final file list below includes those pending changes.

Known limits include variable Gemini access and latency, no OCR for image-only PDFs, session-only browser history, limited page sizes, and synthetic benchmarks that cannot establish real-world forensic performance. Two additional findings remain outside the labeled positives. See [evaluation](evaluation.md).

## Local startup

For a new checkout complete [Windows setup](../README.md) and cache the models first. If the verification servers are still running, use their browser links directly.

In PowerShell at the repository root, start FastAPI in terminal 1.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Start Vite in terminal 2 from the same directory.

```powershell
npm.cmd --prefix frontend run dev
```

Open [VeriTrace AI](http://127.0.0.1:5173) and [FastAPI Swagger UI](http://127.0.0.1:8000/docs). Vite proxies `/health` and `/api` to port 8000. Stop each server with Ctrl+C.

## GitHub handoff

Current branch `main` tracks `origin/main`. The configured remote is [MOHITHAA627/VeriTrace-AI](https://github.com/MOHITHAA627/VeriTrace-AI). No remote write was performed. The pending release includes nine modified tracked files and 21 new files. The older tracked filename beginning `ets and evidence ingestion` contains an accidental-looking terminal diff-stat capture. It was left intact and is outside the proposed changes.

**Only after owner approval**, inspect the status and stage these exact 30 paths from the root in PowerShell.

```powershell
git status --short --branch
git diff --stat
git remote -v
$files = @(
    '.env.example'
    'README.md'
    'backend/llm.py'
    'backend/test_rag.py'
    'frontend/index.html'
    'frontend/package.json'
    'frontend/package-lock.json'
    'frontend/vite.config.ts'
    'frontend/src/main.tsx'
    'frontend/src/api.ts'
    'frontend/src/ui.tsx'
    'frontend/src/Assistant.tsx'
    'frontend/src/Dashboard.tsx'
    'frontend/src/Graph.tsx'
    'frontend/src/Performance.tsx'
    'frontend/src/Records.tsx'
    'frontend/src/style.css'
    'docs/phase_1_to_8_verification.md'
    'docs/phase_9_frontend_report.md'
    'docs/architecture.md'
    'docs/evaluation.md'
    'docs/demo_script.md'
    'docs/submission_checklist.md'
    'docs/phase_10_final_report.md'
    'docs/phase9-assistant.png'
    'docs/phase9-findings.png'
    'docs/phase9-graph.png'
    'docs/phase9-overview.png'
    'docs/phase9-performance.png'
    'docs/phase10-live.png'
)
git add -- $files
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
```

Review the staged diff, check for unrelated changes and confirm that .env and runtime artifacts are absent. If satisfied, use the following commands.

```powershell
git commit -m "Complete VeriTrace AI investigation workspace, Gemini diagnostics and hackathon verification"
git push origin main
```

Verify the GitHub revision and asset links, then complete any organizer-requested fields and submit through the actual event channel. Follow the [submission checklist](submission_checklist.md).
