# Offline answer validation comparison

One deterministic quotation mock, real local retrieval, 48 answerable and 12 unsupported questions.
These results describe pipeline behavior with an intentionally limited generator. No live LLM was used.

|Metric|Phase 5|Phase 6|Phase 7|
|---|---:|---:|---:|
|answer_proxy|0.1833|0.2333|0.5|
|citation_validity|1.0|1.0|1.0|
|claim_coverage|1.0|1.0|1.0|
|support_precision|1.0|1.0|1.0|
|unsupported_rate|0.0|0.0|0.0|
|correct_abstention|0.0|0.0|1.0|
|incorrect_abstention|0.0|0.0|0.3542|
|conflict_quality|0.0|0.25|0.5833|
|partial_count|0|0|0|
|partial_complete|None|None|None|
|mean_ms|90.14|102.08|193.4|
|claims|60|94|51|
|citations|60|83|44|
|retries|0|0|3|

The answer proxy requires complete labeled sources plus an answer substring, conflict status or correct abstention.
It is not semantic accuracy. Citation rates concern emitted citations only. See [rubric](../docs/validation.md).
