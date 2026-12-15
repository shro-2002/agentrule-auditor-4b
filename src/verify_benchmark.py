"""Public integrity check for the released benchmark (stdlib only).

The frozen benchmark (manifests/benchmark_v1.json, SHA-256 5edd523b...) was serialised one item per line as
json.dumps(item, sort_keys=True) + "\\n". The public release differs from it in two documented ways:
  * every row carries three added metadata fields: `license`, `source_repo` and `excerpt_withheld`;
  * for 33 rows whose source licence could not be verified at the excerpted commit, the source excerpts
    (`input`, `gold_rule_quote`, `gold_lines`) are withheld; id, labels, suite, pair and repository remain.

For every row with its excerpts present, this script removes the added fields, re-serialises the row the frozen way and
checks its hash against the manifest. For withheld rows it can check only the id and order: their labels are used in
the published metrics but cannot be verified against the freeze from public files.

Usage (from the repository root):  python3 src/verify_benchmark.py [release.jsonl] [manifest.json]
"""
import hashlib
import json
import sys
from pathlib import Path

RELEASE = Path("release/benchmark/agentrule_auditor_bench_v1.jsonl")
MANIFEST = Path("manifests/benchmark_v1.json")
ADDED_FIELDS = ("license", "source_repo", "excerpt_withheld")
WITHHELD_FIELDS = ("input", "gold_rule_quote", "gold_lines")
RELEASE_SHA256 = "9548347771afeee44ef0f8409b7eb6f965c5959d995ca89d6ce05cd233787091"
EXPECTED_WITHHELD = 33


def sha(data):
    return hashlib.sha256(data).hexdigest()


def frozen_line(row):
    """The frozen serialisation of a released row (exact for rows whose excerpts are present)."""
    return json.dumps({k: v for k, v in row.items() if k not in ADDED_FIELDS}, sort_keys=True) + "\n"


def frozen_rows(release=RELEASE):
    """Rows without the added fields. Withheld rows have no `input`."""
    return [json.loads(frozen_line(json.loads(line))) for line in open(release)]


def verify(release=RELEASE, manifest_path=MANIFEST):
    manifest = json.load(open(manifest_path))
    expected = manifest["item_sha256"]
    rows = [json.loads(line) for line in open(release)]
    problems = []
    if [r["id"] for r in rows] != list(expected):
        problems.append("item ids or order differ from the manifest")
    verified, withheld = 0, 0
    for r in rows:
        if any(k not in r for k in ADDED_FIELDS):
            problems.append(f"{r['id']}: missing an added metadata field")
            continue
        if r["excerpt_withheld"]:
            withheld += 1
            if any(k in r for k in WITHHELD_FIELDS) or r["license"] is not None:
                problems.append(f"{r['id']}: marked withheld but still carries an excerpt or a licence")
        elif expected.get(r["id"]) == sha(frozen_line(r).encode()):
            verified += 1
        else:
            problems.append(f"{r['id']}: content differs from the frozen item")
    if withheld != EXPECTED_WITHHELD:
        problems.append(f"{withheld} withheld rows, expected {EXPECTED_WITHHELD}")
    release_sha = sha(Path(release).read_bytes())
    if release_sha != RELEASE_SHA256:
        problems.append("release file hash changed")
    return {"items": len(rows), "content_verified": verified, "excerpts_withheld": withheld,
            "release_sha256": release_sha, "frozen_sha256_manifest": manifest["sha256"], "problems": problems}


def main(argv):
    out = verify(Path(argv[0]) if argv else RELEASE, Path(argv[1]) if len(argv) > 1 else MANIFEST)
    print(json.dumps(out, indent=1))
    raise SystemExit(1 if out["problems"] else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
