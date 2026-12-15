"""Stage 1 of B2: harvest merged PRs / commits whose text cites an instruction-file rule.
Writes data/candidates/b2_hits.jsonl and b2_queries.json (query log)."""
import json
import time

from ghutil import CAND_DIR, gh, log
from rules import CITE_RE

WINDOWS = ["2024-06-01..2025-08-31", "2025-09-01..2026-01-31", "2026-02-01..2026-05-31", "2026-06-01..2026-12-31"]
PR_QUERIES = [  # (query, pages per window)
    ('"per AGENTS.md" in:title', 4), ('"per CLAUDE.md" in:title', 4),
    ('"violates AGENTS.md"', 2), ('"violation of AGENTS.md"', 2), ('"violates CLAUDE.md"', 2), ('"violation of CLAUDE.md"', 2),
    ('"comply with AGENTS.md"', 2), ('"comply with CLAUDE.md"', 2), ('"AGENTS.md says"', 1), ('"CLAUDE.md says"', 1),
    ('"as AGENTS.md requires"', 1), ('"according to AGENTS.md"', 1), ('"according to CLAUDE.md"', 1),
    ('"follow CLAUDE.md"', 1), ('"per copilot-instructions"', 2), ('"copilot-instructions.md says"', 1),
    ('"per .cursorrules"', 2), ('cursorrules in:title', 2), ('"per GEMINI.md"', 2),
    ('"AGENTS.md compliance" in:title', 2), ('"CLAUDE.md compliance" in:title', 2),
    ('"AGENTS.md conventions" in:title', 2), ('"CLAUDE.md conventions" in:title', 2),
]
COMMIT_QUERIES = ['"per AGENTS.md"', '"per CLAUDE.md"', '"violates AGENTS.md"', '"violates CLAUDE.md"', '"per copilot-instructions"']


def run(endpoint, q, pages):
    items, total = [], None
    for page in range(1, pages + 1):
        d = gh(["-X", "GET", f"search/{endpoint}", "-f", f"q={q}", "-f", "per_page=100", "-f", f"page={page}"])
        time.sleep(2.2)  # search: 30 req/min
        got = (d or {}).get("items") or []
        total = (d or {}).get("total_count", total)
        items += got
        if len(got) < 100:
            break
    return items, total


def main():
    hits, qlog = {}, []
    for base, pages in PR_QUERIES:
        for w in WINDOWS:
            q = f"{base} is:pr is:merged created:{w}"
            items, total = run("issues", q, pages)
            kept = 0
            for it in items:
                text = f"{it['title']}\n{it.get('body') or ''}"
                if not CITE_RE.search(text):
                    continue
                repo = it["repository_url"].split("/repos/", 1)[1]
                key = f"{repo}#{it['number']}"
                if key not in hits:
                    kept += 1
                    hits[key] = {"kind": "pr", "repo": repo, "number": it["number"], "created_at": it["created_at"],
                                 "title_cites": bool(CITE_RE.search(it["title"])), "provenance_text": text[:6000], "query": q}
            qlog.append({"q": q, "total_count": total, "fetched": len(items), "cite_regex_new": kept})
            log(q, total, len(items), kept, "hits", len(hits))
    for base in COMMIT_QUERIES:
        for w in WINDOWS:
            q = f"{base} committer-date:{w}"
            items, total = run("commits", q, 2)
            kept = 0
            for it in items:
                msg = it["commit"]["message"]
                if not CITE_RE.search(msg) or len(it.get("parents", [])) != 1:
                    continue
                repo = it["repository"]["full_name"]
                key = f"{repo}@{it['sha']}"
                if key not in hits:
                    kept += 1
                    hits[key] = {"kind": "commit", "repo": repo, "sha": it["sha"], "created_at": it["commit"]["committer"]["date"],
                                 "title_cites": bool(CITE_RE.search(msg.splitlines()[0])), "provenance_text": msg[:6000], "query": q}
            qlog.append({"q": q, "total_count": total, "fetched": len(items), "cite_regex_new": kept})
            log(q, total, len(items), kept, "hits", len(hits))
    with open(CAND_DIR / "b2_hits.jsonl", "w") as f:
        for h in hits.values():
            f.write(json.dumps(h) + "\n")
    (CAND_DIR / "b2_queries.json").write_text(json.dumps(qlog, indent=1))
    log("done", len(hits))


if __name__ == "__main__":
    main()
