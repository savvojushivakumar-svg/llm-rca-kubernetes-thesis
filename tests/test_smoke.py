"""Plumbing tests using INVENTED data and a scripted fake LLM. They say nothing about real performance."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rca import run_experiment
from rca.agents import MAX_STEPS, BaselineAgent, TwoEvidenceAgent, parse_json
from rca.data import load_cases, load_labels
from rca.llm import LLMReply
from rca.report import build
from rca.scoring import grounded_sources, is_correct, summarize

CASES = Path(__file__).resolve().parents[1] / "data" / "sample_fake_cases.jsonl"
LABELS = load_labels(CASES)
MEM = load_cases(CASES, fault_types=["memory_exhaustion"])[0]


class Scripted:
    """Returns pre-written replies in order, like a model would."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def chat(self, messages):
        self.seen.append(messages)
        return LLMReply(self.replies.pop(0), 10, 0.1)


def j(**kw):
    return json.dumps(kw)


READ_STATUS = j(action="read", source="pod_status")
READ_METRICS = j(action="read", source="metrics")
GOOD = j(action="final", root_cause="memory_limit_too_low", evidence=[
    {"source": "pod_status", "quote": "reason oomkilled"},
    {"source": "metrics", "quote": "MEMORY NEAR LIMIT"}])
ONE = j(action="final", root_cause="memory_limit_too_low",
        evidence=[{"source": "pod_status", "quote": "OOMKilled"}])


def test_parse_json_inside_text():
    assert parse_json('Sure: {"action": "read", "source": "logs"} done')["source"] == "logs"
    assert parse_json("no json") is None


def test_loaders():
    assert [c.case_id for c in load_cases(CASES, fault_types=["memory_exhaustion"])] == ["FAKE-001"]
    assert "memory_limit_too_low" in LABELS


def test_correctness_and_grounding():
    assert is_correct("Memory limit too low", "memory_limit_too_low")
    ev = {"logs": "Error: DB_HOST is not set", "metrics": "x"}
    cited = [{"source": "logs", "quote": "db_host IS not  set"},
             {"source": "metrics", "quote": "invented text"},
             {"source": "nope", "quote": "x"}]
    assert grounded_sources(cited, ev) == {"logs"}


def test_baseline_accepts_one_quote():
    llm = Scripted([READ_STATUS, ONE])
    d = BaselineAgent(llm, LABELS).diagnose(MEM)
    assert d.root_cause == "memory_limit_too_low" and d.retries == 0 and d.tokens == 20


def test_two_evidence_accepts_two_real_sources():
    llm = Scripted([READ_STATUS, READ_METRICS, GOOD])
    d = TwoEvidenceAgent(llm, LABELS).diagnose(MEM)
    assert d.root_cause == "memory_limit_too_low" and not d.abstained and d.retries == 0


def test_two_evidence_retries_then_succeeds():
    llm = Scripted([READ_STATUS, ONE, READ_METRICS, GOOD])
    d = TwoEvidenceAgent(llm, LABELS).diagnose(MEM)
    assert d.retries == 1 and d.root_cause == "memory_limit_too_low" and not d.abstained


def test_two_evidence_abstains_when_rule_still_broken():
    llm = Scripted([READ_STATUS, ONE, ONE, ONE])
    d = TwoEvidenceAgent(llm, LABELS).diagnose(MEM)
    assert d.abstained and d.root_cause == "" and d.retries == 2
    assert d.candidate == "memory_limit_too_low"  # kept so we can count unnecessary abstentions


def test_fabricated_quote_is_rejected():
    fake = j(action="final", root_cause="memory_limit_too_low", evidence=[
        {"source": "pod_status", "quote": "OOMKilled"}, {"source": "metrics", "quote": "made up"}])
    llm = Scripted([READ_STATUS, fake, READ_METRICS, GOOD])
    d = TwoEvidenceAgent(llm, LABELS).diagnose(MEM)
    assert d.retries == 1 and not d.abstained


def test_invalid_label_is_sent_back():
    bad = j(action="final", root_cause="gremlins", evidence=[])
    llm = Scripted([READ_STATUS, bad, ONE])
    d = BaselineAgent(llm, LABELS).diagnose(MEM)
    assert d.retries == 1 and d.root_cause == "memory_limit_too_low"


