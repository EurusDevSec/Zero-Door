import os
import sys
import math
from pathlib import Path
import json
import asyncio
import logging
import threading
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from kafka import KafkaProducer, KafkaConsumer
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nemesis.command_guard import CommandGuard, Refused, strict_json, sign, identifier
from nemesis.measurement_view import ResultError, ResultsStore, authorize_reader

# ---- Logging Buffer for Dashboard ----
NEMESIS_LOG_BUFFER = []

class BufferHandler(logging.Handler):
    def emit(self, record):
        try:
            msg = self.format(record)
            NEMESIS_LOG_BUFFER.insert(0, msg)
            if len(NEMESIS_LOG_BUFFER) > 50:
                NEMESIS_LOG_BUFFER.pop()
        except Exception:
            self.handleError(record)

# ---- Logging ----
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - [%(levelname)s] - %(message)s"
)
logger = logging.getLogger("nemesis-agent")

# Attach buffer handler to catch logs in memory
buf_handler = BufferHandler()
buf_handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - [%(levelname)s] - %(message)s"))
logger.addHandler(buf_handler)

# ---- Configuration ----
KAFKA_BOOTSTRAP_SERVERS   = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka.zero-door.svc.cluster.local:9092")
KAFKA_COMMANDS_TOPIC      = os.getenv("KAFKA_COMMANDS_TOPIC", "attack.commands")
KAFKA_RESULTS_TOPIC       = os.getenv("KAFKA_RESULTS_TOPIC", "attack.results")
KAFKA_GROUP_ID            = os.getenv("KAFKA_GROUP_ID", "nemesis-group")
PROMETHEUS_URL            = os.getenv("PROMETHEUS_URL", "http://prometheus-kube-prometheus-prometheus.monitoring.svc.cluster.local:9090")

app = FastAPI(title="Nemesis Agent — Guarded Fault Commands")

# ---- Kafka clients ----
kafka_producer: Optional[KafkaProducer] = None
kafka_producer_lock = threading.Lock()


def get_kafka_producer() -> KafkaProducer:
    global kafka_producer
    with kafka_producer_lock:
        if kafka_producer is None:
            try:
                kafka_producer = KafkaProducer(
                    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
                    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                    acks="all",
                    retries=3,
                    request_timeout_ms=10000,
                )
                logger.info("Kafka producer initialized.")
            except Exception as e:
                logger.error(f"Failed to initialize Kafka producer: {e}")
        return kafka_producer


def kafka_ready() -> bool:
    """Report what is known now. A missing connection is retried in the background, so a probe never waits for Kafka."""
    if kafka_producer is None and not kafka_producer_lock.locked():
        threading.Thread(target=get_kafka_producer, daemon=True).start()
    return kafka_producer is not None


def close_kafka_producer():
    global kafka_producer
    with kafka_producer_lock:
        producer, kafka_producer = kafka_producer, None
    if producer is not None:
        producer.close(timeout=5)


# ---- Attack result consumer loop ----

async def consume_results_loop():
    """Keep blocking Kafka I/O off FastAPI's event loop, with one consumer owner."""
    logger.info("Starting Kafka results consumer loop...")
    stop = threading.Event()

    def run_consumer():
        # KafkaConsumer is not thread-safe: construct, poll and close on this worker.
        while not stop.is_set():
            consumer = None
            try:
                consumer = KafkaConsumer(
                    KAFKA_RESULTS_TOPIC,
                    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
                    group_id=KAFKA_GROUP_ID,
                    auto_offset_reset="latest",
                    value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                    consumer_timeout_ms=1000,
                )
                while not stop.is_set():
                    try:
                        records = consumer.poll(timeout_ms=1000)
                        for batch in records.values():
                            for msg in batch:
                                result = msg.value
                                status = result.get("status", "UNKNOWN")
                                cmd_id = result.get("commandId", "?")
                                atype = result.get("attackType", "?")
                                dur_ms = result.get("duration", 0)
                                details = result.get("details", {})
                                log_fn = logger.info if status == "SUCCESS" else logger.warning
                                log_fn(f"[RESULT] commandId={cmd_id} type={atype} status={status} "
                                       f"durationMs={dur_ms} details={details}")
                    except Exception as e:
                        logger.error(f"Error in results consumer: {e}")
                        stop.wait(1)
            except Exception as e:
                logger.error(f"Failed to initialize results consumer: {e}")
                stop.wait(1)
            finally:
                if consumer is not None:
                    try:
                        consumer.close()
                    except Exception as e:
                        logger.error(f"Error closing results consumer: {e}")

    worker = asyncio.create_task(asyncio.to_thread(run_consumer))
    try:
        await asyncio.shield(worker)
    finally:
        stop.set()
        # Do not close the consumer concurrently with an outstanding poll.
        await worker


