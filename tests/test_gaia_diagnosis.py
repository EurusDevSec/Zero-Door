"""ZER-49: real Gaia functions/shared adapter, fake telemetry/model; no lab/provider."""
import asyncio
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent-orchestrator"))
from event_pipeline.adapters import Detector
from event_pipeline.contract import Producer, canonical, new_id, validate
from event_pipeline.llm import Adapter, Limits, MODEL, RunBudget
from gaia.diagnosis import Diagnoser, PURPOSE
from gaia.diagnosis_cli import Journal, config_valid, main as cli

CLOCK = {"clock_id": "test", "clock_source": "UNKNOWN", "resolution_ms": None}


def context():
    return {"run_id": new_id("run"), "trial_id": new_id("trl"), "incident_id": new_id("inc"),
        "group": "B2", "method_version": "zer49-offline", "config_ref": "sha256:" + "1" * 64}


def detection(ctx, metric="cpu_usage_percent"):
    return Producer("detector", "test", CLOCK).event(ctx, "DETECTED", {
        "rule_id": "HIGH_CPU", "rule_version": "test", "signature": "HIGH_CPU/frontend",
        "metric": metric, "value": 90.0, "threshold": 80.0, "severity": "WARNING",
        "description": "Offline observer sample"}, "o.alert",
        target={"namespace": "target-app", "service": "frontend", "flow": None}, alert_id=new_id("alt"))


def evidence(event, log=None):
    p = event["payload"]
    return {"metric": {"name": p["metric"], "value": p["value"], "threshold": p["threshold"]}, "log": log}


class Fake:
    def __init__(self, mode="OK"):
        self.mode, self.requests = mode, []
        self.started, self.release = asyncio.Event(), asyncio.Event()

    async def send(self, payload, timeout):
        self.requests.append(deepcopy(payload))
        self.started.set()
        if self.mode == "SLOW":
            await self.release.wait()
        if self.mode == "TIMEOUT":
            raise httpx.ReadTimeout("fake")
        if self.mode == "429":
            return {"status": 429, "body": {"error": {"code": "rate_limit_exceeded"}}}
        obs = json.loads(payload["input"])
        output = {"classification": "RESOURCE_PRESSURE", "summary": "Observed metric exceeds its threshold.",
                  "confidence": .8, "evidence_ids": [obs["detection"]["event_id"]]}
        if self.mode == "UNKNOWN":
            output["classification"] = "UNKNOWN"
        if self.mode == "REFERENCE":
            output["evidence_ids"] = [new_id("evt")]
        if self.mode == "ACTION":
            output["action"] = "RESTART"
        text = "{broken" if self.mode == "JSON" else json.dumps(output)
        content = [{"type": "refusal", "refusal": "fake"}] if self.mode == "REFUSAL" else [{"type": "output_text", "text": text}]
        return {"status": 200, "request_id": "req_offline", "body": {"id": "resp_offline", "model": MODEL,
            "status": "completed", "output": [{"type": "message", "role": "assistant", "status": "completed",
            "content": content}], "usage": {"input_tokens": 100, "output_tokens": 40, "total_tokens": 140}}}


