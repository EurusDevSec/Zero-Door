"""ZER-43 offline HTTP-load reconciler/collector (prepared checker, not yet run against a lab).

This module is PURE and OFFLINE: it imports nothing beyond the standard library, opens no sockets and reads no
files. The future bounded lab run collects the raw inputs (Traefik access log, Traefik service metrics via a
Prometheus query_range, the independent business probe samples, and the executor's plane-F summary); this
reconciler turns those raw inputs into an effect assessment that an independent reviewer can recompute.

Contract it keeps, from the ZER-43 package and the reused measurement contract (agent-orchestrator/measurement):

  * Effect is decided from the independent business probe plus Traefik raw samples over the same
    baseline / load / recovery windows. It is NEVER taken from the executor result status: a SUCCESS there
    describes request execution only. The executor summary is used for request attribution alone.
  * Missing / contradictory evidence stays MISSING with a reason and keeps the verdict UNKNOWN_EFFECT. A missing
    or NaN metric sample is never coerced to zero. A counter reset is UNKNOWN, not a negative delta.
  * Only the exact expected backend (service label from the manifest) and the executor's own correlation prefix
    are attributed to this command; a prefix seen on another backend is misrouting, not this load.
  * Thresholds and the minimum coverage are inputs, fixed before the load; this module never chooses them from
    the observed values. CONFIRMED_NO_EFFECT needs full coverage across all three windows and a return to
    baseline; without that it is UNKNOWN_EFFECT, never a silent pass.

All timestamps are epoch seconds in UTC (the collector normalizes Traefik's StartUTC to this single timezone).
"""

import math
import re

# Effect labels reused from the measurement contract (agent-orchestrator/measurement/metrics.py).
CONFIRMED = "CONFIRMED"
CONFIRMED_NO_EFFECT = "CONFIRMED_NO_EFFECT"
UNKNOWN_EFFECT = "UNKNOWN_EFFECT"

WINDOWS = ("baseline", "load", "recovery")


def _is_number(value):
    """True only for a finite real number. Rejects bool, None, NaN and infinities (never a silent zero)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return value == value and value not in (float("inf"), float("-inf"))


def _in_window(ts, window):
    return _is_number(ts) and window["start"] <= ts < window["end"]


def _user_agent(line):
    for key in ("request_User-Agent", "RequestUserAgent", "request_user_agent"):
        if key in line:
            return line[key]
    return None


def correlation_matches(ua, prefix):
    """Match the executor's ASCII prefix and positive canonical sequence, never another traffic source."""
    return (isinstance(prefix, str) and re.fullmatch(r"[0-9a-f]{12}", prefix) is not None and
            isinstance(ua, str) and re.fullmatch(r"zd-l7/" + prefix + r"-[1-9][0-9]*", ua) is not None)


def counter_delta(samples):
    """A counter needs finite, nonnegative values at strictly increasing finite timestamps."""
    if not isinstance(samples, (list, tuple)) or len(samples) < 2:
        return ("MISSING", None)
    previous_ts = None
    values = []
    for pair in samples:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return ("MISSING", None)
        ts, value = pair
        if not _is_number(ts) or not _is_number(value) or value < 0:
            return ("MISSING", None)
        if previous_ts is not None and ts <= previous_ts:
            return ("INVALID", None)
        previous_ts = ts
        values.append(value)
    if any(later < earlier for earlier, later in zip(values, values[1:])):
        return ("RESET", None)
    return ("OK", values[-1] - values[0])


