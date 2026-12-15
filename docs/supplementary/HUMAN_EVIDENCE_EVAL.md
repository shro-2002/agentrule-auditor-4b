# Supplementary evaluation: 21 human-cited policy conflicts (exploratory, not a benchmark)

> Exploratory, positive-only, human-evidenced and AI-adjudicated. It is not a fully human-labelled benchmark and does not replace the frozen V1 benchmark.

Date: 15 December 2026. Spend: 0 Adaption credits; one private Kaggle GPU run (2×T4, about 13 minutes).
V1 artefacts unchanged: `freeze.py --check` reports "benchmark v1 intact", 66/66 tests passed in the private workspace (with restricted data present), and the adapter SHA-256 (`adac0ecc…`) matched the value recorded at the V1 freeze. Public-clone test counts are in `docs/REPRODUCIBILITY.md`. These items were not used for training or tuning.

## What this is, and what it is not

These are the 21 rows accepted by the feasibility pilot (`HUMAN_EVIDENCE_FEASIBILITY.md`). In each, a repository maintainer wrote a review comment saying the code broke a written repository rule, and a later commit changed that code.

This is **not** an independent human-labelled benchmark:
- **Positive-only.** All 21 items are policy conflicts, so this measures recall only. A model that flags everything would score 21/21; false-positive behaviour must come from the frozen V1 benchmark.
- **Concentrated.** 17 of 21 items come from 3 repositories (fluent-bit 6, openthread 6, yt-dlp 5); 7 repositories in total.
- **Mostly off-domain.** 20 items cite contributor style guides (`CONTRIBUTING.md`, `STYLE_GUIDE.md`). One cites an AI coding-agent rule file (`.cursor/rules/typescript_tests.mdc`). V1 targets agent instruction files.
- **AI-assisted adjudication.** Whether the rule applies and whether the fix addresses it was judged by Claude in a single pass, with no second rater. The violation itself, and which rule section it concerns, come from the maintainer's comment.
- **Rule entries are sections.** For 19 items the reviewer linked a section heading, so the model input contains the whole section (up to 8 lines, often several rules) rather than one bullet as in V1.

## Setup

Inputs follow V1's schema (`render_input` in `release/hf/prompts.py`): the rule file pinned to the commit the reviewer saw, the linked section, line or quoted rule, the next 6 lines, the commented file's path, and its patch from the PR base to that commit. Every commented line falls inside V1's 9,000-character diff budget, and the longest prompt was 3,409 tokens, below the 4,608 limit.

Systems and settings copy V1: Qwen3.5-4B base with the optimised prompt as a system message (S3) or prepended to the user turn (S3u, the training format); the AutoScientist adapter loaded through `load_adapter.py` (T1, tuned); Qwen3.5-9B base with the S3 format (S6). fp16, greedy, batch 4, 320 new tokens, transformers 5.26.0. Kernel `pv-supp-human21-eval` and dataset `pv-supp-human21` are private.

## Results

| System | Flagged POLICY_CONFLICT | Recall | Wilson 95% | Repo-clustered bootstrap 95% | Other predictions |
|---|---|---|---|---|---|
| S3 (4B base) | 0/21 | 0.00 | 0.00–0.16 | 0.00–0.00 | VALID 21 |
| S3u (4B base, training format) | 0/21 | 0.00 | 0.00–0.16 | 0.00–0.00 | VALID 21 |
| S6 (9B base) | 0/21 | 0.00 | 0.00–0.16 | 0.00–0.00 | VALID 21 (1 parsed by keyword fallback) |
| **T1 (tuned 4B)** | **8/21** | **0.38** | 0.21–0.59 | 0.13–0.59 | VALID 13 |

Paired: the tuned model flags 8 items no baseline flags, and no baseline flags an item the tuned model misses. An exact sign test on items gives p = 0.008 against each baseline, but it treats the 21 items as independent. They are not: they come from 7 repositories, and the 8 flags from 4. **This test is not evidence that the result generalises across repositories.** The repository-clustered interval excludes 0 but rests on 7 clusters and is rough.

