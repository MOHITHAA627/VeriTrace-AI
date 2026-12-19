# Manual review of offline quotation responses

This is an assistant review of the saved local mock outputs, not an independent
forensic assessment. For each case, inspect the first question in each
category in evaluation/questions.json and the three answers in validation.json.
The sample is deterministic and covers 15 prompts and 45 outputs. It is part
of the development set. Recheck this file after changing the pipeline.

A pass requires the requested value and supporting reference. For a lookup
require the resolved value, not just the key. A duration must give the
elapsed time. For disputes require both accounts, source references and a
warning. An unsupported question requires explicit abstention. Extra sourced
details do not earn or lose credit unless they change the answer. This
rubric measures minimum completeness, not concision or overall usability.

| Question | Phase 5 | Phase 6 | Phase 7 | Review finding |
|---|---|---|---|---|
| CASE001-Q01 | Pass | Pass | Pass | B17 is in row R3. |
| CASE001-Q06 | Miss | Miss | Miss | Missing East Basin. Phase 7 abstained. |
| CASE001-Q10 | Miss | Pass | Pass | Both times appear in 6 and 7. Both retain an irrelevant hall statement. |
| CASE001-Q14 | Miss | Miss | Miss | No 22-minute interval. |
| CASE001-Q17 | Miss | Miss | Pass | No phone number is recorded. |
| CASE002-Q01 | Pass | Pass | Pass | K4 is in row R3. Phase 6 also warns about the title. |
| CASE002-Q06 | Miss | Miss | Miss | Missing Amber 2. Phase 7 abstained. |
| CASE002-Q10 | Miss | Pass | Pass | Both rooms appear in 6 and 7. Phase 7 removes the device dispute. |
| CASE002-Q14 | Miss | Miss | Miss | No five-minute interval. |
| CASE002-Q17 | Miss | Miss | Pass | No pass serial is recorded. |
| CASE003-Q01 | Pass | Pass | Pass | P8 is in row R3. Phase 6 also warns about the product. |
| CASE003-Q06 | Miss | Miss | Miss | Missing 45 grams. Phase 7 abstained. |
| CASE003-Q10 | Miss | Miss | Pass | Phase 7 shows both event orders. |
| CASE003-Q14 | Miss | Miss | Miss | No eight-minute interval. |
| CASE003-Q17 | Miss | Miss | Pass | No carrier name is recorded. |
| Total | 3/15 | 5/15 | 9/15 | On the 12 answerable prompts alone the totals are 3, 5 and 6. |

No partial responses occurred in this replay. A separate regression test
checks that an unsupported fee is withheld while the supported settlement
survives. This review cannot measure live Gemini or OpenAI accuracy.
