"""Offline checks that the docs lane, the mutant shards and the final CI gate cannot drop a check."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

import yaml

import run_measurement_mutants as shards

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
JOBS = WORKFLOW["jobs"]
CHECKS = set(JOBS) - {"quick", "publish-images", "ci-ok"}


def lane(*paths):
    return subprocess.run(["bash", ".github/scripts/ci-lane.sh"], cwd=ROOT, input="".join(p + "\n" for p in paths).encode(),
                          stdout=subprocess.PIPE, check=True).stdout.decode().strip()


class Lanes(unittest.TestCase):
    def test_only_known_prose_skips_the_pipeline(self):
        self.assertEqual("docs", lane("AGENTS.md", ".agent/hooks/guard.cjs", ".claude/settings.json", "docs/delivery/README.md",
                                      "docs/archive/agent-2026-07/rules/PLAN.md", ".gitignore"))
        for path in ("tests/test_command_guards.py", "agent-orchestrator/gaia/main.py", "chaos-worker/go.mod", "services/sqli-fixture/app.py",
                     "infrastructure/manifests/gaia-deployment.yaml", ".github/workflows/ci.yml", ".github/scripts/ci-lane.sh", ".gitattributes",
                     "docs/evidence/ZER-37/fixtures.json", "docs/design/r1-event-contract.md", "docs/runbooks/dashboard-and-baselines.md",
                     "docs/experiments/raw_data/a.csv", "rebuild-nemesis.sh", "new-file", "docs/deliveryx/a.md", "x/AGENTS.md"):
            with self.subTest(path=path):
                self.assertEqual("full", lane(path))
                self.assertEqual("full", lane("AGENTS.md", path, "CLAUDE.md"))
        self.assertEqual("full", lane())
        self.assertEqual("full", lane(""))

    def test_every_check_waits_for_the_lane_and_gates_publication(self):
        for name in CHECKS:
            with self.subTest(job=name):
                self.assertEqual("quick", JOBS[name]["needs"])
                self.assertEqual("needs.quick.outputs.lane == 'full'", JOBS[name]["if"])
        for gate in ("publish-images", "ci-ok"):
            self.assertEqual(CHECKS | {"quick"}, set(JOBS[gate]["needs"]))
        self.assertEqual("always()", JOBS["ci-ok"]["if"])
        self.assertTrue(all("timeout-minutes" in job for job in JOBS.values()))
        self.assertEqual({"contents": "read"}, WORKFLOW["permissions"])

    @unittest.skipUnless(shutil.which("jq"), "jq is not installed")
    def test_final_gate_accepts_skips_only_in_the_docs_lane(self):
        script = JOBS["ci-ok"]["steps"][0]["run"]

        def passes(selected, quick="success", **results):
            default = "skipped" if selected == "docs" else "success"
            needs = {name: {"result": results.get(name.replace("-", "_"), default), "outputs": {}} for name in CHECKS}
            needs["quick"] = {"result": quick, "outputs": {"lane": selected}}
            return subprocess.run(["bash", "-e", "-c", script], env={"NEEDS": json.dumps(needs), "PATH": __import__("os").environ["PATH"]},
                                  stdout=subprocess.DEVNULL).returncode == 0
        self.assertTrue(passes("full"))
        self.assertTrue(passes("docs"))
        for result in ("failure", "cancelled", "skipped"):
            self.assertFalse(passes("full", go_build=result), result)
        self.assertFalse(passes("docs", go_build="failure"))
        self.assertFalse(passes("docs", quick="failure"))
        self.assertFalse(passes("", quick="success", go_build="skipped"))

    def test_every_test_file_runs_in_the_pipeline(self):
        runs = "\n".join(step.get("run", "") for name in CHECKS for step in JOBS[name]["steps"])
        called = set(re.findall(r"\btest_\w+\.py\b", runs))
        self.assertIn("verify-measurement.sh --offline", runs)  # discovers its suites by this name pattern:
        self.assertIn('pattern="test_measurement_*.py"', (ROOT / "infrastructure/scripts/verify-measurement.py").read_text(encoding="utf-8"))
        called |= {path.name for path in (ROOT / "tests").glob("test_measurement_*.py")}
        self.assertEqual(set(), {path.name for path in (ROOT / "tests").glob("test_*.py")} - called)

    def test_shards_cover_every_mutant_exactly_once(self):
        mutants = shards.load().MUTANTS
        selected = JOBS["r1-measurement-mutants"]["strategy"]["matrix"]["shard"]
        total = len(selected)
        self.assertEqual([f"{i}/{total}" for i in range(1, total + 1)], selected)
        names = [name for shard in selected for name in shards.select(mutants, shard)]
        self.assertEqual(sorted(mutants), sorted(names))
        for bad in ("0/4", "5/4", "1/999"):
            with self.assertRaises(ValueError):
                shards.select(mutants, bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
