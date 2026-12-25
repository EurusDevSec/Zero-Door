# Data and evidence

This page explains which records are published, how they are sealed and which ones may support a claim.

## Kinds of data

| Kind | What it is | Where | Use |
| --- | --- | --- | --- |
| Synthetic | Hand-computed cases that test the code | [`tests/fixtures/`](../../tests/fixtures) | Shows that the code follows its rules |
| Component acceptance | Real runs of single parts, such as the probe or the block rule | [`docs/evidence/`](../evidence) | Shows that a part works; not a comparison between groups |
| Pilot | Twelve trials used to plan the study | [Summary](../evidence/ZER-52/README.md) and [manifest](../evidence/ZER-25/dataset-manifest.json); raw files are not published | Planning only |
| Study | Trials run under the protocol | Not published in this repository | The only basis for comparing groups |
| Prototype, June 2026 | Early measurements | [`docs/experiments/`](../experiments) | Historical. An [audit](../reviews/2026-10-09-research-alignment-audit.md) found that the method did not measure service recovery |

These kinds are never pooled.

## Where to find evidence

Folders are named after work items. Most reports are in Vietnamese; raw files are JSON, JSON Lines or CSV.

| Topic | Folders |
| --- | --- |
| Research design, measures and protocol | [ZER-8](../evidence/ZER-8), [ZER-32](../evidence/ZER-32), [ZER-53](../evidence/ZER-53) |
| Event contract, storage and command guards | [ZER-37](../evidence/ZER-37), [ZER-9](../evidence/ZER-9), [ZER-12](../evidence/ZER-12) |
| Probe, recovery evaluator and scorer | [ZER-10](../evidence/ZER-10) |
| Dashboard and comparison groups | [ZER-11](../evidence/ZER-11) |
| SQL injection fixture and executor | [ZER-41](../evidence/ZER-41), [ZER-42](../evidence/ZER-42) |
| Containment, its expiry and removal | [ZER-46](../evidence/ZER-46) |
| Model adapter, diagnosis and decision | [ZER-48](../evidence/ZER-48), [ZER-49](../evidence/ZER-49), [ZER-50](../evidence/ZER-50) |
| Complete path from attack to containment | [ZER-23](../evidence/ZER-23) |
| Pilot and its replay tools | [ZER-52](../evidence/ZER-52), [ZER-24](../evidence/ZER-24), [ZER-25](../evidence/ZER-25) |
| Readiness checks before the study | [ZER-27](../evidence/ZER-27) |

Many reports keep older checkpoints below the current one. Read the top section first. Failed and stopped attempts are kept on purpose.

## What a sealed export contains

The event store writes one export per plane:

| File | Contents |
| --- | --- |
| `H.jsonl` or `O.jsonl` | Accepted events, one per line |
| `manifest.json` | The seal: run identifier, time range, sequence numbers, size and SHA-256 of the events |
| `export.json` | Size and SHA-256 of every file in the export |
| `rejections.jsonl` | Events refused by validation, with reasons. Present only if there were any |
| `late.jsonl` | Events that arrived after sealing. Present only if there were any |

The scorer checks every size and hash before reading an export and never modifies it. [Reproducibility](reproducibility.md#level-2-rescore-published-records) shows how to rescore one. The [event contract](../design/r1-event-contract.md) defines every event type.

A hash shows that a file has not changed since it was recorded. It does not show that the measurement was right in the first place.

## Rules for using the evidence

- Do not edit, move or reformat files in `docs/evidence/`. Receipts store their hashes, and line endings matter.
- Cite the record and the run identifier, not only a summary.
- Accepted, completed and verified are three different facts. An accepted API call is not proof of containment.
- State the denominator, and report missing and failed trials along with the rate.

## Privacy and safety

Catalog items, orders and customers are synthetic. Do not add credentials, tokens or personal data to evidence files. If you find any, contact a [maintainer](../../README.md#maintainers) first and do not repeat the value in a public issue.

Next: [Research questions](research-questions.md) · [Methodology](methodology.md) · [Reproducibility](reproducibility.md)
