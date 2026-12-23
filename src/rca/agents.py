"""The two agents compared in the thesis.

Both are the SAME loop with the SAME model and prompt skeleton. Shared protocol for both:
the agent must read at least one evidence source before concluding, and its final label
must come from the allowed list. They differ in one rule:
  - BaselineAgent: asked to cite evidence, but nothing about the evidence is enforced.
  - TwoEvidenceAgent: the code rejects a final answer unless it cites quotes that really
    appear in at least two different, informative evidence sources. Up to MAX_RETRIES
    rejections are allowed; if the rule is still broken the agent ABSTAINS instead of guessing.
Evidence is recorded (snapshot) data. The agent sees a source only by asking for it.
"""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .data import Case
from .scoring import grounded_sources

MAX_STEPS = 12
MAX_RETRIES = 2
MAX_CHARS = 4000

BASE_PROMPT = """You are a Kubernetes site-reliability engineer diagnosing one incident.
You can only see evidence by requesting it. Reply with ONE JSON object and nothing else.
To read evidence: {"action": "read", "source": "<source name>"}
To finish: {"action": "final", "root_cause": "<one label>", "evidence": [{"source": "<source name>", "quote": "<exact text copied from that source>"}]}
You must read evidence before you finish. Never invent evidence.
Allowed root_cause labels: <<LABELS>>
Available sources: <<SOURCES>>
"""

# Experiment 2 only. General SRE knowledge about side effects; written after the error analysis of
# Experiment 1, so Experiment 2 is exploratory (see README).
HINT_V2 = """
Diagnosis guidance: a resource fault shows up in that resource's own metric, but side effects mislead.
CPU often rises as a side effect of memory pressure (garbage collection, swapping), while memory rarely
grows as a side effect of CPU load. So if a service's memory grew several-fold, prefer memory_exhaustion
even when its CPU also rose. Use cpu_exhaustion when CPU rose and memory did not grow notably. Use
network_latency only when latency rose while that service's own cpu and mem did not. Latency, errors and
slow traces are usually symptoms, not causes. Before you finish, compare the cpu, mem and latency changes of
the service you blame."""
RULEOUT_RULE = (' Also add to your final answer: "alternative": "<the most plausible other label>" and '
                '"why_not": "<one sentence, citing a quote or number, on why the evidence rules it out>".')

BASELINE_RULE = "Cite the evidence you relied on."
TWO_EVIDENCE_RULE = ("Rule: cite at least two quotes from two DIFFERENT sources, each copied exactly from "
                     "that source and each supporting your conclusion. Two lines from the same source count "
                     "as one. A line saying there is no significant change does not count. If you cannot, "
                     "keep reading other sources.")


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
    sources_read: list = field(default_factory=list)
    candidate: str = ""                                 # answer the agent wanted to give before the rule made it abstain


def parse_all(text):
    """Return every JSON object found in text, in order."""
    dec = json.JSONDecoder()
    out, i, text = [], 0, text or ""
    while True:
        j = text.find("{", i)
        if j < 0:
            return out
        try:
            obj, end = dec.raw_decode(text, j)
        except ValueError:
            i = j + 1
            continue
        if isinstance(obj, dict):
            out.append(obj)
        i = end


def parse_json(text):
    """Return the first JSON object found in text, or None."""
    objs = parse_all(text)
    return objs[0] if objs else None


