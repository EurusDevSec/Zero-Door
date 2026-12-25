#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    printf '%s\n' 'Usage: bash start-demo.sh [--observe | --agents | --infer | --chain | --checkout | --checkout-ai | --nemesis-only]' \
        '--checkout-ai: one temporary checkout outage, AI only, up to two paid calls. Requires --observe.' \
        '--checkout: local teaching comparison, two temporary checkout outages and up to two paid calls. Requires --observe.' \
        '--chain: paid teaching run on the running measurement cluster with an isolated Kafka topic.' \
        '--agents: read-only Cloudscape agent viewer on :9093, no lab required.' \
        '--infer: paid, one teaching run with two model calls at most and an isolated Docker fixture.' \
        '--observe: read-only Cloudscape on :9093 for an existing measurement profile, no shared agents.' \
        'Checks existing services and runs localhost port-forwards in this terminal.' \
        'Does not deploy the lab. Ctrl+C stops only its own child processes.'
    exit 0
fi
if [[ $# == 1 && ( $1 == --agents || $1 == --infer || $1 == --chain || $1 == --checkout || $1 == --checkout-ai ) ]]; then
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
    export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 MSYS_NO_PATHCONV=1
    if [[ $1 == --agents ]]; then
        exec scratch/zer12/production-nemesis/Scripts/python.exe -B infrastructure/scripts/demo_observer.py --agents
    fi
    demo=demo_agents.py
    extra=()
    if [[ $1 == --chain ]]; then demo=demo_chain.py; fi
    if [[ $1 == --checkout ]]; then demo=demo_checkout.py; fi
    if [[ $1 == --checkout-ai ]]; then demo=demo_checkout.py; extra=(--single); fi
    exec doppler run --project zero-door --config dev --only-secrets OPENAI_API_KEY --no-fallback -- \
        scratch/zer12/production-hephaestus/Scripts/python.exe -B "infrastructure/scripts/$demo" "${extra[@]}"
fi
[[ $# == 0 || ( $# == 1 && ( $1 == --nemesis-only || $1 == --observe ) ) ]] || { printf 'Unknown argument\n' >&2; exit 2; }
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/infrastructure/scripts/lib/common.sh"
zd_require curl
if [[ ${1:-} == --observe ]]; then
    py=${PYTHON:-"$ZD_ROOT/scratch/zer12/production-nemesis/Scripts/python.exe"}
    "$py" -B -c 'import fastapi,httpx,uvicorn' || zd_die 'Set PYTHON to a Nemesis Python environment.'
    zd_preflight
    zd_forwards_init
    zd_forward monitoring prometheus-operated 9090:9090
    zd_forward monitoring prometheus-grafana 3000:80
    # Periodic health checks go straight to the frontend, outside the Traefik counter.
    zd_forward target-app frontend 18080:80
    zd_wait_http http://127.0.0.1:9090/-/ready
    zd_wait_http http://127.0.0.1:3000/api/health
    zd_wait_http http://127.0.0.1:8080/_healthz
    zd_wait_http http://127.0.0.1:18080/_healthz
    "$py" -B "$(zd_path "$ZD_INFRA/scripts/demo_observer.py")" &
    ZD_FORWARD_PIDS+=("$!")
    ZD_FORWARD_LOGS+=("/dev/null")
    zd_wait_http http://127.0.0.1:9093/dashboard/
    zd_log 'Cloudscape · http://127.0.0.1:9093/dashboard/ · read-only, Ctrl+C to stop observer and forwards.'
    zd_supervise_forwards
    exit 0
fi
zd_preflight
zd_forwards_init
zd_forward zero-door nemesis 9092:8000
if [[ ${1:-} != --nemesis-only ]]; then
    zd_forward zero-door hephaestus 9091:8000
    zd_forward monitoring prometheus-operated 9090:9090
    zd_forward monitoring prometheus-grafana 3000:80
fi
zd_wait_http http://127.0.0.1:9092/healthz
if [[ ${1:-} != --nemesis-only ]]; then
    zd_wait_http http://127.0.0.1:9091/healthz
    zd_wait_http http://127.0.0.1:9090/-/ready
    zd_wait_http http://127.0.0.1:3000/api/health
    zd_wait_http http://127.0.0.1:8080/
    zd_log 'HTTP checks passed: Boutique :8080, Hephaestus :9091, Prometheus :9090, Grafana :3000.'
fi
zd_log 'Nemesis HTTP check passed: http://127.0.0.1:9092/dashboard/'
zd_log 'HTTP success alone does not verify Kafka, an LLM call or purchase/recovery behavior.'
zd_supervise_forwards
