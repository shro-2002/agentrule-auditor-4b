# Mining yield report (candidate items, unlabelled)

Zero paid calls: only the authenticated `gh` CLI (REST search/contents/commits + GraphQL repo metadata and blame) and Python stdlib.
Scripts: `src/mining/` (`b2_harvest.py`, `b2_process.py`, `b3r_population.py`, `b3r_sample.py`, `rules.py`, `ghutil.py`, `yield_report.py`).

## Final counts

| Task | Candidates | Distinct repos | Target |
|---|---|---|---|
| B2 real violations (rule-citing fixes) | 229 | 229 | >=120 from >=40 repos |
| B3r independently sampled controls | 113 | 113 | >=100 from >=40 repos |

B2 heuristic confidence: {'low': 152, 'med': 43, 'high': 34}. B2 cited instruction files: {'CLAUDE.md': 116, 'AGENTS.md': 93, 'copilot-instructions.md': 13, 'GEMINI.md': 3, 'agents.md': 1, 'claude.md': 2, '.cursorrules': 1}. B3r rule files: {'AGENTS.md': 69, 'CLAUDE.md': 42, 'agents.md': 2}.
Repos appearing in both sets: 1.

## Task 1 (B2) queries

Issue search (`is:pr is:merged`, split into created-date windows to beat the 1,000-result cap, page budget per query) and commit search. `total_count` is GitHub's loose token match, not phrase match; every hit was then required to match a local citation regex (e.g. `per|violates|according to|comply with|follow ... AGENTS.md|CLAUDE.md|GEMINI.md|copilot-instructions|.cursorrules`, or `AGENTS.md says|requires|rule ...`).

