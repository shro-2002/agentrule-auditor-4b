"""Stage 2 of B2: turn harvested hits into candidate records (diff, parent, rule at parent, blame hint).
Writes data/candidates/b2_candidates.jsonl and b2_drops.json."""
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from ghutil import CAP, CAND_DIR, diff_stats, eligibility, file_at, gh, graphql, is_instr, log, repo_meta, write_jsonl
from rules import CITE_RE, best_rule

PER_REPO_CAP = 3
MAX_QUEUE = 700  # core-API budget: ~4.5 REST calls per processed hit
MAX_CHANGED = 1000
DOC_EXT = (".md", ".mdx", ".txt", ".rst")
FIX_TITLE = re.compile(r"^(fix|refactor|chore|style|perf|test|lint|clean|enforce|align|comply|replace|remove|use|rename|move)", re.I)


def build_diff(files):
    parts = []
    for f in files:
        a = f.get("previous_filename", f["filename"])
        parts.append(f"diff --git a/{a} b/{f['filename']}\n--- a/{a}\n+++ b/{f['filename']}\n{f.get('patch', '[binary or oversized patch omitted]')}\n")
    return "".join(parts)


def cited_names(text):
    names = []
    for m in CITE_RE.finditer(text):
        n = (m.group(1) or m.group(2)).lower()
        n = "copilot-instructions.md" if n.startswith("copilot") else n
        names.append({"agents.md": "AGENTS.md", "claude.md": "CLAUDE.md", "gemini.md": "GEMINI.md"}.get(n, n))
    return list(dict.fromkeys(names))


def pick_instr_path(repo, parent, names, changed):
    tree = gh([f"repos/{repo}/git/trees/{parent}?recursive=1"]) or {}
    paths = [t["path"] for t in tree.get("tree", []) if t.get("type") == "blob"]
    for name in names:
        cands = [p for p in paths if p.rsplit("/", 1)[-1].lower() == name.lower()]
        if not cands:
            continue
        def depth_match(p):
            d = p.rsplit("/", 1)[0] + "/" if "/" in p else ""
            return max((len(d) for c in changed if c.startswith(d)), default=-1)
        cands.sort(key=lambda p: (-depth_match(p), p.count("/")))
        return cands[0]
    return None


def old_lines(patch):
    """Old-side line numbers of deleted lines in a unified patch."""
    out, old = [], 0
    for line in (patch or "").splitlines():
        m = re.match(r"@@ -(\d+)", line)
        if m:
            old = int(m.group(1))
            continue
        if line.startswith("-"):
            out.append(old)
            old += 1
        elif line.startswith(" "):
            old += 1
    return out


def blame_hint(repo, parent, files):
    for f in files:
        if is_instr(f["filename"]) or f["filename"].endswith(DOC_EXT) or f.get("status") == "added":
            continue
        lines = old_lines(f.get("patch"))
        if not lines:
            continue
        o, r = repo.split("/", 1)
        q = (f'query {{ repository(owner:{json.dumps(o)}, name:{json.dumps(r)}) {{ object(oid:{json.dumps(parent)}) {{ ... on Commit {{ '
             f'blame(path:{json.dumps(f.get("previous_filename", f["filename"]))}) {{ ranges {{ startingLine endingLine commit {{ oid }} }} }} }} }} }} }}')
        d = graphql(q)
        ranges = (((d.get("repository") or {}).get("object") or {}).get("blame") or {}).get("ranges") or []
        votes = Counter(rg["commit"]["oid"] for rg in ranges for ln in lines if rg["startingLine"] <= ln <= rg["endingLine"])
        if votes:
            return votes.most_common(1)[0][0], f["filename"]
    return None, None


