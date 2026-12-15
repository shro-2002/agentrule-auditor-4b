# Contamination dry run (G0.3, v0)

Benchmark candidates: 342 (B2 + B3r). Fork map: empty (built at freeze).

| Pilot pool | Rows | Repo | Exact diff | Rule near-dup | Diff near-dup | Same org, other repo |
|---|---|---|---|---|---|---|
| pilot_eval | 122 | 0 | 0 | 0 | 0 | 9 |
| pilot_candidates_full | 19687 | 250 | 0 | 0 | 0 | 1302 |
| pilot_probes_v2 | 90 | 0 | 0 | 0 | 0 | 6 |

Any row with a hit is excluded from training. Same-org rows are flagged for review, not dropped.
