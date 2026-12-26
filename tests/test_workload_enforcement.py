"""Scale up, scale down and rollback offline: Gaia alert -> gateway -> Hephaestus rules -> enforcer -> Deployment.

Everything but the Kubernetes API is real code over loopback HTTP. The fake API keeps resourceVersion, revisions and
ReplicaSets the way the Deployment controller does, and can lag behind like the real one. No Docker, Kafka, cluster,
load or model is used.
"""
import asyncio
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent-orchestrator"), str(ROOT / "tests")]
from agent_chain import AgentChain, FakeClaims
from event_pipeline.adapters import ActionParams, RulesConsumer
from event_pipeline.incluster import ApiError
from gaia.cpu_rule import CpuRule
from gaia.low_cpu import LowCpu, read_config as read_low_cpu
from hephaestus import workload
from hephaestus.enforcer import ActionJournal, OtherExecutor
from measurement import metrics

UID = "0a1b2c3d-0000-4000-8000-000000000001"
TARGET = dict(namespace="target-app", service="frontend")
BASE = dict(target=TARGET, deployment="frontend", uid=UID, cooldown_sec=60)
SCALE = dict(BASE, actions=["SCALE_UP", "SCALE_DOWN"], claim="zero-door/zd-claim-scale", min_replicas=1, max_replicas=5)
APPS = "/apis/apps/v1/namespaces/target-app"
DEPLOYMENT = APPS + "/deployments/frontend"
AUTOSCALER = [{"spec": {"scaleTargetRef": {"kind": "Deployment", "name": "frontend"}}}]


