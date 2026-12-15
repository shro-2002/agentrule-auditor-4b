# Iterative Adaptation and Model Selection (supplementary research)

**This is supplementary research. It is not the released model's performance.** The released model is V1 (AgentRule-Auditor-4B, AutoScientist run `661d045f`). Its pre-registered headline result is the frozen-benchmark evaluation in the model card. The V2 model described here was trained, evaluated and **rejected**; it is not released.

## 1. Diagnosis: V1's training data was confounded

An audit of V1's 1,328 training rows found that each label could be read from where the row came from:

| Source | Rows | Labels | Path-check line | Repair |
|---|---|---|---|---|
| Real repositories | 450 | all STALE_FACT | always filled | only here |
| Programmatic generator | 818 | POLICY_CONFLICT / VALID | always `none` | never |
| Invent pilot | 60 | POLICY_CONFLICT / VALID | always `none` | never |

INSUFFICIENT_EVIDENCE had 0 training rows.

**Shortcut-learning hypothesis:** V1 learned "real-looking diff or path cue → STALE_FACT plus a rewrite" rather than rule reasoning. Supporting evidence:
- all 8 rule rewrites on the frozen benchmark are POLICY_CONFLICT items mislabelled STALE_FACT with a repair;
- 20 of 27 false flags there are STALE_FACT;
- none of those benchmark inputs carries a path cue.

This is strongly supported but not proven, because no ablation was run.

## 2. Targeted redesign: 1,328 → 2,260 training rows

Kept: V1's 450 real stale facts and 400 of its programmatic pairs. Added 1,410 rows built on real commit and PR diffs from 422 repositories. Every label is checked by script.

| Block | Rows | Purpose |
|---|---|---|
| Rule-breaking or compliant line injected into a real diff | 600 | Policy decisions on real code; evidence must quote the violating line |
| Lexical decoys | 200 | Rule words appear only in comments, strings or removed lines (VALID) |
| Keyword-free violations | 150 | Violations without the rule's words |
| Protected-path rules with filled path checks | 200 | Rules that must never be rewritten, even when a path changes |
| Renames of real files | 100 | Stale facts whose repair changes only the path |
| Folder-scoped rules with the in-scope file not shown | 160 | INSUFFICIENT_EVIDENCE |

Labels: VALID 825, POLICY_CONFLICT 725, STALE_FACT 550, INSUFFICIENT_EVIDENCE 160. No Invent or Adaptive Data rewriting, and no augmentation rows. No rule subject from any evaluation set was used, and all evaluation repositories are excluded.

**Quality controls:**
- 0 failures in the script checks.
- 0 duplicates.
- 0 overlap (organisation or near-duplicate) with any evaluation set.
- Two blind AI-reader audit rounds. Round 1 led to dropping two invalid constructions. Round 2 found 0 wrong labels in 132 sampled rows, with 3 unclear.

## 3. Second AutoScientist run

Run `a37e1d48`: Qwen3.5-4B from the original base, instruction SFT, 2 iterations, platform-selected hyperparameters (best: 3 epochs, learning rate 2e-4, LoRA r 32). Best judge win rate 0.627 (V1: 0.592). The run was covered by an AutoScientist voucher, so 0 credits were deducted.

## 4. Results on a fresh evaluation set E (299 items, frozen before training)

95% intervals are paired cluster-bootstrap intervals over host repositories.

| Metric | V1 | V2 | V2 − V1 [95% CI] | Pre-registered criterion |
|---|---|---|---|---|
| Balanced accuracy | 0.591 | 0.924 | +0.33 [+0.29, +0.38] | reported |
| Unauthorised rule rewrites | 16 | 0 | [−24, −8] | 0: **met** |
| Evidence-grounded conflict recall | 0.688 | 0.725 | [−0.11, +0.18] | ≥ V1 + 0.15: **not met** |
| Insufficient-evidence recall | 0.00 | 1.00 | | ≥ 0.40: met |
| False positives on VALID | 0.278 | 0.096 | [−0.28, −0.09] | ≤ 0.12: met |
| Repair quality on stale facts | 0.900 | 0.795 | [−0.24, 0.00] | ≥ 0.80: **not met** (by 0.005) |

