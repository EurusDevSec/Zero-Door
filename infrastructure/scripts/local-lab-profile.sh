#!/usr/bin/env bash
set -euo pipefail
case "${1:---help}" in
  -h|--help) printf '%s\n' 'Usage: bash infrastructure/scripts/local-lab-profile.sh status|lab|measurement|offline' 'lab: one replica per Boutique service, Grafana off, shared agents off.' 'measurement: same baseline, Grafana on; controlled actors remain the responsibility of each runbook.' 'offline: stop only the existing zero-door k3d containers; preserve all data.'; exit 0 ;;
esac
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/lib/common.sh"
zd_require docker
zd_docker_guard
zd_python
"$ZD_PYTHON" "$(zd_path "$ZD_INFRA/scripts/local_lab_profile.py")" "$@"
