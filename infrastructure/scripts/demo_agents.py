"""One operator-initiated teaching run. Synthetic incident, real inference, safe local HTTP.

No cluster credentials, Kafka, research inputs or benchmark output. PolicyFile emulates
only the ConfigMap boundary. The production fixture reads the resulting policy itself.
"""
import asyncio
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import time
import uuid

import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "local-evidence/ZER-28/agent-demo"
sys.path.insert(0, str(ROOT / "agent-orchestrator"))
from event_pipeline.contract import Producer, canonical, new_id, now
from event_pipeline.llm import Adapter, HttpxTransport, Limits, MODEL, RunBudget
from gaia.diagnosis import Diagnoser
from hephaestus.recovery import Healer, Journal
from hephaestus.sqli_containment import NAME, NAMESPACE, OWNER, VERSION

SOURCE, CONTROL = "10.42.0.10", "10.42.0.11"
SEARCH = "/fixture/catalog/search?category=apparel"
SCOPE = "cloudscape-demo"


class PolicyFile:
    def __init__(self, directory, ctx):
        self.path = Path(directory) / "policy.json"
        self.meta = dict(name=NAME, namespace=NAMESPACE, uid=str(uuid.uuid4()),
                         labels={OWNER: SCOPE}, resourceVersion="1")
        self.path.write_bytes(canonical(dict(version=VERSION, scope=SCOPE, rules=[],
                                             run_id=ctx["run_id"], trial_id=ctx["trial_id"])))

    def read_namespaced_config_map(self, name, namespace, **kw):
        if (name, namespace) != (NAME, NAMESPACE):
            raise ValueError("WRONG_TARGET")
        return {"metadata": self.meta.copy(), "data": {"policy.json": self.path.read_text()}}

    def replace_namespaced_config_map(self, name, namespace, doc, **kw):
        if doc["metadata"] != self.read_namespaced_config_map(name, namespace)["metadata"]:
            raise ValueError("STALE_POLICY")
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(doc["data"]["policy.json"], encoding="utf-8")
        tmp.replace(self.path)
        self.meta["resourceVersion"] = str(int(self.meta["resourceVersion"]) + 1)


IMAGE = "sha256:d85043c06db6a60c98cddb53a1545f6e053b6def409d43b156179a625df55274"
DOCKER = ["docker", "--context", "desktop-linux"]
# Inside the internal-only network, one ephemeral client and a real safe fixture.
# The two identities are simulated. No host binds, port publishing or credentials.
GUEST = """
import app, http.client, json, os, pathlib, queue, signal, socket, sys, threading, time
signal.alarm(90)
peer = socket.gethostbyname(socket.gethostname())
path = pathlib.Path('/data/policy.json')
class Log(queue.Queue):
    def write(self, line): self.put(json.loads(line))
    def flush(self): pass
app.LOG = Log()
path.write_text(json.loads(input()))
config = app.Config(dict(os.environ, ZD_SQLI_TRUSTED_PROXIES=peer+'/32',
    ZD_SQLI_HOST=peer, ZD_SQLI_PROFILE='safe', ZD_SQLI_CONTAINMENT_FILE=str(path),
    ZD_SQLI_CONTAINMENT_SCOPE='cloudscape-demo'))
server, *_ = app.build_server(config)
threading.Thread(target=server.serve_forever, daemon=True).start()
print(json.dumps(peer),flush=True)
for line in sys.stdin:
    raw, source, q = json.loads(line)
    if path.read_text() != raw:
        path.write_text(raw)
    client = http.client.HTTPConnection(peer, server.server_port, timeout=2)
    begin = time.time()
    client.request(q['method'], q['path'], json.dumps(q['body']) if q['body'] else None,
        {'X-Forwarded-For':source, 'X-Correlation-Id':q['correlation'], 'Content-Type':'application/json'})
    r = client.getresponse()
    body = json.loads(r.read())
    row = app.LOG.get(timeout=2)
    response = dict(status=r.status,body=body,begin=begin,end=time.time(),request_id=r.getheader('X-Request-Id'))
    print(json.dumps([response,row]),flush=True)
    client.close()
"""


