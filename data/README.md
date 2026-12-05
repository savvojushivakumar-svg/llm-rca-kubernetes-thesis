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

- Source: TODO
- Licence: TODO
- Download date: TODO
