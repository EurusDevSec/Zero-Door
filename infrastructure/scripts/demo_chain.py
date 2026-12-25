"""Bounded K3d teaching session. The host relays inference and scoped ConfigMap CAS only."""
import asyncio
import ctypes
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

from demo_agents import ROOT, OUT, SOURCE, MODEL, NAMESPACE, NAME, OWNER, VERSION, HttpxTransport, new_id, now, canonical
from event_pipeline.llm import MAX_BYTES
from gaia.diagnosis import INSTRUCTIONS as GAIA
from hephaestus.recovery import INSTRUCTIONS as HEAL
from local_lab_profile import inspect_nodes, assert_idle, check_budget, snapshot

K = ["kubectl", "--context=k3d-zero-door"]
IMG = "zer42-nemesis:e80bc554b7ef"
DIGEST = "d1896d5e4e9f1ea2b97e33fab518f3718b40525ff87ae12b5b511ae0ba07f199"
CONFIG = "050153eb4b84703b6f882e46901c51586c1d4b58a6acab5615f841bb209ec86b"
ROLES = ("nemesis","gaia","hephaestus","fixture")
POD = "cloudscape-chain"
SOURCES = ("nemesis/main.py nemesis/command_guard.py nemesis/measurement_view.py "
           "event_pipeline/contract.py event_pipeline/llm.py event_pipeline/formal_capture.py "
           "gaia/diagnosis.py hephaestus/recovery.py hephaestus/command_guard.py "
           "hephaestus/sqli_action_state.py hephaestus/sqli_containment.py").split()


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def kub(*args, obj=None, limit=25):
    return subprocess.check_output(K+list(args), input=canonical(obj) if obj else None,
                                   timeout=limit).decode().strip()


def get(*args):
    return json.loads(kub("get", *args, "-o", "json"))


def create(kind, name, scope, **values):
    metadata = dict(name=name, labels={OWNER:scope})
    if kind != "Namespace":
        metadata["namespace"] = NAMESPACE
    obj = dict(apiVersion="networking.k8s.io/v1" if kind=="NetworkPolicy" else "v1",
               kind=kind, metadata=metadata, **values)
    return json.loads(kub("create", "-f", "-", "-o", "json", obj=obj))


def resources():
    buf = (ctypes.c_ulonglong * 8)()
    buf[0] = 64
    require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)), "HOST_MEMORY")
    host = buf[2] // 1048576
    stats = subprocess.check_output(["docker","--context","desktop-linux","exec","k3d-zero-door-server-0",
        "cat","/proc/meminfo","/proc/pressure/memory"], timeout=8).decode().splitlines()
    vm = int(next(s for s in stats if s.startswith("MemAvailable:")).split()[1])//1024
    psi = float(next(s for s in stats if s.startswith("some ")).split()[1].split("=")[1])
    print("RAM MiB",host,vm,"PSI",psi,flush=True)
    require(host>=1024 and vm>=1024 and psi<=5, "MEMORY_STOP")


def sources():
    files = {s: ROOT/"agent-orchestrator"/s for s in SOURCES}
    for name in ("demo_agents.py","demo_chain_actor.py"):
        files["scripts/"+name] = Path(__file__).with_name(name)
    for name in ("app.py","containment.py","seed.json"):
        files["fixture/"+name] = ROOT/"services/sqli-fixture"/name
    files["nemesis/static/index.html"] = ROOT/"agent-orchestrator/nemesis/static/index.html"
    return {s:p.read_text(encoding="utf-8") for s,p in files.items()}


