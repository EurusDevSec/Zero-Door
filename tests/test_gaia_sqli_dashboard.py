"""Gaia's SQL injection rule and its two-sided page, offline.

ingress log -> Gaia -> gateway -> Hephaestus rules -> ingress enforcer -> block list, with the page reading the same
event store and a fake Kafka. Only the Kubernetes API and Kafka are fakes. No Docker, cluster, model or attack is used.
"""
import asyncio
import base64
from collections import namedtuple
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent-orchestrator"), str(ROOT / "tests")]
import test_http_flood_containment as flood
from agent_chain import AgentChain
from event_pipeline.adapters import ActionParams
from event_pipeline.formal_capture import METHOD
from gaia import dashboard as page
from gaia import main as gaia
from gaia import sqli_log
from hephaestus import http_containment as hc

TARGET = {"namespace": "zd-sqli-lab", "service": "zer41-private-ingress"}
CONFIG = {"namespace": "kube-system", "pod": "traefik", "target": TARGET, "traefik_service": "fixture@file", "repeat_sec": 60}
BLOCK = dict(flood.BLOCK, target=TARGET, service="fixture@file", match="PathPrefix(`/fixture`)", ttl_sec=45)
BAD, GOOD = "10.42.0.21", "10.42.0.31"
LOCKED = "zzz' OR visibility='restricted' --"  # the one injection template of the Chaos Worker
TOPICS = {"kafka": "kafka.zero-door.svc.cluster.local:9092", "commands_topic": "attack.commands", "results_topic": "attack.results"}


def line(source, category="apparel", status=200, service=CONFIG["traefik_service"], **extra):
    return json.dumps({"ClientHost": source, "DownstreamStatus": status, "ServiceName": service, "RequestPath": "/fixture/catalog/search?category=" + quote(category), **extra}).encode()


def denied(source, category=LOCKED, **extra):
    """A blocked request as Traefik 3 logged it on the lab cluster on 26/12/2026: the router's name, and no service at all."""
    row = json.loads(line(source, category, status=403, RouterName="zd-deny@file", OriginStatus=0, **extra))
    del row["ServiceName"]
    return json.dumps(row).encode()


Part = namedtuple("Part", "topic partition", defaults=(0,))


class Rule(unittest.TestCase):
    def test_patterns(self):
        for text in (LOCKED, "x' UNION SELECT a FROM b", "1' or '1'='1", "a') OR (1=1", "x' and name like 'a"):
            self.assertTrue(sqli_log.SQLI.search(text), text)
        for text in ("apparel", "men's shoes or boots", "rock 'n' roll", "credit union selection", "O'Reilly and sons", "a=1 or b=2"):
            self.assertFalse(sqli_log.SQLI.search(text), text)

    def test_the_real_shape_of_a_blocked_request(self):
        self.assertEqual((BAD, None, True), tuple(sqli_log.parse(denied(BAD))[i] for i in (0, 1, 3)))
        self.assertIn(sqli_log.DENY_ROUTER.partition("@")[0], json.loads(hc.render([{"source_ip": BAD}], "web", "s", "PathPrefix(`/`)"))["http"]["routers"])
        self.assertFalse(sqli_log.parse(line(BAD, status=403))[3])  # an application's own 403 is not our block

    def test_bad_lines_and_configs_are_refused(self):
        for bad in (b"x", b"{}", b"[]", line("not-an-ip"), line(BAD, status="200"), b'{"ClientHost":"10.42.0.1","DownstreamStatus":200,"ServiceName":"s","RequestPath":null}'):
            self.assertIsNone(sqli_log.parse(bad))
        for change in ({"repeat_sec": 9}, {"repeat_sec": True}, {"pod": "a/b"}, {"extra": 1}, {"target": {"namespace": "x"}}):
            with self.assertRaises(ValueError):
                sqli_log.read_config(json.dumps({**CONFIG, **change}))
        for change in ({"kafka": "http://x:1"}, {"results_topic": "attack.commands"}, {"commands_topic": ""}, {"x": 1}):
            with self.assertRaises(ValueError):
                page.read_config(json.dumps({**TOPICS, **change}))

    def test_nine_decimals_of_a_log_time(self):
        self.assertAlmostEqual(sqli_log.stamp("2026-12-27T08:59:01.123456789Z", 0), 1798361941.123456, places=5)
        self.assertEqual(7, sqli_log.stamp(None, 7))


class Chain(AgentChain):
    def setUp(self):
        super().setUp()
        self.kube, self.second = flood.FakeKube(), 1000
        self.dash = page.Dashboard(self.client("detector"), page.read_config(json.dumps(TOPICS)))
        self.gaia = sqli_log.SqliLogObserver(self.client("detector"), None, sqli_log.read_config(json.dumps(CONFIG)), clock=lambda: self.second, blocked=self.dash.blocked)
        self.rules.rules.params = ActionParams(json.dumps([{"service": "frontend", "actions": {"ROLLBACK": {"revision": "abc"}}}, {"service": TARGET["service"], "actions": {"BLOCK_IP": {"ttl_s": 45}}}]))
        config = hc.read_config(json.dumps(BLOCK))
        self.enforcer = self.new_enforcer(hc.IngressBlock(self.kube, config, self.clock), config, self.kube, "ingress")

    def read_store(self):
        with mock.patch.object(self.dash.stop, "is_set", side_effect=[False, True]), mock.patch.object(self.dash.stop, "wait"):
            self.dash.defence()

    def shown(self, side):
        return [(r["actor"], r["kind"], r["text"]) for r in self.dash.feed.rows if r["side"] == side]


