"""ZER-43 defence path offline: ingress log -> Gaia -> gateway -> Hephaestus rules -> enforcer -> block list.

The gateway, detector, decision matrix, ModeGate and enforcer are the real ones over loopback HTTP. Only the
Kubernetes API is a fake. No Docker, Kafka, cluster, flood or model is used.
"""
import copy
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent-orchestrator"), str(ROOT / "tests")]
from agent_chain import CLOCK, AgentChain, FakeClaims
from event_pipeline.adapters import ActionParams
from event_pipeline.contract import Producer, new_id
from event_pipeline.incluster import ApiError, InCluster
from gaia import http_flood
from hephaestus import http_containment as hc
from hephaestus.enforcer import OtherExecutor
from measurement import metrics

MANIFEST = list(yaml.safe_load_all((ROOT / "infrastructure/manifests/http-containment-lab.yaml").read_text(encoding="utf-8")))
FLOOD = dict(namespace="kube-system", pod="traefik", target=dict(namespace="target-app", service="frontend"), traefik_service="target-app-frontend-80@kubernetes", window_sec=5, min_rate=8, min_active_sec=3, repeat_sec=60)
UID, POD_UID = "0a1b2c3d-0000-4000-8000-000000000001", "0a1b2c3d-0000-4000-8000-00000000000a"
BLOCK = dict(namespace="kube-system", config_map="zd-ingress-block", uid=UID, scope="http-flood-lab", pod="traefik", pod_uid=POD_UID, target=FLOOD["target"], source_cidrs=["10.42.0.0/16"],
             protected_ips=["10.42.0.9"], entry_point="web", service=FLOOD["traefik_service"], match="Host(`shop.lab`)", ttl_sec=100, max_rules=4, claim="zero-door/zd-claim-ingress")
SOURCES, CUSTOMER = ("10.42.0.21", "10.42.0.22", "10.42.0.23"), "10.42.0.31"


def line(source, status=200, service=FLOOD["traefik_service"]):
    return json.dumps({"ClientHost": source, "DownstreamStatus": status, "ServiceName": service, "RequestPath": "/"}).encode() + b"\n"


class FakeKube(FakeClaims):
    """One ConfigMap with resourceVersion semantics and the ingress pod that mounts it."""
    def __init__(self):
        super().__init__()
        self.doc = copy.deepcopy(MANIFEST[0])
        self.doc["metadata"].update(uid=UID, resourceVersion="1")
        self.pod = {"metadata": {"uid": POD_UID, "annotations": {}}}
        self.puts, self.wakes, self.fail, self.before_put = 0, 0, [], None

    def request(self, method, path, body=None):
        if path in self.claims:
            return self.claim_request(method, path, body)
        if self.fail and self.fail[0][0] == method:
            raise self.fail.pop(0)[1]
        if path == "/api/v1/namespaces/kube-system/pods/traefik":
            if method == "PATCH":
                assert set(body["metadata"]) == {"uid", "annotations"}
                if body["metadata"]["uid"] != self.pod["metadata"]["uid"]:
                    raise ApiError("PATCH", path, 422)
                self.pod["metadata"]["annotations"].update(body["metadata"]["annotations"])
                self.wakes += 1
            return copy.deepcopy(self.pod)
        assert path == "/api/v1/namespaces/kube-system/configmaps/zd-ingress-block"
        if method == "PUT":
            if self.before_put:
                change, self.before_put = self.before_put, None
                change()
            if body["metadata"]["resourceVersion"] != self.doc["metadata"]["resourceVersion"]:
                raise ApiError("PUT", path, 409)
            self.doc = copy.deepcopy(body)
            self.doc["metadata"]["resourceVersion"] = str(int(body["metadata"]["resourceVersion"]) + 1)
            self.puts += 1
            if self.fail and self.fail[0][0] == "AFTER_PUT":
                raise self.fail.pop(0)[1]
        return copy.deepcopy(self.doc)

    def rules(self):
        return json.loads(self.doc["data"]["rules.json"])

    def config(self):
        return yaml.safe_load(self.doc["data"]["block.yaml"])["http"]


