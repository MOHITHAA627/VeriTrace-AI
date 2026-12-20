# VeriTrace AI

**Ask a question. Inspect the evidence. See where the records disagree.**

HACKDAY 2.0 · FOR06 – ForensicQuery · Contradiction intelligence inspired by FOR07

An investigator searching transaction logs, witness statements and reports may find two different amounts for the same payment. A single numerical answer could hide that disagreement. VeriTrace AI retrieves both accounts, checks claims against source excerpts and gives investigators a way to review each discrepancy.

![VeriTrace AI investigation overview](docs/phase9-overview.png)

[Four-minute demo](docs/demo_script.md) · [Architecture](docs/architecture.md) · [Evaluation](docs/evaluation.md) · [Submission checklist](docs/submission_checklist.md)

## What the investigator can do

- Switch between three fictional cases and inspect file metadata, SHA-256 digests, extracted chunks and precise source locations.
- Search by exact text or hybrid rank. Ask questions and open the cited page and line, row or JSON path in Evidence Explorer.
- Compare conflicting statements side by side, inspect the detection method and record a review decision.
- Separate normalized UTC events from undated assertions and trace connections through an interactive knowledge graph.
- Inspect claim checks, abstentions and validated references for questions asked during the session. View historical synthetic benchmarks separately from case metrics.

**Local synthetic prototype only.** There is no authentication or production authorization. Use loopback, fictional evidence and a private backend key. The selected cloud provider receives the question and retrieved excerpts. Local records include plaintext evidence, questions and review notes. A discrepancy does not establish guilt or intent.

## Architecture and workflow

```mermaid
flowchart LR
  UI[React and TypeScript] --> API[FastAPI]
  Files[Case manifest and evidence] --> Parse[Parse and hash]
  Parse --> DB[(SQLite)]
  DB --> BM[BM25]
  DB --> V[MiniLM and ChromaDB]
  BM --> R[Reciprocal rank fusion]
  V --> R
  API --> R
  DB --> D[Rules and optional DeBERTa NLI]
  R --> L[Gemini or OpenAI]
  D --> C[Claim and citation checks]
  L --> C
  C --> A[Answer, conflict or abstention]
  D --> G[Timeline and NetworkX graph]
  A --> UI
  G --> UI
```

| Layer | Implementation |
|---|---|
| Interface | React 19, TypeScript, Vite, CSS, Lucide, Recharts, Cytoscape.js |
| API and storage | Python 3.12, FastAPI, Pydantic, SQLite, persistent ChromaDB |
| Evidence | PyMuPDF and Python text, CSV and JSON parsers |
| Retrieval | all-MiniLM-L6-v2 CPU embeddings, BM25 keyword ranks and reciprocal rank fusion |
| Reasoning | Gemini structured answers, optional OpenAI adapter, deterministic comparisons and bidirectional nli-deberta-v3-xsmall classification |
| Investigation | Claim checks, review history, temporal normalization and directed NetworkX multigraph |

## Setup on Windows

The tested environment uses Python 3.12, Node.js 22 and npm 10. Install Git and use PowerShell from the repository root. A fresh installation needs internet access and space for the local model caches.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the root `.env` privately. Choose a provider and model enabled for your account. The verified configuration uses the following fields. Fill the blank key locally.

```dotenv
LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=
LLM_TIMEOUT=30
LLM_MAX_OUTPUT_TOKENS=1024
```

For OpenAI, set `LLM_PROVIDER=openai`, `OPENAI_API_KEY` and `OPENAI_MODEL` with structured output support. Process settings override the provider file. Keep keys out of Vite variables. The optional `VITE_API_BASE_URL` contains only a trusted local API origin. The provider status route checks configuration. Generation tests actual access.

### Cache the local models

Use the default model names for the supplied indexes. Run these commands once with Hugging Face access before enabling offline tests.

```powershell
Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', device='cpu')"
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('cross-encoder/nli-deberta-v3-xsmall', allow_patterns=['*.json','model.safetensors','spm.model'], max_workers=1)"
```

MiniLM also attempts a download during initial indexing. The NLI loader requires a local cache and can fall back to rules with a warning. See [retrieval](docs/retrieval.md) for the process override `VERITRACE_MODEL` and [contradictions](docs/contradictions.md) for `NLI_MODEL`.

## Start the application

In PowerShell at the repository root, start FastAPI in terminal 1.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Start Vite in terminal 2 from the same directory.

