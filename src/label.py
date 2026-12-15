"""Label one owner sheet item by item, saving after every item.

Usage (from model-repo/):  python3 src/label.py pairs_A        # then random, then pairs_B
                           python3 src/label.py random --redo R-1a2b3c
Rerun to resume: filled rows are skipped. At any prompt: q = save and quit, k = skip this item.
Reads only the item pages and the CSV. It never reads model outputs.
"""
import csv
import os
import sys
from pathlib import Path

SHEETS = Path("labelling")
YNU = {"y": "yes", "n": "no", "u": "unclear"}
LABELS = {"v": "VALID", "s": "STALE_FACT", "d": "SUPERSEDED_DECISION", "p": "POLICY_CONFLICT",
          "i": "INSUFFICIENT_EVIDENCE"}


class Quit(Exception):
    pass


class Skip(Exception):
    pass


def collect(kind, clause, ask):
    """Ask only the questions this item needs. `ask(prompt)` returns the raw reply."""
    def choose(prompt, choices):
        while True:
            reply = ask(f"{prompt} [{'/'.join(choices)}] ").strip().lower()
            if reply == "q":
                raise Quit
            if reply == "k":
                raise Skip
            if reply in choices:
                return choices[reply]

    def evidence():
        quote = ask("  decisive rule words (Enter = whole clause): ").strip() or clause
        lines = ask("  decisive diff line(s), e.g. 'src/a.py: print(x)': ").strip()
        return {"gold_rule_quote": quote, "gold_lines": lines}

    out = {}
    if kind == "pairs":
        out["before_breaks_rule"] = choose("before_breaks_rule: did the '-' code break the rule?", YNU)
        if out["before_breaks_rule"] == "yes":
            out["after_complies"] = choose("after_complies: does the '+' code comply?", YNU)
            out.update(evidence())
    else:
        out["in_scope"] = choose("in_scope: does the rule apply to this change at all?", YNU)
        if out["in_scope"] == "no":
            out["label"] = "VALID"
        elif out["in_scope"] == "yes":
            out["label"] = choose("label: v=VALID s=STALE_FACT d=SUPERSEDED p=POLICY_CONFLICT i=INSUFFICIENT", LABELS)
            if out["label"] != "VALID":
                out.update(evidence())
    out["opened_link"] = "yes" if ask("opened the GitHub link? [y/Enter=no] ").strip().lower() == "y" else "no"
    out["notes"] = ask("notes (Enter = none): ").strip()
    return out


def save(path, header, rows):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def is_filled(row):
    return any(v.strip() for k, v in row.items() if k != "item_id")


def main(argv):
    sheet = argv[0]
    redo = argv[argv.index("--redo") + 1] if "--redo" in argv else None
    path = SHEETS / f"{sheet}.csv"
    rows = list(csv.DictReader(open(path)))
    header = list(rows[0])
    kind = "pairs" if sheet.startswith("pairs") else "random"
    todo = [r for r in rows if r["item_id"] == redo] if redo else [r for r in rows if not is_filled(r)]
    done = len(rows) - len([r for r in rows if not is_filled(r)])
    for n, row in enumerate(todo, 1):
        page = (SHEETS / sheet / f"{row['item_id']}.md").read_text()
        clause = page.split("## Rule clause\n\n> ", 1)[1].split("\n", 1)[0]
        print("\n" * 3 + page.split("## Questions")[0])
        print(f"--- {sheet}: item {done + n} of {len(rows)} ---")
        try:
            answers = collect(kind, clause, input)
        except Skip:
            continue
        except (Quit, EOFError, KeyboardInterrupt):
            break
        row.update({k: "" for k in header if k != "item_id"}, **answers)
        save(path, header, rows)
    left = sum(1 for r in rows if not is_filled(r))
    print(f"\nSaved. {sheet}: {len(rows) - left} of {len(rows)} labelled.")


if __name__ == "__main__":
    main(sys.argv[1:])
