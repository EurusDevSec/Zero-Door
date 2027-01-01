"""Adapters for the existing Gaia rules and Hephaestus decision matrix.

No R1 action is executed until a separate approved guard/executor is wired in.
No action status is synthesized from the legacy API-only success messages.
"""
from copy import deepcopy
import json
import os
from pathlib import Path

from .client import permanent
from .contract import canonical, new_id, now, validate
from .decision_journal import DecisionJournal
from .formal_capture import METHOD, is_sha256, prepare_decision


class Detector:
    def __init__(self, client):
        self.client, self.pending = client, {}

    def publish(self, alert_type, service, metric, value, threshold, description, severity):
        key = (service, alert_type)
        if key not in self.pending:
            self.pending[key] = self.client.producer.event(self.client.context(), "DETECTED", {
                "rule_id": alert_type, "rule_version": "gaia-legacy-rules/r1-transport-1",
                "signature": alert_type + "/" + service, "metric": metric, "value": value,
                "threshold": threshold, "severity": severity, "description": description,
            }, "o.alert", target={"namespace": "target-app", "service": service, "flow": None}, alert_id=new_id("alt"))
        event = self.pending[key]
        try:
            self.client.publish(event)
        except Exception as error:
            # Unknown outcome: keep the SAME envelope for resend. Final refusal: drop it, so the
            # next alert gets a new ID, timestamp and observed value (ZR9-08).
            if permanent(error):
                del self.pending[key]
            raise
        del self.pending[key]
        return event


MODEL_FAILURES = {"TIMEOUT", "REFUSAL", "SCHEMA_INVALID"}  # what ModeGate takes as the reason for a fallback
PARAMS = {"SCALE_UP": {"replicas"}, "SCALE_DOWN": {"replicas"}, "ROLLBACK": {"revision"}, "BLOCK_IP": {"ttl_s"}}


class ActionParams:
    """Pinned operating parameters that complete a rules proposal when it is recorded: one service, or a list of them.

    They are lab configuration (replica limits, block time, the release verified as good), never ground truth of a
    trial. BLOCK_IP also names the address that the detector recorded. Other services keep the bare proposal, which
    an enforcer refuses.
    """
    def __init__(self, raw):
        given = json.loads(raw)
        self.services = {}
        for c in given if type(given) is list and given else [given]:
            if (type(c) is not dict or set(c) != {"service", "actions"} or type(c["service"]) is not str or type(c["actions"]) is not dict or not c["actions"]
                    or c["service"] in self.services
                    or any(kind not in PARAMS or type(values) is not dict or set(values) != PARAMS[kind] for kind, values in c["actions"].items())):
                raise ValueError("RULES_PARAMS_CONFIG")
            for kind, values in c["actions"].items():
                value = next(iter(values.values()))
                if not (type(value) is str and value if kind == "ROLLBACK" else type(value) is int and value > 0):
                    raise ValueError("RULES_PARAMS_CONFIG")
            self.services[c["service"]] = c["actions"]

    def __call__(self, action, target):
        params, actions = {"service": target["service"]}, self.services.get(target["service"], {})
        if action in actions:
            params.update(actions[action])
            if action == "BLOCK_IP":
                params["sources"] = [target["source_ip"]] if type(target.get("source_ip")) is str else []
        return params


def send_reserved(client, journal, key, row):
    """One attempt to record a reserved decision. Returns the error that stopped it, or None."""
    pending = journal.attempt(key)
    if pending is None:
        return None
    try:
        receipt = client.publish(pending)
        if (not isinstance(receipt, dict) or receipt.get("status") not in {"RECORDED", "DUPLICATE", "SEALED_DUPLICATE"}
                or receipt.get("event_id") != pending["event_id"]):
            raise TimeoutError("DECISION_RECEIPT_UNKNOWN")
    except Exception as error:
        if permanent(error):
            journal.finish(key, "REFUSED", str(error.code))
        elif row["attempts"] + 1 >= journal.MAX_ATTEMPTS:
            journal.finish(key, "UNKNOWN", type(error).__name__)
        return error
    journal.finish(key, "RECORDED")
    return None


