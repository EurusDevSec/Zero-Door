"""One teaching comparison on local Boutique. No formal trials or shared agent consumers."""
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time

from demo_chain import Demo, GAIA, HttpxTransport, canonical, get, kub, new_id, require, resources
from demo_checkout_actor import INSTRUCTIONS, Proposal
from event_pipeline.contract import Producer
from measurement.flows import Flow, Memory, boutique_spec, request
from measurement.recovery import evaluate
from r1_baseline_runtime import FORM

SERVICE = "checkoutservice"
NS = "target-app"
TARGET = ("deployment", SERVICE, "-n", NS)
ORIGIN = "http://127.0.0.1:18080"


def packet(ctx, symptom):
    # Generated only after observing the business failure and the pinned Deployment state.
    message = ("Online Boutique: previously healthy checkout with one replica. Home HTTP 200, "
               f"product and cart succeeded, checkout {symptom}. Checkout desired=0 ready=0, no endpoints.")
    detection = Producer("detector", "checkout-demo/1", {
        "clock_id":"host", "clock_source":"UNKNOWN", "resolution_ms":None
    }).event(ctx, "DETECTED", dict(rule_id="CHECKOUT_FAILED", rule_version="1",
        signature="checkout/unavailable", metric="checkout_error", value=1, threshold=0,
        severity="CRITICAL", description=message), "o.alert",
        target=dict(namespace=NS, service=SERVICE, flow="checkout"), alert_id=new_id("alt"))
    return dict(detection=detection, evidence=dict(metric=dict(name="checkout_error",value=1,threshold=0),
                log=dict(message=message, observed_at=None)))


def identity(obj, base, replicas, generation):
    meta = obj["metadata"]
    require(meta["name"] == SERVICE and meta["namespace"] == NS and not meta.get("deletionTimestamp")
            and meta["uid"] == base["metadata"]["uid"] and meta["generation"] == generation
            and obj["spec"] == dict(base["spec"], replicas=replicas), "CHECKOUT_DRIFT")


def ready(obj, count):
    s = obj["status"]
    return (s.get("observedGeneration") == obj["metadata"]["generation"]
            and all(s.get(k, 0) == count for k in
                    ("replicas","readyReplicas","availableReplicas","updatedReplicas")))


def decision(msg, event):
    require(msg["status"] == "OK", "NO_MODEL_DECISION")
    choice = Proposal.model_validate(msg["choice"])
    require(choice.evidence_id == event and choice.action == "RESTORE_REPLICAS", "NOT_AUTHORIZED")
    return choice.action


