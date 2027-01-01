"""Shared loop of the processes that carry out recorded decisions. Nothing runs on import.

hephaestus/main.py only records decisions and holds no Kubernetes credential. An enforcer reads the authenticated
archive, checks that a decision rests on the detector's own recorded event and names exactly the pinned parameters,
admits it through ModeGate and hands it to one actuator. Each actuator runs as its own process with its own account.

Exactly one enforcer acts per scope. The state file is locked for the life of the process, and its owner ID must hold
the scope's claim ConfigMap. Ownership is read again before stored events are resent, before verification, before each
action and before cleanup; a process that does not hold the claim writes nothing. A state file claims a scope once: when
its claim is cleared or taken, it never claims again. A lost state file needs an operator to clear the claim.
This is not a distributed lock. Between that check and the write that follows, an administrator could still move the
claim, so the operating rule is: never clear or move a claim before the old process has ended.

Every envelope and every refusal is stored before it is sent, so a restart resends the same event and never
reconsiders a refused decision.

An actuator provides ACTIONS, API, ref, tick(), expected(action_type, target) and apply(action_type, action_id,
decision_id, target, observed_at, journal). An unknown outcome is retried, so apply must tell from evidence whether its
own earlier write landed. When it cannot, it raises Unattributed: nothing is written again and neither API_ACCEPTED nor a
terminal event is sent. The state file keeps the reason for a person to reconcile, and the scorer sees no terminal event.
A write that the API finally refused (403, 422 and the like) ends its decision as FAILED; it is not tried again when the
cause is gone. API_ACCEPTED carries the time at which the API answered, also when it is built after a restart, so a
restart does not extend VERIFY_SEC.
API_ACCEPTED means that the Kubernetes API took the change. ACTION_COMPLETED is FAILED when the change was refused after
HEAL_STARTED, SUCCESS when verify() saw it in place within VERIFY_SEC, otherwise TIMEOUT. An actuator without
POSTCONDITIONS gets no terminal event, which the contract scores as ACTION_TERMINAL_MISSING. The same holds when the
gateway finally refused API_ACCEPTED: without that record there is no SUCCESS. None of these mean that the service
recovered; an independent probe decides that.

Not provided: GUARD_VERDICT. Its role key belongs to the guard, not to the executor, so metric M3 (guard) cannot be
evaluated from runs of this process.
"""
import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid

from event_pipeline.client import Client, permanent
from event_pipeline.contract import canonical, validate
from event_pipeline.incluster import InCluster
from hephaestus.command_guard import ModeGate
from nemesis.command_guard import Refused

logger = logging.getLogger("hephaestus-enforcer")
MAX_EVIDENCE_AGE, VERIFY_SEC = 60, 120
CLAIM = re.compile(r"[a-z0-9-]{1,63}/[a-z0-9-]{1,63}")  # namespace/name of the claim ConfigMap


def check_evidence_age(now, observed_at):
    if not -5 <= now - observed_at <= MAX_EVIDENCE_AGE:
        raise Refused("SOURCE_EVIDENCE_AGE", 409)


def timestamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def log(what, value):
    logger.warning("ENFORCER %s %s", what, json.dumps(dict(value, at=round(time.time(), 3)), sort_keys=True))


class OtherExecutor(RuntimeError):
    """Another enforcer owns this scope. This process must not act or publish."""


class Unattributed(RuntimeError):
    """The object changed after a write that got no answer. Nothing proves whose change it is."""


def rejected(error):
    """The API answered that it did not take the write. 408 and 5xx leave that open."""
    return 400 <= error.status < 500 and error.status != 408


def final(error):
    """It would not take the same write later either: neither a conflict nor a limit on the request rate."""
    return rejected(error) and error.status not in {409, 429}


