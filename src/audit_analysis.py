"""Analyse the owner's blinded 40-item audit. Never modifies the frozen gold.
Reports, separately: human vs Codex gold, human vs the 9B rater, and each system's accuracy against human labels,
with Wilson 95% intervals (agreement) and a 10,000-sample item bootstrap (accuracy).
Usage: python3 src/audit_analysis.py  -> reports/human_audit.json"""
import csv
import json
import math
import random
from collections import Counter

PRED = {"s3": "reports/kaggle/baselines/sealed/preds_s3_4b.jsonl", "tuned": "reports/kaggle/tuned_eval/sealed/preds_t1_bench.jsonl",
        "s6_9b": "reports/kaggle/second_label/sealed/second_labels_9b.jsonl"}


def wilson(k, n, z=1.959964):
    if n == 0:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def agree(a, b):
    k = sum(x == y for x, y in zip(a, b))
    return {"n": len(a), "agree": k, "rate": round(k / len(a), 3), "ci95": wilson(k, len(a)), "kappa": kappa(a, b)}


def main():
    key = json.load(open("reports/audit_key.json"))
    human = {r["item_id"]: r["label"] for r in csv.DictReader(open("labelling/audit.csv")) if r["label"].strip()}
    bench = {b["id"]: b for b in map(json.loads, open("data/benchmark_v1/b_real.jsonl"))}
    ids = [a for a in sorted(human)]
    if not ids:
        raise SystemExit("audit.csv has no labels yet")
    h = [human[a] for a in ids]
    codex = [bench[key[a]]["gold_label"] for a in ids]
    flag = lambda xs: ["VALID" if x == "VALID" else "FLAG" for x in xs]  # noqa: E731
    out = {"audited": len(ids), "unclear_or_blank": 40 - len(ids), "human_labels": Counter(h),
           "human_vs_codex": agree(h, codex), "human_vs_codex_flag": agree(flag(h), flag(codex))}
    preds = {n: {r["id"]: r["label"] for r in map(json.loads, open(p))} for n, p in PRED.items()}
    nine = [preds["s6_9b"].get(key[a], "INSUFFICIENT_EVIDENCE") for a in ids]
    out["human_vs_9b_rater"] = agree(h, nine)
    rng = random.Random(7)
    for n in ("s3", "tuned"):
        p = [preds[n].get(key[a], "INSUFFICIENT_EVIDENCE") for a in ids]
        acc = sum(x == y for x, y in zip(h, p)) / len(ids)
        boots = sorted(sum(h[i] == p[i] for i in s) / len(s) for s in ([rng.randrange(len(ids)) for _ in ids] for _ in range(10_000)))
        out[f"{n}_accuracy_vs_human"] = {"accuracy": round(acc, 3), "ci95": [round(boots[249], 3), round(boots[9749], 3)]}
    json.dump(out, open("reports/human_audit.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
