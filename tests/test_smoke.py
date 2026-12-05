"""Plumbing tests using INVENTED data and a dummy agent. They say nothing about real performance."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rca import run_experiment
from rca.agents import AGENTS, Agent, Diagnosis
from rca.data import load_cases
from rca.scoring import is_correct, summarize

CASES = Path(__file__).resolve().parents[1] / "data" / "sample_fake_cases.jsonl"


class AlwaysMemory(Agent):
    name = "always_memory"

    def diagnose(self, case):
        return Diagnosis(root_cause="memory_limit_too_low", tokens=1)


def test_load_and_filter():
    cs = load_cases(CASES, fault_types=["memory_exhaustion"])
    assert [c.case_id for c in cs] == ["FAKE-001"]


def test_correctness_ignores_case_and_underscores():
    assert is_correct("Memory limit too low", "memory_limit_too_low")
    assert not is_correct("missing_env_variable", "memory_limit_too_low")


def test_runner_resumes(tmp_path, monkeypatch):
    monkeypatch.setitem(AGENTS, "always_memory", AlwaysMemory)
    cfg = {"seed": 1, "fault_types": ["memory_exhaustion", "misconfiguration"],
           "cases_per_fault": 5, "repeats": 2, "agents": ["always_memory"],
           "cases_file": str(CASES), "results_file": str(tmp_path / "r.jsonl")}
    run_experiment.run(cfg, llm=None)
    run_experiment.run(cfg, llm=None)  # second call must not duplicate
    rows = [json.loads(x) for x in Path(cfg["results_file"]).read_text().splitlines()]
    assert len(rows) == 4
    acc = summarize(rows)
    assert acc[("always_memory", "memory_exhaustion")] == 1.0
    assert acc[("always_memory", "misconfiguration")] == 0.0