class Checkout(Demo):
    roles = ("nemesis","gaia","hephaestus")
    script = "demo_checkout_actor.py"
    instructions = {"gaia":GAIA, "hephaestus":INSTRUCTIONS}
    output = "checkout.json"
    subdir = "checkout"

    def __init__(self, transport, *, single=False):
        super().__init__(transport)
        self.files["scripts/"+self.script] = Path(__file__).with_name(self.script).read_text(encoding="utf8")
        self.ctx.update(method_version="checkout-demo/1",
                        config_ref="sha256:"+hashlib.sha256(canonical(self.files)).hexdigest())
        self.flow = Flow(boutique_spec("OLJCESPC7Z", "Sunglasses", FORM), ORIGIN, [ORIGIN])
        self.memory = Memory()
        self.single = single
        self.view.update(scenario="checkout",metrics={},phase="START",single=single)
        self.ai = self.owned = False
        self.count = 0
        self.reads = []
        self.limit = time.monotonic()+480

    def endpoints(self, count):
        obj = get("endpoints",SERVICE,"-n",NS)
        addresses = [a for subset in obj.get("subsets") or [] for a in subset.get("addresses") or []]
        require(obj["metadata"]["uid"] == self.endpoints_uid and len(addresses) == count, "ENDPOINT_DRIFT")
        self.log(dict(kind="ENDPOINTS",ready=count,uid=self.endpoints_uid))

    def handle(self, role, msg):
        kind = msg["kind"]
        if kind == "INFERENCE":
            require(role in self.instructions and time.monotonic() < self.limit, "CALL_BOUND")
            expected = self.data["packet"]
            if role == "hephaestus":
                expected = dict(expected, diagnosis=self.diagnosis)
            require(json.loads(msg["payload"]["input"]) == expected, "MODEL_INPUT")
            return self.infer(role, msg)
        self.log(dict(actor=role,message=msg))
        if kind in ("TOPIC_CREATED","TOPIC_REMOVED"):
            require(msg["topic"] == self.scope, "TOPIC")
            self.topic = kind == "TOPIC_CREATED"
        elif kind == "ACK":
            index = {"nemesis":0, "gaia":1}[role]
            item = self.data["packet"]
            if index:
                item = dict(item, diagnosis=self.diagnosis)
            require(msg["topic"] == self.scope and msg["offset"] == index and msg["event"] == self.data["event"]
                    and msg["digest"] == hashlib.sha256(canonical(item)).hexdigest(), "KAFKA_ACK")
            self.data["digest"] = msg["digest"]
        elif kind == "READ":
            index = {"gaia":0, "hephaestus":1}[role]
            require(len(self.reads) == index == msg["offset"] and msg["digest"] == self.data["digest"], "KAFKA_READ")
            self.reads.append(index)
        elif kind in ("GAIA","PROPOSAL"):
            result = msg["result"] if kind == "GAIA" else msg
            b = result["budget"]
            require(role in self.called and b["run_id"] == self.ctx["run_id"]
                    and b["attempts_dispatched"] == 1 and b["cost_estimate_complete"] and not b["blocked"], "USAGE")
            self.view["calls"] += 1
            self.view["tokens"] += b["known_input_tokens"] + b["known_output_tokens"]
            if kind == "GAIA":
                require(role == "gaia" and result["status"] == "OK" and result["detection_event_id"] == self.data["event"]
                        and result["diagnosis"]["classification"] == "APPLICATION_ERROR", "GAIA_STOP")
                self.diagnosis = dict(status="OK",event=self.data["event"],classification="APPLICATION_ERROR")
                self.show("Gaia","Lỗi ứng dụng","Kafka · offset 0 nhận đúng sự kiện đặt hàng lỗi")
            else:
                require(role == "hephaestus" and self.reads == [0,1], "ACTOR")
                choice = decision(msg, self.data["event"])
                self.accepted = True
                self.show("Hephaestus",choice,"Kafka · offset 1 nhận đúng chẩn đoán của Gaia")
        else:
            raise RuntimeError("UNEXPECTED_RPC")

    def change(self, cause):
        # The model never selects the patch, namespace, service or count.
        down = cause == "DEMO"
        if not down:
            require(self.owned and (cause == "RESCUE" or (self.ai and cause == "MODEL" and self.accepted
                    and self.view["calls"] == 2) or (not self.ai and cause == "CONTROL_RESET")), "WRITE_GUARD")
        if cause != "RESCUE":
            resources()
            require(time.monotonic() < self.limit and not get("hpa","-n",NS)["items"], "TIME_OR_HPA")
        current = get(*TARGET)
        m = current["metadata"]
        original = self.base["metadata"]["generation"]
        if cause == "RESCUE" and current["spec"]["replicas"] == 1:
            require(m["generation"] in (original,original+2), "RESCUE_DRIFT")
            identity(current,self.base,1,m["generation"])
            self.owned = False
            return
        identity(current,self.base,int(down),original+int(not down))
        if cause != "RESCUE":
            require(ready(current,int(down)), "UNSETTLED")
            self.endpoints(int(down))
        patch = [dict(op="test",path="/metadata/"+key,value=m[key]) for key in ("uid","resourceVersion")]
        patch.extend([dict(op="test",path="/spec/replicas",value=int(down)),
                      dict(op="replace",path="/spec/replicas",value=int(not down))])
        self.log(dict(kind="INTENT",cause=cause,uid=m["uid"],version=m["resourceVersion"],desired=int(not down)))
        self.owned = True
        after = json.loads(kub("patch",*TARGET,"--type=json","-p",json.dumps(patch),"-o","json",limit=12))
        identity(after,self.base,int(not down),m["generation"]+1)
        self.owned = down
        self.log(dict(kind="API_ACCEPTED",cause=cause,version=after["metadata"]["resourceVersion"],
                      generation=after["metadata"]["generation"],uid=m["uid"]))
        if cause == "MODEL":
            self.show("Guard","Kubernetes đã nhận","Đúng UID và cấu hình · 0 → 1 replica · chờ Ready")

    def settle(self, count):
        if count:
            kub("rollout","status","deployment/"+SERVICE,"-n",NS,"--timeout=75s",limit=82)
        else:
            kub("wait","--for=delete","pod","-n",NS,"-l","app="+SERVICE,"--timeout=55s",limit=62)
        obj = get(*TARGET)
        identity(obj,self.base,count,self.base["metadata"]["generation"]+1+count)
        require(ready(obj,count), "NOT_READY")
        self.log(dict(kind="ACTION_COMPLETED",ready=count,uid=obj["metadata"]["uid"]))

    def serving(self):
        # A Deployment may be Ready while the Service or the caller is still catching up.
        resources()
        obj = get(*TARGET)
        identity(obj,self.base,1,self.base["metadata"]["generation"]+2)
        require(ready(obj,1), "READINESS_LOST")
        self.endpoints(1)

    def purchase(self, phase):
        require(self.count < (5 if self.single else 9) and time.monotonic() < self.limit, "PROBE_CAP")
        self.count += 1
        start = time.perf_counter_ns()
        # Share one deadline across the five steps. Never retry an ambiguous order.
        row = self.flow.run(start+12_000_000_000,threading.Event(),self.memory)
        end = time.perf_counter_ns()
        sample = dict(event_id=new_id("evt"),seq=self.count,probe_id="boutique",probe_version="demo/1",
                      flow="checkout",t=start//1000000,end=end//1000000,ok=row["ok"])
        self.log(dict(kind="PURCHASE",phase=phase,ai=self.ai,sample=sample,receipt=row))
        require(all(v == "DONE" for v in row["cleanup"].values()), "CART_UNCLEAN")
        if phase == "during" or (phase == "initial_check" and not row["ok"]):
            require(not row["ok"] and len(row["steps"]) == 5
                    and row["steps"][0]["status"] == 200 and all(s["ok"] for s in row["steps"][:4])
                    and row["steps"][-1]["name"] == "checkout" and row["cleanup"].get("cart") == "DONE", "EFFECT_UNKNOWN")
            failed = row["steps"][-1]
            if phase == "initial_check":
                require(row["reason"] == "STATUS_500" and failed["status"] == 500, "ORDER_UNVERIFIED")
                self.show("Giao dịch","HTTP 500 sau Ready","Giữ mẫu lỗi · kiểm tra lại dịch vụ bằng phiên mua mới")
                return sample
            if row["reason"] == "STATUS_500" and failed["status"] == 500:
                self.symptom = "HTTP 500"
            elif (row["reason"] == "TRANSACTION_DEADLINE" and row["detail"] == "TIMEOUT"
                  and failed["status"] is None and failed["ms"] >= 5000):
                self.symptom = "timeout"
            else:
                raise RuntimeError("EFFECT_UNKNOWN")
            # A timeout alone says nothing about the cause or whether the order was placed.
            check = get(*TARGET)
            identity(check,self.base,0,self.base["metadata"]["generation"]+1)
            require(self.owned and ready(check,0), "EFFECT_DRIFT")
            self.endpoints(0)
        else:
            require(row["ok"] and row["captures"].get("order_id_sha256_16"), "ORDER_UNVERIFIED")
        return sample

    def phase(self, ai):
        self.ai = ai
        self.view["phase"] = "AI" if ai else "CONTROL"
        current = get(*TARGET)
        if ai and not self.single:
            identity(current, self.base, 1, self.base["metadata"]["generation"]+2)
        else:
            self.endpoints_uid = get("endpoints",SERVICE,"-n",NS)["metadata"]["uid"]
        self.base = current
        require(self.base["spec"]["replicas"] == 1 and ready(self.base,1), "BASELINE")
        if ai and not self.single:
            # Same storefront, same Deployment version. Do not double count the boundary order.
            require(self.boundary["ok"] and self.boundary["seq"] == self.count, "BOUNDARY_ORDER")
            self.log(dict(kind="BASELINE_REFERENCE",event_id=self.boundary["event_id"]))
            self.show("Có AI","Checkout 1/1","Mốc ban đầu dùng đơn vừa xác minh ở cuối lượt đối chứng")
        else:
            self.purchase("before")
            self.show("Có AI" if ai else "Đối chứng","Đơn hàng thành công","Checkout 1/1 · xác nhận mã đơn mới")
        try:
            self.change("DEMO")
            start = time.perf_counter_ns()
            self.settle(0)
            failure = self.purchase("during")
            detected = time.perf_counter_ns()
            self.show("Phát hiện","Checkout "+self.symptom,"Trang chủ 200 · giỏ đúng · 0 replica và 0 endpoint")
            self.view["metrics"]["symptom"] = self.symptom
            if not ai:
                first = self.symptom
                time.sleep(20)
                self.purchase("during")
                self.view["metrics"]["control"] = first+" → "+self.symptom
                self.change("CONTROL_RESET")
            else:
                evt = packet(self.ctx,self.symptom)
                self.data.update(packet=evt,event=evt["detection"]["event_id"])
                self.view["event"] = self.data["event"]
                for role in self.roles:
                    resources()
                    self.actor(role)
                self.view["metrics"]["decision"] = round((time.perf_counter_ns()-detected)/1e9,2)
                self.change("MODEL")
            self.settle(1)
            if ai:
                self.show("Kubernetes","Checkout 1/1 Ready","Chờ endpoint phục vụ rồi xác minh bằng đơn mới")
            kub("wait","-n",NS,"endpoints/"+SERVICE,"--for=jsonpath={.subsets[0].addresses[0].ip}",
                "--timeout=15s",limit=19)
            self.serving()
            # The control reset needs one baseline order. Only the AI path claims two new orders.
            required = 2 if ai else 1
            orders = [self.purchase("initial_check")]
            if not orders[0]["ok"]:
                # One 5s sampling interval after a definitive checkout 500. Never resubmit the cart.
                time.sleep(5)
                self.serving()
                orders.append(self.purchase("after"))
            if ai:
                orders.append(self.purchase("after"))
            self.serving()
            result = evaluate([failure]+orders,failure["t"],k=required,s_ms=0,gap_ms=15000,cap_ms=300000)
            require(result["verified"] is not None, "UNVERIFIED")
            self.log(dict(kind="RECOVERY_VERIFIED",cause="MODEL" if ai else "CONTROL_RESET",
                          result=result,config_to_detection_s=(detected-start)/1e9,
                          detect_to_verified_s=(orders[-1]["end"]-detected/1e6)/1000))
            if ai:
                self.view["metrics"]["verified"] = round((orders[-1]["end"]-detected/1e6)/1000,2)
                self.show("Xác minh","Hai đơn cuối thành công","Hai phiên độc lập · không đo độ ổn định dài hạn")
            else:
                self.boundary = orders[-1]
                self.show("Sau 20 giây","Vẫn lỗi → đã trả lại","Bộ thử hoàn nguyên · 1 đơn mới thành công")
        finally:
            if self.owned:
                self.log(dict(kind="RESCUE_REQUIRED"))
                self.change("RESCUE")
                kub("rollout","status","deployment/"+SERVICE,"-n",NS,"--timeout=75s",limit=82)
                require(ready(get(*TARGET),1),"RESCUE_UNCONFIRMED")
                self.log(dict(kind="RESCUE_READY"))

    def run(self):
        try:
            try:
                self.prepare()
                # The first storefront page can wait for the optional ad service on a cold cluster.
                start = time.perf_counter_ns()
                home = request(ORIGIN+"/", deadline_ns=start+6_000_000_000)
                self.log(dict(kind="WARMUP",status=home.status,elapsed_ms=(time.perf_counter_ns()-start)/1e6))
                require(home.status == 200 and b"/product/OLJCESPC7Z" in home.body,"STOREFRONT_COLD")
                if not self.single:
                    self.phase(False)
                self.phase(True)
            finally:
                self.cleanup()
        except BaseException as err:
            self.show("Dừng",type(err).__name__,"Kiểm tra biên nhận và hoàn nguyên riêng. Không ghi nhận thành công.","STOP")
            raise
        self.show("Kết thúc","Đã dọn demo","Đã xóa topic và namespace tạm. Checkout giữ 1 replica.","DONE")


if __name__ == "__main__":
    require(sys.argv[1:] in ([],["--single"]),"ARGUMENTS")
    Checkout(HttpxTransport(os.environ.pop("OPENAI_API_KEY")),single=bool(sys.argv[1:])).run()
