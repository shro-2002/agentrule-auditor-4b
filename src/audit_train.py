"""Audit of the real training pool: deterministic checks, label-quality filter, separation from benchmark and pilot.

Reads data/train/real_pool.jsonl (never modified) and benchmark/pilot *inputs* only (repo, sha, rule, diff);
no benchmark label is read. No row gets a new label: rows are only kept or dropped.

Run from model-repo/ with PYTHONPATH=src:
  python3 src/audit_train.py network   # gh GraphQL fork/parent map -> data/train/repo_network.json (cached)
  python3 src/audit_train.py checks    # -> data/train/clean_pool.jsonl, audit_checks.json, separation.json
  python3 src/audit_train.py sample    # stratified manual-audit sample -> data/train/audit_sample.csv (blank verdicts)
  python3 src/audit_train.py summary   # Wilson 95% CIs from the filled CSV -> data/train/audit_summary.json
"""
import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "mining"))

import prompts
from contamination import NEAR_DUP, find_overlaps, jaccard, shingles
from ghutil import graphql

ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "data" / "train"
POOL = TRAIN / "real_pool.jsonl"
CLEAN = TRAIN / "clean_pool.jsonl"
CHECKS = TRAIN / "audit_checks.json"
SEPARATION = TRAIN / "separation.json"
NETWORK = TRAIN / "repo_network.json"
SAMPLE_CSV = TRAIN / "audit_sample.csv"
SUMMARY = TRAIN / "audit_summary.json"
CANDS = ROOT / "data" / "candidates"
PILOT_EVAL = ROOT / "data" / "contextproof" / "pilot_eval.jsonl"  # restricted Phase 0 pilot data, not published
PILOT_EXCLUDED = ROOT / "data" / "excluded_repos_pilot.json"

SEED = 20261207
DIFF_BUDGET = 9000
STORED_DIFF_CHARS = 6000  # build_train_pool.STORED_DIFF_CHARS: the pool never holds more than this
SAMPLE_SIZES = {"A1": 30, "A2": 30, "policy_violating": 25, "policy_fix": 25}
REPAIR_LABELS = {"STALE_FACT", "SUPERSEDED_DECISION"}
FILE_LIKE = re.compile(r"(^|/)[\w.-]+\.[A-Za-z0-9]{1,8}$|/$")  # build_train_pool.FILE_LIKE
EVIDENCE_TOKEN = re.compile(r"^Quoted path (.+?) (existed before|was already missing)")
NOT_A_REPO_PATH = re.compile(
    r"(^|/)path/to/|(^|/)node_modules/|^[\w-]+\.(com|net|org|io|dev|ai|app)(/|$)|\.\d+$")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_.\-/]{3,}")
STOPWORDS = set("this that with from when must never always should only into their them they then than have will "
                "would which where what your code file files change changes using used make does every other each "
                "also more most such these those about after before being both".split())
MIN_RULE_DIFF_OVERLAP = 2
GRAPHQL_BATCH = 100
PARENT_DEPTH = 4
SAMPLE_FIELDS = ["stratum", "id", "repo", "label_correct", "evidence_correct", "repair_correct_minimal",
                 "error_pattern", "notes"]


def load(path):
    return [json.loads(line) for line in open(path)]


