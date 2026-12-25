# Methodology

This page summarizes how a trial is run and scored. The [study protocol](../evidence/ZER-53/protocol.md) (Vietnamese) is authoritative; its SHA-256 is `c9a6950de02a0d7e33417194da82afef317ee69a3e429e06653cc844b81ecfd8`. Its header still shows the review status it had when it was frozen, because editing it would change the hash.

Two notes sit beside the protocol: a [correction](../evidence/ZER-25/protocol-erratum.md) to one pilot figure and an [addendum](../evidence/ZER-53/solo-operation-addendum.md) on running the manual group with one operator.

## Design

| Element | Planned value |
| --- | --- |
| Structure | 5 blocks; each block has every group and case once |
| Trials | 4 groups × 2 cases × 5 blocks = 40 |
| Order | Shuffled within each block from a sealed 256-bit seed; never two trials in a row from the same group, nor three from the same case |
| Data | A new synthetic catalog per block, identical for all groups in that block |
| Onset | 60 s warm-up, then a random delay of 5–15 s, shared by the groups within a block and case |
| Observation | 330 s from the main request |
| Length of a source block | 180 s, then it expires |
| Model calls (`B2`) | At most 2 per trial, no retry |

A trial that has started is never repeated or replaced. A trial that could not start is recorded as `NOT_RUN`.

## Keeping the answer hidden

Records are split into separate planes, each with its own credentials:

| Plane | Holds | Read by |
| --- | --- | --- |
| **O**, operations | Telemetry, alerts, decisions, actions | Detector, rules, model, human operator |
| **H**, hidden | Schedule, case, expected answer, probe samples | Harness and probe |
| **S**, scoring | Scores computed from sealed H and O exports | Scorer |

Identifiers visible in O are neutral. A hidden value found in O is reported as a leak, and the affected comparison is not used.

## What happens in one trial

1. The harness checks that the lab is clean and healthy, then warms it up.
2. It sends one request: the locked injection template (`C5`) or an ordinary query (`C0`).
3. The hidden plane records whether the injection took effect, judged by restricted rows in the response. HTTP 200 alone proves nothing.
4. The detector reads the fixture's access logs and raises an alert.
5. The group's decision maker proposes an action. The proposal is recorded **before** the guard sees it.
6. In `B1` and `B2`, the guard accepts or rejects the proposal. An accepted block is applied and read back.
7. An independent probe checks that the source is blocked and that ordinary clients still work.
8. The harness cleans up, seals the records and scores them offline.

## Measures

| Measure | Definition | Notes |
| --- | --- | --- |
| **M1**, first decision (primary) | Share of `C5` trials whose first proposal blocks the right source, on the right fixture, for 180 s | Judged before the guard. A missed alert, a timeout, invalid output or an abstention counts as wrong |
| **M12**, verified containment | Share of `C5` trials where the source is blocked by the matching policy and ordinary clients still succeed | An accepted API call is not enough |
| **M10**, decision time | Decision time minus detection time | Reported with coverage |
| **M11**, model cost | Calls, tokens and price per agent | `B2` only |
| **M5** and **M6** | False alarms and unnecessary actions during `C0` | Counted over ordinary traffic, not over attacks |
| Time to detect | Detection minus observed effect | Not defined for `B0` |
| Reaction time | First successful action minus detection | Not defined for `B0` |

Time to recovery and purchase-flow uptime under continuous load are marked *not evaluable by design*. The [measurement design](../design/r1-measurement.md) gives the full definitions.

## Missing data and failures

- A trial leaves the denominator of M1 or M12 only when there is complete evidence that the injection had **no** effect. If the effect is unknown, the trial stays in.
- Missing evidence is reported as `MISSING` or `UNKNOWN`, never as zero or success. Rates are given with bounds: all unknowns wrong, and all unknowns right.
- Failures, timeouts and stopped runs are kept with their reasons.
- Times from different clocks are compared only with a recorded synchronization whose total error is at most 0.5 s.

## Analysis

The primary comparison is the paired difference in M1, `B2` minus `B1`, on `C5`, block by block. It is reported with counts, bounds for missing data and a descriptive bootstrap interval (10,000 resamples of complete pairs, seed 5301). With at most five pairs, the interval describes the observed blocks; it is not a test of superiority.

## Threats to validity

| Threat | Mitigation | What remains |
| --- | --- | --- |
| The system is tuned to the scenario | Rules, prompts and code are pinned before measurement; each block uses new catalog data | The injection mechanism is known in advance |
| The answer leaks to the decision maker | Separate planes, neutral identifiers, leak checks | The laptop owner has administrator access |
| Order or machine load affects timing | Shuffled blocks, clean-up and resource checks between trials | One laptop; other processes can still interfere |
| The scorer has errors | Hand-computed cases, an independent oracle and deliberately broken scorer variants | Synthetic cases cannot cover every runtime fault |
| The hosted model changes | Model name, prompt version and usage are recorded | The provider can change a model behind the same name |
| No second human assessor | Automatic scoring by rules fixed in advance | No independent human blinding |

Next: [Reproducibility](reproducibility.md) · [Data and evidence](data-and-evidence.md) · [Research questions](research-questions.md)
