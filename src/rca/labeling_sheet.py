"""Make a BLIND sheet for manual support labels, so both agents are judged the same way.

Usage: python -m rca.labeling_sheet results.jsonl sheet.csv key.json
sheet.csv : shuffled rows WITHOUT the agent name; columns to fill: support_label, note
key.json  : maps row id -> (agent, case_id); keep it closed until all rows are labelled
Then:      python -m rca.labeling_sheet --merge results.jsonl sheet.csv key.json merged.jsonl
"""
import csv
import json
import random
import sys
from pathlib import Path

COLS = ["row_id", "truth", "prediction", "cited_evidence", "support_label", "note"]


def make(results, sheet, key, seed=7):
    rows = [json.loads(x) for x in Path(results).read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [r for r in rows if not r["abstained"]]  # abstentions have nothing to label
    random.Random(seed).shuffle(rows)
    keymap = {}
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for i, r in enumerate(rows, 1):
            keymap[str(i)] = [r["agent"], r["case_id"], r["repeat"]]
            cited = " || ".join(f'[{c["source"]}] {c["quote"]}' for c in r["cited_evidence"])
            w.writerow([i, r["truth"], r["prediction"], cited, "", ""])
    Path(key).write_text(json.dumps(keymap), encoding="utf-8")


def merge(results, sheet, key, out):
    keymap = json.loads(Path(key).read_text(encoding="utf-8"))
    labels = {}
    with open(sheet, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            labels[tuple(keymap[r["row_id"]])] = r["support_label"].strip() or None
    with open(out, "w", encoding="utf-8") as g:
        for x in Path(results).read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            r["support_label"] = labels.get((r["agent"], r["case_id"], r["repeat"]), r.get("support_label"))
            g.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    a = sys.argv[1:]
    merge(*a[1:5]) if a and a[0] == "--merge" else make(*a[:3])
