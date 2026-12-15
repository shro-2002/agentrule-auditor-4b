# Human-supervised data for AgentRule-Auditor: feasibility pilot (supplementary research)

> Supplementary research, not part of the release evaluation. V1 metrics, the frozen benchmark and the released adapter are unchanged. Reviewer usernames are omitted; each item links to its public source comment in `reports/supplementary/supp_eval.json`.

Status: supplementary research, not a release artefact. Every count below is recomputed from the pilot data files; the reconciled counts are in `reports/supplementary/pilot_counts.json`.

Date: 15 December 2026 (IST). Spend: 0 Adaption credits, 0 paid model calls. Tools: authenticated `gh` (REST + GraphQL), public Hugging Face downloads, DuckDB, Python stdlib.
V1 untouched: no file under `model-repo/` was modified; the frozen benchmark hash is unaffected. Nothing was published, uploaded or trained.

## Verdict

**NO-GO** for a human-supervised V2 training set before the 17 December deadline.
**NO-GO** for a stand-alone human-evidenced benchmark before the deadline.
**GO (small, optional)** for a 21-item human-cited-violation spot check of V1, reported as a pilot with its limits, and for reporting the pilot itself as a negative finding.

The approach works on the evidence side: when a maintainer cites a rule, the chain (rule file at the reviewed commit, violating hunk, later fix) can be rebuilt and traced. It fails on yield, domain and balance:

1. **Agent instruction files (the V1 task domain) gave zero usable rows.** Of 1,566 rule-citing initiating review comments on 2,794 sampled PRs, 1,390 (88.8%) came from automated reviewers, 11 more carried AI-review markup, and none of the 98 remaining human comments produced a verifiable chain (56 lacked a licence; the rest lacked a rule line, a fix, or a changed region).
2. **All but one of the 21 accepted rows cite general contributor style guides** (`CONTRIBUTING.md` 14, `STYLE_GUIDE.md` 6). The other cites a `.cursor/rules` file. That is a shift from the V1 task (agent instruction files).
3. **Concentration:** 17 of 21 rows come from 3 repositories (fluent-bit 6, openthread 6, yt-dlp 5). Repository-clustered statistics have very few effective units.
4. **No human-evidenced negatives.** Every accepted row is `POLICY_CONFLICT`. Merged PRs, resolved threads and missing comments do not show compliance (your rule), so no row supports `VALID` or `STALE_FACT`.
5. **The named HF sources are exhausted.** Both datasets were scanned in full. Pilot yield from them is the ceiling: 21 accepted, 7 uncertain after V1 exclusion.

Target was 30–50 high-confidence rows. Actual: **21 accepted**.

## Sources

| Source | Size / licence | What it offers | Pilot result |
|---|---|---|---|
| `ronantakizawa/github-codereview` | 356k rows, 725 repos; dataset card `license: other`, rows from permissive repos; bot reviewers removed | inline human comment + before/after chunk | 112 rule-file citations (37 repos), 8 accepted. Used only as pointers; every row re-fetched from GitHub. |
| `Suzhen/SWE-Review-Chat` | 1.08M PRs, 207 repos, Apache-2.0; reviewer type (User/Bot) kept | full review conversations | 399 human inline comments cite a rule file, 13 accepted |
| `tminhtri1910/swe-prbench-data` (SWE-PRBench) | 350 PRs, 65 repos; HF card CC-BY-4.0; GitHub repo has no LICENSE file | human review comments as ground truth | 4 comments mention a guide or standard; 0 repo-rule violations. Its rubric drops style-only comments, where most policy citations sit. |
| GitHub search (REST issue search) + GraphQL review threads | 21,312 PRs matched 6 rule-file terms (2025-06 to 2026-12); 3,100 sampled (fixed quotas per term, seed 20261215) | live data for agent files | 0 accepted (see verdict point 1) |
| GitHub REST: contents, compare, PR commits, reviews | — | rule file at the reviewed commit, violating and fixing patches, closure signals | used for every evidence chain |

