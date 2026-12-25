"""Run one shard of the ZER-10 mutant check, so that CI can spread the 8-minute step over several runners.

Usage, from the repository root: python -B tests/run_measurement_mutants.py --shard 1/5
The mutants come unchanged from docs/evidence/ZER-10/check_mutants.py. That script runs every suite once as a
control. Here the control is closer to each mutant: the tests that failed with the mutant run again at once
without it, on the same machine, and must pass. The suites as a whole run on unmodified code in the CI job
r1-measurement-offline. Shards are disjoint and together cover every mutant (tests/test_ci_lanes.py).
"""
import argparse
import importlib.util
import io
from pathlib import Path
import sys
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "docs/evidence/ZER-10/check_mutants.py"

# Rough run time of the slow mutants, used only to balance the shards. The rest take a few seconds each.
SECONDS = {"CANCEL_AS_FAILURE": 79, "HTTP_STATUS_ONLY": 60, "H_INTO_O": 48, "MISSING_COUNTS_AS_PASS": 17,
           "T_REC_FROM_VERIFIED_AT": 12, "UNKNOWN_EFFECT_LEAVES_N": 12, "NO_EFFECT_WITHOUT_COVERAGE": 12,
           "UNSYNCED_CLOCK_TRUSTED": 12, "EVALUATOR_TRUSTED": 12, "FIX01_CART_ITEM_ONLY": 13}


def seconds(name):
    return SECONDS.get(name, 6)


def load():
    spec = importlib.util.spec_from_file_location("zer10_check_mutants", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def select(mutants, shard):
    """Longest first, each to the shard with the least work so far; the same input always gives the same split."""
    index, total = (int(part) for part in shard.split("/"))
    if not 1 <= index <= total <= len(mutants):
        raise ValueError("shard must be I/N with 1 <= I <= N <= number of mutants")
    bins = [[] for _ in range(total)]
    for name in sorted(mutants, key=lambda name: (-seconds(name), name)):
        min(bins, key=lambda names: sum(map(seconds, names))).append(name)
    return {name: mutants[name] for name in bins[index - 1]}


def failing(targets):
    """Run the targets; return how many tests ran and the ids of those that failed."""
    suite = unittest.defaultTestLoader.loadTestsFromNames(targets)
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    # A failed subTest reports itself; its test_case is the test that can be run again.
    return result.testsRun, sorted({getattr(test, "test_case", test).id() for test, _ in result.failures + result.errors})


def judge(targets, mutant):
    with mutant():
        ran, failed = failing(targets)
    if not failed:
        return {"verdict": "SURVIVED", "failed": 0, "run": ran}
    # An import or class set-up error has no test to repeat: repeat everything the mutant was given.
    repeat = failed if all(name.startswith(tuple(targets)) for name in failed) else targets
    return {"verdict": "CONTROL_FAILED" if failing(repeat)[1] else "CAUGHT", "failed": len(failed), "run": ran}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", required=True, help="I/N, for example 1/5")
    shard = parser.parse_args().shard
    everything = load().MUTANTS
    mutants = select(everything, shard)
    print(f"shard {shard}: {len(mutants)} of {len(everything)} mutants", flush=True)
    verdicts = []
    for name, (factory, targets) in mutants.items():
        began = time.monotonic()
        outcome = judge(targets, factory)
        verdicts.append(outcome["verdict"])
        print(f"{name:38} {outcome['verdict']:14} failed={outcome['failed']}/{outcome['run']} "
              f"{time.monotonic() - began:.0f}s", flush=True)
    passed = bool(verdicts) and set(verdicts) == {"CAUGHT"}
    print("verdict:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
