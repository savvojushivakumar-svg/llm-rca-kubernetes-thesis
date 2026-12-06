"""Scoring helpers.

Correctness is automatic. Grounding is an automatic CHECK THAT QUOTES EXIST in the
evidence; it does not prove the quote supports the label. Support is finally judged
by hand with docs/rubric.md.
"""
from collections import defaultdict


def _norm(s):
    return " ".join(str(s).lower().replace("_", " ").split())


def _squash(s):
    return " ".join(str(s).lower().split())


def is_correct(predicted, truth):
    return _norm(predicted) == _norm(truth)


def grounded_sources(cited, evidence):
    """Sources whose cited quote really appears (case/whitespace-insensitive) in that source."""
    ok = set()
    for item in cited or []:
        if not isinstance(item, dict):
            continue
        src, quote = item.get("source"), _squash(item.get("quote", ""))
        if "no significant change" in quote:  # an empty source is not evidence of a cause
            continue
        if src in evidence and quote and quote in _squash(evidence[src]):
            ok.add(src)
    return ok


def grounding_level(n):
    return "grounded_2plus" if n >= 2 else "grounded_1" if n == 1 else "ungrounded"


def summarize(rows):
    """rows: dicts with agent, fault_type, correct. Returns {(agent, fault_type): accuracy}."""
    tot, ok = defaultdict(int), defaultdict(int)
    for r in rows:
        key = (r["agent"], r["fault_type"])
        tot[key] += 1
        ok[key] += int(r["correct"])
    return {k: ok[k] / tot[k] for k in tot}
