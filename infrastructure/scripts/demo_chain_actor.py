"""One-shot Kubernetes demo actors. Only a predefined observation crosses the demo topic.
No command consumer, API key, service account token or cluster credentials in this pod.
"""
import asyncio
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import uuid

import httpx
from kafka import KafkaConsumer, KafkaProducer, TopicPartition
from kafka.admin import KafkaAdminClient, NewTopic
from demo_agents import incident, SOURCE, CONTROL, SEARCH
from event_pipeline.contract import canonical
from event_pipeline.llm import Adapter, Limits, RunBudget
from gaia.diagnosis import Diagnoser
from hephaestus.recovery import Healer, Journal
from hephaestus.sqli_containment import NAME, NAMESPACE

BROKER = "kafka.zero-door.svc.cluster.local:9092"
PEER = os.getenv("POD_IP")
UID = os.getenv("POD_UID")
LOG = Path("/access/http.jsonl")
POLICY = Path("/policy/policy.json")


def tell(kind, **data):
    print(json.dumps(dict(kind=kind, **data)), flush=True)


def rpc(kind, **data):
    tell(kind, **data)
    return json.loads(input())


class Transport:
    async def send(self, payload, timeout):
        return await asyncio.to_thread(rpc, "INFERENCE", payload=payload, timeout=timeout)


class Trace(Journal):
    def __call__(self, item):
        super().__call__(item)
        if item["kind"] in ("DECISION", "GUARD_VERDICT"):
            tell("TRACE", event=item["event"])


class Policy:
    def read_namespaced_config_map(self, name, namespace, **kw):
        if (name, namespace) != (NAME, NAMESPACE):
            raise ValueError("TARGET")
        return rpc("GET_POLICY")

    def replace_namespaced_config_map(self, name, namespace, doc, **kw):
        if (name, namespace) != (NAME, NAMESPACE):
            raise ValueError("TARGET")
        return rpc("PUT_POLICY", doc=doc)


def topic_admin(topic, delete):
    with closing(KafkaAdminClient(bootstrap_servers=BROKER, request_timeout_ms=12000)) as admin:
        if delete:
            if topic in admin.list_topics():
                admin.delete_topics([topic])
        else:
            if topic in admin.list_topics():
                raise ValueError("FOREIGN_TOPIC")
            admin.create_topics([NewTopic(topic, 1, 1, topic_configs={"retention.ms":"600000"})])
        for _ in range(10):
            if (topic in admin.list_topics()) != delete:
                tell("TOPIC_REMOVED" if delete else "TOPIC_CREATED", topic=topic)
                return
            time.sleep(0.5)
        raise RuntimeError("TOPIC_UNCONFIRMED")


def consume(topic, offset, digest):
    with closing(KafkaConsumer(bootstrap_servers=BROKER, group_id=None, enable_auto_commit=False,
                               request_timeout_ms=12000)) as reader:
        part = TopicPartition(topic, 0)
        reader.assign([part])
        if reader.beginning_offsets([part])[part] != 0 or reader.end_offsets([part])[part] != offset+1:
            raise ValueError("OFFSET_RANGE")
        reader.seek(part, offset)
        rows = reader.poll(timeout_ms=8000, max_records=2).get(part, [])
        if len(rows) != 1 or rows[0].offset != offset:
            raise RuntimeError("MISSING_MESSAGE")
        packet = json.loads(rows[0].value)
        if hashlib.sha256(canonical(packet)).hexdigest() != digest:
            raise ValueError("HANDOFF_MISMATCH")
        tell("READ", offset=offset, digest=digest)
        return packet


def send(producer, topic, packet, offset):
    with closing(producer):
        ack = producer.send(topic, packet, partition=0).get(timeout=15)
        if (ack.topic, ack.partition, ack.offset) != (topic, 0, offset):
            raise RuntimeError("ACK_MISMATCH")
        tell("ACK", topic=topic, offset=offset, digest=hashlib.sha256(canonical(packet)).hexdigest(),
             event=packet["detection"]["event_id"])


