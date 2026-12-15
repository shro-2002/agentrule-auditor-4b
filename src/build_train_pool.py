"""Real (non-synthetic) training pool: construction-labelled rows only, disjoint from the benchmark.

Sources (provenance per row):
  real_path              pilot A1/A2 candidates (quoted path vanished, or already missing before a lagged
                         repair) -> STALE_FACT, repair = the human's new entry (logic of the Phase 0 pilot builder)
  real_policy_heuristic  merged PRs/commits citing an instruction-file rule (logic of mining/b2_process.py):
                         reversed fix diff -> POLICY_CONFLICT, fix diff -> VALID

No model writes any label, evidence or repair. Exclusions: benchmark repos and orgs (B2 + B3r candidates),
pilot repos, and contamination.find_overlaps hits (exact or near-duplicate rule/diff vs benchmark items).

Run from model-repo/ with PYTHONPATH=src:
  python3 src/build_train_pool.py harvest --minutes 6    # extra gh search pages -> data/train/policy_hits.jsonl
  python3 src/build_train_pool.py process --minutes 35   # hits -> data/train/policy_candidates.jsonl (resumable)
  python3 src/build_train_pool.py assemble               # -> data/train/real_pool.jsonl, real_pool_stats.json
"""
import argparse
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "mining"))  # mining/ scripts import each other flat

import b2_process
from b2_harvest import WINDOWS
from contamination import find_overlaps
from contamination_report import bench_items
from diff_reverse import reverse_diff
from ghutil import CAND_DIR, eligibility, excluded, gh, log, repo_meta, write_jsonl
from rules import CITE_RE, citation_context

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "contextproof"  # restricted Phase 0 pilot data, not published
TRAIN = ROOT / "data" / "train"
HITS = TRAIN / "policy_hits.jsonl"
CANDS = TRAIN / "policy_candidates.jsonl"
PROCESS_LOG = TRAIN / "policy_process_log.jsonl"
POOL = TRAIN / "real_pool.jsonl"
STATS = TRAIN / "real_pool_stats.json"

MAX_AUTO_PER_REPO = 5  # same cap as the Phase 0 pilot builder
MAX_PAIRS_PER_REPO = 3
SEARCH_CAP = 1000  # GitHub search returns at most 1,000 results per query
KEEP_CONFIDENCE = {"high", "med"}
LICENCES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "MPL-2.0"}  # ghutil also allows 0BSD
PROVENANCES = {"real_path", "real_policy_heuristic"}
CONTEXT_RADIUS = 4
STORED_DIFF_CHARS = 6000  # prompts.render_input reads the first 3,000; keep headroom, keep files small
FILE_LIKE = re.compile(r"(^|/)[\w.-]+\.[A-Za-z0-9]{1,8}$|/$")  # Phase 0 pilot A2 test
NAMED_QUERY = '"per AGENTS.md" in:title is:pr is:merged created:2026-06-01..2026-12-31'
NAMED_MONTHS = [f"2026-{m:02d}-01..2026-{m:02d}-{d}" for m, d in
                ((6, 30), (7, 31), (8, 31), (9, 30), (10, 31), (11, 30), (12, 31))]


def load(path):
    return [json.loads(line) for line in open(path)]


def exclusions():
    """Benchmark repos, benchmark orgs, pilot repos (all lower-case)."""
    bench = {r["repo"].lower() for name in ("b2_candidates.jsonl", "b3r_candidates.jsonl") for r in load(CAND_DIR / name)}
    return bench, {r.split("/")[0] for r in bench}, set(excluded())


def excluded_reason(repo, bench, orgs, pilot):
    low = repo.lower()
    if low in bench:
        return "benchmark_repo"
    if low in pilot:
        return "pilot_repo"
    if low.split("/")[0] in orgs:
        return "benchmark_org"
    return None


def target(label, evidence, repair=None):
    return json.dumps({"label": label, "evidence": evidence, "repair": repair})


# ---------- Task 1: STALE_FACT from pilot path evidence ----------

def path_evidence(c):
    if c["bucket"] == "A1":
        gone = [t["token"] for t in c["token_checks"] if t["before"] and not t["after"]]
        return f"Quoted path {gone[0]} existed before the change and does not exist after it."
    gone = [t["token"] for t in c["token_checks"]
            if not t["before"] and not t["after"] and "/" in t["token"] and FILE_LIKE.search(t["token"])]
    return f"Quoted path {gone[0]} was already missing before the change and is still missing after it."


