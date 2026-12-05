# LLM-Agent-Based Root Cause Analysis in Kubernetes Environments

MSc Data Science thesis code, University of Europe for Applied Sciences.
Student: Shiva Kumar Savvoju. Supervisors: Prof. Iftikhar Ahmed, Prof. Talha Ali Khan.

## Research question
Does requiring an LLM agent to cite two independent pieces of supporting evidence before concluding improve root cause accuracy and reduce unsupported diagnoses, compared with a standard unconstrained agent, for memory exhaustion, misconfiguration and network latency faults in Kubernetes?

## Status
Code is complete and unit-tested on **invented** cases with a scripted fake model (`python -m pytest -q`). **No real experiment has been run and there are no results yet.** Real benchmark data is not connected (see `data/README.md`) and the support rubric in `docs/rubric.md` is a proposal to be reviewed by the student.

## Data
Real cases come from RCAEval RE2-OB (see `data/README.md`). Fault types used: memory exhaustion, CPU exhaustion and network delay. Misconfiguration is not in this dataset, so the research question was adapted (to be agreed with the supervisor).

## How it works
- Evidence is recorded (snapshot) data per case: pod status, events, logs, metrics, traces. The agent sees a source only by asking for it, for up to 6 steps.
- Both agents use the same model and loop and must answer with one label from a closed list.
- **Baseline** is asked to cite evidence but nothing is enforced.
- **TwoEvidence** is rejected by the code unless it cites quotes that really appear in at least two different sources. It gets one retry, then abstains (empty answer) instead of guessing.
- Every run stores prediction, cited quotes, tokens, time, steps, retries, abstention, correctness and a grounding count. `support_label` is left empty for manual scoring.

## Layout
- `src/rca/data.py` loads cases from JSONL
- `src/rca/llm.py` calls an OpenAI-compatible API (settings in `.env`)
- `src/rca/agents.py` baseline and two-evidence agents
- `src/rca/report.py` per-agent, per-fault summary table
- `src/rca/run_experiment.py` runs agents, resumable, one JSON line per run
- `src/rca/scoring.py` automatic correctness and per-fault accuracy
- `tests/` unit tests on invented data

## Run
```
pip install -r requirements.txt
python -m pytest -q
cp .env.example .env   # fill in, never commit
PYTHONPATH=src python -m rca.run_experiment --config config.json
PYTHONPATH=src python -m rca.report results/results.jsonl
```

## Known limits (state them in the thesis)
- The grounding check only proves a quote exists in the source, not that it supports the label; manual scoring covers that.
- A closed label list makes the task easier than open-ended diagnosis.
- Snapshot data cannot test the effect of fixes on a live cluster.
- Abstentions count as incorrect for accuracy and are reported separately.

## Other limits
One model, three fault types, a small number of cases, free API tiers whose limits change. Record the exact model and run dates.
