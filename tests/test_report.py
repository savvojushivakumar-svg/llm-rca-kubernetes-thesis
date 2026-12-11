import json

from rca.report import add_candidates, build


def _row(**kw):
    base = dict(agent="two_evidence", fault_type="f", truth="a_cpu", prediction="", correct=False, abstained=True,
                grounded_sources=1, tokens=10, seconds=1.0, raw="")
    base.update(kw)
    return base


def test_candidate_recovered_from_raw_and_counted():
    fin = json.dumps({"action": "final", "root_cause": "a_cpu", "evidence": []})
    rows = add_candidates([_row(raw="x\n---\n" + fin), _row(raw="nothing")])
    assert rows[0]["candidate"] == "a_cpu" and rows[0]["candidate_correct"] is True
    t = build(rows, by_fault=False)[0]
    assert t["fault_type"] == "ALL" and t["abstained_but_candidate_correct"] == 0.5
