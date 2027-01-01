import os
import json
import re
import threading
import time
import asyncio
import logging
import uuid
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
import httpx
from elasticsearch import Elasticsearch
from kafka import KafkaProducer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from event_pipeline.client import Client
from event_pipeline.adapters import Detector
from gaia.cpu_rule import CpuRule

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - [%(levelname)s] - %(message)s")
logger = logging.getLogger("gaia-agent")

# Configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka.zero-door.svc.cluster.local:9092")
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus-kube-prometheus-prometheus.monitoring.svc.cluster.local:9090")
ELASTICSEARCH_URL = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch.monitoring.svc.cluster.local:9200")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "15"))
COOLDOWN_PERIOD = int(os.getenv("COOLDOWN_PERIOD", "60"))

app = FastAPI(title="Gaia Agent - Observer & Monitor")

# State store for deduplication
# Key: (affectedService, anomalyType, severity), Value: timestamp of last sent alert
alert_cooldowns: Dict[Tuple[str, str, str], float] = {}

LOG_QUERY_LIMIT = 50
SQLI_PATTERNS = ("UNION SELECT", "OR '1'='1")
# SQL ignores letter case. The word must end there, so prose such as "union selected" is not an attack.
SQLI_TEXT = re.compile("|".join(re.escape(pattern) + r"\b" for pattern in SQLI_PATTERNS), re.IGNORECASE)
LOG_PATTERNS = ("ERROR", "Exception", "OOMKilled") + SQLI_PATTERNS

# Clients
kafka_producer = None
kafka_producer_lock = threading.Lock()
es_client = None
r1_client = Client.from_env("detector")
r1_detector = Detector(r1_client) if r1_client else None
diagnosis_engine = diagnosis_journal = monitoring_task = flood_observer = sqli_observer = dashboard = None
low_cpu = None
cpu_rule = CpuRule()
diagnosis_tasks = set()
alert_lock = asyncio.Lock()  # Both polls publish from worker threads; the cooldowns and the detector take one at a time.
diagnosis_scheduled = 0
if r1_client:
    PROMETHEUS_URL = r1_client.url + "/prometheus"
    ELASTICSEARCH_URL = r1_client.url + "/elasticsearch"

def get_kafka_producer():
    if r1_client:
        return None  # R1 O agents have no direct path to the legacy H/O broker.
    global kafka_producer
    with kafka_producer_lock:
        if kafka_producer is None:
            try:
                kafka_producer = KafkaProducer(
                    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
                    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                    acks="all",
                    request_timeout_ms=5000,
                    retries=3
                )
                logger.info("Kafka Producer initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize Kafka Producer: {e}")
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

def get_es_client():
    global es_client
    if es_client is None:
        try:
            es_client = Elasticsearch(ELASTICSEARCH_URL, headers={"Authorization": "Bearer " + r1_client.token} if r1_client else None)
            # Ping to verify
            if es_client.ping():
                logger.info("Elasticsearch Client connected successfully.")
            else:
                logger.warning("Elasticsearch ping failed.")
                es_client = None
        except Exception as e:
            logger.error(f"Failed to connect to Elasticsearch: {e}")
            es_client = None
    return es_client

def send_system_log(level: str, message: str):
    if r1_client:
        logger.log(getattr(logging, level, logging.INFO), message)
        return
    producer = get_kafka_producer()
    log_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "gaia-agent",
        "level": level,
        "message": message
    }
    if producer:
        try:
            producer.send("system.logs", log_payload)
            logger.info(f"System log sent to Kafka: {message}")
        except Exception as e:
            logger.error(f"Failed to send system log to Kafka: {e}")
    else:
        logger.info(f"[Local Log - Kafka Offline] {level}: {message}")

