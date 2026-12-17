"""Run one shard of the ZER-10 mutant check, so that CI can spread the 8-minute step over several runners.

Usage, from the repository root: python -B tests/run_measurement_mutants.py --shard 1/4
The mutants, the control run and the verdict come unchanged from docs/evidence/ZER-10/check_mutants.py. Every shard
runs the control for the suites it uses. Shards are disjoint and together cover every mutant (tests/test_ci_lanes.py).
"""
import argparse
import importlib.util
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1] / "docs/evidence/ZER-10/check_mutants.py"


def load():
    spec = importlib.util.spec_from_file_location("zer10_check_mutants", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def select(mutants, shard):
    index, total = (int(part) for part in shard.split("/"))
    if not 1 <= index <= total <= len(mutants):
        raise ValueError("shard must be I/N with 1 <= I <= N <= number of mutants")
    return dict(list(mutants.items())[index - 1::total])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", required=True, help="I/N, for example 1/4")
    shard = parser.parse_args().shard
    checker = load()
    everything = len(checker.MUTANTS)
    checker.MUTANTS = select(checker.MUTANTS, shard)
    print(f"shard {shard}: {len(checker.MUTANTS)} of {everything} mutants", flush=True)
    sys.argv = [str(SOURCE)]
    return checker.main()


if __name__ == "__main__":
    sys.exit(main())
