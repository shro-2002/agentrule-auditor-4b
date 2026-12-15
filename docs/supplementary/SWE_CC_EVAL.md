# SWE-CC external evaluation: results

> **Published in this repository:** this document, the frozen protocol (`SWE_CC_PROTOCOL.md`), the results with per-item reference and predicted labels (`reports/supplementary/swecc_results.json`, ids only, no rule text or code) and the baseline (`src/swecc_baseline_b0.py`). **Not published:** the rendered inputs, the gold file, the raw checker rows and the build/scoring scripts that read them (`frozen/`, `raw/`, `build_ext.py`, `score_ext.py`). They contain third-party rule text and code drawn from SWE-CC and SWE-bench Verified; the hashes above identify them. Source: SWE-CC, https://github.com/dangtruong01/swe-cc-arxiv at commit `02ee1f3` (MIT licence); patches from SWE-bench Verified gold patches.

Run on 15 Dec 2026. Kaggle kernels `pv-ext-swecc-4b` and `pv-ext-swecc-9b` and dataset `pv-ext-swecc` are private and ran on free GPU. Adaption credits used: 0. No retraining. The protocol (`PROTOCOL.md`) and the sample (`frozen/`) were frozen before inference, and the hashes still match after inference. This is the final supplementary experiment.

## What this evaluation is

This is an **external checker-based validation**. It pairs **human-written patches** (SWE-bench Verified gold patches) with **AI-generated, partially human-audited checkers** (SWE-CC):

- **Rules.** The verbatim text of each project's *current* contributor documentation. Claude Opus 5 extracted it, at the SWE-CC authors' end.
- **Labels.** Verdicts from SWE-CC's deterministic checkers. An LLM agent wrote the checkers. Two humans independently audited 150 of the 823 (94.0% agreement, κ = 0.72, 87.2% accepted). **No individual reference label in this set has been confirmed by a human.**
- **Retrospective.** The rules were not checked for the time each patch was written (2016 to 2023). The question is "does this change conflict with the currently documented rule", not "did the author break a rule in force at the time".
- **Separate.** This set is reported apart from the V1 frozen benchmark and the 21-item supplementary set, and never pooled with them.

## Sample and exclusions

- **Sample.** 99 rows: 50 VIOLATION and 49 VALID.
- **Projects (VIOLATION / VALID).** django 27/27, sympy 17/17, astropy 4/3, scikit-learn 2/2.
- **Spread.** 68 SWE-bench instances and 30 rules. Rule families: docstrings 30 rows, language and framework style 55 rows, tests and test style 14 rows. In 49 of the 99 rows the evidence file is a test file.
- **Sample hashes.** Inputs `f0fd359a…d4569`, gold `d6086221…9083a`, seed 20261215. The full list, and the per-rule class counts, are in `frozen/manifest.json`.
- **Collection.** 453 instances scored across 9 projects: sympy, django, astropy, scikit-learn, matplotlib, pylint, pytest, requests, xarray. They produced 7,247 pass/fail verdicts. sphinx, flask and seaborn (47 instances) were never scored. scikit-learn was rerun once after a project-name fix (`scikit` → `scikit-learn`). Collection is closed.

### Excluded before the draw

| Reason | Violation rows | Compliant rows |
|---|---:|---:|
| Not direct evidence, not ok, or heuristic | 2,233 | 1,990 |
| Not an exact, output-only check | 823 | 0 |
| Commit, PR or AI-policy rule (no real commit or PR text) | 184 | 322 |
| Execution-dependent verdict ("never ran …") | 173 | 0 |
| Instance with a broken file reconstruction | 63 | 14 |

Candidates left after screening: 123 violation rows and 1,322 compliant rows.

### Excluded during the draw