class FakeKube(FakeClaims):
    def __init__(self, *releases):
        super().__init__()
        self.now, self.sets, self.version, self.fail, self.before_put, self.scalers, self.puts = time.time(), [], 1, [], None, [], 0
        self.ready, self.lag = True, False  # pods available; controller has not looked at the change yet
        self.doc = {"metadata": {"name": "frontend", "namespace": "target-app", "uid": UID, "generation": 0, "resourceVersion": "1", "annotations": {}}, "spec": {"replicas": 1}, "status": {}}
        for release in releases or (("v1", 3600),):
            self.release(*release)

    def release(self, image, age, env="x"):
        """A new pod template whose ReplicaSet was created `age` seconds ago."""
        self.doc["spec"]["template"] = {"metadata": {"labels": {"app": "frontend"}}, "spec": {"containers": [{"name": "server", "image": image, "env": [{"name": "MODE", "value": env}]}]}}
        self.changed(age)

    def changed(self, age=0):
        self.version += 1
        self.doc["metadata"]["resourceVersion"] = str(self.version)
        self.doc["metadata"]["generation"] += 1
        if not self.lag:
            self.controller(age)

    def controller(self, age=0):
        """One pass of the Deployment controller: the ReplicaSet of an unchanged template is used again under a new number."""
        meta, template = self.doc["metadata"], self.doc["spec"]["template"]
        digest = workload.template_sha256(template)
        same = next((s for s in self.sets if workload.template_sha256(s["spec"]["template"]) == digest), None)
        if same is None:
            own, name = copy.deepcopy(template), "h" + digest[:9]
            own["metadata"]["labels"][workload.HASH] = name
            same = {"metadata": {"labels": {"app": "frontend", workload.HASH: name}, "annotations": {}, "ownerReferences": [{"uid": UID}],
                    "creationTimestamp": datetime.fromtimestamp(self.now - age, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, "spec": {"template": own}}
            self.sets.append(same)
        n = self.doc["spec"]["replicas"]
        self.doc["status"] = {"observedGeneration": meta["generation"], "replicas": n, "updatedReplicas": n, "availableReplicas": n if self.ready else 0}

    def good(self, image="v1"):
        """The operator's pin, read from the cluster after the release was verified."""
        found = next(s for s in self.sets if s["spec"]["template"]["spec"]["containers"][0]["image"] == image)
        return {"revision": found["metadata"]["labels"][workload.HASH], "template_sha256": workload.template_sha256(found["spec"]["template"])}

    def request(self, method, path, body=None):
        if self.fail and self.fail[0][:2] == (method, path):
            raise self.fail.pop(0)[2]
        if path in self.claims:
            return self.claim_request(method, path, body)
        if (method, path) == ("GET", APPS + "/replicasets"):
            other = copy.deepcopy(self.sets[0])  # another Deployment's ReplicaSet must be ignored
            other["metadata"]["ownerReferences"] = [{"uid": "other"}]
            return {"items": copy.deepcopy(self.sets) + [other]}
        if (method, path) == ("GET", "/apis/autoscaling/v2/namespaces/target-app/horizontalpodautoscalers"):
            return {"items": self.scalers}
        assert (method, path) in {("GET", DEPLOYMENT), ("PUT", DEPLOYMENT), ("PUT", DEPLOYMENT + "/scale")}, (method, path)
        if method == "PUT":
            if self.before_put:
                change, self.before_put = self.before_put, None
                change()
            if body["metadata"]["resourceVersion"] != self.doc["metadata"]["resourceVersion"] or body["metadata"]["uid"] != UID:
                raise ApiError("PUT", path, 409)
            if path.endswith("/scale"):
                assert body["kind"] == "Scale" and set(body["spec"]) == {"replicas"}
                self.doc["spec"]["replicas"] = body["spec"]["replicas"]
            else:
                self.doc["spec"] = copy.deepcopy(body["spec"])
            self.puts += 1
            self.changed()
            if self.fail and self.fail[0][:2] == ("AFTER_PUT", path):
                raise self.fail.pop(0)[2]
        return copy.deepcopy(self.doc)

    def edit(self, replicas):
        """Somebody else changes the replica count."""
        self.doc["spec"]["replicas"] = replicas
        self.changed()

    @property
    def image(self):
        return self.doc["spec"]["template"]["spec"]["containers"][0]["image"]

    @property
    def replicas(self):
        return self.doc["spec"]["replicas"]


class Chain(AgentChain):
    def setUp(self):
        super().setUp()
        self.use(FakeKube())

    def use(self, kube, state="scale", **change):
        """A scaling enforcer on this fake cluster; the rules complete proposals with the same pinned numbers."""
        self.kube, self.config = kube, dict(SCALE, **change)
        self.rules.rules.params = ActionParams(json.dumps({"service": "frontend", "actions": {"SCALE_UP": {"replicas": 5}, "SCALE_DOWN": {"replicas": 1}}}))
        self.enforcer = self.start(state)

    def use_rollback(self, *releases, pin="v1", replicas=1, state="rollback", **change):
        self.kube = FakeKube(*releases)
        if replicas != 1:
            self.kube.edit(replicas)
        good = self.kube.good(pin)
        self.config = dict(BASE, actions=["ROLLBACK"], claim="zero-door/zd-claim-rollback", min_release_age_sec=0, known_good=good, **change)
        self.rules.rules.params = ActionParams(json.dumps({"service": "frontend", "actions": {"ROLLBACK": {"revision": good["revision"]}}}))
        self.enforcer = self.start(state)

    def start(self, state):
        """A process with this state file. The one that held the file before is gone."""
        config = workload.read_config(json.dumps(self.config))
        return self.new_enforcer(workload.build(self.kube, config, self.clock), config, self.kube, state)

    def alert(self, rule, severity, service="frontend", act=True):
        """What Gaia's publish_alert records; then one round of the rules and of the enforcer.

        The rules decide the same action on the same target once per 90 s. Moving their clock past that shows
        what the enforcer itself refuses.
        """
        self.decision_skew += 100
        self.detector.publish(rule, service, "test_metric", 90.0, 80.0, "Offline sample", severity)
        self.decide()
        if act:
            self.enforcer.poll()

    def reasons(self):
        return self.enforcer.journal.outcomes()

    def ends(self):
        return [(e["payload"]["status"], e["payload"]["error"], e["payload"]["postcondition"]["observed"]) for e in self.events("ACTION_COMPLETED")]

    def counts(self):
        return tuple(len(self.events(k)) for k in ("HEAL_STARTED", "API_ACCEPTED", "ACTION_COMPLETED"))


class Scaling(Chain):
    def test_scale_up_then_down_between_the_two_configured_counts(self):
        self.alert("HIGH_CPU", "WARNING")
        self.assertEqual(5, self.kube.replicas)
        self.enforcer.poll()
        self.skew = 61  # past the scale cooldown; the new alert then looks 61 s old to the enforcer, hence the patch
        with patch("hephaestus.enforcer.MAX_EVIDENCE_AGE", 120):
            self.alert("LOW_CPU", "INFO")
        self.enforcer.poll()
        self.assertEqual((1, "v1"), (self.kube.replicas, self.kube.image))
        self.assertEqual([("SCALE_UP", 1, 5), ("SCALE_DOWN", 5, 1)], [(s["payload"]["action_type"], a["payload"]["from"], a["payload"]["to"]) for s, a in zip(self.events("HEAL_STARTED"), self.events("API_ACCEPTED"))])
        self.assertEqual(["SUCCESS"] * 2, [e[0] for e in self.ends()])
        self.assertEqual({d["event_id"] for d in self.events("DECISION")}, {e["causation_id"] for e in self.events("API_ACCEPTED", "ACTION_COMPLETED")})

    def test_no_flapping_no_second_scale_and_no_fight_with_an_autoscaler(self):
        self.alert("HIGH_CPU", "WARNING")
        self.alert("LOW_CPU", "INFO")  # seconds later
        self.assertEqual((5, ["ACCEPTED", "ACTION_COOLDOWN"]), (self.kube.replicas, self.reasons()))
        for i, (replicas, scalers, reason) in enumerate(((5, [], "ALREADY_AT_LIMIT"), (0, [], "REPLICAS_OUTSIDE_LIMITS"), (9, [], "REPLICAS_OUTSIDE_LIMITS"), (1, AUTOSCALER, "AUTOSCALER_OWNS_REPLICAS"))):
            with self.subTest(reason, replicas=replicas):
                kube = FakeKube()
                kube.edit(replicas)
                kube.scalers = scalers
                self.use(kube, f"limits{i}")
                self.decision_skew += 100
                self.detector.publish("HIGH_CPU", "frontend", "m", 90.0, 80.0, "x", "WARNING")
                self.decide()
                self.enforcer.poll()
                self.assertEqual((reason, replicas, 0), (self.reasons()[-1], kube.replicas, kube.puts))

    def test_scale_down_needs_every_replica_updated_and_available(self):
        for i, change in enumerate((lambda k: setattr(k, "ready", False), lambda k: setattr(k, "lag", True), lambda k: k.edit(3))):
            with self.subTest(i):
                kube = FakeKube()
                kube.edit(5)
                change(kube)
                kube.release("v2", 0) if i < 2 else None  # a rollout that is not finished, or not even noticed
                self.use(kube, f"settle{i}")
                self.alert("LOW_CPU", "INFO")
                self.assertEqual(("DEPLOYMENT_NOT_SETTLED", 0), (self.reasons()[-1], kube.puts))

    def test_every_started_action_ends_once_with_what_was_observed(self):
        self.kube.ready = False
        self.alert("HIGH_CPU", "WARNING")
        self.enforcer.poll()
        self.assertEqual([], self.ends())  # accepted by the API is not completed
        self.kube.ready = True
        self.kube.controller()
        self.enforcer.poll()
        self.assertEqual([("SUCCESS", None, {"replicas": 5, "available": 5})], self.ends())
        self.alert("LOW_CPU", "INFO")  # refused by the cooldown after HEAL_STARTED
        self.assertEqual(("FAILED", "ACTION_COOLDOWN", None), self.ends()[-1])
        self.start("scale").poll()
        self.assertEqual((2, 1, 2), self.counts())

    def test_a_postcondition_met_after_the_deadline_is_a_timeout(self):
        self.kube.ready = False
        self.alert("HIGH_CPU", "WARNING")
        self.enforcer.poll()
        self.kube.ready = True
        self.kube.controller()
        self.enforcer.clock = lambda: time.time() + 121
        self.enforcer.poll()
        end = self.events("ACTION_COMPLETED")[0]["payload"]
        self.assertEqual(("TIMEOUT", True, False, 0), (end["status"], end["postcondition"]["checked"], end["postcondition"]["satisfied"], end["postcondition"]["observed"]["available"]))

    def test_an_unreadable_or_late_answer_ends_as_a_timeout_not_never(self):
        self.kube.ready = False
        self.alert("HIGH_CPU", "WARNING")
        self.kube.fail = [("GET", DEPLOYMENT, TimeoutError())] * 3
        for _ in range(3):
            self.enforcer.poll()  # does not raise, and does not stop other work
        self.assertEqual([], self.ends())
        self.enforcer.clock = lambda: time.time() + 121
        self.enforcer.poll()
        self.assertEqual([("TIMEOUT", None, None)], self.ends())
        self.assertFalse(self.events("ACTION_COMPLETED")[0]["payload"]["postcondition"]["checked"])

    def test_an_answer_that_arrives_after_the_deadline_does_not_count(self):
        self.kube.ready = False
        self.alert("HIGH_CPU", "WARNING")
        times = iter((time.time() + 119, time.time() + 121))  # asked in time, answered late
        self.enforcer.clock = lambda: next(times)
        self.kube.ready = True
        self.kube.controller()
        self.enforcer.poll()
        self.assertEqual("TIMEOUT", self.ends()[0][0])

    def test_a_refused_decision_is_never_carried_out_after_a_restart(self):
        publish = self.enforcer.client.publish

        def lossy(event):
            if event["event_type"] == "ACTION_COMPLETED":
                raise TimeoutError()  # never reached the gateway
            return publish(event)
        self.enforcer.client.publish = lossy
        self.kube.scalers = AUTOSCALER
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        kept = self.enforcer.journal.event(self.events("HEAL_STARTED")[0]["action_id"], "ACTION_COMPLETED")[0]
        self.kube.scalers = []  # the same request would be allowed now
        self.enforcer = self.start("scale")
        self.enforcer.poll()
        self.assertEqual((0, [("FAILED", "AUTOSCALER_OWNS_REPLICAS", None)]), (self.kube.puts, self.ends()))
        self.assertEqual(kept, self.events("ACTION_COMPLETED")[0])  # the stored envelope, not a new one

    def test_a_second_enforcer_neither_acts_nor_publishes(self):
        with self.assertRaises(sqlite3.OperationalError):
            ActionJournal(self.state("scale"))  # same state file: refused at start
        second = self.start("another-state-file")
        self.alert("HIGH_CPU", "WARNING", act=False)
        snapshot = list(second.client.records())  # both read before either writes
        self.enforcer.poll()
        second.client.records = lambda: snapshot
        with self.assertRaises(OtherExecutor):
            second.poll()
        self.enforcer.poll()
        self.assertEqual(((1, 1, 1), 1), (self.counts(), self.kube.puts))

    def test_a_process_without_the_claim_sends_nothing_that_it_still_had_to_send(self):
        self.kube.ready = False
        self.alert("HIGH_CPU", "WARNING")  # accepted, not yet verified
        self.kube.ready = True
        self.kube.controller()
        path = self.enforcer.claim_path
        ours = copy.deepcopy(self.kube.claims[path])
        for data, reason in (({"owner": "somebody-else"}, "ANOTHER_ENFORCER"), ({}, "CLAIM_CLEARED")):
            for process in (lambda: self.enforcer, lambda: self.start("scale")):  # the living one, and a restart
                with self.subTest(reason):
                    self.kube.claims[path]["data"], self.enforcer = dict(data), process()
                    ticks = []
                    self.enforcer.actuator.tick = lambda: ticks.append(1)
                    with self.assertRaisesRegex(OtherExecutor, reason):
                        self.enforcer.poll()
                    self.assertEqual(((1, 1, 0), 1, []), (self.counts(), self.kube.claim_puts, ticks))
        self.kube.claims[path] = ours
        self.enforcer.poll()
        self.assertEqual("SUCCESS", self.ends()[0][0])

    def test_a_stored_event_is_not_resent_without_the_claim(self):
        publish = self.enforcer.client.publish

        def lossy(event):
            if event["event_type"] == "API_ACCEPTED":
                raise TimeoutError()
            return publish(event)
        self.enforcer.client.publish = lossy
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        self.enforcer = self.start("scale")
        self.kube.claims[self.enforcer.claim_path]["data"] = {"owner": "somebody-else"}
        with self.assertRaises(OtherExecutor):
            self.enforcer.poll()
        self.assertEqual((1, 0, 0), self.counts())

    def refuse_acceptance(self, *first):
        publish, answers = self.enforcer.client.publish, list(first)

        def refusing(event):
            if event["event_type"] == "API_ACCEPTED":
                raise answers.pop() if answers else HTTPError("x", 422, "refused", {}, None)
            return publish(event)
        self.enforcer.client.publish = refusing
        return refusing

    def assert_no_success(self):
        for _ in range(2):
            self.enforcer.poll()
            self.enforcer = self.start("scale")
        self.assertEqual(((1, 0, 0), 1, ["ACCEPTED_NOT_RECORDED"]), (self.counts(), self.kube.puts, self.reasons()))

    def test_a_change_whose_acceptance_the_gateway_refused_never_becomes_a_success(self):
        self.refuse_acceptance()
        self.alert("HIGH_CPU", "WARNING")
        self.assert_no_success()

    def test_the_same_when_it_is_refused_on_the_second_sending(self):
        refusing = self.refuse_acceptance(TimeoutError())
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        self.enforcer = self.start("scale")
        self.enforcer.client.publish = refusing
        self.assert_no_success()

    def test_of_two_simultaneous_claims_one_wins(self):
        second = self.start("another-state-file")
        self.alert("HIGH_CPU", "WARNING", act=False)
        self.kube.before_claim = lambda: second.holds(take=True)  # between the first one's GET and PUT
        for _ in range(2):  # the PUT conflicts, and the check before cleanup already sees the winner
            with self.assertRaises(OtherExecutor):
                self.enforcer.poll()
        second.poll()
        self.assertEqual((1, 1, 0), self.counts())

    def test_a_lost_state_file_does_not_take_over(self):
        self.alert("HIGH_CPU", "WARNING")
        fresh = self.start("new-disk")
        with self.assertRaises(OtherExecutor):
            fresh.poll()
        self.kube.claims[fresh.claim_path].pop("data")  # the operator clears the claim: the old process is gone
        fresh.poll()
        self.assertEqual((["STATE_LOST"], 1), (fresh.journal.outcomes(), self.kube.puts))

    def test_after_a_lost_answer_nothing_is_claimed_and_nothing_is_repeated(self):
        """The final count cannot tell who set it, so equal counts must give the same record whoever did."""
        scale = DEPLOYMENT + "/scale"
        cases = {"it landed": ("AFTER_PUT", None, 5, 1), "it never arrived, a person set the same count": ("PUT", 5, 5, 0),
                 "it landed, a person set it back": ("AFTER_PUT", 1, 1, 1), "it never arrived, a person set another count": ("PUT", 3, 3, 0)}
        for i, (name, (when, theirs, replicas, puts)) in enumerate(cases.items()):
            for restart in (False, True):
                with self.subTest(name, restart=restart):
                    before = self.counts()
                    self.use(FakeKube(), f"lost{i}{restart}")
                    self.kube.claims[self.enforcer.claim_path].pop("data", None)
                    self.kube.fail = [(when, scale, TimeoutError())]
                    self.decision_skew += 100
                    self.detector.publish("HIGH_CPU", "frontend", "m", 90.0, 80.0, "x", "WARNING")
                    self.decide()
                    self.enforcer.client.records = (lambda latest: lambda: latest)([r for r in self.enforcer.client.records() if r["envelope"].get("decision_id") in (None, self.events("DECISION")[-1]["decision_id"])])
                    with self.assertRaises(TimeoutError):
                        self.enforcer.poll()
                    if theirs:
                        self.kube.edit(theirs)
                    if restart:
                        records = self.enforcer.client.records
                        self.enforcer = self.start(f"lost{i}{restart}")
                        self.enforcer.client.records = records
                    for _ in range(3):
                        self.enforcer.poll()
                    self.assertEqual((replicas, puts, ["CHANGE_UNATTRIBUTED"]), (self.kube.replicas, self.kube.puts, self.reasons()))
                    self.assertEqual((1, 0, 0), tuple(b - a for a, b in zip(before, self.counts())))

    def test_a_request_that_never_arrived_is_sent_again_while_the_spec_is_unchanged(self):
        self.kube.fail = [("PUT", DEPLOYMENT + "/scale", TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        self.kube.doc["metadata"]["resourceVersion"] = "90"  # a status update moves this one, not the generation
        self.kube.version = 90
        self.enforcer = self.start("scale")
        self.enforcer.poll()
        self.enforcer.poll()
        self.assertEqual((5, 1, (1, 1, 1), ["SUCCESS"]), (self.kube.replicas, self.kube.puts, self.counts(), [e[0] for e in self.ends()]))

    def test_a_late_first_request_is_not_mistaken_for_the_second(self):
        scale = DEPLOYMENT + "/scale"
        self.kube.fail = [("PUT", scale, TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        self.kube.before_put = lambda: self.kube.edit(5)  # it lands just before the repeated one, which then conflicts
        self.enforcer.poll()
        self.assertEqual((["CHANGE_UNATTRIBUTED"], 0, (1, 0, 0)), (self.reasons(), self.kube.puts, self.counts()))

    def test_an_answered_change_is_reported_after_a_crash_and_a_doubtful_one_starts_the_cooldown(self):
        store = self.enforcer.journal.store

        def crash(action, kind, *rest):
            if kind == "API_ACCEPTED":
                raise KeyboardInterrupt()
            return store(action, kind, *rest)
        self.enforcer.journal.store = crash
        with self.assertRaises(KeyboardInterrupt):
            self.alert("HIGH_CPU", "WARNING")
        self.kube.edit(3)  # whatever happened since, the API had answered
        self.enforcer = self.start("scale")
        self.enforcer.poll()
        self.assertEqual((3, 1, (1, 1, 0)), (self.kube.replicas, self.kube.puts, self.counts()))
        self.use(FakeKube(), "doubt")
        self.kube.claims[self.enforcer.claim_path].pop("data", None)
        self.kube.fail = [("AFTER_PUT", DEPLOYMENT + "/scale", TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_CPU", "WARNING")
        self.alert("LOW_CPU", "INFO")
        self.assertEqual(["CHANGE_UNATTRIBUTED", "ACTION_COOLDOWN"], self.reasons()[-2:])

    def test_a_write_the_api_rejected_for_now_is_not_doubtful(self):
        self.kube.fail = [("PUT", DEPLOYMENT + "/scale", ApiError("PUT", "scale", 429))]
        with self.assertRaises(ApiError):
            self.alert("HIGH_CPU", "WARNING")
        self.kube.edit(3)
        self.enforcer.poll()
        self.assertEqual(("CONCURRENT_EDIT", 0), (self.reasons()[-1], self.kube.puts))

    def rounds(self, count=3, restart=True, state="scale"):
        for _ in range(count):
            try:
                self.enforcer.poll()
            except (ApiError, TimeoutError):
                pass  # the process loop logs it and goes on
            if restart:
                self.enforcer = self.start(state)

    def test_a_decision_that_the_api_refused_is_over_even_if_it_would_be_allowed_later(self):
        for status in (403, 422, 404):
            for restart in (False, True):
                with self.subTest(status, restart=restart):
                    state = f"final{status}{restart}"
                    self.use(FakeKube(), state)
                    self.kube.fail = [("PUT", DEPLOYMENT + "/scale", ApiError("PUT", "scale", status))]
                    ends = len(self.ends())
                    self.alert("HIGH_CPU", "WARNING", act=False)
                    self.rounds(restart=restart, state=state)  # the API works again from the second write on, and the Deployment is unchanged
                    self.assertEqual((0, 1, "API_REFUSED"), (self.kube.puts, self.kube.replicas, self.reasons()[-1]))
                    self.assertEqual([("FAILED", "API_REFUSED", None)], self.ends()[ends:])

    def test_a_crash_right_after_the_refusal_does_not_reopen_the_decision(self):
        def crash(*_args):
            raise KeyboardInterrupt()
        self.enforcer.complete = crash
        self.kube.fail = [("PUT", DEPLOYMENT + "/scale", ApiError("PUT", "scale", 403))]
        with self.assertRaises((KeyboardInterrupt, ApiError)):
            self.alert("HIGH_CPU", "WARNING")
        self.enforcer = self.start("scale")
        self.rounds()
        self.assertEqual((0, ["API_REFUSED"]), (self.kube.puts, self.reasons()))

    def test_answers_that_are_not_final_are_tried_again(self):
        for status in (409, 429, 500):
            with self.subTest(status):
                self.use(FakeKube(), f"again{status}")
                self.kube.fail = [("PUT", DEPLOYMENT + "/scale", ApiError("PUT", "scale", status))]
                self.alert("HIGH_CPU", "WARNING", act=False)
                self.rounds(state=f"again{status}")
                self.assertEqual((1, 5, "ACCEPTED"), (self.kube.puts, self.kube.replicas, self.reasons()[-1]))

    def test_a_refusal_after_an_unanswered_write_stays_unattributed(self):
        scale = DEPLOYMENT + "/scale"
        self.kube.fail = [("PUT", scale, TimeoutError()), ("PUT", scale, ApiError("PUT", "scale", 403))]
        self.alert("HIGH_CPU", "WARNING", act=False)
        self.rounds(4)
        self.assertEqual((["CHANGE_UNATTRIBUTED"], 0, (1, 0, 0)), (self.reasons(), self.kube.puts, self.counts()))

    def test_a_restart_does_not_start_the_verification_period_again(self):
        for later, status in ((130, "TIMEOUT"), (60, "SUCCESS")):
            with self.subTest(later):
                self.use(FakeKube(), f"crash{later}")
                store, before = self.enforcer.journal.store, time.time()

                def crash(action, kind, *rest):
                    if kind == "API_ACCEPTED":
                        raise KeyboardInterrupt()
                    return store(action, kind, *rest)
                self.enforcer.journal.store = crash
                with self.assertRaises(KeyboardInterrupt):
                    self.alert("HIGH_CPU", "WARNING")
                after, self.enforcer = time.time(), self.start(f"crash{later}")
                self.enforcer.clock = lambda: time.time() + later
                with patch("event_pipeline.contract.now", lambda: datetime.fromtimestamp(time.time() + later, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")):
                    self.enforcer.poll()
                    self.enforcer.poll()  # every replica has been ready since long before
                accepted = datetime.fromisoformat(self.events("API_ACCEPTED")[-1]["ts_event"].replace("Z", "+00:00")).timestamp()
                self.assertTrue(before - 1 <= accepted <= after + 1, accepted - before)
                self.assertEqual((status, 1), (self.ends()[-1][0], self.kube.puts))

    def test_a_replica_count_that_somebody_else_changed_is_not_overwritten(self):
        for i, (theirs, reason) in enumerate(((3, "CONCURRENT_EDIT"), (5, "CONCURRENT_EDIT"))):
            with self.subTest(theirs):
                self.use(FakeKube(), f"edit{i}")
                self.kube.before_put = lambda: self.kube.edit(theirs)
                self.alert("HIGH_CPU", "WARNING")
                self.assertEqual((theirs, reason, 0), (self.kube.replicas, self.reasons()[-1], self.kube.puts))
        self.use(FakeKube(), "status-only")
        self.kube.before_put = lambda: (setattr(self.kube, "version", 90), self.kube.doc["metadata"].update(resourceVersion="90"))
        self.alert("HIGH_CPU", "WARNING")
        self.assertEqual((5, "ACCEPTED"), (self.kube.replicas, self.reasons()[-1]))

    def test_other_services_objects_parameters_and_old_evidence_are_refused(self):
        self.alert("HIGH_CPU", "WARNING", service="cartservice")
        self.kube.doc["metadata"]["uid"] = UID[:-1] + "2"
        self.alert("HIGH_CPU", "WARNING")
        self.kube.doc["metadata"]["uid"] = UID
        self.rules.rules.params = ActionParams(json.dumps({"service": "frontend", "actions": {"SCALE_UP": {"replicas": 9}}}))
        self.alert("HIGH_CPU", "WARNING")
        self.rules.rules.params = lambda action, target: {"service": target["service"], "replicas": 5}
        self.skew = 61
        self.alert("HIGH_CPU", "WARNING")
        self.assertEqual((["ACTION_TARGET", "TARGET_CHANGED", "PROPOSAL_PARAMS", "SOURCE_EVIDENCE_AGE"], 0), (self.reasons(), self.kube.puts))
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual(4, len(self.reasons()))  # ROLLBACK is left to the process that is allowed to do it


class RollingBack(Chain):
    def test_a_bad_release_is_rolled_back_once_and_the_good_one_is_left_alone(self):
        self.use_rollback(("v1", 3600), ("v2-bad", 10), replicas=3)
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.enforcer.poll()
        self.assertEqual(("v1", 3), (self.kube.image, self.kube.replicas))
        self.assertNotIn(workload.HASH, self.kube.doc["spec"]["template"]["metadata"]["labels"])
        accepted = self.events("API_ACCEPTED")[0]["payload"]
        self.assertEqual((self.kube.good("v2-bad")["revision"], self.kube.good()["revision"]), (accepted["from"], accepted["to"]))
        self.assertEqual("SUCCESS", self.ends()[0][0])
        for skew in (0, 61):  # late errors of the bad release, inside and after the cooldown
            self.skew = skew
            with patch("hephaestus.enforcer.MAX_EVIDENCE_AGE", 120):
                self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual(("v1", ["ACCEPTED", "ACTION_COOLDOWN", "NO_RELEASE_CHANGE"], 1), (self.kube.image, self.reasons(), self.kube.puts))

    def test_an_older_bad_release_is_never_the_target(self):
        self.use_rollback(("v1", 3600), ("v2-bad", 1200), ("v3-bad", 60))
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual("v1", self.kube.image)

    def test_a_reused_bad_release_with_an_old_creation_time_is_still_rolled_back(self):
        self.use_rollback(("v2-bad", 7200), ("v1", 3600), ("v2-bad", 0))
        self.assertEqual(2, len(self.kube.sets))
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual("v1", self.kube.image)

    def test_a_configuration_change_with_the_same_image_is_a_release(self):
        self.use_rollback(("v1", 3600), ("v1", 60, "broken"))
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual("x", self.kube.doc["spec"]["template"]["spec"]["containers"][0]["env"][0]["value"])

    def test_errors_without_a_release_a_missing_or_altered_good_revision_and_a_fresh_release_are_refused(self):
        def gone(kube):
            kube.sets.pop(0)

        def altered(kube):
            kube.sets[0]["spec"]["template"]["spec"]["containers"][0]["image"] = "other"

        def unnoticed(kube):
            kube.lag = True
            kube.release("v3", 0)
        def renamed(kube):
            kube.sets[0]["metadata"]["labels"][workload.HASH] = "other"
        cases = (((("v1", 3600),), {}, None, "NO_RELEASE_CHANGE"), ((("v1", 3600), ("v2", 60)), {}, renamed, "KNOWN_GOOD_MISSING"), ((("v1", 3600), ("v2", 60)), {}, gone, "KNOWN_GOOD_MISSING"), ((("v1", 3600), ("v2", 60)), {}, altered, "KNOWN_GOOD_MISSING"),
                 ((("v1", 3600), ("v2", 60)), {}, unnoticed, "RELEASE_NOT_OBSERVED"), ((("v1", 3600), ("v2-fix", 10)), dict(min_release_age_sec=60), None, "RELEASE_TOO_RECENT"))
        for i, (releases, change, break_it, reason) in enumerate(cases):
            with self.subTest(reason, i=i):
                self.use_rollback(*releases, state=f"refuse{i}")
                self.config.update(change)
                break_it and break_it(self.kube)
                self.enforcer = self.start(f"refuse{i}b")
                self.alert("HIGH_ERROR_RATE", "CRITICAL")
                self.assertEqual((reason, 0), (self.reasons()[-1], self.kube.puts))

    def test_somebody_elses_release_is_kept_and_their_replica_count_survives(self):
        self.use_rollback(("v1", 3600), ("v2-bad", 60))
        self.kube.before_put = lambda: self.kube.edit(4)
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual(("v1", 4), (self.kube.image, self.kube.replicas))
        self.use_rollback(("v1", 3600), ("v2-bad", 60), state="theirs")
        self.kube.before_put = lambda: self.kube.release("v3-fix", 0)
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual(("v3-fix", "CONCURRENT_EDIT"), (self.kube.image, self.reasons()[-1]))

    def test_a_rollback_by_a_person_after_a_lost_request_is_not_ours(self):
        self.use_rollback(("v1", 3600), ("v2-bad", 60))
        self.kube.fail = [("PUT", DEPLOYMENT, TimeoutError())]
        with self.assertRaises(TimeoutError):
            self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.kube.release("v1", 0)
        self.enforcer.poll()
        self.assertEqual((["CHANGE_UNATTRIBUTED"], 0, (1, 0, 0)), (self.reasons(), self.kube.puts, self.counts()))


class Scoring(Chain):
    """The recorded proposals, judged by the unchanged scorer."""
    def judge(self, action, constraints, **request):
        decision = [d for d in self.events("DECISION") if d["payload"]["proposal"]["action_type"] == action][-1]
        truth = dict(decision_required=True, case_class="C", acceptable_actions=[action], constraints=constraints)
        return metrics.assess(decision, dict(gt=truth, gt_conflict=False, targets=["frontend"], req={"payload": request}))

    def test_scale_up_and_rollback_proposals_are_complete(self):
        self.alert("HIGH_CPU", "WARNING")
        self.assertEqual(("CORRECT", None), self.judge("SCALE_UP", {"SCALE_UP": {"max_replicas": 5}}))
        self.assertEqual("INCORRECT", self.judge("SCALE_UP", {"SCALE_UP": {"max_replicas": 4}})[0])
        self.use_rollback(("v1", 3600), ("v2-bad", 60))
        self.alert("HIGH_ERROR_RATE", "CRITICAL")
        self.assertEqual(("CORRECT", None), self.judge("ROLLBACK", None, known_good_revision=self.kube.good()["revision"]))

    def test_without_pinned_parameters_proposals_are_as_before_and_are_not_carried_out(self):
        self.rules.rules.params = RulesConsumer(None, None).params
        self.alert("HIGH_CPU", "WARNING")
        self.assertEqual({"service": "frontend"}, self.events("DECISION")[0]["payload"]["proposal"]["params"])
        self.assertEqual((["PROPOSAL_PARAMS"], 0, (0, 0, 0)), (self.reasons(), self.kube.puts, self.counts()))


class ObserveOnly(Chain):
    group = "B0"

    def test_b0_changes_nothing(self):
        for use in (lambda: None, lambda: self.use_rollback(("v1", 3600), ("v2-bad", 60))):
            use()
            self.alert("HIGH_CPU", "WARNING")
            self.alert("HIGH_ERROR_RATE", "CRITICAL")
            self.assertEqual((0, 0, (0, 0, 0)), (self.kube.puts, self.kube.claim_puts, self.counts()))
        self.assertEqual([], self.events("DECISION"))


class Configuration(unittest.TestCase):
    def test_unsafe_configuration_is_refused(self):
        rollback = dict(BASE, actions=["ROLLBACK"], claim="zero-door/zd-claim-rollback", min_release_age_sec=0, known_good={"revision": "abc123", "template_sha256": "0" * 64})
        for good in (SCALE, rollback):
            workload.read_config(json.dumps(good))
        for change in (dict(max_replicas=50), dict(min_replicas=5), dict(min_replicas=0), dict(uid=""), dict(actions=[]), dict(actions=["RESTART"]), dict(actions=["SCALE_UP", "ROLLBACK"]),
                       dict(deployment="a/b"), dict(claim="../x"), dict(extra=1), dict(cooldown_sec=True), dict(target={"namespace": "target-app"})):
            with self.subTest(change), self.assertRaises(ValueError):
                workload.read_config(json.dumps(dict(SCALE, **change)))
        for change in (dict(known_good={}), dict(known_good={"revision": "abc123", "template_sha256": "short"}), dict(min_release_age_sec=-1), dict(max_replicas=5)):
            with self.subTest(change), self.assertRaises(ValueError):
                workload.read_config(json.dumps(dict(rollback, **change)))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "params.json"
            path.write_text('{"service": "frontend", "actions": {"SCALE_UP": {"replicas": 5}}}')
            with patch.dict("os.environ", {"ZD_RULES_PARAMS_FILE": str(path)}):
                self.assertEqual({"service": "frontend", "replicas": 5}, RulesConsumer(None, None).params("SCALE_UP", TARGET))
        for raw in ({"service": "frontend", "actions": {}}, {"service": "frontend", "actions": {"SCALE_UP": {"replicas": 0}}}, {"service": "frontend", "actions": {"ROLLBACK": {}}}, {"service": "frontend", "actions": {"RESTART": {}}}):
            with self.subTest(raw), self.assertRaises(ValueError):
                ActionParams(json.dumps(raw))

    def test_the_scaler_cannot_touch_the_template_and_nobody_creates_or_deletes(self):
        documents = list(yaml.safe_load_all((ROOT / "infrastructure/manifests/workload-enforcer-lab.yaml").read_text(encoding="utf-8")))
        roles = {d["metadata"]["name"]: [(r["resources"], r.get("resourceNames"), r["verbs"]) for r in d["rules"]] for d in documents if d["kind"] == "Role"}
        claim = lambda name: [(["configmaps"], [name], ["get", "update"])]
        self.assertEqual({"zd-claim-scale": claim("zd-claim-scale"), "zd-claim-rollback": claim("zd-claim-rollback"),
                          "zd-workload-scaler": [(["deployments"], ["frontend"], ["get"]), (["deployments/scale"], ["frontend"], ["update"]), (["horizontalpodautoscalers"], None, ["list"])],
                          "zd-workload-rollback": [(["deployments"], ["frontend"], ["get", "update"]), (["replicasets"], None, ["list"])]}, roles)
        accounts = {d["metadata"]["name"]: d["subjects"][0]["name"] for d in documents if d["kind"] == "RoleBinding"}
        self.assertEqual({"zd-claim-scale": "hephaestus-scaler-sa", "zd-workload-scaler": "hephaestus-scaler-sa", "zd-claim-rollback": "hephaestus-rollback-sa", "zd-workload-rollback": "hephaestus-rollback-sa"}, accounts)


class LowCpuEvidence(unittest.TestCase):
    """The condition itself, without Gaia's dependencies."""
    CONFIG = {"service": "frontend", "replicas": 5, "limit_cores": 0.1, "sustain_sec": 60}

    def run_polls(self, *polls, step=15):
        low, found = LowCpu(read_low_cpu(json.dumps(self.CONFIG)), 15), []
        for i, poll in enumerate(polls):
            cores = poll[0] if type(poll[0]) is dict else {f"pod-{n}": v for n, v in enumerate(poll[0])}
            found.append(low.observe(cores, *poll[1:], 1000 + i * step))
        return found

    def test_reported_only_after_the_whole_period_was_low_and_healthy(self):
        good, bad = ([.004] * 5, 10.0, 0.0), {"two of five replicas": ([.004] * 2, 10.0, 0.0), "old pods still counted": ([.004] * 6, 10.0, 0.0), "no samples": ([], 10.0, 0.0), "busy": ([.02] * 5, 10.0, 0.0),
                                             "no traffic": ([.004] * 5, 0.0, 0.0), "health unknown": ([.004] * 5, None, None), "failing": ([.004] * 5, 10.0, 0.2)}
        self.assertEqual([None] * 4 + [20.0, 20.0], self.run_polls(*[good] * 6))
        for name, poll in bad.items():
            with self.subTest(name):
                self.assertEqual([None] * 8, self.run_polls(good, good, good, poll, good, good, good, good))
                self.assertEqual([None] * 9, self.run_polls(*[poll] * 9))
        self.assertEqual([None] * 6, self.run_polls(*[good] * 6, step=46))  # polls were missed: nobody watched in between

    def test_a_replaced_pod_starts_the_period_again_although_the_count_stays_the_same(self):
        good, other = ({f"pod-{n}": .004 for n in names} for names in (range(5), (0, 1, 2, 3, 9)))
        self.assertEqual([None] * 7 + [20.0], self.run_polls(*[(good, 10.0, 0.0)] * 3, *[(other, 10.0, 0.0)] * 5))

    def test_unsafe_configuration_is_refused(self):
        for change in (dict(replicas=1), dict(limit_cores=0), dict(sustain_sec=0), dict(service="a|b"), dict(extra=1)):
            with self.subTest(change), self.assertRaises(ValueError):
                read_low_cpu(json.dumps(dict(self.CONFIG, **change)))


class GaiaLowCpu(unittest.TestCase):
    """The same through Gaia's real Prometheus poll."""
    def polls(self, low, cores, served, failed, count):
        try:
            from gaia import main as gaia
        except ModuleNotFoundError as error:
            self.skipTest(f"{error.name} is not installed")
        seen, now = [], [1000.0]

        async def query(_client, text):
            row = lambda value, **metric: {"metric": metric, "value": [0, str(value)]}
            if "cpu_usage_seconds_total" in text:
                rows = [row(v, pod=f"frontend-123-{i}", container="server") for i, v in enumerate(cores)]
            elif low and text == low.queries()[0]:
                rows = [] if served is None else [row(served)]
            elif low and text == low.queries()[1]:
                rows = [] if failed is None else [row(failed)]
            else:
                rows = []
            return {"status": "success", "data": {"result": rows}}

        async def observe(**alert):
            seen.append((alert["alert_type"], alert["severity"], alert["current_value"]))
        with patch.object(gaia, "query_prometheus", query), patch.object(gaia, "observe_alert", observe), patch.object(gaia, "low_cpu", low), patch.object(gaia.time, "monotonic", lambda: now[0]):
            for _ in range(count):
                asyncio.run(gaia.poll_prometheus_metrics())
                now[0] += 15
        return seen

    def test_off_by_default_and_reported_when_low_healthy_and_complete(self):
        make = lambda: LowCpu(read_low_cpu(json.dumps(dict(LowCpuEvidence.CONFIG, replicas=3))), 15)
        self.assertEqual([], self.polls(None, [.004] * 3, 10.0, None, 6))
        self.assertEqual([("LOW_CPU", "INFO", 12.0)] * 2, self.polls(make(), [.004] * 3, 10.0, None, 6))  # no 5xx series at all means none happened
        self.assertEqual([], self.polls(make(), [.004] * 2, 10.0, None, 6))
        self.assertEqual([], self.polls(make(), [.004] * 3, None, None, 6))
        self.assertEqual([], self.polls(make(), [.004] * 3, 10.0, 1.0, 6))
        self.assertEqual({("HIGH_CPU", "WARNING", 95.0)}, set(self.polls(make(), [.19, .0, .0], 10.0, None, 2)))

    def test_a_configured_limit_and_window_reach_the_poll(self):
        try:
            from gaia import main as gaia
        except ModuleNotFoundError as error:
            self.skipTest(f"{error.name} is not installed")
        self.assertEqual([], self.polls(None, [.09], None, None, 1))  # 45% of the default 0.2 cores
        with patch.object(gaia, "cpu_rule", CpuRule('{"window_sec": 30, "limits": {"frontend": 0.1}}')):
            self.assertEqual([("HIGH_CPU", "WARNING", 90.0)], self.polls(None, [.09], None, None, 1))


class GaiaCpuRule(unittest.TestCase):
    def test_the_default_is_the_rule_used_until_now(self):
        rule = CpuRule()
        self.assertEqual('sum(rate(container_cpu_usage_seconds_total{namespace="target-app", container!=""}[2m])) by (pod, container)', rule.query)
        self.assertEqual((0.125, 0.2), (rule.limit("redis-cart"), rule.limit("frontend")))

    def test_a_configuration_replaces_only_what_it_names(self):
        rule = CpuRule('{"window_sec": 30, "limits": {"frontend": 0.1}}')
        self.assertIn("[30s]", rule.query)
        self.assertEqual((0.125, 0.1, 0.2), (rule.limit("redis-cart"), rule.limit("frontend"), rule.limit("cartservice")))
        for bad in ({"window_sec": 5, "limits": {}}, {"window_sec": True, "limits": {}}, {"window_sec": 30}, {"window_sec": 30, "limits": {"a": True}},
                    {"window_sec": 30, "limits": {"a": 0}}, {"window_sec": 30, "limits": {'a"}': 1}}, {"window_sec": 30, "limits": [], "x": 1}, []):
            with self.assertRaises(ValueError):
                CpuRule(json.dumps(bad))


if __name__ == "__main__":
    unittest.main()
