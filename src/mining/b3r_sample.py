"""B3r: independently sampled compliant-change controls. One random merged non-bot commit (last 180 days,
<= 400 changed lines, touches a non-markdown source file) per randomly sampled repo, paired with one random
in-scope rule from the instruction file at the commit's parent. Labels are left null for human annotation."""
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from ghutil import CAP, CAND_DIR, file_at, gh, is_instr, log, write_jsonl
from rules import CITE_RE, rule_lines

SEED = 20261201
MAX_LINES = 400
TRIES_PER_REPO = 6
SRC_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".kts", ".swift", ".c", ".h", ".cc",
           ".cpp", ".hpp", ".cs", ".rb", ".php", ".scala", ".ex", ".exs", ".erl", ".dart", ".lua", ".sh", ".bash", ".zig", ".vue",
           ".svelte", ".sql", ".r", ".jl", ".clj", ".hs", ".ml", ".m", ".mm", ".css", ".scss", ".html", ".tf", ".nix", ".proto"}
LANG = {".py": "python", ".js": "javascript", ".jsx": "react", ".ts": "typescript", ".tsx": "react|typescript", ".go": "go(lang)?",
        ".rs": "rust", ".java": "java", ".kt": "kotlin", ".swift": "swift", ".c": r"\bc\b", ".cpp": r"c\+\+", ".cs": r"c#|\.net",
        ".rb": "ruby|rails", ".php": "php", ".dart": "dart|flutter", ".sh": "shell|bash", ".vue": "vue", ".svelte": "svelte",
        ".sql": "sql", ".css": "css|tailwind", ".scss": "scss|css", ".html": "html", ".ex": "elixir", ".scala": "scala"}
GENERAL = re.compile(r"\b(code|function|functions|test|tests|import|imports|naming|name|variable|comment|comments|error|errors|type|types|"
                     r"lint|format|style|class|method|module|log|logging|exception|api|file|files|dependency|dependencies)\b", re.I)
BOTS = re.compile(r"\[bot\]|dependabot|renovate|github-actions|pre-commit-ci|snyk-bot|copilot-swe-agent|allcontributors", re.I)


def ext(p):
    m = re.search(r"(\.[A-Za-z0-9+]+)$", p)
    return m.group(1).lower() if m else ""


def in_scope(rule, src_files):
    low = rule.lower()
    for p in src_files:
        e = ext(p)
        if e and e in low or re.search(LANG.get(e, r"$^"), low):
            return True
        if any(len(seg) >= 3 and re.search(rf"\b{re.escape(seg.lower())}\b", low) for seg in p.split("/")[:-1]):
            return True
    return bool(GENERAL.search(rule))


def choose_instr(repo, paths, parent, changed):
    def key(p):
        d = p.rsplit("/", 1)[0] + "/" if "/" in p else ""
        hit = max((len(d) for c in changed if c.startswith(d)), default=-1)
        return (-hit, 0 if p.endswith("AGENTS.md") else 1, p)
    for p in sorted(paths, key=key):
        txt = file_at(repo, p, parent)
        if txt:
            return p, txt
    return None, None


def sample_repo(entry, since):
    repo, rng = entry["repo"], random.Random(f"{SEED}:{entry['repo']}")
    commits = []
    for page in (1, 2, 3):
        d = gh([f"repos/{repo}/commits?sha={entry['default_branch']}&since={since}&per_page=100&page={page}"]) or []
        commits += d
        if len(d) < 100:
            break
    elig = [c for c in commits if len(c.get("parents", [])) == 1
            and not BOTS.search(((c.get("author") or {}).get("login") or "") + " " + c["commit"]["author"]["name"])]
    if not elig:
        return None, "no_eligible_commit", 0
    rng.shuffle(elig)
    last = "no_eligible_commit"
    for c in elig[:TRIES_PER_REPO]:
        d = gh([f"repos/{repo}/commits/{c['sha']}"])
        if not d:
            last = "unfetchable"; continue
        files = d.get("files") or []
        changed = [f["filename"] for f in files]
        src = [p for p in changed if ext(p) in SRC_EXT]
        if d["stats"]["total"] > MAX_LINES or len(files) >= 300:
            last = "too_large"; continue
        if not src:
            last = "no_source_file"; continue
        if any(is_instr(p) for p in changed):
            last = "edits_instruction_file"; continue
        path, instr = choose_instr(repo, entry["instr_paths"], d["parents"][0]["sha"], changed)
        if not instr:
            last = "instruction_file_missing_at_parent"; continue
        scoped = [(ln, s) for ln, s in rule_lines(instr) if in_scope(s, src)]
        if not scoped:
            last = "no_scoped_rule"; continue
        ln, rule = rng.choice(scoped)
        diff = "".join(f"diff --git a/{f.get('previous_filename', f['filename'])} b/{f['filename']}\n--- a/{f.get('previous_filename', f['filename'])}\n"
                       f"+++ b/{f['filename']}\n{f.get('patch', '[binary or oversized patch omitted]')}\n" for f in files)
        return {
            "repo": repo, "spdx": entry["spdx"], "stars": entry["stars"], "commit_ref": {"commit_sha": d["sha"]},
            "commit_parent_sha": d["parents"][0]["sha"], "rule_file_path": path, "rule_text_at_parent": rule,
            "rule_line_number": ln, "rule_file_text": instr[:CAP], "rule_file_truncated": len(instr) > CAP,
            "commit_diff": diff[:CAP], "commit_diff_truncated": len(diff) > CAP, "changed_files": changed,
            "changed_lines": d["stats"]["total"], "violating_hint": None, "label": None,
            "heuristic_note": f"random control: commit sampled from {len(elig)} eligible; rule sampled from {len(scoped)} in-scope lines",
            "confidence": None, "committed_at": d["commit"]["committer"]["date"],
            "message_cites_instruction_file": bool(CITE_RE.search(d["commit"]["message"])),
            "eligible_commit_pool": len(elig), "commit_list_truncated": len(commits) >= 300,
            "provenance_text": d["commit"]["message"][:6000],
        }, "ok", len(elig)
    return None, last, len(elig)


def main(max_repos=260, batch=20):
    pop_doc = json.loads((CAND_DIR / "b3r_population.json").read_text())
    pop = pop_doc["population"]
    order = pop[:]
    random.Random(SEED).shuffle(order)
    since = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
    recs, drops, attempted = [], {}, 0
    with ThreadPoolExecutor(5) as ex:
        for i in range(0, min(max_repos, len(order)), batch):
            chunk = order[i:i + batch]
            for entry, (rec, reason, _) in zip(chunk, ex.map(lambda e: sample_repo(e, since), chunk)):
                attempted += 1
                if rec:
                    recs.append(rec)
                else:
                    drops[reason] = drops.get(reason, 0) + 1
            log("attempted", attempted, "accepted", len(recs))
            if len(recs) >= 110:
                break
    for j, r in enumerate(recs, 1):
        r["candidate_id"] = f"c-b3r-{j:04d}"
        r["sampling_seed"] = SEED
        r["population_size"] = len(pop)
    write_jsonl(CAND_DIR / "b3r_candidates.jsonl", [{"candidate_id": r.pop("candidate_id"), **r} for r in recs])
    (CAND_DIR / "b3r_drops.json").write_text(json.dumps({"seed": SEED, "population_size": len(pop), "repos_attempted": attempted,
                                                         "dropped": drops, "final": len(recs), "since": since}, indent=1))
    log("final", len(recs), drops)


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
