# Evidence ingestion

## Local API

Run the FastAPI server from the repository root as described in the README.
Open http://127.0.0.1:8000/docs for the schemas. This is a synchronous local
demo without authentication. Keep it on loopback. The only configured case IDs
are CASE001, CASE002 and CASE003. Clients cannot supply a filesystem path.

| Method and path | Response |
| --- | --- |
| GET /api/cases or /api/cases/ | Configured case summaries |
| GET /api/cases/{case_id} | Validated manifest, including source metadata |
| POST /api/cases/{case_id}/ingest | Rebuild the selected case with no request body |
| GET /api/cases/{case_id}/documents | Document page including failures |
| GET /api/cases/{case_id}/chunks | Chunk page ordered by document ID and index |
| GET /api/cases/{case_id}/ingestion-status | Last committed result or not_started |

Documents and chunks accept limit (1 to 100, default 50) and offset (0 to
1000000, default 0). Responses include total, limit, offset and items.
Unknown cases return 404. Invalid manifests and stale manifest snapshots on
collection reads return 409. Invalid pagination returns 422. A completed POST
returns 200 even when individual files fail. Check status (complete, partial
or failed), errors keyed by document ID, parsed, chunks and duplicates.
Status describes the last committed run, not a live file monitor.

## Processing and storage

1. backend/api.py uses backend/store.py to validate a trusted local manifest
   in datasets/synthetic/{case_id}. Only listed direct files named
   {case_id}-DNN.ext matching their document ID in evidence/ are accepted.
   No recursive discovery or user uploads. Paths outside this layout, linked
   files, duplicate identifiers and unknown fields are rejected. Keep scripts,
   evaluation questions, pair labels and answer keys outside the evidence tree.
   JSON evaluation keys are rejected as an additional check. This assumes a
   trusted, stable filesystem during ingestion. It cannot detect arbitrary
   answer text disguised as evidence.
2. Read each file once into memory. Hash those same bytes using SHA-256 and
   parse without rewriting the original. A duplicate within a case retains
   its own filename, document and chunks, with duplicate_of pointing to the
   first matching document in manifest order. A hash comparison detects changes
   relative to a trusted baseline. It establishes neither authenticity nor guilt.
3. backend/parsers.py returns ordered groups of Reference objects.
   backend/chunking.py retains original excerpts alongside NFC-normalized
   searchable text with whitespace collapsed. No case folding, stemming,
   numeric conversion of amounts or stop-word removal is applied.
4. backend/models.py defines Pydantic schemas. Document includes the manifest
   fields, original_filename, parser_status, error, chunk_count, duplicate_of
   and integrity (sha256, size_bytes, UTC ingested_at, extension-derived
   mime_type). Unreadable files without bytes have null integrity. Chunk
   includes case_id, document_id, original_filename, document_type, sha256,
   zero-based chunk_index, references and normalized_text. Its chunk_id hashes
   case, document, content digest, index and window settings.
5. The ignored root veritrace.sqlite3 database stores manifest and result JSON
   in cases and model payloads in documents and chunks with case-scoped keys
   and foreign keys. A write transaction replaces only the selected snapshot.
   Unexpected errors roll it back. Per-file parse failures replace old chunks
   with an error record. Repeating ingestion refreshes timestamps and preserves
   unchanged chunk IDs. After editing a source, run ingestion again. Historical
   snapshots and an immutable chain-of-custody ledger are outside this phase.

## Citation conventions

| Format | Reference and chunk policy |
| --- | --- |
| PDF | PyMuPDF extracted text, one-based page and extracted line. Windows stay on one page. |
| TXT and chat | One-based original line including blank lines in numbering. Blank lines mark paragraphs. |
| CSV | One full record per chunk with raw row excerpt, columns and original row_id. Without row_id use one-based data record number. Quoted multiline fields are supported. |
| JSON | Nested decoded field excerpts with JSON paths and zero-based array indices. A top-level array yields one chunk per element. For an events array, metadata forms a separate chunk followed by one per event. Other objects remain whole. |

Use Store(size=450, overlap=60) to configure word windows in Python. Near
the limit, narrative splitting prefers paragraph, line and sentence endings.
Partial lines carry zero-based start_char and exclusive end_char offsets in
the decoded line. Short pages and final windows can be smaller. Structured
records can exceed the narrative limit. CSV and JSON searchable text adds
column names or paths. Always cite the reference excerpt instead.

## Limitations and checks

Text inputs support UTF-8 with optional BOM and BOM-marked UTF-16. Invalid
encodings, empty records, bad CSV widths and malformed JSON produce errors.
PDF lines depend on extraction order. OCR is not implemented. A page without
extractable text fails the document and may require external OCR. Images on
mixed pages are not transcribed. MIME is inferred from extension. This design
targets small fictional cases, with no background queue or streaming parser.

Run the full pytest suite from the README. Tests use temporary evidence copies
and databases for mutations. Only tests consult evaluation files to verify
that cited locations and excerpts are recoverable from ingested references.