def publish_alert(alert_type: str, service: str, metric_name: str, current_value: float, threshold: float, description: str, severity: str = "WARNING", suggested_action: str = "NONE"):
    now = time.time()
    # Severity is part of the key: a plain ERROR line (WARNING) must not silence an SQL injection (CRITICAL).
    cooldown_key = (service, alert_type, severity)
    
    # Deduplication check
    if cooldown_key in alert_cooldowns:
        last_sent = alert_cooldowns[cooldown_key]
        if now - last_sent < COOLDOWN_PERIOD:
            logger.info(f"Deduplicated alert '{alert_type}' for '{service}' (Cooldown active).")
            return

    if r1_detector:
        alert = (alert_type, service, metric_name, current_value, threshold, description, severity)
        detected = r1_detector.publish(*alert)
        if detected["payload"]["severity"] != severity:
            # The detector resent an older alert whose delivery was unknown; this one still has to go out.
            alert_cooldowns[(service, alert_type, detected["payload"]["severity"])] = now
            detected = r1_detector.publish(*alert)
        alert_cooldowns[cooldown_key] = now
        return detected
            
    alert_payload = {
        "alertId": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "type": alert_type,
        "source": "gaia-agent",
        "affectedService": service,
        "affectedNamespace": "target-app",
        "metric": metric_name,
        "currentValue": current_value,
        "threshold": threshold,
        "description": description,
        "suggestedAction": suggested_action
    }
    
    producer = get_kafka_producer()
    if producer:
        try:
            producer.send("monitoring.alerts", alert_payload)
            alert_cooldowns[cooldown_key] = now
            logger.warning(f"ALERT PUBLISHED to Kafka [Topic: monitoring.alerts]: {description}")
            send_system_log("WARNING", f"Alert triggered: {alert_type} on {service}. {description}")
        except Exception as e:
            logger.error(f"Failed to publish alert to Kafka: {e}")
    else:
        logger.warning(f"[Local Alert - Kafka Offline] {description}")

async def observe_alert(*args, log_evidence=None, **kwargs):
    """Publish detection first, off the event loop; bounded diagnosis tasks never delay the next poll."""
    global diagnosis_scheduled
    async with alert_lock:
        detected = await asyncio.to_thread(publish_alert, *args, **kwargs)
    if detected is None or diagnosis_engine is None:
        return detected
    if diagnosis_scheduled >= diagnosis_engine.adapter.budget.max_calls:
        logger.info("Gaia diagnosis run limit reached; detection remains recorded.")
        return detected
    from gaia.diagnosis import observation_valid
    p = detected["payload"]
    observation = observation_valid(detected, {"metric": {"name": p["metric"], "value": p["value"],
        "threshold": p["threshold"]}, "log": log_evidence})
    diagnosis_scheduled += 1
    task = asyncio.create_task(diagnosis_engine.analyze(observation["detection"], observation["evidence"]))
    diagnosis_tasks.add(task)
    def finished(task):
        diagnosis_tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.error("Gaia diagnosis record failed: %s", type(task.exception()).__name__)
    task.add_done_callback(finished)
    return detected


def get_service_name(pod: str, container: str) -> str:
    if not pod:
        return container
    if "-stress" in pod and not r1_client:
        return pod.split("-stress")[0]
    parts = pod.split("-")
    if len(parts) > 2:
        return "-".join(parts[:-2])
    return parts[0]

async def query_prometheus(client: httpx.AsyncClient, query: str):
    try:
        url = f"{PROMETHEUS_URL}/api/v1/query"
        response = await client.get(url, params={"query": query}, timeout=5.0,
                                    headers={"Authorization": "Bearer " + r1_client.token} if r1_client else None)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Prometheus query returned status {response.status_code}: {response.text}")
    except Exception as e:
        logger.error(f"Error querying Prometheus: {e}")
    return None

async def check_low_cpu(client, cpu_data):
    def value(data):
        """The number of a sum() query, 0.0 for no matching series, None when the query failed."""
        if not data or data.get("status") != "success":
            return None
        rows = data.get("data", {}).get("result", [])
        return float(rows[0]["value"][1]) if rows else 0.0
    config, cores = low_cpu.c, {}
    if cpu_data and cpu_data.get("status") == "success":
        for row in cpu_data.get("data", {}).get("result", []):
            labels = row.get("metric", {})
            if get_service_name(labels.get("pod"), labels.get("container")) == config["service"]:
                cores[labels.get("pod")] = cores.get(labels.get("pod"), 0.0) + float(row["value"][1])
    served, failed = [value(await query_prometheus(client, q)) for q in low_cpu.queries()]
    if failed is None:
        served = None  # unknown errors are not "no errors"
    share = low_cpu.observe(cores, served, failed, time.monotonic())
    if share is not None:
        await observe_alert(
            alert_type="LOW_CPU", service=config["service"], metric_name="cpu_usage_percent", current_value=share, threshold=50.0,
            description=f"All {config['replicas']} replicas of service '{config['service']}' together used {share}% of one replica's CPU limit, healthy, for {config['sustain_sec']} s.",
            severity="INFO", suggested_action="SCALE_DOWN")