| Query | total_count | fetched | new hits passing citation regex |
|---|---|---|---|
| `"per AGENTS.md" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 9 | 9 | 5 |
| `"per AGENTS.md" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 22 | 22 | 11 |
| `"per AGENTS.md" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 189 | 189 | 47 |
| `"per AGENTS.md" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 1107 | 400 | 85 |
| `"per CLAUDE.md" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 2 | 2 | 1 |
| `"per CLAUDE.md" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 8 | 8 | 5 |
| `"per CLAUDE.md" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 421 | 400 | 78 |
| `"per CLAUDE.md" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 1370 | 400 | 56 |
| `"violates AGENTS.md" is:pr is:merged created:2024-06-01..2025-08-31` | 10 | 10 | 0 |
| `"violates AGENTS.md" is:pr is:merged created:2025-09-01..2026-01-31` | 301 | 200 | 9 |
| `"violates AGENTS.md" is:pr is:merged created:2026-02-01..2026-05-31` | 4493 | 200 | 44 |
| `"violates AGENTS.md" is:pr is:merged created:2026-06-01..2026-12-31` | 17436 | 200 | 18 |
| `"violation of AGENTS.md" is:pr is:merged created:2024-06-01..2025-08-31` | 1 | 1 | 1 |
| `"violation of AGENTS.md" is:pr is:merged created:2025-09-01..2026-01-31` | 41 | 41 | 1 |
| `"violation of AGENTS.md" is:pr is:merged created:2026-02-01..2026-05-31` | 345 | 200 | 18 |
| `"violation of AGENTS.md" is:pr is:merged created:2026-06-01..2026-12-31` | 1057 | 200 | 11 |
| `"violates CLAUDE.md" is:pr is:merged created:2024-06-01..2025-08-31` | 212 | 200 | 4 |
| `"violates CLAUDE.md" is:pr is:merged created:2025-09-01..2026-01-31` | 1956 | 200 | 7 |
| `"violates CLAUDE.md" is:pr is:merged created:2026-02-01..2026-05-31` | 3994 | 200 | 79 |
| `"violates CLAUDE.md" is:pr is:merged created:2026-06-01..2026-12-31` | 3325 | 200 | 35 |
| `"violation of CLAUDE.md" is:pr is:merged created:2024-06-01..2025-08-31` | 21 | 21 | 0 |
| `"violation of CLAUDE.md" is:pr is:merged created:2025-09-01..2026-01-31` | 205 | 200 | 3 |
| `"violation of CLAUDE.md" is:pr is:merged created:2026-02-01..2026-05-31` | 459 | 200 | 25 |
| `"violation of CLAUDE.md" is:pr is:merged created:2026-06-01..2026-12-31` | 774 | 200 | 31 |
| `"comply with AGENTS.md" is:pr is:merged created:2024-06-01..2025-08-31` | 10 | 10 | 1 |
| `"comply with AGENTS.md" is:pr is:merged created:2025-09-01..2026-01-31` | 111 | 111 | 32 |
| `"comply with AGENTS.md" is:pr is:merged created:2026-02-01..2026-05-31` | 378 | 200 | 61 |
| `"comply with AGENTS.md" is:pr is:merged created:2026-06-01..2026-12-31` | 3345 | 200 | 45 |
| `"comply with CLAUDE.md" is:pr is:merged created:2024-06-01..2025-08-31` | 33 | 33 | 5 |
| `"comply with CLAUDE.md" is:pr is:merged created:2025-09-01..2026-01-31` | 207 | 200 | 32 |
| `"comply with CLAUDE.md" is:pr is:merged created:2026-02-01..2026-05-31` | 434 | 200 | 44 |
| `"comply with CLAUDE.md" is:pr is:merged created:2026-06-01..2026-12-31` | 520 | 200 | 24 |
| `"AGENTS.md says" is:pr is:merged created:2024-06-01..2025-08-31` | 16 | 16 | 0 |
| `"AGENTS.md says" is:pr is:merged created:2025-09-01..2026-01-31` | 298 | 100 | 5 |
| `"AGENTS.md says" is:pr is:merged created:2026-02-01..2026-05-31` | 5063 | 100 | 23 |
| `"AGENTS.md says" is:pr is:merged created:2026-06-01..2026-12-31` | 120261 | 100 | 100 |
| `"CLAUDE.md says" is:pr is:merged created:2024-06-01..2025-08-31` | 40 | 40 | 0 |
| `"CLAUDE.md says" is:pr is:merged created:2025-09-01..2026-01-31` | 890 | 100 | 3 |
| `"CLAUDE.md says" is:pr is:merged created:2026-02-01..2026-05-31` | 9029 | 100 | 19 |
| `"CLAUDE.md says" is:pr is:merged created:2026-06-01..2026-12-31` | 98631 | 100 | 100 |
| `"as AGENTS.md requires" is:pr is:merged created:2024-06-01..2025-08-31` | 2 | 2 | 0 |
| `"as AGENTS.md requires" is:pr is:merged created:2025-09-01..2026-01-31` | 22 | 22 | 2 |
| `"as AGENTS.md requires" is:pr is:merged created:2026-02-01..2026-05-31` | 247 | 100 | 14 |
| `"as AGENTS.md requires" is:pr is:merged created:2026-06-01..2026-12-31` | 14686 | 100 | 84 |
| `"according to AGENTS.md" is:pr is:merged created:2024-06-01..2025-08-31` | 16 | 16 | 3 |
| `"according to AGENTS.md" is:pr is:merged created:2025-09-01..2026-01-31` | 719 | 100 | 6 |
| `"according to AGENTS.md" is:pr is:merged created:2026-02-01..2026-05-31` | 592 | 100 | 33 |
| `"according to AGENTS.md" is:pr is:merged created:2026-06-01..2026-12-31` | 1781 | 100 | 60 |
| `"according to CLAUDE.md" is:pr is:merged created:2024-06-01..2025-08-31` | 193 | 100 | 9 |
| `"according to CLAUDE.md" is:pr is:merged created:2025-09-01..2026-01-31` | 4010 | 100 | 2 |
| `"according to CLAUDE.md" is:pr is:merged created:2026-02-01..2026-05-31` | 1073 | 100 | 4 |
| `"according to CLAUDE.md" is:pr is:merged created:2026-06-01..2026-12-31` | 328 | 100 | 20 |
| `"follow CLAUDE.md" is:pr is:merged created:2024-06-01..2025-08-31` | 2812 | 100 | 25 |
| `"follow CLAUDE.md" is:pr is:merged created:2025-09-01..2026-01-31` | 19614 | 100 | 18 |
| `"follow CLAUDE.md" is:pr is:merged created:2026-02-01..2026-05-31` | 15997 | 100 | 34 |
| `"follow CLAUDE.md" is:pr is:merged created:2026-06-01..2026-12-31` | 71308 | 99 | 68 |
| `"per copilot-instructions" is:pr is:merged created:2024-06-01..2025-08-31` | 252 | 200 | 5 |
| `"per copilot-instructions" is:pr is:merged created:2025-09-01..2026-01-31` | 2208 | 200 | 59 |
| `"per copilot-instructions" is:pr is:merged created:2026-02-01..2026-05-31` | 2060 | 200 | 84 |
| `"per copilot-instructions" is:pr is:merged created:2026-06-01..2026-12-31` | 2486 | 200 | 27 |
| `"copilot-instructions.md says" is:pr is:merged created:2024-06-01..2025-08-31` | 4 | 4 | 0 |
| `"copilot-instructions.md says" is:pr is:merged created:2025-09-01..2026-01-31` | 27 | 27 | 3 |
| `"copilot-instructions.md says" is:pr is:merged created:2026-02-01..2026-05-31` | 290 | 100 | 4 |
| `"copilot-instructions.md says" is:pr is:merged created:2026-06-01..2026-12-31` | 921 | 100 | 32 |
| `"per .cursorrules" is:pr is:merged created:2024-06-01..2025-08-31` | 35 | 35 | 2 |
| `"per .cursorrules" is:pr is:merged created:2025-09-01..2026-01-31` | 88 | 88 | 31 |
| `"per .cursorrules" is:pr is:merged created:2026-02-01..2026-05-31` | 163 | 163 | 53 |
| `"per .cursorrules" is:pr is:merged created:2026-06-01..2026-12-31` | 209 | 200 | 63 |
| `cursorrules in:title is:pr is:merged created:2024-06-01..2025-08-31` | 266 | 200 | 1 |
| `cursorrules in:title is:pr is:merged created:2025-09-01..2026-01-31` | 207 | 200 | 4 |
| `cursorrules in:title is:pr is:merged created:2026-02-01..2026-05-31` | 189 | 189 | 10 |
| `cursorrules in:title is:pr is:merged created:2026-06-01..2026-12-31` | 241 | 200 | 14 |
| `"per GEMINI.md" is:pr is:merged created:2024-06-01..2025-08-31` | 74 | 74 | 0 |
| `"per GEMINI.md" is:pr is:merged created:2025-09-01..2026-01-31` | 87 | 87 | 3 |
| `"per GEMINI.md" is:pr is:merged created:2026-02-01..2026-05-31` | 373 | 200 | 27 |
| `"per GEMINI.md" is:pr is:merged created:2026-06-01..2026-12-31` | 847 | 200 | 57 |
| `"AGENTS.md compliance" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 2 | 2 | 1 |
| `"AGENTS.md compliance" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 18 | 18 | 8 |
| `"AGENTS.md compliance" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 68 | 68 | 23 |
| `"AGENTS.md compliance" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 134 | 134 | 41 |
| `"CLAUDE.md compliance" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 5 | 5 | 2 |
| `"CLAUDE.md compliance" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 15 | 15 | 5 |
| `"CLAUDE.md compliance" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 64 | 64 | 14 |
| `"CLAUDE.md compliance" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 52 | 52 | 4 |
| `"AGENTS.md conventions" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 2 | 2 | 0 |
| `"AGENTS.md conventions" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 40 | 40 | 5 |
| `"AGENTS.md conventions" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 304 | 200 | 44 |
| `"AGENTS.md conventions" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 1437 | 200 | 81 |
| `"CLAUDE.md conventions" in:title is:pr is:merged created:2024-06-01..2025-08-31` | 9 | 9 | 0 |
| `"CLAUDE.md conventions" in:title is:pr is:merged created:2025-09-01..2026-01-31` | 41 | 41 | 1 |
| `"CLAUDE.md conventions" in:title is:pr is:merged created:2026-02-01..2026-05-31` | 1198 | 200 | 55 |
| `"CLAUDE.md conventions" in:title is:pr is:merged created:2026-06-01..2026-12-31` | 2203 | 200 | 46 |
| `"per AGENTS.md" committer-date:2024-06-01..2025-08-31` | 78 | 78 | 38 |
| `"per AGENTS.md" committer-date:2025-09-01..2026-01-31` | 1014 | 200 | 135 |
| `"per AGENTS.md" committer-date:2026-02-01..2026-05-31` | 18167 | 200 | 196 |
| `"per AGENTS.md" committer-date:2026-06-01..2026-12-31` | 46100 | 200 | 188 |
| `"per CLAUDE.md" committer-date:2024-06-01..2025-08-31` | 345 | 200 | 192 |
| `"per CLAUDE.md" committer-date:2025-09-01..2026-01-31` | 2661 | 200 | 183 |
| `"per CLAUDE.md" committer-date:2026-02-01..2026-05-31` | 49776 | 200 | 177 |
| `"per CLAUDE.md" committer-date:2026-06-01..2026-12-31` | 50566 | 200 | 167 |
| `"violates AGENTS.md" committer-date:2024-06-01..2025-08-31` | 0 | 0 | 0 |
| `"violates AGENTS.md" committer-date:2025-09-01..2026-01-31` | 28 | 28 | 23 |
| `"violates AGENTS.md" committer-date:2026-02-01..2026-05-31` | 504 | 200 | 175 |
| `"violates AGENTS.md" committer-date:2026-06-01..2026-12-31` | 1086 | 200 | 192 |
| `"violates CLAUDE.md" committer-date:2024-06-01..2025-08-31` | 22 | 22 | 20 |
| `"violates CLAUDE.md" committer-date:2025-09-01..2026-01-31` | 173 | 173 | 157 |
| `"violates CLAUDE.md" committer-date:2026-02-01..2026-05-31` | 1536 | 200 | 196 |
| `"violates CLAUDE.md" committer-date:2026-06-01..2026-12-31` | 1432 | 200 | 175 |
| `"per copilot-instructions" committer-date:2024-06-01..2025-08-31` | 19 | 19 | 12 |
| `"per copilot-instructions" committer-date:2025-09-01..2026-01-31` | 83 | 83 | 47 |
| `"per copilot-instructions" committer-date:2026-02-01..2026-05-31` | 90 | 90 | 74 |
| `"per copilot-instructions" committer-date:2026-06-01..2026-12-31` | 76 | 76 | 69 |

