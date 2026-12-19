# Synthetic forensic benchmark v1

Every event, entity, identifier and account is fictional. The three cases are
independent hackathon demonstrations. A conflict means two recorded claims
cannot both hold under the stated assumptions. It establishes neither which
claim is true nor anyone's intent, responsibility or guilt.

## Data boundary and schema

Allowlist only datasets/synthetic/<case>/evidence/ for the selected case.
Do not recursively index the repository, manifests, scripts, docs or evaluation.
The sibling manifest.json describes the case (case_id, title, organization,
notice) and documents. Each document has a globally unique document_id, case_id,
document_type, source_description, ISO creation_date and repository-relative
relative_path. Creation dates are document dates. Event times use UTC unless
an explicit offset is printed. Times concern the case date.

evaluation/pairs.json is a list of pair_id, case_id, label, subtype, rationale
and two lists of citations (left and right). Multiple citations on one side
form a joint claim. The 30 contradictions include six joins across at least
three documents. The controls include 27 compatible pairs and three ambiguous
pairs. Only labeled groups are scored. Unlisted combinations are unjudged.

evaluation/questions.json contains question_id, case_id, category, question,
expected_answer, supporting_document_ids, citations, expected_contradiction_ids
and should_abstain. Unanswerable records use a null answer and empty lists.
Each case has 5 factual, 4 multi-document, 4 conflict, 3 timeline and 4
unsupported prompts. Each citation includes document_id, location and excerpt.
PDF page and extracted line, and TXT line, are one-based. CSV row_id identifies
a record and the excerpt preserves its contiguous subject,field,value fields.
JSON paths use zero-based event indices and cite the exact message string.

## Maintenance

The private evaluation/authoring files contain three blocks separated by a
line containing #. The first gives title, organization and date, then document
headers a through j and content lines. The second gives subtype, left keys,
right keys and explanation, separated by pipes. For example a1 means the first
content line in document a. The first ten groups are conflicts. The third
block follows the category order above. Supply question, answer and citation
keys, replacing keys with a one-based pair number for conflicts and omitting
both answer and keys for abstention. Keep the fixed order when editing.
Generation uses no randomness and invariant PDF output. Rebuild overwrites
managed files. Run the validator with standard Python (assertions enabled).
The tests compare a temporary rebuild, reject altered references and labels,
and check counts, formats, metadata, excerpts and timeline arithmetic.
Review changed claims, conversions, joins and unsupported prompts manually.

## Evaluation protocol

Provide only case ID and question to a future system with access to that
case's evidence. Keep answer keys hidden. Accept equivalent wording and units
after normalization. For disputed facts require both versions with attribution.
Report answer accuracy by category, citation precision and recall over document
and locator tuples, and abstention precision and recall. Score a reasoning
chain as fully supported only when every required premise is cited. For pair
classification report contradiction precision, recall and F1 against compatible
controls and report ambiguous outcomes separately. Inspect false accusations
and missed abstentions individually. No model performance has been measured.

These compact, templated, English-language examples have clean text, invented
identifiers and controlled clocks. They cannot demonstrate generalization,
authenticity, custody, legal admissibility or real investigative performance.
Before real use, obtain authorized, privacy-reviewed and de-identified material,
preserve provenance and chain of custody, and test noisy scans, incomplete logs,
clock drift and multilingual evidence. Use independent expert annotation,
adjudication, case-disjoint held-out testing and human review of conclusions.