class ActionJournal:
    """Durable outbox, outcomes and change intents of one enforcer, in one SQLite file that it alone can open."""
    def __init__(self, path):
        p = Path(path)
        if p.is_symlink() or not p.parent.is_dir():
            raise ValueError("ENFORCER_STATE_PATH")
        self.db = sqlite3.connect(str(p), timeout=0, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA locking_mode=EXCLUSIVE")  # the lock is kept until close or process exit
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("BEGIN EXCLUSIVE")
            self.db.execute("CREATE TABLE IF NOT EXISTS owner (id TEXT NOT NULL, claimed INTEGER NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS events (action TEXT, kind TEXT, envelope TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY (action, kind))")
            self.db.execute("CREATE TABLE IF NOT EXISTS outcomes (action TEXT PRIMARY KEY, outcome TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS intents (action TEXT PRIMARY KEY, before TEXT NOT NULL, after TEXT NOT NULL, result TEXT NOT NULL, "
                            "version TEXT NOT NULL, state TEXT NOT NULL, doubt INTEGER NOT NULL, at REAL NOT NULL)")
            if self.db.execute("SELECT count(*) FROM owner").fetchone()[0] == 0:
                self.db.execute("INSERT INTO owner VALUES (?,0)", (str(uuid.uuid4()),))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.close()
            raise
        self.owner, self.claimed = self.db.execute("SELECT id, claimed FROM owner").fetchone()

    def close(self):
        self.db.close()

    def set_claimed(self):
        if not self.claimed:
            self.db.execute("UPDATE owner SET claimed=1")
            self.claimed = 1

    def outcome(self, action):
        row = self.db.execute("SELECT outcome FROM outcomes WHERE action=?", (action,)).fetchone()
        return row and row[0]

    def outcomes(self):
        return [r[0] for r in self.db.execute("SELECT outcome FROM outcomes ORDER BY rowid")]

    def finish(self, action, outcome):
        self.db.execute("INSERT OR IGNORE INTO outcomes VALUES (?,?)", (action, outcome))

    def store(self, action, kind, event, outcome=None):
        """Keep the first envelope of this kind, together with the outcome that it reports."""
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,'PENDING')", (action, kind, canonical(event).decode()))
        if outcome:
            self.finish(action, outcome)
        self.db.execute("COMMIT")

    def event(self, action, kind):
        row = self.db.execute("SELECT envelope, status FROM events WHERE action=? AND kind=?", (action, kind)).fetchone()
        return (json.loads(row["envelope"]), row["status"]) if row else (None, None)

    def mark(self, action, kind, status):
        self.db.execute("UPDATE events SET status=? WHERE action=? AND kind=?", (status, action, kind))

    def refuse(self, action, kind):
        """The gateway will never record this event. An accepted change without its record stays visible as such."""
        self.db.execute("BEGIN IMMEDIATE")
        self.mark(action, kind, "REFUSED")
        if kind == "API_ACCEPTED":
            self.db.execute("UPDATE outcomes SET outcome='ACCEPTED_NOT_RECORDED' WHERE action=?", (action,))
        self.db.execute("COMMIT")

    def pending(self):
        return [tuple(r) for r in self.db.execute("SELECT action, kind FROM events WHERE status='PENDING' ORDER BY rowid")]

    def unverified(self):
        return [r[0] for r in self.db.execute("SELECT action FROM events e WHERE kind='API_ACCEPTED' AND status='RECORDED' AND NOT EXISTS "
                                              "(SELECT 1 FROM events d WHERE d.action=e.action AND d.kind='ACTION_COMPLETED') ORDER BY rowid")]

    def intent(self, action):
        row = self.db.execute("SELECT * FROM intents WHERE action=?", (action,)).fetchone()
        return row and dict({k: json.loads(row[k]) for k in ("before", "after", "result", "version")}, state=row["state"], at=row["at"])

    def attributable(self, action, version, key):
        """Raise when an earlier write settled this action, or got no answer and the object has moved on since."""
        intent = self.intent(action)
        if intent and intent["state"] == "REFUSED":
            raise Refused("API_REFUSED", 409)
        if intent and intent["state"] == "UNKNOWN" or intent and intent["state"] == "SENT" and intent["version"][key] != version[key]:
            raise Unattributed("CHANGE_UNATTRIBUTED")

    def plan(self, action, before, after, result, version, at):
        """Call right before the write. The state stays SENT until the API answers, also across a restart."""
        self.db.execute("INSERT INTO intents VALUES (?,?,?,?,?,'SENT',0,?) ON CONFLICT (action) DO UPDATE SET after=excluded.after, result=excluded.result, "
                        "version=excluded.version, at=excluded.at, doubt=(state='SENT'), state='SENT'",
                        (action, *(json.dumps(x, sort_keys=True) for x in (before, after, result, version)), at))

    def failed(self, action, error):
        """Keep what a failed write means. An earlier write without an answer may still have landed."""
        if final(error):
            log("API_REFUSED", {"action_id": action, "status": error.status})
            self.db.execute("UPDATE intents SET state=CASE doubt WHEN 1 THEN 'UNKNOWN' ELSE 'REFUSED' END WHERE action=?", (action,))
            self.attributable(action, None, None)  # raises: this decision is over
        elif rejected(error):
            self.db.execute("UPDATE intents SET state=CASE doubt WHEN 1 THEN 'SENT' ELSE 'REJECTED' END WHERE action=?", (action,))

    def applied(self, action, at):
        self.db.execute("UPDATE intents SET state='DONE', at=? WHERE action=?", (at, action))

    def last_change(self, action):
        """When a change by another action was made, or may have been made."""
        return self.db.execute("SELECT max(at) FROM intents WHERE state NOT IN ('REJECTED', 'REFUSED') AND action<>?", (action,)).fetchone()[0]