def pod_spec(files, scope, roles=ROLES):
    volumes = [dict(name="code",configMap=dict(name="demo-source",items=[
        dict(key="f"+str(i),path=path) for i,path in enumerate(files)])),
        dict(name="policy",configMap=dict(name=NAME)),dict(name="access",emptyDir=dict(sizeLimit="4Mi"))]
    containers = []
    for role in roles:
        fixture = role == "fixture"
        mounts = [dict(name="code",mountPath="/demo",readOnly=True),
                  dict(name="access",mountPath="/access",readOnly=not fixture),
                  dict(name="policy",mountPath="/policy",readOnly=True),
                  dict(name=role,mountPath="/tmp")]
        volumes.append(dict(name=role,emptyDir=dict(sizeLimit="16Mi")))
        env = dict(PYTHONPATH="/demo:/demo/scripts:/demo/fixture:/usr/local/lib/python3.11/site-packages",
            ZD_SQLI_DB_DIR="/tmp", ZD_SQLI_HOST="0.0.0.0", ZD_SQLI_PROFILE="safe",
            ZD_SQLI_TRUSTED_PROXIES="$(POD_IP)/32", ZD_SQLI_CONTAINMENT_SCOPE=scope,
            ZD_SQLI_CONTAINMENT_FILE="/policy/policy.json")
        command = ("import app,os;app.LOG=open('/access/http.jsonl','x');raise SystemExit(app.main())"
                   if fixture else "import time;time.sleep(590)")
        if "fixture" not in roles:
            env = {"PYTHONPATH":env["PYTHONPATH"]}
            mounts = [m for m in mounts if m["name"] in ("code",role)]
        containers.append(dict(name=role,image=IMG,imagePullPolicy="Never",workingDir="/demo",
            command=["/usr/bin/python3","-B","-c",command],volumeMounts=mounts,
            env=[dict(name=n,valueFrom=dict(fieldRef=dict(fieldPath=f))) for n,f in
                 (("POD_IP","status.podIP"),("POD_UID","metadata.uid"))]+[dict(name=k,value=v) for k,v in env.items()],
            resources=dict(requests=dict(cpu="25m",memory="48Mi"),
                limits=dict(cpu="250m" if fixture else "500m",memory="96Mi" if fixture else "160Mi")),
            securityContext=dict(readOnlyRootFilesystem=True,allowPrivilegeEscalation=False,capabilities=dict(drop=["ALL"]))))
    if "fixture" not in roles:
        volumes = [v for v in volumes if v["name"] not in ("access","policy")]
    return dict(automountServiceAccountToken=False,enableServiceLinks=False,activeDeadlineSeconds=600,
                restartPolicy="Never",terminationGracePeriodSeconds=2,volumes=volumes,containers=containers,
                nodeSelector={"kubernetes.io/hostname":"k3d-zero-door-agent-0"},
                securityContext=dict(runAsUser=65532,runAsNonRoot=True,fsGroup=65532,seccompProfile=dict(type="RuntimeDefault")))


