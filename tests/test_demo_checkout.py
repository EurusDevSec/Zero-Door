"""No live sockets, provider, subprocesses, or data from research cohorts."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"infrastructure/scripts"))
import demo_checkout as d
import demo_chain as chain
import demo_chain_actor as actors
import demo_checkout_actor as checkout_actor


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(chain,"OUT",Path(folder)))
        self.enterContext(patch("subprocess.Popen",side_effect=AssertionError("no subprocess")))
        self.enterContext(patch.object(d.HttpxTransport,"send",side_effect=AssertionError("no provider")))
        self.enterContext(patch.object(d,"resources"))
        self.enterContext(patch.object(chain,"resources"))
        self.enterContext(patch("time.sleep"))
        self.obj = dict(metadata=dict(uid="uid",resourceVersion="a",generation=42,
                        namespace=d.NS,name=d.SERVICE),spec=dict(replicas=1,image="pinned"))
        self.calls = []
        self.enterContext(patch.object(d,"get",side_effect=self.get))
        self.enterContext(patch.object(d,"kub",side_effect=self.kub))
        self.demo = d.Checkout(self)
        self.home = self.enterContext(patch.object(d,"request"))
        self.home.return_value.status = 200
        self.home.return_value.body = b"/product/OLJCESPC7Z"
        self.enterContext(patch.object(self.demo.flow,"run",side_effect=self.buy))
        self.enterContext(patch.object(self.demo,"prepare"))
        self.enterContext(patch.object(self.demo,"cleanup"))
        self.enterContext(patch.object(self.demo,"actor",side_effect=self.actor))
        self.selected = "RESTORE_REPLICAS"
        self.enterContext(patch.object(actors,"Transport",return_value=self))
        self.enterContext(patch.object(actors,"tell",side_effect=self.tell))
        self.enterContext(patch.object(actors,"consume",side_effect=self.consume))
        self.enterContext(patch.object(actors,"KafkaProducer"))
        self.enterContext(patch.object(actors,"send",side_effect=self.publish))
        self.enterContext(patch.object(actors,"Trace",side_effect=lambda _,ctx: actors.Journal(folder,ctx)))

    def get(self,*args):
        if args[0] == "hpa":
            return dict(items=[])
        if args[0] == "endpoints":
            return dict(metadata=dict(uid="ep"),subsets=[dict(addresses=[{}]*self.obj["spec"]["replicas"])])
        self.assertEqual(args,d.TARGET)
        n = self.obj["spec"]["replicas"]
        return dict(deepcopy(self.obj), status=dict(observedGeneration=self.obj["metadata"]["generation"],
                replicas=n,readyReplicas=n,availableReplicas=n,updatedReplicas=n))

    def kub(self,op,*args,**kw):
        if op != "patch":
            self.assertIn(op,("rollout","wait"))
            return ""
        self.assertEqual(args[:4],d.TARGET)
        tests = json.loads(args[args.index("-p")+1])
        self.assertEqual([v["value"] for v in tests[:-1]],
                         ["uid",self.obj["metadata"]["resourceVersion"],self.obj["spec"]["replicas"]])
        self.assertEqual(tests[-1]["path"],"/spec/replicas")
        self.obj["metadata"]["generation"] += 1
        self.obj["metadata"]["resourceVersion"] += "a"
        self.obj["spec"]["replicas"] = tests[-1]["value"]
        return json.dumps(self.obj)

    def buy(self,*args,**kw):
        up = self.obj["spec"]["replicas"] == 1
        return dict(ok=up,reason=None if up else "STATUS_500",cleanup={} if up else {"cart":"DONE"},
            captures={"order_id_sha256_16":"new"} if up else {},
            steps=[dict(ok=True,status=200)]*4+[dict(name="checkout",ok=up,status=200 if up else 500)])

    def tell(self,kind,**message):
        self.demo.handle(self.role, dict(kind=kind,**message))

    def publish(self,producer,topic,packet,offset):
        self.packet = deepcopy(packet)
        self.tell("ACK",topic=topic,offset=offset,event=packet["detection"]["event_id"],
                  digest=hashlib.sha256(d.canonical(packet)).hexdigest())

    def consume(self,topic,offset,digest):
        self.tell("READ",offset=offset,digest=digest)
        return deepcopy(self.packet)

    def actor(self,role):
        self.role = role
        if role == "nemesis":
            return self.publish(None,self.demo.scope,self.demo.data["packet"],0)
        asyncio.run(checkout_actor.execute(role,self.demo.data))

    async def send(self,payload,timeout):
        self.calls.append(self.role)
        event = self.demo.data["event"]
        self.assertEqual(payload["instructions"],self.demo.instructions[self.role])
        self.demo.called.add(self.role)
        answer = (dict(classification="APPLICATION_ERROR",summary="Checkout failed",confidence=1.0,evidence_ids=[event])
                  if self.role=="gaia" else dict(action=self.selected,evidence_id=event))
        return dict(status=200,body=dict(model=chain.MODEL,status="completed",
            usage=dict(input_tokens=20,output_tokens=10,total_tokens=30),
            output=[dict(type="message",role="assistant",status="completed",
                         content=[dict(type="output_text",text=json.dumps(answer))])]))

    def events(self,kind):
        return [x for x in map(json.loads,(self.demo.folder/"events.jsonl").read_bytes().splitlines()) if x.get("kind")==kind]

    def test_full_comparison(self):
        self.demo.run()
        self.assertEqual(self.calls,["gaia","hephaestus"])
        self.assertEqual(self.demo.count,7)
        self.assertEqual(self.events("BASELINE_REFERENCE")[0]["event_id"],
                         self.events("PURCHASE")[3]["sample"]["event_id"])
        self.assertEqual(self.demo.view["state"],"DONE")
        self.assertEqual([x["cause"] for x in self.events("RECOVERY_VERIFIED")],["CONTROL_RESET","MODEL"])
        self.assertEqual(self.obj["spec"]["replicas"],1)

    def test_cold_home_stops_before_any_purchase_or_write(self):
        self.home.return_value.status = 503
        with self.assertRaisesRegex(RuntimeError,"STOREFRONT_COLD"):
            self.demo.run()
        self.assertEqual(self.demo.count,0)
        self.assertFalse(self.events("INTENT"))
        self.assertFalse(self.calls)

    def test_purchase_uses_one_shared_deadline_and_no_replay(self):
        with patch.object(d.time, "perf_counter_ns", return_value=100):
            self.demo.purchase("before")
        call = self.demo.flow.run.call_args
        self.assertEqual(call.args[0],12_000_000_100)
        self.assertIsNone(call.kwargs.get("step_s"))
        self.demo.flow.run.assert_called_once()

    def test_abstention_triggers_rescue_only(self):
        self.selected = "ABSTAIN"
        with self.assertRaisesRegex(RuntimeError,"NOT_AUTHORIZED"):
            self.demo.run()
        self.assertEqual(self.events("INTENT")[-1]["cause"],"RESCUE")
        self.assertEqual(len(self.events("RECOVERY_VERIFIED")),1)
        self.assertEqual(self.obj["spec"]["replicas"],1)
        self.assertEqual(self.demo.view["state"],"STOP")

    def test_single_verified_timeout_does_not_report_http_500(self):
        self.demo.single = True
        def simulate(*a,**kw):
            row = self.buy()
            if not row["ok"]:
                row.update(reason="TRANSACTION_DEADLINE",detail="TIMEOUT")
                row["steps"][-1].update(status=None,ms=11967)
            return row
        self.demo.flow.run.side_effect=simulate
        self.demo.run()
        self.assertEqual(self.demo.count,4)
        self.assertEqual(self.demo.view["metrics"]["symptom"],"timeout")
        self.assertNotIn("500",self.demo.data["packet"]["detection"]["payload"]["description"])
        self.assertEqual([x["cause"] for x in self.events("INTENT")],["DEMO","MODEL"])

    def test_endpoint_drift_refused(self):
        self.demo.endpoints_uid="ep"
        with self.assertRaisesRegex(RuntimeError,"ENDPOINT_DRIFT"):
            self.demo.endpoints(0)

    def test_ready_then_500_is_preserved_before_two_new_successes(self):
        self.demo.single = True
        def first_error(*a,**kw):
            row = self.buy()
            if self.demo.count == 3:
                row.update(ok=False,reason="STATUS_500",cleanup={"cart":"DONE"},captures={})
                row["steps"][-1].update(ok=False,status=500)
            return row
        self.demo.flow.run.side_effect=first_error
        self.demo.run()
        self.assertEqual([x["sample"]["ok"] for x in self.events("PURCHASE")],[True,False,False,True,True])
        self.assertEqual(self.events("RECOVERY_VERIFIED")[0]["result"]["verified"]["sample_seq_range"],[4,5])
        self.assertEqual(len(self.events("API_ACCEPTED")),2)
        self.assertEqual(self.calls,["gaia","hephaestus"])

    def test_no_success_when_endpoint_is_ready_but_orders_still_fail(self):
        self.demo.single = True
        def fail(*a,**kw):
            row=self.buy()
            if self.demo.count>=3:
                row.update(ok=False,reason="STATUS_500",cleanup={"cart":"DONE"},captures={})
                row["steps"][-1].update(ok=False,status=500)
            return row
        self.demo.flow.run.side_effect=fail
        with self.assertRaisesRegex(RuntimeError,"ORDER_UNVERIFIED"):
            self.demo.run()
        self.assertFalse(self.events("RECOVERY_VERIFIED"))
        self.assertEqual(self.demo.view["state"],"STOP")

    def test_short_checkout_timeout_cannot_justify_restore(self):
        self.obj["spec"]["replicas"]=0
        row=self.buy()
        row.update(reason="TRANSACTION_DEADLINE",detail="TIMEOUT")
        row["steps"][-1].update(status=None,ms=436)
        self.demo.flow.run.side_effect=lambda *a,**kw:row
        with self.assertRaisesRegex(RuntimeError,"EFFECT_UNKNOWN"):
            self.demo.purchase("during")

    def test_mismatch_and_no_action(self):
        for a,e in [("RESTORE_REPLICAS","wrong"),("NO_ACTION","event")]:
            with self.assertRaises(RuntimeError):
                d.decision(dict(status="OK",choice=dict(action=a,evidence_id=e)),"event")

    def test_drift(self):
        for section,field in [("metadata","uid"),("metadata","generation"),("spec","image"),("spec","replicas")]:
            changed = deepcopy(self.obj)
            changed[section][field] = "other"
            with self.assertRaisesRegex(RuntimeError,"DRIFT"):
                d.identity(changed,self.obj,1,42)

    def test_ready_is_not_business_success(self):
        good = self.buy()
        good["captures"] = {}
        self.demo.flow.run.side_effect = lambda *a,**kw:good
        with self.assertRaisesRegex(RuntimeError,"ORDER_UNVERIFIED"):
            self.demo.run()
        self.assertEqual(self.obj["metadata"]["generation"],42)

    def test_error_before_checkout_is_not_evidence(self):
        self.obj["spec"]["replicas"]=0
        row = self.buy()
        row["steps"][0]["ok"] = False
        self.demo.flow.run.side_effect = lambda *a,**kw:row
        with self.assertRaisesRegex(RuntimeError,"EFFECT_UNKNOWN"):
            self.demo.purchase("during")

    def test_no_unowned_restore(self):
        with self.assertRaisesRegex(RuntimeError,"WRITE_GUARD"):
            self.demo.change("MODEL")

    def test_pod_and_original_demo(self):
        c=self.demo
        spec=chain.pod_spec(c.files,c.scope,c.roles)
        self.assertEqual(len(spec["containers"]),3)
        self.assertNotIn("policy",[v["name"] for v in spec["volumes"]])
        self.assertFalse(spec["automountServiceAccountToken"])
        self.assertEqual(len(chain.pod_spec(c.files,c.scope)["containers"]),4)
        for name,content in c.files.items():
            if name.endswith(".py"):
                compile(content,name,"exec")


if __name__=="__main__":
    unittest.main()
