"""Offline ZER-43 tests: monitored HTTP-load route canonicalization parity with the Go validator, and the pure
offline reconciler that decides effect from the independent probe plus Traefik raw — never the executor status.
No service, Kafka, Kubernetes or network access."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent-orchestrator"))
sys.path.insert(0, str(ROOT / "docs/evidence/ZER-43/runtime-prep"))
from nemesis.command_guard import http_route_valid, Refused, HTTP_ROUTE_URL
import http_route_reconciler as rec

CASES = json.loads((ROOT / "tests/fixtures/zer43/http-route-cases.json").read_text())
BACKEND = "target-app-frontend-80@kubernetes"
PREFIX = "a1b2c3d4e5f6"


def samples(window, cadence, latency, error=False):
    """Probe samples ticking at `cadence` across [start, end)."""
    ts, out = window["start"], []
    while ts < window["end"]:
        out.append({"ts": ts, "latency_ms": latency, "error": error})
        ts += cadence
    return out


def ingress(window, prefix=PREFIX, backend=BACKEND, count=3, status=200):
    out = []
    for i in range(count):
        out.append({"ts": window["start"] + i, "ServiceName": backend,
                    "DownstreamStatus": status, "request_User-Agent": "zd-l7/%s-%d" % (prefix, i + 1)})
    return out


WINDOWS = {"baseline": {"start": 0, "end": 60}, "load": {"start": 60, "end": 90}, "recovery": {"start": 90, "end": 210}}
THRESH = {"latency_ms": 100.0, "error_rate": 0.2, "min_coverage": 0.9}
EXECUTOR = {"correlationPrefix": PREFIX, "attempts": 3, "failures": 0}


class RouteParityTests(unittest.TestCase):
    def test_canonicalization_parity_fixture(self):
        self.assertEqual(CASES["canonical"], HTTP_ROUTE_URL)
        for raw in CASES["accept"]:
            with self.subTest(raw=raw):
                self.assertEqual(HTTP_ROUTE_URL, http_route_valid(raw))
        for raw in CASES["reject"]:
            with self.subTest(raw=raw), self.assertRaises(Refused):
                http_route_valid(raw)

    def test_correlation_matches_only_our_neutral_ua(self):
        self.assertTrue(rec.correlation_matches("zd-l7/%s-7" % PREFIX, PREFIX))
        for bad in ["zd-l7/%s-" % PREFIX, "zd-l7/%s-x" % PREFIX, "zd-l7/other-1", "curl/8", "", None]:
            self.assertFalse(rec.correlation_matches(bad, PREFIX))

    def test_counter_delta_ok_missing_reset_never_zero(self):
        self.assertEqual(("OK", 40), rec.counter_delta([(1, 100), (2, 120), (3, 140)]))
        self.assertEqual(("MISSING", None), rec.counter_delta([(1, 100)]))
        self.assertEqual(("MISSING", None), rec.counter_delta([(1, 100), (2, float("nan"))]))
        self.assertEqual(("RESET", None), rec.counter_delta([(1, 100), (2, 5)]))


class ReconcileTests(unittest.TestCase):
    def base(self, **kw):
        args = dict(executor=EXECUTOR, windows=WINDOWS, thresholds=THRESH, expected_backend=BACKEND,
                    access_log=ingress(WINDOWS["load"]), probe_cadence_s=10,
                    metrics={w: {"service": BACKEND, "metric": "traefik_service_requests_total",
                                 "samples": [(WINDOWS[w]["start"], 0.0), (WINDOWS[w]["end"], 10.0)]} for w in rec.WINDOWS})
        args.update(kw)
        return rec.reconcile(**args)

    def test_confirmed_from_probe_latency_rise(self):
        probe = (samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 300) +
                 samples(WINDOWS["recovery"], 10, 55))
        out = self.base(probe=probe)
        self.assertEqual(rec.CONFIRMED, out["effect"])
        self.assertEqual(3, out["attribution"]["matched_ingress"])

    def test_no_effect_needs_full_coverage_and_recovery(self):
        probe = (samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 55) +
                 samples(WINDOWS["recovery"], 10, 52))
        self.assertEqual(rec.CONFIRMED_NO_EFFECT, self.base(probe=probe)["effect"])
        # Load did not cross, but recovery never returns to baseline -> not a confirmed NO_EFFECT.
        not_recovered = (samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 55) +
                         samples(WINDOWS["recovery"], 10, 300))
        out = self.base(probe=not_recovered)
        self.assertEqual(rec.UNKNOWN_EFFECT, out["effect"])
        self.assertIn("NOT_RECOVERED", out["reasons"])

    def test_missing_ingress_log_stays_unknown(self):
        probe = samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 300) + samples(WINDOWS["recovery"], 10, 55)
        out = self.base(probe=probe, access_log=None)
        self.assertEqual(rec.UNKNOWN_EFFECT, out["effect"])
        self.assertEqual("MISSING", out["attribution"]["status"])

    def test_prefix_on_other_backend_is_misrouted(self):
        probe = samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 300) + samples(WINDOWS["recovery"], 10, 55)
        wrong = ingress(WINDOWS["load"], backend="target-app-cartservice-80@kubernetes")
        out = self.base(probe=probe, access_log=wrong)
        self.assertEqual(rec.UNKNOWN_EFFECT, out["effect"])
        self.assertEqual("MISROUTED", out["attribution"]["status"])

    def test_probe_gap_is_unknown(self):
        probe = (samples(WINDOWS["baseline"], 10, 50) + [{"ts": 61, "latency_ms": 300, "error": False}] +
                 samples(WINDOWS["recovery"], 10, 55))
        out = self.base(probe=probe)
        self.assertEqual(rec.UNKNOWN_EFFECT, out["effect"])
        self.assertIn("PROBE_GAP", out["reasons"])

    def test_threshold_must_be_fixed_before_load(self):
        probe = samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 300) + samples(WINDOWS["recovery"], 10, 55)
        out = self.base(probe=probe, thresholds={"latency_ms": 100.0, "error_rate": 0.2})
        self.assertEqual(rec.UNKNOWN_EFFECT, out["effect"])
        self.assertTrue(any(r.startswith("THRESHOLD_MISSING") for r in out["reasons"]))

    def test_dropped_requests_reported_not_forced_equal(self):
        probe = samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 300) + samples(WINDOWS["recovery"], 10, 55)
        out = self.base(probe=probe, executor={"correlationPrefix": PREFIX, "attempts": 10, "failures": 0})
        self.assertEqual(3, out["attribution"]["matched_ingress"])
        self.assertEqual(7, out["attribution"]["dropped"])

    def test_effect_never_taken_from_executor_status(self):
        # An executor summary carrying a bogus SUCCESS-like field must not flip the probe-based verdict.
        probe = samples(WINDOWS["baseline"], 10, 50) + samples(WINDOWS["load"], 10, 55) + samples(WINDOWS["recovery"], 10, 52)
        out = self.base(probe=probe, executor={"correlationPrefix": PREFIX, "attempts": 3, "status": "SUCCESS"})
        self.assertEqual(rec.CONFIRMED_NO_EFFECT, out["effect"])

    def test_error_rate_rise_confirms_effect(self):
        probe = (samples(WINDOWS["baseline"], 10, 50) +
                 [{"ts": t, "latency_ms": 50, "error": True} for t in range(60, 90, 10)] +
                 samples(WINDOWS["recovery"], 10, 50))
        out = self.base(probe=probe)
        self.assertEqual(rec.CONFIRMED, out["effect"])


    def test_metric_evidence_must_be_usable_in_every_window(self):
        probe = samples(WINDOWS['baseline'], 10, 50) + samples(WINDOWS['load'], 10, 300) + samples(WINDOWS['recovery'], 10, 55)
        valid = {w: {'service': BACKEND, 'metric': 'traefik_service_requests_total', 'samples': [(WINDOWS[w]['start'], 0), (WINDOWS[w]['end'], 10)]} for w in rec.WINDOWS}
        for bad in [None, [], [(60, 10), (90, 5)], [(60, 0), (90, float('nan'))],
                    [(0, 0), (30, 10)], [(90, 0), (60, 10)], [(60, -1), (90, 10)],
                    [(61, 0), (62, 10)]]:
            for w in rec.WINDOWS:
                metrics = dict(valid)
                metrics[w] = {'service': BACKEND, 'metric': 'traefik_service_requests_total', 'samples': bad}
                with self.subTest(window=w, series=bad):
                    self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, metrics=metrics)['effect'])

    def test_probe_duplicates_or_invalid_records_cannot_supply_coverage(self):
        base = samples(WINDOWS['baseline'], 10, 50)
        recovery = samples(WINDOWS['recovery'], 10, 55)
        for load in [[{'ts': 61, 'latency_ms': 300, 'error': False}] * 3,
                     [{'ts': t, 'latency_ms': float('nan'), 'error': False} for t in (60, 70, 80)],
                     [{'ts': t, 'latency_ms': 300} for t in (60, 70, 80)],
                     [{'ts': t, 'latency_ms': -1, 'error': False} for t in (60, 70, 80)],
                     [{'ts': 60 + t / 100, 'latency_ms': 300, 'error': False} for t in range(3)]]:
            with self.subTest(load=load):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=base + load + recovery)['effect'])

    def test_attribution_rejects_duplicate_or_impossible_sequences(self):
        probe = samples(WINDOWS['baseline'], 10, 50) + samples(WINDOWS['load'], 10, 300) + samples(WINDOWS['recovery'], 10, 55)
        for logs in [ingress(WINDOWS['load']) * 2, ingress(WINDOWS['load'], count=4),
                     [dict(ingress(WINDOWS['load'])[0], **{'request_User-Agent': 'zd-l7/%s-0' % PREFIX})]]:
            with self.subTest(logs=logs):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, access_log=logs)['effect'])
        for sent in [0, -1, 2.5, True, 60001]:
            with self.subTest(sent=sent):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, executor=dict(EXECUTOR, attempts=sent))['effect'])

    def test_invalid_window_or_threshold_cannot_confirm(self):
        from copy import deepcopy
        probe = samples(WINDOWS['baseline'], 10, 50) + samples(WINDOWS['load'], 10, 300) + samples(WINDOWS['recovery'], 10, 55)
        for key, value in [('latency_ms', 0), ('latency_ms', -1), ('error_rate', -1),
                           ('error_rate', 2), ('min_coverage', 0), ('min_coverage', 1.1)]:
            with self.subTest(key=key, value=value):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, thresholds=dict(THRESH, **{key: value}))['effect'])
        for start in [float('nan'), float('inf'), '60', False, -1]:
            windows = deepcopy(WINDOWS)
            windows['load']['start'] = start
            with self.subTest(start=start):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, windows=windows)['effect'])

    def test_missing_latency_cannot_confirm_no_effect(self):
        probe = [dict(s, latency_ms=None) for w in rec.WINDOWS for s in samples(WINDOWS[w], 10, 50)]
        self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe)['effect'])


    def test_metrics_require_backend_identity_and_request_counter(self):
        probe = samples(WINDOWS['baseline'], 10, 50) + samples(WINDOWS['load'], 10, 300) + samples(WINDOWS['recovery'], 10, 55)
        valid = {w: {'service': BACKEND, 'metric': 'traefik_service_requests_total',
                     'samples': [(WINDOWS[w]['start'], 0), (WINDOWS[w]['end'], 10)]} for w in rec.WINDOWS}
        for change in [{'service': 'another-backend'}, {'metric': 'another-counter'},
                       {'samples': [(60, 0), (90, 0)]}]:
            data = dict(valid)
            data['load'] = dict(valid['load'], **change)
            with self.subTest(change=change):
                self.assertEqual(rec.UNKNOWN_EFFECT, self.base(probe=probe, metrics=data)['effect'])


if __name__ == "__main__":
    unittest.main(verbosity=2)
