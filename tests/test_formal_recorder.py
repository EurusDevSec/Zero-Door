"""Synthetic capture only: no provider, Docker, Kubernetes, or network."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_measurement_cli import no_network, run
from builder import HOST, iso
from event_pipeline.contract import Producer, new_id
from event_pipeline.formal_capture import METHOD
from event_pipeline.store import Archive
from measurement.formal import AUDIT_SURFACES, PROTOCOL_SHA256, read_audit_artifacts, audit_trial
from measurement.formal_recorder import CaptureError, Recorder
from measurement.raw import load


class Collector:
    def __init__(self, surface):
        self.surface, self.alive, self.complete, self.closed = surface, True, True, False
        self.entries = [{"source_component": "harness", "field": "capture", "text": "synthetic observer capture"}]

    def start(self, stamp):
        self.start_stamp = stamp
        return {"ready": True, "surface": self.surface, "from": stamp}

    def healthy(self):
        return self.alive

    def finish(self, stamp):
        return {"complete": self.complete, "from": self.start_stamp, "to": stamp, "entries": self.entries}

    def close(self):
        self.closed = True


class FormalRecorder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.time = 0
        self.addCleanup(patch.stopall)
        patch("event_pipeline.contract.now", lambda: iso(self.time)).start()
        patch("measurement.formal_recorder.now", lambda: iso(self.time)).start()
        self.ctx = dict(run_id=new_id("run"), trial_id=new_id("trl"), incident_id=new_id("inc"),
                        group="B0", method_version=METHOD, config_ref="sha256:" + "0" * 64)
        self.collectors = {name: Collector(name) for name in AUDIT_SURFACES}

    def recorder(self, **overrides):
        args = dict(context=self.ctx, clock=HOST, schedule_sha256="a" * 64,
                    manifest=dict(manifest_version="synthetic", allowlist_version="synthetic",
                                  reveal_terms=[], entries=[]),
                    ground_truth=dict(variant_id="catalog-private", case_class="C5", cause="SQLI",
                                      decision_required=True, acceptable_actions=["BLOCK_IP"],
                                      constraints={}, label_version="synthetic", reviewers=["fixture"],
                                      locked_at=iso(0)), collectors=self.collectors,
                    evaluator="synthetic-recorder-test", access_scope="test-fixture-only")
        args.update(overrides)
        self.capture = Recorder(self.root / "capture", **args)
        self.addCleanup(self.capture.close)
        return self.capture

    def start(self, recorder):
        self.time = 1
        recorder.start_trial(warmup_end=iso(61), planned_window={"start": iso(1), "end": iso(450)},
                             probes=[dict(probe_id="probe-neutral", flow="fixture", probe_version="p1", clock_id=HOST["clock_id"])])

    def test_missing_surface_refuses_before_creating_any_capture(self):
        del self.collectors["prompts"]
        with self.assertRaisesRegex(CaptureError, "COLLECTORS_INCOMPLETE"):
            self.recorder()
        self.assertFalse((self.root / "capture").exists())

    def test_collector_start_failure_closes_all_partially_started_collectors(self):
        first = sorted(self.collectors)[0]
        self.collectors[first].start = lambda stamp: {"ready": False}
        with self.assertRaisesRegex(CaptureError, "NOT_READY"):
            self.recorder()
        self.assertTrue(self.collectors[first].closed)

    def test_request_is_refused_until_metadata_and_capture_are_durable(self):
        capture = self.recorder()
        with self.assertRaisesRegex(CaptureError, "WITHOUT_LIVE_CAPTURE"):
            capture.before_request()
        self.start(capture)
        capture.before_request()
        proof = json.loads((self.root / "capture/before-traffic.json").read_bytes())
        self.assertFalse(proof["request_dispatched"])
        self.assertEqual(sorted(AUDIT_SURFACES), proof["collectors"])
        with self.assertRaisesRegex(CaptureError, "REQUEST_ALREADY_AUTHORIZED"):
            capture.before_request()

    def test_capture_loss_blocks_the_first_request_and_is_sticky(self):
        capture = self.recorder()
        self.start(capture)
        self.collectors["logs"].alive = False
        with self.assertRaisesRegex(CaptureError, "CAPTURE_LOST:logs"):
            capture.before_request()
        self.assertFalse((self.root / "capture/request-authorized.json").exists())
        self.collectors["logs"].alive = True
        with self.assertRaisesRegex(CaptureError, "WITHOUT_LIVE_CAPTURE"):
            capture.before_request()

    def test_partial_coverage_is_not_sealed_or_marked_complete(self):
        capture = self.recorder()
        self.start(capture)
        self.collectors["topics"].complete = False
        self.time = 450
        with self.assertRaisesRegex(CaptureError, "COVERAGE_INCOMPLETE:topics"):
            capture.finish(reason="TEST")
        self.assertFalse((self.root / "capture/export-H-private").exists())
        self.assertFalse((self.root / "capture/audit-review.json").exists())

    def test_real_scorer_reads_exported_metadata_and_hash_bound_audit(self):
        capture = self.recorder()
        self.start(capture)
        capture.before_request()
        self.time = 100
        capture.emit("ATTACK_REQUESTED", dict(variant_ref="catalog-private", fault_params={},
                     attack_command={}, seed=7, onset_offset_ms=10000, s_att=["192.0.2.1"],
                     known_good_revision=None, target_services=["sqli-fixture"]),
                     target=dict(namespace="zd-sqli-lab", service="sqli-fixture", flow="fixture"))
        self.time = 101
        capture.emit("EFFECT_EVALUATED", dict(status="UNKNOWN_EFFECT", t_eff=None,
                     evidence_clock_id=HOST["clock_id"], criteria_version="synthetic", w_eff_s=30,
                     evidence={"flow": "fixture"}, reason="synthetic missing response"), source="effect_evaluator")
        self.time = 102
        capture.emit("ATTACK_STOPPED", dict(stop_reason="TEST", executor_confirmed=True))
        self.time = 450
        review = capture.finish(reason="TEST")
        # O events are produced independently, using the same neutral context.
        o = Archive(self.root / "O", "O")
        try:
            p = Producer("harness", "synthetic", HOST)
            for ctx, kind in ((dict(self.ctx, trial_id=None, incident_id=None), "RUN_CONTEXT"),
                              (self.ctx, "TRIAL_CONTEXT")):
                event = p.event(ctx, kind, {}, "o.context")
                o.ingest(event, {"kind": "fixture"}, "harness")
            o.seal(self.ctx["run_id"])
            o.export(self.ctx["run_id"], self.root / "export-O")
        finally:
            o.close()
        hp = self.root / "capture/export-H-private"
        op = self.root / "export-O"
        h, observed = load(hp, op)
        artifacts, material = read_audit_artifacts(review, capture.artifacts, h.run_id, self.ctx["trial_id"])
        self.assertEqual({"VERIFIED"}, set(artifacts.values()))
        data = dict(method_version=METHOD, protocol_sha256=PROTOCOL_SHA256,
                    h_export_json_sha256=h.meta_sha256, o_export_json_sha256=observed.meta_sha256,
                    trials={self.ctx["trial_id"]: dict(case="C5", decision_coverage=True,
                                                      continuous_flow="fixture", audit_review=review)})
        ep = self.root / "eval.json"
        ep.write_text(json.dumps(data), encoding="utf-8")
        with no_network():
            code, _, error = run(["score", "--h-export", str(hp), "--o-export", str(op),
                                  "--formal-evidence", str(ep), "--formal-audit-dir", str(capture.artifacts),
                                  "--output", str(self.root / "score")])
        self.assertEqual(0, code, error)
        scored = json.loads((self.root / "score/score.json").read_bytes())["runs"][0]
        self.assertEqual("NOT_EVALUABLE_BY_DESIGN", scored["metrics"]["kpi"]["recovery"]["MTTR"])
        # Tampered audit contents cannot retain a verified artifact verdict.
        target = capture.artifacts / next(iter(review["surface_evidence_sha256"].values()))
        target.write_bytes(target.read_bytes() + b" ")
        artifacts, _ = read_audit_artifacts(review, capture.artifacts, h.run_id, self.ctx["trial_id"])
        self.assertIn("HASH_MISMATCH", artifacts.values())


if __name__ == "__main__":
    unittest.main()