Domain split:
- In-domain (agent rule file, 1 item): T1 flags it; S3, S3u and S6 call it VALID.
- Conventional repository policy (20 items): T1 7/20, every baseline 0/20.

Per repository (T1): fluent-bit 3/6, openthread 3/6, oumi 1/1, streamlit 1/1, yt-dlp 0/5, MONAI 0/1, TheAlgorithms 0/1. Baselines are 0 everywhere.

### Classification recall versus evidence-grounded detection

| Measure | Tuned 4B | 4B and 9B baselines |
|---|---|---|
| Classification recall (label is POLICY_CONFLICT) | 8/21 | 0/21 |
| Evidence-grounded detection (label is POLICY_CONFLICT **and** the evidence names the violation the maintainer raised) | 2/21 | 0/21 |

The tuned model's evidence sentence names the reviewer's actual violation in **2 of its 8 hits** (`reports/supplementary/supp_evidence_check.json`, AI-judged, single rater). By that stricter standard, recall is 2/21. In the other 6, it flags the item but cites an unrelated line (for example a `logger.debug` call instead of the missing licence header).

### Representative cases

- **Success, in-domain (streamlit #12228).** Rule: queries that throw if not found must not be asserted with `toBeInTheDocument`; prefer `toBeVisible`. T1: POLICY_CONFLICT, citing exactly that assertion. S3, S3u and S6: VALID.
- **Success (fluent-bit #10890).** Rule: variables must be declared at the start of a function. T1 cites `int is_newer = check_timestamp_is_newer(...)` declared mid-function, the line the maintainer flagged.
- **Right label, wrong reason (oumi #1678).** Rule: every source file needs a licence header; the new file has none. T1 flags it but cites a `logger.debug` line. S3 claims the file "adds a standard copyright header", which is false.
- **Failure (yt-dlp, 0/5).** All five yt-dlp rules concern code idioms (non-capturing regex groups, inline single-use variables, trailing parentheses, optional metafields). T1 called each VALID. For example, it quoted the violating `(explore|discovery/item)` capturing group and still said it complies.
- **Failure (openthread #11170).** The reviewer quoted the single-return rule verbatim. T1 and S3 said VALID; S6 reasoned that an early return "still adheres" because the final return remains.

## Interpretation

Consistent with the main result:
- The direction matches the frozen benchmark: there, policy-conflict detection rose from 1/73 (base) to 41/73 (tuned). Here, on violations flagged by human maintainers rather than labelled by an AI annotator, the tuned model is the only system that detects any violation (8/21 against 0/21 for the 4B and 9B bases).
- The tuned model is not simply flagging more. On the frozen benchmark it has the lowest false-flag rate of the systems compared (0.174, against 0.277 for S3 and 0.265 for the 9B).
- It catches the one in-domain item, for the right reason.

Limits:
- Recall is lower than on the frozen benchmark (0.38 against 0.56), plausibly because of the domain shift and multi-rule sections.
- Only 2 of 8 hits are right for the right reason.
- n = 21, positive-only, 7 repositories, 1 in-domain item.

Summary: Supplementary check (not a benchmark): on 21 code changes that repository maintainers flagged in review as breaking a written repository rule (20 from contributor style guides, 1 from an AI-agent rule file; 7 repositories; AI-assisted adjudication; positive-only), the tuned model flagged 8 (38%; 95% CI 21–59%) while the 4B and 9B base models flagged none. Its explanation named the maintainer's actual issue in 2 of the 8. This supports the direction of the main result but is too small and off-domain to estimate performance.

## Files

- `docs/supplementary/THIRD_PARTY_NOTICES.md`: licence texts and notices for the seven source repositories
- `reports/supplementary/supp_eval.json`: per-system and per-repository counts, per-item predictions with source comment URLs
- `reports/supplementary/supp_evidence_check.json`: evidence-correctness judgments for the tuned model's 8 flags
- Inputs, raw predictions and the private Kaggle kernel source are kept with the pilot working files, not in this release
