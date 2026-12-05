# Support rubric (PROPOSAL: the student must review, edit and own this)

Correctness and support are scored separately. An agent can be right without proof.

## Automatic check (grounding)
For every cited item, the quote must appear in the named source (ignoring case and spacing).
`grounded_sources` = number of different sources with a real quote. This catches invented quotes.
It does NOT prove that the quote supports the label, so the manual step below is still needed.

## Manual label (support_label), judged on the cited quotes only
| Label | Condition |
|---|---|
| supported | At least two different sources are cited, each quote is real, and each one points to the chosen root cause (e.g. `OOMKilled` in pod status AND memory at the limit before restart in metrics) |
| partially_supported | Only one real quote supports the cause, or the quotes are real but one of them does not point to the chosen cause |
| unsupported | No real quote, or quotes that fit a different cause (e.g. "connection refused" cited for memory exhaustion) |

## Independent evidence
Two quotes count as independent only if they come from different sources
(pod_status, events, logs, metrics, traces). Two lines from the same log are one source.

## Notes
- Abstentions (empty root cause) are reported separately and count as incorrect for accuracy.
- Two people should score a sample of runs separately and compare, if possible.
