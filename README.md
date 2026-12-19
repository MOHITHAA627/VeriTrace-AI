# VeriTrace AI

HACKDAY 2.0 | FOR06 - ForensicQuery

This foundation includes a FastAPI health endpoint and a React status page.
Use fictional data only. The local ingestion API processes fictional cases without API keys.

## First setup on Windows

Run from the repository root in PowerShell with Python 3.12 and Node 22.17.1.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
```

## Development

Start the API in one PowerShell terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Start the frontend in another terminal from the same root.

```powershell
npm.cmd --prefix frontend run dev
```

Open http://127.0.0.1:5173 and check for "Backend: Connected".
Vite proxies GET /health to http://127.0.0.1:8000/health during development.
Refresh the page after restarting the API. For deployment, route /health to the API.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend
npm.cmd --prefix frontend run build
```

## Secrets

Keep .env.example blank. Store future secrets only in ignored local .env files
or server environment variables. Never put secrets in frontend code or VITE_
variables. Review staged files before committing. This phase reads no keys.

## Phase 2 synthetic benchmark

CASE001 covers suspicious transactions, CASE002 suspected unauthorized access
and CASE003 inventory discrepancies. Each fictional case has 10 documents
(2 PDF, 4 TXT, 2 CSV, 2 JSON). Across the 30 documents there are 30 labeled
conflicts, 27 compatible groups and 3 ambiguous groups. The 60 questions cover
15 factual, 12 multi-document, 12 conflict, 9 timeline and 12 abstention tests.

After first setup, rebuild and verify from the root with PowerShell.

```powershell
.\.venv\Scripts\python.exe scripts/generate.py
.\.venv\Scripts\python.exe scripts/validate.py
.\.venv\Scripts\python.exe -m pytest -q backend evaluation
```

Generation is deterministic and replaces generated files. Only the selected
case's datasets/synthetic/<case>/evidence/ folder is eligible for future
indexing. Keep evaluation/ private from retrieval. See [dataset documentation](docs/dataset.md)
for schemas, limitations and scoring. A discrepancy alone proves no wrongdoing.

## Phase 3 evidence ingestion

Install requirements in the existing root virtual environment and start the
backend as above. In a second PowerShell terminal run the following commands.

```powershell
$base = "http://127.0.0.1:8000/api/cases"
Invoke-RestMethod -Uri $base
foreach ($case in @("CASE001", "CASE002", "CASE003")) {
    Invoke-RestMethod -Method Post -Uri "$base/$case/ingest"
}
Invoke-RestMethod -Uri "$base/CASE001/ingestion-status"
Invoke-RestMethod -Uri "$base/CASE001/documents?limit=10"
Invoke-RestMethod -Uri "$base/CASE001/chunks?limit=5&offset=0"
.\.venv\Scripts\python.exe -m pytest -q
```

The supplied cases produce 30 documents and 72 chunks in the ignored local
veritrace.sqlite3 database. Re-ingest after source changes. Scanned PDFs
require separate OCR. See [ingestion documentation](docs/ingestion.md) for
API behavior, schemas, integrity semantics, citation conventions and limits.

## Phase 4 hybrid retrieval

Install requirements, ingest each case, then POST /api/cases/{case_id}/index.
Search via POST /api/cases/{case_id}/search with a JSON query, mode (semantic,
bm25, or hybrid) and top_k. GET /api/cases/{case_id}/index-status checks
freshness against SQLite. Index again after ingestion changes. Local Chroma
data is Git-ignored. MiniLM runs on CPU and requires an initial model download.
No API key is needed.

See [retrieval setup and commands](docs/retrieval.md) for examples, evaluation
and full inference tests. Run the offline benchmark from the repository root.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_retrieval
```

Outputs include a [performance comparison](evaluation/retrieval.md) and
[per-query JSON](evaluation/retrieval.json). Retrieval scores measure relevance.

## Phase 5 evidence-grounded assistant

Install requirements in the root .venv, configure one provider in the process
environment or a private root .env and follow [RAG setup](docs/rag.md).
Use LLM_PROVIDER=openai or LLM_PROVIDER=gemini with the corresponding API key
and account-accessible model ID. The existing local retrieval API works without
an LLM configuration.

Check GET /api/llm/status before calling POST /api/cases/{case_id}/ask.
Asking sends fictional evidence to the selected provider and can incur charges.
The default evaluation is local only.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_rag
```

## Phase 6 cross-document discrepancies

[Model setup, API examples and human review](docs/contradictions.md) describe
how to analyze each ingested case with local rules and optional three-way NLI.
POST /api/cases/{case_id}/contradictions/analyze runs hybrid analysis by default.
GET /api/cases/{case_id}/contradictions lists review items. The assistant
can retrieve linked source excerpts outside its initial search results.

The supplied evidence produced 115 facts including six derived relationships,
32 possible discrepancies and 30 event/property clusters. These are review
leads. The offline benchmark reported 25 unresolved controls for both rules
and hybrid. See the [comparison](evaluation/contradictions.md) and
[per-group results](evaluation/contradictions.json).

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_contradictions
```

## Phase 7 verified answers

The existing ask route now validates original source versions, checks
individual claims, and can make one additional provider call after targeted
retrieval. See [validation setup, API examples and limitations](docs/validation.md).
Use the returned query_id with the validation and citations GET routes.

The [offline comparison](evaluation/validation.md) uses an extractive mock.
Read the [manual sample review](evaluation/validation_review.md) alongside
the [machine-readable results](evaluation/validation.json). Reproduce it
with the local indexes and the server stopped.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_validation
```

## Phase 8 investigation timeline and evidence graph

Run the API after ingestion. Both projections use the existing local facts,
source references and review states. Generating either projection also
updates the other. No live LLM is required for graph and timeline browsing.

```powershell
$case = "http://127.0.0.1:8000/api/cases/CASE001"
Invoke-RestMethod -Method Post "$case/timeline/generate"
Invoke-RestMethod "$case/timeline?timing=normalized"
Invoke-RestMethod "$case/graph?node_type=Transaction"
.\.venv\Scripts\python.exe -m scripts.evaluate_investigation
```

See [time handling and filters](docs/timeline.md),
[NetworkX traversal and Cytoscape elements](docs/knowledge_graph.md) and
[offline evaluation](evaluation/investigation.md). The supplied cases have
93 event-related records including 26 normalized timeline points. Unordered
assertions are preserved separately from dated events. Graph connections and
conflicting accounts require human review.
