# LLM-Agent-Based Root Cause Analysis in Kubernetes Environments

MSc Data Science thesis code, University of Europe for Applied Sciences.
Student: Shiva Kumar Savvoju. Supervisors: Prof. Iftikhar Ahmed, Prof. Talha Ali Khan.

## Research question
Does requiring an LLM agent to cite two independent pieces of supporting evidence before concluding improve root cause accuracy and reduce unsupported diagnoses, compared with a standard unconstrained agent, for memory exhaustion, CPU exhaustion and network delay faults in Kubernetes microservices?

The scope (three fault types, instead of misconfiguration) was agreed with the supervisor by email on 9 December 2026. The benchmark has no misconfiguration faults.

## Experiments
- **Experiment 1** (`config.json`): baseline and two_evidence, original prompt. Final, reported as is.
- **Experiment 2** (`config_exp2.json`): `baseline_v2`, `two_evidence_v2` (same agents plus a general SRE hint about side effects) and `two_evidence_ruleout` (also names and excludes the strongest competing cause). The hint was written after the error analysis of Experiment 1 and after looking at the evidence of all 45 cases, so Experiment 2 is **exploratory**, not an unbiased test.

## Status (9 December 2026)
- Code is complete and covered by 19 unit tests on invented data with a scripted fake model (`python -m pytest -q`).
- Real data is connected: 45 cases converted from RCAEval RE2-OB (`data/rcaeval_re2ob_cases.jsonl`), licence CC BY 4.0.
- The agent loop was tested with a real model (openai/gpt-oss-120b on the Groq free tier) on 3 cases. That is too few for any conclusion.
- The full run (30 cases x 2 agents, one run each) is in progress; the free tier allows 200K tokens per day. **No results are reported yet.** Results files are not committed until the run is finished.
- The support rubric (`docs/rubric.md`) is applied equally to both agents, with a blind labelling sheet; the student reviews and owns it.

## Data
RCAEval RE2-OB (Online Boutique on Kubernetes with injected faults), Zenodo records 14590730 and 14504480, licence CC BY 4.0 (checked on 9 December 2026). Paper: https://arxiv.org/abs/2412.17015. Fault types used: memory, CPU, network delay. See `data/README.md` for the conversion.

## How it works
- Evidence per case is recorded (snapshot) data turned into text: `metrics`, `trace_latency`, `trace_errors`, `log_activity`. Each lists the largest before/after changes around the injection time. The agent sees a source only by asking for it, for up to 12 steps, and must read at least one source before answering.
- Both agents use the same model and loop and must answer with one label from a closed list (`<service>_<fault>`). The label is never shown to the agent.
- **Baseline** is asked to cite evidence but nothing is enforced.
- **TwoEvidence** is rejected by the code unless it cites quotes that really appear in at least two different sources (a "no significant change" line does not count). It gets two retries, then abstains (empty answer) instead of guessing. The answer it wanted to give is saved as `candidate`, to measure unnecessary abstentions.
- Every run stores prediction, cited quotes, tokens, time, steps, retries, abstention, correctness and a grounding count. `support_label` is filled by hand from the blind sheet.

## Layout
- `src/rca/data.py` loads cases from JSONL
- `src/rca/llm.py` calls an OpenAI-compatible API (settings in `.env`)
- `src/rca/agents.py` baseline and two-evidence agents
- `src/rca/report.py` per-agent, per-fault summary table
- `src/rca/run_experiment.py` runs agents, resumable, one JSON line per run
- `src/rca/scoring.py` automatic correctness and per-fault accuracy
- `src/rca/convert_rcaeval.py` turns RCAEval folders into evidence JSONL
- `src/rca/labeling_sheet.py` blind sheet for manual support labels, and merge
- `tests/` unit tests on invented data

## Run
```
pip install -r requirements.txt
python -m pytest -q
cp .env.example .env   # fill in, never commit
PYTHONPATH=src python -m rca.run_experiment --config config.json
PYTHONPATH=src python -m rca.report results/results.jsonl
PYTHONPATH=src python -m rca.labeling_sheet results/results.jsonl sheet.csv key.json
```

Set `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` (see `.env.example`). Never commit keys.

## Known limits (state them in the thesis)
- The grounding check only proves a quote exists in the source, not that it supports the label; manual scoring covers that.
- A closed label list makes the task easier than open-ended diagnosis.
- Snapshot data cannot test the effect of fixes on a live cluster.
- Abstentions count as incorrect for accuracy and are reported separately.

## Other limits
One model, three fault types, 30 cases, free API tiers whose limits change. Record the exact model and run dates.


