"""No-network tests for the formal order and durable trial ownership."""
import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest

from event_pipeline.formal_session import Hold, PIN_NAMES, Sessions, make_order, seal


PINS = {key: "a" * 64 for key in PIN_NAMES}
VARIANTS = [dict(seed_sha256=str(i) * 64, oracle_sha256="b" * 64,
                 c0_template="benign-home" if i < 3 else "benign-electronics") for i in range(5)]
FUNDING = dict(confirmed=True, confirmed_by="fixture-owner", confirmed_at="2026-11-16",
               max_calls=20, max_reserved_tokens=300000, max_estimated_usd="0.15")


class FormalSessions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "cohort"
        self.now = 100.0
        self.sha = seal(self.path, pins=PINS, variants=VARIANTS, funding=FUNDING, seed="0" * 64)
        self.runner = Sessions(self.path, self.sha, clock=lambda: self.now)

    def admission(self):
        return dict(verified=True, at_monotonic=self.now, host_mib=2868)

    def claim(self):
        return self.runner.claim(admission=self.admission(), current_pins=PINS)

    def finish(self, trial, cleanup="CLEAN"):
        path = self.path / "receipt.json"
        path.write_text(json.dumps(dict(run_id=trial["run_id"], trial_id=trial["trial_id"],
                                        cleanup=cleanup, result="FAILED", capture_status="COMPLETE",
                                        budget_status="VERIFIED" if trial["group"] == "B2" else "NOT_APPLICABLE",
                                        session_stop=None)), encoding="utf-8")
        self.runner.finish(trial["index"], path, cleanup=cleanup)

    def end(self):
        path = self.path / "session.json"
        path.write_text(json.dumps(dict(session_id=self.runner.session_id, cleanup="CLEAN")), encoding="utf-8")
        self.runner.end(path)

    def test_200_seed_orders_reproduce_all_cells_and_cross_block_constraints(self):
        for value in range(200):
            order = make_order(f"{value:064x}")
            self.assertEqual(order, make_order(f"{value:064x}"))
            self.assertEqual(40, len(order))
            self.assertTrue(all(a["group"] != b["group"] for a, b in zip(order, order[1:])))
            self.assertFalse(any(a["case"] == b["case"] == c["case"]
                                 for a, b, c in zip(order, order[1:], order[2:])))
            for block in range(1, 6):
                rows = [r for r in order if r["block"] == block]
                self.assertEqual(8, len({(r["group"], r["case"]) for r in rows}))
                for case in ("C0", "C5"):
                    self.assertEqual(1, len({r["onset_s"] for r in rows if r["case"] == case}))
                self.assertEqual([False, True], [r["bm_unblinded"] for r in rows if r["group"] == "BM"])

    def test_missing_pin_funding_or_variant_fails_before_seal(self):
        for changes in ({"pins": {}}, {"funding": {}}, {"variants": VARIANTS[:4]}):
            args = dict(pins=PINS, funding=FUNDING, variants=VARIANTS)
            args.update(changes)
            with self.assertRaises(Hold):
                seal(self.path / "invalid", **args)
            self.assertFalse((self.path / "invalid").exists())

    def test_cannot_overwrite_sealed_schedule(self):
        with self.assertRaises(FileExistsError):
            seal(self.path, pins=PINS, variants=VARIANTS, funding=FUNDING)

    def test_crash_keeps_trial_claim_and_rejects_new_session(self):
        self.runner.start()
        self.assertEqual(0, self.claim()["index"])
        with self.assertRaisesRegex(Hold, "PREVIOUS_TRIAL_UNRESOLVED"):
            self.claim()
        restarted = Sessions(self.path, self.sha)
        with self.assertRaisesRegex(Hold, "PREVIOUS_SESSION_UNRESOLVED"):
            restarted.start()

    def test_concurrent_claims_cannot_run_same_trial_twice(self):
        self.runner.start()
        def claim():
            try:
                return self.claim()["index"]
            except (Hold, __import__("sqlite3").OperationalError):
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: claim(), range(8)))
        self.assertEqual([0], [r for r in results if r is not None])

    def test_unknown_cleanup_cannot_continue_or_end(self):
        self.runner.start()
        row = self.claim()
        self.finish(row, "UNKNOWN")
        with self.assertRaisesRegex(Hold, "PREVIOUS_TRIAL_UNRESOLVED"):
            self.claim()
        with self.assertRaisesRegex(Hold, "TRIAL_CLEANUP_UNRESOLVED"):
            self.end()

    def test_failed_result_retained_and_next_trial_can_continue_after_clean_cleanup(self):
        self.runner.start()
        row = self.claim()
        self.finish(row)
        with self.assertRaisesRegex(Hold, "ALREADY_FINISHED"):
            self.finish(row)
        self.assertEqual(1, self.claim()["index"])

    def test_sessions_continue_across_block_boundary_without_repeating(self):
        self.runner.start()
        for index in range(7):
            row = self.claim()
            self.assertEqual(index, row["index"])
            self.finish(row)
        self.end()
        self.runner = Sessions(self.path, self.sha, clock=lambda: self.now)
        self.runner.start()
        for index in (7, 8):
            row = self.claim()
            self.assertEqual(index, row["index"])
            self.finish(row)

    def test_admission_staleness_memory_reserve_and_pin_drift_fail_before_claim(self):
        self.runner.start()
        for admission in (dict(verified=False), dict(verified=True, at_monotonic=0, host_mib=9000),
                          dict(verified=True, at_monotonic=self.now, host_mib=2867)):
            with self.assertRaisesRegex(Hold, "ADMISSION"):
                self.runner.claim(admission=admission, current_pins=PINS)
        with self.assertRaisesRegex(Hold, "DRIFT"):
            self.runner.claim(admission=self.admission(), current_pins={})
        self.now += 5401
        with self.assertRaisesRegex(Hold, "SESSION_RESERVE"):
            self.claim()

    def test_corrupt_state_or_schedule_never_becomes_fresh_cohort(self):
        with (self.path / "schedule-H.json").open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(Hold, "SEALED_SCHEDULE_CHANGED"):
            self.runner.start()
        (self.path / "state.sqlite").unlink()
        with self.assertRaises(__import__("sqlite3").OperationalError):
            with self.runner.transaction():
                pass

    def test_early_close_permanently_prevents_running_not_run_trials(self):
        self.runner.start()
        self.finish(self.claim())
        self.end()
        with self.assertRaisesRegex(Hold, "COHORT_INCOMPLETE"):
            self.runner.close_cohort()
        self.assertEqual(39, self.runner.close_cohort(early=True)["not_run"])
        with self.assertRaisesRegex(Hold, "COHORT_CLOSED"):
            Sessions(self.path, self.sha).start()

    def test_eight_session_limit(self):
        for _ in range(8):
            self.runner = Sessions(self.path, self.sha, clock=lambda: self.now)
            self.runner.start()
            self.end()
        with self.assertRaisesRegex(Hold, "SESSION_LIMIT"):
            Sessions(self.path, self.sha).start()

    def test_missing_capture_or_unknown_usage_cannot_be_bypassed_by_new_session(self):
        self.runner.start()
        trial = self.claim()
        proof = self.path / "missing-evidence.json"
        proof.write_text(json.dumps(dict(run_id=trial["run_id"], trial_id=trial["trial_id"],
                                         cleanup="CLEAN", budget_status="UNKNOWN")), encoding="utf-8")
        self.runner.finish(trial["index"], proof, cleanup="CLEAN")
        with self.assertRaisesRegex(Hold, "COHORT_REQUIRES_REVIEW"):
            self.claim()
        self.end()
        with self.assertRaisesRegex(Hold, "COHORT_REQUIRES_REVIEW"):
            Sessions(self.path, self.sha).start()

    def test_guard_stop_before_claim_does_not_enable_a_fresh_session(self):
        self.runner.start()
        self.runner.halt("ADMISSION_RAM")
        self.end()
        with self.assertRaises(Hold):
            Sessions(self.path, self.sha).start()

    def test_claim_clock_includes_operator_wait_in_the_work_cap(self):
        from event_pipeline.formal_session import trial_timeout
        self.runner.start()
        self.now = 350
        row = self.claim()
        self.assertEqual(350, row["claimed_monotonic"])
        self.assertEqual(600, trial_timeout(row["claimed_monotonic"], 650, cleanup=False))
        self.assertEqual(0, trial_timeout(row["claimed_monotonic"], 1250, cleanup=False))
        self.assertEqual(200, trial_timeout(row["claimed_monotonic"], 1350, cleanup=True))

    def test_runtime_profile_is_fixed_before_first_trial_and_across_sessions(self):
        self.runner.start()
        baseline = {"deployments": [["target-app", "frontend", "uid", {"image": "pinned"}]]}
        first = self.runner.bind_profile(baseline)
        self.assertEqual(64, len(first))
        self.assertEqual(first, self.runner.bind_profile(baseline))
        with self.assertRaisesRegex(Hold, "RUNTIME_PROFILE_DRIFT"):
            self.runner.bind_profile({"deployments": []})
        self.end()
        other = Sessions(self.path, self.sha)
        other.start()
        self.assertEqual(first, other.bind_profile(baseline))


if __name__ == "__main__":
    unittest.main()
