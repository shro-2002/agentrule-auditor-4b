"""Agreement between the owner and the sealed blind rater, then the adjudication sheet.

Usage (from model-repo/, only after the owner has finished pairs_A and random):  python3 src/agreement.py
Prints aggregate kappa only. Disagreements go to labelling/adjudication.csv as rater A / rater B in random
order, with no hint of which rater is the model.
"""
import csv
import json
import random
from collections import Counter

from freeze import GOLD, SHEETS, load_gold, read_csv

SEALED = "reports/kaggle/second_label/sealed/second_labels_9b.jsonl"
MUST = ("pairs_A", "random")
SEED = 20261208


def kappa(a, b):
    n = len(a)
    if n == 0:
        return float("nan")
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def flag(label):
    return "VALID" if label == "VALID" else "FLAG"


def agreement(gold, rater):
    """gold: id -> label. rater: id -> {label, parsed}. Unparsed rater outputs are excluded and counted."""
    ids = sorted(i for i in gold if i in rater and rater[i]["parsed"])
    a, b = [gold[i] for i in ids], [rater[i]["label"] for i in ids]
    return {"items": len(ids), "rater_unparsed": sum(1 for i in gold if i in rater and not rater[i]["parsed"]),
            "kappa_exact": round(kappa(a, b), 3), "kappa_flag_vs_valid": round(kappa([flag(x) for x in a], [flag(x) for x in b]), 3),
            "raw_agreement": round(sum(x == y for x, y in zip(a, b)) / len(ids), 3) if ids else None}


def adjudication_rows(gold, rater, seed=SEED):
    rng, rows = random.Random(seed), []
    for i in sorted(gold):
        if i in rater and rater[i]["parsed"] and rater[i]["label"] != gold[i]:
            pair = [gold[i], rater[i]["label"]]
            rng.shuffle(pair)
            rows.append({"item_id": i, "rater_A": pair[0], "rater_B": pair[1], "final_label": ""})
    return rows


def adjudication_summary(owner, rater, rows):
    """How adjudication moved gold: kept the owner's label, moved to the blind rater's, or chose a third label."""
    out = {"kept_owner": 0, "moved_to_rater": 0, "other": 0, "blank": 0}
    for r in rows:
        final = r["final_label"]
        if not final:
            out["blank"] += 1
        elif final == owner[r["item_id"]]:
            out["kept_owner"] += 1
        elif final == rater[r["item_id"]]["label"]:
            out["moved_to_rater"] += 1
        else:
            out["other"] += 1
    return out


def main():
    missing = [s for s in MUST if any(not any(v.strip() for k, v in r.items() if k != "item_id")
                                      for r in read_csv(GOLD / f"{s}.csv"))]
    if missing:
        raise SystemExit(f"Refusing to open the sealed labels: {', '.join(missing)} not finished.")
    gold = {i: g.get("owner_label", g["label"]) for i, g in load_gold().items()}
    rater = {r["id"]: r for r in map(json.loads, open(SEALED))}
    done = read_csv(GOLD / "adjudication.csv")
    if done and any(r["final_label"] for r in done):
        print(json.dumps({"agreement_owner_vs_rater": agreement(gold, rater),
                          "adjudication": adjudication_summary(gold, rater, done)}, indent=1))
        return
    print(json.dumps(agreement(gold, rater), indent=1))
    rows = adjudication_rows(gold, rater)
    with open(GOLD / "adjudication.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["item_id", "rater_A", "rater_B", "final_label"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} disagreements -> {SHEETS}/adjudication.csv (fill final_label, then run src/freeze.py)")


if __name__ == "__main__":
    main()
