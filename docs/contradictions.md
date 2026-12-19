# Cross-document discrepancy review

This local demo compares fictional records. A discrepancy is a lead for
human review. It cannot establish truth, intent, identity of an operator or guilt.

## Setup on Windows

Use the existing root .venv. Install requirements.txt and complete ingestion.
Search indexing is required for /ask but not for standalone discrepancy analysis.
No new ML runtime is needed. Phase 6 uses the installed CPU PyTorch, Transformers
and Hugging Face Hub. The default cross-encoder/nli-deberta-v3-xsmall has about
283 MB of safetensors weights. Only the tokenizer, configuration and safetensors
are needed. On a fresh machine, download the model once with network access.

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; print(snapshot_download('cross-encoder/nli-deberta-v3-xsmall',allow_patterns=['*.json','model.safetensors','spm.model'],max_workers=1))"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

NLI_MODEL can be a locally cached Hub ID or trusted local model directory.
The default snapshot tested was a150876415327c80daeff35ca6f68f5ed8cf5c24.
The loader reads id2label from the checkpoint and requires explicit contradiction,
entailment and neutral labels. Unknown mappings fail closed. Runtime inference
is local only. A missing or unusable checkpoint produces a visible warning,
rules_only mode and null NLI fields. Fix the cache and POST analyze again.

## API

In a second PowerShell terminal run the following commands.

```powershell
$base = "http://127.0.0.1:8000/api/cases/CASE001"
$root = "$base/contradictions"
Invoke-RestMethod -Method Post -Uri "$root/analyze?mode=hybrid"
$page = Invoke-RestMethod -Uri "${root}?contradiction_type=numerical&limit=5&offset=0"
$id = $page.items[0].contradiction_id
Invoke-RestMethod -Uri "$root/$id" | ConvertTo-Json -Depth 12
```

Replace the case in the base URL to inspect other cases. POST /analyze accepts
mode=hybrid or rules_only. The default use_llm=false makes no external calls.
Explicit use_llm=true enables Phase 5 structured span extraction for unmatched
narrative lines, up to 12 lines per call. This sends selected fictional text
to the configured provider and can incur charges. The server checks that the
extracted spans occur in the original line and treats them as uncertain.
Failures are explicit. The citation source remains the original stored excerpt.

GET the collection with optional contradiction_type, review_status, document_id,
limit and offset filters. GET /{id} returns the full finding. PATCH /{id}/review
persists one current status and notes without modifying evidence. The next
example changes a review, so use it only after inspecting the records.

```powershell
$review = @{review_status="requires_further_investigation"; notes="Verify the original records."} | ConvertTo-Json
Invoke-RestMethod -Method Patch -Uri "$root/$id/review" -ContentType "application/json" -Body $review
```

Allowed review states are unreviewed, confirmed_discrepancy, false_positive,
explained_discrepancy and requires_further_investigation. Inspect the dates,
roles, units, record revisions and alternative explanations first. Even a
confirmed discrepancy means the accounts differ. The cause remains open.
False positives and explained items stay visible for review and are excluded
from new automatic warnings. Review notes are never sent to the generator.
There is no user authentication or append-only history. Run on loopback only.

## Extraction and alignment

- SQLite analysis stores the case version and mode. facts and contradictions
  hold case-scoped structured JSON. discrepancy_reviews stores notes by case and
  deterministic finding ID. extraction_cache avoids repeated assisted calls for
  the same unresolved inputs and provider/model. Re-ingest edited files first.
  The next read, analysis or assistant query checks the chunk snapshot, dates
  and hashes. Changed versions replace stale findings. Repeated unchanged runs
  reuse the snapshot. Old reviews are retained but only matching IDs apply.
- Each fact carries fact_id, case_id, document_id, chunk_id, subject, predicate,
  object, event_id, optional UTC timestamp, location, decimal quantity and unit,
  original_claim, source, polarity, qualification, method and joined premises.
  CSV fields, log messages and domain phrases are parsed deterministically.
  Source objects retain filename, excerpt, location, hash and partial offsets.
