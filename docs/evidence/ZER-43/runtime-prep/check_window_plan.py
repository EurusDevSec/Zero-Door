"""Offline regression for the actual 13-second Kafka delivery lag; no lab calls."""
import unittest
from datetime import datetime, timezone
from window_plan import RULE, resolve


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace('+00:00', 'Z')


class Windows(unittest.TestCase):
    def test_recorded_delivery_lag_fits_predeclared_f_clock_rule(self):
        plan = {'rule': RULE, 'baseline_start': 1793112019}
        raw = {'startedAt': '2026-10-27T14:41:32.433635962Z',
               'finishedAt': '2026-10-27T14:42:02.433446974Z'}
        windows = resolve(plan, raw)
        # Original fixed window ended at 1793112114, cutting off 128 real log rows.
        self.assertGreater(1793112122.386963, 1793112114)
        self.assertLessEqual(windows['load']['start'], 1793112092.487347)
        self.assertGreater(windows['load']['end'], 1793112122.386963)
        self.assertEqual(windows['baseline']['end'] - windows['baseline']['start'], 60)
        self.assertEqual(windows['recovery']['end'] - windows['recovery']['start'], 120)

    def test_rejects_undeclared_rule_and_late_delivery(self):
        with self.assertRaises(ValueError):
            resolve({'baseline_start': 1000}, {'startedAt': stamp(1070), 'finishedAt': stamp(1100)})
        with self.assertRaises(ValueError):
            resolve({'rule': RULE, 'baseline_start': 1000}, {'startedAt': stamp(1091), 'finishedAt': stamp(1121)})

    def test_rejects_reversed_overlong_and_unzoned_timestamps(self):
        for began, ended in ((1070, 1069), (1070, 1102)):
            with self.subTest(began=began, ended=ended), self.assertRaises(ValueError):
                resolve({'rule': RULE, 'baseline_start': 1000}, {'startedAt': stamp(began), 'finishedAt': stamp(ended)})
        with self.assertRaises(ValueError):
            resolve({'rule': RULE, 'baseline_start': 1000}, {'startedAt': '2026-10-27T14:00:00', 'finishedAt': stamp(1100)})

    def test_cannot_invent_missing_baseline_or_choose_windows_from_effect(self):
        with self.assertRaises(ValueError):
            resolve({'rule': RULE, 'baseline_start': 1001}, {'startedAt': stamp(1061), 'finishedAt': stamp(1091)})
        plan = {'rule': RULE, 'baseline_start': 1000}
        base = {'startedAt': stamp(1070), 'finishedAt': stamp(1100)}
        self.assertEqual(resolve(plan, base), resolve(plan, dict(base, latency_ms=999999, error_rate=1)))


if __name__ == '__main__':
    unittest.main()