async def poll_prometheus_metrics():
    logger.info("Starting Prometheus metrics polling...")
    # Building a client loads the CA bundle (about 0.16 s), so it stays off the event loop too.
    async with await asyncio.to_thread(httpx.AsyncClient) as client:
        # 1. Check CPU Spikes (group by pod and container to resolve container name overlap)
        cpu_data = await query_prometheus(client, cpu_rule.query)
        if cpu_data and cpu_data.get("status") == "success":
            results = cpu_data.get("data", {}).get("result", [])
            for res in results:
                pod = res.get("metric", {}).get("pod")
                container = res.get("metric", {}).get("container")
                val = float(res.get("value", [0, "0"])[1])
                
                service = get_service_name(pod, container)
                limit = cpu_rule.limit(service)
                threshold = limit * 0.8
                
                if val > threshold:
                    await observe_alert(
                        alert_type="HIGH_CPU",
                        service=service,
                        metric_name="cpu_usage_percent",
                        current_value=round(val / limit * 100, 2),
                        threshold=80.0,
                        description=f"CPU utilization of service '{service}' (pod '{pod}') is at {round(val / limit * 100, 1)}% (using {round(val, 3)} cores, limit is {limit} cores).",
                        severity="WARNING",
                        suggested_action="SCALE_UP"
                    )

        # 1b. Spare replicas (opt-in): needs CPU of every replica and proof that the service is healthy
        if low_cpu is not None:
            await check_low_cpu(client, cpu_data)

        # 2. Check Memory Spikes (group by pod and container)
        memory_query = 'sum(container_memory_working_set_bytes{namespace="target-app", container!=""}) by (pod, container)'
        mem_data = await query_prometheus(client, memory_query)
        if mem_data and mem_data.get("status") == "success":
            results = mem_data.get("data", {}).get("result", [])
            for res in results:
                pod = res.get("metric", {}).get("pod")
                container = res.get("metric", {}).get("container")
                val = float(res.get("value", [0, "0"])[1])
                
                service = get_service_name(pod, container)
                limit_bytes = 268435456  # 256Mi
                threshold_bytes = limit_bytes * 0.8
                
                if val > threshold_bytes:
                    await observe_alert(
                        alert_type="HIGH_MEMORY",
                        service=service,
                        metric_name="memory_working_set_bytes",
                        current_value=round(val / 1024 / 1024, 2),
                        threshold=204.8,
                        description=f"Memory utilization of service '{service}' (pod '{pod}') is at {round(val / limit_bytes * 100, 1)}% ({round(val / 1024 / 1024, 1)} MiB of {round(limit_bytes / 1024 / 1024, 1)} MiB limit).",
                        severity="WARNING",
                        suggested_action="RESTART"
                    )

        # 3. Check HTTP Error Rates (from the Traefik ingress controller)
        # Traefik labels the backend target-app-<service>-<port>@kubernetes; label_replace restores <service>
        # so alerts keep naming the Kubernetes Service, as with the former ingress-nginx metric.
        error_rate_query = 'sum(label_replace(rate(traefik_service_requests_total{service=~"target-app-.+@kubernetes", code=~"5.."}[1m]), "service", "$1", "service", "target-app-(.+)-[^-]+@kubernetes")) by (service) / sum(label_replace(rate(traefik_service_requests_total{service=~"target-app-.+@kubernetes"}[1m]), "service", "$1", "service", "target-app-(.+)-[^-]+@kubernetes")) by (service)'
        error_data = await query_prometheus(client, error_rate_query)
        if error_data and error_data.get("status") == "success":
            results = error_data.get("data", {}).get("result", [])
            for res in results:
                service = res.get("metric", {}).get("service")
                val = float(res.get("value", [0, "0"])[1])
                if val > 0.05:
                    await observe_alert(
                        alert_type="HIGH_ERROR_RATE",
                        service=service,
                        metric_name="http_5xx_rate",
                        current_value=round(val * 100, 2),
                        threshold=5.0,
                        description=f"HTTP 5xx rate on service '{service}' is {round(val * 100, 2)}% (threshold is 5.0%).",
                        severity="CRITICAL",
                        suggested_action="RESTART"
                    )

        # 4. Check Latency Spikes (P99 latency > 1000ms)
        # Traefik histogram with the ingress-nginx buckets (traefik-values.yaml), same service relabelling as above
        latency_query = 'histogram_quantile(0.99, sum(label_replace(rate(traefik_service_request_duration_seconds_bucket{service=~"target-app-.+@kubernetes"}[1m]), "service", "$1", "service", "target-app-(.+)-[^-]+@kubernetes")) by (le, service))'
        latency_data = await query_prometheus(client, latency_query)
        if latency_data and latency_data.get("status") == "success":
            results = latency_data.get("data", {}).get("result", [])
            for res in results:
                service = res.get("metric", {}).get("service")
                val = float(res.get("value", [0, "0"])[1])
                # val is in seconds, if > 1.0 (1000ms)
                if val > 1.0:
                    await observe_alert(
                        alert_type="HIGH_LATENCY",
                        service=service,
                        metric_name="http_p99_latency_ms",
                        current_value=round(val * 1000, 1),
                        threshold=1000.0,
                        description=f"HTTP P99 response latency on service '{service}' is {round(val * 1000, 1)}ms (threshold is 1000ms).",
                        severity="WARNING",
                        suggested_action="SCALE_UP"
                    )

        # 5. Check Pod CrashLooping
        # Expr: sum(increase(kube_pod_container_status_restarts_total{namespace="target-app"}[5m])) by (pod, container)
        crash_query = 'sum(increase(kube_pod_container_status_restarts_total{namespace="target-app"}[5m])) by (pod, container)'
        crash_data = await query_prometheus(client, crash_query)
        if crash_data and crash_data.get("status") == "success":
            results = crash_data.get("data", {}).get("result", [])
            for res in results:
                pod = res.get("metric", {}).get("pod")
                container = res.get("metric", {}).get("container")
                val = float(res.get("value", [0, "0"])[1])
                if val > 3.0:
                    await observe_alert(
                        alert_type="POD_CRASH",
                        service=container,
                        metric_name="restart_count_5m",
                        current_value=val,
                        threshold=3.0,
                        description=f"Pod '{pod}' container '{container}' restarted {int(val)} times in the last 5 minutes.",
                        severity="CRITICAL",
                        suggested_action="RESTART"
                    )

