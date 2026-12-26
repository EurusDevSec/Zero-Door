"""Hephaestus enforcement of SCALE_UP and SCALE_DOWN, or of ROLLBACK, on one UID-pinned Deployment.

Scaling and rollback run as two processes with two accounts. Scaling may write only the scale subresource. Rollback
needs update on the whole Deployment, which would also allow any other pod template; only this code keeps it to one.

Scaling moves between two configured replica counts and never past them. It refuses while a HorizontalPodAutoscaler
targets the Deployment. An autoscaler created between that check and the write is not seen. SCALE_DOWN also needs the
full replica count, all of it updated and available, because the detector's evidence covers exactly those replicas.

Rollback goes to one pinned revision that was verified as good before the run, and only when the Deployment is running
something else. The bad revision is not configured: telling the agent which release is faulty would be telling it the
answer. Errors are measured over a window, so right after a release they may still belong to the one before it;
min_release_age_sec refuses those. A ReplicaSet that is used again keeps its old creation time and passes that check.

Each write carries resourceVersion, and a field that somebody else changed meanwhile is refused instead of overwritten.
The intended change is journalled first. After a lost answer the write is repeated only while metadata.generation is still
the journalled one, which means that no change of the spec landed. Otherwise the change is left unattributed, even when
the field has the intended value: somebody else may have set it. resourceVersion is journalled too, but it cannot decide
this, because every status update moves it.
"""
import copy
import hashlib
import json
import re
import time

from event_pipeline.contract import canonical
from event_pipeline.incluster import ApiError
from hephaestus.enforcer import CLAIM, check_evidence_age, run, timestamp
from nemesis.command_guard import Refused

HASH = "pod-template-hash"
COMMON = {"target", "deployment", "uid", "actions", "claim", "cooldown_sec"}
SCALE = {"min_replicas": (1, 10), "max_replicas": (2, 10)}


def template_sha256(template):
    """Identity of a pod template, the same for a Deployment and for the ReplicaSet made from it."""
    template = copy.deepcopy(template)
    (template["metadata"].get("labels") or {}).pop(HASH, None)
    return hashlib.sha256(canonical(template)).hexdigest()


def read_config(raw):
    c = json.loads(raw)
    if type(c) is not dict or type(c.get("actions")) is not list:
        raise ValueError("WORKLOAD_CONFIG")
    rollback = c["actions"] == ["ROLLBACK"]
    limits = {"cooldown_sec": (10, 3600), **({"min_release_age_sec": (0, 600)} if rollback else SCALE)}
    if (set(c) != COMMON | set(limits) | ({"known_good"} if rollback else set())
            or not rollback and (not c["actions"] or not set(c["actions"]) <= {"SCALE_UP", "SCALE_DOWN"})
            or any(type(c[k]) is not int or not low <= c[k] <= high for k, (low, high) in limits.items())
            or not rollback and c["min_replicas"] >= c["max_replicas"]
            or type(c["target"]) is not dict or set(c["target"]) != {"namespace", "service"}
            or any(not re.fullmatch(r"[a-z0-9-]{1,63}", str(x)) for x in (*c["target"].values(), c["deployment"]))
            or not re.fullmatch(r"[0-9a-f-]{36}", str(c["uid"])) or not CLAIM.fullmatch(str(c["claim"]))):
        raise ValueError("WORKLOAD_CONFIG")
    if rollback:
        good = c["known_good"]
        if (type(good) is not dict or set(good) != {"revision", "template_sha256"} or not re.fullmatch(r"[a-z0-9]{1,63}", str(good["revision"]))
                or not re.fullmatch(r"[0-9a-f]{64}", str(good["template_sha256"]))):
            raise ValueError("WORKLOAD_KNOWN_GOOD")
    return c


class DeploymentChange:
    """Compare-and-swap of one field of one Deployment. Subclasses name the field, the plan and the write."""
    def __init__(self, api, config, clock=time.time):
        self.api, self.c, self.clock = api, config, clock
        self.ACTIONS = frozenset(config["actions"])
        namespace = config["target"]["namespace"]
        self.apps = f"/apis/apps/v1/namespaces/{namespace}"
        self.path = f"{self.apps}/deployments/{config['deployment']}"
        self.scalers = f"/apis/autoscaling/v2/namespaces/{namespace}/horizontalpodautoscalers"
        self.ref = f"{namespace}/{config['deployment']}"

    def tick(self):
        pass

    def read(self):
        doc = self.api.request("GET", self.path)
        if doc["metadata"].get("uid") != self.c["uid"] or not doc["metadata"].get("resourceVersion"):
            raise Refused("TARGET_CHANGED", 409)
        return doc

    @staticmethod
    def settled(doc):
        """The controller has seen the current spec and every wanted replica runs it and is available."""
        wanted, status = doc["spec"].get("replicas", 1), doc.get("status", {})
        return status.get("observedGeneration", 0) >= doc["metadata"]["generation"] and all(
            status.get(k, 0) == wanted for k in ("replicas", "updatedReplicas", "availableReplicas"))

    def observed(self, doc):
        return {"replicas": doc["spec"].get("replicas", 1), "available": doc.get("status", {}).get("availableReplicas", 0)}

    def apply(self, action_type, action_id, decision_id, target, observed_at, journal):
        for _ in range(5):
            intent = journal.intent(action_id)
            if intent and intent["state"] == "DONE":  # the API took it, then this process stopped
                return intent["result"]
            doc = self.read()
            current, version = self.current(doc), {k: doc["metadata"][k] for k in ("generation", "resourceVersion")}
            journal.attributable(action_id, version, "generation")
            if intent and current != intent["before"]:
                raise Refused("CONCURRENT_EDIT", 409)
            check_evidence_age(self.clock(), observed_at)
            last = journal.last_change(action_id)
            if last is not None and self.clock() - last < self.c["cooldown_sec"]:
                raise Refused("ACTION_COOLDOWN", 409)
            after, result, body = self.plan(doc, action_type, observed_at)
            journal.plan(action_id, current, after, result, version, self.clock())
            try:
                self.api.request("PUT", self.path + self.SUBRESOURCE, body)
            except ApiError as error:
                journal.failed(action_id, error)
                if error.status != 409:
                    raise
                continue
            journal.applied(action_id, self.clock())
            return result
        raise Refused("STATE_CONFLICT", 409)


