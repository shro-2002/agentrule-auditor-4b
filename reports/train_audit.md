# Training pool audit (real_pool.jsonl, 1,900 rows)

Generated 2026-12-07. Code: `src/audit_train.py`, `src/split_train.py`, `tests/test_split_train.py`.
Machine-readable outputs: `data/train/audit_checks.json`, `audit_sample.csv`, `audit_summary.json`,
`separation.json`, `repo_network.json`, `clean_pool.jsonl`, `train_real_v1.jsonl`, `dev_v1.jsonl`,
`split_manifest.json`. No label was written or changed; rows were only kept or dropped. No benchmark
label, sealed file, prediction file or labelling CSV was read.

**Limitation:** the stratified manual audit was done by an AI reader (Claude), not a human. Treat the
error rates as a quality signal, not as ground truth. Samples are small (n = 25 to 30), so the
intervals are wide.

## 1. Deterministic checks (100% of rows)

Pool: A1 643, A2 881, policy_violating 188, policy_fix 188.

| Check | Failures |
|---|---|
| target parses as JSON | 0 |
| label in the 5-label set | 0 |
| evidence present | 0 |
| repair only on STALE_FACT / SUPERSEDED_DECISION | 0 |
| repair differs from old entry | 0 |
| A1/A2 path claim re-verifiable from `token_checks` (token present, flags match bucket) | 0 |
| policy diff empty or without changed lines | 4 rows (2 pairs; dropped) |
| exact duplicate rows | 0 |
| exact duplicate rendered inputs, same label | 10 (dropped, first kept) |
| identical inputs with conflicting labels | 0 |
| near-duplicates (rule and diff Jaccard >= 0.8, 5-token shingles as in `contamination.py`; policy pair partners excluded) | 12 pairs, all same label (12 rows dropped) |

Soft flags (reported, not dropped):

- Empty code diff: A1 64, A2 307. Policy rows: 0.
- Diff stored at the 6,000-char cap (`build_train_pool.STORED_DIFF_CHARS`): A1 473, A2 425, policy 178.
  The 9,000-char render budget can never be used: the pool already cut diffs to 6,000 chars. A re-harvest
  is needed to use the larger budget. (`prompts.CODE_DIFF_CHARS` in the renderer, now vendored as `src/prompts.py`, is
  still 3,000; the scripts set it to 9,000 at render time without editing that file.)
- STALE_FACT with `repair: null` (human deleted the entry): A1 43, A2 42.
- A1 repair still quotes the vanished path: 57 (not filtered; see section 2).
- Rendered length (system + user, 9,000 budget), clean pool: min 1,853, median 8,615, p95 10,586,
  max 16,134 chars.

## 2. Stratified manual audit (seed 20261207)

`label correct` is judged against what the rendered input shows: a label that happens to be true but
is not supported by the input (for example the real edit is invisible in an empty diff) counts as wrong.
"Any error" = label not "yes" or evidence sentence wrong.

| Stratum | n | Label errors | 95% Wilson | Label error or unclear | Evidence wrong | Any error 95% Wilson |
|---|---|---|---|---|---|---|
| A1 | 30 | 0 | 0.000-0.114 | 1 (0.006-0.167) | 0 | 0.006-0.167 |
| A2 | 30 | 12 | 0.246-0.577 | 17 (0.392-0.726) | 27 | 0.744-0.965 |
| POLICY_CONFLICT | 25 | 11 | 0.267-0.629 | 18 (0.524-0.857) | 18 | 0.524-0.857 |
| VALID | 25 | 2 | 0.022-0.250 | 3 (0.042-0.300) | 8 | 0.202-0.555 |

Repairs (STALE only, judged rows): A1 4 of 26 not correct or not minimal (0.061-0.335); A2 15 of 25
(0.407-0.766).

Dominant error patterns:

- **A2, relative path resolution (13 of 30).** The quoted path is relative to the instruction file's
  folder or a package (`utils/tokenizer.hpp` under `include/`, `app/services/...` under `apps/.../src`),
  but `token_checks` looked it up from the repo root. The evidence sentence "was already missing before
  the change" is then false; often the file existed and this commit moved it.
- **A2, not a repo path (11 of 30):** placeholders (`path/to/...`), untracked build output (`dist/`,
  `node_modules/`, generated files), URLs, version lists (`10.11/11.8/12.3`).
- **A2, the human's edit was about something else:** the new entry still quotes the "missing" path
  (451 of 881 A2 rows pool-wide), and with an empty code diff the real reason is invisible.
- **POLICY_CONFLICT, cited rule unrelated to the change (10 of 25):** the commit cites an instruction
  file, but the rule line matched is not what the diff is about. Also descriptive entries that are not
  norms (5), reversed diffs that only remove enforcement tooling (2), and inverted polarity (1: the citing
  commit itself broke the rule, so the "violating" reversal complies).
- **VALID:** inverted polarity (2 of 25: commit adds a forbidden `docs/terms.json` / edits an `.ipynb`);
  evidence sentence cites an unrelated rule (5).
