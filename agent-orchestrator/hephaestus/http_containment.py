"""Hephaestus enforcement of BLOCK_IP at the ingress; the loop around it is hephaestus/enforcer.py.

It writes one precreated, UID-pinned ConfigMap that Traefik loads as dynamic configuration. The address to block
comes from the detector's recorded event, never from an HTTP body. The deny router repeats the lab route's own match,
so other applications behind the same ingress stay reachable for a blocked address.

Every block has an expiry, but this process enforces it: Traefik does not know about time. While the process is down
an expired block stays in place until it runs again. Whether the ingress really answers 403 shows only in its access
log, which this process may not read, so it records no ACTION_COMPLETED success.
"""
import ipaddress
import json
import re
import time
import uuid

from event_pipeline.contract import valid_id
from event_pipeline.incluster import ApiError
from hephaestus.enforcer import CLAIM, check_evidence_age, final, log, run
from nemesis.command_guard import Refused

OWNER = "zero-door.io/containment-scope"
CHANGE = "zero-door.io/containment-change"  # on the ConfigMap: its last change; on the pod: the change it was refreshed for
MAX_RULES, MAX_TTL = 32, 600
RULE = {"action_id", "decision_id", "source_ip", "created_at", "expires_at"}
FIELDS = {"namespace", "config_map", "uid", "scope", "pod", "pod_uid", "target", "source_cidrs", "protected_ips", "entry_point", "service", "match", "ttl_sec", "max_rules", "claim"}


def read_config(raw):
    c = json.loads(raw)
    if type(c) is not dict or set(c) != FIELDS:
        raise ValueError("CONTAINMENT_CONFIG")
    if (type(c["ttl_sec"]) is not int or not 10 <= c["ttl_sec"] <= MAX_TTL or type(c["max_rules"]) is not int or not 1 <= c["max_rules"] <= MAX_RULES
            or type(c["target"]) is not dict or set(c["target"]) != {"namespace", "service"} or any(not re.fullmatch(r"[0-9a-f-]{36}", str(c[k])) for k in ("uid", "pod_uid"))
            or not re.fullmatch(r"[a-z0-9-]{1,63}", str(c["entry_point"])) or not re.fullmatch(r"[a-z0-9@-]{1,128}", str(c["service"]))
            or not re.fullmatch(r"(Host|PathPrefix)\(`[A-Za-z0-9./_-]{1,200}`\)", str(c["match"])) or not CLAIM.fullmatch(str(c["claim"]))):
        raise ValueError("CONTAINMENT_CONFIG")
    networks = [ipaddress.ip_network(x, strict=True) for x in c["source_cidrs"]]
    if not networks or any(n.version != 4 or not n.is_private or n.prefixlen < 16 for n in networks) or type(c["protected_ips"]) is not list or not c["protected_ips"]:
        raise ValueError("CONTAINMENT_SOURCES")
    return dict(c, source_cidrs=networks)


def render(rules, entry_point, service, match):
    """Traefik dynamic configuration (JSON is valid YAML). The middleware always exists, so the file is never empty."""
    http = {"middlewares": {"zd-deny": {"ipAllowList": {"sourceRange": ["255.255.255.255/32"]}}}}  # matches no client: every request gets 403
    if rules:
        sources = " || ".join(f"ClientIP(`{ip}`)" for ip in sorted({r["source_ip"] for r in rules}))
        http["routers"] = {"zd-deny": {"entryPoints": [entry_point], "priority": 1000, "middlewares": ["zd-deny"], "service": service, "rule": f"({sources}) && {match}"}}
    return json.dumps({"http": http}, sort_keys=True)


