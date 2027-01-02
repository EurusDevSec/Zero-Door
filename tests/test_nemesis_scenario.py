"""Nemesis scenarios composed by a model: real adapter and guard, fake model and executor."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent-orchestrator"), str(ROOT / "tests")]
from nemesis import scenario, scenario_cli
from nemesis.command_guard import CommandGuard, Refused
from nemesis.session import result_valid
import test_nemesis_session as base

A, B, C, X = "benign-apparel", "benign-home", "benign-electronics", scenario.INJECTION


def steps(*names, wait=12):
    seen, out = False, []
    for n in names:
        role = "NORMAL" if n != X else "REPEAT" if seen else "ATTACK"
        seen = seen or n == X
        out.append(dict(template=n, role=role, wait_s=wait if out else 0))
    return out


GOOD = {"BLOCK_CHECK": steps(A, X, X), "MIXED_TRAFFIC": steps(A, X, B, X), "FALSE_ALARM": steps(A, B, C)}


class Check(unittest.TestCase):
    def test_good_scenarios_pass(self):
        for goal, s in GOOD.items():
            self.assertEqual([], scenario.problems(goal, s), goal)

    def test_each_problem_is_named(self):
        def change(s, i, **k):
            s = deepcopy(s)
            s[i].update(k)
            return s
        for goal, s, expected in (
                ("BLOCK_CHECK", steps(X, X), "NO_NORMAL_BEFORE"), ("BLOCK_CHECK", steps(A, X), "NO_REPEAT"),
                ("BLOCK_CHECK", steps(A, B), "NO_ATTACK"), ("MIXED_TRAFFIC", steps(A, B, X, X), "NO_NORMAL_AFTER"),
                ("MIXED_TRAFFIC", steps(A, X, A, X), "NORMAL_VARIETY"), ("FALSE_ALARM", steps(A, A), "NORMAL_VARIETY"),
                ("FALSE_ALARM", steps(A, B, X), "ATTACK_NOT_WANTED"), ("OTHER", steps(A, B), "GOAL_UNKNOWN"),
                ("BLOCK_CHECK", change(GOOD["BLOCK_CHECK"], 2, role="ATTACK"), "ROLE"),
                ("BLOCK_CHECK", change(GOOD["BLOCK_CHECK"], 1, wait_s=6), "WAIT_TOO_SHORT"),
                ("BLOCK_CHECK", change(GOOD["BLOCK_CHECK"], 2, wait_s=9), "WAIT_TOO_SHORT"),
                ("BLOCK_CHECK", steps(A, B, X, X, wait=60), "TOO_LONG")):
            self.assertEqual([expected], scenario.problems(goal, s), (goal, expected))

    def test_same_sequence_is_not_composed_twice(self):
        self.assertEqual(["ALREADY_COMPOSED"], scenario.problems("BLOCK_CHECK", steps(A, X, X, wait=20), [[A, X, X]]))

    def test_stored_scenario_is_rechecked(self):
        raw = scenario.freeze("BLOCK_CHECK", GOOD["BLOCK_CHECK"], decision_id="dec_x")
        self.assertEqual(raw, scenario.scenario_valid(deepcopy(raw)))
        edited = deepcopy(raw)
        edited["steps"][2]["wait_s"] = 30
        unmet = scenario.freeze("BLOCK_CHECK", steps(A, X), decision_id="dec_x")
        outside = scenario.freeze("BLOCK_CHECK", [dict(s, template="other") for s in GOOD["BLOCK_CHECK"]], decision_id="dec_x")
        for bad in (edited, unmet, outside, dict(raw, target="http://elsewhere")):
            with self.assertRaises(ValueError):
                scenario.scenario_valid(bad)

    def test_only_scenarios_accept_a_blocked_answer(self):
        command = {"commandId": "c", "parameters": {"customParams": {"template": X}}}
        raw = base.result(command)
        raw["details"]["sqli"]["sends"][0].update(status=403, rows=-1, restrictedRows=-1)
        self.assertEqual(raw, result_valid(raw, command, 1, blocked=True))
        with self.assertRaises(ValueError):
            result_valid(raw, command, 1)
        for bad in (dict(status=500), dict(rows=3), dict(status=True)):
            other = deepcopy(raw)
            other["details"]["sqli"]["sends"][0].update(bad)
            with self.assertRaises(ValueError):
                result_valid(other, command, 1, blocked=True)


class Flow(unittest.IsolatedAsyncioTestCase):
    setUp, session = base.SessionTests.setUp, base.SessionTests.session

    def model(self, *plans):
        self.session(base.Fake([base.reply({"change": "FIRST", "steps": p}) for p in plans]))
        return self.adapter

    async def test_model_answer_becomes_a_frozen_scenario(self):
        adapter = self.model(GOOD["MIXED_TRAFFIC"])
        out = await scenario.compose(adapter, self.ctx, "MIXED_TRAFFIC", [[A, X, X]])
        self.assertEqual(([], "OK"), (out["problems"], out["outcome"]))
        self.assertEqual(out["scenario"], scenario.scenario_valid(out["scenario"]))
        asked = json.loads(self.fake.requests[0]["input"])
        self.assertEqual([[A, X, X]], asked["earlier_scenarios"])
        schema = self.fake.requests[0]["text"]["format"]["schema"]
        self.assertEqual(["change", "steps"], list(schema["properties"]))      # the change is written first
        for word in ("http", "svc", "UNION", "'"):      # neither target nor payload reaches the model
            self.assertNotIn(word, self.fake.requests[0]["input"])

    async def test_bad_answers_are_reported_and_not_kept(self):
        for plan, expected in ((steps(A, X), ["NO_REPEAT"]), (steps(A, X, X), ["ALREADY_COMPOSED"]),
                               ([dict(GOOD["BLOCK_CHECK"][0], url="http://x")] * 2, ["MODEL_SCHEMA_INVALID"]),
                               (steps(A, B, C, A, B, X, X), ["MODEL_SCHEMA_INVALID"]),
                               ([dict(s, template="' OR 1=1") for s in GOOD["BLOCK_CHECK"]], ["MODEL_SCHEMA_INVALID"])):
            out = await scenario.compose(self.model(plan), self.ctx, "BLOCK_CHECK", [[A, X, X]])
            self.assertEqual((expected, None), (out["problems"], out["scenario"]))
            self.assertEqual(1, len(self.fake.requests))      # no retry, no repair

    async def go(self, goal="BLOCK_CHECK", *, health="HEALTHY", answer=None, stop_after=None, policy=None):
        self.now, self.sent = 100.0, []
        async def sleep(s):
            self.now += s
        async def observe():
            return base.observation(health)
        async def execute(command):
            self.now += 2
            self.sent.append((self.now - 2, command))
            raw = base.result(command)
            if command["parameters"]["customParams"]["template"] == X and len(self.sent) > 2:
                raw["details"]["sqli"]["sends"][0].update(status=403, rows=-1, restrictedRows=-1)
            return answer(raw) if answer else raw
        raw = scenario.freeze(goal, GOOD[goal], decision_id="dec_x")
        return await scenario.run(raw, guard=CommandGuard(policy or self.policy), execute=execute, observe=observe, sleep=sleep,
                                  clock=lambda: self.now, stopping=lambda: stop_after is not None and len(self.sent) >= stop_after)

    async def test_runs_in_order_paced_and_goes_on_after_a_block(self):
        receipt = await self.go()
        self.assertEqual(("COMPLETE", 3), (receipt["stop_reason"], receipt["completed_steps"]))
        self.assertEqual([100.0, 112.0, 124.0], [t for t, _ in self.sent])
        self.assertEqual([A, X, X], [c["parameters"]["customParams"]["template"] for _, c in self.sent])
        self.assertEqual({self.policy["sqli"]["endpoint"]}, {c["target"]["url"] for _, c in self.sent})
        self.assertEqual({1}, {c["parameters"]["concurrency"] for _, c in self.sent})
        self.assertEqual(3, len({c["commandId"] for _, c in self.sent}))
        self.assertEqual(403, receipt["records"][-2]["raw"]["details"]["sqli"]["sends"][0]["status"])

    async def test_stops_at_the_first_unclean_step(self):
        def failed(raw):
            return dict(raw, status="FAILED")
        def wrong(raw):
            return dict(raw, commandId="other")
        for options, reason, sent in ((dict(health="UNKNOWN"), "UNHEALTHY_OR_UNKNOWN", 0), (dict(answer=failed), "EXECUTOR_FAILED", 1),
                                      (dict(answer=wrong), "STOPPED_VALUEERROR", 1), (dict(stop_after=2), "CANCELLED", 2)):
            receipt = await self.go(**options)
            self.assertEqual((reason, sent), (receipt["stop_reason"], len(self.sent)))
            self.assertEqual("SCENARIO_STOPPED", receipt["records"][-1]["event"])

    async def test_guard_refuses_before_the_first_send(self):
        for change in (dict(enabled=False), dict(sqli=dict(self.policy["sqli"], enabled=False))):
            with self.assertRaises(Refused):
                await self.go(policy=dict(deepcopy(self.policy), **change))
            self.assertEqual([], self.sent)

    async def test_cli_writes_once_and_reads_earlier_scenarios(self):
        with tempfile.TemporaryDirectory() as folder:
            one, two = str(Path(folder) / "1.json"), str(Path(folder) / "2.json")
            args = lambda out, earlier: SimpleNamespace(goal="BLOCK_CHECK", earlier=earlier, output=out)
            fake = base.Fake([base.reply({"change": "FIRST", "steps": GOOD["BLOCK_CHECK"]})])
            self.assertEqual(0, await scenario_cli.compose(args(one, []), fake))
            self.assertEqual(1, await scenario_cli.compose(args(two, [one]), fake))
            self.assertFalse(Path(two).exists())
            self.assertEqual(["ALREADY_COMPOSED"], json.loads(Path(two + ".trace.json").read_text())["problems"])
            with self.assertRaises(FileExistsError):
                await scenario_cli.compose(args(one, []), fake)


if __name__ == "__main__":
    unittest.main()