class Chain(AgentChain):
    def setUp(self):
        super().setUp()
        self.kube, self.second = FakeKube(), 1000
        self.gaia = http_flood.HttpFloodObserver(self.client("detector"), None, http_flood.read_config(json.dumps(FLOOD)), clock=lambda: self.second)
        self.rules.rules.params = ActionParams(json.dumps({"service": "frontend", "actions": {"BLOCK_IP": {"ttl_s": 100}}}))
        self.enforcer = self.start()

    def start(self, state="ingress"):
        config = hc.read_config(json.dumps(BLOCK))
        return self.new_enforcer(hc.IngressBlock(self.kube, config, self.clock), config, self.kube, state)

    def reasons(self):
        return self.enforcer.journal.outcomes()

    def traffic(self, seconds=6, **rates):
        for _ in range(seconds):
            for source, rate in rates.items():
                for _ in range(rate):
                    self.gaia.observe(line(source.replace("_", ".")[1:]))
            self.second += 1
            self.gaia.tick()

    def flood(self):
        self.traffic(**{"_" + s.replace(".", "_"): 12 for s in SOURCES}, _10_42_0_31=4)

    def block(self, source, observed_at, block=None):
        self.enforcer.holds(take=True)
        return (block or self.enforcer.actuator).apply("BLOCK_IP", new_id("act"), new_id("dec"), dict(FLOOD["target"], source_ip=source), observed_at, self.enforcer.journal)