```powershell
npm.cmd --prefix frontend run dev
```

Open [VeriTrace AI](http://127.0.0.1:5173) and [FastAPI Swagger UI](http://127.0.0.1:8000/docs). Vite proxies `/health` and `/api` to port 8000. Stop each server with Ctrl+C.

### Prepare each case

The repository includes original synthetic files. SQLite and ChromaDB are generated locally. On first use select **Investigation Cases → Ingest → Index** for each case. Wait for Indexed, then choose **Contradiction Intelligence → Analyze case**. Generate the timeline or graph to refresh both. Alternatively use a third PowerShell terminal.

```powershell
$api = 'http://127.0.0.1:8000'
Invoke-RestMethod "$api/health"
Invoke-RestMethod "$api/api/llm/status"
foreach ($id in 'CASE001','CASE002','CASE003') {
    $caseUrl = "$api/api/cases/$id"
    Invoke-RestMethod -Method Post "$caseUrl/ingest"
    Invoke-RestMethod -Method Post "$caseUrl/index"
    Invoke-RestMethod -Method Post "$caseUrl/contradictions/analyze?mode=hybrid"
    Invoke-RestMethod -Method Post "$caseUrl/timeline/generate"
    Invoke-RestMethod "$caseUrl/index-status"
}
```

Inspect returned warnings and detection mode. Ingestion and indexing can be repeated. Keep evaluation artifacts outside the evidence directories.

## Try CASE001

Select **AI Forensic Assistant**, choose each suggestion and press **Ask**. A request can use cloud quota.

| Question | What to inspect |
|---|---|
| What was the recorded amount for transaction TX41? | The PDF records 8,400 LCR and CSV row R1 records 8,750 LCR. Click each citation to compare the 350 LCR discrepancy. |
| Which alias does the ledger list for TX41? | B17 in CSV row R3 |
| What was the callback recipient's phone number? | Insufficient evidence, with no invented number |

![Live CASE001 result](docs/phase10-live.png)

## Synthetic dataset and measured results

The fictional cases cover suspicious financial transactions, unauthorized system access and inventory discrepancies. Each contains two PDFs, four text records, two CSV files and two JSON logs. The 30 documents produced 72 chunks, 32 discrepancy findings, 93 timeline records, 332 graph nodes and 882 relationships. Only 26 timeline records have normalized times.

The retrieval benchmark includes 60 questions. Hybrid Recall@10 on the 48 answerable questions was **96.2%** and MRR was **0.780**. On 60 labeled contradiction groups, standalone DeBERTa F1 was 67.69%. Rules and hybrid tied at 100% F1, counting abstentions as non-flags. These are synthetic development results. [Evaluation details](docs/evaluation.md) explain the controls, false positives and limitations.

## Repository

```text
backend/                  FastAPI, parsers, retrieval, validation, graph and tests
frontend/src/             React pages, API client, shared UI and CSS
datasets/synthetic/       Three manifests and evidence directories
evaluation/               Labels, questions and benchmark artifacts
scripts/                  Dataset validation and offline evaluators
docs/                     Technical guides, screenshots and verification reports
requirements.txt          Backend dependencies
.env.example              Safe configuration template
```

## Verification

After caching both models, use the root environment. The real-model flag enables five optional checks. Hugging Face offline mode only controls local model loading.

```powershell
.\.venv\Scripts\python.exe scripts/validate.py
.\.venv\Scripts\python.exe -m pip check
$env:VERITRACE_REAL_TESTS = '1'
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -q -rs
npm.cmd --prefix frontend ls --depth=0
npm.cmd --prefix frontend run build
```

The build runs TypeScript and Vite. There is no frontend unit-test script. See the [final report](docs/phase_10_final_report.md) for Chrome tests and the 144-test backend run. To rerun benchmarks after case preparation, use the [evaluation instructions](docs/evaluation.md).

## Limits and future work

- Text-bearing PDFs only. Scanned pages need OCR. The explorer shows extracted excerpts. A hash verifies content consistency, not authenticity.
- Retrieval can miss evidence. Dates, aliases and units can be ambiguous. Reviewers must resolve competing claims. Unsupported queries can still return search hits.
- Session history resets on reload. Some lists request up to 100 records. The demo assumes a trusted local operator.
- Before wider use, add authorization, protected storage, maintained browser tests, pagination and independent evaluation on appropriately governed data.
