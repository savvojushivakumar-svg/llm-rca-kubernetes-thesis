# Support rubric (PROPOSAL: the student must review, edit and own this)

Correctness and support are scored separately. An agent can be right without proof.
The rubric is the SAME for both agents. It never mentions the agent's own rule (the two-source rule
is the thing being tested, so it must not be built into the score).

## Automatic check (grounding)
For every cited item, the quote must appear in the named source (ignoring case and spacing).
`grounded_sources` = number of different sources with a real quote. This catches invented quotes.
It does NOT prove that the quote supports the label, so the manual step below is still needed.

## Manual label (support_label), judged on the cited quotes only, label hidden
Sources: metrics, trace_latency, trace_errors, log_activity (change lines for the faulty service).
"Direct" evidence for a cause: memory_exhaustion = memory metric of the named service rising;
cpu_exhaustion = CPU metric of the named service rising; network_latency = latency or delay of the
named service rising without a matching CPU or memory rise.

| Label | Condition |
|---|---|
| supported | At least one real quote is direct evidence for the chosen cause AND the chosen service, and no cited quote contradicts it |
| partially_supported | Quotes are real but only indirect (a symptom such as latency or errors, or the right cause for the wrong service) |
| unsupported | No real quote, or the quotes fit a different cause or service than the one chosen |

## Fabricated quotes
If any cited quote is not found in the named source, the label can be at most partially_supported, and
unsupported when no real quote remains. Rule added on 13 December 2026, before the final labels were
computed, and applied to all rows. The decision is still judged on the quotes only, never on the true label.

## Direct evidence, operational form (used for the labels)
memory_exhaustion: `<service>_mem` rises (z of at least 3). cpu_exhaustion: `<service>_cpu` rises.
network_latency: a `<service>_latency-50/90` metric, or a trace_latency line of that service, rises.
A latency line for a service that is predicted as CPU or memory is only indirect (a symptom).

## Independent corroboration (reported separately, NOT part of the label)
`grounded_sources` = how many different sources back the answer (1, 2 or more). Report the share of
supported answers with 1 source and with 2 or more, for each agent.

## Procedure
1. Generate the blind sheet with `rca.labeling_sheet` (agent names hidden, rows shuffled).
2. Fill in support_label for every row, then merge. Do not look at the key file before you finish.
3. Abstentions are not labelled. They are reported separately and count as incorrect for accuracy.
4. If possible, have a second person label 20% of the rows and report agreement.
