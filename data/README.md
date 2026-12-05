# Data

`sample_fake_cases.jsonl` is INVENTED data used only to test the code. Do not report any result from it.

Case format (one JSON object per line):

| Field | Meaning |
|---|---|
| case_id | unique id |
| fault_type | e.g. memory_exhaustion, misconfiguration, network_latency |
| true_root_cause | ground-truth label |
| evidence | dict: source name -> text (pod_status, events, logs, metrics, traces) |

Real cases must come from a public benchmark whose licence allows this use. Record the source, version and licence here:

- Source: RCAEval RE2-OB (Online Boutique, multi-source), Zenodo record 14590730, via the RCAEval Python package. Paper: https://arxiv.org/pdf/2412.17015
- Licence: TODO (check the Zenodo page and cite it; do not publish the data until confirmed)
- Download date: TODO

## Converting RCAEval
`python src/rca/convert_rcaeval.py data/RE2/RE2-OB data/rcaeval_re2ob_cases.jsonl --faults mem cpu delay`

The raw data is about 8 GB, so conversion is done in Colab and only the small JSONL is kept. Evidence shown to the agent is computed from `simple_metrics.csv`, `tracets_lat.csv`, `tracets_err.csv` and `logts.csv` as the largest before/after changes. The label (service + fault) comes from the folder name and is never shown to the agent. There are no Kubernetes pod events in this dataset, and no misconfiguration faults.
