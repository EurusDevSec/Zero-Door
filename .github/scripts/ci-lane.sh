#!/usr/bin/env bash
# Decide how much CI a change needs. Reads changed paths on stdin, one per line; prints "docs" or "full".
# "docs" only when every path is on the list below. Those files are not read by any test, build or scan
# in ci.yml, except links from the event contract, which the quick job checks on every run.
# Anything unknown, and an empty list, means "full".
set -euo pipefail

lane=full
while IFS= read -r path; do
    case "$path" in
        '') continue ;;
        # Inputs or products of the tests stay "full": docs/evidence, docs/design, docs/runbooks, docs/experiments.
        .agent/* | .claude/* | AGENTS.md | CLAUDE.md | README.md | LICENSE | .gitignore) lane=docs ;;
        docs/README.md | docs/archive/* | docs/delivery/* | docs/handoff/* | docs/research/* | docs/reviews/* | docs/study/*) lane=docs ;;
        .github/CONTRIBUTING.md | .github/PULL_REQUEST_TEMPLATE.md | .github/copilot-instructions.md) lane=docs ;;
        *) echo full; exit 0 ;;
    esac
done
echo "$lane"
