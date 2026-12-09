"""Run agents over cases and append one JSON line per run. Safe to stop and resume.

Usage: python -m rca.run_experiment --config config.json
"""
import argparse
import json
from pathlib import Path

from .agents import AGENTS
from .data import load_cases, load_labels
from .scoring import grounded_sources, grounding_level, is_correct


def run(config, llm, agent_names=None):
    cases = load_cases(config["cases_file"], config["fault_types"],
                       config["cases_per_fault"], config["seed"])
    labels = load_labels(config["cases_file"])
    out = Path(config["results_file"])
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["agent"], r["case_id"], r["repeat"]))
    with out.open("a", encoding="utf-8") as f:
        for name in agent_names or config["agents"]:
            agent = AGENTS[name](llm, labels)
            for case in cases:
                for rep in range(config["repeats"]):
                    if (name, case.case_id, rep) in done:
                        continue
                    d = agent.diagnose(case)
                    n_ok = len(grounded_sources(d.cited_evidence, case.evidence))
                    f.write(json.dumps({
                        "agent": name, "case_id": case.case_id, "repeat": rep,
                        "fault_type": case.fault_type, "truth": case.true_root_cause,
                        "prediction": d.root_cause, "cited_evidence": d.cited_evidence,
                        "correct": is_correct(d.root_cause, case.true_root_cause),
                        "abstained": d.abstained, "candidate": d.candidate,
                        "candidate_correct": bool(d.candidate) and is_correct(d.candidate, case.true_root_cause), "sources_read": d.sources_read, "steps": d.steps, "retries": d.retries,
                        "grounded_sources": n_ok, "grounding": grounding_level(n_ok),
                        "tokens": d.tokens, "seconds": d.seconds, "raw": d.raw,
                        "support_label": None,  # fill by hand with docs/rubric.md
                    }) + "\n")
                    f.flush()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--agent", action="append", help="run only this agent (repeatable)")
    a = ap.parse_args()
    from .llm import LLM
    run(json.loads(Path(a.config).read_text()), LLM(), a.agent)