- **A1:** human repairs that rewrite more than the path change (4 of 26); one router migration that is
  arguably SUPERSEDED_DECISION. No deterministic filter: length ratio would also remove valid rewrites.

Filters added (`quality_filters` in `src/audit_train.py`), rows hit pool-wide (a row can hit several):

| Filter | Pattern | Rows hit |
|---|---|---|
| `a2_repair_keeps_missing_path` | human edit not about the path | 451 |
| `a2_empty_code_diff` | real edit invisible | 307 |
| `a2_token_not_a_repo_path` | placeholder, `node_modules/`, URL, numeric "extension" | 68 |
| `policy_rule_diff_overlap_lt2` | fewer than 2 rule words in changed lines; whole pair dropped | 188 (94 pairs) |

Effect on the audit sample (rows that survive the filters):

| Stratum | n left | Label errors | Any error (95% Wilson) |
|---|---|---|---|
| A1 | 30 | 0 | 1 (0.006-0.167) |
| A2 | 10 | 0 (2 unclear) | 7 (0.397-0.892), evidence still wrong |
| POLICY_CONFLICT | 15 | 6 (0.198-0.643) | 9 (0.357-0.802) |
| VALID | 6 | 0 | 1 (0.030-0.564) |

The filters remove most A2 label errors but not the false A2 evidence sentence, and they do not bring
POLICY_CONFLICT to a usable error rate.

## 3. Separation

Compared against 571 benchmark items (342 input records: 229 B2 pairs scored twice + 113 B3r) and the
pilot eval (122 items, 75 excluded repos). Fork map: `gh api graphql`, 100 repos per query, `isFork` and
the `parent` chain 4 levels deep for 1,184 repos (8 unresolved, all `probe/*` placeholders in the pilot
exclusion list). Renamed repos are matched under both names (33 renames found).

| Overlap | Benchmark | Pilot |
|---|---|---|
| Repo (incl. renamed names) | 0 | 0 |
| Org | 5 rows (youtrackdb) | 16 rows (cloudflare, pulumi, kubeflow, iobroker-community-adapters, ecomfe) |
| Fork / same fork-network root | 0 (no repo in any set is a fork) | 0 |
| Commit SHA (sha and parent) | 0 | 0 |
| Exact diff / near-dup rule / near-dup diff (`find_overlaps`, 0.8) | 0 | 0 |

All 21 hits were dropped (listed in `data/train/separation.json`). Empty diffs are excluded from exact
diff matching; without that, 62 A1 rows falsely matched empty pilot diffs.

## 4. Clean pool and split

Clean pool: 1,045 rows (A1 622, A2 243, policy_violating 90, policy_fix 90), 505 repos.

D-DEV: 51 orgs held out (split unit is the org, so dev is repo- and org-disjoint from train), about 10% of
repos, drawn separately from orgs with policy rows and STALE-only orgs. STALE_FACT is drawn A1 first
(audit any-error rate after filters: A1 0.033 vs A2 0.7), at most 3 per repo, capped at the policy row
count. All surviving POLICY_CONFLICT and VALID rows are kept. No A2 row was needed.

| File | Rows | STALE_FACT | POLICY_CONFLICT | VALID | Repos |
|---|---|---|---|---|---|
| `train_real_v1.jsonl` | 324 | 162 (A1) | 81 | 81 | 204 |
| `dev_v1.jsonl` | 36 | 18 (A1) | 9 | 9 | 22 |

Rows carry `system` (`prompts.OPTIMISED_SYSTEM`), `prompt` (`render_input` at 9,000 chars), `completion`
(target JSON), `label` and metadata. SHA-256 hashes and per-label/provenance counts are in
`split_manifest.json`. Tests: `PYTHONPATH=src python3 -m pytest -q` gives 54 passed (42 before, 12 new).

## 5. Fitness for training

- **POLICY_CONFLICT is not fit as built.** After filtering, about 40% of sampled rows are still wrong
  (6 of 15; 95% CI 0.198-0.643) and 9 of 15 have some error. Of the 13 sampled POLICY_CONFLICT rows
  that ended up in `train_real_v1.jsonl`, 5 were judged wrong and 3 unclear (1 more wrong row is in
  `dev_v1.jsonl`). Rows were not removed on AI judgement. Training on these teaches the model to call unrelated diffs violations. Recommend human
  review of the 90 surviving pairs, or leave POLICY_CONFLICT out of the real-only run.
- **A2 is not fit:** 27 of 30 evidence sentences are false, 7 of 10 even after filtering. It is excluded
  from both output files; keep it out.
- **A1 is usable:** 0 of 30 label errors (upper 95% bound 0.114); some repairs are not minimal
  (4 of 26).
- **Small and skewed:** 324 training rows; no SUPERSEDED_DECISION or INSUFFICIENT_EVIDENCE examples;
  14 training rows have no code diff.
- **Truncated diffs:** more than half the pool hit the 6,000-char storage cap, so the 9,000-char budget
  adds nothing until the diffs are re-fetched.
