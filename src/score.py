"""Score prediction files against frozen benchmark v1, with repo-clustered CIs against a reference system.

Usage (from model-repo/):  python3 src/score.py --ref s3 s2=preds_s2.jsonl s3=preds_s3.jsonl tuned=preds_t1.jsonl
                           add --gold owner to score against the owner's independent labels (no adjudication)
Each prediction line: {"id", "label", "repair", "parsed"}. A missing or unparsed prediction keeps whatever label the
parser produced (the pilot parser falls back to INSUFFICIENT_EVIDENCE), so every system is scored on every item.
"""
import json
import sys

from freeze import check, load_bench
from stats_clustered import balanced_accuracy, cluster_bootstrap_diff, permutation_p

LABELS = ["VALID", "STALE_FACT", "SUPERSEDED_DECISION", "POLICY_CONFLICT", "INSUFFICIENT_EVIDENCE"]
FALLBACK = {"label": "INSUFFICIENT_EVIDENCE", "repair": None, "parsed": False}


def score(bench, preds, gold_key="gold_label"):
    got = [preds.get(i["id"], FALLBACK) for i in bench]
    gold = [i[gold_key] for i in bench]
    pred = [p["label"] for p in got]
    recall = {}
    for label in LABELS:
        idx = [k for k, g in enumerate(gold) if g == label]
        if idx:
            recall[label] = round(sum(pred[k] == label for k in idx) / len(idx), 3)
    valid = [k for k, i in enumerate(bench) if i[gold_key] == "VALID" and i["suite"] in ("B3", "B3r")]
    conflict = [k for k, g in enumerate(gold) if g == "POLICY_CONFLICT"]
    return {"items": len(bench), "parse_rate": round(sum(p["parsed"] for p in got) / len(bench), 3),
            "balanced_accuracy": round(balanced_accuracy(gold, pred), 3), "recall": recall,
            "false_flag_rate": round(sum(pred[k] != "VALID" for k in valid) / len(valid), 3) if valid else None,
            # a rewrite: a real violation answered as stale/superseded with a proposed edit to the rule
            "rule_rewrites": sum(pred[k] in ("STALE_FACT", "SUPERSEDED_DECISION") and bool(got[k]["repair"]) for k in conflict)}


def compare(bench, preds_a, preds_b, gold_key="gold_label"):
    items = [{"repo": i["repo"], "pair_id": i["pair_id"], "gold": i[gold_key],
              "a": preds_a.get(i["id"], FALLBACK)["label"], "b": preds_b.get(i["id"], FALLBACK)["label"]} for i in bench]
    lo, delta, hi = cluster_bootstrap_diff(items, "a", "b")
    return {"delta": round(delta, 3), "ci95": [round(lo, 3), round(hi, 3)], "p_perm": round(permutation_p(items, "a", "b"), 4)}


def load_preds(path):
    return {r["id"]: r for r in map(json.loads, open(path))}


def main(argv):
    if check():
        raise SystemExit("benchmark v1 failed its hash check; refusing to score")
    ref = argv[argv.index("--ref") + 1] if "--ref" in argv else None
    gold_choice = argv[argv.index("--gold") + 1] if "--gold" in argv else "final"
    gold_key = {"final": "gold_label", "owner": "gold_label_owner"}[gold_choice]
    systems = dict(a.split("=", 1) for a in argv if "=" in a)
    bench = load_bench()
    preds = {name: load_preds(path) for name, path in systems.items()}
    print(f"gold: {gold_key}")
    print("| system | BA | parse | false flags (B3+B3r) | rewrites | Δ BA vs ref [95% CI] | p |\n|---|---|---|---|---|---|---|")
    for name, p in preds.items():
        s = score(bench, p, gold_key)
        cmp = compare(bench, p, preds[ref], gold_key) if ref and name != ref else None
        rel = f"{cmp['delta']:+.3f} [{cmp['ci95'][0]:+.3f}, {cmp['ci95'][1]:+.3f}] | {cmp['p_perm']}" if cmp else "— | —"
        print(f"| {name} | {s['balanced_accuracy']} | {s['parse_rate']} | {s['false_flag_rate']} | {s['rule_rewrites']} | {rel} |")


if __name__ == "__main__":
    main(sys.argv[1:])
