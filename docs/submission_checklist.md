# HACKDAY 2.0 submission checklist

Status: **READY WITH DOCUMENTED LIMITATIONS** for a local synthetic demonstration.

## Verified technical package

- [x] FastAPI health and local Gemini configuration checked through the Vite proxy.
- [x] Chrome opened all nine pages and all three cases. Case switching preserved session separation.
- [x] Three live CASE001 answers demonstrated disagreement, a verified ledger fact and abstention. Both conflicting source links opened highlighted excerpts.
- [x] Review save, timeline separation, graph path, audit checks, performance charts and recovery after a simulated outage verified.
- [x] 144 backend tests passed, including the five optional model checks. TypeScript and the production build passed.
- [x] Synthetic dataset and manifests tracked. Dataset validation accepted 30 documents, 60 groups and 60 questions.
- [x] Backend .env ignored. [Configuration template](../.env.example) uses blank provider credentials. Local databases, caches, dependencies and virtual environments are ignored.
- [x] [README](../README.md), [architecture](architecture.md), [evaluation](evaluation.md), [demo script](demo_script.md) and [final report](phase_10_final_report.md) prepared.
- [x] Screenshots from the application include [Overview](phase9-overview.png), [live comparison](phase10-live.png), [findings](phase9-findings.png), [graph](phase9-graph.png) and [benchmarks](phase9-performance.png).

## Manual decisions and handoff

- [ ] Before presenting, verify network and Gemini quota. Use the demo warm-up and check that no API key or private browser tab is on screen.
- [ ] Check any team or submission details requested by the actual event portal. Confirm the deadline and repository visibility required by the organizer. No additional submission format was assumed.
- [ ] Review the [exact Git file list and commands](phase_10_final_report.md#github-handoff). There is an old tracked Git diff-stat capture with an unusual name beginning `ets and evidence ingestion`. It is unrelated to the app. It remains untouched. Decide separately whether to remove it.
- [ ] After explicit approval, commit and push the reviewed files. Verify the repository at [origin](https://github.com/MOHITHAA627/VeriTrace-AI) shows the intended revision, assets and readable Markdown.
- [ ] Submit the requested materials through the organizer's channel and confirm receipt. This step was not performed.

## Limits to disclose

The prototype runs on loopback with fictional evidence and no production authentication or authorization. Questions and selected excerpts can reach the configured provider. Local audit records are plaintext. Evidence integrity checks cannot prove authenticity. Model availability and latency vary. Benchmark results measure a small synthetic corpus. There is no maintained frontend unit suite or exhaustive browser coverage.
