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


def test_support_table_and_paired_test():
    from rca.report import paired_accuracy, support_table
    def r(agent, case, correct, lab, g=2):
        return dict(agent=agent, case_id=case, correct=correct, abstained=False, support_label=lab, grounded_sources=g)
    rows = [r("baseline", "c1", True, "supported", 1), r("two_evidence", "c1", True, "supported"),
            r("baseline", "c2", True, "unsupported"), r("two_evidence", "c2", False, "supported")]
    st = {x["agent"]: x for x in support_table(rows)}
    assert st["baseline"]["supported_with_1_source"] == 1.0 and st["two_evidence"]["wrong_but_supported"] == 0.5
    pa = paired_accuracy(rows)
    assert pa["pairs"] == 2 and pa["only_baseline_correct"] == 1 and pa["only_two_evidence_correct"] == 0
