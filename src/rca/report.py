"""Print a summary table from results.jsonl.  Usage: python -m rca.report results/results.jsonl"""
import json
import sys
from collections import defaultdict
from pathlib import Path


def add_candidates(rows):
    """Older rows have no `candidate`; recover it from the saved model output (last final answer)."""
    from .agents import parse_all
    from .scoring import is_correct
    for r in rows:
        if r.get("abstained") and not r.get("candidate"):
            finals = [o for t in (r.get("raw") or "").split("\n---\n") for o in parse_all(t)
                      if o.get("action") == "final"]
            if finals:
                r["candidate"] = str(finals[-1].get("root_cause", "")).strip()
                r["candidate_correct"] = is_correct(r["candidate"], r["truth"])
    return rows


def build(rows, by_fault=True):
    g = defaultdict(list)
    for r in rows:
        g[(r["agent"], r["fault_type"] if by_fault else "ALL")].append(r)
    table = []
    for (agent, ft), rs in sorted(g.items()):
        n = len(rs)
        table.append({
            "agent": agent, "fault_type": ft, "runs": n,
            "accuracy": sum(r["correct"] for r in rs) / n,
            "abstained": sum(r["abstained"] for r in rs) / n,
            "abstained_but_candidate_correct": sum(bool(r["abstained"] and r.get("candidate_correct")) for r in rs) / n,
            "correct_but_under_2_grounded": sum(r["correct"] and r["grounded_sources"] < 2 for r in rs) / n,
            "mean_tokens": sum(r["tokens"] for r in rs) / n,
            "mean_seconds": sum(r["seconds"] for r in rs) / n,
        })
    return table


if __name__ == "__main__":
    rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines() if x.strip()]
    rows = add_candidates(rows)
    for t in build(rows, by_fault=False) + build(rows):
        print(" | ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in t.items()))
