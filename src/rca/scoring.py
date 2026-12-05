"""Scoring helpers. Correctness is automatic; support is judged by hand using docs/rubric.md."""
from collections import defaultdict


def _norm(s):
    return " ".join(str(s).lower().replace("_", " ").split())


def is_correct(predicted, truth):
    return _norm(predicted) == _norm(truth)


def summarize(rows):
    """rows: dicts with agent, fault_type, correct. Returns {(agent, fault_type): accuracy}."""
    tot, ok = defaultdict(int), defaultdict(int)
    for r in rows:
        key = (r["agent"], r["fault_type"])
        tot[key] += 1
        ok[key] += int(r["correct"])
    return {k: ok[k] / tot[k] for k in tot}