def process(h):
    repo = h["repo"]
    if h["kind"] == "pr":
        pr = gh([f"repos/{repo}/pulls/{h['number']}"])
        if not pr or not pr.get("merged") or not pr.get("merge_commit_sha"):
            return None, "unfetchable"
        fix_sha = pr["merge_commit_sha"]
    else:
        fix_sha = h["sha"]
    c = gh([f"repos/{repo}/commits/{fix_sha}"])
    if not c or not c.get("parents"):
        return None, "unfetchable"
    parent = c["parents"][0]["sha"]
    files = c.get("files") or []
    changed = [f["filename"] for f in files]
    if not files:
        return None, "unfetchable"
    if any(is_instr(p) for p in changed):
        return None, "edits_instruction_file"
    if c.get("stats", {}).get("total", 0) > MAX_CHANGED or len(files) >= 300:
        return None, "too_large"
    if all(p.lower().endswith(DOC_EXT) for p in changed):
        return None, "docs_only"
    names = cited_names(h["provenance_text"])
    path = pick_instr_path(repo, parent, names, changed)
    instr = file_at(repo, path, parent) if path else None
    if not instr:
        return None, "instruction_file_missing_at_parent"
    diff = build_diff(files)
    ln, line, score, verbatim = best_rule(instr, h["provenance_text"], diff)
    if not ln:
        return None, "no_rule_line_match"
    vsha, vfile = blame_hint(repo, parent, files)
    title = h["provenance_text"].splitlines()[0]
    fixlike = bool(FIX_TITLE.match(re.sub(r"^\W*(\w+)(\(.*?\))?!?:\s*", r"\1 ", title)))
    conf = "high" if verbatim or (score >= 2.5 and h["title_cites"] and fixlike) else "med" if score >= 1.5 else "low"
    lines = instr.splitlines()
    nxt = lines[ln] if ln < len(lines) else ""
    rule_text = line if not nxt.startswith(("  ", "\t")) or not nxt.strip() else line + "\n" + nxt.strip()
    rec = {
        "repo": repo, "fix_ref": {"pr": h.get("number"), "fix_sha": fix_sha}, "fix_parent_sha": parent,
        "rule_file_path": path, "rule_text_at_parent": rule_text, "rule_line_number": ln,
        "rule_file_text": instr[:CAP], "rule_file_truncated": len(instr) > CAP,
        "fix_diff": diff[:CAP], "fix_diff_truncated": len(diff) > CAP, "changed_files": changed,
        "changed_lines": c.get("stats", {}).get("total"), "violating_hint": vsha, "violating_hint_file": vfile,
        "heuristic_note": f"{h['kind']} text cites {'/'.join(names) or 'instruction file'}"
                          f"{' in title' if h['title_cites'] else ''}; best rule-line overlap={score}{', verbatim quote' if verbatim else ''}",
        "confidence": conf, "match_score": score, "created_at": h["created_at"], "harvest_query": h["query"],
        "provenance_text": h["provenance_text"],
    }
    return rec, "ok"


def main():
    hits = [json.loads(l) for l in open(CAND_DIR / "b2_hits.jsonl")]
    drops = Counter()
    meta = repo_meta([h["repo"] for h in hits])
    by_repo = defaultdict(list)
    for h in hits:
        ok, reason, info = eligibility(h["repo"], meta.get(h["repo"].lower()))
        if not ok:
            drops[reason] += 1
            continue
        h.update(spdx=info["spdx"], stars=info["stars"], repo=info["repo"])
        by_repo[h["repo"]].append(h)
    ranked = []
    for repo, hs in by_repo.items():
        hs.sort(key=lambda x: (not x["title_cites"], x["kind"] != "pr"))
        ranked += [(k, h) for k, h in enumerate(hs[:PER_REPO_CAP])]
        drops["per_repo_cap"] += max(0, len(hs) - PER_REPO_CAP)
    ranked.sort(key=lambda kh: (kh[0], not kh[1]["title_cites"], -kh[1]["stars"]))  # round-robin across repos
    queue = [h for _, h in ranked[:MAX_QUEUE]]
    drops["queue_budget_unprocessed"] += max(0, len(ranked) - MAX_QUEUE)
    log("eligible hits", sum(map(len, by_repo.values())), "repos", len(by_repo), "queue", len(queue))
    recs, per_repo = [], Counter()
    with ThreadPoolExecutor(4) as ex:
        for h, (rec, reason) in zip(queue, ex.map(lambda x: safe(x), queue)):
            if rec is None:
                drops[reason] += 1
                continue
            per_repo[h["repo"]] += 1
            rec.update(spdx=h["spdx"], stars=h["stars"])
            recs.append(rec)
            if len(recs) % 20 == 0:
                log("candidates", len(recs))
    recs.sort(key=lambda r: (r["repo"].lower(), r["created_at"]))
    for i, r in enumerate(recs, 1):
        r["candidate_id"] = f"c-b2-{i:04d}"
    write_jsonl(CAND_DIR / "b2_candidates.jsonl", [{"candidate_id": r.pop("candidate_id"), **r} for r in recs])
    (CAND_DIR / "b2_drops.json").write_text(json.dumps({"raw_hits": len(hits), "dropped": drops, "final": len(recs),
                                                        "distinct_repos": len(per_repo)}, indent=1))
    log("final", len(recs), "repos", len(per_repo), dict(drops))


def safe(h):
    try:
        return process(h)
    except Exception as e:  # keep the batch alive; count as unfetchable
        log("error", h["repo"], repr(e)[:200])
        return None, "unfetchable"


if __name__ == "__main__":
    main()