def search_logs(es, patterns):
    """Recent target-app log lines containing any of the patterns, at most LOG_QUERY_LIMIT."""
    # Search zero-door-logs-* for documents in the last interval (using 2x interval to account for propagation lag)
    query_body = {
        "query": {
            "bool": {
                "must": [
                    {"term": {"kubernetes.namespace_name.keyword": "target-app"}},
                    {"range": {"@timestamp": {"gte": f"now-{POLL_INTERVAL * 2}s", "lte": "now"}}}
                ],
                "should": [{"match_phrase": {"message": pattern}} for pattern in patterns],
                "minimum_should_match": 1
            }
        },
        "size": LOG_QUERY_LIMIT
    }
    # We index under logstash format: zero-door-logs-*
    return es.search(index="zero-door-logs-*", body=query_body).get("hits", {}).get("hits", [])

def is_sqli(message: str) -> bool:
    return SQLI_TEXT.search(message) is not None

async def poll_elasticsearch_logs():
    logger.info("Starting Elasticsearch logs polling...")
    es = await asyncio.to_thread(get_es_client)
    if es is None:
        logger.warning("Elasticsearch is offline. Skipping log analysis.")
        return

    try:
        hits = await asyncio.to_thread(search_logs, es, LOG_PATTERNS)
        logger.info(f"Elasticsearch log query returned {len(hits)} hits.")
        if len(hits) >= LOG_QUERY_LIMIT:
            logger.warning(f"Elasticsearch log query reached its limit of {LOG_QUERY_LIMIT}; some lines were not read.")
            hits = await asyncio.to_thread(search_logs, es, SQLI_PATTERNS) + hits
        # SQL injection first, so a failure while publishing a lesser alert cannot skip it.
        hits.sort(key=lambda hit: not is_sqli(hit.get("_source", {}).get("message", "")))
        
        # Track matches by pod
        for hit in hits:
            source = hit.get("_source", {})
            log_msg = source.get("message", "")
            kubernetes = source.get("kubernetes", {})
            pod_name = kubernetes.get("pod_name", "unknown")
            namespace = kubernetes.get("namespace_name", "unknown")
            container_name = kubernetes.get("container_name", "unknown")
            
            # Simple signature check
            anomaly_detected = False
            reason = ""
            alert_type = "SUSPICIOUS_LOG"
            severity = "WARNING"
            
            if "OOMKilled" in log_msg:
                anomaly_detected = True
                reason = "OOMKilled event detected in container logs."
                alert_type = "HIGH_MEMORY"
                severity = "CRITICAL"
            elif is_sqli(log_msg):
                anomaly_detected = True
                reason = "SQL Injection payload pattern detected in container logs."
                severity = "CRITICAL"
            elif "ERROR" in log_msg or "Exception" in log_msg:
                # Basic filter to prevent flooding on standard errors
                # Only flag as anomaly if it occurs in target-app namespace
                if namespace == "target-app":
                    anomaly_detected = True
                    reason = f"Application error/exception occurred: {log_msg[:100]}"
            
            if anomaly_detected:
                await observe_alert(
                    alert_type=alert_type,
                    service=container_name,
                    metric_name="log_pattern_match",
                    current_value=1.0,
                    threshold=0.0,
                    description=f"Suspicious activity on pod '{pod_name}' container '{container_name}': {reason}",
                    severity=severity,
                    log_evidence={"message": log_msg[:512], "observed_at": source.get("@timestamp")},
                    suggested_action="RESTART" if alert_type == "HIGH_MEMORY" else "BLOCK_IP"
                )
    except Exception as e:
        logger.error(f"Error querying Elasticsearch: {e}")

