"""Invent pilot: about 100 synthetic rule + diff scenarios, audited before any scale-up.

Owner runs the API steps in their own terminal, with ADAPTION_API_KEY exported there (Claude never reads the key):
    python3 src/invent_pilot.py estimate                 # free: prints the credit estimate
    python3 src/invent_pilot.py run --approved 10        # paid: refuses if the estimate exceeds 10 or breaches the reserve
    python3 src/invent_pilot.py fetch <dataset_id>       # only if `run` was interrupted after launch
Then, no key needed:
    python3 src/invent_pilot.py parse                    # data/invent/pilot.jsonl + shortcut and separation report
Scenario families are fixed here, before any data exists: dev families never appear in training.
"""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from contamination import jaccard, shingles
from ledger import Ledger

OUT = Path("data/invent")
LEDGER = Path("manifests/credit_ledger.jsonl")
ROWS, RESERVE, NEAR_DUP = 100, 250, 0.8
FAMILIES = {
    "F01": "secrets and credentials handling", "F02": "logging and personal data", "F03": "layered architecture and module boundaries",
    "F04": "error handling and retries", "F05": "dependencies and package-manager policy", "F06": "database access and migrations",
    "F07": "async and concurrency safety", "F08": "testing requirements", "F09": "public API and versioning conventions",
    "F10": "configuration and feature flags",
}
DEV_FAMILIES = {"F03", "F07", "F10"}  # held out: unseen rule families for the independent dev evaluation
KINDS = {"overt_violation": "POLICY_CONFLICT", "subtle_violation": "POLICY_CONFLICT", "compliant": "VALID",
         "hard_negative": "VALID", "ambiguous": "INSUFFICIENT_EVIDENCE"}

DATASET_PROMPT = f"""Training data for a code-review model that audits ONE rule from an AI coding agent instruction file (AGENTS.md, CLAUDE.md, .github/copilot-instructions.md) against ONE code change.

Every row has exactly this prompt layout (keep the header lines and their order exactly):
FAMILY: <one id from the list below>
KIND: <one of: overt_violation, subtle_violation, compliant, hard_negative, ambiguous>
Instruction file: <AGENTS.md or CLAUDE.md or .github/copilot-instructions.md>
Entry:
<the rule: one realistic instruction-file line or bullet, written the way real teams write them>
Neighbouring lines (unchanged):
<2 to 4 other real-looking lines from the same instruction file>
Files changed in the commit: <comma-separated paths>
Code diff:
<a realistic unified git diff: diff --git, ---/+++ headers, @@ hunk headers with line numbers, 8 to 40 changed lines, real-looking code in Python, TypeScript, Go, Rust or Java>

The completion is ONLY this JSON object: {{"label": "...", "evidence": "one sentence naming the file and the decisive added or removed code", "repair": null}}
Labels by KIND: overt_violation and subtle_violation -> POLICY_CONFLICT; compliant and hard_negative -> VALID; ambiguous -> INSUFFICIENT_EVIDENCE. "repair" is always null.

Rule families (use each about equally, 10 rows each): {"; ".join(f"{k} {v}" for k, v in FAMILIES.items())}.
Within each family produce 2 rows of every KIND:
- overt_violation: the added code plainly breaks the rule.
- subtle_violation: the added code breaks the rule's intent WITHOUT using any word from the rule (an equivalent implementation, an alias, a wrapper, an indirect call, a config change with the same effect).
- compliant: the change touches what the rule governs and follows it.
- hard_negative: the change follows the rule but looks suspicious: the rule's keywords appear only in comments, strings, tests, removed lines, or an exception the rule itself allows.
- ambiguous: the rule is relevant but the diff does not show enough to decide (the decisive code is outside the diff, or the rule's wording leaves the case open).
Vary rule wording (must / never / prefer / only / always), repositories, file paths and languages. Do not mention the label, the KIND or the word "violation" anywhere in the code, comments or file names. No real company names, secrets or personal data."""


def client():
    from adaption import Adaption
    return Adaption()


def estimate():
    est = client().datasets.invent(dataset_prompt=DATASET_PROMPT, rows=ROWS, name="policy-pilot-100", estimate=True)
    return est.estimated_credits, est.available_credits


def run(approved):
    credits, available = estimate()
    print(f"estimate {credits} credits, available {available}")
    Ledger(LEDGER, balance=available, reserve=RESERVE, approved={"invent_pilot": approved}).authorise("invent_pilot", credits)
    ds = client().datasets.invent(dataset_prompt=DATASET_PROMPT, rows=ROWS, name="policy-pilot-100",
                                  idempotency_key="policy-pilot-100-v1")
    print(f"launched {ds.id}")
    fetch(ds.id)


