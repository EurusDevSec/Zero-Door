# Documentation

This page is the entry point to the ZERO DOOR documents. Start with the [project README](../README.md) for an overview. The study guide below is in English. Most other documents are working records written in Vietnamese.

## Study guide

| Document | Question it answers |
| --- | --- |
| [Research questions and scope](study/research-questions.md) | What is studied, what is compared and what cannot be concluded |
| [Methodology](study/methodology.md) | How a trial is run, measured and analyzed |
| [Reproducibility](study/reproducibility.md) | What you can repeat, and with which commands |
| [Data and evidence](study/data-and-evidence.md) | Which records are published and how to use them |

## Research design

| Document | Contents |
| --- | --- |
| [Scope](delivery/SCOPE.md) | Research commitments, what was narrowed and why |
| [Research design](delivery/reference/research-design.md) | Research questions, comparison groups and controls |
| [Scenario design](delivery/reference/scenario-design.md) | The incident, containment and stop conditions |
| [Verification](delivery/reference/verification.md) | How a claim is checked against evidence |
| [Event contract](design/r1-event-contract.md) | Event schema, locked at version 1.0.0 |
| [Measurement design](design/r1-measurement.md) | Metric definitions and scoring rules |

## Running and reproducing

| Document | Contents |
| --- | --- |
| [Command-line tools](runbooks/bash-tooling.md) | Entry points, setup order and side effects |
| [Local resources](runbooks/local-resources.md) | Sizing the lab for one laptop |
| [Event pipeline](runbooks/r1-event-pipeline.md) · [Command guards](runbooks/r1-command-guards.md) | Transport, authentication and limits |
| [SQLi executor](runbooks/sqli-executor.md) · [SQLi fixture](runbooks/sqli-fixture.md) | The locked scenario and its target |
| [Independent measurement](runbooks/independent-measurement.md) | Probe, recovery evaluator and scorer |
| [Dashboard and baselines](runbooks/dashboard-and-baselines.md) | Dashboard modes and comparison groups |

## Evidence and data

| Location | Contents |
| --- | --- |
| [`evidence/`](evidence) | Records for each work item. File hashes are recorded, so do not edit or move them |
| [`experiments/`](experiments) | Raw data of the June 2026 prototype. Kept for history; not used for current results |
| [`reviews/`](reviews) | Audits, including the one that retired the June 2026 figures |

## Project records

| Location | Contents |
| --- | --- |
| [`delivery/`](delivery/README.md) | Milestones and technical notes. Live status is kept in Linear |
| [`handoff/`](handoff) | Dated handover notes |
| [`research/`](research) | Report draft for the earlier self-healing prototype. It does not describe the current system |
| [`archive/`](archive) | Retired plans, code and documents |

The `phase1` to `phase7` runbooks and [`demo_script.md`](demo_script.md) describe the earlier prototype and may be out of date.
