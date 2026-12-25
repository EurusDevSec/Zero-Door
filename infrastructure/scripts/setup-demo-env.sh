#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    printf '%s\n' 'Usage: bash infrastructure/scripts/setup-demo-env.sh' \
        'Creates .venv-demo for start-demo.sh and installs hash-pinned packages from PyPI into it.' \
        'Needs Python 3.11 or 3.12 (set PYTHON to choose one). Does not touch Docker, the cluster or global packages.'
    exit 0
fi
[[ $# == 0 ]] || { printf 'Unknown argument: %s\n' "$1" >&2; exit 2; }
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/lib/common.sh"
zd_python
"$ZD_PYTHON" -c 'import sys; sys.exit(sys.version_info[:2] not in ((3, 11), (3, 12)))' ||
    zd_die 'Python 3.11 or 3.12 is required. Set PYTHON to its executable.'
"$ZD_PYTHON" -m venv "$(zd_path "$ZD_ROOT/.venv-demo")"
venv_python="$ZD_ROOT/.venv-demo/bin/python"
[[ -f $venv_python ]] || venv_python="$ZD_ROOT/.venv-demo/Scripts/python.exe"
"$venv_python" -m pip install --require-hashes -r "$(zd_path "$ZD_INFRA/scripts/requirements-demo.lock")"
zd_log 'Demo environment ready. Next: bash start-demo.sh --agents'