GitHub issue search matches PR bodies and loose tokens, not inline review text, so it cannot target maintainer comments directly. That is the main reason direct mining yields so little.

## Funnel

| Stage | HF-sourced | GitHub-search-sourced |
|---|---|---|
| PRs | 377 (230 after V1 exclusion) | 3,100 sampled from 21,312 (2,794 after V1 exclusion) |
| Initiating inline comments citing a rule file | 268 | 1,566 |
| Automated reviewer / AI markup | 15 / 0 | 1,390 / 11 |
| Self-review / no repository standing | 0 / 4 | 31 / 30 |
| Contributor needing commit-history check (≥25 commits rescues) | 113: 92 rescued, 17 rejected, 4 removed as duplicates | 25: 18 rescued, 7 rejected |
| After de-duplication, to verification | 223 | 98 |
| Grade A (all deterministic checks) / B | 47 / 8 | 0 / 1 |
| AI adjudication | all 47 A: 21 accept, 7 uncertain, 19 reject. The 8 B rows were not adjudicated and are not used. | the 1 B: reject (pasted AI review) |
| Accepted | 21 | 0 |

Adjudication log: 48 decisions on 48 distinct comments (pilot working file `adjudication.jsonl`, not released).

Main verification losses: commented region not changed later (55 HF), licence `NOASSERTION` (29 HF, 56 search), rule file missing at the reviewed commit (25 HF).
Adjudication rejected comments about commit messages, rebasing, CI setup, doc wording, external style templates and permissive "one can" guidance.

## Accepted rows

21 rows, 7 repositories, 16 distinct rule sections. Licences: Apache-2.0 9, BSD-3-Clause 6, Unlicense 5, MIT 1. Reviewers: 15 MEMBER, 2 COLLABORATOR, 4 CONTRIBUTOR with 213–833 commits. Comments 2022–2025. Each row carries the comment URL, PR URL, rule file URL pinned to the reviewed commit (with line), violating commit SHA, fix commit SHA, licence and a per-field provenance block.

Overlap: no accepted repository, organisation or fork root appears in V1 benchmark candidates, the frozen benchmark, V1 training pools, the pilot exclusion list or the V1 fork network (1,616 repos, 1,494 orgs, 1,176 roots).

### Representative evidence chains

1. **streamlit/streamlit — line-anchored agent rule (the only in-domain row).** A maintainer (MEMBER) links `.cursor/rules/typescript_tests.mdc` line 41: a query that throws if not found must not be asserted with `toBeInTheDocument`; prefer `toBeVisible`. The hunk asserts `getByTestId(...).toBeInTheDocument()`; fix commit `198cde27bd` changes it to `toBeVisible()`.
   Comment https://github.com/streamlit/streamlit/pull/12228#discussion_r2283425067 · rule at reviewed commit https://github.com/streamlit/streamlit/blob/f3a1ea4e6fa57a45bb44da9fb53e8cbf99fd1713/.cursor/rules/typescript_tests.mdc#L41
2. **openthread/openthread — reviewer quotes the rule.** A maintainer quotes STYLE_GUIDE.md: "There should be one return statement per free function or method at the end". The hunk adds an early `return`; fix commit `cbcc0297ae` converts it to `VerifyOrExit(...)` with an `exit:` label.
   Comment https://github.com/openthread/openthread/pull/11170#discussion_r1919688629 · rule https://github.com/openthread/openthread/blob/6c1550bbc6a9c8fd862077672b0ecff11139c217/STYLE_GUIDE.md#L32
3. **yt-dlp/yt-dlp — section anchor.** A maintainer (MEMBER) links CONTRIBUTING.md "Don't capture groups you don't use" on `_VALID_URL = r'...(explore|discovery/item)...'`; fix commit `1aab655030` makes the group non-capturing `(?:...)`.
   Comment https://github.com/yt-dlp/yt-dlp/pull/11806#discussion_r1884590713 · rule https://github.com/yt-dlp/yt-dlp/blob/c13574ea8ae86d6bb37ef5959cf9ae8cfdf65938/CONTRIBUTING.md#L463