def path_rows(drops):
    rows, seen = [], set()
    for line in open(PILOT / "candidates_full.jsonl"):
        c = json.loads(line)
        if c["bucket"] not in ("A1", "A2"):
            continue
        if c["id"] in seen:  # candidates_full repeats some events verbatim
            drops["real_path_duplicate_id"] += 1
            continue
        seen.add(c["id"])
        rows.append({
            "id": f"path:{c['id']}", "file": c["file"], "old_entry": c["old_entry"], "context": c["context"],
            "code_files": c["code_files"], "token_checks": c["token_checks"], "code_diff": c["code_diff"],
            "target": target("STALE_FACT", path_evidence(c), "\n".join(c["new_entry"]) or None),
            "provenance": "real_path", "repo": c["repo"], "sha": c["sha"], "license": c["license"], "bucket": c["bucket"],
        })
    return rows


# ---------- Task 2: POLICY_CONFLICT / VALID pairs from rule-citing fixes ----------

def harvest(minutes):
    """Fetch search pages the benchmark harvest skipped (page budget or 1,000 cap) into policy_hits.jsonl."""
    deadline = time.time() + minutes * 60
    qlog = json.loads((CAND_DIR / "b2_queries.json").read_text())
    plan = [(f'"per AGENTS.md" in:title is:pr is:merged created:{w}', 1, 10) for w in NAMED_MONTHS]
    rest = [q for q in qlog if q["q"] != NAMED_QUERY and q["fetched"] < min(q["total_count"] or 0, SEARCH_CAP)]
    rest.sort(key=lambda q: -q["cite_regex_new"] / max(q["fetched"], 1))  # best observed citation yield first
    plan += [(q["q"], q["fetched"] // 100 + 1, math.ceil(min(q["total_count"], SEARCH_CAP) / 100)) for q in rest]
    hits = {h["key"]: h for h in load(HITS)} if HITS.exists() else {}
    for q, first, last in plan:
        endpoint = "commits" if "committer-date:" in q else "issues"
        for page in range(first, last + 1):
            if time.time() > deadline:
                break
            d = gh(["-X", "GET", f"search/{endpoint}", "-f", f"q={q}", "-f", "per_page=100", "-f", f"page={page}"])
            time.sleep(2.2)  # search: 30 req/min
            items = (d or {}).get("items") or []
            for it in items:
                hit = hit_from_item(endpoint, it, q)
                if hit and hit["key"] not in hits:
                    hits[hit["key"]] = hit
            if len(items) < 100:
                break
        log(q, "hits", len(hits))
    write_jsonl(HITS, hits.values())
    log("harvest done", len(hits))


def hit_from_item(endpoint, it, q):
    """Same filters and record shape as b2_harvest.main."""
    if endpoint == "issues":
        text = f"{it['title']}\n{it.get('body') or ''}"
        if not CITE_RE.search(text):
            return None
        repo = it["repository_url"].split("/repos/", 1)[1]
        return {"key": f"{repo}#{it['number']}", "kind": "pr", "repo": repo, "number": it["number"],
                "created_at": it["created_at"], "title_cites": bool(CITE_RE.search(it["title"])),
                "provenance_text": text[:6000], "query": q}
    msg = it["commit"]["message"]
    if not CITE_RE.search(msg) or len(it.get("parents", [])) != 1:
        return None
    repo = it["repository"]["full_name"]
    return {"key": f"{repo}@{it['sha']}", "kind": "commit", "repo": repo, "sha": it["sha"],
            "created_at": it["commit"]["committer"]["date"], "title_cites": bool(CITE_RE.search(msg.splitlines()[0])),
            "provenance_text": msg[:6000], "query": q}


def hit_key(h):
    return h.get("key") or (f"{h['repo']}#{h['number']}" if h["kind"] == "pr" else f"{h['repo']}@{h['sha']}")


def likely_high(h):
    """Cheap local proxy for b2_process confidence: the citing text quotes something, or the title cites and reads like a fix."""
    _, quotes = citation_context(h["provenance_text"])
    title = h["provenance_text"].splitlines()[0]
    return bool(quotes) or (h["title_cites"] and bool(b2_process.FIX_TITLE.match(title)))


def build_queue(drops):
    """All harvested hits (benchmark harvest, read-only, plus ours) minus exclusions, ranked round-robin, <=3 per repo."""
    bench, orgs, pilot = exclusions()
    done = {json.loads(l)["key"] for l in open(PROCESS_LOG)} if PROCESS_LOG.exists() else set()
    hits = {}
    for h in load(CAND_DIR / "b2_hits.jsonl") + (load(HITS) if HITS.exists() else []):
        hits.setdefault(hit_key(h), {**h, "key": hit_key(h)})
    drops["policy_raw_hits"] = len(hits)
    kept = []
    for h in hits.values():
        reason = excluded_reason(h["repo"], bench, orgs, pilot)
        if reason:
            drops[f"policy_hit_{reason}"] += 1
        else:
            kept.append(h)
    meta = repo_meta([h["repo"] for h in kept])
    by_repo = defaultdict(list)
    for h in kept:
        ok, reason, info = eligibility(h["repo"], meta.get(h["repo"].lower()))
        if not ok:
            drops[f"policy_hit_{reason}"] += 1
            continue
        if excluded_reason(info["repo"], bench, orgs, pilot):  # canonical name after a rename
            drops["policy_hit_benchmark_or_pilot_after_rename"] += 1
            continue
        h.update(spdx=info["spdx"], stars=info["stars"], repo=info["repo"])
        by_repo[h["repo"]].append(h)
    ranked = []
    for hs in by_repo.values():
        hs.sort(key=lambda x: (not likely_high(x), not x["title_cites"], x["kind"] != "pr"))
        ranked += list(enumerate(hs[:MAX_PAIRS_PER_REPO]))
        drops["policy_hit_per_repo_cap"] += max(0, len(hs) - MAX_PAIRS_PER_REPO)
    ranked.sort(key=lambda kh: (kh[0], not likely_high(kh[1]), -kh[1]["stars"]))
    return [h for _, h in ranked if h["key"] not in done]


def process(minutes, workers=4):
    """Run b2_process.process on the queue until the deadline; append results so a stop loses nothing."""
    deadline = time.time() + minutes * 60
    b2_process.blame_hint = lambda *a: (None, None)  # violating-commit hint is benchmark metadata; saves a call per hit
    drops = Counter()
    queue = build_queue(drops)
    log("queue", len(queue), dict(drops))
    n_ok = 0
    with ThreadPoolExecutor(workers) as ex, open(CANDS, "a") as out, open(PROCESS_LOG, "a") as plog:
        for i in range(0, len(queue), workers * 2):
            if time.time() > deadline:
                log("time box reached; unprocessed", len(queue) - i)
                break
            batch = queue[i:i + workers * 2]
            for h, (rec, reason) in zip(batch, ex.map(b2_process.safe, batch)):
                plog.write(json.dumps({"key": h["key"], "repo": h["repo"], "reason": reason,
                                       "confidence": rec and rec["confidence"]}) + "\n")
                if rec is not None:
                    n_ok += 1
                    out.write(json.dumps(slim(rec, h), ensure_ascii=False) + "\n")
            out.flush()
            plog.flush()
            log("processed", i + len(batch), "ok", n_ok)


def slim(rec, h):
    lines = rec.pop("rule_file_text").splitlines()
    ln = rec["rule_line_number"]
    rule_lines = set(range(ln, ln + len(rec["rule_text_at_parent"].splitlines())))
    window = range(max(1, ln - CONTEXT_RADIUS), min(len(lines), ln + CONTEXT_RADIUS) + 1)
    rec["context"] = [lines[i - 1] for i in window if i not in rule_lines and lines[i - 1].strip()]
    rec.pop("provenance_text")
    return {"key": h["key"], "spdx": h["spdx"], **rec}


def policy_rows(drops):
    rows = []
    for c in load(CANDS) if CANDS.exists() else []:
        if c["confidence"] not in KEEP_CONFIDENCE:
            drops["policy_low_confidence"] += 1
            continue
        changed = next((f for f in c["changed_files"] if not f.lower().endswith(b2_process.DOC_EXT)), c["changed_files"][0])
        where = f"line {c['rule_line_number']} of {c['rule_file_path']}"
        rule = c["rule_text_at_parent"].splitlines()[0].strip()
        base = {"file": c["rule_file_path"], "old_entry": c["rule_text_at_parent"].splitlines(), "context": c["context"],
                "code_files": c["changed_files"], "token_checks": [], "provenance": "real_policy_heuristic",
                "repo": c["repo"], "sha": c["fix_ref"]["fix_sha"], "license": c["spdx"], "confidence": c["confidence"],
                "pair_id": c["key"]}
        rows.append({**base, "id": f"policy:{c['key']}:violating", "bucket": "policy_violating",
                     "code_diff": reverse_diff(c["fix_diff"]),
                     "target": target("POLICY_CONFLICT", f"The change to {changed} breaks the rule at {where}: {rule}")})
        rows.append({**base, "id": f"policy:{c['key']}:fix", "bucket": "policy_fix", "code_diff": c["fix_diff"],
                     "target": target("VALID", f"The change to {changed} complies with the rule at {where}: {rule}")})
    return rows


# ---------- assembly ----------

def capped(rows, cap, unit, drops, reason):
    """Keep the first `cap` units per repo in input order (unit = row id or pair id)."""
    seen = defaultdict(list)
    out = []
    for r in rows:
        units = seen[r["repo"]]
        if unit(r) not in units:
            if len(units) >= cap:
                drops[reason] += 1
                continue
            units.append(unit(r))
        out.append(r)
    return out


def assemble():
    drops = Counter()
    bench, orgs, pilot = exclusions()
    rows = path_rows(drops) + policy_rows(drops)
    source_rows = dict(Counter(r["provenance"] for r in rows))
    kept = []
    for r in rows:
        reason = excluded_reason(r["repo"], bench, orgs, pilot) or (r["license"] not in LICENCES and "licence")
        if reason:
            drops[f"{r['provenance']}_{reason}"] += 1
        else:
            kept.append(r)
    probe = [{"id": r["id"], "repo": r["repo"], "rule": "\n".join(r["old_entry"]), "diff": r["code_diff"]} for r in kept]
    hits = {h["train_id"]: h["reason"] for h in find_overlaps(probe, bench_items(), forks={})}
    for r in kept:
        if r["id"] in hits:
            drops[f"{r['provenance']}_contamination_{hits[r['id']]}"] += 1
    pair_hit = {r["pair_id"] for r in kept if r["id"] in hits and "pair_id" in r}  # drop both halves of a pair
    drops["real_policy_heuristic_contamination_pair_partner"] = sum(
        1 for r in kept if r["id"] not in hits and r.get("pair_id") in pair_hit)
    kept = [r for r in kept if r["id"] not in hits and r.get("pair_id") not in pair_hit]
    paths = capped([r for r in kept if r["provenance"] == "real_path"], MAX_AUTO_PER_REPO, lambda r: r["id"],
                   drops, "real_path_per_repo_cap")
    pairs = capped([r for r in kept if r["provenance"] == "real_policy_heuristic"], MAX_PAIRS_PER_REPO,
                   lambda r: r["pair_id"], drops, "real_policy_heuristic_per_repo_cap_rows")
    pool = [{**r, "code_diff": r["code_diff"][:STORED_DIFF_CHARS]} for r in paths + pairs]
    write_jsonl(POOL, pool)
    labels = lambda rs: dict(Counter(json.loads(r["target"])["label"] for r in rs))
    stats = {
        "rows": len(pool), "by_label": labels(pool), "by_provenance": dict(Counter(r["provenance"] for r in pool)),
        "by_bucket": dict(Counter(r["bucket"] for r in pool)),
        "by_provenance_label": {p: labels([r for r in pool if r["provenance"] == p]) for p in PROVENANCES},
        "distinct_repos": len({r["repo"].lower() for r in pool}),
        "distinct_repos_by_provenance": {p: len({r["repo"].lower() for r in pool if r["provenance"] == p})
                                         for p in PROVENANCES},
        "licences": dict(Counter(r["license"] for r in pool)), "source_rows": source_rows, "dropped": dict(sorted(drops.items())),
        "policy_process_outcomes": dict(Counter(json.loads(l)["reason"] for l in open(PROCESS_LOG)))
        if PROCESS_LOG.exists() else {},
    }
    STATS.write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps(stats, indent=1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["harvest", "process", "assemble"])
    p.add_argument("--minutes", type=float, default=30)
    a = p.parse_args()
    TRAIN.mkdir(parents=True, exist_ok=True)
    {"harvest": lambda: harvest(a.minutes), "process": lambda: process(a.minutes), "assemble": assemble}[a.stage]()


if __name__ == "__main__":
    main()
