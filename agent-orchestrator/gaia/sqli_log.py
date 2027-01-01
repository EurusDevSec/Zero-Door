"""Gaia detection of SQL injection attempts, per source address, from the ingress access log.

Off unless ZD_SQLI_LOG_CONFIG names a config file. Only requests that the ingress routed to the configured service are
read, and only their query string, decoded once. The rule looks for a quoted value that is followed by a condition, or
for UNION SELECT. It does not see request bodies, double encoding or blind variants without those forms, and it reports
an attempt, not a disclosure: the log does not say what the service answered with. Requests that the ingress already
answered 403 are not attempts that got through, so a contained source goes quiet.
"""
from datetime import datetime
import ipaddress
import json
import re
import time
from urllib.parse import unquote_plus

from event_pipeline.contract import new_id
from gaia.ingress_log import IngressLogObserver

RULE_VERSION = "gaia-sqli-log/1"
DENY_ROUTER = "zd-deny@file"  # the block of hephaestus/http_containment.py; Traefik logs no service for a request it stopped there
MAX_SOURCES = 1024  # remembered at once; a wider spread of addresses is dropped and counted, never stored without bound
SQLI = re.compile(r"""\bunion\s+(?:all\s+)?select\b|['"]\s*\)*\s*(?:or|and)\s+\(*\s*[\w.'"]+\s*(?:=|<|>|\blike\b|\bin\b|\bis\b)""", re.IGNORECASE)


def read_config(raw):
    config = json.loads(raw)
    if (type(config) is not dict or set(config) != {"namespace", "pod", "target", "traefik_service", "repeat_sec"}
            or type(config["target"]) is not dict or set(config["target"]) != {"namespace", "service"}
            or any(not re.fullmatch(r"[a-z0-9-]{1,63}", str(x)) for x in (config["namespace"], config["pod"], *config["target"].values()))
            or not re.fullmatch(r"[a-z0-9@-]{1,128}", str(config["traefik_service"]))
            or type(config["repeat_sec"]) is not int or not 10 <= config["repeat_sec"] <= 600):
        raise ValueError("SQLI_LOG_CONFIG")
    return config


def parse(line):
    """(source address, Traefik service, decoded query, blocked, time) of one access log line, or None when it is not of use."""
    try:
        row = json.loads(line)
        source, status, path = row["ClientHost"], row["DownstreamStatus"], row["RequestPath"]
        blocked = status == 403 and row.get("RouterName") == DENY_ROUTER
        service = None if blocked else row["ServiceName"]
        if type(status) is not int or type(path) is not str or str(ipaddress.ip_address(source)) != source:
            return None
        return source, service, unquote_plus(path.partition("?")[2]), blocked, row.get("StartUTC")
    except (ValueError, KeyError, TypeError):
        return None


def stamp(text, default):
    """Seconds of a Traefik timestamp, which has up to nine decimals."""
    try:
        return datetime.fromisoformat(re.sub(r"(\.\d{1,6})\d*", r"\1", text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return default


class SqliLogObserver(IngressLogObserver):
    def __init__(self, client, api, config, clock=time.time, blocked=None):
        super().__init__(client, api, config, clock)
        self.attempts, self.reported, self.dropped = {}, {}, 0  # source -> attempts not reported yet; source -> when it was last reported
        self.blocked = blocked or (lambda source, at: None)  # told about every 403 at the ingress; the dashboard shows it

    def observe(self, line):
        row = parse(line)
        if not row:
            return
        source, service, query, blocked, at = row
        if blocked:
            self.blocked(source, stamp(at, self.clock()))
        elif service == self.config["traefik_service"] and SQLI.search(query):
            with self.lock:
                if self.clock() - self.reported.get(source, float("-inf")) < self.config["repeat_sec"]:
                    return  # the block is on its way; this belongs to the report that was already made
                if source not in self.attempts and len(self.attempts) >= MAX_SOURCES:
                    self.dropped += 1
                else:
                    self.attempts[source] = self.attempts.get(source, 0) + 1

    def found(self):
        now = self.clock()
        with self.lock:
            self.reported = {s: at for s, at in self.reported.items() if now - at < self.config["repeat_sec"]}
            due = dict(self.attempts)
        if not due:
            return []
        context, c = self.client.context(), self.config  # raises before anything is forgotten, so the next tick tries again
        events = [self.client.producer.event(context, "DETECTED", {
            "rule_id": "SUSPICIOUS_LOG", "rule_version": RULE_VERSION, "signature": "SQLI/" + source,
            "metric": "ingress_sqli_requests", "value": count, "threshold": 0, "severity": "CRITICAL",
            "description": f"{source} sent {count} request(s) with an SQL injection pattern to {c['target']['service']} through the ingress"},
            "o.alert", target=dict(c["target"], flow=None, source_ip=source), alert_id=new_id("alt")) for source, count in sorted(due.items())]
        with self.lock:
            self.reported.update(dict.fromkeys(due, now))
            self.attempts = {s: n for s, n in self.attempts.items() if s not in due}
        return events