class RulesConsumer:
    def __init__(self, client, decide, *, journal_path=None, clock=None, resolve_o=None, resolver_sha256=None, params=None):
        if ((resolve_o is None) != (resolver_sha256 is None)
                or resolve_o is not None and (not callable(resolve_o) or not is_sha256(resolver_sha256))):
            raise ValueError("invalid O resolver and pin")
        self.client, self.decide = client, decide
        path = os.getenv("ZD_RULES_PARAMS_FILE")  # opt-in: complete proposals for the enforcers
        if params is None and path:
            params = ActionParams(Path(path).read_text())
        self.params = params or (lambda action, target: {"service": target["service"]})
        self.resolve_o, self.resolver_sha256 = resolve_o, resolver_sha256
        self.journal = DecisionJournal(journal_path, **({"clock": clock} if clock else {}))

    def close(self):
        self.journal.close()

    def poll(self, group="B1"):
        """Decide the alerts of a B1 trial, or in B2 only those for which the model gave no usable answer."""
        records = list(self.client.records())
        events, errors = [], []
        for record in records:
            event = record.get("envelope") if isinstance(record, dict) else None
            if not isinstance(event, dict) or validate(event, "O"):
                errors.append(ValueError("invalid archive envelope"))
                continue
            events.append(event)
        # Durable dedup survives consumer restarts. This adapter emits decisions only.
        completed = [event for event in events if event.get("event_type") == "DECISION"
                and event.get("trial_id") == self.client.trial and event.get("group") == group
                and not validate(event, "O", "decision_rules") and event["payload"]["stage"] == "PROPOSAL"]
        done = {item["event_id"] for event in completed for item in event["payload"]["inputs"]}
        for event in completed:
            for item in event["payload"]["inputs"]:
                row = self.journal.get(item["event_id"])
                if row and canonical(event).decode() == row["envelope"]:
                    self.journal.finish(item["event_id"], "RECORDED")
        failed = {} if group == "B1" else {item["event_id"]: event["decision_id"] for event in events
                  if event.get("event_type") == "DECISION" and event.get("trial_id") == self.client.trial
                  and event["group"] == group and not validate(event, "O", "decision_llm")
                  and event["payload"]["stage"] == "PROPOSAL" and event["payload"]["response_kind"] in MODEL_FAILURES
                  for item in event["payload"]["inputs"]}
        sent = False  # One bounded HTTP publish per tick; no batch can monopolize the owner.
        for event in events:
            if event["event_type"] != "DETECTED" or event["trial_id"] != self.client.trial \
                    or event["event_id"] in done:
                continue
            if validate(event, "O", "detector"):
                errors.append(ValueError("invalid detector envelope"))
                continue
            if event["group"] != group or group != "B1" and event["event_id"] not in failed:
                continue  # B2 needs the recorded failure of its model first; B0/BM never auto-decide.
            def build():
                received_at = now()
                p = event["payload"]
                action = self.decide(p["rule_id"], p["severity"])
                ctx = {key: event[key] for key in ("run_id", "trial_id", "group", "method_version", "config_ref", "incident_id") if key in event}
                decision = self.client.producer.event(ctx, "DECISION", {
                    "stage": "PROPOSAL", "decision_source": "RULES",
                    "inputs": [{"event_id": event["event_id"], "received_at": received_at}],
                    "response_kind": "ACTION" if action else "NO_ACTION",
                    "proposal": {"action_type": action, "params": self.params(action, event["target"])} if action else None,
                    "fallback": event["event_id"] in failed, "fallback_of": failed.get(event["event_id"]), "prompt_version": None, "prompt_sha256": None,
                    "evidence_package_version": "o-envelope/1.0.0",
                }, "o.decision", target=event["target"], decision_id=new_id("dec"), causation_id=event["event_id"])
                if ctx["method_version"] == METHOD and action == "BLOCK_IP":
                    if self.resolve_o is None:
                        raise ValueError("FORMAL_RULES_RESOLVER_REQUIRED")
                    resolution = self.resolve_o(deepcopy(event)) or {"status": "RESOLVER_ERROR"}
                    return prepare_decision(decision, resolution=resolution, resolver_sha256=self.resolver_sha256)
                return decision
            try:
                row = self.journal.reserve(event, build)
            except ValueError as error:
                errors.append(error)
                continue
            if sent:
                continue
            if row["status"] != "PENDING":
                continue
            error = send_reserved(self.client, self.journal, event["event_id"], row)
            status = self.journal.get(event["event_id"])["status"]
            sent = error is not None or status == "RECORDED"  # an expired decision sends nothing
            if error:
                errors.append(error)
            elif status == "RECORDED":
                done.add(event["event_id"])
        if errors:
            raise errors[0]
