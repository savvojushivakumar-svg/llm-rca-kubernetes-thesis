import csv
import json

from rca.labeling_sheet import make, merge


def _rows():
    base = dict(case_id="c", repeat=0, truth="t", cited_evidence=[{"source": "metrics", "quote": "q"}], abstained=False)
    return [dict(base, agent="baseline", prediction="a"), dict(base, agent="two_evidence", prediction="b"),
            dict(base, agent="two_evidence", case_id="d", prediction="", abstained=True, cited_evidence=[])]


def test_sheet_hides_agent_and_merge_restores_labels(tmp_path):
    res, sheet, key, out = (tmp_path / n for n in ("r.jsonl", "s.csv", "k.json", "m.jsonl"))
    res.write_text("\n".join(json.dumps(r) for r in _rows()), encoding="utf-8")
    make(res, sheet, key)
    text = sheet.read_text(encoding="utf-8")
    assert "baseline" not in text and "two_evidence" not in text
    rows = list(csv.DictReader(open(sheet, encoding="utf-8")))
    assert len(rows) == 2  # abstention is not labelled
    for r in rows:
        r["support_label"] = "supported" if r["prediction"] == "a" else "unsupported"
    with open(sheet, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    merge(res, sheet, key, out)
    merged = {(r["agent"], r["case_id"]): r["support_label"] for r in map(json.loads, out.read_text().splitlines())}
    assert merged[("baseline", "c")] == "supported" and merged[("two_evidence", "c")] == "unsupported"
    assert merged[("two_evidence", "d")] is None
