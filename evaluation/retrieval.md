# Retrieval benchmark

CPU model `sentence-transformers/all-MiniLM-L6-v2`.

48 answerable queries, 12 conflict queries within those 48, and 12 unsupported queries.
Warm engine latency covers all 60 searches. Both columns count complete conflict groups.
Unsupported counts queries returning any result. This is not an abstention test.

| Mode | P@5 | R@3 | R@5 | R@10 | MRR | Mean ms | Both@5 | Both@10 | Unsupported with hits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| semantic | 0.308 | 0.705 | 0.842 | 0.931 | 0.766 | 134.54 | 8/12 | 9/12 | 12/12 |
| bm25 | 0.283 | 0.693 | 0.788 | 0.899 | 0.731 | 72.02 | 7/12 | 11/12 | 12/12 |
| hybrid | 0.321 | 0.741 | 0.878 | 0.962 | 0.780 | 112.49 | 8/12 | 11/12 | 12/12 |

Exact cited chunks define relevance. Unlisted evidence may also be useful.
These synthetic results are descriptive. See [methodology](../docs/retrieval.md).
