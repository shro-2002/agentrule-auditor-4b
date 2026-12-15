"""Independent recomputation of benchmark metrics (no code shared with score.py or stats_clustered.py).

Inputs are public: the released benchmark (labels for all 232 items; excerpts withheld for 33) and the recorded
predictions in reports/predictions/. Everything except the post-guard rewrite count needs only ids and labels. Usage (from the repository root):
    PYTHONPATH=src python3 src/verify_metrics.py              # prints the results
    PYTHONPATH=src python3 src/verify_metrics.py --out FILE   # also writes them as JSON
The p-value is a permutation p-value, (extreme + 1) / (N_PERM + 1): with 10,000 permutations its smallest possible
value is about 0.0001, so a printed 0.0001 means "p <= 1e-4", not an exact probability.
"""
import json
import random
import sys
from collections import Counter, defaultdict

from guard import is_normative
from verify_benchmark import RELEASE, frozen_rows

PRED_DIR = "reports/predictions"
SYSTEMS = {"s2": f"{PRED_DIR}/preds_s2_4b_simple_prompt.jsonl", "s3": f"{PRED_DIR}/preds_s3_4b_best_prompt.jsonl",
           "s3u": f"{PRED_DIR}/preds_s3u_4b_training_format.jsonl",
           "s6_9b": f"{PRED_DIR}/preds_s6_9b_best_prompt.jsonl",
           "tuned": f"{PRED_DIR}/preds_t1_agentrule_auditor_4b.jsonl"}
N_BOOT = N_PERM = 10_000
REPAIR_LABELS = ("STALE_FACT", "SUPERSEDED_DECISION")


def macro_recall(pairs):
    tot, hit = Counter(), Counter()
    for g, p in pairs:
        tot[g] += 1
        hit[g] += g == p
    return sum(hit[g] / tot[g] for g in tot) / len(tot)


def main(argv):
    bench = frozen_rows(RELEASE)
    preds = {n: {r["id"]: r for r in map(json.loads, open(p))} for n, p in SYSTEMS.items()}
    lab = {n: [preds[n].get(b["id"], {"label": "INSUFFICIENT_EVIDENCE"})["label"] for b in bench] for n in SYSTEMS}
    gold = [b["gold_label"] for b in bench]
    out = {"items": len(bench), "repos": len({b["repo"] for b in bench}), "gold_counts": Counter(gold),
           "suite_counts": Counter(b["suite"] for b in bench), "missing_preds": {n: sum(b["id"] not in preds[n] for b in bench) for n in SYSTEMS}}
    for n in SYSTEMS:
        conf = defaultdict(Counter)
        for g, p in zip(gold, lab[n]):
            conf[g][p] += 1
        p = preds[n]
        valid = [k for k, b in enumerate(bench) if gold[k] == "VALID"]
        rewrites = [k for k, b in enumerate(bench) if gold[k] == "POLICY_CONFLICT" and lab[n][k] in REPAIR_LABELS
                    and p.get(b["id"], {}).get("repair_proposed")]
        out[n] = {"balanced_accuracy": round(macro_recall(zip(gold, lab[n])), 4),
                  "confusion": {g: dict(c) for g, c in conf.items()},
                  "recall": {g: f"{c[g]}/{sum(c.values())}" for g, c in conf.items()},
                  "false_flags_on_valid": f"{sum(lab[n][k] != 'VALID' for k in valid)}/{len(valid)}",
                  "rule_rewrites": len(rewrites),
                  # the guard reads the rule text, which is withheld for 33 rows: those rewrites are reported apart
                  "rule_rewrites_after_guard_public_rows": sum(not is_normative(" ".join(bench[k]["input"]["old_entry"]))
                                                               for k in rewrites if "input" in bench[k]),
                  "rule_rewrites_on_withheld_rows": sum("input" not in bench[k] for k in rewrites),
                  "parsed": sum(bool(p.get(b["id"], {}).get("parsed")) for b in bench)}
    repos = defaultdict(list)
    for k, b in enumerate(bench):
        repos[b["repo"]].append(k)
    clusters = list(repos.values())
    rng = random.Random(1)
    for ref in ("s3", "s3u"):
        def delta(idx, a="tuned", b=ref):
            return macro_recall((gold[k], lab[a][k]) for k in idx) - macro_recall((gold[k], lab[b][k]) for k in idx)
        boots = sorted(delta([k for c in rng.choices(clusters, k=len(clusters)) for k in c]) for _ in range(N_BOOT))
        obs, extreme = delta(range(len(bench))), 0
        for _ in range(N_PERM):
            a, b = list(lab["tuned"]), list(lab[ref])
            for c in clusters:
                if rng.random() < 0.5:
                    for k in c:
                        a[k], b[k] = b[k], a[k]
            extreme += abs(macro_recall(zip(gold, a)) - macro_recall(zip(gold, b))) >= abs(obs) - 1e-12
        out[f"tuned_vs_{ref}"] = {"delta": round(obs, 4), "ci95": [round(boots[249], 4), round(boots[9749], 4)],
                                  "p_perm": round((extreme + 1) / (N_PERM + 1), 4)}
    if "--out" in argv:
        json.dump(out, open(argv[argv.index("--out") + 1], "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in SYSTEMS}, indent=1))
    for n in SYSTEMS:
        s = out[n]
        print(n, s["balanced_accuracy"], s["recall"], "false flags", s["false_flags_on_valid"],
              "rewrites", s["rule_rewrites"], "after guard (public rows)", s["rule_rewrites_after_guard_public_rows"],
              "on withheld rows", s["rule_rewrites_on_withheld_rows"], "parsed", s["parsed"])


if __name__ == "__main__":
    main(sys.argv[1:])
