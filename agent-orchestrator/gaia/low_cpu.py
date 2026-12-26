"""When may Gaia report that a scaled-up service has spare replicas? Off unless ZD_LOW_CPU_CONFIG names a file.

All of these must hold at every poll for sustain_sec: a CPU sample of exactly the configured number of replicas, their
total below half of what one replica may use, requests being served, and at most 1% of them answered 5xx. A missing
sample, a missed poll, one bad poll or a change in the set of pod names starts the period again.

Only pods with samples are seen here, not the pods that exist. A pod that ended keeps a rate for up to two minutes and can
stand in for a new one without samples. Keep the replicas unchanged for the whole period and check their names outside.
"""
import json
import re

FIELDS = {"service", "replicas", "limit_cores", "sustain_sec"}
MAX_SHARE, MAX_FAILED = 50.0, 0.01


def read_config(raw):
    c = json.loads(raw)
    if (type(c) is not dict or set(c) != FIELDS or not re.fullmatch(r"[a-z0-9-]{1,63}", str(c["service"])) or type(c["replicas"]) is not int or not 2 <= c["replicas"] <= 10
            or type(c["limit_cores"]) not in (int, float) or not 0.01 <= c["limit_cores"] <= 16 or type(c["sustain_sec"]) is not int or not 30 <= c["sustain_sec"] <= 1800):
        raise ValueError("LOW_CPU_CONFIG")
    return c


class LowCpu:
    def __init__(self, config, poll_sec):
        self.c, self.max_gap, self.since, self.last, self.pods = config, 2 * poll_sec + 15, None, None, None  # 15 s: three queries may each time out

    def queries(self):
        """Requests per second served by the service, and those answered 5xx."""
        name = f'service=~"target-app-{self.c["service"]}-[^-]+@kubernetes"'
        return tuple(f"sum(rate(traefik_service_requests_total{{{name}{code}}}[2m]))" for code in ("", ', code=~"5.."'))

    def observe(self, cores, served, failed, now):
        """cores: {pod name: CPU}. Returns the share of one replica's limit once the condition has held long enough."""
        share = sum(cores.values()) / self.c["limit_cores"] * 100 if cores else None
        good = share is not None and len(cores) == self.c["replicas"] and share < MAX_SHARE and served is not None and served > 0 and (failed or 0.0) <= MAX_FAILED * served
        if not good or self.last is None or not 0 <= now - self.last <= self.max_gap or self.since is None or set(cores) != self.pods:
            self.since = now if good else None
        self.last, self.pods = now, set(cores)
        return round(share, 2) if good and now - self.since >= self.c["sustain_sec"] else None
