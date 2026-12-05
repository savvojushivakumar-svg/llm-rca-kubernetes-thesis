# LLM-Agent-Based Root Cause Analysis in Kubernetes Environments

MSc Data Science thesis code, University of Europe for Applied Sciences.
Student: Shiva Kumar Savvoju. Supervisors: Prof. Iftikhar Ahmed, Prof. Talha Ali Khan.

## Research question
Does requiring an LLM agent to cite two independent pieces of supporting evidence before concluding improve root cause accuracy and reduce unsupported diagnoses, compared with a standard unconstrained agent, for memory exhaustion, misconfiguration and network latency faults in Kubernetes?

## Status
Early scaffold. **No results yet.** The two agents are not implemented (`src/rca/agents.py`), no real benchmark data is connected (`data/README.md`), and the evidence rubric is not written (`docs/rubric.md`).

## AI assistance disclosure
This project structure was prepared with help from an AI assistant (Claude). The agent logic, evidence rubric, experiments and all thesis text are to be written and understood by the student. Update this section to match what is actually done and what the supervisor allows.

## Layout
- `src/rca/data.py` loads cases from JSONL
- `src/rca/llm.py` calls an OpenAI-compatible API (settings in `.env`)
- `src/rca/agents.py` baseline and two-evidence agents (to be written)
- `src/rca/run_experiment.py` runs agents, resumable, one JSON line per run
- `src/rca/scoring.py` automatic correctness and per-fault accuracy
- `tests/` plumbing tests on invented data

## Run
```
pip install -r requirements.txt
python -m pytest -q
cp .env.example .env   # fill in, never commit
python -m rca.run_experiment --config config.json   # run from the src folder or set PYTHONPATH=src
```

## Limits to state in the thesis
One model, three fault types, a small number of cases, free API tiers whose limits change. Record the exact model and run dates.
