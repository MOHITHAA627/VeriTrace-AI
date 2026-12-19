# Validation, sufficiency and abstention

## Run

Use the Phase 3 ingested database, Phase 4 indexes and a configured Phase 5
provider. Run Phase 6 analysis first to include the saved hybrid findings.
The existing root virtual environment and .env options are sufficient.
Start the API with the following command in the repository root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

In another PowerShell terminal use the following example. The POST can send
fictional evidence to your selected provider up to twice. Check your budget.

```powershell
$api = "http://127.0.0.1:8000/api"
Invoke-RestMethod "$api/llm/status"
$url = "$api/cases/CASE001"
$body = @{question="What amount was recorded for transaction TX41?"; top_k=8; retrieval_mode="hybrid"} | ConvertTo-Json
$result = Invoke-RestMethod -Uri "$url/ask" -Method Post -Body $body -ContentType "application/json"
$result | ConvertTo-Json -Depth 14
$id = $result.query_id
Invoke-RestMethod "$url/queries/$id/validation" | ConvertTo-Json -Depth 14
Invoke-RestMethod "$url/queries/$id/citations" | ConvertTo-Json -Depth 14
```

## Source and claim checks

1. The server binds each source ID to an excerpt selected through the
   case-specific retrieval or discrepancy follow-up path. It verifies the
   manifest document, filename, creation date, current SQLite chunk and raw
   SHA-256 digest of the authorized original. PDF page and extracted line,
   TXT line, CSV row and columns, JSON path, optional character offsets and
   attached event time must match. The excerpt comes from the ingested
   reference. Files are hashed, not parsed again on every question.
2. The provider supplies structured claims and local citation IDs. Invalid
   IDs or malformed drafts fail with HTTP 502 under the existing Phase 5
   contract. Changed or missing evidence fails with 409. Re-ingest and index
   the case before retrying. Never repair an invalid ID by silently guessing
   an alternative file. A final check verifies the citations against the
   complete set of offered excerpts, including any second request.
3. Split compound claims at sentence and selected clause boundaries. Check
   scope, entity and attribute alignment, timestamp, numeric values, polarity,
   uncertainty and qualification. For explicit quantities use Phase 6
   comparison logic. Exact matches and constrained restatements can pass
   directly. Remaining candidates use the local NLI checkpoint with evidence
   as premise and claim as hypothesis. Strong entailment or contradiction
   uses a 0.90 heuristic. Missing NLI leaves unresolved claims uncertain.
   Hypotheses and recommendations do not qualify as verified facts.
4. Each claim_validations item records claim_id, claim_text, associated_citations,
   support_status, supporting_evidence, conflicting_evidence, validation_method,
   explanation and kind. Evidence links use query-local citation IDs. The
   outcomes are supported, partially_supported, contradicted, unsupported and
   uncertain. Only supported generator claims enter the answer. Diagnostic
   claim_text can contain rejected statements. Never display it as a verified
   finding. Conflict excerpts shown by the server come from verified records.

## Decisions

The evidence_sufficiency object describes question coverage, unresolved
attributes, supported claims, distinct documents after wording deduplication
and source disagreement. A document count is an upper bound on independent
support. Repeated language is discounted, and no score is interpreted as a
probability. Relevant source disagreements are preserved for human review.
The compatible API fields include validation_status, valid_citations,
invalid_citations, abstention_reason, unresolved_claims, contradiction_warnings,
validation_time_ms and regeneration_attempts.

- answered requires retained factual support.
- partially_answered retains supported statements when the provider marks
  the answer incomplete or some recognized attributes or claims are missing.
- conflicting_evidence surfaces the competing sources for a relevant event.
  The conflict does not prove wrongdoing. For ambiguous prompts inspect
  warnings separately and ask for a specific event.
- insufficient_evidence returns the fixed abstention if there is no retained
  claim, no usable context or a blocked request.

The service can expand retrieval once to at most 24 candidates. It adds
only previously unseen eligible references within the context budget. New
evidence must match a missing attribute or support a rejected claim before
one regeneration is allowed. Validate that response again and retain supported
claims from both attempts. No subsequent generation is allowed. Provider or
schema failures return errors. There is no fallback fabricated answer.

## Audit and boundaries

The answer_validation table extends query_audit by query_id and case_id in
one SQLite transaction. It records a UTC validation timestamp, report, source
locations, provider/model and configuration limits. query_audit keeps the
question, chunk IDs, outcome, cited IDs and duration. The GET routes require
the selected case and a 32-character hexadecimal query ID. A record outside
the case returns 404. Stored validated sources are rechecked on read.
Older queries lack validation records. Rejected requests may have only a
sanitized error code. Configuration and HTTP input errors can occur before
audit creation. Validation timing covers claim checks and follow-up work,
excluding provider generation and some source-integrity and audit overhead.

This plaintext local database is neither access-controlled nor tamper-evident.
It may contain fictional questions, excerpts and rejected claims. Keep it
private. Only use fictional data and never submit credentials. The API offers
no arbitrary source-file path or raw prompt access. Treat generated output
and evidence as untrusted. Injection filtering and claim splitting are
heuristic. Exact quotations can still be irrelevant. Alias joins, paraphrases,
arithmetic and implicit dates can trigger false abstentions. This prototype
cannot establish completeness, authorship or authenticity.

## Offline evaluation

Stop the API before accessing the persistent vector directory separately.
No provider credentials are required for these commands.

```powershell
$env:HF_HUB_OFFLINE="1"
$env:VERITRACE_REAL_TESTS="1"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.evaluate_validation
```

The evaluator uses real retrieval and a temporary SQLite copy. It replays
three stage configurations with the same lexical quotation mock. These
simulate the earlier stages in today's code and are not historical live
provider runs. Stage 5 resolves basic citations, stage 6 adds discrepancy
follow-up, stage 7 adds validation and repair. Only question and case are
provided to inference. Gold answers and labels are read offline for grading.
The development set contains 60 questions including 12 unsupported questions.
The checks were refined on this set. There is no independent holdout.

- answer_proxy requires all gold references and normalized expected answer
  containment, or complete references plus conflict status for conflict
  prompts. Unsupported prompts require abstention. This is a strict proxy.
- citation_validity divides verified emitted citations by emitted citations.
  claim_coverage measures attributable lines in this extractive reader.
  support_precision measures exact copied source text among evaluated lines.
  unsupported_rate is the complement. A quotation mock makes these metrics
  easy by construction, even for irrelevant quotes.
- correct_abstention uses the 12 unsupported prompts. incorrect_abstention
  uses the 48 answerable prompts. conflict_quality uses the twelve dispute
  prompts and requires all gold sources and conflict status. partial_complete
  measures reference completeness for partial answers only. Null means
  no applicable answers.
- Mean milliseconds use the per-question engine timer including local search
  and follow-up, excluding HTTP and final audit writes. Execution order,
  caches and concurrent load affect comparisons.

[Automatic summary](../evaluation/validation.md) and [per-query JSON](../evaluation/validation.json)
are separate from the [manual sample review](../evaluation/validation_review.md).
For a real provider evaluation, obtain cost approval before sending questions.
There is no live accuracy or provider-latency estimate here.
