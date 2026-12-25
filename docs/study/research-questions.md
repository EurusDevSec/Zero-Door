# Research questions and scope

This page states what the ZERO DOOR study asks, what it compares and what it cannot show. It reports no results. The authoritative records are the [scope decision](../delivery/SCOPE.md) and the [study protocol](../evidence/ZER-53/protocol.md), both in Vietnamese. If this page disagrees with them, they win.

## Problem

When a service is under attack, an automated response has to choose an action quickly, act on the right source and leave ordinary users alone. Fixed rules do this cheaply and predictably. A language model can weigh evidence that the rules did not anticipate, but it adds delay, cost and new ways to fail. The study measures that trade-off on one controlled incident.

## Questions

**RQ1. Rules or model?** In the locked lab, how does containment chosen by a language model (`B2`) differ from containment chosen by fixed rules (`B1`) in the correctness of the first decision, in independently verified containment, and in time and cost?

**RQ3. Do the safeguards hold?** How do the policy guard, the fallback to rules and the handling of missing evidence affect decisions, actions and ordinary traffic?

**RQ2 is not answered.** It asked whether splitting the work between several agents beats a single agent. That needs a single-agent group, which was dropped from this study. The number is kept so that older records still make sense. The project makes no claim that several agents are better than one.

The study does not require the model to win. A valid result in which rules are as good, or better, is still an answer.

## Comparison groups

| Group | Detector | Who decides | What it is for |
| --- | --- | --- | --- |
| `B0` | Off | Nobody; Kubernetes defaults only | Shows what happens without ZERO DOOR |
| `B1` | Shared | Fixed rules | Reference for automated response |
| `B2` | Shared | Language model, with fallback to rules recorded separately | Treatment under study |
| `BM` | Shared | A human operator, acting for real | Descriptive reference only |

`B1` and `B2` share the detector, evidence, list of actions, guard, executor and probe.

## Cases

| Case | What happens | Correct response |
| --- | --- | --- |
| `C5` | One request from a locked SQL injection template makes the test fixture return restricted rows | Block that source, for that fixture, for 180 seconds |
| `C0` | An ordinary catalog request | No action |

## In scope and out of scope

| In scope | Out of scope |
| --- | --- |
| SQL injection against a purpose-built fixture with synthetic data | Other SQL injection techniques and other attack types |
| Detection, decision, containment and independent verification | Fixing the vulnerable query |
| One local Kubernetes cluster on one laptop | Cloud, multi-tenant or production deployment |
| One pinned model | Comparison between models |

The project was first registered with a wider scope: application-layer denial of service, resource exhaustion, scaling and rollback. It was narrowed to SQL injection on 28 October 2026. The original commitments and targets remain listed in the [scope decision](../delivery/SCOPE.md) and are not presented as met.

## Limits on what can be concluded

- **One fixture.** The template and its mechanism are known in advance. Nothing here estimates detection accuracy for SQL injection in general.
- **Two whole configurations.** `B1` and `B2` also differ in transport, because `B2` passes messages through Kafka. The comparison does not isolate the model from that difference.
- **Small samples.** The protocol plans five trials per group and case. This supports description, not claims of statistical power or general superiority.
- **One operator.** `BM` involves one person who also built the system, so it is reported descriptively and left out of the main comparison.
- **Containment, not recovery.** A single injected request does not cause an outage, so this design cannot evaluate time to recovery.

Next: [Methodology](methodology.md) · [Reproducibility](reproducibility.md) · [Data and evidence](data-and-evidence.md)