class IngressBlock:
    """The only writer of the block list. The ConfigMap is both the state and the enforcement input."""
    ACTIONS, API = frozenset({"BLOCK_IP"}), "configmaps.update+pods.patch"

    def __init__(self, api, config, clock=time.time):
        self.api, self.c, self.clock = api, config, clock
        self.path = f"/api/v1/namespaces/{config['namespace']}/configmaps/{config['config_map']}"
        self.pod_path = f"/api/v1/namespaces/{config['namespace']}/pods/{config['pod']}"
        self.ref = f"{config['namespace']}/{config['config_map']}"
        self.synced = None  # last change known to have reached the pod

    def allowed(self, source):
        try:
            address = ipaddress.ip_address(source)
        except ValueError:
            return False
        return str(address) == source and any(address in n for n in self.c["source_cidrs"]) and source not in self.c["protected_ips"]

    def _valid(self, rule):
        return (type(rule) is dict and set(rule) == RULE and valid_id(rule["action_id"], "act") and valid_id(rule["decision_id"], "dec") and self.allowed(rule["source_ip"])
                and type(rule["created_at"]) is type(rule["expires_at"]) is int and 0 < rule["expires_at"] - rule["created_at"] <= MAX_TTL)

    def _render(self, rules):
        return render(rules, self.c["entry_point"], self.c["service"], self.c["match"])

    def _read(self):
        """The current state, only if it is ours and both files say the same thing."""
        doc = self.api.request("GET", self.path)
        meta, data = doc["metadata"], doc.get("data") or {}
        if meta.get("uid") != self.c["uid"] or (meta.get("labels") or {}).get(OWNER) != self.c["scope"] or not meta.get("resourceVersion") or set(data) != {"rules.json", "block.yaml"}:
            raise Refused("STATE_OWNER", 409)
        try:
            rules, active = json.loads(data["rules.json"]), json.loads(data["block.yaml"])
        except ValueError as error:
            raise Refused("STATE_INVALID", 409) from error
        if (type(rules) is not list or len(rules) > self.c["max_rules"] or not all(self._valid(r) for r in rules)
                or len({r["action_id"] for r in rules}) != len(rules) or active != json.loads(self._render(rules))):
            raise Refused("STATE_INVALID", 409)
        return doc, rules

    def _pod(self):
        pod = self.api.request("GET", self.pod_path)
        if pod["metadata"].get("uid") != self.c["pod_uid"]:
            raise Refused("POD_CHANGED", 409)
        return pod

    def _change(self, change, sending=lambda *_: None, taken=lambda: None, failed=lambda _: None):
        """Compare-and-swap on resourceVersion. An unrelated edit causes a re-read; changed rules are refused."""
        before = None
        for _ in range(3):
            doc, rules = self._read()
            new = change(doc, rules)
            if new is None:
                return doc
            if before is not None and rules != before:
                raise Refused("CONCURRENT_EDIT", 409)
            before = rules
            doc["data"] = {"rules.json": json.dumps(new, sort_keys=True), "block.yaml": self._render(new)}
            doc["metadata"].setdefault("annotations", {})[CHANGE] = str(uuid.uuid4())
            sending(doc, rules, new)
            try:
                self.api.request("PUT", self.path, doc)
            except ApiError as error:
                failed(error)
                if error.status != 409:
                    raise
                continue
            taken()
            return doc
        raise Refused("STATE_CONFLICT", 409)

    def refresh(self, doc):
        """Have the kubelet update the mounted file now instead of at its next sync, tens of seconds later.

        Writes only when the ConfigMap carries a change that the pod was not yet refreshed for. A clean start writes nothing.
        """
        change = (doc["metadata"].get("annotations") or {}).get(CHANGE)
        if change is None or change == self.synced:
            return
        if (self._pod()["metadata"].get("annotations") or {}).get(CHANGE) != change:
            self.api.request("PATCH", self.pod_path, {"metadata": {"uid": self.c["pod_uid"], "annotations": {CHANGE: change}}})  # uid: rejected for any other pod
        self.synced = change

    def expected(self, action_type, target):
        if not self.allowed(target.get("source_ip")):
            raise Refused("SOURCE_NOT_ALLOWED", 409)
        return {"service": target["service"], "sources": [target["source_ip"]], "ttl_s": self.c["ttl_sec"]}

    def apply(self, action_type, action_id, decision_id, target, observed_at, journal):
        source, start = target["source_ip"], int(observed_at)
        if not self.allowed(source):
            raise Refused("SOURCE_NOT_ALLOWED", 409)
        rule = {"action_id": action_id, "decision_id": decision_id, "source_ip": source, "created_at": start, "expires_at": start + self.c["ttl_sec"]}

        result = {"source_ip": source, "expires_at": rule["expires_at"], "refreshed": True}

        def add(doc, rules):
            if any(r["action_id"] == action_id for r in rules):
                return None  # already written by an attempt whose outcome was unknown; the action ID proves whose it is
            intent = journal.intent(action_id)
            if intent and intent["state"] == "DONE":
                return None  # the API took it and it is gone again: expired, or removed by a person
            journal.attributable(action_id, doc["metadata"], "resourceVersion")
            self._pod()  # do not write for a pod that is not the pinned one; asked first, because the answer may take long
            now = self.clock()
            check_evidence_age(now, observed_at)
            if rule["expires_at"] <= now:
                raise Refused("BLOCK_ALREADY_EXPIRED", 409)
            live = [r for r in rules if r["expires_at"] > now]
            if any(r["source_ip"] == source for r in live):
                raise Refused("SOURCE_ALREADY_BLOCKED", 409)
            if len(live) >= self.c["max_rules"]:
                raise Refused("RULE_BUDGET", 409)
            return live + [rule]

        def sending(doc, rules, new):
            journal.plan(action_id, rules, new, result, {"resourceVersion": doc["metadata"]["resourceVersion"]}, self.clock())
        doc = self._change(add, sending, lambda: journal.applied(action_id, self.clock()), lambda error: journal.failed(action_id, error))
        try:
            self.refresh(doc)
        except Refused as error:  # the rule is written; the pod changed in between and mounts it on its own
            log("REFRESH_REFUSED", {"action_id": action_id, "reason": error.reason})
            result["refreshed"] = False
        except ApiError as error:  # the same when the API will not take the refresh; tick() goes on asking
            if not final(error):
                raise
            log("REFRESH_REFUSED", {"action_id": action_id, "status": error.status})
            result["refreshed"] = False
        return result

    def tick(self):
        removed = []

        def drop(_doc, rules):
            removed[:] = [r for r in rules if r["expires_at"] <= self.clock()]
            return [r for r in rules if r not in removed] if removed else None
        doc = self._change(drop)
        for rule in removed:
            log("EXPIRED", rule)
        self.refresh(doc)


if __name__ == "__main__":
    run(__doc__, read_config, IngressBlock)