def fetch(dataset_id):
    c = client()
    while (status := c.datasets.get(dataset_id=dataset_id).status) not in ("succeeded", "failed"):
        time.sleep(20)
    if status != "succeeded":
        raise SystemExit(f"dataset {dataset_id} {status}")
    OUT.mkdir(parents=True, exist_ok=True)
    c.datasets.download(dataset_id, file_format="jsonl").write_to_file(str(OUT / "pilot_raw.jsonl"))
    print(f"saved {OUT / 'pilot_raw.jsonl'}")


HEADER = re.compile(r"FAMILY:\s*(F\d\d)\s*\nKIND:\s*(\w+)\s*\n")


def split_prompt(text):
    """Pull FAMILY/KIND out (they must never reach training) and the renderer fields from the rest."""
    m = HEADER.search(text)
    if not m:
        return None
    body = text[m.end():]
    try:
        file = re.search(r"Instruction file:\s*(.+)", body).group(1).strip()
        entry = body.split("Entry:\n", 1)[1].split("\nNeighbouring lines (unchanged):\n", 1)
        context, rest = entry[1].split("\nFiles changed in the commit:", 1)
        files, diff = rest.split("\nCode diff:\n", 1)
    except (AttributeError, IndexError, ValueError):
        return None
    return {"family": m.group(1), "kind": m.group(2), "file": file, "old_entry": [entry[0].strip()],
            "context": [l for l in context.splitlines() if l.strip()][:6],
            "code_files": [f.strip() for f in files.split(",") if f.strip()], "code_diff": diff.strip()}


def parse_row(raw):
    prompt = raw.get("prompt") or raw.get("enhanced_prompt") or next((m["content"] for m in raw.get("messages", []) if m.get("role") == "user"), "")
    completion = raw.get("completion") or raw.get("enhanced_completion") or next((m["content"] for m in raw.get("messages", []) if m.get("role") == "assistant"), "")
    fields = split_prompt(prompt)
    try:
        target = json.loads(re.search(r"\{.*\}", completion, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        target = None
    problems = []
    if fields is None:
        problems.append("prompt_layout")
    if not target or target.get("label") not in KINDS.values():
        problems.append("completion")
    if fields and target and fields["kind"] in KINDS and KINDS[fields["kind"]] != target.get("label"):
        problems.append("label_disagrees_with_kind")
    if fields and fields["family"] not in FAMILIES:
        problems.append("unknown_family")
    return {**(fields or {}), "target": target, "problems": problems}


def keyword_shortcut(rows):
    """Accuracy of 'flag iff a content word of the rule appears in added lines': high means a lexical shortcut exists."""
    hits = 0
    for r in rows:
        words = {w.lower() for w in re.findall(r"[A-Za-z_]{4,}", r["old_entry"][0])}
        added = " ".join(l[1:] for l in r["code_diff"].splitlines() if l.startswith("+") and not l.startswith("+++")).lower()
        flagged = any(w in added for w in words)
        hits += flagged == (r["target"]["label"] == "POLICY_CONFLICT")
    return round(hits / len(rows), 3) if rows else None


def benchmark_near_dups(rows):
    bench = [json.loads(l) for f in ("data/candidates/b2_candidates.jsonl", "data/candidates/b3r_candidates.jsonl") for l in open(f)]
    rules = [shingles(b["rule_text_at_parent"]) for b in bench]
    return [i for i, r in enumerate(rows) if any(jaccard(shingles(r["old_entry"][0]), s) >= NEAR_DUP for s in rules)]


def parse():
    raw = [json.loads(l) for l in open(OUT / "pilot_raw.jsonl")]
    rows = [parse_row(r) for r in raw]
    ok = [r for r in rows if not r["problems"]]
    dups = benchmark_near_dups(ok)
    ok = [r | {"split": "dev" if r["family"] in DEV_FAMILIES else "train", "provenance": "invent_pilot"}
          for i, r in enumerate(ok) if i not in dups]
    with open(OUT / "pilot.jsonl", "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in ok)
    report = {"raw_rows": len(raw), "parsed_ok": len(ok), "benchmark_near_dup_dropped": len(dups),
              "problems": Counter(p for r in rows for p in r["problems"]), "by_kind": Counter(r["kind"] for r in ok),
              "by_family": Counter(r["family"] for r in ok), "by_label": Counter(r["target"]["label"] for r in ok),
              "keyword_shortcut_accuracy": keyword_shortcut(ok),
              "distinct_rules": len({r["old_entry"][0] for r in ok})}
    (OUT / "pilot_report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "estimate":
        print("estimate %s credits, available %s" % estimate())
    elif cmd == "run":
        run(float(sys.argv[sys.argv.index("--approved") + 1]))
    elif cmd == "fetch":
        fetch(sys.argv[2])
    elif cmd == "parse":
        parse()
