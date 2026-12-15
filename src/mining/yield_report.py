"""Write reports/mining_yield.md from the mining artefacts in data/candidates/."""
import json
from collections import Counter

from ghutil import CAND_DIR, ROOT


def load_jsonl(name):
    return [json.loads(l) for l in open(CAND_DIR / name)]


def table(counter):
    return "\n".join(f"| {k} | {v} |" for k, v in sorted(counter.items(), key=lambda kv: -kv[1])) or "| (none) | 0 |"


def main():
    qlog = json.loads((CAND_DIR / "b2_queries.json").read_text())
    b2d = json.loads((CAND_DIR / "b2_drops.json").read_text())
    b2 = load_jsonl("b2_candidates.jsonl")
    pop = json.loads((CAND_DIR / "b3r_population.json").read_text())
    b3d = json.loads((CAND_DIR / "b3r_drops.json").read_text())
    b3 = load_jsonl("b3r_candidates.jsonl")
    conf = Counter(r["confidence"] for r in b2)
    files = Counter(r["rule_file_path"].rsplit("/", 1)[-1] for r in b2)
    b3files = Counter(r["rule_file_path"].rsplit("/", 1)[-1] for r in b3)
    overlap = {r["repo"].lower() for r in b2} & {r["repo"].lower() for r in b3}
    lines = [
        "# Mining yield report (candidate items, unlabelled)", "",
        "Zero paid calls: only the authenticated `gh` CLI (REST search/contents/commits + GraphQL repo metadata and blame) and Python stdlib.",
        "Scripts: `src/mining/` (`b2_harvest.py`, `b2_process.py`, `b3r_population.py`, `b3r_sample.py`, `rules.py`, `ghutil.py`, `yield_report.py`).", "",
        "## Final counts", "",
        "| Task | Candidates | Distinct repos | Target |", "|---|---|---|---|",
        f"| B2 real violations (rule-citing fixes) | {len(b2)} | {len({r['repo'] for r in b2})} | >=120 from >=40 repos |",
        f"| B3r independently sampled controls | {len(b3)} | {len({r['repo'] for r in b3})} | >=100 from >=40 repos |", "",
        f"B2 heuristic confidence: {dict(conf)}. B2 cited instruction files: {dict(files)}. B3r rule files: {dict(b3files)}.",
        f"Repos appearing in both sets: {len(overlap)}.", "",
        "## Task 1 (B2) queries", "",
        "Issue search (`is:pr is:merged`, split into created-date windows to beat the 1,000-result cap, page budget per query) and commit search. "
        "`total_count` is GitHub's loose token match, not phrase match; every hit was then required to match a local citation regex "
        "(e.g. `per|violates|according to|comply with|follow ... AGENTS.md|CLAUDE.md|GEMINI.md|copilot-instructions|.cursorrules`, "
        "or `AGENTS.md says|requires|rule ...`).", "",
        "| Query | total_count | fetched | new hits passing citation regex |", "|---|---|---|---|",
        *[f"| `{q['q']}` | {q['total_count']} | {q['fetched']} | {q['cite_regex_new']} |" for q in qlog], "",
        f"Raw hits after citation regex and de-duplication: {b2d['raw_hits']} "
        f"(sum of fetched search items: {sum(q['fetched'] for q in qlog)}).", "",
        "### B2 drops by reason", "", "| Reason | Count |", "|---|---|", table(Counter(b2d["dropped"])), "",
        "`per_repo_cap` = diversity cap (at most 3 hits processed per repo, title-citing PRs first). `queue_budget_unprocessed` = eligible hits beyond the 700-hit core-API budget (queue filled round-robin across repos, so every eligible repo got at least one attempt before any got a second). `fork` = hit lives in a fork (folded into its source repo, not kept). `docs_only` = fix touched only .md/.txt/.rst files. "
        "`too_large` = > 1000 changed lines or >= 300 files. `edits_instruction_file` = the fix also edits an instruction file "
        "(a different label family; logged, not kept).", "",
        "## Task 2 (B3r) population and sampling", "",
        f"Population: code search `filename:AGENTS.md` / `filename:CLAUDE.md` partitioned by `size:` ({len(pop['queries'])} queries, "
        f"{sum(q['fetched'] for q in pop['queries'])} code hits, {pop['raw_repos']} distinct repos), then GraphQL metadata filter "
        f"(>= 50 stars, permissive SPDX, not fork/archived/excluded). Population size: {len(pop['population'])}.", "",
        "| Population drop reason | Count |", "|---|---|", table(Counter(pop["dropped"])), "",
        f"Sampling: seed `{b3d['seed']}`; population shuffled with `random.Random(seed)`, repos attempted in that order "
        f"({b3d['repos_attempted']} attempted). Per repo, commits on the default branch since {b3d['since']} (up to 300 most recent) were "
        "filtered to single-parent, non-bot authors, shuffled with `Random(f'{seed}:{repo}')`, and the first commit with <= 400 changed lines, "
        ">= 1 non-markdown source file, no instruction-file edit and an instruction file present at its parent was taken (max 6 tries). "
        "One rule line was then drawn uniformly from instruction-file lines whose scope plausibly covers a changed source file "
        "(mentions its extension, language, a directory segment, or is a general code rule). `label` is null in every record.", "",
        "| B3r repo-level drop reason (last rejection seen) | Count |", "|---|---|", table(Counter(b3d["dropped"])), "",
        "## Selection-bias notes (honest)", "",
        "- B2 is found by text search over PR titles/bodies and commit messages, so it over-represents repos whose agents or authors "
        "narrate rule compliance (many are AI-agent-authored PRs that cite AGENTS.md/CLAUDE.md as boilerplate). A citation does not prove "
        "the pre-fix code violated the rule; every item needs human verification before it can carry a POLICY_CONFLICT label.",
        "- B2 skews to 2026 and to small repos: issue search cannot filter by stars, so most hits are low-star personal projects. "
        "Stars are recorded per item; no star floor was applied to B2.",
        "- B2 `rule_text_at_parent` is chosen by token overlap between the citing sentence(s) and instruction-file lines; when the PR "
        "does not quote the rule this can pick the wrong line. `confidence` reflects this (high = verbatim quote match, or strong overlap "
        "with a fix-like title that cites the file); `low` items are the most likely to be mis-paired.",
        "- `violating_hint` comes from GraphQL blame at the parent on the first non-doc file with deleted lines; it is the most-voted "
        "commit for those lines and may be a formatting or move commit rather than the true introduction.",
        "- B3r population relies on GitHub code search, which caps at 1,000 results per query and ranks opaquely; size partitions widen "
        "coverage but the population is a large convenience sample, not a census. Repos with both a >= 50-star count and an indexed "
        "instruction file are favoured; very large monorepos may be under-indexed.",
        "- B3r commit sampling is uniform over the up-to-300 most recent eligible commits per repo; very active repos are truncated "
        "to their recent history (`commit_list_truncated` flag). Rejection sampling (size/source/instruction-file checks) is uniform "
        "over the accepted subset only. The scope heuristic is permissive, so many paired rules will be irrelevant to the diff "
        "(expected: these are controls, mostly VALID or INSUFFICIENT_EVIDENCE after human labelling).",
        "- Process disclosure: a first population run (8 size partitions per filename) was killed for slowness and re-run with 4 "
        "partitions per filename. The first B3r draw (111 items) was discarded because `filename:` code search also matches files like "
        "`customizing-agents.mdx`; the population was rebuilt from the saved harvest with exact `AGENTS.md`/`CLAUDE.md` basenames only "
        "and the sample re-drawn with the same seed. B2 used a fixed 700-hit processing budget, so 1,099 eligible hits were never examined.",
        "- Commit messages / PR titles+bodies are stored only in `provenance_text`; strip it (and `heuristic_note`, `harvest_query`, "
        "`confidence`, `match_score`) from model inputs because they leak labels.",
    ]
    (ROOT / "reports" / "mining_yield.md").write_text("\n".join(lines) + "\n")
    print("report written")


if __name__ == "__main__":
    main()
