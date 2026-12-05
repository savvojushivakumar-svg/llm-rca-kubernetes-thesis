"""The two agents compared in the thesis.

Both are the SAME loop with the SAME model and prompt skeleton. They differ in one rule:
  - BaselineAgent: asked to cite evidence, but nothing is enforced.
  - TwoEvidenceAgent: the code rejects a final answer unless it cites quotes that really
    appear in at least two different evidence sources. One retry is allowed; if the rule
    is still broken the agent ABSTAINS (empty root cause) instead of guessing.
Evidence is recorded (snapshot) data. The agent sees a source only by asking for it.
"""
import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .data import Case
from .scoring import grounded_sources

MAX_STEPS = 6
MAX_CHARS = 4000

BASE_PROMPT = """You are a Kubernetes site-reliability engineer diagnosing one incident.
You can only see evidence by requesting it. Reply with ONE JSON object and nothing else.
To read evidence: {"action": "read", "source": "<source name>"}
To finish: {"action": "final", "root_cause": "<one label>", "evidence": [{"source": "<source name>", "quote": "<exact text copied from that source>"}]}
Allowed root_cause labels: <<LABELS>>
Available sources: <<SOURCES>>
"""

BASELINE_RULE = "Cite the evidence you relied on."
TWO_EVIDENCE_RULE = ("Rule: you must read at least two different sources and cite at least two quotes, "
                     "from two different sources, each copied exactly and each supporting your conclusion. "
                     "If you cannot, keep reading.")


@dataclass
class Diagnosis:
    root_cause: str                                     # label chosen; "" means abstained / no answer
    cited_evidence: list = field(default_factory=list)  # [{"source":..., "quote":...}]
    raw: str = ""                                       # all model output, kept for manual review
    tokens: int = 0
    seconds: float = 0.0
    steps: int = 0
    retries: int = 0
    abstained: bool = False


def parse_json(text):
    """Return the first JSON object found in text, or None."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = dec.raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _clean_evidence(raw):
    out = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and "source" in item and "quote" in item:
            out.append({"source": str(item["source"]), "quote": str(item["quote"])})
    return out


class Agent(ABC):
    name = "agent"

    def __init__(self, llm, labels=None):
        self.llm = llm
        self.labels = list(labels or [])

    @abstractmethod
    def diagnose(self, case: Case) -> Diagnosis:
        ...


class _LoopAgent(Agent):
    rule = ""

    def _system(self, case):
        text = BASE_PROMPT.replace("<<LABELS>>", ", ".join(self.labels) or "(free text)")
        text = text.replace("<<SOURCES>>", ", ".join(sorted(case.evidence)))
        return text + self.rule

    def _check_final(self, obj, case):
        """Return a message describing what is wrong with the final answer, or None."""
        label = str(obj.get("root_cause", "")).strip()
        if self.labels and label not in self.labels:
            return "root_cause must be exactly one of: " + ", ".join(self.labels)
        return None

    def diagnose(self, case: Case) -> Diagnosis:
        symptom = case.symptom or "A service is degraded. Find the root cause."
        messages = [{"role": "system", "content": self._system(case)},
                    {"role": "user", "content": "Incident: " + symptom}]
        tokens, seconds, retries, raws = 0, 0.0, 0, []
        for step in range(1, MAX_STEPS + 1):
            reply = self.llm.chat(messages)
            tokens += reply.tokens
            seconds += reply.seconds
            raws.append(reply.text)
            messages.append({"role": "assistant", "content": reply.text})
            obj = parse_json(reply.text)
            if obj is None:
                messages.append({"role": "user", "content": "Reply with one JSON object only."})
                continue
            if obj.get("action") == "read":
                src = obj.get("source")
                if src in case.evidence:
                    body = f"[{src}]\n{str(case.evidence[src])[:MAX_CHARS]}"
                else:
                    body = "Unknown source. Available: " + ", ".join(sorted(case.evidence))
                messages.append({"role": "user", "content": body})
                continue
            if obj.get("action") == "final":
                problem = self._check_final(obj, case)
                if problem and retries < 1:
                    retries += 1
                    messages.append({"role": "user", "content": problem})
                    continue
                return self._finish(obj, problem, raws, tokens, seconds, step, retries)
        return Diagnosis("", [], "\n---\n".join(raws), tokens, seconds, MAX_STEPS, retries, abstained=True)

    def _finish(self, obj, problem, raws, tokens, seconds, step, retries):
        return Diagnosis(str(obj.get("root_cause", "")).strip(), _clean_evidence(obj.get("evidence")),
                         "\n---\n".join(raws), tokens, seconds, step, retries)


class BaselineAgent(_LoopAgent):
    name = "baseline"
    rule = BASELINE_RULE


class TwoEvidenceAgent(_LoopAgent):
    name = "two_evidence"
    rule = TWO_EVIDENCE_RULE

    def _check_final(self, obj, case):
        problem = super()._check_final(obj, case)
        if problem:
            return problem
        n = len(grounded_sources(_clean_evidence(obj.get("evidence")), case.evidence))
        if n < 2:
            return ("Rejected: cite exact quotes from at least two different sources "
                    f"(only {n} valid). Read more evidence or fix your quotes.")
        return None

    def _finish(self, obj, problem, raws, tokens, seconds, step, retries):
        if problem:  # rule still broken after the retry: abstain rather than guess
            return Diagnosis("", _clean_evidence(obj.get("evidence")), "\n---\n".join(raws),
                             tokens, seconds, step, retries, abstained=True)
        return super()._finish(obj, problem, raws, tokens, seconds, step, retries)


AGENTS = {"baseline": BaselineAgent, "two_evidence": TwoEvidenceAgent}
