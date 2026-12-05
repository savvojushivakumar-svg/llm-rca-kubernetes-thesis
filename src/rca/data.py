"""Load benchmark cases from a JSONL file."""
import json
import random
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = ("case_id", "fault_type", "true_root_cause", "evidence")


@dataclass
class Case:
    case_id: str
    fault_type: str
    true_root_cause: str
    evidence: dict = field(default_factory=dict)  # source name -> text
    symptom: str = ""                              # what the on-call engineer is told first


def _read(path):
    cases = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        missing = [k for k in REQUIRED if k not in row]
        if missing:
            raise ValueError(f"line {n}: missing fields {missing}")
        cases.append(Case(**{k: row[k] for k in REQUIRED}, symptom=row.get("symptom", "")))
    return cases


def load_labels(path):
    """Closed set of root-cause labels present in the file."""
    return sorted({c.true_root_cause for c in _read(path)})


def load_cases(path, fault_types=None, per_fault=None, seed=42):
    """Read cases, optionally keep some fault types and sample per_fault of each."""
    cases = _read(path)
    if fault_types:
        cases = [c for c in cases if c.fault_type in fault_types]
    if per_fault:
        groups = defaultdict(list)
        for c in cases:
            groups[c.fault_type].append(c)
        rng = random.Random(seed)
        cases = []
        for ft in sorted(groups):
            g = groups[ft]
            cases += rng.sample(g, min(per_fault, len(g)))
    return cases