class Enforcer:
    def __init__(self, client, actuator, target, journal, api, claim, clock=time.time):
        self.client, self.actuator, self.target, self.journal, self.api, self.clock = client, actuator, target, journal, api, clock
        self.claim_path = "/api/v1/namespaces/{}/configmaps/{}".format(*claim.split("/"))
        self.seen = {}  # last postcondition observed in time, per action

    def holds(self, take=False):
        """Does this process hold the claim? Writes only when asked to take a scope that it never held and nobody holds."""
        doc = self.api.request("GET", self.claim_path)
        holder = (doc.get("data") or {}).get("owner")
        if holder and holder != self.journal.owner:
            raise OtherExecutor("SCOPE_CLAIMED_BY_ANOTHER_ENFORCER")
        if not holder:
            if self.journal.claimed:
                raise OtherExecutor("CLAIM_CLEARED")
            if not take:
                return False
            doc["data"] = dict(doc.get("data") or {}, owner=self.journal.owner)
            self.api.request("PUT", self.claim_path, doc)  # carries resourceVersion: of two claimants one gets 409
        self.journal.set_claimed()
        return True

    def publish(self, action, kind):
        """True once recorded, False when finally refused. An unknown outcome raises and the same envelope is resent."""
        event, status = self.journal.event(action, kind)
        if status == "PENDING":
            try:
                self.client.publish(event)
                status = "RECORDED"
            except Exception as error:
                if not permanent(error):
                    raise
                self.journal.refuse(action, kind)
                log("EVENT_REFUSED", {"action_id": action, "event_type": kind})
                return False
            self.journal.mark(action, kind, status)
        return status == "RECORDED"

    def poll(self):
        try:
            if self.holds():
                for action, kind in self.journal.pending():
                    self.publish(action, kind)
                for action in self.journal.unverified():
                    self.verify(action)
            self.decisions()
        finally:
            if self.holds():  # asked again: the round above may have lasted, or ended because the claim is gone
                self.actuator.tick()

    def decisions(self):
        mine = [e for e in (r["envelope"] for r in self.client.records()) if e.get("trial_id") == self.client.trial]
        detections = {e["event_id"]: e for e in mine if e["event_type"] == "DETECTED"}
        decided = {e["decision_id"]: e for e in mine if e["event_type"] == "DECISION"}
        acted = {e["action_id"] for e in mine if e["event_type"] in {"HEAL_STARTED", "API_ACCEPTED", "ACTION_COMPLETED"}}
        for decision in mine:
            proposal = decision["payload"].get("proposal") if decision["event_type"] == "DECISION" else None
            if not proposal or proposal["action_type"] not in self.actuator.ACTIONS:
                continue
            action = "act_" + decision["decision_id"][4:]  # one action per decision, also after a restart
            if self.journal.outcome(action):
                continue
            try:
                if action in acted and self.journal.event(action, "HEAL_STARTED")[0] is None:
                    raise Refused("STATE_LOST", 409)
                self.act(decision, detections, action, decided.get(decision["payload"]["fallback_of"]))
            except Refused as error:
                log("REFUSED", {"decision_id": decision["decision_id"], "reason": error.reason})
                if self.journal.event(action, "HEAL_STARTED")[1] == "RECORDED":
                    self.complete(action, "FAILED", {"name": "change_applied", "checked": False, "satisfied": False, "observed": None}, error.reason, error.reason)
                else:
                    self.journal.finish(action, error.reason)
            except Unattributed as error:
                log("RECONCILE", {"action_id": action, "reason": str(error), "intent": self.journal.intent(action)})
                self.journal.finish(action, str(error))

    def complete(self, action, status, postcondition, error=None, outcome=None):
        started = self.journal.event(action, "HEAL_STARTED")[0]
        context = {k: started[k] for k in ("run_id", "trial_id", "group", "method_version", "config_ref", "incident_id") if k in started}
        self.journal.store(action, "ACTION_COMPLETED", self.client.producer.event(context, "ACTION_COMPLETED", {"status": status, "postcondition": postcondition, "error": error}, "o.action",
                           target=started["target"], decision_id=started["decision_id"], action_id=action, causation_id=started["causation_id"]), outcome)
        log("COMPLETED", {"action_id": action, "status": status, "observed": postcondition["observed"], "error": error})
        self.publish(action, "ACTION_COMPLETED")

    def verify(self, action):
        (started, _), (accepted, _) = (self.journal.event(action, kind) for kind in ("HEAL_STARTED", "API_ACCEPTED"))
        kind = started["payload"]["action_type"]
        name = getattr(self.actuator, "POSTCONDITIONS", {}).get(kind)
        if name is None:
            return
        deadline = timestamp(accepted["ts_event"]) + VERIFY_SEC
        if self.clock() <= deadline:
            try:
                satisfied, observed = self.actuator.verify(kind, accepted["payload"])
            except Exception as error:  # unreadable now; asked again until the deadline
                log("VERIFY_UNREADABLE", {"action_id": action, "error": type(error).__name__})
                return
            if self.clock() <= deadline:  # an answer that arrived late does not count
                self.seen[action] = observed
                if satisfied:
                    self.complete(action, "SUCCESS", {"name": name, "checked": True, "satisfied": True, "observed": observed})
                return
        self.complete(action, "TIMEOUT", {"name": name, "checked": action in self.seen, "satisfied": False, "observed": self.seen.get(action)})

    def act(self, decision, detections, action, prior=None):
        """Carry out one recorded decision. prior is the model's failed decision when the rules decided as its fallback."""
        full = self.client.context()
        context = {k: full[k] for k in ("run_id", "trial_id", "group")}
        inputs = decision["payload"]["inputs"]
        detection = detections.get(inputs[0]["event_id"]) if len(inputs) == 1 else None
        if detection is None or validate(detection, "O", "detector") or decision.get("causation_id") != detection["event_id"] or decision["target"] != detection["target"]:
            raise Refused("SOURCE_EVIDENCE", 409)
        target = detection["target"]
        if {k: target[k] for k in ("namespace", "service")} != self.target:
            raise Refused("ACTION_TARGET", 409)
        ids = {"target": target, "decision_id": decision["decision_id"], "action_id": action, "causation_id": decision["event_id"]}

        def execute(proposal):
            kind = proposal["action_type"]
            if proposal["params"] != self.actuator.expected(kind, target):
                raise Refused("PROPOSAL_PARAMS", 409)
            self.holds(take=True)
            if self.journal.event(action, "HEAL_STARTED")[0] is None:
                self.journal.store(action, "HEAL_STARTED", self.client.producer.event(full, "HEAL_STARTED", {
                    "action_type": kind, "params": proposal["params"], "attempt_no": 1, "retry_of": None, "initiator": "AUTO"}, "o.action", **ids))
            if not self.publish(action, "HEAL_STARTED"):
                raise Refused("EVENT_REFUSED", 409)
            result = self.actuator.apply(kind, action, decision["decision_id"], target, timestamp(detection["ts_event"]), self.journal)
            log("APPLIED", dict(result, action_id=action, action_type=kind))
            intent = self.journal.intent(action)
            answered = {"ts_event": stamp(intent["at"])} if intent and intent["state"] == "DONE" else {}  # else the time of recognition
            self.journal.store(action, "API_ACCEPTED", self.client.producer.event(full, "API_ACCEPTED", dict(result, api=self.actuator.API, response_ref=self.actuator.ref), "o.action", **ids, **answered), "ACCEPTED")
            self.publish(action, "API_ACCEPTED")
        # The gateway ties source_component to the writer's own key, and ModeGate admits each source in its group only.
        source = decision["source_component"] if decision["source_component"] == "decision_llm" else "decision_rules"
        ModeGate.dispatch(context, decision, source, "AUTO", executor=execute, fallback_decision=prior)


def run(description, read_config, build):
    """Entry point shared by the actuator modules: build(api, config) returns the actuator."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    config = read_config(Path(args.config).read_text())
    client = Client.from_env("executor")
    if client is None:
        parser.error("ZD_EVENT_URL is required")
    if not os.getenv("ZD_ENFORCER_STATE_FILE"):
        parser.error("ZD_ENFORCER_STATE_FILE must name a file on a volume that survives restarts")
    try:
        journal = ActionJournal(os.environ["ZD_ENFORCER_STATE_FILE"])
    except sqlite3.OperationalError as error:
        parser.error(f"state file unavailable, probably held by another enforcer: {error}")
    api = InCluster()
    enforcer = Enforcer(client, build(api, config), config["target"], journal, api, config["claim"])
    ready = False
    while True:
        try:
            enforcer.poll()
            if not ready:
                ready = True
                log("READY", {"actions": sorted(enforcer.actuator.ACTIONS)})
        except Exception as error:  # keep ticking whatever one round did
            logger.error("Tick failed: %s %s", type(error).__name__, getattr(error, "status", None) or getattr(error, "reason", None) or error)
        time.sleep(0.5)
