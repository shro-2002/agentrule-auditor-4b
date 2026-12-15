"""Thin stdlib wrappers around the authenticated `gh` CLI (zero paid calls)."""
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAND_DIR = ROOT / "data" / "candidates"
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0", "Unlicense", "0BSD"}
BANNED_OWNER = "shro-2002"
EXCLUDED_FILE = ROOT / "data" / "excluded_repos_pilot.json"  # restricted (names the Phase 0 pilot repos); not published


@lru_cache(maxsize=1)
def excluded():
    """Pilot repositories barred from mining. Read on first use, so importing this module needs no private data;
    mining itself still fails loudly (FileNotFoundError) without the file rather than silently excluding nothing."""
    return frozenset(r.lower() for r in json.loads(EXCLUDED_FILE.read_text()))
INSTR_NAMES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "copilot-instructions.md", ".cursorrules")
CAP = 20_000


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)


def gh(args, accept=None, raw=False, tries=6):
    """Run `gh api ...`; sleep and retry on rate limits. Returns parsed JSON, text, or None on 404/422."""
    cmd = ["gh", "api"] + (["-H", f"Accept: {accept}"] if accept else []) + args
    for i in range(tries):
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout if raw else json.loads(p.stdout or "null")
        err = (p.stderr + p.stdout[:300]).lower()
        if "rate limit" in err or "403" in err and "abuse" in err or "429" in err:
            wait = 65 if "secondary" not in err else 90
            log(f"rate limited, sleeping {wait}s ({i})")
            time.sleep(wait)
            continue
        if any(c in err for c in ("404", "422", "not found", "406", "too large", "409")):
            return None
        log("gh error", args[:3], err[:200])
        time.sleep(5)
    return None


def graphql(query):
    try:
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}"], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {}
    try:
        return json.loads(p.stdout).get("data") or {}
    except json.JSONDecodeError:
        if "rate limit" in p.stderr.lower():
            time.sleep(65)
            return graphql(query)
        return {}


def repo_meta(names):
    """Batch repo metadata via GraphQL. Returns {lower_name: dict or None}."""
    names = list(dict.fromkeys(names))
    chunks = [names[i:i + 25] for i in range(0, len(names), 25)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for part in ex.map(_meta_chunk, chunks):
            out.update(part)
    return out


def _meta_chunk(chunk):
    parts = []
    for j, n in enumerate(chunk):
        o, r = n.split("/", 1)
        parts.append(f'r{j}: repository(owner:{json.dumps(o)}, name:{json.dumps(r)}) {{ nameWithOwner stargazerCount isFork isArchived '
                     f'licenseInfo {{ spdxId }} defaultBranchRef {{ name }} parent {{ nameWithOwner }} }}')
    data = graphql("query {" + " ".join(parts) + "}")
    return {n.lower(): data.get(f"r{j}") for j, n in enumerate(chunk)}


def eligibility(name, meta):
    """Return (ok, reason, info). Applies owner/exclusion/fork/archived/licence rules."""
    if meta is None:
        return False, "unfetchable", {}
    low = meta["nameWithOwner"].lower()
    info = {"repo": meta["nameWithOwner"], "stars": meta["stargazerCount"],
            "spdx": (meta.get("licenseInfo") or {}).get("spdxId"),
            "default_branch": (meta.get("defaultBranchRef") or {}).get("name"), "fork_source": None}
    if low.split("/")[0] == BANNED_OWNER:
        return False, "excluded_repo", info
    if low in excluded():
        return False, "excluded_repo", info
    if meta["isFork"]:  # folded into its source (GraphQL parent); the source is mined on its own merits
        info["fork_source"] = (meta.get("parent") or {}).get("nameWithOwner")
        return False, "fork", info
    if meta["isArchived"]:
        return False, "archived", info
    if info["spdx"] not in PERMISSIVE:
        return False, "licence", info
    return True, "ok", info


def file_at(repo, path, ref):
    """Raw file text at ref, or None."""
    t = gh([f"repos/{repo}/contents/{path}?ref={ref}"], accept="application/vnd.github.raw", raw=True)
    return t


def diff_stats(diff):
    files, added, deleted = [], 0, 0
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            files.append(line.split(" b/", 1)[-1])
        elif line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            deleted += 1
    return files, added, deleted


def is_instr(path):
    base = path.rsplit("/", 1)[-1]
    return base in INSTR_NAMES or base.upper() in ("AGENTS.MD", "CLAUDE.MD", "GEMINI.MD") or "/.cursor/rules/" in "/" + path


def write_jsonl(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