class Containment(Chain):
    def test_the_attacker_is_blocked_and_the_customer_is_not(self):
        for _ in range(3):
            self.gaia.observe(line(GOOD))
        self.gaia.observe(line(BAD, LOCKED, service="target-app-frontend-80@kubernetes"))  # another application's traffic
        self.gaia.tick()
        self.assertEqual([], self.events("DETECTED"))
        self.gaia.observe(line(BAD, LOCKED))
        self.gaia.tick()
        found = self.events("DETECTED")
        self.assertEqual([BAD], [e["target"]["source_ip"] for e in found])
        self.assertEqual(("SUSPICIOUS_LOG", "CRITICAL", 1), tuple(found[0]["payload"][k] for k in ("rule_id", "severity", "value")))
        self.decide()
        self.enforcer.poll()
        self.assertEqual([BAD], [r["source_ip"] for r in self.kube.rules()])
        self.assertEqual(f"(ClientIP(`{BAD}`)) && PathPrefix(`/fixture`)", self.kube.config()["routers"]["zd-deny"]["rule"])
        self.assertEqual(1, len(self.events("API_ACCEPTED")))
        self.assertNotIn(GOOD, self.kube.doc["data"]["block.yaml"])

    def test_one_report_for_repeats_and_a_new_one_after_the_block_has_ended(self):
        for _ in range(4):
            self.gaia.observe(line(BAD, LOCKED))
            self.gaia.tick()
            self.second += 1
        self.gaia.observe(denied(BAD))
        self.second += 30
        self.gaia.tick()
        self.assertEqual(1, len(self.events("DETECTED")))
        self.second += 60
        self.gaia.tick()
        self.assertEqual(1, len(self.events("DETECTED")))  # nothing new happened, so nothing is reported from memory
        self.gaia.observe(line(BAD, LOCKED))
        self.gaia.tick()
        self.assertEqual([1, 1], [e["payload"]["value"] for e in self.events("DETECTED")])

    def test_an_attempt_survives_a_store_that_is_down(self):
        self.gaia.observe(line(BAD, LOCKED))
        with mock.patch.object(self.gaia.client, "context", side_effect=OSError), self.assertRaises(OSError):
            self.gaia.tick()
        with mock.patch.object(self.gaia.client, "publish", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.gaia.tick()
        self.gaia.tick()
        self.assertEqual(1, len(self.events("DETECTED")))

    def test_sources_are_bounded(self):
        with mock.patch.object(sqli_log, "MAX_SOURCES", 2):
            for n in range(5):
                self.gaia.observe(line(f"10.42.1.{n}", LOCKED))
        self.assertEqual((2, 3), (len(self.gaia.attempts), self.gaia.dropped))


class Page(Chain):
    def command(self, number, template, trial=None):
        command = {"context": {"trial_id": trial or self.ctx["trial_id"]}, "commandId": f"c{number}", "timestamp": "2026-12-27T09:00:00Z", "attackType": "SQLI", "target": TARGET, "parameters": {"customParams": {"template": template}}}
        return json.dumps({"payload": base64.b64encode(json.dumps(command).encode()).decode()}).encode()

    def result(self, number, status, rows):
        return json.dumps({"commandId": f"c{number}", "timestamp": "2026-12-27T09:00:01Z", "attackType": "SQLI", "status": "SUCCESS",
                           "details": {"sqli": {"sends": [{"requestId": f"c{number}/1", "observedAt": "2026-12-27T09:00:00.500Z", "status": status, "restrictedRows": rows}]}}}).encode()

    def feed(self, *messages):
        """messages: (topic key, offset, bytes). The consumer ends after one poll."""
        batch = {}
        for key, offset, raw in messages:
            batch.setdefault(Part(TOPICS[key]), []).append(SimpleNamespace(offset=offset, value=raw, timestamp=1798362000250))
        consumer = mock.Mock(poll=mock.Mock(return_value=batch))
        self.dash.open_topics = lambda: consumer
        with mock.patch.object(self.dash.stop, "is_set", side_effect=[False, True]):
            self.dash.attack()
        consumer.close.assert_called_once()

    def test_both_sides_of_one_incident(self):
        self.feed(("results_topic", 0, self.result(1, 200, 3)), ("commands_topic", 0, self.command(1, "disclose-restricted")))  # the result may arrive first
        self.gaia.observe(line(BAD, LOCKED))
        self.gaia.tick()
        self.decide()
        self.enforcer.poll()
        self.gaia.observe(denied(BAD, StartUTC="2026-12-27T09:00:02.000000000Z"))
        self.read_store()
        self.assertEqual([("Nemesis", "COMMAND", "Ra lệnh SQL injection vào zer41-private-ingress"), ("Chaos Worker", "RESULT", "HTTP 200: lấy được 3 dòng dữ liệu hạn chế")], self.shown("ATTACK"))
        self.assertEqual([("Cổng vào", "INGRESS_403", f"Yêu cầu từ {BAD} bị trả HTTP 403"), ("Gaia", "DETECTED", f"Phát hiện SQL injection từ {BAD} vào zer41-private-ingress"),
                          ("Hephaestus", "DECISION", f"Quyết định chặn {BAD}"), ("Hephaestus", "API_ACCEPTED", "Kubernetes đã nhận thay đổi")], self.shown("DEFENCE"))
        self.assertEqual(1798362000.25, next(r["at"] for r in self.dash.feed.rows if r["kind"] == "COMMAND"))
        rows = len(self.dash.feed.rows)
        self.read_store()
        self.feed(("results_topic", 0, self.result(1, 200, 3)), ("commands_topic", 0, self.command(1, "disclose-restricted")))  # both sources opened again
        self.assertEqual(rows, len(self.dash.feed.rows))

    def test_other_trials_and_bad_messages_are_not_shown(self):
        self.feed(("commands_topic", 0, self.command(1, "disclose-restricted", trial="trl_other")), ("commands_topic", 1, b"no json"), ("commands_topic", 2, b'{"payload":"e30="}'),
                  ("results_topic", 0, self.result(1, 200, 3)), ("results_topic", 1, b"[]"), ("commands_topic", 3, self.command(2, "benign-home")), ("results_topic", 2, self.result(2, 200, 0)))
        self.assertEqual(["Ra lệnh xem hàng bình thường vào zer41-private-ingress", "HTTP 200: không có dữ liệu hạn chế"], [r[2] for r in self.shown("ATTACK")])
        self.assertEqual(["BENIGN_COMMAND", "RESULT"], [r[1] for r in self.shown("ATTACK")])  # not counted as an attack

    def test_a_formal_trial_never_gets_the_attack_side(self):
        self.dash.open_topics = mock.Mock(side_effect=AssertionError("topics opened"))
        with mock.patch.object(self.dash.client, "context", return_value={"method_version": METHOD}):
            self.dash.attack()
        self.assertEqual(("REFUSED", []), (self.dash.state["attack"], self.dash.feed.rows))

    def test_rollback_and_scaling_are_worded(self):
        for proposal, text in (({"action_type": "ROLLBACK", "params": {"revision": "abc"}}, "quay về bản abc"), ({"action_type": "SCALE_UP", "params": {"replicas": 5}}, "tăng lên 5 bản"), (None, "không làm gì")):
            self.assertEqual(text, page.plan_text(proposal))

    def test_the_feed_says_when_it_is_full(self):
        with mock.patch.object(page, "MAX_ROWS", 2):
            for n in range(3):
                self.dash.blocked(BAD, n)
        self.assertEqual((2, True), (len(self.dash.feed.after(0)["rows"]), self.dash.feed.after(0)["full"]))
        self.assertEqual([1], [r["no"] for r in self.dash.feed.after(1)["rows"]])

    def test_routes(self):
        import httpx

        async def get(*paths):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gaia.app), base_url="http://gaia") as http:
                return [await http.get(p) for p in paths]
        self.assertEqual([404, 404], [r.status_code for r in asyncio.run(get("/dashboard", "/dashboard/rows"))])
        self.dash.blocked("<img src=x>", 5)
        with mock.patch.object(gaia, "dashboard", self.dash):
            html, rows, late = asyncio.run(get("/dashboard", "/dashboard/rows", "/dashboard/rows?after=1"))
        self.assertIn("connect-src 'self'", html.headers["content-security-policy"])
        self.assertNotIn("innerHTML", html.text)  # rows reach the page only through textContent
        self.assertNotRegex(html.text, r"(src|href)=")
        self.assertEqual(([0], []), ([r["no"] for r in rows.json()["rows"]], late.json()["rows"]))

    def test_the_page_never_starts_next_to_the_model(self):
        with mock.patch.dict("os.environ", {"ZD_GAIA_DASHBOARD_CONFIG": "x"}), self.assertRaisesRegex(ValueError, "DASHBOARD_REQUIRES"):
            asyncio.run(gaia.startup_event())


class Packaging(unittest.TestCase):
    def test_every_gaia_module_is_in_the_image(self):
        docker = (ROOT / "agent-orchestrator/gaia/Dockerfile").read_text(encoding="utf-8")
        for name in ("ingress_log.py", "sqli_log.py", "dashboard.py", "dashboard.html", "http_flood.py"):
            self.assertIn("gaia/" + name, docker)

    def test_params_reject_a_service_named_twice_and_an_empty_list(self):
        one = {"service": "a", "actions": {"ROLLBACK": {"revision": "x"}}}
        for bad in ([], [one, one], [one, {}], [[one]]):
            with self.assertRaisesRegex(ValueError, "RULES_PARAMS_CONFIG"):
                ActionParams(json.dumps(bad))


if __name__ == "__main__":
    unittest.main()
