# Hybrid evidence retrieval

## Run on Windows

Use the root virtual environment. The commands below assume Phase 3 ingestion
has populated veritrace.sqlite3. On a fresh checkout first follow the README
ingestion instructions. Use one local process at a time with the persistent
Chroma directory. Stop the API before running the standalone benchmark.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

In a second PowerShell window, index and inspect each case.

```powershell
$api = "http://127.0.0.1:8000/api/cases"
foreach ($case in @("CASE001","CASE002","CASE003")) {
    Invoke-RestMethod -Method Post -Uri "$api/$case/index"
    Invoke-RestMethod -Uri "$api/$case/index-status"
}
$body = @{
    query = "What was the recorded amount for TX41?"
    mode = "hybrid"
    top_k = 5
    candidate_limit = 50
    rrf_k = 60
    diversity = 2
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$api/CASE001/search" -ContentType "application/json" -Body $body |
    ConvertTo-Json -Depth 10
```

The response is a ranked array. Every hit carries chunk, document and case IDs,
filename, original excerpt, source references, one-based rank and nullable
semantic_similarity, bm25_score and hybrid_score. Use references for citations.
An original excerpt joins cited segments with newlines. Scores measure
retrieval relevance only. They convey no probability of truth or wrongdoing.

## Index lifecycle

The only source is the selected case's SQLite chunks through the validated
Phase 3 store. After a source edit, ingest again and POST /index. Status
reports missing, stale or ready, counts and model name. Searching an empty or
outdated snapshot returns 409. Unknown cases return 404, failed model loads
return 503 and invalid queries or parameters return 422. Inspect ingestion
status separately for any source parse failures.

Sentence Transformers runs on CPU with normalized batches of 32. The default
sentence-transformers/all-MiniLM-L6-v2 produces 384 floats per vector. The
first load needs a cached model or access to Hugging Face. Set the process
environment variable VERITRACE_MODEL to a trusted Sentence Transformers model
name or local directory before starting Python to change models. The example
environment file is documentation only. No provider keys are required.

Local Chroma stores cosine vectors, IDs, search text and citation metadata
in .chroma/, separated by case and model name. Only changed signatures are
encoded. Stale IDs are deleted. Query embeddings are computed per request.
BM25 is rebuilt per case in memory when the signature map changes or on first
use after restart. Use a new model name or directory when changing weights.
Old model collections are retained. Store the local databases securely.

## Ranking

- semantic uses cosine similarity. The model can truncate long input to its
  token limit. Original full references remain available.
- bm25 uses rank-bm25 with case-folded tokens and components of compound
  identifiers, dates and amounts. Exact numeric and alphanumeric token
  matches are prioritized, then raw BM25 score. An empty match list is valid.
- hybrid combines independent lists by adding 1 / (rrf_k + rank) for each
  list containing a chunk. Rank starts at one. Equal chunk IDs count once
  per list. A soft per-document cap promotes source variety. Overflow chunks
  fill remaining slots. No stance or conflict prediction is performed.

top_k defaults to 5 (1 through 100). candidate_limit defaults to 50 (at least
top_k and at most 500). rrf_k defaults to 60 (1 through 1000). diversity
defaults to 2 (1 through 100). Set diversity at least as large as top_k to
disable promotion. Search is synchronous and scoped to one case. This small
demo reads the full case snapshot and serializes index and search operations.
Local use only. There is no authentication or distributed locking.

## Reproduce measurements

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_retrieval
$env:VERITRACE_REAL_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:VERITRACE_REAL_TESTS
```

Without the test flag, routine tests skip two real CPU model tests. The
benchmark indexes the supplied evidence before reading any evaluation data.
Only scripts/evaluate_retrieval.py reads the questions and pair labels for
scoring. Reports are evaluation/retrieval.json and evaluation/retrieval.md.
No labels or evaluation files are passed to the indexing engine.

A relevant chunk contains the labeled document, location and original
excerpt. Duplicate references to a chunk count once. Macro-average precision
uses five slots even for short result lists. Recall divides retrieved relevant
chunks by all labeled relevant chunks. MRR uses the first relevant rank over
the whole case with zero for a miss. Both@k requires every cited premise from
both sides of the labeled conflict. Queries requesting abstention are excluded
from these metrics. Their hit count is reported separately. Mean latency covers
60 warm engine calls per mode including SQLite and Chroma access, excluding
HTTP transport, model startup and indexing. Each mode requests the full case
ranking for MRR. This is a small synthetic benchmark with incomplete relevance
labels, no held-out performance claim and no answer or abstention evaluation.
