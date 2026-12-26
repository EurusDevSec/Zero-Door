"""Gaia detection of an HTTP flood, per source address, from the ingress access log.

Off unless ZD_HTTP_FLOOD_CONFIG names a config file. The detector counts requests; it is never told when a
command was sent or which address is a customer. Only requests that the ingress routed to the configured service count;
a busy customer above the configured rate is reported like any other source. Requests already answered 403 by the ingress are not counted,
so a contained source goes quiet and is reported again if it still floods after the block has expired.
"""
from collections import Counter, defaultdict, deque
import ipaddress
import json
import logging
import re
import threading
import time

from event_pipeline.client import permanent
from event_pipeline.contract import new_id

logger = logging.getLogger("gaia-http-flood")
RULE_VERSION = "gaia-http-flood/1"
MAX_SOURCES = 1024  # per second; a wider spread of addresses is dropped and counted, never stored without bound
LIMITS = {"window_sec": (2, 60), "min_rate": (1, 1000), "min_active_sec": (1, 60), "repeat_sec": (10, 600)}


def read_config(raw):
    config = json.loads(raw)
    if type(config) is not dict or set(config) != {"namespace", "pod", "target", "traefik_service", *LIMITS}:
        raise ValueError("HTTP_FLOOD_CONFIG")
    if any(type(config[k]) is not int or not low <= config[k] <= high for k, (low, high) in LIMITS.items()):
        raise ValueError("HTTP_FLOOD_LIMITS")
    if config["min_active_sec"] > config["window_sec"] or type(config["target"]) is not dict or set(config["target"]) != {"namespace", "service"} or not re.fullmatch(r"[a-z0-9@-]{1,128}", str(config["traefik_service"])):
        raise ValueError("HTTP_FLOOD_CONFIG")
    return config


class FloodWindow:
    """Requests per source and second. `due` looks only at whole seconds that have already ended."""
    def __init__(self, config):
        self.config, self.seconds, self.reported, self.dropped = config, defaultdict(Counter), {}, 0

    def add(self, source, second):
        bucket = self.seconds[second]
        if source not in bucket and len(bucket) >= MAX_SOURCES:
            self.dropped += 1
            return
        bucket[source] += 1

    def due(self, second):
        c = self.config
        first = second - c["window_sec"]
        for old in [s for s in self.seconds if s < first]:
            del self.seconds[old]
        window = [self.seconds[s] for s in range(first, second) if s in self.seconds]
        total, active = Counter(), Counter()
        for bucket in window:
            total.update(bucket)
            active.update(bucket.keys())
        # A source is reported once, then again only after it went quiet or after repeat_sec.
        for source, at in list(self.reported.items()):
            if total[source] < c["min_rate"] * c["window_sec"] / 2 or second - at >= c["repeat_sec"]:
                del self.reported[source]
        found = [(source, count / c["window_sec"]) for source, count in sorted(total.items())
                 if source not in self.reported and count >= c["min_rate"] * c["window_sec"] and active[source] >= c["min_active_sec"]]
        self.reported.update((source, second) for source, _ in found)
        return found


def parse(line):
    """(source address, Traefik service, blocked) of one access log line, or None when it is not a routed request."""
    try:
        row = json.loads(line)
        source, service, status = row["ClientHost"], row["ServiceName"], row["DownstreamStatus"]
        if type(status) is not int or str(ipaddress.ip_address(source)) != source:
            return None
        return source, service, status == 403
    except (ValueError, KeyError, TypeError):
        return None


class HttpFloodObserver:
    def __init__(self, client, api, config, clock=time.time):
        self.client, self.api, self.config, self.clock = client, api, config, clock
        self.window, self.lock, self.stop = FloodWindow(config), threading.Lock(), threading.Event()
        self.waiting, self.threads = deque(), []
        self.state = {"log": "CONNECTING", "reported": 0, "last_error": None}

    def start(self):
        for target in (self.read_loop, self.publish_loop):
            thread = threading.Thread(target=target, daemon=True)
            self.threads.append(thread)
            thread.start()

    def close(self):
        self.stop.set()
        self.threads and self.threads[1].join(12)  # the reader may sit in a blocking read; it is a daemon

    def read_loop(self):
        while not self.stop.is_set():
            try:
                for line in self.api.follow_log(self.config["namespace"], self.config["pod"], lambda: self.state.update(log="OPEN")):
                    self.observe(line)
                    if self.stop.is_set():
                        return
            except Exception as error:
                if not isinstance(error, TimeoutError):  # a quiet log is not an error
                    self.state.update(last_error=type(error).__name__)
                    logger.error("Ingress log unavailable: %s", error)
            self.state.update(log="CONNECTING")
            self.stop.wait(0.5)

    def observe(self, line):
        row = parse(line)
        if row and row[1] == self.config["traefik_service"] and not row[2]:
            with self.lock:
                self.window.add(row[0], int(self.clock()))

    def publish_loop(self):
        while not self.stop.wait(0.5):
            try:
                self.tick()
            except Exception as error:
                self.state.update(last_error=type(error).__name__)
                logger.error("HTTP flood detection not recorded: %s", type(error).__name__)

    def tick(self):
        with self.lock:
            found = self.window.due(int(self.clock()))
        if found:
            context, c = self.client.context(), self.config
            for source, rate in found:
                self.waiting.append(self.client.producer.event(context, "DETECTED", {
                    "rule_id": "SUSPICIOUS_LOG", "rule_version": RULE_VERSION, "signature": "HTTP_FLOOD/" + source,
                    "metric": "ingress_requests_per_second", "value": round(rate, 2), "threshold": c["min_rate"], "severity": "CRITICAL",
                    "description": f"{source} averaged {rate:.0f} requests/s to {c['target']['service']} at the ingress over {c['window_sec']} s"},
                    "o.alert", target=dict(c["target"], flow=None, source_ip=source), alert_id=new_id("alt")))
        while self.waiting:
            try:
                self.client.publish(self.waiting[0])  # an unknown outcome keeps the same envelope for the next tick
            except Exception as error:
                if permanent(error):
                    self.waiting.popleft()
                raise
            event = self.waiting.popleft()
            self.state["reported"] += 1
            logger.warning("HTTP flood reported: %s", event["payload"]["description"])