## Label reliability

| Field | Basis | Status |
|---|---|---|
| Violation (`POLICY_CONFLICT`) | maintainer's own comment citing the repo rule | human-explicit (21/21) |
| Which rule | reviewer's section anchor (19), line anchor (1) or verbatim quote (1) | human-explicit; rule text extracted deterministically from the pinned file |
| Reviewer is human and credible | GitHub actor type, AI-name and AI-markup filters, association or ≥25 commits | deterministic; one pasted-AI review caught only by reading |
| Fix addresses the rule | later commit changes the commented region (deterministic) plus reading the patch | **AI-adjudicated** (Claude, single pass, no second rater) |
| Rule applies (not generic advice, not process) | reading comment and rule | **AI-adjudicated**; 7 left uncertain and excluded |
| Corrected code is `VALID` | — | not claimed: approval and resolution are not compliance evidence |

Only 7/21 have the reviewer approving after the fix, and 4/21 have the reviewer resolving the thread. Rule excerpts are often full sections, so a model input would contain more than one rule. No inter-rater agreement was measured; a human spot check of the 21 (about 30 minutes) would close that gap.

## Licensing

All accepted rows come from repositories with an SPDX-identified permissive licence, checked live; excerpts are short and attributed per row. The HF datasets were used only to find PR numbers, so their own licences (`other`, Apache-2.0) do not attach to our rows. Excluded: 94 candidates with no detectable licence (`NOASSERTION` 85, none 9) and 22 under GPL/AGPL/BSL/EUPL. Pinned SHAs keep every excerpt reproducible. Licence texts and notices for the seven source repositories: `THIRD_PARTY_NOTICES.md` in this folder.

## Collection time

Pilot wall clock was about 4 hours, mostly `gh` calls that hung for 15–17 minutes (a 45-second timeout and a watchdog were added). API use stayed well inside hourly rate limits (not metered exactly). Adjudication took about 20 minutes per 25 candidates.

Scaling estimate:
- HF sources give about 21 rows in total; they are exhausted.
- SWE-Review-Chat gives about 0.06 accepted rows per repository with full review history (13 from 207 repos). So 500 rows would need full-history crawls of about 8,000 repositories with written style guides, at hundreds to thousands of REST calls each.
- Agent instruction files: 0 per 3,100 PRs.

**500–1,000 usable rows by 17 December is not reachable.** Even 100 rows would need targeted crawling of high-yield style-guide repositories, which deepens the concentration problem.

## Proposal

Before the deadline (each step needs your approval; none needs credits):

1. Keep V1 and its release unchanged.
2. Done (15 Dec): supplementary recall check on the 21 rows, see `HUMAN_EVIDENCE_EVAL.md`. Tuned 4B 8/21, 4B and 9B bases 0/21; labelled a pilot, not a benchmark.
3. Report this pilot in the submission docs as an honest limitation and finding: on agent instruction files, most rule-citing review comments now come from AI reviewers, so human maintainer evidence for this task is scarce; V1 gold labels remain AI-written.

After the deadline, a V2 dataset would need:
- a full-history crawler for permissive repositories with written style guides and active maintainers (start from SWE-Review-Chat's 207 repos and the 37 GCR repos that cite guides);
- repository-disjoint splits with a per-repository cap (for example ≤10 rows), assigned by organisation and fork root;
- negatives from a separate human signal, such as a maintainer explicitly stating that code follows the rule. Never from merges or silence;
- two independent raters on a sample (human, or a second model kept separate from the training labeller), with agreement reported;
- SFT only on rows whose violation and rule link are human-explicit, with AI-adjudicated fields marked in the model card.

## Files

The harvesting and verification code and raw pilot data live in a separate working directory (`v2-human-evidence/`) and are not part of this release. Reconciled counts: `reports/supplementary/pilot_counts.json`. Supplementary evaluation: `docs/supplementary/HUMAN_EVIDENCE_EVAL.md`.
