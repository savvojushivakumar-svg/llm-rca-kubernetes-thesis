"""Tests the converter on tiny SYNTHETIC files shaped like RCAEval RE2 (not real data)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rca.convert_rcaeval import convert


def make_case(d, spike_col="checkoutservice_mem"):
    d.mkdir(parents=True)
    (d / "inject_time.txt").write_text("100")
    rows = ["time,adservice_mem,checkoutservice_mem"]
    for t in range(0, 200, 10):
        rows.append(f"{t},50,{300 if (t >= 100 and spike_col) else 100 + (t % 3)}")
    (d / "simple_metrics.csv").write_text("\n".join(rows))
    (d / "tracets_lat.csv").write_text("time,frontendservice_frontend\n" + "\n".join(f"{t},{5}" for t in range(0, 200, 10)))
    (d / "logts.csv").write_text("time,checkoutservice_1\n" + "\n".join(f"{t},{2 if t < 100 else 40}" for t in range(0, 200, 10)))
    (d / "cluster_info.json").write_text(json.dumps({"1": {"template": "order placed", "container": ["checkoutservice"]}}))


def test_convert(tmp_path):
    root = tmp_path / "RE2-OB"
    make_case(root / "checkoutservice_mem" / "1")
    make_case(root / "adservice_delay" / "1")
    (root / "notes.txt").parent.mkdir(exist_ok=True)
    out = tmp_path / "cases.jsonl"
    assert convert(str(root), str(out), faults=["mem"]) == 1
    row = json.loads(out.read_text().splitlines()[0])
    assert row["true_root_cause"] == "checkoutservice_memory_exhaustion"
    assert row["fault_type"] == "memory_exhaustion"
    ev = row["evidence"]
    assert set(ev) == {"metrics", "trace_latency", "log_activity"}
    assert ev["metrics"].splitlines()[1].startswith("checkoutservice_mem: before=")
    assert "order placed" in ev["log_activity"]
    assert "memory" not in json.dumps(ev).replace("checkoutservice_mem", "")  # label never leaks


def test_zero_baseline_is_bounded_and_noise_is_dropped(tmp_path):
    from rca.convert_rcaeval import _changes
    p = tmp_path / "x.csv"
    p.write_text("time,a,b\n" + "\n".join(f"{t},{0 if t < 100 else 5},{7}" for t in range(0, 200, 10)))
    rows = _changes(str(p), 100)
    assert [r[1] for r in rows] == ["a"]       # b never changes, so it is dropped
    assert rows[0][5] <= 20.0001               # zero baseline no longer explodes