async def monitoring_loop():
    logger.info("Gaia monitoring loop started.")
    # Send initialization message
    await asyncio.to_thread(send_system_log, "INFO", "Gaia Agent initialized and beginning monitoring loops.")
    
    while True:
        try:
            # Poll metrics and logs concurrently
            results = await asyncio.gather(
                poll_prometheus_metrics(),
                poll_elasticsearch_logs(),
                return_exceptions=True
            )
            for name, result in zip(("Prometheus", "Elasticsearch"), results):
                if isinstance(result, BaseException):
                    logger.error(f"{name} poll failed: {type(result).__name__}: {result}")
        except Exception as e:
            logger.error(f"Error in monitoring loop execution: {e}")
            
        await asyncio.sleep(POLL_INTERVAL)

@app.on_event("startup")
async def startup_event():
    global diagnosis_engine, diagnosis_journal, monitoring_task, flood_observer, sqli_observer, dashboard, low_cpu, cpu_rule
    config_path = os.getenv("ZD_GAIA_DIAGNOSIS_CONFIG")
    if config_path:
        from gaia.diagnosis_cli import open_diagnoser, read_json
        config = read_json(config_path)
        if (r1_client is None or config["context"]["run_id"] != r1_client.run
                or config["context"]["trial_id"] != r1_client.trial):
            raise ValueError("GAIA_EXPLICIT_O_CONTEXT_REQUIRED")
        diagnosis_engine, diagnosis_journal = open_diagnoser(config, os.environ["ZD_GAIA_DIAGNOSIS_OUTPUT"])
    flood_path = os.getenv("ZD_HTTP_FLOOD_CONFIG")
    if flood_path:  # opt-in: reads the ingress log with this pod's own Role
        from event_pipeline.incluster import InCluster
        from gaia.http_flood import HttpFloodObserver, read_config
        if r1_client is None:
            raise ValueError("HTTP_FLOOD_REQUIRES_O_CLIENT")
        flood_observer = HttpFloodObserver(r1_client, InCluster(), read_config(Path(flood_path).read_text()))
        flood_observer.start()
    dashboard_path = os.getenv("ZD_GAIA_DASHBOARD_CONFIG")
    if dashboard_path:  # opt-in: shows the attack side too, so never next to a model that is being measured
        from gaia.dashboard import Dashboard, read_config as read_dashboard
        if r1_client is None or config_path:
            raise ValueError("DASHBOARD_REQUIRES_O_CLIENT_WITHOUT_DIAGNOSIS")
        dashboard = Dashboard(r1_client, read_dashboard(Path(dashboard_path).read_text()))
        dashboard.start()
    sqli_path = os.getenv("ZD_SQLI_LOG_CONFIG")
    if sqli_path:  # opt-in: reads the ingress log with this pod's own Role
        from event_pipeline.incluster import InCluster
        from gaia.sqli_log import SqliLogObserver, read_config as read_sqli
        if r1_client is None:
            raise ValueError("SQLI_LOG_REQUIRES_O_CLIENT")
        sqli_observer = SqliLogObserver(r1_client, InCluster(), read_sqli(Path(sqli_path).read_text()), blocked=dashboard.blocked if dashboard else None)
        sqli_observer.start()
    if os.getenv("ZD_CPU_RULE_CONFIG"):
        cpu_rule = CpuRule(Path(os.environ["ZD_CPU_RULE_CONFIG"]).read_text())
    if os.getenv("ZD_LOW_CPU_CONFIG"):
        from gaia.low_cpu import LowCpu, read_config as read_low_cpu
        low_cpu = LowCpu(read_low_cpu(Path(os.environ["ZD_LOW_CPU_CONFIG"]).read_text()), POLL_INTERVAL)
    monitoring_task = asyncio.create_task(monitoring_loop())


