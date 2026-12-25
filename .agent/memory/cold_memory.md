# Durable memory

Technical facts and lessons that will matter again. Current state belongs in the active context, raw evidence in
its evidence folder. One line per lesson: what happened, then the rule. Re-check versions and limits live.

## Project facts

- Stack: Python FastAPI agents (`agent-orchestrator/{nemesis,gaia,hephaestus}`), shared code in `event_pipeline/`
  and `measurement/`, Go executor in `chaos-worker/`, SQLi fixture in `services/sqli-fixture/`, target Google Online
  Boutique on k3d cluster `zero-door`. There is no Java, Maven or Spring AI in the agents.
- Path under test: SQLi effect -> Gaia detects -> Kafka -> Hephaestus containment -> independent probe.
- Scope is SQLi-only since 28/10/2026. DDoS, resource exhaustion, rollback and the 4-hour War Game are extra work,
  not achieved requirements. Source: `docs/delivery/SCOPE.md`.
- Comparison groups are B0, B1, B2 and BM. There is no B3 and no claim that splitting roles beats a single agent.
- Closed studies stay separate. Never merge their denominators.

## Running the lab on this laptop

- RAM is the usual blocker (ZER-52 runs 05–07). Measure free RAM after Docker is up, not before. Read the current
  thresholds from the study's own gate.
- Short disk stalls in the guest raise memory PSI and trip the guard (ZER-52 run 06). The source was not identified.
  Do not loosen the guard to pass.
- Anything that blocks inside the guard loop makes the guard stale (ZER-27, sessions 5 and 6: `fsync` before
  publishing, a telemetry stream shorter than the session). Keep slow writes out of the guard loop.
- `resourceVersion` changes between read and patch while controllers are syncing. Compare spec and UID for cleanup.
  The REP-ORDER HOLD of 17/12/2026 is probably the same cause (inferred).
- Right after start-up the Kubernetes API can answer 503. Wait with a limit; do not treat it as a failed run.
- The provider key can expire in the middle of a study (HTTP 401, 23/11/2026). Check it with a call that makes no
  inference before opening a session.
- A running pod or an accepted API call does not prove recovery. Only the independent probe does.

## Code and evidence

- Compare hashes in one form: one side stored `sha256:HEX`, the other `HEX`, and a valid audit became UNKNOWN.
- Treat null IDs explicitly: a `RUN_CONTEXT` record without `trial_id` was counted as a trial.
- Python `0.0 == 0` is true. Check the type when a field must be an integer count.
- Copying a file tree across user IDs can fail with EPERM on metadata. Let the owning process write its own files.
- A pinned runner may read files outside its own worktree: REP-ORDER pins three under the main `scratch/`. Read its source
  manifest before removing any old worktree or scratch folder.
- The measurement suites check deadlines. Other work on the machine made a clean control run fail 2 of 107 tests once (load
  is inferred). Rerun on an idle machine before blaming the code.
- CI takes the short docs lane only for paths listed in `.github/scripts/ci-lane.sh`. If a test starts to read one of those
  files, take its path off the list.
- Shell files must use LF. CRLF stopped a ZER-52 run.
- Very long Windows paths break copies. Keep evidence folder names short.
- Reproduce a defect on the old code before fixing it, and keep the regression test.
- A repaired bug never turns an old failed or UNKNOWN trial into a valid one.

## Demo environment (July 2026, not re-verified)

- Build the Go worker as `chaos-worker-bin`; `chaos-worker` collides with the directory name.
- Reach the shop through the ingress on port 8080. A port-forward dies with the pod behind it.
- HTTP load works only on `frontend`; the backends speak gRPC.
- The full July list is in `docs/archive/agent-2026-07/rules/LESSONS_LEARNED.md`. Search it, do not load it.

## Verifying recovery

- Checkout returned HTTP 500 after the pod was Ready. Verify recovery with distinct successful orders and their timestamps, not replica counts or the latest Prometheus sample.