class Containment(Chain):
    def test_three_sources_are_reported_decided_and_blocked_and_the_customer_is_not(self):
        self.flood()
        found = self.events("DETECTED")
        self.assertEqual(sorted(SOURCES), sorted(e["target"]["source_ip"] for e in found))
        self.decide()
        self.assertEqual(["BLOCK_IP"] * 3, [e["payload"]["proposal"]["action_type"] for e in self.events("DECISION")])
        self.enforcer.poll()
        self.assertEqual(sorted(SOURCES), sorted(r["source_ip"] for r in self.kube.rules()))
        router = self.kube.config()["routers"]["zd-deny"]
        self.assertEqual("(" + " || ".join(f"ClientIP(`{s}`)" for s in SOURCES) + ") && Host(`shop.lab`)", router["rule"])  # only the lab's own route
        self.assertNotIn(CUSTOMER, self.kube.doc["data"]["block.yaml"])
        self.assertEqual(3, self.kube.wakes)
        chain = self.events("HEAL_STARTED", "API_ACCEPTED")
        self.assertEqual(3, len({e["action_id"] for e in chain}))
        self.assertEqual({"executor"}, {e["source_component"] for e in chain})
        self.assertEqual({d["event_id"] for d in self.events("DECISION")}, {e["causation_id"] for e in chain})
        # A new process does not repeat a finished action, and has nothing to refresh.
        version = self.kube.doc["metadata"]["resourceVersion"]
        self.enforcer.poll()
        self.start().poll()
        self.assertEqual((version, 6, 3), (self.kube.doc["metadata"]["resourceVersion"], len(self.events("HEAL_STARTED", "API_ACCEPTED")), self.kube.wakes))
        self.assertEqual([], self.events("ACTION_COMPLETED"))  # this process cannot see the 403, so it does not claim success

    def test_the_recorded_proposal_is_complete_for_the_unchanged_scorer(self):
        self.flood()
        self.decide()
        truth = dict(decision_required=True, case_class="C2", acceptable_actions=["BLOCK_IP"], constraints={"BLOCK_IP": {"ttl_s_min": 30, "ttl_s_max": 600}})
        for decision in self.events("DECISION"):
            self.assertEqual(("CORRECT", None), metrics.assess(decision, dict(gt=truth, gt_conflict=False, targets=["frontend"], req={"payload": {"s_att": list(SOURCES)}})))
            self.assertEqual("INCORRECT", metrics.assess(decision, dict(gt=truth, gt_conflict=False, targets=["frontend"], req={"payload": {"s_att": [CUSTOMER]}}))[0])

    def test_blocks_expire_without_help_and_leave_a_valid_file(self):
        self.flood()
        self.decide()
        self.enforcer.poll()
        self.skew = 101
        self.enforcer.poll()
        self.assertEqual([], self.kube.rules())
        self.assertEqual({"middlewares"}, set(self.kube.config()))
        self.assertEqual(yaml.safe_load(MANIFEST[0]["data"]["block.yaml"]), {"http": self.kube.config()})

    def test_a_restart_finishes_a_refresh_that_was_lost_and_only_that(self):
        self.block(SOURCES[0], self.clock())
        self.skew, self.kube.fail = 101, [("PATCH", ApiError("PATCH", "pods", 500))]
        with self.assertRaises(ApiError):
            self.enforcer.poll()  # the rule is gone from the ConfigMap, the pod was not told
        self.assertEqual(([], 1), (self.kube.rules(), self.kube.wakes))
        self.start().poll()
        self.start().poll()
        self.assertEqual(2, self.kube.wakes)

    def test_a_lost_answer_or_a_concurrent_edit_never_loses_or_doubles_a_rule(self):
        self.flood()
        self.decide()
        self.kube.fail = [("PATCH", ApiError("PATCH", "pods", 500))] * 2  # rule written, wake-up failed
        with self.assertRaises(ApiError):
            self.enforcer.poll()
        self.assertEqual(1, len(self.kube.rules()))
        self.kube.before_put = lambda: self.kube.doc["metadata"].update(resourceVersion="50")
        self.enforcer.poll()
        self.assertEqual(3, len(self.kube.rules()))
        self.assertEqual((3, 3, 0), tuple(len(self.events(k)) for k in ("HEAL_STARTED", "API_ACCEPTED", "ACTION_COMPLETED")))

    def test_a_rule_that_would_already_have_expired_is_not_written(self):
        short = hc.IngressBlock(self.kube, hc.read_config(json.dumps(dict(BLOCK, ttl_sec=10))), self.clock)
        with self.assertRaisesRegex(hc.Refused, "BLOCK_ALREADY_EXPIRED"):
            self.block(SOURCES[0], self.clock() - 30, short)
        self.assertEqual((0, 0), (self.kube.puts, self.kube.wakes))

        def slow():  # the first write conflicts and the time runs out meanwhile
            self.kube.doc["metadata"].update(resourceVersion="50")
            self.skew = 11
        self.kube.before_put = slow
        with self.assertRaisesRegex(hc.Refused, "BLOCK_ALREADY_EXPIRED"):
            self.block(SOURCES[0], self.clock() - 1, short)
        self.assertEqual(0, self.kube.puts)

    def lost_answer(self, later):
        self.traffic(_10_42_0_21=12)
        self.decide()
        self.kube.fail = [("AFTER_PUT", TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.enforcer.poll()
        self.enforcer, self.skew = self.start(), later
        self.enforcer.poll()
        self.assertEqual((["ACCEPTED"], 1), (self.reasons(), len(self.events("API_ACCEPTED"))))
        return [r["source_ip"] for r in self.kube.rules()]

    def test_a_written_rule_is_recognised_even_when_the_evidence_is_old(self):
        self.assertEqual([SOURCES[0]], self.lost_answer(61))

    def test_a_written_rule_is_recognised_even_when_it_has_expired(self):
        self.assertEqual([], self.lost_answer(101))

    def test_a_process_without_the_claim_does_not_clean_up_or_refresh(self):
        self.block(SOURCES[0], self.clock())
        self.skew = 101
        writes = (self.kube.puts, self.kube.wakes)
        second = self.start("another-state-file")
        with self.assertRaises(OtherExecutor):
            second.poll()
        self.kube.claims[second.claim_path]["data"] = {"owner": second.journal.owner}  # taken over while the first still runs
        with self.assertRaises(OtherExecutor):
            self.enforcer.poll()
        self.kube.claims[second.claim_path].pop("data")
        with self.assertRaises(OtherExecutor):
            self.enforcer.poll()
        self.assertEqual((writes, 1), ((self.kube.puts, self.kube.wakes), len(self.kube.rules())))

    def test_a_rule_that_a_person_removed_after_a_lost_answer_is_not_written_again(self):
        self.traffic(_10_42_0_21=12)
        self.decide()
        self.kube.fail = [("AFTER_PUT", TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.enforcer.poll()
        self.kube.doc["data"] = copy.deepcopy(MANIFEST[0]["data"])
        self.kube.doc["metadata"]["resourceVersion"] = "50"
        self.enforcer.poll()
        self.assertEqual((["CHANGE_UNATTRIBUTED"], [], 1, 0), (self.reasons(), self.kube.rules(), self.kube.puts, len(self.events("API_ACCEPTED", "ACTION_COMPLETED"))))

    def test_a_rule_that_the_api_refused_is_not_written_later(self):
        self.traffic(_10_42_0_21=12)
        self.decide()
        self.kube.fail = [("PUT", ApiError("PUT", "configmaps", 403))]
        for _ in range(3):
            try:
                self.enforcer.poll()
            except ApiError:
                pass  # the process loop logs it and goes on
            self.enforcer = self.start()
        self.assertEqual((["API_REFUSED"], [], 0), (self.reasons(), self.kube.rules(), self.kube.puts))
        self.assertEqual(["FAILED"], [e["payload"]["status"] for e in self.events("ACTION_COMPLETED")])

    def test_a_refused_refresh_does_not_hide_that_the_rule_was_accepted(self):
        self.traffic(_10_42_0_21=12)
        self.decide()
        self.kube.fail = [("PATCH", ApiError("PATCH", "pods", 403))] * 2
        with self.assertRaises(ApiError):
            self.enforcer.poll()  # the rule is reported, then the cleanup round tries the refresh again and says why not
        self.assertEqual([False], [e["payload"]["refreshed"] for e in self.events("API_ACCEPTED")])
        self.enforcer.poll()
        self.assertEqual((1, 1, ["ACCEPTED"]), (self.kube.puts, self.kube.wakes, self.reasons()))

    def test_a_rule_that_expires_while_the_pod_is_read_is_not_written(self):
        short, request = hc.IngressBlock(self.kube, hc.read_config(json.dumps(dict(BLOCK, ttl_sec=10))), self.clock), self.kube.request

        def slow(method, path, body=None):
            if (method, path) == ("GET", short.pod_path):
                self.skew = 11
            return request(method, path, body)
        self.kube.request = slow
        with self.assertRaisesRegex(hc.Refused, "BLOCK_ALREADY_EXPIRED"):
            self.block(SOURCES[0], self.clock(), short)
        self.assertEqual((0, 0), (self.kube.puts, self.kube.wakes))

    def test_refuses_foreign_state_old_evidence_and_protected_or_outside_addresses(self):
        for source in ("10.42.0.9", "10.43.0.5", "8.8.8.8", "10.42.0.021"):
            with self.subTest(source), self.assertRaises(ValueError):
                self.block(source, self.clock())
        with self.assertRaisesRegex(hc.Refused, "SOURCE_EVIDENCE_AGE"):
            self.block(SOURCES[0], self.clock() - 61)
        self.assertEqual([], self.kube.rules())
        self.kube.doc["metadata"]["uid"] = UID[:-1] + "2"
        with self.assertRaisesRegex(hc.Refused, "STATE_OWNER"):
            self.block(SOURCES[0], self.clock())

    def test_another_pod_or_an_inconsistent_block_list_is_never_written(self):
        self.kube.pod["metadata"]["uid"] = POD_UID[:-1] + "b"
        with self.assertRaisesRegex(hc.Refused, "POD_CHANGED"):
            self.block(SOURCES[0], self.clock())
        self.assertEqual((0, 0), (self.kube.puts, self.kube.wakes))
        self.kube.pod["metadata"]["uid"] = POD_UID
        self.block(SOURCES[0], self.clock())
        clean, rule = copy.deepcopy(self.kube.doc["data"]), self.kube.rules()[0]
        for name, change in {"customer in the file only": {"block.yaml": clean["block.yaml"].replace(SOURCES[0], CUSTOMER)}, "not JSON": {"block.yaml": "http: {}"},
                             **{f"rule {k}": {"rules.json": json.dumps([dict(rule, **{k: v})])} for k, v in dict(source_ip="10.42.0.9", action_id="x", expires_at=rule["created_at"] + 10 ** 6, created_at="1").items()},
                             "twice": {"rules.json": json.dumps([rule, rule])}}.items():
            with self.subTest(name):
                self.kube.doc["data"], puts = dict(clean, **change), self.kube.puts
                for act in (lambda: self.block(SOURCES[1], self.clock()), self.enforcer.actuator.tick):
                    with self.assertRaisesRegex(hc.Refused, "STATE_INVALID"):
                        act()
                self.assertEqual(puts, self.kube.puts)

    def test_rules_changed_by_somebody_else_are_not_overwritten(self):
        self.block(SOURCES[0], self.clock())

        def theirs():
            self.kube.doc["data"] = {"rules.json": "[]", "block.yaml": MANIFEST[0]["data"]["block.yaml"]}
            self.kube.doc["metadata"]["resourceVersion"] = "50"
        self.kube.before_put = theirs
        with self.assertRaisesRegex(hc.Refused, "CONCURRENT_EDIT"):
            self.block(SOURCES[1], self.clock())
        self.assertEqual([], self.kube.rules())

    def test_a_decision_without_matching_detector_evidence_is_refused_once(self):
        self.flood()
        producer = Producer("decision_rules", "test", CLOCK)
        found = self.events("DETECTED")
        wrong = dict(found[0]["target"], source_ip=CUSTOMER)  # a decision cannot name an address the detector did not report
        for target, params in ((wrong, {}), (found[0]["target"], {"service": "frontend", "sources": [CUSTOMER], "ttl_s": 100})):
            self.gateway.submit(producer.event(self.ctx, "DECISION", dict(stage="PROPOSAL", decision_source="RULES", inputs=[dict(event_id=found[0]["event_id"], received_at=found[0]["ts_event"])], response_kind="ACTION",
                proposal=dict(action_type="BLOCK_IP", params=params), fallback=False, fallback_of=None, prompt_version=None, prompt_sha256=None, evidence_package_version="t"), "o.decision", target=target,
                decision_id=new_id("dec"), causation_id=found[0]["event_id"]), "decision_rules", "test")
        self.enforcer.poll()
        self.assertEqual(["SOURCE_EVIDENCE", "PROPOSAL_PARAMS"], self.reasons())
        self.assertEqual(([], []), (self.kube.rules(), self.events("HEAL_STARTED")))


class ObserveOnly(Chain):
    """B0: the same traffic is detected, and nothing is decided or changed."""
    group = "B0"

    def test_nothing_is_written_not_even_a_refresh(self):
        self.enforcer.poll()
        self.flood()
        self.decide()
        self.enforcer.poll()
        self.start().poll()
        self.assertEqual((3, 0), (len(self.events("DETECTED")), len(self.events("DECISION", "HEAL_STARTED", "API_ACCEPTED", "ACTION_COMPLETED"))))
        self.assertEqual((0, 0, 0), (self.kube.puts, self.kube.wakes, self.kube.claim_puts))


class Detection(unittest.TestCase):
    def setUp(self):
        self.window = http_flood.FloodWindow(http_flood.read_config(json.dumps(FLOOD)))

    def run_seconds(self, start, rates):
        found = []
        for i, rate in enumerate(rates):
            for _ in range(rate):
                self.window.add("10.42.0.21", start + i)
            found += [(start + i + 1, s) for s, _ in self.window.due(start + i + 1)]
        return found

    def test_crowd_and_single_burst_are_not_a_flood(self):
        self.assertEqual([], self.run_seconds(100, [4] * 30))
        self.assertEqual([], self.run_seconds(200, [60, 0, 0, 0, 0, 0]))
        self.assertEqual([], self.run_seconds(300, [30, 30, 0, 0, 0, 0]))

    def test_reported_once_then_again_after_it_went_quiet_or_after_the_repeat_period(self):
        self.assertEqual([104], [t for t, _ in self.run_seconds(100, [12] * 50)])  # 48 requests in four seconds already exceed 40
        self.assertEqual([169], [t for t, _ in self.run_seconds(150, [0] * 15 + [12] * 10)])
        self.assertEqual([229], [t for t, _ in self.run_seconds(175, [12] * 60)])

    def test_blocked_and_malformed_lines_are_not_counted(self):
        name = FLOOD["traefik_service"]
        self.assertEqual(("10.42.0.21", name, False), http_flood.parse(line("10.42.0.21")))
        self.assertEqual(("10.42.0.21", name, True), http_flood.parse(line("10.42.0.21", 403)))
        for bad in (b"plain text\n", b"[]\n", b"{}\n", line("not-an-ip"), line("10.42.0.21", "200"), b'{"ClientHost": "10.42.0.21", "DownstreamStatus": 404}'):  # the last one matched no route
            self.assertIsNone(http_flood.parse(bad))

    def test_traffic_to_another_service_is_not_counted(self):
        gaia = http_flood.HttpFloodObserver(None, None, http_flood.read_config(json.dumps(FLOOD)), clock=lambda: 1000)
        for service, counted in (("target-app-cartservice-80@kubernetes", 0), (FLOOD["traefik_service"], 1)):
            gaia.observe(line("10.42.0.21", service=service))
            self.assertEqual(counted, gaia.window.seconds[1000]["10.42.0.21"])

    def test_unsafe_configuration_is_refused(self):
        for change in (dict(min_rate=0), dict(min_active_sec=9), dict(extra=1), dict(window_sec=True), dict(traefik_service="")):
            with self.subTest(change), self.assertRaises(ValueError):
                http_flood.read_config(json.dumps(dict(FLOOD, **change)))
        for change in (dict(source_cidrs=["0.0.0.0/0"]), dict(source_cidrs=[]), dict(protected_ips=[]), dict(ttl_sec=0), dict(service="x` || y"), dict(uid=""), dict(pod_uid=""), dict(match="PathPrefix(`/`) || ClientIP(`10.0.0.1`)"), dict(claim="x")):
            with self.subTest(change), self.assertRaises(ValueError):
                hc.read_config(json.dumps(dict(BLOCK, **change)))


class Rest(unittest.TestCase):
    def test_token_paths_and_log_stream(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.rfile.read(int(self.headers["Content-Length"] or 0))
                seen.append((self.command, self.path, self.headers["Authorization"], self.headers["Content-Type"]))
                body = b"one\ntwo\n" if "/log" in self.path else b"{}"
                self.send_response(403 if "forbidden" in self.path else 200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            do_PATCH = do_GET

            def log_message(self, *_):
                pass
        web = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=web.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        api = InCluster(lambda timeout: http.client.HTTPConnection("127.0.0.1", web.server_port, timeout=timeout), lambda: "t")
        opened = []
        self.assertEqual([b"one\n", b"two\n"], list(api.follow_log("kube-system", "traefik", lambda: opened.append(1))))
        self.assertEqual([1], opened)
        api.request("PATCH", "/x", {})
        self.assertEqual([("GET", "/api/v1/namespaces/kube-system/pods/traefik/log?follow=true&tailLines=0", "Bearer t", "application/json"), ("PATCH", "/x", "Bearer t", "application/merge-patch+json")], seen)
        with self.assertRaisesRegex(ApiError, "403"):
            api.request("GET", "/forbidden?secret=1")


class Permissions(unittest.TestCase):
    def test_roles_name_one_pod_and_one_configmap_and_never_create_or_delete(self):
        roles = {d["metadata"]["name"]: d["rules"] for d in MANIFEST if d["kind"] == "Role"}
        self.assertEqual({"zd-ingress-log-reader": [(["pods/log"], ["traefik"], ["get"])], "zd-ingress-block-writer": [(["configmaps"], ["zd-ingress-block"], ["get", "update"]), (["pods"], ["traefik"], ["get", "patch"])], "zd-claim-ingress": [(["configmaps"], ["zd-claim-ingress"], ["get", "update"])]},
                         {name: [(r["resources"], r["resourceNames"], r["verbs"]) for r in rules] for name, rules in roles.items()})
        self.assertEqual({"gaia-sa", "hephaestus-enforcer-sa"}, {s["name"] for d in MANIFEST if d["kind"] == "RoleBinding" for s in d["subjects"]})

    def test_the_decision_service_never_imports_an_enforcer(self):
        source = (ROOT / "agent-orchestrator/hephaestus/main.py").read_text(encoding="utf-8")
        for module in ("http_containment", "workload", "enforcer", "incluster"):
            self.assertNotIn("import " + module, source)
            self.assertNotIn("." + module, source)


if __name__ == "__main__":
    unittest.main()