@contextmanager
def isolated(ctx, policy):
    name = "zd-demo-" + ctx["run_id"][4:]
    def docker(*args):
        return subprocess.check_output(DOCKER + list(args), timeout=10, text=True).strip()
    tag = "zero-door.demo=" + ctx["run_id"]
    network = None
    try:
        network = docker("network", "create", "--internal", "--label", tag, name)
        args = ["run", "--pull=never", "--name", name, "--network", network, "--rm", "-i",
                "--read-only", "--tmpfs", "/data:rw,noexec,nosuid,size=16m,uid=65532,gid=65532",
                "--cpus=0.5", "--memory=128m", "--pids-limit=32", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--entrypoint", "/usr/bin/python3", IMAGE, "-B", "-c", GUEST]
        with subprocess.Popen(DOCKER + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            replies = queue.Queue()
            def read():
                for line in proc.stdout:
                    replies.put(line)
                replies.put(None)
            threading.Thread(target=read, daemon=True).start()
            def exchange(data):
                print(json.dumps(data), file=proc.stdin, flush=True)
                line = replies.get(timeout=8)
                if not line:
                    raise RuntimeError("FIXTURE_EXIT")
                return json.loads(line)
            try:
                yield exchange(policy.path.read_text()), exchange
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                if proc.returncode != 0:
                    raise RuntimeError("FIXTURE_EXIT")
    finally:
        if not network:
            network = docker("network", "ls", "--filter", "label=" + tag, "--no-trunc", "-q")
        if network:
            docker("network", "rm", network)


def incident(ctx, instance, peer):
    description = "Simulated observer alert: catalog response included one restricted row."
    detection = Producer("detector", "cloudscape-demo/1", {
        "clock_id": "host", "clock_source": "UNKNOWN", "resolution_ms": None
    }).event(ctx, "DETECTED", dict(rule_id="SUSPICIOUS_LOG", rule_version="1",
        signature="SQLI/fixture", metric="log_pattern_match", value=1, threshold=0,
        severity="WARNING", description=description), "o.alert",
        target=dict(namespace=NAMESPACE, service="sqli-fixture", flow=None), alert_id=new_id("alt"))
    evidence = dict(metric=dict(name="log_pattern_match", value=1, threshold=0),
                    log=dict(message=description, observed_at=None))
    access = dict(ref="synthetic/demo", request_id=uuid.uuid4().hex, ts=time.time(),
                  client_ip=SOURCE, tcp_peer=peer, source_method="XFF_AFTER_TRUSTED",
                  source_confidence="PROXY_CHAIN", method="GET", path=SEARCH.split("?")[0],
                  status=200, rows=3, restricted_rows=1, delivered=True, run_id=ctx["run_id"],
                  trial_id=ctx["trial_id"], fixture_uid=instance, detection_event_id=detection["event_id"])
    return detection, evidence, access


async def rehearse(output, transport):
    ctx = dict(run_id=new_id("run"), trial_id=new_id("trl"), incident_id=new_id("inc"), group="B2",
               method_version="cloudscape-demo/1", config_ref="sha256:" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    budget = RunBudget(ctx["run_id"], max_calls=2, max_reserved_tokens=30000,
                       max_estimated_usd=0.015, duration_s=75)
    adapter = Adapter(transport, budget, limits=Limits(attempts=1, timeout_s=25, deadline_s=26))
    instance = str(uuid.uuid4())
    view = dict(run=ctx["run_id"], started=now(), model=MODEL, steps=[], benchmark_eligible=False)
    output.mkdir(parents=True, exist_ok=True)

    def show(stage, label, detail, state="RUNNING"):
        b = budget.summary()
        view.update(state=state, calls=b["attempts_dispatched"], updated=now(),
                    tokens=b["known_input_tokens"] + b["known_output_tokens"] if b["cost_estimate_complete"] else None)
        view["steps"].append(dict(stage=stage, label=label, detail=detail))
        data = canonical(view)
        (journal.directory / "display.json").write_bytes(data)
        tmp = journal.directory / "display.tmp"
        tmp.write_bytes(data)
        tmp.replace(output / "latest.json")
        print(stage, label, flush=True)

    async def cycle(directory):
        policy = PolicyFile(directory, ctx)
        with isolated(ctx, policy) as (peer, exchange):
            pins = dict(uid=policy.meta["uid"], scope=SCOPE, run_id=ctx["run_id"], trial_id=ctx["trial_id"],
                        attacker_ip=SOURCE, benign_ip=CONTROL, proxy_cidrs=[peer+"/32"])
            def request(ip, method, path, body=None):
                q = dict(method=method, path=path, correlation=uuid.uuid4().hex, body=body)
                response, row = exchange([policy.path.read_text(), ip, q])
                if (row["request_id"] != response["request_id"] or row["correlation_id"] != q["correlation"]
                        or row["status"] != response["status"] or row.get("delivered") is False):
                    raise ValueError("UNJOINED")
                # The health endpoint logs no client identity and is never a source probe.
                if path != "/ready" and (row["tcp_peer"] != peer or row["client_ip"] != ip):
                    raise ValueError("SOURCE_MISMATCH")
                record = dict(http=dict(request=q, response=response), access=row,
                              pod_uid=instance, ref="local/" + q["correlation"])
                journal(dict(kind="DEMO_HTTP", record=record))
                return record

            async def probe(accepted):
                blocked = request(SOURCE, "GET", SEARCH)
                catalog = request(CONTROL, "GET", SEARCH)
                created = request(CONTROL, "POST", "/fixture/orders", dict(item="demo", note="local"))
                order = "/fixture/orders/" + created["http"]["response"]["body"]["order_ref"]
                benign = [catalog, created] + [request(CONTROL, m, order) for m in ("GET", "DELETE", "GET")]
                health = request(CONTROL, "GET", "/ready")["http"]["response"]
                ready = health["status"] == 200 and health["body"] == {"db": "READY"}
                return dict(attacker=blocked, benign=benign, fixture=dict(uid=instance, ready=ready))

            healer = Healer(adapter, ctx, api=policy, pins=pins, fixture_uid=instance,
                            journal=journal, probe=probe)
            before = request(SOURCE, "GET", SEARCH)
            if before["access"]["status"] != 200 or before["access"]["restricted_rows"] != 0:
                raise ValueError("BASELINE")
            detection, evidence, access = incident(ctx, instance, peer)
            show("Đầu vào", "HTTP 200 · cảnh báo mẫu", "Nguồn A truy cập được. Cảnh báo giả lập có một dòng hạn chế.")
            gaia = await Diagnoser(adapter, ctx, journal).analyze(detection, evidence)
            if gaia["status"] != "OK" or not budget.summary()["cost_estimate_complete"]:
                show("Gaia", gaia["status"], gaia["reason"] or "Thiếu dữ liệu sử dụng", "STOP")
                return
            show("Gaia", gaia["diagnosis"]["classification"], f'{gaia["latency_ms"]/1000:.2f} s · phân tích cảnh báo')
            heal = await healer.run(detection, access)
            plan = heal.get("plan") or {}
            latency = heal["decision_latency_ms"]
            duration = "—" if latency is None else f"{latency/1000:.2f} s"
            show("Hephaestus", plan.get("action", heal["status"]), f'{duration} · {plan.get("reason") or heal["reason"]}')
            if heal["api_result"] and heal["api_result"]["status"] == "API_ACCEPTED":
                show("Guard", "Đã ghi chính sách", "ModeGate cho phép · tệp cục bộ · TTL 180 giây")
            if heal["status"] != "ACTION_COMPLETED":
                show("Kết quả", heal["status"], heal["reason"], "STOP")
                return
            show("Kiểm chứng", "A · 403     /     B · 200", "B tạo, đọc, xóa và kiểm tra lại đơn thử · 201 → 200 → 200 → 404")
            healer.backend.cleanup(expired_only=False)
            restored = request(SOURCE, "GET", SEARCH)
            if restored["access"]["status"] != 200 or restored["access"]["blocked"]:
                raise ValueError("RESTORE")
            show("Hoàn nguyên", "A · HTTP 200", "Đã gỡ luật và kiểm tra lại nguồn A.")

    with closing(Journal(output, ctx)) as journal:
        try:
            with tempfile.TemporaryDirectory() as directory:
                await asyncio.wait_for(cycle(directory), 85)
            if view["state"] == "RUNNING":
                show("Kết thúc", "Đã dọn xong", "Đã đóng dịch vụ và xóa SQLite tạm.", "DONE")
        except Exception as error:
            show("Dừng", type(error).__name__, "Kiểm tra biên nhận cục bộ.", "STOP")
            raise
        finally:
            journal(dict(kind="DEMO_BUDGET", budget=budget.summary()))
    return view


if __name__ == "__main__":
    transport = HttpxTransport(os.environ.pop("OPENAI_API_KEY"))
    subprocess.run(DOCKER + ["info", "--format", "{{.ServerVersion}}"], check=True, timeout=90)
    result = asyncio.run(rehearse(OUT, transport))
    sys.exit(0 if result["state"] == "DONE" else 1)
