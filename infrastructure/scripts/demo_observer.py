"""Host-only Cloudscape view for the measurement profile (shared agents scaled to zero)."""
import asyncio
import json
import math
import sys
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from local_lab_profile import APPS, ROOT

STATIC = ROOT / "agent-orchestrator/nemesis/static"
DISPLAY = ROOT / "local-evidence/ZER-28/agent-demo/latest.json"
CHAIN = DISPLAY.with_name("chain.json")
CHECKOUT = DISPLAY.with_name("checkout.json")
FOLLOWUP = DISPLAY.with_name("checkout-followup.json")
AGENTS_ONLY = __name__ == "__main__" and sys.argv[1:] == ["--agents"]
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
QUERIES = {
    "ready": 'kube_deployment_status_replicas_ready{namespace="target-app"}',
    "cpu": 'sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="target-app",container!="",container!="POD"}[2m]))',
    "requests": 'sum(traefik_service_requests_total{service="target-app-frontend-80@kubernetes"})',
    "nodes": 'sum(kube_node_status_condition{condition="Ready",status="true"})',
    "kafka": 'max(up{job="kafka-jmx-metrics"})',
}


async def query(client, expr):
    try:
        response = await client.get("http://127.0.0.1:9090/api/v1/query", params={"query": expr})
        doc = response.raise_for_status().json()
        rows = doc["data"]["result"]
        if doc["status"] != "success" or not isinstance(rows, list):
            return []
        out = []
        for row in rows:
            value = float(row["value"][1])
            if math.isfinite(value) and value >= 0 and isinstance(row["metric"], dict):
                out.append((row["metric"], value))
        return out
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError, OverflowError):
        return []


async def probe(client, path):
    try:
        response = await client.get("http://127.0.0.1:" + path)
        if response.status_code != 200:
            return False
        return path.startswith("18080/") or response.json().get("database") == "ok"
    except (httpx.HTTPError, ValueError, AttributeError):
        return False


async def collect(client):
    *results, boutique, grafana = await asyncio.gather(
        *(query(client, expr) for expr in QUERIES.values()),
        probe(client, "18080/_healthz"), probe(client, "3000/api/health"))
    series = dict(zip(QUERIES, results))
    services = {name: {"replicas": None, "cpu": None} for name in APPS}
    for labels, value in series["ready"]:
        name = labels.get("deployment")
        if isinstance(name, str) and name in services and value.is_integer():
            services[name]["replicas"] = int(value)
    for labels, value in series["cpu"]:
        name = str(labels.get("pod", "")).rsplit("-", 2)[0]
        if name in services:
            services[name]["cpu"] = (services[name]["cpu"] or 0) + value
    missing = [name for name, rows in series.items() if not rows]
    complete = all(None not in svc.values() for svc in services.values())
    status = "ERROR" if not any(results) else "OK" if complete and not missing else "PARTIAL"
    scalars = {k: series[k][0][1] if len(series[k]) == 1 else None for k in ("requests", "nodes", "kafka")}
    return {**scalars, "services": services, "boutique": boutique, "grafana": grafana,
            "source": {"status": status, "fetched_at": datetime.now(timezone.utc).isoformat()}}


@app.get("/api/observation")
async def observation(request: Request):
    # No CORS. A cross-origin page cannot trigger arbitrary probes with a simple GET.
    if AGENTS_ONLY or request.headers.get("x-zd-view") != "observation":
        raise HTTPException(403)
    async with httpx.AsyncClient(trust_env=False, timeout=3, follow_redirects=False) as client:
        return JSONResponse(await collect(client), headers=HEADERS)


@app.get("/api/agents")
async def agents(request: Request, chain: bool = False, checkout: bool = False):
    if request.headers.get("x-zd-view") != "observation":
        raise HTTPException(403)
    try:
        data = json.loads((CHECKOUT if checkout else CHAIN if chain else DISPLAY).read_bytes())
    except FileNotFoundError:
        return JSONResponse(None, headers=HEADERS)
    if data.get("benchmark_eligible") is not False or len(data["steps"]) > 14:
        raise HTTPException(409)
    summary = {k: data[k] for k in ("run", "started", "updated", "model", "calls", "tokens", "state")}
    if checkout:
        if data.get("scenario") != "checkout":
            raise HTTPException(409)
        summary.update(scenario="checkout",single=data.get("single") is True,platform="k3d",event=data.get("event"),
                       metrics={k:data["metrics"].get(k) for k in ("control","decision","verified","symptom")})
        if data["state"] == "STOP" and FOLLOWUP.exists():
            note = json.loads(FOLLOWUP.read_bytes())
            if (note["run"],note["event"]) == (data["run"],data.get("event")):
                summary["followup"] = {k:note[k] for k in ("after_ready","confirmed","initial_status")}
    elif chain:
        summary.update(platform="k3d",event=data.get("event"))
    summary["steps"] = [{k: row[k] for k in ("stage", "label", "detail")} for row in data["steps"]]
    return JSONResponse(summary, headers=HEADERS)


@app.get("/dashboard/")
async def dashboard():
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    mode = "agents" if AGENTS_ONLY else "observer"
    return HTMLResponse(page.replace('data-view="operator"', f'data-view="{mode}"'), headers=HEADERS)


@app.get("/dashboard/{asset}")
async def asset_file(asset: str):
    if asset not in ("style.css", "app.js"):
        raise HTTPException(404)
    return FileResponse(STATIC / asset, headers=HEADERS)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=9093, proxy_headers=False, access_log=False)