Six of eight acceptance criteria were met. **Two failed (A2 and A7), so V2 was not accepted.** Two regression safety checks also failed (S1 and S3; section 5). No threshold was changed.

## 5. Regression on the inspected evaluation sets

These sets were inspected before V2 was designed. They serve only as regression checks, each with a pre-registered safety threshold.

| Set | V1 | V2 | Pre-registered safety check | Result |
|---|---|---|---|---|
| Frozen benchmark (232, AI-labelled): balanced accuracy | 0.462 | **0.410** | S1: ≥ V1 − 0.02 | **fail** |
| Frozen benchmark: rule rewrites / false flags on VALID | 8 / 0.174 | 1 / **0.458** | S1: rewrites ≤ 8 | pass |
| SWE-CC (99, AI-written checkers; see `SWE_CC_EVAL.md`): recall / false-positive rate / balanced accuracy | 0.06 / 0.04 / 0.51 | 0.18 / 0.00 / 0.59 | S2: FPR ≤ 0.10 | pass |
| Human-evidenced examples (21): conflict recall | 8/21 | **3/21** | S3: ≥ 6/21 | **fail** |

**Pre-registered checks failed by V2:**
- A2 and A7 on the fresh set (section 4);
- S1 and S3 on these regression sets.

On SWE-CC, V2's 0.59 is still below the 10-line deterministic baseline's 0.600 there.

**Abstention-shortcut hypothesis:** on the benchmark, V2 labels 58 of 155 VALID items INSUFFICIENT_EVIDENCE. Real diffs are truncated and list files that aren't shown. V2 appears to have learned "listed but not shown → abstain" from the way its abstention rows were built. The fresh set E uses the same construction, so it could not reveal this. This is a hypothesis, not tested by ablation.

## 6. Decision

V1 is retained, based on the evidence:
- two frozen acceptance criteria (A2, A7) and two regression safety checks (S1, S3) failed;
- V2 regresses on AI-labelled real-world data and on human-evidenced examples.

The 0.924 balanced accuracy is V2's score on a transformed evaluation set. It is not the performance of the released model.

**What carries forward as a finding:**
- removing the source-label confound eliminated rule rewrites on fresh data (16 → 0) and nearly on the benchmark (8 → 1);
- abstention data needs real truncated-diff negatives.

No further training was done.

## Evaluation data types (do not conflate)

| Type | Set | Labels |
|---|---|---|
| **Transformed evaluation data** | Fresh set E: 259 transformed real diffs (injected line, written rule, rename or hidden file) + 40 real, unmodified stale facts | Script-verified, not human-assigned |
| **AI-labelled real-world data** | Frozen benchmark (232): labels by an AI annotator (OpenAI Codex), κ 0.45 against a 9B rater. SWE-CC (99): AI-written checkers, partly human-audited at population level only | AI |
| **Human-evidenced examples** | 21 maintainer-flagged violations: violation from the maintainer's review comment; applicability AI-adjudicated by a single rater | Human evidence, AI adjudication |

The frozen benchmark is **not** human-labelled.

## Required disclosures

- **E is not naturally occurring data:** 259 of its 299 items are transformed real diffs, not human-labelled examples. E1 shares the training set's injection machinery, though not its rule families, snippets or repositories.
- **Non-compiling injections:** in a blind audit, 12 of 66 sampled injected training rows (18%) contained a line that would not compile or run where it sits. Protected-path rows use fabricated stub files.
- **Template reuse:** injected code comes from a small set of templates per family.
- **Failed data gates:** three pre-registered metadata shortcut gates failed and were accepted as an owner-approved exception for this exploratory run:
  - 3-way provenance: 0.524 against a bar of 0.40;
  - provenance plus host reuse: 0.598 against 0.45;
  - all metadata features combined: 0.601 against 0.50.

  All gates on model-visible features passed. Not all data-quality gates passed.
- **Inspected sets:** the benchmark, the 21 human-evidenced items and SWE-CC were inspected before V2 was designed and were not used to tune it.
- **Credits:** two AutoScientist runs completed. 10 credits deducted in total, for the Invent pilot, according to the account ledger; the second run was covered by a voucher. No money was spent.
