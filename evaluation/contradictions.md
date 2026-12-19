# Offline discrepancy comparison

60 labeled groups, 30 positives and 30 controls.
Abstentions count as non-flags. Values are descriptive of this fictional benchmark only.

|Mode|TP|FP|TN|FN|Precision|Recall|F1|FPR|Uncertain|Mean ms|Question groups / 12|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|nli|22|13|17|8|0.6286|0.7333|0.6769|0.4333|25|76.321|8|
|rules|30|0|30|0|1.0|1.0|1.0|0.0|25|0.132|12|
|hybrid|30|0|30|0|1.0|1.0|1.0|0.0|25|76.454|12|

## Flags by category

|Category|NLI|Rules|Hybrid|Total|
|---|---:|---:|---:|---:|
|ambiguous|1|0|0|3|
|correction|2|0|0|3|
|detail|0|0|0|9|
|different_event|6|0|0|6|
|identity|3|3|3|3|
|location|2|3|3|3|
|multi_document|4|6|6|6|
|numerical|1|6|6|6|
|paraphrase|1|0|0|6|
|semantic|6|6|6|6|
|sequence|3|3|3|3|
|temporal|3|3|3|3|
|timezone|3|0|0|3|

## Interpretation

The rules were written for the known fictional evidence formats. There is no independent holdout.
Both control matches and unresolved controls count as true negatives in this flagging task.
A high binary score does not establish that the engine resolved the meaning of each control.
Two-direction NLI requires agreement to flag a contradiction. Other outcomes can be ambiguous.
Question coverage counts linked discrepancy groups flagged, not generated answer correctness.

- nli returned 35 potential_contradiction, 0 consistent, 25 ambiguous, 0 insufficient_information, 0 unrelated.

False positives for nli were CASE001-P11, CASE001-P12, CASE001-P14, CASE001-P17, CASE001-P20, CASE002-P11, CASE002-P14, CASE002-P15, CASE002-P17, CASE003-P11, CASE003-P12, CASE003-P14, CASE003-P17.
- rules returned 30 potential_contradiction, 5 consistent, 0 ambiguous, 25 insufficient_information, 0 unrelated.

False positives for rules were absent on labeled controls.
- hybrid returned 30 potential_contradiction, 5 consistent, 0 ambiguous, 25 insufficient_information, 0 unrelated.

False positives for hybrid were absent on labeled controls.

Production flags outside labeled positive groups numbered 2. These require review.
Latency excludes extraction and model loading. Hybrid sums shared batch and comparison times.
See [methodology](../docs/contradictions.md).