@app.on_event("shutdown")
async def shutdown_event():
    for observer in (flood_observer, sqli_observer, dashboard):
        if observer is not None:
            await asyncio.to_thread(observer.close)
    # Stop admission before draining/cancelling the owned model tasks and journal.
    if monitoring_task is not None:
        monitoring_task.cancel()
        await asyncio.gather(monitoring_task, return_exceptions=True)
    pending = list(diagnosis_tasks)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    if diagnosis_journal is not None:
        diagnosis_journal.close()
    await asyncio.to_thread(close_kafka_producer)

@app.get("/")
def read_root():
    return {
        "status": "UP",
        "agent": "gaia",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.get("/healthz")
def healthz():
    if r1_client:
        return {"status": "UP", "transport": "r1-o-gateway", "kafka_connected": None,
                "elasticsearch_connected": es_client is not None,
                **({"http_flood": dict(flood_observer.state)} if flood_observer else {}),
                **({"sqli_log": dict(sqli_observer.state)} if sqli_observer else {}),
                **({"dashboard": dict(dashboard.state)} if dashboard else {})}
    return {
        "status": "UP",
        "kafka_connected": kafka_ready(),
        "elasticsearch_connected": es_client is not None,  # the polling loop connects and reconnects
        "prometheus_endpoint": PROMETHEUS_URL
    }


# The page is one file without outside resources; rows are written as text, never as HTML.
PAGE_POLICY = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page():
    if dashboard is None:
        raise HTTPException(404, "DASHBOARD_DISABLED")
    page = Path(sys.modules[type(dashboard).__module__].__file__).with_name("dashboard.html")
    return HTMLResponse(page.read_text(encoding="utf-8"), headers={"Content-Security-Policy": PAGE_POLICY, "Cache-Control": "no-store"})

@app.get("/dashboard/rows")
def dashboard_rows(after: int = 0):
    if dashboard is None:
        raise HTTPException(404, "DASHBOARD_DISABLED")
    return {**dashboard.feed.after(max(after, 0)), "sources": dict(dashboard.state), "now": time.time()}
