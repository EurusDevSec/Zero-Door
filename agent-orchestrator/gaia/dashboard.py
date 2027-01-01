"""Gaia's live view of both sides: what Nemesis and the Chaos Worker did, and what Gaia, Hephaestus and the enforcers did.

Off unless ZD_GAIA_DASHBOARD_CONFIG names a config file. Read only: it has the reader key of the event store and consumes
two Kafka topics without a consumer group, so it changes nothing for anybody else.

The attack side is for the person who watches. Detection must never learn it: no rule in Gaia reads this feed, it does not
start together with Gaia's model diagnosis, and it refuses the attack topics in a formal trial. Commands are shown as
they are on the topic; their signature is checked by the Chaos Worker, not here.
"""
import base64
from datetime import datetime
import json
import logging
import re
import threading

from event_pipeline.formal_capture import METHOD

logger = logging.getLogger("gaia-dashboard")
MAX_ROWS = 20000
ATTACK, DEFENCE = "ATTACK", "DEFENCE"
TOPIC = re.compile(r"[A-Za-z0-9._-]{1,200}")


def read_config(raw):
    config = json.loads(raw)
    if type(config) is not dict or set(config) != {"kafka", "commands_topic", "results_topic"}:
        raise ValueError("DASHBOARD_CONFIG")
    if (type(config["kafka"]) is not str or not re.fullmatch(r"[a-z0-9.-]{1,253}:\d{1,5}", config["kafka"])
            or any(type(config[k]) is not str or not TOPIC.fullmatch(config[k]) for k in ("commands_topic", "results_topic"))
            or config["commands_topic"] == config["results_topic"]):
        raise ValueError("DASHBOARD_CONFIG")
    return config