- Exact identifiers, normalized names and typed links align subjects. Predicates
  separate requested, expected, final and settled values. Unrelated events are
  excluded before inference. A single unambiguous code lookup can resolve
  a payee, product, collection, queue, device or storage zone. These joins
  assume a single relevant assignment per event. No arbitrary graph traversal
  or broad fuzzy name matching is performed.
- Numeric comparisons normalize supported masses and currency denominations
  without exchange-rate conversion. Explicit offsets convert to UTC. Otherwise
  the synthetic document date and UTC convention apply. Approximate times get
  five minutes on either side. An estimated quantity has no assumed tolerance.
  Spatial comparisons check compatible times and nested descriptions. Identity
  comparisons concern exclusive roles and typed attributes. Sequential checks
  compare supported event orders. Semantic checks preserve assertion polarity.
  Superseded drafts, estimates, missing attributes and ambiguous links do not
  establish a conflict. The phrase rules are domain-specific and incomplete.
- Bidirectional NLI compares aligned claims and joined premises in batches of
  eight with a 256-token limit and a process-local cache. Symmetric entailment
  indicates similar meaning. Explicit aligned rules take precedence over NLI.
  Only ambiguous affirmative semantic values with two strong agreeing NLI
  judgments (at least 0.90) may be resolved by the model. This heuristic
  is not calibrated. Model scores never represent witness credibility.
- Results include potential_contradiction, consistent, ambiguous, unrelated
  and insufficient_information. Only potential conflicts become review items.
  A finding includes both facts, all original sources, deterministic findings,
  directional NLI labels and scores if available, method, explanation,
  alternatives, cluster ID and review. Related pairs share a cluster by event
  and attribute. Identical documents and identical repeated source statements
  are excluded from direct comparison. Distinct wording counts are not counts
  of independent witnesses. Paraphrased copies can still require manual review.

## Assistant integration

POST /api/cases/{case_id}/ask keeps the Phase 5 request schema. Run hybrid
analysis first to use its cached findings. A fresh unanalysed case uses rules
on demand. Topic matches and explicit identifiers identify relevant clusters.
The server follows the original chunk IDs back into the same SQLite case for
missing evidence, verifies hashes and exact excerpts, and applies the existing
injection filters and context ceiling. Only complete source groups are added.
The generator receives groups of source IDs. Answers include contradictions,
contradiction_summary, conflicting_citations, reasoning_limitations and
detection_mode. Explicit event questions receive both accounts when flagged.
For generic prompts inspect the separate warnings rather than assuming which
event a user meant. Abstention remains available. This is not general logical
verification and a retrieval or extraction miss can hide a conflict.

## Evaluation and limitations

Stop the development server before running the full local suite.

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:VERITRACE_REAL_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.evaluate_contradictions
```

The evaluator reads evaluation/pairs.json and evaluation/questions.json only
after production analysis. It resolves each labeled side against stored source
locations, including complete CSV rows. NLI-only compares the two concatenated
sides and requires two contradiction labels. Rules use candidate facts matched
to each side. Hybrid applies the same decision gate with the group NLI result.
A typed join may use a subset of the supplied premises. Absent aligned facts
produce insufficient_information. Non-flags include abstentions in the binary
confusion matrix. Unknown production pairs outside labeled positive groups
are listed separately for review. Question coverage counts recognized groups
linked to the twelve conflict questions, without generation or retrieval scoring.

Mean latency excludes model load and extraction. NLI time is amortized across
a warmed batch. Rules time includes matching and comparison. Hybrid adds the
two stages and fusion time. Performance on these known templates is descriptive
only. Review the number of abstentions, not just F1. Validate independently on
new fictional scenarios before drawing conclusions about generalization.
See [comparison](../evaluation/contradictions.md) and [JSON](../evaluation/contradictions.json).
