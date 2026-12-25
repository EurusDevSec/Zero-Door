#!/usr/bin/env bash
set -euo pipefail
install_deps=false
while (( $# )); do
    case $1 in
        --help|-h)
            printf '%s\n' 'Usage: bash infrastructure/scripts/setup-phase5.sh [--install-deps]' \
                'Default: health checks and foreground HTTP port-forwards only; no attacks or pip install.' \
                '--install-deps creates/uses .venv-experiments, never global pip.' \
                'The legacy E1 runner is archived in docs/archive/legacy-2026-07 and cannot be started from here.'
            exit 0 ;;
        --skip-experiments) shift ;; # Accepted for old commands: nothing runs by default.
        --install-deps) install_deps=true; shift ;;
        *) printf 'Unknown argument: %s\n' "$1" >&2; exit 2 ;;
    esac
done
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/lib/common.sh"
zd_require curl
zd_preflight
if $install_deps; then
    zd_python
    "$ZD_PYTHON" -m venv "$(zd_path "$ZD_ROOT/.venv-experiments")"
    if [[ -f $ZD_ROOT/.venv-experiments/Scripts/python.exe ]]; then
        ZD_PYTHON="$ZD_ROOT/.venv-experiments/Scripts/python.exe"
    elif [[ -f $ZD_ROOT/.venv-experiments/bin/python ]]; then
        ZD_PYTHON="$ZD_ROOT/.venv-experiments/bin/python"
    else
        zd_python
    fi
    "$ZD_PYTHON" -m pip install -r "$(zd_path "$ZD_INFRA/scripts/requirements-experiments.txt")"
fi
zd_forwards_init
zd_forward zero-door hephaestus 9091:8000
zd_forward zero-door nemesis 9092:8000
zd_forward monitoring prometheus-operated 9090:9090
zd_wait_http http://127.0.0.1:9091/healthz
zd_wait_http http://127.0.0.1:9092/healthz
zd_wait_http http://127.0.0.1:9090/-/ready
zd_log 'HTTP checks passed. No experiment was triggered.'
zd_supervise_forwards