def seconds(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


class Feed:
    """Rows in the order they became known. Each keeps its own time, by which the page sorts."""
    def __init__(self):
        self.rows, self.lock, self.full = [], threading.Lock(), False

    def add(self, side, actor, kind, ref, text, at):
        with self.lock:
            if len(self.rows) >= MAX_ROWS:
                self.full = True  # said on the page; never a silent gap
                return
            self.rows.append({"no": len(self.rows), "side": side, "actor": actor, "kind": kind, "ref": ref, "text": text, "at": at})

    def after(self, number):
        with self.lock:
            return {"rows": self.rows[number:number + 500], "full": self.full}


ATTACKS = {"SQLI": "SQL injection", "HTTP_FLOOD": "dồn yêu cầu HTTP", "CPU_STRESS": "chiếm CPU", "MEMORY_STRESS": "chiếm bộ nhớ", "POD_KILL": "xóa pod"}
RULES = {"HIGH_CPU": "CPU cao", "LOW_CPU": "CPU đã thấp trở lại", "HIGH_MEMORY": "bộ nhớ cao", "HIGH_ERROR_RATE": "tỷ lệ lỗi cao", "HIGH_LATENCY": "phản hồi chậm"}


def attack_text(kind, template):
    if kind == "SQLI" and str(template).startswith("benign-"):
        return "xem hàng bình thường"
    return ATTACKS.get(kind, str(kind))


def command_row(command, sent_at):
    params = command["parameters"]
    template = (params.get("customParams") or {}).get("template")
    kind = "BENIGN_COMMAND" if str(template).startswith("benign-") else "COMMAND"  # the page counts only attacks
    return ATTACK, "Nemesis", kind, command["commandId"], "Ra lệnh " + attack_text(command["attackType"], template) + f" vào {command['target']['service']}", sent_at or seconds(command["timestamp"])


def result_rows(result):
    """One row for each request of an SQL injection command, one row for anything else."""
    sends = ((result.get("details") or {}).get("sqli") or {}).get("sends") or []
    for send in sends:
        rows = send.get("restrictedRows", 0)
        text = "bị chặn" if send.get("status") == 403 else f"lấy được {rows} dòng dữ liệu hạn chế" if rows > 0 else "không có dữ liệu hạn chế"
        yield ATTACK, "Chaos Worker", "RESULT", send["requestId"], f"HTTP {send.get('status')}: {text}", seconds(send["observedAt"])
    if not sends:
        yield ATTACK, "Chaos Worker", "RESULT", result["commandId"], f"{attack_text(result.get('attackType'), None)}: {result.get('status')}", seconds(result["timestamp"])


def plan_text(proposal):
    if not proposal:
        return "không làm gì"
    kind, p = proposal["action_type"], proposal.get("params") or {}
    return {"BLOCK_IP": "chặn " + ", ".join(p.get("sources") or ["nguồn tấn công"]), "SCALE_UP": f"tăng lên {p.get('replicas', '?')} bản",
            "SCALE_DOWN": f"giảm còn {p.get('replicas', '?')} bản", "ROLLBACK": "quay về bản " + str(p.get("revision", "trước"))}.get(kind, kind)


def event_row(event):
    """The defence side, from the event store. None for events that are not a step of the defence."""
    kind, p, target = event["event_type"], event["payload"], event.get("target") or {}
    where = target.get("service") or ""
    if kind == "DETECTED":
        family = p["signature"].partition("/")[0]
        text = {"SQLI": "SQL injection", "HTTP_FLOOD": "quá nhiều yêu cầu"}.get(family)
        text = f"{text} từ {target['source_ip']} vào {where}" if text and target.get("source_ip") else f"{RULES.get(p['rule_id'], p['rule_id'])} ở {where}"
        row = "Gaia", "Phát hiện " + text, event["event_id"]
    elif kind == "DECISION" and p["stage"] == "PROPOSAL":
        row = "Hephaestus", "Quyết định " + plan_text(p["proposal"]), event["decision_id"]
    elif kind == "API_ACCEPTED":
        row = "Hephaestus", "Kubernetes đã nhận thay đổi", event["action_id"]
    elif kind == "ACTION_COMPLETED":
        row = "Hephaestus", "Đã xác minh kết quả" if p["status"] == "SUCCESS" else f"Chưa đạt: {p['status']}", event["action_id"]
    else:
        return None
    return DEFENCE, row[0], kind, row[2], row[1], seconds(event["ts_event"])


class Dashboard:
    def __init__(self, client, config, consumer=None):
        self.client, self.config, self.open_topics = client, config, consumer or self._consumer
        self.feed, self.stop, self.threads = Feed(), threading.Event(), []
        self.state = {"defence": "CONNECTING", "attack": "CONNECTING"}
        self.cursor, self.commands, self.early, self.offsets = 0, set(), {}, {}

    def start(self):
        for name, step in (("defence", self.defence), ("attack", self.attack)):
            thread = threading.Thread(target=self.loop, args=(name, step), daemon=True)
            self.threads.append(thread)
            thread.start()

    def close(self):
        self.stop.set()

    def loop(self, name, step):
        """A source that fails is shown as down and opened again. It never stops Gaia."""
        while not self.stop.is_set():
            try:
                step()
                if self.state[name] == "REFUSED":
                    return
            except Exception as error:
                if self.state[name] != "DOWN":
                    logger.error("Dashboard %s feed down: %s", name, type(error).__name__)
                self.state[name] = "DOWN"
            self.stop.wait(1)

    def blocked(self, source, at):
        self.feed.add(DEFENCE, "Cổng vào", "INGRESS_403", source, f"Yêu cầu từ {source} bị trả HTTP 403", at)

    def defence(self):
        while not self.stop.is_set():
            page = self.client.request(f"/events?run_id={self.client.run}&after={self.cursor}&limit=500")
            for record in page["records"]:
                try:
                    event = record["envelope"]
                    row = event_row(event) if event.get("trial_id") == self.client.trial else None
                except (KeyError, TypeError, ValueError, AttributeError) as error:
                    logger.warning("Dashboard skipped one event: %s", type(error).__name__)
                    continue
                if row:
                    self.feed.add(*row)
            self.cursor, self.state["defence"] = max(self.cursor, page["next"]), "OPEN"
            if len(page["records"]) < 500:
                self.stop.wait(0.5)

    def _consumer(self):
        from kafka import KafkaConsumer, TopicPartition
        topics = (self.config["commands_topic"], self.config["results_topic"])
        consumer = KafkaConsumer(bootstrap_servers=self.config["kafka"], group_id=None, enable_auto_commit=False, auto_offset_reset="earliest")
        parts = [TopicPartition(t, p) for t in topics for p in sorted(consumer.partitions_for_topic(t) or ())]
        if {p.topic for p in parts} != set(topics):
            consumer.close()
            raise LookupError("TOPICS_MISSING")
        consumer.assign(parts)
        consumer.seek_to_beginning()
        return consumer

    def attack(self):
        if self.client.context()["method_version"] == METHOD:
            self.state["attack"] = "REFUSED"
            return
        consumer = self.open_topics()
        try:
            self.state["attack"] = "OPEN"
            while not self.stop.is_set():
                for part, records in consumer.poll(timeout_ms=200).items():
                    for record in records:
                        if record.offset <= self.offsets.get(part, -1):
                            continue  # a consumer that was opened again reads from the start
                        self.offsets[part] = record.offset
                        self.take(part.topic == self.config["commands_topic"], record.value, record.timestamp / 1000)
        finally:
            consumer.close()

    def take(self, is_command, raw, sent_at=None):
        """Only commands of this trial, and only results of those commands. A bad message is skipped, not shown."""
        try:
            message = json.loads(raw)
            if is_command:
                command = json.loads(base64.b64decode(message["payload"], validate=True))
                if command["context"]["trial_id"] != self.client.trial or command["commandId"] in self.commands:
                    return
                self.feed.add(*command_row(command, sent_at))
                self.commands.add(command["commandId"])
                for row in self.early.pop(command["commandId"], ()):
                    self.feed.add(*row)
            else:
                rows = list(result_rows(message))
                if message["commandId"] not in self.commands:
                    if len(self.early) < 1000:
                        self.early[message["commandId"]] = rows  # the two topics are not ordered between each other
                    return
                for row in rows:
                    self.feed.add(*row)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            logger.warning("Dashboard skipped one message: %s", type(error).__name__)
