"""The two agents compared in the thesis.

The core logic is intentionally left for the student to write and understand.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .data import Case


@dataclass
class Diagnosis:
    root_cause: str                                   # label chosen by the agent
    cited_evidence: list = field(default_factory=list)  # evidence the agent points to
    raw: str = ""                                     # full model output, kept for manual review
    tokens: int = 0
    seconds: float = 0.0


class Agent(ABC):
    name = "agent"

    def __init__(self, llm):
        self.llm = llm

    @abstractmethod
    def diagnose(self, case: Case) -> Diagnosis:
        ...


class BaselineAgent(Agent):
    """Standard agent loop (e.g. ReAct) with NO evidence rule."""
    name = "baseline"

    def diagnose(self, case: Case) -> Diagnosis:
        raise NotImplementedError("TODO: write the baseline prompt and loop")


class TwoEvidenceAgent(Agent):
    """Same model, but must cite two independent supporting evidence items before concluding."""
    name = "two_evidence"

    def diagnose(self, case: Case) -> Diagnosis:
        raise NotImplementedError("TODO: write the evidence rule; define 'independent' in docs/rubric.md")


AGENTS = {"baseline": BaselineAgent, "two_evidence": TwoEvidenceAgent}
