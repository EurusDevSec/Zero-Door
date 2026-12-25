"""Offline checks that the docs lane, the mutant shards and the final CI gate cannot drop a check."""
import contextlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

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
        self.assertEqual("docs", lane("docs/README.md", "docs/study/methodology.md"))
        for path in ("tests/test_command_guards.py", "agent-orchestrator/gaia/main.py", "chaos-worker/go.mod", "services/sqli-fixture/app.py",
                     "infrastructure/manifests/gaia-deployment.yaml", ".github/workflows/ci.yml", ".github/scripts/ci-lane.sh", ".gitattributes",
                     "docs/evidence/ZER-37/fixtures.json", "docs/design/r1-event-contract.md", "docs/runbooks/dashboard-and-baselines.md",
                     "docs/experiments/raw_data/a.csv", "rebuild-nemesis.sh", "new-file", "docs/deliveryx/a.md", "docs/studyx/a.md", "docs/other.md", "x/AGENTS.md"):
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

    def test_split_dashboard_suite_runs_every_class_once_on_every_dependency_set(self):
        job = JOBS["r1-dashboard-runtime"]
        run = next(step["run"] for step in job["steps"] if "test_dashboard_baseline_runtime.py" in step.get("run", ""))
        self.assertIn("tests/test_dashboard_baseline_runtime.py ${{ matrix.classes }}", run)
        self.assertTrue(any("--require-hashes -r tests/requirements-command-${{ matrix.pins }}.lock" in s.get("run", "")
                            for s in job["steps"]))
        matrix = job["strategy"]["matrix"]
        self.assertEqual({"pins", "classes"}, set(matrix))  # no include/exclude: every combination runs
        self.assertEqual(["guards", "hephaestus", "nemesis"], sorted(matrix["pins"]))
        source = (ROOT / "tests/test_dashboard_baseline_runtime.py").read_text(encoding="utf-8")
        with_tests = [name for name, body in re.findall(r"^class (\w+)\(.*?\):\n(.*?)(?=^\S|\Z)", source, re.M | re.S)
                      if re.search(r"^    (?:async )?def test_", body, re.M)]
        self.assertEqual(sorted(with_tests), sorted(" ".join(matrix["classes"]).split()))

    def test_images_are_published_from_the_cache_of_the_build_that_was_checked(self):
        jobs = {job: [s for s in JOBS[job]["steps"] if s.get("uses", "").startswith("docker/build-push-action@")]
                for job in ("r1-image-build", "publish-images")}
        check, = (step["with"] for step in jobs["r1-image-build"])
        self.assertIs(False, check["push"])
        self.assertEqual("type=gha,scope=${{ matrix.image }}", check["cache-from"])
        built = {v["image"]: (v["context"], v["file"]) for v in JOBS["r1-image-build"]["strategy"]["matrix"]["include"]}
        images = JOBS["publish-images"]["strategy"]["matrix"]["image"]
        self.assertEqual(["chaos-worker", "gaia", "hephaestus", "nemesis"], sorted(images))
        # Each runner of the matrix takes exactly one of the steps.
        self.assertEqual([f"matrix.image == '{image}'" for image in images],
                         [step["if"] for step in jobs["publish-images"]])
        for image, step in zip(images, jobs["publish-images"]):
            push = step["with"]
            self.assertEqual(built[image], (push["context"], push["file"]))
            self.assertIs(True, push["push"])
            self.assertEqual(f"type=gha,scope={image}", push["cache-from"])
            self.assertEqual(f"ghcr.io/eurusdevsec/zero-door/{image}:${{{{ github.sha }}}}", push["tags"])

    def test_downloaded_linter_is_checked_before_it_runs(self):
        run = next(s["run"] for s in JOBS["go-checks"]["steps"] if "golangci-lint\" run" in s.get("run", ""))
        self.assertRegex(run, r"[0-9a-f]{64}")
        self.assertLess(run.index("sha256sum --check"), run.index("tar "))
        self.assertLess(run.index("tar "), run.index("golangci-lint\" run"))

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
        self.assertLessEqual(set(shards.SECONDS), set(mutants))
        loads = [sum(shards.seconds(name) for name in shards.select(mutants, shard)) for shard in selected]
        self.assertLess(max(loads), 65, loads)

    def test_a_mutant_counts_as_caught_only_if_the_failure_goes_away_without_it(self):
        state = {"rule": True, "environment": True}

        class Suite(unittest.TestCase):
            def test_rule(self):
                for case in ("a", "b"):
                    with self.subTest(case=case):
                        self.assertTrue(state["rule"])

            def test_environment(self):
                self.assertTrue(state["environment"])

        class BrokenSetup(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                assert state["environment"]

            def test_anything(self):
                pass

        @contextlib.contextmanager
        def break_rule():
            state["rule"] = False
            try:
                yield
            finally:
                state["rule"] = True

        module = types.ModuleType("zd_fake_suite")
        module.Suite, module.BrokenSetup = Suite, BrokenSetup
        for case in (Suite, BrokenSetup):
            case.__module__, case.__qualname__ = "zd_fake_suite", case.__name__
        with patch.dict(sys.modules, {"zd_fake_suite": module}):
            self.assertEqual("CAUGHT", shards.judge(["zd_fake_suite.Suite"], break_rule)["verdict"])
            self.assertEqual("SURVIVED", shards.judge(["zd_fake_suite.Suite"], contextlib.nullcontext)["verdict"])
            state["environment"] = False
            self.assertEqual("CONTROL_FAILED", shards.judge(["zd_fake_suite.Suite"], break_rule)["verdict"])
            self.assertEqual("CONTROL_FAILED", shards.judge(["zd_fake_suite.BrokenSetup"], break_rule)["verdict"])
        self.assertEqual("CONTROL_FAILED", shards.judge(["zd_no_such_module"], break_rule)["verdict"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
