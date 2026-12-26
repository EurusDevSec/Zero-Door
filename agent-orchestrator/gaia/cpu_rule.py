"""What Gaia compares CPU use with: the averaging window and the CPU limit of each service, in cores.

The defaults are the rule used until now. Averaged over 2 minutes, even a service that jumps to its full limit needs about
96 s to pass 80%, so a deployment that must detect within a minute names a shorter window in ZD_CPU_RULE_CONFIG.
"""
import json
import re

LIMITS, OTHER = {"redis-cart": 0.125}, 0.200


class CpuRule:
    def __init__(self, raw=None):
        c = {"window_sec": 120, "limits": LIMITS} if raw is None else json.loads(raw)
        if (type(c) is not dict or set(c) != {"window_sec", "limits"} or type(c["window_sec"]) is not int or not 15 <= c["window_sec"] <= 600
                or type(c["limits"]) is not dict or any(not re.fullmatch(r"[a-z0-9-]{1,63}", k) or type(v) not in (int, float) or not 0.01 <= v <= 16
                                                         for k, v in c["limits"].items())):
            raise ValueError("CPU_RULE_CONFIG")
        window = "2m" if c["window_sec"] == 120 else f"{c['window_sec']}s"
        self.limits = {**LIMITS, **c["limits"]}
        self.query = f'sum(rate(container_cpu_usage_seconds_total{{namespace="target-app", container!=""}}[{window}])) by (pod, container)'

    def limit(self, service):
        return self.limits.get(service, OTHER)
