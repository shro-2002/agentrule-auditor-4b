# SWE-CC external evaluation: frozen protocol

> **Published in this repository:** this document, the frozen protocol (`SWE_CC_PROTOCOL.md`), the results with per-item reference and predicted labels (`reports/supplementary/swecc_results.json`, ids only, no rule text or code) and the baseline (`src/swecc_baseline_b0.py`). **Not published:** the rendered inputs, the gold file, the raw checker rows and the build/scoring scripts that read them (`frozen/`, `raw/`, `build_ext.py`, `score_ext.py`). They contain third-party rule text and code drawn from SWE-CC and SWE-bench Verified; the hashes above identify them. Source: SWE-CC, https://github.com/dangtruong01/swe-cc-arxiv at commit `02ee1f3` (MIT licence); patches from SWE-bench Verified gold patches.

Frozen 15 Dec 2026 at 12:10 IST, before any model inference. Once inference runs, nothing in this file, in `frozen/` or in `build_ext.py` changes. Any later deviation is reported as a deviation.

## What this is

This is an external validation of AgentRule-Auditor-4B. The references are checker verdicts on human-written patches. It is separate from the frozen V1 benchmark and from the 21-item supplementary set; the three sets are reported separately and never pooled.

- **Patches.** SWE-bench Verified gold patches: code plus test patch, written by humans and merged upstream.
- **Rules.** The verbatim `Original text` from the projects' current contributor documentation, as SWE-CC extracted it (Claude Opus 5 did the extraction and classification at the benchmark authors' end).
- **Labels.** Verdicts from SWE-CC's deterministic checkers. An LLM agent wrote the checkers. Two humans independently audited 150 of the 823 (94.0% agreement, κ = 0.72, 87.2% accepted). Which checkers were audited is not released, so **no individual reference label in this set has been confirmed by a human.**
- **Retrospective.** Rules come from current documentation, not the documentation at the time of each patch (2016 to 2023). The task is "does this change conflict with the currently documented rule". The patch authors were not necessarily bound by that rule at the time. We did not check historical applicability; it was impractical within the time box.

## Sample (frozen/manifest.json)

| Item | Value |
|---|---|
| `ext_inputs.jsonl` SHA-256 | `f0fd359a59ed2550a7d559d733cb36b28a722377cf9fbf59d73d1c658e2d4569` |
| `ext_gold.jsonl` SHA-256 | `d60862211cd1cb9330a872e09807d2b9e69c6a11ee647e6823e4c4097059083a` |
| `raw/checker_rows.jsonl.gz` SHA-256 | `ead5a504121188ee1cfaf9a6895339ca8594a00812f3e68ae1367e185411edc2` |
| `build_ext.py` SHA-256 | `a2380db7968e3b57a7630cffcdafe83cc8ab51806c07c10da898f60270e8b42f` |
| Seed | 20261215 |
| Rows | 99: 50 VIOLATION, 49 VALID |
| Projects (VIOLATION / VALID) | django 27/27, sympy 17/17, astropy 4/3, scikit-learn 2/2 |
| Instances / rules | 68 / 30 |
| Caps | 2 rows per instance and 6 per rule, within each class |

There are 49 VALID rows, not 50, because only 3 Astropy compliant rows passed validation. The per-rule counts and every exclusion count are in `manifest.json`.

Source scope: 9 projects scored, 0 overlapping V1. sympy, django, astropy and scikit-learn contribute rows. requests, pytest, xarray, matplotlib and pylint produced no violation that passed validation. scikit-learn was rerun once, after a project-name fix. Collection is closed.

## Reference evidence validation (`build_ext.py`)

- **Excluded at the row level:**
  - non-direct, non-ok or heuristic verdicts
  - checks that are not exact output checks
  - commit, PR and AI-policy rules
  - execution-dependent notes ("never ran" and similar)
  - violations that already existed before the patch
  - instances with a broken file reconstruction
- **VIOLATION:** the checker's violating target must sit on added lines inside the 9,000-character rendered diff, and the target's first line must be shown as well.
- **VALID:** re-running SWE-CC's own `precondition` and `pass_condition` must show the rule fired on this patch and every target was satisfied. A satisfied target must sit on added lines of the rendered diff, with its first line shown. This means the rule applied to the change; it was not just irrelevant to it.

## Input

V1 `prompts.render_input`:

- `file` = source page and section
- `old_entry` = verbatim original rule text
- `context` = none
- `code_files` = all patch files
- `code_diff` = the evidence file's diff (up to 9,000 characters)

No gold fields appear in the inputs.

## Systems

All systems use the same rows and the same settings as the supplementary run: Kaggle 2×T4, fp16, greedy, batch 4, 4,608 input tokens, 320 new tokens, transformers 5.26.0.

| ID | System |
|---|---|
| S3 | Qwen3.5-4B base, optimised prompt as the system message |
| S3u | Qwen3.5-4B base, the same prompt prepended to the user turn (training format) |
| T1 | AgentRule-Auditor-4B (AutoScientist adapter via `load_adapter.py`, user-turn format) |
| S6 | Qwen3.5-9B base, system-message format (run if practical) |
| B0 | Independent deterministic baseline (`baseline_b0.py`). It sees only the rendered input. If the rule text states a limit of the form "N characters/chars/columns", it predicts VIOLATION when any added line in the diff is longer than N. Otherwise it predicts VALID. It does not use the SWE-CC checkers. |

The SWE-CC checkers produce the labels. They are not a competing system.

## Metrics (`score_ext.py`)

- **Positive class.** VIOLATION. A prediction is positive if and only if the parsed label is `POLICY_CONFLICT`; the V1 parser and its keyword fallback are used. Every other label counts as negative. The full label distribution and the parse rate are also reported.
- **Headline metrics.** Balanced accuracy, precision, recall, F1, false-positive rate and the confusion matrix for each system. These are also broken down by project, by rule, by rule category, and by whether the evidence file is a test file.
- **Evidence-grounded detection (deterministic).** A true positive counts as grounded if the model's `evidence` string (case-insensitive) contains any of:
  - the evidence file's basename
  - an identifier of 4 or more characters from the checker snippet, excluding the generic words `class, function, method, docstring, self, return, import`
  - the first 20 characters of a stripped violating line, when that line is at least 20 characters long

  Grounding is reported as grounded TP / TP and grounded TP / 50.
- **Uncertainty.** 95% percentile intervals from 10,000 cluster-bootstrap resamples, computed twice: once resampling instances (software tasks) and once resampling rules. Paired comparisons of T1 against S3, S3u, S6 and B0 use the bootstrap interval of the balanced-accuracy difference (instance clusters) and an exact McNemar test on discordant rows.
- **Reporting.** All systems and all results are reported, favourable or not.