class Cases(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # A fake must never silently become a provider or cluster connection.
        self.net = patch.object(socket.socket, "connect", side_effect=AssertionError("OFFLINE_ONLY"))
        self.net.start()
        self.addCleanup(self.net.stop)
        self.ctx, self.rows = context(), []
        self.event = detection(self.ctx)

    def engine(self, mode="OK", *, calls=1, sink=None, timeout=1, formal_o_sink=None):
        self.fake = Fake(mode)
        budget = RunBudget(self.ctx["run_id"], max_calls=calls, max_reserved_tokens=30000,
                           max_estimated_usd=.005, duration_s=60)
        self.adapter = Adapter(self.fake, budget, limits=Limits(attempts=1, timeout_s=timeout,
            deadline_s=2, retry_delay_s=0, max_output_tokens=256))
        return Diagnoser(self.adapter, self.ctx, sink or self.rows.append, formal_o_sink=formal_o_sink)

    async def test_success_has_metric_input_diagnosis_latency_and_join(self):
        engine = self.engine()
        before = canonical(self.event)
        result = await engine.analyze(self.event, evidence(self.event))
        self.assertEqual("OK", result["status"])
        self.assertEqual(before, canonical(self.event))
        self.assertEqual(self.event["ts_event"], result["detected_at"])
        self.assertEqual(["INCIDENT_DETECTED", "INCIDENT_DIAGNOSIS"], [r["kind"] for r in self.rows])
        self.assertGreaterEqual(result["latency_ms"], 0)
        self.assertEqual(self.event["event_id"], result["decision"]["causation_id"])
        self.assertEqual(self.event["event_id"], result["model_events"][0]["causation_id"])
        self.assertIsNone(validate(result["decision"]))
        self.assertIsNone(validate(result["model_events"][0]))
        self.assertIsNone(result["decision"]["payload"]["proposal"])
        self.assertEqual("ANALYSIS", result["decision"]["payload"]["stage"])
        self.assertEqual(evidence(self.event), self.rows[0]["observation"]["evidence"])
        self.assertEqual([], self.fake.requests[0]["tools"])

    async def test_model_failures_are_not_diagnosis_or_fallback_success(self):
        for mode, expected in [("JSON", "SCHEMA_INVALID"), ("ACTION", "SCHEMA_INVALID"),
                ("REFERENCE", "SCHEMA_INVALID"), ("429", "HTTP_ERROR"),
                ("TIMEOUT", "TIMEOUT"), ("REFUSAL", "REFUSAL")]:
            with self.subTest(mode=mode):
                self.rows.clear()
                result = await self.engine(mode).analyze(self.event, evidence(self.event))
                self.assertEqual(expected, result["status"])
                self.assertEqual("NONE", result["decision_source"])
                self.assertIsNone(result["diagnosis"])
                self.assertIsNone(result["decision"])
                self.assertFalse(result["fallback"])
                self.assertEqual(1, len(self.fake.requests))

    async def test_formal_terminal_abstain_is_recorded_in_o(self):
        from event_pipeline.formal_capture import METHOD

        self.ctx["method_version"] = METHOD
        self.event = detection(self.ctx)
        o_events = []

        def publish(event):
            self.assertEqual("INCIDENT_DIAGNOSIS", self.rows[-1]["kind"])
            o_events.append(event)
            return {"status": "RECORDED", "event_id": event["event_id"]}

        result = await self.engine("UNKNOWN", formal_o_sink=publish).analyze(self.event, evidence(self.event))
        self.assertEqual([result["decision"]], o_events)
        self.assertEqual("PROPOSAL", o_events[0]["payload"]["stage"])
        self.assertEqual("ABSTAIN", o_events[0]["payload"]["response_kind"])
        self.assertEqual("DECISION_ARCHIVED", self.rows[-1]["kind"])

    async def test_formal_archives_terminal_model_and_input_failures(self):
        from event_pipeline.formal_capture import METHOD

        self.ctx["method_version"] = METHOD
        self.event = detection(self.ctx)
        for mode, expected in (("TIMEOUT", "TIMEOUT"), ("JSON", "SCHEMA_INVALID"),
                               ("REFUSAL", "REFUSAL"), ("BAD_INPUT", "SCHEMA_INVALID")):
            with self.subTest(mode=mode):
                archived = []

                def publish(event):
                    archived.append(event)
                    return {"status": "RECORDED", "event_id": event["event_id"]}

                observed = {} if mode == "BAD_INPUT" else evidence(self.event)
                engine = self.engine(mode, formal_o_sink=publish)
                result = await engine.analyze(self.event, observed)
                event, = archived
                payload = event["payload"]
                self.assertEqual(event, result["decision"])
                self.assertEqual((expected, "PROPOSAL", None),
                                 (payload["response_kind"], payload["stage"], payload["proposal"]))
                self.assertEqual(self.event["event_id"], event["causation_id"])
                self.assertEqual(mode != "BAD_INPUT", bool(payload["prompt_sha256"]))
                self.assertEqual(mode != "BAD_INPUT", bool(self.fake.requests))
                if mode == "BAD_INPUT":
                    self.assertEqual("INPUT_REJECTED", payload["reason_code"])
                    legacy = dict(event, method_version="legacy")
                    self.assertEqual("MISSING_FIELD", validate(legacy, "O"))

    async def test_formal_budget_stop_is_reported_separately(self):
        from event_pipeline.formal_capture import METHOD
        from event_pipeline.llm import BudgetExceeded

        self.ctx["method_version"] = METHOD
        self.event = detection(self.ctx)

        def publish(event):
            raise AssertionError("budget exhaustion is not a model decision")

        engine = self.engine(formal_o_sink=publish)
        with patch.object(engine.adapter, "call", side_effect=BudgetExceeded):
            result = await engine.analyze(self.event, evidence(self.event))
        self.assertEqual(("NOT_RUN", "RUN_BUDGET", None),
                         (result["status"], result["reason"], result["decision"]))

    async def test_formal_adapter_usage_overrun_is_not_a_schema_failure(self):
        from event_pipeline.formal_capture import METHOD

        self.ctx["method_version"] = METHOD
        self.event = detection(self.ctx)
        archived = []
        engine = self.engine(formal_o_sink=archived.append)
        original_send = self.fake.send

        async def send(payload, timeout):
            response = await original_send(payload, timeout)
            response["body"]["usage"].update(output_tokens=257, total_tokens=357)
            return response

        with patch.object(self.fake, "send", side_effect=send):
            result = await engine.analyze(self.event, evidence(self.event))
        self.assertEqual(("NOT_RUN", "GAIA_USAGE_RESERVATION_EXCEEDED", None),
                         (result["status"], result["reason"], result["decision"]))
        self.assertEqual("USAGE_RESERVATION_EXCEEDED", result["model_events"][0]["payload"]["reason_code"])
        self.assertFalse(archived)

    async def test_unknown_is_abstain_not_success(self):
        result = await self.engine("UNKNOWN").analyze(self.event, evidence(self.event))
        self.assertEqual("ABSTAIN", result["status"])
        self.assertEqual("ABSTAIN", result["decision"]["payload"]["response_kind"])
        self.assertIsNone(result["decision"]["payload"]["proposal"])

    async def test_missing_log_mismatched_metric_and_hidden_fields_refuse_before_call(self):
        for ev, e in [(detection(self.ctx, "log_pattern_match"), evidence(detection(self.ctx, "log_pattern_match"))),
                (self.event, {"metric": {"name": "wrong", "value": 90, "threshold": 80}, "log": None}),
                (self.event, dict(evidence(self.event), cause="hidden"))]:
            engine = self.engine()
            with self.assertRaises(ValueError):
                await engine.analyze(ev, e)
            self.assertFalse(self.fake.requests)

    async def test_context_and_B1_never_call_model(self):
        engine = self.engine()
        for changed in [dict(self.event, group="B1"), dict(self.event, run_id=new_id("run"))]:
            with self.assertRaises(ValueError):
                await engine.analyze(changed, evidence(changed))
        self.assertFalse(self.fake.requests)

    async def test_no_repeat_after_unknown_and_no_reset_budget_per_alert(self):
        engine = self.engine("TIMEOUT")
        await engine.analyze(self.event, evidence(self.event))
        self.assertEqual("DUPLICATE_DETECTION", (await engine.analyze(self.event, evidence(self.event)))["reason"])
        other = detection(self.ctx)
        self.assertEqual("RUN_LIMIT", (await engine.analyze(other, evidence(other)))["reason"])
        self.assertEqual(1, self.adapter.budget.calls)

    async def test_sink_failure_stops_before_provider(self):
        def broken(_):
            raise OSError("disk unavailable")
        engine = self.engine(sink=broken)
        with self.assertRaises(OSError):
            await engine.analyze(self.event, evidence(self.event))
        self.assertFalse(self.fake.requests)
        self.assertEqual("DUPLICATE_DETECTION", (await engine.analyze(self.event, evidence(self.event)))["reason"])

    async def test_cancellation_retains_unknown_trace_and_never_reports_success(self):
        engine = self.engine("SLOW")
        task = asyncio.create_task(engine.analyze(self.event, evidence(self.event)))
        await self.fake.started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual("CANCELLED", self.rows[-1]["status"])
        self.assertEqual("TIMEOUT", self.rows[-1]["model_events"][0]["payload"]["outcome"])
        self.assertEqual(1, self.rows[-1]["budget"]["unknown_usage_attempts"])

    async def test_adapter_timeout_is_finite(self):
        engine = self.engine("SLOW", timeout=.01)
        result = await asyncio.wait_for(engine.analyze(self.event, evidence(self.event)), 1)
        self.assertEqual("TIMEOUT", result["status"])

    def load_gaia(self):
        spec = importlib.util.spec_from_file_location("zer49_gaia", ROOT / "agent-orchestrator/gaia/main.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {}, clear=True):
            spec.loader.exec_module(module)
        ctx, published = self.ctx, []
        class OClient:
            producer = Producer("detector", "test", CLOCK)
            def context(self):
                return ctx
            def publish(self, event):
                published.append(deepcopy(event))
        module.r1_client, module.r1_detector = OClient(), Detector(OClient())
        return module, published

    async def test_actual_poll_does_not_wait_for_model_or_move_detection_timestamp(self):
        module, published = self.load_gaia()
        module.diagnosis_engine = self.engine("SLOW")
        async def query(_client, text):
            return {"status": "success", "data": {"result": [
                {"metric": {"pod": "frontend-123-abc", "container": "server"}, "value": [0, ".2"]}
                ] if "cpu_usage_seconds_total" in text else []}}
        with patch.object(module, "query_prometheus", side_effect=query):
            await asyncio.wait_for(module.poll_prometheus_metrics(), .5)
        await self.fake.started.wait()
        self.assertEqual(1, len(published))
        before = canonical(published[0])
        self.assertEqual("HIGH_CPU", published[0]["payload"]["rule_id"])
        # Another detector result can be published while inference is still blocked.
        await module.observe_alert("HIGH_MEMORY", "cartservice", "memory", 300., 200., "Offline second sample")
        self.assertEqual(2, len(published))
        self.fake.release.set()
        await asyncio.gather(*list(module.diagnosis_tasks))
        self.assertEqual(before, canonical(published[0]))
        self.assertEqual(published[0]["ts_event"], self.rows[-1]["detected_at"])
        self.assertEqual(1, len(self.fake.requests))

    async def test_actual_log_poll_retains_log_input_and_disabled_path_stays_model_free(self):
        module, published = self.load_gaia()
        module.diagnosis_engine = self.engine()
        class ES:
            def search(self, **_):
                return {"hits": {"hits": [{"_source": {"message": "ERROR sample from owned fixture",
                    "@timestamp": "2026-10-29T00:00:00.000Z", "kubernetes": {
                    "namespace_name": "target-app", "pod_name": "frontend-a-b", "container_name": "server"}}}]}}
        with patch.object(module, "get_es_client", return_value=ES()):
            await module.poll_elasticsearch_logs()
        await asyncio.gather(*list(module.diagnosis_tasks))
        obs = json.loads(self.fake.requests[0]["input"])
        self.assertEqual("ERROR sample from owned fixture", obs["evidence"]["log"]["message"])
        self.assertEqual(published[0]["ts_event"], self.rows[-1]["detected_at"])
        module.diagnosis_engine = None
        await module.observe_alert("HIGH_CPU", "other", "cpu", 90., 80., "Offline metric")
        self.assertEqual(2, len(published))
        self.assertEqual(1, len(self.fake.requests))

    @staticmethod
    def log_hit(message):
        return {"_source": {"message": message, "@timestamp": "2026-10-29T00:00:00.000Z", "kubernetes": {
            "namespace_name": "target-app", "pod_name": "frontend-a-b", "container_name": "server"}}}

    async def poll_logs(self, module, search):
        class ES:
            def search(self, body, **_):
                return {"hits": {"hits": search(body)}}
        with patch.object(module, "get_es_client", return_value=ES()):
            await module.poll_elasticsearch_logs()

    async def test_plain_error_does_not_silence_sqli_alert_of_same_container(self):
        module, published = self.load_gaia()
        await self.poll_logs(module, lambda _: [self.log_hit("ERROR cart timeout")])
        await self.poll_logs(module, lambda _: [self.log_hit("GET /?q=' UNION SELECT 1")])
        self.assertEqual(["WARNING", "CRITICAL"], [e["payload"]["severity"] for e in published])
        # The cooldown itself still holds for a repeat of the same kind.
        await self.poll_logs(module, lambda _: [self.log_hit("GET /?q=' UNION SELECT 2")])
        self.assertEqual(2, len(published))

    async def test_sqli_is_detected_whatever_its_letter_case(self):
        for text in ("' UNION SELECT 1", "' union select 1", "' UnIoN sElEcT 1", "' or '1'='1", "ERROR near ' union select 1"):
            with self.subTest(text):
                module, published = self.load_gaia()
                await self.poll_logs(module, lambda _: [self.log_hit("GET /?q=" + text)])
                self.assertEqual(["CRITICAL"], [e["payload"]["severity"] for e in published])
        module, published = self.load_gaia()
        await self.poll_logs(module, lambda _: [self.log_hit("credit union selected for order 1")])
        self.assertEqual([], published)

    async def test_resending_an_unsent_error_alert_does_not_replace_the_sqli_alert(self):
        module, published = self.load_gaia()
        client, deliver, down = module.r1_detector.client, module.r1_detector.client.publish, [True]
        def publish(event):
            if down[0]:
                raise TimeoutError("PUBLISH_RECEIPT_UNKNOWN")
            deliver(event)
        client.publish = publish
        with self.assertRaises(TimeoutError):
            module.publish_alert("SUSPICIOUS_LOG", "server", "log", 1., 0., "plain error", "WARNING")
        down[0] = False
        module.publish_alert("SUSPICIOUS_LOG", "server", "log", 1., 0., "sqli", "CRITICAL")
        # ZR9-08: the envelope with an unknown outcome is resent first; the new alert must still follow it.
        self.assertEqual(["WARNING", "CRITICAL"], [e["payload"]["severity"] for e in published])

    async def test_flood_of_error_logs_does_not_crowd_out_sqli(self):
        module, published = self.load_gaia()
        store = [self.log_hit("ERROR noise %d" % n) for n in range(200)] + [self.log_hit("GET /?q=' UNION SELECT 1")]
        def search(body):
            phrases = [c["match_phrase"]["message"] for c in body["query"]["bool"]["should"]]
            return [h for h in store if any(p in h["_source"]["message"] for p in phrases)][:body["size"]]
        with self.assertLogs(module.logger, "WARNING") as logs:
            await self.poll_logs(module, search)
        self.assertIn("CRITICAL", [e["payload"]["severity"] for e in published])
        self.assertTrue(any("limit" in line for line in logs.output))  # a truncated result is never silent

    async def test_failed_poll_is_logged_and_does_not_stop_the_other_poll(self):
        module, _ = self.load_gaia()
        ran = asyncio.Event()
        async def broken():
            raise RuntimeError("detector unavailable")
        async def healthy():
            ran.set()
        with patch.object(module, "poll_prometheus_metrics", broken), \
                patch.object(module, "poll_elasticsearch_logs", healthy), \
                self.assertLogs(module.logger, "ERROR") as logs:
            loop = asyncio.create_task(module.monitoring_loop())
            await asyncio.wait_for(ran.wait(), 1)
            await asyncio.sleep(.05)
            loop.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await loop
        self.assertTrue(any("detector unavailable" in line for line in logs.output))

    async def longest_stall(self, coroutine):
        """Longest time the event loop could not run anything else while the coroutine ran."""
        task, longest = asyncio.create_task(coroutine), 0
        while not task.done():
            before = time.monotonic()
            await asyncio.sleep(.01)
            longest = max(longest, time.monotonic() - before)
        await task
        return longest

    async def test_slow_elasticsearch_and_event_gateway_do_not_block_the_event_loop(self):
        module, published = self.load_gaia()
        publish, active, most = module.r1_detector.client.publish, [0], [0]
        def slow_publish(event):
            active[0] += 1
            most[0] = max(most[0], active[0])
            time.sleep(.3)
            publish(event)
            active[0] -= 1
        module.r1_detector.client.publish = slow_publish
        def slow_client():
            time.sleep(.3)
            return SimpleNamespace(search=lambda **_: time.sleep(.3) or {"hits": {"hits": [self.log_hit("ERROR cart timeout")]}})
        async def query(_client, text):
            return {"status": "success", "data": {"result": [
                {"metric": {"pod": "frontend-123-abc", "container": "server"}, "value": [0, ".2"]}
                ] if "cpu_usage_seconds_total" in text else []}}
        async def both():
            await asyncio.gather(module.poll_prometheus_metrics(), module.poll_elasticsearch_logs())
        with patch.object(module, "get_es_client", slow_client), patch.object(module, "query_prometheus", query):
            self.assertLess(await self.longest_stall(both()), .2)
        self.assertEqual({"HIGH_CPU", "SUSPICIOUS_LOG"}, {e["payload"]["rule_id"] for e in published})
        self.assertEqual(1, most[0])  # alerts still leave one at a time

    async def test_health_answers_at_once_and_shutdown_closes_the_producer(self):
        module, _ = self.load_gaia()
        module.r1_client = module.r1_detector = None
        made, up = [], [False]
        class SlowKafka:
            def __init__(self, **_):
                time.sleep(.5)
                if not up[0]:
                    raise RuntimeError("no broker")
                self.closed = False
                made.append(self)
            def close(self, timeout=None):
                self.closed = True
        def slow_elasticsearch(*_, **__):
            time.sleep(.5)
            raise RuntimeError("no elasticsearch")
        with patch.object(module, "KafkaProducer", SlowKafka), patch.object(module, "Elasticsearch", slow_elasticsearch):
            started = time.monotonic()
            health = module.healthz()
            self.assertLess(time.monotonic() - started, .3)
            self.assertEqual((False, False), (health["kafka_connected"], health["elasticsearch_connected"]))
            up[0] = True
            await asyncio.to_thread(module.get_kafka_producer)
            self.assertIs(True, module.healthz()["kafka_connected"])
            await module.shutdown_event()
        self.assertEqual([True], [producer.closed for producer in made])

    async def test_shutdown_drains_cancelled_model_before_closing_journal(self):
        module, _ = self.load_gaia()
        module.diagnosis_engine = self.engine("SLOW")
        await module.observe_alert("HIGH_CPU", "frontend", "cpu", 90., 80., "Offline")
        await self.fake.started.wait()
        closed, rows = [], self.rows
        class JournalStub:
            def close(self):
                closed.append(rows[-1]["status"])
        module.diagnosis_journal = JournalStub()
        await module.shutdown_event()
        self.assertEqual(["CANCELLED"], closed)
        self.assertFalse(module.diagnosis_tasks)

    async def test_startup_default_has_no_model_client_and_stops_owned_loop(self):
        module, _ = self.load_gaia()
        async def loop():
            await asyncio.Event().wait()
        with patch.dict(os.environ, {}, clear=True), patch.object(module, "monitoring_loop", side_effect=loop), \
                patch("gaia.diagnosis_cli.HttpxTransport", side_effect=AssertionError("NO_PROVIDER")):
            await module.startup_event()
            await module.shutdown_event()
        self.assertIsNone(module.diagnosis_engine)
        self.assertTrue(module.monitoring_task.done())

    async def test_cli_live_path_uses_saved_observation_and_exclusive_receipts_with_fake_model(self):
        from argparse import Namespace
        from gaia.diagnosis_cli import live
        config = {"purpose": PURPOSE, "benchmark_eligible": False, "context": self.ctx, "max_calls": 1,
                  "max_reserved_tokens": 12000, "max_estimated_usd": .005, "duration_s": 60}
        fake = Fake()
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "config.json").write_bytes(canonical(config))
            (folder / "input.json").write_bytes(canonical({"detection": self.event, "evidence": evidence(self.event)}))
            args = Namespace(config=str(folder / "config.json"), observation=str(folder / "input.json"), output=str(folder))
            with patch("gaia.diagnosis_cli.HttpxTransport", return_value=fake):
                self.assertEqual(0, await live(args))
                with self.assertRaises(FileExistsError):
                    await live(args)
            self.assertEqual(1, len(fake.requests))
            receipt = json.loads((folder / self.ctx["run_id"] / "receipt.json").read_bytes())
            self.assertEqual(self.event["ts_event"], receipt["detected_at"])
            self.assertEqual("OK", receipt["status"])
            self.assertEqual(2, len((folder / self.ctx["run_id"] / "events.jsonl").read_text().splitlines()))

    async def test_slow_evidence_disk_does_not_block_detection_and_cancel_drains_writer(self):
        module, published = self.load_gaia()
        entered, release, closed = threading.Event(), threading.Event(), []
        rows = self.rows
        def slow_sink(item):
            rows.append(item)
            entered.set()
            if not release.wait(3):
                raise OSError("offline sink test timed out")
        module.diagnosis_engine = self.engine(sink=slow_sink)
        class JournalStub:
            def close(self):
                closed.append(True)
        module.diagnosis_journal = JournalStub()
        try:
            await module.observe_alert("HIGH_CPU", "frontend", "cpu", 90., 80., "Offline")
            async def entered_wait():
                while not entered.is_set():
                    await asyncio.sleep(.001)
            await asyncio.wait_for(entered_wait(), 1)
            await module.observe_alert("HIGH_MEMORY", "cartservice", "memory", 300., 200., "Offline next sample")
            self.assertEqual(2, len(published))
            shutdown = asyncio.create_task(module.shutdown_event())
            await asyncio.sleep(.01)
            self.assertFalse(closed)  # Writer still owns the open journal.
            self.assertFalse(shutdown.done())
        finally:
            release.set()
        await asyncio.wait_for(shutdown, 1)
        self.assertEqual([True], closed)
        self.assertFalse(self.fake.requests)  # Cancel during pre-call evidence persistence.
        self.assertFalse(module.diagnosis_tasks)


class CliCases(unittest.TestCase):
    def config(self):
        return {"purpose": PURPOSE, "benchmark_eligible": False, "context": context(), "max_calls": 1,
                "max_reserved_tokens": 12000, "max_estimated_usd": .005, "duration_s": 60}

    def test_default_is_plan_only_and_does_not_construct_transport(self):
        with patch.object(sys, "argv", ["gaia.diagnosis_cli"]), \
             patch("gaia.diagnosis_cli.HttpxTransport", side_effect=AssertionError("NO_PROVIDER")):
            self.assertEqual(0, cli())

    def test_config_caps_modes_and_context_are_validated(self):
        config_valid(self.config())
        for key, bad in [("max_calls", 4), ("max_calls", True), ("max_estimated_usd", .006),
                ("duration_s", 0), ("duration_s", float("nan")), ("benchmark_eligible", True)]:
            value = self.config()
            value[key] = bad
            with self.assertRaises(ValueError):
                config_valid(value)
        bad = self.config()
        bad["context"]["config_ref"] = "not-a-hash"
        with self.assertRaises(ValueError):
            config_valid(bad)

    def test_exclusive_journal_prevents_restart_replay(self):
        config = self.config()
        with tempfile.TemporaryDirectory() as folder:
            journal = Journal(folder, config)
            journal({"kind": "OFFLINE_SENTINEL"})
            journal.close()
            with self.assertRaises(FileExistsError):
                Journal(folder, config)
            path = Path(folder) / config["context"]["run_id"] / "events.jsonl"
            self.assertEqual({"kind": "OFFLINE_SENTINEL"}, json.loads(path.read_text()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