def test_unreadable_reply_and_step_limit():
    llm = Scripted(["blah"] * MAX_STEPS)
    d = BaselineAgent(llm, LABELS).diagnose(MEM)
    assert d.abstained and d.steps == MAX_STEPS


def test_runner_resume_and_report(tmp_path):
    cfg = {"seed": 1, "fault_types": ["memory_exhaustion"], "cases_per_fault": 5, "repeats": 2,
           "agents": ["baseline"], "cases_file": str(CASES), "results_file": str(tmp_path / "r.jsonl")}
    run_experiment.run(cfg, Scripted([READ_STATUS, ONE] * 2))
    run_experiment.run(cfg, Scripted([]))  # everything already done: no model calls
    rows = [json.loads(x) for x in Path(cfg["results_file"]).read_text().splitlines()]
    assert len(rows) == 2 and all(r["correct"] and r["grounded_sources"] == 1 for r in rows)
    assert summarize(rows)[("baseline", "memory_exhaustion")] == 1.0
    assert build(rows)[0]["correct_but_under_2_grounded"] == 1.0


def test_llm_retries_on_rate_limit():
    import types
    from rca.llm import LLM

    class Limited(Exception):
        status_code = 429

    calls = {"n": 0}

    def create(**kw):
        calls["n"] += 1
        if calls["n"] < 3:
            raise Limited()
        msg = types.SimpleNamespace(content="ok")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)],
                                     usage=types.SimpleNamespace(total_tokens=7))

    llm = object.__new__(LLM)
    llm.model, llm.temperature, llm.max_tries, llm.wait_seconds = "m", 0.0, 6, 0
    llm.client = types.SimpleNamespace(chat=types.SimpleNamespace(
        completions=types.SimpleNamespace(create=create)))
    reply = llm.chat([{"role": "user", "content": "hi"}])
    assert reply.text == "ok" and reply.tokens == 7 and calls["n"] == 3


def test_several_reads_in_one_message_and_case_insensitive():
    llm = Scripted([READ_STATUS.replace("pod_status", "POD_STATUS") + READ_METRICS, GOOD])
    d = TwoEvidenceAgent(llm, LABELS).diagnose(MEM)
    assert d.sources_read == ["pod_status", "metrics"] and not d.abstained and d.steps == 2


def test_final_before_reading_is_ignored_for_both_agents():
    for A in (BaselineAgent, TwoEvidenceAgent):
        llm = Scripted([GOOD, READ_STATUS + READ_METRICS, GOOD])
        d = A(llm, LABELS).diagnose(MEM)
        assert d.sources_read == ["pod_status", "metrics"] and d.root_cause == "memory_limit_too_low"


def test_answer_without_any_read_is_sent_back():
    llm = Scripted([ONE, READ_STATUS, ONE])
    d = BaselineAgent(llm, LABELS).diagnose(MEM)
    assert d.retries == 1 and d.sources_read == ["pod_status"]


def test_no_significant_change_quote_does_not_count():
    ev = {"logs": "no significant change in any item", "metrics": "cpu up"}
    cited = [{"source": "logs", "quote": "no significant change in any item"},
             {"source": "metrics", "quote": "cpu up"}]
    assert grounded_sources(cited, ev) == {"metrics"}



def test_experiment2_agents_share_loop_and_ruleout_needs_alternative():
    from rca.agents import AGENTS, HINT_V2, RuleOutAgent
    assert set(AGENTS) >= {"baseline_v2", "two_evidence_v2", "two_evidence_ruleout"}
    assert HINT_V2 in AGENTS["baseline_v2"](Scripted([]), LABELS)._system(MEM)
    alt = next(x for x in LABELS if x != "memory_limit_too_low")
    good = j(action="final", root_cause="memory_limit_too_low", alternative=alt,
             why_not="no network errors", evidence=[{"source": "pod_status", "quote": "reason oomkilled"},
                                                    {"source": "metrics", "quote": "MEMORY NEAR LIMIT"}])
    llm = Scripted([READ_STATUS, READ_METRICS, GOOD, good])
    d = RuleOutAgent(llm, LABELS).diagnose(MEM)
    assert d.retries == 1 and not d.abstained  # missing alternative/why_not is sent back once
