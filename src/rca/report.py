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


def support_table(rows):
    """Per agent, over answered runs (abstentions have no label): share of each support label."""
    g = defaultdict(list)
    for r in rows:
        if not r["abstained"]:
            g[r["agent"]].append(r)
    out = []
    for agent, rs in sorted(g.items()):
        lab = [r for r in rs if r.get("support_label")]
        n = len(lab)
        if not n:
            continue
        sup = [r for r in lab if r["support_label"] == "supported"]
        out.append({
            "agent": agent, "labelled": n,
            "supported": sum(r["support_label"] == "supported" for r in lab) / n,
            "partially_supported": sum(r["support_label"] == "partially_supported" for r in lab) / n,
            "unsupported": sum(r["support_label"] == "unsupported" for r in lab) / n,
            "wrong_but_supported": sum((not r["correct"]) and r["support_label"] == "supported" for r in lab) / n,
            "supported_with_1_source": sum(r["grounded_sources"] < 2 for r in sup) / max(len(sup), 1),
        })
    return out


def paired_accuracy(rows, a="baseline", b="two_evidence"):
    """Same cases, two agents: discordant pairs and the exact two-sided sign test (McNemar, exact)."""
    from math import comb
    ra = {r["case_id"]: r["correct"] for r in rows if r["agent"] == a}
    rb = {r["case_id"]: r["correct"] for r in rows if r["agent"] == b}
    ids = sorted(set(ra) & set(rb))
    only_a = sum(ra[i] and not rb[i] for i in ids)
    only_b = sum(rb[i] and not ra[i] for i in ids)
    n = only_a + only_b
    p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(0, min(only_a, only_b) + 1)) / 2 ** n)
    return {"pairs": len(ids), f"only_{a}_correct": only_a, f"only_{b}_correct": only_b, "exact_p": round(p, 3)}


if __name__ == "__main__":
    rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines() if x.strip()]
    rows = add_candidates(rows)
    print(paired_accuracy(rows))
    for t in support_table(rows):
        print(" | ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in t.items()))
    for t in build(rows, by_fault=False) + build(rows):
        print(" | ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in t.items()))
