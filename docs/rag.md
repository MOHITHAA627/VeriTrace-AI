# Phase 5 evidence assistant

## Configuration

Use Python 3.12 in the root .venv and install requirements.txt. Set process
environment variables or create a private .env at the repository root from
.env.example. Process values override the file. Only configure one provider.
Never put keys in the frontend, questions, evidence, source files or reports.

| Variable | Meaning |
| --- | --- |
| LLM_PROVIDER | openai or gemini |
| OPENAI_API_KEY, OPENAI_MODEL | Required for OpenAI |
| GEMINI_API_KEY, GEMINI_MODEL | Required for Gemini |
| LLM_TIMEOUT | Per SDK request timeout in seconds, integer 1 to 180, default 30 |
| LLM_MAX_OUTPUT_TOKENS | Integer 128 to 8192, default 1024 |

Select a model enabled for your project in the provider console. Use a model ID
that supports [OpenAI Responses structured outputs](https://platform.openai.com/docs/guides/structured-outputs)
or [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).
Choose a context window that can accommodate the evidence, system instructions,
schema and output budget. Reasoning tokens may consume the output budget.
There is no automatic failover or silent substitution. GET /api/llm/status only
checks local configuration. It does not verify access or spend tokens.

## API workflow

Start the server after the [ingestion](ingestion.md) and [indexing](retrieval.md)
steps. Run from the root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

In another terminal, check configuration and index status before calling a
provider. Each successful generation can incur charges and transmits the
question and selected fictional evidence to the configured external provider.

```powershell
$base = "http://127.0.0.1:8000/api"
Invoke-RestMethod "$base/llm/status"
Invoke-RestMethod "$base/cases/CASE001/index-status"
$body = @{
    question = "What amount was recorded for transaction TX41?"
    top_k = 8
    retrieval_mode = "hybrid"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/cases/CASE001/ask" -Body $body -ContentType "application/json" |
    ConvertTo-Json -Depth 10
```

POST /api/cases/{case_id}/ask accepts a question of 1 to 1000 characters,
top_k of 1 to 24 (default 8), and hybrid, bm25 or semantic retrieval.
The response includes query_id, case_id, question, answer, answer_status,
citations, evidence_excerpts, limitations, retrieval_mode, provider, model and
processing_time_ms. Status is answered, partially_answered, conflicting_evidence
or insufficient_evidence. Unsupported requests use the fixed abstention message.

Unknown cases return 404. Invalid requests return 422, stale or missing
indexes 409, rate limits 429, timeouts 504 and unavailable configuration or
authorization 503. Provider request, network and malformed output failures
return 502. Errors do not become evidence answers. SDK retries are disabled.

## Evidence and trust boundaries

1. Phase 4 searches the selected case's ingested snapshot. No evaluation
   question, answer key or label is read by the application.
2. The context builder checks case, document and filename against the manifest.
   It deduplicates source locations, preserves exact excerpts and optional
   offsets, and adds creation dates and event UTC metadata when present.
   A 20,000 UTF-8 byte ceiling applies to serialized question and sources.
   Oversized excerpts are skipped intact and omissions are reported. This
   conservative input budget is not a provider-specific tokenizer.
3. The system prompt separates evidence from instructions. Common injection
   patterns are filtered, no tools are granted, and sources are serialized
   as JSON. These measures reduce risk but cannot guarantee semantic safety.
4. The provider proposes claims, source IDs and controlled limitation codes.
   The server validates the structure, requires cited claims, rejects unknown
   IDs and builds all returned source metadata itself. Source IDs are local
   to a query. A valid citation proves an excerpt exists. It cannot establish
   that the prose follows from that excerpt. Review interpretations, attribution,
   omissions and conflicting accounts against the originals.
5. The local SQLite query_audit table records query ID, case ID, question,
   retrieved chunk IDs, status, cited IDs, provider, model, duration and UTC
   timestamp for configured runs, including failures. Configuration and
   request validation failures precede the audit. No raw provider payload
   or answer is stored there. Protect this plaintext database and use only
   fictional questions. Keep this unauthenticated development API on loopback.

## Offline and live evaluation

Stop the API before running a separate process against local Chroma.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_rag
$env:VERITRACE_REAL_TESTS = "1"
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python.exe -m pytest -q
```

The default evaluation performs real local retrieval and context preparation
for one example per category. It makes zero LLM calls. Null answer metrics
indicate no live answers. Routine tests mock both providers. The optional real
test flag enables local MiniLM and Chroma integration only.

With credentials and a confirmed budget, the following pilot sends at most
five requests. It stops at the first provider failure.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_rag --live pilot
```

Inspect evaluation/rag_pilot.json and provider billing before any larger run.
Only after explicit cost approval and a completed pilot may the operator use
--live full --approved-full-run for 60 additional requests. At the default
budget the pilot allows 5,120 output tokens and the full run allows 61,440.
Actual costs depend on input, schema overhead, reasoning, model and pricing.
The reports rag_pilot.json and rag_full.json are Git-ignored. They include
fictional answers and source excerpts. Live runs also create audit entries.

Automatic metrics include normalized exact text match on answerable prompts,
citation validity against the actual context, coverage of labeled citation
locations and excerpts, correct abstention decisions, unsupported-question
abstention rate and mean elapsed milliseconds. Exact match is a narrow proxy.
For manual review, compare each answer to the verified ground truth and cited
records. Mark review.semantically_correct and count unsupported factual
assertions in review.unsupported_assertions. Check every material claim and
require both sides of a dispute. Run the following after annotating the pilot to summarize
reviewed responses separately without making any provider calls.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_rag --review pilot
```

Use --review full for a reviewed full report. Do not interpret
unreviewed nulls as zeros or generalize the pilot to real investigations.

## Phase 7 updates to the generation and audit workflow

The current /ask route applies [claim validation and bounded repair](validation.md)
after the Phase 6 linked evidence step. A question can consume two generation
requests when new eligible evidence is found. A five-question live pilot can
therefore make up to ten generation calls and a full run up to 120. Review
provider costs and obtain explicit approval first. The earlier single-call
estimates above describe Phase 5 only. The new answer_validation audit stores
claim text and cited excerpts in addition to the earlier query metadata.