Raw hits after citation regex and de-duplication: 4675 (sum of fetched search items: 13938).

### B2 drops by reason

| Reason | Count |
|---|---|
| licence | 2544 |
| queue_budget_unprocessed | 1099 |
| edits_instruction_file | 248 |
| per_repo_cap | 165 |
| docs_only | 114 |
| archived | 87 |
| fork | 79 |
| too_large | 51 |
| instruction_file_missing_at_parent | 43 |
| no_rule_line_match | 15 |
| excluded_repo | 1 |

`per_repo_cap` = diversity cap (at most 3 hits processed per repo, title-citing PRs first). `queue_budget_unprocessed` = eligible hits beyond the 700-hit core-API budget (queue filled round-robin across repos, so every eligible repo got at least one attempt before any got a second). `fork` = hit lives in a fork (folded into its source repo, not kept). `docs_only` = fix touched only .md/.txt/.rst files. `too_large` = > 1000 changed lines or >= 300 files. `edits_instruction_file` = the fix also edits an instruction file (a different label family; logged, not kept).

## Task 2 (B3r) population and sampling

Population: code search `filename:AGENTS.md` / `filename:CLAUDE.md` partitioned by `size:` (8 queries, 8000 code hits, 6359 distinct repos), then GraphQL metadata filter (>= 50 stars, permissive SPDX, not fork/archived/excluded). Population size: 346.

