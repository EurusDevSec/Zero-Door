# ZERO DOOR

[![CI](https://github.com/EurusDevSec/Zero-Door/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/EurusDevSec/Zero-Door/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Go 1.21](https://img.shields.io/badge/Go-1.21-00ADD8?logo=go&logoColor=white)
![Kubernetes: k3d](https://img.shields.io/badge/Kubernetes-k3d-326CE5?logo=kubernetes&logoColor=white)
![Status: research](https://img.shields.io/badge/Status-research-orange)

ZERO DOOR is a local Kubernetes testbed for measuring how software agents detect and contain a SQL injection incident. It replays one fixed scenario against a purpose-built vulnerable service, lets either fixed rules or a language model choose the response, and scores each run from independently recorded evidence.

[Overview](#overview) · [Architecture](#architecture) · [Quick start](#quick-start) · [Full lab](#full-lab) · [Testing](#testing) · [Repository layout](#repository-layout) · [Documentation](#documentation) · [Contributing](#contributing)

> [!WARNING]
> This repository contains an intentionally vulnerable service and fault-injection tools. Run it only in an isolated local cluster that you own. It is a research prototype, not a production security product.

## Overview

The project asks one question: **when a service is under SQL injection, how does containment chosen by a language model compare with containment chosen by fixed rules?**

To keep the comparison fair, every group faces the same workload, evidence format and safety limits. Only the decision maker changes.

| Group | Who decides | Purpose |
| --- | --- | --- |
| `B0` | Nobody; Kubernetes built-in recovery only | Baseline |
| `BM` | Human operator | Manual reference |
| `B1` | Fixed rules | Automated reference |
| `B2` | Language model | Treatment under study |

### Key features

- **Reproducible incident.** A locked SQL injection template and synthetic data; no arbitrary payloads and no scanning.
- **Guarded commands.** Fault commands are authenticated, size-limited, signed and recorded in a durable ledger, so a replayed request does not run twice.
- **Bounded model use.** Model calls have a call and token budget, a strict output schema and a closed list of actions. The model never supplies an IP address, target or duration.
- **Source-level containment.** The response blocks the attacking source for a limited time. Ordinary clients must keep working, and an independent probe checks both.
- **Separate scoring.** Scores are computed offline from raw records. Missing data stays missing; it is never turned into zero or success.

### Scope and limitations

- Containment is not remediation: blocking a source does not fix the vulnerable query.
- The vulnerable service is a test fixture built for this project. It is not a flaw in [Online Boutique](https://github.com/GoogleCloudPlatform/microservices-demo), which runs alongside it as the background application.
- In the default deployment, Hephaestus records proposals and executes nothing. Containment runs only inside an explicitly approved measurement run.
- Results from one fixture do not generalize to other attacks. Denial of service, resource exhaustion, autoscaling and rollback are outside the current scope.

## Architecture

```mermaid
graph TD
    Operator([Operator]) -->|authenticated command| Nemesis
    Nemesis -->|signed command via Kafka| Worker[Chaos Worker]
    Worker -->|locked SQLi template| Fixture[SQLi fixture]
    Fixture -->|access logs| Gaia
    Gaia -->|detection and evidence| Hephaestus
    Hephaestus -->|time-limited block rule| Policy[(Policy ConfigMap)]
    Policy -->|HTTP 403 for the blocked source| Fixture
    Probe([Independent probe]) -->|checks blocked and ordinary clients| Fixture

    style Nemesis fill:#ffcccc,stroke:#cc3333,color:#111
    style Gaia fill:#d9ffcc,stroke:#339933,color:#111
    style Hephaestus fill:#cce6ff,stroke:#3377cc,color:#111
```

| Component | Role | Stack |
| --- | --- | --- |
| [Nemesis](agent-orchestrator/nemesis) | Admits and signs fault commands; serves the dashboard | Python, FastAPI |
| [Chaos Worker](chaos-worker) | Verifies and executes bounded fault commands | Go |
| [Gaia](agent-orchestrator/gaia) | Detects incidents from logs and metrics; diagnoses them with a model in `B2` | Python, FastAPI |
| [Hephaestus](agent-orchestrator/hephaestus) | Selects a response by rules or model and applies the block through a policy guard | Python, FastAPI |
| [Event pipeline](agent-orchestrator/event_pipeline) | Authenticated event gateway, storage and model adapter | Python, Kafka |
| [Measurement](agent-orchestrator/measurement) | Probe, recovery evaluator and offline scorer | Python standard library |
| [SQLi fixture](services/sqli-fixture) | Vulnerable catalog service with synthetic data | Python, SQLite |

Prometheus, Grafana, Elasticsearch and Fluent Bit provide metrics and logs. Traefik handles ingress. The model used in the study is pinned in [`llm.py`](agent-orchestrator/event_pipeline/llm.py).

## Quick start

You can open the dashboard without Docker, Kubernetes or an API key. You need Git, Bash (Git Bash on Windows) and Python 3.11.

```bash
git clone https://github.com/EurusDevSec/Zero-Door.git
cd Zero-Door

python -m venv .venv
source .venv/bin/activate          # Git Bash on Windows: source .venv/Scripts/activate
python -m pip install --require-hashes -r tests/requirements-command-nemesis.lock

python infrastructure/scripts/demo_observer.py --agents
```

Open <http://127.0.0.1:9093/dashboard/> and press <kbd>Ctrl</kbd>+<kbd>C</kbd> in the terminal to stop. A fresh clone contains no recorded runs, so the viewer starts empty.

## Full lab

The full lab runs on [k3d](https://k3d.io) and also needs Docker, `kubectl` and Helm. Every script prints its purpose with `--help` and does nothing else; read that first.

```bash
bash infrastructure/scripts/setup-phase1.sh --help       # cluster, Kafka, monitoring, ingress
bash infrastructure/scripts/setup-local-apps.sh --help   # Online Boutique and Gaia
bash infrastructure/scripts/setup-phase3.sh --help       # Chaos Worker and Nemesis
bash infrastructure/scripts/setup-phase4.sh --help       # Hephaestus
bash infrastructure/scripts/verify-local-lab.sh --help   # health checks without fault injection
```

Follow the [operations guide](docs/runbooks/bash-tooling.md) for the order, prerequisites and side effects, and the [resource guide](docs/runbooks/local-resources.md) for sizing. Commands that call a model cost money and require your own OpenAI API key.

## Testing

The tests run offline: no cluster, broker or model access. The measurement check takes a few minutes. With the environment from [Quick start](#quick-start) active:

```bash
python -B tests/test_command_guards.py                       # authentication, limits, durable ledger
python -B tests/test_command_guard_integration.py            # HTTP entry points
bash infrastructure/scripts/verify-measurement.sh --offline  # probe, evaluator and scorer
```

For the Chaos Worker (Go 1.21 or later):

```bash
cd chaos-worker
go test ./...
```

[CI](.github/workflows/ci.yml) runs the complete set for every pull request that changes code, including mutation checks on the measurement code, container builds and manifest scans.

## Repository layout

```text
.
├── agent-orchestrator/     Python agents, event pipeline and measurement code
├── chaos-worker/           Go worker that executes fault commands
├── services/sqli-fixture/  Intentionally vulnerable test service
├── infrastructure/         k3d configuration, Helm values, manifests and scripts
├── tests/                  Offline test suites and fixtures
└── docs/                   Scope, design, runbooks and evidence
```

## Documentation

Start with the study guide, which is in English. Most other documents are working records in Vietnamese; the [documentation index](docs/README.md) lists them.

| Study guide | Contents |
| --- | --- |
| [Research questions and scope](docs/study/research-questions.md) | What is studied, compared and left out |
| [Methodology](docs/study/methodology.md) | Trial design, measures, analysis and threats to validity |
| [Reproducibility](docs/study/reproducibility.md) | What you can repeat, and how |
| [Data and evidence](docs/study/data-and-evidence.md) | Published records and rules for using them |

| Technical reference | Contents |
| --- | --- |
| [Research scope](docs/delivery/SCOPE.md) | The scope decision and the original commitments |
| [Event contract](docs/design/r1-event-contract.md) · [Measurement design](docs/design/r1-measurement.md) | Event schema, metric definitions and scoring rules |
| [Command guards](docs/runbooks/r1-command-guards.md) | Authentication, limits and decision modes |
| [SQLi executor](docs/runbooks/sqli-executor.md) · [SQLi fixture](services/sqli-fixture/README.md) | The scenario and its safety limits |
| [Dashboard and baselines](docs/runbooks/dashboard-and-baselines.md) | Dashboard modes and comparison groups |
| [Evidence](docs/evidence) | Records kept for each work item |

## Project status

The project is under active research and has not completed its final academic review. This README reports no benchmark results.

Earlier versions listed recovery-time and uptime figures from a June 2026 prototype. Those figures are no longer used: a [project audit](docs/reviews/2026-10-09-research-alignment-audit.md) found that the method did not measure service recovery. The [raw data](docs/experiments) remains available for reference.

## Contributing

Bug reports and suggestions are welcome through [GitHub Issues](https://github.com/EurusDevSec/Zero-Door/issues). For code changes:

1. Create a branch from `main`.
2. Keep the change focused, and add or update a test for changed behavior.
3. Use [Conventional Commits](https://www.conventionalcommits.org), for example `fix(gaia): handle empty log pages`.
4. Open a pull request and make sure CI passes.

Never commit credentials, and never point the fault-injection tools at systems you do not own.

## Maintainers

ZERO DOOR is a student research project at Thu Dau Mot University, Vietnam, maintained by [@EurusDevSec](https://github.com/EurusDevSec) and [@hp8001](https://github.com/hp8001). See all [contributors](https://github.com/EurusDevSec/Zero-Door/graphs/contributors).

## License

Released under the [MIT License](LICENSE).