def _coverage(samples, window, cadence_s):
    """Count distinct cadence slots; duplicate or clustered records cannot replace missing time."""
    expected = math.ceil((window["end"] - window["start"]) / cadence_s)
    slots = {int((s["ts"] - window["start"]) // cadence_s)
             for s in samples if _in_window(s.get("ts"), window)}
    return min(1.0, len(slots) / expected)


def _probe_summary(samples, window):
    """Malformed samples stay UNKNOWN; a failed probe may omit latency, a successful one may not."""
    in_window = [s for s in samples if _in_window(s.get("ts"), window)]
    invalid = (len({s["ts"] for s in in_window}) != len(in_window) or any(
        type(s.get("error")) is not bool or
        (not s.get("error") and (not _is_number(s.get("latency_ms")) or s["latency_ms"] < 0)) or
        (s.get("latency_ms") is not None and
         (not _is_number(s["latency_ms"]) or s["latency_ms"] < 0)) for s in in_window))
    latencies = [s["latency_ms"] for s in in_window if not s.get("error") and _is_number(s.get("latency_ms"))]
    total = len(in_window)
    return (sum(latencies) / len(latencies) if latencies else None,
            sum(s.get("error") is True for s in in_window) / total if total else None, total, invalid)


def attribute(executor, access_log, expected_backend, load_window):
    """Count unique, valid attempt IDs. Preserve missing ingress counts without inventing network drops."""
    prefix = (executor or {}).get("correlationPrefix")
    sent = (executor or {}).get("attempts")
    result = {"sent": sent, "prefix": prefix, "expected_backend": expected_backend}
    if not isinstance(prefix, str) or re.fullmatch(r"[0-9a-f]{12}", prefix) is None:
        return dict(result, status="MISSING", reason="NO_CORRELATION_PREFIX")
    if type(sent) is not int or not 1 <= sent <= 60000:
        return dict(result, status="MISSING", reason="NO_EXECUTOR_ATTEMPTS")
    if access_log is None:
        return dict(result, status="MISSING", reason="INGRESS_LOG_MISSING")
    seen, on_backend, misrouted = set(), [], []
    for line in access_log:
        ua = _user_agent(line)
        if not isinstance(ua, str) or not ua.startswith("zd-l7/" + prefix + "-"):
            continue
        if not correlation_matches(ua, prefix) or not _is_number(line.get("ts")):
            return dict(result, status="INVALID", reason="CORRELATION_RECORD_INVALID")
        seq = ua[len("zd-l7/" + prefix + "-"):]
        if len(seq) > 5 or int(seq) > sent or seq in seen:
            return dict(result, status="INVALID", reason="ATTEMPT_SEQUENCE_CONTRADICTION")
        seen.add(seq)
        if not _in_window(line["ts"], load_window):
            return dict(result, status="INVALID", reason="ATTEMPT_OUTSIDE_LOAD_WINDOW")
        if type(line.get("DownstreamStatus")) is not int or not 100 <= line["DownstreamStatus"] <= 599:
            return dict(result, status="INVALID", reason="INGRESS_STATUS_INVALID")
        (on_backend if line.get("ServiceName") == expected_backend else misrouted).append(line)
    result.update(matched_ingress=len(on_backend), misrouted=len(misrouted))
    statuses = {}
    for line in on_backend:
        key = str(line["DownstreamStatus"])
        statuses[key] = statuses.get(key, 0) + 1
    result["status_counts"] = statuses
    if misrouted:
        return dict(result, status="MISROUTED", reason="PREFIX_ON_OTHER_BACKEND")
    # This is a missing-log count, not proof that the network dropped these requests.
    result.update(unobserved=sent - len(on_backend), dropped=sent - len(on_backend), status="OK")
    return result


def reconcile(*, executor, windows, thresholds, expected_backend, access_log=None, probe=None,
              metrics=None, probe_cadence_s=None):
    """Produce the ZER-43 effect assessment from raw offline inputs.

    Required keys: windows has baseline/load/recovery each {start, end}; thresholds has latency_ms, error_rate and
    min_coverage, all fixed before the load. Each metrics[window] must include service, metric
    (traefik_service_requests_total) and samples [(ts, counter), ...], retaining backend identity.
    Returns a dict with `attribution`, `metric_delta` (per window),
    `probe` (per window) and `effect` + `reasons`. The effect is one of the reused measurement-contract labels.
    """
    reasons = []
    previous_end = None
    if not isinstance(windows, dict) or not isinstance(thresholds, dict):
        return {"effect": UNKNOWN_EFFECT, "reasons": ["CONFIG_INVALID"]}
    for w in WINDOWS:
        window = windows.get(w)
        if (not isinstance(window, dict) or not _is_number(window.get("start")) or
                not _is_number(window.get("end")) or window["end"] <= window["start"] or
                (previous_end is not None and window["start"] < previous_end)):
            return {"effect": UNKNOWN_EFFECT, "reasons": ["WINDOW_INVALID:" + w]}
        previous_end = window["end"]
    for key in ("latency_ms", "error_rate", "min_coverage"):
        value = thresholds.get(key)
        if not _is_number(value) or value <= 0 or (key != "latency_ms" and value > 1):
            return {"effect": UNKNOWN_EFFECT, "reasons": ["THRESHOLD_MISSING:" + key]}
    if not _is_number(probe_cadence_s) or probe_cadence_s <= 0:
        return {"effect": UNKNOWN_EFFECT, "reasons": ["PROBE_CADENCE_INVALID"]}
    if expected_backend != "target-app-frontend-80@kubernetes":
        return {"effect": UNKNOWN_EFFECT, "reasons": ["BACKEND_INVALID"]}
    if executor is not None and not isinstance(executor, dict):
        return {"effect": UNKNOWN_EFFECT, "reasons": ["EXECUTOR_INVALID"]}
    if access_log is not None and (not isinstance(access_log, list) or any(not isinstance(s, dict) for s in access_log)):
        return {"effect": UNKNOWN_EFFECT, "reasons": ["INGRESS_LOG_INVALID"]}
    if probe is not None and (not isinstance(probe, list) or any(not isinstance(s, dict) or not _is_number(s.get("ts")) for s in probe)):
        return {"effect": UNKNOWN_EFFECT, "reasons": ["PROBE_RECORD_INVALID"]}
    if metrics is not None and not isinstance(metrics, dict):
        return {"effect": UNKNOWN_EFFECT, "reasons": ["METRIC_RECORD_INVALID"]}

    attribution = attribute(executor, access_log, expected_backend, windows["load"])

    metric_delta = {}
    metrics = metrics or {}
    for w in WINDOWS:
        entry = metrics.get(w)
        series = entry.get("samples") if isinstance(entry, dict) else None
        if (not isinstance(entry, dict) or entry.get("service") != expected_backend or
                entry.get("metric") != "traefik_service_requests_total"):
            metric_delta[w] = {"status": "MISSING", "reason": "BACKEND_COUNTER_IDENTITY_MISSING"}
        elif series is None:
            metric_delta[w] = {"status": "MISSING", "reason": "SERIES_ABSENT"}
        else:
            status, value = counter_delta(series)
            if status == "OK":
                window = windows[w]
                if any(not window["start"] <= ts <= window["end"] for ts, _ in series):
                    status, value = "INVALID", None
                elif (series[-1][0] - series[0][0]) / (window["end"] - window["start"]) < thresholds["min_coverage"]:
                    status, value = "MISSING", None
            metric_delta[w] = {"status": status, "delta": value}

    probe = probe or []
    probe_view = {}
    for w in WINDOWS:
        latency, error_rate, total, invalid = _probe_summary(probe, windows[w])
        probe_view[w] = {"mean_latency_ms": latency, "error_rate": error_rate, "samples": total,
                         "coverage": _coverage(probe, windows[w], probe_cadence_s), "invalid": invalid}

    # ---- Effect decision (never from executor status) ----
    if attribution["status"] != "OK":
        reasons.append("ATTRIBUTION_" + attribution["status"] + ":" + attribution.get("reason", ""))
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    # The load must actually have reached the monitored backend.
    if attribution.get("matched_ingress", 0) <= 0:
        reasons.append("NO_INGRESS_TRAFFIC_ON_BACKEND")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    for w in WINDOWS:
        if metric_delta[w]["status"] != "OK":
            reasons.append("METRIC_" + metric_delta[w]["status"] + ":" + w)
        if probe_view[w]["invalid"]:
            reasons.append("PROBE_RECORD_INVALID:" + w)
    if reasons:
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    if metric_delta["load"]["delta"] <= 0:
        reasons.append("METRIC_LOG_CONTRADICTION")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    base, load = probe_view["baseline"], probe_view["load"]
    min_cov = thresholds["min_coverage"]
    if base["coverage"] < min_cov or load["coverage"] < min_cov:
        reasons.append("PROBE_GAP")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    present, crossed, cross_reasons = _compare(base, load, thresholds)
    reasons.extend(cross_reasons)
    if not present:
        reasons.append("PROBE_METRIC_MISSING")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)
    if crossed:
        return _result(attribution, metric_delta, probe_view, CONFIRMED, reasons)

    if any(not _is_number(probe_view[w]["mean_latency_ms"]) for w in WINDOWS):
        reasons.append("NO_EFFECT_LATENCY_MISSING")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)

    # No crossing: a verified NO_EFFECT needs full coverage AND a recovery window back at baseline.
    recovery = probe_view["recovery"]
    if recovery["coverage"] < min_cov:
        reasons.append("RECOVERY_COVERAGE_MISSING")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)
    rec_present, rec_crossed, _ = _compare(base, recovery, thresholds)
    if not rec_present:
        reasons.append("RECOVERY_COVERAGE_MISSING")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)
    if rec_crossed:
        reasons.append("NOT_RECOVERED")
        return _result(attribution, metric_delta, probe_view, UNKNOWN_EFFECT, reasons)
    reasons.append("FULL_COVERAGE_NO_CROSSING_RECOVERED")
    return _result(attribution, metric_delta, probe_view, CONFIRMED_NO_EFFECT, reasons)


def _compare(base, other, thresholds):
    """Independent latency and error-rate comparison of one window against baseline. `present` is True when at
    least one signal is defined in both windows (an all-error window still has a defined error rate even though
    its latency is undefined); `crossed` is True when any defined signal rises by at least its threshold."""
    present, crossed, reasons = False, False, []
    if _is_number(base["mean_latency_ms"]) and _is_number(other["mean_latency_ms"]):
        present = True
        rise = other["mean_latency_ms"] - base["mean_latency_ms"]
        reasons.append("LATENCY_RISE_MS:%.3f" % rise)
        if rise >= thresholds["latency_ms"]:
            crossed = True
    if _is_number(base["error_rate"]) and _is_number(other["error_rate"]):
        present = True
        rise = other["error_rate"] - base["error_rate"]
        reasons.append("ERROR_RISE:%.3f" % rise)
        if rise >= thresholds["error_rate"]:
            crossed = True
    return present, crossed, reasons


def _result(attribution, metric_delta, probe_view, effect, reasons):
    return {"attribution": attribution, "metric_delta": metric_delta, "probe": probe_view,
            "effect": effect, "reasons": reasons,
            "scope": "OFFLINE reconciliation of provided raw inputs; not runtime evidence until a lab run supplies them"}