class Demo:
    roles = ROLES
    script = "demo_chain_actor.py"
    instructions = {"gaia":GAIA,"hephaestus":HEAL}
    output = "chain.json"
    subdir = "k8s"

    def __init__(self, transport):
        files = self.files = sources()
        self.ctx = dict(run_id=new_id("run"),trial_id=new_id("trl"),incident_id=new_id("inc"),group="B2",
            method_version="cloudscape-k8s/1",config_ref="sha256:"+hashlib.sha256(canonical(files)).hexdigest())
        self.scope = "zd-demo-"+self.ctx["run_id"][4:]
        self.folder = OUT/self.subdir/self.ctx["run_id"]
        self.folder.mkdir(parents=True)
        self.view = dict(run=self.ctx["run_id"],started=now(),model=MODEL,steps=[],calls=0,tokens=0,
                         state="RUNNING",benchmark_eligible=False,platform="k3d")
        self.data = dict(ctx=self.ctx)
        self.transport = transport
        self.called = set()
        self.ns = self.pod = None
        self.topic = self.restored = False
        self.writes = 0
        self.accepted = False

    def log(self, event):
        with (self.folder/"events.jsonl").open("ab") as stream:
            stream.write(canonical(dict(at=now(),**event))+b"\n")

    def show(self,stage,label,detail,state="RUNNING"):
        v = self.view
        v.update(updated=now(),state=state)
        v["steps"].append(dict(stage=stage,label=label,detail=detail))
        (self.folder/"display.json").write_bytes(canonical(v))
        tmp = self.folder/"display.tmp"
        tmp.write_bytes(canonical(v))
        tmp.replace(OUT/self.output)
        print(now(),stage,label,flush=True)

    def prepare(self):
        require(kub("config","view","--minify","-o","jsonpath={.clusters[0].cluster.server}")=="https://127.0.0.1:7356","LOCAL_CONTEXT")
        require(all(x["State"]["Running"] for x in inspect_nodes()),"CLUSTER")
        assert_idle()
        check_budget(snapshot())
        resources()
        images = subprocess.check_output(["docker","--context","desktop-linux","exec","k3d-zero-door-agent-0",
            "ctr","-n","k8s.io","images","ls"],timeout=10,text=True)
        require(any(r.split()[0]=="docker.io/library/"+IMG and r.split()[2]=="sha256:"+DIGEST
                    for r in images.splitlines() if r.strip()), "IMAGE_PIN")
        require({x["metadata"]["name"] for x in get("nodes")["items"]}==
                {"k3d-zero-door-agent-0","k3d-zero-door-server-0"},"NODES")
        self.ns = create("Namespace",NAMESPACE,self.scope)["metadata"]["uid"]
        self.log(dict(kind="CREATED",namespace_uid=self.ns,scope=self.scope,ctx=self.ctx))
        create("NetworkPolicy","no-ingress",self.scope,spec={"podSelector":{},"policyTypes":["Ingress"]})
        if "fixture" in self.roles:
            policy = dict(version=VERSION,scope=self.scope,run_id=self.ctx["run_id"],trial_id=self.ctx["trial_id"],rules=[])
            self.cm = create("ConfigMap",NAME,self.scope,data={"policy.json":canonical(policy).decode()})
            self.data["policy_uid"] = self.cm["metadata"]["uid"]
        create("ConfigMap","demo-source",self.scope,immutable=True,data={
            "f"+str(i):v for i,v in enumerate(self.files.values())})
        self.pod = create("Pod",POD,self.scope,spec=pod_spec(self.files,self.scope,self.roles))["metadata"]["uid"]
        kub("wait","-n",NAMESPACE,"--for=condition=Ready","pod/"+POD,"--timeout=70s",limit=80)
        statuses = self.check_pod()
        self.log(dict(kind="POD",uid=self.pod,containers=statuses,cm_uid=self.data.get("policy_uid")))
        self.show("Kubernetes",f"{len(self.roles)}/{len(self.roles)} Ready","Pod cloudscape-chain · namespace zd-sqli-lab")
        self.actor("create")
        require(self.topic,"KAFKA_CREATE")

    def check_pod(self):
        obj = get("pod",POD,"-n",NAMESPACE)
        statuses = obj["status"]["containerStatuses"]
        require(obj["metadata"]["uid"]==self.pod and {s["name"] for s in statuses}==set(self.roles)
                and all(s["ready"] and not s["restartCount"] and s["imageID"].endswith((DIGEST, CONFIG))
                        for s in statuses),"POD_IDENTITY")
        return statuses

    def policy(self, proposed=None):
        cm = get("configmap",NAME,"-n",NAMESPACE)
        require(cm["metadata"]["uid"]==self.data["policy_uid"] and cm["metadata"]["labels"][OWNER]==self.scope
                and self.cm["data"]==cm["data"],"POLICY_DRIFT")
        if proposed is None:
            return cm
        require(proposed["metadata"]==cm["metadata"] and self.writes < 2,"STALE_OR_EXTRA_WRITE")
        old = json.loads(cm["data"]["policy.json"])
        new = json.loads(proposed["data"]["policy.json"])
        require(dict(new,rules=[])==dict(old,rules=[]) and set(proposed["data"])=={"policy.json"},"CONTEXT")
        rules = new["rules"]
        if self.writes==0:
            require(self.accepted and len(rules)==1 and rules[0]["client_ip"]==SOURCE and rules[0]["expires_at"]-rules[0]["created_at"]==180,
                    "RULE_BOUND")
        else:
            require(rules==[],"RESTORE_ONLY")
        cm["data"]=proposed["data"]
        self.cm=json.loads(kub("replace","-f","-","-o","json",obj=cm))
        self.writes+=1
        self.log(dict(kind="POLICY",count=len(rules),version=self.cm["metadata"]["resourceVersion"]))
        if rules:
            self.show("ConfigMap","Đã nhận luật","Guard cho phép · chờ pod đọc chính sách mới")
        return self.cm

    def infer(self,role,msg):
        payload=msg["payload"]
        require(role not in self.called and payload["model"]==MODEL and payload["tools"]==[]
                and payload["store"] is False and len(canonical(payload))<=MAX_BYTES and payload["max_output_tokens"]<=512
                and payload["instructions"]==self.instructions[role]
                and json.loads(payload["input"])["detection"]["event_id"]==self.data["event"],"INFERENCE_SCOPE")
        resources()
        self.called.add(role)
        self.log(dict(kind="INFERENCE",actor=role))
        return asyncio.run(self.transport.send(payload,min(msg["timeout"],21)))

    def handle(self,role,msg):
        kind=msg["kind"]
        if kind=="INFERENCE":
            return self.infer(role,msg)
        self.log(dict(actor=role,message=msg))
        if kind in ("GET_POLICY","PUT_POLICY"):
            require(role=="hephaestus" and role in self.called,"WRITER")
            return self.policy(msg.get("doc"))
        if kind=="TRACE":
            event=msg["event"]
            require(role=="hephaestus" and event["run_id"]==self.ctx["run_id"],"TRACE_JOIN")
            value=event["payload"]
            if event["event_type"]=="GUARD_VERDICT":
                self.accepted=value["verdict"]=="ACCEPT"
            else:
                action=(value["proposal"] or {}).get("action_type",value["response_kind"])
                self.show("Hephaestus",action,f'{value["decision_latency_ms"]/1000:.2f} s · {value["reason"]}')
        elif kind=="TOPIC_CREATED":
            self.topic=True
        elif kind=="TOPIC_REMOVED":
            self.topic=False
        elif kind=="ACK":
            require(msg["topic"]==self.scope and msg["event"]==self.data.get("event",msg["event"]),"ACK_JOIN")
            self.data.update(digest=msg["digest"],event=msg["event"])
            self.view["event"]=msg["event"]
            if role=="nemesis":
                self.show("Nemesis","Đã phát cảnh báo mẫu","HTTP ban đầu 200 · Kafka xác nhận bản tin 0")
        elif kind=="READ":
            require(msg["digest"]==self.data["digest"],"READ_JOIN")
            self.show("Kafka",role.capitalize()+" đã nhận","Partition 0 · offset "+str(msg["offset"])+" · SHA-256 "+msg["digest"][:12])
        elif kind in ("GAIA","HEAL"):
            result=msg["result"]
            b=result["budget"]
            self.view["calls"]+=b["attempts_dispatched"]
            if b["cost_estimate_complete"] and self.view["tokens"] is not None:
                self.view["tokens"]+=b["known_input_tokens"]+b["known_output_tokens"]
            else:
                self.view["tokens"]=None
            require(result["detection_event_id"]==self.data["event"],"RESULT_JOIN")
            if kind=="GAIA":
                self.show("Gaia",(result.get("diagnosis") or {}).get("classification",result["status"]),
                          f'{result["latency_ms"]/1000:.2f} s · {result["reason"] or "phân tích cảnh báo"}')
            elif result["status"]=="ACTION_COMPLETED":
                self.show("Kiểm chứng","A · 403   /   B · 200","B tạo, đọc, xóa, kiểm tra lại đơn · 201 → 200 → 200 → 404")
            else:
                self.show("Hephaestus",result["status"],result["reason"])
        elif kind=="PROJECTED" and msg["count"]:
            self.show("Kubelet","Pod đọc thấy luật",str(msg["seconds"])+" s từ lúc bắt đầu đợi tệp")
        elif kind=="RESTORED":
            self.restored=True
            self.show("Hoàn nguyên","A · HTTP 200","Đã gỡ luật và kiểm tra lại nguồn A")

    def actor(self, role):
        self.check_pod()
        target = "nemesis" if role in ("create","delete") else role
        args = K+["exec","-i","-n",NAMESPACE,POD,"-c",target,"--","/usr/bin/python3","-B",
                  "/demo/scripts/"+self.script,role]
        with (self.folder/(role+".log")).open("xb") as log, subprocess.Popen(
                args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log) as p:
            lines=queue.Queue()
            def reader():
                for line in p.stdout:
                    lines.put(line)
                lines.put(None)
            threading.Thread(target=reader,daemon=True).start()
            try:
                p.stdin.write(canonical(self.data)+b"\n")
                p.stdin.flush()
                while True:
                    line=lines.get(timeout=110 if role=="hephaestus" else 40)
                    if line is None:
                        break
                    reply=self.handle(role,json.loads(line))
                    if reply is not None:
                        p.stdin.write(canonical(reply)+b"\n")
                        p.stdin.flush()
                require(p.wait(timeout=8)==0,"ACTOR_"+role)
            finally:
                if p.poll() is None:
                    p.kill()

    def cleanup(self):
        if not self.ns:
            return
        obj=get("namespace",NAMESPACE)
        require(obj["metadata"]["uid"]==self.ns and obj["metadata"]["labels"][OWNER]==self.scope,"NAMESPACE_OWNER")
        if self.topic:
            self.actor("delete")
            require(not self.topic,"KAFKA_DELETE")
        require(all(x["metadata"]["uid"]==self.pod for x in get("pods","-n",NAMESPACE)["items"]),"OTHER_POD")
        kub("delete","--raw=/api/v1/namespaces/"+NAMESPACE,"-f","-",
            obj=dict(apiVersion="v1",kind="DeleteOptions",preconditions=dict(uid=self.ns)))
        kub("wait","--for=delete","namespace/"+NAMESPACE,"--timeout=75s",limit=85)
        require(not kub("get","namespace",NAMESPACE,"--ignore-not-found","-o","name"),"CLEANUP")
        self.log(dict(kind="CLEANUP",namespace_absent=True,topic_removed=not self.topic))

    def run(self):
        self.show("Khởi tạo","Đang kiểm tra","Kubernetes · k3d-zero-door")
        try:
            try:
                self.prepare()
                for role in ("nemesis","gaia","hephaestus"):
                    resources()
                    self.actor(role)
                require(self.restored and self.writes==2 and self.view["calls"]==2,"INCOMPLETE")
            finally:
                self.cleanup()
        except BaseException as err:
            self.show("Dừng",type(err).__name__,"Xem biên nhận cục bộ","STOP")
            raise
        self.show("Kết thúc","Đã dọn demo","Đã xác nhận topic và namespace không còn.","DONE")


if __name__=="__main__":
    Demo(HttpxTransport(os.environ.pop("OPENAI_API_KEY"))).run()