def write_jsonl(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def render_user(row):
    prompts.CODE_DIFF_CHARS = DIFF_BUDGET
    return prompts.render_input(row)


# ---------- deterministic per-row checks ----------

def diff_problem(diff):
    if not diff.strip():
        return "diff_empty"
    body = [l for l in diff.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    return None if body else "diff_no_changed_lines"


def path_claim_problem(row, target):
    """A1: the evidence path is before=yes, after=no. A2: before=no, after=no and file-like with a slash."""
    m = EVIDENCE_TOKEN.match(target.get("evidence") or "")
    if not m:
        return "path_evidence_unparsable"
    checks = {c["token"]: c for c in row["token_checks"]}
    c = checks.get(m.group(1))
    if c is None:
        return "path_token_not_in_checks"
    if row["bucket"] == "A1":
        return None if c["before"] and not c["after"] else "path_flags_inconsistent"
    ok = not c["before"] and not c["after"] and "/" in c["token"] and FILE_LIKE.search(c["token"])
    return None if ok else "path_flags_inconsistent"


def evidence_path(target):
    m = EVIDENCE_TOKEN.match(target.get("evidence") or "")
    return m.group(1) if m else None


def changed_text(diff):
    return "\n".join(l[1:] for l in diff.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---")))


def words(text):
    return {w.lower() for w in WORD.findall(text)} - STOPWORDS


def quality_filters(row, target):
    """Label-quality filters derived from the manual audit (reports/train_audit.md). Each targets a named
    error pattern; a hit drops the row (and, for policy rows, its pair partner)."""
    hits = []
    if row["bucket"] == "A2":
        token = evidence_path(target) or ""
        if target.get("repair") and token and token in target["repair"]:
            hits.append("a2_repair_keeps_missing_path")  # the human's edit was not about the path
        if NOT_A_REPO_PATH.search(token):
            hits.append("a2_token_not_a_repo_path")  # placeholder, untracked output, URL, version list
        if not row["code_diff"].strip():
            hits.append("a2_empty_code_diff")  # the real edit is invisible; label rests on a wrong path check
    if row["provenance"] == "real_policy_heuristic":
        if len(words(" ".join(row["old_entry"])) & words(changed_text(row["code_diff"]))) < MIN_RULE_DIFF_OVERLAP:
            hits.append("policy_rule_diff_overlap_lt2")  # cited rule unrelated to the changed lines
    return hits


def row_failures(row):
    """(integrity failures, label-quality filter hits, soft flags). Any failure or hit drops the row."""
    hard, soft = [], []
    try:
        t = json.loads(row["target"])
    except (TypeError, json.JSONDecodeError):
        return ["target_unparsable"], [], soft
    if t.get("label") not in prompts.LABELS:
        hard.append("label_invalid")
    if not isinstance(t.get("evidence"), str) or not t["evidence"].strip():
        hard.append("evidence_missing")
    if t.get("repair") is not None and t.get("label") not in REPAIR_LABELS:
        hard.append("repair_on_non_repair_label")
    if t.get("label") in REPAIR_LABELS:
        if t.get("repair") is None:
            soft.append("stale_repair_null_entry_deleted")
        elif t["repair"].strip() == "\n".join(row["old_entry"]).strip():
            hard.append("repair_equals_old_entry")
    if row["bucket"] in ("A1", "A2"):
        problem = path_claim_problem(row, t)
        if problem:
            hard.append(problem)
        if row["bucket"] == "A1" and t.get("repair") and (evidence_path(t) or "\0") in t["repair"]:
            soft.append("a1_repair_keeps_vanished_path")
    problem = diff_problem(row["code_diff"])
    if problem and row["provenance"] == "real_policy_heuristic":
        hard.append(problem)
    elif problem:
        soft.append(f"stale_{problem}")
    if len(row["code_diff"]) >= STORED_DIFF_CHARS:
        soft.append("diff_truncated_at_storage")
    return hard, quality_filters(row, t), soft


# ---------- duplicates ----------

def duplicate_drops(rows):
    """Exact duplicate inputs (same label: keep first; conflicting labels: drop all) and near-duplicates
    (rule and diff Jaccard >= NEAR_DUP, or rule near-dup with both diffs empty), excluding policy pair partners."""
    by_input = defaultdict(list)
    for r in rows:
        by_input[render_user(r)].append(r)
    drops = {}
    stats = Counter({k: 0 for k in ("exact_duplicate_rows", "exact_duplicate_input_rows",
                                    "conflicting_label_identical_input_rows", "near_duplicate_pairs",
                                    "near_duplicate_pairs_conflicting_label")})
    exact_rows = Counter(json.dumps({k: v for k, v in r.items() if k != "id"}, sort_keys=True) for r in rows)
    stats["exact_duplicate_rows"] = sum(n - 1 for n in exact_rows.values())
    for group in by_input.values():
        if len(group) < 2:
            continue
        labels = {json.loads(r["target"])["label"] for r in group}
        if len(labels) > 1:
            stats["conflicting_label_identical_input_rows"] += len(group)
            drops.update({r["id"]: "conflicting_labels_identical_input" for r in group})
        else:
            stats["exact_duplicate_input_rows"] += len(group) - 1
            drops.update({r["id"]: "exact_duplicate_input" for r in group[1:]})
    live = [r for r in rows if r["id"] not in drops]
    rule_sh = [shingles("\n".join(r["old_entry"])) for r in live]
    diff_sh = [shingles(r["code_diff"]) for r in live]
    pairs = []
    for i in range(len(live)):
        for j in range(i + 1, len(live)):
            if live[i].get("pair_id") and live[i].get("pair_id") == live[j].get("pair_id"):
                continue
            a, b = rule_sh[i], rule_sh[j]
            if min(len(a), len(b)) < NEAR_DUP * max(len(a), len(b)) or jaccard(a, b) < NEAR_DUP:
                continue
            da, db = diff_sh[i], diff_sh[j]
            both_empty = not live[i]["code_diff"].strip() and not live[j]["code_diff"].strip()
            if both_empty or jaccard(da, db) >= NEAR_DUP:
                pairs.append((i, j))
    stats["near_duplicate_pairs"] = len(pairs)
    for i, j in pairs:
        li, lj = (json.loads(live[k]["target"])["label"] for k in (i, j))
        if li != lj:
            stats["near_duplicate_pairs_conflicting_label"] += 1
            drops.setdefault(live[i]["id"], "near_duplicate_conflicting_label")
            drops.setdefault(live[j]["id"], "near_duplicate_conflicting_label")
        elif live[i]["id"] not in drops:
            drops.setdefault(live[j]["id"], "near_duplicate_same_label")
    return drops, dict(stats)


# ---------- separation ----------

def bench_records():
    """Benchmark inputs only: repo, shas, rule, diff (b2 items are scored twice, violating and fix: 2*229+113)."""
    out = []
    for r in load(CANDS / "b2_candidates.jsonl"):
        out.append({"repo": r["repo"], "shas": {r["fix_ref"].get("fix_sha"), r.get("fix_parent_sha")},
                    "rule": r["rule_text_at_parent"], "diff": r["fix_diff"]})
    for r in load(CANDS / "b3r_candidates.jsonl"):
        out.append({"repo": r["repo"], "shas": {r["commit_ref"].get("commit_sha"), r.get("commit_parent_sha")},
                    "rule": r["rule_text_at_parent"], "diff": r["commit_diff"]})
    return out


def pilot_records():
    out = [{"repo": r["repo"], "shas": {r.get("sha"), r.get("parent")}, "rule": "\n".join(r["old_entry"]),
            "diff": r["code_diff"]} for r in load(PILOT_EVAL)]
    return out, {x.lower() for x in json.loads(PILOT_EXCLUDED.read_text())} | {r["repo"].lower() for r in out}


def _network_query(chunk):
    def parents(depth):
        return "" if depth == 0 else f" parent {{ nameWithOwner{parents(depth - 1)} }}"
    parts = []
    for j, name in enumerate(chunk):
        owner, repo = name.split("/", 1)
        parts.append(f"r{j}: repository(owner:{json.dumps(owner)}, name:{json.dumps(repo)}) "
                     f"{{ nameWithOwner isFork{parents(PARENT_DEPTH)} }}")
    data = graphql("query {" + " ".join(parts) + "}")
    out = {}
    for j, name in enumerate(chunk):
        node = data.get(f"r{j}")
        if node is None:
            out[name] = None
            continue
        chain, cur = [], node
        while cur.get("parent"):
            cur = cur["parent"]
            chain.append(cur["nameWithOwner"])
        out[name] = {"name": node["nameWithOwner"], "is_fork": node["isFork"], "parent": chain[0] if chain else None,
                     "root": (chain[-1] if chain else node["nameWithOwner"]).lower()}
    return out


def build_network():
    pilot, pilot_repos = pilot_records()
    names = {r["repo"].lower() for r in load(POOL)} | {b["repo"].lower() for b in bench_records()} | pilot_repos
    names = sorted(n for n in names if "/" in n)
    cache = json.loads(NETWORK.read_text()) if NETWORK.exists() else {}
    todo = [n for n in names if n not in cache]
    for i in range(0, len(todo), GRAPHQL_BATCH):
        cache.update(_network_query(todo[i:i + GRAPHQL_BATCH]))
        print(f"network {min(i + GRAPHQL_BATCH, len(todo))}/{len(todo)}", file=sys.stderr)
    NETWORK.write_text(json.dumps(dict(sorted(cache.items())), indent=1) + "\n")
    print(json.dumps({"repos": len(cache), "unresolved": sum(v is None for v in cache.values()),
                      "forks": sum(bool(v and v["is_fork"]) for v in cache.values())}))


def identities(repo, network):
    """Lower-case names a repo is known by: as written, canonical after renames, fork-network root."""
    low = repo.lower()
    node = network.get(low)
    names = {low} | ({node["name"].lower()} if node else set())
    return names, {n.split("/")[0] for n in names}, ({node["root"]} if node else {low})


def separation_hits(rows, network):
    """One reason per row: repo, org, fork_network, sha, diff_exact, rule/diff near-dup (vs benchmark, then pilot)."""
    bench = bench_records()
    pilot, pilot_repos = pilot_records()
    sides = {"benchmark": ({b["repo"].lower() for b in bench}, bench), "pilot": (pilot_repos, pilot)}
    hits = {}
    for side, (repos, records) in sides.items():
        names, orgs, roots = set(), set(), set()
        for repo in repos:
            n, o, rt = identities(repo, network)
            names |= n
            orgs |= o
            roots |= rt
        shas = {s for rec in records for s in rec["shas"] if s}
        # Empty diffs would all share one digest; give each a sentinel so only real diffs can match exactly.
        probe = [{"id": r["id"], "repo": "", "rule": "\n".join(r["old_entry"]),
                  "diff": r["code_diff"] if r["code_diff"].strip() else f"\0{r['id']}"} for r in rows]
        text_hits = {h["train_id"]: h["reason"] for h in find_overlaps(
            probe, [{"repo": "-", "rule": rec["rule"], "diff": rec["diff"] if rec["diff"].strip() else "\0"}
                    for rec in records], forks={})}
        for r in rows:
            n, o, rt = identities(r["repo"], network)
            reason = ("repo" if n & names else "org" if o & orgs else "fork_network" if rt & roots
                      else "sha" if r["sha"] in shas else text_hits.get(r["id"]))
            if reason and r["id"] not in hits:
                hits[r["id"]] = f"{side}_{reason}"
    return hits


# ---------- stages ----------

def checks():
    rows = load(POOL)
    network = json.loads(NETWORK.read_text())
    hard_by, filter_by, soft_by, drop = Counter(), Counter(), Counter(), {}
    for r in rows:
        hard, filters, soft = row_failures(r)
        for counter, codes in ((hard_by, hard), (filter_by, filters), (soft_by, soft)):
            for code in codes:
                counter[(r["provenance"], r["bucket"], code)] += 1
        if hard or filters:
            drop[r["id"]] = (hard + [f"filter_{f}" for f in filters])[0]
    dup_drops, dup_stats = duplicate_drops([r for r in rows if r["id"] not in drop])
    drop.update(dup_drops)
    sep = separation_hits(rows, network)
    for rid, reason in sep.items():
        drop.setdefault(rid, f"separation_{reason}")
    pair_hit = {r["pair_id"] for r in rows if r["id"] in drop and r.get("pair_id")}
    for r in rows:  # a policy pair trains as a contrast; never keep one half
        if r.get("pair_id") in pair_hit and r["id"] not in drop:
            drop[r["id"]] = "pair_partner_dropped"
    clean = [r for r in rows if r["id"] not in drop]
    write_jsonl(CLEAN, clean)
    lengths = sorted(len(prompts.OPTIMISED_SYSTEM) + len(render_user(r)) for r in clean)

    def keyed(counter):
        return [{"provenance": p, "bucket": b, "check": c, "rows": n} for (p, b, c), n in sorted(counter.items())]

    by_bucket = lambda rs: dict(Counter(r["bucket"] for r in rs))
    report = {
        "pool_rows": len(rows), "pool_by_bucket": by_bucket(rows),
        "integrity_failures": keyed(hard_by), "quality_filter_hits": keyed(filter_by), "soft_flags": keyed(soft_by), "duplicates": dup_stats,
        "drops_by_reason": dict(Counter(drop.values()).most_common()),
        "drops_by_bucket_reason": [{"bucket": b, "reason": c, "rows": n} for (b, c), n in sorted(
            Counter((r["bucket"], drop[r["id"]]) for r in rows if r["id"] in drop).items())],
        "clean_rows": len(clean), "clean_by_bucket": by_bucket(clean),
        "clean_repos": len({r["repo"].lower() for r in clean}),
        "render_chars_system_plus_user": {"diff_budget": DIFF_BUDGET, "stored_diff_cap": STORED_DIFF_CHARS,
                                          "min": lengths[0], "median": lengths[len(lengths) // 2],
                                          "p95": lengths[int(len(lengths) * 0.95)], "max": lengths[-1]},
    }
    CHECKS.write_text(json.dumps(report, indent=1) + "\n")
    SEPARATION.write_text(json.dumps(separation_summary(rows, sep, network), indent=1) + "\n")
    print(json.dumps(report, indent=1))


def separation_summary(rows, sep, network):
    return {
        "benchmark_items": len(bench_records()) + sum(1 for _ in load(CANDS / "b2_candidates.jsonl")),
        "benchmark_records": len(bench_records()), "pilot_eval_items": len(pilot_records()[0]),
        "pilot_repos": len(pilot_records()[1]),
        "network_repos": len(network), "network_unresolved": sorted(k for k, v in network.items() if v is None),
        "pool_forks": sorted(r["repo"] for r in rows if (network.get(r["repo"].lower()) or {}).get("is_fork")),
        "hits_by_reason": dict(Counter(sep.values())),
        "hits": [{"id": r["id"], "repo": r["repo"], "reason": sep[r["id"]]} for r in rows if r["id"] in sep],
    }


def sample():
    if SAMPLE_CSV.exists():
        sys.exit(f"{SAMPLE_CSV} exists and holds manual verdicts; move it away to redraw")
    rows = load(POOL)
    rng = random.Random(SEED)
    with open(SAMPLE_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, SAMPLE_FIELDS)
        w.writeheader()
        for stratum, n in SAMPLE_SIZES.items():
            ids = sorted(r["id"] for r in rows if r["bucket"] == stratum)
            by_id = {r["id"]: r for r in rows}
            for rid in rng.sample(ids, n):
                w.writerow({"stratum": stratum, "id": rid, "repo": by_id[rid]["repo"]})


def wilson(errors, n, z=1.96):
    if n == 0:
        return None
    p = errors / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def summary():
    rows = list(csv.DictReader(open(SAMPLE_CSV)))
    pool = {r["id"]: r for r in load(POOL)}
    out = {}
    for stratum in SAMPLE_SIZES:
        part = [r for r in rows if r["stratum"] == stratum]
        kept = [r for r in part if not any(row_failures(pool[r["id"]])[:2])]
        entry = {}
        for name, sub in (("as_built", part), ("after_deterministic_filters", kept)):
            n = len(sub)
            label_err = sum(r["label_correct"] == "no" for r in sub)
            unclear = sum(r["label_correct"] == "unclear" for r in sub)
            ev_err = sum(r["evidence_correct"] == "no" for r in sub)
            any_err = sum(r["label_correct"] != "yes" or r["evidence_correct"] == "no" for r in sub)
            entry[name] = {"n": n, "label_errors": label_err, "label_unclear": unclear,
                           "label_error_rate": round(label_err / n, 3) if n else None,
                           "label_error_wilson95": wilson(label_err, n),
                           "label_error_or_unclear_wilson95": wilson(label_err + unclear, n),
                           "evidence_errors": ev_err, "evidence_error_wilson95": wilson(ev_err, n),
                           "label_not_yes_or_evidence_wrong": any_err,
                           "any_error_rate": round(any_err / n, 3) if n else None,
                           "any_error_wilson95": wilson(any_err, n)}
            if stratum in ("A1", "A2"):
                judged = [r for r in sub if r["repair_correct_minimal"] in ("yes", "no")]
                bad = sum(r["repair_correct_minimal"] == "no" for r in judged)
                entry[name].update(repair_judged=len(judged), repair_not_correct_or_not_minimal=bad,
                                   repair_wilson95=wilson(bad, len(judged)))
        entry["error_patterns"] = dict(Counter(r["error_pattern"] for r in part if r["error_pattern"]))
        out[stratum] = entry
    SUMMARY.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def main():
    stages = {"network": build_network, "checks": checks, "sample": sample, "summary": summary}
    if len(sys.argv) != 2 or sys.argv[1] not in stages:
        sys.exit(f"usage: audit_train.py {{{'|'.join(stages)}}}")
    stages[sys.argv[1]]()


if __name__ == "__main__":
    main()
