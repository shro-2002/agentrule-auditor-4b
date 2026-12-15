"""Build the B3r repo population: repos with AGENTS.md / CLAUDE.md found via code search,
>= 50 stars, permissive licence, not fork/archived/excluded. Writes data/candidates/b3r_population.json."""
import json
import time

from ghutil import CAND_DIR, eligibility, gh, log, repo_meta

SIZES = ["0..1500", "1501..4000", "4001..9000", ">9000"]
MIN_STARS = 50


def main():
    raw = CAND_DIR / "b3r_codesearch_raw.json"
    if raw.exists():  # reuse the saved code-search harvest instead of re-querying
        doc = json.loads(raw.read_text())
        return build({k: set(v) for k, v in doc["hits"].items()}, doc["queries"])
    hits, queries = {}, []
    for fname in ("AGENTS.md", "CLAUDE.md"):
        for size in SIZES:
            q = f"filename:{fname} size:{size}"
            n_raw = 0
            for page in range(1, 11):
                d = gh(["-X", "GET", "search/code", "-f", f"q={q}", "-f", "per_page=100", "-f", f"page={page}"])
                time.sleep(6.5)  # code search: 10 req/min
                items = (d or {}).get("items") or []
                for it in items:
                    hits.setdefault(it["repository"]["full_name"], set()).add(it["path"])
                n_raw += len(items)
                if len(items) < 100:
                    break
            queries.append({"q": q, "total_count": (d or {}).get("total_count"), "fetched": n_raw})
            log(q, n_raw, "repos so far", len(hits))
    raw.write_text(json.dumps({"queries": queries, "hits": {k: sorted(v) for k, v in hits.items()}}))
    build(hits, queries)


def build(hits, queries):
    # code search filename: also matches e.g. "customizing-agents.mdx"; keep exact instruction-file basenames only
    exact = {k: {p for p in v if p.rsplit("/", 1)[-1].lower() in ("agents.md", "claude.md")} for k, v in hits.items()}
    n_nonexact = sum(1 for v in exact.values() if not v)
    hits = {k: v for k, v in exact.items() if v}
    meta = repo_meta(list(hits))
    drops, pop = {"no_exact_instruction_filename": n_nonexact}, []
    for name, paths in hits.items():
        ok, reason, info = eligibility(name, meta.get(name.lower()))
        if ok and info["stars"] < MIN_STARS:
            ok, reason = False, "stars_lt_50"
        if not ok:
            drops[reason] = drops.get(reason, 0) + 1
            continue
        pop.append({**info, "instr_paths": sorted(paths)})
    pop.sort(key=lambda r: r["repo"].lower())
    out = {"queries": queries, "raw_repos": len(hits) + n_nonexact, "dropped": drops, "population": pop}
    (CAND_DIR / "b3r_population.json").write_text(json.dumps(out, indent=1))
    log("population", len(pop), "drops", drops)


if __name__ == "__main__":
    main()
