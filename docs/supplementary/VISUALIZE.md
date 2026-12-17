# Adaption Visualize: post-hoc audit of the V1 training data

**What this is:** after training, we used Adaption Visualize (in the Adaption app) to audit the V1 training set. We asked three questions about it.

**What this is not:** Visualize did not influence training, the data mix, or the decision to reject V2. Everything here was run on 17 December 2026, after the V1 adapter was frozen. No Adaption credits were spent on retraining.

- **Dataset:** `policy-audit-train-v1` (Adaption dataset `81b7d074-33df-47cb-a20d-d86bea40343e`). It is the training set of the released V1 run `661d045f-258a-4b3d-92ff-72c78756c020`.
- **Local reference:** `data/train/final_manifest.json` in the private working repository: 1,328 train rows, `train_sha256 3c98f441…`. That file is not distributed.
- **How the answers were recorded:** each question was asked on its own. The answers are reported as Visualize gave them, including any that would have contradicted our expectations. Charts are in [`visualize/`](visualize/).

## V1. Label distribution

> *What is the distribution of labels in the completions?*

| Label | Visualize | Training manifest |
|---|---|---|
| POLICY_CONFLICT | 460 (34.6%) | 460 |
| STALE_FACT | 450 (33.9%) | 450 |
| VALID | 418 (31.5%) | 418 |
| **Total** | **1,328** | **1,328** |

- **Agreement:** exact, for every label.
- **Finding:** the training data contains no `INSUFFICIENT_EVIDENCE` or `SUPERSEDED_DECISION` rows. This is consistent with V1 scoring 0/4 on `INSUFFICIENT_EVIDENCE` in the frozen benchmark. V1 was never trained to emit that label.

Chart: [`visualize/v1_label_distribution.png`](visualize/v1_label_distribution.png)

## V2. Path-check lines versus label (source-label shortcut)

> *How does the label relate to whether the prompt contains path-check lines?*

- **Answer:** every prompt that lists a removed path is labelled `STALE_FACT`. Prompts with no paths listed are split between `VALID` and `POLICY_CONFLICT`, at about 48% and 52% (418 and 460 of 878 rows).
- **Finding:** this confirms a shortcut we already disclose. The presence of path-check lines alone predicts `STALE_FACT` perfectly in training. All 450 `STALE_FACT` rows come from the real mined source, and none of the programmatic or Invent rows have path-check lines.
- **What this means:** V1's `STALE_FACT` behaviour may rely on this cue rather than on reasoning about the stale fact. We did not test this with a counterfactual. Treat `STALE_FACT` results with that caveat.

Chart: [`visualize/v2_path_check_vs_label.png`](visualize/v2_path_check_vs_label.png)

## V4. Rule-word overlap (keyword-shortcut control)

> *Do rule words appear in the code diff more often for violations than for compliant rows?*

| Verdict | Rows | Rows with ≥1 matching rule word | Share | Mean matching words |
|---|---|---|---|---|
| POLICY_CONFLICT | 460 | 143 | 31.1% | 0.40 |
| VALID | 418 | 138 | 33.0% | 0.56 |

- **Answer (Visualize):** no. Rule words were slightly *less* likely to appear in the added lines of violation diffs. The difference is not significant (Fisher's exact p = 0.56). When common words are kept rather than filtered out, the gap reverses further: 47.6% for violations versus 61.2% for compliant rows.
- **Method (as Visualize described it):** exact word overlap between the instruction entry and the added diff lines, after splitting identifiers and excluding common and code-boilerplate words. `STALE_FACT` rows were excluded.
- **Our check:** we recomputed Fisher's exact test from the counts above and got p = 0.563 (odds ratio 0.92). We did not re-implement Visualize's tokenisation.
- **Finding:** in the training data, simple lexical overlap between rule and diff does not separate violations from compliant rows. So a "rule word appears in the diff" shortcut was not available to V1 for this label pair. This addresses only that one shortcut. It does not show that V1 reasons about the rule.

Screenshot of the answer: [`visualize/v4_rule_word_overlap.png`](visualize/v4_rule_word_overlap.png).

## Not run

We did not run three further questions: V3 (topic balance by rule family), V5 (empty or very long diffs) and V6 (examples of proposed repairs). We chose not to: V1, V2 and V4 cover the label-balance and shortcut questions that matter for interpreting the benchmark.
