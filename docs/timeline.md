# Investigation timeline

## Build and query

Use the existing root .venv and the Phase 3 ingestion instructions. For cached
hybrid findings run Phase 6 analysis first. Building the timeline uses the
current case analysis, with local rules on a new case. No provider is needed
to generate, query or evaluate the timeline.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

In a second PowerShell terminal run the following commands.

```powershell
$base = "http://127.0.0.1:8000/api/cases/CASE001"
Invoke-RestMethod -Method Post "$base/timeline/generate"
$range = "$base/timeline?start=2026-03-12T09:00Z&end=2026-03-12T10:00Z"
(Invoke-RestMethod $range).items | Format-Table event_type,subject,timestamp_normalized,event_status
Invoke-RestMethod "$base/timeline?event_type=release&conflict=active"
Invoke-RestMethod "$base/timeline?timing=unresolved&limit=10"
```

GET /api/cases/{case_id}/timeline supports inclusive start and end instants
with explicit offsets, or ISO dates interpreted as UTC calendar-day filters.
Escape a plus sign in a query parameter as %2B. Use event_type, entity_id
(graph node ID), document_id, conflict (active, reviewed, any, none) and timing
(normalized, unresolved, approximate, date_only, interval, missing, ambiguous).
Limit is 1 to 100, default 50. Offset starts at 0. The response contains
total, offset, limit, unordered, version and items. Reviewed and active are
not mutually exclusive. A confirmed discrepancy may remain active.

## Representation

Each item is a documented event or event-related assertion. Examples include
a transaction release, a recorded fee, an inspection finding and a denial.
A denial is evidence about a claim, never proof that the denied event occurred.
The generator uses existing typed facts, original references and selected log
and narrative patterns. It does not create a free-form narrative with an LLM.

The deterministic event_id identifies an account group in a case. The
event_group_id groups candidates with a common subject and type across times.
Equal normalized instants at matching precision for the same subject and
action are grouped. Otherwise untimed duplicate wording can be grouped. The
accounts array preserves each original description and timestamp. Multiple
reports do not imply independent corroboration. Inspect fact_ids, subject,
event_type, event_description, related_entities, related_document_ids,
location, event_status, uncertainty, reviews, associated_contradiction_ids,
original_evidence_excerpt, source_reference and source_references.

Different times for a disputed action remain separate. Their indicators link
back to Phase 6 review records. A conflict can concern a different attribute
of the same source statement, such as the number of invoices at submission.
An explained or false-positive finding retains its ID and review state but
no longer contributes to active_conflict.

## Time handling

The parser checks original text instead of inheriting an assumed creation
date from a fact. It retains timestamp_original, timezone, calendar_date,
timestamp_precision, timestamp_normalized, time_interval and time_status.
Supported forms include ISO dates and timestamps, text month dates, unambiguous
numeric dates, AM/PM, common UTC/GMT offsets and explicit intervals. The
fictional evidence includes a dated header with "Times UTC unless offset
shown". This supplies the case day and default zone when supported by the
source. CSV context dates are not occurrence times. The recorded UTC field
in a JSON event can supply its time. A cached receipt referencing a previous
login is kept with its record timestamp and no invented login time.

Numeric dates that could mean two different days, unknown zone abbreviations,
reversed intervals, missing zones without source convention and vague times
remain unresolved. Around 9 PM is not converted to a punctual 21:00 event.
A date-only record does not become midnight. Normalized values are ISO UTC
sort keys. Read timestamp_precision before interpreting zero seconds.
Normalized points sort first, followed by unresolved items in stable ID order.
Intervals keep endpoints and use overlap for date filters. Unresolved items
cannot establish an event order. Explicit range queries exclude them.

## Assistant

POST /api/cases/{case_id}/ask accepts questions such as
"What happened between 9 AM and 10 AM?". It uses the ordered original records
in the selected window instead of unrelated search hits. It discloses the
case-day and UTC convention when used. Ask with a specific day and offset
when ambiguous. Time hints are only for ordering. The same Phase 7 source
checks and safety filters apply. Follow-up cannot widen the window. Disputes
are reported with both sides only when all required references fit. If only
one side is in the window, check the wider timeline. Asking requires a
configured provider and can incur charges. Local tests use a mocked generator.

## Offline evaluation

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_investigation
```

The evaluator reads [reviewed labels](../evaluation/investigation_labels.json)
and Phase 2 temporal groups after constructing the production projections.
D04 and D07 entries correspond to zero-based message order. The reviewer
identified subject, action and UTC minute in 24 JSON records across three
cases. Extraction matches exact message location, subject and action. Precision
divides matches by predictions on those records, recall by the 24 expected
records. Timestamp accuracy uses 23 orderable log entries plus three chat
conversions. The S7 cached receipt is checked separately. Ordering uses every
strictly ordered within-case pair of the 23 log instants. The duplicate check
counts repeated subject, type and normalized timestamp tuples among all
normalized events. It cannot measure every semantic duplicate or incorrect
merge. Temporal link accuracy requires both cited accounts linked to the
same temporal discrepancy node. See [results](../evaluation/investigation.md).

These hand-reviewed development fixtures have one main day per case. Pattern
coverage, co-reference, recurring actions, source clock accuracy, partial
dates, regional conventions and mixed daylight-saving zones need independent
validation. No accuracy estimate is available for every untimed assertion.
See [graph semantics](knowledge_graph.md) for provenance and persistence.
