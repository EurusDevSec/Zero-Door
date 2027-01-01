import os
import json
import uuid
import asyncio
import logging
import threading
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from kafka import KafkaConsumer, KafkaProducer  # noqa: F401 - tests patch KafkaConsumer to prove it is never used

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from event_pipeline.client import Client
from event_pipeline.adapters import RulesConsumer
from event_pipeline.formal_config import rules_options_from_env
from hephaestus.command_guard import ModeGate, GuardedRules
from nemesis.command_guard import CommandGuard, Refused, strict_json, fields

# ---- Logging ----
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - [%(levelname)s] - %(message)s"
)
logger = logging.getLogger("hephaestus-agent")

# ---- Configuration ----
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka.zero-door.svc.cluster.local:9092")

app = FastAPI(title="Hephaestus Agent — Guarded Decision Consumer")
r1_client = Client.from_env("decision_rules")

# ---- Kafka connection ----
# Nothing is published. The connection only answers kafka_connected in /healthz, which
# verify-local-lab.sh --check agents requires of every agent.
kafka_producer: Optional[KafkaProducer] = None
kafka_producer_lock = threading.Lock()


def get_kafka_producer() -> Optional[KafkaProducer]:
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
                logger.error(f"Failed to initialise Kafka producer: {e}")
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


# ---- Decision matrix ----
# Maps (alert_type, severity) → proposed action. A proposal is recorded, never executed here.
DECISION_MATRIX = {
    ("HIGH_CPU",        "WARNING"):  "SCALE_UP",
    ("HIGH_CPU",        "CRITICAL"): "RESTART",
    ("HIGH_MEMORY",     "WARNING"):  "RESTART",
    ("HIGH_MEMORY",     "CRITICAL"): "RESTART",
    ("LOW_CPU",         "INFO"):     "SCALE_DOWN",
    ("HIGH_ERROR_RATE", "WARNING"):  "SCALE_UP",
    ("HIGH_ERROR_RATE", "CRITICAL"): "ROLLBACK",
    ("POD_CRASH",       "WARNING"):  "RESTART",
    ("POD_CRASH",       "CRITICAL"): "RESTART",
    ("HIGH_LATENCY",    "WARNING"):  "SCALE_UP",
    ("HIGH_LATENCY",    "CRITICAL"): "SCALE_UP",
    ("SUSPICIOUS_LOG",  "CRITICAL"): "BLOCK_IP",
}


def decide_action(alert_type: str, severity: str) -> Optional[str]:
    """Pick the proposed action from the decision matrix."""
    action = DECISION_MATRIX.get((alert_type, severity))
    if not action:
        # Fallback: try with WARNING severity
        action = DECISION_MATRIX.get((alert_type, "WARNING"))
    return action


# ============================================================
# R1 decision consumer
# ============================================================

consumer_task = None
consumer_state = {"status": "NOT_STARTED", "durability": "NOT_CONFIGURED"}


def _kafka_consumer_thread(stop=None):
    """
    One owner constructs, polls and closes the decision outbox off the event loop.
    No action executor is enabled here.
    """
    if r1_client:
        state_path = os.getenv("ZD_RULES_STATE_FILE")
        if not state_path or state_path == ":memory:":
            consumer_state.update(status="FAILED", last_error="DECISION_STATE_REQUIRED", durability="NOT_CONFIGURED")
            logger.error("Decision consumer requires an explicit mounted ZD_RULES_STATE_FILE; not started.")
            return
        try:
            adapter = RulesConsumer(r1_client, decide_action, journal_path=state_path,
                                    **rules_options_from_env(r1_client))
        except Exception as error:
            consumer_state.update(status="FAILED", last_error=type(error).__name__)
            logger.error("Decision state unavailable: %s", type(error).__name__)
            return
        # Opt-in: in B2 the rules decide an alert only after llm_decider recorded that the model gave no usable answer.
        rules = GuardedRules(r1_client, adapter, fallback=os.getenv("ZD_RULES_FALLBACK") == "1")
        audited = None
        stop = stop or threading.Event()
        try:
            while not stop.is_set():
                try:
                    rules.poll()
                    consumer_state.update(status="RUNNING", last_error=None, **adapter.journal.summary())
                    if rules.skipped != audited:
                        audited = rules.skipped
                        if audited is not None:
                            audit_refusal("consumer", "AUTO_DECISION_DISABLED_FOR_GROUP",
                                          {"run_id": r1_client.run, "trial_id": r1_client.trial, "group": audited})
                except Exception as error:
                    consumer_state.update(status="UNAVAILABLE", last_error=type(error).__name__,
                                          **adapter.journal.summary())
                    logger.error("R1 O consumer unavailable: %s", type(error).__name__)
                stop.wait(1)
        finally:
            adapter.close()
            consumer_state["status"] = "STOPPED"
        return
    logger.warning("Legacy Kafka healing disabled; no authenticated R1 client configured.")