class Scale(DeploymentChange):
    API, SUBRESOURCE = "deployments/scale.update", "/scale"
    POSTCONDITIONS = {"SCALE_UP": "replicas_available", "SCALE_DOWN": "replicas_available"}

    def wanted(self, action_type):
        return self.c["max_replicas" if action_type == "SCALE_UP" else "min_replicas"]

    def expected(self, action_type, target):
        return {"service": target["service"], "replicas": self.wanted(action_type)}

    def current(self, doc):
        return doc["spec"].get("replicas", 1)

    def plan(self, doc, action_type, observed_at):
        now, wanted = self.current(doc), self.wanted(action_type)
        if not self.c["min_replicas"] <= now <= self.c["max_replicas"]:
            raise Refused("REPLICAS_OUTSIDE_LIMITS", 409)
        if now == wanted:
            raise Refused("ALREADY_AT_LIMIT", 409)
        if action_type == "SCALE_DOWN" and (now != self.c["max_replicas"] or not self.settled(doc)):
            raise Refused("DEPLOYMENT_NOT_SETTLED", 409)
        for item in self.api.request("GET", self.scalers)["items"]:
            ref = item["spec"]["scaleTargetRef"]
            if (ref["kind"], ref["name"]) == ("Deployment", self.c["deployment"]):
                raise Refused("AUTOSCALER_OWNS_REPLICAS", 409)
        meta = {k: doc["metadata"][k] for k in ("name", "namespace", "uid", "resourceVersion")}
        return wanted, {"from": now, "to": wanted}, {"apiVersion": "autoscaling/v1", "kind": "Scale", "metadata": meta, "spec": {"replicas": wanted}}

    def verify(self, action_type, accepted):
        doc = self.read()
        return self.settled(doc) and self.current(doc) == accepted["to"], self.observed(doc)


class Rollback(DeploymentChange):
    API, SUBRESOURCE = "deployments.update", ""
    POSTCONDITIONS = {"ROLLBACK": "revision_available"}

    def expected(self, action_type, target):
        return {"service": target["service"], "revision": self.c["known_good"]["revision"]}

    def current(self, doc):
        return template_sha256(doc["spec"]["template"])

    def plan(self, doc, action_type, observed_at):
        now, good = self.current(doc), self.c["known_good"]
        if now == good["template_sha256"]:
            raise Refused("NO_RELEASE_CHANGE", 409)
        owned = [r for r in self.api.request("GET", f"{self.apps}/replicasets")["items"]
                 if any(o["uid"] == self.c["uid"] for o in r["metadata"].get("ownerReferences", []))]
        running = [r for r in owned if template_sha256(r["spec"]["template"]) == now]
        if len(running) != 1:
            raise Refused("RELEASE_NOT_OBSERVED", 409)
        if observed_at - timestamp(running[0]["metadata"]["creationTimestamp"]) < self.c["min_release_age_sec"]:
            raise Refused("RELEASE_TOO_RECENT", 409)
        found = [r for r in owned if r["metadata"]["labels"].get(HASH) == good["revision"] and template_sha256(r["spec"]["template"]) == good["template_sha256"]]
        if len(found) != 1:
            raise Refused("KNOWN_GOOD_MISSING", 409)
        doc["spec"]["template"] = copy.deepcopy(found[0]["spec"]["template"])
        doc["spec"]["template"]["metadata"]["labels"].pop(HASH)
        return good["template_sha256"], {"from": running[0]["metadata"]["labels"][HASH], "to": good["revision"]}, doc

    def verify(self, action_type, accepted):
        doc = self.read()
        good = self.current(doc) == self.c["known_good"]["template_sha256"]
        return self.settled(doc) and good, dict(self.observed(doc), known_good=good)


def build(api, config, clock=time.time):
    return (Rollback if "ROLLBACK" in config["actions"] else Scale)(api, config, clock)


if __name__ == "__main__":
    run(__doc__, read_config, build)
