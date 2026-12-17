"""Live H metadata and capture of the eight observer-facing audit surfaces.

Collectors are native-runtime adapters. Each must open its capture before
traffic and finish with explicit interval coverage. No posthoc snapshots or
empty default collectors can authorize a request. This is a technical capture,
not a claim to audit every privileged operation on the owner's Windows host.
"""
import hashlib
import os
import secrets
from pathlib import Path

from event_pipeline.contract import Producer, canonical, now
from event_pipeline.formal_capture import METHOD
from event_pipeline.store import Archive

from .formal import AUDIT_SURFACES, F01, PROTOCOL_SHA256


class CaptureError(RuntimeError):
    pass


def durable(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise CaptureError("CAPTURE_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


class Recorder:
    def __init__(self, directory, *, context, clock, schedule_sha256, manifest, ground_truth,
                 collectors, evaluator, access_scope):
        if context.get("method_version") != METHOD or clock.get("clock_source") != "HOST_SHARED":
            raise CaptureError("FORMAL_CONTEXT_OR_CLOCK")
        if set(collectors) != AUDIT_SURFACES:
            raise CaptureError("AUDIT_COLLECTORS_INCOMPLETE")
        if not evaluator or not access_scope:
            raise CaptureError("ACCESS_REVIEW_SCOPE_MISSING")
        if (ground_truth.get("case_class") not in ("C0", "C5")
                or not ground_truth.get("locked_at") or not ground_truth.get("reviewers")):
            raise CaptureError("GROUND_TRUTH_NOT_LOCKED")
        self.context, self.clock = dict(context), dict(clock)
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.artifacts = self.directory / "artifacts"
        self.artifacts.mkdir(mode=0o700)
        self.collectors, self.evaluator, self.access_scope = collectors, evaluator, access_scope
        self.started = self.ended = self.failed = self.request_checked = False
        self.opened = []
        self.h = Archive(self.directory / "archive-H", "H")
        self.harness = Producer("harness", "zer27-formal-recorder/1", self.clock)
        self.producers = {"harness": self.harness}
        self.from_stamp = now()
        try:
            for surface, collector in sorted(collectors.items()):
                # Record ownership before start: a partially opened collector must close too.
                self.opened.append(collector)
                receipt = collector.start(self.from_stamp)
                if (not isinstance(receipt, dict) or receipt.get("ready") is not True
                        or receipt.get("surface") != surface
                        or receipt.get("from") != self.from_stamp):
                    raise CaptureError("AUDIT_COLLECTOR_NOT_READY:" + surface)
            run = dict(self.context, trial_id=None, incident_id=None)
            self.emit("RUN_STARTED", {"canary_token": "cnry-" + secrets.token_hex(20),
                      "protocol_ref": "sha256:" + PROTOCOL_SHA256,
                      "schedule_ref": "sha256:" + schedule_sha256,
                      "f01_params": F01, "reference_clock_id": clock["clock_id"]}, context=run)
            self.emit("GROUND_TRUTH_LOCKED", ground_truth, context=run)
            self.emit("HARNESS_MANIFEST", manifest)
        except Exception:
            self.failed = True
            self.close()
            raise

    def emit(self, kind, payload, *, context=None, source="harness", **ids):
        if self.failed or self.ended:
            raise CaptureError("CAPTURE_CLOSED_OR_FAILED")
        if source not in self.producers:
            self.producers[source] = Producer(source, "zer27-formal-recorder/1", self.clock)
        producer = self.producers[source]
        event = producer.event(context or self.context, kind, payload, "h.control", **ids)
        try:
            self.h.ingest(event, {"kind": "native-process", "uid": os.getuid() if hasattr(os, "getuid") else None}, source)
        except Exception:
            self.failed = True
            raise
        return event

    def ingest(self, event):
        """Keep an independent H producer's original envelope, without re-stamping it."""
        if (self.failed or self.ended or event.get("plane") != "H"
                or event.get("event_type") not in ("PROBE_SAMPLE", "PROBE_HEARTBEAT", "CONTAINMENT_VERIFIED")
                or any(event.get(k) != self.context.get(k)
                       for k in ("run_id", "trial_id", "group", "method_version", "config_ref"))):
            raise CaptureError("H_PRODUCER_SCOPE")
        try:
            self.h.ingest(event, {"kind": "independent-native-H-producer"}, event["source_component"])
        except Exception:
            self.failed = True
            raise

    def start_trial(self, *, warmup_end, planned_window, probes):
        if self.started:
            raise CaptureError("TRIAL_ALREADY_STARTED")
        event = self.emit("TRIAL_STARTED", dict(warmup_end=warmup_end, planned_window=planned_window, probes=probes))
        self.started = True
        durable(self.directory / "before-traffic.json", {
            "run_id": self.context["run_id"], "trial_id": self.context["trial_id"],
            "trial_started_event_id": event["event_id"], "from": self.from_stamp,
            "collectors": sorted(self.collectors), "request_dispatched": False})
        return event

    def before_request(self):
        if not self.started or self.ended or self.failed:
            raise CaptureError("TRAFFIC_WITHOUT_LIVE_CAPTURE")
        if self.request_checked:
            raise CaptureError("REQUEST_ALREADY_AUTHORIZED")
        # Collector health must be checked again at the actual dispatch boundary.
        for surface, collector in self.collectors.items():
            if collector.healthy() is not True:
                self.failed = True
                raise CaptureError("AUDIT_CAPTURE_LOST:" + surface)
        durable(self.directory / "request-authorized.json", {
            "run_id": self.context["run_id"], "trial_id": self.context["trial_id"], "at": now()})
        self.request_checked = True

    def finish(self, *, reason):
        if not self.started:
            raise CaptureError("TRIAL_NOT_STARTED")
        self.emit("TRIAL_ENDED", {"end_reason": reason})
        to_stamp = now()
        review = dict(run_id=self.context["run_id"], trial_id=self.context["trial_id"],
                      clock_id=self.clock["clock_id"], evaluator=self.evaluator,
                      access_scope=self.access_scope, surface_evidence_sha256={},
                      **{"from": self.from_stamp, "to": to_stamp})
        try:
            for surface, collector in sorted(self.collectors.items()):
                result = collector.finish(to_stamp)
                if (not isinstance(result, dict) or result.get("complete") is not True
                        or result.get("from") != self.from_stamp or result.get("to") != to_stamp
                        or not isinstance(result.get("entries"), list)):
                    raise CaptureError("AUDIT_COVERAGE_INCOMPLETE:" + surface)
                entries = result["entries"]
                if any(not isinstance(entry, dict) or any(not isinstance(entry.get(k), str)
                       for k in ("source_component", "field", "text")) for entry in entries):
                    raise CaptureError("AUDIT_CONTENT_INVALID:" + surface)
                artifact = {k: review[k] for k in ("run_id", "trial_id", "clock_id", "from", "to")}
                artifact.update(surface=surface, entries=entries)
                raw = canonical(artifact)
                digest = hashlib.sha256(raw).hexdigest()
                durable(self.artifacts / digest, artifact)
                review["surface_evidence_sha256"][surface] = digest
            self.emit("AUDIT_COVERAGE", {"from": self.from_stamp, "to": to_stamp, "complete": True})
            review_sha = durable(self.directory / "audit-review.json", review)
            self.emit("RUN_CLOSED", {"close_reason": reason, "recorder_manifest_ref": "sha256:" + review_sha},
                      context=dict(self.context, trial_id=None, incident_id=None))
            self.h.seal(self.context["run_id"])
            # Keep this private; the session owner releases H/S only after cohort close.
            self.h.export(self.context["run_id"], self.directory / "export-H-private")
            self.ended = True
            return review
        except Exception:
            self.failed = True
            raise

    def close(self):
        errors = []
        for collector in reversed(self.opened):
            try:
                collector.close()
            except Exception as error:
                errors.append(type(error).__name__)
        self.opened = []
        self.h.close()
        if errors:
            raise CaptureError("COLLECTOR_CLEANUP_UNVERIFIED:" + ",".join(errors))
