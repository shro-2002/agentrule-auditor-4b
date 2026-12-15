"""G0.3 dry run: overlap between benchmark candidates and every pilot pool that could feed training.

Usage: python src/contamination_report.py   (run from model-repo/). Writes reports/contamination_v0.md.
Fork map is empty until benchmark v1 is frozen; org overlap is reported separately as a warning.
"""
import collections
import json

from contamination import find_overlaps

PILOT = "data/contextproof"  # restricted Phase 0 pilot data, not published


def load(path):
    return [json.loads(line) for line in open(path)]


def as_list_text(value):
    return " ".join(value) if isinstance(value, list) else str(value)


def bench_items():
    b2 = [{"repo": r["repo"], "rule": r["rule_text_at_parent"], "diff": r["fix_diff"]}
          for r in load("data/candidates/b2_candidates.jsonl")]
    b3r = [{"repo": r["repo"], "rule": r["rule_text_at_parent"], "diff": r["commit_diff"]}
           for r in load("data/candidates/b3r_candidates.jsonl")]
    return b2 + b3r


def pilot_pools():
    def norm(rows, id_key):
        return [{"id": r[id_key], "repo": r["repo"], "rule": as_list_text(r["old_entry"]), "diff": r["code_diff"]}
                for r in rows]
    return {"pilot_eval": norm(load(f"{PILOT}/pilot_eval.jsonl"), "id"),
            "pilot_candidates_full": norm(load(f"{PILOT}/candidates_full.jsonl"), "id"),
            "pilot_probes_v2": norm(load(f"{PILOT}/policy_probes_v2.jsonl"), "probe_id")}


def main():
    bench = bench_items()
    bench_orgs = {b["repo"].split("/")[0].lower() for b in bench}
    lines = ["# Contamination dry run (G0.3, v0)", "",
             f"Benchmark candidates: {len(bench)} (B2 + B3r). Fork map: empty (built at freeze).", "",
             "| Pilot pool | Rows | Repo | Exact diff | Rule near-dup | Diff near-dup | Same org, other repo |",
             "|---|---|---|---|---|---|---|"]
    for name, rows in pilot_pools().items():
        hits = find_overlaps(rows, bench, forks={})
        by = collections.Counter(h["reason"] for h in hits)
        hit_ids = {h["train_id"] for h in hits}
        org = sum(1 for r in rows if r["id"] not in hit_ids and r["repo"].split("/")[0].lower() in bench_orgs)
        lines.append(f"| {name} | {len(rows)} | {by['repo']} | {by['diff_exact']} | {by['rule_near_dup']} "
                     f"| {by['diff_near_dup']} | {org} |")
    lines += ["", "Any row with a hit is excluded from training. Same-org rows are flagged for review, not dropped."]
    open("reports/contamination_v0.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