def _clean_evidence(raw):
    out = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and "source" in item and "quote" in item:
            out.append({"source": str(item["source"]).strip().lower(), "quote": str(item["quote"])})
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
    prompt = BASE_PROMPT

    def _system(self, case):
        text = self.prompt.replace("<<LABELS>>", ", ".join(self.labels) or "(free text)")
        text = text.replace("<<SOURCES>>", ", ".join(sorted(case.evidence)))
        return text + self.rule

    def _check_final(self, obj, case, opened):
        """Return a message describing what is wrong with the final answer, or None."""
        if not opened:
            return "You have not read any evidence yet. Read at least one source before finishing."
        label = str(obj.get("root_cause", "")).strip()
        if self.labels and label not in self.labels:
            return "root_cause must be exactly one of: " + ", ".join(self.labels)
        return None

    @staticmethod
    def _source(name, case):
        names = {k.lower(): k for k in case.evidence}
        return names.get(str(name).strip().lower())

    def diagnose(self, case: Case) -> Diagnosis:
        symptom = case.symptom or "A service is degraded. Find the root cause."
        messages = [{"role": "system", "content": self._system(case)},
                    {"role": "user", "content": "Incident: " + symptom}]
        tokens, seconds, retries, raws, opened = 0, 0.0, 0, [], []
        for step in range(1, MAX_STEPS + 1):
            reply = self.llm.chat(messages)
            tokens += reply.tokens
            seconds += reply.seconds
            raws.append(reply.text)
            messages.append({"role": "assistant", "content": reply.text or "(empty)"})
            objs = parse_all(reply.text)
            if not objs:
                messages.append({"role": "user", "content": "Reply with one JSON object only."})
                continue
            reads = [o for o in objs if o.get("action") == "read"]
            finals = [o for o in objs if o.get("action") == "final"]
            if reads:  # a message may ask for several sources at once
                parts = []
                for o in reads:
                    src = self._source(o.get("source"), case)
                    if src is None:
                        parts.append("Unknown source. Available: " + ", ".join(sorted(case.evidence)))
                    elif src in opened:
                        parts.append(f"[{src}] was already shown above.")
                    else:
                        opened.append(src)
                        parts.append(f"[{src}]\n{str(case.evidence[src])[:MAX_CHARS]}")
                if finals:
                    parts.append("Your final answer was ignored because you had not seen this evidence "
                                 "yet. Answer after reading it.")
                messages.append({"role": "user", "content": "\n\n".join(parts)})
                continue
            if finals:
                obj = finals[0]
                problem = self._check_final(obj, case, opened)
                if problem and retries < MAX_RETRIES:
                    retries += 1
                    messages.append({"role": "user", "content": problem})
                    continue
                return self._finish(obj, problem, raws, tokens, seconds, step, retries, opened)
            messages.append({"role": "user", "content": "Reply with a read or final action."})
        return Diagnosis("", [], "\n---\n".join(raws), tokens, seconds, MAX_STEPS, retries,
                         abstained=True, sources_read=opened)

    def _finish(self, obj, problem, raws, tokens, seconds, step, retries, opened):
        return Diagnosis(str(obj.get("root_cause", "")).strip(), _clean_evidence(obj.get("evidence")),
                         "\n---\n".join(raws), tokens, seconds, step, retries, sources_read=opened)


class BaselineAgent(_LoopAgent):
    name = "baseline"
    rule = BASELINE_RULE


class TwoEvidenceAgent(_LoopAgent):
    name = "two_evidence"
    rule = TWO_EVIDENCE_RULE

    def _check_final(self, obj, case, opened):
        problem = super()._check_final(obj, case, opened)
        if problem:
            return problem
        n = len(grounded_sources(_clean_evidence(obj.get("evidence")), case.evidence))
        if n < 2:
            return ("Rejected: cite exact quotes from at least two DIFFERENT sources, each showing a real "
                    f"change (only {n} valid). Read more evidence or fix your quotes.")
        return None

    def _finish(self, obj, problem, raws, tokens, seconds, step, retries, opened):
        if problem:  # rule still broken after the retries: abstain rather than guess
            return Diagnosis("", _clean_evidence(obj.get("evidence")), "\n---\n".join(raws),
                             tokens, seconds, step, retries, abstained=True, sources_read=opened,
                             candidate=str(obj.get("root_cause", "")).strip())
        return super()._finish(obj, problem, raws, tokens, seconds, step, retries, opened)


class BaselineAgentV2(BaselineAgent):
    name = "baseline_v2"
    prompt = BASE_PROMPT + HINT_V2


class TwoEvidenceAgentV2(TwoEvidenceAgent):
    name = "two_evidence_v2"
    prompt = BASE_PROMPT + HINT_V2


class RuleOutAgent(TwoEvidenceAgentV2):
    """Two-evidence rule plus: name the strongest competing cause and say why the evidence excludes it."""
    name = "two_evidence_ruleout"
    rule = TWO_EVIDENCE_RULE + RULEOUT_RULE

    def _check_final(self, obj, case, opened):
        problem = super()._check_final(obj, case, opened)
        if problem:
            return problem
        alt = str(obj.get("alternative", "")).strip()
        label = str(obj.get("root_cause", "")).strip()
        if not alt or not str(obj.get("why_not", "")).strip():
            return 'Add "alternative" (another label) and "why_not" (why the evidence rules it out).'
        if alt == label or (self.labels and alt not in self.labels):
            return '"alternative" must be a different label from the allowed list.'
        return None


AGENTS = {"baseline": BaselineAgent, "two_evidence": TwoEvidenceAgent, "baseline_v2": BaselineAgentV2,
          "two_evidence_v2": TwoEvidenceAgentV2, "two_evidence_ruleout": RuleOutAgent}