async def alert_consumer_loop():
    """Cancel cooperatively and join the owner before FastAPI shutdown completes."""
    stop = threading.Event()
    t = threading.Thread(target=_kafka_consumer_thread, args=(stop,))
    t.start()
    try:
        while t.is_alive():
            await asyncio.sleep(0.05)
    finally:
        stop.set()
        while t.is_alive():
            await asyncio.sleep(0.05)
        t.join()


# ============================================================
# FastAPI lifecycle & REST API
# ============================================================

@app.on_event("startup")
async def startup_event():
    global consumer_task
    if r1_client:
        consumer_task = asyncio.create_task(alert_consumer_loop())
        logger.info("R1 O decision transport started; guard/executor not enabled.")
        return
    logger.warning("Legacy startup disabled; no Kubernetes or Kafka client initialized.")


@app.on_event("shutdown")
async def shutdown_event():
    if consumer_task is not None:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
    await asyncio.to_thread(close_kafka_producer)


@app.get("/")
def root():
    return {
        "status": "UP",
        "agent":  "hephaestus",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/healthz")
def healthz():
    if r1_client:
        return {"status": "UP", "transport": "r1-o-gateway", "kafka_connected": None,
                "k8s_connected": False, "execution": "DISABLED_PENDING_GUARD",
                "consumer": dict(consumer_state)}
    return {"status": "UP", "k8s_connected": False, "kafka_connected": kafka_ready()}


@app.middleware("http")
async def command_boundary(request: Request, call_next):
    if request.method == "POST":
        try:
            guard = CommandGuard.from_env()
            request.state.operator = guard.authorize(request.headers.get("Authorization"), purpose="heal-operator")
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > 16384:
                    raise Refused("PAYLOAD_SIZE", 413)
            request.state.command_body = strict_json(bytes(raw) or b"{}")
            request.state.command_guard = guard
        except Refused as error:
            logger.warning("Command refused: %s", error.reason)
            return JSONResponse({"detail": error.reason}, status_code=error.status)
    return await call_next(request)


# Tests only. Production R1 never assigns an executor (no environment variable or config reads it),
# so every admitted proposal ends in R1_EXECUTOR_DISABLED; a test sets a fake to prove the path is live.
R1_EXECUTOR = None


def decision_claim_id(decision_id):
    """Ledger IDs are UUID4 strings: derive one from dec_<32 hex>. The claim digest keeps the full
    decision_id, so two decisions mapping to one ID are refused (ID_CONFLICT), never merged."""
    return str(uuid.UUID(hex=decision_id[4:], version=4))


def recorded_decisions(decision_id):
    return [r["envelope"] for r in r1_client.records() if r["envelope"].get("decision_id") == decision_id
            and r["envelope"].get("event_type") == "DECISION"]


def audit_refusal(route, reason, context):
    # Operational audit (log), not an O event: B0 forbids even GUARD_VERDICT (contract 7.4).
    logger.warning("MODE_AUDIT %s", json.dumps({"route": route, "reason": reason, "context": context}, sort_keys=True))


@app.post("/heal/trigger")
async def manual_heal(request: "Request" = None):
    # Compatibility with direct offline callers: no Request is never an authorization.
    if request is None or not hasattr(request, "state") or not r1_client:
        raise HTTPException(status_code=409, detail="R1_EXECUTOR_DISABLED")
    context = None
    try:
        body = request.state.command_body
        fields(body, {"decision_id"})
        context = await asyncio.to_thread(r1_client.context)
        context = {key: context.get(key) for key in ("run_id", "trial_id", "group")}
        if context["run_id"] != r1_client.run or context["trial_id"] != r1_client.trial:
            raise Refused("RUN_CONTEXT", 409)
        if context != request.state.command_guard.policy["context"]:
            raise Refused("RUN_CONTEXT", 409)
        # Only authenticated gateway records can supply a proposal, never a request's source label.
        found = await asyncio.to_thread(recorded_decisions, body["decision_id"])
        if len(found) != 1:
            raise Refused("DECISION_MISSING_OR_AMBIGUOUS", 409)
        decision = found[0]
        if context["group"] != "BM":
            raise Refused("MANUAL_GROUP_REQUIRED", 409)
        executor = None
        if R1_EXECUTOR is not None:
            ledger, key = request.state.command_guard.ledger(), decision_claim_id(body["decision_id"])

            def once(proposal):
                # One action per operator decision: a replayed trigger returns the first outcome.
                previous = ledger.claim(key, {"path": "/heal/trigger", "decision_id": body["decision_id"], "context": context})
                if previous is not None:
                    return previous
                result = R1_EXECUTOR(proposal)
                ledger.complete(key, result)
                return result
            executor = once
        # Production R1 has no executor: a valid proposal is admitted and then refused (R1_EXECUTOR_DISABLED).
        return ModeGate.dispatch(context, decision, decision["source_component"], "OPERATOR", executor=executor)
    except Refused as error:
        audit_refusal("/heal/trigger", error.reason, context)
        raise HTTPException(error.status, error.reason)


@app.post("/experiment/reset")
def experiment_reset():
    # Both R1 and legacy callers must use a separately authorized harness operation.
    raise HTTPException(status_code=409, detail="R1 reset belongs to the harness; no executor is enabled")