def request(ip, method, path, body=None):
    correlation = uuid.uuid4().hex
    q = dict(method=method, path=path, correlation=correlation, body=body)
    begin = time.time()
    with httpx.Client(trust_env=False, timeout=3) as client:
        r = client.request(method, "http://"+PEER+":9140"+path, json=body,
                           headers={"X-Forwarded-For":ip, "X-Correlation-Id":correlation})
    for _ in range(30):
        rows = [json.loads(line) for line in LOG.read_bytes().splitlines() if correlation.encode() in line]
        if rows:
            break
        time.sleep(.02)
    row, = rows
    if (row["request_id"] != r.headers["X-Request-Id"] or row["correlation_id"] != correlation
            or row["status"] != r.status_code or row.get("delivered") is False
            or (path != "/ready" and (row["client_ip"] != ip or row["tcp_peer"] != PEER))):
        raise ValueError("PROBE_JOIN")
    response = dict(status=r.status_code, body=r.json(), begin=begin, end=time.time(), request_id=row["request_id"])
    rec = dict(http=dict(request=q, response=response), access=row, pod_uid=UID, ref="demo/"+correlation)
    tell("HTTP", record=rec)
    return rec


def wait_policy(expect):
    start = time.monotonic()
    while time.monotonic() - start < 100:
        if json.loads(POLICY.read_bytes())["rules"] == expect:
            tell("PROJECTED", seconds=round(time.monotonic()-start, 3), count=len(expect))
            return
        time.sleep(1)
    raise RuntimeError("PROJECTION_TIMEOUT")


async def probe(accepted):
    wait_policy([accepted["rule"]])
    a = request(SOURCE, "GET", SEARCH)
    b = request(CONTROL, "GET", SEARCH)
    post = request(CONTROL, "POST", "/fixture/orders", dict(item="demo", note="local"))
    path = "/fixture/orders/" + post["http"]["response"]["body"]["order_ref"]
    others = [b, post] + [request(CONTROL, method, path) for method in ("GET", "DELETE", "GET")]
    health = request(CONTROL, "GET", "/ready")["http"]["response"]
    return dict(attacker=a, benign=others, fixture=dict(uid=UID, ready=health["status"] == 200
                                                       and health["body"] == {"db":"READY"}))


async def act(role, data):
    ctx = data["ctx"]
    topic = "zd-demo-" + ctx["run_id"][4:]
    if role in ("create", "delete"):
        return topic_admin(topic, role == "delete")
    if role == "nemesis":
        from nemesis.main import get_kafka_producer
        start = request(SOURCE, "GET", SEARCH)
        if start["access"]["status"] != 200 or start["access"]["restricted_rows"] != 0:
            raise ValueError("BASELINE")
        det, evidence, access = incident(ctx, UID, PEER)
        return send(get_kafka_producer(), topic, dict(detection=det, evidence=evidence, access=access), 0)
    packet = consume(topic, 0 if role == "gaia" else 1, data["digest"])
    det = packet["detection"]
    if det["event_id"] != data["event"] or det["run_id"] != ctx["run_id"]:
        raise ValueError("EVENT_MISMATCH")
    adapter = Adapter(Transport(), RunBudget(ctx["run_id"], max_calls=1, max_reserved_tokens=15000,
        max_estimated_usd=.0075, duration_s=65), limits=Limits(attempts=1, timeout_s=25, deadline_s=26))
    with closing(Trace("/tmp", ctx)) as journal:
        if role == "gaia":
            result = await Diagnoser(adapter, ctx, journal).analyze(det, packet["evidence"])
            tell("GAIA", result=result)
            if result["status"] != "OK" or not result["budget"]["cost_estimate_complete"]:
                raise RuntimeError("GAIA_STOP")
            packet["diagnosis"] = dict(status=result["status"], event=result["detection_event_id"],
                                       classification=result["diagnosis"]["classification"])
            return send(KafkaProducer(bootstrap_servers=BROKER, acks="all", retries=0, value_serializer=canonical),
                        topic, packet, 1)
        if role != "hephaestus" or packet["diagnosis"]["status"] != "OK" or packet["diagnosis"]["event"] != det["event_id"]:
            raise ValueError("DIAGNOSIS_JOIN")
        pins = dict(uid=data["policy_uid"], scope=topic, run_id=ctx["run_id"], trial_id=ctx["trial_id"],
                    attacker_ip=SOURCE, benign_ip=CONTROL, proxy_cidrs=[PEER+"/32"])
        healer = Healer(adapter, ctx, api=Policy(), pins=pins, fixture_uid=UID, journal=journal,
                        probe=probe, probe_timeout_s=120)
        result = await healer.run(det, packet["access"])
        tell("HEAL", result=result)
        if result["status"] != "ACTION_COMPLETED":
            raise RuntimeError("HEAL_STOP")
        healer.backend.cleanup(expired_only=False)
        wait_policy([])
        after = request(SOURCE, "GET", SEARCH)["access"]
        if after["status"] != 200 or after["blocked"]:
            raise ValueError("RESTORE")
        tell("RESTORED", status=after["status"])


if __name__ == "__main__":
    asyncio.run(act(sys.argv[1], json.loads(input())))
