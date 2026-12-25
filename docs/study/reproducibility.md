# Reproducibility

What you can repeat depends on what you have. A fresh clone is enough for levels 1 and 2.

| Level | What it shows | You need |
| --- | --- | --- |
| 1. Check the measurement code | The scorer follows its written rules | Python 3.11, Bash |
| 2. Rescore published records | A sealed export gives the same scores, and an altered one is refused | Python 3.11, Bash |
| 3. Rebuild the lab | The system deploys and passes its health checks | Docker, k3d, `kubectl`, Helm |
| 4. Repeat the measurements | New trials under the protocol | Not available as a single command; [see below](#level-4-repeat-the-measurements) |

Run every command from the repository root, in Bash (Git Bash on Windows). Levels 1 and 2 use only the Python standard library and never contact a cluster or a model.

## Level 1: check the measurement code

```bash
bash infrastructure/scripts/verify-measurement.sh --offline
python -B docs/evidence/ZER-10/crosscheck_zer37.py
```

- The first command runs 154 tests in about two minutes and should end with `"verdict": "OFFLINE_PASS"`.
- The second scores 62 cases of the event contract and compares them with an independent oracle. It should end with `"differ": 0`.

Some tests check deadlines of a few hundred milliseconds and can fail on a busy machine. If one does, close other work and run the command again on its own.

To confirm that the tests can catch mistakes, run them against deliberately broken versions of the scorer. This takes about eight minutes; CI spreads the same broken versions over several runners:

```bash
python -B docs/evidence/ZER-10/check_mutants.py
```

## Level 2: rescore published records

This example uses a sealed `B0` acceptance run. It is not part of the study data.

```bash
RUN=docs/evidence/ZER-11/runtime-01/attempt-04/raw

bash infrastructure/scripts/verify-measurement.sh --recompute \
  --h-export "$RUN/export-H" \
  --o-export "$RUN/export-O" \
  --required-flow checkout \
  --output scratch/rescore
```

The command should report two incidents, one `CONFIRMED_NO_EFFECT` and one `RECOVERED_UNDETECTED`, and write `score.json`, `incidents.csv` and `usage.csv`. The output directory must not exist yet. If any byte of an export has changed, the scorer refuses it, exits with code 3 and writes nothing.

## Level 3: rebuild the lab

> [!WARNING]
> The lab contains an intentionally vulnerable service. Use an isolated local cluster that you own.

The reference machine is a Windows 11 laptop with 16 GB of memory. The lab gets 5.5–6 GB, 4 virtual CPUs and 2 GB of swap through WSL. Kafka, Prometheus and Traefik chart versions are pinned in [`chart-versions.yaml`](../../infrastructure/helm-values/chart-versions.yaml).

1. Read the [operations guide](../runbooks/bash-tooling.md) and the [resource guide](../runbooks/local-resources.md).
2. Create the cluster, then run the setup steps in this order:

   ```bash
   bash infrastructure/scripts/setup-phase1.sh --component cluster
   bash infrastructure/scripts/setup-phase1.sh --component namespaces
   bash infrastructure/scripts/setup-phase1.sh --component monitoring
   bash infrastructure/scripts/setup-local-apps.sh --component target
   bash infrastructure/scripts/setup-phase1.sh --component logging
   bash infrastructure/scripts/setup-phase1.sh --component kafka
   bash infrastructure/scripts/setup-local-apps.sh --component gaia
   bash infrastructure/scripts/setup-phase3.sh
   bash infrastructure/scripts/setup-phase4.sh
   bash infrastructure/scripts/setup-phase1.sh --component ingress
   bash infrastructure/scripts/setup-phase1.sh --component policies
   ```

3. Check the result. This injects no faults:

   ```bash
   bash infrastructure/scripts/verify-local-lab.sh --check all
   ```

This order was last recorded on an existing cluster on 18 October 2026, with ingress added later. A rebuild from an empty machine has not been recorded, so expect to adjust it.

A passing check means the lab is healthy. It is not a research result. In this default deployment, Hephaestus records proposals and executes nothing.

## Level 4: repeat the measurements

A clone alone cannot repeat the study:

- The [session](../../agent-orchestrator/event_pipeline/formal_session.py) and [scoring](../../agent-orchestrator/measurement/formal.py) modules are published. The runner that drives a trial, its pinned inputs and the sealed schedule are not.
- `B2` calls a paid, hosted model. Its answers can vary between runs, and the provider may change or retire it.
- `BM` needs a person to act as operator.

A new study can reuse the [protocol](methodology.md), the published components and the scorer. Give it its own schedule, manifest and run identifiers, and do not merge it with earlier data. Timings from another machine are not directly comparable.

Next: [Data and evidence](data-and-evidence.md) · [Methodology](methodology.md) · [Research questions](research-questions.md)
