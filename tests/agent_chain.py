"""Shared offline setup: real gateway, rules consumer and enforcer over loopback HTTP. Holds no tests itself."""
import copy
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent-orchestrator"))
from event_pipeline.adapters import Detector, RulesConsumer
from event_pipeline.client import Client
from event_pipeline.contract import Producer, new_id
from event_pipeline.gateway import Gateway, server
from event_pipeline.store import Archive
from hephaestus.command_guard import GuardedRules
from event_pipeline.incluster import ApiError
from hephaestus.enforcer import ActionJournal, Enforcer
from hephaestus.main import decide_action

CLOCK = {"clock_id": "clk_test", "clock_source": "UNKNOWN", "resolution_ms": None}


class FakeClaims:
    """The claim ConfigMaps of the manifests, with resourceVersion semantics."""
    def __init__(self):
        self.claims = {f"/api/v1/namespaces/zero-door/configmaps/zd-claim-{x}": {"metadata": {"resourceVersion": "1"}} for x in ("scale", "rollback", "ingress")}
        self.claim_puts, self.before_claim = 0, None

    def claim_request(self, method, path, body):
        if method == "PUT":
            if self.before_claim:
                change, self.before_claim = self.before_claim, None
                change()
            if body["metadata"]["resourceVersion"] != self.claims[path]["metadata"]["resourceVersion"]:
                raise ApiError("PUT", path, 409)
            self.claims[path] = copy.deepcopy(body)
            self.claims[path]["metadata"]["resourceVersion"] = str(int(body["metadata"]["resourceVersion"]) + 1)
            self.claim_puts += 1
        return copy.deepcopy(self.claims[path])


class AgentChain(unittest.TestCase):
    group = "B1"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.archive = Archive(Path(self.temp.name) / "O", "O")
        self.addCleanup(self.archive.close)
        self.keys = {role: (role + "-test-token").ljust(48, "x") for role in ("harness", "detector", "decision_rules", "decision_llm", "executor", "reader")}
        self.gateway = Gateway(self.archive, self.keys)
        self.http = server(self.gateway, ("127.0.0.1", 0))
        threading.Thread(target=self.http.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        self.ctx = {"run_id": new_id("run"), "trial_id": new_id("trl"), "group": self.group, "config_ref": "sha256:" + "1" * 64, "method_version": "agent-chain-test"}
        harness = Producer("harness", "test", CLOCK)
        for context, kind in ((dict(self.ctx, trial_id=None), "RUN_CONTEXT"), (self.ctx, "TRIAL_CONTEXT")):
            self.gateway.submit(harness.event(context, kind, {}, "o.context"), "harness", "test")
        self.skew, self.decision_skew = 0.0, 0.0
        self.clock = lambda: time.time() + self.skew
        self.rules = GuardedRules(self.client("decision_rules"), RulesConsumer(self.client("decision_rules"), decide_action,
                                                                               clock=lambda: time.time() + self.decision_skew))
        self.addCleanup(self.rules.rules.close)
        self.detector, self.journals = Detector(self.client("detector")), {}
        self.addCleanup(lambda: [j.close() for j in self.journals.values()])

    def client(self, role):
        return Client(f"http://127.0.0.1:{self.http.server_port}", self.keys[role], self.keys["reader"], self.ctx["run_id"], self.ctx["trial_id"], Producer(role, "test", CLOCK))

    def state(self, name):
        return Path(self.temp.name) / (name + ".sqlite")

    def new_enforcer(self, actuator, config, api, state):
        """A process with this state file; the process that held the file before has ended."""
        if state in self.journals:
            self.journals.pop(state).close()
        self.journals[state] = ActionJournal(self.state(state))
        return Enforcer(self.client("executor"), actuator, config["target"], self.journals[state], api, config["claim"])

    def events(self, *kinds):
        return [r["envelope"] for r in self.archive.records(self.ctx["run_id"]) if r["envelope"]["event_type"] in kinds]

    def decide(self):
        for _ in range(6):  # one publication per tick
            self.rules.poll()
