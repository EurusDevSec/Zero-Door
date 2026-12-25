# Contributing to ZERO DOOR

Thank you for your interest in the project. ZERO DOOR is a student research project, so correctness and traceable evidence matter more than new features. Read the [README](../README.md) first for the scope and the safety limits.

## Report a problem

Open a [GitHub issue](https://github.com/EurusDevSec/Zero-Door/issues) with the steps to reproduce it, the expected result, the actual result and the commit you used. Remove credentials and personal data from logs before you post them.

## Set up

You need Git, Bash (Git Bash on Windows), Python 3.11 and, for the Chaos Worker, Go 1.21 or later. The tests need no Docker, cluster or API key.

```bash
python -m venv .venv
source .venv/bin/activate          # Git Bash on Windows: source .venv/Scripts/activate
python -m pip install --require-hashes -r tests/requirements-command-guards.lock
python -m pip install --require-hashes -r tests/requirements-yaml.lock
python -m pip install --require-hashes -r tests/requirements-lint.lock
```

## Make a change

1. Create a branch from `main`. Start its name with the work item or the type of change, for example `zer-33-baseline-source-ledger` or `fix/worker-status`.
2. Keep the change focused. Add or update a test when behavior changes.
3. Update the documentation that describes what you changed.
4. Write commits as [Conventional Commits](https://www.conventionalcommits.org): `type(scope): what changed`, for example `fix(gaia): handle empty log pages`. Common types are `feat`, `fix`, `docs`, `test`, `refactor`, `ci` and `chore`.

## Check your change

```bash
ruff check .
python -B tests/test_command_guards.py    # run the test files that cover your change
bash tests/shell/run.sh                   # after changing a shell script
```

For the Chaos Worker:

```bash
cd chaos-worker
gofmt -l .                                # prints nothing when the formatting is correct
go vet ./...
go test ./...
```

A new `tests/test_*.py` file must also be added to [`ci.yml`](workflows/ci.yml); a test fails if CI skips it.

## Files that must not change

Results of completed studies refer to exact file contents. Do not edit or reformat these without agreeing on it first:

- Recorded evidence in `docs/evidence/`.
- Measurement code in `agent-orchestrator/measurement/` and its tests, `tests/test_measurement_*.py`.
- The command guards: `command_guard.py` in Nemesis and Hephaestus, and `chaos-worker/internal/guard/`.
- The SQL injection fixture in `services/sqli-fixture/` and the executor in `chaos-worker/internal/attack/sqli*.go`.

Do not run a formatter over the whole repository. The linters only check.

## Open a pull request

1. Open it against `main` and fill in the template. Say what you tested and what you did not.
2. Make sure CI passes.
3. Wait for a maintainer's review. Pull requests are merged with a merge commit.

## Safety

- Never commit credentials, `.env` files or Terraform state.
- Run the fault-injection tools only in an isolated local cluster that you own.
- Do not add payloads or targets beyond the locked scenario.