# ---- FastAPI startup ----

results_task = None


@app.on_event("startup")
async def startup_event():
    global results_task
    results_task = asyncio.create_task(consume_results_loop())
    logger.info("Nemesis Agent started. Results consumer loop running.")


@app.on_event("shutdown")
async def shutdown_event():
    if results_task is not None:
        results_task.cancel()
        await asyncio.gather(results_task, return_exceptions=True)
    await asyncio.to_thread(close_kafka_producer)


# ---- REST API Endpoints ----

@app.get("/")
def root():
    return {
        "status": "UP",
        "agent": "nemesis",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/healthz")
def healthz():
    return {
        "status": "UP",
        "kafka_connected": kafka_ready(),
    }


@app.middleware("http")
async def command_boundary(request: Request, call_next):
    if request.url.path.startswith("/api/results"):
        # S results: read-only, and only with the separate results-reader key. The operator key is
        # refused here, so the O console cannot open labels or scores while a run is in progress.
        if request.method != "GET":
            return JSONResponse({"detail": "READ_ONLY"}, status_code=405, headers=NO_STORE)
        try:
            authorize_reader(request.headers.get("Authorization"))
        except Refused as error:
            return JSONResponse({"detail": error.reason}, status_code=error.status, headers=NO_STORE)
        return await call_next(request)
    if request.method == "GET" and (request.url.path.startswith("/api/") or request.url.path == "/attack/status"):
        try:
            CommandGuard.from_env().authorize(request.headers.get("Authorization"))
        except Refused as error:
            return JSONResponse({"detail": error.reason}, status_code=error.status)
    if request.method == "POST":
        try:
            guard = CommandGuard.from_env()
            request.state.operator = guard.authorize(request.headers.get("Authorization"))
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 16384:
                    raise Refused("PAYLOAD_SIZE", 413)
            request.state.command_body = strict_json(bytes(body) or b"{}")
            request.state.command_guard = guard
            # All legacy writes are covered, including reset/chat routes.
            if request.url.path not in {"/attack/trigger", "/attack/llm-plan", "/api/chat/clear"}:
                raise Refused("RESET_REQUIRES_HARNESS", 409)
        except Refused as error:
            logger.warning("Command refused: %s", error.reason)
            return JSONResponse({"detail": error.reason}, status_code=error.status)
    response = await call_next(request)
    if request.url.path.startswith("/dashboard"):
        # Revalidate pages/scripts on every load (ETag/304), so a browser never runs an old KPI script.
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.post("/attack/trigger", summary="Submit an authenticated bounded command")
def trigger_attack(request: Request):
    ledger, claimed, sent = None, False, False
    try:
        guard = request.state.command_guard
        guard.enabled()
        request_id = identifier(request.headers.get("Idempotency-Key"))
        command = guard.command(request.state.command_body, request_id)
        key = guard.signer()  # Validate before taking a durable claim.
        ledger = guard.ledger()
        previous = ledger.claim(request_id, {"path": request.url.path, "body": request.state.command_body, "policy": guard.policy})
        if previous is not None:
            if previous.get("status") == "REFUSED":
                raise Refused(previous["reason"], previous["http_status"])
            return previous
        claimed = True
        producer = get_kafka_producer()
        if producer is None:
            raise Refused("PRODUCER_UNAVAILABLE", 503)
        envelope = sign(command, key)
        # A send invocation is the uncertainty boundary, even if it raises.
        sent = True
        producer.send(KAFKA_COMMANDS_TOPIC, envelope).get(timeout=10)
        result = {"status": "PUBLISHED", "commandId": command["commandId"]}
        ledger.complete(request_id, result)
        return result
    except Refused as error:
        if sent:
            logger.error("Command outcome unknown after send: %s", error.reason)
            raise HTTPException(503, "OUTCOME_UNKNOWN")
        if claimed and not sent:
            try:
                ledger.complete(request_id, {"status": "REFUSED", "reason": error.reason, "http_status": error.status, "commandId": request_id})
            except Refused:
                raise HTTPException(503, "OUTCOME_UNKNOWN")
        logger.warning("Command refused: %s", error.reason)
        raise HTTPException(error.status, error.reason)
    except Exception as error:
        if claimed and not sent:
            try:
                ledger.complete(request_id, {"status": "REFUSED", "reason": "PRE_PUBLISH_FAILED", "http_status": 503, "commandId": request_id})
            except Refused:
                raise HTTPException(503, "OUTCOME_UNKNOWN")
            logger.error("Command refused before send: %s", type(error).__name__)
            raise HTTPException(503, "PRE_PUBLISH_FAILED")
        logger.error("Command outcome unknown: %s", type(error).__name__)
        raise HTTPException(503, "OUTCOME_UNKNOWN")


@app.post("/attack/llm-plan", summary="Disabled: no model writes a benchmark scenario")
def llm_attack_plan(request: Request):
    try:
        guard = request.state.command_guard
        guard.enabled()
        guard.allow_model()
    except Refused as error:
        logger.warning("Command refused: %s", error.reason)
        raise HTTPException(error.status, error.reason)
    # There is no planner behind the guard, so a guard that lets this pass still gets a refusal.
    raise HTTPException(409, "BENCHMARK_SCENARIO_LLM_DISABLED")


@app.get("/attack/status", summary="Check pending and recent attack results")
def attack_status():
    """Returns a brief status summary (placeholder — full tracking via Kafka logs)."""
    return {
        "message": "Use Kafka topic 'attack.results' or check Grafana/Elasticsearch for detailed attack results.",
        "kafkaResultsTopic": KAFKA_RESULTS_TOPIC,
        "kafkaCommandsTopic": KAFKA_COMMANDS_TOPIC,
    }


# ---- Dashboard Support REST APIs ----

def get_service_name(pod_name: str) -> str:
    if "-stress-" in pod_name:
        return pod_name.split("-stress-")[0]
    parts = pod_name.split("-")
    if len(parts) >= 3:
        return "-".join(parts[:-2])
    return pod_name


DASHBOARD_SERVICES = ("frontend", "cartservice", "productcatalogservice", "currencyservice", "checkoutservice",
                      "redis-cart", "shippingservice", "paymentservice", "emailservice")
NO_STORE = {"Cache-Control": "no-store"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sample_value(result):
    """A finite Prometheus sample value, or None: an unparsable sample is no data, never 0."""
    try:
        value = float(result.get("value", [None, None])[1])
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    return value if math.isfinite(value) else None


@app.get("/api/status", summary="Live O telemetry: replicas and CPU per service, with the source state")
async def get_api_status():
    # null is no data for that service; 0 is reported only when Prometheus answered 0.
    services_status = {name: {"replicas": None, "cpu": None} for name in DASHBOARD_SERVICES}
    errors = []
    queries = {
        "replicas": 'kube_deployment_status_replicas{namespace="target-app"}',
        "cpu": 'sum(rate(container_cpu_usage_seconds_total{namespace="target-app", container!="", container!="POD"}[2m])) by (pod)',
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            for name, query in queries.items():
                r = await client.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": query})
                if r.status_code != 200:
                    errors.append(f"{name.upper()}_HTTP_{r.status_code}")
                    continue
                try:
                    results = r.json().get("data", {}).get("result", [])
                except (ValueError, AttributeError):
                    errors.append(f"{name.upper()}_MALFORMED")
                    continue
                for res in results if isinstance(results, list) else []:
                    value = sample_value(res) if isinstance(res, dict) else None
                    if value is None:
                        continue
                    labels = res.get("metric") if isinstance(res.get("metric"), dict) else {}
                    if name == "replicas":
                        if labels.get("deployment") in services_status:
                            services_status[labels["deployment"]]["replicas"] = int(value)
                    else:
                        svc_name = get_service_name(str(labels.get("pod") or ""))
                        if svc_name in services_status:
                            services_status[svc_name]["cpu"] = (services_status[svc_name]["cpu"] or 0.0) + value
    except Exception as e:
        logger.warning("Error querying Prometheus for dashboard: %s", type(e).__name__)
        errors.append("UPSTREAM_UNREACHABLE")
    state = "OK" if not errors else "PARTIAL" if len(errors) < len(queries) and "UPSTREAM_UNREACHABLE" not in errors else "ERROR"
    return {"services": services_status,
            "source": {"name": "prometheus", "status": state, "errors": errors, "fetched_at": utc_now(),
                       "note": "live O telemetry, not a KPI"}}


@app.get("/api/logs", summary="Recent Nemesis log lines")
async def get_api_logs():
    logs = []
    for log in NEMESIS_LOG_BUFFER:
        if len(log) > 24:
            logs.append({
                "timestamp": log[:19].replace(" ", "T") + "Z",
                "message": log[24:]
            })

    logs.sort(key=lambda x: x["timestamp"], reverse=True)  # newest first
    # Operational text only: not KPI evidence and not LLM decisions.
    return {"logs": logs[:50], "sources": {"nemesis": "OK"}, "fetched_at": utc_now()}


@app.get("/api/chat", summary="Decision reasoning stream: unavailable in R1")
async def get_api_chat():
    # The former stream wrote fixed sentences from heal history and CPU readings and showed them as
    # agent reasoning. R1 has no LLM decision producer, so nothing is shown and nothing is generated.
    return {"chat": [], "status": "UNAVAILABLE", "reason": "NO_DECISION_PRODUCER_IN_R1",
            "note": "no AI reasoning is generated or replayed; decisions are read from scored results only"}


@app.post("/api/chat/clear", summary="Compatibility no-op: there is no reasoning history to clear")
def clear_reasoning_chat():
    return {"status": "UNAVAILABLE", "reason": "NO_DECISION_PRODUCER_IN_R1"}


@app.post("/api/reset", summary="Reset experiment and clean log buffers")
async def api_reset():
    # No proxy using an operator's token as Hephaestus authority, and no false success.
    raise HTTPException(409, "RESET_REQUIRES_HARNESS")


# ---- S results: registered runs only, read-only (nemesis/measurement_view.py) ----

def result_error(error):
    # Reason codes only: no filesystem path, key or exception text leaves the server.
    return JSONResponse({"detail": error.reason}, status_code=error.status, headers=NO_STORE)


@app.get("/api/results/runs", summary="Registered, closed runs with scorer artifacts")
def results_runs():
    try:
        return JSONResponse({"runs": ResultsStore.from_env().runs(), "checked_at": utc_now()}, headers=NO_STORE)
    except ResultError as error:
        return result_error(error)


@app.get("/api/results/runs/{run_id}", summary="KPI view of one registered run, passed through from score.json")
def results_run(run_id: str):
    try:
        view = ResultsStore.from_env().view(run_id)
    except ResultError as error:
        return result_error(error)
    view["served_at"] = utc_now()
    return JSONResponse(view, headers=NO_STORE)


@app.get("/api/results/runs/{run_id}/files/{name}", summary="The same export files the view was read from")
def results_file(run_id: str, name: str):
    try:
        data, digest = ResultsStore.from_env().file(run_id, name)
    except ResultError as error:
        return result_error(error)
    media = "application/json" if name.endswith(".json") else "text/csv; charset=utf-8"
    return Response(content=data, media_type=media, headers=dict(NO_STORE, **{
        "X-ZD-SHA256": digest, "Content-Disposition": f'attachment; filename="{run_id}-{name}"'}))


# ---- Mount Dashboard Static Files ----
app.mount("/dashboard", StaticFiles(directory=Path(__file__).resolve().parent / "static", html=True), name="dashboard")