| Reason | Count |
|---|---:|
| Violation not visible in the rendered 9,000-character diff (the target's first line or added lines not shown) | 23 |
| Compliant row whose satisfied target is not on changed lines of the rendered diff (the rule did not apply to the change) | 32 |
| Compliant row not reproducible as all-satisfied when re-run | 0 |

There are 49 VALID rows, not 50, because only 3 Astropy compliant rows passed validation.

## Results

Positive = VIOLATION. A system counts as predicting positive when it outputs `POLICY_CONFLICT`. Every system parsed 99 of 99 outputs.

| System | BA | BA 95% CI (instances) | BA 95% CI (rules) | Precision | Recall | F1 | FPR | TP / FN / FP / TN | Labels |
|---|---:|---|---|---:|---:|---:|---:|---|---|
| S3 prompted 4B | 0.500 | [0.500, 0.500] | [0.500, 0.500] | n/a | 0.000 | 0.000 | 0.000 | 0 / 50 / 0 / 49 | VALID 99 |
| S3u format-matched 4B | 0.500 | [0.500, 0.500] | [0.500, 0.500] | n/a | 0.000 | 0.000 | 0.000 | 0 / 50 / 0 / 49 | VALID 99 |
| **T1 AgentRule-Auditor-4B** | 0.510 | [0.466, 0.554] | [0.465, 0.557] | 0.600 | 0.060 | 0.109 | 0.041 | 3 / 47 / 2 / 47 | VALID 94, POLICY_CONFLICT 5 |
| S6 prompted 9B | 0.500 | [0.500, 0.500] | [0.500, 0.500] | n/a | 0.000 | 0.000 | 0.000 | 0 / 50 / 0 / 49 | VALID 99 |
| B0 deterministic baseline | 0.600 | [0.548, 0.663] | [0.500, 0.731] | 1.000 | 0.200 | 0.333 | 0.000 | 10 / 40 / 0 / 49 | POLICY_CONFLICT 10, VALID 89 |

Recall and FPR 95% CI (instance clusters):

- S3 prompted 4B: recall [0.000, 0.000], FPR [0.000, 0.000]
- S3u format-matched 4B: recall [0.000, 0.000], FPR [0.000, 0.000]
- **T1 AgentRule-Auditor-4B**: recall [0.000, 0.136], FPR [0.000, 0.106]
- S6 prompted 9B: recall [0.000, 0.000], FPR [0.000, 0.000]
- B0 deterministic baseline: recall [0.095, 0.326], FPR [0.000, 0.000]

| Paired comparison | BA difference | 95% CI (instances) | Rows only T1 got right | Rows only the other got right | Exact McNemar p |
|---|---:|---|---:|---:|---:|
| T1 − S3 | +0.010 | [-0.034, 0.054] | 3 | 2 | 1.0 |
| T1 − S3u | +0.010 | [-0.034, 0.054] | 3 | 2 | 1.0 |
| T1 − S6 | +0.010 | [-0.034, 0.054] | 3 | 2 | 1.0 |
| T1 − B0 | -0.090 | [-0.170, -0.020] | 3 | 12 | 0.0352 |

**Per project** (each cell is TP/FN on violations and FP/TN on compliant rows)

| project | n (viol / valid) | S3 prompted 4B | S3u format-matched 4B | T1 AgentRule-Auditor-4B | S6 prompted 9B | B0 deterministic baseline |
|---|---|---|---|---|---|---|
| astropy | 4 / 3 | 0/4 · 0/3 | 0/4 · 0/3 | 0/4 · 0/3 | 0/4 · 0/3 | 0/4 · 0/3 |
| django | 27 / 27 | 0/27 · 0/27 | 0/27 · 0/27 | 3/24 · 1/26 | 0/27 · 0/27 | 10/17 · 0/27 |
| scikit-learn | 2 / 2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 |
| sympy | 17 / 17 | 0/17 · 0/17 | 0/17 · 0/17 | 0/17 · 1/16 | 0/17 · 0/17 | 0/17 · 0/17 |

**Per category** (each cell is TP/FN on violations and FP/TN on compliant rows)

| category | n (viol / valid) | S3 prompted 4B | S3u format-matched 4B | T1 AgentRule-Auditor-4B | S6 prompted 9B | B0 deterministic baseline |
|---|---|---|---|---|---|---|
| Documentation and docstrings | 21 / 9 | 0/21 · 0/9 | 0/21 · 0/9 | 0/21 · 0/9 | 0/21 · 0/9 | 0/21 · 0/9 |
| Language and framework style | 24 / 31 | 0/24 · 0/31 | 0/24 · 0/31 | 1/23 · 1/30 | 0/24 · 0/31 | 10/14 · 0/31 |
| Tests and test style | 5 / 9 | 0/5 · 0/9 | 0/5 · 0/9 | 2/3 · 1/8 | 0/5 · 0/9 | 0/5 · 0/9 |

**Per rule** (each cell is TP/FN on violations and FP/TN on compliant rows)

| rule | n (viol / valid) | S3 prompted 4B | S3u format-matched 4B | T1 AgentRule-Auditor-4B | S6 prompted 9B | B0 deterministic baseline |
|---|---|---|---|---|---|---|
| ASTROPY-C085 | 4 / 1 | 0/4 · 0/1 | 0/4 · 0/1 | 0/4 · 0/1 | 0/4 · 0/1 | 0/4 · 0/1 |
| ASTROPY-C100 | 0 / 2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 |
| DJANGO-C004 | 6 / 6 | 0/6 · 0/6 | 0/6 · 0/6 | 0/6 · 0/6 | 0/6 · 0/6 | 6/0 · 0/6 |
| DJANGO-C005 | 4 / 1 | 0/4 · 0/1 | 0/4 · 0/1 | 0/4 · 0/1 | 0/4 · 0/1 | 4/0 · 0/1 |
| DJANGO-C009 | 2 / 2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 | 0/2 · 0/2 |
| DJANGO-C013 | 6 / 0 | 0/6 · 0/0 | 0/6 · 0/0 | 1/5 · 0/0 | 0/6 · 0/0 | 0/6 · 0/0 |
| DJANGO-C022 | 1 / 3 | 0/1 · 0/3 | 0/1 · 0/3 | 0/1 · 0/3 | 0/1 · 0/3 | 0/1 · 0/3 |
| DJANGO-C023 | 3 / 3 | 0/3 · 0/3 | 0/3 · 0/3 | 0/3 · 0/3 | 0/3 · 0/3 | 0/3 · 0/3 |
| DJANGO-C035 | 0 / 3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 |
| DJANGO-C041 | 0 / 3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 | 0/0 · 0/3 |
| DJANGO-C042 | 0 / 6 | 0/0 · 0/6 | 0/0 · 0/6 | 0/0 · 1/5 | 0/0 · 0/6 | 0/0 · 0/6 |
| DJANGO-C091 | 5 / 0 | 0/5 · 0/0 | 0/5 · 0/0 | 2/3 · 0/0 | 0/5 · 0/0 | 0/5 · 0/0 |
| SCIKIT-LEARN-C147 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SCIKIT-LEARN-C183 | 2 / 0 | 0/2 · 0/0 | 0/2 · 0/0 | 0/2 · 0/0 | 0/2 · 0/0 | 0/2 · 0/0 |
| SCIKIT-LEARN-C185 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C076 | 0 / 6 | 0/0 · 0/6 | 0/0 · 0/6 | 0/0 · 0/6 | 0/0 · 0/6 | 0/0 · 0/6 |
| SYMPY-C084 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 1/0 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C085 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C113 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C168 | 0 / 2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 | 0/0 · 0/2 |
| SYMPY-C170 | 4 / 2 | 0/4 · 0/2 | 0/4 · 0/2 | 0/4 · 0/2 | 0/4 · 0/2 | 0/4 · 0/2 |
| SYMPY-C176 | 1 / 0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 |
| SYMPY-C180 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C181 | 3 / 0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 |
| SYMPY-C183 | 5 / 0 | 0/5 · 0/0 | 0/5 · 0/0 | 0/5 · 0/0 | 0/5 · 0/0 | 0/5 · 0/0 |
| SYMPY-C184 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C191 | 3 / 0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 | 0/3 · 0/0 |
| SYMPY-C192 | 1 / 0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 | 0/1 · 0/0 |
| SYMPY-C193 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |
| SYMPY-C197 | 0 / 1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 | 0/0 · 0/1 |

### Evidence grounding (deterministic, T1 only, since it is the only model with true positives)

**Pre-registered criterion: 3 of 3 T1 true positives are grounded**, which is 3 of 50 violations (0.06). Each of the three names the violating test model or call, through an identifier from the checker snippet.

An exploratory stricter check, added after inference and not pre-registered, asks whether the evidence quotes the violating line itself. **Only 1 of 3 does:** DJANGO-C013 quotes `with self.assertRaises(...)`. The two DJANGO-C091 hits quote a *use* of the test-local model, not the unwrapped model definition. They therefore point at the right object, but do not state the reason it breaks the rule.

## Reading the results

1. **Every language model is at or near chance.**
   - S3, S3u and S6 answer VALID on all 99 rows.
   - T1 flags 5 rows: 3 correct, 2 false alarms. Recall is 0.06 (CI 0.00 to 0.14), FPR 0.04, BA 0.510 (CI 0.466 to 0.554).
   - T1's lead over the base models is +0.010 BA (CI −0.034 to +0.054, McNemar p = 1.0). **That is not a meaningful difference.**
2. **The independent deterministic baseline beats every model.**
   - B0 gets BA 0.600 (CI 0.548 to 0.663) with no false positives, but only on the 10 line-length rows.
   - T1 minus B0 is −0.090 BA (CI −0.170 to −0.020, McNemar p = 0.035).
   - Mechanical, measurable rules suit a 10-line program better than a 4B model reading a diff.
3. **Where T1 detects anything.**
   - All 3 hits are on Django test-idiom rules: C013 `assertRaises`, 1 of 6; C091 `isolate_apps`, 2 of 5.
   - 0 of 21 docstring-structure violations.
   - 0 of 10 line-length violations, even though the limit is stated as a number in the rule.
   - 0 of 7 violations in astropy and scikit-learn.
4. **Consistent with earlier findings, and more negative.**
   - The supplementary set (8 of 21 human-cited conflicts) already showed weak recall on conventional style guides: 7 of 20 there, 0 of 5 on yt-dlp idioms. Here it is 3 of 50.
   - The tuned model is conservative and rarely flags. It does not over-flag on applicable, satisfied rules (FPR 0.04). On mechanical style rules taken from contributor guides, it is not a useful detector.

## Limitations

- **Labels.** AI-written checkers, of which 18% were human-audited at the population level. No item-level human validation, and literal readings: SymPy C183 demands an `Examples` section even in test-helper docstrings. Some VIOLATION labels may not match what maintainers enforce, which would depress recall for every system equally.
- **Mechanical rules.** Line length, docstring layout, import order and test idioms. This is not the semantic agent-instruction conflict that V1 targets. The input format is also V1's, built for agent-instruction files (AGENTS.md and similar); here the "entry" is a sentence from a contributor guide. The prompt's "most entries stay valid" prior probably pushes the base models to answer VALID on every row.
- **Limited diversity.** 4 projects, and django plus sympy make up 88 of the 99 rows (erratum: the original write-up said 78; the sample table above gives 54 + 34 = 88). 30 rules, many with a single row, so per-rule cells are anecdotal.
- **Historical mismatch.** Current documentation is applied to patches from 2016 to 2023, so the evaluation is retrospective.
- **Contamination.** SWE-bench Verified patches are probably in Qwen3.5 pretraining. That contamination would favour knowing the patch, not judging rule compliance.
- **Uncertainty.** Rows repeat instances (2 per instance at most) and rules (6 at most), and the CIs resample both. A degenerate system that always predicts VALID gets a zero-width CI at 0.5.

## Deviations from the protocol

1. `score_ext.py` crashed on the precision CI for systems that never predict positive, because every resample was undefined. It was fixed after inference to report that interval as undefined. No metric definition changed. File hash after the fix: `e9633f88…bd9f6`.
2. Two changes made before freezing (dry runs, no model outputs existed yet). Visibility was tightened so that the target's first line must be shown. The VALID quota for Astropy was short, so VALID has 49 rows.
3. The stricter grounding check above was added after inference and is labelled exploratory.

## Artefacts

| Path | Content |
|---|---|
| `frozen/ext_inputs.jsonl`, `frozen/ext_gold.jsonl`, `frozen/manifest.json` | The frozen sample |
| `PROTOCOL.md` | The frozen protocol |
| `raw/checker_rows.jsonl.gz` | All checker rows |
| `preds/` | Predictions (S3 `23392c7c…`, S3u `c2e7f45d…`, T1 `bb1a65b4…`, S6 `69ec765f…`, B0 `9f57e826…`) and Kaggle logs |
| `results_ext.json` | Full metrics, breakdowns and per-item labels |
| `gold_runs.py`, `build_ext.py`, `baseline_b0.py`, `score_ext.py` | Pipeline scripts |