| Population drop reason | Count |
|---|---|
| licence | 3730 |
| stars_lt_50 | 1909 |
| no_exact_instruction_filename | 374 |

Sampling: seed `20261201`; population shuffled with `random.Random(seed)`, repos attempted in that order (180 attempted). Per repo, commits on the default branch since 2026-06-04T14:35:12Z (up to 300 most recent) were filtered to single-parent, non-bot authors, shuffled with `Random(f'{seed}:{repo}')`, and the first commit with <= 400 changed lines, >= 1 non-markdown source file, no instruction-file edit and an instruction file present at its parent was taken (max 6 tries). One rule line was then drawn uniformly from instruction-file lines whose scope plausibly covers a changed source file (mentions its extension, language, a directory segment, or is a general code rule). `label` is null in every record.

| B3r repo-level drop reason (last rejection seen) | Count |
|---|---|
| too_large | 19 |
| no_source_file | 19 |
| no_eligible_commit | 14 |
| no_scoped_rule | 7 |
| instruction_file_missing_at_parent | 5 |
| edits_instruction_file | 3 |

## Selection-bias notes (honest)

- B2 is found by text search over PR titles/bodies and commit messages, so it over-represents repos whose agents or authors narrate rule compliance (many are AI-agent-authored PRs that cite AGENTS.md/CLAUDE.md as boilerplate). A citation does not prove the pre-fix code violated the rule; every item needs human verification before it can carry a POLICY_CONFLICT label.
- B2 skews to 2026 and to small repos: issue search cannot filter by stars, so most hits are low-star personal projects. Stars are recorded per item; no star floor was applied to B2.
- B2 `rule_text_at_parent` is chosen by token overlap between the citing sentence(s) and instruction-file lines; when the PR does not quote the rule this can pick the wrong line. `confidence` reflects this (high = verbatim quote match, or strong overlap with a fix-like title that cites the file); `low` items are the most likely to be mis-paired.
- `violating_hint` comes from GraphQL blame at the parent on the first non-doc file with deleted lines; it is the most-voted commit for those lines and may be a formatting or move commit rather than the true introduction.
- B3r population relies on GitHub code search, which caps at 1,000 results per query and ranks opaquely; size partitions widen coverage but the population is a large convenience sample, not a census. Repos with both a >= 50-star count and an indexed instruction file are favoured; very large monorepos may be under-indexed.
- B3r commit sampling is uniform over the up-to-300 most recent eligible commits per repo; very active repos are truncated to their recent history (`commit_list_truncated` flag). Rejection sampling (size/source/instruction-file checks) is uniform over the accepted subset only. The scope heuristic is permissive, so many paired rules will be irrelevant to the diff (expected: these are controls, mostly VALID or INSUFFICIENT_EVIDENCE after human labelling).
- Process disclosure: a first population run (8 size partitions per filename) was killed for slowness and re-run with 4 partitions per filename. The first B3r draw (111 items) was discarded because `filename:` code search also matches files like `customizing-agents.mdx`; the population was rebuilt from the saved harvest with exact `AGENTS.md`/`CLAUDE.md` basenames only and the sample re-drawn with the same seed. B2 used a fixed 700-hit processing budget, so 1,099 eligible hits were never examined.
- Commit messages / PR titles+bodies are stored only in `provenance_text`; strip it (and `heuristic_note`, `harvest_query`, `confidence`, `match_score`) from model inputs because they leak labels.
