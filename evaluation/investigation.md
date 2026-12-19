# Timeline and graph checks

Offline development-set evaluation. See [scope](../docs/timeline.md).

|Case|Events|Normalized|Unordered|Nodes|Edges|Mean BFS ms|
|---|---:|---:|---:|---:|---:|---:|
|CASE001|31|9|22|113|300|78.567|
|CASE002|31|8|23|108|285|89.614|
|CASE003|31|9|22|111|297|73.036|

|Check|Matched|Reviewed|
|---|---:|---:|
|conflict_link|3|3|
|entity|9|9|
|grouped_offset|3|3|
|ordering|77|77|
|precision|24|24|
|recall|24|24|
|receipt_not_backdated|1|1|
|reference|2284|2284|
|role|6|6|
|timestamp|26|26|

Duplicate normalized keys: 0 of 26.
Reference counts include repeated uses. Entity, role and event samples are limited.
The ordering check uses all pairs of dated event times in the reviewed logs, within each case.
